# Fallback Design When Dependencies Fail: Maintaining Service Without Breaking Trust Boundaries

## 1. Why Can a Fallback Mechanism Become a Vulnerability?

An e-commerce system uses an authentication service to verify users, a policy service to determine access permissions, and a payment gateway to record transactions. When a dependent service stops responding, developers may feel tempted to "skip the check" so the website keeps running. For instance, if the policy engine times out, the API defaults to permitting access; if the payment gateway returns an error, the app marks orders as paid so buyers aren't interrupted.

Those choices boost short-term HTTP success rates yet can **bypass access controls, ship unpaid goods, or corrupt business state**. A system that keeps returning responses while violating security preconditions cannot be considered successfully recovered.

**Secure fallback design when dependencies fail** means defining upfront how the system operates when a dependency fails to meet its contract for availability, correctness, integrity, or trustworthiness. Fallbacks must be governed by policy, with clear activation triggers, bounded scope, observability, recovery paths, and exit criteria.

This topic belongs to the **Dependency trust** chapter of the **Secure Design Principles** module. It directly applies:

- **Least privilege:** fallback paths must never hold broader privileges than primary paths.
- **Secure by default:** when sensitive conditions cannot be evaluated, the default state protects assets.
- **Defense in depth:** a failure in one dependency must not disable independent protective layers.
- **Fail secure:** error handling preserves data, permissions, and valid business state.
- **Trust boundaries:** outputs from caches, replicas, third parties, and manual overrides still require verification.
- **Attack-surface reduction:** fallbacks are time-bounded and retired once no longer needed.

### Learning Outcomes

After this lesson, learners can:

1. Construct a dependency graph identifying trust sources, single points of failure, and degradation impacts.
2. Distinguish **fail closed**, **fail open**, **graceful degradation**, **read-only mode**, **queue-and-reconcile**, and **failover**.
3. Choose appropriate fallbacks for authentication, authorization, KMS, payments, data stores, and non-critical features.
4. Design timeouts, retries, circuit breakers, bulkheads, and resource bounds without creating control bypasses.
5. Define fallback contracts, run fault tests, and gather evidence proving security invariants remain intact.

## 2. Identifying Dependencies and What Makes Them "Fail"

A **dependency** is any service, infrastructure component, library, dataset, or decision from another component required to complete an action. Dependencies may live in the same Kubernetes cluster, the same cloud account, internal networks, or external vendors.

Common categories:

| Dependency Type | Example | What the System Relies On |
| --- | --- | --- |
| Identity | IdP, OAuth/OIDC provider, session service | Authenticated identity and session state |
| Authorization | Policy engine, IAM service, entitlement store | Permissions on specific resources |
| Cryptography | KMS/HSM, secret manager, PKI, CA | Keys and authenticity of trust material |
| Data | Primary DB, read replica, cache, search index | Data integrity and freshness |
| Business | Payment gateway, inventory, shipping | Trustworthy transaction state |
| Operational | DNS, service discovery, config/feature flags | Endpoints or configuration policies |
| Security operations | Fraud engine, risk scoring, abuse detection | Signals for security decisions |
| Observability | Logging, metrics, tracing, alerting | Failure detection and investigation |

A dependency **fails its contract** whenever one of the following occurs:

1. **Unreachable:** network partition, DNS failure, dead endpoint, vendor rate limits.
2. **Too slow:** response arrives past the request deadline.
3. **Explicit error:** HTTP 5xx, timeout, or confirmed protocol error.
4. **Incomplete or malformed data:** missing fields or schema validation failure.
5. **Syntactically valid yet untrusted data:** bad signature, overly stale version, revoked permissions, checksum mismatch.
6. **Contradictory results:** primary and replica disagree; two regions hold conflicting state.
7. **Suspected compromise:** system takeover, bad certificate, out-of-band config changes.

**A live dependency is not automatically a trustworthy dependency.** A successful ping or HTTP 200 proves neither correct authorization nor sufficient data freshness.

## 3. Distinguishing Availability from Security Invariants

A fallback design involves at least four independent properties:

| Property | Question to Answer |
| --- | --- |
| Availability | Which tasks can users still complete when the dependency fails? |
| Confidentiality | Could data or secrets leak through the alternate path? |
| Integrity | Do states, monetary amounts, permissions, and data relations stay valid? |
| Authorization | Does current evidence authorize the subject to perform the action? |

For example, a system can continue **displaying a public product catalog** when a search index is down by serving an approved snapshot. However, when permissions on personal records cannot be evaluated, the exact same "serve latest cached data" pattern can expose records whose access was just revoked.

### Non-Negotiable Invariants

- Never grant sensitive access unless required conditions are proven.
- Never skip identity verification or TLS certificate checks merely for uptime.
- Never mark financial transactions as successful without authoritative confirmation.
- Never return another tenant's data when switching data sources.
- Never decrypt with weaker fallback keys or export secrets from less trusted stores because KMS is down.
- Never let stale replicas overwrite newer data or resurrect deleted records.
- Never mask pending, degraded, or partial states behind "success" responses.

**Trust boundaries are defined by verification and policy**, not by two services sitting on the same internal network.

## 4. Dependency Maps and Common Failure Modes

Before selecting fallbacks, map the **dependency graph** from user requests to outcome-producing components, explicitly including security dependencies.

~~~mermaid
flowchart TD
    User["User"] --> API["API Gateway / Service"]
    API --> Auth["IdP / Token verification"]
    API --> Policy["Policy engine"]
    API --> DB["Primary database"]
    API --> Pay["Payment provider"]
    Policy --> Ent["Entitlement store"]
    DB --> Replica["Read replica"]
    API --> Cache["Cache / snapshot"]
    API --> Event["Outbox / queue"]
    API --> Audit["Audit pipeline"]
    Auth --> Trust["JWKS / Trust anchors"]
    Pay --> Recon["Reconciliation worker"]
~~~

