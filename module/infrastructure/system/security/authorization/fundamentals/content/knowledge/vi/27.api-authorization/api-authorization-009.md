# Bulk endpoint authorization — Phân quyền an toàn cho API thao tác hàng loạt

> **Chương:** API authorization  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Một lời gọi API chứa nhiều đối tượng **không làm biến mất yêu cầu phân quyền trên từng đối tượng, từng hành động và từng trường dữ liệu**. Server phải kết hợp kiểm quyền trên chức năng bulk với kiểm quyền cho từng item, bảo vệ cả truy vấn, kết quả, giao dịch và tác vụ bất đồng bộ.

Một ứng dụng SaaS có endpoint cho phép lưu trữ nhiều tài liệu một lần:

~~~http
POST /api/tenants/t1/documents/bulk-archive
Authorization: Bearer <user-access-token>
Content-Type: application/json

{
  "documentIds": ["doc42", "doc43", "doc44"]
}
~~~

Trong đó, `doc42` thuộc tenant `t1` và user có quyền cập nhật, `doc43` cũng thuộc `t1` nhưng do một đồng nghiệp sở hữu, `doc44` thuộc tenant `t2`. Nếu backend chỉ kiểm user có role `editor@t1` rồi chạy:

~~~sql
-- SAI: kiểm quyền endpoint một lần, nhưng cập nhật mọi ID.
UPDATE documents
SET status = 'archived'
WHERE id = ANY($requested_ids);
~~~

thì một lô chứa một phần tử hợp lệ có thể trở thành phương tiện **ghi dữ liệu trái quyền trên những phần tử khác**. Đây là dạng **Broken Object Level Authorization (BOLA/IDOR)** trong thao tác hàng loạt. Nếu người gọi còn có thể chọn action quản trị, đổi owner, đổi role hoặc sửa các trường ngoài scope, hệ thống đồng thời có thể mắc **Broken Function Level Authorization (BFLA)** và **mass assignment**.

**Bulk endpoint authorization** là tập quy tắc và biện pháp thực thi bảo đảm một yêu cầu nhiều item chỉ tác động lên **đúng tập tài nguyên mà chủ thể được phép**, với **đúng hành động, phạm vi tenant, thuộc tính và thời điểm**, đồng thời xử lý một cách rõ ràng sự thất bại của một hoặc nhiều item.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt authorization ở **cấp endpoint/bulk operation** với authorization **cấp từng item**.
- Mô hình hóa `subject – action – resource – context` cho từng phần tử, kể cả nhiều tenant.
- Quyết định hợp đồng **all-or-nothing**, **partial success** hoặc **async job** và xử lý response tránh tiết lộ resource.
- Chống BOLA, BFLA, mass assignment, cross-tenant, duplicate IDs, TOCTOU và race conditions.
- Thiết kế PEP/PDP/PIP/PAP, permission naming, per-item policy, deny-by-default và filter field.
- Viết code TypeScript/SQL có guard, transaction, version và audit/outbox.
- Bảo vệ list/export/search, worker, retry, idempotency, cấp/thu hồi quyền hàng loạt.
- Xây dựng ma trận kiểm thử, bài tập tình huống và checklist triển khai production.

## 1. Một request bulk không phải một quyền chung

Đối với API một tài liệu:

~~~text
subject = u17
action = document.archive
resource = doc42
context = { tenant:t1, status:draft }
~~~

Đối với bulk API, không nên mô hình hóa authorization chỉ là:

~~~text
subject = u17
action = document.bulkArchive
resource = tenant:t1
=> PERMIT cho tất cả IDs trong body
~~~

Quyết định đúng có **hai cấp**:

~~~text
Cấp 1 — chức năng:
  u17 có quyền gọi document.bulkArchive ở scope t1 không?

Cấp 2 — từng tài nguyên:
  u17 có quyền document.archive trên doc42 không?
  u17 có quyền document.archive trên doc43 không?
  u17 có quyền document.archive trên doc44 không?
~~~

Cấp 1 có thể kiểm giới hạn về hoạt động hàng loạt, tổ chức, quota, MFA hoặc cấp độ nghiệp vụ. Cấp 2 phải kiểm owner/ACL/role/project, tenant, state, legal hold và action trên **từng document cụ thể**.

**Một PERMIT đối với `doc42` không thể tái sử dụng cho `doc43` hoặc `doc44`**, dù chúng xuất hiện trong cùng JSON và có format ID giống nhau.

## 2. Ví dụ xuyên suốt: dữ liệu hai tenant

Giả sử:

~~~text
Tenant t1:
  u17: member active, editor của project p1
  u18: member active, viewer của project p1
  u19: owner doc43, member active
  u20: tenant_admin (không tự có mọi quyền tài liệu)

Tenant t2:
  u17: viewer, không có quyền archive
  u30: owner doc44

Documents:
  doc42: tenant=t1, project=p1, owner=u17,
         status=draft, locked=false, version=8
  doc43: tenant=t1, project=p2, owner=u19,
         status=draft, locked=false, version=5
  doc44: tenant=t2, project=p1, owner=u30,
         status=draft, locked=false, version=3
  doc45: tenant=t1, project=p1, owner=u17,
         status=approved, locked=true, version=12
  doc46: tenant=t1, project=p1, owner=u17,
         status=draft, legalHold=true, version=6
~~~

Policy giả định cho `document.archive`:

1. Actor active và có tenant membership active.
2. Actor là owner hoặc editor trong project của **đúng document**.
3. Document có `status=draft`, `locked=false`, `legalHold=false`.
4. Với thao tác bulk, actor có thêm `document.bulkArchive` theo scope.
5. Không dùng quyền `viewer` để archive, không lấy role t1 áp cho t2.
6. Những hành động đổi owner hoặc xóa vĩnh viễn dùng action riêng.

### Ma trận từng item

| Item | Kết quả cho u17 | Lý do |
|---|---|---|
| `doc42` | PERMIT | Owner/project editor, t1, draft, không khóa |
| `doc43` | DENY | Không sở hữu và không là editor p2 |
| `doc44` | DENY | Resource t2, u17 chỉ là viewer t2 |
| `doc45` | DENY | Approved và locked |
| `doc46` | DENY | Có legal hold |

Lô `[doc42, doc43, doc44]` **không có một kết quả hoàn toàn duy nhất** cho mọi hợp đồng; còn phụ thuộc API chọn all-or-nothing hay partial success. Nhưng bất kể hợp đồng nào, **doc43 và doc44 không được bị archive trái quyền**.

## 3. PEP phải kiểm cả chức năng và từng item

Một thiết kế dễ sai:

~~~ts
// KHÔNG AN TOÀN: chỉ kiểm role cấp tenant.
if (actor.roles.includes("editor")) {
  await archiveMany(input.documentIds);
}
~~~

Ngay cả khi `archiveMany` ràng buộc `tenantId=t1`, nó vẫn có thể thay `doc43` của người khác trong t1. Cần:

~~~text
authenticate actor
  -> authorize function document.bulkArchive
  -> parse/canonicalize request IDs, kiểm giới hạn lô
  -> resolve đúng resource + tenant + state từ DB
  -> authorize document.archive cho từng item
  -> áp transaction hoặc partial execution đúng contract
  -> audit các quyết định và tác động thực
~~~

Cần nhớ:

