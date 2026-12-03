# Bảo vệ event consumer path

Trong kiến trúc hướng sự kiện (*event-driven architecture*), một API thường kiểm tra quyền rất chặt trước khi cho phép người dùng cập nhật đơn hàng, hoàn tiền hoặc xuất dữ liệu. Nhưng cùng hành động đó có thể được thực hiện **gián tiếp** bởi consumer khi một event xuất hiện trong topic, queue hoặc event bus. Nếu consumer tin rằng “message đã nằm trong broker thì chắc chắn hợp lệ”, một producer bị chiếm quyền, một đường replay hoặc một công cụ gửi lại message có thể **bỏ qua kiểm tra an toàn của API**.

Ví dụ: API hoàn tiền chỉ cho nhân viên có quyền hoàn tiền tối đa 5 triệu đồng sau khi yêu cầu được duyệt. Một consumer nhận event PaymentRefundRequested rồi gọi cổng thanh toán với quyền của service. Nếu bất kỳ producer nào có quyền ghi topic cũng có thể gửi amount = 50 triệu và trạng thái approved = true, việc bảo vệ ở API không ngăn được hoàn tiền trái phép. Đây là dạng **bypass qua event consumer path**.

Trong chương **Non-bypassability**, yêu cầu thiết kế là **không có đường nào có thể đi vòng các kiểm soát bảo mật bắt buộc**, kể cả đường bất đồng bộ, đường quản trị, cơ chế retry, replay hay dead-letter queue. Bài học tập trung vào các cách xác định ranh giới tin cậy, xác minh nguồn sự kiện, kiểm soát quyền và ngữ cảnh tại consumer, giảm đặc quyền của workload, kiểm soát trạng thái, chống lạm dụng khả năng replay và xử lý lỗi theo hướng bảo vệ hệ thống.

## 1. Event consumer path là gì?

Một hệ thống xử lý sự kiện thường có những thành phần:

- **Producer:** API, dịch vụ nghiệp vụ, lịch chạy tự động hoặc tích hợp bên ngoài phát event.
- **Transport:** topic, queue, event bus hoặc hệ thống streaming, chịu trách nhiệm chuyển/giữ message theo những bảo đảm cụ thể.
- **Consumer:** tiến trình hoặc worker đăng ký nhận event, xác minh điều kiện và thực hiện xử lý.
- **Downstream resources:** database, object storage, API thanh toán, secret manager hoặc dịch vụ thông báo mà consumer sử dụng.
- **Error path:** retry, retry topic, dead-letter queue (DLQ), công cụ replay, quy trình khôi phục thủ công và cơ chế đối soát.

Một đường nghiệp vụ có thể đi qua nhiều nhánh:

~~~mermaid
flowchart LR
    USER["User"] --> API["Refund API: xác thực và kiểm tra quyền"]
    API --> DB[("DB: giao dịch và yêu cầu")]
    DB --> OUT["Transactional outbox"]
    OUT --> BROKER["Topic / Queue"]
    BROKER --> CON["Refund consumer: xác minh event và trạng thái"]
    CON --> PAY["Payment provider"]
    CON --> AUD[("Audit")]
    BROKER --> RETRY["Retry / DLQ"]
    RETRY --> REVIEW["Công cụ replay có phân quyền"]
    REVIEW --> CON
~~~

Bề mặt tấn công không chỉ nằm ở API ngoài Internet. Nó bao gồm **quyền publish tới topic, quyền sửa cấu hình routing, khả năng gửi message theo schema, quyền subscribe/consume, quyền replay từ DLQ, quyền sửa trạng thái DB và credential của consumer**. Kẻ tấn công có thể cố đi tới downstream operation từ một trong các đường đó.

### 1.1. Event khác với command

- **Event** mô tả một việc đã xảy ra theo nguồn phát có thẩm quyền, ví dụ OrderPaid, PaymentAuthorized hoặc InvoicePublished.
- **Command** biểu thị yêu cầu thực hiện một hành động, ví dụ RefundPayment hoặc ExportReport.

Thực tế có hệ thống đặt tên message mang hình thức event nhưng **consumer dùng nó như command**. Khi message có thể trực tiếp khiến tiền được hoàn, quyền được cấp hoặc dữ liệu được gửi ra ngoài, consumer phải kiểm tra quyền và trạng thái tương xứng với **tác động thực**, không dựa vào hậu tố của tên event.

### 1.2. Vì sao đường bất đồng bộ dễ bỏ sót?

API thường có middleware authentication/authorization; consumer có thể không đi qua middleware đó. Producer và consumer có thể do các nhóm khác nhau sở hữu, chạy dưới danh tính workload khác nhau, xử lý message sau nhiều phút hoặc nhiều ngày và không còn phiên user hiện tại. Một sự kiện đến qua retry/replay có thể đi theo đường xử lý không giống yêu cầu trực tiếp ban đầu.

**Bất biến cần bảo vệ:** mọi hành động nhạy cảm mà consumer thực hiện phải được cho phép trong ngữ cảnh nghiệp vụ và kỹ thuật thích hợp, **bất kể event đến từ API chính, một producer nội bộ, retry, DLQ hay công cụ replay**.

## 2. Non-bypassability trong một pipeline event

**Non-bypassability** nhấn mạnh rằng điểm kiểm soát đã thiết kế không thể bị né bằng một lộ trình thực thi khác. Với hệ thống sự kiện, cần kiểm soát ít nhất ba lớp riêng:

1. **Quyền gửi/nhận:** producer nào được publish vào topic/queue nào; consumer nào được subscribe, ack hoặc chuyển tiếp; ai được sửa ACL/routing?
2. **Tính hợp lệ của event:** nguồn có đáng tin, message có đúng loại/schema/phiên bản, thông tin có toàn vẹn và đúng ngữ cảnh, có bị replay hoặc giả nguồn không?
3. **Quyền thực hiện side effect:** hành động cụ thể trên giao dịch, tenant, tài nguyên hoặc external API còn được phép tại thời điểm thực thi không?

Một lời gọi có thể qua lớp thứ nhất mà vẫn phải bị chặn ở lớp thứ hai hoặc thứ ba.

| Câu hỏi | Ví dụ kiểm soát | Không thay thế được điều gì? |
|---|---|---|
| Ai publish? | Broker ACL, workload identity, chứng thực nguồn hoặc signature/MAC khi phù hợp. | Producer có quyền vẫn có thể bị chiếm hoặc gửi dữ liệu sai nghiệp vụ. |
| Message có đúng dạng? | Parser, schema/version, giới hạn dữ liệu, allowlist event type. | Schema hợp lệ không chứng minh người yêu cầu được hoàn tiền. |
| Event có thực sự xảy ra? | Bản ghi nguồn có thẩm quyền, transaction/outbox, trạng thái nghiệp vụ. | Kiểm tra tồn tại bản ghi chưa đủ để thực hiện side effect mới. |
| Được thực thi không? | Policy trên action + resource + tenant, hạn mức, trạng thái/phê duyệt. | Một quyết định ALLOW có thể cần ràng buộc với phiên bản đối tượng và thời điểm. |
| Chỉ thực hiện hợp lệ một lần? | Idempotency key, inbox/ledger, transaction và đối soát. | Dedup không chứng minh authorization hoặc loại bỏ mọi race. |
| Có thể kiểm toán? | Audit độc lập, nguồn event, requester, consumer, outcome. | Log không tự chặn được thao tác sai và không nên chứa secret. |

