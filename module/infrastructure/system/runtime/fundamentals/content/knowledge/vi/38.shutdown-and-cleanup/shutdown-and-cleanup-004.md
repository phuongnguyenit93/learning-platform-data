# Lan truyền hủy và đánh thức các thao tác đang chờ

Khi một request hết thời hạn, người dùng đóng kết nối, service bắt đầu shutdown hoặc một job không còn cần thiết, hệ thống có thể gửi yêu cầu hủy (cancellation). Nhưng gửi yêu cầu hủy không đồng nghĩa công việc đã dừng. Một thread đang chạy vòng lặp phải có điểm kiểm tra cancellation; một task đang chờ future cần được đánh thức; một operation đang block ở I/O cần cơ chế hủy hoặc đóng tài nguyên phù hợp. Nếu chỉ đổi một cờ trạng thái mà không đánh thức nơi đang chờ, operation có thể tiếp tục ngủ và giữ worker, connection hoặc bộ nhớ.

**Cancellation propagation** là quá trình chuyển yêu cầu hủy từ nơi khởi phát tới các operation, task, worker hoặc dependency đang thực hiện công việc liên quan. **Wake-up** là cơ chế làm cho một thao tác đang chờ có cơ hội chạy tiếp để quan sát yêu cầu hủy, giải phóng tài nguyên và kết thúc theo quy tắc. Hai việc phải phối hợp: truyền được yêu cầu nhưng không đánh thức waiter thì shutdown có thể treo; đánh thức waiter mà không truyền nguyên nhân hủy thì nó có thể tiếp tục xử lý như bình thường.

Bài học thuộc chương **Dừng và dọn dẹp** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho process, thread, worker, task, coroutine, fiber, event loop, I/O operation, job nền và dịch vụ phân tán; cơ chế cụ thể phụ thuộc runtime, hệ điều hành và thư viện.

## 1. Cancellation là gì?

Cancellation là yêu cầu một operation đang thực hiện hoặc đang chờ dừng công việc trước khi hoàn tất bình thường. Yêu cầu có thể xuất phát từ:

- Caller không còn cần kết quả.
- Request deadline đã hết.
- Client ngắt kết nối.
- Người vận hành yêu cầu dừng job.
- Service đang graceful shutdown.
- Một bước trong workflow thất bại khiến các bước còn lại không còn cần thiết.
- Một operation cha bị hủy và cần hủy các operation con.
- Resource budget bị vượt.

Cancellation thường là một tín hiệu hoặc trạng thái được công bố. Operation cần có cơ hội quan sát tín hiệu, dừng tại điểm an toàn và thực hiện cleanup.

### 1.1. Phân biệt cancellation, completion và termination

| Khái niệm | Ý nghĩa |
| --- | --- |
| Cancellation request | Có yêu cầu dừng operation |
| Cancellation observed | Operation đã nhận biết yêu cầu hủy |
| Cancellation acknowledged | Operation hoặc runtime xác nhận đã xử lý yêu cầu |
| Cancelled | Operation kết thúc theo trạng thái hủy |
| Completed | Operation hoàn tất theo đường chạy bình thường |
| Failed | Operation kết thúc do lỗi |
| Terminated/aborted | Thực thi bị chấm dứt cưỡng bức hoặc không có cleanup bình thường |

Một API trả về ngay sau khi gửi cancellation có thể chỉ xác nhận yêu cầu đã được gửi, không chứng minh worker đã dừng. Cần phân biệt “request accepted” với “operation reached terminal state”.

### 1.2. Cancellation không tự động rollback side effect

Nếu operation đã gửi email, ghi file, commit transaction hoặc gọi API bên ngoài, cancellation không tự đảo ngược hành động đó. Hệ thống cần transaction, compensation, idempotency hoặc reconciliation theo semantics của từng side effect.

Không nên mô tả cancellation như một nút undo tổng quát.

## 2. Vì sao cần lan truyền cancellation?

Một operation thường gọi hoặc tạo ra nhiều operation khác:

~~~text
Request
  -> Service operation
      -> Read from storage
      -> Query database
      -> Call remote service
      -> Transform result
~~~

Nếu request bị hủy nhưng query database và remote call vẫn tiếp tục, chúng có thể tiếp tục giữ connection, CPU và worker dù kết quả không còn được dùng.

Lan truyền cancellation giúp:

- Dừng công việc không còn cần thiết.
- Giải phóng tài nguyên sớm.
- Giảm tải cho dependency.
- Tránh worker bị giữ vô ích.
- Giữ shutdown trong thời hạn cho phép.
- Hạn chế side effect phát sinh sau khi caller đã rời đi.

### 2.1. Cancellation nên theo quan hệ sở hữu công việc

Nếu operation cha tạo operation con chỉ để hoàn thành công việc của cha, thường cần truyền cancellation từ cha xuống con. Tuy nhiên, nếu task con được chia sẻ hoặc đã được chuyển quyền sở hữu cho một workflow khác, hủy cha không nhất thiết có nghĩa hủy task con.

Phải xác định rõ ai sở hữu operation, ai có quyền hủy và operation nào phải tiếp tục độc lập.

### 2.2. Cancellation không nên lan truyền ngược tùy tiện

Một child task thất bại có thể khiến parent hủy sibling trong một structured task scope. Nhưng một request riêng lẻ bị client ngắt kết nối không nên tự động hủy một job dùng chung mà nhiều caller đang theo dõi.

