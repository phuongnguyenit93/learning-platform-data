# Invariant của domain

Một nền tảng thanh toán cho phép khách hàng hoàn tiền một phần sau khi đơn hàng đã được thu tiền. Controller kiểm tra số tiền hoàn không vượt số tiền của giao dịch, rồi đưa lệnh vào queue. Hai worker đồng thời đọc cùng một bản ghi và mỗi worker nhận thấy “vẫn còn đủ tiền để hoàn”. Cả hai cùng gọi nhà cung cấp thanh toán. Kết quả, tổng số tiền hoàn vượt số tiền đã thu, dù từng request đều hợp lệ về cú pháp và đều đi qua API có TLS và authentication.

Đây là ví dụ về **invariant của domain (bất biến miền nghiệp vụ)** bị phá vỡ. Một hệ thống có thể bảo vệ mật khẩu và kênh truyền rất tốt nhưng vẫn **mất tính toàn vẹn (integrity)** khi cho phép trạng thái nghiệp vụ đi vào tình huống không thể chấp nhận: hoàn tiền vượt mức, đơn hàng được giao mà chưa thanh toán, quyền truy cập vượt tenant, số dư âm ngoài policy hoặc chứng từ bị sửa sau khi ký duyệt.

Trong **secure architecture**, invariant là những điều kiện **phải luôn đúng tại các điểm trạng thái được coi là hợp lệ**. Việc giữ invariant cần có thiết kế chứ không chỉ thêm câu lệnh if: xác định nguồn dữ liệu có thẩm quyền, nơi thực thi, ranh giới giao dịch, quyền của caller, concurrency, queue/retry, độ mới của quyết định, hậu quả của lỗi và các đường bypass. Một invariant quan trọng thường phải được bảo vệ bằng **nhiều lớp độc lập tương đối**, từ hợp đồng domain tới transaction/constraint và quyền hạ tầng.

Bài **“Invariant của domain”** thuộc chương **Integrity design** của mô-đun **Secure Design Principles**, giúp áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và fail secure khi thiết kế hệ thống. Trọng tâm là **biến yêu cầu toàn vẹn thành bất biến có thể kiểm chứng** trước khi triển khai, nhận diện trust boundaries và giảm số đường có thể thay đổi trạng thái nhạy cảm.

Sau bài học, người đọc có thể:

1. Phân biệt domain invariant với input validation, precondition, postcondition, database constraint, business rule và cryptographic integrity.
2. Xác định invariant từ tài sản, nghiệp vụ, authorization và các tình huống gian lận.
3. Định nghĩa invariant theo trạng thái, tập đối tượng và thời gian.
4. Chọn **aggregate/transaction boundary** phù hợp và xử lý concurrency, idempotency, replay, TOCTOU.
5. Thiết kế enforcement cho API, service, queue, webhook, database, storage và operator.
6. Kiểm thử cả **kết quả nghiệp vụ lẫn side effects** và ghi ADR cho quyết định kiến trúc.

## 1. Invariant của domain là gì?

**Domain invariant** là một phát biểu về trạng thái hoặc quan hệ trong miền nghiệp vụ, mà hệ thống **không được vi phạm trong các trạng thái đã được coi là hoàn tất/hợp lệ**, bất kể actor, API route hay worker nào đã tạo thay đổi.

Ví dụ:

- Tổng số tiền hoàn đã quyết toán **cộng số tiền đang được giữ chỗ cho các lệnh hoàn chưa quyết toán** không vượt số tiền có thể hoàn của một payment.
- Một invoice đã FINALIZED không được sửa amount/currency bằng lệnh cập nhật thông thường.
- Một tài liệu tenant A không thể được chia sẻ với user tenant B nếu policy không cho phép quan hệ cross-tenant.
- Không có shipment CONFIRMED nếu đơn chưa đủ điều kiện thanh toán theo workflow.
- Một mã voucher đơn dụng không được ghi nhận REDEEMED bởi hai order khác nhau.
- Một refund chỉ có thể execute nếu có phê duyệt hợp lệ trên đúng payment, amount, currency và trạng thái.
- Quyền cấp role không được thực hiện bởi chính chủ thể đang yêu cầu nếu policy yêu cầu người duyệt độc lập.

### 1.1. “Luôn đúng” có nghĩa gì trong hệ phân tán?

Không phải mọi thành phần phải thấy cùng một snapshot tại mọi thời điểm. Một hệ thống có **eventual consistency** có thể cho phép read model trễ so với nguồn ghi. Điều quan trọng là xác định:

- Trạng thái **authoritative** nào phải đúng sau mỗi transaction/transition?
- Những trạng thái **tạm thời có kiểm soát** nào được phép trong workflow?
- Có **mốc thời gian hoặc điều kiện hội tụ** nào cho dữ liệu dẫn xuất?
- Trong khoảng chờ, thao tác nào vẫn bị chặn?

Ví dụ sau khi nhận yêu cầu hoàn tiền, domain có thể ở trạng thái RESERVED hoặc EXECUTING, không bắt buộc SETTLED ngay. Invariant đúng nên phát biểu trên tổng **settled + reserved**, không đòi tổng settled thay đổi nguyên tử với nhà cung cấp bên ngoài.

### 1.2. Invariant khác “hệ thống không bao giờ lỗi”

Invariant không có nghĩa mọi request thành công. Trái lại, nhiều khi hành vi đúng là **từ chối, giữ ở trạng thái chờ, cần đối soát hoặc rollback** để bảo vệ dữ liệu. Thiết kế tốt nêu rõ bất biến nào được giữ và điều gì xảy ra khi không thể chứng minh điều kiện.

## 2. Phân biệt invariant và các khái niệm gần nhau

| Khái niệm | Câu hỏi | Ví dụ | Điều còn thiếu |
|---|---|---|---|
| **Input validation** | Dữ liệu nhận có đúng format/range? | amountMinor là số nguyên dương. | Không chứng minh được quyền hoặc giới hạn refund tổng. |
| **Precondition** | Điều kiện cần trước một operation? | Payment đang CAPTURED. | Chưa bảo đảm điều kiện vẫn đúng khi commit. |
| **Postcondition** | Operation cam kết tạo trạng thái gì? | Refund được ghi RESERVED sau khi cấp chỗ. | Phải kiểm tra hậu quả từ tác vụ đồng thời. |
| **Domain invariant** | Những tính chất nào không được phá ở trạng thái hợp lệ? | reserved + settled ≤ refundable. | Cần enforcement tại nơi state thực sự thay đổi. |
| **Database constraint** | DB có từ chối một dạng trạng thái không hợp lệ? | CHECK amount >= 0, UNIQUE operation_id. | Không thay hết policy nghiệp vụ hoặc side effect ngoài DB. |
| **Authorization** | Caller có quyền thực hiện action/resource không? | Manager A được duyệt refund R. | Người có quyền vẫn có thể tạo trạng thái domain bất hợp lệ. |
| **Cryptographic integrity** | Bytes/message có bị sửa mà không phát hiện? | Xác minh chữ ký webhook. | Message đúng nguồn vẫn có thể sai nghiệp vụ/cũ/trùng. |
| **Data consistency** | Các bản sao/thao tác có phản ánh trạng thái theo mô hình nhất quán? | Outbox và state cập nhật cùng transaction nội bộ. | Consistency phù hợp chưa chắc phản ánh rule kinh doanh đúng. |
| **Business rule** | Quy tắc nghiệp vụ nào đang áp dụng? | Đơn trên ngưỡng X cần phê duyệt. | Không phải mọi rule đều là invariant; một số là policy thay đổi theo thời gian. |

### 2.1. Precondition có thể là một phần của invariant

Nếu refund.execute yêu cầu status=APPROVED, đó là precondition. Domain invariant rộng hơn là **không tồn tại refund đã EXECUTED thiếu approval phù hợp**. Để bảo vệ toàn hệ thống, phải đảm bảo không có script/worker/endpoint khác tự ghi EXECUTED.

### 2.2. Bất biến không chỉ là CHECK constraint

CHECK constraint có thể giữ một điều kiện trên một row. Nếu invariant liên quan **nhiều rows, nhiều services hoặc provider bên ngoài**, cần transaction, khóa, reservation, event state, idempotency, đối soát và đôi khi cả **biện pháp phát hiện/sửa sai**.

### 2.3. Integrity không đồng nghĩa confidentiality

Mã hóa giúp giữ bí mật theo cơ chế phù hợp; một record đã mã hóa vẫn có thể mang amount sai. Domain invariant bảo vệ **ý nghĩa và trạng thái**. Tài sản cần cả hai nhóm kiểm soát khi phù hợp.

## 3. Các nhóm domain invariant nên tìm trong thiết kế

| Nhóm | Phát biểu mẫu | Tác động nếu vi phạm |
|---|---|---|
| **Value/range** | Money là số nguyên đơn vị nhỏ nhất, không âm khi policy yêu cầu. | Số dư sai hoặc lỗi tính toán. |
| **Referential integrity** | InvoiceItem thuộc Invoice còn tồn tại, đúng tenant. | Gắn dữ liệu nhầm đối tượng, tài sản mồ côi. |
| **Uniqueness** | Mỗi idempotency key có đúng một logical operation theo scope. | Double charge, double redemption. |
| **State transition** | SHIPPED chỉ xuất phát từ trạng thái được phép. | Giao hàng khi chưa kiểm tra thanh toán. |
| **Aggregate limit** | Tổng reserved + settled không vượt captured. | Hoàn tiền vượt mức. |
| **Authorization/ownership** | Không sửa dữ liệu tenant B dưới principal tenant A. | Lộ hoặc sửa dữ liệu xuyên tenant. |
| **Approval/separation of duties** | Người phê duyệt khác người khởi tạo khi rule yêu cầu. | Gian lận, self-approval. |
| **Temporal** | Grant chưa hết hạn và phù hợp resource version khi dùng. | Dùng approval cũ cho đối tượng đã thay đổi. |
| **Causality/event** | Chỉ ghi settlement khi đối chiếu provider event đúng payment/account. | Ghi nhầm thanh toán. |
| **Side-effect** | Một logical refund không tạo hai provider refunds. | Thiệt hại tài chính thực tế. |
| **Auditability** | Sensitive transition phải có bằng chứng actor/outcome theo policy. | Khó điều tra, thao tác không có trách nhiệm. |
| **Isolation** | Trạng thái request tenant A không rò vào job tenant B. | Cross-tenant corruption. |
| **Retention/lifecycle** | Không xóa chứng từ đang có legal hold nếu policy cấm. | Phá hủy bằng chứng hoặc dữ liệu bắt buộc lưu. |
| **Ordering/version** | Không áp dụng event version 3 sau khi version 4 đã được commit. | Quay lùi state sai thứ tự. |

Một domain thường có cả invariant **chung** và invariant **gắn từng loại thao tác**. Mục tiêu là nêu chính xác điều kiện có thể kiểm chứng thay vì phát biểu mơ hồ “dữ liệu phải hợp lệ”.

## 4. Viết invariant chính xác bằng đối tượng, phạm vi và trạng thái

