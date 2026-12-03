# Số luồng, số handle, số kết nối và tài nguyên đang giữ

## 1. Vì sao cần quan sát số lượng tài nguyên đang giữ?

Một chương trình có thể vẫn trả kết quả đúng nhưng dần trở nên chậm, không nhận thêm kết nối hoặc thất bại khi tạo tài nguyên mới. Nguyên nhân đôi khi không nằm ở thuật toán chính mà ở số lượng tài nguyên đang được giữ: thread tăng liên tục, file descriptor không được đóng, connection pool bị chiếm hết, timer không được hủy hoặc buffer/native memory không được giải phóng.

Quan sát các con số này giúp trả lời:

- Process đang có bao nhiêu thread thực sự?
- Runtime đang có bao nhiêu task, worker hoặc callback chờ xử lý?
- Có bao nhiêu handle/descriptor đang mở và chúng thuộc loại nào?
- Bao nhiêu kết nối đang hoạt động, nhàn rỗi, chờ hoặc bị giữ trong pool?
- Tài nguyên nào đang được giữ lâu hơn dự kiến?
- Mức sử dụng hiện tại còn cách quota bao xa?
- Số lượng tăng do tải bình thường, do pool/cache có chủ đích hay do resource leak?

Bài học thuộc chương **Quan sát runtime** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong module này là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** số lượng tài nguyên là tín hiệu quan trọng nhưng không đủ để kết luận. Cần xem loại tài nguyên, chủ sở hữu, trạng thái, thời gian tồn tại, tốc độ tạo/đóng và giới hạn ở tầng runtime, process, OS, container hoặc dịch vụ ngoài.

## 2. “Tài nguyên đang giữ” có nghĩa là gì?

Một tài nguyên được xem là đang giữ khi một thành phần còn sở hữu, tham chiếu, thuê, đăng ký hoặc chịu trách nhiệm giải phóng nó. Tài nguyên đó có thể đang hoạt động, đang chờ, nhàn rỗi trong pool hoặc bị bỏ quên.

Ví dụ:

- Thread đang chạy hoặc đang chờ.
- Task nằm trong queue hoặc đang chờ I/O.
- File descriptor/socket handle còn mở.
- Database connection đang được request mượn hoặc đang idle trong pool.
- Timer, event subscription hoặc I/O registration chưa được hủy.
- Buffer, object, native allocation hoặc memory mapping còn được giữ.
- Lock, lease, child process hoặc GPU resource chưa được release.

“Đang giữ” không nhất thiết có nghĩa đang tiêu thụ CPU. Một socket idle, lock đang chờ hoặc connection nằm trong pool vẫn chiếm tài nguyên và có thể ảnh hưởng tới giới hạn.

## 3. Không có một con số duy nhất đại diện cho tài nguyên

Một hệ thống có nhiều loại tài nguyên và nhiều tầng quản lý. Không nên cộng tất cả thành một con số chung rồi dùng nó làm chỉ số sức khỏe.

| Nhóm | Ví dụ số lượng cần quan sát |
| --- | --- |
| Thực thi | Process, kernel thread, runtime worker, task/coroutine |
| Handle và descriptor | File, socket, pipe, event, process handle, device handle |
| Kết nối | Active connection, idle pool connection, in-flight request, remote session |
| Đồng bộ và sự kiện | Lock, semaphore, timer, callback, event registration |
| Bộ nhớ | Live object, heap region, native allocation, buffer, mapping |
| I/O và thiết bị | Pending request, queue entry, GPU context, device buffer |
| Tiến trình con | Child process, pipe, exit chưa được reap |
| Dịch vụ ngoài | Database lease, broker session, distributed lock, API quota |

Mỗi metric cần đơn vị, phạm vi và định nghĩa rõ. Ví dụ “connections = 120” phải cho biết đó là 120 socket đã established, 120 connection trong pool hay 120 request đang chạy.

## 4. Phân biệt tài nguyên runtime và tài nguyên hệ điều hành

Runtime có thể quản lý task, worker, object, timer hoặc wrapper. Hệ điều hành quản lý process, kernel thread, memory page, descriptor, socket và kernel object. Một tài nguyên runtime có thể đại diện cho một tài nguyên OS, nhưng số lượng hai tầng không nhất thiết bằng nhau.

Ví dụ:

~~~text
Application
    |
    +--> 5,000 logical tasks
    |
    +--> Runtime scheduler
              |
              +--> 24 worker threads
                         |
                         v
                    OS kernel threads
~~~

Một runtime task có thể không chiếm một kernel thread riêng. Tương tự, một runtime connection wrapper có thể không tương ứng một socket mới nếu nó đại diện cho một lease trong pool.

Khi quan sát, cần đặt tên metric theo đúng tầng: runtime_task_count, worker_thread_count, process_os_thread_count hoặc open_socket_count.

