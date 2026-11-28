# Policy trong hệ thống Authorization

## 1. Policy là gì và giải quyết vấn đề nào?

**Authorization policy (chính sách cấp quyền)** là tập quy tắc quy định **chủ thể nào được thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào**. Khi có một yêu cầu truy cập, hệ thống áp dụng policy vào thông tin của yêu cầu để đưa ra quyết định **cho phép** hoặc **từ chối**.

Ví dụ, trong ứng dụng quản lý tài liệu của doanh nghiệp:

> Thành viên có vai trò `editor` được sửa tài liệu thuộc tenant của mình khi tài liệu chưa bị khóa; thao tác xuất tài liệu mật đòi hỏi vai trò `admin` và phiên đăng nhập đã xác minh MFA.

Quy tắc trên là **policy**. Việc gán vai trò `editor` hoặc `admin` cho một người là dữ liệu về quyền đã được cấp (*entitlement*); xác minh người dùng đã đăng nhập là *authentication*; còn **authorization** là đánh giá yêu cầu cụ thể theo policy rồi thực thi quyết định ở server. Ba khái niệm có liên hệ nhưng thực hiện những nhiệm vụ khác nhau.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, policy là thành phần nền tảng để kết nối mô hình **chủ thể – hành động – tài nguyên – ngữ cảnh** với RBAC, ABAC, quyền truy cập đối tượng, ranh giới tenant, thực thi tại server, quản trị, kiểm toán và kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả cấu trúc của một policy, phân biệt chính sách với vai trò, permission và entitlement.
2. Diễn giải cách hệ thống đánh giá policy cho một yêu cầu, bao gồm **mặc định từ chối** và cách xử lý quy tắc xung đột.
3. Viết policy mẫu kết hợp RBAC, điều kiện thuộc tính tài nguyên và ranh giới tenant.
4. Xác định nơi thực thi policy ở server, cách quản lý phiên bản, ghi log và xây dựng bộ kiểm thử.

## 2. Mô hình ra quyết định: subject, action, resource, context

Một yêu cầu cấp quyền có thể được mô hình hóa như sau:

```text
decision = Evaluate(policy, subject, action, resource, context)
```

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** (chủ thể) | Ai đang yêu cầu? | Người dùng `u42`; vai trò `editor` trong tenant `T1`; thành viên còn hiệu lực |
| **Action** (hành động) | Muốn làm gì? | `document:read`, `document:update`, `document:export` |
| **Resource** (tài nguyên) | Tác động lên cái gì? | Tài liệu `D9`, thuộc `T1`, trạng thái `draft`, mức mật `restricted` |
| **Context** (ngữ cảnh) | Điều kiện nào đang áp dụng? | Tenant đang làm việc đã xác minh, phiên có MFA, thời điểm hoặc độ tin cậy của thiết bị |
| **Policy** (chính sách) | Những điều kiện nào dẫn tới cho phép/từ chối? | Chỉ `editor` được sửa tài liệu chưa khóa trong tenant của mình |

Hai yêu cầu của **cùng một người dùng** có thể có kết quả khác nhau khi action, resource hoặc context thay đổi. Ví dụ, quyền `document:update` không đồng nghĩa được sửa **mọi** tài liệu. Vai trò `admin` trong tenant `T1` cũng không mặc nhiên là `admin` ở `T2`.

Các trường trong yêu cầu cần có nguồn tin cậy:

- **Danh tính và đặc điểm phiên** được xác nhận từ session/token đã kiểm chứng ở server; không tin `userId`, `role` hoặc `mfa=true` do client tự khai.
- **Vai trò, membership, quyền trên đối tượng** được lấy từ nguồn quản lý quyền đáng tin cậy, đồng thời kiểm tra phạm vi và hiệu lực.
- **Thuộc tính tài nguyên** được đọc ở server, ưu tiên truy vấn ràng buộc tenant; `documentId` do người dùng cung cấp chỉ là định danh cần tra cứu.
- **Ngữ cảnh** như tenant hiện hành, thời điểm hay mức đảm bảo xác thực phải được thiết lập và kiểm chứng bởi hệ thống có trách nhiệm.

