# Role là gì trong RBAC?

Một phần mềm quản lý tài liệu có ba nhóm nhu cầu: nhân viên xem tài liệu, biên tập viên cập nhật tài liệu và người phụ trách phê duyệt tài liệu. Nếu quản trị viên gán trực tiếp từng permission cho từng nhân viên, số lượng liên kết quyền sẽ tăng rất nhanh, khó kiểm toán và dễ cấp thừa. Thay vào đó, ứng dụng định nghĩa các **role** như **Viewer**, **Editor**, **Approver**, cấu hình permission cho mỗi role, rồi gán role phù hợp cho người dùng.

Đó là ý tưởng cốt lõi của **Role-Based Access Control (RBAC)**. Tuy nhiên, role Editor ở tenant T-ALPHA không đương nhiên cho phép sửa tài liệu của tenant T-BETA. Ngay cả trong cùng tenant, tài liệu đã khóa hoặc người dùng không có quan hệ với tài liệu cũng có thể bị từ chối. **Role là một đầu vào của quyết định phân quyền**, không phải giấy thông hành cho mọi tài nguyên.

Bài thuộc chương **RBAC nền tảng** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết nối role với mô hình **subject – action – resource – context**; phân biệt xác thực với cấp quyền; ứng dụng RBAC cùng ABAC, quyền trên đối tượng và tenant; thực thi ở server; và quản lý, kiểm toán, kiểm thử quyền.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa role và phân biệt nó với user, principal, permission, action, group, job title và tenant membership.
2. Giải thích mối quan hệ user–role và role–permission, gồm trường hợp một user có nhiều role.
3. Phân biệt **role definition**, **role assignment**, **scope** và **active role trong session**.
4. Giải thích quyền ứng viên (candidate permissions), role hierarchy và các ràng buộc separation of duties.
5. Thiết kế role theo least privilege và tránh lỗi role explosion.
6. Xây dựng kiểm tra role/permission trên backend, có xác minh tenant, resource và trạng thái.
7. Xác định khi nào phải dùng thêm ABAC hoặc quan hệ đối tượng thay vì chỉ RBAC.
8. Thiết kế cơ chế cấp, thu hồi, audit và kiểm thử role, đặc biệt chống leo thang quyền và truy cập chéo tenant.

## 2. Định nghĩa Role

**Role (vai trò)** là một tập hợp permission được đặt tên để biểu diễn **trách nhiệm hoặc chức năng** trong hệ thống. Một principal có thể được gán một hoặc nhiều role; mỗi role được định nghĩa bởi những thao tác nó cho phép, thường trong một phạm vi cụ thể.

Ví dụ:

| Role | Permission | Chức năng |
|---|---|---|
| **DocumentViewer** | document:list, document:read | Xem danh sách và tài liệu được phép |
| **DocumentEditor** | document:list, document:read, document:update | Đọc và sửa tài liệu hợp lệ |
| **DocumentApprover** | document:read, document:approve | Xem và duyệt tài liệu đủ điều kiện |
| **TenantRoleManager** | role:list:tenant, role:assign:tenant, role:revoke:tenant | Quản lý assignment trong tenant được phép |

Tên role chỉ là **ký hiệu nghiệp vụ**. Role có giá trị bảo mật khi hệ thống gắn nó với permission cụ thể, gán cho principal đúng thẩm quyền và thực thi các điều kiện ở server. Không vì một role tên **Admin** mà mặc nhiên cấp quyền truy cập mọi tenant.

### 2.1. Ba câu hỏi độc lập

Để tránh nhầm lẫn, xét ba câu hỏi:

1. **Who?** Subject nào đang gọi? Ví dụ user U-17, xác thực bằng session/token.
2. **What?** Role của subject có permission nào? Ví dụ DocumentEditor có document:update.
3. **Where and under what conditions?** Role được gán ở tenant/project nào, document thuộc scope nào, trạng thái ra sao và có rule Deny áp dụng không?

Chỉ kết hợp đủ các dữ kiện này mới có thể cho quyết định trên tài nguyên cụ thể.

**Authentication khác authorization:** xác thực thành công giúp xác định principal tin cậy; nó không thay thế bước đánh giá quyền. Client có thể đăng nhập đúng nhưng vẫn nhận Deny khi yêu cầu hành động không thuộc vai trò.

## 3. Subject, role, permission và resource

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Subject/principal** | Ai gửi yêu cầu? | U-17 hoặc export-worker |
| **Role** | Người gọi mang trách nhiệm gì trong hệ thống? | DocumentEditor |
| **Permission** | Loại thao tác nào được cấp? | document:update |
| **Action** | Hành động hiện đang được yêu cầu? | update |
| **Resource** | Đối tượng nào chịu tác động? | Document D-101 |
| **Context/scope** | Ở tenant, project, trạng thái, thời điểm nào? | T-ALPHA, P-10, draft |
| **Policy decision** | Hành động cụ thể có được phép không? | Permit hoặc Deny |

Ví dụ U-17 có role DocumentEditor ở tenant T-ALPHA. Khi gọi PATCH /documents/D-101, hệ thống cần kiểm tra D-101 có thuộc tenant đó không, permission document:update có tồn tại và tài liệu có thỏa các điều kiện nghiệp vụ như status=draft hay không.

### 3.1. Role không phải Permission

Role là **tập hợp quyền**, còn permission là một đơn vị biểu đạt khả năng thực hiện action trên resource hoặc phạm vi được định nghĩa.

- Role **InvoiceApprover** có thể chứa invoice:read, invoice:list, invoice:approve.
- Permission **invoice:approve** không cho biết ai đang mang quyền đó.
- Gán role **InvoiceApprover** cho user U-17 ở T-ALPHA không tạo quyền approval ở T-BETA.