- **Authentication** xác định subject thật.
- **Function-level authorization** quyết định có được sử dụng chức năng bulk hay không.
- **Object-level authorization** quyết định từng resource trong lô.
- **Field-level authorization** quyết định thuộc tính/transition nào được thay.
- **Tenant isolation** buộc từng item ở đúng scope tin cậy.
- **Context/state policy** có thể DENY riêng từng item.
- **Database/worker enforcement** đảm bảo side effects không vượt quyết định.

## 4. Tại sao bulk endpoint làm tăng rủi ro?

| Đặc điểm bulk | Lỗi phổ biến | Hậu quả |
|---|---|---|
| Nhiều ID trong body | Check ID đầu tiên | ID sau vượt quyền |
| Trộn tenant | Filter sai tenant hoặc không filter | Cross-tenant data mutation |
| Có partial results | Trả lý do chi tiết cho item không nhìn thấy | Enumeration oracle |
| Dùng chung update map | User gửi thêm `ownerId`/`tenantId` | Mass assignment |
| Batch processing | Một quyết định PERMIT dùng cho cả lô | BFLA/BOLA |
| Lô lớn | O(n) PDP calls không giới hạn | Resource exhaustion |
| Transaction dài | Membership/state đổi đồng thời | TOCTOU và lock contention |
| Job queue | Thẩm quyền bị thu hồi trước execution | Stale authorization |
| Retry khi timeout | Side effects lặp | Double archive/grant/payment |
| Tổng hợp/export | Count, snippet hoặc file chứa items cấm | Data leak |
| Admin/service account | Worker có quyền DB rộng | Confused deputy |
| Cascading changes | Một item ảnh hưởng children khác | Thiếu authorization trên hậu quả gián tiếp |

Bulk là **một đặc tính của API contract**, không phải permission mới có quyền bỏ các chính sách của item.

## 5. Hợp đồng all-or-nothing

**All-or-nothing** nghĩa là **toàn bộ lô chỉ commit khi mọi item đều được phép và hợp lệ**.

Ví dụ:

~~~http
POST /api/tenants/t1/documents/bulk-archive

{
  "documentIds": ["doc42", "doc43"]
}
~~~

Nếu `doc42` PERMIT nhưng `doc43` DENY, kết quả:

~~~text
API outcome: NOT_APPLIED
Documents changed: 0
doc42: remains draft
doc43: remains draft
~~~

Ưu điểm:

- Dễ giải thích cho thao tác cần tính nhất quán.
- Không tạo trạng thái lô hoàn tất nửa chừng.
- Phù hợp transfer, bulk ownership change, workflow transitions nhạy cảm.
- Có thể gắn authorization và state transitions trong **một transaction** nếu cùng DB.

Nhược điểm:

- Một item không đủ quyền làm cả lô thất bại.
- Transaction lớn có thể tốn lock và gây contention.
- Với side effects bên ngoài DB, cần điều phối/reconciliation thay vì giả lập transaction toàn hệ thống.

**Điều kiện bắt buộc:** Nếu hệ thống phát hiện lỗi ở item thứ 9 sau khi đã ghi 8 item, phải **rollback** hoặc dùng cơ chế bù có bảo đảm thực sự. Không thể trả `all-or-nothing` trong tài liệu API rồi âm thầm commit 8/9.

### Khi nào phù hợp?

All-or-nothing phù hợp khi người dùng hiểu thao tác là một quyết định duy nhất, cần bất biến xuyên các item, hoặc tránh trạng thái nửa thành công gây nguy hiểm.

## 6. Hợp đồng partial success

**Partial success** cho phép xử lý những item đạt quyền, còn item khác bị từ chối hoặc không hợp lệ.

Ví dụ:

~~~json
{
  "requested": 3,
  "applied": 1,
  "notApplied": 2,
  "results": [
    {"clientItemKey": "a1", "status": "APPLIED"},
    {"clientItemKey": "a2", "status": "NOT_APPLIED"},
    {"clientItemKey": "a3", "status": "NOT_APPLIED"}
  ]
}
~~~

Trong ví dụ, `a1` ánh xạ tới `doc42`, các item còn lại bị từ chối theo policy. Response thật cần thiết kế kỹ về tính nhạy cảm.

**Không nên** trả cho user không có quyền biết object:

~~~json
{
  "documentId": "doc44",
  "exists": true,
  "tenant": "t2",
  "owner": "u30",
  "reason": "USER_NOT_OWNER",
  "title": "Confidential plan"
}
~~~

Đó là **object enumeration / information disclosure**, dù không thực hiện mutation.

### Status code và semantics

- HTTP `200` với per-item statuses là lựa chọn phổ biến nếu request được xử lý thành công ở tầng envelope.
- `207 Multi-Status` là một lựa chọn có semantics gắn với WebDAV; không bắt buộc dùng cho mọi REST API, và client/proxy cần hiểu đúng.
- `202 Accepted` phù hợp khi lô được nhận để xử lý bất đồng bộ, **không đồng nghĩa items đã được phép hoặc hoàn tất**.
- `400` cho request invalid ở cấp envelope, ví dụ JSON lỗi/không đúng schema.
- `401/403` khi actor không xác thực hoặc không có quyền gọi chức năng.
- `404/403` ở cấp object cần có chính sách chống lộ resource existence.
- `409` hoặc một mã conflict rõ nghĩa khi expected version/state không còn hợp lệ.

**Không để HTTP 200 che giấu item-level failures.** Tài liệu API phải giải thích `APPLIED`, `NOT_APPLIED`, `CONFLICT`, retry và tính idempotent của từng phần tử.

## 7. Chọn hợp đồng bằng rủi ro, không tùy tiện

| Loại action | Gợi ý hợp đồng | Lý do |
|---|---|---|
| Bulk archive tài liệu độc lập | Partial hoặc atomic tùy sản phẩm | Mỗi item có thể tự xử lý |
| Bulk grant viewer | Thường cần kiểm từng principal/resource; atomic khi có bất biến | Grant thay quyền truy cập |
| Bulk transfer ownership | Ưu tiên workflow có approval rõ, có thể all-or-nothing | Tác động thẩm quyền quản lý |
| Bulk delete/Purge | Cẩn trọng với atomic, legal hold và recovery | Khó hoàn tác |
| Bulk invoice approval | Cần SoD, state, transaction và audit theo item | Hậu quả tài chính/pháp lý |
| Bulk export | Request được duyệt, tập kết quả chỉ chứa rows allowed | Data exfiltration |
| Bulk notification | Có thể per-item, idempotent | Side effect ngoài DB |
| Tenant migration | Quy trình riêng, staging/reconciliation | Không đơn giản là nhiều UPDATE |

Một API có thể cung cấp hai chế độ như `atomic=true` và `atomic=false` **nếu backend thực sự hỗ trợ an toàn cả hai**. Nhưng client **không được chọn một mode để bypass kiểm quyền**; chỉ chọn semantics kết quả, không thay policy.

## 8. Thiết kế request envelope an toàn

Một DTO minh họa:

~~~json
{
  "operation": "archive",
  "items": [
    {"clientItemKey": "a1", "documentId": "doc42", "expectedVersion": 8},
    {"clientItemKey": "a2", "documentId": "doc43", "expectedVersion": 5}
  ],
  "idempotencyKey": "bulk-arch-2026-11-28-001"
}
~~~

Server cần:

1. **Authenticate actor** và xác định tenant context thật.
2. Reject unknown `operation`; ánh xạ operation sang action policy cố định.
3. Validate kích cỡ payload, schema, item type, ID format và duplicate keys.
4. Không nhận `actorId`, `tenantId`, `ownerId`, `authorized=true` hay `skipAuth` làm bằng chứng quyền.
5. Deduplicate IDs hoặc reject duplicates theo contract được công bố.
6. Giới hạn số items và tổng dung lượng cho mỗi request.
7. Có expectedVersion khi mutation cần optimistic concurrency.
8. Ràng buộc idempotency key với actor, tenant, operation và canonical request body.
9. Resolve resources ở server trước policy; không tin metadata về owner/status do client khai.
10. Không để response per-item cung cấp fields không được phép đọc.

### IDs trùng nhau

Lô:

~~~json
{"documentIds":["doc42","doc42","doc42"]}
~~~

không được vô tình archive cùng tài liệu ba lần, tăng revision ba lần, trừ tiền/quota ba lần hoặc dùng một permission nhiều lần trái contract.

Chọn rõ **reject duplicates** hoặc **dedupe sau canonicalization**. Nếu hệ thống cho `clientItemKey` riêng và cho duplicate resource action, phải định nghĩa idempotency từng item. Với security-sensitive mutations, reject là phương án dễ review.

### Canonicalization

Các ID có thể có khác biệt chữ hoa/chữ thường, encoding, UUID formats hoặc whitespace. Không để các biểu diễn khác nhau của **cùng tài nguyên** vượt kiểm duplicate/quota. Parse về ID chuẩn, tuyệt đối không dùng string concatenation để ghép SQL.

## 9. Tenant isolation cho toàn bộ lô

Một request chỉ định t1 không được làm backend mutate t2:

~~~text
URL: /tenants/t1/documents/bulk-archive
Actor: u17, membership editor t1
Body IDs: doc42@t1, doc44@t2
~~~

Các ranh giới:

- Tenant thật của mỗi resource được lấy từ DB.
- Role/membership phải scoped theo **tenant của resource**, không chỉ URL.
- `projectId=p1` có thể trùng giữa t1 và t2; join phải có `tenant_id`.
- Không được áp policy đã tính cho t1 sang ID thuộc t2.
- Không sử dụng global wildcard tenant cho user request thông thường.
- Cross-tenant administrative operation phải có action, approval và scope riêng; không lén thêm vào bulk API t1.

### Ví dụ query sai

~~~sql
UPDATE documents
SET status = 'archived'
WHERE id = ANY($ids);
~~~

### Ví dụ guard tối thiểu

~~~sql
UPDATE documents
SET status = 'archived'
WHERE tenant_id = $trusted_tenant
  AND id = ANY($ids);
~~~

Câu sau chỉ khắc phục **tenant boundary**, **chưa đủ authorization theo owner/ACL/state**. Không được dừng ở đây.

## 10. SoD và approval không biến mất trong bulk

Một API `POST /invoices/bulk-approve` phải xét:

~~~text
inv42.createdBy = u17
inv43.createdBy = u18
approver = u17
~~~

Dù u17 có role `invoice_approver`, u17 không được tự phê duyệt `inv42` nếu policy SoD cấm. PERMIT `inv43` **không làm `inv42` hợp lệ**.

Với bulk ownership transfer, mỗi transfer có thể cần reviewer độc lập và recipient acceptance. Không thể phê duyệt cả lô chỉ bằng một flag `approved=true` hoặc một quyết định dành cho resource đầu tiên.

Nếu một rule là **non-waivable**, không có mode partial/atomic nào được phép bỏ qua. Nếu policy cho exception được kiểm soát, exception phải gắn đúng actor/action/resource/rule/tenant/time và tiêu hao đúng theo transaction/usage. **Một exception cho item A không được lan sang các item còn lại.**

## 11. Sơ đồ thực thi từ PEP đến database

~~~mermaid
flowchart TD
    A[Client gửi Bulk Request] --> B[PEP xác thực actor]
    B --> C{Có quyền gọi bulk function?}
    C -- Không --> D[DENY envelope]
    C -- Có --> E[Validate IDs size duplicates operation]
    E --> F[PIP resolve từng resource tenant state ACL]
    G[PAP cung cấp policy và mode constraints] --> H[PDP đánh giá từng item]
    F --> H
    H --> I{Atomic hay partial?}
    I -- Atomic --> J{Mọi item được phép?}
    J -- Không --> K[Không mutation]
    J -- Có --> L[Guarded transaction all items]
    I -- Partial --> M[Guarded writes chỉ item PERMIT]
    L --> N[Audit result / outbox]
    M --> N
    K --> N
    D --> N
~~~

**PEP** chặn cả bulk function và action từng item; **PDP** quyết định PERMIT/DENY theo resource, **PIP** tải dữ kiện tin cậy, **PAP** giữ policy/permission/version, và **data layer** thực hiện conditional writes/queries. Kết quả thực thi có thể khác quyết định nếu resource biến đổi trước commit, nên phải ghi outcome tách biệt.

## 12. TypeScript: mô hình authorization cho từng item

Ví dụ dưới đây mô hình hóa quyền `document.archive`. Actor phải có quyền sử dụng chức năng bulk và là owner hoặc project editor, trong khi mỗi document phải là draft, không locked và không chịu legal hold.

~~~ts
type Actor = {
  id: string;
  suspended: boolean;
};

type TenantMembership = {
  tenantId: string;
  userId: string;
  active: boolean;
  canBulkArchive: boolean;
};

type ProjectMembership = {
  tenantId: string;
  projectId: string;
  userId: string;
  role: "viewer" | "editor";
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
  locked: boolean;
  legalHold: boolean;
  version: number;
};

type ArchiveItem = {
  clientItemKey: string;
  documentId: string;
  expectedVersion: number;
};

type ItemContext = {
  tenantId: string;
  membership: TenantMembership | null;
  projectMembership: ProjectMembership | null;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: "ARCHIVE_ALLOWED" }
  | { effect: "DENY"; reasonCode: string };

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode };
}

function decideArchiveItem(
  actor: Actor,
  item: ArchiveItem,
  document: Document | null,
  ctx: ItemContext
): Decision {
  if (actor.suspended) return deny("ACTOR_SUSPENDED");

  const member = ctx.membership;
  if (!member?.active ||
      member.tenantId !== ctx.tenantId ||
      member.userId !== actor.id ||
      !member.canBulkArchive) {
    return deny("BULK_FUNCTION_DENIED");
  }
  if (!document ||
      document.id !== item.documentId ||
      document.tenantId !== ctx.tenantId) {
    return deny("RESOURCE_NOT_ACCESSIBLE");
  }

  const projectMember = ctx.projectMembership;
  const projectEditor = Boolean(
    projectMember?.active &&
    projectMember.userId === actor.id &&
    projectMember.tenantId === document.tenantId &&
    projectMember.projectId === document.projectId &&
    projectMember.role === "editor"
  );
  if (document.ownerId !== actor.id && !projectEditor) {
    return deny("DOCUMENT_PERMISSION_REQUIRED");
  }

  if (document.status !== "draft" || document.locked ||
      document.legalHold) {
    return deny("DOCUMENT_STATE_DENIED");
  }
  if (!Number.isSafeInteger(item.expectedVersion) ||
      item.expectedVersion < 0 ||
      document.version !== item.expectedVersion) {
    return deny("VERSION_CONFLICT");
  }

  return { effect: "PERMIT", reasonCode: "ARCHIVE_ALLOWED" };
}
~~~

### Ranh giới tin cậy

`Actor` phải đến từ authentication; tenant membership, project role, document từ PIP/database; `ctx.tenantId` là tenant đã được xác minh ở server. Body chỉ cung cấp document ID và expected version, **không cung cấp bằng chứng được phép**.

