# Deadlock, livelock và starvation

Một hệ thống có thể còn process, thread và node đang chạy nhưng vẫn không hoàn thành công việc. Một nhóm thread có thể chờ nhau vô hạn; nhiều worker có thể liên tục nhường, retry hoặc đổi trạng thái nhưng không ai tiến gần đến kết quả; một request có thể luôn bị các request khác vượt lên và không bao giờ nhận được tài nguyên. Ba tình huống này lần lượt là **deadlock**, **livelock** và **starvation**.

Chúng đều làm giảm khả năng tiến triển (progress), nhưng cơ chế và cách xử lý khác nhau. Deadlock là vòng chờ không thể tự giải quyết; livelock là hệ thống vẫn hoạt động nhưng liên tục thực hiện hành động không tạo ra tiến triển hữu ích; starvation là một công việc bị trì hoãn vô hạn hoặc quá lâu vì tài nguyên liên tục được cấp cho công việc khác. Nếu chỉ nhìn CPU hoặc trạng thái process, có thể bỏ sót cả ba dạng lỗi.

Trong kiểm thử độ tin cậy, cần chứng minh các thao tác quan trọng tiếp tục hoàn tất dưới tải đồng thời, contention, timeout, retry và lỗi dependency. Bài học này thuộc chương **Đồng thời và tranh chấp** của module **kiểm thử độ tin cậy**, tập trung vào **Deadlock, livelock và starvation**. Mục tiêu là nhận diện điều kiện gây kẹt, đo tiến triển và công bằng, thiết kế fault injection có kiểm soát, rồi xác minh hệ thống giải phóng tài nguyên và phục hồi theo SLI/SLO cùng RTO/RPO.

## 1. Ba dạng mất tiến triển

### 1.1. Deadlock

Deadlock xảy ra khi hai hoặc nhiều tiến trình giữ tài nguyên mà tiến trình khác cần, đồng thời chờ tài nguyên do bên kia giữ. Các bên tạo thành một vòng chờ; không bên nào có thể tiếp tục nếu không có can thiệp bên ngoài hoặc cơ chế phát hiện và phá deadlock.

Ví dụ:
- Thread A giữ lock L1 và chờ L2.
- Thread B giữ lock L2 và chờ L1.
- A không thể lấy L2 vì B đang giữ.
- B không thể lấy L1 vì A đang giữ.

Cả hai thread đều đang chờ. CPU có thể thấp, queue có thể còn việc và health endpoint có thể vẫn trả lời, nhưng chức năng sử dụng hai lock đó không thể hoàn tất.

### 1.2. Livelock

Livelock xảy ra khi các thành phần vẫn hoạt động và thay đổi trạng thái, nhưng hành động của chúng liên tục ngăn nhau tiến triển. Khác deadlock, hệ thống không đứng yên: thread có thể nhả lock, retry, đổi hướng hoặc lùi lại; tuy nhiên không có công việc hữu ích nào hoàn tất.

Ví dụ, hai worker cùng phát hiện xung đột, cùng nhả tài nguyên để nhường bên kia, rồi cùng thử lại đúng lúc. Chu kỳ nhường và thử lại lặp lại liên tục. CPU có thể cao và log có rất nhiều hoạt động, nhưng throughput của thao tác quan trọng gần bằng không.

### 1.3. Starvation

Starvation xảy ra khi một công việc không được cấp tài nguyên hoặc không được lên lịch trong thời gian cần thiết, vì các công việc khác liên tục chiếm ưu tiên. Công việc bị đói có thể vẫn ở trạng thái runnable hoặc queued, nhưng không nhận đủ CPU, lock, connection, worker slot hoặc quota để hoàn tất.

Ví dụ, một request có độ ưu tiên thấp liên tục đứng sau các request ưu tiên cao. Hệ thống xử lý hàng nghìn request khác, nhưng request đó chờ mãi. Đây là vấn đề fairness và scheduling, không nhất thiết là deadlock.

### 1.4. So sánh nhanh

| Thuộc tính | Deadlock | Livelock | Starvation |
|---|---|---|---|
| Thành phần có tiếp tục hoạt động? | Các bên thường bị block/chờ | Có, liên tục đổi trạng thái | Hệ thống khác vẫn tiến triển |
| Công việc liên quan có hoàn tất? | Không, nếu vòng chờ không bị phá | Không hoặc rất ít | Một số công việc bị trì hoãn vô hạn |
| CPU | Có thể thấp | Có thể cao | Có thể bình thường hoặc cao |
| Dấu hiệu cốt lõi | Vòng chờ tài nguyên | Hoạt động lặp không tạo progress | Thiếu cơ hội nhận tài nguyên |
| Phạm vi | Thường liên quan nhóm tài nguyên và waiter | Thường liên quan phối hợp/retry | Có thể ảnh hưởng một lớp ưu tiên hoặc một request |
| Cách xử lý chính | Phá vòng chờ, timeout, detection/recovery | Randomization, backoff, coordination | Fair scheduling, aging, quota và giới hạn chờ |

Một hệ thống có thể gặp nhiều dạng cùng lúc. Ví dụ, deadlock trong một nhóm transaction có thể khiến các transaction khác phải chờ và bị starvation; retry tự động sau deadlock có thể tạo livelock ở tầng ứng dụng.

## 2. Deadlock và bốn điều kiện Coffman

Deadlock cổ điển có thể xảy ra khi đồng thời tồn tại bốn điều kiện:

1. **Mutual exclusion:** tài nguyên không thể được nhiều bên sử dụng đồng thời theo cách đang yêu cầu.
2. **Hold and wait:** một bên giữ ít nhất một tài nguyên trong khi chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị thu hồi cưỡng bức an toàn; bên giữ phải tự giải phóng.
4. **Circular wait:** tồn tại vòng chờ, mỗi bên chờ tài nguyên do bên tiếp theo giữ.

