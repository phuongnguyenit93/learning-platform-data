# Decision reason — Lý do của quyết định phân quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **decision reason** là gì và phân biệt **quyết định cấp quyền**, **lý do của quyết định**, **mã lỗi HTTP** và **kết quả thực thi nghiệp vụ**.
2. Thiết kế mã lý do ổn định, có thể kiểm thử, giúp giải thích các quyết định **Permit**, **Deny**, **NotApplicable** và **Indeterminate** mà không lộ dữ liệu nhạy cảm.
3. Truy nguyên nguyên nhân từ chính sách RBAC, ABAC, quyền cấp đối tượng và tenant trên cơ sở **subject – action – resource – context**.
4. Tách thông tin giải thích nội bộ phục vụ audit và điều tra khỏi thông điệp an toàn trả về cho người gọi API.
5. Triển khai luồng đánh giá và ghi nhận reason tại server; kiểm thử độ chính xác, tính nhất quán và khả năng chống lộ thông tin.

## 1. Decision reason là gì?

Trong **authorization (phân quyền)**, **decision reason** là thông tin mô tả **vì sao** một chính sách hoặc bộ máy ra quyết định (Policy Decision Point, **PDP**) đưa ra kết quả đối với một yêu cầu cụ thể. Yêu cầu đó có bốn thành phần:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai đang yêu cầu? | Minh, `user-17`, thành viên tenant `T-A` |
| **Action** | Muốn làm gì? | `document.update` |
| **Resource** | Muốn thao tác trên đối tượng nào? | `D-42`, một tài liệu thuộc `T-A` |
| **Context** | Điều kiện nào đang áp dụng? | Membership active, tài liệu draft, phiên hợp lệ |

Giả sử chính sách yêu cầu **editor active phải là chủ sở hữu tài liệu draft thuộc tenant mình tham gia** mới được sửa. Minh là editor nhưng `D-42` thuộc Lan. PDP trả:

~~~json
{
  "effect": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyId": "document.update-owned-draft.v1"
}
~~~

Trong ví dụ này, **`Deny` là quyết định**, còn **`NOT_RESOURCE_OWNER` là lý do**. Mã lý do hữu ích cho nhà phát triển, kiểm thử viên và người quản trị policy vì chỉ ra điều kiện nào không được đáp ứng. Nhưng bản thân mã lý do **không phải quyền**, không được dùng thay cho chính quyết định.

Một request có token hợp lệ vẫn có thể nhận `Deny` vì sai tenant, sai role hoặc tài nguyên ở trạng thái không cho phép. **Authentication** chỉ chứng minh danh tính đã đăng nhập; **authorization** quyết định danh tính đó có quyền thực hiện action trên resource trong ngữ cảnh hiện tại hay không.

### Phân biệt bốn thông tin khác nhau

| Thông tin | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Authorization decision** | `Deny` | Có được phép thao tác hay không |
| **Decision reason** | `NOT_RESOURCE_OWNER` | Tại sao PDP/PEP đi đến kết quả này |
| **HTTP response** | `404 Not Found` hoặc `403 Forbidden` | Cách API phản hồi cho bên gọi; có thể chủ ý che sự tồn tại resource |
| **Execution outcome** | `NotExecuted`, `Conflict`, `Succeeded` | Hành động thực tế có chạy và thành công không |

Chẳng hạn một action nhận **Permit** nhưng lệnh cập nhật gặp xung đột phiên bản: lý do của **quyết định quyền** vẫn là cho phép; **kết quả thực thi** là conflict. Đừng ghi audit `Deny` chỉ vì câu SQL cập nhật không có hàng nào.

## 2. Decision reason giúp giải quyết vấn đề gì?

Một hệ thống chỉ trả boolean `true`/`false` có thể đáp ứng nhu cầu chặn truy cập đơn giản. Tuy nhiên, với nhiều tenant, vai trò, chính sách theo thuộc tính và quan hệ sở hữu, việc không biết nguyên nhân từ chối gây khó khăn:

- **Gỡ lỗi chính sách:** phân biệt thiếu role, membership đã bị khóa, sai tenant và đối tượng không còn ở trạng thái cho phép.
- **Giải trình và kiểm toán:** biết quyết định được đưa ra theo chính sách nào, phiên bản nào, vào thời điểm nào.
- **Kiểm thử hồi quy:** khẳng định không chỉ `Deny` mà còn đúng lý do theo thiết kế, nhất là khi điều kiện policy thay đổi.
- **Hỗ trợ vận hành:** hướng dẫn khắc phục sự cố theo kênh an toàn mà không phơi bày dữ liệu của người khác.
- **Phân tích xu hướng:** phát hiện số lượt bị từ chối tăng đột biến do thay đổi role, đồng bộ membership hoặc cập nhật policy.

