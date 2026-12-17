# Handling External Dependency Failures

> **Chapter:** Fail secure  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Scope:** Designing failure handling for external services, APIs, systems, and providers an application depends on so that least privilege, secure defaults, defense in depth, and safe error handling continue to hold. Emphasis is placed on identifying trust boundaries, reducing attack surface, and reviewing architectural options before deployment.

## 1. What is an external dependency and why are its failures dangerous?

An **external dependency** is a component outside a service's direct control that the service calls or receives data from. It may be a service managed by another team, a SaaS API, a centralized identity provider, a key store, a payment system, an email provider, a file-scanning service, or storage infrastructure. "External" here means **outside the ownership, deployment, or trust boundary of the component under review**; it does not necessarily mean outside the internal network or outside the organization.

For example, a document download API may depend on:

- **Identity provider (IdP)** to verify identity claims, login sessions, or verification keys.
- **Policy decision point (PDP)** to decide whether a user has permission for the document.
- **Key management service (KMS)** to authorize usage of decryption keys.
- **Object storage** to read content and metadata.
- **Audit sink** to record mandatory events for investigations.

When a dependency fails, the application faces more than just slowness or silence. An under-controlled design can **turn "unverifiable" into "permitted,"** consume stale data that is no longer valid, release uninspected data, or misrecord transaction outcomes. These situations break security guarantees even when the application is not directly exploited.

**Learning objectives:** After this lesson, learners can:

1. Identify trust boundaries, assets, and security invariants associated with each dependency.
2. Classify timeouts, invalid responses, partial failures, indeterminate outcomes, overload, and provider behavior changes.
3. Choose per-feature failure states, distinguishing `deny`, `error`, `unknown`, `pending`, and `success`.
4. Design timeouts, retries, circuit breakers, bulkheads, caches, queues, and recovery without creating control-bypass paths.
5. Document architectural decisions, availability trade-offs, and pre-deployment verification criteria.

## 2. Start from assets and security invariants

Do not select recovery strategies merely by asking "what status code should the API return when a dependency fails?" First determine **what must never happen**.

| Dependency | Protected asset or action | Invariant to uphold on dependency failure |
|---|---|---|
| Authorization service | Private profiles and documents | Never disclose data without a valid allow decision matching subject, action, resource, and context. |
| IdP / verification key source | Caller identity | Never accept identity from unverifiable tokens or expired/out-of-scope proof. |
| KMS | Encrypted data, keys, and decryption rights | Never use unapproved fallback keys; never store plaintext because keys are unreachable. |
| File-scanning service | Shareable file repository | Files failing to meet inspection criteria must never transition to released status. |
| Payment gateway | Funds and transaction state | Never assert payment completed or grant entitlements while transaction outcome remains unknown. |
| External storage | Documents and metadata | Never return another account's data or treat unauthenticated records as valid. |
| Audit platform | Evidence of sensitive actions | Never declare an operation with mandatory audit requirements complete unless defined persistence conditions hold. |

**Fail secure** does not always mean "halt all features." When a product recommendation service fails, recommendations can be hidden while other business flows continue. When an authorization service fails, convenience cannot justify opening profile access. When an application affects human safety, the target state must also weigh physical hazards and legal rules; never mechanically apply a lock-everything rule.

To define the safe state, write down four questions:

1. **Who** performs the operation and which component holds decision authority?
2. **Which asset** is impacted if the dependency result is wrong, missing, or slow?
3. **Which information serves as proof** allowing the operation to proceed?
4. **Which state** preserves invariants when sufficient proof is absent?

Example for profile access: an "authenticated token" proves only part of identity and does not automatically prove permission to view profile X. If the PDP does not respond, never infer `ALLOW` just because identity is valid.

## 3. Trust boundaries do not vanish when calling a contracted service

Calling a partner API or an internal service does not make its output unconditionally trustworthy. Every time data crosses a network, privilege, or ownership boundary, the system must evaluate:

- **Partner and channel authentication:** is the connection verified via TLS/certificates, appropriate authentication, and proper trust configuration?
- **Identity scope:** do outbound credentials hold least privilege strictly for the intended API, operation, and tenant?
- **Input data validation:** does the response match expected schema, origin, target object, status code, size, freshness, and business constraints?
- **Freshness and anti-replay:** do webhooks, callbacks, or sensitive decisions carry signatures, event IDs, timestamps/nonces, or duplicate-handling protections?
- **Failure boundaries:** are timeouts, DNS errors, TLS handshake errors, `429`, `5xx`, missing-field responses, and business `DENY` outcomes cleanly separated?
- **Fallback paths:** do caches, backup endpoints, alternate regions, or manual procedures preserve the original security policy?

By design, never store a provider's full administrative keys in a service that only reads one data type. If a dependency can return URLs, redirects, or paths for the application to fetch next, constrain permitted destinations so external integrations do not become paths into unauthorized internal systems.

## 4. Classify failures before choosing a handling strategy

Failures that look similar in the UI demand different system behaviors.

| Failure type | Examples | What is known for sure | Design response to consider |
|---|---|---|---|
| **Valid denial outcome** | PDP returns authenticated, context-matched `DENY` | Policy prohibits the action | Deny; do not retry fishing for `ALLOW`. |
| **Timeout, connection loss** | API call exceeds wait budget, TCP reset | Unknown whether remote work already ran | Mark `ERROR/UNKNOWN`; retry safely only with idempotency or reconciliation. |
| **Malformed / incomplete response** | Missing `decision`, missing `resourceId`, wrong data type | No valid proof exists | Reject protected action; log failure reasonably and investigate API contract drift. |
| **Unverifiable result** | Invalid callback signature, mismatched certificate | Source and integrity are unproven | Reject new state; never skip signature checks to recover faster. |
| **Rate limited** | `429 Too Many Requests` | Provider cannot process current load within limits | Apply backoff, honor valid `Retry-After`, cap concurrency, never widen privileges. |
| **Transient dependency error** | `503` or maintenance notice | May recover shortly | Retry within time budget, circuit breaker, pending state. |
| **Invalid request error** | `400`, `401` due to bad credentials or API contract mismatch | Config or input likely needs fixing | Do not retry endlessly; alert and fix root cause; never switch to a less-protected API. |
| **Partially executed result** | Payment gateway accepted charge yet response dropped | True outcome is indeterminate | Record `PENDING/UNKNOWN`, use idempotency key, query status, and reconcile. |
| **Stale data** | Cached permission decision not updated after revocation | Historical result may no longer be valid | Check age, version, and revocation policy; never trust old `allow` by default. |
| **Prolonged degradation / slowness** | Provider p99 spikes sharply | Waiting resources pile up, cascading failure risk | Deadlines, resource caps, bounded queues, dependency isolation. |

**Never equate "dependency unreachable" with "dependency denied."** To users, both may block viewing data; to operations, they differ. A policy-denied request should not be retried like an infrastructure outage. Infrastructure failures should be recorded for remediation while keeping the non-disclosure invariant intact.

## 5. Safe decision path when an external authorization service fails

Suppose a Document API calls an authorization service to check whether a user may read a specific document. The allow path must require everything: valid identity, document within the right tenant, valid permission decision for `document.read`, and non-expired outcome.

```mermaid
flowchart TD
    U["User submits request"] --> A["Authenticate caller"]
    A -->|Invalid / unverified| X["Do not return document"]
    A -->|Valid| B["Load metadata for exact object and tenant"]
    B -->|Missing / error| X
    B -->|Complete| C["Call PDP with deadline and explicit context"]
    C -->|Valid ALLOW| D["Check freshness conditions and data access rights"]
    D -->|Conditions met| E["Return permitted document"]
    D -->|Not met| X
    C -->|DENY| F["Deny access"]
    C -->|UNKNOWN / error / timeout| G["Do not return document; emit appropriate error signal"]
```

An architectural description in pseudocode:

```text
function getDocument(subject, documentId, tenantId):
    identity = validateAuthentication(subject)
    if identity is not VALID:
        return REJECT_WITHOUT_DATA

    resource = getTrustedMetadata(documentId, tenantId)
    if resource is not VERIFIED:
        return REJECT_WITHOUT_DATA

    decision = policyService.evaluate(
        subject=identity.id,
        action="document.read",
        resource=resource.id,
        tenant=tenantId,
        deadline=authorizationDeadline
    )

    if decision is not VALID_ALLOW_FOR_THIS_CONTEXT:
        observeDecisionOrDependencyError(decision)
        return REJECT_WITHOUT_DATA

    return readDocumentWithRequiredGuards(resource, identity)
```

`DENY`, `UNKNOWN`, and `ERROR` all withhold content; however, the API can return distinct status codes per protocol while avoiding revealing document existence or permission details to unauthorized callers. Retain traces distinguishing system failures from policy denials.

**Defense in depth:** Never assume gateway authentication alone allows every downstream component to read data. The Document API must enforce object-level permissions and the data store must restrict privileges per service identity. If resources or permissions can change between check and read (TOCTOU), enforce operation-bound checks, versioning, or suitable consistency mechanisms.

### 5.1. Can requests be served from cache when the PDP fails?

There is no universal answer for every system. Caching is treated solely as part of a **pre-designed policy**, with explicit conditions:

- Cache keys bind the exact subject, resource, action, tenant, and every attribute influencing the decision.
- Bounded TTL, policy versioning, invalidation on permission changes, and acceptable revocation-delay limits.
- Sensitive-operation classification: privilege changes, highly sensitive data access, or admin tasks may mandate checking the authoritative source.
- Never reuse an expired or provenance-unknown `ALLOW` result simply because a dependency is failing.
- Account for changes to identity, permission groups, document state, time, access context, and cross-user cache sharing risks.

For validly signed self-contained tokens, a service **may** verify signatures and relevant claims using trusted, still-valid public keys even while the IdP is temporarily unreachable. Still, this **does not automatically solve session/token revocation**, object-level permissions, or policy updates. Accept this model only after analyzing token lifetimes, key lifecycles, revocation capabilities, and risk levels.

## 6. Designing deadlines, retries, circuit breakers, and bulkheads

Fault-tolerance mechanisms protect availability, yet must **keep security control paths intact**. They solve distinct problems:

| Mechanism | Purpose | Condition to remain fail secure |
|---|---|---|
| **Timeout / deadline** | Prevent indefinite request waits | Expiration yields error/indeterminate; never substitute a default allow result. |
| **Bounded retry** | Recover transient failures | Enforce total budget, backoff/jitter; never blindly retry writes when outcome is unknown. |
| **Circuit breaker** | Stop calling persistently failing dependencies | Open circuit must follow safe failure path; never skip PDP or scanning steps. |
| **Bulkhead** | Partition resource pools so one failing dependency does not exhaust the system | Cap connections, threads, queues, memory, and privileges per task group. |
| **Backpressure** | Refuse intake beyond processing capacity | Return clear busy/pending status; never "promote" uninspected data to drain queues. |
| **Fallback** | Sustain partial functionality via an approved option | Must prove fallback preserves invariants, permissions, and data bounds. |
| **Queue + worker** | Decouple long-running work from sync request paths | Unprocessed tasks stay `PENDING`; full or failing queues never report completion. |

### 6.1. End-to-end time budgets

Suppose an API has an **800 ms** time budget (illustrative figure). If calling the PDP takes 600 ms, object storage takes 400 ms, and each step retries independently, requests easily exceed 800 ms and accumulate open connections. Design must allocate deadlines across the full flow, ensure retries respect remaining budget, and cancel unnecessary work once expired.

For state-changing operations, **a timeout does not mean the remote operation did not run**. Canceling a client wait does not guarantee the provider canceled its execution. Therefore:

- Data reads may retry when safe and side-effect-free.
- Data writes require **idempotency keys**, version conditions, status lookups, or reconciliation before resending.
- Never retry `429` or `5xx` across multiple independent layers; a *retry storm* can escalate an outage.

### 6.2. Circuit breaker does not mean skipping checks

