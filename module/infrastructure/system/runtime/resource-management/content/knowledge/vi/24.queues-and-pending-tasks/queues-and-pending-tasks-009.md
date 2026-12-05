# Tác vụ hết hạn, tác vụ đã hủy và thu hồi dữ liệu đang giữ

Hàng đợi giúp tách tốc độ tiếp nhận công việc khỏi tốc độ xử lý, nhưng mỗi task đang chờ vẫn giữ object, payload, context, buffer và đôi khi cả resource bên ngoài. Khi task không còn giá trị hoặc caller yêu cầu dừng, hệ thống cần loại bỏ task khỏi backlog và thu hồi phần dữ liệu mà task sở hữu. Nếu chỉ đánh dấu Future là cancelled mà không xử lý queue và ownership, task có thể tiếp tục giữ heap/direct memory, file handle hoặc connection lease dù sẽ không bao giờ được chạy.

Hết hạn và hủy là hai tín hiệu khác nhau. Deadline nói task không còn giá trị sau một thời điểm; cancellation nói owner muốn dừng task. Task đang chờ có thể được bỏ và cleanup ngay khi quyền sở hữu được xác định. Task đang chạy chỉ được cleanup sau khi operation thực sự ngừng sử dụng tài nguyên. Thiết kế cần state machine để xử lý race giữa worker lấy task, task bắt đầu, caller hủy và deadline hết hạn.

## 1. Vì sao task pending giữ tài nguyên?

Một Runnable hoặc Callable có thể giữ nhiều thứ thông qua field hoặc closure:
- Byte array, object graph hoặc DTO lớn.
- ByteBuf/direct buffer và native memory.
- InputStream, FileChannel hoặc file tạm.
- Socket, HTTP response body hoặc connection lease.
- Semaphore permit hoặc quota reservation.
- Context, tracing span, security principal.
- Callback, CompletableFuture và các object tham chiếu ngược.
- Retry metadata và bản sao payload.

Queue chỉ lưu reference tới task, nhưng reference đó có thể giữ toàn bộ object graph còn reachable. Một queue chứa 5.000 task nhỏ có thể giữ nhiều gigabyte nếu mỗi task capture một payload lớn.

~~~text
Producer
   |
   v
Create task + capture payload/resource
   |
   v
Bounded pending queue
   |
   +---- worker available ----> RUNNING ----> terminal
   |
   +---- deadline expires ----> EXPIRED ----> cleanup
   |
   +---- caller cancels ------> CANCELLED --> cleanup
   |
   +---- queue shutdown ------> REJECTED ----> cleanup
~~~

Hàng đợi có giới hạn số task vẫn có thể giữ quá nhiều byte. Cần giới hạn cả số task và footprint ước lượng, đặc biệt khi task giữ payload lớn hoặc resource ngoài heap.

## 2. Phân biệt expiration, cancellation, timeout và rejection

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Thời điểm thường xảy ra |
| --- | --- | --- |
| Expiration | Task đã quá deadline/TTL và không còn được phép bắt đầu hoặc tiếp tục | Trước khi chạy hoặc khi đang chạy |
| Cancellation | Owner yêu cầu dừng task | Trước hoặc trong lúc chạy |
| Timeout | Một thao tác chờ hoặc operation vượt ngưỡng thời gian | Acquire, I/O, execution hoặc toàn task |
| Rejection | Executor/queue không nhận task mới | Queue đầy, executor shutdown hoặc policy từ chối |
| Interruption | Thread nhận tín hiệu interrupt | Một cách yêu cầu task đang chạy dừng |
| Completion | Task kết thúc thành công hoặc thất bại | Sau khi operation hoàn tất |
| Cleanup | Tài nguyên task sở hữu được đóng/trả/xóa | Khi không còn consumer sử dụng |

Expiration là policy về giá trị theo thời gian. Cancellation là yêu cầu lifecycle. Timeout là cơ chế phát hiện chờ quá lâu. Rejection xảy ra trước khi task được nhận ownership bởi executor, hoặc theo contract của submitter. Interruption là tín hiệu cho thread; nó không tự giải phóng payload hay đảm bảo code đã dừng.

### 2.1. TTL và deadline khác nhau

TTL thường biểu thị thời gian sống tương đối tính từ lúc tạo hoặc enqueue. Deadline là thời điểm cuối cùng task được phép bắt đầu hoặc hoàn tất.

Ví dụ:
- TTL 30 giây từ lúc enqueue.
- Deadline tuyệt đối: phải hoàn tất trước thời điểm 10:15:00.
- Execution timeout 5 giây kể từ lúc worker bắt đầu.
- Queue wait timeout 2 giây kể từ lúc submit.

Một task có thể còn TTL nhưng deadline nghiệp vụ đã hết, hoặc ngược lại nếu TTL được tính theo một mốc khác. Định nghĩa rõ mốc bắt đầu và điều kiện hết hạn.

### 2.2. Expiration trước khi chạy và trong khi chạy

