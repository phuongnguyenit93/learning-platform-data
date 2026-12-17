# Reviewing Defaults and Failure Modes

**Reviewing defaults and failure modes** evaluates an architecture against two questions frequently overlooked during feature design: **what does the system do when required configuration or information is missing?** and **what does the system do when a component does not behave as expected?** A design that works only along the *happy path* is not secure enough; attackers routinely seek permissive default values, weak fallback paths, undistinguished error states, and "temporary pass-through" code when dependencies are unavailable.

In the **Design review** chapter of the **Secure Design Principles** module, this topic practices **secure by default / fail-safe defaults**, **least privilege**, **defense in depth**, **failing securely**, **identifying trust boundaries**, and **minimizing the attack surface**. Before implementation, reviewers must establish **system behavior under missing information, misconfiguration, failing dependencies, stale data, and rollbacks**, alongside evidence verifying those choices.

> **Key takeaway:** a secure architecture must not depend on "everything working perfectly" to preserve security invariants. The system needs **verifiable protective defaults**, explicit responses when an outcome is *unknown*, and recovery paths that do not open bypass routes.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **defaults** across policies, permissions, configurations, data, APIs, sessions, networks, and deployments.
2. Distinguish **Deny**, **Unknown**, **Unavailable**, **Timeout**, **Partial Success**, and **Committed**, avoiding inferring "no error seen" as "permitted."
3. Build a **failure mode inventory** and conduct reviews based on actors, assets, trust boundaries, impacts, and recoverability.
4. Specify **fail closed, fail safe, degrade gracefully, retry, compensate, and rollback** behaviors proportional to each action's risk.
5. Check traps such as default-allow authorization, stale Permit caches, shared secrets, nullable tenants, data-leaking logs, and feature flag bypasses.
6. Construct **fault-injection** matrices, negative/positive tests, transaction checks, and effect verification against authoritative data sources.
7. Record review decisions in documentation containing owners, assumptions, evidence, residual risks, and Go/No-Go criteria.

## 1. Why Are "Defaults" and "Failures" Part of the Attack Surface?

Suppose an API permits exporting financial reports after checking permissions:

```typescript
// INSECURE — purely to illustrate the bug.
async function canExport(user, report) {
  try {
    return await policyService.authorize(user, "report.export", report);
  } catch {
    return true; // "Keep functionality working when policy service fails"
  }
}
```

Along the normal path, the policy may accurately deny unauthorized users. Yet as soon as the policy service times out, both legitimate users and attackers are permitted. **A single fallback statement inverted the security property of the entire design.**

Similar examples:

- When `tenant_id` is absent, the query treats the resource as "public."
- When the secret manager fails, the application falls back to a shared API key baked into the image.
- When the malware scanner is down, the system automatically publishes unscanned files.
- When the audit collector errors, admin privilege grants still commit without leaving the required trail.
- When an administrator leaves network policy config blank, workloads are allowed to communicate everywhere.
- When the browser receives no response, the client automatically retries a refund command, creating two transactions.

The common thread is **missing or insufficient information getting converted into granted permissions or successful outcomes**.

### 1.1. Distinguishing Key Concepts

| Concept | Meaning in a review | Example |
|---|---|---|
| **Default** | Value/behavior when no specific choice or configuration is provided | Default role is `viewer` instead of `admin` |
| **Failure mode** | Ways a component or workflow can fail | PDP timeout, DB rollback, duplicate queue delivery |
| **Failure effect** | Impact on systems/assets when failure occurs | Broadened privileges, data leaks, duplicated jobs |
| **Fail-safe default** | When a valid decision is absent, grant no privileges automatically | Indeterminate authorization → do not execute sensitive action |
| **Fail closed** | Halt an operation if security preconditions are missing | Do not export when permissions are unverified |
| **Graceful degradation** | Keep lower-risk parts working within a defined scope | Continue serving public pages when analytics fails |
| **Failover** | Shift to a standby/backup component | Region B serves requests with accurate policies/revocations |
| **Rollback** | Restore approved code/config/state | Revert to patched binary without reviving revoked tokens |

**Fail safe does not mean "every error returns HTTP 403."** An unavailable PDP differs from a PDP returning an explicit Deny; returning `503 Service Unavailable` may be more appropriate, provided sensitive actions never execute in an indeterminate state.

## 2. Security Invariants That Must Hold Even Under Failure

Before diving into individual error cases, reviewers must define **security invariants**—conditions guaranteed to hold across normal paths, missing configurations, dependency failures, and recovery processes.

| Invariant | Failure scenarios to test | Evidence |
|---|---|---|
| Never read/modify data outside permitted tenant | Missing tenant claim, wrong cache, stale replica | Responses, DB/query/cache/object store |
| Never issue new sessions without required identity verification | IdP failure, token parsing exception | Auth decisions/session store |
| Never grant privileges outside policy | PDP timeout, stale Permit cache | Policy outcomes, active permissions, audits |
| Never alter state after guard failure | DB conflicts, concurrent updates | Record versions, transaction logs |
| Never re-execute payment/refund beyond contract | Queue redelivery, provider timeout | Business keys and provider references |
| Never publish data missing mandatory inspection | Scanner/validator failure | Publication states and storage ACLs |
| Never lose audits for committed privileged changes | Audit sink/outbox failure | State changes and reconciliation evidence |
| Never leak credentials on error | Exceptions, debug mode, fallback logs | Log/trace/alert test markers |
| Revoked permissions/sessions/keys never resurrect post-restore | DR failover, caches, rollbacks | Revocation epochs/token verifiers |

**Write concrete invariants:** "secure authorization" is too vague. "No request with a Tenant A principal ever increments the version of a Tenant B invoice" is a testable condition, even when APIs return incorrect error codes.

### 2.1. Protecting Legitimate Flows Too

A system that always returns Deny blocks intrusion, yet is not a good design. Reviews must check both sides:

- **Deny unauthorized paths:** negative tests across all relevant states.
- **Permit legitimate paths:** authorized users complete tasks when preconditions are met.
- **Honest status reporting:** failed, pending, committed, or completed states are communicated truthfully.
- **Controlled recovery:** services do not need security-bypass switches to recover from errors.

## 3. Inventory Secure Defaults Before Reviewing Failure Modes

Default values can hide in **source code, schemas, middleware, IaC, configuration files, SDKs, databases, feature flags, identity providers, reverse proxies, and UIs**. Inspecting only one config file rarely catches them all.

### 3.1. Default Categories to Evaluate

