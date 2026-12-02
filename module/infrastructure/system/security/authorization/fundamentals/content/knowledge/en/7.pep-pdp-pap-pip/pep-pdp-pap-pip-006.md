# PDP lấy attribute từ PIP: Thu thập dữ liệu để quyết định cấp quyền

Trong kiến trúc phân quyền, **Policy Decision Point (PDP)** cần biết nhiều hơn việc người dùng đã đăng nhập. Để quyết định một yêu cầu có được thực hiện hay không, PDP phải đánh giá thuộc tính của **chủ thể (subject)**, **hành động (action)**, **tài nguyên (resource)** và **ngữ cảnh (context)** theo chính sách hiện hành. Nguồn cấp những thuộc tính cần thiết cho PDP được gọi là **Policy Information Point (PIP)**.

Bài học thuộc chương **PEP PDP PAP PIP** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung tập trung vào cách PDP lấy, kiểm chứng và sử dụng attribute từ PIP khi thực thi RBAC, ABAC, quyền cấp đối tượng và tenant trên server; đồng thời giải quyết lỗi dữ liệu, hiệu lực cache, kiểm toán và kiểm thử các lỗ hổng truy cập.

> **Thông điệp chính:** PIP cung cấp dữ kiện; PDP áp dụng chính sách để đưa ra quyết định; PEP thực thi quyết định trên yêu cầu thực tế. Dữ liệu không đáng tin cậy hoặc không đủ để đánh giá chính sách thì không được coi là cơ sở để cấp quyền.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của PIP trong luồng PEP → PDP → PIP và mối liên hệ với PAP.
2. Nhận diện loại attribute mà PDP cần truy xuất từ nguồn tin cậy để kiểm tra RBAC, ABAC, ownership và tenant.
3. Thiết kế hợp đồng truy vấn và phản hồi giữa PDP với PIP, gồm kiểu dữ liệu, nguồn gốc, tính đầy đủ, phiên bản và thời hạn hiệu lực.
4. Xử lý thiếu dữ liệu, lỗi truy vấn, timeout, cache cũ và thay đổi tài nguyên theo nguyên tắc **fail closed**.
5. Triển khai và kiểm thử một luồng cấp quyền trên server có thể kiểm toán.

## 2. Vai trò của PDP và PIP trong kiến trúc phân quyền

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| **PEP – Policy Enforcement Point** | Chặn yêu cầu tại server, gửi thông tin yêu cầu tới PDP, thi hành quyết định | Middleware hoặc handler API bảo vệ `PATCH /reports/:id` |
| **PDP – Policy Decision Point** | Đánh giá chính sách với những thuộc tính đã được xác thực; quyết định `Permit`, `Deny` hoặc lỗi đánh giá | Xét người dùng có được sửa báo cáo đang khóa hay không |
| **PIP – Policy Information Point** | Truy xuất/cung cấp attribute từ hệ thống nguồn đáng tin cậy | Tra membership tenant, vai trò, chủ sở hữu báo cáo, mức phân loại, trạng thái khóa |
| **PAP – Policy Administration Point** | Quản lý, duyệt, phân phối và phiên bản hóa chính sách | Cấu hình quy tắc “không cho sửa báo cáo đã chốt” |

PIP **không có nghĩa là một database duy nhất**. Đây là vai trò kiến trúc: PIP có thể là adapter gọi database, dịch vụ directory/identity, hệ thống phân loại tài liệu, entitlement service, session store hoặc dịch vụ ngữ cảnh. Một hệ thống có thể có nhiều PIP, mỗi nơi chịu trách nhiệm cho một nhóm thuộc tính riêng.

**Xác thực (authentication)** xác nhận subject là ai, ví dụ `subjectId = u-17` qua phiên đăng nhập. **Cấp quyền (authorization)** trả lời người đó có được thực hiện `report:update` trên `report-42` tại thời điểm hiện tại hay không. `subjectId` đã xác thực là đầu vào, chưa phải kết luận `Permit`.

