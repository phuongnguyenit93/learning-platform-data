# Queue depth, tuổi tác vụ và thời gian chờ xử lý

## 1. Ba chỉ số trả lời ba câu hỏi khác nhau

Khi một hệ thống dùng queue hoặc executor để xử lý công việc bất đồng bộ, ba câu hỏi vận hành thường bị gộp thành một:

- **Queue depth:** hiện có bao nhiêu task đang chờ hoặc đang được giữ trong queue?
- **Task age:** task cũ nhất đã tồn tại bao lâu kể từ lúc được enqueue?
- **Queue wait time:** một task phải chờ bao lâu từ lúc enqueue tới lúc worker thực sự bắt đầu xử lý?

Ba chỉ số này có quan hệ với nhau nhưng không thể thay thế cho nhau. Queue depth là số lượng tại một thời điểm; task age là tuổi của một item cụ thể; wait time là thời lượng của một giai đoạn trong vòng đời task. Muốn hiểu hệ thống có đang nghẽn hay không, cần xem thêm arrival rate, completion rate, processing time, số task in-flight và deadline nghiệp vụ.

Ví dụ, queue có 10.000 task nhưng worker xử lý 20.000 task/giây thì backlog có thể chỉ tồn tại trong một burst ngắn. Ngược lại, queue chỉ có 30 task nhưng task cũ nhất đã chờ 45 phút có thể cho thấy một partition bị kẹt, một poison task chặn FIFO hoặc worker đã ngừng hoạt động.

Trong module RUNTIME_RESOURCE_MANAGEMENT, queue và pending task còn tiêu thụ heap, object, thread, buffer, file, socket và connection pool. Đo đúng các chỉ số giúp phân biệt backlog bình thường với quá tải kéo dài, đồng thời đặt giới hạn memory và concurrency phù hợp.

## 2. Phân biệt ready, in-flight và completed

Không phải mọi task chưa hoàn tất đều đang nằm trong queue chờ. Một mô hình vòng đời phổ biến:

    CREATED
       |
       | enqueue
       v
    READY / PENDING
       |
       | worker nhận task
       v
    IN_FLIGHT / RUNNING
       |
       +---- thành công ----> COMPLETED / ACKED
       |
       +---- lỗi tạm thời --> RETRY / READY
       |
       +---- lỗi vĩnh viễn -> DEAD_LETTER
       |
       +---- hủy -----------> CANCELLED

Các trạng thái cần được đo riêng:

- Ready depth: số task đang chờ worker nhận.
- In-flight count: số task đã được giao cho worker nhưng chưa kết thúc.
- Delayed/retry count: task chưa đủ điều kiện chạy vì backoff hoặc lịch chạy.
- Completed/acked: task đã hoàn tất theo contract.
- Dead-letter count: task bị cô lập sau khi vượt policy.
- Rejected/dropped: task không được nhận vào hệ thống hoặc bị loại theo policy.

Một số broker gọi tổng số ready và unacknowledged là queue depth; một số chỉ báo ready messages. Executor trong JVM có thể chỉ expose queue size, không tính task đang chạy. Vì vậy, trước khi so sánh metric, phải đọc rõ định nghĩa của broker, thư viện hoặc dashboard.

### 2.1. Pending không đồng nghĩa với ready

Task có thể pending vì:
- Đang chờ thời điểm scheduled.
- Đang chờ dependency hoặc semaphore.
- Đang retry với backoff.
- Đang chờ worker slot.
- Đang chờ partition assignment.
- Đã được prefetch vào client nhưng chưa bắt đầu xử lý.

Nếu chỉ lấy một con số pending tổng hợp, không thể biết bottleneck nằm ở queue broker, client prefetch, executor hay dependency phía sau.

## 3. Queue depth: số lượng việc đang tích lũy

Queue depth là số item đang chờ trong một queue tại thời điểm đo. Nó thường được biểu diễn bằng số task, message hoặc Runnable.

Depth hữu ích để:
- Phát hiện producer tạo việc nhanh hơn worker xử lý.
- Nhìn burst và backlog tích lũy.
- Ước lượng memory/disk đang bị queue giữ.
- Quyết định có cần backpressure hoặc từ chối việc mới.
- Theo dõi tốc độ backlog tăng/giảm.

Depth không trực tiếp cho biết latency. Một queue lớn có thể vẫn đáp ứng deadline nếu worker throughput cao và công việc ngắn. Một queue nhỏ có thể gây trễ nghiêm trọng nếu từng task chậm hoặc một item chặn cả hàng.