Cancellation policy phải phản ánh quan hệ dependency và ownership, không chỉ quan hệ gọi hàm.

## 3. Cancellation token, flag và signal

Một cơ chế phổ biến là tạo cancellation token hoặc cancellation state, rồi truyền reference tới các operation cần quan sát.

Token có thể cung cấp:

- Trạng thái đã bị hủy hay chưa.
- Lý do hủy.
- Deadline hoặc thời điểm hết hạn.
- Cơ chế đăng ký callback khi bị hủy.
- Cơ chế chờ tín hiệu hủy.
- Liên kết với token cha hoặc scope.

Một cờ boolean đơn giản có thể đủ cho trường hợp nhỏ, nhưng hệ thống phức tạp cần quản lý lifetime, memory visibility, callback và wake-up.

### 3.1. Cancellation là tín hiệu một chiều

Nhiều thiết kế coi cancellation là trạng thái một chiều: một khi đã yêu cầu hủy, token không quay lại trạng thái bình thường. Operation mới cần token mới.

Thiết kế một chiều giúp tránh race khi thread đang xử lý cancellation nhưng token bị reset để dùng lại cho công việc khác.

### 3.2. Memory visibility

Nếu một thread đặt cờ cancellation và thread khác đọc cờ đó, cần cơ chế đồng bộ bảo đảm thread đọc nhìn thấy cập nhật. Dùng biến thường không đồng bộ có thể tạo data race hoặc khiến thread đọc giá trị cũ tùy memory model.

Có thể dùng atomic state, lock, event primitive hoặc cancellation API do runtime cung cấp. Không tự giả định mọi biến dùng chung đều có visibility tức thời.

### 3.3. Lý do hủy và metadata

Reason có thể gồm:

- Caller cancelled.
- Deadline exceeded.
- Service shutdown.
- Parent operation cancelled.
- Resource budget exceeded.
- Dependency failed.

Lý do giúp log và metric phân biệt cancellation bình thường với timeout hoặc shutdown. Tránh đưa secret hay payload nhạy cảm vào cancellation reason.

## 4. Cancellation propagation qua cây operation

Một operation có thể tạo cây task:

~~~text
Parent operation
  -> Child A
      -> Child A1
      -> Child A2
  -> Child B
      -> Child B1
~~~

Khi parent bị hủy, runtime hoặc application có thể đánh dấu scope cha rồi thông báo cho mọi child còn thuộc scope đó.

### 4.1. Structured concurrency

Structured concurrency tổ chức task theo scope có lifetime rõ ràng. Parent scope thường không hoàn tất cho tới khi child task kết thúc hoặc được xử lý theo policy.

Lợi ích:

- Dễ biết task nào thuộc operation nào.
- Cancellation có đường lan truyền rõ.
- Tránh task mồ côi chạy sau khi parent đã kết thúc.
- Có thể tổng hợp lỗi và kết quả ở scope.
- Shutdown có thể đợi các task thuộc scope.

Không phải mọi runtime đều triển khai structured concurrency, nhưng nguyên tắc ownership/lifetime vẫn hữu ích.

### 4.2. Fan-out và fan-in

Một request có thể gọi nhiều dependency song song. Khi một nhánh lỗi và policy yêu cầu hủy các nhánh còn lại, cancellation cần tới từng operation con.

Khi tất cả nhánh hoàn tất, parent tổng hợp kết quả hoặc lỗi. Nếu một child không hỗ trợ cancellation, parent cần deadline, isolation hoặc policy giới hạn tài nguyên để tránh chờ vô hạn.

### 4.3. Shared task

Nếu nhiều caller cùng chờ một operation được cache hoặc deduplicate, cancellation của một caller không nhất thiết hủy operation dùng chung. Có thể chỉ hủy waiter của caller đó; operation chung chỉ bị hủy khi không còn subscriber hoặc owner yêu cầu dừng.

## 5. Cancellation cooperative và cancellation cưỡng bức

Hai mô hình cần phân biệt:

- **Cooperative cancellation:** operation định kỳ kiểm tra tín hiệu hoặc nhận cancellation tại điểm chờ, sau đó tự dừng an toàn.
- **Forced termination:** runtime hoặc hệ điều hành chấm dứt thực thi mà không chờ operation tự cleanup.

Cooperative cancellation thường an toàn hơn vì operation có thể hoàn tất critical section, đóng tài nguyên và giữ invariant. Forced termination hữu ích khi cần giới hạn thời gian cuối cùng, nhưng có nguy cơ để lại trạng thái dở dang.

### 5.1. Cancellation checkpoint

Một operation CPU-bound nên kiểm tra cancellation tại các điểm hợp lý:

~~~text
for each item:
    if cancellation_requested:
        stop_processing()
    process(item)
~~~

Không nhất thiết phải kiểm tra ở mọi instruction. Checkpoint cần đủ thường xuyên để đáp ứng latency mục tiêu mà không tạo overhead không cần thiết.

### 5.2. Điểm an toàn

Nên quan sát cancellation tại ranh giới mà operation có thể dừng mà không phá invariant:

- Sau khi hoàn tất một record.
- Trước khi bắt đầu batch mới.
- Sau khi thoát critical section.
- Trước khi commit transaction.
- Sau khi một I/O operation hoàn tất.
- Giữa các phase có thể phục hồi.

Nếu hủy giữa một cập nhật nhiều bước, cần transaction hoặc trạng thái trung gian có thể phục hồi.

### 5.3. Không thể luôn cưỡng bức dừng một thread an toàn

