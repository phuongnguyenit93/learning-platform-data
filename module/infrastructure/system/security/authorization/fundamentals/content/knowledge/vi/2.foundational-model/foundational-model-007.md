# Decision — Quyết định cấp quyền trong mô hình Authorization

> **Chương:** Mô hình nền tảng  
> **Module:** SECURITY_AUTHORIZATION_FUNDAMENTALS  
> **Trọng tâm:** Hệ thống trả lời một yêu cầu truy cập bằng quyết định **cho phép** hay **từ chối**, dựa trên chủ thể, hành động, tài nguyên và ngữ cảnh đáng tin cậy.

Trong bảo mật ứng dụng, *decision* không chỉ là một biến `true`/`false`. Đó là **kết luận có căn cứ từ chính sách phân quyền**, được áp dụng trước khi hệ thống cho phép đọc dữ liệu hoặc thay đổi trạng thái. Một người đã đăng nhập có thể được đọc một tài liệu nhưng không được sửa; họ cũng có thể là quản trị viên của tenant A mà hoàn toàn không có quyền trong tenant B.

Bài học này tập trung vào **quyết định cấp quyền (authorization decision)**: quyết định được tạo ra thế nào, ai chịu trách nhiệm thực thi, xử lý thế nào khi thiếu dữ liệu hoặc chính sách xung đột, và làm sao chứng minh hệ thống thực sự tuân thủ kết quả đó. Nội dung là nền tảng để thực hành RBAC, ABAC, quyền trên từng đối tượng, tenant isolation, quản lý chính sách, kiểm toán và kiểm thử lỗi truy cập.

## 1. Decision nằm ở đâu trong một yêu cầu truy cập?

Một yêu cầu phổ biến có thể biểu diễn như sau:

~~~text
Người dùng đã đăng nhập u17
  -> yêu cầu document.update đối với tài liệu d42 trong tenant t1
  -> hệ thống lấy thuộc tính thực của u17 và d42
  -> đánh giá chính sách
  -> Decision: ALLOW hoặc DENY
  -> thực thi kết quả tại API/server
~~~

Ở đây:

- **Authentication** xác định ai đang gửi yêu cầu: ví dụ phiên hợp lệ thuộc người dùng `u17`.
- **Authorization** xác định người đó **được phép thực hiện hành động cụ thể** hay không.
- **Decision** là kết quả đánh giá chính sách đối với **một yêu cầu cụ thể tại một thời điểm cụ thể**.
- **Enforcement** là hành động chặn hoặc tiếp tục xử lý dựa trên kết quả. Decision đúng nhưng endpoint bỏ qua nó vẫn tạo thành lỗ hổng.

Công thức khái niệm:

~~~text
Decision = evaluate(Subject, Action, Resource, Context, Policy)
~~~

Ví dụ, `ALLOW` cho hành động `document.read` trên tài liệu `d42` **không suy ra** `ALLOW` cho `document.delete` trên chính tài liệu đó, càng không suy ra quyền đọc `d99` của tenant khác.

## 2. Dữ liệu đầu vào của một decision

| Thành phần | Câu hỏi | Ví dụ | Nguồn đáng tin cậy |
|---|---|---|---|
| **Subject** | Ai đang yêu cầu? | `u17`, tài khoản còn hoạt động | Danh tính từ middleware xác thực, dữ liệu tài khoản ở server |
| **Action** | Muốn làm gì? | `document.read`, `document.update`, `document.delete` | Ánh xạ từ thao tác nghiệp vụ/API do server định nghĩa |
| **Resource** | Tài nguyên cụ thể nào? | `d42` có `tenantId=t1`, `ownerId=u17`, `locked=false` | Bản ghi được tải từ nguồn dữ liệu đáng tin cậy |
| **Context** | Điều kiện hiện tại ra sao? | Thành viên tenant còn hiệu lực, thời điểm, trạng thái duyệt | Membership/policy/context được server kiểm chứng |
| **Policy** | Quy tắc nào có hiệu lực? | Editor chỉ sửa tài liệu mình sở hữu nếu chưa khóa | Cấu hình/chính sách được kiểm soát phiên bản |

