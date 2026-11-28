# Default decision — Quyết định mặc định trong phân quyền

## Mục tiêu học tập

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hệ thống phải quyết định một **principal** có được thực hiện một **action** trên **resource** trong **context** hiện tại hay không. Bài **Default decision**, thuộc chương **Policy decision**, trả lời câu hỏi quan trọng: **Hệ thống phải làm gì nếu không tìm được quy tắc cho phép hoặc không đủ dữ liệu để đánh giá quyền?**

Sau bài này, bạn có thể:

1. Phân biệt `PERMIT`/`ALLOW`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE`, cũng như quyết định mặc định cuối cùng của hệ thống.
2. Giải thích và áp dụng hai nguyên tắc **deny by default** và **fail closed** tại điểm thực thi phân quyền phía server.
3. Thiết kế quy tắc kết hợp nhiều chính sách, xử lý quyền tường minh, role, thuộc tính ABAC, đối tượng và tenant mà không vô tình tạo đường cấp quyền mặc định.
4. Đảm bảo mọi endpoint, tài nguyên và hành động nhạy cảm đều đi qua bước kiểm tra, bao gồm tác vụ nền, quyền cấp đối tượng và các API chỉ dành cho dịch vụ.
5. Kiểm thử, audit và xử lý tình huống thiếu chính sách, dữ liệu không đáng tin, lỗi hệ thống quyết định quyền và cập nhật chính sách.

## 1. Default decision là gì?

**Default decision** là kết quả hệ thống sử dụng khi không có điều kiện chính sách nào cho phép một yêu cầu, hoặc khi quá trình quyết định không tạo được một kết quả cho phép hợp lệ. Đối với những tài nguyên cần bảo vệ, lựa chọn an toàn thông thường là **mặc định từ chối** (*deny by default*).

Ví dụ, tài liệu `doc-601` của tenant `team-a` chỉ được đọc bởi người có quyền `document.read` trong tenant đó. Người dùng `usr-42` đăng nhập và gửi yêu cầu:

```http
GET /api/tenants/team-a/documents/doc-601 HTTP/1.1
Authorization: Bearer <access-token>
```

Server có thể xác thực `usr-42`, nhưng nếu không tìm được quyền đọc hợp lệ trên `doc-601`, quyết định cuối cùng phải là `DENY`. **Đã đăng nhập không phải là một quy tắc `ALLOW`.**

```text
authorize(principal, action, resource, context)
  -> ALLOW | DENY

