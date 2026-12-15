# Network Zone

## Learning Objectives

After this lesson, you can:

1. Explain **network zone** in **context-aware access**: an environmental attribute that can add conditions to authorization, without replacing identity, roles, or object-level permissions.
2. Distinguish corporate networks, verified access paths, partner networks, public networks, and unknown zones; avoid treating internal/VPN IPs as absolute proof of trustworthiness.
3. Identify trusted sources for deriving zones when requests traverse **load balancers, API gateways, reverse proxies, CDNs, or VPN/ZTNA**, avoiding granting access from client-declared headers.
4. Build policies combining **subject – action – resource – context**, RBAC, ABAC, ACL, and tenant; enforce at server-side **PEP/PDP** following **deny by default/fail closed**.
5. Write TypeScript examples, organize auditing, and test scenarios involving proxy chains, network changes, direct backend access, service-to-service calls, permission revocation, and cross-tenant access.

## 1. What Is a Network Zone?

In **context-aware access** control, a **network zone** is a label describing a request's **network location or connection path** under the trust model defined by the system. Examples: `corporate`, `partner`, `public`, or `unknown`.

Network zones can be used in **ABAC (Attribute-Based Access Control)** to enforce additional conditions: for the same user and resource, a sensitive operation might be permitted only over a verified corporate access path.

Example in a multi-tenant reporting system:

- Lan logs in validly and holds `report:read` in tenant North. Policy allows viewing a shared report from a public network.
- Lan wants to `report:export` a report containing sensitive data. Policy requires the access path to belong to the `corporate` zone, recent MFA, and a compliant device.
- If the zone cannot be verified at export time, the system **does not export data**, even though Lan is still logged in and holds the `report_editor` role.

**A network zone is neither a principal nor a permission.** It describes connection context and does not fully answer “who is allowed to do what on which resource?”. An IP address inside an internal range is **insufficient** to prove the caller is an authorized user, the device is clean, or the request is uncompromised.

## 2. Placing Network Zone in the Authorization Model

A complete authorization decision typically evaluates:

```text
authorize(subject, action, resource, context) -> decision

subject:  authenticated user/service principal + membership/role
action:   real operation mapped by the server from endpoint/command
resource: real report/document + tenant, owner, classification, ACL
context:  verified networkZone + MFA, timestamp, device posture...
```

| Component | Example | Common Mistake |
| --- | --- | --- |
| **Subject** | `user:lan`, role `report_editor@North` | Using self-declared `role=admin` in request |
| **Action** | `report:read` or `report:export` | Treating every `GET/POST` as having the same permissions |
| **Resource** | Report R1 in North, label `confidential`, specific ACL | Checking ID only, skipping tenant/ACL |
| **Context / network zone** | `corporate` from trusted ingress, still fresh | Trusting client-sent `X-Network-Zone: corporate` |
| **Decision** | `PERMIT`, `DENY`, or evaluation error | Granting access when a mandatory zone is missing |

**An illustrative policy:**

```text
report:read:
  active actor AND North membership AND valid ACL/role
  AND report belongs to North AND report is active
  (network zone is NOT required in this policy)

report:export:
  all valid read conditions
  AND actor has editor role with export permission
  AND report belongs to an exportable classification
  AND recent MFA from trusted session/IdP
  AND valid device posture
  AND verified, fresh networkZone == corporate
```

Thus, **a missing zone does not necessarily cause every operation to be denied**: for `report:read`, the example policy does not depend on zone. For `report:export`, however, zone is a **mandatory attribute**; without trusted data, **PERMIT must not be issued**.

## 3. Types of Network Zones and Trust Levels

There is no universal classification table applicable verbatim to all organizations. Define zones according to your own system's **access paths, control points, and evidence sources**.

| Illustrative Zone | Organizationally Verified Source/Path | Policy Meaning |
| --- | --- | --- |
| `corporate` | Connection passing through a managed access gateway/ZTNA with request-binding authentication and proper signals | Can satisfy a “corporate access path” condition; **does not grant business permissions by itself** |
| `partner` | Verified access path dedicated to partners | Can allow specific operations per partner permissions |
| `public` | Request arriving over the ordinary internet | Not inherently suspicious or blocked for all actions |
| `unknown` | Zone cannot be inferred or evidence is invalid/stale/conflicting | **Cannot satisfy conditions** requiring corporate/partner |

