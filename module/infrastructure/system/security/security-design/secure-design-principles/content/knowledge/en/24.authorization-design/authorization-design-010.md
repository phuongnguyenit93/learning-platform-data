# Caching Authorization Decisions

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **caching authorization decisions** is, and how it differs from data caching, identity caching, policy caching, and query-result caching.
2. Describe boundaries between the **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Information Point (PIP)**, **policy administration**, and the cache layer.
3. Analyze when **PERMIT**, **DENY**, **NOT_APPLICABLE**, and **INDETERMINATE** may be cached; explain why a decision valid in the past is not automatically valid in the current request.
4. Design cache keys and validity checks incorporating **principal, tenant, action, resource, policy/grant/ACL versions, audience, session, and risk context**.
5. Choose TTLs, invalidation, and consistency levels matching **revocation SLAs**, resource sensitivity, context freshness, and system capacity.
6. Prevent **cross-tenant authorization leakage, stale PERMIT, confused deputy, BOLA/IDOR, TOCTOU, privilege expansion on PDP/cache failures, and cache poisoning**.
7. Evaluate limits of Redis, local caches, distributed caches, cache stampedes, eventual consistency, clock skew, failovers, and multi-region permission updates.
8. Apply Python examples, negative unit tests, conditional SQL, test matrices, ADRs, and checklists to prove designs before deployment.

## 1. Why Cache Authorization Decisions?

A SaaS platform exposes an API listing invoices. On every request, the backend typically must:

1. Authenticate the session or access token.
2. Determine the user, tenant, roles, and extra authentication conditions.
3. Load metadata for the invoice or resource set.
4. Query the policy engine on whether the subject may perform this action.
5. Only when allowed, read/return data and execute appropriate side effects.

If the Policy Decision Point must look up roles, groups, ACLs, tenant memberships, resource states, and policies across multiple services, evaluation adds latency. Some apps cache the outcome:

```python
if authorization_cache.get((user_id, invoice_id)):
    return invoice_repository.get(invoice_id)
```

This snippet is short yet **insecure**. It lacks action, tenant, login session, policy version, resource state, expiration, and decision provenance. An old permission can outlive revocation; a result intended for `invoice:read` can be misused for `invoice:export`.

> **Invariant:** A cache hit **may replace a fresh policy evaluation only** within bounds explicitly allowed by policy, under conditions **still provably valid**. Whenever decision validity cannot be proven, do not permit access.

This lesson belongs to the **Authorization design** chapter of *Secure Design Principles*. The focus is not raw speed, but preserving **least privilege, complete mediation, secure defaults, defense in depth, and fail-secure behavior** when introducing a stateful layer that can go stale.

### 1.1. Revocation Example

At 09:00, user `alice` is permitted `invoice:read` in tenant A. The PDP returns `PERMIT`, and the app caches it for 30 minutes.

At 09:01, an admin removes Alice from the accountants group. If a request at 09:02 hits the **cached PERMIT** without invalidation or validity checks, the system keeps returning data despite revoked rights.

For public-data reads, a few seconds of lag may be acceptable per policy. For bulk PII exports, payment approvals, or IAM edits, that delay can be **unacceptable**. Thus **there is no universal safe TTL for all actions**.

### 1.2. Caches Must Accelerate, Never Mint Authority

An authorization system may use caches as **conditional copies**, never independent decision authorities. Answer:

- Who issued the original decision and under which policy version?
- Which **exact actor, action, object, and tenant** can reuse a cache entry?
- Can decision inputs change within the TTL?
- Is there an authoritative **revision/epoch** or guaranteed invalidation mechanism?
- When dependencies disconnect, how far may stale decisions be used?
- Can you prove a denied request **causes zero side effects** in DB, queues, storage, and external APIs?

## 2. Separating Cache Types Related to Identity and Authorization

| Cache Type | Contents | Primary Risk | Safeguards |
|---|---|---|---|
| **Authentication/session cache** | Active sessions, token introspection, device state | Revoked session remains accepted | Session epoch, expiry, token revocation, issuer policy |
| **Identity/attribute cache** | Groups, roles, tenant memberships, assurance | Stale attributes cause PDP to grant wrongly | Attribute versions, freshness, source authority |
| **Policy bundle cache** | PDP rules/logic | Stale rules after policy update | Signed/versioned policies, atomic rollouts, rollback controls |
| **Authorization decision cache** | PERMIT/DENY per subject/action/resource/context | Stale PERMIT, key collisions, cross-tenant leaks | Exact keys, bounded validity, revocation/versioning |
| **Resource metadata cache** | Owner, tenant, ACL, classification, status | Object changes owner/status yet metadata stays stale | Resource/ACL revisions, transactions, query scopes |
| **Response/data cache** | Returned invoice/report bodies | Returning stale data or another user's content despite right policy | Scoped cache variation, pre-release authz, invalidation |
| **Capability/token cache** | Delegated bearers, signed URLs, STS tokens | Replay or continued use after revocation | Audience, scope, TTL, sender constraints, revocation |
| **Negative lookup cache** | Nonexistent resource, non-membership | Newly granted rights/resources stay invisible | Short TTL, scoping, invalidation, error separation |

**Caching decisions properly while ignoring response caches is not enough.** For example, a revoked user might still download documents using an unexpired **signed URL**; the PERMIT vanished from Redis while the bearer URL stays active.

## 3. PEP, PDP, PIP, and Cache Architecture

### 3.1. Roles

- **PEP — Policy Enforcement Point:** **blocks or allows** requests/side effects. May live in APIs, services, query boundaries, or data services.
- **PDP — Policy Decision Point:** evaluates rights from policy, actor, action, resource, and context.
- **PIP — Policy Information Point:** supplies attributes, memberships, ACLs, resource states, and decision facts.
- **PAP/policy authority:** administers, publishes, edits, and versions policies/grants.
- **Decision cache:** holds copies of decisions alongside **version evidence and expiration**; never creates new PERMITs.
- **Audit/observability:** records who decided, validity, cache source/hits, permission changes, and side effects.

```mermaid
flowchart LR
    U["Client / workload"] --> API["API adapter: authn"]
    API --> PEP["PEP / use case"]
    PEP --> M["Resource metadata + tenant scope"]
    PEP --> V["Authoritative versions / revocation state"]
    PEP --> C[("Scoped decision cache")]
    C -->|"Valid exact PERMIT"| PEP
    C -. "Miss / expired / invalid" .-> PDP["PDP"]
    PEP --> PDP
    PDP --> PIP["Identity / ACL / policy attributes"]
    PAP["Policy/grant authority"] --> PIP
    PAP --> V
    PDP --> C
    PEP -->|"Permit + transaction guard"| D[("DB / resource server")]
    PEP -->|"DENY/UNAVAILABLE"| X["No sensitive side effect"]
    PEP --> A[("Audit / metrics")]
```

**Arrows show logical flow, not a rigid call order for every system.** A cache inside the PDP may not see actors directly; PDP and PIP may be merged. Regardless of topology, **the PEP must enforce** outcomes and data/DB layers should enforce independent privilege limits where suitable.

### 3.2. Does "Check Permission on Every Access" Conflict with Caching?

**Complete mediation** demands every resource access path pass through controls. It **does not strictly require** a networked PDP call on every request if caching is a **provably valid component** of the decision mechanism.

However, an app bypassing the PEP and reading `can_read=true` straight from Redis fails complete mediation. The PEP must:

1. Establish current request/identity/context.
2. Verify the exact cache entry remains valid per policy.
3. Return PERMIT or re-evaluate via the PDP.
4. Block the action whenever valid PERMIT proof is absent.
5. Maintain resource/DB guards where side effects occur.

### 3.3. Where Can Caches Live?

| Location | Strengths | Risks |
|---|---|---|
| **Request-scope memoization** | Avoids repeating checks within one request; easy age bounds | Reusing after context/resource mutates mid-request |
| **In-process TTL cache** | Low latency, zero extra network hops | Replicas out of sync, hard revocation, lost on restart |
| **Shared Redis/cache service** | Shared across replicas, atomic primitives | Replication, failover, namespaces, ACLs, outages, cache poisoning |
| **Inside PDP** | Policy engine controls keys and versions | PEP may not know freshness; policy/attribute updates may lag |
| **At edge/gateway** | Offloads backend services | Lacks object state, backend bypasses, conflating coarse roles with data rights |
| **Database-side policy/query** | Close to data, transactional atomicity | Needs right DB roles/RLS; some dynamic policies live off-DB |

A role filter at the gateway can offload traffic yet **never replaces** object authorization at the data service.

## 4. Security Contract of a Cached Decision

A decision entry needs explicit semantics such as:

```json
{
  "decision": "PERMIT",
  "subject": "user-42",
  "tenant": "tenant-a",
  "action": "invoice:read_summary",
  "resource": "invoice-17",
  "audience": "invoice-api",
  "policy_revision": 81,
  "subject_grants_revision": 12,
  "tenant_acl_revision": 7,
  "resource_acl_revision": 19,
  "session_generation": 4,
  "context_digest": "authenticated-context-fingerprint",
  "issued_at": "2026-12-03T09:00:00Z",
  "expires_at": "2026-12-03T09:00:20Z",
  "decision_source": "policy-service"
}
```

This is an **illustrative model**, not a standard token format. `context_digest` must come from verified context, not client-supplied strings. Serializing decisions to Redis also needs anti-tampering and restricted access controls.

### 4.1. Critical Components

| Component | Rationale |
|---|---|
| **Subject/actor** | Rights belong to specific principals, never shared by role name alone |
| **Session/credential generation** | Same user with revoked session or differing assurance level |
| **Tenant** | Never reuse tenant A's PERMIT in tenant B |
| **Action** | `read` permission must not turn into `export`, `approve`, or `write` |
| **Resource ID + scope** | Same role does not apply to every invoice |
| **Resource owner/classification/state/ACL revision** | Resource facts can change after caching |
| **Policy revision** | Rule changes invalidate stale decisions |
| **Membership/subject revision** | Role/group changes, tenant membership, account locks, grant revocations |
| **Audience/workload** | `invoice-api` decisions must never apply to `admin-api` |
| **Dynamic context** | IP/risk score, assurance, time windows, devices, purposes |
| **Issued-at / expiry** | Bounds the reuse window |
| **Decision type** | Never conflate DENY, UNKNOWN, NOT_APPLICABLE, UNAVAILABLE |

A cache key omitting **any attribute capable of flipping the policy outcome** risks applying the wrong decision.

### 4.2. Key Naming and Hashing

Logical structure:

```text
authz:v3:
  environment=<prod>
  audience=<invoice-api>
  subject=<user-42>
  session_generation=<4>
  tenant=<tenant-a>
  action=<invoice:read_summary>
  resource=<invoice-17>
  policy_revision=<81>
  subject_grants_revision=<12>
  tenant_acl_revision=<7>
  resource_acl_revision=<19>
  context_digest=<...>
```

In practice, canonical structures can be serialized and hashed to keep keys compact. **Hashing is not authorization**, nor does it stop malicious inputs if keys are built from unverified context. Avoid placing raw bearer tokens or session cookies in cache keys, as keys can surface in logs and Redis dumps.

### 4.3. Context Fields Must Never Be Self-Asserted

Client-supplied `tenant_id`, `is_admin`, `verified_device`, `support_grant`, `policy_revision`, or `actor_id` carry no authority. Pull them from verified identity adapters, object repositories, policy authorities, and verified state sources.

```python
# ANTI-PATTERN: client-chosen inputs form the entire cache key.
key = (request.json["user"], request.json["tenant"], resource_id)
if cache.get(key) == "ALLOW":
    return export_all_invoices()
```

Attackers can pick arbitrary identities/tenants, and `export` is omitted from the key. Checking a cache cannot make forged inputs trustworthy.

## 5. PERMIT, DENY, INDETERMINATE, and NOT_APPLICABLE

### 5.1. Only PERMIT Opens Access

A PDP may return:

- **PERMIT:** policy applies and permits the action in the evaluated context.
- **DENY:** explicit grounds to deny.
- **NOT_APPLICABLE:** evaluated policy does not apply; not PERMIT.
- **INDETERMINATE:** missing facts or unable to evaluate policy.
- **UNAVAILABLE:** policy service or attribute source unreachable; may be a separate error depending on implementation.

The PEP must distinguish these internally even if external error responses look similar. **Without a valid PERMIT → execute zero sensitive actions.**

### 5.2. Should DENY Be Cached?

Possibly, given an explicit contract:

| Result | When Caching Helps | Risk |
|---|---|---|
| **PERMIT** | Low-risk reads, stable context, sound TTL/revocation | **Stale allow** after revocation/owner/policy change |
| **DENY** | Offloads repeated unauthorized requests | **Stale deny** right after rights are granted; lockout/DoS |
| **NOT_APPLICABLE** | Internal PDP optimization when combining policies | Must never be mistaken for PERMIT by PEP |
| **INDETERMINATE** | Short error caching may curb load spikes | Turning it into default allow is a vulnerability |
| **UNAVAILABLE** | Circuit-breaker/health state, never a grant | Failure misread as permission |

In this lesson's practical code, **only PERMIT is cached for low-risk actions**, skipping DENY caches to keep semantics simple to verify. Other systems may cache DENY very briefly when products need it and invalidation is in place.

### 5.3. Negative Caching Can Hide Newly Granted Access

Alice lacks read permission on `invoice-17` at 09:00; PDP returns DENY. Admin grants Alice access at 09:01, yet a 30-minute DENY cache keeps blocking her. This is primarily a functional/availability issue, though harmful during urgent incidents too.

Never avoid stale DENY by **converting stale DENY into ALLOW** when the PDP fails. Address it via short TTLs, invalidation, and versioning requiring re-evaluation.

## 6. TTL Cannot Stand Alone

Suppose a cache uses a fixed 10-minute TTL while policy demands revocation take effect within 30 seconds. Without reliable invalidation and verifier revision checks, the design **violates the SLA**.

### 6.1. Bounds to Minimize Across

A cached PERMIT must never outlive:

1. Maximum TTL for the action/risk class.
2. Verified session/access token expiration.
3. Delegated grant/JIT access or step-up expiration.
4. Resource capability/policy validity window.
5. Maximum freshness age of attributes driving the decision.
6. Recheck deadline per revocation SLA and action policy.

Conceptual formula:

\[
t_{\mathrm{expire}} =
\min(t_{\mathrm{issued}} + \mathrm{TTL}_{\mathrm{risk}},
t_{\mathrm{session}},
t_{\mathrm{grant}},
t_{\mathrm{policy}},
t_{\mathrm{context}})
\]

**Only defined, reliably sourced bounds may be used.** If a mandatory bound is unknown, never substitute "infinite" to cache anyway.

### 6.2. TTL and Revocation Events

Systems may emit `RoleRevoked` events to purge cache entries. That is a strong optimization, yet verify:

- Who emits the event and when **relative to committing the role change**?
- Can events be lost, delayed, duplicated, or reordered?
- How does every Pod/region receive events and execute invalidation?
- If the cache service is down during invalidation, do stale entries survive?
- Is there a **revision/epoch** fallback blocking stale PERMITs even when events drop?
- From which **authoritative timestamp** is the revocation SLA measured?

Never claim "instant revocation" merely for publishing an event to a broker without proving end-to-end propagation.

### 6.3. Revocation SLAs Are Design Constraints

Suppose policy requires support privileges to be revoked within 10 seconds. A 60-second PERMIT cache **cannot meet this via TTL alone**. Either cut TTL well below the bound or verify versions/revocations against a consistent source before honoring cached PERMITs, with measurements and alerts.

**High-privilege cases:** for `iam:grant_admin`, `payment:approve`, and `secrets:export`, fresh evaluation at action time or ultra-short decisions backed by commit-time guards are usually required; never apply broad latency-driven TTLs.

### 6.4. Time-of-Check/Time-of-Use Still Exists

Even with live PDP calls, permissions can change **after PERMIT yet before DB commit**. Caching widens this window, though removing caches alone does not eliminate TOCTOU.

Operations with side effects need transactions, row versioning, tenant/owner guards, state checks, and explicit commit-time policy/revocation semantics.

## 7. Object, Tenant, and Sensitive-Data Permissions

Keying caches by `role=accountant` or `user_id` alone fails **object authorization**.

### 7.1. Tenant Isolation

Alice belongs to tenant A and tenant B with different rights in each. If the key is just `(alice, invoice:read)`, a PERMIT in A can bleed into B.

```text
ALICE / tenant A / invoice-1 / invoice:read => PERMIT
ALICE / tenant B / invoice-2 / invoice:read => DENY
```

Every decision component must scope by **current tenant and real resource**, never merely client-asserted tenant headers. Verify resource tenant from server sources and real data.

### 7.2. IDOR/BOLA

An attacker learns `invoice-2`'s ID from another tenant. If the backend looks up cache by `resource_type=invoice` instead of `resource_id` and owner, permissions apply too broadly. That is **Broken Object Level Authorization** even with a valid JWT.

### 7.3. Field-Level Permissions

`invoice:read_summary` does not grant viewing bank account numbers, internal notes, or full exports. If the same endpoint accepts `fields=all`, requested fields are part of **authorization context**—or better, use distinct actions/projections.

### 7.4. Returned Data Can Have a Different TTL Than Permissions

