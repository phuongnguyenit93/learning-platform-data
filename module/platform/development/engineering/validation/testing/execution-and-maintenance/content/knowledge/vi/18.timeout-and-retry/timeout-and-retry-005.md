# Phân loại lỗi có thể chạy lại và lỗi phải điều tra ngay

Retry là một phần của vận hành kiểm thử và xử lý lỗi trong CI/CD, nhưng chạy lại không phải cách sửa mọi failure. Một request có thể thất bại vì mạng tạm thời gián đoạn, database đang bầu leader mới hoặc service quá tải; những trường hợp đó có thể hồi phục nếu thử lại sau một khoảng chờ. Ngược lại, request sai dữ liệu, thiếu quyền, schema không tương thích hoặc assertion sai sẽ tiếp tục thất bại nếu giữ nguyên điều kiện. Chạy lại các lỗi này chỉ làm tăng thời gian và che khuất nguyên nhân.

Quyết định retry cần dựa trên ba câu hỏi: **lỗi có khả năng tự hết mà không thay đổi input không, thao tác có an toàn khi thực hiện lại không, và còn đủ ngân sách thời gian/tài nguyên để thử lại không?** Nếu chưa xác định được kết quả của lần thực hiện trước, cần đối soát trạng thái hoặc dùng idempotency trước khi gửi lại lệnh ghi.

Bài viết trình bày cách phân loại transient, permanent và ambiguous failure; xây dựng retry policy có giới hạn; xử lý timeout, backoff và idempotency; phân biệt retry của ứng dụng với retry của test runner; và thu thập bằng chứng để quyết định điều tra hay chạy lại.

## 1. Retry là quyết định có điều kiện

Retry nghĩa là thực hiện lại một thao tác sau khi lần trước gặp lỗi. Nó hữu ích khi lỗi có tính tạm thời và thao tác có thể được lặp lại an toàn.

Một policy retry cần xác định tối thiểu:

- Loại lỗi nào được phép retry.
- Thao tác hoặc transaction nào sẽ được chạy lại.
- Số lần thử tối đa.
- Deadline tổng và timeout cho mỗi attempt.
- Khoảng chờ giữa các attempt.
- Cách xử lý kết quả không rõ của lần trước.
- Điều kiện dừng và bằng chứng cần ghi.
- Hành vi khi task bị hủy hoặc thread bị interrupt.

Không có policy chung phù hợp cho mọi dependency. Retry một truy vấn đọc, retry transaction ghi, retry message consumer và retry toàn bộ test suite có rủi ro khác nhau.

### 1.1. Ba điều kiện trước khi retry

1. **Có cơ sở cho rằng lỗi tạm thời:** ví dụ connection reset trong lúc dependency đang restart hoặc server trả tín hiệu throttling có thời hạn.
2. **Replay an toàn:** thao tác không tạo side effect trùng, hoặc đã có idempotency/deduplication bảo vệ.
3. **Còn ngân sách:** attempt tiếp theo có thể hoàn tất trước deadline mà không làm cạn tài nguyên của hệ thống.

Nếu một trong ba điều kiện không đạt, dừng retry và chuyển sang điều tra, đối soát hoặc trả lỗi cho caller.

### 1.2. Retry không thay thế sửa lỗi

Retry có thể giúp hệ thống vượt qua một lần gián đoạn ngắn. Nó không sửa được:

- Cấu hình endpoint sai.
- Credential hết hạn.
- Migration chưa chạy.
- Bug tái hiện ở mọi attempt.
- Deadlock do các transaction lấy lock theo thứ tự không nhất quán.
- Consumer không thể xử lý một message độc hại.
- Test assertion đang kỳ vọng sai behavior.

Nếu lỗi lặp lại với cùng nguyên nhân, cần chuyển từ phục hồi tạm thời sang chẩn đoán và sửa chữa.

## 2. Phân loại failure trước khi quyết định

Có thể chia failure thành ba nhóm chính:

| Nhóm | Đặc điểm | Hành động |
|---|---|---|
| Transient | Điều kiện bên ngoài có thể tự hồi phục trong thời gian ngắn. | Retry có giới hạn nếu thao tác an toàn. |
| Permanent | Input, quyền, cấu hình hoặc contract sai; giữ nguyên điều kiện thì retry không giúp ích. | Dừng và điều tra/sửa nguyên nhân. |
| Ambiguous outcome | Không biết thao tác trước đã được thực hiện hay chưa. | Đối soát trạng thái hoặc retry bằng idempotency key. |

Ngoài ra có thể có nhóm **unknown** khi bằng chứng chưa đủ để kết luận. Không nên mặc định unknown là transient. Hãy dừng hoặc áp dụng một chính sách bảo thủ, ghi evidence và phân tích thêm.

### 2.1. Phân biệt lỗi kỹ thuật và lỗi nghiệp vụ