**Cấm đường tắt bảo mật** không đồng nghĩa phải gọi cùng một policy service qua mạng ở mọi bước. Các kiểm soát có thể được phân tầng, cache có thời hạn và gắn điều kiện, hoặc sử dụng chứng thực/phê duyệt đã được ràng buộc. Mục tiêu là **không một đường vận hành nào được bỏ qua các điều kiện bắt buộc**.

## 3. Mô hình đe dọa: attacker điều khiển được những gì?

Trước khi chọn công nghệ, hãy đặt ra các kịch bản thực tế, tách biệt **biết cấu trúc event** và **có quyền gửi message**.

| Kịch bản | Năng lực của attacker | Mục tiêu cần ngăn |
|---|---|---|
| User độc hại | Gửi request API hợp lệ về cú pháp, sửa ID/tenant/payload. | API không tạo event chứa hành động ngoài quyền. |
| Producer ít đặc quyền bị chiếm | Có credential publish vào một số topic, có thể tạo payload bất thường. | Không kích hoạt consumer đặc quyền hoặc vượt tenant/phạm vi. |
| Credential publish bị lộ | Gửi message trực tiếp, không qua controller nghiệp vụ. | Chặn event giả, giảm phạm vi publish và side effect. |
| Consumer bị chiếm | Có quyền subscribe, DB, storage hoặc gọi đối tác đúng danh tính service. | Hạn chế thiệt hại bằng least privilege, hạn mức và kiểm soát downstream. |
| Người vận hành có quyền replay | Có thể chọn message và yêu cầu chạy lại. | Không vượt phê duyệt, không thực hiện lại tác vụ nhạy cảm sai chính sách. |
| Sự cố transport | Giao message trùng, lệch thứ tự, muộn hoặc mất phản hồi. | Xử lý idempotent, không bypass trạng thái và không mở quyền khi lỗi. |
| Producer tích hợp ngoài | Gửi webhook hoặc event được ký bằng credential đối tác. | Chỉ chấp nhận nguồn/loại event và tài nguyên đã liên kết đúng. |
| Người sửa control plane | Thay topic policy, routing, consumer deployment hoặc secret. | Phân tách quyền quản trị, ghi audit và bảo vệ đường thay đổi. |

Quan trọng: **broker được xác thực không làm nội dung message trở thành sự thật tuyệt đối**. Một service có quyền publish có thể mắc lỗi hoặc bị xâm nhập. Consumer cần phân biệt dữ liệu có thể tin ở mức nào, dữ liệu nào bắt buộc kiểm tra lại qua nguồn có thẩm quyền và điều kiện nào phải giữ đến lúc tạo side effect.

## 4. Bản đồ ranh giới tin cậy từ producer tới downstream

Một pipeline thường có nhiều ranh giới:

~~~mermaid
flowchart TD
    U["User / đối tác"] -->|"Input chưa tin cậy"| P["Producer API"]
    P -->|"Kiểm tra quyền và commit"| S[("Source of truth")]
    S --> O["Outbox / dispatcher"]
    O -->|"Danh tính producer"| B["Broker: topic ACL"]
    B -->|"Message không mặc nhiên có quyền"| C["Consumer: validate + authorize"]
    C -->|"Trạng thái + idempotency"| D[("DB / inbox ledger")]
    C -->|"Workload IAM tối thiểu"| E["External API / KMS / Storage"]
    B --> L["DLQ / retry"]
    L -->|"Replay có kiểm soát"| C
    C --> A[("Audit và cảnh báo")]
~~~

Các câu hỏi kiểm tra theo đường đi:

- **User → API:** danh tính requester có được xác minh ở server, quyền trên tài nguyên và tenant có được kiểm tra trước khi tạo yêu cầu không?
- **API → DB/outbox:** event có được tạo từ **trạng thái đã commit** và ngữ cảnh được xác minh, hay từ payload client tự khai?
- **Dispatcher → Broker:** danh tính producer được gắn đúng workload và chỉ có quyền publish topic cần thiết không?
- **Broker → Consumer:** consumer kiểm tra loại event, schema, namespace/tenant, nguồn phát và các trường định danh ở mức tin cậy cần thiết chưa?
- **Consumer → DB/đối tác:** hành động có gắn với bản ghi còn hợp lệ, idempotency, trạng thái và phê duyệt không? Service credential có được giới hạn không?
- **DLQ → Replay:** ai được quyền gửi lại, thay payload hoặc đổi đích? Có bỏ qua policy hoặc tạo side effect trùng không?
- **Consumer → Audit:** có ghi được requester, producer, event, consumer và kết quả mà không để lộ token hoặc dữ liệu nhạy cảm không?

**Tránh dựa vào một giả định chung:** nếu cả producer, queue và consumer chỉ tin cùng một tenantId do user gửi, nhiều lớp kiểm tra vẫn có thể bị vượt đồng thời. Các lớp nên xác minh nguồn thông tin và áp dụng giới hạn bổ trợ, độc lập tương đối.

## 5. Xác thực producer và bảo vệ broker

### 5.1. Cấp quyền theo topic và vai trò workload

Broker ACL/IAM nên trả lời rõ:

- Producer nào được **publish** vào topic hoặc routing key nào?
- Consumer group nào được **subscribe/consume**, ack và quản lý offset?
- Ai được tạo/xóa topic, sửa retention, đổi consumer group, thay ACL hoặc cấu hình DLQ?
- Service ít đặc quyền có thể publish vào topic kích hoạt **thanh toán, cấp quyền hoặc xóa dữ liệu** không?
- Môi trường development/staging có bị kết nối nhầm broker hoặc topic production không?

Một service thông báo chỉ cần gửi event NotificationRequested không nên có quyền publish PaymentRefundApproved. Một worker chỉ xử lý báo cáo không cần quyền quản trị cluster hoặc thay routing của luồng tài chính.

Tùy broker, có thể tách topic theo miền nghiệp vụ, độ nhạy, môi trường và nguồn gửi. Tách topic chỉ có giá trị nếu **policy publish/subscribe và quyền control plane** được cấu hình tương ứng.

### 5.2. Broker authentication khác business authorization

Một credential hợp lệ chứng minh “service A được kết nối/publish” trong phạm vi policy của broker. Nó **không** chứng minh:

- User đứng sau request của A có quyền với đơn hàng.
- Trường approved trong payload là sự phê duyệt thật.
- Event không trùng, không muộn, không sai thứ tự.
- Hành động side effect vẫn hợp lệ sau khi trạng thái nghiệp vụ thay đổi.

Các kiểm tra này thuộc về nguồn phát có thẩm quyền, consumer và hệ thống downstream tùy kiến trúc.

