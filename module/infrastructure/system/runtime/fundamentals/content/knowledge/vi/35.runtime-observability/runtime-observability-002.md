# Trạng thái tiến trình, trạng thái luồng và tiến độ công việc

## 1. Vì sao cần phân biệt ba loại trạng thái?

Khi quan sát một chương trình đang chạy, ta thường hỏi: tiến trình còn sống không, luồng đang chạy hay đang chờ, và công việc đã hoàn thành tới đâu? Ba câu hỏi này liên quan với nhau nhưng không cùng nói về một đối tượng.

- **Process state (trạng thái tiến trình):** mô tả vòng đời và tình trạng của một tiến trình ở cấp hệ điều hành.
- **Thread state (trạng thái luồng):** mô tả một luồng thực thi đang được lập lịch, chờ tài nguyên hay đã kết thúc.
- **Work progress (tiến độ công việc):** mô tả một request, task, job, transaction hoặc workflow đã đi tới bước nào và còn bao nhiêu việc.

Một process có thể ở trạng thái running theo nghĩa tiến trình tồn tại và chưa kết thúc, nhưng mọi thread của nó đều đang chờ I/O. Một thread có thể ở trạng thái waiting trong khi công việc mà nó khởi tạo vẫn tiếp tục ở một worker khác. Một job có thể đang xử lý hàng nghìn bản ghi dù thread quan sát ban đầu đã trả về.

Nếu gộp ba lớp thành một trạng thái như “đang chạy”, hệ thống dễ đưa ra kết luận sai: process còn sống nhưng bị deadlock; thread chờ là bình thường nhưng bị báo lỗi; job đã hết deadline nhưng vẫn được coi là đang tiến triển; hoặc request đã hoàn tất nhưng worker vẫn giữ tài nguyên.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Vì vậy, bài này áp dụng cho process, thread, worker, event loop, task bất đồng bộ, dịch vụ nền và workflow ở nhiều loại phần mềm.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vòng đời process, trạng thái thread và tiến độ công việc.
2. Giải thích các trạng thái created, ready/runnable, running, blocked/waiting, suspended và terminated.
3. Hiểu vì sao tên và cách biểu diễn trạng thái phụ thuộc hệ điều hành.
4. Phân biệt thread kernel, thread do runtime quản lý và task bất đồng bộ.
5. Nhận diện trạng thái chờ bình thường, starvation, deadlock và tiến trình không tiến triển.
6. Theo dõi tiến độ bằng counter, checkpoint, heartbeat và timestamp.
7. Kết hợp process/thread metrics với work-level metrics để chẩn đoán.
8. Phân biệt liveness, readiness và khả năng hoàn tất công việc.

## 2. Ba lớp quan sát

Một hệ thống có thể được quan sát theo ba lớp:

~~~text
Process lifecycle
    |
    +-- Process exists / starts / exits
            |
            v
Thread scheduling state
    |
    +-- Runnable / running / waiting / blocked
            |
            v
Application work progress
    |
    +-- Queued / active / checkpointed / completed
~~~

Các lớp liên hệ với nhau nhưng không ánh xạ một-một.

### 2.1. Process là đơn vị quản lý của hệ điều hành

Process thường có không gian địa chỉ, tài nguyên và định danh riêng theo mô hình hệ điều hành. Nó có thể chứa một hoặc nhiều thread, các handle, socket, file descriptor và vùng nhớ.

### 2.2. Thread là đơn vị thực thi được lập lịch

Thread có execution context như program counter, stack và register state. Kernel scheduler hoặc runtime scheduler quyết định khi nào thread được chạy, tùy mô hình triển khai.

### 2.3. Work item là đơn vị nghiệp vụ hoặc ứng dụng

Work item có thể là request, task, message, batch, transaction, scheduled job hoặc workflow. Nó có trạng thái riêng, có thể tồn tại lâu hơn một thread và thậm chí lâu hơn process đã nhận nó.

### 2.4. Một process có thể xử lý nhiều work item

Một server process có thể dùng thread pool hoặc event loop để xử lý hàng nghìn request. Trạng thái process không cho biết từng request đã hoàn thành hay đang chờ.

### 2.5. Một work item có thể đi qua nhiều process

Một workflow có thể được gateway nhận, service A xử lý, message broker lưu, service B tiếp tục và worker C hoàn tất. Không thể suy ra tiến độ toàn workflow từ trạng thái của một process.

## 3. Vòng đời của process

Process thường đi qua một số giai đoạn khái niệm:

~~~text
CREATED
   |
   v
STARTING
   |
   v
RUNNING
   |
   +----> STOPPING
   |          |
   |          v
   |       EXITED
   |
   +----> FAILED / CRASHED
~~~

Tên trạng thái và số giai đoạn thực tế tùy hệ điều hành, service manager và runtime. Sơ đồ trên mô tả vòng đời ở cấp ứng dụng, không phải danh sách trạng thái chuẩn của mọi kernel.

### 3.1. Created

Một yêu cầu tạo process đã được đưa ra. Hệ điều hành có thể đã cấp một số cấu trúc quản lý nhưng chương trình chưa thực sự bắt đầu thực thi.

### 3.2. Starting

Hệ điều hành nạp executable, thiết lập address space, loader, thư viện, môi trường và thread ban đầu. Runtime có thể tiếp tục khởi tạo cấu hình, logging, worker pool và dependency.

### 3.3. Running

Process đã được tạo và chưa kết thúc. Từ “running” trong dashboard có thể chỉ có nghĩa process còn tồn tại; nó không chứng minh thread đang được CPU cấp thời gian hoặc công việc đang tiến triển.

### 3.4. Stopping

Process đang thực hiện shutdown. Ứng dụng có thể ngừng nhận công việc mới, drain queue, hoàn tất request đang chạy, flush dữ liệu và đóng tài nguyên.

### 3.5. Exited

Process đã kết thúc và hệ điều hành ghi nhận exit status hoặc thông tin kết thúc theo cơ chế của nền tảng. Process supervisor có thể thu thập kết quả và quyết định có restart hay không.

### 3.6. Failed/crashed

Đây là cách phân loại ở cấp vận hành để mô tả kết thúc bất thường. Một số hệ điều hành chỉ cung cấp exit code, signal hoặc exception status; hệ thống giám sát suy ra nhóm failure từ các dữ kiện đó.