Annotate each edge with: data types, caller privileges, timeouts, error budgets, backup sources, policies, and owners.

### Do Not Confuse Multiple Replicas with Independence

Two clusters in separate regions sharing **the same credentials, control plane, or delete permissions** can fail from a single cause. A cache fed directly from a corrupted primary can replicate bad data. Two payment gateways tied to one merchant account can be frozen together for policy reasons.

Critical questions:

1. Does the fallback depend on the failing service itself to boot or authenticate?
2. Which single credential could disable or alter both primary and fallback?
3. If the primary is compromised, can data replicated to the fallback still be trusted?
4. Does failing over preserve keys, tenant policies, logging, and data residency obligations?
5. Are there circular dependencies forcing recovery to call an unavailable component?

Reduce common-mode failures via independent privilege domains, controlled replication, integrity checks, and drills simulating full control-plane loss.

## 5. Fallback Patterns and Their Limits

| Pattern | Mechanism | Appropriate When | Avoid When |
| --- | --- | --- | --- |
| **Fail closed** | Reject or pause action when evidence is missing | Authorization, privilege grants, sensitive decryption | Unnecessary for public content; causes needless outages |
| **Graceful degradation** | Disable non-essential features, keep core paths | Recommendations, rankings, auxiliary images | The disabled flow is itself a mandatory control |
| **Read-only mode** | Allow permitted reads, halt mutations | Status pages, certain dashboards | Read permissions or freshness cannot be verified |
| **Cached/signed snapshot** | Serve verified data with max age limit | Public catalogs, versioned configs | High-risk decisions needing real-time revocation state |
| **Replica failover** | Switch to replica sharing trust contract | Primary DB/KMS with supported DR | Replica lacks data, policies, keys, or lags behind |
| **Queue and reconcile** | Persist intent durably, process upon recovery | Emails, webhooks, async pending transactions | Caller needs immediate confirmed real outcomes |
| **Alternate provider** | Route to pre-vetted backup vendor | Notification services, vetted payment routes | Switching breaks compliance, semantics, or identity |
| **Manual break-glass** | Emergency path with approvals, temporary rights, audits | Selected admin/incident recovery tasks | Used as a routine default bypass for requests |

No single pattern fits everywhere. Decisions hinge on **what actions are permitted under uncertainty**. Fallbacks should narrow capabilities appropriately rather than returning fake results to make an API look healthy.

## 6. Fail Closed, Fail Open, and Degraded Mode

### 6.1. Fail Closed for Security Controls

**Fail closed** means refraining from executing a protected action when safe preconditions cannot be confirmed. For instance, if the policy engine times out, the backend reports that the request cannot be completed rather than inferring `allow`.

Pair fail-closed behavior with helpful errors and recovery paths: request IDs, clear statuses, bounded retries, escalation, or safe low-risk alternatives. "Denying forever with nobody noticing" is poor operations.

### 6.2. Why Fail Open Can Be Dangerous

**Fail open** allows an action despite failed verification—for example, defaulting to granting repository access when the policy service is unreachable. Attackers can deliberately induce dependency failures to trigger the weaker path.

For low-sensitivity systems, organizations may accept default access to keep public content available, yet that must be **pre-defined, tested, and approved behavior**. Never use fail open as a substitute for authorization or critical transaction confirmation.

### 6.3. Degraded Mode Is an Explicit Contract

When a recommendation service fails, an e-commerce site still shows product catalogs and basic search. When a fraud service fails, high-risk orders enter pending review rather than shutting down browsing entirely.

**Every degraded mode must specify:**

- Which features stay active and which pause.
- Which alternate data sources are trusted and for what maximum age.
- Who can enable the mode—automatic or approval-gated.
- Which permissions/caps apply and what users see.
- Exit conditions, retries, and reconciliation when the dependency recovers.

### Priority Matrix by Operation Type

| Operation | When Dependency Fails | Policy Guidance |
| --- | --- | --- |
| Read public content | Search/recommendations down | Serve verified public snapshot with staleness cap |
| View personal records | Policy or tenant context unverifiable | Deny cleanly |
| Grant admin rights | IAM/approval service times out | Deny; use formal break-glass runbook if valid |
| Place order | Notification service errors | Commit independent business state; enqueue email |
| Confirm payment | Payment API times out | Mark pending/unknown; reconcile before fulfillment |
| Decrypt via KMS | KMS unavailable | Fail over to valid replica or pause decryption tasks |
| Export sensitive data | DLP/classification service errors | Halt exports until policy checks succeed |

## 7. Separating Error States from Business Outcomes

A dangerous mistake is defaulting dependency outcomes to booleans `false`/`true`. Distinguish three distinct result states:

1. **Valid permit/deny:** authoritative system evaluated and responded.
2. **Unknown/unavailable:** no decision reached due to timeout, connection error, or missing info.
3. **Invalid/untrusted:** response failed origin, signature, schema, or freshness checks.

For sensitive decisions, **unknown and invalid must never be interpreted as permit**.

~~~typescript
type PolicyDecision =
  | { kind: "permit"; decisionId: string; validUntil: number }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; dependency: string; retryable: boolean }
  | { kind: "invalid"; reasonCode: string };

function canPerformSensitiveAction(decision: PolicyDecision): boolean {
  return decision.kind === "permit" && decision.validUntil > Date.now();
}
~~~

This illustrative snippet separates outcome kinds; real implementations must verify actor, action, resource, tenant, policy version, context, signature, and decision origin. A valid `decisionId` issued for another request or tenant **cannot be reused**.

## 8. Fallback Contracts: Clear Agreements Before Outages Strike

Every critical dependency requires a **fallback contract** reviewed alongside its API contract. It defines acceptable degraded states and hard limits.

