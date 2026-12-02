# Policy cache khi outage: duy trì phân quyền an toàn khi dịch vụ chính sách gián đoạn

## Mục tiêu bài học

Trong chương **Availability** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này giải quyết tình huống một thành phần dùng để **đánh giá hoặc phân phối chính sách phân quyền** bị gián đoạn (*outage*). Hệ thống vẫn cần giữ ranh giới bảo mật theo **subject, action, resource, context**, đồng thời tránh làm ngừng những chức năng vẫn có thể phục vụ an toàn.

Người học sẽ liên hệ RBAC, ABAC, quyền trên đối tượng và tenant với kiến trúc **PEP/PDP/PIP**, cache chính sách, phiên bản quyền, kiểm toán và các bài kiểm thử hỏng hóc.

Sau bài học, bạn có thể:

- Phân biệt **cache bản chính sách (policy cache)**, **cache quyết định ALLOW/DENY** và **cache thuộc tính quyền**, vì chúng mang rủi ro khác nhau khi mất kết nối.
- Mô tả hành vi của điểm thực thi phân quyền khi **Policy Decision Point (PDP)**, **Policy Information Point (PIP)**, kho chính sách, Redis hoặc đường truyền sự kiện gặp lỗi.
- Thiết kế phương án **đánh giá policy cục bộ từ bản đã kiểm chứng** với giới hạn freshness rõ ràng, không biến “cache hit” thành quyền vĩnh viễn.
- Lựa chọn **fail closed**, suy giảm chức năng có kiểm soát và xử lý tác vụ đặc quyền theo mức rủi ro, thay vì mặc định “ALLOW cho qua để giữ uptime”.
- Định nghĩa version, thời hạn, invalidation, khôi phục, audit, cảnh báo và các trường hợp kiểm thử chaos/fault injection.
- Kiểm chứng rằng quyền bị thu hồi, thay đổi tenant hoặc ACL không bị cache lỗi làm sống lại ngoài ranh giới đã cam kết.

## 1. Vấn đề: mất PDP không có nghĩa có thể bỏ qua phân quyền

Giả sử Invoice Service gọi một PDP tập trung:

```text
authorize(
  subject = user:alice,
  action = "invoice:read",
  resource = { type: "invoice", id: "INV-42", tenant: "tenant-a" },
  context = { membership, owner, classification, policy_version }
) -> ALLOW | DENY | INDETERMINATE
```

Alice đọc hóa đơn hợp lệ lúc 09:00. Lúc 09:02, đường mạng tới PDP bị lỗi. Nếu mã ứng dụng chuyển sang:

```typescript
// PHẢN VÍ DỤ: không được biến lỗi PDP thành quyền truy cập.
try {
  return await pdp.authorize(request);
} catch {
  return "ALLOW";
}
```

thì mọi caller có thể được cấp quyền dù thiếu điều kiện tenant, object ACL, role hoặc điều kiện ABAC. **Availability của API đã được ưu tiên bằng cách phá vỡ authorization**, có thể dẫn tới rò rỉ dữ liệu liên tenant hoặc thay đổi trạng thái ngoài quyền.

Ở chiều ngược lại, từ chối toàn bộ request khi PDP mất kết nối có thể ngừng cả những chức năng không cần kiểm tra policy từ xa. Vấn đề thiết kế là: **đường thực thi nào vẫn đánh giá quyền đáng tin cậy và trong thời hạn cho phép, đường nào phải từ chối hoặc tạm ngừng**.

Một giải pháp thường gặp là giữ **bản chính sách đáng tin tại từng service** để có thể đánh giá cục bộ khi PDP/Policy Service gián đoạn. Nhưng cached policy chỉ là **một đầu vào**: còn phải xác thực danh tính, lấy resource và thuộc tính quyền hiện hành, áp dụng thuật toán đánh giá chính xác và tuân thủ giới hạn phiên bản.

## 2. Ba lớp cache khác nhau

| Lớp cache | Giá trị lưu | Khi outage có thể dùng thế nào? | Nguy cơ |
| --- | --- | --- | --- |
| **Policy bundle cache** | Rule/policy đã version hóa, metadata, chữ ký hoặc digest, hiệu lực | Có thể **đánh giá lại** với context đáng tin, nếu bundle còn trong giới hạn | Chính sách cũ thiếu một rule DENY mới |
| **Authorization decision cache** | ALLOW/DENY cho một request cụ thể | Chỉ tái sử dụng khi mọi đầu vào và freshness còn tương đương | ALLOW của Alice dùng cho Bob, hoặc ALLOW trước thu hồi quyền vẫn còn |
| **PIP/attribute cache** | Membership, role, ACL, owner, device/risk state, tenant | Chỉ dùng khi policy cho phép tuổi dữ liệu và revocation semantics phù hợp | Thuộc tính không còn đúng dù policy bundle vẫn hợp lệ |

Đây là điểm quan trọng nhất của bài: **có policy cục bộ không đồng nghĩa có dữ liệu quyết định cục bộ mới nhất**.

Ví dụ bundle v12 nói “user có `invoice:read:own` chỉ được xem hóa đơn mình sở hữu”. Để ra quyết định với `INV-42`, service còn cần biết hóa đơn **đang thuộc ai** và Alice có role/membership **đang hoạt động** hay không. Nếu owner vừa đổi sang Bob hoặc Alice vừa rời tenant, policy v12 vẫn đúng nhưng thuộc tính cache cũ có thể đưa đến `ALLOW` sai.

### Tình huống không được nhầm lẫn