Một HTTP 500 có thể xuất phát từ dependency tạm thời hoặc bug trong ứng dụng. Một HTTP 409 có thể là xung đột nghiệp vụ hoặc optimistic lock conflict được phép retry sau khi đọc lại version. Mã lỗi đơn lẻ không đủ để xác định policy.

Cần kết hợp:

- Error code và response body theo contract.
- Giai đoạn xảy ra lỗi.
- Loại operation: read, write, publish, commit, acknowledge.
- Dependency và trạng thái của nó.
- Transaction/operation ID.
- Idempotency support.
- Lịch sử retry và kết quả trước đó.

### 2.2. Phân loại theo giai đoạn của operation

Một request thường đi qua nhiều giai đoạn:

1. Resolve endpoint và mở connection.
2. Gửi request hoặc câu lệnh.
3. Server nhận và xử lý.
4. Commit side effect.
5. Gửi response/acknowledgement.
6. Client nhận và xác minh kết quả.

Lỗi ở bước kết nối trước khi gửi request thường khác lỗi sau khi server đã commit nhưng response bị mất. Cùng một SocketTimeoutException có thể mang ý nghĩa khác tùy thời điểm phát sinh.

## 3. Transient failure: lỗi có thể hồi phục

Transient failure là lỗi mà điều kiện gây lỗi có khả năng biến mất mà không cần thay đổi input hoặc code. Retry có thể phù hợp nếu được giới hạn và có bằng chứng.

### 3.1. Network và connection

Ví dụ có thể retry theo policy:

- Connection reset trong lúc service restart.
- Connection refused trong một khoảng deploy ngắn, nếu endpoint đã được xác nhận đúng.
- Temporary DNS resolution failure.
- Network timeout do packet loss hoặc một lần gián đoạn.
- Connection pool cấp ra connection đã bị server đóng, sau khi pool loại bỏ connection lỗi.

Cần phân biệt temporary network fault với DNS name sai, firewall rule thiếu hoặc certificate validation failure. Các lỗi cấu hình thường không tự hết.

### 3.2. Service quá tải và throttling

Các tín hiệu như HTTP 429 hoặc một số response 503 có thể cho biết service đang throttling hoặc quá tải. Nếu response có Retry-After, client cần tôn trọng giá trị đó trong giới hạn deadline và policy.

Không retry liên tục khi service đang quá tải. Backoff, jitter, concurrency limit và retry budget giúp giảm áp lực lên dependency.

### 3.3. Database concurrency

Một số lỗi database có thể retry toàn bộ transaction:

- Deadlock victim được database chọn rollback.
- Serialization failure do concurrent transaction.
- Một số lock timeout nếu contract cho phép chờ và thử lại.

Khi transaction bị rollback hoàn toàn và operation có thể replay, retry transaction từ đầu có thể hợp lý. Không chỉ chạy lại câu SQL cuối nếu các bước trước đã đọc state cũ hoặc tạo side effect ngoài transaction.

### 3.4. Broker và distributed coordination

Một số lỗi có thể hồi phục:

- Consumer tạm thời mất kết nối broker.
- Partition rebalance hoặc leader election.
- Broker tạm thời từ chối publish.
- Dependency restart trong lúc consumer đang chạy.

Cần xác minh offset/acknowledgement và delivery semantics. Message có thể được giao lại; consumer phải có idempotency hoặc deduplication.

### 3.5. Transient vẫn có thể báo hiệu sự cố

Nếu retry thành công sau nhiều lần, operation có thể hoàn tất nhưng hệ thống vẫn có vấn đề về capacity, availability hoặc connection pool. Theo dõi retry rate và first-attempt failure thay vì chỉ nhìn trạng thái cuối.

## 4. Permanent failure: dừng retry và điều tra

Permanent failure thường tiếp tục xảy ra nếu giữ nguyên input, quyền và cấu hình.

### 4.1. Input và validation

Ví dụ:

- Request thiếu field bắt buộc.
- Giá trị sai định dạng hoặc ngoài range.
- File không đúng format được hỗ trợ.
- SQL query sai cú pháp.
- JSON/schema không hợp lệ.
- Business rule từ chối thao tác.

Retry cùng payload không thay đổi kết quả. Cần sửa dữ liệu hoặc contract.

### 4.2. Authentication và authorization

Các lỗi 401/403, credential sai, token hết hạn hoặc role thiếu quyền thường cần refresh credential hoặc sửa permission. Không retry vô hạn cùng credential.

Một token có thể hết hạn tạm thời trong luồng refresh, nhưng chỉ retry sau khi xác minh cơ chế refresh được hỗ trợ và giới hạn số lần. Không log token hoặc secret để chẩn đoán.

### 4.3. Cấu hình và compatibility

Ví dụ:

- Hostname hoặc port sai.
- TLS certificate không hợp lệ.
- Database engine/version không được hỗ trợ.
- Migration chưa áp dụng.
- Extension thiếu.
- Queue/topic không tồn tại do cấu hình.
- Feature flag hoặc environment variable sai.

Những lỗi này cần sửa cấu hình hoặc môi trường. Retry chỉ làm chậm việc phát hiện.