## 3. Policy được cấu tạo thế nào?

Tùy hệ thống, policy có thể ở dạng bảng phân quyền, cấu hình, mã nguồn hoặc ngôn ngữ chính sách chuyên dụng. Một mô hình quy tắc thường có các phần:

| Phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **ID và version** | Định danh, kiểm soát thay đổi và phục vụ kiểm toán | `document-access`, `v3` |
| **Scope** | Giới hạn phạm vi áp dụng | Toàn service, một tenant, một loại tài nguyên |
| **Target** | Chọn yêu cầu mà quy tắc áp dụng | `action = document:update` |
| **Effect** | Kết quả quy tắc | `ALLOW` hoặc `DENY` |
| **Condition** | Kiểm tra điều kiện trên chủ thể, tài nguyên, ngữ cảnh | `resource.tenantId == activeTenantId` |
| **Combining rule** | Xử lý khi nhiều quy tắc cùng khớp | `deny-overrides` (quy tắc từ chối thắng) |
| **Default** | Hành vi khi không có quy tắc cho phép | `DENY` |

Đây là **ví dụ YAML minh họa chính sách**, không phải cú pháp có thể chạy trực tiếp trong một engine cụ thể:

```yaml
id: document-access
version: 3
scope: tenant
defaultEffect: DENY
combiningAlgorithm: deny-overrides

rules:
  - id: deny-cross-tenant
    effect: DENY
    when: >-
      resource.tenantId != context.activeTenantId

  - id: deny-inactive-member
    effect: DENY
    when: >-
      subject.membership.active != true

  - id: allow-update-draft
    effect: ALLOW
    action: document:update
    when: >-
      subject.membership.tenantId == context.activeTenantId
      and subject.membership.role in [editor, admin]
      and resource.status == draft

  - id: allow-export-restricted
    effect: ALLOW
    action: document:export
    when: >-
      subject.membership.tenantId == context.activeTenantId
      and subject.membership.role == admin
      and resource.classification == restricted
      and context.mfaVerified == true
```

Trong ví dụ này, hai quy tắc `DENY` dùng để chặn truy cập sai tenant và membership hết hiệu lực. Quy tắc `ALLOW` cho sửa tài liệu nháp chỉ có hiệu lực khi không gặp quy tắc từ chối. Không có quy tắc cho phép đọc tài liệu hoặc xuất tài liệu thường, nên các thao tác đó **bị từ chối theo mặc định** trong tập policy minh họa này; hệ thống thực tế phải bổ sung chính sách cho các thao tác nghiệp vụ cần hỗ trợ.

Điều kiện `resource.tenantId != context.activeTenantId` **không thay thế** bước xác minh người dùng có membership ở tenant đang làm việc: cả membership hợp lệ và thuộc tính tài nguyên đều cần được xét. Nếu muốn dùng một engine policy, phải ánh xạ rõ cú pháp, kiểu dữ liệu, trường hợp giá trị thiếu, quy tắc phối hợp và cách xử lý lỗi của chính engine đó.

## 4. Từ policy đến quyết định: cách đánh giá và phối hợp quy tắc

Một policy thường tạo ra một trong các kết quả logic sau:

- **`ALLOW`**: các quy tắc đủ điều kiện cấp quyền đã khớp và không bị quy tắc từ chối ưu tiên cao hơn chặn.
- **`DENY`**: có quy tắc từ chối áp dụng hoặc không có cơ sở để cấp quyền theo nguyên tắc mặc định từ chối.
- **`NOT_APPLICABLE`**: policy hoặc quy tắc không áp dụng cho yêu cầu này (chỉ xuất hiện ở một số công cụ/engine).
- **`INDETERMINATE`/`ERROR`**: không thể đánh giá đúng vì thiếu thuộc tính bắt buộc, lỗi tải policy, lỗi nguồn dữ liệu hoặc lỗi thực thi (tùy engine).

