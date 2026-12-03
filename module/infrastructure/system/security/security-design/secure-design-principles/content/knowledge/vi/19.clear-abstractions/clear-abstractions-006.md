# Tách secure operation khỏi raw operation

Một ứng dụng quản lý tài liệu cho phép người dùng tải các tệp mà họ có quyền đọc. Ban đầu đội phát triển tạo hàm `downloadDocument(user, documentId)` để xác thực người dùng, kiểm tra quyền trên tài liệu, rồi lấy nội dung từ object storage. Sau đó, để tái sử dụng code, họ công khai thêm hàm `storage.getObject(key)` cho các controller, worker và công cụ hỗ trợ.

Một endpoint mới nhận `documentId` từ client, tìm `storageKey` trong database và gọi trực tiếp `storage.getObject(storageKey)`. Endpoint này hoạt động tốt trong các bài kiểm thử chức năng, nhưng bỏ qua hoàn toàn việc **người gọi có quyền đọc tài liệu cụ thể hay không**. Kẻ tấn công đã đăng nhập chỉ cần thay ID là có thể tải tệp của tenant khác.

Lỗi không nằm ở việc sử dụng object storage: thao tác lấy byte theo khóa là chức năng cần thiết của tầng hạ tầng. Lỗi nằm ở chỗ **raw operation được cung cấp như thể nó là secure operation**, khiến code mới có thể truy cập tài sản được bảo vệ mà không đi qua hợp đồng bảo mật.

Trong chương **Clear abstractions**, chủ đề **“Tách secure operation khỏi raw operation”** hướng tới thiết kế những API và module có ý nghĩa rõ ràng về bảo mật: **chức năng dành cho nghiệp vụ chỉ được phơi lộ dưới dạng operation đã thực thi các điều kiện bắt buộc; thao tác thô được giữ ở phạm vi hạ tầng có kiểm soát**.

Bài học thuộc học phần *Secure Design Principles*, gắn với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**. Ta sẽ xác định ranh giới tin cậy, giảm bề mặt tấn công và review quyết định kiến trúc trước khi triển khai.

> **Bất biến chính:** caller không thể đạt được cùng một tác dụng nhạy cảm qua một raw API ít được bảo vệ hơn secure API, trừ khi đó là một quyền đặc biệt được thiết kế, giới hạn và kiểm toán rõ ràng.

## 1. Secure operation và raw operation là gì?

### Raw operation: làm một việc kỹ thuật, chưa tự hiểu quyền nghiệp vụ

**Raw operation** là thao tác trực tiếp của tầng kỹ thuật, chẳng hạn:

- `blobStore.getObject(storageKey)`: lấy byte theo khóa lưu trữ.
- `db.execute(sql, params)`: thực thi truy vấn.
- `paymentSdk.refund(paymentId, amount)`: gọi một API đối tác.
- `queue.publish(topic, payload)`: gửi thông điệp.
- `httpClient.fetch(url)`: thực hiện kết nối mạng.
- `kms.decrypt(ciphertext)`: giải mã bằng một khóa KMS theo quyền kỹ thuật.
- `fileSystem.readFile(path)`: đọc tệp tại đường dẫn.

Những thao tác này **không mặc nhiên sai hoặc không an toàn**. Chúng cung cấp năng lực cần thiết cho hệ thống. Nhưng chúng thường không biết **ai là người yêu cầu**, **được phép làm gì**, **đối tượng nào được bảo vệ** hay **những điều kiện nghiệp vụ nào phải đúng**.

### Secure operation: biểu diễn hành động được bảo vệ bằng một hợp đồng cụ thể

**Secure operation** là thao tác công khai cho caller ở mức nghiệp vụ hoặc dịch vụ, có **ngữ nghĩa bảo mật xác định**:

- `readDocument(actor, documentId)`: đọc đúng tài liệu mà actor được quyền đọc.
- `approveInvoice(actor, invoiceId)`: duyệt hóa đơn trong phạm vi và trạng thái cho phép.
- `requestRefund(actor, paymentId, reason)`: kiểm tra quyền, hạn mức và trạng thái trước khi gửi lệnh hoàn tiền.
- `createTenantExport(actor, requestedIds)`: chỉ tạo job xuất dữ liệu đã được cấp quyền.
- `fetchApprovedPartnerResource(resourceRef)`: chỉ gọi đối tác/đích đã được phép.
- `decryptForAuthorizedUse(actor, resourceId)`: chỉ giải mã nội dung phục vụ mục đích được cho phép.

Một secure operation có thể dùng nhiều raw operation ở bên trong. Điểm khác biệt là **caller không được tự bỏ qua các điều kiện mà secure operation phải thực thi**.

### Đặt cạnh nhau

| Khía cạnh | Raw operation | Secure operation |
| --- | --- | --- |
| Câu hỏi chính | “Thực hiện thao tác kỹ thuật này như thế nào?” | “Ai được yêu cầu hành động nào trên tài nguyên nào?” |
| Đầu vào điển hình | `key`, `path`, `SQL`, `URL`, `payload` | Principal đã xác thực, action có chủ đích, resource ID, context |
| Có biết tenant/owner? | Thường không | Phải đánh giá nếu ảnh hưởng quyền |
| Có biết policy nghiệp vụ? | Thường không | Có hoặc gọi policy có thẩm quyền |
| Xử lý thiếu quyền | Không có ngữ nghĩa quyền | Từ chối, không side effect trái phép |
| Được expose cho user-facing code? | Chỉ khi thực sự an toàn theo contract và phạm vi quyền | Có, qua entrypoint đã xác thực |
| Ví dụ | `storage.get(key)` | `documents.read(actor, id)` |

**Không phải cứ đặt tiền tố `secure` hoặc đổi tên hàm là tự bảo mật.** Hợp đồng phải được thực thi bằng những quyết định quyền và giới hạn kỹ thuật có thể kiểm chứng.

## 2. Vì sao clear abstraction có ý nghĩa bảo mật?

**Abstraction rõ ràng** giúp người gọi hiểu **thao tác cho phép làm gì, tiền điều kiện nào phải có, và nó cam kết điều gì sau khi hoàn tất**.

Một abstraction mơ hồ có thể che giấu rằng một hàm gọi database bằng credential admin hoặc rằng việc kiểm tra quyền là “trách nhiệm của controller”. Khi mã được tái sử dụng từ GraphQL resolver, worker, webhook hoặc admin tool, giả định đó dễ mất hiệu lực.

Ví dụ, API sau quá rộng:

```ts
repository.update(table, id, arbitraryFields);
```

Nếu mọi module đều gọi được, một đường tạo hóa đơn có thể sửa `tenantId`, `approvedBy` hoặc `isAdmin` dù không sở hữu quyền thay các trường đó.

API nghiệp vụ có ý nghĩa rõ hơn:

```ts
invoices.updateDraftDescription(actor, invoiceId, description);
invoices.approve(actor, invoiceId, approvalContext);
```

Cả hai thao tác vẫn cần implementation đáng tin. Nhưng contract phân biệt **sửa mô tả bản nháp** với **phê duyệt** và cho phép thiết kế quyền, kiểm thử, audit riêng cho từng hành động.

### Ba mục tiêu cùng lúc

1. **Giảm nhầm lẫn:** developer không cần tự nhớ kiểm tra quyền trước mỗi lần gọi API thô.
2. **Giảm đường bypass:** entrypoint mới khó tiếp cận trực tiếp một khả năng đặc quyền ngoài hợp đồng.
3. **Giới hạn tác động:** nếu secure operation có bug, IAM/DB/storage có thể tiếp tục hạn chế phạm vi raw adapter.

Đây là thiết kế **secure by default**: đường sử dụng thông thường đã bảo vệ, không phụ thuộc vào một lá cờ `requireAuthorization=true` mà caller có thể quên.

## 3. Phân biệt boundary logic với boundary bảo mật thực tế

Tách một class thành `RawDocumentStore` và `SecureDocumentService` chỉ là bước tổ chức mã nguồn. Nó **chưa tạo ranh giới bảo mật thực sự** nếu:

- Mọi controller đều có thể import và khởi tạo `RawDocumentStore`.
- Tất cả service dùng cùng credential DB/storage có quyền rộng.
- Bất kỳ worker nào đều có thể phát job mang quyền admin.
- Một principal ít quyền có thể sửa dependency injection container hoặc cấu hình policy.
- Một endpoint khác truy cập trực tiếp database hoặc public object URL.

### Đồ thị truy cập mục tiêu

```mermaid
flowchart TD
    API[REST/GraphQL/CLI entrypoints] --> S[Secure operation]
    W[Worker có job context xác thực] --> S
    S --> P{Authorization và domain policy}
    P -->|ALLOW| R[Internal raw adapter]
    P -->|DENY hoặc lỗi| X[Từ chối, không side effect]
    R --> D[(DB / Storage / Partner)]
    API -. Không expose trực tiếp .-> R
    W -. Không bypass policy .-> R
```

**Thư viện, module và access modifier chỉ là một phần.** Bảo vệ runtime còn cần credential có scope, quyền DB/IAM, cách đặt cấu hình, phân tách tenant và kiểm thử từ những đường gọi thực tế.

## 4. Xác định những tài sản cần secure operation

Không phải thao tác thô nào cũng cần thêm một lớp nghiệp vụ phức tạp. Hãy bắt đầu từ **hành động có thể ảnh hưởng bí mật, tính toàn vẹn, tính sẵn sàng hoặc quyền của người khác**.