Ví dụ cố ý giới hạn vào owner/project editor. Nếu sản phẩm có direct ACL, ReBAC hoặc classification, phải thêm logic theo policy; không coi `decideArchiveItem` là chính sách tổng quát cho mọi document.

## 13. Validate batch, canonicalize ID và chống duplicate

Một request không giới hạn số lượng có thể khiến PDP/DB quá tải. ID trùng có thể gây side effects lặp, tiêu quota nhiều lần hoặc làm mơ hồ kết quả.

~~~ts
const MAX_ITEMS = 100;

type ParseResult =
  | { ok: true; items: ArchiveItem[] }
  | { ok: false; error: string };

function parseBulkItems(raw: unknown): ParseResult {
  if (!Array.isArray(raw) ||
      raw.length === 0 || raw.length > MAX_ITEMS) {
    return { ok: false, error: "BATCH_SIZE_INVALID" };
  }

  const ids = new Set<string>();
  const clientKeys = new Set<string>();
  const items: ArchiveItem[] = [];

  for (const rawItem of raw) {
    if (!rawItem || typeof rawItem !== "object") {
      return { ok: false, error: "ITEM_INVALID" };
    }
    const r = rawItem as Record<string, unknown>;
    if (typeof r.clientItemKey !== "string" ||
        typeof r.documentId !== "string" ||
        !Number.isSafeInteger(r.expectedVersion) ||
        Number(r.expectedVersion) < 0) {
      return { ok: false, error: "ITEM_SCHEMA_INVALID" };
    }
    const id = parseCanonicalDocumentId(r.documentId);
    if (!id || ids.has(id) ||
        clientKeys.has(r.clientItemKey)) {
      return { ok: false, error: "DUPLICATE_OR_INVALID_ID" };
    }
    ids.add(id);
    clientKeys.add(r.clientItemKey);
    items.push({
      clientItemKey: r.clientItemKey,
      documentId: id,
      expectedVersion: Number(r.expectedVersion)
    });
  }
  return { ok: true, items };
}
~~~

`parseCanonicalDocumentId` là helper minh họa cần có trong triển khai thực. Kiểm schema phải reject unknown fields nếu API dùng strict DTO, bao gồm `actorId`, `tenantId`, `authorized`, `ownerId` hoặc `skipAuth`. Ngoài MAX_ITEMS còn cần byte-size limit, depth limit, rate limit và quota cho request/job.

**Canonicalization phải đi trước deduplication**: các biểu diễn khác nhau của cùng UUID không nên được tính là hai resource riêng.

## 14. TypeScript: kế hoạch all-or-nothing

Không bắt đầu sửa dữ liệu khi mới thấy item đầu PERMIT. Một plan có thể gom quyết định từng item:

~~~ts
type AtomicPlan =
  | { effect: "DENY"; publicCode: string }
  | { effect: "PERMIT"; items: readonly ArchiveItem[] };

function buildAtomicArchivePlan(
  actor: Actor,
  items: readonly ArchiveItem[],
  docs: ReadonlyMap<string, Document>,
  contexts: ReadonlyMap<string, ItemContext>
): AtomicPlan {
  const allowed = items.every((item) => {
    const ctx = contexts.get(item.documentId);
    if (!ctx) return false;
    const document = docs.get(item.documentId) ?? null;
    return decideArchiveItem(
      actor, item, document, ctx
    ).effect === "PERMIT";
  });

  return allowed
    ? { effect: "PERMIT", items }
    : { effect: "DENY", publicCode: "BATCH_NOT_APPLIED" };
}
~~~

**Plan chỉ có giá trị chuẩn bị**, không phải một authorization token vĩnh viễn. Phải kiểm lại tại transaction ghi và rollback nếu kết quả thực tế khác tập đã kiểm.

Cấm anti-pattern:

~~~ts
// SAI: item sau DENY nhưng item trước đã bị mutate.
for (const item of request.items) {
  if (canArchive(item)) {
    await archiveById(item.documentId);
  } else {
    throw new Error("not allowed");
  }
}
~~~

Nếu không nằm trong một transaction rollback đúng, đoạn code không cung cấp atomicity.

## 15. Partial response và chống information oracle

Một API partial thành công có thể trả:

~~~json
{
  "requestId": "req-bulk-42",
  "results": [
    {"clientItemKey": "a1", "status": "APPLIED"},
    {"clientItemKey": "a2", "status": "NOT_APPLIED"},
    {"clientItemKey": "a3", "status": "NOT_APPLIED"}
  ]
}
~~~

Không gửi tên tài liệu, owner hoặc tenant của item mà user không có quyền biết. Một response nguy hiểm:

~~~json
{
  "documentId": "doc44",
  "exists": true,
  "ownerId": "u30",
  "tenantId": "t2",
  "reason": "NOT_OWNER"
}
~~~

Nó trở thành **oracle kiểm tra tài liệu có tồn tại** qua hàng loạt ID.

Những lý do nội bộ có thể phân biệt `RESOURCE_NOT_ACCESSIBLE`, `OBJECT_PERMISSION_REQUIRED`, `DOCUMENT_STATE_DENIED`, `VERSION_CONFLICT`. Public code nên gom các loại không được tiết lộ. Với item actor có quyền xem, có thể trả `CONFLICT` tùy API contract.

**Authorization là bắt buộc ở thời điểm ghi**: `APPLIED` chỉ sau khi database xác nhận mutation commit, không phải khi PDP vừa PERMIT.

## 16. SQL: guarded UPDATE cho một document

Một query minh họa kiểm tenant, owner/project editor, active membership, trạng thái và version:

~~~sql
-- $1 trustedTenantId, $2 actorId
-- $3 documentId, $4 expectedVersion
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.legal_hold = FALSE
  AND d.version = $4
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
      AND m.can_bulk_archive = TRUE
  )
  AND (
    d.owner_id = $2
    OR EXISTS (
      SELECT 1 FROM project_memberships AS pm
      WHERE pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.user_id = $2
        AND pm.role = 'editor'
        AND pm.active = TRUE
    )
  )
RETURNING d.id, d.version;
~~~

Nếu không có row `RETURNING`, không được báo update thành công. Kết quả có thể do thiếu quyền, sai tenant, state/owner đổi hoặc version stale; phân biệt 404/403/409 tùy permission tiết lộ resource.

**Giới hạn:** Một câu lệnh UPDATE chỉ bảo vệ các điều kiện được biểu diễn trong query. SoD, MFA hoặc approval service bên ngoài vẫn phải được PDP và transaction context xử lý. `EXISTS` không tự bảo đảm mọi race với giao dịch thu hồi membership đồng thời; isolation/recheck/locking cần phù hợp security requirement.

## 17. SQL: partial bulk UPDATE với từng expectedVersion

Một query cập nhật chỉ những item thỏa per-item guard:

~~~sql
-- $1 trustedTenantId, $2 actorId
-- $3 documentIds::uuid[], $4 expectedVersions::bigint[]
-- Server đã kiểm hai mảng cùng length, không duplicate,
-- parse ID canonical và giới hạn batch size.
WITH input_items AS (
  SELECT x.doc_id, x.expected_version
  FROM unnest($3::uuid[], $4::bigint[])
       AS x(doc_id, expected_version)
)
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
FROM input_items AS i
WHERE d.tenant_id = $1
  AND d.id = i.doc_id
  AND d.version = i.expected_version
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.legal_hold = FALSE
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
      AND m.can_bulk_archive = TRUE
  )
  AND (
    d.owner_id = $2
    OR EXISTS (
      SELECT 1 FROM project_memberships AS pm
      WHERE pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.user_id = $2
        AND pm.role = 'editor'
        AND pm.active = TRUE
    )
  )