## 4. Process state của hệ điều hành không có một bảng tên thống nhất

Mỗi hệ điều hành có mô hình process/thread và cách trình bày trạng thái riêng. Không nên xem các tên trong một công cụ quan sát là bộ trạng thái chuẩn áp dụng ở mọi nền tảng.

### 4.1. Ví dụ trên Linux

Các công cụ như ps hoặc procfs có thể trình bày những ký hiệu trạng thái task như:

| Ký hiệu thường gặp | Ý nghĩa khái quát |
| --- | --- |
| R | Runnable hoặc đang chạy |
| S | Interruptible sleep |
| D | Uninterruptible sleep, thường gặp khi chờ một số hoạt động kernel/I/O |
| T | Stopped hoặc bị job-control signal dừng |
| t | Traced/stopped trong một số ngữ cảnh debug |
| Z | Zombie: đã kết thúc nhưng chưa được parent thu thập trạng thái |
| I | Idle kernel thread trong một số phiên bản/kernel context |

Đây là cách trình bày của Linux, không phải taxonomy phổ quát. Một ký hiệu còn có thể phản ánh trạng thái của task/thread chứ không chỉ process theo cách người dùng thường hiểu.

### 4.2. Windows

Windows quản lý process và thread với các cấu trúc kernel riêng. Thread có thể ở các trạng thái như ready, running, waiting hoặc transition theo cách diễn giải của công cụ. Process thường được quan sát qua việc tồn tại, handle, exit status và quan hệ với job object/service manager.

### 4.3. Hệ điều hành khác

Các hệ thống Unix-like, Windows, RTOS và nền tảng nhúng có thể khác nhau về trạng thái, mức chi tiết và ý nghĩa. Runtime nên dùng API của nền tảng và chuẩn hóa ở lớp quan sát của chính nó nếu cần so sánh đa nền tảng.

### 4.4. State label có thể là snapshot

Một công cụ có thể lấy trạng thái tại một thời điểm. Thread có thể chuyển từ runnable sang running rồi waiting chỉ trong vài microsecond. Snapshot đơn lẻ không mô tả đầy đủ lịch sử hoặc nguyên nhân.

## 5. Trạng thái của thread

Một thread thường trải qua các trạng thái lập lịch khái niệm:

- **New/created:** đã được tạo nhưng chưa tham gia thực thi.
- **Ready/runnable:** có thể chạy nhưng đang chờ CPU.
- **Running:** đang được CPU thực thi.
- **Blocked/waiting:** chờ một điều kiện như lock, I/O, event, timer hoặc kết quả công việc khác.
- **Suspended:** bị tạm dừng theo cơ chế runtime hoặc hệ điều hành.
- **Terminated:** đã kết thúc và không còn tiếp tục thực thi.

Không phải nền tảng nào cũng công khai đầy đủ những tên này hoặc có cùng quy tắc chuyển trạng thái.

### 5.1. Ready khác với running

Thread ready có công việc để chạy nhưng chưa được scheduler cấp CPU. Nếu nhiều thread runnable hơn số CPU hiệu dụng, một số thread phải chờ.

### 5.2. Running là trạng thái tại một thời điểm

Trên hệ thống nhiều CPU, nhiều thread có thể running đồng thời. Trên một CPU logic, tại một thời điểm chỉ một thread được thực thi trên CPU đó, dù hệ thống có thể chuyển thread rất nhanh.

### 5.3. Waiting không đồng nghĩa với lỗi

Thread có thể chờ socket, disk, timer, condition variable, semaphore hoặc một task bất đồng bộ. Chờ là trạng thái bình thường nếu có điều kiện đánh thức và thời gian chờ phù hợp.

### 5.4. Blocked trên lock

Thread có thể chờ mutex hoặc lock đang được thread khác giữ. Nếu thời gian chờ tăng, cần xem lock holder có tiến triển không, có contention bất thường hay deadlock.

### 5.5. Suspended khác với waiting

Suspended thường biểu thị thread bị tạm dừng theo một lệnh hoặc cơ chế quản lý. Waiting thường biểu thị thread tự nhường CPU để chờ điều kiện. Ý nghĩa cụ thể phụ thuộc API/runtime.

## 6. Runnable, running và waiting trong scheduler

Scheduler quyết định thread nào được chạy trên CPU. Ba trạng thái runnable, running và waiting giúp phân biệt thiếu CPU với chờ một tài nguyên khác.

~~~text
             +----------------------+
             |                      |
             v                      |
READY ----> RUNNING ----> WAITING ---+
  ^             |
  |             +----> TERMINATED
  |
  +---- event / I/O / lock becomes available
~~~

Sơ đồ khái niệm có thể đơn giản hóa nhiều chuyển trạng thái thực tế.

### 6.1. Ready queue

Thread runnable được scheduler đưa vào một hoặc nhiều run queue. Queue dài có thể là dấu hiệu CPU contention hoặc affinity quá hẹp.

### 6.2. Preemption

Scheduler có thể tạm dừng thread đang chạy để cấp CPU cho thread khác, ví dụ khi hết time slice hoặc có thread ưu tiên cao hơn. Thread bị preempt thường trở lại trạng thái runnable chứ không phải blocked.

### 6.3. Blocking

Khi thread chờ I/O hoặc lock theo kiểu blocking, nó không thể tiếp tục cho tới khi điều kiện thay đổi. CPU có thể được cấp cho thread khác.

### 6.4. Wake-up

Khi I/O hoàn tất, timer đến hạn hoặc lock được giải phóng, thread có thể trở lại runnable. Được đánh thức không có nghĩa chạy ngay; nó vẫn cần chờ scheduler.

### 6.5. Thời gian chờ scheduler

Một thread có thể được đánh thức nhưng vẫn chờ CPU. Vì vậy, thời gian từ event completion tới lúc thread thực sự chạy lại là một phần latency cần quan sát.

## 7. Kernel thread, user-level thread và task

Không phải mọi đơn vị thực thi mà ứng dụng gọi là “thread” đều tương ứng một thread kernel.

### 7.1. Kernel thread

Kernel thread được hệ điều hành lập lịch. Nó có execution context do kernel quản lý và thường được nhìn thấy trong công cụ hệ thống.

