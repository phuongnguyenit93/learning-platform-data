# Policy Decision Point (PDP): nơi đánh giá chính sách phân quyền

Một người dùng đã đăng nhập và có role `editor` gửi yêu cầu sửa tài liệu `DOC-42`. Hệ thống vẫn cần trả lời: role đó có hiệu lực trong **tenant** chứa tài liệu không, tài liệu có thuộc quyền sửa của người dùng không, tài liệu đã khóa chưa và chính sách hiện hành quy định gì? Thành phần chịu trách nhiệm **đánh giá các điều kiện này để đưa ra quyết định** được gọi là **Policy Decision Point (PDP)**.

**PDP quyết định một yêu cầu được phép hay bị từ chối theo policy; việc chặn hoặc thực thi yêu cầu thuộc trách nhiệm của Policy Enforcement Point (PEP).** Sự phân chia này giúp ứng dụng dùng chính sách nhất quán tại nhiều API, dễ kiểm thử và giải thích vì sao một thao tác được chấp nhận hoặc bị từ chối.

Bài **Policy Decision Point** thuộc chương **PEP PDP PAP PIP** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung dựa trên mô hình **subject – action – resource – context**, phân biệt authentication và authorization, kết hợp RBAC/ABAC, kiểm tra quyền trên từng đối tượng và tenant, quản trị chính sách, audit và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích trách nhiệm của PDP và phân biệt nó với **PEP, PAP, PIP**.
2. Mô tả một **authorization request** đầy đủ và các nguồn thuộc tính đáng tin cậy mà PDP cần.
3. Phân biệt kết quả **PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE** cùng cách xử lý an toàn tại PEP.
4. Mô hình hóa quyết định dùng RBAC, ABAC, quyền cấp đối tượng, ranh giới tenant và điều kiện môi trường.
5. Đề xuất cách triển khai, quản trị phiên bản, cache, audit và kiểm thử quyết định PDP trong ứng dụng server.

## 2. PDP đứng ở đâu trong kiến trúc phân quyền?

Trong kiến trúc phân tách quyết định và thực thi quyền, bốn thành phần có vai trò khác nhau:

| Thành phần | Vai trò cốt lõi | Ví dụ trong ứng dụng tài liệu |
| --- | --- | --- |
| **PEP – Policy Enforcement Point** | Chặn yêu cầu, hỏi quyết định và **thực thi** kết quả | Middleware/handler kiểm tra trước khi trả tài liệu hoặc cập nhật database |
| **PDP – Policy Decision Point** | **Đánh giá policy** trên dữ liệu yêu cầu rồi trả quyết định | `decide({subject, action, resource, context})` |
| **PAP – Policy Administration Point** | Nơi xây dựng, duyệt, xuất bản và quản lý vòng đời **policy** | Quản trị bộ quy tắc, phiên bản chính sách, quy trình review |
| **PIP – Policy Information Point** | Cung cấp thuộc tính/thông tin cần để đánh giá | Nguồn membership, role theo tenant, owner, trạng thái tài liệu, thời điểm MFA |

```mermaid
flowchart TD
    C[Client gửi yêu cầu] --> A[PEP tại API server]
    A --> B[Xác minh danh tính và chuẩn hóa action]
    B --> D[PDP đánh giá policy]
    E[PAP quản lý và phát hành policy] --> D
    F[PIP cung cấp thuộc tính tin cậy] --> D
    D --> G{Kết quả đánh giá}
    G -->|PERMIT| H[PEP thực hiện nghĩa vụ và thao tác]
    G -->|DENY / lỗi / không áp dụng| I[PEP từ chối theo chính sách an toàn]
    H --> J[Audit kết quả]
    I --> J
```

Sơ đồ mang tính khái niệm. PIP có thể được gọi trực tiếp bởi PDP hoặc PEP thu thập thuộc tính trước rồi gửi cho PDP. PDP cũng có thể nằm cùng tiến trình với API hoặc là dịch vụ riêng. **Ranh giới trách nhiệm mới là điều quan trọng:** một đánh giá `PERMIT` chỉ hữu ích khi PEP thực sự thực thi các giới hạn kèm theo.

### 2.1. PDP khác authentication như thế nào?

- **Authentication** xác minh người hoặc workload nào đang gọi API. Kết quả thường là một principal/subject đáng tin cậy.
- **PDP** dùng subject đã xác minh, hành động được yêu cầu, tài nguyên và ngữ cảnh để quyết định có được thực hiện hành động đó **trên đối tượng cụ thể** hay không.
- **PEP** chặn thao tác cho đến khi có quyết định cho phép hợp lệ; nếu chưa đăng nhập, lớp API thường trả `401`, còn trường hợp đã xác thực nhưng không được phép thường trả `403` hoặc `404` theo chính sách hạn chế lộ thông tin.

