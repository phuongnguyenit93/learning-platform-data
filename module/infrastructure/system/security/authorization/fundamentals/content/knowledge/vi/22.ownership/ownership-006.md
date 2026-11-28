# Ownership revoke: thu hồi quan hệ sở hữu và quyền được dẫn xuất

Trong hệ thống quản lý hợp đồng, Lan là **owner** của tài liệu D-17 thuộc tenant A, dự án P-10. Lan được sửa bản nháp và chia sẻ tài liệu theo chính sách. Khi Lan chuyển bộ phận, quản trị viên cần **thu hồi quyền sở hữu** của Lan. Nhưng chỉ xóa trường `ownerId` trong database chưa chắc đủ:

- Lan có thể còn quyền `editor` hoặc grant đọc riêng trên D-17.
- Hệ thống cache quyết định `document.update = PERMIT` từ lúc Lan còn owner.
- Một worker xuất PDF đã nhận job dưới quyền của Lan nhưng chưa thực thi.
- Một URL tải file đã được cấp trước lúc thu hồi có thể vẫn còn hiệu lực.
- Nếu Lan là owner duy nhất, xóa quan hệ có thể làm tài liệu **không còn ai quản lý**.
- Nếu thay owner cho Mai, việc xóa owner cũ và thêm owner mới phải có điểm hiệu lực nhất quán.

**Ownership revoke** là quá trình **làm mất hiệu lực quan hệ sở hữu đang cấp quyền** cho một chủ thể trên một tài nguyên cụ thể, theo một chính sách có thẩm quyền, đồng thời xử lý ảnh hưởng tới quyền dẫn xuất, bản sao dữ liệu quyền, tác vụ đang chạy và audit.

Bài học thuộc chương **Ownership**, trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`: người học vận dụng mô hình **subject–action–resource–context**, phân biệt xác thực với quyết định cấp quyền, kết hợp **RBAC, ABAC, quyền cấp đối tượng và tenant**, thực thi ở server, quản lý vòng đời chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

## 1. Điều gì bị thu hồi khi revoke ownership?

Một quan hệ sở hữu có thể được biểu diễn bằng một cạnh ReBAC:

```text
(document:D-17, relation:owner, subject:user:Lan, tenant:A)
```

Trong hệ thống thật, cạnh này còn cần trạng thái, phiên bản và nguồn gốc:

```json
{
  "bindingId": "own-501",
  "resourceType": "document",
  "resourceId": "D-17",
  "tenantId": "tenant-A",
  "relation": "owner",
  "subjectId": "user-lan",
  "status": "active",
  "version": 8,
  "grantedAt": "2026-11-01T03:00:00Z",
  "grantedBy": "user-mai",
  "revokedAt": null
}
```

Khi revoke thành công, cạnh `owner` đó **không còn được dùng làm căn cứ cho phép hành động**. Ví dụ Lan có quyền `document.share` chỉ nhờ owner thì sau revoke, quyền đó phải mất hiệu lực theo hợp đồng thu hồi.

Nhưng nếu Lan còn **một grant editor độc lập**, có thể Lan vẫn được `document.update` ở bản nháp. Muốn chặn Lan truy cập hoàn toàn, cần xử lý các nguồn quyền khác chứ không suy rằng thu hồi owner đồng nghĩa thu hồi tất cả.

### Phân biệt những thao tác dễ bị nhầm

| Thao tác | Ý nghĩa chính | Cái gì còn giữ lại? |
| --- | --- | --- |
| **Revoke owner** | Vô hiệu hóa cạnh owner của một subject trên resource | Resource, `createdBy`, các grant độc lập, lịch sử |
| **Transfer owner** | Chuyển trách nhiệm/quyền owner từ subject cũ sang subject mới | Resource; owner mới thay owner cũ theo chính sách |
| **Remove member** | Chấm dứt membership tenant/project | Quan hệ owner có thể còn trong dữ liệu nhưng **không được cấp quyền** nếu policy đòi membership active |
| **Revoke direct grant** | Thu hồi một quyền `read/update/share` đã cấp riêng | Owner relation có thể còn hiệu lực |
| **Delete resource** | Xóa/soft-delete tài nguyên | Lịch sử sở hữu/audit cần quản lý theo retention |
| **Deactivate user** | Vô hiệu hóa tài khoản hoặc principal | Dữ liệu lịch sử và quan hệ cũ có thể cần xử lý/bàn giao |
| **Change owner-derived policy** | Đổi các action mà owner được phép làm | Tất cả owner hiện có có thể thay đổi quyền mà không có cạnh nào bị xóa |

**`createdBy` không phải `owner` hiện hành.** Người đã tạo tài liệu vẫn có thể được lưu trong lịch sử sau khi mất quyền sở hữu. Không dùng `createdBy=user-lan` làm fallback khi quan hệ owner đã bị revoke.

## 2. Vì sao ownership revoke là hành động bảo mật nhạy cảm?

Thu hồi owner thay đổi tập quyền đối với một tài nguyên, đôi khi ảnh hưởng tới nhiều người hoặc cả quy trình nghiệp vụ. Thao tác này có thể gây hai nhóm rủi ro trái ngược:

**Thu hồi không đủ:** owner cũ tiếp tục xem/sửa/chia sẻ do cache, token, group relation, grant riêng hoặc đường worker không kiểm tra lại.

**Thu hồi sai hoặc quá rộng:** một actor không có quyền tự xóa owner của người khác, chiếm quyền tài liệu, làm mất người chịu trách nhiệm, khóa quy trình phê duyệt hoặc tạo lỗ hổng khôi phục khẩn cấp.

Ví dụ: Bình là project editor ở P-10. Nếu API `DELETE /documents/D-17/owners/user-lan` chỉ kiểm tra `role=editor`, Bình có thể làm Lan mất quyền dù không được giao quyền quản trị ownership.

### Quan hệ với authentication và authorization

- **Authentication:** xác định ai thực hiện revoke (user, service account, delegated actor), xác minh phiên/token.
- **Authorization của revoke:** actor có quyền `document.owner.revoke` đối với **binding đích trên document cụ thể** không?
- **Resource authorization sau revoke:** mọi request tiếp theo đánh giá lại quyền của subject bị thu hồi với tập quan hệ mới.
- **Enforcement:** thay đổi quan hệ phải thực sự có hiệu lực ở PDP/PEP, không chỉ cập nhật một trang UI.
- **Audit:** ghi ai khởi xướng, binding nào bị revoke, lý do, chính sách, thời điểm và kết quả đã commit.

Một subject có quyền `document.update` trên D-17 **không tự được phép** làm `document.owner.revoke`. Tương tự, chủ sở hữu hiện tại không mặc nhiên có quyền revoke owner **khác** khi sản phẩm hỗ trợ nhiều owner.

## 3. Owner relationship và quyền dẫn xuất

Giả sử policy ReBAC:

```text
permission document.read   = owner OR editor OR viewer
permission document.update = owner OR editor
permission document.share  = owner
permission document.revoke_owner = ownership_admin (scope có kiểm soát)
```

Sơ đồ trước và sau thu hồi:

```mermaid
flowchart LR
    L["Lan"] -->|owner ACTIVE| D["D-17, tenant A"]
    L -->|editor ACTIVE| D
    D --> P["document.update"]
    D --> S["document.share"]
    R["Revoke binding owner của Lan"] -.-> L
