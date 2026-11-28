# Obligation (bổ sung 2): Nghĩa vụ bắt buộc khi thực thi chính sách phân quyền

Trong một hệ thống phân quyền, câu trả lời `Permit` hoặc `Deny` đôi khi chưa đủ. Một người dùng được phép đọc báo cáo nhưng hệ thống phải **che số định danh cá nhân** trước khi trả dữ liệu. Một quản trị viên có quyền xuất dữ liệu nhưng phải **hoàn thành xác minh bổ sung** và hệ thống phải **ghi nhận sự kiện kiểm toán**. Những việc bắt buộc đi kèm quyết định như vậy được gọi là **obligation**.

**Obligation** là chỉ thị mà bộ phận thực thi chính sách phải đáp ứng để quyết định phân quyền được áp dụng đúng ý nghĩa. Nó có thể quy định cách xử lý dữ liệu, điều kiện cần hoàn tất trước thao tác, bằng chứng phải tạo ra hoặc hành vi sau thao tác. Khi không thể thực hiện một nghĩa vụ bắt buộc, ứng dụng không được coi một `Permit` là quyền truy cập vô điều kiện.

Bài **Obligation (bổ sung 2)** thuộc chương **Policy language** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Bài đặt obligation trong mô hình **chủ thể – hành động – tài nguyên – ngữ cảnh**, phân biệt xác thực với quyết định cấp quyền, đồng thời kết nối RBAC, ABAC, quyền theo đối tượng/tenant, thực thi tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **decision**, **obligation**, **advice** và **điều kiện policy**; nhận biết lúc nào thiếu obligation dẫn đến truy cập sai.
2. Thiết kế ngôn ngữ policy biểu diễn nghĩa vụ có kiểu, tham số, thời điểm thực thi và cách xử lý khi thất bại.
3. Hiểu trách nhiệm của Policy Decision Point (PDP), Policy Enforcement Point (PEP) và các service thực thi nghĩa vụ.
4. Kết hợp nhiều nghĩa vụ từ RBAC, ABAC, ACL hoặc chính sách tenant mà không làm mất ràng buộc an ninh.
5. Hiện thực luồng API bảo đảm kiểm tra quyền và thực thi nghĩa vụ ở server, có tính đến transaction, audit, caching và thay đổi policy.
6. Kiểm thử cả **kết quả quyết định** lẫn **hành vi thực tế của obligation**.

## 1. Obligation khác điều kiện và lời khuyên như thế nào?

Xét yêu cầu xuất báo cáo:

```text
subject  = user:u_42, tenant=t_acme, role=report_analyst
action   = report:export
resource = report:r_17, tenant=t_acme, classification=restricted
context  = auth_assurance=mfa_verified, purpose=internal_audit
```

Policy có thể trả:

```text
Decision: Permit
Obligations:
  - mask columns [personal_email, national_id]
  - add watermark "internal - u_42"
  - persist an audit event before making the export available
```

Nếu hệ thống trả file gốc không che dữ liệu, việc xuất file **không tuân thủ policy**, dù biểu diễn decision là `Permit`.

| Khái niệm | Câu hỏi giải quyết | Ví dụ |
| --- | --- | --- |
| **Điều kiện policy (condition)** | Khi nào quy tắc áp dụng và có thể cho phép? | `subject.clearance >= resource.classification` |
| **Decision/effect** | Cho phép, từ chối hay không đánh giá được? | `Permit`, `Deny`, `Indeterminate` |
| **Obligation** | PEP **phải** làm gì nếu thực thi quyết định? | Che email trước khi trả dữ liệu |
| **Advice** | Hướng dẫn **không bắt buộc**, không làm thay đổi quyền nếu bị bỏ qua | Hiển thị lời nhắc “Dữ liệu nội bộ” |
| **Business workflow** | Bước nghiệp vụ diễn ra bên ngoài hoặc xung quanh việc quyết định quyền | Quy trình xin phê duyệt để được cấp role mới |

Một yêu cầu **phải có MFA** có thể được mô hình hóa thành **điều kiện ABAC**: chưa đủ mức xác thực thì `Deny` hoặc `Challenge` và yêu cầu tương tác để xác thực thêm. Một thiết kế khác biểu diễn `Permit` kèm obligation `verify_recent_mfa`; trong trường hợp này PEP **bắt buộc kiểm tra thành công trước thao tác**, và không thể hiểu `Permit` một cách độc lập. Cách biểu diễn nào cũng phải bảo đảm cùng một bất biến: **chưa đủ MFA thì chưa được thực hiện hành động**.

### 1.1. Obligation có thể gắn với Permit hoặc Deny

- Với `Permit`: `mask_fields`, `filter_rows`, `watermark`, `require_recent_mfa`, `audit_before_release` hoặc `set_response_header` khi header là một yêu cầu bảo mật.
- Với `Deny`: `audit_denied_attempt`, `notify_security` hoặc `increment_abuse_counter`.

Nếu nghĩa vụ gắn với `Deny` thất bại, hệ thống **vẫn không được cấp quyền**. Nó có thể ghi nhận sự cố audit bằng đường dự phòng, trả lỗi phù hợp hoặc kích hoạt cơ chế ứng cứu, nhưng việc không ghi log thành công không làm cho `Deny` biến thành `Permit`.

