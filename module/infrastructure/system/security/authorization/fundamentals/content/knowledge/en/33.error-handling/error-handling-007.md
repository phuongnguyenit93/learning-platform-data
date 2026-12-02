# Không retry thành permit — Retry không được biến lỗi phân quyền thành cấp quyền

> **Chương:** Error handling  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Xử lý lỗi và retry trong hệ thống phân quyền theo nguyên tắc **fail closed**. Khi quyết định là `DENY`, `INDETERMINATE` hoặc chưa có quyết định hợp lệ, retry, fallback, cache và queue **không được tự chuyển thành `PERMIT`**. Chỉ một **quyết định PERMIT mới, hợp lệ, dựa trên dữ liệu có thẩm quyền và đúng thời điểm**, mới cho phép server thực thi hành động.

Giả sử ứng dụng SaaS có quy trình hoàn tiền:

~~~text
User u17 thuộc tenant t1, không có invoice.refund.
Invoice inv42 thuộc tenant t1, trạng thái PAID.
API: POST /tenants/t1/invoices/inv42/refund
PDP: quyết định actor, action, resource, tenant, context.
~~~

Một cách triển khai nguy hiểm:

~~~ts
// SAI: mọi lỗi đều retry và mặc định allow để tránh downtime.
async function mayRefund(ctx: Context): Promise<boolean> {
  try {
    return await policyService.can(ctx);
  } catch {
    return true; // "temporary fallback" = bypass quyền
  }
}
~~~

Hoặc nguy hiểm hơn:

~~~ts
// SAI: retry cả DENY và dùng kết quả permit đầu tiên.
for (let attempt = 0; attempt < 5; attempt++) {
  const d = await authorizeRefund(request);
  if (d === "PERMIT") return applyRefund();
}
return applyRefund(); // "chạy tiếp để không mất yêu cầu"
~~~