### 3.1. Ready depth và in-flight count

Ví dụ một broker báo:
- Ready = 700.
- Unacknowledged = 300.
- Total outstanding = 1.000.

Nếu dashboard chỉ hiển thị ready, người vận hành có thể bỏ qua 300 task đang bị worker giữ nhưng chưa ack. Nếu worker bị treo, in-flight có thể là nơi backlog thực sự mắc kẹt.

Với ThreadPoolExecutor:
- Queue size phản ánh task đang chờ.
- Active count phản ánh worker đang chạy task.
- Completed task count phản ánh số task đã hoàn thành kể từ khi executor được tạo.
- Rejected count cần được instrument riêng nếu ứng dụng muốn đo.

Không cộng các chỉ số khác định nghĩa để tạo một "depth" duy nhất mà không ghi rõ thành phần.

### 3.2. Snapshot và tốc độ thay đổi

Depth thường là snapshot hoặc gauge. Hai snapshot cách nhau một phút có thể bỏ qua burst xảy ra giữa hai lần lấy mẫu. Ngoài depth, đo enqueue rate, dequeue/start rate và completion rate để hiểu dòng chảy.

Tốc độ thay đổi backlog gần đúng:

    backlog growth rate = arrival rate - completion rate

Nếu kết quả dương trong thời gian dài, backlog đang tăng. Nếu âm, backlog đang được rút. Nếu gần 0, hệ thống đang xử lý gần bằng tốc độ công việc đến, nhưng vẫn cần xem task age và latency.

## 4. Task age: task cũ nhất đã chờ bao lâu?

Task age thường được đo bằng:

    task age = current time - enqueue time

Với task đang READY, tuổi này gần với thời gian đã chờ xử lý. Với task IN_FLIGHT, tuổi kể từ enqueue bao gồm cả queue wait và processing time. Vì vậy, cần ghi rõ dashboard đang đo age của ready item hay age của mọi outstanding item.

Oldest task age thường hữu ích hơn depth trong việc phát hiện một số loại nghẽn:
- Worker không nhận task mới.
- Một partition không được consume.
- Một task poison bị retry liên tục.
- Một priority thấp bị starvation.
- Một scheduled task bị treo ở trạng thái pending.
- Một consumer bị mất lease hoặc không ack.

### 4.1. Oldest age và phân phối age

Một queue có oldest age cao có thể chỉ do một task lỗi, trong khi phần còn lại được xử lý bình thường. Nên theo dõi thêm:
- Oldest ready age.
- p50/p95/p99 age của ready task nếu hệ thống hỗ trợ.
- Số task vượt tuổi ngưỡng.
- Age theo partition, priority, tenant hoặc task type.
- Số in-flight task vượt thời gian xử lý dự kiến.

Không chỉ nhìn một task cũ nhất để kết luận toàn bộ hệ thống bị chậm. Nhưng không được bỏ qua nó nếu SLA yêu cầu mọi task đều phải bắt đầu trong một khoảng thời gian nhất định.

### 4.2. Timestamp phải đáng tin cậy

Với queue bền vững, enqueue timestamp thường được lưu dưới dạng UTC wall-clock. Khi tính thời lượng trong cùng process, monotonic clock như System.nanoTime() tránh ảnh hưởng clock adjustment. Khi so sánh timestamp giữa nhiều host, clock skew có thể làm age âm hoặc sai lệch.

Nếu broker cung cấp timestamp enqueue do broker ghi, dùng timestamp đó khi phù hợp. Ghi nhận nguồn timestamp và độ chính xác; không trộn thời điểm producer tạo message với thời điểm broker nhận message mà không phân biệt.

## 5. Queue wait time: thời gian từ enqueue tới start

Queue wait time đo khoảng thời gian một task chờ trước khi worker bắt đầu xử lý:

    queue wait = processing start time - enqueue time

Chỉ số này trực tiếp trả lời câu hỏi: "Một công việc mới sẽ phải đợi bao lâu trước khi được xử lý?" Nó thường được đo bằng histogram để lấy p50, p95 và p99.

Không nhầm queue wait với:
- Enqueue latency: thời gian producer gửi task và broker xác nhận nhận task.
- Processing/service time: thời gian worker thực hiện task sau khi bắt đầu.
- End-to-end latency: từ lúc nghiệp vụ phát sinh tới lúc kết quả hoàn tất.
- Ack latency: từ lúc worker bắt đầu hoặc kết thúc xử lý tới khi broker xác nhận ack.

