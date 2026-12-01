# Xác định quy trình dừng, tiếp tục và thu hồi tác vụ an toàn

Một tác vụ bất đồng bộ có thể chạy trong vài giây hoặc nhiều giờ: xử lý batch, đồng bộ dữ liệu, tạo báo cáo, gửi thông báo, import file hoặc thực hiện workflow nhiều bước. Trong lúc tác vụ đang chạy, người vận hành có thể cần dừng để bảo trì, tạm hoãn khi dependency quá tải, tiếp tục sau khi khắc phục hoặc hủy vì yêu cầu nghiệp vụ đã thay đổi.

Các thao tác này có vẻ đơn giản nhưng có thể xảy ra đúng lúc worker đang ghi dữ liệu, gửi request tới hệ thống ngoài, giữ lease hoặc xử lý message. Nếu dừng process đột ngột, tác vụ có thể để lại dữ liệu một phần, giữ tài nguyên, mất checkpoint hoặc chạy trùng khi được giao lại. Nếu tiếp tục từ checkpoint sai, hệ thống có thể bỏ sót hoặc lặp side effect. Nếu thu hồi một tác vụ đã được giao cho worker khác, hai worker có thể cùng thực hiện.

Thiết kế vận hành cần xác định rõ **stop, pause, resume và cancel/revoke** có ý nghĩa gì đối với từng loại tác vụ, trạng thái dữ liệu và tài nguyên. Quy trình phải phối hợp giữa scheduler, queue, worker, workflow engine và dependency; hỗ trợ dừng có kiểm soát, tiếp tục từ điểm an toàn, thu hồi quyền thực thi và xác minh kết quả sau thao tác.

## 1. Phân biệt stop, pause, resume, cancel và revoke

Các nền tảng có thể dùng thuật ngữ khác nhau. Dịch vụ cần định nghĩa semantics trong API, runbook và giao diện vận hành.

| Thao tác | Ý nghĩa vận hành | Kết quả mong đợi |
|---|---|---|
| Stop | Yêu cầu tiến trình hiện tại ngừng nhận hoặc ngừng xử lý thêm công việc | Worker dừng ở điểm an toàn hoặc thoát sau khi hoàn tất bước không thể ngắt |
| Pause | Tạm đình chỉ tiến độ của tác vụ, giữ trạng thái để có thể tiếp tục | Không thực hiện bước nghiệp vụ tiếp theo; checkpoint và trạng thái được lưu bền vững |
| Resume | Cho phép tác vụ đã pause tiếp tục từ trạng thái đã xác minh | Chỉ một execution hợp lệ tiếp tục, không lặp side effect |
| Cancel | Đánh dấu yêu cầu nghiệp vụ không còn cần hoàn tất | Tác vụ chuyển sang trạng thái hủy; bước đang chạy được xử lý theo chính sách cancellation |
| Revoke | Thu hồi quyền hoặc lease thực thi để worker hiện tại không còn được phép commit kết quả | Worker cũ không thể tiếp tục ghi; quyền có thể được cấp lại an toàn |
| Force terminate | Chấm dứt process hoặc execution ngay lập tức | Chỉ dùng khi graceful stop không thể hoàn tất và đã đánh giá rủi ro |

Stop thường mô tả hành động đối với worker hoặc tiến trình; pause/resume mô tả vòng đời nghiệp vụ của tác vụ; cancel thể hiện quyết định không tiếp tục mục tiêu; revoke thu hồi quyền thực thi. Không nên dùng một endpoint stop cho tất cả semantics nếu caller không thể biết kết quả.

Một tác vụ bị pause không đồng nghĩa đã cancel. Một worker bị stop cũng không nhất thiết làm tác vụ bị cancel: scheduler có thể giao lại tác vụ sau đó. Force terminate có thể để trạng thái execution chưa xác định nếu process chết đúng lúc commit hoặc gọi dependency.

## 2. Mô hình hóa vòng đời tác vụ bằng state machine

Trước khi xây dựng thao tác điều khiển, cần xác định các trạng thái hợp lệ và chuyển tiếp được phép.

Một state machine tham khảo:

| Trạng thái | Ý nghĩa | Chuyển tiếp thường gặp |
|---|---|---|
| Queued | Đã tiếp nhận và đang chờ worker | Running, Cancelled |
| Running | Worker đang thực thi | PauseRequested, CancelRequested, Succeeded, Failed |
| PauseRequested | Đã nhận yêu cầu pause, chờ điểm an toàn | Paused, Failed |
| Paused | Tiến độ được lưu và không thực thi tiếp | ResumeRequested, Cancelled |
| ResumeRequested | Đã yêu cầu tiếp tục, chờ cấp quyền thực thi | Running, Paused |
| CancelRequested | Đã nhận yêu cầu hủy, đang hoàn tất hoặc bù bước hiện tại | Cancelled, CompensationRequired, Failed |
| CompensationRequired | Cần xử lý tác dụng phụ đã xảy ra trước khi kết thúc | Compensating, ManualReview |
| Compensating | Đang chạy hành động bù | Cancelled, ManualReview, Failed |
| Succeeded | Hoàn tất thành công | Trạng thái kết thúc |
| Failed | Một execution thất bại; task có thể retry nếu policy cho phép | RetryScheduled hoặc trạng thái kết thúc |
| RetryScheduled | Đang chờ thời điểm retry tiếp theo | Queued, Cancelled |
| Cancelled | Đã hủy và xác minh không còn công việc cần tiếp tục | Trạng thái kết thúc |
| ManualReview | Cần người có thẩm quyền xác minh hoặc xử lý | Resume, Compensating, Cancelled |

