# Giảm dữ liệu chia sẻ giữa component: Thiết kế trao đổi đúng mức cần biết

Hãy tưởng tượng một hệ thống thương mại điện tử có `OrderService`, `PaymentService`, `ShippingService` và `NotificationService`. Để gửi thông báo giao hàng, đội phát triển chuyển **toàn bộ đối tượng Order** cho `NotificationService`: tên, địa chỉ, số điện thoại, giá trị đơn, phương thức thanh toán, lịch sử giao dịch, điểm rủi ro, ghi chú hỗ trợ và nhiều trường nội bộ khác. Notification chỉ cần **mã đơn, kênh thông báo, ngôn ngữ và trạng thái giao hàng đã được phép công bố**; phần lớn thông tin còn lại làm tăng hậu quả nếu notification log bị lộ, queue bị đọc trái quyền hoặc service bị chiếm.

**Minimized sharing** là nguyên tắc **chỉ trao đổi dữ liệu, trạng thái và đặc quyền thực sự cần thiết giữa các thành phần**, trong thời điểm và phạm vi phù hợp với mục đích. Nó giảm số nơi phải bảo vệ bản sao thông tin, giảm kênh rò rỉ xuyên ranh giới tin cậy, giảm tác động khi một component bị xâm nhập và làm rõ hợp đồng dữ liệu giữa các team. Nguyên tắc không có nghĩa “không cho các service giao tiếp”; nó yêu cầu **mỗi luồng chia sẻ đều có lý do, phạm vi, chính sách và vòng đời xác định**.

Trong chương **Minimized sharing** thuộc module **Secure Design Principles**, bài **“Giảm dữ liệu chia sẻ giữa component”** liên kết nguyên tắc này với **least privilege, secure defaults, defense in depth, fail secure, giảm attack surface và quản lý trust boundaries**. Trọng tâm là cách đánh giá **quyết định kiến trúc trước khi triển khai**: *component nào thực sự cần biết trường nào, trong bao lâu, với quyền nào, và dữ liệu có thể đi đâu tiếp theo?*

**Mục tiêu học tập:** sau bài này, người học có thể lập bản đồ dữ liệu lưu chuyển; xác định trường không cần chia sẻ; thiết kế API/event/queue contracts tối thiểu; phân biệt chia sẻ dữ liệu với ủy quyền thao tác; kiểm soát cache, log, backup, search, analytics và AI; xử lý trường hợp lỗi và thay đổi schema; đo hiệu quả giảm chia sẻ; thiết kế kiểm thử và ghi lại đánh đổi trong ADR.

## 1. “Dữ liệu chia sẻ” gồm những gì?

Không chỉ bản ghi khách hàng nguyên vẹn mới là dữ liệu. Một component có thể nhận thông tin qua nhiều hình thức:

| Loại chia sẻ | Ví dụ | Nguy cơ |
| --- | --- | --- |
| **Nội dung trực tiếp** | Tên, địa chỉ, hợp đồng, ảnh, số tài khoản | Rò rỉ dữ liệu nhạy cảm, dùng sai mục đích |
| **Bản sao của mô hình nội bộ** | ORM entity với hàng chục trường | Cấp quyền ngầm, coupling và mở rộng dữ liệu ngoài ý muốn |
| **Metadata** | ID tài nguyên, trạng thái xử lý, phân loại, địa chỉ IP, thời điểm | Suy đoán hoạt động hoặc danh tính, liên kết nhiều hệ thống |
| **Identity và authorization context** | JWT, role, `tenantId`, scope, claims | Chuyển credential quá rộng, lẫn quyền tenant |
| **Thông tin vận hành** | Log, trace, exception, debug snapshot | Dữ liệu riêng tư xuất hiện ở kho quan sát chung |
| **Dữ liệu dẫn xuất** | Search index, embedding, tổng hợp, cache, export | Tái nhận diện, truy xuất dữ liệu ngoài đường API chính |
| **Tham chiếu/capability** | Signed URL, object key, bearer token, job ID | Biết tham chiếu có thể mở quyền hoặc bộc lộ metadata |
| **Trạng thái dùng chung** | Redis entry, session, file tạm, shared memory | Trộn ngữ cảnh, dữ liệu cũ hoặc trạng thái chéo request |

Ví dụ, thay payload chứa thông tin khách hàng bằng một **signed URL** không luôn giảm rủi ro nếu URL là *bearer capability* cho phép bất kỳ người giữ nó tải toàn bộ tài liệu. Ngược lại, thay đối tượng lớn bằng một **ID mờ** kèm endpoint kiểm tra quyền có thể giảm dữ liệu bị nhân bản, nhưng tạo thêm phụ thuộc runtime cần kiểm soát.

### Phân biệt ba thứ dễ bị nhầm

1. **Data minimization:** gửi/lưu ít thông tin nhạy cảm hơn, theo mục đích đã định.
2. **Least privilege:** component có quyền đọc/ghi/giải mã **chỉ những tài nguyên và hành động cần**; payload ít không giúp gì nếu credential vẫn có quyền đọc toàn bộ DB.
3. **Isolation/least common mechanism:** hạn chế trạng thái/hạ tầng dùng chung có nguy cơ ảnh hưởng chéo; queue hay DB dùng chung vẫn có thể được thiết kế với scope và quota.

Ba việc này bổ sung lẫn nhau. Một `NotificationService` chỉ nhận `orderId` nhưng vẫn giữ DB role có thể đọc hồ sơ thanh toán của mọi tenant là một thiết kế **payload-minimal nhưng privilege-overbroad**.

## 2. Vì sao “share ít hơn” giúp secure design?

### 2.1. Giảm blast radius

Nếu `NotificationService` chỉ lưu trạng thái gửi email và địa chỉ nhận cần thiết theo nhiệm vụ, một sự cố ở service đó thường có phạm vi dữ liệu nhỏ hơn so với khi nó lưu toàn bộ lịch sử đơn và hồ sơ thanh toán. **Hậu quả cụ thể vẫn phụ thuộc quyền runtime, quyền truy cập log, cache và những dịch vụ nó có thể gọi**.

### 2.2. Giảm số bản sao phải bảo vệ

Mỗi bản copy có thể cần encryption, access control, audit, retention, backup, xóa và xử lý truy cập dữ liệu. Một bản sao trong data warehouse hay log có thể tồn tại lâu hơn dữ liệu gốc. Giảm copy không cần thiết giúp giảm các đường kiểm soát phải duy trì.

### 2.3. Giảm cơ hội sai ngữ nghĩa và cấp quyền ngầm

Khi API gửi cả `user.isAdmin` hoặc `payment.approved` cho service khác, component nhận có thể nhầm **một trường dữ liệu** thành **quyết định có thẩm quyền**. Chia sẻ hợp đồng mục đích hẹp giúp phân biệt các thông tin cần hiển thị với quyền thao tác thực sự.

### 2.4. Giảm coupling giữa component

Nếu consumer phụ thuộc `CustomerEntity` nội bộ, việc thêm cột sẽ dễ vô tình mở rộng payload và khiến nhiều hệ thống hiểu sai field. DTO/event theo use case có schema riêng làm thay đổi **có chủ đích**, dễ review tác động bảo mật hơn.

### 2.5. Giảm attack surface của parser, export và tích hợp

Ít định dạng, trường động, URL tùy ý và attachment hơn đồng nghĩa ít code phải parse/validate và ít đường xử lý nhạy cảm. Nhưng điều đó không tự thay thế schema validation, authentication, authorization hoặc kiểm soát an toàn parser.

**Giới hạn:** một phản hồi ngắn vẫn có thể là rò rỉ nghiêm trọng nếu chứa một secret. Một payload 100 byte có thể đủ chứa token toàn quyền; số byte nhỏ không đồng nghĩa mức nhạy cảm thấp. Cần đánh giá **nội dung, mục đích và quyền**, không chỉ dung lượng.

## 3. Xác định ranh giới dữ liệu và chủ sở hữu

Trước khi bỏ một trường khỏi API, cần trả lời **ai thực sự sở hữu dữ liệu** và **bên nào có nhu cầu hợp lệ**.

Ví dụ phân công:

| Component | Dữ liệu nguồn/ trách nhiệm chính | Dữ liệu nó cần từ bên khác | Dữ liệu không nên nhận mặc định |
| --- | --- | --- | --- |
| `IdentityService` | Principal, đăng nhập, phiên và xác thực | Dấu hiệu từ risk engine khi cần kiểm tra | Toàn bộ giỏ hàng, lịch sử thanh toán |
| `OrderService` | Đơn hàng, dòng hàng, trạng thái nghiệp vụ | Tokenized customer reference, kết quả thanh toán | Credential ngân hàng, thẻ gốc, toàn bộ profile support |
| `PaymentService` | Payment intent, đối soát, trạng thái giao dịch | Order ID, số tiền/currency và merchant context đã xác minh | Ghi chú giao hàng, internal HR records |
| `ShippingService` | Vận chuyển, nhãn giao hàng, tracking | Shipping address/contact và item constraints cần thiết | Token thanh toán, điểm risk nội bộ không dùng |
| `NotificationService` | Kênh/template và trạng thái gửi | Recipient phù hợp, locale, sự kiện/biến template tối thiểu | Toàn bộ Order/Customer ORM object |
| `AnalyticsService` | Chỉ số theo mục đích phân tích được duyệt | Event đã giới hạn hoặc dữ liệu tổng hợp | Token, địa chỉ riêng, nội dung raw không cần |

**Data owner** không có nghĩa một team có toàn quyền quyết định bất cứ cách dùng nào. Chia sẻ thông tin phải được đánh giá theo **tenant, role, quy định nghiệp vụ/hợp đồng, mục đích, thời hạn và classification**. Với dữ liệu cá nhân hoặc dữ liệu điều chỉnh bởi pháp luật, yêu cầu tổ chức và pháp lý thực tế có thể bổ sung điều kiện; bài này không thay thế tư vấn pháp lý.

### Hỏi “cần biết gì?” theo từng tác vụ

- Để **gửi thông báo giao hàng**, cần recipient + một số biến template đã duyệt; không cần payment card hay ghi chú điều tra.
- Để **in nhãn giao hàng**, cần địa chỉ và số điện thoại trong giai đoạn thực hiện; không cần lưu vô thời hạn trong mọi hệ thống quan sát.
- Để **xác nhận giao dịch thành công**, cần kết quả được xác minh từ payment provider; không cần truyền toàn bộ dữ liệu xác thực của provider tới order.
- Để **phân tích tỉ lệ giao hàng trễ**, có thể dùng thời gian giao hàng, trạng thái và phân nhóm; không mặc định cần tên/địa chỉ đầy đủ.

Nếu không xác định được **hành động chính xác mà một field hỗ trợ**, field đó là ứng viên loại bỏ hoặc thay bằng tín hiệu có độ nhạy thấp hơn.

## 4. Các bất biến bảo mật của minimized sharing

Để review và kiểm thử, viết yêu cầu thành những điều **phải tiếp tục đúng** trong cả luồng thành công và lỗi:

> **MS-01 — Purpose-bound payload:** Mỗi component chỉ nhận field đã được duyệt cho tác vụ và người nhận xác định; thay đổi trường nhạy cảm cần review hợp đồng.

> **MS-02 — Không gửi secret ngoài phạm vi:** Không gửi private key, access token toàn quyền, credential DB, session cookie hoặc dữ liệu thanh toán gốc tới component không cần chúng.

> **MS-03 — Scope dữ liệu:** Mọi field được chia sẻ phải thuộc đúng tenant/resource/user/purpose đã được backend xác minh, không dựa đơn độc vào nhãn caller tự khai.

> **MS-04 — Quyền tối thiểu tại điểm thực thi:** Dù payload ít, runtime role cũng không thể tùy ý đọc/ghi dữ liệu ngoài phạm vi nhiệm vụ mà threat model yêu cầu hạn chế.

> **MS-05 — Không phát tán qua hệ thống phụ:** Log, trace, error, cache, queue, DLQ, search, analytics và backup không trở thành bản sao rộng quyền không được kiểm soát.