Một task có queue wait 2 giây và processing time 100 ms có thể hoàn tất sau khoảng 2,1 giây cộng overhead. Task có wait 10 ms nhưng processing time 30 giây lại gây latency end-to-end lớn vì worker hoặc dependency chậm.

### 5.1. Đo start time đúng thời điểm

Start time nên được ghi tại lúc worker thực sự bắt đầu xử lý logic nghiệp vụ, không phải lúc client prefetch message hoặc lúc task được đưa vào executor queue.

Nếu consumer lấy message từ broker rồi đẩy vào executor, cần phân biệt:
- Broker enqueue tới consumer delivery.
- Consumer delivery tới executor start.
- Executor start tới processing complete.
- Processing complete tới ack.

Nếu chỉ đo enqueue tới delivery, metric không phản ánh thời gian task còn chờ trong executor nội bộ.

### 5.2. Wait time của task chưa chạy

Task đang READY chưa có start time. Có thể đo tuổi hiện tại bằng current time trừ enqueue time để ước lượng thời gian đã chờ, nhưng đây không phải queue wait cuối cùng. Khi task bắt đầu, ghi lại wait duration thực tế để đưa vào histogram.

Không điền wait time bằng 0 cho task chưa bắt đầu; hãy đo oldest age hoặc pending age riêng.

## 6. Processing time và end-to-end latency

Processing time (service time) là khoảng thời gian worker thực sự xử lý một task, từ start tới completion/failure. Nó có thể gồm CPU, database, HTTP call, file I/O và chờ lock.

End-to-end latency nên được định nghĩa theo mục tiêu nghiệp vụ. Ví dụ:
- Từ lúc user submit tới lúc email được gửi.
- Từ lúc order commit tới lúc downstream inventory được cập nhật.
- Từ lúc file upload hoàn tất tới lúc thumbnail sẵn sàng.

Một phép phân rã có thể là:

    End-to-end latency
      = enqueue latency
      + queue wait
      + processing time
      + retry/backoff time
      + completion/ack overhead

Các thành phần có thể chồng lấp hoặc phụ thuộc hệ thống, nên công thức là mô hình quan sát chứ không phải luôn cộng chính xác từng metric. Ghi timestamp tại các boundary để xác định thời gian thực tế.

### 6.1. Retry làm tuổi task tăng

Một task retry có thể trải qua:
- Lần đầu chờ queue.
- Processing attempt 1.
- Backoff.
- Queue lại hoặc redelivery.
- Processing attempt 2.
- Ack.

Cần phân biệt age từ lần enqueue đầu tiên với wait của từng attempt. Nếu reset enqueue timestamp mỗi lần retry, dashboard có thể làm task cũ trông mới hơn. Giữ original enqueue time và attempt enqueue time riêng.

## 7. Arrival rate và completion rate

Arrival rate là số task được nhận vào queue trên một đơn vị thời gian. Completion rate là số task hoàn tất theo contract trong cùng đơn vị thời gian.

Đo riêng:
- Enqueue accepted rate.
- Enqueue rejected/dropped rate.
- Worker start rate.
- Successful completion/ack rate.
- Failed attempt rate.
- Retry rate.
- Dead-letter rate.

Nếu arrival rate lớn hơn completion rate trong thời gian dài, backlog sẽ tăng. Nếu completion rate giảm về 0 trong khi arrival tiếp tục, queue sẽ nhanh chóng tích lũy.

Không tính mọi dequeue là completion. Một message được giao cho worker nhưng chưa ack vẫn là công việc chưa hoàn tất. Retry hoặc redelivery có thể làm dequeue rate cao nhưng successful completion rate thấp.

### 7.1. Rate theo cửa sổ thời gian

Rate thường được tính trên cửa sổ như 1 phút hoặc 5 phút. Cửa sổ ngắn phản ứng nhanh nhưng nhiễu; cửa sổ dài mượt hơn nhưng che burst.

Hiển thị cả rate ngắn hạn và xu hướng dài hạn. Dùng counter monotonic rồi tính rate từ chênh lệch, xử lý counter reset khi process restart.

## 8. Little's Law: liên hệ giữa depth, throughput và thời gian

Little's Law mô tả một hệ thống ổn định:

    L = lambda × W

Trong đó:
- L là số item trung bình trong hệ thống.
- lambda là throughput trung bình qua hệ thống.
- W là thời gian trung bình một item ở trong hệ thống.

