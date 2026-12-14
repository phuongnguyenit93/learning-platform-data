# Luồng, tác vụ bất đồng bộ và giả định sai về thời điểm hoàn thành

> **Chương:** Độ ổn định và tin cậy  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao phản hồi thành công chưa có nghĩa công việc đã hoàn tất?

Một khách hàng đặt vé xem phim. Ứng dụng gửi yêu cầu tạo đơn. API trả HTTP 202 và thông báo “Đã tiếp nhận yêu cầu”. Khách hàng thấy màn hình chuyển sang “Đang xử lý”. Vài giây sau, worker mới kiểm tra ghế, gọi cổng thanh toán, ghi nhận kết quả và phát hành vé.

Nếu test chỉ xác minh API trả 202, nhóm mới chứng minh hệ thống tiếp nhận yêu cầu. Test chưa chứng minh:
- Tác vụ đã được lưu bền vững để xử lý.
- Worker đã nhận và thực hiện tác vụ.
- Thanh toán đã thành công.
- Đơn hàng đã chuyển sang trạng thái cuối đúng.
- Vé đã được phát hành đúng một lần.
- Lỗi hoặc retry không tạo giao dịch trùng.
- Người dùng có thể quan sát trạng thái cuối.

Trong hệ thống bất đồng bộ, một thao tác thường trải qua nhiều giai đoạn và có thể kết thúc sau khi request ban đầu đã trả về. **Tiếp nhận**, **đưa vào hàng đợi**, **bắt đầu xử lý**, **hoàn thành nghiệp vụ** là các mốc khác nhau.

**Tác vụ bất đồng bộ (asynchronous task)** là công việc được tiếp nhận hoặc khởi tạo trong một thời điểm nhưng việc thực hiện và/hoặc trả kết quả cuối diễn ra độc lập với vòng đời request ban đầu. **Luồng bất đồng bộ (asynchronous workflow)** là chuỗi bước, sự kiện và chuyển trạng thái có thể được thực hiện bởi nhiều thành phần trong những thời điểm khác nhau.

Kiểm thử độ ổn định và tin cậy phải xác minh đúng mốc mà requirement cam kết, không suy diễn từ một tín hiệu trung gian như HTTP 202, message đã publish, worker đã ACK hoặc queue tạm thời rỗng.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Phân biệt tiếp nhận, enqueue, claim, bắt đầu, hoàn thành và thất bại.
- Mô tả vòng đời của tác vụ và workflow bất đồng bộ.
- Kiểm thử eventual consistency bằng điều kiện chờ có giới hạn.
- Thiết kế test cho retry, duplicate delivery, ordering, concurrency và idempotency.
- Phân biệt timeout của client với việc tác vụ phía server bị hủy.
- Kiểm tra cancellation, dead-letter, replay và recovery.
- Dùng correlation ID, workflow ID và trạng thái tác vụ để quan sát.
- Xây dựng bằng chứng về độ tin cậy thay vì chỉ kiểm tra phản hồi ban đầu.

## 2. Đồng bộ và bất đồng bộ khác nhau thế nào?

Trong xử lý đồng bộ, caller thường chờ kết quả của thao tác trong cùng request/response. Trong xử lý bất đồng bộ, caller nhận xác nhận tiếp nhận hoặc một mã tham chiếu, còn công việc tiếp tục ở background.

| Khía cạnh | Xử lý đồng bộ | Xử lý bất đồng bộ |
|---|---|---|
| Vòng đời request | Thường gắn với thời gian xử lý chính. | Có thể kết thúc trước khi công việc hoàn tất. |
| Phản hồi | Trả kết quả hoặc lỗi của thao tác. | Có thể chỉ xác nhận đã tiếp nhận. |
| Thời gian | Caller chờ xử lý. | Công việc có thể chờ queue, worker hoặc dependency. |
| Quan sát | Response thường là observation chính. | Cần theo dõi task/workflow state và side effect. |
| Failure | Có thể trả lỗi trực tiếp. | Có thể phát sinh sau response, cần trạng thái và cơ chế thông báo. |
| Retry | Caller có thể gửi lại request. | Broker/worker/caller có thể retry ở các tầng khác nhau. |

Một API bất đồng bộ thường trả về:
- Mã trạng thái tiếp nhận theo contract, ví dụ HTTP 202.
- taskId hoặc workflowId.
- URL hoặc cách truy vấn trạng thái.
- Thời điểm tạo và thông tin theo dõi.
- Hướng dẫn khi tác vụ thất bại hoặc cần thử lại.

Không phải mọi HTTP 202 đều có nghĩa message đã được lưu bền vững. Contract phải nói rõ hệ thống đã cam kết điều gì tại thời điểm trả response.

## 3. Phân biệt các mốc trong vòng đời tác vụ

Một lỗi thiết kế test thường gặp là dùng từ “hoàn tất” cho nhiều trạng thái khác nhau.

