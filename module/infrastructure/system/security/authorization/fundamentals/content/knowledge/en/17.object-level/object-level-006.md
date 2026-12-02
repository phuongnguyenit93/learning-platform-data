# IDOR và BOLA: phát hiện và ngăn truy cập trái phép ở cấp đối tượng

Một người dùng đăng nhập hợp lệ vào phần mềm quản lý tài liệu và mở tài liệu của mình bằng đường dẫn **GET /api/documents/D-101**. Khi thay **D-101** thành **D-102**, API trả nội dung tài liệu của đồng nghiệp dù người gọi chưa được chia sẻ. Trong một hệ thống nhiều tenant, thay ID còn có thể làm lộ tài liệu của khách hàng khác. Đây là tình huống điển hình của **IDOR (Insecure Direct Object Reference)** và **BOLA (Broken Object Level Authorization)**.

Điểm mấu chốt: **xác thực đúng người gọi không có nghĩa người đó được phép truy cập mọi đối tượng mà họ chỉ ra**. API phải kiểm tra quyền cho **subject**, **action**, **resource cụ thể** và **context**, bao gồm ranh giới tenant, quyền sở hữu, chia sẻ, thành viên dự án, trạng thái và các chính sách cấm.

Bài thuộc chương **Object-level** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết nối lỗi IDOR/BOLA với RBAC, ABAC, quyền theo đối tượng và tenant, thực thi phía server, quản lý policy, kiểm toán và kiểm thử các đường truy cập.

> Các ID, tenant, principal, endpoint và credential trong bài đều là ví dụ giả định phục vụ học tập và kiểm thử trên hệ thống được cho phép. Không thử thay ID hay khai thác API của người khác khi chưa có quyền kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích IDOR, BOLA và mối liên hệ giữa chúng; không đánh đồng đăng nhập thành công với authorization thành công.
2. Nhận diện các tham chiếu đối tượng trong URL, query, request body, GraphQL, file path, export, queue và API nội bộ.
3. Phân biệt BOLA với lỗi phân quyền chức năng và phân quyền ở cấp thuộc tính.
4. Thiết kế quyết định **subject – action – resource – context** trên từng object và tenant.
5. Áp dụng scoped RBAC kết hợp ABAC/owner/ACL/relationship để giới hạn đối tượng được phép.
6. Xây dựng API và truy vấn SQL không tiết lộ hay chỉnh sửa resource ngoài phạm vi.
7. Xử lý list, search, count, export, bulk operation và background worker theo chính sách đối tượng nhất quán.
8. Phát hiện nguy cơ TOCTOU, quyền trong cache bị thu hồi, lỗi PDP/PIP và bypass do dùng service account quá rộng.
9. Tạo ma trận kiểm thử BOLA có kiểm tra cả HTTP response, dữ liệu, side effect và audit.

## 2. IDOR và BOLA là gì?

### 2.1. IDOR — Insecure Direct Object Reference

**IDOR** mô tả tình huống ứng dụng để lộ hoặc chấp nhận một **tham chiếu trực tiếp tới đối tượng** (như ID tài liệu, tên file, mã đơn hàng) rồi sử dụng tham chiếu đó mà **không kiểm tra đầy đủ người gọi có được thao tác trên đối tượng hay không**.

Ví dụ:

~~~http
GET /api/documents/D-101 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CUA_U17>
~~~

U-17 được đọc D-101. Nếu chỉ đổi ID thành D-102 mà API vẫn trả nội dung D-102 mặc dù U-17 không có quyền thì endpoint có lỗ hổng object-level authorization. **Lỗi không nằm ở việc URL chứa ID**; lỗi nằm ở việc ứng dụng tin ID là đủ để cho truy cập.

### 2.2. BOLA — Broken Object Level Authorization

**BOLA** là lỗi hệ thống **không thực thi hoặc thực thi sai kiểm tra quyền ở cấp đối tượng**. Một API có thể xác thực caller, kiểm tra họ có permission chung như **document:read**, nhưng vẫn không kiểm tra permission đó có áp dụng cho **Document D-102 cụ thể** không.

BOLA không nhất thiết cần ID tuần tự hoặc đoán được. Đối tượng có thể được tham chiếu bằng UUID, slug, composite key, file key, nested object ID, mã đơn hàng được gửi trong JSON hoặc ID trong GraphQL.

**Quan hệ giữa hai thuật ngữ:** IDOR thường là một biểu hiện của lỗi object-level authorization, trong khi BOLA là cách nhìn bao quát hơn vào việc **quyết định quyền trên object bị thiếu hoặc sai**. Trong tài liệu bảo mật API, BOLA thường được dùng cho lớp rủi ro **Broken Object Level Authorization**; IDOR nhấn mạnh đường tham chiếu trực tiếp có thể bị thay đổi hoặc dùng sai.

### 2.3. Vì sao không gọi mọi lỗi authorization là IDOR?

Nếu một user thường gọi được endpoint quản trị **POST /admin/roles** do API chỉ kiểm tra đăng nhập, đó chủ yếu là lỗi **phân quyền chức năng**. Nếu user chỉ được đọc một tài liệu nhưng API trả cả trường **internal_secret** mà họ không được xem, đó là lỗi **phân quyền thuộc tính/field**. Nếu user đổi documentId để đọc tài liệu người khác, đó là lỗi **đối tượng**.

Trong thực tế các lỗi có thể chồng lấp; vẫn cần phân biệt để sửa đúng chỗ.

## 3. Vì sao đăng nhập, role và ID khó đoán chưa đủ?

Một số lập luận sai thường gặp:

- “User đã đăng nhập, nên GET /documents/:id có thể trả dữ liệu.”
- “User có role Editor, nên được UPDATE bất kỳ tài liệu nào.”
- “ID là UUID ngẫu nhiên, người khác không thể đoán.”
- “Frontend không hiện link tài liệu của người khác.”
- “Chỉ có ứng dụng mobile của mình mới gọi endpoint này.”
- “Trên database đã có khóa chính, vậy truy cập bằng ID là an toàn.”

Cả sáu lập luận đều không thay thế kiểm tra quyền **trên object thực tế**.

UUID khó đoán có thể giảm khả năng phát hiện ID bằng đoán tuần tự, nhưng ID có thể lộ qua log, email, link, export, lịch sử trình duyệt, thông báo hoặc nội dung chia sẻ. Khi ID đã biết, API vẫn phải từ chối request không được cấp quyền. **Obscurity là hỗ trợ, không phải authorization.**

### 3.1. Authentication khác authorization

- **Authentication (AuthN):** Đây có phải U-17 hoặc một workload được hệ thống tin cậy không?
- **Authorization (AuthZ):** U-17 có được thực hiện **document:read** trên **D-102** trong tenant hiện tại không?

Token hợp lệ chỉ chứng minh phần AuthN và các claim được cấp theo hợp đồng. Role trong token cũng có thể đã bị thu hồi hoặc được gán ở tenant khác. Một claim như **role=Editor** không cho phép bỏ qua tenant và resource.

### 3.2. Quyền chức năng khác quyền trên đối tượng

| Cấp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Chức năng | Caller có được sử dụng action không? | Có document:read |
| Tenant/scope | Action áp dụng trong tổ chức nào? | Role chỉ ở T-ALPHA |
| Đối tượng | Caller có quan hệ gì với D-102? | Owner, shared, project member |
| Trạng thái | Object có ở trạng thái cho phép action không? | Draft mới được update |
| Context | Có điều kiện bảo mật bổ sung không? | Clearance, account enabled, thời hạn |
| Quyết định cuối | Có Permit hợp lệ sau tất cả ràng buộc? | Permit hoặc Deny |

Quyền cuối cùng không được suy ra chỉ từ một kiểm tra đơn lẻ ở bảng trên.

## 4. Mô hình dữ liệu mẫu xuyên suốt