Có hai policy thường gặp:
- Start deadline: task không được bắt đầu sau deadline; nếu đã chạy thì được phép hoàn tất.
- Completion deadline: task phải kết thúc trước deadline; nếu quá hạn khi đang chạy thì gửi cancellation request.

Không mặc định task hết hạn là có thể dừng ngay. Nếu task đang thực hiện transaction, ghi file hoặc gửi request có side effect, việc dừng cần semantics riêng.

## 3. State machine cho task

Một task có thể đi qua các trạng thái:

~~~text
             submit
                |
                v
             QUEUED
            /   |   \
 expire ----    |    ---- cancel
          v     |             v
       EXPIRED  |          CANCELLED
                |
             worker claims
                v
             RUNNING
             /  |  \
          done  |   cancel/expire
           v    |       v
       SUCCEEDED|   CANCELLING
                |       |
                |    worker stops
                |       v
                +--> CANCELLED
                        |
                        v
                     CLEANED
~~~

Tên trạng thái có thể khác trong implementation. Điều quan trọng là phân biệt:
- Task còn nằm trong queue.
- Worker đã claim task nhưng chưa xử lý xong.
- Task đang chạy.
- Cancellation đã được yêu cầu.
- Operation đã dừng.
- Resource đã cleanup.

Không dùng một boolean cancelled để đại diện tất cả. Một task có thể đã nhận cancellation nhưng vẫn đang chạy và vẫn sở hữu tài nguyên.

### 3.1. Quy tắc ownership theo trạng thái

| Trạng thái | Ai chịu trách nhiệm resource? | Có thể cleanup ngay? |
| --- | --- | --- |
| QUEUED | Task/queue owner | Có, nếu atomically ngăn worker bắt đầu |
| RUNNING | Worker đang thực thi | Không; chờ worker dừng hoặc hoàn tất |
| CANCELLING | Worker vẫn có thể đang sử dụng | Chưa; worker cleanup trong finally |
| EXPIRED trước khi chạy | Task/queue owner | Có sau khi ngăn worker claim |
| CANCELLED trước khi chạy | Task/queue owner | Có sau khi ngăn worker claim |
| SUCCEEDED/FAILED | Worker đã kết thúc operation | Có, theo cleanup contract |
| CLEANED | Không còn owner sử dụng | Đã hoàn tất |

Nếu payload được chia sẻ với caller hoặc task khác, task không sở hữu toàn bộ resource. Khi đó phải release lease/reference riêng thay vì đóng resource dùng chung.

## 4. Deadline phải dùng monotonic clock

Trong một process, dùng System.nanoTime() để đo thời gian trôi qua. System.currentTimeMillis() là wall clock và có thể bị điều chỉnh bởi NTP hoặc operator, khiến deadline nhảy tiến/lùi.

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(5);

boolean isExpired() {
    return System.nanoTime() - deadlineNanos >= 0;
}
~~~

Phép trừ theo kiểu này tránh một số vấn đề so sánh do nanoTime có thể wrap sau thời gian rất dài, miễn là khoảng duration được giới hạn trong miền hợp lý.

Khi nhận Duration từ caller:
- Từ chối duration âm.
- Quy định rõ duration bằng 0 có nghĩa hết hạn ngay hay dùng default.
- Giới hạn maximum duration.
- Tránh overflow khi đổi đơn vị hoặc cộng deadline.
- Tính remaining budget trước mỗi bước.

### 4.1. Deadline qua process hoặc message broker

System.nanoTime chỉ có ý nghĩa trong process hiện tại; không serialize giá trị này sang process khác. Với task lưu bền vững hoặc đi qua broker:
- Lưu expiry timestamp theo UTC/wall clock.
- Xác định clock skew giữa producer và consumer.
- Khi consumer nhận task, chuyển thời gian còn lại thành local monotonic deadline.
- Có safety margin nếu các node không đồng bộ clock hoàn hảo.
- Không cho retry làm reset vô hạn tuổi task nếu deadline nghiệp vụ là cố định.

### 4.2. Queue wait và execution budget

Có thể tách:
- Maximum queue residence time.
- Maximum execution duration.
- End-to-end deadline.

Nếu deadline tổng là 10 giây và task đã chờ 8 giây, worker chỉ còn 2 giây ngân sách. Không cấp lại 10 giây khi bắt đầu chạy.

## 5. Kiểm tra expiration khi enqueue và khi dequeue

Kiểm tra deadline ở hai nơi:
1. Khi submit: từ chối task đã hết hạn trước khi chiếm queue.
2. Khi worker lấy task: kiểm tra lại vì task có thể hết hạn trong lúc chờ.

Không chỉ dựa vào scheduled timer để xóa task. Timer có thể chạy trễ vì scheduler bận, GC pause hoặc executor shutdown.

~~~java
void executeIfFresh(Task task) {
    if (task.deadlineExceeded()) {
        task.expireBeforeStart();
        return;
    }

    task.run();
}
~~~

Đây là ý tưởng kiểm tra tại thời điểm worker bắt đầu. Trong code thật, chuyển trạng thái QUEUED sang RUNNING phải atomic với thao tác cancel/expire để chỉ một bên thắng quyền ownership.