Ví dụ, token hợp lệ chỉ nói An đã được xác thực. Token **không tự chứng minh** An được cập nhật `DOC-42`, nhất là khi role, tenant membership hoặc quyền trên tài liệu có thể đã thay đổi.

## 3. Đầu vào và đầu ra của một PDP

### 3.1. Một yêu cầu phân quyền gồm những gì?

Có thể hình dung giao diện đánh giá:

```text
decision = PDP.evaluate(subject, action, resource, environment, policy)
```

| Nhóm dữ liệu | Nội dung | Nguồn tin cậy thích hợp |
| --- | --- | --- |
| **Subject** | ID người dùng/dịch vụ, trạng thái tài khoản, role/membership theo tenant | Middleware xác thực, kho tài khoản và membership được kiểm chứng |
| **Action** | `document:read`, `document:update`, `document:export` | Ánh xạ cố định từ endpoint/job sang action nghiệp vụ |
| **Resource** | ID, tenant, owner, visibility, classification, trạng thái khóa | Database/repository phía server |
| **Environment** | Thời điểm hiện tại, mức tin cậy phiên, thời điểm xác thực MFA, kênh truy cập | Đồng hồ server, IdP/phiên đã xác minh, gateway tin cậy |
| **Policy** | Quy tắc, thuật toán kết hợp, phiên bản đã phát hành | Cấu hình chính sách do PAP quản lý và PDP tải đáng tin cậy |

**Không tin `role=admin`, `tenantId=T1`, `ownerId=an` hay `mfaFresh=true` mà client tự gửi.** Client được chỉ định mục tiêu truy cập, nhưng các dữ liệu dùng để *cho phép* phải được kiểm chứng theo nguồn có thẩm quyền. Ví dụ `tenantId` trên URL là tenant đang được yêu cầu; nó không chứng minh chủ thể là thành viên của tenant đó.

### 3.2. Kết quả cần đủ rõ để PEP xử lý

Một mô hình đơn giản trả về `ALLOW` hoặc `DENY`. Với PDP có hỗ trợ tập quy tắc hoặc nhiều nguồn dữ liệu, mô hình đánh giá có thể biểu diễn chi tiết hơn:

| Kết quả | Ý nghĩa tại tầng đánh giá | Cách PEP nên xử lý với tài nguyên bảo vệ |
| --- | --- | --- |
| **PERMIT** | Chính sách áp dụng và cho phép, các điều kiện đạt | Chỉ thực thi khi kết quả còn hợp lệ và mọi **obligation bắt buộc** được đáp ứng |
| **DENY** | Chính sách áp dụng và từ chối | Không thực thi |
| **NOT_APPLICABLE** | Không có policy/rule thích hợp với yêu cầu | Không mặc định cho phép; thường từ chối theo policy tổng |
| **INDETERMINATE** | Không thể đánh giá chắc chắn do thiếu thuộc tính, lỗi policy/PIP/PDP hoặc trạng thái không xác định | Không thực thi; có thể trả lỗi dịch vụ hoặc phản hồi từ chối thích hợp |

Các tên `Permit`, `Deny`, `NotApplicable`, `Indeterminate` thường gặp trong mô hình đánh giá chính sách như XACML; **không phải mọi PDP đều cần triển khai đúng bốn giá trị này**. Điểm quan trọng là **không biến “không tìm thấy rule” hoặc “không đánh giá được” thành cho phép**.

Ngoài kết quả, PDP có thể trả:

- **Reason code nội bộ:** `TENANT_MISMATCH`, `NOT_OWNER`, `MFA_REQUIRED`, `POLICY_DATA_UNAVAILABLE`.
- **Policy ID/version:** phục vụ điều tra và tái hiện quyết định.
- **Obligation:** hành động mà PEP **bắt buộc** hoàn thành khi thực thi một quyết định, chẳng hạn ghi audit bắt buộc trước khi cho export.
- **Advice:** khuyến nghị bổ sung không mang tính điều kiện bắt buộc, như gợi ý UI hiển thị lý do hoặc yêu cầu người dùng xác thực lại.

Không nên trả toàn bộ lý do nội bộ hay thuộc tính nhạy cảm cho client nếu điều đó có thể giúp dò tìm tài nguyên hoặc chính sách.

## 4. PDP đánh giá policy theo quy trình nào?

Một luồng đánh giá điển hình:

1. **Nhận yêu cầu đã chuẩn hóa:** subject đã xác thực, action trong allowlist, resource được xác định và ngữ cảnh có nguồn rõ ràng.
2. **Chọn policy thích hợp:** theo loại tài nguyên, hành động, tenant, môi trường hoặc cấu hình nghiệp vụ.
3. **Lấy hoặc xác minh thuộc tính cần thiết:** có thể gọi PIP; xử lý tình huống thiếu, dữ liệu cũ hoặc lỗi.
4. **Đánh giá quy tắc:** role/permission, owner, trạng thái, tenant, điều kiện thời gian/MFA và các ràng buộc khác.
5. **Kết hợp kết quả:** nếu nhiều policy cùng áp dụng, dùng thuật toán kết hợp đã được định nghĩa.
6. **Trả kết quả và metadata:** effect, reason, obligation và phiên bản policy cho PEP.

### 4.1. Quy tắc nhiều nguồn và thuật toán kết hợp

Giả sử thao tác `document:export` chịu ba chính sách:

```text
P1 – Role/permission: subject có document:export trong tenant?
P2 – Object/tenant: đúng tenant, được đọc tài liệu?
P3 – Data protection: tài liệu restricted có bị cấm export không?
```

Một thiết kế thông dụng là coi mọi điều kiện bắt buộc phải đạt; nếu có một **DENY** có hiệu lực thì chặn thao tác. Nhưng các PDP khác có thể hỗ trợ thuật toán **deny-overrides**, **permit-overrides**, **first-applicable** hoặc kết hợp theo biểu thức. Chọn thuật toán là một **quyết định bảo mật quan trọng**, không thể suy ra chỉ từ tên role.

| Kết quả các rule | Với yêu cầu “tất cả điều kiện phải đạt” | Giải thích |
| --- | --- | --- |
| Role cho phép; owner và tenant đạt; tài liệu không restricted | **PERMIT** | Tất cả điều kiện bắt buộc đạt |
| Role cho phép; owner đạt; tenant khác | **DENY** | Không vượt ranh giới tenant |
| Role cho phép; tenant đạt; tài liệu restricted | **DENY** | Chính sách bảo vệ dữ liệu chặn export |
| Không có rule cho action mới `document:publish` | **DENY** ở PEP | Không có grant hợp lệ cho action mới |
| PIP không trả trạng thái phân loại dữ liệu | **INDETERMINATE** khi đánh giá; PEP chặn | Không được suy ra tài liệu “standard” khi thiếu dữ liệu |

**Lưu ý khi dùng `permit-overrides`:** nếu một rule “role là editor → PERMIT” đủ để thắng một rule “sai tenant → DENY”, hệ thống có thể bị truy cập xuyên tenant. Ranh giới bảo mật bắt buộc như tenant, ownership và trạng thái tài khoản nên được bảo đảm bằng policy kết hợp rõ ràng, được test như những điều kiện không thể bỏ qua.

### 4.2. Deny by default và fail closed

**Deny by default** nghĩa là hành động không có quy tắc cho phép hợp lệ sẽ bị từ chối. **Fail closed** nghĩa là khi dữ liệu cần thiết hoặc PDP không khả dụng, PEP **không được** cho thực thi thao tác bảo vệ chỉ vì kiểm tra quyền thất bại.

Ví dụ sai:

```ts
// KHÔNG AN TOÀN: lỗi gọi PDP bị biến thành cho phép.
try {
  return await remotePdp.evaluate(query);
} catch {
  return { effect: "PERMIT" };
}
```

Hệ thống có thể trả `503 Service Unavailable` khi PDP lỗi, hoặc một trạng thái từ chối tương đương theo thiết kế API. Khác biệt về mã HTTP không thay đổi nguyên tắc: **không thực hiện hành động khi chưa có PERMIT hợp lệ**.

## 5. Ví dụ nghiệp vụ: quyết định đọc, sửa và xuất tài liệu

Giả sử hệ thống đa tenant có các role sau:

| Role trong tenant | Permission nền |
| --- | --- |
| `viewer` | `document:read` |
| `editor` | `document:read`, `document:update` |
| `publisher` | `document:read`, `document:export` |
| `tenant_admin` | `document:read`, `document:update`, `document:export` |

Chính sách bổ sung:

- Chủ thể phải có tài khoản đang hoạt động và **membership đang hiệu lực tại tenant của tài liệu**.
- Đọc tài liệu `private` chỉ dành cho **owner hoặc tenant admin**; tài liệu `tenant` được đọc bởi thành viên có permission tương ứng.
- Sửa yêu cầu `document:update`, là **owner hoặc tenant admin** và tài liệu chưa khóa.
- Xuất yêu cầu `document:export`, quyền đọc đối tượng, tài liệu không mang phân loại `restricted` và phiên đã hoàn tất **MFA trong 10 phút gần nhất**.
- Mọi thao tác bị từ chối nếu tài liệu đã `archived` trong chính sách minh họa này.

