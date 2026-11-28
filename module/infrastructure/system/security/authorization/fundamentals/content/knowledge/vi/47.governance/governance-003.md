# Resource owner (bổ sung 2): quản trị trách nhiệm và chuyển giao quyền sở hữu

## 1. Mục tiêu và phạm vi

Trong chương **Governance** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **resource owner** là chủ thể hoặc vai trò được tổ chức xác định là người **chịu trách nhiệm đối với một tài nguyên**: xác định mục đích sử dụng, đề xuất hoặc phê duyệt quyền phù hợp, giám sát rủi ro, rà soát cấp quyền và bảo đảm vòng đời tài nguyên có người chịu trách nhiệm. Quyền sở hữu này cần phân biệt với quyền **quản trị kỹ thuật** và quyền **thực thi thao tác** tại từng request.

Bài **Resource owner (bổ sung 2)** tập trung vào những vấn đề nảy sinh khi hệ thống mở rộng: chủ sở hữu thay đổi, nhiều người cùng tham gia quản trị, quyền được ủy nhiệm, tài nguyên mồ côi, nhân sự rời tổ chức, dữ liệu nhiều tenant và yêu cầu kiểm toán.

Sau bài học, người học có thể:

- Phân biệt **business/data owner, technical custodian, resource creator, tenant administrator, policy owner** và người được cấp quyền truy cập.
- Mô tả quyền và trách nhiệm của owner mà **không tự động biến owner thành superuser**.
- Dùng subject – action – resource – context để kiểm tra RBAC, ABAC và quan hệ sở hữu ở server.
- Thiết kế vòng đời ownership, phê duyệt, **transfer**, **delegation**, thu hồi và xử lý owner không còn hoạt động.
- Ngăn **BOLA/IDOR**, sửa owner trái phép qua mass assignment, truy cập chéo tenant và tình huống TOCTOU khi chuyển giao.
- Xây dựng ma trận kiểm thử, audit event, số liệu governance và bài thực hành cho cơ chế ownership.

**Nguyên tắc:** “Tài nguyên của tôi” không đồng nghĩa “tôi có thể làm mọi hành động”. Quyết định cho phép vẫn phải dựa trên **danh tính đã xác thực, quyền hiện tại, quan hệ với tài nguyên, tenant và ngữ cảnh**.

## 2. Resource owner là ai?

Trong sản phẩm quản lý tài liệu, trường ownerId có thể biểu diễn người hiện được giao phụ trách một tài liệu. Ở cấp tổ chức, hệ thống production có thể có **service owner** hoặc **data owner** chịu trách nhiệm sử dụng dữ liệu và tuân thủ. Cùng từ “owner” nhưng **phạm vi trách nhiệm và quyền kỹ thuật không giống nhau**.

| Vai trò | Trách nhiệm chính | Không nên mặc định suy ra |
| --- | --- | --- |
| **Business/data owner** | Xác định mục đích sử dụng, phân loại, chia sẻ và ngoại lệ | Được đọc mọi dữ liệu nhạy cảm bằng tài khoản cá nhân |
| **Resource owner** | Chịu trách nhiệm tài nguyên cụ thể và rà soát quyền/vòng đời | Có thể bỏ qua RBAC/ABAC |
| **Technical custodian/operator** | Vận hành, sao lưu, giám sát, khôi phục | Có quyền quyết định ai được dùng dữ liệu |
| **Creator** | Người tạo đối tượng ban đầu | Mãi là owner dù đã chuyển giao |
| **Tenant administrator** | Quản trị tenant theo vai trò được giao | Được truy cập tenant khác hoặc vượt clearance |
| **Policy owner** | Chịu trách nhiệm yêu cầu và phiên bản policy | Có thể tự cấp credential quản trị cloud |
| **Reader/editor/consumer** | Sử dụng tài nguyên theo quyền hiện tại | Có thể chuyển ownership hoặc tự mở rộng quyền |

Một cá nhân có thể giữ nhiều vai trò, nhưng hệ thống nên **mô hình hóa và kiểm toán tách biệt** những vai trò ấy. Ví dụ một business owner có thể phê duyệt yêu cầu chia sẻ dữ liệu nhưng việc tự đọc dữ liệu vẫn phải qua quy định phân loại và nhu cầu công việc.

### 2.1. Resource owner trong OAuth 2.0 có cùng nghĩa không?

Trong mô hình OAuth, **resource owner** là thực thể có khả năng cấp quyền truy cập tới tài nguyên được bảo vệ (thường là người dùng cuối). Đây là thuật ngữ của giao thức, **không nhất thiết trùng** với trường ownerId của database hoặc người chịu trách nhiệm governance cho một dataset.

Ví dụ người dùng đồng ý cho ứng dụng đọc lịch cá nhân là hành vi cấp quyền theo OAuth; điều đó không có nghĩa ứng dụng được sửa mọi lịch thuộc tenant hay được bỏ qua authorization tại resource server. Khi dữ liệu do tổ chức kiểm soát, quy định quản trị còn có thể giới hạn ai được cấp consent và scope nào được chấp thuận.

## 3. Ownership là thuộc tính policy, không phải đặc quyền tuyệt đối