```text
if authorizationCircuit is OPEN:
    return ACCESS_NOT_GRANTED

if malwareScannerCircuit is OPEN:
    keepFileInQuarantine()
    return PROCESSING_DEFERRED

if publicRecommendationsCircuit is OPEN:
    return PAGE_WITHOUT_RECOMMENDATIONS
```

All three scenarios involve external failures, yet react differently because assets and invariants differ. Emit alerts, define half-open probing policies, and maintain clear observability rather than leaving circuits silently open for long stretches.

## 7. Multi-step example: placing an order via an external payment gateway

This illustrates a dependency with **side effects**. A user chooses to pay for an order. The app calls the payment gateway, which may accept the payment while the response is lost. If the app sees a timeout, assumes failure, and fires a new charge without a deduplication key, the customer can be charged twice. Conversely, if it immediately marks the order `PAID`, the user might receive goods or entitlements without payment proof.

### 7.1. Recommended state model

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAYMENT_PENDING: Record payment intent
    PAYMENT_PENDING --> PAYMENT_PENDING: Timeout / indeterminate status
    PAYMENT_PENDING --> PAID: Payment verified succeeded
    PAYMENT_PENDING --> FAILED: Payment verified failed
    PAYMENT_PENDING --> RECONCILIATION: Retry budget exhausted
    RECONCILIATION --> PAID: Reconciliation confirms payment
    RECONCILIATION --> FAILED: Reconciliation confirms failure
    PAID --> [*]: Fulfill entitlements per workflow
    FAILED --> [*]: Report failure, follow-up handling
```

**Invariant:** grant entitlements only when the transaction is verified paid for the exact user, order, amount, and currency. Every payment intent requires a stable reference ID; retries must reuse the same idempotency key per payment gateway contract. Callbacks/webhooks must verify origin, payload, target object, and duplicates; never set `PAID` merely upon receiving a request carrying `status=success`.

### 7.2. Handling late or out-of-order callbacks

Outcomes may arrive via sync responses, webhooks, and reconciliation sweeps. They can arrive duplicated or out of order. Design must:

1. Persist transaction state and version in an authoritative store.
2. Permit only **valid state transitions**, checking transaction IDs and target objects.
3. Authenticate callbacks and never trust client-modifiable fields.
4. Use idempotency so duplicate outcomes never trigger extra entitlement grants or charges.
5. Route conflicting outcomes to reconciliation or manual review rather than picking the convenient outcome to finish fast.

Never promise **exactly-once** delivery solely by using a message queue. Architectures must typically tolerate at-least-once delivery through idempotency, conditional updates, and controlled reconciliation.

## 8. Example: file-scanning service and KMS failures

### 8.1. File-scanning service unresponsive

An upload application sends file contents to a third-party scanning service. New files sit in quarantine. If the service returns a valid "passes policy" result, the worker can propose release. On timeout, `429`, disconnect, or unverifiable response, file status remains **pending/quarantined**.

A safe flow:

```text
UPLOAD_RECEIVED
  -> QUARANTINED
  -> SCANNING
  -> APPROVED      (only when passing policy + commit succeeds)
  -> REJECTED      (when failing policy)
  -> PENDING_RETRY (when dependency fails or result is indeterminate)
