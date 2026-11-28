# Fail safely khi exception trong Authorization

## 1. Vì sao một exception có thể trở thành lỗ hổng phân quyền?

Trong hệ thống phân quyền (**authorization**), **fail safely khi exception** nghĩa là khi lỗi xảy ra trong quá trình xác thực, thu thập thuộc tính, đánh giá chính sách hoặc chuẩn bị thực thi thao tác, ứng dụng phải chuyển sang một trạng thái **không tạo ra quyền truy cập ngoài ý muốn và không để lại tác động trái phép**.

Ví dụ, người dùng An gọi API xuất báo cáo mật. Policy yêu cầu An là `admin` đang hoạt động trong tenant của báo cáo và đã xác minh MFA. Nếu dịch vụ membership bị timeout, server **chưa có bằng chứng** An được phép xuất. Server không được bỏ qua kiểm tra quyền để “giữ API hoạt động”, cũng không được trả dữ liệu chỉ vì hàm kiểm tra ném exception.

```ts
// PHẢN VÍ DỤ — tuyệt đối không dùng trong luồng bảo vệ dữ liệu.
async function canExportReport(request: unknown): Promise<boolean> {
  try {
    return await authorizationService.isAllowed(request);
  } catch {
    return true; // Lỗi kiểm tra quyền biến thành cấp quyền!
  }
}
```

Với **SECURITY_AUTHORIZATION_FUNDAMENTALS**, đây là một nguyên tắc xuyên suốt phân quyền theo **subject – action – resource – context**, RBAC, ABAC, quyền theo đối tượng và tenant, enforcement ở server, quản lý policy, kiểm toán và kiểm thử các lỗ hổng truy cập.

**Nguyên tắc cốt lõi:** chỉ thực thi action được bảo vệ khi có **quyết định `PERMIT` cuối cùng, hợp lệ, đúng phạm vi** và các điều kiện thực thi vẫn còn hiệu lực. Exception hoặc dữ liệu không đủ tin cậy không bao giờ tự tạo ra `PERMIT`.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích “fail safely” trong một luồng authorization và phân biệt nó với việc chỉ trả lỗi HTTP.
2. Phân biệt `DENY` có căn cứ, `NOT_APPLICABLE`, `INDETERMINATE` và exception kỹ thuật.
3. Thiết kế đường xử lý exception tại PIP, PDP và PEP sao cho không có thao tác trái phép.
4. Xử lý cập nhật dữ liệu, job nền và export để lỗi giữa chừng không tạo **partial side effects** không mong muốn.
5. Kiểm thử lỗi timeout, kết quả sai kiểu, mất kết nối, cache cũ và race condition bằng cách xác minh cả quyết định lẫn trạng thái dữ liệu.

## 2. Fail safely không chỉ là “bắt mọi exception và trả 403”

Trong authorization, các kết quả sau có ý nghĩa khác nhau:

| Trạng thái | Đã biết điều gì? | PEP phải làm gì? | Ví dụ |
| --- | --- | --- | --- |
| `PERMIT` | Có căn cứ chính sách cho phép yêu cầu | Có thể thực thi sau khi hoàn tất các kiểm tra bắt buộc | Editor sửa tài liệu nháp thuộc đúng tenant |
| `DENY` | Đã đánh giá được và có căn cứ từ chối | Không thực thi | Người dùng `viewer` yêu cầu xóa |
| `NOT_APPLICABLE` | Một rule/policy không áp dụng | Xét các policy khác; không tự cho phép | Policy dành cho `report:read` nhận `report:delete` |
| `INDETERMINATE` | Không thể đánh giá vì lỗi/thiếu dữ kiện bắt buộc | Không thực thi; ghi nhận lỗi đánh giá | Không truy xuất được trạng thái MFA |
| **Exception kỹ thuật** | Một thành phần bị lỗi khi xử lý | Không thực thi nếu chưa có `PERMIT` đáng tin cậy; chuyển lỗi phù hợp | Timeout, lỗi DB, evaluator ném exception |

`INDETERMINATE` là **kết quả đánh giá policy** trong những engine có mô hình quyết định nhiều trạng thái; còn exception là **cơ chế báo lỗi trong code**. Adapter có thể chuyển exception từ PIP/PDP thành trạng thái đánh giá `INDETERMINATE`, nhưng không phải hệ thống nào cũng dùng mô hình này.

Nếu tra cứu membership **thành công và không có bản ghi**, đây là thông tin có thể dẫn tới `DENY`. Nếu tra cứu membership **bị timeout**, hệ thống không biết membership có tồn tại không: cần xử lý như lỗi đánh giá, không giả làm kết quả “không có membership”.

Hai khái niệm liên quan cũng cần phân biệt:

