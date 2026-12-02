# Local policy decision

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **local policy decision** trong microservices và phân biệt **PDP cục bộ** với PDP tập trung, PEP, PIP và PAP.
2. Thiết kế quyết định authorization gần service bằng **policy bundle đã xác minh** cùng các facts có thẩm quyền, thay vì gọi một authorization server từ xa cho mọi thao tác.
3. Xác định đúng **subject – action – resource – context**, kết hợp RBAC, ABAC, ACL/ownership, tenant và field-level authorization.
4. Phân phối, ký, version, rollout, rollback và thu hồi policy bundle mà không để service chạy với policy không rõ nguồn gốc hoặc stale quá giới hạn.
5. Thiết kế cache, freshness, revocation epoch, decision obligations, fail-closed và transaction guard theo mức độ rủi ro.
6. Thực hành PDP/PEP TypeScript, sơ đồ kiến trúc, audit và ma trận kiểm thử để phát hiện policy drift, TOCTOU, cross-tenant và privilege escalation.

## 1. Local policy decision là gì?

Trong microservices, **local policy decision** là việc một service đánh giá yêu cầu authorization **ngay tại service hoặc trong thành phần chạy sát service**, dựa trên policy đã được phân phối đến nơi đó và các thuộc tính (facts) tin cậy mà service lấy được.

Ví dụ hệ thống thương mại điện tử có:

```text
Identity / Authorization control plane
  -> quản lý role, policy, version, approval
  -> phát hành policy bundle đã ký

orders-service
  -> PDP cục bộ: order:read / order:cancel
  -> PIP cục bộ: order, tenant, membership facts
  -> PEP: API handler + repository guard

payments-service
  -> PDP cục bộ: payment:read / payment:refund
  -> PIP cục bộ: payment, merchant, risk facts
  -> PEP: payment API + transaction

inventory-service
  -> PDP cục bộ: stock:read / stock:reserve
  -> PIP cục bộ: SKU, warehouse, tenant facts
  -> PEP: inventory API + atomic reservation
```

Khi Bình gọi `GET /orders/O17`, `orders-service` xác minh principal, nạp order O17, tenant membership và policy bundle đang active; **PDP cục bộ** quyết định Bình có được `order:read` hay không. Quyết định được đưa ra mà không cần gọi một dịch vụ authorization trung tâm theo từng request, miễn là dữ kiện và policy ở local đáp ứng yêu cầu độ mới.

**Local không có nghĩa “tin những gì service đang giữ trong RAM”.** Service chỉ được đánh giá trên policy có nguồn gốc và chữ ký hợp lệ, cùng facts lấy từ nguồn có thẩm quyền. Một role claim cũ hoặc cache vô thời hạn không trở nên an toàn chỉ vì được lưu gần service.

## 2. Phân biệt local PDP với centralized PDP

| Tiêu chí | Centralized PDP | Local PDP |
| --- | --- | --- |
| Vị trí đánh giá | Dịch vụ policy dùng chung | Trong process, sidecar hoặc node sát service |
| Độ trễ | Có network hop và phụ thuộc dịch vụ policy | Thường thấp hơn, tránh network call mỗi quyết định |
| Khả dụng | Authorization service có thể thành điểm phụ thuộc chung | Service có thể tiếp tục đánh giá khi control plane tạm gián đoạn, trong giới hạn freshness |
| Policy consistency | Dễ có một nơi đánh giá và version | Cần phân phối, theo dõi và đồng bộ bundle giữa nhiều instance |
| Dữ kiện resource | Có thể phải gửi facts qua mạng | Service sở hữu dữ liệu có thể nạp facts trực tiếp |
| Revocation | Có thể cập nhật tập trung và online | Cần epoch, invalidation, bundle refresh hoặc online check theo rủi ro |
| Phạm vi lỗi | Sự cố PDP ảnh hưởng nhiều service | Lỗi bundle/facts có thể ảnh hưởng một service hoặc một nhóm instance |
| Governance | Dễ quản trị rule chung | Cần quản lý policy ownership và tránh drift giữa service |

Hai mô hình không loại trừ nhau. Một hệ thống có thể dùng **central control plane** để soạn, kiểm tra, ký và phân phối policy, còn **data plane** gồm nhiều local PDP để đánh giá request. Một số action rủi ro cao vẫn có thể yêu cầu kiểm tra trạng thái online hoặc service quyết định tập trung.

**Không có đáp án “local luôn nhanh và an toàn hơn”.** Local PDP phù hợp khi service có thể lấy facts tin cậy, policy có thể đóng gói và phân phối, và tổ chức chấp nhận một consistency contract rõ ràng. Nếu cần quyết định dựa trên trạng thái toàn cục thay đổi tức thời mà service không có cách nhận biết, chỉ copy policy vào local không giải quyết được bài toán.

## 3. Kiến trúc control plane và data plane

```mermaid
flowchart TB
    subgraph CP["Authorization control plane"]
      PAP["PAP: policy authoring"]
      REVIEW["Review, test, approval"]
      SIGN["Bundle build + signing"]
      DIST["Policy distribution"]
      IAM["IAM / role / grant management"]
      PAP --> REVIEW --> SIGN --> DIST
      IAM --> DIST
    end
    subgraph DP["Microservices data plane"]
      GW["Gateway / identity verification"]
      O["orders-service"]
      P["payments-service"]
      I["inventory-service"]
      O --> OP["Local PEP + PDP + PIP"]
      P --> PP["Local PEP + PDP + PIP"]
      I --> IP["Local PEP + PDP + PIP"]
      GW --> O
      GW --> P
      GW --> I
    end
    DIST --> OP
    DIST --> PP
    DIST --> IP
```

| Thành phần | Trách nhiệm |
| --- | --- |
| **PAP (Policy Administration Point)** | Soạn, review, approve và quản lý lifecycle của policy |
| **Bundle builder/signer** | Đóng gói policy, schema, version, metadata; ký để xác thực nguồn gốc và integrity |
| **Distribution agent** | Phân phối bundle đến đúng service/environment/region, theo dõi trạng thái rollout |
| **Local PDP** | Đánh giá policy trên trusted facts và trả decision/obligations |
| **PEP** | Cưỡng chế decision: chặn, cho phép hoặc áp obligations |
| **PIP** | Lấy subject/resource/environment attributes từ nguồn có thẩm quyền |
| **Audit/telemetry** | Ghi policy version, decision, reason và execution outcome |

**Policy bundle không phải user token.** Bundle mô tả quy tắc mà service áp dụng; token/identity context mô tả principal đã xác thực. Cả hai phải được xác minh theo cơ chế riêng.

## 4. Một request qua local PEP/PDP

```mermaid
sequenceDiagram
    actor B as Bình
    participant GW as Gateway / IdP verifier
    participant S as orders-service / PEP
    participant PIP as Local PIP + DB
    participant PDP as Local PDP
    participant DB as Orders DB
    B->>GW: HTTPS request + access token
    GW->>GW: Verify identity/token
    GW->>S: Request + trusted identity context
    S->>S: Map route to order:read
    S->>PIP: Load order O17, tenant, ACL, status
    PIP-->>S: Trusted resource facts
    S->>PDP: subject/action/resource/context + active bundle
    PDP-->>S: PERMIT/DENY + obligations + policyVersion
    alt DENY / INDETERMINATE
      S-->>B: Safe error; no data side effect
    else PERMIT
      S->>DB: Scoped read / authorized projection
      DB-->>S: Authorized fields
      S-->>B: Response
    end
```

Một quyết định local vẫn phải theo thứ tự:

1. **Xác thực** principal từ token/session hoặc trusted service identity.
2. **Ánh xạ operation** từ route/RPC/handler thành action do server chọn.
3. **Nạp facts** từ service/database/PIP, có tenant và object scope.
4. **Đánh giá policy** bằng bundle đã xác minh và còn trong freshness window.
5. **Cưỡng chế decision** tại PEP, áp obligations nếu có.
6. **Kiểm tra tại điểm sử dụng/commit** nếu trạng thái quyền hoặc tài nguyên có thể thay đổi giữa PDP và DB.

Gateway đã xác minh token chỉ cung cấp một phần thông tin identity. Backend không được tin header `X-User-Id` hoặc `X-Roles` nếu caller có thể gọi thẳng service và giả mạo header. Cần xác thực kênh gateway-to-service, strip/overwrite header đầu vào và/hoặc service tự verify access token đúng audience.

## 5. Subject, action, resource và context trong microservice

| Thành phần | Ví dụ trong orders-service | Nguồn đáng tin |
| --- | --- | --- |
| **Subject** | `user:binh`, `client:fulfillment-worker` | Token/session đã verify hoặc workload identity |
| **Action** | `order:read`, `order:cancel`, `order:refund` | Route/RPC/handler do server map |
| **Resource** | `order:O17@North` | DB của orders-service, truy vấn có tenant scope |
| **Context** | tenant, session age, risk, request time, channel | PIP/IAM/clock server và request context đã xác minh |

Ví dụ facts:

```text
subject = user:binh
action  = order:read
resource = order:O17, tenant=North, owner=Lan,
           readers=[Binh], status=active
context = token.aud=orders-api, scope=orders.read,
          membership=viewer@North, account=active
decision = PERMIT với projection [id, status, createdAt]
```

**Tenant ID trong URL là selector, không phải grant.** `/tenants/North/orders/O17` nói caller muốn truy cập North; service phải kiểm tra membership và xác minh O17 thực sự thuộc North. Tương tự, `resourceId` trong message nội bộ không chứng minh caller có quyền với resource đó.

## 6. Trusted facts và dữ liệu client không đáng tin

| Dữ kiện | Nguồn hợp lệ | Không lấy từ |
| --- | --- | --- |
| Actor ID | Verified token/session principal | Request body, query, arbitrary header |
| Client/workload ID | Verified client credentials, mTLS/mesh identity theo profile | `clientId` tự khai |
| Tenant membership | IAM/PIP hoặc authoritative membership store | `role=admin` trong JSON |
| Resource owner/ACL/status | DB của service sở hữu resource | Owner ID do client gửi |
| Action | Route/RPC/GraphQL resolver mapping | `body.action` |
| Token scope/audience | Verified access token/introspection | JWT decode chưa verify |
| Risk/device/MFA | Trusted risk/IdP/session provider | `isTrustedDevice=true` trong body |
| Time/expiry | Clock server/DB có contract | Client clock |
| Policy version | Bundle loader đã xác minh | Header/query của caller |

Local PDP chỉ đáng tin nếu **PEP/PIP tạo facts đúng**. Policy engine tốt không thể cứu một service đã đưa `tenantId` giả, owner giả hoặc actor không xác minh vào input.