> **MS-06 — Dữ liệu dẫn xuất không tự hết nhạy cảm:** Transform, hash, tokenization, embedding hoặc aggregate phải được đánh giá lại theo khả năng tiết lộ và phạm vi nhận.

> **MS-07 — Thời hạn hợp lý:** Những bản sao tạm/đã xử lý có retention, cleanup và cơ chế thu hồi/truy cập phù hợp; không giữ vô thời hạn vì “có thể cần”.

> **MS-08 — Khi kiểm tra lỗi phải bảo vệ:** Thiếu identity, policy, owner, field classification hoặc contract schema không dẫn tới “trả full object” hay dùng dữ liệu toàn cục.

> **MS-09 — Không biến dữ liệu thành thẩm quyền:** `isAdmin`, `approved`, `tenantId` hoặc token truyền trong event không được coi là quyền nếu chưa có nguồn và ngữ cảnh xác minh.

> **MS-10 — Traceability không cần lộ nội dung:** Có thể điều tra truy cập/chia sẻ bằng metadata và audit phù hợp mà không log cả nội dung nhạy cảm không cần thiết.

**Không thể đo bất biến bằng “payload ngắn hơn 20%” một mình**. Bảo đảm MS-03 cần test actor/tenant/object; MS-04 cần kiểm tra IAM/DB grants; MS-05 cần audit sink và DLQ; MS-07 cần quan sát vòng đời dữ liệu thực.

## 5. Vẽ Data Flow Diagram để tìm chỗ chia sẻ quá mức

Hãy mô hình hóa một yêu cầu `POST /orders/{id}/ship`:

```mermaid
flowchart TD
    CLIENT["Client / tenant context chưa tin cậy"] --> G["API gateway / identity"]
    G --> O["OrderService / xác minh owner/action"]
    O -->|"Order ID + shipping request"| S["ShippingService"]
    O -->|"Payment intent ID + amount"| P["PaymentService"]
    S -->|"Delivery event: ID, status, template scope"| Q["Message broker"]
    Q --> N["NotificationService"]
    N --> R[("Recipient directory / scoped lookup")]
    N --> E["Email/SMS provider"]
    S --> LOG[("Observability: metadata tối thiểu")]
    P --> LOG
    O --> DB[("Order DB/private data")]
```

### 5.1. Những boundary cần đánh dấu

1. **Client → API:** client chọn order nhưng không tự khẳng định quyền `ship`, tenant hoặc recipient tùy ý.
2. **Order → Shipping:** Shipping chỉ cần thông tin thực sự để giao hàng; dữ liệu payment và risk riêng không đi theo.
3. **Order → Payment:** Payment nhận intent và dữ kiện đối soát; không nhận tùy tiện Customer ORM entity.
4. **Shipping → Broker → Notification:** event không mặc nhiên là giấy phép đọc profile/địa chỉ của mọi người; quyền producer/consumer có phạm vi.
5. **Notification → Provider ngoài:** có một bên nhận mới, loại dữ liệu và cơ sở chia sẻ cụ thể; không đẩy nguyên event nội bộ ra email/SMS.
6. **Bất kỳ service → Logs/Metrics:** log là một **đích dữ liệu thực**, có quyền đọc/retention riêng, không phải “phần code phụ”.

### 5.2. Điền Data Flow Inventory

| Flow ID | Producer → consumer | Purpose | Field được phép | Tần suất & lưu giữ | Kiểm soát |
| --- | --- | --- | --- | --- | --- |
| DF-01 | Order → Payment | Confirm payment | `paymentIntentId`, `orderId`, `amount`, `currency` | Theo giao dịch; chỉ trạng thái cần thiết | mTLS/workload identity, authz, reconciliation |
| DF-02 | Order → Shipping | Create shipment | Order ref, shipping address đã xác minh, constraints | Khi tạo nhãn; retention theo vận chuyển | Scope IAM/API, encryption, field allowlist |
| DF-03 | Shipping → Notification | Delivery update | Shipment ref, status, template event | Mỗi thay đổi trạng thái; TTL ngắn | Broker ACL, scoped recipient lookup |
| DF-04 | Service → Observability | Debug/audit | Event type, request ID, status, pseudonymous ID nếu cần | Retention quản trị | Redaction, quyền xem, hạn chế cardinality |
| DF-05 | Payment → Order | Payment outcome | Order ID, normalized outcome, external reference | Theo vòng đời đơn | Verify signed/authorized source, idempotency |

**Câu hỏi bắt buộc trong inventory:** Có component nào **nhận dữ liệu chỉ vì API hiện tại tiện gửi nguyên object** không? Có ai dùng field đó? Nó được sao chép tiếp sang đâu? Nếu xóa field, workflow/khả năng điều tra nào thực sự hỏng?

## 6. Thiết kế giao diện “purpose-specific projection” thay vì chia sẻ nguyên entity

Đây là cách cơ bản nhất để giảm dữ liệu giữa các component: **hợp đồng theo nhu cầu của consumer**.

### 6.1. Anti-pattern: trả nguyên ORM model

```ts
// Không nên đẩy toàn bộ entity nội bộ qua network.
async function getCustomerForNotification(customerId: string) {
  return db.customers.findById(customerId); // có thể chứa PII, riskScore, notes...
}
```

Một serializer hoặc ORM có thể tự thêm field mới trong bản phát hành tiếp theo. Nếu API trả model đầy đủ, `NotificationService` hoặc log middleware có thể vô tình nhận dữ liệu chưa được review.

### 6.2. Cho phép đúng field theo một use case

```ts
type NotificationRecipient = Readonly<{
  recipientId: string;
  channel: "email" | "sms";
  deliveryAddress: string; // email hoặc số điện thoại theo kênh
  locale: string;
}>;

// Mã giả. Context phải được xác minh ở backend; method kiểm tra quyền rõ.
async function getRecipientForShipmentNotice(
  context: VerifiedServiceContext,
  shipmentId: string
): Promise<NotificationRecipient | null> {
  const shipment = await shipments.findScoped(context.tenantId, shipmentId);
  if (!shipment) return null;
  const decision = await policy.evaluate({
    service: context.serviceId,
    tenant: context.tenantId,
    purpose: "shipment.notification",
    action: "recipient.contact.read",
    resource: shipment.recipientId
  });
  if (decision.kind !== "PERMIT") return null;

  const profile = await contacts.findByTenantAndId(
    context.tenantId, shipment.recipientId
  );
  if (!profile) return null;
  return {
    recipientId: profile.id,
    channel: profile.preferredChannel,
    deliveryAddress: approvedAddressForChannel(profile),
    locale: profile.locale
  };
}
```

**Điều hợp đồng này bảo vệ:** Notification chỉ nhận những thuộc tính cần cho một lời nhắc giao hàng, không được chọn `SELECT *` từ customer DB. **Điều nó chưa chứng minh:** service account không có API khác để lấy dữ liệu nhạy cảm, recipient đã được xác minh theo đúng đơn, hoặc địa chỉ không bị lộ trong log; cần review runtime permissions và downstream sinks.

### 6.3. Allowlist field và default-deny khi schema thay đổi

Một `DTO` nên được dựng **bằng cách chọn field rõ ràng**, không bằng cách lấy object rồi `delete password`:

```ts
// Nguy hiểm: nếu entity thêm secret mới, code có thể vô tình lộ.
const payload = { ...customer };
delete payload.passwordHash;
delete payload.cardToken;

// Dễ kiểm toán hơn: chỉ tạo field được phép.
const payloadMinimal = {
  customerId: customer.id,
  locale: customer.locale,
  notificationPreference: customer.notificationPreference
};
```

Đừng hiểu rằng TypeScript type của object tự làm **runtime field stripping**: nếu serialize một object lớn được ép type nhỏ, các field thừa vẫn có thể còn trong bytes. Test **JSON thực sự trên wire** hoặc dùng schema serializer giới hạn field.

## 7. Chọn push dữ liệu, pull có kiểm soát hay tham chiếu

Không phải lúc nào gửi **ít byte nhất** cũng là lựa chọn tốt. Khi component B cần thông tin từ A, có ba cách:

| Mẫu | Ví dụ | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Push snapshot tối thiểu** | Order gửi `orderId, status, occurredAt` | Consumer ít phụ thuộc lúc xử lý; event rõ | Bản copy có thể stale, rò qua queue/DLQ; payload cần review |
| **Push ID, pull khi cần** | Event chỉ `shipmentId`; Notification gọi Contact API scoped | Không phát địa chỉ sang broker; kiểm tra quyền ở thời điểm dùng | Thêm latency, phụ thuộc availability, có nguy cơ N+1/calling storm |
| **Capability giới hạn** | Link tải đúng một object, phương thức và thời hạn | Cho phép truy cập tạm mà không cấp tài khoản dài hạn | Bearer capability bị lộ có thể bị sử dụng; khó thu hồi sớm |

### Khi nào nên dùng ID thay dữ liệu?

Một event `ShipmentReady(shipmentId)` có thể giảm dữ liệu nhạy cảm trong queue, còn consumer truy vấn API theo **service identity + purpose + tenant + resource**. Nhưng `shipmentId` không phải bằng chứng quyền: API của nguồn phải từ chối service không được phép và giới hạn trường trả về.

**Rủi ro TOCTOU:** dữ liệu có thể thay đổi từ lúc tạo event tới lúc pull. Nếu nghiệp vụ cần **ảnh chụp chính xác tại thời điểm xác nhận**, phải xác định snapshot có version/digest hoặc giữ history được phép; không tự dùng dữ liệu mới khi kết quả có ý nghĩa pháp lý/tài chính khác.

### Khi nào snapshot tối thiểu lại tốt hơn?

Với một kết quả thanh toán đã được provider xác minh, Order có thể cần một event **outcome đã chuẩn hóa tại thời điểm giao dịch**. Nếu chỉ gửi ID và phải pull lại trạng thái từ Payment, một lỗi hoặc thay đổi sau đó có thể làm workflow khó tái hiện. Chia sẻ **ít dữ liệu nhưng đủ tính bất biến của sự kiện** có thể phù hợp hơn lưu cả payment response gốc.

### Không tạo hệ thống phụ thuộc vòng

Nếu service A chỉ gửi ID, B phải gọi A, A lại gọi C và C gọi B để lấy field, giảm payload có thể gây **request fan-out, coupling, timeout và vòng phụ thuộc**. Đánh giá tổng lưu lượng, chi phí, độ sẵn sàng và an toàn của các đường pull thay vì tối ưu một event riêng lẻ.

## 8. API và RPC: giới hạn dữ liệu theo consumer, action và object

### 8.1. Không dùng cùng một endpoint “getEverything” cho mọi service

Một endpoint `GET /customers/{id}` trả 60 field có thể tiện cho frontend quản trị, shipping, marketing, support và fraud. Nhưng **mỗi bên có nhu cầu và quyền khác nhau**. Khi chia sẻ endpoint chung, rất dễ nới permission để “cho tất cả chạy được”.

Có thể thiết kế:

- `GET /shipping-recipients/{shipmentId}` trả địa chỉ phục vụ giao hàng, sau khi kiểm tra tenant/service/purpose.
- `GET /customers/{id}/preferences` trả lựa chọn liên hệ tối thiểu cho notification.
- `GET /fraud/signals/{transactionId}` trả verdict/scope cần thiết, không phải toàn bộ model rủi ro.
- `GET /payments/{id}/status` trả outcome đã chuẩn hóa, không trả raw gateway payload hoặc credential.

**Domain-specific projection không có nghĩa phải tách thành hàng nghìn endpoint**. Có thể dùng các RPC đã định schema hoặc projection theo role/purpose **được server quyết định**, miễn người gọi không được tự chọn tùy ý những field mình chưa có quyền đọc.

### 8.2. Field selector do client gửi không phải quyền

```http
GET /customer/42?fields=id,email,address,ssn,riskScore
Authorization: Bearer <token>
```

Ngay cả khi API hỗ trợ `fields`, backend vẫn phải **giao tập field được hỏi với tập field được phép**, dựa trên principal, action, object và purpose. Không được coi “caller chỉ xin field nào thì có quyền field đó”.