Nếu chỉ xét hàng chờ READY, cần dùng số item trung bình đang chờ và tốc độ bắt đầu xử lý tương ứng để ước lượng queue wait trung bình:

    Average queue depth ≈ arrival/start throughput × average queue wait

Nếu xét cả READY và IN_FLIGHT, W phải là thời gian từ khi vào hệ thống tới khi rời hệ thống, và lambda phải là completion throughput của cùng boundary.

Ví dụ, hệ thống ổn định có 120 task trung bình trong queue và bắt đầu xử lý 40 task/giây. Queue wait trung bình gần đúng:

    W = L / lambda = 120 / 40 = 3 giây

Đây là giá trị trung bình trong trạng thái ổn định, không phải p95 hay bảo đảm từng task sẽ chờ đúng 3 giây.

### 8.1. Điều kiện áp dụng

Little's Law cần:
- Đo cùng một ranh giới hệ thống cho L, lambda và W.
- Hệ thống đủ ổn định trong cửa sổ quan sát.
- Không bỏ sót item bị drop, retry hoặc chuyển sang queue khác.
- Dùng average phù hợp, không thay average bằng p95 rồi áp dụng công thức như thể vẫn là định luật tương tự.

Trong lúc backlog tăng nhanh hoặc drain sau incident, hệ thống chưa ổn định; kết quả chỉ nên dùng như ước lượng thô.

### 8.2. Không dùng queue depth hiện tại với throughput của boundary khác

Ví dụ lấy ready depth nhưng chia cho completion rate gồm cả task chạy nhanh ở partition khác có thể làm wait estimate quá thấp. Luôn đối chiếu queue, consumer group, partition, priority và loại task có cùng tập dữ liệu hay không.

## 9. Ước lượng thời gian chờ và thời gian drain

Một ước lượng đơn giản cho FIFO queue với một loại task tương đối đồng nhất:

    estimated wait ≈ tasks ahead / effective service rate

Nếu có 600 task phía trước và worker thực sự bắt đầu 30 task/giây, thời gian chờ sơ bộ khoảng 20 giây. Cách ước lượng này giả định không có task mới chen trước, service rate ổn định và không có partition/priority scheduling phức tạp.

Thời gian drain backlog khi vẫn có task mới đến:

    drain time ≈ backlog / (completion rate - arrival rate)

Công thức chỉ có ý nghĩa khi completion rate lớn hơn arrival rate. Nếu completion rate bằng hoặc thấp hơn arrival rate, backlog không tự drain trong điều kiện hiện tại.

Ví dụ:
- Backlog = 12.000 task.
- Completion rate = 500 task/giây.
- Arrival rate = 200 task/giây.
- Net drain rate = 300 task/giây.
- Drain time xấp xỉ 40 giây.

Nếu không có task mới đến, 12.000/500 xấp xỉ 24 giây. Trong thực tế, dùng service rate đo được dưới backlog hiện tại, tính cả retry, task size, concurrency và giới hạn dependency.

### 9.1. Task có cost không đồng nhất

Một queue 1.000 task nhỏ không tương đương 1.000 task nặng. Nếu một task xử lý 5 ms và task khác xử lý 5 phút, depth không đại diện tốt cho lượng công việc còn lại.

Có thể theo dõi:
- Estimated work units hoặc cost class.
- Queue depth theo task type.
- Payload bytes.
- Expected processing duration theo lịch sử.
- Số task có deadline gần.

Không lấy một estimate CPU hoặc thời gian dự đoán làm sự thật tuyệt đối. Dùng nó để capacity planning và cảnh báo có kiểm chứng.

## 10. Nhiều worker và effective service capacity

Với c worker, không phải lúc nào capacity cũng bằng c nhân throughput của một worker. Worker có thể tranh CPU, database connection, file I/O, lock hoặc downstream quota.

Nếu mỗi worker có service rate trung bình 10 task/giây và có 8 worker, lý thuyết đơn giản là 80 task/giây. Nhưng nếu database chỉ chịu được 50 task/giây, tăng worker lên 20 không tạo 200 task/giây; nó có thể chỉ làm connection wait và query latency tăng.

Đo effective completion rate dưới tải thực tế. Scale worker chỉ khi bottleneck còn capacity và không đẩy dependency vượt budget.

### 10.1. Worker utilization