Kết thúc thread tùy tiện khi nó đang giữ lock hoặc cập nhật shared state có thể làm dữ liệu hỏng. Nhiều runtime không cung cấp safe asynchronous thread termination. Khi operation không hợp tác, process/container boundary có thể là ranh giới termination phù hợp hơn, nhưng vẫn cần recovery cho dữ liệu bền vững.

## 6. Đánh thức thao tác đang chờ

Một thread có thể đang ngủ trong một wait primitive. Nếu cancellation chỉ đổi flag, thread đó có thể không kiểm tra flag cho tới khi wait tự kết thúc.

Wake-up là cách làm cho waiter thoát khỏi trạng thái chờ để xử lý cancellation:

- Signal/event được set.
- Condition variable được notify.
- Future/promise bị cancel hoặc hoàn tất.
- Queue wait được đánh thức.
- I/O operation bị cancel theo API.
- Socket/file handle được đóng nếu semantics cho phép.
- Deadline/timeout làm wait kết thúc.
- Shutdown signal được chuyển tới worker.

### 6.1. Wake-up không đồng nghĩa operation đã bị hủy

Một event được set có thể đánh thức thread, nhưng thread cần kiểm tra predicate/cancellation state. Nếu điều kiện chờ vẫn đúng hoặc code bỏ qua cancellation, nó có thể quay lại chờ hoặc tiếp tục công việc.

Mẫu an toàn là kết hợp wake-up với predicate:

~~~text
while not work_available and not cancellation_requested:
    wait_for_event()

if cancellation_requested:
    exit_wait_loop()
else:
    take_work()
~~~

### 6.2. Spurious wake-up

Một số condition primitive cho phép waiter thức dậy dù predicate chưa đúng. Vì vậy cần kiểm tra lại predicate trong vòng lặp, không giả định một lần wake-up đồng nghĩa có work hoặc cancellation.

### 6.3. Wake-up cần idempotent

Cancellation có thể được gửi nhiều lần từ timeout, parent scope và shutdown. Cơ chế wake-up nên chịu được nhiều signal mà không làm hỏng state, release tài nguyên hai lần hoặc tạo nhiều callback cleanup.

## 7. Đánh thức thread đang chờ condition hoặc event

Với condition variable, thread thường chờ predicate dưới một mutex. Khi cancellation xảy ra, cần thay đổi predicate hoặc cancellation state dưới cơ chế đồng bộ phù hợp rồi notify waiter.

Ví dụ khái niệm:

~~~text
cancel():
    lock(state_mutex)
    cancelled = true
    unlock(state_mutex)
    notify_all(condition)

worker():
    lock(state_mutex)
    while queue_is_empty and not cancelled:
        condition.wait(state_mutex)
    if cancelled:
        unlock(state_mutex)
        cleanup_and_exit()
    item = take_item()
    unlock(state_mutex)
    process(item)
~~~

### 7.1. Notify một hay tất cả?

- Notify một waiter khi chỉ một waiter có thể nhận một item.
- Notify tất cả khi cancellation áp dụng cho toàn bộ waiter hoặc predicate chung đã thay đổi để mọi waiter cần kiểm tra lại.

Notify quá rộng có thể tạo wake-up storm; notify quá hẹp có thể để một số waiter ngủ vô hạn. Chọn theo semantics của queue và cancellation scope.

### 7.2. Tránh lost wake-up

Nếu thread kiểm tra predicate, rồi cancellation xảy ra trước khi thread thực sự đi vào wait, signal có thể bị mất nếu thao tác kiểm tra và wait không được đồng bộ đúng.

Condition variable cần dùng cùng mutex theo protocol của primitive; event primitive có trạng thái đã set thường có semantics khác. Không tự xây protocol từ sleep và flag mà không xử lý race giữa check và wait.

## 8. Đánh thức worker đang chờ queue

Worker pool thường có worker chờ queue khi không có công việc. Khi shutdown hoặc cancellation toàn pool:

1. Đánh dấu queue/pool đang đóng.
2. Ngừng nhận công việc mới.
3. Notify worker đang chờ.
4. Worker thức dậy, kiểm tra trạng thái đóng/hủy.
5. Worker xử lý hoặc từ chối item còn lại theo policy.
6. Worker thoát và báo completion.

### 8.1. Sentinel item

Một số queue dùng sentinel hoặc poison item để báo worker dừng. Cách này cần đủ sentinel cho số worker, hoặc một worker nhận sentinel rồi truyền tiếp theo protocol. Nếu queue đầy, thao tác đưa sentinel vào có thể bị block; shutdown cần cơ chế riêng để bảo đảm wake-up.

### 8.2. Closeable queue

Một queue có trạng thái closed có thể làm thao tác dequeue trả về trạng thái “không còn item và queue đã đóng”. Đây thường là cách rõ ràng hơn việc dùng một item đặc biệt có thể trùng với dữ liệu hợp lệ.

### 8.3. Drain hay discard?

Khi shutdown, queue có thể:

- Drain: tiếp tục xử lý item đã nhận tới deadline.
- Discard: bỏ item chưa bắt đầu và trả trạng thái cancelled.
- Persist: ghi lại item để worker khác xử lý sau.
- Requeue: đưa item chưa hoàn tất về queue theo semantics.

Policy phải phù hợp với loại công việc và bảo đảm không mất hoặc thực hiện trùng side effect ngoài ý muốn.

## 9. Hủy thao tác I/O đang chờ

