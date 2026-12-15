# Failure Between PEP and PDP — Handling Outages in Authorization Decision Flows

## Learning Objectives

After this lesson, learners will be able to:

1. Describe the roles of **PEP, PDP, PAP, and PIP** and potential failure points when PEP requests an authorization decision from PDP.
2. Distinguish **intentional Deny**, **NotApplicable**, **Indeterminate**, and **missing decisions** caused by connection outages, timeouts, or invalid data.
3. Design **fail closed** mechanisms: refuse actions without a trustworthy final Permit while responding and logging each failure type accurately.
4. Evaluate trade-offs of timeouts, retries, circuit breakers, fallback PDPs, and decision caching, especially when permissions are revoked.
5. Implement server-side enforcement points and test suites covering network drops, PDP overload, missing data, expired decisions, or mismatched request responses.

## 1. Why Do PEP and PDP Communicate?

In the authorization fundamentals module, a request is commonly modeled as **subject – action – resource – context**:

- **Subject:** who is requesting, e.g., authenticated user Minh or a service account.
- **Action:** what they intend to do, such as `document.read` or `invoice.approve`.
- **Resource:** the specific object, including ID, owner, tenant, state, and protected relationships.
- **Context:** current conditions like membership, role, authentication level, timestamp, quotas, and policy version.

**Authentication** determines who the subject is; **authorization** evaluates whether that subject may execute the action on the resource in the current context. A valid access token does not automatically permit reading another tenant's data.

Typical components:

| Component | Acronym | Responsibility | In a Document Management System |
| --- | --- | --- | --- |
| **Policy Enforcement Point** | **PEP** | Blocks or allows operations to proceed; enforces mandatory obligations and data limits | API/service handling `GET /documents/:id` |
| **Policy Decision Point** | **PDP** | Evaluates policies and returns decisions | `authorize(...)` service |
| **Policy Administration Point** | **PAP** | Manages, approves, deploys, and versions policies | RBAC/ABAC rule store |
| **Policy Information Point** | **PIP** | Supplies trustworthy attributes for evaluation | Membership, owner, tenant, and status DB |

PEP may invoke PDP **in-process** (function/library) or **over a network** (HTTP, gRPC). When PDP is a remote service, network drops or unresponsive PDPs are failure modes requiring explicit design. Even with an in-process PDP, failures can occur when loading policies, decoding data, querying PIP, or encountering exceptions.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as Server-side PEP
    participant I as PIP / Attribute data
    participant D as PDP
    U->>E: Request with verified session
    E->>I: Resolve resource and trusted membership
    I-->>E: Tenant, owner, role, status
    E->>D: authorize(subject, action, resource, context)
    D-->>E: Permit / Deny / NotApplicable / Indeterminate
    alt Valid Permit and obligations met
        E->>E: Execute action within permitted scope
        E-->>U: Business response
    else No valid Permit
        E->>E: Do not execute; log audit/telemetry
        E-->>U: Appropriate denial or error response
    end
~~~

Key point: **a PDP decision does not enforce itself**. PEP must validate the decision, bind it to the current request, fulfill mandatory obligations, and only then run the business operation.

## 2. What Constitutes "Failure Between PEP and PDP"?

**Failure** includes decision transport issues, evaluation breakdowns, or invalid responses—not merely physical network loss.

| Scenario | Symptom | Appropriate Category | What Must PEP Do? |
| --- | --- | --- | --- |
| Cannot connect | DNS failure, TLS error, connection refused, network partition | **Communication failure** | Do not execute action; record incident |
| Timeout | PDP too slow, response misses deadline | **Communication/availability failure** | Stop waiting at deadline; discard late responses |
| PDP returns HTTP 5xx or gRPC unavailable | PDP or dependency failed | **Service failure** | Never turn error into Permit |
| Malformed response | Invalid JSON, missing `effect`, unknown enum | **Protocol failure** | Treat as untrusted decision; do not execute |
| Decision bound to wrong request | Mismatched `resourceId`, action, tenant, subject, or request ID | **Integrity/correlation failure** | Reject that decision |
| Policy missing mandatory attribute | PIP failed to read membership, owner, or status | **Evaluation failure** | Indeterminate or equivalent error; deny |
| No matching rule found | Policy evaluated without applying | **NotApplicable** if supported by engine | Do not auto-allow |
| PDP returns Deny | Policy determined insufficient permissions | **Valid Deny** | Deny per policy; do not treat as network outage |
| PDP returns expired Permit | Replayed/cached stale decision or clock skew | **Stale/untrusted decision** | Do not honor expired Permit |
| PDP returns Permit with unfulfillable obligation | E.g., sensitive field masking unsupported by PEP | **Enforcement failure** | Do not return data/execute out-of-policy |

