# Nhận diện cạn thread pool, deadlock và tác vụ bị treo

Một API có thể vẫn chạy, không báo crash, không bị OOM và còn đủ CPU, nhưng người dùng bắt đầu gặp timeout hàng loạt. Dashboard cho thấy **thread pool đã dùng hết worker**, hàng đợi tăng nhanh, một số request giữ kết nối suốt hàng chục giây. Trong một sự cố khác, chỉ hai thread nắm giữ những khóa mà nhau cần, gây **deadlock**. Ở tình huống thứ ba, worker đang chờ lời gọi tới cơ sở dữ liệu hoặc dịch vụ ngoài mà không có deadline, nên trông giống “treo” dù không hề có chu trình khóa.

Ba tình huống đều gây giảm throughput và độ trễ cao, nhưng **không có cùng cơ chế và không thể dùng chung một biện pháp chữa**. Tăng số thread có thể tạm làm giảm queue khi thiếu năng lực thực sự, nhưng không giải quyết deadlock, thậm chí có thể dồn thêm tải lên database đang nghẽn. Restart một worker có thể giải phóng tài nguyên, nhưng cũng có nguy cơ thực thi lại công việc có tác dụng phụ hoặc làm mất dấu vết chẩn đoán.

Bài học thuộc chương **Sự cố ứng dụng** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời học truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung này tập trung vào **nhận diện cạn thread pool, deadlock và tác vụ bị treo**, sử dụng ví dụ JVM, .NET, Go, Python, Node.js và môi trường container. Những lệnh, giới hạn và thời gian chỉ là ví dụ giáo dục; thực thi production phải tuân thủ quyền truy cập, chính sách change, bảo vệ dữ liệu và runbook thực tế.

> **Nguyên tắc ứng cứu:** Trước khi tăng worker hoặc restart, xác định **worker đang làm gì, vì sao không tiến lên, hàng đợi có tiếp tục lớn, ai đang giữ tài nguyên và tác động người dùng là gì**. Một thread ở trạng thái WAITING không tự chứng minh deadlock; CPU thấp không tự chứng minh dịch vụ khỏe.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **pool saturation**, **thread starvation**, **lock contention**, **deadlock**, **livelock**, **hung/stuck tasks** và hàng đợi tích tụ do upstream/downstream.
2. Giải thích quan hệ giữa **số worker, active threads, queue depth, queue wait, task duration, throughput, arrival rate và rejection**.
3. Nhận diện tác vụ chờ khóa, I/O, connection pool, external API, future, condition variable hoặc event loop; tránh kết luận chỉ từ một trạng thái thread.
4. Thu thập metric, stack/thread dump, tracing, log và dependency telemetry theo hướng ít xâm lấn; so sánh nhiều snapshot để xác định có tiến triển hay không.
5. Sử dụng các nguồn chẩn đoán phù hợp với JVM, .NET, Go, Python và Node.js, hiểu giới hạn và rủi ro của từng công cụ.
6. Lựa chọn mitigation có **phạm vi, approver, Operator, guardrail, tính đúng đắn dữ liệu và điểm dừng**, đồng thời kiểm chứng cả recovery kỹ thuật lẫn nghiệp vụ.
7. Thiết kế phòng ngừa bằng bounded queue, timeout/deadline, cancellation, bulkhead, backpressure, lock ordering, metrics và game day.
8. Viết timeline, decision log và postmortem không đổ lỗi cho một incident ứng dụng không crash nhưng không phục vụ được.

## 1. Bốn bức tranh khác nhau đằng sau chữ “treo”

| Hiện tượng | Cơ chế chính | Dấu hiệu gợi ý | Điều không thể suy ngay |
| --- | --- | --- | --- |
| **Thread pool saturation** | Toàn bộ worker bận; tác vụ mới chờ trong queue hoặc bị từ chối. | Active workers gần maximum, queue wait/depth và rejection tăng. | Không biết worker bận làm CPU, I/O, lock hay GC. |
| **Thread starvation** | Tác vụ cần worker nhưng không được lập lịch/nhận worker kịp thời, có thể do chính các worker đang chờ tác vụ trong cùng pool. | Queue không tiến, worker chờ Future/result; request timeout dù CPU thấp. | Không nhất thiết là deadlock trên mutex. |
| **Lock contention** | Nhiều thread tranh cùng lock hoặc tài nguyên đồng bộ hóa; có thể vẫn lần lượt tiến. | Lock wait tăng, throughput giảm, một thread giữ lock lâu. | Contention không tự là deadlock. |
| **Deadlock** | Có vòng phụ thuộc khiến các tác vụ không thể tự tiến theo cơ chế hiện tại. | Hai hay nhiều thread chờ khóa/tài nguyên do nhau giữ; state lặp qua nhiều snapshot. | Không phải mọi WAITING đều là deadlock. |
| **Livelock** | Các tác vụ vẫn chạy/thay đổi trạng thái nhưng không hoàn thành công việc hữu ích. | Retry/spin hoặc nhường nhau liên tục; CPU/attempt tăng, completions không tăng. | CPU cao chưa chắc là livelock. |
| **Hung/stuck task** | Một tác vụ không hoàn tất trong thời gian kỳ vọng, có thể vì I/O không timeout, external dependency, lock hay bug. | In-flight duration dài, trace dừng ở một span, không có completion. | Có thể là xử lý lâu hợp lệ nếu không có SLO/deadline. |
| **Downstream bottleneck** | DB/API/queue bị chậm hoặc hết connection; ứng dụng giữ worker chờ. | Worker stacks ở client library, connection-pool wait, downstream latency tăng. | Tăng thread chưa chắc tăng throughput. |
| **Event-loop blockage** | Một event loop bị chiếm bởi việc đồng bộ nặng hoặc callback kéo dài. | Event-loop delay tăng; nhiều request cùng chậm dù không có nhiều OS threads. | Không phải pool starvation theo nghĩa truyền thống. |

**Tên gọi phải theo nguyên nhân và cơ chế, không theo biểu hiện cuối.** Một deadlock có thể làm đầy pool. Một external API treo có thể làm cạn pool. Một pool bị quá tải có thể làm timeout hàng loạt mà không có deadlock nào.

### Những trạng thái thường bị diễn giải sai

- **RUNNABLE** trên JVM không nhất thiết đang sử dụng CPU; có thể liên quan native I/O hoặc runnable nhưng chưa được CPU chạy.
- **WAITING** thường là trạng thái bình thường của các worker đang rảnh, thread chờ condition hoặc timer nội bộ.
- **TIMED_WAITING** có thể là sleep/backoff hợp lệ hoặc chờ có timeout.
- **BLOCKED** trên Java thường gắn với chờ monitor; deadlock cần xác định **chu trình sở hữu–chờ**, không chỉ số lượng thread BLOCKED.
- Thread count cao không đồng nghĩa thread pool “thiếu thread”; có thể pool đã mở quá nhiều thread và làm tăng context switching.
- CPU thấp có thể vì toàn bộ worker đang chờ I/O hoặc lock; CPU cao có thể vì spin, busy retry, GC, mã nghiệp vụ hoặc scheduling overhead.

## 2. Thread pool hoạt động như thế nào?

Một **thread pool/executor** quản lý tập worker nhận tác vụ từ nguồn việc hoặc hàng đợi. Tùy runtime, có pool cố định, pool tăng theo nhu cầu, work-stealing, event loop hoặc scheduler cho tác vụ async. Mô hình cụ thể khác nhau, nhưng có thể suy luận từ bốn giai đoạn:

1. **Tiếp nhận:** request/task/job được gửi vào executor.
2. **Chờ được phục vụ:** nếu chưa có worker, tác vụ xếp hàng hoặc bị từ chối theo policy.
3. **Thực thi:** worker chạy CPU, gọi I/O, chờ future/lock hoặc thao tác với dependency.
4. **Hoàn tất/timeout/cancel:** tài nguyên được giải phóng; kết quả/exception phải được ghi đúng.

### Tín hiệu tối thiểu nên đo

| Metric | Câu hỏi trả lời |
| --- | --- |
| **Pool size/current workers** | Có bao nhiêu worker tồn tại ở thời điểm đo? |
| **Active/busy workers** | Bao nhiêu worker đang nhận task? |
| **Configured max/core workers** | Pool có thể tăng tới đâu theo policy? |
| **Queue depth/capacity** | Bao nhiêu task đang chờ và có giới hạn không? |
| **Queue wait p50/p95/p99** | Tác vụ chờ bao lâu trước khi được worker nhận? |
| **Execution duration p95/p99/max** | Sau khi nhận, task chạy hoặc chờ I/O/lock bao lâu? |
| **Submitted/completed/rejected rates** | Việc đến, việc xong và việc từ chối có cân bằng không? |
| **In-flight requests/jobs** | Tổng việc chưa hoàn tất, kể cả đã timeout phía client? |
| **Cancellation/timeout rates** | Có tác vụ bị hủy và thực sự dừng chưa? |
| **Lock wait/connection-pool wait** | Worker đang chờ tài nguyên nào? |

### Mối quan hệ giữa tốc độ đến và tốc độ xử lý

Với hệ thống ổn định dài hạn, nếu **tốc độ tác vụ đến** lớn hơn **tốc độ hoàn tất**, hàng đợi có xu hướng tăng. Khi thời gian mỗi tác vụ tăng vì DB chậm, năng lực phục vụ hiệu dụng giảm dù số worker không đổi.

Không áp dụng một công thức năng lực cứng cho mọi hệ thống: thực tế còn phụ thuộc phân phối duration, concurrency limits, CPU quota, backpressure và retry. Một hàng đợi tăng ngắn hạn trong đợt burst có thể bình thường, nhưng **queue wait và age của oldest task liên tục tăng** là tín hiệu điều tra quan trọng.

### Ví dụ nhận diện bão hòa

Giả sử executor có 32 worker, queue tối đa 200. Bình thường task mất 80 ms; sau sự cố dependency, task giữ worker khoảng 8 giây. Nếu request tiếp tục đến với tốc độ cũ, active workers lên 32/32, queue tăng và bắt đầu rejection. **Thêm worker** có thể chỉ làm nhiều lời gọi đổ vào dependency hơn. Cần đo downstream latency, connection limit và nguyên nhân giữ worker trước khi mở rộng pool.

## 3. Deadlock, lock contention và starvation: ví dụ phân biệt

### 3.1. Lock contention: chờ nhưng vẫn có tiến triển

Hai task cần ghi một shared map. Task A giữ lock khoảng 50 ms, task B chờ rồi nhận lock khi A nhả. Nếu nhiều task, thời gian chờ có thể tăng lớn nhưng **completions vẫn có**, không phải deadlock. Giải pháp dài hạn có thể là giảm vùng critical section, sharding tài nguyên hoặc cấu trúc dữ liệu phù hợp.

### 3.2. Deadlock: vòng phụ thuộc không thể tự tháo

Task A giữ khóa X rồi chờ khóa Y; task B giữ Y rồi chờ X. Cả hai không thể hoàn thành để nhả khóa.