| Mốc | Ý nghĩa | Bằng chứng có thể dùng |
|---|---|---|
| **Received** | API hoặc gateway nhận request. | Request ID, response. |
| **Accepted** | Hệ thống chấp nhận xử lý theo chính sách. | HTTP response, task ID. |
| **Persisted/Enqueued** | Công việc đã được lưu hoặc đưa vào cơ chế hàng đợi. | Task record/outbox/broker confirmation theo contract. |
| **Claimed/Leased** | Worker nhận quyền xử lý công việc. | Lease/claim record, worker trace. |
| **Started** | Logic xử lý đã bắt đầu. | State transition, start event. |
| **Succeeded** | Tác vụ đạt kết quả cuối thành công theo định nghĩa. | Terminal state, output và invariant. |
| **Failed** | Tác vụ kết thúc thất bại hoặc hết khả năng retry. | Error category, terminal state. |
| **Cancelled** | Tác vụ đã được hủy theo semantics được công bố. | Cancel state và xác minh side effect. |
| **Dead-lettered** | Message được chuyển sang vùng xử lý lỗi theo policy. | DLQ record, reason, original message ID. |

Các hệ thống có thể dùng tên trạng thái khác. Test phải dựa trên state model của sản phẩm.

### 3.1. ACK không mặc nhiên là nghiệp vụ hoàn tất

Trong hệ thống message broker, ACK có thể có nghĩa consumer đã nhận hoặc đã xử lý message theo semantics của broker. Thời điểm ACK phụ thuộc thiết kế consumer:
- ACK sau khi lưu công việc vào database.
- ACK sau khi thực hiện xong nghiệp vụ.
- ACK sau khi chuyển message sang một queue khác.

Do đó, ACK không tự động chứng minh đơn đã thanh toán hoặc vé đã phát hành. Hãy xác định chính xác ACK đang xác nhận điều gì.

### 3.2. Queue rỗng không có nghĩa mọi workflow đã hoàn tất

Queue có thể rỗng trong khi:
- Worker đang xử lý message đã claim.
- Message đang chờ retry theo lịch.
- Công việc đã chuyển sang queue khác.
- Message bị dead-letter.
- Workflow đang chờ callback từ hệ thống ngoài.
- Trạng thái được ghi vào database nhưng read model chưa cập nhật.

Không dùng queue depth bằng zero làm oracle duy nhất cho hoàn thành nghiệp vụ.

## 4. Mô hình trạng thái và chuyển trạng thái

Mỗi loại task nên có state model rõ. Ví dụ:

~~~text
ACCEPTED
   |
   v
QUEUED ---> CANCELLED
   |
   v
RUNNING
   | \
   |  \ transient failure
   |   v
   |  RETRY_WAIT ---> RUNNING
   |
   +----> SUCCEEDED
   |
   +----> FAILED
   |
   +----> CANCEL_REQUESTED ---> CANCELLED
   |
   +----> DEAD_LETTERED
~~~

Sơ đồ chỉ minh họa. Một hệ thống có thể không dùng tất cả trạng thái hoặc có thêm PARTIALLY_COMPLETED, WAITING_FOR_EXTERNAL_RESULT, COMPENSATING và COMPENSATED.

### 4.1. Xác định chuyển trạng thái hợp lệ

Với mỗi transition, cần làm rõ:
- Ai được phép kích hoạt?
- Điều kiện trước là gì?
- Có side effect nào?
- Transition có nguyên tử không?
- Có thể lặp lại không?
- Nếu process crash giữa chừng, hệ thống phục hồi ra sao?
- Trạng thái nào là terminal?
- Có thể chuyển từ terminal state sang trạng thái khác không?

Ví dụ SUCCEEDED thường là terminal state, nhưng một workflow có thể có tác vụ hậu xử lý hoặc compensation riêng. Không tự giả định một task thành công có nghĩa toàn bộ nghiệp vụ vĩnh viễn kết thúc nếu contract còn các bước sau.

### 4.2. Kiểm tra transition bất hợp lệ

Ví dụ:
- QUEUED chuyển thẳng sang SUCCEEDED khi chưa có kết quả xử lý.
- CANCELLED lại chuyển sang RUNNING mà không có quy tắc resume.
- FAILED bị đánh dấu SUCCEEDED chỉ vì retry API trả 200.
- SUCCEEDED bị thực thi side effect lần nữa khi message duplicate đến.

Test cần kiểm tra cả transition được phép và transition bị từ chối.

## 5. Eventual consistency và thời điểm quan sát

Trong hệ thống phân tán, dữ liệu có thể được cập nhật ở một nơi trước khi các read model hoặc service khác nhìn thấy thay đổi. Đây là **eventual consistency**: nếu không có cập nhật mới và hệ thống tiếp tục hoạt động theo giả định, các bản sao/trạng thái liên quan sẽ hội tụ sau một khoảng thời gian.

Ví dụ:
1. Booking service ghi order vào database.
2. Event BookingCreated được publish.
3. Search/read model nhận event và cập nhật danh sách đơn.
4. UI truy vấn read model.

Ngay sau bước 1, query vào read model có thể chưa thấy order. Nếu requirement cho phép độ trễ ngắn, assertion tức thời có thể tạo false failure.

### 5.1. Cần xác định consistency requirement

Hỏi:
- Dữ liệu nào cần nhất quán ngay?
- Dữ liệu nào được phép cập nhật trễ?
- Độ trễ tối đa là bao nhiêu?
- Caller cần đọc từ nguồn nào?
- Có version/sequence để xác định dữ liệu mới hơn không?
- Điều gì xảy ra khi event bị trễ hoặc đến sai thứ tự?