| Contract Attribute | Example |
| --- | --- |
| Dependency | Catalog service / policy engine / KMS |
| Criticality | Critical, required-for-write, optional-for-display |
| Failure signals | Timeout, 5xx, bad signature, stale data, high latency |
| Primary behavior | Call dependency and validate response |
| Permitted fallback | Cache/replica/queue/read-only/deny per operation type |
| Trust source | Cert, key, policy version, tenant binding, checksum |
| Data freshness bound | Maximum staleness permitted per operation |
| Maximum exposure | Tenant, permission, request count, rate, duration bounds |
| Retry and deadline | Timeout budget, backoff, max attempts |
| Recovery | Probes, reconciliation, backlog drain, rollback |
| Owner and audit | Owning team, tickets, metrics, exception approvers |

Hypothetical contract for a catalog service:

~~~yaml
dependency: product-catalog
criticality: display_only
primary:
  timeout_ms: 350
  retry_attempts: 1
fallback:
  mode: signed_cached_snapshot
  max_age_seconds: 120
  allowed_classification: public
  allow_mutation: false
  on_invalid_snapshot: unavailable
security:
  require_tenant_scope: true
  do_not_cache_private_prices: true
  validate_signature_and_version: true
observability:
  alert_on_fallback_rate: true
  audit_configuration_change: true
~~~

Values like `350 ms` and `120 seconds` are illustrative—not universal SLOs—and must be evaluated against real system behavior. If pricing varies by tenant, never share a single public cache merely because the service is named "catalog."

## 9. Failure Signals: Check Trustworthiness, Not Just Network Reachability

Fallbacks help only when triggered by observable signals that **cannot be arbitrarily manipulated by untrusted inputs**.

### Signal Categories

- **Liveness:** does the service answer?
- **Readiness:** is the service healthy enough to handle this request type?
- **Correctness:** do outputs pass schema, signature, invariant, and authorization checks?
- **Freshness:** are data or decisions within allowed staleness windows?
- **Provenance:** did the output arrive from the right trusted principal, environment, tenant, or provider?
- **Consistency:** do primary, replica, and source of truth agree?

Health checks returning OK are insufficient. Use controlled synthetic transactions or canaries exercising critical paths without embedding real secrets or unnecessary sensitive data.

**Avoid blind triggers:** a `403` because a user lacks permission is not a "policy service dead" signal triggering permissive fallbacks. An invalid signature error is likewise never grounds to retry over unauthenticated HTTP.

## 10. Timeouts, Deadlines, and Retry Budgets

Services often chain calls across multiple dependencies. If every call waits five seconds and retries three times, requests hang for tens of seconds, exhausting resources and amplifying outages.

### Deadline Propagation

Set an end-to-end request deadline, budget slices for each dependency, and abort once time runs out. A downstream call should never carry a timeout exceeding remaining parent deadline.

Illustrative budget:

~~~text
Request deadline: 1200 ms
  Identity validation (local): 40 ms
  Authorization lookup: max 250 ms
  Business data: max 450 ms
  Serialization/response reserve: 100 ms
  Buffer: remainder for system variance
~~~

Figures illustrate allocation mechanics only, not any specific system.

### Bounded Retries

1. Retry only recoverable errors; never retry permission denied or bad-signature data as transient network faults.
2. Use exponential backoff with jitter, max attempt caps, and total deadline enforcement.
3. For POST/writes, require **idempotency keys** and verify whether the operation already committed.
4. Enforce system-wide retry budgets to avoid **retry storms** during degradation.
5. Respect downstream rate limits and overload signals.
6. When deadlines expire, report accurate status—never turn `unknown` into `success`.

If a timeout occurs after downstream commits yet before the response reaches the caller, naive retries duplicate transactions. Designs must resolve status via idempotency keys or reconciliation.

## 11. Circuit Breakers, Bulkheads, and Load Shedding

These mechanisms contain cascading failures, each serving a distinct role:

| Mechanism | Effect | Common Pitfall |
| --- | --- | --- |
| **Circuit breaker** | Stops calling persistently failing downstreams while permitting limited probes | Opening circuit and bypassing authorization |
| **Bulkhead** | Isolates thread/connection/resource pools per feature or dependency | One shared pool still starves the entire system |
| **Load shedding** | Drops excess work by priority under overload | Unfair drops or losing unpersisted critical work |
| **Rate limiting** | Caps request rates to protect infrastructure | Using rate limits as authentication/authorization |
| **Queue buffering** | Absorbs spikes for async execution | Unbounded queues, reordering, or fake success |

### Circuit Breaker State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Errors exceed threshold
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probes succeed
    HalfOpen --> Open: Probe fails
~~~

While **Open**, execute the defined fallback; for an authz service lacking valid decisions, return deny/unavailable—never auto-permit. In **HalfOpen**, send only small probe volumes to avoid re-crashing a recovering downstream.

**Prevent infinite fallback cascades:** service A fails → B falls back to C → C calls A, creating a loop that exhausts all infrastructure. Dependency graphs must have acyclic, bounded recovery paths.

## 12. Using Caches or Snapshots: Freshness Is a Security Property

Caching helps survive data-read failures, yet cached entries may represent revoked permissions, altered data, or privacy deletions.

### Preconditions for Cache Fallbacks

1. Classify data clearly: public, tenant-specific, user-specific, security-critical.
2. Cache keys must include required **isolation context** (tenant, resource, policy version) to block cache poisoning and cross-tenant leaks.
3. Entries must originate from trusted sources with appropriate integrity/provenance checks.
4. Data age must be measured via trustworthy clocks/metadata and stay within the task's max staleness.
5. Account for invalidation on permission revocation, deletion, or policy updates.
6. When freshness cannot be proven, degrade further or deny.
7. Never treat a cache hit as authorization proof if it lacks current actor/action/resource binding.

### Stale-While-Revalidate vs. Stale-Forever

Public catalog thumbnails can safely serve slightly stale copies before refreshing. For "can this user delete customer records," even minutes of staleness can violate security if access was just revoked.

Some architectures allow short-TTL versioned **signed policy snapshots** for offline checks. This is safe only when pre-designed with clear revocation semantics and tight scoping. Signatures prove origin at issuance time—**never that the policy remains currently valid**.