```

Read permissions on pending storage and release permissions must stay properly separated. Download paths must never rely solely on whether an object exists in a bucket. If scanning fails, **never auto-mark "clean"** and never generate public download links to "clear the queue." The system needs retry caps, pending-file quotas, and stuck-task alerts.

### 8.2. KMS unavailable

A service storing encrypted records depends on KMS to decrypt data keys. When KMS fails, normal behavior is **failing to decrypt records**, logging controlled errors, and restoring the service. Never fall back to a "dev key," temporarily disable encryption, or store plaintext to keep serving.

In some architectures, key material is cached within approved time, memory, and privilege bounds. That requires defining lifetimes, rotation/revocation procedures, memory protections, and permitted operation types. Key caching is **a distinct security decision**, never an automatic exception whenever KMS stops responding.

## 9. Reducing risks from the integration path itself

Incidents can stem from infrastructure outages, API contract changes, or malicious responses. Therefore, beyond keeping safe states when a dependency fails, design should curb the privileges and attack surface of outbound integrations:

- **Per-integration least privilege:** use scoped credentials and never reuse admin secrets across services.
- **Restrict call destinations and targets:** configure allowed endpoints; validate redirects, DNS, and externally returned URLs to avoid calling sensitive internal zones.
- **Minimize outbound data:** send only fields needed for the business step; never send full profiles merely for a simple decision.
- **Bound responses and parsing cost:** limit size, read timeout, redirect count, format, and element count; prevent parser or memory exhaustion.
- **Protect callbacks:** verify signatures per contract, guard against replay and duplicates; never expose state-updating webhooks without verification.
- **Track API contract versions:** schema or behavior changes must produce observable errors, never silently skip mandatory fields or default to `allow`.
- **Controlled fallback paths:** backup endpoints must be authenticated, monitored, and tested; never downgrade to unencrypted HTTP or disable certificate validation.

These measures combine **least privilege**, **secure defaults**, and **defense in depth**. A compromised dependency still should lack direct access to all data or the ability to alter core security policies.

## 10. Error observability, operations, and recovery

Fail secure goes beyond returning the right error once. If a dependency stays down undetected while queues pile up, workers retry infinitely, and users stay locked out, operational risk grows. Build observability directly into the architecture:

| Signal | Purpose | Security notes |
|---|---|---|
| Counts of timeouts, `429`, `5xx`, result verification errors | Distinguish overload, contract mismatch, and connectivity errors | Avoid logging tokens, passwords, signatures, keys, or sensitive data. |
| Per-dependency p95/p99 latency | Spot slowdowns before cascading system-wide | Measure under representative and peak loads. |
| Circuit breaker state, retry counts, queue wait times | Track overload and retry-storm risk | Bound log/metric cardinality; never log arbitrary sensitive IDs. |
| Queue depth, age of `PENDING` tasks | Detect stuck transactions or files | Ensure no release or false completion happens while pending. |
| Denials due to `UNKNOWN/ERROR` | Detect unavailable controls | Separate infrastructure error stats from true `DENY` decisions. |
| Reconciliation success rate, conflicting transactions | Control workflows with side effects | Reconciliation paths need appropriate authorization and auditing. |
| Cache age, permission revocation lag | Detect stale allow decisions | Good metrics do not replace correctness tests. |

**Recovery requires verification checkpoints:** When a dependency comes back online, pending tasks must be processed against current validity conditions; never auto-publish all backlogged files or auto-mark all payments succeeded. Recovery commands require least privilege, audit trails, and duplicate-execution guards.

### Pre-deployment failure testing

Uncover design gaps through controlled simulations:

1. Force PDP timeout or incomplete response: does the Document API withhold private data?
2. Change permissions while cache holds `ALLOW`: does revocation take effect within commitments?
3. Make KMS unresponsive: does data remain encrypted without falling back to arbitrary keys?
4. Drop connection after the payment gateway accepts a command: do retries cause duplicate charges or duplicate entitlements?
5. Send duplicate valid webhooks, bad-signature webhooks, and stale late webhooks: is state guarded properly?
6. Fail the file scanner continuously while filling the queue: is any path able to download unapproved files?
7. Inject high dependency latency alongside traffic spikes: do timeouts/retries/circuit breakers/bulkheads contain cascading failure?
8. Misconfigure backup endpoint, invalid cert, or altered response schema: does the service reject untrustworthy results?

Tests must verify **end-to-end system behavior**, not merely check that the API returns an error code. For example, seeing `503` is insufficient if a file was already published in external storage or a transaction already succeeded in another component.

## 11. Architecture Decision Record template: fail secure for dependencies

A concise ADR aligns development, security, and operations teams:

| Field | Illustrative content |
|---|---|
| **Context** | Document API requires an external PDP; errors or timeouts can occur under high load. |
| **Assets and boundaries** | Private documents and per-tenant user permissions; app sends permission context to PDP. |
| **Invariant** | Never return documents without a valid `ALLOW` for the exact subject, object, action, and tenant. |
| **Option A** | On PDP failure, use any cached `ALLOW` indefinitely. |
| **Option B** | Bounded timeouts, deny access when unverified; improve PDP availability and optimize call volume. |
| **Decision** | Choose B for sensitive content; caching permitted only under a separate approved bounded policy. |
| **Trade-off** | Authorized users may temporarily lose document access during PDP outages; requires SLOs, redundancy, and alerts. |
| **Operational controls** | Deadlines, circuit breakers, bounded pools, appropriate retries, `UNKNOWN/ERROR` error tracking, alerts. |
| **Required evidence** | Tests for timeouts, incomplete responses, cross-tenant access, permission revocation, cache failures, overload, and backup paths. |
| **Residual risk** | Prolonged PDP dependencies can degrade availability; a tested recovery runbook is mandatory. |

Every major decision must name an accountable owner, change triggers, and review conditions when business needs, scale, or vendors change. A mandate to "raise uptime" does not implicitly authorize relaxing security invariants.

## 12. Applied exercise

**Scenario:** An e-commerce platform uses three external services:

- Service A verifies access permissions for customer reports.
- Service B confirms order payment status.
- Service C generates public product recommendations.

During a traffic spike, A times out, B returns `202 Accepted` while result webhooks lag by 10 minutes, and C is unreachable. The product team wants the UI to stay running normally.

Design the application's behavior:

1. Should customer reports be returned when A times out? Which cached results could be used, under what conditions?
2. What state should the order stay in when B accepted the request yet completion proof has not arrived?
3. Can product recommendations be hidden temporarily? Which conditions must hold if recommendations were personalized using private data?
4. At minimum, how should retries, timeouts, queues, and stuck-task detection be bounded?
5. When services recover, how do you avoid duplicate processing and prevent granting access based on expired info?

**Answer guidance:**

- **A:** Never serve reports without proving current permission. Caching applies only when policy explicitly defines scope, lifetime, and appropriate revocation; unbounded old `ALLOW` entries are invalid proof.
- **B:** Hold in `PAYMENT_PENDING` or `UNKNOWN`; never auto-mark `PAID`. Reconcile via stable transaction IDs, verify webhooks, and deduplicate safely.
- **C:** For truly public recommendations touching no sensitive data, they may be omitted so core features proceed. If recommendations are personalized using private data, the fallback must also enforce authorization and data controls.
- **Operations:** Use timeouts/deadlines, budgeted retries, backoff, queue limits, and alerts; recover from authoritative state rather than batch-opening access or marking tasks succeeded.

## 13. Pre-approval design checklist

- [ ] Listed dependencies, owners, integration interfaces, exchanged data, and **trust boundaries**?
- [ ] Each dependency clearly states its assets, actions, and security invariants to preserve?
- [ ] Distinguished `DENY`, `UNKNOWN`, `ERROR`, timeouts, schema errors, `429`, and business success outcomes?
- [ ] Zero paths turn authentication, authorization, decryption, or file-scan failures into granted access?
- [ ] Dependency evidence is verified for provenance, integrity, context, freshness, and validity?
- [ ] Caches and fallbacks are bounded by scope, lifetime, invalidation, and permission revocation rules?
- [ ] Timeouts, retries, circuit breakers, bulkheads, and backpressure all carry explicit budgets/limits?
- [ ] Operations with side effects include idempotency, `PENDING/UNKNOWN` states, and reconciliation workflows?
- [ ] Credential privileges, network egress, callbacks, and backup paths are restricted strictly to need?
- [ ] Queues, logs, alerts, and status pages provide sufficient incident detail without exposing secrets?
- [ ] Planned test scenarios for partial failures, unstable networks, duplicate callbacks, stale data, and dependency recovery?
- [ ] Documented security–availability–performance trade-offs with an accountable owner and review criteria?

**Key takeaway:** External dependencies can be slow, unresponsive, return malformed data, execute work whose response is lost, or be abused. Fail secure designs must specify **which proof lets execution continue**, **which state keeps data and permissions safe when proof is missing**, and **how to recover without corrupting state**. Fault-tolerance mechanisms sustain availability, yet must never quietly erase trust boundaries, least privilege, or security verification requirements.