Không dùng từ “eventual” để chấp nhận độ trễ vô hạn. Requirement cần nêu giới hạn hoặc tiêu chí vận hành có thể đo.

### 5.2. Assertion nên chờ điều kiện có ý nghĩa

Thay vì:
- Gửi request.
- Sleep 5 giây.
- Đọc một lần.
- Kết luận pass/fail.

Nên:
- Gửi request và lấy task/workflow ID.
- Poll endpoint hoặc quan sát event theo ID.
- Dừng khi trạng thái terminal mong muốn xuất hiện.
- Dừng thất bại khi có terminal failure hoặc deadline hết.
- Ghi trạng thái cuối cùng quan sát được.

Thời gian chờ phải dựa trên SLA/test environment, không chọn tùy tiện.

## 6. Thiết kế oracle cho tác vụ bất đồng bộ

Oracle cần phân biệt từng mốc và kết quả nghiệp vụ cuối.

Ví dụ với yêu cầu đặt vé:
- Response đầu tiên: request được chấp nhận và có taskId.
- Trạng thái trung gian: task được enqueue hoặc đang chạy.
- Kết quả cuối: order PAID, một payment logic, một ticket cho mỗi ghế đã đặt.
- Failure: task có mã lỗi và không để lại side effect trái phép.

### 6.1. Các lớp observation

| Lớp | Điều cần quan sát |
|---|---|
| API request/response | Request được nhận, task ID, contract. |
| Task status | Trạng thái, thời điểm, attempt, error. |
| Queue/broker | Message được publish/consume/ack theo semantics. |
| Worker | Bắt đầu, kết thúc, retry và exception. |
| Database | State transition, record và invariant. |
| External provider | Reference, callback và trạng thái sandbox. |
| Event/read model | Event được xử lý và dữ liệu hội tụ. |
| UI/notification | Người dùng thấy trạng thái và thông báo phù hợp. |

Không cần truy vấn mọi lớp cho mọi test. Chọn oracle đủ mạnh cho rủi ro và không làm test phụ thuộc implementation không cần thiết.

### 6.2. Đừng lấy chính trạng thái trung gian làm expected cuối

Nếu API trả ACCEPTED, assertion đó chỉ chứng minh acceptance. Test về phát hành vé phải chờ và kiểm tra terminal state cùng invariant của vé.

## 7. Chờ có giới hạn thay vì sleep cố định

Sleep cố định có hai vấn đề:
- Quá ngắn: test fail dù workflow chỉ xử lý chậm hơn dự kiến.
- Quá dài: test tốn thời gian dù workflow đã hoàn tất sớm.

Dùng polling theo điều kiện, có deadline và diagnostics.

~~~typescript
type TaskStatus =
  | "ACCEPTED"
  | "QUEUED"
  | "RUNNING"
  | "RETRY_WAIT"
  | "SUCCEEDED"
  | "FAILED"
  | "CANCELLED"
  | "DEAD_LETTERED";

async function waitForTerminalTask(
  taskId: string,
  readStatus: (id: string) => Promise<TaskStatus>,
  timeoutMs: number
): Promise<TaskStatus> {
  const deadline = Date.now() + timeoutMs;
  let lastStatus: TaskStatus = "ACCEPTED";

  while (Date.now() < deadline) {
    lastStatus = await readStatus(taskId);

    if (
      lastStatus === "SUCCEEDED" ||
      lastStatus === "FAILED" ||
      lastStatus === "CANCELLED" ||
      lastStatus === "DEAD_LETTERED"
    ) {
      return lastStatus;
    }

    await new Promise(resolve => setTimeout(resolve, 100));
  }

  throw new Error(
    "Task " + taskId + " did not reach terminal state within " +
    timeoutMs + "ms; last status=" + lastStatus
  );
}
~~~

Đây là pseudo-code minh họa. Trong test thực tế:
- Dùng timeout theo SLA và môi trường.
- Dùng backoff polling nếu cần tránh tạo tải quá lớn.
- Có thể dùng event subscription thay polling khi hệ thống hỗ trợ.
- Ghi lần quan sát cuối và correlation ID.
- Phân biệt task failure với test harness timeout.

Nếu thời gian là một dependency quan trọng, tiêm clock vào test hoặc dùng scheduler điều khiển được. Không dùng clock giả để kết luận worker production dùng timer thật hoạt động đúng; phần đó cần integration test phù hợp.

## 8. Accepted, timeout và client retry

Một giả định sai phổ biến: “Client bị timeout nghĩa là server chưa xử lý.” Điều đó không đúng trong nhiều tình huống.

Ví dụ:
1. Server nhận request.
2. Server lưu task.
3. Server bắt đầu xử lý.
4. Response bị mất trên mạng.
5. Client hết thời gian chờ và gửi lại request.

Server có thể đã tiếp nhận request đầu tiên. Request thứ hai có nguy cơ tạo task hoặc side effect trùng nếu không có idempotency.

### 8.1. Các loại timeout cần phân biệt