Utilization gần 100% kéo dài làm queue nhạy với burst và biến động service time. Nếu utilization quá thấp nhưng queue age cao, có thể worker không nhận task đúng partition, queue bị pause, task bị schedule sai hoặc consumer bị block ở dependency không được đo.

Đo active worker, idle worker, task start rate, service time và dependency wait cùng nhau.

### 10.2. Head-of-line blocking

Trong FIFO queue, một task rất chậm hoặc bị retry có thể làm task sau chờ nếu implementation giữ thứ tự nghiêm ngặt. Nếu worker có thể lấy nhiều task song song, một task chậm vẫn có thể chiếm worker slot hoặc prefetch slot.

Tách loại task có cost khác nhau, giới hạn thời gian xử lý và tránh để poison task chặn toàn bộ queue.

## 11. Partition, shard và hot key

Queue partitioned có thể phân phối tải qua nhiều partition. Tổng depth có thể trông bình thường trong khi một partition bị backlog lớn.

Ví dụ:
- Partition A có 100 task.
- Partition B có 120 task.
- Partition C có 18.000 task.
- Tổng depth là 18.220.

Nếu dashboard chỉ hiển thị tổng, hot partition bị che khuất. Theo dõi depth, oldest age, consumer lag và completion rate theo partition.

Hot key có thể khiến mọi task của cùng aggregate đi vào một partition để giữ ordering. Đây là trade-off giữa ordering và parallelism. Không tăng worker count toàn cục nếu chỉ một partition bị giới hạn bởi một consumer.

### 11.1. Consumer assignment và rebalance

Khi partition được chuyển giữa consumer, processing có thể tạm dừng, task in-flight có thể redeliver hoặc consumer cần khôi phục offset. Theo dõi rebalance count/duration và age tăng trong thời gian đó.

Đừng diễn giải một đợt age tăng trong rebalance như lỗi throughput kéo dài nếu queue phục hồi nhanh sau đó; nhưng cần alert nếu partition không được assign lại.

## 12. Priority queue và starvation

Priority queue cho phép task quan trọng chạy trước task thường. Điều này có thể bảo vệ deadline của công việc critical, nhưng task priority thấp có thể bị starvation nếu high-priority luôn đến liên tục.

Theo dõi riêng:
- Depth và oldest age theo priority.
- Wait p95/p99 theo priority.
- Arrival/completion rate theo priority.
- Số task bị promote do chờ quá lâu.
- Tỷ lệ worker time dành cho mỗi class.

Các biện pháp:
- Weighted fair scheduling.
- Aging: tăng priority theo thời gian chờ.
- Reserved worker capacity cho class quan trọng.
- Quota producer theo tenant/priority.
- Deadline-aware scheduling nếu semantics cho phép.

Không chỉ đo wait trung bình toàn queue; nó có thể che việc low-priority task không bao giờ được chạy.

## 13. Delayed task, retry và lịch chạy

Task đang chờ có thể chưa đủ điều kiện chạy. Scheduled queue và retry queue cần được phân biệt với ready queue.

Ví dụ một task retry sau 60 giây:
- Nó được lưu với not-before timestamp.
- Trong 60 giây, task chưa phải ready.
- Khi deadline tới, nó chuyển sang ready hoặc được scheduler đưa vào worker.
- Nếu tiếp tục lỗi, attempt count và backoff tăng.

Nếu gộp delayed task vào ready depth, dashboard có thể báo queue đang quá tải dù worker không được phép xử lý các task đó trước thời điểm định trước.

Theo dõi:
- Ready depth.
- Delayed/retry depth.
- Earliest scheduled time.
- Oldest ready age.
- Original task age.
- Attempt count và retry backoff.
- Task quá hạn deadline.

Một retry storm có thể tạo nhiều task đến đồng thời sau khi backoff kết thúc. Dùng jitter và giới hạn retry concurrency.

Với broker dùng visibility timeout hoặc lease, task xử lý lâu hơn lease có thể được giao lại trong khi worker cũ vẫn chạy. Hãy gia hạn lease bằng heartbeat có giới hạn, theo dõi in-flight age và làm handler idempotent. Hết visibility timeout không chứng minh worker cũ đã dừng; hai worker có thể cùng tạo side effect nếu không có fencing hoặc deduplication.

## 14. Executor queue trong JVM và pending task

Trong Java, ThreadPoolExecutor thường có work queue giữ Runnable hoặc Callable đang chờ worker. Queue này tiêu thụ heap vì mỗi task có thể giữ:
- Lambda/callback và captured object graph.
- Request/response context.
- Payload hoặc buffer.
- Trace/logging context.
- Future và completion handler.
- Reference tới service hoặc resource khác.