Tuy nhiên, reason phải được thiết kế cho **đúng đối tượng nhận thông tin**. Mã nội bộ quá chi tiết có thể làm lộ sự tồn tại của tài liệu, tên chủ sở hữu, tenant, trạng thái tài khoản hoặc logic của hệ thống.

### Một reason tốt có những đặc tính nào?

1. **Có nghĩa rõ:** `MEMBERSHIP_INACTIVE` chỉ một nhóm điều kiện được xác định, không thay đổi ý nghĩa tùy endpoint.
2. **Ổn định cho máy đọc:** dùng mã ngắn, có quy ước tên và phiên bản khi thay đổi tương thích.
3. **Dựa trên dữ liệu đã xác minh:** không lấy `reasonCode` từ request body hoặc header của client.
4. **Tách mức công khai:** chi tiết an ninh nằm trong audit nội bộ; phản hồi công khai dùng lý do tổng quát khi cần.
5. **Theo đúng quyết định cuối cùng:** không thông báo “cho phép” nếu một policy khác đã Deny hoặc đánh giá thất bại.
6. **Có thể truy vết:** gắn policy/rule, request hoặc trace ID và thời điểm; không cần lưu dữ liệu nhạy cảm thô.

## 3. Decision reason theo từng loại kết quả

Một số bộ máy chính sách, chẳng hạn hệ sinh thái có mô hình tương tự XACML, có các kết quả sau:

| Effect | Ý nghĩa | Reason điển hình | Hành vi an toàn của PEP |
| --- | --- | --- | --- |
| **Permit** | Policy có hiệu lực cho phép yêu cầu | `OWNER_CAN_UPDATE_DRAFT` hoặc `ROLE_ALLOWED` | Có thể thực thi khi đáp ứng nghĩa vụ bắt buộc |
| **Deny** | Có chính sách/điều kiện từ chối | `MISSING_REQUIRED_ROLE`, `CROSS_TENANT` | Không thực thi |
| **NotApplicable** | Không có policy phù hợp với yêu cầu đang xét | `NO_APPLICABLE_POLICY` | Không tự chuyển thành Permit |
| **Indeterminate** | Không đánh giá được do thiếu dữ liệu bắt buộc, lỗi policy hoặc dependency | `POLICY_EVALUATION_ERROR`, `ATTRIBUTE_UNAVAILABLE` | Từ chối theo hướng *fail closed*, ghi nhận sự cố |

Tên và số lượng effect tùy policy engine. Một ứng dụng có thể chỉ dùng `Permit`/`Deny` với mã lý do phân biệt trường hợp không có rule hoặc lỗi hạ tầng. Dù mô hình nào được chọn, **không có Permit cuối cùng rõ ràng thì không thực thi action**.

**NotApplicable khác Indeterminate:**

- `NotApplicable`: không có rule nào áp dụng cho cặp subject/action/resource/context sau khi đánh giá các điều kiện cần thiết.
- `Indeterminate`: không đủ khả năng quyết định đáng tin cậy, ví dụ PIP không tải được membership hoặc policy expression phát sinh lỗi.

Trong nhiều hệ thống, không tìm thấy resource thật sẽ được xử lý theo chính sách API thành `Deny` hoặc phản hồi `404` mà không cần đưa ra effect `NotApplicable`. Không dùng `NotApplicable` như từ đồng nghĩa mặc định cho mọi tài nguyên không tìm thấy.

### Decision reason và obligations

Một kết quả Permit có thể đi kèm **obligation bắt buộc**: che một trường nhạy cảm, yêu cầu step-up authentication, chỉ trả các dòng nằm trong scope hoặc ghi audit bắt buộc theo quy định. Reason có thể giải thích vì sao Permit, nhưng **không thay thế việc thực thi obligation**.

Nếu PEP không thể hoàn thành nghĩa vụ bắt buộc, không được tiếp tục trả dữ liệu nhạy cảm chỉ vì `effect = Permit`. Trường hợp này cần được ghi nhận riêng là lỗi thực thi nghĩa vụ hoặc không đủ điều kiện hoàn tất hành động, tùy hợp đồng giữa PDP và PEP.

## 4. Thiết kế danh mục mã reason có cấu trúc

Mã lý do nên phản ánh **nhóm nguyên nhân** hơn là câu thông báo tự do. Ví dụ trong ứng dụng tài liệu:

| Reason code nội bộ | Điều kiện tương ứng | Effect gợi ý |
| --- | --- | --- |
| `SUBJECT_UNAUTHENTICATED` | Chưa xác định được danh tính đã xác thực | Deny |
| `MEMBERSHIP_MISSING` | Chủ thể không có membership phù hợp với tenant thực của resource | Deny |
| `MEMBERSHIP_INACTIVE` | Membership bị suspended/disabled | Deny |
| `CROSS_TENANT` | Phạm vi tenant của subject không phù hợp resource | Deny |
| `ROLE_INSUFFICIENT` | Không có role cần thiết cho action | Deny |
| `NOT_RESOURCE_OWNER` | Action đòi owner nhưng chủ thể không phải owner | Deny |
| `RESOURCE_STATE_BLOCKED` | Trạng thái bản ghi không cho action này | Deny |
| `STEP_UP_REQUIRED` | Chưa đáp ứng xác thực bổ sung đã được policy quy định | Deny |
| `ACTION_NOT_SUPPORTED` | Action không thuộc tập quyền được định nghĩa cho endpoint | Deny hoặc NotApplicable theo thiết kế |
| `NO_APPLICABLE_POLICY` | Không rule nào áp dụng trong mô hình có NotApplicable | NotApplicable |
| `REQUIRED_ATTRIBUTE_UNAVAILABLE` | Thiếu thuộc tính đáng tin cậy bắt buộc để đánh giá | Indeterminate |
| `POLICY_DEPENDENCY_ERROR` | Lỗi tải policy/membership hoặc dịch vụ đánh giá | Indeterminate |
| `OWNER_EDITOR_DRAFT_PERMIT` | Đáp ứng điều kiện owner/editor/draft | Permit |

Đây là **ví dụ danh mục**, không phải mã chuẩn bắt buộc cho mọi hệ thống. Có thể dùng tiền tố như `AUTHZ_`, mã số, nhóm `actor/resource/policy` hay enum có phiên bản. Quan trọng là quy định rõ **ý nghĩa và ranh giới công khai** cho mỗi mã.

### Mã cho máy, thông điệp cho người

Không nên nhúng nguyên câu tiếng Việt hoặc tiếng Anh vào logic chính sách:

~~~ts
// Dễ vỡ: dùng một câu thông báo làm khóa điều khiển chương trình.
if (decision.reason === "Bạn không phải chủ tài liệu") {
  // ...
}
~~~

Sử dụng mã ổn định trong audit/metrics/test; ánh xạ thông điệp theo ngôn ngữ ở lớp hiển thị. Ví dụ `STEP_UP_REQUIRED` có thể được hiển thị thành “Vui lòng xác thực thêm để tiếp tục” **chỉ nếu đó là thông tin an toàn cho người gọi đã được xác thực và có quyền biết quy trình này**.

Việc đổi câu dịch không nên làm hỏng logic hoặc biểu đồ theo dõi. Không để thông điệp UI trở thành nguồn xác định Permit/Deny.

## 5. Lý do chính của quyết định và nhiều điều kiện đồng thời

Một yêu cầu có thể vi phạm **nhiều điều kiện cùng lúc**: Minh vừa thiếu role editor, vừa không sở hữu tài liệu và membership đã bị khóa. Hệ thống cần quyết định:

- Có ghi **một reason chính** hay **danh sách nguyên nhân** trong audit?
- Nếu nhiều rule kết hợp, reason nào phản ánh **effect cuối cùng**, không chỉ rule chạy đầu tiên?
- Lỗi dependency có che mất kết quả Deny chắc chắn từ policy khác không?
- Quy trình hỗ trợ nào được phép xem các reason chi tiết?

Có hai cách phổ biến:

1. **Short-circuit:** đánh giá theo thứ tự điều kiện, trả mã cho điều kiện thất bại đầu tiên. Ưu điểm: đơn giản, ít thu thập thông tin; giới hạn: không liệt kê hết lý do.
2. **Aggregate reasons:** đánh giá các quy tắc thích hợp và thu thập nhiều mã, sau đó áp dụng thuật toán kết hợp để chọn effect cuối cùng và reason tóm tắt. Ưu điểm: thuận tiện chẩn đoán; giới hạn: phức tạp và dễ lộ thuộc tính không được phép biết.

Không có quy tắc chung rằng tất cả lý do đều phải xuất hiện trong response. Với đối tượng nhạy cảm, **một mã tổng quát an toàn** thường phù hợp hơn cả danh sách.

### Khi nhiều policy cùng đánh giá

Ví dụ:

- `R1`: editor active trong tenant có quyền yêu cầu sửa tài liệu → Permit.
- `R2`: tài liệu ở trạng thái `approved` bị cấm sửa → Deny.
- `R3`: chủ thể thuộc tenant khác bị cấm truy cập → Deny.