| Tài sản / side effect | Raw khả năng | Secure operation nên biểu diễn |
| --- | --- | --- |
| Tài liệu riêng tư | `getObject(key)` | Đọc tài liệu được phân quyền theo object/tenant |
| Hóa đơn | `UPDATE invoices ...` | Sửa các field cho phép trong trạng thái hợp lệ |
| Phê duyệt chi tiền | `setStatus(APPROVED)` | Duyệt theo hạn mức và separation of duties |
| Tài khoản/role | `insertRoleGrant(user, role)` | Cấp quyền trong scope actor được phép quản trị |
| Hoàn tiền | `provider.refund(id, amount)` | Yêu cầu hoàn tiền có quyền, idempotency, hạn mức |
| Báo cáo dữ liệu | `SELECT * FROM ...` | Xuất tập hàng/field trong phạm vi đã xác minh |
| KMS / secret | `decrypt(ciphertext)` | Giải mã theo mục đích và quyền tài nguyên |
| HTTP client | `fetch(url, headers)` | Gọi host/operation đã được phê duyệt với token đúng audience |
| Queue | `publish(topic, payload)` | Tạo job được kiểm quyền, trạng thái và scope |
| File hệ thống | `readFile(path)` | Đọc một resource hợp lệ trong sandbox và quyền caller |

Một API không chỉ cần xác định **loại object**. Nó phải phân biệt **hành động**: xem tài liệu không suy ra quyền tải bản gốc, chia sẻ, sửa hoặc xóa; tạo thanh toán không suy ra quyền hoàn tiền.

## 5. Ví dụ xuyên suốt: tài liệu riêng tư nhiều tenant

Giả sử một SaaS quản lý tài liệu có:

- User A thuộc `tenant_A`, có quyền đọc `document_A1`.
- User B thuộc `tenant_B`, có quyền đọc `document_B1`.
- Metadata tài liệu trong database: `id`, `tenant_id`, `classification`, `storage_key`, `version`.
- Nội dung thực tế nằm ở private object storage.
- Các đường truy cập: REST, GraphQL, worker tạo bản xem trước và công cụ quản trị.

### Bất biến cần giữ

**Bất biến 1:** không actor nào nhận byte của tài liệu nếu không có quyền `document.read` hoặc một capability hợp lệ với phạm vi tương đương.

**Bất biến 2:** ID hoặc `storageKey` biết được không phải giấy phép tải dữ liệu.

**Bất biến 3:** quyền trên tenant hoặc project cha không tự cấp quyền tài liệu con có ACL nghiêm hơn.

**Bất biến 4:** không entrypoint nào gọi raw store để trả nội dung cho người dùng mà bỏ qua điều kiện quyền.

**Bất biến 5:** truy cập bị từ chối không được tạo signed URL, cache entry công khai hoặc bản xuất ngoài phạm vi.

**Bất biến 6:** khi policy không thể xác minh được, không tự cấp quyền vì đường raw vẫn có thể hoạt động.

## 6. Anti-pattern: expose raw storage tại controller

```ts
// CỐ TÌNH SAI: người dùng biết documentId là đủ để tải.
app.get("/api/documents/:id/download", requireLogin, async (req, res) => {
  const document = await documentMetadata.findById(req.params.id);
  if (!document) return res.sendStatus(404);

  const bytes = await blobStore.getObject(document.storageKey);
  return res.send(bytes);
});
```

`requireLogin` chỉ chứng minh người dùng đăng nhập. `findById` có thể trả metadata của tenant khác. `blobStore.getObject` sử dụng quyền hạ tầng và không hiểu ai được phép đọc.

Một biến thể khác thậm chí bỏ luôn metadata:

```ts
// CỐ TÌNH SAI: biến raw object key thành public API.
app.get("/api/raw-file", requireLogin, async (req, res) => {
  const bytes = await blobStore.getObject(req.query.key);
  res.send(bytes);
});
```

Nếu có thể truy cập `key` của tài liệu khác, tài khoản đăng nhập đã trở thành proxy đọc file bằng credential server.

**Vấn đề không được giải quyết bằng UUID khó đoán hoặc ẩn route.** Phải thực thi phân quyền trên đúng tài nguyên ở phía server.

## 7. Thiết kế secure document operation

Đường bảo vệ có thể thực hiện sáu bước:

1. Nhận **principal đã xác minh** từ entrypoint đáng tin.
2. Xác định tenant/organization scope của principal bằng dữ liệu có thẩm quyền.
3. Tra resource metadata đúng phạm vi; không tin owner/tenant do client gửi.
4. Đánh giá **actor + action + resource + context**.
5. Khi kết quả rõ ràng là `ALLOW`, gọi raw storage bằng khóa được lấy từ metadata đã xác minh.
6. Trả nội dung/stream với những ràng buộc hiển thị, cache, audit và vòng đời đã thiết kế.

### Pseudocode TypeScript

```ts
type Actor = {
  userId: string;
  activeTenantId: string; // Do trusted identity/tenant service xác minh
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  storageKey: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  state: "ACTIVE" | "DELETED";
  version: number;
};

interface DocumentMetadataPort {
  findInTenant(id: string, tenantId: string): Promise<DocumentMeta | null>;
}

interface ObjectBytesPort {
  get(key: string): Promise<Uint8Array>;
}

interface DocumentPolicy {
  evaluate(input: {
    actor: Actor;
    action: "document.read";
    document: DocumentMeta;
  }): Promise<"ALLOW" | "DENY" | "INDETERMINATE">;
}

function createAuthorizedDocumentReader(deps: {
  metadata: DocumentMetadataPort;
  objects: ObjectBytesPort;
  policy: DocumentPolicy;
  audit: { record(event: object): Promise<void> };
}) {
  return {
    async read(actor: Actor, documentId: string): Promise<Uint8Array> {
      const doc = await deps.metadata.findInTenant(
        documentId,
        actor.activeTenantId
      );
      if (!doc || doc.state !== "ACTIVE") {
        throw new ResourceUnavailable();
      }

      const decision = await deps.policy.evaluate({
        actor,
        action: "document.read",
        document: doc
      });
      if (decision !== "ALLOW") {
        throw new AccessDenied();
      }

      // storageKey lấy từ metadata đáng tin; không từ client.
      const bytes = await deps.objects.get(doc.storageKey);
      await deps.audit.record({
        actorId: actor.userId,
        action: "document.read",
        documentId: doc.id,
        tenantId: doc.tenantId,
        decision: "ALLOW"
      });
      return bytes;
    }
  };
}
```

**Đây là pseudocode kiến trúc, không phải thư viện có thể triển khai ngay.** Một hệ thống thật cần xác thực actor/context bằng cơ chế runtime, giới hạn kích thước file, xử lý streaming, audit failure, kiểm soát classification, response header, cache, ký URL, biến động quyền và resource version theo chính sách.

Điều cốt lõi: **chỉ public secure document reader tới các entrypoint**, không inject `ObjectBytesPort` vào mọi controller hoặc business module.

### Một controller mỏng, không tự viết lại security

```ts
app.get("/api/documents/:id/download", async (req, res) => {
  const actor = await requireVerifiedActor(req);
  const documentId = parseDocumentId(req.params.id);

  // Reader là use-case API đã bảo vệ; controller không đụng raw store.
  const data = await documents.read(actor, documentId);
  res.type("application/octet-stream");
  res.setHeader("Cache-Control", "private, no-store");
  res.send(data);
});
```

Header cache ví dụ phù hợp tài liệu riêng tư cần hạn chế lưu tại client; thực tế chọn `Content-Type`, `Content-Disposition`, CSP/`nosniff` và kiểm soát hiển thị tùy định dạng để ngăn nội dung không đáng tin bị diễn giải thành script. **Content header không thay authorization**.

## 8. Hợp đồng secure operation phải rõ hơn tên phương thức

Một contract có thể viết:

```text
Operation: DocumentReader.read(actor, documentId)

Preconditions:
  - actor đã xác thực và tenant context hợp lệ
  - documentId đã parse, không suy diễn quyền từ ID
  - metadata thuộc phạm vi actor và có nguồn tin cậy
  - policy document.read trả ALLOW
  - document còn ở trạng thái có thể đọc

Postconditions khi thành công:
  - chỉ nội dung của document được cấp quyền được trả
  - không phát link/public cache ngoài hợp đồng
  - audit theo chính sách và correlation ID

Postconditions khi từ chối:
  - không có byte/link/capability trái quyền được cấp
  - không có tác dụng phụ nhạy cảm phát sinh
  - phản hồi không tiết lộ metadata nếu chính sách không cho phép

Failure behavior:
  - thiếu identity, policy timeout hoặc dữ liệu không nhất quán
    không trở thành ALLOW
```

Một raw adapter có hợp đồng khác:

```text
Operation: ObjectBytesPort.get(storageKey)

Assumptions:
  - caller đã được cấp capability kỹ thuật phù hợp
  - storageKey là khóa nội bộ được chuẩn hóa
  - adapter có credential/permission tối thiểu

Guarantees:
  - lấy byte từ key được chỉ định hoặc báo lỗi
  - không tự đưa ra quyết định document.read theo user
```

Tách contract giúp tránh hiểu lầm “một object tồn tại trong storage thì được phép trả cho request”.

## 9. Raw operation nên nằm ở đâu?

Một cấu trúc module tham khảo:

```text
document/
  application/
    authorized-document-reader.ts
    share-document-usecase.ts
  domain/
    document.ts
    document-policy.ts
  ports/
    document-metadata-port.ts
    object-bytes-port.ts
  infrastructure/
    object-storage-adapter.ts
    sql-document-repository.ts
  api/
    document-controller.ts
  composition/
    create-document-module.ts
```

Đây chỉ là gợi ý tổ chức mã. Điều quan trọng:

- API, GraphQL resolver và worker được cấp **use case phù hợp** qua dependency injection.
- Raw adapter chỉ được tạo trong composition root hoặc module sở hữu hạ tầng.
- Interface nội bộ không tự trở thành public REST/gRPC operation.
- Những tác vụ vận hành đặc biệt có secure operation riêng, không dùng “raw fallback”.
- Phạm vi runtime/IAM bảo vệ khi ranh giới mã bị vô hiệu do bug, import nhầm hoặc compromise.

### Không coi `private` hay non-export là security boundary tuyệt đối

Trong TypeScript/JavaScript:

- `private`, `protected`, branded types và export control giúp **tránh dùng sai API trong code bình thường**.
- Chúng không thay được **xác thực và phân quyền runtime**, và không chống được mã độc chạy với cùng quyền process.
- TypeScript types bị xóa khi runtime, có thể bị ép kiểu hoặc bypass bằng JavaScript.
- Nếu user kiểm soát payload, type `AuthorizedRequest` không biến dữ liệu đó thành đã xác minh.

Cần dùng **phân tách process/workload, IAM, database permissions, network policy hoặc capability runtime** khi mô hình đe dọa đòi ranh giới thật.

## 10. Dùng type để thể hiện trạng thái, không dùng type thay kiểm tra quyền

Type-safe API có thể giảm lỗi “quên kiểm tra quyền”, nếu mô hình rõ ai tạo được giá trị đại diện cho quyền.

Ví dụ:

```ts
// Kiểu nội bộ, không được tạo trực tiếp từ JSON client.
declare const authorizedReadBrand: unique symbol;

type AuthorizedRead = {
  readonly documentId: string;
  readonly tenantId: string;
  readonly actorId: string;
  readonly version: number;
  readonly [authorizedReadBrand]: true;
};

async function authorizeDocumentRead(
  actor: Actor,
  doc: DocumentMeta,
  policy: DocumentPolicy
): Promise<AuthorizedRead> {
  const decision = await policy.evaluate({
    actor, action: "document.read", document: doc
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  return {
    documentId: doc.id,
    tenantId: doc.tenantId,
    actorId: actor.userId,
    version: doc.version
  } as AuthorizedRead;
}
```

Đây là **gợi ý giảm sai sót ở compile time**. Chỉ code đáng tin nên tạo giá trị `AuthorizedRead`, và phải gắn giá trị với **đúng actor, resource, action, trạng thái và thời hạn nếu cần**.

**Cảnh báo kỹ thuật:** branded type trong TypeScript **không phải token bảo mật không thể giả**. `as AuthorizedRead` hoặc mã JavaScript có thể tạo một object tương tự. Nếu dữ liệu được chuyển qua HTTP/queue hoặc giữa các process có độ tin cậy khác nhau, phải dùng **chứng cứ có thể xác minh ở runtime**: tra grant từ nguồn đáng tin, token được ký và ràng buộc đúng scope/audience, hoặc policy recheck. Không deserialize JSON thành `AuthorizedRead` rồi tin quyền.

### Tránh “boolean permission” không có ngữ cảnh

```ts
// Mùi thiết kế: không biết ALLOW dành cho object/action nào.
function downloadByKey(key: string, isAuthorized: boolean) { /* ... */ }
```

Nếu caller tự truyền `true`, việc kiểm tra quyền trở thành tùy chọn. Tốt hơn là secure operation **tự đánh giá quyền**, hoặc nhận một grant/capability có nguồn phát hành được xác minh, có scope và thời hạn rõ.

## 11. Object-level authorization phải nằm trong hợp đồng secure API

Trong hệ thống đa tenant, các điều kiện phổ biến gồm:

- Principal hợp lệ và có quan hệ với tenant.
- Action được cấp: `document.read` khác `document.share` hoặc `document.delete`.
- Resource cụ thể thuộc phạm vi ủy quyền.
- Điều kiện owner, membership, ACL, classification và thời hạn grant phù hợp.
- Không vi phạm ràng buộc nghiệp vụ hoặc chính sách cấm.
- Quyết định rõ ràng là `ALLOW`; thiếu thông tin không tự cấp quyền.

### Ma trận chính sách minh họa

| Principal | Resource | Action | Kết quả |
| --- | --- | --- | --- |
| User A tenant A | Tài liệu A1 được chia sẻ cho A | `read` | ALLOW |
| User A tenant A | Tài liệu B1 tenant B | `read` | DENY |
| User A có `read` | A1 | `delete` | DENY nếu thiếu quyền xóa |
| User A là project member | File con nhạy cảm hơn project | `read` | Tùy ACL cụ thể của file |
| Reporting worker A | Bản xuất B | `download` | DENY nếu thiếu authorization hoặc grant |
| System migration job được phê duyệt | Tập tài nguyên đã chỉ định | `migrate` | ALLOW chỉ đúng scope/phạm vi |

Không suy ra “chỉ cần có role admin” là đọc được mọi tenant. Quyền admin có thể chỉ áp dụng cho một project, tenant, chức năng hoặc thời hạn.

### Lọc ngay tại data access

```sql
SELECT id, tenant_id, storage_key, classification, version
FROM documents
WHERE id = $1
  AND tenant_id = $2;
```

`$2` phải đến từ tenant context đã được xác minh ở server. Truy vấn có scope là **lớp giảm rủi ro**, không mặc định thay policy object-level nếu tài liệu có ACL riêng.

## 12. Secure write khác raw write

Đọc dữ liệu không phải rủi ro duy nhất. Một raw operation như `db.update("invoices", id, fields)` cho phép caller sửa những trường ngoài quyền nếu không có guard.

### Anti-pattern: mass assignment

```ts
// CỐ TÌNH SAI: user có thể gửi tenantId, approvedBy hoặc status.
app.patch("/api/invoices/:id", requireLogin, async (req) => {
  return invoiceRepository.update(req.params.id, req.body);
});
```

### Một secure operation có tên theo ý nghĩa nghiệp vụ

```ts
async function changeDraftInvoiceDescription(
  actor: VerifiedActor,
  invoiceId: string,
  description: string
) {
  const invoice = await invoices.findForUpdate(invoiceId);
  if (!invoice) throw new ResourceUnavailable();

  const allowed = await invoicePolicy.evaluate({
    actor,
    action: "invoice.edit_description",
    resource: invoice
  });
  if (allowed !== "ALLOW") throw new AccessDenied();
  if (invoice.status !== "DRAFT") throw new InvalidState();

  // Repository chỉ nhận field cần sửa, không nhận arbitrary body.
  return invoices.updateDescriptionIfVersionMatches({
    id: invoice.id,
    tenantId: invoice.tenantId,
    expectedVersion: invoice.version,
    description: validateDescription(description)
  });
}
```

Trong triển khai thật, **transaction hoặc thao tác có điều kiện** phải gắn kiểm tra trạng thái với bước ghi, để không bị race condition. Cần tránh việc policy được đánh giá trên một snapshot cũ nhưng repository cập nhật một trạng thái đã thay đổi.

### Conditional update minh họa

```sql
UPDATE invoices
SET description = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'DRAFT'
  AND version = $3
RETURNING id, version;
```

Nếu không có hàng được cập nhật, không thử lại bằng câu `UPDATE` ít điều kiện hơn. Hãy báo conflict/not found/denied theo contract và không tiết lộ metadata trái quyền.

**SQL này không tự thực hiện authorization theo actor.** Nó chỉ hỗ trợ bất biến tenant, trạng thái và version khi service đã quyết định action hợp lệ.

## 13. TOCTOU: secure ở thời điểm check nhưng raw ở thời điểm use

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi điều kiện quyền hoặc trạng thái thay đổi giữa lúc kiểm tra và lúc dùng tài nguyên.

Ví dụ:

1. Service kiểm tra A có quyền đọc D lúc 10:00.
2. Quyền A bị thu hồi lúc 10:01.
3. Worker đọc D lúc 10:05 thông qua raw store vì mang theo cờ `authorized=true`.

Một kiểu khác: update tài liệu chỉ được phép khi `status=DRAFT`, nhưng status đổi sang `FINALIZED` trước khi raw write chạy.

### Nguyên tắc xử lý

- Với mutation nhạy cảm, gắn check và update trong transaction, locking hoặc conditional write phù hợp.
- Truyền `version`/`etag` và kiểm tra điều kiện tại điểm ghi; không dùng lại quyết định cũ cho object/phiên bản khác.
- Với job async, chọn **recheck at execution** hoặc **scoped durable authorization** với expiry/revocation rõ.
- Khi tạo signed URL, cân nhắc TTL và chính sách revoke, vì đó có thể là capability cho phép tải không cần gọi lại secure API.
- Với stream dài, xác định chính sách quyền có hiệu lực từ lúc mở stream hay cần kiểm soát thêm; tránh hứa thu hồi tức thì nếu cơ chế không hỗ trợ.
- Với side effect bên ngoài transaction DB, thiết kế idempotency và đối soát, không mặc định rollback local sẽ đảo ngược tác dụng phụ ngoài hệ thống.

