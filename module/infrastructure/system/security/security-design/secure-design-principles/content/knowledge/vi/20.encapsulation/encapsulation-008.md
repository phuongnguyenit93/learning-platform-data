# Giảm side effect của API

Một ứng dụng quản lý tài liệu cung cấp endpoint `POST /documents/{id}/share`. Ban đầu, người dùng chỉ định người nhận và quyền được chia sẻ. Nhưng khi thực hiện, endpoint còn âm thầm tạo bản sao tài liệu, gửi email chứa đường tải, cập nhật chỉ mục tìm kiếm, ghi file vào bucket dùng chung và phát sự kiện mà một worker khác có thể xử lý lại.

Một yêu cầu chia sẻ bị từ chối vì người dùng không có quyền; tuy vậy email đã được gửi trước khi hệ thống kiểm tra authorization. Trong một trường hợp khác, request timeout sau khi đã tạo grant và gửi email. Client thử lại, khiến người nhận nhận hai thông báo và một worker tạo thêm bản sao không mong muốn.

Vấn đề cốt lõi không nằm ở chỗ API có tác dụng phụ: **nhiều API nghiệp vụ bắt buộc phải thay đổi trạng thái hoặc kích hoạt tác vụ**. Vấn đề là **tác dụng phụ quá rộng, bị che giấu, xảy ra sai thứ tự, khó kiểm soát và không có ranh giới rõ**.

Trong chương **Encapsulation**, bài **“Giảm side effect của API”** bàn về cách đóng gói trạng thái và khả năng gây tác động vào những operation có hợp đồng rõ ràng. Đây là một phần của học phần *Secure Design Principles*: áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai.

> **Nguyên tắc xuyên suốt:** mỗi API chỉ tạo **những side effect cần thiết, đã được cấp quyền và được công bố trong hợp đồng**; không để một request nhỏ âm thầm kích hoạt khả năng rộng hơn quyền hoặc kỳ vọng của caller.

## 1. Side effect là gì, và vì sao cần giảm?

**Side effect (tác dụng phụ)** là thay đổi hoặc tương tác có thể quan sát ngoài giá trị trả về trực tiếp của một phép tính. Tùy ngữ cảnh, tác dụng phụ bao gồm:

- Ghi, xóa hoặc thay đổi bản ghi database.
- Gửi email, SMS, push notification hoặc webhook.
- Publish message vào queue hoặc event bus.
- Gọi cổng thanh toán, gửi lệnh hoàn tiền, tạo tài nguyên ở đối tác.
- Ghi/xóa file, object storage, cache hoặc chỉ mục tìm kiếm.
- Cấp token, thay IAM policy hoặc lưu secret.
- Ghi audit log, tạo metric hoặc phát trace chứa thông tin.
- Đọc thời gian, gọi mạng hoặc phụ thuộc trạng thái bên ngoài; những tương tác này làm kết quả không còn thuần túy trong một số mô hình lập trình.

Ở đây, ta ưu tiên **side effect có hệ quả bảo mật hoặc nghiệp vụ**: thay đổi quyền/dữ liệu, chuyển thông tin ra ngoài, tạo tác vụ mới, làm cạn tài nguyên hoặc ảnh hưởng đến chủ thể khác.

### “Giảm” không đồng nghĩa “loại bỏ mọi tác dụng phụ”

Một endpoint `approveInvoice` phải đánh dấu hóa đơn đã được phê duyệt; một endpoint `requestPayment` phải yêu cầu hệ thống thanh toán xử lý. Nếu loại bỏ toàn bộ tác dụng phụ, chức năng không còn đạt mục tiêu.

Mục tiêu đúng hơn là:

1. **Thu hẹp phạm vi:** chỉ tác động đúng object, tenant, quyền và hệ thống cần thiết.
2. **Làm rõ ý định:** tên operation, request, response và tài liệu cho biết điều gì có thể xảy ra.
3. **Kiểm soát thời điểm:** kiểm tra quyền và bất biến **trước** side effect; ràng buộc trạng thái khi commit.
4. **Giảm số đường thực hiện:** không có nhiều caller ngầm dùng chung credential hoặc raw operation để gây cùng tác dụng.
5. **Có thể kiểm chứng:** khi request bị từ chối hoặc thất bại, biết chính xác điều gì đã xảy ra và điều gì chưa.
6. **Chịu được retry:** không nhân đôi thanh toán, quyền truy cập hoặc thông báo ngoài ý muốn.

### Side effect mong muốn, phụ trợ và ngoài hợp đồng

| Loại | Ví dụ với `shareDocument` | Cách xử lý |
| --- | --- | --- |
| **Chính yếu** | Tạo một grant đọc tài liệu cho recipient được phép | Phải kiểm tra quyền và trạng thái, cập nhật nhất quán |
| **Phụ trợ có chủ đích** | Phát sự kiện `DocumentShared`, gửi thông báo | Ghi rõ trong hợp đồng; bảo đảm chỉ phát sau khi nghiệp vụ hợp lệ |
| **Vận hành** | Audit, metric, trace | Giới hạn dữ liệu nhạy cảm; chính sách lỗi riêng |
| **Ngoài phạm vi** | Tự bật public bucket, chia sẻ cả thư mục cha, cấp role admin | Không cho phép; xem là lỗi kiến trúc/bảo mật |
| **Không xác định** | Timeout ngay sau khi gửi lệnh tới đối tác | Có trạng thái chưa rõ và cơ chế đối soát, không mặc định thất bại/thành công |

Side effect phụ trợ không phải lúc nào cũng “không quan trọng”. Với các thao tác nhạy cảm, **audit bắt buộc** có thể là một điều kiện nghiệp vụ hoặc kiểm soát tuân thủ, trong khi gửi email có thể được xử lý bất đồng bộ. Cần phân loại bằng chính sách thay vì mặc định tất cả side effect phụ đều có thể bỏ qua.

## 2. Encapsulation giúp gì cho bảo mật?

**Encapsulation (đóng gói)** là cách che giấu trạng thái và chi tiết thực thi phía sau **giao diện có hợp đồng xác định**. Caller không tự ý sửa những trường hoặc kích hoạt những khả năng mà module sở hữu.

Về bảo mật, đóng gói đúng giúp:

- Không expose `rawDb.updateAny`, `storage.deleteAnyKey` hoặc `provider.refundAny` cho request handler bình thường.
- Tập trung kiểm soát **actor + action + resource + context** ở operation có thẩm quyền.
- Bảo vệ bất biến: chẳng hạn hóa đơn đã FINALIZED không thể bị sửa amount bằng một đường khác.
- Giới hạn số dependency và secret mà module cần sử dụng.
- Để kiểm thử chứng minh **có hay không có side effect** với từng input và quyết định quyền.

Ví dụ hai phương thức:

```ts
// API quá rộng: caller điều khiển cả trạng thái lẫn side effect.
updateDocument(id, fields, {
  sendEmail: true,
  makePublic: true,
  skipAuthorization: true,
  reindexAll: true
});

// API có mục đích rõ: operation tự xác minh điều kiện.
shareDocument(actor, documentId, recipientId, "document.read");
```

Hàm thứ hai **chỉ an toàn khi được hiện thực đúng**. Tên phương thức không phải ranh giới bảo mật. Để đóng gói thật sự có hiệu lực, cần kết hợp quyền ở module, IAM/DB/storage, chính sách runtime và kiểm thử các đường bypass.

### Một sơ đồ trách nhiệm

```mermaid
flowchart TD
    C[Client / Caller] --> E[API Entry Point]
    E --> U[Secure Use Case: kiểm tra quyền + bất biến]
    U --> D[Domain: quyết định trạng thái mới]
    U --> T[Transaction boundary]
    T --> DB[(Database)]
    T --> O[(Outbox)]
    O --> Q[Publisher / Queue]
    Q --> W[Worker có identity riêng]
    W --> EXT[Email / Partner / Storage]
    C -. Không được gọi thẳng .-> DB
    E -. Không nên dùng trực tiếp .-> EXT
```

Sơ đồ không có nghĩa mọi yêu cầu đều cần queue hay outbox. Nó minh họa **side effect được gom vào điểm thực thi có thẩm quyền**, rồi được chuyển sang bước phụ trợ với hợp đồng riêng khi cần.

## 3. API contract phải mô tả side effect, không chỉ response

Nhiều tài liệu API chỉ ghi request JSON và response `200 OK`. Với operation có tác dụng phụ, như vậy chưa đủ để người dùng và đội vận hành biết hành vi thực tế.

Một hợp đồng an toàn cần làm rõ:

| Thành phần | Câu hỏi |
| --- | --- |
| **Intent** | Caller đang yêu cầu thay đổi nào? |
| **Actor và quyền** | Ai được phép làm, trên object/tenant nào? |
| **Preconditions** | Resource phải có trạng thái/phiên bản/phê duyệt nào? |
| **Primary effect** | Dữ liệu nào được tạo/sửa/xóa nếu thành công? |
| **Secondary effect** | Sự kiện, thông báo, index, callback nào có thể được kích hoạt? |
| **Atomicity** | Phần nào cùng transaction, phần nào eventual consistency? |
| **Retry semantics** | Nếu client gọi lại, có tạo thêm grant/payment/file không? |
| **Failure semantics** | Lỗi nghĩa là không làm gì, làm một phần hay kết quả chưa rõ? |
| **Audit** | Cần ghi ai, action, resource và outcome nào? |
| **Limits** | Quota, kích thước, số recipient, thời hạn, phạm vi dữ liệu? |

