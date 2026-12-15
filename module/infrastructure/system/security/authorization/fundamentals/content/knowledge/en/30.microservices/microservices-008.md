# Local policy decision

## Learning objectives

After this lesson, learners can:

1. Explain **local policy decision** in microservices and distinguish a **local PDP** from a centralized PDP, PEP, PIP, and PAP.
2. Design authorization decisions close to services using **verified policy bundles** alongside authoritative facts, rather than calling a remote authorization server on every operation.
3. Accurately identify **subject – action – resource – context**, combining RBAC, ABAC, ACL/ownership, tenant, and field-level authorization.
4. Distribute, sign, version, roll out, roll back, and revoke policy bundles without allowing services to run unverified or excessively stale policies.
5. Design caching, freshness, revocation epochs, decision obligations, fail-closed handling, and transaction guards aligned with risk levels.
6. Practice TypeScript PDP/PEPs, architecture diagrams, auditing, and test matrices to detect policy drift, TOCTOU, cross-tenant leaks, and privilege escalation.

## 1. What is a local policy decision?

In microservices, a **local policy decision** occurs when a service evaluates an authorization request **directly inside the service or in a component running alongside it**, based on policies distributed there and trusted attributes (facts) retrieved by the service.

For example, an e-commerce system has:

```text
Identity / Authorization control plane
  -> manages roles, policies, versions, approvals
  -> issues signed policy bundles

orders-service
  -> local PDP: order:read / order:cancel
  -> local PIP: order, tenant, membership facts
  -> PEP: API handler + repository guard

payments-service
  -> local PDP: payment:read / payment:refund
  -> local PIP: payment, merchant, risk facts
  -> PEP: payment API + transaction

inventory-service
  -> local PDP: stock:read / stock:reserve
  -> local PIP: SKU, warehouse, tenant facts
  -> PEP: inventory API + atomic reservation
```

When Bình calls `GET /orders/O17`, `orders-service` verifies the principal, loads order O17, tenant membership, and the active policy bundle; the **local PDP** decides whether Bình is permitted `order:read`. The decision is made without calling a central authorization service per request, provided local facts and policies meet freshness requirements.

**Local does not mean "trust whatever the service happens to keep in RAM".** A service may only evaluate policies with valid provenance and signatures alongside facts retrieved from authoritative sources. A stale role claim or an unbounded cache does not become safe merely by sitting close to the service.

## 2. Distinguishing a local PDP from a centralized PDP

| Criterion | Centralized PDP | Local PDP |
| --- | --- | --- |
| Evaluation location | Shared policy service | In-process, sidecar, or node adjacent to service |
| Latency | Incurs network hop and dependency on policy service | Typically lower, avoids a network call per decision |
| Availability | Authorization service can become a shared dependency | Service can continue evaluating during brief control-plane outages within freshness limits |
| Policy consistency | Easier to maintain a single evaluator and version | Must distribute, track, and synchronize bundles across many instances |
| Resource facts | May have to send facts over the network | Data-owning service can load facts directly |
| Revocation | Can update centrally and online | Requires epochs, invalidation, bundle refreshes, or risk-based online checks |
| Blast radius | PDP outage impacts many services | Bundle/fact issues can affect one service or instance group |
| Governance | Easier to govern shared rules | Needs policy ownership management and drift prevention across services |

The two models are not mutually exclusive. A system can use a **central control plane** to author, test, sign, and distribute policies, while the **data plane** consists of many local PDPs evaluating requests. Certain high-risk actions may still require online state checks or a centralized decision service.

**There is no universal answer that "local is always faster and safer".** A local PDP fits when services can obtain trusted facts, policies can be packaged and distributed, and the organization accepts an explicit consistency contract. If decisions depend on rapidly changing global state that a service has no way of knowing, merely copying policies locally does not solve the problem.

## 3. Control plane and data plane architecture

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

| Component | Responsibility |
| --- | --- |
| **PAP (Policy Administration Point)** | Authors, reviews, approves, and manages policy lifecycles |
| **Bundle builder/signer** | Packages policy, schema, version, metadata; signs to authenticate origin and integrity |
| **Distribution agent** | Delivers bundles to the right service/environment/region and tracks rollout status |
| **Local PDP** | Evaluates policies over trusted facts and returns decisions/obligations |
| **PEP** | Enforces decisions: blocks, permits, or applies obligations |
| **PIP** | Retrieves subject/resource/environment attributes from authoritative sources |
| **Audit/telemetry** | Records policy version, decision, reason, and execution outcome |

**A policy bundle is not a user token.** The bundle describes the rules a service applies; the token/identity context describes the authenticated principal. Both must be verified via separate mechanisms.

## 4. A request through a local PEP/PDP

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

A local decision must still follow this sequence:

1. **Authenticate** the principal from token/session or trusted service identity.
2. **Map the operation** from route/RPC/handler to a server-selected action.
3. **Load facts** from service/database/PIP with tenant and object scoping.
4. **Evaluate policy** using a verified bundle still within its freshness window.
5. **Enforce decision** at the PEP, applying obligations if present.
6. **Verify at use/commit time** if permission state or resource state can change between PDP and DB.

A gateway that has verified a token provides only part of the identity information. The backend must not trust `X-User-Id` or `X-Roles` headers if callers can reach the service directly and spoof headers. Authenticate the gateway-to-service channel, strip/overwrite inbound headers, and/or have the service verify the audience-matched access token itself.

## 5. Subject, action, resource, and context in a microservice

| Component | Example in orders-service | Trusted source |
| --- | --- | --- |
| **Subject** | `user:binh`, `client:fulfillment-worker` | Verified token/session or workload identity |
| **Action** | `order:read`, `order:cancel`, `order:refund` | Server-mapped route/RPC/handler |
| **Resource** | `order:O17@North` | `orders-service` DB queried with tenant scope |
| **Context** | tenant, session age, risk, request time, channel | PIP/IAM/server clock and verified request context |

Example facts:

```text
subject = user:binh
action  = order:read
resource = order:O17, tenant=North, owner=Lan,
           readers=[Binh], status=active
context = token.aud=orders-api, scope=orders.read,
          membership=viewer@North, account=active
decision = PERMIT with projection [id, status, createdAt]
```

**A tenant ID in the URL is a selector, not a grant.** `/tenants/North/orders/O17` states the caller wants to access North; the service must check membership and verify O17 genuinely belongs to North. Likewise, `resourceId` in an internal message does not prove the caller has permission on that resource.

## 6. Trusted facts vs. untrusted client data