In some systems, zones are also labeled `office`, `vpn`, `trusted-egress`, or `private-network`. Labels are useful only when paired with clear definitions and verification mechanisms.

### Are IP, VPN, and Device the Same Evidence?

**No.** These three signals answer different questions:

- **Source IP:** which network provided the source address that the receiving layer **actually observes**, which may be shared due to NAT, CDN, or proxy.
- **VPN/ZTNA:** an access path controlled by the system; requires verifying the session/tunnel and how the request is bound to that path.
- **Device posture:** whether the device meets management/attestation requirements at evaluation time, which is a separate signal.

An allowlisted IP does not prove MFA was just completed; a connected VPN does not prove the user holds the `approver` role; a managed device does not grant permission to read all tenants.

## 4. Trust Boundaries in Networks and Proxies

When a client connects through multiple hops, the IP seen by the application may be that of a reverse proxy or load balancer:

```mermaid
flowchart LR
    U[Client / Browser] --> CDN[CDN or WAF]
    CDN --> GW[Ingress / Trusted Gateway]
    GW --> APP[API / PEP]
    APP --> PDP[PDP]
    APP --> DB[Resource + role store]
    subgraph SecurityBoundary [Control boundary]
      GW
      APP
      PDP
    end
```

Headers such as `Forwarded`, `X-Forwarded-For`, and `X-Real-IP` **can be helpful for diagnostics**, yet are not inherently trustworthy because clients can supply them directly. If the ingress forwards raw internet values untouched, the application may mistake a client-declared address for a verified source address.

To use proxy-derived data in authorization decisions:

1. **Control paths:** the backend must have no public path allowing bypass of the protective ingress; authenticate connections between ingress and backend appropriately (e.g., mTLS/service identity).
2. **Configure trusted hops:** the list of trusted proxies/CDNs and the client IP extraction algorithm must match the deployment architecture. Never assume “take the first IP in the chain.”
3. **Strip/overwrite untrusted headers:** the gateway must normalize or strip client-supplied internal headers before generating authorization signals.
4. **Bind signals:** if the gateway issues zone metadata, protect provenance, session, audience, expiration, and request context so it cannot be replayed on another request.
5. **Verify scope:** a zone valid in app A or staging cannot automatically be used in app B or production.
6. **Fail safely:** if source network or ingress path cannot be verified, never fall back to a best-guess to grant access.

**Crucial point:** even a properly configured trusted proxy produces only **network evidence**, never user identity or entitlements.

## 5. Why Is “Internal IP = Trusted” a Dangerous Assumption?

Network topology does not guarantee every internal request is safe:

| Scenario | What Easily Goes Wrong | Proper Evaluation |
| --- | --- | --- |
| Office behind NAT | Many users/devices share one outbound internet IP | Still authenticate actor and check ACL/tenant |
| Compromised internal machine | Request originates from a corporate IP | Enforce least privilege, endpoint authorization, MFA/context |
| VPN split tunneling | Some traffic bypasses the corporate path | Zone must reflect the **current request**, not just “VPN is on” |
| Mobile switching Wi-Fi to 4G | Address and connection path change | Re-evaluate per session/request and as needed |
| CDN/WAF/reverse proxy | Backend sees only proxy IP | Use normalized gateway data, never backend IP as client IP |
| IPv4/IPv6 or multiple egresses | Allowlisting IPv4 only, forgetting IPv6/other routes | Inventory all address families and routing |
| Service running in a VPC | All workloads have private IPs | Authenticate workload identity and authorize by action/resource |
| Network permissions change | Stale allowlist, revoked VPN account | Refresh signals, revoke, and test deny paths |

A **Zero Trust** system generally avoids assuming a request is trustworthy merely because it originates “inside.” In this lesson, network zone is a **policy-supporting signal**, not a shortcut to bypass authentication and authorization.

## 6. Defining Policies by Action Risk Level

Do not try to force the same network rule onto every resource. Classify based on **the action and resource sensitivity**:

| Action | Scope | Illustrative Network Zone Policy | Also Required |
| --- | --- | --- | --- |
| `report:read` | Ordinary report with ACL | Corporate not mandatory | Authenticated actor, role, tenant, ACL, status |
| `report:export` | Internal file export | Verified corporate | Editor role, ACL, MFA, device status |
| `invoice:approve` | Sensitive transaction | Corporate or enterprise-approved secure path | Approver role, limits, SoD, recent MFA |
| `admin:change-policy` | Policy changes | Verified and approved admin route | PAP permission, step-up, audit, approval |
| `webhook:receive` | Partner callback | Should not assume corporate | Verify webhook signature/source and authorize event |
| `job:run` | Internal worker | Service-to-service trusted channel | Workload principal, task scope, tenant/resource, TTL |

Rules in the table are **design examples**, not mandatory standards for every product. Blocking every user on public networks can make a system unusable; conversely, allowing admin commands solely from a corporate IP is overly permissive. Choices must be documented in security requirements and tested.

### Permissions Must Intersect, Not Accumulate

A sensitive request is permitted when **all mandatory constraints** hold simultaneously:

```text
PERMIT report:export if and only if:
    valid_authenticated_subject
AND subject_active
AND assigned_role_and_permission_at_target_tenant
AND resource.tenantId == requestedTenantId
AND resource ACL/ownership grants actor access
AND resource.status == active
AND resource.classification is exportable per policy
AND recent_verified_MFA
AND verified_managed_device
AND fresh_verified_networkZone == corporate
```

**Good MFA + network zone cannot make up for a wrong role or wrong tenant.** An admin in tenant South cannot export North's report simply because they are on the corporate VPN.

## 7. Obtaining Zone Data from a Trusted Source

A data contract may include:

```json
{
  "zone": "corporate",
  "source": "trusted-ingress",
  "observedAt": "2026-11-28T10:00:00Z",
  "requestBinding": "opaque-server-request-id",
  "environment": "production",
  "verified": true
}
```

**This is purely an internal server-side representation**. Never accept the JSON above from a browser and trust it intact. The signal is valid only if:

- `source` and `verified` are set by a **server component that actually verified** the connection to the ingress; never a client-supplied boolean.
- `requestBinding` truly links to the request/connection being processed, not a client-chosen string.
- `observedAt` comes from a trusted time source and is fresh enough for the policy.
- `environment`, application audience, and tenant/identity (when needed) are confirmed within proper scope.
- There is a way to **prove provenance and prevent tampering** with metadata if it crosses a network, such as an authenticated channel or appropriate attestation.

If such trust mechanisms are not yet implemented, the safe approach is treating the zone as **`unknown`** and denying actions requiring `corporate`. Never default to `corporate` when the API gateway fails to supply sufficient metadata.

## 8. Request Lifecycle: Where Is Zone Evaluated?

```mermaid
sequenceDiagram
    actor C as Client / Lan
    participant G as Gateway / Ingress
    participant PEP as API + PEP
    participant ID as Identity Provider
    participant PIP as Membership + Context PIP
    participant DB as Report Store
    participant PDP as Policy / PDP
    C->>G: POST /tenants/North/reports/R1/export
    G->>G: Verify connection, normalize metadata
    G->>PEP: Request over authenticated channel + zone signal
    PEP->>ID: Verify user session/token
    ID-->>PEP: user:lan
    PEP->>PIP: Load role/tenant, verified MFA, device
    PIP-->>PEP: Authoritative facts
    PEP->>DB: Load R1 scoped to tenant North
    DB-->>PEP: Owner, ACL, classification, status
    PEP->>PDP: Subject, export action, R1, zone/context
    PDP-->>PEP: PERMIT or DENY + reason
    alt Final decision PERMIT
        PEP->>DB: Export R1 with tenant/version/revalidation
        PEP-->>C: Valid file/job ID
    else Non-PERMIT/error
        PEP-->>C: Deny, do not create export
    end
```

**Distinction:** Ingress supplies evidence about the **entry path**; PIP supplies permission, device, and session state; PDP computes the decision; **PEP** guarantees the actual operation cannot happen without `PERMIT`. No gateway-level network check can replace authorization on the specific resource.

If other paths exist such as GraphQL, gRPC, scheduled jobs, or message queues, corresponding enforcement points are required. Workers must not trust `zone=corporate` on a job without a trust contract; the original requester's context and the worker's execution-time context are **two different contexts**.