### 4.4. Assertion và contract violation

Trong test, assertion failure thường là tín hiệu cần điều tra:

- Giá trị thực tế không khớp expected.
- Resource không được tạo theo contract.
- Side effect bị lặp.
- Schema response thay đổi.
- UI hiển thị sai trạng thái.
- Test đọc nhầm resource hoặc dùng fixture sai.

Không tự động retry assertion failure như thể đó là lỗi mạng. Nếu nghi ngờ timing hoặc eventual consistency, test phải chờ observable condition theo contract và deadline; assertion sau deadline vẫn là failure cần phân tích.

### 4.5. Poison message và dữ liệu không thể xử lý

Một message có payload lỗi, schema không hỗ trợ hoặc vi phạm invariant có thể thất bại ở mọi lần delivery. Retry không giới hạn sẽ giữ partition/queue và làm tăng backlog.

Sau số lần thử có giới hạn, áp dụng dead-letter hoặc quarantine theo policy, giữ message ID và failure reason, rồi điều tra. Không bỏ message âm thầm.

## 5. Ambiguous outcome: không biết lần trước đã thành công chưa

Đây là nhóm nguy hiểm nhất với operation có side effect. Client timeout không chứng minh server chưa thực hiện thao tác.

### 5.1. Timeout sau khi gửi request

Ví dụ client gửi lệnh tạo payment, server xử lý và commit, nhưng response bị mất trên mạng. Client thấy timeout. Nếu gửi lại như một payment mới, có thể tạo charge thứ hai.

Tương tự với:

- Tạo order.
- Gửi email hoặc notification.
- Tạo user.
- Chuyển tiền.
- Publish event.
- Ghi nhận job hoặc export request.

Trước khi retry, cần xác định operation đã được commit hay chưa.

### 5.2. Đối soát bằng operation ID

Nếu API trả operation ID hoặc resource ID, dùng ID đó để query trạng thái. Nếu client không nhận được response, có thể dùng idempotency key đã gửi để tìm kết quả theo contract.

Kết quả đối soát có thể là:

- Đã hoàn tất: trả lại kết quả cũ, không tạo thêm side effect.
- Đang xử lý: chờ operation hiện tại theo deadline.
- Chưa được nhận: gửi lại theo cùng idempotency key nếu API cho phép.
- Không xác định được: dừng và yêu cầu xử lý/đối soát theo quy trình.

### 5.3. Idempotency key

Một idempotency key nhận diện một ý định nghiệp vụ duy nhất. Khi client gửi lại cùng request với cùng key, server trả lại kết quả đã ghi nhận hoặc tiếp tục xử lý operation cũ theo contract.

Key cần:

- Duy nhất trong phạm vi operation/client đã định nghĩa.
- Được tái sử dụng cho retry của cùng ý định.
- Không dùng lại cho một operation mới.
- Có retention dài hơn cửa sổ retry/đối soát.
- Được liên kết với payload hoặc request fingerprint để phát hiện cùng key nhưng payload khác.

Không tạo key mới cho mỗi attempt của cùng operation; làm vậy sẽ vô hiệu hóa deduplication.

### 5.4. Exactly-once cần được hiểu thận trọng

Trong hệ thống phân tán, “exactly once” thường là bảo đảm trong một phạm vi cụ thể như transaction, broker processing hoặc idempotent effect. Nó không tự động bao phủ mọi side effect bên ngoài.

Thiết kế thường kết hợp at-least-once delivery với idempotent consumer, unique constraint, outbox/inbox hoặc deduplication record. Test phải xác minh invariant cuối cùng, ví dụ chỉ có một payment record hoặc một notification intent, kể cả khi message được giao lặp.

## 6. Quyết định retry theo loại operation

Cùng một lỗi transient nhưng hành động retry có thể khác nhau theo semantics của operation.

| Operation | Rủi ro khi retry | Điều kiện thường cần |
|---|---|---|
| GET/read-only query | Tải tăng hoặc đọc dữ liệu cũ | Retry lỗi tạm thời, deadline và rate limit rõ. |
| PUT thay thế resource | Có thể an toàn nếu semantics idempotent | Xác minh cùng resource/version và precondition. |
| DELETE | Có thể idempotent về trạng thái cuối nhưng response khác | Contract xử lý resource đã xóa rõ ràng. |
| POST tạo resource | Có thể tạo duplicate | Idempotency key hoặc đối soát operation ID. |
| Database transaction | Một phần side effect có thể đã commit | Biết transaction rollback/commit; retry toàn transaction. |
| Publish message | Có thể publish trùng | Message ID/deduplication/outbox và consumer idempotent. |
| Acknowledge message | Có thể mất hoặc redeliver message | Hiểu thứ tự side effect và ack/offset commit. |
| UI action | Click lặp có thể submit hai lần | Kiểm tra state hiện tại và idempotency phía server. |