Xét ứng dụng SaaS có hai tenant:

- **Tenant A:** Alice là editor, Bob là viewer, Carol là editor, Dana là tenant admin.
- **Tenant B:** Mallory là editor, không có membership ở tenant A.
- **doc_A1:** tenant A, owner Alice, trạng thái active, classification internal.
- **doc_A2:** tenant A, owner Bob, trạng thái active, classification restricted.
- **doc_B1:** tenant B, owner Mallory.

Chính sách **minh họa**:

1. Subject phải được xác thực, tài khoản không bị đình chỉ và có **membership đang hoạt động** trong tenant thật của resource.
2. Access token/session phải có scope phù hợp; action do server xác định, không tin action trong request body.
3. Viewer được đọc tài liệu internal; editor được đọc và sửa tài liệu **mình sở hữu**; tenant admin có một số quyền quản trị trong tenant.
4. Tài liệu restricted đòi clearance phù hợp, **kể cả tenant admin**.
5. Tài liệu locked không được sửa hoặc chuyển owner; xóa đòi hỏi role và ngữ cảnh xác thực mạnh theo policy.
6. Chuyển quyền sở hữu là action riêng, không suy ra từ quyền sửa tiêu đề hoặc nội dung.

~~~mermaid
flowchart TD
    REQ[Request: subject / action / resourceId] --> AUTHN[Xác minh token hoặc session]
    AUTHN --> LOAD[Tải resource và tenant thật tại server]
    LOAD --> MEM[Tải membership / role / clearance]
    MEM --> DEC{PDP đánh giá policy}
    DEC -->|DENY| NO[Không thực hiện nghiệp vụ]
    DEC -->|PERMIT| CHECK[Kiểm tra state / ownership version]
    CHECK --> TX[Thực thi với transaction phù hợp]
    TX --> LOG[Audit và response]
~~~

Mô hình logic tổng quát của ví dụ:

~~~text
PERMIT(subject, action, resource, context)
  = authenticated(subject)
    AND membershipActive(subject, resource.tenantId)
    AND scopeAllows(subject, action)
    AND roleAllows(subject.role, action)
    AND objectRuleAllows(subject, resource, action)
    AND attributesAllow(subject, resource, context)
~~~

Đây là công thức của **policy minh họa**, không phải thuật toán áp dụng cứng cho mọi ứng dụng. Nếu có ngoại lệ, phải đặc tả và kiểm thử riêng, không để nhánh mặc định cho phép.

### 3.1. Ba nhầm lẫn cần tránh

**Owner không đồng nghĩa creator.** Alice có thể đã tạo doc_A1; sau khi transfer, Carol trở thành owner. Audit vẫn giữ createdBy là Alice, nhưng quyền dựa trên ownership phải xét **owner hiện hành**.

**Owner không đồng nghĩa tenant admin.** Alice sở hữu một tài liệu của tenant A nhưng không thể gán role cho Bob, xóa tenant hoặc xem tài liệu tenant B. Dana quản trị tenant A nhưng không mặc nhiên vượt điều kiện clearance.

**Owner không luôn được xóa.** Tài liệu đang chịu legal hold, retention hoặc chính sách bảo toàn chứng cứ có thể không được sửa/xóa ngay cả bởi owner. Quyền nghiệp vụ và nghĩa vụ tuân thủ phải cùng được xét.

### 3.2. Không tin thuộc tính owner do client khai

Các field ownerId, tenantId, role, isOwner gửi từ client **không phải bằng chứng cấp quyền**. Client có thể gửi **ý định** chuyển owner qua newOwnerId; server vẫn phải xác minh principal, tài nguyên thật và người nhận.

Ví dụ body cập nhật trái phép:

~~~json
{
  "title": "Báo cáo tháng",
  "ownerId": "attacker-user",
  "tenantId": "tenant_B"
}
~~~

Backend không được dùng toàn bộ body để ghi vào document. Hãy dùng **allowlist field theo action**, và chỉ hỗ trợ thay owner qua endpoint/service có kiểm tra transfer riêng. Điều này chống mass assignment và sửa tenant bằng tham số.

## 4. Trách nhiệm governance trong vòng đời tài nguyên

| Giai đoạn | Việc của owner | Kiểm soát kỹ thuật |
| --- | --- | --- |
| **Tạo** | Xác định mục đích, owner đầu tiên, tenant và phân loại | Gán owner hợp lệ theo dữ liệu server; ngăn giả mạo tenant |
| **Cấp truy cập** | Đề xuất hoặc duyệt người có nhu cầu và thời hạn | ACL/policy theo least privilege, không cấp vượt quyền người phê duyệt |
| **Sử dụng** | Theo dõi ngoại lệ, chất lượng và rủi ro dữ liệu | Enforcement ở server tại từng request, audit |
| **Rà soát định kỳ** | Chứng nhận quyền cần thiết, loại quyền không còn dùng | Access review/attestation và quy trình thu hồi |
| **Chuyển owner** | Bàn giao trách nhiệm và quy trình liên quan | Kiểm tra recipient, transfer approval, audit |
| **Offboarding** | Chọn người kế nhiệm và thu hồi delegation cũ | Reassignment trong đúng tenant và SLA thu hồi |
| **Lưu trữ/xóa** | Xác định retention và yêu cầu pháp lý | Legal hold, retention, xóa theo policy |