Một request có thể mang `documentId` và `tenantId` để **chỉ ra đối tượng muốn truy cập**, nhưng các giá trị đó chỉ là yêu cầu của client. Server phải xác minh đối tượng thực sự thuộc tenant nào và người gọi thực sự có quyền trong tenant đó. Không dùng `role`, `ownerId`, `isAdmin` hoặc `locked` do client gửi lên làm căn cứ cấp quyền.

**Decision phải đủ cụ thể.** Đánh giá `user.role === "editor"` chỉ mới trả lời một phần của bài toán: vai trò gì, **ở tenant nào**, trên **bản ghi nào**, với **điều kiện nào**? Nếu thiếu các chiều này, hệ thống dễ mắc lỗi BOLA/IDOR — truy cập được đối tượng của người khác bằng cách thay ID.

## 3. Kết quả decision: đơn giản ở biên, phong phú khi đánh giá

Đối với điểm thực thi ở server, hợp đồng an toàn nhất là: **chỉ tiếp tục khi nhận được `ALLOW` rõ ràng**. Mọi kết quả khác đều không được thực thi hành động được bảo vệ.

Trong hệ thống có nhiều chính sách, máy đánh giá nội bộ còn có thể phân biệt:

| Kết quả đánh giá | Ý nghĩa | Xử lý an toàn tại điểm thực thi |
|---|---|---|
| `ALLOW` | Có quy tắc cho phép, mọi điều kiện bắt buộc đều thỏa | Có thể thực hiện hành động; vẫn phải thực thi các điều kiện đi kèm |
| `DENY` | Có quy tắc từ chối hoặc một điều kiện bắt buộc không thỏa | Chặn yêu cầu |
| `NOT_APPLICABLE` | Quy tắc đang xét không áp dụng cho yêu cầu này | Tiếp tục phối hợp với quy tắc khác; **không tự biến thành cho phép** |
| `INDETERMINATE` | Không thể đánh giá chắc chắn do lỗi/thiếu thuộc tính, nguồn chính sách không khả dụng... | Không cho phép truy cập; xử lý lỗi theo hợp đồng API |

`NOT_APPLICABLE` và `INDETERMINATE` là những trạng thái **nội bộ tùy theo policy engine**, không phải mã HTTP và cũng không nhất thiết xuất hiện trong API của mọi hệ thống. Sau bước kết hợp chính sách, PEP nên nhận một quyết định cuối rõ ràng: `ALLOW` hoặc từ chối. Chính sách **deny by default** quy định rằng không tìm thấy quy tắc cho phép thì không có quyền.

Một decision có thể kèm **metadata phục vụ thực thi và kiểm toán**, nhưng không nhất thiết phải gửi tất cả dữ liệu đó cho client:

~~~json
{
  "effect": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "matchedPolicy": "document.update.ownership",
  "policyVersion": "documents.v3",
  "evaluationId": "eval-8af2",
  "obligations": []
}
~~~

`reasonCode` và `matchedPolicy` giúp điều tra vận hành. Không trả về chi tiết nhạy cảm như “tài liệu thuộc tenant bí mật t2” cho người không có quyền biết tài liệu tồn tại.

## 4. Những thành phần tạo và thực thi quyết định

Một kiến trúc thường gặp tách **đánh giá** ra khỏi **thực thi**:

~~~mermaid
flowchart TD
    A[Client yêu cầu thao tác] --> B[Authentication xác định subject]
    B --> C[PEP chặn tại API hoặc service]
    C --> D[PDP đánh giá policy]
    E[PAP quản lý phiên bản và quy tắc] --> D
    F[PIP cung cấp membership và thuộc tính tin cậy] --> D
    D --> G{Decision cuối cùng}
    G -- ALLOW --> H[PEP thực thi obligation và thao tác]
    G -- DENY hoặc lỗi --> I[PEP từ chối]
    H --> J[Audit khi cần]
    I --> J
~~~

