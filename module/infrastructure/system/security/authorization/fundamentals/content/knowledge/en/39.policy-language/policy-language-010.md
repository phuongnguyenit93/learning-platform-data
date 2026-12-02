# Policy explanation: Giải thích quyết định phân quyền

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Trình bày **policy explanation** là gì và vì sao cần giải thích một quyết định `ALLOW` hoặc `DENY`.
2. Phân biệt **quy tắc khớp**, **dữ kiện được dùng để đánh giá**, **lý do từ chối**, **lỗi đánh giá** và **kết quả thực thi ở server**.
3. Thiết kế lời giải thích có thể truy vết theo **subject, action, resource, context**, phù hợp với RBAC, ABAC, ACL theo đối tượng và tenant.
4. Tạo bản giải thích có cấu trúc, gắn policy version và bằng chứng; kiểm soát thông tin nào được hiển thị cho người dùng, người quản trị và hệ thống audit.
5. Kiểm thử sự nhất quán giữa quyết định cấp quyền, lý do giải thích, ngữ cảnh tại thời điểm yêu cầu và hành vi của điểm thực thi.

## 1. Policy explanation là gì?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** trả lời “chủ thể là ai?”, còn **authorization** trả lời “chủ thể đó có thể thực hiện hành động này trên tài nguyên này trong ngữ cảnh hiện tại không?”. Một bộ đánh giá chính sách (Policy Decision Point, **PDP**) có thể trả về `ALLOW` hoặc `DENY`. **Policy explanation** làm rõ **vì sao** bộ đánh giá đi đến kết quả đó.

Ví dụ: người dùng `alice` có role `billing.viewer` thuộc tenant A, cố tải hóa đơn tenant B. Chỉ nhìn `403 Forbidden` hoặc một dòng log `DENY`, đội hỗ trợ chưa biết từ chối là vì thiếu role, khác tenant, hóa đơn bị khóa hay policy lỗi. Một bản giải thích tốt có thể xác định:

- Quyết định thực tế: `DENY`.
- Quy tắc áp dụng: `invoice.read.same-tenant`, yêu cầu người đọc và hóa đơn cùng tenant.
- Dữ kiện đã kiểm: chủ thể thuộc tenant A; hóa đơn thuộc tenant B (thông tin từ server).
- Điều kiện không thỏa: ranh giới tenant.
- Policy và dữ liệu hiệu lực khi đánh giá: `billing.invoice-access@v5`, phiên bản membership/tài nguyên hoặc snapshot tương ứng.
- Điểm thực thi: API từ chối truy cập và không trả nội dung hóa đơn.

Tuy nhiên, **đây là lời giải thích nội bộ**. Phản hồi trực tiếp tới một người không có quyền có thể chỉ nên nói “Không có quyền truy cập” hoặc trả `404` theo chính sách chống tiết lộ sự tồn tại tài nguyên; không để lộ tenant, chủ sở hữu hoặc role bí mật của người khác.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
Decision | Có cho phép không? | `DENY` |
Explanation | Quy tắc và dữ kiện nào dẫn tới kết quả? | “Role hợp lệ nhưng tài nguyên thuộc tenant khác” |
Policy trace | Các rule/biểu thức được đánh giá ra sao? | `rule_id`, thứ tự, kết quả điều kiện |
Audit record | Có thể chứng minh chuyện gì đã xảy ra không? | Thời gian, request ID, policy version, quyết định, enforcement |
User-facing message | Người gọi được phép biết gì? | “Bạn không thể truy cập tài nguyên này” |

**Mục tiêu của explanation** là hỗ trợ điều tra lỗi quyền, review policy, kiểm toán, kiểm thử hồi quy và trả lời đúng nhu cầu hỗ trợ. Nó không phải phép “đoán” từ HTTP status hay log ứng dụng khi PDP đã chạy xong.

## 2. Thành phần của một lời giải thích đáng tin cậy

Một bản ghi giải thích có cấu trúc thường cần những nhóm thông tin sau:

| Nhóm | Trường ví dụ | Mục đích |
|---|---|---|
| Danh tính yêu cầu | `request_id`, `subject_id`, `action` | Liên kết với yêu cầu đã xử lý |
| Đối tượng và phạm vi | `resource_type`, ID đã bảo vệ, `tenant_id` | Xác định phạm vi quyết định |
| Quyết định | `decision`, `effect`, `reason_codes` | Kết quả chính thức và lý do |
| Nguồn rule | `policy_id`, `policy_revision`, `matched_rule_ids` | Truy tìm chính sách đã áp dụng |
| Dữ kiện đánh giá | Danh sách thuộc tính và nguồn/phiên bản | Tái dựng ngữ cảnh cùng thời điểm |
| Mức độ tin cậy của dữ liệu | Có đủ claim/ACL/thuộc tính bắt buộc không? | Phân biệt không có quyền với thiếu dữ liệu |
| Thực thi | `enforcement_result`, điểm PEP, side effect | Xác minh API/worker thực sự chặn |
| Thời gian và cache | `evaluated_at`, phiên bản grant, cache hit/version | Điều tra quyết định cũ sau thay đổi quyền |

Ví dụ một bản ghi **nội bộ giả lập**, không chứa token hay dữ liệu hóa đơn:

```json
{
  "request_id": "req-84d2",
  "evaluated_at": "2026-11-28T08:30:00Z",
  "subject_id": "user-42",
  "action": "invoice.read",
  "resource_type": "invoice",
  "resource_ref": "invoice-opaque-218",
  "decision": "DENY",
  "reason_codes": ["TENANT_MISMATCH"],
  "matched_rule_ids": [],
  "evaluated_rule_ids": ["invoice.read.same-tenant"],
  "policy_id": "billing.invoice-access",
  "policy_revision": "v5",
  "facts": {
    "subject_tenant": "tenant-a",
    "resource_tenant": "tenant-b",
    "role_check": "PASS"
  },
  "enforcement_result": "REJECTED"
}
```

Đây là **schema minh họa**, không phải định dạng bắt buộc của một ngôn ngữ policy. Trong thực tế, không cần log toàn bộ `facts`; chỉ giữ các dữ kiện tối thiểu phù hợp quyền đọc log và chính sách bảo vệ dữ liệu.

### Nguồn dữ kiện phải đủ tin cậy

Lời giải thích trở nên sai nếu dùng dữ kiện không đáng tin:

- `subject` và tenant membership cần được xác minh bởi hệ thống danh tính/quyền, không chỉ dựa vào trường request do client gửi.
- `resource.owner_id`, `resource.tenant_id` và trạng thái đối tượng phải lấy từ dữ liệu server hoặc nguồn có thẩm quyền.
- Vai trò, ACL, grant, thuộc tính ABAC và policy có thể đổi giữa các request. Giải thích một quyết định **trong quá khứ** phải dựa trên dữ kiện và policy **tại thời điểm đó**; không tính lại bằng dữ liệu hôm nay rồi khẳng định “đây là lý do ban đầu”.
- Nếu dùng cache, cần gắn version/thời gian hiệu lực. `ALLOW` từ cache v3 không thể giải thích như một quyết định mới của v5.

## 3. Hiểu đúng các lý do ALLOW, DENY và lỗi đánh giá

**Một quyết định DENY không nhất thiết do có một rule DENY rõ ràng.** Nhiều policy dùng **default deny**: không có rule ALLOW nào khớp thì kết quả là DENY. Ngoài ra, một số engine có kết quả như **not applicable** hoặc **indeterminate**; ứng dụng có thể chuyển các kết quả đó thành từ chối ở PEP theo chính sách lỗi.

| Trường hợp | Cơ chế | Cách giải thích chính xác |
|---|---|---|
Rule ALLOW khớp | Các điều kiện cấp quyền đều đúng | `ALLOW_MATCHED_RULE` cùng rule ID và dữ kiện |
| Không có rule ALLOW phù hợp | Default deny | `NO_APPLICABLE_ALLOW`; không bịa “matched deny rule” |
| Có rule DENY rõ ràng | Explicit deny có hiệu lực theo thuật toán kết hợp | `EXPLICIT_DENY` và rule ID |
| Thiếu thuộc tính cần thiết | Không đánh giá đủ điều kiện | `MISSING_ATTRIBUTE` hoặc kết quả không xác định theo engine |
| Engine/PIP lỗi | Timeout, parse/load policy lỗi, không lấy được dữ kiện | `EVALUATION_ERROR`; PEP xử lý theo fail policy |
| Token/session không còn hợp lệ | Authentication/session check thất bại | `INVALID_CREDENTIAL` hoặc `SESSION_REVOKED`; không giả làm lỗi thiếu role |
| PDP ALLOW nhưng PEP chặn | PEP có kiểm tra bổ sung hoặc lỗi thực thi | Phải ghi rõ PDP decision và enforcement result là hai dữ kiện khác nhau |

