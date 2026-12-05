# Tốc độ producer-consumer và lan truyền áp lực ngược

Producer tạo công việc nhanh hơn consumer có thể xử lý là một trong những nguyên nhân phổ biến làm hàng đợi tăng liên tục. Ban đầu queue giúp hấp thụ burst và tách tốc độ giữa hai phía. Nhưng nếu tốc độ đến cao hơn tốc độ xử lý trong thời gian dài, số task đang chờ vẫn tăng cho tới khi chiếm hết memory, làm request latency tăng hoặc khiến ứng dụng từ chối thêm công việc.

Giải pháp không chỉ là tăng queue size. Queue lớn có thể trì hoãn thời điểm quá tải nhưng cũng giữ nhiều task, payload, buffer và request context hơn; người dùng phải chờ lâu hơn trước khi nhận lỗi. Cần đo tốc độ producer/consumer, đặt giới hạn queue theo số item và byte, rồi truyền tín hiệu áp lực ngược để producer giảm tốc, tạm dừng hoặc từ chối công việc mới.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là cân bằng tốc độ tạo và xử lý task để backlog không biến thành một nguồn tiêu thụ tài nguyên không giới hạn.

## 1. Producer, consumer và queue

- **Producer:** thành phần tạo task/message/item và đưa vào queue.
- **Queue:** vùng đệm giữ công việc đã được chấp nhận nhưng chưa xử lý xong.
- **Consumer:** worker lấy item ra, thực hiện công việc và giải phóng tài nguyên liên quan.
- **Backpressure:** tín hiệu hoặc cơ chế làm producer giảm tốc, tạm dừng hoặc từ chối tạo thêm work khi downstream không còn capacity.

Luồng cơ bản:

~~~text
Producer -> Queue -> Consumer
    ^          |
    |          |
    +-- Backpressure / demand
~~~

Queue tách thời điểm tạo task khỏi thời điểm xử lý, nhưng không tự làm tăng năng lực xử lý của consumer. Nếu producer gửi task nhanh hơn consumer trong thời gian dài, queue chỉ tích lũy phần chênh lệch.

Ví dụ thực tế:

- HTTP server nhận request nhanh hơn worker xử lý nghiệp vụ.
- Executor nhận Runnable nhanh hơn thread pool thực thi.
- Consumer đọc message từ broker nhanh hơn database ghi được.
- Pipeline decode ảnh tạo frame nhanh hơn encoder gửi được.
- Log producer phát event nhanh hơn sink ghi xuống disk.

## 2. Tốc độ đến và tốc độ phục vụ

Gọi:

- \(\lambda\): tốc độ task đến (arrival rate), đơn vị task/giây.
- \(\mu\): tốc độ xử lý (service rate), đơn vị task/giây.
- \(Q(t)\): số task đang chờ trong queue tại thời điểm \(t\).
- \(C\): capacity tối đa của queue.

Trong mô hình đơn giản, khi queue đang có backlog, consumer chạy hết công suất, queue chưa đầy và không có drop:

\[
\frac{dQ}{dt} \approx \lambda-\mu
\]

Nếu \(\lambda > \mu\), backlog tăng. Nếu \(\lambda < \mu\), consumer có dư capacity để xử lý backlog. Khi hai tốc độ bằng nhau, hệ thống không có nhiều headroom để hấp thụ biến động; một burst nhỏ hoặc service time tăng cũng có thể làm queue lớn lên.

### 2.1. Ví dụ queue tăng theo thời gian

Giả sử producer tạo 1.200 task/giây, consumer xử lý 900 task/giây:

\[
\Delta Q = 1.200 - 900 = 300\ \text{task/giây}
\]

Nếu queue đang có 2.000 item và capacity là 20.000 item, trong mô hình tốc độ không đổi queue sẽ đầy sau khoảng:

\[
t_{fill} = \frac{20.000-2.000}{300}=60\ \text{giây}
\]

Đây chỉ là ước lượng cho tốc độ ổn định; thực tế service time, burst và số consumer thay đổi theo thời gian. Tuy vậy, phép tính cho thấy queue hữu hạn chỉ trì hoãn overload. Nó không sửa được tình trạng producer liên tục nhanh hơn consumer.

