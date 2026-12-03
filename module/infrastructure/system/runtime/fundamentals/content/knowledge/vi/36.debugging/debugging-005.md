# Ảnh chụp luồng, đồ thị chờ và nhận diện deadlock

Khi một chương trình có nhiều thread hoặc task đồng thời, hệ thống có thể ngừng tiến triển dù process vẫn tồn tại và CPU không nhất thiết ở mức cao. Một thread có thể chờ mutex do thread khác giữ; thread giữ mutex lại chờ một tài nguyên khác; hoặc một nhóm task chờ lẫn nhau theo vòng. Nếu không có thread nào trong nhóm có thể tiếp tục để giải phóng tài nguyên mà nhóm còn lại cần, hệ thống rơi vào **deadlock**.

Để điều tra, cần thu thập ảnh chụp trạng thái các thread/task, stack trace, thông tin lock và quan hệ chờ. Từ các dữ liệu đó, có thể xây dựng **wait-for graph** (đồ thị chờ) để xem thread nào đang chờ thread hoặc tài nguyên nào. Chu trình trong đồ thị là dấu hiệu quan trọng, nhưng phải diễn giải theo loại tài nguyên và mô hình đồng bộ đang dùng. Một process có nhiều thread chờ chưa chắc đã deadlock; nó cũng có thể đang chờ I/O, bị starvation, thiếu worker hoặc chịu contention cao.

Bài học thuộc chương **Gỡ lỗi** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các khái niệm áp dụng cho thread hệ điều hành, worker, task, fiber, coroutine, process và dịch vụ phân tán; công cụ và tên trạng thái cụ thể phụ thuộc runtime, hệ điều hành và nền tảng.

## 1. Deadlock là gì?

Deadlock là trạng thái trong đó một tập hoạt động không thể tiếp tục vì mỗi hoạt động đang chờ một điều kiện hoặc tài nguyên chỉ có thể được giải phóng bởi một hoạt động khác trong cùng tập. Không có thành viên nào có thể tiến lên để phá vỡ sự chờ đợi.

Ví dụ:

~~~
Thread A:
    lock(LockA)
    wait_for(LockB)

Thread B:
    lock(LockB)
    wait_for(LockA)
~~~

Thread A giữ LockA và chờ LockB. Thread B giữ LockB và chờ LockA. Mỗi thread giữ tài nguyên mà thread còn lại cần; cả hai không thể tiếp tục.

### 1.1. Deadlock không đồng nghĩa process đã crash

Trong deadlock:

- Process có thể vẫn sống.
- Một số thread có thể vẫn chạy hoặc xử lý công việc khác.
- Thread bị deadlock thường không tiêu thụ CPU đáng kể khi đang ngủ chờ lock.
- Health check có thể thất bại vì request không hoàn tất dù process chưa chết.
- Log cuối cùng có thể không có exception hoặc crash report.

Vì vậy, cần quan sát trạng thái và quan hệ chờ, không chỉ tìm lỗi crash.

### 1.2. Deadlock có thể chỉ ảnh hưởng một phần hệ thống

Một nhóm thread có thể deadlock trong khi các thread khác vẫn chạy. Ví dụ worker xử lý một loại job bị kẹt, còn health endpoint và thread giám sát vẫn hoạt động. Điều này có thể làm service suy giảm một phần thay vì dừng hoàn toàn.

## 2. Phân biệt deadlock với các trạng thái chờ khác

Nhiều triệu chứng trông giống deadlock nhưng cần cách điều tra khác:

| Hiện tượng | Mô tả | Dấu hiệu phân biệt |
| --- | --- | --- |
| Deadlock | Các hoạt động chờ nhau theo chu trình không thể tự phá | Wait-for graph có chu trình phù hợp với tài nguyên độc quyền |
| Lock contention | Nhiều thread tranh cùng lock | Có thread giữ lock và cuối cùng thường sẽ nhả |
| Starvation | Một thread liên tục không được cấp tài nguyên hoặc CPU | Không nhất thiết có chu trình; hoạt động khác vẫn tiến triển |
| Livelock | Các thread vẫn hoạt động nhưng liên tục nhường/đổi trạng thái mà không hoàn tất | CPU hoặc event activity có thể cao, nhưng công việc không tiến triển |
| I/O wait | Thread chờ file, network hoặc thiết bị | Wait target là I/O hoặc completion event, không phải chu trình lock |
| Thread-pool starvation | Task chờ worker rảnh nhưng mọi worker đang bận/chờ | Có thể không có lock cycle; cần xem pool và task dependency |
| Long-running operation | Một thread đang thực hiện công việc lâu | Stack cho thấy tiến triển hoặc hoạt động tính toán/I/O |

Một thread ở trạng thái WAITING hoặc BLOCKED chỉ mô tả trạng thái tại thời điểm quan sát. Muốn kết luận deadlock phải tìm quan hệ chờ và khả năng giải phóng tài nguyên.

## 3. Ảnh chụp luồng (thread snapshot) là gì?

