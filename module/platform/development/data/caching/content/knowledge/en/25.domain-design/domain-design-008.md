# Caching Access Permissions and Timely Revocation Requirements

> **Chapter:** Business Design  
> **Module:** `DATA_CACHING`

## 1. Why Is Caching Authorization Decisions Harder Than Caching Product Info?

In a document management system, user An has permission to view document `D42`. The backend evaluates permissions via a policy service or user–role–group–resource tables. Because the check runs on nearly every request, the team adds a cache:

```text
authorization:tenantA:An:D42:READ -> ALLOW
TTL = 5 minutes
```

At 10:00:00, an admin **revokes** An’s `READ` permission. The DB update commits at 10:00:01, yet one JVM keeps `ALLOW` in Caffeine until 10:04:30. If the API keeps trusting that entry, An can read content after revocation.

Caching made requests faster, yet **broke the security contract**. For public product info, tens of seconds of staleness may be tolerable; for internal documents, payments, personal data exports, or admin actions, a stale `ALLOW` is a serious incident.

Therefore, caching access permissions is a **security decision freshness problem**, not merely a hit-rate problem.

In **DATA_CACHING**, we design caches to reduce latency and source load while controlling correctness, freshness, and capacity. Cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache all apply—yet **no generic cache mechanism guarantees timely permission revocation on its own**.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **data caching**, **permission fact/rule caching**, and **`ALLOW`/`DENY` decision caching**.
2. Enumerate every input forming a permission decision: principal, tenant, resource, action, session, roles/groups, attributes, and policy version.
3. Specify **effective milestones and hard revocation deadlines** instead of vague “fast invalidation”.
4. Explain why short TTLs and Redis Pub/Sub **do not** automatically guarantee instant revocation across JVMs.
5. Design versions/epochs into cache keys—or verify at the source—to prevent stale `ALLOW`s.
6. Identify races between revocation, cache loaders, and cache puts.
7. Choose fail-open/fail-closed by sensitivity without turning Redis errors into authorization bypasses.
8. Apply Caffeine/Redis/Spring Security at the proper enforcement boundaries.
9. Test concurrency, dropped events, network partitions, JWT/session revocation, and observe revocation latency.

## 2. Authorization Is a Decision, Not a Simple Static Value

Logical model:

```text
decision = authorize(
    subject,
    tenant,
    resource,
    action,
    attributes,
    policy_state,
    environment
)

decision ∈ {ALLOW, DENY}
```

This two-state model applies **when sufficient evidence exists to decide**. Real operations must also distinguish `ERROR`/`INDETERMINATE`—such as unable to load policy, Redis timeout, or missing attributes. **Never turn `ERROR` into `ALLOW`.**

### 2.1. Factors that typically affect decisions

| Factor | Example | Impact if missing from cache key or invalidation |
| --- | --- | --- |
| Subject/principal | `user-123` | User B receives User A’s decision |
| Tenant/organization | `tenant-A` | Cross-tenant permission bleed |
| Resource type and ID | `document:D42` | `ALLOW` for D42 applied to D43 |
| Action | `READ`, `EDIT`, `DELETE` | Read permission becomes edit permission |
| Role/group membership | `finance-reviewers` | User who left group still gets `ALLOW` |
| Resource ACL/owner | Document owner changed | Old `ALLOW` survives ownership transfer |
| Policy/rule version | `policy-v19` | New rules deployed yet old decisions reused |
| Session/token state | Session logged out or token revoked | User retains access via old token |
| Environmental attributes | Time, IP, device, risk score | Context-aware rules misapplied |
| Data/state version | Profile locked, invoice finalized | Decision based on stale resource state |

**Good cache keys do not contain just `userId` and `resourceId`.** Yet cramming arbitrary context into keys blows up cardinality, complicates invalidation, and still fails if normalized inconsistently. For rapidly changing attributes, **bypass decision caching** or cache only stabler underlying facts.

### 2.2. RBAC, ABAC, and ReBAC carry different caching risks

- **RBAC** (*role-based*): users hold roles; roles grant actions. Revoking a role or removing a user from a group can affect many resources.
- **ABAC** (*attribute-based*): decisions depend on user/resource/environment attributes such as `ownerId`, `classification`, IP, time, or device posture. An attribute edit makes key-based invalidation tricky.
- **ReBAC** (*relationship-based*): access flows through graph edges—user belongs to project, project belongs to folder, folder holds document. Revoking one edge invalidates numerous downstream decisions.

No single TTL or evict-by-resource rule covers every model. **The blast radius of policy edits** dictates invalidation/revision scope.

## 3. Distinguish Three Cache Layers

```mermaid
flowchart TD
    R[Request: subject, resource, action] --> PEP[Policy Enforcement Point PEP]
    PEP --> DC{Decision cache}
    DC -- Valid ALLOW --> B[Business operation]
    DC -- No trustworthy decision --> PDP[PDP / Policy engine]
    PDP --> FACTS[Role, group, ACL, policy facts]
    FACTS --> FC{Facts cache}
    FC -- Miss or insufficient version --> SRC[(Authoritative permission source)]
    SRC --> FACTS
    PDP --> DC
    DC -- DENY --> X[403 or 404 per API contract]
    B --> DATA[Data cache Caffeine / Redis]
    DATA --> DB[(Business data source)]
```

### 3.1. Business data cache

`productViews:P42` or `documentBody:D42` holds DTOs/bodies. This cache reduces content-read costs; **it does not decide who may read**. Protected APIs must enforce proper authorization even when bodies hit Redis/Caffeine.

### 3.2. Permission facts/rules cache

For example:

```text
memberOf:tenantA:user123 -> [editors,finance]
resourceAcl:tenantA:D42 -> ACL revision 51
policy:tenantA -> policy revision 19
```

Caching facts helps the PDP evaluate decisions quickly, yet facts must still meet freshness contracts. Stale group memberships continue producing `ALLOW` even without decision caching.

### 3.3. Decision cache

```text
decision:tenantA:user123:document:D42:READ -> ALLOW
```

This is the highest-risk tier during revocations because it skips fact re-evaluation completely. Decision caches require far stricter **key scoping, revisions, expiry, bypasses, and failure handling** than ordinary body caches.

### 3.4. Never cache exceptions as decisions

```text
Policy DB timeout     ≠ Business DENY
Redis GET timeout     ≠ ALLOW
Missing attribute     ≠ ALLOW
Resource not found    ≠ Default permission denied
```

Systems may **return `DENY` safely to callers** when uncertain, yet metrics/logs must record `INDETERMINATE/ERROR` instead of pretending the policy engine confirmed the user lacks access. That distinction is vital during incident response and recovery.

## 4. Define “Timely Revocation” as a Measurable Contract

“Immediate revocation” is too vague technically. Specify:

1. **Effective point:** when the admin clicks revoke, when the policy DB commits, or when the auth service confirms?
2. **Scope:** block starting new requests, cut off active downloads, or abort already-running tasks?
3. **Deadline:** max 1 second, 5 seconds, or until TTL expires?
4. **Guarantee type:** hard invariant for every request, or p99 SLO with an error budget?
5. **Failure behavior:** may stale `ALLOW` ever be used when components fail?
6. **Geographic scope:** one JVM, one region, or all regions/DCs?

### 4.1. Four illustrative contract levels

| Level | Example contract | Typical design |
| --- | --- | --- |
| Eventual / low-sensitivity | Changes apply within 60s when healthy | Short TTL + event invalidation, measure p99 |
| Fast revocation with SLO | p99 post-commit requests denied within 2s | Durable events + ack/observability + versions/bounded fallback |
| No `ALLOW` for **new requests** after revoke | From commit onward, all new decisions verify latest revision | Authoritative/linearizable gate or fencing; never pure TTL |
| No operation **completes** after revoke | Checked at side-effect/commit point | Serialize permissions with operations at source; transaction/lock/version checks |

These are **illustrative tiers**, not universal SLAs. Ordinary document reads vs. money transfers demand different contracts.

### 4.2. Watch out for request start vs. completion times

```text
10:00:00.000  Request A starts and checks ALLOW v7
10:00:00.100  Admin commits REVOKE v8
10:00:00.300  Request A finishes read/write
```

If the contract restricts only **requests starting after commit**, A may complete validly. If the contract forbids **committing any side effect after revoke**, re-check permissions near commit with proper serialization/fencing. **A single cache lookup at request entry cannot enforce the second requirement.**

### 4.3. End-to-end revocation delay

For event-driven invalidation:

\[
D_{\text{revoke}} =
D_{\text{commit→publish}} +
D_{\text{delivery}} +
D_{\text{apply}} +
D_{\text{inflight}}
\]

Components can overlap depending on implementation; this is a budgeting model to locate latency, not a rigid formula across every path. If an event **drops completely**, `D_delivery` becomes unbounded. Best-effort Pub/Sub and long TTLs cannot deliver **hard guarantees** under this model.

Report **p50, p95, p99, and deadline breach counts**; if an action enforces a hard security invariant, back it with authoritative source verification rather than relying solely on attractive p99 charts.

## 5. Do Short TTLs Solve Revocation?

Suppose `ALLOW` is cached with `expireAfterWrite(30s)`:

```text
t=00s  Cache ALLOW for user123, D42, READ
t=01s  DB commits revoke
t=02s  Request hits stale ALLOW
...
t=30s  Cache entry expires per policy
```

Even when expiration works as expected, the **stale `ALLOW` window** approaches the full remaining TTL after commit. A 30-second TTL **fails** a “no ALLOW after commit” contract.

### 5.1. Approximate boundary formula

Given `TTL = T` and an entry written right before revocation:

\[
W_{\text{stale}} \lesssim T
\]

This is an **approximate bound** assuming TTL never extends/refreshes, no stale-on-error runs, and no key/version bugs exist. If refreshes extend stale `ALLOW`s past revocation, the window widens further. Hard guarantees require proving every read path obeys the policy, including during network partitions and in-flight work.

### 5.2. `expireAfterAccess` is dangerous for revoked rights