## 5. Task, worker và kernel thread

Ba khái niệm thường bị gọi chung là “thread”:

- **Task/coroutine/fiber:** đơn vị công việc logic do runtime hoặc scheduler quản lý.
- **Runtime worker:** thành phần thực thi công việc, thường được runtime dùng để xử lý task.
- **Kernel thread:** thread mà OS scheduler nhìn thấy và cấp CPU time.

Một runtime có thể multiplex nhiều task lên một nhóm worker. Một worker thường gắn với kernel thread, nhưng cách ánh xạ phụ thuộc implementation.

### Vì sao cần đếm riêng?

Nếu task count tăng mà kernel thread count ổn định, vấn đề có thể nằm ở backlog hoặc tác vụ chờ I/O. Nếu kernel thread tăng nhanh, có thể runtime hoặc thư viện đang tạo thread không giới hạn. Hai trường hợp cần cách chẩn đoán khác nhau.

## 6. Số task và queue depth

Task count cho biết số đơn vị công việc runtime đang quản lý. Queue depth cho biết số công việc đang chờ ở một hàng đợi cụ thể.

Nên phân biệt:

- Task đang chạy.
- Task runnable đang chờ worker.
- Task đang chờ I/O hoặc timer.
- Task đã hoàn tất nhưng chưa được thu gom.
- Task bị cancel nhưng cleanup chưa hoàn tất.
- Task bị giữ bởi continuation/callback.

Một task count lớn có thể là bình thường nếu phần lớn đang chờ một sự kiện lâu dài. Queue depth tăng liên tục trong khi throughput không tăng thường là dấu hiệu consumer không theo kịp producer.

## 7. Số worker và mức sử dụng worker

Worker count chỉ cho biết số worker được cấu hình hoặc đang tồn tại. Nó không cho biết worker có đang làm việc hiệu quả hay không.

Nên kết hợp:

- Worker count.
- Busy/idle worker count.
- Worker utilization.
- Queue depth.
- Queue wait time.
- Task execution time.
- Worker creation/destruction rate.

Worker count cao nhưng utilization thấp có thể do pool cấu hình quá lớn hoặc tác vụ bị block. Worker count thấp nhưng queue wait cao có thể do pool quá nhỏ hoặc worker bị giữ bởi công việc dài.

## 8. Số kernel thread của process

OS thread count cho biết số kernel thread thuộc process tại thời điểm đo. Đây là chỉ số hữu ích vì mỗi thread có thể tiêu thụ:

- Stack reservation/commit.
- Kernel bookkeeping.
- Scheduler state.
- Thread-local storage.
- Runtime/driver state.

Thread count tăng không nhất thiết là leak. Runtime có thể tăng worker pool theo tải rồi giữ lại để tái sử dụng. Cần xem trend, giới hạn pool, thread name/category và thời gian sống.

### Thread count không bằng CPU parallelism

Process có 100 thread nhưng chỉ nhận quota tương đương 2 CPU có thể vẫn chỉ chạy đồng thời khoảng 2 CPU worth of work. Số thread cao có thể làm context switching và memory overhead tăng mà không tăng throughput.

## 9. Thread state và thời gian chờ

Tổng thread count cần được phân rã theo trạng thái nếu OS/runtime cho phép:

- Running hoặc runnable.
- Waiting/sleeping.
- Blocked trên lock/condition.
- Chờ I/O.
- Chờ timer.
- Stopped hoặc terminating.

Tên trạng thái và cách đếm khác nhau giữa OS. Một snapshot đơn lẻ chỉ cho thấy trạng thái tại thời điểm đó; cần lấy nhiều mẫu để nhận diện thread bị kẹt lâu hay chỉ chờ ngắn hạn.

Thread blocked lâu trên lock có thể làm latency tăng dù CPU usage thấp. Thread runnable nhưng không được schedule có thể cho thấy CPU contention hoặc quota throttling.

## 10. Handle là gì?

**Handle** là một giá trị hoặc token dùng để tham chiếu tới một tài nguyên được quản lý bởi OS, runtime hoặc một subsystem. Handle có thể là số nguyên, pointer opaque, object reference hoặc identifier tùy API.

Từ “handle” có nhiều nghĩa:

- OS handle tới kernel object.
- File descriptor trên Unix-like OS.
- Runtime handle giữ reference tới object hoặc native resource.
- Application handle tới connection, session hoặc resource pool entry.
- Device handle do driver/API cung cấp.

Vì vậy, metric “handle count” phải nói rõ đang đếm loại handle nào và lấy từ tầng nào.

## 11. File descriptor và OS handle

Trên Unix-like OS, file descriptor thường là số nguyên trong bảng descriptor của process. Nó có thể đại diện cho file, socket, pipe, event hoặc một số loại kernel object.

