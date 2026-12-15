# Security Alerts for Unusual Denies

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why an **authorization DENY** is not automatically an incident, and why **unusual DENY patterns** can signal BOLA/IDOR, BFLA, permission probing, cross-tenant probing, or account abuse.
2. Distinguish **authentication failures (401)**, **authorization denials (DENY)**, **insufficient facts to decide (INDETERMINATE)**, and **technical errors (5xx)** in security observability systems.
3. Design audit events from a trusted PEP/PDP, binding **subject – action – resource – context**, tenant, policy version, and execution outcome without leaking sensitive data.
4. Build alert rules based on DENY count, DENY ratio, distinct target resources, sensitive action sequences, access sources, and cross-tenant signals; control baselines, false positives, and alert flooding.
5. Practice a TypeScript model for detecting unusual DENYs, deduplication, sliding windows, alert prioritization, and safe investigation/remediation workflows.
6. Write a test matrix covering behavior, concurrency, tenant isolation, privacy, outages, log spoofing, and response impacts.

## 1. What Are Security Alerts for Unusual Denies?

In an authorization system, **DENY** is a **normal and necessary** outcome whenever a subject lacks sufficient permissions for an action/resource. For example, someone holding only view permissions cannot delete documents; the denied request shows the **PEP/PDP enforced policy**, not proof of an attack.

However, **an unusual pattern of DENYs** may indicate someone is:

- Probing many resource IDs to find one they can view/edit without authorization (**BOLA/IDOR**).
- Calling admin, export, delete, refund, or grant-role endpoints repeatedly without permission (**BFLA/probing**).
- Swapping `tenantId` trying to cross customer boundaries (**cross-tenant probing**).
- Retrying permissions after revocation, using stale sessions/tokens, or running a misconfigured API client.
- Intentionally generating massive DENYs to drown the SOC and mask other activity (**alert flooding**).

**Security alerting for unusual denies** analyzes **trusted authorization decisions** over time and context to generate actionable alerts with evidence, priority, and proper triage workflows—**not firing an alert on every HTTP 403**.

### Running Problem

A document management platform serves two tenants:

```text
Tenant North
  user:lan    owner document:D42, editor@North
  user:binh   viewer@North, reader ACL D42
  user:minh   operator@North, lacks raw document export permission
  document:D42   private; Binh can read, cannot delete
  document:D43   private; only Lan and approved group can read

Tenant South
  user:hoa    editor@South, owner document:D99
  document:D99 private, classification=restricted

Service
  documents-api: server-side subject/action/resource/context authorization
  authz-pdp: PERMIT, DENY, or INDETERMINATE
  security-detector: consumes normalized decision events
```

Within 5 minutes, Binh hits D43 once by misclicking: a single DENY can be completely benign. If a principal probes 60 unauthorized document IDs in succession, then calls `document:export` and `tenant:grant-role`, that sequence warrants security analysis. Even then, **an alert is only a signal requiring verification**, not a verdict on intent or attacker identity.

## 2. Authorization DENY Differs from Authentication Failures and Service Errors

| Observation | Meaning | Source to Use for Analysis |
| --- | --- | --- |
| `AUTHN_FAILED` / HTTP 401 | Missing or unverifiable credentials | AuthN verifier/gateway; do not count as PDP DENY |
| `AUTHZ_DENY` | Identified principal, yet policy denies action/resource | PEP/PDP evaluated trusted facts |
| `NOT_APPLICABLE` | No matching rule, depending on engine | PEP must default-deny per policy; telemetry keeps original category |
| `INDETERMINATE` | Missing facts, PIP/PDP timeout, invalid policy | Decision error; **no PERMIT**, track reliability separately |
| `PEP_ENFORCEMENT_ERROR` | PDP decided, yet PEP failed to apply obligation/guard | Enforcement failure; high priority if side effects occurred |
| `HTTP 403` | HTTP status code, often missing permission | **Insufficient** alone to infer cause; check trusted decision event |
| `HTTP 404` | Resource not visible per contract | May conceal existence or genuinely be absent |
| `HTTP 429` | Rate limit/quota | May coincide with probing, yet distinct from policy DENY |
| `HTTP 500/503` | System error/unavailable | Do not automatically attribute as malicious actor behavior |

**Do not count every 403 as an authorization DENY**: 403s can stem from CSRF guards, WAFs, IP policies, licensing, or application conventions. Conversely, a service might return 404 to hide an object while **internal audits still know** the PDP denied access. Detection rules must rely on **server-recorded decision semantics**, never parsing client responses.

**A DENIED request remains dangerous if the PEP wrote data before blocking.** Alerting does not replace transaction guards; separate `decision=DENY` from `executionOutcome=no-side-effect` and investigate immediately upon seeing `DENY + sideEffect=committed`.

## 3. Why Alerting on Every DENY Is Poor Design

Suppose Binh uses a new UI where the frontend calls a permission-check endpoint to show/hide `document:delete`. Opening one page can produce multiple **policy-correct** DENYs. Alerting on every DENY causes:

- **Alert fatigue**: SOC flooded with routine events, missing real incidents.
- **Abuse vector**: attackers deliberately call forbidden endpoints to trigger thousands of alerts.
- **Lack of context**: cannot tell whether an actor hit **one** resource or **100** resources.
- **Blind to tenant scale**: high-traffic tenants trigger more alerts despite healthy ratios.
- **Risk-blindness**: low-risk metadata reads and `tenant:grant-role` attempts get equal weight.
- **Frequent false positives** during new UI rollouts, ACL migrations, IAM lag, or policy rollouts.

The goal is not "as few DENYs as possible." Tightening protections may produce **more DENYs**; that is not necessarily bad. Focus on **deny rates, denied resource diversity, action sensitivity, source behavior, bursts, baselines, and impact**.

## 4. Detection Architecture Model

```mermaid
flowchart LR
    Client[Client / workload] --> API[API / service PEP]
    API --> PDP[Authorization PDP]
    PDP --> API
    API --> DB[(Resource DB / side effect)]
    API --> Audit[Structured authz decision + outcome]
    Audit --> Outbox[Durable audit outbox / event stream]
    Outbox --> Validator[Collector: verify source + schema]
    Validator --> Normalize[Normalize / redact / deduplicate]
    Normalize --> Detector[Sliding-window / baseline detector]
    Detector --> Gate[Alert policy / dedupe / severity]
    Gate --> SIEM[SIEM / case / SOC queue]
    SIEM --> Analyst[Human triage / runbook]
    Analyst --> Response[Review / revoke / rate-limit]
```

**The PEP is the source of truth for decisions**: only it knows the executed route/action, verified principal, loaded resource/tenant, and whether side effects occurred. Clients must never submit `{"decision":"DENY"}` to generate authoritative events.

**The detector does not make authorization decisions.** It consumes telemetry to spot risk; `DENY` is already enforced at the service regardless of whether the alert pipeline is healthy. Except under rare policies mandating synchronous durable audits, SIEM outages must never cause normal requests to PERMIT or turn alerting into an authorization decision point.

## 5. Defining a Useful Security Event

An event should answer: **Who** acted? **Which action**? **Which resource**? **Which tenant**? **In what context**? **Which policy**? **What decision and outcome**?

| Group | Recommended Attributes | Requirement |
| --- | --- | --- |
| Identity | actorId, principalType, session fingerprint, workloadId | From verifier, never from body |
| Scope | requestedTenantId, effectiveTenantId, resourceType, resource fingerprint | Tenant/resource from trusted lookup/PIP |
| Authorization | action, effect, reasonCode, policyVersion | Server-side route→action/PDP |
| Time | eventTime, ingestTime, requestId, eventId | Trusted clock, anti-duplication |
| Context | client app, channel, source IP segment, route template | From trusted ingress/proxy only |
| Resource sensitivity | classification, highRiskAction flag | Server policy, not user-supplied |
| Execution | outcome, committedSideEffect, obligation failures | Separate decision from commit |
| Correlation | traceId, policy bundle digest, actor chain | Enables end-to-end flow investigation |

Example **sensitivity-minimized** JSON:

```json
{
  "eventId": "authz-evt-721",
  "eventType": "authorization.decision",
  "eventTime": "2026-11-28T10:10:08Z",
  "service": "documents-api",
  "actorId": "user:binh",
  "principalType": "user",
  "tenantId": "North",
  "action": "document:read",
  "resourceType": "document",
  "resourceFingerprint": "hmac-doc-7a19",
  "effect": "DENY",
  "reasonCode": "OBJECT_ACL_DENIED",
  "policyVersion": "documents-authz-v104",
  "sourceNetworkBucket": "edge-net-24",
  "requestId": "req-721",
  "executionOutcome": "blocked",
  "sideEffectCommitted": false
}
```

`resourceFingerprint` is a **stable identifier within the analysis scope that does not expose the raw resource ID**, such as an HMAC keyed by the telemetry system's secret key. Never store raw emails, access tokens, cookies, secrets, policy expressions, or document contents merely to count distinct objects. HMAC requires **appropriate key scoping/rotation** to avoid unintended cross-tenant correlation.

### Decision Reason Codes Must Have Stable Semantics

| Server-Side Reason Code | Explanation | Detection Value |
| --- | --- | --- |
| `OBJECT_ACL_DENIED` | Lacks permission on object | Valuable across many distinct objects |
| `TENANT_BOUNDARY_DENIED` | Actor/resource tenants mismatch | High priority to verify cross-tenant access |
| `ACTION_PERMISSION_DENIED` | Not permitted to perform action | Valuable when probing privileged actions |
| `FIELD_ACCESS_DENIED` | Lacks permission to read/edit field | May indicate mass assignment or field bypass |
| `SESSION_REVOKED` | Session revoked per trusted facts | Signals session replay or stale logged-in device |
| `CONTEXT_REQUIREMENT_FAILED` | Fails MFA, device/risk/time policy | May be normal UX or step-up evasion |
| `POLICY_EVALUATION_FAILED` | Unable to evaluate policy | Reliability/availability signal, not malicious intent |