- **Client request timeout:** client không nhận response đúng hạn.
- **Queue wait timeout:** task chờ quá lâu chưa được worker claim.
- **Processing timeout:** worker chạy quá thời gian cho phép.
- **Dependency timeout:** gọi database/provider không nhận phản hồi.
- **Workflow deadline:** toàn bộ luồng vượt thời hạn nghiệp vụ.
- **Test timeout:** harness ngừng chờ kết quả.

Mỗi timeout có semantics và cách xử lý riêng.

### 8.2. Test tình huống response bị mất

- Gửi request với idempotency key K.
- Giả lập response bị mất sau khi server đã tiếp nhận.
- Gửi lại cùng key K.
- Xác minh hệ thống trả cùng task/reference hoặc kết quả tương đương theo contract.
- Xác minh chỉ có một workflow nghiệp vụ.
- Xác minh side effect không bị nhân đôi.

Không dùng request ID mới nếu mục tiêu là retry của cùng một thao tác logic.

## 9. Retry và backoff

Retry có thể giúp phục hồi lỗi tạm thời như network timeout, rate limit hoặc dependency unavailable. Nhưng retry không phải lúc nào cũng an toàn.

### 9.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Xử lý thường cân nhắc |
|---|---|---|
| Transient | Network reset, HTTP 503 tạm thời | Retry có giới hạn. |
| Throttling | HTTP 429, quota tạm thời | Tôn trọng Retry-After/backoff. |
| Permanent/business | Ghế không tồn tại, input không hợp lệ | Không retry tự động nếu dữ liệu không đổi. |
| Authentication/config | Credential sai, endpoint sai | Dừng và báo lỗi vận hành. |
| Unknown | Lỗi chưa phân loại | Chính sách thận trọng, giới hạn retry và điều tra. |

### 9.2. Exponential backoff và jitter

Backoff tăng thời gian chờ sau mỗi lần thất bại. Jitter thêm biến thiên để nhiều worker không cùng retry tại một thời điểm.

Ví dụ minh họa:
- Attempt 1: chờ khoảng 1 giây.
- Attempt 2: chờ khoảng 2 giây.
- Attempt 3: chờ khoảng 4 giây.
- Các lần sau theo giới hạn đã cấu hình.

Các con số trên không phải mặc định chung. Test cần kiểm tra:
- Số lần retry tối đa.
- Khoảng chờ và giới hạn tổng.
- Có tôn trọng Retry-After không.
- Retry có tạo side effect trùng không.
- Khi hết retry, task chuyển trạng thái nào.
- Có metric/log để nhận diện retry storm không.

### 9.3. Retry không được biến lỗi nghiệp vụ thành vòng lặp vô hạn

Nếu payment bị từ chối vì thẻ không hợp lệ, retry cùng request không tự làm giao dịch thành công. Phải phân biệt lỗi có thể phục hồi với lỗi cần thay đổi input hoặc can thiệp của người dùng.

## 10. Duplicate delivery và idempotency

Nhiều hệ thống queue cung cấp semantics giao nhận ít nhất một lần (at-least-once). Điều này có nghĩa message có thể được giao lại, ví dụ khi worker xử lý xong nhưng chưa ACK trước khi crash.

Không nên giả định một message chỉ đến đúng một lần.

**Idempotency** là tính chất mà việc thực hiện lặp lại cùng một thao tác logic không làm thay đổi kết quả nghiệp vụ ngoài mức đã định. Nó đặc biệt quan trọng khi client retry hoặc broker redeliver message.

### 10.1. Idempotency key và event ID

- Request ID: định danh một lần request truyền tải.
- Idempotency key: định danh một thao tác logic mà client muốn thực hiện một lần.
- Event ID: định danh một event cụ thể.
- Task ID: định danh task/work item.
- Workflow ID: định danh luồng nghiệp vụ tổng thể.

Các ID có thể được liên kết nhưng không mặc nhiên giống nhau.

### 10.2. Test duplicate

Với callback thanh toán:
1. Gửi event EVT-100.
2. Xác minh payment và ticket được tạo theo contract.
3. Gửi lại đúng event EVT-100.
4. Xác minh không tạo payment/ticket logic thứ hai.
5. Kiểm tra response lần lặp theo contract.
6. Kiểm tra audit/trace ghi nhận duplicate nếu yêu cầu.

### 10.3. Outbox và inbox pattern

- **Transactional outbox:** ghi thay đổi nghiệp vụ và outbox record trong cùng transaction; publisher đọc outbox để gửi event.
- **Inbox/deduplication:** consumer lưu event ID đã xử lý hoặc dùng unique constraint để tránh xử lý logic lặp.

Một broker có thể cung cấp bảo đảm exactly-once trong phạm vi tính năng hoặc transaction nhất định. Điều đó không tự động bảo đảm toàn bộ side effect nghiệp vụ chỉ xảy ra một lần xuyên qua database, payment provider, email và các service khác. Vẫn cần idempotency ở ranh giới nghiệp vụ, deduplication và kiểm tra integration phù hợp.

Test cần xác minh các failure window:
- Database commit nhưng publisher chưa gửi.
- Publisher gửi event nhưng chưa đánh dấu đã publish.
- Consumer xử lý nhưng crash trước ACK.
- Duplicate đến trong lúc event đầu đang xử lý.

Không chỉ test happy path một message duy nhất.