- **Default deny:** không tìm thấy căn cứ cấp quyền thì không được phép; không có quyền nào được cho ngầm.
- **Fail-closed/fail-safe:** lỗi trong quá trình xác định quyền hoặc thực thi không được dẫn đến hành động trái phép. Với API trả dữ liệu, fail-safe thường đồng nghĩa **không trả dữ liệu bảo vệ**; với thao tác ghi còn phải bảo đảm không ghi nhầm/ghi dở.

**Không nên đồng nhất mọi exception với HTTP `403`:** người dùng có thể thực sự có quyền nhưng PIP đang lỗi. Server vẫn phải chặn action, đồng thời phân biệt lỗi vận hành (`500`/`503` tùy nguyên nhân và hợp đồng API) với quyết định thiếu quyền (`403`, đôi khi `404` để tránh lộ đối tượng). Điều quan trọng là **trạng thái dữ liệu và quyền truy cập được bảo vệ**, không chỉ là mã phản hồi.

## 3. Exception có thể phát sinh ở những đâu?

Mô hình trách nhiệm:

| Thành phần | Nhiệm vụ | Exception điển hình | Hành vi an toàn |
| --- | --- | --- | --- |
| **PEP** – Policy Enforcement Point | Bắt buộc kiểm tra quyền trước khi cho thao tác | Middleware lỗi, request context sai, lời gọi PDP thất bại | Không gọi nghiệp vụ được bảo vệ khi thiếu `PERMIT` |
| **PDP** – Policy Decision Point | Tính quyết định từ policy và thuộc tính | Evaluator throw, policy sai cú pháp, timeout | Báo lỗi đánh giá, không giả `PERMIT` |
| **PIP** – Policy Information Point | Lấy role, membership, ACL, thuộc tính resource, MFA | Lỗi DB, mạng, dữ liệu sai schema | Không thay kết quả lỗi bằng thuộc tính “thuận lợi” cho cấp quyền |
| **PAP** – Policy Administration Point | Quản trị/phát hành policy | Policy không tải được, version hoặc digest không đúng | Không kích hoạt policy không hợp lệ; PDP/PEP có cơ chế xử lý được định nghĩa |
| **Service/DB** | Thực thi thao tác đã được phép | Ghi một phần, conflict, mất kết nối sau commit | Duy trì toàn vẹn giao dịch và xác định kết quả thao tác |

### Luồng xử lý

```mermaid
flowchart TD
    A["Request đến PEP"] --> B["Xác thực phiên / tenant"]
    B --> C{"Xác thực thành công?"}
    C -->|Không| X["Dừng; không thực thi"]
    C -->|Có| D["Tải membership, resource, context"]
    D --> E{"Dữ liệu tin cậy và đầy đủ?"}
    E -->|Không / lỗi| Y["Lỗi đánh giá; không thực thi"]
    E -->|Có| F["PDP đánh giá policy"]
    F --> G{"Decision cuối là PERMIT hợp lệ?"}
    G -->|Không / exception| Z["Dừng; ghi DENY hoặc lỗi đúng bản chất"]
    G -->|Có| H["Kiểm tra điều kiện thực thi còn hiệu lực"]
    H --> I{"Điều kiện ghi / quyền còn đúng?"}
    I -->|Không| W["Không ghi; conflict hoặc từ chối phù hợp"]
    I -->|Có| J["Thực thi trong ranh giới dữ liệu an toàn"]
    X --> L["Audit / metric phù hợp"]
    Y --> L
    Z --> L
    W --> L
    J --> L
```

Thứ tự có thể được tối ưu: một số rào chắn như tenant có thể kiểm tra ngay tại truy vấn; PIP cũng có thể được gọi từ PDP. **Không có nhánh “không chắc chắn” nào được phép rẽ sang thực thi action.**

## 4. Những nguyên nhân cần xử lý khác nhau

| Tình huống | Bản chất | Xử lý đề xuất |
| --- | --- | --- |
| Token không hợp lệ/hết hạn | Authentication thất bại | Chặn sớm; không gọi action; thường trả `401` |
| Membership được truy vấn thành công nhưng không tồn tại | Thiếu quyền xác định | Quyết định `DENY`; có thể trả `403` hoặc `404` theo API |
| Membership service timeout | Không xác định được entitlement | Không thực thi; lỗi đánh giá, metric và cảnh báo |
| `resource.tenantId` trả kiểu dữ liệu bất thường | Thuộc tính không đáng tin | Không cấp quyền; báo lỗi schema/validation |
| Không có rule cho action mới | Không có căn cứ cấp quyền | Default deny; phải bổ sung policy trước khi hỗ trợ action |
| PDP ném exception | Không xác định được quyết định | Không thực thi; log mã lỗi; không tự dùng `true` |
| Quyết định `PERMIT` nhưng thiếu nghĩa vụ bắt buộc | Chưa đủ điều kiện thực thi | Không thực thi cho tới khi nghĩa vụ được đáp ứng |
| Resource đổi trạng thái sau kiểm tra quyền | Quyết định có thể lỗi thời | Kiểm tra precondition lúc ghi; transaction/version/lock phù hợp |
| Ghi DB thất bại trong transaction | Lỗi thực thi sau authorization | Rollback theo cơ chế DB; không công bố thành công |
| Client timeout sau khi server đã commit | Kết quả phía client chưa rõ | Không khẳng định đã rollback; kiểm tra trạng thái/idempotency trước khi retry |