RETURNING d.id, d.version;
~~~

**Lưu ý:** `UPDATE ... FROM` có thể gặp nhiều source rows cho một document khi input duplicate, dẫn đến chọn row source khó đoán. Do đó **reject duplicate IDs trước khi chạy SQL** thay vì dựa vào thứ tự.

Query này minh họa policy owner/project editor, không phải ABAC/ReBAC hoàn chỉnh. Nếu còn conditions bên ngoài DB hoặc nhiều database, phải thiết kế lại việc kiểm nhất quán.

## 18. Atomic bulk transaction và TOCTOU

Đối với all-or-nothing:

~~~text
BEGIN TRANSACTION

1. Kiểm input đã canonicalize, không trùng.
2. Kiểm actor được gọi bulk function.
3. Khóa document rows có thật, sort theo ID ổn định
   để giảm deadlock khi nhiều lô chạy đồng thời.
4. Kiểm đủ số resource được yêu cầu.
5. Kiểm actor/tenant/owner/project role/state/version
   và các ràng buộc hiện hành cho từng row.
6. Nếu một item không đạt -> ROLLBACK.
7. Chạy guarded UPDATE cho đúng tập đã kiểm.
8. Đối chiếu RETURNING IDs/row count khớp toàn bộ lô.
9. Ghi audit/outbox trong transaction.
10. COMMIT; thất bại bất kỳ bước nào -> ROLLBACK.
~~~

Một phần SQL:

~~~sql
BEGIN;

-- Khóa row documents trong một thứ tự ổn định.
SELECT d.id, d.tenant_id, d.owner_id, d.project_id,
       d.status, d.locked, d.legal_hold, d.version
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id = ANY($2::uuid[])
ORDER BY d.id
FOR UPDATE OF d;

-- Service kiểm có đúng N IDs và đủ điều kiện.
-- Nếu sai: ROLLBACK.
-- Sau đó guarded UPDATE như ở mục 17, kiểm đúng N rows.
-- Ghi audit/outbox.
COMMIT;
~~~

Đây là **quy trình minh họa có service kiểm giữa các lệnh**, không phải SQL script chỉ chạy nguyên văn là tự an toàn.

**TOCTOU:** Trong lúc chờ commit, owner, role, tài liệu hoặc policy có thể thay đổi. Lock document rows giúp tránh mutation document đồng thời, nhưng nếu quyền thuộc bảng membership khác hoặc PDP nằm ngoài database thì cần isolation/locking/revision-aware checks phù hợp. Đừng đồng nhất `SELECT FOR UPDATE` trên document với khóa được mọi nguồn quyền.

Với transaction dài, giới hạn batch size và timeout hợp lý. Không âm thầm split thành nhiều commits khi hợp đồng yêu cầu atomic.

## 19. Field-level và mixed-operation bulk API

Một body nguy hiểm:

~~~json
{
  "ids": ["doc42", "doc43"],
  "changes": {
    "title": "Done",
    "ownerId": "attacker",
    "tenantId": "t2",
    "classification": "public"
  }
}
~~~

Nếu dùng `Object.assign(document, changes)` hoặc ORM update object trực tiếp, permission `document.updateTitle` bị nâng thành thay owner/tenant/classification.

Nên có action/DTO riêng:

~~~text
PATCH /documents/bulk-title
  action: document.updateTitle
  input: item ID, expectedVersion, title

POST /documents/bulk-archive
  action: document.archive
  input: IDs, expectedVersions

POST /ownership-transfers/bulk-request
  action: document.ownership.requestTransfer
  workflow: approvals/acceptances riêng
~~~

Nếu cho mỗi item chọn một action khác nhau, **kiểm function permission và field-level permission trên từng action/item**, không kiểm một operation duy nhất ở đầu lô. Reject unknown fields và áp strict schema.

## 20. RLS, ORM và joins không tự làm bulk an toàn

PostgreSQL RLS có thể bảo vệ tenant scope, nhưng **tenant-only policy không đồng nghĩa object-level permission**. Các tình huống dễ thiếu enforcement:

- ORM `updateMany` chỉ có `where tenantId=t1`.
- Raw SQL bỏ qua document owner/project ACL.
- JOIN project by `projectId` mà không join tenant.
- GraphQL mutation đi qua resolver khác repository chuẩn.
- Worker chạy bằng database owner hoặc role có `BYPASSRLS`.
- RLS permissive policies kết hợp bằng **OR** ngoài dự kiến, nới quyền thay vì AND.
- `SELECT` bị lọc nhưng `INSERT/UPDATE WITH CHECK` chưa đủ.
- Search index/warehouse hoặc file storage nằm ngoài PostgreSQL nên không chịu RLS của database.

Data layer nên dùng scope/guard nhất quán, chạy dưới least-privilege DB roles, đặt tenant context transaction-local nếu dùng custom GUC, và kiểm kết quả `RETURNING`.

## 21. Audit item-level decision vs enforcement outcome

Log tổng:

~~~json
{
  "eventType": "authorization.bulk_request",
  "requestId": "req-bulk-42",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.bulkArchive",
  "executionMode": "ATOMIC",
  "requestedCount": 3,
  "authorizedCount": 1,
  "appliedCount": 0,
  "policyVersion": "documents-v4",
  "enforcementResult": "NOT_APPLIED"
}
~~~

Log chi tiết có kiểm soát quyền xem:

~~~json
{
  "eventType": "authorization.bulk_item",
  "requestId": "req-bulk-42",
  "actorId": "u17",
  "action": "document.archive",
  "resourceId": "doc43",
  "decision": "DENY",
  "reasonCode": "DOCUMENT_PERMISSION_REQUIRED",
  "enforcementResult": "NOT_APPLIED"
}
~~~

**PERMIT** là quyết định PDP; **APPLIED** chỉ khi side effect đã được thực thi và commit. Trong atomic mode, nếu rollback, không ghi `APPLIED` cho những item từng PERMIT. Trong partial mode, chỉ ghi `APPLIED` cho items thực sự đã thay đổi.

Không log token, secret, file content hoặc data không cần thiết; audit chi tiết có resource IDs cũng cần bảo vệ theo tenant/auditor scope.

## 22. Bulk job bất đồng bộ: 202 Accepted không phải đã hoàn tất

Khi batch quá lớn, API có thể trả một job:

~~~http
POST /api/tenants/t1/documents/bulk-archive-jobs
Content-Type: application/json

{"documentIds":["doc42","doc43","doc44"]}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job42","status":"QUEUED"}
~~~

`202 Accepted` chỉ có nghĩa request đã được nhận để xử lý, **không nghĩa mọi item PERMIT hoặc đã commit**.

Các điểm cần kiểm:

1. **Enqueue:** Authenticate actor, kiểm permission gọi chức năng bulk, tenant, schema, giới hạn lô, quota.
2. **Worker start:** Verify job provenance, actor/delegation, tenant, action và policy context.
3. **Resolve item:** Lấy resource hiện hành, owner/role/ACL, status và expectedVersion.
4. **Authorize item:** PDP quyết định trên từng resource theo thời điểm/semantics của policy.
5. **Execute:** Guarded database mutation, transaction và idempotency.
6. **Result:** Audit kết quả thực, không ghi APPLIED khi mới PERMIT.
7. **Get job:** Kiểm user được xem job/status/output, không lộ tên tài liệu hoặc lỗi của tenant khác.