Khi hệ thống dùng quy tắc kết hợp như **deny-overrides**, một rule ALLOW khớp không đủ để kết luận ALLOW nếu cũng có rule DENY ưu tiên cao hơn. Ngược lại, trong chiến lược **first-applicable**, thứ tự có thể quyết định kết quả. Explanation phải theo **semantics thực sự của policy engine** và thuật toán kết hợp đã cấu hình.

**Quan trọng với bảo mật:** nếu bộ đánh giá không thể đưa ra quyết định đáng tin, PEP phải có hành vi lỗi được đặc tả; đối với tài nguyên nhạy cảm thường là từ chối an toàn. Không trả `ALLOW` chỉ vì pipeline sinh explanation bị lỗi.

## 4. Đọc lời giải thích từ các mô hình phân quyền

### RBAC: role mang lại quyền gì?

Với role-based access control (RBAC), đường giải thích thường là:

```text
subject=user-42
  -> membership: role=billing.viewer (tenant-a)
  -> role permission: invoice.read
  -> action requested: invoice.read
  -> kiểm tra giới hạn tenant/resource
  -> ALLOW hoặc DENY
```

Không chỉ ghi “user là admin”; cần biết **role được gán ở scope nào**, role đó suy ra action nào, có trực tiếp được cấp quyền khác hay không, và tenant nào cho phép sử dụng role. Quyền nhận qua nhóm hoặc role kế thừa phải có dấu vết đường kế thừa.

### ABAC: thuộc tính và điều kiện nào quyết định?

Với attribute-based access control (ABAC), lý do phụ thuộc ngữ cảnh, ví dụ `resource.classification == "internal"`, `subject.department == "finance"`, `request.time < grant.valid_until`. Bản giải thích nên nêu **điều kiện quyết định và nguồn thuộc tính**, tránh chỉ ghi “policy từ chối”.

Nếu ngày hôm nay quyền đã hết hạn, không thể lấy trạng thái hiện tại làm lời giải thích cho một quyết định ALLOW hợp lệ từ hôm qua. Cần snapshot hoặc tham chiếu tới phiên bản dữ kiện lịch sử.

### ACL và quyền theo đối tượng

Một user có thể đọc `doc-17` vì được share trực tiếp, nhưng không được đọc `doc-18` dù cùng role. Explanation cần chỉ rõ `resource_id`, entry ACL hoặc quan hệ sở hữu, scope và thời điểm grant; không chỉ đưa ra role chung.

### Ranh giới multi-tenant

Với tenant, kết quả phải dựa trên tenant membership và tenant **thực sự của tài nguyên**. Khi quyền hỗ trợ xuyên tenant tồn tại, explanation cần trích xuất ngoại lệ hợp lệ: ai phê duyệt, scope action/resource, tenant đích, thời hạn và trạng thái. Không xem “support role” là giấy phép truy cập mọi tenant.

```mermaid
flowchart TD
    A["Request đã xác thực"] --> B["Nạp subject, action, resource và context tin cậy"]
    B --> C["Kiểm token / session / membership"]
    C --> D["Đánh giá policy có revision"]
    D --> E["Decision + rule/fact references"]
    E --> F["PEP chặn hoặc cho phép"]
    F --> G["Audit explanation theo request ID"]
    G --> H["Hiển thị lý do theo quyền của người xem"]
```

Đường trên nhấn mạnh: **một quyết định duy nhất phải là nguồn sự thật cho cả enforcement và explanation**. Tách một hàm “giải thích” tự đoán sau đó từ database đang thay đổi có thể tạo ra lời giải thích mâu thuẫn với quyết định đã áp dụng.

## 5. Ví dụ policy language và cách đọc quyết định