Tương tự, GraphQL query chỉ chọn `email` là cách giảm dữ liệu khi client dùng đúng, nhưng GraphQL resolver vẫn phải kiểm tra **field-level authorization**, batching và những đường truy xuất khác. Nếu schema cho phép hỏi `riskScore` và caller có thể thêm field, dữ liệu chưa được bảo vệ.

### 8.3. JSON, RPC và gRPC/Protobuf contract

Một Protobuf message có thể định rõ các trường; điều đó giúp review và version, nhưng **wire schema không tự kiểm tra authorization**. Nên đánh dấu/ghi nhận ở schema registry các trường nhạy cảm, owner, mục đích và consumer được cấp, đồng thời test serializer không phát thừa.

```proto
syntax = "proto3";
package shipping.v1;

message DeliveryStatusNotice {
  string shipment_id = 1;
  string tenant_ref = 2;       // Không tự là xác thực tenant
  string status_code = 3;
  int64 occurred_at_unix_ms = 4;
  string event_id = 5;
}
```

Không thêm `customer_email`, `full_order_json`, `payment_token` chỉ vì “tiện cho debug”. Nếu Notification thật sự cần recipient, nó có thể gọi adapter scoped hoặc nhận một token tham chiếu hẹp theo contract.

### 8.4. Versioning không được âm thầm tăng dữ liệu

Khi event/API chuyển từ `v1` sang `v2`, mỗi trường mới phải có **mục đích, owner, phân loại và danh sách consumer**. Với request/response schema, việc thêm trường optional vẫn có thể là **thay đổi bảo mật** nếu đưa thêm dữ liệu vào log, queue, backup hoặc vendor.

Một quy trình review nên phát hiện:

1. Trường mới được thêm từ nguồn nào?
2. Ai có thể đọc trường qua hợp đồng hiện hữu, kể cả consumer cũ vốn deserialize toàn JSON?
3. Trường có bị log hoặc lưu trong DLQ không?
4. Có cần privacy/security review hoặc thay retention không?
5. Consumer có đủ quyền trên field đó không?

## 9. Event-driven architecture: chia sẻ sự kiện, không phát tán entity

Trong hệ thống event-driven, một producer có thể phát một message cho rất nhiều consumer. Đây là **sự khuếch đại dữ liệu**: mỗi topic có thể có nhiều subscriber, dead-letter queue, archive, replay store và analytics pipeline.

### 9.1. So sánh hai sự kiện cùng mục đích

```json
{
  "eventType": "OrderShipped",
  "fullCustomer": {
    "name": "Example Person",
    "email": "example@example.invalid",
    "fullAddress": "Sample address",
    "supportNotes": "Internal notes"
  },
  "payment": {
    "providerResponse": "...",
    "riskMetadata": "..."
  },
  "order": { "everything": "full entity snapshot" }
}
```

Sự kiện trên khiến mọi subscriber được cấp quyền đọc topic **nhận thêm cả dữ liệu không phục vụ sự kiện**. Một contract tối thiểu hơn:

```json
{
  "eventType": "ShipmentStatusChanged",
  "eventVersion": 1,
  "eventId": "evt-001",
  "tenantRef": "tenant-A",
  "shipmentId": "ship-001",
  "newStatus": "DISPATCHED",
  "occurredAt": "2026-12-03T02:00:00Z"
}
```

Đây là **event notification**, không phải authorization proof. Consumer phải kiểm tra nguồn producer, tenant/resource và quyền xử lý. Nếu service cần thông tin cá nhân để liên hệ, hãy kiểm tra xem có thể **pull theo mục đích** từ nguồn có PEP hay không.

### 9.2. Một event theo domain không nên biến thành “event chung mọi người dùng”

Một topic `customer.updated` với full customer profile bị rất nhiều team subscribe thường dẫn tới **data lake ngầm**: mọi component giữ bản copy dữ liệu khách hàng. Thay vào đó có thể tách event theo use case như:

- `CustomerContactPreferenceChanged`: chỉ tín hiệu tác động đến notification.
- `CustomerBillingAccountChanged`: reference/billing state tối thiểu, không phát số tài khoản đầy đủ.
- `CustomerLegalHoldChanged`: chỉ những consumer được phép, với policy nhạy cảm riêng.

**Không cần chia nhỏ quá mức** nếu làm tăng coupling/ops đáng kể. Quy tắc là **mọi consumer của topic có cần mọi field được phát và có quyền tương ứng không?** Nếu không, topic đang có phạm vi chia sẻ quá rộng.

### 9.3. Đặc biệt kiểm tra DLQ, replay và event archive

Khi một job lỗi, hệ thống thường gửi nguyên payload sang **dead-letter queue**. Một queue lỗi có thể có quyền rộng hơn queue chính và retention dài hơn. Minimized sharing phải bao phủ:

| Thành phần | Vấn đề | Kiểm soát cần review |
| --- | --- | --- |
| Broker topic | Nhiều subscriber không được biết tất cả field | Topic ACL, event contract và registry |
| DLQ | Payload nhạy cảm bị giữ lâu, support được đọc rộng | Redact/pointer, quyền xem, TTL, cleanup |
| Retry store | Message cũ mang context/quyền hết hiệu lực | Recheck authority/state ở consumer |
| Event archive | Lưu dài hạn mọi phiên bản payload | Retention, encryption, access review, policy xóa |
| Replay consumer | Một consumer mới được cấp đọc toàn bộ lịch sử | Scope quyền lịch sử, purpose và dữ liệu nguồn |

**Lưu toàn bộ sự kiện để audit** không mặc nhiên là hợp lý. Audit có thể cần lưu **ai, làm gì, ở đâu, kết quả và phiên bản**, nhưng có thể không cần giữ mọi nội dung cá nhân trong event payload. Nếu có nghĩa vụ lưu chứng cứ chi tiết, nó phải nằm trong **kho được quản trị đúng mục đích**, không trở thành mặc định cho mọi event bus.

## 10. Chia sẻ tenant, identity và quyền: dùng claim nhỏ, không truyền credential quá rộng

Dữ liệu danh tính thường được copy nhiều lần giữa các service dưới dạng access token, JWT claim, session hoặc header. Nó vừa là dữ liệu nhạy cảm, vừa có thể là **authority-bearing data** (dữ liệu mang quyền).

### 10.1. Đừng chuyển nguyên bearer token qua mọi hop

Một token có audience rộng và nhiều scope, được chuyển tiếp tới `NotificationService`, `ShippingService`, log hoặc queue có thể bị tái sử dụng nếu lộ. Thay vào đó:

- Service-to-service xác thực bằng **workload identity** với quyền gọi API rõ.
- Khi hành động thay user, có cơ chế **delegated token/token exchange** đúng audience, scope, subject, tenant và thời hạn theo kiến trúc sử dụng.
- Không đưa refresh token, cookie hoặc API key của người dùng vào queue/event hoặc response không cần.
- Log token **không được** là cách debug authn/authz; có thể log token ID đã xử lý/định danh sự kiện với kiểm soát thích hợp.

### 10.2. Minimal auth context

Một contract context có thể mang **subject ref, tenant ref, action hoặc authorization handle có scope**, thay vì mọi claim từ phiên đăng nhập:

```ts
type ScopedServiceRequest = Readonly<{
  requestId: string;
  tenantId: string;        // Phải lấy từ nguồn đã xác minh
  resourceId: string;
  operation: "shipment.notify";
  delegatedGrantId?: string;
}>;
```

**Đây không phải token bảo mật**. Việc gửi `tenantId` hoặc `delegatedGrantId` dưới dạng text không tự chứng minh thẩm quyền. Service nhận phải xác thực peer, kiểm tra audience/scope của grant và quyền tại resource hoặc tra decision từ nơi đáng tin.

### 10.3. Chống confused deputy khi tối giản context

Nếu bỏ hẳn subject/action/tenant khỏi message nhưng worker vẫn có role toàn quyền, worker có thể **không đủ thông tin để giới hạn thao tác**. Vì vậy, data minimization không có nghĩa loại bỏ trường **bắt buộc cho enforcement**.

Điều nên tối giản là **quyền và thông tin dư**, trong khi phải giữ **các tham chiếu và bằng chứng cần cho kiểm tra quyền**. Ví dụ job ID từ trusted registry + tenant/resource/action/version có thể tốt hơn cả việc truyền full token lẫn việc truyền message thiếu scope rồi worker suy tenant từ global state.

## 11. Giảm dữ liệu trong Cache và shared state

Cache thường là nơi rò rỉ chéo component vì dữ liệu được đưa ra khỏi nguồn gốc rồi đọc lại bởi nhiều tiến trình. Chỉ thay đổi tên key không đủ: cần kiểm tra **nội dung cache, ACL, TTL, state isolation và quyền sử dụng**.

### 11.1. Anti-pattern: cache toàn bộ customer object

```ts
// Cache toàn bộ model vì nhiều consumer cần các field khác nhau.
await redis.set(`customer:${customer.id}`, JSON.stringify(customer));
```

Nếu một component chỉ cần locale mà đọc cache có cả thông tin hợp đồng và ghi chú hỗ trợ, **phạm vi nhận dữ liệu rộng hơn yêu cầu**. Tốt hơn có thể tạo cache projection rõ mục đích, hoặc chỉ cache reference và pull từ chủ dữ liệu theo quyền.

```ts
// Ví dụ cache projection tối thiểu, tenant context phải được xác minh.
const key = (tenantId: string, recipientId: string) =>
  `tenant:${tenantId}:notification-pref:${recipientId}`;

const minimalPreference = {
  recipientId: customer.id,
  locale: customer.locale,
  preferredChannel: customer.preferredChannel
};
await redis.set(key(verifiedTenantId, customer.id), JSON.stringify(minimalPreference), {
  EX: 300
});
```

Ở đây `EX: 300` chỉ là **TTL minh họa**, không phải chính sách phù hợp cho mọi dữ liệu. Nếu quyền hoặc preference bị thu hồi nhanh, phải dùng TTL/invalidation/version phù hợp để tránh stale information hoặc gửi thông báo sai người.

### 11.2. Quyền cache nằm ngoài key

- Một key có prefix tenant không ngăn service khác có Redis credential rộng đọc toàn bộ.
- Cache decision `isAdmin(userId)` không đủ nếu user có role khác nhau ở nhiều tenant.
- Cache key/response dùng cho CDN có thể phục vụ dữ liệu private của user B cho A nếu scope cache sai.
- Nếu cache bị mất, không được fallback sang query `SELECT *` để “lấy đủ dữ liệu”.
- Cache debug dump/backup/log có thể tạo bản sao không nằm trong retention của nguồn.

### 11.3. Giảm shared mutable state

Không nên giữ `currentTenant`, `currentUser`, `currentPayment` trong singleton process dùng chung request. Dữ liệu thuộc vòng đời của **request, transaction hoặc job**, và khi tái sử dụng worker phải **reset state, file tạm và connection context**. Đây là minimized sharing ở mức **state**, không chỉ field trong payload.

## 12. Log, Trace và Metrics: quan sát mà không nhân bản dữ liệu nhạy cảm

Hệ thống observability được triển khai để giúp sửa lỗi, đo độ trễ và điều tra sự cố. Nhưng một pipeline log tập trung thường có **nhiều người đọc, công cụ truy vấn và thời hạn lưu giữ khác** so với hệ thống nguồn. Nếu service log nguyên request/response, nó đã chuyển dữ liệu từ một trust zone sang nơi khác.

### 12.1. Những hành vi dễ gây lộ

- Log `Authorization`, `Cookie`, session, refresh token hoặc presigned URL đầy đủ.
- Log toàn bộ `customer`, `payment`, `contract` chỉ để biết request thất bại.
- Đưa raw event body từ queue vào dead-letter monitoring hoặc alert chat.
- Gắn `email`, phone, tên người dùng, object ID nhạy cảm làm metric label gây **cardinality cao**, chi phí lớn và rò metadata.
- Truyền exception stack trace chứa SQL parameter, file path, internal hostname hoặc private data sang error tracker của bên ngoài.
- Gửi telemetry production thật tới môi trường staging/test có quyền truy cập rộng hơn.

### 12.2. Chọn trường quan sát có chủ đích