## 7. Ví dụ policy nghiệp vụ

Trong module giả lập, Bình là viewer@North, Lan là owner R17, Minh là editor@North nhưng không có ACL R17; Hòa là editor@South và owner R77.

| Action | Policy minh họa | Quyền không tự suy ra |
| --- | --- | --- |
| `order:read` | Token scope + membership cùng tenant + owner/reader ACL | Không đọc mọi order trong tenant |
| `order:update` | Scope write + role editor + owner/editor ACL + status active | Không đổi tenant/owner/billing fields |
| `order:cancel` | Action riêng, order chưa shipped, owner hoặc delegated role phù hợp | Không suy từ update |
| `order:refund` | Permission finance riêng, amount/risk/context/approval | Không suy từ cancel/admin role |
| `order:list` | Query scope tenant và filter/row policy | Không list mọi row rồi lọc frontend |

**Role không thay quyền đối tượng.** Minh có editor@North nhưng không tự sửa R17 nếu policy yêu cầu owner/editor ACL. Hòa không được dùng editor@South để đọc R17@North. Bình có thể đọc O17 qua ACL nhưng không được refund.

Đây là policy minh họa cho bài học; sản phẩm thật cần định nghĩa rõ role, ACL, action, trạng thái order và quyền ngoại lệ, không suy từ tên role chung.

## 8. Local PDP: kiểu dữ liệu và hợp đồng quyết định

Đoạn TypeScript sau là **pseudocode** mô tả ranh giới dữ liệu. Nó không thay thư viện xác minh token, chữ ký bundle hoặc DB transaction.

```ts
type Effect = "PERMIT" | "DENY" | "INDETERMINATE";
type OrderAction =
  | "order:read"
  | "order:update"
  | "order:cancel";

type VerifiedPrincipal = {
  subjectId: string;
  principalType: "user" | "client";
  issuer: string;
  audience: string;
  scopes: readonly string[];
  tokenExpiresAtMs: number;
};
type Membership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  role: "viewer" | "editor" | "finance";
  permissions: readonly OrderAction[];
  expiresAtMs: number;
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
  version: number;
};
type OrderResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  readerIds: readonly string[];
  editorIds: readonly string[];
  status: "draft" | "active" | "shipped" | "cancelled";
  version: number;
};
type PolicyBundle = {
  service: "orders-service";
  environment: "production" | "staging";
  version: string;
  sequence: number;
  minimumAcceptedSequence: number;
  revocationEpoch: number;
  schemaVersion: number;
  issuer: string;
  policyFiles: readonly string[];
  issuedAtMs: number;
  expiresAtMs: number;
  ruleset: "orders-authz-v1";
};
type TrustedContext = {
  action: OrderAction;         // Server route mapping
  requestedTenantId: string;   // URL selector đã parse
  resourceId: string;
  nowMs: number;               // Server clock
  expectedAudience: "orders-api";
};
type Facts = {
  principal: VerifiedPrincipal | null;
  membership: Membership | null;
  tenant: Tenant | null;
  order: OrderResource | null;
  context: TrustedContext | null;
};
type Obligation =
  | { type: "field-projection"; fields: readonly string[] }
  | { type: "audit"; event: string }
  | { type: "step-up"; method: "mfa" }
  | { type: "row-filter"; tenantId: string };
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
  obligations: readonly Obligation[];
};

const TRUSTED_ISSUER = "https://auth.example.test";
const POLICY_MAX_AGE_MS = 10 * 60 * 1000;
const MAX_REVOCATION_STATE_AGE_MS = 60 * 1000;
function result(
  effect: Effect, reason: string, version: string,
  obligations: readonly Obligation[] = []
): Decision {
  return { effect, reason, policyVersion: version, obligations };
}
function validTime(n: unknown): n is number {
  return typeof n === "number" &&
    Number.isSafeInteger(n) && n >= 0;
}
```

**Hợp đồng quan trọng:** `VerifiedPrincipal` chỉ được dựng từ verifier đã kiểm chữ ký/issuer/audience/type/expiry hoặc introspection có xác thực. `PolicyBundle` chỉ được nạp sau khi kiểm chữ ký, service/environment binding, version và freshness. TypeScript type không tạo ra các bảo đảm runtime này.

## 9. Policy bundle cục bộ

Một policy bundle có thể chứa:

- **Policy rules**: action, điều kiện subject/resource/context, effect, obligations.
- **Schema**: định nghĩa kiểu của facts và decision, version schema.
- **Service binding**: policy dành cho `orders-service`, environment và audience cụ thể.
- **Metadata**: bundle version/sequence, issued/expiry time, issuer, checksum.
- **Signature**: chữ ký của hệ thống phát hành đáng tin, tách khỏi bundle content.
- **Compatibility metadata**: phiên bản PDP/runtime tối thiểu và migration requirements.

Ví dụ manifest **minh họa** (không phải định dạng chuẩn bắt buộc):

```json
{
  "service": "orders-service",
  "environment": "production",
  "version": "orders-authz-2026.11.28.4",
  "sequence": 104,
  "minimumAcceptedSequence": 103,
  "revocationEpoch": 12,
  "schemaVersion": 2,
  "ruleset": "orders-authz-v1",
  "issuedAtMs": 1795856400000,
  "expiresAtMs": 1795857000000,
  "policyFiles": ["orders.rego", "field-projection.json"],
  "issuer": "authorization-control-plane",
  "digest": "sha256:example-digest",
  "signature": "<detached-signature>"
}
```

Manifest không tự xác minh chính nó. Service phải kiểm chữ ký detached bằng **public key đã cấu hình tin cậy**, digest của toàn bộ nội dung, service/environment binding, sequence và thời hạn. Không lấy public key từ URL tùy ý do bundle khai.

Trong hợp đồng minh họa, digest được tính trên **nội dung policy files**; chữ ký detached xác thực canonical manifest (bao gồm digest) cùng metadata bundle, nhưng không bao gồm chính trường signature. Cách canonicalization và phạm vi bytes được ký phải được thống nhất giữa signer và verifier để tránh digest/signature circularity hoặc parse khác nhau.

**Bundle không nên chứa secret.** Policy có thể tham chiếu tên permission, attribute hoặc secret reference; khóa ký private, database password và broker credential phải ở hệ thống secret management riêng.

## 10. Nạp và kích hoạt bundle an toàn

Quy trình nạp bundle cần tránh trạng thái “đã tải file là policy active”:

1. Tải bundle qua kênh được xác thực, giới hạn kích thước và schema.
2. Xác minh chữ ký, digest, issuer/key ID, service/environment, version/sequence và thời gian.
3. Kiểm tra runtime compatibility, policy compile/parse, static validation và policy tests.
4. Nạp vào **candidate slot**; không thay active bundle ngay trong lúc đang ghi dở.
5. Chạy health checks và smoke decisions trên test fixtures.
6. **Atomic swap** reference active bundle; mỗi decision dùng một version nhất quán trong toàn bộ evaluation.
7. Ghi telemetry về bundle version/activation result; phát hiện node chưa nhận version mới.
8. Rollback về version trước chỉ khi version đó còn được phép theo revocation/security policy; không tự rollback về bundle đã bị thu hồi.

### TypeScript: bundle loader (pseudocode)

```ts
type VerifiedBundle = {
  manifest: PolicyBundle;
  compiledPolicy: CompiledPolicy;
  digest: string;
};
type TrustedPolicyRuntimeState = {
  minimumAcceptedSequence: number;
  minimumRevocationEpoch: number;
  lastControlPlaneContactMs: number;
  revokedDigests: readonly string[];
};

let activeBundle: VerifiedBundle | null = null;

async function stageAndActivateBundle(downloaded: Uint8Array) {
  if (downloaded.byteLength > MAX_POLICY_BUNDLE_BYTES) {
    throw new Error("BUNDLE_TOO_LARGE");
  }
  const parsed = parseBundleStrict(downloaded);
  if (!parsed.ok) throw new Error("BUNDLE_SCHEMA_INVALID");

  // Trust key lấy từ local trust store / key rotation config.
  // Không lấy public key từ manifest hoặc untrusted URL.
  const signatureValid = await trustedBundleVerifier.verify({
    content: parsed.canonicalContent,
    signature: parsed.signature,
    keyId: parsed.keyId,
    trustedService: "authorization-control-plane",
  });
  if (!signatureValid) throw new Error("BUNDLE_SIGNATURE_INVALID");
  const computedDigest = await digestPolicyFiles(parsed.policyFiles);
  if (computedDigest !== parsed.manifest.digest) {
    throw new Error("BUNDLE_DIGEST_MISMATCH");
  }
  if (parsed.manifest.issuer !== "authorization-control-plane") {
    throw new Error("BUNDLE_ISSUER_INVALID");
  }

  const candidate = await compileAndValidatePolicy(parsed);
  const current = activeBundle;
  // Floor phải được lưu bền vững và cập nhật từ control plane đã verify,
  // không lấy chỉ từ chính candidate bundle đang kiểm tra.
  const trustedFloor = await trustedBundleState.load();
  if (!validTime(trustedFloor.minimumAcceptedSequence) ||
      !validTime(trustedFloor.minimumRevocationEpoch) ||
      !Array.isArray(trustedFloor.revokedDigests) ||
      !trustedFloor.revokedDigests.every(d => typeof d === "string")) {
    throw new Error("TRUSTED_POLICY_STATE_INVALID");
  }
  if (current && candidate.manifest.sequence <=
      current.manifest.sequence) {
    throw new Error("BUNDLE_ROLLBACK_OR_REPLAY");
  }
  if (!validTime(candidate.manifest.sequence) ||
      !validTime(candidate.manifest.minimumAcceptedSequence) ||
      !validTime(candidate.manifest.revocationEpoch) ||
      candidate.manifest.sequence <
        Math.max(
          candidate.manifest.minimumAcceptedSequence,
          trustedFloor.minimumAcceptedSequence
        ) ||
      (current && candidate.manifest.revocationEpoch <
        current.manifest.revocationEpoch) ||
      candidate.manifest.revocationEpoch <
        trustedFloor.minimumRevocationEpoch ||
      trustedFloor.revokedDigests.includes(candidate.digest)) {
    throw new Error("BUNDLE_SEQUENCE_OR_REVOCATION_INVALID");
  }
  if (candidate.manifest.service !== "orders-service" ||
      candidate.manifest.environment !== currentEnvironment()) {
    throw new Error("BUNDLE_WRONG_TARGET");
  }
  const nowMs = trustedServerNowMs();
  if (!validTime(candidate.manifest.issuedAtMs) ||
      !validTime(candidate.manifest.expiresAtMs) ||
      candidate.manifest.issuedAtMs > nowMs ||
      candidate.manifest.expiresAtMs <= nowMs) {
    throw new Error("BUNDLE_TIME_INVALID");
  }
  await runPolicySmokeTests(candidate);

  // Atomic pointer swap: request nào đã lấy snapshot bundle
  // tiếp tục dùng một bundle thống nhất trong evaluation đó.
  activeBundle = candidate;
  recordBundleActivation(candidate.manifest.version);
}
```