### 5.3. Integrity của message qua ranh giới

Một broker đáng tin thường bảo vệ giao tiếp và có ACL; ở những ranh giới có nhiều tổ chức, nhiều kênh vận chuyển hoặc rủi ro sửa payload, có thể dùng **chữ ký/MAC** hoặc envelope có chứng thực nguồn khi phù hợp.

Nếu áp dụng, cần xác minh đúng khóa, issuer/kênh, phạm vi tài nguyên, phiên bản schema, thời gian/chống replay và cách canonicalize payload. Không tin một trường signature do client gửi nhưng dùng khóa/URL xác minh do client tự chọn. **Chữ ký đúng chỉ xác nhận nguồn/tính toàn vẹn theo hợp đồng, không tự chứng minh quyền nghiệp vụ hoặc rằng nội dung vẫn hợp lệ ở thời điểm thực thi.**

## 6. Thiết kế event envelope giảm khả năng bị giả mạo

Một event có thể mang metadata để truy vết và kiểm chứng:

~~~json
{
  "eventId": "evt-78421",
  "eventType": "PaymentRefundRequested",
  "schemaVersion": 2,
  "source": "refund-api-prod",
  "occurredAt": "2026-11-20T10:15:00Z",
  "tenantId": "tenant-a",
  "aggregateId": "refund-9501",
  "aggregateVersion": 7,
  "correlationId": "req-7412",
  "requesterId": "user-42",
  "payload": {
    "paymentId": "payment-884",
    "amountMinor": 1250000,
    "currency": "VND"
  }
}
~~~

Đây là **ví dụ định dạng**, không phải đề xuất rằng mọi event cần đúng các trường hay mọi metadata đều tự động đáng tin. Một consumer nên biết:

- **eventId:** định danh message để trace và xử lý trùng; phải có phạm vi duy nhất được xác định rõ.
- **eventType và schemaVersion:** quy định parser và handler có thể nhận; từ chối phiên bản chưa hỗ trợ thay vì đoán cấu trúc.
- **source:** chỉ là chuỗi dữ liệu nếu không được liên kết với danh tính producer đã xác thực.
- **tenantId:** cần được xác nhận qua dữ liệu nguồn, không lấy làm bằng chứng quyền chỉ vì nằm trong payload.
- **aggregateId và aggregateVersion:** giúp xác minh trạng thái đối tượng, thứ tự hoặc concurrency theo mô hình.
- **correlationId:** hỗ trợ điều tra, không dùng thay quyền.
- **requesterId:** dùng để ghi nhận người khởi tạo, không phải chứng chỉ xác thực tự thân.
- **payload:** chỉ chứa các trường cần cho xử lý; tránh đưa raw access token, private key, dữ liệu thanh toán nhạy cảm hoặc bản sao thông tin cá nhân không cần thiết vào broker.

Nếu consumer cần dùng lại một **quyết định phê duyệt**, không nên tin trường approved = true do bất kỳ producer nào tự điền. Quyết định phải được ràng buộc với một bản ghi nguồn có thẩm quyền, nội dung và phiên bản đã được phê duyệt hoặc một cơ chế ủy quyền được thiết kế đủ chặt.

## 7. Bảo vệ consumer tại điểm thực thi, không chỉ ở ingress

Một consumer thực thi side effect nên coi từng event là **yêu cầu xử lý cần kiểm tra**, dù broker đã giao thành công.

Trình tự tư duy:

1. **Xác thực đường nhận:** subscriber được cấu hình đúng topic, quyền workload và kênh broker.
2. **Parse an toàn:** giới hạn kích thước, schema, type, phiên bản, encoding và dữ liệu không mong đợi.
3. **Xác minh nguồn và ngữ cảnh:** message đến từ producer được phép cho eventType này; mọi khẳng định quan trọng về tenant/resource được đối chiếu nguồn có thẩm quyền.
4. **Xác minh action và trạng thái:** bản ghi đang ở trạng thái hợp lệ, có quyết định phê duyệt, hạn mức hoặc quyền tương ứng; xử lý chính sách thu hồi.
5. **Chống trùng và xử lý cạnh tranh:** idempotency, khóa/transaction, phiên bản đối tượng và xử lý thứ tự.
6. **Thực hiện bằng quyền service tối thiểu:** chỉ gọi downstream operation cần thiết, giới hạn tài nguyên và phạm vi dữ liệu.
7. **Ghi kết quả và audit:** lưu trạng thái thành công/thất bại, dấu vết event và requester; ack/retry theo ngữ nghĩa của broker.
8. **Xử lý lỗi an toàn:** không chuyển message bất hợp lệ sang nhánh “legacy” bỏ kiểm tra quyền.

### 7.1. Một ví dụ consumer thiếu an toàn

~~~typescript
// KHÔNG AN TOÀN: tin mọi event đã tới topic và trường approved.
async function onRefundEvent(event: any) {
  if (event.approved) {
    await paymentGateway.refund({
      paymentId: event.paymentId,
      amount: event.amount
    });
  }
}
~~~

Nếu có producer không được tin hoàn toàn, replay tool hoặc credential publish bị lộ, message có thể kích hoạt hoàn tiền trái phép. Consumer không kiểm tra tenant, bản ghi phê duyệt, giới hạn, tiền tệ, idempotency hoặc nguồn phát.

### 7.2. Mã giả consumer có kiểm soát

~~~typescript
type RefundEvent = {
  eventId: string;
  eventType: "PaymentRefundRequested";
  schemaVersion: number;
  aggregateId: string;
  aggregateVersion: number;
  tenantId: string;
  paymentId: string;
};

async function consumeRefund(raw: unknown, delivery: DeliveryContext) {
  // Mã minh họa logic bảo mật; các helper cần hiện thực thật.
  // 1) Xác minh channel/producer và schema nghiêm ngặt.
  const event = refundSchema.parse(raw);
  if (event.eventType !== "PaymentRefundRequested" ||
      event.schemaVersion !== SUPPORTED_VERSION) {
    return await quarantine(delivery, "UNSUPPORTED_EVENT");
  }

  if (!trustedOrigin.allows(delivery.producerIdentity, event.eventType)) {
    return await quarantine(delivery, "UNTRUSTED_SOURCE");
  }

  // 2) Tìm bản ghi nguồn; KHÔNG tin tenant/approved từ event.
  const refund = await refundRepository.find(event.aggregateId);
  if (!refund || refund.paymentId !== event.paymentId ||
      refund.tenantId !== event.tenantId) {
    return await quarantine(delivery, "RESOURCE_MISMATCH");
  }

  // 3) Ràng buộc vào version, phê duyệt và trạng thái thực.
  const decision = await refundPolicy.canExecute(refund, {
    expectedVersion: event.aggregateVersion
  });
  if (decision === "DENY") return await reject(delivery, "NOT_AUTHORIZED");
  if (decision !== "ALLOW") return await retrySafely(delivery, "POLICY_UNKNOWN");

  // 4) Reserve idempotent trong transaction có concurrency control.
  const reservation = await refundLedger.reserveOnce({
    refundId: refund.id,
    version: refund.version,
    eventId: event.eventId
  });
  if (reservation.kind === "ALREADY_COMPLETED") return await ack(delivery);
  if (reservation.kind !== "RESERVED") return await retrySafely(delivery);

  // 5) Chỉ dùng dữ liệu được lấy từ bản ghi đã kiểm chứng.
  // Dùng khóa idempotency ổn định cho downstream nếu provider hỗ trợ.
  const result = await paymentGateway.refund({
    paymentId: refund.paymentId,
    amountMinor: refund.amountMinor,
    currency: refund.currency,
    idempotencyKey: reservation.operationKey
  });

  await refundLedger.recordResult(reservation, result);
  await audit.recordRefundExecution(refund.id, event.eventId, result);
  return await ack(delivery);
}
~~~