Điểm quan trọng về bảo mật: **chỉ thực thi hành động khi toàn bộ quyết định cuối cùng là `ALLOW` hợp lệ**. Không được suy luận rằng `NOT_APPLICABLE` hoặc lỗi đánh giá là cho phép.

Một số chiến lược phối hợp khi nhiều quy tắc cùng áp dụng:

| Chiến lược | Cách hiểu | Khi nào cân nhắc? |
| --- | --- | --- |
| **Deny-overrides** | Nếu quy tắc `DENY` có hiệu lực thì kết quả cuối cùng là từ chối, kể cả có `ALLOW` | Thường phù hợp với rào chắn an toàn như chặn truy cập chéo tenant |
| **Permit-overrides** | Một `ALLOW` có thể ưu tiên trước `DENY` | Chỉ dùng khi đã hiểu rõ cách engine kết hợp lỗi và ngoại lệ; dễ gây cấp quyền ngoài ý muốn |
| **First-applicable** | Lấy kết quả của quy tắc đầu tiên áp dụng | Cần thứ tự chính sách ổn định, được kiểm thử và rà soát |
| **Only-one-applicable** | Chỉ một policy được phép áp dụng; nhiều policy cùng khớp là vấn đề cần giải quyết | Hữu ích khi phải tách biệt rõ ràng các phạm vi chính sách |

Tên và ngữ nghĩa chính xác phụ thuộc engine. Chẳng hạn, có engine trả `DENY` khi thuộc tính thiếu, có engine trả lỗi; một số hỗ trợ nghĩa vụ (*obligations*) hay thông tin bổ sung (*advice*) đi kèm quyết định. Vì thế, nhóm phát triển phải **định nghĩa rõ hợp đồng đánh giá** và kiểm thử trường hợp sai, thiếu, trùng hoặc xung đột quy tắc.

### Quy trình đánh giá một yêu cầu

```mermaid
flowchart TD
    A["API nhận yêu cầu"] --> B["Xác thực và lấy subject đáng tin cậy"]
    B --> C["Tải membership, resource, context và policy hiện hành"]
    C --> D{"Dữ liệu bắt buộc đầy đủ và hợp lệ?"}
    D -->|Không| E["Không thực thi; trả lỗi/từ chối an toàn"]
    D -->|Có| F["Đánh giá quy tắc + chiến lược phối hợp"]
    F --> G{"Quyết định cuối cùng = ALLOW?"}
    G -->|Không| H["PEP từ chối thao tác"]
    G -->|Có| I["PEP cho thực thi thao tác"]
    E --> J["Ghi nhận sự kiện/kiểm toán phù hợp"]
    H --> J
    I --> J
```

Policy có thể chỉ áp dụng cho **một hành động**, **một loại tài nguyên**, **một tenant** hoặc **một phạm vi tổ chức**. Engine cần kết hợp đúng các phạm vi, tránh việc một `ALLOW` chung bỏ qua chính sách từ chối ở cấp đối tượng hoặc tenant.

## 5. Liên hệ giữa policy và các mô hình phân quyền

Policy mô tả **quy tắc quyết định**; RBAC, ABAC và quyền theo quan hệ/đối tượng mô tả những **nguồn dữ liệu hoặc cách diễn đạt điều kiện** mà policy có thể dựa vào.

| Mô hình | Ví dụ điều kiện trong policy | Nguy cơ nếu chỉ kiểm tra sơ sài |
| --- | --- | --- |
| **RBAC** – phân quyền theo vai trò | `membership.role in {editor, admin}` cho `document:update` | Vai trò bị áp dụng sang tenant khác hoặc mọi đối tượng |
| **ABAC** – phân quyền theo thuộc tính | `resource.status == draft` và `context.mfaVerified == true` | Thuộc tính bị lấy từ client hoặc thiếu điều kiện chặn |
| **ACL / quyền cấp đối tượng** | `(subject.id, document.id, write)` có trong danh sách cho phép | Chỉ kiểm tra permission ở cấp loại tài nguyên, bỏ qua đối tượng đích |
| **ReBAC** – phân quyền theo quan hệ | `subject` là `owner` hoặc `collaborator` của tài liệu | Quan hệ hết hiệu lực, bị suy diễn sai hoặc lẫn phạm vi |
| **Tenant isolation** | `membership.tenantId == context.activeTenantId == resource.tenantId` | Lộ/sửa dữ liệu chéo tenant dù role và permission có vẻ đúng |

