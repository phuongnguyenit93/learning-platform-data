# Thiết kế lỗi đầu vào, lỗi nghiệp vụ và lỗi dependency

Trong **VALIDATION_TESTING_TEST_DESIGN**, test thành công không chỉ là kiểm tra đường chạy thuận lợi. Một hệ thống cần từ chối dữ liệu không hợp lệ, bảo vệ quy tắc nghiệp vụ và xử lý lỗi từ dependency mà không làm hỏng trạng thái. Nếu mọi lỗi đều trở thành một thông báo chung, nhóm khó biết nên sửa request, thay đổi trạng thái, retry hay điều tra hạ tầng.

Lỗi đầu vào thường có thể được sửa bằng cách gửi request hợp lệ. Lỗi nghiệp vụ là kết quả của một thao tác không được phép trong trạng thái hiện tại. Lỗi dependency phát sinh khi một hệ thống bên ngoài hoặc hạ tầng không thể đáp ứng. Ba nhóm này có cách phản hồi, khả năng retry và kỳ vọng về side effect khác nhau.

Bài học này hướng dẫn chuyển các loại lỗi thành test case có trạng thái ban đầu, điều kiện kích hoạt, expected error, trạng thái dữ liệu sau lỗi và tác dụng phụ được phép. Nội dung gồm phân loại lỗi, error contract, mapping exception, retryability, timeout, circuit breaker, fault injection, lỗi một phần, compensation và kiểm thử phục hồi.

## 1. Phân biệt ba nhóm lỗi chính

| Nhóm lỗi | Nguồn phát sinh | Ví dụ | Hành động thường phù hợp |
|---|---|---|---|
| Lỗi đầu vào (input/validation) | Request hoặc dữ liệu không thỏa schema/miền hợp lệ | Thiếu trường bắt buộc, sai kiểu, số lượng âm | Từ chối và chỉ rõ trường/quy tắc |
| Lỗi nghiệp vụ (business/domain) | Request hợp lệ về cấu trúc nhưng thao tác không được phép | Hủy đơn đã giao, vượt hạn mức | Từ chối theo quy tắc nghiệp vụ |
| Lỗi dependency | Dịch vụ/hạ tầng mà hệ thống phụ thuộc gặp sự cố | Database unavailable, provider timeout | Retry có điều kiện, fallback, circuit breaker hoặc báo lỗi tạm thời |

Phân loại theo nguyên nhân giúp xác định:
- Có nên yêu cầu client sửa request không?
- Retry có thể làm kết quả khác đi không?
- Hệ thống đã thực hiện side effect nào chưa?
- Có cần rollback hoặc compensation không?
- Lỗi nên được trả cho người dùng, giữ trong hàng đợi hay chuyển cho vận hành?

Không nên phân loại chỉ dựa vào exception class. Một lỗi database có thể là duplicate key do dữ liệu nghiệp vụ, lỗi kết nối tạm thời hoặc schema sai. Test cần kiểm tra cách adapter và service diễn giải nguyên nhân.

## 2. Tách lỗi cú pháp, schema và ngữ nghĩa đầu vào

Lỗi đầu vào có nhiều lớp:

1. **Cú pháp:** body không parse được, JSON sai cấu trúc, ngày không đúng định dạng.
2. **Schema:** thiếu trường, sai kiểu, enum không được hỗ trợ, trường thừa bị cấm.
3. **Miền giá trị:** số lượng âm, chuỗi quá dài, ngày nằm ngoài giới hạn.
4. **Quan hệ giữa trường:** start time không trước end time, currency không tương thích với amount.
5. **Ngữ nghĩa theo ngữ cảnh:** product ID không thuộc tenant hiện tại, địa chỉ giao hàng không dùng được cho phương thức đã chọn.

Test nên xác định lớp nào chịu trách nhiệm. Parser có thể từ chối JSON sai cú pháp trước khi validator chạy. Domain validator có thể kiểm tra quy tắc phụ thuộc nhiều trường. Authorization có thể kiểm tra quyền truy cập resource. Không gộp mọi trường hợp thành “invalid request” nếu client cần biết cách khắc phục khác nhau.

### Ma trận đầu vào minh họa

| Input | Lớp lỗi | Expected |
|---|---|---|
| Body không phải JSON hợp lệ | Cú pháp | Từ chối parse; không gọi service nghiệp vụ |
| Thiếu customerId | Schema | Lỗi trường bắt buộc |
| quantity là chuỗi thay vì số | Schema/type | Lỗi kiểu dữ liệu |
| quantity = -1 | Miền giá trị | Lỗi giới hạn |
| startAt >= endAt | Quan hệ trường | Lỗi quy tắc khoảng thời gian |
| product không thuộc tenant | Ngữ nghĩa/quyền | Từ chối theo chính sách bảo mật và nghiệp vụ |