### 4.1. RACI cho trách nhiệm owner

RACI phân biệt người **thực hiện** (Responsible), **chịu trách nhiệm cuối cùng** (Accountable), được **tham vấn** (Consulted) và được **thông báo** (Informed):

| Quyết định | Resource owner | Tenant admin | Security/policy owner | Platform operator |
| --- | --- | --- | --- | --- |
| Phân loại tài liệu | A/R | I | C | I |
| Đề xuất chia sẻ bên ngoài | R | A nếu cần approval | C | I |
| Thay đổi policy quyền cấp tenant | C | R | A | I |
| Cấu hình backup/storage | C | I | C | A/R |
| Transfer owner rủi ro cao | R | A | C | I |
| Xử lý tài nguyên không còn owner hợp lệ | C khi có thể | A/R | C | I |

Đây là **bảng ví dụ**, mỗi tổ chức cần phân công một bên Accountable rõ ràng theo loại quyết định. Không để nhãn “owner” mơ hồ khiến mọi người tưởng bên khác sẽ duyệt quyền.

## 5. Quy trình chuyển giao ownership an toàn

Đổi owner ảnh hưởng đến quyền trên object, thông báo, nghĩa vụ governance, các quyền đã ủy nhiệm và cache. Vì vậy **transfer** phải là action nhạy cảm riêng, không phải sửa một field bất kỳ.

### 5.1. Bảy bước chuẩn

1. **Khởi tạo:** principal có quyền yêu cầu chuyển tài nguyên từ owner hiện tại sang owner mới.
2. **Xác minh:** server kiểm tra principal, tenant thật, membership/role hiện tại, scope và policy documents:transfer_owner.
3. **Kiểm tra recipient:** người nhận còn hoạt động, thuộc đúng tenant, có vai trò/năng lực chịu trách nhiệm, có clearance nếu cần.
4. **Xem xét rủi ro:** tài liệu restricted, legal hold, tài nguyên production hoặc transfer sang bộ phận khác có thể cần MFA/phê duyệt độc lập.
5. **Chống race:** cập nhật owner khi record còn khớp owner/version đã xét, qua transaction, optimistic lock hoặc cơ chế nhất quán thích hợp.
6. **Điều chỉnh quyền liên quan:** xử lý delegation, các grant sinh ra từ quan hệ owner, cache PERMIT và thông tin membership.
7. **Audit/thông báo:** lưu actor, owner trước/sau, tenant, object, policy version, approval và thời điểm; thông báo bên liên quan.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant API as API / PEP
    participant PDP as PDP
    participant DB as Database
    participant AU as Audit
    U->>API: POST transfer-owner(resourceId, newOwnerId)
    API->>DB: Tải resource và membership
    API->>PDP: Check transfer_owner(subject, resource, context)
    PDP-->>API: PERMIT hoặc DENY
    alt PERMIT và recipient hợp lệ
        API->>DB: Update có điều kiện owner/version
        DB-->>API: Success hoặc conflict
        API->>AU: Ghi sự kiện trước/sau và requestId
        API-->>U: Success hoặc 409
    else DENY hoặc thuộc tính thiếu
        API-->>U: 403 / 404 / lỗi an toàn
    end
~~~

### 5.2. Ma trận quyết định chuyển owner

| Yêu cầu | Kỳ vọng theo policy ví dụ |
| --- | --- |
| Alice chuyển doc_A1 sang Carol (editor A đang hoạt động) | PERMIT nếu đủ scope, MFA/approval và tài liệu active |
| Alice chuyển doc_A1 sang Mallory của tenant B | DENY do khác tenant |
| Bob viewer cố chuyển owner của doc_A1 | DENY |
| Alice cố chuyển doc_A2 thuộc Bob | DENY nếu không có quyền ngoại lệ |
| Dana là admin nhưng thiếu clearance cho tài liệu restricted | DENY theo điều kiện ABAC |
| Resource bị locked hoặc legal hold | DENY transfer theo policy |
| Hai request transfer đồng thời cùng owner/version cũ | Chỉ một được cập nhật; request còn lại conflict |
| Người nhận bị khóa hoặc membership hết hiệu lực | DENY |

**Sau chuyển giao, owner cũ còn quyền gì?** Quyền sinh ra **chỉ từ quan hệ owner** phải mất hiệu lực theo chính sách hiện tại. Những quyền **độc lập** từ role hoặc ACL, nếu còn, phải được rà soát. Không ngầm giữ đặc quyền owner cho người tạo hoặc owner cũ.

## 6. Ví dụ thực thi chuyển owner an toàn ở backend

Ví dụ TypeScript dưới đây mô tả **policy evaluation thuần** cho hành động transfer. Dữ liệu đã được chuẩn hóa từ token/phiên xác thực và cơ sở dữ liệu server; các kiểu TypeScript **không thay thế kiểm tra schema runtime** ở ranh giới request.

