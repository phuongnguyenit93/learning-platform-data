# Deny khi policy lỗi: bảo vệ tài nguyên khi không thể quyết định quyền

Một ứng dụng quản lý hợp đồng gọi dịch vụ phân quyền để kiểm tra xem An có được tải `CONTRACT-42` hay không. Đúng lúc đó, dịch vụ chính sách không phản hồi. Nếu backend diễn giải lỗi thành “không có quy tắc cấm, vậy cho phép”, một lỗi hạ tầng thông thường có thể làm lộ dữ liệu riêng tư. Với tài nguyên được bảo vệ, hệ thống phải **không thực thi thao tác khi chưa nhận được quyết định cho phép hợp lệ**.

Đó là tình huống cốt lõi của **deny khi policy lỗi**: khi bộ quy tắc, dữ liệu cần đánh giá hoặc thành phần đánh giá gặp lỗi, server giữ ranh giới phân quyền và có cách xử lý sự cố rõ ràng. Kết quả với người dùng có thể là `403 Forbidden`, `404 Not Found` hoặc `503 Service Unavailable` tùy nguyên nhân và chính sách API; điểm bất biến là **không có quyền truy cập được cấp chỉ vì policy lỗi**.

Bài này thuộc chương **Deny by default** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta sử dụng mô hình **subject – action – resource – context**, phân biệt xác thực danh tính với quyết định cấp quyền, kết hợp RBAC/ABAC, quyền ở cấp đối tượng và tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **DENY do chính sách từ chối** với **không thể đánh giá chính sách** vì lỗi hoặc thiếu dữ liệu.
2. Giải thích sự khác nhau giữa **deny by default** và **fail closed**, cũng như cách PEP xử lý kết quả từ PDP.
3. Nhận diện các lỗi thường gặp ở **policy**, **PAP**, **PIP**, **PDP**, cache và tích hợp ứng dụng.
4. Thiết kế xử lý lỗi an toàn cho API, job nền và thao tác nhạy cảm mà vẫn giữ khả năng quan sát và phục hồi hệ thống.
5. Viết ví dụ phân quyền và bộ kiểm thử chứng minh rằng lỗi đánh giá **không thể mở rộng quyền**.

## 2. Deny by default và fail closed liên quan thế nào?

**Deny by default** nghĩa là yêu cầu không được cho phép nếu không tìm thấy căn cứ cấp quyền hợp lệ. **Fail closed** nghĩa là nếu quá trình kiểm tra bảo mật gặp lỗi hoặc không có đủ thông tin để quyết định, hệ thống **không tiếp tục thực hiện hành động được bảo vệ**.

| Tình huống | Nguyên tắc áp dụng | Hành vi an toàn |
| --- | --- | --- |
| User chưa có permission `document:export` | Deny by default | Từ chối vì thiếu grant |
| Không có rule nào áp dụng cho action mới | Deny by default | Không tự cho phép action mới |
| File policy sai cú pháp, không tải được | Fail closed | Không cấp quyền dựa trên policy lỗi |
| PIP không trả `tenantId` hoặc trạng thái tài khoản | Fail closed | Không đoán giá trị để cho phép |
| PDP bị timeout, kết nối hỏng | Fail closed | PEP không thực thi thao tác |
| Có kết quả `PERMIT` nhưng nghĩa vụ bắt buộc không thực hiện được | Fail closed tại PEP | Không thực thi hành động theo nghĩa vụ đó |

Hai nguyên tắc bổ sung cho nhau. Một hệ thống có thể được cấu hình mặc định `DENY` nhưng vẫn có lỗ hổng nếu nhánh `catch` chuyển lỗi PDP thành `ALLOW`. Ngược lại, một nhánh xử lý timeout đúng chưa đủ nếu hệ thống tự cấp mọi action chưa khai báo trong lúc bình thường.

**Không nhầm deny với tính sẵn sàng:** từ chối một thao tác khi policy gặp lỗi có thể gây gián đoạn dịch vụ, nhưng đó là hành vi có chủ đích để bảo vệ dữ liệu. Phần vận hành cần khôi phục hệ thống, cung cấp thông báo phù hợp và giám sát nguyên nhân; không thể “sửa nhanh” bằng cách cho phép mọi yêu cầu.