Nếu hệ thống dùng thuật toán **deny-overrides** và các rule trên có kết quả như mô tả, decision cuối cùng là `Deny`. Reason trong audit cần phản ánh rule **đã có ảnh hưởng đến quyết định cuối cùng** như `RESOURCE_STATE_BLOCKED` hoặc `CROSS_TENANT`; không được ghi `ROLE_ALLOWED` như lời giải thích duy nhất cho một quyết định Deny.

Các thuật toán `permit-overrides`, `first-applicable`, `only-one-applicable` có ngữ nghĩa riêng; cách xử lý `Indeterminate` có thể phức tạp tùy engine. Khi nhiều nguyên nhân cạnh tranh, hãy dùng quy ước **ưu tiên reason ổn định, tài liệu hóa và có kiểm thử**. Không suy diễn công thức kết hợp từ tên thuật toán nếu engine dùng phiên bản ngữ nghĩa cụ thể.

**Reason không phải bằng chứng kiểm soát quyền.** Mọi đường thực thi vẫn phải dựa vào effect cuối cùng cùng các nghĩa vụ bắt buộc, tuyệt đối tránh dạng `if (reasonCode !== "CROSS_TENANT") allow()`.

## 6. Tách ba lớp thông tin: quyết định, audit và phản hồi API

Một thiết kế hữu ích có ba lớp:

~~~mermaid
flowchart TD
    A["Request đã xác thực"] --> B["Server resolve action và resource thật"]
    B --> C["PIP nạp membership, owner, tenant, context"]
    C --> D["PDP đánh giá policy và kết hợp rule"]
    D --> E["Effect + internal reason + policyId"]
    E --> F["PEP quyết định thực thi hay chặn"]
    F --> G["Audit nội bộ: effect, reason, actor, resource"]
    F --> H["Ánh xạ phản hồi công khai an toàn"]
    H --> I["HTTP + message tổng quát + requestId"]
~~~

**Lớp quyết định** do PDP trả về: effect, reason code, policy/rule/version và có thể là obligations. **Lớp audit** ghi bằng chứng cần thiết để điều tra. **Lớp response** chỉ đưa ra những thông tin người gọi có quyền biết.

Ví dụ đánh giá nội bộ:

~~~json
{
  "effect": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyId": "document.update-owned-draft.v1",
  "requestId": "req-7a3"
}
~~~

Phản hồi công khai cho resource bị ẩn có thể là:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"RESOURCE_NOT_FOUND","requestId":"req-7a3"}
~~~

Tại sao phản hồi không nói “Tài liệu thuộc Lan”? Vì thông báo đó tiết lộ **sự tồn tại và quan hệ sở hữu** của đối tượng mà Minh không được xem. Lựa chọn `403` hay `404` cần theo quy ước API và yêu cầu chống liệt kê tài nguyên; không phải tất cả Deny đều bắt buộc trả `404`.

### Bảng ánh xạ công khai có kiểm soát

| Tình huống nội bộ | Phản hồi có thể dùng | Lưu ý |
| --- | --- | --- |
| Chưa xác thực hợp lệ | `401 Unauthorized` | Không công bố thông tin tài khoản/token nhạy cảm |
| Thiếu quyền nhưng tài nguyên có thể được biết đến | `403 Forbidden`, message tổng quát | Không liệt kê role/owner/tenant nếu không được phép |
| Tài nguyên không tồn tại hoặc không được biết | `404 Not Found`, message giống nhau | Tránh enumeration qua mã lỗi, nội dung hoặc metadata |
| Chưa đạt step-up trong luồng được phép biết | Response yêu cầu xác thực bổ sung theo hợp đồng API | Không lộ chi tiết policy nhạy cảm |
| Lỗi tải thuộc tính/policy | Phản hồi lỗi tạm thời phù hợp, không thực thi | Lưu internal reason riêng, **fail closed** |
| Permit nhưng trạng thái thay đổi khi ghi | `409 Conflict` hoặc mã nghiệp vụ phù hợp | Ghi execution outcome riêng với authorization effect |

**Không đưa toàn bộ policy evaluation trace, câu SQL, dữ liệu membership, token, thông tin tenant khác hoặc danh sách rule bí mật vào body trả về.** Client cũng không được truyền một `debug=true` đơn giản để mở phần giải thích nội bộ. Nếu có kênh debug cho người vận hành, phải được xác thực, phân quyền, giám sát và giới hạn thông tin riêng.

## 7. Ví dụ thực hành với RBAC, ABAC, owner và tenant