Đối với mỗi trường, áp dụng phân lớp tương đương và giá trị biên: rỗng, thiếu, null, giá trị thấp nhất, ngay dưới biên, đúng biên, ngay trên biên, giá trị tối đa và định dạng bất thường.

## 3. Phân biệt input validation với business rule rejection

Request có thể hoàn toàn hợp lệ về cấu trúc nhưng thao tác vẫn không được phép.

Ví dụ:
- Request hủy đơn có order ID hợp lệ, nhưng đơn đã giao.
- Request rút tiền có amount dương, nhưng số dư khả dụng không đủ.
- Request đặt hàng có product hợp lệ, nhưng sản phẩm đã ngừng bán.
- Request đổi mật khẩu đúng schema, nhưng mật khẩu hiện tại không đúng.

Đây là kết quả nghiệp vụ, không nhất thiết là lỗi kỹ thuật. Test cần xác minh:
- Mã lỗi nghiệp vụ ổn định.
- Thông tin giải thích đủ để client quyết định bước tiếp theo.
- Trạng thái dữ liệu không bị thay đổi ngoài chính sách.
- Không phát side effect trái phép.
- Request tương tự có thể thành công khi điều kiện nghiệp vụ thay đổi.

Ví dụ, khi số dư không đủ, test không chỉ assert lỗi INSUFFICIENT_FUNDS mà còn đọc lại số dư và lịch sử giao dịch để xác minh không có khoản ghi nợ một phần.

## 4. Lỗi dependency không đồng nghĩa với lỗi nghiệp vụ

Dependency failure xuất hiện khi hệ thống không thể hoàn tất một bước vì thành phần khác không phản hồi hoặc trả kết quả lỗi. Ví dụ:
- Database mất kết nối.
- Payment provider trả 503 hoặc timeout.
- Identity provider không sẵn sàng.
- Object storage từ chối kết nối.
- Message broker không nhận publish.
- DNS hoặc TLS handshake thất bại.

Một dependency error không chứng minh thao tác nghiệp vụ đã thất bại hoàn toàn. Timeout khi gọi payment provider có thể xảy ra sau khi provider đã capture tiền nhưng response không quay về. Khi đó, retry mù quáng có thể tạo charge thứ hai.

Test phải phân biệt:
- Chắc chắn chưa gửi request.
- Request chưa tới dependency.
- Dependency đã nhận nhưng chưa xử lý.
- Dependency đã xử lý nhưng response bị mất.
- Dependency trả kết quả từ chối rõ ràng.

Đây là những trạng thái khác nhau và có expected recovery khác nhau.

## 5. Thiết kế error contract ổn định

Error contract mô tả cách hệ thống biểu diễn lỗi cho caller. Một contract tốt thường có:

- Mã lỗi ổn định, không phụ thuộc exception class nội bộ.
- Loại lỗi hoặc nhóm lỗi.
- Thông điệp an toàn, dễ hiểu.
- Trường hoặc resource liên quan nếu có.
- Correlation/request ID để truy vết.
- Retryable flag hoặc hướng dẫn retry nếu phù hợp.
- Chi tiết validation có cấu trúc.

Ví dụ response:

~~~json
{
  "error": {
    "code": "ORDER_CANNOT_BE_CANCELLED",
    "category": "BUSINESS_RULE",
    "message": "Đơn hàng đã giao nên không thể hủy.",
    "requestId": "req-7f21",
    "retryable": false
  }
}
~~~

Đây là ví dụ minh họa. Tên field và format phải theo API contract thực tế.

Test nên assert mã lỗi, category, field path và các thuộc tính được cam kết. Tránh assert toàn bộ câu chữ nếu thông điệp có thể được chỉnh sửa hoặc bản địa hóa. Không đưa stack trace, SQL, hostname nội bộ, token hay dữ liệu nhạy cảm vào response công khai.

## 6. Mapping exception ở đúng ranh giới

Exception nội bộ nên được chuyển thành kết quả phù hợp tại ranh giới của ứng dụng:

~~~text
HTTP/controller boundary:
  request parse error       -> input error response
  domain rule violation     -> business error response
  dependency unavailable    -> temporary service error response
  unexpected defect         -> generic internal error response

Message consumer boundary:
  invalid permanent event   -> reject or DLQ
  transient dependency      -> retry/NACK
  duplicate already applied -> acknowledge as duplicate
  unexpected defect         -> bounded retry, then quarantine/DLQ
~~~

HTTP status như 400, 409, 422, 502, 503 hoặc 504 chỉ là ví dụ phổ biến; chọn status theo contract và semantics của API. Test cần kiểm tra mapping thực tế của hệ thống, không áp đặt một bảng status chung cho mọi ứng dụng.

Ở message consumer, không có HTTP response cho caller. Kết quả có thể là ACK, NACK, retry, buffer hoặc DLQ. Cần test từng nhánh này riêng.

## 7. Kiểm tra không rò rỉ thông tin nội bộ

Khi lỗi xảy ra, hệ thống cần cung cấp đủ thông tin để người gọi xử lý nhưng không tiết lộ nội dung nhạy cảm.