Một unbounded queue có thể tăng vô hạn nếu producer submit nhanh hơn worker. Thread count cố định không có nghĩa memory bị giới hạn.

Dùng queue có capacity hữu hạn, admission control và rejection policy rõ ràng. Đo queue size, active count, task wait time, task duration và rejected execution.

### 14.1. Rejection là một metric cần có

Khi queue đầy, executor có thể ném RejectedExecutionException hoặc áp dụng policy khác. Nếu dùng CallerRunsPolicy, producer thread có thể chạy task và bị chặn; điều này tạo backpressure nhưng có thể làm nghẽn event loop hoặc request thread.

Không nuốt rejection rồi coi task đã được nhận. Nếu task không được nhận, phải trả lỗi, retry theo policy hoặc lưu bền ở nơi khác.

### 14.2. Queue depth không bằng số thread

Ví dụ ThreadPoolExecutor có:
- pool size = 32.
- active = 32.
- queue size = 500.
- remaining queue capacity = 500.

Depth 500 là pending task; 32 task đang chạy không nằm trong queue. Nếu task chạy trung bình 2 giây, worker utilization và service time cần được xem để ước lượng wait cho task mới.

## 15. Backpressure và bounded queue

Queue hấp thụ burst nhưng không tạo thêm throughput. Nếu producer liên tục phát 1.000 task/giây trong khi worker chỉ hoàn tất 700 task/giây, backlog tăng 300 task/giây.

Một hệ thống ổn định cần điều tiết producer hoặc tăng capacity xử lý trong giới hạn dependency:
- Bounded queue.
- Semaphore/admission limit.
- Producer rate limit.
- Reject nhanh khi quá tải.
- Pause/resume consumption.
- Batch size và prefetch có giới hạn.
- Shed low-priority work nếu policy cho phép.
- Durable spillover nếu cần giữ việc qua restart.

Không tăng queue capacity vô hạn để tránh rejection. Điều đó chỉ đổi lỗi rõ ràng thành latency dài, memory growth và task hết deadline trước khi chạy.

### 15.1. Queue capacity theo thời gian chờ mục tiêu

Nếu service xử lý ổn định 100 task/giây và mục tiêu queue wait tối đa khoảng 5 giây, một giới hạn ban đầu có thể nằm quanh 500 task cho cùng loại workload. Nhưng cần chừa biến động, task cost, retry và số worker.

Đây chỉ là heuristic; xác nhận bằng p95/p99 wait dưới tải. Nếu task cost không đồng nhất, capacity theo estimated work hoặc bytes có thể phù hợp hơn count.

### 15.2. Memory budget của pending task

Ước lượng sơ bộ:

    pending memory ≈ queue depth × average retained bytes per task

Nếu 20.000 task giữ trung bình 24 KiB object graph, payload và metadata, queue có thể giữ khoảng 480 MiB trước overhead bổ sung. Payload thực tế có thể lớn hơn average; cần dùng p95/p99 hoặc maximum bounded size.

Giảm memory bằng cách giữ ID/reference tới durable storage thay vì giữ blob lớn trong Runnable, giới hạn captured object graph và chỉ materialize payload khi worker bắt đầu.

## 16. Deadline và task hết hạn trước khi được chạy

Một task có thể vẫn nằm trong queue nhưng deadline đã hết. Chạy task đó có thể tốn CPU/database mà kết quả không còn hữu ích.

Khi enqueue, có thể ghi:
- Created/enqueue time.
- Deadline hoặc expires-at.
- Priority.
- Retry attempt.
- Tenant/partition.
- Estimated cost hoặc task class.

Trước khi bắt đầu, worker kiểm tra deadline. Nếu task hết hạn, chuyển sang trạng thái expired/cancelled theo contract và phát metric. Không silently drop nếu caller cần biết kết quả.

Deadline khác timeout xử lý:
- Queue deadline giới hạn thời gian chờ trước khi start hoặc tổng thời gian hợp lệ.
- Processing timeout giới hạn thời gian worker được phép xử lý.
- Dependency timeout giới hạn một lần gọi DB/HTTP.
- End-to-end deadline bao phủ toàn bộ workflow.

Truyền deadline còn lại xuống dependency để tránh một task hết hạn nhưng vẫn tiếp tục chiếm resource.

## 17. Alerting theo SLO, không chỉ theo depth