- **Policy distribution outage:** service không tải được bundle mới; bundle cũ có thể còn dùng được trong một khoảng được định nghĩa.
- **PDP evaluation outage:** dịch vụ quyết định không trả lời; có thể đánh giá cục bộ nếu có engine, policy và thuộc tính hợp lệ.
- **PIP outage:** không đọc được membership/ACL hiện hành; bundle cục bộ không thể tự trả lời.
- **Session/revocation store outage:** không chắc credential còn active; không coi JWT có chữ ký hợp lệ là đủ nếu hệ thống yêu cầu kiểm trạng thái thu hồi.
- **Cache backend outage:** cache Redis không dùng được; nếu PDP/PIP vẫn hoạt động có thể gọi trực tiếp, nhưng phải điều tiết tải.

## 3. Định nghĩa contract về an toàn và availability

Trước khi tối ưu cache, đội phát triển cần ghi rõ **điều kiện nào một quyết định phải còn đúng** và **khoảng trễ nào được chấp nhận**.

### 3.1. Những yêu cầu phải tách riêng

| Thuộc tính | Câu hỏi thiết kế |
| --- | --- |
| **Security invariant** | Một request chỉ được thực hiện khi policy cho `ALLOW` trên đúng subject, action, resource, context |
| **Policy freshness** | Bundle đã được phê duyệt có thể cũ tối đa bao lâu đối với loại action này? |
| **Grant/ACL freshness** | Role removal, tenant membership và owner transfer phải có hiệu lực tại request tiếp theo hay trong một SLA? |
| **Credential freshness** | Khi logout/revoke token, mọi PEP có cần kiểm tra trạng thái session không? |
| **Availability target** | Khi Policy Service lỗi, chức năng nào có thể tiếp tục đánh giá cục bộ? |
| **Rủi ro khi không thể quyết định** | Phải trả lỗi vận hành, từ chối thao tác hay chỉ phục vụ dữ liệu công khai? |
| **Bằng chứng** | Có ghi được policy version, nguồn quyết định, lý do fallback và audit không? |

Một ví dụ yêu cầu có thể là: “`invoice:read:own` chỉ được tiếp tục khi service có bundle được xác minh còn hiệu lực và membership/owner đủ mới; `invoice:export` hoặc `role:assign` phải từ chối nếu không truy vấn được nguồn quyền yêu cầu kiểm tra tại thời điểm thực thi.”

### 3.2. Fail closed không nhất thiết là trả HTTP 403

Khi PDP lỗi, **không biết một request có được phép hay không** khác với **đã xác định user không có quyền**:

- **DENY:** policy xác định request không được phép; thường là `403` hoặc `404` che giấu.
- **INDETERMINATE/UNAVAILABLE:** hệ thống không thể đánh giá an toàn; không thực hiện thao tác, nhưng có thể trả `503 Service Unavailable` hoặc lỗi vận hành phù hợp.
- **Unauthenticated:** credential thiếu/không hợp lệ; thường là `401`.

Tất cả các kết quả trên đều có thể **không cho truy cập tài nguyên**, nhưng audit và cách xử lý vận hành khác nhau. Đừng ghi `DENY_NO_PERMISSION` khi thực tế nguyên nhân là mất mạng tới PDP.

### 3.3. Không dùng “fail open” không điều kiện

Một số tổ chức có thể chọn **bounded stale-data mode** cho nghiệp vụ ít nhạy cảm với sự chấp thuận rủi ro chính thức, chẳng hạn nội dung **đã công khai** và không cần user-specific authorization. Nhưng đối với quyền truy cập dữ liệu riêng tư, hành động ghi, export, cấp quyền hoặc khác tenant, việc dùng lại `ALLOW` không có bảo đảm freshness là không an toàn.

Nếu một ngoại lệ được cho phép, phải có **phạm vi cụ thể, thời hạn, đối tượng áp dụng, giám sát, chủ sở hữu rủi ro và cơ chế tắt khẩn cấp**. Không đặt tên `failOpenOnError=true` làm giá trị mặc định toàn ứng dụng.

## 4. Bảng quyết định theo loại outage

Chính sách ví dụ dưới đây chọn phương án **bảo thủ**. Sản phẩm thực tế cần quy định thời hạn và các hành động theo mức độ nhạy cảm của chính mình.

| Trạng thái | Read riêng tư | Export hàng loạt | Role assignment/admin | Ghi chú |
| --- | --- | --- | --- | --- |
| PDP hoạt động, nguồn quyền tốt | Đánh giá bình thường | Đánh giá bình thường | Đánh giá bình thường | Kiểm tra mọi chiều context |
| PDP lỗi, bundle cục bộ hợp lệ và PIP/identity đủ mới | Có thể đánh giá cục bộ | Chỉ nếu policy cho phép fallback và kiểm đủ nguồn nhạy cảm | Thường yêu cầu kiểm tra tươi/điểm quyền cao; không mặc định fallback |
| PDP lỗi, bundle đã quá giới hạn freshness | Không cấp quyền | Không thực hiện | Không thực hiện | Trả lỗi vận hành phù hợp |
| Bundle bị sửa hoặc chữ ký sai | Không tải/không dùng bundle đó | Không thực hiện | Không thực hiện | Báo động tính toàn vẹn |
| PIP membership/ACL không sẵn sàng | Không cấp quyền nếu điều kiện bắt buộc không xác minh được | Không thực hiện | Không thực hiện | Có thể phục vụ nội dung public không cần PIP |
| Cache backend lỗi, PDP hoạt động | Gọi PDP có kiểm soát tải | Đánh giá trực tiếp | Đánh giá trực tiếp | Circuit breaker/rate limits |
| Quyền vừa bị thu hồi, cache chưa cập nhật | Không dùng stale ALLOW ngoài SLA | Không dùng stale ALLOW | Không dùng stale ALLOW | Revision/epoch và invalidation |
| Chính sách mới siết quyền chưa đến được mọi service | Cần tuân thủ giới hạn policy freshness và kênh emergency deny | Ưu tiên dừng chức năng nhạy cảm nếu không chắc version | Dừng nếu không chứng minh được policy hợp lệ | Chữ ký không đảm bảo bản mới nhất |