Không có bằng chứng ALLOW đáng tin cậy -> DENY
```

| Thành phần | Giá trị ví dụ | Vai trò trong quyết định |
| --- | --- | --- |
| **Principal** | User `usr-42` | Chủ thể được xét quyền; xác thực danh tính trước khi sử dụng |
| **Action** | `document.read` | Permission cụ thể được yêu cầu |
| **Resource** | `doc-601` | Tài nguyên thực, có tenant, chủ sở hữu và trạng thái |
| **Context** | Tenant `team-a`, thời điểm, chính sách hiện hành | Các điều kiện phải thỏa |

**Tính chất mặc định từ chối** không phụ thuộc vào việc API dùng `GET`, `POST`, `PUT` hay `DELETE`: action cần được xác định theo ý nghĩa nghiệp vụ. Ví dụ `POST /documents/{id}/publish` phải kiểm tra `document.publish` ngay cả khi URL không chứa từ `admin` hoặc `write`.

## 2. Các kết quả trung gian cần phân biệt

Một **Policy Decision Point (PDP)** có thể trả nhiều loại kết quả nội bộ. Bốn trạng thái dưới đây là một mô hình tư duy thường gặp; tên và cách biểu diễn cụ thể phụ thuộc hệ thống chính sách, không phải mọi thư viện đều trả nguyên văn bốn chuỗi này.

| Kết quả | Ý nghĩa | Cách xử lý an toàn ở bước thực thi cuối |
| --- | --- | --- |
| **`PERMIT` / `ALLOW`** | Có chính sách áp dụng và xác nhận yêu cầu được phép | Chỉ thực thi khi kết quả cuối cùng hợp lệ và mọi điều kiện bắt buộc đã thỏa |
| **`DENY`** | Có quy tắc từ chối tường minh hoặc bộ kết hợp đã quyết định từ chối | Không thực thi hành động |
| **`NOT_APPLICABLE`** | Không có quy tắc đang xét nào khớp với yêu cầu | Mặc định từ chối nếu không có chính sách khác cho phép |
| **`INDETERMINATE`** | Không thể đánh giá chắc chắn do thiếu dữ liệu tin cậy, lỗi parse, lỗi PIP/PDP hoặc lỗi hệ thống | **Fail closed**: không cấp quyền khi chưa có `PERMIT` hợp lệ |

Điểm quan trọng: **`NOT_APPLICABLE` không phải là `PERMIT`**. Một rule chỉ áp dụng cho `invoice.read` không cho phép `invoice.delete`; không thể vì “không tìm thấy rule cấm xóa” mà suy thành được xóa.

Tương tự, `INDETERMINATE` không đồng nghĩa với `DENY` tường minh trong nhật ký: hai trạng thái khác nhau về **nguyên nhân**, nhưng điểm thực thi phải chặn hành động nếu không có một kết quả cho phép hợp lệ.

### 2.1. Deny by default và fail closed khác nhau ở đâu?

- **Deny by default:** Khi mọi quy tắc đã được đánh giá hợp lệ nhưng không có quy tắc `ALLOW` áp dụng, quyết định cuối là `DENY`.
- **Fail closed:** Khi không thể xác nhận an toàn một quyết định, chẳng hạn PDP hết thời gian chờ hoặc dữ liệu quyền không đọc được, hệ thống không được chuyển lỗi thành `ALLOW`.

Ví dụ: không có role nào cấp `document.delete` là trường hợp **deny by default**. Database chứa membership bị lỗi và server không thể biết người dùng còn quyền hay không là trường hợp **fail closed**.

Không nên đồng nhất hai trường hợp này ở tầng quan sát. Khi audit, phân biệt `policy_no_match` với `policy_evaluation_error` giúp phát hiện thiếu chính sách, sự cố hạ tầng và hành vi bất thường.

## 3. Từ yêu cầu HTTP đến quyết định cuối cùng

Một kiến trúc phân quyền điển hình có các thành phần:

- **PEP (Policy Enforcement Point):** điểm chặn và thực thi kết quả; thường ở route handler, middleware, service layer hoặc nơi gọi dữ liệu.
- **PDP (Policy Decision Point):** nhận principal, action, resource, context và đánh giá các rule để ra quyết định.
- **PIP (Policy Information Point):** nguồn cung cấp thuộc tính, quan hệ và dữ liệu tin cậy; ví dụ membership tenant, ACL đối tượng, trạng thái tài khoản.
- **Policy store:** nơi lưu quy tắc hoặc các phiên bản chính sách được PDP sử dụng.

```mermaid
flowchart TD
    A["Client gọi API"] --> B["PEP: xác thực phiên/token"]
    B -->|Không hợp lệ| U["Từ chối: 401"]
    B -->|Hợp lệ| C["PEP xác định action và resource cần bảo vệ"]
    C --> D["PDP đánh giá chính sách"]
    D --> E["PIP: membership, ACL, tenant, thuộc tính"]
    E --> D
    D --> F{"Quyết định cuối là PERMIT hợp lệ?"}
    F -->|Có| G["PEP cho thực hiện action"]
    F -->|Không / lỗi / không khớp| H["PEP từ chối và ghi audit"]