Trên Windows, HANDLE là giá trị tham chiếu tới object được OS quản lý, ví dụ file, process, thread, event hoặc một số tài nguyên khác.

Các mô hình này không hoàn toàn tương đương:

- Một descriptor có thể tham chiếu tới open file description dùng chung sau duplicate/fork.
- Một Windows handle có thể tham chiếu tới kernel object qua handle table.
- Không phải mọi tài nguyên kernel đều được biểu diễn bằng cùng một loại handle.
- Runtime wrapper có thể giữ hoặc chia sẻ OS handle bên dưới.

Không nên so sánh số descriptor của Unix với tổng handle của Windows như thể chúng đo cùng một tập tài nguyên.

## 12. Runtime handle và object reference

Một số runtime có handle table hoặc reference wrapper để giữ object không bị di chuyển/thu hồi trong lúc native code sử dụng. Một số API dùng opaque handle để đại diện resource mà runtime quản lý.

Runtime handle có thể:

- Giữ object sống qua một ranh giới native.
- Cho phép truy cập object từ callback.
- Đại diện cho native allocation hoặc resource.
- Giữ liên kết tới OS handle.
- Là token cần release sau khi dùng.

Runtime handle count không nhất thiết bằng object count hay OS handle count. Cần đọc contract của API để hiểu handle đang giữ gì và khi nào phải release.

## 13. File handle và vòng đời file

Một file wrapper có thể quản lý buffering, encoding và trạng thái đọc/ghi; bên dưới OS cấp descriptor/handle.

Nên quan sát:

- Số file đang mở.
- Số descriptor/handle.
- Số stream/wrapper runtime.
- File open rate và close rate.
- Thời gian mở trung bình hoặc phân vị.
- File operation đang chờ.
- Lỗi open/close/flush.

Số file đang mở cao có thể là bình thường với server phục vụ nhiều file hoặc cache file descriptor. Nhưng nếu open rate liên tục cao hơn close rate và số lượng không trở về baseline sau khi tải giảm, cần kiểm tra cleanup.

## 14. Socket handle và network connection không giống nhau

Socket là endpoint giao tiếp do OS quản lý. Connection là quan hệ giao tiếp logic/protocol giữa các bên. Một socket có thể chưa kết nối, đang listen, đã established hoặc đang đóng; một application connection có thể được biểu diễn qua nhiều socket trong các mô hình proxy/tunnel.

Một số trạng thái socket thường gặp:

- Listening.
- Connecting.
- Established.
- Half-closed.
- Closing.
- Closed.

TCP còn có trạng thái trong kernel như TIME_WAIT. TIME_WAIT có thể tồn tại sau khi process đã đóng socket descriptor; do đó số TCP connection state trên host không nhất thiết bằng số socket handle đang mở trong process.

## 15. Phân biệt connection, session, lease và request

Các tầng thường bị gọi chung là connection:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Application connection | Quan hệ logic giữa ứng dụng và peer |
| Transport socket | Socket OS dùng để truyền dữ liệu |
| Pool connection | Connection được pool giữ để tái sử dụng |
| Pool lease/checkout | Quyền mượn một connection trong khoảng thời gian |
| Protocol session | Trạng thái phiên ở tầng protocol hoặc server |
| In-flight request | Một request đang xử lý trên connection |
| Remote session | Trạng thái được server/dịch vụ bên ngoài giữ |

Một HTTP connection có thể phục vụ nhiều request. Một request có thể đi qua proxy và nhiều connection. Một database connection trong pool có thể đang idle nhưng vẫn giữ session trên database server.

## 16. Connection pool: active, idle và leased

Connection pool thường có các nhóm:

- **Total:** tổng connection do pool quản lý.
- **Active/leased:** đang được consumer mượn.
- **Idle/available:** sẵn sàng tái sử dụng.
- **Pending/waiting:** request đang chờ lấy connection.
- **Creating:** connection đang được thiết lập.
- **Closing/expired:** connection đang được đóng hoặc loại khỏi pool.

Ví dụ:

~~~text
Pool maximum: 40
    total:      32
    active:     18
    idle:       14
    pending:     7
~~~

Pending count có thể tồn tại dù total nhỏ hơn maximum nếu một số connection đang được tạo, bị đánh dấu không hợp lệ hoặc pool có giới hạn riêng. Cần hiểu metric semantics của pool cụ thể.

## 17. Connection lifetime và timeout

Connection có thể được giữ lâu hơn request:

- Pool giữ connection idle để tái sử dụng.
- Server giữ session theo idle timeout.
- Proxy hoặc load balancer đóng connection sau một khoảng thời gian.
- Connection được rotate theo maximum lifetime.
- Một lease bị giữ quá lâu do request hoặc transaction chưa hoàn tất.