### Hợp đồng tham khảo: chia sẻ tài liệu

```text
Operation: shareDocument(actor, documentId, recipientId, permission)

Preconditions:
  - actor đã được xác thực
  - actor có document.share trên documentId
  - recipient thuộc phạm vi cho phép
  - document ACTIVE và policy cho phép chia sẻ
  - permission nằm trong tập quyền actor có thể cấp

Primary effect nếu thành công:
  - đúng một share grant có ý nghĩa nghiệp vụ được ghi
  - audit/outbox được ghi nhất quán với grant

Secondary effect:
  - worker có thể gửi notification sau khi commit
  - hệ thống tìm kiếm/cached view có thể cập nhật sau

Khi từ chối:
  - không tạo grant, không gửi notification chứa dữ liệu
  - không tạo signed URL hay public object

Khi chưa rõ kết quả:
  - caller nhận operationId, có thể tra trạng thái
  - retry dùng idempotency key/hợp đồng đã định
```

**Không hứa “không có bất kỳ side effect nào khi lỗi”** nếu một hệ thống bên ngoài đã có thể nhận lệnh trước timeout. Phải nói chính xác trạng thái nào được bảo đảm và cơ chế nào giúp đối soát phần chưa rõ.

## 4. HTTP safe và idempotent: hiểu đúng ngữ nghĩa

Khi thiết kế API HTTP, cần phân biệt **safe method** và **idempotent method**.

- **Safe:** phương thức được định nghĩa mang tính chỉ đọc theo ngữ nghĩa mà client yêu cầu, như `GET` và `HEAD`. Server vẫn có thể ghi log, metric hoặc những hệ quả phụ không do client yêu cầu; nhưng không nên dùng `GET` để đổi trạng thái nghiệp vụ, gửi tiền hoặc xóa dữ liệu.
- **Idempotent:** thực hiện nhiều request giống nhau có **tác dụng dự định lên server** tương đương thực hiện một lần. HTTP định nghĩa các phương thức như `GET`, `PUT`, `DELETE` là idempotent theo ngữ nghĩa phương thức; điều này **không đồng nghĩa** mọi implementation đều an toàn, không có log bổ sung, hoặc không cần quản lý retry.
- **POST** không mặc định idempotent; ứng dụng có thể thiết kế idempotency key hoặc định danh operation để retry an toàn.

| Method | Ngữ nghĩa nên thiết kế | Nguy cơ cần chú ý |
| --- | --- | --- |
| `GET /documents/123` | Đọc tài nguyên có quyền, không yêu cầu mutation | Không âm thầm cấp grant hay tạo export có chi phí lớn |
| `POST /shares` | Tạo share có chủ đích | Request lặp có tạo grant/thông báo trùng không? |
| `PUT /settings/123` | Thay representation mục tiêu theo contract | Không dùng request thay thế để cộng số dư hoặc gửi tiền lặp |
| `PATCH /orders/123` | Thay đổi một phần có kiểm soát | Patch không nhất thiết idempotent; kiểm tra version/field |
| `DELETE /shares/123` | Gỡ quyền được phép | Resource state có thể idempotent; tránh side effect phụ không giới hạn |

### Anti-pattern: mutation trong GET

```ts
// SAI: GET vừa đọc vừa gửi một lệnh thanh toán mới.
app.get("/orders/:id/receipt", async (req, res) => {
  await payments.capture(req.params.id);
  const receipt = await receipts.load(req.params.id);
  res.json(receipt);
});
```

Crawler, browser prefetch, retry hoặc cache có thể kích hoạt endpoint GET ngoài dự định của user, dẫn tới thu tiền lặp. Nên có **operation có chủ đích** để capture, kiểm tra quyền và sử dụng idempotency; endpoint đọc receipt chỉ đọc.

### Quan sát không phải lý do làm mờ hợp đồng

Một GET ghi metric hoặc audit access không nhất thiết vi phạm tinh thần safe HTTP. Nhưng nếu audit log chứa toàn bộ body hoặc kích hoạt workflow quản trị, đó lại là vấn đề side effect và rò dữ liệu cần xem xét.

## 5. Một đường đi có kiểm soát: validate → authorize → decide → commit → publish

Một thứ tự khuyến nghị với mutation nhạy cảm:

1. **Xác thực nguồn** của request và parse input giới hạn.
2. **Lấy resource từ nguồn đáng tin**, xác định actor và tenant thực.
3. **Kiểm tra quyền theo object/action** và quy tắc nghiệp vụ.
4. **Tính toán trạng thái mới** mà chưa gây tác dụng phụ bên ngoài.
5. **Commit transaction** gắn điều kiện trạng thái/version; lưu audit/outbox khi cần.
6. **Kích hoạt side effect bên ngoài** theo cơ chế có trạng thái và idempotency.
7. Trả **kết quả hoặc operationId** đúng với những gì đã được cam kết.

```mermaid
flowchart TD
    R[Request] --> V{Schema và identity hợp lệ?}
    V -->|Không| X[Từ chối, không mutation]
    V -->|Có| L[Đọc resource/context đáng tin]
    L --> A{Authorization + domain invariant}
    A -->|DENY / INDETERMINATE| X
    A -->|ALLOW| N[Tính state transition]
    N --> T{Conditional commit}
    T -->|Conflict / lỗi| F[Không tuyên bố thành công]
    T -->|Commit thành công| O[Outbox / operation state]
    O --> W[Worker: side effect phụ có kiểm soát]
    W --> S[Hoàn tất hoặc đối soát]
```

Đây là **sơ đồ tham khảo**, không phải thứ tự duy nhất. Có hệ thống phải liên hệ đối tác trước khi commit một trạng thái cuối; khi đó cần **bản ghi intent/attempt bền vững và trạng thái chưa rõ**, không được giả vờ database transaction bao trùm cả API ngoài.

## 6. Ví dụ xuyên suốt: hạn chế tác dụng phụ của API chia sẻ tài liệu

Hệ thống nhiều tenant có:

- User A thuộc tenant A và được phép chia sẻ tài liệu D1.
- User B thuộc tenant A là recipient hợp lệ.
- User C thuộc tenant B không được nhận D1 nếu không có một grant cross-tenant được policy cho phép.
- Metadata document chứa owner, tenant, classification và version.
- Storage là private; notification chỉ gửi thông tin tối thiểu.

### Bất biến bắt buộc

**I1 — Quyền:** chỉ actor có `document.share` trên D1 mới tạo được share grant.

**I2 — Phạm vi:** grant chỉ cấp permission được policy cho phép, đúng document và recipient.

**I3 — Trạng thái:** document `RESTRICTED` hoặc `DELETED` không được chia sẻ qua use case này.

**I4 — Tính nhất quán:** grant/audit/outbox được ghi theo contract; lỗi trước commit không để lại grant trái quyền.

**I5 — Tác dụng phụ phụ trợ:** notification không chứa bản đầy đủ của document, không được gửi cho recipient chưa được xác minh.

**I6 — Lặp:** retry cùng yêu cầu không tạo grant hoặc thông báo không mong muốn nhiều lần.

**I7 — Đầu ra:** không có public URL hay quyền storage mới được tạo nếu policy chưa cho phép.

### API kém đóng gói

```ts
// CỐ TÌNH KHÔNG AN TOÀN: side effect diễn ra trước authorization.
app.post("/documents/:id/share", requireLogin, async (req, res) => {
  await email.send(req.body.recipientEmail, {
    subject: "Shared document",
    attachment: await storage.getObject(req.body.storageKey)
  });

  const doc = await documents.findById(req.params.id);
  if (!await policy.canShare(req.user, doc)) {
    return res.sendStatus(403);
  }

  await grants.insert({
    documentId: doc.id,
    recipientId: req.body.recipientId,
    permission: req.body.permission
  });
  await searchIndex.rebuildAll();
  return res.sendStatus(201);
});
```

Các lỗi:

- Email và nội dung file đã rời hệ thống **trước khi kiểm tra quyền**.
- `storageKey` và email recipient tự khai; không ràng buộc đúng document.
- Ghi grant không kiểm tra trạng thái/permission/tenant ở thời điểm commit.
- `rebuildAll` có phạm vi rộng hơn nhiều so với một thao tác chia sẻ.
- Nếu gửi email thành công nhưng insert grant thất bại, hệ thống không có hợp đồng consistency.
- Nếu retry, email có thể được gửi lại nhiều lần.
- Phần lớn lỗi không thể sửa bằng cách chuyển `if(canShare)` lên một vài dòng; cần tổ chức lại **ranh giới tác dụng phụ**.

## 7. Tách phần tính toán thuần và phần thực thi side effect

Một cách giảm side effect ngoài ý muốn là tách:

- **Functional core:** tính quyết định và trạng thái mới từ input đáng tin, không gọi mạng/DB/clock trực tiếp trong bước tính toán.
- **Imperative shell:** xác thực, đọc dữ liệu, chạy transaction, publish event, gọi đối tác, ghi metric theo hợp đồng.

