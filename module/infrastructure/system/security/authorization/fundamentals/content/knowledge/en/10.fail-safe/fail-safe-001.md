# Fail closed: từ chối an toàn khi không thể xác nhận quyền truy cập

## Mục tiêu học tập

Trong hệ thống phân quyền, một yêu cầu được xử lý an toàn khi hệ thống có thể chứng minh chủ thể **được phép** thực hiện hành động cụ thể trên tài nguyên cụ thể, trong ngữ cảnh đang xét. Nhưng điều gì xảy ra nếu dịch vụ đánh giá chính sách không phản hồi, thông tin vai trò chưa tải được, cấu hình bị lỗi hoặc kết quả quyết định không xác định?

**Fail closed** là nguyên tắc: **khi không thể xác lập một quyết định cho phép hợp lệ, hệ thống không được tự động mở quyền truy cập**. Đối với authorization, điều này có nghĩa điểm thực thi phải từ chối hoặc hoãn thao tác có bảo vệ khi không có căn cứ đáng tin cậy để cho phép, đồng thời trả lỗi phù hợp và ghi nhận tình trạng sự cố.

Bài học tập trung vào fail closed trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`: quyền truy cập được đánh giá theo **subject, action, resource, context**, thông qua RBAC/ABAC, giới hạn đối tượng và tenant, quản lý chính sách, thực thi ở server, kiểm toán và kiểm thử các tình huống bị lỗi.

Sau bài này, bạn có thể:

1. Phân biệt **fail closed**, **fail open**, **deny by default** và các quyết định authorization thông thường.
2. Xác định trạng thái lỗi của PDP/PIP/PAP, session, token, policy cache và nguồn dữ liệu ảnh hưởng thế nào tới quyền.
3. Thiết kế PEP chỉ cho qua khi nhận **Permit hợp lệ và đủ điều kiện**, xử lý đúng `Deny`, `NotApplicable`, `Indeterminate` và lỗi kỹ thuật.
4. Giữ nguyên ranh giới action, đối tượng và tenant ngay cả khi hệ thống xuống cấp hoặc vận hành bất đồng bộ.
5. Phân biệt phản hồi lỗi HTTP với quyết định bảo mật, đồng thời kiểm thử rằng truy cập bị từ chối **không gây tác dụng phụ**.

## 1. Vấn đề: không đánh giá được quyền có nên cho qua?

Giả sử giảng viên An đã đăng nhập vào tenant A và gửi yêu cầu cập nhật một bài nộp:

```http
PATCH /api/submissions/sub-42/grade
Content-Type: application/json

{"score": 8.5}
```

Theo chính sách, An chỉ được chấm bài thuộc khóa học An đang phụ trách, trong tenant có membership hợp lệ, ở trạng thái cho phép chấm. Server cần đánh giá:

```text
authorize(
  subject  = An (đã xác thực, thuộc tenant A),
  action   = submission:grade,
  resource = sub-42 (khóa học/course, tenant, status thực tế),
  context  = thời điểm, trạng thái phân công, chính sách đang có hiệu lực
)
-> Permit hoặc Deny
```

Nếu kết quả là `Permit` và điểm thực thi giữ đúng các ràng buộc khi ghi, yêu cầu có thể tiếp tục. Nếu `Deny`, phải dừng. Nhưng nếu database membership timeout và server **không biết** An có được giao chấm khóa học này hay không, cho cập nhật “để tránh ảnh hưởng người dùng” sẽ khiến một sự cố hạ tầng trở thành đường vượt quyền.

Hai cách xử lý:

| Chiến lược | Khi không thể xác minh membership | Hệ quả |
| --- | --- | --- |
| **Fail open** | Bỏ qua kiểm tra và cho phép chấm | Tăng tính sẵn sàng trong ngắn hạn nhưng có thể ghi điểm trái quyền |
| **Fail closed** | Không thực hiện chấm; phản hồi lỗi và theo dõi sự cố | Giảm rủi ro truy cập trái quyền; có thể làm gián đoạn chức năng hợp lệ |

**Fail closed không có nghĩa mọi yêu cầu đều bị từ chối mọi lúc.** Khi chính sách và dữ liệu đầy đủ, hệ thống vẫn cấp quyền cho các hành động hợp lệ. Nguyên tắc chỉ yêu cầu **sự cố xác minh quyền không tự biến thành quyền cho phép**.

## 2. Phân biệt fail closed với các nguyên tắc liên quan

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Fail closed** | Lỗi hoặc không thể chứng minh được quyền thì không cho thao tác có bảo vệ tiếp tục | PDP timeout, API không gửi lệnh cập nhật |
| **Fail open** | Khi lỗi kiểm tra, vẫn tiếp tục như đã được cho phép | `catch { return true; }` trong hàm authorization |
| **Deny by default** | Không có quy tắc cho phép áp dụng thì mặc định từ chối | Action mới chưa nằm trong policy, PDP không trả `Permit` |
| **Least privilege** | Chỉ cấp quyền cần thiết theo nhiệm vụ, tài nguyên, tenant và thời hạn | Trợ giảng chỉ có quyền chấm bài trong một khóa học |
| **Complete mediation** | Mỗi đường truy cập nhạy cảm phải đi qua kiểm tra có hiệu lực | REST, GraphQL, worker đều áp chính sách |
| **Defense in depth** | Nhiều lớp bảo vệ hỗ trợ nhau khi một lớp lỗi | Policy ở service kết hợp giới hạn tenant tại database |

**Deny by default** là quy tắc xử lý khi **không có cho phép hợp lệ trong chính sách**. **Fail closed** còn bao gồm việc hệ thống phản ứng an toàn khi **không đủ khả năng đánh giá hoặc thực thi quyết định**, chẳng hạn lỗi mạng, policy hỏng, thuộc tính thiếu, cache không hợp lệ.

Cả hai cùng hướng tới một điều: **chỉ cấp quyền dựa trên một căn cứ xác thực và đúng phạm vi**. Tuy vậy, lỗi kỹ thuật của PDP có thể được báo là lỗi dịch vụ thay vì nói người dùng hoàn toàn không có quyền.

## 3. Vai trò PEP, PDP, PAP và PIP khi có sự cố

Bốn thành phần trong kiến trúc phân quyền thường có trách nhiệm:

- **PEP — Policy Enforcement Point:** chặn hoặc cho thực hiện thao tác theo quyết định, tại API, service, worker, gateway hoặc cơ sở dữ liệu.
- **PDP — Policy Decision Point:** đánh giá chính sách với `subject, action, resource, context` để trả quyết định.
- **PAP — Policy Administration Point:** quản lý phiên bản, phê duyệt và phát hành chính sách.
- **PIP — Policy Information Point:** cung cấp thuộc tính role, tenant, owner, status, phân công và các dữ kiện cần để ra quyết định.

Luồng an toàn:

```mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B[Xác thực chủ thể hoặc xác định anonymous]
    B --> C[PEP chuẩn hóa action và tài nguyên]
    C --> D[Lấy thuộc tính đáng tin cậy từ PIP]
    D --> E[PDP đánh giá policy do PAP quản lý]
    E -->|Permit hợp lệ| F[PEP kiểm tra nghĩa vụ và phạm vi]
    F --> G[Thực hiện thao tác có guard]
    E -->|Deny| H[PEP từ chối]
    E -->|Không áp dụng hoặc không xác định| H
    D -->|Lỗi/thiếu dữ liệu thiết yếu| I[PEP không thực hiện thao tác]
    E -->|Timeout hoặc lỗi| I
    F -->|Không thực hiện được nghĩa vụ| I
    H --> J[Phản hồi an toàn, audit phù hợp]
    I --> J
    G --> K[Ghi kết quả thực thi, audit]
