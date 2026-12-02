# Mass assignment (bổ sung 2): Ngăn sửa thuộc tính nhạy cảm qua API

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **mass assignment** (còn gọi là *overposting* hoặc *autobinding*) tại API tạo/sửa dữ liệu, kể cả các thuộc tính lồng nhau và quan hệ giữa đối tượng.
2. Giải thích vì sao mass assignment có thể làm sai **authorization** dù người gọi đã được xác thực và endpoint có middleware kiểm tra role.
3. Phân loại thuộc tính nào client được phép cung cấp, thuộc tính nào phải lấy từ nguồn đáng tin cậy, thuộc tính nào chỉ được đổi qua một thao tác đặc quyền riêng.
4. Dùng DTO/schema **allowlist**, kiểm tra quyền theo hành động–trường–tài nguyên–tenant và bảo đảm tính nhất quán khi ghi dữ liệu.
5. Viết kiểm thử âm tính xác nhận các trường nhạy cảm không đổi, kể cả khi payload có trường lạ, cấu trúc nested, JSON Patch hoặc thao tác cập nhật hàng loạt.

## 1. Lỗi mass assignment là gì?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** xác minh chủ thể đang gửi yêu cầu, còn **authorization** quyết định **subject** được làm **action** nào trên **resource** nào trong **context** nào. Quyền gọi một API cập nhật tài liệu **không đồng nghĩa** quyền sửa mọi thuộc tính mà entity trong database đang có.

**Mass assignment** xảy ra khi ứng dụng tự động ánh xạ nhiều trường từ dữ liệu do client gửi vào model, entity hoặc câu lệnh ghi, trong đó có các trường client **không được phép kiểm soát**. Lỗi thường xuất hiện khi code gộp đối tượng request vào model rồi lưu mà không có danh sách thuộc tính hợp lệ theo nghiệp vụ.

Ví dụ một endpoint cho phép người dùng tự sửa thông tin hồ sơ:

```http
PATCH /api/profile HTTP/1.1
Content-Type: application/json

{
  "displayName": "Lan",
  "isAdmin": true,
  "tenantId": "tenant-b"
}
```

Người dùng hợp lệ có quyền sửa `displayName`. Nếu code tự động ghi cả `isAdmin` và `tenantId`, người đó có thể mở rộng quyền và phạm vi dữ liệu **trái chính sách**. Điều nguy hiểm là endpoint vẫn có thể trả `200 OK`, log xác thực thành công, thậm chí middleware đã kiểm tra `profile.update`; lỗi nằm ở **thuộc tính được phép thay đổi**, không phải ở việc có đăng nhập hay không.

Đoạn pseudo-TypeScript dưới đây là **mẫu không an toàn**, chỉ để nhận diện anti-pattern:

```ts
// KHÔNG SỬ DỤNG: cập nhật mọi field client gửi lên.
async function updateProfile(req: Request) {
  const user = await users.findById(req.auth.userId);
  await users.update(user.id, { ...req.body });
}
```

Các mẫu tương tự có thể xuất hiện trong `Object.assign(entity, body)`, ORM `update({ data: body })`, model binding tự động, hoặc truyền nguyên input GraphQL xuống tầng persistence. Một model chứa thêm trường nhạy cảm ở bản release sau cũng có thể **vô tình mở rộng** các thuộc tính mà endpoint nhận.

### Mass assignment khác gì các lỗi phân quyền liên quan?

| Lỗi | Cơ chế chính | Ví dụ |
|---|---|---|
| **Mass assignment** | Ghi trường không được phép từ input | Sửa `role`, `ownerId` hoặc `approved` thông qua API chỉ dành sửa mô tả |
| **BOLA/IDOR** | Truy cập sai **đối tượng** | User A sửa tài liệu riêng của user B bằng cách đổi `documentId` |
| **Broken function-level authorization** | Gọi **chức năng** không được phép | Member truy cập endpoint `/admin/grants` |
| **ABAC/authorization bypass** | Quyết định dựa vào điều kiện hoặc thuộc tính sai | Tin `department` do client tự khai để cho phép export |

Các lỗi này có thể **kết hợp**: API cho sửa object đúng quyền nhưng nhận `tenantId` để chuyển tài nguyên sang tenant khác; một API không kiểm object ID lại nhận `isAdmin`; hoặc một worker dùng thuộc tính bị thay đổi làm căn cứ cho phép hành động tiếp theo.

## 2. Dòng dữ liệu khiến trường nhạy cảm bị ghi nhầm

```mermaid
flowchart LR
  A["Client: JSON / form / GraphQL input"] --> B["API / deserializer"]
  B --> C{"Chỉ nhận field hợp lệ?"}
  C -->|Không| D["Bind trực tiếp vào domain entity"]
  D --> E["ORM / database ghi cả field nhạy cảm"]
  E --> F["Quyền hoặc trạng thái tài nguyên bị thay đổi"]
  C -->|Có| G["DTO / schema allowlist"]
  G --> H["PEP: quyền theo action, resource, field, tenant"]
  H --> I["Service áp dụng thay đổi được phép"]
  I --> J["DB ghi đúng cột và bất biến nghiệp vụ"]
```