**Không cần gọi policy service ở mọi dòng code**, nhưng secure operation phải bảo toàn ngữ nghĩa quyền ở **đúng thời điểm sử dụng** và không mở rộng phạm vi khi quyền hoặc trạng thái đã thay đổi.

## 14. Tách raw DB operation khỏi thao tác nghiệp vụ

Một repository generic `executeRawSql(sql)` có thể hữu ích trong migration hoặc công cụ bảo trì, nhưng nguy hiểm khi được expose cho API người dùng.

| Đường truy cập | Quyền thực tế cần | API phù hợp |
| --- | --- | --- |
| User xem đơn hàng | Chỉ order được phép | `orders.getForActor(actor, orderId)` |
| User sửa mô tả đơn | Chỉ field/state hợp lệ | `orders.changeDraftDescription(...)` |
| Worker lập báo cáo tenant | Dữ liệu báo cáo theo scope job | `reports.readAuthorizedScope(job)` |
| Migration schema | Thay cấu trúc có quyền đặc biệt, phê duyệt | Migration runner riêng, audit và secret riêng |
| Vận hành khẩn cấp | Tác vụ có ticket/scope/TTL | Break-glass operation được kiểm soát |

### Database role là lớp giới hạn raw capability

- API đọc dữ liệu không cần quyền `DROP TABLE`.
- Worker thông báo không cần quyền `UPDATE users.roles`.
- Service tenant A không cần credential đọc toàn bộ tenant nếu kiến trúc cho phép cách ly.
- Migration runner có thể cần quyền cao nhưng không nên dùng cùng credential cho mọi request runtime.
- Role DB và Row-Level Security khi phù hợp giúp giảm hậu quả nếu application quên check.

Một raw adapter có khả năng rộng trong codebase nhưng chạy với **credential giới hạn thực tế** thường có blast radius nhỏ hơn adapter dùng superuser. Dù vậy, quyền DB tối thiểu không loại bỏ nhu cầu authorization theo đối tượng và nghiệp vụ.

### Cẩn trọng với RLS

Trong PostgreSQL, Row-Level Security có thể giới hạn truy vấn theo tenant, nhưng cần xác định role có bị áp policy không, có `BYPASSRLS` hoặc superuser không, và tenant context được đặt bởi nguồn nào.

Nếu một service bị chiếm và tự đặt `app.tenant_id` tùy ý, RLS dựa vào giá trị do chính service truyền không bảo đảm cô lập tuyệt đối trước attacker đã kiểm soát service. Vì vậy thiết kế cần phối hợp **nguồn tenant đáng tin, IAM, DB role, chính sách application và khả năng phân khoang**.

## 15. Secure queue operation khác raw publish

Queue là một raw transport. Gửi message không có nghĩa người gửi được phép tạo side effect tương ứng.

### Anti-pattern

```ts
// SAI: user có thể chọn job type hoặc tenant tùy ý.
await queue.publish(req.body.topic, {
  jobType: req.body.jobType,
  tenantId: req.body.tenantId,
  scope: req.body.scope,
  runAsAdmin: req.body.runAsAdmin
});
```

Nếu một worker có quyền admin tiêu thụ message, raw publish trở thành đường **confused deputy**.

### Secure operation “request export”

```ts
async function requestDocumentExport(actor, requestedIds) {
  const scope = await exportPolicy.authorizeScope({
    actor,
    action: "document.export",
    documentIds: requestedIds
  });
  if (!scope) throw new AccessDenied();

  const job = await jobStore.createAuthorized({
    kind: "TENANT_DOCUMENT_EXPORT",
    requester: actor.id,
    tenantId: scope.tenantId,
    documentIds: scope.documentIds,
    fields: scope.allowedFields,
    expiresAt: scope.expiresAt,
    state: "PENDING"
  });
  await outbox.schedule(job.id);
  return { jobId: job.id };
}
```

Queue chỉ cần mang `jobId` và loại message theo contract. Worker đọc job từ **job store đáng tin**, xác minh scope, quyền và trạng thái khi thực thi rồi mới gọi raw DB/storage. Thông điệp tự khai `runAsAdmin` không là bằng chứng quyền.

### Nếu muốn dùng raw publish trong admin tool?

Một công cụ vận hành có thể cần cơ chế phát message đặc biệt, nhưng nó phải là **tác vụ vận hành riêng** với principal, approval, job type, tenant/đối tượng, thời hạn, audit, quota và giới hạn quyền. Không thêm nút `skipSecurity` vào chức năng thông thường rồi coi đó là ngoại lệ an toàn.

## 16. Secure payment operation khác raw provider API

Một payment SDK có thể cung cấp `refund(paymentId, amount)`. Đây là năng lực kỹ thuật được phép theo credential đối tác. Nhưng không đủ để biết người dùng có được hoàn khoản đó không.

### Secure refund phải kiểm tra điều gì?

- Caller đã xác thực và được phép `payment.refund` trên payment cụ thể.
- Payment thuộc đúng tenant hoặc phạm vi được ủy quyền.
- Giao dịch đủ điều kiện hoàn, chưa hoàn vượt hạn mức.
- Số tiền, tiền tệ và người nhận lấy từ dữ liệu có thẩm quyền, không tin body tự khai.
- Quy trình phê duyệt/SoD khi áp dụng, ví dụ người tạo không tự phê duyệt.
- Idempotency key ổn định khi retry cùng thao tác.
- Trạng thái sau timeout không tự suy ra “chưa hoàn”.
- Kết quả của đối tác được xác minh, ghi nhận và đối soát.

```ts
// Pseudocode business-level operation.
async function requestRefund(actor, paymentId, amountMinor, reason) {
  const payment = await payments.readTrusted(paymentId);

  if (await refundPolicy.evaluate({
    actor, action: "payment.refund", payment, amountMinor
  }) !== "ALLOW") {
    throw new AccessDenied();
  }

  const attempt = await refunds.reserveIfEligible({
    payment,
    amountMinor,
    reason: validateReason(reason),
    requestedBy: actor.id
  });

  return refundProviderAdapter.submitWithIdempotency({
    providerPaymentId: payment.providerPaymentId,
    amountMinor: attempt.amountMinor,
    idempotencyKey: attempt.id
  });
}
```

Đây là thiết kế minh họa; logic hạn mức và điều kiện đặt trong `reserveIfEligible` cần thực hiện bằng transaction hoặc thao tác nguyên tử thích hợp. Một timeout ở provider cần lưu trạng thái chưa xác định/đối soát, không mù quáng gửi một request mới.

**Không đưa `refundProviderAdapter` trực tiếp cho controller**, đặc biệt khi credential của nó có quyền hoàn tiền trên toàn account đối tác.

## 17. HTTP raw client và secure integration adapter

Một HTTP client như `fetch(url)` là raw operation. Nếu service dùng cùng client để gọi API nội bộ và tải callback URL do user cung cấp, dễ hình thành nguy cơ **SSRF và lộ credential**.

### Anti-pattern

```ts
// SAI: user điều khiển đích, service tự gắn credential.
await fetch(req.body.url, {
  headers: { Authorization: "Bearer " + privilegedPartnerToken }
});
```

### Một secure adapter nên quyết định

1. Đích API được cấu hình server-side, không từ URL tùy ý của client.
2. Chỉ operation, path, method, payload thuộc hợp đồng được phép.
3. Credential đúng đối tác, môi trường, action, audience và scope.
4. TLS/certificate được xác minh; không tắt kiểm tra khi lỗi.
5. Timeout/deadline, response size, content type, schema và retry có giới hạn.
6. Không chuyển token vào redirect hoặc host mới ngoài phạm vi.
7. Đầu ra được normalize; không mass-assign response vào domain object.
8. Egress/network policy là lớp giảm thiệt hại nếu adapter sai.

```ts
type PaymentIntentInput = {
  amountMinor: number;
  currency: "VND" | "USD";
  merchantReference: string;
  idempotencyKey: string;
};

// Interface chỉ expose hành động đã được định nghĩa.
interface PaymentProviderPort {
  createIntent(input: PaymentIntentInput): Promise<ProviderIntent>;
}

// Implementation giữ fixed origin và key trong môi trường hạ tầng.
```

Nếu sản phẩm thật sự cần callback URL do user đăng ký, đó là **secure operation riêng** với policy quản lý URL, quyền đăng ký, kiểm tra DNS/redirect/đích kết nối, egress worker ít quyền và dữ liệu gửi đi theo contract. Không tái sử dụng client đang mang credential thanh toán.

## 18. Crypto raw primitive khác secure encryption service

Một thư viện mã hóa có thể expose `encrypt(key, iv, plaintext)`. Caller tự chọn thuật toán, khóa, nonce/IV và cách xác minh có thể mắc lỗi nghiêm trọng, dù primitive mật mã đúng.

Một secure encryption operation ở cấp ứng dụng cần xác định:

- Thuật toán và mode đã được đánh giá, phù hợp mục đích; **không tự chế thuật toán**.
- Mã hóa có xác thực (authenticated encryption) khi cần bảo vệ bí mật và toàn vẹn.
- Khóa được cấp/quản lý qua KMS hoặc hệ thống quản lý khóa phù hợp.
- Nonce/IV được tạo đúng yêu cầu thuật toán và tránh tái sử dụng nguy hiểm.
- Mục đích, tenant, resource, version được ràng buộc qua metadata hoặc authenticated additional data khi phù hợp.
- Quyền decrypt được kiểm tra theo người gọi và tài nguyên.
- Không trả plaintext hoặc secret vào log/cache không được phép.
- Có kế hoạch rotation, re-encryption, thu hồi và xử lý lỗi xác thực ciphertext.

