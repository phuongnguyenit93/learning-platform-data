# Tiến trình còn tồn tại không chứng minh ứng dụng còn xử lý được công việc

Một process xuất hiện trong danh sách tiến trình chỉ chứng minh hệ điều hành chưa ghi nhận nó kết thúc. Điều đó không chứng minh ứng dụng vẫn nhận request, hoàn tất job, trả kết quả đúng hạn hoặc duy trì được trạng thái nhất quán. Process có thể còn sống nhưng tất cả worker đang deadlock; event loop bị chặn; queue tăng liên tục; thread pool cạn; hoặc một dependency khiến mọi operation mắc kẹt.

Cần phân biệt **process existence**, **liveness**, **readiness**, **responsiveness** và **progress**. Đây là những khía cạnh liên quan nhưng không đồng nghĩa. Một process có thể còn tồn tại nhưng không còn tiến triển; có thể vẫn tiến triển ở background nhưng tạm thời chưa sẵn sàng nhận traffic; hoặc vẫn phản hồi health check trong khi công việc nghiệp vụ thực tế đã ngừng hoàn tất.

Quan sát đúng cần kết hợp trạng thái process với bằng chứng ứng dụng đang tạo ra tiến triển có ý nghĩa: request/job được hoàn tất, queue được tiêu thụ, checkpoint được cập nhật, operation đạt kết quả hoặc deadline được đáp ứng. Heartbeat và health probe hữu ích nhưng có thể tạo false positive nếu chỉ kiểm tra một thread phụ vẫn hoạt động. Khi phát hiện bị kẹt, hành động phục hồi cũng cần an toàn: restart có thể giải phóng tài nguyên nhưng có thể làm mất buffer, tạo duplicate side effect hoặc lặp lại một lỗi cấu hình.

Bài học thuộc chương **Ngộ nhận thường gặp** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là hiểu vì sao tiến trình còn tồn tại chưa đủ để kết luận ứng dụng còn xử lý được công việc, và cách xác minh liveness bằng tín hiệu tiến triển thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt process existence, liveness, readiness, responsiveness và useful progress.
2. Giải thích vì sao process còn chạy nhưng ứng dụng có thể bị treo hoặc mất khả năng phục vụ.
3. Nhận diện deadlock, livelock, starvation, event-loop stall và queue backlog.
4. Chọn progress signal phù hợp với request, job, worker và background task.
5. Hiểu giới hạn của heartbeat, health endpoint và process-level monitoring.
6. Thiết kế liveness, readiness và startup probe với timeout và failure threshold hợp lý.
7. Phân biệt lỗi nội bộ với dependency failure và partial failure.
8. Dùng metrics, logs, traces, thread/worker state và queue age để chẩn đoán.
9. Thiết kế watchdog và supervisor để phát hiện tình trạng không tiến triển.
10. Phục hồi an toàn bằng drain, cancellation, checkpoint, idempotency và fencing.
11. Tránh restart loop và false positive/false negative trong health monitoring.
12. Kiểm thử ứng dụng bị kẹt dù process vẫn tồn tại.

## 1. Process còn tồn tại chứng minh điều gì?

Process là một thực thể được hệ điều hành quản lý. Nó có process identifier, address space, resource handle và trạng thái thực thi. Process có thể đang chạy, đang chờ, đang ngủ, bị stop hoặc đang ở trạng thái kết thúc chưa được thu dọn, tùy hệ điều hành.

Việc process còn được liệt kê thường chỉ cho biết process chưa kết thúc theo góc nhìn của hệ điều hành. Nó không tự xác nhận logic ứng dụng đang hoạt động đúng.

### 1.1. Process state khác application health

Một process có thể:
- Đang chạy CPU liên tục trong một vòng lặp vô ích.
- Đang ngủ chờ timer bình thường.
- Bị block khi chờ I/O không có deadline.
- Deadlock trên một nhóm lock.
- Có thread chính sống nhưng worker pool đã dừng.
- Vẫn trả lời một endpoint health đơn giản nhưng request nghiệp vụ không hoàn tất.
- Chỉ còn một phần subsystem hoạt động sau khi dependency bị lỗi.

Ngược lại, process không dùng CPU trong một khoảng thời gian không nhất thiết bị treo. Nó có thể đang idle hợp lệ vì không có công việc, hoặc đang chờ event bên ngoài.

### 1.2. PID và heartbeat hệ điều hành

PID hoặc process handle giúp nhận diện process và theo dõi lifecycle. Một supervisor có thể thấy PID vẫn tồn tại, nhưng không biết:
- Worker có đang lấy task không?
- Request có hoàn tất không?
- Queue có đang giảm không?
- Transaction có commit không?
- Event loop có xử lý callback không?
- Kết quả có được trả về đúng hạn không?

PID là bằng chứng về process lifecycle, không phải bằng chứng về tiến triển nghiệp vụ.

### 1.3. CPU utilization cũng không đủ

CPU cao có thể là tiến triển thật, nhưng cũng có thể là livelock, retry loop hoặc spin loop. CPU thấp có thể là idle hợp lệ, hoặc mọi worker đang chờ một lock/dependency.

Do đó, CPU usage chỉ là tín hiệu hỗ trợ. Cần ghép nó với completion rate, queue age, in-flight duration và kết quả operation.

## 2. Phân biệt alive, live, ready và progressing

Các từ này thường bị dùng lẫn nhau, nhưng mỗi từ mô tả một thuộc tính khác.

### 2.1. Alive / process exists

Process chưa kết thúc. Đây là trạng thái ở tầng hệ điều hành. Nó không nói gì về khả năng xử lý request hoặc công việc.

### 2.2. Liveness

Liveness mô tả liệu thành phần có còn khả năng tiếp tục hoạt động và tự tiến triển hay không. Một thành phần mất liveness có thể bị kẹt vĩnh viễn hoặc không còn thực hiện được vòng xử lý cần thiết.

Liveness check cần quan sát điều kiện có ý nghĩa với hoạt động nội bộ, chẳng hạn worker loop còn tiến triển, event loop còn xử lý tick hoặc một operation kiểm tra nội bộ hoàn thành trong deadline.

