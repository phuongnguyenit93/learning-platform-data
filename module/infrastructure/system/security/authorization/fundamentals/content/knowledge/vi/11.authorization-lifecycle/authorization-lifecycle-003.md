# Provision permission: cấp quyền theo vòng đời authorization

Một nhân viên mới vào dự án P-17 cần đọc báo cáo trong hai ngày để hoàn thành việc bàn giao. Quản lý muốn cấp quyền `report.read` trên **P-17** cho người đó. Nếu thao tác cấp quyền chỉ đơn giản là cập nhật `role = "admin"`, nhân viên có thể đọc, sửa và xuất dữ liệu ở nhiều dự án khác, vượt xa nhu cầu ban đầu.

**Provision permission** là quá trình **tạo và kích hoạt một quyền được cấp** (*permission grant*) cho một chủ thể dựa trên yêu cầu và chính sách hợp lệ. Đây là một giai đoạn quan trọng trong *authorization lifecycle* (vòng đời phân quyền): yêu cầu, xem xét, cấp, sử dụng, rà soát, gia hạn và thu hồi quyền.

Một hệ thống an toàn phải kiểm tra **ai được phép cấp quyền, cấp cho ai, action nào, trên resource nào, trong tenant nào, với điều kiện và thời hạn nào**. Việc cấp quyền tự nó là **một action nhạy cảm**, cần được phân quyền tại server và ghi dấu kiểm toán.

## 1. Phân biệt cấp quyền và kiểm tra quyền

Authorization trả lời câu hỏi:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Còn provisioning thay đổi **dữ liệu quyền** để những quyết định authorization trong tương lai có thể cho phép một action cụ thể.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người gọi là ai? | Mai đã xác thực bằng phiên hợp lệ |
| **Authorization khi sử dụng** | Mai có được xem R-17 không? | Kiểm tra `report.read` trên R-17 |
| **Authorization khi cấp quyền** | Mai có được cấp quyền xem R-17 cho Lan không? | Kiểm tra `permission.grant` trên R-17, đúng tenant và giới hạn cấp |
| **Provisioning** | Quyền nào được ghi nhận và kích hoạt? | Tạo grant `Lan → report.read → R-17` đến thời điểm hết hạn |
| **Revocation** | Khi nào quyền phải ngừng có hiệu lực? | Thu hồi grant hoặc kết thúc membership |
| **Audit** | Ai yêu cầu, duyệt, cấp, sử dụng, thu hồi? | Lưu sự kiện kèm actor, phạm vi, thời điểm và lý do |

Người có quyền `report.read` **không mặc nhiên có quyền** `permission.grant` để cho người khác đọc. Tương tự, người được phép duyệt một yêu cầu cấp quyền (**`access_request.approve`**) chưa chắc được phép trực tiếp ghi grant (**`permission.provision`**) vào kho dữ liệu. Hai action này có thể được tách để thực thi phân tách trách nhiệm.

Trong bài này, dùng `permission.grant` cho **quyết định cho phép actor cấp một grant**, còn `permission.provision` cho **thao tác ghi hoặc kích hoạt grant** trong hệ thống. Đây là quy ước ví dụ; tên action thực tế do sản phẩm thiết kế.

## 2. Các thành phần của một permission grant

Một grant cần đủ thông tin để tránh biến quyền có phạm vi nhỏ thành quyền toàn hệ thống.

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Grantee** | Chủ thể được nhận quyền | User Lan / service `pdf-worker` |
| **Grantor / provisioning actor** | Người hoặc service thực hiện cấp quyền | Mai, quản trị viên phạm vi P-17 |
| **Action(s)** | Những hoạt động được phép yêu cầu | `report.read` |
| **Resource / scope** | Tài nguyên và phạm vi áp dụng | Báo cáo R-17 hoặc toàn dự án P-17 theo chính sách |
| **Tenant** | Tổ chức mà grant có hiệu lực | `tenant-A` |
| **Validity window** | Thời gian bắt đầu và kết thúc hiệu lực | Có hiệu lực ngay, hết hạn sau 48 giờ |
| **Conditions** | Ràng buộc theo thuộc tính/ngữ cảnh | Chỉ đọc khi report không bị khóa truy cập |
| **Approval evidence** | Bằng chứng phê duyệt, nếu cần | Phiếu AR-201, approver, phiên bản yêu cầu |
| **Status / version** | Trạng thái grant và phiên bản nhất quán | `active`, `version=3` |
| **Reason / provenance** | Vì sao cấp quyền, liên hệ yêu cầu nào | “Bàn giao báo cáo P-17” |

Ví dụ bản ghi minh họa:

```json
{
  "id": "grant-501",
  "tenantId": "tenant-A",
  "granteeType": "user",
  "granteeId": "user-lan",
  "resourceType": "report",
  "resourceId": "R-17",
  "actions": ["report.read"],
  "validFrom": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-11-30T03:00:00Z",
  "status": "active",
  "requestId": "AR-201",
  "approvedBy": "user-binh",
  "provisionedBy": "user-mai",
  "version": 1
}
```