```

Sau khi cạnh owner bị vô hiệu hóa, cạnh editor **vẫn tồn tại** nếu chính sách không xử lý nó. Vì vậy `document.update` có thể vẫn Permit, còn `document.share` (nếu chỉ owner được phép) phải Deny.

| Trước revoke | Sau revoke | Ý nghĩa |
| --- | --- | --- |
| Lan chỉ có `owner` | Mất `read/update/share` dẫn xuất từ owner | Không còn căn cứ cấp quyền owner |
| Lan có `owner` và `editor` | Mất quyền owner; còn quyền editor nếu đủ điều kiện | Revoke một cạnh, không xóa mọi quan hệ |
| Lan có `owner` và grant `viewer` tạm | Còn read theo grant cho đến hết hạn/thu hồi | Phải rà soát các nguồn quyền |
| Lan có owner của folder cha | Bị revoke owner document con nhưng vẫn có thể có quyền kế thừa | Kiểm tra quan hệ cha/graph policy |
| Lan thuộc nhóm `LegalOwners` | Revoke cạnh owner trực tiếp nhưng group owner vẫn dẫn xuất | Cần kiểm soát group membership/relation |
| User rời tenant | Quan hệ owner cũ có thể vẫn lưu | Nếu membership là điều kiện bắt buộc, không được Permit |

**Effective permission** thường là kết quả tổng hợp của nhiều quan hệ và điều kiện: RBAC, ReBAC, ACL, tenant, trạng thái và ABAC. Thu hồi một cạnh không có nghĩa quyền cuối cùng luôn chuyển từ Permit sang Deny; phải **đánh giá lại**.

### Không biến revoke thành xóa dữ liệu lịch sử

Audit cần giữ thông tin `owner trước đây là Lan` theo chính sách retention. Có thể dùng status `revoked` cùng `revokedAt`, `revokedBy` và version thay vì hard-delete, miễn bảo đảm hệ thống **không dùng cạnh revoked để cấp quyền**.

Nếu dùng graph store có thao tác delete tuple vật lý, có thể giữ audit/event riêng. **Vị trí lưu lịch sử** không thay đổi nguyên tắc: quyền hiện tại chỉ dựa trên quan hệ còn hiệu lực.

## 4. Những mô hình sở hữu cần chính sách revoke riêng

| Mô hình owner | Điều kiện thu hồi cần xem | Điểm dễ sai |
| --- | --- | --- |
| **Single-owner** | Có được để resource không còn owner không? Cần transfer nguyên tử? | Revoke owner cuối làm tài liệu mồ côi |
| **Multi-owner** | Ai được revoke owner khác? Có ngưỡng owner tối thiểu? | Một owner tự xóa mọi đồng sở hữu |
| **Owner là nhóm** | Revoke cạnh group owner hay thu hồi user khỏi group? | Một đường kế thừa vẫn giữ quyền |
| **Owner dẫn xuất từ parent** | Quan hệ parent nào cho phép, hiệu lực sau move? | Xóa cạnh trực tiếp nhưng quyền từ parent còn |
| **Owner tạm/được ủy quyền** | Hạn dùng, grant gốc, người cấp, quyền revoke | Grant đã hết hạn nhưng cache còn dùng |
| **Owner do IdP/provisioning quản lý** | Nguồn sự thật nào sẽ đồng bộ lại? | Xóa cục bộ rồi job IdP cấp lại |
| **Business steward** | Chức năng trách nhiệm khác owner security không? | Revoke nhầm thông tin trách nhiệm với quyền |
| **Service-owned resource** | Ai chịu trách nhiệm khi service rời hệ thống? | Service account bị xóa làm orphan tài nguyên |

Không nên chuẩn hóa tất cả mô hình bằng một lệnh `UPDATE documents SET owner_id = NULL`. Hãy xác định **quy tắc về số owner, đối tượng có thể nhận owner, nguồn sự thật và tác động khi revoke**.

## 5. Owner cuối cùng: tránh tài nguyên mồ côi

Với tài liệu đang hoạt động, chính sách có thể yêu cầu **luôn có ít nhất một owner active** để xử lý chia sẻ, vòng đời và sự cố.

Ví dụ:

```text
D-17 active, owner active: [Lan]
Yêu cầu: revoke owner Lan
=> DENY: LAST_ACTIVE_OWNER
=> Khuyến nghị thao tác: transfer_owner(D-17, Lan -> Mai)
```

Với resource đã archived, có thể chính sách cho phép **không còn owner active**, miễn vẫn có người hoặc quy trình chịu trách nhiệm xử lý retention và audit. Đây là **quy tắc nghiệp vụ**, không phải tiêu chuẩn bắt buộc; sản phẩm cần quyết định rõ.

### Revoke và transfer là hai loại giao dịch khác nhau

- **Revoke:** loại bỏ một cạnh sở hữu; có thể khiến chủ thể mất quyền, không nhất thiết có người thay thế.
- **Transfer:** làm owner cũ mất hiệu lực và owner mới có hiệu lực **theo một mốc nguyên tử**, có phê duyệt/kiểm tra người nhận phù hợp.
- **Reassign orphan:** cấp owner mới cho resource không có owner hoặc owner không còn hợp lệ theo chính sách quản trị; không được biến thành đường tự chiếm owner.

Trong single-owner model, nếu chủ thể muốn rời đi nhưng tài liệu vẫn active, **transfer trước/đồng thời** thường an toàn hơn “revoke rồi cấp lại sau”, vì khoảng trống có thể làm hệ thống ngừng hoạt động hoặc khiến một job khác tự lấy quyền owner.

### Race condition khi revoke hai owner cùng lúc

Document D-17 có hai owner Lan và Mai. Hai request đồng thời cố revoke mỗi người. Nếu cả hai cùng đọc `activeOwnerCount=2` rồi update không khóa, sau commit có thể còn **0 owner** dù policy cấm.

Mọi mutation liên quan owner của **cùng document** phải dùng một chiến lược nhất quán chung: khóa resource row, isolation đủ mạnh/serialization, version, ràng buộc hoặc cơ chế bảo vệ invariant phù hợp. Kiểm tra `COUNT(*)` ở ngoài transaction rồi update là không đủ.

## 6. Ai được phép revoke ownership?

Xét một policy minh họa:

1. **Self-revoke:** owner có thể yêu cầu từ bỏ quan hệ owner của chính mình khi resource được phép có nhiều owner hoặc có cơ chế bảo đảm không orphan.
2. **Administrative revoke:** người được cấp `document.owner.revoke_other` ở **đúng tenant/project** có thể thu hồi người khác sau approval độc lập nếu chính sách yêu cầu.
3. **Security emergency revoke:** nhóm an ninh có thể dừng hiệu lực quyền trong tình huống bảo mật, nhưng phải có scope, lý do, thời hạn xử lý và audit.
4. **Transfer:** không dùng quyền self-revoke để thay owner bằng một ID tùy ý. Đây là action khác, cần kiểm soát người nhận và phê duyệt.
5. **Cross-tenant:** role quản trị ở tenant A không tự cho phép revoke owner của resource B.

Bộ quyết định:

```text
authorize(
  subject = user-mai,
  action = "document.owner.revoke",
  resource = {
    documentId: "D-17",
    tenantId: "A",
    bindingId: "own-501",
    targetSubjectId: "user-lan"
  },
  context = {
    actorMembership: ...,
    activeOwners: ...,
    approval: ...,
    reason: ...,
    documentLifecycle: ...
  }
) -> PERMIT | DENY | INDETERMINATE
```

**Subject** của request revoke là **người thực hiện lệnh**, còn `targetSubjectId` là người có quan hệ owner bị thu hồi. Đây là hai danh tính khác nhau khi admin thu hồi owner của người khác.

### Không yêu cầu target vẫn active để revoke

Một sai sót thường gặp: chỉ cho revoke khi `targetMembership.active=true`. Khi owner đã bị khóa tài khoản hoặc rời tenant, điều kiện đó làm hệ thống **không thể dọn quyền tồn đọng**.

Có thể cho phép một quản trị viên đủ thẩm quyền revoke binding cũ của principal inactive, miễn binding thực và phạm vi phù hợp. **Actor** phải đang có thẩm quyền hợp lệ; **target** không nhất thiết phải active để quyền cũ được thu hồi.

### Policy cho self-revoke phải rõ ràng

Một số sản phẩm cấm tự bỏ owner khi còn nghĩa vụ pháp lý hoặc khi chỉ còn một owner. Một số cho self-revoke nhưng yêu cầu xác nhận hoặc bàn giao.

Không nên đồng nhất quyền `document.share` với quyền `document.owner.revoke_other`. Các action này có hậu quả khác nhau và nên được cấp riêng.

## 7. Vòng đời một yêu cầu revoke

```mermaid
stateDiagram-v2
    [*] --> active: owner binding đang hiệu lực
    active --> revoke_requested: nhận yêu cầu revoke
    revoke_requested --> rejected: actor/scope/last-owner không hợp lệ
    revoke_requested --> approved: đủ policy và approval nếu cần
    approved --> revoked: commit atomically
    approved --> failed: lỗi transaction/conflict
    failed --> revoke_requested: retry kiểm tra lại
    revoked --> [*]: binding không còn cấp quyền
    rejected --> active: giữ nguyên