**Đây là pseudocode, không phải triển khai cryptographic verifier.** `trustedBundleVerifier` phải là thư viện/hạ tầng ký đã được kiểm chứng; `canonicalContent` phải có quy tắc canonicalization rõ. Thực tế còn cần xử lý concurrency khi nhiều update đến cùng lúc, persistence active sequence qua restart và key rotation.

**Trusted floor phải tồn tại qua restart.** Nếu service khởi động lại và quên highest accepted sequence/revocation epoch, một bundle cũ nhưng từng được ký có thể bị phát lại. Lưu floor trong state bền vững được bảo vệ; bootstrap cần pin minimum sequence/epoch hoặc lấy signed revocation metadata từ control plane. Trường `minimumAcceptedSequence` nằm trong candidate bundle không tự chứng minh rằng đó là floor mới nhất.

## 11. PDP đánh giá policy tại local

Policy minh họa:

- `order:read`: yêu cầu token đúng issuer/audience/scope, membership active cùng tenant; actor là owner hoặc có reader/editor ACL. Trả projection giới hạn.
- `order:update`: yêu cầu scope write, role editor và owner/editor ACL; chỉ thay đổi field được cho phép.
- `order:cancel`: action riêng; chỉ draft/active và actor có quyền owner/editor phù hợp. Không cancel order đã shipped.
- Unknown action, facts thiếu hoặc bundle không hợp lệ **không bao giờ PERMIT**.

```ts
function evaluateLocalPolicy(
  bundle: VerifiedBundle,
  facts: Facts,
  runtime: TrustedPolicyRuntimeState
): Decision {
  const version = bundle.manifest.version;
  const b = bundle.manifest;
  const { principal: p, membership: m,
    tenant, order: o, context: c } = facts;

  // PDP không tự nạp facts; nó chỉ đánh giá trusted snapshot.
  if (!c || !validTime(c.nowMs) ||
      !validTime(b.expiresAtMs) ||
      b.expiresAtMs <= c.nowMs ||
      !validTime(b.issuedAtMs) ||
      b.issuedAtMs > c.nowMs ||
      !validTime(runtime.minimumAcceptedSequence) ||
      !validTime(runtime.minimumRevocationEpoch) ||
      !validTime(runtime.lastControlPlaneContactMs) ||
      runtime.lastControlPlaneContactMs > c.nowMs ||
      !Array.isArray(runtime.revokedDigests) ||
      !["order:read", "order:update", "order:cancel"].includes(c.action) ||
      typeof c.requestedTenantId !== "string" || !c.requestedTenantId ||
      typeof c.resourceId !== "string" || !c.resourceId ||
      !Number.isSafeInteger(b.sequence) ||
      !Number.isSafeInteger(b.minimumAcceptedSequence) ||
      !Number.isSafeInteger(b.revocationEpoch) ||
      b.service !== "orders-service" ||
      b.environment !== currentEnvironment() ||
      b.sequence < b.minimumAcceptedSequence ||
      b.sequence < runtime.minimumAcceptedSequence ||
      b.revocationEpoch < runtime.minimumRevocationEpoch ||
      runtime.revokedDigests.includes(bundle.digest) ||
      c.nowMs - b.issuedAtMs > POLICY_MAX_AGE_MS) {
    return result("INDETERMINATE", "POLICY_STALE_OR_CONTEXT_INVALID",
      version);
  }
  if (c.action === "order:cancel" &&
      c.nowMs - runtime.lastControlPlaneContactMs >
        MAX_REVOCATION_STATE_AGE_MS) {
    return result("INDETERMINATE",
      "REVOCATION_STATE_TOO_STALE_FOR_HIGH_RISK_ACTION", version);
  }
  if (!p || p.issuer !== TRUSTED_ISSUER ||
      p.audience !== c.expectedAudience ||
      p.principalType !== "user" ||
      typeof p.subjectId !== "string" || !p.subjectId ||
      !validTime(p.tokenExpiresAtMs) ||
      p.tokenExpiresAtMs <= c.nowMs ||
      !Array.isArray(p.scopes) ||
      !p.scopes.every(s => typeof s === "string")) {
    return result("DENY", "PRINCIPAL_NOT_ACCEPTABLE", version);
  }
  if (!m || m.active !== true ||
      m.subjectId !== p.subjectId ||
      m.tenantId !== c.requestedTenantId ||
      !validTime(m.expiresAtMs) ||
      m.expiresAtMs <= c.nowMs ||
      !validTime(m.version) ||
      !Array.isArray(m.permissions) ||
      !m.permissions.every(permission => typeof permission === "string") ||
      !m.permissions.includes(c.action)) {
    return result("DENY", "MEMBERSHIP_INVALID", version);
  }
  if (!tenant || tenant.id !== c.requestedTenantId ||
      tenant.status !== "active" ||
      !validTime(tenant.version)) {
    return result("DENY", "TENANT_NOT_ACTIVE", version);
  }
  if (!o || o.id !== c.resourceId ||
      o.tenantId !== c.requestedTenantId ||
      typeof o.ownerId !== "string" || !o.ownerId ||
      !["draft", "active", "shipped", "cancelled"].includes(o.status) ||
      o.status === "cancelled" ||
      !validTime(o.version) ||
      !Array.isArray(o.readerIds) ||
      !Array.isArray(o.editorIds) ||
      !o.readerIds.every(id => typeof id === "string") ||
      !o.editorIds.every(id => typeof id === "string")) {
    return result("DENY", "RESOURCE_NOT_IN_SCOPE", version);
  }

  const owner = o.ownerId === p.subjectId;
  const reader = o.readerIds.includes(p.subjectId);
  const editor = o.editorIds.includes(p.subjectId);
  const requiredScope =
    c.action === "order:read" ? "orders.read" :
    c.action === "order:update" ? "orders.write" :
    "orders.cancel";
  if (!p.scopes.includes(requiredScope)) {
    return result("DENY", "SCOPE_INSUFFICIENT", version);
  }

  if (c.action === "order:read" && (owner || reader || editor)) {
    return result("PERMIT", "ORDER_READ_ALLOWED", version, [
      { type: "field-projection",
        fields: ["id", "status", "createdAt"] },
      { type: "row-filter", tenantId: c.requestedTenantId },
      { type: "audit", event: "order.read" },
    ]);
  }
  if (c.action === "order:update" &&
      m.role === "editor" && (owner || editor) &&
      o.status === "draft") {
    return result("PERMIT", "ORDER_UPDATE_ALLOWED", version, [
      { type: "audit", event: "order.update" },
    ]);
  }
  if (c.action === "order:cancel" &&
      m.role === "editor" && (owner || editor) &&
      (o.status === "draft" || o.status === "active")) {
    return result("PERMIT", "ORDER_CANCEL_ALLOWED", version, [
      { type: "audit", event: "order.cancel" },
      { type: "step-up", method: "mfa" },
    ]);
  }
  return result("DENY", "ACTION_OR_OBJECT_NOT_GRANTED", version);
}
```

### Đọc kết quả PDP

| Tình huống | Decision |
| --- | --- |
| Bình viewer@North, reader ACL O17, scope orders.read | `PERMIT` đọc projection |
| Bình thử O18 private cùng North | `DENY` |
| Minh editor@North nhưng không owner/editor ACL O17 | `DENY` update |
| Hòa editor@South đọc O17@North | `DENY` cross-tenant |
| Token scope đúng nhưng membership hết hạn | `DENY` |
| Bundle hết hạn/quá freshness window | `INDETERMINATE`, PEP không cho dữ liệu |
| Action chưa khai báo | `DENY` mặc định |

**PDP chỉ quyết định.** Nó không tự thực thi field projection, MFA step-up, audit hay row filtering. PEP phải **enforce từng obligation**; nếu không thể thực hiện một obligation bắt buộc, không được biến PERMIT thành response không giới hạn.

## 12. PEP: ánh xạ route, nạp facts và cưỡng chế obligations

Một endpoint đọc order:

```http
GET /tenants/North/orders/O17
Authorization: Bearer <access-token-for-orders-api>
```

PEP phải:

1. Verify token/session hoặc trusted gateway identity theo service contract.
2. Chọn action `order:read` từ GET route; không nhận `action` từ body.
3. Lấy **một snapshot bundle active** và kiểm freshness.
4. Nạp order bằng query `id + tenantId`, membership bind actor + tenant.
5. Gọi local PDP với facts đã xác minh.
6. Nếu PERMIT, thực thi projection/audit/row filter theo obligations; nếu không thực hiện được thì fail closed.

```ts
// PSEUDOCODE: HTTP, DB, verifier và audit adapters cần implement.
async function getOrderHandler(request) {
  const principal = await verifyAccessTokenForOrdersApi(
    request.headers.authorization
  );
  if (!principal) return http(401);
  const path = parseTenantOrderPathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, orderId } = path.value;

  // Snapshot reference giữ nguyên cho toàn bộ lần evaluate.
  const bundle = activeBundle;
  if (!bundle) return http(503);

  let membership: Membership | null;
  let tenant: Tenant | null;
  let order: OrderResource | null;
  try {
    [membership, tenant, order] = await Promise.all([
      membershipStore.get({ subjectId: principal.subjectId, tenantId }),
      tenantStore.getById(tenantId),
      orderStore.findFirst({ where: { id: orderId, tenantId } }),
    ]);
  } catch {
    return http(503); // PIP/DB unavailable -> no PERMIT.
  }
  if (!order) return http(404);

  let decision: Decision;
  try {
    const runtimeState = await trustedPolicyState.current();
    if (!runtimeState) return http(503);
    decision = evaluateLocalPolicy(bundle, {
      principal, membership, tenant, order,
      context: {
        action: "order:read",
        requestedTenantId: tenantId,
        resourceId: orderId,
        nowMs: trustedServerNowMs(),
        expectedAudience: "orders-api",
      },
    }, runtimeState);
  } catch {
    return http(503);
  }
  if (decision.effect !== "PERMIT") {
    auditAuthorizationDecisionSafely({
      actorId: principal.subjectId, tenantId, orderId,
      decision,
    });
    return decision.effect === "INDETERMINATE"
      ? http(503) : http(403);
  }

  let readObligations;
  try {
    readObligations = enforceReadObligations(decision);
  } catch {
    return http(503);
  }
  if (readObligations.tenantFilter !== tenantId) return http(503);
  try {
    const data = await readOrderProjectionWithGuard({
      actorId: principal.subjectId,
      tenantId, orderId,
      expectedOrderVersion: order.version,
      expectedMembershipVersion: membership!.version,
      fields: readObligations.fields,
      rowFilterTenantId: readObligations.tenantFilter,
      revalidateAtRead: true,
    });
    await writeRequiredAuditOrFail({
      actorId: principal.subjectId, tenantId, orderId,
      action: readObligations.auditEvent,
      policyVersion: decision.policyVersion,
    });
    return http(200, data);
  } catch (error) {
    return safeAuthorizationReadError(error);
  }
}
```