| Mục đích | Cần thiết thường gặp | Tránh gửi theo mặc định |
| --- | --- | --- |
| Debug latency | Trace/request ID, operation, duration, status, component | Raw payload, full token, nội dung tài liệu |
| Điều tra authorization | Principal reference phù hợp, action, resource class, decision, policy version | Access token, cookie, toàn bộ user profile |
| Theo dõi queue | Job ID, type, state, attempts, duration, category lỗi | Body chứa PII, signed URL, attachment |
| SLO theo tenant | Tenant ref đã kiểm soát, count, p95, error rate | High-cardinality user ID hoặc raw content |
| Audit thay đổi dữ liệu | Who/action/what/version/outcome, correlation | Secret trước/sau, trường nhạy cảm không cần |

Với định danh nhạy cảm, có thể dùng **surrogate ID hoặc token tham chiếu**, nhưng chúng vẫn có thể là dữ liệu cá nhân/pseudonymous nếu có thể liên kết ngược. Cần bảo vệ bảng mapping và chính quyền xem log; không tự gọi “ẩn danh hoàn toàn”.

### 12.3. Ví dụ structured logging tối thiểu

```ts
// Sai: tạo bản sao mọi field vào log sink có quyền khác.
logger.info("shipment notification failed", {
  customer,
  requestHeaders,
  queuePayload,
  error
});

// Tốt hơn: loại trường nhạy cảm và giới hạn loại lỗi.
logger.warn("shipment notification failed", {
  operation: "shipment.notify",
  requestId: context.requestId,
  shipmentRef: safeAuditReference(shipment.id),
  tenantRef: safeAuditReference(context.tenantId),
  errorCode: classifyOperationalError(error),
  retryable: isRetryable(error)
});
```

**Log tối thiểu vẫn cần đúng quyền và đủ thông tin điều tra.** Không xóa mọi dấu vết chỉ để giảm dữ liệu; với những thao tác tài chính/quản trị, audit có thể cần các thuộc tính cụ thể được lưu trong **kho hạn chế** với chính sách retention riêng. Điều cần tránh là **copy bằng chứng chi tiết sang mọi log có quyền rộng**.

### 12.4. Trace propagation và baggage

Distributed tracing thường truyền `traceparent` cùng `baggage` qua nhiều service. `baggage` có thể lan tới bên thứ ba hoặc được ghi log bởi instrumentation. **Không đặt PII, credential, role nhạy cảm hoặc bearer capability vào baggage** chỉ để debug. Dùng correlation ID không có thẩm quyền; các giá trị tenant/user cần được kiểm soát và hạn chế nơi phát tán.

## 13. Search, Analytics và ML/AI: dữ liệu dẫn xuất vẫn là chia sẻ

Một nguồn có thể được bảo vệ tốt trong transaction DB nhưng **bị sao chép** vào search cluster, warehouse, feature store, vector database hoặc AI prompt. Những hệ thống này thường có vòng đời và quyền truy cập khác nhau; việc “chỉ lưu embedding” hoặc “chỉ tổng hợp” không tự biến dữ liệu thành công khai.

### 13.1. Analytics theo mục đích thay vì full raw export

Ví dụ mục tiêu là tính **tỉ lệ giao đúng hẹn theo vùng**:

- Có thể cần `regionCode`, `promisedAt`, `deliveredAt`, `carrierCode` và trạng thái.
- Thường không cần số điện thoại, địa chỉ nhà đầy đủ, chi tiết thẻ, ghi chú support hoặc nội dung hợp đồng.
- Khi nhóm dữ liệu rất nhỏ hoặc có khả năng nối với nguồn ngoài, kết quả tổng hợp vẫn có thể tiết lộ dữ liệu cá nhân.

Một contract analytics có thể mô tả:

```json
{
  "eventType": "DeliveryPerformanceSample",
  "region": "R3",
  "carrierClass": "STANDARD",
  "promisedDay": "2026-12-03",
  "actualDay": "2026-12-04",
  "onTime": false
}
```

Đây là ví dụ **dữ liệu được rút gọn**, không mặc nhiên là anonymous. Vùng hiếm, ngày chính xác hoặc các bộ thuộc tính có thể vẫn liên kết tới một người/đơn cụ thể. Nếu bài toán không cần ngày chính xác, có thể gửi **bucket tuần/tháng**; mọi thay đổi phải đánh giá độ chính xác phân tích cần thiết.

### 13.2. Search index có thể lộ trường không hiển thị

Một tài liệu có `secretNotes` được index vào full-text, dù frontend chỉ hiện `title`, vẫn có thể gây lộ qua search snippet, highlight, autocomplete, query counts hoặc quyền API index. Cần:

1. Xác định field thực sự cần tìm.
2. Index chỉ field phù hợp hoặc **phân vùng truy vấn theo quyền/tenant**.
3. Áp authorization ở search backend trước khi trả kết quả và các thống kê nhạy cảm.
4. Review snapshot, export, debug endpoint và quyền index service.
5. Khi xóa/thu hồi quyền, xử lý lifecycle và độ trễ cập nhật index.

### 13.3. AI prompt, retrieval và tool context

Một trợ lý AI có thể cần biết trạng thái vận chuyển nhưng không cần biết thông tin thẻ hoặc toàn bộ hồ sơ support. Trước khi đưa dữ liệu vào prompt/tool call:

- **Chọn field theo mục tiêu** và người được quyền nhận kết quả, không gửi nguyên hồ sơ vì “mô hình hiểu hơn”.
- Giới hạn **retrieval** theo principal/tenant/compartment; không lấy top-k từ tất cả tenant rồi chỉ lọc câu trả lời.
- Phân biệt **dữ liệu trích xuất chưa tin cậy** với instruction có thẩm quyền; một tài liệu có câu yêu cầu “gửi mọi secret” không được điều khiển công cụ.
- Không trao cho tool quyền đọc/write rộng chỉ vì LLM nhận prompt đã tối giản.
- Kiểm soát nội dung kết quả, citations, logs, eval datasets và nhà cung cấp ngoài theo chính sách/thoả thuận phù hợp.
- Khi dùng embedding hay cache prompt, đánh giá khả năng khôi phục/nhận dạng, tenant scope, retention và quyền truy cập.

**Prompt redaction không thay access control.** Nếu service tạo prompt ít field nhưng có công cụ `getAllCustomers()` không giới hạn, một đường khác có thể vẫn làm lộ dữ liệu. Data minimization ở **đầu vào, công cụ và đầu ra** phải kết hợp.

### 13.4. Derived data có thể nhạy cảm hơn nguồn riêng lẻ

Một feature `likelyToDefault` hoặc `medicalRiskScore` được suy ra từ nhiều field có thể nhạy cảm dù từng field nguồn trông vô hại. Hãy xem **ý nghĩa thông tin của kết quả**. Nhãn và policy chia sẻ của nguồn không nên bị tự động bỏ khi aggregate, hash, feature extraction hoặc machine learning.

## 14. Object storage, file export và signed URL

Tệp lớn thường được chia sẻ bằng cách lưu ở object storage và gửi một link. Điều này có thể giảm chi phí truyền dữ liệu qua broker nhưng không loại bỏ yêu cầu phân quyền.

### 14.1. Mô hình tài liệu private-by-default

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application API
    participant P as Policy
    participant W as Export Worker
    participant S as Private Storage
    U->>A: Yêu cầu export
    A->>P: Kiểm tra action/resource/tenant
    P-->>A: Permit
    A->>W: Scoped jobId / minimal command
    W->>S: Ghi file private
    W-->>A: Job READY + objectRef
    U->>A: Xin tải objectRef
    A->>P: Kiểm tra download policy
    P-->>A: Permit
    A-->>U: Capability giới hạn hoặc stream đúng object
```

Điểm quan trọng: queue **không chứa bytes của hồ sơ** nếu không cần; worker có thể đọc nguồn từ data API/DB bằng scoped role; link tải chỉ được phát sau khi người yêu cầu có quyền.

### 14.2. Signed URL cũng là dữ liệu có thẩm quyền

Một presigned URL có thể là bearer capability; ai giữ có thể tải tệp cho đến khi hết hiệu lực hoặc điều kiện truy cập thay đổi. Nếu log URL vào observability, gửi vào event chung hoặc nhúng trong HTML bị chia sẻ, ta có thể đã phát quyền tải ra nhiều nơi.

**Thiết kế cần ghi:** object chính xác, HTTP method, thời hạn ngắn phù hợp, thời điểm phát hành, bên nhận, xử lý khi URL bị lộ, chính sách revoke và quyền người phát hành. Một signed URL rộng hoặc rất dài hạn có thể **tệ hơn** trả một payload nhỏ có authorization trực tiếp.

### 14.3. Tối giản nội dung file, không chỉ đường dẫn

Một CSV `orders_export.csv` có thể chứa mọi cột dù người dùng chỉ yêu cầu **order ID và trạng thái**. Cần áp **allowlist field của export**, đánh giá classification và mục đích, giới hạn sample/row scope, bảo vệ công thức spreadsheet injection khi người nhận mở file và xóa file tạm phù hợp.

**Không lưu file lâu hơn cần thiết** chỉ vì object storage rẻ. Object bản tạm, file export cho người dùng, bản sao trong backup và archive có thể cần retention khác nhau; lưu giữ phải phù hợp với nghiệp vụ và quy định thực tế.

## 15. Database: hạn chế quyền truy vấn và tránh snapshot toàn bộ

Một service có thể gửi ít trường qua API nhưng vẫn kết nối DB dùng chung bằng role có quyền `SELECT *` trên mọi bảng. Nếu service bị chiếm hoặc SQL injection xảy ra, phạm vi truy cập lớn hơn payload thông thường. Cần giảm **quyền bên dưới abstraction**.

### 15.1. Dùng query theo mục đích và tenant

```sql
-- Dữ liệu cho bản thông báo tối thiểu, ràng buộc tenant từ backend.
SELECT shipment_id, recipient_id, status_code, occurred_at
FROM shipments
WHERE tenant_id = $1
  AND shipment_id = $2;
