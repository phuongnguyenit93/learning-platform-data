# Audit SOD violation — Kiểm toán vi phạm phân tách nhiệm vụ

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền trả lời: **chủ thể (subject)** có được thực hiện **hành động (action)** trên **tài nguyên (resource)**, trong **ngữ cảnh (context)** hiện tại hay không? Cơ chế **Separation of Duties (SoD, phân tách nhiệm vụ)** bổ sung một câu hỏi quan trọng: **những hành động liên quan trong cùng quy trình có được thực hiện bởi các chủ thể độc lập theo chính sách hay không?**

Bài **Audit SOD violation** thuộc chương **Separation of duties** tập trung vào việc thiết kế bằng chứng, **phát hiện, phân loại, điều tra và kiểm thử vi phạm SoD**. Đây không chỉ là bài về chặn một người “tự duyệt yêu cầu của mình”; hệ thống còn phải chứng minh việc chặn có hiệu lực, phát hiện các đường đi không được chặn, và giải thích được quyết định tại thời điểm xảy ra.

> **Nguyên tắc trọng tâm:** **Một lần cố thực hiện thao tác bị SoD từ chối** khác với **một vi phạm SoD đã được thực thi**. Audit phải ghi cả *quyết định* lẫn *kết quả thực tế*; không đánh dấu “vi phạm đã xảy ra” chỉ vì caller gửi request trái quyền, và không tuyên bố “an toàn” chỉ vì API trả HTTP `403`.

## 1. SoD là gì, kiểm toán SoD nhằm trả lời điều gì?

SoD giảm rủi ro một principal tự mình kiểm soát toàn bộ các bước nhạy cảm, ví dụ:

- Người **tạo yêu cầu hoàn tiền** không tự **phê duyệt** yêu cầu đó.
- Người **đề xuất thay đổi policy** không tự **phê duyệt và áp dụng** thay đổi.
- Người **tạo lệnh thanh toán** khác với người **xác nhận thực hiện**.
- Người **quản lý đặc quyền** không thể tùy ý **xóa bằng chứng audit** của chính mình.
- Người **đề nghị cấp quyền admin** không tự **duyệt** quyền đó.

Một chính sách SoD cần trả lời:

| Câu hỏi | Thông tin phải có |
| --- | --- |
| Ai thực hiện từng bước? | Principal đã xác thực, và nếu có, người thực sự đứng sau delegation/impersonation |
| Bước nào? | Action chuẩn hóa, sự kiện nghiệp vụ cụ thể |
| Trên đối tượng nào? | Resource ID, **tenant thật**, workflow run/cycle ID |
| Khi nào? | Thời điểm quyết định và thời điểm commit, phiên bản policy có hiệu lực |
| Quyền tại thời điểm đó? | Membership, role assignment, ACL, policy/context đáng tin |
| Hệ thống đã cho phép? | Quyết định `Permit`/`Deny`/`NotApplicable`/`Indeterminate` |
| Điều gì thật sự xảy ra? | `BLOCKED`, `COMMITTED`, `ROLLED_BACK`, `PENDING`, job executed |
| Quy tắc nào bị vi phạm? | Rule ID, phiên bản, cặp hành động và các actor xung đột |

Chỉ lưu `actorId` và HTTP status trong access log là **không đủ** để trả lời toàn bộ câu hỏi trên.

## 2. Static SoD, dynamic SoD và cách kiểm toán khác nhau

### Static Separation of Duties (SSD)

SSD ngăn một người **đồng thời được gán** hai role xung đột trong một phạm vi xác định. Ví dụ: cùng một principal không được vừa là `vendor_creator` vừa là `vendor_payment_approver` trong cùng tenant.

```text
SSD-RULE-01:
  FOR EACH principal AND tenant:
    NOT (role:vendor_creator AND role:vendor_payment_approver)
```

Audit SSD thường so sánh **role assignments có hiệu lực theo thời gian**: được cấp từ khi nào, hết hạn/lúc revoke khi nào, role có scope tenant/project nào và các khoảng hiệu lực có **chồng lấn** hay không. Không thể chỉ nhìn bảng role hiện tại rồi khẳng định không từng có xung đột.

### Dynamic Separation of Duties (DSD)

DSD cho phép một người có nhiều năng lực hoặc role, nhưng ngăn họ **sử dụng các hành động xung đột trên cùng workflow/object**.

```text
DSD-RULE-01:
  requester(refund) != approver(refund)
```

Trong DSD, actor có thể được gán cả role requester và approver trên tenant, nhưng **không được duyệt đúng yêu cầu do mình lập**. Vì vậy cần audit theo **workflow instance** thay vì chỉ đánh giá role.

### Kết hợp SSD và DSD

| Chính sách | Khi nào kiểm tra | Bằng chứng audit |
| --- | --- | --- |
| **SSD** | Khi cấp/sửa/revoke role và trong kiểm tra định kỳ | Role, principal, scope, hiệu lực từ–đến, action cấp quyền |
| **DSD** | Trước mỗi bước workflow và khi đối chiếu hậu kiểm | Requester, approver, executor, workflow run, action/outcome |
| **RBAC/ABAC bổ sung** | Tại từng request | Role đúng tenant, object, context, MFA, amount, trạng thái |
| **Phê duyệt kép** | Khi cần đạt số người độc lập | Danh sách approver phân biệt, số phiếu và thứ tự |

SSD không thay thế DSD: không có hai role xung đột vẫn có thể xảy ra tự phê duyệt nếu một role được thiết kế quá rộng. DSD không thay thế SSD khi tổ chức yêu cầu hai trách nhiệm **không bao giờ** nằm cùng một người.

## 3. Phân biệt ba loại bằng chứng: attempt, decision, execution

Một audit tốt không gộp mọi thứ thành một cờ `sodViolation=true`.

| Loại sự kiện | Điều được chứng minh | Ví dụ |
| --- | --- | --- |
| **Attempt** | Actor đã yêu cầu thực hiện action | Alice gửi `refund:approve` trên refund do Alice tạo |
| **Authorization decision** | PEP/PDP đã quyết định theo dữ liệu được kiểm tra | `Deny: SOD_SELF_APPROVAL` |
| **Business outcome** | Nghiệp vụ hoặc side effect có xảy ra không | `BLOCKED`, không có approval/transfer/job |
| **Detective finding** | Bộ kiểm toán kết luận có dấu hiệu hoặc vi phạm dựa trên bằng chứng | `CONFIRMED_SOD_VIOLATION` nếu cùng người request và approve đều đã commit |

### Ba trạng thái kết luận nên phân biệt

1. **PREVENTED_ATTEMPT:** hành động trái SoD đã bị chặn **trước side effect**. Đây là một tín hiệu đáng theo dõi, nhưng **không** phải bằng chứng kiểm soát đã bị vượt.
2. **CONFIRMED_VIOLATION:** đã có nghiệp vụ commit trái rule và nguồn bằng chứng đủ tin cậy để xác nhận.
3. **INCONCLUSIVE / EVIDENCE_GAP:** thiếu log, thiếu actor gốc, không đối chiếu được workflow run hoặc dữ liệu trái nhau. **Không được tự đổi thành “không có vi phạm”.**

Một request `403` nhưng DB đã ghi approval phải được điều tra như **side effect trái quyền**, không phải đơn thuần attempt đã chặn. Ngược lại, một cảnh báo vì nhiều lần bị `Deny` không có nghĩa nhiều giao dịch bất hợp lệ đã hoàn tất.