- **PEP — Policy Enforcement Point**: điểm chặn tại controller, service, gateway hoặc data layer. PEP chịu trách nhiệm bảo đảm hành động không chạy khi chưa được cấp quyền.
- **PDP — Policy Decision Point**: bộ phận đánh giá chính sách và trả quyết định; có thể là hàm thư viện hoặc dịch vụ riêng.
- **PIP — Policy Information Point**: cung cấp thuộc tính đáng tin cậy, ví dụ trạng thái membership, quyền sở hữu và trạng thái tài liệu.
- **PAP — Policy Administration Point**: nơi quản lý, rà soát và triển khai quy tắc/policy.

Những tên gọi này mô tả **trách nhiệm logic**, không bắt buộc hệ thống phải triển khai bốn microservice riêng biệt. Một ứng dụng nhỏ có thể có PDP là hàm `decide()` trong backend, nhưng PEP vẫn phải gọi nó ở mọi luồng truy cập cần bảo vệ.

Một quyết định được tạo ra đúng nhưng chỉ dùng để **ẩn nút trên UI** thì không đủ: người dùng vẫn có thể gọi API trực tiếp. Quyền truy cập cần được thực thi ở phía server, kể cả khi request đến từ ứng dụng di động, job nền, GraphQL, WebSocket hay API nội bộ.

## 5. Thiết kế quy tắc: quyền chung, điều kiện đối tượng và ranh giới tenant

Xét ứng dụng quản lý tài liệu cho nhiều tổ chức:

- Mỗi tài liệu thuộc **đúng một tenant**.
- Một người dùng có thể có vai trò khác nhau tại các tenant khác nhau.
- `viewer` được đọc; `editor` được đọc và sửa **tài liệu do mình sở hữu**; `admin` được đọc, sửa và xóa tài liệu trong tenant.
- Tài liệu đã khóa không được sửa hoặc xóa bởi các vai trò trên.
- Tài khoản bị đình chỉ, membership không còn hiệu lực và truy cập chéo tenant đều bị từ chối.

Đây là ví dụ **kết hợp các mô hình**. RBAC quyết định vai trò nào có thể yêu cầu thao tác; ABAC kiểm tra thuộc tính như `locked`, `ownerId`, `active`; kiểm soát **object-level** kiểm tra đúng tài liệu; và tenant boundary buộc mọi quyền nằm trong phạm vi tổ chức tương ứng. Một ứng dụng chia sẻ tài liệu cho từng người có thể bổ sung ACL hoặc quan hệ ReBAC vào chính sách đọc.

### Ma trận quyết định ví dụ

| Chủ thể và tài nguyên | Hành động | Decision | Lý do |
|---|---|---|---|
| `viewer` tại `t1`, tài liệu `t1` | Đọc | `ALLOW` | Đủ membership và quyền đọc |
| `viewer` tại `t1`, tài liệu `t1` | Sửa | `DENY` | Vai trò không cho sửa |
| `editor` tại `t1`, sở hữu tài liệu chưa khóa | Sửa | `ALLOW` | Đúng owner và trạng thái |
| `editor` tại `t1`, tài liệu của đồng nghiệp | Sửa | `DENY` | Không đúng owner |
| `editor` tại `t1`, tài liệu của mình đã khóa | Sửa | `DENY` | Trạng thái khóa là điều kiện chặn |
| `admin` tại `t1`, tài liệu chưa khóa thuộc `t2` | Xóa | `DENY` | Quyền admin không vượt ranh giới tenant |
| `admin` tại `t1`, tài liệu `t1` đã khóa | Xóa | `DENY` | Chính sách cấm xóa tài liệu khóa |
| Thành viên đã bị thu hồi | Đọc | `DENY` | Membership không còn hiệu lực |

Không có hàng `ALLOW` trong bảng cho một tình huống **không có nghĩa được tự suy ra** cho phép. Nếu chưa có quy tắc, hệ thống từ chối mặc định. Đây là lý do cần xác định hành động theo nghiệp vụ cụ thể: `document.share`, `document.export` hay `membership.changeRole` phải có quy tắc riêng nếu được hỗ trợ.

## 6. Khi nhiều chính sách cùng áp dụng: kết hợp decision thế nào?