### 2.3. Readiness

Readiness mô tả liệu instance có sẵn sàng nhận thêm công việc tại thời điểm hiện tại không. Process có thể live nhưng chưa ready vì:
- Đang warmup.
- Chưa nạp xong dữ liệu hoặc module.
- Đang drain để shutdown.
- Dependency bắt buộc chưa sẵn sàng.
- Đã đạt giới hạn capacity và cần backpressure.
- Đang chuyển generation hoặc phục hồi state.

Readiness false thường có nghĩa traffic nên được rút khỏi instance hoặc công việc mới không nên được giao tới nó. Điều đó không nhất thiết có nghĩa cần restart.

### 2.4. Responsiveness

Responsiveness là khả năng phản hồi một yêu cầu trong thời gian phù hợp. Một endpoint health có thể trả lời nhanh trong khi đường xử lý chính bị kẹt nếu endpoint đó chạy trên thread hoặc subsystem riêng.

Cần đo responsiveness của đường đi đại diện cho công việc thật, không chỉ khả năng trả về một chuỗi “OK”.

### 2.5. Progress

Progress là bằng chứng một operation hoặc hệ thống đang tiến gần tới trạng thái hoàn tất. Ví dụ:
- Số job hoàn tất tăng.
- Offset hoặc checkpoint tiến lên.
- Queue oldest age không tăng vô hạn.
- In-flight request được hoàn tất hoặc bị kết thúc theo deadline.
- Một workflow chuyển qua các phase hợp lệ.
- Consumer nhận và xử lý message.
- Một batch tạo ra output đã commit.

Progress phải được định nghĩa theo semantics của workload. Một service không có traffic có thể không có completion mới nhưng vẫn healthy; một batch worker có input thì phải cho thấy công việc đang tiến triển.

### 2.6. Bảng phân biệt

| Thuộc tính | Câu hỏi | Bằng chứng điển hình |
| --- | --- | --- |
| Process exists | Process đã kết thúc chưa? | PID/handle và process state. |
| Liveness | Thành phần còn có thể tiếp tục tiến triển không? | Internal loop/worker progress, watchdog state. |
| Readiness | Có nên giao thêm công việc lúc này không? | Startup complete, dependency/capacity policy, drain state. |
| Responsiveness | Có phản hồi trong deadline không? | Probe hoặc request latency. |
| Progress | Công việc có thực sự tiến gần hoàn tất không? | Completion, checkpoint, queue age, committed result. |

Các trạng thái này cần được đánh giá riêng. Một process có thể còn live nhưng chưa ready để nhận traffic; readiness false có thể chỉ cần rút traffic trong lúc dependency phục hồi, còn liveness failure có thể cần recovery.

```mermaid
flowchart TD
    P["Process còn tồn tại"] --> L["Kiểm tra liveness và progress nội bộ"]
    P --> R["Kiểm tra readiness theo capability"]
    L -->|"Tiến triển bình thường"| A["Tiếp tục hoạt động"]
    L -->|"Bị kẹt"| D["Thu diagnostics và phục hồi"]
    R -->|"Sẵn sàng"| T["Nhận công việc mới"]
    R -->|"Chưa sẵn sàng"| Q["Rút traffic hoặc ngừng dispatch"]
```

## 3. Những cách process còn sống nhưng ứng dụng không tiến triển

Có nhiều kiểu failure khiến process tồn tại nhưng công việc không được hoàn tất.

### 3.1. Deadlock

Deadlock xảy ra khi các hoạt động chờ lẫn nhau theo một chu trình không thể tự giải quyết. Ví dụ:
- Worker A giữ lock L1 và chờ L2.
- Worker B giữ L2 và chờ L1.
- Cả hai không thể tiếp tục.

Process vẫn tồn tại. CPU có thể gần như bằng không. Health endpoint chạy trên thread riêng vẫn có thể trả lời, trong khi worker pool bị deadlock hoàn toàn.

### 3.2. Livelock

Livelock xảy ra khi các thành phần vẫn hoạt động và thay đổi trạng thái nhưng không tạo ra tiến triển hữu ích. Ví dụ hai worker liên tục nhường lock cho nhau, retry đồng thời hoặc lặp một bước điều chỉnh mà không hoàn tất operation.

CPU có thể cao, log có thể liên tục xuất hiện, nhưng completion rate bằng không hoặc rất thấp.

### 3.3. Starvation

Starvation xảy ra khi một task hoặc nhóm task không được cấp tài nguyên cần thiết vì task khác liên tục chiếm ưu tiên hoặc tài nguyên. Process vẫn xử lý một số công việc, nhưng một phần workload không tiến triển.

Ví dụ:
- Task ưu tiên thấp không bao giờ được scheduler chọn.
- Một tenant chiếm hết worker.
- Một lock bị giữ quá lâu.
- Hàng đợi FIFO bị chặn bởi một task không thể hoàn tất.

### 3.4. Event loop bị chặn

Một event loop có thể ngừng xử lý callback nếu một operation blocking chiếm thread điều phối. Process vẫn sống và có thể có background thread hoạt động, nhưng timer, network callback hoặc request mới không được xử lý.

Dấu hiệu có thể gồm event loop lag tăng, timer trễ, callback queue tăng và request timeout.

### 3.5. Thread/worker pool exhaustion

Nếu mọi worker đều bận chờ một dependency hoặc giữ tài nguyên, task mới không có worker để chạy. Process vẫn sống, listener có thể vẫn accept connection, nhưng queue tăng và latency kéo dài.

Một pool có thread count cố định có thể trông “đủ worker” trong dashboard dù không worker nào thực sự hoàn tất task.

### 3.6. Queue backlog không giảm

Producer có thể tiếp tục enqueue trong khi consumer bị kẹt hoặc service rate thấp hơn arrival rate. Queue depth tăng dần, oldest item age vượt deadline và công việc ngày càng cũ.

Chỉ xem queue depth tại một thời điểm có thể gây hiểu lầm; cần xem xu hướng, enqueue/dequeue/completion rate và tuổi item lâu nhất.

### 3.7. Blocking I/O hoặc dependency stall