After a cached PERMIT, response caches holding Alice's full invoice may linger in CDNs or signed storage URLs. Revoking permissions does not auto-delete previously issued capabilities. Designing an **authorization decision cache** requires reviewing **response caches, object storage URLs, browser caches, and CDNs** together.

## 8. Dynamic Context and Risk-Adaptive Authorization

A policy can depend on:

- Session MFA/step-up level.
- Trusted device posture, session age, sign-in risk.
- IP/ASN/network location or deployment region under dedicated policy.
- Business hours, break-glass windows, incident modes.
- Legal holds, classifications, owners, and record statuses.
- Delegation grants, tickets/approvals, separation of duties.
- Transaction limits, quotas, and prior action states.

**Never cache PERMIT while dropping these variables from keys/validity.**

### 8.1. Unstable Context → Avoid Shared Caches

A policy "allow refunds below limit when user completed step-up within 2 minutes and did not create the transaction" does not fit a 5-minute role-keyed cache.

Options:

- Skip decision caching for that action.
- Memoize only within a single request using a trusted snapshot, rechecking at commit.
- Cache **stable attributes** while evaluating dynamic conditions against fresh authority.
- Use versioned policies/results with ultra-short validity if provably sound.

### 8.2. Never Put Raw PII/Secrets into Cache Keys

Even when context varies, never put raw access tokens, passwords, unnecessary full IPs, card numbers, or signed URLs in keys. A **context fingerprint** built from verified, normalized attributes works, provided collisions, missing fields, and policy distinctions are preserved.

### 8.3. Revocation and Assurance

A user re-authenticating with MFA may earn PERMIT for export; the same user in an older non-MFA session must not share that cache entry. Bind verified **authentication context/session generation/assurance**. Changes in session/capability must never bleed into new permissions.

## 9. Policy Versions, Grant Versions, and Resource Revisions

### 9.1. Why `policy_version` Alone Is Insufficient

Policy rules might stay unchanged while:

- Alice is removed from the accountant group.
- Tenant swaps administrators.
- Invoice ownership transfers to another user.
- Object-level ACLs change.
- Support delegation grants are revoked.
- Sessions are locked.

If keys include only `policy_version`, attribute mutations in the **PIP** still make cached PERMITs wrong.

### 9.2. Version/Epoch Model

An architecture may maintain:

| Watermark | Increments When | Managed By |
|---|---|---|
| `policy_revision` | Authoritative rules/policy bundles change | Policy authority/PAP |
| `subject_grants_version` | User roles, groups, tenant memberships, grants/revokes change | Identity/grant authority |
| `tenant_acl_version` | Tenant-wide permissions change | Tenant ACL authority |
| `resource_acl_version` | Relevant owner, ACL, classification, or state changes | Resource authority/DB |
| `session_generation` | Session/step-up/revocation state changes | Authentication/session authority |
| `workload_policy_version` | Service-to-service IAM/policies change | Workload IAM/control plane |
| `context_digest` | Relevant dynamic attributes change | Trusted context builder |

**Not every system needs all seven watermarks.** This decomposition helps audit dependencies and clarify authoritative sources.

### 9.3. Versions Must Come from Trusted Sources

If a request sends `policy_revision=81` when current is 82, never trust 81 to hit old caches. If a local cache missed a revocation event and still thinks version=81, comparing "cached 81 vs. local 81" **does not prove permissions remain active**.

A conservative approach **reads current versions from a consistent authority per request** before using the cache (network cost remains, while saving heavy PDP evaluation). Faster approaches rely on event propagation backed by proven consistency/TTL/SLAs; never mistake eventual consistency for strong consistency.

### 9.4. Atomic Policy Rollouts

PDP/PEP, policy bundles, and PIP watermarks must align. If the PEP fetches `revision=82` while the PDP evaluates a miss using rules 81 and caches it under key 82, that entry is **mislabeled**.

Enforce **version-pinned evaluation** or snapshot/transaction protocols ensuring decisions are computed strictly under the revisions/attributes recorded on the entry.

### 9.5. Anti-Rollback on Versions

During failover or backup restore, versions must never decrement and resurrect old PERMITs. Use monotonic epochs, replay-resistant control planes, signed/versioned policy releases, and approved recovery procedures.

## 10. Cache Keys and Invalidation: Designing Around the Dependency Graph

```mermaid
flowchart TD
    A["Principal + session generation"] --> K["Decision cache key"]
    B["Action + audience + tenant"] --> K
    C["Resource ID + owner/ACL revision"] --> K
    D["Policy + subject grants + tenant ACL versions"] --> K
    E["Trusted context fingerprint"] --> K
    K --> ENTRY["PERMIT + bounded valid_until"]
    F["Role/grant revoke"] --> D
    G["Resource transfer/classification change"] --> C
    H["Step-up/session revocation"] --> A
    I["Policy publish/rollback"] --> D
    F -. "Invalidate / epoch bump" .-> ENTRY
    G -. "Invalidate / epoch bump" .-> ENTRY
    H -. "Invalidate / epoch bump" .-> ENTRY
    I -. "Invalidate / epoch bump" .-> ENTRY
```

Good cache keys **isolate distinct cases**, while invalidation/versioning determines **when** entries expire. Neither replaces the other completely.

### 10.1. Proactive Invalidation

When an authoritative change commits:

1. Commit the role/ACL/grant/policy change.
2. Bump the relevant object's revision/epoch transactionally or via a consistent protocol.
3. Emit durable invalidation events (e.g., via outbox).
4. Delete or mark dependent cache entries.
5. Ensure duplicate or out-of-order events **never decrement epochs**.
6. Measure lag from **revocation commit** until requests stop receiving PERMIT.
7. Maintain TTL/recheck fallbacks for dropped events, partitions, or worker restarts.

If deleting keys by prefix is costly, embed version namespaces to **generate new keys**, while managing old-entry lifetimes, memory eviction, and ensuring current versions do not go stale.

### 10.2. Invalidation Cannot Be a Post-Request Callback

A `remove_user()` function firing a cache-delete after returning success drops invalidations if the process crashes. When policy requires strong revocation, place state changes and invalidations into a **durable/consistent** mechanism.

### 10.3. Do Not Let "Refresh in Background" Open Privileges

Stale-while-revalidate works well for public content, yet for **authorization PERMITs**, serving stale results while refreshing grants unauthorized access. Use it only when policy explicitly approves a **defined staleness window**, never by default on sensitive operations.

## 11. Selecting Cache Policies by Risk Level

**Illustrative classification**, not a default SLA:

| Action Group | Cache Policy to Consider | Minimum Conditions |
|---|---|---|
| Reading public metadata | Little need for authz cache | Never turn private data public; keep rate limits |
| Low-sensitivity `invoice:read_summary` | Short PERMIT, scoped with watermarks | TTL/invalidation meets revocation SLA |
| `invoice:download` containing PII | Stricter, often uncached | Check resource/fields, capability TTL/revocation |
| Bulk data exports | Typically **do not cache PERMIT** | Fresh policy, purpose, volume, and object scope |
| `payment:approve` / `transfer` | Avoid broad TTL caches | Current policy, SoD, limits, transaction guards |
| `iam:grant_admin` / secrets | Fresh evaluation and check at execution | Approval/JIT/revocation/step-up, mandatory audit |
| Support `view-as` | Very short cache if SLA allows | Ticket/consent/grant version, field projection |
| Support `act-as` | Usually uncached | Approval, actor/subject, resource, execution-time audit |
| Worker running granted jobs | Follows execution-time revocation semantics | Workload identity, job assignment/TTL, resource check |

Policies may cache **non-sensitive attributes** longer than **final decisions**. For example, role membership might have a short TTL while refund approvals still evaluate limits/SoD live in the PDP/DB.

## 12. Failure Modes and Fail Secure

| Failure | Dangerous Behavior | Safe Behavior |
|---|---|---|
| Cache miss | Assume ALLOW because "not denied" | Query PDP or deny when unverifiable |
| Cache timeout | Use stale ALLOW indefinitely | Bypass cache, evaluate live if reachable; never escalate |
| PDP timeout | `except: return True` | Deny/defer action without valid PERMIT per contract |
| Revocation source down | Trust stale local revision | Disallow cache use unless valid watermark proven |
| Invalid cache payload | Parse truthy bool, `None` becomes True | Check type, schema, scope, expiry; miss/fail secure |
| Redis failover | Revoked keys reappear | Version/recheck or block hits until authority recovers |
| Clock skew | Expired entry looks "valid" | Normalized timestamps, clock monitoring, safety bounds |
| Policy rollout version drift | Store decision 81 under key 82 | Version-pinned evaluation, never cache inconsistent entries |
| Wrong tenant key | Tenant A uses B's ALLOW | Full-scope keys, resource tenant check, DB guard |
| Role revoked after PERMIT | DB writes due to lingering cache | Fresh recheck/transaction/version for sensitive actions |
| Cache stampede | 10,000 misses crash PDP | Request coalescing, rate limits; never fallback allow |
| Cache full / OOM | Random evictions, service "skips authz" | Bypass cache cleanly, fail secure, capacity protection |
| Audit outage | Action succeeds lacking mandatory audit | Durable audit/transaction or halt per policy |
| Unexpired signed URL | Revoked user still downloads object | Capability TTL/scope/revocation per requirements |
| Multi-region lag | Region B honors stale version | Consistency per SLA or block sensitive actions in B |