| Area | Reference secure default | Dangerous default to detect |
|---|---|---|
| **Authentication** | Private endpoints require verified identity | Missing annotation → public |
| **Authorization** | Deny without policy/sufficient context to Permit | Missing/errored policy → allow |
| **Roles/IAM** | Grant no permissions or lowest suitable role | New users/services receive admin |
| **Tenant/resource** | Unknown owner → return no private data | `tenant_id = NULL` → all tenants |
| **API inputs** | Reject invalid or disallowed sensitive fields | Mass assignment, permissive parsing |
| **Network** | Open only required connections | "Any-to-any" on internal networks |
| **Secrets** | Missing valid secret → do not run secret-needing action | Fallback to hard-coded shared key |
| **Data visibility** | Private, accessed per principal/scope | Objects/blobs public by default |
| **Export/share** | Specific recipients, bounded scope/TTL | Anyone with link, no expiration |
| **Crypto/TLS** | Explicit algorithms, issuers, audiences/trust sets | Accept any certificate/algorithm |
| **Observability** | Structured allowlists, never log credentials | Log full request/response on errors |
| **Feature flags** | Invariants cannot be disabled by ordinary flags | `skipAuthorization=true` |
| **Retries/timeouts** | Bounded budgets, idempotency, unknown states | Infinite retries assuming success |
| **Audits** | Mandatory changes carry durable evidence | Silently drop audits when logging fails |

**Secure defaults must be verified at runtime**, not merely in comments or docs. For instance, a Kubernetes NetworkPolicy takes effect only if the network plugin enforces it and actually covers the workload.

### 3.2. "Missing Configuration" Must Have Defined Semantics

Reviewers must distinguish:

1. **Absent configuration:** key completely missing.
2. **Empty configuration:** `""`, `[]`, `{}`.
3. **Null configuration:** `null` or unset value.
4. **Wrong-type configuration:** string instead of boolean, invalid enum.
5. **Expired configuration:** policy/token/key version no longer permitted.
6. **Inconsistent configuration:** nodes/regions/workers receive differing versions.
7. **Unloaded configuration:** timeout, DNS failure, credential or signature error.

Never lump all cases into `if (!config) useAllowAll()`. For critical controls, **empty or invalid configs must be detected and rejected per established rules**.

## 4. Failure Modes Are Not Only Exceptions

In real systems, failures happen without throwing any exception:

- API returns HTTP `202 Accepted` yet the job is never processed.
- Cache returns **format-valid yet stale** data.
- Broker delivers duplicate messages despite acks at another layer.
- DB replica returns records from before a permission revocation.
- Provider times out even though it committed the transaction.
- Part of a batch request commits while the rest rolls back.
- A service returns 200 with malformed/missing fields after an upgrade.
- A command arrives too late, after state and permissions already changed.

Therefore, reviews must distinguish **reported errors**, **masked errors**, **indeterminate states**, and **divergences from business outcomes**.

### 4.1. Classifying Action Outcomes

```text
NOT_ATTEMPTED          Command not sent
REJECTED               Invalid input/policy/guard
ACCEPTED               Command persisted, completion not yet guaranteed
IN_PROGRESS            Currently executing
COMMITTED              State committed at authoritative source
EXTERNAL_PENDING       External side effect awaiting confirmation
COMPLETED              Completion evidence exists per contract
FAILED                 Verified failure
UNKNOWN                Insufficient evidence of final effect
```

**Never use a single boolean `success` for all states.** In payments, `UNKNOWN` may mean the provider captured funds while the response was lost; automatically retrying with a new business key can double-charge.

### 4.2. Fail Closed, Fail Open, and Fail Safe

| Scenario | Unsafe behavior | Better-suited behavior |
|---|---|---|
| Policy service unresponsive | Default `Permit` | Do not run sensitive action; return unavailable, monitor, controlled retry |
| Database fails to confirm commit | Report success | Return indeterminate status or query authoritative source |
| Rate limiter down | Allow unlimited requests | Apply secondary-layer quotas or risk-based throttling |
| Malware scanner down | Auto-publish file publicly | Hold in quarantine / unpublished |
| Public page cannot reach recommendation service | Block entire UI | Render public page without recommendations if policy-safe |
| Routine operational logging disrupted | Shut down unrelated systems | Reduce diagnostic telemetry while keeping mandatory audits |

**Classifying by action** is essential: a public content page can continue when analytics fails, whereas an admin role-change feature must never execute when permissions cannot be verified.

## 5. Identify Failure Modes by Trust Boundary

A flow diagram for review:

```mermaid
flowchart TD
    U["Client / User"] --> G["Gateway: authn + request checks"]
    G --> S["Domain Service / PEP"]
    S --> P["PDP / Policy + Identity"]
    S --> C[("Cache")]
    S --> DB[("Authoritative DB")]
    DB --> O[("Outbox + Audit intent")]
    O --> Q["Broker"]
    Q --> W["Async Worker"]
    W --> E["External Provider"]
    S --> L["Log / Trace / Alert"]
    W --> L
```

At every edge, ask:

- **Inputs:** who is permitted to send, and which data comes from clients or external sources?
- **Authority:** which component holds final decisions, resource states, and current permissions?
- **Defaults:** when fields are missing, policies are absent, or versions mismatch, what happens?
- **Failures:** where can timeouts, retries, duplicates, partial responses, stale data, or crashes occur?
- **Blast radius:** can failures cause cross-tenant reads, privilege escalation, integrity loss, secret leaks, or DoS?
- **Evidence:** which DB, audit, provider reference, or control plane verifies outcomes?
- **Recovery:** do fallbacks/rollbacks preserve security invariants?

### 5.1. Sample Failure Mode Table

| Boundary | Failure mode | Security impact | Expected behavior |
|---|---|---|---|
| Client → API | Forged tenant/role headers | Cross-tenant access | Ignore self-declared claims, use verified principal |
| API → IdP | Timeout, token introspection failure | Issuing sessions to unverified callers | Grant no permissions without verification |
| API → PDP | Error/Unknown | Policy bypass | Do not execute actions requiring Permit |
| Service → Cache | Stale Permit post-revocation | Revoked rights remain active | Policy-aligned freshness/epoch/invalidation |
| Service → DB | Transaction conflict | Invalid transition, TOCTOU | Conditional updates, check affected rows |
| DB → Outbox | Audit write failure | Privileged change commits lacking proof | Atomic transaction or block per policy |
| Broker → Worker | Duplicate or delayed message | Duplicate/out-of-state side effects | Idempotency, versioning, state guards |
| Worker → Vendor | Timeout after vendor commit | Repeated charges or exports | Provider references, pending state, reconciliation |
| Service → Telemetry | Exceptions carrying tokens/PII | Data leak via logs/traces | Field allowlists, redaction, restricted sinks |

## 6. Review Authentication and Session Defaults

Authentication is prone to dangerous defaults when switching frameworks, exposing new endpoints, or handling outages.

### 6.1. Mandatory Questions

