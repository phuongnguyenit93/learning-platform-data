# Xử lý worker thất bại, mất kết nối hoặc kết thúc dở dang

Trong một đợt kiểm thử được chia thành nhiều worker, mỗi worker nhận một phần công việc như test class, shard, nhóm API hoặc tập dữ liệu. Cách phân phối này rút ngắn thời gian chạy nhưng tạo ra một bài toán vận hành: worker có thể crash, mất kết nối, bị runner thu hồi, hết thời gian, bị hủy hoặc hoàn tất xử lý nhưng không gửi được kết quả về coordinator.

Coordinator không thể kết luận worker đã chết chỉ vì không nhận heartbeat trong một khoảng ngắn. Worker có thể đang pause do garbage collection, bị nghẽn CPU, mất mạng tạm thời hoặc vẫn tiếp tục chạy trong khi kênh điều khiển bị đứt. Nếu coordinator khởi chạy worker thay thế quá sớm, hai worker có thể cùng xử lý một shard, ghi đè artifact hoặc tác động lên cùng dữ liệu test. Nếu coordinator chờ vô hạn, toàn bộ đợt kiểm thử có thể bị treo.

Một cơ chế phục hồi đáng tin cậy cần theo dõi trạng thái công việc bền vững, phát hiện worker không còn tiến triển, cấp quyền sở hữu có thời hạn, lưu checkpoint và bằng chứng, rồi quyết định retry hoặc kết thúc theo chính sách. Vì worker có thể đã thực hiện side effect trước khi mất kết nối, việc giao lại công việc phải an toàn khi chạy lặp hoặc phải có bước đối soát trước khi chạy lại.

## Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt worker failed, disconnected, stalled, cancelled và completed.
- Thiết kế lifecycle trạng thái cho task, worker và từng attempt.
- Dùng heartbeat, timeout và lease để phát hiện worker mất khả năng tiến triển.
- Ngăn worker cũ tiếp tục ghi kết quả sau khi quyền sở hữu đã được cấp lại.
- Thiết kế checkpoint và artifact để có thể tiếp tục hoặc đối soát.
- Chọn retry theo loại lỗi, giới hạn số lần và dùng backoff có jitter.
- Bảo đảm tác vụ được giao lại không tạo side effect trùng.
- Xử lý kết quả không xác định khi worker chết giữa lúc ghi dữ liệu và báo hoàn tất.
- Thu thập log, report, exit code và metadata để truy vết.
- Kiểm thử các tình huống crash, mất mạng, timeout, retry và hủy.

## 1. Các kiểu worker kết thúc bất thường

Worker có thể không hoàn tất theo nhiều cách. Mỗi kiểu cần phản ứng khác nhau; gộp tất cả thành trạng thái FAILED dễ dẫn đến retry sai hoặc mất bằng chứng.

| Tình huống | Dấu hiệu | Cách hiểu và phản ứng |
|---|---|---|
| Failed | Process thoát với exit code lỗi hoặc worker báo lỗi rõ ràng | Phân loại lỗi rồi quyết định retry hay kết thúc |
| Disconnected | Kênh điều khiển mất kết nối, heartbeat ngừng | Chưa đủ bằng chứng worker đã dừng; chuyển sang trạng thái nghi ngờ và kiểm tra lease |
| Stalled | Process còn sống nhưng không có tiến triển | Kiểm tra log, tiến độ, thread dump và thời hạn |
| Timed out | Vượt deadline của task hoặc attempt | Gửi yêu cầu hủy, chờ grace period rồi thu hồi quyền sở hữu |
| Cancelled | Người vận hành hoặc coordinator yêu cầu dừng | Hủy có kiểm soát, thu thập trạng thái và không tự retry nếu chưa được chính sách cho phép |
| Interrupted | Runner hoặc process bị dừng giữa chừng | Xác định checkpoint cuối cùng và trạng thái side effect |
| Completed without report | Test đã chạy nhưng worker chết trước khi gửi kết quả | Đối soát report/artifact bền vững trước khi chạy lại |
| Duplicate worker | Có hơn một worker cùng nhận một task | Dùng lease, fencing token và ràng buộc ghi kết quả để ngăn worker cũ |

### 1.1. Failed không giống disconnected

Nếu worker gửi thông báo lỗi có cấu trúc và coordinator nhận được, trạng thái failed đã có bằng chứng. Nếu chỉ mất kết nối, coordinator chưa biết worker đã dừng hay chưa. Worker có thể vẫn chạy và tiếp tục ghi vào database hoặc filesystem.

Do đó, khi mất heartbeat, nên chuyển task sang trạng thái nghi ngờ như SUSPECT hoặc RECOVERING thay vì lập tức đánh dấu FAILED và khởi chạy lại. Cần kiểm tra lease, process/runner status và khả năng thu thập kết quả từ kênh khác.

### 1.2. Stalled không nhất thiết là crash