Một policy có thể kết hợp nhiều mô hình. Ví dụ, điều kiện role `editor` (RBAC) **và** tài liệu còn ở `draft` (ABAC) **và** cùng tenant (kiểm tra phạm vi) cùng phải đúng. Không cần ép toàn bộ hệ thống vào một mô hình đơn lẻ.

**Permission** như `document:update` mô tả hành động có thể được cấp; **entitlement** là việc quyền, role hoặc tính năng đó đã được cấp cho một chủ thể/tenant; **policy** quyết định liệu entitlement ấy cùng với các điều kiện khác có đủ để cho phép **yêu cầu hiện tại** hay không. Trong mô hình ABAC thuần túy, policy có thể ra quyết định từ thuộc tính và quan hệ mà không cần một danh sách entitlement tường minh.

## 6. Ví dụ triển khai: policy tài liệu ở server

Xét service tài liệu dùng các quy tắc sau:

1. Không có membership còn hiệu lực hoặc tài liệu ngoài tenant hiện hành thì luôn từ chối.
2. Vai trò `viewer`, `editor`, `admin` được xem tài liệu thuộc tenant của mình khi tài liệu không ở trạng thái `deleted`.
3. Vai trò `editor` hoặc `admin` được sửa **tài liệu nháp** trong cùng tenant.
4. Chỉ `admin` được xuất tài liệu `restricted`, và phiên phải đáp ứng MFA. Tài liệu thường có thể được xuất bởi `editor` hoặc `admin` theo cùng điều kiện tenant, không đòi MFA trong ví dụ này.
5. Mọi trường hợp khác đều bị từ chối.

Để việc kiểm thử rõ ràng, ta viết hàm policy **thuần**, tách khỏi HTTP và cơ sở dữ liệu:

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "admin";
type Effect = "ALLOW" | "DENY";

type Subject = {
  userId: string;
  membership: { tenantId: string; role: Role; active: boolean } | null;
};

type Document = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "deleted";
  classification: "normal" | "restricted";
};

type AuthzInput = {
  subject: Subject;
  action: Action;
  resource: Document | null;
  context: { activeTenantId: string; mfaVerified: boolean };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyId: "document-access";
  policyVersion: 3;
};