Đây là **mẫu thiết kế**, không bắt buộc mọi dự án viết theo functional programming. Tác dụng bảo mật của nó là giúp review **quy tắc quyết định** mà không bị những hành vi I/O ẩn làm rối.

### Domain function ít side effect

```ts
type SharePermission = "document.read";

type Document = {
  id: string;
  tenantId: string;
  version: number;
  state: "ACTIVE" | "DELETED";
  classification: "INTERNAL" | "RESTRICTED";
};

type ShareCommand = {
  recipientId: string;
  permission: SharePermission;
  expiresAt: Date | null;
};

type SharePlan = {
  documentId: string;
  documentVersion: number;
  recipientId: string;
  permission: SharePermission;
  expiresAt: Date | null;
  eventType: "DocumentShared";
};

function planShare(
  doc: Document,
  input: ShareCommand,
  now: Date
): SharePlan {
  if (doc.state !== "ACTIVE") throw new DomainError("NOT_ACTIVE");
  if (doc.classification === "RESTRICTED") {
    throw new DomainError("NOT_SHAREABLE");
  }
  if (input.expiresAt && input.expiresAt <= now) {
    throw new DomainError("INVALID_EXPIRY");
  }

  return {
    documentId: doc.id,
    documentVersion: doc.version,
    recipientId: input.recipientId,
    permission: input.permission,
    expiresAt: input.expiresAt,
    eventType: "DocumentShared"
  };
}
```

Hàm `planShare` không gửi email, không thay DB, không lấy thời gian toàn cục. Vì thế có thể kiểm thử các trạng thái bằng input tường minh. Nhưng nó **không thay thế authorization**: quyền của actor trên document và recipient còn phải được kiểm chứng ở service/use case trước khi commit.

### Shell có side effect được kiểm soát

```ts
// Pseudocode minh họa, không phải implementation production.
async function shareDocument(
  context: VerifiedRequestContext,
  documentId: string,
  input: ShareCommand,
  idempotencyKey: string
): Promise<{ shareId: string }> {
  return unitOfWork.transaction(async (tx) => {
    const doc = await tx.documents.findForUpdate(documentId);
    const recipient = await tx.users.findById(input.recipientId);
    if (!doc || !recipient) throw new ResourceUnavailable();

    const decision = await sharingPolicy.evaluate({
      actor: context.actor,
      action: "document.share",
      document: doc,
      recipient,
      requestedPermission: input.permission
    });
    if (decision !== "ALLOW") throw new AccessDenied();

    const plan = planShare(doc, input, context.receivedAt);

    // Khóa idempotency gắn với actor/action/scope + payload fingerprint.
    const existing = await tx.operations.findOrReserve({
      actorId: context.actor.id,
      action: "document.share",
      key: idempotencyKey,
      fingerprint: fingerprint(documentId, input)
    });
    if (existing.completed) return { shareId: existing.shareId };

    // UNIQUE/constraint và trạng thái tài liệu bảo vệ tại commit.
    const share = await tx.shares.insertIfDocumentVersionMatches({
      plan,
      tenantId: doc.tenantId,
      createdBy: context.actor.id
    });

    await tx.outbox.append({
      eventId: stableEventIdFor(share.id),
      type: "DocumentShared",
      shareId: share.id,
      tenantId: doc.tenantId
    });
    await tx.audit.append({
      actorId: context.actor.id,
      action: "document.share",
      resourceId: doc.id,
      shareId: share.id
    });
    await tx.operations.markCompleted(existing, share.id);
    return { shareId: share.id };
  });
}
```

Ví dụ có chủ ý gom **quyết định nghiệp vụ** và **việc commit** tại nơi rõ trách nhiệm. Với code thật cần thiết kế race condition, locking, idempotency ownership, transaction retry, audit failure và các lỗi domain cụ thể. `insertIfDocumentVersionMatches` chỉ an toàn nếu DB enforcement thực hiện điều kiện có tính nguyên tử. Không được suy ra rằng hàm có tên “if matches” thì race condition biến mất.

## 8. Đóng gói quyền và giữ trạng thái nội bộ

Encapsulation giúp bảo đảm **chỉ operation có nghĩa nghiệp vụ** được phép thay một state nhạy cảm.

Ví dụ một `Invoice` có trạng thái `DRAFT`, `SUBMITTED`, `APPROVED`, `PAID`. Nếu mọi caller đều có `setStatus(status)`, một API sửa mô tả có thể biến hóa đơn thành APPROVED mà không qua kiểm tra approver.

### Anti-pattern

```ts
await invoiceRepository.update(invoiceId, req.body);
// req.body có thể chứa status, approvedBy, tenantId, amount.
```

### Operation theo hành động

```ts
await invoiceService.changeDraftDescription(actor, invoiceId, description);
await invoiceService.submit(actor, invoiceId);
await invoiceService.approve(approver, invoiceId, approvalEvidence);
```

Những operation khác nhau có các bất biến khác nhau:

| Operation | Điều kiện bảo mật | Primary effect | Không được tự gây |
| --- | --- | --- | --- |
| `changeDraftDescription` | Actor có `invoice.edit`; invoice DRAFT | Thay mô tả, tăng version | Phê duyệt, trả tiền |
| `submit` | Actor có quyền submit, dữ liệu hợp lệ | Chuyển sang SUBMITTED | Tự APPROVED |
| `approve` | Approver được phép; SoD/limit; version hợp lệ | Chuyển sang APPROVED và audit | Chuyển tiền nếu không thuộc contract |
| `requestPayment` | Quyền thanh toán, invoice APPROVED | Tạo payment attempt | Tự kết luận PAID khi provider chưa xác nhận |

**Tên hàm cũng phải phản ánh side effect chủ đích.** Một method tên `getInvoice` nhưng đồng thời `approve` hoặc gửi tiền là dấu hiệu abstraction không rõ.

## 9. Giới hạn side effect theo principal, resource và tenant

Một request hợp lệ không phải giấy phép tạo tác dụng ở mọi tài nguyên.

Ví dụ user A trong tenant A yêu cầu xóa file F1. Secure operation phải giữ:

- `principal = A` đã được xác thực.
- `action = file.delete`, không gộp với `file.read`.
- `resource = F1` từ metadata đáng tin.
- `tenant = tenant A` đã xác minh, không phải body tự khai.
- `context` gồm trạng thái file, phân loại, retention, legal hold hoặc policy khác.
- `side effect` chỉ xóa F1 theo workflow, không xóa cả prefix hay backup tùy ý.

### Data-layer constraint

```sql
-- Minh họa PostgreSQL; tenantId lấy từ context đáng tin.
UPDATE documents
SET state = 'PENDING_DELETE',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND state = 'ACTIVE'
  AND version = $3
RETURNING id, tenant_id, version;
```

Nếu query trả 0 dòng, operation không được tự thử lại bằng `DELETE WHERE id = $1` bỏ điều kiện tenant/state. Cần phân biệt conflict, không tồn tại hoặc từ chối theo hợp đồng không làm lộ metadata trái quyền.

### Tách xóa logic và xóa vật lý

Với dữ liệu quan trọng, một API xóa có thể:

1. Đánh dấu tài nguyên `PENDING_DELETE` sau khi kiểm quyền.
2. Ghi audit/outbox trong transaction.
3. Worker xác minh retention/hold và chỉ xóa đúng object.
4. Ghi trạng thái `DELETED` sau khi xác nhận.
5. Có quy trình phục hồi hoặc báo lỗi nếu storage chưa xóa được.

Không nên coi cách này là bắt buộc cho mọi ứng dụng. Điều quan trọng là **quyết định rõ tác dụng nào đồng bộ, tác dụng nào bất đồng bộ, ai được thực hiện và trạng thái khi một bước thất bại**.

## 10. Một transaction DB không bảo đảm mọi side effect cùng thành công

Ví dụ:

```ts
await db.transaction(async (tx) => {
  await tx.shares.insert(grant);
  await emailProvider.send(recipient, message);
});
```

Nếu email được gửi thành công nhưng transaction database rollback, **email vẫn đã đi**. Database transaction chỉ bao phủ dữ liệu trong phạm vi tài nguyên transaction hỗ trợ; nó không tự rollback HTTP API, email hay object storage.

Ngược lại, nếu transaction commit rồi process crash trước khi gửi email, grant tồn tại nhưng recipient có thể không nhận thông báo.

### Các trạng thái cần đối mặt

| DB | Hành động bên ngoài | Kết quả |
| --- | --- | --- |
| Commit | Thành công | Hoàn tất |
| Commit | Thất bại/chưa gọi | Cần retry hoặc trạng thái pending |
| Rollback | Chưa gọi | An toàn cho nghiệp vụ chính |
| Rollback | Đã thành công | Bất nhất khó bù trừ |
| Commit | Timeout, chưa biết đã xảy ra | Cần idempotency/đối soát |

Một abstraction tốt **không che giấu** trạng thái chưa biết dưới response `success` hoặc `failed` đơn giản, nếu hậu quả bên ngoài chưa được xác minh.

## 11. Transactional outbox để tách side effect phụ