Nên đo:

- Connection age.
- Idle age.
- Lease duration.
- Time to establish.
- Time waiting for pool.
- Time since last I/O.
- Timeout/eviction/validation count.

Một connection idle lâu không tự động là leak nếu pool có chính sách và giới hạn rõ. Một lease active quá lâu có thể cho thấy consumer quên trả connection hoặc bị treo.

## 18. Tài nguyên khác ngoài thread, handle và connection

Để có bức tranh đầy đủ, cần cân nhắc:

- Timer và scheduled callback.
- Event subscription và I/O registration.
- Lock, semaphore và condition.
- Child process.
- Memory buffer và native allocation.
- Memory mapping.
- Queue entry và message.
- GPU/device context.
- Database transaction và distributed lease.
- Temporary file và mount.

Không phải mọi loại đều có một OS counter đơn giản. Có thể cần instrumentation trong runtime hoặc application.

## 19. Ownership và nơi tạo tài nguyên

Đếm được tài nguyên chưa đủ để biết ai chịu trách nhiệm. Một metric hữu ích nên gắn được tài nguyên với owner hoặc subsystem:

- Component tạo tài nguyên.
- API/call site mở tài nguyên.
- Request/job hoặc tenant liên quan nếu phù hợp.
- Pool hoặc scope sở hữu tài nguyên.
- Thời điểm tạo và thời điểm dự kiến cleanup.
- Lý do tài nguyên chưa được release.

Không nên gắn nhãn theo mọi request ID hoặc user ID vào metric time-series vì cardinality có thể tăng không giới hạn. Có thể dùng trace/log sampling hoặc resource snapshot có kiểm soát để tìm owner cụ thể.

## 20. Đếm hiện tại, tốc độ tạo và tốc độ giải phóng

Một count là gauge: giá trị có thể tăng và giảm theo thời gian. Để hiểu xu hướng, cần thêm rate:

- Open/create rate.
- Close/release rate.
- Allocation/free rate.
- Thread start/exit rate.
- Connection acquire/release rate.
- Task enqueue/dequeue/completion rate.

Nếu số lượng hiện tại tăng, hãy so sánh tốc độ tạo với tốc độ giải phóng. Trong một khoảng ổn định, nếu tạo nhiều hơn giải phóng trong thời gian dài, tồn lượng sẽ tăng.

~~~text
resource_count(t)
    = previous_count
    + created
    - released
    + imported_or_transferred
    - invalidated
~~~

Đây là mô hình khái quát; một số resource có thể được share, transfer hoặc tự thu hồi bởi OS.

## 21. Snapshot và time series

Hai cách quan sát bổ sung cho nhau:

- **Snapshot:** chụp trạng thái tại một thời điểm, có thể chứa loại tài nguyên, owner, age và stack/call site.
- **Time series:** ghi lại count/rate/latency theo thời gian để thấy trend, spike, seasonality và tương quan với tải.

Snapshot hữu ích khi sự cố đang xảy ra; time series giúp biết sự cố bắt đầu khi nào và có lặp lại hay không.

Một snapshot không nên được xem như sự thật đầy đủ về toàn bộ lifetime: tài nguyên có thể vừa được tạo hoặc đóng ngay sau thời điểm chụp.

## 22. Tuổi tài nguyên và phân bố lifetime

Count cao có thể bình thường nếu tài nguyên được tạo và đóng nhanh. Count thấp vẫn có thể che giấu một vài tài nguyên bị giữ vô thời hạn.

Nên quan sát:

- Age hiện tại của tài nguyên đang mở.
- Median, p95, p99 lifetime khi tài nguyên được release.
- Số tài nguyên vượt expected lifetime.
- Số lease/lock/task quá hạn.
- Số resource chưa có owner rõ.

Ví dụ, connection lease thông thường kéo dài vài chục millisecond nhưng một nhóm lease tồn tại nhiều phút có thể chỉ ra request bị treo hoặc thiếu cleanup.

## 23. So sánh với quota và headroom

Count chỉ có ý nghĩa khi so với giới hạn:

- Open descriptor count / descriptor limit.
- Thread count / process thread limit.
- Connection total / pool maximum.
- Memory usage / container memory limit.
- Child process count / PID limit.
- Queue depth / queue capacity.

**Headroom** là phần tài nguyên còn lại trước khi chạm giới hạn. Có thể biểu diễn:

\[
\text{headroom} = \text{limit} - \text{current usage}
\]

Với quota thay đổi hoặc có nhiều tầng, cần lấy đúng limit hiệu lực tại thời điểm đo. Không nên dùng maximum cấu hình của runtime nếu OS/container áp giới hạn thấp hơn.

## 24. Thread metrics cần theo dõi

Một bộ chỉ số thread/task có thể gồm:

| Metric | Ý nghĩa |
| --- | --- |
| process_thread_count | Số kernel thread thuộc process |
| runtime_worker_count | Số worker runtime |
| runtime_task_count | Số task/coroutine runtime đang quản lý |
| runnable_task_count | Task sẵn sàng nhưng đang chờ worker |
| blocked_thread_count | Thread đang blocked theo phân loại có sẵn |
| worker_busy_ratio | Tỷ lệ worker đang bận |
| task_queue_depth | Số task đang chờ |
| queue_wait_duration | Thời gian chờ trước khi task được chạy |
| thread_start_rate | Tốc độ tạo thread |
| thread_exit_rate | Tốc độ kết thúc thread |

Không phải runtime/OS nào cũng cung cấp tất cả metric. Cần ghi rõ nguồn và cách định nghĩa.

## 25. Handle metrics cần theo dõi

Tùy nền tảng, có thể theo dõi:

- Tổng descriptor/handle của process.
- Số handle theo loại nếu OS cung cấp.
- File descriptor đang mở.
- Socket descriptor và socket state.
- Runtime native handle count.
- Số handle được tạo/đóng theo thời gian.
- Tuổi của handle đang mở.
- Lỗi tạo tài nguyên mới do hết quota.

Nếu có thể, phân loại theo resource type thay vì chỉ theo tổng count. Tổng handle tăng có thể do socket pool tăng hợp lệ, trong khi file descriptor bị leak lại nằm trong một nhóm nhỏ.

## 26. Connection metrics cần theo dõi

Với connection pool hoặc network service, nên có:

- Total, active, idle, pending và creating.
- Connection acquire/release rate.
- Pool wait duration.
- Connection establishment duration.
- Connection age và idle age.
- Timeout, reset, validation failure và eviction.
- In-flight request count.
- Remote server session count nếu có quyền quan sát.

Không cộng socket count, pool connection count và request count thành một tổng vì chúng đo các tầng khác nhau.

## 27. Metrics cho tài nguyên đang giữ

Một bộ resource metrics có thể gồm:

- Timer count và timer overdue count.
- Event subscription count.
- Pending I/O count.
- Lock waiters và lock hold duration.
- Child process count và tuổi process.
- Native memory/buffer bytes.
- Temporary file count/bytes.
- GPU allocation/context count.
- Active transaction/lease count.

Với resource không có counter sẵn, có thể thêm instrumentation tại API tạo/giải phóng. Instrumentation phải xử lý cả exception, cancellation và transfer ownership để counter không bị lệch.

## 28. Kết hợp count, rate, latency và error

Một count cao không nhất thiết là vấn đề. Hãy kết hợp:

- **Count:** hiện đang giữ bao nhiêu?
- **Rate:** đang tạo/giải phóng nhanh thế nào?
- **Latency:** resource được chờ hoặc giữ trong bao lâu?
- **Error:** có thất bại khi tạo/đóng/checkout không?
- **Saturation:** còn bao nhiêu headroom?
- **Workload:** request rate, concurrency và traffic có tăng tương ứng không?

Ví dụ, connection count tăng cùng request rate rồi giảm sau đợt tải có thể là hành vi bình thường. Connection count tăng liên tục trong khi request rate ổn định và release rate thấp là dấu hiệu cần điều tra.

## 29. Dashboard và cách trình bày

Dashboard nên cho thấy cả giá trị hiện tại lẫn xu hướng:

- Count theo thời gian.
- Count so với quota/maximum.
- Create và release rate trên cùng trục thời gian.
- Age/lifetime percentile.
- Queue depth và wait duration.
- Error/timeout rate.
- Workload throughput và latency để đối chiếu.

Có thể chia theo process, instance, pool hoặc resource type. Tránh tạo hàng nghìn series theo request ID, connection ID hoặc tên file.

Một dashboard tốt giúp người vận hành trả lời “tài nguyên nào đang tăng, tăng từ lúc nào, ở instance nào, có chạm limit không và tải có thay đổi cùng lúc không?”.

## 30. Đặt ngưỡng và cảnh báo

Không nên đặt cảnh báo chỉ dựa trên một count tuyệt đối. Hãy cân nhắc:

- Tỷ lệ sử dụng so với quota.
- Tốc độ tăng trong một cửa sổ thời gian.
- Headroom dự kiến còn lại.
- Thời gian vượt ngưỡng.
- Error rate khi tạo resource.
- Queue wait hoặc latency tăng cùng count.
- Baseline theo giờ/ngày hoặc theo workload.

Ví dụ, cảnh báo khi descriptor usage vượt 80% limit trong vài phút và vẫn tăng; cảnh báo khác khi connection pool active chạm maximum kèm pending wait tăng. Các ngưỡng thực tế phải dựa trên tải và headroom của môi trường.