~~~mermaid
flowchart LR
    A["Thread A giữ lock X"] -->|"Đợi lock Y"| B["Lock Y do B giữ"]
    B -->|"B không nhả vì chờ X"| C["Thread B giữ lock Y"]
    C -->|"Đợi lock X"| D["Lock X do A giữ"]
    D -->|"A không nhả vì chờ Y"| A
~~~

Đây là deadlock điển hình theo monitor/mutex. Thực tế còn có chu trình trên semaphores, futures, message acknowledgement hoặc resource ordering.

### 3.3. Starvation do tác vụ chờ chính pool của mình

Executor chỉ có **một worker**. Task A được worker nhận, sau đó gửi Task B vào **cùng executor** rồi gọi wait-for-result một cách blocking. Task B đang xếp hàng, nhưng không có worker rảnh để chạy, vì A chỉ nhả worker khi B xong.

~~~text
Executor capacity = 1 worker, queue có thể nhận thêm task
Worker-1 chạy Task A
Task A -> submit Task B vào cùng executor
Task B -> queued, chưa chạy
Task A -> blocking wait kết quả Task B
Worker-1 vẫn bị giữ bởi A
=> Task B không có worker; A không thể hoàn tất
~~~

Đây là **phụ thuộc vòng trong lịch thực thi**; có thể gọi thread-starvation deadlock, khác với deadlock chờ hai mutex. Tăng pool không nên là giải pháp mặc định: cần sửa cấu trúc phụ thuộc, tránh blocking join trên executor bị giới hạn hoặc dùng cơ chế async đúng.

### 3.4. Hung I/O: chờ một bên không trả lời

Worker gọi dịch vụ thanh toán không có read timeout; kết nối TCP còn mở nhưng endpoint không trả kết quả. Worker giữ task rất lâu, pool dần cạn. **Không thấy chu trình khóa**; phải xem network/dependency telemetry, timeout, deadline và cancellation. Nếu gọi API có tác dụng phụ, retry sau timeout cần idempotency.

### 3.5. Livelock: “bận nhưng không có tiến triển”

Hai worker liên tục retry khi thấy lock không có sẵn và đồng thời nhường nhau, hoặc hệ thống không ngừng nhận/requeue cùng task lỗi. CPU/attempt tăng nhưng kết quả nghiệp vụ không tăng. Khác với deadlock “đứng yên”, livelock có hoạt động mà không hoàn thành nhiệm vụ. Cần xem **useful completions** thay vì chỉ CPU.

## 4. Cây triệu chứng: ứng dụng còn sống nhưng không phục vụ được

~~~mermaid
flowchart TD
    A["API timeout, queue lag, p99 tăng; process vẫn Running"] --> B["Đánh giá user impact, SEV, Ready capacity"]
    B --> C{"Pool nào đang ở giới hạn?"}
    C -- "Có" --> D["Active/max, queue wait, rejections, task age"]
    C -- "Chưa rõ" --> E["Trace, event loop, request duration, dependency metrics"]
    D --> F{"Worker đang làm gì?"}
    F -- "Chờ lock/future" --> G["Thread/goroutine/task stacks và wait-for graph"]
    F -- "Chờ I/O" --> H["DB, HTTP, connection pool, timeout/deadline"]
    F -- "CPU/busy retry" --> I["Hot stacks, GC, spin/livelock, throttling"]
    G --> J{"Có vòng phụ thuộc không?"}
    J -- "Có" --> K["Deadlock hoặc dependency cycle: kiểm chứng"]
    J -- "Không" --> L["Contention/starvation/long wait: điều tra"]
    E --> L
    H --> L
    I --> L
    K --> M["TL đưa phương án, rủi ro, approval"]
    L --> M
    M --> N["Operator thực thi có guardrail"]
    N --> O["Đo queue drain, throughput, tail latency, business correctness"]
~~~

**Đừng chỉ xem JVM thread count hoặc CPU.** Cần biết pool cụ thể phục vụ API, worker background, async callback, scheduler hay connection acquisition. Hàng đợi của pool A có thể bị tắc bởi pool B hoặc một dependency bên ngoài.

## 5. Đánh giá tác động và mở incident theo mục tiêu người dùng

Thread pool chạm giới hạn không tự xác định SEV. IC phải đối chiếu **sự cố có ảnh hưởng luồng dịch vụ nào**, số người dùng bị ảnh hưởng, phạm vi vùng/phiên bản, backlog và nguy cơ dữ liệu.

### Câu hỏi ở checkpoint đầu

- Request bị timeout, bị từ chối hay vẫn trả kết quả nhưng rất chậm?
- Tỷ lệ thành công, p95/p99, RPS và số active connections thay đổi ra sao?
- Pool nào cạn: HTTP request executor, scheduler, database connection pool, worker queue, async runtime hay pool nội bộ thư viện?
- Hàng đợi tăng chỉ tại một pod, một version, một node hay toàn fleet?
- Có request/job cũ vẫn chạy **sau khi client đã timeout** không?
- Có queue message được nhận nhưng chưa ack, giao dịch đang viết, tác vụ không idempotent hoặc lock giữ lâu không?
- Dependency như DB, cache, identity provider có cùng thời điểm tăng latency/connection wait không?
- Có release, config, limit, timeout, traffic spike, retry policy, pool-size change hoặc GC/resource pressure gần thời điểm lỗi không?

### Ma trận tác động minh họa

| Quan sát | Hệ quả khả dĩ | Phản ứng ban đầu |
| --- | --- | --- |
| Pool đạt max trong vài giây nhưng queue nhanh về 0, SLO ổn. | Burst hợp lệ; chưa chắc có incident. | Kiểm tra headroom và cảnh báo sớm. |
| Pool 100% active, queue wait tăng, p99 xấu, completions giảm. | Starvation/saturation hoặc downstream chậm. | Phân nhánh stack/trace/dependency; đánh giá tác động. |
| CPU thấp, hầu hết worker chờ cùng HTTP client không timeout. | Hung I/O làm cạn worker. | Xác minh dependency và deadline, giảm blast radius. |
| Hai thread giữ khóa theo vòng, phần quan trọng không có completions. | Deadlock có thể đóng băng luồng trọng yếu. | Thu stack/wait-for graph, bảo vệ dữ liệu, phương án recovery có quyền. |
| Worker queue backlog tăng, job timeout/retry. | Có thể gây lặp xử lý, trễ cam kết nghiệp vụ. | Mời Data/Business Owner và đánh giá idempotency. |
| Nhiều services cùng chậm, CPU throttling tăng. | Áp lực hạ tầng gây queueing diện rộng. | Platform kiểm tra node/cgroup/CPU và dependency. |

**Định cấp SEV theo policy**, không theo tỷ lệ worker active một cách máy móc.

## 6. Tổ chức Incident Command khi ứng dụng không crash

Một ứng dụng đang Running/Ready dễ tạo cảm giác “không có outage”. IC cần giữ mục tiêu là **khả năng hoàn thành request/giao dịch**, thay vì chỉ trạng thái process.

| Vai | Trách nhiệm chính |
| --- | --- |
| **Incident Commander (IC)** | Xác nhận SEV, tác động người dùng, mục tiêu, phân vai, checkpoint, escalations và nhịp Comms. |
| **Technical Lead (TL)** | Tổng hợp bằng chứng từ thread stacks, traces, executor/dependency metrics; so sánh phương án, rủi ro và guardrails. |
| **Application/Runtime Lead** | Pool metrics, thread dumps, khóa, futures, scheduler, release diff, cancellation semantics. |
| **Platform/SRE Lead** | CPU throttle, pod/node health, cgroup, resource limits, autoscaler, readiness và traffic distribution. |
| **DB/Dependency Lead** | Query/connection latency, pool wait, locks ở DB, HTTP client/downstream, timeout/retry. |
| **Operator** | Preflight target, approval và thực thi change, lưu audit và trạng thái thay đổi. |
| **Data/Business Owner** | Kiểm tra tác vụ có tác dụng phụ, idempotency, backlog, transaction state và recovery nghiệp vụ. |
| **Communications Lead** | Truyền thông tác động đã xác minh, trạng thái và lịch cập nhật đúng quyền. |
| **Scribe/Timekeeper** | Timeline, evidence, decision log, owner, blocker, trạng thái change và checkpoint. |

Nếu thiếu chuyên gia runtime, gọi người dự phòng theo roster; không để IC tự quyết định deadlock từ một dòng log. Phân quyền **điều phối, chuyên môn, phê duyệt, thực thi, chấp nhận rủi ro dữ liệu và công bố** phải tách theo chính sách thực tế.

### Mục tiêu điều phối mẫu

> “Checkout timeout tăng ở vùng A. Ưu tiên giảm thời gian chờ của người dùng và bảo vệ giao dịch không bị xử lý trùng. App Lead xác định pool/stack; Platform so CPU; Payments kiểm tra message state; checkpoint kỹ thuật 14:20 ICT. Chưa có change production được phê duyệt.”

## 7. Thu thập chứng cứ có thứ tự

**Thread dump là một snapshot**, không phải kết luận nguyên nhân. Một snapshot có thể bắt đúng khoảnh khắc worker đang đợi bình thường. Nên kết hợp **nhiều thời điểm**, telemetry theo thời gian và context của các request.

### Trình tự gợi ý

1. **Tác động:** error/timeout, p99, RPS, accepted/rejected, queue lag và người dùng.
2. **Pool snapshot:** active/max, queue length/capacity, queue wait, oldest task age, completed/rejected rates.
3. **Runtime/thread snapshots:** số worker, trạng thái, stack, lock held/waiting, thread ID/task correlation nếu có.
4. **Tracing và logs:** span nào kéo dài? Đang chờ DB, HTTP, mutex, future hay scheduler?
5. **Dependency:** DB lock/wait, connection-pool checkout, HTTP client latency, DNS/TLS, queue/ack.
6. **Hạ tầng:** CPU utilization/throttling, GC pause, memory pressure, node/zone và network.
7. **Changes:** release, flags, pool settings, timeout/retry, task queue, traffic pattern và migration.
8. **Hypothesis + counter-evidence:** mỗi giả thuyết có nguồn, owner, phép kiểm tra và checkpoint.

### Những dữ liệu dễ biến mất

- Stack của worker đang kẹt có thể biến mất sau restart.
- Queued task age và in-flight metadata có thể không còn nếu queue bị thay.
- Logs/traces có thể bị sampling/retention, nhất là khi lỗi gây bùng nổ số request.
- Locks/threads có thể đổi nhanh; snapshot trễ sẽ phản ánh triệu chứng mới thay vì tác nhân ban đầu.
- Thread/core dumps có thể chứa credentials, payload, SQL, thông tin khách hàng, trạng thái thanh toán; chỉ lưu trong hệ thống được phân quyền.

**Không spam dump liên tục** trên process đang quá tải. Xác định mục tiêu, overhead, người chịu trách nhiệm và khoảng lấy mẫu hợp lý.

## 8. Cách đọc thread dump và wait-for graph

Một thread dump thường cho thấy **tên thread, state, stack frames, locks/monitors đang nắm và đối tượng đang chờ** (tùy công cụ và runtime). Nội dung phải gắn với pool, request và mốc thời gian.