Ví dụ dưới đây dùng **Rego v1** để mô tả quyền đọc hóa đơn trong một SaaS đa tenant. Role `billing.viewer` chỉ được đọc hóa đơn thuộc cùng tenant khi tài khoản đã xác thực và còn hoạt động.

```rego
package billing.authz

import rego.v1

default allow := false

allow if {
    input.subject.authenticated == true
    input.subject.active == true
    input.action == "invoice.read"
    input.resource.type == "invoice"
    is_string(input.subject.tenant_id)
    input.subject.tenant_id != ""
    input.subject.tenant_id == input.resource.tenant_id
    "billing.viewer" in input.subject.roles
}
```

Ví dụ input do **server** xây dựng, không chấp nhận tenant hoặc role tự khai từ client:

```json
{
  "subject": {
    "id": "user-42",
    "authenticated": true,
    "active": true,
    "tenant_id": "tenant-a",
    "roles": ["billing.viewer"]
  },
  "action": "invoice.read",
  "resource": {
    "id": "invoice-218",
    "type": "invoice",
    "tenant_id": "tenant-b"
  }
}
```

Trong trường hợp trên, rule `allow` **không khớp** vì tenant khác nhau. Giá trị `allow` là `false` nhờ `default allow := false`. Để giải thích chính xác, có thể ghi mã `TENANT_MISMATCH` từ điều kiện liên quan; tuyệt đối không ghi rằng có “explicit DENY rule” vì policy này **không định nghĩa** rule DENY tường minh.

| Dữ liệu đầu vào | Rule thỏa? | Decision | Reason nội bộ có thể hiển thị |
|---|---|---|---|
| Viewer tenant A, đọc invoice tenant A, account active | Có | ALLOW | `MATCHED_INVOICE_READ` |
| Viewer tenant A, đọc invoice tenant B | Không | DENY | `TENANT_MISMATCH` |
| User tenant A không có role viewer, đọc invoice A | Không | DENY | `ROLE_NOT_GRANTED` |
| Viewer A bị disable, đọc invoice A | Không | DENY | `SUBJECT_INACTIVE` |
| Viewer A, resource thiếu tenant | Không | DENY | `MISSING_RESOURCE_TENANT` |
| Viewer A, action `invoice.export` | Không | DENY | `ACTION_NOT_GRANTED` |

**Lưu ý về ngữ nghĩa:** mã lý do trong cột cuối là **quy ước ứng dụng**; mã đó không tự xuất hiện khi đánh giá đoạn Rego chỉ trả về Boolean. Muốn sinh lý do có cấu trúc, hệ thống phải thiết kế đường explanation thực sự gắn với lần đánh giá: có thể dùng output policy trả đồng thời quyết định và reason code, hoặc trace được chuẩn hóa từ cùng một lần đánh giá. Không tự suy ra mã lý do bằng một bản logic sao chép rồi bỏ kiểm thử tính nhất quán.

### Nhiều điều kiện sai cùng lúc

Giả sử tài khoản vừa bị khóa, vừa truy cập tenant khác và thiếu role. Có ít nhất ba điều kiện không thỏa. Lời giải thích cần quy định:

- **Tất cả lý do**: thích hợp cho audit và debug có quyền, nhưng có thể chứa chi tiết nhạy cảm.
- **Lý do ưu tiên**: ví dụ `SUBJECT_INACTIVE` được trả trước, tránh tiết lộ thông tin khác khi session đã bị khóa.
- **Lý do tổng quát**: thích hợp cho API public; ví dụ `ACCESS_DENIED`.

Không có một thứ tự ưu tiên chung cho mọi engine. Thứ tự phải tương ứng với semantics của chính sách và quy tắc công bố thông tin, đặc biệt khi kết quả bị ảnh hưởng bởi explicit deny, deny-overrides hoặc logic điều kiện ưu tiên.

## 6. Sinh lời giải thích mà không làm lệch quyết định

Luồng triển khai nên xem kết quả đánh giá là một **đối tượng duy nhất** chứa quyết định, rule áp dụng và các tham chiếu giải thích; PEP dựa vào chính quyết định này để thực thi.

Ví dụ TypeScript dạng **pseudo-code thiết kế**, `policyEngine.evaluateWithExplanation` và `loadTrustedAttributes` là adapter do dự án triển khai, không phải API chuẩn của Rego/OPA:

```ts
type Effect = "ALLOW" | "DENY" | "INDETERMINATE";

type EngineDecision = {
  effect: Effect;
  reasonCodes: string[];
  matchedRuleIds: string[];
  policyId: string;
  policyRevision: string;
  factsRevision?: string;
};

async function handleInvoiceRead(request: Request) {
  // Kiểm tra danh tính và nạp tài nguyên/quyền từ nguồn server tin cậy.
  const input = await loadTrustedAttributes(request);

  // Decision + explanation xuất phát từ cùng một lần đánh giá.
  const evaluation: EngineDecision =
    await policyEngine.evaluateWithExplanation(input);

  await auditRecorder.record({
    requestId: request.id,
    subjectId: input.subject.id,
    action: "invoice.read",
    resourceRef: input.resource.auditRef,
    effect: evaluation.effect,
    reasonCodes: evaluation.reasonCodes,
    matchedRuleIds: evaluation.matchedRuleIds,
    policyRevision: evaluation.policyRevision,
    factsRevision: evaluation.factsRevision,
  });

  // Không được lấy nội dung resource nếu chưa ALLOW.
  if (evaluation.effect !== "ALLOW") {
    // Public response không phản chiếu reason nội bộ.
    throw new AccessDeniedError("Không có quyền truy cập");
  }

  return invoiceRepository.getAuthorizedContent(input.resource.id);
}
```

Vì có thể có các kiểm tra nghiệp vụ bổ sung tại PEP hoặc lỗi ngay khi thực thi, hệ thống thực tế còn phải ghi **enforcement outcome** sau khi phản hồi/side effect hoàn tất; không chỉ lưu dự đoán từ PDP. Code trên tập trung vào cách tránh sinh quyết định và giải thích từ **hai bản logic khác nhau**.

Nếu công cụ policy chỉ hỗ trợ Boolean, có thể:

1. Tách các điều kiện thành rule con có mã ổn định và thiết kế policy output giải thích; test mọi nhánh.
2. Thu thập evaluation trace trong môi trường có quyền, chuẩn hóa thành evidence liên kết rule/điều kiện; không đổ nguyên trace ra client.
3. Dùng nguồn rule/decision table được biên dịch thành evaluator và explainer thống nhất để tránh sao chép điều kiện thủ công.

Mỗi cách đều cần kiểm tra rằng `reason_codes` mô tả **điều kiện thực sự ảnh hưởng tới kết quả**. Một log `TENANT_MISMATCH` sinh từ truy vấn trạng thái tenant **sau** thời điểm PDP đánh giá có thể đúng ở thời điểm log nhưng sai với request gốc.

### Một bản giải thích tốt cần đủ ổn định để kiểm toán

Ưu tiên **mã lý do và rule ID** hơn câu văn cố định:

```json
{
  "effect": "DENY",
  "reason_codes": ["TENANT_MISMATCH"],
  "matched_rule_ids": [],
  "evaluated_rule_ids": ["invoice.read.same-tenant"],
  "policy_revision": "v5"
}
```

Trong schema này, `matched_rule_ids` rỗng khi không rule ALLOW nào khớp, còn `evaluated_rule_ids` chỉ nói rule đã được xem xét. Hai trường có nghĩa khác nhau; không đánh đồng “rule được đánh giá” với “rule đã khớp”. Việc quyết định có log `evaluated_rule_ids` hay không tùy khả năng engine và nhu cầu kiểm toán.

Các mã như `TENANT_MISMATCH` có thể được dịch thành tiếng Việt/tiếng Anh ở lớp giao diện phù hợp, nhưng không nên thay đổi ý nghĩa mã giữa các phiên bản mà không theo dõi compatibility.

## 7. Bảo mật thông tin trong policy explanation

Một lời giải thích quá chi tiết có thể trở thành **kênh rò rỉ dữ liệu**. Ví dụ: “Hóa đơn INV-993 thuộc công ty X và có owner Y, bạn không có quyền” vô tình tiết lộ sự tồn tại, khách hàng, owner của hóa đơn cho người ngoài.