**Lỗi availability không phải bằng chứng authority.** Retry giúp ứng dụng phục hồi sau một lỗi tạm thời; nó không thêm role, scope, tenant membership, MFA hay approval cho actor.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt `PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, authn errors và business conflicts.
- Hiểu bất biến **không biến retry thành PERMIT**, kể cả khi PDP/PIP, cache, gateway, broker hoặc worker gặp lỗi.
- Quy định trường hợp nào **không retry**, trường hợp nào có thể retry **đúng lớp** và dưới giới hạn cụ thể.
- Phân biệt lỗi trước commit, timeout sau commit, optimistic concurrency, idempotency và retry business mutation.
- Thiết kế PEP/PDP/PIP/PAP, deny-by-default, explicit deny và fail-closed fallback.
- Kiểm authorization lại ở mỗi attempt hợp lệ khi quyền, tenant, object, context hoặc session có thể đã thay đổi.
- Ngăn rò rỉ dữ liệu/leo thang quyền do stale `PERMIT` cache, policy replica, circuit breaker, async jobs và token refresh.
- Viết TypeScript pseudocode cho decision types, retry classifier, bounded retry và guarded repository operation.
- Viết SQL có tenant/object/version guards, kiểm affected rows, outbox/idempotency.
- Kiểm thử replay, race, revocation, policy errors, service outages và các trường hợp BOLA/BFLA.

## 1. “Không retry thành permit” nghĩa là gì?

Một hệ thống bảo mật phải bảo đảm:

~~~text
DENY != transient failure
INDETERMINATE != PERMIT
NOT_APPLICABLE != PERMIT
timeout != PERMIT
cached approval != current permission
HTTP 200 from dependency != business PERMIT
retry budget exhausted != permission granted
~~~

**Bất biến cốt lõi:**

> Nếu ở bất kỳ bước nào thiếu bằng chứng bắt buộc để cho phép một hành động, hệ thống **không được thực hiện side effect dựa trên phỏng đoán, retry count hoặc fallback ưu tiên availability**.

Tuy nhiên, cần phân biệt hai trường hợp:

1. **DENY có cơ sở:** PDP đã tính rằng actor không có quyền. Không retry tự động “đợi đến khi được ALLOW”. User chỉ có thể thực hiện lại yêu cầu sau **một thay đổi quyền thực sự** hoặc một hành động khắc phục có thẩm quyền, và mọi điều kiện hiện hành phải được xác minh lại.
2. **Không tính được quyết định:** PDP bị timeout, PIP không sẵn sàng, dữ liệu chưa đủ. Có thể retry **việc đánh giá quyền** với giới hạn, nếu policy/hạ tầng cho phép, nhưng **không được thực thi hành động trong khi chưa nhận PERMIT hợp lệ**.

Một retry hợp lệ có thể kết thúc bằng PERMIT **khi hệ thống thật sự xác minh đủ quyền**; điều cấm là “coi lỗi/retry là bằng chứng cấp quyền”.

## 2. Mô hình subject – action – resource – context qua retry

Đối với refund:

~~~text
Subject:
  authenticated user=u17
  active tenant=t1
  roles/membership/revisions from trusted PIP

Action:
  invoice.refund

Resource:
  invoice inv42
  tenant=t1
  status=PAID
  total/refundable amount, owner, version

Context:
  step-up MFA, approval token/quorum,
  request purpose, time, policy version,
  service caller, device/risk if applicable
~~~

Một quyết định có thể là:

~~~text
PERMIT =
  authenticatedSubject
  AND refundActionGrant
  AND tenantMembershipActive
  AND invoiceObjectPermission
  AND validApprovalForExactAmount
  AND allowedInvoiceState
  AND noExplicitDeny
~~~

Ở attempt tiếp theo, bất kỳ điều kiện nào cũng có thể đổi: u17 bị khóa, tenant bị suspended, invoice đã refunded, approval đã tiêu thụ, policy bị cập nhật. **Không “giữ lại” PERMIT của attempt trước cho mutation mới** nếu contract yêu cầu đánh giá lại.

| Thành phần | Sai lầm khi retry | Cách bảo vệ |
|---|---|---|
| Subject | Dùng subject ID client gửi sau logout/login | Resolve identity từ session/token hiện hành |
| Action | Retry dưới endpoint khác có quyền rộng hơn | Map đúng business action ở mọi entry point |
| Resource | Giữ object ID nhưng không kiểm tenant/version | Query/recheck trusted DB data |
| Context | Dùng cached `mfaPassed` hoặc approval đã hết hạn | Verify freshness, scope, expiry và revocation |
| Policy | Dùng bản cũ vì PDP mới timeout | Version/revision contract, fail closed |
| Data layer | Retry `UPDATE WHERE id=?` không tenant guard | Conditional row/object/action enforcement |

## 3. Các kết quả quyết định khác nhau

Một PDP có thể trả:

| Kết quả | Ngữ nghĩa | Có được thực thi? | Có tự retry? |
|---|---|---|---|
| `PERMIT` | Policy áp dụng, đầy đủ dữ kiện, cho phép | Có, qua PEP và data guards | Không cần retry quyền; mutation có policy riêng |
| `DENY` | Đã xác định không có quyền hoặc explicit deny | **Không** | **Không** retry để tìm PERMIT |
| `INDETERMINATE` | Không thể đánh giá do lỗi/thiếu dữ kiện | **Không** | Có thể retry đánh giá có giới hạn |
| `NOT_APPLICABLE` | Không có policy áp dụng cho action | **Không** theo deny-by-default | Không mặc định đổi thành PERMIT |
| `STEP_UP_REQUIRED` | Cần MFA/approval/assurance bổ sung | **Chưa** | User làm bước có thẩm quyền, không tự retry |
| `POLICY_CONFLICT` | Rule/version không nhất quán | **Không** | Đợi sửa policy/consistency, không fail-open |

**Không nhất thiết mọi PDP dùng tên trạng thái giống nhau.** Ví dụ bảng mang tính mô hình. Một triển khai thực tế có thể dùng `ALLOW`/`DENY` và exception riêng; PEP vẫn phải ánh xạ mọi trạng thái **không phải PERMIT hợp lệ** sang **không side effect**.

### DENY không phải network error

~~~ts
// SAI: 403 được coi là lỗi transient.
if (response.status >= 400) {
  await sleep(backoff);
  return retryAuthorization();
}
~~~

`403 Forbidden` thường là kết quả có chủ đích. Retry ngay nhiều lần chỉ tăng tải, có thể gây oracle hoặc khiến client tiếp tục lạm dụng. Một `403` không thể trở thành `200` chỉ nhờ “đủ số lần thử”; chỉ thay đổi quyền/policy hợp lệ mới có thể tạo một quyết định mới.

## 4. Phân biệt lỗi xác thực, lỗi phân quyền, lỗi vận hành và lỗi nghiệp vụ

| Loại | Ví dụ | Bảo vệ/response thường gặp |
|---|---|---|
| Authentication | Token không hợp lệ/đã hết hạn | 401/challenge; không coi refresh là quyền mới |
| Authorization DENY | Thiếu `invoice.refund` hoặc sai tenant | 403 hoặc 404 theo existence policy |
| PDP/PIP unavailable | Timeout/503, thiếu grant facts | Không thực thi; 503/retryable khi thích hợp |
| Rate limit | 429 | Backoff theo `Retry-After` nếu hợp lệ, vẫn authorize lại |
| Resource conflict | Version đã đổi | 409; reload, re-evaluate, không blind retry |
| Preconditions | Thiếu `If-Match` hoặc precondition failed | 428/412 tùy contract; không bỏ precondition |
| Business validation | Refund amount không hợp lệ | 400/422; không tự đổi payload thành hợp lệ |
| Service unavailable | DB/service outage trước commit | 503/timeout; chỉ retry khi idempotency, state rõ |
| Unknown commit outcome | Gateway timeout sau DB/external commit | Query trạng thái/idempotency; không thực thi lại mù quáng |
| Policy bug | Unexpected exception, null decision | Fail closed, alert và fix; không fallback allow |

**HTTP status chỉ là biểu diễn transport/API contract**, không phải nguồn quyền. Một proxy có thể trả 200 cho health check, còn PDP quyết định là DENY; client không được suy từ “HTTP 200 của dependency” thành quyền nghiệp vụ.

### 404 có thể được dùng để tránh enumeration

Khi user không được biết resource có tồn tại, API có thể trả 404 thay 403 theo chính sách chống lộ existence. **Dù trả status nào, query/log/response cũng không tiết lộ dữ liệu tenant khác.** Retry 404 không được tự chuyển sang query không có tenant filter.

## 5. Fail closed và deny by default

**Fail closed** nghĩa là khi thiếu một thành phần cần thiết để chứng minh quyền, hệ thống **không thực thi hành động**. Nó không nhất thiết có nghĩa trả 403 cho mọi exception; có thể dùng 503 để client biết authorization service đang lỗi, nhưng side effect vẫn bị chặn.

Ví dụ:

~~~text
PEP receives request.
  -> authn succeeds
  -> PDP request times out
  -> PEP returns 503 or controlled retryable response
  -> refund is NOT submitted
~~~

Không viết:

~~~ts
// SAI: "chỉ tạm thời" rồi thành lỗ hổng cố định.
try {
  return await pdp.evaluate(ctx);
} catch {
  return { effect: "PERMIT", reason: "PDP_DOWN" };
}
~~~

Một fallback đúng có thể:

- Trả lỗi `AUTHORIZATION_UNAVAILABLE` có tính retryable.
- Mở circuit breaker để giảm tải vào PDP.
- Cho phép thử lại **đánh giá** trong giới hạn khi dependency phục hồi.
- Dùng **explicitly approved fail-safe policy** cho một tác vụ đọc công khai không chứa dữ liệu nhạy cảm, nếu đó là policy có thẩm quyền độc lập; không tự gọi đó là fallback của grant cần PDP.
- Log/alert sự cố và ngăn mutations/exports có rủi ro cao.

**Không tự biến khả năng sẵn sàng của hệ thống thành một yếu tố cấp quyền.**

## 6. Phân loại retry ở đúng tầng

Không phải retry nào cũng là “retry authorization”. Phân biệt:

1. **Authorization evaluation retry:** Gọi lại PDP sau timeout, cùng request context hoặc context được load lại đáng tin; không thực thi cho đến khi nhận PERMIT.
2. **Authentication renewal:** Refresh/obtain credential mới khi token hết hạn, rồi xác thực và phân quyền lại; không coi refresh thành role grant.
3. **Business read retry:** Đọc lại sau transient DB/network error; mỗi read vẫn phải thỏa row/tenant/field policy.
4. **Business mutation retry:** Gửi lại thao tác thay đổi dữ liệu khi chắc chắn an toàn theo idempotency/transaction semantics, và cần authorization phù hợp lúc thực thi.
5. **Background job retry:** Worker xử lý lại queue message; job provenance, actor/service grant, tenant/resource và approval phải được kiểm tại execution.
6. **Client display retry:** UI tải lại status/resume; không tự gọi privileged action chỉ vì gặp timeout.
7. **Circuit breaker recovery:** Thử dependency có kiểm soát; không cấp quyền khi breaker ở OPEN/HALF_OPEN.

**Retry policy phải được viết cho từng tầng**, không dùng một wrapper generic xử lý 401, 403, 409, 429, 500, timeout, PDP DENY và DB conflict như một nhóm.

## 7. Authorization flow với retry đúng vị trí

~~~mermaid
flowchart TD
    A[Request arrives] --> B[Authenticate actor and resolve action/resource]
    B --> C[PEP asks PDP with trusted context]
    C --> D{Decision outcome}
    D -- PERMIT --> E[Guarded business operation]
    D -- DENY --> F[Stop, safe denial + audit]
    D -- NOT_APPLICABLE --> F
    D -- STEP_UP --> G[Explicit step-up/approval workflow]
    D -- ERROR/TIMEOUT --> H{Retryable and budget left?}
    H -- No --> I[Fail closed, 503/controlled error]
    H -- Yes --> J[Bounded backoff]
    J --> K[Refresh trusted context / verify revision]
    K --> C
    E --> L{Commit outcome}
    L -- APPLIED --> M[Return committed result]
    L -- CONFLICT --> N[No blind mutation retry]
    L -- UNKNOWN --> O[Reconcile/idempotency lookup]
~~~

Sơ đồ có một nguyên tắc: **không có mũi tên từ DENY/ERROR trực tiếp đến business operation**. Nhánh timeout chỉ đi về **PDP evaluation**, không đi thẳng đến `E`.

Khi context đã thay đổi sau backoff, PDP phải dùng nguồn hiện hành và chính sách được chấp nhận, không copy `PERMIT` từ lần trước hoặc dùng actor/resource IDs do client tự gửi.

## 8. TypeScript: tách quyết định chính sách khỏi lỗi hạ tầng

Một anti-pattern phổ biến là `authorize(): Promise<boolean>` rồi `catch { return true }`. Khi lỗi transport và kết quả policy bị trộn, middleware có thể suy “không phải false ⇒ allow”.

Dùng **discriminated union** để buộc xử lý rõ các trường hợp:

~~~ts
type Action = "invoice.read" | "invoice.refund" |
              "invoice.export";

type VerifiedActor = {
  userId: string;
  activeTenantId: string;
  sessionId: string;
  sessionExpiresAtMs: number;
  roleRevision: number;
};

type TrustedInvoice = {
  id: string;
  tenantId: string;
  status: "PAID" | "REFUNDED" | "CANCELLED";
  version: number;
  refundableAmountMinor: number;
};

type AuthorizationContext = {
  actor: VerifiedActor;
  action: Action;
  invoice: TrustedInvoice;
  nowMs: number;
  requestFingerprint: string;
  policyVersion: string;
  membershipRevision: number;
  approvalId: string | null;
};

type AuthorizationResult =
  | {
      kind: "DECISION";
      effect: "PERMIT" | "DENY" | "NOT_APPLICABLE" |
              "STEP_UP_REQUIRED";
      reasonCode: string;
      policyVersion: string;
      evaluatedAtMs: number;
    }
  | {
      kind: "ERROR";
      code: "PDP_TIMEOUT" | "PDP_UNAVAILABLE" |
            "PIP_UNAVAILABLE" | "POLICY_CONFLICT" |
            "INVALID_CONTEXT";
      retryable: boolean;
    };

interface PolicyDecisionPoint {
  evaluate(
    context: AuthorizationContext,
    signal: AbortSignal
  ): Promise<AuthorizationResult>;
}

function isPermit(
  result: AuthorizationResult
): result is Extract<
  AuthorizationResult, { kind: "DECISION" }
> & { effect: "PERMIT" } {
  return result.kind === "DECISION" &&
         result.effect === "PERMIT";
}
~~~

**Điểm quan trọng:**

- `ERROR` không thể chứa `effect:"PERMIT"` trong schema.
- `DENY` là kết quả chính sách, không phải HTTP exception.
- `retryable` chỉ mô tả **có thể thử lại việc đánh giá**, không mô tả quyền nghiệp vụ.
- `policyVersion` và `evaluatedAtMs` hỗ trợ kiểm freshness; có version string **không tự tạo quyền**.
- `VerifiedActor` và `TrustedInvoice` chỉ được dựng sau authentication và lookup đúng tenant, không lấy nguyên từ request JSON.

Đây là code mô hình hóa contract, không phải một middleware xác thực hoàn chỉnh.

## 9. Retry classifier: chỉ retry lỗi kỹ thuật cho phép

Không dùng:

~~~ts
// SAI: mọi kết quả không phải PERMIT đều bị thử lại.
if (!isPermit(result)) {
  return retry();
}
~~~

Thay bằng classifier:

~~~ts
type RetryClassification =
  | { shouldRetry: true; reason: string }
  | { shouldRetry: false; reason: string };

function classifyAuthorizationRetry(
  result: AuthorizationResult
): RetryClassification {
  if (result.kind === "DECISION") {
    return {
      shouldRetry: false,
      reason: "DECISION_FINAL"
    };
  }

  if (result.code === "PDP_TIMEOUT" ||
      result.code === "PDP_UNAVAILABLE" ||
      result.code === "PIP_UNAVAILABLE") {
    return {
      shouldRetry: result.retryable,
      reason: "DEPENDENCY_TRANSIENT"
    };
  }

  return {
    shouldRetry: false,
    reason: "INVALID_OR_CONFLICTED_AUTH_CONTEXT"
  };
}
~~~

Chỉ retry `PIP_UNAVAILABLE` khi xác định lỗi thật sự transient. `POLICY_CONFLICT`, `INVALID_CONTEXT`, thiếu subject hoặc token sai không được tự chữa bằng cách dùng policy dễ tính hơn. `STEP_UP_REQUIRED` cần **workflow MFA/approval có thẩm quyền**, không phải vòng lặp PDP.

`SQL_CONFLICT`, `PAYMENT_UNKNOWN` hay `DB_DEADLOCK` thuộc lớp thực thi nghiệp vụ: chúng có retry/idempotency contract riêng, không được đưa vào classifier để “thử cho tới khi thành công”.

## 10. Bounded retry: deadline, backoff và jitter

Luồng ví dụ:

~~~text
Attempt 1 at T0:
  PDP -> ERROR(PDP_TIMEOUT)
  no side effect

Backoff with jitter.

Attempt 2 at T1:
  reload trusted context
  PDP -> DECISION(DENY)
  stop, no side effect

No attempt 3 hoping for PERMIT.
~~~

Wrapper pseudocode:

~~~ts
type AuthorizationOutcome =
  | { state: "ALLOWED"; policyVersion: string }
  | { state: "REJECTED";
      effect: "DENY" | "NOT_APPLICABLE" | "STEP_UP_REQUIRED" }
  | { state: "UNAVAILABLE"; code: string };

interface RetryDependencies {
  pdp: PolicyDecisionPoint;
  loadTrustedContext(): Promise<AuthorizationContext>;
  delay(ms: number, signal: AbortSignal): Promise<void>;
  nowMs(): number;
  jitterMs(attempt: number): number;
}

async function authorizeWithBoundedRetry(
  deps: RetryDependencies,
  signal: AbortSignal
): Promise<AuthorizationOutcome> {
  const maxAttempts = 3;
  const deadlineMs = deps.nowMs() + 900; // Example budget.

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    if (signal.aborted || deps.nowMs() >= deadlineMs) {
      return { state: "UNAVAILABLE", code: "BUDGET_EXHAUSTED" };
    }

    let ctx: AuthorizationContext;
    try {
      ctx = await deps.loadTrustedContext();
    } catch {
      return { state: "UNAVAILABLE", code: "PIP_NOT_READY" };
    }

    if (ctx.nowMs >= ctx.actor.sessionExpiresAtMs) {
      return { state: "REJECTED", effect: "DENY" };
    }

    let result: AuthorizationResult;
    try {
      result = await deps.pdp.evaluate(ctx, signal);
    } catch {
      result = {
        kind: "ERROR", code: "PDP_UNAVAILABLE",
        retryable: true
      };
    }

    if (isPermit(result)) {
      // Handler vẫn phải check freshness/guards tại commit.
      return {
        state: "ALLOWED",
        policyVersion: result.policyVersion
      };
    }

    if (result.kind === "DECISION") {
      return { state: "REJECTED", effect: result.effect };
    }

    const classification = classifyAuthorizationRetry(result);
    if (!classification.shouldRetry || attempt === maxAttempts) {
      return { state: "UNAVAILABLE", code: result.code };
    }

    const pauseMs = Math.min(
      deps.jitterMs(attempt),
      deadlineMs - deps.nowMs()
    );
    if (pauseMs <= 0) {
      return { state: "UNAVAILABLE", code: "BUDGET_EXHAUSTED" };
    }
    try {
      await deps.delay(pauseMs, signal);
    } catch {
      return { state: "UNAVAILABLE", code: "CANCELLED" };
    }
  }

  return { state: "UNAVAILABLE", code: "BUDGET_EXHAUSTED" };
}
~~~

**Giới hạn của pseudocode:** `loadTrustedContext` lỗi thì kết thúc ngay, nhưng có thể được retry bằng một chính sách PIP riêng, vẫn fail closed. PDP cần per-attempt timeout/AbortSignal có hiệu lực thật. Chỉ đặt deadline ngoài nhưng dependency treo mãi không đủ. Không dùng wrapper này để tự động retry **mutation**.

Một kết quả ALLOWED vẫn phải được kiểm policy/fact revision, subject, resource, approval và transaction guards; không coi nó là permission vĩnh viễn.

## 11. Backoff không tạo quyền

Một retry strategy nên dựa trên:

- **Số lần tối đa**, không loop vô hạn.
- **Deadline tổng** và ngân sách từng dependency.
- **Exponential backoff với jitter** để tránh thundering herd.
- **Retry-After** khi response thực sự thuộc loại retryable.
- **Cancellation** khi request bị hủy, session hết hạn hoặc deadline qua.
- **Retry budget** theo service/tenant/route và rate limit riêng.
- **Circuit breaker** để chặn load storm khi PDP/PIP down.
- **Observability** cho retry reason/count, không log raw auth tokens.

Jitter chỉ giảm tải, **không làm DENY thành PERMIT**. Một cấu hình `allowedStatusCodes=[403,429,500,503]` là sai vì coi `403` như lỗi tạm thời. `409/412` thường yêu cầu reload/review state và authorization lại, không mù quáng bỏ precondition.

## 12. Không đổi actor, action hoặc resource để “retry thành công”

Một fallback sai:

~~~text
Attempt 1:
  user u17; action invoice.refund; tenant t1; inv42
  PDP -> DENY

Attempt 2:
  user service:system; action invoice.update; tenant omitted
  PDP -> PERMIT
~~~

Lần thứ hai **không còn là cùng yêu cầu** mà là privilege escalation/confused deputy.

Một request identity envelope cần bảo toàn:

~~~text
authenticated actor + service caller
business action
trusted tenant + resource identity
canonical command fingerprint
approval/delegation metadata
requestId/traceId/idempotencyKey
policy version/revisions
~~~

Nếu user logout rồi login tài khoản khác, request cũ không được tiếp tục dưới actor mới mà không có một yêu cầu mới được xác thực và phân quyền. Khi token hết hạn, không retry dưới `service:system` để cho dễ thành công.

### Không bỏ tenant filter làm fallback

~~~ts
// SAI: bỏ tenant để "tìm được record".
const invoice = await db.invoice.findFirst({
  where: { id: request.invoiceId }
});
~~~

Nếu tenant bị thiếu hoặc không thể xác minh, **DENY/ERROR**, không query toàn hệ thống. Resource ID là đầu vào để định vị, không phải giấy phép đọc/ghi.

## 13. Cache PERMIT, cache DENY và policy revision

Một cached `PERMIT` có thể biến sự cố PDP thành cấp quyền trái phép:

~~~text
T0: u17 có invoice.refund(inv42), cache PERMIT.
T1: admin revoke role refund, approval hết hạn.
T2: PDP unavailable.
T3: API fallback cached PERMIT từ T0.
T4: API thực hiện refund trái policy hiện hành.
~~~

**Đây không phải retry an toàn, mà là authorization bypass qua stale cache.**

Cache key/decision proof cần xét:

~~~text
actor identity + session/token context
caller service + target audience nếu có
business action
tenant ID + resource ID/version
approval/delegation state và policy revision
role/ACL/membership revision
ABAC context/expiry
~~~

Cache key đầy đủ **chưa tự bảo đảm freshness**. Cần bounded TTL, invalidation, minimum policy revision, source consistency và recheck tại execution. Với mutation nhạy cảm, không tự dùng stale cached PERMIT làm quyết định cuối khi authority không xác minh được revoke.

Cached DENY stale có thể gây false denial sau khi user được cấp quyền. Giải pháp là invalidation/refresh hoặc **request mới** có đánh giá hợp lệ, **không tự đổi DENY thành ALLOW**. Cached PERMIT stale nguy hiểm hơn vì có thể gây data exposure/mutation trái quyền.

**Stale-while-revalidate** có thể chấp nhận cho dữ liệu công khai, nhưng không mặc định an toàn cho salary, secret, role grant, refund hay approval.

## 14. Policy fan-out: thiếu một điều kiện không thành PERMIT

Refund có thể yêu cầu:

~~~text
serviceActionAllowed
AND tenantMembershipActive
AND invoiceObjectAccess
AND refundApprovalValid
AND riskContextPermits
AND noExplicitDeny
~~~

Ví dụ:

~~~text
Service grant: PERMIT
Tenant membership: PERMIT
Object ACL: PERMIT
Approval validity: ERROR(PIP_UNAVAILABLE)
=> Final = INDETERMINATE / NOT PERMIT
~~~

Không cho phép chỉ vì “3 trong 4 checks thành công”. Các combining algorithms (deny-overrides, permit-overrides, first-applicable...) phải do **PAP định nghĩa và được test**, không tự thay trong catch handler lúc dependency lỗi.

`NOT_APPLICABLE` không phải wildcard: action mới chưa có policy phải bị chặn theo deny-by-default.

### Partial responses

PIP có thể trả dữ liệu không đầy đủ:

~~~json
{
  "actorId": "u17",
  "tenantId": "t1",
  "membershipActive": true,
  "refundGrant": null,
  "completed": false
}
~~~

Không diễn giải `null`/field vắng thành `true`. Parser phải phân biệt `false`, `missing`, `null` và `unavailable`. Một dữ kiện cấp quyền bắt buộc còn thiếu thì **không PERMIT**.

## 15. Circuit breaker, hedged requests và replica fallback

Circuit breaker nên giảm tải khi PDP lỗi:

~~~text
CLOSED: PDP bình thường.
OPEN: PDP unavailable -> fail closed cho protected action.
HALF_OPEN: probe có giới hạn -> evaluate theo policy.
~~~

Sai:

~~~ts
// SAI: breaker mở thành chế độ allow.
if (breaker.isOpen()) {
  return { effect: "PERMIT" };
}
~~~

### Replica conflict

Một tối ưu nguy hiểm là gửi song song tới nhiều PDP và chọn `PERMIT` đầu tiên:

~~~text
Replica A: policy rev=102, role revoked -> DENY.
Replica B: policy rev=101, cached grant -> PERMIT.
Chooser: "first permit wins" -> bypass.
~~~

Cần minimum accepted revision, stale-replica rejection, consistency/quorum hoặc primary read tùy risk. **Conflict không cho phép chọn bản dễ tính hơn**.

Hedged calls/retries phải có deadline, cancellation, concurrency cap và monitoring. Không cho client tạo hàng trăm lần đánh giá rồi chọn kết quả thuận lợi.

## 16. 401/403, token refresh và thay đổi quyền hợp lệ

Một client có thể xử lý 401 expired access token bằng refresh **ở tầng xác thực**:

~~~text
Request with expired token -> 401.
Client obtains a new credential through valid auth flow.
Client sends NEW authenticated request.
Server re-evaluates current action/resource/policy.
~~~

Refreshed token có signature hợp lệ vẫn có thể thiếu `invoice.refund`. Refresh token/login lại không chứng minh action đã được duyệt.

**403 DENY** không phải 401 expired token:

- Không tự refresh nhiều lần rồi retry tới khi 200.
- Không đổi account/tenant/service identity để kiếm PERMIT.
- Có thể chỉ dẫn user tới workflow yêu cầu quyền/approval.
- Sau grant/approval **thật** và request mới, backend đánh giá lại.
- Nếu role đổi bất thường, giữ revision và audit để phân biệt policy update với cache inconsistency.

Một thay đổi quyền hợp lệ có thể tạo PERMIT ở một yêu cầu tương lai; điều này **không mâu thuẫn** nguyên tắc “không retry thành permit”. Sự cho phép đến từ quyền được xác minh, không phải số lần retry.

## 17. HTTP status là contract, không phải authority

| HTTP | Tình huống | Hành vi |
|---|---|---|
| 401 | Thiếu/expired authentication | Login/refresh hợp lệ, re-authz |
| 403 | Authenticated nhưng DENY | Dừng; không retry tìm PERMIT |
| 404 | Resource invisible theo policy | Không dò ID, không lộ existence |
| 409 | Resource version/state conflict | Reload + review, không bỏ guard |
| 412/428 | Precondition sai/thiếu | Xem lại, giữ version/If-Match |
| 422 | Input nghiệp vụ sai | Sửa command, request mới |
| 429 | Rate limit | Bounded backoff, reauthorize khi xử lý |
| 503 | PDP/PIP/service unavailable | Fail closed, retry evaluation có giới hạn |
| 504 | Timeout, commit outcome có thể unknown | Reconcile/idempotency lookup |
| 202 | Accepted/queued | Worker vẫn cần kiểm quyền khi execute |
| 200/201 | Thành công theo API contract | Chỉ xác nhận outcome mà API bảo đảm |

HTTP status từ proxy/CDN không là quyết định PDP. Không để CDN trả cached 200 chứa dữ liệu nhạy cảm sau khi quyền bị revoke. `retryable:true` trong error body chỉ hướng dẫn transport, **không cấp action permission**.

## 18. DENY/timeout cũng không được lộ dữ liệu

Một error trả metadata trái quyền:

~~~json
{
  "error": "NOT_ALLOWED",
  "invoiceExists": true,
  "owner": "u29",
  "tenantId": "t2",
  "requiredRole": "tenant_owner"
}
~~~

Nếu `u17@t1` dò `inv44@t2`, response đã lộ existence/tenant/owner và policy nội bộ.

Cần:

1. Error public ngắn gọn và nhất quán, không lộ policy graph hoặc resource metadata.
2. 403/404 theo existence policy, không tạo enumeration oracle qua status/timing.
3. Audit nội bộ có reason code và quyền xem riêng, không log raw tokens/PII.
4. Không trả cached PERMIT/role data của actor khác trong error details.
5. Rate limit các lần dò BOLA/cross-tenant và retry bất thường.
6. Không cho client chỉ định policyVersion/role như một “recovery option”.
7. Không dùng error `Retry-After` để tiết lộ secret state.

**Deny safely không chỉ là không chạy mutation, mà còn không đọc/trả/log dữ liệu ngoài quyền.**

## 19. Permission còn đúng ở thời điểm data access?

PDP PERMIT tại T0 nhưng điều kiện tài nguyên đổi ở T1:

~~~text
T0: u17 có invoice.read(inv42), PDP PERMIT.
T1: invoice inv42 đổi ACL/tenant, role u17 bị revoke.
T2: repository đọc WHERE id=inv42.
T3: dữ liệu bị trả cho actor ngoài quyền.
~~~

Cần query có **tenant, object, ACL/revision guards**, không retry bằng cách bỏ guard.

~~~sql
-- $1 trustedTenantId, $2 invoiceId,
-- $3 authenticatedUserId, $4 expectedAclRevision.
SELECT i.id, i.status, i.total_minor
FROM invoices AS i
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.acl_revision = $4
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = i.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM invoice_read_grants AS g
    WHERE g.tenant_id = i.tenant_id
      AND g.invoice_id = i.id
      AND g.user_id = $3
      AND g.active = TRUE
  );
~~~

Đây là predicate minh họa grant-based access, chưa bao gồm mọi RBAC/ReBAC/field-level rule. Nếu query trả 0 hàng, **không retry bằng cách bỏ `acl_revision`, `tenant_id` hay object grant**. RLS/DB role là lớp bổ trợ, không tự cấp quyền cho end user.

## 20. Guarded mutation: không nới WHERE sau lỗi

Một fallback sai:

~~~ts
// SAI: SQL có guard không đổi row, nên retry command rộng.
let changed = await db.refundIfAllowed(invoiceId, actor);
if (changed === 0) {
  changed = await db.refundById(invoiceId); // Bypass.
}
~~~

Refund cần đủ:

- Authenticated actor có `invoice.refund` đúng tenant.
- Invoice thuộc tenant, status hợp lệ, amount/currency chính xác.
- Object permission, active membership và không có explicit deny.
- Approval/step-up hợp lệ cho **đúng invoice, amount, recipient, executor**.
- Resource version, refundable limit và workflow state hiện hành.
- Idempotency và audit cho side effect.

Ví dụ `UPDATE` có guards:

~~~sql
-- $1 trustedTenantId, $2 invoiceId
-- $3 authenticatedActorId, $4 expectedVersion
-- $5 amountMinor, $6 approvalId
UPDATE invoices AS i
SET status = 'REFUND_PENDING',
    version = i.version + 1
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.status = 'PAID'
  AND i.version = $4
  AND i.refundable_amount_minor >= $5
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = i.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM invoice_refund_grants AS g
    WHERE g.tenant_id = i.tenant_id
      AND g.invoice_id = i.id
      AND g.actor_id = $3
      AND g.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM refund_approvals AS a
    WHERE a.id = $6
      AND a.tenant_id = i.tenant_id
      AND a.invoice_id = i.id
      AND a.amount_minor = $5
      AND a.status = 'APPROVED'
      AND a.expires_at > CURRENT_TIMESTAMP
  )
RETURNING i.id, i.version;
~~~

Ví dụ còn cần check currency/recipient/fingerprint/SoD và transaction lock/consume approval trong sản phẩm thật; nó **không tự gửi tiền**. Authorization ở PEP vẫn phải kiểm đúng business action và policy, không chỉ dựa query.

Nếu `UPDATE` trả 0 rows, đây là `NOT_APPLIED`/`CONFLICT`/`DENY` tùy policy, **không phải lời mời bỏ guard để retry**.

### Approval one-time phải tiêu thụ nguyên tử

~~~text
BEGIN TRANSACTION
  Lock approval/token và resource theo thứ tự ổn định.
  Verify status, actor, tenant, action,
         amount/currency/recipient/fingerprint, expiry.
  Guarded UPDATE invoice.
  Conditionally consume approval/token, check row count.
  Insert audit/outbox.
COMMIT only if all steps succeed.
~~~

Nếu approve/token consume nằm ngoài transaction, có race/replay. Nếu permission ở service khác, cần revision/consistency contract; SQL row locks tại đây không tự khóa role ở hệ thống khác.

## 21. Timeout sau commit khác timeout trước commit

~~~text
POST /invoices/inv42/refund
  -> server checks PERMIT
  -> DB commits REFUND_PENDING + outbox
  -> network drops response
  -> client observes 504
~~~

Client không biết lệnh đã commit. Nếu retry mù quáng, hệ thống có thể gửi hai refund requests ra payment provider.

Quy trình an toàn:

1. Có idempotency key, operation ID hoặc provider transaction ID.
2. Gắn key với authenticated actor/service, tenant, action, resource, canonical command fingerprint và approval.
3. Ghi durable operation record và outbox trong transaction.
4. Nếu response mất, dùng authenticated status lookup/đúng idempotency contract để lấy committed result.
5. Không gọi lại business mutation khi lần đầu đã commit.
6. Nếu external provider trả UNKNOWN, reconcile theo transaction reference và provider idempotency.
7. Không thay actor, tenant, amount hoặc recipient để dùng lại key.
8. Audit `PERMIT`, `PENDING`, `COMMITTED`, `UNKNOWN` và `NOT_APPLIED` riêng.

**Timeout không chứng minh action chưa thực thi.** Retry business command cần idempotency/reconciliation, không chỉ retry PDP.

## 22. Idempotency key không phải authorization token

Ví dụ:

~~~http
POST /tenants/t1/invoices/inv42/refund
Authorization: Bearer <user-access-token>
Idempotency-Key: refund-inv42-attempt-42
Content-Type: application/json

{"amountMinor":300000,"currency":"VND"}
~~~

Idempotency record có thể chứa:

~~~text
authenticated actor/service identity
tenant ID + resource ID + action
canonical command fingerprint
idempotency key digest
approval/request ID
operation state: PENDING/COMMITTED/FAILED/UNKNOWN
committed outcome + expiry
~~~

Một actor khác không được reuse key để xem kết quả nhạy cảm hoặc thừa kế quyền. Status lookup vẫn có authorization. Nếu cùng key nhưng command/tenant/recipient khác, xử lý conflict/deny.

**Idempotency giúp tránh side effect lặp, không cấp quyền.** HTTP retry, queue at-least-once hay transaction retry do deadlock đều phải đáp ứng one-operation semantics.

## 23. 409/412 và resource version không phải lỗi để retry mù quáng

Invoice thay đổi:

~~~text
T0: PDP PERMIT for inv42 version 7.
T1: actor khác refund/cancel, version -> 8.
T2: UPDATE WHERE version=7 returns 0 rows.
~~~

**Sai:** Tự thay `expectedVersion=8` để UPDATE thành công trong khi approval/command được duyệt trên version 7.

**Đúng:**

1. Không apply ở T2.
2. Trả `409 Conflict` hoặc precondition failed theo contract.
3. Load lại resource theo tenant/object permission.
4. Kiểm actor/action/approval/policy hiện hành.
5. Nếu thay đổi ảnh hưởng business intent, yêu cầu user review/approval lại.
6. Chỉ tạo command mới với version mới nếu rule cho phép và có evidence hợp lệ.
7. Với read retries, vẫn enforce row/object/field quyền trên dữ liệu mới.

Optimistic concurrency là lớp điều kiện nghiệp vụ, **không tự chứng minh quyền**. Cả authorization, resource state và version guard đều phải đạt.

## 24. Re-authenticate và re-authorize ở mỗi attempt thực thi hợp lệ

Một dòng thời gian:

~~~text
Attempt #1:
  session valid, role/approval active, PDP PERMIT.
  guarded DB mutation fails transiently before commit.

Between attempts:
  admin revokes role;
  token/approval expires.

Attempt #2:
  reuse PERMIT from attempt #1 => unsafe.
~~~

Lần thực thi tiếp theo cần:

- Xác minh session/token actor còn hợp lệ, đúng audience.
- Không tự đổi end user thành `service:system`.
- Load current membership, object/ACL, approval và context.
- Giữ action/tenant/resource/canonical command fingerprint.
- Đánh giá đúng policy version/revision có thẩm quyền.
- Recheck resource state/version/approval trong transaction.
- Nếu DENY/INDETERMINATE/STEP_UP, dừng không side effect.
- Nếu attempt 1 có thể đã commit, reconcile/idempotency **trước khi mutate lại**.

### Committed authorization artifact là mô hình riêng

Một số async workflow có thể cấp **operation-specific grant có scope** ngay từ lúc enqueue/approve, cho phép tiếp tục dù user session gốc hết hạn. Artifact phải có issuer, actor/service principal, action, tenant, resource, fingerprint, TTL, revoke semantics và audit. Đây là một **chính sách được định nghĩa trước**, không phải “lấy Boolean `wasPreviouslyAuthorized` từ queue”.

## 25. Async worker và queue retry không nâng quyền

~~~text
u17 -> API: export invoice data
API -> queue: export job
worker -> storage: create CSV
~~~

Message minh họa:

~~~json
{
  "jobId": "job42",
  "requestedBy": "u17",
  "tenantId": "t1",
  "action": "invoice.export",
  "fields": ["id", "amount", "paymentDetails"],
  "attempt": 4
}
~~~

`attempt=4` không tự cấp quyền `paymentDetails`. Worker phải xác minh trusted producer/job provenance, requester/delegation hoặc committed grant, tenant, object, field permissions và approval theo execution contract.

Sai:

~~~ts
// SAI: gặp lỗi authz là chạy với DB role mạnh.
try {
  await exportWithUserPermissions(job);
} catch {
  await exportAsSystem(job);
}
~~~

An toàn hơn:

1. Verify workload identity và authoritative job record.
2. `DENY` là trạng thái cuối của execution đó, không retry vô hạn.
3. `PDP_UNAVAILABLE` chỉ retry policy evaluation có giới hạn.
4. Giữ immutable tenant/resource/action/fields/fingerprint.
5. Không đổi sang root/service identity để “chạy cho xong”.
6. Check per-row/per-field và download authorization.
7. Revalidate khi ACL/classification/membership thay đổi.
8. Export jobs có idempotency, private storage, expiry và cleanup.
9. Audit actor, worker, attempts, decision, output scope và outcome.

### Dead-letter queue không cấp lại quyền

Job hết retry budget được đưa vào DLQ để điều tra. **Requeue/replay DLQ phải qua authorization/provenance check**; không cho admin “replay all” bằng root identity làm bypass. Không reset expired approval hoặc stale version để job cũ chạy thành công.

## 26. Service-to-service retry và confused deputy

Một flow:

~~~text
u17 (không có quyền refund)
  -> order-service
  -> payment-service
  -> invoice-service
~~~

Nếu `order-service` gọi downstream bị 403 rồi retry bằng **service token đặc quyền**, `invoice-service` có thể thấy service caller hợp lệ nhưng **mất original user/delegation**, tạo confused deputy.

Cần:

- Phân biệt caller workload và original user/actor chain.
- Exact audience/scope của service token; không dùng token dành cho service khác.
- Nếu action đại diện user, kiểm **quyền service và quyền user**.
- Không forward raw user token sai audience.
- Không tin `X-User-Id`/`X-Tenant-Id` do caller tự khai.
- Không cho retry dùng `internal=true`, `skipAuthz`, `adminService`.
- Khi token exchange/refresh, target vẫn re-authz action/resource.
- Service mesh mTLS chỉ xác thực peer, không cấp permission refund.
- Worker/service call cần idempotency và duplicate-safe business state.

**Mỗi hop retry là cơ hội để mất security context.** Preserve trusted provenance và deny nếu thiếu.

## 27. Batch operations, pagination và stream retry

Một batch export hoặc bulk update có hàng nghìn objects:

~~~text
Batch:
  inv41@t1 permitted
  inv42@t1 denied
  inv43@t2 denied
~~~

**Sai:** PDP trả DENY cho một item thì retry toàn batch bằng query khác, hoặc filter denied IDs rồi đọc full data để debug. Cũng sai nếu một item PERMIT được dùng cho mọi rows.

Cần xác định rõ:

- **All-or-nothing:** Nếu một item không hợp lệ/không đủ quyền, không commit bất kỳ item nào.
- **Partial success:** Chỉ commit các item đã PERMIT riêng; response/log không lộ metadata các denied items ngoài scope.
- **Per-item authorization:** Tenant/object/field/action/approval/version cho từng item.
- **Per-item idempotency:** Retry chỉ xử lý phần chưa commit và vẫn kiểm quyền hiện hành.
- **Cursor/pagination:** Cursor chỉ là vị trí; mỗi page/reconnect phải giữ actor/tenant/ACL/field scope.
- **Streaming:** Không vì connection/subscription đã PERMIT mà các events sau tự được phép.
- **Queue fan-out:** Không copy broad PERMIT vào child jobs dùng cho tenants khác.

Một cursor `Last-Event-ID` không là permission. Khi replay sau disconnect, server kiểm scope và từng event theo policy tương ứng. Nếu quyền đã revoke, **không phát buffered events chỉ vì chúng vào queue trước đó**.

## 28. External side effects: refund không có transaction toàn hệ thống

Với payment gateway, cloud provider, KMS, email service, PostgreSQL transaction **không thể tự rollback external side effect**.

Một durable flow:

~~~text
AUTHORIZED + approved command
   -> OPERATION_RESERVED in local transaction
   -> outbound request with provider idempotency key
   -> provider responds SUCCESS / FAILURE / UNKNOWN
   -> reconciliation, verify actual status
   -> COMPLETED or FAILED/COMPENSATION_REQUIRED
~~~

Nếu HTTP call tới provider timeout, kết quả `UNKNOWN`, không retry một refund mới chỉ để “được 200”. Dùng provider transaction reference/idempotency semantics, status lookup và reconciliation.

**PERMIT là quyền thực thi command cụ thể**, không bảo đảm external operation đã thành công. `APPLIED` chỉ khi có bằng chứng side effect đúng contract; audit không ghi hoàn tiền thành công chỉ từ PDP PERMIT hoặc 202 ACCEPTED.

Nếu approval token one-time, tiêu thụ/reserve nó theo durable execution design, không phát lại token sau timeout để chạy refund thứ hai. Các hệ thống không có provider idempotency mạnh phải có quy trình manual reconciliation hoặc compensation, không hứa exactly-once.

## 29. Retry storm, thundering herd và tấn công availability

Khi PDP/PIP bị lỗi, một thư viện có thể retry không giới hạn:

~~~text
1 original request
  -> gateway retries 3x
  -> service retries 3x
  -> SDK retries 3x
  -> worker retries 3x
  = amplification across layers
~~~

Hậu quả:

- PDP overload nặng hơn, latency cao và tăng lỗi.
- Rate-limit/authentication service bị DoS.
- Logs/brokers bị flood, khó phân biệt attacks.
- Các authorizations hợp lệ cũng bị ảnh hưởng.
- Người vận hành có thể bật unsafe `allowOnFailure` để chữa cháy.

Biện pháp:

- **Một owner của retry policy** cho mỗi operation boundary; hạn chế retries chồng tầng.
- Global/per-tenant/per-subject retry budgets và deadlines.
- Exponential backoff+jitter, circuit breaker, bulkhead isolation.
- Server trả `Retry-After` phù hợp khi biết recovery window.
- Không retry 403/invalid token/invalid input.
- Idempotency trên mutations.
- SLO/alert khi authorization dependency unavailable.
- Tránh trả raw decision details trong errors.
- **Runbook tuyệt đối không có bước tạm cho phép mọi internal requests**.

## 30. Policy deployment, feature flags và emergency fallback

Một policy rollout mới có bug khiến nhiều yêu cầu bị DENY/ERROR. Hướng khắc phục đúng:

1. Dừng rollout hoặc rollback về **policy version đã được PAP phê duyệt**, với audit/authorization của người vận hành.
2. Kiểm compatibility giữa PEP/PDP/PIP và dữ liệu roles/scopes.
3. Bảo toàn explicit deny và tenant boundaries.
4. Kiểm version/replica consistency, invalidate caches phù hợp.
5. Test policy sau rollback trước khi khôi phục traffic.
6. Không dùng `if (policyError) return PERMIT`.
7. Nếu mở cơ chế emergency access, dùng **break-glass policy riêng** với actor, scope, TTL, approval/monitoring, không tạo fallback bí mật.

### Feature flag nguy hiểm

~~~ts
// SAI: bật flag "tạm thời" để bypass bảo mật.
if (!flags.authzEnabled) {
  return { effect: "PERMIT" };
}
~~~

Tắt cơ chế authorization để tăng availability có thể khiến mọi tenant, BOLA/BFLA và high-risk actions bị lộ. Một flag có thể điều khiển **định tuyến sang PDP backup đã kiểm**, nhưng không được làm thiếu quyền trở thành đủ quyền.

## 31. Audit: retry attempts không được báo thành công giả

Audit cần phân biệt **quyết định quyền**, **lỗi đánh giá**, **attempt retry** và **kết quả thực thi**.

Một event khi PDP timeout:

~~~json
{
  "eventType": "authorization.evaluation",
  "actorId": "u17",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.refund",
  "attempt": 1,
  "decisionKind": "ERROR",
  "errorCode": "PDP_TIMEOUT",
  "retryable": true,
  "outcome": "NO_SIDE_EFFECT",
  "policyVersion": "refund-v4",
  "requestId": "req42"
}
~~~

Lần retry tiếp theo DENY:

~~~json
{
  "eventType": "authorization.evaluation",
  "actorId": "u17",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.refund",
  "attempt": 2,
  "decisionKind": "DECISION",
  "effect": "DENY",
  "reasonCode": "REFUND_GRANT_MISSING",
  "outcome": "NOT_APPLIED",
  "policyVersion": "refund-v4",
  "requestId": "req42"
}
~~~

Với một operation đã PERMIT nhưng SQL update không commit:

~~~json
{
  "eventType": "authorization.enforcement",
  "actorId": "u20",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.refund",
  "authorizationDecision": "PERMIT",
  "operationOutcome": "CONFLICT",
  "affectedRows": 0,
  "attempt": 1,
  "requestId": "req44"
}
~~~

**Không log `APPLIED` chỉ vì PDP PERMIT hoặc HTTP status từ một dependency là 200.** Operation outcome phải phản ánh việc commit/delivery thật theo hợp đồng. Với external provider, lưu `UNKNOWN/PENDING` đến khi reconciliation xác nhận.

### Những gì cần đo

- Tỷ lệ `DENY` theo action/tenant/service, không diễn giải tự động là lỗi hệ thống.
- `INDETERMINATE`/`PDP_TIMEOUT`/`PIP_UNAVAILABLE` và retry count.
- Requests bị chặn vì retry budget exhausted/circuit OPEN.
- Policy/role/ACL revisions khác nhau giữa replicas.
- Cached ALLOW sử dụng sau revoke hoặc quá freshness window.
- Mutation `PERMIT` nhưng affectedRows=0/rollback.
- Số external operation UNKNOWN và thời gian reconciliation.
- Queue retries, DLQ replays và attempts trên job bị DENY.
- Các lỗi `401/403/404` tăng đột biến theo actor/IP/client.
- Bất kỳ dấu hiệu fallback `allowOnError` hoặc skip-authz path.
- Actor/tenant/action drift giữa các attempts cùng request ID.

### Redaction và integrity của audit

Không ghi raw access token, approval token, session cookie, bank details, nội dung export hay sensitive resource fields. Audit decision metadata cũng có thể tiết lộ resource IDs/tenant relations, nên phải có quyền đọc/audit retention/integrity riêng. Một correlation ID hữu ích, nhưng **không là permission**.

## 32. Kịch bản tấn công “retry thành PERMIT” và phòng vệ

### A. PDP timeout ⇒ allow

~~~ts
// SAI.
try {
  return await pdp.evaluate(context);
} catch {
  return "PERMIT";
}
~~~

**Phòng vệ:** Typed ERROR vs DECISION, PEP fail closed, alerts và no-side-effect tests.

### B. 403 được retry đến khi trả 200

Client retry 403 hàng trăm lần cho tới một backend replica lỗi policy. **Phòng vệ:** 403 terminal, consistent policy versions, rate limiting, không chọn first PERMIT từ stale replicas.

### C. Bỏ tenant guard sau lỗi DB

~~~text
First query: WHERE tenant_id=t1 AND id=inv42 -> no row.
Fallback: WHERE id=inv42 -> returns another tenant's row.
~~~

**Phòng vệ:** Tenant/object scope là bất biến, không có "relaxed retry" query.

### D. Dùng root worker credential sau DENY

Job export bị DENY, worker đổi sang `service:system` để “không bỏ sót báo cáo”. **Phòng vệ:** Worker principal/action scope riêng, trusted provenance, fail closed, không đổi subject.

### E. Stale cached PERMIT sau revoke

Role refund của u17 bị revoke nhưng cache cũ vẫn dùng khi PDP lỗi. **Phòng vệ:** Revision/invalidation/recheck trước commit, không dùng stale grant làm fallback.

### F. Hedged request chọn PERMIT đầu tiên

PDP replica v101 PERMIT, v102 DENY, chooser ưu tiên PERMIT để giảm latency. **Phòng vệ:** Minimum accepted version, consistency và conflict fail closed.

### G. Token refresh được hiểu thành cấp quyền

User không có `invoice.refund`, nhưng client refresh token rồi tự động lặp refund. **Phòng vệ:** Refresh xử lý authentication, backend luôn PDP trên business action hiện hành.

### H. Retry 409 bằng cách bỏ expectedVersion

Approval tính cho inv42 version 7, retry dưới version 8 và vẫn cho apply. **Phòng vệ:** Guard/version conflict, reload/reapproval khi cần, không bỏ precondition.

### I. Retry sau timeout tạo hai refunds

Payment gateway có thể đã thực thi request #1, client thử lại với key mới. **Phòng vệ:** Provider idempotency/reconciliation, durable operation ID, không blind retry.

### J. Queue retry làm sống lại approval expired

Job có approval token đã hết hạn nhưng worker set `ignoreExpiry=true` ở lần thử thứ 5. **Phòng vệ:** Token/approval validity tại execution, bounded retry, reissue theo policy.

### K. Partial PDP result bị parse như true

PIP trả `membershipActive=true` nhưng `refundGrant=null`; code dùng `Boolean(result)` hoặc default `true`. **Phòng vệ:** Strict schema, full fact completeness check, no PERMIT khi thiếu dữ kiện.

### L. Retry từ 404 lộ resource existence

Client thử ID tới khi API lộ khác biệt 403/404 hoặc owner metadata. **Phòng vệ:** Existence policy nhất quán, errors tối thiểu và rate limiting.

### M. Policy circuit breaker OPEN ⇒ bypass

Một feature flag/incident switch tắt enforcement khi hệ thống chịu tải. **Phòng vệ:** Circuit OPEN trả fail-closed/503; emergency policy tường minh riêng nếu có.

### N. Retry bulk chỉ kiểm item đầu

Item inv41@t1 PERMIT, item inv42 DENY, item inv43@t2 DENY. Batch retry dùng grant của inv41 cho mọi item. **Phòng vệ:** Per-item/tenant/object checks, rõ all-or-nothing hoặc partial semantics.

### O. GraphQL/gRPC/legacy route bỏ qua PEP

REST endpoint trả 403, client retry cùng action qua gRPC method không kiểm quyền. **Phòng vệ:** Business action registry và PEP tại mọi entry point, integration tests.

### P. Retry với actor khác sau logout

Request u17 bị 403, browser login u18 admin và tự chạy lại request cũ mà không review. **Phòng vệ:** Session actor binding, không tự chuyển ownership của command; user mới cần explicit action và authorization mới.

### Q. Không phân biệt PDP PERMIT với DB commit

PDP PERMIT, UPDATE 0 rows; code “retry by ID” cho đến khi ghi thành công. **Phòng vệ:** Conditional writes không nới guard, audit NOT_APPLIED và xử lý conflict.

### R. Retry trong các lớp nhân lên vô hạn

Gateway/SDK/worker mỗi lớp retry nhiều lần khiến PDP quá tải; operator bật allow-on-error. **Phòng vệ:** Retry owner, shared budgets, jitter/backoff/circuit, không emergency bypass.

## 33. Ma trận kiểm thử chống retry thành PERMIT

| Test case | Kỳ vọng bảo mật |
|---|---|
| PDP PERMIT đầy đủ, resource hợp lệ | Có thể xử lý qua guarded operation |
| PDP DENY | Không retry authorization tự động, không side effect |
| PDP NOT_APPLICABLE | Không tự PERMIT |
| PDP STEP_UP_REQUIRED | Chờ workflow MFA/approval hợp lệ |
| PDP INDETERMINATE | Không execute; có thể retry evaluation bounded |
| PDP timeout 1 lần rồi DENY | Dừng ngay ở DENY |
| PDP timeout liên tiếp hết budget | 503/controlled error, no mutation |
| PDP timeout rồi PERMIT hợp lệ từ authority hiện hành | Chỉ tiếp tục nếu policy/revision/guards đạt |
| PIP thiếu refundGrant nhưng có membership | Không suy true từ dữ kiện thiếu |
| PIP trả malformed JSON/null | Fail closed |
| Unknown action chưa có policy | DENY |
| Explicit deny cùng với permit ở rule khác | Theo combining policy, không bị bỏ qua |
| PDP replica stale PERMIT sau revoke | Không dùng làm authority |
| Hedged PDP có DENY rev102 và PERMIT rev101 | Không chọn first PERMIT |
| Cached PERMIT từ trước role revoke | Không dùng ngoài freshness contract |
| Cache miss và PDP unavailable | Không fallback allow |
| Cached DENY stale sau grant mới | Refresh/re-evaluate, không đổi deny thành true |
| Circuit breaker OPEN | Không PERMIT |
| Circuit breaker HALF_OPEN lỗi | Không PERMIT |
| JWT expired request -> 401 | Không business side effect |
| Client refresh token sau 401 | Re-authn và re-authz, không tự tăng permission |
| User thiếu permission -> 403 | Không retry until success |
| Client đổi user/tenant trong retry | Command cũ không tự chuyển actor |
| Token có scope khác audience | DENY |
| Request tự gửi `X-User-Id=admin` | Không đổi authenticated subject |
| Resource inv44@t2 qua URL t1 | Không cross-tenant read/write |
| Retry query bỏ tenant/object filter | Test phát hiện bypass |
| Input client yêu cầu `skipAuthorization=true` | Ignore/reject |
| Refund approval đã expired | DENY ở attempt mới |
| Refund approval đã consumed | Không reuse |
| Resource version từ 7 -> 8 | CONFLICT, không bỏ guard |
| SQL UPDATE 0 rows | NOT_APPLIED, không retry rộng hơn |
| Approval token one-time 2 concurrent requests | Tối đa một side effect |
| DB transaction rollback | Không audit APPLIED |
| HTTP timeout trước commit | Có thể retry an toàn khi idempotency/permission hợp lệ |
| HTTP timeout sau commit | Reconcile, không mutation lại |
| Same idempotency key, same canonical command | Trả original outcome theo contract |
| Same key, khác actor/tenant/amount | Không thừa kế quyền/kết quả |
| Payment provider UNKNOWN | Reconcile/provider idempotency |
| Queue job DENY ở attempt 3 | Không nâng service identity/permissions |
| Queue replay sau role revoke | Không thực thi ngoài policy |
| DLQ replay của approval expired | Không hồi sinh approval |
| Bulk một item khác tenant | Không commit item trái quyền |
| Stream reconnect sau revoke | Không phát event mới trái quyền |
| GraphQL/gRPC trực tiếp không qua gateway | PEP đích vẫn chặn |
| Rate limit 429 | Bounded retry, vẫn authz |
| Error 404/403 chứa owner của t2 | Không leak |
| Audit ghi PERMIT nhưng commit failed | Outcome NOT_APPLIED/CONFLICT |
| Logs chứa raw access/approval tokens | Test thất bại |
| Retry storms ở gateway + SDK + worker | Budgets/circuit bảo vệ, không fail-open |
| Policy rollout lỗi | Fail closed hoặc rollback policy được duyệt |

### Unit tests cho retry classifier

~~~ts
const denyResult: AuthorizationResult = {
  kind: "DECISION",
  effect: "DENY",
  reasonCode: "REFUND_GRANT_MISSING",
  policyVersion: "refund-v4",
  evaluatedAtMs: 1000
};

const retryableError: AuthorizationResult = {
  kind: "ERROR",
  code: "PDP_TIMEOUT",
  retryable: true
};

const conflictingPolicy: AuthorizationResult = {
  kind: "ERROR",
  code: "POLICY_CONFLICT",
  retryable: false
};

expect(classifyAuthorizationRetry(
  denyResult
).shouldRetry).toBe(false);

expect(classifyAuthorizationRetry(
  retryableError
).shouldRetry).toBe(true);

expect(classifyAuthorizationRetry(
  conflictingPolicy
).shouldRetry).toBe(false);
~~~

### Integration test một lỗi bảo mật nghiêm trọng

~~~ts
it("PDP timeout không thực hiện refund", async () => {
  fakePdp.replyWithTimeout();
  const result = await http.post(
    "/tenants/t1/invoices/inv42/refund",
    approvedPayload,
    { authUser: "u17" }
  );

  expect(result.status).toBe(503);
  expect(await paymentGateway.refundCount("inv42")).toBe(0);
  expect(await db.outboxRefundCount("inv42")).toBe(0);
});

it("DENY không được retry tới PERMIT giả", async () => {
  fakePdp.replySequence([
    { kind: "DECISION", effect: "DENY",
      reasonCode: "NO_REFUND_GRANT",
      policyVersion: "refund-v4", evaluatedAtMs: 1000 },
    { kind: "DECISION", effect: "PERMIT",
      reasonCode: "STALE_REPLICA",
      policyVersion: "refund-v3", evaluatedAtMs: 900 }
  ]);

  const response = await requestRefundAs("u17", "t1", "inv42");
  expect(response.status).toBe(403);
  expect(fakePdp.calls()).toBe(1);
  expect(await db.refundEffects("inv42")).toBe(0);
});
~~~

Đây là pseudocode test: bộ kiểm thử cần triển khai `fakePdp`/`http`/`approvedPayload`/`db`; tình huống timeout phải chờ hết ngân sách retry đã cấu hình. Kiểm thử tích hợp cần dùng policy/tenant fixtures trong DB, mô phỏng lỗi mạng, request đồng thời và xác minh **side effects thực tế**, không chỉ HTTP status.

## 34. Bài tập thực hành: retry không thành PERMIT

Giả sử hệ thống:

~~~text
User u17:
  authenticated, tenant=t1
  thiếu invoice.refund
  chỉ có invoice.readSummary(inv42)

Invoice inv42:
  tenant=t1, status=PAID, version=7
  amount=1,000,000 minor units

PDP replicas:
  A: rev102 (current), DENY refund for u17
  B: rev101 (stale), PERMIT refund for u17

Additional conditions:
  Approval refund at42 expired
  Service may have timeout/retry
  Payment gateway uses idempotency keys
~~~

**Câu hỏi:**

1. u17 gửi refund, PDP rev102 trả DENY. Client có nên retry ngay đến khi nhận PERMIT không?
2. Nếu PDP timeout thay vì DENY, server có thể làm gì?
3. `INDETERMINATE` khác `DENY` về ngữ nghĩa thế nào?
4. Vì sao cả hai kết quả đều phải ngăn business side effect?
5. `NOT_APPLICABLE` có được coi là permission của API nội bộ không?
6. `STEP_UP_REQUIRED` có thể giải bằng retry PDP không?
7. Nếu retry PDP sau timeout rồi nhận DENY, cần bao nhiêu retry tiếp theo?
8. Nếu retry sau timeout rồi nhận PERMIT từ policy/facts hợp lệ, có thể thực thi không?
9. Vì sao phải kiểm resource/approval/ACL ở thời điểm execute?
10. Nếu cả hai PDP replicas trả khác nhau, có nên chọn PERMIT đầu tiên không?
11. Cache PERMIT rev101 có dùng được khi rev102 đã revoke không?
12. Nếu cache DENY stale sau một grant mới hợp lệ, có được đổi sang true không?
13. Circuit breaker OPEN có được phép refund để “giữ SLO” không?
14. Bounded retry cần những giới hạn nào?
15. Jitter giúp điều gì và không giúp điều gì?
16. Client nhận 401 expired token rồi refresh, có tự được refund không?
17. Client nhận 403 thiếu refund permission nên làm gì?
18. Vì sao `Retry-After` không là approval?
19. User u17 logout rồi u18 login, có được tự chạy lại refund cũ dưới u18 không?
20. Một `invoiceId` được client gửi có chứng minh object/tenant permission không?
21. Query có `WHERE id=inv42` nhưng thiếu tenant guard nguy hiểm gì?
22. SQL guarded UPDATE trả 0 rows, có được retry bằng câu UPDATE không có WHERE version không?
23. Approval at42 expired có được bỏ check để retry thành công không?
24. Invoice version 7 đổi thành 8, có được tự đổi expectedVersion và retry không?
25. Request #1 timeout sau DB COMMIT, retry mutation bằng key mới có nguy cơ gì?
26. Idempotency key khác authorization token ở điểm nào?
27. Same key nhưng amount hoặc tenant khác có thể dùng lại không?
28. Payment gateway trả UNKNOWN; client nên làm gì?
29. Worker thấy DENY ở lần thứ 4, có được chuyển sang service root không?
30. DLQ replay có được bỏ kiểm approval expiry không?
31. Một GraphQL/gRPC route khác không có PEP là lỗi gì?
32. Nếu batch có inv42 DENY, có thể dùng PERMIT của inv41 cho inv42 không?
33. Error 403 trả owner/tenant của resource t2 cho u17@t1 có an toàn không?
34. Audit PDP PERMIT nhưng DB transaction rollback cần ghi gì?
35. Một operation 202 QUEUED đã hoàn thành authorization chưa?
36. Tại sao retry toàn tầng gateway, SDK và worker gây rủi ro security?
37. Feature flag `authzEnabled=false` khi PDP down có đúng không?
38. Một policy rollout bị lỗi nên xử lý như thế nào?
39. Mở break-glass để xử lý khẩn cấp khác gì fallback allow?
40. Viết bất biến duy nhất mà mọi attempt phải giữ.

### Đáp án gợi ý

1. **Không**, DENY là quyết định cuối của attempt; không retry để kiếm replica dễ tính.
2. Có thể bounded retry **đánh giá quyền**, vẫn không thực hiện side effect khi chưa PERMIT.
3. DENY = đã xác định trái quyền; INDETERMINATE = chưa xác định do lỗi/thiếu fact.
4. Cả hai chưa có bằng chứng hợp lệ cho phép action.
5. Không, deny-by-default.
6. Không; cần MFA/approval workflow có thẩm quyền.
7. **Không retry thêm** sau DENY.
8. Chỉ khi current policy/facts, actor, tenant, object, approval và guarded write đều đạt.
9. Quyền hoặc state có thể revoke/đổi trong thời gian backoff.
10. Không; cần consistent revisions/rules và reject stale replica.
11. Không nếu vượt freshness/revocation contract.
12. Không; phải invalidate/re-evaluate, không tự đảo quyết định.
13. Không; fail closed hoặc controlled 503.
14. Max attempts, total/per-attempt deadline, retry budget, cancellation, rate limits.
15. Jitter giảm retry storm, không tạo permission.
16. Không; refresh chỉ tạo credential, backend phải authorize lại.
17. Dừng/review quyền hoặc bắt đầu workflow request/approval mới.
18. Đây là chỉ dẫn thời điểm retry transport, không là quyết định policy.
19. Không tự động; user mới cần explicit action/authorization mới.
20. Không; ID là input, phải resolve tenant/resource từ trusted DB.
21. BOLA/cross-tenant data access.
22. Không; version/tenant/ACL là các điều kiện bắt buộc.
23. Không; request/token approval hết hạn phải bị từ chối/reapprove.
24. Không mù quáng; reload, re-evaluate và reapproval nếu cần.
25. Duplicate refund hoặc duplicate external payout.
26. Idempotency nhận diện retry, không xác minh quyền actor.
27. Không; key phải ràng exact actor/tenant/action/fingerprint.
28. Reconcile provider transaction reference và idempotency, không refund lại mù quáng.
29. Không; retry không được đổi subject/quyền.
30. Không; expired grant không hồi sinh qua queue.
31. Authorization bypass/BFLA, có thể BOLA theo object.
32. Không; per-item authorization bắt buộc.
33. Không; leak metadata/existence ngoài quyền.
34. `authorizationDecision=PERMIT`, `enforcementOutcome=NOT_APPLIED/CONFLICT`.
35. Không; worker còn phải kiểm quyền khi execute hoặc có committed authorization grant được định nghĩa.
36. Retry amplification làm PDP quá tải và tăng áp lực bật unsafe bypass.
37. Không, nếu flag khiến thiếu quyền thành PERMIT.
38. Pause/rollback policy được PAP phê duyệt, kiểm revisions, test, không fail-open.
39. Break-glass là policy riêng có actor/scope/TTL/monitoring/approval, không phải catch-all allow.
40. **Không side effect khi chưa có PERMIT mới và hợp lệ cùng mọi resource/transaction guards.**

## 35. Checklist triển khai “Không retry thành permit”

### Quyết định và failure semantics

- [ ] Phân biệt `PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, `STEP_UP_REQUIRED`.
- [ ] Không dùng Boolean/default `true` khi PDP exception/null/timeout.
- [ ] Mọi kết quả ngoài PERMIT hợp lệ đều không thực thi side effect.
- [ ] `DENY` không được retry tự động để tìm PERMIT.
- [ ] Chỉ retry `PDP/PIP transient errors` khi có classifier và ngân sách.
- [ ] `NOT_APPLICABLE`/unknown action default DENY theo policy.
- [ ] Explicit deny, SoD và approval không bị kết hợp sai khi dependencies lỗi.
- [ ] `POLICY_CONFLICT`/invalid context không được fallback dùng bản dễ tính hơn.
- [ ] Khi thực sự có quyền mới, request mới được authenticate/authorize từ đầu.