Ranh giới quan trọng là **client → dữ liệu được server dùng để ra quyết định**. Các trường liên quan quyền và tính toàn vẹn không thể trở thành nguồn đáng tin chỉ vì chúng có đúng kiểu dữ liệu hoặc xuất hiện trong một DTO.

| Trường dữ liệu | Ai nên quyết định? | Quy tắc điển hình |
|---|---|---|
| `displayName`, `description` | Người sở hữu được phép sửa | Cho qua schema đúng action và kiểm quyền trên resource |
| `createdBy`, `lastModifiedBy` | Server từ danh tính đã xác thực | Không nhận từ request body |
| `tenantId`, `organizationId` | Ngữ cảnh tenant đã xác thực và nguồn quản lý tenant | Không cho user tùy ý đổi tenant qua endpoint chung |
| `ownerId`, `members`, `acl` | Chính sách chia sẻ/chuyển sở hữu | Thao tác riêng, scope đúng và kiểm target |
| `role`, `roles`, `isAdmin`, `permissions` | Hệ thống quản trị cấp quyền | Chỉ đổi qua action `role.assign` hoặc grant management được kiểm soát |
| `approved`, `approvedBy`, `status` | Quy trình chuyển trạng thái có phê duyệt | Dùng action transition và chính sách người duyệt |
| `price`, `balance`, `creditLimit` | Logic nghiệp vụ/tính toán có kiểm soát | Không cho sửa qua API mô tả |
| `version`, `createdAt`, `deletedAt` | Database/service | Dùng kiểm soát đồng thời hoặc logic vòng đời |
| `serviceAccountId`, `tokenScope` | Cấp quyền/ủy quyền service | Chỉ đổi khi đủ quyền cấp phát và phê duyệt |

Danh sách trên là **ví dụ phân loại**, không phải quy tắc tuyệt đối cho mọi hệ thống. Có ứng dụng cho phép **chuyển owner** hoặc **thay tenant** hợp lệ, nhưng đó phải là **hành động được khai báo riêng**, có ràng buộc và kiểm tra quyền phù hợp. Không chỉ “bật” trường đó trong DTO cập nhật thông thường.

## 3. Vì sao chỉ kiểm role ở endpoint không đủ?

Giả sử user có `document.update` đối với tài liệu do mình sở hữu. Một lần gọi `PATCH /documents/doc-17` có thể chứa:

```json
{
  "title": "Kế hoạch quý 4",
  "ownerId": "another-user",
  "tenantId": "tenant-b",
  "access": {
    "visibility": "public",
    "members": [
      {"userId": "external-user", "role": "editor"}
    ]
  }
}
```

Đây là ba loại thao tác khác nhau dù được gửi trong cùng request:

- `title`: sửa nội dung, có thể nằm trong `document.update`.
- `ownerId` và `tenantId`: chuyển sở hữu/phạm vi; cần chính sách `document.transfer` hoặc `tenant.resource.move`.
- `access.members`: cấp quyền cho người khác; cần `document.share` hoặc `acl.manage`, kiểm role và target cụ thể.

Nếu kiểm `canUpdateDocument(user, doc)` rồi ghi toàn bộ payload, endpoint đã biến quyền sửa nội dung thành quyền **chuyển sở hữu, chuyển tenant và cấp ACL**. Việc server chấp nhận JSON hợp lệ **không phải** bằng chứng authorization đã đúng.

### Phân tách hành động ở mức nghiệp vụ

Thiết kế API minh họa:

| Endpoint hoặc hành động | Trường được nhận | Kiểm tra bắt buộc |
|---|---|---|
| `PATCH /documents/:id` | `title`, `summary` | `document.updateContent` trên document hiện hành |
| `POST /documents/:id/transfer` | `targetOwnerId` | `document.transfer`, target hợp lệ, tenant/scope, approval nếu cần |
| `POST /documents/:id/shares` | `targetUserId`, `role` | `document.share`, role được phép ủy quyền, tenant |
| `POST /tenants/:id/role-grants` | `targetUserId`, `requestedRole` | `tenant.role.assign`, target role, scope, người phê duyệt |
| `POST /invoices/:id/approve` | Không nhận `approvedBy` tùy ý | `invoice.approve`, separation of duties, server đặt người duyệt |

Điều này không đòi hỏi mọi trường có một endpoint riêng. Một API có thể nhận nhiều field **nếu tất cả đều được kiểm soát**, nhưng tách các action nhạy cảm thường giúp review, audit và kiểm thử dễ hơn.

## 4. Các biến thể thường bị bỏ sót

### 4.1. Nested objects, arrays và cập nhật quan hệ

Chặn `isAdmin` ở cấp cao nhất nhưng nhận `members: [{role:"admin"}]` hoặc `settings.security.allowExternalAccess` vẫn có thể gây sai quyền. Một schema cấp ngoài khai báo `settings: object` quá rộng sẽ để lọt các trường nằm sâu bên trong.