Điểm cuối cùng rất quan trọng: **không phải mọi exception đều xảy ra trước side effect**. Nếu tiền đã chuyển, báo cáo đã xuất hoặc dữ liệu đã ghi, việc trả `500` không làm các tác động đó biến mất. Hệ thống phải thiết kế giao dịch, cơ chế xác nhận và khôi phục phù hợp với từng nghiệp vụ.

## 5. Thiết kế hợp đồng lỗi rõ ràng giữa PIP, PDP và PEP

Nếu mọi thành phần chỉ trả boolean, việc phân biệt lý do rất khó:

```ts
const allowed: boolean = await canAccess(...);
```

Với tác vụ phức tạp, một kiểu quyết định rõ ràng giúp tránh dùng nhầm kết quả:

```ts
type Decision =
  | { effect: "PERMIT"; policyVersion: string; reasonCode: string }
  | { effect: "DENY"; policyVersion: string; reasonCode: string }
  | { effect: "NOT_APPLICABLE"; policyVersion: string; reasonCode: string }
  | { effect: "INDETERMINATE"; policyVersion?: string; reasonCode: string };

function enforce(decision: Decision): void {
  if (decision.effect === "PERMIT") return;

  if (decision.effect === "INDETERMINATE") {
    throw new AuthorizationUnavailableError();
  }
  // NOT_APPLICABLE không phải PERMIT.
  throw new ForbiddenError();
}
```

Đây chỉ là hàm enforcement cho **quyết định cuối**, không phải quy tắc phối hợp các policy: một rule trả `NOT_APPLICABLE` có thể khiến engine xét rule khác. Cần hoàn thành phối hợp trước khi gọi `enforce`.

Hợp đồng của PIP cũng cần phân biệt **không tìm thấy** và **không tải được**:

```ts
type LookupResult<T> =
  | { kind: "found"; value: T }
  | { kind: "absent" }
  | { kind: "unavailable"; reasonCode: string };

// "absent" nghĩa là truy vấn thành công và không có dữ liệu.
// "unavailable" nghĩa là không thể trả lời đáng tin cậy.
```

Khi đọc từ API hoặc database, phải kiểm tra schema/kiểu dữ liệu ở runtime. TypeScript chỉ kiểm tra tại lúc biên dịch; một response JSON mang `active: "true"` hoặc `mfaVerified: "true"` không tự trở thành boolean đáng tin cậy.

**Đừng biến exception thành dữ liệu mặc định theo hướng nới quyền**, ví dụ `tenantId = activeTenantId` khi PIP không trả tenant, `mfaVerified=true` nếu lỗi MFA hoặc `role="admin"` khi session thiếu role.

## 6. Ví dụ TypeScript: fail safely tại API sửa tài liệu

Xét ứng dụng tài liệu đa tenant có policy:

1. Chủ thể có membership còn hiệu lực trong tenant hiện hành.
2. Resource thật thuộc tenant hiện hành và đang `draft`.
3. `admin` trong tenant được sửa `title`; `editor` chỉ sửa `title` của tài liệu do mình sở hữu.
4. Mọi action/trường khác phải dùng endpoint và policy khác; thao tác này **chỉ sửa `title`**.
5. Lỗi khi tải membership, resource hoặc đánh giá policy **không được dẫn tới ghi**.

### 6.1. Hàm policy thuần

```ts
type Role = "viewer" | "editor" | "admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "deleted";
  version: number;
};

type AuthzInput = {
  subjectId: string;
  activeTenantId: string;
  membership: Membership | null;
  document: Document | null;
};

type AccessDecision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizeTitleUpdate(input: AuthzInput): AccessDecision {
  const deny = (reasonCode: string): AccessDecision =>
    ({ effect: "DENY", reasonCode });
  const { subjectId, activeTenantId, membership, document } = input;

  if (!membership || membership.active !== true) {
    return deny("membership-not-active");
  }
  if (
    membership.role !== "viewer" &&
    membership.role !== "editor" &&
    membership.role !== "admin"
  ) return deny("invalid-role");

  if (!document || document.status !== "draft") {
    return deny("resource-not-editable");
  }
  if (
    membership.tenantId !== activeTenantId ||
    document.tenantId !== activeTenantId
  ) return deny("tenant-mismatch");

  if (
    membership.role === "admin" ||
    (membership.role === "editor" && document.ownerId === subjectId)
  ) return { effect: "PERMIT", reasonCode: "title-update-allowed" };

  return deny("insufficient-permission");
}
```

