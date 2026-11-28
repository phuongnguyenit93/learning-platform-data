# Policy Information Point (PIP) — Nguồn thông tin cho quyết định phân quyền

> **Chương:** PEP PDP PAP PIP  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Chủ đề:** Vai trò của **Policy Information Point (PIP)** trong việc cung cấp thuộc tính và quan hệ đáng tin cậy để hệ thống đưa ra quyết định cấp quyền chính xác.

Một người dùng gửi yêu cầu sửa tài liệu `doc-42`. Hệ thống đã xác thực được người gọi là `u17`, nhưng chỉ biết danh tính là **chưa đủ** để kết luận người đó có được sửa tài liệu hay không. Cần tìm thêm: `u17` còn là thành viên của tenant chứa tài liệu không, đang có vai trò nào, chủ sở hữu tài liệu là ai, tài liệu đã bị khóa chưa, và liệu có chính sách giới hạn ngữ cảnh hiện hành hay không.

**Policy Information Point (PIP)** là thành phần logic cung cấp những **thuộc tính, dữ kiện và quan hệ** cần thiết cho việc đánh giá chính sách. PIP có thể lấy thông tin từ cơ sở dữ liệu, hệ thống quản lý danh tính, dịch vụ membership, nguồn tài nguyên nghiệp vụ hoặc dịch vụ thuộc tính chuyên biệt.

Điều quan trọng: **PIP cung cấp thông tin; PDP mới đưa ra quyết định; PEP mới thực thi.** Một câu trả lời như `role=editor` từ PIP chưa phải là quyền sửa mọi tài liệu.

Sau bài học, người học có thể:

- Giải thích trách nhiệm của PIP trong kiến trúc **PEP – PDP – PAP – PIP**, và cách thông tin đi từ nguồn dữ liệu đến quyết định.
- Phân loại thuộc tính của **subject, resource, action, environment** và các quan hệ phục vụ RBAC, ABAC, ACL/ReBAC và tenant.
- Thiết kế hợp đồng PIP có **nguồn dữ liệu đáng tin, phạm vi tenant, trạng thái thiếu dữ liệu và lỗi rõ ràng**.
- Xử lý cache, độ mới dữ liệu, thu hồi quyền, tính nhất quán khi đánh giá và những rủi ro thay đổi trạng thái trước lúc thực thi.
- Tạo ví dụ TypeScript/SQL và kiểm thử để ngăn **BOLA/IDOR**, truy cập chéo tenant và việc cấp quyền dựa trên dữ liệu giả hoặc đã lỗi thời.

## 1. PIP nằm ở đâu trong kiến trúc authorization?

Một mô hình phổ biến có bốn trách nhiệm:

| Thành phần | Viết tắt | Nhiệm vụ | Câu hỏi cốt lõi |
|---|---|---|---|
| **Policy Enforcement Point** | **PEP** | Chặn yêu cầu tại API, service hoặc data layer; thực thi kết quả | “Có cho yêu cầu này đi tiếp không?” |
| **Policy Decision Point** | **PDP** | Đánh giá chính sách trên dữ kiện đã được cung cấp | “ALLOW hay DENY?” |
| **Policy Administration Point** | **PAP** | Quản lý, rà soát, phiên bản hóa và triển khai chính sách | “Quy tắc cấp quyền đang có hiệu lực là gì?” |
| **Policy Information Point** | **PIP** | Cung cấp thuộc tính và quan hệ liên quan để đánh giá chính sách | “Dữ kiện nào đúng về người gọi, tài nguyên và ngữ cảnh?” |

Ví dụ:

~~~text
Yêu cầu: u17 muốn document.update trên doc-42

PEP: Có yêu cầu cần được kiểm tra.
PIP: u17 là editor tại tenant t1, membership còn hiệu lực;
     doc-42 thuộc t1, owner=u17, locked=false.
PDP: Policy cho editor sửa tài liệu do mình sở hữu,
     trong cùng tenant, chưa khóa.
PDP: ALLOW.
PEP: Thực hiện cập nhật, bảo vệ điều kiện khi ghi.
~~~

Sơ đồ thể hiện luồng dữ liệu:

~~~mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B[PEP ở API hoặc service]
    B --> C[Đã xác thực chủ thể?]
    C -- Không --> D[Từ chối]
    C -- Rồi --> E[PDP cần dữ kiện để đánh giá]
    E --> F[PIP cung cấp thuộc tính]
    G[Identity / Membership / Resource / Context] --> F
    H[PAP quản lý policy đã phê duyệt] --> I[PDP đánh giá quy tắc]
    F --> I
    I --> J{Quyết định cuối cùng}
    J -- ALLOW --> K[PEP thực thi đúng phạm vi]
    J -- DENY hoặc lỗi --> L[PEP chặn]
    K --> M[Audit khi cần]
    L --> M
~~~

Trong một số triển khai, **PEP lấy thông tin trước rồi chuyển cho PDP**; ở hệ thống khác, **PDP tự gọi PIP khi cần**. Cả hai đều phù hợp nếu dữ liệu có nguồn gốc đáng tin, không mất ranh giới tenant, và chính sách được thực thi nhất quán.

PIP là **vai trò kiến trúc**, không bắt buộc là một dịch vụ độc lập. Một repository đọc membership từ database hoặc một adapter truy vấn hệ thống danh tính có thể đảm nhận trách nhiệm PIP.

## 2. PIP trả lời những câu hỏi dữ liệu nào?

Quyết định phân quyền thường có dạng:

~~~text
Decision = evaluate(
  subject,
  action,
  resource,
  environment,
  policy
)
~~~