Dữ liệu trên minh họa cấu trúc, không phải định dạng bắt buộc. Ở hệ thống thật, phải xác định rõ loại quyền: RBAC membership, quyền trực tiếp theo đối tượng (ACL), role binding, hay quy tắc ABAC. Không nhất thiết mọi quyền đều được biểu diễn thành một bản ghi grant cùng schema.

**Quy tắc cơ bản:** chỉ cấp **đủ action**, **đúng resource**, **đúng tenant** và **đủ thời hạn**. Một grant không có resource scope, không có thời hạn trong trường hợp quyền tạm hoặc dùng wildcard không kiểm soát có thể tạo quyền rộng hơn yêu cầu.

## 3. Vòng đời từ yêu cầu đến thu hồi

Cấp quyền là một bước trong quy trình, không phải toàn bộ vòng đời.

```mermaid
stateDiagram-v2
    [*] --> requested: submit request
    requested --> rejected: reviewer rejects
    requested --> approved: authorized reviewer approves
    approved --> active: provision + activate
    approved --> failed: provision fails
    failed --> approved: authorized retry
    active --> expired: validity ends
    active --> revoked: revoke
    active --> active: review / bounded renewal
    rejected --> [*]
    expired --> [*]
    revoked --> [*]
```

Tùy ứng dụng, quyền có thể được cấp tự động theo chính sách khi onboard hoặc tạo thành viên. Điều đó vẫn là **một quyết định có điều kiện**, được thực thi và ghi nhận; không nhất thiết mọi grant đều phải chờ người duyệt thủ công.

| Giai đoạn | Việc cần bảo đảm |
| --- | --- |
| **Request** | Người yêu cầu khai rõ người nhận, action, scope, thời hạn, lý do |
| **Validate** | Dữ liệu hợp lệ, target tồn tại, cùng tenant, action/resource cho phép cấp |
| **Review / approve** | Người có thẩm quyền xem xét đúng nội dung và phiên bản yêu cầu |
| **Provision** | Server kiểm tra quyền của actor cấp, tính hợp lệ approval và giới hạn quyền |
| **Activate** | Ghi grant có trạng thái nhất quán; cập nhật cơ chế đánh giá quyền |
| **Use** | Mọi request tiếp theo vẫn kiểm tra action/resource/context và trạng thái grant |
| **Review / renew** | Xác minh quyền còn cần thiết, tránh tự động kéo dài vô hạn |
| **Expire / revoke** | Ngăn cấp quyền tiếp tục có hiệu lực và xử lý cache, token, job đang chờ |
| **Audit** | Truy vết trọn chuỗi request–approval–grant–use–revoke |

Cần phân biệt **“đã duyệt”** và **“đã cấp thành công”**. Phiếu được duyệt nhưng ghi grant thất bại vẫn là **chưa có quyền hoạt động**; hệ thống không được hiển thị `active` chỉ vì một người đã nhấn “Approve”.

## 4. Ai được phép provision quyền?

Cấp quyền cũng là một hành động cần authorization:

```text
authorize(
  subject = Mai,
  action = "permission.grant",
  resource = targetGrant(Lan, "report.read", R-17),
  context = { tenant: A, approval: AR-201, expiry: 48h }
) -> ALLOW | DENY
```

Một chính sách cấp quyền thường kiểm tra đồng thời:

1. **Grantor:** Mai đã xác thực, tài khoản còn hoạt động và có quyền cấp quyền trong tenant A hay chưa?
2. **Grantee:** Lan là chủ thể hợp lệ, còn membership/quan hệ cần thiết trong tenant A hay chưa?
3. **Grantable action:** Mai được phép **cấp** `report.read`, hay chỉ được **tự thực hiện** `report.read`?
4. **Resource scope:** Mai có thẩm quyền quản lý quyền trên R-17 hoặc P-17 không? Không dùng quyền của một resource để cấp quyền trên resource khác.
5. **Tenant:** grant, resource và các membership liên quan phải cùng phạm vi tenant hợp lệ.
6. **Approval / SoD:** action nhạy cảm có yêu cầu phê duyệt độc lập hoặc cấm tự duyệt không?
7. **Constraints:** thời hạn, độ nhạy cảm, vai trò đích, hạn mức, chính sách chia sẻ và trạng thái tài nguyên có phù hợp không?
8. **Version:** nội dung được cấp có còn khớp với nội dung đã duyệt, chưa bị thay đổi hoặc sử dụng trước đó không?

### Cấm mở rộng quyền ngoài thẩm quyền cấp

Một lỗi dễ gặp là dùng **“người đang có quyền được phép cấp lại quyền ấy”** làm chính sách chung. Ví dụ Mai có quyền xem hợp đồng C-20, nhưng điều đó không chứng minh Mai được mời người ngoài tenant xem C-20.

Cần phân biệt hai tập quyền:

- **Executable rights:** actor được *tự thực hiện* action trên resource.
- **Grantable rights:** actor được *cấp* action đó cho người khác trên resource, dưới các ràng buộc cụ thể.