Hàm này giả định dữ liệu đã **được tải thành công, kiểm tra kiểu và phân loại lỗi nguồn dữ liệu trước khi gọi**. `membership=null` trong ví dụ nghĩa là đã tra cứu thành công nhưng không có membership; nếu hệ thống không thể tra cứu, phải báo lỗi riêng. Thuộc tính tài nguyên thiếu hoặc không hợp lệ cũng phải được adapter phát hiện, không để giá trị bất thường rơi nhầm vào nhánh `PERMIT`.

### 6.2. API handler: exception từ nguồn quyền không tạo PERMIT

Các hàm dưới đây là **giao diện minh họa**, không phải API có sẵn của một framework:

```ts
async function changeDocumentTitle(request: Request, documentId: string) {
  const session = await requireValidSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);
  const { title } = parseTitleOnlyPayload(await request.json());

  let membership: Membership | null;
  let document: Document | null;
  let decision: AccessDecision;

  try {
    // Các hàm load tự kiểm tra schema dữ liệu từ nguồn tin cậy.
    // Không có dữ liệu -> null; lỗi DB/PIP -> throw.
    [membership, document] = await Promise.all([
      loadCurrentMembership(session.userId, activeTenantId),
      findDocumentByIdAndTenant(documentId, activeTenantId),
    ]);

    decision = authorizeTitleUpdate({
      subjectId: session.userId,
      activeTenantId,
      membership,
      document,
    });
  } catch (error) {
    await recordOperationalFailureSafely({
      event: "authorization.evaluation_failed",
      subjectId: session.userId,
      action: "document:update-title",
      tenantId: activeTenantId,
      resourceId: documentId,
    });
    throw new AuthorizationUnavailableError();
  }

  await recordAuthorizationDecisionSafely({
    subjectId: session.userId,
    action: "document:update-title",
    tenantId: activeTenantId,
    resourceId: documentId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
  });

  if (decision.effect !== "PERMIT" || !document) {
    throw new ForbiddenError();
  }

  // Hàm ghi phải bảo vệ tenant, trạng thái, version và quyền tại lúc UPDATE.
  const saved = await updateTitleWithAuthorizationPreconditions({
    subjectId: session.userId,
    tenantId: activeTenantId,
    documentId: document.id,
    expectedVersion: document.version,
    title,
  });

  if (!saved) throw new ConflictError("Update preconditions changed");
  return toAuthorizedDocumentView(saved);
}
```

Hàm `parseTitleOnlyPayload` phải từ chối các trường như `tenantId`, `ownerId`, `role`, `classification`, `status`, đồng thời kiểm tra kiểu và giới hạn của `title`. Điều này ngăn **mass assignment**: việc người dùng được sửa tiêu đề không cho phép họ đổi owner hoặc tự chuyển tài liệu sang tenant khác.

`recordOperationalFailureSafely` và `recordAuthorizationDecisionSafely` có trách nhiệm **không tạo quyền nếu việc ghi log thất bại**. Với audit không bắt buộc trước thao tác, có thể ghi nhận lỗi log qua kênh giám sát riêng mà không làm thay đổi quyết định. Nếu quy định nghiệp vụ yêu cầu **audit bền vững là điều kiện trước khi cho ghi**, phải thiết kế bước ghi audit/outbox cùng giao dịch; không “bỏ qua audit để cho thao tác chạy” khi hệ thống log lỗi. Chọn một hợp đồng rõ ràng thay vì để exception từ logging vô tình thay đổi luồng.

Từ chối quyền và lỗi thực thi nên dùng lớp exception phân loại riêng; middleware trả phản hồi công khai cần **không làm lộ nội dung membership, policy, resource hoặc stack trace**.

## 7. Đã PERMIT nhưng lỗi xảy ra trong lúc ghi: tránh tác động một phần

Authorization đúng tại lúc kiểm tra chưa bảo đảm hành động được ghi đúng. Sau khi PDP trả `PERMIT`, tài liệu có thể đã chuyển từ `draft` sang `published`, owner thay đổi, membership bị thu hồi hoặc version tăng. Nếu ghi chỉ theo `id`, server có thể sửa đối tượng không còn thuộc quyền.