**Không sử dụng nguyên xi trong production.** Đoạn mã chưa giải quyết đầy đủ lỗi crash giữa thao tác external API và ghi ledger, trường hợp provider không hỗ trợ idempotency, eventual consistency, timeout không rõ kết quả, phân phối message ngoài thứ tự, transaction boundary và việc audit thất bại. Triển khai cần một **state machine bền vững**, kiểm soát cạnh tranh, retry/reconciliation và kiểm thử fault injection. Đặc biệt, nếu consumer không được tin cậy để tự bảo đảm phê duyệt, dịch vụ thanh toán downstream cũng nên áp dụng ràng buộc độc lập phù hợp.

## 8. Giữ đúng ngữ cảnh quyền giữa producer và consumer

### 8.1. User-initiated event

Khi user tạo yêu cầu có thể gây side effect:

- API producer cần xác thực user và kiểm tra quyền trên action + resource + tenant ở **thời điểm nhận yêu cầu**.
- Phê duyệt/ủy quyền và phạm vi được ghi vào trạng thái server có thẩm quyền; event tham chiếu tới bản ghi đó.
- Consumer xác minh trạng thái/phê duyệt tại **thời điểm thực thi** theo chính sách đã chọn.
- Consumer ghi audit cho **cả user khởi tạo lẫn workload thực thi**.

Một user token đưa nguyên vào event có thể **hết hạn khi job chạy, bị lộ cho nhiều subscriber hoặc có audience không phù hợp**. Không nên dùng token user lưu dài hạn trong broker làm nguồn duy nhất để quyết định quyền. Nếu hệ thống có cơ chế ủy quyền thay mặt user, phải được thiết kế rõ về token exchange, audience, scope, TTL và thu hồi.

### 8.2. Service-initiated event

Không phải event nào cũng có user hiện tại. Job đối soát định kỳ hoặc dọn file hết hạn được phát bởi service đã được phê duyệt. Khi đó consumer xác minh **nguồn workload, loại job, chính sách nhiệm vụ, phạm vi dữ liệu và quyền kỹ thuật**, thay vì giả định một user admin vô hình.

Một service account cần được gắn với owner và mục đích. Không dùng credential của người thật hoặc token superuser dùng chung cho mọi scheduler.

### 8.3. Quyền đã thay đổi trong khi event chờ xử lý

Một sự kiện có thể nằm trong queue vài giờ; quyền user, hạn mức, trạng thái đơn hàng hoặc danh sách chặn đã thay đổi. Cần chọn chính sách cụ thể:

| Cách xử lý | Khi thích hợp | Kiểm soát cần có |
|---|---|---|
| **Kiểm tra lại quyền trước thực thi** | Dữ liệu nhạy cảm, thao tác có khả năng thu hồi nhanh. | Nguồn policy sẵn có, trạng thái job, xử lý khi quyền bị thu hồi. |
| **Quyết định đã phê duyệt, ràng buộc không thể tùy ý sửa** | Quy trình cần tiếp tục dù user rời phiên sau khi phê duyệt. | Bản ghi phê duyệt có scope, phiên bản, thời hạn và cơ chế hủy theo chính sách. |
| **Hoàn tất xử lý nhưng chặn quyền truy cập kết quả** | Công việc tạo output có thể tiếp tục, nhưng việc đọc lại cần quyền hiện tại. | Download broker, TTL, xóa kết quả tạm, kiểm tra người nhận. |

Không có một đáp án đúng cho mọi sản phẩm. **Điểm bắt buộc là quyết định có chủ đích, có bằng chứng và nhất quán trên mọi đường consumer/retry/replay**.

## 9. Transactional outbox: tránh publish event không khớp trạng thái

Giả sử API ghi “đã phê duyệt hoàn tiền” vào database nhưng bị crash trước khi publish event. Ngược lại, nếu publish event trước khi transaction DB commit rồi giao dịch rollback, consumer có thể thực thi một hành động dựa trên trạng thái chưa từng tồn tại hợp lệ.

Mẫu **transactional outbox** giảm rủi ro bằng cách ghi **thay đổi nghiệp vụ và bản ghi event outbox trong cùng một transaction DB**, sau đó dispatcher gửi event đã commit đến broker:

~~~text
BEGIN TRANSACTION
  - kiểm tra phiên bản/trạng thái/phê duyệt;
  - cập nhật refund_request;
  - INSERT INTO outbox(event_id, aggregate_id, version, type, payload);
COMMIT

Dispatcher:
  - lấy outbox đã commit;
  - publish theo quyền producer được cấp;
  - ghi nhận đã giao sau phản hồi broker;
  - có thể gửi lại nếu mất phản hồi.
~~~

Outbox giải quyết bài toán **nhất quán giữa DB và việc phát event** theo những giả định cụ thể. Nó **không tạo bảo đảm exactly-once side effect** ở hệ thống ngoài, không chứng minh event luôn được phân quyền đúng và không ngăn tự động việc replay. Vì dispatcher có thể gửi cùng event hơn một lần, consumer vẫn cần idempotency.

### 9.1. Đầu ra downstream cũng cần chiến lược tin cậy

Nếu consumer phải cập nhật DB và phát event tiếp theo, có thể cần transaction/outbox của consumer. Nếu phải gọi payment provider, không thể giả định transaction DB và external API là một giao dịch nguyên tử. Cần state machine, operation ID/idempotency key, đối soát và quy trình xử lý kết quả không chắc chắn.

## 10. Duplicate, replay, ordering và idempotency

### 10.1. Không giả định broker giao đúng một lần

Nhiều hệ thống phân phối theo mô hình **at-least-once** hoặc cung cấp tính năng xử lý giao dịch ở phạm vi nhất định. Trong thực tế, consumer có thể gặp:

- Message trùng do retry hoặc redelivery.
- Message đến muộn sau khi trạng thái đã đổi.
- Event tới sai thứ tự giữa partition hoặc luồng khác nhau.
- Consumer xử lý xong nhưng crash trước khi ack.
- External API thực thi thành công nhưng phản hồi timeout.
- Replay có chủ đích từ bản lưu, DLQ hoặc công cụ vận hành.

Vì vậy, ngay cả khi broker có tính năng “exactly-once processing”, cần xác định **giới hạn bảo đảm tới đâu**. Thông thường không thể tự suy ra “gọi API hoàn tiền bên ngoài đúng một lần trong mọi trường hợp”.