When every hit resets expiration (`expireAfterAccess`), a continuously accessed `ALLOW` entry can survive indefinitely if invalidation fails. For sensitive permissions, **never use idle TTL as a revocation bound**. Enforce hard expiry, versions, or authoritative checks.

### 5.3. TTL does not replace invalidation

Under eventual SLAs, TTL serves as a **safety net when events drop**. Under strict SLAs, TTL only caps cost and exposure in bounded modes; authorization still requires an adequate enforcement gate.

### 5.4. Negative TTLs carry risks too

Cached `DENY` entries can block newly granted users. That usually impacts availability/UX more than data confidentiality, yet can stall emergency workflows. Policy versions and invalidations must cover **both grants and revocations**.

## 6. Designing Cache Keys: Prevent Collisions and Missing Scope

Wrong:

```java
@Cacheable(cacheNames = "permissions", key = "#p0")
public boolean canRead(String resourceId) {
    // Actual decision depends on the logged-in user.
    return currentUserCanRead(resourceId);
}
```

Keying solely by `resourceId` returns User A’s decision to User B. Even fixing it to `userId + ':' + resourceId` omits **action, tenant, and conditional context**.

### 6.1. Common minimum key scope

```text
authorization-decision:v4:
tenantId:
subjectId:
resourceType:
resourceId:
action:
policyRevision:
membershipRevision:
resourceAclRevision:
credentialEpoch:
contextFingerprint
```

This is a **logical schema**. Production code does not need naive manual string concatenation; use immutable key records and canonical encoders.

### 6.2. Keys must reflect policy representation

For example, `canView(D42)` may also depend on:

- Has the user authenticated with MFA?
- Does the user hold an active finance role?
- Is the resource tagged `confidential`?
- Which tenant policy revision is active?
- Has the access token/session been revoked?
- Are IP, device, or time restrictions active?

When these inputs change across requests, **caching decisions by ID alone is unsafe**. Rather than stuffing raw IPs into keys (high cardinality/PII), **bypass decision caching** for policies relying on dynamic environment context.

### 6.3. Key scoping does not replace authorization

Adding `tenant` to Redis keys stops cache collisions, yet **does not authenticate tenant/user** or stop callers from spoofing tenant IDs. Subject and tenant must come from **trusted authentication context** and verify permissions against the actual resource.

### 6.4. Technical key requirements

- Use canonical representations with escaping/length-prefixing so delimiters in IDs cannot collide.
- Include schema versions for safe rollouts.
- Keep access tokens, passwords, raw claims, and sensitive PII out of logs, metrics, and keys whenever possible.
- In multi-tenant setups, clarify which `tenantId` owns and administers the resource’s policy.
- Guard against high-cardinality keys via admission/budgets so attackers cannot generate unbounded combinations.

## 7. Choosing What to Cache: Facts vs. Decisions

| Property | Cache ACL/role facts | Cache `ALLOW`/`DENY` decisions |
| --- | --- | --- |
| Stored value | Role memberships, ACL rows, policy versions | Specific evaluation outcome |
| Key cardinality | Per subject/resource/fact | Subject × resource × action × context |
| Invalidation on revoke | Affected facts must refresh | All affected decisions must expire/invalidate |
| Recompute cost | PDP still evaluates | Fastest hit |
| Failure risk | Stale facts can evaluate to wrong `ALLOW` | Stale `ALLOW` returned directly |
| Best fit | Slow facts with trustworthy revisions | Stable policies, clear scopes, controlled revokes |

In many systems, the safest effective balance is **caching stable facts** and having the policy engine evaluate against a **verified revision**. For security-critical policies over dynamic data, **never cache `ALLOW`** or cache only behind an online authoritative revision check.

### 7.1. Why not cache the entire resolved user-role graph?

User belongs to Group A; Group A belongs to Group B; Role B grants read across all project documents. When the user leaves Group A, thousands of decisions change. If caches store pre-flattened paths and decisions, invalidating `permissions:userId` misses downstream scopes.

For ReBAC, you typically need **graph/group-hierarchy revisions** or bounded cache scopes, plus tests checking which `ALLOW`s drop when a single edge is deleted.

### 7.2. Deny-by-default is not permanent `DENY` caching

Policy engines should deny whenever evidence is insufficient on sensitive systems. Yet **long-lived `DENY` caching** is a separate choice that can delay newly granted access. Separate **complete-evidence decisions**, **exceptions**, and **unpropagated grants** when choosing TTLs.

## 8. Two Practical Design Strategies

### 8.1. Strategy A: TTL + invalidation, accepting bounded eventual consistency

Fits when the business tolerates an explicit stale window:

```text
1. User requests READ D42
2. Spring / Caffeine / Redis looks up decision
3. Hit within TTL -> use decision
4. Miss -> PDP recomputes from facts/source
5. On policy change -> invalidation events sent to caches
6. On missed event -> hard TTL eventually expires entry
```

Strengths: low hit latency and lower PDP QPS. Weaknesses: **cannot guarantee immediate revocation** if events delay/drop, networks partition, or cached `ALLOW`s stay within TTL.

**Docs and APIs must publish the acceptable consistency window**; never describe this design as “instant revocation” without additional enforcement.

### 8.2. Strategy B: verified revision/epoch before using cached `ALLOW`

Every permission mutation increments an appropriate revision, and cached `ALLOW` decisions apply only when tied to a **revision verified from an authoritative source**:

```text
1. Request -> verify trusted identity/session
2. Read trustworthy revision/authorization snapshot
3. Look up cache key carrying that revision
4. Hit matching revision -> use decision
5. Miss -> PDP evaluates against matching snapshot
6. Revocation commit bumps revision -> old keys become unreachable
```

Pros: no need to enumerate every decision key to delete after revocation when **the new revision read is trustworthy**. Cons: every request may incur a fast authoritative read or a **revision lease** with an explicit freshness contract.

**Warning:** verifying revisions at request start still leaves a race:

```text
t1: Request reads revision v7
t2: Admin commits revoke v8
t3: Request uses cached ALLOW at key v7
```

To guarantee **no operation completes after revocation**, serialize/verify permissions at execution or commit time. Checking revisions before a cache hit alone does not close the **TOCTOU** (*time-of-check to time-of-use*) window.

## 9. Versions and Epochs: Design Around Sources of Change

Policies rarely share one single revision counter. Example:

```text
tenantPolicyRevision(tenantA)      = 19
subjectMembershipRevision(user123) = 72
resourceAclRevision(D42)           = 51
credentialEpoch(session-s7)        = 4
```

When an admin:

- Edits a tenant-wide rule → increment `tenantPolicyRevision`.
- Revokes a user’s membership → increment `subjectMembershipRevision`.
- Removes a document ACL entry → increment `resourceAclRevision`.
- Logs out/revokes a session → increment `credentialEpoch` or block `jti` online.

When cache keys include every revision affecting the decision, changing any one makes **old keys unreachable**, even before physical TTL/eviction sweeps them.

### 9.1. Choosing revision granularity: coarse vs. fine-grained

| Revision scope | Pros | Risks |
| --- | --- | --- |
| Deployment-wide | Simple, easy to prove generations advance | Every revoke misses all decisions, huge stampede |
| Per tenant | Narrower blast radius than global | One user change cools the entire tenant |
| Per user | Fits user memberships/roles | Misses resource ACLs and tenant-wide policies |
| Per resource | Fits resource owners/ACLs | Misses user group memberships |
| Multi-revision vector | Isolates exact change sources | Longer keys, multiple remote reads, version coherence |

**A resource revision alone does not cover user membership revocations.** Conversely, a user revision alone misses tenant-wide rules or ACL revocations on D42.

### 9.2. Revisions must be durable and monotonic

If `revision` drops from 72 back to 1 after failover, old cache entries can resurrect under recycled key generations. Revision stores need:

- Per-scope monotonic progression.
- Safe restart/failover/replay rules.
- No resets or collisions across Redis or DB migrations.
- Write access controls and integrity protection.
- Distinct key versions across incompatible policy semantics.

UUID generation tokens also prevent reuse collisions, yet require consistent issuance/reads and ordering rules for late events.

### 9.3. Revisions must be read at matching consistency

If the app caches `tenantPolicyRevision=19` in Caffeine for 5 minutes while the DB moved to 20, versioned keys **do nothing**: the app keeps looking up key 19. “Versioned cache keys” fail if versions themselves come from stale caches.

Options:

- Authoritative read per decision for high security.
- Time-bounded leases with an agreed max stale bound for eventual modes.
- Redis primary with vetted consistency/failure policies.
- Transactional gates in the resource store for strongly serialized mutations.

Never claim “Redis is fresher than Caffeine so it is always safe”: Redis replica lag, partitions, and DB–Redis dual-write races still exist.

## 10. Transactional Revocation with Durable Events

Safe revocations require an **authoritative source record**:

```mermaid
sequenceDiagram
    participant A as Admin
    participant S as Permission service
    participant DB as Policy DB / transaction
    participant OB as Outbox relay
    participant BUS as Durable event bus
    participant L1 as Caffeine L1 across JVMs
    participant L2 as Redis L2
    A->>S: Revoke user123 READ D42
    S->>DB: BEGIN; delete ACL; increment revision; insert outbox
    DB-->>S: COMMIT revision 52
    S-->>A: Revoke committed
    DB->>OB: Outbox entry available
    OB->>BUS: Publish revoke revision 52
    BUS->>L1: Invalidate / advance revision
    BUS->>L2: Invalidate / advance revision
    Note over L1,L2: Events help latency yet may arrive late
    Note over S,DB: Authoritative revision gate enforces strong decisions
```

Putting **ACL update, revision bump, and outbox record** in one DB transaction prevents committing permissions without a replayable event if the process crashes.

