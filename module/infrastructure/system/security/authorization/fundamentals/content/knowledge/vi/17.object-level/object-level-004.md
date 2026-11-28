# Kiểm tra object state trong phân quyền cấp đối tượng

## 1. Vì sao trạng thái của một object quyết định quyền truy cập?

**Object-level authorization** là việc xác định một chủ thể được thực hiện một hành động trên **đối tượng cụ thể** hay không. Một phần quan trọng của quyết định đó là **object state**: trạng thái hiện tại của đối tượng trong vòng đời nghiệp vụ.

Ví dụ, cùng một người dùng có role `editor`, cùng action `document:update-content`, cùng document `D42`, nhưng quyết định có thể khác:

```text
Document D42 đang draft:
  editor là owner, cùng tenant => có thể được sửa nội dung.

Document D42 đã published:
  vẫn là editor và owner => không được sửa qua action thông thường.

Document D42 đã deleted:
  không được đọc/sửa qua các API thông thường.
```

Vì vậy, không thể thay `can(subject, action, resource, context)` bằng “subject có role `editor`”. Quyền theo vai trò thường mô tả **khả năng thực hiện loại action**, còn chính sách theo object cần xác định **trạng thái của đúng bản ghi được truy cập**.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, kiểm tra object state là phần liên kết **RBAC/ABAC, quyền sở hữu hoặc ACL, ranh giới tenant, enforcement tại server, quản lý policy và kiểm thử lỗi truy cập BOLA/IDOR**.

**Nguyên tắc cốt lõi:** action chỉ được thực thi khi có quyết định `PERMIT` cuối cùng hợp lệ, được tính từ **resource thực, trạng thái hiện hành và phạm vi đã xác minh**. Không có rule phù hợp hoặc không thể xác minh trạng thái thì không được tự cho phép.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **object state**, **permission**, **role**, **resource ownership** và **workflow transition**.
2. Thiết kế ma trận **action × object state × subject × tenant** có thể kiểm thử.
3. Kiểm tra trạng thái object từ nguồn tin cậy, không dựa vào state do client khai báo.
4. Phân quyền cho thao tác **đọc, sửa, chuyển trạng thái, xuất và khôi phục** theo những chính sách riêng.
5. Ngăn **time-of-check to time-of-use (TOCTOU)** bằng cập nhật có điều kiện và cơ chế nhất quán phù hợp.
6. Kiểm thử cả quyết định từ chối và trạng thái dữ liệu sau các request bị từ chối.

## 2. Object state là gì? Không phải mọi thuộc tính đều là state

Trong ứng dụng quản lý tài liệu, một object có thể chứa:

```text
Document {
  id, tenantId, ownerId, createdBy,
  status, classification, version,
  content, createdAt, updatedAt
}
```

Trong đó:

- `status`: **trạng thái workflow** như `draft`, `in_review`, `published`, `archived`, `deleted`.
- `classification`: mức nhạy cảm như `internal` hoặc `restricted`, có thể ảnh hưởng tới quyền nhưng không nhất thiết là một bước workflow.
- `tenantId`: ranh giới sở hữu dữ liệu; là thuộc tính scope, không phải trạng thái lifecycle.
- `ownerId`, `createdBy`: quan hệ chủ thể–object; dùng trong chính sách ownership và separation of duties.
- `version`: phiên bản bản ghi để phát hiện thay đổi đồng thời; không đồng nghĩa policy version.

**Object state** có thể rộng hơn một trường enum. Một hóa đơn có `status=pending`, `locked=true`, `amount`, `approvalDeadline`; một ticket có `status=open` nhưng bị `legalHold`. Policy thực tế có thể kết hợp nhiều trạng thái/thuộc tính để quyết định có được thao tác hay không.

| Thuộc tính | Vai trò trong authorization | Ví dụ |
| --- | --- | --- |
| Workflow state | Điều kiện action/transition | Chỉ sửa document ở `draft` |
| Ownership/assignment | Điều kiện trên đúng object | Editor chỉ sửa tài liệu của mình |
| Tenant scope | Rào chắn phân vùng dữ liệu | Không tác động tài liệu tenant khác |
| Classification | Điều kiện bảo mật dữ liệu | `restricted` đòi ACL và MFA |
| Retention/legal hold | Điều kiện chặn delete/archive | Không xóa object bị giữ để tuân thủ |
| Version | Tính nhất quán giữa check và ghi | Chỉ ghi nếu version chưa đổi |

Một yêu cầu có thể thiếu quyền dù **mọi điều kiện state đều đúng**. Ngược lại, có role đúng nhưng object đã ở trạng thái không cho phép thì phải từ chối.

## 3. Ví dụ vòng đời tài liệu và các trạng thái được bảo vệ

Giả sử hệ thống có năm trạng thái:

| State | Ý nghĩa nghiệp vụ | Action thường cần quy tắc riêng |
| --- | --- | --- |
| `draft` | Bản nháp đang soạn | Đọc giới hạn, cập nhật nội dung, gửi review |
| `in_review` | Đang được kiểm tra | Đọc bởi reviewer, duyệt hoặc trả lại để sửa |
| `published` | Đã phát hành | Đọc theo chính sách, xuất dữ liệu, đưa vào lưu trữ |
| `archived` | Không còn trong luồng làm việc chủ động | Đọc bởi người có quyền lưu trữ; không sửa thường |
| `deleted` | Đã xóa mềm hoặc bị đánh dấu không truy cập | Không hiện qua API thường; phục hồi cần policy riêng |

Sơ đồ chuyển trạng thái minh họa:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> in_review: submit-review
    in_review --> draft: request-changes
    in_review --> published: publish
    published --> archived: archive
    archived --> published: restore-publication (policy riêng)
    draft --> deleted: delete (policy riêng)
    archived --> deleted: delete (policy riêng)