Không phải mọi hành động vận hành đều nên trở thành obligation: ghi metric hiệu năng thông thường hoặc hiển thị tooltip có thể là logic ứng dụng. Obligation nên dùng cho tác vụ mà **việc không thực hiện làm sai yêu cầu an ninh, dữ liệu hoặc tuân thủ của policy**.

## 2. Vai trò của PDP, PEP và dịch vụ thực thi

**PDP (Policy Decision Point)** đánh giá chính sách; **PEP (Policy Enforcement Point)** chặn hoặc cho phép thao tác ở đường xử lý thực tế; các **obligation handlers** thực hiện những nghĩa vụ PDP đưa ra.

```mermaid
sequenceDiagram
    participant U as Client
    participant API as PEP tại API
    participant PDP as Policy Decision Point
    participant H as Obligation handlers
    participant D as Data / audit store

    U->>API: GET /reports/r_17/export
    API->>API: Xác thực, xác định tenant từ ngữ cảnh tin cậy
    API->>PDP: subject, action, resource, context, revisions
    PDP-->>API: Permit + mask + watermark + audit
    API->>H: Kiểm tra và chuẩn bị nghĩa vụ
    H-->>API: Nghĩa vụ được hỗ trợ, đủ dữ kiện
    API->>D: Đọc dữ liệu trong tenant/scope đã kiểm tra
    API->>H: Che dữ liệu, gắn watermark
    API->>D: Ghi audit bắt buộc
    alt Mọi nghĩa vụ bắt buộc thành công
        API-->>U: Xuất nội dung đã bảo vệ
    else Nghĩa vụ không thực hiện được
        API-->>U: Từ chối thao tác / lỗi phù hợp
    end
```

Đối với API đọc/ghi, bước **thực thi nghĩa vụ phải nằm ở server**. Nếu API trả dữ liệu thô cho browser rồi mới yêu cầu browser che trường nhạy cảm, dữ liệu đã bị tiết lộ trước khi obligation được thực hiện. Tương tự, ẩn nút “Export” trong giao diện không thay thế kiểm tra quyền và obligation ở endpoint thật.

Một quyết định trả về có thể chứa mã chính sách và nghĩa vụ, nhưng **chỉ một service đã được tin cậy, có mã thực thi tương ứng** mới được xử lý chúng. PDP không nên trả một đoạn SQL hay script tùy ý để PEP chạy trực tiếp.

### 2.1. Ranh giới trách nhiệm

| Thành phần | Trách nhiệm |
| --- | --- |
| **PEP/API** | Xác thực request, gọi PDP, cưỡng chế `Permit/Deny`, kiểm tra obligation, ngăn response/action khi không đạt |
| **PDP** | Đánh giá policy trên dữ kiện tin cậy, trả effect, nghĩa vụ áp dụng, phiên bản policy và lý do |
| **PIP (Policy Information Point)** | Cung cấp thuộc tính subject, resource, tenant, môi trường cần cho PDP |
| **Obligation handler** | Thực hiện đúng loại nghĩa vụ đã cho phép: mask, watermark, audit, MFA... |
| **Data/service layer** | Truy vấn theo tenant/scope, bảo đảm dữ liệu được kiểm soát; không bỏ qua phân quyền khi gọi nội bộ |
| **Policy management** | Kiểm soát schema, phiên bản, quyền sửa policy, test và rollout |

PDP có thể chỉ trả quyết định `Permit` kèm danh sách nghĩa vụ; PEP cần bảo đảm tất cả nghĩa vụ **đã được hiểu, thực hiện đúng thứ tự và có kết quả kiểm chứng được**. Trường hợp nhận obligation không hỗ trợ hoặc dữ liệu bắt buộc bị thiếu phải xử lý **fail closed**.

## 3. Thiết kế obligation trong policy language

Không có một cú pháp duy nhất dùng cho mọi policy engine. Một số engine có khái niệm nghĩa vụ trực tiếp; với engine khác, ứng dụng phải định nghĩa một **hợp đồng response và bộ xử lý obligation** riêng.

Ví dụ một DSL giả định, dùng để mô tả ý nghĩa:

```text
policy "restricted-report-export" version "v7" {
  target:
    action == "report:export"
    resource.type == "report"
    subject.tenant_id == resource.tenant_id

  permit_when:
    has_role(subject, "report_analyst", resource.scope)
    AND context.purpose == "internal_audit"

  obligations_on_permit:
    require_recent_mfa(max_age_seconds=600)
    mask_fields(fields=["personal_email", "national_id"])
    watermark(template_id="internal_export")
    audit_before_release(event="report.exported")

  deny_otherwise
}
```

**Đây là ngôn ngữ minh họa**, không phải cú pháp có thể chạy trực tiếp trên một sản phẩm cụ thể. Trong triển khai thật, policy cần được parse, kiểm tra kiểu, biên dịch/đánh giá theo engine đã chọn và tạo response có schema ổn định.

