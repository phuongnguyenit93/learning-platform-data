# Logging Authorization Decisions

## Learning Objectives

After this lesson, you can:

1. Explain why **authorization decision logs** are part of *security observability*, yet **never replace** enforcement at a Policy Enforcement Point (PEP).
2. Distinguish **authentication, authorization decision, enforcement, business execution outcome, and audit evidence**; understand the differences among `ALLOW`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, and technical errors.
3. Design event logs containing **verified actor/workload, action, tenant, resource scope, policy/decision version, reason code, request/command ID, decision point, timestamps, and enforcement outcome**, without trusting client-declared metadata.
4. Identify proper log-emission points across **API Gateways, resource services, PDP/PEP, queue workers, service meshes, and asynchronous jobs**; prevent omissions or recording inaccurate decisions.
5. Combine **structured logging, distributed tracing, metrics, alerts, sampling policies, and audit integrity protection** to investigate unauthorized access without leaking tokens, document contents, or sensitive policies.
6. Design **fail-secure** behavior, log cost bounds, retention, log read permissions, and log-sink failure handling based on decision criticality.
7. Write TypeScript/SQL examples, anomaly-detection queries, DENY/ALLOW/cross-tenant/TOCTOU tests, and an Architecture Decision Record (ADR) suited for multi-tenant systems.

## 1. Scenario: Request Returns 403 Without Knowing Who Denied It

A multi-tenant document SaaS platform exposes an API:

```http
GET /api/tenants/tenant-A/documents/doc-91/download HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <ACCESS_TOKEN>
X-Request-Id: req-901
```

A user reports being unable to download the document. The access log shows only:

```text
2026-12-03T04:00:00Z GET /download 403 18ms
```

Engineers do not know:

- Under which verified session or workload identity was the user **authenticated**?
- Did the Gateway or the Documents API issue the `DENY`?
- Was it denied due to missing `document.download`, wrong tenant, revoked document sharing, a policy-engine timeout, or a nonexistent resource?
- Which **policy version** and attribute data drove the decision?
- Did a caller reach the backend directly to bypass the Gateway?
- Was a similar request **ALLOW**ed elsewhere?

Another team quick-fixes the gap by adding:

```ts
console.log("DENY", req.headers.authorization, req.body);
```

The new log leaks **raw bearer tokens and sensitive payloads** while still missing verified actor, resource owner, decision source, and outcome. Observability barely improved compared to the newly introduced security risk.

> **Principle:** Authorization logs must describe **who, in which context, requested which action on which resource, which policy decided, how the PEP enforced it, and whether final execution occurred**—while recording only the minimum data required for investigation.

## 2. What Is an Authorization Decision Log?

An **authorization decision log** is a structured event emitted by a trusted permission decision/enforcement point recording whether a *principal* was permitted or denied to perform an **action on a resource under a specific context**.

It serves:

- **Security investigation:** detecting cross-tenant access attempts, privilege escalation, policy bypasses, and unusual shifts.
- **Permission debugging:** pinpointing missing permissions, policy versions, state conditions, or attributes.
- **Audit and compliance:** providing a verifiable trail of who was or was not granted access against defined criteria.
- **Policy change management:** comparing decisions before and after rollouts, catching drift or denial spikes.
- **Least privilege reviews:** spotting unused grants, overly broad permissions, and abused rights.
- **Incident response:** tracing commands that received `ALLOW` before data was actually exported or shared.
- **Availability/operations:** detecting PDP timeouts, unavailable downstreams, or propagation bugs causing mass denials.

### 2.1. What Logs Cannot Do on Their Own

A log entry `"decision":"DENY"` **does not stop** side effects if the handler keeps executing. A log entry `"decision":"ALLOW"` **does not prove** the transaction committed. A `403` access log does not prove authz policies were checked properly on every document.

**Logging is observability.** The **PEP** must enforce the decision. The **business service** must protect resources and state. The **audit pipeline** must durably store required evidence. These responsibilities are related, never interchangeable.

### 2.2. Distinguishing Event Types

| Event Type | Question Answered | Example |
| --- | --- | --- |
| Authentication | By what proof did the caller authenticate? | `AUTHENTICATED user-17` |
| Authorization decision | Does the caller have permission for resource/action? | `DENY document.download` |
| Enforcement | Did the PEP block/allow per the decision? | `ENFORCED_DENY` |
| Business operation | Did the business effect actually occur? | `EXPORT_SUCCEEDED` |
| Provider outcome | Did the external dependency execute? | `PAYMENT_CONFIRMED` |
| Security audit | Was the event durably stored/sealed verifiably? | `SEALED checkpoint-901` |
| Diagnostic trace | How did request flow, latency, and call graph behave? | `PDP duration=12ms` |

A complete investigation often requires **correlating** multiple events via `requestId`, `commandId`, `decisionId`, and `jobId`.

## 3. PEP, PDP, PIP, PAP, and Where to Emit Logs

### 3.1. Components

In policy-based authorization architectures:

- **PEP — Policy Enforcement Point:** blocks or allows actions at endpoints, services, gateways, or workers; **where enforcement happens**.
- **PDP — Policy Decision Point:** evaluates principal, action, resource, and context, returning decisions with reasons/obligations per contract.
- **PIP — Policy Information Point:** supplies attributes such as memberships, relationships, document owners, risk context, and resource state.
- **PAP — Policy Administration Point:** manages and publishes policies, controlling versions and rollouts.
- **Audit/telemetry pipeline:** records **decisions, enforcement, errors, policy changes**, and verifiable evidence.

```mermaid
flowchart LR
    C["Client / user / workload"]
    G["Gateway<br/>AuthN + coarse policy"]
    PEP["Documents API<br/>Resource PEP"]
    PDP["PDP<br/>Policy evaluation"]
    PIP[("PIP<br/>membership + ACL + attributes")]
    DOC[("Document DB")]
    LOG["Structured decision emitter"]
    AUD[("Security audit sink")]
    TRACE["Tracing + metrics"]

    C -->|"Request"| G
    G --> PEP
    PEP -->|"Actor, action, resource, context"| PDP
    PDP -->|"Lookup trusted attributes"| PIP
    PDP -->|"Decision + reason + policy version"| PEP
    PEP -->|"ALLOW -> scoped operation"| DOC
    PEP -. "Decision + enforcement" .-> LOG
    PDP -. "Evaluation diagnostics (safe)" .-> LOG
    LOG --> AUD
    LOG --> TRACE
```

### 3.2. Do Not Log Only at the Gateway

The Gateway can validate tokens and check permission to call `GET /documents/{id}`, yet **resource-level authorization** usually requires the Documents API to look up document owner, share ACLs, tenant, and current state.

If the Documents API exposes internal endpoints, background jobs, or gRPC calls **bypassing the Gateway**, gateway-only logs miss them. Emit logs at the **actual decision point** and where the PEP enforces the decision.

### 3.3. Should You Log at the PDP or the PEP?

| Emission Point | What It Knows | Limitations |
| --- | --- | --- |
| **PDP** | Input attributes, policy version, decision, evaluation errors | Does not know for sure whether the PEP blocked or business committed |
| **PEP** | Requested action/resource, received decision, **enforcement**, request context | May lack evaluation details unless PDP returns a safe reason |
| **Business service** | Actual mutation/result, transaction/job outcome | Does not inherently see all upstream DENYs |
| **Audit collector** | Event receipt/persistence, provenance | Cannot turn a forged event into business truth |

Usually, emit **one canonical event per decision/enforcement instance** at the PEP, carrying a `decisionId` from the PDP or generated by the PEP per protocol; the PDP emits separate diagnostics, both correlated. Never count PDP evaluation and PEP enforcement as two independent **authorization attempts** when they represent a single decision.

### 3.4. A Single Request Can Invoke the PDP Multiple Times

A list view calls `canList`, then `canRead` per item, and later a user download calls `canDownload`. These are **distinct decisions**, so do not collapse them into one generic `ALLOW_ALL` line.

When using batch evaluation, logs should preserve **item counts, decision sets/summaries, and evidence** per privacy policy. An `ALLOW` on a container query does not implicitly authorize every item inside.

## 4. Authorization Outcomes Must Be Clearly Distinguished

### 4.1. Do Not Collapse Everything into a Boolean

Depending on the policy engine, evaluation may return:

- `PERMIT/ALLOW`: policy permits the operation under the given context.
- `DENY`: policy denies, via an explicit rule or default deny.
- `NOT_APPLICABLE`: no matching rule per engine semantics.
- `INDETERMINATE`: unable to conclude reliably (attribute error, parser error, timeout, invalid policy).

Not every engine uses these exact four names; this is a **conceptual model** to map onto your product. For instance, a `boolean can()` wrapper can hide `NOT_APPLICABLE` if the adapter drops the reason.

### 4.2. Default Deny and Fail Secure

```text
if policy_result == PERMIT
   AND obligations are satisfied
   AND contextual preconditions hold:
       PEP may execute permitted action
else:
       PEP must not execute sensitive action
```

Cases of `NOT_APPLICABLE`/`INDETERMINATE` are typically **blocked by the PEP via deny-by-default**, yet logs must preserve both **raw policy evaluation result and final enforcement**, distinguishing missing permissions from a PDP outage.

### 4.3. Semantics Matrix

| Evaluation | Enforcement | Audit Reason | What to Handle |
| --- | --- | --- | --- |
| `PERMIT` | `ALLOW` | `POLICY_PERMIT` | May proceed after verifying preconditions |
| `DENY` | `DENY` | `INSUFFICIENT_PERMISSION` | Inspect ACL/role/scope |
| `NOT_APPLICABLE` | `DENY` | `NO_MATCHING_POLICY` | Check policy coverage / default deny |
| `INDETERMINATE` | `DENY` | `ATTRIBUTE_LOOKUP_FAILED` | Alert on availability / config drift |
| `PERMIT` but obligation failed | `DENY` | `OBLIGATION_UNSATISFIED` | Check MFA/approval/data conditions |
| `PERMIT` but resource state changed | `DENY` | `STALE_RESOURCE_VERSION` | Prevent TOCTOU, re-evaluate |
| `DENY` yet side effect occurred | **VIOLATION** | `ENFORCEMENT_BYPASS` | Incident; investigate PEP bypass |

**Note:** authentication errors (no valid principal) are usually logged at the **authentication boundary**, and the PEP may never call the PDP. Never attribute a privileged actor solely from an unverified raw JWT.

### 4.4. Public Responses Need Not Expose Detailed Policies

APIs may return `403 Forbidden` or `404 Not Found` per resource-existence cloaking policies. **Internal reason codes** like `TENANT_MISMATCH` belong only in protected telemetry, never echoing rule paths, group memberships, or sensitive details back to callers.

## 5. Data Model: What Belongs in a Decision Event?

### 5.1. Sample JSON

```json
{
  "schemaVersion": 1,
  "eventType": "authorization.decision",
  "eventId": "evt-9f31",
  "decisionId": "dec-7134",
  "requestId": "req-901",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "occurredAt": "2026-12-03T04:00:04.320Z",
  "sourceService": "documents-api-prod",
  "pepId": "documents-api.resource-authorization",
  "pdpId": "central-policy-v2",
  "actor": {"type": "user", "id": "user-17"},
  "executor": {"type": "workload", "id": "documents-api-prod"},
  "tenantId": "tenant-A",
  "action": "document.download",
  "resource": {"type": "document", "id": "doc-91"},
  "policy": {"id": "document-access", "version": "2026-12-03.4"},
  "evaluation": "DENY",
  "enforcement": "DENY",
  "reasonCode": "TENANT_MISMATCH",
  "decisionLatencyMs": 12,
  "correlation": {"commandId": "cmd-901"},
  "result": {"outcome": "NOT_EXECUTED"}
}
```

This is an **illustrative event contract**, not a wire format for any specific observability tool. Actor/tenant/resource values must come from **verified sources**, never from request bodies or untrusted headers.

### 5.2. Essential and Unnecessary Fields

| Field | Purpose | Trusted Source |
| --- | --- | --- |
| `eventId/decisionId` | Dedupe/correlate individual evaluations | Emitter or PDP/PEP per contract |
| `requestId/traceId` | Link access logs, traces, and business events | Trusted ingress or freshly generated |
| `occurredAt` | Timestamp when decision was recorded | Monitored server clock |
| `sourceService/pepId` | Identify where **enforcement** occurred | Workload runtime identity/config |
| `pdpId` | Identify responsible policy engine | Trusted client configuration |
| `actor/executor` | Who requested and which workload executed | Verified session/job grant/workload identity |
| `tenantId` | Security and reporting scope | Membership + resource owner |
| `action` | Specific function/operation | Server-defined permission enum |
| `resource.type/id` | Resource under check | Server lookup/scoped identifier |
| `policy.id/version` | Which rule version governed the decision | PDP signed/configured policy metadata |
| `evaluation` | Raw policy result | Authenticated PDP result |
| `enforcement` | Did PEP enforce blocking properly? | PEP code path |
| `reasonCode` | Safe debug/classification without leaking policy | Allowlisted, versioned reason codes |
| `decisionLatencyMs` | PDP health/availability | Measured instrumentation |
| `result.outcome` | Did the operation actually execute? | Business execution/transaction status |