| Tình huống | Permission nền | Đối tượng/ngữ cảnh | Kết quả PDP |
| --- | --- | --- | --- |
| An là `editor` ở `T1`, sửa tài liệu của mình chưa khóa tại `T1` | Có | Đạt | **PERMIT** |
| An là `editor` ở `T1`, sửa tài liệu riêng tư của Bình tại `T1` | Có | Không phải owner | **DENY** |
| An là `editor` ở `T1`, đọc tài liệu nội bộ tenant `T2` | Role ở `T1` không áp dụng | Sai tenant | **DENY** |
| An là `publisher` ở `T1`, xuất tài liệu được đọc nhưng thuộc loại `restricted` | Có | Phân loại bị cấm export | **DENY** |
| An là `publisher` ở `T1`, xuất tài liệu `standard`, MFA cách 3 phút | Có | Đạt | **PERMIT** kèm obligation audit |
| An là `publisher` ở `T1`, xuất tài liệu `standard`, không xác định được thời điểm MFA | Có | Thiếu thuộc tính bắt buộc | **INDETERMINATE** / PEP chặn |

Ở đây, RBAC đóng vai trò **quyền nền**; ABAC, object-level authorization và ranh giới tenant tiếp tục giới hạn quyết định. **PDP đánh giá toàn bộ tổ hợp**, thay vì trả `PERMIT` chỉ vì role có tên phù hợp.

## 6. Thiết kế PDP bằng TypeScript

Đoạn code sau minh họa **PDP thuần hàm**: đầu vào đã được PEP/PIP dựng từ dữ liệu đáng tin cậy, đầu ra chỉ là quyết định và metadata, không có thao tác sửa database hoặc gửi HTTP response. Ví dụ phục vụ học tập; triển khai production cần thêm quản trị policy/khả năng thu hồi và bảo vệ đường thực thi tương ứng.

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "publisher" | "tenant_admin";

type Membership = Readonly<{
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  membership: Membership | null; // Của tenant đang được đánh giá
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  locked: boolean;
  archived: boolean;
}>;

type Environment = Readonly<{
  nowEpochMs: number; // Đồng hồ server đáng tin cậy
  mfaAtEpochMs: number | null; // Phiên/IdP đã được xác minh
}>;

type AuthorizationQuery = Readonly<{
  subject: Subject | null;
  action: Action;
  resource: Document | null;
  environment: Environment;
  policyVersion: string;
}>;

type Decision = Readonly<{
  effect: "PERMIT" | "DENY" | "INDETERMINATE";
  reason: string;
  policyVersion: string;
  obligations?: readonly "AUDIT_EXPORT"[];
}>;

const roleActions: Record<Role, readonly Action[]> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  publisher: ["document:read", "document:export"],
  tenant_admin: ["document:read", "document:update", "document:export"],
};

