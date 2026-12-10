# Lỗi trước commit, sau commit và phản hồi commit không rõ

## Mục tiêu

Một transaction có thể thất bại ở nhiều thời điểm khác nhau. Process có thể dừng trước khi gửi lệnh commit; database có thể commit thành công nhưng kết nối bị ngắt trước khi client nhận phản hồi; hoặc client timeout trong lúc database vẫn đang quyết định kết quả. Ba trường hợp này có hậu quả khác nhau. Nếu ứng dụng coi mọi timeout là rollback rồi gửi lại một thao tác có side effect, nó có thể tạo giao dịch trùng. Nếu ứng dụng coi mọi timeout là thành công, nó có thể báo kết quả chưa được lưu.

Điểm khó là trạng thái mà client quan sát được không phải lúc nào cũng phản ánh trạng thái transaction ở database. Một kết nối bị đóng chỉ cho biết client không nhận được phản hồi qua kết nối đó. Nó không chứng minh server đã rollback, cũng không chứng minh commit đã bền vững. Khi kết quả commit không rõ, hệ thống cần một cách truy vấn trạng thái và retry an toàn bằng cùng một logical operation identity.

Bài học này thuộc chương **Database và toàn vẹn** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách phân tích failure window trước commit, trong commit và sau commit; phân biệt transaction outcome với client acknowledgement; xử lý ambiguous commit; thiết kế idempotency key và operation ledger; đối soát dữ liệu sau restart/failover; và xây dựng fault injection để chứng minh không mất hoặc nhân đôi business effect. Mục tiêu là để ứng dụng có thể xác định kết quả, retry và phục hồi đúng theo transaction contract.

## 1. Ba failure window quanh commit

Có thể chia vòng đời một thao tác ghi thành ba vùng quan trọng:

1. **Lỗi trước commit:** transaction chưa được commit. Nếu database xác nhận rollback hoặc transaction chưa được chấp nhận commit, các thay đổi trong transaction không trở thành trạng thái đã commit.
2. **Lỗi sau commit:** database đã commit theo durability semantics đang cấu hình, nhưng client hoặc bước tiếp theo có thể chưa nhận được kết quả.
3. **Phản hồi commit không rõ:** client không biết server đã commit, rollback hay vẫn đang xử lý. Đây là trạng thái ambiguous cần tra cứu hoặc reconciliation.

~~~text
Client                         Database
  |                                |
  | BEGIN                          |
  |------------------------------->|
  | UPDATE / INSERT                |
  |------------------------------->|
  |                                |
  |     [Failure before COMMIT]    |
  |                                |
  | COMMIT                         |
  |------------------------------->|
  |                                |
  |      Commit decision / WAL     |
  |                                |
  |<-------------------------------|
  | COMMIT response                |
  |                                |
  | [Failure after commit]         |
  | response may be lost           |
~~~

Sơ đồ thể hiện các điểm khái niệm. Chi tiết commit point, write-ahead log, replication acknowledgement và durability phụ thuộc database, transaction mode và cấu hình thực tế.

### Không đánh đồng ba trạng thái

- Transaction rollback: thay đổi trong transaction không được commit.
- Transaction committed: database đã chấp nhận commit theo semantics của nó.
- Client outcome unknown: client không đủ bằng chứng để biết trạng thái cuối.

Outcome unknown là trạng thái của tri thức phía client, không phải một trạng thái transaction mới mà database nhất thiết lưu. Ứng dụng phải xử lý nó một cách tường minh.

## 2. Transaction lifecycle và commit point

Một transaction thường đi qua các giai đoạn:
- Connection/session được thiết lập.
- Transaction bắt đầu.
- Các câu lệnh đọc/ghi được thực hiện.
- Constraint, lock và validation được kiểm tra.
- Client gửi lệnh commit.
- Database quyết định commit hoặc rollback.
- Thay đổi được ghi theo durability policy.
- Database gửi acknowledgement.
- Client cập nhật trạng thái operation và trả kết quả cho caller.