```

Các cạnh là **khả năng chuyển trạng thái về mặt nghiệp vụ**, không phải quyền tự động. Mỗi transition cần một action, actor, ràng buộc trạng thái, scope, điều kiện dữ liệu và kiểm toán. Ví dụ bài này **không cấp** `document:delete` hoặc `document:restore-publication` qua evaluator minh họa; các cạnh này cần policy riêng nếu sản phẩm hỗ trợ.

### Hai câu hỏi không được gộp làm một

1. **Transition hợp lệ không?** Ví dụ `draft → published` có bị cấm vì phải qua review?
2. **Chủ thể này được thực hiện transition hợp lệ đó không?** Ví dụ `reviewer` được publish nhưng không được tự duyệt tài liệu do chính mình tạo.

Một state machine thuần nghiệp vụ có thể trả “transition hợp lệ”, trong khi PDP vẫn phải trả `DENY` vì sai subject/tenant. Ngược lại, role có permission `publish` nhưng state machine không hỗ trợ `archived → published` trực tiếp thì cũng không được thực thi.

## 4. Từ yêu cầu nghiệp vụ đến ma trận action × state

Giả sử sản phẩm có các role theo tenant: `viewer`, `editor`, `reviewer`, `tenant_admin`, `auditor`. Các quy tắc minh họa:

1. Mọi action đòi membership **active** ở tenant hiện hành được server xác minh.
2. Object thực phải thuộc tenant đó; không dùng role `tenant_admin@T1` trên object `T2`.
3. Tài liệu `draft` chỉ người sở hữu với role `editor`, hoặc `tenant_admin` có quyền nghiệp vụ phù hợp, được đọc. Trong bài này admin **không được sửa nội dung nháp thay owner**.
4. `editor` sở hữu document được `update-content` hoặc `submit-review` khi state là `draft`.
5. `reviewer` được đọc tài liệu `in_review` cùng tenant; được `publish` khi MFA hợp lệ và **không phải người tạo tài liệu**.
6. Tài liệu `published` có classification `internal` được đọc bởi thành viên với role hợp lệ. Với `restricted`, chỉ người có ACL đọc và MFA được phép.
7. `tenant_admin` được `archive` tài liệu `published`; không tự được xóa hoặc khôi phục tài liệu.
8. `auditor` được đọc tài liệu `archived` cùng tenant, với điều kiện dữ liệu nhạy cảm nếu có.
9. State `deleted` không được trả nội dung qua API thông thường.
10. Action không được liệt kê **mặc định không cho phép**.

### Ma trận trạng thái và action

| Action | `draft` | `in_review` | `published` | `archived` | `deleted` |
| --- | --- | --- | --- | --- | --- |
| `document:read` | Editor là owner hoặc admin | Reviewer hoặc admin | Member được phép theo classification/ACL/MFA | Auditor hoặc admin; kiểm tra classification | Không |
| `document:update-content` | Editor là owner | Không | Không | Không | Không |
| `document:submit-review` | Editor là owner | Không | Không | Không | Không |
| `document:publish` | Không | Reviewer khác người tạo, MFA | Không | Không | Không |
| `document:archive` | Không | Không | Tenant admin | Không | Không |
| `document:delete` | **Chưa cấp quyền** | **Chưa cấp quyền** | **Chưa cấp quyền** | **Chưa cấp quyền** | **Chưa cấp quyền** |

Mỗi ô “được phép” đều còn phụ thuộc **cùng tenant, membership active và dữ liệu hợp lệ**. Ma trận state không tự thay thế kiểm tra **ownership, relation, classification, permission và context**.

### Phân biệt đọc, cập nhật và chuyển trạng thái

`document:update-content` không nên tự đổi `status` thành `published`. Việc publish có thể kích hoạt kiểm toán, phát thông báo, tạo bản PDF và đưa nội dung ra công khai; đó là **action nhạy cảm riêng** với precondition riêng.

Tương tự, `document:read` không đương nhiên cho phép `document:export` hoặc truy cập file đính kèm; những đường dữ liệu đó cần policy và kiểm tra object state tương ứng.

## 5. Đặc tả policy theo subject – action – resource – context

Một yêu cầu authorization ở mức object có dạng:

```text
can(subject, action, document, context)
```

| Thành phần | Dữ kiện cần kiểm tra | Nguồn tin cậy |
| --- | --- | --- |
| Subject | ID, membership role và active trong tenant | Session đã xác thực + kho membership/IAM |
| Action | `document:publish`, `document:update-content`, ... | Route và service method phía server |
| Resource | Document ID, `tenantId`, `status`, `ownerId`, `createdBy`, `classification`, `version` | Database/resource service có thẩm quyền |
| Context | Active tenant, MFA, phiên, thời điểm nếu chính sách cần | Server/session/IdP đáng tin cậy |
| Policy | Rule hiện hành, combining semantics, version | Bản đã được quản trị và phát hành |

Một policy YAML **minh họa ý tưởng**, không phải cú pháp sẵn có của engine:

```yaml
policyId: document-object-state
version: 1
defaultEffect: DENY
scope: tenant

globalConstraints:
  - membership.active == true
  - membership.tenantId == verifiedActiveTenantId
  - document.tenantId == verifiedActiveTenantId
  - document.status in [draft, in_review, published, archived, deleted]

rules:
  - id: allow-owner-edit-draft
    effect: PERMIT
    action: document:update-content
    when:
      - membership.role == editor
      - document.status == draft
      - document.ownerId == subject.id
      - proposedChange.fields == [content]

  - id: allow-owner-submit-review
    effect: PERMIT
    action: document:submit-review
    when:
      - membership.role == editor
      - document.status == draft
      - document.ownerId == subject.id

  - id: allow-independent-publish
    effect: PERMIT
    action: document:publish
    when:
      - membership.role == reviewer
      - document.status == in_review
      - document.createdBy != subject.id
      - context.mfaVerified == true

  - id: allow-admin-archive
    effect: PERMIT
    action: document:archive
    when:
      - membership.role == tenant_admin
      - document.status == published

  # read rules theo state/classification được định nghĩa riêng.