## 9. TypeScript: Modeling Controlled Zone Context

The next example illustrates a policy for `report:read` and `report:export` across tenants North/South. Zone `corporate` is mandatory only for export; `report:read` does not require a zone signal, yet still requires RBAC, ACL, and tenant checks.

**Security assumption:** `VerifiedNetworkSignal` can be created only by a **trusted ingress adapter** that verified the connection path, not JSON coming from a client. TypeScript defines data types; it **does not automatically prove** metadata was verified at runtime.

### 9.1. Facts Contract and Helpers

```ts
type Zone = "corporate" | "partner" | "public" | "unknown";
type Action = "report:read" | "report:export";
type Role = "viewer" | "editor";

type Subject = {
  id: string;
  active: boolean;
};

type Membership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  expiresAtMs: number;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWith: string[];
  classification: "internal" | "confidential";
  status: "active" | "archived";
  version: number;
};

type VerifiedNetworkSignal = {
  zone: Zone;
  source: "trusted-ingress";
  ingressVerified: boolean; // Must be set by a trusted adapter.
  boundRequestId: string;
  environment: "production" | "staging";
  observedAtMs: number;
};

type AccessFacts = {
  subject: Subject | null;
  membership: Membership | null;
  action: string;
  report: Report | null;
  context: {
    tenantId: string;
    requestId: string;
    environment: "production" | "staging";
    nowMs: number; // Server clock.
    verifiedMfaAtMs: number | null;
    verifiedManagedDevice: boolean; // Server/MDM verified.
    network: VerifiedNetworkSignal | null;
  };
};

type Effect = "PERMIT" | "DENY";
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "network-zone-reports-v1";
const NETWORK_MAX_AGE_MS = 30_000;
const MFA_MAX_AGE_MS = 5 * 60_000;

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isRecent(
  timestamp: number | null, nowMs: number, maxAgeMs: number
): boolean {
  return typeof timestamp === "number" &&
    Number.isSafeInteger(timestamp) &&
    timestamp >= 0 && timestamp <= nowMs &&
    nowMs - timestamp <= maxAgeMs;
}
```

### 9.2. PDP: Network Zone Is an Additional Condition

```ts
function authorizeReport(facts: AccessFacts): Decision {
  const { subject, membership, report, context, action } = facts;
  if (action !== "report:read" && action !== "report:export") {
    return decide("DENY", "UNSUPPORTED_ACTION");
  }
  if (!subject || subject.active !== true ||
      typeof subject.id !== "string" || !subject.id) {
    return decide("DENY", "INVALID_SUBJECT");
  }
  if (!context || !context.requestId ||
      !Number.isSafeInteger(context.nowMs) ||
      context.nowMs < 0 ||
      typeof context.tenantId !== "string" || !context.tenantId) {
    return decide("DENY", "INVALID_REQUEST_CONTEXT");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== subject.id ||
      membership.tenantId !== context.tenantId ||
      !Number.isSafeInteger(membership.expiresAtMs) ||
      membership.expiresAtMs <= context.nowMs ||
      (membership.role !== "viewer" && membership.role !== "editor")) {
    return decide("DENY", "NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (!report || typeof report.id !== "string" || !report.id ||
      report.tenantId !== context.tenantId ||
      report.status !== "active" ||
      !Number.isSafeInteger(report.version) || report.version < 0 ||
      typeof report.ownerId !== "string" || !report.ownerId ||
      !Array.isArray(report.sharedWith) ||
      !report.sharedWith.every(id => typeof id === "string" && !!id) ||
      (report.classification !== "internal" &&
       report.classification !== "confidential")) {
    return decide("DENY", "INVALID_OR_OUT_OF_SCOPE_REPORT");
  }
  const hasObjectAccess =
    report.ownerId === subject.id ||
    report.sharedWith.includes(subject.id);
  if (!hasObjectAccess) {
    return decide("DENY", "NO_REPORT_OBJECT_ACCESS");
  }

  // Example policy: read does not require corporate/managed device/MFA.
  if (action === "report:read") {
    return decide("PERMIT", "READ_ALLOWED");
  }

  // Export additionally requires editor role and full security context.
  if (membership.role !== "editor") {
    return decide("DENY", "EXPORT_REQUIRES_EDITOR");
  }
  if (context.verifiedManagedDevice !== true) {
    return decide("DENY", "MANAGED_DEVICE_REQUIRED");
  }
  if (!isRecent(
    context.verifiedMfaAtMs, context.nowMs, MFA_MAX_AGE_MS
  )) {
    return decide("DENY", "RECENT_MFA_REQUIRED");
  }
  const network = context.network;
  if (!network || network.source !== "trusted-ingress" ||
      network.ingressVerified !== true ||
      network.zone !== "corporate" ||
      network.boundRequestId !== context.requestId ||
      network.environment !== context.environment ||
      !isRecent(
        network.observedAtMs, context.nowMs, NETWORK_MAX_AGE_MS
      )) {
    return decide("DENY", "UNTRUSTED_OR_WRONG_NETWORK_ZONE");
  }
  return decide("PERMIT", "SCOPED_EXPORT_ALLOWED");
}
```