Test response/log nên kiểm tra:
- Không có stack trace công khai.
- Không có câu SQL hoặc connection string.
- Không có access token, secret hoặc password.
- Không lộ dữ liệu cá nhân không cần thiết.
- Có request ID hoặc correlation ID.
- Log nội bộ có error category và nguyên nhân kỹ thuật đủ để điều tra.
- Log không ghi toàn bộ payload nhạy cảm nếu không có cơ sở.

Không assert rằng response không chứa mọi từ khóa kỹ thuật một cách máy móc. Xác định rõ những trường nhạy cảm và những thông tin được phép công khai.

## 8. Phân loại lỗi theo khả năng retry

Không phải lỗi nào cũng nên retry.

| Loại | Ví dụ | Retry mặc định |
|---|---|---|
| Input invalid | Sai schema, amount âm | Không |
| Business rejection | Không đủ tồn kho, đơn đã hủy | Không, trừ khi điều kiện thay đổi và client tạo thao tác mới |
| Dependency transient | Connection reset, 503, deadlock | Có thể, có giới hạn |
| Dependency permanent | Credential sai, endpoint không tồn tại | Không lặp vô hạn |
| Outcome unknown | Timeout sau khi gửi payment request | Cần tra cứu/idempotency trước khi retry |
| Internal defect | Null dereference, invariant code bị phá | Không retry vô hạn; ghi nhận và điều tra |

Retryability phụ thuộc cả nguyên nhân lẫn thời điểm thất bại. Ví dụ timeout trước khi gửi request có thể an toàn để retry. Timeout sau khi provider đã nhận request có thể cần query status hoặc dùng idempotency key.

Test nên xác minh cả quyết định retry và số lần tác dụng phụ. Không chỉ assert một exception được ném.

## 9. Kiểm thử retry với giới hạn và backoff

Retry policy cần nêu:
- Danh sách lỗi được retry.
- Số lần tối đa.
- Khoảng chờ giữa các lần thử.
- Backoff cố định hay exponential.
- Jitter có được dùng không.
- Tổng thời gian tối đa.
- Hành vi sau lần cuối.

Ví dụ pseudocode:

~~~text
attempt request
if transient failure and attempts remain:
  schedule retry using backoff
else:
  return final failure or move message to DLQ
~~~

Test cần bao gồm:
- Lần đầu lỗi, lần hai thành công.
- Tất cả lần thử đều lỗi.
- Lỗi permanent ngay lần đầu.
- Hết retry budget.
- Cancellation xảy ra trong lúc chờ retry.
- Nhiều request cùng lỗi không tạo retry storm.

Dùng fake clock hoặc scheduler để kiểm tra thời điểm retry mà không chờ thật. Assert số lần gọi, khoảng thời gian được lên lịch và trạng thái cuối.

## 10. Timeout và kết quả không xác định

Timeout chỉ cho biết caller không nhận được response trong thời hạn. Nó không tự chứng minh dependency chưa thực hiện thao tác.

Với thao tác đọc, retry thường ít rủi ro hơn nếu request không có side effect. Với thao tác ghi hoặc thanh toán, cần xác định:
- Request có thể đã tới server không?
- Provider có thể đã commit không?
- Có idempotency key không?
- Có endpoint tra cứu trạng thái không?
- Có quy trình reconciliation không?

### Ma trận timeout

| Điểm timeout | Điều có thể đã xảy ra | Cách test |
|---|---|---|
| Trước khi gửi | Dependency chưa nhận request | Retry theo policy |
| Trong lúc gửi, chưa rõ server nhận chưa | Outcome unknown | Dùng key ổn định hoặc tra cứu |
| Server đã commit, response bị mất | Side effect đã xảy ra | Retry không được tạo thao tác thứ hai |
| Client nhận response sau deadline | Caller đã timeout | Xử lý late response theo contract |

Test phải mô phỏng các điểm lỗi này riêng biệt. Một mock chỉ ném TimeoutException không đủ nếu không cho biết request đã được provider nhận hay chưa.

## 11. Idempotency khi retry thao tác ghi

Idempotency giúp cùng một thao tác logic có thể được gửi lại mà không tạo hiệu ứng nghiệp vụ lặp. Cơ chế thường dùng:
- Idempotency key ổn định theo thao tác.
- Unique constraint trên key trong phạm vi xác định.
- Lưu request fingerprint hoặc payload hash.
- Lưu trạng thái và kết quả của thao tác.
- Trả lại kết quả cũ khi cùng key và payload được gửi lại.
- Từ chối conflict khi cùng key nhưng payload khác.

Test:
1. Gửi request với key K và payload P.
2. Giả lập timeout sau khi provider đã xử lý.
3. Gửi lại key K và payload P.
4. Xác minh chỉ một giao dịch được tạo và cùng kết quả được trả về.
5. Gửi key K với payload P2.
6. Xác minh conflict được trả về theo contract và dữ liệu cũ không bị ghi đè.