Người học thường nhầm “có role Approver” với “được duyệt hóa đơn I-500”. Hệ thống cần xét thêm trạng thái hóa đơn, tenant và nguyên tắc không tự duyệt nếu chính sách yêu cầu.

### 3.2. Role không phải Group hay chức danh nhân sự

Group là tập các thành viên, chẳng hạn **finance-team**. Một tổ chức có thể định nghĩa group finance-team được gán role InvoiceViewer, nhưng quan hệ group–role cần được quản trị rõ và có vòng đời thu hồi.

Chức danh như “trưởng phòng” không tự là Role. Hai trưởng phòng ở hai bộ phận có thể có quyền khác nhau, hoặc cùng một người có nhiều trách nhiệm trong hệ thống khác nhau.

### 3.3. Workload cũng có thể dùng Role

RBAC không chỉ dành cho người dùng. Một service account hoặc workload principal như **report-export-worker** có thể có role **ReportExporter**. Nhưng danh tính workload được xác thực vẫn phải kiểm tra job, tenant và tập dữ liệu được phép; không vì worker có role export mà chấp nhận mọi file hoặc resource ID do caller truyền vào.

## 4. Quan hệ User–Role–Permission

Ở RBAC cơ bản, thường có hai quan hệ:

- **UA (User Assignment)**: principal nào được gán role nào.
- **PA (Permission Assignment)**: role nào chứa permission nào.

Ví dụ U-17 và U-29 cùng có quyền document:read, nhưng chỉ U-17 có document:update:

~~~mermaid
flowchart LR
    U1["U-17: An"] -->|"assignment"| E["Role: DocumentEditor"]
    U2["U-29: Bình"] -->|"assignment"| V["Role: DocumentViewer"]
    E -->|"permission"| P1["document:read"]
    E -->|"permission"| P2["document:update"]
    E -->|"permission"| P3["document:list"]
    V -->|"permission"| P1
    V -->|"permission"| P3
    P2 --> X["PEP xác minh resource và scope"]
    X --> D["Permit hoặc Deny"]
~~~

Một user có thể có nhiều role; một role có thể được gán cho nhiều user; một permission có thể thuộc nhiều role.

Có thể biểu diễn **tập quyền ứng viên**:

\[
\operatorname{CandidatePermissions}(u)
= \bigcup_{r\in \operatorname{AssignedRoles}(u)}
\operatorname{Permissions}(r)
\]

Công thức trên chỉ mô tả phép hợp permission theo role, **chưa bao gồm phạm vi assignment, trạng thái hiệu lực, tenant, owner, thuộc tính tài nguyên hoặc explicit Deny**. Trong ứng dụng, chỉ xét các assignment phù hợp **context và resource hiện tại**.

### 4.1. Một user có nhiều role là chuyện bình thường

Ví dụ An vừa là **Viewer** ở project P-10 vừa là **Editor** ở project P-20. Khi truy cập P-10, An không được tự dùng quyền Editor của P-20. Việc hợp quyền chỉ diễn ra giữa những role **hợp lệ và có scope bao phủ resource đang xét**.

### 4.2. Role không phải trực tiếp là quyết định cuối

Một permission thuộc role có thể tạo ra **Permit ứng viên**. Những ranh giới như khác tenant, tài liệu confidential, principal bị disabled hoặc hóa đơn không ở trạng thái pending vẫn có thể dẫn tới **Deny**. Hệ thống phải quy định cách kết hợp các rule chứ không bỏ qua chúng khi tìm thấy một permission.

## 5. Role Definition và Role Assignment

### 5.1. Role definition: Role chứa quyền gì?

Một định nghĩa mẫu:

~~~yaml
roles:
  DocumentViewer:
    permissions:
      - document:list
      - document:read
  DocumentEditor:
    permissions:
      - document:list
      - document:read
      - document:update
  DocumentApprover:
    permissions:
      - document:read
      - document:approve
~~~

Đây là cấu hình **minh họa**, không phải cú pháp của mọi policy engine.

Role definition thường có **roleId**, mã role ổn định, mô tả, nhóm sở hữu, tập permission và version. Thay đổi định nghĩa Editor để thêm **document:export** có thể làm **mọi assignment Editor còn hiệu lực** nhận thêm khả năng export trong scope tương ứng. Vì vậy, thay role definition cần review, kiểm thử và audit như một thay đổi policy.

### 5.2. Role assignment: Ai được gán role ở đâu?

| Principal | Role | Scope | Trạng thái |
|---|---|---|---|
| An U-17 | DocumentEditor | tenant:T-ALPHA | active |
| An U-17 | DocumentViewer | project:P-90, tenant:T-BETA | active |
| Bình U-29 | DocumentViewer | tenant:T-ALPHA | active |
| Chi U-34 | DocumentApprover | tenant:T-BETA | revoked |

Role assignment cần chứa thông tin tối thiểu để xác định principal, role và **scope**. Có thể có **assignedBy**, **assignedAt**, **expiresAt**, **reason** và phiên bản/nguồn phê duyệt.

**Role definition khác role assignment**: cập nhật cấu trúc Editor có tác động đến nhiều người; gán Editor cho U-17 chỉ thay quyền của một principal trong phạm vi chỉ định.

### 5.3. Active session role

Trong một số hệ thống RBAC, user có thể được gán nhiều role nhưng chỉ **kích hoạt một tập con role trong session**. Role được kích hoạt phải là tập con của role đã được gán và còn hiệu lực; client không được tự đưa một tên role bất kỳ vào request rồi coi nó là role được cấp.

Session role hữu ích cho những quy trình cần tách trách nhiệm, ví dụ tài khoản được giao cả InvoiceCreator và InvoiceApprover nhưng không được đồng thời vận hành cả hai chức năng trong cùng giao dịch theo chính sách đã thiết kế.

## 6. Scope: Vai trò có hiệu lực trong phạm vi nào?