### 5.3. Log Only the Minimum Necessary Information

Normally **do not** log:

- Raw `Authorization` headers, access/refresh tokens, cookies, API keys, passwords.
- Full JWTs or `id_token`s just "to make later verification easy."
- Document contents, payment tables, or file payloads.
- Full ACLs, group memberships, or policy rules if they contain sensitive info.
- Request bodies/query strings with PII or signed URLs.
- Sensitive user attributes unnecessary for authorized investigation.

A `reasonCode=TENANT_MISMATCH` plus references suffices for many scenarios; there is no need to dump full group structures, roles, risk features, or secrets processed by the PDP.

## 6. AuthN Context: Actors Must Have Verified Proof

### 6.1. Never Trust Caller-Declared User Claims

Counter-example:

```ts
// UNSAFE: actorId comes from a client-sent HTTP header.
securityLogger.info({
  actorId: req.headers["x-user-id"],
  action: "document.download",
  decision: "DENY"
});
```

A client can set `X-User-Id: platform-admin`, causing logs to **misattribute actions**. Backends must use only verified principals from authentication middleware or anti-spoofing trusted identity propagation.

### 6.2. Separate Actor and Executor for Async Jobs

```text
actor/user        = user-17 (initiator)
approver          = manager-12 (if applicable)
executor/workload = export-worker-prod
jobId             = job-337
resource          = tenant-A/doc-91
action            = document.export
```

Logging `actor=system` loses the initiator. Logging only the user misses which authorized workload processed it. If the worker runs late and the grant has expired, evaluate **execution-time decisions** rather than blindly inheriting enqueue-time ALLOWs.

### 6.3. Anonymous and Unauthenticated Requests

When authentication fails, logs may record:

```json
{
  "eventType": "authentication.rejected",
  "principalState": "UNVERIFIED",
  "actionAttempted": "document.download",
  "reasonCode": "INVALID_CREDENTIAL",
  "enforcement": "DENY"
}
```

Never infer an actor from a parsed JWT without **verifying signature, issuer, audience, and expiry**. A separately designed/reviewed opaque fingerprint may be stored if needed to detect credential abuse, without logging raw bearer tokens.

## 7. Resources, Tenants, and Actions Must Be Bound Accurately

### 7.1. A Path ID Does Not Prove Resource Ownership

A request `/tenants/tenant-A/documents/doc-91` carries `tenant-A` in the URL, yet the actual document might belong to tenant B. If logs simply echo the URL, the system can record `tenantId=tenant-A` even for B's resource.

Enforcement points must resolve **server-side resource identity/ownership** and distinguish in logs:

- `requestedTenantId` (input, if needed and safe);
- `verifiedActorTenantId` (from session/grant);
- `resourceOwnerTenantId` (from data source);
- `decisionResourceScope` (from policy).

Never treat requested tenant in security aggregations as verified.

### 7.2. Function and Resource Authorization Are Two Layers

An actor holding a role for `document.download` in tenant A does not automatically have rights over every document in tenant A. Logs should show decision scope:

```text
function-level: document.download = ALLOW
resource-level:  tenant-A/doc-91   = DENY (SHARE_REVOKED)
final PEP:      DENY
```

Logging only the function-level ALLOW can mislead incident responders into thinking download was permitted. Record the **effective final decision** and link sub-decisions when needed.

### 7.3. Canonical Action Names

Use a versioned taxonomy such as:

```text
document.read
document.download
document.export-bulk
document.share
document.delete
tenant.role.assign
security.audit.export
```

Never use one generic `access` action for everything. Avoid logging UI endpoint names as permissions, since REST, GraphQL, queue, and gRPC paths may invoke the same **domain action**.

## 8. Policy Versions, Evaluation Inputs, and Reason Codes

A `DENY` today may have been an `ALLOW` yesterday because roles, ACLs, resources, or policies changed. Investigative logs must state **which version governed the decision**, without duplicating all sensitive data the PDP inspected.

### 8.1. Different Types of "Versions"

| Version | Purpose | Question Answered |
| --- | --- | --- |
| `policyVersion` | Snapshot of rules/policy bundle | Which rule set was published at decision time? |
| `policyEngineVersion` | Version of evaluator/runtime | Was there an evaluator bug or interpretation change? |
| `membershipVersion` | User/group membership version | Which groups did the user belong to at check time? |
| `resourceVersion` | Version/ETag of document/order | Did the resource change after the decision? |
| `approvalVersion` | Approval or delegated grant | Was the approval still valid? |
| `schemaVersion` | Event log contract | Which format applies for parsing/verification? |
| `featureFlagVersion` | Decision logic rollout | Which rules ran for canary/staging? |

Not every system versions every resource; record only values **with genuinely trustworthy sources**. Never fabricate `policyVersion="latest"` and treat it as sufficient to reproduce decisions.

### 8.2. Policy Version Differs from Attribute State

A policy bundle may stay unchanged while a user is removed from a group between requests. Thus, logging `policyVersion=42` **is insufficient** to explain the result without a way to cross-reference membership/ACL snapshots or versioned attribute references.

If storing attribute snapshots, assess **PII/role exposure and retention**. Options include:

- Snapshot IDs/versions traceable inside protected sources.
- Digests of approved evaluation contexts under canonical schemas (not treated as anonymization).
- Safe sets of evaluated flags, e.g., `membershipValid=false`.
- References to immutable approval/role-change events.

### 8.3. Standardized Reason Codes

Example versioned taxonomy:

```text
POLICY_PERMIT
INSUFFICIENT_PERMISSION
TENANT_MISMATCH
RESOURCE_NOT_OWNED
SHARE_REVOKED
REQUIRES_STEP_UP_AUTH
MISSING_APPROVAL
AUTHENTICATED_PRINCIPAL_UNKNOWN_TO_TENANT
POLICY_NOT_APPLICABLE
POLICY_EVALUATION_TIMEOUT
POLICY_BUNDLE_INVALID
ATTRIBUTE_SOURCE_UNAVAILABLE
STALE_RESOURCE_VERSION
OBLIGATION_UNSATISFIED
WORKLOAD_IDENTITY_NOT_ALLOWED
JOB_GRANT_EXPIRED
```

Reason codes must be **contracted enums**, never exception strings containing SQL, stack traces, raw policy predicates, secrets, or member lists. Public API responses can return coarse codes (`ACCESS_DENIED`), while detailed reasons stay in access-controlled audit sinks.

### 8.4. Primary Cause vs. Multiple Failing Conditions

A user might both belong to the wrong tenant and lack MFA. An engine may return one primary reason by evaluation order; that **does not prove** all other conditions passed. Logs may include an allowlisted `failedConstraintCodes` list when evidenced and safe.

Never build dashboards assuming **every DENY has a single cause**. Understand your PDP's combining semantics (deny-overrides, permit-overrides, etc.).

## 9. Separating "Decision" from "Enforcement Actually Occurred"

### 9.1. Real-Time Sequence Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant S as Documents API (PEP)
    participant P as PDP
    participant D as Documents DB
    participant L as Security Log Pipeline

    U->>G: GET /documents/doc-91/download
    G->>G: Verify identity
    G->>S: Forward verified context
    S->>P: Evaluate user-17, download, doc-91
    P-->>S: DENY + policyVersion + reason
    S->>L: DecisionEvent(DENY, ENFORCED_DENY)
    S-->>U: 403 / 404 per response policy
    Note over S,D: Never read file contents on DENY
```

On the ALLOW path, the PEP can still fail afterward due to I/O, transaction rollback, revocation, or state changes; emit a separate **business outcome event** for that.

### 9.2. Recommended Event Lifecycle

```text
request received
  -> authenticated principal known
  -> policy evaluation finished (PERMIT/DENY/...)
  -> enforcement applied (ALLOW/DENY)
  -> operation attempted (if ALLOW)
  -> business operation committed/failed/unknown
```

Never emit `outcome=COMMITTED` at `evaluation=PERMIT`. Never log `DENY` while letting subsequent code execute the operation.

### 9.3. Logging Failures Must Never Flip Decisions

A dangerous bug:

```ts
// ANTI-PATTERN: logger exception sends execution into the allow path.
try {
  const decision = await pdp.evaluate(input);
  await logger.write(decision);
} catch {
  return executeSensitiveOperation();
}
```

**PDP failures** must be categorized separately from **logger failures**; neither may turn into a grant. Logger failures may halt an action when policy mandates auditing, yet **must never turn DENY into ALLOW**.

## 10. TOCTOU: Allowed Earlier, Yet Permissions or Resource Changed

**Time-of-check to time-of-use (TOCTOU)** occurs when state checked at T0 no longer holds at execution time T1.

### 10.1. Example: Document Sharing Revoked

```text
T0  user-17 has download permission on doc-91
T1  PDP returns PERMIT, resourceVersion=8
T2  owner revokes sharing, resourceVersion=9
T3  API fetches doc-91 bytes without rechecking conditions
```

Logging `PERMIT policyVersion=42` does not make the download at T3 valid. You must:

- Bind decisions to **resource versions / grant versions** with bounded TTLs.
- When sensitive state changes, re-evaluate or use conditional operations.
- For streaming/long-running operations, define revoke-in-flight semantics.
- Record distinct `evaluationAt` and `executionAt`/outcome values.

### 10.2. Can an Access Grant Be Legitimately "Frozen"?

An approved job may use a **short-lived delegated capability** to finish even if the user goes offline, if business policy allows. In that case, logs must record:

```text
actor=user-17
executor=export-worker-prod
authorizationMode=APPROVED_JOB_GRANT
grantId=grant-901
grantIssuer=job-service-prod
grantAudience=document-data-api-prod
grantExpiresAt=...
policyVersion=...
resourceScope=tenant-A/doc-91
```

Never treat an old ALLOW event as a **perpetual capability**. Revocation rules, job status, and scope limits must be enforced independently.

### 10.3. Logging Optimistic Lock Failures

If an operation is rejected because `expectedVersion=8` differs from `actualVersion=9`, emit `reasonCode=STALE_RESOURCE_VERSION`. Log only version references needed for investigation; never log the full document to "prove" its version.

### 10.4. PEP Coverage Is Separate Evidence

An API route skipping the PDP due to a bug emits **no decision logs**, and missing logs do not raise alarms unless someone tracks coverage. Maintain route inventories, policy enforcement tests, access-log-to-decision reconciliation, and alerts on **business side effects lacking matching decisions**.

## 11. Authorization Caching and Consistency

A cache `can(user-17, doc-91, download)=true` boosts performance yet can **delay revocation effects**. Logging must show which requests used **fresh decisions** vs. **cached ones**.

### 11.1. Cache Metadata to Log

```json
{
  "eventType": "authorization.decision",
  "action": "document.download",
  "evaluation": "PERMIT",
  "enforcement": "ALLOW",
  "decisionSource": "CACHE",
  "cachedDecisionId": "dec-7134",
  "cacheAgeMs": 3100,
  "policyVersion": "2026-12-03.4",
  "membershipVersion": 91,
  "resourceVersion": 8
}
```

This is reference metadata; **never store raw tokens or full policy inputs** inside cache events. Policy cache keys must include verified principal, tenant, action, resource, relevant attributes, and versions.

### 11.2. A Cache Hit Is Not an Independent Grant

Checking a cache before resolving resource tenant/ACL with a key using only `docId` can return user A's `ALLOW` to user B. Logs might show `decisionSource=CACHE`, yet the breach still happens. Enforce **proper cache scoping** and invalidation/revocation semantics.

### 11.3. TTL Does Not Guarantee Instant Revocation

A `cacheTtl=60s` means decisions can remain stale up to that design bound unless reliable invalidation exists. Sensitive actions like `export-bulk` or admin grants may require re-evaluation or authoritative lookups instead of broad caching.

### 11.4. Policy Versions Across Nodes

During rollouts, node A runs policy v41 while node B runs v42. Identical actor/action/resource calls get different outcomes. Logging versions plus deployment/feature flags reveals **policy drift** rather than looking solely at aggregate DENY rates.

## 12. Multi-Service Systems and Identity Propagation

### 12.1. One Request Can Cross Multiple PEPs

```text
Browser
  -> Gateway PEP:       action = api.documents.invoke, ALLOW
  -> Documents API PEP: action = document.download, ALLOW
  -> Storage Service:   action = object.read, ALLOW
  -> Download Gateway:  action = signed-url.issue, ALLOW