PIP giúp làm rõ những giá trị mà việc xác thực hoặc URL đầu vào chưa đủ xác định.

| Nhóm thuộc tính | Ví dụ | Nguồn thường gặp | Tác động đến quyết định |
|---|---|---|---|
| **Subject** | `userId`, `accountStatus`, phòng ban | Hệ thống danh tính/tài khoản | Có phải chủ thể hợp lệ, còn hoạt động? |
| **Tenant membership** | `tenantId`, `role`, `active`, `expiresAt` | Dịch vụ membership / DB | User có quyền ở tổ chức nào? |
| **Resource** | `documentId`, `tenantId`, `ownerId`, `locked`, `classification` | Kho dữ liệu nghiệp vụ | Đối tượng có thuộc phạm vi và điều kiện chính sách? |
| **Relationship** | Owner, thành viên nhóm, ACL, người phê duyệt | Quan hệ trong DB / graph / ACL | User có quan hệ cấp quyền với đúng đối tượng? |
| **Environment / context** | Thời điểm server, mức MFA đã đạt, trạng thái phiên | Server, session đã kiểm chứng, dịch vụ ngữ cảnh | Điều kiện sử dụng hiện tại có thỏa không? |
| **Organization / policy context** | Phòng ban, vùng dữ liệu, trạng thái hợp đồng | Hệ thống nghiệp vụ có thẩm quyền | Có ràng buộc bổ sung theo tổ chức? |

**Action** thường được PEP xác lập từ thao tác nghiệp vụ, chẳng hạn `document.read` hoặc `document.update`. PIP có thể cung cấp thuộc tính hỗ trợ action, nhưng không được để client tự khai “action=admin” rồi coi đó là quyền.

Thuộc tính có thể là giá trị đơn, danh sách, quan hệ hoặc kết quả truy vấn. Ví dụ `departmentId=engineering` là một thuộc tính; `isMemberOf(user, group)` là một quan hệ; `document.ownerId===user.id` là điều kiện được PDP đánh giá dựa trên hai thuộc tính.

## 3. PIP khác authentication và policy decision thế nào?

Xét một access token hợp lệ xác nhận `subject=u17`. Middleware xác thực đã kiểm chứng chữ ký, thời hạn và điều kiện token. Vẫn có thể tồn tại tình huống:

- `u17` đã bị đình chỉ sau khi token được phát hành.
- Role `editor` của `u17` tại tenant `t1` đã bị thu hồi.
- `u17` là `admin` ở `t1` nhưng chỉ là `viewer` ở `t2`.
- Tài liệu `doc-42` đã chuyển owner hoặc bị khóa.

Các dữ kiện **hiện hành** này cần được lấy từ nguồn phù hợp, có thể qua PIP. Token đã xác thực là **bằng chứng danh tính hoặc claims có nguồn gốc kiểm chứng**, nhưng không đồng nghĩa mọi claim về quyền luôn còn mới. Nếu sử dụng claim role trong token, hệ thống cần chính sách rõ về độ tin cậy, thời hạn, cách thu hồi và tenant scope.

Đừng nhầm ba câu hỏi:

| Khâu | Câu hỏi | Kết quả minh họa |
|---|---|---|
| **Authentication** | Yêu cầu đến từ ai? | `u17` |
| **PIP** | Những dữ kiện nào đúng và đáng tin? | `u17` là editor đang hoạt động tại `t1`; `doc-42` chưa khóa |
| **PDP** | Với những dữ kiện đó, chính sách cho phép không? | `ALLOW` hoặc `DENY` |

**PIP không tự cấp quyền**, và trả về `role=admin` cũng không có nghĩa người đó được phép thực hiện mọi action. PDP còn phải xét đúng resource, tenant và các điều kiện khác; PEP phải bảo đảm quyết định được thi hành.

## 4. Tình huống xuyên suốt: PIP trong ứng dụng đa tenant

Giả sử một nền tảng tài liệu phục vụ hai doanh nghiệp:

~~~text
Tenant t1 (Acme)
  u17: editor, active
  u18: viewer, active
  u19: admin, active

Tenant t2 (Beta)
  u17: viewer, active
  u20: admin, active

Document doc-42: tenant=t1, owner=u17, locked=false
Document doc-43: tenant=t1, owner=u18, locked=false
Document doc-44: tenant=t2, owner=u20, locked=false
Document doc-45: tenant=t1, owner=u17, locked=true
~~~

Chính sách minh họa:

- Người dùng phải có tài khoản hoạt động, membership tại tenant của tài liệu phải còn hiệu lực.
- `viewer` có quyền đọc tài liệu trong tenant.
- `editor` được đọc và cập nhật tài liệu **do mình sở hữu**, nếu chưa khóa.
- `admin` được đọc, cập nhật hoặc xóa tài liệu trong tenant, nhưng không sửa/xóa tài liệu đã khóa.
- Mọi action ngoài quy tắc, truy cập ngoài tenant và thiếu dữ liệu bắt buộc đều không được cấp quyền.

### PIP cung cấp dữ liệu gì cho từng yêu cầu?

| Yêu cầu | Dữ kiện PIP cần cung cấp | Decision mong đợi |
|---|---|---|
| `u17` sửa `doc-42` | membership `editor@t1`; owner `u17`; `locked=false` | `ALLOW` |
| `u17` sửa `doc-43` | membership `editor@t1`; owner `u18` | `DENY` |
| `u17` sửa `doc-45` | membership `editor@t1`; owner `u17`; `locked=true` | `DENY` |
| `u17` đọc `doc-44` | membership `viewer@t2`; resource thuộc `t2` | `ALLOW` |
| `u17` sửa `doc-44` | membership `viewer@t2`; owner `u20` | `DENY` |
| `u19` đọc `doc-44` | membership của `u19` chỉ có ở `t1`; document ở `t2` | `DENY` |
| `u18` bị thu hồi membership t1 rồi đọc `doc-42` | Membership hiện hành không hợp lệ | `DENY` |