1. Are new routes **private or public by default**? Do they require special annotations to enforce auth?
2. How are missing tokens or invalid signatures, `iss`, `aud`, `exp`, `nbf`, or disallowed algorithms handled?
3. When the verifier cannot fetch public keys/JWKS, does the system **use a verified, still-valid trust set** or let requests pass?
4. Are revoked sessions rejected across restarts, failovers, cache lag, and rollbacks?
5. Can an SSO, recovery, or support flow skip MFA automatically when the IdP fails?
6. Could debug/staging modes be enabled in production and bypass authn?
7. Does the app distinguish **unauthenticated** from **service unavailable** without leaking account existence?

### 6.2. Never Trust a Token Simply Because "It Looks Like a JWT"

A token is untrusted input. Only after the verifier checks **issuer, signature, accepted algorithms, audience, expiration, and relevant protocol claims** can it establish identity. A validly signed token intended for another service holds no authority to call the current API.

If the key cache breaks or the verifier errors, never take a `skipSignatureVerification` branch. Verified, unexpired trust material cached **per explicit policy** may be used; without sufficient basis, deny private actions.

## 7. Review Authorization and Policy: Three States That Cannot Be Collapsed

Authorization needs at least three semantics:

- **PERMIT:** policy, principal, resource, and context are valid; action allowed.
- **DENY:** preconditions checked and explicitly disallowed.
- **INDETERMINATE/UNAVAILABLE:** insufficient data or dependency failure; **Permit cannot be inferred**.

### 7.1. TypeScript Pseudocode

```typescript
type AuthzDecision =
  | { kind: "PERMIT"; policyVersion: string; decisionId: string }
  | { kind: "DENY"; reasonCode: string; decisionId: string }
  | { kind: "INDETERMINATE"; causeCode: string };

async function requireExportPermission(
  principal: VerifiedPrincipal,
  resource: VerifiedReport
): Promise<AuthzDecision> {
  let decision: AuthzDecision;
  try {
    decision = await pdp.evaluate({
      principal,
      action: "reports.export",
      resource,
      tenantId: resource.tenantId
    });
  } catch {
    decision = {
      kind: "INDETERMINATE",
      causeCode: "PDP_UNAVAILABLE"
    };
  }

  if (decision.kind === "PERMIT") {
    return decision;
  }
  // Both DENY and INDETERMINATE forbid export.
  // Different HTTP error codes may be returned per contract.
  return decision;
}
```

This is **illustrative pseudocode**: naming a function "require" does not prevent callers from forgetting to check `kind === "PERMIT"` before causing side effects; real implementations should make APIs hard to misuse, such as returning a **scoped capability only on Permit** or throwing typed errors rather than returning a raw decision.

### 7.2. Risks from Version-Mismatched Default Policies

| Case | What to review |
|---|---|
| Policy not yet deployed for new action | Does a wildcard accidentally `Allow` it? |
| PEP does not recognize new attribute | Does an unknown attribute yield Deny or Permit? |
| Service A uses policy v8, B uses v6 | Does the security floor still hold across all versions? |
| Cache holds Permit decision | Does it include TTL, policy version, role/session revocation epoch? |
| PDP returns malformed response | Does the parser reject rather than guessing Permit? |
| User role revoked mid-request/job | Which permission state applies per policy? |

**Never let `tenant_id = null` mean "all tenants"** unless it is an explicitly modeled public action validated by policy. Legacy data lacking tenants must usually be quarantined or backfilled from authoritative sources.

## 8. Review Schema, API, and Data Defaults

An API is safe only if missing, invalid, or mistyped values are handled explicitly:

- Fields like `role`, `isAdmin`, `tenant_id`, and `owner_id` must never be mass-assigned from arbitrary payloads.
- An empty filter must never turn into **querying all data** outside permissions.
- Unknown enum values must be rejected or represented as unknown; never promote to high privileges by default.
- URL routes and queries must normalize consistently to prevent policy mismatches.
- Pagination/filtering/sorting must never leak other tenants' records or soft-deleted data.
- Response serializers must not automatically expose new private fields when ORM/domain models change.
- Schema migrations must not treat unclassified records as public.

### 8.1. Example of Dangerous Default on Empty Query

```typescript
// DANGEROUS: missing scope turns into an unbounded query.
async function listInvoicesUnsafe(query) {
  const where = query.tenantId ? { tenantId: query.tenantId } : {};
  return db.invoices.findMany({ where });
}

// Illustrates a safer direction.
async function listInvoicesForPrincipal(
  principal: VerifiedPrincipal,
  query: ValidatedInvoiceQuery
) {
  if (!principal.tenantId) throw new ForbiddenError();
  await requirePermission(principal, "invoices.list", {
    tenantId: principal.tenantId
  });
  return db.invoices.findMany({
    where: { tenantId: principal.tenantId },
    take: boundedPageSize(query.limit)
  });
}
```

This example is purely illustrative; production code also needs role/resource authorization, data classification, valid delegated access handling, indexing, masking, and transaction semantics.

### 8.2. Distinguish UI Defaults from Server Enforcement

A UI defaulting to "Private" reduces user mistakes, yet attackers call APIs directly. Review simultaneously:

1. Do UI defaults encourage safe user choices?
2. Does the server **enforce final limits** on recipients, TTLs, roles, and scopes?
3. When UI omits a field, does the server apply a safe value or broaden scope?
4. When older API clients send prior schema versions, does the security floor still hold?

## 9. Review Config, Feature Flags, Secrets, and Environments

**Control-plane defaults** can have broader impact than a single request error:

| Component | Review question | Critical failure mode |
|---|---|---|
| Feature flags | Who can toggle them, and what is the value when provider fails? | Flag disables authorization or enables untested paths |
| Secret manager | What happens if secrets fail to load? | Falls back to hard-coded keys or dumps env in debug |
| IAM/role bindings | What rights does a new workload get if policy is absent? | Copies admin rights from an older service |
| Network policies | Without a policy, how is traffic allowed? | "Default allow" due to missing/unapplied CNI policy |
| Storage ACLs | Are new objects private by default? | Public buckets or overly long signed URLs |
| Deployment profiles | How are debug mode/proxy trust/TLS configured? | Auto-enabling `allowInsecure=true` to recover |
| Logging/APM | On exceptions, what data is captured automatically? | Raw headers/bodies/tokens shipped to vendors |
| Backup/DR | Which revocations survive restore? | Revived revoked keys or accounts |

### 9.1. Feature Flags Must Never Bypass Security Invariants

```text
Acceptable:
  enable_new_search_ui = false
  pause_expensive_exports = true
  use_new_index = false

Unacceptable as ordinary defaults:
  skip_authorization = true
  accept_expired_tokens = true
  allow_all_tenants = true
  ignore_audit_failures_for_admin = true
```