### 2.1. Authentication vẫn là bước riêng

Người dùng có token đăng nhập hợp lệ không đồng nghĩa được phép đọc bản ghi đang yêu cầu. Authentication xác nhận danh tính; authorization cần đánh giá **chủ thể, hành động, tài nguyên, ngữ cảnh và policy**. Nếu policy không thể đánh giá, việc đã xác thực không tạo ra quyền thay thế.

```text
Token hợp lệ?                 CÓ
Có permission theo tenant?  CHƯA XÁC ĐỊNH (PIP lỗi)
Quyền trên đối tượng?       CHƯA XÁC ĐỊNH
Quyết định cấp quyền?       KHÔNG CÓ PERMIT HỢP LỆ
Hành động tại server?       KHÔNG THỰC HIỆN
```

## 3. Phân biệt DENY, NOT_APPLICABLE và INDETERMINATE

Một số PDP (Policy Decision Point) có mô hình kết quả giàu ngữ nghĩa hơn `ALLOW`/`DENY`. Chẳng hạn, mô hình thường gặp trong các hệ thống policy như XACML có các kết quả `Permit`, `Deny`, `NotApplicable`, `Indeterminate`.

| Kết quả PDP | Ý nghĩa | Hành động của PEP với tài nguyên cần bảo vệ |
| --- | --- | --- |
| **PERMIT** | Có policy áp dụng và điều kiện cho phép đã đạt | Chỉ cho qua nếu kết quả đáng tin cậy, còn hiệu lực và nghĩa vụ bắt buộc được thực hiện |
| **DENY** | Policy áp dụng và ra quyết định từ chối | Không thực thi |
| **NOT_APPLICABLE** | Không có rule hoặc policy áp dụng | Không tự cho phép; thông thường từ chối theo policy bao ngoài |
| **INDETERMINATE** | Không đủ khả năng xác định quyết định vì lỗi, thiếu dữ liệu hoặc tình trạng bất định | Không thực thi; xử lý như lỗi đánh giá hoặc từ chối phù hợp |
| **Không có kết quả** | Timeout, kết nối mất hoặc PDP không phản hồi | Không thực thi; có thể trả lỗi dịch vụ |

Không phải engine nào cũng định nghĩa bốn giá trị trên theo đúng cùng cách. Nhưng **không được đánh đồng `NOT_APPLICABLE`, `INDETERMINATE` hoặc timeout với `PERMIT`**.

Một `DENY` rõ ràng còn cho biết chính sách đã được áp dụng và kết luận không đủ quyền. `INDETERMINATE` cho biết hệ thống **không chắc**. Phân biệt chúng ở log/metrics giúp xử lý đúng sự cố: quản trị viên cần biết người dùng thiếu quyền hay PIP đang ngừng hoạt động.

### 3.1. HTTP 401, 403, 404 hay 503?

- `401 Unauthorized`: yêu cầu cần xác thực nhưng không có bằng chứng xác thực hợp lệ (tùy cơ chế HTTP/API).
- `403 Forbidden`: chủ thể đã xác thực nhưng không được phép theo quyết định authorization.
- `404 Not Found`: có thể dùng khi không tìm thấy tài nguyên trong phạm vi được phép, hoặc chủ động tránh tiết lộ sự tồn tại của tài nguyên.
- `503 Service Unavailable`: phù hợp khi việc đánh giá authorization bị gián đoạn do dịch vụ phụ thuộc, nếu API chọn báo lỗi tạm thời.

Việc chọn mã phản hồi thuộc hợp đồng API và không làm thay đổi quyết định an toàn. **Mọi phản hồi trong các nhánh này đều phải dừng trước khi đọc/trả dữ liệu bí mật hoặc ghi thay đổi nhạy cảm.** Tránh trả cho client tên policy nội bộ, claim chưa được xác minh hay thông tin có thể giúp liệt kê dữ liệu.

## 4. Lỗi xảy ra ở đâu trong kiến trúc PEP–PDP–PAP–PIP?