### Quy trình đọc

1. Tìm thread tương ứng **pool đang cạn**, không đếm toàn bộ thread hệ thống.
2. Nhóm stack giống nhau: HTTP client read, DB connection acquisition, lock monitor, Future.get/join, queue.take, GC/safepoint, app CPU function.
3. Tìm **owner của lock** mà nhiều thread đang chờ; thread giữ lock đang làm gì?
4. Nếu nghi deadlock, vẽ **wait-for graph**: A chờ tài nguyên do B giữ, B chờ tài nguyên do C giữ, cuối cùng có quay về A?
5. Chụp thêm snapshot tại mốc sau, so stack/tác vụ và completions để biết có tiến triển không.
6. Đối chiếu với trace, logs và dependency metrics; một stack ở socket read không tự nghĩa network bị lỗi.
7. Ghi giả thuyết **có chứng cứ** và điều cần kiểm tra tiếp, không kết luận chỉ từ một dòng WAITING.

### Ví dụ mô phỏng hai thread kẹt khóa

~~~text
Thread "order-worker-7" state=BLOCKED:
  waiting to lock: monitor L-Inventory  (owned by payment-worker-3)
  currently holding: monitor L-Order

Thread "payment-worker-3" state=BLOCKED:
  waiting to lock: monitor L-Order      (owned by order-worker-7)
  currently holding: monitor L-Inventory

Wait-for:
  order-worker-7 -> L-Inventory -> payment-worker-3
  payment-worker-3 -> L-Order -> order-worker-7

Diễn giải: có chu trình chờ lock; cần đối chiếu dump/thời điểm,
          nguồn code và cơ chế quản lý lock trước khi hành động.
~~~

### Ví dụ KHÔNG đủ chứng minh deadlock

~~~text
32 worker đều chờ HTTP read từ gateway.payment.example
active workers=32/32, queue wait p99=18s
HTTP client read timeout: chưa cấu hình rõ
gateway latency p99=30s

Nhận định ban đầu: pool bị giữ bởi downstream I/O lâu.
Chưa có wait-for cycle trên lock; cần trace, network và dependency owner.
~~~

Trong ví dụ thứ hai, gọi là “deadlock” có thể khiến đội sửa khóa của ứng dụng trong khi nguyên nhân thực là **external call không có deadline**.

## 9. JVM: jcmd, jstack và executor metrics

Với JVM, thread dump và executor instrumentation thường có ích. Nhưng công cụ JVM attach, signal hoặc heap dump có thể tạo overhead và rủi ro thông tin; không chạy ngoài quyền.

### Các lệnh quan sát mẫu theo quyền

~~~bash
# Mẫu cho JDK hỗ trợ, đúng PID và đúng host/container.
jcmd <pid> VM.version
jcmd <pid> Thread.print -l
# Tùy JDK và môi trường, có thể sử dụng:
jstack -l <pid>
~~~

Không phải image tối giản nào cũng có JDK tools; phiên bản JVM và quyền attach có thể khác. **Thread.print -l** cung cấp thêm thông tin khóa trong những môi trường hỗ trợ, nhưng deadlock detection không phải lúc nào cũng phát hiện tất cả trường hợp (futures, database locks, custom synchronizers).

### Thu dump trong container

Có thể cần cơ chế debug đã được tổ chức chuẩn hóa. Lệnh **kubectl exec** để chạy công cụ trong pod không giống một API read-only thuần túy; nó mở phiên thực thi, có thể tác động process và quyền. Chỉ thực hiện khi có quyền, đã xác minh cluster/namespace/pod và kiểm tra overhead. Không gửi thread dump chứa request data vào kênh công khai.

### ExecutorMetrics quan trọng

- Với Java ThreadPoolExecutor, theo dõi **activeCount**, **poolSize**, **maximumPoolSize**, **queue.size**, **completedTaskCount**, **taskCount** và số rejected tasks qua instrumentation.
- Chỉ số method có thể là snapshot xấp xỉ, không phải luôn nhất quán tuyệt đối trong concurrent execution.
- Các thread pools ở server, HTTP client, async executor, scheduler hoặc ForkJoinPool **khác nhau**; phải chọn đúng pool đang giữ tác vụ.
- Virtual threads có đặc tính khác platform threads; **số virtual threads nhiều không đồng nghĩa OS threads có thể phục vụ vô hạn**, và việc chặn/pinning phụ thuộc JDK, loại operation và phiên bản. Cần telemetry theo runtime thực.
- Thread states WAITING/TIMED_WAITING phải được đọc cùng stack và nguồn điều phối, không coi tất cả là task “kẹt”.

### Một pattern nghi starvation trong JVM

~~~text
HTTP request worker -> submit async work vào executor X
HTTP request worker -> block Future.get() đợi kết quả
Executor X đã bị chiếm bởi các task cũng chờ kết quả trong X
Queue X tăng; completions gần bằng 0
CPU thấp, thread count ổn, không có OOM
~~~

Giải pháp cấu trúc là tránh blocking join vào executor không đủ năng lực hoặc thiết kế async/task dependency an toàn. **Chỉ tăng maximumPoolSize** có thể che lỗi khi tải thấp nhưng bế tắc vẫn quay lại dưới tải cao.

## 10. Go: goroutines, channel, mutex và scheduler

Go thường dùng **goroutines**, không có quan hệ 1:1 bắt buộc với OS threads. Một goroutine blocked chưa tự nghĩa thread pool cạn; scheduler có thể chạy nhiều goroutines khác, trừ khi có điểm nghẽn tài nguyên hoặc logic.

### Nguồn telemetry hữu ích

- Goroutine count theo thời gian, số runnable/blocked nếu có instrumentation.
- Goroutine stack/profile từ công cụ profiling đã bảo vệ; **mutex** và **block profiles** khi được bật đúng cách.
- Scheduler/CPU, GOMAXPROCS, cgroup CPU throttling và GC pause.
- In-flight jobs, queue depths, channel send/receive waits, context cancellations.
- Downstream latency, connection pool và request/worker throughput.

### Các tình huống thường gặp

**Goroutine leak:** mỗi request khởi một goroutine chờ trên channel không còn producer, hoặc không cancel context khi client timeout. Goroutine count và RSS tăng, in-flight task không hoàn tất.

**Mutex/RWMutex contention:** nhiều goroutine chờ cùng khóa, một goroutine giữ lâu; chưa chắc có deadlock nếu tiến triển vẫn xảy ra.

**Channel deadlock:** goroutine A chờ nhận dữ liệu mà chỉ B có thể gửi, nhưng B cũng chờ A; hoặc producer/consumer không còn đúng lifecycle.

**Dependency wait:** goroutines chờ network có deadline quá dài; tăng số goroutine chỉ làm queue/backlog tăng.

### Lưu ý profiling

Endpoints như pprof có thể tiết lộ stack, URL, thông tin nội bộ và chịu tải khi thu profile. Chúng phải ở kênh **không công khai, có phân quyền**, dùng thời lượng lấy mẫu và headroom phù hợp. Block/mutex profiling có chi phí runtime khi bật; không tự cấu hình trong sự cố nếu chưa được phép.

## 11. .NET: ThreadPool starvation và async blocking

.NET có ThreadPool xử lý work items và các cơ chế async/await. Một sự cố phổ biến là **sync-over-async**: tác vụ gọi API bất đồng bộ nhưng chặn thread qua Result/Wait, giữ nhiều ThreadPool workers; queued work tăng trong khi throughput giảm.

### Tín hiệu đáng quan sát

- ThreadPool worker thread count, completed work items, queue length (tên counter và hỗ trợ tùy runtime/phiên bản).
- Request queueing, task execution duration và rejected/timeouts.
- CPU và GC events để phân biệt runnable load với blocking.
- Stack trace của worker: blocking waits, monitor lock, I/O, semaphore.
- DB/HTTP connection pool waits, retry, cancellation và request deadlines.

### Công cụ, theo phạm vi cho phép

Các tiện ích chẩn đoán như **dotnet-counters**, **dotnet-stack** hoặc **dotnet-dump** có thể khả dụng tùy phiên bản và môi trường. Thu stack/counters có chi phí; thu dump còn rủi ro lớn hơn về pause, disk và dữ liệu nhạy cảm. **Ưu tiên counters, telemetry và trace đã có trước khi lấy dump**.

### Anti-pattern

~~~text
Một luồng request cần kết quả từ API async.
Thay vì await không blocking, code giữ worker và gọi Wait()/Result.
Khi nhiều request đến, rất nhiều worker bị giữ để chờ completion.
Các continuation cần scheduler resources nhưng queue bị chậm.
Latency, queue length, worker count tăng; CPU có thể không tương ứng.
~~~

Không phải mọi lời gọi Result/Wait đều gây deadlock, nhưng **trong một số context và mô hình scheduler** chúng góp phần starvation hoặc deadlock. Cần phân biệt bằng stack và telemetry, không gắn nhãn chung cho mọi chỗ sử dụng async.

## 12. Python: threads, asyncio và process pools

Python có nhiều mô hình concurrency: threads, **asyncio event loop**, **ProcessPoolExecutor**, worker framework và native extensions. Với các bản CPython thông dụng, GIL ảnh hưởng khả năng chạy bytecode Python song song trong nhiều threads, nhưng không làm mọi I/O hoặc native call chạy cùng cách. Do đó “cạn thread pool” phải gắn với executor thực sự.

### ThreadPoolExecutor

- Đo số task đang chờ/đang chạy và completion/exception.
- Tránh task trong pool cố định chờ Future của task khác **cùng pool** khi tất cả worker đều bị giữ.
- Đặt deadline/cancellation và kiểm tra external I/O có timeout.
- Chú ý queue có thể không bị giới hạn sẵn theo ứng dụng; admission control quan trọng.

### asyncio

- Một coroutine bị **await** trên dependency có thể hợp lệ nếu có deadline.
- Hàm sync CPU-bound/blocking I/O chạy trực tiếp trên event loop có thể làm **toàn bộ loop chậm**, ngay cả khi không có thread pool starvation.
- Dùng metrics event-loop lag, task age, pending tasks và stack/task introspection đã được thiết kế.
- Cancellation cần được propagate và cleanup; client timeout không đảm bảo tác vụ background tự dừng.

### Thu stack trong Python

Có thể dùng logging, faulthandler hoặc profiling/stack sampling theo phương thức đã được tổ chức cài trước. Các cách kích hoạt bằng signal, attach profiler hoặc thu core dump không mặc nhiên an toàn; phải có quyền, kiểm soát overhead và kho lưu bảo mật.

## 13. Node.js: event loop, worker threads và libuv pool

Node.js mặc định có **JavaScript event loop**; ngoài ra có **worker_threads** và một số hoạt động dùng **libuv thread pool** (ví dụ phần việc filesystem/crypto/DNS tùy API). Vì thế nhận định “Node chỉ có một thread” hoặc “tăng UV_THREADPOOL_SIZE chữa mọi timeout” đều quá đơn giản.