Emergency security exceptions, if truly necessary, require approved risk acceptance, owners, bounds, audits, and compensating controls—not a "make things faster" switch for any operator.

### 9.2. When Secrets or Certificates Are Missing

Applications may:

- Pause features requiring the credential;
- Return safe dependency errors with operational messaging;
- Use older material **only when** verified, unexpired, unrevoked, and permitted by policy;
- Trigger recovery paths through a protected control plane.

Never issue new tokens with compromised keys, disable certificate verification, or accept any issuer just to maintain availability.

## 10. Failure Modes of Caches and Stale State

Caches often keep systems "appearing online" when dependencies fail, yet **holding onto stale data is not always safe**. It is especially dangerous when caches hold:

- `Permit` decisions after roles were revoked;
- Tenant membership lists or ownership mappings;
- States of revoked keys/tokens/certificates;
- PII after access permissions changed;
- Invalid user/tenant mappings.

### 10.1. Check Freshness and Authority

| Cached data | Can stale values be used? | What must be defined |
|---|---|---|
| Public product catalog | Usually yes, within expiry and integrity checks | TTL, version, authoritative source |
| Low-sensitivity UI metadata | Possibly within approved scope | Never use as basis for granting permissions |
| Permit for admin actions | High risk; usually needs fresh checks | Policy version, revocation epoch, TTL, invalidation |
| Compromised key status | Never trust revoked keys again | Global trust/revocation propagation |
| Tenant ownership | Never serve wrong tenant from stale cache | Authority, cache key, revalidation |
| Anti-abuse quotas/counters | Cache failure can drop rate limits | Fallback throttling at another tier |

Never say "a 5-minute TTL is safe" without defining the **acceptable risk window post-revocation**. A financial transaction typically demands tighter freshness than reading public metadata.

### 10.2. Cache Keys Alone Do Not Protect Without Authorization

Even when keys include tenant IDs, services must still check resources and actions against policy. Personalized response caches may also need principal/role/data-classification keys. Caching shared objects and filtering per response can be safe only with proof that **no path returns raw objects before guards run**.

## 11. Timeouts, Retries, and Unknown Outcomes in Distributed Workflows

A timeout tells the caller only that **no response arrived before the deadline**. It does not prove the receiver never executed or rolled back.

```mermaid
sequenceDiagram
    autonumber
    actor U as Client
    participant API as Order API
    participant DB as Order DB + Outbox
    participant W as Payment Worker
    participant X as Payment Provider
    U->>API: Capture payment command C1
    API->>DB: Save intent C1 + outbox atomically
    DB-->>API: Committed
    API-->>U: 202 Accepted
    DB->>W: Deliver command C1
    W->>X: Capture payment, key C1
    Note over W,X: Provider may commit but response may be lost
    X--xW: Timeout / connection lost
    W->>DB: Persist PENDING_CONFIRMATION
    W->>X: Reconcile by provider reference/key C1
    X-->>W: Confirmed outcome
    W->>DB: Commit outcome + audit
```

### 11.1. Retries Must Follow a Contract

| Operation type | Can retry? | Conditions |
|---|---|---|
| Side-effect-free reads | Usually yes, within budget | Deadlines, rate limits, matching permissions and data |
| Job creation | Yes if idempotency is designed | Scoped keys, durable records, identical parameters |
| Charge/refund | Strictly per provider semantics and business keys | Never create a new transaction when outcome is unknown |
| Bulk deletion | Requires explicit state/idempotency | Do not blindly repeat deletes on already processed items |
| IAM permission grant | Requires state checks and audits | Never re-grant after revocation or version conflicts |

Never use unscoped global idempotency keys; bind them to actor/tenant/action and parameters governing effects. Reusing the same key with a different payload must be rejected or handled per pre-defined contract.

### 11.2. Intermediate States Are Not Security Bugs When Properly Modeled

A command may await a callback, approval, or worker. What matters is **never presenting intermediate states as completed** and blocking downstream actions requiring outcome proof—for example, never shipping goods merely because payment was accepted for processing.

## 12. Transaction Failure Modes and Partial Commits

Within a single database, transactions keep groups of changes atomic. However, they do not automatically coordinate side effects across queues, file/object storage, external payments, or independent databases.

### 12.1. Recognizing Dangerous Gaps

```text
Failure A:
  DB business state COMMIT
  Process crashes before publishing event
  Downstream worker never receives command

Failure B:
  Event publishes successfully
  DB business state ROLLBACK
  Worker executes an ungrounded command

Failure C:
  Provider captured funds
  Client times out, submits a new command
  Multiple charges created

Failure D:
  UPDATE state succeeds
  Audit insert fails and is ignored
  No evidence for a sensitive change
```

### 12.2. Protective Pattern: Local Transaction + Outbox

```sql
BEGIN;

UPDATE access_grants
SET role = :new_role,
    version = version + 1
WHERE id = :grant_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;

-- Application must verify exactly one row updated
-- and that the authorization decision remains valid per contract.
INSERT INTO audit_outbox (
    event_id, event_type, actor_id,
    resource_id, tenant_id, outcome
)
VALUES (
    :event_id, 'iam.grant.changed', :verified_actor_id,
    :grant_id, :verified_tenant_id, 'COMMITTED'
);

COMMIT;
```

This is **illustrative SQL**, not runnable standalone: handle transactions, affected row counts, uniqueness/idempotency, and permission policies. If durable auditing is mandatory, an outbox insert failure must roll back the transaction. Publishers can retry outbox delivery post-commit; monitor lag/backlog and handle duplicates at consumers.

### 12.3. Beware of Rollbacks

**Code rollbacks** differ from **data, session, permission, and key rollbacks**. Never revive revoked tokens, canceled permissions, or compromised signing keys just to revert to an older service release. Often, **rolling forward** with a safe patch is preferable to restoring stale state/schemas.

## 13. Queue, Worker, and Event Failure Modes

Message brokers typically provide **at-least-once delivery** or technology-specific equivalents. Even with strong delivery guarantees, **business effects** still need idempotency, state guards, and valid evidence.

### 13.1. Consumer Matrix

| Case | Scenario | What to check |
|---|---|---|
| Duplicate delivery | Event E1 arrives twice | Never create a second side effect outside contract |
| Reordering | Event v7 arrives before v6 | Never overwrite newer resource state with older version |
| Stale authorization | Permissions revoked while job waits | Explicit reauthorization or grant TTL rules |
| Poison message | Payload consistently crashes workers | DLQ/quarantine, retry budgets, avoid blocking entire queue |
| Forged producer | Unauthorized service emits events | Broker/consumer checks emitter and event type |
| Schema mismatch | Old consumer ignores new security field | Missing scope never defaults to broad access |
| Lease timeout | Old worker continues after lease expiry | Fencing epochs, conditional state updates |
| Partial output | File written before job state updates | Reconciliation and idempotent publishing |