Phát biểu “Không cho hoàn tiền quá mức” còn thiếu nhiều thông tin. Một invariant có thể dùng để review/test nên có:

1. **Tài sản và owner:** payment nào, merchant/tenant nào?
2. **Đơn vị:** amount theo đơn vị tiền nhỏ nhất và currency nào?
3. **Tập giá trị tính vào giới hạn:** settled, reserved, pending provider outcome?
4. **Nguồn có thẩm quyền:** ledger/bản ghi payment nào quyết định?
5. **Điểm kiểm chứng:** trước/ở commit, trước external side effect, khi reconciliation?
6. **Trạng thái ngoại lệ:** dispute, reversal, chargeback, partial capture được xét ra sao?
7. **Hành vi khi không rõ:** từ chối/giữ chỗ/đối soát, không tạo action trái policy.

### 4.1. Một phát biểu có cấu trúc

~~~text
Invariant FIN-REFUND-01:
  Với mỗi payment P thuộc tenant T và currency C,
  mọi snapshot authoritative đã commit phải thỏa:
    settledRefundMinor(P) + reservedRefundMinor(P)
      <= refundableCapturedMinor(P)
  Các đại lượng phải được tính trên cùng tiền tệ và quy tắc kế toán.
  Không dùng read model eventual-consistent để cấp reservation mới.

Enforcement:
  Reservation trong transaction có điều kiện/khóa phù hợp;
  unique logical operation ID;
  provider call chỉ sau reservation hợp lệ;
  outcome UNKNOWN cần giữ hoặc đối soát reservation theo policy.

Failure:
  Không chứng minh được giới hạn -> không phát provider refund mới.
  Không lấy được provider outcome -> không tự giải phóng reservation.
~~~

Với domain thật, cần định nghĩa cách tính refundableCapturedMinor nếu đã có chargeback, phí hoặc hoàn tiền ngoài hệ thống. **Đừng copy một công thức minh họa mà chưa thống nhất với domain owner và kế toán.**

### 4.2. Invariant là tài liệu sống nhưng phải version hóa

Quy tắc sản phẩm có thể thay đổi: một loại refund mới, nhiều currency, phương thức thanh toán mới, policy approval mới. Mỗi lần thay đổi nên làm rõ liệu invariant cũ còn đúng, có migration nào cần thiết và các job đã tồn tại tuân theo version chính sách nào.

## 5. Từ security objective đến domain invariant

Một quy trình thực tế để tạo bất biến:

1. **Nhận diện tài sản:** tiền, role, owner, contract, tồn kho, giao dịch, dữ liệu tenant.
2. **Xác định sự cố không thể chấp nhận:** mất tiền, self-approval, sửa chứng từ, rò tenant.
3. **Nêu tính chất phải luôn đúng:** không thực hiện payout vượt hạn mức, không cross-tenant write.
4. **Xác định actor/entry point:** client, admin, worker, webhook, cron, migration, operator.
5. **Chọn authoritative state và transaction boundary.**
6. **Liệt kê cạnh tranh/độ trễ:** duplicate message, concurrent requests, stale cache, provider timeout.
7. **Xác định kiểm soát bảo vệ và cách kiểm chứng:** domain methods, database, IAM, policy, tests.

### 5.1. Ví dụ với tài liệu đã phê duyệt

Mục tiêu “chứng từ đã ký không bị sửa trái phép” có thể dẫn đến:

- Document revision FINALIZED không được UPDATE nội dung; chỉnh sửa tạo revision mới.
- Signature record gắn digest của **đúng bytes/canonical representation** được ký và signer có thẩm quyền.
- Revision đã FINALIZED phải có timestamp, signer identity và audit theo policy.
- Không có download link nào trả nội dung khác dưới cùng revision identifier mà không phát hiện.
- Người có quyền sửa draft không tự có quyền finalize hoặc thay signer.
- Migration không được âm thầm rewrite finalized documents.

Một chữ ký số chỉ có nghĩa nếu **nguồn khóa, phạm vi được ký, quy trình xác minh và quyền finalize** đúng. Invariant về tính bất biến của revision vẫn cần enforce ở storage/application.

### 5.2. Ví dụ với quyền truy cập

Mục tiêu “không có cross-tenant write” có thể phát biểu: mọi state transition của resource R chỉ được commit khi actor có quyền trên **resource thuộc tenant thực** của R, được xác định từ authoritative metadata, không từ tenantId tự khai. Đây là invariant cần enforcement ở nhiều entry point, không phải một middleware duy nhất.

## 6. State machine: biểu diễn invariant thành chuyển trạng thái hợp lệ

Một state machine mô tả những trạng thái và cạnh chuyển đổi cho phép. Nó giúp loại các thao tác kiểu setStatus(anyValue) và làm rõ mỗi transition cần bằng chứng gì.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: verified approver + matching scope
    REQUESTED --> REJECTED: rejection policy
    APPROVED --> RESERVED: atomic reservation
    APPROVED --> CANCELLED: cancellation allowed
    RESERVED --> EXECUTING: owner/lease and idempotency
    EXECUTING --> SETTLED: confirmed provider outcome
    EXECUTING --> NEEDS_RECONCILIATION: outcome unknown
    NEEDS_RECONCILIATION --> SETTLED: verified settlement evidence
    NEEDS_RECONCILIATION --> FAILED: verified no effect + release
    RESERVED --> CANCELLED: safe release before call
    REJECTED --> [*]
    SETTLED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

Sơ đồ minh họa một quy trình refund. Không nên suy rằng mọi hệ thống đều cho phép chuyển từ RESERVED về CANCELLED một cách an toàn: nếu external call có thể đã tới provider, cần phân biệt **đã gửi hay chưa gửi** và các trạng thái kết quả không xác định.

### 6.1. Chuyển trạng thái có guard và evidence

Đối với transition APPROVED → RESERVED, guard có thể là:

- Approval thuộc đúng payment/tenant/amount/currency/version.
- Approver được phép và khác requester nếu separation of duties yêu cầu.
- Số tiền còn có thể hoàn đủ theo authoritative ledger.
- Không tồn tại reservation/operation trùng theo idempotency key.
- Policy/approval chưa hết hạn; resource chưa bị hủy/đổi trạng thái cấm.

**Tên trạng thái APPROVED trong message không phải evidence.** Phải truy vấn approved record hoặc xác minh capability được phát bởi nguồn có thẩm quyền.

### 6.2. Không để caller set trực tiếp trạng thái tùy ý

Thay vì updateRefund({status:"SETTLED", amount:...}) từ REST/queue, expose approveRefund(), reserveApprovedRefund(), recordProviderOutcome() và cancelBeforeExecution() với guard riêng. Điều đó hỗ trợ **encapsulation, complete mediation và fail secure**.

## 7. Aggregate boundary: invariant được giữ bởi ai?

Trong domain-driven design, **aggregate** là một ranh giới nhất quán nơi một nhóm entity/value object được quản lý để bảo vệ các invariant cần đúng trong transaction của aggregate. Không nhất thiết mọi domain object phải nằm cùng một aggregate; boundary quá lớn có thể gây contention, quá nhỏ có thể khiến các điều kiện liên quan bị phân tán mà không có cơ chế bảo vệ.

### 7.1. Chọn boundary theo invariant

| Invariant | Boundary tiềm năng | Vì sao |
|---|---|---|
| Order line amount không âm; tổng order đúng | Order aggregate. | Các line thuộc order và cần cập nhật nhất quán. |
| Refund reserved + settled ≤ captured | Payment/refund reservation ledger theo payment. | Cần ràng buộc đồng thời nhiều refund của cùng payment. |
| Voucher chỉ redeem một lần | Voucher redemption record với unique constraint. | Hai order không được cùng tiêu thụ token. |
| Employee không tự duyệt request của mình | Approval workflow và identity policy. | Quan hệ requester–approver xuyên entity. |
| Shipment chỉ khi payment đủ điều kiện | Workflow/saga với authoritative payment evidence. | Thường liên service, không thể transaction chung. |
| File content không thay đổi dưới một revision đã ký | Document revision owner + immutable storage policy. | Ràng buộc nội dung, digest và lifecycle. |

### 7.2. Không đồng nhất class với transaction boundary

Một class có private field và hàm validate() không bảo vệ concurrency khi nhiều process load bản sao rồi save. Cần cách **serialize/compare-and-swap/transaction** theo nguồn lưu trữ. Domain aggregate giúp tập trung rule, nhưng backend persistence phải thực hiện điều kiện đúng lúc commit.

### 7.3. Khi invariant trải qua nhiều aggregate

Không mở rộng một transaction toàn hệ thống chỉ để gom mọi nghiệp vụ vào cùng một object. Đối với điều kiện xuyên service, xác định **protocol bảo đảm an toàn**, có reservation, causal ordering, local constraints, saga và reconciliation. Điều quan trọng là không tạo ra state bất hợp lệ không được kiểm soát, ngay cả khi read models chưa hội tụ.

## 8. Value object và tính đúng đắn của dữ liệu

Các primitive như string, number, boolean có thể cho phép tạo trạng thái sai: amount âm, currency rỗng, email sai format hoặc date không hợp lệ. **Value object** giúp định nghĩa những tập giá trị hợp lệ tại nơi dữ liệu được tạo.

### 8.1. Money không phải float không có ngữ cảnh

~~~typescript
type Currency = "VND" | "USD";

class Money {
  readonly amountMinor: bigint;
  readonly currency: Currency;

  private constructor(amountMinor: bigint, currency: Currency) {
    if (amountMinor < 0n) throw new Error("NEGATIVE_MONEY");
    this.amountMinor = amountMinor;
    this.currency = currency;
  }

