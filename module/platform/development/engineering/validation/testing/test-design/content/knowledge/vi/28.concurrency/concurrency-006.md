# Yêu cầu trùng và tính nguyên tử của cơ chế idempotency

## Mục tiêu và phạm vi

Một request có thể được gửi nhiều lần dù người dùng chỉ thực hiện một thao tác. Client có thể timeout sau khi server đã xử lý xong nhưng chưa nhận được response; proxy hoặc thư viện mạng có thể retry; người dùng bấm nút nhiều lần; message broker có thể giao lại message; hai worker có thể cùng nhận một công việc. Nếu mỗi lần nhận đều tạo side effect mới, hệ thống có thể thu tiền hai lần, tạo nhiều đơn hàng, trừ tồn kho lặp, gửi thông báo trùng hoặc ghi nhận một giao dịch nhiều lần.

Idempotency là thuộc tính giúp một thao tác được lặp lại mà không làm tăng hiệu ứng nghiệp vụ ngoài ý muốn. Trong API, cơ chế thường dùng một idempotency key để nhận diện các lần thử thuộc cùng một thao tác logic. Khi nhiều request cùng key đến gần như đồng thời, hệ thống phải xác định duy nhất request nào có quyền khởi tạo xử lý; các request còn lại phải chờ, nhận trạng thái đang xử lý hoặc nhận lại kết quả đã lưu theo hợp đồng. Việc kiểm tra key rồi mới ghi kết quả bằng hai thao tác tách rời có thể tạo race condition: hai request cùng thấy key chưa tồn tại và cả hai đều thực hiện side effect.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào kiểm thử yêu cầu trùng và tính nguyên tử của cơ chế idempotency. Nội dung bao gồm phạm vi và vòng đời key, fingerprint của payload, trạng thái xử lý, quyền sở hữu thao tác, transaction và unique constraint, replay response, lỗi giữa các bước, side effect bên ngoài và kiểm thử đồng thời. Mục tiêu là xác minh một thao tác logic không tạo hiệu ứng trùng trong các tình huống retry, timeout, crash và concurrency. Không mặc định rằng có idempotency key là hệ thống đã an toàn; cần kiểm tra điểm đồng bộ, dữ liệu bền vững và các failure window.

Sau bài học, người học có thể:

- Phân biệt request trùng với thao tác nghiệp vụ mới.
- Xác định scope, lifetime và quy tắc sử dụng idempotency key.
- Phân biệt key trùng cùng payload với key trùng khác payload.
- Thiết kế fingerprint ổn định theo semantics của request.
- Mô tả state machine của một idempotent operation.
- Xác minh việc claim key và tạo side effect có tính nguyên tử.
- Kiểm thử hai hoặc nhiều request đồng thời cùng key.
- Kiểm tra response replay và trạng thái đang xử lý.
- Phân tích crash window trước và sau side effect.
- Phân biệt transaction nội bộ với side effect của provider bên ngoài.
- Sử dụng unique constraint, transaction, outbox và reconciliation phù hợp.
- Kiểm thử key hết hạn, tái sử dụng và phạm vi tenant/operation.
- Thiết kế concurrency test có đồng bộ hóa xác định.
- Truy vết từng guarantee đến requirement và quan sát được bằng chứng.

## 1. Idempotency và yêu cầu chống xử lý trùng

### 1.1. Idempotency là gì?

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng định danh logic mà không làm thay đổi hiệu ứng nghiệp vụ sau lần đầu. Ví dụ, nếu client gửi lại yêu cầu tạo payment intent với cùng key và cùng nội dung, hệ thống không tạo một payment intent mới ở mỗi lần gửi. Các lần gửi sau nhận lại kết quả của thao tác đã được ghi nhận hoặc trạng thái của thao tác đang chạy.

Cần phân biệt hai khía cạnh:

- **Request attempts:** số lần client, proxy hoặc worker thử gửi cùng thao tác.
- **Business effect:** hiệu ứng có ý nghĩa nghiệp vụ như tạo một order, capture một khoản thanh toán hoặc trừ một lượng tồn kho.

Một thao tác có thể có nhiều request attempts nhưng chỉ có một business effect. Idempotency thường không ngăn request đến server; nó ngăn các request được nhận diện là cùng thao tác tạo hiệu ứng nghiệp vụ lặp.

### 1.2. Idempotency không đồng nghĩa với deduplication đơn giản

Deduplication có thể loại bỏ message hoặc request giống nhau dựa trên hash, thời gian hoặc định danh. Idempotency cần xác định semantics của thao tác và kết quả:

- Cùng key, cùng request logic: dùng chung một thao tác.
- Cùng key, payload khác: xử lý theo quy tắc conflict, thường từ chối.
- Key mới: thao tác mới, dù payload giống thao tác trước.
- Cùng key đang xử lý: không khởi tạo side effect thứ hai.
- Cùng key đã hoàn tất: trả lại kết quả đã ghi nhận theo contract.
- Cùng key đã thất bại: retry hay replay lỗi phụ thuộc loại lỗi và policy.

Nếu chỉ so sánh raw request bytes, hai JSON object có cùng ý nghĩa nhưng khác thứ tự field có thể bị coi là khác nhau. Ngược lại, nếu chuẩn hóa quá mạnh, hai request thực sự khác ý nghĩa có thể bị gộp nhầm.

### 1.3. Ví dụ tạo đơn hàng

Giả sử client gửi lệnh tạo đơn với key K-100. Server tạo order O-500, trừ tồn kho và trả response. Response bị mất trên đường truyền. Client gửi lại cùng request và cùng key.

Hành vi mong muốn có thể là:

1. Server nhận biết key K-100 đã được xử lý.
2. Không tạo order thứ hai.
3. Không trừ tồn kho thêm lần nữa.
4. Trả lại order O-500 hoặc kết quả đã lưu.
5. Giữ nguyên liên kết giữa key và thao tác ban đầu.

Nếu request lặp có key khác, hệ thống có thể xem đó là một thao tác mới. Nếu client tái sử dụng K-100 với payload khác, hệ thống không được âm thầm trả order O-500 như thể payload mới đã được xử lý.

### 1.4. Phạm vi guarantee phải được viết rõ

Cụm “không xử lý trùng” chưa đủ để thiết kế test. Cần xác định:

- Không tạo bản ghi trùng hay không tạo bất kỳ side effect nào trùng?
- Guarantee áp dụng trong một process, một instance, toàn cluster hay toàn bộ thời gian lưu key?
- Key được giới hạn theo user, tenant, endpoint hay loại operation?
- Response replay có phải giống response đầu tiên không?
- Request đồng thời nhận response nào?
- Lỗi trước side effect có được retry bằng cùng key không?
- Kết quả không xác định sau timeout được đối soát ra sao?
- Key hết hạn khi nào và sau đó có được tái sử dụng không?

Test chỉ có thể xác minh các guarantee đã được định nghĩa. Những điểm chưa rõ phải được đánh dấu để làm rõ trong requirement.

## 2. Xác định idempotency key và scope

### 2.1. Key nhận diện thao tác logic

Idempotency key là định danh do client hoặc hệ thống gọi tạo ra để đại diện cho một thao tác logic. Key nên đủ duy nhất trong phạm vi được quy định và ổn định qua các lần retry của cùng thao tác.