**Thứ tự audit phụ thuộc semantics dữ liệu.** Với read nhạy cảm, nếu audit bắt buộc phải bền vững trước khi trả data thì hãy ghi audit intent trước response và hoàn tất theo cơ chế đáng tin. Ví dụ pseudocode trên chỉ minh họa việc kiểm tra lỗi audit; production cần quy định rõ khi nào một lần đọc được coi là đã xảy ra và cách xử lý audit store outage.

## 13. Policy distribution: cập nhật bundle đến nhiều instance

Một microservice thường chạy nhiều replica, nhiều zone hoặc nhiều region. Nếu mỗi instance nhận bundle ở thời điểm khác nhau, trong một khoảng thời gian có thể tồn tại **policy version khác nhau**:

```text
orders-service replica A: policy v104
orders-service replica B: policy v104
orders-service replica C: policy v103  <- chưa nhận update
orders-service replica D: policy v102  <- bị partition
```

Điều này không nhất thiết luôn là lỗi: rollout có thể có cửa sổ chuyển tiếp được phê duyệt. Nhưng hệ thống phải biết **instance nào đang áp version nào**, thời gian nhận, lý do fail và có giới hạn stale rõ ràng. Một node chạy policy quá cũ không được âm thầm tiếp tục PERMIT các action nhạy cảm.

### Mô hình push và pull

| Cơ chế | Ưu điểm | Điều cần kiểm soát |
| --- | --- | --- |
| **Push** từ control plane | Cập nhật nhanh, dễ báo trạng thái rollout | Retry, duplicate, out-of-order, node offline, signature và atomic activation |
| **Pull/poll** theo lịch | Đơn giản, service tự phục hồi khi online | Poll interval, thundering herd, bundle expiry và phát hiện update khẩn |
| **Sidecar agent** | Tách distribution/verification khỏi application process | Local IPC authentication, sidecar availability, version mismatch |
| **Embedded SDK** | Ít network hop, gọi PDP trực tiếp trong code | Runtime lifecycle, policy compile, bundle update concurrency |

Một mô hình thường dùng: control plane publish **immutable bundle version**, sidecar/agent tải và xác minh, service lấy một immutable snapshot qua local IPC. Có thể dùng SDK nhúng nếu application quản lý lifecycle và verifier đúng.

### Rollout có kiểm soát

1. **Build** policy bundle từ source đã review; gắn version tăng đơn điệu.
2. **Static check**: schema, compile, dependency, unknown action, policy lint.
3. **Unit/contract test**: fixtures allow/deny/obligations, compatibility với service version.
4. **Canary**: phát tới một nhóm instance, so sánh decision distribution với version hiện tại.
5. **Progressive rollout**: mở rộng theo service/region/tenant cohort, theo dõi stale nodes và error rate.
6. **Atomic activation**: mỗi request lấy đúng một version; không thay nửa bundle.
7. **Convergence check**: xác nhận toàn bộ instance hoặc xác định rõ node bị cô lập.
8. **Rollback**: chỉ quay lại version còn được phép, không rollback qua emergency revoke/tombstone.

**Shadow evaluation** có thể chạy policy mới song song để ghi khác biệt, nhưng chỉ dùng cho quan sát. Không để shadow decision vô tình cho phép request hoặc thực hiện side effect.

## 14. Policy version, expiry, sequence và emergency revocation

Một bundle có ít nhất hai khái niệm thời gian khác nhau:

- **Policy validity**: bundle có được phép sử dụng về mặt thời gian/sequence hay không.
- **Fact freshness**: membership, ACL, session, account và resource facts có còn mới không.

Bundle còn hạn không chứng minh facts không stale; facts mới không cứu được bundle đã hết hạn hoặc bị revoke.

### Version và sequence

| Trường | Ý nghĩa |
| --- | --- |
| `version` | Nhãn dễ đọc để audit/review, ví dụ `orders-authz-104` |
| `sequence` | Số thứ tự tăng đơn điệu, chống replay bundle cũ |
| `issuedAt/expiresAt` | Thời hạn sử dụng bundle |
| `digest` | Nhận diện chính xác nội dung đã ký |
| `signingKeyId` | Khóa nào đã ký, được resolve từ trust store |
| `revocationEpoch` | Mốc hoặc generation để từ chối bundle/grant đã bị thu hồi |
| `minimumAcceptedSequence` | Mốc tối thiểu được phép áp dụng khi có emergency update |

**Không chỉ so sánh chuỗi version.** So sánh `"v10"` và `"v9"` theo lexicographic có thể cho kết quả sai. Dùng sequence dạng số an toàn hoặc versioning contract được định nghĩa.

### Emergency revoke

Nếu v104 vô tình mở `order:refund` cho viewer, chỉ publish v105 qua polling 10 phút có thể để lộ cửa sổ nguy hiểm. Cần **revoke/tombstone channel riêng** có thể được kiểm tra nhanh:

- Từ chối bundle sequence thấp hơn minimum accepted sequence.
- Tăng authorization epoch cho policy/service/tenant hoặc principal/resource theo phạm vi phù hợp.
- Phát invalidation event qua control plane; service nhận event phải xác minh nguồn.
- Với action rủi ro cao, kiểm epoch hoặc policy status online trước commit.
- Node không nhận được emergency revoke trong freshness window phải chuyển sang **INDETERMINATE/deny** đối với action bị ảnh hưởng hoặc ngừng nhận traffic.

**Một revoke event bị mất không thể được coi là đã revoke toàn hệ thống.** Control plane cần theo dõi acknowledgement/convergence và có đường kiểm tra authoritative cho những hành động yêu cầu hiệu lực tức thời.

## 15. Policy freshness và cách xử lý control plane outage

Giả sử local PDP đang dùng bundle v104. Control plane mất kết nối 4 phút. Có thể tiếp tục đánh giá nếu:

- Bundle chữ ký hợp lệ, đúng service/environment và chưa hết hạn.
- Bundle chưa bị revoke theo trạng thái mà service biết.
- Facts có freshness/epoch phù hợp.
- Hành động không yêu cầu online authorization/revocation check tức thời.

Nếu bundle quá stale hoặc trạng thái revoke không xác minh được, service cần trả **INDETERMINATE** và PEP xử lý theo risk policy. Không tự kéo dài bundle expiry hoặc dùng fallback `allowAll`.

| Loại action | Ví dụ | Outage/freshness policy gợi ý |
| --- | --- | --- |
| Read metadata ít nhạy cảm | Xem trạng thái order của chính user | Có thể tiếp tục trong bounded stale window nếu facts còn đủ mới |
| Read dữ liệu cá nhân | Đọc địa chỉ, lịch sử giao dịch | Freshness ngắn hơn, field projection và audit |
| Write nghiệp vụ | Update/cancel order | Yêu cầu bundle + membership/object state đủ mới tại commit |
| High-risk | Refund, thay bank account, role admin | Có thể bắt buộc online epoch/approval check; outage → deny/503 |
| Tenant/security admin | Grant role, purge, key rotation | Không dùng stale local decision để vượt workflow control plane |

**Không có một TTL chung cho mọi service.** Freshness contract phải dựa trên rủi ro, tốc độ thay đổi policy, yêu cầu revoke và khả năng cập nhật authoritative facts. Nếu sản phẩm cần “revoke ngay”, phải định nghĩa điểm hiệu lực và bảo đảm kỹ thuật tương ứng.

### Trạng thái quyết định

| PDP result | Nghĩa | PEP xử lý |
| --- | --- | --- |
| `PERMIT` | Policy đã đánh giá và cho phép | Chỉ thực thi khi obligations enforce được và guard còn hợp lệ |
| `DENY` | Policy từ chối rõ ràng | Không thực thi, trả lỗi an toàn |
| `INDETERMINATE` | Không thể đưa ra quyết định tin cậy | Không PERMIT; retry/503 hoặc đóng luồng tùy policy |
| `NOT_APPLICABLE` | Không có rule áp dụng (nếu engine hỗ trợ) | Mặc định DENY trừ khi policy composition có quy tắc explicit |

**Không collapse lỗi thành DENY mù quáng nếu cần vận hành:** phân biệt invalid credential, policy deny và dependency unavailable trong log/metrics. Nhưng ở phía quyền dữ liệu, không có trạng thái nào trong số đó tự được chuyển thành PERMIT.

## 16. Cache quyết định local

Local PDP nhanh không có nghĩa mọi request nên cache kết quả `PERMIT`. Cache decision chỉ an toàn khi key bao gồm **mọi input có ảnh hưởng đến policy** và TTL/invalidations đáp ứng freshness contract.

Một key quá yếu:

```text
BAD:
  cache["user:binh"] = PERMIT

GOODER:
  key = hash(
    subjectId, principalType, issuer, audience, scopesFingerprint,
    action, tenantId, resourceType, resourceId,
    resourceVersion, membershipVersion, policyBundleDigest,
    revocationEpoch, relevantContextFingerprint
  )
```

Tên `GOODER` ở ví dụ chỉ có nghĩa key giàu dữ kiện hơn; ngay cả key này cũng không tự an toàn nếu bỏ device/MFA/approval/time/risk attributes đang được policy sử dụng.

### Quy tắc cache

- Cache **decision** khác cache **facts** và cache **response**; mỗi loại có TTL, scope và invalidation riêng.
- Không cache PERMIT qua `expiresAt` của token, membership, approval, policy bundle hoặc resource grant.
- Không dùng cache key chỉ có user ID, resource ID hay route; phải bind tenant, action và policy-relevant attributes.
- Khi role/ACL/tenant/security epoch thay đổi, invalidate hoặc làm key version mới.
- **DENY cache** cũng cần TTL hợp lý: grant mới có thể đã được cấp; không để user bị khóa ngoài quá lâu.
- Không trả response chứa PII đã cache cho actor khác; response cache cần principal/tenant/projection partition hoặc không dùng shared cache.
- Cache hit vẫn phải tuân thủ nghĩa vụ audit, rate limit và obligations có side effect.