| Đối tượng xem | Mức chi tiết phù hợp | Ví dụ |
|---|---|---|
| Người dùng cuối | Thông báo chung, không lộ thông tin của resource không được phép | “Không có quyền truy cập” |
| Người có quyền quản lý tài nguyên | Mã lỗi và thông tin khắc phục trong phạm vi họ quản lý | “Bạn cần role exporter cho tenant được chọn” |
| Nhóm hỗ trợ đã được phân quyền | Reason code, policy ID, request ID, scope cần thiết | “Request req-84d2: TENANT_MISMATCH” |
| Kiểm toán/an ninh | Snapshot hoặc tham chiếu bằng chứng, policy revision, trạng thái enforcement | Dữ liệu phù hợp quyền truy cập và thời gian lưu |
| Người phát triển policy được ủy quyền | Trace/debug với hạn chế log, redaction | Rule ID và các điều kiện liên quan |

Đối với API, chọn mã phản hồi nhất quán:

- `401` khi chưa xác thực hoặc token/session không hợp lệ; không giả làm thiếu role.
- `403` khi danh tính hợp lệ nhưng policy không cho phép hành động.
- `404` có thể được sử dụng theo chính sách che sự tồn tại của tài nguyên, miễn tránh rò rỉ qua nội dung/thời gian phản hồi.
- `5xx` cho một số lỗi hạ tầng/đánh giá không thể hoàn tất theo hợp đồng, nhưng PEP **không được cấp quyền** chỉ vì engine lỗi.

Đừng trả raw evaluation trace, nội dung JWT, danh sách role bí mật, ACL của người khác, tên tenant hoặc token vào response. Không ghi access token, refresh token, session secret, thông tin cá nhân không cần thiết vào audit log. Áp dụng phân quyền đọc explanation, lọc/redact dữ kiện nhạy cảm, giới hạn truy vấn và thời gian lưu theo chính sách.

### “Why not?” và “Cần làm gì để được phép?”

Người dùng có thể hỏi “Tại sao tôi không làm được?” hoặc “Tôi cần quyền gì?”. Hai câu hỏi không giống nhau:

- **Why not:** giải thích điều kiện không thỏa trong **yêu cầu đã xảy ra**, theo policy version và facts của chính yêu cầu đó.
- **What would permit:** mô phỏng thay đổi role/attribute/resource/context, thường gọi **counterfactual** hoặc **what-if**. Đây là một lần đánh giá giả định, không phải quyền mới được cấp.

Ví dụ “thêm role exporter sẽ cho phép” có thể vẫn sai nếu thiếu điều kiện tenant hoặc invoice chưa được phê duyệt. Công cụ what-if phải kiểm tra **toàn bộ policy**, bao gồm explicit deny và các điều kiện khác, trước khi gợi ý quy trình xin cấp quyền phù hợp. Không cung cấp hướng dẫn lách policy hoặc tiết lộ cách tồn tại của tài nguyên cho người không có thẩm quyền.

## 8. Caching, phiên bản policy và giải thích quyết định cũ

Explanation là một phần của vòng đời quyết định phân quyền. Nếu có cache:

```text
10:00:00  Policy v4 + membership m12 -> ALLOW(invoice.read)
10:03:00  User bị gỡ quyền / policy chuyển thành v5
10:03:05  API dùng lại ALLOW cache của v4 (stale)
10:03:06  Bộ giải thích truy vấn v5, ghi "DENY do thiếu role"
```

Ở 10:03:05, **server thực tế đã ALLOW**, nhưng lời giải thích tính lại từ v5 nói **DENY**: đây là mâu thuẫn nghiêm trọng. Để điều tra đúng, bản ghi phải gắn với kết quả **đã được dùng tại PEP**, policy revision thực tế, nguồn facts version và cache provenance. Không được tạo log “đúng chính sách mới” để che quyết định cũ.

Nếu dùng decision cache, có thể cache **cả decision và metadata giải thích** gắn cùng revision/epoch, đồng thời vô hiệu hóa khi rule, grant, ACL, tenant hoặc ngữ cảnh liên quan thay đổi. Với những thuộc tính phụ thuộc thời gian, không cache ALLOW vượt `valid_until`. Các thay đổi hạn chế quyền nhạy cảm thường cần giới hạn trễ hiệu lực nghiêm ngặt hoặc kiểm tra freshness online.