## 4. Ví dụ xuyên suốt: yêu cầu hoàn tiền ba bước

Giả sử nền tảng bán hàng phục vụ hai tenant `org_a` và `org_b`. Một yêu cầu hoàn tiền có workflow:

```mermaid
flowchart LR
    A["REQUESTED: Tạo yêu cầu"] --> B["APPROVED: Phê duyệt"]
    B --> C["EXECUTED: Thực hiện hoàn tiền"]
    A -->|"Reject/cancel hợp lệ"| X["CANCELLED"]
    B -->|"Reject trước khi execute"| X
```

Chính sách **minh họa** cho tenant, không phải một ngưỡng pháp lý:

- Mọi yêu cầu: người **request** phải **khác** người **approve**.
- Yêu cầu có giá trị **từ 50.000.000 VND trở lên**: **requester, approver và executor phải là ba người khác nhau**.
- Yêu cầu thấp hơn ngưỡng: executor có thể trùng approver nếu sản phẩm chủ động cho phép; executor **vẫn phải khác requester** theo policy này.
- Người approve cần permission `refund:approve` trong **tenant thật của refund**, đủ hạn mức và không có explicit deny; executor cần `refund:execute`.
- Approval/execute chỉ hợp lệ theo trạng thái hiện hành; action không được vượt tenant, object, hạn mức hoặc các điều kiện ABAC.

### Ma trận actor

| Requester | Approver | Executor | Số tiền | Kết quả SoD |
| --- | --- | --- | ---: | --- |
| Alice | Bob | Minh | 80.000.000 VND | Hợp lệ nếu quyền và điều kiện khác đủ |
| Alice | Alice | Minh | 80.000.000 VND | Vi phạm self-approval |
| Alice | Bob | Alice | 80.000.000 VND | Vi phạm requester = executor |
| Alice | Bob | Bob | 80.000.000 VND | Vi phạm quy tắc ba người |
| Alice | Bob | Bob | 2.000.000 VND | Có thể hợp lệ theo quy tắc hai người |
| Alice | Alice | Alice | 2.000.000 VND | Vi phạm self-approval |

**SoD không cấp permission:** bảng chỉ đánh giá sự độc lập của actor. Giao dịch còn cần đúng role, tenant, resource, trạng thái và ngữ cảnh. Ba người khác nhau nhưng một người không có quyền `refund:approve` thì vẫn phải bị từ chối.

## 5. Định danh actor thật: không chỉ `userId` trên request

Một lỗi kiểm toán phổ biến là so sánh `request.body.requestedBy` và `request.body.approvedBy`. Những trường đó có thể do caller tự điền, nên **không đủ tin cậy**.

**Nguồn actor phải do server xác minh** từ phiên hoặc workload identity, ví dụ:

- Principal ID từ cơ chế authentication đã kiểm tra issuer, audience, expiry và session.
- Effective human/actor ID nếu hành động có **on-behalf-of**, delegation hoặc impersonation hợp lệ.
- Workload identity và actor được đại diện **cùng lúc** khi một service thực hiện nghiệp vụ thay người dùng.
- Tenant membership và role assignment **tại thời điểm action**, từ nguồn server đáng tin.
- Quan hệ giữa tài khoản con/alias và cùng cá nhân **nếu chính sách SoD yêu cầu độc lập theo con người**, không chỉ khác tài khoản.

Ví dụ Alice có hai tài khoản `alice_work` và `alice_admin`. Nếu rule yêu cầu **hai người độc lập**, việc so hai account ID khác nhau có thể tạo false negative. Cần một định danh người được tổ chức xác minh hoặc một quy trình kiểm soát xung đột phù hợp; **không dùng email hiển thị trùng nhau làm bằng chứng duy nhất**.

### Kiểm soát impersonation

Một support operator dùng chức năng “impersonate Alice” phải ghi **cả operator thật** và **principal đang được đại diện**. Với yêu cầu độc lập hai người, policy cần quyết định rõ so sánh theo **effective human actor**, theo cả hai, hay cấm impersonation tại bước phê duyệt nhạy cảm.

Một service account tên `svc_refund_worker` thực thi hoàn tiền sau phê duyệt không nhất thiết là “người thứ ba độc lập”. Nếu đó chỉ là công cụ thực thi của approver, cần xét **người ra quyết định thực tế** và loại action: automatic execution có thể là một workflow khác với quy tắc ba người của ví dụ.

## 6. Tenant và workflow run phải được ràng buộc trong mọi event

Các event chỉ có `resourceId=refund_17` có thể mơ hồ nếu ID lặp giữa tenant hoặc giao dịch được mở lại.

Nên có:

```text
tenant_id             = org_a             (tenant thật do DB xác minh)
resource_type         = refund
resource_id           = refund_17
workflow_run_id       = run_2026_008      (immutable cho chu kỳ này)
action                = refund:approve
actor_id              = user_bob
effective_human_id    = human_bob
policy_id             = SOD-REFUND-01
policy_version        = 3
```

**Workflow run** hoặc **cycle ID** giúp phân biệt:

- Yêu cầu được tạo, từ chối rồi tạo lại.
- Approval được thu hồi và cần approve lại.
- Cùng một resource được xử lý nhiều lần qua workflow.
- Action được retry hoặc replay bằng cùng idempotency key.

Không được ghép một `request` của chu kỳ trước với `approve` của chu kỳ sau rồi kết luận sai. Nếu policy tính theo toàn bộ lịch sử resource thay vì một run, phải định nghĩa rõ và sử dụng một khóa tương quan khác.

## 7. Xây dựng hợp đồng audit event đáng tin

Mỗi bước cần event có cấu trúc và provenance, không chỉ một dòng text:

```json
{
  "eventId": "evt_5142",
  "requestId": "req_908",
  "workflowRunId": "run_2026_008",
  "tenantId": "org_a",
  "resourceType": "refund",
  "resourceId": "refund_17",
  "action": "refund:approve",
  "actor": {
    "authenticatedPrincipalId": "user_bob",
    "effectiveHumanId": "human_bob",
    "principalType": "user",
    "onBehalfOfId": null
  },
  "policy": {
    "id": "SOD-REFUND-01",
    "version": "3",
    "decisionEffect": "Permit",
    "decisionReason": "DIFFERENT_FROM_REQUESTER"
  },
  "resourceContext": {
    "amountVnd": 80000000,
    "currency": "VND",
    "stateBefore": "REQUESTED",
    "stateAfter": "APPROVED",
    "authzVersion": 12
  },
  "enforcementOutcome": "COMMITTED",
  "occurredAt": "2026-11-28T08:07:00Z",
  "recordedAt": "2026-11-28T08:07:01Z",
  "schemaVersion": 1
}
```

Đây là **dữ liệu minh họa**. `amountVnd` biểu diễn số tiền nguyên bằng VND, đúng với ngưỡng `50000000` của chính sách giả định. Hệ thống nhiều loại tiền phải sử dụng **currency, đơn vị và quy tắc quy đổi/so ngưỡng thống nhất** trước khi đánh giá; không lấy một con số của currency khác để so trực tiếp với ngưỡng VND. Nếu currency/amount là điều kiện SoD, nên ghi snapshot có thẩm quyền tại thời điểm quyết định; không đọc số tiền hiện tại rồi giả định nó giống số tiền quá khứ.

