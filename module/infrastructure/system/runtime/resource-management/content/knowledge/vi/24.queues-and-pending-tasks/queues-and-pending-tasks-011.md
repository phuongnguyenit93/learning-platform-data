# Ngăn scheduled task và delayed task tích tụ không giới hạn

## 1. Vì sao scheduled task có thể tích tụ?

Scheduled task là công việc được yêu cầu chạy tại một thời điểm trong tương lai hoặc lặp theo một lịch. Delayed task là công việc chưa được phép chạy cho tới khi hết một khoảng trễ, hết backoff hoặc tới thời điểm due. Scheduler giữ các task này để đánh thức worker khi thời điểm đến.

Một scheduler có thể tiếp tục nhận task nhanh hơn tốc độ task được thực thi, hủy hoặc hết hạn. Khi đó số task đang chờ tăng dần dù số worker không đổi. Mỗi task có thể giữ Runnable, lambda capture, request context, payload, tracing state, callback, timer node và reference tới service hoặc buffer. Vì vậy, một lượng lớn task tương lai có thể chiếm heap trước cả khi chúng bắt đầu chạy.

Tích tụ thường xuất hiện khi:
- Producer tạo lịch lặp mới cho mỗi request mà không thay lịch cũ.
- Retry tạo delayed task mới nhưng không giới hạn attempt hoặc tổng số task.
- Người dùng hủy lịch nhưng scheduler vẫn giữ node đã cancel.
- Scheduler lưu sẵn mọi lần chạy tương lai thay vì lưu một recurrence rule.
- Worker xử lý chậm hơn tốc độ task đến.
- Một đợt downtime tạo ra hàng triệu misfire cần catch up.
- Task hết hạn nhưng không được dọn.
- Không có giới hạn theo tenant, job type hoặc thời gian lập lịch tương lai.

Trong module RUNTIME_RESOURCE_MANAGEMENT, scheduled task cần được quản lý như tài nguyên runtime có giới hạn: mỗi task giữ memory, có thể giữ timer, thread, connection, file hoặc buffer khi chạy. Bài này tập trung vào vòng đời task, admission control, cancellation, recurrence, misfire, retry, durable scheduling, giới hạn capacity và quan sát backlog.

## 2. Phân biệt scheduled, delayed, ready và running

Các trạng thái thường gặp:

    CREATED
       |
       | accept schedule
       v
    SCHEDULED / DELAYED
       |
       | due time reached
       v
    READY
       |
       | worker claims task
       v
    RUNNING
       |
       +---- success ----> COMPLETED
       |
       +---- transient failure --> RETRY / SCHEDULED
       |
       +---- permanent failure --> DEAD_LETTER
       |
       +---- cancel/expire ------> CANCELLED / EXPIRED

Không gộp tất cả trạng thái thành một queue depth:
- Scheduled/delayed: thời điểm chạy còn ở tương lai.
- Ready/due: đã tới thời điểm chạy nhưng chưa được worker nhận.
- Running/in-flight: worker đã nhận nhưng chưa hoàn tất.
- Retry-wait: đang chờ backoff sau lỗi.
- Cancelled/expired: không còn cần chạy nhưng có thể chưa được cleanup.
- Completed: đã hoàn tất theo contract.

Một scheduler có thể gọi delayed queue là task queue, dù worker chưa thể xử lý các item trong đó. Dashboard phải định nghĩa rõ depth đang đếm task nào.

## 3. Scheduled task khác recurrence rule

Một lỗi thiết kế phổ biến là materialize toàn bộ lần chạy tương lai thành các task riêng.

Ví dụ một lịch chạy mỗi phút trong một năm có thể tạo hơn nửa triệu occurrence cho một job. Nếu có hàng nghìn job, scheduler giữ hàng trăm triệu task dù phần lớn còn rất xa mới tới hạn.

Thường nên lưu recurrence rule hoặc lịch gốc, sau đó chỉ tạo occurrence tiếp theo khi cần:
1. Lưu định nghĩa lịch, timezone và trạng thái job.
2. Tính thời điểm occurrence tiếp theo.
3. Đưa occurrence gần nhất vào scheduler.
4. Khi occurrence hoàn tất hoặc được xử lý theo misfire policy, tính lần kế tiếp.
5. Giữ số occurrence pending trên mỗi schedule ở mức nhỏ và có giới hạn.

Nếu nghiệp vụ cần materialize trước nhiều occurrence, đặt horizon rõ ràng, ví dụ chỉ tạo trước 24 giờ hoặc 7 ngày, không tạo vô hạn.