### 5.1. Expiration không tự loại task khỏi queue

Một task hết hạn vẫn có thể nằm trong ArrayBlockingQueue hoặc LinkedBlockingQueue cho đến khi worker lấy nó. Nếu queue đang đầy, task hết hạn vẫn chiếm slot và có thể làm task mới bị reject.

Cần cơ chế proactive removal hoặc queue có semantics delay/expiration. Dù có proactive removal, worker vẫn phải kiểm tra deadline vì timer và dequeue có thể race.

### 5.2. Tránh một timer riêng cho mọi task nếu tải lớn

ScheduledFuture cho từng task có thể tạo thêm object và entry trong delay queue. Với hàng triệu task, timer per task có thể trở thành nguồn memory pressure.

Các lựa chọn:
- Kiểm tra deadline khi dequeue.
- Dùng DelayQueue hoặc priority queue theo deadline.
- Dùng timing wheel cho số lượng timer lớn.
- Quét batch task hết hạn theo chu kỳ.
- Dùng broker TTL/dead-letter nếu task nằm trong message broker.

Chọn dựa trên độ chính xác deadline, số task và chi phí scheduler.

## 6. Hủy task đang chờ

Task còn ở QUEUED thường có thể hủy an toàn nếu hệ thống bảo đảm worker không bắt đầu nó sau khi cancellation thắng.

Một trình tự:
1. Atomic transition QUEUED -> CANCELLED.
2. Gỡ Runnable/Future khỏi queue nếu có thể.
3. Release payload/resource mà task sở hữu.
4. Hoàn lại quota/permit đã reserve.
5. Hoàn tất Future/callback với trạng thái cancellation.
6. Ghi metric và lý do hủy.

Điểm quan trọng là transition phải xảy ra trước cleanup. Nếu chỉ gọi queue.remove rồi cleanup, worker có thể đã lấy task ra khỏi queue và bắt đầu chạy giữa hai thao tác.

### 6.1. Race giữa dequeue và cancel

Hai thread có thể cùng tranh quyền:
- Worker lấy task khỏi queue và CAS QUEUED -> RUNNING.
- Caller CAS QUEUED -> CANCELLED.

Chỉ một CAS thành công:
- Nếu worker thắng, caller chỉ yêu cầu cancellation; worker vẫn giữ ownership cho đến khi dừng.
- Nếu caller thắng, worker không được chạy task và caller có thể cleanup payload.

Đây là lý do cần state machine/atomic transition thay vì chỉ kiểm tra boolean rồi gọi remove.

### 6.2. Queue removal không phải cleanup

ThreadPoolExecutor.remove(Runnable) chỉ cố gắng xóa đúng object khỏi work queue. Nó không tự gọi close trên payload, trả semaphore permit hay release ByteBuf.

Executor và application phải có contract rõ về ai cleanup khi task bị hủy trước khi chạy.

## 7. Hủy task đang chạy

Khi task đã RUNNING, cancellation thường là cooperative:
- Đặt cancellation token.
- Gọi interrupt thread nếu API phù hợp.
- Hủy I/O hoặc statement qua API chuyên dụng.
- Kiểm tra cancellation tại các checkpoint.
- Thực hiện cleanup trong finally sau khi operation dừng.

Không đóng payload từ caller ngay sau khi gọi cancel(true) nếu worker vẫn có thể đang đọc nó.

### 7.1. Interrupt là tín hiệu, không phải cưỡng chế dừng thread

Thread.interrupt() đặt interrupt status hoặc làm một số blocking operation ném InterruptedException. Code đang chạy CPU loop phải tự kiểm tra interrupt/cancellation token. Một số native call hoặc driver không phản ứng với interrupt.

Ví dụ:

~~~java
while (hasMoreWork()) {
    if (Thread.currentThread().isInterrupted()
            || cancellationToken.isCancelled()) {
        throw new CancellationException();
    }

    processNextChunk();
}
~~~

Đừng xóa interrupt status rồi tiếp tục vô hạn. Nếu bắt InterruptedException và không thể ném tiếp, thường khôi phục trạng thái:

~~~java
try {
    blockingOperation();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

### 7.2. Cancellation phải đi đến resource đang block

Nếu task đang:
- Đọc socket: đóng socket hoặc dùng API cancel/read timeout.
- Gọi JDBC: Statement.cancel(), query timeout hoặc driver-specific cancellation.
- Đọc HTTP body: cancel exchange/subscription và đóng body stream.
- Chờ Future: cancel child operation theo contract.
- Đợi semaphore: dùng tryAcquire với timeout hoặc interruptible acquire.
- Đọc file: đóng channel khi an toàn và worker không còn sử dụng.

Chỉ interrupt thread có thể không đủ. Cancellation token cần được truyền xuống các tầng con, không dừng ở Runnable ngoài cùng.

### 7.3. Không release tài nguyên khi operation còn dùng

Nếu task đang đọc ByteBuf hoặc direct buffer, release ngay khi caller cancel có thể tạo use-after-release. Worker phải dừng sử dụng trước, sau đó release trong finally.

Nếu task giữ connection lease, không trả connection về pool trong khi driver call vẫn chạy. Nếu task đang ghi file, không xóa file tạm trong lúc channel còn mở.

## 8. Future và CompletableFuture: trạng thái không đồng nghĩa task đã dừng

Future.cancel(true) yêu cầu hủy computation và có thể interrupt thread nếu implementation hỗ trợ. Nhưng API không bảo đảm mọi task dừng ngay. Executor có thể đã bắt đầu task hoặc underlying I/O không phản ứng với interrupt.

CompletableFuture.cancel(boolean mayInterruptIfRunning) tương đương hoàn tất future bằng CancellationException; tham số mayInterruptIfRunning không được dùng để điều khiển thread đang thực thi theo contract CompletableFuture. Vì vậy, cancel CompletableFuture không tự động chứng minh supplier hoặc I/O nền đã dừng.

### 8.1. orTimeout và completeOnTimeout

CompletableFuture.orTimeout làm future hoàn tất exceptional khi quá thời hạn. completeOnTimeout hoàn tất future bằng giá trị mặc định. Cả hai đều không nên được xem là cơ chế chắc chắn dừng computation nền.

Nếu supplier vẫn chạy:
- Thread vẫn có thể giữ payload.
- Socket/connection có thể còn mở.
- Buffer vẫn cần reference.
- Side effect có thể vẫn xảy ra.
- Permit không được release sớm.

Cần giữ handle tới underlying operation và có cancellation protocol riêng.

### 8.2. Cancel parent và child task

Một operation có thể tạo nhiều child Future. Hủy parent không nhất thiết tự hủy tất cả child. Thiết kế cancellation tree:
- Parent token truyền xuống child.
- Parent deadline là deadline tối đa.
- Child có thể có deadline ngắn hơn.
- Khi parent cancel, tất cả child nhận signal.
- Parent chỉ hoàn tất cleanup sau khi child không còn dùng shared resource.

Nếu child dùng resource riêng, child chịu trách nhiệm release resource của mình.

## 9. Java Executor: task cancelled có thể vẫn nằm trong queue

Với ThreadPoolExecutor, task được submit thường được bọc trong FutureTask. Khi FutureTask bị cancel trước khi chạy, nó có thể vẫn còn trong work queue cho đến khi worker lấy ra hoặc queue được purge.

Điều này có nghĩa:
- Future đã cancelled nhưng queue size vẫn cao.
- Payload được capture bởi FutureTask có thể vẫn reachable.
- Queue capacity vẫn bị chiếm.
- Task mới có thể bị reject dù nhiều task cũ đã bị cancel.

### 9.1. remove và purge

Nếu submit một Runnable cụ thể và giữ đúng wrapper được enqueue, ThreadPoolExecutor.remove(task) có thể thử gỡ task đó. purge() loại các Future đã cancelled khỏi queue, nhưng có thể phải duyệt queue và tốn chi phí O(n).

Không gọi purge sau mỗi cancellation trong workload lớn mà không đo; có thể gom theo batch hoặc theo ngưỡng.

### 9.2. ScheduledThreadPoolExecutor

ScheduledThreadPoolExecutor có delayed work queue. Canceled scheduled task có thể tiếp tục chiếm queue cho đến khi được xử lý hoặc bị purge, tùy policy.

Có thể cấu hình:

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
~~~

Policy này yêu cầu scheduler loại task đã cancel khỏi queue ngay khi có thể. Vẫn cần kiểm tra task đang chạy và cleanup resource do task sở hữu.

### 9.3. submit wrapper và identity

ThreadPoolExecutor.submit(task) thường enqueue FutureTask wrapper chứ không phải object Runnable ban đầu. Gọi remove(originalRunnable) có thể không xóa được wrapper. Nếu cần remove chính xác:
- Tự tạo FutureTask và execute(futureTask).
- Lưu reference wrapper đã enqueue.
- Hoặc dùng purge để xóa cancelled Future.
- Kiểm tra implementation và executor wrapper của framework.

Không giả định object trả về từ submit giống object đã đưa vào queue.

## 10. Expiration trong queue và message broker

Với queue in-memory, application phải kiểm tra deadline và quản lý removal. Với broker, TTL/dead-letter có thể giúp message hết hạn trước khi consumer nhận.

Tuy nhiên broker TTL không tự động:
- Hủy công việc đã được consumer nhận.
- Giải phóng resource trong process consumer.
- Rollback side effect đã xảy ra.
- Xóa message ngay lập tức ở mọi broker/queue mode.
- Bảo đảm thời điểm expiration chính xác đến millisecond.

Đọc semantics cụ thể của broker. Một số queue chỉ loại message hết hạn khi nó tới head hoặc khi maintenance diễn ra; message expired phía sau có thể còn chiếm storage một thời gian.

### 10.1. Message hết hạn trước khi consumer xử lý

Consumer cần kiểm tra application deadline/expiry trong payload trước khi thực hiện side effect. Nếu message đã hết hạn:
- Không bắt đầu business operation.
- Ack hoặc dead-letter theo policy.
- Giải phóng payload/buffer.
- Ghi metric expiration.
- Không retry như lỗi transient.

### 10.2. Message hết hạn sau khi consumer đã bắt đầu

Broker TTL thường không thể dừng code đang chạy trong consumer. Cần truyền deadline xuống operation, hỗ trợ cancellation và xác định side effect có thể dừng an toàn hay không.

Nếu operation không thể hủy giữa chừng, có thể hoàn tất transaction hiện tại nhưng không bắt đầu bước tiếp theo khi deadline đã hết, tùy nghiệp vụ.

## 11. Thu hồi payload và resource đang được task giữ

Cleanup phụ thuộc loại dữ liệu và ownership:

| Resource task giữ | Cleanup khi task chưa chạy | Cleanup khi task đang chạy |
| --- | --- | --- |
| byte[]/DTO | Bỏ reference khi task bị remove và không còn owner khác | Chờ worker ngừng truy cập, rồi bỏ reference |
| Netty ByteBuf | release reference task sở hữu | Worker release trong finally sau khi dừng dùng |
| InputStream | close nếu task là owner và chưa có reader | Hủy/đóng theo API; chờ reader dừng |
| FileChannel | close và xóa temp file nếu ownership cho phép | Đóng channel theo coordination; xóa sau khi handle đóng |
| Socket/HTTP body | close/cancel nếu task sở hữu | Cancel operation, đóng body/socket theo contract |
| Connection lease | Trả lease nếu chưa dùng | Chỉ trả sau khi operation dùng connection kết thúc |
| Semaphore permit | release reservation chưa chuyển giao | Worker release khi hoàn tất |
| Native context | destroy nếu task sở hữu độc quyền | Chờ native call dừng rồi destroy |
| Shared resource | Release lease/reference riêng | Release lease khi worker kết thúc |

Không gọi close cho resource chỉ được task mượn nhưng thuộc owner khác. Khi task hủy, release lease hoặc reference mà task sở hữu.

### 11.1. Dữ liệu heap được thu hồi khi không còn reachable

Với byte[] hoặc object Java, cleanup thường là bỏ mọi reference không cần thiết. Không cần gọi System.gc(). Nếu task nằm trong queue cancelled, phải gỡ queue reference hoặc để executor dequeue task; nếu không payload vẫn reachable.

### 11.2. ByteBuf và reference counting

Nếu task retain ByteBuf trước khi enqueue, task phải release reference trong các nhánh:
- Task hết hạn trước khi chạy.
- Task bị cancel khi đang chờ.
- Executor reject.
- Worker xử lý thành công.
- Worker ném exception.
- Worker nhận cancellation.
- Shutdown loại task khỏi queue.

Nếu task không sở hữu reference riêng, không release buffer thay cho owner khác.

### 11.3. Temporary file và reservation

Task có thể giữ file path và disk quota reservation. Khi task bị cancel trước khi chạy:
1. Xác minh task sở hữu file.
2. Đóng channel/stream đã mở.
3. Xóa file tạm.
4. Chỉ release disk reservation sau khi delete thành công hoặc xác nhận file không tồn tại.
5. Nếu delete thất bại, giữ cleanup record và retry.

Không release quota khi file vẫn chiếm disk.

## 12. Ngăn cleanup trùng trong process

Cancellation, timeout, rejection và worker completion có thể cùng kích hoạt cleanup. Cần tránh release hai lần.

Một wrapper có thể bảo vệ cleanup bằng AtomicBoolean:

~~~java
final class OwnedPayload implements AutoCloseable {
    private final AutoCloseable resource;
    private final AtomicBoolean closed = new AtomicBoolean();

    OwnedPayload(AutoCloseable resource) {
        this.resource = resource;
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            resource.close();
        }
    }
}
~~~