Job record ví dụ:

~~~json
{
  "jobId": "job42",
  "requestedBy": "u17",
  "tenantId": "t1",
  "action": "document.archive",
  "itemIds": ["doc42", "doc43", "doc44"],
  "requestedAt": "2026-11-28T10:00:00Z",
  "policyVersionAtRequest": "documents-v4",
  "mode": "PARTIAL",
  "requestId": "req-bulk-42"
}
~~~

**Không coi job payload là authorization token.** Nếu job được gửi từ client qua queue, việc gắn `actorId=u17` trong JSON không chứng minh u17 đã được xác thực. Job cần nguồn tin cậy và sự xác minh tại worker.

## 23. Confused deputy, service account và kiểm quyền tại execution

Một worker có DB role mạnh có thể bị dùng làm **confused deputy** nếu nó tin message được nhận là đủ:

~~~ts
// KHÔNG AN TOÀN: chỉ tin queue payload.
async function handle(job: BulkJob) {
  await db.documents.updateMany({
    where: { id: { in: job.documentIds } },
    data: { status: "archived" }
  });
}
~~~

Khi actor bị thu hồi role sau lúc enqueue:

~~~text
T0: u17 có quyền archive doc42, tạo job42.
T1: Admin thu hồi quyền editor của u17.
T2: Worker xử lý job42.
~~~

Nếu policy đòi quyền còn hiệu lực lúc execute, worker phải **tái kiểm** và guarded write; không dùng cached PERMIT T0. Nếu nghiệp vụ cho một authorization artifact được commit tại T0 duy trì hiệu lực, artifact phải có provenance, scope, TTL, revocation và semantics rõ, không coi mọi request trong queue như vậy.

### Yêu cầu với worker

- Workload identity của worker, quyền DB tối thiểu và hành động rõ.
- Actor gốc hoặc delegated grant có nguồn thẩm quyền.
- Tenant/resource/action/policyVersion trong job record, không tin metadata client tự khai.
- Per-item authorization và recheck khi cần.
- Tenant context DB được gắn cùng transaction; không chạy wildcard tenant mặc định.
- Idempotency và xử lý duplicate messages.
- Không vượt admin/SoD/legal-hold constraints.
- Audit per-item outcome và xử lý lỗi/retry/dead-letter.
- Job status và log cũng có object-level/tenant access controls.

Trong hệ thống có yêu cầu thu hồi quyền tức thì, consistency với graph/permission cache phải được thiết kế; transaction SQL chỉ bảo vệ các điều kiện đang có trong DB của nó.

## 24. Idempotency và side effects bên ngoài database

HTTP clients có thể retry khi timeout và queue có thể giao lại message. Một request lặp có thể làm:

- Tăng `version` nhiều lần.
- Gửi email nhiều lần.
- Tiêu quota hoặc sử dụng approval exception nhiều lần.
- Tạo trùng ACL grants.
- Phát nhiều payment requests hoặc audit events không đúng.

Idempotency key phải được ràng buộc với:

~~~text
authenticatedActorId
trustedTenantId
businessAction
executionMode
canonicalItemIds + expectedVersions + validatedPatch
idempotencyKey
request fingerprint
~~~

Không cho actor khác dùng cùng key để “nhận lại” một kết quả được cấp quyền cho user trước. Không dùng idempotency key làm capability có thể bỏ authentication/authorization.

### Lưu outcome theo item

~~~text
job42/doc42/archive = APPLIED (commit một lần)
job42/doc43/archive = NOT_APPLIED
job42/doc44/archive = NOT_APPLIED
~~~

Retry phải trả kết quả phù hợp với lô ban đầu hoặc xử lý tiếp phần chưa hoàn tất theo contract, không thực hiện lại side effects đã commit.

**Transaction database không tự bao phủ bên ngoài:** email service, object storage, payment provider và remote ReBAC graph. Khi cần, dùng transactional outbox, idempotent consumers, saga/reconciliation và audit. Không tuyên bố all-or-nothing toàn hệ thống chỉ vì một câu SQL COMMIT thành công.

## 25. Bulk read, search và export phải giới hạn tập được phép

Một API bulk read:

~~~http
POST /api/tenants/t1/documents/bulk-read
Content-Type: application/json

{"documentIds":["doc42","doc43","doc44"]}
~~~

Nếu server query tất cả rồi gửi cho client tự ẩn item không có quyền, dữ liệu đã bị lộ. Phải enforce ở repository/query/serializer trước khi trả response.

Tư duy đúng:

~~~text
authorizedSet = tập documents actor được phép xem
visibleItems  = paginate(filter(authorizedSet))
visibleCount  = count(authorizedSet)
exportRows    = authorizedSet AND exportPermission
~~~

Không filter trong memory **sau LIMIT/OFFSET**, vì pagination/count sai và dữ liệu nhạy cảm đã bị tải rộng vào cache/logs.

### Các đường rò

- `totalCount` tính toàn tenant dù user chỉ thấy vài item.
- Search results/snippets chứa title của document restricted.
- Error chi tiết cho biết document ID tồn tại, owner, tenant khác.
- Export CSV chứa column nhạy cảm không xuất hiện trên UI.
- Job result download cho user chỉ biết job ID.

### Export là action riêng

Permission `document.read` không tự cấp `document.bulkExport`. Export cần action-level check, per-row scope, field projection, quota, classification, audit và file storage bảo vệ.

Một flow:

~~~text
actor requests export
 -> PEP kiểm bulkExport ở tenant và policy context
 -> query tập authorized rows
 -> serializer lọc columns phù hợp
 -> worker tạo CSV/ZIP trong storage được bảo vệ
 -> cấp download link ngắn hạn sau kiểm quyền
 -> audit issue/download khi khả thi
~~~

Signed URL là một bearer capability: URL đã cấp có thể còn hiệu lực đến expiry khi ACL bị revoke, trừ khi storage/CDN có cơ chế thu hồi. Sự thật này phải được tính vào SLA thu hồi quyền.

## 26. Bulk share, grant và revoke: kiểm mỗi cặp quan hệ

Một body:

~~~json
{
  "documentIds": ["doc42", "doc43"],
  "targetUserIds": ["u18", "u30"],
  "relation": "editor"
}
~~~

Nó có thể đại diện **bốn mutation**:

~~~text
grant(doc42, u18, editor)
grant(doc42, u30, editor)
grant(doc43, u18, editor)
grant(doc43, u30, editor)
~~~

Mỗi cặp `(resource, target, relation)` phải được kiểm:

- Actor có quyền grant/revoke **relation đó** trên document tương ứng?
- Target là thành viên đủ điều kiện của đúng tenant?
- Grant có làm actor tự nâng quyền?
- Relation `owner`/`admin` có bị cấm trong endpoint share thông thường?
- Có yêu cầu approval/SoD cho một quan hệ đặc quyền?
- Có expiry/quota hoặc giới hạn số thành viên?
- Grant/revoke có tác động đến các quyền kế thừa hoặc thành viên nhóm?
- Khi revoke, consistency của permission cache/graph đáp ứng yêu cầu?

**Cartesian product amplification:** 100 documents × 100 targets tạo **10.000 relation mutations**. Giới hạn không chỉ số document IDs hay target IDs, mà cả **số cặp thực** và chi phí kiểm PDP.

Bulk ownership transfer hoặc bulk administrative role grants nên là **workflow riêng**, không mở bằng cách thêm `relation=owner` vào bulk share DTO.