I/O có thể block ở file, socket, pipe, device hoặc API của hệ điều hành. Cách hủy phụ thuộc loại I/O và nền tảng:

- Cancellation API của I/O subsystem.
- Cancel handle/request nếu API hỗ trợ.
- Shutdown một phía của socket.
- Đóng handle để làm operation đang chờ kết thúc theo semantics nền tảng.
- Dùng non-blocking I/O và event loop để quản lý cancellation.
- Deadline hoặc timeout có giới hạn.

### 9.1. Đóng socket có thể đánh thức read/write

Trong một số nền tảng, đóng hoặc shutdown socket làm thao tác đang chờ trả về lỗi hoặc trạng thái EOF. Nhưng hành vi chính xác phụ thuộc OS, loại socket, ownership và API đang dùng.

Không nên đóng một handle dùng chung nếu operation khác vẫn sở hữu hoặc đang sử dụng nó.

### 9.2. Cancel request không bảo đảm thiết bị đã dừng

Một API có thể báo cancellation request được chấp nhận nhưng thiết bị hoặc kernel operation vẫn hoàn tất sau đó. Caller cần xử lý completion race và xác định buffer/resource còn được sử dụng tới khi nào.

### 9.3. Buffer lifetime

Nếu I/O API giữ pointer tới buffer sau khi caller gửi cancel, không được giải phóng hoặc tái sử dụng buffer trước khi completion/cancellation được xác nhận theo hợp đồng API.

Đây là lỗi phổ biến gây use-after-free hoặc ghi đè dữ liệu khi cancellation không đồng nghĩa completion.

## 10. Hủy future, promise và task đang chờ

Một task có thể chờ kết quả từ future/promise hoặc một task khác. Khi parent bị hủy:

- Waiter cần được đánh thức.
- Future có thể chuyển sang trạng thái cancelled.
- Producer có thể nhận cancellation nếu nó thuộc cùng scope.
- Nếu future đại diện operation dùng chung, chỉ waiter hiện tại có thể bị hủy.

### 10.1. Cancel waiter và cancel producer khác nhau

Hủy việc chờ kết quả không nhất thiết hủy công việc tạo ra kết quả. Một caller có thể không còn cần kết quả nhưng producer vẫn đang phục vụ caller khác.

API nên phân biệt:

- Cancel wait/subscription.
- Cancel underlying operation.
- Cancel toàn bộ task scope.

### 10.2. Completion và cancellation race

Operation có thể hoàn tất đúng lúc cancellation đến. Runtime cần quy tắc xác định trạng thái cuối:

- Nếu completion đã commit trước, trả kết quả hoàn tất.
- Nếu cancellation thắng trước điểm commit, operation có thể kết thúc cancelled.
- Nếu cả hai cùng xảy ra, một cơ chế đồng bộ phải chọn một terminal state duy nhất.

Không để cùng một operation vừa báo completed vừa chạy cleanup như cancelled.

### 10.3. Callback cancellation

Callback đăng ký khi token bị hủy cần có quy tắc:

- Callback chạy đồng bộ hay trên executor khác.
- Callback có thể được gọi ngay khi đăng ký nếu token đã bị hủy không.
- Callback có thể chạy đồng thời với operation không.
- Cách unregister và lifetime của callback.
- Callback lỗi được xử lý thế nào.

Không nên thực hiện cleanup nặng hoặc blocking bên trong callback nếu callback được gọi trên thread nhạy cảm.

## 11. Cancellation trong event loop và coroutine

Event loop thường quản lý nhiều task trên một hoặc một số thread. Task có thể bị suspend tại await/yield. Cancellation cần được đưa tới task và được quan sát tại điểm suspend hoặc checkpoint do runtime quy định.

### 11.1. Cooperative cancellation trong coroutine

Một coroutine có thể kiểm tra cancellation khi:

- Await một operation có hỗ trợ cancellation.
- Gọi checkpoint tường minh.
- Nhận exception hoặc trạng thái cancellation do runtime inject tại điểm suspend.

Nếu coroutine chạy vòng lặp CPU-bound không yield và không kiểm tra token, event loop có thể không có cơ hội xử lý cancellation hoặc task khác.

### 11.2. Cancellation masking hoặc shielding

Một số runtime cho phép trì hoãn cancellation trong một đoạn critical cleanup. Điều này hữu ích khi cần hoàn tất thao tác ngắn để giữ invariant, nhưng vùng shield phải nhỏ và có giới hạn.

Nếu shield toàn bộ operation hoặc chờ vô hạn bên trong shield, shutdown có thể không bao giờ kết thúc.

### 11.3. Không nuốt cancellation

Nếu code bắt mọi exception rồi bỏ qua cancellation, parent có thể nghĩ child vẫn đang chạy bình thường. Khi xử lý cancellation, cần hoàn tất cleanup rồi truyền trạng thái hủy lên theo contract của runtime/API.

## 12. Deadline và timeout như nguồn cancellation

Deadline là thời điểm tuyệt đối mà operation phải hoàn tất; timeout là khoảng thời gian chờ tối đa được tính từ một mốc.

Deadline có thể được truyền xuống các dependency để tránh mỗi tầng chờ lâu hơn tổng ngân sách của request.

### 12.1. Dùng deadline tổng thay vì timeout độc lập không giới hạn

Ví dụ request có deadline 2 giây:

- Queue wait: tối đa phần thời gian còn lại.
- Database call: tối đa phần thời gian còn lại.
- Remote call: tối đa phần thời gian còn lại.
- Serialization/response: vẫn cần thời gian để hoàn tất.