Wrapper này bảo đảm at-most-once invocation trong cùng object instance: chỉ một caller thắng quyền gọi resource.close(). Nếu close ném exception, wrapper vẫn ghi nhận lần gọi đã bắt đầu và không tự retry. Owner phải ghi cleanup failure và chuyển trách nhiệm retry sang một cơ chế riêng. Chỉ retry khi API close có semantics idempotent hoặc có thể kiểm tra trạng thái resource trước khi gọi lại. AtomicBoolean không bảo đảm exactly-once đối với external side effect khi process crash hoặc retry sau restart.

Nếu cleanup cần retry sau crash, thiết kế operation idempotent theo resource ID/generation và lưu trạng thái bền vững.

Với resource local cần retry ngay trong process, retry owner phải nhận ownership rõ ràng của resource hoặc một handle có thể mở lại. Không tạo wrapper mới quanh cùng resource rồi để cả wrapper cũ và mới cùng close; như vậy lại mở ra race double-close.

### 12.1. Không cleanup trong done() một cách mù quáng

FutureTask.done() được gọi khi future hoàn tất hoặc bị cancel. Nếu task đang chạy và cancel(true) xảy ra, Future có thể chuyển sang trạng thái cancelled trước khi code đang chạy thực sự dừng.

Do đó, không mặc định done() là thời điểm an toàn để đóng payload mà worker đang sử dụng. Cleanup resource dùng chung với computation nên nằm trong finally của worker sau khi operation dừng; cleanup queued-before-start cần một nhánh riêng có atomic ownership.