### 10.1. Illustrative revocation service

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PermissionAdministrationService {
    private final AccessGrantRepository grants;
    private final AccessRevisionRepository revisions;
    private final AccessOutboxRepository outbox;

    public PermissionAdministrationService(
            AccessGrantRepository grants,
            AccessRevisionRepository revisions,
            AccessOutboxRepository outbox) {
        this.grants = grants;
        this.revisions = revisions;
        this.outbox = outbox;
    }

    @Transactional
    public long revokeRead(
            String tenantId, String subjectId, String documentId) {

        // Repositories are application abstractions:
        // all steps must participate in the same DB transaction.
        grants.removeReadGrant(tenantId, subjectId, documentId);
        long revision =
            revisions.incrementDocumentAclRevision(tenantId, documentId);
        outbox.insertRevocation(
            tenantId, subjectId, documentId, "READ", revision);
        return revision;  // Transaction commits after method returns.
    }
}
```

Repositories and methods here are **not built-in Spring APIs**. `incrementDocumentAclRevision` requires atomic DB updates/locking so concurrent admins never lose increments (e.g., `UPDATE ... SET version = version + 1 RETURNING version` where supported).

**Returning `revision` from the method does not mean downstream consumers already applied it.** The transaction interceptor still has to commit, and the outbox relay publishes asynchronously afterward. If returning `200` to the admin promises “no request can ever see `ALLOW` again”, enforce synchronous gates or wait on contractual acknowledgements; **an async outbox never creates instant consistency by itself**.

### 10.2. Never dual-write DB and Redis like a fake transaction

Broken guarantee:

```text
UPDATE database ACL
SET Redis permission cache = DENY
Return 200
```

The process can crash between DB commit and Redis write, or Redis can succeed while DB rolls back. Two sequential commands do not make a distributed transaction.

Fix:

- DB is the source of truth holding revisions and transactional outboxes.
- Event propagation lowers latency with retries and deduplication.
- Strong decisions check authoritative revisions/gates without waiting on events.
- Monitor outbox backlogs and reconcile cache revisions against sources.

### 10.3. Events must be idempotent and resist reordering

```text
Revoke event revision 52 arrives first
Older grant event revision 51 arrives second
```

If consumers blindly overwrite local state with revision 51, stale `ALLOW`s return. Apply **monotonic max/update-if-newer** per scope with idempotency keys; in Redis use **atomic compare-and-set** (Lua/slot transactions/conditional logic) rather than racy `GET` then `SET`.

Events should carry `tenantId, resourceId, revision, eventId, eventType` and minimal metadata for invalidation—avoid embedding tokens, sensitive payloads, or full ACLs unless strictly necessary.

## 11. Races: Revokes and Loaders Rarely Follow Clean Order

### 11.1. Revoke first, old loader puts later

```mermaid
sequenceDiagram
    participant R as Request A
    participant C as Cache
    participant P as Policy DB
    participant W as Admin
    R->>C: Lookup user123:D42:READ
    C-->>R: MISS
    R->>P: Read policy v51 (ALLOW)
    W->>P: Revoke, COMMIT v52
    W->>C: Evict old key / publish invalidation
    R->>C: PUT ALLOW v51 (stale loader result)
    Note over C: With eviction only, ALLOW resurrects
```

Even well-timed **key evictions** lose to in-flight loaders. Mitigations:

- Version keys by revision and verify which revision was evaluated.
- Reject cache writes below a **min-accepted revision**.
- Optionally double-check revisions post-evaluation, though a TOCTOU gap remains.
- For sensitive actions, enforce authoritative checks at point of use/commit.
- Bound concurrency with per-key coalescing and deadlines.

### 11.2. Versions in keys help yet do not replace access control

```text
Decision v51 -> cached at key(..., rev=51)
Admin commits rev=52
New request fetches rev=52
Lookup key(..., rev=52) -> MISS -> evaluates under new policy
```

The v51 entry may linger in Redis yet stays unreachable to v52 lookups. That is the strength of **generation/versioned keys**. Even so, if a request reads stale revision 51 due to replica lag or cached revision pointers, stale `ALLOW` still gets served.

### 11.3. Check-then-act windows

```text
Request reads auth version 51 -> ALLOW
Admin commits revoke version 52
Request starts confidential data export
```

If the system must block **exports starting after commit**, checking revisions early in the request before revocation is insufficient. Place a **policy gate** right next to the action:

- Re-check revision/ACL immediately prior to launching the export.
- For mutations needing strict ordering, serialize mutation and revocation transactions via a shared **row lock/version condition**.
- Define behavior for long-running streams/downloads: periodic re-checks, cancellation tokens, or applying strictly to new requests.

**Cache TTLs offer no simple mechanism to abort an already-authorized operation.**

## 12. Strict Guarantees Require a Shared Consistency Boundary at Execution

Suppose two operations exist:

1. `revoke(user123, D42)` updates ACL/revision.
2. `approve(D42)` mutates state only while the user holds permission.

One design synchronizes both on **the same guard/ACL-version row**, checking permissions inside a transaction sharing the same serialization boundary as `revoke`. Conceptual sketch:

```sql
BEGIN;

-- Lock a guard row shared by both revoke and protected operations.
SELECT acl_revision
FROM document_access_guard
WHERE tenant_id = :tenantId AND document_id = :documentId
FOR UPDATE;

-- In the same transaction, verify current permission for subject/action.
-- Perform business UPDATE only if still ALLOW.

COMMIT;
```

When `revoke` locks that same row before altering policy, the DB serializes revocations against protected mutations. **Never copy-paste this SQL blindly as a universal guarantee**: correctness depends on isolation levels, every write path obeying the lock, lock ordering, avoiding cross-DB spans, and whether policies depend on group/tenant rows elsewhere.

For **sensitive reads**, holding DB locks on every read is rarely practical. Use strongly consistent authorization gateways, short-lived signed capabilities with epoch enforcement, or session limits—explicitly specifying SLAs and failure semantics.

### 12.1. Fencing tokens differ from cache expiration

Monotonic fencing tokens/revisions let resources **reject requests from stale token holders**, provided the execution sink actually checks tokens. An expired distributed lock lease never stops a stalled worker from sending requests; the sink must enforce fencing.

`sourceVersion`/fencing works only when **verified at the right boundary**; merely logging a token accomplishes nothing.

### 12.2. Weighing the cost of strong reads

An authoritative revision read per request raises latency and policy-store QPS; in exchange, it shrinks or eliminates stale windows per contract. Balance by:

- Caching expensive **policy evaluations** while keeping revision checks cheap.
- Using time-bounded locally verified leases when contracts permit bounded staleness.
- Classifying actions: low-sensitivity READs get short TTLs; ADMIN/EXPORT/TRANSFER require online checks.
- Coalescing multiple checks in the same scope during one request when transactional logic permits.

**Never apply the same cache policy blindly to every action.**

## 13. Caffeine and Redis: Two Tiers Mean Two Staleness Modes

```mermaid
flowchart TD
    REQ[Spring authorization guard] --> V[Read trusted revision / access snapshot]
    V --> L1[Caffeine decision L1 - single JVM]
    L1 -->|Miss| L2[Redis decision L2 - multi-JVM]
    L2 -->|Miss| PDP[Policy engine]
    PDP --> SRC[(Policy source)]
    SRC --> PDP
    PDP --> L2
    L2 --> L1
    L1 --> DEC{ALLOW / DENY}
    DEC -- ALLOW --> ACT[Protected operation]
    DEC -- DENY --> STOP[Reject]
```

This depicts a **custom-engineered multi-tier architecture**. Spring Cache’s `CompositeCacheManager` does not automatically provide L1→L2 read-through or coherent invalidation across providers.

### 13.1. Caffeine L1

- Each JVM maintains its own cache and expiration timeline.
- `expireAfterWrite`/`maximumSize` bound entry age and count.
- Evicting JVM A **does not evict** JVM B.
- Disconnected event subscribers or restarting pods can retain stale `ALLOW`s.
- Caffeine has no automatic visibility into DB ACL commits.

### 13.2. Redis L2

- Shares decisions across JVMs using matching keys/namespaces.
- Redis TTL/eviction caps memory footprint.
- Redis replicas can lag; reading replicas for strict revision checks breaks guarantees.
- Redis outages trigger misses/online fallbacks across all pods.
- Rolling serializer schema changes can break decision envelope decoding.

### 13.3. L1 TTL longer than L2?

```text
Redis L2 decision TTL = 10s
Caffeine L1 TTL       = 60s
```

A JVM can keep hitting `ALLOW` in L1 long after Redis expired and policy changed. **Short L2 TTLs do not protect L1.** For sensitive permissions, every tier serving `ALLOW` must honor the same revision/freshness contract.

### 13.4. Invalidation messages accelerate convergence; they are not source authority

Redis Pub/Sub, local event buses, or notification streams speed up L1 updates. Yet **classic Pub/Sub is not a durable queue and does not auto-replay to offline subscribers**. Relying solely on events leaves disconnected JVMs serving stale `ALLOW` until TTL (or even longer with access-based TTLs).

Combine:

- Durable outboxes/buses replaying missed events when consumers recover.
- Monotonic revisions with authoritative verification.
- TTLs as secondary SLA bounds.
- Health metrics tracking event lag and local revisions.

## 14. Behavior When Redis or Policy Stores Fail

An access policy must never sacrifice correctness for availability without explicit business approval.

| Failure event | Unsafe behavior | Sensitivity-aware approach |
| --- | --- | --- |
| Redis decision cache GET timeout | Default to `ALLOW` | Fall back to PDP/source via bulkhead, or deny |
| Policy DB unreachable for revision | Serve stale `ALLOW` indefinitely | Fail closed on sensitive actions; explicit degraded mode for low-risk |
| Group membership lookup error | Assume user stays in old group | Mark `INDETERMINATE`; grant no new access |
| Lost invalidation events | Trust local cache forever | Revision checks, hard TTL bounds, reconciliation |
| Redis SET/evict timeout | Assume invalidation succeeded | Retry/idempotent reconciliation; forbid stale hits violating contracts |
| Unexpired JWT yet revoked session | Verify JWT signature only | Online session epoch/revocation check when early revoke needed |

### 14.1. What is fail-closed?

For actions requiring permission verification, if valid `ALLOW` cannot be proven, **never execute the operation**. HTTP responses may return `503`/`403` per contract; in telemetry distinguish:

- `DENY` confirmed by policy.
- `INDETERMINATE` from infrastructure failure/missing facts.

Never leak internal stack traces or ACL details to users. For financial/admin operations, failing fast beats succeeding under revoked rights.

### 14.2. Where may fail-open be acceptable?

Systems with explicit risk sign-off for public content or ultra-low-risk reads may serve cached content within a hard stale window during policy outages. **This is never the default for security-sensitive permissions.**

Fail-open rules must be approved, strictly time-bounded, and monitored—never sharing one policy across public READs, confidential DELETEs, and financial TRANSFERs.

### 14.3. Timeouts and retries

When Redis hangs for 20ms, auto-retrying five times before falling back to the policy DB inflates API p99 and overloads the DB. Use shared request deadlines, bounded retries/backoff, circuit breakers, and bulkheads.

**Never cache timeout errors as `ALLOW` or long-lived `DENY`.** Reject the failing request without corrupting policy state due to transient downtime.

## 15. Configuring Bounded Caffeine Decision Caches

Local cache example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<DecisionKey, Decision> localDecisions =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(5))
        .recordStats()
        .build();
```