## 11. Ordering, concurrency và race condition

Message có thể đến sai thứ tự hoặc nhiều worker xử lý đồng thời. Nếu nghiệp vụ phụ thuộc thứ tự, hệ thống phải có cơ chế bảo vệ.

Ví dụ:
- PaymentSucceeded đến trước BookingCreated trong read model.
- Hai request đồng thời giữ cùng ghế.
- Hai worker cùng xử lý một task do lease hết hạn.
- Event cập nhật cũ đến sau event mới.
- Retry của bước trước đến sau bước tiếp theo.

### 11.1. Những chiến lược thường gặp

- Ordering theo partition/key.
- Version hoặc sequence number.
- Optimistic concurrency.
- Lock/lease có thời hạn.
- Compare-and-set/state transition có điều kiện.
- Idempotent consumer.
- Transactional update và constraint.

### 11.2. Test race có chủ đích

- Tạo barrier để nhiều request bắt đầu gần như đồng thời.
- Dùng cùng resource hoặc cùng idempotency key theo mục tiêu.
- Ghi execution/request/event ID.
- Xác minh invariant sau khi mọi tác vụ đã kết thúc.
- Chạy nhiều vòng trong môi trường phù hợp.
- Không dựa vào sleep để tạo concurrency.

Ví dụ: hai khách cùng yêu cầu giữ ghế A12. Kết quả hợp lệ có thể là một request thành công và một request bị từ chối; invariant cuối là chỉ một hold còn hiệu lực. Không assert request nào thắng nếu thứ tự không được quy định.

## 12. Timeout, lease và worker crash

Worker có thể crash giữa các bước. Hệ thống cần biết task đang chạy có còn được sở hữu hay không.

### 12.1. Lease

Lease là quyền xử lý có thời hạn. Worker claim task và giữ lease trong một khoảng. Nếu worker chết và không gia hạn, lease hết hạn để hệ thống có thể cho worker khác nhận lại.

Test cần kiểm tra:
- Worker gia hạn lease đúng.
- Lease hết hạn khi worker không còn hoạt động.
- Worker cũ không thể tiếp tục ghi kết quả nếu đã mất quyền sở hữu.
- Worker mới có thể tiếp tục theo semantics.
- Không tạo side effect trùng khi task được claim lại.

### 12.2. Crash window

Kiểm tra các điểm:
- Trước khi ghi state.
- Sau khi ghi state nhưng trước khi gọi dependency.
- Sau side effect nhưng trước khi ghi kết quả.
- Sau khi ghi kết quả nhưng trước ACK.
- Trong lúc publish event.
- Trong lúc cập nhật read model.

Không thể giả định một worker thực hiện nhiều thao tác phân tán như một transaction duy nhất. Cần test recovery và compensation theo thiết kế.

## 13. Cancellation không đồng nghĩa xóa task

Người dùng có thể bấm “Hủy đơn” khi task đang chạy. Hệ thống phải xác định cancellation có ý nghĩa gì:
- Chỉ ngăn task bắt đầu nếu còn queued.
- Yêu cầu worker dừng ở checkpoint an toàn.
- Đánh dấu cancel requested nhưng chờ cleanup.
- Hoàn tác/compensate các bước đã thực hiện.
- Không cho hủy sau một mốc không thể đảo ngược.

### 13.1. Phân biệt trạng thái

- CANCEL_REQUESTED: yêu cầu hủy đã được nhận.
- CANCELLED: hệ thống xác nhận task đã dừng theo semantics.
- COMPENSATING: đang hoàn tác side effect.
- COMPENSATED: compensation hoàn tất.
- TOO_LATE: không thể hủy theo policy.

### 13.2. Test cancellation

- Hủy khi task còn queued.
- Hủy khi worker đang chạy.
- Hủy ngay trước side effect.
- Hủy sau payment nhưng trước ticket issue.
- Gửi cancel lặp.
- Hủy task đã hoàn thành.
- Kiểm tra side effect đã xảy ra và compensation cần thiết.

Không khẳng định task đã hủy chỉ vì endpoint cancel trả 200/202. Phải kiểm tra trạng thái cuối và kết quả nghiệp vụ theo contract.

## 14. Failure, dead-letter và replay

Một task có thể thất bại sau nhiều lần retry. Hệ thống cần lưu thông tin đủ để vận hành và điều tra.

### 14.1. Dead-letter queue

Dead-letter queue (DLQ) thường giữ message không thể xử lý theo policy, ví dụ đã vượt retry limit hoặc có lỗi không thể phục hồi.

Kiểm tra:
- Message có được chuyển đúng DLQ?
- Original event ID và payload metadata có được giữ?
- Error category/reason có đủ?
- Secret/PII có được bảo vệ?
- Có alert/metric khi DLQ tăng?
- Replay có kiểm soát quyền và phạm vi không?

### 14.2. Replay an toàn

Replay không đơn giản là gửi message lại. Cần xác định:
- State hiện tại của workflow.
- Side effect nào đã xảy ra.
- Idempotency/deduplication còn hiệu lực không.
- Payload có còn hợp lệ với version schema hiện tại?
- Có cần compensation trước replay?
- Ai được quyền replay và có audit không?

Test replay phải chứng minh không tạo duplicate payment, order hoặc ticket.

