# Deny on Untrusted Context

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **deny by default** must be applied when a **required context attribute** is untrusted, unverifiable, stale, or inconsistent.
2. Distinguish **client-asserted context** from information verified by an identity provider, server, database, or an authorized infrastructure component.
3. Classify policy evaluation results into **`PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`** and enforce the rule that **only a final `PERMIT` decision may proceed**.
4. Design policies combining **RBAC, ABAC, object-level permissions, and tenant scope**, preventing forged context fields from bypassing checks.
5. Write server-side verification logic, safe error handling, auditing, and tests covering missing data, header spoofing, expired evidence, cross-tenant access, and concurrent update failures.

## 1. What Does "Untrusted Context" Mean?

An authorization decision is commonly modeled as a four-tuple:

```text
authorize(subject, action, resource, context) -> decision
```

- **Subject:** the actor performing the operation, such as `user:lan` or `service:export-worker`.
- **Action:** the business operation, such as `invoice:approve`, `document:read`, or `report:export`.
- **Resource:** the specific target along with its owner, tenant, state, ACL, and related attributes.
- **Context:** additional conditions that may affect permission, such as timestamp, MFA freshness, runtime environment, device posture, network origin, active tenant scope, or job delegation details.

**Context is untrusted** when the system lacks a sound basis to rely on it for a security decision. Causes include: client-asserted data; unauthenticated issuer; missing critical attributes; expired data; or conflicting trusted sources.

For example, an invoice approval API requires recent MFA. An attacker adds `mfaVerified=true` to the JSON body. That is **not** proof of completed MFA; if the server trusts that field and allows the request, the policy looks complete on paper yet fails in practice.

**Core principle:** If an action requires a context attribute **as a prerequisite to grant permission**, and the system **cannot prove** that attribute is valid and sufficiently fresh, **permission must not be granted**. The system may deny, request step-up authentication, or return a service error as appropriate, but **must not execute the protected action**.

## 2. Context Differs From Input Parameters and Identity

Not everything appearing in an HTTP request is trustworthy context. A client can send inputs to identify what it is requesting, but that information must be verified before being used in a policy.

| Data | Can the client assert it? | Safe Usage |
| --- | --- | --- |
| `tenantId` in URL | May select target tenant | Cross-check actor membership and `resource.tenantId` from DB |
| `resourceId` in URL | May select target object | Query scoped by tenant, check owner/ACL on the **exact ID** |
| `role=admin` in body/header | Can be forged | Ignore as a basis for permission; fetch role bindings from the authorization store |
| `mfaVerified=true` sent by client | Can be forged | Trust only MFA proof from a verified, non-expired session/IdP |
| `X-Forwarded-For` | Can be set by client if ingress does not lock it down | Use only network origin info verified/normalized by a trusted ingress |
| `X-Device-Trusted` or `deviceTrusted` | Can be self-asserted | Use only verified attestation/device management results if required by policy |
| `requestTime` or client timestamp | Clock can be manipulated | Use the server clock/trusted time source, accounting for clock skew |
| `actorId` in a message queue | Producer can populate it | Bind to a server-created job record and verified delegation proof |
| `resource.status` | Can be forged in body | Load from the source-of-truth DB and re-guard at commit time |
| `session.auth_time` | Can be issued in a token | Trust only after checking issuer, audience, signature, expiry, and claim semantics |

**Key takeaway:** Ask not only "what is the value?" but also **"who issued it, through what path, how was it authenticated, is it fresh enough, and is it in the right scope?"**

An IP in an internal range is **not self-sufficient proof** of a trusted user or business permission. Furthermore, proxies can append forwarding chains; if the application accepts client-supplied header values without a trusted proxy setup, an "internal network only" rule can be bypassed.

## 3. Four Ways Context Becomes Untrusted

### 3.1. Unverified Provenance

```json
{
  "action": "invoice:approve",
  "tenantId": "A",
  "role": "approver",
  "mfaVerified": true,
  "deviceTrusted": true
}
```

These values are **merely what the client claims**. The API may read `action` and `tenantId` to identify the operation/target after verification, but it cannot treat `role`, `mfaVerified`, and `deviceTrusted` as security facts. They must be obtained from the authenticated identity, server-side policies, and trusted attestation sources.