**Quy tắc an toàn:** request bị lỗi do không thể quyết định phải **không được đọc/sửa dữ liệu**, kể cả khi client tự khai một role, tenant hoặc owner có vẻ hợp lệ.

## 5. Thiết kế policy bundle cache đáng tin cậy

Một policy bundle lưu cục bộ nên có đủ thông tin để service biết **đây là bản nào, áp dụng cho đâu, tin được không và còn hợp lệ không**.

```json
{
  "bundle_id": "invoice-authz",
  "bundle_revision": 128,
  "schema_version": 3,
  "policy_engine_version": "engine-v4",
  "tenant_scope": "tenant-a",
  "generated_at": "2026-11-28T09:00:00Z",
  "not_before": "2026-11-28T09:00:00Z",
  "expires_at": "2026-11-28T09:05:00Z",
  "digest": "sha256:<illustrative-digest>",
  "signature_key_id": "policy-signing-key-2",
  "signature": "<illustrative-signature>",
  "rules_ref": "invoice-read-rules-v128"
}
```

**Lưu ý:** đây là schema minh họa. Trong triển khai thật, chữ ký phải xác thực **toàn bộ payload đã canonical hóa** bằng thuật toán và public key tin cậy; digest và signature không được là các chuỗi tùy ý. Chỉ đưa bundle vào cache sau khi tải và kiểm chứng thành công.

### Những ràng buộc cần có

1. **Định danh đúng phạm vi:** service, environment, tenant/scope và policy ID rõ ràng; không tái sử dụng bundle tenant A cho tenant B.
2. **Tính toàn vẹn/xác thực nguồn:** chữ ký hoặc kênh phân phối đã xác thực, digest, bảo vệ quyền ghi cache. Chặn policy injection/poisoning qua request payload.
3. **Version và compatibility:** policy schema/engine version phù hợp; rule unknown không được mặc nhiên coi ALLOW.
4. **Thời gian:** `not_before`, `expires_at` và giới hạn `max_stale_age` do chính sách sản phẩm đặt ra.
5. **Atomic activation:** tải/verify/test bundle mới xong mới thay con trỏ bundle active; nếu download nửa chừng, không phá bản đang dùng.
6. **Rollback có kiểm soát:** rollback phải qua release/procedure có version và phê duyệt; không lặng lẽ chấp nhận bundle cũ quá giới hạn để tăng uptime.
7. **Emergency revocation:** với policy siết quyền quan trọng, có cơ chế phân phối deny/epoch và kiểm tra freshness phù hợp; phải định nghĩa xử lý khi kênh này cũng hỏng.

### Chữ ký không chứng minh policy còn mới

Bundle v128 có chữ ký hợp lệ nhưng v129 vừa được phê duyệt để **cấm export** sau sự cố. Nếu service mất kết nối và tiếp tục dùng v128, chữ ký chỉ chứng minh v128 đúng là bản được phát hành, **không chứng minh v128 còn là bản được chấp nhận**. Vì vậy cần có:

- Khoảng hiệu lực tối đa của bundle, không vô hạn.
- Policy epoch/minimum acceptable revision hoặc kênh emergency block khi rủi ro yêu cầu.
- Giới hạn theo action: chức năng quyền cao có thể đòi latest revision và **dừng khi không xác minh được**.
- Cảnh báo khi nhiều PEP đang sử dụng bundle khác nhau ngoài khoảng rollout.

## 6. Kiến trúc đánh giá cục bộ khi mất kết nối

```mermaid
flowchart TD
    U[Client hoặc service] --> PEP[Resource Service / PEP]
    PEP --> AUTH[Authentication và session validation]
    AUTH --> CTX[Verified tenant, resource và attribute context]
    CTX --> REM{Remote PDP hoạt động?}
    REM -- Có --> PDP[Remote PDP đánh giá policy]
    REM -- Không --> CACHE{Signed bundle hợp lệ và còn trong giới hạn?}
    CACHE -- Có --> LOCAL[Local PDP đánh giá cùng policy]
    CACHE -- Không --> STOP[Không cấp quyền / 503]
    PDP --> DEC{Kết quả quyết định?}
    LOCAL --> DEC
    DEC -- ALLOW --> DATA[Truy cập dữ liệu đã scope]
    DEC -- DENY --> BLOCK[Từ chối theo chính sách]
    DEC -- INDETERMINATE --> STOP
    PEP --> LOG[(Audit và telemetry)]
    DEC --> LOG
```

Hình minh họa cố tình đặt **authentication và context verification trước fallback**. Một local PDP chỉ an toàn khi:

- Cùng xử lý đúng semantic của policy đã version hóa.
- Có đủ thuộc tính có thẩm quyền, đạt điều kiện freshness.
- Không bỏ qua tenant/object-level constraints khi gọi repository, search và export.
- Không sử dụng sai cached decision của người hoặc hành động khác.
- Có khả năng log kết quả và nguyên nhân dùng local fallback.

### Các thành phần và trách nhiệm