## 15. Quan sát tiến độ và trạng thái tác vụ

Người dùng và hệ thống vận hành cần biết công việc đang ở đâu. Một status API có thể trả:

~~~json
{
  "taskId": "TASK-204",
  "workflowId": "BOOKING-901",
  "status": "RUNNING",
  "attempt": 2,
  "createdAt": "2026-12-14T10:00:00Z",
  "startedAt": "2026-12-14T10:00:03Z",
  "updatedAt": "2026-12-14T10:00:08Z"
}
~~~

Ví dụ này minh họa cấu trúc; field thực tế tùy contract.

### 15.1. Status API nên trả đủ thông tin cần thiết

- Task/workflow ID.
- Trạng thái hiện tại.
- Thời điểm tạo, bắt đầu, cập nhật và hoàn tất.
- Attempt/retry count nếu công khai.
- Error code an toàn khi thất bại.
- Result reference khi thành công.
- Cách tiếp tục, retry hoặc hủy nếu được hỗ trợ.

Không trả stack trace, secret hoặc dữ liệu nội bộ không dành cho caller.

### 15.2. Status phải nhất quán với nghiệp vụ

Nếu task báo SUCCEEDED, kết quả mà caller được hứa phải có thể quan sát theo contract. Nếu status là read model eventual, API cần nêu semantics hoặc version để caller biết trạng thái có thể trễ.

Không để status SUCCEEDED trước khi các điều kiện hoàn thành được cam kết đã đạt.

## 16. Correlation ID, trace và log

Một workflow có thể đi qua API gateway, booking service, broker, worker, payment adapter và notification service. Mỗi thành phần có log riêng.

Để nối chúng:
- Dùng workflow ID xuyên suốt nghiệp vụ.
- Dùng task ID cho work item.
- Dùng event ID cho message.
- Dùng correlation/trace ID để liên kết các request và span.
- Ghi attempt number và worker identity.
- Ghi state transition cùng timestamp có nguồn rõ.

### 16.1. Không nhầm các ID

Một workflow có thể tạo nhiều task và event. Nếu chỉ có một request ID ban đầu, việc tìm event retry hoặc callback ngoài sẽ khó. Hãy định nghĩa cách liên kết ID trong contract/observability.

### 16.2. Log phải hữu ích và an toàn

- Ghi event/state transition.
- Ghi lỗi đã phân loại và retry decision.
- Ghi latency/queue wait/processing duration.
- Mask secret và dữ liệu cá nhân.
- Dùng structured logging.
- Giữ log đủ lâu theo nhu cầu điều tra và chính sách.

## 17. Kiểm thử độ tin cậy và chỉ số vận hành

Test bất đồng bộ cần đánh giá không chỉ đúng/sai mà còn khả năng hoàn thành trong giới hạn.

Các chỉ số có thể gồm:
- Queue wait time.
- Processing duration.
- End-to-end completion time.
- Retry rate.
- Failure rate.
- Dead-letter count.
- Age of oldest queued task.
- Duplicate delivery/deduplication count.
- Cancellation completion time.
- Recovery time sau worker failure.

### 17.1. Phân biệt latency từng bước và thời gian toàn luồng

Một worker xử lý nhanh nhưng task chờ queue 10 phút vẫn tạo trải nghiệm chậm. Đo riêng:
- Thời gian từ accepted đến enqueued.
- Thời gian chờ trước claim.
- Thời gian processing.
- Thời gian chờ dependency/callback.
- Tổng thời gian từ accepted đến terminal state.

### 17.2. SLO và ngưỡng

Ví dụ requirement vận hành có thể nói:
- 99% task đặt vé hoàn tất trong 10 giây ở tải đã định.
- Task thất bại được hiển thị trạng thái trong 2 giây sau terminal failure.
- Không có duplicate ticket trong retry/replay.
- Task quá hạn được cảnh báo.

Đây chỉ là ví dụ. Ngưỡng thật phải do sản phẩm/vận hành thống nhất. Test cần ghi tải, môi trường, sample size và cách đo.

## 18. Chiến lược test cho luồng bất đồng bộ

Một portfolio test nên kiểm tra các lớp khác nhau:

| Loại test | Mục tiêu | Dependency |
|---|---|---|
| Unit | State transition, retry decision, idempotency logic. | Fake clock/repository hoặc stub. |
| Component | Worker xử lý message và cập nhật state. | Queue/DB test double hoặc container test. |
| Contract | Event schema, status API, provider callback. | Contract fixture/provider verification. |
| Integration | Broker, database, outbox/inbox, adapter. | Dependency thật trong môi trường test. |
| End-to-end | Request tới kết quả nghiệp vụ cuối. | Các service cần thiết và sandbox. |
| Resilience/fault injection | Crash, timeout, duplicate, retry, dependency unavailable. | Môi trường có thể kiểm soát lỗi. |
| Performance | Queue lag, throughput, completion latency. | Load generator và hạ tầng đại diện. |

Không dùng một test E2E duy nhất để thay mọi kiểm tra. Unit test nhanh cho rule; integration test xác minh semantics của broker/database; E2E chứng minh luồng quan trọng; fault-injection kiểm tra recovery.