Mẫu SQL minh họa dưới đây kiểm tra **tenant, status, version và membership/owner hiện tại tại lúc cập nhật** (cú pháp theo phong cách PostgreSQL):

```sql
-- :subject_id và :verified_tenant_id do server xác minh.
-- :title đã được validation và là trường duy nhất được phép sửa.
UPDATE documents AS d
SET title = :title,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :subject_id
      AND m.tenant_id = :verified_tenant_id
      AND m.active = TRUE
      AND (
        m.role = 'admin'
        OR (m.role = 'editor' AND d.owner_id = :subject_id)
      )
  )
RETURNING d.id, d.tenant_id, d.version;
```

Nếu câu lệnh không cập nhật hàng nào, cần **không công bố thành công**. Có thể trả `409` cho version/trạng thái thay đổi, hoặc `403`/`404` nếu mất quyền; muốn xác định nguyên nhân phải tra cứu bổ sung theo quy tắc không tiết lộ thông tin. Điều kiện trong truy vấn **không thay thế hoàn toàn policy** đối với hệ thống có ACL, context hoặc rào chắn phức tạp; phải giữ nhất quán giữa evaluator và điều kiện ghi.

### Ba dạng lỗi cần phân biệt

| Lỗi khi thực thi | Điều đã xảy ra | Cách xử lý |
| --- | --- | --- |
| Validation thất bại trước ghi | Chưa có side effect | Trả lỗi đầu vào phù hợp, không thực thi |
| `UPDATE` không match precondition | Không có hàng được cập nhật bởi câu lệnh đó | Xử lý conflict/từ chối; không báo thành công |
| Mất kết nối sau khi DB **có thể** đã commit | Client không biết kết quả cuối | Kiểm tra trạng thái, idempotency key hoặc giao thức xác nhận; không giả định rollback |

Khi một action gồm **nhiều bước ghi**, transaction có thể bảo đảm tính nguyên tử trong phạm vi cùng database. Nếu phải gọi hệ thống ngoài (gửi email, tạo signed URL, phát sự kiện, chuyển tiền), transaction DB **không tự rollback** được tác động ngoài đó. Cần thiết kế outbox, idempotency, saga hoặc hành động bù theo đúng nghiệp vụ.

**An toàn khi exception** có hai chiều: không cấp quyền trái phép **và** không tạo tác động nghiệp vụ thiếu kiểm soát. Việc trả một lỗi HTTP “đẹp” nhưng đã gửi file mật hoặc thay đổi quyền thành công trước đó vẫn là thiết kế không an toàn.

## 8. Hàng đợi, background job, export và webhook

Một yêu cầu có thể được cho phép tại thời điểm **xếp hàng** nhưng được thực thi sau vài phút, lúc role, tenant hoặc resource đã thay đổi.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as API / PEP
    participant Queue as Hàng đợi
    participant Worker as Job worker / PEP
    participant PDP as PDP / PIP
    participant Store as Dữ liệu
    User->>API: Yêu cầu export report R8
    API->>PDP: Kiểm tra quyền tạo job
    PDP-->>API: PERMIT
    API->>Queue: Job lưu user, tenant, action, resource
    Queue->>Worker: Nhận job
    Worker->>PDP: Tái xác minh quyền và trạng thái hiện tại
    alt PERMIT cuối hợp lệ
        Worker->>Store: Đọc dữ liệu đúng tenant
        Worker-->>User: Công bố kết quả theo cơ chế an toàn
    else DENY / INDETERMINATE / exception
        Worker->>Worker: Không tạo/công bố export
    end