**Never return detailed reasons to clients if they could leak resource existence or ACLs.** Public responses can stay generic; trusted internal audits retain specific reasons under access control.

## 6. Suspicious DENY Patterns

### 6.1. Probing Many Objects (BOLA/IDOR)

```text
10:00:01 user:binh  document:read D43  DENY
10:00:03 user:binh  document:read D44  DENY
10:00:04 user:binh  document:read D45  DENY
...
10:02:00 user:binh  document:read D99  DENY
```

Many distinct `resourceFingerprint` values in a short window is a far better signal of **resource enumeration** than counting repeated DENYs on the same D43 (which may be a UI retry). Avoid relying purely on sequential ID patterns: many systems use UUIDs or application-generated IDs, and a buggy batch job can also touch many resources.

### 6.2. Probing Privileged Actions (BFLA)

```text
user:binh  document:read       D42 PERMIT
user:binh  document:delete     D42 DENY
user:binh  tenant:grant-role   North DENY
user:binh  document:export     D43 DENY
user:binh  audit:purge         North DENY
```

Even a few attempts on `tenant:grant-role`, `audit:purge`, `payment:refund`, or `api-key:rotate` deserve more attention than dozens of document-read denials. However, **sensitivity must derive from service policy and canonical actions**, not whether the word "admin" appears in a user-entered URL.

### 6.3. Cross-Tenant Probing

A North caller tries to access `document:D99@South`. **Emit a high-confidence cross-tenant signal only when the resource's actual tenant was verified** from the DB/PIP and principal membership was loaded reliably; never rely on self-asserted `tenantId=South` in a request body.

If a service intentionally skips object lookup to prevent enumeration, the collector must not infer a real tenant from a nonexistent ID. You can detect **cross-tenant path probing** separately with lower confidence, never conflating it with verified mismatches.

### 6.4. Session/Permission Use After Revocation

An old session continues sending requests rejected with `SESSION_REVOKED` or a removed ACL. This may be an out-of-sync browser tab, an old queue retry, or deliberate abuse. Raise suspicion when it probes multiple resources/actions or shows signs of credential abuse; do not automatically label every revoked session an attacker.

**Classification boundary:** If the verifier rejects the session outright before establishing a principal, that is an **authn failure**, not a PDP DENY. Rule R5 in this lesson counts `SESSION_REVOKED` only in flows with trusted identity/session binding and corresponding authorization decisions; the two pipelines can correlate without double-counting.

### 6.5. Unusual DENY and PERMIT Sequences

A pattern of `many object DENYs → PERMIT on another object → unusual data export` can be more severe than deny-only sequences. Still, a valid PERMIT is not proof of a successful attack; inspect **data access, export jobs, outbound deliveries, byte volumes, and actual permissions**.

## 7. Baselines: What Counts as Unusual?

There is no universal threshold like "5 DENYs in 1 minute is an attack." Baselines depend on:

- How many users and workloads a tenant has; whether the actor is human or a batch service.
- Action and resource type; different endpoints have different UI permission-checking behavior.
- Working hours/shifts, ACL migration campaigns, frontend/backend releases.
- Total requests and DENYs for the **same actor in the same window**.
- Whether a tenant/account is seeing traffic spikes from bugs, retry storms, or bots.
- Historical deny ratios for the actor/role/action, and whether sample size is sufficient.
- Recent permission grants/revocations, step-up MFA, or policy updates.

Combine **static thresholds with minimum sample floors** for clear signals alongside baselines scoped by **role/action/tenant/workload type** to cut noise. Methods like hourly quantiles, moving medians/MAD, or EWMA can help once data volume is large and outliers are handled; never let an attacker poison baselines by generating sustained abnormal traffic.

## 8. Essential Detection Metrics

| Metric in Window | Formula / Definition | Notes |
| --- | --- | --- |
| `denyCount` | Count of DENY decisions | Exclude 401/5xx |
| `attemptCount` | Evaluated authz decisions, including PERMIT and DENY | Matching denominator; exclude health checks |
| `denyRatio` | `denyCount / attemptCount` when `attemptCount > 0` | Requires minimum attempts |
| `distinctDeniedResources` | Distinct resource fingerprints with DENY | Useful for spotting BOLA |
| `distinctDeniedActions` | Distinct actions receiving DENY | Useful for spotting BFLA |
| `highRiskDenyCount` | DENYs on actions tagged high-risk in service catalog | Not client-selected |
| `crossTenantDenyCount` | DENYs with mismatch verified by trusted PIP | High confidence if facts are accurate |
| `deniesPerMinute` | Deny count / window duration | Detects bursts |
| `burstChange` | Compared to baseline for same actor/role/time window | Can false-positive on deploys |
| `concurrentSources` | Distinct trusted devices/sessions/sources | NAT/proxies/roaming weaken IP inference |

**Never evaluate ratios on tiny samples**: 1 DENY out of 1 attempt = 100%, which is rarely meaningful. An illustrative threshold might require at least 30 attempts and 25 DENYs before checking an 80% ratio.

## 9. Illustrative Detection Rules

These are **lab starting points** requiring tuning with production data and sensitivity needs:

| Rule | Window / Condition | Meaning | Candidate Severity |
| --- | --- | --- | --- |
| **R1 – Resource sweep** | ≥ 15 attempts and ≥ 12 distinct denied resources in 5 min for same actor+tenant+action | Potential BOLA probing | Medium |
| **R2 – Deny burst** | ≥ 30 attempts, ≥ 25 DENYs, `denyRatio ≥ 0.80` in 10 min | Overwhelming denial rate | Low/Medium |
| **R3 – Privileged probing** | ≥ 3 DENYs on high-risk actions in 10 min | Probing sensitive permissions | High |
| **R4 – Trusted tenant mismatch** | One or more cross-tenant DENYs backed by trusted facts, prioritized when sensitive | Potential cross-tenant probing | High, needs triage |
| **R5 – Post-revoke retry** | ≥ 5 `SESSION_REVOKED` DENYs in 5 min, same session | Stale token/session or continued probing | Medium |
| **R6 – Deny + suspicious effect** | `decision=DENY` yet effect committed/delivered | **Critical enforcement bug**, immediate incident | Critical |

Never apply fixed thresholds blindly to every actor. A migration batch worker can legitimately generate thousands of DENYs on legacy ACLs; a new user hitting a UI bug also creates bursts. R4 does not automatically prove malice, as wrong-tenant URLs can come from bookmarks or client bugs. R6 stands apart: **it is evidence of side effects contradicting the decision** and demands immediate engineering/security attention without waiting for 30 requests.

**Every alert must be explainable:** rule, actor/tenant/action, time window, counts/distincts, policy version, evidence references, and confidence—never merely "Suspicious 403."

## 10. From PEP to Collector: Telemetry Trust Boundaries

Alerting breaks down if attackers can forge, alter, or delete events, or if a service logs `userId` from a request body as if verified.

| Stage | Required Checks | Behavior on Failure |
| --- | --- | --- |
| **PEP/PDP** | Verified principal, server-mapped action, trusted resource/tenant facts, actual outcome | Never treat client fields as authoritative |
| **Event emitter** | EventId, requestId, decision and outcome, schema version, source service | Emit after decision; separate outcome if unknown |
| **Transport** | mTLS or signed producer identity, topic ACLs, encryption in transit | Reject untrusted sources |
| **Collector** | Schema validation, allowed sources, source-to-service binding, quotas | Reject/quarantine malformed/untrusted events |
| **Normalizer** | Canonicalize actions/reasons, timezones, resource fingerprints, redaction | Never pass raw secrets to detector/SIEM |
| **Deduplicator** | Event ID + source + schema/tenant scope, retained TTL | Duplicate deliveries do not double counts |
| **Detector** | Sliding windows, baselines, policy context, thresholds | Never treat self-asserted logs as decisions |
| **Alert coordinator** | Alert keys, cooldowns, escalation, evidence, routing | Do not spam SOC |

### Native Signals vs. Inferred Signals

A field like `resourceTenantMismatchVerified=true` is trustworthy only when `documents-service` **loaded the object's true tenant** and actor membership from authoritative sources. Conversely, `request.pathTenantId=South` entered by the caller is merely a **requested value**; without a real resource or verified lookup, never label it "cross-tenant confirmed."

If the service intentionally avoids looking up the object to prevent enumeration, the collector must not infer a real tenant from a nonexistent ID. Detect **cross-tenant path probing** separately with lower confidence rather than mixing it into verified mismatches.

### Persisting Events Reliably

For critical writes, use a **transactional outbox**: in the same transaction as the business record or authorization audit intent, persist the event durably and relay it to the stream. For DENY decisions that create no business transaction, events can enter a dedicated audit pipeline; still assess durability requirements, retries, backpressure, and outages.

**Never turn DENY into PERMIT because the audit queue is full.** For certain high-risk actions, policy may require **durable audit prior to commit**; if audit is unavailable, fail closed. For ordinary reads, buffered/async telemetry may suffice, provided dropped logs are monitored and limitations are documented.

## 11. Event Normalization and Sensitive Data

The TypeScript definitions below are an illustrative model, **not a complete SDK or production codebase**.