HTTP method là gợi ý về semantics, không phải bằng chứng tuyệt đối. Một endpoint GET có thể có side effect do thiết kế sai; một POST có thể hỗ trợ idempotency rõ ràng. Hãy dựa trên contract thực tế.

## 7. Retry ở đúng ranh giới

Retry sai tầng có thể làm operation bị lặp nhiều lần hoặc khiến trạng thái khó đối soát.

### 7.1. Retry toàn transaction khi transaction thất bại

Nếu database rollback toàn bộ transaction do deadlock hoặc serialization failure, chạy lại transaction từ đầu với input và idempotency context phù hợp. Không chỉ chạy lại câu lệnh gây lỗi nếu kết quả đọc trước đó đã mất hiệu lực.

### 7.2. Retry từng bước chỉ khi bước đó độc lập

Một workflow có thể gồm tạo record, publish event và cập nhật projection. Nếu record đã commit, retry toàn workflow có thể tạo duplicate. Cần retry tại stage chưa hoàn thành hoặc dùng state machine/outbox để tiếp tục an toàn.

### 7.3. Tránh retry lồng nhau

Nếu HTTP client retry 3 lần, service retry dependency 3 lần và test runner retry scenario 2 lần, một thao tác có thể được thực hiện nhiều lần hơn dự kiến.

Chọn một lớp chịu trách nhiệm retry cho mỗi loại lỗi. Các lớp khác nên truyền lỗi và metadata lên, trừ khi retry ở tầng thấp là một phần contract được thiết kế rõ.

### 7.4. Không retry lỗi do test setup

Nếu database container chưa ready, test fixture chưa nạp hoặc credential sai, retry từng assertion không sửa được setup. Dùng preflight/readiness check và phân loại setup failure riêng để chặn các test phụ thuộc.

## 8. Số lần thử, retry budget và deadline tổng

Giới hạn attempt và thời gian là hai điều kiện riêng. Một policy có thể có ít attempt nhưng mỗi lần request bị treo quá lâu; hoặc có nhiều attempt rất nhanh nhưng tổng số request tạo áp lực lớn.

### 8.1. Giới hạn số attempt

Ghi rõ maxAttempts bao gồm lần gọi đầu tiên hay chỉ số lần retry. Ví dụ maxAttempts = 3 thường có nghĩa tối đa ba lần thực hiện: một lần đầu và hai lần retry.

Tránh đặt số lần retry quá cao chỉ để làm CI xanh. Mỗi attempt cần có lý do và có giới hạn.

### 8.2. Deadline tổng

Deadline giới hạn tổng thời gian operation được phép tiêu thụ. Nó bao gồm:

- Thời gian thực hiện mỗi attempt.
- Backoff giữa các attempt.
- Thời gian đối soát nếu có.
- Phần thời gian cần thiết để hủy và thu evidence.

Mỗi lần retry phải dùng phần thời gian còn lại. Không tạo timeout mới đầy đủ ở từng attempt nếu điều đó khiến tổng thời gian vượt SLA hoặc job deadline.

### 8.3. Retry budget

Retry budget giới hạn tổng lượng retry trong một service hoặc dependency trong một cửa sổ thời gian. Ví dụ có thể giới hạn tỷ lệ request được retry so với request đầu tiên.

Khi budget cạn, chuyển lỗi lên caller hoặc mở circuit breaker. Điều này ngăn một dependency lỗi kéo toàn hệ thống vào retry storm.

### 8.4. Per-attempt timeout

Timeout từng attempt cần đủ ngắn để còn thời gian cho retry và cleanup. Với một deadline tổng 20 giây, không nên cho một request đơn lẻ treo 20 giây rồi vẫn kỳ vọng có thể retry hữu ích.

Phân biệt connect timeout, response/read timeout và operation deadline. Mỗi loại đo một giai đoạn khác nhau.

### 8.5. Luồng quyết định cho một retry loop

Pseudocode dưới đây cho thấy classifier, replay safety và deadline cần được kiểm tra trước khi bắt đầu attempt tiếp theo:

~~~text
deadline = monotonicNow() + totalBudget

for attempt from 1 to maxAttempts:
    remaining = deadline - monotonicNow()
    if remaining <= 0:
        stop with DEADLINE_EXCEEDED

    try:
        return execute(operation,
                       timeout = min(perAttemptTimeout, remaining))
    catch error:
        decision = classify(error, operationPhase, operationSemantics)
        if decision is not RETRY_SAFE:
            stop and report error with its classification
        if attempt == maxAttempts:
            stop with RETRY_EXHAUSTED

        delay = retryAfter(error) or fullJitter(backoff(attempt))
        remaining = deadline - monotonicNow()
        if delay >= remaining:
            stop with DEADLINE_EXCEEDED
        sleep(delay)  // cancellation or interruption stops the loop
~~~

Đây là khung logic, không phải một classifier hoàn chỉnh. Mỗi dependency cần định nghĩa error code, phase và semantics riêng; operation có kết quả chưa rõ phải đối soát hoặc dùng idempotency trước khi được đánh dấu RETRY_SAFE.