**Transactional outbox** là mẫu ghi bản ghi sự kiện cần phát trong **cùng transaction database** với mutation nghiệp vụ. Một publisher khác đưa event từ outbox lên queue. Worker tiếp tục thực hiện side effect.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Share API
    participant D as DB
    participant P as Outbox Publisher
    participant Q as Queue
    participant W as Notification Worker
    participant E as Email Provider
    C->>A: Share D1 with B
    A->>A: Authn/Authz + domain checks
    A->>D: Transaction: grant + audit + outbox
    D-->>A: Commit
    A-->>C: Success + shareId
    P->>D: Read pending outbox
    P->>Q: Publish event with eventId
    Q->>W: Deliver event
    W->>D: Read verified share/recipient
    W->>E: Send minimal notification
    W->>D: Record delivery outcome / dedup state
```

Lợi ích:

- Mutation nghiệp vụ và **ý định phát event** không bị mất đồng bộ trong transaction local.
- API không cần chờ nhà cung cấp email phản hồi.
- Event có ID và trạng thái để retry/giám sát.

Giới hạn:

- Publisher có thể gửi một event nhiều lần nếu crash sau publish nhưng trước khi đánh dấu hoàn thành.
- Consumer/worker vẫn phải xác thực job, đúng recipient/scope và idempotency.
- Outbox **không bảo đảm exactly-once side effect ở hệ thống ngoài**.
- Outbox không giải quyết trường hợp raw API có thể tạo grant trái quyền.

### Ví dụ schema outbox

```sql
CREATE TABLE outbox_events (
  event_id uuid PRIMARY KEY,
  event_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);
```

Payload nên chứa **tham chiếu tối thiểu**, không đưa toàn bộ nội dung tài liệu, access token hoặc dữ liệu nhạy cảm vào hàng đợi nếu không cần. Quyền publish/consume và xem DLQ cũng phải được kiểm soát.

## 12. Idempotency và tránh khuếch đại tác dụng phụ khi retry

**Retry** là bình thường trong HTTP, queue và giao tiếp đối tác. Một request có thể được gửi lại vì timeout, mất kết nối hoặc người dùng nhấn nhiều lần.

Cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Deduplication** | Nhận biết request/message đã thấy | Unique `eventId` hoặc `operationId` |
| **Idempotency** | Lặp cùng operation không tạo thêm tác dụng dự định | Một khoản hoàn tiền không được hoàn hai lần |
| **Authorization freshness** | Quyền vẫn có hiệu lực ở thời điểm hành động | User bị revoke trước khi worker export |
| **Concurrency control** | Nhiều request song song không phá invariant | Hai request approve cùng version |
| **Reconciliation** | Đối soát khi kết quả ngoài chưa rõ | Provider timeout nhưng giao dịch có thể đã xảy ra |

Một idempotency key tốt thường được ràng buộc với **principal/tenant, loại action, resource và fingerprint payload**. Không dùng một key chung `global-123` cho những thao tác khác nhau hoặc cho hai tenant; cũng không mặc định caller có quyền chỉ vì họ biết key.

### Ví dụ state machine

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Authorized: Checks pass
    Received --> Rejected: Invalid or not authorized
    Authorized --> Committed: Local transaction success
    Authorized --> Failed: Local transaction failure
    Committed --> PendingEffect: Outbox created
    PendingEffect --> Done: External effect confirmed
    PendingEffect --> Retryable: Transient failure
    Retryable --> PendingEffect: Retry with safeguards
    PendingEffect --> Reconcile: External result unknown
    Reconcile --> Done: Confirmed completed
    Reconcile --> Failed: Confirmed not completed
```

Đây là sơ đồ mức cao; một triển khai production còn cần lease, retry budget, trạng thái hủy, deadline và cách phục hồi crash. Đừng chuyển từ `Reconcile` về `Received` và chạy lại nghiệp vụ toàn bộ nếu chưa biết tác dụng bên ngoài.

## 13. Thực thi side effect qua worker: queue không tự là giấy phép

Một endpoint có thể kiểm tra quyền lúc tạo job, nhưng worker chạy sau dưới service account có quyền DB/storage rộng.

Ví dụ rủi ro:

```ts
// SAI: worker tin các cờ trong message.
async function onExportJob(msg) {
  if (msg.runAsAdmin) {
    await rawDb.exportAllTenants();
  } else {
    await rawDb.exportTenant(msg.tenantId);
  }
}
```

Nếu user hoặc producer ít quyền tạo được message với `runAsAdmin=true`, worker trở thành **confused deputy**.

### Job record có thẩm quyền

```json
{
  "jobId": "export_201",
  "jobType": "TENANT_DOCUMENT_EXPORT",
  "requestedBy": "user_A",
  "tenantId": "tenant_A",
  "documentIds": ["D1", "D2"],
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

Message chỉ cần tham chiếu `jobId`. Worker đọc bản ghi từ **job store đáng tin**, xác minh identity/job type, claim nguyên tử, quyền ở thời điểm thực thi theo chính sách, rồi mới gọi raw DB/storage.

Một hệ thống có thể chọn **durable scoped grant** thay cho recheck user role khi nghiệp vụ cần. Nhưng grant phải được cấp có thẩm quyền, giới hạn action/resource/tenant/thời gian và có cơ chế revoke phù hợp. Không dùng cờ `approved=true` tự khai để thay grant.

### Worker phải có quyền tối thiểu

Một worker gửi notification không cần credential ghi grant hoặc đọc toàn bộ tài liệu. Một worker export tenant không cần quyền sửa IAM. Phân tách các vai trò giúp thu hẹp **blast radius** nếu một message độc hại hoặc lỗi handler đi qua được tầng ứng dụng.

## 14. Thiết kế giới hạn tác dụng phụ của API thanh toán

Thanh toán cho thấy rõ vì sao **tối thiểu hóa và kiểm soát side effect** là vấn đề an ninh, không chỉ là vấn đề code clean.

### Sai lầm phổ biến

- `GET /pay` gửi yêu cầu capture.
- `POST /refund` dùng amount tùy ý từ client.
- Một lần timeout dẫn đến hai lệnh hoàn tiền khác nhau.
- Khi chính sách hạn mức không phản hồi, hệ thống “tạm cho phép”.
- Worker dùng credential đối tác hoàn toàn quyền, đọc job do user tự tạo.
- Trả `200 PAID` khi provider chỉ trả trạng thái `PENDING`.
- Gửi email xác nhận thành công trước khi giao dịch được xác minh.

### Hợp đồng secure payment

```text
requestPayment(actor, orderId):
  - kiểm tra quyền actor trên order
  - lấy amount/currency từ order local có thẩm quyền
  - xác minh trạng thái và hạn mức
  - reserve attempt/idempotency key bền vững
  - gửi yêu cầu provider qua adapter đúng credential/scope
  - không tự suy ra thanh toán thành công từ timeout
  - chờ trạng thái provider được xác minh
  - audit và đối soát

refundPayment(actor, paymentId, amount, reason):
  - có permission hoàn tiền trên payment
  - amount không vượt số còn được hoàn
  - approval/SoD khi cần
  - identity không tự chuyển sang admin khi policy lỗi
  - idempotency theo refund attempt
  - đối soát trước retry nếu response chưa rõ