### 7.2. User-level thread

User-level thread hoặc fiber có thể được runtime quản lý và multiplex trên một nhóm kernel thread. Việc chuyển giữa các user-level thread có thể do runtime thực hiện mà không cần kernel context switch cho mỗi lần.

### 7.3. Task/coroutine

Task hoặc coroutine thường biểu diễn một đơn vị công việc có thể tạm dừng và tiếp tục. Nó có thể chuyển giữa worker thread và không nhất thiết gắn cố định với một thread.

### 7.4. Một kernel thread có thể chạy nhiều task theo thời gian

Event loop hoặc task scheduler có thể chạy task A, tạm dừng A khi chờ I/O rồi chạy task B trên cùng kernel thread. Trong thời gian A chờ, thread có thể vẫn chạy công việc khác.

### 7.5. Task waiting không có nghĩa thread waiting

Một task đang chờ future hoặc network response có thể được lưu trong runtime scheduler. Kernel thread xử lý task đó được trả về pool và chạy task khác. Dashboard chỉ xem thread có thể bỏ lỡ trạng thái của từng task.

## 8. Trạng thái của công việc trong ứng dụng

Work item có lifecycle riêng, thường có các trạng thái:

~~~text
CREATED
   |
   v
QUEUED
   |
   v
ACCEPTED / DISPATCHED
   |
   v
RUNNING
   |
   +----> WAITING / RETRYING
   |           |
   |           +----> RUNNING
   |
   +----> COMPLETED
   |
   +----> FAILED
   |
   +----> CANCELLED / EXPIRED
~~~

Tên trạng thái phụ thuộc mô hình ứng dụng. Một queue có thể phân biệt accepted và queued; workflow có thể có nhiều trạng thái trung gian hơn.

### 8.1. Created

Work item được tạo trong ứng dụng hoặc nhận từ caller nhưng chưa được đưa vào queue.

### 8.2. Queued

Công việc đang chờ consumer hoặc worker. Nó có thể chưa chiếm thread nhưng vẫn giữ bộ nhớ, message lease hoặc tài nguyên khác.

### 8.3. Dispatched/running

Công việc đã được giao cho worker hoặc bắt đầu thực thi. Điều này không nhất thiết có nghĩa CPU đang thực thi nó liên tục; worker có thể đang chờ I/O.

### 8.4. Waiting

Công việc đang chờ dependency, timer, lock, approval hoặc một event khác. Runtime có thể lưu continuation và giải phóng worker thread.

### 8.5. Retrying

Công việc đã thất bại tạm thời và được lên lịch thử lại. Cần phân biệt retry đang chờ với retry đang thực thi và giới hạn tổng số lần thử.

### 8.6. Completed

Công việc hoàn tất theo contract. Một request có thể trả response trước khi tác vụ nền liên quan hoàn tất; cần xác định rõ completion ở ranh giới nào.

### 8.7. Failed

Công việc kết thúc với lỗi không thể hoặc không được tiếp tục theo policy. Nên lưu error category, attempt và checkpoint cuối cùng nếu phù hợp.

### 8.8. Cancelled/expired

Công việc bị hủy theo yêu cầu hoặc hết deadline. Cancellation có thể cần thời gian lan tới các thao tác con; expired không nhất thiết có nghĩa worker đã ngừng ngay lập tức.

## 9. Process còn sống không chứng minh hệ thống khỏe

Process supervisor thường kiểm tra process còn tồn tại hoặc có phản hồi. Nhưng một process có thể tồn tại mà không thể phục vụ công việc.

Các tình huống:

- Tất cả worker đều bị block trên một dependency.
- Event loop bị một callback blocking.
- Thread chính deadlock.
- Queue tăng nhưng consumer không hoàn tất việc.
- Process không nhận được request do socket hoặc listener lỗi.
- Runtime đang ở trạng thái shutdown nhưng process chưa thoát.

### 9.1. Liveness

Liveness trả lời process/runtime có còn sống và có khả năng tiếp tục hoạt động hay không. Nếu liveness thất bại, hệ thống quản lý có thể restart theo policy.

### 9.2. Readiness

Readiness trả lời instance có sẵn sàng nhận công việc mới hay không. Process có thể live nhưng not ready vì dependency bắt buộc chưa sẵn sàng, đang drain hoặc chưa khởi tạo xong.

### 9.3. Progress health

Một hệ thống có thể live và ready nhưng job cụ thể không tiến triển. Cần theo dõi progress/heartbeat theo công việc, queue age và thời gian không có checkpoint.

### 9.4. Không dùng một health check cho mọi câu hỏi

Health check nên có mục đích rõ. Nếu liveness phụ thuộc trực tiếp vào database tạm thời chậm, orchestrator có thể restart hàng loạt process và làm tình hình xấu hơn. Nếu readiness chỉ kiểm tra process còn sống, traffic có thể tiếp tục đi vào instance không thể xử lý.

## 10. Trạng thái không tiến triển: starvation và deadlock

Một thread hoặc work item có thể không tiến triển vì nhiều nguyên nhân khác nhau.

### 10.1. Starvation

Starvation xảy ra khi một thread hoặc công việc liên tục không được cấp tài nguyên cần thiết vì các công việc khác luôn được ưu tiên. Nó vẫn có thể runnable hoặc queued nhưng không được phục vụ đủ.

### 10.2. Deadlock

Deadlock xảy ra khi các hoạt động chờ lẫn nhau theo một chu trình và không thể tự tiến triển. Ví dụ, thread A giữ lock 1 chờ lock 2, trong khi thread B giữ lock 2 chờ lock 1.

### 10.3. Livelock

Trong livelock, các thread vẫn hoạt động và liên tục phản ứng, nhưng không tạo được tiến triển hữu ích. Ví dụ, hai thành phần liên tục nhường hoặc retry theo cùng một mẫu.

### 10.4. Hung/stuck work

Một công việc có thể bị kẹt vì dependency không phản hồi, mất event đánh thức, bug trạng thái hoặc điều kiện không bao giờ xảy ra. Nó không nhất thiết tạo deadlock giữa các thread.

### 10.5. Chẩn đoán cần nhiều tín hiệu