Một worker có thể không gửi progress trong khi đang thực hiện một test dài, chờ dịch vụ ngoài hoặc bị GC pause. Heartbeat chỉ chứng minh worker còn liên lạc, không nhất thiết chứng minh test đang tiến triển. Ngược lại, một worker có thể tiếp tục làm việc nhưng heartbeat bị chặn bởi thread starvation.

Nên theo dõi riêng:

- **Liveness:** worker còn phản hồi điều phối hay không.
- **Progress:** số test, bước hoặc checkpoint đã hoàn thành có tăng không.
- **Deadline:** task có còn nằm trong thời gian cho phép không.
- **Resource health:** CPU, memory, disk, network và dependency có hoạt động không.

## 2. Mô hình trạng thái cho task và attempt

Task là đơn vị công việc logic cần hoàn tất. Attempt là một lần thực thi task bởi một worker. Một task có thể có nhiều attempt nếu lần trước thất bại và chính sách cho phép retry.

Nên tách trạng thái task khỏi trạng thái worker. Worker có thể đang rảnh trong khi task cũ đã thất bại; task có thể hoàn tất dù worker process sau đó bị mất kết nối.

### 2.1. Trạng thái task tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| QUEUED | Chờ được cấp cho worker |
| CLAIMED | Một worker đã nhận quyền xử lý |
| RUNNING | Attempt đã bắt đầu và đang thực thi |
| RECOVERING | Worker mất tín hiệu hoặc attempt cần được đối soát |
| RETRY_WAIT | Đủ điều kiện retry nhưng đang chờ backoff |
| SUCCEEDED | Kết quả đã được xác minh và ghi bền vững |
| FAILED | Đã hết chính sách retry hoặc lỗi không thể retry |
| CANCEL_REQUESTED | Đã yêu cầu dừng |
| CANCELLED | Đã dừng và ghi nhận trạng thái cuối |
| TIMED_OUT | Deadline đã hết và quá trình thu hồi đã kết thúc |
| UNKNOWN | Không thể xác định an toàn kết quả sau khi đối soát |

Không phải hệ thống nào cũng cần tất cả trạng thái. Điều quan trọng là các chuyển trạng thái có quy tắc, điều kiện và bằng chứng rõ ràng.

### 2.2. Trạng thái attempt

Mỗi attempt nên có:

- Task ID ổn định.
- Attempt ID riêng.
- Worker ID và process/runner ID.
- Thời điểm claim, bắt đầu, heartbeat gần nhất và kết thúc.
- Lease expiry hoặc fencing token.
- Checkpoint cuối cùng.
- Exit code và loại lỗi.
- Đường dẫn artifact/log/report.
- Trạng thái cleanup.

Task ID nhận diện công việc logic; Attempt ID nhận diện một lần chạy. Không dùng chung một ID cho mọi lần retry vì sẽ khó phân biệt log, artifact và kết quả từng lần.

### 2.3. Chuyển trạng thái có điều kiện

Coordinator nên dùng thao tác cập nhật nguyên tử hoặc compare-and-set để tránh hai controller cùng thay đổi một task. Ví dụ, chỉ worker đang giữ lease hiện tại mới được chuyển task từ RUNNING sang SUCCEEDED.

Không nên cập nhật trạng thái bằng cách ghi đè không điều kiện. Một worker cũ có thể gửi kết quả muộn sau khi task đã được cấp cho attempt mới. Nếu không kiểm tra ownership/version, kết quả cũ có thể ghi đè kết quả mới.

Sơ đồ lifecycle tham khảo:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> CLAIMED
    CLAIMED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RECOVERING: heartbeat timeout
    RUNNING --> CANCEL_REQUESTED: cancel
    RECOVERING --> SUCCEEDED: report đối soát được
    RECOVERING --> RETRY_WAIT: retry an toàn
    RECOVERING --> UNKNOWN: không rõ side effect
    RETRY_WAIT --> CLAIMED: cấp attempt mới
    RUNNING --> FAILED: lỗi không retry
    RUNNING --> TIMED_OUT: deadline và thu hồi xong
    CANCEL_REQUESTED --> CANCELLED: worker dừng
    CANCEL_REQUESTED --> RECOVERING: mất liên lạc
    FAILED --> [*]
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
    UNKNOWN --> [*]
~~~

## 3. Heartbeat, timeout và lease

Heartbeat là tín hiệu định kỳ worker gửi về coordinator để báo rằng nó còn hoạt động. Heartbeat thường kèm trạng thái attempt, checkpoint hoặc số liệu tiến độ.

Ví dụ payload khái niệm:

~~~json
{
  "taskId": "suite-api-03",
  "attemptId": "attempt-2",
  "workerId": "runner-7",
  "sequence": 18,
  "completedTests": 42,
  "totalTests": 80,
  "checkpoint": "test-class-AccountApiTest",
  "sentAt": "2026-12-11T04:30:00Z"
}
~~~