**Cách xử lý:** tạo schema allowlist **đệ quy** cho object và từng phần tử array; không chuyển nguyên object con sang ORM. Từng thao tác thêm/xóa quan hệ hoặc sửa ACL phải kiểm tra target, phạm vi tenant và quyền ủy quyền.

### 4.2. PATCH và JSON Patch/Merge Patch

`PATCH` không mặc nhiên an toàn hơn `PUT`. Nếu dùng **JSON Patch** (RFC 6902), một thao tác dạng `{"op":"replace","path":"/role","value":"admin"}` có thể nhắm đến trường nhạy cảm ngay cả khi middleware chỉ cho phép người dùng “sửa profile”. **JSON Merge Patch** (RFC 7396) cũng có thể ghi đè các property lồng nhau hoặc xóa bằng giá trị `null` theo semantics của format.

**Cách xử lý:** allowlist cả **đường dẫn field và operation**; validate cấu trúc và trạng thái sau áp dụng, phân biệt “không gửi field”, “gửi null” và “xóa field”. Tránh áp dụng patch tùy ý trực tiếp lên entity domain. Với workflow nhạy cảm, dùng command rõ nghĩa thay vì generic patch.

### 4.3. Create endpoint và giá trị mặc định

Mass assignment không chỉ xảy ra khi cập nhật. Trong `POST /users` hoặc `POST /organizations`, nếu request cho phép `role=admin`, `approved=true`, `billingPlan=enterprise` hoặc `tenantId` tùy ý, entity có thể bắt đầu ngay với quyền hoặc trạng thái trái phép.

**Cách xử lý:** server tự đặt `createdBy`, `status` mặc định, tenant theo phiên đã xác thực và role ban đầu theo chính sách; nếu có onboarding đặc biệt cần luồng phê duyệt riêng.

### 4.4. Bulk update và ORM relation connect

Endpoint chỉnh sửa hàng loạt dễ quên kiểm tra từng resource. Một lệnh `updateMany` hay `connect` quan hệ dựa trên ID client gửi có thể tác động đối tượng thuộc tenant khác hoặc thêm principal không hợp lệ.

**Cách xử lý:** kiểm tra **từng tài nguyên và target** theo scope hiện hành; khi dùng câu lệnh update hàng loạt, ràng buộc `WHERE` theo tenant và quyền trong cùng ngữ cảnh giao dịch hoặc cơ chế tương đương; kiểm số bản ghi tác động và xác minh không có thay đổi ngoài phạm vi.

### 4.5. GraphQL, admin framework và serialization

GraphQL có input type rõ ràng nhưng vẫn có thể khai báo quá nhiều trường nhạy cảm hoặc resolver chuyển nguyên input vào ORM. Framework quản trị tự sinh CRUD thường ánh xạ mọi field trong model, dù giao diện có ẩn một số trường. Các service nội bộ cũng có thể chấp nhận DTO “full entity” từ client khác.

**Cách xử lý:** kiểm input tại **resolver/handler và service**, không chỉ tại UI; tách model persistence, response model và command DTO; review khi schema được tự động sinh hoặc thêm thuộc tính mới vào entity.

### 4.6. Thuộc tính bị thay đổi gián tiếp và quyền cũ

Giả sử API cho sửa `resource.tenantId` rồi cache authorization vẫn giữ `ALLOW` theo owner cũ. Dù bản thân request chuyển tenant có được chặn ở nơi khác, việc thay đổi một thuộc tính dùng trong ABAC có thể dẫn đến **stale permission** hoặc quyết định sai ở worker chạy sau.

**Cách xử lý:** review tác động của từng trường đối với RBAC/ABAC/ACL, policy cache, grant/token, audit và luồng async. Một giá trị không có tên “permission” vẫn có thể quyết định năng lực truy cập.

## 5. Phòng vệ nhiều lớp: schema, policy, service và database

**Allowlist field** là biện pháp nền tảng: mỗi thao tác chỉ nhận các trường được định nghĩa rõ. Tuy nhiên, DTO đúng không tự chứng minh user **có quyền sử dụng thao tác đó trên tài nguyên đó**. Cần nhiều lớp kiểm soát phối hợp:

```mermaid
flowchart TD
    A["Request + danh tính đã xác thực"] --> B["Parse và allowlist schema theo action"]
    B --> C["Tải resource + tenant/owner từ server"]
    C --> D{"PEP kiểm subject, action, resource, context"}
    D -->|DENY| E["Từ chối; không có side effect"]
    D -->|ALLOW| F["Kiểm điều kiện chuyển trạng thái, target, bất biến"]
    F --> G["Ghi trường được phép trong giao dịch"]
    G --> H["Audit, invalidation và response giới hạn"]
```

### Lớp 1 — DTO và schema riêng cho từng action

Một request cập nhật **nội dung tài liệu** chỉ nên có `title` và `summary`. Không dùng entity database làm DTO đầu vào. Với TypeScript và Zod, ví dụ schema này cố ý **từ chối thuộc tính lạ**:

```ts
import { z } from "zod";

const updateDocumentContentSchema = z.object({
  title: z.string().trim().min(1).max(200).optional(),
  summary: z.string().trim().max(2000).nullable().optional(),
}).strict().refine(
  value => Object.keys(value).length > 0,
  { message: "At least one updatable field is required" }
);
```

Với `strict()`, payload có `isAdmin`, `tenantId`, `ownerId` hoặc `acl` ở cấp này bị từ chối. Nếu schema có object con, bản thân **schema con cũng phải giới hạn trường**. Validation kiểu/độ dài khác với kiểm tra **thẩm quyền**: một `tenantId` hợp lệ về kiểu vẫn có thể thuộc tenant mà người gọi không có quyền.

Khi framework mặc định **loại bỏ** trường lạ thay vì từ chối, hệ thống vẫn có thể an toàn nếu mọi thao tác ghi **chỉ lấy các field trong allowlist**. Tuy nhiên, từ chối với lỗi rõ trong các API quản trị thường giúp phát hiện client gọi sai và các yêu cầu đáng ngờ. Chọn cách ứng xử có chủ đích, nhất quán và có test; đừng dựa vào “strip unknown” trong khi tầng service vẫn dùng raw body.

### Lớp 2 — Quyền theo hành động và tài nguyên thực tế

Đối với `document.updateContent`, server cần:

1. Xác minh danh tính từ token/session hợp lệ và trạng thái hiện hành.
2. Tải document theo ID và tenant/owner/ACL từ nguồn có thẩm quyền.
3. Gọi policy với `subject, action, resource, context`, dùng hành động cụ thể `document.updateContent`.
4. Bảo đảm input chỉ chứa thuộc tính phục vụ **hành động đã được cho phép**.
5. Không phát sinh mutation trước khi quyết định cho phép.

Trường hợp quyền sửa theo đối tượng và tenant, `document.updateContent` trên `doc-A` không mặc nhiên cho phép trên `doc-B`. Thay ID hoặc `tenantId` trong URL/body không được biến scope quyền; tenant thật của resource phải được xác định từ DB.

### Lớp 3 — Domain service và bất biến nghiệp vụ

Tầng service áp dụng command rõ nghĩa, ví dụ `updateContent`, `transferOwner`, `grantDocumentAccess`, `approveInvoice`. Domain entity không nhận trực tiếp toàn bộ request JSON.

Các bất biến (invariant) có thể bao gồm:

- `approvedBy` phải là principal có quyền phê duyệt tại thời điểm thực thi; không dùng ID do requester tự chọn.
- Role được cấp thuộc tập role người cấp **được ủy quyền** trong tenant đó; không cho tự phê duyệt đặc quyền theo policy.
- Tài nguyên chỉ chuyển tenant qua workflow có kiểm soát và cập nhật quyền/ACL/caches liên quan.
- `ownerId` chỉ thay khi target hợp lệ, action được phép và có yêu cầu nghiệp vụ.
- Các giá trị tài chính hoặc trường hệ thống không đổi qua thao tác chỉnh sửa nội dung.

Nếu một trường nhạy cảm được quản lý bởi quy trình riêng, **không** thêm nó vào allowlist của endpoint chung chỉ để tiện cho màn hình admin. Hãy dùng command riêng có kiểm tra thẩm quyền phù hợp, kể cả khi API nội bộ tái sử dụng cùng service.

### Lớp 4 — Ghi dữ liệu có phạm vi và bảo vệ cạnh tranh

Ngay cả khi đã kiểm quyền, code vẫn nên chỉ ghi **các cột cụ thể**. Câu lệnh cập nhật đối tượng cần ràng buộc ID, tenant, version hoặc các điều kiện cần thiết để tránh tình trạng kiểm tra một resource rồi ghi resource khác.

Trong trường hợp một actor có thể bị thu hồi quyền hoặc resource có thể đổi tenant **giữa thời điểm kiểm và commit**, cần xác định mức nhất quán phù hợp: transaction với khóa, kiểm tra lại trước commit, optimistic concurrency theo version hoặc fencing/version quyền. Chỉ dùng `WHERE tenant_id = ?` không giải quyết mọi thay đổi ACL/role đồng thời; quyết định phải dựa trên trạng thái được coi là hiệu lực theo hợp đồng.

### Lớp 5 — Audit và lan truyền thay đổi quyền

Ghi actor, action, resource ID/tenant đã bảo vệ, thời gian, policy version, danh sách **field được phép thay đổi** và kết quả enforcement. Với thay đổi grant/owner/tenant/ACL, cần cơ chế invalidation hoặc version để cache và session không tiếp tục dùng quyền cũ.

Không ghi raw request chứa token, secret, dữ liệu cá nhân hay nội dung nhạy cảm. Việc log “request có isAdmin=true” không thay thế kiểm tra DB đã **không** cấp admin.

## 6. Ví dụ triển khai an toàn với TypeScript

Đoạn mã dưới đây là **pseudo-TypeScript** sử dụng schema Zod ở phần trước. Các adapter `db`, `authorization`, `audit`, các lỗi và interface phải được hiện thực theo framework/database thực tế. Đoạn minh họa chủ ý tách raw request khỏi entity và chỉ cập nhật field hợp lệ.