```

PEP phải có khả năng **không thực hiện** hành động khi PDP từ chối hoặc không trả kết quả đáng tin cậy. Nếu PDP trả `DENY` nhưng endpoint vẫn tiếp tục đọc database rồi gửi dữ liệu, đó là lỗi ở PEP; chất lượng chính sách không cứu được đường thực thi bỏ qua kiểm tra.

**Không tin vào dữ liệu tự khai:** `userId`, `role`, `tenantId`, `isAdmin`, `resource.ownerId` hoặc `visibility` do client tự gửi không đủ để làm thuộc tính cho phép. Danh tính phải được ánh xạ từ session/token đã xác minh; membership, tenant thật, ACL và trạng thái tài nguyên phải được lấy từ nguồn có thẩm quyền.

## 4. Quy tắc kết hợp nhiều policy

Một yêu cầu có thể khớp nhiều chính sách: role ở tenant, chia sẻ trực tiếp, quyền chủ sở hữu, yêu cầu MFA và chính sách hạn chế dữ liệu nhạy cảm. **Default decision chỉ có ý nghĩa khi quy tắc kết hợp được định nghĩa rõ.**

| Cách kết hợp thường gặp | Ý nghĩa | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Deny-overrides** | `DENY` tường minh được ưu tiên khi có nhiều rule áp dụng | Nếu không định nghĩa phạm vi `DENY` chính xác, có thể từ chối quá rộng |
| **Permit-overrides** | Một `PERMIT` có thể thắng các kết quả khác theo ngữ nghĩa cụ thể của bộ kết hợp | Có thể bỏ qua một rule chặn bảo mật quan trọng nếu kết hợp sai |
| **First-applicable** | Quy tắc áp dụng đầu tiên quyết định | Thứ tự policy trở thành yếu tố bảo mật; một rule tổng quát có thể che rule cụ thể |
| **All-of / yêu cầu đồng thời** | Chỉ cho phép nếu nhiều điều kiện bắt buộc cùng thỏa | Cần phân biệt rule bắt buộc và rule tùy chọn |

### 4.1. Chính sách minh họa: DENY ưu tiên và mặc định từ chối

Để học cách xử lý default decision, bài này chọn **quy ước minh họa** sau:

1. Nếu bất kỳ rule từ chối **tường minh, có hiệu lực** nào khớp, kết quả cuối là `DENY`.
2. Nếu đánh giá rule có khả năng tác động đến kết quả gặp `INDETERMINATE`, xử lý theo **fail closed**; không cho phép cho đến khi đủ bằng chứng.
3. Nếu không có `DENY` hoặc lỗi, và có ít nhất một `PERMIT` phù hợp, quyết định cuối là `PERMIT`.
4. Nếu tất cả rule là `NOT_APPLICABLE` hoặc không có rule nào được cấu hình, kết quả cuối là `DENY`.

Đây là **quy tắc thiết kế của ví dụ**, không phải hành vi mặc định của mọi engine chính sách. Các engine có thể có thuật toán kết hợp khác nhau hoặc phân biệt nhiều loại `INDETERMINATE`. Khi triển khai phải đọc đúng semantics của engine được chọn, kiểm thử và cố định cấu hình kết hợp ở phiên bản chính sách.

| Rule cấp quyền | Rule hạn chế | Trạng thái đánh giá | Quyết định cuối của chính sách ví dụ |
| --- | --- | --- | --- |
| `PERMIT` | `NOT_APPLICABLE` | Đủ dữ liệu | `PERMIT` |
| `PERMIT` | `DENY` | Đủ dữ liệu | `DENY` |
| `NOT_APPLICABLE` | `NOT_APPLICABLE` | Đủ dữ liệu | `DENY` mặc định |
| `PERMIT` | `INDETERMINATE` (rule hạn chế liên quan) | Thiếu dữ liệu | `DENY` do fail closed |
| Không có rule nào | Không có | Không có cấu hình | `DENY` mặc định |

**Lưu ý:** Quy tắc kết hợp được áp dụng ở **bên trong PDP**; PEP chỉ nên nhận quyết định cuối và thực thi. Không thiết kế nhiều tầng kiểm tra mỗi nơi tự diễn giải một kiểu `NOT_APPLICABLE`, làm kết quả giữa gateway và service khác nhau.

## 5. Default decision trong RBAC, ABAC và quyền theo đối tượng

### 5.1. RBAC: không có role phù hợp nghĩa là không có quyền

Role-based access control ánh xạ role đến permission trong một phạm vi nhất định. Ví dụ:

| Role trong tenant | `invoice.read` | `invoice.update` | `invoice.delete` |
| --- | --- | --- | --- |
| `viewer` | `PERMIT` | Không có rule `PERMIT` | Không có rule `PERMIT` |
| `editor` | `PERMIT` | `PERMIT` | Không có rule `PERMIT` |
| `billing_admin` | `PERMIT` | `PERMIT` | `PERMIT`, nếu đủ điều kiện khác |

Nếu principal là `editor` nhưng muốn `invoice.delete`, **không có grant tương ứng** nên kết quả là `DENY`. Không dựa vào cách gọi role như `editor`, `supervisor` để suy quyền chưa được ánh xạ cụ thể.

Role thường có phạm vi: một user là `billing_admin` tại tenant A không mặc nhiên được xóa hóa đơn tại tenant B. Nếu một hệ thống lưu role toàn cục nhưng dữ liệu có ranh giới tenant, cần thêm điều kiện tenant hoặc membership trước khi trả `PERMIT`.

### 5.2. ABAC: thiếu thuộc tính tin cậy không tự trở thành đạt điều kiện

ABAC sử dụng thuộc tính của principal, action, resource và context. Ví dụ, chỉ cho phép xuất báo cáo mật khi:

```text
principal.department == "finance"
AND principal.status == "active"
AND resource.classification == "restricted"
AND context.mfaVerified == true
```

Nếu hệ thống không tải được thuộc tính `mfaVerified` hoặc không xác minh được nguồn phát hành, điều kiện **không được tự hiểu là `true`**. Khi không đủ dữ liệu để quyết định, xử lý theo **fail closed**. Nếu thuộc tính có giá trị xác định nhưng không thỏa, quy tắc có thể trả `DENY` hoặc `NOT_APPLICABLE` theo thiết kế; dù cách nào, cũng không có `PERMIT` hợp lệ để thực thi.

### 5.3. Quyền cấp đối tượng và tenant

Quyền truy cập một đối tượng không có nghĩa được truy cập tất cả đối tượng cùng loại. `invoice.read` được cấp cho `inv-101` không cho phép đọc `inv-102` nếu không có grant khác.

Một quyết định hợp lệ cần xét tối thiểu:

1. Principal đã được xác thực bằng cơ chế phù hợp; anonymous chỉ được dùng cho những action công khai được định nghĩa rõ.
2. Principal được phép hoạt động trong tenant đang xét (trừ chính sách công khai xuyên tenant được thiết kế rõ).
3. Resource thực tế thuộc tenant/đối tượng mà chính sách đang đánh giá.
4. Action được cấp bởi role, quan hệ sở hữu, ACL hoặc rule ABAC phù hợp.
5. Không có điều kiện ngăn truy cập như tài khoản bị vô hiệu hóa, thời hạn grant hết hiệu lực hoặc trạng thái tài nguyên bị khóa.

Nếu thiếu grant hoặc resource không thuộc tenant, **không có đường mặc định cho phép**. Chỉ việc đổi URL từ `/tenants/a/...` sang `/tenants/b/...` không được khiến hệ thống suy ra một `PERMIT` mới.

## 6. Ngoại lệ có chủ đích: tài nguyên công khai cũng cần rule `PERMIT`

Không phải mọi request đều yêu cầu user đăng nhập. Trang tin đã được xuất bản hoặc một tài liệu được đánh dấu công khai có thể cho phép anonymous đọc. **Điểm quan trọng là quyền công khai phải được cấp tường minh bằng chính sách**, không phải do hệ thống thiếu rule nên mặc định cho phép.

Ví dụ rule:

```text
IF action == "article.read"
   AND resource.visibility == "public"
   AND resource.publicationStatus == "published"