Sequence tăng dần giúp coordinator bỏ qua heartbeat cũ đến trễ. Timestamp hỗ trợ điều tra nhưng không nên là căn cứ duy nhất nếu đồng hồ các máy lệch nhau.

### 3.1. Chọn chu kỳ heartbeat

Chu kỳ heartbeat cần cân bằng giữa phát hiện nhanh và tải điều phối. Nếu gửi quá dày, coordinator và network nhận nhiều thông điệp không cần thiết. Nếu quá thưa, thời gian phát hiện worker mất kết nối dài.

Một chính sách có thể bắt đầu bằng:

- Heartbeat mỗi 10 đến 30 giây cho worker có task dài.
- Coi worker là SUSPECT sau vài chu kỳ heartbeat bị bỏ lỡ.
- Chờ thêm một khoảng grace period trước khi thu hồi lease.
- Đặt deadline riêng cho task và cho toàn bộ run.

Đây chỉ là điểm khởi đầu. Hãy điều chỉnh theo latency, thời gian pause JVM, tải runner và SLA của test. Không dùng một con số cố định cho mọi loại worker.

### 3.2. Lease là quyền sở hữu có thời hạn

Lease cho phép worker sở hữu task trong một khoảng thời gian. Worker cần gia hạn lease khi vẫn hoạt động. Nếu lease hết hạn và coordinator xác minh attempt cũ không còn quyền ghi, task mới có thể được giao lại.

Lease giúp tránh giữ task vĩnh viễn khi worker crash. Tuy nhiên, hết lease không chứng minh process cũ đã dừng. Worker có thể bị network partition, sau đó kết nối lại và tiếp tục chạy.

### 3.3. Fencing token ngăn worker cũ ghi muộn

Mỗi lần cấp quyền sở hữu mới, coordinator cấp một fencing token hoặc generation tăng đơn điệu. Worker chỉ được ghi checkpoint/kết quả nếu token vẫn là token hiện hành.

Ví dụ:

| Attempt | Worker | Fencing token | Quyền ghi |
|---|---|---:|---|
| 1 | runner-A | 41 | Hợp lệ trước khi lease bị thu hồi |
| 2 | runner-B | 42 | Hợp lệ sau khi được cấp quyền mới |
| 1 gửi kết quả muộn | runner-A | 41 | Bị từ chối vì token cũ |

Fencing token chỉ hiệu quả nếu nơi lưu kết quả kiểm tra token khi ghi. Chỉ lưu token trong coordinator mà không kiểm tra ở database/artifact store không ngăn được worker cũ ghi vào tài nguyên bên ngoài.

Nếu hệ thống không hỗ trợ fencing, có thể dùng generation/version trong record task và điều kiện cập nhật nguyên tử. Với side effect bên ngoài, cần idempotency key hoặc cơ chế đối soát riêng.

## 4. Claim task và tránh giao trùng

Coordinator thường có queue hoặc bảng task. Việc lấy task phải nguyên tử để hai worker không cùng claim một task đang chờ.

### 4.1. Claim nguyên tử

Một cách triển khai là cập nhật trạng thái task từ QUEUED sang CLAIMED chỉ khi trạng thái hiện tại vẫn là QUEUED:

~~~sql
UPDATE test_tasks
SET status = 'CLAIMED',
    worker_id = :workerId,
    attempt_id = :attemptId,
    lease_until = :leaseUntil,
    fencing_token = fencing_token + 1
WHERE task_id = :taskId
  AND status IN ('QUEUED', 'RETRY_WAIT');
~~~

Coordinator kiểm tra số hàng được cập nhật. Nếu bằng 1, worker đã claim; nếu bằng 0, task đã được worker khác nhận hoặc trạng thái không còn phù hợp. Cần thực hiện thao tác tăng token và ghi thông tin ownership trong một transaction hoặc thao tác nguyên tử tương đương.

### 4.2. Không dựa vào queue delivery một lần

Queue có thể giao message lặp, consumer có thể crash trước ack hoặc visibility timeout có thể hết hạn. Thiết kế nên giả định task dispatch có semantics at-least-once. Worker phải kiểm tra task/attempt hiện hành trước khi thực thi.

Một message queue chỉ là cơ chế đánh thức worker; trạng thái task bền vững trong store mới là nguồn sự thật. Khi worker nhận message, nó cần claim task nguyên tử thay vì tin rằng message đồng nghĩa với quyền sở hữu.

### 4.3. Task ID và attempt ID

Task ID nên giữ nguyên qua retry để nhận diện cùng một phần công việc. Attempt ID mới được tạo mỗi lần chạy lại. Tên artifact nên chứa cả hai, ví dụ:

~~~text
artifacts/<run-id>/<task-id>/<attempt-id>/
~~~

Nhờ đó, artifact của attempt trước không bị ghi đè bởi attempt sau và có thể so sánh các lần thực thi.

## 5. Checkpoint và phục hồi tiến độ

Checkpoint là dấu mốc bền vững cho biết phần nào của task đã hoàn tất. Nó giúp coordinator biết có thể tiếp tục từ đâu hoặc cần chạy lại toàn bộ task.