Commit point là điểm mà database xem transaction đã commit theo transaction semantics. Không phải mọi database đều có cùng cách biểu diễn hoặc cùng cấu hình durability. Một số hệ thống có thể xác nhận commit sau khi log được flush cục bộ; cấu hình replication đồng bộ có thể yêu cầu thêm acknowledgement từ replica; cấu hình asynchronous replication có thể có cửa sổ mất dữ liệu khi failover.

### Cần xác định chính xác contract

- Khi nào database trả COMMIT success?
- Success có nghĩa log đã được flush xuống storage hay chỉ được buffer?
- Có yêu cầu replica acknowledgement không?
- Failover có thể promote replica thiếu các commit vừa được xác nhận không?
- Client driver xử lý connection loss trong lúc commit ra sao?
- Transaction timeout được áp dụng ở client, server hay cả hai?
- Commit response có thể bị gửi lại hoặc xử lý lặp không?
- Read sau commit có được route tới replica stale không?

Không suy ra durability chỉ từ tên hàm commit. Đọc semantics của database và cấu hình đang dùng, rồi kiểm thử bằng failure scenario tương ứng.

## 3. Lỗi trước commit

Lỗi trước commit xảy ra khi transaction chưa được xác nhận commit. Ví dụ:
- Validation thất bại.
- Unique constraint hoặc foreign key constraint bị vi phạm.
- Deadlock khiến database hủy một transaction.
- Application process crash trước khi gửi COMMIT.
- Connection bị đóng trước khi server nhận lệnh commit.
- Database từ chối transaction do serialization conflict.
- Storage hoặc database process gặp lỗi trước commit decision.

Nếu database xác nhận rollback, client có thể xử lý như một transaction không thành công. Tuy nhiên, client vẫn cần phân biệt lỗi chắc chắn rollback với lỗi kết nối khiến không biết server đã nhận lệnh commit hay chưa.

### Dấu hiệu lỗi trước commit

- Database trả lỗi transaction cụ thể và xác nhận transaction bị rollback.
- Transaction log/diagnostic cho thấy transaction bị abort.
- Client nhận lỗi validation trước khi gửi commit.
- Connection bị mất trước khi lệnh commit được gửi, và protocol/driver cho phép xác định điều đó.

Nếu client chỉ biết socket đóng sau khi bắt đầu gửi COMMIT, không được tự kết luận đây là lỗi trước commit. Lệnh có thể đã tới server.

### Hành vi mong đợi

- Không có business update dở dang được nhìn thấy như đã commit.
- Không có side effect ngoài database được thực hiện trước khi transaction có kết quả rõ, trừ khi có cơ chế bù trừ.
- Operation được đánh dấu failed/retryable theo phân loại lỗi.
- Retry sử dụng cùng logical operation identity nếu đó là cùng một yêu cầu.
- Constraint và invariant vẫn đúng sau rollback.
- Connection/transaction resource được giải phóng.

## 4. Lỗi trong lúc commit

Khoảng thời gian từ lúc client gửi COMMIT tới lúc nhận response là vùng rủi ro cao. Có thể xảy ra:
- Client timeout khi database đang flush log.
- Network reset sau khi database nhận COMMIT.
- Database process crash khi đang ghi commit record.
- Failover xảy ra trong lúc commit decision được replicate.
- Client driver mất kết nối trước khi nhận kết quả.
- Proxy/load balancer đóng connection trong khi database vẫn tiếp tục xử lý.

Tùy điểm lỗi, transaction có thể rollback hoặc commit. Client thường không thể suy ra kết quả chỉ từ exception kiểu connection reset hoặc timeout.

### Phân loại theo bằng chứng

| Quan sát phía client | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Validation error trước COMMIT | Operation không qua validation | Có thể vẫn có side effect ngoài transaction nếu code đã gọi trước |
| Database trả serialization/deadlock abort | Transaction đó bị hủy theo lỗi được báo | Retry có thể vẫn cần idempotency |
| Connection mất trước khi gửi COMMIT | Có thể transaction chưa được yêu cầu commit | Cần biết driver/protocol có gửi một phần request hay không |
| Timeout sau khi gửi COMMIT | Kết quả không rõ | Không thể kết luận rollback |
| Response COMMIT success nhận đủ | Database xác nhận commit theo contract | Durability qua failover phụ thuộc cấu hình |
| Server log ghi commit nhưng client timeout | Transaction đã commit ở server theo log | Caller có thể chưa biết kết quả |