Bốn điều kiện này thường được gọi là các điều kiện Coffman. Muốn ngăn deadlock, thiết kế có thể loại bỏ ít nhất một điều kiện. Trong thực tế, cách phù hợp phụ thuộc vào semantics của tài nguyên và chi phí đồng bộ.

### 2.1. Mutual exclusion

Lock, mutex, row lock, file lock hoặc exclusive lease thường bảo đảm chỉ một bên được truy cập một tài nguyên tại một thời điểm. Nếu tài nguyên thực sự cần độc quyền, khó có thể loại bỏ mutual exclusion.

Có thể giảm phạm vi khóa bằng cách:
- Chia nhỏ tài nguyên hoặc lock granularity.
- Dùng immutable data hoặc copy-on-write.
- Dùng atomic operation thay cho lock rộng.
- Chỉ khóa phần state cần bảo vệ.
- Tách thao tác đọc và ghi khi semantics cho phép.

Không được bỏ mutual exclusion nếu điều đó làm hỏng invariant dữ liệu.

### 2.2. Hold and wait

Một thread giữ lock A trong khi chờ lock B tạo điều kiện hold-and-wait. Có thể giảm rủi ro bằng cách:
- Lấy tất cả tài nguyên cần thiết trước khi bắt đầu, nếu có thể.
- Không giữ lock trong lúc gọi network hoặc chờ user input.
- Giải phóng tài nguyên trước khi chờ dependency.
- Dùng transaction ngắn và ranh giới commit rõ.
- Tách bước tính toán không cần lock khỏi critical section.

Cách này có thể giảm concurrency hoặc cần thiết kế lại workflow. Hãy đo trade-off thay vì chỉ áp dụng máy móc.

### 2.3. No preemption

Một số tài nguyên không thể thu hồi giữa thao tác mà không làm hỏng state. Tuy nhiên, có thể dùng timeout, cancellation hoặc transaction abort để yêu cầu bên giữ tự giải phóng.

Ví dụ:
- Database có thể chọn một transaction làm deadlock victim và rollback.
- Một lock có thể có lease expiry, nhưng cần fencing để owner cũ không tiếp tục ghi.
- Một request có thể bị cancel khi deadline hết, nhưng cancellation phải truyền đến thao tác đang giữ tài nguyên.

Thu hồi lock chỉ bằng cách xóa key hoặc hết lease mà không fencing có thể tạo hai owner cùng nghĩ mình có quyền.

### 2.4. Circular wait

Một cách phổ biến để ngăn circular wait là áp dụng thứ tự lấy lock toàn cục. Nếu mọi code path luôn lấy L1 trước L2 trước L3, vòng chờ giữa các lock đó không thể hình thành theo thứ tự ngược.

Ví dụ:
- Quy định thứ tự: account lock trước inventory lock.
- Mọi transaction phải tuân theo thứ tự đó.
- Code path nào cần nhiều lock phải sắp xếp theo cùng thứ tự.
- Lock mới phải được thêm vào thứ tự chung và review tất cả caller.

Thứ tự lock cần được ghi thành quy ước có thể kiểm tra. Một nhánh code ngoại lệ lấy lock theo thứ tự ngược vẫn có thể tạo deadlock.

## 3. Wait-for graph và cách đọc vòng chờ

Wait-for graph biểu diễn quan hệ chờ giữa các transaction hoặc thread. Mỗi node là một đơn vị thực thi; cạnh A → B nghĩa là A đang chờ tài nguyên do B giữ.

Nếu đồ thị có chu trình, có thể tồn tại deadlock trong mô hình lock tương ứng. Ví dụ:

~~~text
Transaction A holds Lock-1, waits for Lock-2
Transaction B holds Lock-2, waits for Lock-1

A -> B
B -> A

Cycle: A -> B -> A
~~~

Với nhiều transaction, chu trình có thể dài hơn hai node. Cần biết cạnh biểu diễn chính xác điều gì: lock ownership, resource wait, dependency wait hay lease ownership. Một graph thiếu thông tin về resource và mode có thể dẫn đến kết luận sai.

### 3.1. Wait-for graph trong database

Database có thể theo dõi lock owner và waiter. Khi phát hiện cycle, engine có thể chọn một transaction làm victim, rollback và cho transaction còn lại tiếp tục.

Cần thu thập:
- Transaction ID và session ID.
- Resource/table/row/index đang bị khóa.
- Lock mode và wait mode.
- Transaction age.
- Query hoặc statement đang thực thi.
- Deadlock graph do database cung cấp.
- Victim được chọn và kết quả rollback.
- Retry ở application layer.

Deadlock victim không nhất thiết là transaction mới nhất trong mọi database. Cách chọn phụ thuộc engine, chi phí rollback và cấu hình.

### 3.2. Wait-for graph trong process

Trong ứng dụng, thread dump hoặc lock monitor có thể cho biết:
- Thread nào giữ monitor/mutex.
- Thread nào đang chờ lock.
- Stack trace tại điểm chờ.
- Owner thread và waiter thread.
- Thời gian thread đã blocked.
- Quan hệ giữa lock và call stack.

Thread dump ở một thời điểm có thể chỉ là snapshot. Để xác nhận deadlock, lấy nhiều snapshot theo thời gian hoặc dùng runtime deadlock detector nếu nền tảng hỗ trợ.

## 4. Deadlock trong ứng dụng đa luồng

### 4.1. Ví dụ hai lock lấy ngược thứ tự

~~~java
// Thread A
synchronized (accountLock) {
    synchronized (inventoryLock) {
        updateOrder();
    }
}