  static nonNegative(amountMinor: bigint, currency: Currency) {
    return new Money(amountMinor, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
    return new Money(this.amountMinor + other.amountMinor, this.currency);
  }
}
~~~

Ví dụ dùng bigint và đơn vị tiền nhỏ nhất để giảm lỗi floating-point, nhưng tiền tệ thực tế có quy tắc precision/rounding và có thể cần loại amount âm đối với ledger adjustment. **Không được coi mọi Money đều không âm trong mọi domain**; cần tạo type/value object phù hợp nghiệp vụ và quy tắc hạch toán.

### 8.2. “Make invalid states unrepresentable” có giới hạn

Type system có thể giúp không tạo object thiếu currency, nhưng không bảo vệ được trạng thái DB sai, JSON parse chưa validate, ORM bypass, dữ liệu từ queue hoặc một script sửa thẳng bảng. Bất biến vẫn cần **runtime enforcement và data-plane constraints**.

### 8.3. Tách kiểu nhận dữ liệu khỏi domain type

Input từ client hoặc event nên bắt đầu là unknown/untrusted. Sau validation và lookup authoritative data, application service mới xây value object/command có ngữ nghĩa đúng. Không cast raw JSON thành ApprovedRefund chỉ vì schema có trường approved=true.

## 9. Input validation không thay invariant khi có quyền và trạng thái

Một API có thể validate:

~~~json
{
  "paymentId": "pay-42",
  "amountMinor": 500000,
  "currency": "VND",
  "approved": true
}
~~~

Tất cả các field có thể hợp lệ về kiểu, nhưng **không có bằng chứng** caller sở hữu payment, số tiền còn được hoàn, currency khớp với payment, approval có tồn tại hoặc chưa bị thu hồi. Điều cần giữ là *domain invariant*.

### 9.1. Ví dụ anti-pattern

~~~typescript
// KHÔNG AN TOÀN: chỉ validation và check cũ, sau đó save không điều kiện.
async function refund(req: HttpRequest) {
  const input = refundRequestSchema.parse(req.body);
  const payment = await db.payments.findById(input.paymentId);

  if (input.amountMinor <= payment.capturedMinor) {
    await provider.refund(payment.externalRef, input.amountMinor);
    await db.refunds.insert({
      paymentId: payment.id,
      amountMinor: input.amountMinor,
      status: "SETTLED"
    });
  }
}
~~~

Lỗi gồm: không kiểm tra requester/resource tenant, bỏ qua các refund trước, race giữa workers, gọi provider trước khi reserve, không idempotency, không xử lý unknown outcome và tin kết quả side effect chỉ bằng luồng code.

### 9.2. Đặt guard gần side effect

Một validation ở controller có thể hữu ích cho UX, nhưng **quyết định cuối** phải được áp dụng ở transaction/operation thực sự thay đổi dữ liệu hoặc gọi provider. Những đường batch, queue, webhook và support cũng phải giữ invariant.

## 10. Authorization là điều kiện thiết yếu của state transition

Một command hợp lệ về số học vẫn có thể sai về bảo mật nếu principal không có quyền. Domain invariant thường có phần **ai được thay state nào**.

Ví dụ:

- Refund APPROVED đòi một approver có role phù hợp tại thời điểm duyệt.
- Người ký duyệt phải khác người tạo khi policy yêu cầu.
- Owner/tenant của resource lấy từ DB, không lấy từ body.
- Worker W có IAM được đọc báo cáo nhưng chỉ thực hiện job được API phê duyệt.
- Support operator có quyền sửa metadata không được sửa dòng ledger đã finalized.

### 10.1. Actor có quyền vẫn cần kiểm tra invariant

Một platform administrator được phép kích hoạt quy trình hỗ trợ không nên có đường bypass tính đúng đắn số học của refund, hash của chứng từ hoặc unique redemption. **Authorization rộng không có nghĩa “được phép làm cho dữ liệu không hợp lệ”**; trường hợp can thiệp khẩn cấp cần workflow và audit riêng, có thể có cách sửa có kiểm soát.

### 10.2. PDP, PEP và trusted attributes

~~~mermaid
sequenceDiagram
    participant U as Requester tenant A
    participant API as Refund API / PEP
    participant POL as PDP + trusted attributes
    participant REG as Refund owner/repository
    participant DB as Transactional database
    U->>API: Request refund payment P
    API->>REG: Load payment owner, amount, state, version
    API->>POL: Authorize actor + action + resource + context
    POL-->>API: ALLOW / DENY / INDETERMINATE
    alt ALLOW and valid invariant
      API->>REG: Reserve refund conditionally
      REG->>DB: Atomic state + budget constraint
      DB-->>REG: Commit reservation / conflict
    else No valid ALLOW
      API-->>U: Reject or controlled error, no protected effect
    end
~~~

Authorization phải được gắn với **resource/version/scope thật**. Nếu policy trả ALLOW cho payment P nhưng service ghi payment Q do race hoặc ID bị đổi, enforcement vẫn sai.

### 10.3. Không tự tin quyền trong message

Một event có requestedBy="admin" hoặc approved=true chỉ là dữ liệu do producer kiểm soát. Nếu consumer có service account mạnh, phải có **approved job/approval record hoặc delegated capability có provenance** và kiểm chứng trạng thái, tenant, expiry ở điểm sử dụng.

## 11. Tenant integrity và referential integrity trong SaaS

Một sản phẩm nhiều tenant thường có invariant: **không có quan hệ được tạo giữa các resource thuộc tenant khác nhau ngoài những quan hệ được cấp phép rõ**.

### 11.1. Ví dụ quan hệ dữ liệu

Một invoice thuộc tenant A tham chiếu customerId của tenant B; foreign key invoice.customer_id → customers.id có thể vẫn hợp lệ nếu chỉ dùng ID toàn cục. Nhưng **domain relation sai tenant**.

Vì vậy, ngoài foreign key, có thể cần:

- Composite tenant-scoped keys/unique constraints khi mô hình cho phép.
- Relation validation từ nguồn có thẩm quyền ở transaction phù hợp.
- DB role/RLS và truy vấn tenant-scoped.
- API authorization trên cả parent và target relation.
- Kiểm tra thay đổi tenant/owner theo workflow đặc quyền, không phải patch tự do.

### 11.2. Bất biến minh họa

~~~text
TENANT-LINK-01:
  For every invoice I with customer relation C:
    tenant(I) = tenant(C)
  unless an explicitly approved cross-tenant relation type exists.

Input risk:
  Client submits customerId of another tenant.

Enforcement:
  Service loads I and C from authoritative storage,
  checks relation and caller permission, commits within transaction;
  database design limits orphan/wrong-scope relations where possible.

Tests:
  ID guessing, bulk imports, legacy routes, queue, concurrent owner moves.
~~~

### 11.3. Cẩn thận với RLS và session context

Nếu service đặt tenant context trong DB connection rồi trả connection về pool mà không reset, request sau có thể chạy dưới scope cũ. RLS không thể cứu một thiết kế chuyển tenant context không đáng tin hoặc role có quyền bypass. Phải kiểm tra **cả nguồn context và quyền database thực tế**.

## 12. Concurrency: invariant bị phá dù mỗi request đều đúng

Hai request có thể đều quan sát cùng một snapshot hợp lệ nhưng **tổng hậu quả không hợp lệ**. Đây là lỗi time-of-check/time-of-use (TOCTOU), lost update hoặc write skew tùy cấu trúc dữ liệu và isolation.

### 12.1. Race hoàn tiền

~~~text
Payment P đã thu: 1.000.000 minor units.
Đã settled:        600.000
Đang reserved:      0
Còn có thể hoàn:    400.000

Worker A đọc available=400.000, yêu cầu 300.000.
Worker B đọc available=400.000, yêu cầu 300.000.
Cả hai đều qua if (amount <= available).
A và B cùng gọi provider.

Nếu không có atomic reservation:
  settled/reserved có thể trở thành 1.200.000 > 1.000.000.
~~~

### 12.2. Cơ chế bảo vệ thường dùng

| Cơ chế | Tốt cho | Cần chú ý |
|---|---|---|
| **Conditional update / compare-and-swap** | Thay state khi version/condition còn đúng. | Kiểm tra số rows affected, retry có giới hạn. |
| **Pessimistic lock / serialized transaction** | Invariant cần thao tác đọc–sửa nhất quán. | Contention, deadlock, timeout và phạm vi lock. |
| **Unique constraint** | Một logical key/operation không trùng. | Phải chọn key/scope đúng; không bảo vệ mọi rule. |
| **CHECK constraint** | Giới hạn giá trị trên row theo DB semantics. | Không giải quyết quan hệ xuyên nhiều rows/service. |
| **Serializable isolation** | Nhiều giao dịch cạnh tranh có nguy cơ write skew. | Khả năng abort/retry; test trên DB thật. |
| **Reservation ledger** | Giữ ngân sách/quota trước side effect. | Cần reconcile khi external outcome không rõ. |
| **Single writer per key** | Serialize một số transition theo partition key. | Failover/replay và không giả định broker luôn exactly once. |

Không có một cơ chế tối ưu cho mọi domain. **Chọn theo invariant và bảo đảm thực tế của database, broker và provider**.

### 12.3. DB transaction không bao trùm HTTP provider

Một commit DB có thể thành công rồi provider timeout, hoặc provider thành công trước khi worker ghi kết quả DB. Không thể kết luận “transaction rollback là hoàn tiền chưa xảy ra” khi side effect nằm ngoài DB. Cần thiết kế trạng thái **UNKNOWN_OUTCOME / NEEDS_RECONCILIATION**, idempotency và đối soát.

## 13. Lớp persistence: không để application check là kiểm soát duy nhất

Domain code giữ invariant ở một vị trí logic, nhưng dữ liệu có thể bị tác động qua nhiều entry points: batch, migration, admin console, event consumer, SQL client hoặc phiên bản phần mềm cũ.

### 13.1. Tận dụng constraint gần nguồn dữ liệu

~~~sql
-- Minh họa cho một DB hỗ trợ kiểu số nguyên và CHECK.
CREATE TABLE payments (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  currency TEXT NOT NULL,
  captured_minor BIGINT NOT NULL CHECK (captured_minor >= 0),
  settled_refund_minor BIGINT NOT NULL
    CHECK (settled_refund_minor >= 0),
  reserved_refund_minor BIGINT NOT NULL
    CHECK (reserved_refund_minor >= 0),
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (settled_refund_minor + reserved_refund_minor <= captured_minor)
);

CREATE TABLE refund_operations (
  payment_id TEXT NOT NULL,
  operation_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
  state TEXT NOT NULL,
  PRIMARY KEY (payment_id, operation_id)
);
~~~

Cần review **kiểu số, nguy cơ overflow, concurrency, transaction isolation và cách đồng bộ ledger** theo DB thật. Một CHECK trên summary row có thể giữ ngân sách nếu mọi cập nhật budget đi qua row đó; nếu bảng transaction detail cho phép thay đổi độc lập mà summary không cập nhật, hệ thống vẫn có thể sai.

### 13.2. Atomic reservation với guard

~~~sql
-- Pseudocode trong transaction, với payment/tenant/currency đã xác minh.
UPDATE payments
SET reserved_refund_minor = reserved_refund_minor + :amount,
    version = version + 1
WHERE id = :verified_payment_id
  AND tenant_id = :verified_tenant_id
  AND currency = :verified_currency
  AND version = :expected_version
  AND :amount > 0
  AND settled_refund_minor + reserved_refund_minor + :amount
      <= captured_minor;

-- Chỉ khi đúng một row được cập nhật, tiếp tục ghi
-- refund_operations UNIQUE(operation_id trong payment scope)
-- và outbox trong cùng transaction.
-- Nếu insert operation bị conflict, rollback reservation.
~~~

Đây là cấu trúc minh họa, **không phải SQL production hoàn chỉnh**. Cần xử lý overflow, lock/isolation, duplicate request, thay đổi captured amount, audit, quota và chính sách refund ngoại lệ. Không dùng giá trị tenant_id hoặc currency tự khai làm bằng chứng chủ quyền.

### 13.3. Không cấp toàn quyền cập nhật để “linh hoạt”

Nếu worker chỉ được phép cập nhật state của refund nhưng lại có quyền sửa tất cả bảng ledger, một lỗ hổng trong worker có thể bypass domain logic. Tách database roles, network egress và quyền migration, kết hợp audit **độc lập tương đối với người thao tác**.

## 14. Idempotency là bảo vệ cho logical operation

Broker có thể redeliver message, client có thể retry sau timeout và worker có thể crash sau side effect. Một invariant quan trọng là **mỗi logical command không tạo side effect độc lập nhiều lần do retry ngoài contract**.

### 14.1. Idempotency key không chỉ là một chuỗi bất kỳ

Một key cần được ràng buộc với:

- Principal/tenant hoặc phạm vi business operation.
- Action/resource/amount/currency và canonical request identity.
- Một logical operation ID không đổi qua retry.
- Trạng thái và outcome của operation, kể cả UNKNOWN.
- TTL/retention đủ phù hợp đặc tính provider và rủi ro.

Không để cùng key được tái dùng cho payload khác mà không bị phát hiện. Không tạo key mới cho mỗi lần broker gửi lại **cùng job đã duyệt**.

### 14.2. At-least-once delivery không phải lỗi bảo mật nếu được xử lý đúng

Nhiều broker có thể gửi lại message theo semantics vận hành. Domain phải chịu được duplicate/out-of-order một cách có chủ đích. Một record unique có thể ngăn hai transaction cùng nhận quyền xử lý, nhưng **không bảo đảm exactly-once** với nhà cung cấp bên ngoài nếu provider không hỗ trợ idempotency hoặc đối soát.

### 14.3. Test phải nhìn side effect thật

Một test trả cùng HTTP response cho hai request không chứng minh chỉ có một refund, email hoặc event. Cần kiểm tra provider call, ledger, queue, storage và audit. Kết quả “đã xử lý một lần” phải được đo ở **nơi side effect có hiệu lực**.

## 15. Outbox và event-driven integrity

Khi một transaction nội bộ vừa đổi trạng thái vừa cần phát event, hai thao tác không nguyên tử có thể tạo lỗi:

- DB commit thành công nhưng publish event thất bại → workflow downstream không chạy.
- Publish event thành công nhưng DB transaction rollback → consumer thực hiện việc không có state authoritative.
- Event được publish hai lần → consumer phải chịu duplicate.

### 15.1. Transactional outbox

Một lựa chọn thường gặp là ghi **domain state và outbox record trong cùng transaction nội bộ**, rồi dispatcher publish outbox một cách có thể retry. Consumer dùng idempotency/state check riêng.

~~~mermaid
sequenceDiagram
    participant A as Domain application
    participant DB as Database transaction
    participant O as Outbox
    participant D as Dispatcher
    participant Q as Broker
    participant W as Consumer
    A->>DB: Validate authority + guarded state transition
    DB->>DB: Persist new authoritative state
    DB->>O: Persist event reference in same transaction
    DB-->>A: Commit
    loop Until delivered per dispatch policy
      D->>O: Read undispatched event
      D->>Q: Publish event ID with authenticated producer
      Q-->>D: Delivery acknowledgment
      D->>O: Mark or record attempt
    end
    Q-->>W: Deliver event (possibly duplicate)
    W->>W: Check provenance, job state and idempotency
~~~

**Outbox không tự bảo đảm consumer exactly-once.** Nó giúp không mất event do khoảng trống giữa DB commit và lần phát khi triển khai đúng, nhưng dispatcher, broker và consumer vẫn có thể xử lý trùng. Cần thiết kế retention, duplicate detection, poison messages và quan sát backlog.

### 15.2. Event payload không thay authoritative state

Một event có status=APPROVED/amount=... có thể là bản chụp ở T1, nhưng consumer nhận ở T2 sau khi policy, owner hoặc amount thay đổi. Consumer nhạy cảm cần **kiểm tra state/version/authorization** hoặc dùng grant được bảo đảm đúng semantics trước side effect.

### 15.3. Đừng gửi dữ liệu nguyên bản không cần thiết

Full domain entity trong event có thể lộ PII hoặc thuộc tính nội bộ cho nhiều subscriber và DLQ. Dùng message chứa eventId/jobId/resource ref và chỉ những field được phép cho audience; data minimization là phần của integrity/security contract khi event đi qua boundary.

## 16. Saga và invariant xuyên nhiều dịch vụ

Một hệ thống đặt hàng có thể gồm order service, payment provider, warehouse và shipping service. Không có một database transaction thông thường nào bao trùm tất cả bên. Domain invariant phải được thiết kế theo **protocol nhiều bước**, trong đó mỗi bước có guard và bằng chứng đáng tin.

Ví dụ:

- Không phát lệnh SHIP nếu chưa có xác nhận payment hợp lệ.
- Không hoàn tiền hai lần khi bước giao hàng bị lỗi.
- Không tự chuyển order COMPLETED khi shipment chưa có bằng chứng giao.
- Không chạy compensation nếu action gốc chưa từng có hiệu lực hoặc outcome vẫn UNKNOWN.
- Không chấp nhận event cũ làm đảo ngược trạng thái mới.

### 16.1. Saga cần trạng thái trung gian được định nghĩa

~~~mermaid
flowchart TD
    R["Order REQUESTED"]
    P["Payment RESERVED / AUTHORIZED"]
    C["Payment CAPTURED"]
    W["Fulfillment RESERVED"]
    S["Shipment DISPATCHED"]
    F["Order FULFILLED"]
    E["Needs compensation / reconciliation"]
    R -->|"Authorized order"| P
    P -->|"Capture succeeds"| C
    C -->|"Stock reservation succeeds"| W
    W -->|"Verified ship request"| S
    S -->|"Delivery evidence"| F
    P -->|"Timeout or decline"| E
    C -->|"Stock unavailable"| E
    W -->|"Shipping error"| E
~~~

Cần mô tả rõ **trạng thái nào được phép tồn tại tạm**. Ví dụ order PAID nhưng chưa SHIPPED có thể hoàn toàn hợp lệ. Invariant không phải “mọi đơn đã trả tiền đều được giao tức thời”, mà là “không có shipment mới nếu payment chưa có bằng chứng phù hợp; mọi trạng thái pending quá hạn được phát hiện và xử lý”.

### 16.2. Compensation không nhất thiết đảo ngược thế giới bên ngoài

Hoàn tiền không làm thời gian quay ngược và không thể luôn thu hồi một email đã gửi hoặc một kiện hàng đã xuất kho. Compensation là **một hành động nghiệp vụ mới** có quyền, hạn mức và tác động riêng; nó không phải DB rollback toàn cục.

### 16.3. Bảng trạng thái khi có lỗi phân tán

| Thời điểm lỗi | Bằng chứng sẵn có | Trạng thái/hành động bảo vệ invariant |
|---|---|---|
| Trước payment call | Chưa có side effect bên ngoài. | Có thể hủy reservation theo policy. |
| Sau gửi payment request, không nhận response | Outcome chưa rõ. | Giữ UNKNOWN, đối soát trước retry. |
| Payment đã settled, warehouse từ chối | Có giao dịch đã có hiệu lực. | Chuyển sang compensation được kiểm soát. |
| Shipment đã gửi nhưng event thất lạc | Fulfillment state có thể trễ. | Reconciliation với nguồn shipment, không double-ship. |
| Event đến sau khi order CANCELLED | State mới hơn đã commit. | Không tự hồi sinh order; kiểm tra version/protocol. |

## 17. Authenticity, cryptographic integrity và domain invariant

Một message có chữ ký hợp lệ có thể đảm bảo **nội dung không bị sửa so với bản đã ký** và nguồn có quyền dùng khóa ký theo trust model. Điều đó khác với khẳng định **nội dung đúng quy tắc nghiệp vụ**.

### 17.1. Webhook chính xác về mật mã nhưng sai nghiệp vụ

Ví dụ payment provider gửi event có chữ ký đúng, chứa accountId=merchant-X, paymentRef=ref-42 và amount=500000. Nếu invoice của SaaS thực tế thuộc merchant-Y, hoặc eventId đã xử lý, việc áp dụng event vẫn có thể sai.

Consumer cần kiểm tra:

1. Giao thức xác thực nguồn/chữ ký hoặc MAC chính xác, không tự tin trường signed=true trong body.
2. Event type/schema/issuer/account được chấp nhận.
3. Freshness, eventId, replay và out-of-order theo protocol.
4. Mapping providerRef → payment/tenant từ nguồn có thẩm quyền.
5. Currency, amount, merchant account và trạng thái tương ứng.
6. State transition và version có hợp lệ không.
7. Các side effect downstream có idempotency và audit.

**Chữ ký không thay được domain mapping, authorization hay idempotency.**

### 17.2. Checksum không đồng nghĩa authenticity

Một file kèm SHA-256 được công bố trên cùng nguồn có thể giúp phát hiện corruption tình cờ nếu digest được lưu/đối chiếu đúng, nhưng nếu attacker có thể sửa cả file và digest, nó không đảm bảo nguồn tin cậy. Với chứng từ cần bằng chứng nguồn, dùng cơ chế chữ ký/MAC phù hợp, quản lý khóa, xác minh digest và **bind đúng revision, loại tài liệu, tenant, signer, thời điểm theo hợp đồng**.

### 17.3. Canonicalization và payload binding

Nếu ký một JSON string nhưng sau đó parse/serialize lại theo cách đổi ý nghĩa hoặc bỏ field quan trọng, hệ thống có thể xác minh một nội dung nhưng thực hiện nội dung khác. Hãy định nghĩa rõ bytes/representation được ký, cấu trúc được chấp nhận và những field phải nằm trong phạm vi xác thực. Với bất kỳ thuật toán nào, **xác minh phải áp vào đúng dữ liệu được dùng để quyết định side effect**.

### 17.4. Replay không bị loại bởi chữ ký hợp lệ

Một event cũ vẫn có thể xác minh chữ ký tốt. Độ mới và chống phát lại là một phần khác của giao thức, thường cần event ID/timestamp, state version và idempotency. Thời gian hệ thống có thể lệch; test đúng cửa sổ clock skew và xử lý when replay store unavailable.

## 18. Audit, append-only ledger và integrity của lịch sử

Tính toàn vẹn không chỉ là trạng thái hiện tại. Với thanh toán, phân quyền hoặc chứng từ, cần biết **ai thay đổi gì, dựa trên bằng chứng nào và thay đổi đó có được sửa/xóa sau này không**.

### 18.1. Khi nào dùng append-only model?

Một ledger có thể lưu event/entry mới cho adjustment thay vì UPDATE transaction lịch sử. Điều này giúp giữ dấu vết nhưng **không tự ngăn entry gian lận**. Mỗi entry mới vẫn cần authorization và invariant:

- Debit/credit hoặc điều kiện cân đối theo mô hình kế toán được chọn.
- Không trùng logical operation.
- Không ghi adjustment vượt thẩm quyền.
- Mỗi entry có actor, transaction reference, immutable identifier và audit.
- Compensation không xóa bằng chứng của thao tác cũ.

### 18.2. Ví dụ invariant cho double-entry journal

~~~text
LEDGER-POST-01:
  Mỗi journal entry đã POSTED phải thỏa:
    tổng debit == tổng credit
  trong cùng accounting basis/currency theo mô hình được thiết kế.
  Entry POSTED không bị sửa amount tùy ý;
  reversal phải tạo các entry mới có liên kết và quyền thích hợp.

Không nên:
  Chỉ kiểm tra balance ở UI trước khi ghi;
  cho phép script admin UPDATE trực tiếp posted rows;
  tính tổng bằng các số float thiếu quy tắc làm tròn.
~~~

Trong hệ đa tiền tệ, quy tắc FX, rounding và tài khoản trung gian cần được xác định bởi domain experts; đây không phải công thức áp dụng máy móc cho mọi sổ sách.

### 18.3. Audit phải tách quyền khỏi workload được kiểm tra

Một worker được quyền append audit không nên có quyền xóa hoặc sửa toàn bộ audit/retention. Có thể dùng log storage tách quyền, kiểm soát quyền quản trị, versioning, hash chaining hoặc chữ ký theo rủi ro, nhưng nếu cùng một actor kiểm soát cả event lẫn key/trust anchor, bằng chứng vẫn có thể bị thao túng.

### 18.4. Audit failure là một quyết định policy

Nếu hoạt động nhạy cảm đòi audit bắt buộc, lỗi audit sink cần có cách xử lý đã duyệt: ghi bền trong transaction/outbox hoặc dừng một số hành động. Không chấp nhận một hành động có hiệu lực mà **không thể truy vết** chỉ vì logging service tạm không sẵn sàng, trừ khi policy xác định cách phục hồi và bằng chứng thay thế.

## 19. Temporal invariant: thời gian và phiên bản cũng là dữ liệu

Nhiều invariant không chỉ đúng/sai theo giá trị mà còn phụ thuộc **khi nào**.

Ví dụ:

- Approval có hiệu lực tới thời điểm X và chỉ cho version V của refund.
- Access grant bị revoke, không cho phép đọc sau mốc hiệu lực theo SLA.
- Inventory reservation hết hạn phải được giải phóng có kiểm soát.
- Một certificate hoặc signed capability chỉ được dùng trong khoảng validity.
- Promotion không được áp cho đơn ngoài thời hạn, trừ giao dịch được chốt đúng lúc theo policy.
- Không áp dụng event version cũ sau khi state version mới đã có hiệu lực.

### 19.1. Dùng thời gian từ nguồn có thẩm quyền

Client có thể tự gửi requestTime hoặc expiry; không nên dùng trường đó làm bằng chứng duy nhất. Chọn nơi chốt thời gian như transaction/database clock hoặc service authority phù hợp; định nghĩa timezone và clock skew. Khi nhiều hệ thống tham gia, cần phân biệt **business effective time**, event time và processing time.

### 19.2. Không dùng cache ALLOW vô thời hạn

Authorization decision cache phải gắn với subject/action/resource/context/policy version và TTL phù hợp. Nếu owner, role hoặc resource state đổi, phải có chiến lược invalidate/re-evaluate. **Một authorization ALLOW cũ không phải invariant bảo đảm quyền vĩnh viễn.**

### 19.3. Expiry không tự xoá external side effect

Một reservation hết hạn không đồng nghĩa provider đã xác nhận **không thực hiện giao dịch**. Nếu đã gửi lệnh nhưng outcome chưa rõ, tự giải phóng ngân sách refund có thể cho phép hoàn tiếp quá mức. Cần state riêng cho **unknown outcome và reconciliation**, không sử dụng một timeout như bằng chứng thất bại.

## 20. Data integrity qua API, batch, migration và đường phụ

Một invariant chỉ bảo vệ được ở API chính là **bảo vệ chưa hoàn chỉnh**. Những đường khác thường có quyền rộng hơn để xử lý vận hành:

- GraphQL resolver hoặc endpoint cũ gọi repository trực tiếp.
- Bulk import dùng updateAny() và bỏ qua domain operation.
- Event consumer lấy status/owner/amount từ message và save.
- Support tool có quyền thay field protected mà không có workflow.
- SQL migration sửa row lịch sử hoặc tắt constraints.
- Replication/recovery/backup restore mang snapshot cũ vào hệ mới.
- CI/CD deploy bản service bỏ guard hoặc dùng role DB superuser.
- Scheduled job thao tác nhiều tenant dùng singleton currentTenant.
- Third-party webhook giả approval/status đã xác minh mà không check mapping.

### 20.1. Phân loại đường thay đổi state

| Đường vào | Identity | Có quyền đổi gì | Enforcement cần có |
|---|---|---|---|
| User REST API | Human principal | Command đúng resource. | AuthN/AuthZ, domain guard, transaction. |
| Webhook receiver | Partner identity | Verified event processing. | Source, merchant mapping, state, replay. |
| Queue worker | Workload principal + job context | Execute approved job. | Registry, version, IAM, idempotency. |
| Support operator | Named admin principal | Khắc phục trong scope. | Approval, reason, audit, no raw arbitrary update. |
| Data migration | CI/CD/release identity | Thay schema/data có kiểm soát. | Review, dry-run, pre/post invariant checks. |
| Recovery/backup | Recovery principal | Restore snapshot và replay events. | Version, reconciliation, access separation. |
| Analytics/export | Read-only workload | Không thay authoritative state. | Read scoping, no write privilege. |

### 20.2. Không lạm dụng “god repository”

Nếu mọi module được cấp interface runSql(sql) hoặc updateAny(table, id, patch), **bề mặt có thể phá invariant** rất lớn. Encapsulation tốt sử dụng operation có ngữ nghĩa hẹp, quyền DB giới hạn và guard ở các điểm có side effect.

### 20.3. Migrations là thay đổi nghiệp vụ

Một migration đổi precision, đặt status mặc định hoặc nạp lại dữ liệu có thể phá rule dù code mới đúng. Trước rollout cần:

1. Xác định invariant cũ/mới và trạng thái legacy cần chuyển.
2. Scan dữ liệu hiện tại xem có trường hợp vi phạm.
3. Lập migration có phiên bản, transaction/batch và khả năng rollback phù hợp.
4. Không disable constraints vô thời hạn hoặc dùng skipValidation không audit.
5. Validate dữ liệu sau chuyển, theo dõi lỗi và có runbook.
6. Phân biệt quyết định sửa record với quyết định thay domain rule.

## 21. Case study 1: refund integrity trong hệ thống SaaS nhiều tenant

Một SaaS vận hành payment orchestration cho tenant A/B. Khách hàng có thể yêu cầu hoàn một phần; manager phê duyệt nếu vượt ngưỡng; refund worker gọi provider; webhook cập nhật kết quả; operator có quyền xử lý lệnh bị treo.

### 21.1. Tài sản và sự cố cần tránh

- **Tiền đã thu và tiền hoàn:** tổng hoàn vượt số được phép.
- **Tenant ownership:** lệnh của tenant A tác động payment của B.
- **Approval:** refund phải được phê duyệt đúng amount/currency/resource, theo separation of duties khi áp dụng.
- **External side effect:** không hoàn trùng do retry/crash.
- **Ledger/audit:** phản ánh provider outcome và actor/executor.
- **Credential:** worker không dùng KMS/payment token ngoài mục đích.
- **Data exposure:** không xuất card value, token provider hoặc PII trong queue/log.

### 21.2. Các invariant được đặt mã để kiểm thử

| ID | Invariant | Nguồn có thẩm quyền |
|---|---|---|
| **RF-01** | settled + reserved ≤ refundable captured. | Payment budget ledger. |
| **RF-02** | Refund tenant/payment/merchant/currency khớp. | Payment registry. |
| **RF-03** | EXECUTED phải có approval theo policy phù hợp amount/version. | Approval registry và state machine. |
| **RF-04** | Approver khác requester nếu threshold yêu cầu. | Identity/approval service. |
| **RF-05** | Một operationId không tạo hai logical refunds. | Operation ledger + provider idempotency. |
| **RF-06** | Không release reservation nếu provider outcome vẫn UNKNOWN. | Reconciliation state. |
| **RF-07** | Event cũ hoặc từ account khác không chuyển state. | Verified provider mapping + version. |
| **RF-08** | Không có side effect khi authorization DENY/INDETERMINATE. | PEP, workflow và audit. |
| **RF-09** | Export/notification không tiết lộ payment secrets. | Output contract, data policy. |
| **RF-10** | Mọi protected transition có requester, approver, executor, outcome. | Audit/outbox record. |

### 21.3. Kiến trúc yếu

~~~mermaid
flowchart LR
    U["User A"]
    API["Refund API: body tenantId + role"]
    Q["Shared queue: status=APPROVED"]
    W["Worker: DB admin / provider token"]
    DB[("All-tenant DB")]
    PSP["Payment provider"]
    HOOK["Webhook: trust payload status"]
    U --> API --> Q --> W
    W --> DB
    W --> PSP
    PSP --> HOOK --> DB
~~~

Điểm yếu: role/tenant từ payload, không kiểm tra budget cùng transaction, worker có quyền rộng, không giữ reservation, provider call trước khi ghi authoritative state, webhook tin account từ body và không có idempotency.

### 21.4. Kiến trúc có ranh giới bảo vệ invariant

~~~mermaid
flowchart TD
    U["Authenticated requester"]
    APPROVER["Verified independent approver"]
    PSP["Payment provider"]
    subgraph CTRL["API/domain integrity boundary"]
      API["Refund API + authorization PEP"]
      POL["Policy and resource ownership"]
      REF["Refund aggregate / state machine"]
      LED[("Transactional payment budget + operation ledger")]
      JOB[("Approved operation registry + outbox")]
    end
    subgraph EXEC["Asynchronous executor boundary"]
      Q["Broker: ACL + limited message"]
      W["Refund worker: scoped workload identity"]
      REC["Reconciliation process"]
    end
    subgraph OUT["External events and audit"]
      WH["Webhook verifier + merchant mapping"]
      AUD[("Protected audit")]
    end
    U --> API
    APPROVER --> POL
    API --> POL
    API --> REF
    REF --> LED
    REF --> JOB
    JOB --> Q --> W
    W --> JOB
    W --> LED
    W --> PSP
    PSP --> WH
    WH --> LED
    WH --> AUD
    W --> REC
    REC --> PSP
    REC --> LED
    API --> AUD
    W --> AUD
~~~

### 21.5. Luồng đúng từ request tới settlement

1. API xác minh requester và policy refund trên payment/resource/tenant.
2. Nếu cần approval, tạo record gắn đúng amount, currency, state, version và approver.
3. Domain operation kiểm tra state và payment budget từ nguồn có thẩm quyền.
4. Trong transaction, reserve budget có guard và ghi refund operation + outbox.
5. Dispatcher publish jobId; worker dùng workload identity với quyền hạn chế.
6. Worker đọc approved operation, state, TTL, scope, idempotency; không tin approved=true trong message.
7. Worker gọi provider với operation ID ổn định và credential theo merchant/scope.
8. Ghi outcome SETTLED/FAILED/UNKNOWN theo evidence; reconciliation khi cần.
9. Webhook xác thực nguồn, mapping account, event ID và state; không tự tăng hoàn tiền.
10. Audit toàn bộ chain; một notification hoặc export chỉ lấy dữ liệu theo policy riêng.

### 21.6. Kịch bản đối kháng cần test

- Hai refund 300.000 đồng cùng đọc budget 400.000 đồng: chỉ reservation phù hợp được commit.
- User A đưa paymentId của B: không tạo refund/job/call provider.
- Chữ ký webhook đúng nhưng payment thuộc merchant khác: không đổi ledger.
- Worker crash sau provider success: retry không tạo logical refund thứ hai.
- Approver tự duyệt khoản vượt ngưỡng: bị chặn.
- Operator replay event cũ: không vượt state/version.
- Audit sink lỗi: hoạt động theo policy, không làm mất bằng chứng bắt buộc.
- Mọi test hợp lệ đối chứng phải thực sự hoàn tiền qua mock provider và ledger trong môi trường thử.

## 22. Case study 2: tính toàn vẹn của tài liệu được phê duyệt

Một hệ thống quản lý hợp đồng có các trạng thái DRAFT, IN_REVIEW, APPROVED, FINALIZED. Sau FINALIZED, khách hàng có thể tải một revision cố định; sửa đổi phải tạo revision mới.

### 22.1. Invariant đề xuất

- Một revision FINALIZED không được thay body, attachment list hoặc digest dưới cùng revisionId.
- Approval gắn với **đúng revision hash**, approver identity và policy.
- Người có quyền edit draft không tự có quyền finalize.
- Một tenant không thể finalize một tài liệu thuộc tenant khác.
- Mỗi download chỉ trả nội dung đúng revision và quyền người tải.
- Search index có thể trễ nhưng không được cung cấp **nội dung đã bị thu hồi quyền** ngoài chính sách.
- Audit của finalized transition phải có actor, version và outcome.
- Migration hoặc restore không âm thầm thay nội dung revision cũ.

### 22.2. Bảo vệ ở các lớp

| Lớp | Kiểm soát |
|---|---|
| Domain | Revision state machine, approval–hash binding. |
| Application PEP | Verified principal + action/resource/tenant authorization. |
| Persistence | Version/unique constraints, hạn quyền UPDATE finalized data, immutable revision model. |
| Storage | Object versioning và policy chống ghi đè khi cần. |
| Cryptography | Digest/chữ ký đúng dữ liệu và signer trust theo yêu cầu. |
| Distribution | Download broker, cache/revocation policy, không dùng URL tùy ý. |
| Audit | Protected append-only transition evidence theo chính sách. |
| Recovery | Kiểm tra digest/ownership/revision khi restore. |

### 22.3. Lỗ hổng tưởng như nhỏ

Nếu UI chặn sửa khi FINALIZED nhưng API bulkUpdate vẫn cho update body, invariant bị phá. Nếu file body được lưu trong bucket với object key cố định và worker có quyền overwrite, revisionId có thể trỏ tới nội dung đã đổi dù database vẫn ghi FINALIZED. Nếu chỉ có hash lưu **cùng quyền sửa file**, attacker có thể sửa cả file và hash. **Phải xác định ranh giới quyền thực**, không chỉ tình trạng của domain object trong bộ nhớ.

## 23. Thiết kế nhiều lớp phòng vệ cho invariant

Một invariant quan trọng thường nên có các lớp bảo vệ khác nhau:

| Lớp | Mục tiêu | Ví dụ |
|---|---|---|
| **Presentation/input** | Giảm lỗi do input sai. | Input schema chỉ nhận số nguyên và loại action hợp lệ. |
| **Authentication/authorization** | Chặn người hoặc service không có quyền. | PEP kiểm tra refund trên payment thuộc tenant. |
| **Domain state machine** | Ngăn transition trái nghiệp vụ. | Không EXECUTE trước APPROVED. |
| **Application transaction** | Đồng bộ quyết định và thay đổi state. | Reserve budget + outbox atomically. |
| **Database constraint/lock** | Chặn state xấu khi code có race/bypass. | CHECK, UNIQUE, conditional update. |
| **Workload least privilege** | Giảm thiệt hại khi worker/controller bị lỗi. | DB role chỉ có operation cần thiết. |
| **Integration boundary** | Chặn phản hồi sai nguồn/trùng/cũ. | Webhook signature, account mapping, idempotency. |
| **Monitoring/reconciliation** | Phát hiện/sửa lệch giữa nhiều hệ thống. | Đối soát provider ledger và audit. |

### 23.1. Các lớp phải độc lập tương đối

Nếu mọi lớp gọi một hàm isValid() chung nhưng đều dựa vào cùng tenantId từ client, chúng có thể cùng mắc một lỗi nguồn dữ liệu. Defense in depth hiệu quả hơn khi **DB role, constraints, authoritative metadata và policy** có thể chặn một số lỗi của code cấp cao.

### 23.2. Không tăng lớp chỉ để có nhiều lớp

Một quy tắc kiểm tra bị copy 10 lần có thể khó bảo trì và lệch phiên bản. Hãy có một **định nghĩa invariant rõ** cùng các enforcement tại boundary phù hợp, thay vì logic khác nhau tùy route. Với những kiểm soát trùng nhiệm vụ, cần test giữ tương thích khi rule thay đổi.

### 23.3. Bounded contexts và ownership

Ai có quyền thay trạng thái authoritative? Nếu Payment service sở hữu ledger, Report service không nên update bảng payment trực tiếp. Khi cần dữ liệu từ service khác, dùng hợp đồng có ý nghĩa và quyền phù hợp thay vì chia sẻ admin DB credential. Tách service không đủ nếu IAM/DB vẫn cho phép mọi service sửa mọi bảng.

## 24. Mô hình hóa và kiểm chứng invariant

### 24.1. Viết invariant thành predicate

Một cách hình thức hóa đơn giản:

~~~text
For every payment p:
  p.refundedSettledMinor >= 0
  p.refundedReservedMinor >= 0
  p.refundedSettledMinor + p.refundedReservedMinor
    <= p.refundableCapturedMinor

For every refund r where r.state == EXECUTED:
  exists approval a:
    a.refundId == r.id
    a.tenantId == r.tenantId
    a.amountMinor == r.amountMinor
    a.currency == r.currency
    a.appliesToResourceVersion == r.approvedResourceVersion
    a.isValidAccordingToPolicyAtRequiredTime

For every operation ID in one defined scope:
  number of logically distinct external executions <= allowed cardinality

For every document revision d where d.state == FINALIZED:
  contentRef/digest cannot be replaced through ordinary update paths
~~~

Chữ “isValidAccordingToPolicyAtRequiredTime” phải được làm rõ trong thiết kế thật: dùng policy tại thời điểm approval hay execution, có expiry và revoke như thế nào. Nếu không xác định thời điểm, predicate chưa thể kiểm thử.

### 24.2. Design by contract

Với một domain operation, mô tả:

- **Input/provenance:** command từ actor đã xác minh, resource metadata authoritative.
- **Preconditions:** trạng thái, quyền và dữ liệu cần cho operation.
- **Postconditions:** state mới, operation record và event/side effect được phép.
- **Invariant:** tính chất luôn đúng ở mọi commit hợp lệ.
- **Failure semantics:** trường hợp nào từ chối, retry, conflict, unknown outcome.
- **Evidence:** audit/version/ledger field chứng minh operation đã xảy ra.

### 24.3. Kiểm chứng hình thức khi rủi ro cao

Một số workflow có thể mô hình hóa state machine bằng bảng transition, property tests hoặc công cụ formal modeling như TLA+ cho tính chất safety/liveness. Chúng giúp tìm kịch bản xen kẽ khó thấy, nhưng **mô hình đúng không tự chứng minh implementation đúng**; phải đối chiếu runtime, database isolation, broker semantics và quyền IAM thật.

### 24.4. Invariant safety khác liveness

- **Safety:** “Không bao giờ xảy ra hai lần hoàn tiền ngoài logical operation”.
- **Liveness:** “Một job hợp lệ cuối cùng được xử lý hoặc kết thúc có lý do rõ”.

Một workflow chỉ chặn mọi action có thể đạt safety nhưng thất bại về khả dụng. Bài test tốt cần cả **negative paths và good paths**, đồng thời giữ rõ ưu tiên không làm mất tiền/tính toàn vẹn khi dependency lỗi.

## 25. Kỹ thuật kiểm thử invariant

Không chỉ test một method. Cần test **mọi đường tạo state**, cùng những tác động thật của hệ thống.

### 25.1. Unit tests trên domain operation

Kiểm tra mọi transition bị cấm, giới hạn amount, version mismatch, người duyệt sai hoặc dữ liệu thiếu. Với value object, thử boundary values: 0, số âm, số rất lớn, currency mismatch và rounding.

~~~typescript
test("domain không cho approve refund khác resource/version", () => {
  const refund = RefundFixture.pending({
    id: "refund-A",
    tenantId: "tenant-A",
    amountMinor: 300000n,
    expectedPaymentVersion: 5
  });

  const grant = ApprovalFixture.verified({
    refundId: "refund-B",
    tenantId: "tenant-A",
    amountMinor: 300000n,
    paymentVersion: 5
  });

  expect(() => refund.approve(grant)).toThrow("APPROVAL_SCOPE_MISMATCH");
  expect(refund.snapshot().state).toBe("PENDING");
});
~~~

Đây là pseudocode; việc gọi Verified grant chỉ có giá trị khi fixture sản xuất đúng loại evidence từ nguồn tin cậy. Unit test không thay integration tests trên registry/DB.

### 25.2. Integration tests trên database thật

Kiểm tra conditional update/unique constraint cùng **nhiều transaction đồng thời**. Một unit mock repository có thể không mô phỏng isolation, deadlock hoặc sự khác biệt giữa READ COMMITTED và SERIALIZABLE. Với rule nhiều rows, test các interleaving có thể gây write skew.

### 25.3. Property-based và model-based tests

Sinh nhiều chuỗi operation ngẫu nhiên như approve, reserve, cancel, settle, retry, revoke, expire và provider event. Sau mỗi transition đã commit, so predicate invariant trên state authoritative. Với model-based tests, so state machine mong đợi với implementation, chú ý các thao tác duplicate và out-of-order.

~~~typescript
const operations = [
  "REQUEST", "APPROVE", "RESERVE", "SEND",
  "SETTLE", "FAIL", "CANCEL", "REPLAY", "EXPIRE"
] as const;

propertyTest(
  generateOperationSequence(operations, { maxLength: 120 }),
  async sequence => {
    const harness = await RefundHarness.withFakeProvider();
    for (const command of sequence) {
      await harness.tryCommand(command);
      const state = await harness.authoritativeSnapshot();
      expect(state.settledMinor + state.reservedMinor)
        .toBeLessThanOrEqual(state.refundableCapturedMinor);
      expect(await harness.hasUnauthorizedTransition()).toBe(false);
    }
  }
);
~~~

Mã giả tập trung vào **property**, không dùng một thư viện cụ thể. Nếu harness bỏ qua provider side effect hoặc tất cả lệnh đều bị từ chối, test có thể PASS giả; cần test đối chứng và dữ liệu quan sát đầy đủ.

### 25.4. Fault injection và chaos có giới hạn

Giả lập crash sau DB commit trước publish, sau provider success trước response, giữa hai transaction, khi policy timeout, khi worker mất lease, khi key/identity bị rotate và khi DLQ replay. Chỉ chạy trên **môi trường kiểm thử được phép** với tài khoản và provider mock/sandbox phù hợp.

### 25.5. Các đường bypass

Thử cùng một state transition qua REST, GraphQL, queue, import, migration fixture, support tool, trực tiếp repository và IAM. Nếu API chặn nhưng DB role của worker vẫn có quyền sửa tùy ý, ranh giới chưa đủ vững.

## 26. Ma trận kiểm thử invariant của domain

Bộ test dưới đây nhằm minh họa cách chuyển invariant thành bằng chứng. Hãy chọn trường hợp phù hợp với nghiệp vụ thật; không chạy kiểm thử thanh toán hoặc dữ liệu tenant thật ngoài phạm vi được phép.

| ID | Kịch bản | Kỳ vọng |
|---|---|---|
| **DI-01** | Create refund với amountMinor = 0 hoặc âm. | Bị từ chối, không có reservation/call provider. |
| **DI-02** | Amount vượt giới hạn kiểu số/overflow ở DB. | Bị phát hiện/không commit state sai. |
| **DI-03** | Currency của refund khác payment. | Không commit approval/reservation. |
| **DI-04** | Tổng settled + reserved vượt refundable captured. | DB/domain chặn transaction. |
| **DI-05** | Hai refund cạnh tranh cùng budget còn lại. | Chỉ reservation hợp lệ được commit. |
| **DI-06** | Hai transaction cập nhật các rows khác nhau gây write skew. | Invariant tổng vẫn đúng theo isolation/ledger thiết kế. |
| **DI-07** | Duplicate operationId với cùng payload. | Idempotent replay, không tạo logical refund mới. |
| **DI-08** | Duplicate operationId nhưng amount/target khác. | Conflict, không chuyển quyền sang operation khác. |
| **DI-09** | Refund chuyển PENDING thẳng SETTLED. | State machine/domain DB guard từ chối. |
| **DI-10** | Approver grant thuộc refundId khác. | Approval không được sử dụng. |
| **DI-11** | Approval amount/currency/version sai. | Transition bị chặn và audit đúng. |
| **DI-12** | Requester tự duyệt khi policy yêu cầu approver độc lập. | Không có approved transition. |
| **DI-13** | User A chỉ biết paymentId tenant B. | Không có data/side effect cross-tenant. |
| **DI-14** | Token hợp lệ nhưng sai audience hoặc role scope. | Không thành principal có quyền refund. |
| **DI-15** | Worker mTLS hợp lệ nhưng job không tồn tại. | Không thực hiện action. |
| **DI-16** | Queue message có approved=true/tenant=B do caller tự khai. | Worker dùng registry, không tin message để cấp quyền. |
| **DI-17** | Message replay sau job CANCELLED/REVOKED. | Không hồi sinh job và không có side effect. |
| **DI-18** | Provider báo kết quả nhưng sai merchant/payment mapping. | Ledger không cập nhật sai resource. |
| **DI-19** | Chữ ký webhook không hợp lệ hoặc message bị sửa. | Không áp dụng transition. |
| **DI-20** | Webhook hợp lệ nhưng event cũ/trùng. | State/idempotency xử lý đúng contract. |
| **DI-21** | Worker crash sau DB commit trước publish. | Outbox vẫn có thể phát sau recovery. |
| **DI-22** | Dispatcher publish lại một outbox event. | Consumer không tạo side effect logic trùng. |
| **DI-23** | Provider xử lý refund nhưng response thất lạc. | Không retry bằng operation ID mới; reconciliation. |
| **DI-24** | Worker giải phóng reservation khi outcome UNKNOWN. | Bị chặn cho đến khi đủ evidence. |
| **DI-25** | PDP trả DENY. | Không có job/reservation/provider call trái quyền. |
| **DI-26** | PDP timeout/INDETERMINATE. | Không fail-open và không có protected side effect. |
| **DI-27** | DB version đổi giữa authorization và commit. | Conditional guard/re-evaluation xử lý conflict. |
| **DI-28** | Cache stale còn ALLOW sau role revoke. | Revoke/freshness policy đúng, không privilege escalation. |
| **DI-29** | Invoice liên kết customer của tenant khác. | Referential/domain tenant guard chặn. |
| **DI-30** | DB connection giữ tenant A khi xử lý job B. | Không có cross-tenant query/corruption. |
| **DI-31** | Voucher single-use redeem đồng thời ở hai order. | Chỉ một redemption hợp lệ. |
| **DI-32** | Inventory reservation bị tiêu thụ trùng sau retry. | Không bán/vượt quota ngoài contract. |
| **DI-33** | Shipment event đến trước payment confirmation. | Không tạo SHIPPED trái điều kiện. |
| **DI-34** | Compensation gọi refund khi payment outcome chưa rõ. | Chuyển reconciliation, không double effect. |
| **DI-35** | Service khác update thẳng finalized document. | Data-plane policy/constraint chặn. |
| **DI-36** | Document content đổi nhưng revisionId/digest cũ. | Integrity verification hoặc immutability policy phát hiện. |
| **DI-37** | Role reader cố cập nhật ledger qua bulk import. | Không có đường bypass domain protection. |
| **DI-38** | Admin support dùng updateAny(status) sai workflow. | Quyền/transition/audit kiểm soát. |
| **DI-39** | Migration thêm default status thiếu hợp đồng. | Pre/post migration integrity checks bắt lỗi. |
| **DI-40** | Restore snapshot cũ rồi replay event mới. | Version/idempotency/reconciliation giữ state. |
| **DI-41** | Audit sink lỗi khi cần bắt buộc audit. | Không mất bằng chứng bảo vệ theo policy. |
| **DI-42** | KMS/trust root bị cấu hình sai. | Không chấp nhận signature/evidence sai nguồn. |
| **DI-43** | Một provider credential bị chiếm cố gọi operation ngoài scope. | Broker/IAM/workflow giảm blast radius. |
| **DI-44** | User A gọi refund hợp lệ, provider mock hoàn tất. | Good path thành công, ledger và audit đúng. |
| **DI-45** | Concurrent export job của hai tenant dùng shared worker. | Không lẫn ownership/state/cache/outputs. |
| **DI-46** | API trả 403 nhưng outbox/job đã được tạo trước đó. | Test phát hiện side effect trái quyền, không chấp nhận. |
| **DI-47** | Query read model trễ cho available budget. | Không dùng dữ liệu stale để cấp reservation. |
| **DI-48** | Child job fan-out thử mở rộng scope/amount. | Scope attenuation/approval mới được thực thi. |

### 26.1. Cách kiểm chứng một test “DENY” thực sự đạt

Kiểm tra các mặt đồng thời:

- HTTP/gRPC response, status và error contract.
- Database authoritative rows/version/budget/ledger.
- Outbox và message đã được tạo hoặc publish.
- Payment provider mock/sandbox đã bị gọi hay chưa.
- Object storage/export output và cache có dữ liệu sai không.
- Audit ghi actor, executor, decision, outcome phù hợp.
- Workload IAM/DB role thực tế có bypass được không.

**Chỉ HTTP 403 chưa đủ** nếu side effect đã xảy ra trước khi phản hồi.

### 26.2. Các nhóm test cần dữ liệu đối chứng

- Cùng request đúng role + đúng tenant phải chạy thành công.
- Test concurrency phải xác minh **hai worker thực sự cạnh tranh**, không chỉ chạy tuần tự.
- Test webhook duplicate phải xác minh event đầu được xử lý.
- Test outbox phải xác minh dispatcher/consumer thực sự hoạt động.
- Test version mismatch phải tạo được lần cập nhật version thật trước khi commit.
- Test legal hold/immutability phải có record chịu sự kiểm soát đó.

Nếu mọi operation đều bị từ chối do fixture lỗi, các negative tests có thể PASS giả.

## 27. Quy trình design review invariant trước triển khai

Một buổi review có thể theo chuỗi:

1. **Phạm vi domain:** mô tả actor, tài sản, operation, nguồn dữ liệu và trạng thái.
2. **Mục tiêu integrity:** điều gì tuyệt đối không được xảy ra về tiền, quyền, tài liệu, dữ liệu tenant.
3. **Phát biểu invariant:** công thức/predicate đủ cụ thể, nêu trạng thái hợp lệ và thời điểm kiểm tra.
4. **Trust boundary:** vẽ input từ client, event, webhook, operator, DB, provider, control plane.
5. **Nguồn có thẩm quyền:** owner, ledger, policy, approved grant, version, resource metadata.
6. **Ownership:** aggregate/service nào được phép mutate authoritative state; interface public nào?
7. **Enforcement:** domain guards, PEP, transaction, DB constraints, IAM, provider mapping.
8. **Concurrency:** kiểm tra interleavings, write skew, locks, isolation, optimistic version, retries.
9. **Distributed protocol:** outbox, saga, idempotency, compensations, UNKNOWN_OUTCOME.
10. **Time/revocation:** quyết định quyền tại T1 còn dùng được tại T2 không? Có expiry/grant model?
11. **Failure semantics:** khi thiếu chứng cứ, timeout, policy indeterminate hoặc key/cert invalid?
12. **Bypass inventory:** API cũ, GraphQL, batch, migration, support, DLQ, DB direct path.
13. **Bằng chứng:** negative tests, property-based/model-based, fault injection và good path.
14. **Quản trị:** owner, ADR, policy version, migration plan, monitoring và residual risks.

### 27.1. Checklist nhanh

- [ ] Mỗi invariant được viết thành mệnh đề cụ thể, có dữ liệu và phạm vi rõ?
- [ ] Phân biệt input validation, authorization, invariant và cryptographic integrity?
- [ ] Có state machine và những transition bị cấm được biểu diễn rõ?
- [ ] Aggregate/transaction boundary giữ các điều kiện cần atomicity?
- [ ] Đã xác định authoritative write model, tránh tin read model stale?
- [ ] Database constraints/locking/version guard được chọn theo loại race?
- [ ] Object/tenant ownership lấy từ nguồn có thẩm quyền, không từ input tự khai?
- [ ] PEP bảo vệ mọi đường có side effect, kể cả worker và admin tool?
- [ ] Dữ liệu trong event/webhook có provenance và state check, không được tin mù?
- [ ] Mỗi logical operation có idempotency semantics qua retry/replay?
- [ ] External outcome UNKNOWN có quy trình đối soát, không tự release guard?
- [ ] Saga compensation có quyền và guard riêng, không giả làm rollback tuyệt đối?
- [ ] Policy revoke, expiry và resource version có tác động đúng thời điểm?
- [ ] Không cấp DB superuser/shared credential cho worker ít quyền?
- [ ] Finalized records/ledger có phương thức chỉnh sửa được duyệt và audit?
- [ ] Migration, backup restore, DLQ và support path được review?
- [ ] Fail secure khi policy/KMS/registry/DB không xác minh được?
- [ ] Có test trực tiếp trên DB concurrency và side effect integration?
- [ ] Có property tests, fault injection, good path và quan sát kết quả cuối?
- [ ] ADR có owner, tradeoff, residual risk và điều kiện review lại?

## 28. Mẫu ADR cho domain invariant quan trọng

~~~text
Tiêu đề:
  Bảo vệ payment/refund domain invariants trong SaaS đa tenant

Bối cảnh:
  Nhiều API/worker/webhook/merchant có thể cùng tác động payment.
  Request retry, queue redelivery, provider timeout và operator replay
  tạo nguy cơ vi phạm ngân sách refund và quan hệ quyền.

Tài sản:
  Tiền đã thu/hoàn, payment ownership, approvals, provider credentials,
  transaction ledger, KMS keys, audit, tenant isolation.

Threat model:
  User tenant A gửi paymentId của B.
  Producer ít quyền giả approved=true trong event.
  Worker hoặc provider integration có thể bị lỗi/chiếm.
  Cạnh tranh hai refund và provider outcome không xác định.
  Không mặc định attacker có cloud root; control plane phân tích riêng.

Invariants:
  RF-01: settled + reserved <= refundable captured.
  RF-02: payment/refund/merchant/tenant/currency phải khớp.
  RF-03: không EXECUTE khi thiếu approval đúng scope/version.
  RF-04: separation of duties khi policy yêu cầu.
  RF-05: không hai logical refunds từ cùng operation ID.
  RF-06: UNKNOWN không tự release reservation.
  RF-07: webhook stale/foreign account không đổi state.
  RF-08: DENY/INDETERMINATE không tạo protected side effect.
  RF-09: không leak secret/PII qua queue/log.
  RF-10: mọi protected transition có audit actor/executor.

Authority và ownership:
  Refund domain owner giữ state machine/approved command.
  Payment ledger authoritative giữ tổng ngân sách và operation record.
  PDP/PIP lấy role, tenant, merchant mapping từ nguồn đáng tin.
  Gateway/client input không được dùng làm quyền.

Enforcement:
  AuthN/AuthZ tại API/worker; approval bound to exact scope.
  Conditional SQL reservation + CHECK + UNIQUE + transaction/outbox.
  Worker có workload identity và IAM/DB role tối thiểu.
  Provider call có operation ID ổn định, idempotency/reconciliation.
  Webhook xác minh signature/provenance + account/state/version.
  PEP tại DLQ replay/support và đường migration có kiểm soát.

Temporal và lỗi:
  Approval expiry, resourceVersion, revoke policy được ghi rõ.
  Unknown provider outcome -> reconciliation trước retry/release.
  Không fallback ALLOW/plaintext hoặc superuser nếu PDP/KMS lỗi.
  Retry có backoff/limit và state guard.

Bằng chứng:
  DI-01..DI-48 chọn các case phù hợp, negative và good path.
  Concurrent DB tests; property-based state sequences.
  Fault injection trước/sau commit/provider call/ack.
  Audit và side effect verification; direct DB/queue path tests.

Đánh đổi:
  Thêm transaction coordination, outbox, reservation ledger,
  idempotency và đối soát; tăng latency/complexity có kiểm soát.
  Đổi lại giảm double-refund, cross-tenant corruption và lỗi retry.

Residual risks:
  Provider contract không đáp ứng idempotency yêu cầu.
  Credentials hoặc control plane bị chiếm; insider privileged change.
  Sai rule kế toán, migration cũ, provider data không khớp.
  Công việc recovery thủ công cần phê duyệt và audit độc lập.

Owner:
  Payment domain, Security, Platform/DB, SRE và Finance owner.
  Review lại khi thêm refund type/currency/provider, webhook,
  queue consumer, settlement rule, migration hoặc quyền IAM mới.
~~~

## 29. Những hiểu lầm thường gặp

**“Invariant chỉ là kiểm tra form input.”** Input hợp lệ về kiểu không chứng minh quyền, aggregate budget hay state machine; cần guard tại nguồn thực thi.

**“Đã dùng transaction thì không còn race.”** Transaction còn phụ thuộc isolation, phạm vi dữ liệu và điều kiện cập nhật. Hai giao dịch có thể gây write skew nếu không có guard phù hợp.

**“CHECK constraint bảo vệ mọi nghiệp vụ.”** Một CHECK row không tự bảo vệ tổng across many rows/services hoặc provider side effect.

**“Domain class có private field thì DB không thể bị sửa sai.”** Các đường migration, raw SQL, queue và worker có thể bỏ qua class; cần giới hạn quyền/data-plane constraints.

**“Mọi trạng thái trung gian đều là invariant violation.”** Một job RESERVED/EXECUTING có thể hợp lệ; cần phân biệt trạng thái authoritative và eventual-consistent read view.

**“mTLS hoặc signed webhook đủ để tin nghiệp vụ.”** Mã hóa/chữ ký giúp chứng minh peer/source/integrity của bytes trong điều kiện nhất định; không chứng minh tenant/resource/approval đúng.

**“Approved trong JSON là phê duyệt có giá trị.”** Approval phải xuất phát từ nguồn có thẩm quyền, gắn actor/action/resource/version và được kiểm tra khi dùng.

**“Một user có role admin được phép sửa mọi state.”** Quyền làm operation không đồng nghĩa quyền phá bất biến tài chính, tính bất biến của chứng từ hay audit.

**“Idempotency bảo đảm exactly-once trên toàn hệ phân tán.”** Cần hiểu broker/provider semantics, trạng thái UNKNOWN và đối soát. DB-only unique constraint không tự ngăn provider effect trùng.

**“Provider timeout chứng minh lệnh chưa xảy ra.”** Provider có thể hoàn tất trước khi response bị mất. Retry mù có thể tăng side effect.

**“Saga compensation là rollback hoàn hảo.”** Một số tác động bên ngoài không đảo ngược được; compensation là operation riêng có giới hạn và bằng chứng.

**“Outbox giúp mọi consumer không bao giờ xử lý trùng.”** Dispatcher có thể publish lại; consumer vẫn cần idempotency/state guard.

**“Không cần kiểm tra quyền ở worker vì API đã kiểm tra.”** Worker phải kiểm tra job context/provenance và quyền thực thi theo mô hình; có thể có đường publish trực tiếp hoặc quyền thay đổi theo thời gian.

**“Chỉ cần gọi updateStatus ở một service.”** Nếu raw DB roles hoặc support tool bypass, invariant vẫn có thể bị phá.

**“Chữ ký số chứng minh tài liệu hợp lệ về nội dung.”** Chữ ký có thể chứng minh nguồn/tính toàn vẹn bytes trong mô hình tin cậy, nhưng không đảm bảo người ký có quyền nghiệp vụ hoặc nội dung đúng rule.

**“Kết quả HTTP 403 nghĩa là không có lỗi integrity.”** Nếu job, file hoặc provider call đã được tạo trước khi trả 403, side effect trái quyền vẫn xảy ra.

**“Test toàn DENY chứng minh an toàn.”** Một hệ thống không thực hiện được gì sẽ PASS nhiều negative tests; phải có good path và bằng chứng consumer/provider thực sự chạy.

**“Quy tắc kế toán đơn giản có thể dùng nguyên cho mọi currency.”** Precision, FX, reversal và ledger rules phụ thuộc domain; phải thống nhất với chuyên gia nghiệp vụ và test các biên.

## 30. Câu hỏi tự đánh giá và bài tập

1. Domain invariant khác input validation ở điểm nào? Nêu một trường hợp input đúng kiểu nhưng domain sai.
2. Phân biệt precondition, postcondition và invariant của một refund.
3. Vì sao trạng thái RESERVED có thể là hợp lệ trong workflow bất đồng bộ?
4. Khi nào cần viết bất biến trên cả settled và reserved thay vì chỉ settled?
5. Vì sao cryptographic integrity không chứng minh payment event đúng nghiệp vụ?
6. Hãy phát biểu một invariant rõ phạm vi cho voucher single-use.
7. Hãy phát biểu một invariant cross-tenant cho invoice → customer relation.
8. DFD của hệ thống nhiều service cần đánh dấu những nơi nào có thể mutate authoritative state?
9. Aggregate boundary giúp giữ nhất quán như thế nào? Vì sao class đơn lẻ chưa đủ?
10. Một value object Money nên giữ những điều kiện gì? Có nên dùng float cho tiền một cách tùy ý không?
11. Vì sao approval phải gắn đúng amount/currency/resource version?
12. Người phê duyệt có role hợp lệ nhưng tự duyệt request của mình có luôn được phép không?
13. So sánh conditional update, unique constraint và transaction isolation trong bảo vệ invariant.
14. Cho hai worker cùng đọc available=400000 và hoàn 300000 mỗi người; hãy chỉ ra race.
15. Khi reservation insert bị duplicate operationId sau UPDATE budget, transaction nên xử lý thế nào?
16. Vì sao state machine ở memory không thay DB concurrency control?
17. Nếu provider đã hoàn tiền nhưng response mất, ledger phải ghi trạng thái nào trước khi đối soát?
18. Idempotency key nên gắn những thuộc tính nào để tránh dùng lại cho payload khác?
19. Vì sao outbox không loại bỏ việc consumer nhận duplicate event?
20. Một webhook có chữ ký đúng nhưng merchantRef khác nên được xử lý thế nào?
21. Một compensation refund trong saga có thể cần quyền mới gì?
22. Safety invariant và liveness property khác nhau như thế nào?
23. Khi quyền của user bị thu hồi trong lúc job chờ, cần chọn mô hình recheck hay approved grant ra sao?
24. Một signed document revision có thể bị thay dù digest trong DB không đổi bằng đường nào?
25. Vì sao audit cần phân biệt requester, approver, executor và replay operator?
26. Tại sao một global DB admin credential phá giả định về domain ownership?
27. Có những đường phụ nào thường bypass state-machine operation?
28. Một migration có thể phá invariant mà API vẫn chạy đúng như thế nào?
29. Khi database READ COMMITTED có nhiều transaction, loại test nào phát hiện write skew?
30. Làm sao dùng property-based testing cho một state machine có retry/out-of-order events?
31. Vì sao kiểm tra response 403 chưa chứng minh không có protected side effect?
32. Trong hệ export tài liệu, những invariant nào kết hợp integrity với authorization và privacy?
33. Hãy viết 5 negative tests cho refund, voucher, tenant relation, signed document và DLQ replay.
34. Hãy viết 3 good-path tests đối chứng để tránh PASS giả của negative tests.
35. Hãy đề xuất một ADR khi thay đổi luật refundableCapturedMinor cho một provider mới.
36. Hãy lập bảng invariant → authoritative state → enforcement layer → fault case → test evidence cho một ứng dụng thực tế.

**Kết luận:** **Invariant của domain** là những tính chất về dữ liệu và trạng thái nghiệp vụ mà hệ thống phải giữ đúng tại các điểm được coi là hợp lệ, bất kể request đến từ API, worker, webhook, script hay công cụ vận hành. Thiết kế integrity tốt bắt đầu từ **tài sản và điều không thể chấp nhận**, phát biểu bất biến chính xác, chọn **aggregate/transaction boundary** hợp lý, sử dụng **authorization, state machine, database constraints, concurrency control, idempotency và đối soát** đúng vai trò. Kết hợp **fail secure, least privilege, defense in depth, trust-boundary review và kiểm thử side effect thực tế** giúp bảo vệ hệ thống không chỉ trước input xấu mà còn trước race, replay, stale state, lỗi phân tán và đường bypass.