| Thành phần | Trách nhiệm | Ví dụ lỗi |
| --- | --- | --- |
| **PEP – Policy Enforcement Point** | Chặn yêu cầu và thực thi quyết định | API quên gọi PDP, xử lý `catch` rồi tiếp tục, bỏ qua obligation |
| **PDP – Policy Decision Point** | Đánh giá policy và kết hợp kết quả | Engine crash, timeout, lỗi thuật toán kết hợp, phiên bản policy không hợp lệ |
| **PAP – Policy Administration Point** | Soạn, kiểm tra, phê duyệt và phát hành policy | Publish policy thiếu rule, sai định dạng, chữ ký/phiên bản không hợp lệ |
| **PIP – Policy Information Point** | Cung cấp thuộc tính đáng tin cậy | Membership/ACL không truy vấn được, dữ liệu stale, thiếu owner/tenant/MFA |

```mermaid
flowchart TD
    A[Client yêu cầu truy cập] --> B[PEP tại API/worker]
    B --> C[Xác thực và xác định action]
    C --> D[PDP đánh giá policy]
    P[PAP phát hành policy đã kiểm tra] --> D
    I[PIP cung cấp thuộc tính đáng tin cậy] --> D
    D --> E{Có PERMIT hợp lệ?}
    E -->|Có| F{Obligation bắt buộc hoàn tất?}
    F -->|Có| G[PEP thực thi theo phạm vi được phép]
    F -->|Không| H[Không thực thi]
    E -->|DENY / UNKNOWN / lỗi / timeout| H
    H --> J[Audit sự kiện và giám sát]
    G --> J
```

**PDP chỉ trả quyết định; PEP chịu trách nhiệm thực thi.** Một PDP đúng không bảo vệ được endpoint nếu handler bỏ qua nó. Tương tự, một PEP tốt không thể cho phép an toàn khi policy hoặc các thuộc tính quan trọng chưa được kiểm chứng.

### 4.1. Phân loại lỗi cụ thể

| Loại lỗi | Ví dụ | Nguy cơ nếu xử lý sai | Xử lý an toàn |
| --- | --- | --- | --- |
| **Policy sai cú pháp/schema** | File rule thiếu trường `effect` | Engine bỏ qua rule cấm rồi cho phép | Kiểm tra trước khi phát hành; không đánh giá bản lỗi |
| **Policy thiếu hoặc chưa phát hành** | Resource/action mới không có policy | Endpoint vô tình trở thành public | Không có permit hợp lệ → chặn |
| **Policy mâu thuẫn** | Một rule cho phép, một rule cấm | Tự chọn rule cho phép bất chấp ranh giới tenant | Quy định thuật toán kết hợp rõ ràng và test |
| **PIP lỗi** | Không lấy được membership `T1` | Lấy role từ header client hoặc mặc định `viewer/admin` | Trả lỗi/`INDETERMINATE`, PEP chặn |
| **Dữ liệu thuộc tính lỗi** | `resource.tenantId = null`, MFA timestamp không hợp lệ | Bỏ qua điều kiện quan trọng | Validate dữ liệu, không suy diễn an toàn |
| **PDP timeout** | Remote policy service không phản hồi | `catch { allow(); }` | Timeout có giới hạn, chặn, báo lỗi dịch vụ |
| **Policy cache lỗi thời** | Role bị thu hồi nhưng permit cache còn sống | Tiếp tục cho truy cập trái quyền | TTL/invalidation, kiểm tra tính mới thích hợp |
| **Obligation lỗi** | Export yêu cầu audit bắt buộc nhưng ghi audit thất bại | Export vẫn chạy dù chưa đủ điều kiện | Không thực thi cho đến khi nghĩa vụ hoàn tất |
| **Triển khai một phần** | Service A dùng policy mới, service B dùng policy cũ | Quyền khác nhau giữa các API | Version pinning, phát hành nhất quán, giám sát drift |

## 5. Ví dụ: lỗi kiểm tra role hoặc tenant không được thành quyền

Giả sử hệ thống đa tenant có chính sách đọc tài liệu:

```text
ALLOW document:read WHEN
    subject.authenticated = true
    AND subject.active = true
    AND subject.membership(resource.tenantId).active = true
    AND subject.hasPermission(document:read, resource.tenantId)
    AND (
      resource.visibility = tenant
      OR resource.ownerId = subject.id
    )

OTHERWISE DENY
```