### 3.1. Lịch lặp phải có identity ổn định

Một schedule nên có ID ổn định và version/generation. Khi người dùng thay đổi lịch, cập nhật cùng schedule hoặc tăng generation để occurrence cũ không còn hợp lệ.

Nếu mỗi lần cập nhật tạo một schedule mới mà không cancel schedule cũ, một thao tác của người dùng có thể tạo nhiều bản chạy song song.

### 3.2. Không nhầm recurrence với retry

Recurrence tạo lần chạy theo lịch nghiệp vụ, ví dụ báo cáo mỗi ngày. Retry tạo lần chạy lại vì một attempt thất bại. Chúng cần metadata và budget riêng:
- Schedule ID và occurrence ID.
- Retry attempt và next retry time.
- Original due time.
- Current due time.
- Deadline/expiry.
- Generation/version.

Không để retry làm lệch hoặc nhân đôi recurrence rule gốc.

## 4. Queue không giới hạn trong scheduler

Một scheduler có thể dùng priority queue sắp xếp theo due time. Nếu queue không có giới hạn, số task được submit có thể tăng theo producer mà không có backpressure.

Với Java ScheduledThreadPoolExecutor:
- Delayed work queue nội bộ là unbounded.
- Core pool size quyết định số thread thực thi task.
- Tăng maximumPoolSize không tạo thêm capacity hữu ích như với ThreadPoolExecutor dùng bounded queue, vì delayed queue không đầy để buộc executor mở rộng thread theo cách đó.
- Nhiều task được schedule không có nghĩa chúng đang chạy; task tương lai vẫn nằm trong delayed queue.
- Cần admission control ở phía ứng dụng nếu số lịch được tạo có thể tăng không giới hạn.

Không giả định scheduler tự reject khi quá nhiều task. Một API schedule thành công có thể chỉ có nghĩa task đã được đưa vào queue, không có nghĩa hệ thống đủ capacity để thực thi đúng deadline.

## 5. ScheduledThreadPoolExecutor và task đã cancel

ScheduledThreadPoolExecutor hỗ trợ schedule một lần, scheduleAtFixedRate và scheduleWithFixedDelay. Các task có thời gian trễ được giữ trong delayed queue cho tới khi đến hạn hoặc được loại bỏ.

Theo mặc định, task đã cancel có thể vẫn nằm trong queue cho tới khi delay của nó hết hạn. Điều này có thể làm queue giữ nhiều node đã cancel, đặc biệt khi ứng dụng thường xuyên tạo rồi thay lịch với due time rất xa.

Có thể bật remove-on-cancel policy:

    ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(4);

    scheduler.setRemoveOnCancelPolicy(true);

Khi policy được bật, task bị cancel sẽ được loại khỏi queue ngay thay vì chờ delay hết hạn. Nếu không bật, có thể gọi purge() định kỳ để loại các task đã cancel, nhưng purge quét queue nên có chi phí khi queue lớn.

### 5.1. Cancel không đồng nghĩa task đã dừng

ScheduledFuture.cancel(false) ngăn task chưa bắt đầu chạy; nếu task đang chạy, nó không interrupt task đó. cancel(true) có thể yêu cầu interrupt thread đang thực thi, nhưng task phải hợp tác với interrupt và API được gọi phải hỗ trợ dừng.

Cancellation cũng có thể chạy đua với thời điểm task được worker lấy khỏi queue. Cần phân biệt:
- Cancel thành công trước khi start.
- Cancel trong lúc task đang chạy.
- Cancel sau khi task đã hoàn tất.
- Cancel được yêu cầu nhưng operation bên dưới chưa dừng.

Không giải phóng resource đang được task sử dụng chỉ vì Future đã báo cancelled.

### 5.2. Shutdown policy

ScheduledThreadPoolExecutor có policy riêng cho delayed task và periodic task khi shutdown:
- executeExistingDelayedTasksAfterShutdownPolicy mặc định cho phép delayed task đã schedule tiếp tục chạy sau shutdown; có thể đặt false nếu không muốn.
- continueExistingPeriodicTasksAfterShutdownPolicy mặc định không tiếp tục periodic task sau shutdown; cần xác nhận cấu hình theo lifecycle ứng dụng.

Chọn policy theo yêu cầu graceful shutdown. Nếu scheduler chỉ là local timer cho process sắp dừng, có thể hủy task tương lai. Nếu lịch phải tồn tại qua restart, lưu lịch bền vững ngoài heap và khôi phục khi process khởi động.