Một yêu cầu có thể đồng thời thỏa quy tắc chung cho đọc tài liệu và vi phạm quy tắc bảo vệ tenant. Vì thế phải định nghĩa rõ **cách kết hợp (policy combining)** thay vì trông chờ thứ tự `if` phát sinh ngẫu nhiên.

Ví dụ chính sách:

~~~text
P1: Nếu subject bị đình chỉ                    -> DENY
P2: Nếu không có membership hợp lệ              -> DENY
P3: Nếu document.tenantId khác request tenant  -> DENY
P4: Nếu document.locked và action là update     -> DENY
P5: Nếu editor là owner và action là update     -> ALLOW
P6: Nếu admin và action là update               -> ALLOW
Mặc định:                                        -> DENY
~~~

Nếu **P5 trả `ALLOW`** trong khi **P4 trả `DENY`**, kết quả cuối phải là **`DENY`** theo chính sách bảo vệ tài liệu khóa.

Có một số chiến lược kết hợp khác nhau:

| Chiến lược | Ý nghĩa | Khi áp dụng cần chú ý |
|---|---|---|
| **Deny-overrides** | Bất kỳ quy tắc từ chối có hiệu lực nào cũng ngăn truy cập | Dễ biểu đạt điều kiện chặn cứng; phải xác định rõ phạm vi từng quy tắc |
| **Permit-overrides** | Một quy tắc cho phép có thể thắng quy tắc từ chối | Nguy hiểm nếu dùng với quy tắc tenant/suspended/locked; chỉ nên dùng khi thiết kế chính sách chủ đích |
| **First-applicable** | Lấy kết quả từ quy tắc áp dụng đầu tiên | Thứ tự quy tắc ảnh hưởng kết quả; phải version, review và kiểm thử thứ tự |
| **Only-one-applicable** | Chỉ hợp lệ khi đúng một quy tắc áp dụng | Giúp phát hiện chính sách chồng lấn; cần xử lý trạng thái lỗi nhất quán |

Không tồn tại quy tắc mặc định chung cho **mọi** policy engine; nhóm thiết kế phải quy định rõ thuật toán. Đối với ví dụ của bài, điều kiện tenant, tài khoản, membership và khóa tài liệu là **điều kiện bắt buộc**, không thể bị một quy tắc cho phép ở bước sau bỏ qua.

Nếu bộ máy đánh giá lỗi ở một điều kiện quan trọng, **không được tự động coi điều kiện đó là đúng**. Có thể trả lỗi dịch vụ riêng hoặc ghi nhận trạng thái đánh giá thất bại, nhưng PEP vẫn phải chặn thao tác.

## 7. Cài đặt một hàm `decide()` có thể kiểm thử

Ví dụ TypeScript sau thể hiện một hàm quyết định **không phát sinh tác dụng phụ**. Hàm nhận toàn bộ dữ liệu đã được server kiểm chứng và trả kết quả rõ ràng. Nhờ đó, có thể viết unit test cho mọi tổ hợp quyền mà không cần dựng API thật.

~~~ts
type Action = "document.read" | "document.update" | "document.delete";
type Effect = "ALLOW" | "DENY";
type Role = "viewer" | "editor" | "admin";

type Subject = {
  id: string;
  status: "active" | "suspended";
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
};

type AuthorizationInput = {
  subject: Subject;
  action: Action;
  resource: DocumentResource;
  context: {
    requestedTenantId: string;
    membership: Membership | null;
  };
};

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents.v1";

function allow(reasonCode: string): Decision {
  return { effect: "ALLOW", reasonCode, policyVersion: POLICY_VERSION };
}

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode, policyVersion: POLICY_VERSION };
}