### Hợp đồng cấp cao

```ts
interface SensitiveDocumentCrypto {
  encryptForDocument(input: {
    documentId: string;
    tenantId: string;
    plaintext: Uint8Array;
  }): Promise<EncryptedDocument>;

  decryptForAuthorizedDocument(input: {
    authorizedRead: VerifiedDocumentAccess;
    encrypted: EncryptedDocument;
  }): Promise<Uint8Array>;
}
```

**Quan trọng:** `VerifiedDocumentAccess` phải là bằng chứng quyền đáng tin, không phải một object client có thể tự gửi. Một interface có chữ “Authorized” không tự đảm bảo ai tạo được giá trị đó.

Ví dụ này không cung cấp implementation primitive vì mỗi KMS/SDK có contract khác nhau. Nguyên tắc là **không bắt developer nghiệp vụ tự chọn nonce hoặc khóa** khi secure abstraction có thể cung cấp một lựa chọn đã đánh giá.

### Những trường hợp raw decrypt vẫn cần tồn tại

Migration khóa, khôi phục dữ liệu hoặc công cụ điều tra có thể yêu cầu khả năng đặc biệt. Hãy dùng **workload/role và quy trình riêng**, giới hạn phạm vi, approval khi cần, audit và thu hồi; đừng expose `decryptAny(ciphertext)` cho mọi API chỉ để xử lý ngoại lệ.

## 19. File operation: phân biệt đường dẫn raw và resource được cho phép

`fs.readFile(path)` không hiểu liệu path đó thuộc thư mục của user. Một API nhận `path` từ body rồi truyền thẳng cho filesystem có thể làm lộ file cấu hình, token hoặc dữ liệu tenant khác.

### Tránh nhận raw path khi nghiệp vụ chỉ cần object ID

Thay vì:

```ts
// SAI: request tự chọn đường dẫn server.
await fs.readFile(req.query.path);
```

Nên:

```ts
const actor = await requireVerifiedActor(req);
const attachment = await attachments.authorizeRead({
  actor,
  attachmentId: parseAttachmentId(req.params.id)
});
// Raw path/key phát sinh từ metadata đáng tin và sandbox đúng scope.
return attachmentContent.readVerified(attachment);
```

Phải bảo vệ path normalization, symlink/traversal, file permission, mount, sandbox và TOCTOU theo threat model. Kiểm tra chuỗi `path.startsWith(baseDir)` đơn giản có thể không đủ trước symlink hoặc đường dẫn bất thường; nhiều nền tảng có API/flag mở file an toàn hơn.

Khi dùng object storage, còn cần kiểm tra bucket policy, signed URL TTL, key prefix, cache, replication và backup. **Không tạo public link chỉ vì secure API đã kiểm tra quyền một lần** nếu vòng đời capability không phù hợp với mức nhạy cảm.

## 20. Những điều nên và không nên để caller điều khiển

Một secure abstraction nên nhận đầu vào ở mức **ý định nghiệp vụ**. Caller không được chọn trực tiếp **thực thi bảo mật** của operation.

| Caller có thể đề xuất | Server phải tự quyết định hoặc xác minh |
| --- | --- |
| `documentId` muốn tải | Ownership/tenant, ACL, trạng thái, storage key thực |
| `recipientId` muốn chia sẻ | Người nhận hợp lệ, quyền chia sẻ, permission tối đa |
| Số lượng item export | Tập item được phép, field được xuất, quota |
| Số tiền hoàn theo nghiệp vụ | Hạn mức, amount/currency từ payment, approval |
| Loại báo cáo được yêu cầu | Quyền loại báo cáo, scope dữ liệu |
| Dữ liệu biểu mẫu đã parse | Những field cho phép sửa, domain invariant |
| Callback URL đăng ký | Quyền đăng ký, host/scheme/redirect/egress, phạm vi dữ liệu gửi |
| `jobId` muốn kiểm tra | Owner, tenant, trạng thái và quyền xem kết quả |
| Tài liệu muốn giải mã | Quyền đọc bản rõ, key/algorithm do hệ thống chọn |
| Thanh toán yêu cầu xử lý | Idempotency key ổn định và state transition |

**Không expose các switch như `bypassAuth`, `skipTenantFilter`, `runAsAdmin`, `disableAudit` trong API thường ngày.** Nếu có nhu cầu vận hành hợp lệ, thiết kế một đường đặc quyền riêng với điều kiện chặt thay vì để caller ít quyền tự bật switch.

## 21. “One abstraction to rule them all” cũng có thể nguy hiểm

Một hàm tổng quát:

```ts
performOperation({
  resourceType,
  action,
  tenantId,
  bypassPolicy,
  outputKey,
  sql
});
```

có thể giảm số lượng hàm nhưng khiến caller tự quyết định rất nhiều điều đáng lẽ thuộc về service có thẩm quyền.

Điều này liên quan đến **economy of mechanism**: cơ chế nên đơn giản để kiểm chứng, nhưng “chỉ có một hàm” không đồng nghĩa đơn giản về mặt an ninh. Một API có quá nhiều tham số chế độ, ngoại lệ và quyền có thể phức tạp hơn vài operation rõ ý nghĩa.

### Khi nào nên chia nhỏ?

- Hành động có **chính sách quyền khác nhau**: `read`, `share`, `delete`.
- Ranh giới tin cậy khác nhau: user export và admin export.
- Một đường có quyền runtime hoặc secret mạnh hơn rõ rệt.
- Hậu quả khác nhau: xem báo cáo so với gửi lệnh chuyển tiền.
- Yêu cầu audit, approval, hạn dùng hoặc quota khác nhau.
- Trạng thái nghiệp vụ khác nhau: `draft.edit` so với `finalized.approve`.

### Khi nào có thể dùng chung?

- Pure functions không mang credential hoặc trạng thái người dùng.
- Library kiểm tra schema, mã hóa/serialization chuẩn dùng đúng hợp đồng.
- Policy engine có PEP chặt ở mỗi entrypoint.
- Adapter hạ tầng có identity/scope giới hạn và chỉ expose cho module sở hữu.
- Infrastructure shared nhưng có tenant/resource isolation được kiểm chứng.

**Có thể dùng chung implementation mà vẫn giữ API nghiệp vụ tách biệt.** Không cần nhân bản toàn bộ code để tạo những operation có contract khác nhau.

## 22. Secure operation và capability-based design

Một cách giảm việc truyền raw object ID/privileged flag là dùng **capability**: bằng chứng có phạm vi rõ cho phép thực hiện một hành động trên một tài nguyên cụ thể.

Ví dụ một capability tải tệp có thể gắn:

```text
Resource: document D1
Action: read bytes
Audience: download-service
Subject/grantee: user A hoặc bearer holder theo thiết kế
Expiry: 10 phút
Constraints: version, content disposition, giới hạn sử dụng nếu hỗ trợ
Issuer: trusted capability service
```

Capability có thể là **grant record**, token được ký hoặc signed URL. Mỗi loại có mô hình rủi ro riêng.

- **Grant record:** service kiểm tra trong kho đáng tin; dễ điều chỉnh revoke nhưng cần availability/caching.
- **Signed token:** có thể xác minh offline, nhưng cần key rotation, audience, scope, TTL và revoke strategy.
- **Signed URL:** ai sở hữu URL có thể tải trong phạm vi/hiệu lực. Việc gửi link có thể chuyển quyền cho người nhận khác.

Không dùng capability như “cục JSON có chữ `approved=true`”. Giá trị phải được **cấp bởi cơ chế có thẩm quyền và kiểm chứng tại điểm sử dụng**.

### Giới hạn quyền khi chuyển tiếp capability

Nếu user có quyền đọc D1, một OCR worker chỉ cần đọc nội dung D1 trong job J; không cần quyền đọc D2 hoặc cấp share. Capability cấp cho worker nên **thu hẹp (attenuate)** quyền và có thời hạn.

Raw reader vẫn nằm dưới cơ chế cấp quyền. Nhưng nếu worker có credential có thể đọc mọi bucket bất kể capability, cần xem thêm IAM và ranh giới runtime để giới hạn hậu quả khi worker bị chiếm.

## 23. Không để secure operation bị bypass qua async path

Ngay cả khi HTTP controller chỉ gọi secure API, một worker có thể gọi raw repository trực tiếp:

```mermaid
flowchart TD
    C[Client] --> API[HTTP secure use case]
    API --> Q[Job queue]
    Q --> W[Worker]
    W -. Bypass .-> RAW[Raw DB/storage operation]
    API --> SEC[Secure operation]
    SEC --> P{Policy}
    P --> RAW
```

Để không xảy ra bypass:

1. API xác minh quyền **tạo job**, ghi job record có scope đáng tin.
2. Queue kiểm soát producer/consumer; không coi message là giấy phép.
3. Worker xác minh job identity, trạng thái, scope, quyền tại thời điểm thực thi theo mô hình được chọn.
4. Worker chỉ dùng raw adapter **sau** khi các điều kiện được thỏa.
5. Credential worker giới hạn theo nhiệm vụ; không dùng DB admin chỉ để tiện.
6. Job replay, DLQ và admin console phải giữ cùng bất biến.
7. File/output có đường tải được bảo vệ riêng.

### Một ví dụ fail-open cần tránh