```

Quy trình trên giả định nghiệp vụ yêu cầu **quyền còn hiệu lực lúc thực thi**, không chỉ lúc tạo job. Nếu dùng quyền đại diện/ủy nhiệm có hạn (*delegated capability*), phải xác định rõ scope, thời hạn, cách thu hồi và bảo vệ token đại diện.

Các kiểm soát cần thiết:

- **Job payload không tự cấp quyền:** `isAdmin=true`, `tenantId` hoặc `policyDecision=PERMIT` trong message không được coi là nguồn tin cậy, trừ khi là một capability có chữ ký/phạm vi/thời hạn được thiết kế rõ.
- **Không tái sử dụng nhầm context:** dùng định danh tenant và subject đã được xác minh, không mặc định dùng quyền cao của service account để bỏ qua kiểm tra người khởi tạo.
- **Retry không mở quyền:** exception khiến job retry chỉ khi thích hợp; mỗi lần cần bảo đảm những điều kiện cấp quyền còn hiệu lực.
- **Export là tài nguyên riêng:** link tải, file tạm, object storage và dữ liệu đã tạo cũng cần kiểm soát quyền, TTL và xóa dọn phù hợp khi thất bại.
- **Batch phải kiểm tra từng item:** một resource được phép không làm mọi phần tử trong danh sách được phép.

Với webhook hoặc import từ hệ thống khác, xác minh nguồn gọi/credential **không thay thế** việc kiểm tra action và phạm vi dữ liệu mà nguồn đó được ủy quyền thao tác.

## 9. Fallback, cache, retry và circuit breaker

Khả năng sẵn sàng rất quan trọng, nhưng không được cải thiện bằng cách tự cấp quyền.

| Biện pháp | Hữu ích khi | Giới hạn bảo mật |
| --- | --- | --- |
| **Retry giới hạn** | Lỗi mạng thoáng qua khi đọc PIP/PDP | Không retry vô hạn; không retry thao tác ghi không idempotent khi kết quả commit chưa rõ |
| **Timeout** | Tránh request treo quá lâu | Hết timeout không biến thành `PERMIT`; phải hủy hoặc kiểm soát công việc còn chạy |
| **Circuit breaker** | Ngăn gọi liên tiếp tới dependency đang lỗi | Trạng thái circuit mở phải chặn action không có quyết định hợp lệ |
| **Cache policy** | PDP cần chạy khi PAP tạm không sẵn sàng | Chỉ dùng bản policy đã xác minh, đúng version/scope và quy tắc thời gian sống |
| **Cache decision** | Tăng tốc yêu cầu tương tự | Khóa cache phải phân biệt subject, action, resource, tenant, context và thời hạn; bảo đảm thu hồi quyền |
| **Read-only degradation** | Duy trì phần chức năng không nhạy cảm | Chỉ khả thi nếu mỗi thao tác đọc vẫn có chính sách và dữ kiện tin cậy; không tự bỏ authorization |

**Cache một `PERMIT` cũ không phải mặc định an toàn khi PDP lỗi.** Quyền có thể đã bị thu hồi, tài nguyên đã chuyển tenant hoặc trạng thái MFA thay đổi. Nếu tổ chức cho phép chế độ sử dụng quyết định cũ trong một số tình huống, phải xác định trước mức rủi ro, giới hạn thời gian, đối tượng, action và cơ chế thu hồi; không áp dụng mặc định cho dữ liệu nhạy cảm.

Trong multi-tenant SaaS, không được để **cache key thiếu tenant** khiến `PERMIT` của tenant `T1` được dùng khi truy cập resource của `T2`.

## 10. Error handling, thông báo và audit an toàn

**Không lộ dữ liệu qua thông báo lỗi.** Một response như “Tài liệu D42 thuộc tenant B và bạn chỉ thuộc tenant A” có thể tiết lộ thông tin không cần thiết. Thông điệp công khai nên ngắn gọn; log nội bộ có thể giữ mã nguyên nhân và thông tin truy vết theo quy định.

| Hoàn cảnh | Phản hồi thường dùng | Điều kiện |
| --- | --- | --- |
| Session/token chưa hợp lệ | `401 Unauthorized` | Không tiếp tục lấy dữ liệu bảo vệ |
| Xác định được chủ thể thiếu quyền | `403 Forbidden` | Không làm lộ chi tiết policy nhạy cảm |
| Tài nguyên không tồn tại hoặc cần che giấu sự tồn tại | `404 Not Found` | API dùng nhất quán cho đối tượng không được nhìn thấy |
| Không thể đánh giá do lỗi tạm thời | `503 Service Unavailable` | Có thể dùng mã khác tùy API; không thực thi |
| Lỗi server/cấu hình không dự kiến | `500 Internal Server Error` | Lỗi được ghi nhận và che stack trace |
| Điều kiện ghi thay đổi | `409 Conflict` | Chưa có ghi của câu lệnh cập nhật có điều kiện |

Một bản ghi kiểm toán nội bộ có thể như sau:

```json
{
  "event": "authorization.evaluation_failed",
  "subjectId": "u17",
  "tenantId": "T1",
  "resourceType": "document",
  "resourceId": "D42",
  "action": "document:update-title",
  "effect": "INDETERMINATE",
  "reasonCode": "membership-provider-timeout",
  "policyVersion": "document-update-v3",
  "requestId": "req-1842"
}
```

Không ghi access token, mật khẩu, nội dung tài liệu, thuộc tính nhạy cảm hoặc stack trace chưa lọc vào log hiển thị rộng rãi. Phân quyền đọc log phù hợp; với multi-tenant cần tránh rò rỉ log giữa tenant.

### Khi chính hệ thống audit gặp exception

Nếu audit chỉ là kênh giám sát **best-effort** cho thao tác đọc thông thường, ghi log thất bại có thể được chuyển sang cảnh báo vận hành riêng; điều này **không** thay đổi quyết định `DENY` thành `PERMIT`.

Nếu một nghiệp vụ nhạy cảm yêu cầu **ghi nhận audit chắc chắn trước khi thực thi**, audit trở thành *precondition*: không hoàn tất bước bắt buộc thì không được tiến hành. Với thao tác ghi, có thể sử dụng **transactional outbox** hoặc ghi audit trong cùng transaction để tránh “đã thay đổi dữ liệu nhưng không có dấu vết”.

Không nên dùng `finally` để gọi một hàm log có thể ném exception rồi vô tình che mất lý do gốc hoặc khiến kết quả sau commit không xác định. Lỗi audit và kết quả side effect phải được phân loại riêng.

## 11. Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm? | Cách làm an toàn |
| --- | --- | --- |
| `catch { return true; }` | Biến lỗi kiểm tra quyền thành truy cập | Chỉ cấp quyền khi có `PERMIT` cuối hợp lệ |
| `catch { return cachedPermit; }` không ràng buộc | Cho phép dùng quyền stale hoặc sai tenant | Chính sách cache, TTL và invalidation được review |
| `Promise.race([check, timeout]).catch(() => allow())` | Timeout trở thành bypass | Timeout phải chặn; xử lý tác vụ có thể vẫn đang chạy |
| Lỗi PIP bị biến thành membership “active” giả | Tạo dữ kiện quyền không tồn tại | Phân biệt `absent` và `unavailable` |
| Chỉ kiểm tra role chung, bỏ qua resource | BOLA/IDOR và truy cập chéo tenant | Kiểm tra ID, quan hệ, trạng thái và tenant thật |
| Bắt toàn bộ exception rồi trả `403` | Che lỗi vận hành, giảm khả năng điều tra | Phân loại lỗi, chặn thao tác và ghi nhận đúng nguyên nhân |
| Kiểm tra quyền ở frontend | API trực tiếp có thể bypass | PEP ở server và mọi đường đọc/ghi |
| Kiểm tra quyền rồi ghi chỉ theo ID | TOCTOU, race, resource đổi scope | Ràng buộc lúc ghi, version/transaction |
| Thực hiện side effect trước khi đánh giá quyền | Dù trả lỗi vẫn đã phát dữ liệu hoặc thay đổi trạng thái | Kiểm tra quyền trước; tách prepare/commit |
| Retry POST/ghi không idempotent vô điều kiện | Lặp thao tác khi lần đầu đã commit | Idempotency, transaction ID, xác nhận kết quả |
| Không kiểm tra quyền lúc worker thực thi | Quyền bị thu hồi sau khi enqueue vẫn được dùng | Reauthorize hoặc capability có scope rõ ràng |

**Một exception không phải một chính sách.** Không thể bảo đảm an toàn chỉ bằng thêm một `try/catch` tổng quát; phải có cấu trúc kiểm tra quyền, nguồn dữ liệu tin cậy và kiểm soát side effect nhất quán.

## 12. Kiểm thử bằng fault injection

Các ca kiểm thử phải xác nhận cả **response**, **quyết định phân quyền**, **side effect** và **audit**. Chỉ test rằng API trả `403`/`503` là chưa đủ nếu tài liệu vẫn bị sửa.

| Kịch bản | Kết quả phân quyền / thực thi mong đợi | Kiểm tra bổ sung |
| --- | --- | --- |
| Editor hợp lệ sửa nháp cùng tenant | `PERMIT` và update thành công | Chỉ `title` thay đổi, version tăng đúng |
| Viewer thử sửa nháp | `DENY` | Không có bản ghi bị thay đổi |
| Admin tenant `T1` sửa tài liệu `T2` | Không thực thi | Không lộ dữ liệu của `T2` |
| Membership truy vấn thành công nhưng không có | `DENY` | Không nhầm với timeout |
| Membership service timeout | Lỗi đánh giá, không update | Audit ghi nhận provider timeout |
| PIP trả role không hợp lệ | Không `PERMIT` | Schema validation ngăn dữ liệu sai |
| PDP ném exception | Không update | Không có nhánh fallback `true` |
| Policy version không tải được | Không thực thi theo cơ chế an toàn đã thiết kế | Không sử dụng bản draft hoặc version sai |
| `INDETERMINATE` | PEP không thực thi | Error response không chứa thông tin nhạy cảm |
| Payload thêm `ownerId` hoặc `tenantId` | Validation từ chối | Không có mass assignment |
| Resource chuyển sang `published` sau authorization | UPDATE không khớp | Không ghi tài liệu khóa |
| Membership bị thu hồi giữa check và ghi | Lúc ghi không còn đủ điều kiện | Không update nếu nghiệp vụ yêu cầu hiệu lực ngay |
| Mất kết nối trước commit | Không xác nhận thành công | Xác minh rollback nếu transaction chưa commit |
| Mất kết nối sau commit | Kết quả có thể chưa rõ | Kiểm tra trạng thái/idempotency trước khi retry |
| Audit bắt buộc không ghi được | Không thực hiện thao tác cần audit bắt buộc | Không có thay đổi không kiểm toán |
| Audit best-effort bị lỗi | Quyết định authorization không bị đảo nghĩa | Có cảnh báo vận hành riêng |
| Job export mất quyền trước khi chạy | Không xuất nội dung | Tài nguyên xuất tạm không bị công bố |
| Batch có một resource khác tenant | Không tác động resource bị cấm | Theo hợp đồng atomic hoặc partial đã định nghĩa |

### Bất biến cần chứng minh

```text
Với mọi request:
  nếu chưa có quyết định PERMIT cuối cùng, đáng tin cậy,
  thì không có thao tác bảo vệ nào được phép thực thi.