function evaluateDocumentPolicy(input: AuthzInput): Decision {
  const deny = (reason: string): Decision => ({
    effect: "DENY",
    reason,
    policyId: "document-access",
    policyVersion: 3,
  });
  const allow = (reason: string): Decision => ({
    effect: "ALLOW",
    reason,
    policyId: "document-access",
    policyVersion: 3,
  });

  const { subject, action, resource, context } = input;
  const membership = subject.membership;

  // Rào chắn áp dụng trước mọi quy tắc ALLOW.
  if (!membership?.active) return deny("inactive-or-missing-membership");
  if (!resource) return deny("resource-not-found");
  if (
    membership.tenantId !== context.activeTenantId ||
    resource.tenantId !== context.activeTenantId
  ) return deny("tenant-mismatch");
  if (resource.status === "deleted") return deny("resource-deleted");

  const role = membership.role;
  if (action === "document:read") {
    return allow("read-with-active-membership");
  }
  if (action === "document:update") {
    if (resource.status !== "draft") return deny("not-a-draft");
    if (role === "editor" || role === "admin") {
      return allow("draft-editor");
    }
  }
  if (action === "document:export") {
    if (resource.classification === "restricted") {
      if (role === "admin" && context.mfaVerified) {
        return allow("restricted-export-with-mfa");
      }
      return deny("restricted-export-requires-admin-and-mfa");
    }
    if (role === "editor" || role === "admin") {
      return allow("normal-export");
    }
  }

  return deny("no-allow-rule-matched");
}
```

Hàm minh họa cách viết policy với **rào chắn từ chối ưu tiên trước** và các nhánh cho phép tường minh. Hàm nhận dữ liệu đã được chuẩn bị từ nguồn đáng tin cậy; bản thân nó **không** xác minh token, không tải membership và không thực hiện truy vấn đối tượng. `Action` là tập được khai báo rõ; API thực tế phải xác thực dữ liệu đầu vào ở runtime, kể cả khi sử dụng TypeScript.

### Nơi gọi policy trong API

Đoạn mã giả dưới đây cho thấy trình tự thực thi; các hàm `load...` và `audit...` đại diện cho các dịch vụ của ứng dụng:

```ts
async function updateDocument(request: Request, documentId: string, patch: unknown) {
  const session = await requireValidSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);
  const membership = await loadMembership(session.userId, activeTenantId);
  const resource = await loadDocumentInTenant(documentId, activeTenantId);

  const decision = evaluateDocumentPolicy({
    subject: { userId: session.userId, membership },
    action: "document:update",
    resource,
    context: {
      activeTenantId,
      mfaVerified: session.mfaVerified,
    },
  });

  await auditAuthorization({
    subjectId: session.userId,
    action: "document:update",
    resourceId: documentId,
    tenantId: activeTenantId,
    ...decision,
  });

  if (decision.effect !== "ALLOW" || !resource) {
    throw new ForbiddenError();
  }

  // Validate payload, then update using cả ID và tenant, với điều kiện
  // trạng thái phù hợp trong cùng transaction khi cần tính nhất quán.
  const validatedPatch = validateDocumentPatch(patch);
  return updateDraftInTenantTransaction({
    documentId: resource.id,
    tenantId: activeTenantId,
    patch: validatedPatch,
  });
}
```

Việc lọc tài nguyên theo tenant khi truy vấn và kiểm tra tenant trong policy là **hai lớp bảo vệ bổ trợ**. Không được để client tự chỉ định `role`, `policyVersion`, `tenantId` có hiệu lực hoặc kết quả `ALLOW`. Đối với thao tác ghi, phải xử lý khoảng thời gian giữa lúc kiểm tra quyền và lúc cập nhật (*time-of-check to time-of-use*): dùng transaction, điều kiện cập nhật hoặc kiểm tra lại nếu trạng thái/quyền có thể thay đổi đồng thời. Dữ liệu trả về từ thao tác đọc, truy vấn danh sách và export cũng cần áp dụng giới hạn quyền ở mức từng đối tượng, không chỉ ở endpoint.

**Lưu ý về ví dụ:** nhánh `read` cho phép mọi membership hợp lệ đọc tài liệu chưa xóa trong cùng tenant vì đó là chính sách nghiệp vụ giả định. Hệ thống có dữ liệu mật thường cần hạn chế thêm theo classification, ACL, owner hoặc phòng ban. Không sao chép chính sách ví dụ như một mặc định an toàn cho mọi sản phẩm.

## 7. Đặt policy ở đâu trong kiến trúc?

Với ứng dụng đơn giản, hàm policy và điểm chặn truy cập có thể nằm trong cùng service. Khi hệ thống lớn hơn, kiến trúc thường phân biệt các vai trò:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **PAP (Policy Administration Point)** | Soạn, rà soát, phê duyệt và phát hành chính sách | Repository policy có review, pipeline phát hành |
| **PDP (Policy Decision Point)** | Đánh giá yêu cầu bằng policy và trả quyết định | `evaluateDocumentPolicy()` hoặc một authorization service |
| **PEP (Policy Enforcement Point)** | Chặn hoặc cho phép hành động tại điểm truy cập | Middleware/API handler, service method, data gateway |
| **PIP (Policy Information Point)** | Cung cấp thuộc tính và dữ kiện phục vụ đánh giá | IAM, membership store, kho quan hệ, cơ sở dữ liệu tài nguyên |

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant PEP as API / PEP
    participant PIP as Dữ liệu quyền / PIP
    participant PDP as Policy evaluator / PDP
    participant DB as Resource store
    User->>PEP: Yêu cầu thao tác
    PEP->>PEP: Xác thực và xác định tenant
    PEP->>PIP: Lấy role, membership, thuộc tính
    PIP-->>PEP: Dữ liệu đã xác minh
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: ALLOW hoặc DENY + lý do/version
    alt ALLOW
        PEP->>DB: Thao tác có ràng buộc tenant
        DB-->>PEP: Kết quả
        PEP-->>User: Phản hồi thành công
    else DENY hoặc không đánh giá được
        PEP-->>User: Từ chối / lỗi phù hợp
    end
```