function decide(input: AuthorizationInput): Decision {
  const { subject, action, resource, context } = input;
  const m = context.membership;

  // Kiểm tra mọi điều kiện chặn bắt buộc trước khi cho phép.
  if (subject.status !== "active") return deny("ACCOUNT_INACTIVE");
  if (!m?.active || m.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (m.tenantId !== context.requestedTenantId) {
    return deny("MEMBERSHIP_TENANT_MISMATCH");
  }
  if (resource.tenantId !== context.requestedTenantId) {
    return deny("RESOURCE_TENANT_MISMATCH");
  }

  // Theo chính sách ví dụ: mọi thành viên hợp lệ được đọc trong tenant.
  if (action === "document.read") return allow("TENANT_READ");

  // Khóa là điều kiện chặn đối với cả sửa và xóa.
  if (resource.locked) return deny("DOCUMENT_LOCKED");

  if (action === "document.update") {
    if (m.role === "admin") return allow("ADMIN_UPDATE");
    if (m.role === "editor" && resource.ownerId === subject.id) {
      return allow("OWNER_EDITOR_UPDATE");
    }
    return deny("UPDATE_NOT_GRANTED");
  }

  if (action === "document.delete") {
    return m.role === "admin"
      ? allow("ADMIN_DELETE")
      : deny("DELETE_NOT_GRANTED");
  }

  // Phòng vệ cả khi runtime nhận một action ngoài tập đã khai báo.
  return deny("UNKNOWN_ACTION");
}
~~~

Đặc điểm quan trọng:

1. **Vai trò gắn với membership theo tenant**, không gắn cố định cho mọi hành động của tài khoản.
2. **Không có đường cấp quyền trước khi kiểm tra tenant**. Như vậy `admin` của tenant A không thể đi vòng qua điều kiện này.
3. **Chỉ có những trường hợp được liệt kê mới trả `ALLOW`**; mọi trường hợp còn lại từ chối.
4. **Reason code là chi tiết nội bộ**, có thể ghi audit nhưng cần chọn thông điệp an toàn khi trả cho người dùng.
5. Kiểu dữ liệu TypeScript giúp kiểm tra lúc biên dịch, nhưng **không xác thực dữ liệu runtime**. Dữ liệu vào phải được tải/kiểm chứng phía server; không ép một request body chưa xác thực thành `AuthorizationInput` rồi tin tưởng.

Hàm trên áp dụng cho chính sách mẫu. Hệ thống thực tế có thể bổ sung điều kiện dự án, chia sẻ riêng đối tượng, phân loại dữ liệu hoặc yêu cầu MFA cho thao tác nhạy cảm.

## 8. Dùng decision tại API: kiểm tra đúng chỗ và đúng thời điểm

Giả sử API nhận yêu cầu sửa tài liệu. Luồng xử lý cần:

1. Xác thực chủ thể từ session/token đã kiểm chứng.
2. Tải membership hiện hành của chủ thể theo tenant đang yêu cầu.
3. Tìm tài liệu trong phạm vi tenant đã xác minh, **không truy vấn rồi trả dữ liệu của tenant khác**.
4. Gọi PDP với dữ liệu do server cung cấp.
5. Chỉ thực hiện thay đổi sau khi nhận `ALLOW`, kèm điều kiện bảo vệ ở lúc ghi.

Ví dụ giả mã:

~~~ts
async function updateDocument(request: Request) {
  const subject = request.authenticatedSubject;
  if (!subject) return http(401);

  const { tenantId, documentId } = request.params;

  const membership = await membershipRepo.findForUser(
    subject.id,
    tenantId
  );

  // Cố định tenant tại thời điểm tải resource.
  const resource = await documentRepo.findByIdAndTenant(
    documentId,
    tenantId
  );

  if (!resource || !membership) {
    return http(404); // Theo chính sách không tiết lộ tài nguyên.
  }

  const decision = decide({
    subject,
    action: "document.update",
    resource,
    context: { requestedTenantId: tenantId, membership }
  });

  auditDecision(subject.id, resource.id, decision);

  if (decision.effect !== "ALLOW") {
    return http(403);
  }

  const newTitle = validateNewTitle(request.body.title);
  const changed = await documentRepo.updateTitleIfStillAuthorized({
    documentId,
    tenantId,
    actorId: subject.id,
    newTitle
  });

  return changed ? http(204) : http(409);
}
~~~

**Lưu ý:** `updateTitleIfStillAuthorized` chỉ là tên mô tả; implementation của repository phải kiểm tra lại **các điều kiện có thể thay đổi ngay trong giao dịch/lệnh ghi** (như tài liệu chưa khóa, owner, membership hiện hành, tenant, quyền role). Nếu kiểm tra lần đầu trả `ALLOW` nhưng sau đó tài liệu bị khóa hoặc quyền bị thu hồi trước lúc ghi, không được tiếp tục chỉ nhờ decision cũ. Đây là tình huống **TOCTOU — time of check to time of use**.

Để giảm rủi ro, có thể dùng transaction với khóa phù hợp, cập nhật có điều kiện `WHERE`, row-level security của DB hoặc cơ chế tương đương. Việc mã phản hồi cuối là `403`, `404`, `409` hay lỗi dịch vụ phụ thuộc hợp đồng API, nhưng **không được ghi hoặc trả dữ liệu trái phép**.

### Decision và HTTP status không phải một khái niệm

| Tình huống | Hướng xử lý HTTP thường gặp |
|---|---|
| Chưa xác thực hợp lệ | `401 Unauthorized` |
| Đã xác thực nhưng PDP từ chối | `403 Forbidden` |
| Đối tượng không tồn tại hoặc không muốn tiết lộ việc nó tồn tại | `404 Not Found` |
| Có quyền ở lúc kiểm tra nhưng điều kiện ghi thay đổi | Có thể `409 Conflict`, `403` hoặc kết quả khác theo hợp đồng |
| PDP không đánh giá được do hạ tầng lỗi | Lỗi dịch vụ phù hợp; **không cho phép do lỗi** |

Không suy luận rằng `DENY` bắt buộc phải ánh xạ thành `403` ở mọi endpoint. Các API cần cân bằng hợp đồng nghiệp vụ với nguyên tắc không làm lộ thông tin tài nguyên.

## 9. Decision có thể đi kèm nghĩa vụ (obligations)

Một số chính sách nâng cao cho phép một quyết định `ALLOW` đi kèm **yêu cầu bắt buộc để được thực thi** (*obligations*):

~~~json
{
  "effect": "ALLOW",
  "reasonCode": "AUDITOR_READ",
  "policyVersion": "documents.v4",
  "obligations": [
    { "type": "AUDIT_ACCESS" },
    { "type": "MASK_FIELDS", "fields": ["personalId"] }
  ]
}
~~~

Ví dụ một auditor được xem hồ sơ nhưng thông tin định danh cá nhân phải được che. Nếu PEP bỏ qua `MASK_FIELDS` và trả nguyên tài liệu, quyết định được thực thi **sai phạm vi** dù hiệu ứng hiển thị là `ALLOW`. Vì vậy, khi policy đặt obligation là điều kiện bắt buộc, PEP phải hoàn thành nó hoặc **không cấp dữ liệu**.

Cần phân biệt **obligation** với **advice**. Advice chỉ là gợi ý không bắt buộc (ví dụ hiển thị lời nhắc); obligation là yêu cầu phải thực hiện. Không dùng advice để biểu diễn một giới hạn bảo mật quan trọng.

## 10. Tính mới của decision: cache, thu hồi quyền và bất đồng bộ

Decision chỉ phản ánh thuộc tính và chính sách dùng tại thời điểm đánh giá. Sau thời điểm đó, quyền của người dùng có thể bị thu hồi, tài liệu được chuyển chủ sở hữu hoặc một policy mới có hiệu lực.

Nếu cần cache kết quả quyết định, phải cân nhắc:

- **Khóa cache có đủ chiều**: tối thiểu gồm subject, action, resource, tenant và những điều kiện có ảnh hưởng; không dùng khóa chỉ gồm `userId` và `role`.
- **Version và thời hạn hiệu lực**: thay đổi policy, membership hoặc trạng thái đối tượng có thể khiến decision cũ không còn đúng; cần vô hiệu hóa cache hoặc TTL phù hợp với rủi ro.
- **Yêu cầu nhạy cảm**: xóa, thay quyền, xuất dữ liệu và cập nhật trạng thái quan trọng thường cần tái kiểm tra sát lúc thực thi.
- **Dữ liệu phân quyền ở các hệ phân tán**: nếu PDP đọc replica/cached attributes, phải xác định mức độ chấp nhận độ trễ khi thu hồi quyền; không dựa vào tuyên bố “đã thu hồi” nếu nguồn quyết định vẫn nhìn thấy quyền cũ.
- **Job nền**: một decision tại thời điểm xếp hàng không mặc nhiên cấp quyền vô thời hạn. Tác vụ chạy muộn cần xác định rõ “chạy với quyền của ai”, tenant nào và khi nào phải tái kiểm tra.

Điểm chính: **decision không phải giấy phép vĩnh viễn**. Ghi audit và các thành phần thực thi cần chỉ rõ chính sách/thuộc tính nào đã được dùng trong phạm vi có thể truy vết.

## 11. Kiểm toán decision mà không làm lộ thông tin

Log có cấu trúc giúp phân tích sự cố “vì sao hành động này được cho phép/từ chối?” mà không phải sao chép thông tin bí mật. Các trường hữu ích gồm:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-92b8",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "d42",
  "effect": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "policyVersion": "documents.v1"
}
~~~