`DecisionKey` and `Decision` are application types defined below. This serves as a **capacity/TTL safety net**:

- `maximumSize` approximates entry count caps per eviction policy, **not exact heap bytes**.
- `expireAfterWrite` does not track DB permission commits.
- `recordStats` tracks hits/misses/evictions, not unauthorized `ALLOW`s.
- `Cache.get(key, loader)` coalesces same-key loads within one instance, **not distributed single-flight**.

For strong revocation requirements, lookup code **must fetch a trustworthy revision/authorization snapshot** before hitting the cache—or bypass decision caching; `expireAfterWrite(5s)` never guarantees “immediate”.

### 15.1. Should `refreshAfterWrite` be used?

Background refreshes reading stale facts can resurrect `ALLOW` after revocation. If used:

- Loaders must bind to explicit revisions and never put v7 into v8 keys.
- Never extend stale `ALLOW` past hard age caps.
- Bound executors/queues and source bulkheads.
- Refresh failures must never turn into indefinite `ALLOW`s.

For sensitive authorization, **cache miss + authoritative evaluation** is far easier to reason about safely than serve-stale-while-revalidate.

## 16. Example Typed Authorization Decisions with Revision Keys

This is an **illustrative design pattern**, not a full authorization library. It separates identity, snapshot loading, and policy evaluation:

```java
import java.util.Objects;

enum Action { READ, EDIT, DELETE, EXPORT }
enum Decision { ALLOW, DENY }

record AuthContext(
    String tenantId,
    String subjectId,
    String sessionId,
    String contextClass
) {}

record ResourceRef(String type, String id) {}

record RevisionVector(
    long tenantPolicyRevision,
    long membershipRevision,
    long resourceAclRevision,
    long credentialEpoch
) {}

record DecisionKey(
    String tenantId,
    String subjectId,
    String resourceType,
    String resourceId,
    Action action,
    RevisionVector revisions,
    String contextClass
) {}

record AccessSnapshot(
    RevisionVector revisions,
    boolean authenticated,
    boolean activeSession,
    java.util.Set<String> roles,
    java.util.Set<String> allowedActions
) {}

interface AuthoritativeAccessStore {
    // Must return a consistent snapshot per policy contract.
    // Never return stale versions when actions require strong revocation.
    AccessSnapshot load(
        AuthContext context, ResourceRef resource, Action action);
}

interface PolicyEngine {
    Decision evaluate(
        AccessSnapshot snapshot, AuthContext context,
        ResourceRef resource, Action action);
}
```

Caching decisions:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

final class VersionedAuthorizationService {
    private final AuthoritativeAccessStore store;
    private final PolicyEngine engine;
    private final Cache<DecisionKey, Decision> decisions =
        Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofSeconds(5))
            .build();

    VersionedAuthorizationService(
            AuthoritativeAccessStore store, PolicyEngine engine) {
        this.store = store;
        this.engine = engine;
    }

    Decision decide(
            AuthContext context, ResourceRef resource, Action action) {
        // AUTH: context comes from verified authentication; never from
        // unvalidated caller-supplied body/URL values.
        AccessSnapshot snapshot = store.load(context, resource, action);
        if (!snapshot.authenticated() || !snapshot.activeSession()) {
            return Decision.DENY;
        }

        DecisionKey key = new DecisionKey(
            context.tenantId(), context.subjectId(),
            resource.type(), resource.id(), action,
            snapshot.revisions(), context.contextClass());

        return decisions.get(key,
            ignored -> engine.evaluate(snapshot, context, resource, action));
    }
}
```

### 16.1. What this example guarantees—and does not guarantee

**Achieved when `store.load` is implemented properly:**

- Decision caches are queried strictly with the revision of the returned snapshot.
- When revisions change, new keys never hit old-revision entries.
- Each entry has a bounded TTL and local capacity cap.
- Inactive sessions never receive cached `ALLOW`.

**Not automatically guaranteed:**

- Whether `store.load` reads DB/Redis with linearizable freshness.
- Whether revocations committing right after `store.load` block point-of-use execution.
- Whether `contextClass` captures all dynamic ABAC attributes.
- Whether the policy engine secretly reads unkeyed external state outside the snapshot.
- Whether all app instances share identical schema/semantics versions.

If `store.load` errors or returns indeterminate state, production should **fail/deny per risk policy**, never falling back to unverified `ALLOW`. Note also `record` requires modern Java; adapt to your Java/Spring version.

### 16.2. Why put `roles` in the snapshot without putting them in the key?

This model assumes **`membershipRevision` increments whenever roles change** and the policy engine reads only version-tracked snapshot properties. If roles change without bumping the revision, old `ALLOW`s hit wrongly. That is an **invariant requiring tests**, not magic built into Java records.

If policies also inspect live device posture, IP, time, or risk scores per request, include a canonical **context fingerprint** or disable caching for those decisions.

### 16.3. Should you recheck after evaluation?

Re-reading revisions after policy evaluation catches revocations occurring **mid-evaluation**, curbing stale puts; yet a race remains between that re-check and the protected action. Never advertise double-checking as an absolute guarantee. For high-risk mutations, place the gate right next to commit/source.

## 17. Integrating Spring Security: Guards Must Run Even on Cached Data

An easy mistake:

```java
@Cacheable(cacheNames = "documents", key = "#p0")
public DocumentView readDocument(String documentId) {
    // Wrong if this is the only permission check.
    authorizationService.checkCanRead(documentId);
    return repository.loadDocumentView(documentId);
}
```

On `@Cacheable` hits, **the method body does not execute**, risking **bypassing permission checks**. Especially dangerous when keys carry only `documentId` across shared users.

**Never let cached bodies imply authorization.** Enforce a boundary that **every request crosses before retrieving content**, even when content sits ready in Caffeine/Redis.

### 17.1. Separating guards from data-caching services

This example uses Spring Method Security to illustrate a clean boundary:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("permissionGuard")
class PermissionGuard {
    private final VersionedAuthorizationService authorization;
    private final TrustedAuthContextResolver contextResolver;

    PermissionGuard(
            VersionedAuthorizationService authorization,
            TrustedAuthContextResolver contextResolver) {
        this.authorization = authorization;
        this.contextResolver = contextResolver;
    }

    public boolean canRead(Authentication authentication, String documentId) {
        // Resolver must reject anonymous/invalid/revoked credentials;
        // isAuthenticated() alone is insufficient in some setups.
        AuthContext ctx = contextResolver.resolve(authentication);
        return authorization.decide(
            ctx, new ResourceRef("document", documentId), Action.READ)
            == Decision.ALLOW;
    }
}
```

`TrustedAuthContextResolver` is an application interface/adapter extracting trusted `tenantId`, immutable subject ID, credential status, and context class from verified authentication context—**never taking `userId` from query strings**.

Boundary service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ProtectedDocumentService {
    private final DocumentViewCacheService views;

    ProtectedDocumentService(DocumentViewCacheService views) {
        this.views = views;
    }

    @PreAuthorize("@permissionGuard.canRead(authentication, #p0)")
    public DocumentView read(String documentId) {
        return views.loadPublicShape(documentId);
    }
}
```

Data is cached only behind the guard:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class DocumentViewCacheService {
    private final DocumentRepository repository;

    DocumentViewCacheService(DocumentRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "documentBody", key = "#p0")
    public DocumentView loadPublicShape(String documentId) {
        return repository.loadView(documentId);
    }
}
```

`DocumentView` and repositories are application types. The name `loadPublicShape` clarifies this is a **DTO safe to share among authorized callers**; it must contain no per-user watermarks, personalized fields, tokens, or caller-specific secrets. If bodies vary by tenant/role/locale, keys and policies must include those scopes too.

### 17.2. Is a single controller guard enough?

Not by default. Any other code path calling `DocumentViewCacheService` or the repository directly would bypass the guard. Ensure:

- Authorization enforced at **every public application boundary**—test REST, GraphQL, gRPC, background jobs, exports, and internal APIs.
- Keep data/cache services package-private/internal or protect them with their own guards.
- Never rely on method naming for security.
- Verify calls go through Spring proxies/Method Security (self-invocation bypasses advice).
- Apply defense-in-depth at DB/resource gates for critical mutations.

### 17.3. Why not put `@PreAuthorize` and `@Cacheable` on the same method?

Stacking multiple Spring AOP advisors on one method introduces **advisor ordering** and proxy subtleties. If caching advice short-circuits outside security advice, security checks fail to run as intended. Behavior varies with configuration and framework versions.

**Easier to verify:** keep `@PreAuthorize` on an **outer boundary method** calling a separate `@Cacheable` service, and write integration tests proving **cache hits still execute the guard**. Never rely on assumed untested AOP ordering.

### 17.4. Never grant access on exceptions

`permissionGuard.canRead(...)` can fail due to policy-store or identity-resolution errors. For sensitive actions, error paths must **never yield `ALLOW`**—handle with controlled exceptions/denials instead of catching everything and returning `true` to “preserve uptime”.

## 18. JWT, Session, and Credential Revocation Are Also Cache Invalidation

A self-contained signed JWT might carry:

```json
{"sub":"user123","tenant":"tenantA","roles":["viewer"],"iat":1781511000,"exp":1781514600}
```