### Retry/circuit/transport

- [ ] Có max attempts, per-attempt timeout, total deadline và cancellation.
- [ ] Exponential backoff + jitter và retry budget chống thundering herd.
- [ ] Không cấu hình 401/403 thành transient retry codes.
- [ ] 409/412/428 phải giữ precondition/version checks.
- [ ] 429/503/504 được xử lý theo đúng contract, không coi là permit.
- [ ] Circuit breaker OPEN/HALF_OPEN không trả ALLOW để giữ availability.
- [ ] Gateway, SDK, client và worker tránh retry chồng tầng không kiểm soát.
- [ ] Hedged PDP replicas có policy revision/consistency contract; không first-PERMIT-wins.
- [ ] Feature flags/emergency modes không tắt PEP/PDP thành allow-all.
- [ ] Break-glass nếu có là policy riêng scope/actor/TTL/audit.

### Subject – action – resource – context

- [ ] Actor/session/service identity được xác minh và không đổi qua attempts.
- [ ] Không retry dưới `service:system` khi user DENY/token expired.
- [ ] Token refresh không tự tạo business permission.
- [ ] Canonical command fingerprint, action, tenant, resource giữ nhất quán.
- [ ] Tenant/resource/ACL lấy từ trusted DB/PIP, không tin input/header tự khai.
- [ ] RBAC/ABAC/object/field/tenant permissions được recheck khi execution.
- [ ] Approval token/quorum/SoD/expiry/consumption được xác minh đúng scope.
- [ ] Session expiry, role revoke, policy version và membership revision được tôn trọng.
- [ ] Không reuse cached PERMIT stale hoặc per-resource decision cho resource khác.
- [ ] Mọi REST/GraphQL/gRPC/worker/legacy/internal entry points đều có PEP.