Đây là phần đặc biệt quan trọng trong hệ thống **multi-tenant**. Một role có thể được gán ở:

- **Global scope:** Toàn nền tảng; chỉ dùng khi chức năng thực sự cần.
- **Tenant scope:** Chỉ một tổ chức/khách hàng như T-ALPHA.
- **Project scope:** Chỉ một dự án như P-10 thuộc tenant cụ thể.
- **Resource scope:** Chỉ một đối tượng hoặc tập đối tượng; thường phù hợp dùng ACL/ReBAC hơn tạo quá nhiều role.
- **Environment scope:** Production, staging hoặc development, khi hệ thống quản trị cần tách quyền.

Ví dụ:

~~~text
Role definition:
  DocumentEditor -> document:read, document:update

Role assignment:
  principal = U-17
  role = DocumentEditor
  scope = tenant:T-ALPHA

Request:
  action = document:update
  resource = Document D-201
  resource.tenantId = T-BETA

Decision:
  DENY vì assignment không bao phủ tenant T-BETA
~~~

Role **TenantAdmin** của T-ALPHA không tự là **GlobalAdmin** hoặc TenantAdmin của T-BETA. ProjectEditor ở P-10 cũng không tự được chỉnh sửa toàn bộ tenant.

### 6.1. Phạm vi tenant và thuộc tính tài nguyên

Với document D-101 ở T-ALPHA, chỉ biết principal có Editor ở T-ALPHA vẫn chưa đủ nếu nghiệp vụ yêu cầu chủ tài liệu hoặc collaborator mới được sửa.

Cần xét:

1. Assignment Editor còn hiệu lực và áp dụng trong tenant của document?
2. Principal có membership tenant cần thiết?
3. Resource thuộc project nào, và role project có áp dụng không?
4. Document đang ở trạng thái cho phép sửa không?
5. Có rule từ chối tường minh theo dữ liệu nhạy cảm hoặc thời điểm không?

**Tenant ID và trạng thái resource phải lấy từ nguồn server đáng tin cậy**, không từ body/header do client tự đặt để mở rộng phạm vi role.

### 6.2. Phân biệt quyền toàn tenant và quyền trên từng đối tượng

| Role/Permission | Có thể làm | Vẫn phải kiểm tra |
|---|---|---|
| Viewer của tenant | Đọc tập dữ liệu theo chính sách read của tenant | Tenant đúng, object visibility và field được phép |
| Editor của project | Sửa tài liệu thuộc project được giao | Project membership, trạng thái và đối tượng |
| Approver của tenant | Duyệt hóa đơn thuộc tenant | Permission, status, creator và phân tách nhiệm vụ |
| RoleManager của tenant | Quản lý một tập role cho tenant | Target role được phép gán, người nhận và scope |
| GlobalSecurityAuditor | Kiểm toán theo phạm vi cấp riêng | Mục đích, dữ liệu nhạy cảm, audit và thời hạn |

Không nên dùng role name **Viewer** để ngầm hiểu “đọc được tất cả object”. Đặc tả phải nói rõ **tập object nào, những trường nào, phạm vi nào**.

## 7. Permission được đặt tên và quản trị ra sao?

Một permission tốt mô tả **hành động nghiệp vụ** và **resource** rõ ràng.

| Permission | Action | Resource |
|---|---|---|
| document:list | Liệt kê tài liệu | DocumentCollection |
| document:read | Xem nội dung | Document |
| document:update | Chỉnh sửa | Document |
| document:delete | Xóa | Document |
| document:share | Chia sẻ quyền | Document |
| invoice:approve | Duyệt | Invoice |
| invoice:export | Xuất hàng loạt | InvoiceCollection |
| role:assign:tenant | Gán role trong tenant | RoleAssignment |

**document:read không mặc nhiên cho phép document:export**, vì export có thể lấy nhiều object và nhiều cột hơn. Tương tự, quyền trên document không tự cấp quyền thay đổi role của người khác.

Một hệ thống có thể định nghĩa permission **document:read:own**, **document:read:project** và **document:read:tenant**. Các hậu tố thể hiện **ngữ nghĩa policy**, không tự động bảo vệ dữ liệu. Code phải kiểm tra resource.ownerId, projectId hoặc tenantId thực tế.

### 7.1. Permission là hành động, không phải URL đơn lẻ

REST endpoint, GraphQL mutation, consumer của queue hoặc worker nền có thể cùng thực hiện action **invoice:approve**. Mọi đường truy cập cần gắn đúng permission và kiểm tra tại nơi thực sự đọc/ghi tài nguyên. Đổi URL không được làm mất kiểm soát quyền.

## 8. Hierarchical RBAC: role kế thừa quyền

Một số hệ thống hỗ trợ **role hierarchy**:

~~~text
DocumentViewer
  -> document:list, document:read

DocumentEditor
  -> inherits DocumentViewer
  -> document:update

DocumentManager
  -> inherits DocumentEditor
  -> document:share
~~~

Role cấp trên được hưởng các permission hợp lệ của role cấp dưới theo quan hệ đã định. Việc này giảm lặp cấu hình nhưng cần kiểm tra:

- Không có chu kỳ trong đồ thị role.
- Quyền kế thừa **không tự mở rộng scope** từ project sang tenant hoặc global.
- Không vô tình kế thừa permission nhạy cảm như export, delete hoặc role:assign.
- Quyết định cuối vẫn phải xét explicit Deny, trạng thái resource và object-level authorization.
- Thay đổi permission ở role thấp có thể tác động tới tất cả role kế thừa; cần review phạm vi ảnh hưởng.

**Hierarchy không phải bắt buộc của mọi RBAC.** Với ứng dụng nhỏ, role độc lập có thể dễ kiểm soát hơn. Không thiết kế role SuperAdmin là tổ tiên mặc định của mọi role chỉ để thuận tiện phát triển.