### 3.1. Cấu trúc một obligation

Một obligation thường cần các thuộc tính:

| Trường | Mục đích |
| --- | --- |
| `id` | Định danh nghĩa vụ để audit và phát hiện trùng |
| `kind` | Loại xử lý được phép, ví dụ `mask_fields` hoặc `audit` |
| `stage` | Thực thi trước tác vụ, trước trả dữ liệu, lúc commit hoặc sau commit |
| `parameters` | Cấu hình có kiểu của nghĩa vụ |
| `applies_to_effect` | Nghĩa vụ gắn với `Permit` hay `Deny` |
| `required` hoặc đặc tính bắt buộc theo hợp đồng | Không được bỏ qua khi thiếu handler hoặc gặp lỗi |
| `policy_id`, `policy_revision` | Nguồn sinh nghĩa vụ để giải thích và tái hiện quyết định |

Ví dụ JSON response của một PDP:

```json
{
  "decision_id": "dec_7ca",
  "effect": "Permit",
  "policy_revision": "v7",
  "tenant_id": "t_acme",
  "reason_codes": ["ROLE_REPORT_ANALYST", "PURPOSE_ALLOWED"],
  "obligations": [
    {
      "id": "o_mfa",
      "kind": "require_recent_mfa",
      "stage": "before_action",
      "parameters": { "max_age_seconds": 600 }
    },
    {
      "id": "o_mask",
      "kind": "mask_fields",
      "stage": "before_release",
      "parameters": { "fields": ["personal_email", "national_id"] }
    },
    {
      "id": "o_watermark",
      "kind": "watermark",
      "stage": "before_release",
      "parameters": { "template_id": "internal_export" }
    },
    {
      "id": "o_audit",
      "kind": "audit_before_release",
      "stage": "before_release",
      "parameters": { "event_type": "report.export_attempted" }
    }
  ],
  "advice": [
    { "kind": "ui_notice", "message_code": "INTERNAL_DOCUMENT" }
  ]
}
```

Không gửi các thuộc tính bí mật của subject, JWT, cookie hoặc nội dung dữ liệu nhạy cảm vào obligation response nếu handler chỉ cần ID hay enum. Tham số `template_id` nên tham chiếu đến template đã được phê duyệt ở server, tránh trường hợp tenant admin đưa script tùy ý vào thông điệp watermark.

### 3.2. Schema và version

Policy language cần định nghĩa rõ:

- `kind` có nằm trong **allowlist** handler được hỗ trợ không?
- `parameters` có đúng kiểu, giới hạn kích thước và giá trị enum không?
- Có được áp dụng obligation loại này ở resource/action/tenant đang xét không?
- Phiên bản schema nào tương thích giữa PDP và PEP?
- Có nghĩa vụ nào phụ thuộc nghĩa vụ khác, và thứ tự xử lý ra sao?
- Nếu policy bổ sung obligation mới mà PEP cũ chưa hỗ trợ thì xử lý thế nào?

Với nghĩa vụ bắt buộc, câu trả lời an toàn cho trường hợp **PEP không hiểu obligation** là **không thực hiện action** và ghi nhận lỗi tương thích. Không được lặng lẽ bỏ qua một nghĩa vụ vì chưa triển khai handler.

## 4. Thời điểm thực thi nghĩa vụ

Không thể áp dụng cùng một quy tắc timing cho mọi loại obligation. Việc chọn giai đoạn sai có thể khiến dữ liệu đã bị lộ hoặc thao tác đã commit trước khi kiểm tra điều kiện bắt buộc.

| Giai đoạn | Ví dụ | Yêu cầu thiết kế |
| --- | --- | --- |
| **Trước hành động** (`before_action`) | Xác minh MFA đủ mới, kiểm tra phê duyệt, kiểm tra giới hạn quyền | Chưa đạt thì không cho bắt đầu tác vụ nhạy cảm |
| **Trong khi xử lý** (`during_action`) | Lọc hàng theo tenant, loại bỏ các trường cấm | Bảo đảm dữ liệu không được đọc/trả ngoài phạm vi quyền |
| **Trước khi trả dữ liệu** (`before_release`) | Mask, watermark, audit bắt buộc trước khi trả file | Không gửi byte dữ liệu nhạy cảm trước khi xử lý hoàn tất |
| **Cùng giao dịch** (`on_commit`) | Ghi bằng chứng audit/outbox đi cùng thay đổi quyền hoặc trạng thái | Tránh commit hành động nhạy cảm thiếu chứng cứ bắt buộc |
| **Sau commit** (`after_commit`) | Phát thông báo, chuyển audit đã commit tới SIEM | Dùng outbox/retry, kiểm soát tình trạng pending và lỗi xử lý |

### 4.1. Nghĩa vụ tiền điều kiện

Nếu chính sách yêu cầu MFA trong 10 phút gần nhất, cần dùng `auth_time` hoặc bằng chứng MFA đáng tin cậy từ hệ thống xác thực, **không nhận trường `mfa_verified=true` tự khai trong JSON request**. Khi bằng chứng không còn đủ mới, API không thực thi thao tác và có thể trả kết quả yêu cầu xác thực lại theo hợp đồng.