Nếu mỗi tầng tự đặt timeout 2 giây, tổng request có thể kéo dài nhiều lần 2 giây.

### 12.2. Propagate remaining budget

Khi gọi dependency, tính remaining time từ deadline tổng rồi truyền xuống. Nếu không còn ngân sách, từ chối bắt đầu operation mới.

Trong hệ thống phân tán, không nên truyền monotonic timestamp của host này như wall-clock deadline cho host khác. Có thể truyền deadline theo protocol hoặc remaining duration với quy tắc giảm trừ thời gian truyền.

### 12.3. Timeout không đồng nghĩa cancellation đã hoàn tất

Timeout ở caller chỉ có nghĩa caller ngừng chờ theo policy. Operation phía dưới có thể vẫn chạy nếu cancellation không được truyền hoặc không được hỗ trợ. Cần theo dõi operation còn active và giữ resource accounting tới khi nó thực sự kết thúc.

## 13. Cancellation và graceful shutdown

Graceful shutdown là quy trình ngừng nhận công việc mới, cho công việc đang chạy cơ hội hoàn tất trong một khoảng thời gian, sau đó yêu cầu hủy phần còn lại.

Một trình tự thường gặp:

1. Đánh dấu service đang draining.
2. Ngừng nhận request/job mới.
3. Đánh thức accept loop và worker đang chờ để chúng biết trạng thái shutdown.
4. Chờ operation đang chạy hoàn tất trong grace period.
5. Gửi cancellation tới operation còn lại.
6. Đánh thức waiter và truyền cancellation xuống dependency.
7. Chờ cleanup và terminal state trong deadline cuối.
8. Đóng resource còn lại theo ownership.
9. Báo process hoàn tất shutdown.

### 13.1. Drain và cancel là hai phase khác nhau

Drain cho operation đã nhận cơ hội hoàn tất. Cancel yêu cầu operation dừng. Nếu gửi cancellation ngay khi bắt đầu shutdown, request hợp lệ có thể bị hủy dù còn đủ thời gian hoàn tất.

Policy cần xác định loại công việc nào được drain, loại nào hủy ngay và thời hạn cho từng nhóm.

### 13.2. Wake-up waiter khi shutdown

Worker đang chờ queue, event loop đang chờ event hoặc thread đang chờ condition cần được đánh thức khi service chuyển sang draining/stopping. Nếu không, shutdown coordinator có thể chờ worker mãi dù không còn việc.

### 13.3. Grace period và hard deadline

Grace period cho cleanup bình thường. Hard deadline là giới hạn cuối để supervisor có thể terminate process/container nếu operation không dừng.

Hard termination cần được xem là fallback; dữ liệu bền vững phải có recovery path vì cleanup trong process có thể không chạy.

## 14. Cleanup an toàn sau cancellation

Khi operation nhận cancellation, nó thường cần:

- Ngừng nhận thêm work.
- Không bắt đầu side effect mới.
- Hoàn tất hoặc rollback critical section theo contract.
- Hủy hoặc đóng operation con.
- Đóng file/socket/handle do nó sở hữu.
- Release lock và reservation.
- Hoàn tất hoặc abort transaction.
- Dọn file tạm và buffer.
- Ghi trạng thái terminal.

### 14.1. Cleanup phải có thứ tự

Nếu task con còn dùng connection, không nên đóng pool hoặc resource cha trước khi task con dừng. Một thứ tự khái quát:

1. Ngừng tạo child operation.
2. Hủy hoặc drain child operation.
3. Đợi child kết thúc hoặc tới deadline.
4. Release resource mà child dùng.
5. Đóng resource cha.

Thứ tự chính xác phụ thuộc dependency graph và ownership.

### 14.2. Cleanup phải idempotent

Cancellation có thể được gửi nhiều lần hoặc cleanup có thể được gọi từ nhiều đường lỗi. Cleanup nên chịu được gọi lặp mà không:

- Release cùng resource hai lần.
- Commit transaction hai lần.
- Xóa file thuộc operation khác.
- Trả quota nhiều lần.
- Đóng handle đã được chuyển ownership.

### 14.3. Cleanup cũng cần budget

Một operation có thể cần flush, rollback, close hoặc persist checkpoint. Cleanup không nên kéo dài vô hạn. Cần deadline riêng hoặc budget nằm trong shutdown grace period.

Nếu cleanup thất bại, ghi lại trạng thái để recovery/reconciliation xử lý sau; không giả vờ operation đã cleanup thành công.

## 15. Cancellation safety và critical section

Cancellation có thể đến ở bất kỳ thời điểm nào. Operation cần xác định điểm nào an toàn để dừng.

Ví dụ một cập nhật:

~~~text
read current value
compute next value
write next value
publish completion
~~~

Nếu cancellation xảy ra giữa write và publish, caller có thể không biết dữ liệu đã được cập nhật hay chưa.

### 15.1. Transaction boundary

Nếu các bước cần atomicity, dùng transaction hoặc cơ chế commit rõ ràng. Cancellation trước commit có thể abort; sau commit cần trả trạng thái completed hoặc thực hiện compensation nếu nghiệp vụ yêu cầu.

### 15.2. Cancellation point và invariant

Không nên kiểm tra cancellation ở giữa một invariant đang được cập nhật nếu không có rollback. Có thể defer cancellation tới sau khi hoàn tất critical section ngắn.

### 15.3. Cancellation trong lock