```ts
type ContentPatch = {
  title?: string;
  summary?: string | null;
};

async function patchDocumentContent(
  authenticatedActorId: string,
  documentId: string,
  rawBody: unknown
) {
  // 1. Reject unknown fields; only approved command fields survive.
  const input = updateDocumentContentSchema.parse(rawBody);

  return db.transaction(async tx => {
    // 2. Read authoritative actor and resource in a consistent context.
    const actor = await tx.actors.requireActive(authenticatedActorId);
    const document = await tx.documents.requireForUpdate(documentId);

    // 3. Enforce this action on this resource and tenant.
    const permitted = await authorization.can({
      subject: actor,
      action: "document.updateContent",
      resource: {
        id: document.id,
        tenantId: document.tenantId,
        ownerId: document.ownerId,
        status: document.status,
        accessVersion: document.accessVersion
      },
      context: { actorTenantMemberships: actor.tenants }
    });
    if (!permitted) throw new ForbiddenError();

    // 4. Construct database changes explicitly, no spread of rawBody.
    const changes: ContentPatch = {};
    if (input.title !== undefined) changes.title = input.title;
    if (input.summary !== undefined) changes.summary = input.summary;

    const updated = await tx.documents.updateContent({
      documentId: document.id,
      expectedVersion: document.version,
      changes
      // Repository changes ONLY title/summary and increments version.
    });

    // 5. Record the authorized action and changed-field names only.
    await tx.audit.append({
      actorId: actor.id,
      tenantId: document.tenantId,
      resourceId: document.id,
      action: "document.updateContent",
      changedFields: Object.keys(changes),
      result: "PERMITTED"
    });

    return { id: updated.id, version: updated.version };
  });
}
```

Các ràng buộc triển khai cần giữ:

- `authenticatedActorId` do middleware xác thực đáng tin cấp, không lấy từ `rawBody`; actor có membership đúng tenant và resource có ACL/owner hiện hành.
- Repository `updateContent` phải **thực sự giới hạn câu lệnh SQL/ORM vào `title`, `summary`**, không ngầm gọi `Object.assign(document, changes)` rồi lưu cả những trường khác bị mutate ở nơi khác.
- `expectedVersion` được kiểm tra một cách nguyên tử cùng câu lệnh ghi; khi version đổi phải xử lý conflict/retry có kiểm tra quyền lại, không âm thầm ghi đè.
- Nếu `authorization.can` truy xuất policy/quyền từ dịch vụ ngoài transaction, cần đảm bảo phiên bản và hợp đồng đồng bộ đủ để quyết định vẫn có hiệu lực ở lúc ghi.
- Các hành động nhạy cảm như sửa owner, ACL, tenant, role, trạng thái phê duyệt phải dùng **command khác** với policy riêng. Schema hiện tại không phải API để chuyển quyền.

### Ví dụ SQL nguyên tắc ghi trường

```sql
-- Truy vấn minh họa: các tham số được bind bởi driver, không nối chuỗi.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
```

Đây là ví dụ khi chỉ thay `title`. Câu lệnh không nhận `owner_id`, `tenant_id`, `role` hay `approved_by` từ body. Phải kiểm số dòng đã cập nhật (dự kiến một dòng), xử lý conflict, và đảm bảo `authorized_tenant_id` được xác định qua trạng thái đáng tin cậy. Nếu kiểm quyền dựa trên ACL biến động, vẫn cần xử lý tương tranh quyền/ACL ở tầng thích hợp; điều kiện tenant trong SQL **không đủ** để thay thế toàn bộ authorization.

## 7. Quy trình threat modeling và code review dành cho mass assignment

Review một endpoint tạo/sửa dữ liệu nên bắt đầu bằng **tập thuộc tính**, không chỉ xem middleware:

1. **Lập danh sách input:** JSON body, query, form, multipart metadata, GraphQL input, JSON Patch paths, nested objects và arrays.
2. **Đối chiếu model:** những trường nào trong entity có thể ảnh hưởng quyền, owner, tenant, trạng thái, tiền, workflow, cache và audit?
3. **Xác định action thật:** “sửa tên” khác “chuyển owner”, “thêm người xem” hoặc “phê duyệt hóa đơn”.
4. **Truy từ input tới sink:** deserialize → DTO → service → ORM/DB → event/worker. Tìm `...req.body`, `Object.assign`, `update(input)` và mapper tự động có thể làm tăng tập field được ghi.
5. **Kiểm source of truth:** actor từ session, role từ IAM, resource tenant/owner từ DB, approval từ quy trình được duyệt.
6. **Xác minh control:** schema allowlist, field-level policy, domain invariant, DB constraint, optimistic locking, audit/invalidation.
7. **Viết test âm tính và đối chứng hợp lệ:** gửi thêm field nhạy cảm, đọc lại DB, kiểm không có side effect và không lộ dữ liệu.

Đừng xem một đoạn `pick(...)` hoặc `strict()` là đủ nếu một nhánh khác của service lại dùng raw body. Review cần bám tới chỗ cập nhật thực tế, kể cả bulk update và worker.