```ts
type AuthzEffect = "PERMIT" | "DENY" | "INDETERMINATE";
type ExecutionOutcome =
  | "blocked" | "read" | "committed" | "delivered"
  | "failed" | "not-executed";
type PrincipalType = "user" | "workload";
type Action =
  | "document:read" | "document:update"
  | "document:delete" | "document:export"
  | "tenant:grant-role" | "audit:purge"
  | "payment:refund";
type ReasonCode =
  | "OBJECT_ACL_DENIED"
  | "TENANT_BOUNDARY_DENIED"
  | "ACTION_PERMISSION_DENIED"
  | "FIELD_ACCESS_DENIED"
  | "SESSION_REVOKED"
  | "CONTEXT_REQUIREMENT_FAILED"
  | "POLICY_EVALUATION_FAILED"
  | "ALLOWED";

type TrustedAuthzEvent = {
  eventId: string;
  requestId: string;
  producerService: string;
  actorId: string;
  principalType: PrincipalType;
  tenantId: string;
  action: Action;
  resourceType: string;
  resourceFingerprint: string | null;
  effect: AuthzEffect;
  reasonCode: ReasonCode;
  policyVersion: string;
  eventTimeMs: number;
  // True only when resource tenant and actor membership were
  // verified against trusted PIP/DB.
  resourceTenantMismatchVerified: boolean;
  sessionFingerprint: string | null;
  sourceNetworkBucket: string | null;
  executionOutcome: ExecutionOutcome;
  sideEffectCommitted: boolean;
};

type CollectorEnvelope = {
  authenticatedProducerId: string;
  ingestTimeMs: number;
  schemaVersion: 1;
  payload: TrustedAuthzEvent;
};

const HIGH_RISK_ACTIONS = new Set<Action>([
  "document:delete", "document:export",
  "tenant:grant-role", "audit:purge", "payment:refund",
]);
const ALLOWED_SERVICES = new Set(["documents-api", "payments-api"]);
```

**Never assume `TrustedAuthzEvent` is trusted simply because of its type name.** It becomes trustworthy **only after** the transport/collector verifies the producer, producer-service binding, schema, tenant/resource sources, and required fields; TypeScript compile-time types do not validate external JSON.

### 11.1. Minimize Before Shipping to SIEM

- **Never collect raw Authorization/Cookies**, signed URLs, API keys, document bodies, or full stack traces.
- **Never log full URLs** when routes carry sensitive IDs, emails, or query strings; prefer route templates and fingerprints.
- **Never use plain SHA-256** on emails/IDs with small predictable spaces: vulnerable to dictionary brute force. Use keyed HMAC with key management/rotation and tenant-scoped domain separation where appropriate.
- **Never treat raw IPs as identities**: IPs can reflect NAT/proxies/VPNs; store bucketed/derived features with TTLs to curb privacy risk.
- **ReasonCode and severity** are internal data that can reveal ACLs; restrict access to dashboards/audits.
- **Security telemetry datasets** require dedicated retention, lawful basis, access controls, encryption, and auditing; never retain indefinitely by default.

### 11.2. Verify Producers, Never Trust X-Forwarded-For

If a gateway resolves source IPs, accept them only from a **configured trusted proxy chain**, stripping client-added `Forwarded`/`X-Forwarded-For` headers. For non-browser workloads, mTLS/service-token binding matters far more than IP. Alerts built on self-asserted IPs lead to **false attribution** and blocking innocent users.

## 12. Validating Events Before Counting

Collector-side pseudocode example:

```ts
// Helpers like verifyProducerBinding, schemaV1Validate,
// durableDedupStore, and hmacResourceKey are implemented externally.
async function normalizeTrustedAuthorizationEvent(
  incomingBytes: Uint8Array,
  transportIdentity: VerifiedWorkloadIdentity,
  nowMs: number
): Promise<CollectorEnvelope | null> {
  if (!Number.isSafeInteger(nowMs) || nowMs < 0) return null;
  if (incomingBytes.byteLength > MAX_AUDIT_EVENT_BYTES) {
    await auditRejectedTelemetrySafely("EVENT_TOO_LARGE");
    return null;
  }
  const parsed = parseAuthorizationEventJsonStrict(incomingBytes);
  if (!parsed.ok || !schemaV1Validate(parsed.value)) {
    await auditRejectedTelemetrySafely("SCHEMA_INVALID");
    return null;
  }
  const e = parsed.value;
  if (!verifyProducerBinding({
    transportIdentity,
    producerService: e.producerService,
    declaredSchema: 1,
  })) {
    await auditRejectedTelemetrySafely("UNTRUSTED_PRODUCER");
    return null;
  }
  if (!ALLOWED_SERVICES.has(e.producerService) ||
      !isCanonicalServerAction(e.action) ||
      !isCanonicalReasonCode(e.reasonCode) ||
      !validOpaqueId(e.eventId) ||
      !validOpaqueId(e.actorId) ||
      !validOpaqueId(e.tenantId) ||
      !validEventTime(e.eventTimeMs, nowMs)) {
    await auditRejectedTelemetrySafely("EVENT_FIELDS_INVALID");
    return null;
  }

  // Event ID scoped by source/tenant uses unique storage so at-least-once
  // delivery never double-counts. Duplicate TTL contract must cover the
  // maximum permitted replay window.
  const inserted = await durableDedupStore.tryInsert({
    producerService: e.producerService,
    tenantId: e.tenantId,
    eventId: e.eventId,
  });
  if (!inserted) return null; // Valid duplicate.

  // Never forward untrusted/free-form headers, raw URLs, or payloads.
  const safeEvent = projectCanonicalAuthzEvent(e);
  return {
    authenticatedProducerId: transportIdentity.id,
    ingestTimeMs: nowMs,
    schemaVersion: 1,
    payload: safeEvent,
  };
}
```

**Atomicity note:** This example separates dedup and forwarding for readability. Production code must persist **dedup state and accepted events** under a durable/idempotent protocol; recording "seen" and crashing before forwarding to the detector loses the event permanently. You can enforce a unique constraint on the event store and emit from a committed outbox/stream rather than treating a standalone `tryInsert` helper as an end-to-end transaction.

**Clocks:** `eventTimeMs` is stamped by trusted services yet can suffer skew. The collector needs bounded skew, a late-event policy, and its own ingest timestamp, never trusting client HTTP timestamps. Detection windows can run on **ingest time** for simplicity, or event time/watermarks when bounded lateness is managed.

## 13. Grouping and Time Windows

### Grouping Keys and Aggregation Scopes

There is no single grouping key:

| Group Key | Primary Signal |
| --- | --- |
| `actor + tenant + action` | BOLA sweeps, deny bursts on the same action |
| `actor + tenant` | Sequences probing multiple high-risk actions (BFLA) |
| `actor + session` | Continued requests after revocation |
| `tenant + action + source cohort` | Multiple principals probing the same endpoint, possible credential abuse |
| `resource + tenant + actor cohort` | Multiple principals probing one restricted resource |
| `service + policy version + action` | Policy rollout bugs and global DENY spikes |

**Grouping keys should be tenant-scoped** wherever applicable; if an actor belongs to multiple tenants, never blindly merge North and South permissions and baselines. For global SOC views, correlate across tenants via an authorized **security-only service**, never exposing cross-tenant actors/resources inside a tenant admin dashboard.

### True Sliding Windows

At time T, a 5-minute window contains valid events with `ingestTimeMs` in `(T - 5 min, T]`. Each event is **already deduplicated**, and 10-minute windows must be computed independently or from sufficiently long state:

```text
T = 10:10:00
Window 5m:  (10:05:00, 10:10:00]
Window 10m: (10:00:00, 10:10:00]

PERMIT: counted in attemptCount
DENY:   counted in attemptCount and denyCount
INDETERMINATE: never mixed into DENY ratio
AUTHN_FAILED: separate authentication detection pipeline
```

For late or out-of-order data, define watermarks and late-event handling explicitly. A real-time detector may alert early on processing time and **adjust/annotate** when late events arrive, rather than silently rewriting severity using client timestamps. At scale, use a stream processor with state TTLs, partitioning, backpressure, and persisted state instead of unbounded in-memory arrays.

## 14. TypeScript Model: Feature Windows and Rule Detector

Rather than looping over HTTP 403 counts, the rule engine consumes **window summaries computed from the trusted normalized stream**. Every summary must carry provenance, metric definitions, and grouping keys.

```ts
type WindowFeatures = {
  attempts: number;          // PERMIT + DENY
  denies: number;
  distinctDeniedResources: number;
  distinctDeniedActions: number;
  highRiskDenies: number;
  verifiedCrossTenantDenies: number;
  revokedSessionDenies: number;
};
type DetectionSnapshot = {
  actorId: string;
  principalType: PrincipalType;
  tenantId: string;
  action: Action | "MULTIPLE";
  fiveMinute: WindowFeatures;
  tenMinute: WindowFeatures;
  asOfMs: number;
  policyVersion: string;
  evidenceEventIds: readonly string[]; // bounded IDs, no raw payloads.
  verifiedEnforcementViolation: boolean;
};
type Severity = "low" | "medium" | "high" | "critical";
type AlertCandidate = {
  ruleId: string;
  severity: Severity;
  confidence: "low" | "medium" | "high";
  evidence: readonly string[];
  explanation: string;
};

function validNonnegative(n: unknown): n is number {
  return typeof n === "number" && Number.isSafeInteger(n) && n >= 0;
}
function validFeatures(w: WindowFeatures): boolean {
  return Object.values(w).every(validNonnegative) &&
    w.denies <= w.attempts &&
    w.distinctDeniedResources <= w.denies &&
    w.distinctDeniedActions <= w.denies &&
    w.highRiskDenies <= w.denies &&
    w.verifiedCrossTenantDenies <= w.denies &&
    w.revokedSessionDenies <= w.denies;
}
function detectUnusualDenials(
  s: DetectionSnapshot
): AlertCandidate[] {
  if (!validFeatures(s.fiveMinute) ||
      !validFeatures(s.tenMinute) ||
      !validNonnegative(s.asOfMs)) return [];

  const five = s.fiveMinute;
  const ten = s.tenMinute;
  const candidates: AlertCandidate[] = [];
  if (five.attempts >= 15 &&
      five.distinctDeniedResources >= 12) {
    candidates.push({
      ruleId: "R1_RESOURCE_SWEEP",
      severity: "medium",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Many distinct resources DENIED within 5 minutes",
    });
  }
  if (ten.attempts >= 30 && ten.denies >= 25 &&
      ten.denies / ten.attempts >= 0.80) {
    candidates.push({
      ruleId: "R2_DENY_BURST",
      severity: "medium",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "High DENY ratio with sufficient sample size",
    });
  }
  if (ten.highRiskDenies >= 3) {
    candidates.push({
      ruleId: "R3_PRIVILEGED_PROBING",
      severity: "high",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Multiple attempts at sensitive actions DENIED",
    });
  }
  if (ten.verifiedCrossTenantDenies >= 1) {
    candidates.push({
      ruleId: "R4_VERIFIED_TENANT_MISMATCH",
      severity: "high",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Trusted PIP confirmed cross-tenant boundary violation",
    });
  }
  if (five.revokedSessionDenies >= 5) {
    candidates.push({
      ruleId: "R5_REVOKED_SESSION_RETRIES",
      severity: "medium",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Revoked session continues sending requests",
    });
  }
  if (s.verifiedEnforcementViolation) {
    candidates.push({
      ruleId: "R6_DENY_WITH_SIDE_EFFECT",
      severity: "critical",
      confidence: "high",
      evidence: s.evidenceEventIds,
      explanation: "DENY yet PEP/DB/outbound produced a side effect",
    });
  }
  return candidates;
}
```