Stack trace, lock owner, wait reason, queue age, heartbeat và lịch sử trạng thái giúp phân biệt chờ bình thường với starvation, deadlock hoặc stuck work.

## 11. Trạng thái process/thread là snapshot; progress là lịch sử

State mô tả tình trạng tại một thời điểm. Progress mô tả sự thay đổi theo thời gian.

Ví dụ, một worker ở trạng thái running lúc 10:00 không cho biết nó đã xử lý bao nhiêu bản ghi. Một job có 80% tiến độ lúc 10:00 cho biết đã hoàn tất một phần công việc, nhưng không chứng minh worker hiện tại đang hoạt động.

### 11.1. State snapshot

Snapshot có thể chứa trạng thái hiện tại, thread count, CPU usage, queue depth, wait reason và timestamp lấy mẫu.

### 11.2. Progress event

Progress event ghi nhận một mốc như bắt đầu batch, hoàn tất checkpoint, xử lý thêm N item hoặc chuyển bước workflow. Chuỗi event tạo thành lịch sử tiến độ.

### 11.3. State có thể đổi mà progress không đổi

Thread có thể liên tục chuyển runnable/running/waiting nhưng job không hoàn tất thêm bản ghi. Đây có thể là retry loop hoặc contention.

### 11.4. Progress có thể đổi trong khi process không đổi

Một process vẫn ở trạng thái running trong nhiều giờ nhưng job tiến triển qua nhiều checkpoint. Process state không phản ánh các thay đổi này.

## 12. Đo tiến độ bằng counter và checkpoint

Một công việc có thể báo tiến độ qua những đơn vị đo phù hợp:

- Số item đã xử lý và tổng số item.
- Số byte đã đọc/ghi.
- Số bước workflow đã hoàn tất.
- Số message đã acknowledge.
- Số partition hoặc shard đã xử lý.
- Số checkpoint đã commit.
- Số task con còn lại.

### 12.1. Counter

Counter cho biết lượng công việc đã hoàn tất hoặc đang tồn tại. Counter cần định nghĩa rõ tăng khi bắt đầu, khi xử lý xong hay khi commit thành công.

### 12.2. Checkpoint

Checkpoint ghi lại vị trí có thể tiếp tục sau restart hoặc retry. Nó cần nhất quán với dữ liệu đã commit để tránh bỏ sót hoặc xử lý trùng.

### 12.3. Percentage có thể gây hiểu nhầm

Một job báo 90% có thể còn 10% rất nặng. Nếu tổng công việc chưa biết chính xác, phần trăm chỉ là ước lượng. Nên kèm đơn vị, mẫu số và cách tính.

### 12.4. Monotonic progress

Với một job không cho phép quay lui, counter completed nên tăng đơn điệu. Nếu retry hoặc rollback làm số liệu giảm, cần xác định đó là progress committed, progress attempted hay estimate.

### 12.5. Progress theo stage

Workflow nhiều bước có thể báo stage hiện tại và tiến độ trong stage thay vì một percentage tổng giả chính xác.

## 13. Heartbeat và phát hiện công việc bị kẹt

Heartbeat là tín hiệu định kỳ cho biết process, worker hoặc job vẫn đang phát ra dấu hiệu hoạt động.

### 13.1. Heartbeat của process

Process heartbeat có thể chứng minh một phần runtime vẫn chạy và có thể phát tín hiệu. Nó không nhất thiết chứng minh mọi worker hoặc mọi dependency đều khỏe.

### 13.2. Heartbeat của worker

Worker heartbeat có thể ghi nhận worker còn sống, nhưng worker bị loop vô ích vẫn có thể heartbeat đều. Nên kết hợp với số lượng công việc hoàn tất hoặc checkpoint.

### 13.3. Heartbeat của job

Job heartbeat nên gắn với job ID, attempt và timestamp. Nếu job dài có các giai đoạn chờ hợp lệ, heartbeat có thể báo stage và lý do đang chờ.

### 13.4. Heartbeat timeout

Nếu không nhận heartbeat trong một khoảng thời gian, hệ thống có thể đánh dấu suspect/stale. Không nên lập tức kết luận process đã chết; network partition, scheduler delay hoặc host pause cũng có thể làm heartbeat trễ.

### 13.5. Heartbeat không thay thế deadline

Một job có thể heartbeat đều nhưng không hoàn tất trước deadline. Deadline giới hạn thời gian được phép; heartbeat chỉ là tín hiệu hoạt động hoặc tiến triển.

## 14. Wait reason: đang chờ điều gì?

Biết thread đang waiting chưa đủ để chẩn đoán. Cần xác định nguyên nhân chờ nếu nền tảng cung cấp.

Các nhóm wait reason:

- **I/O wait:** chờ disk, network hoặc thiết bị.
- **Lock wait:** chờ mutex, monitor hoặc spinlock.
- **Condition/event wait:** chờ điều kiện hoặc tín hiệu.
- **Timer wait:** chờ thời điểm đến hạn.
- **Join/future wait:** chờ thread hoặc task khác hoàn tất.
- **Resource wait:** chờ connection, semaphore, buffer hoặc permit.
- **Scheduler wait:** runnable nhưng chưa được cấp CPU.
- **External approval:** công việc chờ người dùng hoặc hệ thống bên ngoài.

### 14.1. Wait duration

Thời gian chờ giúp phân biệt một lần chờ ngắn bình thường với một wait bất thường. Nên đo theo loại resource và operation.

### 14.2. Wait owner

Với lock hoặc future, biết ai đang giữ lock hoặc task nào cung cấp kết quả giúp tìm dependency của việc chờ.

### 14.3. Không phải mọi wait đều có owner là thread

Task có thể chờ một message, timer hoặc service bên ngoài. Owner có thể là queue, scheduler hoặc dependency, không phải một thread cụ thể.

### 14.4. Chờ có thể là hành vi tiết kiệm tài nguyên

Thread nhường CPU khi chờ I/O thường tốt hơn busy-wait liên tục. Cần đánh giá wait theo ngữ cảnh, không xem mọi thời gian chờ là lãng phí.

## 15. CPU time, wall-clock time và progress

CPU time đo thời gian CPU thực sự dành cho thread/process; wall-clock time đo thời gian thực trôi qua.

### 15.1. CPU time cao