Nếu operation bị hủy khi đang giữ lock, cần bảo đảm lock được release và dữ liệu được đưa về trạng thái hợp lệ. RAII, defer/finally hoặc ownership guard có thể hỗ trợ, nhưng chúng không tự giải quyết side effect bên ngoài.

## 16. Race giữa cancellation và resource acquisition

Một race phổ biến:

1. Operation kiểm tra token chưa bị hủy.
2. Cancellation xảy ra.
3. Operation acquire connection hoặc tạo task con.
4. Operation mới bắt đầu dù parent đã bị hủy.

Để tránh, cần phối hợp kiểm tra cancellation với việc reserve/acquire resource và xác định ownership.

### 16.1. Kiểm tra trước và sau thao tác có thể block

Một pattern đơn giản:

~~~text
throw_if_cancelled()
resource = acquire_with_deadline()
if cancellation_requested:
    release(resource)
    exit_cancelled()
use(resource)
~~~

Tốt hơn nữa là API acquire nhận token/deadline và tự xử lý race. Kiểm tra sau acquire giúp thu hồi resource nếu cancellation đến trong lúc acquire.

### 16.2. Resource handoff

Nếu operation chuyển resource cho task khác, phải xác định chính xác thời điểm ownership đổi. Cancellation của owner cũ không được đóng resource mà owner mới đã nhận.

### 16.3. Release exactly once

Dùng state machine hoặc ownership guard để bảo đảm resource chỉ được release một lần trong các race giữa completion, timeout, cancellation và error.

## 17. Cancellation trong hệ thống phân tán

Trong hệ thống nhiều service, cancellation phải đi qua network và có thể bị mất, trễ hoặc tới sau khi operation đã hoàn tất.

Một request có thể có:

- Client deadline.
- Gateway timeout.
- Service A cancellation.
- RPC cancellation tới Service B.
- Database query cancellation.
- Background job cancellation.

### 17.1. Truyền deadline và cancellation context

Protocol có thể mang deadline, cancellation signal hoặc request ID. Mỗi service cần:

- Nhận biết caller đã hủy.
- Chuyển cancellation xuống operation con.
- Hủy RPC/query nếu hỗ trợ.
- Không bắt đầu side effect mới sau cancellation checkpoint.
- Báo trạng thái operation rõ ràng.

### 17.2. Cancellation message có thể đến muộn

Service B có thể hoàn tất trước khi nhận cancellation từ A. Khi đó B cần trả kết quả completed hoặc trạng thái đã commit; A không nên giả định cancellation đã ngăn side effect.

Request ID và idempotency key giúp caller truy vấn kết quả hoặc tránh thực hiện trùng.

### 17.3. Cancellation không phải distributed rollback

Gửi cancellation tới nhiều service không tạo thành transaction atomic. Một service có thể đã commit, service khác chưa chạy, service thứ ba đang cleanup. Workflow cần saga/compensation hoặc trạng thái tiến trình bền vững nếu yêu cầu phục hồi toàn cục.

### 17.4. Operation mồ côi

Nếu caller timeout nhưng worker phía server không nhận được cancellation, operation có thể tiếp tục chạy mà không còn người chờ kết quả. Cần deadline phía server, lease, orphan detection hoặc job ownership để giới hạn lifetime.

## 18. Retry sau cancellation

Không phải mọi cancellation đều có thể retry ngay:

- Caller cancellation thường không nên tự retry.
- Deadline exceeded có thể retry nếu còn deadline tổng và lỗi có tính tạm thời.
- Shutdown cancellation có thể được queue/persist để chạy ở instance khác.
- Resource budget exceeded cần giảm tải hoặc thay đổi input trước khi thử lại.
- Operation có side effect chưa rõ trạng thái cần reconciliation trước khi retry.

### 18.1. Retry budget và backoff

Retry cần có giới hạn số lần, deadline, backoff và jitter. Nếu mọi caller retry ngay khi server quá tải, cancellation và timeout có thể tạo retry storm.

### 18.2. Idempotency

Nếu operation có thể đã commit trước khi cancellation được xử lý, retry cần idempotency key hoặc kiểm tra trạng thái để tránh duplicate side effect.

## 19. Ví dụ: hủy request đang chờ database và worker queue

Một API nhận request, đưa task vào queue, worker lấy task rồi chờ connection database. Client ngắt kết nối trước khi query bắt đầu.

Một flow cancellation có thể là:

1. API nhận disconnect hoặc request deadline.
2. Request scope đánh dấu cancellation.
3. Queue waiter được đánh thức hoặc item chưa chạy được loại bỏ theo policy.
4. Nếu worker đã nhận task, worker quan sát token.
5. Nếu đang chờ connection, pool acquire được hủy hoặc kết thúc theo deadline.
6. Nếu query đã chạy, gửi query cancellation nếu driver/database hỗ trợ.
7. Worker đợi query completion/cancel acknowledgement.
8. Worker release connection, buffer và quota.
9. Task chuyển sang terminal state và báo parent.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API / Request scope
    participant Q as Work queue
    participant W as Worker
    participant P as Connection pool
    participant D as Database
    C->>A: Submit request
    A->>Q: Enqueue task with cancellation context
    Q->>W: Worker takes task
    W->>P: Acquire connection with deadline
    C--xA: Disconnect / cancel
    A->>Q: Cancel queued work and wake waiters
    A->>W: Propagate cancellation
    W->>P: Cancel pending acquire
    opt Query already started
        W->>D: Request query cancellation
        D-->>W: Query completion/cancel result
    end
    W->>P: Release connection
    W-->>A: Report terminal state