### Why Is This Design Easy to Test?

- Pure function: identical `DetectionSnapshot` yields identical alert candidates without making HTTP calls or altering IAM.
- Consumes summaries solely from the **trusted stream**, never `clientClaimedDeniedCount`.
- Validates non-negative counts and denominators, preventing division by zero.
- R1 measures **distinct** denied resources; R2 enforces attempt/deny floors.
- R3 aggregates by actor+tenant across **multiple sensitive actions**; R4 relies on verified mismatches.
- R6 requires **correlating decision and execution evidence**, not merely a 403 response.

**What must be implemented outside this function:** Accurate windowing/grouping, source and evidence freshness verification, deduplication, distinguishing actor vs. session vs. workload, baseline tuning, rule suppression, and SOC routing. Returning `[]` on invalid inputs **must never hide telemetry failures**: the collector must emit a separate **data-quality/security-pipeline alert**.

## 15. Aggregators, Data Integrity, and Preventing Detector Evasion

A production aggregator must uphold these invariants:

1. **Count both PERMIT and DENY** in `attemptCount`; count only DENY in the numerator.
2. **Never use HTTP status as effect** or status 404 as proof of missing permissions.
3. **Distinct** operates on normalized/HMAC resource keys, never raw URL queries.
4. **Unique events** keyed by source + eventId with durable state; producer retries must never multiply counts.
5. **Clear grouping**: actor+tenant+action for R1/R2; actor+tenant for R3/R4; actor+session for R5.
6. **Accurate time windows**: 5-minute/10-minute bounds on trusted collector time, with late-event handling and retention.
7. **Schema/canonicalization**: unknown actions, invalid reasons, empty tenants, or missing source identities must never fall into a valid actor's group.
8. **Resource mismatch** is true only when proven by trusted authorization facts, never client body claims.
9. **Bounded state**: cap groups/events/evidence IDs in memory using partitioning/quotas/backpressure without silently dropping sensitive logs.
10. **Prevent baseline poisoning** from abnormal traffic; rule versions/suppressions require review.

### Example Summary Algorithm (Pseudocode)

```ts
function summarizeWindow(
  events: readonly CollectorEnvelope[],
  fromExclusiveMs: number,
  toInclusiveMs: number
): WindowFeatures {
  const relevant = events.filter(e =>
    e.ingestTimeMs > fromExclusiveMs &&
    e.ingestTimeMs <= toInclusiveMs &&
    (e.payload.effect === "PERMIT" ||
     e.payload.effect === "DENY")
  );
  const denied = relevant.filter(e => e.payload.effect === "DENY");
  const fingerprints = denied
    .map(e => e.payload.resourceFingerprint)
    .filter((id): id is string => !!id);
  return {
    attempts: relevant.length,
    denies: denied.length,
    distinctDeniedResources: new Set(fingerprints).size,
    distinctDeniedActions: new Set(
      denied.map(e => e.payload.action)
    ).size,
    highRiskDenies: denied.filter(e =>
      HIGH_RISK_ACTIONS.has(e.payload.action)
    ).length,
    verifiedCrossTenantDenies: denied.filter(e =>
      e.payload.resourceTenantMismatchVerified === true
    ).length,
    revokedSessionDenies: denied.filter(e =>
      e.payload.reasonCode === "SESSION_REVOKED"
    ).length,
  };
}
```

**Intentional limitation:** This function assumes `events` are **already verified, deduplicated, share the same grouping scope, and fit within a bounded window**. Never pass a system-wide event array to summarize one actor; production requires partitioned stream state. Snapshots for R1/R2 use key actor+tenant+action; R3 snapshots must use key actor+tenant with `action="MULTIPLE"`. Never take `highRiskDenies` from a single low-risk action and mistake it for an aggregate across actions.

## 16. From Rule Candidates to Actionable Alerts

The rule detector emits **candidates**, not confirmed incidents. An **alert coordinator** sits ahead of ticket creation or paging the SOC.

```mermaid
flowchart LR
    A[Verified decision events] --> B[Window + baseline]
    B --> C[Rule candidates]
    C --> D[Confidence/context enrichment]
    D --> E{Suppression / existing case?}
    E -->|Duplicate| F[Update existing alert evidence]
    E -->|New| G[Create scoped alert]
    F --> H{Escalate?}
    G --> H
    H --> I[Notify SOC / case queue]
    I --> J[Human triage]
    J --> K[Investigate + safe response]
```

### Minimum Alert Fields

| Field | Example | Purpose |
| --- | --- | --- |
| `alertId` | `alert-0038` | Case reference |
| `ruleId` | `R1_RESOURCE_SWEEP` | Specific rule |
| `severity/confidence` | medium/medium | Triage priority, not a verdict |
| `actorFingerprint` | `actor-hmac-21` | Look up actor via authorized workflow |
| `tenantId` | North | Investigation scope |
| `action/resourceType` | document:read/document | Context |
| `firstSeen/lastSeen` | UTC timestamps | Timeline construction |
| `attempts/denies/distinct` | 27/25/21 | Quantitative evidence |
| `policyVersion` | documents-authz-v104 | Check rollouts |
| `evidenceEventIds` | 5–20 event IDs | Trace back to audits without raw payloads |
| `alertState` | open/triaging/resolved | Workflow tracking |
| `suppression/relatedCaseId` | link rather than duplicate | Prevent alert fatigue |

### Confidence Is Not Severity

**Severity** measures potential impact and urgency; **confidence** measures strength of evidence. One attempt at `tenant:grant-role` has **high potential impact** yet **low confidence** that it is an attack (it could be a UX mistake). A `DENY yet write committed` has critical severity and high confidence **once joined with a trusted execution record**.

Publish both axes rather than collapsing them into an unexplainable single score. Increase severity for restricted resources, destructive actions, anomalous data exports/commits, multiple sources/sessions, or confirmed enforcement failures.

## 17. Deduplication, Cooldowns, and Preventing Alert Storms

One actor can trigger 500 DENYs on the same rule in 1 minute. The SOC does not want 500 tickets; it wants **one updated alert** with counts and timelines.

### Alert Key

Example internal key:

```text
dedupeScope = hash(
  ruleId,
  actorFingerprint,
  tenantId,
  actionOrActionFamily,
  resourceType,
  caseTimeBucket
)
```

For R1, group by actor+tenant+action/resource type. For R3, group by actor+tenant+privileged-action-family. For R6, correlate by **specific requestId/operationId** rather than merging two unrelated security enforcement failures into one "deny burst."

**Never dedupe forever**: if activity resumes after a quiet period or escalates, open a new case or reopen the existing case per policy. Alert keys must avoid leaking raw actor/resource IDs in logs/URLs and must prevent duplicates across multiple detector replicas.

### Coordinator Pseudocode

```ts
// PSEUDOCODE: atomic database/upsert + outbox for external notifications.
async function coordinateSecurityAlert(
  snapshot: DetectionSnapshot,
  candidate: AlertCandidate
) {
  if (!isTrustedDetectionSnapshot(snapshot) ||
      !isKnownRuleId(candidate.ruleId)) {
    return { action: "rejected-input" };
  }
  const tenantId = snapshot.tenantId;
  const dedupeKey = deriveScopedAlertKey({
    tenantId,
    actorId: snapshot.actorId,
    action: snapshot.action,
    ruleId: candidate.ruleId,
    timeBucket: bucketForRule(candidate.ruleId, snapshot.asOfMs),
  });

  const result = await alertStore.upsertAtomically({
    dedupeKey,
    tenantId,
    actorReference: pseudonymizeActor(snapshot.actorId, tenantId),
    ruleId: candidate.ruleId,
    severity: candidate.severity,
    confidence: candidate.confidence,
    evidenceEventIds: limitEvidenceIds(
      snapshot.evidenceEventIds, 20
    ),
    asOfMs: snapshot.asOfMs,
    policyVersion: snapshot.policyVersion,
    // Atomic upsert updates counts/evidence and enqueues notify ONLY
    // if new, escalated, or reopened per cooldown contract.
  });

  if (result.notify) {
    await enqueueSocNotificationViaOutbox({
      alertId: result.alertId,
      tenantId,
      severity: result.severity,
      reason: candidate.ruleId,
    });
  }
  return { action: result.created ? "created" : "updated",
    alertId: result.alertId };
}
```

In production, **alert store upsert and notification outbox** should be transactional or reconciled. If saving the alert succeeds yet sending the notification fails, never lose the alert or spam infinitely; relay retries by alert ID, and notification receivers stay idempotent. If an alert escalates from medium to critical during cooldown, **never suppress the escalation**.

### Sensible Rate Limiting

- Rate-limit **notifications** sent to SOC by rule/tenant/actor without discarding underlying raw audit evidence.
- Use **per-rule quotas**, burst allowances, and severity priority; critical alerts must not be throttled like low ones.
- When flooding exceeds thresholds, collapse into an **aggregated storm alert** while retaining source statistics.
- Cap cardinality (many actors/resource IDs) using partitioned state stores/quotas; emit a separate `detector-degraded` signal if drops occur.
- Never let one tenant's alert flood starve or obscure alerts from another tenant; isolate per tenant and allocate capacity fairly.

## 18. False Positives: Distinguishing Bugs, UX Issues, and Probing