Ví dụ:
- Client tạo key một lần khi người dùng xác nhận thanh toán.
- Nếu request timeout, client gửi lại đúng key đó.
- Nếu người dùng chủ động tạo một giao dịch mới, client tạo key mới.
- Nếu một worker retry message của cùng logical command, worker giữ nguyên command ID hoặc idempotency key.

Không tạo key mới cho mỗi lần retry, vì như vậy server không thể nhận biết các lần thử thuộc cùng thao tác.

### 2.2. Scope của key

Một key thường cần được kết hợp với scope để tránh va chạm giữa các bên gọi hoặc operation khác nhau. Scope có thể gồm:

- Tenant hoặc organization.
- Authenticated principal hoặc client application.
- Operation name hoặc endpoint.
- Resource type.
- API version.
- Business command type.

Ví dụ định danh nội bộ có thể là tổ hợp tenant ID, operation name và client key. Không nhất thiết ghép trực tiếp các giá trị nhạy cảm vào key; có thể dùng composite database key hoặc hash phù hợp.

Cần xác định cùng một chuỗi key ở hai tenant khác nhau có phải là hai thao tác độc lập hay không. Nếu tenant là một phần của scope, key K-1 của tenant A không được chặn hoặc trả kết quả của tenant B.

### 2.3. Không dùng key làm bằng chứng xác thực

Idempotency key không thay thế authentication hoặc authorization. Server vẫn phải xác minh caller có quyền truy cập thao tác và kết quả được lưu. Nếu key có thể đoán được, người khác không được phép lấy response của một request trước chỉ bằng cách gửi cùng key.

Test cần xác minh:
- Caller không có quyền không thể đọc kết quả replay.
- Key của tenant A không trả dữ liệu cho tenant B.
- Thay đổi principal không làm lộ response.
- Replay vẫn áp dụng chính sách phân quyền hiện hành theo contract.

### 2.4. Chất lượng và định dạng key

Requirement có thể quy định:
- Độ dài tối thiểu/tối đa.
- Ký tự được chấp nhận.
- Entropy hoặc tính ngẫu nhiên.
- Header hoặc field chứa key.
- Hành vi khi thiếu key.
- Hành vi khi key rỗng hoặc sai định dạng.

Không đưa password, token hoặc thông tin cá nhân vào key. Key nên là định danh opaque. Nếu key do client tạo, cần kiểm tra client giữ key qua retry và tạo key mới cho thao tác mới.

### 2.5. Key thiếu hoặc không hợp lệ

Các case:
- Không gửi key trong operation bắt buộc idempotency.
- Key rỗng.
- Key vượt độ dài.
- Key chứa ký tự không hợp lệ.
- Key trùng format nhưng khác chữ hoa/thường.
- Header bị proxy loại bỏ.
- Key bị thay đổi giữa retry.

Expected behavior có thể là từ chối request trước side effect hoặc áp dụng một policy khác đã công bố. Không tự thêm key mặc định ngẫu nhiên ở server nếu điều đó làm retry không thể nhận diện.

## 3. Payload fingerprint và phát hiện key bị tái sử dụng sai

### 3.1. Vì sao cần fingerprint?

Nếu cùng key được gửi với payload khác, hệ thống cần biết request có thực sự cùng thao tác hay không. Fingerprint là dấu vân tay ổn định của các phần request có ý nghĩa nghiệp vụ. Server có thể lưu hash của canonical request cùng key.

Ví dụ key K-100 lần đầu được gửi với amount 50.000 VND. Sau đó client vô tình gửi K-100 với amount 75.000 VND. Server không được trả kết quả của giao dịch 50.000 như thể đã xử lý 75.000, cũng không được tạo giao dịch thứ hai dưới cùng key.

### 3.2. Canonicalization

Fingerprint nên được tính từ representation đã chuẩn hóa theo contract:

- Chuẩn hóa thứ tự key của JSON object nếu thứ tự không có ý nghĩa.
- Chuẩn hóa encoding theo quy định.
- Giữ nguyên thứ tự array nếu thứ tự có ý nghĩa.
- Giữ duplicate elements nếu multiplicity có ý nghĩa.
- Chuẩn hóa số tiền theo đơn vị và scale đã quy định.
- Phân biệt field thiếu với field null nếu contract phân biệt.
- Xử lý default value theo semantics của API.
- Chỉ đưa các header/field ảnh hưởng đến thao tác vào fingerprint.

Không loại bỏ field chỉ vì nó làm hash thay đổi. Một trường như currency, tenant, resource ID hoặc quantity có thể quyết định ý nghĩa nghiệp vụ.

### 3.3. Field volatile và field nghiệp vụ

Một số giá trị thay đổi theo mỗi request nhưng không làm thay đổi thao tác:
- Trace ID.
- Request ID.
- Network timestamp.
- Client retry counter.
- Header phục vụ logging.

Các giá trị này thường không nên tham gia fingerprint nếu contract coi chúng là metadata vận chuyển.

Các giá trị thường có ý nghĩa:
- Amount và currency.
- Product/resource ID.
- Quantity.
- Destination account.
- Tenant hoặc owner.
- Operation type.
- Business date nếu nó ảnh hưởng kết quả.
- Version của quy tắc hoặc quote nếu được cam kết.

Lập danh sách rõ field được đưa vào fingerprint và field bị bỏ qua. Nếu không, hai implementation có thể tính fingerprint khác nhau.

### 3.4. Same key, same payload

Kỳ vọng:
- Không tạo thao tác mới.
- Không lặp business effect.
- Nếu đã hoàn tất, replay kết quả đã lưu.
- Nếu đang xử lý, trả trạng thái theo policy.
- Fingerprint khớp với request ban đầu.
- Mọi request attempts được ghi nhận nếu hệ thống có audit.

### 3.5. Same key, different payload

Kỳ vọng phổ biến:
- Trả lỗi conflict hoặc idempotency key reuse.
- Không chạy operation lần thứ hai.
- Không ghi đè fingerprint ban đầu.
- Không thay đổi response/result gắn với thao tác ban đầu.
- Có thể ghi audit event về việc tái sử dụng sai.

Không nhất thiết status phải là 409; status và error code cần theo API contract. Điều quan trọng là hành vi không mơ hồ và không tạo side effect mới.

### 3.6. Fingerprint collision và dữ liệu nhạy cảm

Hash có rủi ro collision về mặt lý thuyết. Chọn thuật toán và độ dài phù hợp với threat model. Không lưu raw sensitive payload chỉ để so sánh nếu hash hoặc bản canonical đã bảo vệ là đủ. Nếu cần lưu payload để replay hoặc audit, áp dụng encryption, access control và retention policy.

### 3.7. Test canonicalization

| Cặp request | Kỳ vọng fingerprint |
|---|---|
| JSON object cùng field, khác thứ tự key | Bằng nhau nếu key order không có semantics |
| Array cùng phần tử, khác thứ tự | Khác nhau nếu array order có semantics |
| Amount 1000 và representation 10.00 | Theo currency/scale contract |
| Field thiếu và field null | Khác hoặc bằng theo schema semantics |
| Trace ID khác, payload nghiệp vụ giống | Bằng nhau nếu trace ID bị loại |
| Tenant khác, cùng key và body | Scope/fingerprint phải tách tenant |
| Currency khác, cùng amount | Khác nhau |
| Quantity khác | Khác nhau |

## 4. State machine của idempotent operation