// Thread B
synchronized (inventoryLock) {
    synchronized (accountLock) {
        updateInventory();
    }
}
~~~

Nếu Thread A giữ accountLock và Thread B giữ inventoryLock, mỗi thread có thể chờ lock còn lại. Cả hai không đi đến phần update.

Cách sửa phổ biến là thống nhất thứ tự lấy lock:

~~~java
// Both paths acquire accountLock before inventoryLock.
synchronized (accountLock) {
    synchronized (inventoryLock) {
        performUpdate();
    }
}
~~~

Ví dụ chỉ minh họa thứ tự. Trong code thật, cần xem mọi caller, nested call, callback và lock được lấy gián tiếp.

### 4.2. Lock trong callback và re-entrancy

Một callback có thể gọi lại code lấy cùng lock hoặc lock khác. Nếu lock không reentrant hoặc callback gọi sang component có thứ tự lock khác, deadlock có thể xuất hiện dù mỗi hàm riêng lẻ trông an toàn.

Cần review:
- Callback được gọi khi đang giữ lock hay sau khi nhả lock?
- Listener có gọi ngược vào object phát event không?
- Có lock được giữ qua future/promise await không?
- Có đồng bộ giữa event loop và thread pool không?
- Có khóa cùng object theo thứ tự khác nhau giữa hai code path không?

Không gọi code bên ngoài khi đang giữ lock nếu có thể tránh, vì thời gian thực thi và thứ tự lock của callback thường khó kiểm soát.

### 4.3. Deadlock do chờ future hoặc executor

Một lỗi thường gặp là task chạy trên executor có số worker hữu hạn, sau đó submit task con vào cùng executor và block chờ kết quả. Nếu tất cả worker đều làm như vậy, task con không có worker để chạy.

Ví dụ:
- Pool có 4 worker.
- 4 task cha chiếm cả 4 worker.
- Mỗi task cha submit một task con vào cùng pool rồi gọi wait.
- 4 task con nằm trong queue, không thể bắt đầu.
- 4 task cha chờ vô hạn.

Đây là thread starvation/deadlock do cấu trúc executor. Cách xử lý có thể là tránh blocking wait, dùng async composition, tách executor, bảo đảm capacity hoặc thiết kế task không chiếm worker trong lúc chờ task con.

## 5. Deadlock trong database và transaction

Transaction có thể giữ lock trên nhiều row hoặc table. Hai transaction cập nhật cùng tập tài nguyên theo thứ tự khác nhau có thể deadlock.

Ví dụ:
- Transaction A khóa row customer rồi chờ row account.
- Transaction B khóa row account rồi chờ row customer.

Cả hai transaction đều giữ lock cần thiết cho transaction kia. Database có thể phát hiện cycle và rollback một transaction.

Các yếu tố làm deadlock dễ xuất hiện:
- Transaction dài.
- Cập nhật nhiều bảng theo thứ tự khác nhau.
- Index hoặc foreign key tạo thêm lock ngầm.
- Query range scan hoặc predicate lock.
- Batch update lớn.
- Isolation level và access pattern.
- Concurrent job chạy cùng dữ liệu.
- Retry toàn transaction mà không có jitter.

Biện pháp giảm:
- Thống nhất thứ tự cập nhật row/table.
- Giữ transaction ngắn.
- Dùng index phù hợp để giảm phạm vi scan/lock.
- Tránh chờ network hoặc user input bên trong transaction.
- Chia batch theo key order.
- Retry deadlock victim có giới hạn và backoff.
- Dùng idempotency để bảo vệ side effect ngoài database.

Không giảm isolation level chỉ để loại deadlock nếu điều đó làm mất consistency cần thiết. Hãy xác định invariant dữ liệu trước khi thay đổi isolation.

## 6. Deadlock phân tán và dependency cycle

Deadlock không chỉ xảy ra với mutex trong một process. Các service có thể tạo vòng chờ qua network.

Ví dụ:
- Service A giữ một reservation và chờ Service B xác nhận.
- Service B giữ một resource khác và gọi lại Service A.
- Mỗi service chờ kết quả của bên kia trong khi không giải phóng resource đã giữ.

Một dạng khác là hai workflow giữ lease hoặc semaphore ở các service khác nhau theo thứ tự ngược. Network timeout không tự động phá deadlock nếu server vẫn giữ tài nguyên sau khi client bỏ cuộc.

Cần kiểm tra:
- Distributed lock hoặc lease owner.
- Request/response dependency graph.
- Transaction giữ resource qua RPC.
- Timeout propagation và cancellation.
- Saga/workflow state.
- Fencing token và lease expiry.
- Orphaned operation sau client disconnect.

Thiết kế thường an toàn hơn khi không giữ resource độc quyền qua một network call dài. Nếu cần phối hợp nhiều service, dùng workflow state, reservation có TTL, idempotency và compensation rõ ràng.

## 7. Livelock: hoạt động liên tục nhưng không tiến triển

Livelock thường xuất hiện khi các thành phần phản ứng với nhau theo cùng một policy. Mỗi bên cố nhường hoặc retry để tránh xung đột, nhưng hành động đồng bộ làm xung đột tái diễn.

Ví dụ:
- Worker A và B cùng thấy lock bận.
- Cả hai nhả tài nguyên, đợi một khoảng cố định.
- Cả hai thức dậy cùng lúc và tranh lock.
- Một bên lại nhường, bên kia cũng nhường theo cùng policy.
- Chu kỳ lặp lại.

Livelock có thể tạo CPU cao, nhiều log, nhiều retry và network traffic, trong khi throughput thấp.

### 7.1. Nguyên nhân phổ biến