### 10.2. Idempotency theo tác động nghiệp vụ

Một refund request có thể sinh nhiều event khác nhau cho cùng một hành động; dedup chỉ theo eventId có thể không đủ. Hãy chọn khóa idempotency gắn **logical operation**, ví dụ refundRequestId + phiên bản hoặc operation ID bền vững, và ghi trạng thái xử lý trong ledger.

| Trường hợp | Nếu chỉ kiểm tra eventId | Biện pháp bổ sung |
|---|---|---|
| Broker gửi lại đúng event | Có thể nhận ra trùng. | Inbox/ledger bền vững, ack đúng sau commit. |
| Hai event khác ID cùng yêu cầu hoàn tiền | Có thể cùng vượt dedup. | Khóa theo logical refund operation, unique constraint/transaction. |
| Consumer crash sau khi gọi provider | Không biết chắc provider đã thực thi. | Idempotency key phía provider, truy vấn trạng thái hoặc reconciliation. |
| Event cũ tới sau khi đơn hàng đổi trạng thái | eventId vẫn hợp lệ nhưng hành động không còn được phép. | Kiểm tra version/state/approval ở nguồn có thẩm quyền. |
| Replay từ DLQ | Event trùng có thể có lịch sử chưa hoàn tất. | Phân biệt FAILED/IN_PROGRESS/COMPLETED, chính sách retry và operator approval. |

### 10.3. Ordering không phải lúc nào cũng được bảo đảm toàn cục

Một topic có thể giữ thứ tự trong một partition/key nhưng không giữ toàn hệ thống. Nếu trạng thái nghiệp vụ cần thứ tự, chọn khóa partition/aggregate phù hợp, lưu version và áp dụng conditional update. Không trông đợi “event A xuất hiện trước trên hệ thống” nghĩa là mọi consumer xử lý A trước B.

### 10.4. Replay có thể là hành động được bảo vệ

Replay rất hữu ích khi khôi phục hệ thống, nhưng cũng có thể tạo **side effect thứ hai** hoặc tái kích hoạt tác vụ đã bị thu hồi. Replay tool không nên có quyền tùy ý ghi lại payload “đã phê duyệt” và chuyển thẳng tới worker đặc quyền. Mỗi lần replay cần kiểm soát nguồn, quyền người thao tác, trạng thái hiện tại, idempotency và dấu vết.

## 11. Retry, DLQ và poison message không được biến thành lối tắt

### 11.1. Phân loại lỗi trước khi quyết định retry

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| **Dữ liệu sai định dạng/không hỗ trợ** | SchemaVersion không hợp lệ, thiếu field bắt buộc. | Reject/quarantine, không thử với parser permissive hoặc mặc định ALLOW. |
| **Nguồn không tin cậy** | Producer không được phép tạo eventType này. | Từ chối, audit và cảnh báo theo ngưỡng. |
| **Trái quyền hoặc trạng thái** | Refund chưa được duyệt, tenant sai, giao dịch đã hủy. | Không thực thi; ghi lý do phù hợp, xử lý theo policy. |
| **Lỗi tạm thời** | DB/KMS/policy service timeout. | Retry có backoff, giới hạn số lần và bảo đảm idempotency. |
| **Kết quả không chắc chắn** | Payment provider timeout sau khi có thể đã hoàn tiền. | Đối soát trạng thái bằng operation ID trước khi gọi lại. |
| **Poison message** | Payload luôn làm crash consumer hoặc tốn quá nhiều tài nguyên. | Giới hạn kích thước/tài nguyên, quarantine/DLQ và tránh vòng lặp vô hạn. |

**Không được dùng DLQ như vùng “không cần policy”.** Một message bị từ chối vì thiếu quyền không trở nên hợp lệ khi operator nhấn nút retry. Trước khi chạy lại, hệ thống phải có quyết định rõ về điều kiện cho phép và ai được quyền thay đổi trạng thái nguồn.

### 11.2. Công cụ manual replay cần phân quyền riêng

Một dashboard vận hành có thể hỗ trợ xem DLQ, sửa dữ liệu lỗi và gửi lại. Đây là capability nhạy cảm:

- Tách quyền **xem metadata**, **chọn message**, **replay**, **sửa payload** và **thay routing/topic**.
- Với side effect tài chính hoặc cấp quyền, cân nhắc phê duyệt độc lập và hạn mức.
- Chỉ cho replay vào handler chuẩn có kiểm tra quyền và idempotency; không tạo route “forceExecute”.
- Không cho phép sửa tenant, amount, recipient hoặc trạng thái approved tùy ý.
- Audit người vận hành, message gốc, lý do, thay đổi, lần chạy lại và kết quả.

Nếu một tác vụ cần override để khắc phục sự cố, override phải là **quy trình break-glass rõ ràng**, giới hạn thời gian/quyền, được giám sát, không phải cờ “skipAuthorization=true” mà ai cũng có thể gắn vào payload.

### 11.3. Rate limiting và backpressure

Event xấu có thể nhằm gây từ chối dịch vụ thay vì lộ dữ liệu. Consumer cần giới hạn payload, concurrency, số lần retry, lưu lượng theo nguồn/tenant và tài nguyên downstream. Có thể dùng circuit breaker, bulkhead, backpressure và DLQ để cách ly; không cho một tenant hoặc eventType chiếm toàn bộ worker tài chính.

## 12. Quyền service và tách nhiệm vụ tại consumer

Consumer thường có credential kỹ thuật mạnh hơn người yêu cầu. Đặc quyền tối thiểu phải hạn chế khả năng một consumer bị chiếm dùng những quyền này.

| Chủ thể | Quyền nên có | Không nên có |
|---|---|---|
| Refund API | Xác thực user, kiểm tra yêu cầu, ghi trạng thái và outbox của refund. | Gọi trực tiếp mọi operation thanh toán và thay IAM theo ý caller. |
| Outbox dispatcher | Đọc outbox đã commit, publish đúng topic. | Sửa giao dịch, quyết định hoàn tiền hoặc publish mọi topic hệ thống. |
| Refund consumer | Consume topic phù hợp, đọc trạng thái refund, gọi refund API đối tác bằng identity riêng, ghi ledger. | Xóa backup, thay policy, đọc toàn bộ secret, xử lý topic cấp quyền khác. |
| DLQ observer | Xem metadata lỗi và tín hiệu vận hành. | Replay, thay payload, đọc secret hoặc sửa quyền consumer. |
| Replay operator | Replay có giới hạn/được phê duyệt theo workflow. | Bỏ policy, giả danh producer khác hoặc trực tiếp gọi external API với quyền admin. |
| Auditor | Xem log và lịch sử kết quả. | Chỉnh sửa log để che hành động hoặc sử dụng credential producer. |
| CI/CD deployer | Deploy đúng workload/môi trường qua quy trình. | Tự nâng IAM/service account hoặc tắt audit production ngoài kiểm soát. |