### 3.2. Stale Context

A validly signed token can still contain permission claims or an MFA timestamp that is **no longer current**. For example, the `approver` role may have been revoked after the token was issued. Signature validity does not mean permissions have not changed. You must define membership freshness requirements, cache TTLs, and revocation contracts.

If a policy requires MFA within the **last 5 minutes**, an MFA claim from 2 hours ago is **not fresh enough**, even if it came from a reputable IdP.

### 3.3. Missing, Malformed, or Conflicting Data

For example, the PIP fails to return `approvalLimit` due to a DB error, `tenantId` on a job mismatches the resource's tenant, or `mfaVerifiedAt` has an invalid string type. Never adopt the convention "missing data = most permissive value" or let an exception become a bypass path.

### 3.4. Trusted Source, Wrong Scope

A system-issued `admin` role may be valid **in tenant A**, yet grant no permission on tenant B's invoices. A `service:export` policy may hold in `staging` but not in `production`. **Trusted provenance does not imply valid scope.**

## 4. Deny by Default and Fail Closed

**Deny by default:** A protected resource or action **is not granted permission** unless an explicit, valid allow decision exists under the policy.

**Fail closed:** When the system cannot reliably evaluate permissions due to a PIP/PDP error, missing context, timeout, or data conversion error, the operation must not be permitted automatically.

A policy system may internally represent four outcomes:

| PDP Result | Meaning | PEP Enforcement |
| --- | --- | --- |
| **`PERMIT`** | Final policy determines access is allowed based on valid facts | Execute **only when** obligations and execution preconditions are met |
| **`DENY`** | Policy determines denial | Block operation |
| **`NOT_APPLICABLE`** | The evaluated rule/policy does not apply to the request | Do not infer permission; requires a valid final decision from another policy, otherwise block |
| **`INDETERMINATE`** | Unable to determine due to missing attributes or evaluation error | Block operation and log error; do not fail open |

Do not confuse **`NOT_APPLICABLE`** (policy out of scope) with **`INDETERMINATE`** (unable to evaluate). When a rule for `invoice:approve` receives an `invoice:read` request, that rule may return `NOT_APPLICABLE`. But if the action matches and the system **fails to load mandatory MFA info**, it must not return `NOT_APPLICABLE` and let a combining algorithm ignore the constraint.

Pay attention to combining algorithms: `deny-overrides`, `permit-overrides`, or rule priorities have different semantics. Regardless of the algorithm chosen, the **valid final decision** must be computed across authoritative policies. Never take a `PERMIT` from a favorable rule while ignoring a mandatory deny rule.

### Safe Decision Flow

```mermaid
flowchart TD
    A[Client requests sensitive operation] --> B[PEP authenticates subject]
    B --> C{Valid subject?}
    C -->|No| X[401 / block]
    C -->|Yes| D[Load resource and attributes from trusted PIP]
    D --> E{Required context verified, in scope, and fresh?}
    E -->|No| Y[Deny or fail safely, audit]
    E -->|Yes| F[PDP evaluates subject-action-resource-context]
    F --> G{Final decision PERMIT?}
    G -->|No| Z[403 / 404 / appropriate error; do not execute]
    G -->|Yes| H[PEP verifies obligations and still-valid preconditions]
    H --> I{Preconditions hold at execution?}
    I -->|No| Y
    I -->|Yes| J[Execute action; audit outcome]
```

In the diagram, `401` is appropriate when valid authentication is missing; `403` when permission is lacking; `404` may be used to avoid disclosing the existence of a forbidden object. If the authorization component fails, the API may return a service error such as `503`. **The HTTP status code does not decide authorization; the PEP must block the operation first.**

## 5. Illustrative Case: Approving an Invoice With Mandatory Context

Suppose `POST /tenants/A/invoices/I17/approve` requires all of the following conditions:

1. The actor is authenticated, account active, and holds an `approver` membership in **tenant A**.
2. Invoice I17 exists in A, is `pending`, is not frozen, and was not created by the actor themselves.
3. The amount is within the actor's approval limit.
4. The request has proof of **MFA verified within the last 5 minutes**.
5. The request originates from the **corporate network zone** per a signal verified by the organization's ingress (this is an example policy choice, not a mandatory default for every system).