### 12.1. Cache Is Not a Source of PERMIT During Authority Outages

Conservative rule: if **current revisions/identities/resource states** cannot be fetched and policy disallows stale decisions, refuse stale entries. Where cache is purely a non-authoritative optimization, cache errors may **fall back to live PDP** provided the PDP reads trusted identity/policy sources.

### 12.2. When Is Using Cached PERMIT During a PDP Outage Valid?

An **explicitly approved** policy may permit cached PERMITs for low-risk reads over a **bounded window**, provided identity/resource/revocation watermarks remain provable. That is a **documented ADR trade-off**, not a universal default for "fail secure."

For actions requiring **fresh evaluation**, PDP down means no new access even if an old entry still has TTL. Never apply a single fallback rule across all actions.

### 12.3. Auditing and Observability

Distinguish `CACHE_HIT_VALID`, `CACHE_MISS`, `CACHE_EXPIRED`, `REVOKE_VERSION_MISMATCH`, `POLICY_DENY`, `PDP_UNAVAILABLE`, and `CACHE_UNAVAILABLE`. Never put raw tokens/secrets/PII into cache keys or logs. Use resource types/hashed IDs per retention policies.

## 13. Python Example: Explicitly Conditioned PERMIT Caching

This is a **didactic model**, not a production authz library. For clarity and to avoid stale PERMITs, every call fetches **resource metadata and policy/identity watermarks from authoritative sources** before consulting the cache. This still pays source-lookup overhead while saving complex policy evaluations.

**Example invariants:**

- Principal is already verified by an authentication adapter from valid credentials.
- Caches only low-risk `invoice:read_summary`.
- Keys bind user, tenant, session generation, action, resource, owner, ACL revision, and policy/grant/tenant versions.
- Caches only typed PERMITs with TTL strictly capped below session expiration.
- Never caches DENY/UNKNOWN; PDP errors never turn into PERMIT.
- Cache error → live PDP; **authority snapshot error → fail secure**.
- Write/high-risk actions skip cache; business effects still require DB/transaction guards.
- Demo uses caller/test-supplied timezone-aware clocks; production must use a trusted time source.

### 13.1. Defining the Contract and Cache

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from threading import Lock
from typing import Protocol


class AccessDenied(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    user_id: str
    tenant_id: str
    authenticated: bool
    session_generation: int
    session_expires_at: datetime


@dataclass(frozen=True)
class ResourceMetadata:
    resource_id: str
    tenant_id: str
    owner_id: str
    acl_version: int
    classification: str


@dataclass(frozen=True)
class AuthzVersions:
    policy_version: int
    subject_grants_version: int
    tenant_acl_version: int


@dataclass(frozen=True)
class CacheKey:
    user_id: str
    tenant_id: str
    session_generation: int
    action: str
    audience: str
    resource_id: str
    owner_id: str
    resource_classification: str
    resource_acl_version: int
    policy_version: int
    subject_grants_version: int
    tenant_acl_version: int


@dataclass(frozen=True)
class CachedPermit:
    issued_at: datetime
    valid_until: datetime


class ResourceAuthority(Protocol):
    def current_for_tenant(
        self, tenant_id: str, resource_id: str
    ) -> ResourceMetadata | None: ...


class VersionAuthority(Protocol):
    def current_versions(
        self, principal: VerifiedPrincipal, resource: ResourceMetadata
    ) -> AuthzVersions: ...


class PDP(Protocol):
    def evaluate(
        self, principal: VerifiedPrincipal,
        resource: ResourceMetadata,
        action: str,
        versions: AuthzVersions,
    ) -> Decision: ...


class DecisionCache(Protocol):
    def get(self, key: CacheKey) -> CachedPermit | None: ...
    def put(self, key: CacheKey, value: CachedPermit) -> None: ...


class MemoryCache:
    """Testing/demo only; not durable across restarts or multiple Pods."""
    def __init__(self):
        self._data: dict[CacheKey, CachedPermit] = {}
        self._lock = Lock()

    def get(self, key: CacheKey) -> CachedPermit | None:
        with self._lock:
            return self._data.get(key)

    def put(self, key: CacheKey, value: CachedPermit) -> None:
        with self._lock:
            self._data[key] = value


class AuthorizationGate:
    AUDIENCE = "invoice-api"
    CACHEABLE_ACTIONS = frozenset({"invoice:read_summary"})
    CACHE_TTL_SECONDS = 20

    def __init__(
        self, resources: ResourceAuthority,
        versions: VersionAuthority,
        pdp: PDP,
        cache: DecisionCache,
    ):
        self.resources = resources
        self.versions = versions
        self.pdp = pdp
        self.cache = cache

    def authorize(
        self, principal: VerifiedPrincipal, *,
        action: str, resource_id: str, now: datetime,
    ) -> None:
        # Reject self-asserted principals from request JSON.
        if (
            not principal.authenticated
            or not principal.user_id
            or not principal.tenant_id
            or principal.session_generation < 1
            or not action or not resource_id
            or now.tzinfo is None
            or principal.session_expires_at.tzinfo is None
            or now >= principal.session_expires_at
        ):
            raise AccessDenied()

        try:
            resource = self.resources.current_for_tenant(
                principal.tenant_id, resource_id
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if (
            resource is None
            or resource.tenant_id != principal.tenant_id
            or resource.resource_id != resource_id
        ):
            raise AccessDenied()

        # Not every action is permitted to use the cache.
        cacheable = action in self.CACHEABLE_ACTIONS

        # Read versions from consistent authority, never from client
        # or existing cache entries.
        try:
            versions = self.versions.current_versions(
                principal, resource
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if (
            resource.acl_version < 1
            or versions.policy_version < 1
            or versions.subject_grants_version < 1
            or versions.tenant_acl_version < 1
        ):
            raise AccessDenied()

        key = CacheKey(
            user_id=principal.user_id,
            tenant_id=principal.tenant_id,
            session_generation=principal.session_generation,
            action=action,
            audience=self.AUDIENCE,
            resource_id=resource.resource_id,
            owner_id=resource.owner_id,
            resource_classification=resource.classification,
            resource_acl_version=resource.acl_version,
            policy_version=versions.policy_version,
            subject_grants_version=versions.subject_grants_version,
            tenant_acl_version=versions.tenant_acl_version,
        )
        if cacheable:
            try:
                cached = self.cache.get(key)
            except Exception:
                # Cache errors only degrade performance, never mint rights.
                cached = None
            if (
                isinstance(cached, CachedPermit)
                and cached.issued_at.tzinfo is not None
                and cached.valid_until.tzinfo is not None
                and cached.issued_at <= now < cached.valid_until
                and cached.issued_at < cached.valid_until
                and cached.valid_until <= (
                    cached.issued_at
                    + timedelta(seconds=self.CACHE_TTL_SECONDS)
                )
                and cached.valid_until <= principal.session_expires_at
            ):
                return

        # Require PDP to evaluate exact versions/snapshot in key.
        # Production must guarantee version-pinned evaluation.
        try:
            verdict = self.pdp.evaluate(
                principal, resource, action, versions
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if verdict is not Decision.PERMIT:
            raise AccessDenied()

        if cacheable:
            expiry = min(
                now + timedelta(seconds=self.CACHE_TTL_SECONDS),
                principal.session_expires_at,
            )
            try:
                self.cache.put(
                    key, CachedPermit(issued_at=now, valid_until=expiry)
                )
            except Exception:
                # Live-evaluated PERMIT stays valid for current request;
                # cache write failure does not become a bypass.
                pass
        # Caller must still guard DB/objects at point of use.
```

### 13.2. Interpreting What the Example Proves

- **Hits apply only when both key and validity match.** Changing grants version, owner, classification, or resource ACL version changes the key; cached entries are capped by both issuance time and action max TTL.
- **High-risk actions skip the cache**, yet still go through the PDP.
- **Resource lookup precedes cache hits**, preventing caches from hiding tenant mismatches.
- **Cache errors mint zero access:** fall back to PDP, never `True`.
- **Version authority errors deny:** unable to verify active permissions means refusing cached PERMITs.
- **Session expiry blocks before cache hits:** caches never outlive the supplied session.
- **Cache storage accepts only PERMIT**, avoiding confusing `(False, True)` tuples.

**What production still needs:**

1. `VerifiedPrincipal` must be built at a **trusted authentication boundary**; Python dataclasses alone do not stop callers from forging instances.
2. `current_for_tenant` and `current_versions` must read data fresh/consistent enough to meet revocation SLAs. If they read **uncontrolled stale local caches**, the model loses its guarantees.
3. The PDP must **evaluate the exact versions** passed. If policy changes mid-evaluation, detect conflicts/retry or return a decision carrying its evaluated revision rather than "stamping" the wrong version.
4. `CachedPermit` needs **policy-defined/grant/context expiries** when those attributes apply; this simple demo bounds only by session.
5. Bind **audience/environment/workload**, dynamic context/assurance, and legal purpose per policy. Hardcoding audience means never sharing this instance across other APIs.
6. In-memory caches offer no distributed consistency; production requires ACLs, schemas, TTL eviction, monitoring, and consistency.
7. Cache hits **do not guarantee atomicity with the action**; DB/version/tenant guards are still needed at point of effect.
8. `invoice:read_summary` must enforce the **exact projection**; never call a function returning full invoices/sensitive fields after a summary PERMIT.
9. If an action depends on **continuous online policies**, skip caching or add online checks despite current watermarks.
10. `session_generation` is not a raw session cookie. Keep bearer tokens out of keys/logs.
11. Clock skew, revocation events, regional failovers, and JWT expiry are not fully solved by unit tests.
12. This code lacks auditing; add audit policies logging actor, resource, decision source, cache hits, and side effects.

## 14. Unit Tests: Accurate PERMIT, Revocation, Cross-Tenant, and Fail Secure

### 14.1. Fake Authorities and PDP

```python
from dataclasses import replace


class FakeResources:
    def __init__(self, resource):
        self.resource = resource
        self.calls = 0
        self.fail = False

    def current_for_tenant(self, tenant_id, resource_id):
        self.calls += 1
        if self.fail:
            raise TimeoutError("resource authority unavailable")
        # Intentionally skips tenant filtering to test defense inside gate.
        return self.resource


class FakeVersions:
    def __init__(self):
        self.policy = 1
        self.subject = 1
        self.tenant = 1
        self.fail = False

    def current_versions(self, principal, resource):
        if self.fail:
            raise TimeoutError("versions unavailable")
        return AuthzVersions(self.policy, self.subject, self.tenant)


class FakePDP:
    def __init__(self):
        self.calls = 0
        self.permit = True
        self.fail = False

    def evaluate(self, principal, resource, action, versions):
        self.calls += 1
        if self.fail:
            raise TimeoutError("PDP unavailable")
        if self.permit:
            return Decision.PERMIT
        return Decision.DENY


class BrokenCache:
    def get(self, key):
        raise ConnectionError("cache unavailable")

    def put(self, key, value):
        raise ConnectionError("cache unavailable")


def fixture():
    now = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
    principal = VerifiedPrincipal(
        user_id="alice",
        tenant_id="tenant-a",
        authenticated=True,
        session_generation=3,
        session_expires_at=now + timedelta(minutes=3),
    )
    resource = ResourceMetadata(
        resource_id="inv-42",
        tenant_id="tenant-a",
        owner_id="alice",
        acl_version=5,
        classification="summary",
    )
    resources = FakeResources(resource)
    versions = FakeVersions()
    pdp = FakePDP()
    cache = MemoryCache()
    gate = AuthorizationGate(resources, versions, pdp, cache)
    return now, principal, resources, versions, pdp, cache, gate


def expect_denied(fn):
    try:
        fn()
        assert False, "Unauthorized request was accepted"
    except (AccessDenied, SecurityDependencyUnavailable):
        pass


def test_matching_scope_can_use_valid_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    )
    assert pdp.calls == 1
    assert resources.calls == 2  # Never skips resource trust boundary.


def test_other_tenant_does_not_get_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    attacker = replace(principal, tenant_id="tenant-b")
    expect_denied(lambda: gate.authorize(
        attacker, action="invoice:read_summary",
        resource_id="inv-42", now=now
    ))
    assert pdp.calls == 1


def test_revoke_subject_grant_version_invalidates_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    versions.subject += 1  # Authority records revocation.
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=2)
    ))
    assert pdp.calls == 2