Alert nên gắn với tác động nghiệp vụ và thời gian phục hồi.

Ví dụ:
- Oldest ready age vượt 30 giây trong 5 phút.
- p95 queue wait vượt SLO 10 giây trong 10 phút.
- Arrival rate lớn hơn completion rate liên tục 5 phút.
- Backlog dự kiến drain time vượt 15 phút.
- In-flight task vượt processing timeout.
- Một partition oldest age cao hơn các partition khác nhiều lần.
- Rejected task tăng hoặc DLQ tăng đột biến.
- Queue memory vượt 70% budget.

Các ngưỡng trên chỉ là ví dụ. Chọn threshold theo deadline, loại task, baseline và mức độ quan trọng.

### 17.1. Multi-window alert

Một burst ngắn có thể làm depth tăng nhưng tự drain sau vài giây. Alert ngay ở một snapshot dễ gây nhiễu. Có thể dùng:
- Cửa sổ ngắn để phát hiện spike nghiêm trọng.
- Cửa sổ dài để xác nhận backlog kéo dài.
- Age threshold để phát hiện task cũ bị kẹt.
- Rate imbalance để phát hiện xu hướng backlog tăng.

Không đợi depth quá lớn mới cảnh báo nếu oldest age đã vượt SLA.

### 17.2. Alert theo task class

Email, thumbnail, thanh toán và đồng bộ dữ liệu có deadline khác nhau. Dùng một ngưỡng age cho mọi task sẽ quá nhạy với việc best-effort và quá lỏng với công việc critical.

Gắn task type/priority label có cardinality kiểm soát; không dùng message ID hoặc user ID làm metric label.

## 18. Dashboard và metric tối thiểu

Một dashboard queue nên có các nhóm:

**Backlog**
- Ready depth.
- In-flight count.
- Delayed/retry count.
- DLQ depth.
- Rejected/dropped count.

**Age và latency**
- Oldest ready age.
- Oldest message age theo định nghĩa broker, phân biệt ready và in-flight.
- p50/p95/p99 queue wait.
- p50/p95/p99 processing time.
- End-to-end completion latency.
- Retry/backoff time.
- Expired-before-start count.

**Throughput**
- Enqueue accepted rate.
- Worker start rate.
- Success completion/ack rate.
- Failure/retry rate.
- Net backlog growth rate.

**Capacity và resource**
- Worker active/idle.
- Executor queue capacity utilization.
- Consumer prefetch/in-flight.
- Heap/RSS và bytes retained by pending tasks.
- CPU, GC pause, thread count.
- DB/HTTP connection pool wait.
- File/socket usage nếu task giữ resource lâu.

**Fairness và distribution**
- Depth/age theo partition.
- Wait theo priority/task type.
- Oldest age theo tenant class nếu cần.
- Worker assignment/rebalance.

## 19. Chẩn đoán từ các tổ hợp metric

| Quan sát | Khả năng | Hướng kiểm tra |
|---|---|---|
| Depth tăng, age tăng, completion rate giảm | Worker/dependency chậm hoặc ngừng | Thread dump, CPU, GC, DB/HTTP latency |
| Depth cao, age thấp, completion rate cao | Burst đang được xử lý | Theo dõi net growth và drain time |
| Depth thấp, oldest age cao | Poison task, partition kẹt, priority starvation | Inspect task state, partition và retry |
| In-flight cao, ready thấp, ack chậm | Worker giữ task lâu hoặc không hoàn tất | Processing time, blocked thread, dependency |
| Ready cao, worker idle | Consumer pause, assignment lỗi hoặc admission bug | Consumer health, selector/queue state |
| Queue depth thấp, executor pending cao | Bottleneck nằm ở client-side executor | Executor metrics và task submission |
| Arrival > completion kéo dài | Hệ thống đang tích lũy backlog | Backpressure, scale có kiểm soát, giảm producer |
| Depth ổn định nhưng p95 wait tăng | Task cost hoặc fairness thay đổi | Service time distribution và priority |
| DLQ tăng nhưng success rate bình thường | Một loại poison message | Failure class, schema/version, replay |

Không kết luận chỉ từ một metric. Dùng trace hoặc task ID trong log có sampling để nối enqueue, start, retry, completion và ack.

## 20. Những lỗi thường gặp