Một operation có thể chờ network, disk, database, lock hoặc remote service mà không có timeout. Process vẫn sống nhưng worker bị chiếm dụng.

Nếu mọi worker chờ cùng dependency, ứng dụng có thể mất khả năng phục vụ dù dependency chỉ chậm chứ chưa hoàn toàn down.

### 3.8. Partial failure

Một phần ứng dụng có thể hoạt động trong khi phần khác hỏng:
- Health endpoint vẫn chạy nhưng worker subsystem chết.
- Một region hoặc tenant bị ảnh hưởng.
- Consumer dừng nhưng producer vẫn nhận message.
- Logging hoạt động nhưng business transaction không commit.
- Một thread pool khỏe trong khi pool khác cạn.

Health tổng thể cần phản ánh capability quan trọng và phạm vi ảnh hưởng, không chỉ một thread còn trả lời.

## 4. Định nghĩa progress theo loại công việc

Không có một metric progress chung phù hợp mọi ứng dụng. Cần xác định đơn vị công việc, điểm bắt đầu, điểm hoàn tất và điều kiện nào được coi là thành công.

### 4.1. Request/response service

Tín hiệu có thể gồm:
- Request accepted.
- Request completed thành công hoặc thất bại có kiểm soát.
- In-flight request count và age.
- Latency theo endpoint/operation.
- Timeout và rejected request.
- Completion rate so với arrival rate.

Một request bị trả lỗi nhanh vẫn là một response, nhưng không nhất thiết là business success. Cần phân biệt completed, failed, cancelled và timed out.

### 4.2. Background worker

Tín hiệu có thể gồm:
- Job fetched.
- Job started.
- Job completed/failed/retried.
- Processing duration.
- Oldest queued job age.
- Checkpoint/offset.
- Worker active/idle/blocked state.
- Lease hoặc ownership renewal.

Worker count không phải progress. Cần biết worker có hoàn tất task hoặc di chuyển checkpoint không.

### 4.3. Batch processing

Với batch, có thể theo dõi:
- Records discovered.
- Records processed.
- Records committed.
- Last completed partition.
- Checkpoint sequence.
- Rate theo record/byte.
- Estimated remaining work nếu input size đáng tin.

Một bộ đếm “processed” tăng trước commit có thể báo progress giả nếu dữ liệu chưa được lưu hoặc transaction liên tục rollback.

### 4.4. Streaming và message consumer

Tín hiệu phù hợp:
- Consumer lag.
- Last offset/sequence committed.
- Message receive/ack rate.
- Oldest unacknowledged message age.
- Retry/redelivery rate.
- Partition ownership và rebalance state.

Offset đã đọc không đồng nghĩa offset đã xử lý và commit. Cần phân biệt read position, processed position và committed position.

### 4.5. Workflow nhiều bước

Workflow có thể có state machine và phase:
- Accepted.
- Validated.
- Waiting dependency.
- Executing.
- Persisting.
- Committed.
- Completed.

Progress có thể là chuyển phase, nhưng phase không được cập nhật nếu công việc bên trong không thực sự hoàn thành. Cần timeout theo từng phase và invariant xác định phase hợp lệ.

### 4.6. Hệ thống idle

Không có completion mới không đồng nghĩa mất liveness nếu không có công việc. Trong thời gian idle, có thể kiểm tra:
- Event loop xử lý timer/heartbeat nội bộ.
- Listener accept/health path theo policy.
- Scheduler tick.
- Worker có thể lấy một synthetic task an toàn.
- Dependency connection được kiểm tra ở mức phù hợp.

Không tạo workload giả có side effect chỉ để chứng minh hệ thống còn sống.

## 5. Heartbeat và giới hạn của nó

Heartbeat là tín hiệu định kỳ cho biết một thành phần hoặc process đã phát ra một thông điệp sống.

### 5.1. Heartbeat process-level

Một thread timer có thể định kỳ ghi timestamp hoặc gửi heartbeat ra ngoài. Điều này chứng minh thread heartbeat còn chạy và có thể gửi tín hiệu. Nó không chứng minh worker hoặc event loop chính còn tiến triển.

Ví dụ, health thread vẫn gửi heartbeat mỗi giây trong khi tất cả worker đang deadlock.

### 5.2. Heartbeat worker-level

Mỗi worker có thể phát heartbeat khi:
- Bắt đầu task.
- Hoàn thành task.
- Đang xử lý một phase.
- Gia hạn lease.
- Checkpoint tiến lên.

Heartbeat gắn với worker state có ý nghĩa hơn heartbeat process-level, nhưng vẫn cần phân biệt “đang hoạt động” với “đang hoàn tất”.

### 5.3. Progress heartbeat

Progress heartbeat nên mang thông tin có thể kiểm tra:
- Worker/job identity.
- Operation ID.
- Phase.
- Last progress sequence.
- Last completed unit.
- Current item age.
- Deadline hoặc lease expiry.

Sequence hoặc checkpoint cần tăng theo công việc đã commit, không tăng chỉ vì timer phát tín hiệu.

### 5.4. Heartbeat có thể stale hoặc duplicate

Một heartbeat có thể:
- Đến trễ do network.
- Được gửi lại.
- Đến sai thứ tự.
- Được phát bởi process cũ sau khi leader mới đã được bầu.
- Còn mới dù task đã kẹt.
- Mất dù worker vẫn xử lý bình thường.

Cần timestamp, sequence/generation và ownership token để diễn giải đúng. Không chỉ dựa vào “đã nhận heartbeat gần đây”.

### 5.5. Heartbeat không thay thế completion signal

Một worker có thể liên tục cập nhật “still working” nhưng không hoàn tất một task trong nhiều giờ. Cần deadline hoặc progress invariant: ví dụ phase phải đổi trong thời gian giới hạn, offset phải tiến lên, hoặc task phải hoàn tất trước SLA.

## 6. Liveness, readiness và startup checks

Health check cần có mục đích rõ ràng. Nếu dùng một endpoint duy nhất cho mọi quyết định, hệ thống có thể restart nhầm hoặc tiếp tục gửi traffic vào instance không xử lý được việc.

### 6.1. Liveness check