This is an **illustrative payload**, not a real token; signatures and other claims are omitted. If servers verify only signature and `exp` **without checking online permission/session state**, tokens stay valid until expiry even after roles are revoked.

### 18.1. Common mechanisms

| Mechanism | How it works | Limitation |
| --- | --- | --- |
| Short access-token TTL | Limits lifetime of stale tokens | Does not revoke before `exp` |
| Server-side session invalidation | Server verifies active session | Needs sufficiently fresh store/check |
| Token `jti` denylist | Blocks specific tokens until `exp` | Requires online denylist checks and outage handling |
| Subject/session epoch | Token carries epoch; gateway compares to authoritative epoch | Stale epoch reads still delay revocation |
| Opaque token introspection | Queries auth server as needed | Adds latency/availability dependency; introspection cache TTL governs staleness |
| Short-lived capability/fencing | Resource verifies capability/version | Must guard issuance, expiry, revocation, and point-of-use |

### 18.2. A valid token does not mean current permissions

`JWT signature valid` proves token integrity from the issuer; it **does not prove** current group memberships or ACLs. Token lifetime and permission cache lifetime are distinct windows.

For example:

```text
Token exp in 15 minutes
Permission cache TTL 30 seconds
Admin revokes group membership at minute 2
```

If the app trusts the 15-minute JWT role claim without re-checking, dropping decision cache TTL from 30s to 1s **does nothing** about the stale claim. Implement online role/session epoch verification or keep mutable permissions out of long-lived tokens.

### 18.3. Never cache raw tokens/secrets as keys

Redis keys holding raw JWTs leak through logs, dashboards, snapshots, or command traces. Prefer **scoped opaque token IDs/hashed `jti`s** storing minimal metadata; hashes still carry low-entropy risks and never replace ACLs/TLS.

Access to the decision-cache Redis itself is a security surface: enforce network isolation, TLS where needed, ACLs/auth, namespaces, and strict write permissions. Anyone able to inject `ALLOW` into Redis bypasses security even when the policy DB is intact.

## 19. Layered Authorization and Check Ordering

A data-read request can pass through:

```text
1. TLS/session/token authentication
2. Credential/session revocation check
3. Subject/tenant binding from trusted context
4. Resource existence/identity and authorization scope
5. Policy decision at appropriate revision
6. Data read (Caffeine/Redis/DB)
7. Optional re-check at sensitive operation boundary
8. Audit decision/operation (without logging sensitive data)
```

### 19.1. Authentication precedes authorization

An old cached `ALLOW` for `user123` must never substitute for verifying current tokens/sessions. Unauthenticated callers must never pass `userId=user123` and ride a warm cache grant.

### 19.2. Resource existence and 403/404

Endpoints often return `404` instead of `403` for unauthorized resources to prevent existence enumeration. That is an **API/security contract**, not an excuse to cache “not found” under an unscoped key.

```text
User A unauthorized for D42 -> response 404 (masking)
User B authorized for D42   -> response 200
```

Caching 404 under shared `document:D42` causes User B to wrongly receive 404. Caller-dependent 403/404 results must be properly scoped or recomputed.

### 19.3. Authorizing after cache hits can be too late

If a controller loads a Redis body before checking permissions, sensitive data may already be deserialized, logged, traced, or passed into side effects prior to denial. Enforce authorization **before accessing or exporting sensitive data**, per your threat model.

### 19.4. Data caches are not ACLs

Never rely on obscure Redis keys for access control. Cache keys optimize lookups, not security boundaries; authorization and tenant isolation must be enforced independently.

## 20. Negative Decisions: `DENY` Must Also Clear on Grants

Suppose:

```text
10:00:00  User A lacks EDIT on D42 -> DENY cached
10:00:05  Admin grants EDIT on D42 -> DB commits
10:00:06  User A still gets DENY from cache
```

Stale `DENY` blocks **newly granted permissions**, breaking workflows even though it rarely leaks data. Still, not every environment tolerates stale `DENY`: emergency access accounts may need prompt activation.

### 20.1. Asymmetric TTL considerations

| Decision | Risk when stale | Illustrative policy |
| --- | --- | --- |
| `ALLOW` | Data leaks, unauthorized actions post-revoke | Very short TTL or verified version/online enforcement |
| `DENY` | Blocks newly granted users | Short TTL and grant invalidation |
| `INDETERMINATE` | Masks infra outages if cached as decision | Never cache as durable `ALLOW`/`DENY` |

### 20.2. Resource-wide negative caching creates holes

User A’s `DENY` must never become “document D42 does not exist” for everyone else. User B may still hold valid access. Under 404 masking, decision caches must remain caller/scope-bound without leaking metadata.

### 20.3. Grant events need the same care as revoke events

If `GRANT revision 52` arrives after `REVOKE revision 53`, the older event must never overwrite current state. Attach revisions to events and apply monotonically or fetch fresh source snapshots on mismatches.

## 21. Preventing Stampedes During Broad Invalidations

A tenant policy revision bump can obsolete 100,000 decision keys at once. Within 1 second after commit, all 20 JVMs miss together.

```text
Before revoke:
  20 JVMs, 5,000 authorization requests/s fleet-wide
  95% cache hit -> ~250 PDP evaluations/s

After tenant policy revision bump:
  new cache key generation, hit rate drops briefly
  Up to ~5,000 PDP evaluations/s without coalescing
```

**This hypothetical scenario** illustrates load impact. If the PDP/source handles only 1,000 evaluations/s comfortably, one revoke triggers widespread authorization failures.

### 21.1. Protections

- Caffeine `Cache.get(key, loader)` or single-flight coalescing same-key calls **within one JVM**.
- Redis/shared coordination where justified, yet never serve stale `ALLOW` merely due to lock contention.
- Global policy-evaluation bulkheads/rate limits allocating capacity fleet-wide.
- Bounded queues and request deadlines: avoid piling up millions of pending auth checks.
- Balance coarse vs. granular revisions between invalidation correctness and blast radius.
- Selective warm-up **strictly for non-sensitive facts**, never pre-approving arbitrary user/resource pairs.
- **Fail closed** on sensitive actions when the PDP is unreachable instead of serving stale `ALLOW`s indefinitely.

### 21.2. Never stretch TTLs to cure security load storms

Extending `ALLOW` TTL from 5s to 10m boosts hits and lowers PDP load, at the cost of dangerous stale windows. Scale source capacity, add single-flight, or partition revisions before weakening security SLAs.

### 21.3. Stampedes differ from “unauthorized”

If an overloaded PDP rejects requests because access cannot be verified, that is an **availability failure**, not proof of a valid policy `DENY`. Dashboards must separate unauthorized from indeterminate/unavailable.

## 22. Cardinality and Cost of Permission Caching

Decision keys across subject × resource × action scale massively:

```text
10,000 subjects
× 100,000 resources
× 4 actions
= 4,000,000,000 potential decision combinations
```

Not all 4 billion will be cached, yet caching every incoming combination (including attacker probes) evicts hot entries and bloats Redis memory/CPU.

### 22.1. Size budgets to the real working set

Suppose 50,000 active decision entries per JVM averaging 350 bytes (key+value/overhead estimate):

```text
50,000 × 350 B = 17,500,000 B ≈ 16.69 MiB/JVM
20 JVMs × 16.69 MiB ≈ 333.8 MiB fleet total
```

Numbers are illustrative; profile actual Java object graphs, Caffeine metadata, reference sizes, GC, and serializers with a heap profiler. `maximumSize` bounds policy entry counts, not exact heap bytes.

### 22.2. Caffeine, Redis, and coexisting versions

Versioned keys leave v51 entries occupying space briefly after switching to v52. TTL/eviction caps residual storage; during widespread namespace rollouts, account for memory multipliers and cleanup strategies.

### 22.3. Cache admission

Skip caching decisions that:

- Occur rarely (one-off keys) and evaluate cheaply.
- Depend on rapidly shifting IP/geo/device posture.
- Govern high-revocation actions lacking a trusted revision gate.
- Produce oversized payloads or unstable context fingerprints.

**Not every permission check belongs in Redis.** Weigh latency, PDP QPS, memory, and stale risk.

## 23. Example Latency and Cost Calculation

Assume steady state:

```text
Authorization requests       = 3,000/s
Decision cache hit           = 90%
Local hit latency            = 0.3 ms
PDP evaluation on miss       = 15 ms
Trusted revision check       = 2 ms per request
```

With verified revisions + decision caching, simplified average latency (ignoring queueing/overhead):

\[
T_{\text{avg}} \approx T_{\text{revision}} +
     hT_{\text{hit}} + (1-h)T_{\text{miss}}
\]

Plugging in numbers:

```text
T_avg ≈ 2 + 0.9 × 0.3 + 0.1 × 15
      ≈ 3.77 ms
```

Compared to running 15ms PDP evaluations on every request, average latency drops nicely. Yet **the 2ms revision check still runs on every request**, and 3.77ms is **not** p99, does not prove safety, and excludes saturation during revision bumps.

### 23.1. What if revision checks themselves are cached 30 seconds?

Latency drops further, yet **you lose the assumption that every request sees the latest revision**. The system reverts to TTL-bounded staleness on revision caches, and latency formulas can no longer prove strict revocation bounds.

### 23.2. When Redis or policy DB fails

When revision checks must be online, backend outages can reject sensitive requests. That is an explicit trade-off between **availability and revocation freshness**. Invest in revision-store capacity, redundancy, fault tolerance, and deadlines—never solve outages with unbounded cached `ALLOW`s.

### 23.3. Measure end-to-end costs

Total cost spans:

- Policy evaluation CPU, role/ACL joins.
- Redis network/serialization/connection waits.
- Caffeine heap/GC.
- Durable event publishing and consumer lag.
- Authorization denial/error rates and business conversion impact.
- Security incidents/violations from stale `ALLOW`s.

Optimizing for **one metric alone** (hit rate or Redis call count) leads to bad decisions.

## 24. Securing Cache Infrastructure and Event Pipelines

Decision caches hold no document bodies yet remain **security-sensitive data**. An attacker able to inject `ALLOW` into the cache alters authorization outcomes.

### 24.1. Isolate Redis boundaries