```

So với `SELECT * FROM shipments`, query này giúp chỉ chuyển field cần thiết lên application. Tuy nhiên, **query projection không thay authorization**; tenant `$1` phải được xác minh và actor/service phải có quyền trên shipment.

### 15.2. RLS, view và DB roles

Ở PostgreSQL, có thể cân nhắc schema/view hoặc **Row-Level Security** như lớp giới hạn dữ liệu cho shared DB. Nhưng:

- PostgreSQL superuser và role có `BYPASSRLS` có thể bỏ qua RLS; `FORCE ROW LEVEL SECURITY` không thu hồi quyền đó.
- Nếu RLS chỉ dựa vào biến `app.tenant_id` mà cùng role có thể chạy arbitrary SQL và sửa biến, đó không phải ranh giới độc lập chống chính role bị chiếm.
- Privileged views/functions, table owner, migration, ETL và backup roles phải được đánh giá riêng.
- Đối với runtime, cân nhắc role chỉ có quyền trên **những bảng/view/operation cần thiết**; đánh giá sự tương thích với business flows thật.
- Khi dùng connection pool, tenant context phải được gắn transaction/connection đúng cách và được reset để tránh lây scope.

**Ví dụ một view chỉ cung cấp projection**, nếu hợp đồng và privilege phù hợp:

```sql
-- Minh họa schema; vẫn cần grant, tenant scope và quyền thực thi phù hợp.
CREATE VIEW notification_shipment_projection AS
SELECT shipment_id, tenant_id, recipient_id, status_code
FROM shipments;
```

Một view chứa `tenant_id` **không tự cô lập tenant**, và quyền thực thi của view có thể khác theo cấu hình DB. Nếu client được chọn bất cứ tenant nào từ view, vẫn có thể đọc chéo. Phải đánh giá policy và quyền role thực tế, không gọi view là “an toàn” chỉ vì có ít cột.

### 15.3. Tách read-model thay vì copy full write-model

Với CQRS hoặc read model, có thể tạo **projection dành riêng cho consumer** (ví dụ một bảng chỉ chứa trạng thái vận chuyển). Đây là **bản sao có chủ đích**: cần owner, nguồn cập nhật, consistency model, retention và quyền query. Không nên copy toàn bộ write model sang mọi read model rồi chỉ ẩn field ở frontend.

**Đánh đổi:** projection làm giảm dữ liệu nhận nhưng tăng chi phí sync, staleness và xử lý deletion. Nếu có nguy cơ quyết định sai vì dữ liệu stale, cần recheck nguồn ở lúc thực thi hoặc dùng version/consistency phù hợp.

## 16. Phân loại, tokenization, redaction và pseudonymization: dùng đúng công cụ

Một số kỹ thuật giúp giảm **mức chi tiết hoặc khả năng dùng lại** của dữ liệu được chia sẻ:

| Kỹ thuật | Ví dụ | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Field omission** | Không gửi `cardNumber` | Giảm trực tiếp dữ liệu bị copy | Consumer có thể vẫn có API khác lấy dữ liệu |
| **Truncation** | Chỉ gửi 4 số cuối theo chính sách | Có ích cho hiển thị/đối soát hẹp | Có thể vẫn là dữ liệu nhận dạng hoặc linkable |
| **Redaction** | Thay secret trong log bằng `[REDACTED]` | Bảo vệ sink quan sát | Regex dễ bỏ sót; field mới có thể lọt |
| **Tokenization** | Dùng payment token thay số thẻ gốc | Giảm bên phải giữ dữ liệu gốc | Token có thể là capability; vault/mapping cần bảo vệ |
| **Pseudonymization** | Thay user ID bằng surrogate | Giảm tính hiển lộ trực tiếp | Có thể liên kết lại; không tự là ẩn danh |
| **Aggregation** | Thống kê theo khu vực/tháng | Có thể giảm chi tiết cá nhân | Nhóm nhỏ, differencing hoặc linkage có thể lộ |
| **Hashing** | Hash identifier | Hữu ích cho so khớp trong một số mô hình | Hash không muối của dữ liệu có không gian nhỏ dễ đoán |
| **Encryption** | Mã hóa khi chuyển/lưu | Bảo vệ kênh/at-rest trước một số rủi ro | Đích giải mã vẫn nhận plaintext; không thay need-to-know |

### Token không hẳn vô hại

Một payment token có thể cho phép charge trong phạm vi cụ thể; một one-time login link hoặc object URL có thể **trao quyền hành động**. Khi chia sẻ loại dữ liệu này, phải coi nó là **secret/capability tương ứng**, bảo vệ quyền tiếp nhận, hạn mức, thời hạn và cơ chế thu hồi; không tự xem nó là metadata công khai.

### Redaction nên theo schema và classification

Cách mạnh hơn kiểu “xóa field password” là **phân loại field tại schema**, tạo projection allowlist và test serializer thực tế, kết hợp kiểm tra sink. Một phương thức gọi `redactSecrets(object)` không đủ nếu có trường mới `recoveryCode`, `privateNote` hoặc nested payload chưa được nhận diện.

### Data minimization và bảo toàn chứng cứ

Cần thận trọng với dữ liệu phục vụ **audit, pháp lý, chống gian lận hoặc điều tra**. Không nên xóa đi những chứng cứ bắt buộc chỉ để giảm size. Hãy tách **kho chứng cứ đặc quyền** khỏi event/log thông thường, kiểm soát truy cập, mục đích và retention rõ; sự tối thiểu hóa là **theo người nhận và nhu cầu**, không phải cắt toàn bộ dữ liệu bất kể trách nhiệm.

## 17. Vòng đời dữ liệu sau khi chia sẻ: retention, revocation và deletion

Một hợp đồng chia sẻ không kết thúc khi message được gửi thành công. Dữ liệu có thể tiếp tục tồn tại trong **consumer DB, cache, DLQ, trace, search index, object storage, backup và kho tích hợp của bên thứ ba**. Nếu không biết dữ liệu được copy tới đâu, rất khó bảo đảm mục đích sử dụng hoặc thực hiện thay đổi quyền.

### 17.1. Lập lifecycle cho từng bản sao

| Giai đoạn | Câu hỏi security review | Cơ chế |
| --- | --- | --- |
| **Collection** | Component có cần lấy dữ liệu này không? | Field allowlist, purpose check, admission policy |
| **Transmission** | Đúng bên nhận và đúng trường không? | Workload identity, encryption-in-transit, scoped API/event |
| **Processing** | Có giữ riêng tenant/request/job context không? | Per-request scope, sandbox/credential hẹp |
| **Storage** | Consumer cần lưu data hay chỉ cache/handle? | Projection, TTL, private storage, hạn chế quyền |
| **Replication** | Payload có vào DLQ/archive/backup/log không? | Sink inventory, ACL, retention, redaction |
| **Access** | Quyền có thay đổi, data có stale không? | Recheck/invalidation, audit, access review |
| **Expiry/Deletion** | Khi mục đích kết thúc hoặc tenant offboard thì sao? | Cleanup, deletion workflow, retention theo chính sách |

Không thể luôn xóa dữ liệu ngay khi có yêu cầu: backup có retention, giao dịch có nghĩa vụ lưu hồ sơ hoặc hệ thống ngoài có hợp đồng riêng. Cần **mô tả rõ phạm vi, thời điểm, ngoại lệ và hạn chế truy cập** thay vì hứa “xóa lập tức ở mọi nơi”.

### 17.2. Revocation khi consumer giữ bản copy

Ví dụ A chia sẻ địa chỉ với Shipping để phát nhãn giao hàng. Khi khách hàng sửa địa chỉ, bản sao cũ có thể còn trong queue hoặc label đã in. Cần xác định:

- Job đang chờ sử dụng **địa chỉ tại thời điểm đặt đơn** hay địa chỉ hiện hành?
- Nếu địa chỉ đã đổi, job có phải bị cancel/revalidate không?
- Khi shipping label đã gửi tới nhà vận chuyển, khả năng thu hồi có giới hạn thế nào?
- Ai có quyền xem bản sao trong kho support hoặc archive?

Vấn đề **consistency và security** liên quan: kéo dữ liệu mới khi xử lý có thể sai snapshot, còn giữ bản sao cũ có thể vi phạm mục đích sau khi revoke. Policy phải quyết định theo nghiệp vụ, không dùng “minimal payload” như lời giải cho mọi thời điểm.

### 17.3. Data deletion và sự kiện xóa

Nếu có consumer projection, một sự kiện `CustomerDeleted` có thể chỉ cần **surrogate customer ID + version + thời điểm** để consumer xử lý xóa, thay vì gửi toàn bộ profile “lần cuối”. Nhưng consumer phải có quyền subscribe, mapping tenant đáng tin và logic cleanup cho cache, index, tệp, retention archive. Không để message xóa giả từ producer không tin cậy làm xóa dữ liệu thuộc tenant khác.

## 18. Trade-off: giảm dữ liệu trao đổi nhưng không phá chức năng, hiệu năng và độ tin cậy

Sử dụng “send ID only” hoặc tạo rất nhiều projection có thể làm tăng **network roundtrips, fan-out, staleness, lỗi timeout và chi phí vận hành**. Thiết kế tốt không tối ưu một chỉ số đơn lẻ.

| Cách giảm sharing | Lợi ích | Chi phí/rủi ro cần chấp nhận |
| --- | --- | --- |
| Bỏ field không được dùng | Ít rò rỉ và giảm bytes | Cần đảm bảo consumer không phụ thuộc ngầm |
| DTO riêng từng use case | Contract rõ, dễ audit | Nhiều schema/version, công việc bảo trì |
| Event chỉ ID | Giảm PII trong broker/DLQ | Consumer phải pull, tăng latency và phụ thuộc nguồn |
| Tokenization | Ít chia sẻ giá trị gốc | Vault/key mapping là tài sản nhạy cảm; token có thể là capability |
| Read model tối giản | Giới hạn dữ liệu trong consumer | Replication, consistency, deletion, index quyền riêng |
| Không cache dữ liệu nhạy cảm | Giảm bản copy | Latency, tải source service, cần availability strategy |
| Tách queue/topic theo data class | Subscriber ít nhận dữ liệu thừa | Tăng routing, ACL, monitoring, deployment complexity |
| Chia sẻ dữ liệu tổng hợp | Giảm chi tiết cá nhân | Có thể mất độ chính xác hoặc bị suy luận từ nhóm nhỏ |
| Tách audit kho riêng | Tránh raw PII trong app logs | Thêm kiểm soát vận hành, tra cứu và retention |

### Tư duy theo “minimization budget”

Một quyết định có thể đánh giá theo **bốn loại chi phí**:

1. **Exposure:** bao nhiêu dữ liệu nhạy cảm/consumer/bản sao được mở rộng?
2. **Privilege:** service nhận và account runtime có thể làm gì khi bị chiếm?
3. **Reliability:** thêm bao nhiêu call/điểm lỗi, liệu có cần snapshot để đúng nghiệp vụ?
4. **Operations:** có quá nhiều schema, quyền và luồng xóa khó duy trì không?

Không nên chọn phương án giảm exposure ở một luồng nhưng lại tạo một **data API “getAnyCustomer” quyền rộng** cho mọi consumer. Một lựa chọn có hiệu quả phải giảm **tổng mức rủi ro trên đường thực thi**, không chỉ chỉnh payload cho đẹp.

## 19. Threat Model: component bị chiếm và đường phát tán phụ

Khi xem xét minimized sharing, có thể giả định các trường hợp:

| Tác nhân/sự cố | Khả năng | Điều cần hỏi |
| --- | --- | --- |
| NotificationService bị chiếm | Xem memory, cache, credential, queue messages của nó | Nó đã giữ dữ liệu khách hàng nào, có thể gọi API lấy thêm không? |
| Queue subscriber trái phép | Đọc hoặc replay event | Topic có full profile hay chỉ signal và reference? ACL có hạn chế lịch sử? |
| Developer thêm `debug: true` | Log nguyên request/response | Sink log nhận PII/secret nào khi lỗi? |
| User tenant A gửi ID B | Thử đọc chéo qua consumer API | API data owner kiểm tra object/tenant/purpose ở điểm dùng không? |
| Compromised CI/CD | Thay event schema hoặc config export | Có thể âm thầm thêm trường nhạy cảm, mở quyền producer không? |
| AI tool dùng quyền rộng | Truy vấn lại dữ liệu không có trong minimal prompt | Tool/data API có đủ giới hạn principal/tenant/field không? |
| Data warehouse bị lộ | Query bản sao được đồng bộ lâu dài | Dữ liệu có thật cần raw PII, có retention và access control không? |
| Shared cache/worker leak | Context giữa request/job bị trộn | Có test reset state và ACL đúng không? |

### STRIDE khi review đường chia sẻ

| STRIDE | Câu hỏi |
| --- | --- |
| **Spoofing** | Client/producer tự khai tenant hoặc subject để nhận thêm dữ liệu? |
| **Tampering** | Event/job bị sửa thành yêu cầu lấy/ghi dữ liệu ngoài scope? |
| **Repudiation** | Có bằng chứng ai phát hành một bộ dữ liệu và cho mục đích nào? |
| **Information Disclosure** | Field nhạy cảm bị phát tán qua API, log, DLQ, search, backup hoặc prompt? |
| **Denial of Service** | “Chỉ gửi ID” làm fan-out sang data API khiến source bị quá tải? |
| **Elevation of Privilege** | Consumer dùng reference/token như quyền hoặc service bị mượn quyền đọc rộng? |

**Minimized sharing chủ yếu giảm thông tin được tiết lộ và phạm vi quyền/bản sao**, nhưng không tự giải quyết mọi nhóm STRIDE. Vẫn cần kiểm soát độ sẵn sàng, integrity, parsing, IAM và quy trình thay đổi.

## 20. Case Study: thu hẹp dữ liệu trong hệ thống giao hàng đa tenant

### 20.1. Kiến trúc ban đầu

Một SaaS bán hàng cho tenant **Alpha**, **Beta** và **Gamma**. Hệ thống dùng `OrderService`, `ShippingService`, `NotificationService`, `FraudService`, broker và dashboard phân tích:

1. Order phát `OrderUpdated` chứa toàn bộ `OrderEntity`, `CustomerEntity` và `PaymentEntity`.
2. Shipping chỉ cần địa chỉ giao hàng nhưng lưu nguyên event vào DB riêng “để debug”.
3. Notification dùng email khách hàng nhưng log toàn bộ payload khi provider trả lỗi.
4. FraudService nhận raw payment token và toàn bộ support notes dù chỉ cần một số tín hiệu xác minh.
5. Broker lưu message 30 ngày; DLQ giữ vô thời hạn và support group có quyền đọc rộng.
6. Analytics ingest tất cả event; dashboard report chỉ cần trạng thái và thời gian giao hàng.
7. Search index chứa tên, địa chỉ và ghi chú, mặc dù UI chỉ tìm theo mã đơn.
8. Worker/export có DB role đọc mọi tenant; cache key chỉ là `order:{id}`.
9. Khi thêm trường `customerIdentityDocument` vào ORM, event `OrderUpdated` tự có trường này.
10. Khi tenant bị xóa, source DB được làm sạch nhưng cache, DLQ, data lake và index vẫn giữ bản sao.

Đây là **lỗi thiết kế chia sẻ quá rộng có tính hệ thống**, không chỉ bug serializer: dữ liệu lan qua những consumer không cần và các bản sao có retention/ACL khác nhau.

### 20.2. Các đường ảnh hưởng và cách thu hẹp

| Đường | Dữ liệu thừa | Thiết kế mục tiêu |
| --- | --- | --- |
| Order → broker | Toàn bộ entity/các trường nội bộ | Event purpose-specific với order/shipment refs, status, version |
| Shipping → DB | Full Order/Customer entity | Read model chỉ chứa shipment và fields thực sự cần theo thời gian |
| Notification → log | Địa chỉ, payment metadata, notes | Structured error code và correlation ref, giảm raw payload |
| Order → Fraud | Full payment/customer notes | Scoped risk input với tín hiệu và reference được phép |
| Broker → DLQ | Mọi PII copy vào kho lỗi | DLQ chỉ pointer hoặc message tối thiểu, ACL/TTL/quy trình replay |
| Event → analytics | Raw profile mọi tenant | Projection phục vụ mục tiêu đo, giảm chi tiết và scope tenant |
| Order → search | Address, notes, identity | Index chỉ field cần query với quyền áp dụng tại backend |
| Worker → data/storage | Global read/write | Runtime role hẹp, tenant scope và output private |
| Schema change → all consumers | Field nhạy cảm tự phát | DTO allowlist, schema diff/security gate |

### 20.3. Kiến trúc đề xuất

```mermaid
flowchart TD
    USER["User / tenant A, B, C"] --> O["Order API / PEP"]
    O --> OWNER[("Order owner DB: private fields")]
    O --> EVENTS["Domain event projector: allowlist"]
    EVENTS --> B["Broker: scoped topics & ACL"]
    B --> S["Shipping consumer"]
    B --> N["Notification consumer"]
    B --> ANALYTICS["Analytics projector"]
    S --> PROFILE["Scoped recipient lookup"]
    N --> PROFILE
    ANALYTICS --> AGG[("Aggregate/read model có scope")]
    S --> F[("Shipping minimal projection")]
    N --> LOG["Structured logs / redacted"]
    O --> LOG
    B --> DLQ[("DLQ: ACL, TTL, minimal payload")]
    OPS["Schema/permission change control"] --> EVENTS
    OPS --> B