## 9. Separation of Duties và giới hạn Role

RBAC hỗ trợ ý tưởng **separation of duties (SoD)**: tránh một cá nhân có thể tự thực hiện toàn bộ những bước cần kiểm soát độc lập.

Có hai mô hình thường gặp:

- **Static SoD:** Không cho gán đồng thời các role xung đột, chẳng hạn người cấp quyền production đồng thời là người duyệt quyền của chính mình.
- **Dynamic SoD:** Có thể mang nhiều role nhưng không thể kích hoạt cùng lúc hoặc không thể thực hiện các bước xung đột trong cùng quy trình.

Ví dụ người có role **InvoiceApprover** vẫn không được duyệt Invoice I-500 nếu họ chính là **creatorId** của invoice ấy.

~~~text
ALLOW invoice:approve
WHEN subject has invoice:approve in resource.tenantId
 AND resource.status == pending
 AND subject.userId != resource.createdBy
 AND no higher-priority Deny applies
ELSE DENY
~~~

Quy tắc này cần so sánh **subjectId với resource.createdBy**, không chỉ so tên role. Có thể viết bằng ABAC hoặc quyền theo đối tượng kết hợp RBAC.

## 10. RBAC khác ABAC và quyền theo quan hệ

RBAC phù hợp để mô hình hóa **chức năng tương đối ổn định**: Viewer, Editor, Reviewer, Operator. Nhưng có những điều kiện rất động:

| Điều kiện | Ví dụ | Cơ chế phù hợp |
|---|---|---|
| Vai trò chuyên môn | User là Editor | RBAC |
| Phạm vi tenant | User có role Editor tại T-ALPHA | Scoped RBAC và tenant authorization |
| Chủ tài liệu | D-101 thuộc U-17 | Object-level/ABAC |
| Thành viên project | U-17 được phân công P-10 | Relationship/ABAC |
| Trạng thái tài liệu | status=draft | ABAC |
| Mức phân loại | restricted và clearance | ABAC |
| Chia sẻ trực tiếp | D-101 được share cho U-29 | ACL/ReBAC |
| Cấm tự phê duyệt | creatorId trùng principalId | Object-level/SoD |

Đừng tạo role **EditorOfDocumentD101**, **EditorOfDocumentD102** cho mọi tài liệu. Đây là nguy cơ **role explosion**: số role tăng nhanh, khó audit, khó sửa policy và dễ cấp nhầm.

Thiết kế tốt thường dùng **Role để xác định tập hành động ứng viên**, rồi dùng **tenant, quan hệ và thuộc tính** để xác định tài nguyên cụ thể có thể thao tác.

## 11. Kiểm tra Role đúng cách tại backend

Một request cập nhật tài liệu nên có luồng:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as API/PEP
    participant RS as Role/Assignment store
    participant DB as Document store
    participant P as PDP/Policy

    C->>API: PATCH /documents/D-101
    API->>API: AuthN, tạo principal tin cậy
    API->>DB: Đọc metadata resource (tenant, owner, status)
    DB-->>API: Document metadata
    API->>RS: Truy vấn active assignments theo principal/scope
    RS-->>API: Role và permissions hợp lệ
    API->>P: Check subject, update, document, context
    P-->>API: Permit / Deny / Indeterminate
    alt Permit
        API->>DB: UPDATE có điều kiện tenant/status/version
        DB-->>API: Kết quả
        API-->>C: 200/204 hoặc status nghiệp vụ
    else Không có Permit
        API-->>C: 403/404 hoặc lỗi tạm thời phù hợp
    end
~~~

Giao diện có thể ẩn nút Edit khi user không có permission, nhưng **PEP ở server mới là điểm chặn thực sự**. Thao tác qua URL trực tiếp, công cụ HTTP, GraphQL hoặc worker vẫn phải áp dụng authorization.

### 11.1. Hai ví dụ sai dễ gặp

~~~ts
// SAI: Tin role do client gửi.
if (req.body.role === "DocumentEditor") {
  await documents.update(req.params.id, req.body);
}

// SAI: Role thật nhưng không kiểm tra tenant/resource.
if (req.principal.roles.includes("DocumentEditor")) {
  await documents.update(req.params.id, req.body);
}
~~~

Ví dụ đầu cho phép giả mạo role. Ví dụ thứ hai có thể sửa tài liệu thuộc tenant khác, đã approved hoặc không thuộc phạm vi của Editor.

## 12. TypeScript: permission theo role và scope tenant

Ví dụ sau giả định:

- Middleware **requireAuthentication** đã xác minh principal.
- **roleStore** đọc assignment từ dữ liệu đáng tin cậy, không lấy role từ body.
- **roleDefinitionStore** trả permission được kiểm duyệt.
- **documentShares** trả quan hệ edit thật theo document/tenant.
- Quy tắc nghiệp vụ yêu cầu tài liệu draft và user là owner hoặc collaborator có quyền edit.

~~~ts
type Principal = { id: string; enabled: boolean };

type Assignment = {
  principalId: string;
  tenantId: string;
  roleId: string;
  active: boolean;
  expiresAt?: Date;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
  version: number;
};

async function hasTenantPermission(
  principal: Principal,
  tenantId: string,
  permission: string
): Promise<boolean> {
  if (!principal.enabled) return false;

  const now = new Date();
  const assignments: Assignment[] =
    await roleStore.getAssignments(principal.id, tenantId);

  for (const a of assignments) {
    if (a.principalId !== principal.id || a.tenantId !== tenantId) {
      continue;
    }
    if (!a.active || (a.expiresAt && a.expiresAt <= now)) {
      continue;
    }

    const permissions: ReadonlySet<string> =
      await roleDefinitionStore.permissionsFor(a.roleId);

    if (permissions.has(permission)) return true;
  }
  return false;
}