Một log phía client có exception không thay thế được bằng chứng phía database. Khi có thể, correlation ID và transaction/operation ID cần nối được log ứng dụng với database audit hoặc transaction metadata.

## 5. Lỗi sau commit

Lỗi sau commit có thể xảy ra khi database đã commit nhưng bước tiếp theo chưa hoàn tất.

Ví dụ:
- Database commit đơn hàng, process crash trước khi trả HTTP response.
- Database commit và connection bị reset trước khi client nhận COMMIT success.
- Order record đã commit nhưng event chưa được publish.
- Payment result đã được lưu nhưng notification chưa gửi.
- Caller timeout và gửi lại request.
- Read request ngay sau commit được route tới replica chưa nhận dữ liệu.

Lỗi sau commit không làm transaction đã commit tự rollback. Hệ thống cần tiếp tục từ trạng thái bền vững, trả lại kết quả cũ hoặc hoàn thành các bước còn lại theo workflow.

### Tách commit khỏi acknowledgement cho caller

Có ít nhất ba acknowledgement khác nhau:
- Database acknowledgement: database báo transaction commit.
- Application acknowledgement: service trả kết quả cho caller.
- Business completion acknowledgement: toàn bộ workflow đạt trạng thái cuối.

Ba mốc có thể cách nhau. Nếu database đã commit nhưng HTTP response mất, caller không biết kết quả; service cần tra cứu operation để trả lại cùng kết quả thay vì tạo mới.

## 6. Ambiguous commit là gì?

Ambiguous commit là tình huống client không thể xác định transaction đã commit hay rollback. Tình huống điển hình là:
1. Client gửi COMMIT.
2. Database commit thành công.
3. Response bị mất.
4. Client timeout và nhận exception.
5. Caller không biết có nên retry hay không.

Một tình huống khác là client timeout trong lúc database chưa đưa ra quyết định cuối. Kết quả có thể vẫn đang xử lý hoặc cuối cùng rollback. Vì vậy ambiguous không đồng nghĩa với committed; nó cũng không đồng nghĩa với rolled back.

### Vì sao retry mù nguy hiểm?

Giả sử operation là trừ 100 đơn vị khỏi số dư:
- Lần đầu có thể đã commit.
- Response bị mất.
- Client retry như một giao dịch mới.
- Database thực hiện lần trừ thứ hai.

Nếu lần đầu chưa commit thì retry có thể cần thiết. Nếu lần đầu đã commit thì retry mới tạo duplicate effect. Client cần một operation identity ổn định để database nhận ra hai request là cùng một logical operation.

### Quy tắc xử lý

- Đánh dấu kết quả là UNKNOWN/PENDING, không tự gán success hoặc failure.
- Tra cứu bằng operation ID hoặc idempotency key.
- Dùng nguồn dữ liệu có thẩm quyền và consistency phù hợp.
- Nếu đã commit, trả lại kết quả đã lưu.
- Nếu chắc chắn chưa commit, có thể retry theo policy.
- Nếu vẫn chưa xác định, giữ unresolved và reconciliation; không tạo operation mới.
- Giữ audit trail cho mọi lần tra cứu và retry.

## 7. Idempotency key và operation ledger

Idempotency key là định danh ổn định của một logical operation. Caller tạo hoặc nhận key trước lần gửi đầu tiên và giữ nguyên key qua các lần retry của cùng yêu cầu.

Operation ledger lưu trạng thái và kết quả của operation:
- Operation ID/idempotency key.
- Caller/tenant scope.
- Request fingerprint hoặc payload hash đã chuẩn hóa.
- Trạng thái: RECEIVED, IN_PROGRESS, COMMITTED, FAILED hoặc UNKNOWN.
- Business record reference.
- Kết quả đã trả cho caller.
- Thời điểm tạo/cập nhật.
- Version/schema của request.
- Correlation ID.