Checkpoint cần có:

- Task ID và attempt ID.
- Fencing token hoặc generation hiện hành.
- Định danh bước/test class/test case đã hoàn tất.
- Thời điểm và trạng thái.
- Artifact hoặc output liên quan.
- Dấu kiểm tra như checksum nếu cần xác minh tính toàn vẹn.

### 5.1. Chọn độ hạt checkpoint

Checkpoint quá thưa làm tăng phần việc phải chạy lại khi worker chết. Checkpoint quá dày tăng I/O và độ phức tạp.

Ví dụ:

- Một worker chạy một test class ngắn: checkpoint sau khi class hoàn tất.
- Một worker chạy shard gồm hàng trăm test: checkpoint sau mỗi class hoặc nhóm test.
- Một tác vụ xử lý file lớn: checkpoint theo file hoặc batch.
- Một test end-to-end có side effect khó đảo ngược: cần checkpoint và trạng thái nghiệp vụ rõ, không chỉ ghi số bước.

Chỉ đánh dấu checkpoint hoàn tất sau khi output tương ứng đã được ghi bền vững và xác minh. Nếu cập nhật checkpoint trước khi ghi report, coordinator có thể bỏ qua phần chưa được lưu.

### 5.2. Checkpoint không phải kết quả cuối

Checkpoint cho biết tiến độ. Nó không chứng minh toàn bộ task thành công. Coordinator chỉ chuyển task sang SUCCEEDED khi có kết quả cuối hợp lệ, report hoàn chỉnh và các điều kiện kiểm tra đã đạt.

Một worker có thể checkpoint tất cả test class nhưng vẫn chưa upload report tổng hợp hoặc chưa hoàn thành cleanup. Cần định nghĩa rõ điều kiện hoàn tất cuối cùng.

### 5.3. Phục hồi từ checkpoint

Khi worker mất kết nối:

1. Đọc checkpoint gần nhất đã commit.
2. Xác minh artifact tương ứng tồn tại và toàn vẹn.
3. Xác định các bước đã tạo side effect.
4. Kiểm tra task có thể tiếp tục từ checkpoint hay phải chạy lại.
5. Cấp attempt mới và fencing token mới.
6. Dùng cùng run/task identity nhưng attempt identity mới.
7. Ghi rõ phần nào được tiếp tục và phần nào được thực thi lại.

Không tiếp tục từ checkpoint chỉ dựa trên file tồn tại. File có thể được ghi một phần hoặc thuộc attempt cũ. Cần marker hoàn tất, checksum hoặc trạng thái commit.

## 6. Retry có phân loại

Retry phù hợp với lỗi tạm thời và có khả năng phục hồi. Nó không phải giải pháp cho mọi lỗi test.

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Lỗi hạ tầng tạm thời | Runner mất kết nối, registry timeout, service restart | Có thể retry sau khi xác minh trạng thái |
| Worker crash | Process bị kill hoặc JVM exit bất thường | Đối soát artifact/side effect rồi retry nếu an toàn |
| Test assertion fail | Kết quả thực tế sai so với expected | Ghi nhận fail; không tự retry để biến thành pass |
| Test timeout | Test vượt deadline | Thu hồi worker, điều tra; retry chỉ khi chính sách xác định timeout có thể do hạ tầng |
| Cấu hình thiếu | Thiếu JDK, secret hoặc endpoint | Dừng sớm và sửa cấu hình; retry không giúp |
| Dependency unavailable | Repository/service không truy cập được | Retry giới hạn với backoff nếu lỗi tạm thời |
| Dữ liệu xung đột | Namespace hoặc account đã được dùng | Cấp dữ liệu riêng hoặc đối soát trước khi retry |
| Kết quả không xác định | Worker chết sau side effect nhưng trước report | Chuyển UNKNOWN và đối soát trước khi thực thi lại |

### 6.1. Giới hạn số lần retry

Đặt số lần retry tối đa theo loại task. Một task test thông thường có thể cho phép một hoặc hai lần retry hạ tầng để thu thập thêm bằng chứng, nhưng assertion fail không nên được retry tự động như lỗi transient.

Lưu attempt count và lý do retry. Khi vượt giới hạn, chuyển FAILED hoặc UNKNOWN theo mức độ chắc chắn của kết quả. Không đưa task vào vòng retry vô hạn.

### 6.2. Exponential backoff và jitter

Khi nhiều worker cùng bị lỗi do một dịch vụ, retry đồng loạt có thể tạo tải đột biến. Exponential backoff tăng dần thời gian chờ; jitter phân tán thời điểm retry:

~~~text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Tôn trọng Retry-After nếu dịch vụ cung cấp. Có deadline tổng thể cho task/run để retry không kéo dài vô hạn.

### 6.3. Không retry lỗi xác định của test