### Không cache quyết định có yếu tố thời gian như hằng số

Policy `MFA age < 5 minutes`, approval expiry hoặc token expiry thay đổi theo thời gian dù các version khác giữ nguyên. Có thể tính `decisionValidUntil` bằng giới hạn sớm nhất của tất cả time bounds, rồi dùng `min(cacheTTL, decisionValidUntil-now)`. Nếu không biết thời hạn chính xác, không cache PERMIT cho action đó.

## 17. Decision obligations: PERMIT có điều kiện thực thi

PDP có thể trả không chỉ effect mà cả **obligations**:

| Obligation | Ví dụ | PEP phải làm |
| --- | --- | --- |
| Field projection | `[id,status,createdAt]` | Query/serialize đúng trường |
| Row filter | `tenantId=North` | Áp vào DB query trước phân trang/count |
| Step-up | MFA trong 5 phút | Kiểm chứng IdP/session; nếu chưa đủ, yêu cầu step-up |
| Audit | `order.refund.requested` | Ghi audit theo độ bền yêu cầu |
| Masking | Ẩn 4 số cuối tài khoản | Mask trước response/log/export |
| Rate/amount limit | Refund tối đa theo ngưỡng | Guard ở transaction/business layer |
| Destination restriction | Export vào storage bucket cho phép | Server chọn destination allowlist |

**PEP phải hiểu obligation type và fail closed khi không thực hiện được.** Không được bỏ qua obligation lạ rồi vẫn PERMIT; bundle schema cần định nghĩa semantics và version. Nếu service chưa hỗ trợ obligation mới, rollout bundle phải kiểm compatibility trước activation.

### Ví dụ enforcement

```ts
function enforceReadObligations(decision: Decision) {
  if (decision.effect !== "PERMIT") {
    throw new AuthorizationDenied(decision.reason);
  }
  const projection = decision.obligations.find(
    o => o.type === "field-projection"
  );
  const audit = decision.obligations.find(o => o.type === "audit");
  const rowFilter = decision.obligations.find(
    o => o.type === "row-filter"
  );
  if (!projection || !audit || !rowFilter) {
    throw new Error("REQUIRED_OBLIGATION_MISSING");
  }
  return {
    fields: projection.fields,
    tenantFilter: rowFilter.tenantId,
    auditEvent: audit.event,
  };
}
```

Đoạn code chỉ minh họa kiểm tra obligation bắt buộc; thực tế phải validate schema, duplicate/conflicting obligations, không cho field tùy ý và áp tenant filter vào **data query**, không chỉ kiểm response sau khi đã tải tất cả rows.

## 18. Local PIP: facts phải gần service nhưng vẫn có nguồn gốc

Local PDP không nhất thiết có một bản sao mọi dữ liệu IAM. **PIP** có thể kết hợp:

- **Local resource facts**: order, owner, status, tenant, version từ database của orders-service.
- **Identity facts**: subject, issuer, audience, scopes, session expiry từ token verifier.
- **Membership facts**: role/permissions/tenant membership từ IAM hoặc replicated membership store.
- **Context facts**: thời gian server, request channel, MFA/risk/device assertions từ nguồn tin cậy.
- **Service facts**: workload identity, client registration, internal job grant.

### Cách lấy facts

| Cách | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Query authoritative DB mỗi request | Action nhạy cảm, dữ liệu thay đổi nhanh | Latency/load, dependency availability |
| Local replicated store | Đọc nhiều, chấp nhận bounded staleness | Replication lag và revoke window |
| Signed claims trong token | Attribute ổn định trong TTL token | Claim stale, token audience confusion |
| Push invalidation/epoch | Revoke cần nhanh | Event mất/trễ, node partition |
| Cache có TTL/version | Thuộc tính ít thay đổi | Key thiếu context hoặc TTL quá dài |

**Không coi “local facts” là “facts luôn mới”.** Một membership replica trong orders-service có thể trễ vài giây so với IAM. Service cần biết replication lag, epoch/version và quyết định nào được phép dùng snapshot đó.

### Query resource có tenant scope

```sql
-- SAI: lookup theo ID mà không gắn tenant.
SELECT id, tenant_id, owner_id, status, version
FROM orders
WHERE id = :order_id;

-- TỐT HƠN: tenant là điều kiện ngay tại data access.
SELECT id, tenant_id, owner_id, status, version
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
```

Query thứ hai giảm nguy cơ BOLA/cross-tenant, nhưng **chưa đủ để PERMIT**: PDP vẫn phải kiểm owner/ACL/role/action, và projection phải chỉ trả fields được cấp.

## 19. Local decision cache: key, TTL và invalidation

Ví dụ một request có các input:

```text
subject=binh
action=order:read
resource=O17@North
membershipVersion=12
orderVersion=7
bundleVersion=104
revocationEpoch=12
context=mfa=false, channel=web
```

Nếu cache key chỉ là `binh` hoặc `O17`, một PERMIT cũ có thể bị dùng cho action/tenant khác. Key phải phản ánh **toàn bộ attributes policy đọc đến**, gồm cả tenant version và trusted revocation floor, hoặc service không cache decision đó.

### Pseudocode cache có giới hạn

```ts
type CachedDecision = {
  decision: Decision;
  validUntilMs: number;
  bundleDigest: string;
};

function decisionCacheKey(
  f: Facts, bundle: VerifiedBundle, runtime: TrustedPolicyRuntimeState
): string {
  const p = f.principal!;
  const m = f.membership!;
  const tenant = f.tenant!;
  const o = f.order!;
  const c = f.context!;
  return stableHash({
    subjectId: p.subjectId,
    principalType: p.principalType,
    issuer: p.issuer,
    audience: p.audience,
    scopes: [...p.scopes].sort(),
    action: c.action,
    tenantId: c.requestedTenantId,
    resourceId: c.resourceId,
    membershipVersion: m.version,
    tenantVersion: tenant.version,
    orderVersion: o.version,
    policyDigest: bundle.digest,
    revocationEpoch: bundle.manifest.revocationEpoch,
    minimumAcceptedSequence: runtime.minimumAcceptedSequence,
    minimumRevocationEpoch: runtime.minimumRevocationEpoch,
    revokedDigestsFingerprint: stableHash(runtime.revokedDigests),
  });
}

function cacheDecisionIfSafe(
  decision: Decision, facts: Facts, bundle: VerifiedBundle,
  runtime: TrustedPolicyRuntimeState
): CachedDecision | null {
  if (decision.effect !== "PERMIT") return null;
  const p = facts.principal!;
  const m = facts.membership!;
  const b = bundle.manifest;
  const now = facts.context!.nowMs;
  if (!validTime(runtime.lastControlPlaneContactMs) ||
      runtime.lastControlPlaneContactMs > now ||
      !Array.isArray(runtime.revokedDigests)) return null;
  let validUntilMs = Math.min(
    now + MAX_DECISION_CACHE_MS,
    p.tokenExpiresAtMs,
    m.expiresAtMs,
    b.expiresAtMs,
    b.issuedAtMs + POLICY_MAX_AGE_MS
  );
  if (facts.context!.action === "order:cancel") {
    // Không giữ cache PERMIT sau khi revocation snapshot đã quá cũ.
    validUntilMs = Math.min(
      validUntilMs,
      runtime.lastControlPlaneContactMs + MAX_REVOCATION_STATE_AGE_MS
    );
  }
  if (validUntilMs <= now) return null;
  return {
    decision,
    validUntilMs,
    bundleDigest: bundle.digest,
  };
}
```

Đây là ví dụ **chưa bao gồm mọi context attribute**: nếu policy phụ thuộc MFA age, risk score, approval, device, IP zone hoặc thời gian trong ngày, các giá trị đó cũng phải được đưa vào key/validity bound. Không cache decision có obligations không thể tái thực hiện đúng (ví dụ audit mỗi lần read) nếu cache hit sẽ bỏ nghĩa vụ.

### Invalidation

- Bundle mới active: key dùng digest mới; cache version cũ không còn match.
- Membership/ACL thay đổi: version tăng hoặc invalidation theo actor/tenant/resource.
- Account/session bị revoke: tăng epoch hoặc xóa cache liên quan; high-risk action kiểm online.
- Resource đổi owner/status: resource version thay đổi.
- Approval hết hạn/revoke: approval version/status và expiry phải được bind.
- Node mất kết nối control plane: không kéo dài cache vượt freshness window đã quy định.

**Cache invalidation không chỉ là tối ưu hiệu năng.** Với authorization, cache stale là một phần của ranh giới bảo mật.

## 20. PEP ghi dữ liệu: local PERMIT vẫn cần transaction guard

PDP đánh giá tại T1; order có thể đổi owner/status hoặc membership có thể bị revoke trước T2. Với write action, **decision snapshot không tự bảo đảm commit hợp lệ**.

```ts
// PSEUDOCODE: transaction API phải enforce CAS + reauthorization.
async function updateOrderHandler(request) {
  const principal = await verifyAccessTokenForOrdersApi(
    request.headers.authorization
  );
  if (!principal) return http(401);
  const path = parseTenantOrderPathStrict(request.params);
  const body = parseOrderPatchStrict(request.body);
  const ifMatch = parseIfMatchVersion(request.headers["if-match"]);
  if (!path.ok || !body.ok || !ifMatch.ok) return http(422);
  const { tenantId, orderId } = path.value;
  const bundle = activeBundle;
  if (!bundle) return http(503);

  let membership: Membership | null;
  let tenant: Tenant | null;
  let order: OrderResource | null;
  try {
    [membership, tenant, order] = await Promise.all([
      membershipStore.get({ subjectId: principal.subjectId, tenantId }),
      tenantStore.getById(tenantId),
      orderStore.findFirst({ where: { id: orderId, tenantId } }),
    ]);
  } catch {
    return http(503);
  }
  if (!order) return http(404);
  if (ifMatch.value !== order.version) return http(409);

  let decision: Decision;
  try {
    const runtimeState = await trustedPolicyState.current();
    if (!runtimeState) return http(503);
    decision = evaluateLocalPolicy(bundle, {
      principal, membership, tenant, order,
      context: {
        action: "order:update",
        requestedTenantId: tenantId,
        resourceId: orderId,
        nowMs: trustedServerNowMs(),
        expectedAudience: "orders-api",
      },
    }, runtimeState);
  } catch {
    return http(503);
  }
  if (decision.effect !== "PERMIT") {
    return decision.effect === "INDETERMINATE"
      ? http(503) : http(403);
  }

  try {
    const saved = await updateOrderTransactionally({
      verifiedActorId: principal.subjectId,
      tenantId, orderId,
      expectedOrderVersion: order.version,
      expectedMembershipVersion: membership!.version,
      expectedPolicyDigest: bundle.digest,
      authorizedPatch: body.value,
      requiredObligations: decision.obligations,
      action: "order:update",
      reauthorizeAtCommit: true,
      allowedFields: ["shippingNote"],
    });
    return http(200, serializeSafeOrderReceipt(saved));
  } catch (error) {
    return safeOrderWriteError(error);
  }
}
```