| Fact | Valid source | Do not take from |
| --- | --- | --- |
| Actor ID | Verified token/session principal | Request body, query, arbitrary headers |
| Client/workload ID | Verified client credentials, mTLS/mesh identity per profile | Self-declared `clientId` |
| Tenant membership | IAM/PIP or authoritative membership store | `role=admin` in JSON |
| Resource owner/ACL/status | Resource-owning service DB | Client-sent owner ID |
| Action | Route/RPC/GraphQL resolver mapping | `body.action` |
| Token scope/audience | Verified access token/introspection | Unverified decoded JWT |
| Risk/device/MFA | Trusted risk/IdP/session provider | `isTrustedDevice=true` in body |
| Time/expiry | Server/DB clock per contract | Client clock |
| Policy version | Verified bundle loader | Caller header/query |

A local PDP is only as trustworthy as **the facts constructed by the PEP/PIP**. A sound policy engine cannot rescue a service that fed a spoofed `tenantId`, spoofed owner, or unverified actor as input.

## 7. Business policy examples

In our mock module, Bình is `viewer@North`, Lan is owner of R17, Minh is `editor@North` without an ACL on R17; Hòa is `editor@South` and owner of R77.

| Action | Illustrative policy | Permissions not inferred automatically |
| --- | --- | --- |
| `order:read` | Token scope + same-tenant membership + owner/reader ACL | Cannot read all orders in the tenant |
| `order:update` | Write scope + editor role + owner/editor ACL + active status | Cannot change tenant/owner/billing fields |
| `order:cancel` | Separate action, order not shipped, appropriate owner or delegated role | Not inferred from update |
| `order:refund` | Dedicated finance permission, amount/risk/context/approval | Not inferred from cancel/admin role |
| `order:list` | Tenant-scoped query and filter/row policy | Never list all rows and filter in frontend |

**Roles do not replace object permissions.** Minh has `editor@North` yet cannot edit R17 if policy requires owner/editor ACL. Hòa cannot use `editor@South` to read `R17@North`. Bình can read O17 via ACL yet cannot refund it.

These are illustrative policies for learning; real products must explicitly define roles, ACLs, actions, order statuses, and exception permissions rather than inferring from generic role names.

## 8. Local PDP: data types and decision contract

The following TypeScript snippet is **pseudocode** illustrating data boundaries. It does not replace token verification libraries, bundle signatures, or DB transactions.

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
  requestedTenantId: string;   // Parsed URL selector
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

**Critical contract:** `VerifiedPrincipal` is only constructed by a verifier that checked signature/issuer/audience/type/expiry or authenticated introspection. `PolicyBundle` is only loaded after checking signature, service/environment binding, version, and freshness. TypeScript types do not create these runtime guarantees.

## 9. Local policy bundles

A policy bundle may contain:

- **Policy rules**: actions, subject/resource/context conditions, effects, obligations.
- **Schema**: type definitions for facts and decisions, schema version.
- **Service binding**: policy dedicated to `orders-service`, specific environment, and audience.
- **Metadata**: bundle version/sequence, issued/expiry timestamps, issuer, checksum.
- **Signature**: signature of a trusted issuing system, detached from bundle content.
- **Compatibility metadata**: minimum PDP/runtime version and migration requirements.

Illustrative manifest **example** (not a mandatory standard format):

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

A manifest does not verify itself. The service must verify the detached signature using **a trusted configured public key**, the digest of all contents, service/environment binding, sequence, and lifetime. Never fetch a public key from an arbitrary URL declared inside the bundle.

In this illustrative contract, the digest is computed over **the policy files' contents**; the detached signature authenticates the canonical manifest (including the digest) and bundle metadata, excluding the signature field itself. Canonicalization rules and the exact signed byte scope must be agreed upon between signer and verifier to avoid digest/signature circularity or parsing discrepancies.

**Bundles should not contain secrets.** Policies may reference permission names, attributes, or secret references; private signing keys, database passwords, and broker credentials belong in a separate secret management system.

## 10. Loading and activating bundles safely

The bundle-loading workflow must avoid a state where "downloading the file makes the policy active":

1. Download the bundle over an authenticated channel, enforcing size and schema limits.
2. Verify signature, digest, issuer/key ID, service/environment, version/sequence, and timestamps.
3. Check runtime compatibility, policy compilation/parsing, static validation, and policy tests.
4. Load into a **candidate slot**; never replace the active bundle mid-write.
5. Run health checks and smoke decisions against test fixtures.
6. **Atomically swap** the active bundle reference; every decision uses one consistent version throughout evaluation.
7. Emit telemetry on bundle version/activation result; detect nodes that missed the new version.
8. Roll back to a previous version only if that version is still permitted by revocation/security policy; never auto-roll back to a revoked bundle.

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

  // Trust key comes from local trust store / key rotation config.
  // Never fetch public key from manifest or untrusted URL.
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
  // Floor must be durably persisted and updated from verified control plane,
  // not taken solely from the candidate bundle being inspected.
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

  // Atomic pointer swap: any request that already grabbed a bundle snapshot
  // continues using one consistent bundle during that evaluation.
  activeBundle = candidate;
  recordBundleActivation(candidate.manifest.version);
}
```

**This is pseudocode, not a cryptographic verifier implementation.** `trustedBundleVerifier` must be a vetted signing library/infrastructure; `canonicalContent` must have unambiguous canonicalization rules. Production also requires handling concurrency when multiple updates arrive together, persisting the active sequence across restarts, and key rotation.

**The trusted floor must survive restarts.** If a service restarts and forgets the highest accepted sequence/revocation epoch, an old yet previously signed bundle could be replayed. Persist the floor in protected durable storage; bootstrap should pin a minimum sequence/epoch or fetch signed revocation metadata from the control plane. The `minimumAcceptedSequence` field inside the candidate bundle does not prove it is the latest floor.

## 11. Local PDP policy evaluation

Illustrative policy:

- `order:read`: requires token with right issuer/audience/scope, active same-tenant membership; actor is owner or has reader/editor ACL. Returns restricted projection.
- `order:update`: requires write scope, editor role, and owner/editor ACL; changes only allowed fields.
- `order:cancel`: separate action; only `draft`/`active` and actor with matching owner/editor permissions. Cannot cancel `shipped` orders.
- Unknown actions, missing facts, or invalid bundles **never PERMIT**.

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

  // PDP does not fetch facts itself; it only evaluates a trusted snapshot.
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

### Reading PDP results

| Scenario | Decision |
| --- | --- |
| Bình `viewer@North`, reader ACL O17, scope `orders.read` | `PERMIT` projected read |
| Bình attempts private O18 in same North | `DENY` |
| Minh `editor@North` without owner/editor ACL on O17 | `DENY` update |
| Hòa `editor@South` reads `O17@North` | `DENY` cross-tenant |
| Valid token scope yet expired membership | `DENY` |
| Bundle expired/past freshness window | `INDETERMINATE`, PEP releases no data |
| Undeclared action | `DENY` by default |

**The PDP only decides.** It does not execute field projection, MFA step-up, auditing, or row filtering itself. The PEP must **enforce each obligation**; if a mandatory obligation cannot be enforced, never turn a PERMIT into an unrestricted response.

## 12. PEP: mapping routes, loading facts, and enforcing obligations

An order-read endpoint:

```http
GET /tenants/North/orders/O17
Authorization: Bearer <access-token-for-orders-api>
```

The PEP must:

1. Verify token/session or trusted gateway identity per service contract.
2. Select action `order:read` from the GET route; never read `action` from body.
3. Grab **one active bundle snapshot** and check freshness.
4. Load the order via `id + tenantId` query, and membership bound to actor + tenant.
5. Invoke the local PDP with verified facts.
6. If PERMIT, execute projection/audit/row filter per obligations; if unenforceable, fail closed.

```ts
// PSEUDOCODE: HTTP, DB, verifier, and audit adapters must be implemented.
async function getOrderHandler(request) {
  const principal = await verifyAccessTokenForOrdersApi(
    request.headers.authorization
  );
  if (!principal) return http(401);
  const path = parseTenantOrderPathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, orderId } = path.value;

  // Keep snapshot reference consistent throughout the evaluation.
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