**Reading the code layer by layer:**

1. **RBAC:** only editors have export permission under the example policy.
2. **Tenant:** membership and report must belong to the normalized request's tenant.
3. **Object-level permission:** actor must be the owner or in `sharedWith`.
4. **ABAC/context:** file export requires a managed device, recent MFA, and a verified corporate zone.
5. **Deny-by-default:** invalid or missing mandatory attributes never produce `PERMIT`.

**Intentional limitations:** this function only illustrates decision logic over facts. `ingressVerified=true` and `verifiedManagedDevice=true` **are not proof if sent by a client**. The fact-construction boundary must be protected at the PEP and trusted adapters, accompanied by runtime schema validation. The function also omits detailed output classification, DLP, advanced ACLs, inherited permissions, policy combining, or complex audit obligations.

## 10. PEP: Authenticating the Caller and Fetching Network Signal from Trusted Ingress

The PEP should not read `req.headers["x-network-zone"]` and treat that value as truth. Instead, the application uses an internal adapter contracted to guarantee **provenance and request binding have been verified**.

```ts
// PSEUDOCODE: helpers must be implemented on real infrastructure.
async function exportReportHandler(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);

  const parsed = parseReportPathStrict(request.params);
  if (!parsed.ok) return http(422);
  const { tenantId, reportId } = parsed.value;

  // Bind action fixed in handler; never accept action from JSON body.
  const action: Action = "report:export";
  const requestId = trustedRequestId(request);

  let membership, report, network, managedDevice, subjectActive;
  try {
    membership = await loadTenantMembership(session.subjectId, tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
    // Adapter must verify real connection/ingress;
    // never forward raw Forwarded/X-Network-Zone untouched.
    network = await trustedIngressAdapter.getBoundSignal({
      request, requestId,
      targetEnvironment: verifiedDeploymentEnvironment(),
    });
    managedDevice = await deviceTrustProvider.verifyForSession(session);
    subjectActive = await isUserActive(session.subjectId);
  } catch {
    auditAccessFailure({ requestId, actorId: session.subjectId });
    return http(503); // Missing required facts: do not export.
  }
  if (!report) return http(404);

  const facts: AccessFacts = {
    subject: {
      id: session.subjectId,
      active: subjectActive === true,
    },
    membership,
    action,
    report,
    context: {
      tenantId,
      requestId,
      environment: verifiedDeploymentEnvironment(),
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: session.verifiedMfaAtMs,
      verifiedManagedDevice: managedDevice === true,
      network,
    },
  };

  let decision: Decision;
  try {
    decision = authorizeReport(facts);
  } catch {
    auditPolicyFailure({ requestId, action, reportId });
    return http(503);
  }
  auditAuthorizationDecision({
    requestId,
    actorId: session.subjectId,
    tenantId, reportId, action, decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Execution must protect resource, tenant, permission, and
  // version at read/export time per revocation contract.
  return exportReportWithRevalidation({
    actorId: session.subjectId,
    tenantId, reportId,
    expectedVersion: report.version,
    requestId,
  });
}
```

**This is pseudocode and does not run standalone.** Functions such as `trustedIngressAdapter.getBoundSignal`, `deviceTrustProvider.verifyForSession`, `loadTenantMembership`, `isUserActive`, and `exportReportWithRevalidation` must be concretely implemented. If ingress cannot be verified, the adapter must return `null`/`unknown` or throw an error; **never return corporate by default**.