function decide(query: AuthorizationQuery): Decision {
  const result = (
    effect: Decision["effect"],
    reason: string,
    obligations?: Decision["obligations"],
  ): Decision => ({ effect, reason, policyVersion: query.policyVersion, obligations });

  const subject = query.subject;
  const document = query.resource;
  const env = query.environment;

  if (!subject || !subject.active) return result("DENY", "INVALID_SUBJECT");
  if (!document) return result("INDETERMINATE", "RESOURCE_UNAVAILABLE");

  const membership = subject.membership;
  if (!membership || !membership.active) return result("DENY", "NO_MEMBERSHIP");
  if (membership.tenantId !== document.tenantId) {
    return result("DENY", "TENANT_MISMATCH");
  }

  const actions = roleActions[membership.role];
  if (!actions) return result("INDETERMINATE", "UNKNOWN_ROLE");
  if (!actions.includes(query.action)) return result("DENY", "ACTION_NOT_GRANTED");
  if (document.archived) return result("DENY", "DOCUMENT_ARCHIVED");

  const isOwnerOrAdmin = document.ownerId === subject.id ||
    membership.role === "tenant_admin";
  const canRead = document.visibility === "tenant" || isOwnerOrAdmin;
  if (!canRead) return result("DENY", "OBJECT_ACCESS_DENIED");

  if (query.action === "document:read") {
    return result("PERMIT", "READ_ALLOWED");
  }

  if (query.action === "document:update") {
    if (!isOwnerOrAdmin) return result("DENY", "NOT_OWNER_OR_ADMIN");
    if (document.locked) return result("DENY", "DOCUMENT_LOCKED");
    return result("PERMIT", "UPDATE_ALLOWED");
  }

  if (query.action === "document:export") {
    if (document.classification === "restricted") {
      return result("DENY", "RESTRICTED_EXPORT");
    }

    const now = env.nowEpochMs;
    const mfaAt = env.mfaAtEpochMs;
    if (!Number.isFinite(now)) return result("INDETERMINATE", "CLOCK_UNAVAILABLE");
    if (mfaAt === null || !Number.isFinite(mfaAt)) {
      return result("INDETERMINATE", "MFA_EVIDENCE_UNAVAILABLE");
    }

    const elapsedMs = now - mfaAt;
    if (elapsedMs < 0 || elapsedMs > 10 * 60_000) {
      return result("DENY", "MFA_NOT_FRESH");
    }
    return result("PERMIT", "EXPORT_ALLOWED", ["AUDIT_EXPORT"]);
  }

  // Chặn action ngoài danh mục nếu có dữ liệu bất hợp lệ lúc runtime.
  return result("DENY", "UNKNOWN_ACTION");
}
```

Một quyết định mẫu:

```ts
const decision = decide({
  subject: {
    id: "an",
    active: true,
    membership: { tenantId: "T1", role: "publisher", active: true },
  },
  action: "document:export",
  resource: {
    id: "DOC-42", tenantId: "T1", ownerId: "an",
    visibility: "private", classification: "standard",
    locked: false, archived: false,
  },
  environment: {
    nowEpochMs: Date.parse("2026-11-24T03:30:00Z"),
    mfaAtEpochMs: Date.parse("2026-11-24T03:27:00Z"),
  },
  policyVersion: "documents-v4",
});

// { effect: "PERMIT", reason: "EXPORT_ALLOWED",
//   policyVersion: "documents-v4", obligations: ["AUDIT_EXPORT"] }
```

**Những giả định cần hiểu:** `roleActions` là bộ policy mẫu đã được hệ thống kiểm soát, `membership` chỉ thuộc tenant đang xét và được lấy từ nguồn đáng tin cậy. Trong production, nếu các trường bắt buộc như `visibility`, `classification`, tenant hoặc owner **thiếu hoặc sai schema**, cần từ chối/đưa ra `INDETERMINATE` trước khi đánh giá, kể cả khi TypeScript khai báo chúng là bắt buộc. **TypeScript type không phải cơ chế kiểm chứng dữ liệu runtime.**

### 6.1. PDP không tự thực thi nghĩa vụ

Trong ví dụ, `AUDIT_EXPORT` là **obligation**. PDP chỉ mô tả “chỉ được export nếu nghĩa vụ audit bắt buộc được thực hiện”; PEP phải thực thi điều kiện đó. Nếu không thể ghi audit theo chính sách bắt buộc, PEP phải **không** phục vụ file.

```text
PDP trả PERMIT + AUDIT_EXPORT
          |
          v
PEP thực hiện audit bắt buộc thành công?
    Không -> KHÔNG export
    Có   -> tiếp tục export theo các điều kiện bảo vệ hiện hành
```

Không phải mọi hệ thống đều yêu cầu audit đồng bộ trước khi thực thi. Nếu audit chỉ là telemetry không bắt buộc, cần mô hình hóa nó thành công việc phù hợp thay vì coi nhầm là obligation chặn truy cập. Đây là lựa chọn chính sách và độ tin cậy của từng nghiệp vụ.

### 6.2. Kết nối PDP với PEP/PIP/PAP ở API

Ví dụ pseudocode mô tả điểm thực thi quyền. Các interface như `pip`, `policyProvider`, `exportService` và `writeRequiredAudit` cần được hiện thực bằng dịch vụ thật:

```ts
app.post("/tenants/:tenantId/documents/:id/export", requireAuth,
  async (req, res) => {
    // 1. PEP chỉ dùng principal đã được middleware xác thực.
    const principal = req.auth.principal;
    const tenantId = req.params.tenantId;

    // 2. PIP trả membership/thuộc tính từ server, không từ request body.
    const subject = await pip.loadSubjectForTenant(principal, tenantId);
    const document = await documents.findWithinTenant(tenantId, req.params.id);
    if (!document) return res.sendStatus(404);
    const environment = await pip.loadVerifiedEnvironment(req.auth);

    // 3. PAP đã phát hành policy; PDP nhận đúng phiên bản áp dụng.
    const policyVersion = await policyProvider.currentVersion("documents");
    const decision = decide({
      subject,
      action: "document:export", // Action cố định của endpoint
      resource: document,
      environment,
      policyVersion,
    });

    // 4. PEP chỉ tiếp tục với PERMIT hợp lệ.
    if (decision.effect !== "PERMIT") {
      await auditDecision(principal, document.id, decision);
      return res.sendStatus(403); // Có thể dùng 503 cho lỗi PDP/PIP.
    }

    if (decision.obligations?.includes("AUDIT_EXPORT")) {
      const recorded = await writeRequiredAudit(principal, document.id, decision);
      if (!recorded) return res.sendStatus(503);
    }

    // Cần áp dụng thêm bảo vệ thay đổi dữ liệu/quyền trong khi tạo export.
    return exportService.queueAuthorizedExport(principal, document, res);
  });