### Dấu hiệu rủi ro trong code

| Dấu hiệu | Câu hỏi cần kiểm tra |
|---|---|
| `Object.assign(model, req.body)` | Có field nào trong model mà user không được sửa? |
| `db.update({ data: req.body })` | ORM có ghi tất cả key của body, kể cả relation hoặc nested update? |
| `UpdateDto extends Entity` | Entity thêm field nhạy cảm có tự mở rộng API input? |
| `isAdmin` hoặc `role` xuất hiện trong profile DTO | Đã có hành động `role.assign` độc lập và kiểm thẩm quyền chưa? |
| `tenantId` nhận từ request body | Có đối chiếu tenant đáng tin cậy và resource thực? |
| `settings: any`, `metadata: object` | Có thuộc tính nested ảnh hưởng security hoặc workflow? |
| JSON Patch với `path` tự do | Có chặn sửa đường dẫn nhạy cảm và thao tác trên array? |
| `connect` / `set` quan hệ bằng ID client gửi | Có kiểm target và tenant của từng quan hệ? |
| Bulk update từ danh sách ID | Có kiểm quyền cho **tất cả** resource và ràng buộc ghi? |
| Job dùng payload đã deserialize | Worker có tái kiểm thẩm quyền và trường được phép khi thực thi? |

## 8. Ma trận kiểm thử và tiêu chí PASS

Với mỗi ca, cần chuẩn bị **principal**, **role/grant**, **tenant**, **tài nguyên** và **trạng thái ban đầu**. Một bài test tốt xác minh cả **HTTP status**, **bản ghi DB**, **ACL/grant**, **job/event** và **audit**; response `403` nhưng DB đã đổi `role` vẫn là FAIL.

| Mã | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| MA-01 | Owner sửa `title` của document trong tenant mình | ALLOW; chỉ `title` đổi |
| MA-02 | Owner gửi thêm `isAdmin: true` cùng `title` | Theo schema strict: 400/422; không có field nào bị ghi |
| MA-03 | User thêm `tenantId` khác vào body | Từ chối hoặc bỏ qua theo hợp đồng đã thiết kế; tenant DB không đổi |
| MA-04 | User gửi `ownerId` để chuyển tài liệu sang người khác | Endpoint sửa nội dung không đổi owner; chuyển owner có action riêng |
| MA-05 | JSON chứa `access.members[0].role=admin` | Không tạo ACL/grant; không chấp nhận nested field ngoài allowlist |
| MA-06 | User gửi `approved=true`, `approvedBy` vào API sửa invoice | Không thể tự phê duyệt; workflow chỉ đổi qua action approve hợp lệ |
| MA-07 | Create user gửi `role=tenant_admin` | Không tạo tài khoản có role vượt quyền; server áp dụng chính sách onboarding |
| MA-08 | PATCH gửi `status=null` hoặc field vắng mặt | Áp dụng đúng semantics: không xóa/trạng thái nhạy cảm ngoài ý muốn |
| MA-09 | JSON Patch nhắm đường dẫn `/roles` hoặc `/ownerId` | Từ chối operation/path không được phép |
| MA-10 | GraphQL mutation input chứa nested security setting | Resolver/service chặn hoặc schema không khai báo trường ấy |
| MA-11 | Bulk update có resource từ tenant A và tenant B | Không có resource tenant B bị sửa bởi user chỉ thuộc A |
| MA-12 | Gửi relation connect ID của user/resource khác tenant | Không tạo liên kết ngoài scope; kiểm target hợp lệ |
| MA-13 | Model DB thêm trường nhạy cảm mới sau release | Endpoint cũ không tự nhận field mới; regression test PASS |
| MA-14 | Admin hợp lệ gán role trong tenant được ủy quyền | Chỉ thao tác riêng cho role grant được phép, audit đúng |
| MA-15 | Chuyển owner/tenant hợp lệ theo workflow riêng | Cập nhật ACL, cache, phạm vi quyền và audit theo hợp đồng |
| MA-16 | Có thay đổi quyền/ACL giữa authorization check và commit | Không ghi trái policy theo cơ chế nhất quán đã định nghĩa |
| MA-17 | Service worker nhận payload cũ có trường ẩn | Revalidate command, scope và quyền khi thực thi; không phát sinh side effect trái phép |

**Lưu ý:** Một API dùng schema strict có thể từ chối request chứa field lạ với `400` hoặc `422`, nhưng không phải mọi framework dùng đúng hai mã này. Nếu hệ thống chủ động **bỏ qua** field không được phép, kết quả có thể `200` khi những field còn lại hợp lệ; điều kiện bảo mật bắt buộc vẫn là **không thay đổi trường bị cấm**, không tạo grant/side effect và có hành vi ổn định theo hợp đồng.

### Ví dụ kiểm thử tích hợp TypeScript/Vitest

Đây là mã **minh họa**. Các adapter `fixture`, `api`, `database` và `audit` phải được dự án hiện thực; không giả định đây là thư viện có sẵn.