```

Các tên trạng thái là **mô hình workflow minh họa**. Có thể không lưu `revoke_requested` vào bảng owner binding; hệ thống có thể giữ bản ghi yêu cầu riêng và chỉ thay trạng thái binding từ `active` sang `revoked` khi điều kiện đã thỏa.

**Mốc hiệu lực:** khi hệ thống tuyên bố revoke thành công, phải định nghĩa cụ thể khi nào mọi điểm thực thi ngừng dùng binding:

- Với policy và binding chung database, có thể chọn mốc transaction commit cộng cơ chế invalidation nhất quán.
- Với graph service phân tán, có thể tồn tại trễ đồng bộ; chính sách rủi ro cao cần **revocation fence**, chặn Permit từ bản cũ hoặc đợi xác nhận trước khi báo hoàn tất.
- Với token/capability hoặc signed URL đã phát, cần thiết kế TTL, version/revocation list hoặc kiểm tra lại khi dùng. Không được hứa “thu hồi ngay tức thì” nếu công nghệ chưa bảo đảm.

Một yêu cầu **đã được duyệt** chưa có nghĩa đã thay đổi hiệu lực owner nếu bước commit chưa hoàn thành.

## 8. Lưu ownership bằng database: schema và truy vấn an toàn

Giả định một hệ thống có:

```text
documents(
  tenant_id, id, project_id, lifecycle_state, version
)
owner_bindings(
  id, tenant_id, document_id, subject_id, relation,
  status, version, granted_at, granted_by,
  revoked_at, revoked_by, revoke_reason_code
)
project_memberships(
  tenant_id, project_id, user_id, role, active
)
```

Ví dụ DDL PostgreSQL rút gọn:

```sql
CREATE TABLE documents (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  lifecycle_state TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE owner_bindings (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  document_id UUID NOT NULL,
  subject_id UUID NOT NULL,
  relation TEXT NOT NULL CHECK (relation = 'owner'),
  status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
  version BIGINT NOT NULL DEFAULT 1,
  granted_at TIMESTAMPTZ NOT NULL,
  granted_by UUID NOT NULL,
  revoked_at TIMESTAMPTZ,
  revoked_by UUID,
  revoke_reason_code TEXT,
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents (tenant_id, id)
);

-- Không tạo hai binding owner active giống nhau cho cùng subject.
CREATE UNIQUE INDEX uq_owner_active_subject
ON owner_bindings (tenant_id, document_id, subject_id)
WHERE status = 'active';
```

Đây là schema **minh họa**, không phải schema chuẩn cho mọi ReBAC engine. Nếu sản phẩm yêu cầu đúng **một owner active**, cần một invariant **khác** (chẳng hạn unique active trên `tenant_id, document_id`). Không áp cùng lúc single-owner constraint vào sản phẩm cho phép multi-owner.

**Lưu ý:** unique index `(tenant_id, document_id, subject_id) WHERE active` không bảo đảm có **ít nhất một owner active**. Ràng buộc “last owner” thường cần transaction/lock hoặc thiết kế lưu owner phù hợp để chống race; kiểm tra tổng số owner trong application mà không khóa là chưa đủ.

### Truy vấn binding đúng tenant/resource

```sql
SELECT ob.id, ob.subject_id, ob.status, ob.version
FROM owner_bindings AS ob
JOIN documents AS d
  ON d.tenant_id = ob.tenant_id
 AND d.id = ob.document_id
WHERE ob.tenant_id = :trustedTenantId
  AND ob.document_id = :documentId
  AND ob.subject_id = :targetSubjectId
  AND ob.relation = 'owner'
  AND ob.status = 'active';
```

`:trustedTenantId` đến từ membership/context đã được server xác minh. `:documentId` và `:targetSubjectId` có thể là selector do request cung cấp nhưng chỉ có ý nghĩa sau khi **tra cứu dữ liệu thật**, không phải bằng chứng quyền.

Không dùng:

```sql
-- SAI: nếu trùng ID hoặc actor dùng nhầm tenant, có thể revoke sai.
UPDATE owner_bindings
SET status = 'revoked'
WHERE subject_id = :targetSubjectId;
```

Một lệnh như trên có thể thu hồi tất cả quan hệ owner của user trên mọi resource và tenant mà actor không được quản lý.

### Conditional revoke

```sql
UPDATE owner_bindings
SET status = 'revoked',
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by = :verifiedActorId,
    revoke_reason_code = :validatedReasonCode,
    version = version + 1
WHERE id = :bindingId
  AND tenant_id = :trustedTenantId
  AND document_id = :documentId
  AND subject_id = :targetSubjectId
  AND relation = 'owner'
  AND status = 'active'
  AND version = :expectedBindingVersion;
```

Chỉ được coi thao tác thành công nếu **đúng một row** được cập nhật sau khi policy Permit và bất biến owner tối thiểu vẫn thỏa. Nếu cập nhật 0 row do conflict hoặc binding đã revoke, xử lý idempotency/không tiết lộ resource theo hợp đồng, không tự tạo sự kiện success mới.

**Một câu UPDATE có WHERE đúng chưa thay thế kiểm tra thẩm quyền** của người thực hiện revoke.

## 9. TypeScript PDP: ai được revoke owner của ai?

Ví dụ policy cụ thể:

- Actor phải là thành viên active của tenant chứa document.
- Self-revoke chỉ hợp lệ khi actor thực là owner đang active và vẫn còn ít nhất **một owner khác**, hoặc document đã archived và policy cho phép unowned.
- `ownership_admin` chỉ được revoke owner khác trong project mà actor quản lý và có approval độc lập ràng buộc đúng binding, resource và người bị revoke.
- Không cho actor dùng quyền ở tenant A để revoke owner tenant B.
- Trạng thái binding/owner count lấy từ nguồn tin cậy cùng mức nhất quán cần thiết.
- Khi thiếu nguồn dữ liệu, policy **không tự Allow**.

### 9.1. Kiểu dữ liệu

```ts
type AdminRole = "member" | "ownership_admin";

type ActorContext = {
  id: string;
  tenantId: string;
  active: boolean;
  role: AdminRole;
  managedProjectIds: readonly string[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  projectId: string;
  lifecycle: "active" | "archived";
  version: number;
};

type OwnerBinding = {
  id: string;
  tenantId: string;
  documentId: string;
  subjectId: string;
  status: "active" | "revoked";
  version: number;
};

type VerifiedRevokeApproval = {
  approved: boolean;
  actorId: string;
  tenantId: string;
  documentId: string;
  bindingId: string;
  targetSubjectId: string;
  bindingVersion: number;
};

type RevokeContext = {
  activeOwnerCount: number;
  approval: VerifiedRevokeApproval | null;
  allowUnownedWhenArchived: boolean;
};

type Decision =
  | { effect: "ALLOW"; reason: "REVOKE_AUTHORIZED" }
  | { effect: "DENY"; reason: string };

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

**Giới hạn:** đây là kiểu biểu diễn dữ liệu đã được server nạp/xác minh. TypeScript không tự bảo đảm rằng `approval.approved`, `activeOwnerCount` hoặc `allowUnownedWhenArchived` là đúng nếu caller đưa vào từ body.

### 9.2. Policy thu hồi

```ts
function authorizeOwnershipRevoke(input: {
  actor: ActorContext | null;
  document: DocumentResource | null;
  binding: OwnerBinding | null;
  context: RevokeContext;
}): Decision {
  const { actor, document, binding, context } = input;

  if (!actor || !actor.active || !document || !binding) {
    return deny("ACTOR_OR_BINDING_UNAVAILABLE");
  }
  if (actor.tenantId !== document.tenantId ||
      binding.tenantId !== document.tenantId ||
      binding.documentId !== document.id) {
    return deny("TENANT_OR_RESOURCE_MISMATCH");
  }
  if (binding.status !== "active") {
    return deny("BINDING_NOT_ACTIVE");
  }

  const selfRevoke = actor.id === binding.subjectId;
  const canAdminister =
    actor.role === "ownership_admin" &&
    actor.managedProjectIds.includes(document.projectId);

  if (!selfRevoke && !canAdminister) {
    return deny("REVOKE_AUTHORITY_NOT_GRANTED");
  }

  // Khi thu hồi owner khác, phải có approval ĐÚNG binding/revision.
  if (!selfRevoke) {
    const approval = context.approval;
    if (!approval || !approval.approved ||
        approval.actorId !== actor.id ||
        approval.tenantId !== document.tenantId ||
        approval.documentId !== document.id ||
        approval.bindingId !== binding.id ||
        approval.targetSubjectId !== binding.subjectId ||
        approval.bindingVersion !== binding.version) {
      return deny("REVOKE_APPROVAL_INVALID");
    }
  }

  if (!Number.isSafeInteger(context.activeOwnerCount) ||
      context.activeOwnerCount < 1) {
    return deny("OWNER_COUNT_INVALID");
  }

  const mayBecomeUnowned =
    document.lifecycle === "archived" &&
    context.allowUnownedWhenArchived === true;

  if (context.activeOwnerCount <= 1 && !mayBecomeUnowned) {
    return deny("LAST_OWNER_MUST_TRANSFER");
  }

  return { effect: "ALLOW", reason: "REVOKE_AUTHORIZED" };
}
```

Đọc policy:

1. Binding được kiểm tra trên **đúng document và tenant**.
2. Actor tự bỏ quyền owner được xét khác với admin thu hồi của người khác.
3. Role ownership_admin chỉ có hiệu lực trong **project đã quản lý**, không phải toàn hệ thống.
4. Phê duyệt phải gắn với actor/binding/version/target cụ thể, không chỉ một ID “approved” chung.
5. Last-owner rule bảo vệ tài nguyên active; archived có thể được phép unowned theo chính sách minh họa.
6. **Không kiểm tra target active:** owner đã nghỉ việc vẫn có thể được admin thu hồi quyền tồn đọng.
7. Policy chỉ trả ALLOW cho revoke; các action khác và tenant/object read/update có policy riêng.

Trong production, nếu thao tác self-revoke cũng cần approval hoặc không được phép, thay đổi rule tương ứng. Không có chuẩn chung bắt buộc owner nào cũng được tự từ bỏ quan hệ của mình.

### Self-revoke của admin có cần approval?

Ví dụ trên xử lý **self-revoke theo quan hệ owner**, ngay cả khi actor đồng thời mang role admin. Điều đó không cấp quyền tự gán owner khác hoặc xóa approval. Nếu chính sách muốn phân biệt các lý do rời đi, có thể yêu cầu workflow riêng. Không trộn nhánh “là admin” với nhánh “đã được owner” khiến actor bỏ qua các điều kiện về target và số owner.

## 10. TypeScript PEP: revoke atomic, audit và outbox

Giả sử endpoint:

```http
POST /tenants/A/projects/P-10/documents/D-17/owners/user-lan/revoke
Content-Type: application/json

{
  "reasonCode": "ROLE_CHANGE",
  "approvalRequestId": "AR-501"
}
```

Đây là yêu cầu **thu hồi**. Không cho client gửi `status="revoked"`, `isAdmin=true`, `ownerCount=2` hay `tenantId` làm bằng chứng cho phép.

### 10.1. Endpoint minh họa

```ts
async function revokeDocumentOwnerEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const targetUserId = parseUserId(request.params.ownerUserId);
  const reasonCode = parseRevokeReason(request.body.reasonCode);
  const approvalRequestId = parseOptionalApprovalId(
    request.body.approvalRequestId,
  );
  if (!targetUserId || !reasonCode ||
      approvalRequestId === undefined) {
    return badRequest();
  }

  try {
    return await db.transaction(async (tx) => {
      // Tất cả lệnh thay owner của cùng resource phải tuân
      // thủ cùng quy ước khóa/serialization.
      const document = await tx.documents.findForUpdate({
        tenantId: request.params.tenantId,
        projectId: request.params.projectId,
        documentId: request.params.documentId,
      });
      if (!document) return notFound();

      const actor = await tx.memberships.loadVerifiedActor({
        userId: principal.id,
        tenantId: document.tenantId,
        projectId: document.projectId,
      });
      if (!actor) return forbidden();

      // Selector target được đối chiếu với relation có thật.
      const binding = await tx.owners.findActiveForUpdate({
        tenantId: document.tenantId,
        documentId: document.id,
        subjectId: targetUserId,
      });
      if (!binding) return notFound();

      const activeOwnerCount = await tx.owners.countActiveLocked({
        tenantId: document.tenantId,
        documentId: document.id,
      });

      // Approval phải được xác minh theo nội dung và revision
      // hiện tại, không dùng cờ tự khai từ request.
      const approval = principal.id === binding.subjectId
        ? null // Self-revoke theo policy ví dụ không cần approval.
        : await tx.approvals.loadVerifiedRevoke({
            requestId: approvalRequestId,
            actorId: principal.id,
            tenantId: document.tenantId,
            documentId: document.id,
            bindingId: binding.id,
            targetSubjectId: binding.subjectId,
            bindingVersion: binding.version,
          });

      const decision = authorizeOwnershipRevoke({
        actor,
        document,
        binding,
        context: {
          activeOwnerCount,
          approval,
          allowUnownedWhenArchived:
            await tx.policies.allowsUnownedArchived(document),
        },
      });
      if (decision.effect !== "ALLOW") return forbidden();

      const changed = await tx.owners.revokeConditionally({
        bindingId: binding.id,
        tenantId: document.tenantId,
        documentId: document.id,
        targetSubjectId: binding.subjectId,
        expectedVersion: binding.version,
        expectedStatus: "active",
        revokedBy: principal.id,
        reasonCode,
      });
      if (changed !== 1) throw new Error("STALE_OWNER_BINDING");

      // Audit và sự kiện outbound cùng transaction.
      const eventId = createEventId();
      await tx.audit.insert({
        eventId,
        actorId: principal.id,
        targetSubjectId: binding.subjectId,
        tenantId: document.tenantId,
        documentId: document.id,
        action: "document.owner.revoke",
        relation: "owner",
        bindingId: binding.id,
        reasonCode,
        result: "SUCCESS",
      });
      await tx.outbox.insert({
        eventId,
        kind: "document.owner_revoked",
        tenantId: document.tenantId,
        documentId: document.id,
        bindingId: binding.id,
        revokedSubjectId: binding.subjectId,
      });

      return ok({ bindingId: binding.id, status: "revoked" });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Không công bố đã revoke khi lỗi.
  }
}
```

Đây là **pseudocode TypeScript**, không phải API chính thức của một ORM. `countActiveLocked` ngụ ý không chỉ SELECT đếm owner, mà còn phải dùng **cơ chế đồng bộ các transaction owner mutation**, ví dụ khóa row document chung trước mọi grant/revoke/transfer owner hoặc transaction isolation phù hợp. Bất biến last-owner sẽ không an toàn nếu một luồng mutation khác bỏ qua quy ước khóa đó.

`loadVerifiedRevoke` ở nhánh admin phải kiểm tra **người phê duyệt độc lập theo SoD, thời hạn, trạng thái, revision, nội dung được duyệt và việc approval đã bị dùng/thu hồi hay chưa**. Nhánh self-revoke không gọi dịch vụ approval trong chính sách minh họa; một sản phẩm khác có thể yêu cầu phê duyệt cả khi tự từ bỏ owner.

### 10.2. Tính nguyên tử và idempotency

Những việc phải diễn ra thống nhất:

```text
BEGIN transaction
  lock document / owner set
  load trusted actor + target binding + approval + policy
  authorize document.owner.revoke
  conditional revoke binding (affectedRows = 1)
  insert audit event
  insert outbox event
COMMIT
```

Nếu ghi audit/outbox **bắt buộc** thất bại, transaction phải rollback cả revoke. Nếu owner binding bị người khác revoke giữa các bước, conditional update trả 0 và không được ghi event “SUCCESS”.

Khi client retry vì mất response sau commit, endpoint có thể trả kết quả idempotent nếu request có **idempotency key được xác minh**, đã ánh xạ với cùng actor/resource/action/payload. Tránh để retry tạo nhiều audit event thành công, hoặc tiết lộ binding tồn tại cho actor chưa qua authorization.

Không được chỉ “nếu binding không còn active thì trả success” **trước khi kiểm tra actor/tenant/scope**, vì đó có thể là nguồn rò thông tin về quan hệ.

### 10.3. Sau revoke: không tự xóa grant độc lập

Endpoint trên chỉ revoke **một owner binding**. Nếu nghiệp vụ cần “offboarding user hoàn toàn”, phải có workflow đánh giá và thu hồi các nguồn quyền khác theo phạm vi được duyệt:

```text
owner binding        -> revoked
editor relation      -> còn active? kiểm tra/thu hồi riêng nếu cần
direct ACL read      -> còn active? kiểm tra/thu hồi riêng nếu cần
project membership   -> còn active? quyết định bởi quy trình offboarding
API token/job grant  -> phải vô hiệu hóa nếu policy yêu cầu
signed download URL  -> chặn/đợi hết hạn theo hợp đồng
```

Một tác vụ offboarding có thể gom nhiều bước theo **một kế hoạch có kiểm toán**, nhưng không dùng `DELETE FROM grants WHERE user_id = ...` trên mọi tenant mà không kiểm tra phạm vi và mục đích.

## 11. Thu hồi trong hệ thống ReBAC hoặc policy graph phân tán

Một số hệ thống lưu ownership vào **relationship graph store**, còn dữ liệu resource nằm trong database. Khi revoke, có thể phải cập nhật hai hệ thống khác nhau:

```mermaid
sequenceDiagram
    actor Admin as Ownership admin
    participant API as API / PEP
    participant DB as Resource + audit + outbox
    participant GRAPH as Relationship graph
    participant PDP as Policy decision
    Admin->>API: Revoke owner của Lan trên D-17
    API->>DB: Verify actor, tenant, binding, last-owner policy
    DB-->>API: Context đã xác minh
    API->>DB: Transaction: mark revocation + outbox
    DB-->>API: Commit
    API->>GRAPH: Sync delete/disable owner tuple (retry/idempotency)
    GRAPH-->>API: Acknowledge theo hợp đồng
    API->>PDP: Lần kiểm tra quyền tiếp theo
    PDP-->>API: Không dùng owner cũ để Permit
```

Sơ đồ đơn giản hóa phân tán. **Commit DB và ACK graph không phải một transaction nguyên tử** nếu không có cơ chế đặc biệt. Vì vậy không nên ghi “đã thu hồi hoàn toàn” khi graph vẫn có thể trả Permit theo cạnh cũ.

Các lựa chọn kiến trúc cần mô tả rõ:

| Cách làm | Mức bảo đảm và yêu cầu |
| --- | --- |
| **Một nguồn quan hệ duy nhất** | PDP đọc từ nguồn đã commit; giảm nguy cơ lệch hai kho nhưng cần giải quyết cache |
| **Transactional outbox + graph sync** | Có thể giao hàng lại; consumer idempotent, giám sát backlog và reconciliation |
| **Revocation fence/epoch** | PEP/PDP từ chối dùng phiên bản quyền cũ sau mốc thu hồi, đặc biệt khi graph chưa cập nhật |
| **Chờ ACK của graph** | Chỉ báo kết thúc sau khi graph xác nhận; vẫn phải xem cache/worker/tokens |
| **Trạng thái pending revoke** | Đặt subject/resource vào trạng thái an toàn trong quá trình đồng bộ, không dựa vào cạnh cũ để Permit |
| **Rebuild/reconcile định kỳ** | Phát hiện lệch kho; không tự giải quyết cửa sổ quyền nguy hiểm nếu thiếu chặn tức thời |

**Nếu policy yêu cầu thu hồi có hiệu lực tức thì**, hệ thống phải chứng minh mọi đường thực thi nhạy cảm không thể dùng grant cũ trong khoảng đồng bộ. Nếu không thể, cần nói rõ độ trễ thu hồi và thiết kế kiểm soát phù hợp, không chỉ kỳ vọng event outbox sẽ xử lý ngay.

### Revoke owner có tác động gì tới quyền kế thừa?

Nếu policy cho `document.read = owner OR parent.project_member`, user bị revoke owner nhưng vẫn là project member thì quyền read **có thể còn**.

Nếu policy cho quyền theo group owner: `document.owner → group:Legal#member`, xóa cạnh owner riêng của Lan chưa chắc thay đổi quyền của Lan qua nhóm Legal.

**Phải tính lại các đường quan hệ dẫn tới permission**, không chỉ kiểm tra xem một dòng `owner_id` có bị xóa.

## 12. Cache, phiên truy cập và tác vụ đang chạy

### Decision cache và relationship cache

Một cache `canUpdate(user-lan, D-17)=true` tạo trước revoke không được tiếp tục cấp quyền đến hết TTL nếu hợp đồng thu hồi yêu cầu có hiệu lực sớm hơn.

Key và chiến lược invalidation nên xét:

```text
subject + tenant + action + resource + policyVersion
+ relationshipVersion/epoch + context cần thiết
```

Hoặc không cache quyết định nhạy cảm, mà tải lại quan hệ tại điểm thực thi. Chỉ xóa một cache entry trên API gateway chưa đủ nếu worker hoặc GraphQL có cache riêng.

### JWT, session và capability

Một claim `ownerOf=["D-17"]` trong token có thể đã cũ ngay sau revoke. Nếu authorization chỉ dựa vào claim và token còn hạn 1 giờ, Lan có thể tiếp tục dùng owner trong 1 giờ.

Giải pháp tùy yêu cầu:

- Không nhúng quyền owner có rủi ro cao vào token tồn tại lâu.
- Dùng token ngắn hạn, phiên bản quyền/epoch và tra cứu khi action nhạy cảm.
- Có cơ chế revoke/invalidating token hoặc introspection nếu kiến trúc hỗ trợ.
- Đánh giá đúng audience/tenant/action khi token đại diện service hoặc delegation.

**Không tin client tự phát token mới với `isOwner=false` là bằng chứng toàn hệ thống đã thu hồi quyền.** Quan hệ và điểm thực thi trên server phải thống nhất.

### Background job

Tình huống:

```text
10:00 Lan là owner D-17, tạo job export.
10:02 Mai revoke owner Lan, commit.
10:05 Worker bắt đầu xuất dữ liệu D-17.
```

Một mô hình yêu cầu quyền còn hiệu lực lúc worker chạy sẽ **Deny export**, trừ khi job được cấp một delegated grant độc lập, có scope/hạn dùng hợp lệ và chính sách cho phép sau revoke.

Nếu sản phẩm cho phép hoàn thành job đã được chấp nhận trước thu hồi, phải có **contract rõ ràng** về quyền tồn tại của job, phạm vi dữ liệu, điều kiện hủy, lý do và audit; không để mặc định “queue đã nhận nghĩa là quyền còn vĩnh viễn”.

### Link tải và dữ liệu đã phát

Một signed URL được phát trước revoke có thể dùng đến khi hết hạn. Việc thu hồi quyền **không thể thu hồi những bản sao dữ liệu mà người dùng đã tải trước đó**. Cần phân biệt:

- Chặn **yêu cầu phát URL mới** và các download qua PEP từ thời điểm revoke.
- Giảm TTL của URL, quản lý đối tượng/chữ ký/revocation khi cần.
- Hủy job, ngăn file nhạy cảm được công bố tiếp sau revoke.
- Quản trị retention và cảnh báo đối với bản sao đã phát theo quy định.

Không tuyên bố revoke đã “xóa mọi dữ liệu khỏi thiết bị người dùng” nếu hệ thống không kiểm soát được thiết bị/bản sao.

## 13. Thu hồi khi user offboarding, project move hoặc tài nguyên bị archive

### Offboarding

Nếu người sở hữu rời công ty, một quy trình thường có:

1. Khóa tài khoản/membership ngay theo chính sách.
2. Liệt kê tài nguyên mà principal đang owner **trong phạm vi được phép xử lý**.
3. Xác định tài nguyên cần chuyển owner, tài nguyên có thể lưu archive và tài nguyên có nhiều owner.
4. Yêu cầu phê duyệt và chọn người nhận hợp lệ, không tự gán mọi tài liệu cho global admin.
5. Transfer hoặc revoke với invariant rõ ràng, audit và idempotency.
6. Thu hồi ACL, delegated access, token, nhóm hoặc job **nếu quy trình yêu cầu**.
7. Xác minh quyền không còn hiệu lực tại API, worker, search, cache và download.
8. Giám sát tài nguyên chưa được bàn giao và lỗi đồng bộ.

Không xóa lịch sử creator/owner phục vụ tuân thủ chỉ vì account inactive.

### Project move / tenant move

Khi tài liệu chuyển từ P-10 sang P-20, owner cũ có thể không còn membership tại project mới. Cần đánh giá:

- Owner relation có được giữ nguyên không?
- Người owner hiện tại có đủ điều kiện ở project đích không?
- ACL và grant kế thừa theo project cũ có hết hiệu lực không?
- Có cần transfer owner để bảo đảm người chịu trách nhiệm ở project mới không?
- Các cache, token và link liên quan có được làm mới hoặc thu hồi không?

Cross-tenant move là thao tác nhạy cảm hơn vì liên quan **ranh giới tenant và dữ liệu**. Không tự biến `owner.id` thành quyền xuyên tenant chỉ bằng update `document.tenantId`.

### Archive, delete và retention

Một tài liệu đã archive có thể cho phép bỏ owner cuối cùng, nhưng các tác vụ retention/legal hold có thể yêu cầu giữ người chịu trách nhiệm hoặc ghi nhận custodian. Xóa resource không đồng nghĩa được xóa audit. Việc thay đổi trạng thái `archived` hoặc `deleted` phải theo action và policy riêng, không để user tự đổi field trạng thái nhằm bypass quy tắc owner cuối.

## 14. Bulk revoke và tự động hóa quản trị

API `POST /owners/revoke-batch` có thể nhận nhiều binding IDs, nhưng **không được kiểm tra quyền trên phần tử đầu rồi xóa cả lô**.

Một batch an toàn phải:

- Xác thực actor và xác minh action revoke trên **từng document/tenant/project/binding**.
- Kiểm tra last-owner invariant **sau tất cả thay đổi của lô**, không chỉ tại đầu batch.
- Xác định contract **all-or-nothing** hay **partial success** mà không tiết lộ binding ngoài quyền.
- Tránh deadlock bằng thứ tự khóa ổn định, idempotency và retry an toàn.
- Ghi audit kết quả của từng binding hoặc của batch theo contract, không đánh dấu những binding thất bại là success.
- Không nhận `isAdmin`, `skipApproval` hay `force=true` từ client để bỏ qua policy.

Ví dụ: lô revoke Lan và Mai trên cùng D-17 có hai owner. Mỗi phần tử riêng lẻ đều có thể “an toàn vì count=2”, nhưng **cả lô** sẽ khiến 0 owner và phải bị chặn nếu document active cần owner.

### Provisioning từ IdP và tái cấp sau revoke

Nếu nguồn sự thật là group membership trong IdP, xóa binding cục bộ có thể bị job đồng bộ cấp lại. Cần biết:

- Hệ thống nào là **authoritative source** cho ownership.
- Revoke phải được thực hiện ở nguồn đó hay được ghi dưới dạng **explicit deny/tombstone** có hiệu lực?
- Đồng bộ phát hiện xung đột thế nào?
- Khi mapping group→owner thay đổi, những grant nào phát sinh/biến mất?
- Lỗi đồng bộ có được quan sát và xử lý theo ràng buộc thời gian thu hồi không?

Tránh “đã revoke trên UI” nhưng quyền lại được cấp ở lần sync kế tiếp mà không có audit.

## 15. Audit và lý do thu hồi

Ownership revoke là sự kiện có ý nghĩa bảo mật và trách nhiệm nghiệp vụ; audit nên chứa **nguồn sự thật, người thực hiện, người bị ảnh hưởng, đối tượng, phạm vi, lý do, approval, kết quả commit và thời điểm hiệu lực**.

```json
{
  "schemaVersion": 1,
  "eventId": "evt-901",
  "eventType": "OWNER_BINDING_REVOKED",
  "occurredAt": "2026-11-28T11:00:00Z",
  "actorId": "user-mai",
  "targetSubjectId": "user-lan",
  "tenantId": "tenant-A",
  "projectId": "P-10",
  "resourceType": "document",
  "resourceId": "D-17",
  "bindingId": "own-501",
  "relation": "owner",
  "bindingVersionBefore": 8,
  "bindingVersionAfter": 9,
  "reasonCode": "ROLE_CHANGE",
  "approvalRequestId": "AR-501",
  "outcome": "COMMITTED",
  "policyVersion": "ownership-revoke-v3",
  "correlationId": "req-619"
}
```

Sự kiện `OWNER_BINDING_REVOKED / COMMITTED` chỉ được ghi như thành công khi thay đổi quan hệ **đã commit** theo hợp đồng. Nếu external graph hoặc cache chưa nhận event, cần tách event về **trạng thái đồng bộ**; không biến `outbox queued` thành tuyên bố mọi PEP đã ngừng dùng owner cũ.

Khi request bị chặn, ghi `AUTHORIZATION_DECIDED / DENY` hoặc `OWNER_REVOKE_DENIED` phù hợp, không ghi thành công. Nếu trạng thái không xác định vì database/PDP lỗi, cần phân biệt lỗi vận hành với một Deny thực sự.

**Không ghi** raw token, cookie, mật khẩu, OTP, nội dung tài liệu, secret, thông tin riêng tư không cần thiết hoặc phần mềm “debug” dump toàn bộ request body vào audit. Kho audit cũng phải có **authorization theo tenant/resource**, retention và cơ chế bảo vệ sửa/xóa.

### Phân biệt ba mốc trong vận hành

| Mốc | Ý nghĩa | Có thể tuyên bố gì? |
| --- | --- | --- |
| **Revoke requested** | Đã nhận yêu cầu | Chưa làm mất hiệu lực owner |
| **Binding revoked/committed** | Nguồn lưu quan hệ đã thay đổi | Không còn active ở nguồn này |
| **Effective revocation verified** | Các điểm thực thi được yêu cầu đã tôn trọng revocation fence/cache/graph | Có thể tuyên bố đáp ứng mức hiệu lực theo hợp đồng |

Đối với action rủi ro cao, có thể cần kiểm tra mốc thứ ba. Không có kiến trúc nào tự nhiên bảo đảm instant revocation trên toàn bộ token, cache và file chỉ nhờ một lệnh UPDATE.

## 16. Những lỗ hổng thường gặp

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Tin `ownerId` hoặc `isOwner` trong body | Client giả mạo relation hoặc target | Tra binding từ server theo tenant/resource |
| Kiểm tra actor có `editor` rồi cho revoke | Người sửa nội dung tước quyền owner | Permission `owner.revoke` riêng và scope rõ |
| Tenant admin A revoke owner ở tenant B | Cross-tenant privilege escalation | Tenant isolation của actor, document và binding |
| Revoke chỉ theo `subjectId` | Xóa hàng loạt relation ngoài ý định | Ràng document, tenant, binding, version |
| Nhầm `createdBy` với owner active | Người tạo giữ quyền sau revoke | Policy đọc relation active |
| Last-owner check ngoài transaction | Race tạo tài liệu không owner | Khóa/serialization và invariant |
| Không cho revoke target inactive | Không dọn được quyền owner tồn đọng | Phân biệt trạng thái actor/target |
| Chỉ xóa owner, không xử lý grant độc lập | User còn quyền khác ngoài chủ đích offboarding | Rà soát toàn bộ effective permission |
| Xóa cạnh direct nhưng group owner vẫn active | Quyền dẫn xuất vẫn còn | Kiểm tra mọi đường ReBAC hợp lệ |
| Cache Permit còn lưu owner cũ | Tiếp tục update/share sau revoke | Invalidate, epoch hoặc PDP recheck |
| JWT chứa owner quá lâu | Token cũ tiếp tục cấp quyền | Độ mới quyền và revocation strategy |
| Worker dùng quyền ở lúc enqueue | Xuất dữ liệu sau thời điểm revoke | Chính sách kiểm tra tại lúc thực thi |
| Chỉ đổi UI, chưa cập nhật quan hệ | User gọi API trực tiếp vẫn làm được | Server PEP là ranh giới bắt buộc |
| Graph sync chậm, API báo đã hoàn tất | Cửa sổ Permit theo dữ liệu cũ | Revocation fence và trạng thái hiệu lực |
| Batch revoke bỏ qua last-owner toàn lô | Xóa cả hai owner còn lại | Transaction theo document/batch |
| Revoke rồi tự cấp owner cho admin mặc định | Chiếm quyền ngoài mục đích | Action transfer/reassign riêng và approval |
| IdP đồng bộ cấp lại owner đã revoke | Thu hồi không bền vững | Đúng authoritative source/tombstone |
| Retry tạo nhiều event success | Audit sai, downstream xử lý lặp | Idempotency key và event ID |
| Lỗi PDP/DB thì fallback ALLOW | Fail-open gây nâng quyền | Deny by default/fail closed |
| Xóa log lịch sử khi revoke | Mất khả năng truy vết | Audit riêng, retention hợp lý |
| Không kiểm tra field/export/download | Dữ liệu vẫn bị phát sau revoke | PEP mọi đường truy cập |

## 17. Kiểm thử Ownership revoke

Bộ test cần xác nhận **quan hệ trong database/graph, effective permission ở mọi action, cache, job, audit và phản hồi API**, không chỉ status code của endpoint revoke.

Fixture:

```text
Tenant A / Project P-10:
  Lan: active member, owner D-17 và editor D-17
  Mai: active ownership_admin, quản lý P-10
  Bình: active member, owner D-17
  An: active member, không có owner relation D-17

D-17: tenant A, P-10, active, owners=[Lan,Bình]
D-18: tenant A, P-10, active, owner=[Lan]
D-19: tenant A, P-10, archived, owner=[Lan]
D-20: tenant A, P-20, active, owner=[An]
D-30: tenant B, P-30, active, owner=[Hà]

Quy tắc ví dụ:
  self-revoke khi không làm mất owner cuối;
  admin revoke-other cần approval đúng binding/version;
  archived cho phép unowned theo policy.
```

| Ca | Yêu cầu | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan tự revoke owner D-17 còn Bình | ALLOW nếu các điều kiện khác hợp lệ |
| 2 | Lan tự revoke owner D-18 active, owner duy nhất | **DENY: LAST_OWNER_MUST_TRANSFER** |
| 3 | Lan tự revoke owner D-19 archived, policy cho unowned | ALLOW |
| 4 | Lan revoke owner Bình D-17 mà không có quyền admin | **DENY** |
| 5 | Mai admin P-10 revoke owner Lan D-17 với approval hợp lệ | ALLOW |
| 6 | Mai revoke owner Lan D-17 không có approval | **DENY** |
| 7 | Mai dùng approval của D-17 để revoke D-18 | **DENY** vì sai resource |
| 8 | Mai dùng approval dành cho Bình để revoke Lan | **DENY** vì sai target |
| 9 | Mai dùng approval với version binding cũ | **DENY/conflict**, không áp lên version mới |
| 10 | Mai admin P-10 revoke owner An của D-20/P-20 | **DENY** ngoài managed project |
| 11 | Mai admin tenant A revoke owner Hà D-30 tenant B | **DENY** cross-tenant |
| 12 | An gửi `isOwner=true` để tự revoke D-17 | **DENY**, không có binding |
| 13 | Client gửi `activeOwnerCount=2` trong body | Bỏ qua giá trị client |
| 14 | Client gửi `approved=true` thay approval server | Không thành Permit |
| 15 | Target owner đã bị disable, admin đủ quyền yêu cầu revoke | Có thể ALLOW; không đòi target active |
| 16 | Actor admin đã bị disable, approval còn cũ | **DENY**, actor phải active |
| 17 | Revoke owner Lan D-17 khi editor Lan còn active | Owner-derived share mất; editor-derived update có thể còn |
| 18 | Revoke owner trực tiếp nhưng Lan còn group owner | Kiểm tra đường quyền từ group, không suy đã mất mọi quyền |
| 19 | Lan đã revoke owner D-17 rồi thử `document.share` | **DENY** nếu không có căn cứ khác |
| 20 | Owner cũ gọi `document.update` qua GraphQL | Kiểm tra lại effective permission |
| 21 | Owner cũ gọi `attachment.download` | Không cấp URL từ owner relation đã revoke |
| 22 | Worker export job tạo trước revoke, chạy sau revoke | Không vượt chính sách về quyền tại lúc chạy |
| 23 | Cache giữ `owner=true` trước revoke | Không cấp Permit quá mức nhất quán cho phép |
| 24 | Token cũ chứa claim owner | Không được tin claim stale cho action nhạy cảm |
| 25 | Hai request đồng thời revoke Lan và Bình D-17 | Không thể làm active D-17 còn 0 owner |
| 26 | Transfer owner và revoke cùng document chạy đồng thời | Kết quả nguyên tử, một phiên bản nhất quán |
| 27 | Revoke update trả affectedRows=0 | Không tạo event “COMMITTED” sai |
| 28 | Audit insert trong transaction thất bại | Rollback binding, không báo success |
| 29 | Outbox insert thất bại | Rollback nếu outbox bắt buộc |
| 30 | Outbox consumer gửi lại cùng event | Downstream idempotent, không tạo cạnh trái phép |
| 31 | Graph store timeout sau DB commit | Không báo effective revocation nếu chưa đạt contract |
| 32 | Khi graph chưa sync, PEP nhận decision cũ | Revocation fence chặn Permit không hợp lệ |
| 33 | Retry cùng idempotency key sau commit | Không nhân đôi thay đổi/bằng chứng success |
| 34 | Replay approval đã dùng với binding revision mới | **DENY**, không tái sử dụng ngoài thẩm quyền |
| 35 | Batch revoke hai owner cuối của D-17 | Chặn nếu policy cấm orphan |
| 36 | Offboarding Lan, source IdP còn mapping group owner | Không tự coi local revoke đã đủ |
| 37 | Archive D-18 trước khi revoke | Kết quả theo policy/unowned và state đáng tin tại commit |
| 38 | RLS/tenant scope thiếu hoặc sai khi truy vấn binding | Không thao tác quan hệ của tenant khác |
| 39 | Resource soft-deleted, request revoke thường | Quyết định theo policy resource lifecycle; không fallback public |
| 40 | PDP/DB membership unavailable | **Fail closed**, không thực hiện thao tác |
| 41 | Owner cũ còn viewer grant riêng | `document.read` có thể còn, cần kiểm tra riêng |
| 42 | Không có approval nhưng actor chỉnh payload thành `self=true` | Self-revoke được xác định bằng actorId == binding.subjectId từ server |
| 43 | API list/search tài liệu owned sau revoke | Không tiếp tục liệt kê theo owner relation cũ |
| 44 | Audit query tenant B từ admin A | DENY theo quyền đọc audit |
| 45 | Revoke đã commit nhưng UI hiển thị owner cũ | UI/cached view phải cập nhật, API không dựa UI |
| 46 | Một endpoint cũ dùng `createdBy` để cấp quyền | Regression test bắt và sửa đường bypass |

### Pseudocode test transaction và quyền sau revoke

```ts
test("không được revoke last owner của document active", async () => {
  const response = await api.post(
    "/tenants/A/projects/P-10/documents/D-18/owners/user-lan/revoke",
  ).asUser("user-lan").withBody({ reasonCode: "HANDOVER" });

  expect(response.status).toBe(403);
  expect(await owners.isActive("A", "D-18", "user-lan"))
    .toBe(true);
});

test("revoke owner không xóa grant editor độc lập", async () => {
  await revokeOwnerAsApprovedAdmin("A", "D-17", "user-lan");

  expect(await owners.isActive("A", "D-17", "user-lan"))
    .toBe(false);
  expect(await grants.hasEditor("A", "D-17", "user-lan"))
    .toBe(true);
  expect(await permissions.can("user-lan", "document.share", "D-17"))
    .toBe(false);
});

test("audit bắt buộc lỗi thì không commit revoke", async () => {
  auditRepository.failNextInsert();
  const before = await owners.snapshot("A", "D-17", "user-lan");

  const response = await revokeOwnerAsApprovedAdmin(
    "A", "D-17", "user-lan",
  );

  expect(response.status).not.toBe(200);
  expect(await owners.snapshot("A", "D-17", "user-lan"))
    .toEqual(before);
});

test("revoke song song không làm mất owner cuối", async () => {
  const results = await Promise.all([
    revokeOwnerAsApprovedAdmin("A", "D-17", "user-lan"),
    revokeOwnerAsApprovedAdmin("A", "D-17", "user-binh"),
  ]);

  expect(await owners.countActive("A", "D-17")).toBeGreaterThanOrEqual(1);
  expect(results.filter((r) => r.status === 200).length).toBeLessThanOrEqual(1);
});
```

Đây là **pseudocode kiểm thử**: helper, endpoint và semantics status phải tương ứng với sản phẩm thật. Test concurrency cần dùng giao dịch database thật, không chỉ mock hàm đếm. Nếu một test Deny vẫn tạo audit về **nỗ lực bị từ chối**, đó là hành vi hợp lệ; điều phải vắng mặt là **audit/relation thay đổi thành công giả**.

## 18. Bài tập tình huống

Một sản phẩm quản lý hồ sơ dự án có chính sách:

- Tenant A và B tách biệt.
- Mỗi hồ sơ `active` phải có ít nhất một owner.
- Owner có quyền `file.read`, `file.update` khi `draft` và `file.share` nếu classification không phải `restricted`.
- Editor có `file.read` và `file.update` riêng; không được revoke owner khác.
- Tự bỏ owner được phép khi còn owner khác.
- `ownership_admin` của đúng project được revoke owner khác sau approval độc lập ràng buộc với binding và version.
- Hồ sơ `archived` có thể không còn owner.
- Revoke phải hiệu lực trước các lần thực thi action nhạy cảm tiếp theo theo hợp đồng; audit bắt buộc cùng transaction.

Fixture:

| Đối tượng | Tình trạng |
| --- | --- |
| An | Owner và editor F-10, tenant A/P-1 |
| Bình | Đồng owner F-10, tenant A/P-1 |
| Mai | Ownership admin tenant A/P-1 |
| Chi | Owner duy nhất F-20 active, tenant A/P-1 |
| Dũng | Owner F-30, tenant B/P-2 |
| F-10 | Active, draft, internal, owner An+Bình |
| F-20 | Active, draft, internal, owner Chi |
| F-30 | Active, draft, restricted, tenant B |
| F-40 | Archived, owner An, tenant A/P-1 |

**Hãy phân tích:**

| Tình huống | Kết quả gợi ý |
| --- | --- |
| An tự bỏ owner F-10 | **ALLOW** nếu còn Bình, các điều kiện khác hợp lệ |
| Sau revoke, An thử `file.share` F-10 | **DENY** nếu owner là nguồn quyền share duy nhất |
| Sau revoke, An thử `file.update` F-10 | Có thể **ALLOW** vì An còn editor, nếu policy và trạng thái đủ |
| Chi tự bỏ owner F-20 | **DENY** khi F-20 active chỉ có một owner |
| Mai revoke owner của Chi trên F-20, approval hợp lệ | **DENY** nếu sẽ tạo orphan trái policy; cần transfer |
| Mai revoke owner Bình ở F-10, approval sai version | **DENY/conflict** |
| Mai revoke owner Dũng trên F-30 tenant B | **DENY**, không quản lý tenant B |
| An yêu cầu bỏ owner F-40 archived | Có thể **ALLOW** theo chính sách unowned archived |
| Worker của An đã enqueue export trước revoke | Phải kiểm tra thời điểm hiệu lực/delegation được phép tại lúc thực thi |
| Revoke DB commit nhưng graph vẫn trả old owner | Cần fence hoặc cơ chế nhất quán trước khi tuyên bố revoke hoàn toàn |
| Cả An và Bình cùng tự revoke trong hai request đồng thời | Không cho F-10 active có 0 owner sau commit |
| Admin tìm cách dùng `PATCH /files/F-10` đổi `ownerId` | **Không được** coi update chung là revoke/transfer |

**Câu hỏi mở:** Vì sao tổ chức không thể dùng một lệnh “revoke ownership của An” để khẳng định An đã bị cấm truy cập tất cả dữ liệu liên quan F-10?

**Gợi ý:** Ownership chỉ là **một nguồn quyền**. An có thể còn editor/grant riêng, nhóm có quyền kế thừa, task đang chạy, token cũ hoặc URL đã phát. Phải xác định mục tiêu là “mất quyền owner” hay “mất toàn bộ quyền”, liệt kê các nguồn quyền và kiểm tra ở từng PEP trước khi khẳng định hiệu lực.

## Ghi nhớ

**Ownership revoke** là việc **thu hồi có kiểm soát một quan hệ owner đang hiệu lực**, không phải chỉ xóa trường `ownerId`, xóa tài nguyên hoặc tự động thu hồi mọi grant. Server phải xác thực actor, đánh giá đúng quyền `document.owner.revoke` trên **binding/resource/tenant cụ thể**, kiểm tra self/admin revoke, approval và bất biến last-owner, rồi cập nhật **nguyên tử** với audit/outbox và chống race/idempotency. Sau revoke, hệ thống phải tính lại **effective permission** từ mọi nguồn RBAC, ReBAC, ACL, ABAC, membership và kế thừa; kiểm soát cache, token, worker, signed URL và graph sync theo hợp đồng thời điểm hiệu lực. Nếu thiếu dữ kiện quyền, gặp conflict hoặc lỗi PDP/DB, phải **deny by default / fail closed**, không để lỗi hoặc dữ liệu cũ tạo ra Permit.