### 4.1. Vì sao cần trạng thái?

Một key không chỉ tồn tại hoặc không tồn tại. Thao tác có thể đang được xử lý, đã hoàn tất, thất bại theo cách có thể retry hoặc thất bại terminal. Nếu chỉ có một cờ “đã thấy key”, hệ thống có thể chặn retry hợp lệ hoặc cho phép side effect trùng.

Một state machine minh họa:

~~~text
ABSENT
  |
  | atomic claim
  v
IN_PROGRESS
  | \
  |  \ terminal failure
  |   v
  |  FAILED_FINAL
  |
  | success + result persisted
  v
COMPLETED

IN_PROGRESS -- recoverable failure/lease expiry --> RETRYABLE
RETRYABLE -- atomic reclaim --> IN_PROGRESS
COMPLETED -- same key + same fingerprint --> REPLAY
COMPLETED -- same key + different fingerprint --> CONFLICT
~~~

Tên trạng thái và các chuyển đổi thực tế phụ thuộc thiết kế. Có hệ thống không lưu FAILED_FINAL riêng; có hệ thống lưu response lỗi để replay; có hệ thống cho phép retry sau khi xác định chưa có side effect.

### 4.2. ABSENT

Chưa có record cho scope và key. Một request hợp lệ có thể thử claim. Việc kiểm tra absence và claim phải được bảo vệ bởi cơ chế nguyên tử, ví dụ unique constraint và insert cạnh tranh.

### 4.3. IN_PROGRESS

Một request đã giành quyền xử lý. Các request trùng cùng key cần có hành vi rõ:
- Chờ kết quả trong thời gian giới hạn.
- Nhận 202 hoặc response “processing”.
- Nhận conflict/in-progress response.
- Poll trạng thái qua operation ID.

Không để request thứ hai tự chạy business logic song song. Nếu có lease, cần quy định thời hạn, gia hạn và fencing để worker cũ không tiếp tục ghi sau khi quyền xử lý đã chuyển sang worker mới.

### 4.4. COMPLETED

Kết quả và thông tin cần replay đã được lưu bền vững. Request trùng cùng fingerprint có thể nhận lại:
- HTTP status.
- Response body.
- Một tập header được cho phép.
- Resource/operation ID.
- Trạng thái nghiệp vụ.

Không phải mọi header đều nên replay. Header chứa trace ID, Date, connection metadata hoặc token tạm thời có thể cần tạo lại hoặc loại khỏi replay. Contract cần định nghĩa phần response nào ổn định.

### 4.5. FAILED và RETRYABLE

Cần phân biệt:
- **Terminal failure:** lỗi nghiệp vụ không thể thành công nếu lặp cùng request, ví dụ validation hoặc decline theo policy.
- **Recoverable failure:** lỗi tạm thời mà retry có thể tiếp tục.
- **Unknown outcome:** hệ thống không biết side effect đã xảy ra hay chưa, ví dụ timeout sau khi gửi request tới provider.

Không tự động xóa record khi gặp lỗi. Nếu side effect có thể đã xảy ra, xóa key rồi chạy lại có thể tạo duplicate. Unknown outcome cần reconciliation hoặc retry an toàn với cùng key tại provider.

### 4.6. Chuyển trạng thái phải được kiểm tra

Mỗi chuyển trạng thái cần điều kiện và bằng chứng:
- ABSENT → IN_PROGRESS chỉ có một claimant thành công.
- IN_PROGRESS → COMPLETED chỉ sau khi kết quả và side effect được xác nhận theo policy.
- IN_PROGRESS → RETRYABLE chỉ khi có căn cứ rằng retry an toàn.
- COMPLETED không quay lại IN_PROGRESS chỉ vì request lặp.
- FAILED_FINAL không bị retry thành công nếu contract quy định terminal.
- Lease reclaim phải ngăn worker cũ commit sau khi mất quyền.

## 5. Atomic claim: giành quyền xử lý một cách nguyên tử

### 5.1. Race condition của check-then-act

Một cách triển khai không an toàn:

~~~text
if key_not_found(key):
    perform_business_operation()
    save_result(key)
~~~

Hai request A và B có thể chạy xen kẽ:

1. A kiểm tra key: chưa tồn tại.
2. B kiểm tra key: chưa tồn tại.
3. A tạo side effect.
4. B tạo side effect.
5. A và B cùng lưu kết quả hoặc ghi đè lẫn nhau.

Cả hai request đều đã vượt qua kiểm tra. Một lần đọc không khóa không bảo đảm quyền xử lý duy nhất.

### 5.2. Atomic claim bằng unique constraint

Một pattern phổ biến là tạo record idempotency với unique key trên scope + key. Hai request đồng thời cùng insert:
- Một request insert thành công và trở thành owner.
- Request còn lại gặp conflict/duplicate key hoặc đọc record đã tồn tại.
- Request thua không được chạy business effect.

Ví dụ schema minh họa:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(100) NOT NULL,
    operation_name  VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    state           VARCHAR(30) NOT NULL,
    owner_token     VARCHAR(100),
    response_code   INTEGER,
    response_body   TEXT,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
~~~

Schema thực tế cần điều chỉnh kiểu dữ liệu, index, retention và bảo vệ dữ liệu. Unique constraint là trọng tài cuối cùng cho việc tạo một record trong scope; chỉ kiểm tra bằng application code không đủ khi nhiều process hoặc instance chạy đồng thời.

### 5.3. Insert-if-absent và xử lý conflict

Có thể dùng thao tác atomic như insert-if-absent hoặc câu lệnh upsert có điều kiện. Cần tránh một upsert vô tình ghi đè fingerprint, state hoặc response của owner hiện tại.

Khi insert conflict:
1. Đọc record theo đúng scope và key.
2. So sánh fingerprint.
3. Nếu khác, trả conflict theo contract.
4. Nếu COMPLETED, replay kết quả.
5. Nếu IN_PROGRESS, trả trạng thái hoặc chờ theo policy.
6. Nếu RETRYABLE, chỉ reclaim theo điều kiện nguyên tử và quyền sở hữu hợp lệ.

Đọc record sau conflict cần xử lý isolation và transaction semantics của database được dùng. Test phải chạy trên database tương thích với production behavior.

### 5.4. Claim và business mutation trong cùng transaction

Nếu side effect nằm hoàn toàn trong cùng database, có thể thực hiện trong một transaction:
- Insert idempotency claim.
- Thực hiện business writes.
- Ghi response/result.
- Chuyển state sang COMPLETED.
- Commit tất cả cùng nhau.

Nếu bất kỳ bước nào thất bại trước commit, transaction rollback cả claim và business writes, hoặc ghi state lỗi theo một policy được thiết kế riêng. Điều kiện quan trọng là không để trạng thái “đã hoàn tất” tồn tại khi business mutation chưa commit, cũng không để business mutation commit mà không có idempotency result nếu guarantee yêu cầu replay.

### 5.5. Không giữ transaction dài qua network call

Gọi provider bên ngoài trong khi giữ database transaction mở có thể tạo lock lâu, deadlock, timeout và khó xử lý crash. Database không thể rollback side effect đã xảy ra ở hệ thống ngoài. Một transaction local không tạo atomicity phân tán.

Với external side effect, cần thiết kế durable state, outbox, provider idempotency, saga hoặc reconciliation. Test cần xác minh từng boundary thay vì giả định một transaction bao trùm mọi hệ thống.