Giả sử ứng dụng tài liệu có chính sách `document.update`:

1. Subject được xác thực.
2. Membership tại tenant **thực của tài liệu** tồn tại và đang `active`.
3. Subject có role `editor` tại tenant này (RBAC).
4. Subject là **owner hiện tại** của tài liệu (quyền cấp đối tượng).
5. Tài liệu đang ở trạng thái `draft` (ABAC).
6. Phiên đáp ứng yêu cầu step-up được quy định cho thao tác sửa (context).

### TypeScript: decision chứa effect và reason

Ví dụ sau là một policy **minh họa**. Nó đánh giá trên thuộc tính đã được server xác minh; không dùng role, tenant hay owner do client tự khai.

~~~ts
type Action = "document.update";
type Effect = "Permit" | "Deny" | "Indeterminate";
type ReasonCode =
  | "OWNER_EDITOR_DRAFT_PERMIT"
  | "SUBJECT_UNAUTHENTICATED"
  | "MEMBERSHIP_MISSING"
  | "MEMBERSHIP_INACTIVE"
  | "CROSS_TENANT"
  | "ROLE_INSUFFICIENT"
  | "NOT_RESOURCE_OWNER"
  | "RESOURCE_STATE_BLOCKED"
  | "STEP_UP_REQUIRED"
  | "REQUIRED_ATTRIBUTE_UNAVAILABLE";

type Decision = {
  effect: Effect;
  reasonCode: ReasonCode;
  policyId: string;
};

type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
};

type Context = {
  stepUpSatisfied: boolean;
};

function decideUpdate(
  subject: Subject,
  membership: Membership | null,
  document: Document,
  context: Context
): Decision {
  const policyId = "document.update-owned-draft.v1";
  const deny = (reasonCode: ReasonCode): Decision => ({
    effect: "Deny",
    reasonCode,
    policyId
  });

  if (!subject.authenticated) {
    return deny("SUBJECT_UNAUTHENTICATED");
  }
  if (!membership) {
    return deny("MEMBERSHIP_MISSING");
  }
  if (membership.userId !== subject.id ||
      membership.tenantId !== document.tenantId) {
    return deny("CROSS_TENANT");
  }
  if (membership.status !== "active") {
    return deny("MEMBERSHIP_INACTIVE");
  }
  if (membership.role !== "editor") {
    return deny("ROLE_INSUFFICIENT");
  }
  if (document.ownerId !== subject.id) {
    return deny("NOT_RESOURCE_OWNER");
  }
  if (document.status !== "draft") {
    return deny("RESOURCE_STATE_BLOCKED");
  }
  if (!context.stepUpSatisfied) {
    return deny("STEP_UP_REQUIRED");
  }
  return {
    effect: "Permit",
    reasonCode: "OWNER_EDITOR_DRAFT_PERMIT",
    policyId
  };
}
~~~

Hàm trên có thứ tự **short-circuit cố định**: ví dụ nếu một user vừa thiếu role vừa không phải owner, reason chính là `ROLE_INSUFFICIENT`. Đây là lựa chọn thiết kế để có kết quả nhất quán, **không có nghĩa** mọi nguyên nhân khác đều không tồn tại. Trường `REQUIRED_ATTRIBUTE_UNAVAILABLE` được dành cho lỗi không thể lấy thuộc tính bắt buộc ở lớp nạp dữ liệu; hàm thuần túy trên chỉ nhận dữ liệu đã đủ.

Không cần tiết lộ reason này cho client. Handler chỉ sử dụng `decision.effect === "Permit"` để quyết định tiếp tục.

### Handler: không biến reason thành quyền

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Các hàm repository, response và audit là mã minh họa.
  const actor = await requireAuthenticatedSubject(request);
  const requestId = getTrustedRequestId(request);

  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await repository.findDocumentById(documentId);
    if (!document) {
      // Không cho người gọi biết có tài liệu khác gần ID này không.
      await auditInternal({
        requestId, actorId: actor.id, action: "document.update",
        resourceId: documentId, effect: "Deny",
        reasonCode: "RESOURCE_NOT_FOUND"
      });
      return notFound({ requestId });
    }

    // Dùng tenant thật của resource, không dùng tenant do client tự khai.
    membership = await repository.findMembership(
      actor.id, document.tenantId
    );
  } catch (error) {
    // Lỗi PIP/DB => fail closed. Ghi cảnh báo nội bộ đã lọc thông tin.
    await auditDependencyFailure(requestId, actor.id, "document.update");
    return serviceUnavailable({ requestId });
  }

  const context = await trustedStepUpContext(request, actor);
  const decision = decideUpdate(
    { id: actor.id, authenticated: true },
    membership,
    document,
    context
  );

  await auditInternal({
    requestId,
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyId: decision.policyId
  });

  if (decision.effect !== "Permit") {
    // Không phản hồi ownerId, role, tenant hoặc policy chi tiết.
    return notFound({ requestId });
  }

  const changes = validateAllowedUpdateFields(request);
  const result = await repository.updateOwnedDraftConditionally({
    documentId: document.id,
    expectedTenantId: document.tenantId,
    expectedOwnerId: actor.id,
    changes
  });
  if (!result) return conflict({ requestId });
  return ok(toAuthorizedDocumentView(result));
}
~~~