### Luồng điển hình

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant E as PEP / API server
    participant D as PDP
    participant I as PIP
    participant S as Nguồn dữ liệu tin cậy
    participant A as PAP / Policy store

    U->>E: PATCH /reports/R42
    E->>E: Xác thực phiên, lấy subjectId, action, resourceId
    E->>D: evaluate(subjectId, action, resourceId, sessionId)
    D->>A: Lấy chính sách/phiên bản hiện hành (có thể cache)
    A-->>D: Quy tắc và phiên bản
    D->>I: Lấy attribute cần cho các quy tắc
    I->>S: Đọc membership, roles, report, session
    S-->>I: Dữ liệu từ nguồn có thẩm quyền
    I-->>D: Attribute đã chuẩn hóa hoặc lỗi
    D->>D: Kiểm tra phạm vi + đánh giá chính sách
    D-->>E: Permit / Deny / Indeterminate + mã lý do
    alt Permit và đủ điều kiện thực thi
      E->>E: Kiểm tra ràng buộc khi ghi và thực hiện hành động
      E-->>U: Phản hồi thành công
    else Deny hoặc Indeterminate
      E-->>U: Từ chối (403/404 theo chính sách API)
    end
```

Sơ đồ minh họa **PDP chủ động lấy attribute** (*PDP pull*). Một kiến trúc khác có thể để PEP lấy trước thuộc tính từ PIP rồi gửi một gói dữ liệu cho PDP (*PEP push*). Cả hai đều hợp lệ nếu nguồn dữ liệu được xác thực, hợp đồng rõ ràng và PDP không tin dữ liệu do client tự khai báo. Với PAP, một PDP cũng có thể giữ chính sách đã được phân phối sẵn thay vì gọi PAP cho từng request.

## 3. Attribute nào cần lấy từ PIP?

Giả sử Alice muốn đọc báo cáo `R42` thuộc tenant `acme`. Alice đăng nhập hợp lệ, mang vai trò `analyst` trong tenant này; báo cáo được gắn nhãn `restricted`. PDP cần đủ dữ kiện để đánh giá những chính sách liên quan.

| Nhóm attribute | Ví dụ | Nguồn PIP đề xuất | Cách dùng trong quyết định |
|---|---|---|---|
| Subject | `subject.id`, `subject.active`, `subject.clearance` | User directory hoặc hồ sơ nhân sự có thẩm quyền | Tài khoản còn hoạt động không? Có mức truy cập phù hợp không? |
| Vai trò/quyền | `rolesByTenant[acme] = ["analyst"]` | Role/entitlement service | Có quyền RBAC với hành động đang xét không? |
| Membership | `memberTenantIds = ["acme", "beta"]` | Tenant membership service | Subject có thật sự thuộc tenant hiện hoạt không? |
| Resource | `report.tenantId`, `report.ownerId`, `report.classification`, `report.locked` | Report service/database | Có vượt tenant, sai chủ sở hữu, nhãn nhạy cảm hoặc trạng thái cấm sửa không? |
| Session/context | `activeTenantId`, `mfaVerified`, `sessionExpiresAt` | Session service hoặc identity gateway đã xác minh | Người dùng đang hoạt động trong tenant nào? Có đủ điều kiện MFA? |
| Environment | Thời gian hiện tại, mạng nội bộ, khu vực vận hành | Clock/server context, network gateway tin cậy | Có thỏa giới hạn thời gian hay vị trí không? |

**Hành động (`report:read`, `report:update`)** thường được xác định ở server từ route và nghiệp vụ. `resourceId` có thể xuất phát từ URL do client cung cấp nhưng **thuộc tính thật của tài nguyên** phải được tra từ nguồn tin cậy bằng ID đó. Không nhận `resource.tenantId`, `ownerId`, `classification` hay `roles` từ JSON body rồi dùng trực tiếp để cấp quyền.

### Phân biệt attribute và claim

JWT có thể chứa claim như `sub`, `roles`, `tenant_id`. Tuy nhiên không phải claim nào cũng còn hiệu lực tại thời điểm yêu cầu: người dùng có thể đã bị gỡ vai trò, mất membership hoặc tài khoản bị khóa sau khi token được phát hành. Claim đã ký giúp kiểm tra tính toàn vẹn, nhưng **độ mới của dữ liệu** phụ thuộc vào thiết kế hệ thống. Quyền có nguy cơ cao thường cần PIP đọc trạng thái hiện hành hoặc dùng cache có cơ chế vô hiệu hóa khi thu hồi quyền.

## 4. Chọn attribute theo chính sách áp dụng

Ví dụ bộ chính sách:

```text
P1 (Tenant boundary): Deny nếu subject không thuộc activeTenant
                      hoặc resource.tenantId khác activeTenant.
P2 (Inactive subject): Deny nếu subject.active == false.
P3 (Restricted read): Deny report:read nếu report.classification == restricted
                      và subject.clearance != restricted.
P4 (Locked update):   Deny report:update nếu report.locked == true.
P5 (Role/ownership):  Permit report:read nếu role có quyền đọc;
                      Permit report:update nếu owner hoặc editor hợp lệ.