## 6. Tính nguyên tử của business effect nội bộ

### 6.1. Atomicity giữa claim và dữ liệu nghiệp vụ

Nếu order và idempotency result được lưu trong cùng database, một transaction có thể đảm bảo:
- Hoặc cả order và kết quả idempotency cùng commit.
- Hoặc cả hai cùng rollback.

Điều này tránh các trạng thái:
- Key COMPLETED nhưng không có order.
- Order đã tạo nhưng key chưa được lưu.
- Request retry tạo order thứ hai vì record đầu tiên mất.

### 6.2. Unique business constraint là lớp bảo vệ bổ sung

Ngoài idempotency record, domain có thể có unique constraint:
- Một order cho một checkout command.
- Một capture cho một payment command.
- Một shipment cho một fulfillment request.
- Một ledger entry cho một source transaction ID.

Idempotency xử lý retry theo key; unique business constraint bảo vệ invariant nghiệp vụ ngay cả khi client tạo key mới hoặc code path khác bỏ qua idempotency. Hai lớp này giải quyết rủi ro khác nhau và có thể cần kết hợp.

### 6.3. Lost update và concurrency

Idempotency key chỉ ngăn trùng cùng key. Hai request với hai key khác nhau vẫn có thể cạnh tranh trên cùng resource. Ví dụ hai người mua cùng đơn vị tồn kho cuối cùng, mỗi người dùng key riêng. Cần thêm locking, optimistic concurrency, atomic update hoặc constraint để bảo vệ invariant tồn kho.

Không dùng idempotency test để thay cho test concurrency của business resource. Phân biệt:
- Duplicate command: cùng key.
- Competing commands: key khác nhưng cùng resource.
- Duplicate delivery: cùng message/command được xử lý lại.
- Conflicting update: hai thao tác hợp lệ nhưng không thể cùng thành công.

### 6.4. Kiểm tra dữ liệu sau rollback

Nếu transaction thất bại, xác minh:
- Không có business row dở dang.
- Không có outbox event không hợp lệ.
- Không có counter hoặc inventory bị thay đổi.
- Idempotency state có thể retry theo policy.
- Không có response thành công được lưu.
- Unique constraint không để lại record ở trạng thái sai.

Chỉ kiểm tra exception được ném ra là chưa đủ để chứng minh atomicity.

## 7. Xử lý request trùng đang chạy và replay kết quả

### 7.1. Request thứ hai đến khi request đầu đang IN_PROGRESS

Hợp đồng có thể quy định một trong các hành vi:
- Chờ request đầu hoàn tất rồi replay.
- Trả trạng thái processing với operation ID.
- Trả conflict/in-progress để client retry sau.
- Trả 202 và cung cấp endpoint truy vấn trạng thái.

Test cần xác minh status, body, retry hint và không có side effect thứ hai. Không để request thứ hai treo vô hạn.

### 7.2. Request đến sau khi COMPLETED

Với cùng scope, key và fingerprint:
- Không chạy business logic lần nữa.
- Không tạo side effect mới.
- Trả kết quả đã lưu theo contract.
- Không làm thay đổi original completion timestamp hoặc business resource ID.

Nếu response replay không byte-for-byte giống nhau, requirement cần chỉ rõ phần ổn định. Ví dụ trace ID có thể khác, nhưng order ID, business status và response code phải giữ nguyên.

### 7.3. Response replay và headers

Cân nhắc:
- HTTP status.
- Content-Type.
- Response body.
- Location hoặc resource ID.
- Idempotency status header.
- Retry-After khi IN_PROGRESS.
- Correlation/trace ID.
- Date và cache headers.

Không replay header nhạy cảm hoặc header có giá trị hết hạn. Test nên kiểm tra allowlist header thay vì sao chép mọi header một cách mù quáng.

### 7.4. Replay sau khi business state đã thay đổi

Giả sử request tạo order đã COMPLETED, sau đó order bị hủy. Replay request ban đầu có nên trả response tạo order ban đầu hay trạng thái order hiện tại? Đây là hai semantics khác nhau:
- Replay kết quả của thao tác ban đầu.
- Trả trạng thái hiện tại của resource.

Idempotency thường replay kết quả thao tác đã thực hiện, nhưng API có thể định nghĩa resource representation hiện tại. Test phải theo contract và không tự thay đổi semantics.

### 7.5. Replay không được bỏ qua authorization

Nếu quyền caller thay đổi sau request đầu, hệ thống có thể cần xác thực quyền trước khi trả response đã lưu. Không để idempotency record trở thành kênh đọc dữ liệu ngoài quyền. Test caller khác, tenant khác và principal bị thu hồi quyền.

## 8. Failure windows và crash recovery

### 8.1. Crash trước khi claim

Nếu process dừng trước khi ghi claim, không có business effect. Request retry cùng key có thể claim và xử lý.

Test xác minh:
- Không có idempotency record sai trạng thái.
- Không có business data.
- Retry có thể thực hiện một lần.

### 8.2. Crash sau claim nhưng trước business effect

Nếu claim đã commit riêng và process dừng trước khi thực hiện side effect, key có thể bị kẹt IN_PROGRESS. Cần policy:
- Lease có expiry.
- Recovery worker.
- Owner token/fencing.
- Manual reconciliation.
- Retry sau khi xác minh chưa có effect.

Test cần xác minh claim không bị giữ vô thời hạn và worker cũ không thể tiếp tục ghi sau khi lease đã được cấp lại.

### 8.3. Crash giữa các business writes

Nếu các writes cùng transaction, crash trước commit phải rollback. Nếu writes ở nhiều hệ thống, cần xác định trạng thái partial và cơ chế bù hoặc tiếp tục.

Test fault injection ở từng bước:
- Sau insert order.
- Sau insert order items.
- Sau update inventory.
- Trước commit.
- Ngay sau commit.

Sau mỗi điểm dừng, đọc lại state và xác minh invariant.

### 8.4. Crash sau side effect nhưng trước khi lưu response

Đây là failure window nguy hiểm. Ví dụ provider đã capture payment nhưng server crash trước khi ghi COMPLETED. Retry có thể gọi provider lần nữa.

Các biện pháp:
- Gửi cùng provider idempotency key.
- Lưu external operation ID khi có thể.
- Query trạng thái provider trước khi retry.
- Dùng reconciliation job cho kết quả không xác định.
- Ghi durable intent trước khi gọi provider.

Test cần mô phỏng timeout/crash sau khi provider đã nhận request nhưng trước khi server ghi response. Xác minh retry không tạo capture thứ hai.

### 8.5. Crash sau commit nhưng trước khi trả response

Business operation đã hoàn tất và idempotency result đã commit, nhưng client không nhận response. Retry cùng key phải replay kết quả đã lưu. Đây là trường hợp điển hình mà idempotency giải quyết.

Test:
1. Hoàn tất transaction.
2. Mô phỏng mất response.
3. Gửi lại cùng key và fingerprint.
4. Xác minh không có business effect mới.
5. Xác minh response/resource ID được replay.

### 8.6. Bảng failure window