Condition 1 is **RBAC + tenant scope**; conditions 2 and 3 use **resource/subject attributes**, object-level permissions, and separation of duties; conditions 4–5 are **context-based ABAC**. All require sufficiently trusted data.

| Scenario | Unmet Condition | Decision |
| --- | --- | --- |
| Lan has role `approver` in A, fresh MFA, valid network, valid invoice | None | `PERMIT` |
| Lan is `admin` of B but has no approver membership in A | Mismatched role/tenant | `DENY` |
| Request body has `mfaVerified=true`, session lacks valid MFA proof | Unverifiable MFA | `DENY` |
| Valid MFA claim, but from 20 minutes ago | Exceeded policy age limit | `DENY`/require step-up authentication |
| Cannot verify source network because ingress connection failed | Mandatory context untrusted | Do not grant permission; handle error safely |
| Invoice was created by Lan herself | Violates separation of duties | `DENY` |
| Client changes URL to `/tenants/B/invoices/I17` when I17 actually belongs to A | Resource and tenant mismatch | `DENY`/possibly `404` |

**Key distinction to remember:** Requesting step-up MFA (`step-up authentication`) is **an experience outcome** when fresh proof is missing. It must **not** grant approval permission before the user completes that authentication step.

## 6. Context Data Requires Provenance, Scope, and Freshness

In practice, do not merely pass:

```text
{ mfa: true, corpNetwork: true }
```

Instead, establish a **trust contract** specifying the **provider**, **verification method**, **scope**, and **freshness**. For example:

| Signal | Recommended Source | Pre-Authorization Checks |
| --- | --- | --- |
| Actor/session | Server session or token from verified IdP | Issuer, audience, signature, exp, active principal, revocation when needed |
| Recent MFA | Authentication details from session/IdP | Proper claim semantics, bounded timestamp not in the future |
| Role in tenant | Membership/role binding from auth store | Bound to actor and target tenant, active, unexpired |
| Resource owner/tenant/status | Source-of-truth business DB | Exact resource ID and tenant; sufficiently fresh lock/status |
| Network zone | Explicitly configured trusted ingress/proxy | Connection arrives from allowed proxy; client headers stripped/normalized |
| Device posture | Verified attestation/MDM | Device matches session, freshness, and trusted issuer |
| Timestamp | Reliably operated server clock | Validity check, bounded clock skew, expiry |
| Job delegation | Job record created by an authoritative service | Actor, action, tenant, resource, deadline, state, and execution permission |

**Provenance is not just a `source="trusted"` string.** If the client can supply that string itself, it proves nothing. True evidence must originate from a **verified boundary**: a validated session, a server-side DB query, data carrying a valid signature/attestation, or an authenticated internal connection.

For `X-Forwarded-For` or `Forwarded`, the application may trust proxy chains only when configured with trusted proxies and accepting requests solely from controlled hops. In practice, configure the ingress to strip or overwrite client-supplied headers, protect the ingress-to-app connection, and define the right-to-left IP extraction algorithm across the proxy chain. If those conditions are not guaranteed, **do not use the header to grant permissions**.

## 7. TypeScript: PDP Denies Missing or Untrusted Context

The following example implements an **`invoice:approve`** policy for a specific tenant and resource. This is an **illustrative PDP function** using facts collected and verified by the server. Requiring MFA within 5 minutes and a `corporate` network zone are policy choices specific to this lesson.

Data contract:

```ts
type Role = "viewer" | "approver";
type Effect = "PERMIT" | "DENY";

type Subject = {
  id: string;
  active: boolean;
  memberships: Record<string, {
    tenantId: string;
    active: boolean;
    role: Role;
    approvalLimitMinor: number;
  } | undefined>;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved";
  frozen: boolean;
  amountMinor: number;
};

// Only the PEP or trusted infrastructure layer may assemble this structure.
type VerifiedApprovalContext = {
  activeTenantId: string;
  nowMs: number; // Server clock, never a client-supplied timestamp.
  session: {
    principalId: string;
    issuerVerified: boolean;
    mfaVerifiedAtMs: number | null;
  };
  network: {
    zone: "corporate" | "external";
    ingressVerified: boolean;
    observedAtMs: number;
  } | null;
};

type AuthzFacts = {
  subject: Subject | null;
  action: string;
  invoice: Invoice | null;
  context: VerifiedApprovalContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "invoice-approve-context-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const NETWORK_MAX_AGE_MS = 30_000;

const deny = (reason: string): Decision => ({
  effect: "DENY", reason, policyVersion: POLICY_VERSION,
});
const permit = (): Decision => ({
  effect: "PERMIT", reason: "APPROVAL_CONDITIONS_MET",
  policyVersion: POLICY_VERSION,
});

function authorizeInvoiceApproval(facts: AuthzFacts): Decision {
  const { subject, invoice, context } = facts;
  if (facts.action !== "invoice:approve") {
    return deny("UNSUPPORTED_ACTION");
  }
  if (!subject || !subject.active ||
      typeof subject.id !== "string" || !subject.id) {
    return deny("NO_VERIFIED_ACTIVE_SUBJECT");
  }
  if (!invoice || !context ||
      typeof invoice.id !== "string" || !invoice.id ||
      typeof invoice.tenantId !== "string" ||
      typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amountMinor) ||
      invoice.amountMinor < 0) {
    return deny("MISSING_OR_INVALID_POLICY_FACTS");
  }
  const tenantId = context.activeTenantId;
  if (typeof tenantId !== "string" || !tenantId ||
      invoice.tenantId !== tenantId) {
    return deny("TENANT_MISMATCH");
  }
  const membership = subject.memberships?.[tenantId];
  if (!membership || !membership.active ||
      membership.tenantId !== tenantId ||
      membership.role !== "approver" ||
      !Number.isSafeInteger(membership.approvalLimitMinor) ||
      membership.approvalLimitMinor < 0) {
    return deny("NO_VALID_APPROVER_MEMBERSHIP");
  }
  if (invoice.status !== "pending" || invoice.frozen) {
    return deny("INVOICE_NOT_APPROVABLE");
  }
  if (invoice.createdBy === subject.id) {
    return deny("SEPARATION_OF_DUTIES");
  }
  if (invoice.amountMinor > membership.approvalLimitMinor) {
    return deny("OVER_APPROVAL_LIMIT");
  }

  if (!Number.isSafeInteger(context.nowMs) || context.nowMs < 0 ||
      !context.session || context.session.issuerVerified !== true ||
      context.session.principalId !== subject.id) {
    return deny("UNTRUSTED_SESSION_CONTEXT");
  }

  const mfaAt = context.session.mfaVerifiedAtMs;
  if (!Number.isSafeInteger(mfaAt) ||
      mfaAt > context.nowMs ||
      context.nowMs - mfaAt > MFA_MAX_AGE_MS) {
    return deny("RECENT_MFA_REQUIRED");
  }

  const network = context.network;
  if (!network || network.ingressVerified !== true ||
      network.zone !== "corporate" ||
      !Number.isSafeInteger(network.observedAtMs) ||
      network.observedAtMs > context.nowMs ||
      context.nowMs - network.observedAtMs > NETWORK_MAX_AGE_MS) {
    return deny("NETWORK_CONTEXT_NOT_TRUSTED");
  }

  return permit();
}

function evaluateSafely(facts: AuthzFacts): Decision {
  try {
    return authorizeInvoiceApproval(facts);
  } catch {
    // Runtime or PIP errors never become permissions.
    return deny("POLICY_EVALUATION_ERROR");
  }
}
```

**Important note on the code pattern:** Flags `issuerVerified` and `ingressVerified` are meaningful only if they are **set by the server after actually verifying the source**; code must not turn a client-sent boolean into trusted evidence. Even with value checks in the PDP, **preventing the client from controlling the `VerifiedApprovalContext` structure** must be guaranteed by the PEP/PIP architecture.

`AuthzFacts` must pass through **schema validation** at the trust boundary; TypeScript types do not protect JSON data at runtime. For simplicity, the function returns `DENY` for both invalid context data and evaluation errors; a full system can return `INDETERMINATE` separately for PIP/PDP errors, yet the **PEP still does not execute**. Treat `PERMIT` as an allow decision **only after evaluating all mandatory policies**, including explicit denies if configured.

## 8. PEP: Construct Trusted Context, Never Copy Body/Headers Directly Into the PDP