| Cơ chế | Dấu hiệu | Điều cần kiểm tra |
| --- | --- | --- |
| **Event-loop blocking** | Event-loop delay tăng, nhiều request cùng chậm, CPU một luồng có thể cao. | Đồng bộ CPU-heavy, JSON parse lớn, regex, callback dài. |
| **libuv pool saturation** | Một số API ủy thác công việc xuống pool bị queue lâu, trong khi event loop vẫn có thể responsive ở phần khác. | Loại công việc dùng pool, concurrency, latency và threadpool size. |
| **Worker threads bận/treo** | Work items chờ worker hoặc worker không báo hoàn tất. | Worker lifecycle, task queue, timeout, message protocol. |
| **Async I/O dependency chậm** | Promises pending, remote latency tăng. | HTTP/DB deadlines, connection pooling, backpressure. |
| **Memory/GC pause** | Event-loop latency có thể tăng cùng GC hoặc memory pressure. | GC telemetry, heap/RSS và CPU; không quy tất cả vào pool. |

Đổi **UV_THREADPOOL_SIZE** có thể tăng concurrency của một số API nhưng cũng làm tăng contention và tài nguyên; không tự áp dụng nếu bottleneck là event loop hoặc remote service. Phải dựa vào telemetry, phạm vi runtime và quyền change.

## 14. Linux, container và resource pressure

Tác vụ bị chậm không nhất thiết do logic của pool. **CPU quota/throttling**, memory pressure, I/O wait, file descriptor exhaustion và node overload có thể khiến workers không được CPU hoặc không hoàn tất I/O.

### Các lệnh quan sát mẫu khi đủ quyền

~~~bash
# Ví dụ trên Linux đã xác nhận host và PID, thao tác quan sát.
ps -L -p <pid> -o pid,tid,stat,pcpu,comm
ps -p <pid> -o pid,etime,stat,pcpu,pmem,comm
# Trên Kubernetes:
kubectl config current-context
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod -n <namespace> --containers
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Hãy phân biệt:
- **CPU utilization** của process với **CPU throttling** do cgroup.
- Worker blocked trên futex/lock với worker blocked trên network/disk I/O.
- **Node pressure** hoặc pod eviction với lỗi business code.
- **Thread count và file descriptors** tăng do leak tài nguyên với tải hợp lệ.

**kubectl top** và ps là snapshot, không thay thế telemetry lịch sử; Metrics Server có thể không sẵn. Dữ liệu trong stack, logs, SQL, URL và dump có thể nhạy cảm nên phải xử lý đúng quyền.

## 15. Bảng phân biệt nhanh theo tín hiệu

| Tín hiệu | Pool quá tải | Deadlock/lock cycle | Hung I/O/dependency | Event-loop block |
| --- | --- | --- | --- | --- |
| Active worker/max | Thường cao | Có thể cao hoặc không | Thường cao nếu pool synchronous | Không phải metric chính |
| Queue depth/wait | Thường tăng | Tăng nếu đường găng cần lock | Tăng theo worker bị giữ | Request/task queue tăng |
| Completions | Giảm so với arrivals, còn có thể tiến | Nhánh bị deadlock dừng; nhánh khác vẫn tiến | Giảm theo remote latency | Có thể gần 0 khi loop bị chiếm |
| CPU | Cao hoặc thấp tùy task | Thường thấp ở thread chờ lock | Thường thấp cho thread chờ I/O | Có thể cao nếu sync CPU work |
| Thread/goroutine stacks | Task đang chạy/chờ nhiều kiểu | Có chu trình chờ hoặc lock owner bất thường | Socket/DB/HTTP waits | Main loop stack ở callback/sync work |
| Downstream latency | Có thể bình thường | Không phải điều kiện bắt buộc | Thường có tín hiệu bất thường | Có thể bình thường hoặc bị tác động |
| Mitigation trọng tâm | Admission/backpressure, xử lý bottleneck | Phá phụ thuộc logic và recovery an toàn | Deadline/circuit breaker, downstream | Dời công việc chặn loop, giới hạn input |

Bảng chỉ giúp **đặt giả thuyết ban đầu**. Một incident có thể có nhiều cơ chế đồng thời, ví dụ DB chậm gây cạn pool, queue tăng, GC tăng và liveness thất bại.

## 16. Xác định loại tác vụ bị treo: chờ tài nguyên nào?

Sau khi thấy task duration tăng, đừng gọi tất cả là “hung”. Hãy dùng stack, tracing và tài nguyên liên quan để chia loại.

### 16.1. Chờ HTTP hoặc RPC

- Trace dừng tại lời gọi HTTP/gRPC tới downstream.
- Kiểm tra connect timeout, TLS handshake timeout, read timeout và **end-to-end deadline**.
- Xem connection pool, DNS, retry, circuit breaker, số in-flight và queue.
- Hỏi dependency owner về latency/error ở cùng múi giờ, endpoint, region và tenant.
- Nếu request đã timeout ở phía client, tác vụ trong server **có thật sự bị hủy** hay vẫn tiếp tục?

Cần phân biệt **mở kết nối thành công** với **nhận được phản hồi hữu ích**. Một read timeout không được cấu hình có thể giữ worker rất lâu ngay cả khi TCP connection chưa bị đóng.

### 16.2. Chờ connection pool

Một request cần DB connection. Pool 20 connection đã bị giữ bởi query dài, transaction chưa đóng hoặc network wait; 40 HTTP workers chờ pool checkout. Trông giống “HTTP thread pool cạn”, nhưng nguyên nhân gần là **DB connection pool saturation**.

Cần đo:
- Connections active/idle/max, acquisition wait p99, pending acquires.
- Query/transaction duration, locks ở DB và rollback state.
- Leak detection/logging nếu thư viện hỗ trợ và đã cấu hình, đồng thời hiểu false positives.
- Request deadlines có bao gồm **thời gian chờ lấy connection** không?
- Connection trả về pool trong mọi success/error/cancellation paths không?

**Tăng HTTP worker** mà không nâng năng lực DB chỉ làm hàng đợi acquire dài hơn.

### 16.3. Chờ monitor/mutex/semaphore

- Ai giữ lock? Lock có được thả trong mọi exception path không?
- Thread giữ lock đang làm CPU, gọi I/O hay chờ lock khác?
- Có thứ tự lấy lock không nhất quán giữa code paths?
- Có semaphore permit bị giữ khi task timeout/cancel nhưng cleanup không chạy?
- Có lock convoy gây chờ dài nhưng vẫn tiến, khác với deadlock thực?

Cần tìm bằng chứng ownership, wait time và completions. Nếu một holder đang gọi remote API trong critical section, có thể giảm contention bằng cách **đưa I/O ra ngoài vùng khóa** trong bản sửa lâu dài.

### 16.4. Chờ Future, task hoặc scheduler

- A đang chờ kết quả B, B được lập lịch trên executor nào?
- Executor đó còn worker để chạy B hay đã bị chính A/các task chờ khác chiếm?
- Có chain futures với continuation chạy trên cùng pool đã bão hòa?
- Có vòng dependency A→B→A hoặc task tự đợi chính nó?
- Có deadline, timeout và cancellation được truyền đúng không?

Đây là nơi **thread starvation deadlock** dễ bị bỏ sót nếu chỉ nhìn monitor deadlock detection.

### 16.5. Chờ queue hoặc tín hiệu điều kiện

**Consumer chờ queue rỗng** có thể là hoàn toàn bình thường. Producer bị dừng vì queue đầy có thể là backpressure dự kiến hoặc nghẽn lâu. Phải đối chiếu queue input/output, item age, worker completions, batch schedule và đường phát signal. Không coi mọi thread ở queue.take là hung.

### 16.6. CPU-bound, spin và livelock

Nếu CPU/attempt cao nhưng work completion không tăng, xem hot stacks, retry loops, compare-and-swap contention, spin locks, GC và CPU throttling. Một tiến trình bận không nhất thiết đang làm việc hữu ích. **Đo completed business operations** thay vì chỉ utilization.

## 17. Chọn mitigation: sửa đường găng, không chỉ tăng concurrency

Biện pháp giảm thiểu có thể thay đổi tùy cơ chế và mức quyền. Ưu tiên **phương án làm giảm ảnh hưởng người dùng với blast radius nhỏ nhất và có kiểm chứng được**.

| Cơ chế được nghi ngờ | Lựa chọn cần đánh giá | Rủi ro và guardrail |
| --- | --- | --- |
| Downstream HTTP chậm, worker synchronous bị giữ. | Giảm concurrency đầu vào, circuit breaker, timeout/deadline, degrade mode đã thiết kế. | Không retry bão vào dependency; tác dụng phụ và idempotency. |
| Queue tăng vì arrival rate vượt capacity trong peak. | Rate limit, load shedding, bounded queue, tạm giảm tính năng nặng hoặc scale phù hợp. | 429/503, fairness, mất request, upstream retry storm. |
| Thread pool quá nhỏ so với workload hợp lệ, dependency còn dư tải. | Đánh giá tăng pool có giới hạn/canary. | CPU, memory per thread, connection limits, downstream headroom. |
| Self-starvation do task đợi Future cùng pool. | Cô lập đường thực thi, tránh blocking join; rollout fix/flag/rollback an toàn. | Thay đổi concurrency có thể tạo race mới; kiểm thử. |
| Deadlock giữa locks. | Cô lập code path, khôi phục instance theo runbook nếu cần, sau đó sửa lock ordering. | Restart làm mất request/transaction, nguy cơ dữ liệu dở. |
| Lock contention nặng nhưng vẫn tiến. | Giảm critical section load, sharding/queueing, hạn chế batch contention. | Tính nhất quán dữ liệu, ordering và race conditions. |
| External API không có timeout. | Kích hoạt giới hạn đã được phép, circuit breaker/stop sending, fallback. | Không coi timeout là chắc chắn remote đã không thực thi; idempotency. |
| Event loop blocked. | Cô lập tác vụ CPU-heavy, giảm payload, chuyển tác vụ tới worker thích hợp. | Worker mới có thể quá tải, thay đổi kết quả và thứ tự. |
| CPU throttling/GC gây starvation giả. | Platform đánh giá requests/limits và tải; TL xem allocation và long tasks. | Node capacity, OOM và regression từ tuning. |
| Worker message handler treo, backlog tăng. | Tạm giảm nhận việc hoặc giới hạn inflight theo runbook. | At-least-once delivery có thể replay, cần Data Owner. |

### Tại sao tăng thread count có thể làm tệ hơn?

Giả sử database chỉ xử lý đồng thời khoảng một số lượng query ổn định, còn API có 32 request workers. Khi DB chậm, tăng API workers lên 128 có thể:
- Gửi thêm hàng trăm yêu cầu chờ DB, tăng memory/cpu và lock contention.
- Tăng context switching và yêu cầu connection-pool acquisition.
- Kéo dài tail latency và làm timeout/retry lan rộng.
- Che nguyên nhân thực một thời gian ngắn rồi tái phát khi queue đầy.
- Gây thêm tác dụng phụ nếu client retry những request đã được xử lý một phần.