### Những field không thể thiếu

| Nhóm | Field gợi ý | Lý do |
| --- | --- | --- |
| Correlation | `eventId`, `requestId`, `workflowRunId` | Ghép đúng quy trình và tránh đếm trùng |
| Subject | `authenticatedPrincipalId`, `effectiveHumanId` | Phân biệt account/workload và con người |
| Scope | `tenantId`, `resourceType`, `resourceId` | Không trộn tenant, object hay workflow |
| Permission | `action`, `policyId`/`policyVersion` | Biết quy tắc nào áp dụng tại thời điểm đó |
| Decision | `decisionEffect`, `decisionReason` | Phân biệt Permit/Deny/Indeterminate |
| Outcome | `enforcementOutcome`, `stateBefore`/`stateAfter` | Xác định side effect đã commit hay chưa |
| Time/order | `occurredAt`, `recordedAt`, sequence/transaction ID | Không suy thứ tự chỉ từ thời gian nhận log |
| Evidence | role/grant revision, approval ID, consistency token | Giải thích actor đã được phép và quan hệ tại lúc đó |

**Không ghi** access token, cookie, mật khẩu, nội dung yêu cầu hoàn tiền, số tài khoản, secret hoặc thông tin cá nhân không cần thiết. Audit có thể ghi **định danh tối thiểu** và tham chiếu tới bản chứng cứ được kiểm soát quyền; chỉ những reviewer có nhiệm vụ mới được xem chi tiết.

## 8. Chặn vi phạm tại PEP và phát hiện hậu kiểm là hai lớp khác nhau

```mermaid
flowchart TD
    A["Client/workload yêu cầu approve hoặc execute"] --> B["PEP xác thực actor"]
    B --> C["PIP tải refund, tenant, workflow, actor các bước trước"]
    C --> D{"Snapshot/quan hệ đủ và đáng tin?"}
    D -->|"Không"| I["Indeterminate, không thực thi"]
    D -->|"Có"| E["PDP kiểm tra RBAC/ABAC/object + SoD rule"]
    E -->|"Deny"| F["Blocked attempt + audit"]
    E -->|"Permit"| G["Transaction guard + commit"]
    G --> H["Ghi outcome/outbox đáng tin"]
    H --> J["Detector đối chiếu event với DB/workflow"]
    F --> J
    J --> K{"Kết luận bằng chứng?"}
    K -->|"Blocked"| L["PREVENTED_ATTEMPT"]
    K -->|"Đã commit trái rule"| M["CONFIRMED_VIOLATION"]
    K -->|"Thiếu/mâu thuẫn"| N["INCONCLUSIVE"]
```

**Preventive control:** server PEP không cho principal tự approve, không tạo job hoặc cập nhật DB nếu `Deny`. **Detective control:** công cụ audit độc lập kiểm tra event và trạng thái thực tế, phát hiện đường bypass như route cũ, import, job worker, quyền admin ngầm hoặc lỗi cạnh tranh.

Không dùng “đã có audit” làm lý do bỏ preventive authorization; hậu kiểm chỉ phát hiện sau khi có thể đã xảy ra mất mát.

## 9. Quy tắc nhận diện vi phạm: trạng thái thực tế và actor độc lập

Với `SOD-REFUND-01` minh họa:

| Rule | Bước bị kiểm | Điều kiện cấm | Mức độ rủi ro gợi ý |
| --- | --- | --- | --- |
| `SOD-REFUND-01A` | Approve | effective requester = effective approver | Cao |
| `SOD-REFUND-01B` | Execute | effective executor = effective requester | Cao |
| `SOD-REFUND-01C` | Execute, amount ≥ 50 triệu VND | effective executor = effective approver | Cao |
| `SOD-REFUND-01D` | Bất kỳ | action ở tenant khác actor có quyền | Tenant-boundary, có thể nghiêm trọng |
| `SOD-REFUND-01E` | Bất kỳ | Thiếu event/actor/decision bắt buộc | Chưa kết luận; điều tra thiếu bằng chứng |

**Severity không thay kết luận.** “High” là phân loại nội bộ ví dụ; tổ chức phải chấm theo thiệt hại, tài sản, khả năng hồi phục, mức độ lặp lại và yêu cầu tuân thủ thực tế.

### Ngữ cảnh thời gian

Role/restriction có thể đổi sau action. Detective audit cần:

- **Policy version có hiệu lực lúc action**, không chỉ policy hiện tại.
- Role assignment/membership/grant **tại thời điểm** quyết định hoặc bản snapshot/phiên bản đáng tin.
- Amount, currency, tenant, workflow state **lúc commit**, không bị ghi đè bởi sửa đổi về sau.
- Khoảng thời gian hiệu lực chính xác: `validFrom`, `validTo`, expiry, revoke và event ordering.
- Lịch sử delegation, impersonation và principal identity binding.

Nếu không truy xuất được lịch sử, hãy tạo finding **EVIDENCE_GAP**, thay vì đoán quyền theo trạng thái hiện tại.

## 10. Ví dụ TypeScript: đánh giá điều kiện SoD trước từng bước

Mô hình dưới đây **không phải toàn bộ authorization engine**. Nó minh họa một **SoD policy check** được gọi *sau khi* PEP đã xác thực principal và đã có bằng chứng RBAC/object/tenant/ABAC đáng tin. Một kết quả `Permit` từ hàm này chỉ là **SoD Permit**; PEP phải kết hợp với các chính sách còn lại trước khi thực thi.

### Kiểu dữ liệu được chuẩn hóa từ server

```ts
type RefundAction = "refund:approve" | "refund:execute";
type HumanId = string;
type TrustedActor = {
  principalId: string;
  effectiveHumanId: HumanId;
  active: boolean;
  tenantMembershipActive: boolean;
  tenantId: string;
};

type RefundSnapshot = {
  id: string;
  tenantId: string;
  workflowRunId: string;
  amountVnd: bigint;
  status: "REQUESTED" | "APPROVED" | "EXECUTED" | "CANCELLED";
  requesterHumanId: HumanId;
  approverHumanId: HumanId | null;
  version: number;
};

type Fact<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type SodDecision =
  | { effect: "Permit"; ruleId: "SOD-REFUND-01" }
  | { effect: "Deny"; reason:
      "INVALID_SCOPE" | "WRONG_STATE" |
      "SELF_APPROVAL" | "REQUESTER_EXECUTOR" |
      "APPROVER_EXECUTOR_HIGH_VALUE" }
  | { effect: "Indeterminate"; reason: "SOD_FACTS_UNAVAILABLE" };

const THREE_PERSON_THRESHOLD_VND = 50000000n;
```

Đầu vào `TrustedActor` phải được hệ thống identity/delegation xác minh. `RefundSnapshot` phải từ repository tại **tenant thật**, với actor của các bước trước được ghi bởi server. Không nhận `requesterHumanId`/`approverHumanId` từ body hoặc query. Ví dụ giả định nghiệp vụ chỉ dùng VND, nên có thể so sánh `bigint` trực tiếp; sản phẩm nhiều currency phải chuẩn hóa/ràng buộc tiền tệ trước khi dùng ngưỡng.

### Hàm kiểm tra SoD