P6 (Default):         Deny nếu không có Permit phù hợp.
```

PDP cần biết các khóa attribute được tham chiếu bởi quy tắc có thể áp dụng. Với `report:read`, `report.locked` có thể không cần thiết nếu chính sách khóa chỉ áp dụng `report:update`; với `report:update`, vẫn phải kiểm tra tenant, account, ownership/role và `locked`. Đây là cơ sở cho việc **truy xuất có chọn lọc**, tránh tải tất cả hồ sơ người dùng hoặc toàn bộ bản ghi tài nguyên cho mỗi lần đánh giá.

Quy trình lấy dữ liệu nên đi theo các bước:

1. **Nhận yêu cầu đã được xác thực:** subject/session do PEP lấy từ middleware xác thực; action ánh xạ ở server; resource ID là chỉ số tra cứu, chưa phải thuộc tính đáng tin.
2. **Xác định chính sách và phụ thuộc dữ liệu:** PDP lấy phiên bản chính sách hiện hành, xác định những attribute nào cần để đánh giá các quy tắc liên quan. Có thể gom nhiều yêu cầu thành một truy vấn PIP.
3. **Gọi PIP bằng định danh và ngữ cảnh đáng tin:** lấy membership và roles của subject, metadata tài nguyên thực, thông tin phiên đăng nhập và tín hiệu ngữ cảnh.
4. **Chuẩn hóa và kiểm tra attribute:** xác minh kiểu dữ liệu, trạng thái, tenant, nguồn gốc và độ mới; phân biệt giá trị không tồn tại với lỗi truy xuất.
5. **Đánh giá chính sách:** dùng dữ kiện đã kiểm tra để xét `Deny`/`Permit`; định nghĩa thuật toán kết hợp nhiều quy tắc, ví dụ deny-overrides.
6. **Trả quyết định cho PEP:** kèm mã lý do, phiên bản policy và dữ liệu audit cần thiết; PEP từ chối nếu không nhận được quyết định cho phép hợp lệ.

Đôi khi PDP gọi PIP nhiều vòng: sau khi đọc `resource.type`, PDP mới biết cần truy xuất thêm `resource.classification` hoặc quan hệ nhóm. Cần giới hạn số vòng để tránh độ trễ bất thường và ngăn chính sách không bao giờ đánh giá xong.

## 5. Thiết kế hợp đồng dữ liệu giữa PDP và PIP

Một API PIP nên có **đầu vào là định danh đã kiểm chứng và tập attribute được phép truy xuất**, thay vì API mở cho phép người gọi đọc mọi thông tin. Dạng hợp đồng minh họa:

```json
{
  "requestId": "req-381",
  "subjectId": "u-17",
  "resource": { "type": "report", "id": "R42" },
  "sessionId": "verified-session-id",
  "requiredAttributes": [
    "subject.active",
    "subject.rolesByTenant",
    "subject.memberTenantIds",
    "resource.tenantId",
    "resource.classification",
    "context.activeTenantId"
  ]
}
```

`sessionId` ở đây là định danh nội bộ có nguồn gốc từ middleware xác thực, **không phải giá trị tin trực tiếp từ client**. Kênh PDP ↔ PIP phải xác thực dịch vụ và giới hạn quyền truy vấn. Nếu PIP truy cập nhiều tenant, chỉ cấp các attribute tối thiểu cần cho quyết định và có kiểm soát phạm vi.

Phản hồi có thể kèm metadata để hỗ trợ đánh giá an toàn:

```json
{
  "requestId": "req-381",
  "attributes": {
    "subject.active": true,
    "subject.rolesByTenant": { "acme": ["analyst"] },
    "subject.memberTenantIds": ["acme"],
    "resource.tenantId": "acme",
    "resource.classification": "restricted",
    "context.activeTenantId": "acme"
  },
  "sources": {
    "subject.rolesByTenant": "entitlement-service",
    "resource.classification": "report-service"
  },
  "resourceVersion": "report-rev-28",
  "retrievedAt": "2026-11-28T10:00:00Z"
}
```

Đây là ví dụ hợp đồng, không phải chuẩn bắt buộc. Trong thực tế, cần định nghĩa bổ sung `schemaVersion`, kiểu dữ liệu, quyền truy cập attribute, độ mới tối đa và mã lỗi. Thông tin nguồn, `retrievedAt` và `resourceVersion` hỗ trợ truy vết, nhưng **chỉ có timestamp không chứng minh dữ liệu đã được xác thực**.

### Phân biệt bốn tình huống rất dễ nhầm

| Phản hồi PIP | Ý nghĩa | PDP nên làm gì? |
|---|---|---|
| `roles = []` từ nguồn xác thực, đúng schema | Đã tra cứu thành công và subject không có role | Không cấp quyền dựa trên role |
| `resourceId` không tồn tại | Không có tài nguyên để ủy quyền | Không cấp quyền; PEP chọn phản hồi lỗi phù hợp |
| Thiếu trường `resource.classification` dù chính sách bắt buộc dùng | Không đủ dữ liệu để đánh giá an toàn | `Indeterminate` và từ chối thực thi |
| Timeout hoặc lỗi kết nối tới entitlement service | Không có bằng chứng tin cậy về role hiện hành | `Indeterminate` và từ chối thực thi |

Không được thay thuộc tính thiếu bằng giá trị thuận lợi như `classification = public`, `roles = [admin]` hay `active = true`. Với ABAC, phân biệt **“giá trị hợp lệ nhưng không thỏa điều kiện”** và **“không có giá trị đáng tin để đánh giá”** là điều quyết định an toàn của hệ thống.

## 6. Ví dụ TypeScript: PDP gọi PIP rồi ra quyết định

Đoạn mã sau mô tả đường đi chính của một dịch vụ kiểm tra quyền. Các hàm đọc dữ liệu do PIP triển khai được giả định đã xác thực nguồn, kiểm tra schema và trả đúng kiểu. `VerifiedIdentity` do middleware xác thực ở server tạo; không do client truyền trực tiếp.

```ts
type Action = "report:read" | "report:update";
type Effect = "Permit" | "Deny" | "Indeterminate";
type Role = "analyst" | "editor";