**Distinguishing Deny from system failures** is vital. If a user genuinely lacks permissions, audits should log Deny with an appropriate reason. If PDP times out, the system **lacks a trustworthy authorization decision**; audits should record evaluation/communication failure and **NotExecuted**, rather than mislabeling it "user lacked permissions".

### Four Commonly Cited Effects

Some policy engines return these values:

| Effect | Meaning | May PEP Execute? |
| --- | --- | --- |
| **Permit** | Final decision allowing the request | **Yes**, if response is trusted and all mandatory obligations are met |
| **Deny** | Policy explicitly forbids the request | **No** |
| **NotApplicable** | No matching policy found after evaluation | **No**, unless another policy combines into a final Permit |
| **Indeterminate** | Cannot evaluate reliably due to error or missing info | **No** |

Not every library uses these exact four names. What matters is **only a final, request-matched, and currently valid Permit may open the execution path**. If PDP sits behind policy combiners, PEP must use the **combined final result**, never grab an intermediate Permit while ignoring a Deny rule elsewhere.

## 3. Mandatory Principle: Fail Closed

**Fail closed** means whenever the system cannot prove a request is permitted, PEP **keeps the resource inaccessible and unchanged**.

~~~text
if (trustedFinalDecision.effect === "Permit"
    && requiredObligationsSatisfied) {
    executeAction();
} else {
    doNotExecuteAction();
}
~~~

Suppose Ha is validly authenticated and wants to view `D-52` in tenant `T-B`. The API in tenant `T-A` calls PDP, yet the network drops:

- **Unsafe approach:** "PDP is down so let authenticated users read temporarily"—this can expose another tenant's data.
- **Security-sound approach:** PEP returns no document content, issues no signed URLs, and queues no export jobs until valid authorization proof exists per architecture.

**Fail closed does not force HTTP 403 in every case.** The API may return `503 Service Unavailable` when a dependency breaks, signaling a transient fault to clients; however, it **must create no side effects or leak protected data**.

### Do Not Conflate "Error" and "Deny"

In code, separate:

~~~ts
type AuthorizationOutcome =
  | { kind: "allowed"; policyId: string }
  | { kind: "denied"; reason: string }
  | { kind: "unavailable"; failureCode: string };
~~~

`allowed` permits proceeding after checking obligations. `denied` is a policy-grounded refusal. `unavailable` means no trustworthy decision exists due to an outage; execution remains blocked, yet telemetry and HTTP status may differ. Separating these stops dashboards from reporting spikes in "unauthorized access attempts" when PDP is actually down.

## 4. Designing a Safe PEP–PDP Contract

A Permit result should never be a bare boolean `true`; it must bind to the **evaluated request**. Consider a minimal contract:

~~~json
{
  "requestId": "req-42",
  "subjectId": "user-minh",
  "action": "document.update",
  "resourceId": "D-52",
  "tenantId": "T-A",
  "effect": "Permit",
  "policyId": "document.update-owned-draft.v3",
  "expiresAtMs": 1795860000000,
  "obligations": []
}
~~~

Values are illustrative of the contract. In production, expirations must be checked against a trusted clock; token/decision representation and issuance depend on architecture.

PEP must verify:

1. **Trusted decision origin:** use authenticated service-to-service channels (such as mTLS) or proper signature verification; never accept client-submitted payloads as PDP decisions.
2. **Record binds to exact request:** `subjectId`, `action`, `resourceId`, `tenantId`, and request identifier match what PEP sent; never reuse another document's decision.
3. **Valid data contract:** effect is a known enum; required fields exist with valid types; policy/obligations are understood.
4. **Freshness:** decision is unexpired and within allowed age bounds; required policy versions match.
5. **Mandatory obligations:** PEP can execute them before disclosing content or making mutations.

Especially in multi-tenancy, never match `resourceId` while ignoring `tenantId`. IDs may only be unique per tenant, or policies may vary per tenant.

### Handle Reason Codes Carefully