Đối với truy cập tài nguyên quan trọng, yêu cầu cấp phê duyệt có thể được kiểm tra qua một approval record riêng, có ID, phạm vi, thời hạn và người phê duyệt. Không thay nghĩa vụ đó bằng một checkbox trên client.

### 4.2. Nghĩa vụ biến đổi kết quả

Giả sử báo cáo gồm `name`, `email`, `national_id`, `amount`. Chính sách cho phép xuất, nhưng phải:

1. Loại các hàng nằm ngoài dự án/tenant mà subject được phép xem.
2. Che `email` và `national_id` trước khi tạo bản xuất.
3. Gắn watermark với định danh người dùng và thời điểm phù hợp.
4. Chỉ cung cấp file sau khi các bước bắt buộc thành công.

Lọc trường và lọc hàng phải được thực thi trong đường dữ liệu tin cậy; không gửi bản gốc rồi dùng CSS hoặc JavaScript ẩn dữ liệu ở browser. Với kết quả dạng stream, handler phải bảo đảm obligation được áp dụng cho từng phần **trước khi gửi phần đó**; nếu một điều kiện đòi hỏi xử lý toàn bộ file, phải tạo artifact tạm được bảo vệ trước khi công bố.

### 4.3. Nghĩa vụ sau commit và tính nhất quán

Không thể tạo giao dịch nguyên tử đơn giản giữa tất cả các thành phần, ví dụ cơ sở dữ liệu, kho lưu trữ file và hệ thống gửi email. Nếu nghĩa vụ là **ghi audit bắt buộc cho thao tác cấp role**, có thể ghi event và outbox **trong cùng transaction với role assignment**, rồi để worker đẩy bản ghi đến kho giám sát sau commit.

Nếu nghĩa vụ là **không được cấp file trước khi có bằng chứng kiểm toán**, việc chỉ gửi sự kiện vào queue sau khi đã trả URL tải file có thể chưa đáp ứng yêu cầu. Cần xác định rõ “ghi audit thành công” nghĩa là đã lưu bền vững ở đâu, trạng thái nào đủ điều kiện công bố file, cơ chế retry và cách xử lý job bị kẹt.

Với hệ thống dùng workflow, có thể tạo export job ở trạng thái `PENDING`, chạy masking/watermark, lưu audit bền vững rồi mới chuyển thành `READY`. Nếu một bước không đạt, giữ job ở `FAILED` hoặc `BLOCKED`, **không phát hành artifact chưa được bảo vệ**.

## 5. Kết hợp nhiều obligation từ các policy

Một yêu cầu có thể phù hợp nhiều quy tắc:

```text
RBAC: project_analyst -> Permit export
  obligation: audit_before_release

ABAC: report.classification=restricted -> Permit với điều kiện
  obligation: mask_fields(["personal_email"])

Tenant policy: t_acme yêu cầu watermark cho mọi export
  obligation: watermark("internal_export")
```

Nếu combining algorithm chọn `Permit`, **không được chỉ giữ obligation của rule Permit đầu tiên**. Cần quy tắc kết hợp nghĩa vụ rõ ràng và bảo toàn mọi ràng buộc bắt buộc tương ứng với quyết định cuối.

| Loại nghĩa vụ | Cách kết hợp gợi ý | Điểm cần kiểm tra |
| --- | --- | --- |
| `mask_fields` | Hợp của tập cột cần che (nếu đúng cùng schema và ý nghĩa) | Có trường hợp một rule yêu cầu xóa hẳn trường không? |
| `filter_rows` | Giao các tập hàng được phép/áp dụng tất cả điều kiện bắt buộc | Không được biến phép AND thành OR ngoài ý muốn |
| `max_export_rows` | Chọn hạn mức nhỏ hơn | Đơn vị và phạm vi tính quota có đồng nhất không? |
| `require_recent_mfa` | Chọn giới hạn tuổi xác minh chặt hơn | Dựa vào thời điểm và bằng chứng xác thực tin cậy |
| `audit` | Hợp nhất đúng event hoặc lưu đủ các event bắt buộc | Tránh ghi trùng hoặc bỏ thiếu loại sự kiện |
| `watermark` | Kết hợp theo chính sách template; hoặc báo không tương thích | Tránh ghi đè watermark bắt buộc |
| Hai nghĩa vụ không thể phối hợp | Không cho thực thi, phát cảnh báo conflict | Không được “chọn đại” nghĩa vụ dễ hơn |

### 5.1. Xung đột nghĩa vụ

Ví dụ policy A yêu cầu `export_format=csv`, policy B yêu cầu chỉ xuất PDF có watermark không thể nhúng vào CSV theo cơ chế hiện có. Nếu cả hai đều bắt buộc, PEP không được tự ý bỏ B rồi gửi CSV. Nó cần từ chối thao tác, yêu cầu đổi định dạng phù hợp hoặc báo lỗi cấu hình chính sách để quản trị viên xử lý.

Với nhiều policy, cần định nghĩa thuật toán kết hợp cả **effect** và **obligation**:

1. Đánh giá tất cả quy tắc áp dụng trên **cùng snapshot dữ kiện**.
2. Kết hợp `Permit/Deny/Indeterminate/NotApplicable` theo chính sách.
3. Chỉ lấy và xử lý các obligation phù hợp với **effect cuối cùng** và quy tắc combining đã chọn.
4. Kiểm tra xung đột, khả năng thực thi, thứ tự và sự phụ thuộc của obligations.
5. Chỉ thực thi hành động khi effect cho phép và mọi obligation bắt buộc của effect đó được đáp ứng.

Nếu kết quả cuối là `Deny`, không chạy các nghĩa vụ `Permit` như “xuất file rồi watermark”. Tuy vậy, obligation gắn với `Deny` như ghi log nỗ lực bị từ chối có thể vẫn phải được thực hiện.

### 5.2. Obligations và separation of duties

Một quy tắc `Permit` có thể kèm nghĩa vụ “phải có phê duyệt của người thứ hai”. Nhưng nếu người phê duyệt cũng là actor hoặc thuộc nhóm không được phép phê duyệt, chỉ kiểm tra sự tồn tại của `approval_id` là chưa đủ. Handler phải kiểm tra nội dung phê duyệt, ràng buộc tenant, người phê duyệt, thời hạn và nguyên tắc tách nhiệm vụ.

Không dùng obligation như đường tắt để bỏ qua chính sách. Một grant RBAC không tự trở nên hợp lệ nhờ ghi audit; **được phép hành động** và **hoàn tất nghĩa vụ sau khi được phép** là hai điều kiện độc lập, cùng cần được thỏa mãn.

## 6. Ví dụ thực thi ở server bằng TypeScript

Ví dụ dưới đây minh họa mô hình PEP: xác minh kết quả PDP, kiểm tra khả năng thực thi obligation và chỉ trả dữ liệu sau khi hoàn tất các nghĩa vụ bắt buộc. Đây là **mã giả có kiểu**, các hàm phụ thuộc vào thư viện và cơ sở dữ liệu thực tế.

```ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Obligation =
  | { kind: "require_recent_mfa"; maxAgeSeconds: number }
  | { kind: "mask_fields"; fields: string[] }
  | { kind: "watermark"; templateId: string }
  | { kind: "audit_before_release"; eventType: string };

type Decision = {
  effect: Effect;
  policyRevision: string;
  obligations: Obligation[];
  decisionId: string;
};

async function exportReport(
  actor: AuthenticatedActor,
  reportId: string
): Promise<ProtectedFile> {
  // Tenant/subject được rút từ phiên đã xác thực, không tin URL/body.
  const report = await reports.requireInTenant(reportId, actor.tenantId);
  const facts = await authzFacts.loadTrusted({
    actor, resource: report, action: "report:export"
  });
  const decision: Decision = await pdp.evaluate(facts);

  if (decision.effect === "Indeterminate") {
    throw new ServiceUnavailable("Không đánh giá được quyền");
  }
  if (decision.effect !== "Permit") {
    throw new Forbidden("Không được phép xuất báo cáo");
  }

  // Validate toàn bộ obligation trước khi đọc dữ liệu.
  // Handler chỉ được phép nhận kind/schema trong allowlist.
  const plan = validateAndCombineObligations(decision.obligations);
  if (!plan.supported || plan.hasConflicts) {
    throw new ServiceUnavailable("Không thực thi được policy");
  }

  if (plan.requireRecentMfa) {
    const assuranceOk = await identity.verifyRecentMfa({
      actor, maxAgeSeconds: plan.maxMfaAgeSeconds
    });
    if (!assuranceOk) {
      throw new StepUpRequired();
    }
  }

  // Lấy dữ liệu theo tenant/scope đã kiểm tra và dữ kiện còn hiệu lực.
  const rows = await reports.readAuthorizedRows(report, facts);
  const maskedRows = await maskingService.maskFields(rows, plan.maskFieldSet);
  const file = await renderExport(maskedRows);
  const protectedFile = plan.watermarkTemplateId
    ? await watermark(file, plan.watermarkTemplateId, actor.id)
    : file;

  // Nếu audit là nghĩa vụ bắt buộc, phải lưu bền vững trước trả file.
  if (plan.auditBeforeRelease) {
    await auditStore.appendDurably({
      eventType: plan.auditEventType,
      decisionId: decision.decisionId,
      policyRevision: decision.policyRevision,
      tenantId: actor.tenantId,
      actorId: actor.id,
      reportId: report.id,
      outcome: "export_prepared"
    });
  }

  // Sau điểm này tầng HTTP mới được phát nội dung đã bảo vệ.
  return protectedFile;
}
```

**Những giới hạn phải xử lý khi chuyển thành production:**