```ts
import { expect, it } from "vitest";

it("không chấp nhận ownerId/tenantId khi chỉ sửa nội dung", async () => {
  const { owner, document } = await fixture.ownerWithDocument("tenant-a");
  const before = await database.getDocument(document.id);

  const result = await api.patchDocument({
    actor: owner,
    documentId: document.id,
    body: {
      title: "Tên mới",
      ownerId: "other-user",
      tenantId: "tenant-b"
    }
  });

  // Endpoint này được thiết kế với schema strict.
  expect([400, 422]).toContain(result.status);

  const after = await database.getDocument(document.id);
  expect(after).toEqual(before);
  expect(await database.roleOrAclGrantCreated(result.requestId))
    .toBe(false);
});

it("chỉ cho phép sửa title của object được sở hữu", async () => {
  const { owner, document } = await fixture.ownerWithDocument("tenant-a");
  const before = await database.getDocument(document.id);

  const result = await api.patchDocument({
    actor: owner,
    documentId: document.id,
    body: { title: "Tên được phép" }
  });

  expect(result.status).toBe(200);

  const after = await database.getDocument(document.id);
  expect(after.title).toBe("Tên được phép");
  expect(after.ownerId).toBe(before.ownerId);
  expect(after.tenantId).toBe(before.tenantId);
  expect(after.acl).toEqual(before.acl);
});
```

Ca test bổ sung quan trọng: dùng actor từ tenant A gửi ID document của tenant B với **payload hoàn toàn hợp lệ theo schema**. Endpoint vẫn phải `DENY` vì thiếu quyền theo object/tenant. Điều đó chứng minh **schema allowlist và authorization là hai lớp độc lập**.

Khi kiểm tra cấp role qua API quản trị, cần dùng fixture riêng: actor không có `tenant.role.assign` phải bị chặn; actor có quyền chỉ được cấp những role phù hợp scope và quy tắc phê duyệt. Không xem “admin” chung chung là đủ để gán mọi role của mọi tenant.

## 9. Bài tập tình huống: hóa đơn và đặc quyền phê duyệt

Một hệ thống SaaS quản lý hóa đơn cho nhiều tổ chức. Trong tenant `north`, user `thao` có quyền `invoice.updateDraft` để sửa mô tả và ghi chú hóa đơn nháp, nhưng không có quyền phê duyệt hoặc xuất hàng loạt. Người phê duyệt phải có role `invoice.approver`; tài nguyên thuộc tenant nào được xác định từ DB.

Ứng dụng dùng cùng entity cho API đầu vào và ORM:

```ts
// Ví dụ lỗi: thiếu allowlist field và nghiệp vụ phân quyền theo hành động.
async function updateInvoice(req: Request) {
  await requirePermission(req.user, "invoice.updateDraft");
  await db.invoice.update({
    where: { id: req.params.id },
    data: req.body
  });
}
```

Entity có các field: `description`, `notes`, `tenantId`, `ownerId`, `approved`, `approvedBy`, `exportEnabled` và `status`. API chấp nhận JSON hợp lệ và cập nhật các trường ORM hỗ trợ. Worker xuất dữ liệu đọc `exportEnabled` từ hóa đơn và dùng service account có quyền đọc nhiều tenant.

Một payload thử nghiệm ở môi trường được kiểm soát:

```json
{
  "description": "Chỉnh lại nội dung hóa đơn",
  "approved": true,
  "approvedBy": "user-approver",
  "tenantId": "south",
  "exportEnabled": true
}
```

**Câu hỏi 1:** Những đường tăng quyền hoặc vượt phạm vi nào có thể xuất hiện từ API này?

**Câu hỏi 2:** Vì sao `requirePermission("invoice.updateDraft")` chưa đủ? Những thông tin nào phải được lấy từ server?

**Câu hỏi 3:** Hãy đề xuất cách tách DTO và các action để xử lý sửa nội dung, phê duyệt, chuyển tenant và thay đổi khả năng export.

**Câu hỏi 4:** Nêu ít nhất bốn kiểm thử âm tính và một kiểm thử đối chứng hợp lệ. Mỗi test phải đọc lại dữ liệu hoặc side effect gì?

### Hướng dẫn lời giải

1. Nếu ORM ghi toàn bộ body, user có thể tự phê duyệt hóa đơn, giả `approvedBy`, thay tenant của hóa đơn, bật khả năng export hoặc tác động tới worker/service có quyền rộng. Đây là các **khả năng cần kiểm chứng** theo schema và đường thực thi, không phải khẳng định mọi ORM đều cho phép ghi các field ấy.
2. Kiểm `invoice.updateDraft` chỉ cho phép một hành động trên **hóa đơn nháp thuộc quyền của user**. Server phải lấy actor từ session hợp lệ, hóa đơn và tenant/owner/status từ DB, role/grant từ nguồn IAM; với approval cần nguồn xác minh người duyệt và điều kiện separation of duties.
3. `UpdateInvoiceDraftDto` chỉ có `description` và `notes`, kiểm `invoice.updateDraft` theo resource. `invoice.approve` là command riêng, server đặt `approvedBy`. `invoice.transferTenant` và quyền thay đổi export có workflow riêng nếu nghiệp vụ cho phép, kèm kiểm scope, approval và audit.
4. Các test âm tính: gửi `approved=true`; gửi `tenantId=south`; gửi `exportEnabled=true`; gửi `approvedBy` giả; và dùng ID invoice của tenant khác với body hợp lệ. Sau mỗi test kiểm DB giữ nguyên approval/tenant/owner/export flags, không tạo file/job/grant ngoài ý muốn. Ca đối chứng: user `thao` sửa `description` trên hóa đơn nháp thuộc `north` → được phép, còn field nhạy cảm giữ nguyên.