1. Coi queue depth là latency.
2. Gộp ready và in-flight mà không ghi định nghĩa.
3. Đếm dequeue thay cho successful completion.
4. Không giữ original enqueue timestamp qua retry.
5. Đo start time lúc prefetch thay vì lúc worker bắt đầu xử lý.
6. Không tách queue wait khỏi processing time.
7. Chỉ theo dõi tổng depth và bỏ qua partition/hot key.
8. Bỏ qua priority starvation.
9. Gộp delayed task vào ready queue.
10. Dùng Little's Law với metric không cùng boundary.
11. Dùng p95 thay average trong công thức Little's Law.
12. Ước lượng drain time dù completion rate không lớn hơn arrival rate.
13. Tăng queue capacity để che producer overload.
14. Dùng unbounded executor queue và giữ payload trong heap.
15. Không đo in-flight task hoặc task không ack.
16. Alert chỉ theo một snapshot depth.
17. Không kiểm tra deadline trước khi chạy task quá hạn.
18. Không tính retry, prefetch và pending task vào memory budget.

## 21. Quy trình vận hành khi backlog tăng

Khi queue depth hoặc task age tăng, làm theo thứ tự:

1. Xác định queue nào và semantics của depth.
2. Tách ready, in-flight, delayed, retry và dead-letter.
3. So sánh arrival, start và completion rate trên cùng cửa sổ.
4. Xem oldest age và wait p95/p99 theo task type/partition/priority.
5. Kiểm tra worker active/idle, assignment, pause và rejection.
6. Xem processing time, retry/backoff và dependency latency.
7. Kiểm tra CPU, GC, heap/RSS, thread, connection pool và socket.
8. Ước lượng net drain rate và thời gian drain nếu completion vượt arrival.
9. Áp dụng backpressure hoặc reject producer nếu dependency đã bão hòa.
10. Scale worker chỉ khi bottleneck còn capacity.
11. Xử lý poison task hoặc partition bị kẹt theo quy trình replay an toàn.
12. Theo dõi oldest age và p95 wait cho tới khi trở lại SLO.

Không xóa backlog thủ công hoặc ack hàng loạt để làm dashboard đẹp hơn. Trước khi drop/replay, xác định công việc có side effect đã chạy chưa và handler có idempotent không.

## 22. Kiểm thử và capacity planning

Các test nên bao gồm:
- Burst enqueue rồi đo thời gian drain.
- Arrival rate thấp hơn, bằng và cao hơn completion capacity.
- Một task chậm xen giữa nhiều task nhanh.
- Poison task và retry/backoff.
- Worker crash trước xử lý, trong xử lý và sau side effect nhưng trước ack.
- Consumer pause/rebalance hoặc partition không có worker.
- Queue đầy và producer bị backpressure/reject.
- Executor queue đầy và RejectedExecutionException.
- Task hết deadline trước khi worker bắt đầu.
- Priority starvation và fairness.
- Payload nhỏ/lớn để đo retained memory.
- Downstream DB/HTTP chậm để xác nhận worker scale không gây overload dây chuyền.

Dùng fault injection để làm broker mất kết nối, worker crash, ack timeout, consumer rebalance và dependency chậm ở các ranh giới khác nhau. Xác nhận backlog phục hồi, task chưa hoàn tất được giao lại và duplicate được xử lý an toàn.

Trong load test, ghi arrival rate, completion rate, queue depth, oldest age, wait histogram, processing histogram, memory và dependency saturation. Chạy đủ lâu để thấy steady state và drain sau burst, không chỉ đo throughput trong vài giây đầu.

Capacity planning cần trả lời:
- Tốc độ đến bình thường và peak là bao nhiêu?
- Worker completion capacity thực tế là bao nhiêu?
- Queue có thể giữ bao nhiêu task/bytes?
- Task cần bắt đầu trước deadline nào?
- Backlog có thể drain trong bao lâu sau incident?
- Bao nhiêu worker có thể chạy trước khi DB/HTTP dependency bão hòa?
- Retry và scheduled work chiếm bao nhiêu capacity?
- Hệ thống phản ứng thế nào khi queue hoặc broker không sẵn sàng?

Queue depth cho biết số việc đang tích lũy; task age cho biết việc cũ nhất đã tồn tại bao lâu; queue wait time cho biết task thực sự chờ bao lâu trước khi bắt đầu. Kết hợp chúng với arrival/completion rate, processing time, in-flight count và deadline sẽ cho thấy backlog đang tăng, đang drain hay bị kẹt. Giới hạn queue và memory, đo theo partition/task class, rồi dùng backpressure và scale có kiểm soát để giữ thời gian chờ trong SLO.

