# Timeout, cancellation và công việc còn chạy sau khi dừng chờ

## Mục tiêu

Timeout và cancellation thường xuất hiện cùng nhau nhưng mô tả hai việc khác nhau. Timeout giới hạn thời gian chờ hoặc thời gian thực hiện một hoạt động. Cancellation là tín hiệu yêu cầu hoạt động dừng lại. Khi timeout xảy ra, caller có thể ngừng chờ trong khi công việc bên dưới vẫn tiếp tục chạy. Nếu test chỉ xác minh caller nhận lỗi timeout, nó có thể bỏ sót việc worker vẫn ghi dữ liệu, gửi thanh toán, phát message hoặc giữ tài nguyên sau khi người dùng nghĩ rằng thao tác đã kết thúc.

Thiết kế test cần theo dõi toàn bộ vòng đời của operation: bắt đầu, đang chạy, nhận tín hiệu dừng, hoàn tất hoặc bị hủy, giải phóng tài nguyên và xử lý kết quả đến muộn. Cần phân biệt trạng thái của lời gọi bên ngoài với trạng thái thật của công việc nền. Hai trạng thái này có thể khác nhau trong một khoảng thời gian hoặc thậm chí không bao giờ đồng bộ nếu hệ thống không có cơ chế dừng.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này tập trung vào timeout, cancellation và công việc tiếp tục chạy sau khi caller dừng chờ. Nội dung bao gồm mô hình trạng thái, cancellation cooperative, deadline propagation, structured concurrency, race giữa completion và timeout, side effect sau timeout, cleanup, test double cho clock/scheduler, test xác định thứ tự và các ví dụ ở API, payment, queue và worker. Mục tiêu là tạo test case có expected result rõ ràng cho cả phản hồi của caller lẫn trạng thái cuối của công việc.

## 1. Timeout và cancellation là hai khái niệm khác nhau

Timeout là một giới hạn thời gian. Khi giới hạn bị vượt qua, hệ thống có thể trả lỗi, đánh dấu request hết hạn, ngừng chờ hoặc yêu cầu công việc dừng. Cách xử lý cụ thể phụ thuộc contract.

Cancellation là yêu cầu hủy một operation đang chạy. Nhiều runtime thực hiện cancellation theo kiểu cooperative: caller gửi tín hiệu, operation phải kiểm tra tín hiệu hoặc truyền nó xuống dependency rồi tự kết thúc an toàn. Gửi tín hiệu không đồng nghĩa operation đã dừng ngay.

### 1.1. Timeout của việc chờ

Một timeout wrapper có thể chỉ giới hạn thời gian caller chờ kết quả:

~~~text
result = await operation.withTimeout(3 seconds)
~~~

Khi hết ba giây, biểu thức chờ có thể trả Timeout, trong khi operation vẫn chạy. Nếu API không quy định việc hủy operation, test không được giả định công việc đã bị dừng.

### 1.2. Timeout có yêu cầu cancellation

Một contract khác có thể quy định: khi hết thời gian, hệ thống gửi cancellation tới operation và chờ cleanup trong một khoảng grace period:

~~~text
on timeout:
    requestCancellation(operation)
    await cleanup(operation, gracePeriod)
    return Timeout
~~~

Trong trường hợp này, test phải xác minh cancellation đã được phát, operation phản ứng theo cách được hỗ trợ, tài nguyên được giải phóng và side effect không xảy ra sau điểm hủy có hiệu lực.

### 1.3. Cancellation không nhất thiết đến từ timeout

Operation có thể bị hủy vì:

- Người dùng bấm Cancel.
- Client đóng kết nối.
- Parent task bị hủy.
- Ứng dụng đang shutdown.
- Một request mới thay thế request cũ.
- Một điều kiện nghiệp vụ khiến công việc không còn cần thiết.
- Người điều phối phát hiện kết quả không còn được sử dụng.

Các nguyên nhân này có thể có policy khác nhau về retry, log, response và side effect.

### 1.4. Bảng phân biệt

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Timeout | Caller được chờ trong bao lâu? | API trả timeout sau 3 giây |
| Cancellation request | Có yêu cầu operation dừng không? | Gửi cancellation token |
| Cancellation acknowledged | Operation đã nhận và phản hồi tín hiệu chưa? | Worker thoát vòng lặp |
| Operation terminated | Công việc đã thực sự kết thúc chưa? | Task hoàn tất và không còn chạy |
| Cleanup completed | Tài nguyên đã được giải phóng chưa? | Connection được đóng |
| Late completion | Kết quả đến sau khi caller đã timeout | Provider trả Approved muộn |

Không gộp các trạng thái này thành một boolean cancelled nếu hệ thống cần phân biệt chúng.

## 2. Mô hình vòng đời của một operation

Một operation bất đồng bộ có thể được mô hình hóa bằng các trạng thái sau:

~~~text
Created
   |
   v