## 13. Mẫu state transition cho task có ownership

Mẫu sau mô tả logic, không phải một implementation hoàn chỉnh của executor:

~~~java
boolean cancel(Task task) {
    if (task.compareAndSet(QUEUED, CANCELLED)) {
        executor.remove(task);
        task.releaseOwnedResources();
        return true;
    }

    if (task.compareAndSet(RUNNING, CANCELLING)) {
        task.signalCancellation();
        task.interruptRunnerIfSupported();
        return true;
    }

    return false;
}

void run(Task task) {
    if (!task.compareAndSet(QUEUED, RUNNING)) {
        return; // cancel/expire đã thắng trước khi worker claim
    }

    TaskOutcome outcome = SUCCEEDED;
    try {
        if (task.deadlineExceeded()) {
            outcome = EXPIRED;
        } else {
            task.executeWithCancellationChecks();
        }
    } catch (CancellationException cancelled) {
        outcome = task.expirationWasRequested() ? EXPIRED : CANCELLED;
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        outcome = task.expirationWasRequested() ? EXPIRED : CANCELLED;
    } catch (Exception failure) {
        outcome = FAILED;
        task.recordFailure(failure);
    } catch (Error fatal) {
        outcome = FAILED;
        task.recordFailure(fatal);
        throw fatal;
    } finally {
        Exception cleanupFailure = null;
        try {
            task.releaseOwnedResources();
        } catch (Exception cleanup) {
            cleanupFailure = cleanup;
        }
        task.finishAtomically(outcome, cleanupFailure);
    }
}
~~~

Các invariant cần giữ:
- Chỉ một thread thắng QUEUED -> RUNNING hoặc QUEUED -> CANCELLED/EXPIRED.
- Nếu cancel/expire thắng trước khi chạy, worker không được dùng payload.
- Nếu worker thắng, chỉ worker cleanup resource đang được dùng.
- Cleanup phải idempotent hoặc có ownership token để tránh double release.
- Nếu cancel chuyển RUNNING -> CANCELLING, worker vẫn cleanup trong finally.
- Trạng thái terminal chỉ được công bố sau cleanup; nếu cleanup lỗi, lưu trạng thái cleanup failure riêng.
- Code production cần xử lý race giữa trạng thái CANCELLING và terminal state bằng atomic state transition đầy đủ.

### 13.1. Expire trước khi worker claim

Expiry dùng cùng cơ chế với cancel:
- CAS QUEUED -> EXPIRED.
- Remove task khỏi queue.
- Release resource task sở hữu.
- Hoàn tất Future với timeout/expired result.
- Không cho worker chạy nếu nó đã dequeue nhưng chưa claim.

Nếu task đã RUNNING khi completion deadline hết, dùng cùng nguyên tắc với cancellation đang chạy: atomically chuyển RUNNING -> CANCELLING, ghi cancellation reason là EXPIRED, phát token/interrupt phù hợp và để worker cleanup trong finally. Timer thread không được release payload mà worker có thể vẫn đang dùng.

### 13.2. Task đã được claim nhưng deadline vừa hết

Worker kiểm tra deadline ngay sau claim và trước side effect. Nếu hết hạn:
- Đánh dấu EXPIRED.
- Không bắt đầu business operation.
- Cleanup trong finally.
- Trả quota/permit.
- Ghi queue residence time.

Nếu deadline hết ngay sau check và operation bắt đầu, execution policy quyết định có gửi cancellation hay chỉ ngăn bước tiếp theo.

## 14. Retry và task hết hạn

Retry có thể làm task sống lâu hơn deadline ban đầu nếu mỗi attempt được cấp TTL mới. Nếu deadline là SLA end-to-end, giữ nguyên deadline qua mọi retry.

Một task retry cần:
- Original task ID.
- Original deadline.
- Attempt count.
- Backoff/jitter.
- Maximum attempts.
- Idempotency key.
- Payload ownership.
- Trạng thái terminal và dead-letter reason.

Không retry task đã hết hạn chỉ vì exception có vẻ transient. Nếu task không còn giá trị, retry chỉ tiêu thụ CPU, queue slot, network và memory.

### 14.1. Retry task hay tạo task mới?

Có thể tạo attempt mới nhưng phải giữ cùng logical operation ID và deadline. Resource của attempt cũ phải cleanup trước khi attempt mới nhận ownership, trừ khi có cơ chế chia sẻ lease rõ ràng.

Không để nhiều attempt cùng lúc dùng chung mutable payload hoặc connection/session.

### 14.2. Dead-letter và expiration

Expired task thường có thể được ghi nhận riêng với failed task:
- EXPIRED: không bắt đầu kịp trước deadline.
- CANCELLED: owner chủ động dừng.
- FAILED: operation thực thi và lỗi.
- REJECTED: hệ thống không nhận task.
- DEAD_LETTER: hết retry hoặc lỗi permanent.