Luồng rút gọn:

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Queued --> Cancelled: Cancel
    Running --> PauseRequested: Pause
    PauseRequested --> Paused: Safe checkpoint
    Running --> CancelRequested: Cancel
    CancelRequested --> Cancelled: No outstanding side effect
    CancelRequested --> CompensationRequired: Side effect needs compensation
    CancelRequested --> Failed: Cancellation handling failed
    CompensationRequired --> Compensating
    Compensating --> Cancelled: Compensation verified
    Compensating --> ManualReview: Compensation uncertain
    Paused --> ResumeRequested: Resume
    Paused --> Cancelled: Cancel
    ResumeRequested --> Running: Lease acquired
    Running --> Succeeded
    Running --> Failed
    Failed --> RetryScheduled: Retry allowed
    RetryScheduled --> Queued: Retry due
~~~

State machine thực tế cần quy định cả transition bị từ chối. Ví dụ, không cho resume một tác vụ đã Succeeded hoặc Cancelled; không cho hai lệnh resume đồng thời tạo hai execution; không cho cancel một tác vụ đã hoàn tất thay đổi kết quả lịch sử.

Trạng thái phải được lưu bền vững và thay đổi bằng thao tác có kiểm soát. Không suy ra trạng thái chỉ từ việc worker process còn sống hay queue còn message.

## 3. Xác định điểm dừng an toàn

Không phải mọi đoạn code đều có thể bị ngắt ngay lập tức. Một tác vụ có thể đang:

- Đọc một batch dữ liệu.
- Ghi transaction database.
- Upload object hoặc ghi file.
- Gửi request tới payment/email provider.
- Publish message.
- Cập nhật nhiều bản ghi theo thứ tự.
- Giữ lock, lease hoặc tài nguyên tạm.

**Safe stopping point (điểm dừng an toàn)** là điểm mà tác vụ có thể ngừng mà không để lại trạng thái dữ liệu không hợp lệ hoặc mất thông tin cần thiết để tiếp tục.

Một điểm dừng phù hợp thường có:

1. Đơn vị công việc hiện tại đã hoàn tất hoặc được rollback.
2. Không còn transaction mở hoặc tài nguyên cần giải phóng.
3. Side effect bên ngoài đã được ghi nhận hoặc có trạng thái chưa chắc chắn rõ ràng.
4. Checkpoint được lưu bền vững sau khi kết quả của đơn vị công việc đã commit.
5. Lease/ownership được cập nhật theo giao thức.
6. Trạng thái pause/cancel được ghi nhận cùng version để tránh race.

Không lưu checkpoint trước khi commit dữ liệu mà checkpoint mô tả. Nếu worker ghi checkpoint rồi chết trước khi ghi kết quả, lần resume có thể bỏ qua dữ liệu chưa được commit. Ngược lại, nếu kết quả đã commit nhưng checkpoint chưa lưu, tác vụ có thể xử lý lại; khi đó cần idempotency hoặc deduplication.

## 4. Cooperative cancellation thay vì ngắt process tùy tiện

Cooperative cancellation là cách worker định kỳ kiểm tra cancellation request hoặc nhận tín hiệu qua cơ chế an toàn, sau đó tự dừng tại ranh giới có thể kiểm soát.

Một vòng xử lý có thể:

1. Đọc trạng thái tác vụ và cancellation token.
2. Bắt đầu một đơn vị công việc nhỏ.
3. Hoàn tất hoặc rollback đơn vị đó.
4. Lưu kết quả và checkpoint trong transaction phù hợp.
5. Kiểm tra pause/cancel request.
6. Nếu có yêu cầu, chuyển sang trạng thái tương ứng và giải phóng lease.
7. Nếu không, tiếp tục đơn vị tiếp theo.

Ví dụ pseudocode:

~~~text
while task.has_more_work():
    if cancellation.is_requested():
        task.persist_safe_checkpoint()
        task.release_execution_lease()
        task.mark_paused_or_cancelled()
        return

    batch = task.read_next_batch()
    process_batch(batch)
    commit_batch_and_checkpoint_atomically()
~~~

Đây là pseudocode, không phải một API cụ thể. Trong thực tế, commit_batch_and_checkpoint_atomically chỉ khả thi khi kết quả và checkpoint nằm trong cùng transaction resource. Nếu có nhiều hệ thống, cần outbox, idempotency hoặc reconciliation.