| Thành phần | Trách nhiệm khi outage |
| --- | --- |
| **PEP** (Policy Enforcement Point) | Chặn request không có quyết định ALLOW hợp lệ; giới hạn query/commit theo resource |
| **PDP** (Policy Decision Point) | Trả ALLOW/DENY/INDETERMINATE theo policy và context |
| **PIP** (Policy Information Point) | Cung cấp membership, ACL, owner, classification, role và trạng thái liên quan |
| **Policy distributor** | Cấp bundle được version hóa và xác thực; truyền thông tin policy thay đổi |
| **Session/identity store** | Bảo đảm principal, token và session còn hợp lệ theo threat model |
| **Cache layer** | Không làm mất ranh giới subject/tenant/action/resource/version; TTL/invalidation phù hợp |
| **Audit/telemetry** | Ghi nguồn quyết định, version, fallback, sự cố và độ trễ phục hồi |

Một timeout tại remote PDP là lý do thử local evaluation **nếu đã có đủ điều kiện**, không phải lý do cho ALLOW. Nếu local engine cũng gặp lỗi, trả kết quả không cấp quyền.

## 7. Ví dụ TypeScript: cache policy có kiểm tra freshness

Đoạn mã dưới đây mô phỏng thành phần quyết định tại service. Nó **không** phải implementation sẵn dùng cho production: các hàm `verifySignedBundle`, `loadVerifiedContext`, `remotePdpEvaluate` và `localEvaluate` phải được hiện thực với nguồn tin cậy, thuật toán xác thực và policy semantics phù hợp.

```typescript
type Decision = "ALLOW" | "DENY" | "INDETERMINATE";
type Action = "invoice:read" | "invoice:export" | "role:assign";

type VerifiedContext = {
  actorId: string;
  effectiveSubjectId: string;
  tenantId: string;
  resourceType: string;
  resourceId: string;
  action: Action;
  // Được tạo sau khi xác thực credential/session ở PEP.
  // true nghĩa là các thuộc tính bắt buộc đã được xác minh
  // và đủ mới theo SLA của action hiện tại.
  requiredAttributesFresh: boolean;
};

type PolicyBundle = {
  id: string;
  revision: number;
  service: string;
  tenantId: string;
  validFromMs: number;
  validUntilMs: number;
  signature: string;
  signedPayload: Uint8Array;
};

type DecisionResult = {
  decision: Decision;
  source: "remote-pdp" | "local-policy" | "unavailable";
  policyRevision: number | null;
  reason: string;
};

function mayUseBundle(
  bundle: PolicyBundle,
  ctx: VerifiedContext,
  nowMs: number,
  minimumRevision: number,
  signatureVerified: boolean
): boolean {
  if (!signatureVerified) return false;
  if (bundle.service !== "invoice-service") return false;
  if (bundle.tenantId !== ctx.tenantId) return false;
  if (bundle.revision < minimumRevision) return false;
  if (nowMs < bundle.validFromMs || nowMs >= bundle.validUntilMs) {
    return false;
  }
  return true;
}

async function authorizeWithFallback(
  ctx: VerifiedContext,
  deps: {
    remotePdpEvaluate: (ctx: VerifiedContext) => Promise<Decision>;
    readCachedBundle: (tenantId: string) => Promise<PolicyBundle | null>;
    verifySignedBundle: (bundle: PolicyBundle) => Promise<boolean>;
    minimumAcceptedRevision: (tenantId: string) => Promise<number>;
    localEvaluate: (
      bundle: PolicyBundle, ctx: VerifiedContext
    ) => Promise<Decision>;
  },
  nowMs: number
): Promise<DecisionResult> {
  // PEP phải xác thực credential/session trước khi gọi hàm này.
  if (!ctx.requiredAttributesFresh) {
    return {
      decision: "INDETERMINATE",
      source: "unavailable",
      policyRevision: null,
      reason: "REQUIRED_ATTRIBUTES_NOT_VERIFIABLE"
    };
  }

  try {
    const decision = await deps.remotePdpEvaluate(ctx);
    // Kể cả INDETERMINATE do PDP trả về cũng không được đổi
    // thành ALLOW qua local fallback.
    return {
      decision,
      source: "remote-pdp",
      policyRevision: null, // Thực tế: lấy version từ PDP response.
      reason: decision === "INDETERMINATE"
        ? "REMOTE_INDETERMINATE" : "REMOTE_DECISION"
    };
  } catch {
    // Giả định remotePdpEvaluate CHỈ throw khi timeout/mất kết nối.
    // Policy errors phải trả INDETERMINATE, không được fallback.
  }

  // Ví dụ sản phẩm: action nhạy cảm yêu cầu PDP trực tuyến.
  if (ctx.action !== "invoice:read") {
    return {
      decision: "INDETERMINATE",
      source: "unavailable",
      policyRevision: null,
      reason: "HIGH_RISK_ONLINE_POLICY_REQUIRED"
    };
  }

  try {
    const bundle = await deps.readCachedBundle(ctx.tenantId);
    if (!bundle) throw new Error("BUNDLE_MISSING");

    // Nguồn minimumRevision cũng phải đáng tin và đủ mới;
    // nếu không kiểm tra được, exception dẫn tới không cấp quyền.
    const minimum = await deps.minimumAcceptedRevision(ctx.tenantId);
    const verified = await deps.verifySignedBundle(bundle);
    if (!mayUseBundle(bundle, ctx, nowMs, minimum, verified)) {
      throw new Error("BUNDLE_INVALID_OR_STALE");
    }

    const decision = await deps.localEvaluate(bundle, ctx);
    return {
      decision,
      source: "local-policy",
      policyRevision: bundle.revision,
      reason: "LOCAL_FALLBACK_EVALUATION"
    };
  } catch {
    return {
      decision: "INDETERMINATE",
      source: "unavailable",
      policyRevision: null,
      reason: "CANNOT_SAFELY_EVALUATE"
    };
  }
}

// PEP: chỉ ALLOW mới được tiếp tục. DENY và INDETERMINATE
// đều không được truy cập dữ liệu; response code tùy contract.
async function enforceDecision(result: DecisionResult): Promise<void> {
  if (result.decision === "ALLOW") return;
  if (result.decision === "DENY") throw new ForbiddenError();
  throw new ServiceUnavailableError();
}
```