## 27. Rate limit, quota và batch amplification

Ngay cả khi kiểm quyền đúng trên từng item, một user vẫn có thể gây quá tải nếu API nhận số lượng lớn, hoặc cố dò hàng trăm nghìn IDs.

| Kiểm soát | Vì sao cần |
|---|---|
| Maximum request bytes | Tránh payload khổng lồ |
| Maximum item count | Chặn batch quá lớn |
| Maximum relation-pair count | Chặn 100 × 100 grants mở rộng thành 10.000 mutations |
| Rate limit theo actor/tenant | Ngăn abuse, resource enumeration |
| Concurrent job limit | Giảm backlog/lock contention |
| Per-item PDP cost budget | Không để PIP/graph bị fan-out vô hạn |
| Transaction timeout/lock timeout | Tránh giữ locks lâu |
| Quota theo action/rủi ro | Bulk export cần giới hạn khác bulk read |
| Idempotency | Chặn side effects do retry |
| Metrics/alerts | Phát hiện request bất thường, burst và nhiều DENY |

**Rate limiting không thay authorization.** Một batch chỉ có hai items vẫn có thể lộ dữ liệu nếu item thứ hai ngoài scope; một PDP đúng nhưng cho phép mười triệu items vẫn có thể gặp denial of service.

### Timing và existence side channels

Một attacker có thể so sánh độ trễ giữa danh sách nhiều ID không tồn tại và danh sách chứa ID có thật. Không phải lúc nào loại bỏ hoàn toàn side channels cũng thực tế, nhưng cần tránh lý do lỗi quá chi tiết cho resource không được thấy, không cho phép enumeration không giới hạn, và giám sát tỷ lệ DENY/NOT_APPLIED bất thường.

## 28. Cơ chế fail-closed và các đường bypass

| Đường hoặc lỗi | Nguy cơ | Kiểm soát |
|---|---|---|
| REST endpoint | Chỉ check role cấp endpoint | Per-item policy |
| GraphQL bulk mutation | Resolver khác không gọi PEP | Domain policy dùng chung |
| gRPC internal API | Tin mTLS là đã có quyền user | Service identity + delegated authorization |
| Worker/queue | Tin payload có `authorized=true` | Job provenance + recheck |
| Generic ORM updateMany | Chỉ có `tenantId` filter | Object/state/version guards |
| RLS tenant-only | Mọi object trong tenant được ghi | ACL/action policy thêm |
| Admin console | Super admin tự bypass SoD | Permission chuyên biệt và audit |
| Raw SQL maintenance | Ghi không qua policy | DB roles/change process |
| Export job | Quên field-level permission | Row + column filter |
| Cache final PERMIT | Reuse sau revoke | Revision, invalidation, consistency |
| Count/search result | Tiết lộ số object bí mật | Authorization-aware aggregates |
| Permission service timeout | “Fail open” cho toàn bộ batch | Deny/error, không side effect |
| Retry | Double grant/payment/quota usage | Idempotency + transaction |
| Nested arrays | Cartesian product nổ lớn | Complexity/pair limits |
| Error per-item | BOLA existence oracle | Public generic codes |
| Cross-tenant IDs | Tenant từ URL bị tin tuyệt đối | Trusted resource tenant |

### Failure semantics

Khi PDP/PIP hoặc data layer không trả được dữ kiện cần thiết, không nên “tạm áp dụng batch vì user là admin”. Dùng `DENY` hoặc `ERROR/RETRYABLE` theo policy và contract; **không thực thi side effects trước khi có thẩm quyền đủ**.

Đối với all-or-nothing, một item không chắc chắn phải làm cả transaction không commit. Đối với partial, item đó không được thực thi, đồng thời các item khác chỉ được xử lý khi contract và khả năng độc lập cho phép.

## 29. Ma trận kiểm thử Bulk endpoint authorization

| Tình huống | Kết quả mong đợi |
|---|---|
| Actor không authenticated | 401, không side effect |
| Actor thiếu bulk function permission | 403, không side effect |
| Có bulk permission nhưng không có quyền doc43 | doc43 không bị thay |
| Doc44 thuộc tenant t2 trong request t1 | doc44 không bị thay |
| Editor t1 được dùng như editor t2 | DENY |
| Owner doc42, draft, unlocked | Có thể PERMIT item |
| Member t1 không có object grant | DENY item |
| Document đã approved/locked | DENY item |
| Legal hold trên doc46 | DENY item |
| ExpectedVersion stale | CONFLICT/NOT_APPLIED |
| 3 lần gửi ID doc42 trùng | Reject/dedupe đúng contract, tối đa một hiệu ứng |
| ID có hai biểu diễn cùng một UUID | Detect duplicate sau canonicalization |
| Input trống hoặc vượt MAX_ITEMS | Reject envelope |
| Unknown `ownerId` trong bulk archive | Không thay owner |
| Unknown operation trong body | Reject |
| Một ID invalid ở cuối batch atomic | Không có mutations |
| Atomic có 2 PERMIT + 1 DENY | Rollback/0 commit |
| Atomic có một row đổi version giữa check và write | Không commit batch trái version |
| Partial có 1 PERMIT + 2 DENY | Chỉ item PERMIT có thể APPLIED |
| Partial response cho inaccessible document | Không leak owner/tenant/title/existence |
| Item không thành công nhưng API HTTP 200 | Kết quả item phản ánh NOT_APPLIED |
| 202 Accepted từ async API | Chưa đánh dấu tài liệu hoàn thành |
| User đoán job ID tenant khác | Không đọc job/results |
| Role bị revoke khi job còn queue | Worker recheck theo policy |
| Worker thiếu trusted actor/tenant | Fail closed |
| GraphQL mutation không qua PDP | Integration test phát hiện |
| Raw SQL updateMany chỉ lọc tenant | Test phát hiện object bypass |
| RLS chỉ có tenant guard | Repository vẫn kiểm ACL |
| Bulk export chứa doc restricted | Không xuất item/field cấm |
| Count/search metadata từ unauthorized docs | Không tiết lộ |
| Bulk grant tự thêm owner/admin relation | DENY nếu không có action riêng |
| Target grant thuộc tenant khác | DENY theo policy |
| 20 documents × 20 targets vượt pair limit | Quota/limit được áp |
| Concurrent batch cùng doc | Không lost update, xử lý version conflict |
| Retry cùng idempotency key và same body | Không side effect lặp |
| Reuse key với actor/body khác | Không dùng permission cũ |
| PDP/PIP timeout | Không fail open |
| SQL rollback | Audit NOT_APPLIED, không ghi APPLIED giả |
| Per-item audit | Phù hợp rows đã commit thật |
| Unauthorized item ở đầu/giữa/cuối | Không phụ thuộc vị trí |
| Signed export URL sống sau revoke | Theo TTL/revoke contract |
| Email/payment external side effects | Có outbox/idempotency/saga phù hợp |

### Integration test minh họa