Với mọi exception xảy ra trước commit:
  thao tác không được để lại thay đổi trái phép.

Với mọi subject chỉ có membership ở T1:
  exception hoặc fallback không được tạo quyền trên resource của T2.
```

Với thao tác đa dịch vụ, bất biến “không side effect” cần được định nghĩa theo **ranh giới giao dịch và khả năng bù**; không thể hứa rollback một email, file đã phát tán hoặc giao dịch ngoài hệ thống chỉ bằng bắt exception.

Nên dùng unit test cho evaluator, integration test ở API/DB, test ngắt mạng hoặc fake PIP/PDP trả dữ liệu lỗi, thử tải file và job nền; đồng thời kiểm tra telemetry đủ để phân biệt lỗi vận hành với hành vi thiếu quyền.

## 13. Bài tập vận dụng: phê duyệt hóa đơn

Một hệ thống có hai tenant `A` và `B`. Action `invoice:approve` được phép khi:

1. Người duyệt có membership `active` tại tenant hiện hành, vai trò `finance_approver`.
2. Hóa đơn thực sự thuộc tenant đó, trạng thái `pending`.
3. `invoice.amount <= membership.approvalLimit`.
4. Phiên MFA đã được xác minh.
5. Lệnh phê duyệt chỉ có hiệu lực một lần; phải ngăn phê duyệt trùng khi người dùng retry.

Hãy thiết kế:

1. Policy với các kết quả cho phép, từ chối và lỗi đánh giá; phân biệt membership **không có** với PIP **timeout**.
2. Vị trí PEP, PDP, PIP; nơi phải dùng `tenantId`, `invoice.status`, `version` đáng tin cậy.
3. Luồng xử lý khi PDP trả `PERMIT` nhưng hóa đơn được người khác phê duyệt ngay trước lúc ghi.
4. Cách xử lý khi database commit thành công nhưng kết nối bị ngắt trước lúc API phản hồi; thiết kế idempotency key và cách tra cứu kết quả.
5. Cách kiểm soát audit khi phê duyệt hóa đơn bắt buộc có dấu vết không thể bỏ qua.
6. Ít nhất tám ca kiểm thử gồm lỗi PIP, lỗi MFA, `approvalLimit` sai kiểu, tài nguyên tenant B, retry trùng và job nền xử lý trễ.

**Gợi ý đối chiếu:** lỗi PIP/PDP khiến không có `PERMIT` đáng tin cậy, vì thế không phê duyệt; `approvalLimit` được tra cứu thành công nhưng nhỏ hơn số tiền là căn cứ `DENY`; hóa đơn đổi khỏi `pending` phải làm lệnh cập nhật có điều kiện không còn khớp; khi kết quả commit chưa rõ, không retry một thao tác không idempotent bằng cách giả định lần trước đã thất bại.

## 14. Ghi nhớ

**Fail safely khi exception** trong authorization có nghĩa là **không biến lỗi thành quyền truy cập và không để lỗi khiến thao tác bảo vệ diễn ra ngoài kiểm soát**. Muốn làm được điều đó, hệ thống phải phân biệt `DENY` với lỗi đánh giá, bảo vệ tại PEP ở server, kiểm tra subject/action/resource/context và tenant từ nguồn tin cậy, chỉ thực thi với `PERMIT` hợp lệ, đồng thời thiết kế transaction, precondition, idempotency, audit và kiểm thử fault injection cho các side effect. Mọi exception cần dẫn tới **hành vi an toàn và có thể truy vết**, chứ không phải một nhánh “bỏ qua kiểm tra quyền”.