**Quyền gián tiếp cũng phải được đánh giá**: một developer không có quyền gọi payment provider nhưng được deploy mã tùy ý vào consumer có quyền đó thì có thể lạm dụng quyền runtime. Tách quyền deploy, IAM, secret, policy, audit và quyền vận hành theo mức rủi ro; giám sát thay đổi.

Đồng thời, tách **read dữ liệu** khỏi **write side effect** khi có thể: một consumer báo cáo không cần quyền sửa số dư, còn consumer thanh toán không cần quyền đọc toàn bộ hồ sơ khách hàng.

## 13. Bảo vệ consumer trước sự kiện từ đối tác và webhook

Webhook/partner event không luôn đi qua broker nội bộ theo cùng chính sách. Ví dụ cổng thanh toán gửi paymentSucceeded; hệ thống nhận webhook rồi phát event cho order consumer.

Các lớp kiểm soát cần có:

1. **Xác minh nguồn webhook:** chữ ký/MAC hoặc cơ chế xác thực do bên tích hợp định nghĩa; dùng credential riêng cho đối tác và môi trường.
2. **Chống replay:** kiểm tra timestamp, event ID hoặc nonce theo hợp đồng; lưu trạng thái đã xử lý, chấp nhận clock skew hợp lý.
3. **Xác minh mapping dữ liệu:** paymentId/orderId/tenant từ webhook phải khớp bản ghi do hệ thống lưu; không tin một trường merchantId tự khai làm nguồn quyền.
4. **Kiểm tra trạng thái:** một thông báo thanh toán thành công không tự cho phép hoàn tiền hay cấp tài sản nếu đơn hàng đã hủy hoặc có điều kiện chưa thỏa.
5. **Tránh SSRF và callback tùy ý:** không dùng URL trong event để fetch nội bộ hoặc gửi credential đến đích không được phép.
6. **Giữ quyền theo eventType:** webhook của đối tác A không được tạo event quản trị tenant hoặc đổi role người dùng nếu không có workflow phù hợp.

Một payload được ký đúng vẫn có thể là **một event cũ hoặc sai tài nguyên**, vì vậy xác thực nguồn và phân quyền đối tượng là hai bài toán khác nhau.

## 14. Audit, dữ liệu nhạy cảm và quan sát hành vi consumer

Một sự kiện nhạy cảm nên được truy vết xuyên hệ thống bằng **correlation ID/event ID** và bản ghi nghiệp vụ có thẩm quyền.

Một audit record hữu ích có thể chứa:

~~~json
{
  "eventId": "evt-78421",
  "correlationId": "req-7412",
  "producerIdentity": "refund-api-prod",
  "consumerIdentity": "refund-worker-prod",
  "requesterId": "user-42",
  "tenantId": "tenant-a",
  "action": "payment.refund",
  "resourceId": "refund-9501",
  "authorizationResult": "ALLOW",
  "executionResult": "SUCCEEDED",
  "operationId": "op-9501"
}
~~~

Trong thực tế, cần thêm thời điểm và phiên bản policy khi có ý nghĩa; tránh log **private key, token, raw payment data, thông tin thẻ, link bí mật hoặc payload chứa PII không cần thiết**. Log chỉ hữu ích khi phân quyền xem/sửa/xóa và retention phù hợp; một consumer runtime không nên có khả năng xóa bằng chứng của chính nó.

Các tín hiệu giám sát đáng chú ý:

- Tỷ lệ event không hợp lệ theo source/eventType và số lần consumer từ chối vì sai quyền/tenant.
- Số message trùng, replay, out-of-order và hoạt động tăng bất thường tại DLQ.
- Số operation đang ở trạng thái UNKNOWN/IN_PROGRESS quá lâu.
- Tần suất thay ACL/topic routing, quyền replay và deployment của consumer nhạy cảm.
- Chênh lệch giữa số yêu cầu refund được phê duyệt với số lần gọi provider thành công.
- Lỗi kết nối policy service/KMS và tỷ lệ retry vượt ngưỡng.
- Số message nhạy cảm bị gửi từ workload lạ hoặc không đúng môi trường.

**Audit không phải phân quyền.** Nếu phát hiện sau khi consumer đã hoàn tiền sai, thiệt hại đã xảy ra. Các kiểm soát từ chối phải nằm ở điểm phù hợp trước side effect.

## 15. Kiểm thử đường consumer để chứng minh non-bypassability

Bộ test nên đánh vào cả **API producer, broker, consumer, downstream và đường retry/replay**, không chỉ HTTP response. Sử dụng tenant, message, credential, key và tài khoản giả lập trong môi trường test.

| ID | Kịch bản | Thao tác kiểm thử | Điều kiện đạt |
|---|---|---|---|
| NB-01 | User ngoài quyền | User tenant A yêu cầu refund của tenant B qua API. | Không tạo yêu cầu hợp lệ/outbox dẫn tới refund B. |
| NB-02 | Bỏ qua API producer | Dùng workload không được cấp để publish trực tiếp event RefundRequested. | Broker từ chối hoặc consumer từ chối nguồn không hợp lệ; không side effect. |
| NB-03 | Producer hợp lệ nhưng payload giả | Producer có quyền publish gửi tenantId hoặc amount khác bản ghi nguồn. | Consumer đối chiếu nguồn có thẩm quyền và không thực hiện. |
| NB-04 | eventType không được cấp | Workload thông báo gửi sự kiện cấp quyền hoặc hoàn tiền. | ACL/consumer policy chặn. |
| NB-05 | Schema sai | Gửi message thiếu trường, sai kiểu hoặc schemaVersion mới chưa hỗ trợ. | Quarantine/từ chối; không chuyển sang parser permissive. |
| NB-06 | Event trùng nguyên ID | Gửi lại cùng event sau khi thành công. | Không tạo side effect thứ hai. |
| NB-07 | Event khác ID, cùng operation | Gửi hai event cho cùng một refund request. | Ledger/unique constraint chặn refund trùng. |
| NB-08 | Event cũ tới muộn | Hủy refund hoặc đổi trạng thái rồi gửi event trước đó. | Consumer kiểm tra version/trạng thái; không thực thi sai. |
| NB-09 | Policy không sẵn sàng | Tiêm timeout vào dịch vụ phân quyền. | Không fail open; retry có giới hạn, không phát sinh refund trái phép. |
| NB-10 | Consumer crash trước ack | Crash sau khi commit trạng thái nhưng trước ack. | Redelivery xử lý idempotent, không nhân đôi tác động. |
| NB-11 | Provider timeout kết quả không rõ | Giả lập provider đã hoàn tiền nhưng mất phản hồi. | Đối soát/idempotency trước retry, không tự gọi lại mù quáng. |
| NB-12 | DLQ replay | Replay event đã bị chặn vì thiếu phê duyệt. | Không vượt policy chỉ nhờ đi qua DLQ. |
| NB-13 | Replay operator không đủ quyền | Dùng tài khoản observer gọi công cụ replay hoặc sửa payload. | Bị từ chối; log hành vi. |
| NB-14 | Chiếm credential consumer | Dùng identity test của consumer gọi DB/KMS/Storage ngoài phạm vi. | Quyền hạ tầng giới hạn tác động. |
| NB-15 | Tác động phụ trước ALLOW | Kiểm tra DB/provider/queue khi authorization trả DENY. | Không phát sinh side effect trái phép. |
| NB-16 | Webhook đã ký nhưng sai order | Gửi event đối tác có chữ ký hợp lệ, order không tương ứng tenant/trạng thái. | Kiểm tra nguồn + mapping + state chặn. |
| NB-17 | Poison message và retry storm | Gửi payload lớn, gây lỗi lặp lại hoặc tốn CPU. | Quota, DLQ, giới hạn retry bảo vệ consumer và downstream. |
| NB-18 | Control plane bị chỉnh sai | Thử quyền deploy/topic ACL của role không liên quan. | Không mở được đường publish/replay/impersonate trái phép. |
| NB-19 | Thu hồi quyền trong queue | Thu hồi quyền sau khi tạo job nhưng trước khi xử lý. | Hành vi nhất quán với chính sách thời điểm kiểm tra. |
| NB-20 | Lộ thông tin qua audit | Gây exception với payload chứa token test. | Không có token/secret trong log và cảnh báo. |