### Unique constraint bảo vệ duplicate

Có thể đặt unique constraint trên cặp tenant và idempotency key để hai request đồng thời không tạo hai operation record. Nếu key đã tồn tại:
- So sánh request fingerprint.
- Nếu cùng logical request, trả trạng thái/kết quả đã lưu.
- Nếu cùng key nhưng payload khác, báo conflict.
- Nếu operation đang IN_PROGRESS, trả pending hoặc cho caller polling theo contract.
- Nếu operation UNKNOWN, chạy status lookup/reconciliation trước khi retry effect.

Không dùng idempotency key như một cache ngắn hạn nếu business effect có thể được retry hoặc replay lâu hơn TTL của cache. Retention cần bao phủ retry horizon và yêu cầu đối soát.

## 8. Đặt idempotency record và business update trong cùng transaction

Nếu operation ledger và business data nằm trong cùng database, ghi chúng trong một transaction để tránh hai trạng thái lệch nhau.

~~~text
BEGIN

INSERT operation_ledger(tenant, idempotency_key, request_hash, status)
  -- unique constraint bảo vệ key

Nếu key mới:
    thực hiện business update
    lưu business reference và response
    đặt status = COMMITTED

Nếu key đã tồn tại:
    xác minh request_hash
    đọc status và response hiện có

COMMIT

Trả kết quả đã lưu cho caller
~~~

Nếu transaction rollback, cả business update và operation record mới rollback cùng nhau. Nếu transaction commit nhưng response mất, request retry sẽ tìm thấy ledger record đã commit và trả lại kết quả cũ.

Pseudocode cần điều chỉnh theo database, isolation level và cách xử lý unique conflict. Không để hai worker cùng thấy key chưa tồn tại rồi tạo hai effect.

### Cẩn trọng với trạng thái IN_PROGRESS

Nếu ghi IN_PROGRESS trong transaction riêng rồi thực hiện business effect ở transaction khác, crash có thể để lại operation treo. Cần lease/owner, timeout, recovery policy và cách phân biệt worker cũ. Với operation đơn giản trong một database, một transaction nguyên tử có thể đủ. Với workflow dài, dùng state machine bền vững và idempotency ở từng bước.

## 9. Kiểm tra trạng thái bằng nguồn có thẩm quyền

Khi commit response bị mất, status lookup cần dùng một nguồn có thể xác định kết quả. Đọc từ replica eventual-consistent có thể trả “không tìm thấy” dù primary đã commit.

### Nguồn lookup

- Primary database hoặc read path có consistency phù hợp.
- Operation ledger với unique key.
- Business record có operation reference.
- Transaction log/commit metadata nếu có quyền truy cập và được hỗ trợ.
- External provider status API cho side effect bên ngoài.
- Reconciliation record có audit.

### Tránh kết luận sai từ read replica

Nếu lookup tới replica stale:
- Có thể thấy record chưa tồn tại và retry tạo duplicate.
- Có thể thấy trạng thái cũ như PENDING trong khi primary đã COMMITTED.
- Có thể bỏ lỡ update cuối của workflow.

Cần quy định read-after-write consistency hoặc route status lookup tới nguồn có thẩm quyền. Nếu chưa thể xác nhận, trả UNKNOWN/PENDING và thử lại lookup theo backoff; không suy ra rollback.

## 10. Retry policy theo loại lỗi và outcome

Retry phải dựa trên phân loại outcome, không chỉ dựa vào exception class.

| Tình huống | Outcome | Hành vi |
|---|---|---|
| Validation từ chối trước commit | Failed xác định | Không retry cùng payload; sửa input |
| Deadlock/serialization abort xác định | Rolled back | Có thể retry cùng logical operation với backoff |
| Connection mất trước khi gửi COMMIT được xác nhận | Có thể chưa commit | Xác minh theo protocol; dùng cùng idempotency key |
| Timeout sau khi gửi COMMIT | Unknown | Lookup trước; không retry mù |
| COMMIT success nhận đủ | Committed | Trả kết quả đã lưu |
| Commit success nhưng response API mất | Committed ở service, caller unknown | Caller retry cùng key; service trả kết quả cũ |
| Database failover khi commit đang xử lý | Có thể unknown | Tra cứu sau recovery và reconcile |
| External API timeout sau side effect | Unknown bên ngoài | Query provider/idempotency key trước retry |