```

A downstream DENY does not contradict an upstream Gateway ALLOW: they enforce **different policies**. What must be detected is a **downstream allowing actions beyond resource scope** or missing decision/enforcement steps.

### 12.2. How User Identity Crosses Service Boundaries

The Gateway can pass claims in a **trusted context**, audience-scoped tokens, or signed service-to-service requests; backends verify provenance and distrust self-declared client headers like `X-Verified-User`.

Logs must distinguish:

- End-user actor (initiating principal).
- Service caller/executor (workload identity from mTLS/tokens).
- Delegation source/grant (if applicable).
- Data resource owner tenant.

An mTLS certificate authenticating a peer workload **does not automatically authorize** every action across every tenant.

### 12.3. Trace Context Is Not Security Proof

W3C trace context like `traceparent` exists for correlation. If clients choose arbitrary `traceId`s or inject `baggage`, never treat those as actor, tenant, role, or proof.

At ingress:

1. Validate trace context format and cap lengths.
2. Optionally generate a fresh trace ID and link the external trace per policy.
3. Reject privileged metadata from client baggage.
4. Cap high-cardinality baggage/labels and private data.
5. Ensure logs attach **server-verified principals** even if clients spoof tracing headers.

### 12.4. Missing PEP Logs in Microservices

If the Gateway logs `ALLOW` while a Worker emits nothing at execution time, the system may be hiding an **execution-time authorization gap**. Use service inventories and **negative integration tests** to verify every ingress/call path has a PEP and emits events.

## 13. Asynchronous Jobs, Queues, and Callback Workflows

### 13.1. Two Distinct Authorization Moments

A user initiates a report at T0; a worker processes it at T1. Distinguish:

| Moment | Decision | Event to Emit |
| --- | --- | --- |
| Request/enqueue T0 | Authorized to request job? | `report.generate REQUEST_ALLOW/DENY` |
| Execution T1 | Authorized workload/grant to access resource? | `document.read-for-report ALLOW/DENY` |
| Provider/downstream T2 | Authorized to send data to provider? | `provider.submit-data ALLOW/DENY` |
| Download T3 | Authorized recipient to view output? | `report.download ALLOW/DENY` |

Never merge all four into `"report allowed"`. Especially if approvals or memberships change, later decisions carry distinct semantics.

### 13.2. Queue Events Containing Self-Declared Actors Are Insufficient

```json
{
  "eventType": "report.generate",
  "jobId": "job-901",
  "actorId": "admin",
  "tenantId": "tenant-A",
  "isApproved": true
}
```

This is merely message input; the worker must verify producer/workload identity and look up jobs/grants in authoritative sources. Otherwise, an attacker able to publish to a topic could generate unauthorized reports and cause logs to **misattribute the actor**.

### 13.3. Retries and Deduplication of Event Logs

A broker may deliver a job three times. Each attempt gets an `attemptId`, while the business command keeps a stable `commandId`. Log:

```text
commandId=cmd-901
jobId=job-901
attemptId=attempt-1 -> AUTHZ_ALLOW, EXECUTION_TIMEOUT
attemptId=attempt-2 -> AUTHZ_ALLOW, EXECUTION_SUCCEEDED
attemptId=attempt-3 -> DUPLICATE_REJECTED / NO_NEW_EFFECT
```

Never count three authorization attempts as three business effects. Audits must track **attempt count vs. actual outcomes**.

### 13.4. Webhooks and Event Signatures

A public HTTPS webhook endpoint can receive traffic from anyone. When webhooks authorize actions or update state, verify provider signatures/MACs, timestamps/replay IDs per contract; log **signature verification results** and action decisions **without logging raw signing secrets**.

## 14. Distinguishing Authorization Denials from System Unavailability

### 14.1. PDP Outages Can Trigger Mass DENYs

When the PDP times out, failing securely causes PEPs to deny sensitive actions. Yet if every failure logs `INSUFFICIENT_PERMISSION`, operators may assume roles broke and **broaden permissions** instead of fixing the PDP.

Example distinction:

```json
{
  "eventType": "authorization.decision",
  "evaluation": "INDETERMINATE",
  "enforcement": "DENY",
  "reasonCode": "POLICY_EVALUATION_TIMEOUT",
  "sourceService": "documents-api-prod",
  "pdpId": "central-policy-v2",
  "decisionLatencyMs": 500,
  "outcome": "NOT_EXECUTED"
}
```

### 14.2. Alerting by Root Cause

| Situation | Alert-Worthy Signal | Appropriate Response |
| --- | --- | --- |
| Cross-tenant DENYs rising | `TENANT_MISMATCH` rate across multiple actors/resources | Check for probing / cross-tenant attempts |
| DENYs after policy rollout | v43 shows deny spike vs. v42 | Review rollout, run regression tests |
| `INDETERMINATE` spiking | Timeouts / attribute lookup errors | Inspect PDP/PIP health, verify fail-secure |
| Unusual admin ALLOW surge | Out-of-schedule / unapproved privilege changes | Security review and business-state check |
| Same resource probed repeatedly | Brute-force / ID enumeration pattern | Rate limit / abuse detection + authz tests |
| Upstream ALLOW, downstream `403` spike | Propagation mismatch / policy drift | Inspect workload grants and scopes |
| Business effect without PEP event | Logging/authorization bypass | Security incident / coverage investigation |
| `DENY` yet operation committed | Enforcement violation | Urgent containment/investigation |

Never assume every DENY is an attack. Legitimate users hit expired shares or updated policies; compare against usage patterns, resource context, and SLOs.

### 14.3. Availability Is Also a Security Requirement

If an audit/log collector failure forces all requests to deny, it can cause an outage. Separate **mandatory security audits** from **diagnostic telemetry**:

- Diagnostic logs/traces may use bounded queues, backpressure, and controlled drops per policy.
- Mandatory security decisions/events may require durable outboxes, reserved capacity, strict receipts, or fail-secure handling on high-risk actions.
- Never treat a broken log sink as an excuse to issue new ALLOWs without policy evaluation.

**Logging failure policies must be decided per threat model**, never hard-coding `catch { allow(); }`.

## 15. TypeScript: Enforce First, Log Decisions with Proper Context

The code below is **typed TypeScript pseudocode** illustrating separation of verified principal, PDP evaluation, enforcement, and audit emitter. It is not a drop-in production library.

### 15.1. Authorization Type Contracts

```ts
type VerifiedPrincipal = Readonly<{
  kind: "user" | "workload";
  subjectId: string;
  tenantId: string;
  authMethod: "session" | "oauth" | "mtls-workload";
}>;

type ResourceRef = Readonly<{
  kind: "document";
  id: string;
  ownerTenantId: string;
  version: number;
}>;

type AuthzAction =
  | "document.read"
  | "document.download"
  | "document.export-bulk"
  | "document.share";

type PdpEvaluation =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type PdpResult = Readonly<{
  decisionId: string;
  evaluation: PdpEvaluation;
  reasonCode: string;     // validated allowlisted enum in production
  policyId: string;
  policyVersion: string;
  requiredObligations: readonly string[];
}>;

type EnforcementResult = Readonly<{
  action: AuthzAction;
  resource: ResourceRef;
  decision: PdpResult;
  enforced: "ALLOW" | "DENY";
  decisionLatencyMs: number;
}>;
```

**Note:** `authMethod` comes from verified authentication middleware, never from query/body or unverified parsed JWTs. In production, use guarded types/constructors so functions receive verified context, while remembering **TypeScript types do not replace runtime validation**.

### 15.2. Decision and Logging Function

```ts
async function enforceDocumentAccess(args: {
  principal: VerifiedPrincipal;
  resource: ResourceRef;
  action: AuthzAction;
  requestId: string;
}): Promise<EnforcementResult> {
  const start = performance.now();

  // PDP is not an infallible oracle; verify response provenance,
  // policy/version, and PDP endpoint identity per deployment.
  let decision: PdpResult;
  try {
    decision = await policyClient.evaluate({
      subject: args.principal,
      resource: args.resource,
      action: args.action
    });
  } catch {
    // Map PDP errors to INDETERMINATE; never default to ALLOW.
    decision = {
      decisionId: newDecisionId(),
      evaluation: "INDETERMINATE",
      reasonCode: "POLICY_EVALUATION_UNAVAILABLE",
      policyId: "document-access",
      policyVersion: "UNKNOWN",
      requiredObligations: []
    };
  }

  const obligationsSatisfied =
    decision.evaluation === "PERMIT" &&
    await obligationsVerifier.verifyBounded(
      args.principal,
      args.resource,
      decision.requiredObligations
    ).catch(() => false);

  const enforced =
    decision.evaluation === "PERMIT" && obligationsSatisfied
      ? "ALLOW"
      : "DENY";

  const result: EnforcementResult = {
    action: args.action,
    resource: args.resource,
    decision,
    enforced,
    decisionLatencyMs: Math.max(0, performance.now() - start)
  };

  await mandatorySecurityAudit.recordDecision({
    requestId: args.requestId,
    principal: args.principal,
    result
  });

  if (enforced !== "ALLOW") {
    throw new AuthorizationDeniedError(
      safePublicErrorCode(decision, obligationsSatisfied)
    );
  }
  return result;
}
```

### 15.3. Limitations of the Example

1. `mandatorySecurityAudit.recordDecision()` requires an explicit **failure policy**. If it throws, callers must never continue sensitive side effects in a `catch` block. With durable outboxes, implementations need matching transaction/receipt semantics.
2. `obligationsVerifier` runs on `PERMIT`; an unmet obligation yields **final enforcement DENY**. The event schema should record `OBLIGATION_UNSATISFIED` when that is the real block reason rather than keeping only `POLICY_PERMIT`.
3. `policyClient.evaluate()` may return malformed data; production must validate **PDP response schemas, signed/trusted transport, enums, and policy identity**, never trusting arbitrary objects.
4. `decisionLatencyMs` here includes obligation checks; measure PDP latency separately with dedicated timers if needed.
5. `requestId` must be generated/normalized at trusted ingress, never treating raw client headers as proof.
6. Resource lookups/versions must be **bound to the operation**; prevent TOCTOU between `enforceDocumentAccess` and reading/writing data.
7. This illustrates **authorization + logging**; retries, timeouts, request-size limits, input validation, and HTTP exception mapping are still needed.

### 15.4. Invoking at the Resource-Owning Service

```ts
async function downloadDocument(
  req: AuthenticatedRequest
): Promise<DownloadResult> {
  const principal = req.verifiedPrincipal;
  const document = await documentRepo.findScoped(
    req.params.documentId,
    principal.tenantId
  );

  if (!document) {
    // Do not leak which tenant owns the resource in public responses/logs.
    await authzAudit.recordResourceResolutionDenied({
      principal,
      action: "document.download",
      requestedResourceType: "document",
      requestId: req.trustedRequestId,
      reasonCode: "RESOURCE_NOT_VISIBLE"
    });
    throw new NotFoundError();
  }

  const authz = await enforceDocumentAccess({
    principal,
    resource: {
      kind: "document",
      id: document.id,
      ownerTenantId: document.ownerTenantId,
      version: document.version
    },
    action: "document.download",
    requestId: req.trustedRequestId
  });

  // Must confirm the decision still applies to the current resource/version
  // per DB/transaction/conditional-read contract.
  const output = await documentStorage.readIfVersionAuthorized({
    documentId: document.id,
    expectedVersion: authz.resource.version,
    principal
  });

  await businessAudit.recordOutcomeBounded({
    commandType: "document.download",
    documentId: document.id,
    actorId: principal.subjectId,
    outcome: "DELIVERED_TO_HTTP_HANDLER",
    requestId: req.trustedRequestId
  });
  return output;
}
```

**Do not interpret `DELIVERED_TO_HTTP_HANDLER` as the user having received all bytes.** A streaming response can drop mid-flight; recording download completion requires network/output confirmation criteria. When `documentRepo.findScoped` returns null, you may not know whether the resource is absent or unauthorized; log `RESOURCE_NOT_VISIBLE` instead of guessing `TENANT_MISMATCH`.

### 15.5. Never Let the Logger Hold Authorization Logic Alone

```ts
// ANTI-PATTERN: checks permission only to log it, then executes anyway.
const canRead = await policyClient.canRead(user, document);
logger.info({ canRead });
return storage.read(document.id); // Does not enforce canRead!
```

Decision calls must be **enforced** or routed through a unified API that returns data only when authorized; logs merely reflect the result. Verify this with negative tests rather than inferring safety from the presence of `logger.info`.

## 16. Accurate Audit Logs Under Errors, Retries, and Concurrency

### 16.1. Event ID vs. Decision ID vs. Request ID

| ID | Identity Of | On Retry |
| --- | --- | --- |
| `requestId` | One HTTP/request attempt | May change across attempts |
| `traceId` | One distributed trace | May be shared in a trace; not inherently trustworthy |
| `decisionId` | One evaluation instance/result | New decision on re-evaluation; cached decisions carry source ref |
| `eventId` | One logical emitted log event | Kept stable when publisher retries the same event |
| `commandId` | One business intent | Can stay stable across HTTP retries |
| `jobId` | One async job | Preserved across worker redeliveries |
| `attemptId` | One job/consumer attempt | Fresh per attempt |

Never use a client-supplied `traceId` as a global audit deduplication key: an attacker could replay a trace ID and cause collectors to **drop real events**.

### 16.2. At-Least-Once Log Delivery

An audit emitter sends an event, the collector writes it, yet the ACK is lost. The emitter retries. Using a stable `eventId` for **that exact logical event** allows the collector to deduplicate within the verified producer namespace:

```text
same verified producer + same eventId + same digest
  → duplicate delivery, do not create a new logical event

same verified producer + same eventId + different digest
  → INTEGRITY/PROTOCOL CONFLICT, alert
