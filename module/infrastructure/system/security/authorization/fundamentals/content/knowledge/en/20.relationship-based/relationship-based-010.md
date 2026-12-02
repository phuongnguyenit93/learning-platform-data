# Kiểm tra relationship server-side — Thực thi phân quyền dựa trên quan hệ tại máy chủ

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hệ thống cần quyết định một **principal** có được thực hiện **action** trên **resource** theo **context** hiện hành hay không. Bài **Kiểm tra relationship server-side**, thuộc chương **Relationship-based**, tập trung vào việc sử dụng các quan hệ giữa người dùng, nhóm, tổ chức, dự án và đối tượng để đưa ra quyết định quyền, rồi **thực thi quyết định tại server** thay vì tin giao diện hoặc dữ liệu do client tự khai.

Học xong bài này, bạn có thể:

1. Giải thích **Relationship-Based Access Control (ReBAC)** và phân biệt **quan hệ** với **permission/action** và **role binding**.
2. Mô hình hóa quan hệ trực tiếp, gián tiếp, nhóm lồng nhau và kế thừa qua tài nguyên bằng graph hoặc relationship tuples có phạm vi tenant.
3. Xây đường kiểm tra server-side từ xác thực chủ thể, tải resource thật, truy vấn relationship, đánh giá chính sách cho đến PEP chặn/thực thi.
4. Nhận biết rủi ro khi tin **ownerId, memberIds, parentId, tenantId** từ client hoặc khi cho tự tạo relationship mà không kiểm tra quyền quản lý.
5. Thiết kế đánh giá có giới hạn vòng lặp, chiều sâu, phiên bản dữ liệu và quy tắc xử lý quan hệ thiếu/cũ, đồng thời kết hợp RBAC, ABAC và DENY.
6. Kiểm thử BOLA/IDOR, leo thang qua group/share, truy cập chéo tenant, vòng lặp graph, thu hồi quyền và TOCTOU trong API, batch, search và job bất đồng bộ.

## 1. ReBAC trả lời câu hỏi nào?

**Relationship-Based Access Control (ReBAC)** quyết định quyền dựa trên **quan hệ được xác minh giữa chủ thể và tài nguyên**, có thể qua các nút trung gian như team, group, workspace, project hoặc folder.

Ví dụ:

~~~text
usr-an --member_of--> group-finance
group-finance --viewer_of--> folder-budget
folder-budget --parent_of--> document-budget-81
~~~

Nếu chính sách định nghĩa **viewer trên folder** được quyền đọc tài liệu con, user An có thể đọc **document-budget-81** thông qua chuỗi quan hệ này. Tuy nhiên, graph chỉ cung cấp **bằng chứng về quan hệ**; quyền cuối cùng còn phụ thuộc action, tenant, trạng thái tài nguyên, điều kiện ABAC và chính sách kế thừa.

ReBAC thường phù hợp với hệ thống cộng tác, chia sẻ tài liệu, quản lý dự án, tổ chức nhiều tầng và sản phẩm có quyền phát sinh từ những quan hệ động.

Một phép kiểm tra đúng cần biểu diễn đầy đủ:

~~~text
canAccess(
  principal = user:usr-an,
  action = document.read,
  resource = document:doc-81,
  context = {tenant: north, session: verified, time: trusted}
)
    -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

**Quan hệ không đồng nghĩa permission.** User có quan hệ **member** với project không mặc nhiên được **delete** mọi tài liệu của project. Phải định nghĩa **relation nào cấp action nào**, trên phạm vi nào.

### 1.1. So sánh ReBAC, RBAC và ABAC

| Mô hình | Đặc điểm trung tâm | Ví dụ |
| --- | --- | --- |
| **RBAC** | Principal được gán role; role chứa permission | usr-an là project_editor tại project-7 |
| **ABAC** | Quyền còn phụ thuộc thuộc tính và điều kiện | Chỉ export khi MFA hợp lệ, tài liệu không bị khóa |
| **ReBAC** | Quyền được suy từ chuỗi quan hệ giữa các đối tượng | An là thành viên group được chia sẻ folder chứa tài liệu |
| **ACL trực tiếp** | Liệt kê ai có quan hệ/permission trên object | doc-81 có viewer là usr-an |
| **Scope** | Giới hạn tập tài nguyên mà grant/role/quan hệ bao phủ | Quyền viewer ở project-7 thuộc tenant north |

Các mô hình có thể **kết hợp**. Một graph ReBAC có thể biểu diễn nhóm và tổ chức, rồi policy ABAC kiểm tra **classification**, **legalHold**, **MFA** hoặc **device posture** trước khi PERMIT.

## 2. Mô hình hóa relationship bằng tuple

Một cách phổ biến là biểu diễn quan hệ dưới dạng:

~~~text
object#relation@subject
~~~

Ví dụ minh họa:

~~~text
group:finance#member@user:usr-an
project:project-7#viewer@group:finance
document:doc-81#editor@user:usr-binh
document:doc-81#parent@folder:folder-7
folder:folder-7#viewer@group:finance
~~~

Ý nghĩa:

- **group:finance#member@user:usr-an:** An là thành viên của nhóm finance.
- **project:project-7#viewer@group:finance:** nhóm finance có quan hệ viewer tại project-7.
- **document:doc-81#editor@user:usr-binh:** Bình có quan hệ editor trực tiếp trên doc-81.
- **document:doc-81#parent@folder:folder-7:** doc-81 nằm dưới folder-7.
- **folder:folder-7#viewer@group:finance:** group finance là viewer ở folder-7.

Đây là **cú pháp học thuật** để minh họa tuple; không phải tuyên bố về DSL của một engine cụ thể. Những hệ thống graph authorization khác nhau có cú pháp, ngữ nghĩa userset, xử lý subject relation và consistency token riêng.

### 2.1. Một tuple chưa đủ mô tả toàn bộ quyền

Một tuple chỉ có object, relation và subject thường chưa đủ cho môi trường đa tenant hoặc lifecycle. Bản ghi thực tế có thể cần:

~~~json
{
  "tupleId": "rel-981",
  "tenantId": "north",
  "object": {
    "type": "document",
    "id": "doc-81"
  },
  "relation": "viewer",
  "subject": {
    "type": "group",
    "id": "finance"
  },
  "status": "active",
  "grantedAt": "2026-11-10T08:00:00Z",
  "expiresAt": null,
  "version": 6,
  "grantedBy": "usr-admin-1"
}
~~~

Không nhất thiết mọi engine lưu những trường này cùng một bảng, nhưng **tenant, version, nguồn cấp, trạng thái và độ mới** phải có nguồn tin cậy để đánh giá và kiểm toán khi cần.

**Không cho client tự gửi tuple rồi coi nó là relationship đang tồn tại.** Quan hệ cấp quyền cần được ghi và xác minh bởi hệ thống có thẩm quyền.

## 3. Từ relationship sang permission cần chính sách tường minh

Giả sử ứng dụng tài liệu định nghĩa bảng:

| Relation đối với document/folder | document.read | document.update | document.delete |
| --- | --- | --- | --- |
| **viewer** | Có thể cho phép | Không | Không |
| **editor** | Có thể cho phép | Có thể cho phép | Không mặc định |
| **owner** | Có thể cho phép | Có thể cho phép | Có thể cho phép theo policy |
| **blocked** | Từ chối theo rule ưu tiên | Từ chối | Từ chối |
| **parent** | Chỉ mô tả cấu trúc | Không tự cấp quyền | Không tự cấp quyền |
| **member** của group | Chỉ là quan hệ thành viên | Phụ thuộc grant ở object/folder | Phụ thuộc grant ở object/folder |

Từ **có thể cho phép** nhấn mạnh đây là **một nguồn ALLOW ứng viên**, chưa phải quyết định cuối. User có thể không còn active, resource có thể thuộc tenant khác, có rule DENY hoặc tài liệu đang chịu legal hold.

Ví dụ chính sách:

~~~text
PERMIT document.update WHEN
    principal.active
    AND principal có membership tenant/resource hợp lệ
    AND (
        direct_relation(document, principal, editor)
        OR direct_relation(document, principal, owner)
        OR allowed_inherited_relation(document.parent, principal, editor)
    )
    AND resource.locked == false
    AND không có DENY áp dụng
~~~

Đường quan hệ nào được chấp nhận, có kế thừa qua bao nhiêu cấp, **relation editor của folder** có áp dụng cho document con không đều phải được định nghĩa rõ.

### 3.1. Tính kế thừa không phải mặc định

Một tài liệu thuộc folder không tự có nghĩa mọi quyền folder đều được kế thừa. Phân biệt:

- **Containment:** folder chứa document.
- **Relationship grant:** user hoặc group có quan hệ viewer/editor với folder.
- **Inheritance rule:** policy cho phép quan hệ ở folder áp dụng xuống document con với những action nhất định.

Nếu thiếu **inheritance rule**, một tuple parent chỉ biểu diễn **cấu trúc dữ liệu**, không phải bằng chứng quyền.