## 6. scheduleAtFixedRate và scheduleWithFixedDelay

Hai cách schedule periodic có semantics khác nhau:

| API | Thời điểm lần tiếp theo | Hệ quả |
|---|---|---|
| scheduleAtFixedRate | Theo mốc thời gian cố định ban đầu | Nếu một lần chạy lâu, lần kế tiếp có thể bắt đầu muộn; các lần chạy của cùng periodic task không chồng lấn |
| scheduleWithFixedDelay | Delay tính từ khi lần trước kết thúc | Nhịp chạy chậm lại khi xử lý lâu |

Không tạo một task mới cho mỗi tick nếu API periodic đã đáp ứng yêu cầu. Tự schedule lần kế tiếp bên trong callback mà không bảo đảm chỉ có một schedule active có thể tạo lịch trùng.

### 6.1. Exception trong periodic task

Nếu một lần thực thi periodic task kết thúc bằng exception không được xử lý, các lần chạy tiếp theo của periodic task đó sẽ bị suppress theo contract của ScheduledThreadPoolExecutor. Ghi nhận lỗi và quyết định rõ có tiếp tục lịch hay dừng.

Không bắt mọi Throwable rồi bỏ qua. Phân loại lỗi, log có sampling, cập nhật metric và giữ hành vi dừng/chạy lại theo policy nghiệp vụ.

### 6.2. Periodic task không phải durable schedule

Task periodic trong ScheduledThreadPoolExecutor chỉ sống trong process. Process restart có thể làm mất lịch đã tạo. Nếu lịch cần tồn tại qua deploy, crash hoặc reschedule node, cần lưu recurrence definition vào database hoặc durable scheduler.

## 7. Admission control trước khi tạo task

Giới hạn phải được áp dụng trước khi scheduler giữ task. Các cơ chế hữu ích:
- Maximum scheduled task count toàn hệ thống.
- Maximum task theo tenant hoặc user.
- Maximum active schedule theo job type.
- Maximum future scheduling horizon.
- Maximum pending retries.
- Maximum payload bytes hoặc captured state.
- Rate limit cho thao tác tạo/thay lịch.
- Quota riêng cho task priority cao.

Ví dụ kiểm tra quota trước khi persist:

    if (!scheduleQuota.tryAcquire(tenantId)) {
        throw new ScheduleCapacityExceededException();
    }

    try {
        scheduleRepository.insert(schedule);
    } catch (RuntimeException failure) {
        scheduleQuota.release(tenantId);
        throw failure;
    }

Ví dụ chỉ minh họa ý tưởng. Với durable scheduler, quota phải được cập nhật nguyên tử hoặc có cơ chế reconcile để nhiều instance không cùng vượt giới hạn. Không dựa vào một counter local nếu nhiều replica cùng nhận schedule.

Khi insert thành công, quota vẫn được giữ trong suốt thời gian schedule còn active; chỉ release khi task hoàn tất, bị hủy hoặc hết hạn theo một terminal transition duy nhất. Với storage bền vững, cập nhật trạng thái và quota nên nằm trong cùng transaction hoặc được reconcile để tránh quota bị rò rỉ sau crash.

### 7.1. Giới hạn horizon

Một lịch chạy sau 20 năm vẫn chiếm metadata và có thể tạo node trong timer queue suốt thời gian đó. Nếu nghiệp vụ không cần horizon dài như vậy, từ chối hoặc yêu cầu xác nhận khi due time vượt giới hạn.

Lưu recurrence rule lâu dài trong database không giống việc giữ mọi occurrence trong memory. Chỉ materialize các occurrence gần thời điểm cần xử lý.

### 7.2. Giới hạn số task, bytes và cost

Count limit không đủ khi task có payload rất khác nhau. Một task có thể giữ vài trăm byte, task khác giữ một object graph hoặc buffer lớn.

Đặt giới hạn theo:
- Task count.
- Estimated retained bytes.
- Tenant quota.
- Task class/cost.
- Number of timers.
- Số task due cùng một cửa sổ.

Không lưu blob lớn trong scheduler node; lưu object ở durable storage và giữ reference có kích thước giới hạn.

## 8. Deduplication, coalescing và thay lịch

Một số thao tác tạo lịch lặp lại cùng một ý định. Ví dụ mỗi lần user thay đổi cấu hình, ứng dụng schedule một task refresh sau 30 giây. Nếu 100 lần thay đổi tạo 100 task, phần lớn task cũ đã lỗi thời.