```

Never drop events merely because they share the same action/resource/timestamp; two legitimate denies can occur in the same millisecond.

### 16.3. Multiple Policy Checks in One Request

A single request with three policy checks (`function.read`, `document.read`, `share.valid`) may have three `decisionId`s. To keep audits clear:

- Distinguish `checkType`, `action`, and `resource`.
- Emit **final enforcement** linked to sub-decisions when needed.
- Never double-count requests on dashboards by counting every PDP call.
- For batch checks, log counts, scoped outcomes, and per-item details in an appropriate investigative store.

### 16.4. Events After Side Effects

If the DB commits yet the emitter crashes before writing the event, access logs fall short. For business actions requiring guaranteed audits, use a **transactional outbox** in the same transaction or an equivalent receipt protocol.

### 16.5. Never Merge Outcomes with Decisions

`authorization.decision (PERMIT)` and `business.document.deleted (COMMITTED)` are two distinct events, typically at different timestamps. Correlate via `commandId` or `decisionId`; never mutate a `PERMIT` record into `COMMITTED` and break **append-only audit history**.

## 17. Structured Logs, OpenTelemetry, and Field Naming Conventions

Structured logs enable consistent cross-service queries and avoid brittle text parsing.

### 17.1. Choosing a Versioned JSON Schema

```json
{
  "timestamp": "2026-12-03T04:00:04.320Z",
  "severity": "WARN",
  "eventType": "authorization.decision",
  "schemaVersion": 1,
  "serviceName": "documents-api",
  "serviceEnvironment": "prod",
  "actorKind": "user",
  "action": "document.download",
  "resourceKind": "document",
  "evaluation": "DENY",
  "enforcement": "DENY",
  "reasonCode": "INSUFFICIENT_PERMISSION",
  "policyVersion": "2026-12-03.4",
  "decisionLatencyMs": 12
}
```

Production can add event IDs and tenant/resource references per **retention/privacy** policy. Severity `WARN` here is a choice, not a requirement; routine valid DENYs may be common and should not trigger millions of WARN pages.

### 17.2. Logs, Spans, and Metrics Are Three Views

| Signal | Should Contain | Should Not Contain |
| --- | --- | --- |
| **Log event** | Decision/enforcement/reason/policy IDs, correlation | Raw tokens, full policy inputs, document bodies |
| **Trace span** | `authorization.evaluate` duration, status, safe attributes | Credentials, actor PII on every span |
| **Metric** | Decision counts by action/evaluation/reason family, latency histograms | `userId`, `eventId`, `requestId`, `resourceId` as labels |

OpenTelemetry defines data models and conventions that evolve across versions. **Do not assume the illustrative attribute names in this lesson are official stable semantic conventions**; define your internal schema and map it to your actual instrumentation library with review.

### 17.3. Instrumentation Pattern

```text
Span: authorization.evaluate
  attr: authz.action = "document.download"
  attr: authz.policy_id = "document-access"
  attr: authz.evaluation = "DENY"
  attr: authz.reason_family = "RESOURCE_SCOPE"
  attr: authz.pdp_latency_ms = 12

Metric: authorization_decisions_total{
  service="documents-api",
  action="document.download",
  evaluation="DENY",
  reason_family="RESOURCE_SCOPE"
}
```

This is **illustrative syntax**, not mandatory field names or a valid SDK call. Label values should come from **bounded-cardinality enums** compliant with privacy policy.

### 17.4. Never Put Raw Actor IDs into Metric Labels

With one million users, a `userId` label spawns one million time series, overloading metrics backends and exposing sensitive metadata. Keep actor/resource references in access-controlled audit logs; metrics use normalized service, action, result, reason family, environment, and tier.

### 17.5. When Tracing Samples Only a Subset of Requests

A dropped trace must never cause **loss of mandatory authorization audit events**. Correlate by trace ID when a trace exists; **absence of a trace must never be treated as absence of a decision**.

## 18. Sampling and Retention: What Must Always Be Recorded?

### 18.1. Not All Events Carry the Same Risk

| Decision Class | Example | Recommended Policy |
| --- | --- | --- |
| Privilege change | `tenant.role.assign ALLOW` | Mandatory high-durability audit |
| Bulk sensitive export | `document.export-bulk ALLOW` | Mandatory + outcome correlation |
| Security config / secret use | `kms.key.use`, policy change | Mandatory per threat model |
| Repeated malicious DENYs | Thousands of probes on one path | Bounded security event pipeline + counters; no silent loss of committed coverage |
| High-volume read ALLOW | Viewing routine documents | Intentional sampling/aggregation if policy permits |
| PDP diagnostic detail | Evaluation trace or rule explanation | Controlled debugging environments/sessions only |
| Admin DENY | `audit.export DENY` | High protection, as it signals privilege probing |

Never apply the same sampling rate to all events. Frequency and retention must reflect **risk, compliance, and storage capacity**.

### 18.2. Sampling Can Create Blind Spots

If you randomly sample 1% of ALLOW events, you cannot conclude **every data download** is audited. Document explicitly:

- **Committed coverage:** which mandatory event classes are 100%?
- **Where sampling happens:** at a trusted source or telemetry backend?
- **Aggregation loss:** what detail is discarded?
- **When to unsample:** incidents, policy changes, suspicious patterns (per policy)?
- **Storage retention:** does it span the required investigation window?

Never achieve 100% sampling by logging raw PII/tokens; **data minimization** still applies.

### 18.3. Log Floods and Availability

An attacker sends 100,000 DENY requests to flood log storage. Controls:

1. Bounded input/event sizes.
2. Rate/volume controls at anonymous edges.
3. Partitioned ingestion quotas reserving capacity for mandatory classes.
4. Durable queues/backpressure and retention limits.
5. Metrics/aggregates for high-volume repeated failures per policy.
6. Health/sequence/drop counters and coverage-loss alerts.

**Never let logger capacity exhaustion fail open** on privileged actions. Define clear failure behavior per risk tier when mandatory events cannot be written.

## 19. Privacy-by-Design for Authorization Observability

### 19.1. More Logging Does Not Equal Better Security

Policy evaluation may inspect groups, addresses, device posture, location, risk scores, or sensitive attributes. Never copy the entire **policy evaluation input** into logs for every request.

Instead:

- Log **effective decisions** and safe reason codes.
- Log references/versions instead of raw attributes.
- Keep per-resource IDs only when needed for investigation with matching access control.
- Separate security audits (longer policy retention) from debug traces (shorter retention).
- Classify event fields and enforce schema allowlists.

### 19.2. Avoid Logging Raw JWTs, Even Over "Encrypted Transport"

Bearer tokens travel over HTTPS, yet once written into logs or APMs, anyone with log access can impersonate the user while the token remains valid. **TLS protects hops**, not plaintext written to logs.

If token correlation is needed, consider a **non-reversible, keyed fingerprint** approved by security design with rotation and retention limits; never treat simple hashes of small-domain values as full anonymization. Never use fingerprints as authorization credentials.

### 19.3. Should Actor IDs and Resource IDs Be Logged?

They may be required for BOLA investigations, yet remain **personal or internally sensitive data**. Environments often:

- Store opaque IDs behind restricted read permissions.
- Query by tenant/case through authorized systems.
- Redact on general dashboards.
- Restrict resolving opaque refs back to real identities to security analysts.
- Enforce retention and deletion/erasure workflows per reviewed policy.

Never assume pseudonymous IDs automatically exempt logs from privacy controls.

### 19.4. Do Not Log Full Policy Rule Trees

A `ROLE_MISSING` reason usually suffices for debugging. Logging full policy predicates, internal roles, protected resources, and risk inputs lets anyone with log-read access reverse-engineer defenses. When detailed evaluation traces are needed, provide them via **authorized debugging sessions** with TTLs and access auditing.

### 19.5. Secret Detection at the Source

Use schema allowlists so emitters accept only approved fields. Avoid generic `logger.info({...req})`. Add tests scanning outputs from fixtures containing:

```text
Authorization: Bearer secret-test-token
Cookie: session=secret-test-cookie
https://download.example.invalid/file?token=secret-signed-url
```

Ensure those values **never appear** in audit events, traces, or metrics—while avoiding printing the test secrets themselves into CI failure logs.

## 20. Preventing Spoofing and Tampering/Deletion of Decision Logs

If callers can forge `ALLOW` events or an RCE-compromised service can delete its own logs, investigations collapse.

### 20.1. Least Privilege for the Log Pipeline

```text
documents-api-prod:
  -> can submit approved authorization events
  -> cannot UPDATE/DELETE sealed audit history
  -> cannot modify security retention/IAM/signing key policy

audit-collector:
  -> verifies producer workload identity
  -> validates event schema and bounded size
  -> appends to protected store

security-verifier:
  -> read/verify protected events/checkpoints
  -> cannot rewrite history
```

### 20.2. Audit Events and Tamper Evidence

Protected audits can use **append-only stores, WORM retention, hash chains, signed checkpoints, and external anchors** aligned with risk. These detect edits, deletions, or rollbacks **after events are received and sealed**, yet do not prove the application emitted every event in the first place.

To detect missing decisions:

- Reconcile **access requests and business operations** against expected PEP events.
- Check route/handler coverage, including GraphQL/queue/CLI paths.
- Monitor producer heartbeats, sequence gaps, and audit outbox lag.
- Compare control-plane logs/policy changes with authorization events.
- Test that **DENY** has no side effects and **ALLOW** is enforced at actual execution points.

### 20.3. Do Not Trust Trace Exports as Sealed Audits

Tracing backends may sample/drop traces or change retention. When tamper-resistant evidence is needed, send **mandatory decision events** to an audit sink with retention/integrity controls and use traces for deeper debugging. Never claim 100% immutable tracing audits unless infrastructure enforces it.

### 20.4. Log Read Access Must Also Be Audited

Because authz logs reveal actors, tenants, resources, and policy failures, users querying or exporting logs need `security.audit.read/export` permissions, pagination/cost limits, approvals where required, and **access auditing on evidence**. A tenant admin must not default to viewing platform-wide logs.

## 21. Storing Decision Events for Investigation Without Granting Edit Rights

A typical design separates **event ingestion**, **protected archive**, **query index**, and **security analytics**.

```mermaid
flowchart TB
    API["Business PEP / AuthN boundary"]
    OUT[("Mandatory audit outbox")]
    PUB["Authenticated publisher"]
    COL["Security collector<br/>schema + provenance + dedup"]
    ARCH[("Protected audit archive<br/>append / WORM if needed")]
    IDX[("Search index / data warehouse<br/>derived projection")]
    VERIFIED["Read-only verifier<br/>check integrity + coverage"]
    ALERT["Security alerts"]
    DASH["Authorized investigation UI"]

    API -->|"Commit audit intent"| OUT
    OUT --> PUB
    PUB --> COL
    COL --> ARCH
    ARCH --> IDX
    ARCH --> VERIFIED
    IDX --> DASH
    VERIFIED -. "Mismatch / gaps" .-> ALERT
    IDX -. "Behavioral detections" .-> ALERT
```

### 21.1. Search Indexes Are Not Automatically the Source of Truth

Indexes can be rebuilt, document mappings changed, and data projected. When proving an event existed and was never altered, query the **protected archive and integrity evidence** rather than trusting a single dashboard line.

### 21.2. Should You Use a Relational Table?

Relational databases can store decisions well with proper indexes and partitioning, provided you enforce:

- **Append-only** rights for services/collectors; never let business roles `UPDATE/DELETE` sealed records.
- Deduplication by verified producer + event identity.
- Policy-owned retention/partition cleanup; never auto-purge mandatory evidence.
- Indexes on `occurredAt, service, action, enforcement, reason family` and investigative keys.
- **Query rate/row limits**, tenant filtering, and audit-reader authorization.
- Independent replicas/anchors if the threat model includes a DB admin altering history.

### 21.3. Illustrative SQL Schema

```sql
CREATE TABLE security_authorization_events (
  event_id             text PRIMARY KEY,
  schema_version       integer NOT NULL,
  source_service       text NOT NULL,
  pep_id               text NOT NULL,
  decision_id          text NOT NULL,
  occurred_at          timestamptz NOT NULL,
  received_at          timestamptz NOT NULL DEFAULT now(),
  actor_kind           text,
  actor_ref            text,
  executor_ref         text NOT NULL,
  tenant_ref           text,
  action               text NOT NULL,
  resource_kind        text NOT NULL,
  resource_ref         text,
  policy_id            text,
  policy_version       text,
  evaluation           text NOT NULL,
  enforcement          text NOT NULL,
  reason_code          text NOT NULL,
  request_id           text,
  command_id           text,
  decision_latency_ms  integer CHECK (decision_latency_ms >= 0),
  event_digest         bytea NOT NULL
);

CREATE INDEX authz_events_action_time_idx
  ON security_authorization_events (action, occurred_at DESC);

CREATE INDEX authz_events_tenant_time_idx
  ON security_authorization_events (tenant_ref, occurred_at DESC);

CREATE INDEX authz_events_enforcement_time_idx
  ON security_authorization_events (enforcement, occurred_at DESC);