```

**Cảnh báo về ngữ nghĩa:** các điều kiện `globalConstraints` trong ví dụ phải được engine thực thi như rào chắn bắt buộc cho mọi rule, không phải quy tắc có thể bỏ qua khi một rule khác trả `PERMIT`. Nếu thiếu `tenantId`, `status` hoặc membership vì lỗi PIP, không được mặc định giả điều kiện đúng.

## 6. Đọc state từ nguồn nào? Chống giả mạo object state

Client có thể sửa `documentId`, `status`, `ownerId`, `tenantId`, `role` trong URL hoặc JSON. Chúng **không phải bằng chứng** về tình trạng tài nguyên thật.

### Phản ví dụ: tin state do client gửi

```ts
// KHÔNG AN TOÀN: client tự tuyên bố tài liệu đang là draft.
async function unsafeUpdate(req: Request) {
  const body = await req.json();
  if (body.status === "draft") {
    return db.document.update({
      where: { id: body.documentId },
      data: { content: body.content },
    });
  }
}
```

Người gọi có thể gửi `status="draft"` dù bản ghi đã `published`, hoặc đổi ID để sửa tài liệu của người khác.

### Yêu cầu đối với nguồn dữ kiện

| Thuộc tính | Nguồn nên dùng | Nếu không thể xác minh |
| --- | --- | --- |
| `subject.id` | Token/session đã kiểm tra chữ ký và hiệu lực | Không có subject tin cậy; dừng |
| `membership.role`, `active`, `tenantId` | Membership store có scope | Không cấp quyền; phân biệt vắng mặt với timeout |
| `document.status` | Database/resource owner hiện hành | Lỗi đánh giá, không lấy state từ body làm thay |
| `document.ownerId`, `createdBy` | Bản ghi/quan hệ đáng tin cậy | Không suy đoán ownership |
| `document.tenantId` | Bản ghi thực, đối chiếu tenant đã xác minh | Không trả dữ liệu chéo tenant |
| `document.classification` | Metadata do server quản lý | Không mặc định về `internal` |
| `document.version` | DB/version điều khiển đồng thời | Không ghi khi trạng thái đã đổi |
| `context.mfaVerified` | Session/IdP đã xác minh | Không tin cờ MFA do client tự khai |

Đặc biệt, **tra cứu thành công nhưng không có document** khác với **DB bị timeout**. Trường hợp đầu có thể trả `404`; trường hợp sau là lỗi vận hành/đánh giá, vẫn không thực thi nhưng cần ghi nhận chính xác.

Một truy vấn đọc đối tượng minh họa:

```sql
SELECT id, tenant_id, owner_id, created_by,
       status, classification, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` là tenant được server xác minh đối với subject, không phải một tham số client có quyền quyết định. Nếu ID là duy nhất toàn hệ thống thì vẫn cần **đối chiếu scope tenant**; ID khó đoán không thay thế authorization.

## 7. Vị trí của kiểm tra state trong PEP–PIP–PDP

**PEP (Policy Enforcement Point)** bắt buộc quyết định tại API/service. **PIP (Policy Information Point)** cung cấp state và các thuộc tính hiện hành. **PDP (Policy Decision Point)** kết hợp rule RBAC/ABAC/ACL để trả quyết định. **PAP (Policy Administration Point)** quản lý policy/version và quá trình phê duyệt thay đổi.

```mermaid
flowchart TD
    A["Client yêu cầu action trên document ID"] --> B["PEP xác thực user và tenant"]
    B --> C["PIP tải membership và document thật theo tenant"]
    C --> D{"Dữ liệu state và các thuộc tính đáng tin?"}
    D -->|Không / lỗi| E["Không thực thi; lỗi đánh giá/404 phù hợp"]
    D -->|Có| F["PDP xét role, action, tenant, owner, state, context"]
    F --> G{"Decision cuối PERMIT hợp lệ?"}
    G -->|Không| H["PEP chặn action và audit"]
    G -->|Có| I["Kiểm tra precondition tại lúc thực thi"]
    I --> J{"Vẫn hợp lệ?"}
    J -->|Không| K["Không ghi; conflict/từ chối phù hợp"]
    J -->|Có| L["Thực thi action đúng phạm vi"]
    E --> M["Log lỗi đánh giá phù hợp"]
    K --> M
    L --> N["Audit kết quả"]
```

Quy trình có thể rút gọn hoặc phân phối qua nhiều service. Một số PDP tự tải thuộc tính qua PIP. Nhưng **object state chỉ có ý nghĩa bảo mật khi PEP thật sự chặn tất cả đường thực thi nếu không có `PERMIT` hợp lệ**.

### Quy tắc từ chối và lỗi đánh giá

| Tình huống | Ý nghĩa | Hành vi tại PEP |
| --- | --- | --- |
| `editor` cố sửa `published` | Đã biết state không cho phép | `DENY`, không ghi |
| `reviewer` cố publish tài liệu do mình tạo | Không đạt điều kiện SoD | `DENY`, không ghi |
| `tenant_admin@T1` sửa document T2 | Sai ranh giới tenant | `DENY` hoặc phản hồi ẩn đối tượng; không ghi |
| Document lookup trả không tìm thấy | Không có object trong phạm vi tra cứu | Không tiết lộ dữ liệu; thường `404` |
| PIP timeout, không đọc được status | Không thể đánh giá state đáng tin | Lỗi đánh giá, không thực thi |
| Trạng thái lạ do dữ liệu lỗi/schema lệch | Policy không nhận biết state | Không cấp quyền; báo lỗi dữ liệu |
| Policy trả `NOT_APPLICABLE` | Rule không áp dụng | Xét rule khác; không có `PERMIT` cuối thì chặn |
| Engine trả `INDETERMINATE` | Không thể kết luận do lỗi | Chặn thực thi và ghi nhận lỗi đánh giá |

**Default deny** không có nghĩa mọi lỗi phải trả `403`. API có thể chọn `401`, `403`, `404`, `409` hoặc `500`/`503` tùy bản chất và hợp đồng, nhưng không có nhánh nào được thực thi action khi chưa có `PERMIT` cuối hợp lệ.

## 8. Ví dụ TypeScript: định nghĩa đối tượng, hành động và decision

Ví dụ sau tập trung vào **quy tắc trạng thái và quyền truy cập**; đó là mã minh họa, không gắn với một framework.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin" | "auditor";
type DocumentStatus =
  | "draft"
  | "in_review"
  | "published"
  | "archived"
  | "deleted";
type Classification = "internal" | "restricted";

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  status: DocumentStatus;
  classification: Classification;
  version: number;
  readerAclIds: readonly string[];
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentAction =
  | "document:read"
  | "document:update-content"
  | "document:submit-review"
  | "document:publish"
  | "document:archive";

type AuthorizationInput = {
  subjectId: string;
  activeTenantId: string;
  membership: Membership | null;
  document: Document | null;
  action: string;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

const allowedRoles: readonly Role[] = [
  "viewer", "editor", "reviewer", "tenant_admin", "auditor",
];
const allowedStatuses: readonly DocumentStatus[] = [
  "draft", "in_review", "published", "archived", "deleted",
];
```

