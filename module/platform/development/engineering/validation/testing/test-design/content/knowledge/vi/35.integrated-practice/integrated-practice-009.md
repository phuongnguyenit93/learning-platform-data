# Thiết kế tình huống timeout, xử lý trùng và lỗi đồng thời

Một request không nhận được response đúng hạn chưa chắc đã thất bại. Server có thể chưa nhận request, đang xử lý, đã commit dữ liệu hoặc đã gọi dịch vụ ngoài thành công nhưng response bị mất trên đường về. Nếu client retry một cách mù quáng, một thao tác nghiệp vụ có thể được thực hiện nhiều lần. Ngược lại, nếu hệ thống từ chối mọi retry, người dùng có thể không hoàn tất được giao dịch dù lần xử lý đầu chưa tạo tác dụng phụ.

Lỗi đồng thời tạo thêm một nhóm rủi ro: hai request cùng đọc một trạng thái rồi cùng cập nhật, hai worker cùng xử lý một message, hoặc thao tác hủy và thanh toán chạy đua với nhau. Mỗi request có thể đúng khi chạy riêng nhưng kết quả tổng thể lại vi phạm invariant như trừ tiền hai lần, bán vượt tồn kho hoặc ghi nhận trạng thái không nhất quán.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này hướng dẫn thiết kế tình huống tích hợp để kiểm tra timeout, retry, request trùng và lỗi đồng thời. Trọng tâm là xác định thời điểm lỗi, trạng thái side effect, cách nhận diện một thao tác logic, điều kiện tranh chấp và bằng chứng cần thu thập. Ví dụ dùng luồng đặt hàng và thanh toán; các trạng thái, mã lỗi, thời hạn và chính sách retry phải được xác nhận theo contract của hệ thống thực tế.

## 1. Mục tiêu và phạm vi kiểm thử

Một bài test tổng hợp cho timeout, duplicate và concurrency cần chứng minh nhiều thuộc tính cùng lúc:
- Hệ thống không kết luận sai rằng thao tác chưa xảy ra chỉ vì response bị timeout.
- Retry không tạo thêm tác dụng phụ cho cùng một thao tác logic.
- Request trùng được nhận diện theo đúng phạm vi và thời hạn.
- Các thao tác đồng thời không phá vỡ invariant dữ liệu.
- Lỗi ở một dependency không để lại trạng thái nửa chừng ngoài contract.
- Hệ thống có thể tra cứu, tiếp tục hoặc đối soát kết quả chưa rõ.
- Test có thể tái lập bằng cách điều khiển thứ tự và điểm lỗi.

Không nên bắt đầu bằng một kịch bản dài duy nhất. Hãy phân rã theo điểm lỗi, trạng thái đã đạt được và loại cạnh tranh. Một timeout trước khi server nhận request khác hoàn toàn timeout sau khi payment provider đã capture tiền.

### 1.1. Phân biệt ba vấn đề

| Vấn đề | Câu hỏi chính | Ví dụ |
|---|---|---|
| Timeout | Kết quả có được trả về trong thời hạn không? | Client chờ quá deadline |
| Duplicate | Cùng một thao tác logic có bị thực hiện hơn một lần không? | Client gửi lại cùng lệnh |
| Concurrency | Nhiều thao tác cùng tác động lên trạng thái có tạo kết quả hợp lệ không? | Hai khách mua đơn vị tồn kho cuối |

Một tình huống có thể chứa cả ba. Ví dụ request thanh toán timeout, client retry trong khi request đầu vẫn đang xử lý, tạo ra hai request đồng thời với cùng operation identity.

### 1.2. Phân biệt lỗi kỹ thuật và kết quả nghiệp vụ

HTTP timeout, socket reset hoặc broker redelivery là tín hiệu ở tầng giao tiếp. Chúng không trực tiếp xác định trạng thái nghiệp vụ. Test phải kiểm tra kết quả quan sát được ở các hệ thống có liên quan: order, payment, inventory, ledger, event và trạng thái xử lý.

## 2. Mô hình hóa request và thao tác logic

Một request mạng là một lần gửi thông điệp. Một thao tác logic là ý định nghiệp vụ mà người dùng muốn thực hiện, chẳng hạn thanh toán một order. Nhiều request có thể cùng đại diện cho một thao tác logic khi client retry hoặc message được phát lại.

### 2.1. Các định danh cần phân biệt

| Định danh | Ý nghĩa | Vòng đời |
|---|---|---|
| Request ID | Một lần nhận request | Mỗi lần gửi có thể khác |
| Correlation ID | Liên kết các bước của một workflow | Có thể dùng xuyên nhiều service |
| Idempotency key | Nhận diện một thao tác logic có thể retry | Ổn định trong retry window |
| Business operation ID | ID của giao dịch nghiệp vụ | Gắn với kết quả được ghi nhận |
| Event ID | Nhận diện một event cụ thể | Giữ nguyên khi event được redeliver |
| Attempt number | Lần thử xử lý | Tăng theo retry policy |

Không dùng Request ID làm Idempotency key nếu mỗi lần retry tạo Request ID mới. Khi đó server không thể biết hai request thuộc cùng một ý định.

### 2.2. Phạm vi của idempotency key

Contract cần xác định key được scope theo:
- Principal hoặc customer.
- Endpoint hoặc operation type.
- Tenant.
- Resource.
- Khoảng thời gian lưu giữ.
- Phiên bản API nếu semantics thay đổi.

Một key không được vô tình dùng chung giữa hai khách hàng hoặc hai operation khác nhau. Ngược lại, nếu key bị giới hạn quá hẹp, retry qua route hoặc service khác có thể tạo thao tác mới ngoài ý muốn.

### 2.3. Cùng key nhưng payload khác

Nếu client gửi lại cùng key với amount, order hoặc currency khác, hệ thống cần có quy tắc rõ. Thông thường, server lưu fingerprint của request logic đầu tiên và từ chối key reuse với payload không tương thích. Không được âm thầm trả kết quả của payload cũ cho một ý định mới mà client không thể nhận biết.

## 3. Những điểm timeout trong vòng đời request

Timeout có thể xuất hiện ở nhiều ranh giới:
- Client không kết nối được tới gateway.
- Gateway không kết nối được tới service.
- Service chờ database hoặc lock quá lâu.
- Service chờ payment provider.
- Provider đã xử lý nhưng response bị mất.
- Service đã commit nhưng gateway đóng kết nối.
- Consumer xử lý message lâu hơn visibility timeout.
- Job chạy quá deadline của scheduler.

Mỗi điểm cần một expected result riêng. Test “API timeout” chung chung không đủ để chứng minh hệ thống xử lý đúng các trạng thái khác nhau.

### 3.1. Phân biệt timeout trước và sau khi nhận request

**Trước khi server nhận request:** có thể không có side effect nào. Client có thể retry theo contract.

**Sau khi server nhận nhưng trước khi xử lý:** request có thể đang nằm trong queue hoặc chờ lock. Kết quả chưa chắc đã biết.

**Trong khi xử lý trước commit:** transaction có thể rollback, nhưng cần xác minh.