Tùy nghiệp vụ, grantable rights có thể là tập con của executable rights hoặc được thiết kế riêng cho nhân sự quản trị. Dù theo mô hình nào, **quyền được cấp phải được policy xác định cụ thể**, không được suy ra từ việc actor biết ID resource, có tên vai trò “admin” hay đăng nhập thành công.

Một người quản trị tenant A không tự nhiên được cấp role cho tenant B. Một manager của dự án P-17 không mặc định có thẩm quyền tạo **global admin** hoặc cấp quyền `member.role.change` trên toàn tổ chức.

### Quyền theo đối tượng, group và ABAC

RBAC là lựa chọn phù hợp cho quyền gắn với vai trò; object-level ACL và chính sách ABAC hữu ích khi phạm vi thay đổi theo dự án, chủ sở hữu hoặc mức phân loại.

| Nhu cầu | Mô hình cấp quyền thích hợp | Lưu ý |
| --- | --- | --- |
| Nhân viên tham gia nhóm dự án | Gán membership với role trong **dự án đó** | Không tự gán role toàn tenant |
| Chia sẻ một tài liệu | Grant `document.read` trên **ID tài liệu** | Không suy thành quyền toàn thư mục |
| Chuyên viên kiểm toán cần quyền tạm | Grant có thời hạn và phạm vi audit cụ thể | Quyền hết hạn và được thu hồi rõ ràng |
| Dịch vụ tạo PDF theo yêu cầu | Service/delegated grant có scope, audience và expiry | Không dùng tài khoản service toàn quyền thay người dùng |
| Nhân viên tài chính xem dữ liệu nhạy cảm | Role + ABAC (tenant, clearance, trạng thái) | Được grant chưa chắc được ALLOW trong mọi ngữ cảnh |

**Không nên tạo grant cho mỗi lần kiểm tra nếu điều kiện chỉ mang tính ngữ cảnh.** Ví dụ tài liệu được phép đọc khi đang ở dự án của người dùng; relationship và policy có thể được kiểm tra động. Cấp quyền theo group giúp giảm số lượng grant, nhưng group membership cũng cần vòng đời, rà soát và thu hồi.

## 5. Separation of Duties và chống tự cấp quyền

Những quyền đặc biệt như `permission.grant`, `member.role.change`, `policy.update` hoặc `audit_log.delete` có thể mở đường cho privilege escalation nếu một actor tự cấp toàn bộ khả năng kiểm soát.

Các mô hình kiểm soát thường dùng:

- **Maker–checker:** người đề nghị cấp quyền và người duyệt là hai người độc lập.
- **Tách approve khỏi provision:** người duyệt không tự ghi grant; provisioning service chỉ ghi sau khi có bằng chứng approval đáng tin.
- **Cấm tự cấp quyền nhạy cảm:** grantee không thể tự gửi yêu cầu rồi kích hoạt quyền cao cho mình.
- **Giới hạn quyền được phép cấp:** kể cả tenant admin cũng không thể cấp quyền ngoài tenant hoặc role vượt trần được policy thiết lập.
- **Review định kỳ:** quyền tồn tại lâu phải có người chịu trách nhiệm rà soát, tránh quyền tích lũy theo thời gian.

Không nên chỉ kiểm tra `approverId !== requesterId` trong payload. **Danh tính phải được lấy từ phiên/token đã xác thực và bản ghi approval phía server**; một request client tự khai `approvedBy=security-admin` không có giá trị.

Đối với phân tách trách nhiệm, hãy phân biệt **các ID tài khoản** với **các con người thực tế** theo mô hình nghiệp vụ. Một người sở hữu hai tài khoản hoặc một service impersonate tài khoản quản lý không được mặc định tính là hai người phê duyệt độc lập.

### Khi quyền được cấp tự động

Provisioning tự động trong onboarding có thể dùng policy đã được ban hành trước: “thành viên của nhóm Support được gán quyền đọc ticket trong hàng chờ mình phụ trách”. Đây vẫn là quyền tối thiểu có phạm vi; khi user ra khỏi nhóm, quan hệ phải ngừng hiệu lực theo chính sách. Phải kiểm tra cơ chế cấp tự động không tạo vòng lặp kiểu “tự thêm mình vào nhóm có quyền cấp admin”.

## 6. Ví dụ TypeScript: quyết định có được cấp grant hay không

Giả sử hệ thống chia sẻ tài liệu nhiều tenant. Một yêu cầu cấp quyền đã đi qua bước phê duyệt và đang chờ provision. Policy ví dụ yêu cầu:

- Người cấp có membership tenant `active` và vai trò `tenant_admin`.
- Người nhận đang là thành viên hợp lệ cùng tenant.
- Actor có thẩm quyền **grant trên tài liệu này**, và từng action nằm trong tập `grantableActions` do server xác minh.
- Không tự cấp cho mình; phê duyệt phải độc lập với người yêu cầu, người nhận và người provision.
- Nội dung grant phải trùng **phiên bản đã duyệt**.
- Quyền tạm chỉ có hiệu lực tối đa **24 giờ** (quy tắc minh họa, không phải chuẩn chung).
- Không cho export tài liệu `restricted` qua policy cấp quyền thông thường.