### Execution Must Also Be Protected

A `PERMIT` decision at T1 does not mean all attributes still hold at T2:

- Role or membership is revoked while the request is waiting.
- The report is moved across tenants, or its ACL, owner, status, or classification changes.
- An export job runs several minutes later, when the initial MFA/zone has lost freshness.
- The client changes networks after opening the session.

Specify clearly **the authorization validity point**, using transactions/conditional reads, versioning, revalidation, or equivalent mechanisms according to risk level. Never mechanically apply the job-initiation IP zone to a server-side worker; those are **two different network contexts**.

## 11. Non-Browser Access Paths

Network zone often makes implementers think of HTTP from browsers, yet other entry points also need control:

| Entry Path | True Identity | How Should Network Zone Be Understood? |
| --- | --- | --- |
| Browser → REST | User session/token | Per connection traversing the system-verified ingress |
| Mobile app → REST | User session/token | 4G/Wi-Fi networks can change; evaluate per request and proper conditions |
| API → gRPC | Workload/service identity, possibly with delegated actor | Service network does not grant permissions on behalf of users |
| Queue → worker | Workload identity and server job record | Original client network zone is only a historical attribute if policy permits |
| Scheduler/cron | Service principal for operational jobs | Never infer `corporate` from a private IP |
| Partner webhook | Verified webhook source | Dedicated policy by partner signature/event/scope; never borrow corporate network zone |
| Admin console | User + admin role in right tenant/environment | May require trusted access gateway, MFA, approval, and separate audit |

Example for asynchronously processed `report:export`: the API may **accept the job** only after verifying user/tenant/zone/MFA per policy; at execution time, the worker must still verify **the job was server-created, valid scope, service permissions, expiration, and revalidation contract**. Do not equate “job created while user was on corporate” with “worker has permission to export any report forever.”

## 12. Fail-Safe When Zone Cannot Be Determined

Possible errors:

| Error or Data State | Appropriate Response |
| --- | --- |
| Missing network signal but action does not need zone | Still evaluate other conditions; do not block all actions by default |
| Missing zone and action mandates corporate | Do not issue `PERMIT`; return safe error/denial |
| Client-submitted `corporate` signal | Ignore for permission decisions or reject schema; never treat as verified |
| Conflicting proxy header values | Never infer corporate from a favorable header; handle per ingress contract |
| Zone `unknown` or `public` | Does not satisfy corporate condition |
| Corporate signal expired TTL | Disallow sensitive action; refresh if a trusted source exists |
| PDP/PIP/ingress adapter timeout | Fail closed for actions requiring the signal; log reason |
| Network signal valid but actor lacks role/ACL | `DENY` regardless of zone |
| Role and ACL valid but resource belongs to another tenant | `DENY`, no cross-tenant read/export |

You may return `401` when authentication is missing, `403` when lacking permission, `404` when avoiding disclosing resource existence, and `503` when an authorization component fails; status choice also depends on the API contract. **HTTP status codes do not replace blocking side effects.**

A system can let the user complete MFA or reconnect over a valid path and then **re-evaluate**. Never perform a sensitive operation first and “require MFA or check network later.”

## 13. Auditing and Monitoring Network-Aware Authorization

Record enough to investigate why an action was allowed or blocked:

| Field | Example | Purpose |
| --- | --- | --- |
| `timestamp`, `requestId` | Server timestamp and correlation ID | Link ingress, API, PDP, DB |
| `principalId`, `principalType` | `user:lan`, `user` | Authenticated subject |
| `tenantId`, `action`, `resourceId` | `North`, `report:export`, `R1` | Business boundary |
| `networkZone`, `signalSource` | `corporate`, `trusted-ingress` | Zone evaluated by policy |
| `signalVerified`, `freshnessOutcome` | `true`, `fresh` | Evidence quality |
| `deviceTrust`, `mfaFreshness` | `verified`, `recent` | Additional conditions |
| `decision`, `reason`, `policyVersion` | `DENY`, `UNTRUSTED_OR_WRONG_NETWORK_ZONE`, `v1` | Decision explanation |
| `executionOutcome` | `blocked`, `committed`, `failed` | Avoid confusing PERMIT with successful execution |