### Prevent Resurrecting Deleted Data

If primary holds tombstones following deletions, fallbacks must not read stale snapshots and re-expose deleted records. Use protected reconciliation or deletion journals, verify generations/epochs, and serve reads only after active deletions apply. Tombstones themselves need appropriate data minimization and retention.

## 13. Authentication Fallbacks: IdP Outage Does Not Mean "No Login Required"

An Identity Provider may stop issuing logins or token refreshes while requests carrying already-issued tokens still arrive. Distinguish **verifying existing tokens** from **minting new sessions/permissions**.

### Acceptable Model in Certain Architectures

For already-issued JWTs, backends may continue validating **locally** using controlled cached public keys/JWKS, provided every condition holds:

- Signature verifies solely under explicitly configured algorithms—never trust `alg` headers blindly.
- Issuer, audience, purpose, and required tenant/resource bindings match.
- `exp`, `nbf`, and `iat` checks pass with tight clock-skew bounds.
- Key ID / verification key comes from trusted sources within rotation policy lifetimes.
- Revocation model: sessions requiring online introspection or immediate revocation **cannot default to offline cache verification**.
- Backend still enforces independent authorization; valid tokens never grant access to arbitrary resources.

When an IdP goes down, **new logins, token refreshes, MFA changes, and account recoveries** generally pause or use tested DR paths. Never issue "guest" sessions with user privileges or disable TLS certificate verification.

### Caution with JWKS Caches

If a signing key is revoked due to compromise, stale JWKS caches keep accepting forged tokens. Define TTLs, key-rotation handling, and emergency revocation policies. Systems needing instant revocation cannot rely indefinitely on offline signature validation.

**Authentication errors** and **authentication-system outages** require distinct handling; never let bad-signature tokens trigger weaker fallback paths.

## 14. Fallbacks for Authorization and Policy Engines

Authorization directly governs **access security**. When policy engines cannot respond, fallback paths demand extreme caution.

### Core Contract

~~~text
Trusted inputs:
  actor, action, resource, tenant, environment,
  policy version, authentication assurance

Results:
  PERMIT (conditional)
  DENY
  UNAVAILABLE
  INVALID

Rule:
  DENY / UNAVAILABLE / INVALID => do not execute sensitive actions
~~~

Pre-distributed policy bundles or independent policy-engine replicas may be used, still requiring:

- Policy integrity and version tracking.
- Tight age caps on cached decisions, especially for admin/export actions.
- Handling permission revocations and resource state changes.
- Exact binding to actor, action, resource, and tenant.
- Full auditing even during fallback operation.

**Reject logic like:** "If Policy API errors, permit because the user is authenticated," or "fall back to JWT roles alone, skipping resource checks." Divergent rules create attack surfaces exploitable by inducing dependency failures.

### Task Classification During Authorization Degradation

| Task | Serve During Policy Outage? | Conditions |
| --- | --- | --- |
| Read public pages | Yes | Genuinely public data needing no personal permissions |
| Read verified display entitlements | Depends | Scoped snapshot, tight TTL, matching semantics and revocation |
| Read PII records | Usually pause | Needs current permission and tenant decision |
| Export sensitive data | Pause | Never infer rights from under-trusted caches |
| Grant/transfer admin roles | Pause or dedicated break-glass | Approvals, MFA, JIT, audited |
| Modify policies | Pause | Needs trusted source of truth and approvals |

## 15. KMS, Secret Managers, and PKI: Never "Rescue" Availability by Exposing Secrets

When KMS/HSM goes down, teams may feel tempted to stash long-lived decryption keys in env vars or fallback configs to keep apps running. This drastically alters trust boundaries and can convert an availability outage into wide-scale secret leakage.

### Options to Consider

- Rely on **vendor- and policy-supported KMS/HSM replication/DR**, drilled prior to incidents.
- Decouple operations needing decryption from those that don't; degrade auxiliary features cleanly.
- Cache short-lived data keys **only when** product, policy, memory handling, TTL, scope, and revocation permit—never export root keys to config files.
- For secret managers, keep valid leased credentials within issued TTLs if policy allows, without extending expired credentials indefinitely.
- Halt issuing new certificates or secrets when issuers are untrusted; never disable TLS validation or skip certificate revocation carelessly.

If key material is non-exportable by design, fallbacks must preserve that boundary. An "emergency" decrypt endpoint returning plaintext to any app destroys the security guarantee KMS was chosen to provide.

### Notable Circular Dependencies

If KMS backups are encrypted using keys stored solely inside the failed KMS, DR plans become unexecutable. Model key protection chains, backup custody, and independent recovery paths before incidents occur.

## 16. Fallbacks for Payments, Inventory, and Multi-Step Transactions

A payment request may **succeed at the gateway** while timing out before the response reaches the merchant API. Marking it failed and retrying a brand-new charge double-bills the customer; marking it paid without evidence ships unpaid orders.

### Integrity-Preserving State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Submitted: Send request with idempotency key
    Submitted --> Paid: Authoritative confirmation
    Submitted --> Failed: Explicit decline conclusion
    Submitted --> Unknown: Timeout / lost response
    Unknown --> Reconciling: Query status by transaction ID
    Reconciling --> Paid: Verified success
    Reconciling --> Failed: Verified failure
    Reconciling --> Unknown: Insufficient evidence
~~~

**Unknown is neither Paid nor automatically Failed.** While payment status is unknown, display "Verifying payment," withhold paid-only fulfillment, and reconcile via trusted APIs/webhooks.

### Backup Payment Providers

Switching providers requires careful checks:

- Could the attempt sent to the primary provider have already committed?
- Do idempotency keys share identical semantics across providers? Usually you cannot assume so.
- Are payment tokens/PCI scopes, merchant agreements, fees, local laws, and dispute flows compatible?
- Can you reconcile and refund if both providers process the charge?