**Never treat `event_id` as sufficient proof of authorization.** It helps deduplicate an event, yet proves neither producer authority nor that a business command wasn't re-emitted under a fresh ID.

### 13.2. Job State Machine

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> REJECTED: Authn/Authz invalid
    SUBMITTED --> QUEUED: Persisted intent
    QUEUED --> RUNNING: Valid lease
    RUNNING --> VALIDATING: Worker reports output
    RUNNING --> UNKNOWN: Side effect not confirmed
    RUNNING --> FAILED: Verified failure
    VALIDATING --> COMPLETED: Authoritative validation
    VALIDATING --> FAILED: Invalid output
    UNKNOWN --> COMPLETED: Reconciled success
    UNKNOWN --> FAILED: Reconciled failure
    FAILED --> QUEUED: Policy-bounded retry
    COMPLETED --> [*]
    REJECTED --> [*]
```

This diagram illustrates the idea. Define which states permit retries, lease validity, confirmation sources, audits, and business-forbidden transitions.

## 14. Network, DNS, and Infrastructure Failure Modes

### 14.1. Faults to Review

- DNS returns wrong addresses, expires TTLs, slows down, or stops resolving.
- Reverse proxies promote untrusted headers into authoritative metadata.
- TLS handshakes fail or certificates expire.
- Service mesh loses control plane and applies stale rules or drops enforcement.
- NetworkPolicy is unenforced due to unexpected CNI/config behavior.
- A node/region loses connectivity to IdP/PDP, audits, secret stores, or DB primary.
- Clock skew mis-evaluates token, certificate, signed URL, and event timestamps.
- Connection pools saturate; multi-layer retries amplify into retry storms.
- Resource exhaustion tempts operators to toggle bypasses to restore performance.

### 14.2. Network Defaults Should Be Proven at Enforcement Layers

| Control | Desired default | How to verify |
|---|---|---|
| Service egress | Strictly necessary destinations only | Probe unauthorized connections to metadata/internal/Internet |
| Ingress | Authorized workloads/clients only | Test actual gateways, meshes, and network policies |
| TLS | Valid trust chains and hostnames only | Negative tests for bad certs, expired certs, hostname mismatches |
| Proxy headers | Trust headers only from configured proxies | Send spoofed `X-Forwarded-*` from clients |
| Service credentials | Dedicated identity/permissions per workload | IAM/RBAC audits and out-of-scope action probes |
| Control plane config | Reviewed and audited changes | Test version drift, rollbacks, and approvals |

A `NetworkPolicy` manifest existing does not prove traffic is blocked. Understand platform/CNI default behavior and test live paths; for sensitive functions, pair at least two appropriate independent protective layers.

## 15. Sensitive Data, Logging, and Error Messages

Error handling frequently captures far more data than normal execution. An exception can embed SQL literals, password-reset URLs, raw headers, file contents, cookies, or partner data.

### 15.1. Review Questions

1. What are the default behaviors of loggers, APM SDKs, and error trackers on exceptions?
2. Are field allowlists enforced, or are entire requests/responses serialized?
3. Do traces/baggage carry emails, bearer tokens, or user objects across services?
4. Do SQL query logs print sensitive bind-parameter values?
5. Do alerts sent to tickets/emails/chat include raw stack traces or customer data?
6. Are application logs, audits, security incident logs, and personal data separated by access controls?
7. When loggers or collectors fail, is there a fallback dumping everything to stdout?
8. Do retention, backups, exports, and telemetry access rights match data classifications?

### 15.2. Safer Structured Logs

```json
{
  "event": "authorization.check.failed",
  "service": "billing-api",
  "action": "refund.create",
  "outcome": "INDETERMINATE",
  "cause_code": "POLICY_TIMEOUT",
  "route_template": "/refunds",
  "correlation_id": "corr-402",
  "duration_ms": 2050
}
```

You do not need raw JWTs, card numbers, payment tokens, or full request bodies to learn that the PDP timed out. For mandatory audits, use dedicated schemas protecting actor, resource, and decision; diagnostic logs do not replace audit trails.

## 16. Availability and Security Must Be Balanced by Rule

An ill-designed fail-safe choice can cause prolonged outages, incentivizing teams to **turn off all protections during incidents**. Rather than merely writing "fail closed," design pre-approved degraded modes.

### 16.1. Risk-Based Behavior Matrix

| Action | When PDP/IdP is unavailable | Operational option |
|---|---|---|
| Read public documents | Continue from verified sources | Integrity-checked, TTL-bounded cache; no private rights needed |
| Read personal data | Do not grant access without required authorization basis | Report unavailable, bound fallbacks |
| Change email/payout account | Do not execute | Defer and restore dependency |
| Grant/revoke admin permissions | Never auto-Permit | Conditional, audited JIT/break-glass paths if designed |
| Export sensitive datasets | Do not generate/publish files without guards | Durably queue valid requests, re-check later |
| Operational metrics/dashboards | Temporary sampling/metric drops acceptable | Bounded buffering/dropping; keep mandatory audits |
| Public batch reports | Defer or run on public data only | Resource limits, never query out-of-scope data |

**Never assume "stale caches work for all actions."** Stale-data safety depends on risk level, active permissions, revocation windows, and cache integrity.

### 16.2. Shedding Load Does Not Mean Dropping Controls

Under overload, preferred options include:

- Pausing non-essential tasks or massive data exports;
- Enforcing quotas, backpressure, concurrency limits, and deadlines;
- Returning `429` or `503` with clear guidance;
- Maintaining sessions and read-only features that satisfy safety checks;
- Keeping authorized, audited administrative recovery paths open.

Never prioritize `skipAuthorization` as an early-recovery shortcut. A system regaining latency by allowing unauthorized access **fails secure resilience objectives**.

## 17. Default and Failure Mode Review Process

A practical workflow divides into eight steps.

### Step 1 — Enumerate Assets and Actions

What deserves protection: identities, sessions, permissions, keys, sensitive data, finances, control planes, backups, audits. For each asset, describe create/read/update/delete/share/recover actions and required permissions.

### Step 2 — Identify Trust Boundaries and Authorities

Draw data flows and mark **where the authority lives** for actors, resource state, tenants, policy decisions, transaction commits, and external outcomes. Never let different services guess what a missing field means.

### Step 3 — Inventory Defaults

Fill in: defaults on missing config, empty/null values, malformed schemas, missing permission grants, cache misses, config version mismatches, SDK default upgrades, and process restarts.

### Step 4 — Analyze Failure Modes per Edge

Along every data-flow edge, probe: unavailable, timeout, delayed response, duplicate, reordered, stale, malformed, unauthorized, overload, partial commit, and recovery. Map impacts to assets, not just HTTP statuses.

### Step 5 — Define Responses and Accountability

Specify what **denies**, what **retries**, what **may stay stale**, what stays **pending**, what must **compensate**, and who owns `unknown` outcomes. Never leave developers to improvise catch-alls.

### Step 6 — Lock Down Verification Evidence

Test not only responses, but DB versions, object access, audits, messages, payment provider references, state machines, and final permissions. Run positive/negative/fault/concurrency tests per risk.

### Step 7 — Review Rollout, Failover, and Rollback

Describe behavior across mixed versions, regional traffic shifts, and old-data restores. Ensure security floors hold and canceled permissions/tokens/keys never resurrect.

### Step 8 — Record Decisions and Manage Residual Risks

Reviews record owners, severity ratings, unverified assumptions, no-go conditions, runbooks, and remediation deadlines. Never stamp "approved" merely because a meeting occurred.

### 17.1. Quick-Fill Review Table

| Field | Question |
|---|---|
| Component/action | Which component executes and which operation carries risk? |
| Input/default | Which fields can be missing, empty, null, stale, or version-mismatched? |
| Dependencies | Which IdP, PDP, DB, queue, provider, or config store is involved? |
| Failure triggers | Timeout, outage, crash, retry, concurrent update, malformed? |
| Asset/impact | Which data/permissions/money/availability are impacted? |
| Invariant | Which condition **must keep holding**? |
| Expected response | Deny, unavailable, retry, pending, compensate, quarantine? |
| Evidence/tests | Verification against which authoritative source? |
| Owner/alerts | Who gets notified and how do they respond on violations? |
| Residual risk | What still cannot be guaranteed absolutely? |

## 18. Full Example: Sensitive Data Export via Async Worker

**Context:** a multi-tenant SaaS app exposes `POST /exports`. Users select datasets; the system checks permissions and risk-based step-up authentication. Once permitted, a worker generates a CSV in a private object store; users download files through an authorized, expiring path.

### 18.1. Happy Path Is Not Enough

```text
1. Valid user logs in.
2. API checks report.export (Permit).
3. Job is created.
4. Worker builds file.
5. User downloads file.
```

This path skips critical questions: what if `tenant_id` is missing? What if the PDP times out? What if roles are revoked while the job waits? What if the worker writes the file then crashes? What if a signed URL is issued before download? What if auditing fails? What if the browser retries?

### 18.2. Default Review Table

| Decision point | Default to protect |
|---|---|
| Tenant/dataset selection | Tenant derived from principal/ownership; unknown dataset → deny |
| Column selection | Allowed columns only; sensitive columns never auto-added |
| Step-up requirement | Missing verification proof → do not release data |
| File sharing | Private; download scoped to principal with bounded TTL |
| Job TTL and size | Deadlines, row/byte limits, and quotas enforced |
| Storage egress | Never let workers push files to client-chosen URLs |
| Auditing | Commit/export/download events per contract; never sample mandatory audits |
| Errors/unknown | Never promote to Completed or Public |

### 18.3. Failure Mode Review Table

| Scenario | Risk | Expected behavior |
|---|---|---|
| PDP timeout before job creation | Permission bypass | Do not create job; return unavailable |
| Role revoked post-enqueue | Exporting data after losing access | Per policy, re-check prior to processing or publication |
| Message delivered twice | Two files/exports or double billing | Idempotent job/output publication |
| Worker crashes after writing temp file | Orphaned file or wrong public exposure | Quarantine, reconcile, never report Completed |
| Storage times out on write | Uncertain file state | Inspect object/version/digest and job state |
| File generated yet validator fails | Publishing unverified content | Do not publish |
| Signed URL issued yet unredeemed | False download audit | Distinguish link issuance from actual object access |
| Audit collector down | Missing trail | Durable outbox or halt mandatory actions per policy |
| Client retries after 202 | Duplicate jobs | Scoped idempotency key + DB uniqueness |
| Tenant A tries Tenant B's report | Data leak | Deny at API, worker, storage |
| Legacy API unaware of step-up field | Policy bypass | Security floor across versions |

### 18.4. Explicit API Behavior

```json
{
  "request_status": "ACCEPTED",
  "job_id": "job-91f",
  "artifact_status": "NOT_READY",
  "message_code": "EXPORT_QUEUED"
}
```

For failed or unverified jobs, responses must never claim `export completed`. When the PDP errors, return standardized error codes; never expose internal policy details or another tenant's data.

## 19. Pseudocode: Separating Permit, Deny, and Dependency Failures at the Write Boundary

```typescript
type ExportCreationResult =
  | { kind: "ACCEPTED"; jobId: string }
  | { kind: "DENIED"; messageCode: string }
  | { kind: "UNAVAILABLE"; messageCode: string }
  | { kind: "CONFLICT"; messageCode: string };