### 2.2. Khi consumer có tốc độ biến động

Service rate thường không cố định. Database có thể chậm do lock, network có thể tăng latency, GC có thể tạm dừng ứng dụng và một số task có thể nặng hơn task khác. Khi đó cần xem phân bố theo thời gian, không chỉ so sánh hai con số trung bình.

Nếu consumer có thể xử lý 2.000 task/giây lúc bình thường nhưng giảm còn 300 task/giây khi downstream chậm, queue sẽ tăng mạnh dù capacity trung bình theo ngày có vẻ đủ. Thiết kế phải tính peak load, tail latency và thời gian phục hồi backlog.

## 3. Queue hấp thụ burst, không giải quyết overload kéo dài

Queue có ích khi producer chỉ vượt service rate trong một khoảng ngắn và consumer có capacity dư để xử lý backlog sau burst.

~~~text
Tải bình thường      Burst             Drain backlog
Producer:  -----     ^^^^^^^^           -----
Consumer:  -----     -----              ^^^^^
Queue:     thấp      tăng               giảm
~~~

Queue phù hợp khi:

- Burst có giới hạn thời gian và kích thước.
- Consumer có headroom sau burst để drain backlog.
- Task có thể chờ mà vẫn còn hữu ích.
- Memory/latency budget đủ để giữ item đang chờ.

Queue không phải giải pháp khi:

- Producer vượt consumer liên tục.
- Task có deadline ngắn hơn thời gian chờ dự kiến.
- Mỗi item giữ payload lớn hoặc resource lease.
- Consumer bị lỗi kéo dài và không thể drain.
- Queue giữ request context, connection hoặc buffer lâu tới mức làm cạn pool khác.

Nếu backlog không thể được xử lý trước deadline, tiếp tục nhận task chỉ làm tăng lượng công việc chắc chắn đến muộn. Cần reject, shed load, coalesce hoặc chuyển sang durable queue theo semantics nghiệp vụ.

## 4. Little's Law và thời gian chờ

Trong một hệ thống ổn định, Little's Law liên hệ số item trung bình, throughput và thời gian lưu trong hệ thống:

\[
L=\lambda W
\]

Trong đó:

- \(L\): số item trung bình trong hệ thống (đang chờ và đang xử lý).
- \(\lambda\): throughput được hệ thống chấp nhận và hoàn tất trong trạng thái ổn định.
- \(W\): thời gian trung bình một item ở trong hệ thống.

Với riêng queue, dùng arrival rate đã được queue chấp nhận:

\[
L_q=\lambda W_q
\]

Trong đó \(L_q\) là số item chờ trung bình và \(W_q\) là thời gian chờ trung bình trước khi được xử lý.

Ví dụ, nếu hệ thống xử lý ổn định 800 task/giây và trung bình có 4.000 task trong queue, thời gian chờ trung bình xấp xỉ:

\[
W_q=\frac{4.000}{800}=5\ \text{giây}
\]

Little's Law dùng các giá trị trung bình của hệ thống ổn định; không dự báo trực tiếp p99 hoặc hành vi trong overload. Nếu arrival rate vượt service capacity kéo dài, hệ thống không ổn định và backlog không có giá trị trung bình hữu hạn.

### 4.1. Queue sâu làm latency tăng

Queue depth không chỉ là một metric vận hành. Nó phản ánh lượng công việc đã được nhận nhưng chưa được xử lý. Queue sâu làm tăng thời gian chờ trước khi task bắt đầu, kể cả khi thời gian thực thi task không đổi.

Nếu request có deadline 2 giây mà queue wait đã lên 5 giây, tăng worker hoặc queue size sau đó không làm request cũ trở nên hữu ích. Nên gắn deadline/expiry với task và bỏ task đã hết hạn trước khi tiêu tốn thêm downstream capacity.

## 5. Chọn queue capacity theo latency và memory budget

Đừng chọn queue capacity chỉ dựa trên một con số item tùy ý. Cần xem:

1. Tốc độ consumer trong workload bình thường và khi downstream chậm.
2. Burst lớn nhất cần hấp thụ và thời gian burst.
3. Thời gian chờ tối đa mà nghiệp vụ chấp nhận.
4. Retained memory trung bình và tail size của mỗi item.
5. Số worker đang chạy và số task đã được nhận vào queue.
6. Deadline, cancellation và khả năng bỏ task hết hạn.

### 5.1. Giới hạn theo số item

Nếu mỗi task nhỏ và tương đối đồng đều, giới hạn item count có thể đủ:

\[
Q_{items}\leq C_{items}
\]

Nhưng nếu một task có thể giữ 1 KiB và task khác giữ 20 MiB payload, cùng một queue capacity không đại diện cho cùng một memory footprint.

### 5.2. Giới hạn theo byte

Với task giữ payload/buffer, cần thêm byte budget:

\[
Q_{bytes}=\sum_{i=1}^{Q}\text{retainedBytes}(task_i)
\]

Và bảo đảm:

\[
Q_{bytes}\leq C_{bytes}
\]

Nên giới hạn đồng thời cả item count và byte count. Item cap bảo vệ khỏi quá nhiều object nhỏ, còn byte cap bảo vệ khỏi một số payload lớn.

`retainedBytes` cần phản ánh vùng nhớ thực sự bị giữ. Nếu task giữ một slice nhỏ nhưng slice đó giữ backing buffer lớn, phải tính retained allocation thay vì chỉ số byte logic của slice. Nếu nhiều view chia sẻ một backing allocation, tính vùng nhớ vật lý một lần trong tổng budget.

### 5.3. Ước lượng queue theo deadline

Trong trường hợp consumer xử lý tương đối đều, queue wait có thể ước lượng sơ bộ:

\[
W_q\approx\frac{Q}{\mu}
\]

Nếu queue đang có 1.500 item và consumer xử lý 500 item/giây, item mới có thể phải chờ khoảng 3 giây trước khi bắt đầu, chưa tính biến động và task đang chạy. Dùng ước lượng này cùng deadline để đặt ngưỡng admission; không xem nó là bảo đảm p99.

## 6. Bounded queue và hành vi khi queue đầy

Queue nên có capacity hữu hạn. Khi đầy, hệ thống phải có một policy rõ:

| Policy | Hành vi | Rủi ro/cách dùng |
|---|---|---|
| Block producer | Chờ cho tới khi có slot | Chỉ phù hợp với thread có thể block; nguy hiểm trên event loop |
| Timed offer | Chờ tối đa một khoảng rồi reject | Có deadline rõ, cần cleanup khi hết thời gian |
| Immediate reject | Trả lỗi quá tải ngay | Phù hợp request có thể retry hoặc fail fast |
| Drop newest | Bỏ item mới | Hợp với telemetry/snapshot không bắt buộc |
| Drop oldest | Bỏ item cũ để giữ dữ liệu mới | Chỉ dùng khi dữ liệu cũ ít giá trị |
| Coalesce | Gộp nhiều item thành một trạng thái mới nhất | Phù hợp cập nhật trạng thái theo key |
| Caller-runs | Thread submit tự xử lý task | Có thể truyền áp lực ngược, nhưng nguy hiểm nếu caller là event loop/request thread |

Không có policy đúng cho mọi workload. Chọn theo semantics: task có mất được không, có thể retry không, dữ liệu có thể gộp không và caller có được phép block không.

### 6.1. Ví dụ Java với ArrayBlockingQueue

~~~java
BlockingQueue<Task> queue = new ArrayBlockingQueue<>(500);

boolean submit(Task task, Duration maxWait) throws InterruptedException {
    try {
        boolean accepted = queue.offer(
                task, maxWait.toMillis(), TimeUnit.MILLISECONDS);
        if (!accepted) {
            task.close(); // Caller vẫn sở hữu task khi offer thất bại.
            return false;
        }
        // Queue nhận ownership khi offer trả true.
        return true;
    } catch (InterruptedException interrupted) {
        task.close(); // Offer chưa nhận task; caller cleanup trước khi truyền interrupt.
        throw interrupted;
    }
}

