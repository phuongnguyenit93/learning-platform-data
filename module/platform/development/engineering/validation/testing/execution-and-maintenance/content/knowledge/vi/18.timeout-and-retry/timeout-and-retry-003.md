# Timeout có hủy công việc nền hay chỉ dừng chờ kết quả

Timeout thường bị hiểu nhầm là thao tác tự động dừng công việc. Trên thực tế, timeout chỉ xác định một giới hạn thời gian cho một hoạt động chờ hoặc xử lý cụ thể. Khi thời hạn hết, client có thể ngừng chờ response, HTTP client có thể đóng request, gateway có thể ngừng chờ upstream, hoặc worker có thể đánh dấu một attempt quá hạn. Những hành động này không tự động bảo đảm công việc phía sau đã dừng.

Muốn hủy công việc thật sự, hệ thống cần truyền tín hiệu cancellation đến thành phần đang thực thi, thành phần đó phải nhận biết tín hiệu, kiểm tra ở các điểm an toàn và dừng hoặc bù trừ side effect theo quy tắc nghiệp vụ. Trong hệ thống phân tán, tín hiệu hủy có thể đến muộn, không đến được worker hoặc đến sau khi kết quả đã commit. Vì vậy, trạng thái timeout của caller và trạng thái thực tế của job phải được theo dõi riêng.

Bài này phân biệt timeout, deadline và cancellation; phân tích hành vi ở frontend, HTTP client, gateway, server, queue, worker và dependency; giải thích vì sao retry sau timeout có thể tạo công việc trùng; và hướng dẫn thiết kế, kiểm thử, ghi bằng chứng để biết công việc đã dừng, vẫn chạy hay đã hoàn tất sau khi caller hết thời gian chờ.

## 1. Timeout, deadline và cancellation là ba khái niệm khác nhau

Ba khái niệm thường đi cùng nhau nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Tác động trực tiếp |
|---|---|---|
| Timeout | Giới hạn thời gian chờ hoặc thực hiện một thao tác | Hết hạn thì thao tác chờ hoặc attempt được báo timeout |
| Deadline | Thời điểm tuyệt đối mà công việc cần hoàn tất hoặc không còn được tiếp tục | Các thành phần dùng chung mốc thời gian để quyết định còn được phép xử lý bao lâu |
| Cancellation | Yêu cầu dừng một công việc đang chạy hoặc chưa bắt đầu | Thành phần thực thi phải nhận và xử lý tín hiệu hủy |

Ví dụ: client đặt timeout 5 giây khi gọi API. Sau 5 giây client ngừng chờ. Điều đó chỉ chứng minh response chưa đến trong 5 giây; server có thể vẫn đang xử lý.

Nếu request mang deadline 5 giây và server truyền deadline xuống các dependency, từng thành phần có thể chủ động dừng khi thời gian còn lại bằng zero. Tuy nhiên, deadline cũng không tự dừng một đoạn code không kiểm tra deadline.

Nếu client gửi yêu cầu cancel cho job, worker cần nhận tín hiệu đó và dừng tại điểm an toàn. Nếu worker đã commit giao dịch hoặc gửi email, cancellation có thể đến quá muộn để đảo ngược side effect.

## 2. Timeout xảy ra ở lớp nào?

Một luồng request có thể có nhiều timeout độc lập:

~~~text
Browser / Client
    |
    | client request timeout
    v
Load balancer / Gateway
    |
    | upstream response timeout
    v
API server
    |
    | server execution deadline
    v
Queue / Broker
    |
    | message visibility / lease timeout
    v
Worker
    |
    | job deadline / step timeout
    v
Database / External dependency
      connection, query, read, write timeout
~~~

Mỗi timeout có ý nghĩa riêng:

- Client timeout: caller ngừng chờ response.
- Gateway timeout: gateway ngừng chờ upstream và có thể trả 504.
- Server deadline: application giới hạn thời gian xử lý request.
- Queue visibility/lease timeout: message có thể được giao lại nếu chưa ACK hoặc lease không được gia hạn.
- Worker timeout: một attempt hoặc job vượt quá thời gian được phép.
- Dependency timeout: lời gọi database hoặc dịch vụ ngoài không hoàn tất trong thời hạn.

Timeout ở lớp ngoài không chứng minh các lớp bên trong đã dừng. Ví dụ gateway trả 504 nhưng backend vẫn tiếp tục query database và commit kết quả. Một message hết visibility timeout có thể được giao lại trong khi worker cũ vẫn chạy nếu worker chưa thực sự dừng.