Đặt **worker pool size theo khả năng toàn tuyến**, không chỉ theo số CPU hoặc số request vào. Tăng concurrency chỉ khi có bằng chứng thiếu worker thực sự và downstream còn headroom.

### Vì sao restart phải có điều kiện?

Restart một instance có thể phá bế tắc đang tồn tại, nhưng nếu code tiếp tục lấy khóa sai thứ tự hoặc dependency vẫn chậm, incident sẽ quay lại. Với worker xử lý đơn hàng, restart giữa transaction có thể khiến message được giao lại và **tạo giao dịch trùng** nếu thiếu idempotency. Chỉ restart có kế hoạch trong quyền, bảo đảm capacity còn lại, thu chứng cứ cần thiết và xác nhận điểm an toàn của tác vụ đang chạy.

## 18. Kiểm soát backpressure, queue và admission

Một hàng đợi vô hạn có thể biến tăng traffic thành **độ trễ không giới hạn và tiêu thụ bộ nhớ**, thay vì từ chối request sớm. Trong nhiều dịch vụ, **giới hạn queue và admission control** giúp bảo vệ hệ thống khỏi tự sụp.

### Các lựa chọn cần cân nhắc

| Cơ chế | Tác dụng | Đánh đổi |
| --- | --- | --- |
| **Bounded queue** | Giới hạn pending tasks và bộ nhớ. | Khi đầy cần chính sách từ chối/xử lý rõ. |
| **Rejection policy** | Báo quá tải thay vì chờ vô hạn. | 429/503 cần retry có jitter; không được lặng lẽ bỏ việc quan trọng. |
| **Bulkhead** | Chia pool/quota theo dependency hoặc loại tác vụ. | Cần sizing và quản trị nhiều pool. |
| **Rate limiting** | Giảm tốc tác vụ mới vào bottleneck. | Ảnh hưởng throughput/khách hàng; có thể cần ưu tiên công bằng. |
| **Concurrency limit** | Giữ số in-flight không vượt capacity. | Có thể tăng queue upstream; cần deadline/response thích hợp. |
| **Circuit breaker** | Không tiếp tục dồn request vào dependency đang lỗi. | Phải có fallback và phục hồi có kiểm soát, tránh mở/đóng liên tục. |
| **Load shedding** | Bỏ bớt công việc ít ưu tiên để giữ luồng quan trọng. | Cần định nghĩa ưu tiên nghiệp vụ và tính đúng đắn. |
| **Cancellation/deadline** | Giảm thời gian giữ worker khi công việc không còn cần. | Cancellation có thể không giải phóng tài nguyên ngay; side effects vẫn có thể xảy ra. |

### Một nguyên tắc quan trọng về hủy

**Client timeout không đồng nghĩa server đã dừng xử lý.** Nếu client gửi lại lệnh tạo đơn sau timeout, lệnh đầu có thể đã ghi dữ liệu thành công và vẫn tiếp tục chạy. Muốn retry an toàn cần **idempotency key**, trạng thái giao dịch có thể truy vấn và owner dữ liệu/nghiệp vụ xác nhận.

### Queue bounded không đồng nghĩa được phép làm mất message

Đối với tác vụ tài chính, thông điệp durable queue có ack/retry semantics. Không cấu hình “drop oldest” cho những công việc không được mất chỉ để làm dashboard sạch. Business/Data Owner phải quyết định theo policy về dead-letter, tạm dừng nhận, retry và đối soát.

## 19. Quy trình change và phê duyệt khi ứng dụng treo

Thay đổi **executor size, timeout, retry, circuit breaker, routing, thread dump settings, liveness probe, rolling restart hoặc worker concurrency** đều có thể ảnh hưởng production và dữ liệu.

### Preflight

1. **Định danh:** service, cluster, namespace, region, version, pool name, target cụ thể.
2. **Evidence:** queue wait, worker stacks, dependency latency và người dùng bị ảnh hưởng.
3. **Giả thuyết:** vì sao biện pháp này giảm bottleneck, điều gì bác bỏ giả thuyết?
4. **Phạm vi:** số replica/cohort, traffic, worker categories, downstream connections.
5. **Rủi ro:** in-flight tasks, at-least-once delivery, dữ liệu/transaction, lock ownership, timeout-after-side-effect.
6. **Quyền:** ai phê duyệt change, ai có quyền thao tác, ai chấp nhận rủi ro nghiệp vụ.
7. **Guardrail:** lỗi, p99, backlog age, rejections, downstream saturation, data anomaly.
8. **Rollback/fallback:** khả năng trả cấu hình cũ và điều kiện dừng mở rộng.
9. **Checkpoint:** thời điểm đánh giá, owner đo service và owner xác minh nghiệp vụ.

### Readback mẫu

~~~text
IC: Mục tiêu giảm checkout timeout, tránh lặp giao dịch thanh toán.
TL: Worker bị giữ ở lời gọi payment HTTP không có deadline ngắn phù hợp.
DB Owner: DB còn ổn; vấn đề chính ở external dependency, chưa thấy deadlock.
Proposed change: giới hạn concurrency gửi payment tại region-a,
                 dùng chính sách đã được duyệt, không tự retry giao dịch cũ.
Approver: Chấp thuận scope CH-084 cho region-a và guardrail trong ticket.
Operator: Tôi đã xác nhận đúng cluster/namespace/version/region-a.
          Tôi không đổi cấu hình region-b; sẽ giám sát queue, timeout,
          payment success, duplicate transaction signals và rollback rule.
Scribe: Đã ghi điều còn chưa rõ, approver, owner và checkpoint 15:10 ICT.
~~~

**Không lấy quyền IC thay quyền chuyên gia bảo mật/dữ liệu/change approver.** Nếu một action cần approval độc lập, việc “IC muốn khôi phục nhanh” không đủ. Nếu approver vắng, dùng đường dự phòng hoặc hành động pre-approved trong điều kiện cho phép.

## 20. Thu thread dump và profile an toàn trong production

Thread stack thường ít lớn hơn heap/core dump, nhưng **không hoàn toàn không có chi phí**. Chụp nhiều lần dồn dập có thể gây chậm, log bùng nổ hoặc lộ thông tin bí mật.

### Trước khi thu thập

- [ ] Xác định nghi vấn cần kiểm chứng: deadlock vòng khóa, worker đợi Future hay API read.
- [ ] Xác nhận PID/pod/process, version, quyền truy cập và môi trường.
- [ ] Ưu tiên telemetry và trace đã có; chỉ dùng diagnostics khi cần.
- [ ] Chọn số snapshot và khoảng cách đủ để phân biệt “không tiến triển” với “đợi bình thường”.
- [ ] Ước lượng overhead, disk/log volume, CPU và ảnh hưởng latency.
- [ ] Lưu trong hệ thống phân quyền với thời hạn giữ/xóa và audit.
- [ ] Không chia sẻ dump chứa SQL, PII, token, endpoint nội bộ hoặc thông tin khách vào kênh rộng.
- [ ] Có người giám sát tác động của thao tác và cách dừng nếu hệ thống xấu đi.

### Một snapshot và nhiều snapshot khác nhau thế nào?

Giả sử snapshot đầu có 20 worker chờ connection. Sau 30 giây, tên thread vẫn giống và stack vẫn ở acquire, nhưng completed tasks tăng và queue depth giảm: đó là **chờ lâu có tiến triển**. Nếu nhiều snapshot liên tiếp cùng một owner/chu trình và completions của đường găng không tăng, nghi deadlock hoặc hang mạnh hơn. Tuy nhiên với task rất dài hợp lệ, vẫn cần SLO, truy vấn đang chạy và nghiệp vụ để kết luận.

### Không dùng signal tùy tiện

Một số runtime hỗ trợ phát tín hiệu để in stack trace hoặc tạo dump. Chỉ thực hiện **theo hướng dẫn đúng runtime và runbook**; cùng một signal có thể có tác động khác nhau giữa ứng dụng/ngôn ngữ. Không gửi signal kết thúc process hoặc bật chế độ debug ngoài quyền chỉ để “lấy stack cho nhanh”.

## 21. Phân tích một tình huống mẫu: pool starvation do payment gateway

*Tình huống giả định để học; con số, tên vai, SEV và timeout không phải quy chuẩn chung.*

### Bối cảnh

Checkout API ở region-a có 32 worker thực thi lời gọi đồng bộ tới payment provider. Lúc **14:05 ICT**, provider bắt đầu phản hồi rất chậm. Ứng dụng không có deadline end-to-end được cấu hình đúng cho lời gọi này. Đến **14:10**, số worker bận lên 32/32, queue dài 190/200, queue wait p99 đạt 18 giây; 5xx và timeout tăng, nhưng CPU API chỉ khoảng 20%.

Một số khách nhấn thanh toán lại vì giao diện báo timeout. Có nguy cơ **request đầu vẫn hoàn thành sau khi client bỏ cuộc**. IC A mở incident SEV-2 tạm thời theo policy giả định.

### Phân vai

| Vai | Nhiệm vụ |
| --- | --- |
| **IC A** | Ưu tiên giữ checkout an toàn, điều phối, chuyển cấp và lịch Comms. |
| **App TL B** | Kiểm tra pool metrics, stacks, deadline/cancellation và phương án hạn chế impact. |
| **Platform C** | Xem CPU throttle, Ready capacity, ingress, traffic và autoscaling. |
| **Payments Owner D** | Xác minh trạng thái giao dịch, idempotency, liên hệ provider. |
| **Operator E** | Thực hiện change trong scope được duyệt, đọc lại guardrails. |
| **Comms F** | Cập nhật tác động/những điều chưa xác minh cho khách và Support. |
| **Scribe G** | Ghi timeline, evidence, decision log, blocker, owner, checkpoint. |

### Diễn biến

| Giờ ICT | Sự kiện | Bằng chứng/quyết định |
| --- | --- | --- |
| **14:10** | IC xác nhận checkout timeout, queue wait cao. | Một IC, tác động, bridge, checkpoint. |
| **14:13** | App TL lấy stack nhiều worker ở HTTP client read. | Chưa thấy vòng chờ monitor; nghi hung I/O/downstream. |
| **14:15** | Provider latency tăng; Platform không thấy CPU throttle đáng kể. | Hỗ trợ giả thuyết dependency chậm, chưa coi mọi vấn đề do CPU. |
| **14:18** | Payments thấy request retry sau timeout; có payment pending. | Ưu tiên tính đúng đắn giao dịch, không bật retry ồ ạt. |
| **14:21** | TL đề xuất giới hạn gửi vào gateway và fallback hướng dẫn người dùng. | Decision brief: scope, tác động khách, approval, guardrail. |
| **14:24** | Approver duyệt thay đổi giới hạn tại region-a. | Operator readback target, không mở rộng vùng khác. |
| **14:27** | Điều tiết gửi payment; queue wait bắt đầu giảm. | Theo dõi rejection/circuit, downstream recovery và duplicate signs. |
| **14:40** | API p99 cải thiện nhưng còn giao dịch pending. | Monitoring có điều kiện; Payments tiếp tục đối soát. |
| **15:05** | Đơn/giao dịch mới đạt DoD, tồn đọng có owner. | IC đánh giá resolved theo policy, không xóa follow-up. |