Phân loại rõ giúp dashboard và retry policy không trộn task đã lỗi với task không còn cần chạy.

## 15. Shutdown và drain pending queue

Khi executor hoặc application shutdown:
- Ngừng nhận task mới.
- Ngừng producer tạo task.
- Quyết định drain hay cancel task pending.
- Signal cancellation cho task đang chạy nếu deadline shutdown yêu cầu.
- Cleanup task chưa bao giờ chạy.
- Chờ worker kết thúc trong thời gian hữu hạn.
- Persist task còn cần retry hoặc cleanup.
- Đóng scheduler/queue/executor theo ownership.

### 15.1. ExecutorService.shutdown()

shutdown() ngừng nhận task mới nhưng cho task đã submit tiếp tục chạy. Queue có thể được xử lý đến hết. Nếu task đã hết hạn, worker vẫn cần kiểm tra deadline và cleanup.

### 15.2. shutdownNow()

shutdownNow() cố gắng dừng task đang chạy bằng interrupt và trả về danh sách task chưa bắt đầu. Nó không bảo đảm task đang chạy đã dừng.

Application cần duyệt danh sách task chưa chạy được trả về và cleanup payload/resource do các task đó sở hữu. Không chỉ gọi shutdownNow rồi bỏ qua list.

~~~java
List<Runnable> neverStarted = executor.shutdownNow();

for (Runnable task : neverStarted) {
    cleanupRejectedOrNeverStartedTask(task);
}
~~~

Nếu executor bọc task trong FutureTask hoặc wrapper framework, cleanup hook cần hiểu đúng wrapper để lấy ownership handle. Không ép cast tùy tiện.

### 15.3. Scheduled executor và delayed task

Task có delay dài có thể giữ payload suốt thời gian chờ. Khi shutdown, cấu hình continueExistingPeriodicTasksAfterShutdownPolicy và executeExistingDelayedTasksAfterShutdownPolicy ảnh hưởng task nào tiếp tục. Chọn policy theo semantics của application, không để mặc định quyết định ngoài ý muốn.

## 16. Backpressure và giới hạn dữ liệu pending

Để tránh queue trở thành nơi giữ memory vô hạn, giới hạn:
- Số task pending.
- Tổng payload bytes pending.
- Số resource lease đang nằm trong task.
- Số task theo tenant/priority.
- Queue residence time.
- Số retry pending.
- Số task đang chạy.
- Số task đã hết hạn nhưng chưa cleanup.

Một queue 100 task vẫn có thể giữ 10 GiB nếu mỗi task giữ 100 MiB. Byte budget cần được reserve trước khi enqueue và release khi task hoàn tất cleanup.

### 16.1. Reject sớm khi không còn capacity

Khi queue hoặc byte budget đầy:
- Từ chối task mới.
- Trả lỗi overload rõ.
- Không capture payload lớn trước khi admission thành công nếu có thể tránh.
- Release mọi resource đã reserve nhưng chưa chuyển ownership.
- Gợi ý caller retry sau theo backoff nếu semantics cho phép.

Không dùng queue unbounded để tránh rejection. Queue unbounded biến overload thành memory exhaustion trễ hơn.

### 16.2. Ưu tiên task gần deadline

Nếu task có deadline khác nhau, FIFO có thể khiến task sắp hết hạn nằm sau task có deadline dài. Priority queue theo deadline có thể giảm task vô ích, nhưng cần fairness để task priority thấp không bị starvation.

Nếu dùng deadline priority queue, phải có bounded capacity, cancellation removal và tie-breaker ổn định.

### 16.3. High-water và low-water

Dùng high-water để giảm admission/pause producer khi pending bytes hoặc task count cao; low-water để cho nhận lại khi backlog giảm. Hai ngưỡng giúp tránh dao động quanh một điểm.

## 17. Metrics và cảnh báo

| Metric | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| task_queued | Số task đang chờ | Gần capacity |
| task_queue_bytes | Tổng payload/resource footprint pending | Gần byte budget |
| task_queue_age | Tuổi task lâu nhất | Vượt queue SLA |
| task_expired_before_start_total | Hết hạn khi còn pending | Tăng đột biến |
| task_cancelled_before_start_total | Hủy trước khi chạy | Tăng bất thường |
| task_cancel_requested_running_total | Hủy khi đang chạy | Có thể downstream chậm |
| task_cancel_completion_duration | Từ cancel request đến worker dừng | p95/p99 tăng |
| task_rejected_total | Executor/queue từ chối | Tăng kéo dài |
| task_queue_removal_failure | Không gỡ được task khỏi queue | Task stale giữ capacity |
| task_cleanup_pending | Cleanup chưa hoàn tất | Tăng kéo dài |
| task_cleanup_failure_total | Cleanup lỗi | Có permanent failure |
| task_cleanup_duration | Thời gian thu hồi resource | Worker bị block |
| task_resource_bytes_held | Byte còn được task giữ | Vượt ngân sách |
| task_in_flight | Task đang chạy | Chạm concurrency limit |
| task_deadline_remaining | Ngân sách còn lại khi bắt đầu | Thấp bất thường |
| task_shutdown_drain_duration | Thời gian drain khi shutdown | Vượt shutdown budget |