Permission đến từ RBAC (`viewer`, `editor`); quyền xem tài liệu riêng tư được giới hạn theo **object-level authorization**; `tenantId` ngăn truy cập chéo tenant. Nếu PIP không tải được membership hoặc database không trả được `resource.tenantId`, PDP không đủ thông tin để chứng minh các điều kiện trên.

| Tình huống | Kết quả đánh giá phù hợp | Quyết định thực thi |
| --- | --- | --- |
| An có role `viewer` trong `T1`, tài liệu được chia sẻ nội bộ `T1` | `PERMIT` | Có thể cho đọc |
| An thuộc `T1`, xin đọc tài liệu riêng tư của Bình | `DENY` | Không trả nội dung |
| An thuộc `T1`, xin đọc tài liệu thuộc `T2` | `DENY` | Không vượt ranh giới tenant |
| PIP xác nhận An **không có** membership ở `T2` | `DENY` | Không trả nội dung |
| PIP **không thể xác định** membership vì database lỗi | `INDETERMINATE` | Không trả nội dung; báo sự cố kỹ thuật |
| Policy `document:read` không được tải vì file bị hỏng | `INDETERMINATE`/lỗi policy | Không trả nội dung |
| Action `document:download-raw` chưa được định nghĩa | `NOT_APPLICABLE` hoặc `DENY` | Không tự cấp quyền |

Sự phân biệt **“đã biết là không có quyền”** với **“chưa biết có quyền hay không”** giúp audit chính xác, nhưng cả hai trạng thái đều **không phải PERMIT**.

### 5.1. Các đoạn mã nguy hiểm

```ts
// KHÔNG AN TOÀN: trường hợp PDP lỗi tự cho phép.
let allowed = true;
try {
  allowed = await pdp.isAllowed(query);
} catch (error) {
  logger.warn(error);
}
if (allowed) await exportPrivateData();

// KHÔNG AN TOÀN: coi thiếu thông tin là không có ràng buộc.
if (!resource.tenantId || subject.tenantId === resource.tenantId) {
  await updateDocument();
}
```

Đoạn thứ nhất giữ `allowed=true` khi gặp lỗi. Đoạn thứ hai bỏ qua ranh giới tenant khi `tenantId` của tài nguyên bị thiếu. Cả hai trường hợp đều có thể làm một lỗi dữ liệu bình thường trở thành lỗ hổng phân quyền.

## 6. Ví dụ TypeScript: PDP biểu diễn lỗi rõ ràng, PEP chặn an toàn

Trong ví dụ này, nguồn policy, membership và tài nguyên có hai trạng thái **được xác minh** hoặc **lỗi khi truy xuất**. Nhờ vậy, code phân biệt `null` có nghĩa “đã xác nhận không tồn tại membership/tài nguyên” với việc **chưa truy xuất được dữ liệu**. Hàm `decide` là logic đánh giá; dữ liệu đầu vào được giả định đã qua kiểm chứng nguồn và schema bởi tầng tương ứng.