Never log raw access tokens, session cookies, VPN credentials, full proxy headers, or report contents. For personal IPs, store them only when necessary under security/privacy policies, restricting readers and retention periods.

**Metrics worth tracking:** volume of `unknown` zone requests, ingress verification errors, `DENY` due to wrong zone, MFA/device posture failures, zone classification discrepancies across edges, PIP/PDP timeout rates, and anomalous sensitive requests across entry points.

## 14. Common Design Mistakes

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| `if (clientIp.startsWith("10.")) permit` | Private IP does not prove user/permission; inaccurate parsing | Policy uses verified zone source and still checks subject/action/resource |
| Trusting client-sent `X-Forwarded-For` | Can spoof a corporate IP | Trusted proxy chain, header overwrite, and ingress protection |
| Using IP allowlists while ignoring IPv6 and other egresses | Policy does not reflect actual paths | Inventory all routes and address families; test at ingress |
| Having VPN bypasses ACL/tenant | Object and organizational privilege escalation | RBAC/ABAC/ACL/tenant always mandatory |
| Skipping network verification when ingress signal drops | Fail-open | `unknown`/errors must not satisfy corporate |
| Blocking actions only at the gateway | Workers/other APIs bypass policy | PEP at commands/services and read/write points |
| Using a job's old zone for every export | Stale context and confused deputy | Validate job/delegation and revalidate per contract |
| Caching `PERMIT` only by user/IP | Reuses permissions across tenants/actions/resources | Cache keys include subject, action, tenant, resource, policy/version/context |
| Replacing all errors with corporate default | Opens permissions when source fails | Fail closed, log reason, and alert |
| Using zone to infer MFA or device trust | Conflates three independent proofs | Verify each signal individually and combine explicitly |
| “Admin on corporate network” gets all permissions | Privilege escalation | Admin policy scoped by tenant/action, with SoD and audit |

**An architectural test:** If an attacker can call **the backend directly** bypassing the gateway, or can send a header stating `zone=corporate`, will the PEP still block the export? If the answer is “no,” the trust boundary is not yet adequately protected.

## 15. Network Zone Testing Matrix

Fixture: Lan is authenticated, active account, has `editor` role in tenant North, owns R1 in North, R1 is `active` and `confidential`. MFA was verified 2 minutes ago; managed device is verified. `report:export` requires a trusted corporate zone within 30 seconds; `report:read` does not mandate a zone.

| Case | Test Condition | Expected |
| --- | --- | --- |
| 1 | Lan exports R1, corporate zone from trusted ingress, fresh, matching request | `PERMIT` if other conditions remain valid |
| 2 | Lan reads R1 from public zone, valid RBAC/ACL/tenant | `PERMIT` per illustrative policy |
| 3 | Lan exports R1 from public zone | `DENY`, no file/job created |
| 4 | Lan exports from partner zone | `DENY` unless dedicated policy permits partner |
| 5 | Missing network signal for export | `DENY`/safe error, no export |
| 6 | Missing network signal for read | Still evaluates read per role, ACL, tenant |
| 7 | Client adds `X-Network-Zone: corporate` when ingress detects public | `DENY`, do not trust header |
| 8 | Client spoofs `X-Forwarded-For` as an internal IP | Does not make zone valid, no export |
| 9 | Request hits backend directly, bypassing trusted ingress | No valid zone; export blocked |
| 10 | Corporate network signal issued from staging used for production | `DENY` due to environment mismatch |
| 11 | Signal bound to request A reused for request B | `DENY` due to binding mismatch |
| 12 | Corporate signal older than 30 seconds | `DENY`, must re-verify |
| 13 | Signal has future timestamp | `DENY` |
| 14 | Valid corporate zone, but user only has viewer role | `DENY` for export |
| 15 | Valid corporate zone, editor role in South, R1 in North | `DENY` due to tenant mismatch |
| 16 | Valid corporate zone, North editor but no owner/ACL on R2 | `DENY` for R2 |
| 17 | Valid corporate zone, but MFA is 1 hour old | `DENY`, require MFA again |
| 18 | Valid corporate zone, but device is unverified | `DENY` |
| 19 | R1 transitions to `archived` before processing | `DENY` or unexecuted per guard |
| 20 | PIP fails to load membership or PDP times out | No valid `PERMIT`; fail closed |
| 21 | Ingress errors and returns `unknown` zone | Never infer corporate, no export |
| 22 | Client switches Wi-Fi to mobile network between two requests | Each sensitive export evaluates its own context |
| 23 | Export job runs 10 minutes after valid request | Apply delegation/expiry/revalidation contract; never borrow old zone indefinitely |
| 24 | Worker in VPC receives job with self-declared `tenant=South` in message | No automatic permission; verify workload/job/tenant/actor |
| 25 | User sends `action=report:read` to export endpoint | Handler still enforces `report:export` action and corporate condition |
| 26 | `PERMIT` issued, yet ACL or report classification changes before read | Execution-time guard protects permissions per contract |