### 3.2. Direct relation và đường gián tiếp

~~~mermaid
flowchart TD
    U["User: usr-an"] -->|"member"| G["Group: finance"]
    G -->|"viewer"| F["Folder: budget"]
    F -->|"parent của"| D["Document: doc-81"]
    U -->|"owner trực tiếp"| D2["Document: doc-82"]
    G -->|"member lồng"| G2["Group: department"]
    G2 -->|"editor"| P["Project: proj-7"]
    P -->|"chứa theo model"| D3["Document: doc-83"]
~~~

Một chính sách có thể chấp nhận cả đường trực tiếp và đường gián tiếp qua group/project/folder, nhưng phải xác định **loại cạnh** nào có tác dụng cấp quyền. Một liên kết **document references task** không thể tùy tiện được coi như quan hệ parent để mở quyền truy cập.

## 4. Multi-tenant: quan hệ phải nằm đúng ranh giới

Giả sử user An được gán viewer của group finance trong tenant **north**, còn document **doc-s-99** thuộc **south**. Một tìm kiếm graph trả thấy tên group giống nhau ở south không có nghĩa An được quyền tại south.

~~~text
tenant north:
  group:finance#member@user:usr-an
  folder:budget#viewer@group:finance

tenant south:
  group:finance (ID hoặc tên hiển thị có thể trùng)
  document:doc-s-99 thuộc tenant south

Không được ghép những cạnh ở hai tenant để tạo đường ALLOW.
~~~

Yêu cầu tối thiểu:

1. Principal được xác thực; membership tenant hiện hành được kiểm tra.
2. **Tenant thực** của resource được tải từ database hoặc PIP có thẩm quyền.
3. Các tuple được dùng để suy quyền có **tenant/scope nhất quán** với resource và relationship schema.
4. Các ID được chuẩn hóa/kết hợp với namespace/tenant khi cần để tránh nhầm trùng ID.
5. Nếu hỗ trợ chia sẻ **xuyên tenant**, phải có policy và loại cạnh riêng, không phải tự bỏ tenant filter để tiện truy vấn.

Một user có role **admin** tại north cũng không tự có quyền quản trị các relationship của south.

### 4.1. Không tin tenantId hoặc ownerId trong request

Ví dụ client gửi:

~~~http
GET /api/tenants/north/documents/doc-s-99 HTTP/1.1
Authorization: Bearer <verified-token>
X-Resource-Tenant: north
X-Owner-Id: usr-an
~~~

Đường dẫn và header là **dữ liệu do người gọi có thể điều khiển**, không chứng minh doc-s-99 thuộc north hoặc thuộc quyền sở hữu của An. Server phải tải metadata thật theo ID và tenant/ràng buộc có thẩm quyền, sau đó quyết định.

Nếu không được phép tiết lộ tài liệu tồn tại, endpoint có thể trả **404** thay vì **403** theo policy, nhưng vẫn phải bảo đảm không đọc/trả resource trái quyền.

## 5. Quan hệ và trust boundary của client–server

Một anti-pattern:

~~~typescript
// SAI: caller tự khai mối quan hệ cấp quyền.
if (request.body.isOwner || request.body.relationship === "editor") {
  await updateDocument(request.body.documentId, request.body.patch);
}
~~~

Tương tự, việc UI hiển thị nút **Edit** vì đã tải một lần danh sách thành viên không phải quyết định phân quyền có thể tin cậy cho API ghi.

Nguyên tắc:

- **Client chỉ yêu cầu action, chọn ID hoặc đề nghị tạo/xóa quan hệ**.
- **Server xác thực actor**, xác minh resource thật và dữ liệu graph.
- **PDP/authorization service** đánh giá policy và relation theo nguồn tin cậy.
- **PEP/route handler** chỉ thực thi khi có **PERMIT hợp lệ cho đúng principal–action–resource–context**.
- **Audit** ghi cả kết quả quyết định và kết quả thực thi/commit.

**Graph traverse phía client chỉ phục vụ UI/UX**, không phải lớp bảo vệ. Client có thể sửa JavaScript, gọi API trực tiếp, đổi object ID hoặc thao túng request body.

## 6. Vòng đời một request kiểm tra relationship tại server

Một luồng an toàn:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource store / PIP
    participant P as PDP / Relationship service
    participant D as Database
    participant L as Audit

    C->>E: PATCH /documents/doc-81
    E->>E: Xác thực principal từ session
    E->>R: Tải doc-81 và tenant, parent, trạng thái thật
    R-->>E: Resource metadata có thẩm quyền
    E->>P: Check(user, document.update, doc-81, context)
    P->>R: Relationship graph, group, policy, ABAC
    R-->>P: Snapshot/version và các tuple liên quan
    P-->>E: PERMIT hoặc không PERMIT
    alt PERMIT hợp lệ
        E->>D: Conditional UPDATE trong scope/transaction
        D-->>E: committed hoặc conflict
    else DENY / NOT_APPLICABLE / INDETERMINATE
        E->>E: Không thực thi mutation
    end
    E->>L: actor/action/resource/decision/outcome
    E-->>C: Response theo hợp đồng API
~~~

Trong kiến trúc thực, **PIP** có thể là service tra resource/membership, còn relationship engine cũng có thể là PDP; không nhất thiết ba thành phần tồn tại ở ba process khác nhau. Điều quan trọng là **mỗi nguồn dữ liệu biết ai có quyền cung cấp và cập nhật nó**.

### 6.1. Các bước bắt buộc ở PEP

1. **Authenticate:** xác định principal từ token/session có issuer, audience, expiry và chữ ký hợp lệ hoặc cơ chế tương đương.
2. **Resolve action:** ánh xạ **PATCH document** thành action cụ thể **document.update**, không tin chuỗi action tự khai trong body.
3. **Resolve resource:** xác minh ID, tenant, parent, owner, trạng thái của đúng object từ nguồn server.
4. **Evaluate:** hỏi PDP về quyền đối với principal, action, resource, context và scope.
5. **Enforce:** chặn nếu kết quả không phải PERMIT đáng tin hoặc nghĩa vụ bắt buộc không thể thực hiện.
6. **Execute safely:** dùng transaction/conditional write và kiểm tra lại các điều kiện liên quan ở điểm commit theo cam kết nhất quán.
7. **Audit:** phân biệt authorization decision, enforcement outcome và business execution outcome.

Điểm quan trọng: **một PERMIT cho document.read không dùng lại cho document.update**; một PERMIT cho doc-81 không tự cho phép sửa doc-82.

### 6.2. PEP, PDP, PIP và PAP

| Thành phần | Vai trò trong ReBAC |
| --- | --- |
| **PEP** | Chặn/cho phép action tại server và thực thi các obligations |
| **PDP** | Đánh giá liệu chuỗi relation hợp lệ có tạo permission cho action này không |
| **PIP** | Cung cấp tuple, membership, ancestry, trạng thái object/tenant và thuộc tính ABAC |
| **PAP** | Quy định và phát hành policy ánh xạ relation → permission; kiểm soát quyền thay đổi graph |
| **Resource store** | Nguồn metadata thực của resource; có thể chính là một PIP |
| **Relationship store** | Lưu quan hệ đã được cấp qua API/workflow có thẩm quyền |
| **Audit pipeline** | Chứng minh quan hệ nào được dùng, policy version và kết quả đã thực thi |

Không suy rằng **relationship store** tự an toàn vì đang ở backend. Một API quản lý graph thiếu kiểm tra actor cũng có thể tạo quan hệ giả, rồi mọi request sau trở thành PERMIT “hợp lệ” theo dữ liệu đã bị đầu độc.

## 7. Tạo/xóa relationship là hành động cần phân quyền riêng

Một endpoint quản lý chia sẻ:

~~~http
POST /api/tenants/north/documents/doc-81/relationships HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "relation": "viewer",
  "subjectType": "user",
  "subjectId": "usr-binh"
}
~~~

Không được tự động ghi tuple chỉ vì caller đã đăng nhập hoặc có quyền đọc document.

Server phải:

1. Xác minh caller có **document.share** hoặc **relationship.manage** trong đúng scope doc-81, không chỉ có **document.read**.
2. Tải doc-81 và tenant thực; kiểm tra subject được cấp có tồn tại và được phép nhận quyền theo policy.
3. Kiểm tra relation được hỗ trợ, ví dụ viewer/editor, và actor có được cấp relation đó không; tránh editor tự cấp owner nếu không có quyền.
4. Chặn việc tạo cạnh vượt tenant nếu không có cơ chế chia sẻ xuyên tenant được phê duyệt.
5. Kiểm tra bất biến graph: không tạo parent cycle, không chuyển owner/tenant sai workflow, không vượt scope.
6. Ghi tuple trong transaction có kiểm tra version/idempotency, audit actor–subject–object–relation–scope–reason.
7. Phát sự kiện invalidation cho PDP/PEP/cache/search và kiểm tra trạng thái lan truyền theo SLA.

