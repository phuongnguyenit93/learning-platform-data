# Object-level authorization — Phân quyền trên từng đối tượng tài nguyên

> **Chương:** Object-level  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Sau khi xác định ai đang yêu cầu hành động, hệ thống phải kiểm tra người đó **có quyền với chính đối tượng được yêu cầu** hay không — không chỉ kiểm tra loại chức năng, vai trò hoặc trạng thái đăng nhập.

Một nhân viên có quyền xem tài liệu trong hệ thống. Họ truy cập `GET /tenants/t1/documents/doc-42` và nhận được tài liệu được chia sẻ cho nhóm. Sau đó họ sửa đường dẫn thành `/documents/doc-43`, là tài liệu riêng của đồng nghiệp. Nếu server chỉ kiểm tra “đã đăng nhập” hoặc “có quyền `document.read`” mà vẫn trả nội dung `doc-43`, hệ thống đã mắc lỗi **phân quyền cấp đối tượng**.

Người gọi có thể được phép **sử dụng chức năng đọc tài liệu**, nhưng chưa chắc được phép **đọc tài liệu cụ thể**. Đó là sự khác biệt cốt lõi của **Object-level authorization**.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, chủ đề này kết hợp bốn thành phần **subject, action, resource, context**, thực hành RBAC/ABAC, quyền theo đối tượng và tenant, thực thi tại server, quản lý policy, audit và kiểm thử những lỗ hổng như **Broken Object Level Authorization (BOLA)** và **Insecure Direct Object Reference (IDOR)**.

Sau bài học, người học có thể:

- Phân biệt **function-level authorization** với **object-level authorization**.
- Hiểu vì sao ID đoán được, ID dạng UUID, URL “khó tìm” hoặc việc ẩn nút UI không thay thế kiểm tra quyền.
- Thiết kế policy kết hợp vai trò, owner, quan hệ được chia sẻ, tenant, dự án, trạng thái tài nguyên và action.
- Thực thi ở server cho **read, update, delete, list/search, batch, file download và job nền**.
- Xây truy vấn SQL có điều kiện, xác định đúng ranh giới dữ liệu và giảm nguy cơ TOCTOU.
- Viết test khai thác thay ID, thay tenant, thay quan hệ cha–con để phát hiện BOLA/IDOR.

## 1. Object-level authorization là gì?

**Object-level authorization** là kiểm tra quyền của một chủ thể đối với **một bản ghi hoặc một đối tượng tài nguyên cụ thể** trước khi hệ thống đọc, sửa, xóa, chia sẻ hay thực hiện hành động liên quan tới đối tượng đó.

Cách diễn đạt tổng quát:

~~~text
decision = authorize(subject, action, resourceObject, context, policy)
~~~

Trong đó:

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| **Subject** | User `u17`, service `export-worker` | Ai hoặc dịch vụ nào đang yêu cầu? |
| **Action** | `document.readContent`, `document.updateTitle` | Muốn làm hành động nghiệp vụ gì? |
| **Resource object** | Tài liệu `doc-42` | Đúng đối tượng nào? Thuộc ai, dự án và tenant nào? |
| **Context** | Membership, trạng thái khóa, thời điểm | Những điều kiện nào đang áp dụng? |
| **Policy** | Editor sửa bản nháp của mình | Quy tắc nào quyết định cho phép? |
| **Decision** | `PERMIT` / `DENY` | Có được thực hiện hành động không? |

Object-level authorization không có nghĩa mọi quyền đều phải cấp theo từng ID. Một chính sách theo vai trò có thể cho phép người quản lý xem mọi tài liệu trong **một dự án được giao**. Nhưng tại thời điểm thực thi, server vẫn cần xác định **đối tượng yêu cầu có thật sự nằm trong phạm vi dự án đó** hay không.

### Function-level và object-level

| Kiểm tra | Ví dụ | Điều chưa được chứng minh |
|---|---|---|
| **Function-level** | User có `document.readContent` | Có được đọc `doc-43` không? |
| **Object-level** | User có quyền đọc `doc-43` theo owner/share/project/tenant | Có được xóa `doc-43` không? |
| **Action + object + context** | User được `PERMIT` đọc `doc-43` với policy hiện hành | Quyền có còn đúng sau khi share bị thu hồi? |

Để an toàn, **cả chức năng và đối tượng đều cần được xét**; có quyền đọc một tài liệu cũng không tự cấp quyền xóa hoặc chia sẻ tài liệu đó.

## 2. BOLA và IDOR: cùng hướng rủi ro, khác cách gọi

**Broken Object Level Authorization (BOLA)** là tình huống ứng dụng không kiểm tra đủ quyền đối với đối tượng mà API đang xử lý. Người gọi có thể đổi một mã định danh hợp lệ để đọc hoặc thao tác dữ liệu của người khác.

**Insecure Direct Object Reference (IDOR)** thường mô tả kiểu biểu hiện cụ thể: ứng dụng cho phép tham chiếu trực tiếp tới đối tượng bằng ID, khóa, tên tệp hoặc đường dẫn mà không kiểm soát quyền phù hợp. IDOR được dùng rộng rãi để nói về các trường hợp BOLA dựa trên việc thay ID.

Ví dụ:

~~~http
GET /api/tenants/t1/documents/doc-42
Authorization: Bearer <valid-token>
~~~

User `u17` được xem `doc-42`. Nếu thay:

~~~http
GET /api/tenants/t1/documents/doc-43
Authorization: Bearer <valid-token>
~~~

mà server trả nội dung private của `doc-43` do `u18` sở hữu, có khả năng xảy ra BOLA/IDOR.

**Không phải cứ ID xuất hiện trong URL là lỗ hổng.** Tham chiếu đối tượng là nhu cầu bình thường của API. Lỗ hổng xảy ra khi **quyền trên đối tượng đó không được kiểm tra đúng**.

### Thay UUID không chữa được BOLA

Đổi `doc-42` thành một UUID ngẫu nhiên có thể khó đoán hơn, nhưng người gọi vẫn có thể lấy ID từ link, log, lịch sử duyệt, giao diện hoặc chia sẻ tình cờ. Một khi đã biết ID, server phải kiểm tra quyền trên ID đó.

~~~text
Không an toàn:
  "ID bí mật nên ai có ID đều được đọc"

An toàn hơn:
  "ID chỉ định đối tượng; policy quyết định người gọi có được đọc"
~~~