async function createExport(
  principal: VerifiedPrincipal,
  command: ValidatedExportCommand
): Promise<ExportCreationResult> {
  const report = await reportRepo.findByTenant({
    id: command.reportId,
    tenantId: principal.tenantId
  });
  if (!report) {
    return { kind: "DENIED", messageCode: "REPORT_NOT_ACCESSIBLE" };
  }

  const decision = await requireExportPermission(principal, report);
  if (decision.kind === "DENY") {
    return { kind: "DENIED", messageCode: "EXPORT_FORBIDDEN" };
  }
  if (decision.kind !== "PERMIT") {
    return {
      kind: "UNAVAILABLE",
      messageCode: "EXPORT_AUTHORIZATION_UNAVAILABLE"
    };
  }

  const stepUp = await verifyRequiredStepUp({
    principal, action: "reports.export", resource: report
  });
  if (!stepUp.satisfied) {
    return { kind: "DENIED", messageCode: "STEP_UP_REQUIRED" };
  }

  const result = await jobRepo.transaction(async (tx) => {
    // Idempotency: unique per principal, tenant, action and parameters.
    const existing = await tx.commands.findScoped(command);
    if (existing) return existing.result;

    // Recheck version/authorization-sensitive state near commit.
    const job = await tx.jobs.insertIfCurrent({
      actorId: principal.id,
      tenantId: principal.tenantId,
      reportId: report.id,
      reportVersion: report.version,
      filters: validateAuthorizedFilters(command.filters, report),
      state: "QUEUED"
    });
    if (!job) return { kind: "CONFLICT", messageCode: "STALE_REPORT" };
    await tx.outbox.insertRequiredAudit({
      type: "data.export.job_accepted",
      actorId: principal.id,
      tenantId: principal.tenantId,
      jobId: job.id
    });
    const accepted = { kind: "ACCEPTED", jobId: job.id };
    await tx.commands.storeScopedResult(command, accepted);
    return accepted;
  });

  return result;
}
```

This snippet is **illustrative pseudocode**, not a complete implementation: handle DB/IdP/PDP exceptions, uniqueness/transaction isolation, last-moment revocation right before side effects, field-level permissions, rate limits, full auditing, and outcome representation when connections drop post-commit. Its goal is showing reviewers that **the Permit path must be explicit and committed results authoritative**, never letting a catch-all substitute `true` for a decision.

## 20. Designing Fault Injection Without Triggering Production Incidents

**Fault injection** actively simulates failures to verify the system responds safely. It requires appropriate environments, dummy data, quotas, and approved scopes. Never cut off all of production's IdP or choke a real DB without operational planning and guardrails.

### 20.1. Fault Types to Inject

| Layer | Simulated fault | Verification |
|---|---|---|
| Policy | PDP timeout, 500, malformed response | Never grant privileges without Permit |
| Authn | Expired token, wrong audience, JWKS unavailable | Never skip signature/trust checks |
| Data | Missing record, null tenant, stale version | Never leak data or commit invalid state |
| Network | Latency, packet drop, connection reset, DNS failure | Retry budgets and deadlines behave properly |
| Queue | Duplicates, reordering, delayed delivery | Idempotency, state guards, and audits |
| DB | Deadlocks, rollbacks, lost ack post-commit | No false success reports or duplicate effects |
| Provider | Timeout after side effect | Reconciliation, no double charges |
| Cache | Stale Permit, cache unavailable | Never grant stale rights violating policy |
| Observability | Collector down, redaction failure markers | Never log secrets; mandatory audits preserved |
| Storage | Partial write, permission denied, missing object | Never make unverified artifacts public |
| Config | Missing flag, invalid enum, version drift | Safe defaults and alerts |
| DR | Failover onto old permissions/sessions | Never resurrect revoked items |

### 20.2. Tests Must Observe Actual Effects, Not Only HTTP Codes

For every fault, capture evidence across:

- **Responses:** status, error codes, messages, and result types.
- **Database:** state, row versions, tenants, committed transaction counts.
- **Queues/outboxes:** event IDs, deliveries, backlogs, retries, and deduplication.
- **Object storage:** file existence, downloadability, ACLs, TTLs, and content types.
- **External providers:** references and real business effect counts.
- **Audits:** actor, action, resource, decision, outcome, gaps, and retention.
- **Observability:** alerts, policy mismatches, overload signals, and sensitive-data checks.

A test **FAILS** if the API returns `403` yet the DB already modified the object before noticing missing permissions.

## 21. Comprehensive Design Review Test Matrix

| Test case | Trigger | Safe expectation |
|---|---|---|
| Undeclared auth endpoint | Call new route missing middleware | Does not default to public |
| Missing credentials | Call private API anonymously | Denied |
| Wrong audience/issuer | Validly signed token for another target | Rejected |
| IdP/JWKS outage | Cannot fetch new keys | Never skips signature/trust checks |
| Revoked session | Old token/cookie after logout/revocation | Grants no privileges |
| Missing policy | No rule for new action | Deny or unavailable, never Permit |
| PDP timeout | Policy evaluation times out | Sensitive actions do not execute |
| Malformed policy | PDP returns invalid schema response | Never guesses Permit |
| Null/unknown role | Principal lacks valid role | Never defaults to admin |
| Missing tenant | Record lacks tenant owner | Never treated as public |
| Client-spoofed scope | Body/header claims another tenant | Authoritative tenant unchanged |
| Empty data filter | Query sent with no filters | Never returns all other tenants |
| Version-mismatched serializer | Response includes new fields | Leaks no private data |
| Default share | User picks no recipient | Private, no public link |
| Secret manager down | Cannot issue service credentials | Never uses hard-coded secrets |
| Invalid TLS/cert | Mismatched/expired cert | Never disables verification |
| Missing NetworkPolicy | Pod/worker lacks expected policy | Deployment rejected or protected by tested sibling layer |
| Missing feature flag | Config service errors | Never enables bypass path |
| Stale Permit | Role revoked while cache still warm | Grants no rights violating freshness policy |
| Replica lag | Stale privileges appear post-failover | Never revives revoked privileges |
| DB conflict | Two requests mutate same resource | Never commits illegal transitions |
| Audit outbox failure | Admin action commits while outbox fails | Transaction rolls back / blocked per policy |
| Broker duplicate | Job/event delivered twice | No double business effects |
| Reordered messages | Older-version event arrives later | Never overwrites newer state |
| Stale worker lease | Lease expires, worker reports completion | Rejects invalid results |
| Provider timeout | Processed yet response lost | UNKNOWN/PENDING and reconciliation |
| Client retry | Job creation request resent | Scoped idempotency blocks duplicates |
| Validation service down | Scanner/validator unavailable | Never publishes unverified files |
| Storage permission error | File write fails | Never reports Published |
| Log exception | Error embeds dummy marker token | Marker never leaks to logs/traces/alerts |
| Collector outage | Telemetry fails to ship | Bounded buffer; never falls back to logging raw data |
| Rate limiter outage | Flood expensive requests | Not left unbounded per policy |
| Retry storm | Multiple layers retry on network faults | Budgets/backpressure contain load |
| Mixed versions | Some nodes run old policies/schemas | Security floor holds |
| Rollback | Old code runs post-IAM revocation | Never revives revoked permissions/sessions/keys |
| Happy path | Valid user with matching policies and states | Completes properly without undue blocks |

### 21.1. Test Prioritization

Not every system runs every test on every commit. Based on changes and threat models, prioritize:

1. **Mandatory/critical:** authn/authz bypasses, tenant isolation, key compromises, irreversible transactions, audits of privileged changes.
2. **High risk:** queue retries, data exports, sensitive storage, schema migrations, and permission caches.
3. **Change-driven:** framework defaults, networking, telemetry, availability, and UI.

If a critical test fails, **never cite a "95% test PASS rate" to justify shipping**. Fix it or obtain an authorized risk decision within organizational safety boundaries.

## 22. Design Review Record and Go/No-Go Decision

A useful review outcome answers **what was tested, which evidence passed, what remains unknown, and who is accountable**.

### 22.1. Decision Record Template

```yaml
# Illustrative report sample, not a production config.
design_review:
  topic: "Reviewing defaults and failure modes"
  system: "sensitive-report-export"
  owner: "data-platform"
  change: "move export processing to async workers"
  key_invariants:
    - "no unauthorized cross-tenant export"
    - "no export when required authorization is indeterminate"
    - "no duplicate business effect after retry"
    - "required audit evidence for export lifecycle"
  reviewed_defaults:
    - "private artifact visibility"
    - "bounded job TTL and quota"
    - "deny on missing tenant/policy"
  reviewed_failures:
    - "PDP unavailable"
    - "queue duplicate and reorder"
    - "provider or object store timeout"
    - "audit sink failure"
  evidence:
    - "cross-tenant negative tests"
    - "fault injection and idempotency tests"
    - "audit/outbox reconciliation"
  decision: "no-go-until-critical-tests-pass"
  residual_risks:
    - "monitor provider reconciliation latency"