**Quyền quản lý quan hệ thường khác quyền sử dụng tài nguyên.** Người có thể sửa nội dung document không mặc nhiên được cấp thêm owner, xóa toàn bộ ACL hoặc thay tenant.

### 7.1. Revoke và xóa group membership

Thu hồi quan hệ:

~~~text
group:finance#member@user:usr-an   -> revoked
~~~

có thể làm mất quyền qua nhiều document/project. Tuy nhiên user có thể vẫn nhận cùng permission từ:

~~~text
document:doc-81#viewer@user:usr-an
group:other-group#member@user:usr-an
folder:budget#editor@group:other-group
~~~

**Thu hồi một tuple không chắc đã làm mất effective permission.** Sau khi revoke phải đánh giá lại các đường quan hệ còn lại và kết quả PERMIT/DENY theo policy.

### 7.2. Không dùng quan hệ cấp quyền làm workflow cấp quyền mơ hồ

Ví dụ client muốn gán **owner** cho chính nó bằng API share, hoặc chuyển document vào folder mà user là viewer để tự tạo đường truy cập. Những hành động **share, move, reparent, transfer ownership, add group membership** đều có thể mở rộng tập quyền hiệu lực. Chúng phải có permission và kiểm soát nghiệp vụ riêng, không chỉ cập nhật một cột foreign key.

## 8. Truy vấn graph: đúng đường quan hệ, đúng phạm vi

Một graph checker phải biết **quy tắc duyệt cạnh**, không chỉ “có đường đi từ user tới document”.

Ví dụ:

~~~text
user --member--> group
group --viewer--> folder
folder --parent-of--> document
~~~

được chấp nhận cho document.read **chỉ khi** policy định nghĩa phép kế thừa viewer từ folder xuống document.

Nhưng:

~~~text
user --member--> group
group --follows--> project
project --references--> document
~~~

không tự cấp quyền đọc document. Quan hệ **follows/references** không phải quan hệ grant nếu policy không định nghĩa chúng.

### 8.1. Vòng lặp và giới hạn duyệt

Một group có thể chứa group khác:

~~~text
group:dept#member@group:team-a
group:team-a#member@group:dept    (cycle)
~~~

Nếu traversal đệ quy không phát hiện chu trình, checker có thể lặp vô hạn hoặc bị DoS.

Cần:

- Theo dõi **visited set** cho node/edge đã xử lý.
- Giới hạn chiều sâu, số node/cạnh, deadline và tài nguyên tính toán.
- Đảm bảo mọi cạnh được duyệt thuộc relation type/tenant hợp lệ.
- Có ngữ nghĩa rõ khi truy vấn vượt giới hạn: **không PERMIT**, thường INDETERMINATE và fail closed.
- Dùng chỉ mục, cache hoặc adjacency query tối ưu cho đường quan hệ thông dụng.
- Không để user đưa vào một traversal DSL tùy ý để đọc raw graph hoặc dò đối tượng ẩn.

### 8.2. ReBAC không đồng nghĩa duyệt hết đồ thị

Nhiều hệ thống cho phép biểu thức permission như **viewer = direct viewer OR group member OR parent viewer**, nhưng chỉ các cạnh được chính sách cho phép. Việc tìm tất cả node có thể tới được không chứng minh một **permission** hợp lệ.

Một rule **deny-overrides** cũng có thể chặn một đường ALLOW hợp lệ, ví dụ document đã bị khóa hoặc bị đánh dấu không cho xuất dữ liệu. Cần định nghĩa thuật toán kết hợp thay vì giả định “thấy một đường ALLOW thì bỏ qua mọi DENY”.

## 9. Ví dụ TypeScript: evaluator quan hệ có giới hạn và fail closed

Ví dụ này triển khai một **mô hình ReBAC giản lược**:

- **Tenant** có membership đã xác minh; mọi tuple dùng để cấp quyền nằm trong cùng tenant.
- **Group membership** cho phép nhóm chứa nhóm khác, với quan hệ **group:outer#member@group:inner**.
- **Document** có một **folder cha** đã được xác minh bởi nguồn quản lý tài nguyên.
- Viewer, editor và owner có thể được gán trực tiếp trên document hoặc trên folder chứa document.
- **Blocked** ở document hoặc folder thắng mọi ALLOW theo quy tắc **deny-overrides** của ví dụ.
- Read chấp nhận viewer/editor/owner; update chấp nhận editor/owner; delete chỉ chấp nhận **owner trực tiếp trên document**, không kế thừa owner của folder.
- Với **document.delete**, legal hold phải là false.
- Read đối với tài liệu restricted còn cần MFA đã được xác nhận theo policy.

Đây là **semantics do bài học tự định nghĩa**, không phải cú pháp hoặc logic mặc định của một sản phẩm relationship authorization cụ thể.

### 9.1. Các kiểu dữ liệu đáng tin cậy

~~~typescript
type Action =
  | "document.read"
  | "document.update"
  | "document.delete";

type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type SubjectType = "user" | "group";
type ObjectType = "group" | "document" | "folder";
type Relation = "member" | "viewer" | "editor" | "owner" | "blocked";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  folderId: string | null;
  classification: "public" | "internal" | "restricted";
  legalHold: boolean;
  deleted: boolean;
  version: number;
};

type RelationTuple = {
  tenantId: string;
  objectType: ObjectType;
  objectId: string;
  relation: Relation;
  subjectType: SubjectType;
  subjectId: string;
  active: boolean;
  expiresAtMs: number | null;
};

type VerifiedGraphSnapshot = {
  tenantId: string;
  policyVersion: string;
  graphVersion: string;
  complete: boolean;
  expiresAtMs: number;
  tuples: readonly RelationTuple[];
};

type RequestContext = {
  nowMs: number;           // Đồng hồ server.
  mfaVerified: boolean;    // Đã được xác thực từ session.
};

type EvaluationInput = {
  principal: VerifiedPrincipal;
  membership: TenantMembership | null;
  document: DocumentResource;
  action: Action;
  graph: VerifiedGraphSnapshot;
  context: RequestContext;
};
~~~

**Điều kiện quan trọng:** chữ **Verified** trong tên kiểu chỉ mô tả hợp đồng. Nó **không chứng minh** đối tượng đã được xác thực. Các dữ liệu phải do adapter server kiểm tra nguồn, schema runtime, tenant, trạng thái, version và tính đầy đủ trước khi gọi evaluator.

Nếu PIP chỉ trả **một phần graph** nhưng gắn **complete=true**, evaluator có thể đưa ra kết quả sai. **complete** phải là tính chất có bảo đảm của đường đọc, không được nhận từ body của client.

### 9.2. Truy vết membership nhóm lồng nhau

Quan hệ group thành viên có thể là:

~~~text
group:finance#member@user:usr-an
group:department#member@group:finance
group:regional#member@group:department
~~~

Khi đó user An là thành viên trực tiếp của finance và gián tiếp của department, regional **nếu** policy cho phép nested membership. Hàm bên dưới dùng visited set và giới hạn xử lý để không lặp vô hạn.

~~~typescript
function tupleActive(
  tuple: RelationTuple,
  tenantId: string,
  nowMs: number
): boolean {
  return (
    tuple.tenantId === tenantId &&
    tuple.active &&
    (tuple.expiresAtMs === null || tuple.expiresAtMs > nowMs)
  );
}

type SubjectRef = {
  type: SubjectType;
  id: string;
};

function resolveGroups(
  principalId: string,
  tenantId: string,
  graph: VerifiedGraphSnapshot,
  nowMs: number
): Set<string> | null {
  const result = new Set<string>();
  const seenSubjects = new Set<string>(["user:" + principalId]);
  const queue: SubjectRef[] = [{ type: "user", id: principalId }];

  const MAX_VISITED = 300;
  let visited = 0;

  while (queue.length > 0) {
    if (++visited > MAX_VISITED) {
      // Không cho phép khi traversal vượt giới hạn bảo vệ.
      return null;
    }
    const subject = queue.shift()!;

    for (const tuple of graph.tuples) {
      if (!tupleActive(tuple, tenantId, nowMs)) continue;
      if (tuple.objectType !== "group" || tuple.relation !== "member") {
        continue;
      }
      if (tuple.subjectType !== subject.type) continue;
      if (tuple.subjectId !== subject.id) continue;

      const groupId = tuple.objectId;
      const key = "group:" + groupId;
      if (!seenSubjects.has(key)) {
        seenSubjects.add(key);
        result.add(groupId);
        queue.push({ type: "group", id: groupId });
      }
    }
  }

  return result;
}
~~~

Điểm cần nhớ:

- Hàm **không** cho phép nếu graph traverse quá giới hạn; null là **không thể kết luận**, không phải nhóm rỗng đã được chứng minh.
- Phép duyệt chỉ đi qua quan hệ **member** trên object kiểu **group** trong đúng tenant; không duyệt mọi cạnh bất kỳ.
- Hàm dùng vòng lặp đơn giản, quét tuples nhiều lần nên không tối ưu với graph lớn. Production nên dùng adjacency index, graph query hoặc engine chuyên dụng có deadline/limit.
- **Vòng lặp group** được chặn bởi visited set. Điều này không thay thế kiểm tra tính hợp lệ của dữ liệu graph lúc cấp quan hệ.
- Nếu graph snapshot bị phân trang thiếu, chưa giải quyết được consistency hoặc dữ liệu bị mất, phải xử lý **INDETERMINATE/fail closed**, không trả Set rỗng như một sự thật đầy đủ.

### 9.3. Từ quan hệ đến quyết định trên document

~~~typescript
function subjectMatches(
  tuple: RelationTuple,
  principalId: string,
  groups: ReadonlySet<string>
): boolean {
  return (
    (tuple.subjectType === "user" && tuple.subjectId === principalId)
    || (tuple.subjectType === "group" && groups.has(tuple.subjectId))
  );
}

function relationCanGrant(
  relation: Relation,
  action: Action,
  inheritedFromFolder: boolean
): boolean {
  switch (action) {
    case "document.read":
      return relation === "viewer"
        || relation === "editor"
        || relation === "owner";
    case "document.update":
      return relation === "editor" || relation === "owner";
    case "document.delete":
      // Không kế thừa quyền xóa theo folder trong policy này.
      return !inheritedFromFolder && relation === "owner";
  }
}

function evaluateRelationshipAccess(
  input: EvaluationInput
): Decision {
  const { principal, membership, document, graph, context, action } = input;

  if (!principal.active || document.deleted) return "DENY";
  if (!Number.isFinite(context.nowMs)) return "INDETERMINATE";

  if (
    principal.activeTenantId !== document.tenantId ||
    !membership?.active ||
    membership.userId !== principal.id ||
    membership.tenantId !== document.tenantId
  ) return "DENY";

  if (
    !graph.complete ||
    graph.tenantId !== document.tenantId ||
    !Number.isFinite(graph.expiresAtMs) ||
    graph.expiresAtMs <= context.nowMs ||
    !graph.policyVersion ||
    !graph.graphVersion
  ) return "INDETERMINATE";

  if (action === "document.delete" && document.legalHold) {
    return "DENY";
  }

  const groups = resolveGroups(
    principal.id, document.tenantId, graph, context.nowMs
  );
  if (groups === null) return "INDETERMINATE";

  const applicable = graph.tuples.filter(tuple => {
    if (!tupleActive(tuple, document.tenantId, context.nowMs)) {
      return false;
    }

    const direct = tuple.objectType === "document"
      && tuple.objectId === document.id;
    const viaFolder = tuple.objectType === "folder"
      && document.folderId !== null
      && tuple.objectId === document.folderId;

    return (direct || viaFolder)
      && subjectMatches(tuple, principal.id, groups);
  });

  // DENY được định nghĩa là một rào chắn bao phủ cả object lẫn folder.
  if (applicable.some(tuple => tuple.relation === "blocked")) {
    return "DENY";
  }

  const hasAllow = applicable.some(tuple => {
    const viaFolder = tuple.objectType === "folder";
    return relationCanGrant(tuple.relation, action, viaFolder);
  });
  if (!hasAllow) return "NOT_APPLICABLE";

  // Rào chắn ABAC độc lập với đường quan hệ.
  if (document.classification === "restricted" && !context.mfaVerified) {
    return "DENY";
  }

  return "PERMIT";
}
~~~

Các hành vi minh họa:

| Điều kiện | Kết quả |
| --- | --- |
| An là member của group có viewer ở folder chứa doc-81 | Có thể PERMIT document.read |
| Cùng quan hệ viewer nhưng gọi document.update | NOT_APPLICABLE, PEP chặn |
| An có editor trực tiếp ở doc-81 | Có thể PERMIT read/update |
| An là owner của folder, gọi delete doc-81 | Không tự được delete theo rule ví dụ |
| An là owner trực tiếp của doc-81, không có legal hold | Có thể PERMIT delete nếu điều kiện khác thỏa |
| Có blocked ở document hoặc folder | DENY dù còn ALLOW |
| Document restricted nhưng chưa MFA | DENY |
| Graph thiếu/snapshot hết hạn | INDETERMINATE, PEP chặn |
| User có mọi quan hệ ở north nhưng document thuộc south | DENY |

### 9.4. Giới hạn của evaluator cần nêu rõ

Đoạn code trên **không phải engine production** vì:

1. Chỉ hỗ trợ một folder cha, không hỗ trợ **nhiều tầng folder/project** hoặc graph với nhiều parent.
2. Giả định resource metadata, folderId và các tuple **đã được PIP/server xác minh**, có schema runtime đúng và toàn bộ cạnh không vượt tenant. Production phải xác minh quan hệ folder thuộc tenant của resource và không bị sửa trái phép.
3. Snapshot **complete=true** chưa được hàm tự xác minh; adapter phải bảo đảm nó gồm đầy đủ các cạnh liên quan, kể cả blocked, group membership và grant.
4. Chưa giải quyết **policy combining** của nhiều hệ thống/tenant hoặc kiểu deny khác; chỉ dùng deny-overrides theo định nghĩa bài.
5. Chưa có grant cấp theo action trực tiếp ngoài quan hệ viewer/editor/owner; những permission khác cần được định nghĩa riêng.
6. Không xử lý field-level projection, obligation, purpose-of-use, owner transfer và workflow approval.
7. Graph membership thay đổi sau snapshot có thể khiến PERMIT cũ còn dùng trong cửa sổ freshness; phải đặt SLA và cơ chế đồng bộ cho revoke.
8. Nếu dữ liệu được truyền từ API public, TypeScript không bảo vệ runtime khỏi JSON giả; cần validate nguồn, chữ ký/kênh và tenant isolation.
9. Kiểm tra relation trả PERMIT không bảo đảm mutation diễn ra trước khi quyền thay đổi; cần xử lý **TOCTOU**.
10. Vòng lặp tìm membership minh họa có chi phí lớn. Graph có quy mô cao nên dùng hệ thống tra cứu index và giới hạn complexity/deadline.

### 9.5. PEP chỉ thực thi khi PERMIT đúng request

~~~typescript
async function updateProtectedDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  validatedPatch: { title: string },
  services: {
    loadResourceAndContext: (
      id: string, principal: VerifiedPrincipal
    ) => Promise<EvaluationInput>;
    updateAtVersion: (
      id: string, tenantId: string, version: number,
      patch: { title: string }
    ) => Promise<"committed" | "conflict">;
  }
): Promise<"committed" | "conflict" | "denied"> {
  const input = await services.loadResourceAndContext(documentId, principal);

  // Không tin action từ body; action được server xác định.
  input.action = "document.update";
  if (input.principal.id !== principal.id ||
      input.document.id !== documentId) {
    return "denied";
  }

  const decision = evaluateRelationshipAccess(input);
  if (decision !== "PERMIT") return "denied";

  // Ở production, updateAtVersion phải có cơ chế consistency cho cả
  // relation/grant thay đổi đồng thời, không chỉ document.version.
  return services.updateAtVersion(
    input.document.id,
    input.document.tenantId,
    input.document.version,
    validatedPatch
  );
}
~~~

**Hàm chỉ minh họa enforcement**. Caller phải bảo đảm loadResourceAndContext lấy resource, tenant, membership, graph và MFA bằng nguồn có thẩm quyền; **không** tạo input từ request body. Trong triển khai thật, action, principal và resource binding nên là dữ liệu bất biến đã được server tạo, không sửa trực tiếp object policy input như ví dụ ngắn ở trên.

Không nên triển khai **catch mọi lỗi -> return PERMIT**. Timeout graph service, lỗi truy vấn membership, snapshot không đầy đủ và quyết định INDETERMINATE phải **fail closed**.

## 10. Ví dụ PostgreSQL: phân quyền quan hệ qua group lồng nhau

Để thấy rõ cách quan hệ được truy vấn tại server, giả sử một ứng dụng lưu:

- **documents(id, tenant_id, folder_id, deleted_at)**.
- **tenant_memberships(tenant_id, user_id, active)**.
- **group_memberships(tenant_id, group_id, subject_type, subject_id, active, expires_at)**.
- **document_relations(tenant_id, document_id, relation, subject_type, subject_id, active, expires_at)**.
- **folder_relations(tenant_id, folder_id, relation, subject_type, subject_id, active, expires_at)**.

Những bảng relation chỉ cho phép subject type **user** hoặc **group** và relation **viewer/editor/owner/blocked**; group membership có thể tham chiếu group. Schema thật cần FK/check/index thích hợp để bảo vệ tenant và các loại quan hệ.

Query minh họa **document.read** trên một document và tenant được server xác minh:

~~~sql
-- $1 = verified_user_id từ session
-- $2 = verified_active_tenant_id
-- $3 = requested_document_id (client chọn, server vẫn kiểm tra)
WITH RECURSIVE member_groups(group_id) AS (
    SELECT gm.group_id
    FROM group_memberships AS gm
    WHERE gm.tenant_id = $2
      AND gm.subject_type = 'user'
      AND gm.subject_id = $1
      AND gm.active = TRUE
      AND (gm.expires_at IS NULL OR gm.expires_at > CURRENT_TIMESTAMP)

    UNION

    SELECT gm.group_id
    FROM group_memberships AS gm
    JOIN member_groups AS mg
      ON gm.subject_type = 'group'
     AND gm.subject_id = mg.group_id
    WHERE gm.tenant_id = $2
      AND gm.active = TRUE
      AND (gm.expires_at IS NULL OR gm.expires_at > CURRENT_TIMESTAMP)
),
authorized_subjects AS (
    SELECT 'user'::text AS subject_type, $1::text AS subject_id
    UNION ALL
    SELECT 'group'::text, group_id FROM member_groups
),
applicable_relations AS (
    SELECT dr.relation
    FROM document_relations AS dr
    JOIN authorized_subjects AS s
      ON s.subject_type = dr.subject_type
     AND s.subject_id = dr.subject_id
    WHERE dr.tenant_id = $2
      AND dr.document_id = $3
      AND dr.active = TRUE
      AND (dr.expires_at IS NULL OR dr.expires_at > CURRENT_TIMESTAMP)

    UNION ALL

    SELECT fr.relation
    FROM documents AS d
    JOIN folder_relations AS fr
      ON fr.tenant_id = d.tenant_id
     AND fr.folder_id = d.folder_id
    JOIN authorized_subjects AS s
      ON s.subject_type = fr.subject_type
     AND s.subject_id = fr.subject_id
    WHERE d.id = $3
      AND d.tenant_id = $2
      AND fr.active = TRUE
      AND (fr.expires_at IS NULL OR fr.expires_at > CURRENT_TIMESTAMP)
)
SELECT d.id
FROM documents AS d
WHERE d.id = $3
  AND d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.tenant_id = d.tenant_id
        AND m.user_id = $1
        AND m.active = TRUE
  )
  AND NOT EXISTS (
      SELECT 1
      FROM applicable_relations AS ar
      WHERE ar.relation = 'blocked'
  )
  AND EXISTS (
      SELECT 1
      FROM applicable_relations AS ar
      WHERE ar.relation IN ('viewer', 'editor', 'owner')
  );
~~~

Giải thích:

1. **member_groups** tính tập group user thuộc trực tiếp/gián tiếp. Recursive **UNION** loại phần tử trùng, giúp các cycle đơn giản không sinh vô hạn bản sao group ID; vẫn cần giới hạn tài nguyên truy vấn.
2. **authorized_subjects** gồm user trực tiếp và các group họ là thành viên.
3. **applicable_relations** gom quyền từ document và folder cha; mô hình giả định quyền viewer/editor/owner ở folder kế thừa quyền đọc xuống document.
4. **NOT EXISTS blocked** thực thi deny-overrides theo ví dụ.
5. **Tenant membership và d.tenant_id** bắt buộc. Relation của tenant khác không thể cấp quyền cho document hiện tại.
6. Nếu không tồn tại đường viewer/editor/owner, query không trả row => **không có bằng chứng PERMIT**.

**Giới hạn:** Đây chỉ là truy vấn học tập cho document.read. Nó không xử lý role group lồng theo chính sách tùy biến, resource hierarchy nhiều tầng, permission theo action khác, ABAC classification/MFA, legal hold, trạng thái user disabled, expiration của tenant membership, delegation, cross-tenant sharing hợp lệ, hoặc các rule deny khác. Không nên dùng trực tiếp thay authorization engine production.

Cần **statement timeout, giới hạn complexity**, index theo tenant/object/relation/subject, schema validation, và kiểm tra tách biệt xem query trả về row có nhất quán với trạng thái grant hiện hành theo SLA hay không. Truy vấn này không thay thế transaction hoặc bảo đảm mạnh khi cập nhật đồng thời.

### 10.1. Không cho client điều khiển relation query

Sai:

~~~typescript
// SAI: client có thể tự chọn subject/relation và bỏ tenant filter.
const allow = await graph.hasRelation({
  userId: request.body.userId,
  objectId: request.body.objectId,
  relation: request.body.relation
});
~~~

Nguyên tắc đúng:

~~~typescript
const allow = await authorization.check({
  principalId: verifiedSession.userId,
  action: "document.read",
  resourceId: verifiedDocument.id,
  tenantId: verifiedDocument.tenantId,
  context: trustedServerContext
});
~~~

Đây là **pseudocode contract**. Việc đưa tham số theo đúng tên không đủ nếu **verifiedSession**, **verifiedDocument**, **authorization service** vẫn nhận dữ liệu giả mạo; cần kiểm chứng đúng nguồn, kết quả và ranh giới tin cậy.

### 10.2. Relation store và resource store khác database

Một hệ thống có thể lưu relationship graph trong dịch vụ khác database chứa document. Khi đó không có transaction SQL duy nhất cho cả hai. Phải định nghĩa:

- Nguồn nào là authority về parent, owner, tenant.
- Khi tạo hoặc xóa resource, thứ tự cập nhật graph và data store.
- Khi mất quyền share hoặc document bị chuyển folder, request trong khoảng propagation được xử lý thế nào.
- Có **consistency token, graph revision, authz epoch** hoặc kiểm tra online đáp ứng nhu cầu hay không.
- Khi một bước thất bại, hoạt động nào phải fail closed và phần nào cần retry/reconciliation.

Không thể suy **truy vấn graph trả ALLOW ở một snapshot** có nghĩa resource store vẫn ở trạng thái tương ứng ngay lúc mutation commit.

## 11. Các thao tác thay đổi quan hệ cần workflow bảo vệ

Không phải mọi relationship write đều giống nhau:

| Thay đổi | Rủi ro | Permission/workflow cần xét |
| --- | --- | --- |
| Thêm viewer vào document | Mở quyền đọc tài liệu | document.share và giới hạn chủ thể nhận |
| Thêm editor | Mở quyền sửa | Quyền share editor có thể khác share viewer |
| Chuyển viewer thành owner | Leo thang quyền quản trị/chia sẻ | Ownership transfer riêng, phê duyệt nếu cần |
| Thêm user vào group | User nhận quyền gián tiếp của group | group.member.manage và scope nhóm |
| Gán group làm member group khác | Mở quyền theo nhiều cấp | Kiểm tra cycle, tenant, phạm vi ảnh hưởng |
| Thay parent folder/project | Có thể chuyển quyền kế thừa | Move/reparent quyền ở nguồn lẫn đích |
| Thêm relation blocked | Ngăn truy cập dù có ALLOW | Policy/ACL manage, audit tác động |
| Xóa relation blocked | Có thể tái mở ALLOW tồn tại | Hành động mở quyền cần kiểm soát |
| Thu hồi group membership | Mất quyền gián tiếp | Revoke + re-evaluate nhiều object liên quan |
| Tách user khỏi tenant | Cần ngăn truy cập qua đường cũ | Membership/revoke/delegation/credential phối hợp |

**Không được coi việc xóa DENY là hành động ít nhạy cảm hơn thêm ALLOW.** Trong deny-overrides, xóa blocked có thể làm các ALLOW cũ hoạt động trở lại.

### 11.1. An toàn khi thêm một cạnh

Một chuỗi xử lý tốt:

~~~text
REQUEST add document:doc-81#editor@user:usr-binh
  -> Authenticate actor
  -> Resolve doc-81 + tenant thật
  -> Check actor được phép grant editor ở scope này
  -> Check subject được phép nhận trong đúng tenant
  -> Validate relation type và graph invariants
  -> Commit tuple + audit/outbox theo transaction có thể dùng
  -> Propagate invalidation / update graph snapshot
  -> Report committed, propagating hoặc verified theo trạng thái thật
~~~

**Không chuyển tên relation do client gửi thành SQL/graph expression tùy ý**. Dùng enum/allowlist và policy riêng để xác định cấp nào được quản trị relation nào.

### 11.2. Eventual consistency và quyền bị thu hồi

Khi một user bị gỡ khỏi group, quyền tại PDP có thể vẫn còn nếu cache snapshot cũ. Cần theo dõi:

- **Revocation commit time:** nguồn quan hệ đã thay đổi khi nào?
- **Propagation lag:** các PDP/PEP/cache đã nhận thay đổi chưa?
- **Time to enforce:** request mới có còn nhận PERMIT qua đường quan hệ cũ không?
- **Alternative grants:** quyền hiệu lực có còn qua relation khác không?

Không tuyên bố **revoke hoàn tất về quyền hiệu lực** chỉ vì đã xóa một tuple. Phải xét cả các đường quan hệ còn tồn tại và cơ chế cache/version.

## 12. Cache và tính mới của quyết định relationship

Ví dụ cache sai:

~~~text
cache["doc-81"] = PERMIT
cache["document.read"] = true
~~~

Hai key này không phân biệt **user, tenant, action, relationship revision hoặc context**. Có thể dẫn tới user B thừa hưởng quyền từ quyết định của user A.

Các trường cần cân nhắc:

~~~text
principalId, effectivePrincipalId, action,
resourceType, resourceId, tenantId,
graphRevision, policyVersion, resourceVersion,
membershipVersion, relevantABACContext,
delegationScope, authzEpoch
~~~

Không phải mọi hệ thống đều lưu tất cả trường vào key; có thể thực hiện invalidation/revalidation thay thế. Nhưng **mọi thuộc tính ảnh hưởng tới quyết định** đều cần được bảo vệ trước tái sử dụng cache.

### 12.1. Group changes có phạm vi tác động lớn

Khi group finance bị thay đổi membership, có thể ảnh hưởng hàng nghìn document. Chỉ invalidate cache cho một document hoặc một user không đủ nếu quan hệ group có nhiều người nhận quyền.

Cần dependency tracking hoặc version epoch tương ứng với group/tenant hoặc một lớp authorization service có thể đảm bảo độ mới. Nếu graph quá phức tạp để xác định chính xác tất cả cache key, có thể phải chọn **TTL ngắn hơn hoặc recheck online** cho action nhạy cảm.

### 12.2. Quyết định PERMIT không phải bearer capability vô hạn

Một kết quả PERMIT ở lúc t0 chỉ hợp lệ cho request/scope và các điều kiện đã đánh giá, trong cửa sổ nhất quán đã cam kết. Nó không được dùng lại để:

- cập nhật resource khác;
- tải file qua đường khác;
- đổi relation;
- thực thi job nhiều giờ sau mà không kiểm tra quyền/ủy quyền;
- dùng ở tenant khác;
- vượt một rule ABAC mới như legal hold hay classification.

**Token xác thực hợp lệ** cũng không chứng minh group membership và grant bên dưới vẫn còn. Với thu hồi nhạy cảm, cần giải pháp cập nhật quyền hiện hành.

## 13. TOCTOU: Quan hệ thay đổi khi hành động đang chạy

Một race điển hình:

1. Request PATCH doc-81 kiểm tra user An đang thuộc group finance.
2. PDP dựa vào graph revision v45 trả PERMIT.
3. Admin xóa An khỏi group; graph revision chuyển v46.
4. Request dùng PERMIT v45 và vẫn ghi doc-81 sau khi revoke.

Đó là **time-of-check to time-of-use (TOCTOU)**. Điều kiện **document.version** tại DB chỉ giúp phát hiện resource đã đổi; không nhất thiết phát hiện graph membership đổi ở hệ thống khác.

Các mức bảo đảm cần phân biệt:

| Cam kết | Cần gì | Hạn chế |
| --- | --- | --- |
| Quyền mới được áp dụng trong một khoảng tối đa | TTL, event invalidation, revalidation, giám sát lag | Có cửa sổ stale PERMIT |
| Request bắt đầu sau khi revoke commit phải DENY | Kiểm tra revision mới/online graph ở đầu request | Cần đồng bộ graph/PEP |
| Mutation commit sau revoke phải DENY | Phối hợp transaction, locking, authz epoch/check ở commit | Khó hơn khi graph và DB ở hai dịch vụ |
| Job chạy sau revoke không được tiếp tục | Đánh giá lại quyền lúc chạy hoặc delegation có revoke rõ | Không tự suy từ enqueue PERMIT |

**Gọi PDP thêm một lần không bảo đảm không còn race** nếu revoke vẫn có thể xảy ra giữa lần kiểm tra cuối và commit. Hệ thống phải chọn mô hình nhất quán phù hợp với hành động và phát biểu đúng cam kết.

Khi cần độ nhất quán cao, có thể phải dùng cùng transaction domain cho quyền và dữ liệu hoặc một giao thức phối hợp có thể kiểm chứng. Nếu sản phẩm chỉ đảm bảo nhất quán cuối cùng, không được tuyên bố “thu hồi tức thì”.

## 14. Service principal, delegation và tác vụ bất đồng bộ

Trong môi trường backend, không phải request nào cũng đến trực tiếp từ trình duyệt người dùng. Một service có thể truy cập graph để chạy báo cáo, đồng bộ file hoặc gửi thông báo. Cần phân biệt:

- **Actor:** danh tính service thực thi, ví dụ **svc-export-worker**.
- **Effective principal:** user mà service được phép hành động thay, ví dụ **usr-an**.
- **Delegated scope:** action, resource/tenant, thời hạn và điều kiện được ủy quyền.
- **Relationship evidence:** nhóm, owner, ACL và grant thuộc user hoặc workload mà policy yêu cầu.

Một worker có quyền kỹ thuật đọc nhiều tài liệu để thực hiện công việc hệ thống **không được dùng quyền đó để thực hiện yêu cầu export cho user không có quyền**. Đây là nguy cơ **confused deputy**.

Ví dụ:

~~~text
job-901:
  actor = service:svc-export-worker
  effectiveUser = user:usr-an
  requestedAction = document.export
  target = document:doc-81
  tenant = north
  submittedAt = t0
  executesAt = t1

Policy phải xác định:
  tại t1 cần kiểm tra quyền user hiện hành?
  hay job có delegated grant được chốt trước, với scope/expiry/revocation?
~~~

Nếu chính sách yêu cầu quyền **tại thời điểm thực thi**, user bị xóa khỏi group giữa t0 và t1 phải khiến worker **DENY**. Nếu tổ chức cho phép delegated grant được chốt lúc enqueue, phải có bằng chứng riêng về sự ủy quyền, thời hạn, khả năng revoke và giới hạn đúng object/action; không sử dụng một PERMIT cũ vô thời hạn.

### 14.1. Phân quyền trên batch và list

Một API bulk download nhận mảng nhiều document:

~~~json
{
  "documentIds": ["doc-81", "doc-82", "doc-s-99"]
}
~~~

Phải kiểm tra:

1. User/service có quyền gọi action **document.download** hoặc **document.export** không.
2. Mỗi document có tenant, project, parent và trạng thái thực nào.
3. Relationship graph tạo PERMIT cho từng document/action không.
4. ABAC/field-level và policy phân loại dữ liệu có chặn item nào không.
5. API xử lý toàn bộ batch **atomic** hay cho partial result theo hợp đồng, không âm thầm xuất item bị DENY.

**Không được kiểm tra doc-81 rồi coi cả mảng đã được cấp quyền.** Một PERMIT cho một object không áp dụng sang object khác.

### 14.2. Search và quyền discover

API search có thể dùng quan hệ group/folder/project để lọc ứng viên nhưng **phải bảo vệ từng kết quả**, kể cả title, snippet, count, facet và autocomplete nếu các trường này có thể tiết lộ dữ liệu.

Ví dụ:

~~~text
user -> member of group-finance
group-finance -> viewer folder-budget
folder-budget -> parent_of doc-81

Search result doc-81 có thể hiển thị nếu chính sách discover/read hợp lệ.
Search result doc-s-99 của tenant south phải bị chặn.
~~~

Graph có thể đủ cho **permission discover** nhưng chưa đủ cho **document.read** hoặc **document.export**. Không lấy dữ liệu raw từ index rồi chỉ ẩn nút **Open**, vì title/snippet có thể đã lộ.

Nếu search index dùng snapshot ACL đã cũ sau khi group membership bị thu hồi, phải dùng prefilter/reauthorization/version hoặc hạn chế chức năng như exact count/facets khi không bảo đảm độ mới.

### 14.3. Chia sẻ trực tiếp, signed URL và dữ liệu đã xuất

Relation **viewer@user** chỉ là một trong nhiều đường truy cập. Một pre-signed URL tải file hoặc bản CSV đã gửi có thể tiếp tục được sử dụng trong thời hạn của URL dù tuple đã revoked.

Khi thiết kế revoke, cần biết những capability ngoài graph: signed URL, session, download token, cache trình duyệt, webhook, email và dữ liệu đã được tải. **Thu hồi relationship không tự vô hiệu mọi capability đã cấp**; phải quản lý TTL, revocation và phạm vi cam kết tương ứng.

## 15. Audit, truy vết quan hệ và quyền riêng tư

Một quyết định dựa trên nhiều cạnh graph khó giải thích nếu chỉ ghi **allowed=true**. Audit có thể ghi **lý do và provenance** ở mức an toàn:

~~~json
{
  "requestId": "req-702",
  "actorPrincipalId": "usr-an",
  "action": "document.read",
  "resourceType": "document",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "policyVersion": "rebac-policy-v8",
  "graphRevision": "graph-rev-146",
  "authorizationDecision": "PERMIT",
  "decisionReason": "folder_viewer_via_group",
  "relationEvidence": {
    "groupReference": "group-finance",
    "folderReference": "folder-budget",
    "pathLength": 3
  },
  "enforcementOutcome": "allowed",
  "executionOutcome": "completed"
}
~~~