Idempotency key cần được giữ ổn định qua retry. Sinh key mới cho mỗi lần thử sẽ làm mất tác dụng chống lặp.

## 12. Circuit breaker và trạng thái mở/đóng

Circuit breaker ngăn hệ thống tiếp tục gọi dependency đang lỗi liên tục. Một mô hình phổ biến có ba trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure threshold reached
    Open --> HalfOpen: recovery timeout elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
~~~

- **Closed:** request được phép đi qua; failure được ghi nhận.
- **Open:** request bị chặn nhanh trong thời gian cooldown.
- **Half-open:** cho phép một số probe để đánh giá dependency đã phục hồi chưa.

Test cần kiểm tra:
- Dưới ngưỡng lỗi, breaker vẫn đóng.
- Đạt ngưỡng, breaker mở theo cấu hình.
- Khi mở, dependency không bị gọi thêm.
- Trước cooldown, probe không được phép nếu contract quy định.
- Hết cooldown, probe được phép.
- Probe thành công đóng breaker.
- Probe thất bại mở lại breaker.
- Một số request đồng thời không vượt số probe cho phép.

Không dùng sleep thật để chờ cooldown. Inject clock hoặc scheduler và kiểm tra transition theo thời gian ảo.

## 13. Bulkhead và giới hạn tài nguyên

Bulkhead cô lập tài nguyên để một dependency chậm không chiếm hết thread, connection hoặc queue của toàn hệ thống.

Test có thể kiểm tra:
- Số request đồng thời tới dependency không vượt giới hạn.
- Khi pool đầy, request mới được reject hoặc queue theo policy.
- Dependency A bị treo không làm dependency B ngừng phục vụ.
- Resource được giải phóng sau timeout/cancellation.
- Một lỗi không làm rò connection hoặc semaphore permit.

Khi test concurrency, dùng latch/barrier để giữ các request đang chạy và quan sát giới hạn. Không dựa vào thời gian chờ tùy ý.

## 14. Fallback và degraded mode

Fallback cung cấp hành vi thay thế khi dependency lỗi, ví dụ:
- Trả dữ liệu cache cũ.
- Dùng kết quả đã tính gần nhất.
- Cho phép thao tác ở chế độ chỉ đọc.
- Ghi yêu cầu vào hàng đợi để xử lý sau.
- Trả trạng thái “đang xử lý” thay vì giả vờ thành công.

Test cần xác minh:
- Fallback chỉ được dùng cho lỗi đã định nghĩa.
- Dữ liệu cũ được đánh dấu stale nếu cần.
- Không trả kết quả giả như dữ liệu mới nhất.
- Side effect không được bỏ qua âm thầm.
- Khi dependency phục hồi, hệ thống đồng bộ dữ liệu tồn đọng đúng cách.

Không nên fallback cho mọi lỗi. Ví dụ, lỗi authorization hoặc validation không nên được che bằng cache thành công.

## 15. Kiểm tra lỗi một phần (partial failure)

Một workflow có thể hoàn thành một số bước rồi thất bại ở bước sau.

Ví dụ tạo đơn:
1. Lưu Order.
2. Giữ tồn kho.
3. Tạo Payment Intent.
4. Phát OrderCreated event.

Nếu bước 3 lỗi sau khi đã giữ hàng, hệ thống cần rollback hoặc giải phóng reservation theo contract. Nếu bước 4 lỗi sau khi database đã commit, outbox có thể bảo đảm event được gửi lại.

Test cần xác định:
- Những bước nào đã commit.
- Những side effect nào đã xảy ra.
- Bước nào thất bại.
- Có thể retry nguyên workflow hay chỉ bước lỗi.
- Cần compensation nào.
- Trạng thái workflow cuối cùng là gì.

Không chỉ assert API trả lỗi. Đọc lại Order, Reservation, PaymentIntent và Outbox để xác minh không có trạng thái nửa vời trái hợp đồng.

## 16. Transaction rollback và compensation khác nhau

Rollback hoàn tác các thay đổi trong cùng transaction database. Compensation là một thao tác nghiệp vụ mới nhằm bù lại một side effect đã xảy ra ở hệ thống khác.

Ví dụ:
- Database transaction ghi order và order line thất bại giữa chừng: rollback có thể xóa toàn bộ thay đổi chưa commit.
- Payment provider đã capture tiền, sau đó dịch vụ kho báo hết hàng: không thể rollback transaction của provider từ database local; cần refund/void theo quy trình.

Test phải phân biệt:
- Atomic rollback trong một transaction.
- Compensation qua nhiều service.
- Compensation thất bại và cần retry/reconciliation.

Không gọi compensation là rollback nếu side effect bên ngoài đã được commit.

## 17. Saga và kiểm thử compensation

Saga chia workflow phân tán thành các bước có hành động bù tương ứng.

Ví dụ:

~~~text
CreateOrder
  -> ReserveInventory
  -> AuthorizePayment
  -> ConfirmOrder

Nếu AuthorizePayment thất bại:
  -> ReleaseInventory
  -> MarkOrderPaymentFailed
~~~

Test saga nên bao gồm:
- Tất cả bước thành công.
- Mỗi bước thất bại riêng.
- Timeout với outcome unknown.
- Compensation thành công.
- Compensation thất bại tạm thời rồi retry thành công.
- Compensation thất bại vĩnh viễn và chuyển trạng thái cần điều tra.
- Message đến trùng trong lúc saga đang chạy.
- Saga restart từ checkpoint.

Assertion cần kiểm tra trạng thái saga, các step đã hoàn tất, compensation đã chạy, số lần side effect và trạng thái cuối của từng aggregate. Một saga có thể kết thúc ở trạng thái NEEDS_RECONCILIATION; test không nên giả định mọi lỗi đều có thể tự phục hồi ngay.

## 18. Thiết kế fault injection

Fault injection chủ động tạo lỗi tại một ranh giới để kiểm tra phản ứng của hệ thống. Có thể tiêm:
- Connection refused.
- Connection reset.
- Timeout trước/sau khi server commit.
- HTTP 429/500/502/503/504.
- Database deadlock hoặc serialization conflict.
- Disk full hoặc object storage unavailable.
- Broker publish failure.
- Message malformed.
- Dependency trả response thiếu hoặc sai schema.

Mỗi fault cần xác định chính xác vị trí và thời điểm. Ví dụ “payment timeout” quá mơ hồ; cần phân biệt timeout trước khi provider nhận request với response bị mất sau capture.

### Ma trận fault injection

| Fault | Điểm tiêm | Expected |
|---|---|---|
| Connection refused | Trước request | Retry có giới hạn hoặc trả unavailable |
| 503 | Provider đã phản hồi lỗi tạm thời | Retry theo policy |
| 401/credential invalid | Provider trả lỗi xác thực | Không retry vô hạn; báo cấu hình |
| Timeout sau commit | Response bị mất | Tra cứu/idempotency; không charge lần hai |
| DB deadlock | Transaction | Retry transaction theo policy |
| Invalid response schema | Adapter nhận response | Không coi là thành công; phân loại lỗi |
| Broker unavailable | Publish event | Outbox giữ event để gửi lại nếu thiết kế hỗ trợ |

## 19. Kiểm tra database deadlock và serialization failure

Deadlock và serialization conflict thường là lỗi tạm thời có thể retry toàn transaction. Tuy nhiên, retry cần giới hạn và không được lặp side effect ngoài database.

Test cần:
- Tạo hai transaction truy cập tài nguyên theo thứ tự gây xung đột có kiểm soát.
- Xác minh một transaction bị abort theo engine/policy.
- Retry transaction thất bại với dữ liệu mới nhất.
- Kiểm tra invariant sau khi cả hai workflow kết thúc.
- Xác minh external call không bị lặp ngoài ý muốn.

Không dựa vào may rủi của scheduler. Dùng hai connection độc lập và barrier để tạo điểm cạnh tranh xác định. Ghi rõ database engine và isolation level vì semantics có thể khác nhau.

## 20. Kiểm thử lỗi dependency với response không hợp lệ

Dependency có thể phản hồi HTTP 200 nhưng payload sai schema, thiếu field hoặc chứa giá trị không hợp lệ. Đây vẫn là lỗi tích hợp.

Ví dụ payment provider trả:
- Thiếu transaction ID.
- Amount hoặc currency không khớp request.
- Status không nằm trong enum được hỗ trợ.
- Response chứa payment ID của giao dịch khác.
- Body không parse được.

Test adapter nên xác minh:
- Response không hợp lệ không được coi là success.
- Không ghi trạng thái PAID khi chưa có bằng chứng hợp lệ.
- Lỗi được phân loại thành integration/protocol error.
- Có correlation ID để điều tra.
- Retry chỉ xảy ra nếu contract cho phép; lỗi schema thường không tự hết.

## 21. Kiểm thử cancellation và timeout propagation

Khi caller hủy request hoặc deadline hết hạn, hệ thống cần truyền cancellation tới các công việc có thể dừng. Nếu không, tác vụ nền có thể tiếp tục chạy và tạo side effect sau khi caller đã nhận timeout.

Test:
- Caller hủy trước khi dependency được gọi.
- Hủy trong lúc request đang chờ.
- Dependency bỏ qua cancellation và trả kết quả muộn.
- Worker tiếp tục sau timeout.
- Cleanup resource sau cancellation.

Expected phải chỉ rõ thao tác có được phép hoàn tất sau cancellation không. Với payment hoặc ghi dữ liệu, hủy phía client không có nghĩa giao dịch phía server đã bị hủy. Cần query trạng thái hoặc idempotency nếu outcome không rõ.

## 22. Kiểm tra lỗi ở message consumer