**`updateOrderTransactionally` là hợp đồng cần implement**: tại commit, kiểm tenant/object/version, field allowlist, membership/ACL/role và policy/revocation epoch theo consistency contract; nếu không còn hợp lệ thì rollback. Nếu policy bundle thay đổi giữa evaluation và commit, có thể yêu cầu bundle digest/epoch vẫn được chấp nhận, hoặc đánh giá lại bằng version hiện hành. Không được âm thầm commit bằng một policy đã bị emergency revoke.

### SQL minh họa

```sql
UPDATE orders
SET shipping_note = :validated_shipping_note,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'draft'
  AND version = :expected_order_version
RETURNING id, tenant_id, version;
```

SQL minh họa scope và CAS, không tự kiểm JWT, membership hay ACL. Nếu update trả **0 dòng**, không trả success và không phát event giả.

## 21. Service-to-service authorization và delegation

Local PDP phải phân biệt **user principal**, **client/workload principal** và **delegated actor chain**:

| Request | Subject thực tế | Kiểm tra cần có |
| --- | --- | --- |
| Browser → orders-service | User Bình | Token audience, scope, membership, order ACL |
| orders-service → inventory-service bằng service token | orders-service workload | Workload permission + mục đích call/resource |
| orders-service gọi thay Bình | Bình (delegated) + workload orders-service | OBO/token exchange hoặc trusted delegation context có giới hạn |
| Scheduler → worker | Scheduled workload/job grant | Job scope, tenant, action, TTL và source record |

**mTLS xác thực workload, không tự cấp quyền user.** Service A có quyền gọi Service B không có nghĩa mọi request do A chuyển tiếp đều có thể dùng quyền của A để vượt ACL người dùng.

### Token exchange / on-behalf-of

Nếu downstream cần danh tính user, có thể dùng token exchange/OBO theo profile được hỗ trợ:

- Token downstream có **audience đúng service đích**, scope giảm theo mục đích.
- Giữ actor gốc, client/workload gọi và chain delegation theo cách có thể xác minh.
- Không forward access token của orders-api sang inventory-api nếu audience không khớp.
- Không nhận header `X-Original-User` từ client; chỉ chấp nhận context qua kênh nội bộ xác thực/ký theo contract.
- Service downstream **tự đánh giá policy local** của mình trên resource nó sở hữu; không mù quáng tin quyết định PERMIT của upstream cho resource/action khác.

**Quyền không được tăng khi đi qua service chain.** Mỗi bước phải giữ scope, tenant, action và delegated authority trong ceiling đã được cấp.

## 22. Lựa chọn runtime: embedded, sidecar hay policy agent

| Kiểu triển khai | Mô tả | Ưu điểm | Cần lưu ý |
| --- | --- | --- | --- |
| **Embedded library** | Policy engine chạy trong process service | Latency thấp, gọi hàm trực tiếp | App quản lý bundle update, memory, isolation, runtime lifecycle |
| **Sidecar** | PDP/agent chạy cùng pod/host, trao đổi local IPC | Tách ngôn ngữ policy và app, bundle lifecycle tập trung hơn | IPC auth, sidecar restart/availability, version compatibility |
| **Node-local agent** | Một agent trên node phục vụ nhiều service | Tiết kiệm tài nguyên, distribution chung | Isolation và identity per workload, cache/key scope |
| **Remote central PDP** | Service gọi decision API qua mạng | Policy tập trung, online facts dễ hơn | Latency, availability và data exposure qua network |

Các công nghệ như **OPA/Rego**, **Cedar** hoặc policy SDK riêng có thể dùng để biểu diễn/đánh giá policy. Chọn công cụ dựa trên khả năng type/schema, testing, bundle distribution, explainability, obligations, performance, integration và năng lực vận hành. **Không có công cụ nào tự giải quyết trust của input hoặc PEP enforcement.**

### Local PDP có thực sự “local”?

Một sidecar ở cùng pod vẫn có thể gọi remote PIP/IdP cho một số facts; một embedded library có thể nạp policy từ remote control plane. Thuật ngữ local nói chủ yếu về **vị trí evaluation**, không bảo đảm mọi phụ thuộc đều local/offline.

Nếu mỗi request vẫn gọi IAM từ xa để hỏi role và gọi service policy từ xa để hỏi decision, latency/availability dependency vẫn tồn tại. Có thể local PDP nhưng facts online; hãy mô tả đúng từng dependency.

## 23. Policy ownership và tránh drift giữa microservices

Trong một tổ chức, quyền thường trải qua nhiều domain:

- IAM quản lý danh tính, tenant membership, role và lifecycle account.
- Orders domain sở hữu owner/ACL, trạng thái order, cancellation rules.
- Payments domain sở hữu refund rules, payment state và risk threshold.
- Inventory domain sở hữu warehouse scope, stock reservation và supply constraints.
- Security/control plane quản lý policy governance, signing, emergency revocation và audit standards.

**Không nên sao chép cùng một policy nghiệp vụ sang nhiều service rồi để mỗi nhóm tự sửa.** Một thay đổi “editor được refund” có thể làm orders-service và payments-service bất đồng về nghĩa của editor.

### Quyền sở hữu đề xuất

| Policy/fact | Owner có thẩm quyền | Local service sử dụng |
| --- | --- | --- |
| Actor identity / token issuer | Identity platform | Verified principal |
| Tenant membership và role | IAM/tenant service | Membership fact + version |
| Order owner, status, ACL | Orders domain | Orders local PIP/PDP |
| Refund eligibility, limits | Payments domain/finance policy | Payments local PDP |
| Stock/warehouse eligibility | Inventory domain | Inventory local PDP |
| Policy signing key/revocation floor | Security/control plane | Bundle verifier/runtime state |
| Route→action mapping | API/service owner | PEP implementation |

**Source of truth cho từng attribute phải rõ.** Nếu IAM và orders-service cùng có trường `role` nhưng một nơi stale, service phải biết trường nào có thẩm quyền cho quyết định đang xét.

### Governance để không drift

1. Định nghĩa **permission catalog** dùng tên action ổn định, có owner và semantics.
2. Mỗi service sở hữu policy resource/domain của mình, nhưng dùng chung contract cho principal, tenant, obligations và decision.
3. Thay đổi policy có review của domain owner và security khi phạm vi/rủi ro yêu cầu.
4. Bundle có schema compatibility; runtime không hiểu action/obligation mới thì không activate.
5. Dùng shared conformance fixtures để kiểm semantics chung (deny by default, tenant binding, no trust client fields).
6. Theo dõi bundle version trên tất cả replica và báo service nào drift.
7. Audit policy changes: người sửa, reviewer, ticket, old/new digest, rollout, rollback và revoke.

**Shared policy library không đồng nghĩa shared business policy.** Có thể tái sử dụng helper kiểm exact scope, tenant binding, clock và schema; không nên tạo một hàm `isAdmin` chung để tất cả service dùng thay logic domain.

## 24. Local PDP trong nhiều region và deployment

Microservices có thể chạy ở nhiều region/cluster:

```text
Control plane / policy signing
  | signed immutable bundle v104
  +--> Region A: orders replicas A1/A2
  +--> Region B: orders replicas B1/B2
  +--> Region C: disaster recovery node C1

Emergency revoke floor: sequence >= 105, epoch >= 13
```

Các vấn đề phải giải quyết:

- **Regional distribution lag:** Region B chưa nhận v105; hành động nào được tiếp tục trong lúc lag?
- **Clock skew:** Bundle expiry, token expiry và approval time phải dùng cùng semantics/đơn vị; lệch giờ có thể mở rộng quyền.
- **Split brain:** Một region nhận bundle sequence 105, region khác bị rollback snapshot về 103 sau restore.
- **Disaster recovery:** Khởi động từ backup policy cũ phải lấy minimum accepted sequence/revocation floor mới trước khi nhận traffic.
- **Tenant residency:** Facts hoặc policy có thể chứa tenant-specific data; distribution phải đúng region/data residency.
- **Canary differences:** Các region có thể dùng runtime versions khác nhau; bundle phải khai compatibility rõ.

**Monotonic security state** cần được giữ qua restart/restore. Không chỉ dựa vào memory variable `activeBundle`. Với emergency revoke, nếu region không chứng minh được floor hiện hành theo freshness contract, có thể phải ngừng action nhạy cảm hoặc rút node khỏi traffic.

## 25. Observability và audit cho local decisions

Local PDP cần giải thích được **vì sao** decision được đưa ra mà không log dữ liệu nhạy cảm không cần thiết.

| Trường audit/metric | Ví dụ | Mục đích |
| --- | --- | --- |
| `service` / `instanceId` | orders-service / pod-17 | Xác định nơi quyết định |
| `policyVersion` / `bundleDigest` | v104 / digest rút gọn | Tái hiện policy |
| `sequence` / `revocationEpoch` | 104 / 12 | Kiểm tra freshness/revoke |
| `subjectId` / `principalType` | user:binh / user | Actor |
| `clientId/workloadId` | dashboard-web | Caller |
| `tenantId` / `resourceId` | North / O17 | Scope |
| `action` | order:read | Operation |
| `decision` / `reason` | DENY / OBJECT_NOT_GRANTED | Kết quả |
| `obligationsApplied` | field projection + audit | Chứng minh PEP đã enforce |
| `factsVersion` | membership v12/order v7 | Tái hiện snapshot |
| `executionOutcome` | returned/committed/conflict | Tách decision khỏi tác động |
| `latencyMs` / `cacheHit` | 2.1ms / false | Hiệu năng |

Ví dụ structured audit:

```json
{
  "eventType": "authorization.decision",
  "service": "orders-service",
  "instanceId": "orders-pod-17",
  "subjectId": "user:binh",
  "principalType": "user",
  "tenantId": "North",
  "resourceType": "order",
  "resourceId": "O18",
  "action": "order:read",
  "decision": "DENY",
  "reason": "ACTION_OR_OBJECT_NOT_GRANTED",
  "policyVersion": "orders-authz-2026.11.28.4",
  "policySequence": 104,
  "revocationEpoch": 12,
  "membershipVersion": 12,
  "resourceVersion": 7,
  "executionOutcome": "blocked",
  "requestId": "req-18"
}
```

**Không log** raw access token, cookie, signing key, full request body, PII hoặc toàn bộ resource row. Policy reason cũng có thể tiết lộ cấu trúc permission; audit viewer cần authorization riêng.

### Metrics cần theo dõi

- Số decision PERMIT/DENY/INDETERMINATE theo service/action/policy version.
- Bundle activation success/failure, version skew giữa replicas và thời gian convergence.
- Revocation event lag, epoch mismatch và stale nodes.
- PIP latency/replication lag, cache hit/stale rate.
- Unknown action/obligation, policy compile error và compatibility rejection.
- Decision latency, evaluation errors, obligation enforcement failures.
- Tỷ lệ PEP/PDP decision khác với DB commit outcome.

**Không dùng metric label có cardinality không giới hạn** như raw user ID hoặc resource ID trong hệ thống metrics. Dùng log/audit có kiểm soát cho correlation chi tiết.

## 26. Anti-pattern trong local policy decision

| Anti-pattern | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Gọi local PDP bằng role từ body/header | Identity/role spoofing | Facts từ verified principal và PIP |
| Local bundle không verify chữ ký | Policy injection | Trusted signer, digest và service binding |
| Bundle version không có sequence | Rollback/replay policy cũ | Monotonic sequence + persistent floor |
| Node giữ bundle vô thời hạn khi control plane down | Stale permission | Expiry/freshness contract, high-risk deny |
| Candidate bundle activate trước khi compile/test | Policy lỗi gây outage hoặc allow sai | Stage, validate, smoke test, atomic swap |
| Cập nhật bundle từng file không atomic | Một decision đọc rule/schema khác version | Immutable snapshot và atomic activation |
| Rollback về bundle bị emergency revoke | Khôi phục lỗ hổng đã đóng | Revocation floor/tombstone độc lập |
| Policy local chỉ kiểm role, không object | BOLA/IDOR | Subject-action-resource-context đầy đủ |
| Cache key chỉ có subject ID | Reuse PERMIT giữa tenant/action | Bind all policy inputs và versions |
| Cache PERMIT không xét expiry | Grant hết hạn vẫn hoạt động | validUntil = min mọi time bounds |
| PIP replica lag không đo | Revoke chậm không được phát hiện | Version/epoch/lag monitoring |
| Gateway PERMIT rồi backend bỏ kiểm tra | Direct-call bypass | Service PEP, audience/internal trust |
| Service token thay quyền user | Confused deputy | OBO/delegation ceiling và local PDP downstream |
| Unknown action mặc định allow | BFLA | Deny by default |
| Bỏ qua obligation lạ | Field/row leakage | Validate obligation schema, fail closed |
| PDP lỗi được catch rồi return PERMIT | Fail open | INDETERMINATE, PEP không thực thi |
| Decision PERMIT được coi là commit thành công | Audit sai, side effect không kiểm | Tách decision/execution outcome |
| Policy giống nhau copy tay giữa services | Policy drift | Ownership, bundle governance, conformance tests |
| Local PDP gọi remote PIP không giới hạn | Latency và availability phụ thuộc | Cache/freshness/online-check contract |
| Service dùng stale floor sau restore | Bundle bị rollback | Persistent monotonic security state |
| Shadow policy mới tự áp dụng | Side effect ngoài rollout | Shadow chỉ log/compare |
| Tenant filter áp sau pagination | Leak row/count/cross-tenant | Filter tại query/PIP |
| PEP chỉ kiểm ở controller nhưng worker bypass | Async privilege escalation | PEP tại worker và điểm commit |
| Không audit policy version | Không tái hiện quyết định | Log version/digest/facts version |

## 27. Ma trận kiểm thử Local policy decision

**Fixture:** `orders-service` chỉ tin issuer `https://auth.example.test`, audience `orders-api`, policy bundle v104, sequence 104, revocation epoch 12, chưa hết freshness. Bình active, viewer@North, scope `orders.read`, reader ACL O17; Lan active, editor@North, owner O17; Minh editor@North nhưng không có ACL O17; Hòa editor@South, owner O77. O17 thuộc North, status draft, version 7. Facts và bundle hợp lệ trừ khi từng case nêu rõ. Mỗi test deny phải kiểm tra **không có data leak/side effect**.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Bình đọc O17 với token/audience/scope/membership/ACL hợp lệ | `PERMIT` projection đúng |
| 2 | Bình đọc O18 private bằng cách đổi ID | `DENY` BOLA |
| 3 | Minh editor North update O17 nhưng không owner/editor ACL | `DENY` |
| 4 | Hòa editor South đọc O17 North | `DENY` cross-tenant |
| 5 | Token thiếu hoặc chữ ký không hợp lệ | `401`, không tạo principal |
| 6 | Token audience payments-api gọi orders-service | Reject |
| 7 | Token scope orders.read thử update | `DENY` |
| 8 | Bình có read nhưng thử cancel | `DENY` |
| 9 | Action không khai báo | `DENY` by default |
| 10 | Body tự gửi `action=order:refund` vào GET | Server vẫn map `order:read` |
| 11 | Body gửi `ownerId=user:binh` để giả owner | Không tin, PDP dùng DB owner |
| 12 | Membership tenant mismatch | `DENY` |
| 13 | Membership hết hạn đúng thời điểm request | `DENY` |
| 14 | Account bị disabled sau khi token cấp | `DENY` theo PIP |
| 15 | Order ID đúng nhưng tenantId trong DB khác path | `DENY`/404 |
| 16 | Order archived/cancelled cho action không phù hợp | `DENY` |
| 17 | Bundle signature sai | Không activate |
| 18 | Bundle issuer/key không nằm trust store | Không activate |
| 19 | Bundle service binding là payments-service | Không activate ở orders-service |
| 20 | Bundle sequence thấp hơn current active | Reject rollback |
| 21 | Bundle sequence thấp hơn persistent minimum floor sau restart | Reject |
| 22 | Bundle revocation epoch thấp hơn trusted floor | Reject/INDETERMINATE |
| 23 | Digest nằm trong revoked list | Không activate/không dùng |
| 24 | Bundle hết hạn đúng `expiresAt` | `INDETERMINATE` |
| 25 | Bundle quá max freshness | `INDETERMINATE` |
| 26 | Bundle compile/schema error | Candidate không active, active bundle giữ nguyên nếu còn hợp lệ |
| 27 | Update bundle đang chạy giữa request evaluation | Request dùng một snapshot version nhất quán |
| 28 | Hai bundle push out-of-order | Sequence/floor ngăn rollback |
| 29 | Control plane mất kết nối, bundle vẫn trong freshness window, read ít rủi ro | Có thể local PERMIT theo contract |
| 30 | Control plane outage, policy stale | Không PERMIT |
| 31 | Revocation state quá stale cho order:cancel | `INDETERMINATE` |
| 32 | Emergency revoke floor tăng, node chưa cập nhật | High-risk action không được dùng policy cũ |
| 33 | Policy rollback trỏ về bundle đã revoke | Reject |
| 34 | Candidate policy có obligation runtime không hỗ trợ | Không activate |
| 35 | PDP trả projection, PEP trả raw ORM row | Không đạt, field leakage |
| 36 | PDP trả row-filter North, DB query không áp filter | Không đạt, PEP obligation failure |
| 37 | PDP trả step-up MFA nhưng PEP bỏ qua | Không đạt, obligation bypass |
| 38 | Decision cache key thiếu tenant/action | Không đạt, cross-context reuse |
| 39 | Membership version đổi sau cache PERMIT | Cache miss/invalidation hoặc revalidate |
| 40 | Token/membership/bundle hết hạn trước cache validUntil | Không dùng cached PERMIT |
| 41 | Resource version đổi giữa PDP và update | CAS/conflict, không commit stale |
| 42 | Membership bị revoke giữa PDP và update | Reauthorize/epoch guard, rollback |
| 43 | Policy bundle emergency revoke giữa PDP và commit | Commit bị chặn theo contract |
| 44 | PIP timeout | `INDETERMINATE`, không fail open |
| 45 | PDP exception | `503`/deny, không tiếp tục nghiệp vụ |
| 46 | Audit bắt buộc không ghi được | Không trả data/commit nếu policy yêu cầu audit durable |
| 47 | Gateway đã PERMIT nhưng client gọi thẳng backend | Backend tự xác minh/PEP, không tin header |
| 48 | orders-service gọi payments-service bằng token sai audience | Downstream reject |
| 49 | Workload mTLS đúng nhưng actor user không có refund permission | `DENY` business authorization |
| 50 | Worker dùng service account quyền cao thay user đã bị revoke | Không được khuếch đại quyền |
| 51 | Shadow policy v105 cho PERMIT, active v104 DENY | Không side effect; shadow chỉ log |
| 52 | Replica một region dùng version cũ ngoài allowed window | Rút traffic/deny action theo contract |
| 53 | Restore backup làm mất revocation floor | Không nhận traffic nhạy cảm trước khi đồng bộ floor |
| 54 | Metrics dùng raw subject ID làm label | Không đạt, cardinality/privacy issue |
| 55 | Audit chỉ ghi PERMIT, không ghi execution conflict | Không đạt, thiếu outcome |
| 56 | PATCH body có field cấm cùng field hợp lệ | Reject atomic, không partial write |
| 57 | Token có orders.write nhưng thiếu orders.cancel, thử cancel | `DENY` |
| 58 | Role editor nhưng membership không có permission order:update | `DENY` |
| 59 | PDP yêu cầu MFA step-up nhưng PEP không xác minh được | Không cancel; `INDETERMINATE`/challenge |
| 60 | Tenant North bị suspended nhưng membership vẫn active | `DENY` |

### Kiểm thử theo lớp

1. **Policy unit tests:** action, role, ACL, tenant, context, expiry, obligations, unknown/missing facts.
2. **Bundle security tests:** signature, trust key rotation, digest, sequence, revocation floor, expiry, schema/runtime compatibility.
3. **Distribution tests:** push/pull retry, out-of-order, duplicate, offline node, canary, atomic activation, rollback và restore.
4. **PIP contract tests:** nguồn facts, tenant binding, replication lag, version/epoch và timeout.
5. **API integration:** token verification, route-action mapping, direct backend call, tenant query, projection/row filtering.
6. **Transaction/concurrency:** membership/ACL revoke giữa PDP và commit, resource CAS, policy epoch, side effects/outbox.
7. **Service-to-service:** audience, workload identity, OBO, token exchange, actor chain và confused deputy.
8. **Cache/observability:** cache partition, expiry, invalidation, audit decision/outcome và version skew metrics.