```ts
// CỐ TÌNH SAI: mất policy trở thành cho phép.
async function mayExport(job) {
  try {
    return await policy.canExport(job);
  } catch {
    return true;
  }
}
```

Khi policy không phản hồi, worker phải **không thực thi thao tác cần quyền** cho tới khi có căn cứ cho phép, hoặc chuyển sang trạng thái chờ/reject theo hợp đồng. Retry có giới hạn và xử lý sự cố không được thay thế bằng quyền admin.

## 24. Secure operation có thể có nhiều entrypoint, nhưng phải giữ một bất biến

Một hành động nhạy cảm thường được gọi từ:

- REST controller.
- GraphQL resolver.
- Admin console.
- Webhook.
- Queue/worker.
- Scheduled job.
- CLI/migration.

Không phải tất cả phải dùng cùng HTTP middleware. Nhưng **mọi đường có thể thực hiện cùng tác dụng bảo mật** phải duy trì điều kiện quyền và bất biến tương đương.

### Tổ chức được khuyến nghị

```mermaid
flowchart LR
    REST[REST Controller] --> USE[Authorized Use Case]
    GQL[GraphQL Resolver] --> USE
    CMD[CLI có principal được kiểm chứng] --> USE
    WORK[Worker với job grant] --> USE
    USE --> POL[Policy/domain invariants]
    POL --> DB[Scoped repository]
    DB --> STORE[(DB / Object storage)]
```

Một scheduler thực hiện **system-owned cleanup** có thể có use case và identity riêng; nó không cần giả mạo một user. Nhưng cũng không được cho user gửi message tùy ý để biến scheduler thành công cụ xóa mọi dữ liệu.

### Hợp đồng exception rõ

Nếu cần migration dữ liệu không thể chạy qua user-facing use case, thiết kế:

- Migration executable hoặc workload riêng.
- Credential quyền đặc biệt chỉ cấp trong khoảng cần thiết.
- Kế hoạch phạm vi, change review và backup/rollback phù hợp.
- Audit thao tác thực tế.
- Không expose đường bypass vào API công khai.
- Xóa/thu hồi credential và quyền tạm sau khi xong.

“Chỉ dùng trong nội bộ” không đủ để coi raw operation là an toàn nếu bất kỳ service bị chiếm nào đều có thể gọi nó.

## 25. Fail securely và mô hình lỗi của abstraction

Một secure API cần phân biệt **bị từ chối** với **không thể xác minh**. Cả hai đều không dẫn tới thực thi side effect trái phép, nhưng có thể dẫn tới phản hồi/giám sát khác nhau.

| Trạng thái | Ngữ nghĩa | Hành vi |
| --- | --- | --- |
| Principal thiếu/không xác thực | Không biết caller hợp lệ | Từ chối, không truy cập dữ liệu nhạy cảm |
| Policy trả `DENY` | Caller không có quyền | Từ chối, không side effect |
| Policy trả `INDETERMINATE` hoặc timeout | Chưa xác minh được quyền | Không thực thi, báo lỗi/chờ an toàn |
| Resource không tồn tại hoặc ngoài scope | Không được cấp nội dung | `404`/`403` theo policy, không lộ metadata trái quyền |
| Domain invariant không thỏa | Hành động không hợp lệ về nghiệp vụ | Không thực hiện, báo trạng thái thích hợp |
| Version conflict | Dữ liệu đổi trước khi ghi | Không bỏ check; thử lại quy trình hợp lệ nếu cần |
| Raw DB/storage lỗi | Không thể hoàn tất tác vụ | Không tuyên bố thành công, tránh lộ stack trace |
| External side effect chưa rõ sau timeout | Không biết thao tác đã xảy ra chưa | Dùng idempotency/reconciliation, không gửi lại tùy tiện |
| Audit bắt buộc gặp lỗi | Tùy chính sách/rủi ro | Không bỏ audit và giả thành công khi đó là điều kiện bắt buộc |

### Mẫu kết quả policy

```ts
type AuthorizationDecision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; errorCode: string };

function assertAllowed(decision: AuthorizationDecision) {
  if (decision.kind !== "ALLOW") throw new AccessDenied();
}
```

Trong hệ thống thật, `INDETERMINATE` thường nên được log/giám sát khác `DENY` để vận hành xử lý sự cố. Nhưng không được dùng một lỗi kỹ thuật làm lý do cấp quyền.

## 26. Observability không nên biến raw data thành đường lộ thông tin

Ngay cả khi secure operation đúng, debug logging có thể ghi:

- Access token, API key, session cookie.
- Raw SQL query kèm dữ liệu nhạy cảm.
- Full body tài liệu hoặc CSV export.
- Signed URL, KMS plaintext hoặc private key.
- Nội dung PII từ request/response bên thứ ba.

Nên ghi:

```text
requestId / traceId
actor hoặc workload identity đã xác minh
action và resource ID/scope tối thiểu
policy decision và version khi phù hợp
operation outcome, latency, lỗi được phân loại
jobId / audit event ID nếu chạy bất đồng bộ
```

Không để một cơ chế log/raw dump được phép đọc bởi nhóm ít quyền trở thành đường truy cập dữ liệu mà secure API đã chặn. Quyền xem log, retention và masking cũng là một phần của thiết kế.

## 27. Kiểm tra security boundary bằng dependency graph

Hãy vẽ đường **caller → secure API → raw API → tài sản** và bổ sung tất cả đường tắt.

```mermaid
flowchart TD
    USER[User/tenant] --> REST[REST/GraphQL]
    REST --> SEC[Authorized service]
    SEC --> POLICY[Policy + domain]
    POLICY --> RAW[Raw adapter]
    RAW --> DATA[(Data/side effect)]
    ADMIN[Admin tool] --> ADMSEC[Privileged operation có approval]
    ADMSEC --> RAW
    WORKER[Worker] --> JOB[Trusted job authorization]
    JOB --> RAW
    LEGACY[Legacy endpoint] -. Nguy cơ bypass .-> RAW
    DIRECT[Direct storage/DB path] -. Nguy cơ bypass .-> DATA
```

Đối với từng cạnh, kiểm tra:

1. Caller có thể **gọi** đường đó không?
2. Có thể **điều khiển input có thẩm quyền** như tenant, role, key, SQL, URL, job type không?
3. Mỗi điểm dùng credential gì, có thể truy cập rộng tới đâu?
4. Raw operation có thể được gọi từ đường khác trước khi policy chạy không?
5. Khi đã deny, còn side effect nào chưa được ngăn không?
6. Nếu entrypoint bị chiếm hoàn toàn, IAM/data boundary có giới hạn tác động không?
7. Ai có quyền sửa dependency injection, role, policy hoặc deployment để mở đường bypass?

Một biểu đồ dependency source code **không đủ**: cần kiểm tra cả quyền runtime, queue, đường storage, control plane và các script vận hành.

## 28. Kiểm thử contract: điều gì chứng minh secure hơn raw?

Không có một unit test duy nhất có thể chứng minh toàn bộ kiến trúc an toàn. Cần nhiều lớp test.

### 28.1. Unit test cho secure operation

- Actor có quyền trên object được đọc đúng.
- Actor sai tenant bị từ chối.
- Cùng tenant nhưng thiếu quyền trên object riêng bị từ chối.
- Action `read` không suy ra `delete`/`share`.
- Resource sai trạng thái hoặc classification bị chặn.
- Policy `INDETERMINATE` không dẫn tới raw read/write.
- Tenant và storage key lấy từ nguồn đáng tin.
- Kết quả chỉ chứa field trong quyền.

### 28.2. Integration test với adapter thật hoặc mô phỏng hợp đồng

- Credential worker không đọc được bucket/secret ngoài phạm vi.
- DB role không sửa bảng hoặc field không cần thiết.
- RLS/query scope không rò tenant khi connection pool tái sử dụng.
- Signed URL chỉ cấp khi được phép, đúng TTL/đối tượng.
- Job chưa được ủy quyền không tạo file hoặc gửi lệnh thanh toán.
- Retry/idempotency không tạo side effect lặp.
- Error path không biến lỗi thành `ALLOW`.

### 28.3. Architecture / static tests

Có thể bổ sung quy tắc trong build hoặc review:

- Không import raw storage/DB/payment adapter từ controller, resolver và business module không được phép.
- Không có method công khai `skipAuth`, `runAsAdmin`, `executeRawSql` trong user-facing API.
- Dependency injection của raw adapter chỉ xuất hiện ở composition root được phép.
- Những API có tên `authorized` có test contract thể hiện quyền thật.
- Migration/admin path có package, credential và quyền triển khai riêng.
- Không có key/capability dài hạn hardcode trong source.

**Giới hạn:** test tĩnh có thể bị phá vỡ bởi runtime reflection, dynamic import, thay deployment hoặc quyền hạ tầng. Chúng giúp developer tránh sai sót, không thay các kiểm thử runtime.