- Các hàm `validateAndCombineObligations`, `maskFields` và `watermark` cần có schema, allowlist, xử lý lỗi rõ và không chạy nội dung policy như mã thực thi.
- `readAuthorizedRows` phải áp dụng tenant/scope trong DB và tránh truy vấn theo dữ kiện từ client. Nếu quyền thay đổi giữa evaluation và đọc/ghi dữ liệu, cần cơ chế phiên bản/snapshot hoặc kiểm tra lại theo yêu cầu nhất quán (TOCTOU).
- Nếu việc gửi file là streaming, không cho các byte chưa mask/watermark đi ra trước khi obligation liên quan hoàn tất.
- Audit `export_prepared` trong ví dụ chứng minh file đã được chuẩn bị, **chưa chứng minh người dùng tải xong toàn bộ**. Nếu cần biết trạng thái tải, ghi thêm sự kiện tương ứng cho từng giai đoạn.
- Việc render file có thể tốn tài nguyên; cần timeout, giới hạn kích thước và dọn artifact tạm an toàn nếu obligation thất bại.
- Nếu nền tảng có nghĩa vụ ghi audit bắt buộc nhưng kho audit lỗi, không được tiếp tục trả file; báo lỗi hệ thống hoặc chuyển sang cơ chế phục hồi được phê duyệt.

### 6.1. Nghĩa vụ khi thao tác ghi trạng thái

Đối với `role_assignment.grant` hoặc `role_assignment.revoke`, obligation có thể yêu cầu **audit và phê duyệt bắt buộc**. Những bước này cần được tích hợp với transaction làm thay đổi quyền:

```text
1. Xác thực actor và tenant.
2. Kiểm tra actor có quyền grant/revoke role, ở đúng scope.
3. PDP trả Permit + obligations:
     require_approval(approval_id)
     audit_role_change
4. PEP xác minh approval hợp lệ trước khi ghi.
5. Trong cùng transaction:
     thay đổi role assignment,
     ghi audit event bất biến,
     ghi outbox event.
6. Commit rồi mới trả thành công.
7. Worker chuyển outbox tới SIEM/kho audit, có retry và dedup.
```

Nếu audit cùng transaction không thể ghi, rollback thao tác thay đổi role theo yêu cầu thiết kế. Khi worker chuyển bản ghi đến hệ thống phụ trợ thất bại, phải giám sát backlog/retry; không được ghi nhận rằng SIEM đã nhận nếu mới commit outbox.

## 7. Bảo mật obligation handler

Một obligation không chỉ là chuỗi cấu hình; khi handler thực thi, nó có thể ảnh hưởng dữ liệu và bảo mật. Những lỗi thường gặp:

| Lỗi | Rủi ro | Biện pháp |
| --- | --- | --- |
| Chỉ kiểm tra `effect=Permit` | Trả dữ liệu thô dù policy yêu cầu mask | Cưỡng chế mọi obligation trước khi công bố dữ liệu |
| Handler nằm ở browser | API đã tiết lộ dữ liệu trước khi mask | Thực thi tại PEP/service tin cậy |
| Bỏ qua obligation không biết | Client cũ vượt quy tắc mới | Schema/version + fail closed |
| Chạy script/SQL trực tiếp từ policy | Injection hoặc mở rộng khả năng thực thi mã | Handler đăng ký sẵn, tham số có kiểu và allowlist |
| Dùng tenant/subject do client gửi | Thực thi obligation với sai phạm vi | Lấy tenant và identity từ nguồn xác thực |
| Cache `Permit` không kèm obligation | Lần cache hit bỏ mask/audit | Cache toàn bộ decision/obligations và thực thi mỗi request |
| Ghi audit chỉ sau khi file đã trả | Có thể thất bại và không thể thu hồi dữ liệu đã tiết lộ | Xác định mốc durability trước công bố |
| Nghĩa vụ ngoài transaction không có retry | Mất bằng chứng audit khi process crash | Transaction/outbox hoặc workflow bền vững |
| Kết hợp obligations sai | Bỏ lọt rule hạn chế hơn | Kiểm tra xung đột, gộp theo phép hạn chế tương ứng |
| Chấp nhận thuộc tính ABAC đã cũ | MFA hết hạn hoặc resource đổi trạng thái | Dữ kiện đủ mới, revision, TOCTOU guard |

### 7.1. Cô lập tenant và cấp đối tượng

Nếu tenant `t_red` yêu cầu watermark riêng còn `t_blue` yêu cầu masking khác, policy trả về từ `t_red` không được dùng để xử lý report của `t_blue`. Cache key và obligation response phải ràng buộc tenant, action, resource, policy revision và các thuộc tính ảnh hưởng quyết định.

Khi handler ghi audit, tạo artifact hoặc phát thông báo, nó cũng phải mang **tenant từ ngữ cảnh tin cậy** để không lưu/xuất dữ liệu sang kho của tenant khác. Một quyết định `Permit` cho `report:r_17` không bao hàm quyền truy xuất mọi report cùng loại.

### 7.2. Quyền sửa nghĩa vụ

Chính sách tenant có thể bổ sung masking, watermark hoặc audit nhưng không được tự xóa nghĩa vụ bắt buộc của nền tảng. Quyền sửa `policy language`, đăng ký handler và cấu hình routing audit cần được phân quyền riêng. Với thay đổi nhạy cảm, nên review, kiểm thử và ghi audit ai đã thay đổi policy, phiên bản nào, hiệu lực từ lúc nào.

## 8. Versioning, caching và quan sát