```

Một PEP **không nên hiểu** “PDP không trả Deny” là được phép. Nó phải nhận được một quyết định `Permit` hợp lệ, áp dụng đúng hành động, chủ thể, đối tượng, tenant, chính sách và những ràng buộc đi kèm.

### Nếu PDP trả nhiều trạng thái

Tùy policy engine, các quyết định có thể bao gồm:

| Kết quả | Ý nghĩa | Hành vi tại PEP |
| --- | --- | --- |
| `Permit` | Có chính sách hợp lệ cho phép hành động | Cho tiếp tục khi đã xác minh scope/obligations cần thiết |
| `Deny` | Chính sách xác định không được phép | Dừng thao tác |
| `NotApplicable` | Không có policy phù hợp với yêu cầu | Không tự mở quyền; xử lý bằng quy tắc kết hợp/mặc định |
| `Indeterminate` | Không thể đánh giá chắc chắn do lỗi hoặc thiếu dữ liệu | Không thực hiện thao tác khi chưa có Permit đáng tin |
| Không có phản hồi/timeout | Không nhận được quyết định hợp lệ | Từ chối thực thi, trả lỗi dịch vụ phù hợp |

Một policy engine có thể dùng thuật ngữ hoặc cách kết hợp khác. Hãy cấu hình **quy tắc kết hợp quyết định** và trạng thái cuối cùng ở biên PEP một cách tường minh. Với các action có bảo vệ, kết quả không xác định không được âm thầm chuyển thành `Permit`.

## 4. Những kiểu lỗi cần xử lý theo fail closed

Một chính sách authorization phụ thuộc vào nhiều thành phần. Dưới đây là các tình huống thực tế:

| Điểm lỗi | Điều gì không còn đáng tin? | Cách xử lý an toàn |
| --- | --- | --- |
| Credential hỏng, sai chữ ký hoặc hết hạn | Danh tính subject | Không xây principal có quyền; endpoint yêu cầu đăng nhập thường trả `401` |
| Membership/role từ PIP timeout | Quyền của chủ thể theo tenant | Không tự giả định role; dừng action cần membership |
| Không tải được resource | Owner, tenant, trạng thái đối tượng | Không cấp quyền dựa trên thuộc tính không rõ |
| Policy bundle chưa hợp lệ | Quy tắc áp dụng | Không dùng policy hỏng để trả Permit; dùng phiên bản dự phòng **chỉ khi được xác minh và được cho phép sử dụng** |
| PDP timeout hoặc trả định dạng sai | Quyết định authorization | Chặn thao tác; trả lỗi dịch vụ, theo dõi sự cố |
| Cache quyết định hết hạn | Hiệu lực grant hoặc policy hiện tại | Không coi `Permit` cũ là hợp lệ vô thời hạn |
| Không thể áp bộ lọc hoặc field mask | Phạm vi dữ liệu được phép đọc | Không trả dữ liệu thô chưa được lọc |
| Không thể kiểm tra guard khi ghi | Quyền ngay tại thời điểm thay đổi dữ liệu | Không commit cập nhật có thể vượt policy |
| Audit bắt buộc không thể được bảo đảm | Điều kiện kiểm toán của hành động nhạy cảm | Không thực hiện nếu policy yêu cầu audit như nghĩa vụ bắt buộc |
| Worker không xác minh được ủy nhiệm | Ai được phép thực hiện job và ở tenant nào | Hoãn/hủy job theo chính sách; không dùng service role làm đường vòng |

“Không còn đáng tin” **không đồng nghĩa dữ liệu đó chắc chắn sai**. Nhưng khi hệ thống không thể xác minh điều kiện mà chính sách yêu cầu, không có cơ sở an toàn để cho phép.

### Thiếu thuộc tính quan trọng khác với thuộc tính có giá trị false

Ví dụ `resource.ownerId = null` có thể là dữ liệu hợp lệ cho một loại tài nguyên không có chủ sở hữu; cũng có thể là lỗi nhập liệu. Cần xác định rõ schema và chính sách. Không nên dùng phép kiểm tra mơ hồ như `if (!ownerId) allow`. Nếu thuộc tính bắt buộc để xác định quyền bị thiếu, yêu cầu không được tự cho phép.

## 5. “Deny” về bảo mật không nhất thiết là HTTP 403

Fail closed nói về **không thực hiện truy cập trái quyền**, không buộc mọi lỗi đều trả một mã HTTP.

| Tình huống | Phản hồi tham khảo | Quy tắc cần giữ |
| --- | --- | --- |
| Chưa xác thực ở endpoint yêu cầu đăng nhập | `401 Unauthorized` | Không cho thao tác khi chưa xác định danh tính hợp lệ |
| Đã xác thực nhưng thiếu quyền | `403 Forbidden` | Không đọc/ghi dữ liệu trái quyền |
| Tài nguyên ngoài tenant hoặc cần che giấu | `404 Not Found` | Không tiết lộ sự tồn tại hoặc nội dung |
| PDP/PIP không khả dụng | `503 Service Unavailable` hoặc lỗi server phù hợp | Không tự động Allow |
| Cấu hình/policy nội bộ bị lỗi | `500`/`503` tùy hệ thống | Không bypass authorization |
| Tài nguyên hoặc role thay đổi trước khi ghi | `409 Conflict` hoặc phản hồi từ chối theo nguyên nhân | Không ghi trái chính sách |
| Request chưa hợp lệ | `400 Bad Request` | Không đánh giá dựa trên dữ liệu không hợp lệ |

Ví dụ dịch vụ quyền đang timeout: trả `403` có thể khiến người dùng tưởng rằng role bị gỡ vĩnh viễn. Trả `503` phù hợp hơn nếu đây là lỗi tạm thời. Dù chọn mã nào, **không được thực hiện thao tác trước khi trả lỗi**.

Với GET nhạy cảm, việc che giấu tài nguyên bằng `404` cần nhất quán về nội dung lỗi, header và tránh làm lộ dữ liệu qua side channel khi có thể.

## 6. Mô hình policy có action, đối tượng và tenant

Để triển khai fail closed đúng, chính sách cho phép phải cụ thể. Ví dụ hệ thống khóa học quy định:

- Mọi người, kể cả anonymous, có thể đọc tài liệu **đã xuất bản và công khai** của tenant đang phục vụ.
- Thành viên tenant có role `viewer` hoặc `editor` được đọc tài liệu nội bộ của đúng tenant nếu policy cho phép.
- `editor` chỉ được sửa bản nháp do mình sở hữu trong đúng tenant.
- Các hành động khác hoặc thiếu dữ liệu bắt buộc đều bị từ chối.

Ví dụ các quyết định:

| Subject | Action | Resource | Kết quả |
| --- | --- | --- | --- |
| Anonymous | `document:read` | Published/public trong tenant website | `Permit` theo quy tắc công khai |
| Anonymous | `document:update` | Bất kỳ | `Deny` |
| Editor tenant A | `document:update` | Draft A, đúng owner | `Permit` |
| Editor tenant A | `document:update` | Draft A, owner khác | `Deny` |
| Editor tenant A | `document:update` | Draft tenant B | `Deny` |
| Editor tenant A, không tải được membership | `document:update` | Draft A | Không cho cập nhật vì chưa xác minh quyền |
| Viewer tenant A | `document:read` | Nội bộ tenant A | Có thể `Permit` theo policy |
| Viewer tenant A | `document:read` | Nội bộ tenant B | `Deny` |

**Một tài nguyên công khai không phải ngoại lệ “bỏ qua mọi kiểm tra”.** Đó là một quyết định `Permit` tường minh cho hành động và điều kiện công khai. Nếu không thể xác minh trạng thái `public/published` do lỗi PIP, hệ thống không nên giả định mọi tài liệu đều công khai.

### RBAC và ABAC đều phải fail closed

Với **RBAC**, không tìm thấy role tương ứng không đồng nghĩa có role mặc định mạnh hơn. Với **ABAC**, thuộc tính owner, tenant, status, MFA, thời hạn và ngữ cảnh phải có giá trị tin cậy. Nếu một thuộc tính thiết yếu chưa thể tải, policy cần từ chối an toàn thay vì bỏ qua điều kiện đó.

Quyền cấp đối tượng (ACL/owner/sharing) có thể có nhiều nguồn. Cần bảo đảm không tìm được ACL **không bị hiểu nhầm** là ACL “cho mọi người”, và kết quả cache của tài liệu khác không được áp nhầm theo ID.

## 7. Ví dụ TypeScript: PEP không cho phép khi PDP lỗi

Đoạn mã dưới đây tách **đánh giá quyền** khỏi **thực thi**. Ví dụ dùng một policy engine trừu tượng để thể hiện trường hợp PDP có kết quả không xác định hoặc phát sinh lỗi.

### 7.1. Mô tả kiểu dữ liệu và hợp đồng quyết định

```ts
type Subject =
  | { kind: "anonymous" }
  | {
      kind: "authenticated";
      userId: string;
      tenantId: string;             // Do backend xác minh membership.
      roles: ReadonlySet<"viewer" | "editor">;
    };