## 3. Client timeout thường chỉ dừng chờ

Giả sử client gọi endpoint tạo báo cáo:

~~~http
POST /reports
~~~

Client chờ tối đa 5 giây. Sau 5 giây, thư viện HTTP trả timeout exception. Có ít nhất ba khả năng:

1. Request chưa đến server.
2. Server đã nhận nhưng chưa bắt đầu xử lý.
3. Server đã nhận và vẫn đang xử lý hoặc đã hoàn tất nhưng response bị chậm/mất.

Client thường không thể phân biệt các trường hợp này chỉ từ timeout exception.

Đối với GET không có side effect, caller có thể gọi lại theo policy. Với POST tạo đơn hàng, thanh toán hoặc job, retry mù có thể tạo bản ghi hoặc tác vụ thứ hai. Client cần idempotency key hoặc operation ID để tra cứu kết quả của lần gửi trước.

Tên exception như `SocketTimeoutException`, `TimeoutException` hoặc `AbortError` cho biết loại chờ bị hết hạn/hủy ở phía client; nó không phải bằng chứng rằng server đã hủy công việc.

## 4. HTTP request bị abort có hủy server processing không?

Khi browser hoặc HTTP client abort request, kết nối có thể bị đóng hoặc stream bị hủy. Server có thể nhận biết client đã ngắt kết nối, nhưng hành vi tiếp theo phụ thuộc vào server framework và code ứng dụng.

Một số server có thể:

- Phát hiện socket đã đóng.
- Hủy đọc/ghi response.
- Phát cancellation signal cho request scope.
- Hủy downstream call nếu framework hỗ trợ propagation.

Nhưng application code có thể vẫn tiếp tục nếu:

- Đã chuyển công việc sang executor hoặc queue.
- Đang chạy tác vụ không kiểm tra cancellation.
- Đang thực hiện database transaction không gắn với request lifecycle.
- Đã gửi message hoặc gọi external service.
- Framework không truyền disconnect thành cancellation.

Do đó, abort HTTP chủ yếu tác động đến vòng đời kết nối/request ở client và server. Không giả định nó xóa job đã enqueue hoặc đảo ngược side effect đã xảy ra.

## 5. API đồng bộ và API bất đồng bộ có semantics khác nhau

Với API đồng bộ, response thường đại diện cho kết quả xử lý của request trong cùng luồng tương tác. Nếu server hỗ trợ cancellation, việc client disconnect có thể được truyền vào request handler, nhưng không có bảo đảm chung cho mọi framework.

Với API bất đồng bộ, response thường xác nhận việc tiếp nhận hoặc tạo operation:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-123
~~~

~~~json
{
  "operationId": "op-123",
  "status": "ACCEPTED",
  "statusUrl": "/operations/op-123"
}
~~~

Sau khi trả 202, API request có thể đã kết thúc trong khi job còn nằm trong queue. Client hết timeout khi chờ status không làm operation bị hủy. Muốn hủy, API cần một thao tác riêng, ví dụ:

~~~http
POST /operations/op-123/cancellation
~~~

Hoặc một endpoint cancel được định nghĩa rõ trong contract. Response của yêu cầu hủy có thể là 202 Accepted vì việc hủy cũng cần worker xử lý bất đồng bộ.

## 6. Mô hình trạng thái của job và yêu cầu hủy

Không nên dùng một trường boolean cancelled để biểu diễn toàn bộ quá trình. Nên định nghĩa state machine rõ ràng:

| Trạng thái | Ý nghĩa |
|---|---|
| ACCEPTED | Hệ thống đã ghi nhận operation |
| QUEUED | Đang chờ worker |
| RUNNING | Worker đang xử lý |
| CANCEL_REQUESTED | Đã ghi nhận yêu cầu hủy |
| CANCELLING | Worker đang dừng ở điểm an toàn hoặc thực hiện compensation |
| CANCELLED | Công việc đã dừng theo quy tắc đã định nghĩa |
| SUCCEEDED | Công việc hoàn tất trước khi cancellation có hiệu lực |
| FAILED | Công việc thất bại |
| TIMED_OUT | Deadline của job/attempt đã hết theo policy |
| UNKNOWN | Chưa xác định được kết quả sau mất liên lạc hoặc crash |
| PARTIAL | Một phần side effect đã hoàn tất và cần xử lý tiếp |

Các trạng thái terminal thường gồm SUCCEEDED, FAILED, CANCELLED và TIMED_OUT, nhưng UNKNOWN hoặc PARTIAL có thể cần reconciliation trước khi đóng.