## 19. Những anti-pattern thường gặp

| Giả định hoặc cách làm sai | Vì sao nguy hiểm | Cách làm tốt hơn |
|---|---|---|
| HTTP 202 nghĩa là hoàn tất | 202 thường chỉ xác nhận tiếp nhận. | Kiểm tra task/workflow terminal state. |
| Message đã publish nghĩa là consumer xử lý xong | Publish và consume là hai mốc. | Quan sát consumer/result theo correlation ID. |
| ACK nghĩa là nghiệp vụ hoàn tất | ACK semantics phụ thuộc vị trí ACK. | Xác định contract của ACK và kiểm tra state nghiệp vụ. |
| Queue rỗng nghĩa mọi task xong | Có in-flight, delayed retry hoặc workflow chờ callback. | Kiểm tra task registry và terminal states. |
| Client timeout nghĩa server chưa làm gì | Server có thể đã commit trước khi response mất. | Retry với idempotency key và xác minh duplicate. |
| Sleep cố định đủ để chờ | Không ổn định và tốn thời gian. | Poll condition có deadline và diagnostics. |
| Retry mọi lỗi | Tạo retry storm và lặp lỗi nghiệp vụ. | Phân loại transient/permanent, giới hạn retry. |
| Message chỉ đến một lần | Broker có thể redeliver. | Idempotent consumer và deduplication. |
| Hủy API trả 200 nghĩa task đã hủy | Có thể mới nhận yêu cầu hủy. | Chờ CANCELLED/COMPENSATED theo contract. |
| Replay DLQ luôn an toàn | Side effect cũ có thể đã xảy ra. | Kiểm tra state, idempotency và compensation trước replay. |
| Mock worker chứng minh broker thật đúng | Mock không kiểm tra delivery/ack/rebalance. | Broker integration và resilience tests. |
| Status SUCCEEDED nhưng output chưa sẵn sàng | State contract không nhất quán. | Chỉ công bố success khi điều kiện hoàn thành đã đạt. |

## 20. Ví dụ tổng hợp: workflow đặt vé bất đồng bộ

### 20.1. Luồng nghiệp vụ

1. Client gửi yêu cầu đặt vé với idempotency key.
2. Booking API xác thực request và tạo task/workflow.
3. Hệ thống lưu trạng thái tiếp nhận và thông tin cần xử lý.
4. Worker claim task.
5. Worker xác minh ghế và tạo hold.
6. Payment adapter yêu cầu thanh toán.
7. Callback hoặc kết quả provider cập nhật payment.
8. Worker phát hành vé và cập nhật order.
9. Status API trả SUCCEEDED cùng result reference.
10. Notification service gửi xác nhận.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Booking API
    participant Q as Queue
    participant W as Worker
    participant P as Payment Provider
    participant D as Database
    C->>A: POST booking + idempotency key
    A->>D: Persist task / outbox
    A-->>C: 202 Accepted + taskId
    D->>Q: Publish booking event
    Q->>W: Deliver event
    W->>D: Claim task / create hold
    W->>P: Request payment
    P-->>W: Payment result/callback
    W->>D: Commit payment, order, ticket
    W-->>Q: ACK after configured processing boundary
    C->>A: GET task status
    A->>D: Read workflow state
    A-->>C: SUCCEEDED + result reference
~~~

Sơ đồ minh họa một luồng. Vị trí commit, ACK, callback và publish thực tế phụ thuộc kiến trúc; test phải dựa trên contract triển khai.

### 20.2. Test cases cốt lõi

| ID | Tình huống | Expected result |
|---|---|---|
| ASYNC-01 | Request hợp lệ | Được tiếp nhận, có task ID và có thể truy vấn. |
| ASYNC-02 | Worker xử lý thành công | Workflow đạt SUCCEEDED; order/payment/ticket đúng. |
| ASYNC-03 | Worker chậm | Status vẫn trung thực; hoàn tất trong deadline đã định. |
| ASYNC-04 | Client timeout rồi retry cùng key | Một workflow logic, không duplicate side effect. |
| ASYNC-05 | Message được giao lặp | Consumer xử lý idempotent. |
| ASYNC-06 | Payment provider timeout | Retry theo policy; không thu tiền/tạo vé trùng. |
| ASYNC-07 | Lỗi nghiệp vụ vĩnh viễn | Không retry vô hạn; task FAILED với error an toàn. |
| ASYNC-08 | Worker crash sau side effect | Recovery không tạo side effect trùng. |
| ASYNC-09 | Hủy khi đang queued | Task hủy theo contract, không chạy side effect. |
| ASYNC-10 | Hủy khi payment đã thành công | Trạng thái/compensation phản ánh đúng khả năng hủy. |
| ASYNC-11 | Event đến sai thứ tự | Workflow giữ invariant hoặc xử lý/reject theo policy. |
| ASYNC-12 | Replay từ DLQ | Không duplicate order/payment/ticket; có audit. |

### 20.3. Assertions quan trọng