## 9. Backoff, jitter và Retry-After

Nếu nhiều client retry cùng lúc, chúng có thể tạo một đợt tải mới đúng lúc service đang phục hồi.

### 9.1. Exponential backoff

Exponential backoff tăng khoảng chờ theo số attempt, thường theo dạng:

delay = min(cap, base × 2^(attempt - 1))

Ví dụ với base 200 ms và cap 3 giây, khoảng chờ tăng dần 200 ms, 400 ms, 800 ms, 1.6 giây rồi tối đa 3 giây.

Thông số cần được chọn theo latency, retry window và capacity của dependency.

### 9.2. Jitter để phân tán retry

Thêm jitter ngẫu nhiên giúp các client không retry đồng loạt. Một cách thường dùng là full jitter:

actualDelay = random(0, calculatedBackoff)

Ghi lại delay thực tế để điều tra và replay. Trong test policy, inject random source hoặc fixed seed để kiểm tra deterministic.

### 9.3. Tôn trọng Retry-After

HTTP response có thể gửi Retry-After dưới dạng số giây hoặc HTTP date. Client nên dùng giá trị này nếu endpoint contract hỗ trợ.

Nếu thời gian server yêu cầu lớn hơn phần deadline còn lại, dừng và trả lỗi thay vì bỏ qua Retry-After để retry sớm. Không để một giá trị Retry-After không hợp lệ làm client chờ vô hạn.

### 9.4. Không dùng backoff để che lỗi permanent

Backoff chỉ điều chỉnh thời điểm retry. Nó không làm request sai trở thành hợp lệ. Classifier cần chạy trước khi tính delay.

## 10. Timeout, cancellation và interrupt

Timeout cần mô tả điều gì đã hết thời gian và trạng thái operation lúc đó.

### 10.1. Các loại timeout

| Timeout | Phạm vi | Câu hỏi |
|---|---|---|
| Connect timeout | Thiết lập connection | Có mở được kết nối không? |
| Read/response timeout | Chờ dữ liệu phản hồi | Server có trả response đúng hạn không? |
| Attempt timeout | Một lần thực hiện | Một attempt được phép kéo dài bao lâu? |
| Operation deadline | Toàn bộ workflow | Operation phải kết thúc trước thời điểm nào? |
| Test timeout | Một test case hoặc suite | Test runner có chờ quá lâu không? |

Không dùng một con số timeout cho mọi lớp mà không hiểu chúng đo gì.

### 10.2. Dùng monotonic clock cho elapsed time

Trong process, dùng monotonic clock để tính deadline và duration. Wall clock có thể được đồng bộ hoặc điều chỉnh, khiến phép trừ timestamp không phù hợp cho timeout.

Khi deadline được truyền giữa service, biểu diễn nó theo contract có thể truyền qua network hoặc truyền remaining budget; bên nhận cần chuyển thành deadline monotonic cục bộ.

### 10.3. Cancellation phải dừng retry

Khi caller hủy operation, test bị timeout hoặc thread bị interrupt, retry loop cần dừng. Không tiếp tục gửi request nền sau khi test đã kết thúc.

Trong Java, khi bắt InterruptedException, thường cần khôi phục interrupt flag bằng Thread.currentThread().interrupt() rồi truyền lỗi hoặc kết thúc task theo contract. Không nuốt interrupt và tiếp tục retry.

### 10.4. Hủy client không đảm bảo server đã hủy

Client ngừng chờ không có nghĩa server dừng xử lý. Với operation có side effect, sau cancellation vẫn có thể cần đối soát trạng thái bằng operation ID hoặc idempotency key.

## 11. Phân loại theo protocol và dependency

Bảng sau là hướng dẫn ban đầu. Mã lỗi và semantics cụ thể cần lấy từ contract của từng hệ thống.

| Dependency/tín hiệu | Có thể retry khi | Cần dừng/điều tra khi |
|---|---|---|
| HTTP 429 | Có Retry-After hoặc throttling policy rõ. | Input vượt quota cố định hoặc caller tiếp tục gửi quá mức. |
| HTTP 502/503/504 | Gateway/service có dấu hiệu tạm thời và operation replay-safe. | Lỗi kéo dài, route sai hoặc dependency không tồn tại. |
| HTTP 400/422 | Chỉ sau khi sửa payload theo validation result. | Giữ nguyên request. |
| HTTP 401/403 | Sau khi refresh credential hoặc sửa quyền theo policy. | Cùng credential/quyền không thay đổi. |
| HTTP 404 | Contract xác định resource có thể xuất hiện trễ. | ID sai hoặc resource không được tạo. |
| HTTP 409 | Có conflict loại optimistic/concurrency và sẽ đọc lại state trước khi thử. | Conflict nghiệp vụ cần người dùng hoặc logic thay đổi. |
| DNS/network | Lỗi phân giải/kết nối tạm thời. | Host sai, NXDOMAIN cố định, firewall hoặc route sai. |
| TLS | Chỉ khi có cơ chế refresh/rotation hợp lệ. | Certificate không tin cậy, hostname mismatch hoặc cấu hình sai. |
| Database deadlock | Transaction rollback và có thể chạy lại toàn bộ. | Deadlock lặp do thiết kế hoặc transaction không an toàn. |
| Database constraint violation | Thường không retry với cùng input. | Unique/FK/check violation cần sửa dữ liệu hoặc logic. |
| Broker rebalance/disconnect | Consumer/publisher có thể reconnect theo protocol. | Poison message hoặc schema không hỗ trợ. |
| Filesystem | Temporary lock/IO interruption có thể hồi phục. | Path sai, permission denied hoặc disk đầy cho tới khi xử lý. |