Đặc điểm cần nhớ: **PDP đưa ra quyết định, PEP bảo đảm quyết định được thực thi**. Một hệ thống có chính sách đúng trên giấy vẫn có lỗ hổng nếu một endpoint, job nền, đường tải file hoặc thao tác nội bộ bỏ qua PEP. Kiểm tra nút bấm trên frontend chỉ giúp trải nghiệm người dùng và không phải cơ chế bảo vệ dữ liệu.

Nếu policy được thực thi qua một service riêng, cần thống nhất hợp đồng API, độ trễ, giới hạn timeout, dữ liệu đầu vào, logging, cách xử lý khi PDP không sẵn sàng và chiến lược cập nhật cache. **Không được cho phép truy cập chỉ vì dịch vụ kiểm tra quyền gặp lỗi.**

## 8. Quản trị vòng đời policy

Policy thay đổi theo nhu cầu nghiệp vụ và quy định bảo mật. Mỗi thay đổi đều có thể mở rộng hoặc thu hẹp quyền của nhiều người, nên cần quản lý như một phần của hệ thống sản xuất:

1. **Thiết kế và đặt tên:** định nghĩa action/resource rõ ràng, có ID policy, phạm vi, chủ sở hữu, mặc định từ chối và lý do cho từng ngoại lệ. Tránh tên mơ hồ như `fullAccess` không nêu tenant/tài nguyên.
2. **Xem xét theo nguyên tắc ít quyền nhất:** cấp đủ quyền cho công việc được chấp thuận; ưu tiên điều kiện cụ thể và quyền có thời hạn khi phù hợp.
3. **Review và kiểm thử trước khi phát hành:** đánh giá những hành vi vừa được cho phép, những hành vi vừa bị chặn, ảnh hưởng tới các tenant khác nhau và các đường truy cập ít được dùng.
4. **Version và phát hành có kiểm soát:** version policy, ghi lại tác giả/người duyệt, dùng môi trường thử nghiệm, triển khai dần và có cách hoàn nguyên.
5. **Kiểm toán:** ghi lại việc thay đổi policy (ai, khi nào, khác biệt gì) và quyết định runtime (chủ thể, action, resource, tenant, kết quả, policy ID/version, mã lý do) mà không ghi token hay dữ liệu nhạy cảm không cần thiết.
6. **Thu hồi và đồng bộ:** khi membership hoặc entitlement bị thu hồi, xác định độ trễ cập nhật trong cache, token và các service; dùng TTL hoặc cơ chế invalidation phù hợp với mức độ nhạy cảm.
7. **Quan sát hành vi:** theo dõi tỷ lệ `DENY` bất thường, lỗi PDP/PIP, quyền được cấp ngoài mong đợi và truy cập chéo tenant bị chặn; sự kiện kiểm toán phải đủ để điều tra nhưng không được lộ bí mật.

Ở hệ thống nhiều service, policy có thể đặt tập trung để thống nhất quản trị nhưng được đánh giá cục bộ nhằm giảm độ trễ; hoặc được đánh giá tập trung qua authorization service. Mỗi lựa chọn cần giải quyết việc **các phiên bản policy có thể không đồng bộ** và **quyết định quyền có thể được cache bao lâu**. Không tồn tại cấu hình cache an toàn cho mọi hệ thống: dữ liệu càng nhạy cảm, mức chấp nhận quyền cũ sau khi thu hồi càng phải được thiết kế chặt.