**Pass không chỉ là decision đúng trong unit test.** Phải xác nhận PEP đã thực hiện đúng obligations, không có row/field/event/side effect trái quyền và các replica không dùng policy bị thu hồi vượt quá consistency contract.

## 28. Kết hợp nhiều policy và giải quyết xung đột

Một local decision có thể cần nhiều lớp policy:

1. **Platform baseline**: account active, tenant active, deny unknown action.
2. **Service policy**: orders-service định nghĩa action và business constraints.
3. **Tenant policy**: tenant có thể đặt điều kiện bổ sung trong giới hạn platform.
4. **Resource policy**: owner/ACL/classification của một order cụ thể.
5. **Context policy**: MFA, risk, location, time, device hoặc approval.

Nếu mỗi lớp tự trả một effect, hệ thống cần **combining algorithm** rõ ràng. Ví dụ dùng **deny-overrides**:

| Kết quả các lớp | Kết quả tổng hợp |
| --- | --- |
| Một lớp DENY, lớp khác PERMIT | DENY |
| Không có DENY, ít nhất một lớp INDETERMINATE | INDETERMINATE |
| Không có DENY/INDETERMINATE, có rule bắt buộc PERMIT và mọi obligation tương thích | PERMIT |
| Không có lớp nào cho phép | DENY (default deny) |
| Obligations xung đột hoặc không hiểu | INDETERMINATE |

**Không dùng “last rule wins” một cách ngẫu nhiên.** Thứ tự load policy, hash map iteration hoặc thứ tự bundle file không được làm đổi kết quả authorization. Nếu policy engine có combining algorithm riêng, phải cấu hình và test tường minh.

### Ví dụ

```text
Platform baseline: actor active -> PERMIT
Tenant North: order:refund disabled -> DENY
Resource R17: actor is owner -> PERMIT
Context: MFA recent -> PERMIT

Combined decision: DENY (deny-overrides)
```

Owner không thể vượt một lệnh cấm refund ở tenant. Nếu tenant policy không tải được, không thể coi nó là “không có restriction” trừ khi policy contract cho phép và freshness được xác minh.

## 29. Step-up và quyền nhạy cảm trong local PDP

Một decision có thể trả `PERMIT` kèm obligation `step-up`, nhưng PEP phải xác minh proof thực sự:

1. Route/action được xác định trước; client không tự yêu cầu `skipMfa`.
2. PDP đánh giá role/object và trả obligation `step-up:mfa` nếu action yêu cầu.
3. PEP kiểm session/IdP proof có đúng subject, thời gian và phương thức theo policy.
4. Nếu thiếu proof, trả challenge hoặc yêu cầu xác thực tăng cường; chưa thực hiện side effect.
5. Sau khi step-up, tạo context mới hoặc re-evaluate policy; không chỉ set `mfa=true` trong memory.
6. Step-up proof có TTL ngắn và audience/action binding nếu profile hỗ trợ.

**Ví dụ:** `order:cancel` có thể yêu cầu MFA mới hơn 5 phút. Nếu policy engine trả obligation nhưng handler bỏ qua, PEP đã không thực thi policy. Nếu MFA provider lỗi, kết quả là **INDETERMINATE**, không tự cho phép.

### Local decision không đồng nghĩa offline được mọi thứ

Local PDP có thể đánh giá role/ACL đã replicate. Nhưng MFA step-up, payment risk, sanctions, fraud state hoặc emergency revoke có thể cần nguồn online. Thiết kế nên phân loại action:

- **Offline-evaluable**: policy và facts có freshness đủ dùng trong bounded window.
- **Online-required**: phải hỏi authoritative source hoặc epoch trước commit.
- **Unavailable means deny**: dependency cần thiết không hoạt động thì không có PERMIT.

## 30. Bài tập tình huống

Một hệ thống có orders-service và payments-service. Control plane phát bundle đã ký v104. Orders replicas A/B đã nhận v104; replica C đang offline và giữ v102. Bình là viewer@North, có ACL đọc O17. Lan là editor@North, owner O17. Refund chỉ được thực hiện bởi finance permission và cần MFA mới. IAM có thể revoke membership; resource owner/status thay đổi trong orders DB.

Hãy trả lời:

1. Bình gọi GET O17 qua replica A. Những facts nào cần lấy local trước khi PDP quyết định?
2. Bình đổi path sang O18 private. Vì sao scope orders.read chưa đủ?
3. Replica C bị mất kết nối control plane 30 phút, bundle v102 đã quá freshness. Nó nên xử lý read và refund thế nào?
4. Một bundle v105 được ký đúng nhưng service binding là payments-service, được gửi tới orders-service.
5. Replica restart từ backup, active bundle v103 nhưng trusted minimum sequence đã tăng lên 105.
6. PDP trả PERMIT với field projection, nhưng controller trả raw ORM entity.
7. PDP trả obligation MFA cho order:cancel, IdP timeout.
8. Membership Lan bị revoke giữa PDP PERMIT và DB commit.
9. Cache key chỉ có `user:lan` và trả PERMIT từ order O17 cho O18.
10. Orders-service gọi payments-service bằng token audience orders-api và header `X-Original-User: lan`.
11. Shadow policy v105 cho phép refund, policy active v104 từ chối.
12. Một region chưa nhận emergency revocation epoch mới nhưng vẫn xử lý refund.

**Đáp án tham khảo:**

| Câu | Kết luận | Lý do |
| --- | --- | --- |
| 1 | Verify token; load membership@North, order O17@North, active bundle/runtime floor | Facts có thẩm quyền và đúng tenant |
| 2 | DENY | BOLA; cần owner/ACL của O18 |
| 3 | INDETERMINATE cho mọi action cần bundle mới; đặc biệt refund không được PERMIT | Policy quá stale |
| 4 | Không activate | Bundle không đúng service target |
| 5 | Không nhận traffic nhạy cảm | Persistent monotonic floor ngăn rollback |
| 6 | Không đạt | PEP không enforce obligation, field leak |
| 7 | INDETERMINATE/503, không refund | Step-up không xác minh được |
| 8 | Reauthorize/CAS/epoch tại commit; rollback nếu revoke có hiệu lực | Chặn TOCTOU |
| 9 | Không đạt | Cache key thiếu action/resource/tenant/version |
| 10 | Downstream reject | Sai audience; header tự khai không phải delegation |
| 11 | Không side effect | Shadow chỉ log/compare |
| 12 | Không được xử lý refund khi revocation state stale | High-risk action cần fresh epoch/online check |

### Bài thực hành mở rộng

Thiết kế local PDP cho `payment:refund`:

- Subject có thể là user finance hoặc service workload có delegation.
- Resource gồm payment, merchant, tenant, amount, currency, status.
- Context gồm MFA, risk score, sanctions, refund window và approval.
- Bundle local định nghĩa action/limits; payment DB là source of truth về trạng thái payment.
- Một số facts như sanctions/risk cần online.

Hãy xác định policy bundle nào được đánh giá local, facts nào phải lấy online, cache nào bị cấm, obligations cần thực thi và behavior khi một dependency không khả dụng. Viết ít nhất 10 allow/deny/indeterminate tests và một test revoke xảy ra giữa PDP với commit.

## 31. Checklist triển khai local policy decision

- [ ] Xác định action/service/resource và policy owner cho từng domain.
- [ ] Phân biệt **control plane** (authoring/sign/distribution) với **data plane** (local PDP/PEP/PIP).
- [ ] Principal được xác minh; audience/service binding đúng, không tin header/body tự khai.
- [ ] Action map từ route/RPC/handler ở server, không do client chọn.
- [ ] Facts từ PIP có nguồn thẩm quyền, tenant binding, version và freshness.
- [ ] Resource query có tenant scope ngay tại data access; object/field checks được thực hiện.
- [ ] Bundle có schema, service/environment, version/sequence, issued/expiry, digest và signature.
- [ ] Trust key pin/rotation có quy trình; không lấy key từ URL không tin cậy.
- [ ] Bundle compile/test trước activation; atomic swap; compatibility check.
- [ ] Persistent minimum sequence/revocation epoch tồn tại qua restart/restore.
- [ ] Emergency revoke có acknowledgement/convergence và freshness contract.
- [ ] Cache key chứa mọi policy-relevant inputs; validUntil không vượt mọi expiry.
- [ ] Obligations được validate và PEP enforce; obligation lạ/missing dẫn tới fail closed.
- [ ] High-risk action dùng fresh revocation state/online check nếu cần.
- [ ] Write path reauthorize/CAS tại commit; side effects/outbox atomic theo contract.
- [ ] Service-to-service dùng workload identity, audience đúng và OBO/delegation ceiling.
- [ ] Unknown action, missing facts, PDP/PIP exception không tạo PERMIT.
- [ ] Audit có actor, tenant, action, resource, decision, policy version và execution outcome.
- [ ] Theo dõi bundle skew, PIP lag, revocation lag, decision latency và obligation failures.
- [ ] Test bundle rollback, stale node, cross-tenant, BOLA, cache reuse, TOCTOU và outage.
- [ ] Negative tests xác minh DB/response/event/outbox/cache, không chỉ decision result.

## 32. Ghi nhớ

**Local policy decision đưa việc đánh giá authorization đến gần microservice sở hữu tài nguyên**, giúp giảm network hop và cho service áp policy theo dữ kiện domain của mình. Nhưng local PDP chỉ an toàn khi **policy bundle được xác minh, version/freshness/revocation được quản lý, facts có nguồn gốc, action do server chọn và PEP thực thi decision cùng obligations**. Central control plane vẫn có vai trò quản trị, ký, phân phối và thu hồi policy; local evaluation không có nghĩa service được tự tạo quyền hoặc dùng dữ liệu cache vô hạn. Với mỗi request, service phải xét **subject – action – resource – context**, tenant, object/field và trạng thái hiện hành. Bundle update, cache, replica lag, service delegation và transaction tạo ra các cửa sổ stale/TOCTOU cần kiểm soát bằng sequence, epoch, version, revalidation và consistency contract. Khi không thể đưa ra quyết định tin cậy, **không PERMIT**; chỉ coi hệ thống hoàn tất khi PEP không để dữ liệu hoặc side effect trái quyền lọt qua.