async function mayUpdate(
  principal: Principal,
  document: DocumentMeta
): Promise<boolean> {
  if (document.status !== "draft") return false;
  if (!(await hasTenantPermission(
    principal, document.tenantId, "document:update"
  ))) return false;

  if (document.ownerId === principal.id) return true;

  return documentShares.hasEditRelationship({
    principalId: principal.id,
    documentId: document.id,
    tenantId: document.tenantId
  });
}

app.patch("/api/documents/:id", requireAuthentication,
  async (req, res) => {
    const principal = req.principal as Principal;

    // Không tin req.body.role, req.body.tenantId, req.body.ownerId.
    const document = await documents.findMetadataById(req.params.id);
    if (!document) return res.sendStatus(404);

    let allowed: boolean;
    try {
      allowed = await mayUpdate(principal, document);
    } catch {
      // Role store/PDP không sẵn sàng: không tự cấp quyền.
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (!allowed) return res.sendStatus(403);

    const updated = await documents.updateDraftIfVersionMatches({
      id: document.id,
      tenantId: document.tenantId,
      expectedVersion: document.version,
      patch: validateDocumentPatch(req.body)
    });

    if (!updated) return res.status(409).json({ code: "STATE_CHANGED" });
    return res.json({ id: document.id, status: "updated" });
  }
);
~~~

Đây là **mẫu minh họa**, không phải implementation production hoàn chỉnh. Cần xác minh **membership tenant** theo nguồn tin cậy; không để caller tùy ý chọn role/scope; đảm bảo role permission đang active theo version; có audit và kiểm soát trường sửa. Khi quyền, owner hoặc relationship có thể đổi giữa quyết định và cập nhật, cần thiết kế kiểm tra gần thời điểm ghi/transaction theo mức rủi ro. Kiểm tra **document.version** chỉ ngăn trạng thái document cũ, không tự kiểm soát việc thu hồi role.

### 12.1. Tại sao phải lấy document từ server?

Nếu caller gửi tenantId=T-ALPHA cho document D-201 thực sự thuộc T-BETA, việc tin body sẽ tạo quyền chéo tenant. Backend phải đọc tenantId từ bản ghi hoặc nguồn dữ liệu tin cậy. Có thể truy vấn tenant-scoped ngay từ đầu và trả **404** nhất quán để hạn chế dò ID.

## 13. Lưu role và assignment bằng SQL

Một mô hình dữ liệu quan hệ cơ bản có thể dùng các bảng:

- **roles** định nghĩa role.
- **permissions** định nghĩa permission.
- **role_permissions** gắn permission với role.
- **tenant_memberships** xác nhận principal thuộc tenant.
- **user_role_assignments** gắn user với role trong tenant.

Ví dụ PostgreSQL minh họa, chưa bao gồm project-level role hay tất cả trường audit:

~~~sql
CREATE TABLE roles (
  id bigint PRIMARY KEY,
  code text NOT NULL UNIQUE,
  description text NOT NULL
);

CREATE TABLE permissions (
  id bigint PRIMARY KEY,
  code text NOT NULL UNIQUE
);

CREATE TABLE role_permissions (
  role_id bigint NOT NULL REFERENCES roles(id),
  permission_id bigint NOT NULL REFERENCES permissions(id),
  PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_memberships (
  user_id uuid NOT NULL,
  tenant_id uuid NOT NULL,
  active boolean NOT NULL DEFAULT true,
  PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE user_role_assignments (
  user_id uuid NOT NULL,
  tenant_id uuid NOT NULL,
  role_id bigint NOT NULL REFERENCES roles(id),
  active boolean NOT NULL DEFAULT true,
  expires_at timestamptz,
  assigned_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, tenant_id, role_id),
  FOREIGN KEY (user_id, tenant_id)
    REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

Foreign key đảm bảo assignment tham chiếu membership **tồn tại**, nhưng không tự kiểm tra membership **active** hoặc người thực hiện assignment có quyền gán role. Đây là các điều kiện phải xử lý trong service/policy và transaction phù hợp.

### 13.1. Truy vấn permission trong tenant

~~~sql
-- Các tham số được server lấy từ principal đã xác thực và resource.
SELECT EXISTS (
  SELECT 1
  FROM user_role_assignments AS ura
  JOIN tenant_memberships AS tm
    ON tm.user_id = ura.user_id
   AND tm.tenant_id = ura.tenant_id
  JOIN role_permissions AS rp
    ON rp.role_id = ura.role_id
  JOIN permissions AS p
    ON p.id = rp.permission_id
  WHERE ura.user_id = :user_id
    AND ura.tenant_id = :tenant_id
    AND ura.active = true
    AND tm.active = true
    AND (ura.expires_at IS NULL OR ura.expires_at > now())
    AND p.code = :permission_code
) AS has_permission;
~~~

Truy vấn này trả lời “user có permission theo role trong tenant không?”, **chưa trả lời** họ có được sửa D-101 cụ thể hay không. Điều kiện owner, trạng thái, classification, project relationship và các Deny khác vẫn phải được đánh giá. Nếu dùng role hierarchy, cần mở rộng logic tính quyền kế thừa theo mô hình đã review.

### 13.2. Mô hình hóa scope chính xác

Nếu hệ thống còn role theo project, nên có bảng **project_role_assignments** hoặc schema typed scope có khóa đến project và tenant, thay vì một **scopeId** mơ hồ không biết thuộc loại object nào. Tránh JOIN thiếu tenant dẫn đến dùng assignment từ tổ chức khác.

Đặt mã role và permission ổn định; không dùng tên hiển thị làm định danh bảo mật. Đổi nhãn **“Biên tập viên”** không nên làm thay đổi quyền nếu roleId và policy chưa đổi.

## 14. Ai được quyền gán và sửa Role?

**Quản lý Role cũng là một hành động cần authorization.** Nếu API **POST /tenant/members/roles** chỉ xác thực user rồi cho truyền roleId tùy ý, người dùng có thể tự cấp quyền cao hơn.

Những câu hỏi bắt buộc:

1. Actor có permission **role:assign:tenant** tại tenant đích không?
2. Tenant này có thật là tenant của actor và assignment không?
3. Người nhận có membership hợp lệ không?
4. Role đích nằm trong **danh sách role actor được phép gán** không?
5. Có cấm actor tự cấp role cao hơn hoặc role xung đột không?
6. Role đặc quyền có cần approval độc lập, thời hạn và ghi audit không?
7. Việc thu hồi role có vô hiệu hóa cache/token theo mức rủi ro không?

**TenantAdmin T-ALPHA không được gán GlobalAdmin hoặc role T-BETA** nếu policy không cho phép. Một permission role:assign chung chung không nên được diễn giải là quyền quản lý mọi role.

### 14.1. Vòng đời cấp và thu hồi role

Một quy trình quản lý role an toàn có thể gồm:

- Xác định nhiệm vụ và scope trước khi cấp.
- Chọn role ít quyền nhất nhưng đủ công việc.
- Kiểm tra actor, role target, membership và SoD.
- Phê duyệt nếu role nhạy cảm.
- Tạo assignment có thời hạn phù hợp, ghi actor/reason.
- Thông báo và áp dụng hiệu lực trên hệ thống liên quan.
- Thu hồi khi người dùng đổi công việc, rời tenant hoặc hết hạn.
- Kiểm thử để cached Permit không vượt quá thời gian hiệu lực cho phép.

Thay đổi **role definition** và **role assignment** nên là hai loại sự kiện riêng, có audit riêng.

## 15. Least privilege và tránh Role Explosion

**Least privilege** nghĩa là role chỉ chứa các permission cần thiết để hoàn thành trách nhiệm, trên scope được phép. Một nhân viên xem báo cáo không cần role có thể xóa document, export dữ liệu toàn tenant hoặc gán GlobalAdmin.

| Nhiệm vụ | Role gợi ý | Quyền cần thiết | Quyền tránh cấp kèm |
|---|---|---|---|
| Xem task trong project | ProjectViewer | task:list, task:read | task:delete, role:assign |
| Cập nhật task được giao | TaskEditor | task:read, task:update | task:approve, project:delete |
| Duyệt invoice | InvoiceApprover | invoice:read, invoice:approve | policy:publish, user:manage |
| Gửi thông báo | NotificationWorker | notification:send | invoice:export, tenant:manage |
| Quản lý membership tenant | TenantMemberManager | member:list, member:invite | role:assign:global |

Một role chỉ có **một permission invoice:read:global** có thể nguy hiểm hơn role có năm permission nhưng chỉ trong một project rất nhỏ. Vì vậy, phải xét cả **scope** và rủi ro của từng permission, không đếm số permission một cách máy móc.

### 15.1. Role Explosion

Khi tạo role mới cho từng document, từng owner, từng trạng thái hoặc từng tổ hợp người dùng, số role bùng nổ và dễ sai:

- EditorD101, EditorD102, EditorD103,...
- ApproverPendingTenantA, ApproverPaidTenantA,...
- ViewerProjectAOwnerAn, ViewerProjectBOwnerBinh,...

Giải pháp thường là giữ role theo **trách nhiệm ổn định**, dùng ABAC/relationship để kiểm tra các thuộc tính động như owner, project membership, status hoặc sharing.

## 16. Cache, token và thu hồi role

Một access token có thể mang role claim nhưng:

- **Token hợp lệ** không đồng nghĩa role assignment còn hiệu lực.
- Role Editor không kèm tenant scope có thể gây diễn giải sai ở nhiều tenant.
- Một cached Permit có thể được tạo trước khi role bị thu hồi.
- Role definition đổi có thể ảnh hưởng nhiều user đồng thời.
- Một job đang chạy có thể cần kiểm tra lại quyền người khởi tạo theo chính sách hiệu lực.

Hệ thống nên quy định **thời gian tối đa để thu hồi permission có hiệu lực**. Các biện pháp có thể gồm token ngắn hạn, kiểm tra role trên server, version của permission/policy, invalidation cache và kiểm tra lại cho action nhạy cảm.

**Cache key của quyết định quyền** cần ràng buộc principal, action, resource, tenant, context và policy version khi thích hợp. Cache dựa trên URL đơn thuần có thể khiến quyền của user trước được dùng cho user sau.

### 16.1. Role store hoặc PDP unavailable

Nếu không lấy được assignment hoặc policy hiện hành, hệ thống **không được tự suy ra Permit**. PEP chặn hành động nhạy cảm, phân biệt Deny hợp lệ với lỗi không quyết định được và trả mã lỗi tạm thời phù hợp (ví dụ 503) theo hợp đồng API. Không biến sự cố hạ tầng thành quyền mở rộng.

## 17. Audit role và quyết định quyền

Audit nên có hai nhóm sự kiện:

| Nhóm | Dữ liệu cần ghi | Ý nghĩa |
|---|---|---|
| **Thay đổi assignment** | Actor, target, role, scope, thời điểm, reason, approval | Ai đã gán hoặc thu hồi role |
| **Thay đổi definition** | RoleId, permission diff, policyVersion, reviewer | Một role được bổ sung/loại permission nào |
| **Quyết định runtime** | Principal, action, resource, tenant, decision, policyVersion | Quyền có được thực thi theo chính sách không |

Ví dụ bản ghi khi từ chối sửa tài liệu khác tenant:

~~~json
{
  "principalId": "U-17",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-201",
  "tenantId": "T-BETA",
  "decision": "Deny",
  "reasonCode": "NO_ROLE_ASSIGNMENT_IN_SCOPE",
  "policyVersion": "v7",
  "requestId": "req-26c"
}
~~~

Không đưa chi tiết tài nguyên của tenant khác vào phản hồi công khai nếu có nguy cơ tiết lộ sự tồn tại. Audit nội bộ cần bảo vệ quyền đọc, thời gian lưu trữ và tính toàn vẹn; không ghi access token, password hoặc nội dung tài liệu không cần thiết.

## 18. Các lỗi RBAC thường gặp

### A. Tin Role do client tự gửi

Client gửi **role=TenantAdmin** hoặc header X-Role rồi API coi đó là quyền được cấp. Đây là lỗ hổng leo thang quyền. Role phải được lấy từ nguồn tin cậy đã gắn với principal được xác thực.

### B. Bỏ qua scope của role

Editor ở T-ALPHA sửa được document T-BETA vì backend chỉ kiểm tra tên role. Cần ràng buộc assignment với tenant/project thực tế của resource.

### C. Dùng quyền đọc làm quyền export

Role Viewer được phép gọi export toàn tenant dù chỉ được đọc vài document. Export có thể có permission và scope riêng; phải kiểm tra tập dữ liệu và các trường được xuất.

### D. Không bảo vệ API gán role

Một user thường có thể gán role Editor/Admin cho chính mình vì server không kiểm tra permission và target role. Đây là điểm leo thang đặc quyền trực tiếp.

### E. Chỉ ẩn nút trong UI

Ẩn nút Delete không chặn HTTP DELETE trực tiếp. Server phải chặn trước khi tạo tác dụng phụ.

### F. Role quá rộng

Một role Admin vô tình có quyền sửa policy, export dữ liệu mật, quản lý tenant khác. Tách trách nhiệm và cấp quyền theo scope.

### G. Bỏ qua owner, status và thuộc tính ABAC

Role Editor được phép sửa tài liệu approved hoặc tài liệu private của người khác trong cùng tenant dù policy cấm. Đánh giá action và resource thực tế, không chỉ permission.

### H. Kế thừa role không được kiểm soát

Một role project kế thừa quyền tenant/global hoặc role cấp cao vô tình thừa hưởng permission nhạy cảm. Cần kiểm thử hierarchy và scope.

### I. Thu hồi role nhưng cache còn Permit

Người dùng rời tenant hoặc bị vô hiệu hóa nhưng cached permission vẫn được chấp nhận. Thiết kế TTL/revocation và test hiệu lực.

### J. Trả 403 nhưng đã thay đổi dữ liệu

API thực thi UPDATE hoặc enqueue job trước bước kiểm tra quyền. Phải kiểm tra trước tác động, đồng thời bảo vệ các điều kiện quan trọng bằng transaction hoặc cập nhật có điều kiện.

## 19. Ma trận kiểm thử Role trong RBAC

Dữ liệu giả định:

- **An/U-17** là DocumentEditor ở T-ALPHA, không có Editor ở T-BETA.
- **Bình/U-29** là DocumentViewer ở T-ALPHA.
- **D-101:** tenant T-ALPHA, owner U-17, draft.
- **D-102:** tenant T-ALPHA, owner U-29, approved.
- **D-201:** tenant T-BETA, owner U-34, draft.
- Quy tắc minh họa: Editor chỉ sửa document draft trong đúng scope nếu là owner hoặc collaborator có quyền edit.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | User chưa xác thực gọi API update | Không thực thi, thường 401 |
| 2 | An sửa D-101 của mình | Permit nếu các điều kiện còn đúng |
| 3 | Bình chỉ có Viewer, sửa D-101 | Deny |
| 4 | An sửa D-201 thuộc T-BETA | Deny, không vượt scope |
| 5 | An đọc D-101 với permission read phù hợp | Permit theo chính sách đọc |
| 6 | An sửa D-102 đã approved | Deny theo trạng thái |
| 7 | An sửa D-102 draft nhưng không owner/collaborator | Deny theo object-level |
| 8 | An là collaborator edit trên D-102 draft | Có thể Permit nếu permission và scope hợp lệ |
| 9 | Editor assignment hết hạn | Deny |
| 10 | Editor assignment bị revoked | Deny theo quy tắc hiệu lực |
| 11 | Principal disabled nhưng role còn tồn tại | Deny |
| 12 | Client gửi role=Admin trong body | Không nâng quyền |
| 13 | Client đổi tenantId sang T-BETA | Không mở scope |
| 14 | An là Viewer T-BETA và Editor T-ALPHA | Không có Editor T-BETA |
| 15 | TenantAdmin T-ALPHA gán GlobalAdmin | Deny |
| 16 | TenantAdmin T-ALPHA gán role tại T-BETA | Deny |
| 17 | User tự cấp Editor không có role:assign | Deny, không tạo assignment |
| 18 | Gán role cho user chưa thuộc tenant | Chặn theo policy membership |
| 19 | Definition Editor bổ sung export | Kiểm tra tác động trên mọi assignment hiện hành |
| 20 | Viewer gọi document:delete | Deny |
| 21 | Role hierarchy kế thừa read/list | Tính đúng và không vượt scope |
| 22 | Hierarchy có chu kỳ hoặc kế thừa sai | Validation phát hiện |
| 23 | Session kích hoạt role chưa được gán | Không kích hoạt |
| 24 | Hai role xung đột theo SoD | Chặn theo chính sách |
| 25 | Approver tự duyệt invoice | Deny khi policy cấm |
| 26 | List/search/count trả document không có quyền đọc | Không lộ item hoặc metadata |
| 27 | Export worker nhận job sai tenant | Không xuất dữ liệu trái phép |
| 28 | Role store/PDP không sẵn sàng | Không fail open |
| 29 | Cached Permit sau khi role bị thu hồi | Cache không vượt thời hạn hiệu lực |
| 30 | API trả 403 nhưng database vẫn UPDATE | Test fail, không được side effect |
| 31 | Audit sau role assignment | Ghi actor, target, role, scope, approval nếu có |
| 32 | Audit sau Deny trên D-201 | Reason đúng, không lộ dữ liệu cho client |

**Một test hoàn chỉnh không chỉ so mã HTTP.** Cần kiểm tra response, dữ liệu trong database, job/queue, file export và audit. Với ca Deny hoặc không có Permit hợp lệ, thao tác nhạy cảm không được xảy ra.

### 19.1. Mẫu decision test ngắn

~~~text
principal  role/scope                  action           resource       expected
U-17       Editor / T-ALPHA            update document  D-101 draft    Permit
U-29       Viewer / T-ALPHA            update document  D-101 draft    Deny
U-17       Editor / T-ALPHA            update document  D-201 T-BETA   Deny
U-17       Editor / T-ALPHA            update document  D-102 approved Deny
U-17       Viewer / T-BETA             update document  D-201 draft    Deny
U-17       Editor expired / T-ALPHA    update document  D-101 draft    Deny
~~~

Các kết quả trên dựa trên **policy giả định của bài**, không phải hành vi mặc định của mọi hệ thống RBAC.

## 20. Bài tập tình huống

Một nền tảng SaaS định nghĩa:

- **Viewer:** document:list, document:read.
- **Editor:** kế thừa Viewer, thêm document:update.
- **TenantAdmin:** có quyền quản lý member và gán một số role trong tenant.
- **GlobalAdmin:** quản trị toàn nền tảng theo chính sách riêng.

U-17 được gán **TenantAdmin ở T-ALPHA** và **Viewer ở T-BETA**. API viết:

~~~ts
// SAI: Có TenantAdmin đâu đó thì được gán role bất kỳ.
if (req.principal.roles.includes("TenantAdmin")) {
  await assignRole(req.body.userId, req.body.roleId, req.body.tenantId);
}
~~~

**Câu hỏi:**

1. Chỉ ra tối thiểu năm rủi ro của đoạn mã.
2. Thiết kế các điều kiện cần trước khi gán role cho user khác.
3. U-17 có được sửa document thuộc T-BETA không? Vì sao?
4. Nếu thêm document:export cho Editor, những assignment nào bị ảnh hưởng?
5. Cần test gì để ngăn tự cấp GlobalAdmin và gán role chéo tenant?
6. Vì sao role ProjectEditor chưa tự chứng minh quyền sửa từng document?

**Gợi ý đáp án:**

1. Thiếu scope tenant của TenantAdmin, không kiểm tra action role:assign, tin target role và tenant client gửi, có thể tự nâng quyền, không giới hạn người nhận, thiếu SoD/approval và audit.
2. Kiểm tra principal đã xác thực, membership và role assignment ở đúng tenant, permission role:assign:tenant, role target thuộc danh sách được gán, quan hệ với người nhận, quy tắc tự cấp quyền và approval.
3. Không. Viewer ở T-BETA không có document:update, còn TenantAdmin ở T-ALPHA không tự mở quyền T-BETA.
4. Các assignment Editor còn hiệu lực và role kế thừa Editor có thể nhận permission export trong scope tương ứng. Đây là thay đổi policy phải review vì export thường nhạy cảm.
5. Gửi roleId GlobalAdmin và tenantId T-BETA với credential của U-17; phải Deny và không tạo bản ghi assignment.
6. Cần xác định document thuộc project/tenant nào, user có quan hệ với resource, trạng thái hiện hành và rule Deny có áp dụng không.

## 21. Checklist triển khai Role an toàn

- [ ] Role được định nghĩa theo trách nhiệm cụ thể, không chỉ chức danh.
- [ ] Permission có tên action và resource rõ ràng.
- [ ] Phân biệt role definition, role assignment và active session.
- [ ] Assignment có scope tenant/project, trạng thái và thời hạn.
- [ ] Principal được xác thực và role đến từ nguồn tin cậy.
- [ ] Server kiểm tra action, resource, context và phạm vi gán role.
- [ ] Global, tenant và project role không bị trộn lẫn.
- [ ] Quyền theo owner/trạng thái/quan hệ được đánh giá bổ sung khi cần.
- [ ] Hierarchy không tạo vòng lặp hoặc mở rộng scope ngoài ý muốn.
- [ ] Separation of duties được kiểm tra cho hoạt động nhạy cảm.
- [ ] API gán/thu hồi role có authorization riêng và kiểm soát target role.
- [ ] Permission có nguyên tắc least privilege, tách read và export/delete/share.
- [ ] Có default deny và xử lý fail closed khi không quyết định được.
- [ ] Thay đổi role definition/assignment có review, audit và version phù hợp.
- [ ] Cache/token có cơ chế thu hồi quyền trong thời hạn chấp nhận được.
- [ ] Kiểm thử same-tenant/cross-tenant, role hết hạn, owner khác và privilege escalation.
- [ ] Kiểm thử tác dụng phụ thật, không chỉ HTTP status hoặc UI.

## Ghi nhớ

**Role là tập hợp permission được đặt tên để đại diện cho trách nhiệm trong RBAC.** Một principal được gán role trong **scope** cụ thể; việc có role chỉ tạo căn cứ xét quyền, không tự cho phép hành động trên mọi resource. Tại server, hãy xác thực subject, kiểm tra permission tương ứng action, đối chiếu role assignment với tenant/project và tài nguyên thực tế, áp dụng object-level/ABAC và các rule Deny cần thiết. Thiết kế role theo **least privilege**, quản lý việc cấp/thu hồi, kiểm toán và kiểm thử khả năng vượt quyền để tránh biến RBAC thành cơ chế bảo vệ chỉ dựa trên tên role.