**Never fail over to a second provider merely because the first timed out** before determining transaction status. Likewise, uncertain inventory state should not decrement stock across dual backends without reservation or reconciliation strategies.

## 17. Queue-and-Reconcile: Persist Intent, Never Fake Outcomes

Some actions need not finish synchronously: notification emails, webhooks, analytics sync, background reports. When a dependency fails, durably persist intent and process later.

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as API
    participant DB as Transaction + Outbox
    participant Q as Queue
    participant W as Worker
    participant Dep as Dependency
    U->>API: Request action
    API->>DB: Write intent and outbox
    DB-->>API: Commit
    API-->>U: 202 Accepted + request ID
    DB->>Q: Publish outbox
    Q->>W: Deliver (possible duplicates)
    W->>Dep: Execute with idempotency key
    Dep-->>W: Outcome / timeout
    W->>DB: Update verified state
~~~

### Safety Preconditions

1. Return "accepted" only once intent is durably persisted; never claim "sent" or "paid."
2. Outboxes or equivalents prevent DB commits from losing queued messages.
3. Workers must be idempotent or reconcile state, since queues routinely deliver duplicates.
4. Bound message age, retry counts, queue depth, and dead-letter queue handling.
5. Before running delayed work, consider **rechecking permissions, consent, retention, and resource state**, as authorization may have been revoked while queued.
6. Keep unnecessary secrets and PII out of queues, DLQs, and logs.
7. Provide status APIs, cancellation where appropriate, and user notifications once outcomes settle.

Account cancellation or data deletion requests are also sensitive tasks; never let queues linger indefinitely and violate privacy obligations.

## 18. Fallbacks for Read Replicas, Search, and Analytics

For read-heavy workloads, replicas and search indexes can substitute for primaries in certain flows, yet **consistency** dictates when that is safe.

### Read-After-Write and Timing Decisions

If a user just revoked sharing permissions, a lagging read replica can still serve old permissions. Operations needing read-your-writes or instant revocation require proof the replica reached the required version/LSN, or must wait/route to authoritative sources.

Public catalogs tolerate bounded staleness; lists of users authorized to export PII typically do not.

### Search Indexes Are Not Authorization Sources of Truth

Search indexes may retain stale entries after documents are deleted or turned private. Before returning sensitive items, APIs must enforce current authorization and deletion states per architecture. Never stream unfiltered sensitive snippets straight from an index to clients before consulting policy.

### Analytics and Reporting

Falling back to analytical warehouses requires checking:

- Does it contain identifying data or cross-tenant records?
- Have retention and deletion policies been applied?
- Is the dataset approved for operational serving?
- Are stale numbers acceptable to users in the current context?

An "available" analytics warehouse does not authorize replacing transactional stores to serve personal data via production APIs.

## 19. Fallback Design for Configuration and Feature Flags

Config services or feature-flag providers can become unreachable. Applications may need verified config snapshots to keep running.

### Distinguishing Feature Flags from Security Flags

| Config Type | Recommended Fallback |
| --- | --- |
| UI preferences or A/B tests | Tested safe defaults with zero privilege impact |
| Experimental feature toggles | Off by default unless a valid active decision exists |
| Data export capabilities or admin rights | Enabled only when active policy permits |
| Auth / MFA policies | Never disable on config error; use trusted value or deny |
| Trust anchor / certificate configs | Use verified, unexpired bundle; reject untrusted sources |
| Emergency kill switches | Independent control path, audited and tightly scoped |

Config snapshots require versions, origins, signatures/checksums where appropriate, TTLs, and expiration rules. Never support `security_disabled: true` merely because config failed to load.

### Preventing Downgrade Attacks

Attackers may disrupt connectivity during policy updates to force services onto weaker legacy configs. Defend against unauthorized version rollbacks using minimum accepted policy versions or securely managed epochs, while maintaining safe recovery paths if a new policy itself has bugs.

"Loaded from cache" is insufficient; prove that config **remains authorized at that time**.

## 20. Failing Over to Alternate Providers: Functional Parity Is Not Trust Parity

Two providers returning matching JSON may differ dramatically in:

- Identity models and API authentication.
- Authorization, isolation, encryption, and data residency policies.
- Output accuracy and provenance.
- Retention, deletion rights, and subprocessor obligations.
- Idempotency, ordering, and status reporting.
- Revocation, auditing, incident response, and SLAs.

**Safe provider failover requires pre-incident onboarding**: security/privacy reviews, data contracts, secret management, rate limits, runbooks, and failover drills. Never auto-route sensitive traffic to an alternate vendor failing baseline standards.

For example, marketing email providers can fail over cleanly only if consent and unsubscribe lists stay synced; losing opt-outs violates user choices and rules. For identity services, two providers are never interchangeable merely because both expose login endpoints.

## 21. Implementation Pattern: Action-Specific Fallback Policy

Good implementations separate **fallback decisions** from request handlers rather than scattering `catch (err) { return true; }` across codebases.

### Decision Map

~~~mermaid
flowchart TD
    A["Request requires dependency"] --> B{"Valid primary response?"}
    B -->|"Yes"| C["Execute per valid result"]
    B -->|"No"| D["Classify error / trust state"]
    D --> E{"Security-sensitive action?"}
    E -->|"Yes"| F{"Trusted, valid backup source available?"}
    F -->|"No"| G["Deny / unavailable + audit"]
    F -->|"Yes"| H["Re-verify decision and scope"]
    H --> I{"Passes all security gates?"}
    I -->|"No"| G
    I -->|"Yes"| J["Execute with least privilege"]
    E -->|"No"| K{"Approved degraded path exists?"}
    K -->|"No"| L["Report unavailable clearly"]
    K -->|"Yes"| M["Execute bounded + label degraded"]
    C --> N["Monitor / reconcile"]
    J --> N
    M --> N
~~~

### TypeScript Pseudocode

~~~typescript
type VerifiedPermit = {
  kind: "permit";
  actorId: string;
  resourceId: string;
  tenantId: string;
  action: "read" | "export";
  policyVersion: number;
  expiresAtMs: number;
  provenance: "primary" | "approved-replica";
};