**Không nhất thiết lưu toàn bộ graph path** nếu nó chứa dữ liệu nhạy cảm về thành viên, tổ chức hoặc hồ sơ cá nhân. Ghi ID tham chiếu hoặc reason code phù hợp; chỉ người có quyền kiểm toán mới được xem chi tiết provenance. Với một số use case, có thể cần bằng chứng đầy đủ trong kho audit riêng có bảo vệ mạnh hơn.

Audit cho hành động quản lý quan hệ cần thêm:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| **actorPrincipalId** | usr-admin | Người tạo/xóa relation |
| **targetSubject** | user:usr-binh | Người/nhóm nhận hoặc mất quan hệ |
| **object/relation** | document:doc-81#editor | Quyền được thay đổi |
| **tenantId** | north | Scope đáng tin |
| **operation** | relation.add / relation.revoke | Thao tác |
| **authorizationDecision** | PERMIT | Actor có quyền quản lý relation không |
| **graphRevision** | v146 → v147 | Theo dõi phiên bản graph |
| **changeOutcome** | committed/pending/conflict | Phân biệt được duyệt và đã ghi |
| **propagationStatus** | pending/acknowledged | Tình trạng đồng bộ |
| **reason/approvalReference** | project_handover | Bằng chứng nghiệp vụ khi cần |

**PERMIT cho hành động relation.add không có nghĩa tuple đã commit.** Phải tách quyết định quyền, kết quả database và tình trạng lan truyền qua cache/PDP.

### 15.1. Metrics và cảnh báo

| Metric hoặc tín hiệu | Ý nghĩa |
| --- | --- |
| **rebac_checks_total** theo action/decision | Số lần đánh giá quan hệ |
| **rebac_indeterminate_total** | Graph/PIP lỗi, truy vấn quá giới hạn hoặc snapshot thiếu |
| **rebac_traversal_depth** | Độ phức tạp đường quan hệ; giúp phát hiện graph bất thường |
| **rebac_pdp_latency_ms** | Độ trễ quyết định |
| **rebac_cache_stale_total** | Quyết định dùng revision cũ hoặc không thể xác minh |
| **relationship_grants_total** | Số quan hệ quyền mới tạo theo loại relation |
| **relationship_revocations_total** | Số lần thu hồi quan hệ |
| **rebac_cross_tenant_denied_total** | Request bị chặn vì quan hệ/tenant không hợp lệ |
| **rebac_enforcement_mismatch_total** | PDP DENY nhưng side effect vẫn xảy ra |
| **graph_propagation_lag_seconds** | Độ trễ từ commit tới các điểm thực thi |
| **sensitive_relation_changes_total** | Owner transfer, thêm group admin, bỏ blocked |

Không đưa **userId/groupId/documentId** không giới hạn thành label metrics nếu gây cardinality quá cao; chi tiết đó nên ở audit/log có quyền kiểm soát.

Cảnh báo cần đặc biệt lưu ý:

- User tự thêm mình vào group quản trị rồi ngay lập tức dùng quyền nhạy cảm.
- Một group bị gán vào group có phạm vi rộng hơn dự kiến.
- Document được reparent vào folder mà actor có quyền, tạo đường đọc mới.
- Grant đã revoked nhưng PERMIT vẫn xuất hiện qua snapshot cũ hoặc một đường quan hệ khác.
- Một service principal liên tục kiểm tra hoặc tải object ngoài delegated scope.
- Nhiều lần tra graph thất bại do quá chiều sâu hoặc cycle.
- Sự kiện **DENY** nhưng database ghi action thành công: có khả năng PEP bypass.

**Alert là tín hiệu điều tra, chưa phải kết luận tấn công**. Phải xem resource metadata, group membership, policy revision và các đường grant hiệu lực khác trước khi khẳng định vượt quyền.

## 16. Kiểm thử relationship server-side

Để thực hành, thiết lập:

- Tenant **north** và **south**.
- User **usr-an**, **usr-binh**, **usr-chi** và service **svc-export**.
- Group **finance** thuộc north và group **legal** thuộc south.
- Group **finance** là thành viên của group **department** ở north.
- Folder **budget** thuộc north; doc-81 nằm trong folder budget.
- Document doc-82 thuộc project khác ở north; doc-s-99 thuộc south.
- An là member của finance; finance có viewer trên folder budget.
- Bình có editor trực tiếp trên doc-81.
- Chi không có grant trên doc-81.
- Một relation blocked được thêm riêng cho một user/group để kiểm tra deny-overrides.

Ma trận kiểm thử:

| Tình huống | Kỳ vọng |
| --- | --- |
| An đọc doc-81 qua group finance và folder budget | Có thể PERMIT theo inheritance rule |
| An sửa doc-81 khi chỉ là viewer | Không PERMIT |
| Bình sửa doc-81 qua editor trực tiếp | Có thể PERMIT nếu điều kiện khác thỏa |
| Chi đọc doc-81 khi không có quan hệ phù hợp | NOT_APPLICABLE, PEP chặn |
| An thử đọc doc-s-99 thuộc south | DENY do tenant/scope không hợp lệ |
| Client sửa header tenantId thành south | Không mở quyền; tenant thật từ server |
| Client tự gửi isOwner=true | Không tạo PERMIT |
| Client tự gửi graph tuple viewer | Không coi tuple từ body là nguồn có thẩm quyền |
| Client đổi action read thành delete trong payload | Server vẫn xác định action từ endpoint nghiệp vụ |
| User có group finance và department lồng nhau | Kết quả theo đúng đường membership đã định |
| Graph có cycle finance ↔ department | Không lặp vô hạn; visited set/limit bảo vệ |
| Graph traversal vượt giới hạn | INDETERMINATE/fail closed, có metric |
| Quan hệ link/reference được thêm giữa document | Không tự mở quyền nếu policy không định nghĩa |
| Folder là parent của document nhưng không có rule kế thừa | Parent không tự cấp quyền |
| User có blocked và viewer trên cùng document | DENY theo policy deny-overrides |
| Blocked tại folder và ALLOW trực tiếp tại document | Kết quả theo policy ưu tiên đã định, ví dụ DENY |
| User owner folder cố delete document | Không tự có quyền delete nếu policy không kế thừa |
| User owner trực tiếp document với legal hold | DENY delete |
| Document restricted nhưng chưa MFA | DENY theo ABAC |
| Tenant membership bị vô hiệu | DENY dù relation viewer vẫn tồn tại |
| Account bị disabled | DENY dù group membership còn |
| Quan hệ hết hạn đúng thời điểm expiresAt | Không PERMIT sau ranh giới hết hạn |
| Group membership bị thu hồi nhưng cache chưa invalidate | Không dùng PERMIT cũ ngoài SLA revocation |
| User còn direct viewer sau khi bị gỡ khỏi group | Kiểm tra effective permission từ grant còn lại |
| Client cố thêm chính mình thành document owner | API share kiểm tra quyền relation.manage, không tự grant |
| Editor chia sẻ owner cho người khác dù không có quyền | DENY |
| Admin north quản lý relationship của tài liệu south | DENY |
| Xóa blocked làm ALLOW cũ có hiệu lực trở lại | Coi là thay đổi mở quyền, cần authorization/audit |
| Thêm group thành member group khác tạo cycle | Validation ngăn hoặc checker an toàn theo policy |
| Reparent document sang folder khác | Tính lại scope/ACL và kiểm tra quyền ở nguồn/đích |
| Graph snapshot không đầy đủ | INDETERMINATE, không suy PERMIT |
| Relationship PDP timeout | PEP fail closed |
| PDP PERMIT doc-81 được tái dùng cho doc-82 | Bị chặn, decision phải ràng buộc resource |
| PDP PERMIT read bị dùng cho update | Bị chặn, action phải khớp |
| Bulk request có doc-81 và doc-s-99 | Không xử lý doc-s-99, theo policy batch |
| Search trả snippet của doc-s-99 | Bị chặn theo discover/read và tenant |
| Worker dùng service grant để export thay user đã mất quyền | Không vượt delegated scope/ủy quyền tại thời điểm chạy |
| Signed URL tiếp tục hoạt động sau revoke | Kiểm tra TTL/revocation theo hợp đồng capability |
| Graph revision đổi giữa check và mutation | Xử lý TOCTOU theo SLA/transaction/version được xác định |
| Audit thiếu principal, tenant, relation provenance | Test phát hiện thiếu bằng chứng điều tra |
| UI ẩn nút Share nhưng API vẫn cho relation.add | Integration test phải phát hiện lỗ hổng server-side |

**Không chỉ kiểm thử hàm evaluateRelationshipAccess riêng lẻ.** Hãy kiểm tra API thực, quyền truy cập DB, GraphQL, search, export, file storage, webhook và background job nếu chúng được dùng trong sản phẩm.

### 16.1. Negative tests và invariant về tenant

Một bất biến cần giữ:

~~~text
Mỗi cạnh được dùng làm bằng chứng cho PERMIT:
  phải hợp lệ theo relationship schema,
  phải được lấy từ nguồn có thẩm quyền,
  phải còn active tại thời điểm policy yêu cầu,
  phải nằm trong scope/tenant được phép,
  phải kết hợp đúng action và resource,
  và không bị DENY có hiệu lực phủ quyết.
~~~

Trong kiểm thử sinh dữ liệu, có thể cố ý tạo **ID trùng giữa tenant**, graph cycle, parent relation trỏ sang tenant khác, permission hết hạn, hai đường ALLOW song song và dữ liệu PIP bị lỗi. Engine phải không tạo PERMIT từ cạnh sai hoặc dữ liệu unknown.

### 16.2. Thử điều kiện bất đồng bộ

Ví dụ job export được queue trước revoke:

~~~text
t0  usr-an có quan hệ viewer qua finance
t1  API nhận yêu cầu, job được queue
t2  admin revoke membership của usr-an
t3  worker bắt đầu export
~~~

Nếu chính sách yêu cầu permission tại t3, worker phải **kiểm tra lại** và DENY khi không còn đường ALLOW khác. Nếu dùng delegated authorization đã chốt tại t1, cần kiểm tra bằng chứng ủy quyền còn hạn, đúng action/resource và không bị revoke theo policy tương ứng.

## 17. Bài tập tình huống: thành viên nhóm đọc tài liệu sai tenant

**Bối cảnh:** Một nền tảng tài liệu có hai tenant **atlas** và **nova**.

- User An có membership atlas và thuộc group **finance** của atlas.
- Group finance là viewer tại folder **budget** thuộc atlas.
- Document **budget-2026** thuộc folder budget.
- Document **acquisition-secret** thuộc tenant nova, có tên ID mà client có thể đoán.
- User Bình là editor trực tiếp của budget-2026, không có quyền thay owner.
- User Chi được chia sẻ document budget-2026 dưới relation viewer.
- Folder budget và một group con được phép kế thừa viewer theo policy.
- API **GET /documents/{id}** sử dụng thông tin tenantId và parentId do frontend truyền.
- API **POST /relationships** cho user gửi relation và subject mà chưa kiểm tra relation.manage.
- Một PDP cache PERMIT theo documentId, không gắn principal/tenant/action.
- Job export được queue trước khi An bị gỡ khỏi group finance.

**Câu hỏi:**

1. An có thể đọc budget-2026 theo những quan hệ nào? Điều kiện nào còn phải kiểm tra?
2. An có thể đọc acquisition-secret của nova chỉ vì client gửi tenantId=atlas không?
3. Vì sao **parentId** từ frontend không phải chứng cứ cho phép kế thừa?
4. Nếu Bình có editor, Bình có tự cấp mình owner bằng API relationship không?
5. Chi được cấp viewer trực tiếp có quyền delete budget-2026 không?
6. Nếu An bị gỡ khỏi group finance, kết quả quyền đọc có chắc trở thành DENY ngay không?
7. Cache chỉ theo documentId tạo ra lỗ hổng gì?
8. Nếu graph có vòng lặp group A → B → A, checker cần làm gì?
9. Khi user chuyển tài liệu sang folder khác, permission nào cần kiểm tra và những quyền nào phải tính lại?
10. Job export chạy sau revoke có thể dùng PERMIT lúc enqueue vô thời hạn không?
11. Nếu graph PIP timeout, API có nên tin isOwner từ body để tiếp tục không?
12. Một audit event cần những trường nào để tái dựng đường quan hệ đã cấp quyền?
13. Nếu PDP trả PERMIT nhưng mutation commit sau khi quan hệ bị revoke, vấn đề nhất quán nào xuất hiện?
14. Thử nghiệm nào chứng minh API relation.add không thể bị dùng để tự cấp quyền rộng?

**Gợi ý lời giải:**

1. Quan hệ **member finance → viewer folder budget → document trong folder** tạo một đường quyền đọc nếu policy cho kế thừa. Vẫn cần principal active, membership tenant, resource/parent thật và mọi ABAC/deny.
2. **Không.** Resource thật thuộc nova, tenant từ client không quyết định phạm vi; An không có grant ở nova.
3. Parent thuộc resource metadata có thẩm quyền; nếu tin client thì attacker có thể gắn tài liệu nhạy cảm vào folder mà mình được xem.
4. **Không.** Quyền editor nội dung không đồng nghĩa **relationship.manage/ownership transfer**; phải có API riêng và policy.
5. **Không**, viewer chỉ cung cấp ứng viên ALLOW cho read theo relation mapping ví dụ.
6. **Không chắc** nếu An còn direct ACL viewer hoặc đường group/role khác. Ngoài ra cache/index có thể trễ; phải kiểm tra effective permission và SLA revoke.
7. PERMIT của user/tenant/action này có thể bị dùng cho người khác hoặc action khác; cần binding và invalidate/revalidate.
8. Theo dõi visited, giới hạn graph traversal; vượt giới hạn hoặc không thể đánh giá thì fail closed.
9. Kiểm tra **move/reparent** tại nguồn và đích, tenant, quyền kế thừa, ACL, cache, index và audit; không suy rằng quyền cũ vẫn hợp lệ.
10. **Không.** Cần chính sách về quyền lúc thực thi hoặc delegated grant chốt trước có scope/expiry/revocation rõ.
11. **Không.** Dữ liệu PIP không xác minh được là tình trạng unknown/INDETERMINATE, PEP phải chặn.
12. Principal/actor, tenant thực, action, resource, policy version, graph revision, relation reason/provenance, decision, enforcement outcome, execution outcome, timestamp và requestId.
13. **TOCTOU**; cần transaction/version/authorization epoch hoặc giao thức phối hợp đạt cam kết nhất quán.
14. Thử user chỉ có read/editor tự cấp owner, vượt tenant, thêm vào group admin, xóa blocked và tạo cycle; mọi hành động trái quyền phải bị chặn ở server, không ghi tuple.

## 18. Checklist triển khai relationship server-side

- [ ] Chủ thể được xác thực bởi server; không tin userId, role hoặc relation tự khai trong body/header.
- [ ] Server/PIP tải **resource và tenant thật**, parent/owner và trạng thái từ nguồn có thẩm quyền.
- [ ] Relationship schema quy định rõ object type, relation type, subject type và tenant scope.
- [ ] Ánh xạ **relation → action** và quy tắc kế thừa được viết, review và kiểm thử.
- [ ] Không coi mọi đường graph đều có nghĩa cấp quyền.
- [ ] Kiểm tra group lồng, group membership, direct ACL và nguồn grant khác theo policy.
- [ ] Có cycle detection, giới hạn số cạnh/nút, depth, deadline và chi phí truy vấn.
- [ ] Dữ liệu graph thiếu, lỗi hoặc snapshot quá hạn không được tạo PERMIT.
- [ ] Mọi quyết định phải ràng buộc **principal, action, resource, context, tenant, policy/revision**.
- [ ] DENY/ABAC bắt buộc được áp dụng ngay cả khi tìm được đường ALLOW.
- [ ] PEP thực thi ở server, không dựa vào UI hoặc kết quả client tự kiểm tra.
- [ ] API share, membership, reparent, owner transfer và revoke đều được phân quyền riêng.
- [ ] Thu hồi tuple được đối chiếu với các đường quyền hiệu lực khác và cache/graph freshness.
- [ ] Mutation xử lý TOCTOU, resource version, graph revision và consistency theo yêu cầu.
- [ ] List/search/bulk/export/download/job thực thi quyền trên từng object/action cần bảo vệ.
- [ ] Service principal phải có delegated scope khi làm việc thay user; chống confused deputy.
- [ ] Audit relation changes, authorization decisions và execution outcomes có quyền truy cập phù hợp.
- [ ] Test cross-tenant, BOLA/IDOR, cycle, stale graph, explicit deny, cache, revoke và API bypass.

## Ghi nhớ

**Kiểm tra relationship server-side là việc chứng minh một principal có đường quan hệ được chính sách cho phép tới đúng resource, với action và context hiện hành, rồi thực thi kết quả tại PEP của server.** Relationship tuple, group membership, parent hierarchy và direct sharing chỉ là **nguồn dữ liệu cho quyết định**, không phải đặc quyền tự do. Server phải xác minh **tenant, resource, chủ thể, loại quan hệ, quyền quản lý graph, policy version và độ mới của dữ liệu**, kết hợp RBAC/ABAC, ACL, DENY và kiểm thử BOLA/IDOR. **Không có PERMIT đáng tin hoặc không thể xác minh graph thì deny by default/fail closed**. Cần đặc biệt kiểm soát việc tạo/thu hồi quan hệ, cache, vòng lặp, TOCTOU và tác vụ bất đồng bộ để một đường quan hệ hợp lệ ở thời điểm này không trở thành lỗ hổng ở thời điểm khác.