Running ---------------------> Completed
   |
   +---- cancellation requested
   |              |
   |              v
   |          Cancelling
   |              |
   |              v
   |          Cancelled
   |
   +---- timeout observed
                  |
                  v
             TimedOut
                  |
                  +---- operation may still be Running
~~~

Sơ đồ cho thấy TimedOut có thể là trạng thái của lời gọi chờ, trong khi operation vẫn ở Running. Với một thiết kế khác, timeout sẽ phát cancellation và operation chuyển qua Cancelling rồi Cancelled.

### 2.1. Tách trạng thái caller và trạng thái operation

Theo dõi hai state machine:

**Caller/request**

- Waiting.
- ReturnedSuccess.
- ReturnedFailure.
- ReturnedTimeout.
- ReturnedCancelled.

**Operation**

- NotStarted.
- Running.
- CancellationRequested.
- Completed.
- Cancelled.
- Failed.

Ví dụ caller có thể ở ReturnedTimeout trong khi operation còn Running. Đây là trạng thái cần được kiểm tra nếu operation có side effect hoặc tiêu thụ tài nguyên.

### 2.2. Xác định terminal state

Terminal state là trạng thái mà operation không tiếp tục thực hiện công việc nghiệp vụ. Những trạng thái thường gặp:

- Completed.
- Cancelled.
- Failed.

TimedOut có thể là terminal state của caller nhưng chưa chắc là terminal state của operation. Nếu hệ thống dùng timeout như trạng thái operation, cần định nghĩa bằng chứng cho thấy worker đã dừng.

### 2.3. Transition cần được đặc tả

Với mỗi transition, ghi rõ:

- Điều kiện kích hoạt.
- Actor phát tín hiệu.
- Thời điểm transition có hiệu lực.
- State trước và sau.
- Side effect được phép.
- Hành vi khi tín hiệu lặp.
- Hành vi khi transition cạnh tranh.

Ví dụ, Running sang CancellationRequested chỉ cho biết tín hiệu đã được gửi. CancellationRequested sang Cancelled chỉ xảy ra khi operation đã kết thúc theo quy tắc của hệ thống.

## 3. Mô hình hóa công việc còn chạy sau timeout

Khi caller ngừng chờ, công việc có thể tiếp tục ở một thread, process, worker hoặc dịch vụ từ xa. Hãy coi đây là một tình huống nghiệp vụ và vận hành cần kiểm tra.

### 3.1. Kịch bản cơ bản

1. Caller bắt đầu operation A.
2. A gửi request tới dependency hoặc thực hiện tính toán.
3. Caller hết thời gian chờ và trả timeout.
4. A chưa nhận cancellation hoặc không hỗ trợ cancellation.
5. A tiếp tục chạy.
6. A tạo side effect hoặc trả kết quả.
7. Không còn caller nào nhận kết quả đó.

Đây là một operation mồ côi theo góc nhìn caller. Nó vẫn có thể tiêu thụ CPU, memory, connection hoặc tạo thay đổi dữ liệu.

### 3.2. Rủi ro

- Ghi dữ liệu sau khi request đã bị coi là thất bại.
- Thu tiền hoặc gửi lệnh hai lần khi client retry.
- Phát message khiến downstream thực hiện một hành động không còn hợp lệ.
- Giữ connection, lock, file handle hoặc worker slot.
- Tăng tải nền do operation không còn người chờ.
- Kết quả cũ ghi đè kết quả mới.
- Log và metric báo request timeout nhưng không phản ánh công việc vẫn đang chạy.

### 3.3. Câu hỏi test phải trả lời

- Timeout chỉ dừng chờ hay phải yêu cầu operation dừng?
- Nếu operation không thể dừng, ai chịu trách nhiệm theo dõi nó?
- Kết quả đến muộn được bỏ qua, lưu lại hay dùng để reconciliation?
- Side effect nào có thể xảy ra sau timeout?
- Client retry có thể tạo operation thứ hai không?
- Có giới hạn số operation mồ côi đang chạy không?
- Tài nguyên được giải phóng vào thời điểm nào?

## 4. Xác định contract của timeout

Trước khi viết test, chuyển câu “request timeout sau N giây” thành hành vi quan sát được.

### 4.1. Các dạng timeout khác nhau

- Caller wait timeout: caller dừng chờ kết quả.
- Execution timeout: operation không được phép tiếp tục quá giới hạn.
- Dependency timeout: lời gọi tới một dependency có timeout riêng.
- Queue wait timeout: message hoặc task không được chờ trong queue quá lâu.
- Overall deadline: toàn bộ workflow có một ngân sách thời gian chung.
- Idle timeout: kết nối hoặc phiên không có hoạt động trong một khoảng.

Một request có thể có nhiều loại timeout lồng nhau. Cần xác định timeout nào đang được kiểm tra và nó có truyền xuống dependency không.

### 4.2. Bảng contract ví dụ