- Retry ngay hoặc dùng cùng backoff cố định.
- Hai client đồng bộ theo cùng timer.
- Thuật toán tranh chấp không có randomization.
- Hai worker liên tục rollback và thử lại cùng thứ tự.
- Circuit breaker hoặc leader election phản ứng qua lại.
- Lock acquisition policy khiến các bên cùng nhường.
- Optimistic concurrency conflict được retry ngay không có jitter.

### 7.2. Backoff và jitter

Backoff tăng thời gian chờ giữa các lần thử. Jitter thêm ngẫu nhiên để các client không đồng bộ trở lại.

Ví dụ exponential backoff có giới hạn:

~~~python
import random

def retry_delay(attempt, base_seconds=0.05, cap_seconds=2.0):
    exponential = min(cap_seconds, base_seconds * (2 ** attempt))
    return random.uniform(0, exponential)
~~~

Đây là ví dụ đơn giản. Trong hệ thống thật, retry phải có:
- Giới hạn attempt.
- Deadline tổng.
- Retry budget.
- Phân loại lỗi có thể retry.
- Idempotency cho side effect.
- Metric theo logical operation và attempt.
- Circuit breaker hoặc load shedding khi dependency suy giảm.

Backoff không giải quyết được mọi livelock. Nếu hai bên vẫn giữ state không tương thích hoặc protocol không có người điều phối, cần thay đổi thuật toán phối hợp.

### 7.3. Randomization và tie-breaking

Nếu hai node luôn chọn cùng hành động khi xung đột, chúng có thể lặp lại cùng kết quả. Randomized delay, deterministic tie-breaker theo node ID hoặc một coordinator có thẩm quyền có thể phá tính đồng bộ.

Trong leader election, randomized election timeout giúp giảm khả năng nhiều candidate tranh quyền cùng lúc. Nhưng cần giữ quorum, term/epoch và fencing; random delay không thay thế consensus.

## 8. Starvation: một công việc không bao giờ nhận đủ tài nguyên

Starvation có thể xảy ra ngay cả khi hệ thống tổng thể có throughput tốt. Một lớp request có thể hoàn tất nhanh, trong khi một lớp khác bị bỏ đói do priority, lock hoặc resource pool.

Ví dụ:
- Thread ưu tiên cao liên tục được scheduler chọn; thread ưu tiên thấp không chạy.
- Request nhỏ luôn vượt lên trước request dài trong queue.
- Một worker liên tục lấy message mới mà không công bằng giữa partition.
- Một transaction dài liên tục bị transaction ngắn hơn làm victim.
- Một tenant chiếm gần hết connection pool.
- Reader liên tục được ưu tiên khiến writer không lấy được lock.

### 8.1. Starvation do priority scheduling

Priority scheduling có thể bảo vệ latency của công việc quan trọng, nhưng nếu ưu tiên cao luôn có việc mới, mức ưu tiên thấp có thể không bao giờ được chạy.

Cách giảm:
- Aging: tăng dần priority theo thời gian chờ.
- Weighted fair queueing.
- Giới hạn tỷ lệ tài nguyên cho mỗi lớp.
- Deadline-aware scheduling.
- Admission control theo tenant hoặc workload class.
- Bảo đảm một phần worker/connection cho công việc nền thiết yếu.

Cần kiểm tra cả fairness và SLO. Công bằng tuyệt đối không phải lúc nào cũng là mục tiêu; nhưng công việc thấp ưu tiên cần có giới hạn chờ hoặc policy bỏ/expire rõ ràng.

### 8.2. Starvation do lock

Một lock không công bằng có thể liên tục cấp quyền cho thread mới đến, trong khi waiter cũ chờ mãi. Một writer có thể bị starvation nếu reader được ưu tiên liên tục.

Các lựa chọn:
- Fair lock hoặc FIFO queue lock.
- Reader-writer lock có policy ngăn writer đói.
- Giới hạn thời gian giữ lock.
- Chia nhỏ critical section.
- Theo dõi wait age và số lần bị vượt.
- Thiết kế read/write path phù hợp với tỷ lệ tải.

Fair lock có thể giảm throughput hoặc tăng contention; cần đo trên workload thực tế.

### 8.3. Starvation do connection pool và tenant contention

Nếu một nhóm request giữ connection lâu hoặc chiếm concurrency limit, tenant khác có thể chờ quá lâu. Pool tổng thể chưa chắc đầy ở mọi thời điểm, nhưng một nhóm có thể chiếm các slot được chia sẻ.

Có thể dùng:
- Pool hoặc semaphore theo dependency/workload class.
- Per-tenant concurrency limit.
- Queue có fairness.
- Request deadline và expiry.
- Giới hạn connection hold duration.
- Admission control khi một nhóm vượt quota.

Không chỉ nhìn pool utilization tổng thể; cần phân tích theo tenant, endpoint và class.

## 9. Phân biệt starvation với slow operation hợp lệ

Một công việc chậm không nhất thiết bị starvation. Một transaction có thể thực hiện phép tính lớn và cần thời gian; một queue message có thể có payload nặng. Starvation là thiếu cơ hội nhận tài nguyên hoặc tiến triển vì policy/contender.

Để phân biệt, theo dõi:
- Thời gian chờ trước khi được cấp tài nguyên.
- Thời gian thực thi sau khi đã được cấp.
- Số lần bị vượt bởi công việc khác.
- Priority và scheduling decision.
- Tài nguyên có được cấp cho lớp khác trong cùng thời gian không.
- Công việc có thể tiến triển nếu được cấp tài nguyên hay đang chờ dependency khác.

Nếu wait time tăng nhưng execution time ổn định, có thể là scheduling/queue contention. Nếu execution time tăng, có thể dependency hoặc công việc tự nó chậm. Nếu cả hai tăng, có thể có nhiều nguyên nhân.