Consumer thường cần phân loại lỗi để quyết định ACK, retry hoặc DLQ:

| Lỗi | Hành vi thường gặp |
|---|---|
| Payload không parse được | Reject/DLQ |
| Event schema không hỗ trợ | DLQ hoặc quarantine |
| Business rule từ chối | ACK sau khi ghi nhận kết quả nếu không cần retry |
| Dependency tạm thời | NACK/retry |
| Duplicate đã xử lý | ACK như duplicate |
| Sequence gap | Buffer/retry/recovery theo policy |
| Bug không dự kiến | Bounded retry rồi quarantine/DLQ và alert |

Test phải kiểm tra message có bị ACK quá sớm không. Nếu consumer ACK một event trước khi lưu kết quả hoặc ghi dấu vết xử lý, message có thể mất khi process crash.

Với lỗi business rejection, quyết định ACK hay DLQ tùy mục đích: nếu từ chối là kết quả nghiệp vụ bình thường, DLQ có thể gây nhiễu. Nếu event bất hợp lệ cần điều tra, quarantine phù hợp hơn.

## 23. Kiểm tra trạng thái sau lỗi và side effect

Mỗi test lỗi nên có ba lớp assertion:

1. **Error assertion:** mã lỗi, category, retryability và metadata.
2. **State assertion:** bản ghi, aggregate, transaction hoặc workflow sau lỗi.
3. **Side-effect assertion:** email, charge, event, reservation, file hoặc request ngoài đã xảy ra bao nhiêu lần.

Ví dụ khi payment provider timeout sau khi đã capture:
- Error: outcome unknown hoặc pending reconciliation, không trả success giả.
- State: payment intent được đánh dấu UNKNOWN/PENDING_CONFIRMATION theo contract.
- Side effect: chỉ một idempotency key/charge; không tạo payment thứ hai.

Nếu chỉ assert timeout exception, test có thể bỏ qua trường hợp tiền đã bị trừ hai lần.

## 24. Dùng test double và dependency thật đúng chỗ

Unit test có thể dùng stub để trả lỗi đã định trước:
- PaymentGatewayStub trả 503.
- InventoryStub trả timeout.
- ClockStub điều khiển deadline.

Nhưng cần integration test cho các semantics thật:
- HTTP client timeout/cancellation.
- Database transaction và deadlock.
- Broker ACK/NACK và redelivery.
- Circuit breaker integration.
- Outbox publisher.

Không mock mọi lớp rồi kết luận hệ thống đã phục hồi. Test double chỉ mô phỏng hành vi được định nghĩa; nó không chứng minh adapter, transaction hoặc broker thật hoạt động đúng.

Khi dùng fake dependency, ghi rõ giới hạn và bổ sung test ở ranh giới mà fake không bao phủ.

## 25. Xây dựng test case Given–When–Then

Mẫu test cho lỗi cần có:

- Given: dữ liệu, trạng thái, dependency và cấu hình ban đầu.
- When: thao tác và điểm fault được tiêm.
- Then: error contract, state cuối, side effect và recovery.

Ví dụ:

~~~text
Test ID: PAY-DEP-TIMEOUT-004

Given:
  Order is PENDING_PAYMENT.
  Payment provider accepts the request and commits capture.
  The response is lost before reaching the application.

When:
  The application reaches its request timeout.
  The client retries with the same idempotency key.

Then:
  Only one provider capture exists.
  The application resolves the existing payment result.
  The order is not charged twice.
  The request has a traceable correlation ID.
~~~

Ví dụ này kiểm tra outcome unknown. Nó khác với test provider từ chối payment rõ ràng.

## 26. Ma trận test tổng hợp cho Order workflow

Giả sử workflow tạo đơn gồm validate request, kiểm tra tồn kho, lưu order, gọi payment provider và phát event.

| ID | Điều kiện | Expected error/result | State/side effect cần kiểm tra |
|---|---|---|---|
| E1 | Thiếu customer ID | INPUT_REQUIRED_FIELD | Không tạo order |
| E2 | Quantity âm | INPUT_OUT_OF_RANGE | Không giữ tồn kho |
| E3 | Đơn đã giao nhưng yêu cầu hủy | ORDER_CANNOT_BE_CANCELLED | Trạng thái giữ nguyên |
| E4 | Không đủ tồn kho | INSUFFICIENT_STOCK | Không tạo reservation |
| E5 | Database unavailable trước commit | DEPENDENCY_UNAVAILABLE | Không có order commit một phần |
| E6 | Payment provider trả declined | PAYMENT_DECLINED | Order không thành PAID |
| E7 | Payment timeout sau capture | PAYMENT_OUTCOME_UNKNOWN | Retry không charge lần hai |
| E8 | Publish broker thất bại sau commit | EVENT_PUBLISH_PENDING | Outbox còn event để gửi lại |
| E9 | Notification provider 503 | NOTIFICATION_TEMPORARILY_UNAVAILABLE | Retry theo policy, không lặp order |
| E10 | Bug không dự kiến trong consumer | INTERNAL_PROCESSING_ERROR | Retry giới hạn rồi DLQ/alert |