**Audit ordering depends on data semantics.** For sensitive reads, if auditing must be durable before returning data, record audit intent before the response and finalize via a reliable mechanism. The pseudocode above illustrates audit error checking only; production must define when a read is considered to have occurred and how audit store outages are handled.

## 13. Policy distribution: updating bundles across multiple instances

A microservice typically runs across multiple replicas, zones, or regions. If each instance receives a bundle at a different time, **different policy versions** may coexist temporarily:

```text
orders-service replica A: policy v104
orders-service replica B: policy v104
orders-service replica C: policy v103  <- update not yet received
orders-service replica D: policy v102  <- partitioned
```

This is not always an error: rollouts can have an approved transition window. Yet the system must know **which instance runs which version**, reception timestamps, failure reasons, and clear staleness bounds. A node running an overly stale policy must not silently keep PERMITting sensitive actions.

### Push and pull models

| Mechanism | Advantages | What must be controlled |
| --- | --- | --- |
| **Push** from control plane | Fast updates, easy rollout reporting | Retries, duplicates, out-of-order, offline nodes, signatures, and atomic activation |
| **Scheduled pull/poll** | Simple, services self-recover when online | Poll intervals, thundering herd, bundle expiry, and urgent update detection |
| **Sidecar agent** | Separates distribution/verification from app process | Local IPC auth, sidecar availability, version compatibility |
| **Embedded SDK** | Fewer network hops, direct in-code PDP calls | Runtime lifecycle, policy compilation, bundle update concurrency |

A common pattern: the control plane publishes an **immutable bundle version**, a sidecar/agent downloads and verifies it, and the service reads an immutable snapshot over local IPC. Embedded SDKs can be used if the application properly manages lifecycle and verifiers.

### Controlled rollout

1. **Build** policy bundle from reviewed source; attach monotonically increasing version.
2. **Static checks**: schema, compile, dependencies, unknown actions, policy linting.
3. **Unit/contract tests**: allow/deny/obligation fixtures, compatibility with service version.
4. **Canary**: deploy to a subset of instances and compare decision distributions against the current version.
5. **Progressive rollout**: expand by service/region/tenant cohort, tracking stale nodes and error rates.
6. **Atomic activation**: each request grabs one exact version; never swap half a bundle.
7. **Convergence check**: confirm all instances updated or clearly identify isolated nodes.
8. **Rollback**: revert to a previous version only if still allowed by revocation/security policies; never roll back past an emergency revoke/tombstone.

**Shadow evaluation** can run new policies in parallel to log differences, purely for observation. Never let a shadow decision accidentally allow requests or execute side effects.

## 14. Policy version, expiry, sequence, and emergency revocation

A bundle involves at least two distinct time concepts:

- **Policy validity**: whether the bundle is permitted for use in terms of time/sequence.
- **Fact freshness**: whether membership, ACL, session, account, and resource facts are still fresh.

An unexpired bundle does not prove facts aren't stale; fresh facts do not rescue an expired or revoked bundle.

### Version and sequence

| Field | Meaning |
| --- | --- |
| `version` | Human-readable label for audit/review, e.g., `orders-authz-104` |
| `sequence` | Monotonically increasing number preventing old bundle replay |
| `issuedAt/expiresAt` | Bundle validity window |
| `digest` | Exact identifier of signed content |
| `signingKeyId` | Which key signed it, resolved from trust store |
| `revocationEpoch` | Milestone or generation for rejecting revoked bundles/grants |
| `minimumAcceptedSequence` | Minimum sequence allowed during emergency updates |

**Do not compare version strings only.** Lexicographic comparison of `"v10"` and `"v9"` gives the wrong result. Use safe numeric sequences or a defined versioning contract.

### Emergency revoke

If v104 accidentally opened `order:refund` to viewers, merely publishing v105 over 10-minute polling leaves a dangerous exposure window. A **separate revoke/tombstone channel** that can be checked quickly is needed:

- Reject bundle sequences lower than `minimumAcceptedSequence`.
- Increment the authorization epoch for the policy/service/tenant or principal/resource per appropriate scope.
- Emit invalidation events via the control plane; receiving services must verify the source.
- For high-risk actions, check epoch or policy status online before commit.
- Nodes failing to receive emergency revokes within the freshness window must switch to **INDETERMINATE/deny** for affected actions or stop serving traffic.

**A lost revoke event cannot be treated as system-wide revocation.** The control plane must track acknowledgements/convergence and provide an authoritative check path for actions requiring immediate effect.

## 15. Policy freshness and handling control plane outages

Suppose the local PDP uses bundle v104. The control plane loses connectivity for 4 minutes. Evaluation can continue if:

- The bundle has a valid signature, matches service/environment, and is unexpired.
- The bundle has not been revoked according to state known to the service.
- Facts meet appropriate freshness/epoch requirements.
- The action does not require immediate online authorization/revocation checks.

If the bundle is too stale or revocation status cannot be verified, the service must return **INDETERMINATE** and the PEP handles it per risk policy. Never artificially extend bundle expiry or fall back to `allowAll`.

| Action category | Example | Suggested outage/freshness policy |
| --- | --- | --- |
| Low-sensitivity metadata read | Viewing user's own order status | May continue within bounded stale window if facts are fresh enough |
| Personal data read | Reading address, transaction history | Shorter freshness, field projection, and audit |
| Business write | Update/cancel order | Requires sufficiently fresh bundle + membership/object state at commit |
| High-risk | Refund, change bank account, admin role | May mandate online epoch/approval check; outage → deny/503 |
| Tenant/security admin | Grant role, purge, key rotation | Never use stale local decisions to bypass control-plane workflows |