~~~ts
type Role = "viewer" | "editor" | "tenant_admin";
type Classification = "internal" | "restricted";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  suspended: boolean;
  scopes: ReadonlySet<string>;
};
type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  clearance: Classification;
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  ownerVersion: number;
  state: "active" | "locked" | "archived";
  classification: Classification;
  legalHold: boolean;
};
type TransferContext = {
  recentMfa: boolean;
  approvedSensitiveTransfer: boolean;
};
type Decision = { effect: Effect; reason: string };

function canTransferOwner(
  actor: Principal,
  actorMember: Membership | null,
  recipient: Membership | null,
  doc: Document | null,
  ctx: TransferContext
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor || !actorMember || !recipient || !doc || !ctx) {
    return deny("MISSING_ATTRIBUTES");
  }
  if (!actor.id || !doc.id || !doc.tenantId || !doc.ownerId ||
      typeof actor.scopes?.has !== "function") {
    return deny("INVALID_INPUT");
  }
  if (typeof actor.suspended !== "boolean" ||
      typeof actorMember.active !== "boolean" ||
      typeof recipient.active !== "boolean") {
    return deny("INVALID_ATTRIBUTES");
  }
  if (actor.suspended || !actorMember.active || !recipient.active) {
    return deny("INACTIVE_IDENTITY");
  }
  if (actorMember.userId !== actor.id ||
      actorMember.tenantId !== doc.tenantId ||
      recipient.tenantId !== doc.tenantId ||
      !recipient.userId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  if (!actor.scopes.has("documents:transfer_owner")) {
    return deny("MISSING_SCOPE");
  }
  if (doc.state !== "active" || doc.legalHold !== false) {
    return deny("RESOURCE_NOT_TRANSFERABLE");
  }
  if (!["editor", "tenant_admin"].includes(recipient.role)) {
    return deny("RECIPIENT_NOT_ELIGIBLE");
  }
  if (doc.classification === "restricted") {
    if (actorMember.clearance !== "restricted" ||
        recipient.clearance !== "restricted" ||
        ctx.approvedSensitiveTransfer !== true) {
      return deny("SENSITIVE_RESOURCE_REQUIREMENTS");
    }
  } else if (doc.classification !== "internal") {
    return deny("UNKNOWN_CLASSIFICATION");
  }
  if (ctx.recentMfa !== true) return deny("STEP_UP_REQUIRED");

  const currentOwner = doc.ownerId === actor.id &&
    actorMember.role === "editor";
  const tenantAdmin = actorMember.role === "tenant_admin";
  if (!currentOwner && !tenantAdmin) {
    return deny("ACTOR_NOT_AUTHORIZED_TO_TRANSFER");
  }
  if (recipient.userId === doc.ownerId) {
    return deny("NO_OWNER_CHANGE");
  }
  return { effect: "PERMIT", reason: "TRANSFER_RULE_MATCH" };
}
~~~

**Giả định của ví dụ:** editor chỉ được chuyển tài liệu mình sở hữu; tenant admin có đường quản trị nhưng vẫn phải đáp ứng scope, clearance và MFA. Tài liệu restricted còn cần approval độc lập. Mọi thay đổi thực tế cần mô hình policy cụ thể của tổ chức; ví dụ không phải thư viện authorization sản xuất có thể dùng ngay.

### 6.1. API và kiểm soát cập nhật

Nên có endpoint tách biệt:

~~~http
POST /api/tenants/tenant_A/documents/doc_A1/transfer-owner
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "newOwnerId": "carol",
  "expectedOwnerVersion": 7
}
~~~

Server không nhận role, tenant, trạng thái membership hoặc boolean approved từ body làm bằng chứng phân quyền. Luồng xử lý nên:

1. Xác minh token/session và tạo principal tin cậy.
2. Validate ID và payload theo allowlist.
3. Tải document cùng tenant thật, owner hiện tại và version; tải membership của actor/recipient từ DB hoặc nguồn chính thức.
4. Tra cứu approval đã được cấp từ hệ thống đáng tin nếu transfer cần approval; không tin cờ do client tự gửi.
5. Kiểm tra policy với dữ liệu hiện tại; nếu dependency không có kết quả tin cậy thì **không cho phép**.
6. Cập nhật có điều kiện với version/owner cũ; nếu dữ liệu thay đổi giữa lúc đọc và ghi thì trả conflict, không áp dụng quyền đã cũ.
7. Ghi audit/outbox và phát thông báo có kiểm soát.

### 6.2. Optimistic locking chống chuyển giao đồng thời

SQL minh họa, cú pháp RETURNING áp dụng cho hệ quản trị như PostgreSQL:

~~~sql
UPDATE documents
SET owner_id = :new_owner_id,
    owner_version = owner_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :expected_current_owner_id
  AND owner_version = :expected_owner_version
  AND state = 'active'
  AND legal_hold = FALSE
RETURNING id, tenant_id, owner_id, owner_version;
~~~

**Ý nghĩa:** chỉ cập nhật khi tài liệu vẫn ở đúng tenant, owner, version và trạng thái đã kiểm tra. Không có hàng được cập nhật thì server cần phân biệt resource không tồn tại/không thể nhìn thấy với version conflict theo hợp đồng API, tránh tiết lộ dữ liệu. Các tham số phải được bind qua prepared statement, không nối SQL bằng dữ liệu client.