Các hàm response, `auditInternal` và repository là **giao diện minh họa**, không phải thư viện sẵn có. Trong code production, lỗi của `trustedStepUpContext` cũng phải được xử lý theo hướng **fail closed**; audit bắt buộc thất bại không được cho phép thao tác nhạy cảm tiếp tục. Nếu handler dùng `404` cho mọi Deny, cần bảo đảm chính sách này đồng nhất với API và có ngoại lệ được xem xét cho trải nghiệm người dùng hợp lệ.

Tại lớp database, `updateOwnedDraftConditionally` cần ràng buộc owner/tenant/trạng thái và sử dụng transaction, version hoặc cơ chế phù hợp để giảm rủi ro **time-of-check/time-of-use (TOCTOU)**. Một Permit có lý do chính xác vẫn không đủ nếu trạng thái tài liệu đổi trước thao tác ghi.

### Ví dụ lệnh ghi có điều kiện

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :authenticated_user_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
~~~

Truy vấn này kiểm soát bất biến owner/tenant/status tại lúc ghi. Quyền role, membership active và step-up vẫn cần được xử lý trong quy trình nhất quán; chỉ một câu SQL trên không phải toàn bộ policy. Nếu cập nhật không có hàng, kết quả thực thi là `Conflict` hoặc không còn đủ điều kiện; không được ghi sai thành “Permit và đã thành công”.

## 8. Reason trong audit và điều tra sự cố

Một bản ghi quyết định hữu ích có thể chứa:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-7a3",
  "timestamp": "2026-11-28T10:00:00Z",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-42",
  "tenantId": "T-A",
  "effect": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyId": "document.update-owned-draft.v1",
  "policyVersion": "1"
}
~~~

ID và thời điểm chỉ là ví dụ. Với impersonation hoặc delegation, lưu riêng **actor thực** và **effective subject**; reason phải liên kết với quyết định đánh giá cả quyền đại diện lẫn quyền của subject hiệu lực.

Một audit trail phục vụ chẩn đoán nên cho phép trả lời: **ai yêu cầu action gì, trên tài nguyên nào, thuộc tenant nào, policy phiên bản nào trả effect gì và vì sao**. Không cần đưa password, access token, cookie, nội dung tài liệu, secret hoặc thông tin thẻ vào log.

### Thu thập đủ, tránh thu thập quá mức

- **Ghi mã chuẩn:** `effect`, `reasonCode`, `policyId`, `requestId`, actor, action, resource, thời điểm.
- **Ghi chi tiết có chọn lọc:** rule ID hoặc phiên bản chính sách để tái hiện quyết định; mã trạng thái thuộc tính được phân loại phù hợp.
- **Giới hạn truy cập:** reason nội bộ có thể tiết lộ cấu trúc tenant hoặc chính sách, nên chỉ người được phân quyền mới xem được.
- **Tôn trọng thời hạn lưu:** bảo vệ log khỏi sửa/xóa trái phép và có quy định vòng đời dữ liệu.
- **Liên kết với kết quả thực thi:** ghi `authorizationEffect` riêng với `executionOutcome` để biết một Permit có thực sự tạo thay đổi không.

Khi triển khai thống kê, nhóm theo mã và policy/version để phát hiện thay đổi. Tránh dùng reason code làm thước đo duy nhất của sự cố: một đợt `MEMBERSHIP_MISSING` có thể do người dùng thật chưa được cấp quyền hoặc do lỗi đồng bộ dữ liệu; cần đối chiếu với ngữ cảnh vận hành.

## 9. Ranh giới bảo mật khi giải thích lý do

### 9.1. Không tiết lộ resource mà người gọi không được biết

Giả sử An đoán ID một tài liệu của tenant khác. Nếu API trả:

~~~json
{
  "error": "CROSS_TENANT",
  "details": "D-987 thuộc tenant T-B và owner là Hoa"
}
~~~