**Sau commit nhưng trước response:** thao tác đã thành công dù client không nhận được kết quả.

**Sau khi provider ngoài đã commit:** hệ thống nội bộ có thể chưa biết kết quả, cần tra cứu hoặc reconciliation.

### 3.2. Sơ đồ luồng timeout sau commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    participant P as Payment Provider
    C->>A: POST payment + idempotency key
    A->>D: Tạo operation PROCESSING
    A->>P: Gửi yêu cầu capture
    P-->>A: Capture đã thành công
    A->>D: Ghi kết quả SUCCEEDED
    Note over A,C: Response bị mất hoặc hết deadline
    A--xC: Response timeout
    C->>A: Retry cùng idempotency key
    A->>D: Tra cứu operation
    D-->>A: Operation SUCCEEDED
    A-->>C: Trả lại kết quả đã ghi nhận
~~~

Test cần tạo đúng điểm mất response sau khi trạng thái thành công đã được commit. Nếu mock chỉ làm provider timeout trước khi xử lý, nó không kiểm tra được tình huống này.

## 4. Timeout là kết quả chưa rõ, không phải bằng chứng thất bại

Một trong những lỗi thiết kế nguy hiểm là ánh xạ mọi timeout thành FAILED. Khi server hoặc provider đã thực hiện side effect, trạng thái FAILED có thể khiến client gửi lại thao tác và tạo trùng.

Có thể cần phân biệt:
- REJECTED: request bị từ chối trước khi tạo operation.
- FAILED: đã xác định thao tác thất bại theo contract.
- PROCESSING: thao tác vẫn đang được xử lý.
- SUCCEEDED: kết quả thành công đã được xác nhận.
- UNKNOWN hoặc RECONCILIATION_REQUIRED: chưa đủ bằng chứng để kết luận.

Tên và tập trạng thái phải theo domain model. UNKNOWN không phải trạng thái bắt buộc cho mọi hệ thống, nhưng test phải có cách biểu diễn kết quả chưa rõ.

### 4.1. Expected result khi client timeout

Một test timeout cần ghi rõ:
- Client nhận timeout hay response lỗi nào.
- Operation đã được server nhận chưa.
- Side effect nào đã xảy ra.
- Trạng thái operation có thể tra cứu không.
- Retry có được phép không.
- Retry phải dùng key nào.
- Có cần chờ hoặc reconciliation không.

Không chỉ assert client nhận exception. Cần kiểm tra trạng thái phía server và dependency.

### 4.2. Deadline và timeout của từng lớp

Hệ thống có thể có:
- Connect timeout.
- Read timeout.
- Write timeout.
- Database query timeout.
- Lock acquisition timeout.
- Provider timeout.
- Request deadline.
- Job execution timeout.

Tổng thời gian các bước và retry phải nằm trong deadline tổng hoặc có quy tắc rõ khi vượt deadline. Test cần xác minh timeout ở từng ranh giới quan trọng và tránh một timeout ngoài cùng che giấu timeout thật bên trong.

## 5. Retry policy và cách kiểm tra

Retry là cơ chế gửi lại một thao tác sau lỗi được xem là có thể phục hồi. Retry cần dựa trên phân loại lỗi, deadline và tính idempotent của operation.

### 5.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hướng xử lý cần xác định |
|---|---|---|
| Transient | Kết nối tạm thời lỗi | Có thể retry có giới hạn |
| Rate limited | Provider trả giới hạn tần suất | Tuân theo Retry-After hoặc policy |
| Timeout với outcome chưa rõ | Response mất sau khi provider xử lý | Tra cứu hoặc retry idempotent |
| Validation | Amount sai | Không retry tự động |
| Authorization | Thiếu quyền | Không retry bằng cùng principal |
| Conflict | State đã thay đổi | Đọc lại state hoặc trả conflict |
| Permanent provider error | Tài khoản provider không hợp lệ | Dừng và báo lỗi |
| Internal invariant failure | Dữ liệu không thỏa invariant | Dừng, điều tra và không lặp mù |

Mã HTTP không phải lúc nào cũng đủ để quyết định retry. Cần dựa vào error code, operation state và contract của dependency.

### 5.2. Exponential backoff và jitter

Một retry policy có thể tăng khoảng chờ theo cấp số nhân và thêm jitter để nhiều client không retry cùng lúc.

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Công thức thực tế có thể dùng full jitter hoặc equal jitter; cần thống nhất thuật toán và giới hạn. Test nên dùng fake clock hoặc scheduler để xác minh số lần thử, khoảng chờ và deadline mà không phải sleep thật.

### 5.3. Giới hạn retry

Xác định:
- Maximum attempts.
- Maximum elapsed retry time.
- Retryable error classes.
- Per-operation deadline.
- Global retry budget.
- Hành vi khi budget cạn.
- Có retry ở client, gateway, service hay SDK.

Retry ở nhiều lớp có thể nhân số request. Ví dụ ba lớp, mỗi lớp thử ba lần có thể tạo số lần gọi provider lớn hơn dự kiến. Test nên quan sát số lần gọi ở ranh giới thực.

### 5.4. Không retry thao tác không an toàn một cách mù quáng

Một POST tạo giao dịch có side effect cần idempotency hoặc cơ chế tra cứu trạng thái trước khi retry. Một GET đọc dữ liệu thường dễ retry hơn, nhưng vẫn cần xem xét tải, rate limit và consistency.

## 6. Idempotency: cùng một ý định chỉ tạo một kết quả logic

Một operation được xem là idempotent khi thực hiện lặp lại cùng một ý định không làm thay đổi kết quả logic sau lần đầu. Điều này không nhất thiết có nghĩa mọi response byte giống nhau, nhưng business effect không được nhân lên.

Ví dụ thanh toán:
- Lần đầu với key K tạo payment P và capture một lần.
- Retry cùng key K và cùng payload trả về kết quả của P.
- Không tạo payment P2 hoặc capture lần thứ hai.
- Cùng key K nhưng amount khác bị xử lý theo conflict policy.

### 6.1. Các assertion cần có

- Chỉ có một business operation record.
- Chỉ có một debit/capture hoặc side effect tương ứng.
- Các request retry tham chiếu cùng operation ID.
- Response retry phù hợp với trạng thái đã biết.
- Không tạo event thành công trùng về mặt nghiệp vụ.
- Key được scope đúng principal/tenant/operation.
- Payload mismatch không bị coi là retry hợp lệ.

### 6.2. Lưu key và kết quả nguyên tử

Thiết kế cần tránh tình huống:
1. Provider đã capture.
2. Process chết trước khi lưu idempotency result.
3. Retry đến và không tìm thấy record.
4. Hệ thống capture lần nữa.

Có thể cần phối hợp operation record, unique constraint, outbox, provider idempotency và reconciliation. Không có một bảng key đơn giản nào tự giải quyết mọi crash window nếu side effect ở ngoài transaction.

### 6.3. Thời hạn lưu key

Key phải được giữ đủ lâu so với:
- Retry window của client.
- Queue redelivery window.
- Provider retry window.
- Thời gian xử lý bất đồng bộ.
- Thời gian đối soát hoặc tra cứu.