Phân biệt **loại action đã định nghĩa** với chuỗi request thực tế là chủ ý: client có thể gửi giá trị bất kỳ, nên evaluator phải **từ chối action lạ**. Các kiểu TypeScript không tự kiểm chứng dữ liệu JSON/DB tại runtime; adapter cần kiểm tra schema, các trường ID và kiểu `version`, `readerAclIds` trước khi gọi evaluator.

## 9. TypeScript: đánh giá state kết hợp RBAC, tenant và ownership

```ts
function authorizeDocument(input: AuthorizationInput): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });
  const permit = (reasonCode: string): Decision =>
    ({ effect: "PERMIT", reasonCode });

  const { subjectId, activeTenantId, membership: m, document: d } = input;

  if (!m || m.active !== true) return deny("no-active-membership");
  if (!d) return deny("document-not-found");

  // Không tin dữ liệu sai schema hoặc trạng thái chưa được policy biết tới.
  if (!allowedRoles.includes(m.role) ||
      !allowedStatuses.includes(d.status) ||
      (d.classification !== "internal" &&
       d.classification !== "restricted") ||
      !Number.isSafeInteger(d.version) || d.version < 0 ||
      !Array.isArray(d.readerAclIds)) {
    throw new Error("invalid-authorization-attributes");
  }
  if (m.userId !== subjectId ||
      m.tenantId !== activeTenantId ||
      d.tenantId !== activeTenantId) {
    return deny("tenant-or-subject-mismatch");
  }
  if (d.status === "deleted") return deny("deleted-resource");

  const isRestricted = d.classification === "restricted";
  const canReadRestricted =
    d.readerAclIds.includes(subjectId) && input.mfaVerified === true;

  switch (input.action) {
    case "document:read":
      // Rào chắn classification áp cho mọi dạng đọc.
      if (isRestricted && !canReadRestricted) {
        return deny("restricted-read-requires-acl-and-mfa");
      }
      if (d.status === "draft" &&
          ((m.role === "editor" && d.ownerId === subjectId) ||
            m.role === "tenant_admin")) {
        return permit("draft-read");
      }
      if (d.status === "in_review" &&
          (m.role === "reviewer" || m.role === "tenant_admin")) {
        return permit("review-read");
      }
      if (d.status === "published") {
        return permit("published-read");
      }
      if (d.status === "archived" &&
          (m.role === "auditor" || m.role === "tenant_admin")) {
        return permit("archive-read");
      }
      break;

    case "document:update-content":
    case "document:submit-review":
      if (d.status === "draft" &&
          m.role === "editor" && d.ownerId === subjectId) {
        return permit("owner-draft-action");
      }
      break;

    case "document:publish":
      if (d.status === "in_review" &&
          m.role === "reviewer" &&
          d.createdBy !== subjectId &&
          input.mfaVerified === true) {
        return permit("independent-reviewer-publish");
      }
      break;

    case "document:archive":
      if (d.status === "published" && m.role === "tenant_admin") {
        return permit("tenant-admin-archive");
      }
      break;
  }

  return deny("no-applicable-permit-rule");
}
```

### Phân tích các nhánh quan trọng

- `document:read` phải **theo state**: nội dung nháp, đang review, đã xuất bản và lưu trữ có đối tượng người đọc khác nhau.
- Rào chắn `restricted` yêu cầu ACL đọc và MFA với **mọi nhánh đọc** trong ví dụ, không chỉ tài liệu published.
- Editor được sửa nháp do mình sở hữu, nhưng role `editor` không tạo quyền sửa mọi document cùng tenant.
- Reviewer **không được tự publish tài liệu do chính mình tạo** (*dynamic separation of duties*).
- `tenant_admin` không tự được `publish` hoặc `update-content`; đặc quyền phải được mô tả tường minh, không suy từ tên role.
- `document:delete`, `document:restore-publication` và action lạ không có nhánh `PERMIT`, vì thế mặc định bị chặn.

**Giới hạn có chủ đích của ví dụ:** hàm chỉ đánh giá quyền theo input đã được xác minh; chưa tự tải DB, chưa xác thực session, chưa bảo vệ field-level payload, chưa thiết lập transaction và chưa xử lý rule deny phức tạp từ engine khác. Với dữ liệu bắt buộc sai kiểu, ví dụ **ném lỗi đánh giá**, để PEP chặn thực thi và ghi nhận lỗi thay vì dùng giá trị mặc định thuận lợi cho phép.

## 10. Thực thi ở API: không dựa vào state trong request body

Một endpoint `PATCH /documents/{id}/content` nên thực hiện:

1. Xác thực session lấy `subjectId`; xác minh active tenant tại server.
2. Parse và kiểm tra payload **chỉ cho phép trường `content`**, giới hạn độ dài/kiểu dữ liệu.
3. Tải membership và document thật trong đúng tenant; phân biệt bản ghi không có với lỗi kết nối.
4. Gọi evaluator với action **do endpoint định nghĩa**: `document:update-content`.
5. Nếu không phải `PERMIT` cuối hợp lệ, không thực thi.
6. Ghi thay đổi với điều kiện tenant, owner, state, version và membership còn phù hợp **ngay khi ghi**.
7. Ghi audit kết quả và phản hồi không làm lộ dữ liệu không được phép.

Mẫu handler TypeScript (các hàm repository/service được giả định):