Một luồng cancellation có thể là:

~~~text
QUEUED -> CANCEL_REQUESTED -> CANCELLED

RUNNING -> CANCEL_REQUESTED -> CANCELLING -> CANCELLED
                                   |
                                   +-> PARTIAL
                                   |
                                   +-> SUCCEEDED
                                   |
                                   +-> FAILED
~~~

Nếu job hoàn tất trước khi tín hiệu hủy có hiệu lực, kết quả cuối có thể vẫn là SUCCEEDED. API cần định nghĩa rõ thứ tự ưu tiên khi completion và cancellation cạnh tranh.

## 7. Cancellation cần được truyền đến worker

Để hủy job bất đồng bộ, hệ thống cần một cơ chế truyền tín hiệu:

- Cập nhật trạng thái operation trong database.
- Gửi cancellation message đến queue hoặc control channel.
- Đặt cancellation flag trong shared store.
- Gọi API cancel của worker hoặc dependency.
- Dùng token/context được truyền qua các lớp gọi.
- Hủy lease hoặc yêu cầu worker dừng theo protocol.

Một cách triển khai phổ biến là lưu trạng thái yêu cầu hủy cùng operation ID:

~~~sql
UPDATE operations
SET cancel_requested_at = now(),
    status = 'CANCEL_REQUESTED'
WHERE operation_id = :operation_id
  AND status IN ('QUEUED', 'RUNNING');
~~~

Worker kiểm tra trạng thái tại các điểm an toàn. Nếu job đã terminal, lệnh update không tác động hoặc trả kết quả conflict theo contract.

Chỉ ghi CANCEL_REQUESTED không có nghĩa job đã dừng. Hệ thống cần một xác nhận từ worker hoặc một reconciliation process trước khi báo CANCELLED.

## 8. Cooperative cancellation và điểm dừng an toàn

Trong cooperative cancellation, thành phần đang thực thi chủ động kiểm tra tín hiệu hủy. Ví dụ:

~~~java
for (Record record : records) {
    cancellationToken.throwIfCancellationRequested();

    process(record);
    persistCheckpoint(record.id());
}
~~~

Worker chỉ dừng ở những điểm mà trạng thái dữ liệu vẫn nhất quán. Nếu dừng giữa một thao tác không nguyên tử, có thể để lại dữ liệu một phần.

Điểm kiểm tra cancellation nên được đặt:

- Trước khi bắt đầu một step có side effect.
- Giữa các batch hoặc chunk dữ liệu.
- Trước khi gọi dependency tốn thời gian.
- Sau khi một step hoàn tất và trước step tiếp theo.
- Trước khi commit nếu transaction có thể hủy an toàn.
- Trước khi phát event hoặc gửi notification.

Không kiểm tra cancellation chỉ một lần lúc worker khởi động nếu job có thể chạy lâu. Cũng không kiểm tra ở mọi instruction nếu overhead lớn; chọn checkpoint theo ranh giới nghiệp vụ và khả năng phục hồi.

## 9. Cancellation không phải rollback

Dừng công việc và hoàn tác side effect là hai việc khác nhau.

Ví dụ job import 10.000 record:

- Worker đã ghi 4.000 record.
- Caller gửi cancel.
- Worker dừng trước batch tiếp theo.

Job đã dừng, nhưng 4.000 record đầu vẫn tồn tại. Kết quả đúng có thể là PARTIAL hoặc CANCELLED_WITH_PARTIAL_RESULT tùy contract, kèm thông tin số record đã xử lý.

Để rollback toàn bộ, mọi thay đổi phải nằm trong một transaction có thể rollback và chưa commit. Với công việc kéo dài hoặc nhiều hệ thống, một transaction lớn thường không khả thi.

Có thể cần:

- Checkpoint và resume.
- Compensation action.
- Xóa dữ liệu thuộc operation theo ownership.
- Đánh dấu resource ở trạng thái incomplete.
- Reconciliation để xác định side effect đã xảy ra.
- Giữ evidence để điều tra.

Không báo “đã hủy hoàn toàn” nếu một side effect không thể đảo ngược đã xảy ra.

## 10. Thread interruption không đảm bảo code đã dừng

Trong Java, `Future.cancel(true)` yêu cầu interrupt thread đang thực thi nếu task đã chạy. Nó không buộc JVM dừng ngay lập tức. Code phải phản ứng với interrupt hoặc gọi API blocking có hỗ trợ interrupt.

Ví dụ cooperative handling:

~~~java
void processItems(List<Item> items) {
    for (Item item : items) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Cancellation requested");
        }

        process(item);
    }
}
~~~

Nếu code bắt InterruptedException, thông thường cần khôi phục interrupt flag hoặc truyền exception lên tầng điều phối:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Worker interrupted");
}
~~~

Không nuốt interrupt rồi tiếp tục chạy như không có gì xảy ra. Cũng không dùng Thread.stop() để cưỡng bức dừng vì có thể làm hỏng invariant và để lock/resource ở trạng thái không an toàn.

`CompletableFuture.cancel()` cũng không phải bảo đảm mọi công việc upstream hoặc downstream đều bị dừng. Cần hiểu executor, supplier, HTTP client và dependency được kết nối thế nào.

## 11. Cancellation trong JavaScript và browser

Với Fetch API, AbortController cho phép hủy việc chờ/đọc response ở phía client:

~~~javascript
const controller = new AbortController();

const timeoutId = setTimeout(() => {
  controller.abort();
}, 5000);

try {
  const response = await fetch("/api/reports", {
    method: "POST",
    signal: controller.signal
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  return await response.json();
} catch (error) {
  if (error.name === "AbortError") {
    // Client đã abort request.
    // Chưa thể kết luận server đã dừng công việc.
  } else {
    throw error;
  }
} finally {
  clearTimeout(timeoutId);
}
~~~

Đoạn code này hủy request ở browser sau 5 giây. Nếu server đã enqueue job, job có thể tiếp tục chạy. Nếu sản phẩm cần hủy công việc nền, frontend phải gọi cancellation endpoint bằng operation ID và theo dõi trạng thái hủy.

Phải phân biệt AbortError do timeout tự đặt, do component unmount hoặc do người dùng chủ động rời trang. Những nguyên nhân này có thể có ý nghĩa nghiệp vụ khác nhau.

## 12. Timeout của database và transaction

Database query timeout có thể làm query bị hủy, nhưng kết quả phụ thuộc driver, database engine và transaction state.

Cần phân biệt:

- Connection timeout: không lấy được kết nối.
- Statement/query timeout: câu lệnh vượt thời gian cho phép.
- Lock timeout: không lấy được lock trong giới hạn.
- Transaction timeout: transaction tồn tại quá lâu theo policy.
- Client socket timeout: client ngừng chờ response từ database.

Nếu statement timeout xảy ra trong transaction, transaction có thể chuyển sang trạng thái aborted và cần rollback. Không được tiếp tục commit transaction sau lỗi nếu engine đánh dấu transaction failed.

Nếu client mất kết nối khi commit, kết quả commit có thể không rõ đối với client: database có thể đã commit nhưng acknowledgement bị mất. Cần truy vấn trạng thái bằng transaction/business ID hoặc idempotency key, không retry một mutation không có bảo vệ.

## 13. Timeout ở HTTP client và downstream call

Một worker có thể gọi nhiều dependency. Mỗi call cần timeout riêng và nằm trong deadline tổng của job.

Ví dụ:

~~~text
Job deadline: 30 seconds
  |
  +-- Read source:       max 5 seconds
  |
  +-- Transform:        remaining budget
  |
  +-- Write storage:     max 10 seconds
  |
  +-- Publish event:     remaining budget
~~~

Không nên đặt mỗi step timeout dài hơn deadline tổng. Nếu job còn 2 giây nhưng downstream client có timeout 20 giây, worker có thể tiếp tục chạy vượt deadline.

Trước mỗi call, tính thời gian còn lại và đặt timeout không vượt quá budget. Khi downstream timeout, xác định liệu operation phía provider có thể đã hoàn tất dù response không về hay không. Với thao tác tạo tài nguyên, dùng idempotency key hoặc query trạng thái trước khi retry.

## 14. Propagate deadline xuyên service

Trong hệ thống nhiều service, deadline nên được truyền theo request context hoặc metadata có quy ước. Mỗi service tính thời gian còn lại thay vì bắt đầu lại một timeout đầy đủ.

Ví dụ:

~~~text
Caller deadline: 12:00:10.000
  |
  +-- Gateway receives at 12:00:01.000
  |      remaining: 9 seconds
  |
  +-- Service A receives at 12:00:02.000
  |      remaining: 8 seconds
  |
  +-- Service B receives at 12:00:04.000
         remaining: 6 seconds
~~~

Nếu mỗi service đặt timeout 10 giây độc lập, toàn bộ luồng có thể kéo dài lâu hơn kỳ vọng của caller.

Deadline tuyệt đối cần lưu ý clock skew giữa máy. Nhiều RPC framework truyền deadline bằng thời gian còn lại hoặc metadata có semantics riêng để giảm ảnh hưởng lệch đồng hồ. Dùng cơ chế chuẩn của framework thay vì tự tạo header không có contract.

## 15. Queue visibility timeout và worker lease

Với queue có visibility timeout hoặc lease, broker tạm ẩn message sau khi giao cho worker. Nếu worker không ACK hoặc không gia hạn lease đúng hạn, message có thể được giao lại.

Điều này không tự động dừng worker cũ.

Tình huống có thể xảy ra:

1. Worker A nhận message.
2. Worker A xử lý lâu hơn visibility timeout.
3. Broker giao message lần nữa cho Worker B.
4. Worker A và B cùng xử lý một operation.
5. Cả hai tạo side effect nếu không có deduplication hoặc lock.

Cần chọn visibility timeout phù hợp, gia hạn lease cho công việc dài và dùng idempotency/claim mechanism để ngăn hai worker cùng commit. Khi worker bị mất lease, nó cần dừng hoặc chuyển sang trạng thái không còn quyền commit.

## 16. Retry sau timeout có thể tạo hai công việc cùng chạy

Đây là rủi ro quan trọng nhất khi timeout bị hiểu là cancellation.

Ví dụ:

1. Client gửi POST tạo report.
2. Server tạo job A và enqueue message.
3. Client timeout sau 5 giây.
4. Client retry POST mà không dùng idempotency key.
5. Server tạo job B.
6. Job A và job B cùng chạy, có thể tạo hai report hoặc ghi đè lẫn nhau.

Ngay cả khi client dùng idempotency key, server cần lưu key và operation ID bền vững, đồng thời xử lý race khi hai request cùng key đến đồng thời.

Nếu retry là yêu cầu nghiệp vụ, xác định retry có nghĩa:

- Tiếp tục cùng operation.
- Tạo attempt mới trong cùng operation.
- Tạo operation mới sau khi operation cũ đã terminal.
- Chỉ retry một step thất bại.
- Replay message đã vào DLQ.

Không để client tự đoán semantics.

## 17. Idempotency và deduplication khi kết quả lần đầu chưa rõ

Khi caller timeout, trạng thái operation có thể là UNKNOWN từ góc nhìn caller. Idempotency giúp request retry không tạo side effect trùng.

Một record idempotency có thể gồm:

~~~sql
CREATE TABLE idempotency_records (
    scope_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope_id, idempotency_key)
);
~~~

Quy tắc thường dùng:

- Cùng scope, cùng key và cùng request hash: trả operation đã tạo.
- Cùng scope, cùng key nhưng payload khác: từ chối theo contract.
- Key hết retention: hành vi phải được định nghĩa rõ.
- Request đầu đang xử lý: trả cùng operation ID hoặc trạng thái đang chạy.
- Request đầu terminal: trả kết quả đã lưu hoặc cho phép retry theo policy.

Idempotency key không tự hủy job cũ. Nó ngăn request lặp tạo operation mới; cancellation vẫn là một quy trình riêng.

## 18. Race giữa timeout, cancellation và completion

Các sự kiện có thể xảy ra gần như đồng thời:

- Deadline hết hạn.
- Caller gửi cancel.
- Worker commit kết quả.
- Dependency trả response.
- Queue giao message lần nữa.

Cần xác định điểm quyết định trạng thái cuối. Một cách phổ biến là cập nhật operation state bằng compare-and-set hoặc transaction có điều kiện:

~~~sql
UPDATE operations
SET status = 'CANCEL_REQUESTED',
    updated_at = now()
WHERE operation_id = :operation_id
  AND status IN ('ACCEPTED', 'QUEUED', 'RUNNING');
~~~

Worker trước khi commit có thể kiểm tra trạng thái và quyền sở hữu lease. Tuy nhiên, kiểm tra rồi commit vẫn có thể có race nếu không nằm trong transaction/locking protocol phù hợp.

Nên xác định một linearization point hoặc quy tắc state transition nguyên tử để completion và cancellation không cùng tuyên bố thắng. Nếu side effect đã xảy ra trước khi cancellation được ghi nhận, kết quả có thể là SUCCEEDED hoặc PARTIAL, không phải CANCELLED.

## 19. Hard timeout và giới hạn cưỡng bức

Một số hệ thống cần giới hạn cứng để ngăn job chiếm tài nguyên vô hạn. Có thể dùng:

- Process/container deadline.
- Worker lease expiration.
- Request context cancellation.
- Query timeout.
- Resource quota.
- Orchestrator termination.

Hard stop có thể kết thúc process nhưng không bảo đảm side effect đã được rollback. Database transaction có thể được rollback khi connection/process mất, nhưng message đã publish hoặc HTTP request đã được provider xử lý có thể vẫn tồn tại.

Sau hard stop, operation có thể ở trạng thái UNKNOWN. Reconciliation cần kiểm tra database, provider hoặc resource state trước khi quyết định retry hoặc đánh dấu failed.

Không dùng process kill như cơ chế cancellation thông thường nếu ứng dụng không có checkpoint, cleanup và recovery.

## 20. Thiết kế API cancel rõ ràng

Một API hỗ trợ hủy nên trả lời được:

- Operation nào đang được yêu cầu hủy?
- Trạng thái hiện tại có cho phép hủy không?
- Yêu cầu hủy đã được ghi nhận chưa?
- Worker đã nhận tín hiệu chưa?
- Side effect nào đã hoàn tất?
- Hủy có cần compensation không?
- Kết quả cuối được xác nhận ở đâu?

Ví dụ:

~~~http
POST /operations/op-123/cancel
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-123",
  "status": "CANCEL_REQUESTED",
  "statusUrl": "/operations/op-123"
}
~~~