Không nên kiểm tra cancellation chỉ khi task bắt đầu. Một batch chạy nhiều phút cần có điểm kiểm tra giữa các batch hoặc thao tác có timeout phù hợp. Cũng không nên kiểm tra giữa một thao tác không thể rollback nếu chưa có cơ chế xử lý trạng thái không chắc chắn.

## 5. Graceful stop và shutdown worker

Khi triển khai phiên bản mới hoặc bảo trì node, orchestrator có thể gửi tín hiệu shutdown. Worker cần có quy trình graceful shutdown:

- Ngừng nhận task mới hoặc ngừng lấy message mới.
- Đánh dấu worker đang draining.
- Cho phép đơn vị công việc hiện tại hoàn tất trong grace period.
- Lưu checkpoint nếu tác vụ hỗ trợ pause/resume.
- Commit hoặc rollback transaction đang mở.
- Ack message chỉ sau khi kết quả đã được lưu an toàn.
- Giải phóng lease, lock và connection.
- Ghi nhận trạng thái shutdown và số task còn dang dở.
- Thoát trước khi hết termination grace period.

Nếu grace period hết, process có thể bị force kill. Vì vậy, thời gian xử lý tối đa cho một đơn vị công việc cần nhỏ hơn thời gian shutdown cho phép hoặc có khả năng bị retry an toàn.

Không ack message trước khi commit kết quả. Nếu worker ack rồi bị kill trước commit, broker có thể không giao lại message và công việc bị mất. Nếu commit rồi chết trước ack, message có thể được giao lại; consumer cần idempotent để không lặp side effect.

## 6. Pause một tác vụ đang chạy

Pause thường cần được thực hiện ở cấp task thay vì chỉ dừng process. Một quy trình an toàn:

1. Xác thực caller có quyền pause task.
2. Kiểm tra task hiện tại có hỗ trợ pause và trạng thái có cho phép không.
3. Ghi PauseRequested bằng conditional update hoặc compare-and-swap.
4. Thông báo tới worker đang giữ lease.
5. Worker hoàn tất đơn vị hiện tại và lưu checkpoint.
6. Worker giải phóng lease.
7. Coordinator xác minh không còn execution hợp lệ đang chạy.
8. Chuyển trạng thái sang Paused và trả kết quả cho caller.

API pause có thể trả về 202 Accepted với task ID và trạng thái PauseRequested vì việc dừng diễn ra bất đồng bộ. Chỉ trả Paused sau khi checkpoint và quyền thực thi đã được xác nhận.

Nếu worker không phản hồi trong timeout, coordinator cần xác định lease còn hiệu lực không, execution có thể vẫn commit hay không và có thể revoke an toàn không. Không nên đánh dấu Paused chỉ vì đã gửi tín hiệu.

### Pause ở cấp queue và pause ở cấp task

- Pause queue hoặc consumer group ngăn nhận thêm công việc; các task đang chạy có thể tiếp tục.
- Pause một task cụ thể yêu cầu coordinator tìm đúng execution và yêu cầu worker dừng tại điểm an toàn.
- Pause scheduler ngăn tạo hoặc dispatch task mới; không tự động pause task đã được giao.

Runbook phải phân biệt ba phạm vi này để người trực không vô tình dừng toàn bộ workload khi chỉ muốn tạm hoãn một task.

## 7. Resume từ checkpoint

Resume cần xác định checkpoint nào là điểm bắt đầu hợp lệ, dữ liệu liên quan có còn tồn tại và task có còn đáp ứng điều kiện nghiệp vụ.

Trước khi resume:

- Xác minh trạng thái hiện tại là Paused hoặc trạng thái được phép tiếp tục.
- Kiểm tra checkpoint version và schema tương thích với worker version.
- Xác minh kết quả của batch cuối cùng đã commit.
- Kiểm tra dependency, credential và quota đã sẵn sàng.
- Xác minh cancellation request cũ không còn hiệu lực.
- Cấp lease mới với fencing token hoặc execution generation mới.
- Chỉ cho một worker sở hữu task tại một thời điểm.

Checkpoint nên có:

- task ID và execution ID.
- checkpoint version.
- vị trí đã xử lý, ví dụ offset, cursor hoặc partition key.
- business sequence hoặc version.
- thời điểm và kết quả commit gần nhất.
- số lần retry và trạng thái từng bước.
- dữ liệu tối thiểu cần để tái tạo tiến độ.

Không lưu toàn bộ payload nhạy cảm vào checkpoint nếu có thể tham chiếu tới dữ liệu lưu trữ an toàn. Checkpoint cần có schema evolution plan vì worker version mới có thể phải đọc checkpoint do version cũ tạo.

## 8. Tránh hai worker cùng tiếp tục một task

Khi resume, hai request có thể tới gần như đồng thời hoặc worker cũ chưa dừng hẳn. Nếu không có cơ chế ownership, hai execution có thể cùng xử lý một dải dữ liệu.

Các cơ chế thường dùng:

- Conditional state transition: chỉ một request chuyển Paused sang ResumeRequested thành công.
- Unique active execution constraint: mỗi task chỉ có một execution active.
- Lease có thời hạn: worker phải gia hạn để chứng minh còn sở hữu.
- Fencing token: mỗi lần cấp quyền mới tăng generation; storage từ chối thao tác từ token cũ.
- Optimistic concurrency: update dựa trên version của task record.

Lease đơn thuần không luôn đủ. Worker cũ có thể bị pause do network partition nhưng vẫn chạy và tiếp tục ghi sau khi lease hết hạn. Fencing token giúp storage hoặc downstream kiểm tra worker có còn quyền thực thi hay không.

Nếu dependency bên ngoài không hỗ trợ fencing, cần bảo vệ side effect bằng idempotency key, operation ID hoặc adapter trung gian có thể xác minh execution generation.

## 9. Cancel và xử lý side effect

Cancel là yêu cầu không tiếp tục mục tiêu nghiệp vụ. Nó không tự động hoàn tác những việc đã xảy ra.

Ví dụ, một workflow tạo đơn đã:

1. Ghi đơn hàng.
2. Giữ hàng trong kho.
3. Gửi yêu cầu thanh toán.
4. Chưa nhận được phản hồi từ payment provider.

Nếu caller cancel ở bước 4, không thể kết luận thanh toán chưa xảy ra. Task có thể cần chuyển sang CompensationRequired hoặc ManualReview, tra cứu trạng thái provider và giải phóng hàng theo quy tắc.

Trước khi cancel:

- Xác định bước hiện tại và side effect đã hoàn tất.
- Kiểm tra tác vụ có hỗ trợ cancellation tại điểm này không.
- Xác định hành động bù cần thiết.
- Ghi cancellation request và actor.
- Thông báo worker và đợi kết quả dừng có kiểm soát.
- Xác minh không còn execution có quyền commit.
- Chỉ đánh dấu Cancelled sau khi trạng thái cuối được xác nhận.

Nếu tác vụ không thể hủy sau một điểm nghiệp vụ nhất định, API cần trả kết quả rõ như CancellationNotSupported hoặc ManualReviewRequired. Không trả success chỉ vì đã nhận request cancel.

## 10. Compensation không phải rollback tuyệt đối

Compensation là một nghiệp vụ mới nhằm xử lý tác dụng phụ đã xảy ra. Nó không đảm bảo đưa mọi hệ thống về đúng trạng thái ban đầu.

Ví dụ:

- Hủy reservation nếu chưa giao hàng.
- Hoàn tiền nếu provider xác nhận đã thu tiền.
- Gửi thông báo đính chính nếu email trước đó đã được gửi.
- Tạo adjustment record thay vì xóa lịch sử giao dịch.
- Đánh dấu batch cần đối soát nếu một phần dữ liệu đã được xuất sang hệ thống ngoài.

Mỗi compensation cần:

- Điều kiện được phép thực hiện.
- Idempotency key riêng.
- Trạng thái và retry policy.
- Giới hạn thời gian.
- Audit record và business reference.
- Cơ chế xử lý khi compensation thất bại hoặc không rõ kết quả.

Không đánh dấu task Cancelled trước khi các compensation bắt buộc hoàn tất hoặc được chuyển sang trạng thái manual review theo policy.

## 11. Thu hồi execution lease và quyền commit

Revoke có ý nghĩa thu hồi quyền thực thi khỏi worker hiện tại. Nó cần mạnh hơn việc chỉ gửi tín hiệu dừng.

Một quy trình revoke an toàn có thể:

1. Chuyển task sang trạng thái không cấp thêm work cho execution cũ.
2. Tăng execution generation hoặc fencing token.
3. Thu hồi/đánh dấu lease cũ không còn hợp lệ.
4. Yêu cầu worker cũ dừng và giải phóng tài nguyên.
5. Storage hoặc adapter từ chối commit từ generation cũ.
6. Xác minh execution cũ không còn ghi dữ liệu.
7. Chỉ sau đó mới cấp lease cho worker mới hoặc đánh dấu task đã dừng.

Nếu worker cũ mất kết nối, coordinator có thể không biết process đã chết hay chỉ bị partition. Không được suy luận “không nhận heartbeat” đồng nghĩa “không còn chạy”. Fencing token hoặc một cơ chế commit gate là cần thiết khi hai execution có thể ghi cùng dữ liệu.

Revoke có thể cần thiết khi worker bị treo, credential bị thu hồi hoặc một execution chạy sai phiên bản. Việc revoke phải có audit và lý do rõ, đặc biệt nếu có nguy cơ tác vụ bị dừng giữa một side effect.

## 12. Retry và redelivery sau khi dừng

Tác vụ bị dừng có thể được giao lại bởi queue hoặc scheduler. Cần phân biệt:

- Retry cùng execution.
- Tạo execution mới cho cùng task.
- Redelivery cùng message.
- Resume từ checkpoint.
- Replay toàn bộ workflow.