Mã lỗi trong bảng là ví dụ. Thay bằng contract của hệ thống và chỉ rõ HTTP status hoặc ACK/NACK ở đúng ranh giới.

## 27. Kiểm thử recovery sau khi dependency phục hồi

Test recovery không dừng ở thời điểm lỗi. Cần chứng minh hệ thống trở lại trạng thái hoạt động sau khi dependency phục hồi.

Ví dụ:
1. Provider unavailable.
2. Request được giữ hoặc trả lỗi tạm thời theo contract.
3. Provider phục hồi.
4. Retry hoặc worker tiếp tục xử lý.
5. Trạng thái cuối được cập nhật.
6. Không tạo duplicate side effect.
7. Backlog được xử lý và không bỏ sót request.

Test nên xác minh:
- Circuit breaker chuyển half-open/closed đúng.
- Retry queue được giải phóng.
- Outbox/DLQ được xử lý theo quy trình.
- Không có request cũ làm ghi đè trạng thái mới.
- Idempotency vẫn đúng sau restart.

Phục hồi cần kiểm tra cả tính đúng đắn lẫn khả năng quan sát: operator có biết backlog, lỗi và trạng thái cần can thiệp hay không.

## 28. Kiểm tra fallback không che lỗi

Fallback có thể làm service tiếp tục hoạt động nhưng cũng có thể che mất lỗi nghiêm trọng nếu dùng sai.

Test nên xác minh:
- Fallback chỉ kích hoạt với dependency failure đã cho phép.
- Validation/business rejection không kích hoạt fallback.
- Dữ liệu cache được đánh dấu thời điểm cập nhật.
- Fallback không trả thông tin nhạy cảm hoặc sai tenant.
- Tác vụ ghi không bị báo thành công khi chỉ lưu vào cache.
- Khi dependency phục hồi, dữ liệu được đồng bộ hoặc reconciliation.

Ví dụ, cache tồn kho cũ có thể dùng cho hiển thị, nhưng không nên là bằng chứng cuối cùng để xác nhận giữ hàng nếu yêu cầu cần số lượng chính xác.

## 29. Test dữ liệu lỗi và error precedence

Một request có thể đồng thời vi phạm nhiều quy tắc. Hợp đồng cần xác định:
- Trả lỗi đầu tiên theo thứ tự validation?
- Trả danh sách tất cả lỗi độc lập?
- Quy tắc bảo mật có ưu tiên che thông tin resource không tồn tại?
- Có dừng sớm khi parse thất bại không?

Ví dụ, request vừa thiếu customer ID vừa có amount âm. Nếu API trả nhiều validation errors, test kiểm tra cả hai field. Nếu contract dừng ở lỗi parse đầu tiên, test kiểm tra không gọi domain service.

Không phụ thuộc thứ tự lỗi nếu contract không bảo đảm thứ tự đó. Assert tập mã lỗi hoặc tập field lỗi khi thứ tự không có ý nghĩa.

## 30. Kiểm tra error mapping không làm mất nguyên nhân

Khi adapter chuyển lỗi provider thành lỗi nội bộ, cần giữ đủ thông tin phục vụ xử lý:
- Error category.
- Provider code nếu được phép lưu.
- Retryability.
- Request/correlation ID.
- Dependency name hoặc operation.
- Outcome known/unknown.

Không expose chi tiết nội bộ cho caller. Có thể lưu nguyên nhân kỹ thuật trong log có kiểm soát và trả error code ổn định bên ngoài.

Test nên xác minh:
- Lỗi provider declined không bị map thành dependency unavailable.
- Timeout không bị map thành business rejection.
- Credential error không bị retry như lỗi mạng.
- Database duplicate key được map thành conflict hoặc domain result phù hợp.
- Unknown exception được map thành lỗi chung an toàn và có trace.

## 31. Test logging, metric và trace cho lỗi

Một hệ thống có thể trả đúng error response nhưng không có khả năng điều tra. Với các lỗi quan trọng, kiểm tra:
- Request ID/correlation ID đi qua các service.
- Dependency operation được ghi nhận.
- Retry attempt và final outcome có metric.
- Circuit breaker state transition có metric.
- DLQ count và backlog có thể quan sát.
- Log có error category và stack trace nội bộ phù hợp.
- Không ghi secret hoặc payload nhạy cảm.

Không kiểm tra log bằng cách so khớp toàn bộ câu chữ dễ thay đổi. Ưu tiên structured fields hoặc test recorder.

## 32. Tránh các anti-pattern khi test lỗi