- Protect networks and Redis credentials via secret management.
- Enforce TLS per deployment/network requirements.
- Scope Redis ACLs/namespaces/command permissions per service; stop unrelated apps from writing decision keys.
- Enforce retention/TTLs and secure backups/snapshots containing permission state.
- Keep raw access tokens, permission graphs, and sensitive PII keys out of logs.
- Separate public data caches from authorization stores if threat models demand.

### 24.2. Event bus and outbox security

- Authenticate publishers/consumers; never allow arbitrary producers to emit `GRANT`/`REVOKE`.
- Include event ID, revision, schema version, and correlation ID as needed.
- Enforce deduplication, retries, and dead-letter handling so events are never silently dropped.
- Monitor consumer lag, last applied revision, backlog, and retry failures.
- On detecting revision gaps, fetch authoritative snapshots rather than assuming all events arrived.

### 24.3. Auditing

Revocation audits should record:

```text
who initiated revocation (trusted admin identity)
tenant/resource/action scope
source commit timestamp and revision
outbox eventId and dispatch state
consumer progress/ack where required
effective enforcement confirmation per SLA
```

Audits provide operational evidence, not active enforcement. Keep raw document contents and tokens out of audit logs, and control audit-read permissions tightly.

## 25. Unit Tests: New Revisions Make Stale Decisions Unreachable

JUnit 5 example using section 16 types; **requires no Redis** to illustrate versioned keys. This test intentionally mocks `store.load` to always return the latest trusted snapshot.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class VersionedAuthorizationServiceTest {
    private static final AuthContext USER =
        new AuthContext("tenantA", "user123", "session7", "stable");
    private static final ResourceRef DOCUMENT =
        new ResourceRef("document", "D42");

    @Test
    void revokeRevisionMakesOldAllowKeyUnreachable() {
        AtomicReference<AccessSnapshot> current =
            new AtomicReference<>(new AccessSnapshot(
                new RevisionVector(19, 72, 51, 4),
                true, true, Set.of("viewer"), Set.of("READ")));

        AtomicInteger evaluations = new AtomicInteger();
        AuthoritativeAccessStore store =
            (context, resource, action) -> current.get();
        PolicyEngine engine = (snapshot, context, resource, action) -> {
            evaluations.incrementAndGet();
            return snapshot.allowedActions().contains(action.name())
                ? Decision.ALLOW
                : Decision.DENY;
        };
        var service = new VersionedAuthorizationService(store, engine);

        assertEquals(Decision.ALLOW,
            service.decide(USER, DOCUMENT, Action.READ));
        assertEquals(Decision.ALLOW,
            service.decide(USER, DOCUMENT, Action.READ));
        assertEquals(1, evaluations.get()); // Reuse same revision key.

        // Simulate revocation commit with revision 52 snapshot.
        current.set(new AccessSnapshot(
            new RevisionVector(19, 72, 52, 4),
            true, true, Set.of("viewer"), Set.of()));

        assertEquals(Decision.DENY,
            service.decide(USER, DOCUMENT, Action.READ));
        assertEquals(2, evaluations.get());
    }
}
```

**Interpreting results accurately:** this proves **when the returned revision advances**, v51’s `ALLOW` is not reused for v52. It **does not prove** database revisions are read linearizably, revoke events never drop, or pre-revoke operations cannot finish post-revoke.

### 25.1. Test that snapshot store errors never blindly reuse stale `ALLOW`

```java
import java.util.concurrent.atomic.AtomicBoolean;

@Test
void sourceFailureDoesNotAutomaticallyReuseOldAllow() {
    AtomicBoolean failSource = new AtomicBoolean(false);
    AccessSnapshot granted = new AccessSnapshot(
        new RevisionVector(19, 72, 51, 4),
        true, true, Set.of("viewer"), Set.of("READ"));

    AuthoritativeAccessStore store = (ctx, resource, action) -> {
        if (failSource.get()) {
            throw new IllegalStateException("revision source unavailable");
        }
        return granted;
    };
    PolicyEngine engine = (snapshot, ctx, resource, action) ->
        snapshot.allowedActions().contains(action.name())
            ? Decision.ALLOW : Decision.DENY;
    var service = new VersionedAuthorizationService(store, engine);

    assertEquals(Decision.ALLOW,
        service.decide(USER, DOCUMENT, Action.READ));
    failSource.set(true);

    assertThrows(IllegalStateException.class,
        () -> service.decide(USER, DOCUMENT, Action.READ));
}
```

This is a **test method snippet** to add to the class above, using its `USER`/`DOCUMENT` constants and imports. In production, translate exceptions into controlled `503`/deny responses without exposing stack traces or ACL details. The essential point is **never returning `ALLOW` simply because a prior copy was cached when revision checks fail**.

### 25.2. Test membership and tenant policy changes

Beyond resource ACLs:

```text
1. Cache ALLOW at (policy=19, membership=72, acl=51)
2. User leaves role -> membership=73, ACL stays 51
3. New key misses -> evaluates to DENY

4. Admin updates tenant policy -> policy=20
5. Key policy=19 must not match policy=20
```

This catches a frequent bug: keying only on `resourceAclRevision` leaves `ALLOW` hitting after role removal.

### 25.3. Test grant after DENY

```text
Initial snapshot: membership=73, allowedActions=empty -> DENY
Grant commit:     membership=74, allowedActions={READ}
Next request:     key revision 74 -> ALLOW, never reuse DENY 73
```

Never test revocations alone; **grant consistency** also matters to users.

## 26. Integration Tests: Verifying Timely Revocation End-to-End

Cache-key unit tests verify only one piece. To back production revocation promises, test **source transactions, multiple JVMs, event buses, Redis/Caffeine, Spring Security, and protected operations**.

### 26.1. Two-instance test

```text
App A and B each have Caffeine L1
Shared Redis L2
Shared Policy DB

1. User123 READs D42 via A -> ALLOW cached
2. User123 READs D42 via B -> ALLOW cached
3. Admin revokes READ, commits revision 52
4. Immediately post-commit, send requests to A and B
5. Measure any ALLOWs past the contractual cutoff
6. Verify compliance with defined SLA
```

For p99 ≤2s contracts, measure latency from commit until **all read paths honor the new policy** under trustworthy clocks/correlation events. For **hard invariants**, never let p99 hide invalid requests.

### 26.2. Fault injection for bugs unit tests miss

| Fault | Controlled simulation | What to prove |
| --- | --- | --- |
| Caffeine L1 still holds `ALLOW` | Target warm JVM | L1 never bypasses revisions/guards |
| Redis replica lag | Force remote read path to see old version | Strong mode never accepts stale replica as `ALLOW` |
| Pub/Sub subscriber offline | Kill event subscriber on one JVM | Durable replay or online checks still block stale `ALLOW` |
| Event v52 arrives before v51 | Invert delivery order | Monotonic apply; never regress revisions |
| Slow outbox relay | Delay post-commit publishing | Strong contracts stay intact without instant events |
| Post-commit process crash | Crash before live notification | Outbox/reconciliation preserves revocation |
| Slow `ALLOW` loader | Pause loader via latch, revoke, release | Stale `ALLOW` never populates under new revision |
| Redis GET timeout | Inject network fault | Sensitive actions never fail-open |
| Policy DB unavailable | Stop test source | `INDETERMINATE` never turns into `ALLOW` |
| Old access token | Revoke session/epoch | Valid signature alone never bypasses online check |
| Multi-tenant policy edits | Bump one tenant | Other tenants’ permissions stay untouched |
| RBAC group removal | Drop membership | All affected resources deny within SLA |
| ReBAC graph edit | Delete group/folder edge | Indirect decisions invalidate properly |
| Grant after deny | Grant new permission | Old `DENY` never blocks grants past SLA |
| Principal switch in session | Change principal/tenant | Never reuse previous user’s cache entries |
| Same resource ID across tenants | D42 in tenant A and B | Zero cross-tenant leakage |

### 26.3. TOCTOU tests at the business boundary

For strongly guaranteed mutations:

```text
Thread 1: authorizes operation at ACL revision 51
Thread 2: revokes ACL, commits revision 52
Thread 1: attempts to commit mutation
```

Tests must verify **whether protected mutations commit against contract**. Use `CountDownLatch`/barriers to control interleaving against real DB transactions; never rely on `Thread.sleep(100)` guesses.

Without proper transactions, locks, or fencing, caches can invalidate cleanly while an already-authorized mutation still commits post-revoke.

### 26.4. Verifying Spring protection boundaries

Verify at minimum:

- First READ misses cache, authorized user → 200.
- Second READ hits body cache, authorized user → 200.
- Revoke access while body remains in Redis → request blocked per contract; **cached body never implies access**.
- Different unauthorized caller, same document ID → blocked.
- Spoofed tenant/user ID in URL/header → no privilege escalation.
- Alternative service entry points → guards still execute.
- Self-invocation/async/GraphQL/internal APIs → protection intact.
- Serialization and logs expose no cached content prior to authorization.

### 26.5. Never run reckless fault injection in production

Killing Redis/policy DBs or revoking live permissions causes severe outages. Use isolated test infra, controlled canaries, synthetic users, and dummy resources with explicit rollbacks, bounded blast radius, and audit trails.

## 27. Metrics: Revocation Lag Matters More Than Hit Rate

### 27.1. Suggested metrics

```text
authorization_decision_total{
    action, resource_class, outcome=allow|deny|indeterminate}