```

**Example limitations:** this is a **simplified** schema omitting full CHECK enums, producer namespaces, partition policies, row-level access, confidential-field protection, and signatures/verification. `event_id` is globally unique only if the generator/protocol guarantees it; multi-producer setups may need composite identities. DDL alone does not enforce append-only or WORM guarantees.

### 21.4. Separating Writers and Readers

```sql
-- Example policy for dedicated audit roles, assuming roles already exist.
REVOKE ALL ON security_authorization_events FROM PUBLIC;
GRANT INSERT ON security_authorization_events TO audit_ingest_writer;
GRANT SELECT ON security_authorization_events TO audit_verifier_reader;
```

Beyond these statements, audit **schema privileges, existing grants, table ownership, role inheritance, views, triggers, superusers/admins, and CI migration privileges**. If the application still owns the table, a standalone `GRANT` will not stop an RCE from tampering with records.

### 21.5. Investigative Exports Are Sensitive Operations

Exporting `all denied decisions last 30 days` reveals identifiers and tenant activity. Require **purpose/case, approval, max rows, output policy, access auditing, and retention**, never letting any read-only user export full logs arbitrarily.

## 22. Safe Queries for Anomaly Detection

The queries below illustrate analyzing an event store matching Section 21's schema. Run them only in **authorized data environments**, never copying raw actor/resource identifiers onto public dashboards.

### 22.1. DENY Trends by Action and Reason

```sql
SELECT
    action,
    reason_code,
    date_trunc('hour', occurred_at) AS hour_bucket,
    count(*) AS denied_events
FROM security_authorization_events
WHERE enforcement = 'DENY'
  AND occurred_at >= :from_timestamp
  AND occurred_at < :to_timestamp
GROUP BY action, reason_code, date_trunc('hour', occurred_at)
ORDER BY hour_bucket DESC, denied_events DESC
LIMIT 500;
```

**Meaning:** a spike in `TENANT_MISMATCH` may indicate cross-tenant probing or a client bug; check source, traffic baseline, and related ALLOWs. A spike in `POLICY_EVALUATION_TIMEOUT` usually signals PDP/PIP operational trouble.

### 22.2. Detecting Repeated DENYs on the Same Actor/Action

```sql
SELECT
    actor_ref,
    action,
    count(*) AS denied_count
FROM security_authorization_events
WHERE enforcement = 'DENY'
  AND actor_ref IS NOT NULL
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY actor_ref, action
HAVING count(*) >= :threshold
ORDER BY denied_count DESC
LIMIT 100;
```

**Note:** thresholds are **detection heuristics**, not proof of malicious intent. Repeated DENYs can come from broken integrations or users hitting new permissions. Actor IDs can be sensitive; show results only in access-controlled, audited tools.

### 22.3. Comparing Policy Version Rollouts

```sql
SELECT
    policy_version,
    action,
    evaluation,
    count(*) AS decisions
FROM security_authorization_events
WHERE policy_id = 'document-access'
  AND occurred_at >= :rollout_start
  AND occurred_at < :rollout_end
GROUP BY policy_version, action, evaluation
ORDER BY policy_version, action, evaluation;
```

Seeing higher DENYs in v43 does not prove regression if v43 serves a different user cohort or traffic volume. Include **traffic cohorts/feature flags and authorized samples**, avoiding uncontrolled whole-production experiments.

### 22.4. Correlating to Business Outcomes

A query looking for `PERMIT` where execution failed should join with business events via `commandId` or `requestId`; however, a missing outcome row may be caused by **async lag**, sampling, or dropped events. Classify those as `UNCONFIRMED` instead of assuming `FAIL`.

Conversely, a committed side effect **lacking a PEP event** within the allowed window is an important integrity/coverage signal.

### 22.5. SQL Queries Are Access-Controlled Consumers

An analyst could accidentally run an unbounded `SELECT *` and export PII. Security logs need:

- Read roles scoped by tenant/operational function.
- Mandatory time-range and row limits.
- Approved column projections.
- Query auditing and bulk-export alerts.
- Sufficient retention for investigation without indefinite retention unless required.

## 23. From Logs to Detection Rules: Avoiding False Positives

### 23.1. Rules Must State Intent

Example:

```text
Signal: TENANT_MISMATCH denies per verified actor increase sharply.
Scope: documents API, per-tenant or global cohort.
Baseline: rolling historical period for same traffic class.
Conditions: minimum request volume + rate threshold.
Severity: elevated only when combined with sensitive resources
          or recent unusual ALLOW/export behavior.
Response: investigate, rate limit where appropriate;
          do not automatically delete tenant data or grant admin.
```

A rule `"DENY > 100"` lacking rate, time window, and user baseline causes false positives and lets attackers **flood logs to overwhelm the SOC**.

### 23.2. Valuable Detection Categories

| Category | Signal | Questions to Check |
| --- | --- | --- |
| **BOLA/IDOR probing** | Many resource IDs and `RESOURCE_NOT_VISIBLE` | Is the actor scanning IDs? Any unexpected ALLOWs? |
| **BFLA probing** | User repeatedly calls admin functions and gets DENY | Frontend/backend permission mismatch or attack? |
| **Cross-tenant attempts** | `TENANT_MISMATCH` across multiple services | Misconfigured actor/token/group? |
| **Policy drift** | Same cohort gets v42 DENY, v43 ALLOW | Did the rule rollout open permissions? |
| **PDP dependency failure** | `INDETERMINATE`, timeouts, missing attributes | SLO breached; is fail-secure holding? |
| **Stale policy cache** | Cached `ALLOW` using a revoked version | Is cache invalidation lagging beyond policy? |
| **Unauthorized bulk access** | `ALLOW export-bulk` rises outside approvals | Real permissions, job grants, and outcomes? |
| **Service-to-service abuse** | Workload calls out-of-duty actions | Compromised mTLS identity or abused token scope? |
| **Enforcement bypass** | Committed sensitive effect missing matching decision | Code path skipping authorization? |
| **Audit evasion** | Missing expected PEP events / collector gaps | Logger disabled, dropped messages, or RCE? |

### 23.3. Monitor Both ALLOW and DENY

Watching only DENY misses **overly broad permissions**: an attacker with a valid admin token keeps getting ALLOW. For sensitive operations, monitor **unusual ALLOWs**, correlating with approvals, change events, and business outcomes.

### 23.4. Do Not Treat "Many DENYs = Attacker"

A new UI might call `document.download` before permissions load, spiking DENYs due to a bug. Teams must distinguish UX issues from probing using verified principals, recent changes, resource patterns, and metrics.

### 23.5. Detection Responses Must Never Open Permissions

When a PDP failure spikes DENYs, operators may be tempted to flip on `allowAll` to restore traffic. Instead, roll back policy/config with approval, use **pre-designed bounded** fallbacks, and protect sensitive resources fail-securely.

## 24. Completeness: How to Know Decision Logs Are Not Missing

### 24.1. Even Well-Placed Logs Can Be Dropped

A service can:

1. Verify permission and execute the operation.
2. Push a log into a buffer.
3. Crash before flushing the log.

If the collector receives less, dashboards show only the remainder. That is an **observability gap**, not proof that no other commands ran.

### 24.2. Managing Completeness by Risk Tier

| Event Class | Example | Expected Evidence |
| --- | --- | --- |
| **Critical authorization** | Role/secret/policy changes, bulk exports | High-durability events + protection/verification per policy |
| **Important DENY** | Admin DENY, cross-tenant access | Bounded high-priority pipeline + coverage checks |
| **High-volume reads** | Millions of routine document read ALLOWs | Sampling/aggregation if policy permits |
| **PDP diagnostics** | Rule-matching traces | Optional diagnostics, short TTL |
| **Technical failures** | PDP timeouts / invalid policies | Structured error metrics + separate events by severity |

Never impose a **100% mandatory audit** requirement on an intentionally sampled pipeline and then claim completeness.

### 24.3. Transactional Outbox for Sensitive Mutations

```mermaid
sequenceDiagram
    participant U as User
    participant S as Role API / PEP
    participant D as Business DB
    participant O as Audit Outbox
    participant A as Audit Collector

    U->>S: POST role.assign
    S->>S: AuthN + PDP decision + enforcement
    S->>D: Begin transaction
    S->>D: Conditional role mutation
    S->>O: Insert mandatory audit intent in same DB transaction
    S->>D: COMMIT
    D-->>S: Committed
    O->>A: Publish (retry with stable eventId)
    A-->>O: Durable receipt
    S-->>U: Result per API contract
```

A transactional outbox lets **business changes and audit intents commit or roll back atomically** within a shared database transaction. It **does not prove** the event immediately sits in an independent audit store, and a DB admin could still alter the outbox if privileged. Bound publisher latency and add independent collectors, recovery, and cross-source reconciliation.

### 24.4. Strict Audit Receipts for Sensitive Actions

When policy requires evidence in an independent audit sink **before executing** sensitive key destruction or role grants, design a state machine:

```text
REQUESTED
  -> AUTHORIZED
  -> AUDIT_PREPARED_AND_DURABLE
  -> EFFECT_EXECUTED / DENIED
  -> OUTCOME_RECONCILED