Các pattern:
- Deduplication: chỉ nhận một task cho cùng idempotency key.
- Coalescing: nhiều trigger được gộp thành một lần xử lý.
- Debounce: chỉ chạy sau khi không có trigger mới trong một khoảng thời gian.
- Replace: lịch mới thay thế lịch cũ cùng logical key.
- Throttle: giới hạn số lần chạy trong một khoảng thời gian.

Ví dụ debounce:
- Mỗi thay đổi tăng generation của cấu hình.
- Hủy delayed task cũ nếu còn pending.
- Schedule một task mới với generation hiện tại.
- Khi task chạy, kiểm tra generation; nếu đã cũ thì kết thúc mà không làm side effect.

### 8.1. Không deduplicate những công việc độc lập

Hai lệnh thanh toán khác nhau không thể gộp chỉ vì cùng tenant hoặc cùng loại task. Idempotency key phải đại diện đúng một ý định nghiệp vụ.

Chọn key theo aggregate/job identity và occurrence ID, không theo một label quá rộng.

### 8.2. Fencing token chống task cũ

Nếu cancel race khiến task cũ vẫn chạy sau khi lịch mới được tạo, worker có thể kiểm tra generation/version hiện tại trước khi commit side effect. Token cũ bị từ chối.

Kiểm tra phải diễn ra ở nơi bảo vệ side effect, không chỉ ở đầu callback nếu task có thể chờ lâu rồi mới ghi dữ liệu.

## 9. Expiration và cleanup task không còn giá trị

Một task có thể không còn hữu ích sau deadline:
- Notification đã quá thời điểm cần gửi.
- Cache refresh cho key đã bị xóa.
- Reminder bị người dùng hủy.
- Retry vượt tổng thời gian nghiệp vụ cho phép.
- Job tham chiếu entity đã bị xóa.

Gắn expiresAt hoặc deadline và kiểm tra trước khi thực thi. Task hết hạn chuyển sang EXPIRED/CANCELLED theo contract; không để nằm mãi trong delayed queue.

### 9.1. TTL khác với due time

dueAt là thời điểm task được phép chạy. expiresAt là thời điểm task không còn hợp lệ. Một task có thể due lúc 10:00 nhưng hết hạn lúc 10:05; nếu worker chỉ rảnh lúc 10:20 thì không nên thực thi nếu nghiệp vụ không cho phép.

### 9.2. Cleanup định kỳ phải có giới hạn

Một sweeper có thể tìm task expired hoặc cancelled và xóa theo batch:
- Dùng index theo expiresAt/status.
- Giới hạn batch size.
- Giới hạn thời gian chạy mỗi vòng.
- Tránh scan toàn bảng trong một transaction dài.
- Ghi metric số record cleanup và lỗi.
- Giữ audit/retention nếu nghiệp vụ yêu cầu.

Không xóa task RUNNING chỉ vì deadline đã qua nếu operation vẫn đang sử dụng resource; gửi cancellation và đợi trạng thái thực tế kết thúc.

## 10. Retry và delayed task

Retry thường được triển khai bằng cách schedule lại task sau một khoảng backoff. Nếu lỗi kéo dài và mỗi attempt tạo thêm một delayed node mà attempt cũ không được kết thúc, số task có thể tăng nhanh.

Một retry policy cần:
- Maximum attempts.
- Exponential backoff.
- Jitter để tránh nhiều task cùng thức dậy một lúc.
- Maximum backoff.
- Overall deadline/TTL.
- Phân loại transient và permanent failure.
- DLQ hoặc trạng thái cần can thiệp.
- Idempotency key cho side effect.

Ví dụ:

    delay = min(baseDelay * 2^attempt, maxDelay)
    delay = applyJitter(delay)

Đây là mô hình; cần tránh overflow khi tính lũy thừa và giới hạn attempt trước khi tính delay. Retry chỉ tạo một next-attempt record có liên kết với task gốc, không nhân bản vô hạn.

### 10.1. Không retry lỗi permanent

Schema sai, quyền bị từ chối hoặc payload không hợp lệ thường không tự hết khi chờ thêm. Đưa vào failed/dead-letter để điều tra thay vì giữ delayed task mãi.

### 10.2. Không giữ resource trong thời gian backoff

Trước khi schedule retry, đóng response body, file, socket, buffer lease, database transaction và trả connection về pool. Delayed task chỉ nên giữ metadata nhỏ đủ để tái tạo operation.

Không giữ thread ngủ bằng Thread.sleep() thay cho delayed queue. Sleep giữ thread và task context trong toàn bộ khoảng chờ.