**There is no single TTL for all services.** Freshness contracts must reflect risk, policy change rate, revocation requirements, and the ability to refresh authoritative facts. If a product promises "immediate revocation", define the exact point of effect and provide corresponding technical guarantees.

### Decision states

| PDP result | Meaning | PEP handling |
| --- | --- | --- |
| `PERMIT` | Policy evaluated and allowed | Execute only when obligations are enforceable and guards still hold |
| `DENY` | Policy explicitly forbids | Do not execute, return safe error |
| `INDETERMINATE` | Unable to reach a reliable decision | Never PERMIT; retry/503 or close flow per policy |
| `NOT_APPLICABLE` | No applicable rule (if supported by engine) | Default DENY unless policy composition defines explicit rules |

**Do not blindly collapse errors into DENY if operations need visibility:** distinguish invalid credentials, policy denies, and unavailable dependencies in logs/metrics. Yet on the data-access side, none of those states ever turn into PERMIT.

## 16. Local decision caching

A fast local PDP does not mean every request should cache `PERMIT` results. Decision caching is safe only when the key includes **every input affecting the policy** and TTL/invalidation meet the freshness contract.

An overly weak key:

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

The name `GOODER` here merely means a richer key; even this key is unsafe if it omits device/MFA/approval/time/risk attributes used by the policy.

### Caching rules

- **Decision** caches differ from **facts** caches and **response** caches; each has its own TTL, scope, and invalidation.
- Never cache PERMIT past the `expiresAt` of token, membership, approval, policy bundle, or resource grant.
- Never use cache keys containing only user ID, resource ID, or route; bind tenant, action, and policy-relevant attributes.
- When role/ACL/tenant/security epoch changes, invalidate or bump key versions.
- **DENY caches** also need reasonable TTLs: a new grant may have been issued; avoid locking users out too long.
- Never serve cached responses containing PII to another actor; response caches require principal/tenant/projection partitioning or no shared cache.
- Cache hits must still satisfy audit obligations, rate limits, and side-effect obligations.

### Do not cache time-sensitive decisions as constants

Policies like `MFA age < 5 minutes`, approval expiry, or token expiry change over time even if all other versions stay constant. Compute `decisionValidUntil` as the earliest bound across all time limits, then use `min(cacheTTL, decisionValidUntil-now)`. If exact bounds are unknown, do not cache PERMIT for that action.

## 17. Decision obligations: conditional PERMIT enforcement

A PDP can return not only an effect but also **obligations**:

| Obligation | Example | What the PEP must do |
| --- | --- | --- |
| Field projection | `[id,status,createdAt]` | Query/serialize only exact fields |
| Row filter | `tenantId=North` | Apply in DB query before pagination/count |
| Step-up | MFA within 5 minutes | Verify IdP/session proof; if insufficient, demand step-up |
| Audit | `order.refund.requested` | Record audit at required durability |
| Masking | Hide last 4 account digits | Mask before response/log/export |
| Rate/amount limit | Max refund per threshold | Guard at transaction/business layer |
| Destination restriction | Export to allowed storage bucket | Server selects destination allowlist |

**The PEP must understand obligation types and fail closed when unenforceable.** Never ignore unknown obligations and still PERMIT; bundle schemas must define semantics and versions. If a service doesn't yet support a new obligation, bundle rollout must verify compatibility before activation.

### Enforcement example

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

This snippet illustrates checking mandatory obligations only; production must validate schemas, duplicate/conflicting obligations, disallow arbitrary fields, and apply tenant filters inside **data queries**, not merely filter responses after loading all rows.

## 18. Local PIP: facts close to service yet still with provenance

A local PDP does not necessarily replicate all IAM data. A **PIP** can combine:

- **Local resource facts**: order, owner, status, tenant, version from `orders-service`'s database.
- **Identity facts**: subject, issuer, audience, scopes, session expiry from token verifiers.
- **Membership facts**: roles/permissions/tenant memberships from IAM or replicated membership stores.
- **Context facts**: server time, request channel, MFA/risk/device assertions from trusted sources.
- **Service facts**: workload identity, client registration, internal job grants.

### Ways to fetch facts

| Approach | When appropriate | Risks |
| --- | --- | --- |
| Query authoritative DB per request | Sensitive actions, rapidly changing data | Latency/load, dependency availability |
| Local replicated store | Read-heavy workloads accepting bounded staleness | Replication lag and revocation windows |
| Signed claims in tokens | Attributes stable within token TTL | Stale claims, token audience confusion |
| Push invalidation/epochs | Rapid revocation needed | Lost/delayed events, partitioned nodes |
| TTL/version-bounded cache | Infrequently changing attributes | Keys missing context or overly long TTLs |

**Never equate "local facts" with "always-fresh facts".** A membership replica inside `orders-service` can lag several seconds behind IAM. Services must track replication lag, epochs/versions, and which decisions are allowed to use that snapshot.

### Tenant-scoped resource query

```sql
-- WRONG: lookup by ID without tenant binding.
SELECT id, tenant_id, owner_id, status, version
FROM orders
WHERE id = :order_id;

-- BETTER: tenant is enforced right at data access.
SELECT id, tenant_id, owner_id, status, version
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
```

The second query reduces BOLA/cross-tenant risk, **yet is not enough to PERMIT**: the PDP must still check owner/ACL/role/action, and projection must return only granted fields.

## 19. Local decision cache: keys, TTL, and invalidation

Suppose a request has inputs:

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

If the cache key is just `binh` or `O17`, an old PERMIT could apply to another action/tenant. The key must reflect **every attribute read by the policy**, including tenant version and trusted revocation floor, or the service must not cache that decision.

### Bounded cache pseudocode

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
    // Do not keep cached PERMIT after revocation snapshot becomes too stale.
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

This example **does not yet cover every context attribute**: if policy depends on MFA age, risk score, approval, device, IP zone, or time of day, those values must also go into keys/validity bounds. Never cache decisions carrying obligations that cannot be re-executed properly on cache hits (such as auditing every read).

### Invalidation

- New bundle activated: keys use new digest; old-version entries stop matching.
- Membership/ACL changed: increment version or invalidate by actor/tenant/resource.
- Account/session revoked: bump epoch or purge related cache; high-risk actions check online.
- Resource changed owner/status: resource version changes.
- Approval expired/revoked: bind approval version/status and expiry.
- Node loses control plane connectivity: never extend caches past the defined freshness window.

**Cache invalidation is not just a performance optimization.** For authorization, stale caches are part of the security boundary.

## 20. Write PEP: local PERMIT still needs transaction guards