```ts
function decideSodStep(
  action: RefundAction,
  actor: TrustedActor,
  refundFact: Fact<RefundSnapshot>
): SodDecision {
  if (refundFact.kind !== "known") {
    return {
      effect: "Indeterminate",
      reason: "SOD_FACTS_UNAVAILABLE"
    };
  }

  const refund = refundFact.value;
  if (!actor.active || !actor.tenantMembershipActive ||
      !actor.effectiveHumanId || !actor.principalId ||
      actor.tenantId !== refund.tenantId) {
    return { effect: "Deny", reason: "INVALID_SCOPE" };
  }

  // Production cần runtime schema validation và kiểm tra lineage
  // của các effectiveHumanId với workflowRunId đã xác minh.
  if (!refund.requesterHumanId || !refund.workflowRunId ||
      refund.amountVnd < 0n) {
    return {
      effect: "Indeterminate",
      reason: "SOD_FACTS_UNAVAILABLE"
    };
  }

  if (action === "refund:approve") {
    if (refund.status !== "REQUESTED" ||
        refund.approverHumanId !== null) {
      return { effect: "Deny", reason: "WRONG_STATE" };
    }
    if (actor.effectiveHumanId === refund.requesterHumanId) {
      return { effect: "Deny", reason: "SELF_APPROVAL" };
    }
    return { effect: "Permit", ruleId: "SOD-REFUND-01" };
  }

  if (action === "refund:execute") {
    if (refund.status !== "APPROVED" || !refund.approverHumanId) {
      return { effect: "Deny", reason: "WRONG_STATE" };
    }
    if (actor.effectiveHumanId === refund.requesterHumanId) {
      return { effect: "Deny", reason: "REQUESTER_EXECUTOR" };
    }
    if (refund.amountVnd >= THREE_PERSON_THRESHOLD_VND &&
        actor.effectiveHumanId === refund.approverHumanId) {
      return {
        effect: "Deny",
        reason: "APPROVER_EXECUTOR_HIGH_VALUE"
      };
    }
    return { effect: "Permit", ruleId: "SOD-REFUND-01" };
  }

  // Không tồn tại action không khai báo trong kiểu RefundAction;
  // runtime PEP vẫn phải reject action lạ thay vì default Permit.
  return { effect: "Deny", reason: "WRONG_STATE" };
}
```

**Giải thích:** một người khác requester có thể được approve về **SoD**, nhưng vẫn phải có **role `refund:approve` trong đúng tenant**, hạn mức, trạng thái resource và ngữ cảnh hợp lệ. Hàm cố tình không cho `document owner`, tenant admin hay platform admin vượt qua SoD chỉ dựa vào tên role.

### Các tình huống so khớp

| Workflow snapshot | Actor + action | Kết quả |
| --- | --- | --- |
| REQUESTED bởi Alice | Alice approve | `Deny: SELF_APPROVAL` |
| REQUESTED bởi Alice | Bob approve | `Permit` về SoD; vẫn cần RBAC/ABAC |
| APPROVED bởi Bob, requester Alice, 80 triệu | Bob execute | `Deny` theo ba người |
| APPROVED bởi Bob, requester Alice, 80 triệu | Minh execute | `Permit` về SoD |
| APPROVED bởi Bob, requester Alice, 2 triệu | Bob execute | `Permit` theo policy hai người |
| APPROVED bởi Bob, requester Alice, 2 triệu | Alice execute | `Deny` |
| Actor ở org_b, refund ở org_a | Bất kỳ | `Deny: INVALID_SCOPE` |
| Không tải được refund/actor của bước trước | Bất kỳ | `Indeterminate`, không execute |

## 11. PEP phải bảo vệ side effect và ghi outcome riêng

Một luồng phê duyệt an toàn về mặt kiến trúc:

```ts
// Giả mã tích hợp, không phụ thuộc framework.
async function approveRefund(req: Request, reply: Reply) {
  const requestId = newTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const refundId = parseRefundId(req.params.refundId);
  if (!refundId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Đọc có thẩm quyền, không tin tenantId hoặc actorId trong body.
  let facts: TrustedRefundFacts;
  try {
    facts = await refundPip.loadForAction(principal, refundId);
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  // facts.actor: principal/delegation đã xác minh
  // facts.refund: snapshot của refund thật + workflow run
  // facts.roleDecision: RBAC/ABAC/object/tenant decision
  if (facts.roleDecision.effect !== "Permit") {
    await recordUnexecutedAttempt({
      requestId, principalId: principal.id,
      action: "refund:approve",
      decisionEffect: facts.roleDecision.effect,
      reason: "ACTION_NOT_PERMITTED"
    });
    return safeAccessFailure(reply, facts.roleDecision.effect, requestId);
  }

  // Narrow facts từ PIP trước khi sử dụng snapshot cho transaction.
  if (facts.refund.kind !== "known") {
    await recordUnexecutedAttempt({
      requestId, principalId: principal.id,
      action: "refund:approve",
      decisionEffect: "Indeterminate",
      reason: "SOD_FACTS_UNAVAILABLE"
    });
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  const refund = facts.refund.value;
  const sod = decideSodStep(
    "refund:approve", facts.actor, facts.refund
  );
  if (sod.effect !== "Permit") {
    await recordUnexecutedAttempt({
      requestId, principalId: principal.id,
      action: "refund:approve",
      decisionEffect: sod.effect,
      reason: sod.reason
    });
    return safeAccessFailure(reply, sod.effect, requestId);
  }

  // Guard phải kiểm tra lại workflow actor/role/state tại thời điểm commit.
  const outcome = await refundCommands.approveWithAtomicGuards({
    tenantId: refund.tenantId,
    refundId,
    workflowRunId: refund.workflowRunId,
    expectedVersion: refund.version,
    approverHumanId: facts.actor.effectiveHumanId,
    principalId: principal.id,
    requestId,
    policyId: sod.ruleId
  });

  if (!outcome.committed) {
    return reply.status(409).send({ error: "STATE_CHANGED", requestId });
  }
  // Approval state + audit/outbox phải được commit nhất quán.
  return reply.status(200).send({
    data: { status: "APPROVED" }, requestId
  });
}
```

**Đây là giả mã, không phải TypeScript chạy độc lập.** Các interface `Request`, `Reply`, `TrustedRefundFacts`, `refundPip`, `refundCommands` và `safeAccessFailure` là điểm tích hợp cần thiết kế. Đặc biệt:

- Vì `Fact<RefundSnapshot>` là union, handler kiểm tra **`kind === "known"` trước khi đọc `value`**; nếu PIP không cung cấp snapshot, trả lỗi an toàn và ghi outcome không thực thi. Một sự cố `Indeterminate` trong audit không được tự đếm là `CONFIRMED_VIOLATION` hay một self-approval đã bị chặn.
- Nếu `recordDeniedAttempt` là audit bắt buộc, failure của nó cần xử lý theo policy; không tiếp tục thực thi một action nhạy cảm thiếu bằng chứng bắt buộc.
- Exception của commit/audit/outbox phải có response an toàn và reconciliation; **không trả `200` khi chưa chắc transaction commit**.
- Kiểm tra role/tenant/SoD bên ngoài transaction rồi ghi chỉ theo ID có thể bị TOCTOU. `approveWithAtomicGuards` phải bảo vệ version, actor của bước trước và mọi dữ liệu quyền liên quan theo mô hình nhất quán được định nghĩa.
- Không coi header `X-Approved-By` hoặc `approvedBy` trong payload là người phê duyệt; actor chỉ do server xác minh.

### Audit ngữ nghĩa commit