CPU time tăng nhanh có thể cho thấy workload đang tính toán hoặc có vòng lặp tốn CPU. Cần xem throughput và progress counter để biết CPU đang tạo ra kết quả hữu ích hay chỉ lặp.

### 15.2. Wall time cao nhưng CPU time thấp

Điều này thường gợi ý công việc đang chờ I/O, lock, timer, scheduler hoặc dependency. Nó không tự chứng minh nguyên nhân cụ thể.

### 15.3. CPU time và wall time không nhất thiết tỷ lệ một-một

Một process nhiều thread có thể tích lũy CPU time lớn hơn wall time vì nhiều thread chạy song song. Một thread bị deschedule hoặc chờ I/O có thể có wall time tăng mà CPU time gần như không đổi.

### 15.4. Throughput kết hợp với time

Đo số item hoàn tất mỗi giây cùng CPU time và wall time giúp đánh giá hiệu quả. CPU tăng mà completed count đứng yên có thể là dấu hiệu retry, contention hoặc vòng lặp không hữu ích.

## 16. Thread count và cấu trúc worker

Thread count là một snapshot hữu ích nhưng không đủ để đánh giá năng lực.

### 16.1. Nhiều thread không đồng nghĩa nhiều throughput

Quá nhiều thread có thể làm context switch, stack memory, lock contention và scheduler overhead tăng.

### 16.2. Ít thread không nhất thiết là lỗi

Event-driven runtime có thể dùng ít kernel thread để xử lý nhiều task bất đồng bộ. Điều quan trọng là queue, latency và progress.

### 16.3. Thread pool

Thread pool giữ một nhóm worker để tránh tạo/hủy thread liên tục. Cần theo dõi worker active, idle, queue depth, queue age và task duration.

### 16.4. Worker starvation

Nếu mọi worker đều chạy task chờ một task con được xếp vào cùng pool, pool có thể bị starvation. Cần tách pool, dùng asynchronous wait hoặc bảo đảm capacity cho continuation.

### 16.5. Thread leak

Thread được tạo nhưng không kết thúc hoặc không được trả về pool có thể làm thread count tăng dần. Cần theo dõi thread lifecycle, creation rate và stack/owner.

## 17. Process identity và quan hệ cha-con

Để theo dõi process qua thời gian, chỉ dùng PID có thể không đủ.

### 17.1. PID có thể được tái sử dụng

Sau khi process kết thúc và hệ điều hành thu hồi định danh, PID có thể được cấp lại cho process khác. Một metric/log chỉ gắn PID có thể vô tình nối dữ liệu của hai process khác nhau.

### 17.2. Process start time

Kết hợp PID với start time hoặc một process instance identifier giúp phân biệt các lần chạy. Trong môi trường container/orchestrator, còn có thể cần container ID, pod/task ID và host identity.

### 17.3. Parent-child relationship

Process có thể tạo child process để chạy helper, worker hoặc command. Khi parent kết thúc, hành vi của child phụ thuộc hệ điều hành và supervisor; child có thể tiếp tục, bị kết thúc hoặc được nhận nuôi.

### 17.4. Zombie process

Trên Unix-like systems, zombie là process đã kết thúc nhưng entry trạng thái còn được giữ để parent thu thập exit status. Zombie không còn thực thi như process đang chạy, nhưng vẫn chiếm một entry trong process table.

### 17.5. Orphan process

Orphan là process còn chạy sau khi parent kết thúc. Hệ điều hành hoặc service manager có thể gán parent mới. Orphan không tự động có nghĩa process bị lỗi, nhưng có thể cho thấy lifecycle của child chưa được quản lý như mong muốn.

## 18. Thread stack và call stack khi chẩn đoán

Stack trace cho biết thread đang ở đâu trong đường thực thi tại thời điểm lấy mẫu.

### 18.1. Running thread

Stack của thread đang chạy có thể cho thấy hàm đang tiêu tốn CPU. Nhiều snapshot liên tiếp giúp xác định thread có đang tiến triển qua các vị trí khác nhau hay mắc ở một vòng lặp.

### 18.2. Waiting thread

Stack có thể chỉ ra thread đang chờ lock, socket, file, condition hoặc future. Cần ghép với wait duration và owner/dependency.

### 18.3. Stack trace là snapshot, không phải lịch sử

Một stack trace đơn lẻ chỉ cho biết vị trí tại thời điểm lấy. Nhiều thread có cùng stack không nhất thiết bị deadlock; chúng có thể đang chờ cùng một event bình thường.

### 18.4. Sampling và overhead

Lấy stack quá thường xuyên có thể tạo overhead và dữ liệu lớn. Chọn sampling interval phù hợp và dùng profiler/tracing có kiểm soát.

### 18.5. Stack của user-level task

Runtime có thể cần lưu logical stack riêng cho coroutine/fiber. Kernel stack của worker thread có thể chỉ hiển thị scheduler hoặc event loop, không hiển thị toàn bộ call chain của task.

## 19. State transition và timestamp

Để hiểu một công việc hoặc thread đã chuyển trạng thái như thế nào, cần ghi nhận transition event cùng timestamp.

Ví dụ cho work item:

~~~text
10:00:00.000  CREATED
10:00:00.005  QUEUED
10:00:00.020  DISPATCHED
10:00:00.030  RUNNING
10:00:00.080  WAITING_FOR_STORAGE
10:00:00.140  RUNNING
10:00:00.210  CHECKPOINT_COMMITTED
10:00:00.260  COMPLETED
~~~

### 19.1. Dùng monotonic clock cho duration

Để đo elapsed time, queue age hoặc wait duration trong cùng process/host, ưu tiên monotonic clock. Wall clock có thể được điều chỉnh và nhảy tiến/lùi.

### 19.2. Wall clock cho tương quan log

Timestamp theo wall clock hữu ích để đối chiếu giữa hệ thống, nhưng cần tính đến clock skew và đồng bộ thời gian. Không dùng wall clock chưa đồng bộ để kết luận thứ tự chính xác giữa event ở nhiều host.

### 19.3. Event ordering

Trong một process, sequence number hoặc logical counter có thể giúp xác định thứ tự event. Trong hệ thống phân tán, cần correlation ID và quy tắc causal ordering nếu thứ tự có ý nghĩa.

### 19.4. Timestamp phải gắn với ranh giới rõ