void workerLoop() throws InterruptedException {
    while (!Thread.currentThread().isInterrupted()) {
        Task task = queue.take();
        try {
            process(task);
        } finally {
            task.close(); // Worker release task/payload sau khi xử lý.
        }
    }
}
~~~

Ví dụ minh họa contract ownership: `Task` triển khai `AutoCloseable` với `close()` không ném checked exception; queue nhận ownership khi `offer` thành công, caller vẫn sở hữu và phải cleanup khi offer thất bại hoặc bị interrupt trước khi enqueue. Production cần xử lý shutdown/drain queue và worker failure. Không gọi blocking offer từ event-loop thread.

### 6.2. Không block event loop

Một event loop thường chịu trách nhiệm xử lý nhiều channel. Nếu một handler gọi `put()` hoặc `offer()` với thời gian chờ dài trên event loop, các channel khác dùng chung loop cũng bị chậm. Điều này làm network read/write và callback không tiến triển, có thể khiến chính consumer không giải phóng queue.

Trên event loop, thường dùng admission không block: `offer()` ngay lập tức, giảm read interest, giảm demand hoặc trả overload response. Công việc blocking nên được chuyển sang worker pool có giới hạn.

## 7. Backpressure phải truyền tới producer thực sự

Chỉ chặn một queue nội bộ không đủ nếu tầng trước vẫn tiếp tục đọc và tạo payload. Áp lực cần lan ngược qua từng ranh giới:

~~~text
Database / remote service
          ^
          | reduce demand / pause
API handler / message consumer
          ^
          | bounded admission
Application producer
          ^
          | queue capacity signal
Bounded queue
          |
          v
Consumer workers
          |
          v
Slow downstream
~~~

Ví dụ pipeline HTTP:

1. Database writer chậm, write queue tăng.
2. Writer queue đạt high watermark.
3. Application ngừng nhận thêm item hoặc giảm số request được phép vào.
4. HTTP handler trả 429/503 hoặc trì hoãn đọc request body theo protocol/server API.
5. Client giảm concurrency hoặc retry theo backoff.

Nếu tầng API chỉ trả response nhanh nhưng vẫn đọc hết body vào heap và enqueue không giới hạn, backpressure chưa được truyền tới nguồn gửi.

### 7.1. High watermark và low watermark

Có thể dùng hai ngưỡng:

- **High watermark:** khi queue đạt ngưỡng này, bật pause/reject/reduce demand.
- **Low watermark:** khi queue giảm dưới ngưỡng này, cho producer tiếp tục.

Hai ngưỡng khác nhau tạo hysteresis, tránh bật/tắt liên tục khi queue dao động quanh một điểm. Ví dụ high = 80% capacity và low = 50%; đây chỉ là giá trị minh họa, phải đo theo workload.

Đối với byte budget, watermark có thể áp dụng theo `queuedBytes`, không chỉ item count.

## 8. Các kiểu backpressure

### 8.1. Blocking backpressure

Producer chờ queue có capacity trước khi gửi item tiếp theo. Cách này đơn giản với worker thread chuyên dụng và BlockingQueue. Nhưng phải đặt timeout, tránh giữ connection/request thread quá lâu và không block event loop.

### 8.2. Demand-based backpressure

Consumer thông báo số item nó sẵn sàng nhận. Producer chỉ phát tối đa lượng demand đó. Reactive Streams sử dụng tín hiệu `request(n)` để consumer điều khiển số phần tử được phát tiếp.

Demand cần được giới hạn và quản lý đúng:

- Không request số lượng không giới hạn nếu downstream chưa có capacity.
- Không cộng dồn demand vượt giới hạn integer hoặc memory budget.
- Mỗi item phát ra phải giảm demand tương ứng.
- Khi cancel, publisher dừng phát item mới và cleanup tài nguyên pending theo contract.

### 8.3. Pause/resume source

Một số nguồn hỗ trợ tạm dừng đọc hoặc cấp message:

- Kafka consumer có thể pause/resume partition; cần tiếp tục poll theo yêu cầu client và quản lý offset/commit đúng semantics.
- Network server có thể tạm ngừng đọc channel hoặc giảm request concurrency.
- File producer có thể dừng đọc chunk tiếp theo.
- Stream client có thể giảm demand hoặc tạm dừng subscription nếu API hỗ trợ.