Thread snapshot là bản ghi trạng thái của các thread tại một thời điểm hoặc trong một khoảng capture ngắn. Tùy công cụ, snapshot có thể chứa:

- Thread ID và tên thread.
- Trạng thái hiện tại: running, runnable, blocked, waiting, timed waiting hoặc trạng thái tương đương.
- Stack trace và call frames.
- Thread đang giữ lock nào, nếu runtime/provider cung cấp.
- Thread đang chờ lock, monitor, semaphore hoặc condition nào.
- CPU time, priority và affinity nếu công cụ có thể lấy.
- Task, worker hoặc activity liên quan.
- Thông tin process, runtime và thời điểm capture.

Thread snapshot thường được gọi là thread dump, thread stack dump hoặc một phần của process dump. Các tên này không hoàn toàn đồng nghĩa trên mọi nền tảng: process dump có thể chứa thêm memory và native state, trong khi thread dump có thể chỉ chứa stack cùng metadata.

### 3.1. Snapshot là ảnh chụp, không phải video

Snapshot cho biết trạng thái tại thời điểm thu thập. Nó không tự cho biết:

- Thread đã ở trạng thái đó bao lâu.
- Thread có vừa tiến triển trước đó hay không.
- Ai đã giữ lock trước khi snapshot bắt đầu.
- Thứ tự chính xác của các sự kiện đồng thời.
- Một operation có hoàn tất ngay sau khi capture hay không.

Nếu nghi ngờ deadlock, nên thu nhiều snapshot cách nhau một khoảng thời gian hợp lý và so sánh trạng thái, stack, lock owner và wait target. Một nhóm thread giữ nguyên quan hệ chờ qua nhiều lần capture là bằng chứng mạnh hơn một ảnh chụp đơn lẻ.

### 3.2. Snapshot có thể không hoàn toàn đồng thời

Một số công cụ dừng hoặc phối hợp các thread để chụp trạng thái; một số thu thập thread lần lượt. Trong lúc capture, trạng thái có thể thay đổi. Vì vậy dữ liệu thu được có thể phản ánh một khoảng thời gian chứ không phải một instant tuyệt đối của toàn process.

Ghi lại cơ chế capture, thời gian bắt đầu/kết thúc và công cụ/runtime version để hiểu giới hạn của snapshot.

## 4. Trạng thái thread và ý nghĩa khi gỡ lỗi

Tên trạng thái khác nhau giữa hệ điều hành và runtime, nhưng có thể diễn giải theo nhóm:

| Nhóm trạng thái | Ý nghĩa khái quát | Câu hỏi điều tra |
| --- | --- | --- |
| Running | Đang được CPU thực thi | Thread đang làm công việc gì? |
| Runnable/Ready | Có thể chạy nhưng đang chờ CPU | Có CPU contention hoặc quota không? |
| Blocked | Không thể tiếp tục cho tới khi có điều kiện | Đang chờ lock hay resource nào? |
| Waiting | Tự nguyện chờ một sự kiện/điều kiện | Ai sẽ đánh thức thread? |
| Timed waiting | Chờ với deadline/timeout | Timeout có thực sự được xử lý không? |
| I/O pending | Chờ thao tác I/O hoàn tất | Có completion event hoặc downstream response không? |
| Terminated | Đã kết thúc | Thread có phải owner của tài nguyên còn bị giữ không? |

Không nên ánh xạ máy móc trạng thái của một runtime sang runtime khác. Ví dụ, BLOCKED có thể chỉ rõ đang chờ monitor trong một runtime, nhưng ở nền tảng khác trạng thái tương đương có thể được biểu diễn qua kernel wait hoặc futex.

### 4.1. Runnable không có nghĩa đang chạy

Một thread runnable có thể đang chờ OS scheduler cấp CPU. Nếu CPU quota bị throttling hoặc host contention cao, thread có thể không tiến triển dù không chờ lock. Đây không phải deadlock theo nghĩa lock cycle.

### 4.2. Waiting không tự chứng minh có deadlock

Thread có thể chờ condition variable, future, I/O completion, timer hoặc message. Cần xác định ai có trách nhiệm phát tín hiệu/hoàn tất điều kiện đó và liệu tác nhân đó có thể chạy hay không.

## 5. Đọc stack trace của thread

Stack trace cho biết chuỗi lời gọi đang hoạt động hoặc nơi thread bị dừng. Khi điều tra deadlock, cần xem:

- Frame trên cùng hoặc frame gần điểm chờ.
- Hàm đang lấy lock hoặc chờ condition.
- Call path dẫn tới critical section.
- Callback hoặc lời gọi ngược vào thành phần khác.
- Hàm gọi dependency ngoài.
- Frame native/system nếu stack chuyển khỏi runtime.

Ví dụ minh họa:

~~~
Thread A:
  Service.update()
  Cache.refresh()
  MutexB.lock()          <- waiting

Thread B:
  Logger.flush()
  Cache.invalidate()
  MutexA.lock()          <- waiting
~~~