## 10. Timeout, cancellation và phục hồi tài nguyên

Timeout giúp giới hạn thời gian chờ nhưng không tự giải phóng tài nguyên. Khi caller timeout, operation ở server có thể vẫn tiếp tục, giữ lock, connection hoặc worker.

Cần kiểm tra:
- Deadline được truyền đến tầng dưới không?
- Query có bị cancel khi request hết hạn không?
- Cancellation có được xác nhận hay chỉ gửi tín hiệu?
- Transaction có rollback và nhả lock không?
- Connection có được trả về pool không?
- Worker có bỏ task hết hạn trong queue không?
- Retry có bắt đầu trước khi attempt cũ kết thúc không?
- Có operation orphaned sau client disconnect không?

Một hệ thống có thể trông như đã timeout với client nhưng vẫn giữ tài nguyên phía server. Điều này có thể biến quá tải ngắn thành starvation hoặc deadlock kéo dài.

### 10.1. Deadline thay vì timeout độc lập

Một logical request nên có deadline tổng. Mỗi tầng dùng phần thời gian còn lại, không cấp lại toàn bộ timeout ở mỗi lần gọi.

~~~text
deadline = monotonic_now() + request_budget

before_each_wait:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        cancel_or_abort_operation()
    else:
        wait_for_resource(timeout = remaining)
~~~

Monotonic clock phù hợp để đo elapsed time và tính deadline trong cùng process. Không dùng wall-clock timestamp để trừ duration vì đồng hồ hệ thống có thể được điều chỉnh.

## 11. Phát hiện và xử lý deadlock

### 11.1. Detection

Có thể phát hiện deadlock bằng:
- Runtime deadlock detector.
- Thread dump và lock ownership.
- Database deadlock graph.
- Wait-for graph.
- Lock wait timeout.
- Transaction age và blocked session monitoring.
- Distributed tracing để thấy vòng gọi.
- Alert khi progress rate bằng không trong khi queue còn việc.

Timeout là tín hiệu hữu ích nhưng không chứng minh deadlock. Một dependency chậm cũng có thể làm wait timeout. Cần kết hợp graph/ownership và progress evidence.

### 11.2. Recovery

Các lựa chọn:
- Abort một transaction và retry an toàn.
- Hủy một task và giải phóng lock.
- Restart một worker bị kẹt nếu state có thể phục hồi.
- Thu hồi lease bằng protocol và fencing.
- Tách hoặc sửa thứ tự lock.
- Dùng compensation cho side effect đã commit ở hệ thống khác.

Chọn victim cần xét chi phí rollback, mức ưu tiên, thời gian đã chạy và side effect. Không kill process tùy tiện nếu state chưa được lưu hoặc có thể tạo split-brain.

### 11.3. Deadlock victim và retry

Nếu database chọn một transaction làm victim, ứng dụng có thể retry. Nhưng retry mọi victim ngay lập tức có thể tạo livelock: các transaction cùng tranh tài nguyên và lặp lại cùng thứ tự.

Retry nên có:
- Giới hạn số lần.
- Backoff và jitter.
- Deadline tổng.
- Idempotency.
- Phân loại lỗi deadlock riêng.
- Metric theo transaction ID và attempt.

## 12. Phát hiện và xử lý livelock

Dấu hiệu livelock:
- CPU hoặc network activity cao nhưng throughput hữu ích thấp.
- Retry/rollback/lock release tăng bất thường.
- Cùng logical operation lặp lại cùng một trạng thái.
- Hai hoặc nhiều node luân phiên nhường nhau.
- State transition tăng nhanh nhưng không có completion.
- Circuit breaker, election hoặc route thay đổi liên tục.

Cách xử lý:
- Thêm jitter hoặc randomized tie-break.
- Giới hạn retry và deadline.
- Thêm coordinator hoặc token cho quyền tiến triển.
- Đặt backoff khác nhau theo identity.
- Giảm đồng bộ timer.
- Tách lỗi tạm thời khỏi lỗi không retry được.
- Đặt progress metric và circuit breaker ở đúng ranh giới.

Không chỉ tăng delay vô hạn. Backoff quá dài có thể biến livelock thành starvation hoặc làm RTO vượt mục tiêu.

## 13. Phát hiện và xử lý starvation

Theo dõi tuổi chờ (wait age) theo request class, tenant, priority, lock và resource pool. Nếu một nhóm có wait age tăng liên tục trong khi nhóm khác vẫn được phục vụ, cần điều tra fairness.

Các biện pháp:
- Aging để tăng ưu tiên theo thời gian chờ.
- Fair queue hoặc weighted scheduling.
- Quota tối thiểu cho lớp công việc thiết yếu.
- Per-tenant isolation.
- Giới hạn critical-section duration.
- Điều chỉnh reader/writer preference.
- Bounded queue và expiry policy.
- Admission control để tránh một lớp chiếm hết capacity.

Cần định nghĩa hành vi khi một công việc quá hạn: phục vụ, từ chối, bỏ, chuyển sang queue riêng hay báo lỗi. Đừng để công việc chờ vô hạn mà không có metric hoặc policy.

## 14. Thiết kế kiểm thử độ tin cậy

Một bài test nên bắt đầu từ một giả thuyết có thể đo, ví dụ:

“Khi nhiều request đồng thời cập nhật hai tài nguyên theo các thứ tự khác nhau, hệ thống không tạo deadlock kéo dài; nếu database abort một transaction, retry có giới hạn và không tạo side effect trùng; mọi request hợp lệ đều có thời gian chờ hữu hạn.”

Xác định trước:
- Critical journey và operation ID.
- Tài nguyên được tranh chấp: lock, row, connection, worker, queue hoặc lease.
- Số worker và concurrency.
- Workload mix và arrival rate.
- Timeout/deadline, retry policy và lock policy.
- Invariant dữ liệu.
- SLI/SLO và stop condition.
- Run ID, trace ID và evidence source.