Trong môi trường đa instance, ghi `instance_id`, `policy_revision`, `cache_hit` (nếu có) để phát hiện A dùng v5, B còn v4. Thời điểm cập nhật tại registry không chứng minh mọi PEP đã chặn quyền cũ; cần kiểm thử đường thực tế.

## 9. Kiểm thử policy explanation

Kiểm thử cần xác nhận **decision, reason và enforcement** là một bộ nhất quán. Với mỗi ca, chuẩn bị dữ kiện có thẩm quyền, gọi policy và API thật, so kết quả dự kiến và log thực thi.

| Mã | Trường hợp | Decision kỳ vọng | Explanation tối thiểu |
|---|---|---|---|
| PE-01 | Viewer đọc hóa đơn cùng tenant | ALLOW | Rule cấp quyền khớp, policy version đúng |
| PE-02 | Viewer đọc hóa đơn tenant khác | DENY | Mã TENANT_MISMATCH nội bộ, không lộ tenant cho client |
| PE-03 | Người dùng không có role viewer | DENY | ROLE_NOT_GRANTED hoặc NO_APPLICABLE_ALLOW phù hợp |
| PE-04 | Session đã bị thu hồi | Từ chối | Phân biệt lỗi authentication/session với lỗi authorization |
| PE-05 | Thuộc tính resource tenant bị thiếu | DENY hoặc trạng thái không xác định được xử lý an toàn | MISSING_ATTRIBUTE, không tự coi hai tenant rỗng là khớp |
| PE-06 | Rule ALLOW và explicit DENY đều khớp với deny-overrides | DENY | Ghi rule DENY có hiệu lực, không nói chỉ ALLOW |
| PE-07 | ACL của object A hợp lệ, object B không | ALLOW cho A, DENY cho B | Giải thích theo resource/ACL cụ thể |
| PE-08 | Thay đổi ABAC hoặc policy theo thời gian | Theo snapshot hiệu lực | Revision/facts phải khớp thời điểm request |
| PE-09 | Policy mới thu hồi quyền nhưng cache còn ALLOW cũ | Phải DENY sau mốc hiệu lực | Không được sinh lý do DENY cho request thực tế ALLOW |
| PE-10 | PDP timeout hoặc lỗi thuộc tính | Không cấp quyền theo fail policy | Reason EVALUATION_ERROR, phân biệt với no-match |
| PE-11 | User ngoài tenant gọi API | DENY/404 theo quy định | Response không tiết lộ resource/tenant, log nội bộ đủ để điều tra |
| PE-12 | PDP ALLOW nhưng PEP bỏ sót hoặc trả dữ liệu trước check | FAIL kiểm thử bảo mật | Audit phải phản ánh cả decision và enforcement, không có side effect trái phép |

Ví dụ kiểm thử ý tưởng bằng TypeScript/Vitest (các adapter `fixture`, `api` và `audit` phụ thuộc dự án):

```ts
import { expect, it } from "vitest";

it("DENY xuyên tenant và giải thích đúng quyết định đã thực thi", async () => {
  const { viewer, invoiceB } = await fixture.viewerFromAInvoiceFromB();

  const response = await api.readInvoice(viewer, invoiceB.id);
  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain(invoiceB.privateContent);

  const event = await audit.byRequestId(response.requestId);
  expect(event.decision).toBe("DENY");
  expect(event.reasonCodes).toContain("TENANT_MISMATCH");
  expect(event.policyRevision).toBe(await fixture.activePolicyRevision());
  expect(event.enforcementResult).toBe("REJECTED");

  // Response public không công bố reason nội bộ hay tenant B.
  expect(response.body).not.toContain("TENANT_MISMATCH");
  expect(response.body).not.toContain(invoiceB.tenantId);
});
```

Một ca test khác phải làm nóng cache bằng ALLOW, sau đó thu hồi role hoặc thay policy, rồi kiểm tra mọi replica **sau mốc hiệu lực**. Nếu response vẫn ALLOW, log phải ghi nhận chính xác ALLOW cũ và bản policy/cache cũ để tạo bằng chứng điều tra; không được tính lại rồi báo DENY như thể đã chặn truy cập.

### Tiêu chí đánh giá chất lượng explanation