| Điều kiện | Hành vi caller | Hành vi operation | Side effect |
|---|---|---|---|
| Hoàn tất trước deadline | Trả kết quả | Completed | Theo kết quả |
| Timeout, cancellation được hỗ trợ | Trả Timeout | Nhận tín hiệu và dừng theo policy | Không có side effect sau điểm hủy |
| Timeout, dependency không thể hủy | Trả Timeout | Có thể còn chạy | Phải kiểm soát kết quả muộn và side effect |
| Caller cancel trước deadline | Trả Cancelled | Nhận tín hiệu dừng | Theo điểm commit và policy |
| Operation hoàn tất đồng thời timeout | Theo quy tắc phân xử | Completed hoặc Cancelled | Chỉ một kết quả được commit |

### 4.3. Định nghĩa điểm timeout

Deadline có thể được đo từ lúc:

- Request được nhận.
- Request bắt đầu xử lý.
- Operation được đưa vào queue.
- Worker bắt đầu chạy.
- Dependency call bắt đầu.

Nếu không thống nhất điểm bắt đầu, test cùng một timeout value có thể tạo expected result khác nhau.

### 4.4. Deadline tuyệt đối và duration

Duration timeout như “chờ tối đa 2 giây” thường được chuyển thành deadline nội bộ. Trong hệ thống phân tán, truyền một deadline tuyệt đối hoặc ngân sách còn lại có thể tránh mỗi tầng cộng thêm toàn bộ timeout mới.

Không dùng monotonic timestamp từ process này làm deadline tuyệt đối cho process khác. Truyền một dạng có thể trao đổi hoặc ngân sách còn lại theo contract.

## 5. Cancellation cooperative và khả năng dừng

Cancellation cooperative yêu cầu operation chủ động phản hồi tín hiệu. Runtime có thể cung cấp cancellation token, context, interrupt hoặc signal. Cách thức cụ thể khác nhau nhưng nguyên tắc test tương tự.

### 5.1. Điểm kiểm tra cancellation

Operation nên kiểm tra cancellation tại những điểm an toàn:

- Trước khi bắt đầu công việc tốn kém.
- Giữa các batch hoặc vòng lặp.
- Trước khi gọi dependency tiếp theo.
- Trước khi commit side effect.
- Khi chờ I/O nếu dependency hỗ trợ hủy.
- Trong bước cleanup.

Không phải mọi instruction đều có thể bị dừng an toàn. Với transaction hoặc thao tác không thể đảo ngược, cần xác định điểm commit và policy rõ ràng.

### 5.2. Cancellation token

Token truyền tín hiệu hủy tới một hoặc nhiều thành phần:

~~~text
token = CancellationToken()
task = startWork(token)

token.cancel()
await task
~~~

Test cần xác minh:

- Token chuyển sang cancelled đúng một lần hoặc theo semantics đã chọn.
- Operation quan sát được tín hiệu.
- Tín hiệu được truyền tới dependency con.
- Operation kết thúc trong giới hạn cleanup.
- Lý do cancellation được giữ nếu contract cần phân biệt timeout, user cancel và shutdown.

### 5.3. Kiểm tra tại điểm an toàn

Nếu cancellation đến trước khi commit, operation có thể dừng và rollback. Nếu cancellation đến sau commit, hệ thống có thể trả kết quả đã commit hoặc trạng thái không chắc chắn. Không giả định cancellation có thể xóa bỏ một side effect đã xảy ra bên ngoài.

### 5.4. Dependency không hỗ trợ cancellation

Một HTTP client hoặc thư viện bên thứ ba có thể không hỗ trợ hủy thật sự. Hủy coroutine hoặc ngừng chờ response không nhất thiết đóng socket hoặc dừng remote server.

Trong trường hợp đó:

- Đặt timeout ở adapter nếu được hỗ trợ.
- Giới hạn concurrency và connection pool.
- Đặt deadline cho kết quả không còn được sử dụng.
- Bỏ qua hoặc reconcile kết quả muộn theo policy.
- Bảo đảm idempotency cho side effect.
- Theo dõi operation còn chạy sau timeout.

Test phải mô phỏng dependency không phản hồi cancellation để kiểm tra fallback.

## 6. Structured concurrency và phạm vi cancellation

Structured concurrency tổ chức task con theo vòng đời của task cha. Khi scope kết thúc, các task con được chờ hoặc hủy theo policy thay vì tiếp tục vô chủ.

### 6.1. Parent và child task

~~~text
Request scope
   |
   +-- load customer
   |
   +-- calculate price
   |
   +-- check inventory
~~~

Nếu request bị hủy, các task con liên quan thường cần nhận cancellation. Nếu một task con lỗi, scope có thể hủy các task còn lại tùy semantics của runtime.

### 6.2. Kiểm tra propagation

- Parent cancellation được truyền tới tất cả child cần dừng.
- Child không còn chạy sau khi scope kết thúc, trừ khi được tách có chủ đích.
- Một child hoàn tất không làm parent kết thúc sai nếu các child khác còn cần thiết.
- Exception của child được xử lý theo policy.
- Cleanup của child được chờ trong giới hạn được quy định.

### 6.3. Detached task