Nếu test assertion fail vì sản phẩm trả kết quả sai, chạy lại thường chỉ tạo thêm log và có thể che giấu flaky test. Nên giữ lần fail đầu tiên là bằng chứng chính. Nếu chính sách cho phép retry để chẩn đoán flakiness, kết quả cuối cần ghi rõ lần đầu fail và lần sau pass; không xóa lịch sử attempt.

### 6.4. Retry cùng ý định, attempt mới

Khi retry cùng task, giữ nguyên Task ID và run identity để truy vết. Tạo Attempt ID mới. Các side effect có thể lặp phải dùng idempotency key ổn định theo task/business operation, không tạo key mới theo từng attempt.

## 7. Idempotency và side effect khi worker chạy lại

Worker có thể chết sau khi đã tạo dữ liệu, gửi message hoặc gọi API nhưng trước khi ghi nhận kết quả. Coordinator không thể biết chắc side effect đã xảy ra chỉ từ việc thiếu report.

### 7.1. Tách thao tác an toàn và không an toàn khi lặp

Ví dụ:

| Thao tác | Có thể chạy lại an toàn? | Điều kiện |
|---|---|---|
| Compile source | Thường có | Output build được cô lập và có thể ghi đè |
| Chạy test thuần, không side effect | Thường có | Fixture và môi trường được reset |
| Tạo record test | Có điều kiện | Dùng business key/namespace riêng hoặc upsert idempotent |
| Gửi message | Không mặc định | Có message ID ổn định và consumer dedupe |
| Gọi API tạo thanh toán | Không mặc định | API đích hỗ trợ idempotency key và tra cứu trạng thái |
| Xóa dữ liệu test | Có điều kiện | Chỉ xóa namespace do attempt sở hữu |
| Upload artifact | Có điều kiện | Đường dẫn theo attempt hoặc upload có điều kiện version |

### 7.2. Dùng idempotency key ổn định

Một side effect thuộc cùng task logic nên dùng key gắn với task/business operation. Nếu worker retry cùng ý định, key giữ nguyên để downstream nhận diện request lặp.

Không dùng Attempt ID làm idempotency key nếu mỗi attempt cần được xem là cùng một thao tác nghiệp vụ. Attempt ID thay đổi theo retry; key nghiệp vụ phải ổn định qua các attempt của cùng ý định.

### 7.3. Namespace dữ liệu theo run và attempt

Dữ liệu test có thể được phân vùng theo run ID, task ID và attempt ID. Nếu retry cần tiếp tục hoặc đối soát dữ liệu cũ, namespace theo task/run có thể giữ dữ liệu logic ổn định; artifact kỹ thuật thì tách theo attempt.

Ví dụ:

~~~text
test-data/<run-id>/<task-id>/
artifacts/<run-id>/<task-id>/<attempt-id>/
~~~

Quy tắc cleanup phải biết dữ liệu thuộc run nào và attempt nào. Worker cũ không được xóa dữ liệu do attempt mới sở hữu.

## 8. Worker chết giữa lúc ghi report và báo hoàn tất

Đây là một trong những tình huống khó nhất. Worker có thể đã chạy hết test và ghi report nhưng bị kill trước khi gửi thông điệp COMPLETED. Coordinator chỉ thấy heartbeat biến mất.

Không nên mặc định chạy lại ngay. Trước tiên cần kiểm tra artifact và trạng thái bền vững.

### 8.1. Ghi artifact theo kiểu commit

Một quy trình an toàn hơn:

1. Worker ghi report vào file tạm trong thư mục riêng của attempt.
2. Flush và đóng file.
3. Tính checksum hoặc xác minh cấu trúc report.
4. Đổi tên file tạm sang tên hoàn tất bằng thao tác atomic nếu filesystem hỗ trợ.
5. Ghi completion marker chứa task, attempt, fencing token và checksum.
6. Gửi thông báo hoàn tất cho coordinator.

Ví dụ cấu trúc:

~~~text
attempt-2/
  junit.xml.tmp
  junit.xml
  completion.json
  worker.log
~~~

Coordinator chỉ coi report hoàn tất khi marker hợp lệ, checksum khớp và attempt vẫn có quyền sở hữu. Atomic rename có giới hạn phụ thuộc filesystem; thao tác đổi tên giữa hai filesystem hoặc network filesystem có thể không atomic.

### 8.2. Đối soát khi không nhận được thông báo hoàn tất

Coordinator có thể:

- Kiểm tra worker/process status nếu runner API hỗ trợ.
- Tìm completion marker và xác minh checksum.
- Đọc report để xác định số test, trạng thái và tính hoàn chỉnh.
- Kiểm tra fencing token/generation của attempt.
- Kiểm tra log có dòng kết thúc hoặc exit code đã được lưu ở nơi bền vững.
- Xác minh side effect nghiệp vụ hoặc dữ liệu test đã được commit.