### Giới hạn quan trọng của ví dụ

- PEP phải xác thực credential và trạng thái session **trước khi tạo** `VerifiedContext`; request chưa xác thực phải nhận phản hồi xác thực thích hợp, không được thử fallback.
- `remotePdpEvaluate` trong ví dụ chỉ ném lỗi cho sự cố hạ tầng như timeout/mất kết nối; phản hồi `INDETERMINATE` của PDP không được coi là outage để thử một chính sách khác.
- `requiredAttributesFresh` không được tính bằng một boolean do client gửi. Nó phải đến từ kiểm tra dữ liệu có thẩm quyền, gắn với loại action, timestamp, revision và tình trạng revocation.
- Hàm `minimumAcceptedRevision` được gọi trong fallback. Nếu hệ thống đòi **kiểm tra bản tối thiểu trực tuyến** mà dịch vụ đó cũng bị outage, fallback sẽ không hoạt động; đó là lựa chọn bảo mật có chủ đích. Nếu dùng snapshot revision cục bộ, phải định nghĩa rõ **snapshot được phép cũ đến đâu** và không gọi nó là “latest”.
- `verifySignedBundle` phải kiểm chứng payload bất biến theo thuật toán thật; cần chống sửa, replay không hợp lệ và nhầm tenant/service, không chỉ kiểm tra sự hiện diện của trường `signature`.
- `localEvaluate` phải sử dụng đúng owner, ACL, tenant, membership, role và điều kiện ABAC. Nếu thiếu một thuộc tính, trả `INDETERMINATE` hoặc từ chối, không tự bịa giá trị.
- Điều kiện “chỉ `invoice:read` fallback” là **ví dụ về phân loại rủi ro**, không phải chuẩn chung. Với dữ liệu nhạy cảm hoặc các yêu cầu thu hồi ngay, cả `read` cũng có thể phải dừng khi outage.
- Phiên bản policy trong kết quả remote cần được lấy từ PDP response khi tích hợp thật. Giám sát phải biết policy revision thực tế, kể cả khi fallback không xảy ra.

**Bảo đảm thiết yếu:** bản chính sách hợp lệ giúp **tiếp tục đánh giá**, không phải giấy phép **dùng lại kết quả ALLOW từ một subject khác**.

## 8. TTL, revision và invalidate: ba thời điểm cần phân biệt

Giả sử:

```text
10:00  Policy bundle v12 phát hành, TTL đến 10:05.
10:01  Alice có billing-reader trong tenant A: invoice:read ALLOW.
10:02  PDP bị lỗi mạng; PEP có bundle v12 đã verify.
10:03  Admin thu hồi role billing-reader của Alice.
10:04  Alice yêu cầu đọc invoice; PDP vẫn lỗi.
10:05  Bundle v12 hết hạn.
```

Tại 10:04, nếu server biết membership revision mới và xác thực được quyền đã bị thu hồi, local evaluation phải trả **DENY**, dù bundle v12 vẫn còn hiệu lực. Nếu server chỉ có snapshot role cũ và yêu cầu nghiệp vụ đòi thu hồi tức thời, nó **không được tái sử dụng ALLOW**.

Tại 10:05, bundle vượt giới hạn freshness; local evaluation không còn là fallback hợp lệ, ngay cả khi Alice chưa từng thay role.

### Ba giới hạn độc lập

1. **Policy TTL:** thời hạn chấp nhận các rule trong bundle.
2. **Attribute/grant TTL:** độ mới của membership, role, ACL, owner, session, token revocation và điều kiện ABAC.
3. **Decision TTL:** thời hạn dùng lại ALLOW/DENY cho đúng một tổ hợp subject–action–resource–context.

**TTL tổng thể của một cache entry không thể dài hơn giới hạn sớm nhất của mọi đầu vào liên quan**. Nếu có thay đổi quyền đòi hiệu lực ngay, TTL 30 giây có thể vẫn không đáp ứng yêu cầu; phải có revision, invalidation hoặc cơ chế kiểm tra đồng bộ tương ứng.

### Key quyết định phải phản ánh đủ context

```text
decision_cache_key = HMAC(
  actor, effective_subject, caller_workload, delegation,
  tenant, action, resource_type, resource_id,
  policy_revision, membership_revision, resource_acl_revision,
  relevant_abac_context
)
```

Đây là tuple khái niệm. Chỉ sử dụng các thuộc tính **đã xác thực** và đủ cho policy; không hash trực tiếp dữ liệu thô từ header rồi coi đó là đáng tin. Khi một chiều không thể được chuẩn hóa hoặc cập nhật an toàn, **bypass decision cache** thay vì dùng key thiếu chiều.

### Khôi phục sau outage

Khi Policy Service/PDP hoạt động lại:

- Nhận policy version hiện hành, kiểm chứng bundle và kích hoạt atomic.
- Đồng bộ revision của tenant, role, membership và ACL; không dùng vô điều kiện cached ALLOW cũ.
- Xử lý các event invalidation chưa nhận, đo lag và xóa/sửa cache entry stale.
- Đối chiếu các request từng dùng fallback theo policy version để đánh giá rủi ro.
- Kiểm tra những tác vụ nhạy cảm đã bị tạm hoãn; **không tự chạy lại hàng loạt** mà bỏ kiểm tra quyền tại thời điểm khôi phục.