thì phản hồi đã rò rỉ tenant và owner. API có thể dùng message chung như `Không tìm thấy tài nguyên`, trong khi audit vẫn lưu reason `CROSS_TENANT` ở mức nội bộ nếu thông tin đó đã được xác định từ nguồn tin cậy. Cần xem xét cả khác biệt ở status code, thời gian phản hồi, số lượng kết quả và thông báo xác thực để tránh lộ dữ liệu qua kênh phụ.

### 9.2. Không tin reason do client tự gửi

Client có thể cung cấp mã correlation đã được lọc/xác minh, nhưng **không được quyết định** `reasonCode` hoặc `policyId`. Mã như `{"reasonCode":"ADMIN_OVERRIDE"}` gửi trong body tuyệt đối không phải bằng chứng được phép. Lý do phải được sinh từ đánh giá policy ở server trên subject/action/resource/context đáng tin cậy.

### 9.3. Không dùng reason để bỏ qua việc kiểm tra

Không viết:

~~~ts
// Sai: thiếu một mã Deny không có nghĩa là Permit.
if (decision.reasonCode !== "CROSS_TENANT") {
  executeSensitiveAction();
}

// Đúng về điều kiện: effect đã được đánh giá và kết hợp cuối cùng.
if (decision.effect === "Permit" && obligationsSatisfied) {
  executeSensitiveAction();
}
~~~

Nếu policy evaluation timeout, thiếu thuộc tính bắt buộc, hoặc tất cả rule đều `NotApplicable` thì PEP vẫn phải từ chối. Không nên trả Permit do “không tìm thấy lý do cấm”.

### 9.4. Không cho reason trở thành đường vòng leo thang đặc quyền

Một số ứng dụng dùng mã lý do để đưa ra hướng dẫn khắc phục, ví dụ “xin role editor”, “đổi owner”, “xác minh lại phiên”. Lời gợi ý chỉ nên xuất hiện ở kênh người dùng được phép và **không tự thực hiện cấp quyền**. Người dùng xem được lỗi `ROLE_INSUFFICIENT` không có nghĩa họ được phép gọi `role.grant` hoặc chọn tenant khác.

### 9.5. Khi lỗi đánh giá, fail closed

Nếu PIP hoặc policy service không khả dụng, ghi `Indeterminate`/`POLICY_DEPENDENCY_ERROR` trong nội bộ, từ chối action và có thể trả mã lỗi tạm thời phù hợp. Không suy đoán membership hay gán role mặc định để “giúp yêu cầu chạy tiếp”.

## 10. Ma trận tình huống và kiểm thử

Giả sử policy `document.update` yêu cầu editor active ở tenant chứa tài liệu, là owner, tài liệu draft và phiên đã step-up.

**Dữ liệu:**

- Minh là `editor` active tại `T-A`, đã step-up.
- Lan là `viewer` active tại `T-A`, là owner của `D-2`.
- Hoa là `editor` active tại `T-B`.
- `D-1`: tenant `T-A`, owner Minh, draft.
- `D-2`: tenant `T-A`, owner Lan, draft.
- `D-3`: tenant `T-A`, owner Minh, approved.
- `D-4`: tenant `T-B`, owner Hoa, draft.

| Yêu cầu | Effect mong đợi | Reason nội bộ có thể chọn |
| --- | --- | --- |
| Minh sửa `D-1` | Permit | `OWNER_EDITOR_DRAFT_PERMIT` |
| Minh sửa `D-2` | Deny | `NOT_RESOURCE_OWNER` |
| Lan sửa `D-2` | Deny | `ROLE_INSUFFICIENT` |
| Minh sửa `D-3` | Deny | `RESOURCE_STATE_BLOCKED` |
| Hoa sửa `D-1` | Deny | `MEMBERSHIP_MISSING` (không có membership tại `T-A`) |
| Minh sửa `D-4` | Deny | `MEMBERSHIP_MISSING` (không có membership tại `T-B`) |
| Minh sửa `D-1` khi membership bị suspended | Deny | `MEMBERSHIP_INACTIVE` |
| Minh sửa `D-1` khi step-up không hợp lệ | Deny | `STEP_UP_REQUIRED` |
| Không tải được membership từ PIP | Indeterminate | `POLICY_DEPENDENCY_ERROR` |
| Action không khớp policy nào trong engine hỗ trợ NotApplicable | NotApplicable | `NO_APPLICABLE_POLICY` |

Lưu ý: reason cụ thể phụ thuộc **thứ tự kiểm tra và policy combining**. Ví dụ trong code mẫu, khi membership không tồn tại sẽ trả `MEMBERSHIP_MISSING`, không có đủ thông tin để khẳng định chính xác `CROSS_TENANT`. Không cố “đoán” tenant khác của người dùng chỉ để sinh reason chi tiết hơn.