~~~

Nếu database không hỗ trợ hủy query đang chạy, worker vẫn cần deadline và policy theo dõi operation; không được release connection hoặc quota khi query còn sử dụng chúng.

## 20. Đo lường và chẩn đoán

Cancellation cần được quan sát từ lúc request được phát tới khi operation thực sự kết thúc.

| Chỉ số | Ý nghĩa |
| --- | --- |
| Cancellation requested | Số yêu cầu hủy được phát |
| Cancellation observed | Số operation đã nhận biết hủy |
| Cancellation latency | Thời gian từ request tới khi operation dừng |
| Wake-up latency | Thời gian từ signal tới khi waiter chạy lại |
| Active operations after cancel | Operation vẫn còn chạy sau khi caller hủy |
| Cancellation reason | Caller, deadline, shutdown, parent hoặc budget |
| Cleanup duration | Thời gian đóng/release/rollback |
| Cleanup failures | Số cleanup không hoàn tất |
| Orphan operation count | Operation không còn caller nhưng vẫn chạy |
| Resource release delay | Thời gian từ cancel tới khi resource được trả |
| Shutdown drain duration | Thời gian drain và cancel khi shutdown |
| Late completion count | Operation hoàn tất sau khi cancellation đã được gửi |

### 20.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Shutdown treo dù không còn request mới | Worker đang ngủ ở queue/condition chưa được đánh thức | Kiểm tra wake-up protocol và pool state |
| Caller timeout nhưng CPU vẫn cao | Operation nền không nhận cancellation | Theo dõi active operation sau timeout |
| Connection không được trả sau cancel | Query vẫn chạy hoặc cleanup không tới | Kiểm tra driver cancellation và completion |
| Task con tiếp tục sau parent | Cancellation không được propagate hoặc child là shared task | Kiểm tra ownership và task scope |
| Một số waiter không thoát | Lost wake-up hoặc chỉ notify một waiter | Kiểm tra predicate, mutex và notify policy |
| Cleanup chạy hai lần | Nhiều nguồn cancel hoặc completion race | Kiểm tra terminal state và exactly-once release |
| Worker bị treo trong I/O | API không hỗ trợ cancel hoặc handle không được đánh thức | Kiểm tra I/O cancellation semantics |
| Side effect bị lặp sau retry | Operation đã commit trước cancellation acknowledgement | Kiểm tra idempotency và operation status |
| Service shutdown quá deadline | Cleanup không giới hạn hoặc dependency không phản hồi | Đo từng phase và đặt hard deadline |
| Quota được release quá sớm | Caller timeout bị hiểu nhầm là operation đã dừng | Theo dõi terminal state và resource ownership |

### 20.2. Quy trình điều tra

1. Xác định nguồn cancellation và thời điểm phát.
2. Tìm operation/task scope nhận yêu cầu.
3. Theo dõi cancellation tới từng child và dependency.
4. Xác định operation đang chạy, runnable hay blocked.
5. Kiểm tra primitive đang chờ và cơ chế wake-up.
6. Xác nhận waiter đã thức và quan sát cancellation.
7. Kiểm tra operation đã đạt terminal state chưa.
8. Xác minh cleanup, resource release và side effect.
9. Đối chiếu timeout, shutdown deadline và late completion.
10. Reproduce race bằng test có kiểm soát.

## 21. Kiểm thử cancellation và shutdown

Không chỉ kiểm thử hủy một task đang chạy CPU. Cần kiểm tra từng loại wait và các race ở ranh giới resource.

Các tình huống:

- Hủy task đang chạy vòng lặp CPU-bound.
- Hủy worker đang chờ queue rỗng.
- Hủy thread đang chờ condition/event.
- Hủy operation đang chờ connection pool.
- Hủy socket read/write.
- Hủy future trước và sau khi producer hoàn tất.
- Cancellation đồng thời với resource acquisition.
- Cancellation đồng thời với commit.
- Parent cancel khi child đang cleanup.
- Shutdown khi queue có item và worker đang active.
- Gửi cancellation nhiều lần.
- Cancellation callback đăng ký trước và sau khi token đã bị hủy.
- Dependency không hỗ trợ cancellation.
- Caller timeout nhưng server operation tiếp tục.

### 21.1. Assertions quan trọng

Sau mỗi test, xác minh:

- Operation đạt đúng một terminal state.
- Waiter được đánh thức trong deadline.
- Không còn worker/task mồ côi ngoài policy.
- Lock, connection, buffer, handle và quota được release đúng một lần.
- Không có side effect trùng.
- Queue/pool vẫn nhận công việc mới.
- Shutdown hoàn tất trong grace period hoặc hard deadline.

### 21.2. Fault injection

Có thể mô phỏng dependency chậm, I/O không hoàn tất, callback lỗi, worker bị pause hoặc event bị gửi trễ. Mục tiêu là kiểm tra cancellation trong điều kiện bất lợi, không chỉ trên đường chạy bình thường.

## 22. Các nguyên tắc thiết kế an toàn