authorization_decision_duration_seconds{action,source}
authorization_cache_lookup_total{tier,result=hit|miss|error}
authorization_cache_load_duration_seconds{tier}
authorization_revision_read_duration_seconds{source}
authorization_revision_age_seconds{scope}
authorization_revocation_committed_total{scope}
authorization_revocation_effective_delay_seconds{scope}
authorization_revocation_sla_violation_total{action}
authorization_outbox_backlog{scope}
authorization_event_delivery_lag_seconds{consumer_group}
authorization_event_replay_total{result}
authorization_stale_allow_blocked_total{action}
authorization_source_error_total{source}
authorization_fallback_rejection_total{action}
authorization_policy_evaluation_inflight{cluster}
api_request_duration_seconds{route}
```

These are **custom instrumentation patterns**, not built-in outputs from Caffeine/Redis/Spring Security. Some metrics like `stale_allow_blocked_total` require reliable version comparisons/audits; never default them to “0” and assume safety.

### 27.2. Defining “effective delay” properly

`revocation_effective_delay` needs an **observable condition**: e.g., from DB commit v52 until every in-scope PEP stops returning v51 `ALLOW` for new requests. Without synthetic probes or acknowledgements, you measure only **consumer delivery lag**, not whether APIs actually stopped allowing access.

Across regions/DCs with clock skew, track correlation IDs and per-component monotonic intervals; cross-machine wall-clock measurements require synchronized clocks and error bounds. Classify in-flight requests per section 4 contracts.

### 27.3. Hit rate alone misleads

Suppose:

```text
Authorization check requests:    100,000
Valid cache hits:                 98,000
Misses:                            1,500
Provider errors:                     500
Unauthorized ALLOW after revoke:       3
```

The hit rate looks stellar, yet **3 unauthorized `ALLOW`s** can constitute a critical security breach. Never hide correctness flaws behind average performance numbers.

### 27.4. Keep sensitive data out of telemetry

Never attach `subjectId`, `resourceId`, raw tokens, document titles, or ACL details as metric labels due to cardinality and privacy. Store those identifiers in **access-controlled audit logs with bounded retention** when investigation requires them, tracking who reads audit records too.

## 28. Runbook: User Still Has Access After Revocation

**Step 1 — Confirm scope and timing.** When did revocation commit, at which revision, for which user/session/resource/action/tenant? Did the allowed request start before or after commit, or was it an open download?

**Step 2 — Trace enforcement.** Did the request cross `@PreAuthorize`/security filters/permission guards, or hit an unprotected cached method directly? Was an internal API/export job bypassed?

**Step 3 — Verify trusted identity.** Did user/tenant come from verified authentication context or untrusted headers/bodies? Are JWTs/sessions revalidated after revocation?

**Step 4 — Check revisions.** Is source DB at v52 while JVMs read v51? Check stale Caffeine revision caches, Redis replica lag, stale policy snapshots, or event delays. Compare key schemas/versions.

**Step 5 — Inspect cache tiers.** Which JVMs hold `ALLOW` in Caffeine L1, does Redis L2 hold old keys, or did stale-on-error / `refreshAfterAccess` extend lifetimes?

**Step 6 — Inspect event pipelines.** Did the outbox publish? Check consumer lag/gaps/retries and whether v51 overwrote v52.

**Step 7 — Check loader races.** Did a policy evaluation start pre-revoke and put `ALLOW` post-invalidation? Are decision keys versioned by revision?

**Step 8 — Inspect protected operations.** When access revoked after initial checks, do operations enforce final gates or transactional fencing?

**Step 9 — Contain the incident.** For sensitive actions, switch cleanly to authoritative verification/fail-closed; never blindly run Redis `FLUSHALL` or wipe entire caches without source capacity.

**Step 10 — Remediate and verify.** Add race regression tests, effective-delay dashboards, audits, and rollback plans. Write postmortems distinguishing **authz correctness bugs** from **availability failures**.

### 28.1. When lowering TTL fixes nothing

If ACLs are revoked yet stale JWT claims remain trusted for 15 minutes, cutting Caffeine TTL to 1 second merely makes the system **recompute the same stale `ALLOW`** from stale claims. Fix the source/facts/revision contract instead.

### 28.2. When “clear all caches” worsens the outage

Flushing all decision caches at once can flood the DB with policy evaluations, locking out legitimate users or forcing unsafe fail-open switches. Use scoped generation bumps, bulkheads, canaries, and designed replays/reconciliation.

## 29. Lab Exercise: Building Read-Permission Caching with Bounded Revocation

### 29.1. Context

A SaaS system runs:

```text
Tenant A and Tenant B
Users across multiple groups
Per-tenant private documents with user/group ACLs
Read, Edit, Delete, Export actions
Spring Security + Spring Boot
Caffeine decision caches on 10 JVMs
Shared Redis L2
PostgreSQL policy DB + transactional outbox
```

Illustrative requirements:

- Internal document `READ` tolerates a 2s p99 revocation SLA when healthy, yet must handle source outages safely.
- Sensitive `DELETE` and `EXPORT` must never run without verifying current permissions under a strict contract.
- Role/group edits, ACL edits, tenant policies, and session revocations must all take effect.
- Never return document contents to unauthorized callers just because the Redis body cache hit.

### 29.2. Tasks

1. Diagram PEP/PDP, authn, policy sources, L1/L2, event paths, and protected data paths.
2. Define per-action security contracts: effective points, max staleness, source errors, and in-flight behavior.
3. Enumerate every attribute affecting decisions and decide which parts may be cached.
4. Design collision-free `DecisionKey`s covering tenant/subject/resource/action/revisions.
5. Define `RevisionVector` holding tenant policy, membership, ACL, and credential epoch.
6. Implement mock `AuthoritativeAccessStore` and `PolicyEngine`, proving `ALLOW` flips to `DENY` on revision bumps.
7. Add `@PreAuthorize` boundaries so body caches cannot bypass permission checks.
8. Implement transactional DB revocations with version bumps and outboxes in tests.
9. Build idempotent event consumers with monotonic revisions and restart replay.
10. Test dropped/late events, Redis timeouts, policy DB outages, multiple JVMs, and revoked JWTs.
11. Use latches to simulate a v51 loader putting after v52 commits.
12. For `DELETE`, test source/transactional gates blocking post-revoke side effects per contract.
13. Measure p99 auth latency, PDP QPS, cache footprint, event lag, and unauthorized `ALLOW` count.
14. Design a rollback plan when a policy edit triggers a tenant-wide miss storm.

### 29.3. Acceptance matrix

| Scenario | Passing criterion |
| --- | --- |
| Authorized user, current revision | `ALLOW` per policy; valid cache hits |
| Same document, different user | Never reuses previous user’s decision |
| Same document, different tenant | Zero cross-tenant data/decision leakage |
| `READ` revoked after DB commit | Blocked within defined SLA |
| User leaves group | Membership revision invalidates old decisions |
| Resource ACL changes | Resource ACL revision changes keys |
| Tenant policy changes | Tenant policy revision covers affected decisions |
| Session revoked, JWT unexpired | Online credential check rejects session |
| `DENY` first, `GRANT` later | New key/revision permits under new policy |
| Events dropped/delayed | Strong actions still hit online gates; eventual mode stays within SLA |
| Events out of order | Old revisions never overwrite newer revisions |
| Loader v51 writes after v52 invalidate | Guards/new keys block stale `ALLOW` |
| Redis fails | Sensitive permissions never fail open |
| Policy source fails | Returns `INDETERMINATE`/controlled rejection, never `ALLOW` |
| Decision hit and Redis body hit | Guard still executes before returning content |
| Protected `DELETE` after revoke | Source/commit boundary blocks per strong contract |
| Massive version bump | PDP/DB protected from overload via rate limits |
| High cache key cardinality | Entry budgets/admission bound memory |
| Audits/metrics | Accurately report effective revocation delay and error outcomes |

### 29.4. Result reporting

Record:

```text
Authorization contract:
  READ: stale SLA ..., fallback ...
  DELETE: enforcement gate ..., commit semantics ...

Cache:
  Caffeine maximumSize ..., expireAfterWrite ...
  Redis TTL ..., serialization ..., namespace ...
  Revision source consistency ...

Load/failure tests:
  healthy auth p50/p95/p99 ...
  revocation effective delay distribution ...
  stale ALLOW count ...
  Redis outage deny/indeterminate ...
  policy DB outage deny/indeterminate ...
  PDP QPS peak on revision bump ...

Consistency:
  commit -> outbox -> event -> local revision ...
  in-flight operations classification ...
  remaining gaps / risk acceptance ...