Ghi nhận “started” có thể nghĩa là request được nhận, được enqueue, được dispatch hoặc bắt đầu chạy trên CPU. Cần định nghĩa nhất quán để latency được tính đúng.

## 20. State machine và invariant

Một state machine mô tả những chuyển trạng thái hợp lệ và điều kiện để chuyển.

### 20.1. Transition validation

Ví dụ, một job đã COMPLETED không nên quay lại RUNNING trong cùng attempt. Nếu cần chạy lại, nên tạo attempt hoặc generation mới để phân biệt.

### 20.2. Terminal states

Completed, failed, cancelled và expired thường là terminal state cho một attempt. Tuy nhiên, một workflow tổng thể có thể tạo attempt mới hoặc chuyển sang recovery.

### 20.3. State transition cần atomicity

Nếu hai worker cùng xử lý một message, state update cần bảo đảm chỉ một worker claim hợp lệ hoặc có cơ chế lease/ownership. Nếu không, có thể xảy ra double execution hoặc state bị ghi đè.

### 20.4. Lease và heartbeat

Queue/distributed worker có thể dùng lease có thời hạn. Worker phải renew lease khi còn xử lý; nếu lease hết hạn, hệ thống có thể giao lại công việc. Cần idempotency vì worker cũ có thể vẫn đang chạy khi worker mới bắt đầu.

### 20.5. State không phải source of truth duy nhất

Một cột status có thể lỗi thời nếu worker crash giữa lúc cập nhật và commit dữ liệu. Cần xác định transaction boundary, event log hoặc checkpoint là nguồn dữ liệu đáng tin cậy cho từng loại công việc.

## 21. Tiến độ trong công việc bất đồng bộ và phân tán

Trong hệ thống bất đồng bộ, thread khởi tạo công việc có thể kết thúc trước khi công việc hoàn tất.

### 21.1. Future/promise

Future hoặc promise đại diện cho kết quả sẽ có trong tương lai. Trạng thái pending/fulfilled/rejected mô tả kết quả bất đồng bộ, không phải trạng thái thread.

### 21.2. Event loop

Event loop có thể quản lý nhiều operation đang chờ I/O. Khi một operation hoàn tất, callback hoặc continuation được đưa vào queue. Thread event loop có thể vẫn running trong khi nhiều operation khác pending.

### 21.3. Message queue

Message có thể ở trạng thái available, leased/in-flight, acknowledged hoặc dead-letter. Consumer process còn sống không chứng minh message đang được xử lý; cần theo dõi age, delivery count và acknowledgment.

### 21.4. Distributed workflow

Workflow có thể có state machine bền vững, checkpoint và event history. Một service instance dừng không nhất thiết làm workflow mất; một worker mới có thể tiếp tục từ checkpoint.

### 21.5. Exactly-once không thể suy ra từ trạng thái

Việc message hiển thị completed hoặc acknowledged không tự chứng minh side effect chỉ xảy ra đúng một lần. Cần idempotency, transaction/outbox hoặc protocol phù hợp với hệ thống.

## 22. Liveness, readiness và progress health

Ba câu hỏi vận hành nên được theo dõi riêng:

| Loại kiểm tra | Câu hỏi | Ví dụ tín hiệu |
| --- | --- | --- |
| **Liveness** | Process/runtime còn hoạt động không? | Event loop heartbeat, process health |
| **Readiness** | Instance có thể nhận công việc mới không? | Required dependency, startup complete, not draining |
| **Progress health** | Công việc có tiến triển trong giới hạn cho phép không? | Checkpoint age, completed count, queue age, deadline |

### 22.1. Liveness failure

Nếu process chết hoặc runtime không phản hồi theo tiêu chí liveness, supervisor có thể restart. Ngưỡng cần tránh false positive do pause, overload hoặc GC dài.

### 22.2. Readiness failure

Instance có thể live nhưng không ready vì đang khởi tạo, thiếu dependency bắt buộc hoặc shutdown drain. Load balancer nên ngừng gửi công việc mới tới instance đó.

### 22.3. Progress failure

Một job có thể không có checkpoint mới trong thời gian dài. Hệ thống có thể đánh dấu stale, yêu cầu điều tra hoặc áp dụng recovery policy. Không nhất thiết restart cả process.

### 22.4. Health endpoint cần nhẹ

Health check không nên tạo tải lớn lên dependency hoặc thực hiện thao tác phá hủy. Nếu mỗi probe tạo truy vấn nặng, chính health check có thể góp phần làm hệ thống quá tải.

## 23. Metrics cho process và thread

Một bộ metric hữu ích có thể gồm:

| Metric | Ý nghĩa |
| --- | --- |
| Process uptime | Thời gian process đã tồn tại |
| Process start/exit count | Tần suất khởi động và kết thúc |
| Exit code/reason | Kết quả kết thúc |
| CPU time | Thời gian CPU đã dùng |
| Wall-clock elapsed | Thời gian thực trôi qua |
| Thread count | Số thread hiện có |
| Thread creation/termination rate | Tốc độ tạo và kết thúc thread |
| Runnable count/run queue | Số thread sẵn sàng nhưng chờ CPU |
| Blocked/waiting count | Số thread đang chờ |
| Context switches | Số lần chuyển ngữ cảnh |
| Lock wait/contention | Thời gian và số lần chờ lock |
| Stack samples | Vị trí thực thi được lấy mẫu |
| Handle/fd/socket count | Tài nguyên process đang giữ |

### 23.1. Uptime không phải progress

Process uptime tăng ngay cả khi không xử lý được việc nào. Cần ghép uptime với throughput, checkpoint hoặc completed count.

### 23.2. Thread count không phải capacity

Thread count cao có thể phản ánh workload lớn, pool cấu hình quá mức hoặc thread leak. Cần so với CPU capacity, queue và wait reason.

### 23.3. Waiting count cần phân loại

Nhiều thread waiting trên timer có thể bình thường; nhiều thread blocked trên cùng một lock hoặc connection pool có thể báo hiệu bottleneck.

## 24. Metrics cho tiến độ công việc

Work-level metrics cần gắn với định danh và lifecycle của công việc.

Các metric thường dùng:

- Jobs created/accepted/completed/failed/cancelled.
- Queue depth và oldest queue age.
- Active/in-flight jobs.
- Attempts và retry count.
- Completed items/bytes/checkpoints.
- Time since last progress event.
- Stage duration và total elapsed time.
- Deadline remaining và expired count.
- Lease age/renewal/failure.
- Work result và error category.

### 24.1. Cardinality

Không nên tạo metric time series riêng cho mọi job ID nếu số lượng job lớn. Dùng metric aggregate theo loại công việc/tenant/queue; thông tin từng job để ở log, trace hoặc bảng trạng thái có kiểm soát.

### 24.2. Progress event có thể cần sampling

Ghi event cho từng item có thể tạo lượng telemetry quá lớn. Có thể ghi theo batch, checkpoint hoặc thay đổi stage, tùy yêu cầu audit.

### 24.3. Completed count phải phản ánh commit

Nếu tăng completed counter trước khi dữ liệu được commit, crash có thể khiến metric báo hoàn tất dù side effect chưa bền vững. Cần xác định completion point theo contract.

## 25. Correlation giữa process, thread và work item

Để truy vết một công việc, nên có các định danh và quan hệ:

- Process instance ID, PID và process start time.
- Thread ID hoặc worker ID.
- Task/job/request/message ID.
- Trace ID và span ID.
- Attempt/generation/lease ID.
- Dependency operation ID nếu có.

### 25.1. Thread ID không phải work ID

Một worker thread có thể xử lý nhiều request theo thời gian. Một request có thể đi qua nhiều thread. Dùng thread ID làm định danh request sẽ làm mất liên hệ khi task chuyển worker.

### 25.2. Context propagation

Trace/request context cần được truyền qua queue, callback, future và process boundary. Không nên giả định thread-local context luôn đi theo task khi task đổi thread.

### 25.3. Tránh log nhầm sau PID reuse

Kết hợp PID với process start time hoặc instance ID để tránh gộp log của process cũ và process mới.

### 25.4. Sampling và privacy

Trace và stack có thể chứa path, payload hoặc thông tin nhạy cảm. Cần giới hạn dữ liệu, quyền truy cập và thời gian lưu giữ.

## 26. Shutdown và tiến độ hoàn tất

Shutdown có kiểm soát cần xử lý process, thread và work item theo trình tự.

Một luồng khái niệm:

~~~text
RUNNING
   |
   v
STOP ACCEPTING NEW WORK
   |
   v
MARK NOT READY
   |
   v
DRAIN QUEUES / ACTIVE WORK
   |
   +----> checkpoint or persist unfinished work
   |
   v
STOP WORKERS / CLOSE DEPENDENCIES
   |
   v
EXIT PROCESS
~~~

### 26.1. Stop accepting

Ngừng nhận công việc mới trước khi đóng dependency để tránh request mới bắt đầu trong lúc shutdown.

### 26.2. Drain

Chờ công việc đang chạy hoàn tất trong một khoảng thời gian giới hạn. Công việc không thể hoàn tất có thể cần checkpoint, persist hoặc trả lại queue.

### 26.3. Cancellation

Truyền cancellation tới các công việc còn lại. Không giải phóng buffer hoặc handle khi thao tác con vẫn đang sử dụng.

### 26.4. Shutdown deadline

Process supervisor thường có thời hạn shutdown. Runtime cần dành thời gian cho drain, flush, close và exit; nếu quá hạn, supervisor có thể force terminate.

### 26.5. Work state sau crash

Nếu process chết giữa công việc, trạng thái có thể còn queued, leased hoặc running trong storage. Recovery cần xác định lease hết hạn, checkpoint cuối và khả năng chạy lại an toàn.

## 27. Ví dụ tổng hợp: web service với thread pool

Một web service có một process, một listener thread, một pool worker và nhiều request.

### 27.1. Process state

Process ở trạng thái tồn tại và chưa exit. Nó có uptime, PID, memory và handle.

### 27.2. Thread state

- Listener thread có thể waiting trên socket.
- Một số worker running trên CPU.
- Một số worker waiting trên database connection.
- Một số worker runnable nhưng chờ CPU.
- Một worker có thể blocked trên lock.

### 27.3. Work progress

Mỗi request có lifecycle riêng: accepted, queued, running, waiting for database, response committed hoặc failed. Request có thể được xử lý bởi nhiều worker hoặc continuation.

### 27.4. Chẩn đoán

Nếu process live nhưng request latency tăng:

- Xem readiness và dependency health.
- Xem worker active/idle và queue age.
- Xem runnable count và CPU ready/run queue.
- Xem connection wait time và lock contention.
- Xem completed throughput và request progress.

Chỉ restart process mà không hiểu nút thắt có thể làm mất trạng thái hoặc khiến request retry dồn vào các instance còn lại.

## 28. Ví dụ tổng hợp: job nền xử lý hàng triệu bản ghi

Một job được nhận vào queue, worker xử lý theo batch và lưu checkpoint.

### 28.1. Process và thread

Worker process có thể chạy nhiều giờ. Thread xử lý batch có thể luân phiên running và waiting khi đọc/ghi storage.

### 28.2. Work progress

Job lưu:

- Job ID và attempt.
- Tổng số bản ghi dự kiến.
- Số bản ghi đã commit.
- Checkpoint hiện tại.
- Stage và timestamp progress gần nhất.
- Deadline và trạng thái terminal.

### 28.3. Detect stuck job

Nếu heartbeat còn nhưng checkpoint không đổi lâu, job có thể đang loop, retry hoặc chờ dependency. Nếu cả heartbeat lẫn process metrics đều mất, có thể worker đã chết hoặc bị pause.

### 28.4. Recovery

Khi worker restart, hệ thống đọc checkpoint và tiếp tục từ vị trí an toàn. Cần idempotency hoặc transaction để tránh xử lý trùng ở đoạn đã commit nhưng chưa cập nhật checkpoint.

## 29. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Process running nghĩa là CPU đang chạy chương trình.”**  
Process có thể tồn tại trong khi mọi thread đều chờ hoặc bị suspend.

**Nhầm lẫn 2 — “Thread waiting là thread lỗi.”**  
Waiting trên I/O, timer hoặc event thường là trạng thái bình thường.

**Nhầm lẫn 3 — “Task pending nghĩa là thread đang chờ.”**  
Task có thể được runtime lưu lại trong khi worker thread đã chạy việc khác.