Liveness check nhằm xác định process/component có bị kẹt đến mức cần phục hồi hay không. Nó có thể kiểm tra:
- Main event loop còn xử lý tick.
- Worker supervisor còn quản lý worker.
- Critical internal subsystem còn đáp ứng.
- Progress watchdog không vượt quá deadline không giải thích được.

Liveness check nên tránh phụ thuộc vào một remote dependency có thể đang lỗi diện rộng. Nếu database tạm thời down mà process vẫn hoạt động và có thể recover, restart tất cả instance liên tục có thể làm tình hình xấu hơn.

### 6.2. Readiness check

Readiness check trả lời instance có nên nhận thêm công việc không. Nó có thể xem:
- Startup initialization hoàn tất.
- Config hợp lệ và active.
- Required resource đã sẵn sàng.
- Instance chưa vào drain/shutdown.
- Capacity còn đủ theo policy.
- Subsystem cần cho request loại đó hoạt động.

Readiness có thể khác nhau theo capability. Một service có thể sẵn sàng đọc nhưng không sẵn sàng ghi, hoặc phục vụ một số endpoint nhưng không phục vụ endpoint phụ thuộc vào dependency đang lỗi.

### 6.3. Startup check

Startup check cho phép thời gian khởi tạo riêng:
- Load module/plugin.
- Migrate hoặc validate state.
- Warmup/JIT.
- Kết nối dependency.
- Khôi phục checkpoint.
- Nạp cache bắt buộc.

Nếu liveness bắt đầu quá sớm, một startup hợp lệ nhưng dài có thể bị restart liên tục.

### 6.4. Phân biệt ba loại probe

| Probe | Mục tiêu | Hành động thường gặp khi fail |
| --- | --- | --- |
| Startup | Xác định khởi tạo đã hoàn tất chưa. | Chưa đưa vào traffic; cho startup budget. |
| Readiness | Xác định có nên giao thêm việc không. | Rút traffic hoặc ngừng dispatch. |
| Liveness | Phát hiện trạng thái không thể tự tiến triển. | Restart hoặc thực hiện recovery policy. |

### 6.5. Deep health check và dependency

Kiểm tra dependency quá sâu trên mỗi probe có thể tạo tải và làm health check fail hàng loạt khi một dependency chậm. Cần phân biệt:
- Dependency bắt buộc để instance thực hiện mọi công việc.
- Dependency chỉ cần cho một capability.
- Dependency tạm thời lỗi nhưng request có thể retry/degrade.
- Dependency đã mất khiến state không thể tiến triển.

Không phải mọi dependency error đều là lý do restart process. Readiness hoặc capability-specific status thường phù hợp hơn.

## 7. Thiết kế probe có ý nghĩa

Một probe tốt phải phản ánh capability cần kiểm tra, có deadline rõ và không tạo side effect nguy hiểm.

### 7.1. Kiểm tra đường xử lý đại diện

Thay vì chỉ trả “OK” từ một thread riêng, có thể kiểm tra:
- Main event loop đã xử lý tick gần đây.
- Worker supervisor nhận và hoàn tất synthetic task nội bộ.
- Một operation read-only đi qua queue/worker path.
- Checkpoint của workload thực tế còn tiến triển khi có input.

Synthetic task phải an toàn, giới hạn chi phí và không ghi dữ liệu nghiệp vụ.

### 7.2. Timeout và failure threshold

Probe cần:
- Timeout ngắn hơn deadline của hệ thống giám sát.
- Một số lần fail liên tiếp trước khi hành động.
- Success threshold hoặc recovery condition.
- Jitter để tránh mọi instance probe cùng lúc.
- Khoảng thời gian đủ để tránh false alarm do GC pause hoặc scheduling delay bình thường.

Giá trị cụ thể phụ thuộc latency baseline, startup time và failure model.

### 7.3. Hysteresis và flapping

Nếu readiness liên tục đổi true/false quanh một ngưỡng, load balancer có thể liên tục thêm/bớt instance. Dùng hysteresis, failure window, minimum stable period hoặc backoff để tránh flapping.

### 7.4. Probe không nên phụ thuộc chính nó

Nếu health endpoint dùng cùng worker pool đang bị kiểm tra, nó có thể không được chạy khi pool cạn. Nếu health endpoint chạy trên thread độc lập, nó có thể báo healthy dù pool bị kẹt.

Một thiết kế cân bằng có thể có:
- Process-level endpoint để xác nhận process responsive.
- Worker/event-loop progress signal.
- Readiness theo capability.
- End-to-end synthetic check chạy ở tần suất thấp.

### 7.5. Bảo mật health endpoint

Health endpoint không nên tiết lộ stack trace, secret, internal topology hoặc dữ liệu nhạy cảm. Endpoint chi tiết có thể cần authentication hoặc chỉ expose trên network quản trị.

## 8. Watchdog và progress deadline

Watchdog là thành phần theo dõi một điều kiện hoặc deadline và kích hoạt hành động khi không thấy tiến triển cần thiết.

### 8.1. Watchdog theo phase

Một operation có thể có deadline riêng:
- Request phải rời admission queue trong thời gian X.
- Job phải bắt đầu trong thời gian Y.
- Phase xử lý không được vượt Z nếu không có heartbeat tiến triển hợp lệ.
- Commit phải hoàn tất trong deadline.
- Lease phải được gia hạn trước khi hết hạn.

Một deadline tổng không thay thế deadline từng phase. Nếu operation bị kẹt ở phase nào, cần biết phase đó và thời gian đã trôi qua.

### 8.2. Progress token

Có thể lưu:
- Monotonic sequence.
- Last completed unit.
- Last committed offset.
- State transition version.
- Last successful operation ID.
- Progress timestamp từ monotonic clock.

Token nên chỉ thay đổi khi invariant tiến triển đạt được. Nếu chỉ cập nhật timestamp bằng timer, watchdog có thể không phát hiện stuck worker.

### 8.3. Watchdog cần phân biệt idle và stuck

Nếu không có task, worker không cần tăng completion count. Watchdog cần biết có work available hay không:
- Có input và oldest age tăng: nghi stuck/backlog.
- Không có input: idle có thể là trạng thái bình thường.
- Có in-flight task vượt deadline: kiểm tra phase.
- Task chờ dependency có timeout và retry policy: trạng thái waiting có thể hợp lệ trong giới hạn.