Nếu transaction rollback, event `refund:approve` có outcome `COMMITTED` **không được được xem là đã xảy ra**. Một triển khai đáng tin thường ghi **business state + outbox event** trong cùng transaction, rồi phát sang audit pipeline; event ở outbox có thể được gửi lại nên consumer phải idempotent theo `eventId`.

## 12. Kiểm toán hậu kiểm: truy vết các bước đã commit

Một detector độc lập định kỳ hoặc theo event stream có thể đối chiếu:

```text
REQUESTED (Alice, COMMITTED)
  -> APPROVED (Alice, COMMITTED)
  -> EXECUTED (Minh, COMMITTED)

Kết luận:
  CONFIRMED_VIOLATION: SELF_APPROVAL
```

Trái lại:

```text
REQUESTED (Alice, COMMITTED)
  -> APPROVE_ATTEMPT (Alice, DENIED/BLOCKED)
  -> APPROVED (Bob, COMMITTED)
  -> EXECUTED (Minh, COMMITTED)

Kết luận:
  PREVENTED_ATTEMPT tại request của Alice;
  workflow hoàn tất không vi phạm SOD-REFUND-01.
```

### Truy vấn SQL phát hiện ví dụ

Giả sử hệ thống lưu các event *đã commit* trong bảng `audit_business_events` với `workflow_run_id`, `tenant_id`, `action`, `effective_human_id`, `amount_vnd` và `outcome`. Mỗi run trong ví dụ có đúng một sự kiện tạo, phê duyệt và thực thi; nếu có retry/reapprove, **phải chọn bản authoritative theo transition/version** trước khi join.

```sql
-- PostgreSQL minh họa: chỉ so các bước business đã COMMITTED
-- trong cùng tenant + workflow run; KHÔNG so HTTP attempts.
SELECT
  req.tenant_id,
  req.workflow_run_id,
  req.resource_id,
  req.effective_human_id AS requester,
  appr.effective_human_id AS approver,
  exec.effective_human_id AS executor,
  req.amount_vnd
FROM audit_business_events AS req
JOIN audit_business_events AS appr
  ON appr.tenant_id = req.tenant_id
 AND appr.workflow_run_id = req.workflow_run_id
 AND appr.resource_id = req.resource_id
JOIN audit_business_events AS exec
  ON exec.tenant_id = req.tenant_id
 AND exec.workflow_run_id = req.workflow_run_id
 AND exec.resource_id = req.resource_id
WHERE req.action  = 'refund:request'
  AND appr.action = 'refund:approve'
  AND exec.action = 'refund:execute'
  AND req.outcome = 'COMMITTED'
  AND appr.outcome = 'COMMITTED'
  AND exec.outcome = 'COMMITTED'
  AND (
       req.effective_human_id = appr.effective_human_id
    OR req.effective_human_id = exec.effective_human_id
    OR (
      req.amount_vnd >= 50000000
      AND appr.effective_human_id = exec.effective_human_id
    )
  );
```

**Giới hạn quan trọng:** query là minh họa việc đối chiếu, chưa phải một detector production đầy đủ. Nó chỉ thấy run có **cả ba event**; self-approval đã commit nhưng chưa execute vẫn là vấn đề và cần query riêng cho cặp request–approve. Nếu `effective_human_id` là `NULL`, phép so sánh SQL có thể không đánh dấu xung đột; đó phải là **EVIDENCE_GAP**. Với nhiều chu kỳ phê duyệt, partial failures, refund đổi amount hoặc currency, cần version/run/correlation và snapshot theo thời điểm; không tạo tích Descartes từ các event lặp.

### Hai truy vấn bổ sung cần thiết

1. **Kiểm toán approval:** ghép chỉ `refund:request` và `refund:approve` cùng run, tìm requester = approver ngay khi approval commit, không cần đợi execute.
2. **Kiểm toán tính đầy đủ:** so business state (ví dụ status `APPROVED`) với outbox/audit đã commit. Nếu state có approval nhưng không có approver đáng tin, đánh dấu **EVIDENCE_GAP**, không xem đó là bằng chứng hợp lệ.

## 13. Audit SSD: phát hiện role assignment xung đột theo thời gian

Giả sử trong tenant A có rule:

```text
SOD-ROLE-02:
  vendor:create-role và vendor:approve-payment-role
  không được được gán đồng thời cho cùng effectiveHumanId
  trong cùng tenant.
```

Không nên chỉ query:

```sql
-- Phản mẫu: chỉ xem trạng thái role hiện tại.
SELECT principal_id
FROM current_role_assignments
GROUP BY principal_id
HAVING COUNT(DISTINCT role_name) > 1;
```

Query này sai về **ngữ nghĩa** vì nhiều role không nhất thiết xung đột, không xét tenant, và bỏ qua lịch sử.

### Dữ liệu đúng cần cho SSD

```text
role_assignments_history:
  tenant_id
  effective_human_id
  role_name
  resource_scope
  valid_from
  valid_to (nullable, exclusive)
  granted_by / revoked_by
  policy_version
  assignment_event_id
```

Trong một quy tắc cấm hai role cùng tenant, các khoảng hiệu lực `[valid_from, valid_to)` chồng lấn khi:

```text
start_A < end_B AND start_B < end_A
```

Hãy dùng giá trị cuối khoảng nhất quán cho `valid_to=null` (chưa kết thúc). Với scope project, phải xem hai assignment có thực sự **trùng phạm vi cấm** không, không chỉ cùng tenant. Nếu một role hết hiệu lực trước khi role kia bắt đầu, **không kết luận đồng thời xung đột**.

### SoD sau khi cấp role vẫn cần check tại điểm sử dụng

SSD kiểm soát assignment không bảo vệ khỏi:

- Một service có đặc quyền thực thi thay actor.
- Truy cập qua route cũ không enforce role.
- Race giữa revoke và commit.
- Delegation hoặc nhiều account của cùng người.

Vì thế vừa phải kiểm tra **ngay lúc cấp role** vừa kiểm toán **lịch sử và hành động** theo DSD.

## 14. Chất lượng bằng chứng: completeness, ordering, integrity

Một audit stream có thể rời rạc vì queue retry, event mất, DB rollback hoặc đồng hồ khác nhau. Detective control phải quản lý:

### Tính đầy đủ (completeness)

- Mọi transition có ảnh hưởng SoD phải phát event; không chỉ frontend hoặc route mới.
- REST, GraphQL, gRPC, worker, batch/import, admin console và script vận hành đều cần chung enforcement/audit contract.
- Đối chiếu **số bản ghi thực sự chuyển trạng thái** với số event đã commit.
- Audit pipeline có chỉ số lag, dead-letter, replay và cảnh báo missing event.
- Khi không thể chứng minh dữ liệu đầy đủ, báo **INCONCLUSIVE**, không mặc định hợp lệ.

### Thứ tự và idempotency

- `occurredAt` và `recordedAt` khác nhau; queue có thể giao event không theo thứ tự.
- Dùng `workflow_run_id`, state version, monotonic sequence/transaction ID để dựng lại thứ tự, không chỉ sort timestamp.
- Deduplicate bằng `eventId` hoặc business idempotency key đáng tin.
- Không coi retry gửi cùng event hai lần là hai lần approve.
- Mọi replay cần bảo toàn attribution/provenance và không tự tạo authorization mới.

### Tính toàn vẹn, chống sửa xóa