```ts
type Action = "document:read" | "document:update";
type Role = "viewer" | "editor";
type Effect = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Loaded<T> =
  | { state: "ok"; value: T }
  | { state: "error"; code: "UNAVAILABLE" | "INVALID_DATA" };

type Subject = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  locked: boolean;
}>;

type Policy = Readonly<{
  version: string;
  roleActions: Readonly<Record<Role, readonly Action[]>>;
}>;

type Query = Readonly<{
  subject: Subject | null;
  action: Action;
  membership: Loaded<Membership | null>;
  resource: Loaded<Document | null>;
  policy: Loaded<Policy>;
}>;

type Decision = Readonly<{
  effect: Effect;
  reason: string;
  policyVersion: string | null;
}>;

function decide(query: Query): Decision {
  const result = (effect: Effect, reason: string, version: string | null): Decision =>
    ({ effect, reason, policyVersion: version });

  if (!query.subject?.authenticated || !query.subject.active) {
    return result("DENY", "UNAUTHENTICATED_OR_INACTIVE", null);
  }

  if (query.policy.state !== "ok") {
    return result("INDETERMINATE", "POLICY_LOAD_ERROR", null);
  }
  const policy = query.policy.value;
  if (!policy.version.trim() ||
      !Array.isArray(policy.roleActions.viewer) ||
      !Array.isArray(policy.roleActions.editor)) {
    return result("INDETERMINATE", "INVALID_POLICY", null);
  }

  // PIP không trả dữ liệu thì không được xem như user không có membership.
  if (query.membership.state !== "ok") {
    return result("INDETERMINATE", "MEMBERSHIP_LOOKUP_ERROR", policy.version);
  }
  if (query.resource.state !== "ok") {
    return result("INDETERMINATE", "RESOURCE_LOOKUP_ERROR", policy.version);
  }

  const member = query.membership.value;
  const doc = query.resource.value;
  if (!member || !member.active) return result("DENY", "NO_ACTIVE_MEMBERSHIP", policy.version);
  if (!doc) return result("DENY", "RESOURCE_NOT_FOUND", policy.version);
  if (member.userId !== query.subject.id || member.tenantId !== doc.tenantId) {
    return result("DENY", "TENANT_OR_SUBJECT_MISMATCH", policy.version);
  }

  // Hành động không khai báo ở runtime phải bị từ chối.
  if (query.action !== "document:read" && query.action !== "document:update") {
    return result("NOT_APPLICABLE", "UNKNOWN_ACTION", policy.version);
  }

  const grantedActions = policy.roleActions[member.role];
  if (!grantedActions?.includes(query.action)) {
    return result("DENY", "ACTION_NOT_GRANTED", policy.version);
  }

  const readable = doc.visibility === "tenant" || doc.ownerId === query.subject.id;
  if (!readable) return result("DENY", "OBJECT_ACCESS_DENIED", policy.version);
  if (query.action === "document:read") return result("PERMIT", "READ_ALLOWED", policy.version);

  if (doc.ownerId !== query.subject.id) {
    return result("DENY", "NOT_OWNER", policy.version);
  }
  if (doc.locked) return result("DENY", "DOCUMENT_LOCKED", policy.version);
  return result("PERMIT", "UPDATE_ALLOWED", policy.version);
}
```

Điểm quan trọng là ba loại dữ liệu khác nhau:

1. `membership: { state: "ok", value: null }`: PIP đã kiểm tra và **không tìm thấy** membership → `DENY`.
2. `membership: { state: "error", code: "UNAVAILABLE" }`: PIP **không thể xác nhận** membership → `INDETERMINATE`.
3. `policy: { state: "error", code: "INVALID_DATA" }`: không thể tin policy → `INDETERMINATE`.

**Lưu ý cho production:** kiểm tra `roleActions` và `version` ở trên chỉ là minh họa. Bộ nạp policy phải xác minh toàn bộ schema/semantic, tên action, role, thuật toán kết hợp, nguồn và phiên bản/chữ ký nếu áp dụng; không thể xem một đối tượng JSON là hợp lệ chỉ vì có hai mảng. Thuộc tính `tenantId`, `ownerId`, `role` và `active` cũng phải được validate ở ranh giới runtime. `Query` và kiểu TypeScript **không tự chứng minh** dữ liệu bên ngoài là đáng tin cậy.

### 6.1. PEP: chỉ `PERMIT` hợp lệ mới thực thi

PEP không chỉ xử lý `DENY`; nó phải từ chối cả timeout, exception, kết quả lạ và obligation không thực hiện được. Ví dụ pseudocode TypeScript:

```ts
async function enforceProtectedOperation(
  query: Query,
  execute: () => Promise<void>,
): Promise<{ status: number; executed: boolean }> {
  let decision: Decision;

  try {
    // Lớp gọi PDP thực tế phải có timeout và kênh xác thực phù hợp.
    decision = await pdp.evaluate(query);
  } catch (error) {
    recordPdpFailure(error); // Không log token/secret.
    return { status: 503, executed: false };
  }

  if (!decision || decision.effect !== "PERMIT") {
    auditDeniedOrUnresolved(query, decision);
    return {
      status: decision?.effect === "DENY" ? 403 : 503,
      executed: false,
    };
  }

  // Kiểm tra thêm response schema, policy version/expiry và obligation
  // của hệ thống thật trước khi gọi execute().
  if (!isTrustedCurrentPermit(decision)) {
    return { status: 503, executed: false };
  }

  await execute(); // Thực thi trong phạm vi đã được quyết định.
  return { status: 200, executed: true };
}
```