Giữ load generator độc lập với hệ thống đang test. Nếu generator bị starvation hoặc quá tải, số request phát ra và kết quả throughput sẽ không còn đáng tin.

## 15. Kịch bản fault injection cho deadlock

| Kịch bản | Cách tạo trong môi trường thử | Điều cần xác minh |
|---|---|---|
| Hai lock ngược thứ tự | Hai worker lấy cùng hai lock theo thứ tự khác nhau | Detector phát hiện cycle; không kẹt vô hạn |
| Transaction row-lock cycle | Hai transaction cập nhật hai row theo thứ tự ngược | Database chọn victim; transaction còn lại hoàn tất |
| Long transaction | Giữ transaction/lock lâu có kiểm soát | Wait time, timeout và cancellation hoạt động |
| Executor self-wait | Task cha block chờ task con trong cùng pool hữu hạn | Phát hiện worker starvation/deadlock |
| Distributed lease cycle | Hai workflow giữ lease theo thứ tự ngược | Timeout/fencing phá vòng chờ an toàn |
| Cancellation failure | Caller timeout nhưng operation dưới vẫn giữ lock | Tài nguyên được release hoặc có cảnh báo orphan |
| Retry sau deadlock | Tạo contention lặp với nhiều transaction | Backoff/jitter ngăn retry đồng bộ |

Chỉ tạo deadlock có chủ đích trong môi trường cô lập, với tài nguyên test và timeout dừng rõ ràng. Không giữ lock production hoặc dữ liệu dùng chung để tái hiện lỗi.

## 16. Kịch bản fault injection cho livelock

| Kịch bản | Cách tạo trong môi trường thử | Điều cần xác minh |
|---|---|---|
| Hai worker nhường nhau | Đồng bộ hai worker cùng release/retry | Jitter hoặc tie-break tạo progress |
| Retry đồng bộ | Nhiều client cùng timeout và retry cùng lịch | Backoff/jitter phân tán attempt |
| Optimistic conflict loop | Nhiều writer cập nhật cùng version | Conflict có giới hạn và cuối cùng có commit |
| Circuit breaker dao động | Dependency trả success/failure xen kẽ | Half-open và retry không tạo vòng lặp |
| Leader election lặp | Heartbeat jitter quanh election timeout | Quorum và election policy ổn định |
| Lock reacquisition race | Waiter liên tục mất lock cho newcomer | Fairness hoặc aging ngăn không tiến triển |

Livelock cần được đo bằng progress, không chỉ bằng số hoạt động. Một hệ thống có nhiều retry nhưng vẫn có completion có thể đang degraded chứ chưa chắc livelock.

## 17. Kịch bản fault injection cho starvation

| Kịch bản | Cách tạo trong môi trường thử | Điều cần xác minh |
|---|---|---|
| Priority starvation | Duy trì luồng high-priority trong khi có low-priority work | Aging hoặc quota giúp low-priority tiến triển |
| Reader-writer contention | Liên tục thêm reader trong khi writer chờ | Writer được cấp lock trong giới hạn |
| Tenant monopolization | Một tenant tạo concurrency lớn | Per-tenant quota bảo vệ tenant khác |
| Queue head-of-line blocking | Đưa task dài trước task ngắn | Queue policy và deadline có hành vi rõ |
| Connection pool contention | Một workload giữ connection lâu | Các nhóm khác vẫn có capacity phù hợp |
| CPU scheduling pressure | Tạo runnable thread ưu tiên cao liên tục | Critical worker không bị đói ngoài SLO |
| Consumer partition skew | Một partition nhận tải lớn hơn hẳn | Fair assignment và lag alert phát hiện lệch |

Kịch bản cần định nghĩa fairness target theo workload. Không yêu cầu mọi request có cùng latency; yêu cầu là nhóm quan trọng không bị bỏ đói ngoài giới hạn đã chấp thuận.

## 18. Metric và bằng chứng cần thu thập

| Nhóm | Metric/evidence | Ý nghĩa |
|---|---|---|
| Progress | completed operations/sec, progress per logical operation | Công việc có thực sự hoàn tất không? |
| Lock | lock wait time, hold time, owner, waiter count | Ai giữ và ai chờ tài nguyên? |
| Deadlock | deadlock count, cycle graph, victim count | Có vòng chờ được xác nhận không? |
| Thread | blocked/waiting/runnable count, thread dump | Worker đang kẹt ở đâu? |
| Executor | active workers, queue depth, task age, rejection | Có worker starvation hoặc queue backlog không? |
| Database | transaction age, lock wait, deadlock graph, rollback | Transaction nào tạo contention? |
| Retry | attempts/logical operation, retry reason, backoff delay | Có livelock hoặc retry storm không? |
| Fairness | wait age p50/p95/p99/max theo class/tenant | Có nhóm bị bỏ đói không? |
| Resource | connection utilization, CPU, memory, semaphore permits | Tài nguyên nào đang giới hạn tiến triển? |
| Cancellation | cancel requested/acknowledged, orphan task count | Timeout có thực sự giải phóng tài nguyên? |
| Business | success rate, duplicate/missing side effect | Recovery có giữ đúng nghiệp vụ không? |
| Recovery | first progress, last fault, stable window, RTO | Dịch vụ phục hồi ổn định khi nào? |

Ghi timestamp UTC, Run ID, operation ID, thread/transaction ID, resource ID, owner/waiter và version. Với duration trong cùng process, dùng monotonic clock. Không so sánh trực tiếp monotonic timestamp giữa các host.

### 18.1. Đo fairness