**Illustrative** endpoint flow example:

```ts
async function approveInvoiceHandler(request) {
  // Identity provider or session middleware verifies the token/session.
  const verifiedSession = await requireVerifiedSession(request);
  if (!verifiedSession) return http(401);

  // URL only selects the target. Server queries membership and tenant-scoped invoice.
  const tenantId = request.params.tenantId;
  const invoice = await db.invoices.findFirst({
    where: { id: request.params.invoiceId, tenantId },
  });
  if (!invoice) return http(404);

  const subject = await loadVerifiedSubjectWithMembership(
    verifiedSession.principalId, tenantId
  );

  // Obtain network origin only from a verified, normalized ingress.
  // Never use request.headers["x-forwarded-for"] directly.
  const network = await getVerifiedIngressNetworkSignal(request);

  const facts = {
    subject,
    action: "invoice:approve", // Fixed business action.
    invoice,
    context: {
      activeTenantId: tenantId,
      nowMs: Date.now(),
      session: {
        principalId: verifiedSession.principalId,
        issuerVerified: true, // Only after the actual verification step above.
        mfaVerifiedAtMs: verifiedSession.mfaVerifiedAtMs,
      },
      network,
    },
  };

  const decision = evaluateSafely(facts);
  auditPolicyDecision({
    actorId: verifiedSession.principalId,
    tenantId,
    invoiceId: invoice.id,
    action: facts.action,
    decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Enforce tenant, role, MFA, creator, amount, and status constraints
  // at commit time per business/revocation requirements.
  return approveWithTransactionalAuthorizationGuards(facts);
}
```

This is **pseudocode**: `requireVerifiedSession`, `getVerifiedIngressNetworkSignal`, and the DB/audit/transaction helpers must be implemented to fit your infrastructure. If the service has no trusted ingress, `network` must be `null` or an error, never guessed as `"corporate"`. The final step needs appropriate **re-verification or transactional guards** to prevent TOCTOU when membership, invoice state, or policy changes between check and commit.

Always account for **REST APIs, GraphQL, gRPC, background jobs, and export/import** paths. If only one controller enforces the PEP while another worker invokes the approval operation directly, the policy can be bypassed.

## 9. Safe Deny Does Not Mean "Turning Every Missing Field Into the Same Error"

**Not granting permission** is the security invariant; **root causes** must still be classified to operate and support users effectively:

| Cause | Security Behavior | Possible Response/Remediation |
| --- | --- | --- |
| Invalid session/token | Do not run | `401`, re-authenticate |
| Insufficient role or cross-tenant resource | Do not run | `403` or `404` to avoid object disclosure |
| Stale MFA | Do not run | Prompt for **step-up MFA**, then re-evaluate |
| Verified network origin does not meet policy | Do not run | Notify user to use an authorized access path |
| Cannot verify required network origin | Do not run | Context/ingress error; monitor and restore trusted source |
| PIP/PDP timeout | Do not run | Service error code such as `503`, bounded retry |
| Rule does not apply to current action | No grant from that rule | Evaluate action-specific policy; block if no final `PERMIT` |
| Client sends forged context data | Do not trust to grant access | Ignore or reject disallowed fields, log event appropriately |

An attribute **not required for the evaluated policy** may naturally be absent. Require "sufficient context" only for **conditions actually needed to grant permission**; avoid turning unrelated secondary signals into arbitrary denial causes. However, never silently skip **a deny condition or mandatory obligation** just because its data could not be retrieved.

## 10. Common Attacks and Pitfalls

### Header Spoofing Through Proxies

A client adds `X-Forwarded-For: 10.0.0.5` to spoof an internal IP. If the PEP trusts the header without verifying hops, a "corporate only" rule can incorrectly allow access. Remediation: configure the ingress to strip/overwrite headers, protect internal connections, and rely solely on signals supplied by a trusted ingress component.

### Spoofing MFA Freshness

A client sends `mfaVerifiedAt` set to the current time or a service modifies a self-issued `auth_time` claim. Remediation: use only signed claims/evidence or session data from an authoritative IdP; verify age, issuer, audience, and binding to the actor.

### Borrowing a Role From Another Tenant