type Action = "document:read" | "document:update";

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  visibility: "public" | "tenant";
  version: number;
};

type AuthzRequest = {
  subject: Subject;
  action: Action;
  resource: Document;
  requestedTenantId: string;        // Context tenant đã xác minh.
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny" }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate" };

// PDP minh họa cho chính sách trong bài.
function evaluatePolicy(req: AuthzRequest): Decision {
  const { subject, action, resource, requestedTenantId } = req;

  if (resource.tenantId !== requestedTenantId) {
    return { effect: "Deny" };
  }

  if (
    action === "document:read" &&
    resource.visibility === "public" &&
    resource.status === "published"
  ) {
    return { effect: "Permit" };
  }

  if (subject.kind === "anonymous") return { effect: "Deny" };
  if (subject.tenantId !== resource.tenantId) {
    return { effect: "Deny" };
  }

  if (action === "document:read") {
    const roleAllowsRead =
      subject.roles.has("viewer") || subject.roles.has("editor");
    return {
      effect: roleAllowsRead && resource.visibility === "tenant"
        ? "Permit" : "Deny",
    };
  }

  if (action === "document:update") {
    const allowed =
      subject.roles.has("editor") &&
      subject.userId === resource.ownerId &&
      resource.status === "draft";
    return { effect: allowed ? "Permit" : "Deny" };
  }

  return { effect: "NotApplicable" };
}
```

Trong đoạn mã minh họa, `Document`, membership và các thuộc tính là **dữ liệu đã được kiểm tra**. Nếu service thực tế không tải được owner, tenant hoặc status, tầng chuẩn bị yêu cầu không được dựng một đối tượng giả với các giá trị mặc định có thể dẫn tới `Permit`.

Lưu ý về code: kiểu `Action` giới hạn các action hợp lệ ở mức TypeScript; ở biên HTTP vẫn phải validate action và dữ liệu đầu vào trong runtime, vì request mạng không tuân theo kiểu tĩnh.

### 7.2. Kiểm tra kết quả an toàn tại PEP

```ts
type EvaluationResult =
  | { kind: "valid"; decision: Decision }
  | { kind: "unavailable" };