1. **Đúng với quyết định:** lý do phản ánh logic và dữ kiện thực sự được dùng, kể cả thứ tự ưu tiên rule.
2. **Có thể tái dựng:** liên kết request, policy revision, grant/ACL/context và thời điểm.
3. **Đủ để xử lý:** phân biệt thiếu role, khác tenant, hết hạn, thiếu dữ kiện và lỗi engine.
4. **An toàn khi công bố:** người xem chỉ nhận thông tin được phép biết; không lộ dữ liệu tài nguyên.
5. **Được kiểm thử:** có ca ALLOW, DENY, lỗi, nhiều rule, cache stale, tenant/object và side effect.

## 10. Bài tập thực hành: “Có role nhưng vẫn bị từ chối”

Trong hệ thống quản lý tài liệu đa tenant, user `linh` có role `document.editor` của tenant `alpha`. Người này gửi yêu cầu cập nhật `doc-17`. Audit ghi:

```json
{
  "request_id": "req-772",
  "action": "document.update",
  "subject_tenant": "alpha",
  "resource_tenant": "beta",
  "subject_roles": ["document.editor"],
  "resource_locked": true,
  "decision": "DENY",
  "policy_revision": "v8"
}
```

Policy v8 cho phép cập nhật khi chủ thể có role editor **trong tenant của tài liệu**, tài liệu không bị khóa; policy có default deny. User hỏi: “Tôi có role editor mà, sao vẫn bị chặn?”.

**Yêu cầu:**

1. Xác định ít nhất hai điều kiện không thỏa và giải thích vì sao role chưa đủ.
2. Viết bản giải thích có cấu trúc cho audit, nêu đúng policy revision và request ID.
3. Viết phản hồi an toàn cho user khi user chưa được phép biết tài liệu thuộc tenant nào.
4. Nếu hôm sau tài liệu chuyển sang tenant `alpha` và được mở khóa, có thể dùng dữ kiện hôm sau để giải thích `req-772` không? Vì sao?

**Gợi ý đáp án:**

- Có hai lý do nội bộ: `TENANT_MISMATCH` và `RESOURCE_LOCKED`. Quyền do role cấp vẫn bị ràng buộc bởi tenant và trạng thái tài nguyên.
- Bản ghi có `request_id=req-772`, `decision=DENY`, `policy_revision=v8`, `reason_codes=[TENANT_MISMATCH, RESOURCE_LOCKED]`, nguồn thuộc tính, thời điểm và kết quả PEP. Nếu policy có thứ tự ưu tiên lý do thì lưu theo đúng thứ tự được thiết kế.
- Phản hồi user chỉ cần “Bạn không có quyền sửa tài liệu này” hoặc `404` nếu chính sách quy định che sự tồn tại; không tiết lộ tenant `beta` hay trạng thái khóa nếu không được phép.
- **Không.** Dữ kiện ngày sau mô tả một ngữ cảnh khác. Muốn tái dựng `req-772` phải dùng snapshot hoặc phiên bản dữ kiện có hiệu lực khi request xảy ra.

## 11. Checklist triển khai trong hệ thống thực tế

- Xác định semantics của policy (default deny, explicit deny, kết hợp rule, lỗi/không áp dụng).
- Thiết kế output quyết định và reason code dùng **chung một lần đánh giá**; không để hai bản logic mâu thuẫn.
- Dùng subject, action, resource, context từ nguồn đáng tin cậy; gắn revision policy và facts khi cần.
- Đảm bảo RBAC, ABAC, ACL, tenant và token/session được xét đúng phạm vi.
- Chỉ hiển thị chi tiết giải thích theo quyền người xem; giữ response public tối thiểu và không lộ bí mật.
- Ghi nhận PDP decision **và** PEP enforcement, bao gồm side effect; audit có request ID và thời điểm.
- Kiểm thử thiếu dữ kiện, xung đột rule, permission cũ, rollback, cache, đa instance và lỗi PDP.

**Điểm cần nhớ:** Một policy explanation hữu ích phải **đúng với quyết định đã thực thi**, **dựa trên policy và dữ kiện thực tế tại thời điểm yêu cầu**, **có thể truy vết** và **không tiết lộ thông tin ngoài thẩm quyền**. Có câu giải thích nghe hợp lý chưa đủ nếu server vẫn cho phép truy cập trái chính sách hoặc log mô tả một quyết định khác với điều đã xảy ra.