THEN PERMIT
ELSE NOT_APPLICABLE
```

Trong ví dụ này, server phải tải `visibility` và `publicationStatus` của **đúng bài viết** từ nguồn đáng tin. Nếu bài viết bị chuyển sang `private`, nếu chưa được xuất bản hoặc nếu không tải được trạng thái, rule không tạo ra `PERMIT` hợp lệ. Quyền `article.update`, `article.delete` vẫn phải được xét theo policy riêng.

**Tránh lỗ hổng chuyển đổi từ public sang private:** khi trạng thái tài nguyên đổi, invalidate cache và search index theo chính sách phù hợp. Nếu cache giữ kết quả `PERMIT` cũ mà bỏ qua phiên bản trạng thái, dữ liệu có thể bị lộ dù PDP hiện tại sẽ từ chối.

## 7. Ví dụ TypeScript: từ kết quả rule đến default DENY

Đoạn mã dưới đây minh họa một PDP đơn giản cho tài liệu nội bộ. Các điều kiện được áp dụng:

- User phải active và có membership trong đúng tenant. `tenant_admin` được đọc và sửa tài liệu của tenant; `editor` được đọc và sửa tài liệu do mình sở hữu; `viewer` chỉ được đọc tài liệu của tenant.
- Tài liệu bị xóa hoặc bị khóa phân quyền sẽ tạo `DENY` tường minh.
- Policy trả `NOT_APPLICABLE` khi không có rule cho phép đúng action.
- Dữ liệu chưa được xác minh, bị thiếu hoặc quá trình tính quyền có lỗi phải tạo kết quả không cho phép.
- **Không triển khai quyền xóa trong ví dụ**: `document.delete` sẽ mặc định bị từ chối cho đến khi có rule riêng.

```ts
type Action = "document.read" | "document.update" | "document.delete";
type Role = "viewer" | "editor" | "tenant_admin";
type RuleDecision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Principal = {
  id: string;
  accountActive: boolean;
  activeTenantId: string;
};