async function evaluateSafely(
  request: AuthzRequest,
): Promise<EvaluationResult> {
  try {
    // Giả định có thể thay bằng policyClient.evaluate(request).
    const decision = await policyClient.evaluate(request);

    // Không tin một phản hồi thiếu effect hoặc định dạng lạ.
    if (!decision || !["Permit", "Deny", "NotApplicable", "Indeterminate"]
      .includes(decision.effect)) {
      return { kind: "unavailable" };
    }

    return { kind: "valid", decision };
  } catch {
    // Timeout, lỗi mạng, lỗi policy engine, v.v.
    return { kind: "unavailable" };
  }
}

async function updateDocument(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedOrAnonymousSubject;
  const tenantId = req.trustedTenantContext.tenantId;
  const document = await documentRepository.findInTenant(
    req.params.documentId,
    tenantId,
  );

  // Lỗi load tài nguyên phải xử lý ở data-access boundary:
  // không biến lỗi database thành "document mặc định".
  if (!document) return res.sendStatus(404);

  const evaluation = await evaluateSafely({
    subject,
    action: "document:update",      // Server quyết định action.
    resource: document,
    requestedTenantId: tenantId,
  });

  if (evaluation.kind === "unavailable") {
    await recordAuthzFailureSafely(req, "PDP_UNAVAILABLE");
    return res.sendStatus(503);      // Không ghi dữ liệu.
  }

  if (evaluation.decision.effect !== "Permit") {
    await recordAuthzDenialSafely(req, evaluation.decision.effect);
    return res.sendStatus(403);      // Không ghi dữ liệu.
  }

  const patch = validateEditableFields(req.body);

  // Repository PHẢI kiểm tra lại role/tenant/owner/status/version
  // trong transaction hoặc cơ chế ghi có guard đáng tin cậy.
  const outcome = await documentRepository.updateWithGuards({
    actor: subject,
    tenantId,
    documentId: document.id,
    expectedVersion: document.version,
    action: "document:update",
    patch,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await recordAuthzAppliedSafely(req, "document:update", document.id);
  return res.sendStatus(204);
}
```

Các hàm `policyClient.evaluate`, `recordAuthzFailureSafely`, `documentRepository.updateWithGuards`, kiểu request/response là **giao diện minh họa**. Trong triển khai thật, lỗi database, validate, logging và response cũng phải được xử lý có chủ đích. Hàm `updateWithGuards` chỉ an toàn khi thực sự áp các điều kiện nghiệp vụ tại điểm ghi.

Với policy engine từ xa, ngoài cấu trúc `effect` còn cần đảm bảo quyết định phản hồi **đúng yêu cầu và nguồn tin cậy** (subject/action/resource/tenant, policy version, tính toàn vẹn đường truyền). Một `Permit` cho tài liệu tenant A không được tái sử dụng cho tài liệu tenant B.

### 7.3. Mẫu code nguy hiểm thường gặp

```ts
// Sai: PDP lỗi lại trở thành được phép.
const allowed = await authorize(request).catch(() => true);
if (allowed) await documentRepository.update(...);

// Sai: chỉ từ chối chính xác Deny; lỗi hoặc undefined thành Permit.
if (decision?.effect !== "Deny") {
  await documentRepository.update(...);
}

// Sai: khai báo một role mặc định mạnh khi thiếu dữ liệu.
const role = databaseRole ?? "tenant_admin";

// Sai: không có ACL thì coi tài nguyên công khai.
const canRead = acl ? checkAcl(acl, subject) : true;
```

Tư duy an toàn là: **chỉ tiếp tục khi nhận một `Permit` hợp lệ với đúng phạm vi**, và khi các điều kiện bắt buộc để thực thi đã được đảm bảo. Mỗi nơi có thể gây thay đổi dữ liệu hoặc tiết lộ thông tin cần có rào chắn này.

## 8. Fail closed ngay tại thao tác ghi: tránh TOCTOU

Ngay cả một kết quả `Permit` hợp lệ cũng chỉ phản ánh trạng thái tại thời điểm đánh giá. Giả sử:

```text
t0: Editor An sở hữu doc-42, doc-42 ở trạng thái draft.
t1: PDP trả Permit cho document:update.
t2: Admin thu hồi role editor hoặc người khác xuất bản doc-42.
t3: API ban đầu thực hiện UPDATE dựa vào quyết định cũ.
```

Nếu không có guard, thay đổi tại `t2` không được áp dụng và dữ liệu bị sửa ngoài quyền. Đây là vấn đề **time-of-check/time-of-use**.

Một phần guard trong SQL:

```sql
UPDATE documents
SET title = :title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'draft'
  AND version = :expected_version;
```

Câu SQL này **chưa đủ** để kiểm tra role và owner. Hệ thống phải kết hợp điều kiện owner/membership hoặc kiểm tra trong cùng transaction với cách khóa/kiểm soát phiên bản phù hợp. Nếu không thể xác minh các điều kiện tại thời điểm ghi, không commit thay đổi.

Nếu chính sách yêu cầu thu hồi quyền có hiệu lực ngay, thiết kế phải làm rõ cách đồng bộ giữa cập nhật role/grant và thao tác ghi đang chạy. Chỉ thêm một lời gọi PDP trước transaction không tự giải quyết điều kiện cạnh tranh.

### Giới hạn trường được thay đổi

Fail closed cũng áp dụng khi không thể thực thi **phạm vi cho phép**. `document:update` có thể chỉ cho sửa `title` và `description`. Nếu payload chứa `ownerId`, `tenantId`, `role` hoặc `status` mà không có action riêng, server phải loại bỏ có chủ đích hoặc từ chối theo hợp đồng API. Không dùng một hàm cập nhật tùy ý làm mất nghĩa của quyền vừa đánh giá.

## 9. Fail closed cho danh sách, bộ lọc dữ liệu và xuất báo cáo

Một PDP có thể cho phép `document:list`, nhưng không có nghĩa được trả toàn bộ database. PEP cần áp bộ lọc tenant, object và field trước khi trả dữ liệu.

Ví dụ thành viên tenant A được liệt kê tài liệu công khai trong tenant và tài liệu chính mình sở hữu:

```sql
SELECT id, title, status
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND (
    visibility = 'tenant_public'
    OR owner_id = :authenticated_user_id
  )
ORDER BY id
LIMIT :page_size;
```

Nếu dịch vụ tạo bộ lọc quyền không phản hồi, điều an toàn là **không chạy `SELECT * FROM documents` để trả đủ kết quả**. Tương tự, nếu hệ thống không áp được whitelist trường thì không nên trả object đầy đủ chứa ghi chú riêng tư, email hoặc dữ liệu mật.

Đối với kết quả tổng hợp (dashboard/report), việc thiếu bộ lọc tenant có thể làm lộ dữ liệu qua tổng số, phân trang, biểu đồ hoặc file CSV. Một quyết định `Permit` ở cấp chức năng không được phép biến thành quyền truy cập mọi bản ghi.

### Quyết định có obligations hoặc scope

Một số policy engine trả kèm điều kiện:

```json
{
  "effect": "Permit",
  "resourceScope": { "tenantId": "tenant-A" },
  "allowedFields": ["id", "title"],
  "obligations": ["audit_sensitive_read"]
}
```

Đây là cấu trúc minh họa, không phải schema chung của mọi engine. Nếu PEP **không hiểu hoặc không thể áp** một nghĩa vụ bắt buộc, không nên bỏ qua nghĩa vụ rồi tiếp tục. Trong một số thiết kế, việc không ghi được audit cho thao tác nhạy cảm là lý do dừng thao tác; có thể sử dụng transactional outbox hoặc luồng audit đáng tin cậy để cân bằng an toàn và tính sẵn sàng.

## 10. Caching, fallback và tính sẵn sàng

Fail closed có thể gây gián đoạn khi PDP/PIP không khả dụng. Điều đó không có nghĩa hệ thống bắt buộc gọi PDP từ xa cho mọi request hoặc phải chịu độ trễ vô hạn. Có thể thiết kế để vừa an toàn vừa giảm rủi ro vận hành:

### 10.1. Cache quyết định chỉ khi còn hiệu lực

Quyết định `Permit` được cache cần gắn với:

- Subject và membership/role có ảnh hưởng.
- Action, resource ID/loại resource, tenant và context.
- Phiên bản policy và các thuộc tính liên quan.
- Thời hạn ngắn phù hợp và cơ chế thu hồi/invalidation khi quyền, owner hoặc trạng thái đổi.

Nếu cache đã hết hạn hoặc thiếu phần quan trọng của khóa, **không tự dùng `Permit` cũ** khi PDP đang lỗi. Một cache quá rộng hoặc không quản lý thu hồi có thể trở thành cửa sau truy cập.

### 10.2. Dùng policy dự phòng hợp lệ khác với bỏ qua policy

Một hệ thống có thể triển khai **bản chính sách đã xác minh và được phê duyệt trước** để duy trì dịch vụ khi kho chính sách từ xa tạm mất kết nối. Khi đó quyết định vẫn được đánh giá theo một policy có hiệu lực đã xác định, có phiên bản và ràng buộc phù hợp; nó không phải mặc định Allow.

Cần xác định rõ thời gian hiệu lực của fallback, cách thu hồi chính sách nguy hiểm và hành vi nếu policy dự phòng không còn đáp ứng yêu cầu hiện tại. Không nên dùng mã “nếu chưa tải được policy thì cho tất cả admin action đi qua”.

### 10.3. Giới hạn thời gian và cơ chế phục hồi

Các kỹ thuật như timeout có hạn, circuit breaker, kiểm tra sức khỏe PDP, triển khai nhiều bản sao, xác minh policy trước phát hành và theo dõi độ trễ quyết định giúp tránh hệ thống bị treo. Khi không có quyết định đáng tin, đường thực thi vẫn phải dừng an toàn.

### 10.4. Sự cố hạ tầng không được tạo “đường admin khẩn cấp” tùy tiện

Một hệ thống có thể cần cơ chế **break-glass** trong tình huống khẩn cấp. Đây phải là **quy trình cấp quyền đặc biệt được thiết kế trước**: có người chịu trách nhiệm, xác thực mạnh, phạm vi hẹp, thời hạn, lý do và audit độc lập. Break-glass hợp lệ không tương đương “PDP hỏng thì tắt authorization”.

Những hệ thống có yêu cầu tính sẵn sàng đặc biệt cần phân tích rủi ro và chính sách rõ ràng cho mỗi chức năng. Nguyên tắc fail closed nói về không cấp quyền ngoài căn cứ hợp lệ; không cấm thiết kế đường phục hồi được phân quyền chặt chẽ.

## 11. Anonymous subject và dữ liệu công khai khi xảy ra lỗi

Một website có thể cho anonymous xem khóa học đã xuất bản và công khai. Nếu endpoint chứa nội dung công khai thật sự, việc cho anonymous truy cập dựa trên **chính sách công khai được đánh giá thành công** là bình thường.

Ví dụ:

```text
Permit anonymous course:read nếu:
  course.status == published
  AND course.visibility == public
  AND course.tenantId == requestedTenantId
```

Nhưng nếu PIP không trả được `visibility`, server không nên mặc định `public`. Nếu không biết trạng thái `published`, không nên trả bản nháp. Nếu thiếu ranh giới tenant, không nên truy vấn “mọi khóa học công khai” khi nghiệp vụ chỉ cho xem của tenant đang phục vụ.

Tương tự, **không có credential** trên endpoint hỗ trợ anonymous khác với **credential được gửi nhưng không hợp lệ**. Với credential sai/hết hạn, server cần xử lý xác thực đúng quy tắc, thường là `401`. Không tự tạo authenticated principal, và không tự hạ token hỏng thành anonymous trong các luồng mà cách hạ cấp có thể làm lộ dữ liệu hoặc che giấu lỗi.

## 12. Job nền, message queue và service account

Một PEP trên API chưa đủ nếu thao tác có thể tiếp tục ở worker bất đồng bộ.

Ví dụ analyst tenant A yêu cầu xuất báo cáo. API xác minh `report:export` rồi enqueue job. Sau đó quyền của analyst bị thu hồi; worker chạy sau 10 phút với service account có quyền đọc mọi tenant.

Hệ thống cần một trong các mô hình an toàn, tùy yêu cầu:

1. **Đánh giá lại tại worker:** xác minh actor, action, tenant, dataset và hiệu lực grant khi bắt đầu hoặc khi xử lý bước nhạy cảm.
2. **Ủy nhiệm giới hạn có thời hạn:** truyền chứng cứ ủy quyền được bảo vệ tính toàn vẹn, scope và TTL rõ; worker chỉ thực hiện trong phạm vi đó.
3. **Hủy/thu hồi job:** khi cần ngăn thao tác sau thời điểm thu hồi, dừng job chưa chạy hoặc tước quyền nhận kết quả theo chính sách.
4. **Giữ giới hạn dữ liệu:** mọi query vẫn lọc tenant, đối tượng, hàng/cột, dù service account có quyền hạ tầng rộng.
5. **Bảo vệ file đầu ra:** khi tải file đã sinh, kiểm tra action `report:download`, owner/tenant/capability và TTL phù hợp.

Không tin payload:

```json
{
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "report:export",
  "isAuthorized": true
}
```

Trường `isAuthorized` không chứng minh quyết định còn đúng hoặc message không bị thay đổi. Worker phải xác minh nguồn ủy nhiệm và trạng thái quyền theo mô hình được chọn. Nếu không, service account có quyền lớn có thể bị lợi dụng theo kiểu **confused deputy**.

Với message không xác minh được, fail closed có thể là không thực hiện và gửi sang hàng lỗi/hàng điều tra, không phải âm thầm loại bỏ mọi dấu vết. Cần ghi nhận lý do để vận hành xử lý mà không mở quyền.

## 13. Chính sách, audit và giám sát lỗi fail closed

Một hệ thống an toàn cần biết vì sao yêu cầu bị chặn và có thể giải thích được cho đội vận hành, nhưng không làm rò rỉ thông tin nhạy cảm tới người gọi.

Ví dụ audit:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "authorizationOutcome": "unavailable",
  "reasonCode": "PDP_TIMEOUT",
  "executionOutcome": "not_executed",
  "policyVersion": "v12",
  "traceId": "req-abc123"
}
```

Đây là dữ liệu minh họa. Nên phân biệt **quyết định authorization**, **lỗi kỹ thuật** và **kết quả thực thi**. Một trường `authorizationOutcome=unavailable` mô tả hệ thống chưa đánh giá được quyền; không nên ghi sai thành “người dùng không có role”.

Tùy rủi ro và thiết kế, cần theo dõi:

- Tỉ lệ và độ trễ của `Permit`, `Deny`, `NotApplicable` và `Indeterminate`.
- Timeout/lỗi kết nối PDP và lỗi đọc thuộc tính từ PIP.
- Request nhạy cảm được chặn do policy/thuộc tính thiếu.
- Phát hiện bản policy hỏng, sai version hoặc lỗi cập nhật policy.
- Cache quyết định hết hạn, lỗi invalidation và thời gian thu hồi quyền có hiệu lực.
- Các hành động tác động dữ liệu vẫn xảy ra sau `Deny`/lỗi authorization, nếu kiểm thử hoặc giám sát phát hiện.
- Tỉ lệ job bị từ chối/hủy vì ủy nhiệm không hợp lệ.

Các hệ thống nhạy cảm có thể yêu cầu audit bắt buộc phải được ghi đáng tin cậy trước khi cho thao tác đặc quyền. Nếu audit là nghĩa vụ của policy, việc lỗi audit cần được xử lý bằng cơ chế ghi bền vững hoặc từ chối, không chỉ log cảnh báo rồi bỏ qua.

**Hạn chế thông tin trên phản hồi gửi client:** không trả stack trace, role nội bộ, nội dung policy, ID tài nguyên của tenant khác hoặc credential. Hệ thống có thể trả mã lỗi chung và trace ID để đội vận hành tra cứu audit chi tiết.

## 14. Kiểm thử fail closed bằng sự cố có chủ đích

Fail closed cần được kiểm chứng ở **điểm thực thi**. Một unit test chỉ khẳng định PDP trả `Indeterminate` là chưa đủ nếu API bỏ qua kết quả và vẫn ghi dữ liệu.

### 14.1. Ma trận kiểm thử

| Tình huống | Quyết định/tình trạng | Điều phải kiểm tra |
| --- | --- | --- |
| Editor hợp lệ sửa bản nháp của mình | `Permit` | Cập nhật được đúng trường được phép |
| Editor sửa tài liệu khác tenant | `Deny` | Không thay đổi tài liệu ngoài tenant |
| Viewer yêu cầu cập nhật | `Deny` | Không ghi dữ liệu, không phát event |
| Action chưa có policy | `NotApplicable` | Không tự động Allow |
| PIP mất kết nối, không tải được role | Thiếu thuộc tính thiết yếu | Không cấp quyền từ role mặc định |
| PDP timeout hoặc 500 | Không có quyết định hợp lệ | Không thực thi, phản hồi lỗi dịch vụ phù hợp |
| PDP trả JSON sai schema | Kết quả không tin cậy | Không coi `undefined` là Permit |
| Cache Permit đã hết hạn | Quyết định không còn hợp lệ | Không dùng Permit cũ để bypass PDP |
| Role bị thu hồi trước khi ghi | Trạng thái quyền đổi | Transaction/guard không commit trái quyền |
| Resource chuyển từ draft sang published | Trạng thái resource đổi | Chặn cập nhật sau khi đổi |
| Không áp được filter tenant cho list | Nghĩa vụ/bộ lọc thất bại | Không trả toàn bộ dữ liệu |
| Anonymous đọc tài liệu công khai | `Permit` rõ ràng | Chỉ trả thông tin công khai đã xác minh |
| Anonymous, không tải được visibility | Thiếu thông tin công khai | Không tự coi tài liệu là public |
| Worker nhận job thiếu chứng cứ ủy nhiệm | Scope không đáng tin | Không đọc/xuất dữ liệu bằng service account rộng |

### 14.2. Unit test cho logic quyết định

Kiểm tra các bộ `subject–action–resource–context` khi đủ dữ liệu và khi thiếu thuộc tính quan trọng. Nếu kết quả PDP chứa nhiều trạng thái, viết test khẳng định **chỉ `Permit` hợp lệ** mới được chuyển sang bước thực thi. Test thêm policy không áp dụng và fallback/priority rules.

Ví dụ pseudocode:

```text
expect(canPass({effect: "Permit"})).toBe(true)
expect(canPass({effect: "Deny"})).toBe(false)
expect(canPass({effect: "NotApplicable"})).toBe(false)
expect(canPass({effect: "Indeterminate"})).toBe(false)
expect(canPass(undefined)).toBe(false)
```

Trong hệ thống có obligations, `canPass(Permit)` còn phụ thuộc việc xác minh scope và có thể thực thi nghĩa vụ bắt buộc, nên không nên dùng hàm boolean đơn giản cho mọi trường hợp phức tạp.

### 14.3. Integration test và fault injection cho PEP

Gửi request thật qua API và lần lượt giả lập PDP timeout, PIP trả lỗi, database chậm, thiếu policy hoặc cache đã hết hạn. Với mỗi ca:

- Xác nhận API phản hồi theo hợp đồng lỗi.
- **Đọc lại database:** không có bản ghi bị cập nhật/xóa ngoài quyền.
- Kiểm tra **không có job, email, event, file hoặc side effect** trái phép đã được tạo.
- Kiểm tra không có dữ liệu riêng tư hoặc tenant khác trong phản hồi.
- Kiểm tra audit/tracing có thể phân biệt lỗi kỹ thuật và `Deny` nghiệp vụ.

Ví dụ đặc tả:

```text
Given: An là editor tenant A, doc-42 là bản nháp của An
And:   PDP tạm thời không phản hồi
When:  An PATCH /api/documents/doc-42
Then:  API trả lỗi dịch vụ phù hợp (ví dụ 503)
And:   doc-42 không thay đổi
And:   không phát event DocumentUpdated

Given: An đã mất role editor nhưng cache còn Permit cũ
When:  An gọi API update sau thời điểm thu hồi đã cam kết
Then:  PEP không sử dụng quyền đã hết hiệu lực
And:   dữ liệu vẫn giữ nguyên

Given: Viewer tenant A được gọi document:list
And:   bộ lọc tenant không thể được tạo
When:  Viewer gọi API danh sách
Then:  API không trả danh sách toàn hệ thống
And:   log cho biết lỗi enforcement mà không lộ thông tin nội bộ

Given: Job export thuộc tenant A thiếu ủy nhiệm hợp lệ
When:  Worker nhận job
Then:  không chạy truy vấn dữ liệu nhạy cảm bằng service account
And:   trạng thái job thể hiện bị chặn/đưa điều tra phù hợp
```

### 14.4. Kiểm thử hoạt động khi lỗi kéo dài

Ngoài kiểm thử một request, cần kiểm tra **sự cố kéo dài**: PDP ngắt kết nối lâu, nhiều instance dùng cache khác thời hạn, retry tự động, worker backlog tăng, policy bản cũ còn nằm ở một vùng triển khai và quyền vừa bị thu hồi.

Mục tiêu là bảo đảm hệ thống **không tự hạ mức bảo vệ để hồi phục thông lượng**. Đồng thời đo tác động đến tính sẵn sàng và chuẩn bị cảnh báo, thời hạn timeout, luồng xử lý thủ công, khả năng rollback policy hợp lệ và kế hoạch khôi phục.

## 15. Bài tập thực hành

Một nền tảng đào tạo có ba tenant A, B và C. Người dùng Mai là `editor` của A, `viewer` của B, không có membership của C. Một API hỗ trợ:

- `document:read` đối với tài liệu công khai hoặc nội bộ được phép.
- `document:update` đối với bản nháp do owner phù hợp.
- `report:export` tạo job báo cáo theo tenant.
- `report:download` tải file đã sinh ra, có kiểm tra owner và tenant.

Hãy làm bốn việc:

1. Viết **policy theo subject–action–resource–context** cho từng action, ghi rõ điều kiện RBAC, ABAC và phạm vi tenant/object.
2. Phân biệt trường hợp **thật sự không có quyền** và **không xác minh được quyền**: Mai sửa tài liệu B; PIP của A timeout; token của Mai hết hạn; tài liệu A không tải được status; PDP trả `NotApplicable`.
3. Chọn PEP tại HTTP API, service, worker xuất báo cáo, database và download gateway. Xác định guard khi ghi và cách từ chối khi không áp được bộ lọc dữ liệu.
4. Viết ít nhất tám test, gồm PDP timeout, schema quyết định sai, cache stale, đổi tenant ID, tài liệu chuyển draft→published, anonymous không tải được visibility, worker bị thu hồi quyền và job có `isAuthorized=true` giả.

Một bài làm đạt yêu cầu khi chứng minh **mọi đường thực thi** đều chỉ tiếp tục sau khi có quyết định hợp lệ và bảo toàn phạm vi dữ liệu, chứ không chỉ trả một mã lỗi đúng.

## Ghi nhớ

**Fail closed trong authorization nghĩa là không thể xác minh quyền thì không cấp quyền và không thực hiện thao tác có bảo vệ.** Hệ thống chỉ cho qua khi có một `Permit` hợp lệ, đúng subject, action, resource và context; đồng thời PEP có thể áp tất cả giới hạn tenant, đối tượng, trường dữ liệu và nghĩa vụ bắt buộc. Lỗi xác thực, PIP/PDP, policy, token, cache, transaction hay worker không được biến thành đường tắt cho phép. Thiết kế tốt kết hợp **deny by default**, **least privilege**, **complete mediation**, kiểm toán rõ nguyên nhân và kiểm thử sự cố trên API thực tế để bảo đảm quyết định an toàn vẫn được thực thi khi hệ thống gặp lỗi.