## 29. Ma trận kiểm thử đường bypass

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User A đọc tài liệu A1 đúng quyền | Thành công, dữ liệu hợp lệ |
| User A thay `documentId` sang tài liệu tenant B | Không có byte/link/capability của B |
| User A gửi `storageKey` trực tiếp | Controller không expose raw get theo key |
| User A có `read` nhưng gọi `delete` | Bị từ chối theo action |
| GraphQL resolver truy cập tài liệu con | Gọi secure reader/policy đúng resource |
| Worker nhận message export giả | Không gọi raw DB/storage khi job thiếu grant |
| Queue replay job hết hạn | Không dùng quyền cũ sai phạm vi |
| Admin tool dùng raw adapter không qua ticket | Bị chặn bởi policy/IAM theo thiết kế |
| Policy service timeout | Không có raw read/write hoặc side effect mới |
| Cache chứa response admin và user gọi cùng object | Không trả field ngoài quyền user |
| Object đổi tenant/trạng thái trước mutation | Transaction/version ngăn ghi sai |
| User tự đặt `isAdmin=true` | Không biến thành privileged operation |
| Service ít quyền cố gọi raw payment refund | Không có quyền gọi/credential |
| Callback URL trỏ mạng nội bộ | Secure HTTP adapter/egress từ chối |
| Crypto decrypt sai resource/tenant | Không trả plaintext |
| DB role notification worker thử tạo grant | DB từ chối |
| CI/CD user plane cố deploy privileged worker | Control plane từ chối |
| Signed URL cũ sau hết hạn | Không còn tải được theo cơ chế capability |
| Hệ thống có lỗi giữa external side effect và commit | Có idempotency/đối soát, không nhân đôi |
| Luồng hợp lệ sau refactor | Vẫn hoạt động với hiệu năng và dữ liệu đúng |

**Quan trọng:** phải kiểm tra **trạng thái cuối ở database, queue, storage, provider và audit**, không chỉ HTTP status. Một endpoint trả `403` sau khi đã enqueue job trái quyền vẫn vi phạm contract.

### Gherkin minh họa

```gherkin
Scenario: Raw storage không là public operation
  Given user A đã xác thực nhưng không được đọc document B
  When A cố gọi endpoint download với documentId của B
  Then secure reader không trả dữ liệu B
  And không có signed URL hợp lệ cho B được phát hành

Scenario: Không có quyền thì không gọi raw adapter
  Given policy trả DENY cho user A trên document D
  When A yêu cầu tải D
  Then raw object adapter không được gọi để trả D cho A
  And request được ghi nhận phù hợp

Scenario: Worker không bypass secure export
  Given message job J không có bản ghi ủy quyền hợp lệ
  When export worker nhận J
  Then worker không thực hiện raw query lấy dữ liệu
  And không tạo file export chứa dữ liệu nhạy cảm

Scenario: Policy lỗi thì không fail open
  Given policy service không xác minh được quyền invoice.approve
  When actor gửi yêu cầu approve
  Then hóa đơn không đổi trạng thái APPROVED
  And không có event approval được phát hành

Scenario: Domain invariant giữ hiệu lực ở entrypoint mới
  Given invoice I đã FINALIZED
  When một GraphQL resolver gọi secure updateDescription
  Then operation từ chối
  And raw update không sửa invoice I

Scenario: Tài khoản ít quyền không dùng raw refund
  Given payment worker chỉ có quyền đọc trạng thái
  When worker cố gọi refund provider API
  Then workload credential bị từ chối theo policy
  And không có giao dịch hoàn tiền được tạo
```

## 30. Review quyết định kiến trúc qua một ADR

**Bối cảnh:** SaaS tài liệu có REST, GraphQL, export worker và support tool. Legacy controller và worker từng truy cập trực tiếp `ObjectBytesPort` bằng credential có phạm vi rộng. Một số đường tải dựa trên ID mà không kiểm tra object-level authorization.

### ADR minh họa

```text
Title:
  Expose secure document operations, isolate raw storage access.

Security invariant:
  No entrypoint returns document bytes or valid download capability
  unless the requester has permission for that document and action.

Decision:
  - All user-facing reads call AuthorizedDocumentReader.read.
  - Document metadata/tenant scope comes from trusted server-side data.
  - Policy evaluates actor + action + resource + context.
  - Raw blob adapter is internal; controllers and resolvers do not import it.
  - Worker uses trusted job record and execution authorization.
  - DB/storage workload identity follows least privilege.
  - Download output remains private or has scoped short-lived capability.
  - Policy failures deny execution; no admin fallback.
  - Migration/incident operations have a separate scoped privileged path.
  - Audit covers actor, operation, scope and outcomes.

Alternatives:
  A. Every controller remembers to call checkPermission.
  B. Expose raw store but require caller boolean isAuthorized.
  C. Secure operations as the normal module API + isolated raw adapters.

Chosen:
  C, because A/B leave caller-controlled bypass paths.

Trade-offs:
  More contracts and tests; less accidental bypass,
  clearer API semantics and reduced blast radius.

Acceptance:
  Cross-tenant ID, direct storage key, fake queue job, policy timeout,
  role revoke, data state change and privileged tool misuse are denied;
  valid reads and exports still work.
```

ADR phải ghi rõ **cơ chế enforce thực tế**. Nếu raw adapter còn được expose qua một HTTP service dùng chung mà tất cả workload có thể gọi, việc chuyển sang “tên class nội bộ” chưa giải quyết bypass.

### Đánh đổi cần được thừa nhận

| Quyết định | Giá trị | Chi phí/rủi ro |
| --- | --- | --- |
| Một secure use case chung cho REST/GraphQL | Chính sách nhất quán | Phải thiết kế context/contract tái sử dụng |
| Raw adapter nội bộ | Giảm việc vô tình gọi bypass | Cần đường đặc biệt cho migration/maintenance |
| Tách identity cho privileged operation | Thu hẹp blast radius | Quản trị nhiều credential, deployment hơn |
| Đưa authorization vào điểm thực thi | Không phụ thuộc UI/middleware | Tăng độ trễ hoặc nhu cầu cache policy phù hợp |
| Dùng policy decision cache | Giảm latency | Cần key/TTL/invalidation theo principal/action/resource |
| Data-layer RLS/role | Phòng vệ khi logic ứng dụng lỗi | Phải test quyền DB, pool và tenant context |
| Capability ngắn hạn | Download hiệu quả | Khả năng thu hồi và lộ link cần được thiết kế |

Không cần tạo một microservice cho mỗi secure operation. Trong một monolith, module boundaries và quyền DB hợp lý có thể đủ theo threat model. Trong môi trường xử lý dữ liệu đặc biệt nhạy cảm, có thể cần tách process, account cloud hoặc credential hạ tầng.

## 31. Lộ trình refactor raw API đang bị dùng rộng

### Bước 1 — Kiểm kê raw operation hiện hữu

Tìm những nơi sử dụng `getObject`, `executeRaw`, `updateAny`, `publish`, `refund`, `decrypt`, `fetch` và các phương thức tương đương. Xem cả HTTP/gRPC, worker, scheduler, GraphQL, support script và CI/CD.

Không chỉ dựa vào search tên hàm; dynamic dispatch, stored procedure hoặc SDK wrapper khác có thể tạo đường tương đương.

### Bước 2 — Phân loại người gọi và hành động

Ghi lại:

- Caller/principal hoặc workload identity.
- Hành động nghiệp vụ và đối tượng.
- Quyền hiện tại của caller so với credential raw adapter.
- Tenant, owner, trạng thái và đặc điểm dữ liệu.
- Những đường không cần thiết có thể loại bỏ.
- Thao tác vận hành có chủ đích cần một contract đặc quyền riêng.

### Bước 3 — Viết bất biến và negative tests trước

Ví dụ: “User A không thể đọc tệp tenant B dù biết `documentId` hoặc `storageKey`”. Có test cho REST, GraphQL và worker. Với side effect, kiểm tra không có dữ liệu/transaction trái phép.

### Bước 4 — Tạo secure API có ngữ nghĩa nghiệp vụ

Đặt tên theo **action + resource**, nhận context đáng tin, thực thi policy và domain invariant, giới hạn raw call. Tránh chuyển nguyên request object hoặc cờ `skipPolicy` vào tầng nội bộ.

### Bước 5 — Siết quyền raw adapter

Thu hẹp import/dependency và quyền runtime. Đổi DB/service account, storage IAM, queue ACL và secret mapping nếu cần. Chứng minh các đường cũ không còn dùng credential quá rộng.

### Bước 6 — Di chuyển từng entrypoint

Chuyển REST trước, sau đó GraphQL, worker, CLI/admin tool; hoặc theo mức rủi ro. Không để một đường cũ tồn tại vô thời hạn mà không có owner và thời hạn xóa.

### Bước 7 — Xóa bypass và khả năng raw không cần thiết

Xóa public route/feature flag, vô hiệu hóa credential legacy và quyền đã dư. Không chỉ thêm secure facade nếu các đường raw cũ vẫn hoạt động.

### Bước 8 — Kiểm thử và quan sát sau thay đổi

Kiểm tra chức năng hợp lệ, policy deny, credential mismatch, tenant leak, TOCTOU, latency, audit và recovery. Nếu cần rollback, kế hoạch rollback **không được mở lại quyền toàn hệ thống không kiểm soát**.

## 32. Những ngộ nhận thường gặp

**“Raw operation nguy hiểm nên phải cấm hoàn toàn.”** Raw I/O và SDK operation là thành phần cần thiết. Vấn đề là **ai được gọi, bằng quyền nào, trong điều kiện nào**.

**“Hàm có tên `secureGet` thì đã an toàn.”** Tên không thay authorization, trust-boundary validation hoặc test side effect.

**“TypeScript private/brand khiến caller không thể giả quyền.”** Compile-time constraint giúp chống lỗi lập trình, không thay token/grant hoặc kiểm tra runtime.

**“Middleware JWT đã xử lý quyền ở mọi nơi.”** JWT hợp lệ chứng minh danh tính theo hợp đồng, không tự cho phép đọc mọi document, xóa mọi object hoặc hoàn tiền.

