# Monitoring Denied Requests: Observing Denial Decisions to Protect Systems Without Leaking Data

A document management API returns `403 Forbidden` when a Tenant A employee tries to read a document belonging to Tenant B. That denial is right. Yet when a policy rollout causes all legitimate employees to receive `403`, the system emits the exact same status code. If a dashboard only counts total `4xx`, operations may fail to distinguish **permission-probing attacks**, **authorization misconfigurations**, **expired auth sessions**, **false-positive rate limiting**, and **unavailable authorization services**.

**Monitoring denied requests** means designing the collection, correlation, classification, and analysis of **requests rejected at security enforcement points**—authentication, authorization, network/edge, rate limiting, resource policies, and similar controls. The goal is not assuming "every denial is an attack," but **proving controls work, spotting suspicious behavior, detecting policy/availability regressions, and investigating with evidence without creating new data-leak channels**.

This lesson belongs to the **Observability** chapter in the **Secure Design Principles** module (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`), aligned with applying **least privilege, secure by default, defense in depth, fail secure, trust boundaries, and attack surface reduction**. Denied-request monitoring must be designed **before deployment**: defining what constitutes a denial decision, which events matter, who is the source of truth, which actions must have zero side effects, who can read the data, and when to alert.

**Learning objectives:** distinguish `DENY` categories and HTTP status codes; design structured security events with trusted identity/tenant/action/resource; correlate decisions across PEP/PDP/API/gateway/workers; define metrics, baselines, alert thresholds, and false positives; observe bypass paths; protect logs from leaks; and build threat models, fault injection, test matrices, case studies, ADRs, and architecture checklists.

## 1. What Is a Denied Request and What Is It Not?

A request is denied when **an authoritative component decides not to execute the requested action**, such as:

- Principal or session cannot be verified: **authentication rejected**.
- Valid principal lacks rights for `action/resource/context`: **authorization denied**.
- WAF/edge/network policy blocks request per rule: **edge blocked**.
- Quota or rate limit refuses additional work: **admission/rate limited**.
- Resource changed state or violated a protective business constraint: **business/security constraint rejected**.
- System lacks data required to prove permission, such as a PDP/PIP timeout: **authorization indeterminate / fail-secure refusal**, not to be conflated automatically with a deterministic policy Deny.

Not every error response is a security denial. A `404` may mean the resource genuinely does not exist, or that policy intentionally **cloaks unauthorized resource existence**. A `429` may reflect intentional anti-abuse quotas or a misconfigured rate limiter. A `500/503` may be a plain server error, or an **inability to prove authorization** when the policy source is down.

### Initial Classification Table

| Observed Outcome | Might Be a Denial? | What to Distinguish |
| --- | --- | --- |
| `401 Unauthorized` | Usually authn challenge/failure | Expired token, missing token, wrong issuer/audience, verifier bug |
| `403 Forbidden` | Usually authorization Deny | Principal verified? Which action/resource/tenant/policy version? |
| `404 Not Found` | May be used to cloak existence | Do not leak existence; record safe internal reason |
| `429 Too Many Requests` | Admission/rate rejection | Principal/tenant/action quota; is legitimate traffic blocked? |
| `400/422` | Usually validation failure | Some cases block dangerous input; do not label arbitrarily as attacks |
| `409 Conflict` | Often a state/version rule | Missing privilege is not the only cause |
| `500/503` | Usually unavailability | Did a policy dependency error fail securely? |
| No HTTP response | May be blocked at WAF, TLS, proxy, or worker | Observe at the exact layer; never infer solely from API logs |

**Internal decisions** (`PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`) and **external HTTP codes** do not map 1-to-1. Classify by **decision source and policy semantics**, not status codes alone.

## 2. Why Is Observing Denied Requests a Security Control?

An unobserved security control makes it hard to know **whether it is actually working**. Denying access is a **preventive** mechanism; denial telemetry is a **detective** mechanism that also evaluates enforcement effectiveness.

### Five Design Values

1. **Detecting abuse:** repeated attempts on another tenant's object IDs, credential brute force, calls to admin endpoints, WAF-blocked queries.
2. **Spotting policy bugs:** new rollouts returning `403` to legitimate users, breaking valid availability.
3. **Verifying least privilege and non-bypassability:** critical entry points emit decision evidence; legacy/worker paths do not accidentally skip PEPs.
4. **Investigation and accountability:** knowing verified actor, action, resource class, decision point, policy version, timestamp, and request correlation.
5. **Protecting user experience:** `401` from expired sessions, `429` false positives, and `INDETERMINATE` from PDP outages require different handling than attacks.

### Critical Limitations

High `DENY` counts **do not prove strong defense**. They may reflect overly broad policies, a tenant-mapping bug, or blocked bots. Zero `DENY` counts **do not prove safety**: PEPs might be bypassed, collectors might be dropping data, or requests might be erroneously `PERMIT`ted.

**Never use denied-request volume as a standalone security metric.** Combine it with **positive authorization tests, PEP coverage, false-positive rates, actual DB/storage permissions, user journeys, and threat model conditions**.

## 3. Decision Layers and Observation Points

```mermaid
flowchart TD
    CLIENT["User / automation"] --> EDGE["CDN/WAF/TLS gateway"]
    EDGE --> AUTHN["API: authentication verifier"]
    AUTHN --> PEP["Domain API: PEP"]
    PEP --> PDP["PDP: action/resource/context policy"]
    PDP --> PIP["PIP: verified identity + resource attributes"]
    PEP --> DOMAIN["Domain service / conditional effects"]
    DOMAIN --> DB[("Tenant-scoped DB")]
    DOMAIN --> JOB["Trusted job registry / queue"]
    JOB --> WORKER["Worker PEP + scoped workload identity"]
    EDGE -.-> EVENTS["Typed denial events + correlation"]
    AUTHN -.-> EVENTS
    PEP -.-> EVENTS
    PDP -.-> EVENTS
    WORKER -.-> EVENTS
    EVENTS --> PIPE["Authenticated collector + schema validation"]
    PIPE --> OBS[("Restricted metrics / security audit / alerts")]
```

### Decision Point Differs from Response Point

A gateway may block via WAF so the application **never receives the request**. An API returns `403` after the domain PEP denies; the PDP computes policy, while the PEP enforces it. A worker can deny **after the API already returned `202 Accepted`**, so counting gateway HTTP codes misses asynchronous denials.

### Entry Point Inventory

| Entry Point | Denial Path | Where to Observe | If Looking Only at HTTP |
| --- | --- | --- | --- |
| Public API | Edge/WAF, authn, rate limit | Gateway + app | Misses real resource/action/policy |
| Private REST/RPC | Authentication/authorization PEP | PEP + PDP decision ref | Confuses `403` from missing role vs. wrong tenant |
| GraphQL | Root operation and field/object resolvers | Resolver/service PEP | Root HTTP can stay `200` with field errors |
| Async worker | Job scope, grant expiry, state | Worker PEP + job registry | API `202` hides subsequent Deny |
| Object storage | Bucket policy, signed URL, key access | Storage access/audit + issuer | Direct access produces no app HTTP logs |
| Database | Row-level security, DB grants | Appropriate DB audits/configs/traces | Misses direct SQL paths |
| Admin/control plane | IAM, policy editor, config changes | Control-plane audits | Absent from application logs |

**Do not claim full-system observability** from API logging middleware alone. Maintain an inventory listing **every enforcement point, event schema, sink, owner, and coverage gap**.

## 4. Threat Model: Who Generates Denials and Who Might Exploit Telemetry?

| Actor | Threat-Model Capability | Goal / Impact |
| --- | --- | --- |
| **Unauthenticated user** | Sends malformed tokens, hits public endpoints, probes many URLs | Credential stuffing, `401/429` noise, endpoint discovery |
| **Authenticated user** | Modifies caller-controlled object IDs, actions, tenant headers | BOLA/IDOR probing, hunting abnormal permissions |
| **Malicious tenant** | Generates valid load or high volumes of Denied requests | Alert noise, logging DoS, quota starvation |
| **Compromised service** | Uses workload identity within actual scope | Service-to-service probing, event source spoofing |
| **Developer/support** | Views dashboards/traces/logs per granted access | Leaking identities, resources, or tenant details via reasons |
| **Policy/config admin** | Edits PDP, PIP mappings, rules, and collection | Widening access, disabling logging, causing mass false Denys |
| **Compromised collector/log pipeline** | Drops/forges events, alters sinks, tampers with metrics | Hiding attacks, faking alarms, or exfiltration |
| **IdP/PDP/DB outage** | Timeouts, stale memberships, missing data | Denying legitimate users or dangerous fail-open |

### STRIDE for Security Observability

| Category | Review Question |
| --- | --- |
| **Spoofing** | Can a user spoof actor/tenant via headers or request IDs inside events? |
| **Tampering** | Can an attacker edit/drop denial events, alter reasons, policy versions, or collector configs? |
| **Repudiation** | Is there reliable proof of principal, decision point, time, and action? |
| **Information disclosure** | Do event reasons or `resourceRef` expose object existence, identities, or tenant data? |
| **Denial of service** | Can a request flood fill audit sinks and stall APIs that depend on logging? |
| **Elevation of privilege** | Do incident/debug modes or policy failures widen access to avoid Denys? |

### Never Substitute Denial Telemetry for Access Control

Alerting when someone tries sequential IDs does not replace **object-level authorization**. Even if an attacker is later alerted/banned, an earlier request could still leak data if the PEP failed. Every business action requires **preventive enforcement** at the right boundary; denied-request observability only adds awareness and verification.

## 5. Security Invariants to Protect

> **DR-01 — Sourced denials:** Events identify the exact layer/PEP/PDP/control that decided, not just the final layer's HTTP status.

> **DR-02 — Trusted attribution:** Principal/tenant/workload comes from verified identities or is marked unknown/unverified; client claims are never used as audit truth.

> **DR-03 — No forbidden effects:** Denied requests produce zero denied privileged side effects, including DB mutations, jobs, payments, files/public exports, or webhooks.

> **DR-04 — Distinct outcomes:** `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, authn failures, quota rejections, and infrastructure errors are distinct in schemas and analysis.

> **DR-05 — Privacy-preserving evidence:** Never log tokens, passwords, full requests, document bodies, or raw PII merely due to denial; internal reasons are access-controlled too.

> **DR-06 — Cross-tenant isolation:** Denial searches, metrics, alerts, and exports never expose another tenant's resources or actors off-policy.

> **DR-07 — Coverage:** Critical enforcement points (APIs, GraphQL, workers, downloads, DB/storage/control planes) are observed, or gaps are documented with compensating controls.

> **DR-08 — Correlation without impersonation:** Request/trace/job/decision IDs have verified sources and length limits; client-chosen IDs are never treated as proof of rights.

> **DR-09 — Alert quality:** Metrics and alerts distinguish attacks, policy regressions, quota false positives, and dependency failures; never conclude solely from `403` counts.

> **DR-10 — Availability under flood:** Telemetry and collectors enforce bounded costs, retention, and backpressure without allowing denied-request logging DoS.

> **DR-11 — Audit integrity:** Investigative denial evidence resists tampering/deletion per threat model, with provenance/versioning and access auditing.

> **DR-12 — Fail secure:** PDP/PIP/logging failures never become Permits or fall back to logging raw secrets; sensitive actions follow audit durability contracts.

> **DR-13 — Policy-aware baselines:** Policy, membership, rollout, or tenant-mix shifts are evaluated against baselines and positive-control tests to avoid false alarms.

> **DR-14 — Lifecycle:** Denial events obey classification, purpose, retention, and legal-hold rules; log exports and backups are protected too.

> **DR-15 — Controlled response:** Alerts never automatically lock accounts, elevate privileges, or ban whole tenants without sufficient confidence and review.

> **DR-16 — Explainability with limits:** On-call can investigate via approved reason codes and correlations, while client responses reveal nothing aiding enumeration.

Tie each invariant to a **control owner, required evidence, observability tier, and tests**. For instance, DR-03 requires inspecting databases/queues/files after `403`, not just HTTP responses; DR-07 requires checking route inventories and non-bypassability tests rather than assuming safety from busy dashboards.

## 6. Separating Internal Decisions from Client Responses

Accurate denial analysis separates **authorization engine outcomes** from **protocol responses**:

| Authorization Outcome | Semantics | Enforcement Behavior | Desired Telemetry |
| --- | --- | --- | --- |
| `PERMIT` | Policy proves action is valid under current context | Proceed within scope, still checking state/transactions | May log Permit audit for sensitive actions |
| `DENY` | Explicit rule or combining result refuses permission | Do not execute action | `decision=DENY`, reason code, policy version |
| `INDETERMINATE` | Cannot conclude due to missing attributes / engine / dependency error | Block sensitive actions lacking proof; fail securely | `decision=INDETERMINATE`, dependency/condition |
| `NOT_APPLICABLE` | No matching rule or policy does not apply | Apply combining/default-deny contract; never auto-Permit | `decision=NOT_APPLICABLE`, default policy outcome |
| `CHALLENGE` | Needs stronger auth proof or step-up | Require login/MFA; do not finish action until satisfied | `outcome=CHALLENGE`, assurance requirement |
| `THROTTLED` | Capacity/quota refuses current request | `429/503` per contract; create no off-quota jobs | `decision=THROTTLED`, quota key type and limit class |

**Example 1:** Client calls a private API without a token. Authn gateway returns `401`. Never log `PDP_DENY` if the request never reached the PDP; emit `authentication.rejected` at the gateway.

**Example 2:** Valid token and role, yet user A requests document B. Domain PEP fetches the resource tenant from DB and receives `DENY`; it may return `403` or `404` to hide resource existence per contract. Internal telemetry logs `TENANT_SCOPE_MISMATCH` only to a protected sink; the client sees a generic message.

**Example 3:** PIP membership lookup times out. PDP returns `INDETERMINATE`, and the action is held/rejected. Do not bucket it under "user attempted unauthorized access," as the cause may be infrastructure failure. Even if the client receives `503`, emit `authorization.indeterminate`.

**Example 4:** User calls `GET /orders/42` for a nonexistent order. That is `RESOURCE_NOT_FOUND`, not an attack by default. When intentionally cloaking unauthorized objects with `404`, internal telemetry distinguishes **unauthorized access** from **nonexistent** without leaking that distinction via response, timing, or errors.

### Not "Every 4xx Is an Attack"

Expired password-reset tokens, frontend bugs omitting permissions, overly aggressive client retries, or recently removed memberships all generate bursts of `401/403/429`. Conversely, a careful bot scanning resources can spread requests slowly so total `403`s stay low. Detection needs **context, baselines, and multiple signals**.

## 7. Designing Event Schemas for Denied Requests

Choose **structured events** with versioned schemas, field allowlists, and classification-based access control. A clean event provides investigative power without logging raw requests:

```json
{
  "schemaVersion": 2,
  "eventType": "security.authorization.decision",
  "occurredAt": "2026-12-03T03:22:10.123Z",
  "receivedAt": "2026-12-03T03:22:10.154Z",
  "service": "document-api",
  "environment": "production",
  "enforcementPoint": "document-read-domain-pep",
  "decisionSource": "document-access-policy",
  "decisionId": "dec-opaque-971",
  "requestId": "req-server-opaque-103",
  "traceId": "trace-safe-opaque-18",
  "verifiedPrincipalRef": "subject-opaque-A7",
  "verifiedTenantRef": "tenant-opaque-A",
  "resourceType": "document",
  "resourceRef": "doc-opaque-731",
  "resourceTenantRef": "tenant-opaque-B",
  "action": "document.read",
  "decision": "DENY",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "policyId": "document-access",
  "policyVersion": "policy-v42",
  "httpStatus": 404,
  "elapsedMs": 12
}
```

In real systems, `resourceTenantRef` and opaque references can still **reveal customer relationships**. Restrict access to sensitive fields; operational indexes might carry only `crossTenant=true`, keeping full references inside separate Restricted security audits. This example **does not imply every request has a verified principal**: authn failures should set `principalState=UNVERIFIED` and omit principal fields rather than fabricating identities from inputs.

### Essential Fields

| Group | Fields | Trusted Source | Notes |
| --- | --- | --- | --- |
| **Event identity** | `eventId`, `schemaVersion`, `eventType`, `occurredAt` | SDK/logger + trusted clock | Supports dedup and event versioning |
| **Location** | `service`, `environment`, `enforcementPoint` | Workload identity / trusted deployment | Never take service names from client headers |
| **Request** | `requestId`, `traceId`, `jobId` | Trusted ingress/job registry | Validate external trace contexts |
| **Actor** | `principalState`, `verifiedPrincipalRef`, `workloadRef` | Authn verifier/IdP | Never log raw JWTs or self-declared usernames |
| **Scope** | `verifiedTenantRef`, `resourceType`, `resourceRef` | Verified membership + trusted resource registry | Mask/omit per classification |
| **Operation** | `action`, `routeTemplate`, `method` | API/domain registry | Route templates instead of full URLs |
| **Policy** | `decision`, `reasonCode`, `policyId`, `policyVersion` | Approved PDP/PEP policy | Reason code enum, no raw exceptions |
| **Response** | `httpStatus`, `edgeRuleId`, `rateLimitClass` | Post-enforcement response/edge | May differ from internal decision |
| **Timing** | `elapsedMs`, `receivedAt`, `dependencyState` | Trusted clock/telemetry | Used for outages/latency |

Never cram everything into one event shape. **Authn denials** usually lack verified resources; **edge WAF blocks** lack verified principals; **worker denials** carry job/workload instead of HTTP status. Define a **schema family** sharing common fields rather than forcing dozens of `null` fields onto one payload.

### Fields Forbidden by Default

`authorizationHeader`, `cookie`, `password`, `rawJwt`, `rawRequestBody`, `fullUrl`, `documentBody`, `queryWithPII`, `providerRawError`, `dbCredentials`, and signed bearer URLs do not belong in security denial events. If deeper investigation is needed, build a separate **purpose-bound access-controlled evidence workflow**.

## 8. Sources of Truth for Principal, Tenant, Action, and Resource

A denial event can be valid JSON yet **factually false** if populated from attacker-controlled inputs.

### Unauthenticated Actors

When a token has a bad signature or is expired, never log `principalId` from the decoded payload as verified identity. Emit:

```json
{
  "eventType": "security.authentication.rejected",
  "principalState": "UNVERIFIED",
  "reasonCode": "INVALID_TOKEN",
  "routeTemplate": "/api/orders/:id",
  "requestId": "req-server-opaque-22"
}
```

If a `subjectHint` from an unverified token is kept for detection, **mark it untrusted and protect it separately**—never use it to lock accounts or conclude who acted. Many systems need not store such hints at all.

### Authenticated Actors

Principal and session assurance come from **token/session validation**, while tenant membership/role scopes come from authoritative sources per contract. A user may be a manager in tenant A yet a viewer in tenant B; events should not log `role=manager` without tenant scope.

### Trusted Resources

Resource ownership, classification, project, or tenant scope must come from the **database/resource registry** or a suitable trusted source. A `resourceTenantRef` in the request body could be forged by an attacker to trigger alerts under another tenant.

### Operations and Policies

The action `invoice.approve` must come from the actual invoked route/domain handler, not a caller-supplied string claiming permissions. Policy ID/version comes from the PDP/approved policy registry. If the PEP applies default deny on `NOT_APPLICABLE`, telemetry must distinguish `DEFAULT_DENY` from an explicit deny rule.

### Minimizing Data While Preserving Utility

Instead of logging raw emails or document names, use **backend-issued opaque audit refs**, `resourceType`, `isCrossTenant`, `principalState`, `reasonCode`, and `policyVersion`. When investigators legitimately need real identities, resolve them in a separately authorized mapping tool with query auditing.

## 9. Reason Codes: Explainable Without Leaking Internal Policies

A generic `Forbidden` leaves on-call guessing. Conversely, a client error saying `"document 731 belongs to tenant B and you lack role finance-admin"` aids attacker enumeration and exposes tenant relationships.

### Sample Reason Taxonomy

| Category | Internal Reason Code | Monitoring Interpretation |
| --- | --- | --- |
| Authentication | `MISSING_CREDENTIAL`, `INVALID_SIGNATURE`, `SESSION_EXPIRED` | Separates bot traffic, expired sessions, and verifier bugs |
| Authentication assurance | `STEP_UP_REQUIRED`, `MFA_NOT_SATISFIED` | User needs stronger proof, not inherently an attack |
| Authorization | `ACTION_NOT_GRANTED`, `TENANT_SCOPE_MISMATCH`, `RESOURCE_POLICY_DENY` | Missing permissions, boundary mismatch, or explicit deny |
| Business constraints | `INVALID_RESOURCE_STATE`, `SO_DUTIES_CONFLICT` | Policy/transaction preconditions unmet |
| Rate/admission | `TENANT_QUOTA_EXCEEDED`, `SOURCE_RATE_LIMIT`, `CAPACITY_REJECTED` | Overload, abuse, or false positives |
| Edge | `WAF_RULE_BLOCK`, `NETWORK_POLICY_REJECTED` | Edge layer blocked prior to application |
| Unknown/failed | `PDP_TIMEOUT`, `ATTRIBUTE_MISSING`, `POLICY_VERSION_UNAVAILABLE` | Authorization inconclusive; avoid blaming malicious access |
| Unmatched policy | `DEFAULT_DENY_NO_APPLICABLE_RULE` | Policy coverage/deployment needs review |

**Use stable enums** with internal documentation linking each code to owners, response mappings, severity, and retention. Never dump raw `error.message` or stack traces into `reasonCode`; dependencies can embed PII or secrets inside error text.

### Separating Public and Private Reasons

```text
Client:
  404 Not Found
  message = "Resource unavailable"
  requestId = "req-server-opaque-103"

Restricted security event:
  action = document.read
  decision = DENY
  reasonCode = TENANT_SCOPE_MISMATCH
  policyVersion = policy-v42
```

Do not blindly return `404` everywhere; select response mappings per threat model and API contract. When cloaking, test **timing, response shape, cache behavior, and search metadata** so cloaking holds beyond HTTP status alone.

## 10. Correlation: Request → Decision → Side Effects → Audit

A request can cross gateway, identity middleware, domain PEP, PDP, databases, queues, and workers. Investigations need linked events without **delegating authority to a trace ID or trusting attacker-supplied correlations**.

```mermaid
sequenceDiagram
    actor U as User
    participant G as Gateway
    participant A as API/PEP
    participant P as PDP/PIP
    participant J as Job registry
    participant W as Worker PEP
    participant O as Observability sink
    U->>G: Request + external headers
    G->>G: Validate token/correlation; issue trusted requestId
    G->>A: Verified/normalized context
    A->>P: Authorize principal/action/resource
    P-->>A: Decision + policy version + decisionId
    A->>O: Domain decision event (safe fields)
    alt Deny or Indeterminate
        A-->>U: Rejected response
        A->>O: Result + no-effect evidence
    else Permit
        A->>J: Create scoped job if business permits
        J->>W: Job ID
        W->>P: Recheck/verify scoped grant
        W->>O: Worker decision event
    end
```

### Correlation ID Principles

- **Server-generated or server-validated**: external request IDs and trace contexts must pass format, size, and trust validation.
- **Not a credential**: knowing `requestId` does not grant access to read logs or fetch data.
- **Bounded cardinality/length**: never put arbitrary user strings into metric labels.
- **Distinguish sources**: `ingressRequestId`, `pdpDecisionId`, `jobId`, and `eventId` play separate roles.
- **Replay resistance/deduplication**: a request may retry or emit multiple denial events; `eventId` handles dedup without implying business idempotency.
- **Never rely solely on absolute clocks**: event clocks can skew; use `occurredAt` + `ingestedAt`, sequences, and correlations for analysis.

**A shared `traceId` does not prove two events share the same principal or permissions.** When a worker processes delayed or replayed messages, verify the job registry and action scope rather than authorizing via `traceId`.

## 11. TypeScript Example: Emitting Events from Real PEP Outcomes

The example below illustrates a **design contract** only. `VerifiedSession`, `ResourceRepository`, `PolicyDecisionService`, and `AuditSink` require real implementations; never treat compile-time types as runtime proof.

```ts
type DecisionKind =
  | "PERMIT"
  | "DENY"
  | "INDETERMINATE"
  | "NOT_APPLICABLE";

type VerifiedSession = Readonly<{
  principalId: string;
  auditRef: string;
  tenantId: string;
  tenantAuditRef: string;
  assurance: "STANDARD" | "STRONG";
}>;

type TrustedDocument = Readonly<{
  id: string;
  auditRef: string;
  tenantId: string;
  resourceTenantAuditRef: string;
  classification: "INTERNAL" | "RESTRICTED";
  version: number;
}>;

type PolicyDecision = Readonly<{
  kind: DecisionKind;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
  decisionId: string;
}>;

type DenialEvent = Readonly<{
  schemaVersion: 2;
  eventType: "security.authorization.decision";
  service: "document-api";
  enforcementPoint: "document-read-domain-pep";
  requestId: string;
  verifiedPrincipalRef: string;
  verifiedTenantRef: string;
  resourceType: "document";
  resourceRef: string;
  action: "document.read";
  decision: "DENY" | "INDETERMINATE" | "NOT_APPLICABLE";
  reasonCode: string;
  decisionId: string;
  policyVersion: string;
}>;

function buildDenialEvent(input: {
  session: VerifiedSession;
  document: TrustedDocument;
  decision: PolicyDecision;
  requestId: string;
}): DenialEvent | undefined {
  if (input.decision.kind === "PERMIT") return undefined;
  return {
    schemaVersion: 2,
    eventType: "security.authorization.decision",
    service: "document-api",
    enforcementPoint: "document-read-domain-pep",
    requestId: input.requestId,
    verifiedPrincipalRef: input.session.auditRef,
    verifiedTenantRef: input.session.tenantAuditRef,
    resourceType: "document",
    resourceRef: input.document.auditRef,
    action: "document.read",
    decision: input.decision.kind,
    reasonCode: input.decision.reasonCode,
    decisionId: input.decision.decisionId,
    policyVersion: input.decision.policyVersion
  };
}
```

### Usage at the Domain Boundary

```ts
async function readDocument(
  session: VerifiedSession,
  documentId: string,
  trustedRequestId: string
): Promise<ReadResult> {
  const document = await documents.findForAuthorization(documentId);
  if (!document) {
    await securityEvents.emitSafe({
      eventType: "resource.lookup.not_found",
      requestId: trustedRequestId,
      actorRef: session.auditRef,
      resourceType: "document"
    });
    return { kind: "NOT_FOUND" };
  }

  const decision = await policy.evaluate({
    verifiedSubject: session,
    action: "document.read",
    trustedResource: document,
    environment: { assurance: session.assurance }
  });

  if (decision.kind !== "PERMIT") {
    const event = buildDenialEvent({
      session, document, decision, requestId: trustedRequestId
    });
    if (event) await securityEvents.emitSafe(event);
    return { kind: "NOT_AVAILABLE" };
  }

  // Still requires properly scoped data access and output filtering beyond the PEP above.
  return documents.readAuthorizedProjection(session, document);
}
```

**Do not copy verbatim as production code.** To fail securely if `policy.evaluate` throws or times out, wrap it in an error boundary emitting a safe `INDETERMINATE` **without reading the document**; this snippet only shows the engine returning a decision. `findForAuthorization` may need a tenant-scoped lookup to avoid creating an object-existence oracle. `emitSafe` also needs an explicit **durability/failure policy**: for mandatory audits, never silently proceed while dropping the event; for non-mandatory logs, bounded buffers may apply. Client-facing `NOT_AVAILABLE` must map per API contract without revealing tenant mismatch reasons.

### Event Builder Design Review

A free-form `string` `reasonCode` could embed tokens/PII from `error.message`. Production should enforce an **approved union/enum** with runtime validation. Similarly, `auditRef` must be log-safe—never an email or document title. Tests must prove zero unauthorized side effects **even when the event sink fails**.

## 12. Authentication Denials: Session Expiry, Credential Abuse, and Verification Errors

A surge in `401`s can stem from **login flow changes, mass token expiry, JWKS/issuer faults, clock skew, broken frontend token refresh**, or automated credential attacks. Never lump them all into one `"brute-force"` alarm.

### Useful Signals

| Signal | Source | Cautious Interpretation |
| --- | --- | --- |
| `MISSING_CREDENTIAL` on private endpoints | Gateway/authn | Could be bots, client misconfig, or unauthenticated users |
| `INVALID_SIGNATURE` | JWT verifier | Forged tokens or out-of-sync issuer/key config |
| `EXPIRED_SESSION` | Authn/session | Often spikes after rollouts; not automatically an attack |
| `UNKNOWN_ISSUER/AUDIENCE` | Token verifier | Misconfiguration or tokens from another environment |
| `MFA_STEP_UP_REQUIRED` | Authn/authorization | Legitimate challenge; not malicious Deny by default |
| `ACCOUNT_DISABLED` | Trusted identity store | Offboarding or attempts to reuse revoked accounts |
| `IDP_TIMEOUT` | Identity dependency | Availability issue, not missing user permission |

### Avoid Creating Account Enumeration

Never return to clients—or log into broad support logs—messages like **"email X exists but password is wrong"** if the threat model requires anti-enumeration. Restricted security audits may retain finer reasons for incident analysts under strict privacy classification and access control.

### Auto-Lockout Can Also Be Weaponized

An attacker can generate failed logins against a victim's account to trigger lockouts. If alerting auto-disables accounts after N denied requests without assessing trust/confidence, it becomes an **availability attack vector**. Consider progressive throttling, anomaly scoring, step-up challenges, and scoped review; test legitimate users behind shared NATs.

## 13. Authorization Denials: Object, Field, Tenant, State, and SoD

Authorization Denys should be categorized **by action/resource and cause**, not roles alone:

- **Action not granted:** user can view invoices but lacks `invoice.approve`.
- **Tenant mismatch:** valid principal in A, resource in B.
- **Object relationship:** user in same tenant, yet not project member or owner per policy.
- **Field classification:** allowed to read summary, denied bank details.
- **Resource state:** invoice is `PAID`, cannot be approved again.
- **Separation of duties:** creator cannot approve their own transaction.
- **Step-up assurance:** user lacks strong auth for a high-risk action.
- **Explicit deny:** legal hold or protective rule overrides general Permits.
- **Missing essential attributes:** cannot evaluate rights; emit `INDETERMINATE`, never silently Permit.

### Analyzing by Action and Resource Class

`GET /documents/:id` returns the same 403 across many documents. Dashboards should group by `action=document.read`, `resourceType=document`, `policyVersion`, `reasonCode`, and appropriate `tenantScope`. Never make `documentId` a metric label, avoiding **cardinality explosion and metadata leakage**.

### Field-Level Denials

GraphQL resolvers can return partial `data` with `errors` showing denied fields while HTTP status stays `200`. Filtering solely on HTTP 403 misses these denials completely. Collect telemetry from **resolver/domain PEPs**, without logging full GraphQL query variables if they carry PII.

### Cross-Tenant Denials Need Minimal Data

To spot cross-tenant probing trends, `cross_tenant_denial_total` needs only action, service, region, and policy version. Investigating a specific actor or tenant uses Restricted security audits with opaque references and narrow read rights. Never expose Tenant B into events visible to Tenant A support.

## 14. Edge, WAF, and Rate-Limit Denials: Do Not Conflate with the PDP

WAFs and rate limiters reject requests before service authentication. They typically see **network/source** traits rather than verified users, carrying different certainty.

### WAF/Network Blocks

Events should capture `edgeRuleId`, `ruleVersion`, `routeClass`, `action=BLOCK/CHALLENGE`, `sourceZone`, or permitted network fields. A buggy WAF rule can block large numbers of legitimate users. Correlate **rising blocks** against **business journey success, challenge solve rates, false-positive reports, and rule rollouts**.

### Rate Limits

```text
throttle.signal:
  enforcementPoint: api-admission
  quotaKeyType: verified-tenant-and-action
  actionClass: report.export
  decision: THROTTLED
  budgetProfile: bulk-low-priority
  reasonCode: TENANT_QUOTA_EXCEEDED
```

Never put raw keys or IPs into default metric labels. `quotaKeyType` describes how quotas apply; storing specific principals/IPs for abuse investigations must go through protected security audits.

### Anti-Pattern: Reading Tenant from Headers for Quotas and Logs

If an attacker sends `X-Tenant-ID=B` and the system charges Tenant B's quota and alerts on B, denial telemetry becomes a **weapon for disruption or misattribution**. Quotas must bind to verified principal/tenant memberships and resource scopes, or clearly trust-labeled network-level signals at the edge.

### `429` Needs Positive Controls Too

Under overload, systems shed requests to protect capacity. Yet if `429` spikes on login while legitimate NAT users are blocked, that is an **availability/security regression**. Track `rate-limited legitimate journeys` or properly sourced false-positive indicators rather than treating all throttles as wins.

## 15. Async Denials and the "Zero Unauthorized Side Effects" Requirement

In event-driven architectures, an API can return `202 Accepted` only for a worker to discover later that grants are missing, memberships were revoked, or resource state changed. That is still a **denied action**, invisible in the initial HTTP status.

### Illustrative Flow

```mermaid
flowchart TD
    API["API: verified request + initial authorization"] --> JOB[("Trusted job registry")]
    JOB --> Q["Queue message: job ID"]
    Q --> W["Worker PEP: recheck or scoped grant verification"]
    W --> D{"Current decision?"}
    D -->|"PERMIT + state valid"| EFFECT["Conditional side effect + audit"]
    D -->|"DENY"| REJ["Rejected job + safe denial event"]
    D -->|"INDETERMINATE"| HOLD["Hold/retry by policy + operational event"]
    REJ --> AUDIT[("Security event / status")]
    HOLD --> AUDIT
    EFFECT --> AUDIT
```

### Three Distinct Outcomes

1. **True Deny:** job belongs to another tenant, grant mismatches action, user lost permission, or resource is on legal hold. Worker executes nothing.
2. **Indeterminate:** PIP timeout, policy version unavailable. Worker executes no sensitive action, holding/retrying within bounds and deadlines.
3. **Stale business request:** initial authorization was valid, yet resource state changed. Worker rejects on state/version, not necessarily a security attack.

### Observe the Exact Timestamps

Events can record `requestAcceptedAt`, `jobCreatedAt`, `decisionAt`, `jobAge`, `attemptNumber`, `grantVersion`, and `policyVersion` as needed. If an actor loses rights after creating a job, policy must state whether the worker **must recheck or may honor a valid short-lived grant**; observability alone cannot decide legality.

### No-Side-Effect Proof

A unit test asserting the worker returns `REJECTED` is insufficient. Verify **DB state, payment providers, object storage, outbound emails/webhooks, downstream messages, and the job registry** show zero unauthorized effects. Retries/redeliveries must never execute a previously Denied job unless a **newly scoped valid decision** exists per workflow.

## 16. Metrics: Count Accurately While Avoiding Cardinality and PII

Metrics excel at spotting trends across **service/action/reason/policy version**, not storing full evidence on individual people or resources.

### Recommended Measurements

| Conceptual Name | Purpose | Notes |
| --- | --- | --- |
| `authn_rejections_total` | Count rejected authn by reason group | Invalid tokens and expired sessions have different causes |
| `authz_decisions_total` | Count Permit/Deny/Indeterminate by service/action/policy | One request can produce multiple decisions |
| `edge_blocks_total` | Track WAF/network blocks/challenges by rule class | Actor is unverified on early blocks |
| `admission_rejections_total` | Rate/overload rejections by action class | Tie to legitimate-user SLOs |
| `policy_evaluation_duration_seconds` | Measure PDP/PEP latency | p95/p99 critical when slow policies hurt availability |
| `pdp_failures_total` | Timeouts, missing data, unavailable versions | Never mix with policy Deny |
| `security_event_ingest_failures_total` | Reveal collector/schema errors | Missing logs do not mean zero attacks |
| `critical_actions_without_audit_total` | Flag audit-durability breaches if measurable | Urgent signal for protected actions |
| `denied_job_effect_violations_total` | Flag post-denial side effects in tests/reconciliation | Expected to be 0; high-severity failure |
| `legitimate_journey_success_ratio` | Evaluate false positives from authz/rate changes | Requires clear eligible-traffic definition |

### Metric Labels Must Have Bounded Cardinality

```text
# Illustrative metric format; not actual vendor output.
authz_decisions_total{
  service="document-api",
  action="document.read",
  decision="DENY",
  reason_group="TENANT_SCOPE",
  policy_version="v42"
} 128
```

Avoid `userId`, `email`, `documentId`, `fullUrl`, `traceId`, raw IP, or sensitive/high-cardinality tenant names as labels. If teams want per-tenant alerts, use **bounded tenant tiers/cohorts** in aggregated metrics plus an access-controlled event/audit store for drill-down—or add tenant labels **only after reviewing cardinality, access, privacy, and contracts**, never by default.

### Multiple Decisions per Request

A GraphQL request can evaluate root permissions, 20 object resolvers, and multiple field checks. Dividing total `DENY` events by HTTP requests can exceed **100%**. Define units clearly:

- **Per-request denial ratio:** how many valid requests hit at least one denial?
- **Per-policy-evaluation denial ratio:** how many policy evaluations returned Deny?
- **Per-user-journey impact:** how many legitimate users failed to finish their journey?
- **Per-action outcome:** how many `invoice.approve` attempts were denied per unique business attempt?

Each serves a distinct purpose—**never mix denominators** or compare services instrumented differently.

## 17. Dashboards by Root-Cause Group, Not Total `403`

A helpful dashboard answers four questions: **what was blocked, where, why, and who was impacted**.

### Suggested Layout

| View | Metrics / Classifications | Question |
| --- | --- | --- |
| **Executive / service health** | Eligible journey success, denied legitimate actions, PDP uptime | Are permission errors blocking legitimate users? |
| **Authn** | Missing/expired/invalid credentials, issuer/verifier failures | Login attack or client/IdP regression? |
| **Authz** | Denys by action/resource class/reason/policy version | Which rule, tenant scope, or change spiked denials? |
| **Edge/admission** | WAF blocks, throttles, rule rollouts, challenge success | Which rule blocks heavily, and are there false positives? |
| **Async** | Job `DENY/INDETERMINATE`, age, retries/replays | Are workers denying post-`202` or holding jobs? |
| **Evidence quality** | Missing required fields, ingest delay/drops, audit sink availability | Is there enough evidence to investigate? |
| **Security anomalies** | Cross-tenant attempts, protected admin actions, odd object patterns | Signs of permission probing or abuse? |

### Access-Controlled Drill-Down

Summary dashboards show `reason_group=TENANT_SCOPE`, `action=document.read`, and denial counts. Clicking a specific request triggers **identity/case-based authorization** to query `actorRef`, `resourceRef`, and `decisionId` in the security audit store. Operators cannot view another tenant's data simply by viewing summary charts.

### Caution with "Top Offending Users"

A "top users with DENY" panel can leak identities, behavior, or falsely blame legitimate users. Moreover, authn failure principals are usually **unverified**. Name panels accurately—e.g., **"principals with highest denied actions (verified)"**—separate **unverified sources**, and restrict panels to appropriate permission tiers.

## 18. Baselines, Seasonality, and Deployment Context

Detecting abnormal denials requires comparing against **baselines** rather than hard-coding `"over 100/hour = attack"`. Systems exhibit seasonality, flash sales, business hours, batch jobs, endpoint changes, and policy rollouts.

### Variables Shaping Baselines

- Overall traffic shifts, client releases, and usage patterns.
- Changes in user/tenant counts or role distributions.
- Changes to policy versions, PIP sources, IAM/DB permissions, and auth SDKs.
- Token refresh windows or synchronized session expirations.
- Quota/WAF rule updates or CDN routing changes.
- Increasing the number of fields/objects checked per request.
- Dependency issues like IdP/PDP timeouts or stale DB reads.
- Schema/collector changes causing dropped or duplicated events.

### Measuring Deviations

Start by **comparing Deny/Permit ratios per action across multiple windows**, marking deployment times, and checking **eligible success** and **latency**. Larger systems may use rolling baselines or seasonal models. No single algorithm fits every product: **validate models against real incidents and false positives**, never treating anomaly scores as objective truth.

### Denominators and Sampling Consistency

`denyRatio = denyDecisions / policyEvaluations` is valid only when **numerator and denominator share the same collection mechanism**. If Denys are logged at 100% while Permits are sampled at 1%, log-derived ratios are severely skewed. Emit **aggregated metrics at evaluation points**, or document sampling policies and apply bounded estimation where appropriate. Mandatory audits must never be arbitrarily sampled for math convenience.

### Time Dimensions

Compare **5 minutes, 1 hour, and 24 hours** (or SLO-aligned windows) to catch both short bursts and sustained regressions. Annotate **policy rollout markers and config versions** so post-deploy denial spikes link to evidence rather than prematurely blaming attackers.

## 19. Detection Patterns: From Indicators to Hypotheses

Write detection rules as **hypotheses to verify**, never declaring `"malicious actor"` from one isolated indicator.

| Indicator | Hypothesis | Corroborating Data |
| --- | --- | --- |
| Many `TENANT_SCOPE_MISMATCH` across many resource IDs | Cross-tenant object probing / client bug | Verified principal, action, rate, target cardinality, client release |
| `ACTION_NOT_GRANTED` spikes after policy deploy | Policy regression or altered role mapping | Policy diff, PIP version, eligible success, rollback |
| Periodic `SESSION_EXPIRED` spikes | Broken token-refresh flow or bulk expiry | Issuer, client version, login success, clock skew |
| `INVALID_SIGNATURE` from many sources | Credential abuse or issuer/key mismatch | Issuer/JWKS deploy, edge signals, verifier errors |
| `MFA_STEP_UP_REQUIRED` rises | New action requires strong auth or users lack flow | UI completion, policy rollout, user journey |
| `TENANT_QUOTA_EXCEEDED` rises on exports | Bulk workload/abuse or overly tight quota | Approved per-tenant workload, queue age, zero side effects |
| `PDP_TIMEOUT` spikes across actions | PDP/PIP/network outage | Dependency latency/errors, circuit states, policy version |
| After-hours admin action Denied | Out-of-process attempt or operator using wrong account | Verified workload/user, change ticket, maintenance window |
| `429` spikes for users behind shared NAT | False positives | User reports, source mix, device/login success, challenge outcomes |
| `DENY` vanishes abnormally on sensitive route | PEP bypass, telemetry loss, or client stopped calling | Synthetic Deny tests, route inventory, collector health |

### Considering "Low and Slow"

Attackers may space requests thinly, rotate sources, and vary actions. Per-minute thresholds miss them. Consider **distinct target resources, action sequences, identity/context anomalies, and business journeys** over approved windows. Still, never hoard raw PII or track individuals indefinitely solely to boost detection; uphold data minimization and access bounds.

### Prevent Detection from Becoming a Side Channel

If alerts or responses behave differently depending on whether a resource exists, attackers can probe existence. Incident responses, adaptive throttling, and policy challenges require **evaluated response behavior** so timing, headers, or distinct quotas never leak tenant/resource metadata.

## 20. Alert Engineering: Severity, Dedup, Routing, and Human Review

A useful alert states **what is abnormal, who is impacted, what evidence exists, and who handles it**. If every `403` fires an alert, on-call drowns and misses real regressions.

### Suggested Alert Matrix

| Signal | Relative Severity | Routing | What to Avoid |
| --- | --- | --- | --- |
| Normal policy-compliant `DENY` | Informational / metric | Periodic dashboard | Paging on-call per event |
| Valid SLO drops after rollout, `403` rises | High when widespread | Service owner + policy owner | Disabling authz to recover |
| Widespread `PDP_TIMEOUT`, private actions held | High by criticality | Identity/security + platform on-call | Blaming attackers and locking users |
| Unusual cross-tenant probing | Triage by confidence | Security analyst | Concluding malicious user from one event |
| `DENY` followed by unauthorized side effect | Critical | Security incident + service owner | Waiting for a threshold count before alerting |
| Denial telemetry lost on protected route | High due to missing control evidence | Service/security engineering | Interpreting 0 Denys as safe |
| `429` rises while user journeys stay healthy | Review / capacity signal | API/SRE owner | Paging security without context |

### Responsible Noise Reduction

- Deduplicate events belonging to the **same request/decision/incident window**.
- Group alerts by service/action/reason/policy version, never by individual raw IP or document ID.
- Use rate-limited notifications and incident correlation while keeping required audit events intact.
- Allow **time-bound silences with owner, reason, and audit**, never muting a source globally.
- Separate **detection confidence** from **impact severity**.
- For high-sensitivity rights like `admin.policy.change`, a single event can be critical if paired with unauthorized effects.

### Automated Responses Must Bound Blast Radius

Never auto-lock accounts or entire tenants solely on spikes of `401/403`, since attackers can trigger Denys to DoS victims. If using adaptive blocking, enforce **trusted attribution, multiple signals, TTLs, exception workflows, auditing, and false-positive tests**. Often the safer path is **controlled step-up challenges / rate limits** or requiring human review before broad actions.

## 21. Data Minimization: Denial Events Can Still Leak Permissions and Identities

Security telemetry is often treated as mere technical data, yet a denial event reveals **who is interested in which document, which resources exist, tenant memberships, which policy protects an action, and when users are active**.

### Risks from Reason Codes and Resource IDs

```text
Do not log in broadly shared operational logs:
  userEmail = user@company.example
  requestedResource = /patients/records/742
  ownerTenantName = Hospital-B
  decision = DENY
  reason = "record is protected by emergency break-glass policy"

Safe to emit in operational metrics:
  service = medical-record-api
  action = record.read
  reasonGroup = ACCESS_SCOPE
  decision = DENY
  count += 1

Restricted audit under approved case access:
  verifiedActorRef + opaqueResourceRef + policyVersion + decisionId
```

These domains/emails are fictional examples, not real data. Even inside Restricted audits, enforce **retention, access reviews, and export controls** per classification. Never log raw headers/cookies/bodies on Deny—attackers can deliberately send secrets or PII inside inputs to poison logs.

### Data Classification per Stage

| Stage | Minimum Content | Controls |
| --- | --- | --- |
| Application PEP | Action, decision, reason enum, verified refs | Field allowlist, runtime schema validation |
| Gateway/WAF | Rule class, route template, trust level, block outcome | Restrict raw IPs/headers per purpose |
| Collector | Envelope, source workload identity, validated event | Authenticated transport, field scrubbing, source attribution |
| Aggregated metrics | Bounded labels, counts/latencies | Never store raw resource/user IDs |
| Restricted audit | Scoped refs, policy version, decision evidence | IAM, encryption, retention, query auditing |
| Alert channel | Summary, severity, owner, authorized link | Never copy tokens/PII/tenant resource details |
| Incident export | Case/purpose field projection, expiry | Approval, private storage, audit, cleanup |

### Pseudonymous Data Can Still Be Sensitive

`principalRef` and `resourceRef` allow linking events over time. Where mappings exist, they can re-identify individuals. HMAC/tokenization reduces dictionary guessing when keys/maps are protected, yet does not render data anonymous. Consider **tenant/purpose-scoped pseudonyms**, lifetimes, and justified investigative lookup conditions.

### User-Facing Errors Should Reveal Less Than Internal Decisions

A tenant-mismatch Deny needs an internal reason, while the client does not need the owner tenant's name or policy expression. Returning minimal info prevents enumeration; ensure **consistent response classes, timing, and caching** per threat model when cloaking existence.

## 22. Protecting the Event Pipeline, IAM, Log Access, and Retention

Denied-request telemetry is a **security data plane** and an **attack target**: adversaries may try dropping events, forging events, or reading user data from audits.

### Separation of Duties

| Principal | Least Privilege | Excluded by Default |
| --- | --- | --- |
| **API/gateway producer** | Submit events under verified source/service | Query/export all audits, modify collector/sink |
| **Collector/ingestion worker** | Validate, route/write to matching index | Assume policy-admin, bulk decrypt archive |
| **Service on-call** | View aggregates and events within service/ticket/window | Read identities/resource refs across all tenants |
| **Security investigator** | Query Restricted audits per case/approval | Unlimited exports or disabling audits |
| **Policy owner** | Review/deploy approved policies | Alter security event history |
| **Log pipeline admin** | Update schema/collector configs with review | Grant self plaintext data without task need |
| **Retention/key custodian** | Manage lifecycle/keys per duty | Arbitrarily search/query all events |
| **Auditor** | View audit-of-audit and appropriate evidence | Modify/delete events under verification |

### Controls Along the Data Path

1. **Source provenance:** workload identity, signatures, or appropriate source auth; distrust user-sent `service` strings.
2. **Transport:** TLS/mTLS or authenticated channels to verified collectors; restrict forwarding endpoints.
3. **Storage:** private by default, encryption at rest, key management, and permission boundaries by environment/tenant/classification.
4. **Query:** ABAC/RBAC by purpose/service/tenant/time/field; direct APIs cannot bypass UI filters.
5. **Export:** dedicated action, byte/row limits, recipient, destination, and TTL; avoid indefinite signed URLs.
6. **Retention:** appropriate lifespans for operational aggregates, dedicated schedules/holds for Restricted audits; archives/backups remain in scope.
7. **Change management:** reviews, policy diffs, and audits for schema/alert/sampling/collector/retention/IAM/KMS changes.
8. **Audit-of-audit:** queries, exports, and logging config changes recorded in an independent trust domain so actors cannot hide their own tracks.

### Do Not Retain Unauthorized Events Longer Than Needed

Even denied events carry sensitive behavioral data. Indefinite retention rarely helps investigations; base retention on **purpose, incident scenarios, legal/contractual obligations, and operational capacity**. Some events require legal holds; others need only aggregates. Deletion policies must cover **indexes, cold archives, DLQs, snapshots, and prior exports**.

## 23. Observability Reliability: Lost Events, Duplicates, and Clock Skew

If the collector disconnects while denial traffic spikes and dashboards fall to 0, on-call may **assume attacks stopped**. Measure **relative completeness and pipeline lag**.

### Faults to Detect

| Fault | Observable Impact | Proposed Protection |
| --- | --- | --- |
| **Collector outage** | Events never reach index | Safe bounded buffers, ingest health, data-loss alerts |
| **Schema mismatch** | Unknown fields/events dropped | Versioned schemas, safe quarantine, reject counters |
| **Network partition** | Delayed/out-of-order ingestion | `occurredAt` vs. `receivedAt`, lag metrics |
| **Duplicate delivery** | Artificially inflated Deny counts | Event IDs, windowed dedup where appropriate |
| **Skewed sampling** | Distorted Deny/Permit ratios | Source metric counters, explicit sampling contracts |
| **Clock skew** | Out-of-order timelines, event before creation | Monotonic contexts/sequences and clock sync |
| **Log flooding** | Full queues/disks, SIEM cost spikes, lost critical events | Bounded payloads, rate/priority limits, saturation monitoring |
| **Tampered audits** | Replaced/deleted evidence | Protected append-only / tamper-evidence per threat model |
| **Uninstrumented source** | False 0 Denys | Route inventories, synthetic negative authz probes |
| **PDP timeout** | No decision from engine | PEP error boundary emits safe `INDETERMINATE` event |

### Separating Decision Events from Outcome Events

The PDP may evaluate a rule and return `DENY`, yet the PEP hits another error or misexecutes. For sensitive actions, emit both a **PDP decision event** and a **PEP enforcement outcome** sharing `decisionId`. This detects **enforcement mismatches**. Still, never double-count metrics by treating both events as separate requests.

### Audit Durability Is a Business Decision

For low-risk public features, losing debug telemetry may be acceptable. For sensitive actions needing mandatory proof (like admin role changes), enforce **durable audits/outboxes/transactional records or holds** per policy. Never let `logger.emit` fail and still return success as if audited when evidence is required—nor halt every public request just because a dashboard broke.

### Never Dump Raw Logs When Failing

An anti-pattern is `if (collectorOffline) dumpFullRequestToStdout()`. During an attack overloading the collector, this spreads **tokens, PII, and document bodies** into node logs. Fallbacks must use **safe event projections**, bounded buffers, and explicit scope without downgrading data classification during outages.

## 24. Case Study: 40x Spike in Denied Requests After Multi-Tenant SaaS Rollout

### 24.1. Context

A document and billing SaaS serves tenants **Alpha**, **Beta**, and **Gamma**, with `IdentityAPI`, `DocumentAPI`, `InvoiceAPI`, a GraphQL gateway, `ExportWorker`, policy service, resource DB, and security event collector. Operations has an `HTTP_4XX_TOTAL` dashboard and an alert when `403` crosses a fixed threshold.

A release changes tenant role bindings and adds an `invoice.approve` rule. Afterward, simulated `403` counts jump roughly 40x:

1. **Policy regression:** `finance-approver` for a valid tenant was mis-mapped to `finance-viewer`.
2. **User abuse:** an Alpha principal probes many Beta document IDs.
3. **PDP instability:** PIP times out intermittently, yet the API mislogs every `INDETERMINATE` as `DENY`.
4. **Rate-limit false positives:** Beta employees behind shared NAT hit per-IP login limits.
5. **Invisible GraphQL denials:** resolvers return field errors while HTTP status stays `200`.
6. **Async exports:** API returns `202`, then worker finds expired grants without emitting `worker.authorization.denied`.
7. **Spoofable attribution:** gateway logs tenant from client `X-Tenant-ID`, misattributing alerts.
8. **Telemetry loss:** collector falls behind during error spikes; dashboard totals look artificially low.
9. **Client-facing leakage:** `403` body text names the actual document-owner tenant.
10. **Reaction DoS:** automated response prepares to lock every account with high `403` counts regardless of policy bugs.

### 24.2. Why One Dashboard Is Insufficient

One team looking only at `403_total` might assume all traffic is an attack and **lock legitimate users**. Another assumes a deploy bug and misses **real cross-tenant enumeration**. Equating `INDETERMINATE` with `DENY` hides PIP outages. Counting only HTTP codes misses GraphQL/workers. Self-declared attribution blames the wrong tenant.

### 24.3. Target Journeys and Policies

| Journey | Valid Condition | What to Observe on Denial |
| --- | --- | --- |
| Beta login | Identity verifier healthy, valid creds/session | Authn rejection class, quotas, IdP health, false positives |
| Alpha doc read | Valid principal/membership and object policy | Tenant/relationship/classification reason, no owner leak |
| Beta invoice approve | Valid role/limit/SoD/state/assurance | Policy version, verified actor, action, state/assurance reason |
| Create export | Scoped grant and quota | API admission + job registry, no unauthorized public files |
| Worker completes export | Active grant or contract recheck | Worker decision/time/attempt, no-side-effect evidence |
| Support queries audit | Valid case/grant, tenant/time scope | Log-access decision and export audit |

### 24.4. Target Architecture

```mermaid
flowchart TD
    WEB["Clients / edge traffic"] --> G["Gateway: trusted correlation + WAF/rate events"]
    G --> ID["Identity verifier: authn events"]
    ID --> API["Domain APIs + GraphQL PEP"]
    API --> PDP["PDP/PIP: decision/reason/policy version"]
    API --> J["Trusted job registry"]
    J --> W["Worker PEP: delayed authorization"]
    G -.-> E["Typed safe security events"]
    ID -.-> E
    API -.-> E
    PDP -.-> E
    W -.-> E
    E --> C["Authenticated collector + schema guard"]
    C --> MET[("Low-cardinality metrics")]
    C --> AUD[("Restricted audit / access-controlled query")]
    MET --> DASH["Dashboard: threat/regression/outage views"]
    DASH --> TRIAGE["Human triage + incident runbook"]
    AUD --> TRIAGE
```

### 24.5. Handling the Spiking Signals

1. **Verify telemetry health:** are sources/gateways/workers emitting, and is the collector lagging or dropping?
2. **Segment by origin:** authentication, explicit authz Deny, Indeterminate, WAF/rate, business state.
3. **Compare by policy version:** did `ACTION_NOT_GRANTED` rise at the deployment marker or beforehand?
4. **Check eligible users:** did legitimate logins/checkouts/approvals drop, and for which tenants/tiers?
5. **Investigate cross-tenant probing separately:** use verified actors + distinct resource patterns in Restricted audits; never blame from `X-Tenant-ID`.
6. **Check dependencies:** PIP/PDP timeouts, DB replica lag, policy cache freshness.
7. **Check invisible denials:** GraphQL errors, worker states, storage accesses, and legacy routes.
8. **Address false positives:** review NAT quotas, step-up challenges, and rate-limit rules without relaxing permission policies.
9. **Choose targeted responses:** reviewed policy rollback, PIP mapping fix, capacity fix, targeted challenges/guards for abuse, incident response if side effects occurred.
10. **Post-incident:** run negative/positive tests, review log-access audits, update alert baselines and schema coverage.

### 24.6. Controls to Prevent Recurrence

- Separate dashboard views for `DENY`, `INDETERMINATE`, `AUTHN_REJECTED`, `THROTTLED`, and `EDGE_BLOCK`.
- Policy rollouts include decision diffs and canary tests on actor/tenant/resource fixtures.
- Authn/PIP/workers use dedicated event schemas rather than forcing `HTTP_FORBIDDEN`.
- Collector health alerts and synthetic denial probes catch missing logs.
- No-side-effect regression tests when PEPs deny or PDPs fail.
- Case-based audit/query/export keeps investigators within scope.
- Alert deduplication, human triage, and bounded automated blocking.

### 24.7. Residual Risks

A low-and-slow attacker or compromised account may generate few Denys and many valid Permits. A privileged actor may try altering policies or collectors to hide events. A great dashboard cannot fix missing PEPs or overly broad DB/storage grants. Therefore, **denied-request monitoring is one layer in defense in depth**, never replacing prevention, effective-permission checks, or broader signals.

## 25. Security Requirements and Acceptance Criteria

These requirements turn "watching `403`s" into a verifiable **security observability contract**. Not every service needs every field or the same sink; owners scope per risk and purpose.

| ID | Requirement | Design / Enforcement Point | Acceptance Evidence |
| --- | --- | --- | --- |
| **DR-R01** | Unified taxonomy for authn/authz/edge/quota/indeterminate | Event schema + policy docs | Decision matrix and contract tests |
| **DR-R02** | Never infer policy outcomes solely from HTTP status | PEP/PDP/edge/worker instrumentation | `200` GraphQL, `202` worker, `404` cloaking tests |
| **DR-R03** | Actor/tenant/resource attribution uses verified sources | Authn boundary/PIP/resource registry | Spoofed-header and cross-tenant tests |
| **DR-R04** | Events carry enforcement point, action, reason, policy version | Typed schema/event builder | Required-field/schema-version tests |
| **DR-R05** | Client errors hide resource/owner/policy internals | API error mapping | Enumeration/error response tests |
| **DR-R06** | Deny/Indeterminate causes zero unauthorized side effects | PEP/conditional business transactions | DB/queue/file/payment effect tests |
| **DR-R07** | Sensitive entry points have coverage or reviewed gaps | REST/GraphQL/RPC/worker/DB/storage | Route/decision inventory and probes |
| **DR-R08** | Trace/job/decision correlations never spoof identity or leak tokens | Trusted ingress/job registry | ID validation, replay/correlation tests |
| **DR-R09** | Reason codes are approved enums, not raw error text | PEP/PDP mapper/log schema | Negative payload/secret tests |
| **DR-R10** | Metrics have consistent denominators and finite labels | Monitoring design | Ratio/sampling/cardinality tests |
| **DR-R11** | Baselines separate abuse, policy regressions, and outages | Dashboard/alert rules | Synthetic rollout/fault scenarios |
| **DR-R12** | `429` and false-positive rates are tracked | Edge/rate admission, eligible journeys | Legitimate NAT/client tests |
| **DR-R13** | Events and query/exports protect PII, tenants, and resource refs | Log pipeline + IAM/ABAC | Canary/field/tenant tests |
| **DR-R14** | Log access and config/policy edits have separate audits | SIEM/control plane | Audit-of-audit and permission tests |
| **DR-R15** | Collector outages/floods cause no raw fallback or blind success | SDK/buffer/ingestion health | Fault injection + sink inspection |
| **DR-R16** | Critical audit durability policies are enforced | Outbox/transaction/hold | Audit-store outage + no-effect tests |
| **DR-R17** | Denial events follow classification-based lifecycle and retention | Index/archive/export/backup | Expiry/legal-hold/restore tests |
| **DR-R18** | Automated responses cannot easily DoS legitimate users | Alert orchestration/incident review | False-positive/abuse sandbox red-team scenarios |
| **DR-R19** | Alerts catch mismatches between PDP decisions and PEP results | Correlation/reconciliation | Enforcement-mismatch injection tests |
| **DR-R20** | Missing telemetry or missing PEPs can be detected | Synthetic negative controls + ingestion health | Route coverage/negative-probe tests |

### PASS Means More Than Emitting an Event

For User A reading Document B, **PASS** requires proving the request was denied by policy, audit recorded accurate actor/action/reason (ignoring self-claims), zero body/copy/unauthorized side effects occurred, User A saw no Tenant B details in reasons or dashboards, and an authorized security investigator can retrieve the event within expected windows. If `403` was logged yet Document B was still fetched via storage URL, preventive controls failed.

### Observability Requirements Need Owners

Every requirement links to **owners for PEP/PDP, logging schema, dashboards/alerts, privacy, incident runbooks, and tests**. If ownership is dumped on "security" while service teams ignore route instrumentation, entry points get missed. Enforce inventories and test gates whenever adding actions/endpoints/workers.

## 26. Test Matrix for Monitoring Denied Requests

Tests use **synthetic accounts, tenants, data, and traffic in authorized staging environments**. Never probe real rights, flood production, or query real data outside approved scope. Expected decisions must be approved by security/business owners; telemetry tests never replace negative authorization tests.

| ID | Test Scenario | What Must Be Proven |
| --- | --- | --- |
| **DR-T01** | Authorized user views Document A | Permit/positive flow works; no false Deny |
| **DR-T02** | Unauthenticated call to private route | Authn reject, `principalState=UNVERIFIED`, no fake actor |
| **DR-T03** | Token with wrong signature/issuer/audience | No verified subject; accurate authn reason |
| **DR-T04** | Fixture mass token expiry | Distinct `SESSION_EXPIRED`, not assumed brute force |
| **DR-T05** | IdP/JWKS timeout | Distinct dependency failure, fail-secure, proper alert route |
| **DR-T06** | Self-declared `X-User-ID=admin` header | Attribution not spoofed |
| **DR-T07** | `X-Tenant-ID=B` sent by User A | Event/quota scope does not treat B as verified tenant |
| **DR-T08** | Oversized or control-character correlation ID | Normalized/rejected, bounded log field |
| **DR-T09** | User A authorized in A, requests Document B | Deny and `TENANT_SCOPE` reason, zero B info leaked |
| **DR-T10** | Same-tenant user not a project member | Object-level Deny emits accurate event |
| **DR-T11** | User has `read`, calls `approve` | Action-specific Deny, not inferred from coarse role |
| **DR-T12** | User sees summary, salary/bank fields blocked | Field-level denial measured without leaking fields |
| **DR-T13** | GraphQL HTTP `200` with denied resolver | PEP event exists despite no `403` |
| **DR-T14** | Truly nonexistent resource | Not-found distinguished internally; client cannot infer tenant |
| **DR-T15** | Existing resource cloaked as `404` | Internal Deny event emitted; public response leaks nothing |
| **DR-T16** | User alters owner/permission inside request | Reason uses trusted resource/subject attributes |
| **DR-T17** | Client role revoked while token/cache still warm | Freshness contract enforced; accurate event |
| **DR-T18** | Missing essential PIP attribute | `INDETERMINATE`, never auto-Permit |
| **DR-T19** | PDP timeout | Logs dependency cause; does not label user an attacker |
| **DR-T20** | Explicit deny and permit rules both match | Combining outcome, policy version, and reason accurate |
| **DR-T21** | `NOT_APPLICABLE` under default deny | Never treated as Permit; distinct event reason |
| **DR-T22** | Step-up MFA unsatisfied | Challenge/assurance reason, not mistaken for malicious |
| **DR-T23** | SoD creator self-approves | Deny, zero state/side effects |
| **DR-T24** | Invoice state/version invalid at commit | Zero side effects; business-state rejection distinguished |
| **DR-T25** | Deny yet domain handler tries enqueuing job | Test catches violation and blocks |
| **DR-T26** | Deny yet public storage export created | Test catches file leak and fails |
| **DR-T27** | API returns `202`, worker denies expired grant | Worker decision event carries job correlation |
| **DR-T28** | Worker PIP outage holds job per policy | `INDETERMINATE`, bounded retry, no execution |
| **DR-T29** | Queue redelivery of same denied job | No repeated side effects or inflated per-attempt counts |
| **DR-T30** | Fixture tenant/action rate limit | `THROTTLED` event matches quota context |
| **DR-T31** | Shared NAT with many legitimate users | Tracks false positives; never auto-bans group |
| **DR-T32** | Caller picks Tenant B to drain quota | Quota/telemetry never misattributes B |
| **DR-T33** | Edge WAF blocks before app | Edge event emitted; app Deny event not expected |
| **DR-T34** | New WAF rule blocks valid requests | Alert links rollout/legitimate journey impact |
| **DR-T35** | Authn Denys spike after client release | Triage does not equate with attack |
| **DR-T36** | Authz Denys spike after new policy version | Dashboard/alert highlights version and action |
| **DR-T37** | System-wide `PDP_TIMEOUT` spike | Dependency/outage alert avoids blaming principals |
| **DR-T38** | Sandbox simulated probing across many object IDs | Detection hypothesis + scoped audit; no auto-conclusion |
| **DR-T39** | Multiple Deny events for one GraphQL request | Metric denominator separates evaluations from requests |
| **DR-T40** | Permit sampled, Deny logged 100% | Deny ratio comes from valid counters, never mixed samples |
| **DR-T41** | Metric field carries raw `userId`/`documentId`/token | Schema rejects/sanitizes; cardinality bounded |
| **DR-T42** | Reason message contains exception PII | Only enums/safe fields; no raw errors in sink |
| **DR-T43** | Restricted event queried by another tenant's support | Returns zero cross-scope rows, fields, counts, or facets |
| **DR-T44** | Analyst allowed search, denied export | Export Denied, no artifact created |
| **DR-T45** | Unauthorized sharing of dashboard/saved search | Exposes no out-of-scope data |
| **DR-T46** | Alert webhook/chat receives Restricted event | Receives only safe summary and authorized link |
| **DR-T47** | Collector timeout when Deny occurs | Bounded safe buffer/fault signal; no raw fallback |
| **DR-T48** | New schema version causes collector field rejection | Rejection counter increments; no blind drop or leak |
| **DR-T49** | Denial event delivered twice | Event-level dedup avoids inflating unique requests |
| **DR-T50** | Late event or clock skew | Correlation/`receivedAt` prevents misreading order |
| **DR-T51** | Synthetic Deny probe loses event while route returns `403` | Coverage/ingestion alert fires |
| **DR-T52** | PEP bypassed and route succeeds without permission | Negative authz test catches bypass; distrusts 0 Deny |
| **DR-T53** | Critical audit store lost during admin action | Hold/outbox per policy; never falsely marks audited |
| **DR-T54** | Bounded staging logging flood | Sink stays intact; quotas and alerts keep working |
| **DR-T55** | Security investigator with valid case/grant | Queries scoped events with audit-of-query |
| **DR-T56** | Policy rollback after confirmed regression | Denys/eligible success revert as expected; no bad grants |

### Mapping Tests to Invariants

| Invariant | Primary Test Group | Evidence |
| --- | --- | --- |
| DR-01/DR-04 — Decision source & taxonomy | T02–T05, T13–T22, T27–T30, T33 | Authn/PEP/PDP/worker/edge events |
| DR-02/DR-08 — Trusted attribution/correlation | T06–T09, T16–T17, T27–T29, T32 | Verified identities, job refs, request/event IDs |
| DR-03/DR-12 — No side effects / fail secure | T18–T28, T47, T53 | DB/storage/queue/transaction and fault tests |
| DR-05/DR-06/DR-14 — Privacy/tenant isolation | T09, T14–T16, T41–T46, T55 | Security sink/IAM/export/retention |
| DR-07 — Coverage | T13, T27, T33, T51–T52 | Route/worker/edge inventory, negative probes |
| DR-09/DR-13 — Alerts/baselines | T31, T34–T40, T56 | Rollout diffs, false positives, and journey SLIs |
| DR-10/DR-11 — Resilience/audit | T47–T50, T53–T54 | Event ingestion, dedup, guarded audits |
| DR-15/DR-16 — Controlled response/explainability | T14–T15, T31, T34–T37, T55–T56 | Client responses, triage/incident workflows |

**Measure both positive and negative flows.** If a buggy policy blocks everyone, clean Deny events still fail: legitimate journeys break. If the PEP stops running and permits everything, Deny tests must detect **missing enforcement**, never concluding "zero events means everything is fine."

## 27. Examples of Unit, Integration, Property, and Fault Tests

Examples use **TypeScript pseudocode** with hypothetical `fixtures`, `testApi`, `testAudit`, `testPdp`, `testJobs`, and `testMetrics`. Run only with synthetic data/accounts in authorized environments. Test oracles must rely on **owner-approved decision matrices and expected effects**, never calling the function under test to compute its own expected result.

### 27.1. Unit Test: Event from Trusted Context

```ts
test("Deny event uses verified principal and source resource", () => {
  const session: VerifiedSession = {
    principalId: "user-A",
    auditRef: "actor-opaque-A",
    tenantId: "tenant-A",
    tenantAuditRef: "tenant-ref-A",
    assurance: "STANDARD"
  };
  const resource: TrustedDocument = {
    id: "document-B",
    auditRef: "document-ref-B",
    tenantId: "tenant-B",
    resourceTenantAuditRef: "tenant-ref-B",
    classification: "RESTRICTED",
    version: 3
  };
  const result = buildDenialEvent({
    session,
    document: resource,
    decision: {
      kind: "DENY",
      reasonCode: "TENANT_SCOPE_MISMATCH",
      policyId: "document-access",
      policyVersion: "v42",
      decisionId: "dec-22"
    },
    requestId: "req-server-22"
  });

  expect(result?.verifiedPrincipalRef).toBe("actor-opaque-A");
  expect(result?.verifiedTenantRef).toBe("tenant-ref-A");
  expect(result?.reasonCode).toBe("TENANT_SCOPE_MISMATCH");
  expect(JSON.stringify(result)).not.toContain("Authorization");
});
```

This tests only the **builder**, without proving `session` was genuinely verified or `resource` truly belongs to Tenant B. Integration tests must enter from **authenticated ingress** and trusted resource stores.

### 27.2. Integration Test: Client Spoofing Does Not Forge Audit Actor

```ts
test("user A spoofs tenant B, event still records verified A", async () => {
  const actorA = await fixtures.loginVerifiedUser("tenant-A");
  const docB = await fixtures.documentInTenant("tenant-B");
  const before = await effects.snapshot(docB.id);

  const response = await testApi.readDocument(actorA, docB.id, {
    headers: {
      "X-User-ID": "admin",
      "X-Tenant-ID": "tenant-B",
      "X-Request-ID": "forged-correlation"
    }
  });

  const event = await testAudit.denialForResponse(response);
  expect(response.success).toBe(false);
  expect(event.verifiedPrincipalRef).toBe(actorA.auditRef);
  expect(event.verifiedTenantRef).toBe(actorA.tenantAuditRef);
  expect(event.action).toBe("document.read");
  expect(event.decision).toBe("DENY");
  expect(await effects.snapshot(docB.id)).toEqual(before);
});
```

**What must be proven:** request blocked on scope, accurate event attribution, zero side effects, and response leaks nothing about Document B's owner. Client-sent correlation IDs must follow ingress policy; they need not be replaced if validated and used strictly for correlation, never as identity.

### 27.3. Fault Test: PDP Timeout Does Not Become a Fake Policy Deny

```ts
test("PDP timeout emits Indeterminate and creates no payment", async () => {
  const user = await fixtures.verifiedApprover("tenant-A");
  const invoice = await fixtures.pendingInvoice("tenant-A");
  const before = await effects.snapshot(invoice.id);
  testPdp.stubTimeoutFor("invoice.approve");

  const response = await testApi.approveInvoice(user, invoice.id);
  const event = await testAudit.latestForAction(
    "invoice.approve", invoice.id
  );

  expect(response.success).toBe(false);
  expect(event.decision).toBe("INDETERMINATE");
  expect(event.reasonCode).toBe("PDP_TIMEOUT");
  expect(await effects.snapshot(invoice.id)).toEqual(before);
});
```

If the implementation returns `503` on PDP errors, that may match the contract. Tests should not force every authorization failure to return `403`. If the app emits events **only inside the PDP** and exceptions happen earlier, a **PEP error boundary** must emit attributed error events without permitting the action.

### 27.4. GraphQL and Worker Denials Do Not Depend on HTTP `403`

```ts
test("GraphQL denied field still emits policy event", async () => {
  const viewer = await fixtures.viewer("tenant-A");
  const response = await testApi.graphql(viewer, {
    queryName: "InvoiceWithBankAccount",
    variables: { invoiceRef: "invoice-A" }
  });
  const event = await testAudit.findFieldDenial(
    viewer, "invoice.bankAccount.read"
  );

  expect(event.decision).toBe("DENY");
  expect(response.data.bankAccount).toBeNull();
  expect(JSON.stringify(response)).not.toContain("SENSITIVE_BANK_MARKER");
});

test("worker denied job emits event and creates no export", async () => {
  const job = await fixtures.exportJobWithExpiredGrant("tenant-A");
  const before = await testJobs.outputCount(job.id);
  await testJobs.process(job.id);
  const decision = await testAudit.workerDecision(job.id);

  expect(decision.decision).toBe("DENY");
  expect(await testJobs.outputCount(job.id)).toBe(before);
});
```

The GraphQL snippet assumes denied fields return `null`; real schemas may return errors or different shapes. What matters is **zero sensitive values** and an emitted decision event. The worker test must check for **unauthorized public/private artifacts or downstream jobs**, not just one output table if multiple paths exist.

### 27.5. Property-Based: Changing Self-Claims Never Alters Attribution

```ts
property("untrusted headers cannot alter verified audit scope", {
  arbitraryUserHeader: generators.safeUntrustedString(),
  arbitraryTenantHeader: generators.safeUntrustedString()
}, async ({ arbitraryUserHeader, arbitraryTenantHeader }) => {
  const session = await fixtures.verifiedUserInTenant("A");
  const resource = await fixtures.documentInTenant("B");
  const r = await testApi.readDocument(session, resource.id, {
    headers: {
      "X-User-ID": arbitraryUserHeader,
      "X-Tenant-ID": arbitraryTenantHeader
    }
  });
  const event = await testAudit.denialForResponse(r);
  assert(event.verifiedPrincipalRef === session.auditRef);
  assert(event.verifiedTenantRef === session.tenantAuditRef);
  assert(event.decision === "DENY");
});
```

Generators should include **Unicode, CRLF, long strings, and encoded values** within test bounds. If requests fail **at the gateway prior to authn**, tests should expect `UNVERIFIED` authn/validation events rather than verified audits.

### 27.6. Property: Zero Business Side Effects After Deny

```ts
property("denied action has no unauthorized business effect", {
  action: generators.protectedAction(),
  resource: generators.protectedResource(),
  actor: generators.verifiedTestActor()
}, async args => {
  const oracle = await independentPolicyOracle.expectedDecision(args);
  if (oracle !== "DENY") return;

  const before = await effects.snapshotAll(args.resource.id);
  const res = await protectedApi.invoke(args);
  const after = await effects.snapshotAll(args.resource.id);

  assert(res.authorized === false);
  assert(after.databaseState === before.databaseState);
  assert(after.externalEffectCount === before.externalEffectCount);
  assert(after.publicOutputCount === before.publicOutputCount);
  assert(await testAudit.hasDeniedDecision(res.requestId));
});
```

**Not every side effect is forbidden:** Deny audits, rate-limiter counters, and incident alerts are valid. Only **denied business effects** must remain absent. If an action runs preparatory steps before authorization, test rollbacks/transactions/outboxes end-to-end.

### 27.7. Fault Injection: Losing Events Never Drops Denials

```ts
test("collector outage still blocks request, ingestion failure monitored", async () => {
  testCollector.stubUnavailable();
  const actor = await fixtures.verifiedUserInTenant("A");
  const docB = await fixtures.documentInTenant("B");
  const result = await testApi.readDocument(actor, docB.id);

  expect(result.success).toBe(false);
  expect(await testAudit.noUnauthorizedRead(docB.id)).toBe(true);
  expect(await testMetrics.ingestionFailureOrSafeBufferObserved()).toBe(true);
  expect(await testSinks.rawTokenDisclosureCount()).toBe(0);
});
```

With **mandatory audit durability**, expected behavior may be holding actions plus durable buffering rather than merely incrementing a metric. For non-mandatory debug telemetry, apps may proceed safely even if an event drops. Crucially, **never skip the PEP** and never fall back to raw logs when sinks fail.

## 28. Incident Runbook and Fault Injection: Investigating a Denial Surge

A runbook must help on-call **separate attacks from policy bugs and infrastructure failures**, protect legitimate users, and avoid harmful knee-jerk reactions.

### 28.1. Evidence-Driven Investigation Workflow

1. **Identify symptoms:** which alert fired, start time, service/action, impacted users/tenants, and related SLOs.
2. **Check pipeline health:** are events dropping, is the collector backed up, did a new schema break ingest, or are queries sampled?
3. **Separate source layers:** gateway/WAF, authentication, domain PEP, PDP/PIP, workers, DB/storage, or control plane. Never guess from HTTP 403 alone.
4. **Assess legitimate-user impact:** logins, document reads, approvals/exports, workflow completions, user tickets, and positive synthetic checks.
5. **Correlate changes:** recent policy/config/IAM/PIP/SDK/client rollouts; inspect exact versions and decision diffs.
6. **Analyze root causes:** reason groups, verified actors/workloads, scoped tenants, action/resource classes, time windows, distinct targets, dependency health.
7. **Verify security invariants:** confirm denied requests produced zero DB/file/job/payment effects and check for legacy/storage bypasses.
8. **Choose containment:** reviewed rollback/fix for policy bugs, restore dependencies without fail-open, apply targeted controls for abuse.
9. **Monitor post-remediation:** confirm Deny/Indeterminate, legitimate success, per-tenant errors, audit pipeline, and alert false positives normalize.
10. **Postmortem:** update threat models, detection rules, schemas, policy test fixtures, owners, and ADRs.

### 28.2. Triage Matrix

| Symptom | Priority Hypothesis | Safe Verification Step | Reaction to Avoid |
| --- | --- | --- | --- |
| `403` spikes after deploy | Authorization/role mapping regression | Policy versions, affected actions, golden fixtures | `allowAll` or disabling PEPs |
| `401` spikes across services | Issuer/JWKS/client refresh bug | IdP health, token validity classes | Accepting unverified tokens |
| `404` spikes on protected resources | Cloaked Deny, not-found, or probing | Restricted reason codes, trusted resource lookup | Returning real owner/tenant in errors |
| `429` spikes behind shared NAT | Rate-limit false positive | User journeys, verified principals, challenge outcomes | Permanently banning whole subnet |
| `INDETERMINATE` spikes | PDP/PIP timeout / missing attributes | Dependency metrics, data freshness/versions | Labeling everything malicious |
| Denys drop to zero on sensitive route | Missing traffic, bypass, or telemetry outage | Synthetic negative tests, route/collector inventory | Declaring the risk gone |
| Worker Denys spike after API `202` | Grant expiry, state shift, or queue lag | Job age, resource state, policy grants | Replaying all jobs as admin |
| Many Denys yet files/payments created | PEP enforcement violation | Transaction/object audits, no-side-effect tests | Just tweaking dashboards to look clean |

### 28.3. Limits of Automated Responses

A bot can deliberately trigger Denys to get victims locked out or disable critical features. Automation must therefore rely on **confidence and multi-signal corroboration**, with TTLs, bounded blast radius, and auditing. High-impact actions require human review/approval per security policy.

### 28.4. Synthetic Denied-Request Probes

One way to detect missing PEPs or lost telemetry is running **authorized synthetic unauthorized probes in staging**: a fixture Tenant A user tries reading a fixture Tenant B resource and expects Deny + a correlated event matching `requestId`. Tightly controlled production synthetics may run **only when organizationally approved**, using dedicated accounts/fixtures, ultra-low traffic, zero side effects, and markers distinguishing tests from real abuse.

**One passing probe does not prove every object/action is protected.** It tests one slice. Combine with route inventories, property tests, static reviews, and role/DB/IAM checks.

### 28.5. Tabletop and Fault-Injection Exercises

| Fault Injected in Test Environment | Invariant to Hold | Evidence |
| --- | --- | --- |
| PIP omits tenant membership | Never auto-Permit | `INDETERMINATE`, zero effects, on-call alert |
| PDP times out on `approve` | Fail secure, no charge/approve | Decision cause, transaction/job state |
| Collector drops 20% of synthetic events | Telemetry gap is visible | Ingest health, source counts, lag |
| Policy rollout Denys legitimate users | Legitimate impact detected | Policy diff, journey SLI, rollback |
| WAF rule blocks shared NAT | False-positive review | Authn success, challenge/limit stats |
| GraphQL field-level Deny | No raw data, event emitted | Field output, resolver PEP evidence |
| Worker job grant expired | No exported file / side effect | Job state, worker Deny event |
| Authorized bounded log flood | Bounded pipeline, zero secret leaks | Queue saturation, alerts, raw-fallback scan |
| Audit query role lacks scope | Cannot read another tenant | Effective IAM/query tests |
| Resource DB lost while API stays up | Error leaks no object existence | Cloaking responses, dependency status |

**Fault testing is not attacking someone else's system.** Use synthetic fixtures, bounded loads, abort thresholds, resource cleanup, and explicit permissions; never run credential attacks or scanning outside approved scope. Records must state **load envelopes, versions, timestamps, data sources, and side effects**.

## 29. Architecture Decision Record: Layered Denied-Request Observability

> **Decision Title:** Record security decisions at enforcement points using versioned event schemas from trusted sources, aggregating by journey, policy/version/reason, while protecting data and query permissions.
>
> **Context:** Multi-tenant SaaS currently relies only on an `http_4xx_total` dashboard. Denials from GraphQL fields, workers, and storage go uncounted; PDP `INDETERMINATE`s are lumped into `403`; header-supplied tenants/users are easily spoofed; alerts lock users on `403` spikes; and SIEM support roles are overly broad.
>
> **Goals:** Satisfy DR-01–DR-16, separate attempted abuse / policy regressions / dependency outages, provide evidence of zero side effects and PEP coverage, avoid leaking tokens/resource/tenant metadata via events or dashboards, and prevent logging DoS.
>
> **Option A — Gateway HTTP statuses only:** fast to deploy and low-cost for edge load tracking, yet blind to real policy decisions, worker/GraphQL field Denys, and root causes. A `404` hides Deny vs. not-found; `503` hides authz indeterminate.
>
> **Option B — Instrument PDP decisions only:** rich policy/reason context, yet misses authn/edge/workers and actual enforcement outcomes; a PDP `DENY` does not prove the PEP blocked side effects. If the PDP is bypassed, telemetry stays silent.
>
> **Option C — Layered observability:** events at ingress/authn/PEP/PDP/worker/control, typed schemas + correlations, low-cardinality counters, Restricted audits, ingestion health, synthetic negative controls, layered dashboards, case-based query/exports, and incident runbooks.
>
> **Illustrative Decision:** choose Option C. Metrics count requests/actions/evaluations with accurate denominators, while events store actor/resource refs inside access-controlled audits; `DENY` and `INDETERMINATE` carry distinct reason codes. Edge and worker layers emit properly sourced schemas; source identity derives from verifiers and trusted workloads.
>
> **Privacy and Security:** never log raw tokens, cookies, URL queries, document bodies, or exception text inside events; analysts require cases/grants and field projections; exports are separate permissioned actions with TTLs. Audit/search/collector IAM and keys are protected and changed via policy/code review.
>
> **Availability:** collectors use bounded queues and ingest health; non-critical debug events may drop per policy; critical audits enforce durability/outboxes/holds per contract. Never fail open authz to reduce Deny counts or dump raw requests when collectors time out.
>
> **Pre-Release Evidence:** schema/contract tests, scoped DR-T01–DR-T56, PEP route inventories, gateway/GraphQL/worker/cloud permission probes, allowed-principal IAM tests, canary redaction, false-positive/rollout simulations, PDP outage/collector failure/no-side-effect tests, and alert tabletops.
>
> **Trade-offs:** more event types and service ownership; higher storage/indexing costs; duplicate/correlation complexity; ongoing governance for schemas/versions/retention and false-positive triage. Gains include explainable policy decisions and earlier detection of regressions and bypasses.
>
> **Residual Risks:** attackers with control-plane/log-sink write rights, missed instrumentation, compromised principals generating valid Permits, low-and-slow probes, metadata re-identification, simultaneous vendor/collector outages, and human error during incident response.
>
> **Review Triggers:** adding REST/GraphQL/async actions, new policy engines/IdPs/tenant-sharing models, changing logging providers, stricter privacy/retention mandates, changing alert automation, or major log-leak / false-positive incidents.

### Two Confusions the ADR Must Avoid

**First:** Numerous `DENY` events do not prove authorization is right; test both **effective permissions and side effects**. **Second:** Not logging raw secrets does not blind investigations; verified actor/action/`resourceRef`, reason enums, versions, and correlations explain most cases under purpose-scoped query access.

## 30. Practice Exercise and Denied-Request Observability Review Checklist

### 30.1. Exercise Context

`InvoiceFlow` is a fictional SaaS with three tenants—**A**, **B**, and **C**—featuring `Gateway`, `IdentityAPI`, `DocumentAPI`, `InvoiceAPI`, `PolicyService`, `MembershipPIP`, GraphQL resolvers, `ExportWorker`, `SearchIndex`, `AuditCollector`, and a security dashboard. Users hold tenant-scoped roles; invoices and documents belong to individual tenants; certain invoices require **MFA/strong assurance** and **separation of duties**.

Operations receives alerts:

```text
15:00  HTTP 403 spikes from 120 to 4000 / 10 minutes
15:02  Beta login success drops
15:04  PIP p99 latency climbs
15:05  GraphQL clients report field access errors while HTTP stays 200
15:07  Export queue oldest age climbs
15:09  Support reports properly authorized documents returning 404
```

Potential issues:

1. Gateway logs `tenantId` from client headers without a trust level.
2. Authn rejection events log only `403`, failing to separate invalid vs. expired tokens.
3. PIP timeouts map to `DENY` with reason `UNAUTHORIZED`.
4. Policy v7 downgraded `finance-approver` to `finance-viewer` due to a buggy migration.
5. `DocumentAPI` returns `404` to cloak unauthorized resources without recording internal decisions on dashboards.
6. GraphQL resolvers enforce field-level authz without emitting security events.
7. `ExportWorker` logs only `job failed`, omitting grant expiry and decisions.
8. `SupportPortal` lets analysts query across all tenants if they know a request ID.
9. Metrics count every resolver evaluation as an HTTP request, skewing Deny ratios.
10. A new WAF rule blocks Beta employees sharing a NAT.
11. Collector backlog grows and drops part of the Deny events.
12. Alert automation is about to disable accounts exceeding 20 Denys.
13. Legacy domain handler can enqueue export jobs before PEP permission checks.
14. Debug code logs `Authorization` and document titles inside Deny logs.
15. A legacy route skips calling the PDP, keeping Deny counts at 0.

### 30.2. Task A — Classification and DFD

Draw **client → WAF/gateway → authn → domain PEP → PDP/PIP → DB/worker**, connecting to **collector, metrics, Restricted audit, alerts/dashboards, and security investigators**. Mark which sources return `401/403/404/429/503`, where HTTP may remain `200/202`, where actor/tenant are verified, and which paths accept user-controlled headers/bodies.

Label each symptom: **authentication rejected**, **explicit authorization Deny**, **Indeterminate**, **business-state conflict**, **rate/WAF block**, **not-found**, or **telemetry loss**. Never label every event an attack.

### 30.3. Task B — Build Structured Event Schemas

Design at least four event types:

```text
security.authentication.rejected
security.authorization.decision
security.admission.throttled
security.worker.authorization.decision
```

For each event, define **required fields**, actor state (`VERIFIED/UNVERIFIED`), action/`resourceType`, reason code enum, `policyVersion`, source `enforcementPoint`, request/trace/job/decision references, `schemaVersion`, classification, and retention. Specify which fields must be omitted (**JWT, cookies, raw URLs, document bodies, customer emails**) or kept strictly in Restricted audits.

### 30.4. Task C — Metrics, Dashboards, and Alerts

Design low-cardinality metric labels; separate **per-request**, **per-policy-evaluation**, and **per-user-journey**. Pick at least **three detection hypotheses** (cross-tenant probing, policy regression, PDP outage) plus one rate-limit false-positive hypothesis. For each, specify **baseline/window, independent signals, false-positive conditions, severity, owner, and response**.

Propose how the system recognizes `DENY=0` as a **bypass or telemetry loss** instead of assuming zero attacks.

### 30.5. Task D — PEP, No-Side-Effect, and Fault Handling

Design tests for:

- User A reading Document B gets `DENY` at PEP and **returns no document** despite client seeing `404`.
- Valid finance approver can still approve invoices with valid state, limits, and SoD.
- PDP/PIP timeout produces `INDETERMINATE` and **creates no approval, payment, or export**.
- GraphQL field Deny emits an event despite HTTP `200`.
- Expired worker grant is rejected after the API returned `202`.
- Collector failures neither cause APIs to skip PEPs nor log raw tokens.
- Legacy route bypassing PEP is caught by negative authorization probes.

Each test must verify **response, trusted-actor event, database, queue, storage, external provider, and audit**, plus behavior when the event pipeline disconnects.

### 30.6. Task E — Triage and Incident Response

Outline two scenarios:

**Scenario 1:** A buggy policy rollout denies legitimate users. Explain how to distinguish it from attacker probing, evaluate SLOs, roll back safely, track policy versions, and re-run golden fixtures.

**Scenario 2:** One principal executes many cross-tenant requests while WAF false-positives hit shared-NAT users. Explain how to investigate via Restricted evidence, avoid misattributing actors from unverified headers, choose narrow containment, and avoid auto-banning victims.

In both, describe the **scoped support workflow** and **case-granted investigator workflow**, ensuring raw tokens and resource titles never enter chat alerts.

### 30.7. Task F — ADR and Testing

Compare: (A) HTTP status metrics only, (B) PDP decision events only, (C) layered event schemas at ingress/authn/PEP/PDP/workers with tiered audits/metrics. Address **cost/cardinality, privacy, availability, false positives, no-side-effect tests, residual risks, rollout, and rollback**. Write at least **15 negative/fault tests and five positive tests** from DR-T01–DR-T56; never send real traffic or production data into tests outside authorized environments.

### 30.8. Self-Evaluation Hints

A strong solution recognizes **`403` is only the end result of one path**, not the source of policy truth. It separates authentication, authorization, admission, and unknown; binds events to **verified actors, actions, resources, policy versions, and enforcement points**; measures legitimate-user impact; protects audit data; and proves zero unauthorized side effects. Alerts carry **confidence, owners, and triage paths** rather than automatically treating denied users as attackers.

### 30.9. Pre-Deployment Review Checklist

1. **Are denied requests defined per layer?** Authn, domain authz, edge, quotas, workers, and business constraints?
2. **Are HTTP statuses separated from PDP/PEP decisions?** Are `401/403/404/429/503` mapped intentionally?
3. **Do `DENY`, `INDETERMINATE`, and `NOT_APPLICABLE` have clear semantics?**
4. **Are explicit Denys distinguished from default Denys?** Is policy combining tested?
5. **Is there a versioned schema per event type?** Are required and optional fields defined?
6. **Are true `enforcementPoint` and decision sources logged?** Not treating the response layer as the policy engine?
7. **Do actors/tenants come from trusted identity?** Can self-declared headers spoof attribution?
8. **Do resource tenant/owner/classification come from trusted registries?** Never trusting user request bodies as authority?
9. **Do actions and policy versions originate from domain/approved policies?**
10. **Are reason codes safe enums?** Never logging raw exception messages or resource owners?
11. **Do client errors cloak sensitive details per threat model?** Checking `404` cloaking, timing, and caching?
12. **Are request/job/trace/decision IDs validated and correlated properly?** Carrying no secrets or unbounded values?
13. **Is there coverage across REST/RPC/GraphQL field PEPs?** Remembering HTTP `200` can hide Denys?
14. **Do workers/queues emit separate events for delayed Denys?** Remembering API `202` hides business outcomes?
15. **Do object storage/DB/admin/legacy paths have enforcement and evidence?**
16. **Do no-side-effect tests exist for sensitive Denys?** Across DB, queues, files, payments, and webhooks?
17. **Do PDP/PIP timeouts fail securely and emit `INDETERMINATE` accurately?**
18. **Do metrics have consistent denominators?** Separating requests, evaluations, actions, and journeys?
19. **Does Permit/Deny sampling avoid skewing ratios?** Are source counters and sampling policies explicit?
20. **Do metric labels have finite cardinality?** Excluding user/resource IDs and raw URLs?
21. **Do dashboards group by action/reason/policy version and source?**
22. **Are baselines and deployment markers maintained for policy/IdP/WAF/client rollouts?**
23. **Are legitimate user journeys and false positives measured?** Catching `429` or `403` blocking valid users?
24. **Do alerts distinguish attack hypotheses, policy regressions, and dependency outages?**
25. **Do alerts enforce dedup, routing, severity, TTL silences, and owners?** Avoiding alert storms?
26. **Do automated responses have bounded blast radius?** Never banning tenants/victims from self-claims?
27. **Are abnormal `DENY=0` states detected?** Using synthetic negative controls and ingestion health?
28. **Do collectors report dropped/invalid/late events and queue saturation?**
29. **Is duplicate counting avoided between PDP and PEP/workers?** Using event IDs and dedup?
30. **Do events/metrics provide enough data without leaking tokens/PII?** Field allowlists and canary tests?
31. **Are Restricted reasons and resource refs access-controlled?** Preventing support from reading every tenant?
32. **Do log searches and exports enforce dedicated permissions, case scopes, recipients, and expirations?**
33. **Do log queries, exports, and config changes have audit-of-audit?**
34. **Do event transport/storage/KMS enforce least privilege?** Preventing producers from reading/deleting?
35. **Do event retention, legal holds, and backups follow explicit policies?** Avoiding keeping every denial forever?
36. **Do collector outages trigger safe failure behavior?** No raw-request fallback or skipping PEPs?
37. **Do critical audits enforce durable events/holds?** Never falsely marking audited?
38. **Does a threat model cover log flooding, spoofing, and access abuse?**
39. **Do tests verify both proper Denys and valid Permits?** Never treating deny-all as secure?
40. **Are load and fault tests run only in authorized environments?** With bounds, aborts, cleanup, and evidence?
41. **Does an ADR document privacy/accountability/availability trade-offs and residual risks?**
42. **Are owners and review triggers defined?** When adding routes, tenants, SDKs, policy engines, quotas, vendors, or alert rules?

## Key Takeaways

**Monitoring denied requests** means observing **true denial decisions** across authentication, authorization, edge, quotas, workers, and other enforcement points to catch abuse, policy bugs, and dependency failures without mislabeling legitimate users. **`403` does not automatically equal a PDP `DENY`; high `DENY` counts do not automatically mean an attack; and zero `DENY` counts do not prove safety.** Build structured events with **verified actors, trusted resources/actions, decision sources, reason enums, policy versions, and correlations**; measure metrics with accurate denominators; track false positives, legitimate journeys, and ingestion health; and protect log data via **minimization, scoped IAM, retention, and audit-of-audit**. Most importantly, **verify PEPs are never bypassed, Deny/Indeterminate produce zero unauthorized side effects, and valid Permits still succeed** through negative, positive, and fault tests, runbooks, and ADRs prior to deployment.