Detached task có thể tiếp tục sau khi scope cha kết thúc. Đây có thể là chủ đích, ví dụ ghi audit hoặc gửi notification qua background job. Nhưng task phải có owner, cơ chế giám sát, retry và shutdown rõ ràng.

Không tạo detached task cho công việc phụ thuộc vào request state đã hết vòng đời mà không có cách chuyển giao dữ liệu và trách nhiệm.

### 6.4. Test scope lifecycle

Tạo một parent task với hai child có checkpoint điều khiển được. Hủy parent, sau đó xác minh cả hai child nhận tín hiệu, cleanup hoàn tất và không có child tiếp tục tạo side effect ngoài policy. Bổ sung trường hợp một child đã commit trước khi parent bị hủy.

## 7. Race giữa completion, timeout và cancellation

Ba sự kiện có thể xảy ra gần nhau:

- Operation hoàn tất.
- Timeout được kích hoạt.
- Cancellation được yêu cầu.

Kết quả phụ thuộc vào thứ tự xử lý và điểm mà hệ thống coi là quyết định cuối cùng.

### 7.1. Ma trận thứ tự

| Thứ tự | Tình huống | Kết quả cần xác định |
|---|---|---|
| Completion trước timeout | Operation hoàn tất trước deadline | Trả kết quả thành công |
| Timeout trước completion | Caller hết hạn trước khi có kết quả | Timeout; xử lý completion muộn theo policy |
| Cancellation trước completion | Hủy được yêu cầu khi operation đang chạy | Dừng hoặc hoàn tất theo điểm commit |
| Completion đồng thời cancellation | Cả hai cạnh tranh | Một terminal outcome nhất quán |
| Completion đồng thời timeout | Callback hoàn tất và timer cùng ready | Theo quy tắc phân xử |
| Timeout rồi caller retry | Operation cũ có thể vẫn chạy | Không tạo side effect trùng |

### 7.2. Chọn winner một cách nguyên tử

Nếu completion và timeout cùng cố ghi kết quả, cần một cơ chế chỉ cho phép một bên thắng: atomic state transition, compare-and-set, promise settlement hoặc transaction có điều kiện.

Test cần xác minh:

- Chỉ một terminal outcome được công bố.
- Callback hoàn tất muộn không ghi đè timeout đã commit.
- Timeout không ghi đè kết quả đã hoàn tất trước đó.
- Side effect chỉ xảy ra theo outcome được phép.
- Retry không làm phát sinh một operation hiệu lực thứ hai.

### 7.3. Không dựa vào thứ tự callback ngẫu nhiên

Không giả định timer luôn chạy trước callback completion chỉ vì thời gian hiển thị bằng nhau. Scheduler có thể đưa cả hai callback vào hàng đợi và thực thi theo thứ tự khác nhau. Nếu contract yêu cầu một kết quả, code cần cơ chế phân xử; test phải điều khiển cả hai thứ tự.

### 7.4. Điểm tuyến tính hóa

Điểm tuyến tính hóa là thời điểm logic mà kết quả được xem như đã có hiệu lực. Có thể là lúc promise được settle, transaction commit hoặc state transition thành công. Ghi rõ điểm này để test có thể xác định completion đến trước hay đến sau.

## 8. Xử lý kết quả đến muộn

Khi caller đã timeout hoặc cancel, operation có thể vẫn trả kết quả. Hệ thống phải có policy cho kết quả đó.

### 8.1. Các policy thường gặp

- Discard: bỏ kết quả nếu không còn hữu ích.
- Observe only: ghi metric/log nhưng không thay đổi trạng thái nghiệp vụ.
- Reconcile: truy vấn hoặc đối chiếu với dependency để xác định side effect đã xảy ra chưa.
- Persist for later: lưu kết quả cho một workflow nền có owner.
- Compensate: thực hiện hành động bù nếu một side effect không còn hợp lệ và có thể bù.

Không có policy nào phù hợp mọi trường hợp. Payment, gửi email, cập nhật search index và tính toán thuần có rủi ro khác nhau.

### 8.2. Kết quả muộn không được ghi đè trạng thái mới

Ví dụ request A timeout. Người dùng gửi request B và B hoàn tất thành công. Sau đó A trả kết quả cũ. Nếu A ghi đè trạng thái của B, hệ thống có thể hiển thị dữ liệu lỗi thời.

Dùng version, request ID, fencing token hoặc điều kiện cập nhật để ngăn stale result ghi đè state mới. Test phải tạo đúng thứ tự B hoàn tất trước A.

### 8.3. Kết quả muộn từ payment provider

Timeout phía client không chứng minh giao dịch chưa được charge. Nếu provider trả Approved sau timeout:

- Gắn kết quả với payment attempt và idempotency key ban đầu.
- Không tạo một payment attempt mới chỉ vì caller retry.
- Cập nhật trạng thái hoặc reconciliation record theo policy.
- Không phát hai event thanh toán thành công.
- Ghi nhận correlation ID để điều tra.

### 8.4. Kết quả muộn từ computation thuần