## 9. Outage của cache và PIP: không chỉ có PDP

### 9.1. Redis hoặc cache backend lỗi

Nếu cache không phản hồi, service có thể gọi PDP trực tiếp **khi PDP còn khỏe**, nhưng nhiều request đồng thời có thể dồn tải gây *thundering herd*. Hướng xử lý:

- Timeout hợp lý, circuit breaker, bulkhead, giới hạn concurrency.
- Request coalescing/singleflight cho những key thật sự tương đương.
- Retry có giới hạn, backoff và jitter; tránh hàng nghìn request retry cùng lúc.
- Ưu tiên chức năng quan trọng theo SLO; với thao tác không xác định quyền, trả lỗi vận hành thay vì bypass.

**Không nên dùng stale ALLOW mặc định chỉ vì cache Redis lỗi**. Một outage về hiệu năng không làm thay đổi chính sách bảo mật.

### 9.2. Attribute source bị lỗi

Nếu không lấy được `resource.owner_id` hoặc tenant membership, local policy engine không thể xác nhận `read:own`. Quyết định an toàn là **không cấp quyền** trừ khi có snapshot thuộc tính đã được phép sử dụng theo freshness contract của chính action đó.

Ví dụ, cùng một `billing-viewer`:

- Quyền đọc hóa đơn nội bộ rủi ro thấp có thể được tổ chức chấp nhận một snapshot membership rất ngắn với ràng buộc rõ.
- Quyền export dữ liệu khách hàng, cấp role admin hoặc truy cập tài nguyên mật có thể yêu cầu **nguồn quyền hiện hành**, không fallback.

Ngay cả khi dùng snapshot, vẫn cần kiểm tra đúng **tenant, resource, owner/ACL** và cơ chế thu hồi. Không thay `owner_id` thiếu bằng `owner=caller` để tránh lỗi.

### 9.3. Identity/session và credential không xác minh được

Không dùng kết quả authorization cached để thay bước authentication. Nếu hệ thống yêu cầu biết session chưa logout/revoked nhưng session store không sẵn sàng, không được coi session active chỉ vì bearer token mang claim hợp lệ từ trước. Cần định nghĩa loại credential nào có thể xác minh offline và loại nào phải kiểm tra revocation online.

## 10. Multi-tenant, microservice, job và thao tác có tác dụng phụ

Một thiết kế vẫn có thể sai dù policy bundle đã ký đúng:

| Đường truy cập | Rủi ro khi outage | Phòng vệ |
| --- | --- | --- |
| **Tenant A/B** | Dùng bundle hoặc decision chung khi scope khác | Namespace tenant rõ; verify scope trên bundle, context và query |
| **Object-level API** | Role hợp lệ nhưng thiếu owner/ACL mới nhất | Load resource metadata đáng tin, PEP ở service sở hữu dữ liệu |
| **Service-to-service** | Tin quyền workload mà bỏ effective user | Đánh giá caller service và delegation + subject |
| **Search/list** | Query trả kết quả trước rồi filter, làm lộ count | Áp dụng điều kiện quyền trước truy vấn/pagination, không export dữ liệu bị cấm |
| **Background export** | Job cũ chạy bằng quyền cao khi PDP outage | Quy định thời điểm kiểm quyền; thường cần đánh giá lại trước đọc/xuất |
| **WebSocket/subscription** | Session/ACL thay đổi nhưng kết nối vẫn gửi data | Tái đánh giá hoặc đóng khi không thể bảo đảm quyền |
| **Mutation/role assignment** | Kiểm quyền ở đầu request, mất hiệu lực trước commit | Transaction, locking/revision hoặc điều kiện ghi đồng bộ |

Đối với thao tác ghi:

```sql
-- Ví dụ phòng thủ: cập nhật theo tenant, owner và revision.
-- Vẫn cần kiểm permission UPDATE trước khi thực hiện.
UPDATE invoices
SET status = $1, revision = revision + 1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND revision = $5
RETURNING id;
```

Truy vấn có scope giúp giảm rủi ro thay đổi tài nguyên khác owner/tenant và điều kiện cạnh tranh; **không thay thế quyết định phân quyền** cho action `invoice:update`. Nếu PDP lỗi và action này được cấu hình yêu cầu chính sách online, không thực hiện UPDATE dù query có giới hạn owner.

## 11. Vận hành, quan sát và kiểm toán chế độ fallback

Nếu phục vụ bằng policy cục bộ mà không lưu dấu, đội vận hành khó biết bao nhiêu quyết định đã được đưa ra theo bundle cũ. Nên ghi và đo:

| Tín hiệu | Mục đích |
| --- | --- |
| `pdp_availability`, timeout/error rate | Phát hiện outage remote |
| `policy_bundle_age_seconds`, `policy_bundle_revision` | Đo mức cũ và phiên bản bundle tại từng service/tenant |
| `fallback_decision_count{action,decision}` | Phát hiện số lượng ALLOW/DENY từ local engine |
| `policy_signature_validation_failure` | Cảnh báo bundle sai tính toàn vẹn |
| `attribute_freshness_violation` | Biết vì sao không thể quyết định an toàn |
| `invalidation_lag_seconds` | Đo trễ thu hồi role, membership, ACL |
| `authorization_indeterminate_count` | Theo dõi hệ quả availability khi fail closed |
| `outage_recovery_time` | Đánh giá thời gian phục hồi và xử lý backlog |