**“Đã xác minh tenant ở controller rồi, repository có thể dùng raw key.”** Worker, GraphQL hoặc endpoint khác có thể bypass controller. Secure operation phải giữ hợp đồng quyền khi tái sử dụng.

**“Có RLS nên không cần secure operation.”** RLS có thể hạn chế dữ liệu nhưng không tự hiểu workflow duyệt tiền, approval, action hoặc file xuất ngoài DB.

**“Nếu raw operation chỉ trong private subnet thì không có rủi ro.”** Workload nội bộ có thể bị chiếm, token/secret bị lộ hoặc actor gọi gián tiếp qua queue/proxy.

**“Dùng UUID dài hoặc signed URL bất kỳ là đủ.”** UUID không là quyền. Signed URL là một capability cần scope, TTL, bảo vệ và mô hình thu hồi phù hợp.

**“Worker có quyền DB admin để xử lý mọi job nên cứ tin message.”** Đây là đường confused deputy. Worker cần xác minh job và dùng identity giới hạn.

**“Khi policy timeout, gọi raw method để không gián đoạn.”** Đây là fail-open, biến mất quyền thành khả năng không bị kiểm soát.

**“Tách raw và secure thành hai package là đủ.”** Nếu runtime vẫn dùng một credential toàn quyền và đường raw còn được expose, ranh giới không có hiệu lực.

**“Một generic CRUD API đơn giản hơn mọi secure operation.”** Generic CRUD có thể khiến caller đổi những trường không thuộc quyền và làm mờ các điều kiện nghiệp vụ.

**“Code bảo mật là trách nhiệm riêng của team security.”** Người thiết kế use case, data layer, worker và infrastructure đều phải hiểu contract và điểm thực thi.

## 33. Tình huống thực hành

### Tình huống A — Raw file download

Một controller đã có `requireLogin` nhưng gọi `storage.getObject(req.query.key)`. Một user biết object key của tenant khác.

*Yêu cầu:* thiết kế secure operation theo actor, document, action, tenant; chỉ ra nguồn tin cậy của `storageKey` và cách test không lộ byte khi sai quyền.

*Gợi ý:* raw key không phải permission; test phải xác minh không phát hành signed URL sai scope.

### Tình huống B — Generic repository update

`repository.update(table, id, fields)` được sử dụng bởi nhiều API. User có quyền sửa profile và có thể truyền `isAdmin=true` trong body.

*Yêu cầu:* thay bằng operation có field allowlist, quyền theo action, domain invariant và data constraint; không dùng `Object.assign(entity, req.body)`.

### Tình huống C — Worker export toàn hệ thống

User tạo export job với `tenantId` và `isPrivileged`. Worker có credential đọc mọi tenant và gọi raw query.

*Yêu cầu:* xác định confused deputy, thiết kế job record đáng tin, recheck/grant, queue ACL, quyền DB và output storage.

### Tình huống D — Decrypt data

Một service expose `decrypt(ciphertext, keyId)` cho tất cả service nội bộ. Service gửi email chỉ cần đọc tên người nhận nhưng có thể giải mã mọi bí mật.

*Yêu cầu:* đề xuất API theo resource/purpose, workload IAM, key management và cách giảm phạm vi khi một service bị chiếm.

### Tình huống E — Admin bypass tiện lợi

Khi user job lỗi permission, support tool cho phép bấm “Retry as admin”, dùng cùng message và không audit.

*Yêu cầu:* xác định vì sao raw privileged execution không được làm fallback; thiết kế privileged workflow với ticket, scope, expiry và audit.

### Tình huống F — Race condition khi duyệt hóa đơn

Use case kiểm tra hóa đơn `DRAFT` và quyền approver, sau đó gọi raw update. Một request khác sửa amount giữa check và update.

*Yêu cầu:* thiết kế transaction/version/approval gắn với trạng thái; giải thích vì sao một lần policy ALLOW không bảo đảm dữ liệu không đổi.

### Tình huống G — Raw HTTP fetch

Một adapter dùng cùng credential đối tác để gọi API thanh toán và tải bất kỳ callback URL nào do user cung cấp.

*Yêu cầu:* tách secure adapter theo purpose, tránh SSRF, giới hạn egress/redirect, token scope và response validation.

### Tình huống H — Có secure facade nhưng vẫn bypass được

Đội phát triển tạo `AuthorizedDocumentReader` nhưng giữ endpoint `GET /internal/blob/:key` dùng chung token nội bộ. Worker và service tenant khác có thể gọi endpoint này.

*Yêu cầu:* đánh giá liệu secure abstraction đã tạo ranh giới thực chưa; đề xuất loại bỏ endpoint, giới hạn IAM, network, service authz và kiểm thử từ workload ít quyền.

### Tình huống I — Policy cache sai

Service cache `isAllowed[userId] = true` và dùng cho mọi resource/action sau lần đọc tài liệu đầu tiên.

*Yêu cầu:* làm rõ các thuộc tính ảnh hưởng quyết định; thiết kế cache theo principal/action/resource/tenant/policy state và TTL/invalidation.

## 34. Checklist review trước triển khai

1. Đã xác định những raw operation nào có thể đọc dữ liệu, sửa trạng thái, giải mã, cấp quyền, gửi tiền hoặc gọi mạng chưa?
2. Mỗi raw operation có secure business operation tương ứng khi cần không?
3. Secure API có tên/hợp đồng phản ánh **action và resource**, thay vì chỉ có cờ chế độ mơ hồ không?
4. Caller có thể truyền `isAdmin`, `skipAuth`, `rawSql`, `storageKey`, `providerUrl` hoặc những trường có thẩm quyền từ input chưa tin cậy không?
5. Principal, tenant và resource metadata có được xác minh ở server từ nguồn đáng tin không?
6. Policy có đánh giá actor + action + resource + context, và chỉ ALLOW rõ ràng mới thực thi không?
7. Domain invariant như trạng thái, hạn mức, approval và quyền cấp role có được giữ không?
8. Có thể gọi raw adapter trực tiếp từ REST, GraphQL, worker, CLI hoặc một service khác để bypass không?
9. Public exports/DI container/package boundaries có che giấu raw adapter và được bảo vệ bởi IAM/DB thực tế không?
10. Credential của raw adapter có theo least privilege, không dùng admin superuser cho đường bình thường không?
11. Tenant và object scope có được giữ tại query, storage và cache không?
12. Raw write có được gắn transaction/version/conditional update với điều kiện bảo mật khi cần không?
13. Khi policy timeout hoặc trả `INDETERMINATE`, có tuyệt đối không dùng raw fallback không?
14. Job async có nguồn/thời hạn/scope đáng tin và được xác minh tại execution không?
15. Signed URL/token/grant có scope, audience, hạn dùng và khả năng thu hồi phù hợp không?
16. Callback/HTTP adapter có hạn chế đích, credential, redirect, DNS và egress không?
17. Crypto wrapper có dùng primitive chuẩn, quản lý khóa/nonce an toàn và kiểm tra quyền decrypt không?
18. Các đường migration/admin/break-glass có identity, phạm vi, approval/audit riêng không?
19. Người gọi ít quyền có thể sửa control plane/CI/CD để thay identity hoặc policy của raw service không?
20. Cache/log/search/export có tạo đường truy cập dữ liệu ngoài secure operation không?
21. Có unit test cho policy/domain, integration test quyền DB/IAM và test end-to-end đường bypass không?
22. Test từ chối có kiểm tra **không phát sinh byte/file/job/giao dịch/grant trái quyền**, không chỉ HTTP status không?
23. Test có giả định attacker thay ID, tenant, action, token, message và kích hoạt lại thao tác sau revoke không?
24. ADR có giải thích ranh giới secure/raw, điểm enforcement, đánh đổi và rủi ro còn lại không?

## Ghi nhớ

- **Raw operation** là khả năng kỹ thuật; **secure operation** là hành động có điều kiện quyền và bất biến nghiệp vụ rõ ràng.
- **Tách abstraction để làm rõ trách nhiệm, không chỉ đổi tên:** đường thông thường phải đi qua kiểm tra quyền, còn raw adapter phải có phạm vi gọi và quyền runtime phù hợp.
- **Đừng bắt caller tự khẳng định mình đã được cấp phép** bằng cờ `isAuthorized` hay `runAsAdmin`; lấy principal, resource và grant từ nguồn đáng tin.
- **Types, package và interface giúp giảm lỗi lập trình**, nhưng không thay runtime authz, IAM, DB policy và kiểm thử.
- **Secure defaults và complete mediation:** mọi REST, GraphQL, worker, CLI, queue và storage path phải bảo vệ các bất biến có liên quan.
- **Fail securely:** không có ALLOW rõ ràng thì không gọi raw side effect; lỗi hạ tầng không là lý do nâng quyền.
- **Phòng vệ chiều sâu:** data-layer scope, role DB/IAM, secret isolation, transaction/idempotency và audit giảm tác động nếu một lớp lỗi.

Hãy đặt câu hỏi cuối trong mọi architecture review: **“Nếu developer bỏ qua secure API và gọi trực tiếp raw operation, điều gì ngăn họ làm được điều đó ở codebase và runtime, và test nào chứng minh tài nguyên vẫn an toàn?”** Câu trả lời phải chỉ ra **hợp đồng, điểm thực thi, quyền hạ tầng và bằng chứng kiểm thử**, không chỉ là một phương thức có tiền tố `secure`.