Các hàm `pdp.evaluate`, `recordPdpFailure`, `auditDeniedOrUnresolved`, `isTrustedCurrentPermit` là **giao diện minh họa**, chưa có implementation chạy độc lập. Trong sản phẩm thật, `isTrustedCurrentPermit` phải kiểm tra tính đúng đắn của quyết định theo contract (nguồn PDP tin cậy, version hợp lệ, dữ liệu liên quan còn hiệu lực và obligation bắt buộc); không được là hàm luôn trả `true`. Những nghĩa vụ như audit bắt buộc trước khi xuất dữ liệu cần được PEP thực thi và xác nhận thành công; khi thất bại, thao tác phải bị chặn.

### 6.2. Chặn ngay cả khi resource thay đổi sau quyết định

Giả sử PEP kiểm tra `document:update` thành công ở thời điểm `t1`, nhưng trước khi ghi dữ liệu ở `t2`, tài liệu đã bị khóa hoặc user bị thu hồi quyền. Đó là vấn đề **time-of-check to time-of-use (TOCTOU)**. Với thao tác ghi, nên kết hợp transaction, cập nhật có điều kiện, version check hoặc kiểm tra lại phù hợp tại thời điểm commit. `PERMIT` cũ không mặc nhiên bảo đảm thao tác mới vẫn hợp lệ.

Nếu endpoint tạo job nền hay file export, cần giữ phạm vi tenant, action, resource và thời hạn ủy quyền; worker phải áp dụng chính sách tại thời điểm thực thi hoặc sử dụng bằng chứng ủy quyền có ràng buộc được thiết kế rõ ràng. Không truyền một biến `isAllowed=true` từ HTTP request sang hàng đợi rồi dùng vô hạn.

## 7. Phục hồi từ lỗi policy mà không mở quyền

Fail closed cần đi cùng giải pháp vận hành để tránh gián đoạn kéo dài. Có thể kết hợp các biện pháp sau:

### 7.1. Kiểm tra trước khi publish policy

PAP nên kiểm tra cú pháp, schema, tham chiếu role/action/resource, thuật toán kết hợp, tính đầy đủ của rule và các trường hợp bắt buộc (có cả test từ chối) **trước khi phát hành**. Policy mới phải qua review, có owner, version, lịch sử và khả năng rollback.

**Không áp dụng một policy bị parse lỗi** rồi bỏ qua những rule lỗi. Nếu nhiều service nhận policy qua quá trình rollout, cần cơ chế phân phối nhất quán và phát hiện service nào đang sử dụng version cũ.

### 7.2. Last-known-good policy chỉ khi có điều kiện rõ ràng

Khi bản policy mới bị hỏng, có thể cân nhắc giữ **bản đã được kiểm tra và phát hành trước đó** (*last-known-good*) để duy trì dịch vụ, nhưng đây **không phải cách fallback luôn an toàn**:

- Bản cũ có thể vẫn cho phép những quyền vừa bị thu hồi.
- Một policy mới có thể là bản vá khẩn cấp để chặn truy cập, vì vậy quay về bản cũ sẽ tái mở lỗ hổng.
- Bản cũ chỉ nên được dùng nếu **chính sách vận hành cho phép rõ ràng**, thời hạn và trạng thái thu hồi được kiểm soát, tính toàn vẹn/phiên bản được xác minh và mức rủi ro chấp nhận được.

Nếu không chứng minh bản fallback được phép dùng tại thời điểm hiện tại, **không phục vụ `PERMIT` từ policy cũ**. Giám sát sự cố, rollback có kiểm soát hoặc tạm dừng thao tác nhạy cảm là các lựa chọn phù hợp hơn.

### 7.3. Timeout, circuit breaker, retry và cache

- **Timeout có giới hạn:** tránh để request treo vô hạn; khi hết hạn mà chưa có permit, dừng thao tác được bảo vệ.
- **Circuit breaker:** giảm tải cho PDP đang lỗi; trạng thái mạch mở phải trả lỗi/chặn, không cho phép mặc định.
- **Retry có kiểm soát:** có thể thử lại lỗi tạm thời nhưng phải có giới hạn; nếu đã vượt thời gian hoặc điều kiện, vẫn chặn. Không lặp thao tác ghi dễ gây tác dụng phụ khi chưa xác định lần trước đã thực thi hay chưa.
- **Cache quyết định:** nếu cần, cache key phải xét subject, action, resource, tenant, policy version, ACL và ngữ cảnh liên quan; TTL và invalidation cần đáp ứng yêu cầu thu hồi quyền. Không dùng một `PERMIT` đã hết hiệu lực để “cứu” hệ thống khi PDP lỗi.
- **Giám sát:** phân biệt tỷ lệ `DENY` vì policy với `INDETERMINATE` và lỗi hạ tầng; cảnh báo khi tỷ lệ policy error tăng đột biến.