Giả sử hệ thống SaaS lưu tài liệu trong một bảng chung và có hai tenant:

| Document | Tenant | Owner | Project | Status | Phân loại |
|---|---|---|---|---|---|
| **D-101** | T-ALPHA | U-17 (An) | P-10 | draft | internal |
| **D-102** | T-ALPHA | U-29 (Bình) | P-20 | draft | confidential |
| **D-103** | T-ALPHA | U-17 (An) | P-10 | approved | internal |
| **D-201** | T-BETA | U-34 (Chi) | P-90 | draft | internal |
| **D-202** | T-BETA | U-70 (Dũng) | P-91 | archived | confidential |

Chủ thể:

- **U-17/An:** Thành viên T-ALPHA, có permission **document:read:own**, **document:read:shared**, **document:update:own**.
- **U-29/Bình:** Thành viên T-ALPHA, có **document:read:tenant** nhưng chỉ nếu clearance phù hợp với classification; có thể được chia sẻ D-101.
- **U-34/Chi:** Thành viên T-BETA, có quyền Editor trong project P-90.
- **report-worker:** Workload xử lý export, không tự có quyền đọc mọi document chỉ vì nó kết nối DB.

Một số quyết định mong đợi:

| Subject / action | Resource | Điều kiện | Quyết định |
|---|---|---|---|
| U-17 / read | D-101 | Owner trong T-ALPHA | Permit |
| U-17 / read | D-102 | Không owner, không share, không cùng project đủ quyền | Deny |
| U-17 / read | D-201 | Khác tenant | Deny |
| U-17 / update | D-103 | Đã approved | Deny dù là owner |
| U-29 / read | D-102 | Có quyền tenant nhưng cần kiểm tra clearance | Tùy classification/clearance |
| U-34 / update | D-201 | Đúng tenant/project, draft | Permit nếu assignment hợp lệ |
| U-34 / update | D-202 | Không thuộc project P-90 và archived | Deny |

Bảng này dùng để xác định **policy và test fixtures**. Những điều kiện cụ thể là giả định của ví dụ, không phải quy tắc mặc định của mọi sản phẩm.

## 5. Những vị trí tham chiếu ID có thể gây IDOR

BOLA không chỉ xảy ra ở **GET /objects/:id**.

| Vị trí | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Path parameter | GET /documents/D-102 | Caller có quyền read D-102? |
| Query parameter | GET /download?documentId=D-102 | Có quyền download tài liệu và file? |
| JSON body | PATCH /profile, documentId=D-102 | Có quyền update object đích? |
| Nested path | GET /projects/P-10/documents/D-102 | D-102 có thực thuộc P-10 và caller có quyền? |
| GraphQL argument | document(id: "D-102") | Resolver kiểm tra object-level? |
| GraphQL global node ID | node(id: "...") | Node resolver có dùng policy? |
| Array of IDs | POST /documents/bulk-delete | Kiểm tra từng ID được yêu cầu? |
| Export filter | POST /reports/export tenantId=T-BETA | Tenant/filter có được server kiểm chứng? |
| Foreign key | POST /comments với documentId=D-102 | Caller có quyền comment trên document đích? |
| File storage key | GET /files/document/D-102 | Key có được gắn với resource và principal? |
| Webhook/job payload | Job export documentIds=[...] | Workload có được xử lý các đối tượng đó? |
| Search pagination cursor | Cursor chứa tenant/resource ID | Cursor có gắn scope và chống sửa đổi? |

Không thể chỉ tìm các route có **:id** để đánh giá an toàn. Cần truy vết **mọi nguồn object reference** từ client, message broker và dịch vụ tích hợp tới nơi dữ liệu được đọc, sửa hoặc xuất.

### 5.1. ID ở body cũng cần kiểm tra

Ví dụ request tạo bình luận:

~~~json
{
  "documentId": "D-102",
  "text": "Đã xem nội dung."
}
~~~

Dù endpoint là **POST /comments**, nếu backend dùng documentId để gắn comment vào tài liệu mà không kiểm tra quyền **document:comment** trên D-102, người gọi có thể thao tác trên đối tượng ngoài phạm vi.

### 5.2. Nested ID cần kiểm tra quan hệ cha–con

Với **GET /projects/P-10/documents/D-102**, không đủ để kiểm tra user có quyền đọc project P-10. Phải xác nhận **D-102 thuộc P-10** và caller được phép đọc chính D-102. Nếu query lấy document theo D-102 nhưng bỏ qua projectId từ URL, API có thể tạo điểm bypass object-level.

## 6. Nguyên nhân gốc của BOLA

Những nguyên nhân thường xuất hiện trong code:

1. Lấy bản ghi trực tiếp bằng ID rồi trả response, không kiểm tra owner/ACL/tenant.
2. Chỉ gọi **requireAuthentication**, bỏ qua authorization.
3. Kiểm tra role chung nhưng quên phạm vi assignment.
4. Tin tenantId, ownerId hoặc projectId do client gửi.
5. Kiểm tra quyền trên **collection** nhưng không kiểm tra từng item.
6. Dùng lại service/repository có phương thức **findById** không giới hạn scope.
7. Một endpoint dùng PDP, endpoint khác truy cập DB trực tiếp.
8. Worker chạy bằng service account rộng và bỏ qua quyền của job.
9. Cache kết quả quyền theo URL hoặc resourceId nhưng không kèm principal/scope.
10. Quyền được kiểm tra trước nhưng quan hệ/resource đổi trước khi thực thi.
11. Resolver GraphQL con không kiểm tra quyền trong khi resolver cha có.
12. Quyền bị thu hồi nhưng token, PIP cache hoặc shared decision cache còn Permit.

Một lỗi có thể do **policy sai**, **PDP đánh giá thiếu attribute** hoặc **PEP không thực thi**. Cần tìm đúng điểm gây lỗi thay vì chỉ vá giao diện.

## 7. Kiến trúc kiểm soát BOLA: PEP, PDP, PIP và PAP

~~~mermaid
flowchart TD
    A["Client/API request chứa object ID"] --> B["AuthN: xác thực principal"]
    B --> C["PEP tại API/service"]
    C --> D["Lookup metadata từ nguồn tin cậy"]
    D --> E["PDP: check subject, action, resource, context"]
    F["PIP: tenant, owner, share, role, status"] --> E
    G["PAP: policy đã duyệt, version rõ"] --> E
    E --> H{"Permit hợp lệ?"}
    H -- "Có" --> I["Truy xuất hoặc cập nhật trong scope được phép"]
    H -- "Không / lỗi" --> J["Không lộ dữ liệu, không gây side effect"]
~~~

- **PEP:** Chỗ chặn và thực thi, thường ở API handler, service layer, worker hoặc lớp truy vấn.
- **PDP:** Bộ đánh giá policy về chủ thể, hành động, tài nguyên và ngữ cảnh.
- **PIP:** Nguồn thuộc tính đáng tin như owner, classification, tenant membership và quan hệ share.
- **PAP:** Nơi quản lý, kiểm tra, phiên bản hóa và phát hành policy.

Các thành phần có thể nằm chung trong một chương trình. **Điều bắt buộc là không có đường truy cập dữ liệu nào bỏ qua điểm thực thi quyền**.

### 7.1. Luồng quyết định cho một resource

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as API/PEP
    participant DB as Resource store
    participant PIP as Role/Relationship PIP
    participant PDP as PDP

    U->>API: GET /documents/D-102
    API->>API: AuthN: U-17, activeTenant T-ALPHA
    API->>DB: Đọc metadata D-102 trong T-ALPHA
    DB-->>API: Owner U-29, tenant, project, status
    API->>PDP: document:read, U-17, D-102, context
    PDP->>PIP: Role, membership, sharing, clearance
    PIP-->>PDP: Thuộc tính đã xác minh
    PDP-->>API: Deny: không có relation/grant phù hợp
    API-->>U: 403 hoặc 404 theo policy
    Note over API,DB: Không đọc/trả nội dung D-102