An `admin` in tenant B requests to approve an invoice in tenant A. If code only checks `roles.includes("admin")` without binding tenant, object, and action, permissions can leak. Remediation: always evaluate `(principalId, tenantId, role, action, resourceId)` plus owner/ACL relationships if required by policy.

### Using a Permissive Default When a Critical Attribute Is Missing

The PIP returns an error when looking up `approvalLimit`, and the application falls back to `Infinity`. This can grant approval beyond authorized limits. Remediation: without a trusted limit, do not approve; flag the error, block, and alert.

### Data Valid at Check Time Changes Before Use Time

A `PERMIT` is valid at evaluation time, yet membership is revoked or the invoice becomes `frozen` before commit. Remediation: define a revocation contract, use transactions/conditional updates, guard versions, or re-verify inside the transaction boundary as needed.

### Skipping a Deny Rule When Context Fails

A `DENY` rule ("do not export restricted documents") needs the document's classification, but the PIP returns an error and the engine treats the rule as `NOT_APPLICABLE`; another matching `PERMIT` rule fires and data is exported. Remediation: distinguish **evaluation failure (`INDETERMINATE`)** from a non-matching target; use a safe combining algorithm and never allow errors in mandatory protective rules to pass through.

## 11. Auditing Context and Untrusted Signals

When context fails, logs need enough detail to separate **infrastructure misconfiguration** from **privilege escalation attempts**, without leaking sensitive information:

| Audit Field | Example | Purpose |
| --- | --- | --- |
| `requestId`, `timestamp` | Correlation ID, server time | Correlate requests across API, PIP, and PDP |
| `actorId`, `actorType` | `user:lan`, `user` | Authenticated actor |
| `tenantId`, `resourceId`, `action` | `A`, `I17`, `invoice:approve` | Identify policy scope |
| `decision`, `reason` | `DENY`, `RECENT_MFA_REQUIRED` | Why the request was not executed |
| `contextSignal`, `trustFailureKind` | `network`, `UNVERIFIED_SOURCE` | Which context failed and failure category |
| `policyVersion`, `decisionId` | `invoice-approve-context-v1`, decision ID | Reconstruct applied policy |
| `executionOutcome` | `blocked`, `committed`, `failed` | Separate decision from actual execution |

Do not log raw access tokens, secrets, invoice contents, session cookies, or full headers containing sensitive data. Avoid logging granular IP addresses/device identifiers unless necessary; apply retention policies and log access controls.

Track rates of invalid or stale context, step-up MFA frequency, PIP/PDP timeouts, clock skew, and cross-tenant `DENY` events. Spikes from a single service or endpoint can signal misconfiguration or an attack. **Monitoring never replaces mandatory enforcement at the PEP.**

## 12. Test Matrix for Deny on Untrusted Context

Sample test setup: Lan is active, holds the `approver` role in tenant A with a limit of **25 million VND**; invoice I17 belongs to A, was created by Minh, amount **18 million VND**, `pending` and not frozen (in this example, `amountMinor` uses a consistent unit). Lan's MFA was verified 1 minute ago; the `corporate` signal came from a trusted ingress 2 seconds ago; the policy requires MFA within 5 minutes and network signal within 30 seconds.

| Case | Scenario | PDP Expectation | PEP / Data Expectation |
| --- | --- | --- | --- |
| 1 | All data valid and fresh | `PERMIT` | May approve if commit-time guards still hold |
| 2 | Body sends `mfaVerified=true` but session lacks MFA | `DENY` | Not approved, may prompt for MFA |
| 3 | Valid MFA, but 20 minutes old | `DENY` | Not approved |
| 4 | MFA timestamp is in the future | `DENY` | Not approved; check clock skew per policy |
| 5 | Client-sent `X-Forwarded-For` is internal IP but trusted ingress reports `external` | `DENY` | Not approved |
| 6 | No network signal from ingress | `DENY` / evaluation error | Not approved (fail closed) |
| 7 | Verified network signal is over 30 seconds old | `DENY` | Not approved |
| 8 | Session principal differs from evaluated subject | `DENY` | Prevent actor swapping |
| 9 | Lan has role in A, request targets tenant B for I17 belonging to A | `DENY` | Not approved, possibly `404` at API layer |
| 10 | Account suspended or tenant membership revoked | `DENY` | Not approved after revocation effective time |
| 11 | Invoice I17 was created by Lan herself | `DENY` | Block self-approval |
| 12 | PIP fails to load approval limit | `DENY`/`INDETERMINATE` | Not approved, never default to infinite limit |
| 13 | Amount exceeds limit or wrong amount type | `DENY` | Not approved |
| 14 | Policy engine times out or throws exception | No valid `PERMIT` | PEP blocks; logs error/returns `503` appropriately |
| 15 | Network valid, but insufficient role | `DENY` | Good context does not replace RBAC |
| 16 | Valid role, but document/resource ID tampered | `DENY` or valid object not found | Prevent BOLA/IDOR |
| 17 | Permission revoked between PDP and DB commit | Prior decision may be `PERMIT` | Guarded by revocation contract; no unauthorized commit |
| 18 | New API `invoice:bulk-approve` has no policy | Final `DENY`/`NOT_APPLICABLE` | Never inherit permission from `invoice:approve` by default |