Nếu operation chỉ tính toán và không có side effect, kết quả muộn có thể bị bỏ. Tuy nhiên, vẫn cần xác minh task dừng hoặc được thu hồi để không lãng phí CPU/memory và không làm cạn worker pool.

## 9. Side effect và điểm commit

Side effect là thay đổi quan sát được bên ngoài computation hiện tại: ghi database, charge, gửi email, phát message, cập nhật file hoặc gọi dịch vụ khác.

### 9.1. Chia operation thành các giai đoạn

~~~text
Validate input
      |
      v
Prepare work
      |
      v
External / irreversible action
      |
      v
Commit result
      |
      v
Cleanup
~~~

Cancellation trước side effect có thể dừng an toàn. Cancellation sau side effect cần kết quả rõ ràng: giữ, bù, reconcile hoặc đánh dấu không chắc chắn.

### 9.2. Kiểm tra side effect sau timeout

Test nên quan sát:

- Số bản ghi được tạo.
- Số giao dịch có hiệu lực.
- Số event được phát.
- Số email hoặc notification được gửi.
- Trạng thái resource sau khi operation muộn hoàn tất.
- Tài nguyên và lock còn giữ hay đã giải phóng.

Đừng chỉ kiểm tra response của caller. Caller có thể đã nhận timeout trong khi side effect vẫn xảy ra.

### 9.3. Idempotency

Idempotency giúp nhiều lần gửi cùng một logical command không tạo nhiều tác động có hiệu lực. Đây là lớp bảo vệ quan trọng khi timeout khiến caller không biết operation đã hoàn thành hay chưa.

Test cần kiểm tra:

- Cùng idempotency key và cùng payload.
- Cùng key nhưng payload khác.
- Retry trước khi operation cũ hoàn tất.
- Retry sau khi operation cũ hoàn tất.
- Kết quả đầu tiên đến muộn sau retry.
- Key hết hạn hoặc bị xóa theo policy.

### 9.4. Compensation không phải rollback tự động

Một hành động bù là một business operation mới, có thể thất bại và cần retry. Ví dụ hoàn tiền sau một charge không mong muốn. Test phải kiểm tra trạng thái trung gian, kết quả bù, duplicate compensation và khả năng reconciliation.

## 10. Deadline propagation qua nhiều tầng

Một request thường đi qua gateway, service, repository và external provider. Nếu mỗi tầng tự đặt timeout đầy đủ, tổng thời gian có thể vượt quá ngân sách caller.

### 10.1. Truyền deadline hoặc remaining budget

Ví dụ caller có ngân sách tổng 5 giây:

~~~text
overall deadline = request start + 5 seconds
remaining budget = overall deadline - current monotonic time
~~~

Mỗi tầng dùng ngân sách còn lại và dành phần phù hợp cho cleanup. Không cấp lại 5 giây cho mỗi dependency.

### 10.2. Kiểm tra propagation

- Child deadline không vượt overall deadline nếu contract yêu cầu.
- Dependency nhận remaining budget đúng.
- Tầng không bắt đầu công việc mới khi ngân sách đã hết.
- Timeout ở tầng con được ánh xạ thành lỗi phù hợp ở tầng cha.
- Cleanup có grace period được tính riêng hoặc nằm trong budget theo policy.

### 10.3. Deadline và clock domain

Trong cùng process, monotonic deadline giúp đo duration. Khi truyền qua network, dùng deadline có thể serialize hoặc remaining duration kèm quy tắc bảo vệ clock skew. Không truyền raw monotonic tick giữa máy.

### 10.4. Timeout lồng nhau

Nếu service có 4 giây, database call có 2 giây và provider call có 3 giây, test cần xác định các giới hạn này được tính theo thời điểm nào và có cùng một overall budget hay không. Nếu database mất 2 giây, provider không thể mặc nhiên có thêm 3 giây khi tổng request chỉ còn 2 giây.

## 11. Cleanup và giải phóng tài nguyên

Khi operation bị timeout hoặc cancellation, cleanup là một phần của contract vận hành.

### 11.1. Tài nguyên cần giải phóng

- Database connection và transaction.
- HTTP connection hoặc response body.
- File handle và temporary file.
- Lock, semaphore và lease.
- Worker slot hoặc thread.
- Subscription và event listener.
- Timer, scheduled callback và queue reservation.
- Memory buffer hoặc stream.

### 11.2. Cleanup phải an toàn khi chạy nhiều lần

Cancellation có thể được gửi nhiều lần hoặc cleanup có thể được gọi ở nhiều nhánh. Cleanup nên idempotent hoặc có state guard để không đóng/giải phóng cùng tài nguyên theo cách gây lỗi.

Test các trường hợp:

- Cleanup sau success.
- Cleanup sau failure.
- Cleanup sau cancellation.
- Cleanup sau timeout.
- Cleanup lặp.
- Cleanup khi một dependency đã tự đóng tài nguyên.

### 11.3. Grace period cho shutdown