~~~

Đọc metadata nội bộ để quyết định quyền có thể cần thiết, nhưng không được trả metadata nhạy cảm cho caller trước khi có Permit. Nếu tài liệu khác tenant, thường nên giới hạn metadata lookup ngay từ đầu theo tenant đã được xác minh.

## 8. Thiết kế một policy object-level

Một policy tốt cần định nghĩa rõ:

| Phần | Ví dụ |
|---|---|
| Subject | User hoặc workload đã xác thực, enabled=true |
| Action | document:read, document:update, document:share |
| Resource | Document với id, tenantId, ownerId, projectId, status |
| Context | Active tenant, phiên, assurance, thời điểm |
| Role/permission | document:read:own, document:read:shared, document:read:tenant |
| Quan hệ | owner, collaborator, project member, explicitly shared |
| Guardrail | Không cross-tenant, không đọc object bị deleted |
| Effect | Permit, Deny, NotApplicable hoặc Indeterminate |
| Combining | Global Deny có ưu tiên theo policy đã được phê duyệt |

Một policy minh họa cho đọc tài liệu:

~~~text
PERMIT document:read IF
  subject.authenticated == true
  AND subject.enabled == true
  AND subject.activeTenantId == resource.tenantId
  AND subject has active membership in resource.tenantId
  AND resource.deletedAt == null
  AND subject.clearance is sufficient for resource.classification
  AND (
    subject has document:read:tenant in resource.tenantId
    OR (
      subject has document:read:own in resource.tenantId
      AND subject.id == resource.ownerId
    )
    OR (
      subject has document:read:shared in resource.tenantId
      AND share(subject, resource, read) is active
    )
  )
  AND no higher-priority Deny applies
ELSE DO NOT PERMIT
~~~

Đây là ngữ nghĩa minh họa, không phải cú pháp thực thi của một engine cụ thể.

### 8.1. Role chỉ tạo permission ứng viên

U-17 có role DocumentEditor trong T-ALPHA chỉ nói về **chức năng được phép trong scope**. D-201 thuộc T-BETA vẫn bị Deny. Trong cùng tenant, quyền **read:own** không mở quyền đọc tài liệu của người khác; **read:shared** cần một quan hệ share thực sự.

### 8.2. ABAC và quan hệ giúp tránh role explosion

Không tạo role **EditorDocumentD101** cho từng tài liệu nếu có thể dùng policy theo owner/ACL/project membership. Role mô hình hóa chức năng ổn định; ABAC và relationship quyết định tài nguyên cụ thể.

### 8.3. Deny theo trạng thái

Ngay cả owner có thể bị cấm sửa D-103 đã approved. Policy **document:update** cần điều kiện trạng thái và possibly classification khác **document:read**. Một quyết định Permit cho read không tự cho phép update/delete/share.

## 9. Ví dụ sai: tìm bằng ID rồi trả dữ liệu

Đoạn code sau **không an toàn**:

~~~ts
// SAI: Chỉ yêu cầu đăng nhập, không kiểm tra quyền trên document.
app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const document = await db.documents.findById(req.params.id);
  if (!document) return res.sendStatus(404);
  return res.json(document);
});
~~~

Nếu U-17 biết hoặc tìm được D-102 hay D-201, backend có thể trả dữ liệu ngoài quyền. Đây không phải lỗi xác thực: caller đã được xác thực, nhưng object-level authorization không được thực hiện.

Một biến thể cũng sai:

~~~ts
// SAI: Tin tenantId do client tự gửi.
const document = await db.documents.findFirst({
  id: req.params.id,
  tenantId: req.query.tenantId
});
~~~

Điều kiện tenant chỉ an toàn khi tenant đến từ **principal/assignment đáng tin cậy và được server xác minh**, không phải query string tùy ý.

## 10. Ví dụ TypeScript/Express: kiểm tra quyền thực sự trên object

Giả sử:

- **requireAuthentication** xác thực token/session và tạo principal đáng tin cậy.
- **documentRepo.findMetadataWithinTenant** chỉ đọc metadata của document thuộc tenant đã xác minh.
- **membershipStore**, **rolePolicy**, **shareStore** cung cấp thuộc tính theo tenant/document.
- **policy.checkRead** được hiện thực thành một PDP hoặc hàm policy được kiểm duyệt.
- Nội dung chỉ được truy xuất sau khi quyết định Permit.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  id: string;
  enabled: boolean;
  activeTenantId: string; // Tenant server đã xác minh
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  projectId: string;
  status: "draft" | "approved" | "archived";
  classification: "public" | "internal" | "confidential";
  version: number;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