Không phân loại chỉ theo số HTTP status. Ví dụ 500 có thể là lỗi tạm thời hoặc bug permanent; 404 có thể là eventual visibility hoặc ID sai. Dùng response code, error code nội bộ và operation state cùng nhau.

## 12. Circuit breaker, bulkhead và rate limit

Retry xử lý một số lỗi riêng lẻ. Khi dependency liên tục thất bại, cần cơ chế ngăn request tiếp tục dồn vào nó.

### 12.1. Circuit breaker

Circuit breaker thường có ba trạng thái:

- **Closed:** cho request đi qua và theo dõi failure.
- **Open:** chặn request trong một khoảng thời gian khi failure vượt ngưỡng.
- **Half-open:** cho một số probe request để kiểm tra dependency đã hồi phục chưa.

Circuit breaker giúp tránh gọi dependency đang lỗi liên tục. Nó không thay thế retry và không xác định thao tác có idempotent hay không.

### 12.2. Bulkhead

Bulkhead giới hạn số task hoặc connection có thể tiêu thụ tài nguyên cho một dependency. Nếu dependency chậm, nó không nên chiếm hết thread pool của toàn ứng dụng.

### 12.3. Rate limit và concurrency limit

Giới hạn tốc độ hoặc số request đồng thời giúp giữ tải trong capacity. Khi nhận 429, client cần giảm tốc và tôn trọng Retry-After thay vì tăng tốc retry.

### 12.4. Tránh retry storm

Dấu hiệu retry storm:

- Request rate tăng trong khi success rate giảm.
- Retry attempt chiếm phần lớn traffic.
- Queue backlog và latency tăng.
- Connection pool cạn.
- Nhiều service cùng retry một dependency.
- Recovery chậm dù dependency đã hoạt động lại.

Theo dõi retry budget và circuit breaker state. Nếu nhiều lớp retry cùng hoạt động, tính tổng số attempt tối đa của một business operation.

## 13. Test chính sách retry của ứng dụng

Retry logic cần được kiểm thử như một state machine có đầu vào, quyết định và giới hạn rõ ràng.

### 13.1. Các kịch bản cốt lõi

- Transient error một lần rồi success: operation thành công và số attempt đúng.
- Permanent error: dừng ngay, không chờ backoff.
- Transient error liên tục: dừng ở max attempts.
- Deadline hết trước attempt kế tiếp: không gửi thêm request.
- Retry-After lớn hơn remaining budget: dừng.
- Thread bị interrupt: dừng và giữ interrupt status.
- Caller cancellation: không có attempt mới sau cancellation.
- Ambiguous write: dùng cùng idempotency key hoặc đối soát trước retry.
- Duplicate response: kết quả cuối không tạo duplicate side effect.
- Retry classifier gặp exception không biết: hành vi fail-safe đã định nghĩa.

### 13.2. Dùng fake clock và fake sleeper

Không cần chờ thật hàng chục giây để kiểm tra backoff. Inject clock, sleeper và random source để test:

- Delay được tính đúng.
- Delay bị cap.
- Jitter nằm trong range.
- Deadline được kiểm tra trước sleep và trước attempt mới.
- Cancellation dừng vòng lặp.

Fake clock cần phối hợp với fake sleeper/scheduler. Chỉ thay clock mà vẫn gọi Thread.sleep thật sẽ khiến test vẫn chậm.

### 13.3. Kiểm tra số lần side effect

Đối với write operation, đếm số resource hoặc side effect thực tế. Một test có thể nhận success response cuối cùng nhưng vẫn tạo hai record do lần đầu commit rồi response bị mất.

Assert cả kết quả trả về, idempotency record và invariant dữ liệu cuối.

### 13.4. Test classifier theo error code

Dùng exception hoặc response giả lập cho từng nhóm. Đảm bảo classifier không retry các lỗi validation/auth/configuration và chỉ retry các transient error đã được cho phép.

Tránh kiểm tra bằng cách so sánh chuỗi message exception vì message có thể thay đổi theo runtime hoặc driver. Ưu tiên typed exception, protocol code hoặc structured error field.

## 14. Retry của test runner và flaky test

Retry ở tầng test runner khác retry operation trong ứng dụng. Test runner chạy lại cả test method hoặc scenario, có thể lặp mọi side effect của test.