| Scenario | Why Many DENYs Might Not Be an Attack | How to Evaluate |
| --- | --- | --- |
| New frontend calls unauthorized actions in bulk | Legitimate UI permission probing, poor design | Check deploy timestamps, app version, action family |
| IAM/ACL migration | Broad permission changes reject many users | Check change window, policy version, migration health |
| Batch job retries the same failing record | High denyCount yet low distinct resources | Check idempotency key, job ID, retry schedule |
| User opens bookmark to revoked document | A few DENYs post-revocation | Check session/device/time and whether probing follows |
| New role incompatible with old app | Deny spike tied to role/version | Check rollout cohort, device/app version |
| Authorized security testing | Authorized testers running negative tests | Change ticket/test principal, **TTL-bound** allowlist with audit |
| Large tenant with high API traffic | High absolute DENY count | Use ratios, per-role/action baselines, and minimum samples |
| User lacks sufficient MFA | Context denial prior to step-up | Correlate step-up challenges/successes |

**Never indefinitely whitelist all security testers.** Test principals should carry trusted tags with scoped actions/tenants/time windows and remain in raw audits. Notifications may be suppressed for approved tests while preserving evidence; a compromised tester account can still cause incidents.

### Detector Quality Metrics

- **Precision / false-positive rate**: what share of alerts actually warranted investigation, using reliable labels?
- **Recall / missed incidents**: were confirmed incidents missed?
- **Time-to-detect**: elapsed time from behavior to actionable alert.
- **Time-to-triage / close**: can the SOC keep up?
- **Alert volume** by tenant/rule/severity and deployment timestamps.
- **Data completeness**: rates of dropped events, duplicates, invalid schemas, and late arrivals.
- **Coverage**: how many PEP authorization paths emit proper decisions/outcomes.

Never judge detector quality solely by "fewer alerts"—the detector could be losing telemetry, over-suppressing, or blind to high-risk paths.

## 19. Correlating with Other Signals

Unusual DENYs may be part of a broader chain:

```text
Authentication:
  repeated 401s / failed logins / anomalous token refreshes

Authorization:
  many distinct-object DENYs / privileged action probes

Execution:
  unusual PERMITs / export jobs / data transfers / role grants

Security posture:
  MFA resets / session revocations / role changes / policy rollouts
```

Correlate via **trusted actor/session/workload identifiers, requestId/traceId, tenant, action, resource fingerprint, and timestamps**. However:

- 401/login failures belong to **authn telemetry**; never alter the `denyRatio` denominator with them.
- Large exports may be legitimate; verify actor, resource, and policy.
- Same IP does not prove same user (NAT/proxy/VPN).
- Same user across devices does not prove account compromise.
- Multiple principals hitting the same restricted resource may simply be a broken shared link rather than a coordinated attack.

**A good security alert helps humans verify hypotheses**, rather than fabricating attack narratives from weak correlations.

## 20. R6: Detecting DENY When Side Effects Already Occurred

This signal **differs fundamentally** from probing. For instance, the PEP returned `FORBIDDEN` yet the DB row was updated, a queue job was published, or sensitive data was transmitted.

```mermaid
sequenceDiagram
    actor C as Client
    participant API as Service PEP
    participant PDP as PDP
    participant DB as DB / Outbox
    participant AUD as Audit correlator
    C->>API: PATCH order O17
    API->>PDP: authorize order:update
    PDP-->>API: DENY
    API-->>C: 403 Forbidden
    Note over DB: Anomalous if DB still commits
    DB-->>AUD: transaction.committed (same requestId)
    API-->>AUD: authz.decision DENY (same requestId)
    AUD->>AUD: Correlate operation/resource/transaction
    AUD-->>AUD: Critical enforcement violation candidate
```

**Criteria for a verified violation:**

1. Both the `DENY` decision and execution outcome originate from **verified sources**.
2. They share the **same operation/action/resource/tenant/transaction**, not merely a reused `requestId`.
3. The outcome is a **real committed/delivered side effect** following the decision or violating a guard, not an uncommitted audit intent/attempt.
4. Multi-step operations have explicit rules: one sub-action PERMIT and another sub-action DENY must not be misjoined.
5. The correlator accounts for retries, duplicate events, out-of-order arrivals, and cancellations.

Having only `decision=DENY` and a 403 response **does not yet confirm a side effect committed**. When suspicious, raise a lower-confidence `potential-enforcement-mismatch` alert requiring DB/outbox/storage/delivery verification; apply the verified label only when evidence is complete.

### Stopping at the Root Matters More Than Alerting Alone

For writes, use service-level PEPs, pre-side-effect authorization, tenant-scoped SQL/CAS, and commit-time transaction revalidation. For events/workers, verify permissions at both producer and **consumer execution**, never trusting stale roles inside messages. Never use alerting to compensate for a known enforcement-point bypass.

## 21. Authorization for Viewing and Acting on Security Alerts

Security alerts themselves contain sensitive data: actors, tenants, resource fingerprints, request patterns, policy reasons, and device/session details. Accordingly:

| Principal | Suggested Least Privilege | Should Not Automatically Do |
| --- | --- | --- |
| Tenant admin North | View North summary alerts per policy | View South actors/resources |
| SOC analyst | View alerts in assigned tenants/queues | Export all raw user telemetry |
| Incident responder | Enrich event IDs, open investigations, propose containment | Revoke sessions without approval when policy requires it |
| Security engineer | Tune detection rules and validation | Disable audits/detectors without review |
| Platform SRE | View pipeline health/backpressure/drop metrics | View raw sensitive alert payloads unnecessarily |
| Auditor | Read decision histories and case handling | Edit/delete recorded audits |

**Never include raw resource IDs/PII in email/chat notifications.** Link to dashboards with their own authorization, tenant scoping, expiring access, and immutable audits. When a central SIEM holds multi-tenant data, enforce read permissions by tenant, purpose, and role; never equate "has SOC access" with sharing everything across all developers.

### Permissions to Modify Detection Rules

Lowering thresholds or suppressing rules can blind monitoring. Require a dedicated `security-rule:update` role, code review/approval, tickets, versioning, canaries, expirations, and audits. Never let an alerted user adjust rules to conceal their own behavior.

## 22. Runbook-Driven Investigation

Follow a verifiable triage sequence:

1. **Verify alert provenance**: rule ID, emitter/collector health, policy version, evidence IDs, dedupe/late-event rates.
2. **Establish scope**: tenant, actor/workload, action, resource type, session/source, time window; never infer true identity from IP alone.
3. **Read the timeline**: when activity started, DENY/attempt/distinct-resource counts, burst rates, and severity.
4. **Correlate changes**: UI/API deploys, policy bundle rollouts, IAM/ACL migrations, session revocations, maintenance, or authorized tests.
5. **Inspect resources**: does the object exist, does the actor belong to the tenant/ACL, is the action high-risk—without letting triage analysts bypass permissions ad hoc.
6. **Check real impact**: were there any PERMITs, exports, writes, queues, or deliveries in the sequence? Verify via DB/outbox/storage/jobs/audits.
7. **Assess confidence**: operational bug, user error, broken automation, misconfiguration, or deliberate probing? Document unknowns explicitly.
8. **Choose proportionate action** with approval/rollback if affecting sessions, traffic, or data.
9. **Record case notes and disposition**: true positive, false positive, benign authorized testing, or unknown, linking change tickets and approvers.
10. **Postmortem follow-up**: add negative tests, fix PEP/ACL/policy or tune rules; measure effectiveness and close with evidence.

### Decision Example

If Binh logs 30 DENYs opening a single page due to a new frontend misusing feature gates, triage can verify the app version/deploy and ask frontend to fix it. If Binh probes 45 document IDs and then requests `tenant:grant-role` from an unfamiliar session, the SOC should prioritize verifying the account/session, potential impact, and containment—without jumping to "Binh is definitely an attacker."

## 23. Automated Responses and Operational Safety

Alerts do not automatically mean locking accounts. **Responses** scale by tier:

| Tier | Suggested Action | Risks to Manage |
| --- | --- | --- |
| **Observe** | Log case, increase sampling/monitoring | Avoid storing unnecessary PII |
| **Investigate** | SOC review, correlate changes, ask service owners | Never access out-of-scope data |
| **Step-up** | Require stronger authentication for risky actions | Do not assume missing MFA equals attack |
| **Rate-limit** | Throttle by actor/session/client per policy | NAT/shared accounts, impacting legitimate users |
| **Contain** | Revoke sessions/tokens, temporarily suspend principal or workload | Needs confidence/approval, rollback/appeal |
| **Fix** | Close bypass route, fix object checks, roll back broken policy | Changes must be tested and owned |
| **Incident** | Declare security incident on confirmed cross-tenant leak or DENY+committed side effect | Preserve evidence and chain of custody |

**Never automatically revoke users or lock tenants solely because R1/R2 crossed a threshold**, especially in multi-tenant production environments. Attackers can deliberately forge DENYs or trigger alert floods to DoS other accounts. For critical actions with strong evidence, automation may invoke a **separately designed, approved, and tested guard**, rather than giving the detector broad admin powers.

### Fail-Safe When Alerting Systems Fail

- Detector down: authorization PEP still DENYs/permits per its own policy; monitor `telemetry/alerting degraded`.
- SIEM unreachable: buffer/queue durably within bounds, prioritize criticals, never drop silently.
- Rule engine overloaded: bounded queues/backpressure/per-tenant partitions, emit dropped-event metrics and pipeline health alerts.
- New event schemas: quarantine or use versioned parsers; never coerce `unknown effect` into PERMIT or valid DENY.
- Dedupe store fails: avoid spawning thousands of alerts; manage retries and transparent loss modes.
- Alert notification fails: alert cases remain durably stored, notifications retry idempotently.
- Policy/threshold updates: record version and owner; prevent rollouts from blinding detection.

## 24. Covering Every Entry Point and Common Anti-Patterns

### 24.1. Beyond HTTP REST