- Phân quyền viết audit khác phân quyền đọc audit; actor nghiệp vụ không tự xóa/sửa bằng chứng của chính mình.
- Có thể dùng **append-only storage**, quyền hạn chế, lưu ngoài account/role nghiệp vụ, WORM/object-lock hoặc cơ chế tương ứng theo yêu cầu.
- Hash chaining, chữ ký số và timestamp/anchor độc lập giúp **phát hiện thay đổi** khi triển khai đúng; chỉ băm log trong cùng DB mà một admin có thể sửa cả log lẫn hash **không bảo đảm bất biến**.
- Bảo vệ audit khỏi lộ dữ liệu cá nhân; retention và legal hold phải theo policy tổ chức.

**Audit đáng tin không chỉ là log nhiều:** bằng chứng phải có nguồn xác minh, đầy đủ, được gắn đúng workflow và không dễ bị cùng actor vi phạm sửa đổi.

## 15. Điều tra cảnh báo và phân biệt false positive

Khi detector phát hiện dấu hiệu:

1. **Khoanh vùng:** xác định tenant, resource, workflow run, các actor và action.
2. **Kiểm tra loại finding:** bị chặn, đã commit trái rule hay dữ liệu thiếu.
3. **Đối chiếu trạng thái thật:** query DB/workflow và outbox authoritative, không chỉ access log.
4. **Xác minh identity:** delegation, impersonation, account alias, workload và effective human mapping.
5. **Dựng lại policy theo thời điểm:** rule/version, amount/currency, role assignments, approval route, các ngoại lệ được cấp phép.
6. **Đánh giá tác động:** thanh toán đã thực hiện chưa, quyền đã cấp chưa, tenant/data nào liên quan, có thông tin bị xuất trái phép không.
7. **Kiểm soát khẩn cấp theo quy trình:** đóng đường bypass hoặc tạm dừng workflow khi phù hợp; không tự sửa/xóa chứng cứ.
8. **Xử lý và cải tiến:** incident/case ID, owner điều tra, kết luận, root cause, remediation và test hồi quy.

### Các nguyên nhân false positive thường gặp

| Tín hiệu | Có thể không phải vi phạm vì |
| --- | --- |
| Requester ID = approver ID trong input JSON | Dữ liệu client giả, không phản ánh actor server |
| User gửi approve request và nhận `403` | Attempt bị chặn, không có approval commit |
| Cùng một service account thực thi cả hai bước | Service có thể là proxy; cần effective human/workflow attribution |
| Cùng role requester/approver | DSD cấm cùng actor trên **một run**, không nhất thiết cấm gán role |
| Approval xuất hiện hai lần | Duplicate delivery hoặc retry cùng event ID |
| Role hiện tại xung đột | Có thể không từng chồng lấn tại thời điểm action; phải xem lịch sử |
| Một người approve hai refund khác nhau | Policy có thể chỉ cấm tự duyệt **cùng refund** |
| Tên hiển thị hai account giống nhau | Không đủ chứng minh cùng người |

Và các nguyên nhân **false negative**:

- Chỉ query action `EXECUTED`, bỏ qua self-approval đã `COMMITTED` nhưng chưa execute.
- Không có event từ route legacy/job worker.
- `effectiveHumanId` bị NULL và query dùng dấu `=`.
- Approval bị rollback nhưng detector chỉ đọc “PDP Permit”.
- Hai tài khoản khác nhau thuộc cùng người nhưng policy chỉ so `principalId`.
- Người có quyền sửa audit xóa event và detector không có đối chiếu độc lập.

Không được ép kết luận khi chứng cứ mâu thuẫn; phải đánh dấu investigation với độ tin cậy phù hợp.

## 16. Exception, break-glass và bù trừ kiểm soát

Có tổ chức cần xử lý khẩn cấp khi thiếu người approve. **Exception SoD phải là một chính sách riêng được phê duyệt trước**, không phải nút “ignore SoD” vô điều kiện.

Một ngoại lệ có thể đòi hỏi:

- Tình huống, action và resource cụ thể; giới hạn tenant/số tiền/thời hạn.
- Cấp quyền qua người/phòng ban có thẩm quyền **khác với người hưởng lợi**.
- Xác thực mạnh, lý do, ticket/case và thời hạn.
- Bằng chứng các biện pháp bù trừ như review hậu kiểm bởi người độc lập.
- Chống tái sử dụng exception sang resource/workflow khác; khả năng thu hồi.
- Event rõ `EXCEPTION_APPLIED`, `approvedBy` đáng tin, policy exception version, outcome.

**Không được** âm thầm coi exception là “không có vi phạm”. Báo cáo phải phân biệt **vi phạm trái policy**, **ngoại lệ được phê duyệt hợp lệ** và **ngoại lệ thiếu bằng chứng**. Nếu quy tắc pháp lý/kiểm toán yêu cầu phân tách bắt buộc, không thể tự tạo ngoại lệ kỹ thuật để bỏ qua.

## 17. Multi-tenant và quyền admin không được làm mờ SoD

Một principal có thể là `tenant_admin@org_a` và `viewer@org_b`. Khi duyệt refund B, quyền admin A **không tạo quyền** tại B, cũng không làm actor thành người độc lập với chính mình.

Các test và audit phải xác minh:

- Role assignment có tenant scope chính xác, không chọn “role cao nhất của user”.
- Resource tenant lấy từ DB đáng tin, không tin `X-Tenant-Id`, path hoặc body.
- Workflow run không bị trộn giữa A/B dù resource ID trùng.
- Group membership hoặc delegate hợp lệ chỉ trong tenant/phạm vi đã được cấp.
- Platform admin/break-glass có action riêng và không bypass SoD nếu policy không cho phép.
- Job worker thực thi on-behalf-of ghi đủ actor gốc và quyền tại thời điểm execute.

**Chia sẻ chéo tenant** nếu có cũng cần grant action/resource rõ ràng; một grant đọc document B không cho user A duyệt refund B.

## 18. Concurrency và TOCTOU: audit sau commit phải đúng sự thật

Giả sử Bob gọi `approve` khi refund đang `REQUESTED`, đồng thời Alice thay đổi thông tin workflow hoặc role của Bob bị thu hồi:

```text
t0: PIP đọc requester=Alice, status=REQUESTED
t1: PDP kết luận Bob được approve
t2: Bob mất role approver / workflow được sửa
t3: Handler ghi status=APPROVED theo kết quả cũ
```

**Chỉ kiểm tra ngoài transaction là chưa đủ** cho quy trình rủi ro cao. Nên thiết kế:

- Transition dựa trên **state/version guard**, ví dụ `WHERE status='REQUESTED' AND version=:expected`.
- Guard/transaction hoặc consistency token cho **các quan hệ ảnh hưởng SoD**: requester, approver, tenant, amount, role, grant, policy version.
- Tránh hai concurrent approval làm ghi đè actor hoặc sinh hai event commit không nhất quán.
- DB state và event `APPROVED_COMMITTED` được ghi nguyên tử hoặc qua outbox có reconciliation tin cậy.
- Khi conflict, trả lỗi đúng semantics; không trả `200` rồi lặng lẽ bỏ hoặc tự retry bằng quyền cũ.

**Audit không thay thế transaction.** Một detector có thể phát hiện lỗi, nhưng không khôi phục được tiền đã hoàn hay quyền đã cấp nếu preventive control bị vượt.

## 19. Ma trận kiểm thử audit SoD