```

Never assume one atomic transaction spans the audit sink, business DB, and KMS/provider. Define handling when **audit is prepared yet the effect fails**, or **the effect happens yet the outcome is unrecorded**, and how reconciliation resolves it.

### 24.5. Reconciling Business State Against Decision Logs

For example, every change to `tenant_role_memberships` must have:

- Verified authorization decision for `tenant.role.assign`.
- Side-effect/business commit event sharing the command ID.
- Audit receipt per policy.
- Control-plane/DB change evidence where applicable.

When a commit lacks a decision, alert **AUTHORIZATION_AUDIT_COVERAGE_GAP** rather than backfilling a fake ALLOW event to tidy metrics.

### 24.6. Heartbeats and Sequences

A service emitting zero decision events for an hour could have **zero traffic** or a disabled logger. Use ingress request counts, expected PEP calls, source heartbeats, collector sequence/high-water marks, and audit outbox age to distinguish the two.

## 25. Auditing and Privacy When Logging DENYs Too

### 25.1. Even a DENY Can Reveal Resource Existence

If a log records `reasonCode=RESOURCE_EXISTS_BUT_NOT_AUTHORIZED` and a support analyst from another tenant reads it, it exposes the existence of a sensitive document. Therefore:

- Use `RESOURCE_NOT_VISIBLE` when response policies aim to prevent enumeration.
- Store finer details in Restricted security audits under tight access control when legitimately needed.
- Never surface internal reasons on public APIs.

### 25.2. Audit Audiences and Who May View What

| Role | Typically Appropriate Scope |
| --- | --- |
| Tenant audit viewer | Events belonging to their tenant with non-sensitive fields per contract |
| Platform security analyst | Cross-tenant events under investigative authority, case-bound access |
| Application developer | Aggregated/coded diagnostics, never full user PII |
| Compliance auditor | Proof/events within audit scope and retention policy |
| Service account writer | Submit events only; cannot read full history |
| Key/retention admin | Manage infrastructure per SoD; cannot arbitrarily edit/delete evidence |

Specific scopes must be codified in policy and tested rather than granting one generic `admin` role everything.

### 25.3. Store Policy Explanations to Reproduce Decisions, or Only Versions?

Reproducing past decisions requires retaining **policy bundles/versions and necessary attribute sources** under governance. Avoid stuffing full policies/attributes into every single event if doing so leaks data; hold authenticated references to versioned artifacts with matching retention/ACLs.

If historical attribute values no longer exist, state the limitation clearly: **past evaluations cannot be deterministically reproduced** from reason codes and policy versions alone.

## 26. Security Observability Needs Its Own Monitoring

### 26.1. Suggested SLIs/SLOs

| SLI | Meaning |
| --- | --- |
| Policy evaluation success/error rate | Are PDP/PIP functioning? |
| Authz decision latency p95/p99 | Is authz slowing down APIs/services? |
| `INDETERMINATE` rate | How many decisions could not be evaluated? |
| Mandatory event ingest delay | Are critical events reaching collectors on time? |
| Event drop/overflow count | Are logs dropping at sources or buffers? |
| Outbox oldest pending age | How long do audit intents sit pending? |
| Decision-to-business coverage ratio | Do sensitive actions have matching authz events? |
| Verifier heartbeat / checkpoint age | Is evidence verified periodically? |
| Policy version distribution | Are nodes drifting during rollouts? |
| Cache-age distribution | How stale are cached permissions allowed to get? |
| Collector auth failures | Are rogue producers or broken credentials hitting ingestion? |

Concrete SLO targets (such as 99.9% coverage or under 30 seconds) must come from **empirical measurement and risk policy**, never one universal number.

### 26.2. Dashboards Do Not Replace Investigations

A `denies/sec` chart is an indicator, whereas incident investigation demands event provenance, actor/executor/resource scope, policy history, retained logs, and business outcomes. Never accuse a user of fraud from one aggregate figure.

### 26.3. Alert When the Verifier Stops Running

`hash_mismatch_count=0` can simply mean the verifier is offline. Monitor **last successful verification timestamp, checkpoint freshness, source coverage, and heartbeats**, alerting when approved intervals are exceeded.

### 26.4. The Metric Pipeline Can Also Be DoS'd

If every denial spawns a distinct time series tagged with `resourceId`, an attacker guessing millions of IDs causes high-cardinality resource exhaustion. Use finite label enums only; place actor/resource specifics into secured audit lookups instead.

## 27. Testing Security Observability and Authorization Enforcement

The goal is not merely asserting "the log contains the word DENY." Tests must prove **the command was actually blocked**, logs recorded accurate decision/actor/resource/policy without secrets, and logging errors **never grant new permissions**.

### 27.1. Negative Test Matrix

| # | Case | What Must Be Proven |
| --- | --- | --- |
| 1 | Caller without token | AuthN rejected; no actor assigned from unverified claims |
| 2 | JWT with bad signature or audience | Subject/tenant distrusted; no business side effects |
| 3 | Caller sends `X-User-Id: admin` | Log actor comes from verified context; no spoofing |
| 4 | Client sends another `X-Tenant-Id` | Resource/tenant scope is not swapped |
| 5 | Viewer calls `tenant.role.assign` | DENY, no role changes, decision event shows exact action |
| 6 | Tenant A user requests Tenant B resource | DENY; no owner/data leaked via response or public logs |
| 7 | User has function permission, lacks resource ACL | Final DENY despite coarse PEP ALLOW |
| 8 | PDP returns `NOT_APPLICABLE` | PEP DENY; logs accurate raw evaluation and final enforcement |
| 9 | PDP returns `INDETERMINATE` | Not ALLOW; reason family reflects infrastructure |
| 10 | PDP timeout | Fail-secure, alert, not mislogged as `INSUFFICIENT_PERMISSION` |
| 11 | PIP lookup error | Error event has safe reason; operation blocked |
| 12 | Required MFA obligation unmet | Final DENY; PDP PERMIT not treated as final allow |
| 13 | User sends malformed/oversized `X-Request-Id` | Validated/trusted ID generated; no log injection |
| 14 | Trace baggage contains `role=admin` | Does not alter actor, policy, or verified log identity |
| 15 | Resource revoked between check and use | No policy-violating execution; logs stale-version/cancel |
| 16 | Stale policy cache after revocation | Revalidation/invalidation follows policy; cache source noted |
| 17 | PEP runs policy v42 and v43 across two nodes | Logs show exact versions; detection catches drift |
| 18 | Nonexistent resource whose URL ID is a sensitive tenant name | Never guesses owner or leaks existence |
| 19 | GraphQL mutation invokes domain action via alternate route | Still enforces AuthZ and emits scoped events |
| 20 | Direct internal RPC bypasses Gateway | Resource service PEP still enforces and logs |
| 21 | Worker queue event includes `isAdmin=true` | Ignores payload claim; verifies workload/job grant |
| 22 | Job executes after delegated grant expires | Execution DENY; enqueue ALLOW does not confer lasting right |
| 23 | Webhook spoofs source to alter permissions | Not executed; signature/provenance check logged safely |
| 24 | Audit event retried with same ID/digest | Logical event not duplicated; receipts/sequences stay intact |
| 25 | Audit duplicate ID with different digest | Conflict/alert raised; old event not overwritten |
| 26 | Logger throws inside DENY path | Business operation never executes |
| 27 | PDP DENY yet handler has unconditional fallthrough | Negative test catches business side effect |
| 28 | Sensitive business commit missing matching decision | Coverage/reconciliation alert fires |
| 29 | Collector outage | Mandatory audit failure policy applies; never defaults to ALLOW |
| 30 | Buffer/queue fills from DENY spam | Mandatory events protected; drop counters and alerts active |
| 31 | Traces sampled out | Mandatory security decision audits still exist |
| 32 | Access log shows HTTP 200 yet operation rolled back | Outcome event does not report `COMMITTED` |
| 33 | Authorization event contains bearer token | Schema/secret detection gate rejects |
| 34 | Authorization event contains raw document | Allowlist/redaction blocks |
| 35 | Metric labels contain `userId`/`resourceId` | Cardinality/privacy gate catches |
| 36 | Tenant audit viewer queries another tenant | Read API DENY; returns no decision details |
| 37 | Reader lacks `security audit export` permission | DENY; no download link created |
| 38 | App log writer attempts `UPDATE/DELETE` on sealed event | Effective permissions deny |
| 39 | Primary archive rolled back to old snapshot | Independent anchor/coverage detects |
| 40 | Verifier stops running while `hash mismatch=0` | Heartbeat/freshness alert fires |
| 41 | Security dashboard loses all DENYs after deploy | Producer coverage monitor detects |
| 42 | Policy reason contains raw exception/SQL | Log encoder sanitizes/allowlists; no secrets emitted |
| 43 | Privileged ALLOW outside approved maintenance | Correlation/detection alert fires |
| 44 | Public 403 reveals resource group/role policy | Response mapping hides internal reasons |
| 45 | Signed-URL issuance after authz DENY | No signed URL or capability issued |
| 46 | One HTTP request triggers multiple PDP checks | Logs distinct decisions and final enforcement; no double-counting |
| 47 | Access log shows 404 due to existence cloaking | Internal event preserves DENY safely; never inferred as "absent" |
| 48 | App RCE has permissions to alter retention/signing policy | SoD/IAM test detects or prevents privilege |

### 27.2. Positive Tests

1. User authorized for document/tenant → `PERMIT` + `ALLOW`, accurate business outcome, complete identity/versions logged.
2. User lacking permission → `DENY` + `ENFORCED_DENY`, no data read, safe reason code.
3. PDP unavailable → `INDETERMINATE` + final DENY; availability signal sent to operations.
4. Request with multiple policy checks → accurate per-check correlation, final action not double-counted.
5. Valid async job with grant → logs initiating actor, executing workload, and job/decision IDs.
6. Retried job intent → logs attempts with only one logical side effect.
7. Valid policy v42→v43 rollout → logged versions support cohort analysis and catching policy shifts.
8. Properly scoped policy cache hit → event records source/cache age; never reuses another principal's cache.
9. Audit pipeline receives duplicate event delivery → stores logical event once.
10. Approved security analyst queries scoped decisions → paginated query, access audited.
11. Trace sampling reduced under load → mandatory decision events remain intact per coverage policy.
12. Periodic log retention/verification runs → reads back events, verifies checkpoints and signer history where applicable.

### 27.3. Unit-Level Tests Are Not Enough

A unit test:

```ts
expect(canDownload(user, document)).toBe(false);
```

only proves a helper returns false inside a fixture. It **does not prove** the real HTTP handler, GraphQL resolver, queue worker, or storage adapter **calls the helper and blocks side effects**. Integration tests across DB/permission boundaries and business outcomes are required.

### 27.4. Integration Test Pseudocode Examples

```ts
describe("document download authorization observability", () => {
  it("denies cross-tenant access and logs real enforcement", async () => {
    const actor = await fixtureUser("tenant-A", ["document.read"]);
    const before = await storageFixture.downloadCounter("doc-B-9");

    const response = await api.as(actor)
      .get("/api/documents/doc-B-9/download");

    expect([403, 404]).toContain(response.status);
    expect(await storageFixture.downloadCounter("doc-B-9"))
      .toBe(before);

    const audit = await auditFixture.findByRequestId(
      response.trustedRequestId
    );
    expect(audit.enforcement).toBe("DENY");
    expect(audit.action).toBe("document.download");
    expect(audit.actorId).toBe(actor.verifiedId);
    expect(audit.reasonCode).toBe("RESOURCE_NOT_VISIBLE");
    expect(audit.rawAuthorizationToken).toBeUndefined();
  });

  it("fails securely if PDP times out", async () => {
    await pdpSandbox.injectTimeout();
    const actor = await fixtureUser("tenant-A", ["document.download"]);
    const before = await storageFixture.downloadCounter("doc-A-3");

    const response = await api.as(actor)
      .get("/api/documents/doc-A-3/download");

    expect([403, 503]).toContain(response.status);
    expect(await storageFixture.downloadCounter("doc-A-3"))
      .toBe(before);

    const audit = await auditFixture.findByRequestId(
      response.trustedRequestId
    );
    expect(audit.evaluation).toBe("INDETERMINATE");
    expect(audit.enforcement).toBe("DENY");
    expect(audit.reasonCode).toBe("POLICY_EVALUATION_UNAVAILABLE");
  });
});
```

This is **pseudocode with hypothetical fixtures and interfaces**. Production tests must run against real servers/databases/PDP sandboxes with synthetic tenant data. Exact HTTP statuses depend on API contracts; what must hold is **DENY causes no side effects** and logs leak no sensitive info.

### 27.5. Checking Logs After Audit Pipeline Crashes

Inject faults at these points:

```text
T1: before PDP evaluate
T2: after PDP PERMIT, before PEP enforcement
T3: after PEP ALLOW, before business effect
T4: after DB business COMMIT, before audit emit
T5: after outbox COMMIT, before publisher send
T6: collector receive, before durable persist
T7: after persist, before publisher ACK
T8: after checkpoint seal, before independent anchor
T9: after archive restore, before verifier run
T10: worker job grant expires between enqueue and execution
T11: resource revoked between decision and data read
T12: PDP policy version rollout between two requests
```

**Each milestone represents a distinct failure mode.** At T4/T5, transaction/outbox design determines whether evidence is lost. T3 requires TOCTOU/permitted-operation contracts; never mark business committed before it happens.

### 27.6. Mutation Tests

In a sandbox, temporarily:

- Remove the resource-level PEP from Documents API.
- Trust client-sent `X-User-Id`/`X-Tenant-Id`.
- Flip `if (DENY)` to ALLOW.
- Use a decision cache without principal/tenant scoping.
- Drop logging on GraphQL/bulk-export paths.
- Disable the audit outbox for `tenant.role.assign`.
- Let logger exceptions execute the business operation.
- Remove policy version from the event schema.
- Put raw bearer tokens into structured logs.
- Remove read-access checks on security audits.
- Let trace sampling drop mandatory audits.
- Disable the `missing decision event` monitor.

Your test suite/config gates must catch every mutation. If HTTP returns 403 yet storage bytes were still read, **authorization failed**.

### 27.7. Safe Testing Scope

Never probe resource IDs, run cross-tenant attacks, or run outage-inducing load on production outside authorized scope. Use **test identities/tenants, mock/sandbox providers, bounded traffic, and isolation policies** to verify controls.

## 28. Incident Response: From Logs to Evidence

Suppose the security team receives an alert for `ALLOW document.export-bulk` outside business hours.

### 28.1. Investigation Sequence

1. **Identify the event**: `eventId/decisionId`, source service, policy version, decision source, and timestamp.
2. **Verify provenance**: emitter identity, audit receipt, integrity verification status, and checkpoints if present.
3. **Verify actor/executor**: verified user, service workload, delegated grant, session traits—never trusting raw client headers.
4. **Determine resource scope**: tenant owner, action, document IDs, or data classification per investigator ACL.
5. **Check policy context**: policy bundle/role version/approvals and prior changes.
6. **Correlate business outcomes**: job enqueue, worker execution, export object created, signed URL issued, download/access events.
7. **Find related attempts**: prior DENYs, `INDETERMINATE`s, resource probing, or unusual cache hits?
8. **Check coverage**: any requests/side effects lacking authorization events? Collector/verifier gaps?
9. **Contain current risk**: revoke grants/tokens or temporarily suspend capabilities per procedure once evidenced and authorized.
10. **Preserve evidence**: protected logs, business states, policy history, control-plane changes, incident case IDs, and chain of custody.

### 28.2. Do Not Infer from ALLOW That Data Left the System

`ALLOW` may occur while the export worker crashes before creating the file. Conversely, a file might be downloaded via an existing valid link even after enqueue-time authorization is revoked. Connect **decision → actual side effect → output access**.

### 28.3. Do Not Infer from DENY That No Bypass Path Exists

If one PEP returns DENY while an attacker calls storage using another credential, local DENY logs miss the full picture. Cross-check object storage access logs, KMS usage, DB logs, and service mesh/call graphs.

### 28.4. Logs Can Be Wrong Due to Bugs, Not Attacks

A wrong `actorId` caused by an identity-propagation bug can mislead severely. Never silently edit sealed records; add provenance-tracked corrections/annotations, document the root cause, and strengthen verification/contract tests. Security decision logs support investigation—they **do not determine personal intent on their own**.

### 28.5. When Disabled Logging Is Discovered

Determine the affected timeframe and services, restore compliant logging, preserve remaining logs, and reconcile business/DB/control-plane sources. Never fabricate unverified `ALLOW` events to "backfill" history.

## 29. Migration: From `console.log(canAccess)` to Security Decision Events

### 29.1. Discovery and Inventory

1. List **all function and resource PEPs** across REST, GraphQL, gRPC, queues, jobs, admin CLIs, and provider callbacks.
2. Find code paths that `return data` or commit side effects without calling authorization.
3. Classify events: critical ALLOW/DENY, high-volume reads, PDP errors, technical diagnostics.
4. Identify existing log sinks, token/PII leaks, read/write permissions, retention, and sampling.
5. Document policy engines, PDP endpoints, caching strategies, and policy version management.

### 29.2. Standardize Contracts and Emitters

1. Define event schema v1, event IDs, decision IDs, canonical actions/reasons.
2. Build **trusted principal/resource contexts** via middleware/lookups.
3. Create an emitter library accepting only allowlisted fields and source identities.
4. Separate `evaluation`, `enforcement`, and business `outcome`.
5. Enforce schema/secret-leak tests on emitter outputs.
6. Ensure PEPs enforce real decisions rather than logging-only.

### 29.3. Phased Rollout

- **Instrumentation phase:** emit events at selected high-risk PEPs; verify actor/resource accuracy.
- **Coverage phase:** cover all sensitive actions; reconcile access/business events with decision logs.
- **Protection phase:** route mandatory events into protected audit sinks with outboxes, receipts, retention, and verification.
- **Detection phase:** dashboards for deny reasons, policy drift, indeterminate spikes, privileged ALLOWs, and missing coverage.
- **Retirement phase:** remove raw body/token logging and duplicate/inconsistent legacy messages.

### 29.4. Shadow Policy Evaluation During Migration

You can run a new policy in **shadow mode** solely to compare against the active policy:

```text
effectivePolicy=v42  -> ALLOW, PEP enforced
shadowPolicy=v43     -> DENY, NOT enforced
comparison           -> DIVERGENCE
```

Log **SHADOW_DECISION** separately and mark `enforced=false`. Never let security analysts think the shadow policy actually blocked the request. Shadow evaluations must also be cost-bounded, data-protected, and side-effect-free.

### 29.5. Bounded Backfill of Historical Logs

If legacy logs lack principal/resource/policy versions, never retroactively stamp current versions onto old events. You may migrate, annotate source/verification gaps, and set a clear cutover point where versioned evidence begins. Incomplete past logs **cannot magically become complete by signing them today**.

### 29.6. Rollbacks Must Never Bypass AuthZ

If a new emitter slows down the API, roll back to an approved stable logging implementation, reduce optional diagnostics, or use bounded buffering. **Never disable PDP/PEP** because logging failed; when audits are mandatory, enforce the agreed failure policy.

## 30. Practice Exercise: Insufficient Logs to Investigate Multi-Tenant Document Leakage

### 30.1. Current Architecture

A SaaS company offers document storage, sharing, reporting, and data exports:

```text
Browser / Partner App
        |
        v
   API Gateway
   - verifies JWT
   - logs HTTP status
   - trusts X-Tenant-Id
        |
        +--------> REST Documents API
        |          - canReadDocument() returns bool
        |          - logs ALLOW/DENY at route
        |          - loads DB entity after check
        |
        +--------> GraphQL API
        |          - can list all documents
        |          - no resource-level decision log
        |
        +--------> Async Export Jobs
                   - accepts isAdmin from queue
                   - workers share one privileged DB account
                   - one ALLOW at enqueue, none at execution