PDP evaluates at T1; the order could change owner/status or membership could be revoked before T2. For write actions, **a decision snapshot does not automatically guarantee a valid commit**.

```ts
// PSEUDOCODE: transaction API must enforce CAS + reauthorization.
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

**`updateOrderTransactionally` is a contract to implement**: at commit time, verify tenant/object/version, field allowlist, membership/ACL/role, and policy/revocation epoch per consistency contract; if no longer valid, roll back. If the policy bundle changes between evaluation and commit, require the bundle digest/epoch to still be accepted, or re-evaluate under the current version. Never silently commit using an emergency-revoked policy.

### Illustrative SQL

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

This SQL illustrates scoping and CAS; it does not check JWT, membership, or ACLs itself. If the update returns **0 rows**, never report success or emit fake events.

## 21. Service-to-service authorization and delegation

Local PDPs must distinguish **user principals**, **client/workload principals**, and **delegated actor chains**:

| Request | Actual subject | Required checks |
| --- | --- | --- |
| Browser → orders-service | User Bình | Token audience, scope, membership, order ACL |
| orders-service → inventory-service via service token | `orders-service` workload | Workload permission + call/resource purpose |
| orders-service calling on Bình's behalf | Bình (delegated) + `orders-service` workload | OBO/token exchange or bounded trusted delegation context |
| Scheduler → worker | Scheduled workload/job grant | Job scope, tenant, action, TTL, and source record |

**mTLS authenticates the workload, not user permissions.** Service A being allowed to call Service B does not mean requests forwarded by A can use A's rights to bypass user ACLs.

### Token exchange / on-behalf-of

If downstream needs user identity, use token exchange/OBO per supported profile:

- Downstream token carries **the exact target service audience**, with purpose-reduced scope.
- Preserve original actor, calling client/workload, and delegation chain verifiably.
- Never forward an `orders-api` access token to `inventory-api` if the audience mismatches.
- Never trust `X-Original-User` headers from clients; accept context only via authenticated/signed internal channels per contract.
- Downstream service **evaluates its own local policy** on the resources it owns; never blindly trust an upstream PERMIT meant for another resource/action.

**Permissions must not escalate as calls traverse a service chain.** Every hop must keep scope, tenant, action, and delegated authority within the granted ceiling.

## 22. Runtime choices: embedded, sidecar, or policy agent

| Deployment model | Description | Advantages | Considerations |
| --- | --- | --- | --- |
| **Embedded library** | Policy engine runs inside service process | Low latency, direct function calls | App manages bundle updates, memory, isolation, runtime lifecycle |
| **Sidecar** | PDP/agent runs beside pod/host via local IPC | Decouples policy language from app, centralizes bundle lifecycle | IPC auth, sidecar restarts/availability, version compatibility |
| **Node-local agent** | One agent per node serving multiple services | Saves resources, shared distribution | Workload isolation and identity, cache/key scoping |
| **Remote central PDP** | Services call decision API over network | Centralized policies, easier online facts | Latency, availability, and network data exposure |

Technologies such as **OPA/Rego**, **Cedar**, or custom policy SDKs can express/evaluate policies. Choose based on type/schema support, testability, bundle distribution, explainability, obligations, performance, integration, and operational maturity. **No tool automatically solves input trust or PEP enforcement.**

### Is a "local PDP" truly local?

A sidecar in the same pod can still call a remote PIP/IdP for certain facts; an embedded library loads policies from a remote control plane. "Local" primarily refers to **evaluation placement**, not guaranteeing all dependencies are local/offline.

If every request still queries remote IAM for roles and remote policy services for decisions, latency/availability dependencies remain. You can have a local PDP with online facts; document every dependency accurately.

## 23. Policy ownership and preventing drift across microservices

In an organization, permissions span multiple domains:

- IAM manages identities, tenant memberships, roles, and account lifecycles.
- Orders domain owns order owner/ACL, order states, and cancellation rules.
- Payments domain owns refund rules, payment states, and risk thresholds.
- Inventory domain owns warehouse scopes, stock reservations, and supply constraints.
- Security/control plane manages policy governance, signing, emergency revocation, and audit standards.

**Never copy-paste the same business policy across multiple services and let each team edit it independently.** A change like "editors can refund" can cause `orders-service` and `payments-service` to disagree on what `editor` means.

### Recommended ownership

| Policy/fact | Authoritative owner | Consuming local service |
| --- | --- | --- |
| Actor identity / token issuer | Identity platform | Verified principal |
| Tenant membership and roles | IAM/tenant service | Membership facts + version |
| Order owner, status, ACL | Orders domain | Orders local PIP/PDP |
| Refund eligibility, limits | Payments domain/finance policy | Payments local PDP |
| Stock/warehouse eligibility | Inventory domain | Inventory local PDP |
| Policy signing keys/revocation floor | Security/control plane | Bundle verifier/runtime state |
| Route→action mapping | API/service owner | PEP implementation |

**The source of truth for each attribute must be explicit.** If both IAM and `orders-service` have a `role` field yet one is stale, the service must know which is authoritative for the decision at hand.

### Governance to prevent drift

1. Define a **permission catalog** using stable action names with clear owners and semantics.
2. Each service owns its resource/domain policies while sharing a common contract for principal, tenant, obligations, and decisions.
3. Policy changes undergo domain-owner and security review when scope/risk warrants.
4. Bundles declare schema compatibility; runtimes reject activating unrecognized actions/obligations.
5. Use shared conformance fixtures to test shared semantics (deny by default, tenant binding, distrusting client fields).
6. Track bundle versions across all replicas and alert on drifting services.
7. Audit policy changes: author, reviewer, ticket, old/new digest, rollout, rollback, and revocation.

**Shared policy libraries do not mean shared business policies.** Helper utilities for exact scopes, tenant bindings, clocks, and schemas can be reused; avoid creating a single shared `isAdmin` function used by all services in place of domain logic.

## 24. Local PDPs across multiple regions and deployments

Microservices may run across multiple regions/clusters:

```text
Control plane / policy signing
  | signed immutable bundle v104
  +--> Region A: orders replicas A1/A2
  +--> Region B: orders replicas B1/B2
  +--> Region C: disaster recovery node C1