def test_changed_resource_acl_rechecks_policy():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    resources.resource = replace(
        resources.resource, owner_id="bob", acl_version=6
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_policy_revision_change_invalidates_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    versions.policy += 1
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_high_risk_action_never_uses_decision_cache():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="payment:approve",
        resource_id="inv-42", now=now
    )
    pdp.fail = True
    expect_denied(lambda: gate.authorize(
        principal, action="payment:approve",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_session_expiry_blocks_previously_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(minutes=3)
    ))
    assert pdp.calls == 1


def test_expired_cache_entry_requires_fresh_pdp():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=21)
    ))
    assert pdp.calls == 2


def test_cache_down_falls_back_to_live_pdp_not_allow():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    pdp.permit = False
    gate = AuthorizationGate(
        resources, versions, pdp, BrokenCache()
    )
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    ))
    assert pdp.calls == 1


def test_versions_unavailable_rejects_even_if_cached():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    versions.fail = True
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 1


def test_cache_cannot_be_used_for_other_action():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:export",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_untrusted_cache_value_cannot_create_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    # Populate an exact key after a valid PERMIT.
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    key = next(iter(cache._data))  # Test fake introspection only.
    cache._data[key] = "PERMIT"     # Forged payload type.
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2
+def test_resource_authority_must_return_requested_id():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    resources.resource = replace(
        resources.resource, resource_id="inv-other"
    )
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    ))
    assert pdp.calls == 0