## 11. Misfire sau khi scheduler dừng hoặc bị chậm

Misfire xảy ra khi thời điểm chạy đã qua nhưng scheduler không thực thi được đúng lịch, ví dụ process downtime, broker outage, worker quá tải hoặc partition không được assign.

Nếu scheduler khởi động lại và cố chạy mọi occurrence bị lỡ, một lịch mỗi giây trong ba ngày downtime có thể tạo hàng trăm nghìn task catch-up cho cùng một job.

Cần misfire policy theo loại công việc:

| Policy | Hành vi | Phù hợp khi |
|---|---|---|
| Skip | Bỏ các occurrence đã lỡ, chờ lần kế tiếp | Công việc chỉ cần trạng thái mới nhất |
| Fire once now | Chạy một lần ngay để bù trạng thái | Báo cáo/refresh có thể gộp nhiều lần |
| Bounded catch-up | Chạy tối đa N occurrence gần nhất | Cần xử lý một phần lịch sử |
| Full catch-up | Chạy mọi occurrence bị lỡ | Chỉ khi từng occurrence có ý nghĩa bắt buộc và capacity đã được dự trù |

Không mặc định full catch-up. Với công việc có thể coalesce, thường chỉ cần một lần chạy để cập nhật trạng thái hiện tại.

### 11.1. Catch-up cần rate limit

Nếu có 50.000 job cùng misfire, không đưa toàn bộ vào ready queue cùng lúc. Chia batch, giới hạn concurrency và ưu tiên deadline nghiệp vụ. Giữ một phần capacity cho task mới để backlog cũ không làm starvation toàn hệ thống.

## 12. Thời gian, timezone và clock

Scheduled task phụ thuộc vào thời gian, nên cần phân biệt:
- Instant/dueAt: một thời điểm tuyệt đối, thường lưu UTC.
- Local schedule: lịch theo giờ địa phương, ví dụ 09:00 mỗi ngày tại một timezone.
- Duration/delay: khoảng thời gian từ hiện tại.
- Monotonic elapsed time: đo thời lượng trong cùng process.

Lịch "09:00 mỗi ngày" cần timezone tường minh. DST có thể tạo ngày có giờ bị bỏ qua hoặc lặp lại. Xác định policy khi local time không tồn tại hoặc xuất hiện hai lần.

Dùng wall clock UTC để lưu dueAt bền vững. Dùng monotonic clock để đo elapsed time và timeout trong process. Đồng bộ clock giữa node; clock skew có thể làm task chạy sớm, muộn hoặc bị claim sai thứ tự.

### 12.1. Không tính delay từ timestamp không đáng tin

Nếu producer gửi timestamp từ máy có clock lệch, dueAt có thể nằm quá khứ hoặc tương lai bất thường. Validate horizon và chuẩn hóa theo server/broker time khi contract yêu cầu.

## 13. Durable scheduler cho lịch cần sống qua restart

ScheduledThreadPoolExecutor phù hợp cho timer local trong một process. Nếu task phải sống qua crash, deploy hoặc scale nhiều replica, lưu schedule bền vững.

Một mô hình database-backed scheduler:
1. Persist task với ID, dueAt, status, attempt, expiresAt và payload/reference.
2. Worker poll các task due theo batch có giới hạn.
3. Claim task nguyên tử bằng row lock, lease hoặc compare-and-set.
4. Commit claim ngắn rồi chạy công việc ngoài transaction.
5. Ghi kết quả/next attempt bằng transaction khác.
6. Dọn completed/expired theo retention.

Ví dụ truy vấn khái niệm:

    SELECT task_id, due_at, payload_ref
      FROM scheduled_task
     WHERE status = 'READY'
       AND due_at <= CURRENT_TIMESTAMP
       AND expires_at > CURRENT_TIMESTAMP
     ORDER BY due_at
     LIMIT 100;

Cú pháp claim an toàn phụ thuộc database. Có thể dùng SELECT ... FOR UPDATE SKIP LOCKED hoặc update có điều kiện để worker không cùng claim một task.

### 13.1. Lease để phục hồi worker crash

Khi claim, lưu leaseOwner và leaseUntil. Nếu worker crash, lease hết hạn và task có thể được claim lại. Worker cũ có thể vẫn chạy trong một số tình huống pause/network partition, vì vậy cần fencing token hoặc idempotency ở side effect.

Không giữ transaction database mở trong toàn bộ thời gian task chạy. Claim/transition ngắn, xử lý ngoài transaction, rồi ghi trạng thái.