Các thao tác này có semantics khác nhau. Nếu chỉ đổi execution ID mà không giữ business idempotency key, side effect có thể lặp.

Nên thiết kế:

- Task ID ổn định cho yêu cầu nghiệp vụ.
- Execution ID riêng cho từng lần chạy.
- Message ID và deduplication key cho delivery.
- Idempotency key cho từng side effect.
- Checkpoint version và fencing token.
- Retry policy có giới hạn, backoff và dead-letter/manual review.

Không retry vô hạn một task bị cancel hoặc dependency đã từ chối vĩnh viễn. Nếu trạng thái commit không chắc chắn, tra cứu kết quả trước khi gửi lại thao tác có side effect.

## 13. Dừng queue, consumer và scheduler

Trong bảo trì, có thể cần dừng toàn bộ một loại tác vụ. Thao tác này khác với cancel từng task.

### Dừng nhận task mới

Consumer có thể ngừng poll hoặc ngừng lấy message mới, nhưng tiếp tục hoàn tất message đang xử lý. Sau khi in-flight count về 0 hoặc tới deadline, worker thoát.

### Pause dispatch

Scheduler/coordinator giữ task ở trạng thái Queued và không cấp lease mới. Task đã Running vẫn cần chính sách riêng.

### Drain queue

Drain cho phép queue giảm backlog bằng cách tiếp tục xử lý message hiện có. Đây là hành vi ngược với pause queue. Cần thống nhất thuật ngữ để runbook không nhầm lẫn.

### Dừng khẩn cấp

Khi dependency gặp sự cố, có thể ngừng dispatch để tránh tạo thêm tải. Task đang chạy có thể pause tại checkpoint hoặc tiếp tục nếu hoàn tất nhanh và an toàn hơn. Quyết định phụ thuộc loại workload và tác động.

Dashboard cần thể hiện queued, leased, running, paused, cancel requested, retry scheduled, dead-letter và in-flight count. Chỉ nhìn queue depth không đủ để biết worker còn xử lý task nào.

## 14. Deadline, timeout và thời gian dừng

Một task nên có deadline hoặc thời gian tối đa phù hợp với loại công việc. Timeout của một lần gọi dependency không đồng nghĩa với deadline toàn tác vụ.

Các khái niệm:

- **Operation timeout:** giới hạn thời gian cho một thao tác cụ thể.
- **Task deadline:** thời điểm muộn nhất tác vụ còn được phép hoàn tất.
- **Pause response timeout:** thời gian coordinator chờ worker tới safe point.
- **Graceful shutdown period:** thời gian worker được phép drain trước khi bị terminate.
- **Lease TTL:** khoảng thời gian quyền thực thi có hiệu lực nếu không được gia hạn.
- **Cancellation grace period:** khoảng thời gian cho worker hoàn tất cancellation/compensation trước khi escalation.

Các giá trị phải phối hợp. Ví dụ, lease TTL cần dài hơn heartbeat interval với margin phù hợp; task unit duration cần tương thích với graceful shutdown; deadline không được kéo dài chỉ vì retry nếu business policy không cho phép.

Khi timeout xảy ra, cần ghi trạng thái chính xác: timed out, cancellation requested, execution unknown hay compensation required. Không gộp mọi trường hợp thành Failed nếu chưa xác định side effect.

## 15. Tác vụ có thể pause và tác vụ không thể pause

Không phải mọi công việc đều có thể tạm dừng ở giữa.

| Loại tác vụ | Khả năng pause | Cách xử lý |
|---|---|---|
| Batch xử lý theo record/chunk | Thường phù hợp | Hoàn tất chunk, commit checkpoint rồi pause |
| Import file lớn | Có thể nếu lưu offset/row checkpoint | Dừng ở ranh giới record hoặc partition |
| Tạo report | Tùy engine | Lưu query/job state hoặc hủy và tạo lại |
| Gửi email hàng loạt | Cần kiểm soát từng recipient | Lưu progress và deduplicate delivery |
| Gọi payment provider | Không nên ngắt tùy tiện giữa request | Chờ kết quả hoặc tra cứu trạng thái trước khi cancel |
| Tạo archive/upload | Có thể nếu hỗ trợ multipart/resumable | Lưu upload ID và part checkpoint |
| Migration schema | Phụ thuộc DDL và database | Dùng migration tool/transaction semantics; không kill tùy tiện |
| Workflow nhiều dịch vụ | Thường cần orchestration | Pause tại step boundary, lưu Saga/workflow state |

Nếu task không hỗ trợ pause, API nên nêu rõ. Có thể cho phép ngừng dispatch các task mới, để task hiện tại hoàn tất, hoặc cancel theo một quy trình riêng.

## 16. Bảo vệ checkpoint và dữ liệu điều khiển

Checkpoint là dữ liệu điều khiển có ảnh hưởng tới kết quả nghiệp vụ. Nó cần được bảo vệ khỏi sửa nhầm và ghi đè đồng thời.

Nên:

- Lưu checkpoint trong storage bền vững.
- Dùng transaction hoặc compare-and-swap để cập nhật.
- Gắn checkpoint với task ID, execution generation và schema version.
- Ghi checksum hoặc validation metadata nếu phù hợp.
- Hạn chế quyền đọc/ghi checkpoint.
- Mã hóa dữ liệu nhạy cảm và tránh lưu payload không cần thiết.
- Có retention và cleanup policy cho checkpoint cũ.
- Audit thao tác reset, rewind hoặc sửa checkpoint thủ công.

Reset checkpoint về vị trí cũ có thể khiến task chạy lại side effect. Chỉ người có thẩm quyền mới được thực hiện và cần có idempotency/reconciliation plan.

Không cho phép người vận hành sửa trực tiếp checkpoint trong database như cách xử lý thường ngày. Nên có command hoặc workflow có kiểm soát, validate precondition và ghi audit.

## 17. API điều khiển task và tính nhất quán

API pause/resume/cancel nên có semantics và kết quả rõ ràng. Một thiết kế minh họa:

~~~http
POST /tasks/task-482/pause
Idempotency-Key: pause-task-482-01
~~~

Phản hồi có thể là:

~~~json
{
  "task_id": "task-482",
  "state": "PAUSE_REQUESTED",
  "operation_id": "op-93a1"
}
~~~

Coordinator trả PAUSE_REQUESTED khi đã ghi nhận yêu cầu nhưng worker chưa xác nhận safe point. Client có thể truy vấn trạng thái bằng task ID hoặc operation ID.

API nên:

- Xác thực caller và quyền theo task/tenant.
- Dùng idempotency cho lệnh điều khiển có thể retry.
- Kiểm tra state transition bằng conditional update.
- Trả trạng thái hiện tại và operation ID.
- Phân biệt request accepted với operation completed.
- Có timeout và cách truy vấn kết quả bất đồng bộ.
- Ghi actor, reason, timestamp và correlation ID.
- Không để request lặp tạo nhiều cancellation hoặc compensation.

Nếu hai lệnh pause và cancel đến đồng thời, coordinator cần quy định thứ tự ưu tiên. Thường cancel có thể supersede pause, nhưng chỉ khi transition hợp lệ và side effect đã được đánh giá. Quy tắc phải được lưu trong state machine và test concurrency.

## 18. Bảo mật và quyền điều khiển

Pause, resume, cancel và revoke có thể làm gián đoạn công việc hoặc gây tác động nghiệp vụ. Cần phân quyền theo phạm vi.

Một policy có thể quy định:

- Người dùng được pause/resume task do mình tạo nếu task cho phép.
- On-call được pause workload theo service trong incident.
- Chỉ service owner hoặc người được ủy quyền được cancel task quan trọng.
- Revoke execution hoặc force terminate cần quyền cao hơn và audit.
- Compensation tài chính cần approval theo policy nghiệp vụ.
- Reset checkpoint hoặc replay task cần change record.

Kiểm tra quyền phải áp dụng cả với API, CLI, dashboard và automation. Không tin task ID là bí mật hoặc bằng chứng caller có quyền.

Audit record cần có actor, action, task ID, execution ID, state trước/sau, reason, ticket/incident reference và kết quả. Không ghi secret hoặc payload nhạy cảm vào audit metadata.

## 19. Observability cho stop, pause, resume và cancel

Người vận hành cần biết task đang ở trạng thái nào, vì sao chưa dừng, worker nào còn sở hữu và liệu tác dụng phụ đã xảy ra.

Các metric hữu ích:

- Số task theo state.
- Số pause/cancel request đang chờ.
- Thời gian từ request tới safe point.
- Số task pause thành công/thất bại.
- Resume latency và số lần resume.
- Số execution active theo task.
- Lease expiry, revoke và fencing rejection count.
- Graceful shutdown duration và force termination count.
- Checkpoint age, checkpoint failure và resume failure.
- Retry, redelivery, duplicate suppression và dead-letter count.
- Compensation backlog và manual review count.
- Queue depth, in-flight count và consumer lag.

Log/trace nên có task ID, execution ID, worker ID, operation ID, state transition, checkpoint version, fencing token/generation và correlation ID. Không dùng task ID làm metric label nếu cardinality quá cao; có thể lưu ID trong log/trace và metric tổng hợp theo service, queue hoặc task type.

Dashboard nên trả lời:

- Task đang chạy ở worker nào?
- Pause/cancel đã được nhận hay hoàn tất?
- Worker đã tới safe point chưa?
- Checkpoint gần nhất là gì và commit lúc nào?
- Lease còn hiệu lực hay đã bị revoke?
- Có side effect nào chưa rõ kết quả?
- Compensation hoặc manual review đang tồn đọng bao nhiêu?

## 20. Runbook dừng và tiếp tục tác vụ

Runbook cần bắt đầu bằng việc xác định task type và trạng thái hiện tại. Không dùng cùng một thao tác cho batch, payment workflow và message consumer.

Một quy trình tổng quát:

1. Tra cứu task ID, task type, owner, execution ID và worker hiện tại.
2. Xác định task đang Queued, Running, Paused, CancelRequested hay trạng thái khác.
3. Kiểm tra side effect gần nhất, checkpoint, lease và retry history.
4. Xác nhận lý do dừng và quyền của người yêu cầu.
5. Chọn pause, stop dispatch, cancel, revoke hoặc force terminate theo policy.
6. Gửi yêu cầu và theo dõi tới khi trạng thái được xác nhận.
7. Kiểm tra checkpoint, transaction, lease và tài nguyên đã giải phóng.
8. Nếu có trạng thái không chắc chắn, tra cứu dependency và đưa vào reconciliation/manual review.
9. Trước resume, xác minh dependency, schema checkpoint và idempotency.
10. Cấp lease mới, tiếp tục từ checkpoint đã xác minh và theo dõi kết quả.
11. Ghi audit, thông báo owner và cập nhật incident/change record.

Nếu task đang chạy thao tác không thể ngắt an toàn, runbook cần hướng dẫn chờ thao tác hoàn tất hoặc dùng quy trình bù. Không force terminate chỉ để đạt mục tiêu dừng ngay khi có nguy cơ tạo trạng thái dữ liệu không xác định.

## 21. Ví dụ: pause và resume batch import

Một import job đọc file lớn và ghi dữ liệu vào database theo batch 1.000 record. Mỗi batch được xử lý trong transaction; sau commit, checkpoint lưu row offset cuối cùng.

Khi database bắt đầu có lock wait cao, on-call yêu cầu pause:

1. Coordinator chuyển task từ Running sang PauseRequested.
2. Worker hoàn tất batch hiện tại hoặc rollback nếu batch chưa commit.
3. Worker lưu checkpoint cùng transaction với kết quả batch.
4. Worker giải phóng lease và xác nhận Paused.
5. On-call giảm tải database và xác minh replication lag đã ổn định.
6. Release Owner hoặc task owner yêu cầu resume.
7. Coordinator cấp execution generation mới và lease cho một worker.
8. Worker kiểm tra checkpoint version, đọc batch tiếp theo và tiếp tục.
9. Sau khi hoàn tất, job đối chiếu số record đọc, ghi, bỏ qua và lỗi.

Nếu worker cũ mất kết nối sau khi lease hết hạn nhưng vẫn chạy, fencing token phải ngăn nó commit batch mới. Nếu batch cuối đã commit nhưng checkpoint chưa được lưu, thiết kế transaction phải bảo đảm hai thay đổi không bị tách; nếu không thể, batch cần idempotency để xử lý lại an toàn.

## 22. Ví dụ: cancel workflow thanh toán

Một workflow tạo đơn đã gửi yêu cầu thanh toán tới provider nhưng request timeout. Người dùng yêu cầu hủy đơn.

Hệ thống không được ngay lập tức đánh dấu Cancelled và giải phóng tồn kho khi chưa biết provider đã thu tiền hay chưa.

Quy trình:

1. Ghi CancelRequested với operation ID và idempotency key.
2. Ngừng tạo bước nghiệp vụ mới.
3. Tra cứu payment provider bằng merchant reference hoặc operation ID.
4. Nếu chưa thanh toán, xác nhận không có giao dịch đang xử lý rồi giải phóng reservation.
5. Nếu đã thanh toán, thực hiện refund theo quy trình được phép.
6. Nếu provider không xác định được kết quả, chuyển ManualReview và giữ trạng thái an toàn.
7. Chỉ chuyển Cancelled sau khi hành động bắt buộc đã hoàn tất hoặc được xử lý theo policy.

Ví dụ này cho thấy cancel là một quy trình nghiệp vụ có thể kéo dài, không chỉ là gửi tín hiệu dừng process.

## 23. Kiểm thử quy trình dừng và tiếp tục

Happy path không đủ để chứng minh pause/resume/cancel an toàn. Cần kiểm thử các điểm race và lỗi giữa chừng.

Các tình huống nên có:

1. Pause khi task đang giữa batch: worker dừng tại safe point và checkpoint hợp lệ.
2. Pause khi transaction đang mở: transaction commit hoặc rollback theo đúng semantics.
3. Cancel task đang Queued: không cấp lease và chuyển trạng thái hợp lệ.
4. Cancel task đang Running: không tạo side effect mới sau khi cancellation được xác nhận.
5. Pause và cancel đồng thời: state machine chọn transition đúng, không tạo trạng thái mâu thuẫn.
6. Hai request resume đồng thời: chỉ một execution nhận lease.
7. Worker cũ tiếp tục sau lease expiry: fencing token ngăn commit.
8. Worker chết sau commit nhưng trước ack: redelivery không lặp side effect.
9. Worker chết sau khi lưu checkpoint: resume từ checkpoint đúng.
10. Worker chết trước khi lưu checkpoint: retry không làm mất hoặc nhân đôi dữ liệu.
11. Dependency timeout trong lúc cancel: trạng thái chuyển Unknown/ManualReview phù hợp.
12. Compensation thất bại: task không bị đánh dấu Cancelled giả.
13. Graceful shutdown hết thời gian: force termination không làm hỏng dữ liệu.
14. Checkpoint schema thay đổi: worker mới đọc được version cũ hoặc từ chối có kiểm soát.
15. Revoke credential hoặc execution lease: worker cũ không thể tiếp tục ghi.