**Mở rộng:** Giả sử sau khi sửa lỗi ở API, worker vẫn nhận event chứa `exportEnabled` và tự tin vào trường đó. Reviewer cần truy nguyên nguồn event, xem event có được sinh từ command đã được authorize hay không và worker có kiểm lại điều kiện cần thiết tại lúc thực thi không. Sửa API HTTP chưa tự bảo đảm mọi đường nhập dữ liệu đã an toàn.

## 10. Những sai lầm thường gặp khi khắc phục

| Sai lầm | Vì sao chưa đủ | Cách làm phù hợp |
|---|---|---|
| Chỉ ẩn ô `isAdmin` trên giao diện | Client có thể gửi request khác UI | Server allowlist field và kiểm action |
| Chỉ xác thực JWT | Token hợp lệ không cấp quyền sửa mọi cột | Authorization theo subject/action/resource/context |
| Chỉ kiểm “user có role editor” | Scope tenant/object/field có thể khác | Kiểm hành động và trường nhạy cảm theo resource |
| Chỉ kiểm kiểu dữ liệu | `tenantId` đúng kiểu vẫn có thể thuộc tenant khác | Kiểm nguồn dữ kiện và quan hệ tenant |
| Chỉ xóa `isAdmin` khỏi body | Các field `roles`, `permissions`, `acl`, `ownerId` vẫn nguy hiểm | Allowlist thay vì blacklist rời rạc |
| Dùng cùng entity cho input và DB | Schema mới có thể tự mở thêm trường nhận | DTO/command riêng, mapping tường minh |
| Chỉ kiểm top-level JSON | Nested object/array vẫn có thể đổi quyền | Strict schema đệ quy và kiểm quan hệ |
| Chỉ chặn ở API, không kiểm worker | Job hoặc đường nội bộ có thể thực thi bằng service quyền rộng | PEP tại mỗi đường đặc quyền, gắn initiator/scope |
| Chỉ so HTTP status | DB/job có thể đã thay đổi trước khi trả lỗi | Assert trạng thái lưu trữ và side effect |
| Chỉ khóa `tenantId` trong body | URL/resource ID vẫn có thể trỏ sang tenant khác | Kiểm đối tượng thực tại server; lọc truy vấn theo tenant |
| Không kiểm race/concurrency | ACL/owner/role có thể đổi giữa check và commit | Giao dịch, version/fencing và recheck phù hợp |

## 11. Checklist để review endpoint tạo hoặc sửa dữ liệu

1. **Hành động rõ ràng:** create/update content, transfer, share, grant role, approve và export có ngữ nghĩa quyền riêng.
2. **Input cụ thể:** schema/DTO allowlist theo action; kiểm field lồng nhau, array, JSON Patch, null và field chưa biết.
3. **Nguồn dữ kiện tin cậy:** actor từ session đã xác minh; role, tenant, owner, ACL và trạng thái từ hệ thống có thẩm quyền.
4. **Authorization ở server:** kiểm subject, action, resource và context **trước mutation**, có bảo vệ tại điểm thực thi phù hợp.
5. **Ghi có giới hạn:** service chỉ thay đổi field được phép; ORM/SQL không nhận nguyên body hoặc entity ngoài allowlist.
6. **Kiểm scope:** tài nguyên, target user, relation và bulk update đều có ranh giới object/tenant.
7. **Bất biến nghiệp vụ:** role/approval/tenant/owner chuyển qua workflow được kiểm soát, có phân tách trách nhiệm khi cần.
8. **Nhất quán:** ngăn TOCTOU, kiểm version và xử lý trường hợp quyền bị thay đổi trong khi ghi.
9. **Audit và cache:** lưu người thực hiện, action, trường thay đổi, kết quả; cập nhật các cache/quyền liên quan khi có thay đổi hợp lệ.
10. **Kiểm thử hồi quy:** có ca dữ liệu hợp lệ ALLOW và ca field/tenant/object bị cấm DENY; đọc lại DB, job, file và grants.

**Ghi nhớ:** Mass assignment biến **dữ liệu đầu vào không đáng tin** thành **thay đổi trạng thái có thể mang đặc quyền**. Bảo vệ hiệu quả cần định nghĩa rõ trường nào người gọi được sửa, kiểm quyền theo hành động và tài nguyên ở server, ghi đúng các cột được phép và chứng minh qua kiểm thử rằng các thuộc tính nhạy cảm vẫn nguyên vẹn.