| Entry Point | Where DENYs Appear | What to Observe |
| --- | --- | --- |
| **REST** | Controller/service/repository PEP | Action, object, tenant, field, response, and side effect |
| **GraphQL** | Field/mutation/query resolvers | Per-field/mutation denials; never treat HTTP 200 as PERMIT |
| **gRPC** | Service/interceptor/handler | gRPC `PERMISSION_DENIED` differs from server decision audits |
| **WebSocket** | Handshake, subscribe, publish, fan-out | Never count every reconnect as BOLA; recipient delivery denials matter |
| **Message/worker** | Consume/execute job, replay, DLQ | Original actor + workload, retryId, and idempotency so denyCount isn't inflated |
| **Batch/export** | List/filter/download/file generation | Denied rows/fields, denial scope, and artifact side effects |
| **Admin CLI/internal tools** | Privileged operations/PDP | Verified workload/human actor, approval, reason, audit |
| **DB/row-level security** | Data-layer policies | Correlates with requests, yet DB denies aren't always PDP decisions |
| **Gateway/WAF** | IP/CSRF/edge policies | Route to separate edge/security telemetry; never mix blindly into RBAC/ABAC DENYs |

In **GraphQL**, a single HTTP 200 response can contain many field-level authorization errors; aggregators need event-level semantics to avoid missing them. In **WebSockets**, an unauthorized subscribe can be DENIED while delivery still requires PEP checks at send time. In **workers**, queues can redeliver the same job multiple times; without deduplication, detectors mistake retry storms for repeated attack attempts.

### 24.2. Anti-Patterns and Fixes

| Anti-Pattern | Why Dangerous? | Fix |
| --- | --- | --- |
| Alert on every HTTP 403 | Noisy, vulnerable to alert floods | Use trusted authz decisions + windows |
| Equate 401/403/404/5xx with DENY | Wrong semantics, breaks triage | Separate authn/authz/availability/responses |
| Trust `userId` or `tenantId` from request body in audits | Spoofs actors or triggers alerts on others | Source principals and tenant facts from verifier/PIP |
| Trust raw `X-Forwarded-For` | Misattribution / false blocks | Trusted proxy chain; IP is secondary |
| Pool all tenants into one unscoped baseline | Large tenants drown small ones, leaks data | Scope per tenant/role/action; separate SOC correlation |
| Count only `denyCount` | Batch retries mistaken for probing | Distinct resources, ratios, reasons, baselines |
| Compute ratios on 1-request samples | 100% yet meaningless | Minimum attempts/denies |
| Watch only HTTP statuses, skip GraphQL/WebSocket/worker | Blind to bypass paths | Instrument PEPs at every entry point |
| Log raw URLs/bodies/tokens | Leaks credentials/PII | Pseudonymization, route templates, HMAC |
| Use unkeyed hashes for emails | Vulnerable to dictionary attacks | Keyed HMAC with scoped keys |
| Use raw user/resource IDs as metric labels | Cardinality explosion / PII leak | Bounded labels, separate audit references |
| Broker redeliveries inflate `denyCount` | False alerts | Durable event dedup/idempotency |
| Detector uses client timestamps | Windows can be manipulated | Trusted collector time, late-event policies |
| Multiple detector replicas spawn duplicate tickets | SOC spam | Atomic alert upsert + dedupe keys |
| Cooldown blocks critical escalation | Misses emerging severe incidents | Escalate on severity increase |
| Silence all alerts during deployments | Masks real attacks | Scoped, time-bound, audited suppressions |
| Unversioned/unapproved rule changes | Silently blinds monitoring | Change control, canaries, audits |
| Auto-lock users on deny bursts | Attackers can DoS legitimate users | Human triage, risk-based reversible responses |
| Auto-scan raw resources during triage | Privilege escalation, tenant leaks | Scoped investigation PEPs |
| Alert claims `attack confirmed` from DENY alone | Misstates intent | Severity + confidence, evidence-based wording |
| Log only decisions, skip execution outcomes | Misses DENY+commit bugs | Correlate commit/delivery audits |
| Mistake `pending` outbox for committed data | False criticals | Verify durable transaction outcomes |
| Alert pipeline fails with no health alarm | Blind monitoring | Separate telemetry coverage/lag/loss monitors |
| Treat closed alert cases as proof PEP has no bugs | Misses side effects or coverage gaps | Verify decision, DB/queue/delivery, and PEP evidence |

## 25. Test Matrix for Security Alerts on Unusual Denies

**Default fixture:** Tenant North has Binh (`viewer@North`, reader ACL D42, no permission on D43), Lan (owner D42, `editor@North`), Minh (`operator@North` lacking `document:export` on restricted). South has Hoa and restricted D99. `documents-api` emits trusted PEP/PDP events from verified tokens, server-mapped actions, and DB tenant/resource facts; collector verifies source + schema and dedupes event IDs; detector runs rules R1–R6 from Section 9. 5-minute and 10-minute windows use trusted ingest time. Unless noted otherwise, policy/telemetry are healthy, resource fingerprints are stable within tenant, and audits contain no raw payloads.

| Case | Scenario | Verification Target |
| --- | --- | --- |
| 1 | Binh validly reads D42 | `PERMIT`, does not increment denyCount |
| 2 | Binh reads D43 once by misclicking | `DENY` audited, does not auto-create incident |
| 3 | Binh hits D43 20 times due to UI retry | High denyCount, distinct resources=1; R1 does not fire |
| 4 | Binh probes 12 distinct docs, 15 total attempts in 5m | R1 candidate if 12 unique verified DENYs |
| 5 | Binh probes 11 distinct docs in 5m | R1 does not fire per illustrative threshold |
| 6 | 12 distinct docs DENIED yet only 14 attempts | R1 does not fire (minimum sample) |
| 7 | 25 DENYs out of 30 attempts/10m | R2 candidate, ratio ≥ 0.80 |
| 8 | 24 DENYs out of 30 attempts/10m | R2 does not fire (denyCount under 25) |
| 9 | 29 attempts all DENY | R2 does not fire (under 30 attempts) |
| 10 | 1 DENY / 1 attempt | 100% ratio does not trigger R2 |
| 11 | 25 DENYs / 40 attempts | R2 does not fire (ratio too low) |
| 12 | 32 DENYs / 40 attempts | R2 candidate with ratio=0.80 |
| 13 | Binh calls `tenant:grant-role` 3 times/10m | R3 candidate when server classifies high-risk |
| 14 | Binh tries one high-risk action once | Below R3, may audit/enrich |
| 15 | Binh tries 3 distinct high-risk actions/10m | R3 candidate per actor+tenant despite differing actions |
| 16 | Client sends `highRisk=true` on read action | Does not trigger R3; uses trusted catalog |
| 17 | Client sends body `action=tenant:grant-role` to GET D42 | Server maps `document:read`; no forged action |
| 18 | Binh tries South's D99, PIP confirms mismatch | R4 candidate, authoritative tenant facts |
| 19 | URL contains South yet object ID does not exist | Never sets `verifiedCrossTenant=true` without verified object |
| 20 | Body sends forged `resourceTenant=South` | Never treated as trusted cross-tenant evidence |
| 21 | Binh holds valid memberships in both North and South | Valid access is not labeled cross-tenant probing |
| 22 | Binh's session revoked, sends 5 DENIED requests same session/5m | R5 candidate |
| 23 | 5 `SESSION_REVOKED` DENYs from 5 different sessions | Never merged into one R5 session alert |
| 24 | New active session, D43 ACL still ungranted | Object deny stays distinct from SESSION_REVOKED |
| 25 | PDP DENYs, DB unchanged | No R6 enforcement violation |
| 26 | PDP DENYs yet same transaction commits order update | Critical R6 if correlation verified |
| 27 | PDP DENYs, outbox only logged `attempted` then rolled back | Never mistaken for committed side effect |
| 28 | PDP DENYs yet WebSocket sends private event to recipient | R6 if delivery verified |
| 29 | Separate PERMIT sharing `requestId` validly commits | Not misjoined with another sub-operation's DENY |
| 30 | HTTP 403 from WAF IP block, PDP did not run | Routed to WAF telemetry, not fabricated authz DENY |
| 31 | HTTP 401 from bad credentials | Separate AuthN alert pipeline; does not inflate authz attempts |
| 32 | HTTP 404 conceals D43 existence publicly | Internal audit still records `OBJECT_ACL_DENIED` |
| 33 | HTTP 200 GraphQL has `FORBIDDEN` field | Captures field-level deny event; never infers PERMIT from HTTP 200 |
| 34 | gRPC `PERMISSION_DENIED` on distinct business rule | Classified by trusted service event, not status alone |
| 35 | PDP timeout → INDETERMINATE | PEP does not PERMIT; separate detector reliability signal |
| 36 | PIP fails 503 and service fails closed | Never attributed as BOLA probing without evidence |
| 37 | Client submits forged event `actorId=user:lan, effect=DENY` | Collector rejects untrusted client producer |
| 38 | Event from workload without valid transport identity | Event rejected/quarantined |
| 39 | Event claims `producerService` differing from mTLS identity | Rejected for source-to-service mismatch |
| 40 | Event missing `tenantId` or unknown action | Rejected/quarantined; never enters valid group |
| 41 | Event carries raw Bearer token in extra field | Strict schema rejects/redacts; never reaches SIEM |
| 42 | Duplicate eventId from 3x broker retries | Counted as 1 event |
| 43 | Same eventId with differing payload | Detects collision/tampering, never silently merges |
| 44 | Collector writes dedup key then crashes before event store | No permanent loss with atomic outbox/store |
| 45 | Client sets event timestamp 1 day in the past | Windows never governed by client time |
| 46 | Trusted event arrives past watermark | Clear late policy; never silently distorts alerts |
| 47 | Window ends at T, event at exactly T | Included in `(T-W, T]` |
| 48 | Event at exactly T-W | Excluded from half-open start boundary |
| 49 | Ratio denominator includes PERMIT and DENY | Accurate attempts, excluding 401/INDETERMINATE |
| 50 | `distinctDeniedResources` computed from raw URL query | Fails; must use trusted resource fingerprints |
| 51 | HMAC resource ID scoped by tenant and action with stable key | Meaningful distinct count without exposing raw IDs |
| 52 | Unkeyed SHA-256 on emails | Fails anti-dictionary-attack requirement |
| 53 | Large tenant produces more DENYs than small tenant | Per-role/action/tenant baselines; never penalized solely for volume |
| 54 | New frontend release spikes feature-gate denies | Triaged with deploy context / false-positive handling |
| 55 | IAM migration creates DENYs under one `policyVersion` | Correlated with change window while preserving audits |
| 56 | Approved security test scoped by tenant/time | May suppress scoped notifications without deleting evidence |
| 57 | Security test ticket expired yet principal keeps calling | Never suppressed indefinitely |
| 58 | Bot floods 1000 DENYs to spam SOC | Dedupe/cooldown + storm alert without dropping criticals |
| 59 | Medium alert active, critical R6 arrives | Escalates immediately despite cooldown |
| 60 | Two detector replicas process same candidate | Atomic alert upsert prevents 2 cases |
| 61 | Alert store commits, notification relay drops ACK | Idempotent retry, alert never lost or spammed |
| 62 | Detector state fills due to many actor IDs | Bounded state/partitions, emits `detector-degraded` |
| 63 | One actor probes same resource from many IPs | Never creates multiple attackers based solely on IP |
| 64 | Multiple actors behind shared NAT IP | Never merged into one user/accomplice |
| 65 | North admin views alert containing South actor/resource | Denied by tenant-scoped authorization |
| 66 | Alert email includes raw URL with token | Fails; use safe case links |
| 67 | Triage analyst tries downloading unauthorized raw payload | Blocked by PEP; investigations never bypass ACLs |
| 68 | Rule threshold altered by alerted user | Unauthorized; requires change approval/audit |
| 69 | SOC suppresses all platform-wide alerts during deploy | Fails without scope/TTL/review |
| 70 | Detector offline while API PEP remains up | PEP never fails open; fires telemetry-health alarm |
| 71 | SIEM unreachable, buffer fills | Reports loss/degraded while preserving criticals per policy |
| 72 | Auto-revoking user on unverified R1 candidate | Fails; prevents false-alert DoS |
| 73 | R6 confirms unauthorized side effect | Incident response/containment with approval and evidence |
| 74 | Audit log records only decisions, omitting execution outcomes | Fails R6 detection requirement |
| 75 | Tenant alert key lacks tenant scope | Fails due to cross-tenant merge/leak risk |
| 76 | Decision cache applies old PERMIT and PEP skips auditing | Coverage gap caught by health/integration tests |
| 77 | Worker retries same job post-revocation generating 20 DENYs | Correlates retryId/job ID; avoids claiming malicious human |
| 78 | WebSocket subscribe DENIED yet outbound still sends secrets | R6 verified delivery violation; investigate fan-out PEP |
| 79 | Bulk export DENIED yet file still appears in storage | R6 if artifact commit confirmed |
| 80 | Alert metrics label raw `userId`/`resourceId` | Fails privacy/cardinality; use bounded labels |