### Retry backoff

- Exponential backoff có jitter.
- Retry budget giới hạn theo operation và dependency.
- Deadline tổng của journey.
- Không retry validation/permanent error.
- Không retry mù ambiguous side effect.
- Giữ nguyên idempotency key và request identity.
- Ghi số attempt và kết quả từng attempt.

Retry ở nhiều tầng có thể nhân số request. Cần xác định tầng nào sở hữu retry và tổng retry budget của cả journey.

## 11. Database transaction không bao trùm external side effect

Một transaction trong database không tự động rollback một email đã gửi, payment provider đã charge hoặc message đã publish tới broker ngoài transaction.

Ví dụ:
1. Service gọi payment provider.
2. Provider charge thành công.
3. Service ghi payment reference vào database.
4. Database transaction rollback.
5. Hệ thống còn charge nhưng không có record nội bộ tương ứng.

Hoặc:
1. Database commit order.
2. Service crash trước khi publish event.
3. Order tồn tại nhưng downstream không biết.

### Transactional outbox

Ghi business data và outbox event trong cùng transaction:
- Business update.
- Outbox record với event ID ổn định.
- Commit.

Publisher gửi event sau commit. Nếu publish thành công nhưng process crash trước khi đánh dấu published, event có thể được gửi lại. Consumer cần inbox/deduplication.

### Saga và compensation

Với workflow nhiều service:
- Mỗi bước có state và operation ID riêng.
- Side effect có idempotency key.
- Kết quả chưa rõ được tra cứu.
- Compensation được định nghĩa cho bước có thể đảo ngược.
- Workflow có trạng thái pending/failed/compensating/compensated/completed.
- Reconciliation xử lý trường hợp compensation cũng timeout.

Không gọi compensation là rollback database. Compensation là một business action mới, có thể thất bại và cần retry/đối soát.

## 12. Durability, WAL và failover

Commit success thường được gắn với durability semantics của database. Trong nhiều hệ quản trị, write-ahead log (WAL) hoặc transaction log ghi lại thay đổi để phục hồi sau crash. Tuy nhiên, mức đảm bảo phụ thuộc:
- Synchronous/asynchronous log flush.
- Durability setting.
- Replication mode.
- Commit acknowledgement policy.
- Storage guarantees.
- Failover/promotion policy.
- Backup/snapshot consistency.
- Database version và recovery procedure.

### Local commit và replicated commit

Một database có thể xác nhận transaction sau khi log được lưu bền vững trên primary, trong khi replica chưa nhận log. Nếu primary mất ngay sau đó và replica stale được promote, transaction đã được xác nhận có thể không xuất hiện ở primary mới nếu replication mode cho phép mất dữ liệu.

Do đó cần tách:
- Commit acknowledged trên primary.
- Commit replicated tới replica.
- Commit durable theo failure model.
- Commit còn tồn tại sau failover/restore.

Không giả định “COMMIT success” đồng nghĩa “sống sót mọi loại thảm họa”. Viết durability contract theo failure domain và cấu hình replication.

## 13. Isolation level và lỗi cạnh tranh quanh commit

Isolation level quyết định cách transaction nhìn thấy dữ liệu của transaction khác và cách database xử lý xung đột. Khi retry sau deadlock hoặc serialization failure, cần đảm bảo toàn bộ transaction logic được chạy lại từ đầu theo contract, không chỉ chạy lại câu lệnh cuối.

Các vấn đề liên quan:
- Lost update.
- Write skew.
- Non-repeatable read.
- Phantom read.
- Deadlock.
- Serialization failure.
- Unique constraint race.
- Lock timeout.

### Retry transaction đúng cách