1. **Mọi exception đều trả 500.** Caller không phân biệt được lỗi request, nghiệp vụ và dependency.
2. **Retry mọi lỗi.** Request sai hoặc credential sai bị lặp vô ích.
3. **Retry thao tác ghi với key mới.** Có thể tạo side effect trùng.
4. **Coi timeout là thất bại chắc chắn.** Provider có thể đã commit.
5. **Chỉ assert exception.** Không phát hiện dữ liệu đã commit một phần.
6. **Mock mọi dependency.** Không kiểm tra adapter, transaction hoặc broker thật.
7. **Dùng sleep để test retry/circuit breaker.** Test flaky và chậm.
8. **Không giới hạn retry.** Có thể tạo retry storm.
9. **Fallback cho cả lỗi authorization.** Có thể vượt kiểm soát truy cập.
10. **Không kiểm tra compensation.** Side effect đã xảy ra không được bù.
11. **DLQ không giữ metadata.** Không thể điều tra hoặc replay.
12. **Response chứa stack trace/secret.** Lộ thông tin nội bộ.
13. **Map mọi provider error thành một mã.** Mất khả năng phân loại và xử lý.
14. **Không test dependency phục hồi.** Hệ thống có thể mắc kẹt sau outage.
15. **Test không kiểm tra side effect.** Email, charge hoặc event có thể bị lặp.

## 33. Checklist thiết kế test cho lỗi và phục hồi

- [ ] Phân biệt lỗi cú pháp, schema, miền giá trị và ngữ nghĩa.
- [ ] Phân biệt input validation với business rule rejection.
- [ ] Phân loại dependency failure thành transient, permanent và outcome unknown.
- [ ] Error contract có mã ổn định, category và metadata phù hợp.
- [ ] Exception được map tại đúng boundary.
- [ ] Response không lộ stack trace, secret hoặc dữ liệu nhạy cảm.
- [ ] Retryability và retry budget được xác định.
- [ ] Backoff, jitter và timeout được test bằng virtual time.
- [ ] Timeout sau side effect có idempotency hoặc reconciliation.
- [ ] Circuit breaker transition và probe được kiểm tra.
- [ ] Bulkhead giới hạn tài nguyên và giải phóng sau lỗi.
- [ ] Fallback chỉ áp dụng cho trường hợp được phép.
- [ ] Partial failure được kiểm tra tại từng điểm commit/side effect.
- [ ] Rollback được phân biệt với compensation.
- [ ] Saga compensation và recovery sau restart được kiểm tra.
- [ ] Consumer phân loại ACK, retry, buffer và DLQ.
- [ ] State sau lỗi được đọc lại bằng điểm quan sát phù hợp.
- [ ] Side effect được đếm và không bị lặp ngoài contract.
- [ ] Dependency phục hồi và backlog được xử lý đúng.
- [ ] Log/metric/trace đủ để điều tra nhưng không lộ secret.

## 34. Bài tập áp dụng

Một dịch vụ đặt vé thực hiện các bước:
1. Kiểm tra request và thông tin hành khách.
2. Kiểm tra chỗ còn trống.
3. Giữ chỗ trong thời gian giới hạn.
4. Gọi payment provider.
5. Xác nhận vé và phát TicketIssued event.
6. Gửi email xác nhận.

Hãy thiết kế test cho các tình huống:

- Request thiếu passenger name hoặc có email sai định dạng.
- Vé đã hết chỗ khi request tới.
- Chỗ đã được giữ bởi request khác.
- Payment provider từ chối rõ ràng.
- Payment provider timeout trước khi nhận request.
- Payment provider timeout sau khi đã capture.
- Database lỗi sau khi giữ chỗ nhưng trước khi xác nhận vé.
- Broker không nhận event sau khi vé đã được commit.
- Email provider trả 503 nhiều lần rồi phục hồi.
- Compensation giải phóng chỗ thất bại.

Với mỗi tình huống, ghi:
- Nhóm lỗi và nguyên nhân.
- Mã lỗi/category hoặc ACK/NACK.
- Có retry không, retry bao nhiêu lần và dùng key nào.
- Trạng thái reservation, payment và ticket sau lỗi.
- Side effect nào đã xảy ra và số lần được phép.
- Compensation hoặc reconciliation cần chạy.
- Điều kiện để workflow được xem là phục hồi hoàn tất.

**Tiêu chí tự đánh giá:** Lỗi được phân loại đúng; error contract ổn định; retry chỉ áp dụng cho lỗi phù hợp; timeout không gây thao tác trùng; lỗi một phần không để lại trạng thái trái invariant; compensation có thể retry; test kiểm tra state, side effect và khả năng phục hồi.

Thiết kế test cho ngoại lệ cần mô tả cả điều hệ thống từ chối lẫn điều hệ thống phải bảo toàn sau khi từ chối. Khi phân loại đúng lỗi đầu vào, lỗi nghiệp vụ và lỗi dependency, đồng thời kiểm tra retry, rollback, compensation và recovery tại các ranh giới thực, bộ test giúp chứng minh hệ thống thất bại có kiểm soát và có thể trở lại hoạt động an toàn.