```ts
type Action = "document.read" | "document.update" | "document.export";
type Role = "member" | "tenant_admin";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  classification: "internal" | "restricted";
};

type GrantRequest = {
  id: string;
  tenantId: string;
  requestedByUserId: string;
  granteeUserId: string;
  documentId: string;
  actions: readonly Action[];
  expiresAtMs: number;
  revision: number;
  state: "requested" | "approved" | "provisioned";
};

type VerifiedApproval = {
  requestId: string;
  approvedRevision: number;
  approvedByUserId: string;
  reviewerAuthorized: boolean;
  decision: "approved" | "rejected";
};

type VerifiedGrantAuthority = {
  documentId: string;
  canGrantOnDocument: boolean;
  grantableActions: ReadonlySet<Action>;
};

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const MAX_DURATION_MS = 24 * 60 * 60 * 1000;

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeProvision(input: {
  actor: Membership | null;
  grantee: Membership | null;
  document: DocumentResource | null;
  request: GrantRequest;
  approval: VerifiedApproval | null;
  authority: VerifiedGrantAuthority | null;
  nowMs: number;
}): Decision {
  const { actor, grantee, document, request, approval, authority, nowMs } = input;

  if (!actor || !actor.active || actor.role !== "tenant_admin") {
    return deny("GRANTOR_NOT_AUTHORIZED");
  }
  if (!grantee || !grantee.active) return deny("INVALID_GRANTEE");
  if (!document) return deny("DOCUMENT_NOT_FOUND");

  // Tất cả quan hệ scope phải khớp tài nguyên thực ở backend.
  if (request.tenantId !== document.tenantId ||
      actor.tenantId !== document.tenantId ||
      grantee.tenantId !== document.tenantId ||
      grantee.userId !== request.granteeUserId ||
      document.id !== request.documentId) {
    return deny("TENANT_OR_RESOURCE_MISMATCH");
  }

  if (actor.userId === grantee.userId) {
    return deny("SELF_PROVISION_FORBIDDEN");
  }

  if (request.state !== "approved" ||
      !approval ||
      approval.decision !== "approved" ||
      !approval.reviewerAuthorized ||
      approval.requestId !== request.id ||
      approval.approvedRevision !== request.revision) {
    return deny("APPROVAL_INVALID_OR_STALE");
  }

  // Maker, checker và provisioner phải độc lập theo policy ví dụ.
  const reviewer = approval.approvedByUserId;
  if (reviewer === request.requestedByUserId ||
      reviewer === actor.userId ||
      reviewer === grantee.userId) {
    return deny("SEPARATION_OF_DUTIES_VIOLATED");
  }

  if (!authority ||
      authority.documentId !== document.id ||
      !authority.canGrantOnDocument) {
    return deny("GRANT_SCOPE_NOT_AUTHORIZED");
  }

  if (!Number.isSafeInteger(request.expiresAtMs) ||
      !Number.isSafeInteger(nowMs) ||
      request.expiresAtMs <= nowMs ||
      request.expiresAtMs - nowMs > MAX_DURATION_MS) {
    return deny("INVALID_GRANT_LIFETIME");
  }

  if (request.actions.length === 0 ||
      new Set(request.actions).size !== request.actions.length) {
    return deny("EMPTY_OR_DUPLICATED_ACTIONS");
  }

  const allowedActions = new Set<Action>([
    "document.read", "document.update", "document.export",
  ]);
  for (const action of request.actions) {
    if (!allowedActions.has(action) ||
        !authority.grantableActions.has(action)) {
      return deny("ACTION_NOT_GRANTABLE");
    }
    if (action === "document.export" &&
        document.classification === "restricted") {
      return deny("RESTRICTED_EXPORT_FORBIDDEN");
    }
  }

  return { effect: "ALLOW" };
}
```

Đây là **minh họa về policy**, không phải mã đầy đủ để triển khai production. Các đối tượng `actor`, `grantee`, `document`, `approval` và `authority` đều phải được **server nạp và xác minh**, không nhận nguyên từ JSON client. Đặc biệt, `reviewerAuthorized` phải được tính bằng cách kiểm tra vai trò và phạm vi reviewer **tại thời điểm phê duyệt**, lưu cùng bằng chứng approval đáng tin; nếu client tự gửi `reviewerAuthorized: true` thì kiểm tra trở nên vô nghĩa.

Policy trên cố ý yêu cầu SoD ba bên và giới hạn 24 giờ để minh họa cách siết quyền. Những hệ thống khác có thể cho phép tenant admin tự cấp một số quyền ít nhạy cảm hoặc dùng quy trình phê duyệt tự động, nhưng các ngoại lệ phải là **policy tường minh**, không phải bỏ qua kiểm tra.

### Một vài kết quả