| Điểm crash | Trạng thái có thể có | Hành vi retry cần xác minh |
|---|---|---|
| Trước claim | Chưa có record/effect | Claim và xử lý |
| Sau claim, trước effect | IN_PROGRESS | Recovery hoặc lease reclaim an toàn |
| Trong transaction trước commit | Rollback nếu cùng transaction | Không có partial data |
| Sau external effect, trước result | Outcome không chắc chắn | Provider idempotency/reconciliation |
| Sau commit, trước response | COMPLETED | Replay kết quả, không lặp effect |
| Trong lúc publish event | Outbox hoặc delivery pending | Publish lại an toàn, consumer idempotent |

## 9. External side effect, outbox và saga

### 9.1. Không có transaction ACID chung giữa các hệ thống độc lập

Một database transaction không thể rollback một khoản thanh toán đã được provider xác nhận hoặc một email đã gửi. Nếu ứng dụng:
1. Commit idempotency record.
2. Gọi provider.
3. Provider thực hiện side effect.
4. Ứng dụng crash trước khi ghi kết quả.

Hệ thống cần một cách tiếp tục hoặc đối soát. Không thể giải quyết bằng cách đơn giản rollback database.

### 9.2. Durable intent và outbox

Một pattern là ghi business command, idempotency record và outbox message trong cùng transaction. Worker đọc outbox và thực hiện external call với key ổn định. Kết quả được ghi lại sau khi xác nhận.

Test cần kiểm tra:
- Outbox record commit cùng business intent.
- Rollback không để lại outbox message.
- Worker có thể retry cùng message.
- External call dùng cùng provider key.
- Message được đánh dấu hoàn tất đúng lúc.
- Crash sau provider effect không tạo effect thứ hai.
- Reconciliation có thể giải quyết trạng thái không xác định.

### 9.3. Consumer idempotency

Broker có thể giao cùng message nhiều lần. Consumer nên có dedup key hoặc business invariant bền vững. Test:
- Cùng message ID hai lần.
- Cùng business command ID nhưng message ID khác.
- Hai delivery đồng thời.
- Consumer crash sau commit trước ack.
- Redelivery sau khi ack bị mất.
- Message đến sai thứ tự nếu broker guarantee cho phép.

### 9.4. Saga và compensation

Nếu quy trình gồm nhiều service, có thể cần saga:
- Reserve inventory.
- Authorize payment.
- Confirm order.
- Nếu bước sau thất bại, release inventory hoặc void authorization.

Compensation không phải rollback tức thời và có thể thất bại hoặc được retry. Test phải xác minh mỗi bước và compensation có định danh/idempotency riêng, không tạo side effect lặp khi saga được phát lại.

### 9.5. Exactly-once effect và delivery

Không nên hứa broker hoặc network chỉ giao một lần nếu nền tảng thực tế cho phép retry. Một hệ thống có thể tạo hiệu ứng nghiệp vụ tương đương một lần bằng:
- At-least-once delivery.
- Idempotent consumer.
- Atomic persistence của dedup record và business effect.
- Reconciliation cho external side effect.

Test cần phân biệt số lần delivery với số lần business effect.

## 10. Lease, lock và quyền sở hữu thao tác

### 10.1. Lease cho IN_PROGRESS

Nếu xử lý kéo dài, record có thể chứa:
- Owner token.
- Lease expiry.
- Heartbeat/updated time.
- Attempt number.
- Fencing token hoặc version.

Lease giúp worker khác tiếp quản khi owner không còn hoạt động. Nhưng hết lease không chứng minh worker cũ đã chết; nó có thể bị pause rồi tiếp tục.

### 10.2. Fencing token

Mỗi lần claim/reclaim có thể cấp fencing token tăng đơn điệu. Storage hoặc downstream resource chỉ chấp nhận thao tác từ token mới nhất. Điều này ngăn owner cũ ghi đè sau khi quyền đã chuyển.

Test:
1. Worker A claim token 1.
2. Lease hết hạn.
3. Worker B claim token 2.
4. Worker A tiếp tục và thử commit.
5. Storage từ chối token 1.
6. Worker B hoàn tất theo policy.
7. Chỉ một business effect được ghi nhận.

Nếu hệ thống không có fencing, cần xác minh lock/lease mechanism khác đủ bảo vệ resource theo guarantee. Không giả định lease một mình ngăn stale owner.

### 10.3. Distributed lock không thay unique constraint

Distributed lock có thể giúp điều phối nhưng phụ thuộc hệ thống lock, timeout, renewal và partition. Unique constraint trên durable store thường là lớp bảo vệ mạnh cho việc không tạo hai idempotency records trong cùng scope.

Nếu dùng lock:
- Lock key phải cùng scope với idempotency key.
- TTL đủ dài hoặc có renewal.
- Owner phải kiểm tra quyền trước khi ghi.
- Lock release phải an toàn.
- Stale owner phải bị ngăn commit.
- Hệ thống phải xử lý lock service unavailable.

Test lock mechanism không thay thế test unique constraint hoặc invariant nghiệp vụ.

## 11. Expiry, retention và tái sử dụng key

### 11.1. Key có lifetime

Idempotency record thường được lưu trong một khoảng thời gian. Hết retention, key có thể được coi như mới hoặc vẫn bị chặn bởi business unique constraint. Requirement cần quy định:
- TTL tính từ lúc tạo hay hoàn tất.
- TTL có được gia hạn khi replay không.
- Record COMPLETED và FAILED giữ bao lâu.
- IN_PROGRESS có thể hết hạn không.
- Cleanup chạy theo lịch nào.
- Sau khi xóa record, key cũ có thể tạo side effect mới không.

### 11.2. Key hết hạn không có nghĩa business effect được quên

Nếu payment đã capture, xóa idempotency record không làm giao dịch biến mất. Nếu client retry sau TTL, hệ thống có thể tạo capture thứ hai trừ khi có business-level uniqueness hoặc provider idempotency retention còn hiệu lực.

Với thao tác có rủi ro cao, thời gian giữ key phải phù hợp với cửa sổ retry và vòng đời nghiệp vụ. Có thể cần lưu business command ID lâu hơn record response.

### 11.3. Test TTL boundary

- Ngay trước expiry.
- Đúng thời điểm expiry theo quy tắc inclusive/exclusive.
- Ngay sau expiry.
- Cleanup chạy trước hoặc sau request.
- Replay làm thay đổi retention hay không.
- Request đang IN_PROGRESS qua thời điểm TTL.
- Hai request cạnh tranh với cleanup.

Dùng fixed clock và kiểm soát cleanup job. Không dùng sleep đến hết TTL trong test.

### 11.4. Tái sử dụng key sau expiry

Nếu key được phép tái sử dụng, cần xác định:
- Có cùng scope và fingerprint không?
- Business resource có còn tồn tại không?
- Có tạo operation ID mới không?
- Có risk tạo duplicate business effect không?
- Provider vẫn còn giữ key cũ không?

Không chỉ test record idempotency đã bị xóa; cần kiểm tra business invariant sau khi key được tái sử dụng.

## 12. Kiểm thử đồng thời một cách xác định

### 12.1. Vì sao test tuần tự không đủ?

Hai request gửi lần lượt thường không tạo race. Request đầu đã lưu COMPLETED trước khi request sau đọc key. Test tuần tự chỉ chứng minh replay sau hoàn tất, không chứng minh atomic claim khi hai request cùng thấy key chưa tồn tại.

Cần điều khiển hai hoặc nhiều execution để chúng cạnh tranh tại đúng điểm nhạy cảm.