```ts
async function updateDocumentContent(request: Request, documentId: string) {
  const session = await requireValidSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);
  const { content } = parseContentOnlyPayload(await request.json());

  let doc: Document | null;
  let membership: Membership | null;
  let decision: Decision;
  try {
    // Adapter phải validate schema từ DB và không tự điền field thiếu.
    [doc, membership] = await Promise.all([
      findDocumentInTenant(documentId, tenantId),
      loadMembership(session.userId, tenantId),
    ]);
    decision = authorizeDocument({
      subjectId: session.userId,
      activeTenantId: tenantId,
      membership,
      document: doc,
      action: "document:update-content",
      mfaVerified: await getVerifiedMfaState(session),
    });
  } catch (error) {
    await auditAuthorizationFailureBestEffort({
      subjectId: session.userId,
      action: "document:update-content",
      documentId,
      reason: "authorization-data-unavailable",
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect !== "PERMIT" || !doc) {
    // Có thể chọn 404 để tránh tiết lộ object ngoài phạm vi.
    throw new ForbiddenError();
  }

  const updated = await updateContentWithPreconditions({
    documentId: doc.id,
    verifiedTenantId: tenantId,
    subjectId: session.userId,
    expectedVersion: doc.version,
    content,
  });
  if (!updated) throw new ConflictOrAccessChangedError();

  await recordAuthorizedUpdateAudit({
    actorId: session.userId,
    documentId: doc.id,
    tenantId,
    action: "document:update-content",
    oldVersion: doc.version,
    newVersion: updated.version,
  });
  return toAuthorizedDocumentView(updated);
}
```

**Không dùng** `body.status === "draft"` hoặc `body.ownerId === session.userId` như căn cứ quyền. `parseContentOnlyPayload` phải từ chối payload có `ownerId`, `status`, `tenantId`, `classification` hoặc những trường ngoài allowlist, để ngăn **mass assignment**.

Hàm `recordAuthorizedUpdateAudit` chạy sau ghi trong ví dụ. Nếu nghiệp vụ yêu cầu audit bền vững là **điều kiện bắt buộc của update**, phải ghi audit cùng transaction hoặc transactional outbox; không xem “ghi log thất bại” là bằng chứng thao tác chưa commit.

## 11. TOCTOU: state có thể đổi sau khi PDP trả PERMIT

**Time-of-check to time-of-use (TOCTOU)** là khoảng chênh giữa lúc kiểm tra quyền và lúc thực hiện thay đổi. Nếu API đọc `status=draft`, PDP trả `PERMIT`, nhưng một request khác publish tài liệu trước khi API thứ nhất update, kiểm tra trước đó không còn đủ.

```mermaid
sequenceDiagram
    actor Editor as Editor A
    participant API as PEP / API
    participant DB as Database
    actor Other as Luồng B (owner)
    Editor->>API: PATCH content D42
    API->>DB: Đọc D42: draft, version 7
    DB-->>API: draft, version 7
    API->>API: PDP trả PERMIT
    Other->>DB: submit-review hợp lệ: draft -> in_review
    DB-->>Other: D42 thành in_review, version 8
    API->>DB: UPDATE D42 WHERE draft AND version=7
    DB-->>API: 0 row / conflict
    API-->>Editor: Không ghi; xử lý conflict phù hợp
```

Trong ví dụ, luồng B là một yêu cầu hợp lệ khác của owner, đã chuyển `draft → in_review` theo workflow; không có bước publish trực tiếp từ draft. Điều cần giữ là **request cập nhật nội dung không được ghi đè sau khi điều kiện không còn đúng**.

### Câu lệnh SQL cho update có điều kiện

Với PostgreSQL, một cập nhật có thể kiểm tra ranh giới và trạng thái ngay tại database:

```sql
-- :verified_tenant_id và :actor_id do server xác minh.
-- :new_content chỉ từ payload đã validate và action update-content.
UPDATE documents AS d
SET content = :new_content,
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'draft'
  AND d.owner_id = :actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'editor'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.status, d.version;
```

**Nếu `RETURNING` không có hàng**, không được trả “update thành công”. Có thể cần phân biệt stale version (`409`) với thiếu quyền (`403` hoặc `404`); việc kiểm tra nguyên nhân phải tuân thủ quy định tránh tiết lộ đối tượng.

Điều kiện trong SQL hạn chế race ở **bản ghi tài liệu**. Nó **không tự đảm bảo tính nhất quán tuyệt đối với việc thu hồi membership đồng thời** trong mọi isolation level. Nếu nghiệp vụ yêu cầu thu hồi có hiệu lực tức thì tại commit, cần thiết kế locking/transaction hoặc cơ chế authorization consistency phù hợp với kho membership và resource, không chỉ dựa vào một truy vấn `EXISTS`.

### Pessimistic và optimistic concurrency

| Cách làm | Ý tưởng | Khi nào cân nhắc |
| --- | --- | --- |
| **Optimistic version check** | `WHERE version = expectedVersion` rồi kiểm tra số hàng thay đổi | Hợp lý khi xung đột không thường xuyên |
| **Lock trong transaction** | Đọc/khóa record rồi kiểm tra và cập nhật trong cùng transaction | Nghiệp vụ cần nhất quán chặt trên state |
| **Atomic state transition** | `UPDATE ... WHERE status = expectedStatus` | Workflow có điều kiện state rõ ràng |
| **Event/version fencing** | Chặn tác vụ cũ ghi sau một transition mới | Job nền hoặc xử lý phân tán |

Không phải cứ dùng transaction là toàn bộ nguồn PIP, IAM và hệ thống ngoài đều nhất quán. Cần xác định **ranh giới giao dịch**, nguồn quyền, thời điểm xét quyền và mức nhất quán mà nghiệp vụ yêu cầu.

## 12. Chuyển trạng thái phải vừa hợp lệ vừa được cấp quyền

Ví dụ `document:publish` chỉ cho phép `in_review → published` và phải do reviewer **khác người tạo** thực hiện, với MFA. Một lệnh SQL điều kiện minh họa:

```sql
UPDATE documents AS d
SET status = 'published',
    version = d.version + 1,
    published_by = :actor_id,
    published_at = CURRENT_TIMESTAMP
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'in_review'
  AND d.created_by <> :actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.status, d.version;
```

Câu SQL này **chưa tự xác minh MFA**; PEP/PDP phải lấy bằng chứng MFA tin cậy và xác định độ tươi, đồng thời bảo đảm còn hiệu lực tại điểm nghiệp vụ yêu cầu. Nó cũng không chứa mọi rào chắn như legal hold, classification hoặc policy version nếu sản phẩm thực tế cần.

### Vì sao không dùng một API update mọi trường?

Một endpoint `PATCH /documents/D42` cho client gửi `{ "status": "published" }` rồi “kiểm tra editor được update” là lỗi thiết kế. Action `document:update-content` và `document:publish` có:

- Những role và quan hệ người dùng khác nhau.
- State nguồn/đích khác nhau.
- Yêu cầu MFA, SoD và kiểm toán khác nhau.
- Tác động phụ khác nhau như tạo URL công khai, phát sự kiện và gửi thông báo.

Nên đặt **action chuyên biệt** cho transition nhạy cảm, kiểm tra payload allowlist và dùng **atomic compare-and-set** hoặc transaction khi ghi.

## 13. Soft delete, archive, legal hold và khôi phục

`deleted`, `archived` và `legalHold` thường bị nhầm làm một.

| Tình trạng | Có thể vẫn còn bản ghi? | Quy tắc truy cập gợi ý |
| --- | --- | --- |
| `archived` | Có | Đọc giới hạn cho auditor/admin; không sửa thông thường |
| `deleted` (soft delete) | Có | Ẩn khỏi API thường, search và thống kê; phục hồi có action riêng |
| `legalHold=true` | Có | Có thể đọc theo policy nhưng chặn delete/cleanup |
| Hard delete | Bản ghi bị xóa thực | Không còn object thông thường; phải xét backup/retention |

**Soft delete không phải xóa quyền truy cập** nếu một endpoint tìm object bằng ID mà quên lọc `deleted`. Một tài liệu bị xóa mềm vẫn có thể bị truy cập qua file URL, lịch sử revision, thumbnail hoặc API nội bộ nếu các đường đó không dùng policy tương đương.

**Khôi phục** không nhất thiết nghĩa “bỏ dấu deleted” bằng update chung. Nó có thể là action `document:restore` với quyền đặc biệt, kiểm tra tenant, retention, trạng thái liên quan và audit. Khi object từng được chia sẻ ra ngoài, cần quyết định ACL cũ có được kích hoạt lại hay không.

### Trạng thái liên quan ở object cha và con

Một attachment có `status=active` nhưng document cha đã `deleted` không nhất thiết được tải. Policy cần rõ:

```text
canReadAttachment(user, attachment) đòi:
  attachment.documentId trỏ tới document thật
  AND document.tenantId == verifiedTenantId
  AND attachment.tenantId == verifiedTenantId (nếu có)
  AND document.status cho phép đọc attachment
  AND attachment.status cho phép tải
  AND user có quyền đọc nội dung attachment theo policy
```

**Quyền trên parent không tự động kế thừa cho child** nếu chưa có rule; đồng thời, child không được làm đường vòng qua rào chắn state của parent.

## 14. List, search, bulk và đường API phụ

Kiểm tra state cho `GET /documents/{id}` là chưa đủ. Nếu `GET /documents` trả tất cả document cùng tenant, có thể lộ draft/archived/deleted mà user không được xem.

### Lọc state và quyền ngay trong truy vấn danh sách

Đối với role `viewer` chỉ được đọc tài liệu `published` có classification `internal` trong tenant của mình, một ví dụ SQL:

```sql
-- Chỉ sử dụng sau khi session/membership được xác minh ở tenant.
SELECT id, title, status, classification
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND status = 'published'
  AND classification = 'internal'
ORDER BY id
LIMIT :page_size;
```

**Chú ý:** đây là phép lọc cho một policy đơn giản; nó chưa tự kiểm tra membership, ACL, field-level projection hoặc pagination cursor. Phải bảo đảm query list **tương đương với policy của từng object**, không chỉ lọc theo tenant. Các thao tác `COUNT`, tìm kiếm, autocomplete và thống kê cũng có thể làm lộ metadata của tài liệu không được phép.

### Bulk operation

Nếu một yêu cầu chứa danh sách `D1`, `D2`, `D3`, không được lấy decision `PERMIT` của `D1` áp cho cả ba. Mỗi object có thể khác tenant, state, owner và version.

Hai hợp đồng phổ biến:

1. **All-or-nothing:** chỉ thực thi khi mọi item đều được phép và các điều kiện còn đúng lúc commit; thất bại bất kỳ item nào thì không đổi item nào trong phạm vi giao dịch.
2. **Partial success:** chỉ item được phép và đủ precondition mới được thay đổi; phản hồi phải phân biệt item thành công/thất bại và không tiết lộ tài nguyên khác tenant.

Nếu nhiều service cùng tham gia, không thể giả định một DB transaction tự rollback side effect ở service khác. Cần định nghĩa idempotency, outbox hoặc cơ chế bù thích hợp.

### Background job và export

Job được xếp hàng khi document đang `published`, nhưng lúc chạy đã `archived` hoặc `deleted`, phải tuân thủ chính sách về **thời điểm quyền cần còn hiệu lực**. Với export dữ liệu nhạy cảm, thường nên tái kiểm tra object state và membership **tại lúc xuất hoặc công bố kết quả**. Payload `authorized=true` trong queue không đủ là bằng chứng.

## 15. Quản lý policy và vòng đời thay đổi trạng thái

State mới thường làm thay đổi authorization. Giả sử product bổ sung `locked` hoặc `quarantined`:

| Thay đổi | Câu hỏi cần quyết định |
| --- | --- |
| Thêm state `locked` | Ai được đọc, sửa, xuất, archive và mở khóa? |
| Thêm transition `archived → published` | Ai được khôi phục? Cần MFA hay phê duyệt độc lập? |
| Đổi quyền đọc tài liệu `in_review` | Owner và reviewer có bị mở/lược quyền ngoài ý muốn không? |
| Cho phép sửa một số field khi `published` | Action mới là gì? Field nào được sửa? |
| Thêm `legalHold` | Mọi đường delete, retention job và backup có tuân thủ không? |
| Thay đổi policy xử lý state không hợp lệ | Có nguy cơ giá trị unknown tự được phép không? |

Tại **PAP**, thay đổi cần diff và review các quyết định `DENY → PERMIT` lẫn `PERMIT → DENY`, version hóa và phát hành có kiểm soát. **PDP** phải biết policy version đang dùng; **PEP** không tự bỏ kiểm tra nếu policy mới không nạp được; **PIP** phải cung cấp state/schema đúng với version policy.

**Đừng triển khai enum state mới trước khi policy và API phụ hiểu state đó** nếu kết quả là các nhánh “default: allow”. Với thiết kế default deny, state chưa được nhận biết không thể tạo `PERMIT`; đồng thời cần cơ chế phát hiện lỗi để tránh sự cố kéo dài.