type Membership = {
  principalId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  deleted: boolean;
  accessLocked: boolean;
};

function evaluateDocumentPolicy(
  principal: Principal,
  membership: Membership | null,
  action: Action,
  document: Document | null
): RuleDecision {
  // Document/membership phải do server tải từ nguồn có thẩm quyền.
  if (document === null) return "INDETERMINATE";
  if (!principal.accountActive) return "DENY";
  if (document.deleted || document.accessLocked) return "DENY";

  // Đây là rào chắn tenant dùng cho MỌI action.
  if (principal.activeTenantId !== document.tenantId) return "DENY";
  if (
    !membership || !membership.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== document.tenantId
  ) return "DENY";

  if (action === "document.read") {
    return "PERMIT"; // Mọi role trong tenant đều có quyền đọc theo ví dụ.
  }
  if (action === "document.update") {
    const isTenantAdmin = membership.role === "tenant_admin";
    const isOwnerEditor =
      membership.role === "editor" && document.ownerPrincipalId === principal.id;
    return (isTenantAdmin || isOwnerEditor) ? "PERMIT" : "NOT_APPLICABLE";
  }

  // document.delete chưa có chính sách cho phép: NOT_APPLICABLE.
  return "NOT_APPLICABLE";
}

function enforceDefaultDeny(decision: RuleDecision): boolean {
  // Chỉ PERMIT tường minh mới mở khóa hành động.
  return decision === "PERMIT";
}
```

Ví dụ áp dụng ở route handler:

```ts
// Pseudocode: chỉ chạy sau khi request đã được xác thực.
// principal, membership và document đều do server xác minh/truy xuất.
try {
  const ruleDecision = evaluateDocumentPolicy(
    principal, membership, "document.update", document
  );
  if (!enforceDefaultDeny(ruleDecision)) {
    return denyResponse();
  }
  return await updateDocumentWithConditions(document.id, incomingChanges);
} catch (error) {
  auditPolicyEvaluationError(error); // Không ghi token hoặc dữ liệu nhạy cảm.
  return denyResponse();            // Fail closed, không chạy UPDATE.
}
```

Đoạn route trên dùng các hàm minh họa và phải được đặt trong hệ thống bảo đảm dữ liệu ở thời điểm cập nhật còn hợp lệ (transaction, ghi có điều kiện, versioning hoặc cơ chế tương đương). Tránh lỗi **TOCTOU** khi quyền, tenant hoặc trạng thái tài liệu thay đổi giữa lúc kiểm tra và lúc ghi. Ngoài TypeScript compile-time, dữ liệu runtime cần được xác thực schema và nguồn tin cậy; không nên ép kiểu tùy ý từ body để tạo `principal`, `membership` hoặc `document`.

### 7.1. Nếu kết hợp nhiều rule thì sao?

Ví dụ minh họa quy tắc **deny-overrides và fail-closed** đã chọn ở mục 4:

```ts
function combineDecisions(results: readonly RuleDecision[]): RuleDecision {
  if (results.includes("DENY")) return "DENY";
  if (results.includes("INDETERMINATE")) return "INDETERMINATE";
  if (results.includes("PERMIT")) return "PERMIT";
  return "DENY"; // Không có policy nào áp dụng.
}