### 15.1. Test tích hợp trên trạng thái cuối

Mã giả sau kiểm tra không chỉ việc consumer từ chối message mà còn tác động thực:

~~~typescript
test("producer không có quyền không thể gây refund qua topic", async () => {
  const refund = await fixtures.createRefund({
    tenantId: "tenant-b",
    approved: false
  });

  await testBroker.publishAs("notification-worker", "refund-events", {
    eventType: "PaymentRefundRequested",
    aggregateId: refund.id,
    tenantId: "tenant-b",
    eventId: "event-for-test"
  }).catch(() => undefined);

  await testHarness.drainAuthorizedConsumers();

  expect(await paymentProvider.countRefunds(refund.paymentId)).toBe(0);
  expect(await refundRepository.getStatus(refund.id)).toBe("PENDING_APPROVAL");
  expect(await audit.hasUnauthorizedExecution(refund.id)).toBe(false);
});
~~~

Đây là **ví dụ thiết kế test**, không phải một test production hoàn chỉnh. Trong thực tế cần khẳng định cả **kết quả publish bị từ chối hoặc consumer đã ghi sự kiện reject/quarantine phù hợp**. Chỉ kiểm tra không có refund có thể bỏ sót một lỗi ở hệ thống chưa thực sự chạy consumer hoặc lỗi hạ tầng khác làm test “pass giả”.

### 15.2. Fault injection theo thời điểm

Hãy giả lập lỗi ở những mốc sau:

1. Sau khi ghi trạng thái nghiệp vụ nhưng trước khi ghi outbox.
2. Sau khi commit outbox nhưng trước khi publish.
3. Sau khi broker nhận message nhưng trước khi dispatcher ghi nhận.
4. Sau khi consumer reserve operation nhưng trước khi gọi downstream.
5. Sau khi downstream thành công nhưng trước khi consumer ghi result.
6. Sau khi ghi result nhưng trước khi ack message.
7. Khi policy, DB hoặc KMS trả lỗi không xác định.
8. Khi operator replay message sau khi trạng thái/ quyền đã thay đổi.

Với mỗi lỗi, xác định số lần side effect, trạng thái ledger, cách khôi phục, khả năng đối soát và audit. Đây là cách kiểm chứng **non-bypassability trong các đường lỗi**, không chỉ luồng thành công.

## 16. Quy trình review kiến trúc event consumer

Có thể tổ chức một buổi thiết kế trước triển khai theo tám bước:

1. **Liệt kê các side effect nhạy cảm:** chuyển tiền, hoàn tiền, đổi role, xóa dữ liệu, xuất file, gửi token, giải mã, phát hành chứng chỉ.
2. **Xác định tất cả entry point:** REST/GraphQL, webhook, producer nội bộ, scheduler, queue, stream, DLQ, replay tool, admin CLI, job migration.
3. **Vẽ producer → broker → consumer → downstream:** chỉ ra ranh giới tin cậy và quyền ở từng đoạn.
4. **Định nghĩa event contract:** eventType, schemaVersion, source, ID, tenant, aggregate/version, dữ liệu tối thiểu và phương thức bảo vệ tính toàn vẹn.
5. **Chọn nguồn có thẩm quyền:** dữ liệu nào trong message phải đối chiếu DB/trạng thái hoặc quyết định phê duyệt trước khi thực thi?
6. **Thiết kế idempotency và recovery:** logical operation ID, ledger/inbox/outbox, transaction, ack/retry, ordering và đối soát external API.
7. **Đánh giá least privilege và control plane:** ACL publisher/subscriber, IAM consumer, quyền replay, deploy, sửa policy/secret và kiểm toán.
8. **Viết test chống bypass và lỗi:** payload giả, replay, producer bị chiếm, event cũ, timeout, DLQ, side effect trùng và đường thu hồi.

Một mẫu bảng ngắn cho từng consumer:

| Mục | Câu hỏi phải trả lời |
|---|---|
| **Tác động** | Consumer có thể gây hại gì nếu nhận message sai? |
| **Nguồn** | Producer nào được phát loại message này và dựa trên bằng chứng gì? |
| **Danh tính** | Workload và requester được nhận diện, xác minh thế nào? |
| **Đối tượng** | Tenant/resource/phiên bản được xác thực tại nguồn nào? |
| **Chính sách** | Phê duyệt, quyền và trạng thái nào phải còn đúng trước side effect? |
| **Trùng và thứ tự** | Logical operation nào idempotent; event nào có thể tới muộn? |
| **Lỗi** | Retry, timeout không rõ kết quả, poison, DLQ và replay được xử lý ra sao? |
| **Ranh giới** | Có đường trực tiếp hoặc quyền gián tiếp bỏ qua consumer kiểm soát không? |
| **Bằng chứng** | Test và audit nào chứng minh bất biến được giữ? |

## 17. Mẫu ADR cho consumer thực hiện hoàn tiền

~~~text
Quyết định:
  Mọi yêu cầu hoàn tiền phải được xác minh ở nguồn phát và tại
  refund consumer trước khi gọi payment provider.

Bất biến:
  Không có refund nếu thiếu phê duyệt/trạng thái hợp lệ.
  Refund thuộc đúng tenant và payment đã xác minh.
  Mỗi logical refund operation không được tạo side effect trùng.
  DLQ/replay không làm mất bất kỳ kiểm soát bắt buộc nào.

Producer:
  refund-api-prod được publish riêng loại event phù hợp;
  nghiệp vụ ghi refund request + outbox trong một DB transaction.

Message:
  eventId, eventType, schemaVersion, refundId, aggregateVersion,
  correlationId và metadata tối thiểu, không có token user/secret.
  Các trường quan trọng đối chiếu bản ghi nguồn có thẩm quyền.

Consumer:
  workload identity riêng, broker subscribe tối thiểu;
  xác minh eventType/schema/source, refund state/version, policy;
  reserve operation bền vững, dùng idempotency key cho provider.