Theo dõi riêng cancellation request và cancellation completion. Nếu request tăng nhưng task vẫn chạy lâu, underlying operation không phản ứng hoặc worker không kiểm tra token.

## 18. Quy trình xử lý backlog task hết hạn

1. Kiểm tra queue depth và pending bytes.
2. Đo oldest queue age và deadline remaining.
3. Đếm task expired nhưng vẫn nằm trong queue.
4. Kiểm tra executor remove/purge policy.
5. Kiểm tra worker throughput và task execution duration.
6. Xác định payload/resource task đang giữ.
7. Kiểm tra cancellation có truyền xuống I/O/native call không.
8. Kiểm tra task bị reject/cancel có cleanup resource không.
9. Kiểm tra cleanup queue có backlog riêng không.
10. Áp dụng admission/backpressure.
11. Chỉ tăng worker nếu CPU, downstream và resource capacity cho phép.
12. Sau sự cố, đối soát task terminal với resource lease/payload còn tồn tại.

Không xóa task khỏi queue mà bỏ qua cleanup hook nếu task đã nhận ownership của file, buffer hoặc reservation.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ cancel Future | Payload có thể còn nằm trong queue | Remove/purge và cleanup ownership |
| Nghĩ interrupt dừng mọi task | I/O/native call vẫn chạy | Cancellation token và API cancel chuyên dụng |
| Cleanup ngay khi cancel running task | Worker gặp use-after-close | Worker cleanup sau khi dừng |
| Dùng wall clock cho deadline nội bộ | Clock adjustment làm deadline sai | System.nanoTime |
| Cấp lại full timeout cho retry | Tổng operation vượt SLA | Giữ original deadline |
| Chỉ check expiry lúc enqueue | Task hết hạn trong queue vẫn chạy | Check lại khi worker claim |
| Dùng scheduled timer per task không giới hạn | Timer queue giữ thêm memory | Dequeue check, timing wheel hoặc bounded scheduler |
| Không remove cancelled FutureTask | Queue slot và payload vẫn bị giữ | remove đúng wrapper hoặc purge |
| Gọi purge sau mỗi cancel | Tốn O(n) và contention | Batch/threshold |
| Release ByteBuf trong caller cancel khi worker đang chạy | Use-after-release | Worker release trong finally |
| Dùng CompletableFuture.orTimeout như cancellation | Underlying work vẫn chạy | Cancel underlying operation |
| Bỏ qua task trả về từ shutdownNow | Resource của task chưa chạy bị leak | Cleanup từng task never-started |
| Queue chỉ giới hạn số task | Payload bytes vẫn có thể quá lớn | Byte budget và resource count |
| Retry task expired | Tốn tài nguyên cho công việc vô ích | Expiration terminal state |
| Không phân biệt expired/cancelled/failed | Metrics và retry sai | Terminal reason riêng |

## 20. Checklist triển khai

- [ ] Task có ID, deadline và trạng thái lifecycle rõ.
- [ ] Phân biệt queue TTL, execution timeout và end-to-end deadline.
- [ ] Dùng monotonic clock trong process.
- [ ] Kiểm tra deadline lúc submit và trước khi bắt đầu.
- [ ] Atomic transition để xử lý race dequeue/cancel/expire.
- [ ] Cancel queued task có remove/purge và cleanup.
- [ ] Cancel running task truyền token/interrupt/cancel xuống operation.
- [ ] Worker cleanup resource trong finally sau khi dừng sử dụng.
- [ ] Future.cancel và CompletableFuture timeout không bị coi là dừng I/O chắc chắn.
- [ ] Executor rejection có cleanup payload đã reserve.
- [ ] shutdownNow xử lý danh sách task chưa bắt đầu.
- [ ] ByteBuf, stream, file, socket và connection lease có owner rõ.
- [ ] Cleanup idempotent và không release hai lần.
- [ ] Queue giới hạn task count, bytes, waiter và retry backlog.
- [ ] Expiration không tự động retry.
- [ ] Metrics phân biệt cancel requested và cancel completed.
- [ ] Test race worker claim/cancel, expiry, rejection, cancellation và shutdown.

Task hết hạn hoặc bị hủy phải rời backlog và giải phóng dữ liệu đúng theo ownership. Với task còn pending, atomic transition ngăn worker bắt đầu và cho phép cleanup ngay; với task đang chạy, cancellation chỉ là yêu cầu dừng và worker phải cleanup sau khi operation thực sự kết thúc. Khi deadline được truyền xuyên suốt retry, queue removal xử lý đúng Future wrapper, payload bytes có budget và shutdown cleanup các task chưa chạy, hệ thống tránh giữ heap/off-heap, file, socket và connection lease cho công việc không còn giá trị.