## 16. Audit: lưu cả quyết định và chuyển trạng thái thực tế

Để điều tra quyền, cần phân biệt:

1. **Authorization decision:** ai yêu cầu action gì, trên object/tenant nào, dựa theo policy version, quyết định ra sao?
2. **State transition result:** object nào thực sự chuyển từ state nào sang state nào, version nào, có commit thành công không?

Ví dụ audit nội bộ:

```json
{
  "event": "document.state_transition",
  "requestId": "req-2042",
  "actorId": "u31",
  "action": "document:publish",
  "tenantId": "T1",
  "documentId": "D42",
  "decision": "PERMIT",
  "policyId": "document-object-state",
  "policyVersion": 1,
  "previousState": "in_review",
  "newState": "published",
  "previousVersion": 7,
  "newVersion": 8,
  "result": "COMMITTED"
}
```

Một quyết định `PERMIT` **không chứng minh transaction đã commit**. Nếu update thất bại vì version đổi, audit kết quả cần phản ánh `CONFLICT` thay vì “đã publish”. Ngược lại, trả HTTP lỗi sau commit không tự rollback state đã thay đổi. Với action có side effect, xác định trạng thái thực bằng idempotency key, event ID hoặc cơ chế xác nhận phù hợp.

Log không nên ghi nội dung tài liệu, access token, bí mật MFA hay toàn bộ ACL. Quyền xem audit cũng phải theo vai trò và tenant, tránh tiết lộ document khác tenant qua reason code.

## 17. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| `if (role == editor) allowUpdate()` | Editor sửa cả document đã published | Kiểm tra đúng object, state, owner và tenant |
| Tin `status` trong payload | Client giả draft để vượt workflow | Tải state hiện hành từ DB |
| Dùng một quyền `document:update` cho cả publish | Mass assignment và vượt bước review | Tách action update-content, submit-review, publish |
| Kiểm tra state trước rồi UPDATE chỉ theo ID | TOCTOU, ghi sau khi object đổi state | Điều kiện `tenant`, `status`, `version`, ownership ngay khi ghi |
| State lạ đi vào nhánh `default: allow` | Tài nguyên mới có thể mở quyền | Unknown state => không cấp quyền và cảnh báo |
| Chỉ lọc state ở frontend | API trực tiếp vẫn trả dữ liệu | Enforcement tại server và data query |
| Role admin bỏ qua tenant | BOLA/IDOR chéo tenant | Scope membership và resource tenant phải khớp |
| Quên object cha khi tải attachment | Tải tệp của document đã xóa | Áp rule parent/child nhất quán |
| Không bảo vệ list/count/search | Lộ metadata document không được xem | Lọc quyền trước phân trang/thống kê |
| Cache `PERMIT` khi state đã đổi | Quyền stale | Cache theo state/version, invalidation và TTL phù hợp |
| Audit `PERMIT` coi như thao tác thành công | Sai bằng chứng và khó điều tra | Ghi riêng decision và commit result |
| Exception đọc state trả allow | Lỗi DB/PIP thành bypass | Fail-closed và phân loại lỗi đánh giá |

**BOLA/IDOR không chỉ là lỗi đổi ID trên URL.** Lỗ hổng tương tự có thể xuất hiện ở GraphQL resolver, export, search, file gateway, background job hoặc relation ID trong payload nếu không đánh giá đúng đối tượng thật và state hiện hành.

## 18. Bộ kiểm thử object-state authorization

Nên kiểm thử **decision**, **HTTP response**, **state/field trong database sau request** và **audit**, không chỉ unit test cho evaluator.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| S01 | Editor chủ sở hữu sửa `draft` cùng tenant | `PERMIT`, chỉ content đổi, version tăng |
| S02 | Editor sửa `draft` người khác | `DENY`, không đổi nội dung |
| S03 | Editor sửa `in_review` | Không ghi, dù từng được sửa khi draft |
| S04 | Editor sửa `published` | `DENY`, không phá nội dung đã phát hành |
| S05 | Reviewer publish `in_review` do người khác tạo, MFA hợp lệ | `PERMIT`, transition thành `published` |
| S06 | Reviewer tự publish document mình tạo | `DENY` vì SoD |
| S07 | Reviewer publish `draft` | Không cho transition sai nguồn |
| S08 | Reviewer publish khi chưa MFA | Không được publish |
| S09 | Tenant admin archive document `published` cùng tenant | `PERMIT` nếu mọi điều kiện thỏa |
| S10 | Tenant admin thử archive document `draft` | `DENY` |
| S11 | Viewer đọc `published internal` cùng tenant | `PERMIT` |
| S12 | Viewer đọc `draft` người khác | `DENY` |
| S13 | User đọc `restricted` nhưng thiếu ACL | `DENY` |
| S14 | User có ACL nhưng thiếu MFA khi đọc restricted | `DENY` |
| S15 | Auditor đọc `archived` cùng tenant | `PERMIT` với điều kiện classification phù hợp |
| S16 | User đọc/sửa `deleted` qua API thường | Không trả nội dung, không ghi |
| S17 | User T1 thay ID sang document T2 | Không truy cập chéo tenant |
| S18 | Client gửi `status=draft` giả cho document published | Dùng state DB, không ghi |
| S19 | Client gửi payload chứa `ownerId`, `tenantId`, `status` | Từ chối field không được cấp |
| S20 | Trạng thái `unknown` hoặc schema hỏng | Không `PERMIT`; có lỗi đánh giá phù hợp |
| S21 | DB/PIP timeout khi tải state | Không thực thi; audit lỗi dependency |
| S22 | Object đổi state sau khi PDP cho phép | UPDATE có điều kiện không khớp, không ghi |
| S23 | Object đổi owner sau khi kiểm tra | Điều kiện owner/version chặn ghi stale |
| S24 | Membership bị thu hồi trước commit | Không cấp quyền vượt mô hình consistency đã định nghĩa |
| S25 | List/search/count có document không được xem | Không lộ nội dung/metadata không được phép |
| S26 | File đính kèm vẫn active nhưng parent đã deleted | Không cho tải nếu policy parent chặn |
| S27 | Bulk có một object khác tenant | Không thay đổi object sai quyền |
| S28 | Job export chạy sau khi state từ published sang archived | Tái đánh giá theo quy tắc lúc thực thi |
| S29 | Cache giữ `PERMIT` sau state transition | Không tái dùng quyết định stale sai |
| S30 | Action mới `document:restore` chưa được cấp | Default deny |