### 14.1. Không coi retry của test runner là sửa lỗi

Nếu test fail lần đầu rồi Pass lần hai, đó là bằng chứng test có flakiness hoặc môi trường không ổn định. Cần ghi first-attempt failure, không chỉ báo kết quả cuối là Pass.

### 14.2. Chỉ retry test khi có mục đích rõ

Có thể dùng retry tạm thời để thu thập thêm bằng chứng hoặc giảm tác động của một lỗi hạ tầng đã xác định. Cần:

- Giữ nguyên failure đầu tiên.
- Ghi attempt number và lý do retry.
- Đảm bảo test có fixture riêng hoặc idempotency.
- Không retry assertion/business failure như policy mặc định.
- Đặt giới hạn và thời gian.
- Theo dõi test được retry thường xuyên để sửa nguyên nhân gốc.

### 14.3. Phân biệt test setup failure và product failure

Nếu database chưa ready, browser không khởi động hoặc fixture không được tạo, đánh dấu setup/infrastructure failure. Nếu dependency đã sẵn sàng nhưng API trả sai kết quả, đó là failure của behavior cần điều tra.

Preflight và readiness check giúp phân loại trước khi test assertion chạy.

### 14.4. Quarantine phải có owner và thời hạn

Nếu một test flaky phải tạm quarantine, ghi owner, issue, phạm vi ảnh hưởng, điều kiện bỏ quarantine và thời hạn xem xét. Không để quarantine trở thành trạng thái vĩnh viễn khiến regression không còn được phát hiện.

## 15. Bằng chứng và telemetry cho retry

Mỗi attempt cần có đủ metadata để trả lời: lỗi gì, ở đâu, vì sao retry, còn bao nhiêu thời gian và kết quả cuối ra sao.

### 15.1. Log theo operation và attempt

Ghi các field phù hợp:

- Run ID, test ID và operation ID.
- Dependency/service và operation type.
- Attempt number và max attempts.
- Error class, protocol status và structured error code.
- Phase: connect, send, server processing, commit, response hoặc ack.
- Elapsed time và remaining deadline.
- Backoff delay và nguồn Retry-After.
- Idempotency key ở dạng hash/định danh an toàn nếu cần.
- Circuit breaker/retry budget state.
- Kết quả đối soát và final outcome.

Không ghi credential, token, raw payment data hoặc payload nhạy cảm vào log.

### 15.2. Metrics nên theo dõi

- Request first-attempt success rate.
- Retry attempt rate.
- Success-after-retry rate.
- Retry exhaustion rate.
- Retry delay distribution.
- Timeout rate theo dependency và phase.
- Circuit breaker open duration.
- Queue backlog và dead-letter count.
- Duplicate/deduplication count.
- Test first-attempt failure rate và test retry rate.

Một success-after-retry cao có thể là dấu hiệu dependency chập chờn, không nhất thiết là policy đang hoạt động tốt.

### 15.3. Trace từng attempt

Mỗi attempt có thể là span riêng nhưng cần cùng operation/correlation ID. Điều này giúp nhìn ra một request đã thử bao nhiêu lần và lần nào commit/response bị mất.

Nếu retry tạo operation ID mới, cần giữ liên kết tới operation gốc để tránh điều tra nhầm thành nhiều yêu cầu nghiệp vụ khác nhau.

## 16. Decision matrix: retry hay điều tra?

| Câu hỏi | Nếu Có | Nếu Không |
|---|---|---|
| Có bằng chứng lỗi thuộc nhóm transient đã định nghĩa? | Sang bước tiếp. | Dừng và phân loại/điều tra. |
| Operation có replay-safe hoặc idempotency? | Sang bước tiếp. | Đối soát trước khi gửi lại. |
| Lần trước chắc chắn chưa commit hoặc đã rollback? | Có thể xét retry. | Kiểm tra operation ID/idempotency state. |
| Còn attempt và deadline? | Sang bước tiếp. | Dừng, ghi exhausted/deadline. |
| Retry không vượt budget hoặc gây tải nguy hiểm? | Retry theo backoff/jitter. | Dừng, trả lỗi hoặc mở circuit breaker. |
| Có kết quả bất thường lặp lại? | Ghi evidence và tạo investigation. | Theo dõi kết quả cuối. |

### 16.1. Ví dụ quyết định

**Ví dụ A: GET bị connection reset trước khi gửi request**

Endpoint đã được xác minh, request không có side effect, còn deadline và retry budget. Có thể retry với backoff.

**Ví dụ B: POST tạo order timeout sau khi server có thể đã commit**

Không gửi POST mới với key mới. Query operation theo idempotency key hoặc resource ID; nếu gửi lại thì dùng cùng key theo contract.

**Ví dụ C: HTTP 422 do field không hợp lệ**

Dừng retry. Giữ request ID và validation details, sửa payload hoặc test expectation.

**Ví dụ D: Database báo serialization failure**

Nếu transaction đã rollback, dữ liệu đầu vào hợp lệ và toàn transaction replay-safe, retry toàn transaction trong giới hạn.