Nếu xóa key quá sớm, một request cũ được gửi lại có thể tạo operation mới. Test retention cần dùng clock kiểm soát và xác minh hành vi trước, trong và sau expiry.

## 7. Request trùng đồng thời

Duplicate không chỉ xảy ra khi request thứ hai đến sau khi request đầu hoàn tất. Hai request có thể đến gần như cùng lúc trước khi record idempotency được tạo.

### 7.1. Kịch bản race trên idempotency key

~~~mermaid
sequenceDiagram
    participant C1 as Client attempt 1
    participant C2 as Client attempt 2
    participant A as API
    participant D as Database
    C1->>A: Request key K
    C2->>A: Request key K
    A->>D: Insert operation K
    A->>D: Insert operation K
    Note over D: Unique constraint chọn một winner
    D-->>A: Một insert thành công
    D-->>A: Insert còn lại conflict
    A-->>C1: Xử lý operation
    A-->>C2: Trả PROCESSING hoặc kết quả cùng operation
~~~

Test phải làm hai request đi tới vùng cạnh tranh trước khi một request hoàn tất. Chạy hai request tuần tự không kiểm tra được race này.

### 7.2. Expected result

- Chỉ một operation được tạo.
- Chỉ một request được quyền thực hiện side effect.
- Request còn lại nhận PROCESSING, kết quả đã có hoặc response theo contract.
- Không có hai provider calls tạo giao dịch riêng.
- Không có hai event nghiệp vụ độc lập cho cùng operation.
- Không có lỗi unique constraint bị trả thành lỗi 500 không kiểm soát.

### 7.3. Kiểm tra cùng key khác payload

Cho hai request đồng thời dùng cùng key nhưng payload khác nhau. Kết quả phải nhất quán: một payload được chấp nhận làm operation gốc, request còn lại bị conflict; không được để cả hai side effect chạy.

Nếu thứ tự winner không được đảm bảo, test không nên hardcode request nào thắng. Nó cần xác minh chỉ một payload được commit và payload còn lại bị từ chối.

## 8. Xử lý duplicate message và event redelivery

Message broker thường có thể giao lại message khi consumer không xác nhận kịp hoặc kết nối bị gián đoạn. Consumer cần xử lý duplicate theo event identity và business semantics.

### 8.1. Event ID và inbox/deduplication

Một consumer có thể lưu event ID đã xử lý trong inbox hoặc bảng deduplication. Việc đánh dấu đã xử lý và cập nhật business state cần có ranh giới nguyên tử phù hợp.

Test:
- Gửi cùng event một lần: xử lý thành công.
- Gửi lại cùng event: không tạo side effect mới.
- Consumer chết sau commit nhưng trước ACK: redelivery không xử lý trùng.
- Hai consumer nhận cùng event do cấu hình hoặc lease: chỉ một kết quả nghiệp vụ được ghi nhận.
- Event ID giống nhau nhưng payload khác: phát hiện bất thường theo contract.

### 8.2. Transactional outbox

Nếu service cập nhật database và cần phát event, outbox giúp ghi business state và event record trong cùng transaction. Publisher có thể gửi event nhiều lần; consumer vẫn cần idempotency.

Test cần xác minh:
- Transaction rollback không để outbox event thành công.
- Commit tạo đúng một logical outbox record.
- Publisher retry không làm mất event.
- Event có thể được gửi lại nhưng consumer không tạo side effect trùng.
- Outbox record được đánh dấu/cleanup theo policy.

### 8.3. Thứ tự event

Event có thể đến sai thứ tự. Nếu nghiệp vụ yêu cầu ordering, test cần kiểm tra sequence/version và cách consumer từ chối hoặc trì hoãn event cũ. Không giả định broker luôn bảo đảm thứ tự toàn cục; xem contract partition/key và phạm vi ordering thực tế.

## 9. Lỗi đồng thời trên dữ liệu dùng chung

Concurrency xảy ra khi nhiều thao tác cùng đọc hoặc ghi trạng thái có liên quan trong một khoảng thời gian chồng lấn.

Các lỗi thường gặp:
- Lost update: một cập nhật ghi đè cập nhật khác.
- Double spend: hai giao dịch cùng dùng một số dư.
- Overselling: nhiều đơn giữ cùng một đơn vị tồn kho.
- Duplicate creation: hai request cùng tạo resource.
- Write skew: hai transaction cùng thỏa điều kiện riêng nhưng kết quả kết hợp vi phạm invariant.
- State race: hai command cùng chuyển một resource sang trạng thái không tương thích.

### 9.1. Ví dụ lost update

Hai request cùng đọc số dư 100:
- Request A trừ 80 và tính còn 20.
- Request B trừ 50 và tính còn 50.
- Nếu cả hai ghi đè không có kiểm soát, kết quả cuối có thể là 20 hoặc 50 thay vì từ chối một giao dịch.

Test cần điều khiển cả hai request đọc cùng snapshot trước khi cho ghi, rồi xác minh invariant cuối.

### 9.2. Ví dụ overselling

Tồn kho còn một sản phẩm. Hai khách hàng đồng thời đặt mua một sản phẩm:
- Cả hai đọc available = 1.
- Cả hai quyết định có thể giữ hàng.
- Nếu cập nhật không atomic, hệ thống tạo hai reservation.

Expected:
- Chỉ một reservation thành công.
- Available không âm.
- Không có hai order được xác nhận cho cùng một đơn vị.
- Request thua nhận conflict hoặc out-of-stock theo contract.

## 10. Kỹ thuật bảo vệ dữ liệu đồng thời

Test cần gắn với cơ chế thực tế mà hệ thống sử dụng. Các kỹ thuật phổ biến gồm:

| Kỹ thuật | Cách hoạt động | Điều cần test |
|---|---|---|
| Unique constraint | Database chỉ chấp nhận một key duy nhất | Một insert thắng, insert trùng được xử lý |
| Atomic conditional update | Cập nhật chỉ khi điều kiện còn đúng | Không vượt số dư/tồn kho |
| Optimistic locking | So sánh version khi ghi | Một writer conflict và retry có kiểm soát |
| Pessimistic locking | Khóa row/resource khi xử lý | Lock wait, timeout và deadlock |
| Serializable transaction | Database kiểm soát xung đột tuần tự hóa | Serialization failure và retry |
| Compare-and-set | Ghi nếu version/state còn như đã đọc | Không ghi đè state mới |
| Distributed coordination | Điều phối qua lease/lock hoặc consensus | Lease expiry, fencing và failure |

Không nên chọn cơ chế theo tên gọi mà không xét database, isolation level và semantics của thao tác.

### 10.1. Atomic conditional update

Ví dụ cập nhật tồn kho có thể thực hiện theo điều kiện số lượng còn đủ trong cùng câu lệnh. Test nên xác minh số hàng được giữ không vượt lượng ban đầu khi nhiều request cạnh tranh.

### 10.2. Optimistic locking

Nếu hai transaction cùng đọc version N:
- Một transaction cập nhật thành version N+1.
- Transaction còn lại ghi với version N và nhận conflict.
- Hệ thống đọc lại state và quyết định retry hoặc trả conflict.