Đặc biệt: **role phải có phạm vi**. Nếu PIP trả một trường `user.globalRole="admin"` trong khi hệ thống thực sự cấp vai trò theo tenant, PDP có thể đưa ra `ALLOW` vượt ranh giới tổ chức. Hợp đồng dữ liệu nên biểu diễn `(userId, tenantId, role, active)`, không làm mất tenant.

## 5. Thiết kế nguồn dữ liệu PIP đáng tin cậy

PIP thường phải tổng hợp dữ liệu từ nhiều nơi; mỗi thuộc tính cần có **nguồn thẩm quyền** rõ ràng.

### 5.1. Bảng phân định nguồn thẩm quyền

| Thuộc tính | Nguồn nên được tin | Nguồn không đủ tin để cấp quyền |
|---|---|---|
| `subject.id` | Middleware xác thực từ session/token đã kiểm chứng | `userId` tùy ý trong body |
| `account.suspended` | Bản ghi tài khoản / dịch vụ identity hiện hành | Cờ `isActive` do frontend gửi |
| `membership.role` | DB/dịch vụ membership được quản lý | `role` trong query hoặc request body |
| `resource.tenantId` | Bản ghi tài nguyên trên server | Tenant chỉ được khai trong URL |
| `resource.ownerId` | Bản ghi owner/quan hệ chia sẻ đáng tin | `ownerId` do client khai để xin cấp quyền |
| `resource.locked` | Trạng thái workflow/resource hiện hành | `locked=false` trong payload cập nhật |
| `mfaSatisfied` | Phiên hoặc hệ thống MFA đã xác minh | Checkbox “đã MFA” do client gửi |
| `currentTime` | Đồng hồ phía server theo chính sách | Thời điểm do client tự cung cấp |

Dữ liệu từ hệ thống ngoài cũng cần xác thực nguồn, kiểm tra toàn vẹn, phân quyền truy cập và xác định **ngữ nghĩa thuộc tính**. Ví dụ thuộc tính `role="owner"` của một dự án không đồng nghĩa với quyền `owner` của tài liệu nếu hai hệ thống dùng từ “owner” với ý nghĩa khác nhau.

### 5.2. Provenance và chất lượng dữ liệu

Đối với thuộc tính quan trọng, hãy biết:

1. **Nguồn nào** tạo giá trị này?
2. Giá trị có được **xác thực và ánh xạ đúng danh tính** không?
3. Nó có **thuộc đúng tenant/resource** đang đánh giá không?
4. Dữ liệu được đọc **khi nào** và có thể đã bị thay đổi chưa?
5. Nếu nguồn trả thiếu, mâu thuẫn hoặc không khả dụng thì xử lý ra sao?

PIP không nhất thiết phải trả toàn bộ metadata này ở mọi lời gọi; nhưng thiết kế cần có cách theo dõi phiên bản/sự kiện, độ mới hoặc tuổi cache khi mức độ rủi ro yêu cầu.

### 5.3. Chuẩn hóa và kiểm tra schema

Nếu hai hệ thống biểu diễn trạng thái như `ACTIVE`, `active` và `1`, adapter PIP phải ánh xạ theo schema thống nhất, có kiểm tra chặt chẽ. Không nên dùng ép kiểu lỏng như:

~~~ts
// Nguy hiểm nếu "false" là chuỗi có truthiness = true.
const active = Boolean(externalPayload.active);
~~~

Thay vào đó, kiểm tra kiểu/giá trị theo hợp đồng cụ thể. Trường thiếu phải khác với giá trị `false` hợp lệ; một role không nhận diện được cần bị từ chối hoặc xem là lỗi dữ liệu, không chuyển sang `admin` hay giá trị mặc định có quyền cao.

## 6. Hợp đồng PIP: yêu cầu, kết quả và lỗi

PIP nên nhận một yêu cầu có **định danh đã được xác thực/kiểm tra**, và trả thuộc tính kèm trạng thái được mô tả rõ. Ví dụ hợp đồng logic:

~~~ts
type AttributeQuery = {
  authenticatedUserId: string; // Do middleware tin cậy cung cấp
  requestedTenantId: string;   // Phạm vi client muốn thao tác
  documentId: string;          // Đối tượng client muốn thao tác
};

type AttributeBundle = {
  subject: { id: string; suspended: boolean };
  membership: {
    userId: string;
    tenantId: string;
    role: "viewer" | "editor" | "admin";
    active: boolean;
  };
  document: {
    id: string;
    tenantId: string;
    ownerId: string;
    locked: boolean;
  };
};

type PipResult =
  | { kind: "FOUND"; attributes: AttributeBundle }
  | { kind: "NOT_FOUND" }
  | { kind: "UNAVAILABLE" };
~~~

Ở đây, `requestedTenantId` và `documentId` chỉ là **bộ chọn để tìm thông tin**. PIP có trách nhiệm kiểm tra bản ghi thực tế thuộc phạm vi được yêu cầu; chúng không phải bằng chứng cấp quyền.

Phân biệt:

- **`FOUND`**: thuộc tính đã được tải và kiểm chứng đủ để PDP đánh giá.
- **`NOT_FOUND`**: không tìm thấy membership/tài nguyên theo cách tra cứu và phạm vi của chính sách này; PEP có thể xử lý `404` để không lộ sự tồn tại.
- **`UNAVAILABLE`**: hệ thống cung cấp thuộc tính lỗi hoặc chưa thể xác định đầy đủ; không được coi là “thuộc tính rỗng nhưng vẫn đủ quyền”.

Bản thân PIP không cần trả `ALLOW`/`DENY`. Nếu thiếu dữ liệu bắt buộc, tầng quyết định có thể biểu diễn trạng thái `INDETERMINATE`; ở PEP, **không có `ALLOW` đáng tin cậy thì không thực thi hành động**.

Một số nghiệp vụ phân biệt “resource không tồn tại” với “user không được quyền biết resource tồn tại”; API cần nhất quán về việc dùng `403` hoặc `404` để hạn chế tiết lộ thông tin.

## 7. Ví dụ TypeScript: thu thập thuộc tính cho PDP

Ví dụ dưới đây minh họa việc gom thuộc tính từ ba nguồn tin cậy. Đây là code định hướng kiến trúc: `accounts`, `memberships` và `documents` là repository/server services phải được triển khai với validation và hợp đồng truy vấn thích hợp.

~~~ts
type Role = "viewer" | "editor" | "admin";
type Subject = { id: string; suspended: boolean };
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
  locked: boolean;
};

type AuthorizationAttributes = {
  subject: Subject;
  membership: Membership;
  resource: Document;
};

type PipResult =
  | { kind: "FOUND"; data: AuthorizationAttributes }
  | { kind: "NOT_FOUND" }
  | { kind: "UNAVAILABLE" };

interface AccountRepository {
  findById(userId: string): Promise<Subject | null>;
}
interface MembershipRepository {
  findForUserAndTenant(
    userId: string,
    tenantId: string
  ): Promise<Membership | null>;
}
interface DocumentRepository {
  findByIdAndTenant(
    documentId: string,
    tenantId: string
  ): Promise<Document | null>;
}

async function loadAuthorizationAttributes(
  actorId: string,         // Từ middleware xác thực
  tenantId: string,        // Đã parse và validate
  documentId: string,      // Đã parse và validate
  accounts: AccountRepository,
  memberships: MembershipRepository,
  documents: DocumentRepository
): Promise<PipResult> {
  try {
    const subject = await accounts.findById(actorId);
    if (!subject || subject.id !== actorId) {
      return { kind: "NOT_FOUND" };
    }

    // Role phải được lấy trong phạm vi tenant yêu cầu.
    const membership = await memberships.findForUserAndTenant(
      actorId,
      tenantId
    );
    if (!membership) return { kind: "NOT_FOUND" };

    // Không truy vấn tài liệu ngoài tenant đã chọn.
    const resource = await documents.findByIdAndTenant(
      documentId,
      tenantId
    );
    if (!resource) return { kind: "NOT_FOUND" };

    // Kiểm tra invariant để phát hiện dữ liệu nguồn không khớp.
    if (
      membership.userId !== actorId ||
      membership.tenantId !== tenantId ||
      resource.tenantId !== tenantId ||
      resource.id !== documentId
    ) {
      return { kind: "UNAVAILABLE" };
    }

    return {
      kind: "FOUND",
      data: { subject, membership, resource }
    };
  } catch (err) {
    // Ghi lỗi nội bộ đã loại bỏ thông tin nhạy cảm ở lớp vận hành.
    return { kind: "UNAVAILABLE" };
  }
}
~~~

Lưu ý: interface TypeScript không tự bảo đảm dữ liệu runtime từ database hoặc dịch vụ ngoài tuân theo schema. Adapter ở ranh giới nguồn dữ liệu cần kiểm tra `role` thuộc tập enum hợp lệ, `active`/`locked` thực sự là boolean, và mọi ID được ánh xạ đúng. Nếu repository trả schema sai, PIP phải thất bại an toàn.

Chúng ta cố ý **không** trả `role` hay `ownerId` từ body mà client gửi. Việc client đổi `role=admin` không làm thay đổi thuộc tính tin cậy dùng cho PDP.

### Sử dụng thuộc tính PIP trong PDP

Hàm quyết định thuần nhận bundle đã được kiểm chứng:

~~~ts
type Action = "document.read" | "document.update" | "document.delete";

function decide(
  attributes: AuthorizationAttributes,
  action: Action
): "ALLOW" | "DENY" {
  const { subject, membership, resource } = attributes;

  if (subject.suspended || !membership.active) return "DENY";
  if (membership.userId !== subject.id) return "DENY";
  if (membership.tenantId !== resource.tenantId) return "DENY";

  if (action === "document.read") {
    // Chính sách ví dụ: thành viên hợp lệ được đọc trong tenant.
    return "ALLOW";
  }

  if (resource.locked) return "DENY";

  if (action === "document.update") {
    return membership.role === "admin" ||
      (membership.role === "editor" && resource.ownerId === subject.id)
      ? "ALLOW" : "DENY";
  }

  if (action === "document.delete") {
    return membership.role === "admin" ? "ALLOW" : "DENY";
  }

  return "DENY";
}
~~~

PIP cung cấp `locked`, `role`, `ownerId`; PDP áp dụng quy tắc nghiệp vụ để trả `ALLOW` hoặc `DENY`. Tách trách nhiệm giúp kiểm thử độc lập: một bộ test kiểm tra tính đúng của adapter PIP, bộ khác kiểm tra policy trên dữ kiện đầu vào.

## 8. Gắn PIP với endpoint mà không làm lộ tài nguyên

Một endpoint cập nhật nên thực thi theo thứ tự:

~~~ts
async function updateDocument(request: Request) {
  const authenticatedUser = request.authenticatedUser;
  if (!authenticatedUser) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const pip = await loadAuthorizationAttributes(
    authenticatedUser.id,
    tenantId,
    documentId,
    accounts,
    memberships,
    documents
  );

  if (pip.kind === "NOT_FOUND") return response(404);
  if (pip.kind === "UNAVAILABLE") return response(503);

  // PDP chỉ nhận attributes có nguồn gốc server.
  if (decide(pip.data, "document.update") !== "ALLOW") {
    return response(403);
  }

  const title = validateTitle(request.body.title);
  const changed = await documents.updateTitleWithGuard({
    tenantId,
    documentId,
    actorId: authenticatedUser.id,
    title
  });

  return changed ? response(204) : response(409);
}
~~~

Trong ví dụ, `parseTenantId` và `parseDocumentId` chỉ xác nhận đầu vào có định dạng hợp lệ. **Việc có ID đúng định dạng không đồng nghĩa có quyền đối với đối tượng mang ID đó**.

`updateTitleWithGuard` là tên mô tả một thao tác cần **tái kiểm tra điều kiện ngay tại thời điểm ghi**: tenant, membership còn hiệu lực, account, owner, role và trạng thái khóa. Dữ kiện PIP thu thập ở thời điểm đọc có thể thay đổi trước khi ghi (rủi ro **TOCTOU**, *time-of-check to time-of-use*).

Không thể kết luận rằng một câu trả lời `ALLOW` đã cấp quyền vĩnh viễn cho mọi thay đổi về sau. Nếu cần bảo đảm việc thu hồi quyền có hiệu lực tức thời trong các giao dịch đồng thời, hệ thống phải thiết kế isolation, locking hoặc một cơ chế đồng bộ phù hợp.

## 9. Truy vấn SQL làm nguồn thuộc tính và ranh giới tenant

PIP thường lấy membership và resource từ database. Với dữ liệu đa tenant, mỗi truy vấn cần giữ **đúng khóa định danh tài nguyên** và **phạm vi quyền**.

Ví dụ membership theo `userId` và `tenantId`:

~~~sql
-- $1: userId lấy từ phiên đã xác thực
-- $2: tenantId được parse từ route
SELECT m.user_id, m.tenant_id, m.role, m.active
FROM tenant_memberships AS m
WHERE m.user_id = $1
  AND m.tenant_id = $2;
~~~

Và truy vấn tài liệu:

~~~sql
-- $1: documentId, $2: tenantId
SELECT d.id, d.tenant_id, d.owner_id, d.locked
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $2;
~~~

Các biến phải được truyền bằng **tham số truy vấn**, không ghép SQL thủ công. Nếu ID chỉ duy nhất trong tenant, `(tenant_id, id)` phải được bảo toàn từ route, repository đến khóa cache và audit.

Một câu lệnh bảo vệ thao tác cập nhật ngay tại database, minh họa cho chính sách trên:

~~~sql
-- $1: title hợp lệ
-- $2: documentId
-- $3: tenantId
-- $4: actorId từ phiên xác thực
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.active = TRUE
      AND u.suspended = FALSE
      AND (
        m.role = 'admin'
        OR (m.role = 'editor' AND d.owner_id = m.user_id)
      )
  )
RETURNING d.id;
~~~

Tách trách nhiệm để dễ hiểu:

- **PIP** lấy đúng attributes để PDP quyết định.
- **PDP** đánh giá policy cho yêu cầu.
- **PEP/data layer** chỉ cho phép hành động khi thỏa điều kiện, kể cả điều kiện biến động khi ghi.

Câu SQL trên là một lớp bảo vệ thao tác, không có nghĩa mọi policy cần viết lại thủ công trong SQL. Có thể dùng giao dịch, row-level security (RLS) hoặc cơ chế thống nhất khác; lựa chọn phải phù hợp với ranh giới dữ liệu và được kiểm thử. Nếu dùng nhiều cơ chế ở các lớp, quy tắc phải nhất quán để tránh khác biệt giữa quyết định và thực thi.

## 10. PIP, cache và độ mới của thuộc tính

PIP có thể phải truy vấn nhiều dịch vụ; cache giúp giảm độ trễ nhưng cũng có thể giữ **quyền đã bị thu hồi**.

Tình huống:

~~~text
10:00  PIP cache: u17 là admin của t1
10:01  Quản trị viên thu hồi quyền admin của u17
10:02  PDP đọc role=admin từ cache cũ
10:02  Quyết định ALLOW cho hành động xóa tài liệu
~~~

Nếu hành động xóa cần quyền hiện hành, cache đã tạo ra kết quả sai.

Thiết kế nên xem xét:

| Vấn đề | Cách xử lý |
|---|---|
| **Cache key** | Bao gồm tenant, subject và resource nếu thuộc tính phụ thuộc đối tượng; không dùng chỉ `userId` cho membership đa tenant |
| **Độ mới** | Định nghĩa TTL/`validUntil` theo độ nhạy; quyền xóa hoặc đổi role thường cần kiểm tra sát lúc thực thi |
| **Thu hồi quyền** | Có cơ chế invalidation/event, version hoặc tái đọc từ nguồn có thẩm quyền |
| **Policy thay đổi** | Cache dữ kiện và cache decision là hai thứ khác nhau; cần xét cả thay đổi policy |
| **Cache hỏng/không sẵn sàng** | Nếu thiếu dữ kiện bắt buộc, không chuyển sang ALLOW chỉ vì muốn hệ thống tiếp tục |
| **Tính nhất quán** | Các thuộc tính lấy từ nhiều nguồn có thể thuộc các thời điểm khác nhau; xác định snapshot/tính mới phù hợp |