## 9. Kiểm thử policy như một hợp đồng bảo mật

Không nên chỉ kiểm tra các trường hợp `ALLOW`. Bộ kiểm thử cần bao phủ ranh giới giữa những yêu cầu hợp lệ và yêu cầu phải từ chối.

| Ca kiểm thử | Input cốt lõi | Kết quả mong đợi |
| --- | --- | --- |
| Đọc hợp lệ | `viewer` đang hoạt động ở `T1`, đọc tài liệu `T1` chưa xóa | `ALLOW` |
| Sửa nháp hợp lệ | `editor` ở `T1`, sửa tài liệu `draft` ở `T1` | `ALLOW` |
| Sửa tài liệu đã phát hành | `editor` ở `T1`, sửa tài liệu `published` | `DENY` |
| Viewer cố sửa | `viewer` ở `T1`, sửa tài liệu `draft` | `DENY` |
| Bị thu hồi membership | `editor` với `active=false`, tài liệu `T1` | `DENY` |
| Đối tượng khác tenant | `admin` ở `T1`, yêu cầu tài liệu `T2` | `DENY` |
| Context khác tenant membership | membership `T1` nhưng active tenant `T2` | `DENY` |
| Xuất tài liệu mật hợp lệ | `admin` ở `T1`, tài liệu `restricted`, MFA đã xác minh | `ALLOW` |
| Xuất tài liệu mật thiếu MFA | `admin` ở `T1`, tài liệu `restricted`, MFA chưa xác minh | `DENY` |
| Thiếu resource | `resource=null` | `DENY` |
| Tài liệu đã xóa | Bất kỳ vai trò, `status=deleted` | `DENY` |
| Hành động chưa được định nghĩa | Input lạ sau khi parse HTTP | Từ chối từ lớp validation, tuyệt đối không thực thi |
| Không tải được dữ liệu policy/quyền | Lỗi PIP/PDP hoặc timeout | Không thực thi; log lỗi và phản hồi phù hợp |

Các phép kiểm tra quan trọng ở cấp tích hợp:

- **BOLA/IDOR:** thay `documentId` bằng ID của đối tượng thuộc người/tenant khác; xác nhận API không trả hoặc sửa dữ liệu ngoài quyền, kể cả gọi trực tiếp bỏ qua UI.
- **Đồng nhất đường truy cập:** cùng một chính sách có hiệu lực tại API đọc từng đối tượng, danh sách, tải file, export, GraphQL resolver, background job và service nội bộ có khả năng truy cập dữ liệu.
- **Xung đột chính sách:** một quy tắc `ALLOW` khớp nhưng có quy tắc `DENY` áp dụng; kết quả phải theo đúng combining rule đã công bố.
- **Thiếu dữ liệu, sai kiểu, token hết hạn, quyền mới thu hồi:** không xuất hiện `ALLOW` ngoài ý muốn khi attribute trống hoặc cache chưa được cập nhật; thử cả tình huống đồng thời cập nhật trạng thái tài nguyên.
- **Thay đổi policy:** so sánh tập quyết định trước/sau version mới, nhất là các trường hợp từ `DENY` thành `ALLOW` để người review thấy rõ phần quyền mở rộng.

Một thuộc tính kiểm thử hữu ích là: **với mọi tài liệu của `T2`, bất kỳ membership chỉ có ở `T1` đều không thể nhận `ALLOW`**, cho dù thay vai trò, action hay MFA. Có thể diễn đạt thành kiểm thử bảng dữ liệu hoặc property-based test. Đây là một *bất biến bảo mật* mạnh hơn việc chỉ thử một ID của tenant khác.

## 10. Những lỗi thiết kế policy thường gặp