| Actor, target và request | Kết quả | Lý do |
| --- | --- | --- |
| Mai (tenant admin A) cấp `document.read` trên D-10/A cho Lan/A, approval hợp lệ | **ALLOW** nếu các điều kiện còn lại đúng | Đúng quyền và phạm vi |
| Mai cấp `document.export` trên D-10/A nhưng không có quyền grant export | **DENY** | Grantable action không cho phép |
| Mai cấp `document.read` trên D-20/B | **DENY** | Không có quyền tenant B |
| Mai tự cấp quyền cho mình | **DENY** | Vi phạm self-provision theo policy ví dụ |
| Nội dung yêu cầu đổi từ `read` thành `export` sau khi duyệt | **DENY** nếu revision thay đổi | Approval không còn khớp bản cấp |
| Grant có hạn dùng âm hoặc vượt 24 giờ | **DENY** | Không đúng giới hạn thời hạn |
| Mai cấp export trên tài liệu `restricted` | **DENY** | Chính sách bảo vệ phân loại |
| Không thể tải approval hoặc grantable scope | **Không thực thi** | Thiếu dữ liệu đáng tin để Allow |

Trong hệ thống thực, **đổi nội dung yêu cầu bắt buộc tăng revision hoặc lưu snapshot/hash nội dung được duyệt**. Nếu không, một người có thể sửa action/resource/expiry trong bản ghi mà vẫn giữ revision cũ. Chính sách ở trên dựa vào invariant đó và cần được bảo đảm tại tầng lưu trữ.

## 7. Từ quyết định ALLOW đến grant thật: transaction và trạng thái

Hàm `authorizeProvision` chỉ là **Policy Decision Point (PDP)**. Một **Policy Enforcement Point (PEP)** tại backend phải kiểm tra quyết định **trước khi ghi grant**.

```mermaid
flowchart TD
    A["Yêu cầu provision grant AR-201"] --> B["Xác thực provisioning actor"]
    B --> C["Tải grant request, approval, grantee, resource từ server"]
    C --> D{"Dữ liệu và trạng thái đầy đủ?"}
    D -- "Không" --> X["Không thực thi: DENY / lỗi phù hợp"]
    D -- "Có" --> E["Kiểm tra grant authority, tenant, action, SoD, expiry"]
    E --> F{"ALLOW?"}
    F -- "Không" --> X
    F -- "Có" --> G["Transaction: kiểm tra revision và request.state"]
    G --> H["Insert grant + đánh dấu provisioned + ghi audit/outbox"]
    H --> I{"Commit thành công?"}
    I -- "Không" --> Y["Rollback / retry an toàn"]
    I -- "Có" --> J["Grant active theo hợp đồng; cập nhật đường đánh giá quyền"]
```

Một phiên bản triển khai minh họa:

```ts
async function provisionPermission(request: Request) {
  const principal = await authenticate(request); // 401 nếu không hợp lệ

  return db.transaction(async (tx) => {
    // Khóa yêu cầu để tránh hai provisioner xử lý đồng thời.
    const grantRequest = await tx.grantRequests.findForUpdate(
      request.params.grantRequestId,
    );
    if (!grantRequest) return notFound();

    const [actor, grantee, document, approval, authority] =
      await loadTrustedProvisionContext(tx, principal.id, grantRequest);

    const decision = authorizeProvision({
      actor,
      grantee,
      document,
      request: grantRequest,
      approval,
      authority,
      nowMs: Date.now(),
    });
    if (decision.effect !== "ALLOW") return forbidden();

    // Một grant request đã duyệt chỉ được provision một lần.
    const grant = await tx.grants.insertUnique({
      requestId: grantRequest.id,
      tenantId: grantRequest.tenantId,
      granteeId: grantRequest.granteeUserId,
      documentId: grantRequest.documentId,
      actions: grantRequest.actions,
      expiresAtMs: grantRequest.expiresAtMs,
      status: "active",
      provisionedByUserId: principal.id,
    });

    const transitioned = await tx.grantRequests.markProvisioned({
      id: grantRequest.id,
      expectedState: "approved",
      expectedRevision: grantRequest.revision,
    });
    if (!transitioned) {
      throw new Error("STALE_GRANT_REQUEST"); // Rollback cả grant vừa insert.
    }

    await tx.audit.insert({
      actorId: principal.id,
      action: "permission.provision",
      grantId: grant.id,
      requestId: grantRequest.id,
      tenantId: grantRequest.tenantId,
    });

    await tx.outbox.insert({
      kind: "grant.provisioned",
      grantId: grant.id,
      tenantId: grantRequest.tenantId,
    });

    return ok({ grantId: grant.id });
  });
}
```

Các hàm `findForUpdate`, `insertUnique`, `markProvisioned` và `loadTrustedProvisionContext` là **pseudocode**, không phải API ORM chuẩn. Trong production, cần:

- Đặt **unique constraint** trên nguồn cấp grant (chẳng hạn `requestId`), kiểm tra kết quả `markProvisioned` và rollback nếu trạng thái hoặc revision không khớp. Không trả thành công nếu thao tác cập nhật điều kiện không ảnh hưởng đúng bản ghi.
- Bảo đảm quyền actor, membership grantee, approval và thẩm quyền grant **nhất quán trong transaction**; nếu có thể bị thu hồi đồng thời, cần khóa/version/kiểm tra lại phù hợp.
- Lưu trạng thái grant, audit và outbox trong cùng transaction khi nghĩa vụ audit bắt buộc phải nguyên tử với quyền được cấp.
- Với hệ thống bên ngoài cần đồng bộ quyền, dùng trạng thái `provisioning` hoặc cơ chế tương đương cho đến khi hoàn tất, không đánh dấu `active` trước khi quyền có hiệu lực đúng theo hợp đồng.
- Thiết kế **idempotency**: retry sau timeout không tạo hai grant hoặc gửi hai tác vụ cấp quyền khác nhau.