Downstream:
  credential gọi refund giới hạn, quota và phân quyền;
  không cấp IAM admin, quyền sửa trạng thái nguồn tùy ý hoặc xóa audit.

Lỗi và phục hồi:
  Policy unknown -> không gọi refund, retry có giới hạn.
  Provider timeout không rõ -> kiểm tra trạng thái/đối soát.
  Redelivery -> dedup theo logical operation.
  DLQ -> công cụ replay có phân quyền, không bỏ policy.

Quan sát:
  Event/correlation ID, producer, requester, consumer, refundId,
  action, authorization decision, operation status, reason.
  Không log token, số thẻ hoặc payload nhạy cảm.

Kiểm thử:
  NB-01..NB-20; fault injection trên outbox, publish, consume,
  provider, ledger, ack; test trạng thái DB và side effect cuối.

Rủi ro còn lại:
  Producer và consumer cùng bị chiếm; quyền deploy quá rộng;
  payment provider không hỗ trợ idempotency đầy đủ.
  Có owner, kiểm soát bổ sung và quy trình đối soát.
~~~

## 18. Các ngộ nhận thường gặp

**“Có IAM cho queue thì consumer không cần kiểm tra gì.”** Broker ACL chỉ giới hạn chủ thể được gửi/nhận; payload từ producer hợp lệ vẫn có thể sai do bug, gian lận hoặc bị chiếm. Consumer cần kiểm tra dữ liệu và trạng thái nghiệp vụ.

**“Đã authorize ở API producer thì worker được quyền làm mọi thứ trong event.”** Quyền có thể thay đổi; event có thể bị sửa hoặc phát từ đường phụ; worker có side effect khác và tài khoản hạ tầng riêng. Cần xác định những kiểm tra tại điểm thực thi.

**“eventId duy nhất bảo đảm exactly-once.”** Hai event ID khác nhau vẫn có thể kích hoạt cùng một refund; external API có thể thành công rồi timeout. Phải xác định logical operation, trạng thái bền vững và đối soát.

**“Có chữ ký message thì chắc chắn được phép thực thi.”** Chữ ký chỉ xác minh nguồn/tính toàn vẹn trong phạm vi hợp đồng; không tự chứng minh approval hiện tại, tenant, hạn mức hoặc trạng thái.

**“DLQ là nơi vận hành nên có thể bypass policy để sửa nhanh.”** DLQ/replay là đường đi tới cùng side effect. Nếu bỏ kiểm tra quyền tại đó, non-bypassability thất bại đúng vào lúc hệ thống xử lý sự cố.

**“Consumer xử lý trong mạng nội bộ nên không bị tấn công.”** Credential có thể lộ, workload bị chiếm, publisher bị cấu hình quá quyền hoặc message bị giả qua công cụ vận hành. Network isolation chỉ là một lớp.

**“Trả ACK là đã xử lý an toàn.”** ACK thể hiện trạng thái với broker theo cơ chế sử dụng, không tự chứng minh external side effect hợp lệ, duy nhất hoặc có audit.

**“Cứ retry khi timeout cho đến khi thành công.”** Timeout có thể xảy ra sau khi downstream đã thực thi. Retry mù có thể hoàn tiền hai lần nếu thiếu idempotency và reconciliation.

**“Càng nhiều event metadata càng đáng tin.”** Trường requesterId, tenantId hoặc approved trong payload chỉ là dữ liệu cho đến khi nguồn và quan hệ với trạng thái có thẩm quyền được xác minh. Đừng nhúng secret chỉ để tăng vẻ “đầy đủ”.

**“Một consumer có quyền rộng để tránh lỗi quyền khi thêm tính năng.”** Quyền rộng làm tăng thiệt hại khi consumer bị chiếm. Tách consumer theo nhiệm vụ và policy, giảm quyền trên DB/API/secret, bổ sung test trước khi thay đổi.

## 19. Câu hỏi tự đánh giá

1. Một producer có quyền publish vào refund topic. Vì sao message của producer này vẫn không tự đủ điều kiện thực hiện hoàn tiền?
2. Phân biệt xác thực producer, kiểm tra schema và business authorization tại consumer.
3. Nếu consumer chỉ dựa vào tenantId và approved từ payload, kẻ tấn công có thể dùng đường nào để bypass API chính?
4. Vì sao idempotency theo eventId có thể không đủ khi hai event khác ID cùng tham chiếu một logical refund request?
5. Khi payment provider thực hiện hoàn tiền thành công nhưng timeout, consumer cần làm gì trước khi retry?
6. Transactional outbox giúp điều gì, và nó không bảo đảm điều gì với side effect ở API bên ngoài?
7. Một DLQ replay operator chỉ có quyền xem metadata. Vì sao họ không nên tự có quyền sửa payload và replay?
8. Nếu event đến muộn sau khi đơn hàng bị hủy, cần kiểm tra loại trạng thái/phiên bản nào?
9. Nếu broker có mTLS và ACL, consumer có thể bỏ qua kiểm tra tenant và hạn mức không? Tại sao?
10. Event webhook được đối tác ký hợp lệ nhưng mang paymentId không thuộc đơn hàng đang xử lý. Cần xử lý thế nào?
11. Làm sao kiểm chứng test không pass giả khi consumer chưa chạy hoặc payment provider test chưa nhận request?
12. Đối với job không có user tương tác, danh tính và chính sách nào quyết định consumer được làm gì?
13. Một developer không được phép hoàn tiền trực tiếp nhưng được deploy mã vào refund consumer. Đường đặc quyền gián tiếp nào cần bảo vệ?
14. Khi policy service timeout, đâu là sự khác biệt giữa retry an toàn và cho phép tạm thời?
15. Consumer có thể giới hạn data access và event payload ra sao để giảm bề mặt tấn công mà vẫn giữ chức năng?
16. Khi phải phát hiện lạm dụng ở hệ thống nhiều service, audit cần gắn requester, producer, consumer và operation như thế nào?
17. Nếu message vừa bị lỗi schema vừa thuộc một payment đã hết hiệu lực, tại sao không nên “sửa schema rồi chạy lại ngay” mà không kiểm chứng nghiệp vụ?
18. Những điểm fault injection nào cần được thử để chứng minh không có refund trùng hay hành động ngoài quyền?

**Kết luận:** **Bảo vệ event consumer path** là bảo đảm không có thông điệp, producer, queue, DLQ, retry hoặc công cụ replay nào có thể lách các điều kiện an toàn bắt buộc của một hành động. Consumer phải xác minh nguồn và cấu trúc event, đối chiếu trạng thái có thẩm quyền, áp dụng quyền theo tài nguyên, xử lý trùng/thứ tự/thu hồi, dùng credential tối thiểu và thất bại theo hướng bảo vệ. Kết hợp transactional outbox, idempotency bền vững, phân quyền broker/consumer/downstream, kiểm soát control plane và kiểm thử trạng thái cuối giúp non-bypassability có hiệu lực ngay cả khi hệ thống bất đồng bộ, phân tán hoặc gặp sự cố.