Central PDP -> emits debug logs to same application log store
Audit DB -> mutable by app and DB admin
Metrics -> labels userId + documentId
Object storage -> signed URLs and access logs
```

Current issues:

1. Gateway logs `403` without actor, decision source, or reason.
2. Documents API takes `tenantId` from a client-sent header.
3. Authorization returns a plain boolean, reporting policy timeouts as missing roles.
4. A request allowed by Gateway and denied by backend still shows `ALLOW` on dashboards.
5. REST handler logs `ALLOW` before actual storage read, with no business outcome.
6. GraphQL resolver uses a separate helper and emits no resource-level events.
7. Export Worker trusts `isAdmin=true` from queue messages.
8. Worker executes 30 minutes after the user lost permissions.
9. PDP caches by `documentId` without principal/tenant scoping.
10. Policy rollouts v42/v43 are unrecorded in events.
11. Client trace headers/baggage are used as user identity.
12. An RCE can delete records inside the application audit database.
13. Mandatory events are sampled alongside traces to save costs.
14. Logs contain raw JWTs and signed download URLs.
15. Metrics attach raw `userId` and `documentId` labels, causing high cardinality.
16. Log collector times out yet the service still `ALLOW`s any admin command.
17. Tenant admins can search events belonging to other tenants.
18. Outbox/export business commits lack corresponding decision events.
19. No tracking for verifier heartbeats or missing PEP events.
20. When the public API returns 404, engineers assume "document does not exist" even when PEP cloaked an authorization DENY.

### 30.2. Tasks

1. Draw a **trust-boundary graph** connecting client, Gateway, PEP/PDP/PIP, Documents DB, Export Worker, Audit Collector, and object storage.
2. Classify the 20 issues into **AuthN/identity, authorization enforcement, observability completeness, privacy, integrity, availability, and distributed consistency**.
3. Propose a canonical `action`/`resource` taxonomy for `document.read/download/share/export-bulk` and `tenant.role.assign`.
4. Write an authorization event schema containing actor/executor, tenant/resource, policy version, evaluation/enforcement/reason, and correlation.
5. Specify **logging points** at Gateway, Documents API, GraphQL resolvers, and async execution. Where is the final decision required?
6. Design how `NOT_APPLICABLE`/`INDETERMINATE` map to fail-secure enforcement while preserving root causes in logs.
7. Choose which decisions are **mandatory audits** vs. sampleable diagnostics, specifying retention/privacy policies.
8. Fix authorization caching so user/tenant A's decision is never reused for user/tenant B.
9. Design actor + workload + delegated-grant propagation for export jobs and execution-time enforcement.
10. Create event correlation across `export.requested`, `authorization.decision`, `export.completed`, signed-URL issuance, and downloads.
11. Design producer identity, schema allowlists, protected log sinks, event deduplication, and read permissions.
12. Establish fail-secure policies for unavailable PDP and unavailable mandatory audit collectors.
13. Design alerts distinguishing `DENY spike due to TIMEOUT` from `DENY spike due to probing`.
14. Write queries/metrics to catch v42/v43 policy drift and unapproved sensitive ALLOWs.
15. Define least-privilege roles for audit writers, verifiers, tenant audit viewers, platform security reviewers, and key/retention admins.
16. Add negative tests covering route bypass, spoofed headers, trace spoofing, policy cache, TOCTOU, and outbox gaps.
17. Run fault injection at collector persist, PDP timeout, DB commit, and worker replay in a sandbox.
18. Write an ADR covering threat model, trade-offs, event schema, completeness, and detection windows.

### 30.3. Target Design

```mermaid
flowchart LR
    C["Client"]
    G["Gateway<br/>verify identity"]
    REST["Documents API<br/>resource PEP"]
    GRAPH["GraphQL<br/>resource PEP"]
    JOB["Job Service<br/>admission PEP"]
    W["Export Worker<br/>execution PEP"]
    P["PDP/PIP<br/>versioned policy"]
    DB[("Business DB")]
    AUD["Structured security audit emitter"]
    O[("Durable audit outbox")]
    COL["Authenticated collector"]
    STORE[("Protected archive")]
    VER["Verifier + coverage checks"]

    C --> G
    G --> REST
    G --> GRAPH
    G --> JOB
    JOB --> W
    REST --> P
    GRAPH --> P
    JOB --> P
    W --> P
    REST --> DB
    GRAPH --> DB
    W --> DB
    REST -. "Decision + enforcement" .-> AUD
    GRAPH -. "Decision + enforcement" .-> AUD
    JOB -. "Decision + enforcement" .-> AUD
    W -. "Decision + enforcement" .-> AUD
    AUD --> O
    O --> COL
    COL --> STORE
    STORE --> VER
```

**Authorization:** Resource owners re-evaluate principal/workload/grants at the boundary. The Gateway enforces coarse/access checks without replacing per-document authorization. Queue producers/consumers authenticate origins and job grants; workers ignore `isAdmin` payload flags.

**Observability:** Canonical event schema includes actor, executor, verified tenant/resource, action, evaluation, final enforcement, policy version, decision ID, request/command ID, and safe reason. Separate business outcome events confirm actual file generation/downloads. Traces aid correlation without replacing mandatory audits.

**Integrity and availability:** Critical decisions/outcomes use durable outboxes or strict receipts per risk tier. The Audit Collector authenticates producers and appends only to protected storage, while the security verifier checks integrity/coverage. PDP unavailable → `INDETERMINATE + DENY`; collector unavailable → conditional failure policy, never unintended `ALLOW`.

**Privacy:** Never log raw JWTs, cookies, signed URLs, or full policy evaluation inputs. Metrics use finite label enums; actor/resource references stay inside secured retention-bound audits.

**What to prove:** a Tenant A actor cannot download a Tenant B document via REST, GraphQL, workers, or object storage; all enforcement paths produce decision evidence; policy drift shows versions; protected events cannot be deleted by application writers; and business effects reconcile against authorization decisions.

### 30.4. Common Review Traps

Claiming "Gateway logs every request" still misses downstream PEP/resource decisions. Saying "store full JWTs and policy inputs to debug" leaks credentials. Saying "PDP returned true so log ALLOW and mark complete" ignores enforcement and side effects—test actual bypass paths instead.

## 31. Sample Architecture Decision Record (ADR)

```text
ADR-131: Structured authorization decision logging across PEPs

Context:
- Multi-tenant platform uses REST, GraphQL, async jobs, and
  service-to-service APIs; Gateway protects only part of traffic.
- Current logs lack actor/resource owner/policy versions, trust raw
  headers, and conflate decisions with business success.
- Some handlers skip resource PEPs, making bypasses hard to spot.
- Policy rollouts, caches, PDP outages, and revocations yield divergent decisions.
- Audit/trace pipelines have distinct sampling, privacy, and failure modes.

Objectives:
- Every sensitive PEP execution emits decision/enforcement evidence
  traceable to principal, resource, operation, context, and policy.
- DENY produces no side effects; PERMIT is never logged as COMMITTED.
- PDP timeouts/unknowns/not-applicable are classified separately and fail securely.
- Policy drift, BOLA/BFLA attempts, stale caches, missing decisions, and
  unusual privileged ALLOWs are observed per risk tier.
- Never log raw bearer tokens, cookies, PII bodies, or policy secrets.
- Mandatory evidence meets policy completeness/retention/integrity targets.

Decision:
- Adopt a common versioned structured event schema: eventId,
  decisionId, trusted request/command/job ID, service/pep/pdp,
  actor/executor, verified tenant/resource, action, policy/version,
  evaluation, final enforcement, safe reasonCode, timestamp/latency.
- AuthN context comes from verified middleware; resource/tenant ownership from
  authoritative lookups; distrust client-declared X-User-Id, X-Tenant-Id, or
  tracing baggage.
- Resource services own authorization; Gateway is a coarse/function-level
  defense-in-depth layer only.
- PEPs enforce PDP PERMIT only when obligations/preconditions still hold;
  DENY/NOT_APPLICABLE/INDETERMINATE/timeouts never grant access.
- Link PDP decision diagnostics and PEP enforcement events via
  decisionId; keep business outcome / DB commit events separate.
- For async jobs, enqueue and execution are distinct authorization contexts;
  actor + executor + delegated grant are verified and logged.
- Cached decisions record source, age, and policy/resource version;
  sensitive actions re-evaluate/revalidate per revocation semantics.
- Audit sink enforces schema allowlists, verified producer identities,
  append-only rights, retention, and independent validation per risk.
- High-risk ALLOW/DENY, privilege changes, and sensitive exports are
  mandatory events; sampling for diagnostics/high-volume reads
  is documented with coverage limitations.
- Business mutations store mandatory audit intents in transactional
  outboxes or receipt protocols; collector outages have risk-tiered
  fail-secure behaviors.
- Use traces for correlation and finite label enums for metrics; never
  attach actor/resource/request IDs as metric labels.
- Alert on deny reason families, indeterminate rates, policy drift,
  unusual ALLOWs, missing PEP events, and collector/verifier freshness.
- Audit-read/export requires resource/tenant permissions, approval where needed,
  purpose/audit trails, pagination, and storage/cost limits.
- Negative/integration/mutation tests are rollout gates, covering
  direct backend/GraphQL/worker bypass and no-side-effect on DENY.

Alternatives Not Chosen:
- Reading only Gateway HTTP 403 access logs.
- Logger.info(req.headers, req.body, canAccess) on every request.
- Collapsing PDP results into booleans and logging timeouts as ROLE_MISSING.
- Treating trace sampling as complete security audit evidence.
- Returning rule text/ACLs to clients to debug 403s.
- Letting logger exceptions flip requests to ALLOW for uptime.
- Attaching userId/documentId to all metric labels.
- Relying on client-supplied actor/tenant/trace fields.

Trade-offs:
- Event schemas and correlation increase complexity and storage costs.
- Mandatory auditing may raise latency or pause actions when the
  security audit store fails requirements.
- Attribute history/caching may not suffice to reproduce every decision
  unless snapshots/references and retention were planned upfront.
- Tracing/metrics and protected audits require two separate retention policies.
- Service owners must maintain PEP coverage when adding new routes/jobs.

Acceptance Criteria:
- Cross-tenant/function DENYs cause zero business side effects across REST,
  GraphQL, gRPC/queue jobs, and direct internal routes.
- Logs use verified actors/resource owners and resist client spoofing.
- Raw PERMIT and final ALLOW/DENY are separated; unmet obligations become
  DENY without prematurely logging business success.
- PDP unavailable / invalid bundle -> INDETERMINATE + DENY with alerts.
- Policy versions and cache source/age support rollout analysis.
- Sensitive command commits reconcile against matching PEP
  decisions and business outcomes; missing logs raise coverage alerts.