```

### Pseudocode cho payment attempt

```ts
async function requestPayment(actor, orderId) {
  const order = await orders.loadForActor(actor, orderId);
  if (!order) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    actor, action: "payment.create", resource: order
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  const attempt = await attempts.reserveOnce({
    orderId: order.id,
    tenantId: order.tenantId,
    amountMinor: order.totalMinor,
    currency: order.currency
  });

  const result = await provider.createIntent({
    amountMinor: attempt.amountMinor,
    currency: attempt.currency,
    merchantReference: attempt.id,
    idempotencyKey: attempt.id
  });

  await attempts.observeProviderResult(attempt.id, result);
  return { attemptId: attempt.id, status: "PENDING_CONFIRMATION" };
}
```

Ví dụ chưa xử lý trọn vẹn crash giữa provider call và lưu kết quả; cần đối soát theo `attempt.id`. `reserveOnce` phải có constraint/transaction phù hợp. Mục tiêu là **không cho một request nhỏ khuếch đại thành nhiều lần thu tiền**.

## 15. Side effect qua đối tác: phân biệt outbound và inbound

Một third-party API tạo thêm ranh giới tin cậy:

- **Outbound:** service gửi dữ liệu/lệnh tới đối tác.
- **Inbound:** webhook/callback của đối tác trở lại hệ thống.

### Outbound

Chỉ gọi **đích được cấu hình** với credential đúng scope. Không để user tùy ý truyền URL để server gắn token rồi gửi. Giới hạn dữ liệu, timeout, retry, response size và validate response.

### Inbound

Một webhook có `status=paid` không được tự tạo trạng thái PAID mà chưa:

1. Xác minh nguồn/chữ ký theo contract thực tế.
2. Giới hạn payload, chống replay khi có event ID/timestamp.
3. Tra mapping provider account + payment ID → local attempt/order/tenant.
4. Kiểm tra amount/currency/state transition.
5. Ghi thay đổi bền vững và tránh side effect trùng.
6. Chỉ sau đó phát nghiệp vụ liên quan như fulfillment.

**Chữ ký webhook hợp lệ xác minh một số thuộc tính nguồn/toàn vẹn**, không thay quyền nghiệp vụ hay mapping đúng đối tượng. Một event hợp lệ có thể được gửi lại hoặc đến sai thứ tự.

### API tích hợp không nên có side effect ẩn

Một adapter tên `checkPaymentStatus` được mong đợi **truy vấn trạng thái**. Nó không nên tự `capturePayment` hoặc `refundPayment`. Phân biệt operation giúp review đúng quyền và giả định retry.

## 16. Tác dụng phụ khi đọc: cache, tracking và signed URL

Ngay cả API “đọc” cũng có thể gây tác dụng phụ đáng kể:

- Ghi `lastViewedAt`, đánh dấu đã đọc.
- Tăng view counter hoặc tiêu thụ quota.
- Tạo thumbnail/export.
- Đưa nội dung vào cache/CDN.
- Phát signed URL có quyền đọc.
- Ghi log chứa dữ liệu nhạy cảm.
- Gọi dịch vụ AI bên ngoài để phân tích nội dung.

Một số việc có thể hợp lệ, nhưng phải xem chúng như **hành vi có phạm vi và hợp đồng**, đặc biệt khi một request GET có thể được prefetch hoặc retry.

### Tách read khỏi mutation có ý nghĩa

Thay vì mỗi lần `GET /notifications` tự đánh dấu toàn bộ là đã đọc, có thể dùng:

```text
GET  /notifications            -> đọc dữ liệu đã cấp quyền
POST /notifications/read-state -> đánh dấu đã đọc có chủ đích
```

Không phải mọi hệ thống phải dùng URL chính xác này. Điều quan trọng là **một hành động người dùng khác biệt có operation riêng**, thay vì mutation ngầm do bên gọi không dự đoán được.

### Signed URL cũng là side effect cấp quyền

Khi service tạo signed URL để tải object private, nó đã tạo **bearer capability** trong một thời hạn. Ai biết URL có thể dùng trong phạm vi chữ ký, không nhất thiết cần gọi lại API authorization.

Vì vậy:

- Kiểm tra quyền **trước khi cấp** URL.
- Giới hạn object, method, TTL, content disposition và điều kiện bổ sung nếu nền tảng hỗ trợ.
- Không mặc định rằng revoke role user sẽ thu hồi ngay URL đã phát.
- Tránh log URL có chữ ký ở nơi rộng quyền; kiểm soát cache/referrer.
- Xem xét authenticated download nếu dữ liệu cần khả năng thu hồi ngay.

## 17. Sự kiện domain và side effect phụ trợ

Một **domain event** mô tả điều đã xảy ra ở nghiệp vụ, ví dụ `DocumentShared`, `InvoiceApproved`, `PaymentSucceeded`. Nó không nhất thiết là lệnh trực tiếp cho mọi subscriber thực hiện hành động tùy ý.

Phân biệt:

- **Command:** yêu cầu thực hiện hành động, cần xác định ai có quyền yêu cầu.
- **Event:** khẳng định một sự kiện đã xảy ra theo nguồn có thẩm quyền; consumer vẫn phải xác minh contract, resource và quyền side effect mà mình thực hiện.
- **Raw message:** dữ liệu transport, bản thân không chứng minh quyền.

### Tránh event gây lan truyền không kiểm soát

Một event `UserProfileViewed` không nên mặc định kích hoạt xuất hồ sơ tới CRM, email marketing và bên thứ ba nếu đó không phải mục đích/điều kiện được thiết kế. Mỗi subscriber cần có:

- Owner và nhiệm vụ rõ.
- Quyền đọc các field cần thiết.
- Hạn mức, retry, TTL và idempotency.
- Chính sách xử lý dữ liệu nhạy cảm.
- Tham số nguồn đáng tin.
- Audit và cơ chế vô hiệu hóa khi cần.

Một hệ thống event-driven dễ mở rộng, nhưng cũng dễ hình thành **side effect cascade**: một event kích hoạt nhiều event khác, gây khó dự đoán tác động. Dùng event taxonomy, correlation ID và ownership để giữ khả năng review.

## 18. Giảm side effect do phụ thuộc dùng chung

Một module có thể gọi utility chung `saveAndNotify`, tưởng chỉ lưu bản ghi, nhưng utility còn xóa cache, gửi webhook và ghi nhiều bảng.

### Dấu hiệu abstraction quá rộng

```ts
async function saveEntity(entity, options = {}) {
  await db.save(entity);
  await indexer.rebuildAll();
  await email.notify(options.recipient);
  await audit.logRawEntity(entity);
}
```

Hàm thiếu ngữ nghĩa action/resource, không biết caller có quyền gửi email hay rebuild chỉ mục toàn hệ thống không. Nó còn ghi raw entity vào audit, có thể làm lộ PII/secret.

### Thiết kế phù hợp hơn

- Chỉ thay đổi state của aggregate qua domain/use case có hợp đồng.
- Ghi **intent phụ trợ** trong outbox hoặc cổng tác dụng phụ chuyên biệt.
- Dependency được inject theo khả năng cần thiết, không inject một `AdminEverythingClient` vào mọi module.
- Những side effect tốn kém/nhạy cảm dùng quota, policy và đường thực thi riêng.
- Một hàm chỉ đọc không ngầm ghi dữ liệu nghiệp vụ hoặc publish command.

Một thư viện dùng chung **không tự xấu**. Tránh dùng chung **quyền và trạng thái đặc quyền** mà caller không cần, đặc biệt giữa user plane và admin plane.

## 19. Ranh giới đặc quyền cho side effect

Một API chỉ dùng để hiển thị dữ liệu không cần token có khả năng xóa bucket hoặc hoàn tiền. Nếu nó có thể gọi một client đa năng làm mọi việc, lỗi API dễ tạo side effect quá lớn.

### Ma trận quyền theo nhiệm vụ

| Workload | Tác dụng phụ được phép | Không nên có |
| --- | --- | --- |
| `documents-read-api` | Audit access tối thiểu; đọc object được phép | Ghi/xóa toàn bộ storage, cấp role |
| `document-sharing-api` | Tạo share grant đúng scope; outbox | Gửi toàn bộ file cho email bất kỳ, mở public bucket |
| `notification-worker` | Gửi notification theo event hợp lệ | Sửa ACL tài liệu, đọc mọi file |
| `payment-intent-service` | Tạo payment intent | Hoàn tiền và chuyển tiền nếu không cần |
| `refund-service` | Hoàn tiền theo approval và hạn mức | Thay đổi role IAM hoặc đọc dữ liệu HR |
| `tenant-export-worker` | Đọc báo cáo đúng tenant, ghi private prefix | Xuất mọi tenant, truy cập admin export |
| `operations-migration` | Thao tác bảo trì đã phê duyệt | Dùng credential đó cho request runtime |

**Least privilege** giảm tác dụng của lỗi trong application. Nhưng quyền workload **không thay thế** object-level authorization: một worker có quyền đọc bảng báo cáo có thể vẫn phải xác minh tài liệu/tenant theo job cụ thể.

## 20. Resource exhaustion cũng là side effect

Một API không ghi database vẫn có thể gây tác dụng phụ về tài nguyên:

- `GET /reports?limit=10000000` kích hoạt truy vấn chi phí lớn.
- `POST /preview` xử lý file hoặc tạo hàng nghìn thumbnail.
- Một yêu cầu đơn giản kích hoạt `reindexAll`.
- Một event lặp tạo vô số job.
- Một tenant tải dữ liệu làm cạn queue/concurrency của tenant khác.

Điều này ảnh hưởng **availability** và đôi khi trở thành DoS.

### Kiểm soát phù hợp

1. Giới hạn kích thước/độ sâu request, số item, fan-out và thời gian xử lý.
2. Đặt deadline/timeout, retry budget và backpressure.
3. Quota theo principal/tenant/action, không chỉ IP.
4. Tách queue/resource pool của job privileged hoặc SLA khác khi cần.
5. Kiểm soát pagination và thuật toán chi phí cao.
6. Dùng cache thận trọng, tránh rò dữ liệu hoặc quyền do key không đủ scope.
7. Quan sát **tổng chi phí của side effect cascade**, không chỉ latency của HTTP endpoint.

**Rate limit không thay quyền.** Một request duy nhất gây side effect trái phép vẫn là vấn đề bảo mật dù nằm dưới mọi quota.

## 21. Side effect và data minimization

Một API có thể thực hiện đúng primary mutation nhưng tạo tác dụng phụ rò dữ liệu qua log, queue, email hoặc analytics.

Ví dụ: `shareDocument` thành công và gửi email thông báo, nhưng đính kèm toàn bộ tệp chứa dữ liệu nhạy cảm cho recipient trong khi business chỉ yêu cầu thông báo có tài liệu được chia sẻ.

### Hướng giảm dữ liệu phụ trợ

| Kênh side effect | Dữ liệu tối thiểu có thể cần | Không nên mặc định mang theo |
| --- | --- | --- |
| Outbox event | Event ID, aggregate ID, tenant ref, loại event | Full raw document hoặc access token |
| Email notification | Tên tài liệu được phép hiển thị, link vào ứng dụng | Nội dung file gốc, secret hoặc signed URL dài hạn |
| Audit | Actor, action, resource, decision, outcome | Full request body/PII không cần |
| Search index | Field được phép lập chỉ mục | Trường RESTRICTED ngoài phân loại |
| Metrics | Count/latency/error code | User data hoặc credential trong label |
| Error report | Error category, correlation ID | SQL params chứa secret, raw access token |
| Third-party connector | Field tối thiểu theo data contract | Toàn bộ object chỉ vì SDK hỗ trợ |

Phải xem xét quyền xem những hệ thống thứ cấp. Dữ liệu được bảo vệ tốt ở database nhưng được ghi nguyên vẹn vào dashboard mở rộng quyền vẫn có thể bị lộ.

## 22. Bảo mật trạng thái khi có nhiều request đồng thời

Giảm side effect đòi hỏi **kiểm soát đồng thời** chứ không chỉ gọi policy trước raw write.

Ví dụ: hai approver song song duyệt cùng một hóa đơn, hoặc hai user cùng thay amount sau khi approval đã được kiểm tra.

### TOCTOU

**Time-of-check to time-of-use** là khoảng cách giữa kiểm tra quyền/trạng thái và lúc cập nhật. Trong khoảng này, resource có thể đổi tenant, trạng thái hoặc version.

### Phòng vệ

- Lock/transaction phù hợp khi đọc điều kiện và cập nhật cùng database.
- Version/ETag và conditional update.
- Unique constraint cho grant hoặc idempotency key.
- Kiểm tra approval gắn với đúng phiên bản dữ liệu.
- Đối soát state machine cho side effect ngoài transaction.
- Không “thử lại cho thành công” bằng cách bỏ bớt điều kiện.

### Ví dụ approve theo version

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND version = $3
  AND status = 'SUBMITTED'
RETURNING id, version;
```