### 12.2. Dùng barrier hoặc latch

Một test đồng thời có thể:
1. Tạo hai worker với connection độc lập.
2. Cho cả hai chuẩn bị cùng scope, key và fingerprint.
3. Dùng barrier để cả hai bắt đầu claim gần như đồng thời.
4. Cho database thực thi insert/unique constraint.
5. Thu kết quả cả hai worker.
6. Đọc lại idempotency record và business state.
7. Xác minh một owner và một business effect.

Không dùng sleep cố định để “hy vọng” tạo race. Barrier, latch, channel hoặc test hook cho phép điều khiển thứ tự và giảm flaky.

### 12.3. Dùng database và connection độc lập

Để kiểm tra unique constraint và transaction concurrency, dùng database thật hoặc test database cùng engine/semantics với production. Mỗi worker cần connection độc lập; nếu dùng chung connection hoặc transaction, test có thể không tái hiện cạnh tranh thực.

Kiểm tra:
- Isolation level.
- Unique violation behavior.
- Transaction retry.
- Deadlock.
- Lock wait timeout.
- Read-after-conflict.
- Visibility của record đã commit.

### 12.4. Assertions sau cuộc đua

Không chỉ xác minh một request trả success. Kiểm tra:
- Số idempotency record trong scope là một.
- Số business resource được tạo là một.
- Số business effect là một.
- Fingerprint lưu là fingerprint ban đầu.
- Result/response được lưu nhất quán.
- Request thua nhận đúng IN_PROGRESS hoặc replay result.
- Không có duplicate outbox event.
- Không có partial state.
- Không có worker stale tiếp tục ghi.

### 12.5. Kiểm thử nhiều request

Một ma trận có thể gồm:
- Hai request đồng thời.
- Nhiều request đồng thời với cùng key.
- Cùng key và cùng payload.
- Cùng key nhưng payload khác.
- Cùng key nhưng tenant khác.
- Cùng payload nhưng key khác.
- Request retry khi record IN_PROGRESS.
- Request retry ngay sau commit.
- Request trùng trong lúc cleanup/expiry.

### 12.6. Kiểm tra thứ tự cụ thể bằng test hook

Có thể đặt hook ở các điểm:
- Sau khi đọc record.
- Trước atomic insert.
- Sau khi claim.
- Trước business write.
- Sau external provider response.
- Trước commit.
- Sau commit trước response.

Test điều khiển worker dừng tại hook, cho worker khác chạy, rồi tiếp tục. Hook chỉ phục vụ test; không nên thay đổi semantics production.

## 13. Ma trận test cho idempotency

| ID | Tình huống | Expected behavior | Bằng chứng |
|---|---|---|---|
| IDEM-01 | Key mới, request hợp lệ | Claim và xử lý một lần | Một record, một effect |
| IDEM-02 | Cùng key, cùng payload sau COMPLETED | Replay kết quả | Cùng resource/result |
| IDEM-03 | Cùng key, payload khác | Conflict, không có effect mới | Fingerprint không đổi |
| IDEM-04 | Cùng key đến đồng thời | Một owner | Một business effect |
| IDEM-05 | Request thứ hai khi IN_PROGRESS | Wait/status theo policy | Không chạy song song |
| IDEM-06 | Crash trước claim | Retry xử lý được | Không có partial state |
| IDEM-07 | Crash sau claim trước effect | Recovery an toàn | Lease/state transition |
| IDEM-08 | Crash sau external effect trước result | Không tạo effect thứ hai | Provider key/reconciliation |
| IDEM-09 | Crash sau commit trước response | Replay result | Một resource |
| IDEM-10 | Key khác, payload giống | Operation mới nếu contract quy định | Hai command IDs |
| IDEM-11 | Key giống ở tenant khác | Scope độc lập | Không lộ dữ liệu |
| IDEM-12 | Key hết hạn | Theo retention policy | Boundary TTL |
| IDEM-13 | Cleanup cạnh tranh request | Không tạo duplicate | Unique/business invariant |
| IDEM-14 | Hai key khác cùng resource | Business concurrency policy | Stock/unique constraint |
| IDEM-15 | Consumer nhận duplicate message | Một logical effect | Dedup + state |
| IDEM-16 | Worker cũ sau lease reclaim | Stale write bị chặn | Fencing token |

Ma trận này là khung gợi ý. Chọn các case theo guarantee thật của hệ thống; không giả định mọi API đều có lease, outbox hoặc TTL.

## 14. Ví dụ thực hành: tạo payment intent đồng thời

Giả sử API tạo payment intent có contract:
- Scope gồm tenant, operation và idempotency key.
- Cùng key và cùng payload trả cùng payment intent.
- Cùng key và payload khác trả conflict.
- Hai request đồng thời không tạo hai payment intent.
- Request thứ hai khi đang xử lý nhận trạng thái processing.
- Kết quả hoàn tất được replay trong thời gian retention.

### 14.1. Test tuần tự sau khi hoàn tất

~~~python
def test_same_key_replays_completed_payment():
    first = api.create_payment(
        key="K-100",
        payload={"orderId": "O-1", "amountMinor": 50000, "currency": "VND"}
    )
    second = api.create_payment(
        key="K-100",
        payload={"orderId": "O-1", "amountMinor": 50000, "currency": "VND"}
    )

    assert first.status == 201
    assert second.status == 201
    assert second.body["paymentIntentId"] == first.body["paymentIntentId"]
    assert payment_intent_count(order_id="O-1") == 1
~~~

Test này xác minh replay tuần tự. Nó không chứng minh atomicity của claim khi hai request cùng chạy.

### 14.2. Test cùng key nhưng payload khác

~~~python
def test_same_key_with_different_amount_conflicts():
    first = api.create_payment(
        key="K-101",
        payload={"orderId": "O-2", "amountMinor": 50000, "currency": "VND"}
    )
    second = api.create_payment(
        key="K-101",
        payload={"orderId": "O-2", "amountMinor": 75000, "currency": "VND"}
    )

    assert first.status == 201
    assert second.status == 409
    assert payment_intent_count(order_id="O-2") == 1
~~~

Status 409 chỉ là ví dụ theo contract giả định. Test thực tế phải dùng status/error code đã công bố.

### 14.3. Test concurrency với barrier