Stack gợi ý hai thread đang chờ hai mutex khác nhau. Nhưng stack một mình chưa cho biết thread nào đang giữ mutex; cần lock ownership hoặc wait graph.

### 5.1. Frame native và managed

Một stack có thể chứa frame của runtime, thư viện native, kernel boundary và mã ứng dụng. Khi symbol không có hoặc binary đã strip, một phần frame có thể chỉ hiện địa chỉ hoặc tên không đầy đủ.

Để diễn giải chính xác, cần đúng symbol file/build ID, module version và kiến trúc tương ứng với process đã capture.

### 5.2. Stack có thể không cho biết lock identity

Hai mutex khác nhau có thể được khóa tại cùng một hàm. Chỉ nhìn tên hàm không đủ kết luận chúng là cùng một tài nguyên. Cần lock address/ID, object identity hoặc metadata tương đương nếu runtime cung cấp.

## 6. Lock ownership và wait target

Để xây dựng đồ thị chờ, cần biết:

- Thread nào đang giữ tài nguyên.
- Thread nào đang chờ tài nguyên.
- Tài nguyên có độc quyền hay có nhiều slot.
- Wait có timeout hay không.
- Tài nguyên được release trong điều kiện nào.

Các loại tài nguyên có thể liên quan:

- Mutex hoặc monitor.
- Read/write lock.
- Semaphore.
- Condition variable.
- Event hoặc completion object.
- Future/promise hoặc task dependency.
- Connection pool slot.
- Worker pool slot.
- File/device lock hoặc transaction lock.

Không phải mọi wait đều là lock. Một task chờ future có thể phụ thuộc vào task khác; một worker chờ connection có thể phụ thuộc vào pool. Đồ thị chờ hữu ích khi biểu diễn đúng loại dependency.

### 6.1. Lock owner có thể không phải thread đang chạy

Thread giữ lock có thể đang:

- Chạy trong critical section.
- Bị preempt và chờ CPU.
- Chờ một lock khác.
- Thực hiện I/O khi vẫn giữ lock.
- Bị block trong callback hoặc dependency.
- Đã kết thúc bất thường mà trạng thái lock bị lỗi theo implementation.

Nếu owner đang chờ một resource khác, cần tiếp tục lần theo chuỗi chờ.

### 6.2. Recursive và reentrant lock

Một số lock cho phép cùng thread lấy lại lock mà nó đang giữ. Với recursive lock, số lần acquire và release phải cân bằng. Việc thấy một thread sở hữu lock nhiều lần không tự chứng minh deadlock.

Lock reentrant cũng không loại bỏ deadlock giữa hai thread hoặc giữa nhiều lock có thứ tự không nhất quán.

## 7. Đồ thị chờ (wait-for graph)

Wait-for graph biểu diễn quan hệ chờ giữa các thread/task. Trong mô hình đơn giản với mỗi tài nguyên độc quyền do một thread giữ, có thể tạo cạnh:

**Thread A → Thread B** nếu A đang chờ một tài nguyên hiện do B sở hữu.

Ví dụ:

~~~
Thread A -> Thread B
Thread B -> Thread C
Thread C -> Thread A
~~~

Ba thread tạo thành chu trình. Nếu mỗi cạnh là một wait không thể tự giải phóng và tài nguyên là độc quyền, chu trình biểu thị deadlock.

### 7.1. Đồ thị có cả node tài nguyên

Một mô hình chi tiết hơn có hai loại node:

- Thread/task node.
- Resource/lock node.

Các cạnh:

- Thread → Resource: thread đang yêu cầu/chờ resource.
- Resource → Thread: resource đang được thread giữ.

Ví dụ:

```mermaid
flowchart LR
    A["Thread A"] -->|"waits for"| L2["Lock B"]
    L2 -->|"owned by"| B["Thread B"]
    B -->|"waits for"| L1["Lock A"]
    L1 -->|"owned by"| A
```

Đồ thị này cho thấy Thread A chờ Lock B do Thread B giữ; Thread B chờ Lock A do Thread A giữ.

### 7.2. Rút gọn thành thread-to-thread graph

Nếu mỗi lock chỉ có một owner, có thể rút hai cạnh qua resource thành một cạnh thread-to-thread. Cách rút gọn thuận tiện cho cycle detection.

Với semaphore hoặc pool có nhiều slot, cần mô hình số instance/capacity chính xác. Một cạnh đơn giản có thể tạo kết luận sai nếu tài nguyên còn slot khác có thể cấp.

## 8. Nhận diện chu trình

Trong wait-for graph với tài nguyên độc quyền và một owner cho mỗi resource, chu trình là điều kiện cần và đủ để xác định deadlock trong mô hình đó.

Ví dụ:

```text
A -> B
B -> C
C -> A
```

Chu trình A → B → C → A nghĩa là A chờ B, B chờ C và C chờ A.

### 8.1. Không phải mọi cycle trong đồ thị thô đều là deadlock

Nếu đồ thị trộn nhiều loại dependency, có timeout, cancellation, resource pool nhiều slot hoặc cạnh chỉ là quan hệ logic không bắt buộc, một cycle có thể không dẫn tới deadlock thực tế.