**SQL không tự chứng minh `$4` được phép approve.** Trước khi thực hiện, use case phải kiểm tra principal/approval/SoD trên dữ liệu phù hợp. Nếu state hoặc version đổi, cần đánh giá lại thay vì tự cấp quyền theo snapshot cũ.

## 23. Quyền “đọc” cũng không nên mang theo capability “ghi”

Một thiết kế thiếu đóng gói thường inject cùng một `DbAdminClient` vào cả reader và writer. API `getDocument` không chủ đích ghi grant, nhưng code của nó có thể làm vậy khi bị khai thác.

Thiết kế dependency theo capability:

```ts
interface DocumentReader {
  findScoped(id: string, tenantId: string): Promise<DocumentMeta | null>;
}

interface ShareGrantWriter {
  insertAuthorized(grant: AuthorizedGrant): Promise<void>;
}

interface OutboxWriter {
  append(event: DomainEvent): Promise<void>;
}

// Read-only use case chỉ nhận DocumentReader.
// Share use case nhận reader, policy, writer và unit-of-work phù hợp.
```

Đây là cách **giảm khả năng thao tác sai** ở cấp code. Nhưng interface TypeScript không tạo isolation runtime tuyệt đối. Để giảm blast radius khi một tiến trình bị chiếm, cần role DB/IAM và runtime phù hợp, không chỉ dựa vào TypeScript `private` hoặc non-export.

## 24. Khi nào nên tách side effect sang operation khác?

Không phải hành động nào cũng nên được gộp thành một request. Cần tách khi:

- Hành động có **quyền khác nhau**, ví dụ `invoice.approve` và `payment.capture`.
- Tác dụng phụ **không thể đảo ngược** hoặc cần phê duyệt riêng.
- Một thao tác có thể gây tác động rộng, ví dụ export toàn bộ tenant.
- Thời gian thực thi dài, dễ timeout, cần retry/quan sát.
- Bên nhận khác mức tin cậy, ví dụ gửi dữ liệu cho third party.
- Tác dụng phụ chỉ phục vụ tiện ích, không cần đồng bộ với primary mutation.
- Ngữ nghĩa idempotency, retention hoặc quota khác nhau.

### Khi nào có thể giữ cùng use case?

Khi các thay đổi **phải đồng thời đúng** theo nghiệp vụ và được bảo vệ trong một transaction/aggregate thích hợp, như tạo grant và ghi audit/outbox bắt buộc. Tách chúng thành hai API do client tự gọi có thể tạo trạng thái trung gian nguy hiểm.

**Đừng tách chỉ vì “mỗi method một dòng”**. Ranh giới tốt là nơi tạo được hợp đồng rõ, bảo vệ quyền và giảm tác dụng phụ không kiểm soát.

## 25. Một ADR mẫu: thiết kế lại API chia sẻ tài liệu

```text
Decision:
  Chặn side effect ngoài dự kiến trong ShareDocument API.

Bối cảnh:
  API hiện gửi email trước authorization, đọc file qua storage key
  client gửi và thực hiện reindex rộng. Retry có thể gửi trùng email.

Bất biến:
  Chỉ actor được phép chia sẻ mới tạo grant.
  Grant đúng document/recipient/permission và trạng thái.
  Request bị từ chối không làm lộ byte hoặc gửi notification.
  Retry không nhân grant và notification ngoài ý muốn.
  Kết quả storage vẫn private.

Quyết định:
  - Controller chỉ parse/xác thực; gọi ShareDocument use case.
  - Use case xác minh actor, resource, tenant và recipient.
  - Domain tính toán transition không trực tiếp gửi network I/O.
  - DB commit grant + audit + outbox trong một transaction.
  - Worker riêng xử lý notification bằng identity ít quyền.
  - Idempotency key/unique constraints và inbox/dedup khi cần.
  - Email chỉ thông báo tối thiểu, không đính kèm document.
  - Xóa đường legacy gọi raw storage/gửi email trước policy.
  - Không fail-open khi policy hoặc DB lỗi.

Đánh đổi:
  Thêm outbox, worker, trạng thái xử lý và giám sát.
  Đổi lại ngăn rò dữ liệu trước authz, giảm side effect trùng
  và làm rõ các failure mode.

Kiểm thử chấp nhận:
  Sai tenant, sai quyền, document RESTRICTED, retry, crash,
  email provider timeout, event trùng, direct storage access.
  Không có side effect trái quyền; luồng hợp lệ vẫn hoạt động.
```

ADR phải ghi **rủi ro còn lại**, ví dụ notification đến muộn, gửi trùng trong một số trường hợp provider không hỗ trợ idempotency, hoặc URL tải được phát với TTL phù hợp. Không nên mô tả eventual consistency như transaction toàn hệ thống.

## 26. Ma trận kiểm thử side effect của API

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| User A chia sẻ D1 đúng quyền | Một grant hợp lệ, outbox và notification theo contract |
| User A yêu cầu chia sẻ D1 sai action/permission | Không có grant, email hoặc link trái quyền |
| User A tham chiếu tài liệu tenant B | Không có byte hoặc thông báo về B |
| User tự truyền `storageKey` của B | Backend không dùng raw key để gửi file |
| Document RESTRICTED | Domain chặn trước side effect |
| Document đổi trạng thái khi mutation | Conditional write/transaction chặn cập nhật sai |
| Policy timeout | Không tạo grant và không gửi email chứa dữ liệu |
| Hai request cùng idempotency key, cùng payload | Kết quả nghiệp vụ không nhân đôi |
| Cùng key nhưng payload khác | Phát hiện conflict, không hợp nhất sai action |
| Client retry sau khi DB commit nhưng mất response | Trả/truy xuất được operation đã hoàn thành |
| Outbox publish trùng event | Consumer chống side effect trùng theo contract |
| Email provider timeout sau khi đã gửi | Trạng thái chưa rõ/đối soát; không mặc định gửi vô hạn |
| Worker nhận message giả | Không tin payload; không gửi dữ liệu/khả năng trái quyền |
| User đọc tài liệu bằng GET | Không tự approve/delete/chia sẻ |
| API báo cáo nhận limit rất lớn | Quota/pagination giới hạn chi phí |
| User A cố tải signed URL của B | Không được cấp URL mới trái quyền |
| Signed URL hết hạn | Không còn khả năng tải theo contract |
| Worker notification dùng credential DB để cấp grant | DB/IAM từ chối |
| Admin tool gọi raw storage không qua quyền | Bị chặn bởi phạm vi IAM/workflow |
| Log sau request lỗi | Không ghi token, plaintext hoặc PII không cần |
| Job export bị hủy khi đang chạy | Không tạo thêm side effect trái trạng thái; có đối soát |
| Một thao tác thanh toán timeout | Không gửi thanh toán trùng do retry mù |
| Luồng hợp lệ sau khi tách outbox | Response, trạng thái và các side effect có chủ đích vẫn đúng |

### Given–When–Then