Test phải xác minh không mất cập nhật và retry không dùng lại quyết định dựa trên snapshot cũ.

### 10.3. Pessimistic locking và deadlock

Test:
- Hai transaction lấy lock theo thứ tự khác nhau.
- Một transaction vượt lock timeout.
- Database chọn victim khi deadlock.
- Transaction bị rollback hoàn toàn.
- Retry sau deadlock có giới hạn.
- Không còn lock hoặc connection bị rò rỉ.

Không cố định transaction nào luôn bị chọn làm deadlock victim nếu database không cam kết điều đó.

### 10.4. Distributed lock và fencing token

Distributed lock có thể hết lease trong khi process cũ vẫn tiếp tục chạy. Một process mới lấy lock rồi cùng thao tác với process cũ. Fencing token hoặc version tăng đơn điệu giúp resource từ chối thao tác từ owner cũ.

Nếu hệ thống dùng distributed lock, test cần mô phỏng lease expiry và xác minh stale owner không thể ghi đè kết quả mới. Không coi việc có lock key là bằng chứng tuyệt đối rằng chỉ một process đang chạy.

## 11. Cạnh tranh giữa các command nghiệp vụ

Hai command khác loại có thể tranh chấp cùng resource.

Ví dụ order có thể nhận:
- Confirm payment.
- Cancel order.
- Expire reservation.
- Ship order.
- Refund payment.

### 11.1. Thanh toán và hủy đồng thời

Chuẩn bị order PENDING và payment đang xử lý. Cho command PAY và CANCEL cùng vượt qua bước đọc state rồi cạnh tranh cập nhật.

Expected cần theo state machine đã phê duyệt:
- Chỉ một transition thắng nếu chúng loại trừ nhau.
- Không vừa ghi CANCELLED vừa ghi PAID theo hai nhánh không nhất quán.
- Refund/void chỉ chạy theo policy của state cuối.
- Inventory release không chạy hai lần.
- Event phản ánh transition thực sự được commit.

### 11.2. Hết hạn reservation và xác nhận đơn

Scheduler có thể expire reservation trong khi người dùng xác nhận đơn. Test cần điều khiển hai command tại cùng ranh giới thời gian và xác minh một kết quả hợp lệ theo quy tắc ưu tiên.

### 11.3. Cập nhật profile và kiểm tra quyền

Nếu role hoặc tenant membership thay đổi trong lúc request đang xử lý, contract cần xác định quyền được kiểm tra tại thời điểm nào. Test cần xác minh không dùng stale authorization state ngoài thời hạn cho phép.

## 12. Thiết kế điểm fault injection

Fault injection là cách chủ động tạo lỗi tại một ranh giới cụ thể để kiểm tra khả năng xử lý. Với timeout và concurrency, điểm gây lỗi quan trọng hơn chỉ chọn loại exception.

Các điểm có thể tiêm lỗi:
1. Trước khi request tới API.
2. Sau khi API nhận request nhưng trước khi tạo operation.
3. Sau khi ghi PROCESSING.
4. Sau khi gọi provider nhưng trước khi nhận response.
5. Sau khi provider commit nhưng trước response.
6. Sau khi database commit nhưng trước khi trả client.
7. Sau khi publish event nhưng trước ACK.
8. Sau khi consumer commit nhưng trước ACK broker.
9. Trong cleanup hoặc reconciliation.

### 12.1. Fault point cần có tên ổn định

Ví dụ:
- FP-01: gateway closes connection before upstream request.
- FP-02: service pauses after operation claim.
- FP-03: provider commits then drops response.
- FP-04: process terminates after database commit.
- FP-05: consumer terminates before ACK.

Tên fault point giúp liên kết test case, log và kết quả run.

### 12.2. Chỉ dùng fault injection trong môi trường kiểm soát

- Dùng sandbox hoặc fake dependency.
- Giới hạn thời gian và số lượng request.
- Dùng dữ liệu test riêng.
- Có cleanup và kill switch.
- Không gây lỗi vào hệ thống production khi chưa có quy trình được phê duyệt.
- Ghi lại fault đã được kích hoạt để tránh nhầm test pass do không tạo được lỗi.

### 12.3. Xác minh fault thực sự được kích hoạt

Một test resilience có thể pass giả nếu fault injector không được gọi. Hãy assert fault marker, injection counter hoặc log/trace tương ứng trước khi đánh giá recovery.

## 13. Thiết kế test concurrency có thể tái lập

Test concurrency không nên phụ thuộc vào may rủi scheduler. Dùng barrier, latch, semaphore, hook hoặc test coordinator để điều khiển thứ tự.

### 13.1. Barrier để tạo điểm tranh chấp

Mô hình:
1. Khởi chạy hai request.
2. Cho cả hai đọc cùng trạng thái ban đầu.
3. Chặn tại barrier.
4. Khi cả hai đã tới barrier, thả đồng thời.
5. Chờ cả hai kết thúc.
6. Kiểm tra state và invariant.

Pseudo-code:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch release = new CountDownLatch(1);

Callable<Result> attempt = () -> {
    Snapshot snapshot = service.readForTest();
    ready.countDown();
    release.await();
    return service.applyUsing(snapshot);
};

Future<Result> first = pool.submit(attempt);
Future<Result> second = pool.submit(attempt);

assertTrue(ready.await(5, SECONDS));
release.countDown();

Result r1 = first.get(10, SECONDS);
Result r2 = second.get(10, SECONDS);

assertValidCombinedOutcome(r1, r2);
~~~

Đây là pseudo-code. Hook đọc snapshot chỉ nên được cung cấp trong test harness hoặc abstraction phù hợp, không nhất thiết thêm API test-only vào production.

### 13.2. Dùng deadline thay sleep cố định

Không dùng Thread.sleep để hy vọng hai request chạy trùng thời điểm. Sleep làm test phụ thuộc tải máy và thường tạo flaky. Dùng barrier để tạo đồng bộ, timeout để tránh treo vô hạn.

### 13.3. Lặp lại với nhiều interleaving có kiểm soát

Một race có thể phụ thuộc thứ tự:
- A đọc trước B.
- B đọc trước A.
- A commit trước B.
- B commit trước A.
- Một request timeout khi request kia đang commit.

Thiết kế một số interleaving có ý nghĩa thay vì chạy hàng nghìn lần ngẫu nhiên mà không biết đã bao phủ lịch thực thi nào.

### 13.4. Không assert request nào thắng nếu contract không quy định

Với hai khách cùng mua sản phẩm cuối, winner có thể là bất kỳ request nào. Assert:
- Chính xác một thành công.
- Một request bị từ chối.
- Tồn kho cuối bằng 0.
- Một reservation/order được tạo.
- Không có oversell.

Đừng hardcode thread đầu tiên phải thắng nếu không có quy tắc ưu tiên.

## 14. Test timeout bằng fake clock và controlled dependency

Để kiểm tra deadline và backoff, nên điều khiển thời gian thay vì chờ thật.

### 14.1. Fake clock