### 13.2. Outbox khi lịch phát sinh từ transaction nghiệp vụ

Nếu transaction cập nhật order cần tạo scheduled task, ghi schedule/outbox record cùng transaction với order. Worker materialize hoặc publish task sau commit.

Không commit order rồi gửi message riêng mà không có outbox hoặc reconciliation; process crash giữa hai thao tác có thể làm mất lịch.

## 14. Bounded polling và indexing

Durable scheduler không có nghĩa có thể query toàn bộ task mỗi giây. Cần:
- Index phù hợp theo status và dueAt.
- Poll theo batch nhỏ.
- Giới hạn số task claim mỗi vòng.
- Poll interval có backoff khi không có việc.
- Partition/shard theo tenant hoặc hash khi scale.
- Tránh một transaction giữ lock lâu.
- Xử lý task due quá hạn theo priority/deadline.

Một query quét bảng lớn liên tục có thể chuyển vấn đề từ heap queue sang database CPU và I/O. Đo query plan, rows scanned, lock wait và poll latency.

### 14.1. Giới hạn prefetch

Nếu worker claim 10.000 task rồi giữ trong local memory trước khi xử lý, durable queue vẫn có thể tích tụ task in-flight trong worker. Prefetch/batch size phải tương xứng với worker concurrency và processing time.

Không claim nhiều hơn số task mà worker có thể bắt đầu trong khoảng lease an toàn.

## 15. Concurrency và giới hạn tài nguyên khi task chạy

Giới hạn số task scheduled không đủ; khi nhiều task cùng due, chúng có thể thức dậy đồng thời và làm CPU, heap, database, HTTP connection pool hoặc socket bão hòa.

Đặt:
- Global concurrent execution limit.
- Per-tenant/per-job concurrency.
- Per-dependency semaphore.
- Bounded executor queue.
- Max execution time/deadline.
- Rate limit cho side effect.
- Reserved capacity cho task critical.

Một scheduler có thể giữ hàng triệu schedule bền vững trên disk, nhưng chỉ materialize/dispatch một batch nhỏ tại mỗi thời điểm. Durable storage capacity và execution concurrency là hai ngân sách khác nhau.

### 15.1. Tránh thundering herd

Nếu nhiều task có cùng dueAt, chúng có thể tạo spike. Dùng jitter có giới hạn, spread dispatch, partitioned batches hoặc token bucket. Không thêm jitter nếu lịch có thời điểm chính xác theo nghiệp vụ; thay vào đó giới hạn concurrency và ưu tiên deadline.

### 15.2. Công việc dài cần tách timer khỏi worker

Timer thread nên làm ít việc: đánh dấu due hoặc enqueue task. Không thực hiện blocking HTTP, database hoặc CPU-intensive work ngay trên timer thread vì một task chậm có thể làm trễ mọi timer khác.

Chuyển execution sang bounded worker executor; queue và rejection policy phải rõ.

## 16. Cancellation, reschedule và race condition

Một task có thể được cancel cùng lúc worker bắt đầu chạy. Cancellation cần state transition nguyên tử hoặc generation token.

Các tình huống:
- Cancel khi còn SCHEDULED: remove khỏi timer queue và đánh dấu CANCELLED.
- Cancel khi READY: ngăn worker claim nếu chưa bắt đầu.
- Cancel khi RUNNING: gửi cancellation signal; worker tự dừng an toàn.
- Reschedule: tăng generation và tạo dueAt mới.
- Completion chạy đua với cancel: chỉ một transition được coi là terminal theo state machine.

Không chỉ xóa node khỏi queue rồi giả định không còn task đang chạy. Task có thể đã được worker lấy ra trước khi remove.

### 16.1. Generation token

Mỗi lần schedule/reschedule tăng version. Task mang version lúc tạo; trước side effect, worker kiểm tra version còn hiện hành. Task cũ không được ghi đè kết quả của lịch mới.

Với side effect database, có thể đưa version vào điều kiện update. Với API ngoài, dùng idempotency/fencing key nếu hệ thống hỗ trợ.

### 16.2. Cancellation phải cleanup

Khi task thực sự dừng:
- Đóng file/socket/response body.
- Return buffer lease.
- Hủy subscription hoặc child task.
- Trả semaphore permit.
- Xóa temp file chưa publish.
- Ghi trạng thái terminal.
- Giải phóng reference tới payload lớn.

Không return resource từ cancel callback nếu worker vẫn đang sử dụng.

## 17. Retention và cleanup metadata