**Additional test layers:**

- **PDP unit tests:** test missing attributes, `null`, wrong types, future timestamps, just-expired TTLs, and mismatches across tenant/session/resource; confirm only a complete valid fact set returns `PERMIT`.
- **PEP/PIP contract tests:** stub IdP/ingress to return valid, missing, stale, invalid-signature, or timed-out signals; verify the right data sources are used and raw `X-Forwarded-For` is never used for decisions.
- **API/DB integration tests:** tamper with `tenantId`, `resourceId`, role/owner in the body; confirm **no DB changes occur** when context is insufficiently trusted.
- **Concurrency/revocation tests:** freeze documents/invoices, revoke membership, change policy version, cancel jobs between check and commit; verify constraints are still enforced.
- **Property-based tests:** without a matching-tenant membership or valid MFA, never return `PERMIT` for sensitive actions regardless of how favorable other attributes are.
- **Alternate path tests:** GraphQL, workers, exports, internal RPCs, and batches must have equivalent PEPs, not just UI button checks.

## 13. Applied Exercise

A `report:export` API in tenant `North` requires the actor to have the `report-exporter` role, read permission on the target reports, MFA within 10 minutes, and a server-created job record. The administrator configures `deny by default` with mandatory context.

Determine whether the export may execute:

1. An has the role and object read permission, fresh MFA, and a valid job.
2. Binh has the role but lacks read ACL on one report in the export list.
3. An sends JSON `mfaVerified=true`, but the IdP-verified session cannot provide `auth_time`/`mfaVerifiedAt`.
4. The valid job permits only tenant North, but the queue payload is tampered to tenant South.
5. The IdP channel fails when checking MFA freshness, while all other conditions pass.
6. An was valid when the job was accepted; by the time the worker runs, the role has been revoked and policy requires immediate revocation.

**Reference Answers:**

| Item | Outcome | Explanation |
| --- | --- | --- |
| 1 | `PERMIT` if all conditions remain valid | Policy has evidence from trusted sources |
| 2 | `DENY`, or export only permitted dataset if business rules explicitly specify | Role does not replace per-resource read permission |
| 3 | Do not grant permission; require MFA again or fail safely | Client body is not MFA proof |
| 4 | `DENY` | Server job record defines true tenant/scope, not payload |
| 5 | Do not execute; may return service error | Fail closed when required context cannot be verified |
| 6 | Do not execute export per revocation contract | Worker must re-check permissions before reading/exporting when immediate effect is required |

## 14. Key Takeaways

**Deny on untrusted context** is an essential application of **deny by default**: **without valid, sufficiently fresh evidence for mandatory grant conditions, do not issue `PERMIT`**. Good context requires **verified provenance, accurate scope, appropriate freshness, and consistency**. The server must verify actor, tenant, action, object, RBAC/ABAC, and context at the **PEP/PDP**, never trusting client-asserted roles, MFA, IPs, or permissions. On bad provenance, missing data, PIP/PDP errors, or pre-commit changes, the system must **fail closed**, write audits, and test both API paths and background jobs. Distinguish rejections due to **missing permission** from **evaluation failures** to operate cleanly, but never allow a sensitive operation through without a **trusted final `PERMIT` decision**.