Dùng clock injection để:
- Đặt thời gian bắt đầu.
- Tiến thời gian theo bước.
- Kiểm tra deadline.
- Kiểm tra idempotency key expiry.
- Kiểm tra retry schedule.
- Kiểm tra lease expiration.

Không thay đổi đồng hồ hệ thống của runner vì có thể ảnh hưởng các test khác.

### 14.2. Controlled provider

Provider fake hoặc mock có thể cung cấp các kịch bản:
- Trả success ngay.
- Chậm hơn deadline.
- Commit rồi bỏ response.
- Trả transient error.
- Trả permanent error.
- Nhận cùng idempotency key nhiều lần.
- Trả cùng provider reference khi retry.

Fake cần giữ trạng thái để mô phỏng side effect. Một stub luôn trả timeout không thể mô tả provider đã xử lý request.

### 14.3. Phân biệt response timeout và operation deadline

Response timeout có thể chỉ là thời hạn client chờ. Operation deadline giới hạn thời gian server tiếp tục xử lý. Test cần xác định:
- Client timeout có hủy server work không?
- Server có tiếp tục xử lý sau khi client disconnect không?
- Hủy có được truyền đến provider không?
- Nếu không thể hủy side effect, operation được tra cứu thế nào?

Không mặc định client đóng socket thì server tự động rollback.

## 15. Ma trận tình huống timeout, duplicate và concurrency

Một ma trận giúp bảo đảm các điểm lỗi quan trọng được kiểm tra.

| ID | Tình huống | Điều kiện ban đầu | Expected chính |
|---|---|---|---|
| TD-01 | Timeout trước khi server nhận request | Không có operation | Retry theo contract, không side effect trùng |
| TD-02 | Timeout sau khi ghi PROCESSING | Operation đang xử lý | Retry cùng key trả PROCESSING hoặc trạng thái tương ứng |
| TD-03 | Provider timeout trước khi xử lý | Không có provider effect | Retry có giới hạn theo policy |
| TD-04 | Provider commit nhưng response mất | Provider effect đã có | Không capture lần hai |
| TD-05 | DB commit nhưng response API mất | Operation đã SUCCEEDED | Retry trả cùng operation result |
| TD-06 | Cùng key, cùng payload gửi tuần tự | Operation đã tồn tại | Một business operation |
| TD-07 | Cùng key, cùng payload gửi đồng thời | Hai request cạnh tranh | Một operation claim |
| TD-08 | Cùng key, payload khác | Key đã được dùng | Conflict, không side effect mới |
| TD-09 | Hai key khác nhau cho cùng order | Order chỉ được thanh toán một lần | Chỉ một payment hợp lệ |
| TD-10 | Hai request giữ đơn vị tồn kho cuối | Available = 1 | Chỉ một reservation |
| TD-11 | PAY và CANCEL chạy đồng thời | Order PENDING | Một transition hợp lệ theo state machine |
| TD-12 | Consumer commit rồi chết trước ACK | Event đã xử lý | Redelivery không tạo effect trùng |
| TD-13 | Lock timeout | Resource đang bị khóa | Không partial update, lỗi theo contract |
| TD-14 | Deadlock | Hai transaction khóa chéo | Một transaction rollback, retry có giới hạn |
| TD-15 | Key hết hạn rồi request cũ quay lại | Retry window đã kết thúc | Hành vi theo retention contract |
| TD-16 | Reconciliation phát hiện provider success | Nội bộ còn UNKNOWN | Đồng bộ state mà không tạo giao dịch mới |

Ma trận cần được điều chỉnh theo kiến trúc. Không phải hệ thống nào cũng có payment provider, broker hoặc inventory; chỉ giữ tình huống tương ứng với rủi ro thực tế.

## 16. Ví dụ tích hợp: đặt hàng, giữ tồn kho và thanh toán

Giả sử một khách hàng đặt một sản phẩm. Hệ thống:
1. Tạo order.
2. Giữ tồn kho.
3. Gửi yêu cầu payment authorization/capture theo policy.
4. Cập nhật trạng thái order.
5. Phát event xác nhận.

Một lỗi có thể xảy ra giữa bất kỳ hai bước nào. Test phải xác định operation state và compensation/recovery behavior.

### 16.1. Invariant cần bảo vệ

- Một order không được thanh toán nhiều lần.
- Một payment operation chỉ tạo một capture logic.
- Tồn kho không âm.
- Một reservation chỉ được release một lần.
- Order không ở trạng thái PAID nếu payment chưa được xác nhận theo contract.
- Order không ở trạng thái CANCELLED đồng thời với một payment success chưa được xử lý.
- Event ORDER_CONFIRMED phản ánh state đã commit.
- Retry không tạo thêm order hoặc reservation ngoài policy.

### 16.2. Các failure window

| Failure window | Trạng thái có thể có | Hướng kiểm tra |
|---|---|---|
| Sau tạo order, trước reserve | Order mới | Retry không tạo order trùng |
| Sau reserve, trước payment | Reservation tồn tại | Timeout/retry không giữ hàng lặp |
| Provider đã authorize, response mất | Provider effect có thể tồn tại | Query/ retry idempotent |
| Provider success, DB update lỗi | Provider success, order chưa PAID | UNKNOWN và reconciliation |
| DB commit, event publish lỗi | Order đã PAID, event chưa gửi | Outbox phát lại |
| Event gửi, consumer chưa ACK | Consumer có thể đã commit | Deduplicate khi redelivery |

### 16.3. Kịch bản Gherkin: provider đã capture nhưng response mất

~~~gherkin
Scenario: Retry không capture payment lần thứ hai sau khi response bị mất
  Given order O-100 đang ở trạng thái PAYMENT_PENDING
  And request có idempotency key K-100
  And payment provider sẽ capture thành công rồi đóng kết nối
  When client gửi yêu cầu thanh toán
  And client nhận timeout
  And client retry cùng payload và cùng idempotency key
  Then hệ thống tra cứu hoặc nhận lại cùng payment operation
  And chỉ có một capture được ghi nhận ở provider
  And order chuyển sang trạng thái theo kết quả đã xác nhận
  And không tạo payment operation thứ hai
  And audit và trace liên kết cả hai request với cùng operation
~~~

Test này cần provider fake có ledger nội bộ để chứng minh capture chỉ xảy ra một lần. Chỉ kiểm tra API trả 200 ở lần retry là chưa đủ.

## 17. Kịch bản chi tiết và expected result

### 17.1. Timeout trước khi server xử lý

Precondition:
- Không có operation record cho key.
- Provider chưa nhận request.
- Client gửi request nhưng kết nối bị ngắt trước khi server nhận.

Expected:
- Không có order/payment side effect.
- Retry theo contract có thể tạo operation.
- Chỉ một operation được tạo khi retry thành công.
- Không có record PROCESSING mồ côi.

### 17.2. Timeout khi operation đang PROCESSING

Precondition:
- Server đã claim idempotency key.
- Worker đang chờ provider hoặc xử lý nội bộ.
- Client deadline hết trước khi operation hoàn tất.