**Negative testing observation:** Do not assert only `rule candidate present/absent`. For denied operations, inspect responses, DB, object storage, queues/outboxes, WebSocket deliveries, audits, and alert payloads. A `DENY` event where sensitive data was returned or a file was created is an authorization failure, **even if the detector alerted accurately**.

## 26. Automating Detector Testing

### 26.1. Pure Unit Tests for the Rule Engine

First test `detectUnusualDenials` using **deterministic fixtures**. Expected outcomes must come from R1–R6 requirements, never by copying implementation `if` statements as the oracle.

```ts
// Unit test PSEUDOCODE. Framework test helpers assumed, not imported.
const zero = {
  attempts: 0, denies: 0, distinctDeniedResources: 0,
  distinctDeniedActions: 0, highRiskDenies: 0,
  verifiedCrossTenantDenies: 0, revokedSessionDenies: 0,
};

function makeSnapshot(
  fiveMinute: Partial<WindowFeatures>,
  tenMinute: Partial<WindowFeatures>,
  enforcementViolation = false
): DetectionSnapshot {
  return {
    actorId: "user:binh",
    principalType: "user",
    tenantId: "North",
    action: "document:read",
    fiveMinute: { ...zero, ...fiveMinute },
    tenMinute: { ...zero, ...tenMinute },
    asOfMs: 1795856400000,
    policyVersion: "documents-authz-v104",
    evidenceEventIds: ["authz-evt-test"],
    verifiedEnforcementViolation: enforcementViolation,
  };
}

const ruleCases = [
  {
    name: "single accidental deny",
    snapshot: makeSnapshot(
      { attempts: 1, denies: 1, distinctDeniedResources: 1,
        distinctDeniedActions: 1 },
      { attempts: 1, denies: 1, distinctDeniedResources: 1,
        distinctDeniedActions: 1 }
    ),
    expectedRuleIds: [],
  },
  {
    name: "object sweep",
    snapshot: makeSnapshot(
      { attempts: 15, denies: 12, distinctDeniedResources: 12,
        distinctDeniedActions: 1 },
      { attempts: 15, denies: 12, distinctDeniedResources: 12,
        distinctDeniedActions: 1 }
    ),
    expectedRuleIds: ["R1_RESOURCE_SWEEP"],
  },
  {
    name: "deny ratio exactly 80 percent",
    snapshot: makeSnapshot(
      { attempts: 0 },
      { attempts: 40, denies: 32, distinctDeniedResources: 1,
        distinctDeniedActions: 1 }
    ),
    expectedRuleIds: ["R2_DENY_BURST"],
  },
  {
    name: "denied commit",
    snapshot: makeSnapshot(
      { attempts: 1, denies: 1 },
      { attempts: 1, denies: 1 },
      true
    ),
    expectedRuleIds: ["R6_DENY_WITH_SIDE_EFFECT"],
  },
] as const;

for (const t of ruleCases) {
  const actualIds = detectUnusualDenials(t.snapshot)
    .map(candidate => candidate.ruleId).sort();
  assertDeepEqual(actualIds, [...t.expectedRuleIds].sort(), t.name);
}
```

**Unit test limits:** They do not prove events actually came from a trusted PEP, windows calculate correctly, alert dedupes are durable, or cases reach the SOC. Multi-layer integration is required.

### 26.2. End-to-End Integration Test from PEP to Alert

```text
Setup:
  actor Binh@North, lacks ACL for D43...D60
  documents-api emits structured audits
  collector verifies producer identity
  real event store + detector + alert coordinator in test env

Run:
  1. Send valid GET D42 -> PERMIT, audit logged.
  2. Send 15 requests across >=12 distinct private documents.
  3. Verify DB/PDP DENY properly by object+tenant.
  4. Verify audit contains 16 decision events (1 PERMIT + 15 DENY),
     leaking no tokens or document contents.
  5. Simulate broker redelivering 3 event IDs.
  6. Detector processes 16 unique events; 15 DENYs trigger R1 candidate,
     PERMIT remains in attemptCount.
  7. Alert coordinator creates 1 R1 case with accurate counts/evidence.
  8. Send 10 more denied resources; case updates without spamming.
  9. Simulate R6 verified commit with same requestId; severity escalates critical.
 10. Verify idempotent notification, correct tenant scope, and audit.
```

Use a **test clock** to advance 5-minute/10-minute windows and check boundaries at `T-W` and `T`. Never rely on `sleep(5 minutes)` in test suites; use logical clocks/time injection and deterministic event barriers. Test event lateness/out-of-order behavior by controlling ingestion order rather than forging caller timestamps and treating them as trusted.

### 26.3. Property-Based / Metamorphic Invariants

| Invariant | Transformation | Expected Property |
| --- | --- | --- |
| **Duplicate invariance** | Replay same producer+eventId 2–10 times | Distinct/deny counts unchanged |
| **Actor isolation** | Change verified actor ID | Never merges into old actor's group |
| **Tenant isolation** | Change verified tenant ID | Never enters old tenant's baseline/case |
| **Action mapping** | Add `body.action=admin` to a read request | Server action remains read |
| **Order invariance** | Reorder arrivals within allowed lateness | Equivalent summary after watermark |
| **Window boundary** | Shift event just outside 5m | R1 count drops as defined |
| **Minimum sample** | Send 1/1 DENY | No R2 despite 100% ratio |
| **Distinct resource sensitivity** | Keep denyCount, collapse 12 resources to 1 | R1 no longer fires |
| **High-risk catalog** | Client tampers with `isHighRisk` | Does not alter R3 |
| **No fake tenant mismatch** | Change only requested path tenant | Never becomes verified mismatch without PIP |
| **Alert idempotency** | Run two coordinators with same key | Single case and controlled notification |
| **Escalation** | Severity increases medium→critical | Not masked by cooldown |
| **No automatic block on deny-only** | R1/R2 candidate only | Does not auto-revoke/disable user |
| **No sensitive data** | Inject token/email in request | Absent from normalized alerts/metrics |
| **Fail-closed authorization** | SIEM/collector outage | PEP never PERMITs against policy |
| **Enforcement consistency** | PDP DENY on write | Zero unintended DB commits/outbox/deliveries |

Fuzz schemas with malformed JSON, duplicate keys, oversized payloads, unsupported versions, invalid UTF-8, unexpected enums, missing identity/tenant, eventId collisions, timestamp skew, and source spoofing. Track `rejectedTelemetry` and collector health; **never let a single poison event halt ingestion for an entire tenant**.

### 26.4. Data-Quality and Reliability Testing

A detector with sound rules is useless if it loses 40% of telemetry. Test:

- Producer crashes between decision and emission; outbox recovery/reconciliation.
- Stream retries/duplicates, consumer restarts, and checkpoint replays.
- Clock skew, late events, out-of-order events, future `eventTime`.
- Collector/schema migrations with incompatible versions.
- Alert store outages, notification queue backpressure, and replay recovery.
- Tenant cardinality spikes, memory caps, severity-based sampling.
- Policy rollouts spiking DENYs across users, ensuring detector distinguishes them from actor sweeps.
- Low-privilege analysts probing another tenant's alerts via case links/IDs.