### Tại sao tăng worker có thể sai?

Tăng 32 lên 128 worker có thể mở thêm tới 128 lời gọi chờ provider mà không tăng số giao dịch hoàn tất; queue chỉ bị chuyển từ **local application** sang **remote provider/connection pool**. Trong khi đó risk retry trùng tăng. Đúng hướng là xác định khả năng provider, điều tiết admission và áp dụng deadline/idempotency theo quyền và thiết kế.

### Bài học không đổ lỗi

Lỗi không nằm ở “người trực không biết tăng pool”; nguyên nhân hệ thống có thể là thiếu end-to-end deadline, thiếu queue wait metrics, chưa có circuit breaker an toàn, retry không gắn idempotency, dashboard chỉ báo CPU. Những phát hiện này cần action có owner và test.

## 22. Tình huống 2: deadlock do thứ tự khóa không nhất quán

Một dịch vụ xử lý đơn hàng và kho tồn có hai mutex/monitor. Luồng A cập nhật đơn rồi giữ lock Order trước khi cập nhật Inventory; luồng B xử lý hoàn hàng giữ Inventory trước khi cập nhật Order. Trong một thời điểm hiếm, A đợi B và B đợi A.

### Triệu chứng

- Một số nghiệp vụ tạo/hoàn đơn dừng tiến triển.
- Thread dump có hai thread **giữ lock khác nhau rồi chờ lock còn lại**.
- Các nhánh dịch vụ khác có thể tiếp tục phục vụ; CPU có thể thấp.
- Pool dành cho nghiệp vụ đó dần bị chiếm bởi request chờ.
- Restart tạm giải quyết triệu chứng nhưng sau traffic đủ lớn deadlock tái diễn.

### Kiểm chứng

1. Vẽ wait-for graph và tìm chu trình.
2. Đối chiếu thread dump qua nhiều snapshot và code paths lấy lock.
3. Kiểm tra I/O hoặc lời gọi external có nằm trong critical section không.
4. Xác định transaction đã được commit/chưa commit và tác động của restart.
5. Tìm phương án cô lập code path hoặc rollout bản sửa **giữ thứ tự khóa thống nhất**.

### Một nguyên tắc phòng ngừa

Quy ước **lock ordering toàn cục**, ví dụ nếu cần cả Order và Inventory thì luôn lấy theo một thứ tự, và giữ critical section ngắn. Có thể dùng timeouts/try-lock phù hợp để phát hiện và thoát một số tình huống, nhưng timeouts cũng phải được rollback/cleanup đúng cách; không tự coi mọi timeout là an toàn dữ liệu.

**Deadlock ở database** là một cơ chế khác: database engine có thể phát hiện và hủy một transaction để phá deadlock; ứng dụng cần xử lý lỗi và retry **có giới hạn, idempotent**. Thread dump JVM không nhất thiết cho thấy chu trình khóa ở DB.

## 23. Tình huống 3: executor tự chờ kết quả từ chính mình

Một worker service chạy executor một thread để xử lý báo cáo theo thứ tự. Task A muốn tạo báo cáo, gửi Task B sinh dữ liệu vào **chính executor đó** rồi chờ Future B hoàn tất bằng lệnh blocking. B không chạy vì A chưa nhả worker.

### Triệu chứng đặc trưng

- Pool active=1/1, queue depth có ít nhất Task B.
- Queue task không tiến, completed rate của executor bằng 0.
- Worker stack nằm ở Future.get hoặc join.
- Không nhất thiết có monitor deadlock và CPU thường thấp.
- Restart có thể tạm làm tác vụ chạy lại nhưng code path tái hiện vẫn nghẽn.

### Khắc phục và kiểm soát

Ngắn hạn, tránh tiếp tục nhận thêm báo cáo vào executor bị tắc nếu có runbook hợp lệ, bảo đảm tác vụ đang dở không làm dữ liệu sai. Dài hạn, thiết kế lại: không blocking trên kết quả được lên lịch trong pool không còn worker, hoặc dùng composition async/cơ chế phân tách phù hợp. **Tăng pool lên 2** có thể qua một bài thử nhỏ nhưng không phải cách chứng minh kiến trúc an toàn dưới tải cao.

### Bài học

Không phải mọi deadlock đều có hai thread ở trạng thái BLOCKED. **Sơ đồ phụ thuộc tác vụ** có thể quan trọng hơn thread lock owners.

## 24. Tình huống 4: worker treo vì DB connection pool hết chỗ

API có 64 HTTP workers, DB connection pool tối đa 12. Một code path mới mở transaction và gọi API ngoài **trước khi đóng transaction**, giữ connection trong suốt thời gian API ngoài trả lời. Khi external API chậm, 12 connections bị giữ, 52 worker còn lại chờ lấy connection.

### Dấu hiệu

- HTTP executor active gần 64/64, request queue tăng.
- DB pool active 12/12, pending acquisitions và connection wait p99 tăng.
- Thread dump: nhiều worker ở getConnection/borrow, số còn lại ở external client trong transaction.
- Database CPU có thể vẫn thấp vì query không phải bottleneck.
- Một số transaction giữ lock hoặc snapshot lâu làm các giao dịch khác chậm.

### Hướng xử lý

1. Xác minh connection ownership, transaction duration và external dependency latency.
2. Tránh giải pháp chỉ tăng HTTP pool; nó không tạo thêm DB connections.
3. Đánh giá biện pháp hạn chế code path, giảm concurrency và timeout có kiểm soát.
4. Không tự kill DB sessions nếu chưa biết transaction state, rollback/consistency và quyền.
5. Sửa lâu dài: không giữ DB transaction xuyên external I/O khi kiến trúc cho phép; bảo đảm close/rollback trong mọi error/cancel path.
6. Kiểm chứng DB pool availability, request latency và giao dịch không bị commit hai lần.

## 25. Tình huống 5: event loop Node.js bị chặn, không phải thread pool hết worker

Một service Node.js xử lý JSON payload rất lớn bằng đoạn synchronous CPU-heavy. Khi traffic tăng, một callback chạy quá lâu khiến event loop không quay lại xử lý request/timer đúng hạn; nhiều request timeout trong khi libuv pool không hề đầy.

### Dữ kiện cần so sánh

- Event-loop delay và event-loop utilization (nếu instrumented).
- CPU của process, thời gian thực hiện callback và kích thước input.
- GC pause để loại trừ/đánh giá tác động song hành.
- Worker_threads/libuv pool metrics nếu ứng dụng dùng.
- P99 latency, response success, inflight requests và bản triển khai gần đây.

### Phương án

Có thể giới hạn payload/concurrency, chuyển CPU-heavy work sang worker thread hoặc service riêng, chia nhỏ xử lý và kiểm tra timeout/queue. Bất kỳ thay đổi nào cũng cần cân nhắc memory/CPU budget và thứ tự tác vụ. **Tăng UV_THREADPOOL_SIZE không sửa đoạn JavaScript đồng bộ chiếm event loop.**

## 26. Tình huống 6: Python async task không thể hủy

Một ứng dụng Python asyncio nhận request và tạo background task. Khi client timeout, tác vụ nền vẫn chờ API bên ngoài do thiếu timeout; task registry không loại bỏ các task pending. Từng tác vụ riêng lẻ không crash, nhưng số pending tasks và memory tăng, throughput giảm.

### Điều tra

- Event-loop lag, pending task count/age, task stacks và nguồn await.
- Timeout/cancellation propagation từ request vào background jobs.
- External API latency và connection pooling.
- Registry có cleanup trong success/error/cancel paths không?
- Các tác vụ đã bắt đầu thay đổi dữ liệu chưa và retry có idempotent không?

### Cách tiếp cận

Dùng deadline, cancellation có cleanup và giới hạn concurrent background work theo thiết kế; không chỉ tăng worker hoặc force-stop task tùy ý. Nếu request đã thay đổi dữ liệu, cần cơ chế idempotency và truy vấn kết quả để tránh retry trùng.

## 27. Mẫu incident record cho pool starvation

~~~yaml
# Mẫu minh họa, không phải cấu hình production.
incident_id: "INC-2026-084"
service: "checkout-api"
chapter: "Sự cố ứng dụng"
severity: "SEV-2 tạm thời theo policy"
state: "investigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T14:10:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
operator: "E"
communications_lead: "F"
payments_owner: "D"
impact:
  - "Checkout timeout tăng tại region-a"
  - "Một số payment requests còn pending, cần đối soát"
observations:
  - "Executor payment-worker active=32/32, queue=190/200"
  - "Queue wait p99=18 giây; completed rate giảm"
  - "Nhiều worker ở HTTP client read; CPU process khoảng 20%"
hypotheses:
  - "Payment provider chậm làm worker bị giữ; đang xác minh"
  - "Thread starvation do blocking dependency; chưa có wait-for cycle"
unknowns:
  - "Trạng thái cuối của một số giao dịch sau client timeout"
  - "Có tác dụng phụ trùng do retry hay không"
actions:
  - "B: 2 thread snapshots + trace, checkpoint 14:20"
  - "C: CPU throttle và Ready capacity, checkpoint 14:20"
  - "D: đối soát payment attempts, checkpoint 14:30"
decision:
  id: "DEC-084"
  proposal: "Giới hạn concurrency gọi provider tại region-a"
  approval_state: "PENDING"
  guardrails:
    - "Không replay giao dịch chưa xác minh"
    - "Dừng mở rộng nếu payment success xấu đi"
    - "Quan sát provider latency, backlog age và reject rate"
next_technical_checkpoint: "2026-12-01T14:20:00+07:00"
next_stakeholder_update: "2026-12-01T14:25:00+07:00"
sources:
  - "executor dashboard [restricted link]"
  - "thread snapshot/trace [restricted link]"
  - "payment provider incident ticket [restricted link]"
~~~

Với **approval_state=PENDING**, hành động cần approval **chưa được phép thực hiện**. Nếu pre-approved runbook đủ điều kiện, ghi rõ căn cứ thay vì suy diễn từ im lặng của người duyệt.

### Timeline tách fact, hypothesis và decision

| Giờ ICT | Loại | Nội dung | Nguồn |
| --- | --- | --- | --- |
| **14:10** | Quan sát | Checkout timeout và queue wait tăng. | Dashboard, Support. |
| **14:13** | Bằng chứng | Worker stacks ở HTTP client read, chưa có monitor lock cycle. | TL, thread dump. |
| **14:15** | Giả thuyết | Provider latency giữ worker và làm pool saturation. | Trace và provider dashboard. |
| **14:18** | Rủi ro | Request timeout nhưng giao dịch có thể hoàn tất muộn. | Payments owner. |
| **14:21** | Đề xuất | Giới hạn calls ra gateway trong vùng A. | TL, decision brief. |
| **14:24** | Approval | Approver duyệt scope CH-084. | Change ticket. |
| **14:27** | Hành động | Operator đổi cấu hình giới hạn theo policy. | Audit/change log. |
| **14:40** | Kết quả | Queue wait giảm, vẫn còn payment pending. | Dashboard/Payments. |
| **15:05** | Kiểm chứng | Checkout mới đạt DoD, tồn đọng có owner. | Service/Business owners. |