Cần xác minh:

- Mỗi cạnh có phải một wait hiện tại không?
- Resource có owner độc quyền không?
- Có thể có owner khác hoặc slot khác được cấp không?
- Có timeout hoặc cancellation phá được wait không?
- Có tác nhân bên ngoài có thể hoàn thành điều kiện không?
- Thread owner có thể tiến triển và release resource không?

### 8.2. Semaphore và tài nguyên có nhiều instance

Với semaphore có N permits, một thread chờ permit không nhất thiết chờ một thread cụ thể. Nếu permit có thể được release bởi một hoạt động ngoài chu trình, cycle trên mô hình rút gọn có thể không đủ để kết luận.

Khi có nhiều instance của một resource type, cần dùng allocation/request graph hoặc phân tích trạng thái tài nguyên chi tiết hơn, gồm số instance hiện có và số đang được cấp.

## 9. Bốn điều kiện Coffman của deadlock

Deadlock cổ điển thường được giải thích bằng bốn điều kiện cùng tồn tại:

1. **Mutual exclusion:** ít nhất một tài nguyên chỉ một hoạt động có thể sử dụng tại một thời điểm.
2. **Hold and wait:** hoạt động đang giữ một tài nguyên đồng thời chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị lấy lại tùy ý; owner phải tự giải phóng theo hợp đồng.
4. **Circular wait:** tồn tại chuỗi chờ khép kín.

Nếu phá vỡ ít nhất một điều kiện trong mô hình, có thể ngăn deadlock thuộc mô hình đó.

### 9.1. Ví dụ phá vỡ điều kiện

| Điều kiện | Biện pháp có thể dùng |
| --- | --- |
| Mutual exclusion | Dùng immutable/shared-read state hoặc resource có thể chia sẻ khi semantics cho phép |
| Hold and wait | Lấy tất cả resource cần thiết theo một quy trình hoặc release trước khi chờ resource khác |
| No preemption | Dùng lease, timeout hoặc cơ chế thu hồi an toàn cho resource có thể reclaim |
| Circular wait | Áp đặt thứ tự lock toàn cục và luôn acquire theo thứ tự đó |

Không phải mọi resource đều có thể chia sẻ hoặc preempt. Ví dụ, không thể tùy tiện lấy mutex khỏi thread đang sửa cấu trúc dữ liệu; việc đó có thể phá invariant.

## 10. Lock ordering và deadlock do thứ tự không nhất quán

Một nguyên nhân phổ biến là hai code path lấy cùng các lock theo thứ tự khác nhau:

~~~
Path 1: Lock A -> Lock B
Path 2: Lock B -> Lock A
~~~

Nếu hai path chạy đồng thời, một path có thể giữ A và chờ B trong khi path kia giữ B và chờ A.

### 10.1. Quy định thứ tự toàn cục

Có thể gán thứ tự cho lock:

~~~
Lock A < Lock B < Lock C
~~~

Mọi code path phải acquire theo thứ tự tăng dần. Nếu cần một lock có thứ tự thấp hơn trong khi đang giữ lock cao hơn, cần thiết kế lại hoặc nhả lock hiện tại theo một giao thức an toàn.

### 10.2. Lock hierarchy

Với hệ thống lớn, tài liệu nên mô tả:

- Lock nào bảo vệ object hoặc subsystem nào.
- Lock nào được phép lồng nhau.
- Thứ tự acquire.
- Có được gọi callback hoặc dependency ngoài khi đang giữ lock không.
- Lock nào không được giữ qua I/O hoặc chờ task.

Lock hierarchy giúp reviewer phát hiện nguy cơ trước khi lỗi xuất hiện ở production.

## 11. Deadlock do callback và gọi lồng nhau

Một hàm có thể giữ lock nội bộ rồi gọi callback do caller cung cấp. Callback gọi ngược vào API khác của cùng thư viện và chờ lock mà lời gọi ngoài đang giữ.

Ví dụ:

~~~
library_operation():
    lock(L)
    update_state()
    invoke_user_callback()
    unlock(L)

user_callback():
    library_query()  // cố lấy L
~~~

Lời gọi ngoài chỉ nhả L sau khi callback trả về; callback lại chờ L. Đây là deadlock trên cùng một thread, không cần hai thread riêng.

### 11.1. Giảm rủi ro

- Không gọi code bên ngoài khi giữ lock nội bộ nếu có thể.
- Tạo snapshot trạng thái cần callback rồi nhả lock trước khi gọi.
- Xác định rõ API nào được phép gọi lại trong callback.
- Dùng event queue hoặc message passing thay cho callback đồng bộ khi phù hợp.
- Không dựa vào recursive mutex để che giấu state transition không an toàn.

## 12. Deadlock với condition variable, future và task

Không phải deadlock nào cũng liên quan tới hai mutex.

### 12.1. Condition variable

Thread có thể chờ condition variable trong khi một thread khác cần thay đổi predicate rồi signal. Cần kiểm tra:

- Predicate có được bảo vệ bởi mutex đúng không?
- Thread chờ có nhả mutex theo semantics của condition wait không?
- Signal có thể bị gửi trước khi waiter bắt đầu chờ không?
- Predicate có được kiểm tra lại trong vòng lặp không?
- Thread có thể thoát hoặc timeout không?

Condition variable thường yêu cầu kiểm tra predicate trong vòng lặp vì wakeup có thể không đồng nghĩa điều kiện đã đúng.

### 12.2. Future/task dependency

Một worker có thể đồng bộ chờ kết quả future trong khi task tạo ra kết quả lại được xếp vào cùng pool nhưng không còn worker rảnh. Đây có thể là thread-pool starvation hoặc deadlock do cấu trúc dependency.

Ví dụ:

~~~
Worker 1: wait for Task B
Task B: queued, needs Worker 1 or another occupied worker
~~~

Nếu tất cả worker đều đang chờ task con trong cùng pool, không còn worker để chạy task con. Cần xem queue, pool capacity và dependency graph, không chỉ lock graph.

### 12.3. Thread-pool starvation

Starvation của pool có thể trông giống deadlock: mọi worker bận chờ công việc khác, queue còn task nhưng không có worker chạy chúng. Tăng worker có thể tạm che triệu chứng, nhưng giải pháp tốt hơn có thể là tránh blocking wait trong worker, tách pool hoặc dùng async continuation.

## 13. Deadlock giữa nhiều process hoặc dịch vụ

Deadlock có thể xuất hiện qua nhiều process/service:

- Service A giữ transaction lock trong database rồi chờ callback từ Service B.
- Service B giữ tài nguyên hoặc transaction khác rồi gọi lại Service A.
- Hai service chờ nhau qua RPC đồng bộ.
- Một workflow giữ lease/resource trong khi chờ một operation chỉ hoàn tất khi lease được release.

### 13.1. Distributed wait-for graph

Node có thể là process, transaction, service operation hoặc resource; cạnh thể hiện dependency đang chờ. Cần correlation ID và trace context xuyên service để nối các hoạt động.

Một service có thể không nhìn thấy lock nội bộ của service khác. Vì vậy cần phối hợp telemetry, transaction diagnostics và distributed tracing.

### 13.2. Timeout giúp giới hạn thời gian chờ nhưng không tự giải quyết mọi deadlock

Timeout có thể làm một RPC hoặc lock wait kết thúc, nhưng nếu operation phía server vẫn tiếp tục chạy, tài nguyên vẫn bị giữ. Cancellation cần được truyền tới nơi thực thi và trạng thái terminal phải được xác nhận.

Với transaction, rollback hoặc abort cần được thực hiện theo semantics của database. Không nên coi client timeout là bằng chứng transaction đã rollback.

## 14. Thu thập thread snapshot an toàn

Khi nghi ngờ deadlock, nên chọn cách capture ít ảnh hưởng tới workload nhất nhưng vẫn đủ dữ liệu.

Quy trình khái quát:

1. Ghi thời điểm, process ID, instance ID và runtime version.
2. Thu thập thread snapshot hoặc dump bằng công cụ được nền tảng hỗ trợ.
3. Lưu stack trace, thread state và lock ownership nếu có.
4. Ghi nhận CPU, memory, queue depth và request latency cùng thời điểm.
5. Lặp lại capture sau một khoảng thời gian để so sánh.
6. Bảo vệ file dump vì có thể chứa dữ liệu nhạy cảm.

### 14.1. Capture có thể làm dừng hoặc làm chậm process

Một số công cụ cần tạm dừng process/thread hoặc yêu cầu runtime phối hợp safepoint. Capture memory dump có thể tốn nhiều thời gian và dung lượng. Trong production, nên bắt đầu với thread snapshot nhẹ hơn nếu nó đủ trả lời câu hỏi.

### 14.2. Không thu thập vô hạn

Đặt số lần capture, khoảng cách, kích thước tối đa và chính sách lưu trữ. Nhiều dump lớn liên tiếp có thể làm cạn disk hoặc ảnh hưởng service đang gặp sự cố.

### 14.3. Ghi lại cách tạo snapshot

Lưu:

- Tool và version.
- Command hoặc capture mode.
- Thời điểm bắt đầu/kết thúc.
- Process/runtime version.
- Filter và provider được bật.
- Có pause/safepoint hay không nếu biết.
- Event loss hoặc warning của công cụ.

Metadata này giúp so sánh và tái hiện kết quả.

## 15. Xây dựng wait-for graph từ snapshot

Một quy trình thực tế:

1. Liệt kê thread/task và trạng thái.
2. Tìm thread đang chờ lock, condition, future hoặc resource.
3. Xác định owner hoặc producer có trách nhiệm đáp ứng wait.
4. Tạo cạnh từ waiter tới owner/producer.
5. Lặp lại cho tới khi chuỗi kết thúc ở một hoạt động có thể tiến triển hoặc tạo thành chu trình.
6. Kiểm tra resource type, ownership, timeout và khả năng release.
7. So sánh với snapshot tiếp theo để xác nhận quan hệ có tồn tại bền vững.