## 31. Phân biệt pool/cache có chủ đích với resource leak

Pool và cache thường giữ tài nguyên để giảm chi phí tạo lại. Giữ tài nguyên không tự động là leak.

Một pool hợp lệ thường có:

- Maximum size hoặc quota.
- Idle timeout hoặc eviction policy.
- Acquire/release contract.
- Metrics active/idle/pending.
- Shutdown/close behavior.

Một cache hợp lệ có:

- Capacity hoặc memory budget.
- Eviction policy.
- TTL hoặc invalidation rule.
- Metrics hit/miss/eviction.

Leak đáng nghi khi tài nguyên không có giới hạn, không được release sau khi consumer kết thúc, hoặc count/age tăng liên tục mà không theo workload.

## 32. Dấu hiệu thread leak và thread starvation

**Thread leak** có thể biểu hiện:

- Kernel thread count tăng theo mỗi request/job.
- Thread không giảm sau khi tải kết thúc.
- Nhiều thread có stack giống nhau và chờ cùng một điều kiện.
- Thread creation failure hoặc memory pressure do stack.

**Thread starvation** khác với leak:

- Thread count có thể ổn định.
- Worker đều bận hoặc bị block.
- Task queue và queue wait tăng.
- Throughput không theo kịp incoming work.

Khi điều tra, cần lấy thread dump/snapshot, xem stack/state, xác định owner và đối chiếu thread start/exit rate với workload.

## 33. Dấu hiệu handle leak

Handle leak có thể biểu hiện:

- Descriptor/handle count tăng theo thời gian.
- Số file/socket mở không giảm sau khi request hoàn tất.
- Lỗi tạo file/socket/event mới khi chạm limit.
- Một loại handle tăng nhanh hơn các loại khác.
- Resource age vượt expected lifetime.

Quy trình tìm:

1. Phân loại handle theo loại nếu OS hỗ trợ.
2. Chụp danh sách handle/descriptor tại thời điểm sự cố.
3. Tìm path, object type hoặc call site nếu công cụ cung cấp.
4. Đối chiếu component tạo và cleanup.
5. Kiểm tra exception/cancellation path.
6. Kiểm tra duplicate/inherited handle và ownership.

Không nên đóng handle chỉ vì nó có vẻ cũ nếu chưa biết owner; handle có thể đang được một operation hợp lệ sử dụng.

## 34. Dấu hiệu connection leak hoặc pool exhaustion

Các triệu chứng:

- Pool active chạm maximum và pending count tăng.
- Lease duration tăng bất thường.
- Connection không được trả sau khi transaction/request kết thúc.
- Idle connection quá nhiều hoặc không được evict.
- Socket count tăng dù application request rate không tăng.
- Database/server báo session vượt quota.

Phân biệt:

- **Connection leak:** consumer mượn connection nhưng không trả/đóng theo contract.
- **Pool undersizing:** pool nhỏ hơn concurrency cần thiết.
- **Slow dependency:** connection được giữ lâu vì query/remote service chậm.
- **Idle retention:** pool giữ connection có chủ đích.
- **Network state accumulation:** kernel hoặc middlebox còn trạng thái socket sau khi application close.

Mỗi nguyên nhân cần giải pháp khác nhau; tăng pool maximum có thể làm vấn đề nặng hơn nếu nguyên nhân là leak hoặc dependency chậm.

## 35. Chụp resource snapshot và tìm owner

Khi count bất thường, một resource snapshot có thể lưu:

- Resource type.
- Identifier nội bộ hoặc handle value nếu an toàn.
- Owner component/pool.
- Creation timestamp và age.
- Current state.
- Allocation/open call site hoặc stack trace đã lấy mẫu.
- Quan hệ với request/job theo sampling.

Không phải mọi OS/runtime đều cung cấp đầy đủ thông tin. Có thể kết hợp process inspection, runtime diagnostics, profiler, tracing và application instrumentation.

### Snapshot cần bảo vệ

Handle value, path, command line, connection endpoint hoặc stack trace có thể chứa thông tin nhạy cảm. Giới hạn quyền truy cập, thời gian lưu và nội dung thu thập theo mục đích điều tra.

## 36. Instrumentation và sai số đếm

Nếu tự đếm resource trong ứng dụng, counter phải được cập nhật đúng ở mọi đường đi:

- Create thành công.
- Create thất bại giữa chừng.
- Close/release thành công.
- Close/release lỗi.
- Transfer ownership.
- Duplicate/share.
- Cancel hoặc timeout.
- Process shutdown.

Nếu tăng counter trước khi create thành công nhưng không rollback khi lỗi, số đếm sẽ sai. Nếu giảm counter hai lần do close idempotent không được xử lý đúng, metric có thể âm hoặc thấp hơn thực tế.