Một chỉ số đơn giản là thời gian chờ lớn nhất hoặc p99 theo nhóm. Có thể bổ sung số lần một task bị vượt bởi task đến sau.

Fairness index như Jain's fairness index có thể dùng khi có các giá trị throughput/share không âm:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_i x_i)^2}{n\sum_i x_i^2}
\]

Giá trị gần 1 biểu thị phân bổ tương đối đồng đều giữa các nhóm được so sánh. Chỉ số này không thay thế SLO: phân bổ đồng đều vẫn có thể quá chậm cho tất cả, và fairness mong muốn có thể khác nhau theo priority.

## 19. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Không có deadlock không được phát hiện vượt quá detection budget.
- Deadlock victim được rollback và giải phóng lock trong giới hạn.
- Transaction hoặc operation còn lại tiếp tục hoàn tất.
- Retry có giới hạn, backoff và không tạo side effect trùng.
- Livelock scenario có progress hữu ích trở lại trong thời gian mục tiêu.
- Không có request class hoặc tenant bị starvation vượt wait-time budget.
- Lock, connection, worker và queue được giải phóng sau cancellation.
- Invariant dữ liệu được giữ sau abort, retry và recovery.
- Critical SLI/SLO đáp ứng hoặc degraded mode hoạt động đúng.
- Sau khi gỡ fault, throughput, queue age và wait time trở về stable window.
- RTO/RPO được đo từ evidence và nằm trong mục tiêu đã phê duyệt.

### Điều kiện dừng

- Deadlock lan ra ngoài tài nguyên thử nghiệm.
- Transaction hoặc side effect không thể đối soát.
- Data invariant bị vi phạm.
- Wait age vượt safety threshold.
- Retry amplification hoặc CPU/network activity vượt guardrail.
- Critical SLI vượt ngưỡng dừng.
- Cancellation không giải phóng tài nguyên và fault không thể gỡ an toàn.
- Test harness mất khả năng tạo tải hoặc thu thập bằng chứng tin cậy.

Dừng thí nghiệm trước khi sự cố lan ra ngoài phạm vi. Không chờ đến khi toàn bộ worker hoặc pool bị khóa.

## 20. Ví dụ: deadlock trong chuyển tiền

Một workflow chuyển tiền cập nhật hai tài khoản. Transaction A chuyển từ account 10 sang account 20; Transaction B chuyển từ account 20 sang account 10.

Nếu mỗi transaction khóa tài khoản nguồn trước:
- A khóa account 10.
- B khóa account 20.
- A chờ account 20.
- B chờ account 10.

Database có thể phát hiện deadlock và rollback một transaction. Nhưng ứng dụng cần xác minh:
- Transaction bị rollback không để lại debit một phần.
- Transaction còn lại có thể hoàn tất.
- Retry không tạo transfer trùng.
- Idempotency key gắn với logical transfer.
- Ledger debit/credit cân bằng.
- Số dư cuối cùng phù hợp với thứ tự commit.

Một cách ngăn circular wait là luôn khóa account theo ID tăng dần, bất kể hướng chuyển tiền. Cả hai transaction sẽ lấy lock account 10 trước rồi account 20 sau.

## 21. Ví dụ: livelock do optimistic concurrency

Hai worker cùng đọc record version 12. Cả hai tính toán bản cập nhật và thử ghi với điều kiện version vẫn là 12. Worker A ghi thành công, version tăng lên 13; worker B nhận conflict. Nếu B đọc lại ngay, A cũng có thể đã đọc version mới và thử ghi cùng thời điểm. Hai worker liên tục conflict theo một nhịp đồng bộ.

Cách giảm:
- Exponential backoff có jitter.
- Giới hạn retry và deadline.
- Phân vùng ownership theo key nếu phù hợp.
- Dùng queue tuần tự cho key có contention cao.
- Đo conflict rate và successful commit rate.
- Không retry thao tác không idempotent nếu kết quả trước chưa rõ.

Kết quả cần đo là số logical operations hoàn tất, không phải số lần compare-and-set được thực hiện.

## 22. Ví dụ: starvation của writer

Một hệ thống dùng reader-writer lock với ưu tiên reader. Khi traffic đọc liên tục, writer có thể không bao giờ lấy được lock vì luôn có reader mới đến.

Kịch bản test:
1. Tạo luồng reader liên tục.
2. Đưa một writer vào hàng chờ.
3. Tiếp tục tạo reader mới trong cửa sổ quan sát.
4. Đo writer wait age và số reader được cấp lock sau khi writer đã chờ.
5. Xác minh policy fairness hoặc writer preference có giới hạn thời gian chờ.
6. Sau khi tải dừng, xác minh writer hoàn tất và không có dữ liệu mất.

Không nên mặc định writer preference luôn tốt hơn reader preference. Nếu writer liên tục đến, reader có thể bị starvation. Cần chọn policy theo workload và giới hạn chờ của từng lớp.

## 23. Mẫu đặc tả thí nghiệm

~~~yaml
experiment_id: REL-CONCURRENCY-004
scenario: deadlock-livelock-starvation-under-contention
objective: Verify bounded waiting and forward progress under concurrent resource contention

scope:
  environment: isolated-reliability-test
  workload: account-transfer-and-background-jobs
  resource_set: test-accounts-and-test-locks
  run_id: REL-CONCURRENCY-004-R01

workload:
  concurrent_workers: 32
  logical_operations_per_second: 120
  operation_mix:
    - transfer
    - read-balance
    - background-reconcile
  duration_minutes: 15

contention:
  lock_order_variants: enabled
  hot_key_ratio: 0.20
  reader_writer_mix: 0.80
  queue_capacity: 500