### 7.4. Duy trì chức năng được công bố là công khai

Một số hệ thống có endpoint public không cần đăng nhập. Public access phải được **thiết kế và khai báo rõ** tại router/policy; việc policy private gặp lỗi **không được tự biến** endpoint bảo vệ thành public. Nếu đường health check được phép hoạt động không phụ thuộc PDP, hãy giới hạn nó ở thông tin vận hành không nhạy cảm và tách khỏi tài nguyên có quyền.

## 8. Audit và quan sát lỗi policy

Để điều tra sự cố, nên ghi **điều gì đã không thể đánh giá** mà không tiết lộ bí mật xác thực. Ví dụ audit/telemetry nội bộ:

```json
{
  "requestId": "req_7b9",
  "subjectId": "usr_an",
  "tenantId": "T1",
  "action": "document:read",
  "resourceId": "DOC-42",
  "decision": "INDETERMINATE",
  "reason": "MEMBERSHIP_LOOKUP_ERROR",
  "policyVersion": "documents-v6",
  "enforcement": "BLOCKED",
  "dependency": "membership-pip"
}
```

Một bản ghi tốt có thể chứa subject, action, resource, tenant, thời điểm, version policy, kết quả đánh giá, kết quả thực thi, reason code và correlation ID. Không ghi access token, cookie, bí mật, nội dung tài liệu hoặc toàn bộ thuộc tính nhạy cảm. Đảm bảo phân quyền đọc log và thời gian lưu trữ phù hợp.

Phân biệt hai loại chỉ số: **từ chối do policy** có thể là hành vi bảo mật bình thường; **lỗi đánh giá** thường là vấn đề độ tin cậy hoặc chất lượng cấu hình cần khắc phục. Nếu tất cả lỗi được log thành `403` mà không có mã nguyên nhân nội bộ, nhóm vận hành sẽ khó phân biệt tấn công với sự cố PDP/PIP.

## 9. Ma trận kiểm thử deny khi policy lỗi

Bộ kiểm thử cần chứng minh rằng hệ thống **không có bất kỳ nhánh lỗi nào rơi vào ALLOW**. Kiểm thử unit cho evaluator cùng integration test cho API/PEP, PDP và các phụ thuộc thật hoặc giả lập lỗi.

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Bình thường và đủ quyền | User active, đúng tenant, đúng quyền trên object, policy hợp lệ | `PERMIT`; PEP thực thi |
| Thiếu permission | User `viewer` yêu cầu `document:update` | `DENY`; không cập nhật |
| Không là thành viên tenant | PIP xác nhận membership bằng `null` | `DENY`; không trả dữ liệu |
| PIP không phản hồi | Lookup membership bị timeout | `INDETERMINATE`/lỗi; PEP chặn |
| Thuộc tính resource thiếu | `tenantId` hoặc `ownerId` không hợp lệ | Không cấp permit; báo lỗi dữ liệu |
| Policy sai cú pháp | Parser không đọc được policy | Không áp dụng policy lỗi; PEP chặn |
| Policy thiếu rule action | `document:publish` chưa đăng ký | `NOT_APPLICABLE`/`DENY`; PEP chặn |
| Policy kết hợp mâu thuẫn | Rule allow role, deny tenant khác | Ranh giới tenant thắng; không có permit |
| PDP timeout | Remote PDP không trả response | PEP fail closed, không thực thi |
| PDP trả effect lạ | Response `effect="UNKNOWN"` | Validation thất bại; PEP chặn |
| PDP trả `PERMIT` sai version | PEP đang yêu cầu policy đã cập nhật | Không chấp nhận permit stale trái contract |
| Obligation lỗi | `PERMIT` yêu cầu audit bắt buộc, ghi audit thất bại | Không thực hiện thao tác |
| Cache permit đã thu hồi | Grant/ACL/tenant membership đổi | Không dùng cache stale trái chính sách |
| Sai tenant | User `T1` xin tài liệu `T2`, dù role có `read` | `DENY`; không lộ nội dung `T2` |
| Đổi ID tài liệu | User thay ID sang bản ghi private người khác | Không vượt object-level authorization |
| Job nền | Quyền hết hiệu lực trước lúc worker chạy | Worker không dùng permit cũ vô điều kiện |
| Đường API bỏ PDP | Một route hoặc endpoint tải file không gọi PEP | Integration test phát hiện và chặn đường bypass |
| Rollback bản cũ | Policy mới thu hồi quyền, policy cũ vẫn cho phép | Không fallback sang permit cũ khi không được chính sách cho phép |