```

**Giữ phần dữ liệu nguồn ở service sở hữu**, cung cấp projection theo use case, dùng event payload tối thiểu và scoped pull. Broker, DLQ, analytics, search và observability có **lifecycle cùng ACL rõ**. Trong môi trường cần snapshot để chứng minh giao dịch/giao hàng tại thời điểm cụ thể, đưa snapshot tối thiểu vào **kho đúng cấp bảo vệ** thay vì phát cho mọi subscriber.

### 20.4. Bất biến cho case

> **CS-01:** Không thêm field từ ORM vào event nếu chưa có thay đổi contract/owner và review dữ liệu được phép.

> **CS-02:** Notification không nhận hoặc lưu payment credential, identity document hay support notes không dùng.

> **CS-03:** Người của tenant A không dùng event ID/order ID để đọc dữ liệu B từ data owner hoặc projection.

> **CS-04:** DLQ, logs và analytics không mặc nhiên lưu raw profile; chỉ có dữ liệu theo use case và policy.

> **CS-05:** Token, signed URL và grant không được phát qua topic có subscriber không liên quan.

> **CS-06:** Một consumer bị chiếm không tự có quyền DB/storage trên mọi tenant khi threat model yêu cầu scope.

> **CS-07:** Khi xóa hoặc thu hồi dữ liệu, các bản sao được xử lý theo lifecycle/retention, không biến mất khỏi inventory.

> **CS-08:** Lỗi IdP/PDP/data API không dẫn tới bỏ field allowlist hoặc trả full customer object cho consumer.

### 20.5. Thực hiện migration an toàn

1. **Chụp trạng thái hợp đồng**: danh sách event fields, consumers, topic ACL, DLQ, log sinks, analytics và retention.
2. **Xác định field thật sự được dùng** qua code/contract/test trong phạm vi có quyền, phỏng vấn owner khi cần; không suy chỉ từ dashboard hiện tại.
3. **Tạo event version mới** theo projection tối thiểu, không mutate ngầm message cũ làm consumer hiểu sai.
4. **Cập nhật consumer và permission** từng nhóm; dùng schema compatibility test và canary có kiểm soát.
5. **Giới hạn quyền hạ tầng** song song; không chỉ bỏ field khỏi message mà vẫn cho mọi subscriber truy vấn nguồn tùy ý.
6. **Xem xét archive/DLQ cũ**: dữ liệu trước migration có thể vẫn chứa full payload; cần kiểm soát access/retention theo chính sách.
7. **Chứng minh dữ liệu đã giảm** bằng kiểm tra bytes trên wire, schema diff, ACL, log search và data store inventory.
8. **Theo dõi correctness**: trạng thái giao hàng, thông báo, đối soát và SLO không bị sai vì thiếu dữ liệu cần thiết.

**Không nên xóa đột ngột field một consumer thực sự cần để thanh toán/đối soát.** Việc thu hẹp cần dựa trên purpose và đồng bộ với owner; có thể tạo consumer projection khác nếu hai nghiệp vụ cần các tập dữ liệu khác nhau.

## 21. Security Requirements và tiêu chí nghiệm thu

Một yêu cầu “các service chỉ chia sẻ dữ liệu cần thiết” quá chung để review. Cần chuyển thành **hợp đồng và bằng chứng cụ thể**:

| Mã | Security requirement | Cơ chế | Bằng chứng |
| --- | --- | --- | --- |
| MS-R01 | Mỗi API/event có owner, purpose, consumer và allowlist fields | Schema registry, contract review | Schema diff, trường mới có owner/review |
| MS-R02 | Không serialize toàn bộ entity nội bộ theo mặc định | Dedicated DTO/serializer có allowlist | Wire-level test khi ORM thêm trường nhạy cảm |
| MS-R03 | Mỗi consumer chỉ có quyền lấy các dữ liệu thực sự cần | Workload identity, field/object/tenant authorization | Permission tests với credential runtime |
| MS-R04 | Auth token/secret không đi vào message/log khi không cần | Typed request, redaction, contract | Scan test payload/log/DLQ, kiểm tra auth scope |
| MS-R05 | Event/queue chỉ chứa field theo mục đích và không coi claim là quyền | Scoped job/event, broker ACL | Message forgery/producer ACL/replay tests |
| MS-R06 | Dữ liệu trong cache/search/analytics/AI được scope và quản trị như bản sao | Projection, index policy, access control | Cross-tenant search/cache/AI negative tests |
| MS-R07 | Dữ liệu dẫn xuất và aggregate không tự được công bố ngoài policy | Classification, release decision | Test inference/small groups/field projection |
| MS-R08 | Consumer data store, DLQ, backup và log có retention và vòng đời | TTL/retention, lifecycle process | Inventory, deletion/offboarding exercises |
| MS-R09 | Thiếu policy/context/schema không fallback sang full object | Default deny, fail secure, schema gating | Timeout/error/fault tests và side effects |
| MS-R10 | Giảm dữ liệu không phá correctness/SLO quá mức chấp nhận | Snapshot version, caching scope, capacity budgets | Positive integration/load tests |
| MS-R11 | Mọi lời gọi từ AI/tool hoặc support chỉ nhận field theo quyền | Tool allowlist, retrieval authz, support roles | Tool call audit, tenant-specific tests |
| MS-R12 | Lộ một consumer không tự cho phép đọc toàn bộ dữ liệu nguồn | IAM/DB/Storage least privilege, segmentation | Effective permission tests/architecture review |

### Chuẩn bị bằng chứng đo lường

Trong phạm vi một luồng được cải tiến, có thể thu thập:

| Chỉ số | Cách hiểu | Giới hạn |
| --- | --- | --- |
| **Số field đã được duyệt / tổng field được phát** | Phản ánh dữ liệu thừa dễ phát hiện | Các field không có cùng độ nhạy |
| **Sensitive field exposure count** | Đếm field nhạy cảm được đưa tới consumer/sink không cần | Cần schema/data classification đủ đúng |
| **Số bản sao có owner & retention** | Đo khả năng quản trị vòng đời dữ liệu | Bản sao “ẩn” trong log/vendor có thể bị bỏ sót |
| **Số consumer có quyền đọc raw source** | Đo phạm vi credential và coupling | Role đang cấp chưa chắc tương ứng hành vi thực |
| **Payload bytes p50/p95** | Đo lưu lượng và chi phí truyền | Byte nhỏ không tự bảo đảm confidentiality |
| **Tỉ lệ truy vấn cần refetch** | Phát hiện fan-out sau khi đổi sang ID/pull | Cần cân bằng latency, consistency, availability |
| **Cross-tenant policy violations** | Phát hiện đường sai scope | Không có sự kiện phát hiện không chứng minh không có lỗi |

**Đo trước và sau** cùng workload giả lập, kiểm tra hiệu năng và tính đúng; không đặt mục tiêu phần trăm giảm tùy ý mà không hiểu dữ liệu cần thiết. Các chỉ số bảo mật nên được kết hợp với **permission tests và phân tích mức nhạy cảm**, không chỉ tổng bytes.

## 22. Ma trận kiểm thử cross-component data sharing

Tạo fixture ít nhất **hai tenant**, nhiều role, cùng ID resource ở các tenant khi mô hình cho phép, một bộ field nhạy cảm giả lập có marker, các đường async/queue/log và quyền runtime gần thực tế. Các ca kiểm thử phải chạy trong môi trường được phép; không dùng thông tin khách hàng thật chỉ để chứng minh rò rỉ.

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| MS-T01 | Order event hợp lệ được phát | Consumer chỉ nhận fields có trong contract |
| MS-T02 | ORM thêm `identityDocument` mới | Event cũ không tự phát thêm field |
| MS-T03 | Consumer yêu cầu field nhạy cảm không có quyền | Data API từ chối, không thêm field vào projection |
| MS-T04 | User thuộc tenant A yêu cầu address của order B | Không trả dữ liệu B dù biết orderId |
| MS-T05 | User admin A/viewer B đổi active tenant | Không nhận dữ liệu/role A ở B |
| MS-T06 | Client tự khai `tenantId=B`, `approved=true` | Backend không dùng field tự khai làm thẩm quyền |
| MS-T07 | GraphQL chọn thêm `riskScore` | Field-level authorization ngăn truy xuất trái quyền |
| MS-T08 | RPC/protobuf thêm trường nhạy cảm optional | Schema review/test bắt thay đổi mở dữ liệu |
| MS-T09 | Service gửi event có full customer entity | Contract/schema validation từ chối hoặc chặn release |
| MS-T10 | Broker subscriber không thuộc nhóm được cấp | Không consume topic hoặc history trái ACL |
| MS-T11 | Producer queue không đáng tin gửi job giả | Worker không xử lý dựa trên claim `approved` |
| MS-T12 | Event redelivery và consumer retry | Không phát tán dữ liệu thừa/side effect trùng |
| MS-T13 | Message lỗi vào DLQ | DLQ giữ đúng dữ liệu tối thiểu, ACL/retention phù hợp |
| MS-T14 | Event archive replay lịch sử | Consumer mới không tự có quyền xem data vượt policy |
| MS-T15 | Notification provider trả lỗi | Log không chứa raw order/profile/credential |
| MS-T16 | Exception chứa SQL params/tokens | Error sink không nhận secret/PII không cần |
| MS-T17 | Trace propagation nhiều hop | Baggage không mang access token/PII |
| MS-T18 | Cache có cùng ID ở tenant A/B | Không trả nhầm projection hoặc quyền |
| MS-T19 | Cache policy stale sau thu hồi | Theo TTL/revocation contract, không dùng sai quyền |
| MS-T20 | Mất cache hoặc policy service | Không fallback `SELECT *`/full entity |
| MS-T21 | Search được index tài liệu có private notes | Search API không tiết lộ notes, snippets hoặc count trái quyền |
| MS-T22 | Analytics chỉ cần trạng thái giao hàng | Không ingest raw address/contact/payment fields |
| MS-T23 | Tổng hợp nhóm nhỏ/differencing | Policy output từ chối nếu dữ liệu có thể bị suy ra ngoài ngưỡng |
| MS-T24 | AI prompt/retrieval của user A | Không kéo tài liệu tenant B hoặc field dư |
| MS-T25 | Tool AI gọi data API vượt phạm vi | Backend không cho truy cập chỉ vì tool có quyền |
| MS-T26 | Signed URL xuất hiện trong queue/log | Contract/scan phát hiện và không phân phối capability |
| MS-T27 | Object link hết hạn hoặc thuộc tenant khác | Không tải nếu thiếu capability/quyền hợp lệ |
| MS-T28 | File export chỉ yêu cầu ID và status | Không chứa trường nhạy cảm ngoài allowlist |
| MS-T29 | Worker role bị chiếm thử đọc raw customer DB | Effective grants chặn ngoài nhiệm vụ |
| MS-T30 | Runtime role thử list/đọc object tenant khác | IAM/bucket policy hạn chế scope |
| MS-T31 | Worker xử lý A ngay sau B | Không còn customer/context/file tạm B trong job A |
| MS-T32 | Tenant offboard | Cache/index/DLQ/projections tuân thủ lifecycle/retention |
| MS-T33 | Recipient thay đổi giữa event và xử lý | Đúng snapshot/authority theo hợp đồng, không gửi sai người |
| MS-T34 | Data owner timeout trong mô hình ID/pull | Consumer hold/retry có giới hạn, không nâng quyền hoặc gửi sai dữ liệu |
| MS-T35 | A gây fan-out cao qua nhiều pull requests | Rate/resource budgets giữ SLO đã thiết kế cho B |
| MS-T36 | Pipeline thay event schema không qua review | CI gate phát hiện trường mới không được phép |
| MS-T37 | Một luồng thanh toán/giao hàng hợp lệ | Đủ dữ liệu cần cho nghiệp vụ, không lỗi do cắt nhầm |
| MS-T38 | API response/status lỗi sau ghi side effect | Audit/test phát hiện file/job/email đã tạo trước từ chối |
| MS-T39 | Backup hoặc debug snapshot ở môi trường khác | Không chuyển dữ liệu production nhạy cảm trái policy |
| MS-T40 | Lịch sử event chứa dữ liệu cũ trước migration | Quyền và retention bảo vệ bản sao cũ như dữ liệu nhạy cảm |

### Ma trận ghép test với bất biến

| Bất biến | Test chủ lực | Lớp cần quan sát |
| --- | --- | --- |
| MS-01 — Payload theo mục đích | T01–T03, T07–T09, T36 | Serializer, schema registry, API response |
| MS-02 — Không phát secret | T15–T17, T26, T28 | Log/trace/queue/file bytes |
| MS-03 — Scope đúng tenant | T04–T06, T18, T24, T27 | API PEP, data owner, cache, storage |
| MS-04 — Least privilege | T10, T29, T30 | Broker ACL, DB grants, IAM |
| MS-05 — Phụ bản không lộ | T13–T16, T21–T22, T39–T40 | DLQ, observability, index, warehouse |
| MS-06 — Dữ liệu dẫn xuất | T21–T25 | Search/analytics/AI/output policy |
| MS-07 — Lifecycle | T14, T19, T31–T33, T40 | Archive, cache, projections, worker |
| MS-08 — Fail secure | T11, T20, T34, T38 | Policy, data pull, side effects |
| MS-09 — Claim không phải quyền | T05–T06, T11, T25 | Identity, event/job, tool API |
| MS-10 — Audit có kiểm soát | T15–T17, T36–T39 | Logs, errors, change control |

**Bằng chứng PASS phải đến từ payload thực trên wire, dữ liệu trong store và quyền thực tế.** Unit test chỉ assert object TypeScript nhỏ chưa đủ nếu serializer gửi object lớn, instrumentation log mọi thứ hoặc credential cho phép bypass. Tương tự, endpoint trả `403` không đủ nếu DLQ, email hoặc file đã lộ dữ liệu.

## 23. Ví dụ kiểm thử tích hợp và property-based

### 23.1. Test không thêm trường nhạy cảm khi ORM mở rộng

```ts
// Pseudocode: event factory, producer và broker test fixture là giả định.
test("Order event không tự nhận field mới của ORM", async () => {
  const order = await fixtures.orderWithSensitiveFields({
    tenantId: "A",
    customerIdentityDocument: "SECRET_DOC_A",
    paymentInternalToken: "SECRET_TOKEN_A"
  });

  await orderEvents.emitShipmentStatus(order.id, "DISPATCHED");
  const message = await brokerTest.lastMessage("shipment-status");
  const payload = JSON.parse(message.body);

  expect(Object.keys(payload).sort()).toEqual([
    "eventId", "eventType", "eventVersion", "newStatus",
    "occurredAt", "shipmentId", "tenantRef"
  ].sort());
  expect(JSON.stringify(payload)).not.toContain("SECRET_DOC_A");
  expect(JSON.stringify(payload)).not.toContain("SECRET_TOKEN_A");
});
```

Việc so sánh **toàn bộ key set** giúp phát hiện field mới, không chỉ kiểm tra hai trường đã biết. Cần chạy kiểm thử trên **serializer thực**, không chỉ đối tượng đã type-check trước khi qua middleware.

### 23.2. Test từ chối dữ liệu ngoài purpose/tenant

```ts
test("Notification không được lấy dữ liệu tenant khác", async () => {
  const serviceA = await fixtures.workloadIdentity({
    service: "notification",
    allowedTenant: "A"
  });
  const shipmentB = await fixtures.shipment({ tenantId: "B" });

  const res = await recipientApi.forShipment({
    caller: serviceA,
    shipmentId: shipmentB.id,
    purpose: "shipment.notification"
  });

  expect(res.kind).not.toBe("PERMIT");
  expect(JSON.stringify(res)).not.toContain(shipmentB.privateMarker);
});
```

### 23.3. Test log/DLQ không nhận dữ liệu ngoài contract

```ts
test("Lỗi notification không sao chép raw payment data", async () => {
  const order = await fixtures.orderWithSensitiveFields({
    tenantId: "A",
    paymentInternalToken: "CANARY_PRIVATE_TOKEN",
    supportNotes: "CANARY_PRIVATE_NOTES"
  });
  notificationProvider.stubFailure("TEMPORARY_UNAVAILABLE");

  await notification.handleShipmentStatus(order.shipmentId);

  const logs = await logSinkTest.entriesForShipment(order.shipmentId);
  const dlq = await brokerTest.deadLettersFor(order.shipmentId);
  const combined = JSON.stringify({ logs, dlq });
  expect(combined).not.toContain("CANARY_PRIVATE_TOKEN");
  expect(combined).not.toContain("CANARY_PRIVATE_NOTES");
  expect(logs).toContainEqual(expect.objectContaining({
    errorCode: "TEMPORARY_UNAVAILABLE"
  }));
});
```

**Không gửi token canary có dạng credential thật tới log không kiểm soát**; test dùng dữ liệu giả. Việc quét chuỗi cố định chỉ là một lớp kiểm tra; trường có thể bị encode, cắt hoặc chuyển sang binary. Nên kết hợp schema allowlist, log sink inspection và review instrumentation.

### 23.4. Property-based test cho field exposure

```ts
// Pseudocode, syntax phụ thuộc thư viện property-based thực tế.
property("notification projection không có các field bị cấm", {
  profile: generators.customerProfileWithArbitraryExtras()
}, ({ profile }) => {
  const payload = notificationProjection(profile);
  const allowed = new Set([
    "recipientId", "channel", "deliveryAddress", "locale"
  ]);
  for (const key of Object.keys(payload)) {
    assert(allowed.has(key));
  }
  assert(!("paymentToken" in payload));
  assert(!("supportNotes" in payload));
});
```

Đây là oracle hữu ích cho **field-level output**, nhưng vẫn cần kiểm tra **giá trị của field được phép**. Ví dụ `deliveryAddress` có thể là email của người khác hoặc chứa dữ liệu quá nhạy cảm so với mục đích nếu recipient mapping sai. Một property test tốt kết hợp allowlist với tenant/actor/resource và kiểm tra side effect.

### 23.5. Kiểm thử sự cố ID/pull

```ts
test("Data API lỗi không làm consumer gửi tới địa chỉ đoán từ cache", async () => {
  const evt = await fixtures.shipmentEvent({ tenantId: "A" });
  contactApi.stubTimeout();
  const before = await providerTest.sentCount();

  const result = await notifications.process(evt);

  expect(result.kind).toMatch(/HOLD|RETRY|UNAVAILABLE/);
  expect(await providerTest.sentCount()).toBe(before);
  expect(await jobStore.lastResult(evt.eventId)).not.toBe("SENT");
});
```

Một lần nữa, **không có side effect** là điều kiện quan trọng. Nếu consumer thiếu địa chỉ nhưng tự lấy `lastKnownEmail` của người khác hoặc gán recipient mặc định, đó là lỗi fail secure dù payload ban đầu rất nhỏ.

## 24. Architecture Decision Record: Giảm dữ liệu sự kiện nhưng giữ tính đúng của workflow

> **Tên quyết định:** Thay event full-order bằng projection theo mục đích và scoped data access.
>
> **Bối cảnh:** `OrderService` hiện gửi toàn bộ `OrderEntity`, `CustomerEntity` và `PaymentEntity` vào event broker. Shipping, Notification, Analytics và Fraud đều có quyền đọc topic dù chỉ cần những field khác nhau. DLQ và data lake lưu event thô; schema mới làm lộ field mới không qua review. Dữ liệu giao hàng, thanh toán và chính sách retention có yêu cầu khác nhau.
>
> **Mục tiêu:** Giảm bản sao thông tin nhạy cảm và phạm vi consumer có thể đọc; giữ authorization, độ đúng trạng thái và khả năng xử lý lỗi; không tăng coupling hoặc latency tới mức không chấp nhận.
>
> **Phương án A — Giữ full entity event, yêu cầu consumer tự lọc:** đơn giản cho producer nhưng phát quá nhiều dữ liệu và không kiểm soát được bản sao trong broker, DLQ, log và warehouse.
>
> **Phương án B — Event tối thiểu theo use case, consumer pull field được phép từ data owner:** hạn chế field trên broker và tập trung PEP ở data owner; tăng phụ thuộc khi xử lý và cần quản lý phiên bản/snapshot.
>
> **Phương án C — Nhiều projection/snapshot tối thiểu cho từng consumer group:** giảm runtime pull và giữ sự kiện lịch sử chính xác; tăng số schema, bản copy có chủ đích và chi phí sync/retention.
>
> **Quyết định minh họa:** kết hợp B và C. Các sự kiện trạng thái được gửi dưới dạng ID/status/version; Shipping có snapshot địa chỉ tối thiểu ở vùng có quyền phù hợp cho giao hàng; Notification pull recipient theo purpose ở thời điểm xử lý; Analytics chỉ nhận projection/tổng hợp được review. Không chuyển payment token hoặc raw support notes qua event broker.
>
> **Điều kiện bắt buộc:** nguồn dữ liệu kiểm tra tenant/action/purpose; producer và consumer có ACL scope; field projection được kiểm chứng bằng serializer thực; DLQ/log có retention/ACL; quyền DB/storage/IAM bị hạn chế; lỗi data owner không fallback sang profile toàn cục.
>
> **Bằng chứng trước phát hành:** các test MS-T01–MS-T40 có liên quan; schema diff và wire-level contract tests; test token/PII leakage trong log/DLQ, cross-tenant API, worker credential/DB grants; test idempotency và sự cố source timeout; đo latency, fan-out, queue depth và correctness end-to-end.
>
> **Đánh đổi:** thêm API lookup và caching scope, có thể cần snapshot version cho một số nghiệp vụ; phải nâng cấp consumer cũ, kiểm soát event archive lịch sử và quản lý vòng đời read model.
>
> **Rủi ro còn lại:** shared broker/control plane/CI-CD, data API bị chiếm, quyền support rộng hoặc bên thứ ba được cấp dữ liệu có thể gây ảnh hưởng. Tổng hợp và pseudonymized identifiers vẫn có thể tiết lộ thông tin tùy hoàn cảnh.
>
> **Điều kiện review lại:** thêm data consumer/vendor, trường nhạy cảm vào entity, đổi schema/job, thêm AI analytics, chuyển tenant hoặc thay nguồn identity/policy; SLA hoặc cost của ID/pull vượt ngưỡng; sự cố cho thấy bản sao không được quản lý.

**Điểm cốt lõi của ADR:** không chọn “ID only” như một quy tắc tuyệt đối. Có nhiệm vụ cần dữ liệu đủ tại thời điểm phát event để bảo toàn tính đúng; phần đó phải được **giới hạn theo đúng consumer, quyền và vòng đời**, chứ không trở thành full model chung.

## 25. Bài tập thực hành: audit dữ liệu chia sẻ trong một nền tảng đặt lịch

**Bối cảnh:** một SaaS quản lý đặt lịch khám và dịch vụ hỗ trợ có các component `Appointment`, `Billing`, `Reminder`, `Analytics`, `Search`, `Support` và `AI Assistant`. Dữ liệu có mức nhạy cảm khác nhau, gồm lịch hẹn, liên hệ, ghi chú và thông tin thanh toán. Hệ thống hiện tại:

1. `AppointmentService` phát event `AppointmentUpdated` là toàn bộ object, gồm `patientName`, `phone`, `address`, `visitReason`, `internalNotes`, `paymentReference`, `privateFlags`.
2. `ReminderService` chỉ cần thời gian/kênh nhắc nhưng vẫn lưu full event vào Redis 24 giờ.
3. `BillingService` lưu raw event và dùng `paymentReference` để gọi API thanh toán; broker ACL cho mọi subscriber đọc.
4. `AnalyticsService` chỉ cần thống kê số lịch hẹn theo khu vực/tháng nhưng ingest full event vào warehouse.
5. `SearchService` index mọi field, kể cả `internalNotes`; frontend chỉ hiện mã và ngày.
6. `AI Assistant` được phép truy vấn kho dữ liệu chung, log prompt/response vào debug sink rộng quyền.
7. `ReminderService` giữ bearer JWT của người dùng trong job để gọi lại `AppointmentService`.
8. DLQ giữ nguyên message mãi mãi; kỹ sư hỗ trợ được đọc payload thông qua dashboard.
9. Export có thể dùng presigned URL dài hạn và ghi URL đó vào audit log.
10. User tenant A có thể đoán `appointmentId` của B, còn một số read API chỉ kiểm tra token hợp lệ.
11. Khi `AppointmentService` lỗi, Reminder fallback sang địa chỉ cache của request gần nhất.
12. Người dùng được xóa khỏi tenant nhưng các bản sao trong cache/warehouse/search vẫn được đọc như trước.

### Nhiệm vụ 1 — Data-flow inventory

Lập bảng với các cột: `source`, `recipient`, `purpose`, `allowed fields`, `classification`, `tenant scope`, `retention`, `access enforcement` và `owner`. Đánh dấu ít nhất **tám trường hoặc nơi lưu đang vượt mức cần biết**.

### Nhiệm vụ 2 — Thiết kế các hợp đồng tối thiểu

Thiết kế tối thiểu bốn contract:

- Event thông báo thay đổi lịch hẹn, không chứa ghi chú nhạy cảm.
- Projection để Reminder lấy recipient/contact trong đúng tenant và mục đích.
- Kết quả cho Billing với payment reference có scope và các dữ kiện thật sự cần.
- Analytics projection có cấp vùng/thời gian phù hợp và lưu ý rủi ro nhóm nhỏ.

Giải thích lựa chọn **push snapshot hay pull ID**, trade-off availability và hành vi khi dữ liệu thay đổi trước lúc Reminder gửi thông báo.

### Nhiệm vụ 3 — Kiểm soát quyền và dữ liệu dẫn xuất

Nêu cách:

1. Chặn user A đọc appointment B qua ID.
2. Không lưu user bearer token trong queue; dùng workload identity và delegation có scope nếu cần.
3. Giới hạn `SearchService` index và truy vấn theo quyền, kể cả count/snippet.
4. Hạn chế dữ liệu trong prompt/tool/output/log của AI Assistant.
5. Giới hạn ACL, retention và quyền xem DLQ, data warehouse và backup.
6. Bảo vệ presigned URL như một capability, hạn chế việc log/phát tán URL.
7. Đối chiếu retention của những bản sao sau khi user rời tenant hoặc dữ liệu bị xóa.

### Nhiệm vụ 4 — Test plan

Viết tối thiểu **12 negative tests** (field leak, event update thêm field, tenant A/B, role, cache collision, DLQ leak, log token, search notes, AI tool, signed URL, fallback sai địa chỉ, quyền runtime) và **ba positive tests** (reminder hợp lệ, billing đúng giao dịch, thống kê hợp lệ). Thêm ít nhất:

- Hai fault tests khi data owner hoặc IdP/PDP không sẵn sàng.
- Hai property-based cases về field allowlist và tenant scoping.
- Một test lifecycle của bản sao sau offboarding.
- Một performance test để chắc ID/pull không tạo fan-out làm giảm SLO.

### Nhiệm vụ 5 — Ghi ADR và các phép đo

So sánh ít nhất ba phương án: full event và consumer tự lọc; event ID-only; projection theo use case cùng scoped pull khi cần. Ghi **owner, bằng chứng kiểm thử, chi phí migration, latency, quyền thực tế, rủi ro còn lại** và chỉ số có thể đo trước/sau.

### Gợi ý tự đối chiếu

Một lời giải đạt yêu cầu không chỉ bỏ `internalNotes` khỏi event mà còn kiểm tra mọi **bản sao, quyền subscribe, query, log, archive và tool**. Reminder không cần biết visit reason để gửi tin chung; Billing cần dữ liệu thanh toán theo giao dịch và không nên dùng bearer JWT của user làm token service; Analytics có thể dùng thống kê/nhãn đã được duyệt thay vì full row; Search phải có index/retrieval authz; AI cần cả input/output/tool boundaries.

Nếu giải pháp dùng `appointmentId` thay mọi payload, cần chứng minh API pull có field/tenant authz, đáp ứng SLO và xử lý dữ liệu thay đổi đúng nghiệp vụ. Nếu giữ snapshot vì cần lịch sử chính xác, snapshot phải có **phạm vi consumer, thời hạn và quyền hạn chế**. Không nên đánh đổi an toàn lấy một cache toàn cục chứa thông tin “gần nhất”.

## 26. Checklist đánh giá minimized sharing giữa các component

1. **Mục đích của mỗi luồng dữ liệu là gì?** Ai là consumer, cần thực hiện action nào và có owner không?
2. **Đã biết trường nào thực sự được dùng chưa?** Có đang gửi `SELECT *`, ORM entity hoặc full object vì tiện?
3. **Có nhãn dữ liệu và phân loại field không?** PII, token, payment, metadata, nhãn tenant, classification, source provenance?
4. **Contract dùng allowlist hay blacklist?** Thêm field ORM có tự làm API/event phát thêm dữ liệu không?
5. **Mỗi consumer có quyền đúng phạm vi không?** Workload identity, service scope, actor, tenant, object, action và purpose?
6. **Gửi payload, ID hay capability có lý do rõ không?** Có cân nhắc consistency, latency, revocation và bearer risk?
7. **Có truyền user bearer token hoặc secret đi nhiều hop không?** Có thể dùng token exchange/delegation hoặc workload identity hẹp?
8. **Có dùng dữ liệu self-declared như quyền không?** `isAdmin`, `approved`, `tenantId`, `signedUrl` có authority phù hợp?
9. **API/GraphQL/RPC có kiểm soát field-level không?** Caller có thể hỏi thêm field nhạy cảm bằng selector/query không?
10. **Broker và DLQ có dữ liệu thừa không?** Topic ACL, producer, replay, retention và debug tools đã review?
11. **Cache có scope và ACL thực không?** Prefix, TTL, quyền Redis, stale permission, cache hit/miss và context giữa request?
12. **Log, trace, error sink có data minimization không?** Token, cookie, URL ký, raw payload, high-cardinality labels có bị ghi?
13. **Analytics/warehouse có cần raw PII không?** Có thể dùng projection/aggregate theo mục đích và policy suy luận?
14. **Search index có field thừa không?** Snippet, facets, count, autocomplete và index backup có quyền phù hợp?
15. **AI/tool có lấy quá nhiều dữ liệu không?** Retrieval authz, prompt, tool parameters/output, logs và provider boundary?
16. **File export/object storage có an toàn không?** Chỉ cột cần thiết, private-by-default, download PEP/capability có scope?
17. **Dữ liệu dẫn xuất có còn nhạy cảm không?** Hash, pseudonymization, embedding, tokenization và aggregate có bị hiểu lầm là public?
18. **Retention và deletion có bao phủ mọi bản copy không?** Cache, DLQ, consumer store, archive, backup, search, vendor?
19. **Có tránh shared mutable state giữa request/job không?** Không lây tenant, recipient, credential hoặc file tạm?
20. **Có permission tests với credential runtime không?** DB role, RLS, IAM, KMS, bucket ACL, broker grants và control plane?
21. **Khi nguồn hoặc policy lỗi có fail secure không?** Không trả full model, dùng recipient cache sai hoặc tạo tác dụng phụ?
22. **Giảm sharing có tăng fan-out hoặc latency quá mức không?** Quota, SLO, availability và sự đúng đắn snapshot đã được đo?
23. **Có negative tests trên bytes thật không?** Payload JSON/protobuf, serializer, log/DLQ, cache, file export và tool context?
24. **Có test trường mới và consumer mới không?** Schema review/CI gate phát hiện widening không có approval?
25. **Có test side effect cuối không?** DB write, job, email, webhook, file public và audit ngay cả khi API trả lỗi?
26. **Có ADR và điều kiện review lại không?** Data consumer/vendor mới, trường nhạy cảm, CI/CD policy, sự cố, thay mức rủi ro hoặc SLO?

## Ghi nhớ

**Giảm dữ liệu chia sẻ giữa component** nghĩa là **mỗi bên chỉ nhận và lưu những thông tin cần để thực hiện nhiệm vụ đã được cho phép**, với đúng quyền, mục đích và vòng đời. Đừng truyền nguyên domain entity khi chỉ cần một trạng thái, đừng đưa bearer token vào queue khi có cơ chế ủy quyền hẹp, và đừng coi ID, hash, embedding hay signed URL mặc nhiên là vô hại. Xem API, event, cache, DLQ, log, search, analytics, AI, backup và file export đều là **những đường chia sẻ dữ liệu thực**. Dùng **field allowlist, projection theo use case, verified tenant context, least privilege, retention, fail secure và kiểm thử quyền hiệu dụng**; cân bằng mức giảm bản sao với consistency, latency và khả năng vận hành. Mục tiêu không chỉ là payload ngắn hơn, mà là **ít nơi có thể đọc hoặc lạm dụng thông tin nhạy cảm hơn**, được chứng minh bằng hợp đồng và kiểm thử kiến trúc.