Một hệ thống có thể cho operation một khoảng ngắn để dừng và cleanup sau cancellation. Nếu hết grace period, supervisor có thể force terminate hoặc bỏ worker. Test cần phân biệt:

- Cancellation requested.
- Grace period bắt đầu.
- Cleanup hoàn tất.
- Grace period hết.
- Force termination hoặc escalation.

Không coi việc hết grace period là bằng chứng tài nguyên đã được giải phóng nếu runtime không xác nhận.

### 11.4. Cleanup exception

Cleanup có thể thất bại. Cần xác định lỗi cleanup được ghi nhận thế nào và có làm mất lỗi gốc không. Nếu operation thất bại rồi cleanup cũng lỗi, test nên xác minh lỗi gốc vẫn được giữ và lỗi cleanup được đính kèm hoặc log theo policy.

## 12. Thiết kế test double cho timeout và cancellation

Test cần điều khiển thời gian và tiến độ operation mà không phụ thuộc scheduler thực.

### 12.1. Fake clock và scheduler

Fake clock điều khiển mốc thời gian. Fake scheduler điều khiển callback và timer. Với timeout duration, ưu tiên scheduler dùng monotonic time.

Test có thể:

1. Bắt đầu operation.
2. Giữ operation ở một checkpoint.
3. Tiến fake clock tới ngay trước deadline.
4. Xác minh caller vẫn chờ.
5. Tiến tới deadline.
6. Xác minh timeout và cancellation signal theo contract.
7. Cho operation phản hồi hoặc tiếp tục để kiểm tra late result.

### 12.2. Deferred operation

Deferred operation cho phép test tự quyết định khi nào task hoàn tất:

~~~text
gate = Deferred()
task = service.startWork(gate)

assert task.state == Running
gate.resolve(result)
assert await task == result
~~~

Để kiểm tra late completion, giữ gate chưa resolve khi timeout xảy ra rồi mới resolve sau đó.

### 12.3. Cancellation-aware fake

Fake dependency có thể ghi nhận cancellation signal và cho phép test chọn phản ứng:

- Dừng ngay.
- Dừng tại checkpoint tiếp theo.
- Bỏ qua cancellation và hoàn tất muộn.
- Chỉ dừng sau khi I/O trả về.

Những chế độ này giúp kiểm tra cả dependency cooperative lẫn dependency không thể hủy.

### 12.4. Không để fake quá giống production

Fake chỉ cần mô phỏng semantics liên quan đến test. Nếu fake có logic cancellation phức tạp giống production, nó có thể lặp lại cùng bug. Dùng integration test cho hành vi runtime hoặc adapter cần xác minh thật.

## 13. Tạo test xác định cho các race

Race giữa timeout, cancellation và completion phải được điều khiển bằng checkpoint hoặc synchronization primitive.

### 13.1. Test completion trước timeout

~~~text
test "returns result when work completes before deadline":
    scheduler = FakeScheduler()
    operation = DeferredOperation()
    caller = service.run(operation, timeout = 5 seconds)

    operation.complete(result)
    scheduler.flushReadyTasks()

    assert await caller == result
    assert operation.state == Completed
~~~

### 13.2. Test timeout rồi operation vẫn chạy

~~~text
test "reports timeout while uncancellable work continues":
    scheduler = FakeScheduler()
    operation = DeferredOperation(ignoresCancellation = true)
    caller = service.run(operation, timeout = 5 seconds)

    scheduler.advanceBy(5 seconds)

    assert await caller == Timeout
    assert operation.state == Running

    operation.complete(lateResult)
    assert service.stateWasNotOverwritten
~~~

Test này áp dụng khi dependency không hỗ trợ cancellation và contract cho phép công việc tiếp tục. Assertion về side effect cần cụ thể theo hệ thống.

### 13.3. Test cancellation được xử lý

~~~text
test "waits for cooperative cancellation and cleanup":
    operation = ControlledOperation()
    caller = service.run(operation, timeout = 5 seconds)

    scheduler.advanceBy(5 seconds)
    assert operation.cancellationRequested

    operation.reachCancellationCheckpoint()
    await caller

    assert operation.state == Cancelled
    assert operation.resourcesReleased
~~~

### 13.4. Test kết quả hoàn tất đồng thời timeout

Tạo hai lịch thực thi có kiểm soát:

- Completion callback chạy trước timeout callback.
- Timeout callback chạy trước completion callback.

Với mỗi thứ tự, xác minh chỉ một terminal outcome được công bố và state không bị callback đến sau ghi đè.

### 13.5. Test cancellation lặp

Gửi cancellation hai lần hoặc nhiều lần. Xác minh operation không tạo side effect trùng, cleanup không chạy nguy hiểm nhiều lần và kết quả cuối vẫn theo contract. Nếu lần hủy thứ hai có reason khác, kiểm tra policy chọn hoặc giữ cancellation reason nào.

## 14. Test theo tình huống nghiệp vụ

Timeout và cancellation không chỉ là lỗi kỹ thuật. Chúng ảnh hưởng tới hành vi người dùng và trạng thái nghiệp vụ.