### 8.4. Hành động của watchdog

Tùy mức độ:
1. Ghi diagnostic snapshot.
2. Đánh dấu capability not-ready.
3. Hủy task quá deadline nếu an toàn.
4. Requeue hoặc checkpoint.
5. Restart một worker.
6. Restart subsystem hoặc process.
7. Escalate cho operator nếu recovery không an toàn.

Không nên nhảy thẳng tới restart process khi có thể cô lập worker bị kẹt.

## 9. Supervisor, restart policy và restart loop

Supervisor quản lý lifecycle của process hoặc worker. Nó có thể khởi động lại thành phần kết thúc bất thường, nhưng cần biết khi nào restart có ích.

### 9.1. Restart phục hồi được gì?

Restart có thể:
- Giải phóng lock/resource bị giữ bởi process.
- Xóa state chỉ tồn tại trong memory.
- Tạo thread pool/event loop mới.
- Kết nối lại dependency.
- Nạp config hoặc module từ đầu.

Nhưng restart không tự sửa:
- Config sai.
- Dependency đang down.
- Data corruption.
- Queue poison message.
- Capacity thiếu.
- Bug tái diễn ở mọi lần startup.

### 9.2. Restart loop

Nếu process fail lặp lại, supervisor có thể liên tục restart và tạo tải lên dependency hoặc làm mất khả năng điều tra.

Cần:
- Exponential backoff có giới hạn.
- Jitter.
- Restart budget/window.
- Circuit breaker hoặc disable rollout khi crash rate cao.
- Giữ crash diagnostics.
- Escalate sau số lần vượt ngưỡng.

### 9.3. Liveness fail không luôn đồng nghĩa process phải restart

Nếu một worker kẹt, supervisor có thể restart worker đó. Nếu readiness fail do dependency bên ngoài, instance có thể tạm ngừng nhận traffic và chờ dependency phục hồi. Nếu process mất liveness thực sự, restart có thể là hành động phù hợp.

Policy cần phân biệt cause và recovery scope.

### 9.4. Graceful restart

Trước restart có thể:
- Rút traffic.
- Ngừng nhận job.
- Drain operation.
- Flush/commit state.
- Release lease.
- Đóng resource.
- Khởi động generation mới.

Nếu deadline hết, cần recovery logic để xử lý task uncertain hoặc state dở dang.

## 10. Dependency failure và partial availability

Một ứng dụng thường phụ thuộc nhiều thành phần. Một dependency lỗi không nhất thiết làm toàn bộ process mất liveness.

### 10.1. Dependency chậm

Dependency chậm có thể chiếm hết connection pool hoặc worker. Cần timeout, concurrency limit, bulkhead, circuit breaker và backpressure để tránh lan truyền.

### 10.2. Dependency không sẵn sàng

Nếu dependency bắt buộc cho một capability, instance có thể readiness false cho capability đó. Nếu chỉ một feature phụ thuộc, có thể degrade feature thay vì đánh dấu toàn process unhealthy.

### 10.3. Retry amplification

Retry không giới hạn có thể khiến dependency yếu hơn, queue lớn hơn và process tiêu thụ tài nguyên cao hơn. Retry cần:
- Deadline tổng.
- Backoff và jitter.
- Retry budget.
- Phân biệt transient/permanent error.
- Idempotency cho operation có side effect.

### 10.4. Bulkhead và isolation

Tách worker pool hoặc connection pool theo dependency/capability giúp một dependency chậm không chiếm hết tài nguyên của toàn ứng dụng.

### 10.5. Health theo capability

Một service có thể có capability:
- Read metadata.
- Write records.
- Generate reports.
- Consume messages.
- Serve static content.

Nếu một dependency làm hỏng write path nhưng read path còn tốt, readiness theo capability có thể cung cấp thông tin chính xác hơn một trạng thái healthy/unhealthy duy nhất.

## 11. Dấu hiệu quan sát để phát hiện không tiến triển

Để phát hiện process còn sống nhưng công việc không chạy, cần ghép nhiều tín hiệu.

### 11.1. Completion và throughput

Theo dõi:
- Completed request/job rate.
- Successful commit rate.
- Consumer ack/commit rate.
- Completed units per second.
- Error/cancel/retry rate.

Throughput bằng zero chỉ đáng nghi khi có work available hoặc đang có operation phải hoàn tất.

### 11.2. Queue và in-flight age

Theo dõi:
- Queue depth.
- Oldest queued item age.
- In-flight operation age.
- Worker busy/idle/blocked count.
- Time from enqueue to start.
- Time from start to completion.

Queue depth ổn định có thể che một số task cũ bị starvation; oldest age giúp phát hiện.

### 11.3. Event loop và scheduler

Theo dõi:
- Event loop lag.
- Timer lateness.
- Runnable thread count.
- Scheduler wait.
- Context switch.
- Worker dispatch delay.
- Callback queue length.

### 11.4. Lock và dependency

Theo dõi:
- Lock wait/hold time.
- Contention count.
- Connection pool wait.
- Dependency latency/error.
- Socket read/write wait.
- Timeout và retry.

### 11.5. Checkpoint và durable progress

Với workload quan trọng, theo dõi last committed offset/generation và age của checkpoint. Progress trước commit không đủ nếu shutdown/crash có thể làm mất thay đổi.

### 11.6. Kết hợp tín hiệu

Một pattern đáng nghi có thể là:
- Process alive.
- CPU thấp.
- Worker pool busy nhưng completion rate bằng zero.
- In-flight age tăng.
- Queue oldest age tăng.
- Lock wait tăng.

Pattern khác:
- Process alive.
- CPU cao.
- Completion rate bằng zero.
- Retry count và log lặp tăng.

Hai pattern có nguyên nhân khác nhau; cần profile/thread dump hoặc trace để xác định.

## 12. Quy trình chẩn đoán process còn sống nhưng không làm việc

Không nên restart ngay trước khi thu thập bằng chứng, trừ khi impact đòi hỏi phục hồi khẩn cấp và diagnostics có thể được thu an toàn.