Đối với yêu cầu đọc thông thường có rủi ro thấp, tổ chức có thể chấp nhận độ trễ cache nhất định theo chính sách rõ ràng. Với quyền quản trị, dữ liệu nhạy cảm hoặc thao tác không thể hoàn tác, nên ưu tiên thuộc tính mới và kiểm tra bổ sung.

**Phân biệt cache thuộc tính và cache quyết định:** Cache `role=editor@t1` lưu một dữ kiện; cache `ALLOW document.update on doc-42` lưu kết luận từ nhiều dữ kiện và policy. Cả hai đều cần cơ chế tránh sử dụng sai khi membership, resource hoặc chính sách thay đổi.

## 11. Khi PIP thiếu dữ kiện hoặc nguồn lỗi: không được “fail open”

Hãy phân biệt những tình huống này:

| Trạng thái | Ví dụ | Kết quả an toàn |
|---|---|---|
| Không có membership | `u17` chưa từng thuộc `t2` | Không cấp quyền trong t2 |
| Membership hết hiệu lực | `active=false` hoặc hết hạn | Không cấp quyền |
| Resource không tồn tại trong tenant yêu cầu | `doc-42` thuộc tenant khác | Không lộ resource ngoài phạm vi |
| Thuộc tính bắt buộc thiếu | Không đọc được `ownerId` hoặc `locked` | Không cấp quyền cho action phụ thuộc thuộc tính đó |
| Nguồn PIP lỗi | Timeout đến dịch vụ membership | Không tự coi role là admin; xử lý lỗi dịch vụ |
| Hai nguồn trả dữ liệu mâu thuẫn | Resource tenant từ DB khác với dữ liệu indexing | Chặn hoặc đánh giá theo nguồn có thẩm quyền được quy định, đồng thời điều tra |
| Dữ liệu không hợp lệ | Role ngoài tập enum, ID tenant sai định dạng | Lỗi dữ liệu; không gán quyền cao theo mặc định |

Ở tầng policy có thể dùng trạng thái `INDETERMINATE` để mô tả “chưa đủ cơ sở xác định”. Tại điểm thực thi, **chỉ quyết định ALLOW cuối cùng đáng tin cậy mới cho phép xử lý**. Hợp đồng API có thể trả `403`, `404` hoặc lỗi `5xx` tùy nguồn gốc lỗi và chính sách không tiết lộ dữ liệu.

Một số ứng dụng công khai tài nguyên không cần đăng nhập theo chính sách riêng; điều đó phải là **quy tắc cho phép tường minh**, không phải fallback khi PIP không sẵn sàng.

## 12. PIP trong RBAC, ABAC, object-level và ReBAC

PIP đặc biệt quan trọng khi chính sách vượt ra ngoài việc chỉ kiểm tra role.

### RBAC: thuộc tính role phải có phạm vi

~~~text
subject u17:
  role tại t1 = editor
  role tại t2 = viewer
~~~

Nếu chỉ tải “role mới nhất” hoặc “role đầu tiên” của `u17`, hệ thống có thể cấp sai quyền. PIP phải cung cấp **membership của đúng tenant**; PDP dùng role này để xét action.

### ABAC: cùng role, hai resource, hai quyết định

~~~text
doc-42: owner=u17, locked=false
doc-43: owner=u18, locked=false
doc-45: owner=u17, locked=true
~~~

Với `editor u17`, PDP chỉ cho cập nhật `doc-42`. PIP phải trả đúng owner và trạng thái của **từng resource**, từ đó policy phân biệt các kết quả.

### Object-level ACL: quyền theo ID cụ thể

~~~text
(documentId=doc-43, userId=u17, permission=read)
(documentId=doc-43, userId=u19, permission=update)
~~~

Nếu hệ thống dùng ACL, PIP phải tra theo **đúng resource identifier và tenant**; một ACL mang `docId=42` của tenant A không được áp dụng cho tài liệu ID 42 ở tenant B.

### ReBAC: suy quyền qua quan hệ

Ví dụ: “User được đọc tài liệu nếu thuộc nhóm được chia sẻ tài liệu đó”. PIP có thể trả quan hệ:

~~~text
u17 --memberOf--> team-7
team-7 --canRead--> doc-43
doc-43 --belongsTo--> t1
~~~

PDP đánh giá đường quan hệ theo policy. Cần chú ý nhóm đã bị giải tán, thành viên bị xóa, quan hệ đã hết hạn, hoặc dữ liệu graph cập nhật chậm.

**Ranh giới tenant vẫn phải được áp dụng** nếu đây là điều kiện bắt buộc của sản phẩm. Một đường ACL/ReBAC hợp lệ riêng lẻ không nên tự phá vỡ tenant isolation.

## 13. Các lỗi thiết kế PIP thường tạo lỗ hổng truy cập