**Không được thực thi grant trước rồi mới kiểm tra authorization.** Cũng không được dùng một endpoint nhận `role`, `tenantId` hoặc `actions` tùy ý từ client rồi cập nhật trực tiếp membership.

### Nếu có nhiều kho quyền hoặc hệ thống ngoài

Một số sản phẩm provision quyền vào dịch vụ danh tính, cloud IAM hoặc ứng dụng SaaS bên ngoài. Ghi một dòng local có `status=active` **chưa chắc đồng nghĩa quyền đã có hiệu lực ở hệ thống đích**.

Hãy xác định các trạng thái như `approved` → `provisioning` → `active`, hoặc `failed` / `pending_retry`. Retry phải giữ đúng phiên bản chính sách và giới hạn quyền; không tự chuyển sang account có đặc quyền rộng hơn để “cứu” tác vụ. Nếu không chứng minh được kết quả, không báo sai rằng quyền đã được cấp.

## 8. Quyền được cấp còn phải được kiểm tra khi sử dụng

Provisioning không thay thế việc đánh giá authorization cho mỗi yêu cầu. Sau khi có grant `Lan → document.read → D-10`, server vẫn phải kiểm tra:

1. Lan đã xác thực và membership còn hợp lệ.
2. Grant đang `active`, nằm trong khoảng hiệu lực và chưa bị thu hồi.
3. Action yêu cầu thuộc tập `actions` được cấp.
4. Document đang đọc **đúng D-10 trong tenant A**, không bị đổi tenant hoặc owner ngoài điều kiện policy.
5. Các điều kiện ABAC như classification, trạng thái, mục đích sử dụng hoặc giới hạn session còn đáp ứng.
6. Những nghĩa vụ bắt buộc (audit, masking, watermark) được hoàn thành trước khi phát dữ liệu nếu chính sách yêu cầu.

Ví dụ bộ lọc ở server:

```text
subject = Lan, tenant A
action  = document.read
resource = D-10, tenant A
grant   = active, document.read, D-10, chưa hết hạn
=> ALLOW nếu toàn bộ điều kiện khác hợp lệ

subject = Lan, tenant A
action  = document.export
resource = D-10, tenant A
grant   = active, chỉ document.read
=> DENY

subject = Lan, tenant A
action  = document.read
resource = D-20, tenant A
grant   = active, chỉ D-10
=> DENY
```

Cần phân biệt **quyền người nhận đang có** với **quyền có thể sử dụng trong một ngữ cảnh**. Một grant `document.read` không chứng minh người đó được export, share, thay classification hoặc truy cập tài nguyên tenant khác.

Đối với danh sách, tìm kiếm và export hàng loạt, phải giới hạn tập dữ liệu ngay ở server; không dùng “chỉ ẩn nút” hoặc lọc phía frontend. Với batch, kiểm tra từng resource hoặc truy vấn có ràng buộc quyền tương đương.

## 9. Thời hạn, gia hạn và thu hồi quyền

**Least privilege theo thời gian** quan trọng không kém phạm vi tài nguyên. Một quyền được cấp để hỗ trợ trong một ngày không nên tồn tại vô hạn.

### Just-in-time và quyền tạm thời

Trong mô hình **just-in-time (JIT)**, quyền được cấp ngay trước tác vụ cần thiết và tự hết hạn theo thời gian ngắn đã định. Ví dụ, đội hỗ trợ nhận quyền xem báo cáo trong 30 phút với mã yêu cầu hỗ trợ.

Khi hết hạn, PEP phải **không tiếp tục chấp nhận** grant dù bản ghi chưa được xóa vật lý. Có thể có job dọn dữ liệu sau đó, nhưng quyết định authorization không được phụ thuộc hoàn toàn vào việc job dọn đã chạy hay chưa.

### Thu hồi và vấn đề quyền cũ

Giả sử Lan bị thu hồi quyền lúc 09:05 nhưng một token hoặc cache vẫn cho phép đọc D-10 đến 10:00. Hệ thống cần xác định trước mức nhất quán cần đạt:

- **Thu hồi gần thời gian thực:** đánh giá quyền ở nguồn tin cậy, invalidating cache hoặc kiểm tra version/epoch của quyền.
- **Token có thời hạn ngắn:** giảm cửa sổ tiếp tục sử dụng; có thể cần cơ chế thu hồi riêng cho quyền nhạy cảm.
- **Tác vụ nền đang chờ:** kiểm tra lại grant tại thời điểm thực thi nếu chính sách yêu cầu; không dùng service account để vượt quyền cũ.
- **Link download / file export:** xác định hiệu lực, giới hạn thời hạn và cách ngừng phát dữ liệu khi grant bị thu hồi.