```gherkin
Scenario: Authorization phải có trước khi tạo side effect nhạy cảm
  Given user A không có document.share trên tài liệu D
  When A yêu cầu chia sẻ D cho user B
  Then hệ thống từ chối
  And không có share grant được tạo
  And không có email, file hoặc capability trái quyền được phát hành

Scenario: Retry không tạo hai grant khác nhau
  Given một yêu cầu chia sẻ đã commit thành công với operationId O
  When client gửi lại cùng yêu cầu với cùng idempotency key
  Then hệ thống không tạo grant thứ hai ngoài hợp đồng
  And trả lại hoặc tra được kết quả của operation O

Scenario: Event lặp không khiến notification nhân vô hạn
  Given event E cho một grant hợp lệ đã được worker xử lý
  When broker phát lại E
  Then worker kiểm tra trạng thái/dedup
  And không tạo side effect trùng trái hợp đồng

Scenario: Domain invariant được bảo vệ khi trạng thái đổi
  Given document D có version V và trạng thái ACTIVE
  And một transaction khác đã đổi D sang RESTRICTED
  When thao tác share theo version V được commit
  Then hệ thống không tạo grant trái bất biến
  And xử lý conflict hoặc kiểm tra lại phù hợp

Scenario: GET không tự kích hoạt action ghi nghiệp vụ
  Given actor A chỉ có quyền đọc báo cáo R
  When A gọi GET /reports/R nhiều lần
  Then hệ thống không tạo lệnh thanh toán hoặc cấp quyền mới
  And chỉ những side effect vận hành đã định mới có thể xuất hiện

Scenario: Lỗi bên thứ ba không bị coi là thành công
  Given payment provider timeout sau khi service gửi một yêu cầu
  When client retry
  Then hệ thống dùng cùng attempt/idempotency theo contract
  And không tự kết luận thanh toán đã thành công hoặc chưa xảy ra
```

Với test âm tính, **chỉ kiểm tra response `403` là chưa đủ**. Cần kiểm tra database, queue/outbox, email sandbox, object storage, payment sandbox và audit — vì side effect có thể đã xảy ra trước khi HTTP handler báo lỗi.

## 27. Kiểm thử ở các lớp khác nhau

### Unit tests: kiểm tra quy tắc không I/O

- `planShare` từ chối tài liệu bị khóa.
- Chính sách quyền trả `DENY` đúng actor/action/resource.
- Domain không chuyển `FINALIZED → DRAFT` trái contract.
- Idempotency fingerprint phân biệt hai payload khác nhau.
- State machine xử lý event trùng và sai thứ tự.

### Integration tests: kiểm tra transaction/adapter

- Grant, audit và outbox cùng commit hoặc cùng rollback theo transaction.
- Unique key/conditional update hoạt động dưới concurrent requests.
- DB role của notification worker không sửa grant.
- Queue broker ACL không cho producer trái phạm vi publish.
- Storage không bị public và object key không đến từ client.
- Provider adapter dùng host/credential đã cấu hình, xử lý timeout đúng.

### End-to-end/security tests: kiểm tra bypass

- REST và GraphQL có cùng hợp đồng quyền.
- CLI/worker/admin tool không gọi raw operation để bỏ qua policy.
- Sai tenant vẫn bị từ chối dù biết object ID.
- DLQ replay không làm tác vụ trái quyền sống lại.
- Outbox/notification failure không phá primary mutation.
- Người bị thu hồi quyền không được cấp capability mới ngoài hợp đồng.
- Khi một workload bị chiếm giả định, IAM/data scope giới hạn hậu quả.

### Test độ tin cậy của tác dụng phụ

Cố tình mô phỏng crash ở các vị trí:

```text
A. Trước DB commit.
B. Sau DB commit, trước response HTTP.
C. Sau publish event, trước đánh dấu published.
D. Sau provider side effect, trước ghi kết quả.
E. Trước khi worker ack message.
F. Khi quyền/tenant/state đổi trong lúc job chờ.
```

Mỗi vị trí cần có **kết quả an toàn, cơ chế retry hoặc trạng thái đối soát**. Không yêu cầu mọi nơi phải hoạt động tức thì; yêu cầu hệ thống không tạo hành động trái quyền hoặc lặp không kiểm soát.

## 28. Observability và khả năng giải thích side effect

Một API có nhiều side effect sẽ khó điều tra nếu chỉ log `HTTP 200` hoặc `HTTP 500`. Nên định danh các thao tác:

| Trường | Mục đích |
| --- | --- |
| `requestId` / `traceId` | Liên kết entrypoint và các service |
| `actorId` / `workloadIdentity` | Ai khởi tạo, ai thực thi |
| `tenantId` / `resourceId` | Phạm vi tác động tối thiểu |
| `action` / `operationId` | Ý định nghiệp vụ, idempotency |
| `decision` | Kết quả authorization có nguồn rõ |
| `transactionId` / `aggregateVersion` | Trạng thái commit và cạnh tranh |
| `eventId` / `jobId` | Theo dõi outbox, queue, worker |
| `externalAttemptId` | Đối soát side effect phía đối tác |
| `outcome` | Succeeded, denied, pending, failed, unknown |
| `retryCount` | Phát hiện khuếch đại hoặc lỗi kéo dài |

Không ghi raw access token, secret, signed URL, plaintext tài liệu hay dữ liệu cá nhân không cần thiết. Quan sát là một **side effect có dữ liệu**, nên chính nó cũng cần phân quyền và retention.

### Không nhầm “đã publish” với “đã xử lý”

Một event `DocumentShared` được publish không đồng nghĩa email đã gửi. Một response `202 Accepted` không đồng nghĩa export đã hoàn thành. API cần công bố rõ trạng thái:

- `ACCEPTED`: yêu cầu được nhận và có trạng thái bền vững.
- `PENDING`: side effect chưa xác nhận hoàn tất.
- `SUCCEEDED`: các điều kiện thành công theo contract đã đạt.
- `FAILED`: không thể hoàn tất theo contract, có thông tin điều tra.
- `UNKNOWN/RECONCILE`: tác dụng bên ngoài có thể đã xảy ra nhưng chưa xác minh.

Chọn tên cụ thể tùy hệ thống, nhưng **không dùng success giả để che giấu trạng thái bất định**.

## 29. Quy trình refactor API có quá nhiều side effect

### Bước 1 — Lập bản đồ side effect

Với từng endpoint, liệt kê mọi mutation, publish, network request, file/cache/index write, token grant và audit. Xem cả những effect nằm trong thư viện dùng chung và callback.

### Bước 2 — Phân loại theo nhiệm vụ và rủi ro

Xác định primary effect, secondary effect, operational effect và effect ngoài hợp đồng. Với mỗi effect, ghi actor, resource scope, phụ thuộc, khả năng rollback, độ nhạy dữ liệu và owner.

### Bước 3 — Viết security invariants

Ví dụ “Không gửi nội dung D1 cho recipient nếu actor chưa có quyền chia sẻ” và “Một refund attempt không được nhân đôi do timeout”. Bất biến phải có thể kiểm thử sau khi request kết thúc.

### Bước 4 — Thiết kế API có chủ đích

Tách đọc và mutation có nghĩa nghiệp vụ; thay generic `execute` bằng operation theo action. Không chuyển quyền raw hoặc flag `skipAuth` cho client.

### Bước 5 — Tách quyết định và hiệu ứng

Đưa logic nghiệp vụ có thể thuần hóa vào domain function; use case làm nhiệm vụ xác thực, phân quyền, commit, ghi outbox hoặc điều phối integration.

### Bước 6 — Giới hạn capability và transaction boundary

Giảm quyền IAM/DB/queue/storage của mỗi workload. Đặt transaction/unique/version/lease tại điểm thích hợp; không dựa vào in-memory lock trong hệ thống đa instance.

### Bước 7 — Triển khai idempotency, retry và đối soát

Phân biệt lỗi tạm thời, lỗi quyền và trạng thái chưa rõ. Chọn key/operation state phù hợp với hành động, không dùng retry vô hạn hoặc thay key mỗi lần.

### Bước 8 — Xóa những đường legacy gây effect ngoài contract

Chuyển REST, GraphQL, CLI, worker và tool vận hành sang secure use case; thu hồi credential và bỏ endpoint raw không còn cần. Không chỉ tạo facade mới nhưng để đường cũ tồn tại.

### Bước 9 — Test và giám sát trước/sau rollout

Chạy test positive/negative, fault injection, concurrency, replay, cross-tenant và kiểm tra side effect. Theo dõi queue, external requests, log và số operation không xác định kết quả.

## 30. Những ngộ nhận cần tránh

**“Giảm side effect nghĩa là không được ghi database.”** API mutation hợp lệ bắt buộc thay trạng thái. Cần kiểm soát quyền, phạm vi, số lần và thời điểm thay đổi.

**“Đã dùng clean architecture là tự an toàn.”** Layer và interface chỉ giúp tổ chức. Nếu raw adapter được expose hoặc credential toàn quyền, đường bypass vẫn tồn tại.

**“GET không bao giờ có side effect.”** Server có thể ghi audit/metric. Nhưng không được đặt mutation nghiệp vụ có chủ đích như capture tiền trong GET.

**“Có transaction thì email cũng rollback.”** DB transaction không hoàn tác request đã được đối tác xử lý.

**“Outbox tạo exactly-once delivery.”** Publisher/consumer vẫn có thể nhận hoặc gửi lại event; cần idempotency và đối soát theo side effect.

**“Idempotency key là bằng chứng authorization.”** Key giúp nhận biết yêu cầu lặp, không cấp quyền trên resource.

**“Nếu API trả lỗi nghĩa là không có side effect.”** Một email hoặc giao dịch có thể đã xảy ra trước lỗi; phải nêu và quản lý trạng thái chưa rõ.