| Lỗi | Biểu hiện | Hậu quả |
|---|---|---|
| **Tin thuộc tính từ client** | `role=admin` hoặc `ownerId=u17` trong body được dùng trực tiếp | Leo thang quyền |
| **Mất tenant khi truy vấn** | `findDocument(id)` nhưng thiếu tenant scope | BOLA và rò rỉ dữ liệu giữa tenant |
| **Gộp role nhiều tenant** | Dùng `globalRole` thay `role@tenant` | Admin tenant A có thể truy cập tenant B |
| **Dùng dữ liệu đã bị thu hồi** | Membership trong cache vẫn `active=true` | Tiếp tục cho phép thao tác nhạy cảm |
| **Thiếu thuộc tính được coi là mặc định thuận lợi** | `locked` thiếu bị suy ra `false` | Sửa được tài liệu đang khóa |
| **Sai canonical ID** | Alias ở PIP trỏ đối tượng khác với nơi PEP ghi | Policy đánh giá sai đối tượng |
| **Không đối chiếu thuộc tính nhiều nguồn** | `membership.tenantId` và `resource.tenantId` khác nhau nhưng vẫn ALLOW | Truy cập ngoài phạm vi |
| **PDP lỗi nhưng PEP cho qua** | Timeout PIP/PDP được coi là `ALLOW` | Fail-open |
| **Chỉ kiểm tra tại UI** | Nút bị ẩn nhưng endpoint không hỏi PDP | Gọi API trực tiếp vẫn truy cập |
| **Không kiểm lại điều kiện khi ghi** | Owner/locked thay đổi sau bước PIP | Lỗi TOCTOU |

Một nguyên tắc dễ áp dụng: **attribute chỉ có giá trị bảo mật khi nguồn, phạm vi, ý nghĩa và độ mới của nó phù hợp với quyết định đang được thực hiện**.

## 14. Khả năng quan sát, audit và bảo vệ dữ liệu của PIP

Khi debug “vì sao PDP trả DENY?”, cần đủ dấu vết để xác định PIP đã cung cấp dữ kiện gì, mà không ghi tràn dữ liệu nhạy cảm ra log.

Ví dụ một bản ghi đánh giá được rút gọn:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-81fd",
  "subjectId": "u17",
  "tenantId": "t1",
  "resourceType": "document",
  "resourceId": "doc-45",
  "action": "document.update",
  "pipSources": ["membership-db", "document-db"],
  "attributeState": "FOUND",
  "policyVersion": "documents.v3",
  "decision": "DENY",
  "reasonCode": "DOCUMENT_LOCKED"
}
~~~

Nên chú ý:

- **Ghi kết quả và nguồn ở mức cần thiết**: ID, tenant, trạng thái dữ kiện, policy version, request ID, lý do từ chối phù hợp.
- **Không ghi token, cookie, giá trị bí mật hoặc nội dung tài liệu** chỉ để debug quyền.
- **Đo lỗi nguồn PIP**: timeout, dữ liệu thiếu, tỷ lệ cache cũ, độ trễ tra membership/tài nguyên, số lần đánh giá không xác định.
- **Theo dõi tính nhất quán** giữa các nguồn khi có replication hoặc đồng bộ bất đồng bộ.
- **Quản lý quyền truy cập log**; audit log cũng có thông tin về người dùng, tenant và tài nguyên.
- **Tách kết quả quyết định khỏi kết quả thực thi**: PDP `ALLOW` nhưng thao tác DB bị chặn do trạng thái mới không đồng nghĩa đã cập nhật thành công.

Trong hệ phân tán, nên truyền request/correlation ID qua PEP, PDP và PIP để ghép được dữ liệu kiểm toán. Mức chi tiết log và thời hạn lưu phải tuân theo yêu cầu bảo mật và vận hành của hệ thống.

## 15. Kiểm thử PIP ở nhiều tầng

**Kiểm thử hợp đồng PIP** xác minh adapter trả thuộc tính đúng nguồn, scope và schema. **Unit test PDP** dùng dữ kiện cố định để kiểm tra chính sách. **Integration test API** kiểm tra PEP thực sự lấy dữ kiện và thực thi quyết định, không bỏ lọt endpoint nào.

| Ca thử | Dữ kiện hoặc tình huống | Điều cần xác minh |
|---|---|---|
| Membership đúng tenant | `u17` có `editor@t1` | Trả role đúng tenant, không dùng role tenant khác |
| Truy cập chéo tenant | `u19` chỉ có membership t1, hỏi tài liệu t2 | Không cấp quyền hoặc lộ tài nguyên t2 |
| Owner khác | Editor muốn sửa tài liệu của đồng nghiệp | PIP trả owner thực; PDP từ chối |
| Tài liệu khóa | `locked=true` | Không cho sửa dù editor là owner |
| Client tự khai role | Body có `role=admin` | PIP bỏ qua hoặc từ chối field tự khai |
| Schema dữ liệu sai | `active="false"` hoặc role lạ | Không cấp quyền do ép kiểu lỏng |
| Resource không có trong tenant | ID tồn tại ở tenant khác | Không trả resource ngoài phạm vi |
| PIP timeout | Membership DB không phản hồi | API không thực thi action; lỗi được ghi nhận |
| Membership thu hồi | Cache còn role cũ | Kết quả tuân theo chính sách độ mới và thu hồi |
| Thay đổi sau khi đánh giá | Tài liệu bị khóa trước khi ghi | Data layer chặn ghi trái phép |
| ACL trên hai tenant trùng ID | `documentId=42` ở t1 và t2 | ACL được tra theo đúng scope, không lẫn |
| Truy cập qua download/export | Cùng đối tượng có nhiều đường đọc | Không bỏ qua kiểm tra dựa trên thuộc tính tin cậy |
| Log thuộc tính | Trace có `tenantId` và `reasonCode` | Không lộ token, nội dung, dữ liệu nhạy cảm |

Ví dụ một unit test cho tính nhất quán của PIP:

~~~ts
const result = await loadAuthorizationAttributes(
  "u17",
  "t1",
  "doc-42",
  fakeAccounts,
  fakeMemberships,
  fakeDocuments
);

expect(result.kind).toBe("FOUND");
if (result.kind === "FOUND") {
  expect(result.data.membership.userId).toBe("u17");
  expect(result.data.membership.tenantId).toBe("t1");
  expect(result.data.resource.tenantId).toBe("t1");
}
~~~