### 15.1. Bảng chờ trước khi vẽ graph

Có thể lập bảng:

| Waiter | Wait target | Owner/producer | Stack location | Timeout? |
| --- | --- | --- | --- | --- |
| Thread A | Lock B | Thread B | Cache.refresh | Không |
| Thread B | Lock A | Thread A | Logger.flush | Không |

Từ bảng này có thể rút gọn thành A → B và B → A.

### 15.2. Xác minh owner

Nếu công cụ không cung cấp lock owner, cần thận trọng. Có thể suy luận từ code path hoặc thêm instrumentation ở môi trường tái hiện, nhưng không nên gán owner chỉ dựa vào tên hàm xuất hiện trong stack.

Với lock native, có thể cần debugger, symbol và thông tin runtime/kernel để nhận diện địa chỉ tài nguyên cùng owner.

## 16. Ví dụ: deadlock do hai mutex

Hai subsystem cùng cần cập nhật cache và logger:

~~~
Thread A:
    acquire(CacheLock)
    update_cache()
    acquire(LoggerLock)
    write_log()
    release(LoggerLock)
    release(CacheLock)

Thread B:
    acquire(LoggerLock)
    format_cache_status()
    acquire(CacheLock)
    read_cache()
    release(CacheLock)
    release(LoggerLock)
~~~

Nếu Thread A giữ CacheLock và chờ LoggerLock, trong khi Thread B giữ LoggerLock và chờ CacheLock, wait-for graph có chu trình:

```mermaid
flowchart LR
    A["Thread A"] -->|"waits for LoggerLock"| B["Thread B"]
    B -->|"waits for CacheLock"| A
```

### 16.1. Hướng sửa

- Quy định thứ tự CacheLock trước LoggerLock ở mọi đường gọi, nếu hợp đồng cho phép.
- Không gọi logger khi giữ CacheLock; tạo log record/snapshot rồi nhả lock.
- Rút ngắn critical section.
- Tránh callback hoặc I/O bên trong vùng giữ lock.
- Thêm lock-order assertion trong build kiểm thử nếu nền tảng hỗ trợ.

Sau khi sửa, cần kiểm tra mọi code path lấy hai lock, không chỉ hai stack đã quan sát.

## 17. Ví dụ: thread-pool starvation không có lock cycle

Giả sử pool có hai worker:

~~~
Worker 1: chạy ParentTask, đồng bộ chờ ChildTask A
Worker 2: chạy ParentTask, đồng bộ chờ ChildTask B
Queue: ChildTask A, ChildTask B
~~~

Hai worker đều bị chiếm bởi parent task đang chờ; child task cần worker trong cùng pool nên không được chạy. Đây là starvation/deadlock theo cấu trúc pool, dù không có mutex cycle.

### 17.1. Hướng sửa

- Không block worker để chờ task con trong cùng pool.
- Dùng async continuation hoặc composition thay cho synchronous wait.
- Tách workload blocking sang pool riêng.
- Dùng scheduler có khả năng work-stealing hoặc helping nếu semantics phù hợp.
- Đặt giới hạn độ sâu task nesting và kiểm tra pool starvation.

Tăng pool size có thể làm tình huống biến mất trong một số tải, nhưng không bảo đảm giải quyết được nếu nesting không giới hạn.

## 18. Công cụ và loại dữ liệu hỗ trợ

Tên công cụ phụ thuộc nền tảng; nên chọn công cụ dựa trên loại bằng chứng cần lấy:

| Công cụ/nguồn | Dữ liệu hữu ích | Giới hạn |
| --- | --- | --- |
| Thread dump/stack snapshot | Thread state và stack | Có thể thiếu lock owner hoặc native detail |
| Process/core dump | Memory, thread và native state | Lớn, nhạy cảm và có thể cần symbol |
| Runtime diagnostic API | Lock, task, GC hoặc scheduler metadata | Phụ thuộc runtime/version và provider |
| Debugger | Thread context, stack, lock object và memory | Có thể pause process và cần symbol phù hợp |
| OS tracing | Thread scheduling, futex, wait, syscall | Không tự hiểu mọi abstraction cấp runtime |
| Profiler | CPU, blocking, contention và call path | Sampling có thể bỏ lỡ sự kiện ngắn |
| Distributed tracing | Dependency giữa service/request | Chỉ có ích nếu context được propagate và span đầy đủ |
| Application telemetry | Queue, pool, lock timing, operation ID | Cần instrumentation đúng và không gây overhead quá lớn |

Không có một công cụ duy nhất luôn đủ. Thread snapshot có thể tìm điểm chờ; OS tracing có thể xác nhận thread đang block ở kernel; application tracing có thể cho biết request nào đã tạo dependency.

## 19. Khắc phục và phục hồi sau khi xác nhận deadlock

Trước khi can thiệp, cần cân nhắc giá trị của bằng chứng và mức ảnh hưởng tới người dùng.

Các lựa chọn:

- Thu thêm snapshot hoặc dump để bảo toàn bằng chứng.
- Hủy operation cụ thể nếu API hỗ trợ cancellation an toàn.
- Abort transaction hoặc release lease theo hợp đồng.
- Restart một worker/process bị cô lập nếu không thể phục hồi.
- Restart toàn service như biện pháp cuối khi phạm vi ảnh hưởng lớn.
- Tắt feature hoặc đường gọi gây deadlock qua cấu hình nếu có thể.

### 19.1. Không tự ý force-unlock

Force-unlock mutex đang được thread khác giữ có thể làm cấu trúc dữ liệu ở trạng thái dở dang và gây memory corruption hoặc lỗi khó tái hiện. Chỉ dùng cơ chế recovery được thiết kế cho loại resource đó.

### 19.2. Recovery cần idempotency và kiểm tra side effect

Nếu restart worker trong khi request chưa rõ đã commit hay chưa, retry có thể thực hiện side effect hai lần. Cần operation ID, idempotency key, transaction status hoặc reconciliation trước khi chạy lại công việc.

### 19.3. Sau phục hồi cần xác nhận

- Request/queue backlog có giảm không?
- Lock owner và wait graph có biến mất không?
- Worker có tiếp tục hoàn tất task không?
- Có transaction hoặc resource bị bỏ dở không?
- Sự cố có tái diễn theo cùng code path không?

## 20. Phòng ngừa deadlock

Một số nguyên tắc thiết kế giúp giảm nguy cơ:

- Quy định thứ tự acquire lock toàn cục.
- Giữ critical section ngắn.
- Tránh I/O, callback và gọi dependency ngoài khi đang giữ lock.
- Không chờ task con đồng bộ trong worker pool có thể bị cạn.
- Dùng timeout/cancellation có semantics rõ cho wait có thể hết hạn.
- Dùng immutable data, message passing hoặc single-owner model khi phù hợp.
- Thiết kế lock hierarchy và tài liệu ownership.
- Giảm số lock lồng nhau.
- Có instrumentation về lock wait/hold duration.
- Kiểm thử concurrency và fault injection.

### 20.1. Timeout không thay thế lock ordering

Timeout có thể giúp thread thoát khỏi wait, nhưng nếu nhiều thao tác liên tục timeout và retry, hệ thống vẫn có thể không tiến triển hoặc tạo livelock. Lock ordering ngăn chu trình ngay từ thiết kế; timeout là lớp bảo vệ bổ sung.

### 20.2. Try-lock và rollback

Một chiến lược có thể thử lấy lock theo thứ tự, nếu không lấy được thì nhả lock đã giữ và thử lại sau. Cần có backoff/jitter hoặc policy công bằng để tránh nhiều thread liên tục tranh chấp và livelock.

## 21. Đo lường và chẩn đoán

Các chỉ số và metadata hữu ích:

| Nhóm | Chỉ số |
| --- | --- |
| Thread | Thread count, state, CPU time, age và stack snapshot |
| Lock | Owner, waiter count, wait duration, hold duration và lock identity |
| Wait graph | Node/edge count, cycle count, resource type và cycle members |
| Worker pool | Active/idle workers, queue depth, rejected tasks và task age |
| Task | Enqueue/start/complete time, dependency và cancellation status |
| Process | Process ID, runtime version, restart count và uptime |
| Request | Correlation/trace ID, endpoint, duration và status |
| OS/host | CPU ready/wait, throttling, context switch và kernel wait |
| Capture | Tool/version, timestamp, capture duration, warning và dump size |

### 21.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Nhiều request treo, CPU thấp | Deadlock hoặc I/O wait | Thread snapshot, wait target và owner |
| Hai thread BLOCKED ở hai lock | Lock-order inversion | Xây wait-for graph và xác minh owner |
| Worker pool đầy, queue không giảm | Pool starvation hoặc task bị block | Task dependency, worker stack và queue age |
| Một thread chờ lâu nhưng hệ thống vẫn tiến triển | Starvation hoặc lock contention | Wait duration và fairness của scheduler/lock |
| CPU cao nhưng không có kết quả | Livelock hoặc retry loop | Profile, event sequence và operation progress |
| Thread runnable nhưng không chạy | CPU quota/host scheduler contention | OS scheduler và throttling metrics |
| Một snapshot có cycle nhưng snapshot sau hết cycle | Deadlock tạm thời đã được phá hoặc graph không đầy đủ | Xem timeout, cancellation và event history |
| Deadlock chỉ xuất hiện khi callback chạy | Reentrancy hoặc callback khi đang giữ lock | Stack callback và lock ownership |
| Deadlock chỉ xuất hiện giữa services | RPC/transaction dependency cycle | Distributed trace, transaction wait và correlation ID |
| Sau restart có side effect lặp | Operation commit state không rõ | Idempotency và transaction reconciliation |

### 21.2. Quy trình điều tra