Client tiếp tục truy vấn status đến khi nhận CANCELLED, SUCCEEDED, FAILED hoặc trạng thái cuối khác. Không hiển thị “Đã hủy” ngay khi nhận 202 nếu contract chỉ xác nhận yêu cầu hủy đã được tiếp nhận.

Nếu job đã terminal, API có thể trả 409 Conflict hoặc trả operation hiện tại theo contract. Cần nhất quán giữa các endpoint.

## 21. Kiểm thử timeout nhưng công việc vẫn hoàn tất

Đây là test quan trọng để xác nhận hệ thống không hiểu nhầm caller timeout thành job cancellation.

Kịch bản:

1. Khởi tạo job có thời gian xử lý dài hơn client timeout.
2. Client timeout và ngừng chờ.
3. Xác minh operation vẫn tồn tại.
4. Worker tiếp tục xử lý theo policy.
5. Truy vấn operation bằng ID đã lưu.
6. Xác minh job cuối cùng SUCCEEDED hoặc đạt trạng thái mong đợi.
7. Xác minh không có operation trùng sau khi client retry với cùng idempotency key.

Test phải kiểm tra cả trạng thái job và business result. Không chỉ assert client nhận timeout exception.

## 22. Kiểm thử cancellation thành công và cancellation đến muộn