Đây **chỉ là điều kiện cập nhật**, không thay thế kiểm tra quyền. Với hệ thống yêu cầu nhất quán mạnh, hãy thực hiện phần đọc dữ liệu liên quan, kiểm tra eligibility/approval, cập nhật document và ghi outbox audit trong **transaction** với mức cô lập/khóa phù hợp. Cần cân nhắc việc membership ở hệ thống ngoài DB có thể thay đổi trong khi transaction đang chạy; version, conditional write hoặc revalidation là các cách xử lý tùy kiến trúc.

### 6.3. Không có side effect khi DENY

Khi policy trả DENY hoặc không có quyết định tin cậy vì timeout/PIP lỗi:

- Không cập nhật owner, ACL hoặc tenant.
- Không tạo domain event thông báo chuyển giao thành công.
- Không đưa task chuyển owner vào queue thực thi.
- Không cấp quyền dữ liệu cho recipient hay giữ quyền owner cũ do cơ chế fallback.
- Có thể **ghi audit sự kiện từ chối** với reason code đã được chuẩn hóa; audit DENY khác với side effect nghiệp vụ.

## 7. Delegation: ủy quyền mà không chuyển trách nhiệm owner

**Transfer** chuyển người chịu trách nhiệm; **delegation** cho một subject khác làm **một số hành động** trong phạm vi và thời gian xác định, trong khi accountable owner **không đổi**.

Ví dụ Alice phụ trách doc_A1 và cho Carol quyền review trong một tuần. Điều đó không làm Carol thành owner của tài liệu, không cho Carol chuyển tiếp quyền nếu policy không cho và không cấp quyền xem doc_B1 của tenant khác.

| Thuộc tính delegation | Câu hỏi cần có |
| --- | --- |
| Grantor | Ai cấp và có quyền cấp action đó không? |
| Grantee | Ai nhận quyền, membership còn hoạt động không? |
| Resource/tenant | Đúng object và tenant nào? |
| Allowed actions | Read, comment, update hay approve? |
| Conditions | Classification, purpose, trạng thái, MFA, thiết bị? |
| Validity | Bắt đầu, hết hạn, có thể thu hồi trước hạn không? |
| Re-delegation | Người nhận có được ủy quyền tiếp không? |
| Approval/audit | Quyết định nào đã cho phép grant và ai review? |

Ví dụ bản ghi quan hệ:

~~~json
{
  "grantId": "grant_781",
  "tenantId": "tenant_A",
  "resourceId": "doc_A1",
  "grantorId": "alice",
  "granteeId": "carol",
  "actions": ["documents:read", "documents:comment"],
  "expiresAt": "2027-01-15T10:00:00Z",
  "revokedAt": null,
  "delegationVersion": 3
}
~~~

Khi server kiểm tra request của Carol, nó phải xác minh **token của Carol**, membership, tenant thật, quyền được ủy nhiệm, thời hạn, trạng thái revoke, classification và các điều kiện chung. Không được coi việc có grantId trong body là đủ quyền.

**Không tự động tăng quyền:** owner có quyền đọc không nhất thiết có quyền cấp read cho mọi người. Quyền cấp grant phải là action riêng, ví dụ documents:grant_access; grant không thể vượt phạm vi mà policy cho phép chủ thể ủy nhiệm.

### 7.1. Delegation sau transfer và offboarding

Khi owner đổi, delegation do owner cũ cấp phải được **rà soát hoặc vô hiệu hóa** theo policy. Nếu các grant phụ thuộc vào tư cách owner cũ, cần thu hồi hoặc re-approve; nếu grant là quyền được tenant admin duyệt độc lập, xử lý theo chính sách rõ ràng thay vì xóa tùy tiện.

Khi grantor rời tổ chức, kiểm tra mọi grant còn sống, owner assignment và access review. Tránh để grant sống vô hạn chỉ vì access token của grantee vẫn còn hạn.

## 8. Owner mồ côi và quy trình offboarding

Tài nguyên **orphaned** không có owner hợp lệ: owner bị xóa/khóa, membership mất hiệu lực, nhóm quản lý không còn tồn tại hoặc owner không còn thuộc tenant. Đây là rủi ro governance vì quyền tiếp tục tồn tại mà không có người chịu trách nhiệm.

### 8.1. Quy trình phát hiện và xử lý

1. **Phát hiện:** đối soát ownerId với identity directory, membership tenant, trạng thái nhóm và resource inventory.
2. **Phân loại:** phân biệt owner tạm vắng, inactive, đã rời tổ chức, resource hết vòng đời và lỗi đồng bộ.
3. **Hạn chế rủi ro:** chặn action cấp quyền/chuyển giao không hợp lệ, thu hồi delegation theo chính sách; không tự mở truy cập.
4. **Chọn người thay thế:** dùng chủ thể đủ điều kiện trong tenant, xác định accountable owner được cấp quyền phê duyệt.
5. **Phê duyệt/chuyển giao:** tạo yêu cầu có reason, approval và version; không tự gán tài nguyên nhạy cảm cho admin toàn quyền.
6. **Xác minh:** rà soát ACL, retention, export jobs, policy và cache; ghi audit bàn giao trách nhiệm.
7. **Theo dõi:** báo cáo ownerless resources và trường hợp quá hạn tới nhóm governance.