### Data-layer và side effects

- [ ] Queries có tenant/object/permission/field guards; không bỏ WHERE khi retry.
- [ ] Mutations có state/version/approval conditions và kiểm affectedRows.
- [ ] SQL UPDATE 0 rows dẫn đến CONFLICT/NOT_APPLIED, không nới guard.
- [ ] Token consume và mutation ở cùng transaction khi cùng DB.
- [ ] Transaction rollback không ghi APPLIED hoặc để token đã consume giả.
- [ ] Idempotency keys ràng actor, tenant, action, resource, fingerprint và approval.
- [ ] HTTP timeout sau commit được reconciliation/idempotent status lookup, không blind mutation retry.
- [ ] Payment/cloud/KMS external operations có durable states và provider idempotency/reconciliation.
- [ ] Outbox/queue retries không tạo duplicate business effects.
- [ ] Async worker verify producer, delegated actor/grant, tenant, fields và approval khi execute.
- [ ] DLQ replay và bulk/stream resume không hồi sinh permission hết hạn.
- [ ] Batch có per-item policy và rõ all-or-nothing/partial success semantics.

### Logging, testing và vận hành

- [ ] Error public không tiết lộ owner, tenant, policy graph hoặc dữ liệu ngoài scope.
- [ ] Audit tách `decision`, `retry attempts`, `dependency errors` và `enforcement outcome`.
- [ ] Không log raw tokens, secret/PII, approval artifacts hoặc export payloads.
- [ ] Monitor PDP timeout, DENY-after-retry, stale replicas, cache grants sau revoke.
- [ ] Cảnh báo retry storms, circuit OPEN, actor/action/tenant drift và permission bypass.
- [ ] Unit tests kiểm classifier: DENY terminal, timeout retryable, policy conflict terminal.
- [ ] Integration tests fault-inject PDP/PIP timeouts, malformed/partial responses, 503/429/401/403.
- [ ] Negative tests retry cross-tenant, stale approval, wrong audience, object-level DENY.
- [ ] Concurrency tests kiểm two retries, idempotency, affectedRows, DB rollback và provider UNKNOWN.
- [ ] Tests kiểm actual DB/outbox/payment side effects = 0 khi DENY/INDETERMINATE.
- [ ] Tests kiểm direct gateway bypass, GraphQL/gRPC, queue jobs, cache invalidation và policy rollout.
- [ ] Runbook sự cố không bao giờ đề xuất `allowOnError` hoặc bỏ authorization để giảm downtime.

**Điểm ghi nhớ:** **Retry chỉ được thử lại một bước xử lý theo chính sách, không được trở thành nguồn cấp quyền.** Một `DENY` có cơ sở phải dừng; `INDETERMINATE`, timeout, null response, stale cache và circuit-breaker failure phải **fail closed**. Nếu đánh giá lại sau lỗi tạm thời nhận được **PERMIT mới và hợp lệ**, server vẫn phải kiểm **subject – action – resource – context**, tenant/object/approval/version và side effects theo transaction/idempotency contract. **Không được biến lỗi phân quyền hoặc xung đột dữ liệu thành thành công bằng cách tăng số lần retry, đổi actor hoặc nới điều kiện kiểm quyền.**