function isAuthorized(results: readonly RuleDecision[]): boolean {
  return combineDecisions(results) === "PERMIT";
}
```

Đây là cách kết hợp **bảo thủ**: nếu một rule liên quan không đánh giá được, không cho phép chỉ nhờ một rule khác `PERMIT`. Trong hệ thống thật, cần xác định **phạm vi áp dụng** của từng rule trước khi kết hợp. Một lỗi trong policy không liên quan không nhất thiết phải tham gia tập kết quả. Không đưa các kết quả tùy ý từ client vào hàm này.

## 8. Rủi ro của “mặc định cho phép” trong thực tế

Một số mẫu code nhìn đơn giản nhưng tạo lỗ hổng:

```ts
// KHÔNG AN TOÀN: absence of DENY bị diễn giải thành ALLOW.
const allowed = decision !== "DENY";

// KHÔNG AN TOÀN: lỗi dịch vụ phân quyền biến thành cho phép.
try {
  return await checkPermission();
} catch {
  return true;
}

// KHÔNG AN TOÀN: không khai báo quyền cho route mới thì được truy cập.
if (!routePolicy) return next();
```

Các lỗi này có thể làm `NOT_APPLICABLE`, `INDETERMINATE` hoặc **route mới chưa đăng ký** trở thành đường vào trái phép. Mẫu an toàn hơn là định nghĩa quyền theo action, kiểm tra ở server và chỉ tiếp tục khi PDP trả `PERMIT` hợp lệ.

| Lỗi | Tình huống | Cách khắc phục |
| --- | --- | --- |
| **Implicit allow** | Không có policy thì “đi tiếp” | Mọi route nhạy cảm cần policy; thiếu policy phải từ chối |
| **Fail open** | PDP timeout, code trả `true` | Khi không đánh giá được, từ chối và ghi nhận lỗi |
| **Quyền toàn cục không có scope** | `admin` ở tenant A đọc tenant B | Membership/grant theo tenant và resource thực |
| **Tin role từ client** | Header `X-Role: admin` mở quyền | Principal/role phải do server xác thực và truy xuất |
| **Bỏ qua object-level** | Có `invoice.read` nên đọc mọi hóa đơn | Kiểm tra quan hệ với đúng resource, tenant và scope |
| **Policy mới che rule hạn chế** | `PERMIT` tổng quát vượt `DENY` nhạy cảm | Định nghĩa precedence/kết hợp và test xung đột |
| **Cache `PERMIT` thiếu ngữ cảnh** | Grant bị thu hồi nhưng cache còn cho phép | Cache key và cơ chế invalidation theo principal, action, resource, tenant, phiên bản policy |
| **Kiểm tra chỉ ở UI** | Ẩn nút xóa nhưng API xóa vẫn hoạt động | PEP thực thi ở backend trước mỗi thao tác bảo vệ |

### 8.1. Default decision cho endpoint mới

Khi triển khai một API mới, **sự thiếu vắng cấu hình phân quyền phải là trạng thái bị từ chối**. Một cách triển khai là yêu cầu route đăng ký `action` cụ thể và đảm bảo test phát hiện các route chưa có policy. Cũng cần duy trì danh sách endpoint công khai đã được phê duyệt rõ ràng; ngoại lệ công khai phải có rule `PERMIT` thích hợp, không dựa trên cơ chế “route nào chưa khai báo thì public”.

### 8.2. Default decision cho service principal và tác vụ nền

Tác vụ tự động, job queue consumer hoặc service-to-service API cũng cần principal và policy riêng. Không tạo trường hợp ngoại lệ kiểu “service nội bộ luôn được phép”. Một worker có grant `report.read` không mặc nhiên có `report.delete`. Nếu worker hành động thay người dùng, phải xét quyền của actor service, effective user và delegated scope, tránh lỗi **confused deputy**.

## 9. Audit và khả năng giải thích kết quả

Một bản ghi audit hữu ích cần phân biệt **kết quả đánh giá rule** với **quyết định cuối tại PEP**:

```json
{
  "requestId": "req-2049",
  "principalId": "usr-42",
  "tenantId": "team-a",
  "action": "document.delete",
  "resourceType": "document",
  "resourceId": "doc-601",
  "policyResult": "NOT_APPLICABLE",
  "finalDecision": "DENY",
  "reason": "no_applicable_permit",
  "policyVersion": "v17"
}
```

Nên ghi thêm thời điểm, actor/effective principal nếu có ủy quyền và kết quả thực thi nếu hành động đã được phép. Khi xảy ra lỗi PIP/PDP, ghi mã lý do **đã lọc thông tin nhạy cảm**, thay vì đẩy lỗi chi tiết hoặc access token vào log. Tài nguyên bị từ chối có thể được trả `403 Forbidden` hoặc `404 Not Found` tùy chính sách che giấu sự tồn tại; nhật ký nội bộ vẫn nên giúp điều tra quyết định.

**Không xem `PERMIT` là bằng chứng thao tác đã hoàn tất.** Sau khi cấp quyền, thao tác cập nhật vẫn có thể thất bại vì version mismatch, ràng buộc dữ liệu hoặc lỗi hệ thống. Audit nên phân biệt `authorizationDecision` và `executionOutcome`.

## 10. Kiểm thử default decision

Hãy chuẩn bị ít nhất hai principal (`usr-42` và `usr-99`), hai tenant (`team-a`, `team-b`) và hai tài liệu khác owner. Tạo policy chỉ cho `viewer` đọc tài liệu tenant mình; `editor` có thể cập nhật tài liệu được phân quyền; không có rule cấp `document.delete`.

| Tình huống | Quyết định mong đợi | Lý do |
| --- | --- | --- |
| `viewer` đọc đúng tài liệu trong tenant được phép | `PERMIT` nếu các điều kiện khác đều hợp lệ | Có rule `ALLOW` rõ ràng |
| `viewer` gọi `document.update` | `DENY` | Không có rule `ALLOW` cho action này |
| `editor` gọi `document.delete` khi chưa khai báo policy xóa | `DENY` | `NOT_APPLICABLE` chuyển thành default deny |
| User đổi resource ID sang tài liệu tenant khác | `DENY` | Tenant và object permission không khớp |
| User giả mạo `role=admin` trong body/header | `DENY` nếu thiếu grant thật | Client tự khai không quyết định quyền |
| Role bị thu hồi, policy cache được cập nhật | `DENY` | Không còn grant có hiệu lực |
| PDP timeout hoặc PIP không tải được membership | `DENY` tại PEP | `INDETERMINATE` phải fail closed |
| Hai rule đồng thời trả `PERMIT` và `DENY` | `DENY` | Theo thuật toán deny-overrides đã chọn |
| Route mới không có policy | Từ chối | Không được mặc định mở quyền |
| Anonymous đọc bài viết `public` đã xuất bản | `PERMIT` | Có policy công khai tường minh |
| Anonymous cập nhật bài viết `public` | `DENY` | Rule công khai chỉ cấp `read` |
| Dịch vụ có grant `report.read` gọi `report.delete` | `DENY` | Scope không cho phép thao tác xóa |

Các bài test cần thực thi ở **API/server**, không chỉ mô phỏng giao diện. Thử thêm truy vấn danh sách, tải file đính kèm, API GraphQL, batch action, endpoint quản trị, tác vụ bất đồng bộ và các đường truy cập qua service khác. Với truy vấn trả nhiều tài nguyên, cần giới hạn dữ liệu theo quyền tại điểm lấy dữ liệu; không đọc tất cả bản ghi rồi gửi cho client với hy vọng UI sẽ tự lọc.

## 11. Tình huống thực hành: một chính sách bị thiếu

**Bối cảnh:** Ứng dụng quản lý hóa đơn có tenant `north` và `south`. Người dùng Lan là `viewer` ở `north`, `editor` ở `south`. API hiện có rule `invoice.read` cho `viewer` và `editor`, rule `invoice.update` cho `editor`; chưa có rule `invoice.delete` và chưa có rule truy cập công khai. Một nhóm lập trình viên thêm endpoint xóa hóa đơn và xử lý như sau:

```ts
const decision = await policyEngine.evaluate(request);
if (decision !== "DENY") {
  await deleteInvoice(request.params.id);
}
```

Hãy trả lời:

1. Vì sao code trên có thể xóa hóa đơn dù chưa khai báo quyền `invoice.delete`?
2. Khi `evaluate` trả `NOT_APPLICABLE` hoặc `INDETERMINATE`, quyết định cuối cần là gì?
3. Nếu Lan là `editor` ở `south`, liệu role đó có cấp quyền xóa ở `north` không?
4. Cần thêm những kiểm tra gì trước khi xóa một hóa đơn được chọn qua ID?
5. Nếu một hóa đơn được công khai cho người chưa đăng nhập xem, quyền công khai đó có cho phép xóa hóa đơn không?
6. Audit nên lưu những thông tin nào để biết có request nào bị từ chối do thiếu policy thay vì do lỗi hệ thống?

**Gợi ý lời giải:**

1. Điều kiện `decision !== "DENY"` coi cả `NOT_APPLICABLE`, `INDETERMINATE` và các giá trị khác như được phép. Đây là lỗi **implicit allow**.
2. `DENY` tại PEP; cần lưu rõ nguyên nhân là không có rule áp dụng hay không thể đánh giá được.
3. Không. Role thuộc phạm vi tenant; action `invoice.delete` còn chưa được cấp trong chính sách.
4. Xác thực principal, kiểm tra membership đúng tenant, tải tài nguyên thật từ server, kiểm tra owner/ACL hoặc role theo policy, trạng thái và điều kiện nghiệp vụ, rồi thực thi xóa có kiểm soát đồng thời và audit.
5. Không. Quyền `invoice.read` công khai (nếu có rule tường minh) chỉ áp dụng cho hành động đọc trong điều kiện đã định, không tự cấp `invoice.delete`.
6. Lưu request ID, principal/actor, tenant, action, resource, kết quả trung gian (`NOT_APPLICABLE`/`INDETERMINATE`), quyết định cuối, mã lý do, phiên bản policy và thời điểm; tránh lộ dữ liệu nhạy cảm trong log.

## Ghi nhớ

**Default decision an toàn cho tài nguyên cần bảo vệ là `DENY`, trừ khi một quy tắc `PERMIT` có hiệu lực đã được đánh giá đầy đủ.** `NOT_APPLICABLE` không có nghĩa được phép; `INDETERMINATE` phải được xử lý theo **fail closed**. Quyền cần được quyết định theo **principal, action, resource và context**, bao gồm RBAC, ABAC, quyền cấp đối tượng và tenant. PEP ở server phải thực thi kết quả trên mọi đường truy cập, hỗ trợ audit phân biệt thiếu quyền với lỗi đánh giá và được kiểm thử khi có route mới, thay đổi policy hoặc thu hồi grant.