Emergency revoke floor: sequence >= 105, epoch >= 13
```

Issues to address:

- **Regional distribution lag:** Region B has not received v105 yet; which actions may continue during lag?
- **Clock skew:** Bundle expiry, token expiry, and approval timestamps must use consistent semantics/units; clock drift can widen privileges.
- **Split brain:** One region receives bundle sequence 105, while another rolls back a snapshot to 103 after restore.
- **Disaster recovery:** Booting from an old policy backup must fetch the latest minimum accepted sequence/revocation floor before serving traffic.
- **Tenant residency:** Facts or policies may contain tenant-specific data; distribution must respect region/data residency.
- **Canary differences:** Regions may run different runtime versions; bundles must declare compatibility explicitly.

**Monotonic security state** must survive restarts/restores. Do not rely solely on an in-memory `activeBundle` variable. For emergency revokes, if a region cannot prove the current floor per freshness contract, pause sensitive actions or drain the node from traffic.

## 25. Observability and auditing for local decisions

A local PDP must explain **why** a decision was made without logging unnecessary sensitive data.

| Audit/metric field | Example | Purpose |
| --- | --- | --- |
| `service` / `instanceId` | orders-service / pod-17 | Identify where the decision occurred |
| `policyVersion` / `bundleDigest` | v104 / truncated digest | Reproduce policy |
| `sequence` / `revocationEpoch` | 104 / 12 | Verify freshness/revocation |
| `subjectId` / `principalType` | user:binh / user | Actor |
| `clientId/workloadId` | dashboard-web | Caller |
| `tenantId` / `resourceId` | North / O17 | Scope |
| `action` | order:read | Operation |
| `decision` / `reason` | DENY / OBJECT_NOT_GRANTED | Result |
| `obligationsApplied` | field projection + audit | Prove PEP enforced |
| `factsVersion` | membership v12/order v7 | Reproduce snapshot |
| `executionOutcome` | returned/committed/conflict | Separate decision from effect |
| `latencyMs` / `cacheHit` | 2.1ms / false | Performance |

Structured audit example:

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

**Do not log** raw access tokens, cookies, signing keys, full request bodies, PII, or entire resource rows. Policy reasons can also reveal permission structures; audit viewers need separate authorization.

### Metrics to monitor

- Count of PERMIT/DENY/INDETERMINATE decisions by service/action/policy version.
- Bundle activation successes/failures, version skew across replicas, and convergence time.
- Revocation event lag, epoch mismatches, and stale nodes.
- PIP latency/replication lag, cache hit/stale rates.
- Unknown actions/obligations, policy compile errors, and compatibility rejections.
- Decision latency, evaluation errors, and obligation enforcement failures.
- Rate at which PEP/PDP decisions diverge from DB commit outcomes.

**Never use unbounded-cardinality metric labels** such as raw user IDs or resource IDs in metrics systems. Use access-controlled logs/audits for detailed correlation.

## 26. Anti-patterns in local policy decisions

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Calling local PDP with role from body/header | Identity/role spoofing | Facts from verified principals and PIPs |
| Unverified local bundle signature | Policy injection | Trusted signer, digest, and service binding |
| Bundle version without sequence | Old policy rollback/replay | Monotonic sequence + persistent floor |
| Node keeps bundle indefinitely when control plane is down | Stale permissions | Expiry/freshness contract, high-risk deny |
| Candidate bundle activated before compile/test | Broken policy causes outage or bad allows | Stage, validate, smoke test, atomic swap |
| Non-atomic file-by-file bundle updates | One decision reads mismatched rules/schemas | Immutable snapshots and atomic activation |
| Rolling back to emergency-revoked bundle | Reopens patched vulnerability | Independent revocation floor/tombstone |
| Local policy checks only role, not object | BOLA/IDOR | Complete subject–action–resource–context |
| Cache key contains only subject ID | PERMIT reused across tenants/actions | Bind all policy inputs and versions |
| Caching PERMIT without expiry bounds | Expired grants keep working | `validUntil = min` of all time bounds |
| Unmeasured PIP replica lag | Slow revocations go unnoticed | Version/epoch/lag monitoring |
| Gateway PERMIT followed by unguarded backend | Direct-call bypass | Service PEP, audience/internal trust |
| Service token replaces user permission | Confused deputy | OBO/delegation ceiling and downstream local PDP |
| Unknown action defaults to allow | BFLA | Deny by default |
| Ignoring unknown obligations | Field/row leakage | Validate obligation schemas, fail closed |
| PDP error caught and returns PERMIT | Fail open | INDETERMINATE, PEP does not execute |
| Decision PERMIT treated as committed | False audits, unchecked side effects | Separate decision/execution outcomes |
| Identical policies hand-copied across services | Policy drift | Ownership, bundle governance, conformance tests |
| Local PDP makes unbounded remote PIP calls | Latency and availability coupling | Cache/freshness/online-check contracts |
| Service uses stale floor after restore | Bundle rolled back | Persistent monotonic security state |
| Shadow new policy auto-enforces | Out-of-rollout side effects | Shadow only logs/compares |
| Tenant filter applied after pagination | Leaks rows/counts/cross-tenant info | Filter at query/PIP |
| PEP checks only at controller while worker bypasses | Async privilege escalation | PEP at workers and commit points |
| Not auditing policy version | Cannot reproduce decisions | Log version/digest/facts versions |

## 27. Local policy decision test matrix

**Fixture:** `orders-service` trusts only issuer `https://auth.example.test`, audience `orders-api`, policy bundle v104, sequence 104, revocation epoch 12, within freshness. Bình active, `viewer@North`, scope `orders.read`, reader ACL O17; Lan active, `editor@North`, owner O17; Minh `editor@North` without ACL on O17; Hòa `editor@South`, owner O77. O17 belongs to North, status `draft`, version 7. Facts and bundle valid unless stated in a specific case. Every deny test must verify **zero data leaks/side effects**.

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | Bình reads O17 with valid token/audience/scope/membership/ACL | `PERMIT` exact projection |
| 2 | Bình reads private O18 by swapping ID | `DENY` BOLA |
| 3 | Minh editor North updates O17 without owner/editor ACL | `DENY` |
| 4 | Hòa editor South reads O17 North | `DENY` cross-tenant |
| 5 | Missing token or invalid signature | `401`, no principal created |
| 6 | Token with `payments-api` audience calls `orders-service` | Reject |
| 7 | Token with `orders.read` scope attempts update | `DENY` |
| 8 | Bình has read, attempts cancel | `DENY` |
| 9 | Undeclared action | `DENY` by default |
| 10 | Body self-sends `action=order:refund` to GET | Server still maps `order:read` |
| 11 | Body sends `ownerId=user:binh` to spoof owner | Distrusted, PDP uses DB owner |
| 12 | Membership tenant mismatch | `DENY` |
| 13 | Membership expired right at request time | `DENY` |
| 14 | Account disabled after token issuance | `DENY` via PIP |
| 15 | Valid Order ID yet DB `tenantId` differs from path | `DENY`/404 |
| 16 | Order `archived`/`cancelled` for incompatible action | `DENY` |
| 17 | Invalid bundle signature | Do not activate |
| 18 | Bundle issuer/key outside trust store | Do not activate |
| 19 | Bundle service binding is `payments-service` | Do not activate on `orders-service` |
| 20 | Bundle sequence lower than current active | Reject rollback |
| 21 | Bundle sequence lower than persistent minimum floor post-restart | Reject |
| 22 | Bundle revocation epoch lower than trusted floor | Reject/INDETERMINATE |
| 23 | Digest in revoked list | Do not activate/do not use |
| 24 | Bundle expired right at `expiresAt` | `INDETERMINATE` |
| 25 | Bundle past max freshness | `INDETERMINATE` |
| 26 | Bundle compile/schema error | Candidate inactive, valid active bundle preserved |
| 27 | Bundle update runs mid-request evaluation | Request uses one consistent version snapshot |
| 28 | Two bundles pushed out-of-order | Sequence/floor blocks rollback |
| 29 | Control plane disconnected, bundle still fresh, low-risk read | May local PERMIT per contract |
| 30 | Control plane outage, stale policy | No PERMIT |
| 31 | Revocation state too stale for `order:cancel` | `INDETERMINATE` |
| 32 | Emergency revoke floor raised, node not updated | High-risk action cannot use old policy |
| 33 | Policy rollback points to revoked bundle | Reject |
| 34 | Candidate policy has obligation unsupported by runtime | Do not activate |
| 35 | PDP returns projection, PEP returns raw ORM row | Fail, field leakage |
| 36 | PDP returns North row-filter, DB query omits filter | Fail, PEP obligation failure |
| 37 | PDP returns MFA step-up, PEP skips it | Fail, obligation bypass |
| 38 | Decision cache key missing tenant/action | Fail, cross-context reuse |
| 39 | Membership version changes after cached PERMIT | Cache miss/invalidation or revalidation |
| 40 | Token/membership/bundle expires before cache `validUntil` | Do not use cached PERMIT |
| 41 | Resource version changes between PDP and update | CAS/conflict, no stale commit |
| 42 | Membership revoked between PDP and update | Reauthorize/epoch guard, roll back |
| 43 | Policy bundle emergency-revoked between PDP and commit | Commit blocked per contract |
| 44 | PIP timeout | `INDETERMINATE`, never fail open |
| 45 | PDP exception | `503`/deny, do not proceed with business logic |
| 46 | Mandatory audit fails to write | Do not return data/commit if durable audit required |
| 47 | Gateway PERMITs yet client calls backend directly | Backend verifies/PEP itself, distrusts headers |
| 48 | `orders-service` calls `payments-service` with wrong-audience token | Downstream rejects |
| 49 | Valid workload mTLS yet user actor lacks refund permission | `DENY` business authorization |
| 50 | Worker uses privileged service account for revoked user | No privilege amplification |
| 51 | Shadow policy v105 returns PERMIT, active v104 DENYs | Zero side effects; shadow only logs |
| 52 | One region's replica runs old version past allowed window | Drain traffic/deny action per contract |
| 53 | Backup restore loses revocation floor | Reject sensitive traffic until floor resynced |
| 54 | Metrics use raw subject ID as label | Fail, cardinality/privacy issue |
| 55 | Audit logs only PERMIT, omitting execution conflict | Fail, missing outcome |
| 56 | PATCH body mixes forbidden and valid fields | Reject atomically, no partial write |
| 57 | Token has `orders.write` without `orders.cancel`, tries cancel | `DENY` |
| 58 | Editor role yet membership lacks `order:update` permission | `DENY` |
| 59 | PDP requires MFA step-up yet PEP cannot verify | No cancel; `INDETERMINATE`/challenge |
| 60 | Tenant North suspended while membership still active | `DENY` |