Expected:
- Client nhận timeout hoặc response processing theo contract.
- Operation vẫn có trạng thái tra cứu được.
- Retry cùng key không tạo worker side effect độc lập.
- Operation cuối cùng đi tới terminal state hoặc reconciliation state.
- Không để PROCESSING vô hạn ngoài SLA.

### 17.3. Timeout sau provider success

Precondition:
- Provider đã ghi nhận payment.
- Response bị drop trước khi service nhận.
- Database nội bộ chưa có kết quả cuối.

Expected:
- Service không kết luận provider chưa xử lý.
- Tra cứu provider bằng reference hoặc idempotency key.
- Nếu retry provider, dùng cùng provider idempotency identity.
- Một payment operation được ghi nhận.
- Order được cập nhật theo kết quả đã xác nhận.
- Nếu chưa thể tra cứu, giữ trạng thái chưa rõ và đưa vào reconciliation.

### 17.4. Hai request cùng key đến đồng thời

Precondition:
- Chưa có operation key.
- Hai request có cùng principal, endpoint, key và payload.
- Cả hai được đồng bộ để cùng cố gắng claim key.

Expected:
- Một operation claim thành công.
- Request còn lại tham chiếu operation đó.
- Một side effect provider tối đa theo business contract.
- Cả hai response phù hợp với trạng thái operation.
- Không có lỗi 500 do race unique key.

### 17.5. Hai key khác nhau thanh toán cùng order

Precondition:
- Order chưa thanh toán.
- Hai request dùng key khác nhau.
- Cả hai cùng đọc order chưa PAID.

Expected:
- Order state guard hoặc unique business constraint chỉ cho một payment logic.
- Request còn lại nhận conflict/already paid.
- Provider không capture hai lần.
- Ledger và order state nhất quán.

Idempotency key chống retry cùng một ý định. Nó không tự ngăn hai ý định khác nhau cùng thanh toán một order. Cần thêm business uniqueness hoặc state transition guard.

### 17.6. Hai request giữ tồn kho cuối

Precondition:
- SKU có available quantity bằng 1.
- Hai order khác nhau cùng yêu cầu quantity 1.
- Cả hai request được đưa tới điểm cập nhật đồng thời.

Expected:
- Một reservation thành công.
- Một reservation bị từ chối.
- Available quantity bằng 0, không âm.
- Không có hai order cùng được xác nhận.
- Các event phản ánh kết quả đã commit.

## 18. Assertion và bằng chứng cần thu thập

Mỗi test nên kiểm tra nhiều lớp bằng chứng thay vì chỉ response.

| Lớp | Assertion |
|---|---|
| Client/API | Status, error code, operation ID, retry hint |
| Operation store | Một operation logic, trạng thái và key đúng |
| Database | State transition hợp lệ, không partial update |
| Provider | Một capture/authorization logic |
| Inventory | Reservation/release count đúng, quantity không âm |
| Event/outbox | Event đúng, không duplicate business effect |
| Consumer | Event ID được deduplicate |
| Audit | Actor, operation, outcome và correlation |
| Observability | Request/trace liên kết các attempt |
| Cleanup | Fixture và fault injection được giải phóng |

### 18.1. Kiểm tra số lượng side effect

Một số assertion quan trọng:
- Số payment operation theo business reference bằng 1.
- Số capture thành công bằng 1.
- Số reservation đang hoạt động bằng 1.
- Số inventory release bằng 1.
- Số order confirmation event logic bằng 1.
- Số lần gọi provider có thể lớn hơn 1 nếu retry, nhưng tất cả phải dùng cùng provider idempotency identity và không tạo capture mới.

Phân biệt số lần gọi kỹ thuật với số tác dụng phụ nghiệp vụ. Một retry provider request có thể hợp lệ trong khi hai capture là sai.

### 18.2. Truy vết giữa các attempt

Mỗi attempt có Request ID riêng, nhưng nên cùng:
- Idempotency key.
- Business operation ID.
- Correlation/workflow ID.
- Order/payment reference.

Trace phải cho biết attempt nào tạo operation, attempt nào nhận kết quả đang xử lý và attempt nào trả kết quả cuối.

### 18.3. Không log secret

Không ghi raw credential, payment token hoặc dữ liệu nhạy cảm vào evidence. Chỉ lưu reference, masked value hoặc fingerprint được phép theo policy.

## 19. Test state machine cho timeout và recovery

Một state machine làm rõ trạng thái hợp lệ và transition sau lỗi.

Ví dụ minh họa:
- RECEIVED.
- PROCESSING.
- SUCCEEDED.
- FAILED.
- UNKNOWN.
- RECONCILIATION_REQUIRED.

### 19.1. Transition mẫu

| Current state | Event | Next state | Điều kiện |
|---|---|---|---|
| RECEIVED | Claim accepted | PROCESSING | Key được claim duy nhất |
| PROCESSING | Provider confirmed success | SUCCEEDED | Có bằng chứng provider |
| PROCESSING | Definitive rejection | FAILED | Lỗi được xác nhận là terminal |
| PROCESSING | Timeout, outcome unclear | UNKNOWN | Chưa đủ bằng chứng |
| UNKNOWN | Provider lookup success | SUCCEEDED | Reference khớp operation |
| UNKNOWN | Provider lookup not found | Retry/FAILED theo policy | Cần xác định semantics của lookup |
| UNKNOWN | Reconciliation required | RECONCILIATION_REQUIRED | Không thể kết luận tự động |

Không dùng “provider lookup not found” làm bằng chứng chưa từng xử lý nếu provider có eventual consistency hoặc lookup delay. Contract cần quy định thời gian chờ và số lần tra cứu.

### 19.2. Transition không hợp lệ

Test:
- SUCCEEDED không quay lại PROCESSING chỉ vì client retry.
- FAILED terminal không được chuyển sang SUCCEEDED bởi một callback không liên quan.
- Event cũ không ghi đè state mới.
- Hai worker không cùng commit transition loại trừ nhau.
- UNKNOWN không được báo thành FAILED nếu chưa có căn cứ.

### 19.3. Version và compare-and-set

Có thể dùng version hoặc state predicate để đảm bảo transition chỉ xảy ra từ trạng thái mong đợi. Test cần xác minh update thất bại khi version đã thay đổi và caller đọc lại state thay vì ghi đè.

## 20. Retry, backoff và circuit breaker trong test

Retry và circuit breaker có thể tương tác:
- Retry làm tăng số request trong thời gian dependency lỗi.
- Circuit breaker ngăn tiếp tục gọi dependency khi lỗi vượt ngưỡng.
- Half-open cho phép một số request thử lại.
- Deadline tổng có thể hết trước khi retry budget cạn.

Test cần kiểm tra:
- Retry chỉ với lỗi được phân loại.
- Số attempt không vượt giới hạn.
- Backoff và jitter tuân theo policy trong phạm vi cho phép.
- Circuit open ngăn gọi dependency.
- Half-open probe có giới hạn.
- Hết deadline không tiếp tục retry.
- Không có retry chồng tầng ngoài dự kiến.
- Operation state vẫn tra cứu được.

### 20.1. Fake scheduler

Dùng fake scheduler để tiến thời gian và xác minh các lần retry. Tránh kiểm tra millisecond chính xác khi thuật toán có jitter; kiểm tra khoảng hợp lệ hoặc inject deterministic jitter source.