### 14.1. Người dùng hủy upload

Kiểm tra:

- Upload chưa commit: file tạm được dọn.
- Upload đã commit: file hợp lệ được giữ theo policy.
- Chunk upload được retry: không nhân đôi chunk.
- Cancellation đến trong lúc finalize: chỉ một trạng thái cuối.
- Worker tiếp tục sau cancel: không công bố file đã hủy.

### 14.2. Hủy đặt chỗ

Một request đặt chỗ có thể timeout sau khi inventory đã được giữ. Test cần xác minh hold được release hoặc tiếp tục được theo dõi; client retry không tạo hai booking; kết quả muộn không ghi đè booking mới.

### 14.3. Hủy báo cáo nền

Nếu người dùng hủy report generation:

- Job chuyển sang trạng thái CancelRequested.
- Worker nhận tín hiệu tại checkpoint.
- File tạm được xóa.
- Không công bố artifact chưa hoàn tất.
- Job status cuối là Cancelled hoặc trạng thái phù hợp.
- Tài nguyên worker được giải phóng.

### 14.4. API client disconnect

Client disconnect có thể phát cancellation tới server, nhưng không phải mọi operation nên dừng. Ví dụ, một giao dịch đã commit có thể phải tiếp tục hoàn tất bookkeeping. Test cần phân biệt công việc gắn với response và công việc phải hoàn tất theo cam kết nghiệp vụ.

## 15. Test matrix cho timeout, cancellation và late work

Ma trận dưới đây là mẫu để thiết kế case. Thay expected result bằng contract thực tế của sản phẩm.

| ID | Tình huống | Caller | Operation | Kiểm tra side effect |
|---|---|---|---|---|
| TC-01 | Hoàn tất trước timeout | Nhận kết quả | Completed | Side effect đúng một lần |
| TC-02 | Timeout, operation cooperative | Timeout | Cancelled sau cleanup | Không có side effect sau điểm hủy |
| TC-03 | Timeout, operation không thể hủy | Timeout | Có thể còn Running | Kết quả muộn không ghi đè state |
| TC-04 | User cancel trước timeout | Cancelled | Dừng theo policy | Không thực hiện bước chưa commit |
| TC-05 | Completion cạnh tranh cancellation | Một outcome | Một terminal state | Không double commit |
| TC-06 | Completion cạnh tranh timeout | Theo arbitration | Completed hoặc dừng | Không callback ghi đè |
| TC-07 | Caller retry sau timeout | Kết quả retry | Operation cũ có thể còn chạy | Idempotency ngăn duplicate |
| TC-08 | Parent task bị hủy | Cancelled | Child nhận signal | Tất cả child được thu hồi |
| TC-09 | Cleanup lỗi | Timeout/cancel theo policy | Có lỗi cleanup | Giữ lỗi gốc và ghi lỗi cleanup |
| TC-10 | Shutdown trong lúc chạy | Theo shutdown policy | Dừng hoặc drain | Tài nguyên được giải phóng |
| TC-11 | Kết quả cũ đến sau request mới | Nhận kết quả mới | Kết quả cũ bị bỏ/reconcile | Không ghi đè state mới |
| TC-12 | Cancellation gửi nhiều lần | Một kết quả | Cleanup an toàn | Không side effect trùng |

## 16. Quan sát và truy vết operation mồ côi

Nếu operation có thể chạy sau khi caller timeout, hệ thống cần đủ dữ liệu để biết nó còn tồn tại và cuối cùng kết thúc ra sao.

### 16.1. Correlation và operation ID

Gắn các thông tin phù hợp:

- Request ID.
- Operation ID.
- Parent/child task ID.
- Correlation ID và trace ID.
- Idempotency key.
- Cancellation reason.
- Deadline và timeout budget.

Không dùng request ID thay operation ID nếu một request tạo nhiều công việc độc lập.

### 16.2. Metric hữu ích

- Số operation đang chạy sau caller timeout.
- Số cancellation request đã gửi.
- Tỷ lệ cancellation được acknowledge.
- Thời gian từ cancellation request tới termination.
- Số operation vượt cleanup grace period.
- Số late completion bị discard hoặc reconcile.
- Số side effect được xác nhận sau timeout.
- Số tài nguyên còn giữ sau terminal outcome.

### 16.3. Log cần phản ánh state transition

Ghi nhận thời điểm bắt đầu, timeout, cancellation request, cancellation acknowledged, operation termination, cleanup completion và late result. Dùng cùng operation ID để ghép sự kiện.

Tránh log payload nhạy cảm hoặc token. Ghi đủ metadata để điều tra mà không làm lộ dữ liệu.

### 16.4. Truy vết test

Mỗi test nên liên kết tới:

- Requirement hoặc business rule.
- Timeout/deadline policy.
- Component và dependency.
- State transition được kiểm tra.
- Side effect có hoặc không được phép.
- Operation ID/correlation ID trong bằng chứng.
- Kết quả cleanup và trạng thái cuối.

## 17. Những lỗi thiết kế và test anti-pattern