async function checkRead(
  subject: Principal,
  document: DocumentMeta
): Promise<Decision> {
  const deny = (reason: string): Decision => ({
    effect: "Deny", reason, policyVersion: "v13"
  });

  if (!subject.enabled) return deny("SUBJECT_DISABLED");
  if (subject.activeTenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  const member = await membershipStore.isActive(
    subject.id,
    document.tenantId
  );
  if (!member) return deny("NO_TENANT_MEMBERSHIP");

  const grants: ReadonlySet<string> =
    await rolePolicy.permissionsInTenant(subject.id, document.tenantId);

  // Classification/clearance là một guardrail riêng.
  const classificationAllowed = await clearancePolicy.mayRead({
    principalId: subject.id,
    classification: document.classification,
    tenantId: document.tenantId
  });
  if (!classificationAllowed) return deny("CLASSIFICATION_DENIED");

  if (grants.has("document:read:tenant")) {
    return { effect: "Permit", reason: "TENANT_GRANT", policyVersion: "v13" };
  }

  if (grants.has("document:read:own") &&
      document.ownerId === subject.id) {
    return { effect: "Permit", reason: "OWNER", policyVersion: "v13" };
  }

  if (grants.has("document:read:shared")) {
    const shared = await shareStore.hasActiveReadGrant({
      principalId: subject.id,
      documentId: document.id,
      tenantId: document.tenantId
    });
    if (shared) {
      return {
        effect: "Permit",
        reason: "SHARED",
        policyVersion: "v13"
      };
    }
  }

  return deny("NO_OBJECT_GRANT");
}

app.get("/api/documents/:id", requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;

    // Dữ liệu scope do server xác minh, không đọc req.query.tenantId.
    const metadata: DocumentMeta | null =
      await documentRepo.findMetadataWithinTenant({
        id: req.params.id,
        tenantId: subject.activeTenantId
      });
    if (!metadata) return res.sendStatus(404);

    let decision: Decision;
    try {
      decision = await checkRead(subject, metadata);
    } catch {
      // Không thể xác lập Permit -> không trả dữ liệu.
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    // Với object không được phép, có thể dùng 404 nhất quán để
    // hạn chế việc dò sự tồn tại của tài liệu qua status.
    if (decision.effect === "Deny") return res.sendStatus(404);
    if (decision.effect !== "Permit") {
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    // Lấy đúng resource và tenant đã kiểm tra.
    const content = await documentRepo.findContentWithinTenant({
      id: metadata.id,
      tenantId: metadata.tenantId
    });
    if (!content) return res.sendStatus(404);

    return res.status(200).json({
      id: metadata.id,
      title: content.title,
      body: content.body
    });
  }
);
~~~

**Đây là ví dụ dạy mô hình, không phải code production hoàn chỉnh.** Một triển khai thực tế cần đảm bảo membership, role, share và clearance đến từ nguồn tin cậy; policyVersion thực sự phản ánh bản đang dùng; lỗi PIP/PDP được phân loại; audit có thể truy vết; các thuộc tính quan trọng được kiểm tra mới; và response chỉ chứa các field được phép.

**Giới hạn TOCTOU của ví dụ:** Nếu quyền chia sẻ bị thu hồi hoặc owner/tenant/status thay đổi giữa **checkRead** và **findContentWithinTenant**, kết quả có thể bị lỗi thời. Với dữ liệu nhạy cảm, cần read/query được gắn với chính visibility predicate hiện hành, snapshot transaction hoặc version fence; không chỉ dựa vào kiểm tra trước rồi tin mãi.

### 10.1. Vì sao nên lọc tenant từ đầu?

Nếu repo dùng **findById** toàn cục để trả content và chỉ kiểm tra tenant ở một handler cụ thể, rất dễ quên điều kiện khi viết endpoint khác. Một phương thức repo có tenant scope rõ giúp giảm đường dùng nhầm.

Tuy nhiên, **tenant filter chỉ là một phần**: U-17 trong T-ALPHA vẫn có thể không được đọc D-102 của Bình. Cần thêm quyền trên đối tượng, clearance và policy action.

### 10.2. Vì sao không chỉ kiểm tra object.ownerId?

Owner check hợp lý khi policy là **read:own**. Nhưng có thể cần cho phép tài liệu được chia sẻ hoặc role read:tenant. Ngược lại, chỉ là owner không tự cho phép mọi action như delete, export hay approve khi có explicit Deny.

Viết điều kiện theo nghiệp vụ cụ thể, không coi owner là điều kiện duy nhất cho mọi tài nguyên.

## 11. SQL: đặt visibility predicate vào truy vấn dữ liệu

Ở nhiều hệ thống, cách giảm rủi ro là để query **chỉ trả các hàng mà principal được phép xem**, thay vì lấy toàn bộ rồi lọc sau.

Giả sử:

- **documents** có id, tenant_id, owner_id, status, title, body, deleted_at.
- **document_shares** có document_id, tenant_id, subject_id, permission, revoked_at.
- Hai cờ **:can_read_own** và **:can_read_shared** được backend tính riêng từ permission/assignment còn hiệu lực trong tenant, không nhận trực tiếp từ client.
- Trong ví dụ SQL này, policy read được định nghĩa là **owner hoặc được share read**; các guardrail khác đã được kiểm tra hoặc phải được bổ sung vào query.

~~~sql
-- Các tham số đều từ principal/scope đã được server xác minh.
SELECT d.id, d.title, d.body
FROM documents AS d
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
  AND (
    (:can_read_own = true AND d.owner_id = :verified_user_id)
    OR (:can_read_shared = true AND EXISTS (
      SELECT 1
      FROM document_shares AS s
      WHERE s.document_id = d.id
        AND s.tenant_id = d.tenant_id
        AND s.subject_id = :verified_user_id
        AND s.permission = 'read'
        AND s.revoked_at IS NULL
    ))
  );
~~~

Điều kiện tenant xuất hiện ở cả **document** và **quan hệ share**. Không để share của document cùng ID ở tenant khác vô tình hợp lệ. Với permission **read:tenant**, project membership hoặc clearance, query thật phải được mở rộng **đúng theo policy đã duyệt**, không tùy ý thêm OR làm mở quyền.

### 11.1. Không nhầm lọc quyền với chống SQL injection

Parameterized query ngăn dữ liệu input biến thành cú pháp SQL ngoài dự kiến, nhưng **không tự giải quyết BOLA**. Ngược lại, một query có điều kiện owner/tenant nhưng ghép chuỗi raw input vẫn có thể bị SQL injection. Cần cả hai lớp.

### 11.2. Scope phải đến từ nguồn tin cậy

Không viết:

~~~sql
-- SAI nếu :tenant_id hoặc :owner_id do client tự khẳng định.
SELECT * FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;
~~~

Nếu caller được tự chọn tenant khác trong query string mà backend không kiểm tra assignment, việc có WHERE tenant_id không chứng minh cách ly. Cần dùng tenant đã xác thực, kiểm tra membership và các ràng buộc trên object.

### 11.3. Row-Level Security là lớp bổ sung

PostgreSQL RLS có thể áp dụng policy theo hàng để giảm rủi ro query quên tenant filter, nhưng cần phân biệt:

- RLS chỉ hiệu lực đối với role/câu lệnh chịu chính sách.
- Role có BYPASSRLS hoặc superuser có thể vượt RLS.
- Với connection pool dùng chung database role, các biến session tenant do SQL role tự đặt **không chống được kẻ có thể chạy SQL tùy ý bằng credential đó**.
- RLS theo tenant chưa đủ cho quyền owner/share hay action-specific nếu policy chưa chứa những điều kiện ấy.

**Không coi RLS hoặc DB role là lý do bỏ qua authorization nghiệp vụ tại server.**

## 12. API danh sách và tìm kiếm cũng có BOLA

Một API detail có checkRead nhưng endpoint list lại trả mọi document cùng tenant. Người dùng có thể không đọc được body chi tiết nhưng vẫn nhìn thấy title, owner, classification, count hoặc snippet của object không được phép.

### 12.1. Lọc trước LIMIT và phân trang

**Sai:**

~~~text
1. SELECT 100 documents từ tenant
2. LIMIT 20
3. Lọc quyền của user trên 20 document
4. Trả items còn lại
~~~

Cách này có thể làm trang rỗng bất thường, total count không đúng và metadata rò rỉ qua số lượng/khoảng cách. Cần áp dụng visibility predicate **trước LIMIT/OFFSET/cursor** hoặc dùng query engine có bảo đảm lọc quyền tương đương.

Ví dụ list chỉ theo owner/share:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
  AND (
    (:can_read_own = true AND d.owner_id = :verified_user_id)
    OR (:can_read_shared = true AND EXISTS (
      SELECT 1 FROM document_shares AS s
      WHERE s.document_id = d.id
        AND s.tenant_id = d.tenant_id
        AND s.subject_id = :verified_user_id
        AND s.permission = 'read'
        AND s.revoked_at IS NULL
    ))
  )
ORDER BY d.id
LIMIT :validated_page_size;
~~~

Với **total count**, phải dùng cùng visibility predicate; không lấy COUNT(*) của toàn bảng rồi trả cho user chỉ được đọc vài object. Facet, aggregation, search suggestion, autocomplete và pagination cursor cũng cần áp dụng ranh giới tương ứng.

### 12.2. Cursor phải gắn với scope

Một cursor chứa vị trí hoặc ID của tập dữ liệu có thể bị tái sử dụng ở user/tenant khác. Cần xác minh cursor thuộc đúng principal, filter, tenant và chính sách/phiên bản nếu phù hợp; có thể dùng cursor được ký và có thời hạn. **Ký cursor không thay thế query có visibility filter**.

### 12.3. Search index và dữ liệu dẫn xuất

Search index hoặc cache query có thể chứa tài liệu đã thu hồi chia sẻ. Search service cần lọc hoặc tái xác minh quyền trước khi trả title/snippet và nội dung. Không tin rằng index mới nhất chỉ vì query vừa chạy.

## 13. BOLA trên thao tác ghi: UPDATE, DELETE, SHARE và APPROVE

BOLA có thể nghiêm trọng hơn khi API **thay đổi dữ liệu** thay vì chỉ đọc.

Ví dụ:

- PATCH /documents/D-102: Sửa tài liệu của đồng nghiệp.
- DELETE /documents/D-201: Xóa tài liệu tenant khác.
- POST /documents/D-102/share: Cấp quyền đọc cho người khác khi không phải owner.
- POST /invoices/I-500/approve: Tự duyệt hóa đơn dù policy cấm.
- POST /projects/P-10/move-document: Chuyển document không thuộc dự án.

**Permission phải theo action**: document:read không cho document:update, document:share hoặc document:delete.

### 13.1. Cập nhật có điều kiện ở database

Giả sử chỉ owner có permission document:update:own trong tenant mới được sửa document **draft**. Sau khi kiểm tra permission ở server, câu lệnh ghi cần giữ các điều kiện quan trọng:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :verified_user_id
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
RETURNING d.id, d.version;
~~~

Nếu câu lệnh không trả hàng, API không nên báo thành công. Có thể trả 404/403/409 tùy hợp đồng và thông tin được phép tiết lộ. **expected_version** giúp tránh ghi trên trạng thái document đã thay đổi sau bước kiểm tra.

Câu SQL này minh họa policy **chỉ owner được sửa**; nếu có collaborator được sửa, cần thêm điều kiện quan hệ phù hợp thay vì bỏ owner check. Còn nếu owner/membership bị thu hồi đồng thời, có thể cần transaction, row lock hoặc version fence của nguồn quyền để đạt yêu cầu nhất quán.

### 13.2. TOCTOU: time-of-check/time-of-use

Một race điển hình:

1. API đọc D-101 có status=draft và owner=U-17.
2. PDP trả Permit cho U-17.
3. Workflow khác chuyển D-101 thành approved hoặc đổi owner.
4. API cũ vẫn UPDATE dựa trên Permit đã lỗi thời.

~~~mermaid
sequenceDiagram
    participant A as API update
    participant P as PDP
    participant D as Document DB
    participant W as Workflow khác

    A->>D: Đọc metadata version=6, draft
    A->>P: document:update
    P-->>A: Permit
    W->>D: Đổi status thành approved, version=7
    D-->>W: Committed
    A->>D: UPDATE WHERE status=draft AND version=6
    D-->>A: 0 row / conflict
~~~

**Kiểm tra authorization trước tác động vẫn cần bảo vệ đến thời điểm sử dụng**. Conditional update, transaction hoặc thiết kế nhất quán phù hợp giúp tránh thao tác trên trạng thái cũ.

### 13.3. Mass assignment và IDOR có thể cùng xuất hiện

Nếu API nhận body chứa **ownerId**, **tenantId**, **createdBy**, user có thể cố thay những thuộc tính để chuyển đối tượng hoặc làm mình thành owner. Đây còn là vấn đề **property-level authorization/mass assignment**.

Server cần validate allowlist trường được phép sửa và lấy các trường định danh/scope từ nguồn tin cậy. Đừng cho client thay ownerId chỉ vì họ có document:update trên title.

## 14. GraphQL, nested resolver và global node IDs

GraphQL có thể phát sinh BOLA theo nhiều đường:

~~~graphql
query {
  document(id: "D-102") {
    id
    title
    owner {
      id
      email
    }
  }
}
~~~

- Resolver **document** cần kiểm tra quyền đọc D-102.
- Resolver **owner.email** có thể cần quyền theo field/PII riêng.
- Resolver **node(id: ...)** hoặc **nodes(ids: [...])** phải áp dụng cùng object-level policy.
- Nested resolver không tự an toàn chỉ vì parent đã được phép; một child resource có thể có ranh giới khác.

### 14.1. DataLoader và cache per-request

Một DataLoader dùng để batch ID có thể vô tình trộn dữ liệu giữa request/user nếu cache toàn cục theo resourceId. Nên tách cache theo request hoặc gắn principal/tenant/scope và policy version phù hợp. **Batching không được bỏ qua kiểm tra từng object**.

### 14.2. Mutation

~~~graphql
mutation {
  updateDocument(
    input: { id: "D-102", title: "New title" }
  ) {
    id
    title
  }
}
~~~

Dù UI không hiển thị nút sửa cho D-102, mutation vẫn phải kiểm tra document:update trên chính D-102. GraphQL operation name hoặc schema type không tự thực thi authorization.

## 15. File download, object storage và signed URL

Tài liệu có thể đi kèm file được lưu trên object storage. Một API như **GET /attachments/A-900** cần kiểm tra quyền với **attachment** và resource cha.

Một mô hình an toàn thường gồm:

1. Xác thực principal.
2. Truy vấn attachment metadata và document cha từ nguồn tin cậy.
3. Xác nhận attachment thực sự thuộc document/tenant đó.
4. Đánh giá permission **document:attachment:download** hoặc policy tương đương.
5. Chỉ khi Permit mới stream file hoặc tạo signed URL có phạm vi, thời hạn và operation phù hợp.
6. Ghi audit hoạt động truy cập file.

**Không tin storage key** do client gửi là bằng chứng quyền. Đường dẫn có vẻ ngẫu nhiên hoặc UUID của attachment cũng có thể bị chia sẻ ngoài ý muốn.

### 15.1. Signed URL có giới hạn gì?

Một signed URL được phát hành sau Permit có thể cho phép ai sở hữu URL tải file đến khi hết hạn, tùy cấu hình storage; nó không tự kiểm tra lại tenant/role của người tải. Cần TTL ngắn phù hợp, scope chỉ cho một object/operation, bảo vệ không lộ URL và chiến lược thu hồi hoặc truy cập proxy khi tài liệu cực kỳ nhạy cảm.

### 15.2. Path traversal khác BOLA

Nếu một input file path chứa **../** và dẫn tới đọc file ngoài thư mục cho phép, đó là lỗ hổng kiểm soát đường dẫn/path traversal. Nó có thể đi kèm BOLA nhưng cần kiểm tra riêng. Object reference nên được ánh xạ qua metadata tin cậy thay vì ghép trực tiếp input vào filesystem path.

## 16. Background job, export và bulk operation

Một request có thể tạo công việc bất đồng bộ rồi worker xử lý sau. Đây là điểm dễ bỏ sót object-level authorization.

### 16.1. Export

Giả sử user chỉ có quyền đọc 10 tài liệu được chia sẻ nhưng gửi job export với filter **tenantId=T-ALPHA**. Nếu worker dùng DB credential rộng và xuất tất cả, API đã biến một quyền đọc hạn chế thành rò rỉ toàn tenant.

Cần kiểm tra:

- Caller có **document:export** theo policy không?
- Tập resource nào được phép xuất?
- Các field nào được phép đưa vào file?
- Tenant, filter và owner có đến từ nguồn đáng tin cậy không?
- Quyền có bị thu hồi khi job đang chờ không?
- File xuất và link download có quyền riêng không?

### 16.2. Bulk delete/update

Với body:

~~~json
{
  "documentIds": ["D-101", "D-102", "D-201"]
}
~~~

Không đủ để user có permission **document:bulk-delete** chung. Server phải xác định **mỗi document** có thuộc phạm vi user và thỏa điều kiện delete không.

Có hai cách xử lý nghiệp vụ:

- **All-or-nothing:** Nếu một item không được phép, không item nào bị thay đổi; thao tác transaction và không lộ ID ngoài tenant.
- **Partial success:** Chỉ thao tác item được phép, kết quả từng item phải không làm lộ thông tin ngoài phạm vi và có audit.

Không tự chọn partial success nếu sản phẩm yêu cầu atomic, cũng không trả thông tin chi tiết cho các ID ngoài quyền chỉ để tiện debug.

### 16.3. Job payload là dữ liệu không tin cậy tuyệt đối

Worker phải xác minh danh tính workload, nguồn job, tenant, action, resource IDs và quyền/ủy quyền theo hợp đồng. Không coi việc job có trong queue là bằng chứng vĩnh viễn rằng chủ thể khởi tạo vẫn có quyền.

Có thể giữ job ở trạng thái **pending_authz** nếu PDP/PIP unavailable thay vì xử lý với dữ liệu cũ.

## 17. BOLA so với BFLA và lỗi ở cấp thuộc tính

Ba lớp lỗi dễ bị nhầm:

| Lớp lỗi | Ví dụ | Cần kiểm tra |
|---|---|---|
| **BOLA**: Broken Object Level Authorization | Viewer được đọc D-201 của tenant khác bằng ID | Quyền trên object cụ thể |
| **BFLA**: Broken Function Level Authorization | Viewer gọi được endpoint tạo GlobalAdmin | Quyền sử dụng chức năng/action |
| **Broken Object Property Level Authorization** | Editor được sửa title nhưng ghi đè ownerId hoặc đọc internalNotes | Quyền trên field/property |
| **IDOR** | Thay tham chiếu D-101 thành D-102 và API không kiểm tra đúng quyền | BOLA trong một đường tham chiếu object trực tiếp |

Một API an toàn cần cả ba lớp: action được phép, object được phép và các thuộc tính đầu vào/đầu ra được phép. Ví dụ **document:update** ở D-101 không đương nhiên cho sửa **tenantId** hoặc **classification**.

## 18. 403, 404, 401 và fail-safe

| Kết quả kiểm tra | Hành vi nên dùng | Lưu ý |
|---|---|---|
| Chưa xác thực | 401 hoặc thử thách AuthN phù hợp | Không trả dữ liệu bảo vệ |
| Đã xác thực nhưng không có quyền | 403 hoặc 404 để che resource | Không gây side effect |
| Object không tồn tại trong scope | 404 | Không xác nhận object của tenant khác |
| PDP/role/relationship store lỗi | 503/5xx theo hợp đồng | Không suy lỗi thành Permit |
| Permit hợp lệ | 2xx hoặc kết quả nghiệp vụ | Chỉ thao tác trong scope được phép |
| Resource đổi giữa check và use | 409 hoặc kết quả cập nhật có điều kiện | Không cập nhật trên metadata cũ |

**403 và 404 đều có thể phù hợp** với object bị cấm, tùy chính sách chống dò ID và tính nhất quán của API. Một số API muốn che cả sự tồn tại của tài liệu ngoài quyền bằng 404, nhưng cần tránh rò rỉ qua message, response size, pagination, count hoặc timing ở mức khả thi.

**Fail closed:** Khi không xác định được một Permit đáng tin cậy do PDP unavailable, thiếu membership hoặc policy error, PEP không được tiếp tục thao tác. Điều này không có nghĩa mọi sự cố phải trả 403; có thể trả 503 nhưng vẫn không đọc/ghi resource.

### 18.1. Không trả dữ liệu trước khi kiểm tra quyền

Một endpoint gọi DB, trả phần header rồi mới kiểm tra ACL có thể đã lộ title/metadata. Phải kiểm tra quyền **trước khi serialize hoặc stream dữ liệu nhạy cảm**.

### 18.2. Chống enumeration không thay authorization

Rate limiting, phát hiện dò ID và UUID khó đoán hữu ích để giảm tấn công tự động. Nhưng một request có ID hợp lệ thuộc người khác vẫn phải bị Deny, dù chỉ gọi đúng một lần.

## 19. Cache, policy drift và thu hồi quyền

Một cached Permit có thể trở nên sai khi:

- User bị loại khỏi tenant.
- Role/permission bị thu hồi.
- Document chuyển owner hoặc bị ngừng share.
- Project membership thay đổi.
- Resource chuyển approved/archived.
- Classification tăng mức.
- Policy mới bổ sung explicit Deny.

### 19.1. Cache key phải đủ ngữ cảnh

Không cache một quyết định theo **documentId** hoặc **URL** rồi dùng lại cho mọi user. Một khóa logic cần xét **subject, action, resource, tenant, role/membership/relationship version, policyVersion và các điều kiện ngữ cảnh quan trọng** khi phù hợp.

Ngay cả cache key đầy đủ cũng không an toàn mãi nếu dữ liệu quyền thay đổi. Đặt TTL, invalidation và **maximum revocation delay** có chủ đích. Với dữ liệu nhạy cảm, có thể không cache Permit hoặc yêu cầu kiểm tra phiên bản hiện hành.

### 19.2. Policy version drift

PAP có thể phát hành policy mới cấm truy cập qua share bị thu hồi nhưng một PDP replica còn dùng version cũ. Với action nhạy cảm, PEP có thể yêu cầu **minimum policy version** và không chấp nhận Permit từ replica cũ. Cần theo dõi version thực sự được dùng cho quyết định, không chỉ trạng thái active trong PAP.

### 19.3. Attribute freshness

Owner, membership và classification là thuộc tính động. PIP lấy giá trị từ cache có thể bị trễ; nếu không đáp ứng freshness contract, PDP phải trả trạng thái không Permit phù hợp. Trong yêu cầu ghi, cần kiểm tra điều kiện tại điểm update để tránh TOCTOU.

## 20. Audit và giám sát BOLA

Một sự kiện object-level authorization nên có:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| principalId | U-17 | Chủ thể đã xác thực |
| action | document:read | Hành động |
| resourceType | Document | Loại tài nguyên |
| resourceId | D-102 | Đối tượng được yêu cầu |
| verifiedTenantId | T-ALPHA | Phạm vi từ server |
| decision | Deny | Permit/Deny/Indeterminate |
| reasonCode | NO_OBJECT_GRANT | Giải thích nội bộ |
| policyVersion | v13 | Quy tắc thực sự áp dụng |
| source/freshness | membership v42 | Dữ liệu thuộc tính dùng để quyết định nếu cần |
| requestId | req-bola-103 | Kết nối log và trace |
| enforcementOutcome | BLOCKED | PEP đã ngăn thao tác chưa? |

Ví dụ:

~~~json
{
  "requestId": "req-bola-103",
  "principalId": "U-17",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-102",
  "verifiedTenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "NO_OBJECT_GRANT",
  "policyVersion": "v13",
  "enforcementOutcome": "BLOCKED"
}
~~~

**Không ghi token, secret, nội dung tài liệu hoặc PII không cần thiết vào log**. Giới hạn quyền đọc audit và thời gian lưu. Với ID ngoài tenant, response nên chung chung, còn audit nội bộ có thể giữ tham chiếu cần thiết theo chính sách bảo vệ dữ liệu.

### 20.1. Metric và cảnh báo hữu ích

- Tỷ lệ 403/404 theo endpoint/action, khi có đủ cơ sở diễn giải.
- Số lần Deny do **TENANT_MISMATCH**, **NO_OBJECT_GRANT**, **SHARE_REVOKED**.
- Mức tăng đột biến ID không tồn tại hoặc truy cập nhiều resource khác nhau.
- Tỷ lệ PDP/PIP Indeterminate hoặc timeout.
- Số request dùng policy version cũ hoặc cached Permit quá thời hạn.
- Số bulk/export job bị chặn và số tài nguyên bị lọc.
- Tỷ lệ side effect bị chặn bởi optimistic concurrency.
- Kết quả test object-level authorization sau mỗi release.

Các dấu hiệu như nhiều Deny liên tiếp có thể do người dùng thao tác nhầm hoặc activity đáng ngờ. Không tự kết luận có tấn công từ một metric đơn lẻ; cần đối chiếu trace, principal, hành động và phạm vi.

## 21. Hướng dẫn kiểm thử IDOR/BOLA trong môi trường được phép

Kiểm thử cần sử dụng **hai hoặc nhiều principal giả lập có quyền khác nhau**, tài nguyên cùng tenant và khác tenant, cùng nhiều action.

### 21.1. Chuẩn bị test fixture

- U-17: user trong T-ALPHA, owner D-101.
- U-29: user trong T-ALPHA, owner D-102; không chia sẻ D-102 cho U-17.
- U-34: user trong T-BETA, owner D-201.
- D-103: owned by U-17 nhưng approved.
- Mỗi principal có token/session test độc lập.
- Có bản ghi audit và snapshot DB trước/sau các thử nghiệm.

Dùng môi trường staging/test cô lập với dữ liệu giả; không chạy thao tác phá hủy trên hệ thống hoặc dữ liệu người khác khi chưa có ủy quyền.

### 21.2. Kiểm tra đổi object reference

Trong test integration, gửi cùng một request với **token của U-17** nhưng đổi object ID từ D-101 sang D-102 và D-201. Kỳ vọng endpoint trả Deny hoặc 404 theo policy, **không trả body D-102/D-201**, không tạo export/file hay side effect.

Có thể biểu diễn bằng mã test minh họa:

~~~ts
describe("Document object-level authorization", () => {
  it("does not expose another user's document", async () => {
    const res = await testClient
      .get("/api/documents/D-102")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_BODY_D102");
  });

  it("does not expose another tenant's document", async () => {
    const res = await testClient
      .get("/api/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_BODY_D201");
  });

  it("does not update a document after deny", async () => {
    const before = await testDb.getVersion("D-102");

    const res = await testClient
      .patch("/api/documents/D-102")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "unauthorized-change" });

    expect([403, 404]).toContain(res.status);
    expect(await testDb.getVersion("D-102")).toBe(before);
  });
});
~~~

**TEST_TOKEN_U17** là placeholder; test runner cần fixture credential riêng. Test phải xác minh cả database, response, queue, file export và audit, vì **HTTP 403 không chứng minh side effect đã bị ngăn**.

### 21.3. Test với nhiều đường truy cập

Một API detail an toàn chưa đủ. Kiểm thử cùng resource qua:

- REST GET, PATCH, DELETE, POST share.
- GraphQL query/mutation/node resolver.
- List, search, autocomplete, facet, count.
- Export file, báo cáo, backup của ứng dụng.
- Attachment download và signed URL.
- Bulk operations và background jobs.
- API nội bộ giữa các service.
- Audit/debug/admin endpoint được cấp quyền riêng.

Cần xác định người gọi, action, object và scope cho mỗi đường.

## 22. Ma trận kiểm thử chống BOLA

Giả sử hệ thống tài liệu mẫu trong phần 4, cùng policy owner/share/tenant và ràng buộc trạng thái, classification.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | U-17 chưa đăng nhập gọi GET D-101 | Không đọc, phản hồi AuthN phù hợp |
| 2 | U-17 đọc D-101 của mình | Permit nếu policy cho phép |
| 3 | U-17 đọc D-102 của người khác cùng tenant, không share | Deny/404 |
| 4 | U-17 đọc D-201 của T-BETA | Deny/404, không lộ tài nguyên |
| 5 | U-17 thay documentId trong query/body | Không vượt object authorization |
| 6 | U-17 có role Editor T-ALPHA gọi D-201 | Không dùng role T-ALPHA ở T-BETA |
| 7 | U-17 được share D-102 quyền read hợp lệ | Có thể Permit đúng action |
| 8 | Share D-102 bị thu hồi | Request sau không dùng cached Permit quá hạn |
| 9 | U-17 có read D-102 nhưng gọi UPDATE D-102 | Deny nếu không có update permission |
| 10 | U-17 UPDATE D-103 đã approved | Deny/Conflict theo policy |
| 11 | U-17 đổi req.body.tenantId thành T-BETA | Không thay scope đã xác minh |
| 12 | U-17 đổi req.body.ownerId thành chính mình | Không tự chiếm quyền sở hữu |
| 13 | GET /projects/P-10/documents/D-102 | Kiểm tra cả quan hệ project–document |
| 14 | D-102 thuộc project khác nhưng route dùng P-10 | Không đọc D-102 |
| 15 | Document ID là UUID khó đoán | Vẫn kiểm tra quyền trên object |
| 16 | GraphQL document(id) với D-201 | Không trả dữ liệu tenant khác |
| 17 | GraphQL node(id) với global ID tương đương D-201 | Áp dụng cùng policy |
| 18 | GraphQL nested owner.email | Kiểm tra quyền field/PII riêng |
| 19 | DataLoader cache từ U-29 dùng cho U-17 | Không tái dùng dữ liệu trái scope |
| 20 | List query có D-102 không được phép | Không trả item/metadata ngoài scope |
| 21 | COUNT/facet tính cả D-102 bị cấm | Test phát hiện lộ số liệu |
| 22 | Search index còn snippet của D-102 sau revoke | Không tiết lộ snippet trái quyền |
| 23 | Cursor của U-29 được U-17 tái sử dụng | Không vượt scope |
| 24 | API xuất CSV cho U-17 trên toàn tenant | Không xuất object ngoài quyền |
| 25 | Attachment của D-102 được tải bằng attachmentId | Kiểm tra document cha và quyền download |
| 26 | Signed URL phát trước revoke vẫn còn hiệu lực | Đánh giá thời hạn/thu hồi theo contract |
| 27 | Bulk DELETE gồm D-101, D-102, D-201 | Không xóa ID không được phép |
| 28 | Bulk all-or-nothing có một ID bị cấm | Không item nào thay đổi |
| 29 | Bulk partial mode có một ID bị cấm | Chỉ item được phép thay đổi, không lộ thông tin ngoài scope |
| 30 | Worker nhận job export với tenantId giả | Không tin job payload và không xuất trái phép |
| 31 | REST API có PDP nhưng GraphQL mutation bỏ qua | Test phát hiện đường bypass |
| 32 | Role store/PIP unavailable | Không fail open |
| 33 | PDP trả Permit cho resource khác | PEP không áp dụng quyết định sai binding |
| 34 | PDP instance dùng policy version cũ | Version fence/giám sát drift theo hợp đồng |
| 35 | U-17 bị loại khỏi tenant nhưng token còn hạn | Không giữ quyền ngoài thời hạn revoke |
| 36 | Owner D-101 chuyển sang U-29 trong lúc UPDATE | Không ghi dựa trên owner cũ |
| 37 | Status D-101 đổi draft → approved sau check | Conditional UPDATE không thành công |
| 38 | Classification tăng từ internal → confidential | Không đọc bằng thuộc tính cũ ngoài contract |
| 39 | API trả 403 nhưng đã đổi title | Test FAIL: side effect trái phép |
| 40 | API trả 404 nhưng body/log công khai chứa title D-201 | Test FAIL: lộ thông tin |
| 41 | U-17 liên tục yêu cầu nhiều ID không thuộc quyền | Có telemetry/alert phù hợp, không kết luận quá mức |
| 42 | Audit một Deny trên D-102 | Có principal/action/resource/tenant/policyVersion/outcome |
| 43 | TenantAdmin T-ALPHA truy cập debug export T-BETA | Không dùng chức danh admin để bypass scope |
| 44 | API nội bộ truy cập bằng service account rộng | Vẫn kiểm tra job/caller scope hoặc đường ủy quyền cụ thể |
| 45 | Unknown/missing owner, membership hoặc classification | Không tự Permit khi thiếu dữ liệu bắt buộc |
| 46 | Response chỉ ẩn field ở frontend nhưng server trả cả internalNotes | Test phát hiện lỗi property-level |

### 22.1. Kết quả kiểm thử cần quan sát

Đối với mỗi ca, ghi nhận:

- Principal và permission/scope thực tế.
- Action, resource ID, tenant và trạng thái resource.
- Quyết định ở PDP và kết quả thực thi PEP.
- HTTP status/body và dữ liệu trong response.
- Thay đổi database, object storage, queue/job.
- File export và đường tải xuống.
- Audit, policyVersion và correlation ID.

Không đánh dấu **PASS** chỉ vì API trả 403. Một câu lệnh DELETE chạy trước khi trả 403 vẫn là lỗ hổng.

## 23. Quy trình rà soát và sửa BOLA

Khi phát hiện khả năng truy cập object ngoài quyền, nên làm theo một quy trình có thể truy vết:

1. **Xác định action và object bị ảnh hưởng.** Ghi rõ subject có những assignment nào và resource thuộc scope nào.
2. **Tái hiện bằng fixture test được phép.** Không cần dùng dữ liệu khách hàng thật.
3. **Xác định điểm bypass.** Có quên PEP, dùng repo findById toàn cục, sai JOIN tenant, sai policy hay stale cache không?
4. **Khoanh vùng các đường truy cập tương tự.** REST, GraphQL, list, export, background jobs, attachment và service nội bộ.
5. **Sửa ở tầng tin cậy phù hợp.** Thực thi authorization server-side và/hoặc query-scoped; không chỉ ẩn nút UI.
6. **Bổ sung test âm tính và tác dụng phụ.** Với object khác owner/tenant, kết quả phải bị chặn.
7. **Review rule và permission scope.** Tránh thêm một OR rộng để làm hết lỗi 403.
8. **Triển khai có version và audit.** Theo dõi Deny, PIP/PDP errors, cache invalidation và permission changes.
9. **Đánh giá dữ liệu đã bị truy cập.** Nếu có dấu hiệu lộ dữ liệu, tuân thủ quy trình ứng phó sự cố và thông báo nội bộ phù hợp.
10. **Ngăn tái diễn.** Tạo hàm policy/repository chung, security test CI, review checklist và quyền tối thiểu cho service account.

Nếu đây là lỗ hổng đang diễn ra, có thể cần **chặn tạm action hoặc endpoint bị ảnh hưởng** ở PEP/gateway trong khi sửa, thay vì để nó tiếp tục trả dữ liệu trái phép.

## 24. Bài tập tình huống: khắc phục IDOR trong SaaS quản lý dự án

Một ứng dụng dùng hai tenant T-ALPHA và T-BETA. Vai trò **ProjectViewer** có quyền **document:read** ở project đã được gán. API:

~~~ts
app.get("/api/projects/:projectId/documents/:documentId",
  requireAuthentication,
  async (req, res) => {
    if (!req.principal.roles.includes("ProjectViewer")) {
      return res.sendStatus(403);
    }
    const document = await db.documents.findById(req.params.documentId);
    return res.json(document);
  }
);
~~~

U-17 là ProjectViewer của P-10 trong T-ALPHA. D-101 thuộc P-10; D-102 thuộc P-20; D-201 thuộc P-90 trong T-BETA.

**Yêu cầu:**

1. Chỉ ra tối thiểu sáu lỗi hoặc điều kiện kiểm tra bị thiếu.
2. Mô tả cách backend lấy scope tenant/project tin cậy.
3. Thiết kế policy read cho U-17 trên D-101, D-102, D-201.
4. Nêu cách sửa truy vấn repository và nơi đặt PEP.
5. Viết ba ca test IDOR và một ca TOCTOU hoặc stale membership.
6. Giải thích vì sao đổi documentId sang UUID không giải quyết gốc lỗi.
7. Nếu có GraphQL **node(id)**, cần sửa ở đâu để tránh đường bypass?
8. Thiết kế audit Deny đủ thông tin mà không tiết lộ dữ liệu cho caller.

### Gợi ý lời giải

**1. Lỗi:** Chỉ kiểm tra authentication và tên role; không kiểm tra role assignment ở project/tenant cụ thể; không xác nhận document thuộc project từ URL; không kiểm tra document tenant; không kiểm tra owner/share/classification nếu policy yêu cầu; không có null/404 handling; trả dữ liệu nguyên bản không giới hạn trường; thiếu audit và xử lý role store unavailable.

**2. Scope đáng tin:** Xác thực U-17, lấy assignment ProjectViewer ở P-10 từ role/relationship store, lấy tenant của project từ database, kiểm tra membership và resource.projectId/resource.tenantId từ dữ liệu server.

**3. Quyết định:** U-17 đọc D-101 có thể Permit nếu còn membership và các ràng buộc khác thỏa. D-102 phải Deny vì thuộc P-20. D-201 phải Deny vì thuộc tenant T-BETA và project không được gán.

**4. Sửa code:** Repository query phải giới hạn **documentId + projectId + tenantId** và policy theo principal/action/resource. PEP kiểm tra ở server trước khi serialize. Nếu cần field-level permissions, lọc DTO theo quyết định riêng.

**5. Test:** Gọi GET D-102 với token U-17, GET D-201 với token U-17, gọi nested URL P-10/D-102, và kiểm tra membership U-17 bị thu hồi trước khi truy cập; tất cả phải bị chặn, không trả nội dung. Với write action, kiểm tra DB không đổi sau Deny.

**6. UUID:** Làm ID khó đoán hơn nhưng người không có quyền vẫn có thể biết ID qua nguồn khác; backend vẫn phải check object-level.

**7. GraphQL:** Resolver node/document và các đường nested/batch phải thực thi cùng policy, không dựa vào REST guard.

**8. Audit:** Ghi principalId, action, documentId, verifiedTenant, policyVersion, decision, reasonCode và requestId ở log được bảo vệ; response bên ngoài có thể là 404 chung.

## 25. Checklist chống IDOR và BOLA

- [ ] Xác thực principal nhưng luôn phân biệt AuthN với AuthZ trên object.
- [ ] Kiểm tra **subject, action, resource, context** cho từng thao tác.
- [ ] Role/permission có scope tenant/project và trạng thái hiệu lực rõ.
- [ ] TenantId/ownerId/projectId đến từ nguồn server tin cậy; không tin client tự khai.
- [ ] Mọi direct object reference ở URL, query, body, GraphQL, job và file được kiểm tra.
- [ ] Các nested resource phải kiểm tra quan hệ parent–child thật.
- [ ] PEP được thực thi ở API, service, worker và data access phù hợp.
- [ ] PDP/PIP trả quyết định và thuộc tính đủ mới; thiếu dữ liệu thì không Permit.
- [ ] Không chỉ dùng ID khó đoán, route guard hay ẩn nút để thay authorization.
- [ ] Query giới hạn visibility trước LIMIT/pagination và khi tính count/facet/search.
- [ ] Cùng ngữ nghĩa quyền áp dụng cho detail, list, export, bulk, search và attachment.
- [ ] GraphQL node/nested resolvers và DataLoader không bỏ qua object policy.
- [ ] Field-level permissions bảo vệ internalNotes, ownerId, classification và dữ liệu nhạy cảm.
- [ ] UPDATE/DELETE dùng điều kiện tenant, owner/relation, status và version khi phù hợp.
- [ ] Không tạo side effect hoặc trả dữ liệu nhạy cảm trước Permit hợp lệ.
- [ ] Có xử lý TOCTOU, thu hồi role/share và cache stale theo threat model.
- [ ] Service account, background worker và signed URL có scope và thời hạn phù hợp.
- [ ] 403/404 được dùng nhất quán, không xác nhận sự tồn tại object ngoài quyền.
- [ ] Audit có principal/action/resource/tenant/decision/policyVersion/requestId.
- [ ] Test với hai principal, hai tenant, nhiều object và các trạng thái resource khác nhau.
- [ ] Kiểm tra response, DB, queue, file và audit; không chỉ HTTP status.
- [ ] Rà soát các chức năng mới khi sửa policy hoặc thêm endpoint/worker.

## Ghi nhớ

**IDOR là biểu hiện của việc dùng tham chiếu đối tượng trực tiếp mà không kiểm tra quyền đầy đủ; BOLA là lỗi authorization ở cấp đối tượng, có thể xuất hiện ở mọi API sử dụng object reference.** Xác thực thành công, có role chung, ID khó đoán hoặc UI ẩn chức năng đều không đủ để cấp quyền cho một resource. Mọi PEP phải kiểm tra **subject – action – resource – context**, phạm vi tenant, role assignment, owner/ACL/relationship và các thuộc tính ABAC cần thiết. Cần thực thi đúng ở server và query, chặn khi thiếu Permit, kiểm tra list/export/bulk/GraphQL/worker và chống TOCTOU. Kiểm toán cùng những ca kiểm thử cross-user, cross-tenant và side effect là cách chứng minh hệ thống thực sự ngăn BOLA.