Nên chạy fault injection trong môi trường kiểm soát, gồm network partition, process kill, database failover và broker redelivery. Với production exercise, giới hạn phạm vi và có điều kiện dừng rõ ràng.

## 24. Đưa quy trình điều khiển task vào Operational Readiness Review

ORR cần xác nhận dịch vụ có thể dừng, tiếp tục và thu hồi tác vụ mà vẫn bảo vệ dữ liệu, side effect và tài nguyên.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| State machine | Trạng thái và transition hợp lệ đã được định nghĩa chưa? | State diagram, transition tests và persisted state |
| Safe point | Task dừng ở ranh giới nào và checkpoint được lưu khi nào? | Design, transaction boundary và failure test |
| Pause | Coordinator xác nhận Paused sau khi có bằng chứng gì? | Pause flow, worker acknowledgement và checkpoint record |
| Resume | Có ngăn hai execution cùng sở hữu task không? | Lease, fencing token, conditional update và concurrency test |
| Cancel | Side effect đã xảy ra được xử lý thế nào? | Cancellation policy, idempotency và compensation procedure |
| Revoke | Worker cũ có thể commit sau khi mất quyền không? | Fencing test, storage enforcement và audit |
| Shutdown | Worker drain, ack và giải phóng tài nguyên ra sao? | Graceful shutdown config và termination test |
| Queue/scheduler | Dừng dispatch khác pause task đang chạy như thế nào? | Queue policy, scheduler config và runbook |
| Recovery | Checkpoint và retry có thể tiếp tục sau restart không? | Resume test, checkpoint version và redelivery test |
| Observability | Có thấy task state, lease, checkpoint, compensation và backlog không? | Dashboard, log/trace và alert |
| Security | Ai được pause, cancel, revoke hoặc force terminate? | RBAC, approval matrix và audit record |
| Ownership | Ai xử lý task bị kẹt hoặc cần manual review? | Service profile, on-call rotation và escalation |

Trước buổi review, Technical Owner nên chuẩn bị state machine, ví dụ checkpoint, test pause/resume/cancel, bằng chứng fencing hoặc single-owner guarantee, runbook và dashboard. Với workflow có side effect bên ngoài, cần chứng minh idempotency, tra cứu trạng thái và compensation.

Nếu task không hỗ trợ pause hoặc không thể resume an toàn, ORR cần ghi rõ giới hạn và quy trình thay thế, ví dụ ngừng dispatch task mới và để task hiện tại hoàn tất. Không nên đưa ra cam kết pause/resume nếu chưa có bằng chứng.

## 25. Checklist trước production

1. Stop, pause, resume, cancel, revoke và force terminate có semantics riêng, được tài liệu hóa.
2. State machine định nghĩa trạng thái, transition, transition bị cấm và trạng thái kết thúc.
3. Safe stopping point được xác định cho từng loại task.
4. Checkpoint được lưu bền vững sau khi kết quả tương ứng đã commit.
5. Cooperative cancellation có giới hạn thời gian và kiểm tra tại điểm an toàn.
6. Graceful shutdown ngừng nhận task mới, drain công việc và giải phóng tài nguyên.
7. Pause chỉ được xác nhận sau khi worker dừng và checkpoint hợp lệ.
8. Resume kiểm tra checkpoint/schema version, dependency và business state.
9. Lease, fencing token hoặc cơ chế tương đương ngăn execution cũ và mới cùng commit.
10. Cancel xử lý side effect chưa rõ, idempotency và compensation.
11. Retry/redelivery không làm lặp side effect; task ID và execution ID được phân biệt.
12. Queue pause, dispatch pause và task pause có phạm vi rõ.
13. Deadline, operation timeout, lease TTL và shutdown grace period phối hợp hợp lý.
14. Checkpoint có quyền truy cập, retention, audit và schema evolution.
15. API điều khiển có authorization, idempotency, operation ID và trạng thái bất đồng bộ rõ.
16. Dashboard theo dõi state, pause latency, lease, checkpoint, retry và compensation backlog.
17. Đã kiểm thử race condition, process kill, network partition, redelivery và compensation failure.
18. Runbook nêu cách xác minh task trước và sau thao tác.
19. Owner, on-call và quyền phê duyệt đã được xác nhận trong service profile.

Quy trình dừng, tiếp tục và thu hồi tác vụ an toàn cần dựa trên trạng thái bền vững, điểm dừng có thể kiểm chứng và quyền thực thi được kiểm soát. Khi checkpoint, lease, idempotency và compensation được thiết kế cùng nhau, worker có thể dừng hoặc thay thế mà không làm mất tiến độ, lặp tác dụng phụ hay để lại task không rõ trạng thái trong production.