Nếu mọi bằng chứng hợp lệ và attempt còn là owner hợp lệ, coordinator có thể khôi phục kết quả SUCCEEDED dù thông điệp cuối bị mất. Nếu không đủ bằng chứng, giữ trạng thái UNKNOWN và cần đối soát hoặc retry theo chính sách.

### 8.3. Không coi file tồn tại là thành công

Một file report có thể được tạo nhưng chỉ ghi một phần. Cần kiểm tra cấu trúc XML/JSON, marker, checksum hoặc trạng thái upload hoàn tất. Không chỉ kiểm tra file có tồn tại hoặc kích thước lớn hơn 0.

## 9. Hủy worker và graceful shutdown

Khi coordinator quyết định dừng worker, nên yêu cầu worker kết thúc có kiểm soát trước khi kill process.

Một trình tự có thể dùng:

1. Ghi trạng thái CANCEL_REQUESTED.
2. Gửi tín hiệu hủy đến worker.
3. Worker ngừng nhận task mới.
4. Worker hoàn tất hoặc hủy an toàn bước hiện tại nếu có thể.
5. Worker lưu checkpoint, log và artifact tạm.
6. Worker cleanup tài nguyên do nó sở hữu.
7. Worker gửi trạng thái CANCELLED và xác nhận đã dừng.
8. Nếu hết grace period, coordinator thu hồi process/runner và chuyển sang RECOVERING.

Không phải mọi test đều có thể hủy giữa chừng an toàn. Một test đang thực hiện migration, thanh toán sandbox hoặc thao tác không thể đảo ngược có thể cần bước đối soát sau khi bị dừng.

### 9.1. Grace period

Grace period là khoảng thời gian cho worker phản hồi yêu cầu dừng và lưu bằng chứng. Khoảng này nên dựa trên thời gian cleanup thông thường, không quá ngắn đến mức luôn kill trước khi ghi report và cũng không dài vô hạn.

Nếu worker không thể cleanup, coordinator cần có tác vụ thu gom orphan resource theo owner tag hoặc TTL. Cleanup bên ngoài không được xóa tài nguyên đang thuộc attempt mới.

### 9.2. Hủy không đồng nghĩa retry

Task bị người vận hành hủy có thể không nên tự động chạy lại. Phân biệt cancellation do người dùng, timeout do hạ tầng và crash ngoài ý muốn. Lưu actor, lý do và thời điểm hủy để quyết định hành động tiếp theo.

## 10. Coordinator phục hồi task

Coordinator chịu trách nhiệm theo dõi trạng thái, thu hồi lease, kiểm tra artifact và quyết định retry. Logic phục hồi nên chạy lặp được; nếu coordinator crash trong khi phục hồi, lần khởi động sau phải tiếp tục từ trạng thái bền vững.

### 10.1. Vòng reconciliation

Một vòng reconciliation có thể:

1. Tìm task RUNNING có heartbeat quá hạn hoặc lease sắp hết.
2. Đánh dấu SUSPECT/RECOVERING bằng cập nhật có điều kiện.
3. Kiểm tra worker và attempt hiện tại.
4. Đối soát report, checkpoint và side effect.
5. Nếu kết quả đã hoàn tất và hợp lệ, ghi SUCCEEDED.
6. Nếu worker còn chạy, gia hạn hoặc yêu cầu dừng theo chính sách.
7. Nếu worker đã mất và retry an toàn, chuyển RETRY_WAIT.
8. Nếu không rõ side effect, chuyển UNKNOWN và tạo yêu cầu điều tra.
9. Nếu hết retry hoặc lỗi permanent, chuyển FAILED.

### 10.2. Pseudocode

~~~text
for each task with expired lease:
    acquire coordinator ownership for reconciliation
    inspect current attempt and fencing token

    if valid completion artifact exists:
        verify report and side effects
        mark task SUCCEEDED with compare-and-set
    else if worker is still alive and lease can be renewed:
        keep task RECOVERING and monitor
    else if task is safe to retry and attempts remain:
        create new attempt id
        increment fencing token
        schedule task with backoff
    else if outcome cannot be determined:
        mark task UNKNOWN
        preserve artifacts for investigation
    else:
        mark task FAILED
~~~

Đây là luồng khái niệm. Các bước claim, cập nhật token và chuyển trạng thái cần được lưu nguyên tử hoặc có thể phục hồi sau crash. Không giữ một transaction database mở trong suốt thời gian worker chạy.

### 10.3. Coordinator cũng có thể thất bại

Nếu coordinator chỉ giữ trạng thái trong RAM, restart có thể làm mất task đang chạy và cấp trùng. Trạng thái task, attempt, lease, retry count và artifact pointer nên được lưu bền vững.

Khi coordinator mới khởi động, nó cần đọc trạng thái cũ, xác minh lease, kiểm tra worker còn sống và tiếp tục reconciliation. Không tự động reset mọi task RUNNING thành QUEUED vì worker cũ có thể vẫn đang thực hiện side effect.

## 11. Quan sát và bằng chứng