~~~ts
describe("bulk archive authorization", () => {
  it("atomic rollback khi có item không được phép", async () => {
    const before42 = await loadTrustedDocument("doc42");
    const before43 = await loadTrustedDocument("doc43");

    const response = await requestAs("u17", "t1")
      .post("/api/tenants/t1/documents/bulk-archive")
      .send({
        mode: "ATOMIC",
        items: [
          { clientItemKey: "a1", documentId: "doc42",
            expectedVersion: before42.version },
          { clientItemKey: "a2", documentId: "doc43",
            expectedVersion: before43.version }
        ]
      });

    expect([403, 409, 422]).toContain(response.status);
    expect((await loadTrustedDocument("doc42")).status)
      .toBe(before42.status);
    expect((await loadTrustedDocument("doc43")).status)
      .toBe(before43.status);
  });

  it("không thay document ngoài tenant", async () => {
    const before = await loadTrustedDocument("doc44");

    await requestAs("u17", "t1")
      .post("/api/tenants/t1/documents/bulk-archive")
      .send({
        mode: "PARTIAL",
        items: [{
          clientItemKey: "x", documentId: "doc44",
          expectedVersion: before.version
        }]
      });

    const after = await loadTrustedDocument("doc44");
    expect(after.status).toBe(before.status);
    expect(after.version).toBe(before.version);
  });
});
~~~

Đây là pseudocode dùng fixtures và helpers giả định. Trong dự án thật, hãy bổ sung test response body không leak metadata, verify DB/queue/outbox, concurrency và thao tác thực qua **runtime DB role thật**, không chỉ mock PDP.

## 30. Bài tập thực hành

Dùng dữ liệu ví dụ: u17 có `document.bulkArchive@t1`, là owner doc42; không có quyền doc43; chỉ có viewer ở t2 đối với doc44; doc45 locked; doc46 legal hold.

**Câu hỏi:**

1. Với atomic mode trên `[doc42, doc43]`, doc42 có được archive không?
2. Với partial mode, kết quả trên mỗi item khác gì?
3. Vì sao role editor t1 chưa đủ cho mọi document trong t1?
4. Đoán ID doc44 có mở quyền archive không?
5. Vì sao cùng tenant không có nghĩa cùng object permission?
6. Bulk function permission khác per-item action ra sao?
7. Lô `[doc42, doc42, doc42]` có lỗi gì nếu không canonicalize/dedupe?
8. Hai biểu diễn của cùng UUID phải được xử lý thế nào?
9. Vì sao không nhận `ownerId` từ bulk archive payload?
10. `expectedVersion` có phải bằng chứng authorization không?
11. Có được tiết lộ owner/tenant của doc44 trong partial response không?
12. Job `202 Accepted` đã đổi trạng thái các documents chưa?
13. Role u17 bị revoke trước worker chạy; xử lý thế nào?
14. SQL chỉ có `WHERE tenant_id=t1` có đủ object protection không?
15. Tại sao phải kiểm `RETURNING`/affectedRows?
16. Lock document nhưng không lock membership còn race gì?
17. Một lô tạo email qua provider có thể atomic chỉ với SQL COMMIT không?
18. `document.read` có tự cấp `document.bulkExport` không?
19. Bulk grant 10 documents × 20 users có bao nhiêu cặp cần check?
20. Bulk share có được nhận `relation=owner` tùy ý không?
21. Vì sao worker và GraphQL cũng cần PEP?
22. PDP PERMIT nhưng DB conflict; audit ghi gì?
23. Idempotency key có thể được tái sử dụng bởi actor khác không?
24. Vì sao kiểm unauthorized item ở đầu, giữa và cuối lô?

### Đáp án gợi ý

1. Không, atomic phải rollback khi doc43 DENY.
2. doc42 có thể APPLIED; doc43 NOT_APPLIED.
3. Mỗi document còn có owner/project/ACL/state.
4. Không, ID không phải permission và còn sai tenant/action.
5. Tenant membership là điều kiện nền, không phải grant trên mọi object.
6. Bulk permission cho phép sử dụng chức năng; item permission cho phép mutation cụ thể.
7. Có thể side effect/quota/revision lặp hoặc query source khó đoán.
8. Parse thành canonical ID rồi reject/dedupe đúng contract.
9. Đổi owner là action khác, ngăn mass assignment.
10. Không, chỉ là concurrency condition.
11. Không nếu actor không có quyền biết; dùng code chung NOT_APPLIED.
12. Chưa, mới nhận job.
13. Recheck theo policy tại execution, không dùng PERMIT stale.
14. Không, cùng tenant vẫn cần owner/ACL/state.
15. PERMIT không chứng minh update đã commit; 0 rows không phải success.
16. Role/ACL có thể thay trong giao dịch khác, cần isolation/revision.
17. Không, external provider không tham gia transaction database.
18. Không, bulk export cần permission và field scope riêng.
19. 200 cặp.
20. Không, owner/admin phải dùng policy/workflow riêng.
21. Chúng là entry points khác tới cùng dữ liệu và side effects.
22. Decision PERMIT, enforcement CONFLICT/NOT_APPLIED.
23. Không, key phải bind actor/tenant/action/body fingerprint.
24. Phát hiện code chỉ kiểm item đầu hoặc thực thi trước khi phát hiện DENY.

## 31. Checklist triển khai Bulk endpoint authorization

- [ ] Có permission rõ cho gọi bulk function nếu rủi ro yêu cầu.
- [ ] Mỗi item có quyết định subject–action–resource–context.
- [ ] Tenant thật của resource từ DB/PIP, không tin body/URL.
- [ ] Owner, ACL, RBAC/ABAC/ReBAC, state/lock/legal hold/SoD được xét từng item.
- [ ] Không dùng PERMIT item đầu cho items khác.
- [ ] Validate toàn bộ request trước side effects.
- [ ] Có giới hạn payload bytes, item count, relation-pair count, concurrency và quota.
- [ ] Canonicalize ID và reject/dedupe duplicate theo contract.
- [ ] Strict DTO, reject field/action ngoài allowlist, ngăn mass assignment.
- [ ] All-or-nothing có transaction/rollback thực và kiểm đúng tập IDs.
- [ ] Partial mode chỉ ghi items được phép, response không làm lộ metadata.
- [ ] API contract nêu rõ mode, codes, retry và idempotency semantics.
- [ ] DB writes dùng tenant/object/role/state/version guards.
- [ ] Đọc `RETURNING`/affectedRows và chỉ ghi APPLIED sau commit thật.
- [ ] RLS/ORM/raw SQL/GraphQL không tạo đường bypass.
- [ ] Locking/isolation/revision giảm TOCTOU và lost updates.
- [ ] Worker/service accounts có identity/provenance và DB least privilege.
- [ ] Async jobs recheck hoặc dùng authorization artifact có hiệu lực quy định.
- [ ] Status/results của jobs cũng được phân quyền.
- [ ] List/search/count/export áp row và field scope trước khi trả.
- [ ] Bulk share/grant/revoke kiểm mọi resource–target relation.
- [ ] Idempotency gắn actor/tenant/action/canonical request, tránh duplicate side effects.
- [ ] Tác động qua email/payment/storage dùng outbox/saga/reconciliation nếu cần.
- [ ] Cache/graph/permission revisions theo chính sách thu hồi quyền.
- [ ] Audit tách per-batch/per-item decision, enforcement outcome và affectedRows.
- [ ] Test cross-tenant, BOLA/BFLA, duplicate IDs, field injection, race và retries.
- [ ] Test REST, GraphQL, workers, export và legacy endpoints có cùng mutations.
- [ ] PDP/PIP lỗi hoặc thiếu context phải fail closed.

**Điểm ghi nhớ:** **Bulk endpoint không phải giấy phép tác động mọi phần tử trong request.** Mỗi item vẫn cần đúng actor, action, resource, tenant, state và permission. Server phải thực thi **atomic hoặc partial contract** rõ ràng, dùng **guarded data-layer operations**, kiểm quyền tại thời điểm cần thiết, không lộ dữ liệu qua per-item responses và phân biệt **authorization decision** với **side effect đã commit**.