~~~python
def test_two_concurrent_requests_create_one_payment(db, api, barrier):
    results = []

    def submit():
        barrier.wait()
        results.append(api.create_payment(
            key="K-102",
            payload={
                "orderId": "O-3",
                "amountMinor": 90000,
                "currency": "VND"
            }
        ))

    workers = [Thread(target=submit), Thread(target=submit)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    assert payment_intent_count(db, order_id="O-3") == 1
    assert idempotency_record_count(db, key="K-102") == 1
    assert business_effect_count(db, order_id="O-3") == 1
    assert results_match_contract(results)
~~~

Pseudo-code minh họa cần dùng connection độc lập và database có unique constraint thật. Không chỉ kiểm tra một response thành công; phải kiểm tra durable state và side effect. Nếu request thua được phép nhận IN_PROGRESS thay vì kết quả giống request thắng, helper results_match_contract cần xác minh đúng policy đó.

### 14.4. Test lỗi sau khi provider đã thực hiện

Giả lập provider:
1. Nhận request với provider key P-K102.
2. Tạo payment effect.
3. Response bị mất.
4. Service timeout hoặc crash trước khi ghi result.
5. Client retry cùng key.
6. Provider nhận cùng provider key.
7. Provider trả lại kết quả trước đó.
8. Hệ thống ghi COMPLETED và không capture lần hai.

Bằng chứng:
- Provider business effect count bằng một.
- Provider key giống nhau qua retry.
- Local idempotency record cuối cùng COMPLETED.
- Payment intent liên kết đúng order.
- Không có event success trùng ngoài policy.

## 15. Kiểm thử failure, retry và trạng thái kết quả

### 15.1. Lỗi validation trước claim

Nếu request không hợp lệ và không có side effect, có thể không cần tạo idempotency record hoặc có thể lưu terminal result theo contract. Test cần xác minh:
- Validation xảy ra ở đúng tầng.
- Không claim sai nếu policy quy định validation trước.
- Không có business effect.
- Retry cùng payload vẫn nhận hành vi nhất quán.

### 15.2. Lỗi sau claim nhưng trước effect

Nếu claim đã được commit, record có thể ở IN_PROGRESS. Cần test recovery hoặc lease expiry. Không xóa record ngay nếu không biết worker có đang hoạt động.

### 15.3. Terminal failure

Ví dụ payment decline là kết quả nghiệp vụ cuối cùng cho command đó. Nếu contract yêu cầu replay decline, request cùng key phải nhận lại decline mà không gọi provider lần nữa. Một command mới cần key mới.

### 15.4. Retryable failure

Ví dụ provider trả lỗi tạm thời trước khi xử lý request. Nếu chắc chắn chưa có effect, operation có thể chuyển RETRYABLE. Cần xác minh:
- Retry giữ cùng key.
- Số lần retry giới hạn.
- Claim lại nguyên tử.
- Không có hai worker cùng retry.
- Error metadata được ghi.
- Deadline và backoff tuân theo policy.

### 15.5. Unknown outcome

Timeout sau khi request đã rời client thường không cho biết provider đã thực hiện hay chưa. Không coi timeout là bằng chứng thất bại. Cần:
- Query provider theo external operation ID hoặc key.
- Retry cùng provider idempotency key nếu được hỗ trợ.
- Chuyển sang trạng thái reconciliation.
- Không tạo operation mới với key khác chỉ để thử lại.

Test phải mô phỏng cả trường hợp provider đã thực hiện và chưa thực hiện trước khi timeout được quan sát.

## 16. Kiểm thử observability và audit

### 16.1. Log và trace

Để điều tra duplicate, có thể ghi:
- Operation ID.
- Idempotency key đã che hoặc hash.
- Scope/tenant.
- Fingerprint version.
- Attempt number.
- Owner token hoặc fencing version.
- State transition.
- Correlation ID.
- Provider operation ID.
- Reconciliation status.

Không ghi raw secret hoặc payload nhạy cảm không cần thiết.

### 16.2. Metric

Các metric hữu ích:
- Số request attempts.
- Số idempotency replays.
- Số conflict do payload khác.
- Số request gặp IN_PROGRESS.
- Số lease reclaim.
- Số unknown outcomes.
- Số reconciliation thành công/thất bại.
- Số duplicate business effect bị chặn.

Metric giúp phát hiện hành vi bất thường nhưng không thay test correctness. Không dùng metric count đơn lẻ để chứng minh atomicity.

### 16.3. Audit trail

Với thao tác tài chính hoặc quyền cao, cần trace từ:
- Client command.
- Idempotency record.
- Business resource.
- Provider operation.
- Ledger/outbox event.
- Replay attempts.

Test cần xác minh các định danh liên kết nhất quán và không có record audit trùng gây hiểu sai số giao dịch thực.

## 17. Bảo mật và dữ liệu trong idempotency store

Idempotency record có thể chứa response hoặc dữ liệu request. Cần xem xét:
- Encryption at rest.
- Access control.
- Retention.
- Redaction.
- Key entropy.
- Tenant isolation.
- Không cho phép đoán key để đọc response.
- Không lưu card data, password hoặc token nếu không cần.
- Không đưa key thô vào metric label có cardinality cao.

Nếu response chứa thông tin cá nhân hoặc dữ liệu thanh toán, replay cần áp dụng authorization hiện tại. Test cần kiểm tra log, trace và response storage không làm rò rỉ dữ liệu.

## 18. Quy trình thiết kế test idempotency

1. **Đọc contract:** xác định operation nào cần idempotency và guarantee cụ thể.
2. **Xác định scope:** tenant, principal, operation, API version và key.
3. **Xác định key lifecycle:** tạo, retry, expiry và reuse.
4. **Định nghĩa fingerprint:** field nghiệp vụ, normalization và field bị bỏ qua.
5. **Xác định state machine:** ABSENT, IN_PROGRESS, COMPLETED, FAILED hoặc RETRYABLE.
6. **Xác định atomic claim:** unique constraint, transaction hoặc cơ chế đồng bộ.
7. **Xác định business invariant:** một resource/effect cho mỗi logical command.
8. **Phân loại side effect:** local database, external provider, broker hoặc nhiều hệ thống.
9. **Phân tích failure windows:** trước claim, sau claim, trước/sau side effect, trước/sau commit.
10. **Định nghĩa replay:** status, body, headers, authorization và IN_PROGRESS behavior.
11. **Xác định recovery:** lease, fencing, provider lookup, outbox hoặc reconciliation.
12. **Thiết kế test tuần tự:** replay sau completion, payload conflict, key mới.
13. **Thiết kế concurrency test:** barrier, connection độc lập và durable assertions.
14. **Fault injection:** dừng tại các bước nhạy cảm và kiểm tra recovery.
15. **Kiểm tra retention:** TTL boundary và cleanup cạnh tranh.
16. **Kiểm tra business concurrency riêng:** key khác nhưng cùng resource.
17. **Lưu bằng chứng:** request, fingerprint, state transition, DB rows, provider effect và trace.
18. **Truy vết:** liên kết test với requirement, API contract và policy vận hành.

## 19. Mẫu biểu dùng trong thực tế

### 19.1. Mẫu idempotency contract

| Field | Nội dung |
|---|---|
| Requirement ID | IDEM-001 |
| Operation | Tên command/API |
| Key location | Header hoặc request field |
| Key scope | Tenant / principal / operation |
| Key format | Length, character set, entropy |
| Retention | TTL và điểm bắt đầu tính |
| Fingerprint fields | Các field có ý nghĩa |
| Ignored fields | Trace ID hoặc metadata được loại |
| Same key/same payload | Replay hoặc processing behavior |
| Same key/different payload | Conflict behavior |
| In-progress behavior | Wait / 202 / conflict / polling |
| Terminal failure | Replay hay policy khác |
| Retryable failure | Điều kiện retry |
| External provider key | Cách truyền và giữ ổn định |
| Evidence | Record, response và business effect |

### 19.2. Mẫu state transition test

| Field | Nội dung |
|---|---|
| Test ID | TC-IDEM-001 |
| Initial state | ABSENT |
| Trigger | Request với key K |
| Expected state | IN_PROGRESS hoặc COMPLETED |
| Owner | Worker/request được claim |
| Competing request | Key/payload/scope |
| Expected transition | State và điều kiện |
| Forbidden transition | Ví dụ COMPLETED quay về IN_PROGRESS |
| Durable evidence | Database record |
| Side effect evidence | Resource/provider/outbox |
| Recovery behavior | Retry/lease/reconcile |

### 19.3. Mẫu concurrency test

| Field | Nội dung |
|---|---|
| Test ID | TC-CONC-IDEM-001 |
| Worker count | Số request đồng thời |
| Connection model | Connection độc lập |
| Synchronization | Barrier / latch / deterministic hook |
| Shared scope/key | Giá trị dùng chung |
| Payload relation | Same / different |
| Start condition | Điểm bắt đầu cạnh tranh |
| Expected winners | Số claimant |
| Expected effects | Số business effect |
| Expected records | Số idempotency record |
| Loser behavior | Replay / in-progress / conflict |
| Final invariant | Điều kiện durable state |

### 19.4. Mẫu failure injection

| Failure point | Injected failure | Expected durable state | Retry behavior |
|---|---|---|---|
| Before claim | Process crash | No claim/effect | Claim mới |
| After claim | Worker crash | IN_PROGRESS/lease | Safe recovery |
| Before DB commit | DB error | Rollback | Retry theo policy |
| After provider effect | Response lost | Outcome unknown | Same provider key/reconcile |
| After commit | Client disconnect | COMPLETED | Replay |
| During outbox publish | Worker crash | Outbox pending | Republish safely |

### 19.5. Mẫu triage duplicate effect

| Field | Nội dung |
|---|---|
| Incident ID | DUP-001 |
| Operation ID | Logical command |
| Idempotency key | Key đã che/hash |
| Scope | Tenant/operation |
| Fingerprint | Hash và version |
| Request attempts | Tổng số lần gửi |
| Claim owners | Worker/lease history |
| Business effects | Số hiệu ứng quan sát |
| Provider operation IDs | ID từ hệ thống ngoài |
| State history | Các chuyển trạng thái |
| Root cause | Atomicity / scope / retry / recovery |
| Evidence | DB, trace, provider statement |
| Corrective action | Fix và regression case |

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Check key rồi mới insert bằng hai thao tác không nguyên tử | Hai request cùng xử lý | Unique constraint/atomic claim |
| Tạo key mới cho mỗi retry | Server coi retry là operation mới | Giữ key qua toàn bộ retry |
| Cùng key nhưng payload khác vẫn replay | Trả kết quả sai cho request mới | So sánh fingerprint và conflict |
| Hash raw JSON bytes | False conflict do thứ tự/format | Canonicalize theo semantics |
| Bỏ field nghiệp vụ khỏi fingerprint | Gộp hai thao tác khác nhau | Xác định field có ý nghĩa |
| Lưu COMPLETED trước business commit | Replay thành công dù effect chưa tồn tại | Commit state/result cùng business write |
| Commit business effect trước khi lưu key | Retry tạo effect trùng | Cùng transaction hoặc recovery pattern |
| Cho rằng DB rollback external payment | Không thể hoàn tác provider effect | Provider key, outbox, saga, reconciliation |
| Xóa IN_PROGRESS khi timeout | Worker cũ có thể vẫn đang chạy | Lease/fencing và recovery |
| Lease không có fencing | Worker stale vẫn ghi được | Fencing token hoặc cơ chế chặn stale owner |
| Chỉ test retry tuần tự | Bỏ sót race condition | Concurrent test với barrier |
| Dùng sleep để tạo race | Test flaky | Barrier, latch và test hook |
| Dùng mock database để chứng minh unique constraint | Không kiểm tra semantics database | Database integration test |
| Chỉ kiểm tra HTTP response | Không phát hiện duplicate side effect | Assert durable business state |
| Nhầm delivery exactly once với effect once | Bỏ sót redelivery | Idempotent consumer và effect invariant |
| Xóa key sau TTL mà không xét business uniqueness | Retry cũ tạo giao dịch mới | Retention và domain constraint |
| Replay response mà bỏ qua authorization | Rò rỉ dữ liệu | Kiểm tra quyền trên mọi replay |
| Gộp key giữa tenant | Cross-tenant collision/data leak | Scope tenant và test isolation |
| Không kiểm tra crash sau external effect | Duplicate payment khi retry | Fault injection và provider reconciliation |

## 21. Checklist trước khi bàn giao

- [ ] Requirement nêu rõ operation nào cần idempotency.
- [ ] Scope của key đã xác định.
- [ ] Client giữ cùng key qua retry của cùng thao tác.
- [ ] Thao tác mới dùng key mới theo contract.
- [ ] Định dạng, độ dài và nguồn key được xác định.
- [ ] Key không được dùng thay authentication/authorization.
- [ ] Fingerprint bao gồm mọi field có ý nghĩa nghiệp vụ.
- [ ] Field volatile được xử lý theo quy tắc rõ ràng.
- [ ] Same key/same payload có expected replay rõ.
- [ ] Same key/different payload có expected conflict rõ.
- [ ] State machine và chuyển trạng thái được mô tả.
- [ ] Atomic claim được bảo vệ bằng unique constraint hoặc cơ chế tương đương.
- [ ] Claim và business writes nội bộ có tính nguyên tử theo guarantee.
- [ ] Business unique constraint được cân nhắc cho invariant quan trọng.
- [ ] Request đồng thời cùng key chỉ có một owner.
- [ ] Request IN_PROGRESS có timeout và response policy.
- [ ] COMPLETED không bị xử lý lại.
- [ ] Response replay không làm lộ dữ liệu hoặc header nhạy cảm.
- [ ] Authorization được áp dụng khi replay.
- [ ] Crash trước claim, sau claim, sau effect và sau commit được kiểm tra.
- [ ] External side effect dùng provider key hoặc reconciliation khi cần.
- [ ] Outbox/consumer xử lý duplicate theo contract.
- [ ] Lease có recovery và chống stale owner nếu được dùng.
- [ ] TTL, cleanup và key reuse có boundary test.
- [ ] Concurrency test dùng barrier/latch và connection độc lập.
- [ ] Test xác minh durable state, business effect và response.
- [ ] Business concurrency với key khác được kiểm tra riêng.
- [ ] Logs, metrics và audit đủ điều tra nhưng không rò rỉ secret.
- [ ] Mọi expected behavior truy vết được đến requirement/API contract.
- [ ] Test failure phân biệt duplicate request, duplicate delivery và duplicate business effect.

## Kết luận

Idempotency chỉ đáng tin cậy khi hệ thống nhận diện đúng các lần thử thuộc cùng một thao tác và giành quyền xử lý một cách nguyên tử. Cùng key và cùng payload phải dùng chung kết quả hoặc trạng thái; cùng key nhưng payload khác phải được xử lý theo conflict policy. Unique constraint, transaction và state machine bảo vệ claim và dữ liệu nội bộ, nhưng không tự tạo transaction chung với provider hoặc broker bên ngoài.

Thiết kế test cần bao phủ request đồng thời, retry, replay, crash ở từng failure window, key hết hạn và side effect bên ngoài. Dùng barrier hoặc latch để tạo cạnh tranh xác định, database với connection độc lập để kiểm tra constraint thật, và fault injection để kiểm tra recovery. Luôn xác minh durable business effect cùng response; số lần request hoặc delivery riêng lẻ không đủ chứng minh tính idempotent. Mỗi guarantee phải được gắn với scope, fingerprint, state transition, retention và bằng chứng cụ thể để có thể truy vết.