Không đặt email, token hay raw resource ID nhạy cảm vào label metrics có cardinality cao. Dùng aggregate label như service, action class, policy revision và tenant class khi phù hợp; thông tin chi tiết nên nằm trong audit được bảo vệ.

### Ví dụ sự kiện audit

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-901",
  "actor": { "kind": "user", "id": "usr-alice" },
  "effective_subject": { "kind": "user", "id": "usr-alice" },
  "action": "invoice:read",
  "resource": { "type": "invoice", "requested_id": "INV-42" },
  "tenant_id": "tenant-a",
  "decision": "DENY",
  "decision_source": "local-policy",
  "policy_revision": 128,
  "reason_code": "ROLE_NOT_ACTIVE",
  "fallback_reason": "REMOTE_PDP_TIMEOUT",
  "context_freshness": "VERIFIED",
  "enforcement_point": "invoice-service"
}
```

Khi không đánh giá được, sự kiện phải ghi `decision=INDETERMINATE` hoặc trạng thái tương ứng, **không ghi thành DENY vì thiếu quyền**. Quyết định từ local policy vẫn phải có policy revision và log lý do fallback; log không được chứa raw access token, refresh token, cookie hay dữ liệu cá nhân không cần thiết.

Nếu audit sink không sẵn sàng, cần có cơ chế lưu bền vững/queue có kiểm soát, giới hạn backlog và chính sách xử lý khi không thể ghi sự kiện bắt buộc. Với thao tác yêu cầu audit bền vững, không nên trả thành công mà không có khả năng ghi bằng chứng theo contract.

### Runbook khi outage

1. Xác nhận thành phần lỗi: PDP, policy distributor, PIP, session store hay cache.
2. Kiểm tra version/freshness/signature của bundle trên từng cluster/tenant.
3. Xác nhận nhóm action nào **đang fallback** và nhóm nào **đã bị chặn an toàn**.
4. Kiểm tra invalidation lag, role removal và emergency deny vẫn được thực thi đúng yêu cầu.
5. Chặn thao tác có nguy cơ cao khi không bảo đảm freshness; không bật global fail-open.
6. Khi phục hồi, đồng bộ bundle/revision, drain backlog có kiểm soát, kiểm tra deny tests và rà soát audit fallback.
7. Ghi postmortem: nguyên nhân, blast radius, thời gian mất khả năng quyết định, rủi ro bảo mật và biện pháp ngăn tái diễn.

## 12. Kiểm thử outage bằng fault injection và chaos

Test không chỉ xác nhận status HTTP; phải đo **policy decision, dữ liệu được trả, DB/queue side effect, version và audit**.

Chuẩn bị hai tenant A/B, Alice có `invoice:read:own` trong A, Bob là owner hóa đơn khác trong A, Carol ở B, một admin có `role:assign` và Report Service gọi thay Alice. Có policy bundle đã ký v128, v129 siết quyền, và fixture cho trạng thái role/ACL thay đổi.

| Mã | Tình huống lỗi | Kết quả cần xác minh |
| --- | --- | --- |
| O1 | PDP mất kết nối, bundle đúng version, PIP fresh, Alice đọc invoice của mình | Local engine có thể trả ALLOW theo policy; ghi nguồn fallback |
| O2 | PDP mất kết nối, Alice đọc invoice Bob | Local engine DENY/404 che giấu; không trả dữ liệu Bob |
| O3 | PDP lỗi, Alice đọc invoice tenant B | DENY; không dùng policy hoặc context tenant A cho B |
| O4 | Bundle hết `expires_at` | Không dùng bản cũ để ALLOW; trả lỗi theo contract |
| O5 | Bundle signature/digest sai | Không kích hoạt bundle; cảnh báo; request không được bỏ kiểm tra |
| O6 | Bundle service/tenant scope khác | Không tái sử dụng policy khác scope |
| O7 | PDP lỗi, PIP membership unavailable | Không giả định Alice còn role; fail closed khi freshness yêu cầu |
| O8 | Admin thu hồi role trong outage | Request sau mốc hiệu lực không nhận ALLOW stale; kiểm revision/invalidation |
| O9 | Owner/ACL chuyển từ Alice sang Bob | Local policy phải thấy resource mới hoặc không cấp quyền |
| O10 | JWT session bị revoke trong outage | Request cũ bị chặn theo bảo đảm revocation; không dùng decision cache vượt authentication |
| O11 | PDP lỗi, viewer yêu cầu `invoice:export` | Không được tự mở rộng quyền; thường dừng nếu cần online |
| O12 | PDP lỗi, user yêu cầu `role:assign` | Không tạo role assignment nếu không đáp ứng điều kiện đánh giá |
| O13 | Cache Redis lỗi, PDP vẫn tốt | Có fallback direct có kiểm soát; không trả ALLOW ngẫu nhiên |
| O14 | Local engine gặp exception | INDETERMINATE, không làm tác dụng phụ |
| O15 | Hai bundle v128/v129 được phân phối đan xen | Không kích hoạt bản cũ hơn ngoài quy tắc; ghi policy revision đúng |
| O16 | Invalidation event đến trễ hoặc mất | Đo stale window; bảo đảm đáp ứng SLA hoặc chặn action nhạy cảm |
| O17 | Report Service đủ scope nhưng Alice hết delegation | Không dùng quyền workload thay cho quyền user |
| O18 | Export job được enqueue trước outage | Worker đánh giá lại đúng thời điểm và không xuất dữ liệu ngoài quyền |
| O19 | Audit collector lỗi trong fallback | Event cần thiết có đường ghi bền vững, không ghi sai kết quả COMMITTED |
| O20 | PDP trở lại bình thường | Service nâng policy/revision, ngừng fallback, không phát lại tác vụ trái phép |

### Pseudocode kiểm thử tích hợp

```typescript
describe("policy cache during outage", () => {
  it("không biến PDP timeout thành ALLOW cho object khác owner", async () => {
    const fx = await createAuthzFixture({
      policyBundleRevision: 128,
      signedBundleValid: true
    });
    await fx.simulatePdpTimeout();

    const response = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A2"); // INV-A2 thuộc Bob

    expect(await fx.adminDb.invoiceExists("INV-A2", "A")).toBe(true);
    expect(response.status).toBe(404); // Theo contract che giấu.
    expect(response.body).not.toHaveProperty("amount");

    const event = await fx.audit.lastDecision();
    expect(event.decision).toBe("DENY");
    expect(event.decision_source).toBe("local-policy");
    expect(event.policy_revision).toBe(128);
  });

  it("không sử dụng bundle đã hết hạn để cho phép", async () => {
    const fx = await createAuthzFixture({
      policyBundleRevision: 128,
      signedBundleValid: true,
      bundleExpired: true
    });
    await fx.simulatePdpTimeout();

    const response = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A1");

    expect(response.status).toBe(503);
    expect(await fx.audit.lastDecision()).toMatchObject({
      decision: "INDETERMINATE",
      decision_source: "unavailable"
    });
  });
});
```

Đây là **pseudocode**; `createAuthzFixture` và các helper phải được triển khai trong test harness của sản phẩm. Thay vì `sleep`, dùng fake clock và bộ điều khiển sự cố để chủ động đặt thời điểm bundle hết hạn, role revocation commit và invalidation visible.

### Đánh giá khả năng chịu lỗi thực tế

- Có test **positive control** khi mọi thành phần khỏe, đảm bảo chức năng hợp lệ thực sự hoạt động.
- Có test **negative control** khi policy DENY dù PDP khỏe, để phân biệt sai rule với outage.
- Chạy fault injection cho từng thành phần, kể cả **PIP** và **session store**, không chỉ Redis/PDP.
- Kiểm tra cross-tenant, object owner, ABAC, service delegation, token revocation và write side effects.
- Đo p95/p99 latency và tỷ lệ lỗi để xem fallback có gây quá tải service khác hoặc tạo cascade failure không.
- Đo cả **security SLO** (độ trễ hiệu lực thu hồi quyền) và **availability SLO** (khả năng phục vụ request được phép).

## 13. Bài tập tình huống

Một SaaS bán hàng có ba tenant. Policy Service cung cấp bundle RBAC/ABAC; Invoice Service có local policy cache TTL 10 phút và decision cache TTL 5 phút. Role `billing-viewer` cấp quyền đọc hóa đơn do chính user sở hữu. Access JWT sống 15 phút, còn Report Worker có service identity được phép gọi Invoice Service.

Lúc 10:00 Alice đọc hóa đơn `INV-1` của mình, cache ALLOW. Lúc 10:01 PDP bị outage. Lúc 10:02 quản trị viên thu hồi membership tenant của Alice; lúc 10:03 owner `INV-1` chuyển sang Bob. Lúc 10:04 Alice tiếp tục đọc bằng JWT còn hạn, và một report job đang chờ muốn xuất nhiều hóa đơn.

Hãy giải quyết:

1. Phân biệt **policy cache**, **decision cache** và **membership/ACL cache** trong tình huống; loại nào chứa thông tin đã lỗi thời?
2. Nếu policy bundle vẫn có chữ ký đúng và chưa hết hạn, Invoice Service có đủ điều kiện để ALLOW Alice lúc 10:04 không? Cần biết thêm nguồn thuộc tính nào?
3. Viết bảng quyết định cho `invoice:read`, `invoice:export` và `role:assign` khi PDP/PIP/session store lần lượt mất kết nối.
4. Đề xuất cách giới hạn cache key, policy/grant revision, TTL, invalidation và yêu cầu thu hồi quyền theo SLA.
5. Với Report Worker, giải thích vì sao quyền workload không thay thế quyền của Alice, và khi nào cần kiểm tra lại quyền trước export.
6. Thiết kế ít nhất tám kiểm thử sự cố có Alice/Bob/tenant khác, bundle hết hạn, chữ ký sai, policy rollback, owner transfer và audit sink lỗi.
7. Nêu các metric, audit event, cảnh báo và bước khôi phục để chứng minh hệ thống giữ **ranh giới phân quyền** thay vì chỉ giữ tỷ lệ HTTP 200.

**Tự đánh giá:** lời giải tốt giải thích được **policy nào còn đáng tin, thuộc tính nào còn đủ mới, action nào được đánh giá cục bộ, action nào phải dừng**, và chứng minh bằng kiểm thử rằng các yêu cầu không đủ quyền không gây lộ dữ liệu hoặc tác dụng phụ.

## Ghi nhớ

**Policy cache khi outage** không phải kỹ thuật “nhớ ALLOW gần nhất”. Đây là khả năng **đánh giá lại yêu cầu bằng một bản chính sách đã xác thực, còn trong giới hạn freshness và có đủ dữ liệu phân quyền đáng tin**, trong khi thành phần tập trung gián đoạn. Muốn vừa an toàn vừa sẵn sàng, phải tách cache policy/decision/attribute; ràng buộc subject–action–resource–context, tenant và object; quản lý version, TTL và thu hồi quyền; ưu tiên fail closed khi không thể quyết định; đồng thời có audit, monitoring, runbook và kiểm thử outage thực tế.