Pause chỉ hữu ích nếu dữ liệu vẫn được giữ an toàn ở nguồn và source có thể tiếp tục mà không mất item.

### 8.4. Load shedding

Nếu producer không thể pause và queue đã đầy, hệ thống có thể từ chối hoặc bỏ bớt công việc:

- Reject request mới với 429/503 và `Retry-After` nếu phù hợp.
- Drop telemetry hoặc sample log theo policy.
- Coalesce nhiều state update cùng key thành một.
- Bỏ task đã hết deadline.
- Chuyển công việc sang durable broker/storage nếu cần bảo đảm không mất.

Không drop command hoặc event nghiệp vụ quan trọng nếu semantics yêu cầu xử lý exactly-once/at-least-once. Phải xác định durability, retry và idempotency trước khi chọn drop policy.

## 9. TCP flow control không thay thế application backpressure

TCP receive window điều tiết lượng byte mà peer có thể gửi dựa trên khả năng nhận ở tầng TCP/kernel. Nó không biết ứng dụng đã xử lý message hay chưa.

Một server có thể đọc dữ liệu từ socket rất nhanh rồi đẩy vào một application queue không giới hạn. Kernel receive buffer được giải phóng nên TCP vẫn cho client gửi tiếp, trong khi heap của ứng dụng tiếp tục tăng.

Để truyền áp lực tới client:

- Giới hạn lượng data ứng dụng đọc trước.
- Pause socket read khi downstream queue đạt high watermark.
- Giới hạn request body và số request in-flight.
- Dùng protocol-level flow control/demand khi có.
- Reject sớm nếu không thể nhận thêm.

TCP flow control bảo vệ receive buffer ở tầng transport. Application backpressure bảo vệ queue, heap, worker và downstream capacity.

## 10. Queue và executor cần được sizing cùng nhau

Executor thường có worker count và work queue. Nếu worker xử lý chậm nhưng queue không giới hạn, số Runnable và payload được capture có thể tăng liên tục.

Các tham số cần xem cùng nhau:

- Số worker và service time.
- Queue capacity theo item và byte.
- Admission timeout hoặc rejection policy.
- Task deadline và cancellation.
- Số request/producer đồng thời.
- Tài nguyên mỗi task giữ trong lúc chờ.

Tăng số worker không luôn tăng throughput. Nếu worker chủ yếu chờ cùng một database hoặc service đã bão hòa, thêm worker có thể làm tăng contention và số connection đang giữ.

### 10.1. Caller-runs có thể tạo áp lực ngược

Caller-runs policy làm thread submit thực thi task khi executor queue đầy. Điều này giảm tốc producer nếu thread đó có thể block an toàn. Nhưng nếu submit xảy ra trên event loop, UI thread hoặc request dispatcher, nó có thể làm nghẽn toàn bộ luồng điều phối.

Chỉ dùng caller-runs khi biết rõ thread submit và thời gian task. Với event loop, thường nên reject hoặc pause source.

## 11. Deadline và loại bỏ task đã hết hạn

Task chờ lâu có thể không còn giá trị khi tới lượt xử lý. Ví dụ request tìm kiếm có deadline 1 giây nhưng đã nằm trong queue 4 giây. Consumer tiếp tục xử lý task đó sẽ tiêu tốn capacity cho kết quả không còn dùng được.

Task nên mang deadline tuyệt đối hoặc thời gian còn lại:

- Kiểm tra deadline trước khi enqueue.
- Kiểm tra lại khi dequeue.
- Truyền remaining deadline xuống database/HTTP call.
- Cancel operation downstream khi hết hạn nếu API hỗ trợ.
- Cleanup payload và reservation khi task bị loại.

Không chỉ đặt timeout cho thời gian xử lý. Queue wait cũng tiêu thụ deadline của request.

### 11.1. Deadline khác timeout của từng bước

Một request có tổng deadline 3 giây. Nó có thể dành 500 ms chờ queue, 1 giây gọi database và phần còn lại để serialize/response. Nếu mỗi bước tự đặt timeout 3 giây, tổng thời gian có thể vượt xa deadline nghiệp vụ.