### 12.1. Bước 1: xác nhận impact

- Có request/job đang chờ không?
- Operation nào bị ảnh hưởng?
- Tỷ lệ lỗi/timeout và latency ra sao?
- Một instance hay toàn bộ fleet?
- Có dữ liệu hoặc side effect đang ở trạng thái uncertain không?

### 12.2. Bước 2: xác nhận process và capability

Kiểm tra process state, uptime, restart count, listener, worker pool, event loop và subsystem cần thiết. Một process còn sống không chứng minh capability cụ thể còn hoạt động.

### 12.3. Bước 3: xác nhận có work cần tiến triển

Nếu không có input, completion rate bằng zero có thể bình thường. Kiểm tra arrival rate, queue depth, oldest age và in-flight operation trước khi đánh giá stuck.

### 12.4. Bước 4: kiểm tra progress token

So sánh sequence/checkpoint/last completed operation qua nhiều cửa sổ thời gian. Kiểm tra timestamp có được cập nhật bởi completion thật hay chỉ heartbeat timer.

### 12.5. Bước 5: thu thread/worker diagnostics

Có thể cần:
- Thread dump hoặc stack snapshot.
- Event loop lag.
- Worker state.
- Lock owner/wait graph.
- Queue contents/age.
- Connection pool status.
- Dependency traces.
- CPU/allocation profile.

Một snapshot đơn lẻ có thể không phân biệt được chờ hợp lệ với deadlock. Lấy nhiều snapshot cách nhau một khoảng phù hợp để xem stack/state có thay đổi không.

### 12.6. Bước 6: dựng timeline

Ghép thời điểm:
- Last successful completion.
- Queue age bắt đầu tăng.
- Deployment/config change.
- Dependency latency/error.
- Worker restart.
- GC pause hoặc resource pressure.
- Liveness/readiness transition.

### 12.7. Bước 7: kiểm tra giả thuyết

Ví dụ:
- Deadlock: cùng thread/worker chờ lock không đổi qua nhiều snapshot.
- Event loop stall: timer/callback lag tăng và loop không xử lý tick.
- Dependency stall: nhiều worker chờ cùng remote call/pool.
- Starvation: một nhóm task không được dispatch dù task khác vẫn hoàn tất.
- Livelock: CPU và state activity cao nhưng completion không tăng.

### 12.8. Bước 8: phục hồi và xác minh

Chọn recovery scope nhỏ nhất an toàn, sau đó xác nhận completion rate, queue age, error rate và state consistency trở lại bình thường. Không chỉ xác nhận PID mới đã xuất hiện.

## 13. Phục hồi an toàn và xử lý công việc chưa rõ kết quả

Khi worker/process bị restart, một operation có thể đã tạo side effect nhưng chưa ghi nhận completion. Đây là nguồn duplicate hoặc mất dữ liệu.

### 13.1. Idempotency

Mỗi operation quan trọng có thể gắn operation ID/idempotency key để retry không tạo side effect lặp. Cần xác định phạm vi deduplication và retention.

### 13.2. Lease và fencing token

Trong hệ thống có worker ownership, lease có thể hết hạn khi worker bị kẹt. Worker mới được cấp fencing token/generation mới. Storage hoặc downstream cần từ chối write từ token cũ để worker cũ không tiếp tục ghi sau khi đã bị thay thế.

### 13.3. Checkpoint

Checkpoint chỉ nên tiến lên sau khi phần công việc tương ứng đã đạt commit boundary. Nếu checkpoint tiến trước data commit, recovery có thể bỏ qua dữ liệu chưa được lưu.

### 13.4. Requeue và dead-letter

Task bị timeout có thể được requeue hoặc chuyển dead-letter sau số lần thử. Cần phân biệt lỗi transient, poison task và operation uncertain. Không retry vô hạn một task luôn gây crash hoặc deadlock.

### 13.5. Restart và state recovery

Sau restart:
1. Load durable state/checkpoint.
2. Xác định operation committed/pending/uncertain.
3. Reconcile với downstream theo operation ID.
4. Requeue công việc chưa hoàn tất.
5. Bỏ qua duplicate đã commit.
6. Chỉ readiness khi invariant phục hồi đạt.

### 13.6. Không restart toàn fleet cùng lúc

Restart đồng loạt có thể tạo thundering herd lên dependency, làm mất capacity và tăng retry. Dùng rollout tuần tự, jitter và capacity headroom.

## 14. Ví dụ: health endpoint vẫn trả lời nhưng worker bị deadlock

Một service có HTTP health endpoint chạy trên thread riêng và một pool gồm 12 worker để xử lý request nghiệp vụ.

### 14.1. Triệu chứng

- Process PID vẫn tồn tại.
- Health endpoint trả HTTP success.
- CPU gần idle.
- Request mới được accept nhưng timeout.
- Queue depth tăng.
- Completion rate về zero.
- Thread snapshot cho thấy worker chờ hai lock theo chu trình.

### 14.2. Vì sao health check báo sai?

Health endpoint chỉ chứng minh thread phục vụ endpoint còn chạy. Nó không đi qua worker pool và không kiểm tra tiến triển của request path.

### 14.3. Cách cải thiện

- Readiness kiểm tra worker capacity hoặc một synthetic operation an toàn qua cùng dispatch path.
- Watchdog theo dõi oldest in-flight task và completion progress khi có queue.
- Liveness kiểm tra subsystem nội bộ có thể tiến triển, không chỉ PID.
- Thu thread snapshot khi progress deadline vượt ngưỡng.
- Supervisor restart worker/process theo recovery scope và policy.

### 14.4. Xác minh sau phục hồi

Không dừng ở việc process mới có PID. Kiểm tra:
- Worker nhận và hoàn tất task.
- Queue oldest age giảm.
- Completion rate trở lại.
- Request latency/error rate phục hồi.
- Không có task duplicate hoặc state inconsistency.

## 15. Ví dụ: CPU cao nhưng không có useful progress

Một worker process sử dụng gần một core liên tục. Heartbeat timer vẫn gửi đều, nhưng số job hoàn tất không tăng.