faults:
  - type: controlled-lock-hold
    target: test-lock-set
    duration_seconds: 3
  - type: retry-conflict
    target: optimistic-update-path
    backoff: exponential-with-jitter

observations:
  - completed_logical_operations
  - lock_wait_p95
  - lock_wait_max
  - deadlock_cycle_count
  - deadlock_victim_count
  - blocked_thread_count
  - executor_queue_age
  - retry_attempts_per_operation
  - optimistic_conflict_rate
  - fairness_by_workload_class
  - duplicate_transfer_count
  - ledger_invariant_violations
  - recovery_stable_window

acceptance:
  - No unresolved deadlock remains after the detection budget
  - Aborted transactions release all held resources
  - Retry does not duplicate a logical transfer
  - Every eligible workload class progresses within its wait budget
  - Useful throughput recovers after fault removal
  - Ledger invariants remain valid
  - Critical SLI and recovery targets are met

stop_conditions:
  - Any ledger invariant is violated
  - Deadlock escapes the test resource set
  - Wait age exceeds the safety limit
  - Retry or CPU guardrail is exceeded
  - Fault cannot be removed safely

recovery:
  - Stop fault injection
  - Abort or resolve test transactions
  - Verify lock and connection release
  - Reconcile logical operation IDs
  - Confirm queue drain and stable progress window

evidence:
  - Thread dumps and lock ownership
  - Database deadlock graph
  - Transaction and retry logs
  - Queue and fairness metrics
  - Ledger reconciliation
  - UTC event timeline and run manifest
~~~

Các giá trị là ví dụ để minh họa. Concurrency, arrival rate, lock duration, queue capacity, wait budget và ngưỡng dừng cần dựa trên capacity và SLO của môi trường thử.

## 24. Những sai lầm thường gặp

- **Chỉ theo dõi CPU:** deadlock có thể xảy ra khi CPU thấp; starvation có thể bị che bởi throughput tổng.
- **Coi mọi timeout là deadlock:** dependency chậm cũng gây timeout.
- **Chỉ lấy một thread dump:** một snapshot không luôn chứng minh vòng chờ ổn định.
- **Retry ngay sau deadlock:** các transaction có thể tranh cùng tài nguyên và lặp lại xung đột.
- **Backoff cố định không jitter:** nhiều worker tiếp tục đồng bộ và tạo livelock.
- **Tăng worker pool để chữa deadlock:** có thể tăng số waiter và áp lực tài nguyên.
- **Không thống nhất thứ tự lock:** một code path mới có thể tái tạo circular wait.
- **Giữ lock qua network call:** thời gian giữ tài nguyên khó dự đoán và tăng dependency cycle.
- **Timeout nhưng không cancel:** operation vẫn giữ lock, connection hoặc worker.
- **Dùng lock không công bằng mà không đo wait age:** một nhóm có thể bị starvation.
- **Chỉ xem throughput trung bình:** một tenant hoặc priority class có thể không tiến triển.
- **Dùng fairness index một mình:** phân bổ đồng đều không bảo đảm latency đạt SLO.
- **Kill process để phá deadlock mà không kiểm tra state:** có thể tạo side effect không rõ hoặc dữ liệu dở dang.
- **Không đối soát sau retry:** operation có thể hoàn tất hai lần dù response chỉ nhận một lần.

## 25. Checklist kiểm thử deadlock, livelock và starvation

- [ ] Đã xác định tài nguyên có thể tranh chấp: lock, row, connection, worker, queue, lease hoặc quota.
- [ ] Đã xác định logical operation, invariant dữ liệu và failure domain.
- [ ] Đã xem xét bốn điều kiện Coffman và thứ tự lấy lock.
- [ ] Có cách thu thập wait-for graph, thread dump hoặc database deadlock graph.
- [ ] Đã kiểm tra transaction age, lock hold time và wait time.
- [ ] Retry có giới hạn, deadline, backoff, jitter và idempotency.
- [ ] Có metric progress để phân biệt hoạt động với hoàn tất hữu ích.
- [ ] Có fairness/wait-age metric theo tenant, priority và workload class.
- [ ] Cancellation truyền đến tầng giữ tài nguyên và được xác minh.
- [ ] Đã thử lock-order inversion, executor self-wait và transaction cycle.
- [ ] Đã thử retry đồng bộ, optimistic conflict và phối hợp nhường tài nguyên.
- [ ] Đã thử priority, reader-writer và tenant starvation.
- [ ] Có stop condition và phạm vi fault cô lập.
- [ ] Không có duplicate/missing side effect hoặc invariant violation.
- [ ] Queue, lock, connection và worker trở lại trạng thái ổn định sau fault.
- [ ] SLI/SLO, RTO/RPO và stable recovery window được xác minh.
- [ ] Evidence có Run ID, operation ID, owner/waiter, timestamp và trace liên quan.

## 26. Ghi nhớ

Deadlock là vòng chờ tài nguyên khiến các bên không thể tiếp tục; livelock là hoạt động lặp nhưng không tạo tiến triển; starvation là một công việc không nhận được cơ hội sử dụng tài nguyên trong giới hạn cần thiết. Chúng có thể xuất hiện trong thread, database transaction, executor, queue, lease và giao tiếp phân tán.

Hãy kiểm tra thứ tự lock và bốn điều kiện Coffman, dùng wait-for graph để xác nhận deadlock, dùng progress metric để nhận diện livelock và wait-age/fairness để phát hiện starvation. Timeout cần đi cùng cancellation; retry cần có deadline, backoff, jitter và idempotency. Chỉ kết luận hệ thống phục hồi khi logical operations tiếp tục hoàn tất, tài nguyên được giải phóng, invariant dữ liệu còn đúng và các nhóm công việc quan trọng đáp ứng SLI/SLO cùng mục tiêu RTO/RPO.