Truyền một deadline chung và tính remaining time cho từng bước giúp tránh giữ task đã hết hạn ở downstream.

## 12. Fairness khi có nhiều producer

Một producer nóng có thể chiếm toàn bộ queue capacity và khiến producer khác không còn slot. Đây là starvation dù tổng consumer capacity vẫn có.

Biện pháp:

- Queue riêng theo tenant/workload class với tổng byte cap chung.
- Per-producer quota và global cap.
- Weighted fair scheduling.
- Giới hạn số task liên tiếp từ một producer.
- Ưu tiên task theo deadline hoặc class có quy tắc rõ.

Không tạo một queue riêng cho mỗi tenant mà không tính tổng capacity; hàng trăm queue nhỏ có thể cộng lại vượt memory budget.

## 13. Khi nào cần durable queue?

In-memory queue mất dữ liệu khi process restart hoặc crash. Nó phù hợp với công việc có thể retry từ request, cache hoặc nguồn khác. Nếu task phải sống qua restart, cần durable broker/log/storage.

Durable queue vẫn cần backpressure:

- Giới hạn producer publish rate theo broker capacity.
- Giới hạn consumer prefetch/in-flight message.
- Quản lý retry topic/dead-letter queue.
- Không commit offset/ack trước khi xử lý đạt semantics yêu cầu.
- Giới hạn payload và thời gian lưu trữ.

Chuyển backlog từ heap sang broker không làm overload biến mất; nó chuyển nơi giữ dữ liệu và thêm yêu cầu về disk, retention, replication và consumer lag.

## 14. Metrics để phát hiện producer-consumer imbalance

| Metric | Ý nghĩa |
|---|---|
| Enqueue/arrival rate | Producer tạo bao nhiêu item mỗi giây |
| Dequeue/completion rate | Consumer hoàn tất bao nhiêu item mỗi giây |
| Queue depth | Số item đang chờ |
| Queue bytes | Tổng retained bytes đang chờ |
| Oldest item age | Tuổi của item chờ lâu nhất |
| Queue wait p50/p95/p99 | Thời gian chờ trước khi xử lý |
| Service time p50/p95/p99 | Thời gian consumer xử lý |
| Active workers | Số worker đang thực thi |
| Idle workers | Số worker đang rảnh |
| Rejection/drop count | Số item không được nhận hoặc bị loại |
| Producer pause duration | Thời gian producer bị backpressure |
| Deadline expiration | Số task hết hạn trước khi bắt đầu |

Đo cả rate và depth. Queue depth đang cao nhưng giảm dần nghĩa là consumer đang drain backlog; queue depth thấp nhưng arrival rate vừa tăng nhanh có thể báo trước overload. `oldest item age` thường cho biết trải nghiệm chờ rõ hơn một snapshot depth.

Không chỉ xem CPU. Queue có thể tăng khi consumer chờ database, network hoặc lock dù CPU thấp. Ghép queue metrics với thread dump, executor state, DB pool wait và downstream latency.

## 15. Quy trình xử lý queue tăng liên tục

1. Đo arrival rate và completion rate cùng đơn vị.
2. Xem queue depth, queued bytes và oldest item age theo thời gian.
3. Đo queue wait và service time p50/p95/p99.
4. Xác định consumer chậm do CPU, GC, lock, database, network hay I/O.
5. Kiểm tra task có giữ buffer, connection, request context hoặc object graph lớn không.
6. Xác minh queue có giới hạn item count và byte.
7. Bật high/low watermark hoặc demand-based pause.
8. Giảm producer concurrency hoặc reject sớm khi không còn capacity.
9. Loại task đã hết deadline và cleanup payload.
10. Kiểm tra fairness giữa producer/tenant.
11. Nếu cần giữ task qua restart, chuyển sang durable queue với consumer lag budget.
12. Xác nhận backlog giảm, oldest age phục hồi và memory/worker/pool metrics ổn định.

Đừng chỉ tăng queue size để làm pending count trông ít nguy hiểm hơn. Nếu completion rate không tăng, queue mới chỉ cho phép hệ thống giữ thêm công việc và làm latency cao hơn.