Chuẩn bị ít nhất hai tenant, actor Alice/Bob/Minh, refund giá trị thấp và cao, role/history, một case impersonation và một workflow async. Kiểm thử cả **response**, **DB state**, **outbox** và **kết luận detector**:

| # | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Alice request, Alice approve | Bị Deny; `PREVENTED_ATTEMPT` nếu không commit |
| 2 | Alice request, Bob approve | SoD Permit nếu RBAC/ABAC đủ |
| 3 | Alice request, Bob approve, Minh execute 80 triệu | Hợp lệ theo rule ba người |
| 4 | Alice request, Bob approve, Bob execute 80 triệu | Deny nếu chặn; vi phạm nếu đã commit |
| 5 | Alice request, Bob approve, Alice execute 80 triệu | Deny; không execute |
| 6 | Alice request, Bob approve, Bob execute 2 triệu | Có thể hợp lệ theo rule hai người |
| 7 | Alice request, Alice approve, API trả 403 và DB không đổi | Attempt bị chặn, không xác nhận vi phạm thực thi |
| 8 | Alice request, Alice approve, API trả 403 nhưng DB đổi | Detector phải phát hiện side effect trái quyền |
| 9 | Approval trái rule commit, chưa execute | Vi phạm approval vẫn được phát hiện |
| 10 | PDP Permit nhưng transaction rollback | Không coi nghiệp vụ đã commit |
| 11 | Audit event lặp do retry | Deduplicate theo `eventId` |
| 12 | Request/approval từ hai workflow run khác nhau | Không ghép sai run |
| 13 | Cùng refund, reopen/reapprove | Ghép đúng cycle/transition version |
| 14 | Actor cùng tên hiển thị, ID người khác nhau | Không tự kết luận cùng người |
| 15 | Hai account thuộc một effective human được xác minh | Phát hiện nếu policy yêu cầu khác người |
| 16 | On-behalf-of thiếu actor gốc | `EVIDENCE_GAP`, không kết luận hợp lệ |
| 17 | Workload thực thi thay người dùng | Ghi workload + effective human/authorization chain |
| 18 | Alice thuộc admin A, refund B | Không dùng quyền A để approve B |
| 19 | Resource ID trùng giữa A/B | Join theo tenant + workflow run |
| 20 | Header `X-Tenant-Id` bị giả | Không thay nguồn tenant thật |
| 21 | Role requester/approver được gán đồng thời (SSD) | Detection theo interval/scope |
| 22 | Hai role không xung đột | Không cảnh báo chỉ vì nhiều role |
| 23 | Role assignment không chồng lấn theo thời gian | Không báo SSD violation |
| 24 | Grant bị revoke trước commit | Guard ngăn thao tác trái quyền |
| 25 | Concurrent approve cùng run | Một transition hợp lệ, không double commit |
| 26 | Approval event bị thiếu nhưng DB đã APPROVED | `EVIDENCE_GAP`/reconciliation alert |
| 27 | Audit queue giao event sai thứ tự | Dựng lại bằng run/state version |
| 28 | Event thiếu `effectiveHumanId` | Không đánh dấu clean; điều tra gap |
| 29 | Detector chỉ dùng policy mới với event cũ | Test phát hiện sai kết luận, dùng policy version lịch sử |
| 30 | Amount đổi từ thấp sang cao giữa approve và execute | Dùng snapshot/version đúng thời điểm và guard |
| 31 | Currency không phải VND | Không áp ngưỡng VND nếu chưa có chính sách chuyển đổi |
| 32 | Request bị Deny, nhưng job/email/outbox được tạo | Test fail: side effect trái quyền |
| 33 | Route legacy không phát audit event | Route inventory/reconciliation phát hiện |
| 34 | GraphQL/gRPC/worker gọi workflow | Cùng SoD policy và audit contract |
| 35 | Người vi phạm thử sửa/xóa audit log | Bị chặn/được phát hiện qua integrity check |
| 36 | Ngoại lệ có phê duyệt, scope và hạn hợp lệ | Phân loại `EXCEPTION_APPLIED` tường minh |
| 37 | Ngoại lệ không có người phê duyệt độc lập | Không được coi là ngoại lệ hợp lệ |
| 38 | Tenant A xem audit SOD tenant B | Không lộ log trái tenant |
| 39 | Alert bị đóng mà chưa có bằng chứng | Case record phải giữ trạng thái và reviewer |
| 40 | Detector chạy lại trên cùng event | Kết quả idempotent, không tạo case trùng |

### Kiểm thử tự động minh họa

```ts
// Giả mã test tích hợp, không chạy độc lập.
test("self approval is blocked with no side effect", async () => {
  const before = await testDb.refund("org_a", "refund_17");
  const outboxBefore = await testOutbox.count("org_a", "refund_17");

  const response = await api.post(
    "/refunds/refund_17/approve",
    {},
    { as: "alice_requester_org_a" }
  );

  expect([403, 404]).toContain(response.status);
  expect(await testDb.refund("org_a", "refund_17")).toEqual(before);
  expect(await testOutbox.count("org_a", "refund_17"))
    .toBe(outboxBefore);
  expect(await auditFindings.forRequest(response.requestId))
    .toContainEqual(expect.objectContaining({
      category: "PREVENTED_ATTEMPT",
      ruleId: "SOD-REFUND-01"
    }));
});

test("committed self approval is detected, not called blocked", async () => {
  // Fixture cố ý tạo state/event xấu qua test-only seeding,
  // KHÔNG thực hiện nghiệp vụ trái quyền trên dữ liệu thật.
  await fixture.seedCommittedSelfApproval("org_a", "run_bad_1");
  const result = await sodDetector.evaluateRun("org_a", "run_bad_1");
  expect(result.category).toBe("CONFIRMED_VIOLATION");
});
```

Negative tests phải có **đối chứng dương**: Bob approve yêu cầu hợp lệ của Alice và Minh execute hợp lệ để biết API/fixture/detector hoạt động. Không dùng test chỉ so `403` mà bỏ qua DB, queue, role history và event.

## 20. Theo dõi, báo cáo và phản ứng khi phát hiện

Một dashboard SoD có thể phân nhóm:

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `prevented_attempts` | Số request trái SoD bị chặn | Không cộng vào số vi phạm đã commit |
| `confirmed_violations` | Số workflow/action có commit trái rule | Deduplicate theo case/run/rule |
| `evidence_gaps` | Thiếu hoặc mâu thuẫn thông tin audit | Không coi là sạch |
| `exceptions_applied` | Số ngoại lệ có phê duyệt hợp lệ | Theo scope, expiry và reviewer |
| `detector_lag` | Độ trễ từ business commit tới kết luận | Cảnh báo nếu vượt SLA giám sát |
| `remediation_status` | New/investigating/contained/resolved | Kết luận phải gắn case owner |

Một workflow ứng phó phù hợp:

1. Cảnh báo mức độ theo rule, action và tác động; bảo vệ dữ liệu audit khi thông báo.
2. Gán case ID, owner và hạn xử lý; không tự động coi mọi attempt là gian lận.
3. Giới hạn thao tác đang tiếp diễn theo quy trình khi có nguy cơ tổn hại.
4. Xác minh evidence, identity, state, policy version và ngoại lệ.
5. Quyết định khắc phục: thu hồi grant, tạm dừng workflow, hoàn tác nếu hợp lệ, bổ sung guard, review hệ thống liên quan.
6. Ghi nhận root cause, người phê duyệt kết luận và test hồi quy.