Trong mô hình có **group owner**, phải xác định nhóm nào chịu trách nhiệm, cách kiểm tra nhóm còn hoạt động và ai có quyền hành động thay mặt nhóm. Owner là group không mặc định cho mọi thành viên được đọc dữ liệu; quyền truy cập vẫn theo policy và scope.

### 8.2. Không sửa lịch sử audit

Khi nhân viên nghỉ việc, không thay actor trong lịch sử audit thành người mới. Giữ ID lịch sử theo chính sách lưu trữ và quyền riêng tư; cập nhật **current owner** trong tài nguyên, đồng thời ghi event transfer chứa old/new owner và người phê duyệt.

## 9. Lập chính sách governance và rà soát quyền

Một policy ownership-governance cần nêu ít nhất:

- Loại resource nào bắt buộc có owner, owner là user hay group, số owner hợp lệ và phân cấp tenant.
- Ai được assign, transfer, delegate, revoke; rule RBAC/ABAC/clearance nào luôn áp dụng.
- Cách xử lý creator, admin, service account và tài nguyên dùng chung.
- Hành động nào cần MFA/approval độc lập; approval hết hạn hoặc policy version đổi thì sao.
- Thời gian tối đa để phát hiện/sửa owner mồ côi và hoàn thành offboarding.
- Kỳ access review, bằng chứng, audit retention và đường escalation.
- Quy tắc legal hold, data retention và trạng thái archived/locked.

### 9.1. Access review và attestation

Owner cần định kỳ rà soát **ai có quyền gì, trên tài nguyên nào và vì lý do gì**, bao gồm cả ACL, delegation và quyền theo nhóm. Một lần nhấn “Review completed” không tự chứng minh đúng đắn; bằng chứng nên chứa quyền hiện tại, grant được xác nhận, grant bị thu hồi, reviewer, policy version và thời điểm.

Ở tài nguyên nhạy cảm, có thể yêu cầu reviewer độc lập hoặc đối chiếu bộ phận quản lý dữ liệu. Khi owner không phản hồi trước hạn, cần escalation và biện pháp an toàn theo policy, không kéo dài grant vô thời hạn.

### 9.2. Chỉ số governance

| Chỉ số | Câu hỏi |
| --- | --- |
| Tỷ lệ resource có owner hợp lệ | Có tài nguyên không ai chịu trách nhiệm không? |
| Số resource orphaned và tuổi tồn đọng | Offboarding/reassignment có chậm không? |
| Thời gian hoàn tất transfer | Workflow tắc ở approval hay kiểm tra recipient? |
| Grant/delegation hết hạn nhưng còn hiệu lực | Có lỗi revoke hoặc cache không? |
| Tỷ lệ review quá hạn | Owner có thực sự rà soát quyền không? |
| Số sự kiện owner change bất thường | Có mass transfer hoặc escalation không? |
| Tỷ lệ DENY vì cross-tenant/owner mismatch | Ranh giới quyền có bị thử vượt không? |
| Độ trễ thu hồi owner-based privilege | Người mất owner còn quyền bao lâu? |

Đừng chỉ tìm cách giảm tỷ lệ DENY. Một hệ thống **từ chối đúng** trước truy cập trái phép là kết quả bảo mật tốt; cần phân biệt DENY hợp lệ với lỗi dependency bằng reason code và tracing.

## 10. Kiểm thử quyền và governance của resource owner

Một unit test cho hàm chuyển owner là chưa đủ: endpoint có thể quên gọi policy, truy vấn sai tenant, cập nhật trước khi check hoặc dùng cache PERMIT cũ. Cần kiểm thử cả **PDP**, **PEP**, database và các đường truy cập phụ như list, export, job và API nội bộ.

### 10.1. Ma trận tình huống

Fixture mặc định: tài khoản Alice còn hoạt động, editor của tenant A, hiện sở hữu doc_A1 active/internal. Carol là editor cùng tenant, còn hoạt động và đủ điều kiện nhận ownership; token của Alice có scope transfer và MFA gần đây. Tất cả dữ liệu thuộc tính được lấy từ nguồn server đáng tin.