PDP may return `Deny` with `CROSS_TENANT`, `ROLE_INSUFFICIENT`, or `RESOURCE_STATE_BLOCKED`; system faults may emit `POLICY_TIMEOUT`, `PIP_UNAVAILABLE`. **Reasons support auditing and investigation, not granting conditions.** Never write "allow if reason differs from `CROSS_TENANT`".

Detailed internal reasons can leak owners, tenants, or policy structure. Public APIs should return generic messages alongside a `requestId` for operator lookup.

## 5. TypeScript: PEP Handling PDP Failures Fail Closed

This example assumes the API server and PDP talk over HTTPS. Authorization inputs are built from **authenticated actors, real resources/tenants, and trustworthy attributes**. Code illustrates deadlines, decision validation, and error classification; production code needs the project's HTTP/telemetry libraries, service auth, and schema validation.

~~~ts
type AuthzInput = {
  requestId: string;
  subjectId: string;
  action: "document.read" | "document.update";
  resourceId: string;
  tenantId: string;
  resourceStatus: "draft" | "approved";
  ownerId: string;
  membershipRole: "viewer" | "editor";
  membershipActive: boolean;
};

type DecisionEffect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type PdpDecision = {
  requestId: string;
  subjectId: string;
  action: AuthzInput["action"];
  resourceId: string;
  tenantId: string;
  effect: DecisionEffect;
  policyId: string;
  expiresAtMs: number;
  obligations: readonly string[];
};

type AuthzOutcome =
  | { kind: "allowed"; policyId: string }
  | { kind: "denied"; reason: "POLICY_DENIED" | "NO_MATCHING_POLICY" }
  | { kind: "unavailable"; failureCode: string };

const PDP_TIMEOUT_MS = 400; // Example: real value must be measured/tuned to SLA.
const MAX_DECISION_VALIDITY_MS = 5000;

function isPdpDecision(value: unknown): value is PdpDecision {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  const validEffect =
    v.effect === "Permit" || v.effect === "Deny" ||
    v.effect === "NotApplicable" || v.effect === "Indeterminate";

  return typeof v.requestId === "string" &&
    typeof v.subjectId === "string" &&
    (v.action === "document.read" || v.action === "document.update") &&
    typeof v.resourceId === "string" &&
    typeof v.tenantId === "string" &&
    validEffect &&
    typeof v.policyId === "string" &&
    typeof v.expiresAtMs === "number" &&
    Number.isSafeInteger(v.expiresAtMs) &&
    Array.isArray(v.obligations) &&
    v.obligations.every((item: unknown) => typeof item === "string");
}

async function evaluateWithPdp(
  input: AuthzInput,
  pdpUrl: string,
  serviceCredential: string
): Promise<AuthzOutcome> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), PDP_TIMEOUT_MS);

  try {
    // URL and credential come from server config, never client requests.
    const response = await fetch(pdpUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + serviceCredential
      },
      body: JSON.stringify(input),
      signal: controller.signal
    });

    if (!response.ok) {
      return { kind: "unavailable", failureCode: "PDP_HTTP_ERROR" };
    }

    const raw: unknown = await response.json();
    if (!isPdpDecision(raw)) {
      return { kind: "unavailable", failureCode: "MALFORMED_DECISION" };
    }

    // Reject responses belonging to another request or replayed/mismatched.
    if (raw.requestId !== input.requestId ||
        raw.subjectId !== input.subjectId ||
        raw.action !== input.action ||
        raw.resourceId !== input.resourceId ||
        raw.tenantId !== input.tenantId) {
      return { kind: "unavailable", failureCode: "DECISION_SCOPE_MISMATCH" };
    }

    const nowMs = Date.now();
    if (raw.expiresAtMs <= nowMs ||
        raw.expiresAtMs > nowMs + MAX_DECISION_VALIDITY_MS) {
      return { kind: "unavailable", failureCode: "STALE_DECISION" };
    }

    if (raw.effect === "Deny") {
      return { kind: "denied", reason: "POLICY_DENIED" };
    }
    if (raw.effect === "NotApplicable") {
      return { kind: "denied", reason: "NO_MATCHING_POLICY" };
    }
    if (raw.effect === "Indeterminate") {
      return { kind: "unavailable", failureCode: "PDP_INDETERMINATE" };
    }

    // In this example PEP implements no dynamic obligations.
    // Never ignore an obligation you do not know how to fulfill.
    if (raw.obligations.length > 0) {
      return { kind: "unavailable", failureCode: "UNHANDLED_OBLIGATION" };
    }

    return { kind: "allowed", policyId: raw.policyId };
  } catch {
    // Network error, timeout, response parse failure -> no Permit.
    return { kind: "unavailable", failureCode: "PDP_TRANSPORT_FAILURE" };
  } finally {
    clearTimeout(timer);
  }
}
~~~