Các kịch bản nên bao gồm:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Cancel khi job còn QUEUED | Worker không bắt đầu hoặc bỏ qua message theo state |
| Cancel khi job RUNNING ở checkpoint | Worker dừng an toàn, state CANCELLED |
| Cancel khi step không thể interrupt | Hủy được ghi nhận và áp dụng tại điểm an toàn tiếp theo |
| Cancel sau khi commit | Không báo CANCELLED nếu side effect đã hoàn tất |
| Cancel khi worker mất kết nối | State chờ reconciliation, không xác nhận hủy sớm |
| Cancel đồng thời completion | Chỉ một terminal transition thắng theo contract |
| Cancel job đã FAILED | Trả trạng thái hiện tại hoặc conflict rõ ràng |
| Cancel message giao lặp | Cancellation handling idempotent |
| Cancel một phần workflow | Ghi PARTIAL và compensation nếu có |

Cần kiểm tra thời điểm worker thực sự nhận cancellation, không chỉ thời điểm API nhận yêu cầu.

## 23. Kiểm thử retry khi attempt đầu vẫn chạy

Tạo một dependency test có thể giữ request đầu lâu hơn timeout. Sau đó kích hoạt retry và xác minh:

- Cùng idempotency key có trả cùng operation không.
- Worker cũ có còn chạy không.
- Có hai worker cùng claim một job không.
- Có duplicate business resource không.
- Attempt history được ghi đúng.
- Nếu lần đầu hoàn tất muộn, kết quả có được reconciliation không.
- Retry có vượt deadline tổng không.

Với queue, mô phỏng worker mất lease hoặc crash trước/sau commit. Với HTTP, mô phỏng response bị mất sau khi server commit. Với database, mô phỏng timeout ở client trong khi commit đã hoàn tất. Đây là các tình huống giúp phát hiện lỗi “không biết lần đầu đã thành công hay chưa”.