### 20.2. Retry budget

Khi nhiều operation cùng lỗi, hệ thống có thể cần giới hạn tổng số retry để tránh khuếch đại tải. Test tạo nhiều operation lỗi có kiểm soát và xác minh budget được áp dụng đúng scope, không làm mất các request mới quan trọng ngoài policy.

## 21. Eventual consistency và reconciliation

Khi nhiều hệ thống cập nhật độc lập, trạng thái có thể tạm thời không đồng nhất. Test cần phân biệt trạng thái trung gian được phép với trạng thái cuối bắt buộc.

### 21.1. Eventual consistency

Ví dụ provider đã capture nhưng order service chưa cập nhật PAID. Trong một khoảng thời gian ngắn, hai hệ thống khác nhau. Contract cần quy định:
- Trạng thái nội bộ được hiển thị cho người dùng.
- Thời gian tối đa để hội tụ.
- Có cho phép retry hoặc thao tác khác trong thời gian này không.
- Cách xử lý nếu hội tụ không xảy ra.

### 21.2. Reconciliation

Reconciliation so sánh operation nội bộ với nguồn dữ liệu authoritative của provider hoặc ledger:
- Internal UNKNOWN, provider success.
- Internal PROCESSING quá lâu, provider không tìm thấy.
- Internal SUCCEEDED, provider failed hoặc reversed.
- Provider có transaction không có internal record.
- Số tiền hoặc currency không khớp.

Test cần dùng fixture provider có kết quả xác định và xác minh reconciliation không tạo giao dịch mới, chỉ sửa trạng thái theo policy và ghi audit.

### 21.3. Idempotent reconciliation

Chạy reconciliation hai lần với cùng dữ liệu không được tạo refund, capture hoặc adjustment trùng. Một lần xử lý có thể cập nhật record; lần tiếp theo phải nhận ra kết quả đã được áp dụng.

## 22. Thiết kế fixture và cleanup cho test tích hợp

Fixture cần cho phép điều khiển:
- Provider response và provider ledger.
- Operation store.
- Order/payment/inventory state.
- Clock và deadline.
- Request concurrency.
- Event delivery và ACK.
- Fault point.
- Correlation ID.

### 22.1. Fixture tối thiểu

Một test provider-commit-response-lost có thể cần:
- Một order PAYMENT_PENDING.
- Một payment operation với idempotency key.
- Một fake provider ghi capture vào ledger.
- Một fault hook drop response sau commit.
- Một client retry cùng key.
- Một assertion đọc provider ledger và database.

Không cần tạo toàn bộ catalog hoặc customer history nếu chúng không ảnh hưởng quy tắc.

### 22.2. Namespace riêng

Dùng testRunId, order ID, operation ID và provider reference riêng. Test song song không được dùng chung key hoặc dọn dữ liệu của nhau.

### 22.3. Cleanup sau lỗi

Cleanup phải:
- Dừng request/worker còn chạy.
- Hủy hoặc reset fake provider state.
- Xóa order/payment/ledger fixture trong môi trường test.
- Xóa event hoặc subscription thuộc namespace test.
- Gỡ fault injection hook.
- Xác minh không còn job đang chạy.

Nếu test cố ý giữ evidence khi fail, dùng TTL và quy trình dọn sau điều tra. Không purge queue hoặc database dùng chung.

## 23. Các lỗi thiết kế test thường gặp

| Sai lầm | Vì sao không đủ | Cách cải thiện |
|---|---|---|
| Coi timeout là thất bại | Side effect có thể đã commit | Kiểm tra operation và provider state |
| Retry với key mới | Mỗi retry có thể tạo operation mới | Giữ idempotency key |
| Chỉ test retry tuần tự | Bỏ sót race khi cùng claim key | Đồng bộ hai request để tranh chấp |
| Chỉ assert response | Không phát hiện duplicate side effect | Kiểm tra DB, provider, event và ledger |
| Mock provider luôn timeout | Không mô phỏng commit rồi mất response | Fake provider có state |
| Dùng sleep để tạo concurrency | Flaky theo scheduler | Barrier/latch và controlled hook |
| Chỉ dùng idempotency key | Không ngăn hai ý định khác nhau cùng thanh toán | Business uniqueness/state guard |
| Retry mọi lỗi | Tạo tải và side effect ngoài ý muốn | Phân loại retryable/permanent |
| Retry ở nhiều tầng | Khuếch đại số request | Một retry owner hoặc budget tổng |
| Không kiểm tra payload mismatch | Key bị tái sử dụng sai | Fingerprint và conflict policy |
| Xóa key quá sớm | Request cũ có thể tạo operation mới | Retention theo retry/reconciliation window |
| Giả định exactly-once | Broker/provider có thể redeliver | Deduplication và idempotent effect |
| Không test consumer commit trước ACK | Redelivery có thể xử lý trùng | Inbox và transaction boundary |
| Không test lock timeout/deadlock | Có thể treo hoặc partial update | Fault/lock integration test |
| Không kiểm tra state transition | Hai command ghi trạng thái mâu thuẫn | State machine và compare-and-set |
| Chỉ chạy một lần | Race có thể bị bỏ sót | Nhiều interleaving có kiểm soát |

## 24. Bộ test case tổng hợp

| Test ID | Tình huống | Expected result trọng tâm |
|---|---|---|
| INT-TD-001 | Client timeout trước khi server nhận | Không có side effect; retry theo contract |
| INT-TD-002 | Client timeout khi operation PROCESSING | Retry cùng key không tạo operation mới |
| INT-TD-003 | Provider timeout trước xử lý | Retry có giới hạn, không partial state |
| INT-TD-004 | Provider commit rồi response mất | Một capture, retry trả cùng operation |
| INT-TD-005 | DB commit rồi response mất | Retry trả kết quả đã commit |
| INT-TD-006 | Cùng key và payload, request tuần tự | Một business operation |
| INT-TD-007 | Cùng key và payload, request đồng thời | Một operation claim |
| INT-TD-008 | Cùng key, payload khác | Conflict, không side effect thứ hai |
| INT-TD-009 | Hai key khác nhau, cùng order | Một payment theo business invariant |
| INT-TD-010 | Hai buyer cạnh tranh tồn kho cuối | Một reservation thành công |
| INT-TD-011 | PAY và CANCEL đồng thời | Một transition hợp lệ |
| INT-TD-012 | Consumer commit rồi mất ACK | Redelivery không tạo effect trùng |
| INT-TD-013 | Event cũ đến sau event mới | State không bị rollback ngoài policy |
| INT-TD-014 | Database lock timeout | Transaction không partial commit |
| INT-TD-015 | Deadlock giữa hai transaction | Rollback và retry có giới hạn |
| INT-TD-016 | Key hết retention rồi request cũ đến | Hành vi theo retention contract |
| INT-TD-017 | Operation UNKNOWN được reconciliation | State hội tụ, không tạo payment mới |
| INT-TD-018 | Reconciliation chạy hai lần | Không adjustment/refund trùng |
| INT-TD-019 | Circuit breaker mở | Không gọi provider trong trạng thái open |
| INT-TD-020 | Retry budget cạn | Dừng retry, giữ operation có thể tra cứu |