Không nên khẳng định rằng “đã đổi `status=revoked` là mọi hệ thống lập tức mất quyền” nếu dữ liệu quyền còn tồn tại trong cache, token hoặc hệ thống tích hợp.

### Gia hạn phải được xét lại

Gia hạn không nên tự động sửa `expiresAt` thành một mốc rất xa mà không kiểm tra. Với mỗi lần renew cần xác định chủ thể còn cần quyền không, resource/role/tenant có đổi không, approval cũ có còn bao phủ điều kiện mới không, và có phải tạo yêu cầu/phiên bản mới hay không.

Tài khoản rời tổ chức, đổi nhóm hoặc dự án kết thúc là các sự kiện có thể kích hoạt **revoke** hoặc rà soát grant. Quyền tồn đọng là nguyên nhân phổ biến của các trường hợp truy cập ngoài nhu cầu thực tế.

## 10. Những lỗi bảo mật khi provision permission

| Sai sót | Rủi ro | Phòng ngừa |
| --- | --- | --- |
| Coi `permission.grant` tương đương quyền `document.read` | Người có quyền đọc tự chia sẻ cho người khác | Kiểm tra thẩm quyền cấp riêng |
| Cho phép sửa `role` hoặc `actions` tùy ý | User tự cấp `admin`, `export`, `policy.update` | Allowlist action/role và kiểm soát cấp quyền |
| Tin `tenantId` trong request | Tenant A cấp quyền trên resource B | Đối chiếu membership, resource và tenant từ server |
| Chỉ kiểm tra role grantor | Admin được cấp trên mọi project/tenant | Kiểm tra đúng đối tượng, phạm vi và policy ABAC |
| Approval không ràng buộc revision | Duyệt read nhưng cấp export | Snapshot/revision/digest được xác minh |
| Self-provision hoặc self-approval | Một người tự mở quyền nhạy cảm | Maker–checker và SoD theo danh tính thật |
| Grant không có thời hạn khi công việc tạm | Quyền tích lũy và tồn tại sau nhu cầu | TTL/JIT và review định kỳ |
| Retry tạo nhiều grant | Quyền trùng, khó thu hồi và kiểm toán | Idempotency, unique constraint, transaction |
| Đánh dấu `active` trước khi hệ thống đích xác nhận | UI báo đã cấp nhưng quyền chưa nhất quán | Trạng thái provisioning và reconciliation |
| Quyền thu hồi nhưng cache còn Permit cũ | Tiếp tục đọc dữ liệu trái policy | Cơ chế hiệu lực và invalidation/epoch phù hợp |
| Provisioning chạy dưới service account toàn quyền | Worker bỏ qua kiểm tra grantor/approval | PEP ở worker, hạn chế service authority |
| Grant thiếu audit | Không biết ai cấp hoặc do yêu cầu nào | Audit kèm request, approval, actor và phiên bản |
| Bulk grant chỉ kiểm tra phần tử đầu | Cấp cả quyền ngoài phạm vi | Kiểm tra từng grant và transaction |
| Lỗi tải policy thì cứ cấp để không gián đoạn | Fail-open, quyền được mở khi hệ thống lỗi | Fail closed, retry có giới hạn và báo lỗi |

### Không để lỗi thành Permit

Khi không đọc được approval, grantable scope, membership hoặc classification của resource, server **không thể chứng minh ALLOW**. Hệ thống nên từ chối thực thi và phản hồi lỗi phù hợp nếu là sự cố hạ tầng, thay vì tự gán role mặc định hay suy rằng mọi tenant admin có quyền cấp mọi thứ.

Nguyên tắc **deny by default** áp dụng cả lúc cấp quyền và lúc sử dụng. Khi loại action mới được thêm vào mà chưa có chính sách cấp, không được tự động chấp nhận chỉ vì nó đã có route hoặc type TypeScript hợp lệ.

## 11. Kiểm thử và kiểm toán provisioning

Nên kiểm thử qua **API thực và dữ liệu quyền lưu trữ**, không chỉ hàm `authorizeProvision`. Khi kỳ vọng DENY, kiểm tra không tạo grant mới, không cập nhật membership/role, không phát sự kiện provisioning ngoài quyền.

| Ca | Dữ kiện | Kỳ vọng |
| --- | --- | --- |
| 1 | Tenant admin A có thẩm quyền grant `read` trên D-10/A, request và approval đúng | **ALLOW** và tạo đúng grant |
| 2 | User thường yêu cầu cấp `read` cho người khác | **DENY** nếu không có quyền grant |
| 3 | Tenant admin A cấp grant cho tài liệu D-20 thuộc B | **DENY** |
| 4 | Người cấp tự thêm mình làm grantee | **DENY** theo policy SoD |
| 5 | Approval do người yêu cầu tự duyệt | **DENY** |
| 6 | Request được sửa từ `read` sang `export` sau duyệt | **DENY** nếu revision/snapshot lệch |
| 7 | Grant có action không nằm trong tập `grantableActions` | **DENY** |
| 8 | Grant dài quá thời hạn tối đa cho phép | **DENY** |
| 9 | Export tài liệu `restricted` theo luồng bị cấm | **DENY** |
| 10 | Membership grantee đã bị vô hiệu hóa | **DENY** |
| 11 | DB/PDP/approval service không khả dụng | **Không provision**, lỗi vận hành phù hợp |
| 12 | Hai request provision cùng AR-201 đồng thời | **Một grant hợp lệ**, không tạo trùng |
| 13 | Retry sau khi commit nhưng client mất phản hồi | **Không tạo thêm grant hoặc outbox trùng** |
| 14 | Mark request provisioned thất bại trong transaction | **Rollback grant**, không báo thành công |
| 15 | Grant đã `revoked` hoặc hết hạn | **Không được sử dụng** |
| 16 | Membership của target bị thu hồi giữa kiểm tra và commit | **Không tạo quyền trái chính sách nhất quán** |
| 17 | Provision vào hệ thống ngoài thất bại | **Không báo active sai**; retry/reconcile |
| 18 | Một request cấp hàng loạt chứa grant sang tenant khác | **Không cấp phần tử trái quyền** |