Với thao tác đồng thời, cần cập nhật counter thread-safe và xác định rõ thời điểm count có hiệu lực.

## 37. Sampling, cardinality và chi phí quan sát

Quan sát chi tiết có thể tạo overhead:

- Thread dump dừng hoặc làm chậm process trong một khoảng.
- Enumerate mọi handle có thể tốn thời gian.
- Stack trace cho mọi allocation tăng CPU và memory.
- Label theo resource ID tạo cardinality rất lớn.
- Trace mọi connection event có thể tăng storage.

Nên dùng:

- Aggregate metrics liên tục.
- Snapshot theo ngưỡng hoặc khi có sự cố.
- Sampling stack trace.
- Ring buffer hoặc trace có thời hạn.
- Label có cardinality thấp như instance, pool và resource type.
- Access control và retention policy cho dữ liệu chi tiết.

Mục tiêu là đủ dữ liệu để điều tra nhưng không làm hệ thống suy giảm chỉ vì đang quan sát.

## 38. Ví dụ tổng hợp: API service dùng worker và database pool

Một API service nhận request, đưa vào task queue, chạy trên worker và truy cập database:

| Chỉ số | Giá trị ví dụ | Cách đọc |
| --- | ---: | --- |
| Kernel threads | 28 | Thread OS thuộc process |
| Runtime workers | 20 | Worker runtime hiện có |
| Tasks | 640 | Tổng task runtime quản lý |
| Runnable queue | 110 | Task đang chờ worker |
| Open OS handles | 310 | Handle/descriptor theo accounting của OS |
| Pool total | 32 | Connection do pool quản lý |
| Pool active | 32 | Connection đang được mượn |
| Pool idle | 0 | Không còn connection rảnh |
| Pool pending | 75 | Request đang chờ connection |
| Active requests | 140 | Request đang được xử lý |

Những con số này gợi ý hai điểm cần kiểm tra: worker queue đang chờ và database pool đã bão hòa. Cần xem worker có đang block khi chờ database không, lease duration có tăng không, query latency có cao không và connection có được trả sau transaction không.

Chỉ tăng worker count có thể làm số request chờ database tăng thêm. Cần tìm bottleneck trước khi tăng concurrency.

## 39. Quy trình chẩn đoán tài nguyên tăng bất thường

1. **Xác định metric:** thread, task, handle, socket, pool connection hay resource khác?
2. **Xác định tầng:** runtime, process, OS, container hay dịch vụ bên ngoài?
3. **Kiểm tra định nghĩa:** metric đang đếm active, idle, pending, total hay cumulative?
4. **So sánh baseline:** count có tương ứng với request rate hoặc workload không?
5. **Xem create/release rate:** tốc độ tạo có lớn hơn tốc độ giải phóng không?
6. **Xem age/lifetime:** có resource nào tồn tại vượt expected lifetime?
7. **So với quota:** headroom còn bao nhiêu và limit hiệu lực ở tầng nào?
8. **Lấy snapshot:** xác định owner, state và call site nếu có thể.
9. **Đối chiếu latency/error:** queue wait, timeout, allocation failure hoặc system call failure có tăng không?
10. **Kiểm tra lifecycle:** exception, cancellation, timeout và shutdown có cleanup không?
11. **Kiểm tra dependency:** pool, remote service hoặc kernel có đang giữ tài nguyên lâu hơn?
12. **Thay đổi có kiểm soát:** sửa ownership/limit/timeout rồi quan sát count có trở về baseline không.

## 40. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Thread count bằng task count.” | Runtime có thể multiplex nhiều task lên một nhóm kernel thread. |
| “Nhiều thread luôn làm chương trình nhanh hơn.” | Thread dư có thể tăng context switching, stack memory và contention. |
| “Handle count là một loại tài nguyên duy nhất.” | Handle có nhiều nghĩa và phụ thuộc OS/runtime/API. |
| “File descriptor count bằng số file đang mở.” | Descriptor có thể đại diện socket, pipe và object khác; một file cũng có thể có nhiều descriptor. |
| “Socket count bằng connection count.” | Socket có thể listen/chưa connect/đóng; connection và request là khái niệm tầng khác. |
| “Pool idle connection là leak.” | Pool có thể giữ connection idle có giới hạn để tái sử dụng. |
| “Count ổn định nghĩa không có leak.” | Một số ít resource bị giữ vô thời hạn vẫn có thể là leak hoặc gây starvation. |
| “Count tăng nghĩa leak.” | Tải tăng hoặc pool mở rộng hợp lệ cũng làm count tăng. |
| “Chỉ cần chụp một snapshot.” | Cần time series, rate và lifetime để thấy xu hướng. |
| “Tăng limit luôn sửa được resource exhaustion.” | Có thể chỉ trì hoãn leak hoặc làm host cạn tài nguyên nhanh hơn. |
| “Thread count thấp nghĩa CPU không bão hòa.” | Worker có thể bận, queue dài hoặc process bị quota throttle. |
| “OS đóng tất cả tài nguyên ngay khi ứng dụng không còn reference.” | Nhiều wrapper/handle cần explicit cleanup; reference mất không đồng nghĩa tài nguyên đã release. |