Policy revision `v7` có thể trả `Permit + mask_fields(email)`, trong khi `v8` trả `Permit + mask_fields(email, national_id)`. Nếu cache chỉ lưu `allow=true`, một cache hit sau rollout sẽ bỏ qua masking mới.

Khi cache decision, cần:

1. Gắn decision với tenant, principal, action, resource, context và **các revision liên quan**.
2. Lưu **toàn bộ obligations áp dụng** hoặc bảo đảm chúng được tính lại chính xác cho mỗi request.
3. Tôn trọng thời hạn của MFA, clearance, resource status và các điều kiện ABAC.
4. Vô hiệu hóa/đổi version key sau thay đổi policy hoặc role assignment, đồng thời xét độ trễ cập nhật phiên bản.
5. Không cache tác dụng phụ: việc đã ghi audit ở request trước **không** thay thế audit bắt buộc cho request sau.

Chỉ đưa `policyRevision` vào key chưa bảo đảm kết quả mới đúng nếu service lấy revision từ replica đã cũ. Đối với hành động nhạy cảm, phải có nguồn phiên bản đủ nhất quán hoặc đánh giá trực tiếp khi không chắc chắn.

### 8.1. Audit một quyết định có nghĩa vụ

Một bản ghi kiểm toán nên đủ để trả lời **quyết định nào được đưa ra** và **nghĩa vụ nào thật sự được thực hiện**:

```json
{
  "request_id": "req_912",
  "decision_id": "dec_7ca",
  "tenant_id": "t_acme",
  "actor_id": "u_42",
  "action": "report:export",
  "resource_ref": "report:r_17",
  "policy_revision": "v7",
  "effect": "Permit",
  "obligation_results": [
    { "id": "o_mfa", "status": "fulfilled" },
    { "id": "o_mask", "status": "fulfilled" },
    { "id": "o_watermark", "status": "fulfilled" },
    { "id": "o_audit", "status": "fulfilled" }
  ],
  "enforcement_outcome": "export_prepared"
}
```

Không ghi raw token, password, thông tin MFA bí mật, dữ liệu cá nhân gốc hoặc toàn bộ nội dung báo cáo vào log. Lưu mã định danh, phiên bản, reason code và trạng thái thực thi là đủ cho nhiều trường hợp điều tra. Audit log cũng phải được giới hạn quyền đọc theo tenant và vai trò kiểm toán.

### 8.2. Chỉ số giám sát hữu ích

- `authz_obligation_total` theo loại, effect và policy version.
- `authz_obligation_failure_total` theo nguyên nhân: unsupported, timeout, conflict, dependency unavailable.
- `authz_obligation_duration_ms` (p95/p99) để phát hiện handler chậm.
- `authz_decision_permit_but_blocked_total` khi PDP trả Permit nhưng nghĩa vụ thất bại.
- `authz_policy_version_mismatch_total` khi PDP/PEP khác schema hoặc phiên bản.
- `authz_audit_outbox_backlog` và số job xuất dữ liệu chưa công bố do chờ nghĩa vụ.

Nếu tỉ lệ `Permit` tăng còn tỉ lệ masking thành công giảm, phải xem đây là tín hiệu an ninh, không đơn thuần là vấn đề tính năng.

## 9. Ma trận kiểm thử obligation

Kiểm thử phải kiểm tra **quyền thực tế và dữ liệu thực sự trả về**, ngoài những field do PDP trả:

| Tình huống | Quyết định mong đợi | Điều cần xác minh |
| --- | --- | --- |
| Analyst hợp lệ xuất report restricted | Permit kèm mask, watermark, audit | File không chứa dữ liệu gốc ở các trường cấm; có watermark và audit |
| User chưa có MFA đủ mới | Không được thực thi trước step-up | Endpoint không trả file hoặc tạo export hoàn tất |
| PDP trả Permit với kind không được hỗ trợ | Không thực thi | Trả lỗi thích hợp, có cảnh báo schema/policy |
| Hai Permit yêu cầu masking khác nhau | Permit kèm tập masking kết hợp hợp lệ | Mọi field cần che đều bị che |
| Hai obligation mâu thuẫn | Không thực thi | Có reason code conflict và không có file chưa bảo vệ |
| Handler watermark gặp lỗi | Không phát artifact | Không trả file thô |
| Audit store lỗi trước công bố | Không công bố nếu audit là bắt buộc | Không đánh dấu export thành công giả |
| Cùng decision được cache cho hai request | Decision có thể hit nhưng obligation vẫn chạy mỗi lần | Có hai sự kiện audit nếu policy yêu cầu theo request |
| Role bị revoke hoặc classification đổi | Đánh giá lại trên dữ kiện đủ mới | Không dùng `Permit`/obligation cũ để tiết lộ dữ liệu |
| User đổi resource ID sang report tenant khác | Deny hoặc không lộ sự tồn tại của resource | Không tra dữ liệu hoặc thực thi nghĩa vụ sang tenant đích |
| PEP nhận obligations của policy revision mới | Khả năng tương thích được kiểm tra | Không bỏ nghĩa vụ do version mismatch |
| Quy trình xuất chạy qua worker bất đồng bộ | Chỉ phát hành sau khi các nghĩa vụ thành công | Job `READY` không thể chứa artifact chưa mask |