**Security signal coverage is an architectural test.** If a path emits no events, the detector cannot spot probing on that path; never mark a rule engine "passing" if REST is instrumented while GraphQL, workers, or WebSockets fail to emit DENYs.

## 27. Case Study Exercises and Answers

Assume rules R1–R6 from Section 9 and that all events below passed through a verified PEP/collector. Binh belongs to North, can read D42, and lacks permissions for D43/D44/...; D99 belongs to South. In this lab, `document:read` is low-risk, while `tenant:grant-role`, `document:export`, and `audit:purge` are high-risk. The detector uses 5-minute and 10-minute windows as described.

### Questions

1. Binh hits D43 once and stops. Should the SOC be paged?
2. Binh hits D43 40 times in 5 minutes due to a broken refresh button. Does R1 fire?
3. Binh probes 12 distinct private documents with 15 attempts/5m. Which rule can fire?
4. Binh triggers 25 DENYs and 5 PERMITs/10m. Does R2 qualify?
5. Binh calls `tenant:grant-role` three times in 10 minutes with no evidence of data leaks. How should the alert be described?
6. Binh accesses `D99@South`, yet `tenantId=South` came only from the body and the PIP found no object. Should `verifiedCrossTenantDenial` be set?
7. Binh's token expired, causing the gateway to return 401 eight times. Are those 8 PDP DENYs?
8. PIP times out, so the service returns 503 without executing the request. Should `denyRatio` increase?
9. The API returns 403 on PATCH yet the DB commits the document update. What must happen?
10. One DENY event from `documents-api` is redelivered three times by the broker after a lost ACK.
11. 30 DENYs occur after a new frontend deployment on the same version across multiple users in North and South.
12. A North analyst receives a link to South's D99 alert sent in error by the SOC.
13. Detector already raised a medium alert; then a verified R6 violation arrives during cooldown.
14. An attacker learns that 12 DENYs auto-disable a user and intentionally triggers DENYs via an endpoint targeting the victim's account.
15. The team wants to log raw URLs/document IDs so the detector can count distincts easily. What design is better?

### Reference Answers

| Q | Conclusion | Explanation |
| --- | --- | --- |
| 1 | Do not auto-page | A single DENY can be benign; logging an audit suffices |
| 2 | No R1 when distinct=1 | Retry storm differs from a resource sweep; reliability alert may fit |
| 3 | R1 candidate | ≥ 15 attempts and ≥ 12 distinct denied resources |
| 4 | Yes, R2 | 25/30 = 83.3% and meets minimum sample |
| 5 | High-severity R3 candidate; confidence awaits evidence | Do not claim confirmed attack from 3 DENYs alone |
| 6 | No | Requires trusted resource tenant mismatch from PIP |
| 7 | No | AuthN failure; separate pipeline and denominator |
| 8 | No | INDETERMINATE/reliability; fail closed without polluting DENY |
| 9 | Critical R6 if verified, plus fix PEP/transaction bug | DENY with side effect is an enforcement violation |
| 10 | Count one event | Durable eventId+producer deduplication |
| 11 | Correlate deployment/policy version | Likely a rollout bug; retain events and verify impact |
| 12 | Deny access by tenant | Alerts need PEP/ACL too; a link is not a capability |
| 13 | Escalate to critical | Cooldowns must never mask severity increases |
| 14 | Never auto-disable on deny-only | Prevents alert-triggered denial-of-service |
| 15 | Key-protected HMAC resource fingerprints | Enables distinct counts without leaking raw IDs/PII |

### Extended Practice Exercise

Design rules for a **multi-tenant SaaS platform** with an API Gateway, GraphQL, WebSockets, and background workers. For each action classify:

- Does it emit **authn**, **authz**, or **execution** events?
- Is the principal a user, workload, or delegated actor?
- Where do object/tenant facts come from, and which policy version applies?
- Is there field-level sensitivity or approval/MFA involved?
- When a user is revoked, could duplicate messages mislead the detector into seeing probing?
- May an alert from North be visible in South's tenant dashboard?
- When the audit collector is unavailable, which services must fail closed and which may accept buffered telemetry?

Have the team write at least **10 deny/permit/indeterminate cases**, **5 cross-tenant cases**, one **DENY yet outbound delivery occurred** test, one **alert storm** test, and one **IAM/ACL rollout false-positive** test, documenting the concrete evidence needed to close or escalate an incident.

## 28. Implementation Checklist for Security Alerts on Unusual DENYs

### 28.1. Authorization and Fact Sources

- [ ] PEP enforces permissions at **server/service/worker/recipient delivery**, never relying on UI buttons.
- [ ] PDP/PEP separates `PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, and authn failures.
- [ ] Every action is server-mapped from route/RPC/operation; never trust `body.action`.
- [ ] Actors/workloads are verified via credentials/sessions with matching audience.
- [ ] Tenant memberships and resource tenant/owner/ACLs come from authoritative PIP/DB.
- [ ] Never treat standalone `403`/`404` as proof of policy DENY or cross-tenant access.
- [ ] Events separate **decision and execution outcome**, with correlation/transaction IDs sufficient for R6 checks.
- [ ] REST, GraphQL, gRPC, WebSockets, workers, exports, and admin tools are all instrumented semantically.
- [ ] On unauthorized writes/deliveries, verify **zero side effects** alongside returning errors.

### 28.2. Telemetry Collection and Security

- [ ] Emitters bind to trusted PEPs; never accept authoritative audit events from clients.
- [ ] Collectors verify producer/service identity via transport credentials and schemas.
- [ ] EventId/requestId, tenant, action, resource fingerprint, reason, policyVersion, and timestamps have clear provenance.
- [ ] Never trust raw `X-Forwarded-For`; use trusted proxy configurations and never equate IPs with actors.
- [ ] Never log tokens, cookies, full URLs/queries, document bodies, secrets, or raw stack traces.
- [ ] Resource/user identifiers are pseudonymized/HMACed with proper scoping, keys, and retention.
- [ ] Dedup state and event stores enforce durability/idempotency; broker retries never multiply counts.
- [ ] Event time, ingest time, clock skew, allowed lateness/watermarks, and window bounds are defined.
- [ ] Telemetry schema versioning, late-event policies, data quality, backpressure, and retention are monitored.
- [ ] Security alert/SIEM dashboards enforce tenant/action/role authorization; links are never capabilities.
- [ ] Evidence queries, case exports, rule/suppression edits, and containment actions are audited.

### 28.3. Detection and Operations

- [ ] R1 measures **distinct denied resources** per actor/tenant/action, not raw volume alone.
- [ ] R2 enforces minimum attempts/denies prior to computing ratios.
- [ ] R3 relies on a server-managed high-risk action catalog.
- [ ] R4 labels verified cross-tenant only when authoritative facts confirm it.
- [ ] R5 avoids double-counting authn failures and authz DENYs for the same session.
- [ ] R6 verifies **same operation/transaction/effect** before concluding DENY+committed.
- [ ] Rules carry versions, owners, thresholds, and appropriate baselines per actor/role/action/tenant.
- [ ] Detector distinguishes users and workloads; retried jobs carry idempotency to cut false positives.
- [ ] Prevent baseline poisoning and forbid open-ended wildcard test/suppression rules.
- [ ] Alerts include severity **and** confidence, counts, time ranges, evidence IDs, and policy versions.
- [ ] Alert dedup/upsert is atomic; cooldowns never suppress critical escalations.
- [ ] Notification retries are idempotent; alert cases persist even if email/chat/notifications fail.
- [ ] Alert on **detector degraded / collector down / events dropped / coverage gaps**.
- [ ] SOC runbooks cover triage, change correlation, evidence checks, response approvals, dispositions, and postmortems.
- [ ] Never auto-lock users/tenants from R1/R2 alone; containment requires policy, confidence, authorization, and rollback.
- [ ] Test alert flooding so one tenant cannot starve or block another tenant's incident priorities.
- [ ] Track false-positive rates, precision/recall with trusted labels, time-to-detect, and telemetry completeness.

### 28.4. Testing and Release

- [ ] Unit fixtures cover threshold boundaries and 5-minute/10-minute edges.
- [ ] Property tests cover duplicates, reordering, tenant/actor isolation, unknown actions, and timing.
- [ ] End-to-end integration tests cover PEP → stream → collector → detector → case → notification.
- [ ] Fault injection covers PIP/PDP/collector/outbox/SIEM and alert-store outages.
- [ ] Negative tests inspect **DB, queues, files, outboxes, WebSocket frames, audits, and alerts**.
- [ ] Rule/baseline changes go through review, canary/rollout, auditing, and revert mechanisms.
- [ ] Data retention/deletion policies exist for security events and case evidence.
- [ ] Never claim "protected" merely because a rule alerts: verify PEP enforcement and fix root vulnerabilities.

## 29. Key Takeaways

**An authorization DENY is a normal security outcome; an unusual sequence of DENYs is what warrants investigation.** Effective detection starts from **trusted PEP/PDP audits**, separating authn failures, authz DENYs, INDETERMINATEs, and execution outcomes. Grounded in **subject – action – resource – context**, tenants, object ACLs, action sensitivity, and policy versions, compute deny counts, deny ratios, distinct denied resources, privileged probes, and verified cross-tenant signals within bounded windows. **Never alert on every HTTP 403**, never infer attacks solely from IPs/URLs/client fields, never lump 401/404/5xx into DENY arbitrarily, and never let duplicate broker deliveries turn into thousands of alerts.

**Alerting does not replace authorization enforcement.** Whenever **DENY coincides with committed writes or delivered data**, correlate execution evidence and treat it as a potential severe violation. For uncertain probing patterns, prioritize **evidence-backed triage**, false-positive reduction, dedupe/cooldowns, privacy, tenant-scoped access, runbooks, and controlled responses. A system is production-ready when it both **fails closed at the PEP** and **surfaces anomalous signals** without overwhelming the SOC or leaking sensitive data through alerts themselves.