Lưu ý thực hành:

- Ghi lại **thay đổi quyền**, quyết định từ chối đáng chú ý và thao tác có độ nhạy cao; lượng log và mức chi tiết tùy yêu cầu vận hành.
- Tránh ghi token, cookie phiên, mật khẩu, payload tài liệu hay giá trị thuộc tính nhạy cảm.
- Đặt quyền truy cập, thời hạn lưu và giới hạn quan sát log; log có thể chứa định danh người dùng và tài nguyên.
- Nếu trả lời client, chỉ hiển thị thông tin phù hợp với quyền của người yêu cầu. `reasonCode` chi tiết nên nằm trong kênh nội bộ nếu có nguy cơ lộ thông tin.

Đối với chính sách thay đổi thường xuyên, ghi thêm `policyVersion` và mã đánh giá giúp nối quyết định với phiên bản quy tắc đã chạy. Định dạng log và mã lý do nên ổn định để hỗ trợ cảnh báo và điều tra.

## 12. Kiểm thử decision: đúng cả khi được phép và khi cố vượt quyền

Các bài kiểm thử cần tách hai tầng:

**Unit test cho PDP:** cung cấp đối tượng đầu vào cố định cho `decide()`, kiểm tra effect và reason. Loại kiểm thử này phát hiện thiếu quy tắc hoặc xung đột trong chính sách.