### 9.1. Kiểm thử thuộc tính bất biến

Một số security invariants:

1. **No bypass:** một action có nghĩa vụ bắt buộc không được hoàn tất nếu handler thất bại hoặc không tồn tại.
2. **Tenant isolation:** obligation không đọc/ghi dữ liệu thuộc tenant khác ngoài quyền đã được cấp rõ.
3. **No leak before transform:** dữ liệu chưa che hoặc chưa lọc không rời khỏi trust boundary.
4. **No stale obligation:** policy mới yêu cầu che thêm trường thì cache decision cũ không được làm mất nghĩa vụ đó ngoài cam kết nhất quán.
5. **Deny remains deny:** thất bại của obligation gắn với `Deny` không cho phép action.
6. **Deterministic combination:** cùng snapshot policy và input cho cùng quyết định và tập nghĩa vụ, không phụ thuộc thứ tự không được định nghĩa.
7. **Durable evidence:** các thao tác yêu cầu audit trong transaction không được commit trạng thái trái yêu cầu nếu không có bản ghi tương ứng.

Ví dụ pseudo-test:

```ts
test("không trả dữ liệu nếu masking bắt buộc thất bại", async () => {
  pdp.evaluate.mockResolvedValue({
    effect: "Permit",
    policyRevision: "v7",
    decisionId: "dec_1",
    obligations: [
      { kind: "mask_fields", fields: ["national_id"] }
    ]
  });
  maskingService.failNext(new Error("MASK_HANDLER_DOWN"));

  await expect(exportReport(actor, "r_17")).rejects.toThrow();
  expect(httpResponse.wasSent()).toBe(false);
});

test("cache hit vẫn phải thực thi audit mỗi request", async () => {
  await api.exportReport(actor, "r_17");
  await api.exportReport(actor, "r_17");
  expect(auditStore.countByType("report.export_attempted")).toBe(2);
});
```

Các hàm test trên chỉ minh họa cách diễn đạt ý định; trong test tích hợp thực, nên kiểm tra response, quyền đọc file, nội dung đã mask/watermark và bản ghi audit bền vững, kể cả khi request đồng thời hoặc worker bị lỗi.

## 10. Bài tập tình huống

Một SaaS có tenant `t_red` và `t_blue`. User `u_9` thuộc `t_red`, có role `report_analyst` và muốn xuất báo cáo `report_A` của tenant mình. Policy nền tảng bắt buộc che `national_id`, policy `t_red` bắt buộc watermark, còn policy ABAC yêu cầu MFA trong 10 phút gần nhất. API được thiết kế để tạo file rồi mới gửi về cho user.

Hãy phân tích:

1. User đã có MFA hợp lệ, PDP trả `Permit` và ba obligations; xử lý theo thứ tự nào?
2. Handler mask thất bại, nhưng file gốc đã tạo xong; API được trả file đó không?
3. Một request khác dùng `reportId` trỏ đến `report_B` ở `t_blue`; có thể tái dùng decision của `report_A` không?
4. Deployment policy mới thêm `mask_fields(personal_email)` nhưng một API instance cũ không biết obligation này; phải làm gì?
5. Hệ thống dùng cache cho decision `Permit`; request thứ hai đã cache hit thì có cần ghi audit nữa không?

**Đáp án tham khảo:** (1) Server xác thực và xác định tenant, kiểm tra grant/role/context, PDP quyết định, PEP kiểm tra handler và MFA, đọc dữ liệu đúng scope, mask, watermark, lưu audit bắt buộc rồi mới phát file; (2) **không** được trả file gốc, phải dọn bản tạm và báo lỗi; (3) **không**, resource và tenant khác nên cần xác thực/phân quyền riêng, chặn truy cập chéo tenant; (4) không bỏ qua nghĩa vụ, phải fail closed hoặc rollout PEP tương thích trước; (5) có, nếu policy yêu cầu audit cho **mỗi lần xuất**, mỗi request phải tạo bằng chứng riêng, cache chỉ được tái dùng quyết định hợp lệ.

## 11. Ghi nhớ

Obligation là **phần bắt buộc của việc thực thi một quyết định phân quyền**, đặc biệt khi `Permit` đi kèm masking, watermark, MFA, phê duyệt hoặc audit. Policy language cần biểu diễn rõ loại nghĩa vụ, tham số, điều kiện áp dụng, giai đoạn và cách xử lý xung đột. PDP đưa ra quyết định; PEP tại server phải kiểm tra và thực thi đầy đủ các nghĩa vụ trước khi cho hành động hoặc dữ liệu vượt qua ranh giới bảo mật. Khi không thể thực thi nghĩa vụ bắt buộc, phải chặn thao tác theo chính sách, bảo vệ ranh giới tenant và lưu chứng cứ phù hợp. Obligation phải được xét cùng RBAC, ABAC, ACL, policy revision và kiểm thử thực tế để tránh tạo ra quyền truy cập mà chính sách chưa từng cho phép.