### Audit event

Nhật ký tạo grant có thể ghi metadata:

```json
{
  "actorId": "user-mai",
  "action": "permission.provision",
  "tenantId": "tenant-A",
  "granteeId": "user-lan",
  "resourceType": "document",
  "resourceId": "D-10",
  "grantedActions": ["document.read"],
  "requestId": "AR-201",
  "approvedBy": "user-binh",
  "grantId": "grant-501",
  "result": "SUCCESS",
  "policyVersion": "grants-v3",
  "correlationId": "req-714"
}
```

Cần ghi nhận cả nỗ lực bị từ chối và sự cố đánh giá khi phù hợp; tránh ghi access token, mật khẩu, khóa bí mật hoặc nội dung tài liệu không cần thiết. Audit log cũng cần được bảo vệ bằng chính sách quyền riêng. Theo dõi các tín hiệu như liên tiếp tự cấp quyền, yêu cầu grant vượt tenant, quyền export tăng đột biến hoặc lượng grant chưa hết hạn nhưng không còn người phụ trách.

## 12. Tình huống thực hành

Một nền tảng quản lý hợp đồng có hai tenant A và B. Lan là editor của dự án P-10 thuộc tenant A. Mai là tenant admin A, có quyền cấp `contract.read` trên các hợp đồng thuộc P-10 nhưng không được cấp `contract.export`. Bình là người duyệt độc lập của tenant A.

Lan yêu cầu được đọc hợp đồng C-21 của P-10 trong 2 ngày. Bình duyệt yêu cầu AR-7, và Mai provision grant.

**Hãy dự đoán kết quả:**

| Tình huống | Kết quả |
| --- | --- |
| Mai cấp `contract.read` trên C-21/A cho Lan, approval hợp lệ | **ALLOW** nếu mọi điều kiện bổ sung hợp lệ |
| Mai cấp `contract.export` cho Lan trên C-21/A | **DENY**, vì vượt phạm vi quyền grant |
| Mai cấp `contract.read` trên C-30 thuộc tenant B | **DENY**, vì khác tenant |
| Lan đổi AR-7 từ `read` sang `export` sau khi Bình duyệt | **Không được provision** trên bản yêu cầu đã thay đổi |
| Lan tự gọi API provision grant cho mình | **DENY** theo chính sách cấp quyền |
| Mai cấp read trên C-21 nhưng hệ thống ghi grant thất bại | **Chưa cấp quyền**; phải xử lý lỗi và retry an toàn |
| Grant của Lan hết hạn sau 2 ngày | **Không còn ALLOW** dựa trên grant ấy |
| Lan đổi sang dự án khác và không còn quyền tại P-10 | **Phải đánh giá lại/thu hồi** theo chính sách membership của dự án |

**Câu hỏi mở:** Nếu Mai cần cấp quyền xem C-21 cho một chuyên gia hỗ trợ bên ngoài tenant A trong 30 phút, có nên chỉ thêm tài khoản đó vào role `tenant_admin` hay không?

**Gợi ý:** Thiết kế cơ chế chia sẻ bên ngoài hoặc guest có **quy trình phê duyệt, danh tính được xác minh, resource và action giới hạn, expiry ngắn, audit và cơ chế thu hồi**. Không dùng role admin để thay thế một grant đọc có thời hạn; chính sách cross-tenant cần được thiết kế riêng và không tự suy ra từ quyền ở tenant A.

## Ghi nhớ

**Provision permission** là bước cấp và kích hoạt quyền có kiểm soát trong vòng đời authorization. Cần kiểm tra **thẩm quyền của người cấp**, **người nhận**, **action**, **resource**, **tenant**, **approval**, **phân tách trách nhiệm**, **thời hạn** và **phiên bản nội dung**. Grant đã được tạo không có nghĩa mọi yêu cầu tương lai đều được Permit: server vẫn phải thực thi authorization tại lúc sử dụng, quản lý hiệu lực và thu hồi, đồng bộ cache hoặc hệ thống đích, và ghi dấu kiểm toán. Cấp ít quyền nhất, đúng phạm vi và đúng thời gian giúp giảm rủi ro tự nâng quyền, vượt tenant và quyền tồn đọng.