```

Đoạn này diễn giải trách nhiệm, **không phải ứng dụng chạy độc lập**. Với hệ thống thật, PEP phải xử lý lỗi PIP/PDP theo hướng fail closed, không dùng body/header chưa xác minh làm principal, và không trả lý do nội bộ nhạy cảm cho client. Nếu job export xử lý sau, nó cần tái kiểm tra phạm vi dữ liệu và quyền theo chính sách tại thời điểm thực thi hoặc sử dụng một bằng chứng ủy quyền có phạm vi, thời hạn và ràng buộc rõ ràng.

## 7. PDP chạy trong ứng dụng hay dưới dạng dịch vụ riêng?

| Phương án | Ưu điểm | Hạn chế/cần kiểm soát |
| --- | --- | --- |
| **Embedded/local PDP** trong API | Độ trễ thấp, ít phụ thuộc mạng, dễ dùng hàm thuần để test | Nhiều service phải cùng cập nhật policy; nguy cơ lệch phiên bản hoặc bỏ qua điểm kiểm tra |
| **Remote/central PDP** dùng API nội bộ | Một nơi quyết định thống nhất, quản lý policy và audit đánh giá tập trung hơn | Tăng độ trễ/phụ thuộc sẵn sàng, cần timeout, xác thực giữa dịch vụ, giới hạn tải và fail closed |
| **PDP sidecar hoặc agent** | Policy evaluator gần workload, có thể cập nhật tập trung | Cần phân phối policy an toàn, xử lý policy cũ, giám sát đồng bộ và tài nguyên vận hành |

Không có một phương án tốt cho mọi quy mô. Hệ thống ít API có thể dùng thư viện chung với policy version. Hệ thống lớn có thể chọn PDP service/sidecar để tránh mỗi nhóm tự định nghĩa khác nhau. **Dù đặt ở đâu, PEP vẫn phải hiện diện trên mọi đường thao tác nhạy cảm**, bao gồm batch job, file download, background worker và API nội bộ.

### 7.1. Caching quyết định PDP

Cache giúp giảm độ trễ nhưng có thể giữ lại `PERMIT` sau khi quyền bị thu hồi hoặc tài nguyên chuyển tenant. Nếu áp dụng cache, key phải phân biệt ít nhất:

- Chủ thể đã xác thực, tenant/membership và các yếu tố của grant liên quan.
- Action và tài nguyên cụ thể (kể cả các thuộc tính ảnh hưởng đến policy).
- Phiên bản policy, trạng thái/phiên bản ACL hoặc bản ghi liên quan.
- Các điều kiện môi trường làm thay đổi kết quả, chẳng hạn mức MFA, thời gian và trạng thái thiết bị.

Không cache vô thời hạn một `PERMIT` có điều kiện MFA trong 10 phút. TTL phải **không vượt** hiệu lực thực tế của những điều kiện dễ thay đổi, và cần cơ chế invalidation khi role, membership, ACL hoặc policy đổi. Trong tình huống rủi ro cao, tốt hơn là đánh giá lại tại điểm thực thi.

### 7.2. Tính mới của thuộc tính và thay đổi đồng thời

Quyết định tại thời điểm (t_1) có thể không còn hợp lệ ở (t_2): tài liệu bị khóa, owner đổi, membership bị thu hồi. Đối với update/delete, PEP cần transaction, cập nhật có điều kiện hoặc kiểm tra phiên bản để tránh lỗi **time-of-check to time-of-use (TOCTOU)**. PDP thuần hàm không tự giải quyết race condition khi cơ sở dữ liệu thay đổi.

Với truy vấn danh sách, tìm kiếm hoặc export nhiều bản ghi, PDP/PEP cần kiểm tra đúng **tập tài nguyên** hoặc áp dụng bộ lọc quyền đáng tin cậy. Việc cho phép đọc **một** tài liệu không thể thay thế kiểm tra đối với toàn bộ kết quả trả về.

## 8. Chính sách, phiên bản và khả năng giải thích

PAP quản lý chính sách; PDP cần biết mình đang đánh giá **bản nào**. Một vòng đời cơ bản:

```text
Soạn policy -> Review -> Test -> Phê duyệt -> Publish phiên bản
       -> PDP tải policy đã phát hành -> Đánh giá -> Audit
       -> Theo dõi và rollback khi cần