### Layered testing

1. **Policy unit tests:** actions, roles, ACLs, tenants, context, expiry, obligations, unknown/missing facts.
2. **Bundle security tests:** signatures, trust key rotation, digests, sequences, revocation floors, expiry, schema/runtime compatibility.
3. **Distribution tests:** push/pull retries, out-of-order, duplicates, offline nodes, canaries, atomic activation, rollbacks, and restores.
4. **PIP contract tests:** fact origins, tenant bindings, replication lag, versions/epochs, and timeouts.
5. **API integration:** token verification, route-action mapping, direct backend calls, tenant queries, projection/row filtering.
6. **Transaction/concurrency:** membership/ACL revocation between PDP and commit, resource CAS, policy epochs, side effects/outbox.
7. **Service-to-service:** audience, workload identity, OBO, token exchange, actor chains, and confused deputy.
8. **Cache/observability:** cache partitioning, expiry, invalidation, decision/outcome audits, and version skew metrics.

**Passing is not merely returning the right decision in unit tests.** Confirm the PEP enforced obligations, no unauthorized rows/fields/events/side effects escaped, and replicas never ran revoked policies past the consistency contract.

## 28. Combining multiple policies and resolving conflicts

A local decision may require multiple policy layers:

1. **Platform baseline**: active account, active tenant, deny unknown actions.
2. **Service policy**: `orders-service` defines actions and business constraints.
3. **Tenant policy**: tenants may add extra constraints within platform limits.
4. **Resource policy**: owner/ACL/classification of a specific order.
5. **Context policy**: MFA, risk, location, time, device, or approval.

When each layer returns an effect, the system needs an explicit **combining algorithm**. For example, using **deny-overrides**:

| Layer outcomes | Combined outcome |
| --- | --- |
| One layer DENY, another PERMIT | DENY |
| No DENY, at least one layer INDETERMINATE | INDETERMINATE |
| No DENY/INDETERMINATE, required PERMIT rule and all obligations compatible | PERMIT |
| No layer allows | DENY (default deny) |
| Conflicting or unrecognized obligations | INDETERMINATE |

**Never rely on arbitrary "last rule wins".** Policy load order, hash map iteration, or bundle file order must never alter authorization outcomes. If a policy engine has its own combining algorithm, configure and test it explicitly.

### Example

```text
Platform baseline: actor active -> PERMIT
Tenant North: order:refund disabled -> DENY
Resource R17: actor is owner -> PERMIT
Context: MFA recent -> PERMIT

Combined decision: DENY (deny-overrides)
```

An owner cannot override a tenant-level refund ban. If tenant policy fails to load, never treat it as "no restrictions" unless explicitly allowed by policy contract with verified freshness.

## 29. Step-up and sensitive permissions in a local PDP

A decision may return `PERMIT` with a `step-up` obligation, yet the PEP must verify real proof:

1. Route/action is determined upfront; clients never self-request `skipMfa`.
2. PDP evaluates role/object and emits `step-up:mfa` obligation if required by the action.
3. PEP checks session/IdP proof matching subject, timestamp, and method per policy.
4. If proof is missing, return a challenge or require elevated authn; never execute side effects yet.
5. After step-up, construct a fresh context or re-evaluate policy; never merely set `mfa=true` in memory.
6. Step-up proofs have short TTLs and audience/action bindings if supported by profile.