| Lỗi | Tình huống gây ra | Cách khắc phục |
| --- | --- | --- |
| **Default allow** | Thêm action mới nhưng không có policy vẫn được chạy | Chỉ chấp nhận một `ALLOW` hợp lệ; còn lại từ chối |
| **Chỉ kiểm tra role** | `admin` tenant A tải tài liệu tenant B | Ràng buộc membership, active tenant và resource tenant |
| **Tin thuộc tính do client gửi** | Client tự khai `role=admin`, `mfaVerified=true` | Đọc dữ liệu xác thực, membership và trạng thái từ nguồn tin cậy |
| **Policy đúng nhưng không được thực thi** | Endpoint xuất file không gọi PEP | Bảo vệ tại biên service và mọi đường tác động dữ liệu |
| **Quy tắc chồng chéo không rõ ưu tiên** | Một `ALLOW` chung vô hiệu rào chắn `DENY` | Định nghĩa combining rule, tập ca xung đột và review |
| **Policy khác nhau giữa các service** | Một service cho phép, service khác từ chối cùng thao tác | Quản trị version/phạm vi rõ ràng, kiểm thử hợp đồng và đồng bộ triển khai |
| **Quyền cũ sống quá lâu** | Thành viên rời nhóm vẫn dùng token/cache cũ | Thiết kế thời gian sống, tái kiểm tra hoặc làm mất hiệu lực cache |
| **Kiểm tra và ghi tách rời không nhất quán** | Tài liệu chuyển sang trạng thái khóa ngay sau khi được cho phép sửa | Dùng điều kiện cập nhật, transaction hoặc tái xác minh sát thao tác |

## 11. Bài tập vận dụng

Một sản phẩm hỗ trợ khách hàng có hai tenant `A` và `B`, với vai trò `agent`, `lead`, `auditor`. Ticket có thuộc tính `tenantId`, `assigneeId`, `status`, `containsSensitiveData`.

Yêu cầu nghiệp vụ:

1. `agent` chỉ được sửa ticket thuộc tenant của mình, được phân công cho chính mình và còn `open`.
2. `lead` được phân công lại ticket trong tenant của mình, nhưng không được tác động sang tenant khác.
3. `auditor` được đọc ticket trong tenant của mình; nếu có dữ liệu nhạy cảm thì phiên phải đáp ứng MFA.
4. Người không có membership còn hiệu lực phải bị từ chối mọi thao tác.

**Hãy tự thiết kế:** tập action phù hợp (`ticket:read`, `ticket:update`, `ticket:assign`), policy `ALLOW`/`DENY`, các attribute cần đọc từ server, vị trí PEP và ít nhất sáu ca kiểm thử (bao gồm truy cập chéo tenant, sai assignee và thiếu MFA).

**Gợi ý đối chiếu:** kiểm tra `membership.tenantId == ticket.tenantId` và `membership.active` là rào chắn cho **mọi** action; với `ticket:update`, cần thêm `role=agent`, `assigneeId=subject.id`, `status=open`; với `ticket:assign`, cần `role=lead`; với `ticket:read` của `auditor`, yêu cầu MFA nếu `containsSensitiveData=true`. Nếu nghiệp vụ muốn `agent` hoặc `lead` cũng được đọc ticket, phải **quy định thêm một nhánh `ALLOW` rõ ràng** thay vì mặc định suy diễn từ quyền sửa hoặc phân công.

## 12. Ghi nhớ

Một policy có chất lượng phải trả lời được **ai – làm gì – trên tài nguyên nào – trong ngữ cảnh nào**, chỉ ra trường hợp `ALLOW` rõ ràng và đảm bảo mọi trường hợp thiếu cơ sở đều bị từ chối an toàn. Chính sách cần được **đánh giá bằng dữ liệu đáng tin cậy**, **thực thi ở server**, quản lý theo phiên bản, kiểm toán và kiểm thử thường xuyên. Đây là nền tảng để triển khai RBAC, ABAC, quyền cấp đối tượng và tenant mà vẫn kiểm soát được các lỗ hổng truy cập.