**Nhầm lẫn 4 — “Một process tương ứng một thread.”**  
Process có thể có nhiều kernel thread, user-level thread, fiber hoặc task.

**Nhầm lẫn 5 — “Một thread chỉ xử lý một request.”**  
Worker có thể xử lý nhiều request theo thời gian; task bất đồng bộ có thể chuyển worker.

**Nhầm lẫn 6 — “Process uptime là progress.”**  
Uptime chỉ cho biết process tồn tại bao lâu, không cho biết công việc hoàn tất.

**Nhầm lẫn 7 — “Heartbeat đều nghĩa là job khỏe.”**  
Worker có thể heartbeat nhưng không tạo progress; cần checkpoint/counter và deadline.

**Nhầm lẫn 8 — “Không có heartbeat nghĩa là process chết.”**  
Host pause, network partition hoặc scheduler delay có thể làm heartbeat trễ.

**Nhầm lẫn 9 — “CPU time cao nghĩa là tiến độ tốt.”**  
CPU có thể bị tiêu tốn bởi retry, spin hoặc vòng lặp không hữu ích; cần so với completed work.

**Nhầm lẫn 10 — “Một stack trace chứng minh deadlock.”**  
Stack trace là snapshot; cần lock ownership, nhiều snapshot và wait graph để kết luận.

**Nhầm lẫn 11 — “PID xác định duy nhất một process mãi mãi.”**  
PID có thể được tái sử dụng; nên ghép với start time hoặc instance ID.

**Nhầm lẫn 12 — “Process chết thì job chắc chắn thất bại.”**  
Job có thể được lưu bền vững và tiếp tục ở worker/process khác từ checkpoint.

## 30. Tự kiểm tra kiến thức

### Tình huống A: process live, request không trả lời

Process còn tồn tại nhưng tất cả worker đang chờ database connection. Liveness có thể vẫn đạt không? Readiness nên phản ánh điều gì?

**Gợi ý:** liveness có thể vẫn đạt nếu runtime còn hoạt động; readiness cần phản ánh khả năng nhận request theo dependency và capacity policy.

### Tình huống B: task chờ, thread chạy việc khác

Một task chờ network response trong event loop. Kernel thread tiếp tục xử lý callback khác. Trạng thái task và thread có giống nhau không?

**Gợi ý:** không. Task pending/waiting trong runtime; thread có thể running hoặc waiting trên event queue tùy thời điểm.

### Tình huống C: runnable nhưng không chạy

Nhiều thread runnable, CPU run queue dài và latency tăng. Nên điều tra gì?

**Gợi ý:** CPU contention, quota/throttling, affinity, priority và số worker; đây là scheduler wait chứ không nhất thiết là I/O wait.

### Tình huống D: heartbeat còn nhưng progress đứng yên

Một job heartbeat đều nhưng completed count và checkpoint không đổi trong thời gian dài. Có thể kết luận job tiến triển không?

**Gợi ý:** chưa. Heartbeat chỉ chứng minh tín hiệu hoạt động; cần điều tra wait reason, retry, loop và dependency.

### Tình huống E: PID xuất hiện lại

Một log cũ và log mới có cùng PID nhưng process start time khác nhau. Có phải cùng process không?

**Gợi ý:** không nhất thiết; PID có thể được tái sử dụng. Dùng process instance identity.

### Tình huống F: job nền sau crash

Worker process chết nhưng checkpoint bền vững còn. Job có nhất thiết mất không?

**Gợi ý:** không. Worker mới có thể khôi phục từ checkpoint nếu dữ liệu commit và idempotency được thiết kế đúng.

### Tình huống G: nhiều thread waiting

Một server có hàng trăm thread waiting trên socket. Có nhất thiết là sự cố?

**Gợi ý:** không. Đây có thể là mô hình bình thường của I/O. Cần xem wait duration, queue, throughput và deadline.

### Tình huống H: shutdown

Process được yêu cầu dừng nhưng vẫn còn job đang ghi dữ liệu. Nên đóng file handle ngay không?

**Gợi ý:** không. Cần drain/cancel theo contract, chờ hoặc persist công việc, rồi mới giải phóng tài nguyên.

## 31. Ghi nhớ cốt lõi

**Process state, thread state và work progress là ba lớp trạng thái khác nhau.** Muốn biết một runtime có khỏe và công việc có tiến triển hay không, cần quan sát cả ba.

- Process state mô tả vòng đời của process; process còn tồn tại không chứng minh nó đang xử lý hữu ích.
- Thread state mô tả lập lịch: ready/runnable, running, waiting/blocked, suspended hoặc terminated; tên cụ thể phụ thuộc nền tảng.
- Kernel thread, user-level thread, fiber, coroutine và task có quan hệ khác nhau; task chờ không nhất thiết giữ một thread.
- Work item có lifecycle riêng như queued, running, waiting, retrying, completed, failed, cancelled hoặc expired.
- Waiting có thể bình thường; starvation, deadlock, livelock và stuck work cần được phân biệt bằng wait reason và progress history.
- State snapshot cho biết tình trạng tại một thời điểm; counter, checkpoint và progress event cho biết sự thay đổi theo thời gian.
- Heartbeat cần kết hợp checkpoint, throughput và deadline; heartbeat đều không tự chứng minh công việc tiến triển.
- CPU time, wall time, queue age, wait duration, stack sample và completed throughput giúp xác định nơi thời gian bị tiêu tốn.
- Liveness, readiness và progress health trả lời các câu hỏi vận hành khác nhau.
- PID có thể được tái sử dụng; cần process start time hoặc instance ID để tương quan dữ liệu.
- Shutdown cần ngừng nhận việc, drain/cancel, checkpoint hoặc persist công việc rồi mới giải phóng tài nguyên.
- Trong hệ thống bất đồng bộ và phân tán, work item có thể sống lâu hơn thread hoặc process đã nhận nó.

Quan sát runtime có ý nghĩa khi phân biệt được **ai đang tồn tại, ai đang được lập lịch, ai đang chờ và công việc thực sự đã tiến triển tới đâu**. Đây là nguyên tắc chung của runtime chương trình và phần mềm, độc lập với ngôn ngữ lập trình.