## 24. Kiểm thử timeout của từng lớp độc lập

Không chỉ có một test “request timeout”. Nên kiểm tra riêng:

- Browser/client timeout.
- Gateway upstream timeout.
- Server deadline.
- Database statement/lock timeout.
- Downstream HTTP timeout.
- Worker execution deadline.
- Queue visibility/lease expiration.
- Overall workflow deadline.

Mỗi test cần xác định thành phần nào phát timeout, thành phần nào nhận tín hiệu và trạng thái nào được ghi. Kiểm tra response/error code, job state, resource state, attempt count và side effect.

Dùng fake clock hoặc controllable dependency khi phù hợp để không phải chờ thời gian thật quá lâu. Với network/queue timeout, cần integration test cho behavior của broker hoặc client library thực tế.

## 25. Bằng chứng và observability cho timeout/cancellation

Để xác định công việc có thực sự dừng, cần liên kết:

- Request ID.
- Operation ID/Job ID.
- Cancellation request ID.
- Message ID và delivery attempt.
- Worker ID và lease/claim version.
- Trace ID/correlation ID.
- Deadline và timeout source.
- Thời điểm timeout được phát hiện.
- Thời điểm cancellation được gửi, nhận và xác nhận.
- Step cuối cùng đã hoàn thành.
- Business resource ID và trạng thái commit.
- Attempt history và retry reason.

Log nên phân biệt các event:

~~~text
REQUEST_ACCEPTED
CLIENT_WAIT_TIMEOUT
CANCEL_REQUESTED
CANCEL_SIGNAL_RECEIVED
WORKER_STOPPED_AT_CHECKPOINT
BUSINESS_COMMIT_COMPLETED
JOB_TERMINAL_STATE
~~~

Đây là tên event minh họa. Không ghi token, credential hoặc payload nhạy cảm. Nếu chỉ có log REQUEST_TIMED_OUT, chưa đủ bằng chứng để kết luận worker đã dừng.

## 26. Phân loại kết quả khi timeout

Báo cáo cần phân biệt góc nhìn caller và trạng thái thực tế:

| Caller observation | Job state | Kết luận |
|---|---|---|
| Timeout | RUNNING | Caller hết thời gian chờ; job vẫn chạy |
| Timeout | SUCCEEDED | Caller không nhận được kết quả kịp thời; job đã hoàn tất |
| Timeout | CANCEL_REQUESTED | Đã yêu cầu hủy, chưa xác nhận dừng |
| Timeout | CANCELLED | Job đã dừng theo policy |
| Timeout | FAILED | Job thất bại; cần lấy error/attempt evidence |
| Timeout | UNKNOWN | Chưa đủ bằng chứng để xác định |
| Cancel API trả 202 | CANCELLING | Yêu cầu hủy được nhận, đang xử lý |
| Cancel API trả 202 | SUCCEEDED | Completion đã thắng race hoặc hủy đến muộn |

Không dùng một trường timedOut=true để đại diện cho mọi trạng thái. Nên lưu timeout source, caller outcome và operation outcome riêng.

## 27. Ví dụ báo cáo timeout và cancellation

~~~yaml
test_execution:
  run_id: RUN-2026-042
  test_case_id: TIMEOUT-003
  request_id: req-81a2
  operation_id: op-123
  cancellation_request_id: cancel-55

  caller:
    wait_timeout_ms: 5000
    result: TIMEOUT

  cancellation:
    requested: false
    acknowledged: false

  job:
    state_after_client_timeout: RUNNING
    final_state: SUCCEEDED
    attempts: 1

  business_result:
    resource_id: report-902
    state: AVAILABLE

  evidence:
    - client-timeout-log
    - operation-history
    - worker-trace
    - resource-reference
~~~

Ví dụ này cho thấy caller timeout nhưng không gửi cancel; worker tiếp tục và hoàn tất. Report thực tế cần lưu thời điểm và liên kết evidence đã masking. Nếu có yêu cầu hủy, bổ sung thời điểm request, acknowledgement và trạng thái cuối.

## 28. Checklist trước khi đóng test run

~~~markdown
# Timeout and cancellation verification checklist

## Contract and timeout scope
- [ ] Xác định timeout thuộc client, gateway, server, worker hay dependency
- [ ] Phân biệt timeout với deadline và cancellation
- [ ] API nói rõ response timeout có ảnh hưởng operation hay không
- [ ] Có operation ID/status endpoint cho job bất đồng bộ
- [ ] Cancel API mô tả trạng thái accepted và terminal