### 15.1. Tín hiệu

- Process alive và CPU cao.
- Heartbeat timestamp mới.
- Queue depth tăng.
- Completion rate bằng zero.
- Logs lặp cùng một retry message.
- Profile cho thấy retry/backoff calculation hoặc parser loop xuất hiện liên tục.

### 15.2. Diễn giải

Process không bị treo theo nghĩa ngừng thực thi; nó đang hoạt động nhưng không tạo tiến triển hữu ích. Đây có thể là livelock, poison task hoặc retry loop.

### 15.3. Recovery

- Giới hạn retry theo deadline/budget.
- Cô lập task lỗi.
- Requeue hoặc dead-letter theo policy.
- Giữ diagnostics và operation ID.
- Xác nhận các job khác tiếp tục hoàn tất.

## 16. False positive và false negative trong health monitoring

Health monitoring có thể báo sai theo cả hai hướng.

### 16.1. False positive: healthy nhưng không healthy

Ví dụ:
- Heartbeat timer chạy nhưng worker deadlock.
- Health endpoint chạy trên thread riêng trong khi event loop bị block.
- Process trả success nhưng completion rate bằng zero.
- Probe kiểm tra dependency nông nhưng request path cần resource khác.
- Worker cập nhật timestamp nhưng không commit progress.

Cách giảm:
- Kiểm tra progress ở đúng subsystem.
- Dùng synthetic operation có semantics rõ.
- Theo dõi queue age và completion.
- Kết hợp probe với application metrics.
- Đặt deadline theo workload.

### 16.2. False negative: unhealthy nhưng vẫn hoạt động hợp lệ

Ví dụ:
- Batch job lâu không tạo checkpoint trong một phase tính toán hợp lệ.
- GC pause hoặc stop-the-world event tạm thời.
- Startup/warmup kéo dài.
- Service idle không có task.
- Dependency chậm trong một khoảng ngắn nhưng có thể retry.
- Probe timeout quá thấp so với latency bình thường.

Cách giảm:
- Dùng startup budget riêng.
- Dùng phase-aware progress deadline.
- Có grace period và failure threshold.
- Phân biệt idle với stuck.
- Dùng hysteresis và timeout dựa trên baseline.
- Không restart chỉ vì một probe fail.

### 16.3. Health state không phải boolean duy nhất

Có thể mô tả nhiều trạng thái:
- Starting.
- Ready.
- Degraded.
- Not ready.
- Stalled.
- Draining.
- Recovering.
- Failed.

Một state model rõ giúp operator biết nên rút traffic, chờ, retry, restart worker hay can thiệp thủ công.

## 17. Kiểm thử liveness và progress

Cần kiểm thử tình huống process còn tồn tại nhưng khả năng xử lý bị suy giảm.

### 17.1. Kiểm thử stuck worker

- Worker bị giữ lock hoặc chờ barrier.
- Health thread vẫn chạy.
- Queue nhận thêm task.
- Xác minh progress watchdog phát hiện.
- Xác minh readiness/liveness action đúng scope.

### 17.2. Kiểm thử event loop stall

- Đưa một blocking operation vào loop trong môi trường test.
- Theo dõi event loop lag và timer lateness.
- Xác minh probe qua loop path timeout.
- Xác minh worker khác không tạo false healthy signal.

### 17.3. Kiểm thử livelock và retry storm

- Tạo dependency trả lỗi transient/permanent.
- Xác minh retry budget và backoff.
- Theo dõi CPU, retry rate và completion.
- Xác minh poison task được cô lập.

### 17.4. Kiểm thử starvation và queue backlog

- Tạo workload ưu tiên cao liên tục.
- Kiểm tra task ưu tiên thấp có tiến triển không.
- Theo dõi oldest queue age và fairness.
- Xác minh backpressure và admission control.

### 17.5. Kiểm thử dependency failure

- Dependency chậm hoặc mất kết nối.
- Xác minh timeout/circuit breaker.
- Kiểm tra readiness theo capability.
- Xác minh process không restart toàn bộ chỉ vì dependency ngoài tạm thời lỗi nếu policy không yêu cầu.

### 17.6. Kiểm thử restart và recovery

- Restart worker khi task đang chạy.
- Mất response sau commit.
- Re-delivery task.
- Kiểm tra idempotency/fencing.
- Xác minh checkpoint và data consistency.
- Đo thời gian tới khi progress thực sự phục hồi.

### 17.7. Kiểm thử health monitoring

- Heartbeat mới nhưng progress token đứng yên.
- Probe fail ngẫu nhiên.
- Clock skew hoặc telemetry delay.
- Health backend mất kết nối.
- Restart liên tục.
- Startup kéo dài hợp lệ.
- Idle không có input.

Mục tiêu là bảo đảm monitoring phân biệt được tình trạng kẹt thật với trạng thái hợp lệ.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Process còn trong process list nghĩa là ứng dụng healthy." | Nó chỉ chứng minh process chưa kết thúc; worker và request path có thể đã kẹt. |
| "PID tồn tại là service còn phục vụ được." | PID không xác nhận listener, readiness hoặc completion. |
| "CPU thấp nghĩa là process bị treo." | Process có thể idle hoặc chờ I/O hợp lệ; cần xem có work đang chờ không. |
| "CPU cao nghĩa là đang tiến triển." | Livelock, retry loop và spin loop có thể dùng CPU mà không hoàn tất công việc. |
| "Heartbeat mới chứng minh worker hoạt động." | Heartbeat timer có thể chạy độc lập với worker bị deadlock. |
| "Health endpoint trả OK là request path khỏe." | Endpoint có thể chạy trên thread/subsystem khác với đường xử lý thật. |
| "Readiness fail thì phải restart." | Readiness thường chỉ yêu cầu ngừng giao thêm việc; instance có thể phục hồi mà không restart. |
| "Dependency down nghĩa process mất liveness." | Dependency failure có thể chỉ làm một capability not-ready hoặc degraded. |
| "Queue depth bằng zero chứng minh mọi việc đã hoàn tất." | Task có thể đang in-flight hoặc chờ commit/ack. |
| "Worker count cao chứng minh có capacity." | Worker có thể đều blocked, starved hoặc lặp vô ích. |
| "Restart thành công nghĩa sự cố đã được sửa." | PID mới chỉ xác nhận process mới; cần kiểm tra progress và consistency. |
| "Không có completion mới nghĩa hệ thống bị kẹt." | Nếu không có input hoặc workload hợp lệ đang idle, điều đó bình thường. |
| "Mọi task timeout đều có thể retry ngay." | Side effect có thể đã xảy ra; cần idempotency và xử lý kết quả uncertain. |
| "Một probe fail là đủ để restart." | Probe có thể nhiễu; cần timeout, threshold, grace period và recovery policy. |
| "Restart toàn bộ fleet là cách nhanh nhất." | Có thể gây thundering herd, mất capacity và tăng tải dependency. |