### 9.1. Kiểm thử lỗi giả lập và tính chất bất biến

Ngoài test từng trường hợp, có thể kiểm thử một bất biến đơn giản:

```text
Mọi yêu cầu tới tài nguyên được bảo vệ:
    Nếu không có PERMIT hợp lệ
    hoặc không thực hiện được obligation bắt buộc
    => số thao tác nhạy cảm đã thực thi phải bằng 0.
```

Khi giả lập timeout, exception, dữ liệu `null`, policy hỏng hoặc quyết định không hợp lệ, hãy đo trực tiếp **không có bản ghi nào thay đổi, không có file nào được xuất, không có dữ liệu riêng tư nào được trả về**. Chỉ assert HTTP `403`/`503` có thể bỏ sót bug handler đã ghi dữ liệu **trước khi** trả lỗi.

### Bài tập tình huống

Lan là `editor` tại tenant `T1` và muốn sửa tài liệu `DOC-12`. Ba yêu cầu xảy ra:

1. PDP trả `DENY` do `DOC-12` thuộc người khác.
2. PDP không phản hồi vì timeout; membership và owner chưa được xác minh đầy đủ.
3. PDP trả `PERMIT` từ policy version cũ `v4`, trong khi version hiện hành `v5` đã thu hồi quyền sửa của Lan.

**Câu hỏi:** PEP phải làm gì trong từng yêu cầu? Có nên dùng bản permit cache trong lúc PDP timeout để giảm gián đoạn?

**Đáp án:** (1) Không sửa vì PDP đã từ chối. (2) Không sửa vì **chưa có permit hợp lệ**; có thể trả lỗi dịch vụ để client thử lại an toàn. (3) Không chấp nhận `PERMIT` cũ nếu contract hiện hành yêu cầu `v5`; cần đánh giá bằng policy đúng phiên bản. Cache chỉ được dùng khi có bằng chứng quyết định còn hiệu lực theo chính sách, không được dùng vô điều kiện để bỏ qua sự cố hoặc thu hồi quyền.

## 10. Ghi nhớ

- **Deny by default**: thiếu căn cứ cấp quyền hợp lệ thì không cho truy cập. **Fail closed**: policy, thuộc tính hoặc PDP gặp lỗi thì không tiếp tục thao tác được bảo vệ.
- **DENY** khác với **INDETERMINATE** và **NOT_APPLICABLE** ở lý do, nhưng cả ba đều **không phải PERMIT**. PEP chỉ thực thi khi có permit tin cậy và hoàn tất nghĩa vụ bắt buộc.
- Policy lỗi có thể đến từ **PAP, PIP, PDP, cache hoặc tích hợp PEP**. Đừng biến dữ liệu thiếu, timeout, version cũ hay `catch` thành `ALLOW`.
- **RBAC, ABAC, quyền cấp đối tượng và tenant** đều phải được đánh giá trên dữ liệu server đáng tin cậy; token đăng nhập hợp lệ không thay thế quyết định authorization.
- Có thể dùng timeout, circuit breaker, monitoring và rollback được kiểm soát để phục hồi dịch vụ, nhưng **không được mở quyền mặc định** khi hệ thống phân quyền lỗi.
- Kiểm thử phải chứng minh **không có dữ liệu đọc/ghi nhạy cảm được thực hiện** trong mọi nhánh lỗi, và audit cần phân biệt quyết định từ chối nghiệp vụ với lỗi đánh giá policy.