## Cancellation propagation
- [ ] Tín hiệu hủy đến được worker/dependency cần thiết
- [ ] Worker kiểm tra cancellation ở safe checkpoint
- [ ] Thread interrupt/cancellation token được xử lý đúng
- [ ] Queue lease/visibility timeout không tạo hai worker cùng commit
- [ ] Cancellation không được xác nhận trước khi có bằng chứng dừng

## Side effects and retry
- [ ] Biết side effect nào đã commit trước khi timeout
- [ ] Rollback và compensation được phân biệt
- [ ] Retry không tạo operation hoặc business effect trùng
- [ ] Idempotency key và deduplication được kiểm tra
- [ ] Late completion và unknown outcome có reconciliation

## Verification and evidence
- [ ] Có test caller timeout nhưng job vẫn chạy
- [ ] Có test cancel thành công và cancel đến muộn
- [ ] Có test retry khi attempt đầu vẫn chạy
- [ ] Có test timeout ở từng lớp quan trọng
- [ ] Request, operation, cancellation và worker ID được liên kết
- [ ] Attempt history và final business state được lưu
~~~

Checklist cần điều chỉnh theo framework, broker, database và loại side effect của hệ thống.

## 29. Duy trì timeout và retry trong CI/CD

Pipeline nên có các test riêng cho từng ranh giới:

- Unit test kiểm tra deadline calculation, state transition và cancellation token.
- Component test kiểm tra HTTP client abort và timeout mapping.
- Integration test kiểm tra server nhận disconnect, worker cancellation, database timeout và queue redelivery.
- Contract test kiểm tra operation status và cancel endpoint.
- End-to-end test kiểm tra caller timeout trong khi job vẫn tiếp tục hoặc được hủy theo yêu cầu.
- Failure injection kiểm tra worker crash, lease expiry, late response và commit acknowledgement bị mất.
- Reconciliation test kiểm tra trạng thái UNKNOWN hoặc PARTIAL.

Mỗi test cần deadline đủ rộng cho môi trường CI nhưng vẫn có giới hạn tổng. Dùng fake clock và controllable dependency để kiểm tra logic thời gian; dùng broker/database thực tế cho behavior phụ thuộc engine. Lưu seed, environment, request ID, operation ID và attempt history.

Theo dõi các chỉ số:

- Tỷ lệ client timeout nhưng job hoàn tất sau đó.
- Tỷ lệ cancellation được xác nhận.
- Thời gian từ cancel request đến worker stop.
- Số job quá deadline nhưng vẫn RUNNING.
- Số message redelivery do lease expiry.
- Số operation có kết quả UNKNOWN.
- Tỷ lệ retry tạo duplicate hoặc bị deduplicate.
- Số side effect PARTIAL cần compensation.
- Thời gian reconciliation.

Không tự động đánh dấu test PASS chỉ vì retry thành công. Lần timeout đầu tiên vẫn cần được báo cáo và điều tra theo acceptance criteria.

## 30. Nguyên tắc kết luận

Timeout không đồng nghĩa với cancellation. Timeout ở client thường chỉ dừng việc chờ response; gateway timeout có thể chỉ dừng chờ upstream; database timeout có thể hủy statement nhưng không nhất thiết ảnh hưởng công việc ở service khác; queue lease hết hạn có thể khiến message được giao lại trong khi worker cũ vẫn chạy.

Muốn hủy công việc nền, cần có cancellation protocol: ghi nhận yêu cầu, truyền tín hiệu, worker kiểm tra tại điểm an toàn, xử lý side effect và xác nhận trạng thái cuối. Cancellation không tự rollback các side effect đã commit. Nếu không thể xác định kết quả sau timeout hoặc mất kết nối, dùng trạng thái UNKNOWN và reconciliation thay vì đoán.

Retry chỉ an toàn khi hệ thống biết lần thực thi trước đã làm gì hoặc có idempotency/deduplication bảo vệ. Đặc biệt, retry sau client timeout không nên tạo operation mới một cách vô điều kiện vì job ban đầu có thể vẫn đang chạy hoặc đã hoàn tất.

Chuỗi truy vết cần duy trì từ **timeout source → caller outcome → operation ID → cancellation request/signal → worker acknowledgement → side effect/commit → final job state → retry/reconciliation evidence**. Khi các mốc này được tách biệt, nhóm có thể trả lời chính xác timeout chỉ dừng chờ hay công việc nền đã thực sự dừng.