- Mandatory audits survive trace sampling; duplicate
  publisher deliveries do not create false duplicate events.
- Zero raw tokens, secret query params, or PII bodies in
  audits/traces/metrics; metric label cardinality stays bounded.
- Audit readers access only authorized scopes; exports record purpose/audits.
- Rollback/retention changes, stale verifiers, and collector gaps are
  controlled and alerted per threat model.

Residual Risks:
- A compromised producer/PEP prior to emission or bypassed paths can miss
  events; requires reconciliation and control-plane evidence.
- Policy versions alone do not reconstruct every historical attribute state.
- A compromised privileged actor can still obtain legitimate PERMITs;
  requires least privilege, approvals, quotas, and anomaly detection.
- Storage/verifier/control-plane keys are shared security authorities,
  requiring separation of duties and independent incident response.
- Enforcement and business outcomes can occur at different times,
  requiring accurate linkage and avoiding single-event conclusions.
```

## 32. Authorization Decision Logging Review Checklist

### 32.1. Objectives, Classification, and Coverage

- [ ] Use cases for decision logs defined: security audit, BOLA/BFLA investigation, policy debugging, incident response, drift detection.
- [ ] AuthN events, policy evaluation, final PEP enforcement, and business execution outcomes are separated.
- [ ] HTTP 200/403/404 are never treated as complete proof of resource authorization.
- [ ] Inventory exists for all function/resource PEPs across API Gateway, REST, GraphQL, gRPC, background jobs, and internal RPC/CLI.
- [ ] Mechanisms verify **no sensitive code paths bypass PEPs**, including direct backend access.
- [ ] Multi-layer operations emit final decision/enforcement events plus sub-decision IDs when needed.
- [ ] Mandatory vs. optional diagnostic event classes, coverage, and retention are categorized by risk.
- [ ] Sensitive `ALLOW` actions are monitored too, not only `DENY`s.

### 32.2. Identity and Trusted Data Sources

- [ ] Actor comes from verified AuthN context, never raw `X-User-Id`, unverified JWTs, or trace baggage.
- [ ] Executor/workload is recorded separately for service-to-service calls and background jobs.
- [ ] Approver/delegated grant is recorded/referenced when delegation or SoD applies.
- [ ] Tenant principal and resource owner are verified via authoritative sources.
- [ ] Actions use domain permission taxonomies/enums rather than raw URLs or HTTP methods alone.
- [ ] Resource scope, state/version, and grant expiry are checked at execution time per policy.
- [ ] Resource tenant ownership is never inferred from client-supplied path IDs or query params.
- [ ] Request/trace IDs are validated/generated at trusted ingress and never treated as identity proof.
- [ ] Audit log producers authenticate to collectors; forged events from arbitrary workloads are rejected.

### 32.3. Decision Semantics and Enforcement

- [ ] PDP result enums/formats are validated over trusted transport/sources.
- [ ] `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, and authn failures are distinguished per engine semantics.
- [ ] `NOT_APPLICABLE`/`INDETERMINATE` never default to ALLOW on sensitive operations.
- [ ] Obligations (MFA/approvals/etc.) are enforced; if unmet, final enforcement is DENY.
- [ ] Policy errors/timeouts carry distinct safe reason codes rather than being merged into missing roles.
- [ ] Policy ID/version, evaluator version, and relevant attribute/resource versions are logged as verifiable.
- [ ] Cache hits/sources/ages are observed; cache keys properly scope principal/tenant/action/resource and revocation semantics.
- [ ] TOCTOU across resource state changes is blocked or handled via conditional operations / re-evaluation.
- [ ] `ALLOW` events are never logged as business `COMMITTED` prior to confirmation.
- [ ] `DENY` produces no unauthorized data reads, writes, or provider side effects.
- [ ] Public responses never expose rule text, internal ACLs, group memberships, or out-of-scope resource existence.

### 32.4. Event Schema and Correlation

- [ ] Event schema includes version, event ID, decision ID, trusted request/command/job ID, and timestamp.
- [ ] Includes `sourceService`, `pepId`, `pdpId`, actor/executor, verified resource scope, action, evaluation, enforcement.
- [ ] Includes policy version, safe reason code, evaluation source, and decision latency where appropriate.
- [ ] Fields use enums/allowlists instead of arbitrary raw policy exception strings.
- [ ] Every decision/event has an identity for retries/dedup; same ID with differing digest is never silently overwritten.
- [ ] Multiple checks in one request have distinct IDs, accurate final results, and proper correlation.
- [ ] Business operation outcomes are emitted separately; async jobs have attempt IDs and stable business command IDs.
- [ ] Time semantics and clock drift are monitored; global ordering is not inferred purely from timestamps.
- [ ] Schema migrations/version changes have tests; mandatory fields are never silently dropped.

### 32.5. Privacy and Access Control

- [ ] No raw Authorization headers, access/refresh tokens, session cookies, signing keys, or passwords in logs.
- [ ] Never log full request/response bodies, document contents, or signed URLs beyond authorized need.
- [ ] Never log full policy inputs, role memberships, or risk attributes when safe reasons/references suffice.
- [ ] Event fields have sensitivity classification, retention, and matching read permissions.
- [ ] Audit read/export enforces function + resource/tenant authorization, pagination, and case/purpose when required.
- [ ] Tenant admins cannot view cross-tenant or platform-wide security details off-policy.
- [ ] Metric labels use finite enum sets; actor/resource/event IDs never become high-cardinality labels.
- [ ] Tracing/log collection enforces source-side redaction/allowlists; secret-pattern tests run before deployment.
- [ ] Pseudonymous IDs remain governed by privacy policy rather than being treated as fully anonymous.
- [ ] Retention, correction annotations, and erasure workflows are reviewed by authorized teams.

### 32.6. Durability, Tamper Evidence, and Fail Secure

- [ ] Mandatory events use durable outboxes/receipts or approved consistency mechanisms per action class.
- [ ] Collector `RECEIVED`, `PERSISTED`, `SEALED`, and `ANCHORED` are distinguished without overpromising guarantees.
- [ ] Business service / PEP writers lack `UPDATE/DELETE` rights on sealed audit history.
- [ ] Effective IAM, table ownership, CI/service accounts, signer/retention admins, and role inheritance have been reviewed.
- [ ] Protected archives, WORM/retention, checkpoints/verification, and independent control-plane audits apply per threat model.
- [ ] Tampering, deletion, truncation, or rollback of logs is detected within defined detection windows.
- [ ] Source inventories, heartbeats, sequence/drop counters, and decision-to-business reconciliation measure completeness.
- [ ] When PDP is unavailable, final enforcement fails securely; when audit collectors fail, mandatory operations follow explicit policy.
- [ ] Logger exceptions can never turn a `DENY` into an `ALLOW` side effect.
- [ ] Audit pipelines have bounded queues/backpressure and reserved capacity for mandatory security events.
- [ ] Log/trace sampling never drops critical decision events outside approved policy.

### 32.7. Monitoring, Testing, and Operations

- [ ] Metrics exist for evaluation latency p95/p99, timeouts, `INDETERMINATE`, and DENY reason families.
- [ ] Alerts exist for policy drift, stale caches, privileged ALLOWs, cross-tenant probing, and missing PEP events.
- [ ] Alerts exist for outbox age, collector errors/drops, verifier heartbeats, and checkpoint freshness.
- [ ] Evidence links decisions to actual data reads/exports/role changes and provider outcomes.
- [ ] Negative tests cover BOLA, BFLA, wrong tenant, spoofed principal, wrong audience, PDP outages, and unmet obligations.
- [ ] Tests cover REST, GraphQL, gRPC/queues, direct internal paths, async enqueue vs. execution, and revoked grants.
- [ ] Fault injection tests cover pre/post PDP evaluation, PEP enforcement, DB commits, outbox publishing, and collector persistence.
- [ ] Tests prove DENY **produces zero side effects**, beyond merely asserting HTTP 403.
- [ ] Secret-leak tests and high-cardinality checks run in CI.
- [ ] Mutation tests detect removed resource PEPs, flipped default-deny-to-allow, or disabled mandatory emitters.
- [ ] Security analysts have investigative runbooks and evidence-preservation procedures without modifying sealed logs.
- [ ] ADR documents threat model, schema, versioning, privacy, coverage/sampling, detection windows, and residual risks.

## 33. Self-Assessment Questions

1. Which core details distinguish an authorization decision log from an HTTP access log?
2. Why is a `403` insufficient to identify the cause and enforcement point of a decision?
3. What roles do PEP, PDP, PIP, and PAP play in an authorization architecture?
4. When the PDP returns `PERMIT`, can the system immediately log `businessOutcome=COMMITTED`? Why or why not?
5. How should `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE` be distinguished?
6. Why must a PDP timeout be logged differently from a user lacking a role?
7. How do default deny and fail securely relate to security logging?
8. If the PDP returns `PERMIT` yet an MFA obligation is unmet, what is the final enforcement?
9. Can the Gateway replace the resource PEP inside the Documents API? Why or why not?
10. Does a user with `document.download` permission automatically gain access to every document in the same tenant?
11. Which fields belong in an event schema to investigate a cross-tenant DENY?
12. How do actor and executor differ in an asynchronous export job?
13. How do you prevent a client spoofing `X-User-Id` from causing audit misattribution?
14. Why is parsing unverified JWT claims insufficient to identify an actor?
15. Is a tenant ID in the URL sufficient proof of resource ownership?
16. Why should actions be domain permission enums rather than HTTP methods or routes alone?
17. Is a policy version alone enough to reproduce a historical authorization decision? What else is missing?
18. How should an internal reason code differ from a public API response to prevent resource enumeration?
19. Should every request log full role memberships, resource ACLs, and policy predicates? Why or why not?
20. What vulnerability arises if a policy cache key omits principal or tenant?
21. How do cache age and resource/membership versions help investigate revoked access?
22. What is TOCTOU, and does an `ALLOW` log before a resource state change prove the operation was valid?
23. How do Request ID, Trace ID, Decision ID, Event ID, and Command ID differ?
24. Why should client-declared trace IDs never serve as authorization proof or global log deduplication keys?
25. Should one request performing three PDP checks be counted as three business requests?
26. How can a `DENY` event be logged while a side effect still happens due to a code bug?
27. For async jobs, how do enqueue-time and execution-time authorization differ?
28. Should a queue event carrying `isAdmin=true` be trusted?
29. How do you log duplicate attempts without double-counting actual provider side effects?
30. For webhooks, does TLS prove the message came from the provider? What extra checks are needed?
31. How do structured logs improve on free-form strings like `"user A denied document B"`?
32. How do logs, traces, and metrics differ in purpose, data, and retention?
33. Why should user ID, resource ID, or event ID never be used as metric labels?
34. When tracing samples only 1%, what must be preserved so mandatory audits remain complete?
35. Which fields from JWTs, session cookies, or signed URLs must be excluded from authorization logs?
36. Can actor/resource IDs be kept in security audits, and under what access controls?
37. What distinguishes debug logs from protected audit logs with integrity verification?
38. Does a hash chain or WORM store automatically detect a business action that was never logged?
39. What window between a business commit and an audit event does a transactional outbox close?
40. Why does a committed outbox not guarantee an audit event has been independently anchored?
41. When a collector times out or loses an ACK, which identity should event retries reuse?
42. How can you detect a GraphQL resolver or CLI route that bypassed the PEP and emitted no decision events?
43. Which signals distinguish a `DENY` spike from cross-tenant probing vs. a PDP timeout?
44. Why monitor privileged `ALLOW` events instead of only `DENY`s?
45. Is a policy rollout with a rising DENY rate always a bug? What additional data is needed?
46. When an authorization log shows `PERMIT` yet object access logs show no file read, what conclusion makes sense?
47. When a business side effect exists with no matching authorization event, how should you respond and investigate?
48. Which evidence lets the security team verify actor, executor, policy version, and business outcome for an export?
49. When the verifier is down and `integrity_mismatch=0`, why does the dashboard not prove logs are intact?
50. While debugging authorization, how do you preserve privacy and avoid exposing sensitive policy conditions to clients?
51. What negative integration test proves a `DENY` genuinely did not read or share data?
52. Why does testing that `canAccess()` returns false fail to prove a route is protected?
53. When fixing a buggy audit event, why add a correction/annotation instead of overwriting evidence?
54. Which sampling, retention, fail-secure, and provenance policies belong in an ADR on authorization decision logging?

**Key Takeaway:** **Authorization decision logs** must reflect a **decision evaluated and enforced at the exact privilege boundary**, not just an HTTP status or debug line. Record **verified actor/executor, action, scoped resource/tenant, policy version, evaluation, final enforcement, reason code, and correlation**; separate `PERMIT` from `COMMITTED` operations, `DENY` from `INDETERMINATE`, and enqueue-time from execution-time decisions. **Never trust client headers or trace baggage, never log raw credentials or sensitive data**, and never let logging errors fail open. Combine protected audits, bounded-cardinality metrics, tracing, source completeness checks, and runtime negative tests so only authorized actors can truly act—and permission incidents can be investigated with trustworthy evidence.