**Example:** `order:cancel` may require MFA fresher than 5 minutes. If the policy engine emits the obligation yet the handler ignores it, the PEP failed to enforce policy. If the MFA provider fails, the result is **INDETERMINATE**, never auto-allowed.

### Local decisions do not mean everything works offline

A local PDP can evaluate replicated roles/ACLs. Yet MFA step-up, payment risk, sanctions, fraud state, or emergency revocations may need online sources. Designs should classify actions:

- **Offline-evaluable**: policies and facts are fresh enough within a bounded window.
- **Online-required**: must query an authoritative source or epoch before commit.
- **Unavailable means deny**: if a required dependency fails, never PERMIT.

## 30. Practice case study

A system has `orders-service` and `payments-service`. The control plane issues signed bundle v104. Orders replicas A/B received v104; replica C is offline holding v102. Bình is `viewer@North`, with read ACL on O17. Lan is `editor@North`, owner of O17. Refunds require finance permissions and fresh MFA. IAM can revoke memberships; resource owner/status change in the orders DB.

Answer:

1. Bình calls `GET O17` through replica A. Which local facts must be loaded before the PDP decides?
2. Bình swaps the path to private O18. Why is the `orders.read` scope insufficient?
3. Replica C loses control plane connectivity for 30 minutes; bundle v102 is past freshness. How should it handle reads and refunds?
4. A validly signed bundle v105 bound to `payments-service` is delivered to `orders-service`.
5. A replica restarts from backup with active bundle v103, yet the trusted minimum sequence has risen to 105.
6. PDP returns PERMIT with field projection, yet the controller returns the raw ORM entity.
7. PDP returns an MFA obligation for `order:cancel`, and the IdP times out.
8. Lan's membership is revoked between PDP PERMIT and DB commit.
9. Cache key contains only `user:lan` and serves O17's PERMIT for O18.
10. `orders-service` calls `payments-service` with an `orders-api` audience token and header `X-Original-User: lan`.
11. Shadow policy v105 allows refund, while active policy v104 denies it.
12. A region has not received the new emergency revocation epoch yet continues processing refunds.

**Reference answers:**

| Question | Conclusion | Reason |
| --- | --- | --- |
| 1 | Verify token; load `membership@North`, `order O17@North`, active bundle/runtime floor | Authoritative facts in the right tenant |
| 2 | DENY | BOLA; requires owner/ACL of O18 |
| 3 | INDETERMINATE for any action needing fresh bundle; especially never PERMIT refund | Policy too stale |
| 4 | Do not activate | Bundle targets wrong service |
| 5 | Reject sensitive traffic | Persistent monotonic floor blocks rollback |
| 6 | Fail | PEP did not enforce obligation, field leak |
| 7 | INDETERMINATE/503, no refund | Step-up unverifiable |
| 8 | Reauthorize/CAS/epoch at commit; roll back if revocation applies | Prevents TOCTOU |
| 9 | Fail | Cache key lacks action/resource/tenant/version |
| 10 | Downstream rejects | Wrong audience; self-declared header is not delegation |
| 11 | Zero side effects | Shadow only logs/compares |
| 12 | Cannot process refunds while revocation state is stale | High-risk actions need fresh epoch/online checks |

### Extended practice exercise

Design a local PDP for `payment:refund`:

- Subject can be a finance user or a delegated service workload.
- Resource includes payment, merchant, tenant, amount, currency, status.
- Context includes MFA, risk score, sanctions, refund window, and approvals.
- Local bundle defines actions/limits; payment DB is the source of truth for payment state.
- Certain facts like sanctions/risk must be online.

Specify which policy bundle rules evaluate locally, which facts must be fetched online, what caching is forbidden, obligations to enforce, and behavior when a dependency is unavailable. Write at least 10 allow/deny/indeterminate tests and one test where revocation happens between PDP and commit.

## 31. Local policy decision implementation checklist

- [ ] Identify actions/services/resources and policy owners for each domain.
- [ ] Distinguish **control plane** (authoring/signing/distribution) from **data plane** (local PDP/PEP/PIP).
- [ ] Principals verified; audience/service binding accurate, distrusting self-declared headers/bodies.
- [ ] Actions mapped from routes/RPCs/handlers on the server, never client-selected.
- [ ] PIP facts have authoritative sources, tenant binding, versions, and freshness.
- [ ] Resource queries enforce tenant scope right at data access; object/field checks applied.
- [ ] Bundles carry schema, service/environment, version/sequence, issued/expiry, digest, and signature.
- [ ] Trust key pinning/rotation follows a procedure; never fetch keys from untrusted URLs.
- [ ] Bundles compile/test before activation; atomic swap; compatibility checks.
- [ ] Persistent minimum sequence/revocation epoch survives restarts/restores.
- [ ] Emergency revocations have acknowledgements/convergence and freshness contracts.
- [ ] Cache keys include all policy-relevant inputs; `validUntil` never exceeds any expiry.
- [ ] Obligations validated and enforced by PEP; unknown/missing obligations fail closed.
- [ ] High-risk actions use fresh revocation state/online checks where needed.
- [ ] Write paths reauthorize/CAS at commit; side effects/outbox atomic per contract.
- [ ] Service-to-service uses workload identity, exact audience, and OBO/delegation ceilings.
- [ ] Unknown actions, missing facts, and PDP/PIP exceptions never produce PERMIT.
- [ ] Audits include actor, tenant, action, resource, decision, policy version, and execution outcome.
- [ ] Monitor bundle skew, PIP lag, revocation lag, decision latency, and obligation failures.
- [ ] Test bundle rollbacks, stale nodes, cross-tenant, BOLA, cache reuse, TOCTOU, and outages.
- [ ] Negative tests verify DB/responses/events/outbox/cache, not just decision outputs.

## 32. Key takeaway

**Local policy decisions bring authorization evaluation close to the resource-owning microservice**, reducing network hops and letting services apply policies using their own domain facts. Yet a local PDP is safe only when **policy bundles are verified, versions/freshness/revocations are managed, facts have provenance, actions are server-selected, and the PEP enforces decisions along with obligations**. The central control plane still governs authoring, signing, distributing, and revoking policies; local evaluation never means services can invent permissions or rely on unbounded caches. For every request, the service must evaluate **subject – action – resource – context**, tenant, object/fields, and current state. Bundle updates, caches, replica lag, service delegation, and transactions create stale/TOCTOU windows that must be controlled via sequences, epochs, versions, revalidation, and consistency contracts. Whenever a reliable decision cannot be made, **never PERMIT**; consider the system complete only when the PEP lets zero unauthorized data or side effects slip through.