type AuthorizationResult =
  | VerifiedPermit
  | { kind: "deny"; reason: string }
  | { kind: "unavailable"; reason: string };

async function decideAuthorization(input: {
  actorId: string;
  resourceId: string;
  tenantId: string;
  action: "read" | "export";
}): Promise<AuthorizationResult> {
  try {
    const result = await primaryPolicyWithDeadline(input);
    if (isVerifiedDecisionForInput(result, input)) return result;
    return { kind: "unavailable", reason: "invalid-primary-result" };
  } catch (error) {
    if (!isTransientDependencyFailure(error)) {
      return { kind: "unavailable", reason: "invalid-policy-response" };
    }
  }

  // Sensitive exports require live authoritative decisions.
  if (input.action === "export") {
    return { kind: "unavailable", reason: "live-policy-required" };
  }

  // Use backup replica only if verified, unexpired, and matching exact scope.
  const fallback = await readApprovedDecisionReplica(input);
  if (
    fallback?.kind === "permit" &&
    fallback.expiresAtMs > Date.now() &&
    fallback.provenance === "approved-replica" &&
    isVerifiedDecisionForInput(fallback, input) &&
    isPolicyVersionAcceptable(fallback.policyVersion)
  ) {
    return fallback;
  }

  return { kind: "unavailable", reason: "no-trusted-fallback" };
}
~~~

This is **architectural pseudocode**, not production code. Verification helpers must validate signatures or trusted origins, versions, actor/action/resource/tenant bindings, expirations, revocation status, and specialized policies. Never allow read fallbacks on PII or sensitive resources just because the action is named `"read"`; data classification must also gate decisions.

### Defining HTTP Statuses for Callers

Never return `200` with empty data when authorization failed or data could not be retrieved. Depending on API contracts, use:

- `403` when a verified decision denies the user.
- `503` or domain error codes when essential dependencies are temporarily unavailable.
- `202` with a request ID when asynchronous work is **durably persisted**.
- Degraded state and data age indicators when serving snapshots is acceptable.

Never leak sensitive details such as account/tenant existence or internal policy logic in error responses.

## 22. Protecting Circuit Breakers and Mode Switches from Abuse

Easily triggered fallbacks create **conditional attack paths**. Attackers can flood requests to time out the policy engine and exploit a weaker cache, or spoof health signals to force failover to an under-protected provider.

Controls:

1. Separate technical faults from business denials (`403` or invalid signatures never trigger failover).
2. Scope circuit-breaker thresholds per dependency and operation with testing so one tenant cannot trip protections for everyone.
3. Restrict who can toggle fallbacks, feature flags, and kill switches; audit every edit.
4. Reject client-supplied `force_fallback` or `debug_unsecured` flags in production.
5. Enforce security gates on both primary and fallback backends.
6. Cap degraded-mode durations and alert when prolonged abnormally.
7. Never disable rate limiting, credential checks, or auditing under overload.
8. Verify returning to primary never overwrites newer decisions or duplicates actions.

### Watch Out for Cascading Overload

When multiple services fail over simultaneously to a shared backup database or vendor, the backup can collapse. Plan capacity, quotas, bulkheads, and prioritization—**never assume backups match primary capacity**.

## 23. Observability: Know Which Path Is Serving Traffic

Without visibility into active fallbacks, degraded modes become permanent operational states accumulating technical debt and security risk.

| Signal / Metric | Meaning |
| --- | --- |
| Dependency health by error type | Separates timeouts, 5xx, invalid/expired, and policy denials |
| Fallback activation rate | Share of requests routed to alternate paths |
| Degraded duration | Time spent degraded exceeding thresholds |
| Result provenance | Whether data/decisions came from primary, replica, or cache |
| Staleness distribution | Age of served data/decisions against max caps |
| Unauthorized access canary | Verifies forbidden requests stay blocked during outages |
| Reconciliation backlog | Pending/unknown job counts and reconciliation lag |
| Duplicate / idempotency conflicts | Retries producing ambiguous or conflicting states |
| Circuit breaker state | Closed/open/half-open transitions and causes |
| Sensitive operations denied | Policy-gated actions safely halted |
| Manual break-glass usage | Who activated, approved, scope, and expiry |

### Safe Logging and Auditing

- Log correlation IDs, dependency names, error classes, modes, and policy versions.
- Log reason codes and decision outcomes without logging tokens, secrets, or unneeded PII.
- Include internal tenant references only where needed for investigation with matching access/retention bounds.
- Distinguish **request received** from **action completed**.
- Record mode transitions and recovery events as postmortem evidence.

Monitoring must catch both cases: low latency achieved by rejecting valid users, or pretty latency achieved by skipping policy checks. **Measure availability alongside security and integrity**, never uptime alone.

## 24. Outage Testing and Fault Injection

A fallback is ready only when proven by tests—having an untested `catch` block in source proves nothing.

### Essential Test Scenarios

1. Dependency network partition, DNS failure, or connection reset.
2. Downstream returning prolonged 5xx or rate-limit errors.
3. Timeout after downstream committed, response lost.
4. Service returning 200 with invalid schema, bad signature, or wrong tenant.
5. Cache holding expired entries or revoked permissions.
6. Primary/replica divergence with one region serving stale data.
7. IdP unable to mint tokens while valid issued JWTs still arrive.
8. Policy engine failing during admin grants or PII exports.
9. KMS unable to decrypt while public catalog stays online.
10. Full queues, worker restarts, duplicate/out-of-order messages, overflowing DLQs.
11. Flapping circuit breakers under unstable traffic.
12. Suspected primary vendor compromise—not merely a benign outage.
13. Backup restoration threatening to resurrect deleted records.
14. Attacker inducing load to force fallback paths.

### Test Invariants