## 28. Xác minh recovery sau khi pool hết nghẽn

Một pool có active threads thấp trở lại chưa đủ nói sự cố đã hết. Có thể lượng traffic đã giảm mạnh, hệ thống từ chối request đầu vào hoặc queue bị xóa mà không xử lý.

### Bốn lớp xác minh

1. **Executor/task:** queue wait và oldest task age giảm, submissions/completions/rejections phù hợp tải, worker không còn kẹt, task timeouts/cancellations được xử lý đúng.
2. **Service/dependency:** error rate, p95/p99, throughput, DB/provider latency và connection pool availability cải thiện mà không tạo saturation mới.
3. **Capacity/stability:** Ready replicas, CPU/GC, memory, thread/goroutine count và node headroom đủ cho traffic thực; không có restart loop hoặc backlog bùng lại.
4. **Nghiệp vụ:** checkout/payment/new jobs hoàn tất đúng, queue backlog có hướng xử lý, giao dịch pending/duplicated được đối soát, Support có owner cho trường hợp tồn.

| Tín hiệu | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| Active worker giảm | Hiện tại ít worker bận. | Request success cao hoặc pool không còn bottleneck. |
| Queue depth về 0 | Không còn pending trong queue đó. | Task cũ đã thành công thay vì bị từ chối/xóa. |
| Restart xong | Process được tạo lại. | Deadlock/starvation code đã sửa. |
| HTTP 5xx giảm | Một chỉ số dịch vụ cải thiện. | Giao dịch pending không bị trùng hoặc mất. |
| p99 giảm trong giờ thấp điểm | Độ trễ cải thiện với tải hiện có. | Không tái diễn khi traffic peak/batch chạy. |
| Completions tăng và business success đạt | Dấu hiệu có tiến triển hữu ích. | Cần tiếp tục quan sát theo cửa sổ phù hợp. |

### Thời gian quan sát phải theo cơ chế lỗi

- Deadlock hiếm: cần xem lại điều kiện cạnh tranh, không tuyên bố “đã sửa code” chỉ vì restart.
- Pool saturation: kiểm tra dưới traffic thực, cả burst và queue wait.
- Hung external I/O: xác minh khi dependency phục hồi/circuit half-open và retries trở lại.
- Background workers: chờ chu kỳ batch/queue và đối soát phần tồn.
- Event loop: đo delay/p99 với payload từng gây tắc.

Chỉ chuyển **monitoring/recovered/resolved** theo tiêu chí và policy; việc tồn có owner/DoD, không xóa lịch sử khi đóng incident.

## 29. Truyền thông với người dùng và stakeholder

Communications Lead nên nói về **dịch vụ chậm/timeout**, không chỉ “thread pool hết” khi người nhận không cần thuật ngữ này. Phân biệt đã biết, đang điều tra và chưa xác minh.

### Bản đầu khi chưa có nguyên nhân

~~~text
[INC-084] 14:15 ICT — Đang điều tra
Chúng tôi ghi nhận một phần giao dịch checkout phản hồi chậm hoặc không hoàn tất.
Đội ứng cứu đang xác minh phạm vi tác động và đánh giá biện pháp giảm tải an toàn.
Hiện chưa có nguyên nhân hoặc ETA khôi phục được xác nhận.
Cập nhật tiếp theo: 14:30 ICT, hoặc sớm hơn khi có thay đổi đáng kể.
~~~

### Bản sau mitigation

~~~text
[INC-084] 14:45 ICT — Đang khôi phục
Một biện pháp giảm tác động đã được thực hiện có kiểm soát.
Tỷ lệ lỗi và thời gian phản hồi đang cải thiện; đội vẫn kiểm chứng các
yêu cầu và giao dịch trước đó có thể còn ở trạng thái chờ.
Chúng tôi chưa xác nhận mọi giao dịch đã hoàn tất.
Cập nhật tiếp theo: 15:00 ICT.
~~~

### Bản kỹ thuật nội bộ

~~~text
14:46 ICT | Checkout region-a: executor payment-workers queue wait đã giảm.
Đã xác minh: 32/32 workers từng chờ HTTP provider; CPU không nổi bật.
Chưa kết luận: root cause phía provider và trạng thái cuối payment pending.
Thay đổi CH-084 có scope vùng A, đang monitor payment success/reject rate.
Payments Owner: D đối soát giao dịch pending; checkpoint 15:05.
IC A | TL B | Operator E | Comms F | record [link].
~~~

Không công bố “không có giao dịch trùng” khi Payments chưa đối soát. **Mốc cập nhật không phải ETA khôi phục.** Với dữ liệu nhạy cảm và nghĩa vụ đối tác, nội dung phải theo người duyệt được ủy quyền.

## 30. Bài học thiết kế để phòng tái diễn

### 30.1. Giới hạn và đo pool đúng chỗ

- Instrument queue depth, oldest task age, queue wait p95/p99, active/max, rejections, duration, completed rate.
- Tách pool hoặc quota cho tác vụ độc lập khi một loại task có thể giữ worker lâu.
- Dùng bounded queue/admission control có chính sách rõ, không ngầm bỏ công việc quan trọng.
- Kiểm soát retries và concurrency trên đường tới downstream; không chuyển quá tải từ app sang DB.
- Dùng per-operation deadline và propagation/cancellation thật sự khi phù hợp.

### 30.2. Thiết kế lock và tác vụ

- Có thứ tự lấy lock thống nhất, không giữ lock qua remote I/O nếu tránh được.
- Critical section ngắn, có ownership và cleanup trong error/cancel paths.
- Tránh synchronous waits trên Future được lập lịch vào chính executor đang hết worker.
- Dùng structured concurrency/task lifecycle phù hợp runtime khi khả dụng, theo dõi task được tạo và hoàn thành.
- Kiểm thử data races, deadlocks, cancellation và concurrent error paths.
- Không “fix” contention bằng spin/retry vô hạn.

### 30.3. Thiết kế downstream resilient

- Timeout cho connection, read, pool acquisition và **end-to-end deadline** theo nghiệp vụ.
- Circuit breaker, bulkhead, rate limiting và fallback đã được kiểm chứng.
- Idempotency keys cho thao tác có tác dụng phụ và quy trình xử lý trạng thái không rõ.
- Backpressure đúng tầng, metric pending/rejected và tín hiệu phục hồi downstream.
- Hạn chế work-in-progress/batch để tránh queue và memory tăng vô hạn.

### 30.4. Kiểm thử điều kiện gây bế tắc

| Diễn tập/test | Điều cần chứng minh |
| --- | --- |
| Executor một worker tự chờ Future | Test không treo vô hạn, lộ cấu trúc dependency sai. |
| Hai lock được lấy theo thứ tự đảo | Deadlock detection hoặc test concurrency phát hiện và sửa. |
| DB giữ connection trong remote I/O chậm | Pool acquisition timeout, giải phóng connection và load shedding hoạt động. |
| External API không phản hồi | Deadline, circuit breaker và cancellation không giữ worker mãi. |
| Traffic burst với bounded queue | Rejection rõ, không tăng RAM không giới hạn và retry không bão. |
| Client timeout sau khi server đã ghi dữ liệu | Idempotency/transaction-state query ngăn xử lý trùng. |
| CPU throttling/GC pause | Không nhầm liveness failure với deadlock; đủ telemetry. |
| Node event loop CPU-heavy | Event-loop lag alert và payload limit kích hoạt phù hợp. |

### 30.5. Tín hiệu alert nên phản ánh tiến triển

Alert hữu ích gồm **queue wait p99 kéo dài**, **oldest pending task age**, **completion rate sụt khi arrival vẫn cao**, **rejections**, **pool active/max gần 100% đồng thời SLO xấu**, **in-flight task age**, **deadlock detection có bằng chứng**, **dependency timeout**, **event-loop delay**, không chỉ “thread count cao”.

Ngưỡng alert phụ thuộc service, traffic và SLO. Tránh tự động tăng thread trên mọi cảnh báo saturation, vì hệ thống có thể đang cần **giảm admission**, không phải tạo thêm worker.

## 31. Anti-pattern và cách thay thế

| Sai lầm | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Gọi mọi WAITING thread là deadlock. | Thread rảnh, condition wait và I/O hợp lệ có thể bị gán nhãn sai. | Stack, owner, wait-for graph, tiến triển qua nhiều snapshot. |
| Thấy CPU thấp nên cho rằng app khỏe. | Pool có thể đang bị chặn toàn bộ ở I/O/lock. | Queue wait, completions, throughput, dependency metrics. |
| Tăng thread max ngay khi queue cao. | Tăng connection/CPU pressure, khuếch đại downstream. | Tìm đường găng, đánh giá capacity toàn tuyến. |
| Restart mọi pod trước khi thu stack. | Mất bằng chứng, gây burst startup/retry. | Snapshot, rolling recovery có quyền và guardrail. |
| Tăng DB connection pool để chữa thread pool. | Có thể làm DB saturation nặng hơn. | Đo transaction/connection ownership và DB capacity. |
| Nhầm lock contention với deadlock. | Kết luận thiếu căn cứ, sửa sai tầng. | Xác minh cycle và useful completions. |
| Chỉ nhìn số threads thay vì pool metrics. | Bỏ sót queueing, work items đang chờ. | Metrics theo executor, pool, endpoint và version. |
| Bật infinite timeout vì dependency chậm. | Worker giữ vô hạn, cascade failure. | Deadline, bounded retry và circuit breaker. |
| Timeout phía client rồi retry không idempotent. | Có thể tạo giao dịch/đơn trùng. | Idempotency, truy vấn trạng thái, Data Owner xác minh. |
| Hủy task mà không cleanup lock/connection. | Tạo tài nguyên kẹt và trạng thái dở. | Cancellation có cleanup, rollback/commit semantics rõ. |
| Công khai thread/core dump. | Lộ SQL, PII, token, URL và business data. | Dùng kho bảo mật, phân quyền và TTL. |
| Ghi resolved khi queue depth giảm vì đã drop task. | Công việc người dùng có thể bị mất. | Theo dõi accepted/completed/rejected và business DoD. |
| Postmortem quy lỗi người trực không tăng worker. | Không sửa được topology, timeouts, monitoring và runbook. | Học từ điều kiện hệ thống, hành động có owner/test. |

## 32. Checklist ứng cứu tại hiện trường

### Phát hiện và phân loại

- [ ] Có IC, TL, nhánh ứng dụng, nền tảng, dependency và nghiệp vụ có owner.
- [ ] Đã ghi SLO/error/p99/queue lag và tác động tới người dùng, không chỉ số threads.
- [ ] Xác định pool/executor/loop cụ thể và phiên bản/region bị ảnh hưởng.
- [ ] Có active/max, queue wait/depth, oldest task age, completions và rejections.
- [ ] Đã phân biệt starvation, lock contention, deadlock, I/O wait và event-loop blocking.
- [ ] Đã đánh giá rủi ro tác dụng phụ, retry và idempotency.