def test_changed_classification_cannot_reuse_old_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    resources.resource = replace(
        resources.resource, classification="restricted"
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_cache_entry_cannot_extend_risk_ttl():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    key = next(iter(cache._data))  # Access fake internals for test only.
    cache._data[key] = CachedPermit(
        issued_at=now,
        valid_until=now + timedelta(minutes=2),
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2
```

### 14.2. Tests Still Missing at the Integration Level

Unit tests only prove internal logic works against fakes. They **do not** prove:

- The real identity source never constructs `VerifiedPrincipal` from client-sent headers.
- Resource and version authorities stay consistent with the **PDP snapshot**.
- Redis has right TTLs and ACLs, and key namespaces cannot be written by attackers.
- **Replication/failover** issues do not resurrect old versions or entries.
- Revocation events reach all regions within the **SLA**.
- DB roles/RLS block out-of-tenant access when the application has bugs.
- Transaction guards prevent TOCTOU between cache hits and commits.
- KMS/secret grants, delegation expiry, MFA/assurance, and external signed URLs work properly.
- Clock drift, cache expiry, resource version updates, network partitions, and policy bundle rollouts behave properly in reality.
- Audits log cached permit decisions, actor, resource, source, and side effects.

These require integration/security testing in an authorized environment.

## 15. TOCTOU and Defenses Near Data

A user gets a cached PERMIT to read an invoice at 09:00:00; at 09:00:01 the invoice changes tenant or owner; at 09:00:02 the backend uses the cached permission and runs SQL:

```sql
-- ANTI-PATTERN: lacks tenant, state, version, field projection.
SELECT * FROM invoices WHERE id = :invoice_id;
```

Even with `tenant-a` in the cache key, that query does not enforce tenant scope. In multi-tenant systems, **bind data at the access point**:

```sql
-- Example SELECT returning only approved summary fields.
SELECT id, total_minor, status
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND version = :resource_version_checked
LIMIT 1;
```

This query is just a guard. If permissions also depend on roles/ACLs, policies must still be enforced from authoritative sources; **tenant filters alone do not prove all permissions**.

### 15.1. Conditional Updates

For sensitive operations like approving invoices, never cache broad PERMITs and call a generic `save(entity)`. Enforce atomic guards:

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
RETURNING id, version;
```

- User/tenant/actor come from verified context, never self-asserted request data.
- `version`/state reduce races and block approving invoices whose state changed.
- `created_by <> actor` illustrates a separation-of-duties rule, **not the entire policy**.
- If 0 rows update, never drop conditions to "force approve."
- Auditing/outbox and idempotency must participate in the real transaction.

### 15.2. PostgreSQL RLS Is an Additional Layer

RLS and per-tenant DB roles can stop cross-tenant reads even when app caches err. However, owner/superuser/`BYPASSRLS` exceptions remain, alongside raw SQL, `SECURITY DEFINER` functions, and connection-pool contexts.

**Never conclude "we have RLS, so our authz cache TTL can be anything."** RLS rarely models actions, approvals, field-level redaction, or PDP revocations completely.

### 15.3. Consistency Between Caches and DB Transactions

When resource state transitions from `SUBMITTED` to `APPROVED` in a transaction, emitting invalidation events **after** commit without durability guarantees can lose events. Consider transactional outboxes, per-resource revisions, and crash-recovery tests.

## 16. Cache Stampedes, Cache Poisoning, and Denial of Service

Systems cache to offload the PDP, yet caches also introduce attack surfaces:

### 16.1. Cache Stampede

When 10,000 requests miss or expire simultaneously, all hit the PDP, spiking CPU/DB. Mitigations:

- Request coalescing/singleflight **by exact key**.
- Per-actor/tenant rate limits and overall capacity bounds.
- Bounded TTL jitter within the **validity window**, never extending past policy bounds.
- Monitor PDP p95/p99 and miss storms.
- Bounded queues, deadlines, and circuit breakers.

**Never handle PDP overload via `allow-on-error`.**

### 16.2. Cache Poisoning

If a low-privilege service can write `PERMIT` into Authorization Gate's Redis namespace, an attacker can inject fake entries. Controls:

- Separate cache credentials/ACLs for reader and writer workloads.
- Schema/value validation, key scoping, TTLs, and limits.
- Never let clients write cache keys or `authorized=true` attributes.
- Protect transport, identity, encryption at rest where needed, and audit cache admin rights.
- Across separate trust domains, add integrity proofs or move caching inside an authoritative PDP.

Never assume putting Redis inside a private subnet is enough.

### 16.3. High-Cardinality Key Abuse

Attackers generate endless fake resource IDs, tenant IDs, or context variations to fill caches, evict useful entries, and overload the PDP. Review rate limits, input length bounds, cache admission policies, per-tenant quotas/namespaces, TTLs, and negative-lookup handling.

### 16.4. Permission Probing via Cache Timing

A cache hit can respond faster than a miss, creating a **timing side channel** revealing resource existence or permissions. Depending on threat model, avoid stark observable differences, isolate shared tenant cache keys, normalize error messages, and monitor abuse.

## 17. Propagating Revocations Across Multiple Regions

```mermaid
sequenceDiagram
    participant ADM as Tenant admin
    participant AUTH as Grant/policy authority
    participant OUT as Durable outbox
    participant A as Region A PEP/cache
    participant B as Region B PEP/cache
    participant PDP as PDP
    ADM->>AUTH: Revoke role Alice
    AUTH->>AUTH: Commit grant version 12 -> 13
    AUTH->>OUT: Record invalidation event
    OUT-->>A: Version 13 (may lag)
    OUT-->>B: Version 13 (may lag)
    A->>A: Invalidate / select key version 13
    B->>B: Invalidate / select key version 13
    B->>AUTH: Confirm current version if required
    AUTH-->>B: 13
    B->>PDP: Re-evaluate, cannot reuse version 12 PERMIT
```

**Crucial point:** events can lag or drop. To guarantee strict revocation, post-revocation requests must consult a **sufficiently consistent version source** or a mechanism proven not to exceed the SLA. Local version 12 never stays "current" merely because a Pod hasn't heard about 13 yet.

### 17.1. Strong Consistency vs. Eventual Consistency

| Approach | Suited For | Residual Risks |
|---|---|---|
| Read current version from authority per request | Strict revocation, critical actions | Adds network/availability dependency |
| Event invalidation + ultra-short TTL | Low-risk reads when SLA permits | Event lag/partitions, stale inside window |
| Long local cache, no versions | Public/non-authz data | Unsuitable for sensitive PERMITs |
| Single-writer/region authority | Cuts conflicts, fits some workflows | Latency/failover, availability |
| Distributed strongly consistent ledger | Policy/role state needing high consistency | Complexity/cost and partition failures |
| Online PEP/PDP at commit | Sensitive decisions | Needs clear transaction/policy semantics |

### 17.2. Revocation Propagation Must Be Measured by Tests

Metrics to track:

```text
revoke_commit_time
first_denied_request_time_per_region
max_observed_revoke_lag = max(first_denied - revoke_commit)
```

**Measure across diverse actors/actions/resources**, covering session caches, policy revisions, and data caches. Never claim SLA compliance from event-publish timestamps without measuring when **PERMITs actually stop being accepted**.

### 17.3. When a Region Goes Offline

If region B loses connectivity to the grant authority and cache validity expires:

- For sensitive actions → deny/defer per fail-secure policy.
- For low-risk reads → use cache only within approved windows and matching current-version evidence.
- Never extend TTLs because of downtime.
- When region reconnects, catch up epochs/versions before resuming cache usage.
- Verify rollbacks and split-brain behavior in runbooks.

## 18. Caching Authorization in GraphQL, List APIs, and Batch Jobs

### 18.1. GraphQL Field-Level Authorization

A GraphQL request can fetch many objects and fields at once. Caching PERMIT at "user may call `query invoices`" while resolvers expose `bank_account` or `internal_notes` bypasses field-level policies.

Design:

- Explicit action/query scopes.
- Every sensitive object/field checked with matching context.
- Request-level memoization keyed by exact user/action/resource/field.
- PDP batching is permitted, provided outcomes **map back accurately per object**.
- Never cache tenant A's response for B just because query strings match.

### 18.2. List/Export

`invoice:list` may permit reading **a filtered set of objects**. A cached list PERMIT does not mean every invoice in that list may be exported. Queries must enforce tenant/RLS/owner/visibility before returning; exports need separate actions, field scopes, and limits.

### 18.3. Async Workers

A job was enqueued while PERMIT held; the worker runs after rights changed. Choose **re-authorize at execution** or issue job grants with explicit expiry and revocation semantics.

A queue message like:

```json
{"job_id":"job-17","tenant_id":"tenant-a","approved":true}
```

does not become permission. Workers must load job records/assignments, authenticate workloads, and check resource/policy for the action. Never stuff raw user tokens/refresh tokens into queues so workers rely on unbounded cached decisions.

### 18.4. BFFs and Gateways

Gateways can perform coarse authorization, yet backends need object-level authorization. A gateway decision never transfers into worker/CLI/admin permissions. When forwarding context, ensure source authentication/integrity; never trust spoofable `X-Authorized: true` headers.

## 19. Securing Cache Backends and Operations

### 19.1. Redis / Key-Value Stores

- Use dedicated service identities and ACLs for the authz cache.
- Restrict namespaces/key commands; never share Redis admin credentials with regular workloads.
- Enforce TLS/identity, network policies, and credential rotation matching the environment.
- Never store raw bearer tokens/session IDs as keys or values.
- Cache entries carry both absolute Redis TTLs and application-enforced expiry payloads in case Redis TTL is misconfigured.
- Test evictions, restarts, failovers, replication lag, and multi-region behavior.
- Never use `FLUSHALL` as a routine permission revocation tool.
- When Redis TTL and payload validity differ, **applications must obey the stricter bound**.

### 19.2. Redis Does Not Decide Authority Correctness

A Redis `GET` returning an entry does not prove policies/grants remain active. When cache usage depends on versions, pull current versions from authoritative sources. If Redis can be compromised, protect cache integrity via access isolation and architecture.

### 19.3. Auditing Cached PERMITs

A cached PERMIT hit is still **a resource access**. You need not audit every public request, yet sensitive data needs logs recording:

- Actor/session reference (never raw tokens).
- Action, tenant, object/reference, policy revision.
- Whether decided live by PDP or cached, entry age, and validity basis.
- Side effects and outcomes.
- Revocation/invalidation status where relevant.

Audits must separate access and retention from the acting principal, avoiding sensitive data leaks into logs.

### 19.4. Measurable Metrics

| Metric | Meaning |
|---|---|
| `authz_cache_hit_ratio` by action/risk | Performance benefit, spike detection |
| `authz_decision_age_seconds` | How old reused PERMITs are |
| `authz_cache_stale_reject_total` | Entries rejected for version/expiry mismatch |
| `authz_revocation_lag_seconds` | Delay from revocation commit to real DENY |
| `authz_pdp_unavailable_total` | PDP dependency health |
| `authz_cache_unavailable_total` | Cache backend errors |
| `authz_cross_tenant_denied_total` | Blocked cross-tenant probes (no PII logged) |
| `authz_policy_version_mismatch_total` | Rolling policy inconsistencies |
| `authz_direct_path_test_failures` | Worker/CLI/backend bypass paths |
| `authz_sensitive_action_cache_hit_total` | Expected 0 if policy forbids caching sensitive actions |

Metrics fragmented by tenant/user cause **high cardinality** and leak info; use bounded labels, aggregation, and appropriate sampling.

## 20. Test Matrix AC01–AC34

| ID | Scenario | Expected Result |
|---|---|---|
| AC01 | First-time PERMIT for `invoice:read_summary` | PDP evaluates exact actor/action/resource, bounded cache |
| AC02 | Repeat request with exact scope while entry valid | Hit only if watermarks and context still match |
| AC03 | User B tries using User A's cached PERMIT | Results never shared across subjects |
| AC04 | User A uses tenant A PERMIT to read tenant B | DENY, zero cross-tenant data leaked |
| AC05 | Holds read permission, requests export | Read cache grants zero export rights |
| AC06 | Holds summary permission, requests full PII | Field-level/object policy denies |
| AC07 | Object changes owner | ACL/resource revision changes, re-evaluated |
| AC08 | Object changes tenant | Old cache rejected; DB/PEP block |
| AC09 | User role revoked | Subject grants revision increments, old PERMIT unused |
| AC10 | Grant just issued yet cached DENY remains | TTL/invalidation avoids holding stale deny past policy |
| AC11 | Policy rule bumps version | Old cache misses, PDP evaluates under new version |
| AC12 | Tenant ACL bumps version | Old cache invalidated |
| AC13 | Session expires | Never returns PERMIT from cache |
| AC14 | Session reset/generation bumps | Old session's entries never reused |
| AC15 | User step-up MFA expires | Old assurance-dependent PERMIT rejected |
| AC16 | Support delegation grant revoked | Cached PERMIT never outlives revocation SLA |
| AC17 | Invalidation event dropped | TTL/version authority still bounds staleness within SLA |
| AC18 | Out-of-order invalidations arrive | Revisions never decrement |
| AC19 | PDP timeout on sensitive action | DENY/defer, never fallback allow |
| AC20 | Cache store unavailable | Live PDP fallback or fail secure per contract |
| AC21 | Version authority unavailable | Never blindly trust stale local PERMITs |
| AC22 | Cache payload contains forged/invalid-schema `PERMIT` | Never uses entry to grant access |
| AC23 | Redis failover restores stale entries | Version/expiry checks block unauthorized reuse |
| AC24 | Concurrent misses / stampede | PDP never degrades into bypassing authz |
| AC25 | Cache key collision or omitted action | Zero cross-action reuse |
| AC26 | GraphQL queries multiple objects/fields | Object A's PERMIT never applies to B |
| AC27 | List API returns data by tenant/owner | Queries and field projections preserve scope |
| AC28 | Worker sees queue message `approved=true` | Rechecks job/policy at execution |
| AC29 | API returns 403 yet queue/DB already changed | FAIL; side effects must be caught |
| AC30 | Resource changes between cache hit and DB write | Transaction/version guard blocks unauthorized write |
| AC31 | Token carries different API audience | Never reuses cached authz from wrong audience |
| AC32 | Revoked in region A while region B holds old cache | Measures/enforces revocation SLA |
| AC33 | Policy version rollback and cache snapshot | Never resurrects revoked PERMITs |
| AC34 | Audit/monitoring logs cache hit lacking real actor/subject | FAIL; must preserve traceability per policy |

### 20.1. Negative Tests Must Inspect Consequences

An HTTP `403` is still a **FAIL** if:

- The DB updated another tenant's invoice.
- The queue received an export job despite PDP DENY.
- A signed download URL was issued and remains usable.
- Storage served a cached full invoice to a summary-only user.
- Audits recorded `CACHE_HIT` without the real actor/resource.
- Another region kept honoring cached PERMITs past the SLA.

Compare before/after states and test using **production-equivalent real runtime identities**, not just mocking `is_allowed()`.

### 20.2. Evidence Template

```text
TEST_ID: AC09
ENVIRONMENT: isolated staging, synthetic data
ACTOR: alice / tenant-a / session generation 3
ACTION: invoice:read_summary
RESOURCE: inv-42
BEFORE: PDP PERMIT; authz cache entry policy=81, grants=12
FAULT: admin revokes alice's rights; grants version=13
EXPECTED: next request refuses grants=12 entry
OBSERVED: <fill after test>
REVOKE_LAG: <measured from revoke commit to DENY>
SIDE_EFFECT: <DB, response cache, signed URL, audit>
RESULT: <PASS/FAIL>
OWNER: <tester>
```

Never mark PASS before running. Never inject faults or revoke real users outside authorized test scope.

## 21. Practical Scenario: Multi-Tenant Invoicing SaaS

A company runs Customer Portal, Billing API, Policy Service, Redis, and a report-export worker. Legacy design:

1. A `@cache(ttl=1800)` decorator wraps `is_allowed(user_id, role)`.
2. Cache keys **omit tenant, action, and resource ID**.
3. Billing API caches `invoice:read` PERMIT and reuses it for `invoice:export`.
4. When a tenant admin revokes a role, the system sends a **best-effort pub/sub event** to delete entries.
5. If Redis misses the event, cached PERMIT survives 30 minutes.
6. On Policy Service timeout, the helper returns `True` to "avoid outages."
7. A shared Redis credential across Customer, Support, and Billing grants read/write on all keys.
8. Support view-as shares the same cache key as the real customer.
9. Resources transfer owners without ACL version appearing in the cache key.
10. Worker jobs run an hour later trusting `approved=true` in the queue.
11. CDN caches `/invoices/42` responses without partitioning by session.
12. One region restores an old Redis snapshot after failover.
13. Audits record only endpoint status without distinguishing cached PERMIT vs. PDP.
14. QA checks only response status codes, skipping DB and signed URLs.

### 21.1. Risk Analysis

| Legacy Design | Risk | Remediation |
|---|---|---|
| Key `(user_id, role)` | Cross-tenant/action/resource reuse | Composite key covering subject/tenant/action/resource/context |
| 30-minute TTL | Revoked users keep getting PERMIT | Risk-based TTL + versioning/invalidation |
| Best-effort pub/sub | Dropped events leave stale cache unaware | Version authority, outbox, lag measurement |
| PDP timeout → True | Outages turn into open permissions | Fail secure; live fallback only with trusted sources |
| Shared Redis credential | Poison/tamper cached PERMITs | Dedicated IAM/ACLs and namespaces |
| View-as shares user cache | Support abuses subject rights | Separate actor+subject+grant+mode/audience |
| Owner changes without key change | BOLA/IDOR | Resource ACL/owner revision and DB guards |
| Worker trusts `approved=true` | Execution bypasses policy | Job records, workload identities, reauthorization |
| CDN caches full invoice | Data leaks even after authz fix | Response cache partitioning and rechecks |
| Old Redis snapshot | Resurrects old PERMITs | Anti-rollback epochs/versions and validation |
| No hit-age auditing | Cannot measure revocation or investigate | Decision source/age/policy-version metrics |
| HTTP-only tests | Side effects go undetected | Test DB/queue/storage/external paths |

### 21.2. Improved Architecture

```mermaid
flowchart LR
    U["Verified user/session"] --> API["Billing PEP"]
    API --> META["Resource metadata + tenant check"]
    API --> VER["Current grants/ACL/policy watermarks"]
    API --> C[("Scoped cache, short-lived PERMIT")]
    C -- "Key/TTL/version match" --> API
    API -- "Miss/invalid" --> PDP["Policy PDP"]
    PDP --> PIP["Authoritative policy attributes"]
    API -->|"Low risk read"| D[("Scoped DB SELECT + projection")]
    API -->|"High risk fresh PERMIT"| T[("Transactional update + SoD")]
    REVOKE["Role/ACL commit"] --> OUT[("Durable invalidation outbox")]
    OUT --> VER
    OUT -. "Evict / version bump" .-> C
    API --> A[("Audit, cache hit age, revoke lag")]
```

### 21.3. Risk-Driven Migration Plan

1. **Inventory** every use of cached authz, including GraphQL, workers, CLI, admin, and data caches.
2. **Classify actions:** public/low-risk reads, PII, exports, payments, IAM, and support delegations.
3. **Migrate interfaces** from `is_allowed(user_id, role)` to subject/action/resource/context backed by authoritative sources.
4. **Separate version sources:** policy, subject grants, tenant ACL, resource owner/ACL, session/assurance.
5. **Disable caching for sensitive actions** before introducing the new layer.
6. **Build composite keys** and cap TTLs by policy, expiry, and revocation SLA; keep raw tokens out of keys.
7. **Add durable invalidation** and verify consistency; ensure rollbacks never decrement epochs.
8. **Harden the cache backend** with IAM/ACLs, TTLs, schema validation, audits, and quotas.
9. **Add transaction guards/DB roles/RLS** to contain blast radius when apps fail.
10. **Run AC01–AC34 tests** plus PDP/cache fault injection, races, multi-region, workers, and signed URLs.
11. **Canary/observe** hit ratios, decision age, stale-hit rejections, revocation lag, and side effects.
12. **Controlled rollout/rollback:** never add `AUTHZ_CACHE_BYPASS=ALLOW`; roll back only to valid policy versions without resurrecting old grants.

### 21.4. Design Exercises

**Exercise 1 — Key design.** Alice has `invoice:read_summary` in tenant A but not `invoice:export`. List key fields and predict what happens if `action` or `tenant` is omitted.

**Exercise 2 — TTL and SLA.** Policy requires revocations within 15 seconds. Local cache PERMIT TTL is 60 seconds and pub/sub invalidation is unreliable. Propose an architectural fix and metrics proving SLA compliance.

**Exercise 3 — Concurrent mutation.** An invoice's owner changes after a cache hit yet before DB SELECT. Write the SQL condition and describe how to obtain accurate resource revisions.

**Exercise 4 — Redis outage.** Cache is down, PDP is healthy, and the version authority is reachable. Which flows can fall back live? Which must deny if the authority also goes down?

**Exercise 5 — Batch/GraphQL.** An API returns 50 invoices and 6 fields, some admin-only. Describe how to batch PDP checks without applying object A's PERMIT to B or summary PERMIT to PII.

**Exercise 6 — Multi-region revocation.** Region B is offline for 25 seconds under a 10-second revocation SLA. How must sensitive privileges behave if current versions cannot be confirmed?

### 21.5. Self-Check Questions

**1. Is a 30-minute PERMIT cache safe if Redis uses TLS?** No. TLS protects transport, not stale decisions or revoked permissions.

**2. Is including `policy_revision` in the key enough?** No. Roles/groups/ACLs/resources/sessions can change while policy rules stay constant.

**3. Does a cache miss mean access was not denied, so we can allow?** No. A miss triggers re-evaluation or denial if PERMIT cannot be proven.

**4. Can DENY be cached?** Yes, with explicit TTL/invalidation; stale DENYs can lock users out after access is granted.

**5. What if invalidation events drop?** Use TTLs/version authorities/reconciliation and measurable revocation SLAs; never treat pub/sub as an absolute guarantee.

**6. Must permissions be checked on every request even with caching?** The PEP must validate **cached decision validity** on every request; calling the PDP live on every request is not strictly needed if policy permits and evidence holds.

**7. Can a cache hit for `invoice:read_summary` be used to export a full PDF invoice?** No. Action, field projection, and resource scope differ.

**8. When the PDP is down, can cached PERMITs be used?** Only if policy permits it **for that exact action, within bounds, with proven current/version evidence**; never as a blanket default.

**9. Does Redis `SET NX` prove multi-region consistency of revocation state?** No. An atomic command on one primary does not guarantee replicas/regions share state after failover.

**10. Does DB RLS make cached PERMITs automatically safe?** No. RLS defends tenant boundaries, yet action, approval, and field-level permissions still require checks.

## 22. Architecture Decision Record (ADR)

> **ADR-SEC-AUTHZ-010 — Conditional, Revocable Authorization Decision Caching**
>
> **Context:** A multi-tenant platform needs to reduce PDP latency for invoice reads, yet user roles/ACLs/resource owners change frequently; endpoints include exports, support view-as, and async workers.
>
> **Goal:** Cut PDP evaluations for cacheable actions without creating stale PERMITs past revocation SLAs or cross-tenant/action/resource bypasses. All sensitive side effects still require authorization at execution time.
>
> **Options:** (A) 30-min cache by `(user, role)` with best-effort invalidation; (B) Composite key + short TTL; (C) Composite key, version authority, durable invalidation, transactional guards, and risk-tiered cacheability.
>
> **Decision:** Choose C. Cache PERMIT only for an allowlist of low-risk actions. Decision keys include subject, session generation, tenant, action, audience, resource owner/ACL revision, policy/grant/tenant versions, and relevant context. DENY/UNKNOWN never become PERMIT; sensitive actions evaluate fresh.
>
> **Trust boundaries:** Authentication produces verified principals; Resource/Version Authority supplies current metadata; PDP evaluates against the recorded versions; PEP verifies key/expiry and enforces; DB/RLS/transactions provide defense in depth.
>
> **TTL/revocation:** Validity never exceeds session/grant/policy/context expirations or risk-based TTL. Controlled invalidation channels plus versions/epochs reject stale entries; actual per-region revocation lag is measured. Never claim instant revocation on pub/sub alone.
>
> **Failure:** Cache down → live PDP if authorities are reachable; authority/PDP down → fail secure by risk tier, never `allow-on-timeout`. Never resurrect stale PERMITs on failover/rollback, and never lower policy bar to keep availability.
>
> **Trade-offs:** Added read/version lookup overhead, memory/cardinality, policy rollout/invalidation complexity, and multi-region/concurrency test effort; in return, shrinks wrong-access windows and improves auditability.
>
> **Evidence:** AC01–AC34, real IAM/DB role/RLS checks, race/resource-change tests, PDP outages, cache poisoning, Redis failovers, revocation lag, and signed URL/data cache tests.
>
> **Residual risks:** Inconsistent authority snapshots, event lag, out-of-cache token/session revocations, worker/CLI PEP bypasses, DB owner roles, stale response caches, cache timing side channels, and policy deployment drift. Mitigated with owners, revocation SLAs, runbooks, and scheduled reviews.

## 23. Pre-Deployment Review Checklist

- [ ] Decision caches are separated from attribute, policy, session, resource, and response/data caches.
- [ ] Every entry point traverses a PEP: HTTP, GraphQL, workers, CLI, admin/maintenance, jobs.
- [ ] PDP/PIP/authorities and caches have clear trust boundaries, roles, and runtime privileges.
- [ ] Only **PERMITs proven still valid** open access; DENY/UNKNOWN/INDETERMINATE never turn into ALLOW.
- [ ] An allowlist defines cacheable actions, classified by risk with protections for sensitive actions.
- [ ] Keys distinguish subject, tenant, action, audience, resource, and decision-relevant context.
- [ ] Session/credential generation, assurance, grants, ACL/resource revisions, and policy versions are incorporated.
- [ ] Cache keys/contexts come from trusted sources, never client-supplied headers/JSON.
- [ ] No raw bearer tokens, session cookies, private keys, or unnecessary PII appear in keys/values/logs.
- [ ] TTLs and expirations never exceed verified bounds of sessions/grants/policies/contexts.
- [ ] Revocation SLA is defined and measured when **real requests are DENIED**, not just at invalidation publish.
- [ ] Plans handle delayed/dropped/duplicated/out-of-order revocation events and multi-region network partitions.
- [ ] Current versions come from sufficiently consistent sources; never blindly trust stale local epochs.
- [ ] PDP evaluation pins to the exact policy/attribute snapshot recorded in the key/entry.
- [ ] Revocations/role/ACL edits emit durable events or rely on authority/recheck mechanisms meeting SLAs.
- [ ] Negative caching, if used, causes no out-of-policy stale DENYs and hides no source failures.
- [ ] Stale-while-revalidate is avoided for sensitive PERMITs without explicit approval.
- [ ] Cache outages fall back to protected live PDPs or fail secure—never `return True`.
- [ ] Version authority/PDP unavailability never creates new privileges or infinite TTLs.
- [ ] Response caches, CDNs, signed URLs, and object storage never bypass revocation.
- [ ] DB roles/RLS and tenant/object/version query guards are verified without broad owner roles.
- [ ] TOCTOU/side effects are guarded by transactions, conditional updates, and idempotency/outboxes where needed.
- [ ] Redis/cache backends enforce IAM/ACLs, network isolation, schema validation, TTLs, quotas, and audits.
- [ ] Key collisions, cache poisoning, high-cardinality abuse, stampedes, and timing leaks are mitigated where relevant.
- [ ] Audits/metrics record decision source, policy version, age, actor, resource, and outcome per data protection policies.
- [ ] AC01–AC34 tests run covering cross-tenant, cross-action/resource, revocation, expiry, failover, wrong audience, and direct backends.
- [ ] Negative tests inspect **DB, queues, storage, IAM, token issuance, response caches, and audits**, not just status codes.
- [ ] Real identities, policy rollouts, cache states, and side effects are verified in authorized staging.
- [ ] ADR, owners, revocation SLA, cache-outage runbooks, policy rollbacks, and anti-resurrection recovery are documented.

**Key Takeaways:** An authorization decision cache is a **time-bounded copy of a decision owned by the policy authority**, never a new source of authority. A cached PERMIT is safe only when **for the exact actor, exact tenant, exact action, exact resource, exact context, exact policy/ACL versions, and still within approved validity**. Cache selectively, verify validity on every access, pair invalidation/revocation with DB/transaction guards, and default to zero sensitive operations whenever permission proof is absent. Latency optimizations hold value only when they do not turn revoked permissions into system bypasses.