| Test | Outcome to Prove |
| --- | --- |
| Authz timeout | Zero unauthorized requests succeed |
| Stale JWT/JWKS | Bad-signature, expired, wrong-issuer/audience tokens rejected |
| KMS outage | Zero plaintext keys exported to weaker stores |
| Payment timeout | Orders never turn Paid without confirmation |
| Cache failover | Zero cross-tenant leaks or data resurrection |
| Queue retry | Zero duplicate payments, stock deductions, or writes |
| Provider switch | Retention, consent, policy, and data contracts preserved |
| Recovery to primary | Stale sources never overwrite newer data |

Run controlled fault injection in staging or scoped canaries using synthetic data. Testing sensitive production environments requires explicit plans, abort triggers, and authority—never cause major live outages just to measure resilience.

## 25. Dependency Incident Runbook

Runbooks must answer **what can keep running**, **what must stop**, and **how to return to normal**.

### Step 1 — Identify Dependency and Scope

Record incident ID, failure class (unavailable/invalid/stale/compromised), affected services, and tenants. Determine whether the dependency sits on **authn/authz/crypto**, business data, or non-critical features.

**Output:** risk classification, incident owner, and list of protected actions.

### Step 2 — Contain and Preserve Trust Boundaries

Throttle traffic to the failing dependency via deadlines, circuit breakers, and bulkheads. If compromise is suspected, sever untrusted data paths and preserve evidence; never fail over to replicas sharing the compromised source.

**Output:** failure contained; zero bypass paths opened.

### Step 3 — Engage Contracted Fallback

Activate pre-approved mode: read-only, signed snapshot, queue-and-reconcile, trusted replica, or deny. Label degraded responses and enforce bounds on privilege, scope, data age, and duration.

**Output:** published list of available features and active restrictions.

### Step 4 — Monitor and Protect Integrity

Watch authorization canaries, staleness, queue backlogs, unknown payment counts, replication lag, audits, and retry storms. Pause or narrow scope if any invariant violation appears.

**Output:** evidence confirming operation within safe bounds.

### Step 5 — Recover Dependency and Reconcile

Verify integrity, certificates/trust anchors, policy versions, and primary state before restoring traffic. Reconcile queues, payments, inventory, caches, and async jobs. Prevent stale sources from overwriting fresher records.

**Output:** service restored with valid semantics and reconciled backlogs.

### Step 6 — Exit Fallback and Postmortem

Disable emergency paths, revoke temporary privileges, clean up temporary credentials/flags, log audits, and update docs/tests. If improper access was possible, investigate impact; returning HTTP 200 does not mean the incident is closed.

**Output:** fallback returned to standby; residual risks owned with deadlines.

## 26. Common Anti-Patterns

| Anti-Pattern | Consequence | Alternative Design |
| --- | --- | --- |
| Policy engine timeout → allow | Users bypass permissions | Deny/unavailable or valid scoped policy replica |
| Skip TLS validation on failover | Vulnerable to MITM, token/data leaks | Verified channels with proper trust anchors |
| Tenantless cache keys | Cross-customer data leaks | Scope caches by tenant and authorization |
| Honor expired JWTs during IdP outage | Permits invalid sessions | Enforce TTLs/trust policy; halt actions needing fresh auth |
| Serve PII from stale snapshots | Exposes revoked or deleted data | Freshness/revocation checks and restore gating |
| Payment timeout → Paid | Fulfilling orders without payment proof | Unknown/pending + idempotent reconciliation |
| Unbounded POST retries | Duplicate charges and overload | Retry budgets, idempotency keys, status lookups |
| Different idempotency semantics across providers | Double-charging across vendors | Check primary transaction state before failing over |
| KMS down → plaintext master key in config | Destroys key protection boundary | Valid DR/replica or pause decryption |
| Circuit opens → disable authz | Attackers induce outages to bypass checks | Keep security gates active on fallbacks |
| Shared delete rights across primary & backup | One bug wipes both | Separate admin domains and restore drills |
| Non-expiring degraded mode | Weak path becomes permanent | TTLs, alerts, auto-exit, reviews |
| Queue ACKs upon receipt | False completion notices | Durable outbox, pending states, completion contracts |
| Disable auditing to cut latency | Blind to compromises during incidents | Minimal durable audits with overload policies |
| Fallback API returns 200 with dummy data | Breaks semantics, hides failures, misleads decisions | Clear statuses, conditional partial/degraded flags |
| Unchecked replica failover | Cross-tenant leaks, stale state | Provenance, epoch/LSN, consistency checks |

## 27. Applied Scenario A — Authorization Service Disconnected

**Context:** A multi-tenant invoicing SaaS uses a central policy engine. The engine times out; a user still holds a valid access token and tries exporting financial CSVs.

**Flawed design:** catching the timeout and allowing exports since the user is logged in. This turns a dependency outage into unrestricted export authority, bypassing tenant and classification rules.

**Sound design:**

1. Validate the token per active rules; never equate authentication with authorization.
2. For PII/financial exports, require live policy; if unavailable, return `unavailable` per contract.
3. Keep public or non-sensitive help pages accessible.
4. If an approved policy replica exists, restrict allowed actions and enforce TTL, scope, version, and revocation rules.
5. Audit and alert if unavailable denials exceed thresholds, backed by recovery runbooks.

**Check question:** could a user whose permissions were revoked just before the outage still export? If the answer relies on caches unable to prove revocation state, that design is unsafe for exports.

## 28. Applied Scenario B — Payment Gateway Timeouts

**Context:** A buyer submits payment; the provider may have processed it, yet the storefront API receives no response.

**Flawed design:** retrying without idempotency or immediately routing to a second vendor, then marking the order "Payment successful."

**Appropriate design:**

1. Durably persist the payment attempt and idempotency key.
2. Return `pending/unknown` with a request ID; hold fulfillment until confirmed.
3. Reconcile submitted transactions via authenticated status lookups or webhooks.
4. If still unresolved, keep pending status and escalate per published timelines.
5. Consider backup providers only once assured no duplicate charge occurs and trust, payment, and compliance contracts match.