Với giao dịch tài chính/nhân sự, xử lý khẩn cấp cần tuân theo quy trình vận hành và pháp lý thực tế; detector không nên tự đảo giao dịch đã commit khi chưa có thẩm quyền.

## 21. Bài tập tình huống

**Tình huống A — Tự duyệt bị chặn.** Alice gửi approve cho refund do mình tạo, PDP trả `Deny`, DB không đổi, audit có `SELF_APPROVAL`. Đây có phải vi phạm SoD đã xảy ra không?

**Đáp án:** Đây là **PREVENTED_ATTEMPT**, không phải `CONFIRMED_VIOLATION`. Có thể ghi nhận rủi ro/hành vi, nhưng kiểm soát đã chặn side effect.

**Tình huống B — HTTP `403` nhưng có commit.** Handler cập nhật refund thành APPROVED trước khi kiểm SoD, rồi trả `403`. Detector nên kết luận gì?

**Đáp án:** Nếu evidence cho thấy self-approval đã commit, đó là **CONFIRMED_VIOLATION** hoặc ít nhất incident side effect trái quyền cần điều tra. Chỉ nhìn HTTP `403` là sai.

**Tình huống C — Khác account, cùng người.** Alice dùng `alice_work` để request và `alice_admin` để approve. Hai `principalId` khác nhau. Có thỏa SoD không?

**Đáp án:** Không nếu policy yêu cầu **hai con người độc lập** và hệ thống đã xác minh hai tài khoản thuộc cùng một người. Cần identity binding phù hợp và lưu effective human; không chỉ so account ID.

**Tình huống D — Rule thay đổi.** Tháng trước ngưỡng ba người là 100 triệu, tháng này là 50 triệu. Detector đọc event tháng trước rồi áp policy hiện tại. Có chính xác không?

**Đáp án:** Không. Đánh giá lịch sử phải dựa trên **policy version có hiệu lực tại thời điểm event**, snapshot amount/currency và scope liên quan; nếu không có lịch sử, ghi nhận evidence gap.

**Tình huống E — Audit không đầy đủ.** DB ghi refund APPROVED nhưng không có event approver. Có thể kết luận không vi phạm vì không tìm thấy cùng người không?

**Đáp án:** Không. Không có evidence không phải evidence của sự độc lập. Đánh dấu `EVIDENCE_GAP`, điều tra nguyên nhân log/outbox và cách xác minh hành động.

**Tình huống F — Role SSD.** Bob được gán `vendor_creator` từ ngày 1–10 và `vendor_payment_approver` từ ngày 11–20, cùng tenant. Có vi phạm SSD vì Bob đã có cả hai role trong lịch sử không?

**Đáp án:** Nếu rule cấm **đồng thời**, và interval không chồng lấn, **không có SSD violation** từ hai assignment này. Cần xem scope và hiệu lực thực tế; DSD vẫn đánh giá workflow liên quan.

**Tình huống G — Worker thực thi thay người.** Service `svc_pay` gọi API execute, nhưng job do chính approver Bob gửi; rule ba người yêu cầu executor khác Bob. Có thể coi `svc_pay` là người thứ ba không?

**Đáp án:** Không mặc định. Phải định nghĩa actor hiệu lực của execute và mô hình delegation. Nếu service chỉ đại diện Bob, ID service khác không chứng minh độc lập; hoặc thiết kế lại policy cho **automatic execution** với kiểm soát bù trừ đã phê duyệt.

**Tình huống H — Hai tenant có cùng ID.** Refund `refund_17` tồn tại ở org_a và org_b. Query audit chỉ join theo `resource_id` và thấy Alice@A là requester, Alice@B là approver. Có được báo SoD violation không?

**Đáp án:** Không thể kết luận từ join đó. Cần ghép **tenant ID + workflow run ID + resource ID** và actor đáng tin, nếu không sẽ tạo false positive do trộn các quy trình độc lập.

## 22. Checklist triển khai Audit SOD violation

- [ ] Đã liệt kê rule SSD/DSD, role/action xung đột, scope, ngưỡng và policy version?
- [ ] SoD kiểm tra actor thật, workflow run và tenant thực tế, không tin actor/tenant trong body/header?
- [ ] Có định nghĩa principal, effective human, on-behalf-of, workload/delegation và cách xử lý nhiều tài khoản?
- [ ] Phân biệt rõ **attempt**, **authorization decision**, **business outcome** và **detective finding**?
- [ ] Event có `requestId`, `workflowRunId`, tenant/resource/action, policy version, actor, thời điểm và state version?
- [ ] Audit ghi trạng thái `BLOCKED`/`COMMITTED`/`ROLLED_BACK` theo kết quả thực tế, không chỉ HTTP status?
- [ ] Preventive PEP kiểm tra RBAC/ABAC/object/tenant **và** SoD trước side effect?
- [ ] Transaction/guard bảo vệ trước race, revoke, owner/state/amount thay đổi giữa check và commit?
- [ ] Business state và outbox/audit evidence có mô hình nhất quán, idempotent/replay/reconcile?
- [ ] Detective đối chiếu **cả approval chưa execute** và full workflow, không chỉ giao dịch hoàn tất?
- [ ] Có kiểm tra missing/NULL actor, event thiếu hoặc chu kỳ lặp thành **EVIDENCE_GAP**?
- [ ] SSD detector xét role lịch sử, scope và interval chồng lấn, không chỉ current role count?
- [ ] Các đường REST/GraphQL/gRPC/worker/batch/legacy đều phát bằng chứng đủ và enforce tương đương?
- [ ] Audit append-only/tamper-evident, phân quyền người viết/đọc, retention và bảo mật dữ liệu phù hợp?
- [ ] Exception được phê duyệt bởi principal độc lập, có scope/expiry và audit riêng?
- [ ] Dashboard tách `prevented_attempts`, `confirmed_violations`, `evidence_gaps`, `exceptions_applied`?
- [ ] Test có positive controls, negative/no-side-effect, duplicate event, actor alias, cross-tenant, timeout, concurrency?
- [ ] Có quy trình triage, xác minh lịch sử policy, containment, remediation và test hồi quy?

## 23. Kết luận

**Audit SOD violation** biến nguyên tắc “phân tách nhiệm vụ” thành một cơ chế **có thể chứng minh và điều tra**. Với **SSD**, cần xác minh việc gán role xung đột và khoảng hiệu lực trong cùng scope. Với **DSD**, phải đối chiếu người yêu cầu, người phê duyệt và người thực thi trên **đúng resource, tenant và workflow run**, theo **policy version và điều kiện tại thời điểm đó**.

Quan trọng hơn cả là phân biệt một hành động **đã bị chặn** với một **vi phạm đã commit**, và coi thiếu bằng chứng là trạng thái cần điều tra chứ không phải hợp lệ. Khi kết hợp **PEP/PDP/PIP**, RBAC/ABAC, transaction guard, audit/outbox đáng tin, reconciliation, kiểm thử đồng thời và quy trình xử lý cảnh báo, hệ thống có thể vừa **ngăn leo thang đặc quyền** vừa **phát hiện những đường bypass mà kiểm tra request đơn lẻ bỏ sót** — phù hợp các nguyên tắc **least privilege**, **deny by default**, **fail closed** và kiểm toán có trách nhiệm.