Mỗi test cần gắn Requirement ID, Risk ID, Condition ID và fixture ID của dự án. Các ID trong bảng là mã minh họa.

## 25. Quy trình thiết kế và thực hiện bài test tích hợp

1. Chọn một workflow và xác định invariant nghiệp vụ.
2. Vẽ các ranh giới client, API, database, provider, broker và consumer.
3. Liệt kê failure window trước/sau mỗi commit hoặc side effect.
4. Phân biệt request identity với business operation identity.
5. Xác định idempotency scope, payload fingerprint và retention.
6. Phân loại lỗi retryable, permanent và outcome chưa rõ.
7. Xác định concurrency pair hoặc group có thể tranh chấp.
8. Chọn cơ chế đồng bộ để tạo interleaving có thể tái lập.
9. Chuẩn bị fake provider hoặc sandbox có thể kiểm soát state.
10. Tiêm lỗi tại một fault point cụ thể và xác minh fault đã kích hoạt.
11. Thực hiện request/retry/duplicate/concurrent action.
12. Assert response, operation state, database, provider, inventory và event.
13. Chạy recovery/reconciliation nếu kịch bản yêu cầu.
14. Xác minh invariant cuối và side effect count.
15. Cleanup tài nguyên, fault hook và worker.
16. Lưu evidence, trace và kết quả theo từng test case.

### 25.1. Thứ tự ưu tiên khi thời gian hạn chế

Ưu tiên các tình huống có hậu quả lớn:
- Provider commit nhưng response mất.
- Cùng key được gửi đồng thời.
- Hai key khác nhau cùng tác động một business resource.
- Consumer commit nhưng mất ACK.
- Hai command loại trừ nhau chạy đồng thời.
- Database commit thành công nhưng response mất.
- Reconciliation lặp hoặc dữ liệu provider lệch.

Sau đó mở rộng tới timeout trước xử lý, retry budget, circuit breaker, key expiry và các biến thể theo dependency.

### 25.2. Điều kiện hoàn tất

Một test chỉ được xem là có kết luận khi:
- Fault point đã được kích hoạt đúng.
- Các request/attempt đã hoàn tất hoặc đạt deadline.
- State cuối được đọc từ nguồn có thẩm quyền.
- Side effect count đã được kiểm tra.
- Invariant không bị vi phạm.
- Evidence liên kết được các attempt.
- Cleanup hoàn tất hoặc resource còn lại được ghi nhận.

## 26. Mẫu báo cáo kết quả test

~~~text
Test Case ID: INT-TD-004
Requirement ID: REQ-PAY-009
Risk ID: RSK-PAY-03
Condition ID: COND-PAY-TIMEOUT-07

Scenario:
  provider captures payment
  response is dropped before API receives it
  client retries with same idempotency key

Fixture:
  runId: RUN-TEST-041
  orderId: ORDER-TEST-100
  idempotencyKey: KEY-TEST-100
  providerReference: PROVIDER-TEST-100

Fault:
  faultPoint: FP-03
  injected: true
  observed: provider commit succeeded, response dropped

Attempts:
  attempt 1: timeout
  attempt 2: success/result recovered

Expected:
  one logical payment operation
  one provider capture
  order state follows confirmed provider result
  no duplicate success event
  both attempts share operation identity

Actual:
  operation count: <observed>
  capture count: <observed>
  order state: <observed>
  event count: <observed>

Evidence:
  request IDs: <references>
  correlation ID: <reference>
  provider ledger: <reference>
  database snapshot: <reference>
  trace: <reference>

Result: PASS / FAIL / BLOCKED
Cleanup: PASS / FAILED / PENDING
~~~

Không đưa credential, payment secret hoặc dữ liệu cá nhân thật vào báo cáo. Dùng ID giả lập và reference được phép.

## 27. Checklist review

**Timeout và retry**
- Đã xác định timeout xảy ra trước hay sau khi server nhận request?
- Đã phân biệt response timeout với operation deadline?
- Có kiểm tra timeout sau provider commit và sau database commit?
- Retry policy phân loại lỗi rõ?
- Có giới hạn attempt, elapsed time và retry budget?
- Có backoff/jitter và test bằng clock/scheduler kiểm soát?
- Retry giữ nguyên idempotency identity?

**Duplicate và idempotency**
- Request ID và operation identity được phân biệt?
- Key có scope theo principal/tenant/operation?
- Cùng key cùng payload được xử lý một lần về mặt nghiệp vụ?
- Cùng key khác payload có conflict rõ?
- Hai request cùng key đến đồng thời đã được test?
- Key retention đủ dài?
- Business uniqueness được kiểm tra khi hai key khác nhau cùng thao tác một resource?

**Concurrency**
- Đã xác định invariant và resource tranh chấp?
- Có test lost update, double spend hoặc overselling khi phù hợp?
- Interleaving được điều khiển bằng barrier/latch?
- Có kiểm tra lock timeout, optimistic conflict hoặc deadlock?
- Có test hai command nghiệp vụ loại trừ nhau?
- Test không hardcode winner khi contract không quy định?

**Event và recovery**
- Consumer xử lý redelivery idempotent?
- Inbox/outbox được kiểm tra tại transaction boundary?
- Event ordering/version được xác định?
- UNKNOWN có cách tra cứu hoặc reconciliation?
- Reconciliation chạy lặp không tạo side effect trùng?
- State cuối được xác minh từ nguồn authoritative?

**Bằng chứng và vận hành test**
- Fault injection được xác nhận đã kích hoạt?
- Response, database, provider, inventory và event được kiểm tra?
- Các attempt có thể liên kết qua operation/correlation ID?
- Fixture có namespace riêng?
- Test dùng fake clock và controlled dependency khi phù hợp?
- Cleanup dừng worker và giải phóng fault hook?
- Evidence không chứa secret?

## 28. Kết luận

Thiết kế test cho timeout, xử lý trùng và lỗi đồng thời bắt đầu bằng việc xác định điều gì đã xảy ra tại từng ranh giới, không suy luận kết quả nghiệp vụ chỉ từ response của client. Timeout có thể xảy ra trước khi xử lý, trong lúc xử lý hoặc sau khi side effect đã commit; retry phải dùng operation identity ổn định và được bảo vệ bằng idempotency, uniqueness hoặc cơ chế tra cứu phù hợp.

Với concurrency, hãy xác định invariant, tạo interleaving có kiểm soát và kiểm tra trạng thái kết hợp sau khi mọi request hoàn tất. Với hệ thống phân tán, kiểm tra cả provider, database, outbox/inbox, consumer và reconciliation; phân biệt số lần gọi kỹ thuật với số tác dụng phụ nghiệp vụ. Khi test có fault point rõ, fixture độc lập, expected result cụ thể và evidence liên kết mọi attempt, nhóm có thể phát hiện giao dịch trùng, cập nhật mất, overselling và trạng thái nửa chừng bằng những tình huống có thể tái lập và truy vết.