**Check question:** if a user refreshes the page ten times, are ten charges created? Proper design enforces end-to-end idempotency.

## 29. Applied Scenario C — Public Caches and Private Data

**Context:** A product service caches a public catalog alongside contract-specific enterprise pricing pages. When the primary DB fails, someone proposes reading everything from one global cache.

**Risk:** pricing and terms depend on tenant, permissions, and time; global caches can leak partner data or resurrect deleted records.

**Appropriate design:**

1. Permit public caching solely for public-classified data with bounded age.
2. Tenant-specific caches require tenant-scoped keys and authorization checks.
3. When policy or freshness of private data cannot be verified, pause that feature.
4. Guard cache writes against poisoning and check provenance.
5. On primary recovery, invalidate/reconcile rather than pushing stale cache entries upstream.

**Check question:** could tenant A retrieve tenant B's cached page merely because `product_id` matches?

## 30. Comprehensive Design Exercise

### Prompt

A booking platform depends on:

- An IdP issuing login tokens.
- A policy service governing access to guest profiles.
- An inventory service reserving rooms.
- A payment provider confirming charges.
- A search index and recommendation service suggesting hotels.
- A queue sending emails, webhooks, and report syncs.
- A KMS decrypting personal profiles.

When a cloud region fails, the primary policy service and KMS stop responding; search slows down, while inventory and payments stay healthy. A team proposes letting all requests with valid login tokens proceed without policy checks, placing an "emergency" decryption key in environment variables, skipping recommendations, and returning 200 everywhere to avoid error spikes.

### Requirements

1. Classify dependencies and operations into **degrade**, **fail closed**, **queue**, or **failover**.
2. State five security invariants to uphold during the outage.
3. Critique flaws in the proposal and design a sound alternative.
4. Define triggers, fallback bounds, and recovery paths.
5. Select fault-injection scenarios verifying both availability and security.

### Solution Hints

| Component | Considered Mode | Security Preconditions |
| --- | --- | --- |
| Recommendations | Skip; keep basic search | Zero effect on permissions or transaction state |
| Search | Serve public catalog from TTL-bounded cache | Never serve PII directly from un-authorized index |
| IdP | Validate existing tokens via bounded offline policy | Never mint new sessions weakly; reject expired tokens |
| Policy | Halt sensitive actions or use proven policy replica | Never default to allow; enforce tenant and revocation |
| KMS | Valid DR/replica; otherwise pause decryption | Never export master keys or disable crypto controls |
| Inventory | Continue with idempotent reservations | Zero duplicate bookings; consistent state |
| Payment | Keep verified processing; timeout → pending | Never convert unknown into paid |
| Notifications | Queue-and-reconcile | Durable outbox, bounded backlog, deduplication |

**Invariants:** never expose guest profiles without valid policy or KMS; never grant cross-tenant access; never double-charge; never confirm rooms lacking reservations; never serve stale revoked or deleted data.

**Design:** non-critical public features continue via valid caches; personal profile pages report unavailable per policy if trust paths fail; unmanaged emergency keys are prohibited; booking flows record authoritative state, queue notifications, and display accurate "Processing" notices.

**Testing:** time out policy and KMS, test valid/expired/wrong-tenant tokens, simulate committed-then-timed-out payments, expire caches, replay queue messages, trip circuit breakers, and measure both valid request completion and correctly blocked actions.

### Evaluation Criteria

A strong solution never aims for "all APIs always return 200." It explains **which features degrade**, why that degradation is safe, **which invariants remain enforced**, what status users see, and how reconciliation restores normal operation—accounting for shared failure modes and attacker-induced fallbacks.

## 31. Architecture and Implementation Review Checklist

- [ ] Dependency graph and trust boundaries exist, covering control planes and data.
- [ ] Criticality, failure modes, and owners are classified per dependency.
- [ ] Confidentiality, integrity, authentication, authorization, and privacy invariants are defined.
- [ ] Every fallback specifies activation conditions, trust sources, scopes, and expiration limits.
- [ ] Missing authz decisions or invalid keys safely deny sensitive actions.
- [ ] Zero TLS bypasses, infinite tokens, or plaintext secrets exist in backup paths.
- [ ] Caches/replicas enforce provenance, tenant-scoped keys, max staleness, and revocation.
- [ ] Unknown payments never become paid; retries enforce idempotency and reconciliation.
- [ ] Queues are durable with retry budgets, protected DLQs, and observable states.
- [ ] Timeouts, deadlines, circuit breakers, bulkheads, and rate limits prevent failure amplification.
- [ ] Data/signature corruption errors are distinguished from transient 5xx/timeouts.
- [ ] Backup providers are vetted for privacy, encryption, compliance, and semantic parity.
- [ ] Degraded modes, feature flags, and break-glass tools carry scoped temporary rights, audits, and expiries.
- [ ] Restoring primaries checks integrity, versions, reconciliation, and deleted records.
- [ ] Alerts, SLOs, permission canaries, and degraded-state dashboards exist.
- [ ] Outages, stale replicas, compromised responses, and attacker-induced failures have been drilled.
- [ ] Runbooks define halt conditions, decision owners, evidence, and postmortems.
- [ ] Temporary fallbacks have retirement plans to avoid lingering attack surface.

## 32. Conclusion

**Fallback design when dependencies fail** means keeping safe parts running while protecting decisions that cannot safely proceed without trusted evidence. Separate availability failures from integrity, authentication, and authorization failures; tailor degraded modes per operation; prepare contracted caches, replicas, queues, and failovers; and fail closed when evidence for sensitive actions is missing.

A resilient architecture never asks only "what do we return when a dependency dies?"—it asks: **What can still be proven true? Who may do what when evidence is missing? Where does alternate data come from, how long does it stay valid, and how do we recover without minting improper permissions or transactions?** Answering those questions through policy, testing, and auditing lets fallbacks strengthen resilience without weakening security.