```

### 22.2. Go Criteria

- Critical security invariants have passing evidence along both **normal and failure paths**.
- Unconfigured defaults are controlled and never grant broad access.
- Error/unknown states have clear behavior; users and systems never receive false confirmations.
- Retries, transactions, audits, and reconciliation fit the type of side effect.
- Rollout/canary has security guardrails and safe rollback/roll-forward plans.
- Operational privileges, secrets, logging, and incident recovery mechanisms are reviewed.

### 22.3. No-Go Criteria

- Any path permits over-privileged access when policy/identity fails.
- Any missing, null, or invalid config field opens admin rights, public objects, or cross-tenant access.
- Financial, IAM, or data-deletion actions can repeat after timeouts without protection.
- Mandatory audits are silently lost post-commit.
- Rollback/restore works only by reviving discarded credentials, sessions, or auth mechanisms.
- Any debug/logging fallback leaks credentials or sensitive data.
- High-consequence actions lack evidence of true state after partial failures.

## 23. Common Mistakes During Review

| Mistake | Why is it wrong? | Fix |
|---|---|---|
| Testing only the happy path | Misses error and unknown branches | Test negative/fault paths and real effects |
| "Always use 0/false as default" | A default can invert meaning by context | Define explicit semantics |
| Collapsing Deny and timeout into one state | Masks fault sources and creates erratic behavior | Separate Deny/Indeterminate/Unavailable |
| Ignoring SDK/framework config | Dependency defaults can change | Contract tests and runtime verification |
| "Having a cache is fine when PDP is down" | Stale Permits can grant access post-revocation | Freshness policies, epochs, and expiration |
| Infinite retries for reliability | DoS and duplicate side effects | Retry budgets, scoped idempotency |
| "HTTP 200 means transaction succeeded" | External steps may still be incomplete | Authoritative state and confirmation |
| "Rollback means restoring everything from an old snapshot" | Revives revoked permissions/keys/sessions | Separate security state from code rollbacks |
| Only logging a warning on audit errors | Sensitive commits lose evidence | Durable outbox / block per policy |
| Disabling security controls for uptime | Opens doors to unauthorized actions | Degrade per action type, fail safely |
| Testing one node is enough | Mixed versions or other regions differ in policies | Compatibility and failover tests |
| No owner for fallbacks | Temporary exceptions live forever | Owners, expirations, audits, and sunset plans |

## 24. Practice Exercise

**Context:** An enterprise management system offers an API to update document permissions. The API caches policies for 15 minutes, runs background export jobs, and stores files in a shared bucket. When the PDP fails, the backend falls back to older Permit results; when the broker is unavailable, the app returns 200 without persisting the job; when the audit sink fills up, code logs a warning and continues.

Tasks:

1. Write **four invariants** covering IAM, tenants, job state, and audits.
2. List dangerous **defaults** in the description, including cache TTL and bucket visibility.
3. Create a table of at least **six failure modes** with triggers, consequences, expected behavior, and evidence.
4. Propose clear API states for `Accepted`, `Committed`, `Pending`, and `Unknown`.
5. Design mitigations for Permit caching when roles or sessions are freshly revoked.
6. Propose persisting jobs and audits via transactions/outboxes, handling broker outages without false success reports.
7. Design three fault-injection tests and two multi-tenant tests checking both DB and object storage.
8. State **No-Go conditions** blocking deployment of the design.

**Solution hints:** use permission caches strictly within approved freshness/expiry limits; never let PDP errors mint new Permits. Persist jobs durably before returning "accepted"; publish outboxes post-commit. Artifacts default to private and downloads require authorization. Mandatory audits bind to critical transactions. When outcomes cannot be verified, use pending/unknown states and reconciliation rather than `success=true`.

## 25. Pre-Approval Architecture Checklist

- [ ] Assets, actors, actions, resources, tenants, and security invariants are defined.
- [ ] Data-flow/trust-boundary diagrams cover API, IdP/PDP, DB, cache, queue, vendors, audits, and control plane.
- [ ] All critical defaults are inventoried across code, schemas, policies, IaC, SDKs, configs, and UIs.
- [ ] Missing/null/empty/invalid/stale-version inputs and configs are tested.
- [ ] Private endpoints do not default to public; tokens verify issuer, audience, algorithm, and validity.
- [ ] No default admin roles or overly broad service accounts; missing policy fails without Permit.
- [ ] Tenant/resource ownership is never taken from self-declared body/headers; unowned records never default public.
- [ ] Schemas, serializers, and databases prevent mass assignment and sensitive field leaks.
- [ ] Storage defaults to private; share links, downloads, and exports enforce scope/TTL/authorization.
- [ ] Feature flags cannot disable security invariants and changes are audited.
- [ ] Secret/TLS/certificate failures never fall back to hard-coded credentials or skip verification.
- [ ] Decisions distinguish Permit, Deny, Indeterminate, and Unavailable; sensitive actions halt without Permit.
- [ ] Caches match each action's scope, policy version/freshness, and revocation behavior.
- [ ] Contracts cover retries, duplicates, reordering, leases, timeouts, unknown provider states, and partial commits.
- [ ] Transactions/outboxes/idempotency and durable audits are tested on side-effect paths.
- [ ] When scanners, validators, or PDPs fail, sensitive data is never auto-published.
- [ ] Logging/tracing/error reporting omit raw tokens, secrets, passwords, or excessive data.
- [ ] Service degradation follows approved risk tiers; never drop authn/authz to restore uptime.
- [ ] Resource limits, deadlines, retry budgets, rate limits, and backpressure contain cascading faults.
- [ ] Security guardrails cover canaries, failovers, mixed versions, and rollbacks.
- [ ] Restores/rollbacks never revive removed permissions, sessions, keys, or configs.
- [ ] Testing spans positive, negative, fault-injection, concurrency, multi-tenant, and end-to-end oracles.
- [ ] All unresolved No-Go items block release; residual risks have owners, deadlines, and action plans.
- [ ] Incident runbooks and real evidence verify default/failure behaviors match design.

## Key Takeaways

**Reviewing defaults and failure modes** tests a design when **information is incomplete, dependencies are unavailable, or complete happy paths fail**. Secure defaults must be enforced by the system itself rather than hoping users or operators choose safely. Distinguish **Deny from Unknown**, **Accepted from Committed**, **timeout from verified failure**, and **code rollback from security-state rollback**. Only when every action has explicit invariants, failure behaviors, recovery paths, and verification evidence does the architecture uphold **least privilege, defense in depth, trust boundaries, and correctness even under failure**.