type VerifiedIdentity = { subjectId: string; sessionId: string };
type AuthzRequest = {
  identity: VerifiedIdentity;
  action: Action;
  resourceId: string;
};

type SubjectAttributes = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

type ResourceAttributes = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "restricted";
  locked: boolean;
  version: string;
};

type SessionAttributes = {
  subjectId: string;
  activeTenantId: string;
  mfaVerified: boolean;
  valid: boolean;
};

interface PIP {
  getSubject(subjectId: string): Promise<SubjectAttributes | null>;
  getResource(resourceId: string): Promise<ResourceAttributes | null>;
  getSession(sessionId: string): Promise<SessionAttributes | null>;
}

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
  resourceVersion?: string;
};

const policyVersion = "report-policy-v3"; // lấy từ bộ policy đã triển khai

async function authorize(request: AuthzRequest, pip: PIP): Promise<Decision> {
  const deny = (reasonCode: string, resourceVersion?: string): Decision => ({
    effect: "Deny", reasonCode, policyVersion, resourceVersion,
  });

  let subject: SubjectAttributes | null;
  let resource: ResourceAttributes | null;
  let session: SessionAttributes | null;
  try {
    [subject, resource, session] = await Promise.all([
      pip.getSubject(request.identity.subjectId),
      pip.getResource(request.resourceId),
      pip.getSession(request.identity.sessionId),
    ]);
  } catch {
    // Bao gồm lỗi mạng, timeout hoặc lỗi chuẩn hóa thuộc tính.
    return { effect: "Indeterminate", reasonCode: "pip_error", policyVersion };
  }

  if (!subject || !resource || !session) return deny("missing_entity_or_session");

  // Không tin chỉ vào kết quả tra ID; kiểm tra cả tính nhất quán của identity.
  if (subject.id !== request.identity.subjectId ||
      session.subjectId !== subject.id || !session.valid || !subject.active) {
    return deny("invalid_subject_or_session", resource.version);
  }

  const tenantId = session.activeTenantId; // từ session store, không từ request body
  if (!subject.memberTenantIds.includes(tenantId) ||
      resource.tenantId !== tenantId) {
    return deny("tenant_boundary", resource.version);
  }

  const roles = subject.rolesByTenant[tenantId];
  // Nếu thiếu dữ liệu roles bắt buộc cho tenant đang hoạt động: fail closed.
  if (!Array.isArray(roles)) {
    return { effect: "Indeterminate", reasonCode: "missing_roles",
             policyVersion, resourceVersion: resource.version };
  }

  if (request.action === "report:read") {
    if (resource.classification === "restricted" &&
        subject.clearance !== "restricted") {
      return deny("insufficient_clearance", resource.version);
    }
    const canRead = roles.includes("analyst") || roles.includes("editor") ||
                    resource.ownerId === subject.id;
    return canRead
      ? { effect: "Permit", reasonCode: "read_granted", policyVersion,
          resourceVersion: resource.version }
      : deny("no_read_grant", resource.version);
  }

  if (request.action === "report:update") {
    if (resource.locked) return deny("resource_locked", resource.version);
    const canUpdate = roles.includes("editor") || resource.ownerId === subject.id;
    return canUpdate
      ? { effect: "Permit", reasonCode: "update_granted", policyVersion,
          resourceVersion: resource.version }
      : deny("no_update_grant", resource.version);
  }

  return deny("unsupported_action", resource.version);
}
```

Ở đây, `Promise.all` minh họa ba truy vấn độc lập có thể thực hiện song song nhằm giảm độ trễ. Trong hệ thống thật, PIP có thể gom dữ liệu từ nhiều nguồn hoặc trì hoãn truy vấn thuộc tính chưa cần dùng. `Promise.all` **không làm cho dữ liệu từ ba nguồn cùng có một ảnh chụp giao dịch (snapshot)**; nếu yêu cầu nhất quán cao, cần cơ chế version, transaction hoặc quy trình đánh giá bổ sung.

Điểm cần quan sát:

- PDP không tin vai trò hoặc `tenantId` do client gửi. Nó đọc `memberTenantIds`, `rolesByTenant`, `resource.tenantId` và tenant hiện hoạt từ các nguồn tin cậy.
- Quyền RBAC (`analyst`, `editor`) chỉ tạo cơ sở cho phép sau khi đã vượt qua các chốt chặn account, phiên đăng nhập và ranh giới tenant.
- ABAC dùng `classification`, `clearance`, `locked`; quyền cấp đối tượng dùng `ownerId`. Có thể có nhiều chính sách cùng áp dụng mà kết quả cuối vẫn phải tuân thủ quy tắc từ chối.
- Truy vấn PIP lỗi cho ra `Indeterminate`; **PEP phải xem `Indeterminate` như từ chối thực thi**. Mẫu này dùng `Deny` cho subject/tài nguyên/phiên không tồn tại, và `Indeterminate` cho lỗi truy vấn hoặc thiếu dữ liệu role bắt buộc.
- Mã giả định schema đã được kiểm tra bởi PIP. Nếu một hệ thống trả dữ liệu JSON tùy ý, cần validate loại và tính đầy đủ trước khi chạy chính sách; không dùng ép kiểu TypeScript (`as`) để thay thế kiểm tra runtime.
- Ví dụ không bao gồm kiểm soát MFA; có thể thêm điều kiện `session.mfaVerified` vào chính sách áp dụng cho thao tác nhạy cảm nếu nghiệp vụ yêu cầu.

### PEP phải kiểm tra kết quả theo nguyên tắc từ chối mặc định

```ts
// Pseudocode trong API handler; không phải toàn bộ ứng dụng có thể chạy ngay.
async function updateReportHandler(req: HttpRequest, pip: PIP) {
  const identity = requireVerifiedIdentity(req); // xử lý xác thực phía server
  const resourceId = req.params.reportId;

  const decision = await authorize({
    identity,
    action: "report:update", // ánh xạ ở server từ route
    resourceId,
  }, pip);

  await auditAuthorizationDecision(identity.subjectId, resourceId, decision);
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Tránh TOCTOU: so khớp resourceVersion / khóa và kiểm tra điều kiện
  // an toàn một lần nữa ngay trong transaction ghi dữ liệu.
  return updateReportConditionally(resourceId, decision.resourceVersion!, req.body);
}
```

Các hàm `requireVerifiedIdentity`, `auditAuthorizationDecision`, `forbiddenResponse` và `updateReportConditionally` là ký hiệu minh họa. Phần cập nhật phải được bảo vệ khỏi thay đổi trạng thái sau lúc PDP đọc dữ liệu: báo cáo có thể vừa bị chuyển sang `locked`, bị chuyển quyền sở hữu hoặc thay tenant giữa hai bước. Một thao tác ghi có điều kiện theo `resourceVersion` hoặc đánh giá/ghi trong transaction phù hợp giúp giảm rủi ro **time-of-check to time-of-use (TOCTOU)**. Nếu nguồn dữ liệu phân tán không hỗ trợ transaction chung, cần chỉ rõ mức độ nhất quán được chấp nhận và biện pháp kiểm tra lại.

## 7. Chọn chiến lược truy vấn: PDP pull hay PEP push?

| Tiêu chí | PDP pull từ PIP | PEP push attribute tới PDP |
|---|---|---|
| Ai thu thập dữ liệu? | PDP (trực tiếp hoặc qua adapter PIP) | PEP thu thập từ PIP rồi gửi kèm yêu cầu |
| Tính nhất quán nguồn | PDP kiểm soát logic truy vấn thuộc tính cần thiết | PEP cần bảo đảm dữ liệu đã được xác thực và đúng schema |
| Tối ưu số lần gọi | PDP có thể chỉ lấy attribute được chính sách tham chiếu | PEP có thể gửi sẵn dữ liệu đã đọc ở nghiệp vụ, giảm truy vấn lặp |
| Coupling | PDP cần có khả năng kết nối tới các PIP | PEP cần biết hợp đồng attribute mà PDP yêu cầu |
| Rủi ro thường gặp | Tăng độ trễ và phụ thuộc nhiều dịch vụ tại thời điểm quyết định | Gửi dữ liệu không đáng tin, bị thiếu hoặc lỗi thời |

Hai cách không loại trừ nhau. PDP có thể nhận subject ID và action từ PEP, nhận một số thông tin đã được kiểm chứng, rồi tự gọi PIP để bổ sung những thuộc tính nhạy cảm. Dù chọn cách nào, phải có **hợp đồng rõ về nguồn, thời điểm và người chịu trách nhiệm xác minh từng attribute**.

## 8. Độ mới, cache và tính sẵn sàng của PIP

Mỗi quyết định đều chịu ảnh hưởng từ dữ liệu PIP. Cache giúp giảm chi phí, nhưng cache sai khóa hoặc quá hạn có thể tạo lỗ hổng cấp quyền.

### Cache theo phạm vi và phiên bản

Ví dụ `rolesByTenant` phải được cache theo **subject ID + tenant ID + phiên bản quyền/nguồn**, không thể chỉ theo `subjectId` rồi dùng lại một danh sách roles chung cho mọi tenant. Metadata tài nguyên phải có khóa phân biệt ID tài nguyên và nguồn/tenant thích hợp; không được để hai tenant dùng chung cache entry do ID nội bộ bị trùng.

Những attribute có thể thay đổi nhanh và ảnh hưởng trực tiếp tới quyền cần được kiểm soát chặt: trạng thái tài khoản, membership, role được thu hồi, nhãn phân loại, trạng thái `locked`, thời hạn phiên và MFA. Các lựa chọn thường dùng gồm TTL ngắn phù hợp mức độ rủi ro, vô hiệu hóa theo sự kiện, version/revision, và luôn đọc nguồn gốc cho hành động nhạy cảm.

**Ví dụ lỗi cache:** Alice có role `editor` lúc 09:00, bị thu hồi lúc 09:05 nhưng PDP tiếp tục dùng kết quả `editor` được cache tới 10:00. Quyết định `Permit` lúc 09:10 sẽ không phản ánh quyền hiện hành. Nếu hệ thống cam kết thu hồi quyền gần tức thời, cần cơ chế invalidation hoặc nguồn kiểm tra mới hơn. Không có một TTL mặc định phù hợp cho mọi nghiệp vụ.

### Timeout, retry và circuit breaker

- Áp dụng timeout có hạn mức để PIP không treo luồng xử lý vô thời hạn. Dùng retry giới hạn cho lỗi tạm thời, có backoff và tổng deadline cho quyết định.
- Với attribute bắt buộc, khi truy xuất thất bại, **không lấy quyền cũ không còn bảo đảm hiệu lực để tự động cho phép**; PDP trả `Indeterminate` và PEP từ chối theo chính sách an toàn.
- Circuit breaker giảm tải khi PIP đang lỗi, nhưng trạng thái open phải dẫn đến kết quả từ chối an toàn đối với những đánh giá phụ thuộc attribute đó.
- Có thể dùng cache an toàn nếu có quy tắc đã kiểm chứng về độ mới, phạm vi và hiệu lực; lựa chọn này phải được thiết kế, tài liệu hóa và kiểm thử theo yêu cầu nghiệp vụ.

### Không bỏ qua vấn đề nhất quán

Trong hệ thống phân tán, subject PIP và resource PIP có thể cập nhật ở hai thời điểm khác nhau. Một kết quả có cả `rolesByTenant` mới và `resource.ownerId` cũ không nhất thiết là ảnh chụp nhất quán. Với hành động rủi ro cao, cân nhắc ràng buộc phiên bản, khóa, kiểm tra lại khi ghi hoặc đưa những kiểm tra quan trọng vào cùng transaction có thẩm quyền.

## 9. An toàn dữ liệu và ranh giới tenant khi gọi PIP

**PIP thường có quyền đọc dữ liệu nhạy cảm hơn người dùng cuối**, vì nó phục vụ quyết định cấp quyền. Do đó, kiến trúc cần giới hạn rủi ro tại cả chiều truy vấn lẫn chiều phản hồi:

1. **Xác thực dịch vụ nội bộ:** PDP gọi PIP bằng service identity; giới hạn phương thức, loại attribute và quyền truy xuất theo nguyên tắc tối thiểu.
2. **Dùng nguồn có thẩm quyền:** tài nguyên lấy từ kho metadata chính thức; membership/role từ dịch vụ quyền phù hợp; session từ session store hoặc identity component đáng tin.
3. **Không nhận override từ client:** tránh cho `?tenantId=...`, `X-Role: admin` hoặc JSON body trở thành thuộc tính dùng để cấp quyền. Khách có thể chọn tài nguyên bằng ID, nhưng không được tự định nghĩa quyền hay metadata của nó.
4. **Giữ ngữ cảnh tenant:** luôn đối chiếu active tenant, membership và tenant của resource; không suy quyền toàn cục từ role `admin` nằm trong một tenant.
5. **Hạn chế dữ liệu trả về:** PIP chỉ xuất những attribute PDP cần, không trả nguyên hồ sơ cá nhân, token hay tài liệu nhạy cảm nếu policy không cần.
6. **Kiểm soát lỗi thông tin:** client nhận phản hồi phù hợp (`403`, `404` nếu chính sách che sự tồn tại của tài nguyên); không phơi bày lý do nội bộ như tên tenant, role của người khác hay nội dung chính sách.

Hãy chú ý một tình huống phổ biến của **IDOR/BOLA**: API nhận `reportId=R43`, PEP chỉ thấy Alice có role `analyst`, rồi trả báo cáo mà không tra `resource.tenantId`. Ở thiết kế có PIP, PDP truy vấn chính metadata của `R43` và từ chối nếu tài nguyên thuộc tenant khác. Kiểm tra phải xảy ra với **đúng đối tượng được yêu cầu**, không chỉ với vai trò chung của subject.

## 10. Kiểm toán luồng quyết định và chẩn đoán lỗi

Một bản ghi audit có cấu trúc thường cần:

| Trường | Mục đích |
|---|---|
| `requestId`, thời điểm | Ghép các log của PEP, PDP, PIP |
| `subjectId`, `activeTenantId`, `action`, `resourceId` | Xác định phạm vi hành động được kiểm tra |
| `decision`, `reasonCode` | Biết kết quả và loại lý do, gồm `pip_error`, `tenant_boundary`, `no_grant` |
| `policyVersion` | Tái hiện logic quyết định tại thời điểm xảy ra sự kiện |
| `attributeSource`, `attributeVersion` hoặc tuổi cache | Điều tra vì sao quyền dựa trên dữ liệu nào |
| Độ trễ truy vấn và mã lỗi PIP | Phân biệt lỗi phụ thuộc dữ liệu với từ chối hợp lệ |

Không ghi giá trị thuộc tính bí mật hoặc toàn bộ payload vào log. Có thể dùng ID, mã lý do và version để truy vết. Khi vận hành, theo dõi tỷ lệ quyết định `Indeterminate`, timeout PIP, cache hit/miss bất thường, lỗi truy vấn khác tenant, và độ trễ đánh giá theo từng nguồn. Những chỉ số này giúp phân biệt sai chính sách với PIP xuống cấp.

## 11. Kiểm thử: PDP có dùng đúng attribute từ PIP không?

Kiểm thử phải tác động tới **nguồn PIP**, không chỉ mock giá trị `roles` có sẵn trong request. Nên kiểm tra kết quả trước và sau khi thay đổi role, membership hoặc trạng thái của resource.

| Tình huống | Phản hồi PIP quan trọng | Kết quả mong đợi |
|---|---|---|
| Đọc cùng tenant, role hợp lệ, báo cáo `public` | `memberTenantIds` có tenant, role `analyst`, `resource.tenantId` trùng | `Permit` |
| Đọc báo cáo `restricted`, clearance thấp | Có role đọc nhưng `classification = restricted`, `clearance = standard` | `Deny` |
| Đọc đối tượng của tenant khác | Subject là `analyst` tenant A, resource thuộc tenant B | `Deny` |
| Có role nhưng đã bị thu hồi membership | `rolesByTenant` có role cũ, `memberTenantIds` không còn tenant A | `Deny` |
| Chủ sở hữu sửa báo cáo đã khóa | `ownerId` khớp, `locked = true` | `Deny` |
| Không có quyền sau khi truy vấn hợp lệ | `rolesByTenant[A] = []`, subject không sở hữu report | `Deny` theo default deny |
| Thiếu trường bắt buộc | PIP thiếu `rolesByTenant[A]` hoặc `classification` | `Indeterminate` rồi PEP từ chối |
| PIP timeout | Không lấy được nguồn attribute bắt buộc | `Indeterminate` rồi PEP từ chối |
| Phiên không còn hợp lệ | Session PIP trả `valid = false` | `Deny` |
| Thu hồi role sau khi cache đã được tạo | Role đã bị thu hồi ở nguồn có thẩm quyền | Quyết định phản ánh chính sách độ mới/thu hồi đã cam kết |
| Tài nguyên đổi trạng thái giữa kiểm tra và ghi | `resource.version` khác ở thời điểm ghi | Ghi thất bại hoặc kiểm tra lại an toàn |

Ví dụ kiểm thử tính chất quan trọng của hợp đồng PIP, ở dạng giả mã:

```ts
const pip = createFakePip({
  subject: activeAnalystInTenant("acme"),
  resource: publicReportInTenant("acme"),
  session: activeSession("acme"),
});

expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Permit");

pip.setResource(restrictedReportInTenant("acme"));
expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Deny");

pip.setResource(publicReportInTenant("other-tenant"));
expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Deny");

pip.failNextLookup(new Error("PIP unavailable"));
expect((await authorize(requestFor("report:read"), pip)).effect)
  .toBe("Indeterminate");
```

Các helper `createFakePip`, `requestFor` và các fixture ở trên chỉ minh họa chiến lược kiểm thử, không phải mã test đầy đủ đã khai báo. Ngoài unit test, integration test cần chứng minh dịch vụ thực sự đọc nguồn role/tenant và resource chính thức; kiểm thử phân quyền đa tenant phải dùng các đối tượng có ID khác nhau và cả những tình huống ID trùng trong namespace nếu kiến trúc cho phép.

## 12. Bài tập tình huống

Hệ thống lưu tài liệu theo tenant. Mai có vai trò `editor` trong tenant `alpha`. Sau khi Mai đăng nhập, quản trị viên thu hồi vai trò đó và khóa tài liệu `D-12`. JWT của Mai vẫn chứa claim `roles = ["editor"]` và chỉ hết hạn sau 30 phút. Mai gọi `PATCH /documents/D-12` ngay sau khi bị thu hồi quyền.

**Hãy thiết kế luồng quyết định:**

1. PEP xác nhận được gì từ phiên đăng nhập? Những trường nào tuyệt đối không nên lấy trực tiếp từ request body?
2. PDP nên lấy attribute nào từ PIP để xác định role hiện hành và trạng thái khóa `D-12`?
3. Nếu role mới đã bị thu hồi nhưng cache PDP vẫn chứa role cũ, điều gì cần xảy ra theo cam kết hiệu lực thu hồi của hệ thống?
4. Nếu PIP tài liệu bị timeout, PDP và PEP phải xử lý thế nào?
5. Nếu admin mở khóa tài liệu ngay sau khi PDP kiểm tra, có cần cơ chế kiểm soát trạng thái ở thời điểm ghi không?

**Gợi ý đáp án:** PEP xác thực subject và thiết lập ngữ cảnh yêu cầu; PDP lấy vai trò/membership hiện hành, tenant của tài liệu và `locked` từ các PIP có thẩm quyền. Thu hồi role phải được phản ánh trong giới hạn độ mới đã thiết kế, không dựa mù quáng vào claim cũ. Khi PIP không cung cấp dữ liệu bắt buộc, PDP trả `Indeterminate`, PEP từ chối. Việc ghi nên kiểm tra ràng buộc tenant, phiên bản tài nguyên và trạng thái ngay trong transaction/conditional write thích hợp.

## 13. Ghi nhớ

**PDP lấy attribute từ PIP** là bước thu thập sự thật cần thiết để đánh giá quyền. Mỗi thuộc tính phải có nguồn đáng tin cậy, kiểu dữ liệu rõ, phạm vi tenant chính xác và độ mới phù hợp. PDP dùng dữ liệu đó cùng các chính sách do PAP quản lý để tính quyết định; PEP ở server chỉ thực thi khi có quyết định cho phép hợp lệ. Khi nguồn PIP lỗi hoặc thiếu dữ liệu bắt buộc, hệ thống phải từ chối an toàn, đồng thời lưu đủ thông tin kiểm toán để giải thích và sửa lỗi. Cách tổ chức này giúp kết hợp RBAC, ABAC, ownership và tenant boundary mà không biến đăng nhập thành quyền truy cập mặc định.