Khóa được ký hoặc token truy cập tạm thời cũng là một cơ chế quyền **riêng** cần thiết kế rõ thời hạn, scope, rò rỉ và thu hồi; không được nhầm nó với việc mọi UUID tự động trở thành secret.

## 3. Ví dụ xuyên suốt: tài liệu trong hai tenant

Giả sử nền tảng làm việc có:

~~~text
Tenant t1:
  u17 = editor, active
  u18 = viewer, active
  u19 = reviewer, active

Tenant t2:
  u17 = viewer, active
  u20 = editor, active

Documents:
  doc-42: tenant=t1, owner=u17, visibility=private, status=draft, locked=false
  doc-43: tenant=t1, owner=u18, visibility=private, status=draft, locked=false
  doc-44: tenant=t1, owner=u18, visibility=team,    status=draft, locked=false
  doc-45: tenant=t1, owner=u17, visibility=team,    status=submitted, locked=true
  doc-46: tenant=t2, owner=u20, visibility=team,    status=draft, locked=false

Object shares:
  doc-43 -> u17: document.readContent
~~~

Chính sách minh họa:

- Mọi truy cập có xác thực cần **membership hợp lệ tại tenant của tài liệu**.
- `document.readContent` có thể được `PERMIT` nếu tài liệu chia sẻ ở chế độ `team`, hoặc user là owner, hoặc có share grant đọc trực tiếp trên chính tài liệu.
- `document.updateContent` chỉ được cấp cho role `editor`, nếu user là owner và tài liệu là bản nháp chưa khóa.
- `document.delete` chỉ được cấp qua policy riêng; **không suy từ update**.
- Với share grant, phải kiểm đúng **action, subject, resource ID, tenant và hiệu lực**.

Ma trận:

| Request | Decision | Giải thích |
|---|---|---|
| `u17` đọc `doc-42` | `PERMIT` | Owner của chính tài liệu đó |
| `u17` đọc `doc-43` | `PERMIT` | Có share grant đọc trên `doc-43` |
| `u17` sửa `doc-43` | `DENY` | Share chỉ cấp read; không phải owner |
| `u17` đọc `doc-44` | `PERMIT` | Tài liệu `team` trong t1 |
| `u17` sửa `doc-44` | `DENY` | Không phải owner |
| `u17` sửa `doc-42` | `PERMIT` | Editor t1, owner, draft, chưa khóa |
| `u17` sửa `doc-45` | `DENY` | Tài liệu submitted và locked |
| `u17` đọc `doc-46` | `PERMIT` | Có viewer membership ở t2 và tài liệu team |
| `u17` sửa `doc-46` | `DENY` | Tại t2 chỉ là viewer; không phải owner |
| `u18` đọc `doc-42` | `DENY` | Không phải owner, không có share, tài liệu private |
| `u17` xóa `doc-42` | `DENY` | Policy mẫu không cấp quyền delete |

Tình huống trên thể hiện ba ý quan trọng: **role có thể khác giữa các tenant**, quyền đọc được cấp theo ID không tạo quyền sửa, và resource cùng loại vẫn có thể dẫn tới quyết định khác nhau.

## 4. Các nguồn quan hệ giúp xác định quyền trên đối tượng

Object-level policy có thể dựa vào nhiều kiểu quan hệ:

| Quan hệ/thuộc tính | Ví dụ | Cần lưu ý |
|---|---|---|
| **Owner** | `document.ownerId=u17` | Owner không nhất thiết được xóa/xuất bản nếu policy không cấp |
| **Direct share / ACL** | `share(doc-43,u17,read)` | Phân biệt action, tenant, hiệu lực và trạng thái thu hồi |
| **Project membership** | `u17` là editor của `project-p1` | Project của document phải được resolve từ DB |
| **Team membership** | Team `g7` được quyền đọc | Truy vết user–team và team–resource |
| **Assigned reviewer** | `document.reviewerId=u19` | Chỉ cho phép các action reviewer được định nghĩa |
| **Parent–child** | Attachment thuộc `doc-42` | Kiểm quan hệ của attachment với document đúng scope |
| **Tenant-level role** | `editor@t1` | Role trong tenant A không áp cho tenant B |
| **Explicit resource grant** | `grant(u17,doc-43,read)` | Không áp sang các ID gần giống |
| **Resource state** | `status=draft`, `locked=false` | Có thể đổi giữa lúc check và ghi |

Trong RBAC, role cung cấp **khả năng tiềm năng** thực hiện action. ABAC bổ sung điều kiện như owner, trạng thái, nhóm, thời gian hoặc classification. ACL và ReBAC có thể diễn tả quan hệ trực tiếp hoặc qua đồ thị.

**Không nên mặc định “owner luôn được làm mọi thứ”.** Một chủ tài liệu có thể được sửa bản nháp nhưng không được tự phê duyệt hoặc xuất bản tài liệu khi quy trình yêu cầu reviewer độc lập.

## 5. Xác định đối tượng thật: URL chỉ chứa yêu cầu

Một endpoint có thể nhận:

~~~text
GET /api/tenants/t1/projects/p1/documents/doc-42
~~~

Các tham số `t1`, `p1`, `doc-42` là **đầu vào yêu cầu** do client chọn. Backend phải phân giải resource thực:

~~~text
lookup document:
  id = doc-42
  tenantId = t1
  projectId = p1

then:
  authorize(actor, document.readContent, actualDocument, context)
~~~

Nếu record thực tế thuộc `tenant=t2` hoặc `project=p2`, không được tin path để cấp quyền.

### Parent–child reference

Giả sử có:

~~~text
GET /tenants/t1/projects/p1/documents/doc-42/attachments/file-9
~~~

Phải xác minh:

1. Attachment `file-9` thực sự thuộc `doc-42`.
2. Document `doc-42` thực sự thuộc `p1` và `t1`.
3. Người gọi được download attachment theo action đúng; có thể đòi quyền trên **cả document và file**.
4. Kết quả trả từ storage không vượt ra ngoài phạm vi được phép.

**Lỗi thường gặp:** API kiểm user có quyền xem `doc-42`, nhưng đọc attachment chỉ bằng `fileId` bất kỳ. Người gọi thay `file-9` thành ID attachment của tài liệu khác thì vẫn tải được.

### Không dùng thông tin tự khai làm bằng chứng

Không tin body như:

~~~json
{
  "documentId": "doc-43",
  "ownerId": "u17",
  "tenantId": "t1",
  "role": "editor"
}
~~~

`ownerId`, `tenantId` thực của tài liệu và membership phải được tải từ nguồn phía server, không dùng giá trị client tự nhập để quyết định.

## 6. Thiết kế object-level policy theo action

Quy tắc có thể diễn đạt:

~~~text
PERMIT document.readContent khi:
  subject đã xác thực và còn hoạt động
  AND membership hợp lệ ở resource.tenantId
  AND role có khả năng đọc
  AND (
    resource.ownerId = subject.id
    OR resource.visibility = team
    OR directGrant(subject, resource, readContent) còn hiệu lực
  )
Ngược lại: DENY.
~~~

Với update:

~~~text
PERMIT document.updateContent khi:
  subject đã xác thực và còn hoạt động
  AND membership hợp lệ ở resource.tenantId
  AND membership.role = editor
  AND resource.ownerId = subject.id
  AND resource.status = draft
  AND resource.locked = false
Ngược lại: DENY.
~~~

Hai policy khác nhau vì đọc và ghi có hậu quả khác nhau. Một direct grant `document.readContent` không tự suy thành `document.updateContent`.

**Ranh giới chung phải đứng trước mọi nhánh cấp quyền**, chẳng hạn tài khoản không bị đình chỉ, membership hợp lệ và resource thuộc đúng tenant. Tránh quy tắc kiểu “owner thì allow” đặt trước kiểm tra tenant, vì owner ID một mình không thể bỏ qua ranh giới dữ liệu.

### Deny by default

Khi không có rule cấp quyền cho action, role lạ hoặc direct grant đã hết hạn, kết quả cuối là `DENY`. Không nên viết “nếu không tìm được DENY rule thì ALLOW”.

Các engine có thể trả `NOT_APPLICABLE` hoặc `INDETERMINATE` cho từng rule; PEP chỉ được thực thi khi có quyết định cuối **`PERMIT` đáng tin** và những nghĩa vụ bắt buộc đã được thực hiện.

## 7. Kiến trúc kiểm tra object-level tại server

~~~mermaid
flowchart TD
    A[Client gửi resource ID và action] --> B[Authentication xác định subject]
    B --> C[PEP ánh xạ route thành action]
    C --> D[Resolve resource thật theo tenant/parent]
    D --> E[PIP tải membership owner shares status]
    F[PAP quản lý policy/version] --> G[PDP đánh giá theo object]
    E --> G
    G --> H{Final decision PERMIT?}
    H -- Không --> I[PEP chặn, không trả dữ liệu]
    H -- Có --> J[PEP thực thi đúng action]
    J --> K[DB/storage áp scope và kiểm điều kiện]
    I --> L[Audit decision/outcome]
    K --> L
~~~

| Thành phần | Cần làm gì cho object-level authorization? |
|---|---|
| **PEP** | Chặn ở API/resolver/service/worker, không dựa vào UI |
| **PIP** | Tải resource theo ID và tenant, các quan hệ owner/share/project từ DB tin cậy |
| **PDP** | Tính quyền đối với chính object được yêu cầu và action cụ thể |
| **PAP** | Quản trị policy, quyền share, policy version và quy trình thay đổi |
| **Data layer** | Giới hạn truy vấn, lọc dữ liệu và bảo vệ điều kiện ghi |
| **Audit** | Ghi subject, action, object, tenant, policy và kết quả thực thi |

Object-level authorization có thể được cài bằng service tập trung hoặc phương thức miền như `canReadDocument` và `canUpdateDocument`. Điểm quyết định là **mọi đường đọc/ghi cùng loại phải thực hiện ràng buộc tương đương**, kể cả các endpoint hiếm dùng.

## 8. TypeScript: biểu diễn dữ kiện đáng tin và chính sách

Ví dụ dưới dùng chính sách của mục 3. Role là thuộc **membership tại tenant**, không phải giá trị client gửi. `DirectGrant` chỉ có hiệu lực nếu khớp subject, action, resource và tenant.

~~~ts
type Role = "viewer" | "editor" | "reviewer";
type DocumentAction =
  | "document.readContent"
  | "document.updateContent"
  | "document.delete";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "team";
  status: "draft" | "submitted" | "approved";
  locked: boolean;
};

type DirectGrant = {
  subjectId: string;
  tenantId: string;
  resourceId: string;
  action: "document.readContent";
  active: boolean;
  expiresAtMs: number | null;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
};

const permit = (reasonCode: string): Decision =>
  ({ effect: "PERMIT", reasonCode });

const deny = (reasonCode: string): Decision =>
  ({ effect: "DENY", reasonCode });

function isValidDirectReadGrant(
  subject: Subject,
  doc: Document,
  grant: DirectGrant,
  nowMs: number
): boolean {
  return grant.subjectId === subject.id &&
    grant.tenantId === doc.tenantId &&
    grant.resourceId === doc.id &&
    grant.action === "document.readContent" &&
    grant.active &&
    (grant.expiresAtMs === null || grant.expiresAtMs > nowMs);
}

function decideDocumentAccess(
  subject: Subject,
  membership: Membership | null,
  doc: Document,
  action: DocumentAction,
  directGrants: DirectGrant[],
  requestedTenantId: string,
  nowMs: number
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== requestedTenantId ||
    doc.tenantId !== requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  switch (action) {
    case "document.readContent": {
      const directlyShared = directGrants.some(grant =>
        isValidDirectReadGrant(subject, doc, grant, nowMs)
      );

      // Các role trên đều có quyền đọc tài liệu trong phạm vi
      // owner, team visibility hoặc share trực tiếp của ví dụ.
      return doc.ownerId === subject.id ||
        doc.visibility === "team" ||
        directlyShared
        ? permit("DOCUMENT_READ_GRANTED")
        : deny("DOCUMENT_NOT_VISIBLE");
    }

    case "document.updateContent":
      return membership.role === "editor" &&
        doc.ownerId === subject.id &&
        doc.status === "draft" &&
        !doc.locked
        ? permit("OWNER_DRAFT_UPDATE")
        : deny("UPDATE_NOT_GRANTED");

    case "document.delete":
      // Policy ví dụ chưa cấp delete cho bất kỳ role nào.
      return deny("DELETE_NOT_GRANTED");

    default:
      // Dữ liệu runtime có thể có action ngoài type.
      return deny("UNKNOWN_ACTION");
  }
}
~~~