```

Never fabricate benchmark numbers in production reports. Meaningful results come from tests using representative workloads, replica topologies, and fault injection.

## 30. Common Mistakes

**Mistake 1: “Caching permissions works just like caching product names.”** Stale `ALLOW` directly enables unauthorized access; freshness is part of the security contract.

**Mistake 2: “60-second TTL means immediate revocation.”** `ALLOW` stays valid until expiry—or longer if refreshed.

**Mistake 3: “`expireAfterAccess` sets a hard revocation limit.”** Steady hits keep stale `ALLOW` alive indefinitely without hard expiry.

**Mistake 4: “Redis Pub/Sub guarantees all JVMs receive revocations.”** Offline subscribers miss messages; standard Pub/Sub lacks durable replay.

**Mistake 5: “Deleting the Redis key is enough.”** Caffeine L1 inside each JVM can still serve stale `ALLOW`.

**Mistake 6: “Versioned keys suffice even if versions are cached 5 minutes.”** Apps keep querying old revisions and hitting old `ALLOW`s.

**Mistake 7: “Changing resource ACL revision revokes role memberships too.”** User, group, and tenant policies need distinct revision scopes.

**Mistake 8: “Deleting one direct grant guarantees `DENY`.”** Users holding access via other roles/groups/owners/policies may still evaluate to `ALLOW`. Define source revocation semantics clearly.

**Mistake 9: “Keying only by `documentId` works for all users.”** Permissions depend on subject, tenant, action, and context.

**Mistake 10: “Putting `username` in keys is secure.”** Usernames can change or be recycled; use stable trusted principal IDs and full scopes.

**Mistake 11: “`403` and `404` share one negative cache across callers.”** Unauthorized/masked not-found depends on the caller and can disclose resources.

**Mistake 12: “A validly signed JWT proves roles were not revoked.”** Token claims can stay stale until `exp` without online checks.

**Mistake 13: “When Redis fails, catch and return `ALLOW` to keep APIs up.”** Dangerous fail-open on sensitive actions.

**Mistake 14: “Cache all source errors as `DENY` for 10 minutes.”** Unreachable sources are indeterminate; long negative caching breaks availability and hides outages.

**Mistake 15: “Adding `@PreAuthorize` onto `@Cacheable` methods guarantees guards run on hits.”** Advisor/proxy order requires verification; separating outer guard boundaries is safer.

**Mistake 16: “Checking permissions inside `@Cacheable` methods is enough.”** Cache hits skip method bodies and their permission checks.

**Mistake 17: “All routes share one controller, so service guards aren’t needed.”** Background jobs, GraphQL, gRPC, and internal APIs take separate paths.

**Mistake 18: “Policy DB commits and Redis `SET`s are atomic.”** That is a cross-system dual-write requiring outboxes, versioning, or source gates.

**Mistake 19: “Once the outbox emits, revocation is active everywhere.”** Events lag, wait in queues, or hit failing consumers.

**Mistake 20: “Evicting before or right after revoke cannot race.”** In-flight loaders can put stale `ALLOW` after invalidation.

**Mistake 21: “Apply event v51 even when it arrives after v52.”** Old events roll local revisions backward and reactivate stale keys.

**Mistake 22: “Checking revisions once at request entry blocks post-revoke mutations.”** TOCTOU gaps remain; enforce/fence at protected operations.

**Mistake 23: “Distributed locks alone guarantee strong revocation.”** Expired leases never stop old workers unless resources verify fencing.

**Mistake 24: “Caffeine `maximumSize` puts a hard ceiling on RAM.”** It bounds entry count; overhead, pending tasks, and snapshots still consume heap.

**Mistake 25: “Caching `DENY` indefinitely is harmless.”** Newly granted users get blocked, disrupting urgent workflows.

**Mistake 26: “Tenant-wide policy revision bumps add negligible load.”** They can miss every decision cache at once and stampede the PDP.

**Mistake 27: “99% hit rate means a healthy security cache.”** One post-revoke unauthorized `ALLOW` can be a major incident.

**Mistake 28: “Zero consumer lag means zero stale `ALLOW`.”** Local L1s might be un-evicted, clients might hold old revisions, or operations might still be in flight.

**Mistake 29: “Authorization caches can share public Redis with other apps.”** Decision stores hold security-sensitive state needing strict read/write isolation.

**Mistake 30: “When current policies are unreachable, use stale `ALLOW` for any action.”** Fail-open requires explicit risk approval, never silent default fallbacks.

## 31. Self-Check Questions

**Q1.** Why is a cached `ALLOW` riskier than a stale product description?

*Hint:* Stale `ALLOW` grants access after revocation—an authorization breach, not merely stale UI text.

**Q2.** Under RBAC, if a user leaves a group, is a key holding only `resourceAclRevision` enough?

*Hint:* No; include membership/group revisions or evaluate facts from source.

**Q3.** Does `TTL = 30s` on an `ALLOW` written right before revoke satisfy “no ALLOW after commit”?

*Hint:* No; nearly 30 seconds of stale exposure remain, plus failure paths.

**Q4.** Why can `expireAfterAccess` lack a hard revocation bound?

*Hint:* Steady hits extend lifetimes indefinitely; enforce hard expiry/revision checks.

**Q5.** Distinguish fact caching from decision caching.

*Hint:* Facts hold ACL/role/policy records; decisions cache `ALLOW`/`DENY` outcomes for subject–resource–action–context.

**Q6.** What minimum scopes belong in a cache key for `READ D42`?

*Hint:* Trusted tenant, principal, resource type/ID, action, policy/membership/ACL/session revisions, and decision-affecting ABAC context.

**Q7.** Why is adding caller-supplied `tenantId` to cache keys still unsafe?

*Hint:* Callers can spoof tenants; bind tenant to trusted identity and resource authorization.

**Q8.** Does Caffeine L1 on JVM B auto-evict when JVM A deletes Redis?

*Hint:* No; cross-JVM invalidation or authoritative revision gates are needed.

**Q9.** Does Redis Pub/Sub replay missed events to offline subscribers by default?

*Hint:* No; use durable buses/outboxes/reconciliation when needed.

**Q10.** Why can a key carrying `rev=52` still fail if revisions come from a lagging replica?

*Hint:* Apps may still read `rev51` and match stale `ALLOW`s; revisions require trustworthy freshness.

**Q11.** How do two concurrent revokes avoid lost version increments?

*Hint:* Atomic DB increments/updates under transaction concurrency control; avoid unlocked read-modify-write.

**Q12.** Why are outboxes useful yet unable to prove instant revocation by themselves?

*Hint:* They persist events atomically with DB commits, yet relays/consumers lag; strict invariants need online gates.

**Q13.** Revoke v52 commits, then loader v51 puts `ALLOW` after eviction: what bug is this?

*Hint:* Stale fill/resurrection; fix with revisioned keys, min-revision guards, and point-of-use checks.

**Q14.** A user gets `ALLOW` at request start; admin revokes before mutation commits. When must you re-check?

*Hint:* Whenever contracts forbid post-revoke commits, verify/serialize permissions right at the protected operation/commit.

**Q15.** Is a Redis GET timeout a reason to return `ALLOW`?

*Hint:* No; fall back to authoritative PDP within budgets or fail closed by action risk.

**Q16.** Why should policy timeouts not be cached as long-term business `DENY`s?

*Hint:* Timeouts are `INDETERMINATE/ERROR` requiring distinct telemetry and recovery; long caching masks errors and locks out valid users.

**Q17.** What risk arises when `@Cacheable` wraps a method checking permissions inside its body?

*Hint:* Hits skip the body and thus skip the permission check.

**Q18.** How do you prevent already-cached Redis document bodies from leaking after revocation?

*Hint:* Run guards before content delivery on hits too, backed by trusted revisions/final gates per contract.

**Q19.** What does an unexpired post-logout JWT need if sessions must revoke immediately?

*Hint:* Online session epochs/introspection/denylists or capability gates; signature and `exp` alone fail.

**Q20.** When a `DENY`ed user receives a new grant, what must the cache policy do?

*Hint:* Advance revisions/invalidate stale `DENY`s so grants take effect within SLA.

**Q21.** A tenant policy revision bump spikes PDP evaluations from 250/s to 5,000/s: what fixes this?

*Hint:* Scoped versions, single-flight, global bulkheads, capacity scaling, bounded queues/deadlines—never infinite `ALLOW` TTLs.

**Q22.** Should you cache decisions depending on continuously shifting IP/device posture?

*Hint:* Usually bypass, or use canonicalized context fingerprints with tight freshness; avoid under-scoped keys or exploding cardinality.

**Q23.** How does revocation effective delay differ from event delivery lag?

*Hint:* Delivery lag tracks only consumer receipt; effective delay tracks when enforcement points stop issuing stale `ALLOW`s per contract.

**Q24.** Can a 2s p99 revocation delay prove “no operation ever commits after revoke”?

*Hint:* No; p99 is statistical; hard guarantees need source/commit enforcement and race tests.

**Q25.** Why is storing raw JWTs as Redis keys risky?

*Hint:* Tokens leak through logs/snapshots/monitoring; use opaque identifiers with Redis ACLs/TLS/retention.

## 32. Pre-Deployment Design Checklist

Before enabling decision caching in production, confirm:

- [ ] **Contracts:** Which actions tolerate staleness, max duration, starting point, and in-flight behavior?
- [ ] **Identity:** Principal/tenant/session extracted from trusted auth context, never spoofable caller inputs?
- [ ] **Keys:** Every resource/action/policy/membership/ACL/session and context affecting `ALLOW`/`DENY` covered?
- [ ] **Version source:** Revisions monotonic and read with matching consistency?
- [ ] **Revocations:** DB ACL updates, revision bumps, and outboxes commit atomically?
- [ ] **Events:** Consumer replays/dedup/ordering, lag metrics, and event-gap recovery in place?
- [ ] **Multi-JVM:** Caffeine L1 and Redis L2 share consistent version/freshness contracts?
- [ ] **Concurrency:** Loaders from v51 arriving after v52 revokes cannot serve new-revision requests?
- [ ] **TOCTOU:** Sensitive actions have point-of-use/commit gates or fencing?
- [ ] **Failures:** Redis/policy-store outages fail closed appropriately with clear timeouts/bulkheads?
- [ ] **Spring Security:** Guards execute across every entry point, including data cache hits?
- [ ] **Credentials:** JWT/session revocations do not rely solely on token expiry?
- [ ] **Capacity:** Keys/versions/TTLs/evictions/metrics avoid memory leaks or PDP stampedes?
- [ ] **Tests:** Unit, integration, concurrency, failover, multi-tenant, and security regressions pass?
- [ ] **Observability:** Effective revoke delay, unauthorized `ALLOW`s, indeterminates, p99, and audits tracked?

If any answer is unclear, **never default to long `ALLOW` caching just to shave latency**. Start with uncached online authorization on sensitive actions and optimize fact/evaluation caching only after measuring baselines and threat models.

## Takeaways

**Caching access permissions is part of your security architecture, not merely a performance tweak.** `ALLOW` decisions must bind to the **exact subject, tenant, resource, action, session, context, and relevant policy/fact revisions**. Stale `ALLOW`s post-revocation enable unauthorized access; stale `DENY`s post-grant lock out legitimate users. TTLs, eviction, Redis Pub/Sub, and local Caffeine **never deliver instant revocation guarantees alone**.

**Timely revocation requires explicit SLAs and effective boundaries.** Where eventual consistency fits, pair hard TTLs with invalidation and measure revocation delay. Where strict guarantees apply, use **authoritative revisions/epochs or enforcement gates** and close read–revoke–put races. When operations must never complete post-revoke, enforce **fencing/transactional/source checks at execution time**, since entry-point checks still leave TOCTOU windows. Transactional outboxes preserve invalidations across crashes without promising instant consumer processing.

In **DATA_CACHING**, separate **data caches** from **authorization guards**: `@Cacheable` hits must never skip `@PreAuthorize` or business checks. Across multi-JVM Caffeine/Redis deployments, govern revision consistency, TTLs, queues, single-flight, error policies, fail-closed defaults, and cache write ACLs. Measure **p95/p99, PDP QPS, effective revoke delay, stale `ALLOW`s, indeterminate errors, and source capacity**. Permission caching succeeds only when the system gets **faster without ever granting revoked access**.