## 41. Tự kiểm tra

**Câu 1.** Vì sao cần phân biệt task, worker và kernel thread?

**Câu 2.** File descriptor trên Unix-like OS có thể đại diện cho những tài nguyên nào?

**Câu 3.** Vì sao OS socket count có thể khác connection pool count?

**Câu 4.** Active, idle và pending trong connection pool có ý nghĩa gì?

**Câu 5.** Vì sao count cần được kết hợp với create/release rate và resource age?

**Câu 6.** Làm sao phân biệt thread leak với thread starvation?

**Câu 7.** Vì sao pool giữ idle connection không nhất thiết là leak?

**Câu 8.** Những metric nào giúp phát hiện connection pool exhaustion?

**Câu 9.** Vì sao không nên gắn mọi resource ID vào metric label?

**Câu 10.** Khi resource count tăng liên tục nhưng request rate ổn định, cần điều tra theo thứ tự nào?

### Gợi ý đáp án

1. Task là công việc logic, worker là đơn vị thực thi của runtime, kernel thread là tài nguyên OS được scheduler lập lịch; số lượng và vòng đời khác nhau.
2. File, socket, pipe, event và một số kernel object khác tùy OS.
3. Pool đếm connection logic/lease theo abstraction; OS đếm socket/handle và còn có trạng thái TCP tồn tại trong kernel sau khi descriptor đóng.
4. Active là đang được mượn, idle là sẵn sàng tái sử dụng, pending là consumer đang chờ lấy connection.
5. Count là snapshot; rate cho biết tạo/đóng, age cho biết resource bị giữ lâu. Kết hợp giúp phân biệt tải bình thường với leak.
6. Leak thường có thread count tăng và không giảm sau tải; starvation có thể giữ count ổn định nhưng worker bị block/bận, queue wait tăng.
7. Pool giữ connection có chủ đích để giảm chi phí tạo lại nếu có maximum size, idle timeout và cleanup policy.
8. Pool total/maximum, active, idle, pending, acquire wait, lease duration, timeout và connection establishment failure.
9. Cardinality/time-series storage có thể tăng không giới hạn; dùng aggregate metrics và snapshot/trace sampling để tìm resource cụ thể.
10. Xác định tầng/metric semantics, so baseline, xem create-release rate, age, quota/headroom, snapshot owner/call site, rồi kiểm tra cleanup và dependency.

## 42. Ghi nhớ

Khi quan sát số lượng tài nguyên, hãy hỏi:

1. **Đang đếm loại gì?** Task, worker, kernel thread, OS handle, runtime handle, socket, connection hay request?
2. **Đang đếm ở tầng nào?** Runtime, process, kernel, container, pool hay dịch vụ ngoài?
3. **Trạng thái nào được tính?** Active, idle, pending, blocked, closing hay cumulative?
4. **Ai đang giữ tài nguyên?** Component, request, pool, thread, process hoặc remote service nào?
5. **Tài nguyên sống bao lâu?** Age/lifetime có vượt contract không?
6. **Tốc độ thay đổi ra sao?** Create/open/acquire có cân bằng release/close không?
7. **Còn bao nhiêu headroom?** Limit hiệu lực và quota ở từng tầng là bao nhiêu?
8. **Có tín hiệu đi kèm nào?** Queue wait, latency, timeout, CPU throttling hoặc allocation failure?
9. **Có thể lấy snapshot an toàn không?** Có owner/call site mà không làm lộ dữ liệu nhạy cảm không?

Số thread, handle, connection và các tài nguyên đang giữ cần được quan sát theo đúng định nghĩa và tầng quản lý. Task không đồng nghĩa kernel thread; runtime wrapper không đồng nghĩa OS handle; pool lease không đồng nghĩa socket hay remote session. Count cần đi cùng create/release rate, age/lifetime, trạng thái active/idle/pending, quota/headroom và workload. Pool/cache có giới hạn có thể giữ tài nguyên hợp lệ; count tăng không tự động là leak, cũng như count ổn định không chứng minh mọi resource đều được cleanup.

Đối với **runtime của chương trình và phần mềm nói chung**, kết hợp metrics, time series, resource snapshot và ownership giúp phát hiện thread/handle/connection leak, nhận ra pool exhaustion và starvation, hiểu resource limit thực tế, rồi xử lý đúng nguyên nhân thay vì chỉ tăng quota.