### Bất biến cần chứng minh

```text
Không có PERMIT cuối cùng hợp lệ
  => Không được đọc hoặc sửa resource bảo vệ.

Role hợp lệ nhưng document.status không cho phép action
  => Không được thực thi action đó.

Subject chỉ có membership tại tenant T1, document thuộc T2
  => Không có quyền dựa vào role tại T1.

Nếu state/version/ownership đổi giữa check và ghi
  => Không cập nhật theo điều kiện cũ.

Payload chứa trường ngoài action được cấp
  => Không có mass assignment hoặc state transition ngầm.
```

**Property-based testing** có thể sinh các tổ hợp role × action × state × tenant × owner × classification × MFA. Với phép ghi, cần **đọc lại DB** sau ca bị từ chối để bảo đảm không có field nào bị thay đổi ngoài ý muốn, đồng thời kiểm tra event/side effect đã không phát hành.

## 19. Bài tập vận dụng: trạng thái hóa đơn đa tenant

Một hệ thống kế toán có tenant `A`, `B`, các role `expense_creator`, `finance_reviewer`, `finance_approver`, `auditor`. Object `Invoice` có:

```text
Invoice {
  id, tenantId, createdBy, status, amountMinorUnits,
  classification, version, legalHold
}

status = draft | submitted | approved | paid | voided
```

Quy tắc nghiệp vụ ban đầu:

1. Creator được sửa hóa đơn `draft` do chính mình tạo, nhưng không đổi `tenantId` hoặc `createdBy`.
2. Reviewer được đọc hóa đơn `submitted` trong cùng tenant để kiểm tra.
3. Approver được chuyển `submitted → approved` khi còn membership đúng tenant, không phải creator, chưa vượt hạn mức và đã MFA.
4. Hóa đơn `paid` không được sửa qua action cập nhật thường.
5. `legalHold=true` chặn action xóa/void nếu nghiệp vụ yêu cầu bảo toàn bản ghi.
6. Auditor được xem hồ sơ `paid` và `voided` theo quyền tương ứng nhưng không được sửa.

**Yêu cầu thực hành:**

1. Vẽ state machine và đặt tên các action chuyển trạng thái riêng biệt.
2. Lập ma trận role × action × trạng thái và quy tắc chéo tenant.
3. Chỉ ra thuộc tính cần lấy từ PIP/DB: state, owner, hạn mức, membership, MFA, legal hold, version.
4. Viết một rule `PERMIT` cho `invoice:approve` bao gồm SoD và ABAC.
5. Thiết kế lệnh UPDATE có `WHERE status='submitted'`, `tenant_id`, `version` và điều kiện dữ liệu cần còn hiệu lực.
6. Giải thích xử lý khi hai approver cùng duyệt một hóa đơn, hoặc user mất role ngay trước commit.
7. Thiết kế cách trả lỗi khi hóa đơn không tồn tại, không có quyền, stale version và PIP timeout.
8. Lập ít nhất mười test, gồm thay ID, đổi tenant, giả `status` trong body, trạng thái đã `paid`, thiếu MFA, vượt hạn mức, legal hold và job chạy muộn.

**Gợi ý đối chiếu:** `finance_approver` là role chưa đủ: vẫn phải kiểm tra **đúng hóa đơn, đúng state, khác creator, đúng tenant, trong hạn mức, MFA hợp lệ**. Một lệnh phê duyệt đến sau khi `status=approved` phải bị chặn bởi precondition; không được dựa vào kết quả PDP đã tính trên snapshot cũ. Hóa đơn đã `voided` không tự hiện trong danh sách thông thường nếu chính sách đọc không cho phép.

## 20. Checklist triển khai kiểm tra object state

- [ ] Danh mục trạng thái và transition được nghiệp vụ định nghĩa rõ.
- [ ] Từng action có state nguồn/đích, actor và điều kiện riêng; không dùng quyền update chung để publish/delete.
- [ ] Xác thực subject trước khi đánh giá; role/membership có scope tenant chính xác.
- [ ] Object thực được tải từ nguồn server có thẩm quyền, không tin `status`/`ownerId` client gửi.
- [ ] Policy kết hợp role, action, tenant, ownership/ACL, classification, state và context.
- [ ] Trạng thái lạ, dữ kiện bắt buộc thiếu hoặc lỗi PIP/PDP không tạo `PERMIT`.
- [ ] PEP tại server bắt buộc kiểm tra ở endpoint đọc, update, transition và API phụ.
- [ ] Field được phép sửa có allowlist; không có mass assignment hoặc state transition ngầm.
- [ ] Thao tác ghi có điều kiện state/tenant/version/ownership tại lúc commit hoặc cơ chế tương đương.
- [ ] Chính sách nhất quán khi membership/ACL có thể bị thay đổi đồng thời đã được thiết kế.
- [ ] Danh sách, search, count, attachment, bulk và job nền cũng áp rule state và tenant.
- [ ] Cache decision/thuộc tính được invalidation khi state hoặc quyền thay đổi.
- [ ] Soft delete, archive, legal hold và restore có rule riêng rõ ràng.
- [ ] Audit phân biệt authorization `PERMIT` với transaction commit thực tế.
- [ ] Test gồm cả happy path, state sai, chéo tenant, BOLA/IDOR, TOCTOU, fault injection và kiểm chứng side effect.

## 21. Ghi nhớ

**Kiểm tra object state là xác minh trạng thái thật của đúng đối tượng trước khi quyết định và thực thi quyền.** Role hoặc permission `update`, `publish`, `archive` chỉ là một phần của policy; quyết định còn phụ thuộc **tenant, owner/ACL, classification, workflow state và context**. Phải thực thi ở server theo nguyên tắc **default deny**, lấy dữ kiện từ nguồn tin cậy, bảo vệ state transition bằng action riêng và kiểm tra điều kiện ngay tại thời điểm ghi để tránh TOCTOU. Mục tiêu không chỉ là trả `403` đúng lúc mà còn là bảo đảm **không có đọc, cập nhật hoặc side effect trái phép** khi object đã đổi trạng thái.