Nếu database xác định transaction đã rollback do serialization conflict:
- Rollback toàn bộ transaction.
- Bắt đầu transaction mới.
- Đọc lại state.
- Tính lại quyết định dựa trên dữ liệu mới.
- Ghi lại operation với cùng logical identity.
- Commit và xử lý acknowledgement.

Không tái sử dụng các giá trị đọc trước transaction đã rollback nếu chúng có thể đã stale. Không retry riêng một statement khi invariant phụ thuộc vào cả transaction.

## 14. Phân loại trạng thái operation sau lỗi

Một operation state machine có thể dùng:

~~~text
RECEIVED
   |
   v
IN_PROGRESS
   |
   +------> COMMITTED ------> RESPONSE_DELIVERED
   |
   +------> ROLLED_BACK ----> RETRYABLE / FAILED
   |
   +------> UNKNOWN
                |
                v
          RECONCILING
             /   \
            v     v
       COMMITTED  NOT_COMMITTED
            |         |
            v         v
        RETURN      RETRY SAME
        RESULT      OPERATION KEY
~~~

Trạng thái UNKNOWN không nên tồn tại vô hạn. Cần:
- Thời hạn reconciliation.
- Retry status lookup.
- Owner/queue cho operation unresolved.
- Alert theo oldest unresolved age.
- Quy trình xử lý thủ công nếu nguồn truth không thể xác định.
- Audit cho mọi quyết định cuối.

Nếu không thể chứng minh commit hoặc rollback, không tự chuyển thành FAILED chỉ để đóng workflow. Giữ unresolved cho tới khi có bằng chứng hoặc quyết định xử lý có thẩm quyền.

## 15. Quan sát và correlation quanh commit

Để điều tra lỗi commit, các thành phần phải dùng identity liên kết được.

### Các ID nên có

- Request ID.
- Journey/Correlation ID.
- Logical Operation ID.
- Idempotency Key.
- Database transaction ID nếu có thể truy xuất.
- Outbox/Event ID.
- External provider reference.
- Retry attempt ID.
- Experiment/Run/Fault ID.

Không dùng một request ID mới cho mỗi retry nếu muốn nhận diện cùng logical operation. Có thể có request attempt ID riêng nhưng phải giữ operation ID ổn định.

### Log timeline

Ghi các mốc:
- Request accepted.
- Transaction begin.
- Business update attempted.
- Commit request sent.
- Commit response received hoặc timeout.
- Database transaction outcome nếu có bằng chứng.
- Operation ledger state.
- HTTP/API response sent.
- Caller retry.
- Status lookup.
- Reconciliation result.

Ghi cả event time và ingestion time nếu cần phân tích delay. Không dùng timestamp wall-clock làm thứ tự tuyệt đối khi có clock skew; ưu tiên sequence/transaction metadata khi có.

### Metrics

- Commit latency.
- Commit error/timeout rate.
- Ambiguous outcome count.
- Rollback/deadlock/serialization failure rate.
- Idempotency hit/conflict count.
- Operation UNKNOWN/PENDING count và oldest age.
- Duplicate side effect count.
- Reconciliation success/failure.
- Outbox lag và oldest event age.
- Acknowledged transaction missing after recovery.
- Failover data gap theo sequence.

Không đưa operation ID hoặc idempotency key cardinality cao vào metric label. Dùng log/trace hoặc ledger lookup để điều tra chi tiết.

## 16. Ma trận fault injection quanh commit

Fault injection phải nhắm vào các ranh giới có thể thay đổi outcome.