Mỗi worker cần log có cấu trúc để liên kết task, attempt, run và worker. Log chỉ có nội dung tự do khó tổng hợp khi nhiều worker chạy đồng thời.

Các trường nên có:

- Run ID và task ID.
- Attempt ID và worker ID.
- Fencing token/generation.
- Test shard, class hoặc batch.
- Thời điểm claim, start, heartbeat và finish.
- Checkpoint và số test đã chạy.
- Exit code, exception type và failure category.
- Retry count và lý do retry.
- Artifact path, checksum và completion marker.
- Runner/host/process ID.

### 11.1. Metrics

Theo dõi:

- Worker active, idle, suspect và lost.
- Task queued, running, recovering, retry wait, unknown và failed.
- Heartbeat latency và số heartbeat bị bỏ lỡ.
- Lease expiration và số lần fencing từ chối write.
- Retry theo nguyên nhân và attempt.
- Thời gian chạy từng shard và độ lệch giữa worker nhanh/chậm.
- Số artifact thiếu hoặc report không hợp lệ.
- Số orphan resource sau cancellation/crash.
- Thời gian reconciliation và thời gian chờ task.

### 11.2. Giữ bằng chứng của từng attempt

Không ghi đè log/report của attempt trước bằng attempt mới. Giữ artifact theo run/task/attempt và xác định retention. Bằng chứng của lần đầu fail rất hữu ích để phân biệt lỗi sản phẩm với lỗi hạ tầng hoặc flaky test.

Nếu report chứa dữ liệu nhạy cảm, cần redact trước khi upload và giới hạn quyền truy cập. Không log token, password hoặc payload cá nhân chỉ để tăng khả năng điều tra.

## 12. Kiểm thử cơ chế phục hồi

Không nên chỉ kiểm tra đường chạy thành công. Cơ chế worker recovery cần test có chủ đích cho các cửa sổ lỗi.

| Tình huống thử | Kết quả mong đợi |
|---|---|
| Worker crash trước khi bắt đầu task | Task được giao lại sau khi lease/claim được thu hồi |
| Worker crash giữa task | Checkpoint cuối cùng được giữ; retry theo chính sách |
| Worker mất mạng nhưng process vẫn chạy | Không cấp quyền ghi trùng; attempt cũ bị fencing nếu quyền đã chuyển |
| Heartbeat đến trễ | Không kết luận chết chỉ từ một heartbeat bị lỡ |
| Worker chết sau khi ghi report | Coordinator đối soát marker/checksum trước khi retry |
| Worker chết sau side effect nhưng trước report | Task vào UNKNOWN hoặc được đối soát bằng idempotency key |
| Worker gửi kết quả muộn | Kết quả bị từ chối nếu fencing token cũ |
| Coordinator crash khi đang reconciliation | Reconciliation tiếp tục được sau restart |
| Queue giao task hai lần | Chỉ một worker claim thành công |
| Worker bị cancel | Không nhận task mới, lưu bằng chứng và cleanup trong grace period |
| Retry vượt giới hạn | Task kết thúc FAILED/UNKNOWN theo chính sách |
| Artifact ghi một phần | Không được coi là completion hợp lệ |

### 12.1. Fault injection

Có thể mô phỏng lỗi bằng cách:

- Kill worker process tại một checkpoint.
- Ngắt network giữa worker và coordinator trong thời gian giới hạn.
- Dừng service phụ thuộc trong khi test chạy.
- Gửi heartbeat trễ hoặc lặp.
- Kill coordinator sau khi cấp lease nhưng trước khi ghi dispatch acknowledgment.
- Kill worker sau khi upload report nhưng trước khi gửi COMPLETED.
- Làm filesystem hết dung lượng trong môi trường kiểm thử riêng.

Fault injection phải chạy trên môi trường test cô lập, không áp dụng vào runner hoặc dịch vụ production dùng chung nếu chưa có kiểm soát phù hợp.

### 12.2. Test không được chỉ assert task cuối cùng là SUCCEEDED

Một task có thể cuối cùng pass sau nhiều lần chạy trùng side effect. Test recovery cần kiểm tra thêm:

- Số lần side effect nghiệp vụ.
- Attempt nào có quyền ghi kết quả cuối.
- Artifact của attempt cũ có bị ghi đè không.
- Task có bị retry vô hạn không.
- Dữ liệu và resource có được cleanup đúng owner không.
- Bằng chứng lần fail đầu có còn không.

## 13. Quy trình xử lý sự cố thực tế

Khi một worker biến mất hoặc kết thúc dở dang:

1. Ghi nhận run ID, task ID, attempt ID và worker ID.
2. Xác định lần heartbeat cuối, lease expiry và deadline.
3. Kiểm tra process/runner status và tình trạng network.
4. Thu thập log, exit code, thread dump hoặc container status nếu có.
5. Tìm checkpoint, report, completion marker và checksum.
6. Kiểm tra side effect hoặc dữ liệu test đã được ghi.
7. Xác định task có idempotent và có thể chạy lại không.
8. Thu hồi quyền sở hữu bằng fencing/generation mới nếu cần.
9. Retry với giới hạn/backoff hoặc chuyển UNKNOWN để đối soát.
10. Xác nhận attempt mới hoàn tất và artifact được lưu riêng.
11. Cleanup tài nguyên orphan theo namespace/owner.
12. Ghi nguyên nhân và biện pháp phòng ngừa vào defect hoặc báo cáo đợt test.