Ngay cả task completed/cancelled cũng có thể tích tụ trong database hoặc scheduler store. Đặt retention:
- Completed task giữ metadata bao lâu.
- Cancelled/expired task giữ audit bao lâu.
- Retry history giữ bao nhiêu attempt.
- Payload reference được xóa khi nào.
- DLQ giữ bao lâu và ai xử lý.
- Lịch recurring còn hiệu lực hay đã bị xóa.

Dọn theo batch và partition theo thời gian nếu cần. Tránh xóa metadata đang được worker hoặc reconciliation process tham chiếu.

Không xóa task chưa hoàn tất chỉ để giảm depth. Nếu cần drop, phải có policy nghiệp vụ, audit và thông báo kết quả.

## 18. Capacity planning và ước lượng memory

Một ước lượng đơn giản cho in-memory scheduler:

    retained memory ≈ pending task count × average retained bytes per task

Nếu 2 triệu task giữ trung bình 1,5 KiB object graph và metadata, riêng phần này đã khoảng 3 GB trước overhead của queue node, object header, allocator và các reference khác.

Với scheduler durable, memory local gần đúng phụ thuộc batch/prefetch và execution concurrency, còn disk/database giữ schedule metadata. Cả hai đều cần budget.

Đo:
- Scheduled task count theo horizon.
- Due/ready backlog.
- Cancelled task retained count.
- Average/p95 retained bytes.
- Poll batch và prefetch.
- Running task concurrency.
- Retry và misfire backlog.
- Heap, RSS, direct memory và database storage.

### 18.1. Dự báo task growth

Nếu producer tạo 5.000 schedule/giây và scheduler hoàn tất/hủy/dọn 4.000/giây, pending count tăng khoảng 1.000/giây. Trong 10 phút có thể tăng thêm 600.000 task.

Không chỉ đo tổng task; phân tích theo tenant, schedule type, due-time horizon và trạng thái để tìm producer tạo lịch bất thường.

## 19. Metrics và alerting

Dashboard tối thiểu nên có:

**Volume**
- Scheduled/delayed count.
- Ready/due count.
- Running/in-flight count.
- Retry-wait count.
- Cancelled-but-retained count.
- Expired/completed retained count.
- Số schedule active và occurrence được materialize.

**Time**
- Oldest due task age.
- Due lag: current time trừ dueAt của task chưa start.
- Schedule-to-start latency.
- Processing duration.
- Cancel-to-cleanup duration.
- Misfire age và catch-up duration.

**Flow**
- Schedule accepted/rejected rate.
- Due/start/completion rate.
- Cancel/reschedule rate.
- Retry and DLQ rate.
- Cleanup/eviction rate.
- Net pending growth.

**Capacity**
- Scheduler queue size.
- Timer thread utilization.
- Worker active/idle.
- Executor queue depth/rejection.
- Heap/RSS/direct memory.
- Durable store size, poll query latency và rows scanned.
- Per-tenant quota utilization.

Alert nên dựa trên SLO và xu hướng:
- Pending count tăng liên tục.
- Due lag hoặc oldest due age vượt deadline.
- Schedule admission reject tăng.
- Cancelled retained task count tăng bất thường.
- Misfire backlog không drain.
- Retry rate tăng nhanh.
- Scheduler timer thread bị block.
- Worker concurrency hoặc dependency pool bão hòa.

## 20. Những lỗi thường gặp

1. Schedule một task mới cho mỗi update nhưng không thay lịch cũ.
2. Materialize mọi occurrence của recurrence trong tương lai.
3. Dùng scheduler unbounded mà không admission control.
4. Tăng thread count để xử lý queue growth mà không đo dependency capacity.
5. Cancel Future nhưng quên remove-on-cancel hoặc purge.
6. Nghĩ cancel luôn dừng task đang chạy.
7. Schedule retry vô hạn và không có TTL/attempt limit.
8. Không có misfire policy sau downtime.
9. Catch up toàn bộ occurrence bị lỡ và tạo thundering herd.
10. Không deduplicate/coalesce trigger trùng.
11. Không có generation token cho reschedule race.
12. Giữ payload lớn trong delayed Runnable.
13. Chạy blocking work trên timer thread.
14. Claim quá nhiều task vào local prefetch.
15. Giữ database transaction trong toàn bộ thời gian task chạy.
16. Không có lease/fencing cho durable worker.
17. Không dọn completed, cancelled và expired metadata.
18. Chỉ đo queue depth mà không đo due lag và oldest age.

## 21. Kiểm thử scheduled task và delayed queue