**Integration/API test cho PEP:** gửi request thực đến endpoint, xác minh server nạp đúng membership/resource, gọi PDP, không trả hoặc sửa dữ liệu khi `DENY`. Loại kiểm thử này phát hiện lỗi “có viết policy nhưng endpoint quên thực thi”.

| Kiểm thử | Decision mong đợi | Điều cần xác minh |
|---|---|---|
| Viewer đọc tài liệu tenant mình | `ALLOW` | Có dữ liệu đúng phạm vi |
| Viewer cố sửa tài liệu | `DENY` | Không có bản ghi nào đổi |
| Editor sửa tài liệu của mình chưa khóa | `ALLOW` | Chỉ thay trường được phép |
| Editor sửa tài liệu của người khác | `DENY` | Thay resource ID không vượt quyền |
| Admin tenant A truy cập ID tài liệu tenant B | `DENY` | Không lộ nội dung/sự tồn tại theo hợp đồng API |
| Tài khoản bị đình chỉ hoặc membership bị thu hồi | `DENY` | Token còn hợp lệ cũng không mở quyền |
| Tài liệu đang khóa | `DENY` cho sửa/xóa | Quy tắc khóa có ưu tiên bắt buộc |
| Client tự gửi `role=admin`, `ownerId` hoặc `tenantId` khác | `DENY` nếu quyền thật không đủ | Quyết định không tin field client tự khai |
| PDP lỗi hoặc thiếu dữ liệu bắt buộc | Không có `ALLOW` | API không tiếp tục do exception/fallback |
| Tài liệu khóa hoặc membership bị thu hồi ngay trước ghi | Không thực hiện ghi trái phép | Bảo vệ TOCTOU tại data layer |

Ví dụ kiểm thử unit đơn giản:

~~~ts
const result = decide({
  subject: { id: "u17", status: "active" },
  action: "document.update",
  resource: {
    id: "d42",
    tenantId: "t1",
    ownerId: "u17",
    locked: true
  },
  context: {
    requestedTenantId: "t1",
    membership: {
      userId: "u17",
      tenantId: "t1",
      role: "editor",
      active: true
    }
  }
});

expect(result.effect).toBe("DENY");
expect(result.reasonCode).toBe("DOCUMENT_LOCKED");
~~~

Chỉ có test unit `decide()` vẫn chưa chứng minh mọi endpoint được bảo vệ. Kiểm thử bảo mật quan trọng nhất là **tráo ID tài nguyên, tráo tenant, thử role thấp gọi API role cao, thay trạng thái giữa kiểm tra và ghi, và thử lỗi PDP**.

## 13. Bài tập: hãy tự ra decision

Theo chính sách của ví dụ trong bài, hãy quyết định `ALLOW` hay `DENY` và nêu quy tắc áp dụng:

1. `u17` là `editor` tenant `t1`, sở hữu tài liệu `d42` chưa khóa; muốn `document.update`.
2. `u17` vẫn là `editor` tại `t1`, sở hữu `d42` nhưng tài liệu đã khóa; muốn `document.update`.
3. `u18` là `admin` tại `t2` và biết ID `d42` thuộc `t1`; muốn `document.read`.
4. `u19` là `viewer` tại `t1`; gửi body có `role="admin"` rồi gọi `document.delete` đối với tài liệu chưa khóa.
5. `u20` từng là `admin` tại `t1` nhưng membership đã bị thu hồi; access token vẫn còn hạn.
6. PDP trả `INDETERMINATE` vì không lấy được trạng thái membership, còn client yêu cầu sửa tài liệu.
7. PDP từng trả `ALLOW` cho editor sửa tài liệu của mình; ngay trước khi DB ghi, tài liệu chuyển sang trạng thái khóa.

**Đáp án:**

1. **`ALLOW`**: đúng tenant, đúng vai trò và owner, tài liệu chưa khóa.
2. **`DENY`**: điều kiện khóa chặn cập nhật.
3. **`DENY`**: quyền ở `t2` không áp dụng sang `t1`.
4. **`DENY`**: role trong body không có giá trị cấp quyền; membership thực chỉ là viewer.
5. **`DENY`**: membership hiện hành không hợp lệ dù token xác thực còn hạn.
6. **Không cho phép truy cập**: không có quyết định `ALLOW` đáng tin cậy; PEP xử lý lỗi và chặn thao tác.
7. **Không ghi dữ liệu**: phải kiểm tra điều kiện còn đúng tại thời điểm ghi, chống TOCTOU.

### Câu hỏi tự kiểm tra

**Có thể dùng một decision cho tất cả tài liệu của cùng người dùng không?** Không thể suy ra như vậy. Quyền phụ thuộc hành động, resource, tenant và context; hai tài liệu khác owner hoặc trạng thái có thể nhận quyết định khác nhau.

**PDP trả `ALLOW` có nghĩa client tự động nhận toàn bộ tài liệu không?** Không. PEP chỉ được trả đúng dữ liệu và thực hiện đúng hành động được cho phép, kể cả nghĩa vụ che trường, audit hoặc giới hạn dữ liệu.

**Nếu không tìm thấy chính sách áp dụng, kết quả là gì?** Từ chối mặc định. Thiếu policy không phải quyền truy cập mặc định.

**Nếu phân quyền chỉ được kiểm tra ở frontend thì sao?** Người dùng có thể gọi trực tiếp API. PEP ở server vẫn phải thực thi decision.

**Điểm ghi nhớ:** Decision là **kết quả của một chính sách trên một yêu cầu cụ thể**, chứ không phải đặc quyền gắn vĩnh viễn với tài khoản. Hệ thống an toàn cần đầu vào đáng tin cậy, quy tắc kết hợp minh bạch, `ALLOW` tường minh, thực thi phía server, kiểm tra lại điều kiện khi cần và khả năng kiểm thử, truy vết từng quyết định.