| Kịch bản | Điểm gây lỗi | Kết quả cần xác minh |
|---|---|---|
| Crash trước BEGIN | Trước transaction | Không có business effect |
| Crash sau BEGIN, trước write | Transaction mở | Rollback/cleanup đúng |
| Crash sau write, trước COMMIT | Trước commit request | Không có partial committed state |
| Constraint failure | Trong transaction | Rollback rõ, invariant giữ |
| Deadlock | Khi lock conflict | Transaction bị abort và retry an toàn |
| Connection loss trước COMMIT | Trước gửi commit | Outcome được phân loại theo bằng chứng |
| Connection loss ngay sau gửi COMMIT | Commit đang xử lý | Client đánh dấu UNKNOWN, không retry mù |
| Database crash trước commit record | Trong commit | Recovery cho trạng thái xác định theo database semantics |
| Database crash sau durable commit, trước response | Sau commit | Operation tồn tại; retry trả kết quả cũ |
| Response packet bị drop | Sau commit acknowledgement tại server | Client outcome unknown; lookup tìm được commit |
| App crash sau COMMIT, trước HTTP response | Sau commit | Caller retry cùng key không tạo effect mới |
| Failover trong commit | Primary chuyển đổi | Đối soát acknowledged và unresolved operation |
| Read replica lag | Status lookup | Không kết luận not found từ replica stale |
| Retry đồng thời | Nhiều request cùng key | Unique key/transaction ngăn duplicate |
| External provider timeout | Sau side effect ngoài DB | Lookup provider và idempotency ngăn charge kép |
| Outbox publish rồi crash | Sau publish, trước mark | Redelivery được consumer dedup |
| Restore từ backup | Sau recovery | Operation ledger và business data nhất quán |

### Test case mẫu: commit thành công nhưng response bị mất

**ID:** DB-COMMIT-AMBIGUOUS-01

**Mục tiêu:** chứng minh client không tạo business effect trùng khi database commit thành công nhưng acknowledgement không tới client.

**Tiền điều kiện:**
- Có operation ID/idempotency key ổn định.
- Operation ledger và business update nằm trong cùng transaction.
- Có thể làm mất response sau commit.
- Có status lookup đọc từ nguồn có thẩm quyền.
- Có truy vấn business record và side effect.
- Có log correlation giữa request, transaction và operation.

**Thực hiện:**
1. Client gửi operation với idempotency key K.
2. Service bắt đầu transaction.
3. Service ghi operation ledger và business update.
4. Database commit thành công.
5. Fault controller làm mất COMMIT response hoặc HTTP response.
6. Client quan sát timeout và đánh dấu outcome UNKNOWN.
7. Client retry cùng operation với key K.
8. Service tra cứu operation ledger.
9. Service xác minh request fingerprint khớp.
10. Service trả lại kết quả đã lưu, không chạy business update lần nữa.
11. Đối soát số business effect, ledger record và transaction ID.

**Tiêu chí đạt:**
- Có đúng một business effect cho logical operation K.
- Operation ledger và business update cùng tồn tại sau commit.
- Retry cùng key trả lại cùng kết quả.
- Không có request mới với key khác được tạo tự động cho cùng logical intent.
- UNKNOWN được giải quyết bằng evidence.
- Log thể hiện commit response bị mất và retry được deduplicate.

## 17. Tiêu chí đạt/rớt

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Pre-commit failure | Transaction rollback không để lại partial business state | Dữ liệu dở dang được xem như committed |
| Post-commit failure | Commit bền vững theo contract và có thể tra cứu | Acknowledged result biến mất ngoài failure model |
| Ambiguous commit | UNKNOWN được tra cứu/reconcile trước retry effect | Timeout bị coi mặc định là rollback |
| Idempotency | Retry cùng key không tạo duplicate | Một logical operation tạo nhiều effect |
| Operation ledger | Ledger và business state nhất quán | Ledger báo committed nhưng business update thiếu |
| Status lookup | Dùng nguồn có thẩm quyền | Replica stale làm kết luận sai |
| External side effect | Có provider lookup/idempotency/compensation | Side effect trùng hoặc không truy nguyên |
| Durability | Commit survives các failure scenario trong contract | Failover mất dữ liệu đã cam kết ngoài RPO |
| Observability | Timeline và operation identity đầy đủ | Không phân biệt được commit, response và retry |
| Recovery | Unresolved operation được xử lý trong deadline | UNKNOWN tồn tại vô hạn hoặc bị đánh dấu sai |

Một test có thể đạt dù client nhận timeout nếu hệ thống giữ trạng thái UNKNOWN an toàn, tìm lại được kết quả và không tạo duplicate. Một test fail nếu API trả success nhưng dữ liệu không bền vững, hoặc retry tạo side effect thứ hai.