**“Mọi thông báo phụ đều có thể bỏ qua.”** Một số audit hoặc event bắt buộc phải được ghi nhất quán; cần phân loại thay vì bỏ hết.

**“Worker ở mạng nội bộ nên cứ tin message.”** Message có thể giả, bị replay hoặc producer bị chiếm; worker phải xác minh job/scope và dùng credential tối thiểu.

**“Rate limit giải quyết toàn bộ rủi ro side effect.”** Một lệnh trái quyền duy nhất vẫn nguy hiểm; quota chỉ giảm tác động tải.

**“Interface TypeScript làm raw operation không thể gọi được.”** Không có runtime security boundary nếu cùng process/credential; cần IAM và ranh giới triển khai tương ứng.

**“Khi policy lỗi, cho chạy để tránh downtime.”** Với thao tác cần quyền, điều kiện không xác minh được không thể chuyển thành ALLOW.

**“Tách mọi effect sang queue là tốt nhất.”** Queue tăng độ phức tạp và eventual consistency; chỉ tách khi có lợi về phạm vi, độ trễ, phục hồi hoặc isolation, và giữ hợp đồng rõ.

**“Ghi càng nhiều log càng an toàn.”** Log có thể trở thành bản sao chứa PII, token và signed URL; phải tối thiểu hóa và bảo vệ quyền đọc.

## 31. Bài tập tình huống

### Tình huống A — Share API gửi email trước khi kiểm tra quyền

Một handler gửi email đính kèm tài liệu theo `storageKey` client gửi, rồi mới kiểm tra user có `document.share`.

*Yêu cầu:* xác định side effect không thể đảo ngược, vẽ thứ tự mới, đề xuất secure operation và test bảo đảm email/file không rời hệ thống nếu bị từ chối.

### Tình huống B — Retry tạo hai khoản hoàn tiền

Provider trả timeout sau khi đã thực hiện refund; backend tạo idempotency key mới khi retry.

*Yêu cầu:* thiết kế `refundAttempt` bền vững, idempotency key ổn định, đối soát và trạng thái `UNKNOWN`. Giải thích vì sao response lỗi không chứng minh side effect chưa xảy ra.

### Tình huống C — GET tạo export

Endpoint `GET /reports/{id}` tự sinh CSV và gửi email mỗi lần được gọi; browser prefetch tạo nhiều file.

*Yêu cầu:* phân biệt thao tác đọc và tạo export, chọn API có chủ đích, quota, trạng thái job, TTL và quyền tải.

### Tình huống D — Audit ghi toàn bộ request

Use case đã kiểm tra quyền đúng, nhưng log ghi cả bearer token và nội dung tài liệu.

*Yêu cầu:* xác định side effect rò dữ liệu; viết danh sách trường audit tối thiểu và cơ chế redaction, retention và quyền xem log.

### Tình huống E — Worker export lẫn tenant

API tạo export theo tenant A; queue message chứa `tenantId` do user gửi. Worker dùng DB superuser và đọc toàn bộ dữ liệu theo cờ `all=true`.

*Yêu cầu:* thiết kế trusted job record, scope, worker identity, recheck/grant và test không xuất dữ liệu tenant B.

### Tình huống F — Không có thông báo sau khi commit

Grant được tạo trong DB, nhưng process crash trước khi gửi email. Đội phát triển định đưa email vào bên trong database transaction.

*Yêu cầu:* so sánh outbox, trạng thái notification và retry, chỉ ra vì sao transaction không rollback email.

### Tình huống G — Hai request approve song song

Hai approver cùng đọc invoice ở trạng thái SUBMITTED. Một approver duyệt; người thứ hai chạy raw update sau khi điều kiện đã đổi.

*Yêu cầu:* thiết kế conditional update/version, SoD, audit và kết quả conflict.

### Tình huống H — Reindex toàn hệ thống

Mỗi lần user sửa một tài liệu, service gọi `rebuildAllSearchIndexes` bằng quyền admin. Khi nhiều user sửa cùng lúc, hệ thống mất khả năng phục vụ.

*Yêu cầu:* xác định side effect vượt phạm vi, đề xuất incremental indexing/event có quota và worker giới hạn quyền.

### Tình huống I — Signed URL lâu hạn

Một API GET trả signed URL có hiệu lực một năm cho tài liệu nhạy cảm, dù user chỉ cần xem một lần.

*Yêu cầu:* xem việc cấp capability như side effect; đánh giá TTL, scope, revoke, log và phương án authenticated streaming.

### Tình huống J — Refactor chỉ đổi tên hàm

Đội phát triển tạo `SecureDocumentService` nhưng vẫn expose `/internal/raw-object?key=...` cho mọi service có cùng token.

*Yêu cầu:* chứng minh vì sao encapsulation chưa có hiệu lực; đề xuất loại đường raw, giới hạn IAM/storage, quyền theo object và test từ service ít quyền.

## 32. Checklist review giảm side effect trước triển khai

1. Mỗi API đã công bố **primary, secondary và operational side effect** chưa?
2. Tên method và HTTP semantics có phản ánh đúng ý định thay đổi trạng thái không?
3. Có mutation nghiệp vụ nào bị ẩn trong `GET`/`HEAD` hoặc hàm `get/find/check` không?
4. Từng side effect có owner, actor, action, resource và tenant scope rõ ràng không?
5. Dữ liệu `tenantId`, `ownerId`, `amount`, `storageKey` hoặc `runAsAdmin` có bị lấy trực tiếp từ client để quyết định quyền không?
6. Đã kiểm tra principal và object-level authorization **trước side effect nhạy cảm** chưa?
7. Domain invariant, trạng thái, limit, approval/SoD và version có được giữ ở điểm commit không?
8. Một request bị từ chối có thể đã gửi email, tạo file, gọi đối tác hoặc publish job không?
9. Có dependency hoặc raw adapter với quyền rộng bị expose cho caller ít quyền không?
10. Credential DB/IAM/queue/storage của từng workload có theo least privilege không?
11. Các thay đổi cần nhất quán có được gom trong transaction hoặc cơ chế có điều kiện phù hợp không?
12. Side effect ngoài transaction có trạng thái, idempotency và đối soát chưa?
13. Nếu publisher/worker crash hoặc nhận lại event, có thể tạo tác dụng phụ trùng không?
14. Idempotency key có gắn đúng actor, action, resource, payload và phạm vi thời hạn không?
15. Job async có identity, scope, expiry và mô hình quyền tại execution rõ không?
16. Khi policy timeout/`INDETERMINATE`, có tuyệt đối không thực thi bằng quyền admin fallback không?
17. Side effect có làm rò dữ liệu qua log, queue, email, index, cache hoặc bên thứ ba không?
18. Có hoạt động nào cấp signed URL/token/grant mà không được mô tả như capability có scope/TTL không?
19. API có giới hạn fan-out, quota, concurrency và retry budget để ngăn resource exhaustion không?
20. Admin tool, CLI, GraphQL, worker và DLQ có bypass secure operation không?
21. Khi kết quả ngoài chưa rõ, response/operation state có phản ánh `PENDING/UNKNOWN` đúng không?
22. Có audit liên kết actor, request, operation, event, job và external attempt mà không lộ secret không?
23. Có fault-injection test trước/sau commit/publish/provider call không?
24. Negative tests có kiểm tra **không có side effect trái quyền tại DB, storage, queue và đối tác** chứ không chỉ HTTP status không?
25. Sau refactor, mọi đường legacy gây effect ngoài contract đã được loại bỏ hoặc đưa vào quy trình đặc quyền chưa?
26. ADR có nêu đánh đổi latency, eventual consistency, availability và rủi ro còn lại không?

## Ghi nhớ

- **Side effect không phải thứ phải loại bỏ bằng mọi giá.** Điều cần loại là side effect **ẩn, quá rộng, chưa có quyền, không nhất quán hoặc không kiểm soát được khi retry**.
- **Encapsulation** đưa mutation và khả năng I/O nhạy cảm vào những operation có **hợp đồng rõ**, thay vì để caller gọi trực tiếp raw DB, storage, queue hoặc provider.
- **Kiểm tra quyền trước khi tác động:** actor, action, resource, tenant và trạng thái phải đến từ nguồn có thẩm quyền; khi policy không xác định được, không tự ALLOW.
- **Phân biệt local transaction và external effect.** Outbox, trạng thái bền vững, idempotency và đối soát giúp quản lý sự không chắc chắn.
- **Ngăn hiệu ứng dây chuyền:** quota, fan-out limit, least privilege, data minimization và kiểm soát quyền worker làm giảm blast radius.
- **Đọc cũng có thể phát sinh capability hoặc lộ dữ liệu thứ cấp.** Signed URL, cache, log và webhook cần được xem trong mô hình side effect.
- **Kiểm chứng ở trạng thái cuối:** bảo mật không được kết luận chỉ từ response HTTP hoặc sơ đồ class.

Khi review một API, hãy hỏi: **“Nếu tôi gửi request này hai lần, nếu authorization bị từ chối, nếu process crash ngay sau commit, hoặc nếu một worker nhận lại event cũ, những thay đổi nào có thể xảy ra ở mọi hệ thống?”** Một API được đóng gói tốt phải có **câu trả lời chính xác, giới hạn quyền và bằng chứng kiểm thử** cho từng trường hợp.