Safety properties of this example:

- **Out-of-contract or mismatched responses** are never used to grant access.
- **Timeouts and exceptions** register as failures, never converting into `Permit`.
- **Deny** and **NotApplicable** become explicit denials; **Indeterminate** logs as an evaluation failure.
- **Permit with unsupported obligations** is not executed.
- **PEP accepts decisions only within a short validity window** per defined contract.

This is not a complete service authentication model. Production systems also require **TLS/mTLS or equivalent authentication, credential protection, target endpoint validation, response size limits, schema versioning, and auditing**. Avoid rolling custom signature/certificate verification when standard ecosystem mechanisms exist.

### Handler Enforcing Actual Outcomes Server-Side

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Repository/audit/response APIs are illustrative.
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  const membership = await repository.findMembership(
    subject.id, document.tenantId
  );
  if (!membership) return forbidden(); // Default deny.

  const input: AuthzInput = {
    requestId: trustedRequestId(request),
    subjectId: subject.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    resourceStatus: document.status,
    ownerId: document.ownerId,
    membershipRole: membership.role,
    membershipActive: membership.status === "active"
  };

  const outcome = await evaluateWithPdp(
    input, serverConfig.pdpUrl, serverConfig.pdpCredential
  );

  await recordAuthorizationEvent({
    actorId: subject.id,
    action: input.action,
    resourceId: input.resourceId,
    tenantId: input.tenantId,
    requestId: input.requestId,
    outcome: outcome.kind
  });

  if (outcome.kind === "denied") return forbidden();
  if (outcome.kind === "unavailable") {
    return serviceUnavailable({ requestId: input.requestId });
  }

  const changes = validateAllowedDocumentChanges(request);
  // Conditioned on owner/tenant/status/version to mitigate TOCTOU.
  const updated = await repository.updateAuthorizedDraftConditionally({
    documentId: document.id,
    tenantId: document.tenantId,
    ownerId: subject.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflict();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

`membership.role` and `document.status` are assumed properly typed; production handlers must handle data lookup errors, auth errors, and **membership revocation concurrent** with writes. A Permit from PDP does not replace SQL write-time guards or transactions required by business rules.

**Note on audit obligations:** the example logs `recordAuthorizationEvent` before taking action. If auditing is a mandatory obligation and fails to persist, sensitive actions must follow a rule blocking execution. Avoid exposing detailed internal reasons in HTTP responses to compensate for missing audits.

## 6. Availability: Timeouts, Retries, Circuit Breakers, and Redundancy

Fail closed protects data yet can impact availability when PDP breaks. Designing for availability is a separate task: increasing the likelihood of **receiving accurate, timely decisions** rather than skipping permission checks.

| Mechanism | Benefit | Risk to Manage |
| --- | --- | --- |
| **Short, measured deadline/timeout** | API never hangs indefinitely on faulty PDP | Too short causes false rejections under load |
| **Bounded retries with backoff/jitter** | Can survive transient glitches | Adds load when PDP is overloaded; never retry unboundedly |
| **Circuit breaker** | Stops hammering a failing PDP | While breaker is open, PEP must block requests needing fresh decisions |
| **Multiple PDP replicas/zones** | Removes single point of failure | Replicas must hold matching policy versions and attributes |
| **Health checks and load balancing** | Spots unhealthy endpoints | "Process alive" health does not prove accurate evaluation |
| **Bounded decision caching** | Cuts latency and helps ride out brief outages | Old Permits may linger after revocation |
| **Controlled local policy bundles** | Evaluates at PEP or sidecar without network hops | Needs integrity verification and policy/attribute versioning |

### Bounded Retries

PEP can retry *decision queries* to PDP on brief connection failures within a defined **total time budget**. Authorization checks should have no business side effects so retries do not create mutations. Although PDP is read-only, logs/metrics may record duplicate attempts; use correlation IDs.

Once PEP's deadline expires, **late responses must never reopen the operation**. Once PEP returns an error, clients must issue a new request, which is authenticated and re-evaluated against current policies.

### Circuit Breakers Must Open Protectively

When a breaker opens, PEP may return `503` or use a fallback decision mechanism **explicitly defined and proven safe**. Never write:

~~~ts
// Wrong: PDP errored so allow to preserve uptime.
try {
  return await remotePdpAuthorize(input);
} catch {
  return { effect: "Permit" };
}
~~~

Breakers protect **system health**, never grant permissions. During recovery, admit a small probe volume to confirm PDP health; resetting the breaker does not make stale cached decisions valid.

## 7. Should Cached Permits Be Used When PDP Is Unreachable?

This is a **high-risk** trade-off requiring clear policy because **availability** and **permission freshness** can conflict.

Suppose Minh got a Permit to read `D-52` at 10:00, and at 10:01 an admin revokes Minh's membership. If PDP goes down and PEP honors stale Permits for hours, Minh keeps reading documents against active policy.

To evaluate caching, answer:

1. **What forms the cache key?** At minimum subject identity, action, resource, tenant, key contextual attributes, and policy/permission version.
2. **How long is the TTL?** TTL must align with risk and revocation requirements; sensitive actions may **forbid Permit caching**.
3. **What happens when owner, role, membership, status, or policy changes?** Need invalidation or freshness guarantees matching business needs.
4. **Are tampered cache entries rejected?** Stored results need trusted origin, exact scope, and matching integrity checks.
5. **What if freshness cannot be verified?** Default to denial; never treat "cache saw no revocation event" as proof permissions remain valid.

A common policy:

| Action | Recommended Handling During PDP Disconnect |
| --- | --- |
| `invoice.approve`, `payment.refund`, `role.grant` | **Do not use stale Permits**; deny execution and report transient error |
| `document.update`, `document.share` | Prefer denying when current permissions cannot be evaluated |
| `document.read` for sensitive or multi-tenant data | Deny absent trustworthy, sufficiently fresh decision |
| Public resources requiring no authorization | Serve via a separately designed, verified **public** path |
| Local decision via managed policy bundle | Use only if policy, attributes, and revocation semantics meet requirements |

**Public data is not "let everything pass when PDP breaks."** It must be an explicit flow with verified classification; private resources must never turn public because the network dropped.

### Local PDP and Policy Bundles

One way to improve availability is deploying a **local/sidecar PDP** or embedding the engine in the application. PEP then calls locally without a central-PDP network hop per request. Still, you need:

- policy bundles with authenticated origin and integrity checks;
- a defined **minimum allowed policy version**;
- ways to update/revoke policies, roles, memberships, and resource attributes;
- maximum lifetime for stale policies when sync channels drop;
- denial mechanisms when a policy needs attributes from an unavailable PIP.

Local PDPs reduce one failure class yet **do not eliminate stale attribute data**. For actions needing current permissions, missing PIP must still fail closed.

## 8. Cascading Failures: PAP, PIP, and Service Chains

Even though this lesson centers on **PEP–PDP**, failures seen at this boundary often originate in PAP or PIP:

- **Faulty or slow PAP rollout:** one PDP replica runs policy v2 while another runs v3; identical requests get differing decisions.
- **Disconnected PIP:** PDP cannot fetch active membership, owner, or state; insufficient data to evaluate.
- **Over-privileged service account:** an internal job holds broad DB rights and skips PEP assuming "internal is safe".
- **Service chain drops context:** the first PEP checks properly, yet the second service loses tenant or effective subject.

Solutions include **policy version pinning/rollouts**, validating required attributes, monitoring replica skew, and **enforcement at every data access boundary**. A Permit for `document.read` does not grant unbounded rights for `attachment.download` or `export.download`.

### When Multiple Policies Apply

Suppose an RBAC rule gives editors `Permit`, while tenant isolation returns `Deny`. Under **deny-overrides**, the final result is Deny; an error calling one sub-engine must never arbitrarily become Permit. How `Indeterminate` behaves in combining algorithms depends on the engine; PEP relies strictly on the **trustworthy final combined outcome**.

If one PDP replica returns Permit while another returns Deny due to policy version skew, **never pick Permit simply because "one replica agreed"**. Enforce consistent policy rollout criteria, detect split-brain, and block decisions failing version rules.

## 9. HTTP Responses, Auditing, and Observability

API responses should maintain a clear distinction between authorization denials and infrastructure failures:

| Internal Outcome | Illustrative HTTP | Notes |
| --- | --- | --- |
| Unauthenticated | `401 Unauthorized` | Returned when valid auth proof is missing |
| Final PDP Deny | `403 Forbidden` or `404 Not Found` | Depends on anti-enumeration policy |
| PDP NotApplicable, no allowing policy | `403`/`404` per API contract | Never default to Permit |
| PDP unreachable, timeout, malformed response | `503 Service Unavailable` | Do not execute; client may retry with control |
| PDP Indeterminate | `503` or suitable transient error code | Do not disclose policy/dependency details |
| Permit but resource version changed | `409 Conflict` | Separate execution conflict from permission denial |
| Permit and action succeeded | `200`/`201`/`204` per action | Authorization success does not guarantee business success |

Where resource existence must not be leaked, error responses must omit owners, tenants, policy info, or membership attributes. Clients must never enable internal debug modes via `debug=true` query parameters.

### What Should Audits Contain?

An event when PDP times out can be logged as:

~~~json
{
  "event": "authorization.evaluation",
  "requestId": "req-42",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-52",
  "tenantId": "T-A",
  "evaluationOutcome": "Unavailable",
  "failureCode": "PDP_TIMEOUT",
  "executionOutcome": "NotExecuted",
  "policyVersion": "unknown",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

IDs, versions, and timestamps are examples. On a Deny decision, `evaluationOutcome` should reflect that along with a safe internal `reasonCode`. If a Permit occurred yet the transaction failed, record **Permit + Conflict/Failed** instead of rewriting decision history as Deny.

Never log access tokens, passwords, cookies, security keys, or full document data. During impersonation, record both **original actor** and **effective subject** so it is clear who acted on whose behalf.

### Useful Alerting Metrics

| Metric | What It Reveals |
| --- | --- |
| PEP→PDP timeout/transport failure rate | Network outages, overloaded PDP, or DNS/TLS problems |
| PDP latency percentiles (p95/p99) | Risk of deadline breaches and user impact |
| `Indeterminate`/missing-attribute rate | PIP or policy evaluation lacking required data |
| Deny rate by policy/tenant/action | Policy shifts or permission usage patterns |
| Cache hit rate, decision age, invalidation lag | Risk of serving stale permissions |
| Policy version distribution across replicas | Policy rollout bugs and inconsistent decisions |
| Circuit breaker state and retry counts | Prolonged outages or retry storms |
| Actions executed when decision was not Permit | **Must equal 0**; critical boundary violation signal |

Alert by **service, tenant, or action type** without leaking customer info. Investigate root causes with trace/request IDs rather than relying solely on HTTP status codes.

## 10. Practical Scenarios

A multi-tenant system enforces:

- Only users with `active` membership can gain permissions in that tenant.
- Role `editor` may update only their own `draft` documents.
- Documents belonging to other tenants are inaccessible.
- Sensitive operations such as `role.grant` or `invoice.approve` always require fresh, trustworthy decisions.

Suppose Minh is an active editor in `T-A`, owning `draft` document `D-1` in `T-A`. `D-2` belongs to Hoa in `T-B`.

| Scenario | Expected PEP Decision/Behavior | Reason |
| --- | --- | --- |
| PDP returns Permit matching `document.update/D-1`, unexpired | Execute if obligations and write guards pass | Scoped Permit |
| PDP returns Deny for `document.update/D-2` | Deny, do not write | Object/tenant permission invalid |
| PDP unreachable | Do not execute; report transient error | No trustworthy Permit |
| PDP returns 200 missing `effect` field | Do not execute; log protocol failure | Invalid response |
| PDP returns `D-1` Permit for `D-2` request | Do not execute | Wrong resource |
| PDP returns another user's Permit | Do not execute | Wrong subject |
| PDP returns right ID, wrong tenant Permit | Do not execute | Tenant scope mismatch |
| PDP returns expired Permit | Do not execute | Fails freshness requirement |
| PDP returns NotApplicable or Indeterminate | Do not execute | No final Permit |
| PDP returns Permit with `mask_salary` obligation PEP lacks | Do not return unmasked data | Mandatory obligation unfulfilled |
| PDP times out, cache holds old Permit for `role.grant` | Do not grant access | Sensitive action forbids stale Permits |
| PDP returns Permit, yet document just became `approved` | Do not edit, return conflict/proper error | Write precondition no longer valid |
| PDP replica v2 Permits, replica v3 Denies | Block when consistent-version rules fail | Never rely on arbitrary replica outcomes |

### Comprehension Check Questions

1. Why should `PDP timeout` not be logged as `Denied due to missing permissions`?
2. If a fallback PDP returns Permit for `D-1` while the live request is editing `D-2`, what must PEP check?
3. Why is a cache key of just `role=editor` insufficient for `document.update` decisions?
4. When the circuit breaker opens, may we temporarily allow all logged-in requests to preserve uptime?
5. If PEP holds a valid Permit yet cannot mask sensitive fields as obligated, what must happen?
6. When a local policy bundle is valid yet current owner/tenant cannot be fetched, may document edits proceed?
7. Two requests arrive closely: one revokes membership, one updates a document. Why might PEP checking permissions before the SQL command still fall short?

**Reference Check:**

1. Timeouts are **evaluation/transport failures**, distinct from policy-based denials. Both block operations, yet auditing and recovery differ.
2. Check actor/subject, action, resource, tenant, request ID, decision origin, and expiry; any mandatory mismatch disqualifies the Permit.
3. Access depends on owner, tenant, state, context, and policy version; two editors cannot necessarily edit each other's documents.
4. **No.** Breakers shed load and reflect dependency health; operations still require valid Permits or offline approaches proven policy-compliant.
5. Do not emit unmasked data; reject or report obligation-handling failure per contract.
6. Not if the policy depends on those attributes and lacks fresh trusted data; missing facts must fail closed.
7. Conditions can change between *check* and *use*; use transactions, locks, versions, or write-time rechecks per consistency needs.

## 11. Failure Testing Checklist for PEP–PDP

When writing automated tests, never verify only status codes: assert **no unauthorized mutations occur**, no jobs spawn, no signed URLs issue, and no side effects fire after failures.

| Test Group | How to Simulate | Invariant to Uphold |
| --- | --- | --- |
| Network | Block connections, bad DNS, TLS handshake error | No action without decision |
| Timeout | Hang PDP or respond after deadline | PEP does not hang forever and ignores late results |
| HTTP/gRPC failure | 500, 503, unavailable, connection reset | Never produces default Permit |
| Protocol | Missing effect, unknown enum, bad JSON, oversized body | Never executes from invalid data |
| Scope | Return Permit with wrong subject/action/resource/tenant/request ID | Rejects mismatched-request decisions |
| Expiry/policy version | Expired decision or disallowed version | Never reuses stale Permits |
| PDP evaluation | Deny, NotApplicable, Indeterminate | Only final Permit proceeds |
| Obligations | Permit carries unfulfillable obligation | Never leaks data or skips obligations |
| Retry/circuit breaker | Consecutive failures, retry storm | Bounded retries; open breaker still blocks actions |
| PIP/PAP | Missing membership, replica policy skew | Never permits with untrusted data/policies |
| Cache & revocation | Stale Permit, newly changed membership/owner/status | Honors defined freshness/revocation rules |
| Concurrency | Permissions change between Permit and write | Transactions/conditions stop unauthorized writes |
| Multi-tenant | Swap ID to another tenant | No content, export, or mutation across tenants |
| Side effects | PDP times out before email/job/refund | No unauthorized email, job, or payment |
| Audit | Simulate consecutive Denies and failures | Distinguishes reason, effect, and execution outcome |

**A critical test:** stub PDP to return a valid Permit for `D-1`, then return that same response for request `D-2`. PEP must **reject** it and log `DECISION_SCOPE_MISMATCH`. This catches decision reuse bugs, flawed cache keys, or mis-correlated async responses.

## 12. Key Takeaways

**Failures between PEP and PDP occur whenever the system cannot obtain or trust a required authorization decision.** PEP must enforce **deny by default / fail closed**: never grant access due to timeouts, disconnects, policy failures, stale caches, or out-of-scope responses. To maintain availability, apply timeouts, bounded retries, redundant PDPs, policy bundles, and caching governed by **explicit freshness and revocation contracts**, ensuring every path protects subject, action, resource, tenant, and context. Distinguish **policy Denies**, **evaluation errors**, and **execution outcomes**, audit truthfully, and verify via tests that **no path lacking a trusted Permit can ever trigger unauthorized side effects**.