Khi dựng fake repositories, hãy thêm các trường hợp trả dữ liệu **cố tình mâu thuẫn** và ném lỗi; chỉ test đường thành công sẽ không phát hiện lỗi fail-open. Thử **hai tenant và hai tài liệu khác owner**, thay ID trong API thực để kiểm tra BOLA/IDOR.

## 16. Bài tập: xác định nguồn thuộc tính và quyết định an toàn

Sử dụng chính sách của mục 4. Hãy tự trả lời trước khi xem đáp án:

1. `u17` là editor của t1 và viewer của t2; muốn sửa `doc-44` thuộc t2. PIP phải trả role nào và PDP nên quyết định gì?
2. `u17` muốn sửa `doc-42`. Client gửi thêm `ownerId=u17` và `locked=false`. PIP có nên tin hai field đó?
3. `u19` là admin t1, muốn đọc `doc-44` thuộc t2. Dữ kiện tối thiểu nào phải được đối chiếu?
4. Membership DB không khả dụng, nhưng cache của `u17` ghi `role=admin@t1` từ hôm trước. Hệ thống có thể tự động cấp quyền xóa không?
5. `u17` được `ALLOW` sửa `doc-42`, sau đó tài liệu bị khóa trước khi cập nhật. Thành phần nào phải chặn thay đổi cuối?
6. PIP tìm theo `documentId=42` nhưng hai tenant đều có bản ghi ID 42. Cần bổ sung gì vào truy vấn và khóa cache?
7. `membership.active` không có trong payload từ hệ thống ngoài. Code dùng `active ?? true`. Điều này có an toàn không?
8. PIP trả `ownerId=u17` nhưng nguồn indexing trả `ownerId=u18`. Có nên chọn bản ghi “cho phép” để request chạy?
9. PIP cho biết `u17` thuộc `team-7`, nhưng quyền đọc của nhóm trên `doc-43` đã bị thu hồi. Việc chỉ xét membership của nhóm có đủ không?
10. Bạn cần xem nguyên nhân `DENY` ở production. Những trường nào nên ghi log, và những dữ liệu nào nên tránh?

**Đáp án gợi ý:**

1. PIP cần trả **`viewer@t2`**; PDP **DENY** hành động sửa vì role tại t2 không đủ quyền.
2. **Không.** Owner và trạng thái khóa phải lấy từ dữ liệu tài nguyên đáng tin cậy trên server.
3. Kiểm tra **membership của `u19` trong t2** và **tenant thực của `doc-44`**; admin t1 không tự có quyền trong t2.
4. **Không mặc định.** Quyết định phải tuân theo yêu cầu độ mới và thu hồi; thiếu dữ kiện đủ tin cậy thì chặn thao tác nhạy cảm.
5. **PEP/data layer** phải bảo vệ điều kiện tại thời điểm ghi qua truy vấn có điều kiện, giao dịch hoặc cơ chế tương đương.
6. Dùng **`(tenantId, documentId)`** trong truy vấn, chính sách liên quan và cache nếu ID chỉ duy nhất trong tenant.
7. **Không.** Thiếu trạng thái bắt buộc không được diễn giải thành membership đang hoạt động.
8. **Không.** Chọn nguồn thẩm quyền đã được định nghĩa, xử lý mâu thuẫn an toàn và điều tra; không chọn giá trị chỉ vì nó cho phép.
9. **Không.** Cần kiểm tra quan hệ chia sẻ nhóm–tài liệu còn hiệu lực, cùng scope và các điều kiện policy khác.
10. Ghi request ID, actor, tenant, resource, action, trạng thái nguồn, policy version, decision/reason khi cần; **tránh token, cookie, giá trị bí mật và nội dung tài liệu**.

## 17. Checklist thiết kế PIP cho ứng dụng thực tế

- [ ] Liệt kê các thuộc tính **PDP thực sự cần** cho từng action và resource.
- [ ] Chỉ định **nguồn thẩm quyền** của subject, role, tenant, owner, trạng thái và quan hệ.
- [ ] Giữ **tenant/resource scope** trong mọi truy vấn, join, ACL và khóa cache.
- [ ] Xác thực định dạng và schema dữ liệu, không tin thuộc tính phân quyền do client tự khai.
- [ ] Quy định ý nghĩa của `null`, “không tồn tại”, “bị thu hồi” và “không lấy được dữ liệu”.
- [ ] Định nghĩa TTL, độ mới, cách vô hiệu hóa cache và xử lý nguồn PIP không khả dụng.
- [ ] Xác nhận PDP và PEP dùng **cùng danh tính tài nguyên đã chuẩn hóa**.
- [ ] Tái kiểm tra điều kiện có thể thay đổi tại thời điểm ghi hoặc ở cơ chế bảo vệ tương đương.
- [ ] Kiểm thử BOLA/IDOR, truy cập chéo tenant, role cũ, dữ liệu sai schema và lỗi nguồn thuộc tính.
- [ ] Có observability/audit đủ để giải thích quyết định mà không lộ dữ liệu nhạy cảm.

**Điểm ghi nhớ:** **PIP cung cấp sự thật đã được xác minh về chủ thể, tài nguyên, tenant và ngữ cảnh.** PDP dùng các dữ kiện đó để quyết định quyền theo policy; PEP thực thi đúng quyết định ở server. Chất lượng, nguồn gốc, phạm vi và độ mới của thuộc tính PIP quyết định một chính sách RBAC/ABAC, quyền cấp đối tượng hay tenant có thể hoạt động an toàn hay không.