1. Xác định phạm vi ảnh hưởng: một request, một pool, một process hay nhiều service.
2. Ghi process/runtime version, thời điểm và workload liên quan.
3. Thu một thread snapshot; thêm capture tiếp theo nếu process còn sống.
4. Nhóm thread theo state và stack location.
5. Xác định waiter, wait target và owner/producer.
6. Xây wait-for graph và tìm cycle.
7. Kiểm tra resource capacity, timeout, cancellation và dependency ngoài.
8. Phân biệt lock deadlock với pool starvation, I/O wait, starvation và livelock.
9. Bảo toàn dump/trace cần thiết, sau đó chọn recovery ít ảnh hưởng nhất.
10. Sửa nguyên nhân gốc, thêm kiểm thử và xác minh không còn cycle.

## 22. Những nhầm lẫn thường gặp

**“Nhiều thread WAITING nghĩa là deadlock.”** Không đúng. Thread có thể đang chờ I/O, timer, condition hoặc message sẽ đến sau.

**“CPU thấp chứng minh deadlock.”** Không đúng. Process có thể đang idle, chờ network hoặc bị block vì một dependency chậm.

**“Một thread BLOCKED là đủ để tìm nguyên nhân.”** Không đủ. Cần biết resource nào đang chặn và owner là ai.

**“Mọi cycle trong graph đều là deadlock.”** Không đúng nếu resource có nhiều instance, timeout, cancellation hoặc cạnh không phải wait bắt buộc.

**“Thread dump luôn là snapshot đồng thời hoàn hảo.”** Không nhất thiết. Capture có thể diễn ra lần lượt hoặc làm thay đổi timing.

**“Timeout luôn giải quyết deadlock.”** Không đúng. Operation phía dưới có thể vẫn chạy; retry có thể tạo livelock hoặc duplicate side effect.

**“Tăng thread pool size là cách sửa pool starvation triệt để.”** Không đúng. Task nesting hoặc blocking dependency không giới hạn vẫn có thể làm cạn pool lớn hơn.

**“Có thể force-unlock để process chạy tiếp.”** Không an toàn nếu cấu trúc được bảo vệ đang ở trạng thái dở dang.

**“Restart là đã sửa lỗi.”** Restart chỉ phục hồi tạm thời. Nếu lock ordering hoặc dependency cycle còn nguyên, deadlock có thể lặp lại.

## 23. Tự kiểm tra

**Câu 1.** Deadlock khác lock contention thế nào?

**Trả lời:** Contention là tranh chấp tài nguyên và có thể kết thúc khi owner nhả lock; deadlock là một nhóm wait tạo chu trình mà không thành viên nào có thể tự tiến triển để phá chu trình.

**Câu 2.** Thread snapshot thường cung cấp dữ liệu gì?

**Trả lời:** Thread ID/state, stack trace và tùy công cụ có thể có lock ownership, wait target, worker/task và metadata runtime.

**Câu 3.** Wait-for graph có cạnh A → B nghĩa là gì?

**Trả lời:** Hoạt động A đang chờ một tài nguyên hoặc điều kiện hiện do B sở hữu/kiểm soát theo mô hình graph.

**Câu 4.** Khi nào cycle là bằng chứng deadlock mạnh?

**Trả lời:** Khi các cạnh là wait hiện tại, resource có ownership phù hợp, không có slot thay thế hoặc timeout/cancellation có thể phá wait và các owner không thể tiến triển để release.

**Câu 5.** Bốn điều kiện Coffman là gì?

**Trả lời:** Mutual exclusion, hold and wait, no preemption và circular wait.

**Câu 6.** Vì sao thread-pool starvation có thể giống deadlock?

**Trả lời:** Mọi worker có thể đang block chờ task con trong khi task con nằm trong queue và không còn worker rảnh để chạy.

**Câu 7.** Vì sao không nên force-unlock mutex?

**Trả lời:** Owner có thể đang cập nhật dữ liệu dở dang; lấy lock đi có thể phá invariant và gây corruption.

**Câu 8.** Vì sao cần nhiều snapshot?

**Trả lời:** Một snapshot chỉ phản ánh một thời điểm; nhiều snapshot cho biết quan hệ chờ có bền vững hay chỉ là trạng thái tạm thời.

**Câu 9.** Sau khi timeout một RPC, có thể giả định server đã dừng operation không?

**Trả lời:** Không. Cancellation phải được truyền và xác nhận; transaction hoặc side effect cần được kiểm tra trước khi retry.

**Ghi nhớ:** Thread snapshot cho biết thread/task đang ở đâu và đang chờ điều gì; wait-for graph nối waiter với owner hoặc producer để tìm chu trình. Với resource độc quyền và ownership rõ, cycle là dấu hiệu deadlock mạnh; với semaphore nhiều slot, future, I/O hoặc distributed dependency cần mô hình chi tiết hơn. Phân biệt deadlock với contention, starvation, livelock và thread-pool starvation. Thu nhiều snapshot, ghi tool/runtime version, xác minh lock identity và timeout/cancellation trước khi kết luận. Không force-unlock tùy tiện; phục hồi cần bảo toàn trạng thái và tránh lặp side effect. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