### Thu thập và diễn giải bằng chứng

- [ ] Đã thu stack/thread/task snapshots phù hợp với overhead cho phép.
- [ ] Đã tìm lock owners và chu trình phụ thuộc nếu nghi deadlock.
- [ ] Đã xem traces, request/task deadlines, connection-pool wait, dependency latency.
- [ ] Đã đối chiếu CPU throttling, GC, memory, node events và release changes.
- [ ] Mỗi giả thuyết có bằng chứng, phản chứng, owner và checkpoint.
- [ ] Dumps/logs nhạy cảm được lưu đúng phân quyền và vòng đời dữ liệu.
- [ ] Không coi một trạng thái WAITING/BLOCKED hoặc một snapshot là kết luận chắc chắn.

### Mitigation và approval

- [ ] Có mục tiêu, scope, rủi ro, guardrail, fallback và điều kiện dừng.
- [ ] Đã đánh giá năng lực downstream trước khi tăng worker/concurrency.
- [ ] Đã kiểm tra transaction/message/cancellation semantics trước restart/retry.
- [ ] Có approver hợp lệ hoặc runbook pre-approved thực sự áp dụng.
- [ ] Operator readback đúng service, environment, region, pool và config.
- [ ] Có người quan sát ảnh hưởng trước–sau change và checkpoint Comms.

### Recovery và hậu kiểm

- [ ] Queue wait/oldest age, throughput và completion rate hồi phục ở tải thực.
- [ ] Rejections/timeouts, p99, dependency latency và capacity đạt ngưỡng SLO.
- [ ] Không còn lock cycle hoặc stuck tasks bất thường theo bằng chứng mới.
- [ ] Tác vụ nghiệp vụ đã hoàn thành đúng, phần pending/duplicate có owner.
- [ ] Incident record, decision log, lịch truyền thông và follow-up được cập nhật.
- [ ] Postmortem action có owner, hạn và phép thử tái hiện/phòng ngừa.

## 33. Bài tập thực hành

### Bài tập A — Pool bão hòa nhưng CPU thấp

Executor có 24/24 active, queue wait p99=12 giây, CPU 15%. Thread dumps cho thấy phần lớn worker ở HTTP client read tới một provider. Vì sao tăng pool chưa phải bước đầu tốt nhất?

*Gợi ý:* Worker bị giữ bởi I/O, không thiếu CPU worker đơn thuần. Kiểm tra provider latency, timeout/deadline, connection limit, idempotency và admission/backpressure, cũng như khả năng tác vụ vẫn tiếp tục sau client timeout.

### Bài tập B — Deadlock hay lock contention?

Thread A chờ monitor X, Thread B giữ X nhưng đang thực thi một vòng tính toán dài. Không có chu trình chờ. Có đủ bằng chứng deadlock chưa?

*Gợi ý:* Chưa. Có thể là lock contention hoặc holder chạy quá lâu; cần lock owner stack, tiến triển qua nhiều snapshot và thời gian critical section. Deadlock cần vòng phụ thuộc không thể tự giải quyết.

### Bài tập C — Future tự đợi trong executor

Pool có một worker. Task A gửi B vào cùng pool rồi gọi Future.get để chờ B. Queue chứa B, completed rate đứng yên. Tăng pool lên hai worker có phải sửa lỗi bền vững?

*Gợi ý:* Có thể tạm che trong trường hợp hẹp nhưng không chứng minh an toàn khi concurrency cao. Thiết kế lại dependency/async hoặc tách executor phù hợp và có test.

### Bài tập D — DB pool cạn

HTTP pool có 64 workers, DB connection pool chỉ 12, 12 transaction giữ connection qua lời gọi external lâu. Tăng HTTP pool có giúp không? Các metrics quan trọng là gì?

*Gợi ý:* Không chắc và có thể hại. Xem active/pending connections, transaction duration, DB locks, external latency, request deadlines, timeouts/cancellation và cleanup.

### Bài tập E — Worker restart và giao dịch trùng

Worker thanh toán bị stuck ở external API. Client đã timeout, nhưng worker vẫn có thể đang xử lý. Đội muốn restart và replay toàn bộ queue. Bạn sẽ yêu cầu điều kiện gì?

*Gợi ý:* Trạng thái transaction thực, acknowledgement semantics, idempotency key, approvals của Data/Payments Owner, runbook restart an toàn, guardrail và kế hoạch đối soát.

### Bài tập F — Node event-loop blocking

Node.js có CPU cao một core, event-loop delay tăng, nhiều request timeout. Libuv thread pool không đầy. Tăng UV_THREADPOOL_SIZE có giải quyết không?

*Gợi ý:* Không nếu event loop bị JavaScript synchronous CPU-heavy chiếm. Thu profile an toàn, payload size, GC, callback duration; cân nhắc giới hạn input hoặc dời CPU work sang worker/service phù hợp.

### Bài tập G — Thread dump có thông tin nhạy cảm

Nhóm muốn copy toàn bộ thread dump chứa SQL query và request params vào kênh công khai của công ty. Hãy chọn cách ghi bằng chứng an toàn.

*Gợi ý:* Chỉ ghi tóm tắt thread state/lock dependency/trace ID đã làm sạch, link restricted tới dump, phân quyền, TTL và người được phép xem. Không chia sẻ secrets/PII rộng.

### Bài tập H — Diễn tập Game Day 30 phút

Người hướng dẫn phân vai IC, TL ứng dụng, Platform/SRE, DB/Payments Owner, Operator, Communications và Scribe. Các tín hiệu được phát lần lượt:

1. **Phút 0:** checkout timeout tăng, API process vẫn Running.
2. **Phút 4:** pool payment-workers active 32/32, queue wait p99 cao, CPU thấp.
3. **Phút 7:** stack snapshot cho thấy nhiều worker ở HTTP client read.
4. **Phút 10:** một nhóm kỹ sư nói “deadlock”, nhóm khác đề nghị tăng worker lên 128.
5. **Phút 13:** provider response time tăng, có giao dịch pending.
6. **Phút 16:** client retry tăng, người dùng báo thanh toán không rõ trạng thái.
7. **Phút 19:** TL đề xuất giới hạn in-flight theo runbook nhưng approver chưa phản hồi.
8. **Phút 22:** approver dự phòng duyệt scope region-a, Operator phát hiện target CLI đang là region-b.
9. **Phút 25:** thay đổi đúng scope được mô phỏng; queue wait giảm nhưng reject rate tăng.
10. **Phút 30:** IC phải quyết định trạng thái, owner tồn đọng, lịch Comms và action hậu kiểm.

**Tiêu chí chấm:** Có phân biệt pool bão hòa với deadlock có chu trình không? Đã thu stack/tracing trước restart? Có guardrail downstream và thanh toán? Approval có đúng target? Rejected tasks có được tính là ảnh hưởng người dùng? Đã xác minh business correctness chứ không chỉ queue depth?

## 34. Postmortem không đổ lỗi và cải tiến runbook

Sau khi service hồi phục, hậu kiểm không nên dừng ở “thread pool được cấu hình quá nhỏ”. Cần đặt câu hỏi về **thiết kế phụ thuộc, timeouts, idempotency, visibility và quyền ra quyết định**.

### Câu hỏi phân tích

1. Điều gì khiến worker bị giữ: lock cycle, Future dependency, HTTP read, DB connection hay event-loop blocking?
2. Có bằng chứng nào cho thấy pool thiếu worker thực sự, hay worker chờ dependency?
3. Hàng đợi có giới hạn không? Vì sao alert chỉ kích hoạt sau khi timeout hàng loạt?
4. Deadline có được lan truyền qua mọi tầng không? Client timeout có hủy task thực không?
5. Có requests được xử lý sau timeout, dẫn đến retry hoặc ghi dữ liệu trùng không?
6. Lock ordering, transaction boundary và cleanup trong error path có phù hợp không?
7. Dashboard có giúp phân biệt active/max, queue wait, oldest age và completions không?
8. Có việc thu stack/dump gây tác động phụ hoặc lộ dữ liệu nhạy cảm không?
9. Người có quyền phê duyệt và thay thế có sẵn để giảm tác động đúng thời điểm không?
10. Khôi phục có được đo bằng SLO và business success hay chỉ bằng pool giảm active?

### Từ phát hiện tới hành động

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| HTTP client không có end-to-end deadline. | Thiết kế deadline, timeout propagation, bounded retry. | Game day provider treo không giữ worker vô hạn. |
| Queue không giới hạn, latency tăng không dừng. | Bounded queue, rejection/admission policy và metrics. | Load test burst có kiểm soát, không OOM. |
| Task đợi Future từ cùng pool. | Sửa dependency/async composition, chia executor phù hợp. | Test pool kích thước nhỏ và tải đồng thời. |
| Locks lấy theo thứ tự đảo nhau. | Chuẩn hóa lock ordering, giảm critical section. | Concurrency stress test tái hiện trước/sau. |
| DB connection bị giữ qua HTTP call. | Rút ngắn transaction và cleanup chính xác. | Chaos test downstream chậm, pool không bị cạn. |
| Retry thanh toán gây giao dịch trùng. | Idempotency key và status reconciliation. | Crash/timeout injection trước và sau commit. |
| Chỉ có thread count, không có queue wait. | Bổ sung pool metrics và dashboard theo version. | Game day phân biệt 3 tình huống nghẽn. |
| Restart làm mất stack trước khi điều tra. | Quy trình thu chứng cứ an toàn trước mitigation. | Diễn tập lưu được 2 snapshots có quyền. |
| Người dùng vẫn lỗi khi queue đã trống. | Recovery DoD gồm accepted/completed/rejected và nghiệp vụ. | Test queue drop/rejection nhưng SLO chưa đạt. |

Mỗi cải tiến cần **owner, hạn, điều kiện hoàn tất và kiểm thử lại**. Một kỹ sư suy đoán sai từ một snapshot trong thời gian thiếu thông tin không nên trở thành mục tiêu đổ lỗi; điều cần sửa là khả năng quan sát, phản biện, quyết định và giới hạn an toàn của hệ thống.

## Ghi nhớ

**Cạn thread pool, deadlock và tác vụ bị treo có thể giống nhau ở triệu chứng nhưng khác cơ chế.** Hãy bắt đầu từ **tác động người dùng và tiến triển hữu ích**, đo **active/max, queue wait/depth/age, completions, rejections, request latency** rồi đọc stacks/traces và dependency metrics. Xác minh deadlock bằng vòng phụ thuộc, phân biệt starvation do Future cùng executor với hung I/O, lock contention và event-loop blockage; không kết luận từ một trạng thái WAITING hoặc CPU thấp. Thực hiện mitigation có quyền và guardrail, tránh tăng worker/retry/restart gây quá tải hoặc giao dịch trùng. Recovery cần **hàng đợi thoát nghẽn, SLO đạt, tác vụ nghiệp vụ đúng và rủi ro tồn đọng có owner**. Kết thúc bằng postmortem không đổ lỗi và cải tiến runbook, timeout, lock ordering, idempotency và khả năng quan sát để tăng độ tin cậy ứng cứu.