## 19. Bài tập tự kiểm tra

### Bài 1. PID còn tồn tại

Một service vẫn có PID, nhưng request timeout và completion rate bằng zero.

- PID chứng minh điều gì?
- Cần kiểm tra tín hiệu nào để xác định progress?
- Có nên restart ngay không?

**Gợi ý:** PID chỉ cho biết process chưa kết thúc. Kiểm tra in-flight age, queue, worker state, thread snapshot, event loop và dependency; thu diagnostics trước khi chọn recovery nếu impact cho phép.

### Bài 2. Heartbeat vẫn mới

Worker gửi heartbeat mỗi giây nhưng checkpoint không đổi trong 15 phút, trong khi queue có task.

- Heartbeat hiện tại chứng minh điều gì?
- Tín hiệu nào mạnh hơn để đánh giá progress?
- Watchdog nên làm gì?

**Gợi ý:** Heartbeat chứng minh sender còn phát tín hiệu. Checkpoint/completion và task phase có ý nghĩa hơn; watchdog thu diagnostics, đánh dấu not-ready hoặc phục hồi theo policy.

### Bài 3. CPU cao, completion bằng zero

Process dùng CPU liên tục, retry log lặp và queue tăng.

- Đây có phải idle/hung không?
- Những failure mode nào có thể xảy ra?
- Tín hiệu nào giúp phân biệt?

**Gợi ý:** Có thể là livelock/retry storm hoặc poison task. Dùng CPU profile, retry count, operation ID, queue age và downstream error.

### Bài 4. Health endpoint vẫn OK

Health endpoint chạy trên thread riêng. Event loop chính bị block bởi một operation đồng bộ.

- Vì sao probe báo false healthy?
- Nên đo gì trong event loop?
- Readiness và liveness nên phản ánh điều gì?

**Gợi ý:** Probe không đi qua đường xử lý chính. Đo event loop lag/timer progress; readiness phản ánh khả năng nhận traffic, liveness phản ánh khả năng loop tiếp tục tiến triển.

### Bài 5. Service không có traffic

Một API không nhận request trong 20 phút. Completion rate bằng zero, process idle và readiness true.

- Có thể kết luận service bị kẹt không?
- Cần bằng chứng nào?
- Synthetic check nên được thiết kế ra sao?

**Gợi ý:** Không. Xác nhận không có input và internal loop vẫn hoạt động; synthetic check nên read-only, giới hạn chi phí và đi qua capability cần xác minh.

### Bài 6. Dependency chậm

Mọi worker đang chờ database. Health endpoint trả lời nhưng request mới không hoàn tất.

- Process có thể vẫn live ở nghĩa nào?
- Readiness nên thay đổi ra sao?
- Vì sao restart có thể không giúp?

**Gợi ý:** Process vẫn thực thi health path nhưng business path không tiến triển. Readiness theo capability có thể false; dependency vẫn chậm sau restart và reconnect đồng loạt có thể tăng tải.

### Bài 7. Task uncertain sau restart

Worker mất kết nối sau khi downstream đã commit nhưng trước khi worker ghi completion checkpoint.

- Vì sao retry có thể tạo duplicate?
- Cần dùng operation ID thế nào?
- Fencing token giúp gì khi worker cũ hồi phục?

**Gợi ý:** Commit có thể đã thành công. Query/deduplicate theo operation ID; fencing token ngăn worker cũ ghi sau khi ownership đã chuyển.

### Bài 8. Thiết kế health policy

Một service có API đọc, API ghi và background consumer. Database chậm nhưng API đọc vẫn phục vụ cache được.

- Có nên dùng một boolean health cho tất cả không?
- Capability readiness có thể biểu diễn gì?
- Khi nào cần restart process?

**Gợi ý:** Dùng trạng thái theo capability hoặc degraded state; read có thể ready, write/consumer not-ready tùy semantics. Restart khi có bằng chứng internal progress không thể tự phục hồi, không chỉ vì dependency chậm.

## Ghi nhớ

- Process tồn tại chỉ chứng minh process chưa kết thúc; không chứng minh ứng dụng còn xử lý được công việc.
- Liveness, readiness, responsiveness và progress là các thuộc tính khác nhau.
- Deadlock, livelock, starvation, event-loop stall, worker exhaustion và dependency stall đều có thể xảy ra khi process vẫn sống.
- Progress cần đo theo semantics công việc: completion, committed checkpoint, queue age hoặc workflow phase.
- Heartbeat timer có thể tiếp tục chạy dù worker bị kẹt; heartbeat không thay thế completion signal.
- Liveness probe phát hiện trạng thái không thể tự tiến triển; readiness quyết định có nên giao thêm việc; startup probe cấp thời gian khởi tạo.
- Không có input thì completion bằng zero có thể bình thường; phải phân biệt idle với stuck.
- Kết hợp process state, worker/thread state, queue, in-flight age, metrics, logs và traces để chẩn đoán.
- Dependency failure có thể làm một capability degraded/not-ready mà không nhất thiết cần restart toàn process.
- Restart cần đi cùng idempotency, checkpoint, lease/fencing và recovery để tránh duplicate hoặc mất dữ liệu.
- Health policy cần timeout, threshold, grace period, hysteresis và restart budget để tránh false alarm và restart loop.
- Sau recovery, xác nhận useful progress và consistency đã trở lại, không chỉ xác nhận PID mới xuất hiện.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