| # | Thay đổi so với fixture hợp lệ | Kết quả | Điều cần chứng minh |
| --- | --- | --- | --- |
| 1 | Không thay đổi, Alice chuyển doc_A1 cho Carol | **PERMIT**, owner đổi đúng một lần | Luồng chuyển hợp lệ |
| 2 | Alice chuyển doc_A1 cho Mallory ở tenant B | **DENY** | Cách ly tenant |
| 3 | Alice chuyển doc_A2 mà Bob là owner | **DENY** | Quyền theo object |
| 4 | Bob viewer thử chuyển doc_A1 | **DENY** | Role và owner check |
| 5 | Alice thiếu scope transfer | **DENY** | Scope không được bỏ qua |
| 6 | Membership của Alice inactive | **DENY** | Trạng thái subject hiện tại |
| 7 | Carol bị khóa/membership inactive | **DENY** | Recipient hợp lệ |
| 8 | Recipient là viewer, không đủ điều kiện làm owner | **DENY** | Role recipient |
| 9 | doc_A1 bị locked | **DENY** | ABAC trạng thái |
| 10 | doc_A1 bị legal hold | **DENY** | Nghĩa vụ retention |
| 11 | doc_A1 restricted, thiếu clearance hoặc approval | **DENY** | Phân loại, phê duyệt |
| 12 | MFA không còn gần đây | **DENY** | Step-up authentication |
| 13 | Hai transfer đồng thời, cùng ownerVersion ban đầu | Một thành công, một conflict | Chống race |
| 14 | Request cập nhật title chứa ownerId và tenantId giả | Không đổi ownership/tenant | Ngăn mass assignment |
| 15 | Alice đã transfer cho Carol, sau đó thử update theo quyền owner | **DENY** nếu chỉ còn quyền dựa vào ownership cũ | Không giữ quyền owner cũ |
| 16 | PIP/PDP lỗi hoặc thiếu thuộc tính cần thiết | Không cấp quyền; không có transfer side effect | Fail closed |
| 17 | Transfer không được phép nhưng API trả lỗi | DB và outbox nghiệp vụ không đổi | Enforcement trước side effect |
| 18 | Offboarding owner cũ, sau reassignment | Có owner hợp lệ và audit nguyên vẹn | Governance vòng đời |

**Cách đọc test:** trước khi khẳng định cross-tenant bị chặn, hãy chứng minh cùng principal/action/resource type có một trường hợp PERMIT và chỉ thay tenant hoặc recipient. Nếu token vừa thiếu scope vừa sai tenant, test DENY không đủ chứng minh ranh giới tenant.

### 10.2. Unit test cho quyết định policy

Ví dụ Vitest/Jest, các helper là fixture giả định của dự án:

~~~ts
it("denies transferring a document to another tenant", () => {
  const fixture = validTransferFixture();
  // Các thuộc tính khác vẫn hợp lệ để cô lập kiểm tra tenant.
  fixture.recipient.tenantId = "tenant_B";

  const decision = canTransferOwner(
    fixture.actor,
    fixture.actorMember,
    fixture.recipient,
    fixture.document,
    fixture.context
  );

  expect(decision.effect).toBe("DENY");
  expect(decision.reason).toBe("TENANT_OR_MEMBERSHIP_MISMATCH");
});
~~~

Trong một case khác, giữ tenant đúng nhưng chuyển owner của tài liệu thuộc người khác; assert lý do là ACTOR_NOT_AUTHORIZED_TO_TRANSFER. Nếu cùng lúc thiếu scope, test có thể từ chối vì MISSING_SCOPE và không phát hiện lỗi object-level.

### 10.3. Integration test qua HTTP và database

Để chứng minh PEP thực sự thực thi policy, gửi request qua middleware xác thực/authorization thật, dùng DB test riêng và token thử nghiệm hợp lệ:

~~~ts
it("does not update ownership or emit a success event on DENY", async () => {
  const h = await createIntegrationHarness();
  try {
    const token = await h.tokenFor("bob", {
      scopes: ["documents:transfer_owner"]
    });
    const before = await h.db.documents.find("doc_A1");
    const eventsBefore = await h.events.count("DocumentOwnerChanged");

    const response = await h.http
      .post("/api/tenants/tenant_A/documents/doc_A1/transfer-owner")
      .set("Authorization", "Bearer " + token)
      .send({ newOwnerId: "carol", expectedOwnerVersion: before.ownerVersion });

    expect(response.status).toBe(403);
    expect(await h.db.documents.find("doc_A1")).toEqual(before);
    expect(await h.events.count("DocumentOwnerChanged"))
      .toBe(eventsBefore);
  } finally {
    await h.close();
  }
});
~~~

Đây là **mã minh họa harness**, không phải mã chạy độc lập: cần hiện thực createIntegrationHarness, cấp token bằng khóa thử nghiệm và kết nối DB riêng. Nếu request bị từ chối, hệ thống **vẫn có thể ghi audit DENY**; điều bị cấm là phát domain event chuyển giao thành công hoặc sửa ownership khi chưa có quyền.

### 10.4. Kiểm thử sau transfer

Sau khi Carol nhận doc_A1:

1. Query server phải trả currentOwnerId là Carol, version tăng và createdBy vẫn là Alice.
2. Với quyền owner-based, Carol có thể được thao tác theo policy còn Alice bị từ chối; các quyền role/ACL độc lập của Alice phải được đánh giá riêng.
3. Các grant theo owner cũ phải được thu hồi/re-approve theo quy tắc, kể cả grant nằm trong cache.
4. List, search, download, export và background job không được tiếp tục dùng owner cũ nếu kết quả đó cấp quyền quá rộng.
5. Audit liên kết transferId, actor, old/new owner, tenant, object và quyết định; không ghi token thô.

Đặt **SLA hiệu lực quyền** cho quyền bị thu hồi. Nếu hệ thống dùng eventual consistency, test phải phản ánh giới hạn được công bố chứ không mặc định mọi cache cập nhật tức thì. Với tài nguyên nhạy cảm, chọn cơ chế revalidation/invalidating phù hợp để tránh quyền owner cũ còn hiệu lực quá lâu.