Không xóa log hoặc workspace của worker mất kết nối trước khi đối soát. Bằng chứng có thể là cách duy nhất xác định test đã hoàn tất hay side effect đã xảy ra.

## 14. Những sai lầm thường gặp

- **Coi mất heartbeat là worker đã chết:** worker có thể còn chạy nhưng mất kênh điều khiển.
- **Retry ngay khi timeout:** có thể tạo hai worker cùng tác động tài nguyên.
- **Dùng một ID cho task và mọi attempt:** khó truy vết và dễ ghi đè artifact.
- **Claim task không nguyên tử:** hai worker có thể cùng nhận một task.
- **Không dùng lease:** task có thể bị giữ vô hạn khi worker crash.
- **Không dùng fencing hoặc generation:** worker cũ có thể ghi kết quả sau khi quyền sở hữu đã chuyển.
- **Coi checkpoint là thành công:** checkpoint chỉ chứng minh một phần tiến độ.
- **Đánh dấu checkpoint trước khi artifact bền vững:** coordinator có thể bỏ qua dữ liệu chưa được lưu.
- **Retry assertion fail như lỗi hạ tầng:** che lỗi sản phẩm và làm sai tín hiệu chất lượng.
- **Retry thao tác không idempotent:** có thể tạo dữ liệu, message hoặc giao dịch trùng.
- **Tạo idempotency key mới mỗi attempt:** downstream không nhận ra cùng một ý định.
- **Ghi đè report attempt cũ:** mất bằng chứng của lần thất bại.
- **Coi file report tồn tại là hoàn tất:** file có thể chỉ được ghi một phần.
- **Không xử lý coordinator crash:** task có thể mất hoặc được cấp trùng sau restart.
- **Hủy process ngay lập tức:** mất report, checkpoint và cleanup.
- **Cleanup không kiểm tra owner:** có thể xóa dữ liệu của attempt mới.
- **Retry vô hạn hoặc không có backoff:** gây quá tải queue và service.
- **Chỉ kiểm tra trạng thái cuối:** bỏ sót side effect trùng và quyền ghi sai.

## Checklist xử lý worker thất bại

- [ ] Task ID và Attempt ID được tách riêng.
- [ ] Trạng thái task và attempt được lưu bền vững.
- [ ] Claim task được thực hiện nguyên tử.
- [ ] Worker gửi heartbeat và progress theo chu kỳ phù hợp.
- [ ] Timeout, lease expiry và grace period được định nghĩa.
- [ ] Mất heartbeat chỉ chuyển sang nghi ngờ trước khi thu hồi.
- [ ] Lease renewal và fencing token ngăn worker cũ ghi muộn.
- [ ] Checkpoint chỉ được commit sau khi output tương ứng bền vững.
- [ ] Artifact được lưu riêng theo run/task/attempt.
- [ ] Completion marker và checksum được xác minh khi đối soát.
- [ ] Retry phân loại lỗi, có giới hạn, backoff và jitter.
- [ ] Assertion fail không bị retry như lỗi transient.
- [ ] Side effect lặp dùng idempotency key ổn định hoặc có bước đối soát.
- [ ] Trạng thái UNKNOWN được dùng khi không đủ bằng chứng kết luận.
- [ ] Cancellation có graceful shutdown và grace period.
- [ ] Cleanup chỉ tác động lên resource do attempt sở hữu.
- [ ] Coordinator có thể phục hồi sau restart.
- [ ] Log/metric có run, task, attempt, worker và fencing token.
- [ ] Fault injection bao phủ crash, disconnect, late result và partial artifact.
- [ ] Test kiểm tra số side effect và quyền ghi, không chỉ trạng thái cuối.

## Kết luận

Worker thất bại, mất kết nối hoặc kết thúc dở dang là tình huống bình thường cần được xử lý trong thiết kế phân phối test. Coordinator phải phân biệt lỗi rõ ràng với mất tín hiệu tạm thời, dùng heartbeat và lease để phát hiện, rồi kiểm tra checkpoint, artifact và side effect trước khi retry. Task ID ổn định, Attempt ID riêng, claim nguyên tử, fencing token và idempotency giúp ngăn worker cũ hoặc lần chạy lặp làm sai kết quả. Khi không thể xác định chắc chắn trạng thái, giữ task ở UNKNOWN để đối soát thay vì tự kết luận thành công hay chạy lại mù quáng. Bằng chứng theo từng attempt cùng fault-injection test giúp quá trình phục hồi có thể kiểm chứng và truy vết.