Những bảo vệ chính:

1. **Membership và tenant được kiểm tra trước mọi PERMIT.**
2. Grant đọc chỉ áp dụng cho **đúng tài liệu** và **đúng action đọc**.
3. Editor không được sửa tài liệu của người khác dù có quyền đọc.
4. Tài liệu submitted/locked không được sửa theo policy mẫu.
5. Delete không được suy từ update.
6. Role ở tenant A không tự cấp quyền tenant B.
7. Action mới không rơi vào nhánh mặc định cho phép.

**Giới hạn của mẫu:** Các giá trị `membership`, `doc` và `directGrants` phải được **lấy từ nguồn server tin cậy** và kiểm chứng schema. Chính hàm TypeScript không thể biết một object được client tự dựng có phải dữ liệu thẩm quyền hay không. Đối với sharing ngoài tenant, cần thêm policy và cơ chế rõ ràng; mẫu trên chỉ hỗ trợ thành viên của cùng tenant.

## 9. Thực thi PEP trong REST endpoint

Ví dụ GET tài liệu:

~~~ts
async function getDocument(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const [membership, doc] = await Promise.all([
    memberships.findActive(actor.id, tenantId),
    documents.findByIdAndTenant(documentId, tenantId)
  ]);

  if (!membership || !doc) {
    // Không tiết lộ thông tin ngoài scope.
    return http(404);
  }

  const grants = await documentGrants.findForSubjectAndDocument({
    subjectId: actor.id,
    tenantId,
    documentId
  });

  const decision = decideDocumentAccess(
    actor,
    membership,
    doc,
    "document.readContent",
    grants,
    tenantId,
    Date.now()
  );

  if (decision.effect !== "PERMIT") return http(404);

  // Chỉ trả các field được phép, không serialize cả object DB.
  return http(200, projectReadableDocument(doc));
}
~~~

Đây là **pseudocode kiến trúc**, không phụ thuộc framework cụ thể. `http`, `parse...`, repository và `projectReadableDocument` phải được triển khai thực tế.

### Vì sao 404 có thể hữu ích?

Khi người dùng đoán ID tài liệu private của đồng nghiệp, trả `403` có thể tiết lộ rằng ID đó đang tồn tại. Một số API chọn trả `404` cho cả “không tồn tại” và “không thuộc phạm vi được xem”. Đây là **quyết định thiết kế thông báo lỗi**, không phải một quy tắc bắt buộc cho mọi API.

Điều quan trọng hơn mã HTTP là: **không trả dữ liệu, metadata, nội dung lỗi hoặc thời gian phản hồi chứa thông tin không được phép**. Audit nội bộ có thể ghi lý do chi tiết hơn theo quyền truy cập được kiểm soát.

### Đừng chỉ kiểm quyền ở frontend

Ẩn nút “Xem” hoặc loại bỏ link trong UI giúp trải nghiệm phù hợp, nhưng user vẫn có thể gửi request trực tiếp bằng HTTP client. Enforcement thuộc về backend và những worker/service xử lý dữ liệu.

## 10. SQL: giới hạn truy vấn đọc theo object và tenant

Một cách giảm rủi ro là **đưa các điều kiện phân quyền vào truy vấn lấy dữ liệu**. Điều này giúp tránh đọc hàng rồi vô tình serialize trước khi đánh giá quyền.

Giả sử policy cho phép đọc khi cùng tenant, membership còn hiệu lực và tài liệu là `team` hoặc owner hoặc có direct grant đọc:

~~~sql
-- $1: document ID
-- $2: tenant ID đã parse
-- $3: actor ID từ phiên xác thực
SELECT d.id, d.tenant_id, d.owner_id,
       d.visibility, d.status, d.locked, d.title, d.content
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $2
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
  AND (
    d.owner_id = $3
    OR d.visibility = 'team'
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.document_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.subject_id = $3
        AND g.action = 'document.readContent'
        AND g.active = TRUE
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  );
~~~

Câu SQL minh họa **đúng ranh giới cho policy ví dụ**. Nếu hệ thống có thêm quy tắc phân loại tài liệu, project membership hoặc field-level permission, phải bổ sung các điều kiện tương ứng; một query đơn giản không đại diện cho mọi chính sách.

Điểm đáng nhớ:

- `WHERE d.id = $1 AND d.tenant_id = $2` chọn đúng đối tượng và tenant.
- `EXISTS membership` bảo vệ truy cập của user đã bị thu hồi khỏi tenant.
- Điều kiện owner/team/share áp dụng trực tiếp vào dữ liệu.
- `g.action` ràng buộc share grant với hành động đọc cụ thể.
- Dùng **tham số SQL** thay vì nối chuỗi đầu vào.

**Không cần bắt buộc mọi hệ thống nhúng tất cả policy vào SQL.** PDP có thể là service riêng, nhưng phần lấy dữ liệu phải được thiết kế để không có đường bypass và không để kết quả truy vấn rộng bị xuất ra trước khi kiểm quyền.

## 11. Ghi dữ liệu: object-level authorization và TOCTOU

Một lỗi khác xảy ra khi kiểm quyền và thực thi tách nhau quá xa:

~~~text
T0: PDP cho u17 sửa doc-42 vì owner, draft, chưa khóa.
T1: Quy trình duyệt chuyển doc-42 sang submitted/locked.
T2: API vẫn UPDATE doc-42 chỉ theo id.
~~~

Đây là **TOCTOU (time of check to time of use)**. Một quyết định ở T0 không bảo đảm trạng thái vẫn hợp lệ tại T2.

### Guarded UPDATE cho action updateContent

~~~sql
-- $1: content hợp lệ
-- $2: document ID
-- $3: tenant ID
-- $4: actor ID đã xác thực
UPDATE documents AS d
SET content = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.role = 'editor'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

Nếu `RETURNING` không trả hàng, server **không được ghi nhận rằng thao tác sửa đã thành công**. Có thể trả `409` khi điều kiện trạng thái thay đổi, `403` khi biết thiếu quyền hoặc một mã phù hợp hợp đồng API; tránh lộ đối tượng của tenant khác trong thông báo.

Mẫu này bảo vệ cả điều kiện **tenant, owner, status, lock và role** tại lúc cập nhật. Nếu yêu cầu thu hồi quyền phải có hiệu lực tức thì trong các giao dịch đồng thời, cần thiết kế isolation, locking hoặc cơ chế đồng bộ thích hợp; một query điều kiện không tự giải quyết mọi tình huống concurrency.