## 18. Những sai lầm thường gặp

**Coi timeout là rollback.** Database có thể đã commit. Đánh dấu UNKNOWN và tra cứu.

**Coi timeout là success.** Caller có thể nhận kết quả chưa được lưu. Chỉ xác nhận theo commit contract.

**Retry bằng operation ID mới.** Hệ thống xem đó là giao dịch khác và tạo duplicate. Giữ nguyên idempotency key.

**Đặt idempotency record ngoài transaction.** Marker và business update có thể lệch nhau khi crash. Gộp trong transaction khi cùng datastore.

**Lookup từ replica stale.** Có thể không thấy commit đã tồn tại. Dùng nguồn có consistency phù hợp.

**Chỉ log exception phía client.** Không biết server đã commit hay chưa. Correlate với transaction/database evidence.

**Cho rằng commit success luôn sống sót mọi failover.** Durability phụ thuộc replication và storage semantics. Test đúng failure model.

**Gọi external API trong transaction rồi mong rollback thu hồi side effect.** Database rollback không hoàn tác provider. Dùng saga/idempotency/reconciliation.

**Retry một statement sau serialization failure.** Có thể dùng state cũ. Retry toàn transaction và đọc lại.

**Đánh dấu UNKNOWN thành FAILED sau timeout dài.** Có thể operation đã commit. Cần reconciliation và audit.

**Xóa operation ledger quá sớm.** Retry/replay muộn có thể tạo effect lại. Retention theo retry horizon và business requirement.

**Không kiểm tra response loss sau commit.** Đây là cửa sổ thường tạo duplicate khi caller retry. Fault inject ngay sau commit.

## 19. Checklist thiết kế và kiểm thử

### Transaction contract

- [ ] Commit point và durability semantics được ghi rõ.
- [ ] Failure model gồm process, network, database và failover.
- [ ] Pre-commit, during-commit và post-commit failure được phân biệt.
- [ ] Database acknowledgement và caller acknowledgement được đo riêng.
- [ ] Read-after-write/status lookup có consistency phù hợp.
- [ ] Transaction isolation và retryable error được xác định.

### Idempotency và recovery

- [ ] Logical operation có ID ổn định.
- [ ] Request fingerprint phát hiện key bị tái sử dụng với payload khác.
- [ ] Operation ledger có unique constraint theo scope.
- [ ] Ledger và business update cùng transaction khi có thể.
- [ ] UNKNOWN/PENDING có reconciliation policy và deadline.
- [ ] Retry dùng cùng idempotency key.
- [ ] External side effect có idempotency/status lookup/compensation.
- [ ] Outbox/inbox bảo vệ publish và consume.
- [ ] Retention bao phủ retry, replay và audit horizon.

### Fault injection và evidence

- [ ] Crash trước write và trước commit.
- [ ] Connection loss ngay sau khi gửi COMMIT.
- [ ] Database crash trước/sau durable commit.
- [ ] Commit response và HTTP response bị mất.
- [ ] Failover xảy ra khi transaction đang xử lý.
- [ ] Retry đồng thời cùng idempotency key.
- [ ] Replica lag và status lookup được thử.
- [ ] External provider timeout sau side effect được thử.
- [ ] Transaction/operation ID liên kết được log, ledger và business record.
- [ ] Missing, duplicate, committed, rolled back và unresolved được đối soát.
- [ ] RPO/durability được xác minh theo failure model đã cam kết.

Lỗi trước commit, sau commit và phản hồi commit không rõ là ba tình huống khác nhau, dù phía caller đôi khi chỉ nhìn thấy một timeout hoặc connection reset. Khi transaction outcome được phân loại bằng bằng chứng, logical operation có identity ổn định, idempotency record được bảo vệ cùng business update, status lookup dùng nguồn có thẩm quyền và unresolved operation được reconciliation, hệ thống có thể retry an toàn mà không biến lỗi truyền thông thành mất hoặc nhân đôi dữ liệu.