## 11. Bài thực hành: quản trị owner của tài liệu đa tenant

**Bối cảnh:** hệ thống có tenant A và B; Alice, Bob, Carol, Dana, Mallory và ba tài liệu đã mô tả. Ứng dụng phân quyền theo subject, action, resource, context; quyền phải được thực thi tại server.

**Nhiệm vụ:**

1. Viết tài liệu quy định **owner**, **creator**, **tenant admin** và **data owner** khác nhau ở đâu. Xác định ai Accountable cho việc rà soát quyền tài liệu restricted.
2. Thiết kế API chuyển owner riêng; payload chỉ nhận newOwnerId và expectedOwnerVersion. Kiểm tra role, scope, MFA, membership và tenant từ nguồn server.
3. Viết policy cho owner hiện hành hoặc tenant admin được chuyển owner nội bộ tenant, nhưng tài liệu locked/legal hold hoặc recipient không đủ điều kiện bị từ chối.
4. Cài đặt cập nhật owner theo optimistic locking, cùng transaction/outbox cho sự kiện nghiệp vụ. Thử hai request đồng thời.
5. Tạo delegation cho Carol chỉ được comment trên doc_A1 trong thời hạn xác định, có revoke. Chứng minh delegation không cấp quyền transfer hoặc truy cập doc_B1.
6. Giả lập Alice rời tổ chức; thiết kế quy trình xử lý tài nguyên orphaned và các delegation do Alice cấp, có approval và audit.
7. Viết ít nhất 12 test với cả PERMIT và DENY, bao gồm cross-tenant, thiếu scope, mass assignment, owner cũ, thiếu clearance và dữ liệu bị lỗi.
8. Tạo báo cáo governance gồm tài nguyên không có owner hợp lệ, review quá hạn, transfer gần đây, grant đã hết hạn nhưng chưa thu hồi.

**Tiêu chí đạt:** không còn đường sửa owner qua endpoint cập nhật thông thường; chuyển giao trái quyền không làm đổi database; recipient phải hợp lệ trong đúng tenant; owner cũ không còn đặc quyền dựa trên owner sau chuyển giao; không có grant vượt thời hạn hoặc policy; thao tác được phép có audit và dữ liệu đúng.

### Câu hỏi tự kiểm tra

**1. Creator và current owner khác nhau có phải lỗi dữ liệu không?** Không. Sau chuyển giao, creator là thuộc tính lịch sử, còn current owner phản ánh trách nhiệm/quan hệ hiện tại.

**2. Owner sở hữu tài liệu có được xóa khi legal hold đang hiệu lực không?** Không theo policy minh họa; nghĩa vụ lưu giữ có thể chặn cả owner và admin.

**3. Alice gửi PATCH để đổi ownerId sang chính mình thì server phải làm gì?** Không dùng field do client gửi để thay quan hệ sở hữu. Cần endpoint transfer với kiểm tra quyền và recipient riêng.

**4. Vì sao chuyển owner cần chống race?** Hai request có thể cùng dựa trên owner/version cũ. Không kiểm tra điều kiện ghi có thể làm một request ghi đè kết quả đã được quyết định sau.

**5. Delegation có làm người nhận thành owner không?** Không. Delegation là quyền hành động có phạm vi/điều kiện/thời hạn; trách nhiệm owner chỉ thay khi có transfer hợp lệ.

**6. Khi owner bị khóa, có nên tự gán toàn bộ tài liệu cho super-admin không?** Không mặc định. Cần quy trình reassignment trong đúng tenant, eligibility, approval và audit để tránh mở quyền diện rộng.

**7. Một token còn hạn có bảo đảm quyền owner vẫn hợp lệ không?** Không. Token xác thực danh tính/scope theo thiết kế nhưng owner, membership hoặc delegation có thể đã thay đổi; backend cần kiểm tra dữ liệu hiệu lực hiện tại theo chính sách thu hồi.

## 12. Tổng kết

**Resource owner** là người chịu trách nhiệm với tài nguyên nhưng **không phải một lối tắt bỏ qua authorization**. Governance tốt yêu cầu phân biệt owner với creator, admin và policy owner; quản lý vòng đời từ tạo, cấp quyền, rà soát, chuyển giao, ủy nhiệm, offboarding đến lưu trữ/xóa. Ở mỗi thao tác, server phải áp dụng RBAC/ABAC, tenant boundary, quan hệ ownership và context hiện hành. Transfer và delegation cần action riêng, dữ liệu tin cậy, kiểm soát concurrency, audit và bộ test chống BOLA/IDOR. Điều quan trọng không chỉ là có trường ownerId mà là **luôn có người chịu trách nhiệm rõ ràng và không có quyền vượt quá chính sách**.

### Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền phía server, deny by default và least privilege.
- [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — rủi ro truy cập sai object.
- [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/final) — mô hình thuộc tính trong phân quyền.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — các nhóm kiểm soát như Account Management, Access Enforcement và Least Privilege.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) — định nghĩa resource owner trong bối cảnh giao thức OAuth.