- Response ban đầu chứa task ID hợp lệ.
- Task được lưu bền vững theo cam kết acceptance.
- Status transition tuân thủ state model.
- Workflow chỉ báo SUCCEEDED khi điều kiện cuối đã đạt.
- Mỗi idempotency key tạo tối đa một kết quả nghiệp vụ logic.
- Số payment/ticket khớp invariant.
- Retry/duplicate không tạo side effect trùng.
- Task failure có error category và diagnostics.
- Cancellation/replay phản ánh đúng side effect đã xảy ra.
- Correlation ID nối được log của các thành phần.

## 21. Bài tập thực hành

### Tình huống

Một API xử lý import danh sách khách hàng. API trả 202 cùng taskId. Worker đọc file, kiểm tra từng dòng, lưu record hợp lệ và tạo báo cáo lỗi cho dòng không hợp lệ. Client đôi khi timeout rồi gửi lại request. Worker có thể restart giữa lúc xử lý.

**Yêu cầu:**
1. Xác định các mốc Received, Accepted, Enqueued, Started và terminal state.
2. Đề xuất state model cho import task.
3. Thiết kế test cho client retry cùng idempotency key.
4. Thiết kế test worker crash sau khi lưu một phần dữ liệu.
5. Xác định semantics của partial success.
6. Đề xuất retry policy cho lỗi transient và permanent.
7. Xác định khi nào task chuyển DLQ.
8. Đề xuất status API và correlation IDs.
9. Nêu assertions chứng minh import hoàn tất và không tạo duplicate.
10. Xác định metric để đánh giá độ tin cậy.

### Gợi ý lời giải

- Acceptance cần trả task ID và bảo đảm task được lưu theo contract.
- State model có thể gồm ACCEPTED, QUEUED, RUNNING, RETRY_WAIT, SUCCEEDED, PARTIALLY_COMPLETED, FAILED và CANCELLED.
- Retry cùng key phải trả về cùng task hoặc kết quả tương đương, không tạo import task logic thứ hai.
- Worker cần checkpoint hoặc cơ chế idempotent để xử lý lại các dòng đã commit.
- Partial success phải được định nghĩa: record hợp lệ được giữ hay rollback toàn bộ.
- Lỗi file không hợp lệ là permanent; lỗi database/network tạm thời có thể retry theo giới hạn.
- Khi vượt retry policy, message được chuyển DLQ và có reason.
- Status API nên có task ID, state, attempt, timestamps, progress/result reference và error code an toàn.
- Assertions kiểm tra số record duy nhất, báo cáo lỗi đúng, task terminal và không có side effect duplicate.
- Metric gồm queue wait, processing duration, completion latency, retry rate, failure rate, DLQ count và duplicate count.

## 22. Checklist kiểm thử luồng và tác vụ bất đồng bộ

**Contract và state model**
- [ ] Đã phân biệt accepted, enqueued, started và completed?
- [ ] State transition hợp lệ và terminal states được định nghĩa?
- [ ] ACK có semantics rõ?
- [ ] API status/result contract đã được mô tả?
- [ ] Eventual consistency có giới hạn quan sát?

**Độ tin cậy**
- [ ] Retry phân loại transient/permanent?
- [ ] Có retry limit, backoff và jitter phù hợp?
- [ ] Consumer xử lý duplicate/idempotency?
- [ ] Ordering/concurrency/race được kiểm tra?
- [ ] Worker crash và lease expiry có recovery?
- [ ] Timeout client được phân biệt với timeout task?
- [ ] Cancellation và compensation có semantics rõ?
- [ ] DLQ và replay có kiểm soát?

**Test và quan sát**
- [ ] Test chờ condition có deadline thay vì sleep tùy ý?
- [ ] Oracle kiểm tra terminal result và invariant nghiệp vụ?
- [ ] Có test duplicate, retry, out-of-order và partial failure?
- [ ] Workflow/task/event/correlation IDs được liên kết?
- [ ] Log/trace không lộ secret hoặc dữ liệu nhạy cảm?
- [ ] Metric đo queue wait và end-to-end completion?

**Kết luận**
- [ ] PASS chỉ được ghi khi điều kiện hoàn thành được cam kết đã đạt?
- [ ] Failure/blocked/timeout được phân biệt?
- [ ] Bằng chứng đủ để tái hiện và xác định bước lỗi?
- [ ] Giới hạn test và dependency chưa kiểm tra được ghi rõ?

## 23. Ghi nhớ

**Một request được tiếp nhận chưa có nghĩa workflow đã hoàn thành.** Accepted, enqueued, claimed, started, ACK, succeeded và failed là các mốc khác nhau. Test cần xác định sản phẩm cam kết ở từng mốc, dùng task/workflow ID để theo dõi và chỉ kết luận thành công khi điều kiện cuối theo contract đã đạt.

Luồng bất đồng bộ phải được kiểm tra với eventual consistency, timeout, retry, duplicate delivery, idempotency, ordering, concurrency, worker crash, cancellation, DLQ và replay. Dùng điều kiện chờ có giới hạn thay cho sleep tùy ý; phân biệt timeout của client với trạng thái của task; kiểm tra cả state và side effect. Correlation ID, trace, status API và metric giúp nối các bước thành một bằng chứng có thể điều tra.

Trước khi đánh dấu test PASS, hãy hỏi: **“Tôi đang chứng minh request được nhận, message được giao hay nghiệp vụ đã hoàn thành; trạng thái cuối và side effect nào chứng minh điều đó?”**