### Bài tập áp dụng

1. Minh gửi yêu cầu sửa `D-2`. Tại sao `NOT_RESOURCE_OWNER` có thể phù hợp trong audit nhưng phản hồi API công khai nên dùng mã tổng quát?
2. Một policy role cho Permit và một policy trạng thái trả Deny. Với deny-overrides, reason cuối cùng nên đại diện cho kết quả nào?
3. Một API trả `403` do không đủ quyền, nhưng audit ghi `Permit` vì một rule RBAC được áp dụng. Lỗi ở điểm nào?
4. Nếu truy vấn membership lỗi do database timeout, có thể dùng `NO_APPLICABLE_POLICY` và tiếp tục thực thi không?
5. User đã được Permit sửa `D-1`, nhưng lệnh SQL cập nhật 0 hàng vì version đổi. Ghi `Deny` hay `Permit + Conflict`?
6. Nếu endpoint danh sách đã lọc tài liệu đúng quyền, nhưng trả `reasonCode=CROSS_TENANT` cho từng ID bị loại, có thể gây rò rỉ gì?

**Gợi ý đáp án:**

1. Mã nội bộ xác định nguyên nhân theo chính sách; client không nhất thiết được biết tài liệu thuộc ai hoặc có tồn tại.
2. Reason phải bám theo **quyết định cuối cùng** `Deny` và rule gây cấm, không theo Permit trung gian.
3. Audit lấy kết quả từ rule trước khi PDP kết hợp hoặc từ nhánh không phải quyết định cuối; cần ghi effect sau combining.
4. Không. Đây là lỗi đánh giá (`Indeterminate` hoặc mã lỗi tương đương), phải **fail closed**.
5. Ghi riêng **authorization = Permit** và **execution = Conflict**; không suy diễn quyền bị từ chối.
6. Người gọi có thể suy ra sự tồn tại resource và phạm vi tenant ngay cả khi API không trả nội dung tài liệu.

### Checklist kiểm thử triển khai

| Nhóm kiểm thử | Điều cần khẳng định |
| --- | --- |
| **Effect và reason** | Mỗi case có effect đúng; reason thuộc danh mục và khớp nguyên nhân thực |
| **RBAC / ABAC** | Thiếu role, status không cho phép, step-up chưa đạt đưa ra reason nhất quán |
| **Object-level / tenant** | Đổi ID/tenant không cấp quyền; reason công khai không rò owner hoặc tenant |
| **Combining** | Permit trung gian không lấn át Deny theo thuật toán cấu hình |
| **NotApplicable / Indeterminate** | Policy không áp dụng, thiếu thuộc tính và lỗi dependency đều không thực thi |
| **Execution outcome** | Permit nhưng conflict/timeout được ghi riêng; Deny không tạo side effect |
| **Audit** | Có request ID, actor/effective subject khi cần, action, resource, tenant, policy, effect, reason |
| **API response** | `401`/`403`/`404`/`409` phù hợp hợp đồng; thông tin nhạy cảm không lộ |
| **List/export/job** | Không lộ resource bị lọc hoặc reason chi tiết của dữ liệu ngoài phạm vi |
| **Thay đổi policy** | Reason code có hợp đồng/version; test cập nhật khi thêm rule và thay combining |

Với kiểm thử tự động, nên kiểm tra cả **quyết định, audit đã được phân quyền truy cập và kết quả thực thi**. Ví dụ `Deny` không được sửa database, không tạo job export và không gửi sự kiện đã hoàn tất. Một mã reason đúng nhưng dữ liệu đã bị ghi sai vẫn là lỗi authorization nghiêm trọng.

## 11. Ghi nhớ

**Decision reason giải thích một quyết định phân quyền, nhưng không phải bản thân quyền được cấp.** Một yêu cầu cần được đánh giá từ **subject, action, resource và context**, kết hợp đúng các chính sách RBAC, ABAC, quyền đối tượng và tenant. Hãy dùng **effect cuối cùng** để cho phép hoặc từ chối, dùng **reason code ổn định** để kiểm thử và audit, rồi ánh xạ sang **thông điệp công khai an toàn**. Không tiết lộ owner, tenant, thuộc tính nhạy cảm hay chi tiết policy cho người không có quyền; khi thiếu dữ liệu hoặc đánh giá lỗi, **deny by default** và ghi nhận sự cố. Tách **lý do quyết định** khỏi **kết quả thực thi** để kiểm toán được cả hệ thống phân quyền lẫn hành động nghiệp vụ.