**Layered testing:**

1. **PDP unit tests:** check zone, freshness, request binding, environment, MFA, device, role, ACL, and tenant; any invalid/missing mandatory fact yields no `PERMIT` for export.
2. **Ingress–PEP contract tests:** send forged/duplicate/conflicting headers, direct-to-backend calls, proxy hop chains, IPv4/IPv6, and invalid metadata. Verify there is no way to self-declare corporate.
3. **API/DB integration tests:** invoke read/export in each zone; verify beyond HTTP status that **no file/job is created and no unauthorized data leaks** when denied.
4. **Failure injection:** ingress adapter/PIP/PDP timeouts, stale evidence, connectivity errors, and mid-request network changes; all fail-safe branches must hold.
5. **Authorization regression:** revoked roles, moved tenants, changed owners/ACLs, expired tokens, and jobs canceled mid-flight.
6. **Alternate entry paths:** REST, GraphQL, gRPC, workers, crons, and batch exports must all preserve scope and enforcement.

## 16. Practice Exercise

A multi-tenant data management system has the policy:

- `document:read` requires viewer/editor role in the right tenant, owner or proper ACL, and active document.
- `document:export` requires read permission, editor role, **verified** corporate zone, MFA within 10 minutes, and a managed device.
- `document:delete` requires a dedicated admin permission, SoD checks, and object-level policy; corporate zone **does not replace** admin permission.

Evaluate the scenarios:

1. An is an editor in North, owns D1, fresh MFA, managed device; accesses over a public network to read D1.
2. The same An wants to export D1 from the public network.
3. An turns on VPN, yet the actual export request traverses a split-tunnel and is not verified as corporate by ingress.
4. Binh is a South tenant admin, accessing from corporate, wanting to delete D1 in North.
5. A client sends header `X-Network-Zone: corporate` while ingress normalizes it to `public`.
6. After `PERMIT` to export D1, An's editor permission is revoked before the worker starts processing.
7. The gateway loses the zone signal, yet An's `document:read` request has valid role/ACL. Must all requests be denied?

**Reference answers:**

| Question | Correct Behavior | Why |
| --- | --- | --- |
| 1 | Can `PERMIT` read | Read policy does not require corporate |
| 2 | `DENY` export | Missing corporate zone |
| 3 | `DENY` export when true path cannot be verified | “VPN is enabled” is not proof the request belongs to the zone |
| 4 | `DENY` delete | South admin role and good network do not grant rights in North |
| 5 | Do not trust client header; `DENY` export | Only trusted ingress determines zone |
| 6 | Do not execute if permission was revoked per runtime validity contract | Permission at T1 does not live forever |
| 7 | **Not necessarily**; still evaluate read against the action's mandatory conditions | Context unused by the read policy need not make the entire API unavailable |

## 17. Key Takeaways

**A network zone is a context signal used to tighten authorization, not an identity or a permission.** To enforce a “corporate-only” policy, the system must verify **connection path, trusted proxies/ingress, metadata provenance, timestamp, and request scope**; never trust private IPs, generic VPN status, or client-declared headers. The PDP combines zone with **subject – action – resource – context**, RBAC, ABAC, object permissions, tenant, MFA, and device trust; the server-side PEP executes only with a **final `PERMIT`** while conditions remain valid. Missing mandatory zones, stale/conflicting signals, or infrastructure failures must **fail closed**, be audited, and be tested across both direct paths and background jobs.