### Đổi owner và mass assignment

Nếu API cho editor sửa content nhưng dùng:

~~~ts
// SAI: cập nhật tất cả field client gửi.
await documents.update(documentId, request.body);
~~~

người gọi có thể gửi `ownerId`, `tenantId` hoặc `status` và vượt phạm vi action. Đối với `document.updateContent`, server phải **chỉ cho thay đổi content**. Đổi owner hoặc trạng thái phê duyệt là action khác, cần policy riêng.

## 12. Danh sách, tìm kiếm và phân trang cũng là object-level

Một lỗi phổ biến là chỉ bảo vệ endpoint chi tiết:

~~~text
GET /documents/:id -> có kiểm quyền
GET /documents     -> trả mọi tài liệu trong tenant
~~~

Endpoint list/search có thể làm lộ:

- ID của tài liệu private.
- Tên tài liệu, tác giả, trạng thái.
- Snippet từ nội dung tìm kiếm.
- Count/facet phân loại thông tin.
- Dữ liệu của tenant khác nếu bộ lọc scope sai.

**Lọc theo quyền phải xảy ra trước khi áp `LIMIT/OFFSET` hoặc phân trang.** Nếu query lấy 50 hàng đầu rồi bỏ 45 hàng không được phép, trang kết quả có thể ít mục, sai tổng và tạo đường lộ metadata.

Ví dụ truy vấn danh sách theo chính sách của mục 3:

~~~sql
-- $1: tenantId, $2: actorId, $3: pageSize, $4: cursor
SELECT d.id, d.title, d.owner_id, d.created_at
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id > $4
  AND EXISTS (
    SELECT 1 FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
  AND (
    d.owner_id = $2
    OR d.visibility = 'team'
    OR EXISTS (
      SELECT 1 FROM document_grants AS g
      WHERE g.document_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.subject_id = $2
        AND g.action = 'document.readContent'
        AND g.active = TRUE
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )
ORDER BY d.id
LIMIT $3;
~~~

Truy vấn trên minh họa **một cursor theo thứ tự ID**; hệ thống thật phải bảo đảm cursor, sort order và tình trạng bản ghi thay đổi được xử lý đúng. Nếu cần phân biệt quyền list metadata với quyền đọc content, dùng policy riêng cho list/summary thay vì áp đồng nhất theo ví dụ này.

**Count và search facet** phải được tính trên tập đối tượng người gọi có quyền thấy, hoặc qua cơ chế thống kê được cấp riêng. Không thể chỉ lọc `items` mà vẫn trả `totalCount` của toàn bộ kho bí mật nếu count cũng là thông tin cần bảo vệ.

## 13. Batch, export và thao tác trên nhiều object

Ví dụ:

~~~json
{
  "action": "document.export",
  "documentIds": ["doc-42", "doc-43", "doc-46"]
}
~~~

Dù user được đọc `doc-42`, không thể suy ra họ được export `doc-43` hoặc `doc-46`. Có hai mô hình nghiệp vụ:

| Mô hình | Ý nghĩa | Điều cần bảo đảm |
|---|---|---|
| **All-or-nothing** | Nếu một đối tượng trái quyền, chặn cả batch | Không đọc/xuất đối tượng trái quyền; không rò danh tính đối tượng bị chặn |
| **Filtered result** | Chỉ xuất đối tượng được phép | Lọc object/field đúng policy; định nghĩa count và báo cáo lỗi an toàn |

Action `document.export` có thể còn cần **quyền export riêng** ngoài quyền đọc. Quyền tải một file cá nhân không đồng nghĩa quyền xuất cả tenant.

### Hành vi sai

~~~ts
// SAI: chỉ kiểm tra quyền trên phần tử đầu.
const first = await documents.findById(ids[0]);
if (await canRead(actor, first)) {
  return exportAll(ids);
}
~~~

### Hành vi đúng về nguyên tắc

~~~text
1. Xác định action export riêng.
2. Xác thực chủ thể và tenant.
3. Resolve tất cả resource từ nguồn tin cậy.
4. Kiểm quyền cho từng resource/field trong scope.
5. Áp chiến lược all-or-nothing hoặc filtered đã định nghĩa.
6. Chỉ tạo file từ dữ liệu được phép.
7. Bảo vệ đường tải file kết quả và thời hạn của grant.
8. Audit actor, phạm vi, kết quả, policy version.
~~~

Khi batch gồm nhiều tenant, không được áp một membership tenant A cho tất cả ID; phải chặn hoặc đánh giá từng tenant theo hợp đồng được phép.

## 14. Resource lồng nhau: attachment, comment, project và parent

Một đối tượng có thể là con của một tài nguyên khác:

~~~text
tenant t1
  project p1
    document doc-42
      attachment file-9
      comment comment-22
~~~

Quyền đọc `doc-42` có thể được sử dụng như một trong các điều kiện tải `file-9`, nhưng **phải kiểm xác thực quan hệ cha–con**. Một file `file-10` của `doc-43` không được tải qua đường dẫn ghi `doc-42`.

Ví dụ truy vấn bảo vệ quan hệ:

~~~sql
-- $1: attachmentId, $2: documentId, $3: tenantId
SELECT a.id, a.storage_key, a.mime_type
FROM attachments AS a
JOIN documents AS d
  ON d.id = a.document_id
 AND d.tenant_id = a.tenant_id
WHERE a.id = $1
  AND a.document_id = $2
  AND d.id = $2
  AND d.tenant_id = $3;
~~~

Đây chỉ là bước **resolve đúng quan hệ**. Sau đó vẫn cần policy download với subject và resource, trước khi lấy file trong storage hoặc phát hành signed URL.

### Object-level trên GraphQL

Một GraphQL query có thể trả:

~~~graphql
query {
  project(id: "p1") {
    documents {
      id
      title
      attachments { id fileName }
    }
  }
}
~~~

Không phải vì user được `project.read` mà mặc nhiên đọc được mọi document và attachment lồng bên trong. Resolver/service phải bảo đảm policy trên từng loại và đối tượng, hoặc lọc truy vấn bằng điều kiện tương đương. **DataLoader cache** cũng cần khóa theo chủ thể, tenant và phạm vi thích hợp để tránh trả dữ liệu của request khác.

## 15. Download, object storage và signed URL

Một API có thể kiểm quyền đúng rồi trả URL tải trực tiếp từ object storage:

~~~text
GET /documents/doc-42/download
  -> server kiểm quyền
  -> trả signed URL
  -> client tải qua storage
~~~

Signed URL là một **bearer capability**: người nắm URL có thể tải nội dung theo điều kiện chữ ký mà storage hỗ trợ, đôi khi không cần biết danh tính người dùng đã được server kiểm quyền lúc cấp URL.

Cần thiết kế:

- **TTL ngắn** phù hợp độ nhạy.
- URL chỉ dùng cho **đúng object/key và method**.
- Không để người dùng tự quyết định storage key của tài liệu khác.
- Quản lý truy cập log/cached URL; tránh phát tán URL vào log công khai.
- Bảo đảm hành động cấp URL có kiểm tra subject, action và đúng object/tenant.
- Xem xét cơ chế thu hồi hoặc proxy download nếu yêu cầu cắt quyền trước hạn ký.
- Không nhầm quyền `document.readSummary` với quyền `attachment.download`.

Với bucket public hoặc file không có kiểm soát phù hợp, việc API trả `403` **không giúp gì** nếu người dùng vẫn truy cập trực tiếp object storage. Phải bảo vệ tại chính điểm phân phối dữ liệu.

## 16. Async job, webhook và service account: quyền đối tượng vẫn bắt buộc

Không phải mọi hành động diễn ra trong một request ngắn:

~~~text
09:00  u17 tạo job export doc-42.
09:05  Quyền share doc-42 của u17 bị thu hồi.
09:10  Worker xử lý job và tạo file.
~~~

Nếu worker dùng một service account có quyền rộng mà không đánh giá lại thẩm quyền của người đặt job, hệ thống có thể xuất dữ liệu trái quyền tại thời điểm thực thi.

Cần định nghĩa:

1. Actor gốc là ai; service nào thực thi?
2. Action đặt job và action thực thi job có cùng yêu cầu quyền không?
3. Tenant, resource IDs, fields và policy version được lưu/đối chiếu thế nào?
4. Quyền bị thu hồi trước khi chạy sẽ làm job bị chặn, hủy hay xử lý theo quy trình ngoại lệ được phê duyệt?
5. File đầu ra có access policy và thời hạn riêng không?
6. Retry/idempotency có tạo kết quả ngoài phạm vi không?

Một service account có `document.readForIndex` không tự có `document.exportBulk`. Khi một service hành động thay người dùng, cần kiểm tra cả **quyền dịch vụ** và **ủy quyền của actor gốc** theo mô hình thực tế, tránh **confused deputy**.

Webhook hoặc event consumer cũng phải xác minh nguồn sự kiện, subject/service authority, tenant và resource trước khi thay đổi trạng thái. “Đây là sự kiện nội bộ” không tự chứng minh quyền trên mọi object.

## 17. Cache quyết định phải ràng buộc đúng đối tượng

Cache `ALLOW` có thể gây BOLA nếu khóa quá rộng:

~~~text
Sai:
  cacheKey = actorId + ":document.readContent"

Hậu quả:
  ALLOW đọc doc-42 được tái dùng cho doc-43.
~~~

Một cache key đúng phải phản ánh **mọi chiều ảnh hưởng tới quyết định**:

~~~text
subject
action
resourceType
resourceId
tenantId
policyVersion
relevantContext / role / grant version
~~~

Nhưng **chỉ thêm resourceId không giải quyết hết lỗi cache**. Khi owner, visibility, membership, share grant hoặc policy thay đổi, quyết định cũ có thể trở nên sai.

Giải pháp tùy yêu cầu:

- TTL ngắn hoặc không cache quyết định nhạy cảm.
- Invalidate theo sự kiện thay đổi owner/share/membership/policy.
- Gắn version/revision của resource và grant.
- Với thao tác ghi, kiểm điều kiện tại DB/transaction.
- Không chia cache cá nhân giữa các request chỉ vì cùng URL.

Không dùng `ALLOW` cho action read để cấp action update. Không dùng `ALLOW` của tenant A tại tenant B.

## 18. Row-Level Security (RLS) là lớp phòng vệ bổ sung

Một số database, chẳng hạn PostgreSQL, hỗ trợ **Row-Level Security (RLS)** để hạn chế hàng dữ liệu mà vai trò kết nối có thể đọc/sửa. RLS có thể giảm nguy cơ một truy vấn ứng dụng quên `WHERE tenant_id=...`.

Ví dụ khái niệm cho việc chỉ xem các tài liệu do mình sở hữu trong tenant:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY document_owner_read
ON documents
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
  AND owner_id::text = current_setting('app.user_id', true)
);
~~~

**Đây là ví dụ đơn giản, không phải policy RLS hoàn chỉnh cho chức năng team sharing.** Trong ứng dụng thực tế phải thiết kế role kết nối, bypass policies, quyền owner table, trạng thái `FORCE ROW LEVEL SECURITY` khi cần, cách cấp context và quản lý pool connection cho đúng.

Nếu dùng session setting `app.user_id`/`app.tenant_id`, các giá trị này phải được set từ **danh tính server đã xác thực** trong phạm vi transaction/kết nối tin cậy, không từ body client. Không để session context của user trước rò sang request sau qua connection pool.

RLS là **defense in depth**, không thay thế toàn bộ application authorization: vẫn cần kiểm action nghiệp vụ, trạng thái, SoD, nghĩa vụ masking, file/object storage và những hệ thống nằm ngoài database.

## 19. Kiểm toán quyết định và quyền riêng tư

Audit object-level nên có đủ dữ liệu để điều tra:

~~~json
{
  "eventType": "authorization.decision",
  "occurredAt": "2026-11-28T10:00:00Z",
  "requestId": "req-obj-421",
  "evaluationId": "eval-obj-98",
  "subjectId": "u17",
  "action": "document.updateContent",
  "resourceType": "document",
  "resourceId": "doc-43",
  "tenantId": "t1",
  "effect": "DENY",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyVersion": "documents.v4",
  "enforcementResult": "BLOCKED"
}
~~~

Audit nên trả lời:

- Ai đã yêu cầu thao tác gì?
- Đối tượng và tenant nào được xét?
- Policy và dữ kiện owner/share/role nào đã dẫn đến quyết định?
- PEP đã thực sự chặn hay DB/storage vẫn có thay đổi?
- Có dấu hiệu dò nhiều ID hoặc thay tenant liên tục không?
- Khi share/role bị thu hồi, những quyền đã lưu cache có còn hiệu lực sai không?

**Decision** khác **enforcement result**. PDP có thể trả `PERMIT` nhưng lệnh update có điều kiện chỉ cập nhật 0 hàng vì tài liệu vừa bị khóa. Khi đó outcome phải phản ánh `CONFLICT`/`NOT_APPLIED` thay vì ghi “đã sửa thành công”.

Không log access token, mật khẩu, nội dung tài liệu private hoặc toàn bộ dữ liệu nhạy cảm. Audit log cũng phải có phân quyền, thời hạn lưu, khả năng đối soát và bảo vệ chống sửa/xóa trái phép theo yêu cầu.

## 20. Các sai lầm object-level thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ kiểm `authenticated=true` | User nào cũng xem dữ liệu mọi user | Kiểm action + object |
| Chỉ kiểm role `editor` | Editor sửa tài liệu người khác | Kiểm owner/share/project/status |
| Chỉ kiểm resource ID tồn tại | Có ID là tải được | Kiểm quyền trên chính ID |
| Đổi ID thành UUID | Khó đoán hơn nhưng BOLA vẫn tồn tại | Kiểm policy bất kể định dạng ID |
| Tin `ownerId` từ request | User giả danh owner | Load owner từ DB |
| Tin tenant từ URL mà không đối chiếu resource | Cross-tenant access | Resolve tenant thật và kiểm membership |
| Kiểm quyền cha nhưng bỏ quan hệ con | Tải attachment tài liệu khác | Verify parent–child mapping |
| UI ẩn nút nhưng API không kiểm | Bypass trực tiếp bằng HTTP client | PEP ở server |
| `read` được dùng cho `exportBulk` | Lộ dữ liệu hàng loạt | Action export riêng và kiểm scope |
| List/search không lọc object | Lộ metadata/count/snippet | Lọc trước pagination và aggregate |
| Batch kiểm mục đầu tiên | Các ID sau vượt quyền | Kiểm từng resource hoặc truy vấn lọc tương đương |
| Ghi sau khi trạng thái đổi | TOCTOU | Guarded write, transaction |
| Cache chỉ khóa theo user/role | Tái sử dụng ALLOW của object khác | Scope cache theo object/action/tenant |
| Job chạy bằng service account quá mạnh | Vượt quyền actor gốc | Delegation scope và recheck khi thực thi |
| Tải file qua storage public | Bypass API | Bảo vệ storage/signed URL |
| Default allow khi thiếu grant/PIP | Fail-open | Deny by default |
| Admin tenant được coi như global admin | Tenant A xem tenant B | Role gắn scope tenant |
| Chỉ test happy path | Không phát hiện BOLA | Test đổi ID, tenant, owner, action |

## 21. Ma trận kiểm thử BOLA/IDOR từ unit đến API

Để kiểm thử, dùng dữ liệu mục 3 cùng ít nhất **hai tenant và nhiều đối tượng cùng loại**. Test quan trọng nhất là **giữ nguyên subject/action và chỉ đổi ID hoặc tenant**.

| Test | Kết quả mong đợi |
|---|---|
| `u17` đọc `doc-42` của mình | `PERMIT` |
| `u17` đọc `doc-43` được share trực tiếp | `PERMIT` |
| Thu hồi share `doc-43` rồi `u17` đọc lại | `DENY` |
| `u17` sửa `doc-43` dù có share đọc | `DENY` |
| `u18` đọc private `doc-42` không share | `DENY` |
| `u17` đọc team `doc-44` t1 | `PERMIT` |
| `u17` sửa team `doc-44` không phải owner | `DENY` |
| `u17` sửa `doc-42` draft, unlocked | `PERMIT` |
| `u17` sửa `doc-45` locked | `DENY` |
| `u17` xóa `doc-42` | `DENY` vì action delete chưa cấp |
| `u17` truy cập `doc-46` qua route tenant t1 | `DENY`/không thấy resource |
| `u17` đọc team `doc-46` với viewer membership t2 | `PERMIT` theo policy |
| User bị đình chỉ nhưng có share grant cũ | `DENY` |
| Membership tenant bị thu hồi | `DENY` |
| Client gửi `ownerId=u17` trong body | Không tăng quyền |
| Client thay `documentId` trong body/route | Phải kiểm đúng object thực |
| Attachment ID thuộc document khác | Không download |
| List/search chứa private của người khác | Không trả metadata trái quyền |
| Batch gồm tài liệu ngoài scope | Không rò object trong batch |
| Role grant của service hết hạn trước job chạy | Job không sử dụng quyền cũ ngoài policy |
| Cache ALLOW của `doc-42` dùng cho `doc-43` | Bị ngăn |
| Policy/PIP lỗi và không có PERMIT | Không thực thi |
| DB chuyển status thành locked giữa check và update | Không ghi trái phép |
| GraphQL resolver hoặc endpoint legacy truy cập cùng object | Cùng quy tắc được thực thi |

### Unit test chính sách

~~~ts
const subject: Subject = { id: "u17", suspended: false };
const membership: Membership = {
  userId: "u17", tenantId: "t1",
  role: "editor", active: true
};
const doc42: Document = {
  id: "doc-42", tenantId: "t1", ownerId: "u17",
  visibility: "private", status: "draft", locked: false
};
const directGrants: DirectGrant[] = [];
const now = Date.now();

expect(decideDocumentAccess(
  subject, membership, doc42, "document.updateContent",
  directGrants, "t1", now
).effect).toBe("PERMIT");

expect(decideDocumentAccess(
  subject, membership,
  { ...doc42, id: "doc-43", ownerId: "u18" },
  "document.updateContent", directGrants, "t1", now
).effect).toBe("DENY");

expect(decideDocumentAccess(
  subject, membership,
  { ...doc42, tenantId: "t2" },
  "document.readContent", directGrants, "t1", now
).effect).toBe("DENY");
~~~

Đây là kiểm thử **PDP**, chưa chứng minh API đã truyền dữ liệu đúng. Integration test phải gọi endpoint thật, đổi ID/tenant, kiểm response và DB, đồng thời kiểm tra rằng PEP không bỏ qua quyết định.

### Kiểm thử thay đổi trong database

Với request update bị DENY, kiểm tra:

~~~text
HTTP response: 403 hoặc 404 theo hợp đồng
DB affectedRows: 0
Document content: không đổi
Không có event "document.updated" đã commit
Audit: có decision và enforcement outcome thích hợp
~~~

Nếu API trả `403` nhưng database đã sửa trước khi quyết định, đó vẫn là lỗi nghiêm trọng.

## 22. Bài tập tình huống: xác định và sửa lỗ hổng

Một API hiện có:

~~~ts
// MẪU KHÔNG AN TOÀN
async function updateAnyDocument(request: Request) {
  if (!request.authenticatedUser) return http(401);
  if (!request.authenticatedUser.permissions.includes(
    "document.updateContent"
  )) return http(403);

  await documents.update(request.params.documentId, request.body);
  return http(204);
}
~~~

Hãy trả lời:

1. Đoạn mã đã kiểm **function-level** hay **object-level**?
2. User có `document.updateContent` có thể sửa tài liệu của người khác bằng cách nào?
3. Nếu document ID là UUID khó đoán, lỗi đã được chữa chưa?
4. Cần tải những dữ kiện nào từ server để đánh giá quyền sửa?
5. Vì sao phải kiểm `tenantId` thật của tài liệu?
6. Nếu user được share quyền đọc tài liệu, điều đó có đủ để sửa?
7. Nếu tài liệu đang ở `status=submitted` hoặc `locked=true`, chính sách có thể quyết định gì?
8. `request.body` có thể chứa những field nguy hiểm nào?
9. Vì sao phải bảo vệ điều kiện trong SQL lúc cập nhật?
10. Nếu endpoint mới đã bảo vệ nhưng một GraphQL mutation cũ vẫn gọi `documents.update(id, body)`, hệ thống đã an toàn chưa?
11. Nếu user có quyền xem ba tài liệu và export job nhận 100 ID, phải kiểm gì?
12. Vì sao audit chỉ ghi “request denied” chưa đủ cho điều tra?

**Đáp án gợi ý:**

1. Chỉ kiểm authentication và permission **ở cấp chức năng**, chưa kiểm đối tượng.
2. Đổi `documentId` thành ID tài liệu khác và gửi update.
3. **Chưa.** UUID giảm khả năng đoán nhưng không giải quyết thiếu authorization.
4. Danh tính đã xác thực, membership/role ở tenant, tài liệu thật, owner, status/locked, action, policy và các grant liên quan.
5. Để ngăn sử dụng quyền tenant A cho resource của tenant B.
6. **Không.** Read grant chỉ cho đúng action read; update cần policy riêng.
7. `DENY` theo ví dụ vì tài liệu không còn ở trạng thái cho phép sửa.
8. `ownerId`, `tenantId`, `status`, `approved`, `visibility`, `sharingRules`…; phải có field allowlist.
9. Vì role/owner/trạng thái có thể đổi sau khi PDP kiểm tra: lỗi TOCTOU.
10. **Chưa.** Mọi đường đến cùng thay đổi phải được thực thi policy tương đương.
11. Action export, từng object, tenant, field được phép, phạm vi và thời điểm thực thi job.
12. Cần subject, action, resource, tenant, policy/version, lý do và outcome; đồng thời không log dữ liệu nhạy cảm.

### Thử sửa theo đúng nguyên tắc

Một cách triển khai tốt hơn:

~~~text
1. Authentication -> lấy actor tin cậy.
2. Parse tenantId/documentId/action, validate body schema.
3. Load document theo đúng tenant, load membership/share tin cậy.
4. PDP đánh giá document.updateContent trên chính document đó.
5. PEP chỉ cho qua nếu final PERMIT.
6. Repository update chỉ trường content, có điều kiện tenant/owner/status/role.
7. Nếu cập nhật 0 hàng thì không báo thành công.
8. Ghi audit tách decision với enforcement outcome.
~~~

**Không cần đặt mọi kiểm tra vào một middleware toàn cục**, nhưng phải có cơ chế thống nhất để tất cả đường truy cập đến action đều bị bảo vệ và dễ kiểm thử.

## 23. Checklist triển khai object-level authorization

- [ ] Mọi endpoint có object ID đều có kiểm tra quyền trên **chính đối tượng được tham chiếu**.
- [ ] Action được xác định rõ: read, update, delete, share, approve, export… không dùng permission quá rộng.
- [ ] Subject đến từ authentication; role, membership, owner, status và share đến từ nguồn server tin cậy.
- [ ] Resource được resolve theo tenant và khi cần project/parent; không tin scope tự khai trong URL/body.
- [ ] Role RBAC được ràng buộc tenant; ABAC và object grants kiểm đúng ID, action và hiệu lực.
- [ ] Deny by default nếu policy/grant thiếu, action lạ hoặc PIP/PDP không đánh giá tin cậy được.
- [ ] PEP thực thi ở server; UI chỉ phản ánh quyền, không phải ranh giới bảo mật.
- [ ] API đọc và data projection không trả dữ liệu private trước khi có PERMIT.
- [ ] List/search/count/facet được lọc theo phạm vi đối tượng trước pagination/aggregation.
- [ ] Batch/export kiểm từng đối tượng và từng trường theo chính sách.
- [ ] Parent–child relation và đường download attachment/file có kiểm đúng resource thật.
- [ ] Storage/signed URL có thời hạn và phạm vi đúng; không để bucket công khai bypass API.
- [ ] Với write, chỉ sửa field của action và có guard/transaction giảm TOCTOU.
- [ ] Async worker, event consumer và service account kiểm quyền theo actor/ủy quyền/scope đúng thiết kế.
- [ ] Cache decision không dùng chung giữa object, action, tenant; có cơ chế thu hồi.
- [ ] RLS khi dùng được xem là lớp bảo vệ bổ sung, không thay thế toàn bộ policy ứng dụng.
- [ ] Audit phân biệt decision và outcome, không lưu token hoặc nội dung nhạy cảm không cần thiết.
- [ ] Test cả happy path và đổi ID, tenant, owner, parent, action, trạng thái, share, cache, batch và endpoint phụ.

**Điểm ghi nhớ:** **Có quyền dùng một chức năng không có nghĩa được thao tác mọi đối tượng mà chức năng đó nhận vào.** Object-level authorization phải kiểm **đúng subject, action, resource thực, tenant và context** ở server; chặn mọi object ngoài scope, kể cả khi người gọi biết ID, có role hợp lệ hoặc đi qua một đường API khác.