- **Xác định ownership:** biết operation nào thuộc scope nào và ai có quyền hủy.
- **Lan truyền có chủ đích:** truyền cancellation tới child và dependency thuộc operation.
- **Kết hợp signal với wake-up:** flag đơn thuần không đánh thức waiter đang ngủ.
- **Dùng checkpoint an toàn:** kiểm tra cancellation ở ranh giới không phá invariant.
- **Đánh thức mọi waiter cần thiết:** chọn notify-one/all theo semantics.
- **Dùng deadline tổng:** truyền remaining budget xuống dependency.
- **Phân biệt cancel wait với cancel producer:** đặc biệt với shared future/task.
- **Giữ resource tới terminal state:** caller timeout không có nghĩa operation đã dừng.
- **Cleanup idempotent:** chịu được cancel lặp và completion race.
- **Bảo vệ buffer lifetime:** chờ I/O completion/cancel acknowledgement trước khi reuse buffer.
- **Không force-stop thread tùy tiện:** dùng cooperative cancellation và process boundary khi cần hard stop.
- **Có shutdown phases:** drain trước, cancel sau, hard terminate cuối cùng.
- **Xác minh side effect:** cancellation không tự rollback distributed operation.
- **Quan sát cancellation latency:** đo từ lúc phát tới lúc operation và resource thực sự kết thúc.

## 23. Những nhầm lẫn thường gặp

**“Đặt cờ cancelled là thread sẽ dừng.”** Không đúng. Thread cần kiểm tra cờ hoặc được đánh thức từ wait để quan sát nó.

**“Gửi cancellation nghĩa là operation đã kết thúc.”** Không đúng. Đó có thể chỉ là request; cần acknowledgement hoặc terminal state.

**“Đánh thức waiter là đủ.”** Không đúng. Waiter phải kiểm tra cancellation/predicate và đi theo đường cleanup phù hợp.

**“Hủy caller thì luôn hủy được shared task.”** Không đúng. Caller có thể chỉ sở hữu việc chờ kết quả, không sở hữu operation chung.

**“Timeout ở client làm server dừng query.”** Không tự động. Cancellation phải được truyền và database/driver phải hỗ trợ.

**“Cancellation tự rollback side effect.”** Không đúng. Transaction hoặc compensation cần được thiết kế riêng.

**“Có thể force-kill thread để shutdown nhanh.”** Không an toàn nếu thread đang giữ lock hoặc cập nhật trạng thái.

**“Notify một waiter luôn đủ cho shutdown.”** Không nếu mọi worker đang chờ và tất cả đều phải thoát.

**“Release resource ngay khi caller timeout.”** Không nếu operation vẫn dùng resource đó.

**“Cleanup có thể chạy vô hạn vì đây là bước cuối.”** Không. Shutdown cần deadline và recovery cho cleanup thất bại.

## 24. Tự kiểm tra

**Câu 1.** Cancellation request khác cancelled state thế nào?

**Trả lời:** Request là yêu cầu dừng đã được phát; cancelled state chỉ đúng khi operation thực sự kết thúc theo đường hủy hoặc runtime xác nhận terminal state tương ứng.

**Câu 2.** Vì sao chỉ đổi cancellation flag không đủ?

**Trả lời:** Thread đang block có thể không chạy để đọc flag. Cần wake-up primitive hoặc cancellation-aware wait.

**Câu 3.** Cancellation propagation nên theo nguyên tắc nào?

**Trả lời:** Theo ownership và dependency của operation; child thuộc scope thường nhận cancellation từ parent, còn shared task cần policy riêng.

**Câu 4.** Vì sao cần phân biệt cancel waiter với cancel producer?

**Trả lời:** Một operation có thể được nhiều caller dùng chung; một caller không còn chờ không có nghĩa producer không còn cần thiết cho caller khác.

**Câu 5.** Vì sao condition waiter cần kiểm tra predicate trong vòng lặp?

**Trả lời:** Có thể có spurious wake-up hoặc một thread khác lấy work trước; wake-up không bảo đảm điều kiện mong đợi đã đúng.

**Câu 6.** Khi hủy I/O, vì sao không được giải phóng buffer ngay?

**Trả lời:** Kernel hoặc device có thể vẫn đang sử dụng buffer cho tới khi completion/cancellation được xác nhận theo API contract.

**Câu 7.** Graceful shutdown khác cancellation thế nào?

**Trả lời:** Graceful shutdown thường ngừng nhận việc mới và drain công việc đang chạy trước; cancellation yêu cầu phần còn lại dừng khi hết grace period hoặc theo policy.

**Câu 8.** Vì sao timeout không chứng minh server đã dừng operation?

**Trả lời:** Caller có thể ngừng chờ trong khi operation phía server vẫn chạy; cần propagate cancellation và xác nhận terminal state.

**Câu 9.** Vì sao cleanup phải idempotent?

**Trả lời:** Cancellation có thể được gửi nhiều lần hoặc race với completion/error; cleanup lặp không được release hoặc commit tài nguyên hai lần.

**Câu 10.** Cancellation có tự rollback side effect ở nhiều service không?

**Trả lời:** Không. Các service có thể ở trạng thái khác nhau; cần transaction, compensation, idempotency hoặc reconciliation.

**Ghi nhớ:** Cancellation là yêu cầu dừng, còn operation chỉ thực sự cancelled khi đã quan sát yêu cầu, được đánh thức nếu đang chờ, cleanup và đi tới terminal state. Lan truyền theo ownership/task scope; phân biệt hủy waiter với hủy producer dùng chung. Kết hợp cancellation signal với wake-up cho queue, condition, future và I/O; giữ buffer/resource tới khi completion được xác nhận. Graceful shutdown nên drain trước rồi cancel phần còn lại trong deadline. Cancellation không tự rollback side effect; cleanup phải idempotent, có giới hạn và được kiểm tra bằng test race/fault injection. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