**Ví dụ E: Assertion sai sau khi chờ đủ deadline**

Không retry assertion. Thu response cuối, trace, version, fixture và environment manifest rồi điều tra behavior.

## 17. Quy trình vận hành khi gặp failure

Một quy trình xử lý thống nhất giúp người vận hành không retry theo cảm tính.

1. **Giữ bằng chứng ban đầu:** exception, status, response body đã redaction, request/operation ID và timestamp.
2. **Xác định phase:** lỗi xảy ra trước khi gửi, trong xử lý, sau commit hay khi nhận response/ack.
3. **Phân loại:** transient, permanent, ambiguous hoặc unknown.
4. **Kiểm tra operation semantics:** read/write, transaction boundary, idempotency và side effect.
5. **Đối soát nếu cần:** query trạng thái theo operation ID, idempotency key hoặc event ID.
6. **Kiểm tra ngân sách:** attempts, deadline, retry budget, Retry-After và circuit breaker.
7. **Thực hiện hoặc dừng:** retry đúng ranh giới hoặc chuyển investigation.
8. **Ghi kết quả:** success, exhausted, permanent failure, ambiguous outcome hoặc cancelled.
9. **Tạo follow-up:** nếu first-attempt failure lặp lại, mở defect/incident hoặc sửa test.

### 17.1. Khi nào phải điều tra ngay?

Dừng retry tự động và điều tra khi:

- Có nguy cơ duplicate payment/order/notification.
- Kết quả commit không xác định và không có idempotency/lookup.
- Validation, authorization hoặc schema contract thất bại.
- Certificate, endpoint hoặc permission sai.
- Assertion thất bại sau khi đã đạt điều kiện chờ theo contract.
- Cùng một message liên tục lỗi và có nguy cơ poison.
- Retry rate tăng nhanh hoặc circuit breaker mở.
- Có dấu hiệu data corruption, duplicate side effect hoặc mất event.

### 17.2. Khi nào có thể tiếp tục retry có kiểm soát?

Có thể retry khi:

- Lỗi nằm trong danh sách transient được phê duyệt.
- Operation được chứng minh replay-safe hoặc có idempotency.
- Attempt và deadline còn đủ.
- Backoff/jitter và server Retry-After được tôn trọng.
- Retry budget còn.
- Evidence của từng attempt được giữ lại.

## 18. Checklist và ma trận kiểm thử vận hành

### Trước khi bật retry

- [ ] Có taxonomy transient/permanent/ambiguous/unknown.
- [ ] Classifier dựa trên structured error, phase và operation context.
- [ ] Read/write/transaction/message semantics được xác định.
- [ ] Write operation có idempotency hoặc quy trình đối soát.
- [ ] Max attempts, per-attempt timeout và total deadline được đặt.
- [ ] Backoff có cap và jitter.
- [ ] Retry-After được xử lý theo contract.
- [ ] Retry budget và circuit breaker được cấu hình khi cần.
- [ ] Không có nhiều lớp retry chồng lặp ngoài dự kiến.

### Trong khi retry

- [ ] Mỗi attempt có operation ID/correlation ID và attempt number.
- [ ] Cùng một ý định nghiệp vụ dùng cùng idempotency key.
- [ ] Không retry permanent failure.
- [ ] Không gửi attempt mới sau cancellation hoặc interrupt.
- [ ] Deadline còn lại được truyền và kiểm tra.
- [ ] Server throttling được tôn trọng.
- [ ] Side effect và duplicate được giám sát.

### Sau khi retry

- [ ] First-attempt failure được giữ lại.
- [ ] Final outcome được phân loại rõ.
- [ ] Retry exhaustion và timeout có evidence.
- [ ] Operation ambiguous đã được đối soát hoặc chuyển điều tra.
- [ ] Retry rate và success-after-retry được theo dõi.
- [ ] Test runner retry không che assertion failure.
- [ ] Flaky test có owner và kế hoạch xử lý.
- [ ] Incident/defect được tạo khi lỗi lặp hoặc có tác động dữ liệu.

## Kết luận

Phân loại lỗi trước khi retry giúp bảo vệ dữ liệu và giảm tải cho hệ thống. Transient failure có thể được thử lại nếu operation replay-safe và còn ngân sách; permanent failure cần sửa input, quyền, cấu hình hoặc code; ambiguous outcome cần đối soát bằng operation ID hoặc idempotency key trước khi gửi lại thao tác có side effect.

Một retry policy tốt có classifier rõ ràng, giới hạn attempt, deadline tổng, backoff có jitter, tôn trọng Retry-After và dừng khi cancellation. Trong test operations, retry của test runner chỉ nên hỗ trợ chẩn đoán flakiness, đồng thời giữ lại failure đầu tiên. Khi mỗi attempt có log, trace và outcome riêng, nhóm có thể phân biệt phục hồi tạm thời với lỗi cần điều tra ngay và duy trì CI/CD đáng tin cậy.