```

Để quyết định có thể kiểm tra và tái hiện, nên xác định:

1. **Policy ID/version:** bản chính sách có hiệu lực cho yêu cầu.
2. **Thuật toán kết hợp:** các rule và policy mâu thuẫn được giải quyết như thế nào.
3. **Nguồn/phiên bản thuộc tính:** membership, owner, ACL, environment được lấy từ đâu và mới tới mức nào.
4. **Reason code ổn định:** giải thích ở mức phù hợp mà không vô tình lộ bí mật.
5. **Obligation/advice:** trách nhiệm nào PEP phải thực thi, chính sách nào chỉ đưa gợi ý.

Ví dụ một sự kiện audit:

```json
{
  "requestId": "req_781",
  "subjectId": "an",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "action": "document:export",
  "decision": "DENY",
  "reason": "RESTRICTED_EXPORT",
  "policyId": "document-policy",
  "policyVersion": "documents-v4",
  "decisionPoint": "documents-pdp"
}
```

Audit giúp nhận biết quyết định khác thường, thay đổi policy gây mở rộng quyền, hoặc truy cập vượt tenant. Tránh ghi raw token, cookie, nội dung tài liệu nhạy cảm hay dữ liệu cá nhân không cần thiết. Nếu PDP và PEP ghi log riêng, cần correlation/request ID để nối đúng quyết định với thao tác đã thực thi.

## 9. Lỗ hổng khi thiết kế hoặc tích hợp PDP sai

| Lỗi thường gặp | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| PEP bỏ qua PDP ở một endpoint | Gọi trực tiếp API để vượt kiểm tra UI | Mọi đường nhạy cảm đi qua PEP và test tích hợp |
| PDP chỉ kiểm tra role | IDOR/BOLA, sửa tài liệu của người khác | Kiểm tra object-level, owner và resource attributes |
| Role tenant `T1` được áp sang `T2` | Truy cập xuyên tenant | Role/permission gắn đúng membership của tài nguyên |
| PDP tin thuộc tính do client khai | Giả role, owner, MFA hoặc tenant | PIP/PEP dựng từ nguồn tin cậy, validate schema |
| PDP lỗi nhưng PEP cho phép | Mở quyền khi dịch vụ bảo mật ngừng hoạt động | Fail closed, timeout và monitoring |
| Rule mới không áp dụng nhưng coi là cho phép | Action mới vô tình có quyền | Deny by default cho `NOT_APPLICABLE` |
| `permit-overrides` bỏ qua rule cấm bắt buộc | Vượt ranh giới bảo vệ dữ liệu | Thiết kế/kiểm thử thuật toán kết hợp đúng |
| Cached `PERMIT` quá hạn | Quyền bị thu hồi vẫn còn tác dụng | TTL, invalidation, policy/ACL version và recheck |
| PEP bỏ qua obligation | Export mà không hoàn tất yêu cầu bắt buộc | PEP xác nhận nghĩa vụ trước khi thực thi |
| Kiểm tra xong, dữ liệu đổi trước khi ghi | TOCTOU, vi phạm trạng thái tài nguyên | Transaction/cập nhật có điều kiện và recheck phù hợp |

**PDP đúng không bảo đảm hệ thống an toàn nếu PEP gọi sai hoặc không thực thi quyết định.** Ngược lại, PEP chỉ gọi một hàm `isAuthenticated()` cũng không thay thế được authorization theo policy.

## 10. Ma trận kiểm thử PDP và tích hợp

Cần kiểm thử cả **logic quyết định** lẫn **đường thực thi** trên API thật:

| Tình huống | Kết quả đánh giá mong đợi | Kỳ vọng tại PEP/API |
| --- | --- | --- |
| `editor` cùng tenant sửa tài liệu mình sở hữu và chưa khóa | `PERMIT` | Thao tác được thực hiện |
| `viewer` yêu cầu `document:update` | `DENY: ACTION_NOT_GRANTED` | Không sửa dữ liệu |
| `editor` sửa tài liệu người khác | `DENY: OBJECT_ACCESS_DENIED` hoặc `NOT_OWNER_OR_ADMIN` | Không sửa dữ liệu |
| Chủ thể có role ở `T1`, tài liệu ở `T2` | `DENY: TENANT_MISMATCH` | Không lộ dữ liệu `T2` |
| Tài khoản bị vô hiệu | `DENY: INVALID_SUBJECT` | Không thực thi |
| Tài liệu đã archived | `DENY: DOCUMENT_ARCHIVED` | Không thực thi |
| Publisher export tài liệu `restricted` | `DENY: RESTRICTED_EXPORT` | Không tạo file |
| Publisher export tài liệu chuẩn, MFA cách 3 phút | `PERMIT` với `AUDIT_EXPORT` | Chỉ tạo export khi audit bắt buộc hoàn tất |
| MFA cách quá 10 phút | `DENY: MFA_NOT_FRESH` | Không xuất dữ liệu |
| Không có thuộc tính MFA tin cậy | `INDETERMINATE` | Không xuất dữ liệu |
| PIP không phản hồi | `INDETERMINATE` hoặc lỗi đánh giá | PEP không cấp quyền |
| Action mới chưa được cấp trong policy | `DENY`/`NOT_APPLICABLE` | PEP từ chối |
| PDP remote hết thời gian phản hồi | Không nhận được `PERMIT` hợp lệ | API fail closed |
| Sửa token/header `role=tenant_admin` từ client | Danh tính/role thật vẫn áp dụng | Không có bypass |
| Thu hồi membership sau khi cache `PERMIT` | Quyền mới bị từ chối sau khi thu hồi có hiệu lực | Cache không phục vụ quyền cũ trái chính sách |
| Một route bỏ kiểm tra quyền | Unit test PDP có thể vẫn pass | Integration test phải phát hiện bypass |
| Bulk export chứa một tài nguyên trái quyền | Không được cho phép toàn bộ dữ liệu chưa lọc | Không trả dữ liệu trái phép |

Các **unit test** nên đánh giá policy với dữ liệu cố định, bao gồm ranh giới thời gian, `null`, kết quả `INDETERMINATE`, phiên bản policy và thuật toán kết hợp. **Integration test** phải gọi endpoint/worker thật để kiểm tra principal được xác minh, PIP trả dữ liệu tin cậy, PEP xử lý mọi effect và obligation, không có đường gọi tắt.

### Bài tập tình huống

Trong tenant `T1`, Lan có role `publisher` và quyền `document:export`. Tài liệu `A` là `standard`, Lan được đọc, phiên MFA mới 4 phút; tài liệu `B` thuộc loại `restricted`; tài liệu `C` là `standard` nhưng ở tenant `T2`. Ở một lần gọi khác, PIP không truy xuất được thời điểm MFA của Lan.

**Câu hỏi:** PDP và PEP nên xử lý việc xuất `A`, `B`, `C` và lần yêu cầu thiếu dữ liệu MFA như thế nào?

**Đáp án:** `A` có thể nhận **PERMIT** nếu các điều kiện khác đều đạt, kèm obligation audit; PEP phải đáp ứng obligation trước khi xuất. `B` nhận **DENY** vì phân loại `restricted`. `C` nhận **DENY** vì membership/role của `T1` không áp dụng tại `T2`. Nếu không có bằng chứng MFA bắt buộc, PDP có thể trả **INDETERMINATE**; PEP **không được xuất** tài liệu. Danh tính hợp lệ và permission nền không thay thế các điều kiện trên.

## 11. Ghi nhớ

- **PDP (Policy Decision Point)** là thành phần **đánh giá chính sách** và trả quyết định cho một yêu cầu cụ thể. **PEP** mới là nơi chặn/thực thi hành động.
- **PAP** quản lý chính sách và phiên bản; **PIP** cung cấp thuộc tính tin cậy. PDP kết hợp **subject, action, resource, environment** theo policy.
- RBAC cung cấp quyền nền; ABAC, quyền cấp đối tượng, tenant và ngữ cảnh quyết định quyền áp dụng **trên dữ liệu thực tế**.
- `PERMIT` có thể đi kèm **obligation** mà PEP phải thực hiện. `DENY`, `NOT_APPLICABLE`, `INDETERMINATE` hoặc lỗi PDP **không được tự biến thành cho phép**.
- Dùng **deny by default**, fail closed, phiên bản policy, kiểm soát cache và tính mới của thuộc tính; bảo vệ thao tác ghi trước race condition.
- Kiểm thử **cả logic PDP lẫn điểm thực thi PEP**, và ghi audit phù hợp để phát hiện IDOR/BOLA, truy cập xuyên tenant, quyền bị thu hồi và những đường API bỏ qua kiểm tra.