| Anti-pattern | Rủi ro | Hướng xử lý |
|---|---|---|
| Giả định timeout tự hủy operation | Công việc vẫn chạy và tạo side effect | Kiểm tra operation state và cancellation semantics |
| Chỉ assert caller nhận Timeout | Bỏ sót late work | Quan sát operation, state và resource |
| Hủy task nhưng không chờ cleanup | Tài nguyên còn giữ | Định nghĩa grace period và xác minh cleanup |
| Dùng sleep để tạo race | Test flaky | Dùng barrier, latch, deferred task và fake scheduler |
| Retry ngay sau timeout không có idempotency | Side effect trùng | Dùng key ổn định và reconciliation |
| Bắt mọi lỗi thành timeout | Mất nguyên nhân thật | Phân biệt timeout, cancellation và failure |
| Bỏ qua exception khi cleanup | Rò rỉ tài nguyên | Báo lỗi cleanup và giữ lỗi gốc |
| Detached task không có owner | Operation mồ côi khó quản lý | Có supervisor, registry và shutdown policy |
| Timeout riêng từng tầng không có overall budget | Tổng thời gian vượt SLA | Propagate deadline hoặc remaining budget |
| Callback muộn ghi đè state mới | Stale result corruption | Version, token hoặc conditional update |
| Test mock luôn cancellation thành công | Che dependency không cooperative | Test cả cancellation-aware và uncancellable fake |
| Tăng timeout để che deadlock | Che lỗi thực | Điều tra scheduling, lock và cleanup |

## 18. Quy trình thiết kế test

1. **Xác định operation:** công việc bắt đầu ở đâu, ai sở hữu và tạo side effect nào.
2. **Định nghĩa timeout:** điểm bắt đầu, loại timeout, deadline và expected caller response.
3. **Định nghĩa cancellation:** ai có thể yêu cầu, tín hiệu được truyền tới đâu và operation có hỗ trợ dừng không.
4. **Mô hình hóa state:** caller state, operation state, terminal state và cleanup state.
5. **Xác định điểm commit:** side effect nào đã xảy ra khi cancellation đến.
6. **Chọn policy cho late result:** discard, observe, reconcile, persist hoặc compensate.
7. **Kiểm tra race:** completion, timeout, cancellation và retry cạnh tranh.
8. **Chọn seam:** clock, scheduler, cancellation token, deferred dependency và resource fake.
9. **Thiết kế assertion:** caller response, operation termination, state, side effect và cleanup.
10. **Kiểm tra propagation:** parent/child task, dependency timeout và overall deadline.
11. **Tái lập:** dùng fake time và synchronization, không dựa vào sleep đoán.
12. **Truy vết:** lưu operation ID, correlation ID, reason, deadline và state transition.
13. **Bổ sung regression:** giữ test cho late side effect, duplicate operation và resource leak đã phát hiện.

## 19. Checklist trước khi chốt test suite

- [ ] Đã phân biệt timeout của caller với timeout thực thi của operation.
- [ ] Đã xác định timeout có phát cancellation hay chỉ dừng chờ.
- [ ] Có state riêng cho caller và operation.
- [ ] Có bằng chứng cho biết operation thực sự đã dừng.
- [ ] Cancellation signal được truyền tới child task và dependency cần thiết.
- [ ] Có test cho dependency không hỗ trợ cancellation.
- [ ] Completion, timeout và cancellation cạnh tranh được kiểm tra theo nhiều thứ tự.
- [ ] Chỉ một terminal outcome và một side effect có hiệu lực được commit.
- [ ] Late result không ghi đè state mới.
- [ ] Retry sau timeout được bảo vệ bằng idempotency hoặc reconciliation.
- [ ] Side effect trước và sau điểm commit được kiểm tra riêng.
- [ ] Cleanup chạy sau success, failure, timeout và cancellation.
- [ ] Cleanup lặp và cleanup exception được xử lý theo policy.
- [ ] Parent cancellation được truyền tới child task.
- [ ] Detached task có owner và cơ chế giám sát.
- [ ] Deadline/remaining budget được truyền qua các tầng đúng cách.
- [ ] Fake clock, scheduler và deferred operation giúp test tái lập.
- [ ] Race được tạo bằng synchronization thay vì sleep cố định.
- [ ] Operation mồ côi được quan sát bằng ID, metric và log.
- [ ] Test có traceability tới requirement, risk, state transition và side effect.

Timeout cho biết caller đã chờ đủ lâu; cancellation cho biết hệ thống đã yêu cầu công việc dừng. Hai việc này chỉ tương đương khi contract và runtime bảo đảm operation đã kết thúc. Khi thiết kế test, luôn theo dõi cả caller lẫn operation, kiểm tra kết quả đến muộn, side effect và cleanup. Điều đó giúp phát hiện các lỗi mà response timeout đơn lẻ không thể cho thấy, đồng thời bảo đảm retry và xử lý bất đồng bộ không làm dữ liệu hoặc trạng thái nghiệp vụ sai lệch.