Test cần bao gồm:
- Tạo schedule nhanh hơn tốc độ xử lý và xác nhận admission limit hoạt động.
- Tạo lịch lặp dài hạn nhưng chỉ materialize horizon đã cấu hình.
- Reschedule cùng logical key không để lại nhiều lịch active.
- Cancel task delay dài và xác nhận queue node được remove/purge theo policy.
- Cancel chạy đua với worker start.
- Cancel task đang chạy và xác nhận resource chỉ cleanup sau khi operation dừng.
- Retry transient có max attempt, backoff và jitter.
- Permanent failure chuyển DLQ.
- Process restart và phục hồi durable schedule.
- Misfire skip/fire-once/bounded-catch-up đúng policy.
- Clock skew, timezone và DST boundary.
- Broker/database outage và outbox recovery.
- Queue/poll batch đầy, worker reject và backpressure.
- Task payload lớn để đo retained heap.
- Tenant quota và fairness.
- Shutdown khi còn delayed, ready và running task.

Dùng fake clock hoặc clock abstraction cho test thời gian; tránh phụ thuộc Thread.sleep dài khiến test chậm và không ổn định. Dùng latch/barrier để kiểm soát race giữa cancel, start và completion.

Fault injection nên mô phỏng process restart khi còn delayed task, broker/database outage, worker crash sau claim, cancel đúng lúc task bắt đầu và misfire burst sau downtime. Xác nhận task durable được phục hồi đúng policy, lease hết hạn có thể được claim lại, task cũ bị fencing và backlog được drain trong capacity đã định.

## 22. Quy trình xử lý khi scheduled task tích tụ

Khi số task tăng bất thường:

1. Tách scheduled future, ready/due, running, retry, cancelled và expired.
2. Xem task count theo tenant, job type và due-time horizon.
3. So sánh schedule accepted rate với completion/cancel/cleanup rate.
4. Kiểm tra oldest due age và due lag.
5. Kiểm tra task đã cancel còn giữ trong queue không.
6. Xem recurring job có materialize quá nhiều occurrence không.
7. Kiểm tra retry loop, misfire catch-up và reschedule duplicate.
8. Xem timer thread, worker executor và dependency pool.
9. Đo retained bytes, heap/RSS và payload capture.
10. Áp dụng admission control, quota hoặc coalescing.
11. Giới hạn catch-up và retry; không xóa task bắt buộc một cách tùy tiện.
12. Dọn cancelled/expired/completed theo batch và retention.
13. Theo dõi pending growth, due lag và resource usage cho tới khi ổn định.

Không tăng queue limit hoặc xóa toàn bộ delayed task để làm số liệu giảm. Trước khi drop hoặc reschedule, xác định task đại diện cho ý định nghiệp vụ nào và side effect đã xảy ra chưa.

## 23. Checklist thiết kế và vận hành

Trước khi đưa scheduler vào production, hãy xác nhận:
- Recurrence rule được lưu riêng; không materialize vô hạn mọi occurrence.
- Mỗi schedule có ID, occurrence ID và generation ổn định.
- Có giới hạn task count, bytes, tenant quota và future horizon.
- Có deduplication, coalescing hoặc replace khi nghiệp vụ cho phép.
- Cancel policy loại task pending khỏi memory queue phù hợp.
- Cancel đang chạy không giải phóng resource trước completion.
- Retry có max attempts, backoff, jitter, deadline và DLQ.
- Misfire policy là skip, fire-once hoặc bounded catch-up theo task type.
- Clock, timezone và DST policy rõ ràng.
- Durable schedule được persist và claim bằng lease/fencing an toàn.
- Poll batch, prefetch và execution concurrency đều có giới hạn.
- Timer thread không chạy blocking work.
- Completed/cancelled/expired metadata có retention và cleanup.
- Có metric scheduled count, due lag, oldest age, cancel retention, retry, misfire và memory.
- Có test restart, cancellation race, outage, catch-up, overload và resource cleanup.

Scheduled task không tích tụ chỉ nhờ tăng số timer thread. Cần kiểm soát số lịch được nhận, số occurrence được materialize, vòng đời cancel/expire/retry và lượng task được đưa tới worker. Lưu recurrence rule thay vì mọi lần chạy tương lai, đặt quota và horizon, loại task đã hủy, giới hạn misfire/retry, đồng thời đo due lag và pending growth. Với lịch cần sống qua restart, dùng durable scheduler có batch, lease và concurrency limit để bảo vệ heap, database và dependency phía sau.