## 16. Load test và fault test

Kiểm thử các tình huống:

1. Producer và consumer cùng tốc độ trong thời gian dài.
2. Burst ngắn rồi producer trở về mức bình thường.
3. Arrival rate cao hơn service rate kéo dài.
4. Consumer chậm do database/network latency.
5. Một số task có payload lớn hơn nhiều task khác.
6. Queue đạt high watermark và producer pause/resume.
7. Queue đầy và rejection/drop policy được kích hoạt.
8. Task hết deadline khi đang chờ.
9. Một producer nóng cạnh tranh với nhiều producer nhỏ.
10. Consumer crash/restart và queue drain.
11. Cancellation và shutdown khi queue còn item.
12. Durable broker bị chậm hoặc consumer lag tăng.

Đo throughput, queue wait, oldest age, queued bytes, heap/direct memory, worker utilization, rejection và downstream saturation. Sau test, xác nhận queue drain về baseline và mọi payload/resource của task bị drop hoặc cancel đã được cleanup.

## 17. Những sai lầm thường gặp

1. **Tăng queue để sửa throughput:** queue lớn không tăng service capacity.
2. **Queue không giới hạn:** backlog có thể chiếm hết heap/off-heap.
3. **Chỉ giới hạn item count:** payload lớn vẫn vượt byte budget.
4. **Block event loop khi queue đầy:** ngăn các channel khác tiến triển.
5. **Dùng caller-runs ở thread điều phối:** task nặng làm nghẽn event loop/request dispatcher.
6. **Chỉ đo queue depth:** bỏ qua queue wait, oldest age và byte size.
7. **Không truyền backpressure tới nguồn:** application queue bị chặn nhưng producer vẫn đọc và materialize payload.
8. **Nhầm TCP flow control với application backpressure:** kernel receive window không biết task đã được xử lý.
9. **Không có deadline:** task đã vô dụng vẫn chiếm worker và downstream capacity.
10. **Pause source nhưng không resume đúng lúc:** throughput bị giảm vĩnh viễn hoặc message không được consume.
11. **Drop task không cleanup:** buffer/lease vẫn bị giữ.
12. **Tăng worker khi DB đã bão hòa:** tăng contention và pool starvation.
13. **Một producer chiếm toàn queue:** producer khác bị starvation.
14. **Chuyển sang durable queue rồi bỏ qua consumer lag:** backlog vẫn tăng, chỉ nằm ở broker.
15. **Không test overload kéo dài:** chỉ test burst ngắn nên bỏ sót queue không ổn định.

## 18. Checklist producer-consumer và backpressure

- Đo arrival rate và completion/service rate.
- Queue có giới hạn item count và retained bytes.
- Capacity được chọn theo latency, burst và memory budget.
- Có high/low watermark hoặc demand-based flow control.
- Backpressure được truyền tới nguồn producer có thể điều khiển.
- Event loop không bị block khi queue đầy.
- Rejection/drop/coalesce policy phù hợp semantics nghiệp vụ.
- Task có deadline và được loại nếu hết hạn.
- Cancellation/drop/shutdown giải phóng payload và resource lease.
- Fairness hoặc quota bảo vệ nhiều producer/tenant.
- Executor worker count và queue capacity được sizing cùng nhau.
- TCP flow control được phân biệt với application-level backpressure.
- Durable queue có retention, consumer lag và retry budget.
- Metrics gồm queue depth/bytes, oldest age, wait/service time và rejection.
- Load test bao gồm burst, sustained overload, slow consumer và recovery.
- Sau khi tải giảm, queue drain về baseline mà không còn resource bị giữ.

Producer-consumer imbalance là bài toán tốc độ và capacity. Queue bounded giúp giới hạn lượng công việc được nhận; backpressure đưa tín hiệu thiếu capacity về producer; deadline và load shedding loại công việc không còn hữu ích. Khi các lớp này được phối hợp với byte budget, fairness và metrics, hệ thống hấp thụ burst có kiểm soát mà không biến backlog thành memory leak hoặc latency kéo dài.
