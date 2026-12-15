# Cache Identity Data: Safe Identity Data Caching in IAM

## 1. Why Does IAM Need Identity Data Caching?

In an **Identity and Access Management (IAM)** system, many requests need subject information: whether an account is active, which groups it belongs to, what roles it holds, which attributes govern access, or which key verifies an access token. If every request directly calls the **Identity Provider (IdP)**, directory, or policy engine, the system easily suffers rising latency and cascading failures when a dependency stops responding.

**Identity data caching** is temporarily storing a subset of identity data or authentication/authorization results in a layer close to where it is consumed to reduce source queries and improve fault tolerance. A cache does not replace the authoritative record (*source of truth*); every cached copy has **freshness**, **a lifetime**, **a trust scope**, and **the risk of serving stale state**.

For instance, an API can cache verified **JWKS** public keys to check JWT signatures when the IdP temporarily loses connectivity. However, if an API caches `user.enabled=true` for too long, a departed employee (**Leaver**) may keep accessing resources after the authoritative source disabled the account.

In an identity lifecycle module following **Joiner – Mover – Leaver (JML)**, cache design must balance:

- **Availability**: valid flows continue serving within bounds when the directory, IdP, SCIM, or policy service is slow or failing.
- **Security correctness**: never accept invalid identities or grant revoked permissions.
- **Consistency**: state across HR, IdP, directory, RBAC/ABAC, and target apps converges fast enough.
- **Privacy**: personally identifiable data, sensitive groups, tokens, and session details are not leaked via caches or logs.
- **Auditability**: ability to determine which data version an access decision relied upon and reconcile drift post-incident.

### After This Lesson, You Will Be Able To

1. Classify which IAM data can be cached, which should not be cached, and which may only be used under strict conditions.
2. Choose **TTLs, invalidation, versioning, stale policies**, and boundaries per request type.
3. Explain the risks of *stale authorization*, *negative caching*, *cache stampedes*, and *token revocation lag*.
4. Design caches for IdPs, LDAP/directories, JWT/JWKS, RBAC/ABAC policies, and the JML lifecycle.
5. Build monitoring, runbooks, and tests proving caching improves availability without breaking permission revocation.

## 2. Distinguish Types of Cached Data

Do not dump all user details into a single Redis key with one global TTL. Each data type has distinct characteristics.

| Data | Examples | Common Cache Locations | Security Notes |
|---|---|---|---|
| **Identity profile** | Internal ID, display name, department, basic attributes | IdP, application, directory proxy | Contains personal data; attributes driving permissions require high freshness |
| **Account lifecycle state** | ACTIVE, SUSPENDED, DISABLED, TERMINATED | IAM, IdP, PEP/PDP | Highly sensitive to Leavers; long ACTIVE caches cause residual access |
| **Group/role membership** | `finance-approver`, `support-agent` | IdP, RBAC service, gateway | Movers may keep old roles if invalidation lags |
| **ABAC attributes** | `department`, `costCenter`, `clearance` | PDP/Policy Engine | Stale attributes can alter policy outcomes |
| **Authorization decision** | `subject X` allowed `read:Y` | PEP, gateway, application | Must bind resource/action/context and policy version |
| **JWKS / public keys** | Public keys by issuer `kid` | JWT verifier | Cacheable; must handle key rotation and revoked keys |
| **Token introspection result** | `active=true`, scope, expiration | API gateway, resource server | Bounded TTL; revocations may not apply immediately |
| **Session metadata** | Session ID, state, expiration time | Application, session store | Must support revocation, session-fixation defense, and cookie protection |
| **Device/risk posture** | Device trust level, risk signals | PDP, continuous access service | Signals change rapidly; do not cache long for sensitive actions |
| **SCIM lookup / mapping** | External ID ↔ internal ID | Provisioning worker | Stable IDs; never treat cache as proof a target applied changes |
| **Credentials or secrets** | Passwords, private keys, refresh tokens | Only dedicated protected stores/memory | Never place in shared caches alongside profile data |

**Key distinction:** caching **public keys** to verify JWTs is fundamentally different from caching **user active** state or an **allow** decision. Public keys mainly verify signatures; active/role data governing permissions can change at any moment.

### 2.1 Cache Differs from Source of Truth, Queues, and Audit Logs

- **Source of truth**: the authoritative place determining/tracking state—for example, HR for employment relationships or IAM for normalized lifecycle state.
- **Cache**: an expendable copy that may expire or be evicted; applications must handle cache misses.
- **Durable queue / event log**: stores requests awaiting processing and replay after failures, such as SCIM deactivation.
- **Audit log**: historical evidence of events and decisions; never use an evictable cache as the sole audit record.

If a system receives a Leaver event and only writes it to a cache, a Redis restart can wipe out the revocation request. **Leaver events must be stored durably** per system contract; caches only assist query serving or state propagation.

## 3. Where Caching Appears in IAM Architecture

```mermaid
flowchart LR
    HR["HR / lifecycle event"] --> IAM["IAM orchestration"]
    IAM --> DIR["Directory / IdP"]
    IAM --> BUS["Durable events / SCIM"]
    BUS --> TARGET["Applications / SaaS"]
    DIR --> IDP["SSO / Token Issuer"]
    IDP --> JWKS["JWKS endpoint"]
    JWKS -. "public-key cache" .-> API["API Gateway / Resource Server"]
    IDP --> APP["Application / session"]
    APP --> API
    DIR -. "identity cache" .-> PDP["RBAC / ABAC PDP"]
    PDP -. "policy/decision cache" .-> API
    IAM -. "invalidation & revocation" .-> PDP
    IAM -. "invalidation & revocation" .-> API
    IAM --> AUDIT["Audit / SIEM"]
    API --> AUDIT
```

The diagram depicts only a reference architecture. Different systems may fill each role, or one IdP product may combine directory and policy. What must be defined are the **normal data-retrieval path**, **source-failure handling path**, and **post-recovery revocation/sync path**.

### 3.1 Caching Inside the Identity Provider

An IdP may sync profiles from a directory or cache lookup results to reduce AD/LDAP load. This speeds up logins, but you must know exactly when the IdP refreshes account state and groups. An IdP holding an earlier `enabled=true` can diverge if the directory already disabled the user.

Do not assume every IdP can authenticate offline during a directory outage: some deployments run LDAP bind directly at login; some maintain their own identity store; some cache attributes only while still requiring the directory for authentication. Test the **specific implementation and configuration**.

### 3.2 Caching at the API Gateway or Resource Server

With **JWT access tokens**, APIs can often cache JWKS and verify signatures locally, eliminating round trips to the IdP. APIs must still validate `iss`, `aud`, `exp`, `nbf`, algorithms, `scope`, and required access rules.

With **opaque tokens**, resource servers may call introspection. Caching introspection results reduces network dependency, but tokens revoked at the authorization server may still appear `active=true` until the cache entry is invalidated or its TTL expires.

### 3.3 Caching at the Policy Decision Point / Enforcement Point

A **PDP (Policy Decision Point)** may cache user attributes and policies; a **PEP (Policy Enforcement Point)** may cache decisions for similar requests. Decision caches must include subject, tenant, resource, action, policy version, and contextual attributes. If decisions are keyed solely by `userId`, an `allow` result for `read:public` could be misapplied to `write:admin`.

### 3.4 Caching in the Provisioning Pipeline

SCIM workers can cache mappings between internal users and external target IDs to reduce lookups. However, an unconfirmed `PATCH active=false` must remain **pending**, never assumed successful simply because a cached mapping changed. Incomplete events must be retried/reconciled from durable storage.

## 4. TTL, Freshness, and Refresh Strategies

### 4.1 TTL Is an Age Limit, Not a Correctness Guarantee

**Time To Live (TTL)** is how long an entry may live under cache policy. If a role is revoked right after an entry is cached, cached data can be wrong for nearly the entire TTL.

Example: `finance-approver=true` is cached at 09:00 with a 15-minute TTL. At 09:01, the user undergoes a Mover change and loses the role. Without invalidation, the cache may keep granting that permission until nearly 09:15. The system must compare that window against revocation deadlines and action risk.

Types of TTL to distinguish:

- **Absolute TTL**: expires at a fixed offset after fetching; reads do not extend lifetime.
- **Sliding expiration**: each use extends the TTL. Dangerous for permission data if continuous queries keep refreshing stale grants indefinitely.
- **Soft TTL**: prefers background/async refresh after a threshold while conditionally allowing reads of the older copy.
- **Hard TTL**: beyond this absolute boundary, the entry must never be used to make decisions.
- **Negative-cache TTL**: duration to remember "not found/no permission"; must be short and invalidated when Joiners or new grants occur.

**Stale-while-revalidate** can suit display names or non-authoritative attributes. For account status, privileged roles, revocations, or sensitive policies, serving stale entries past hard TTL is generally inappropriate absent special risk sign-off and compensating controls.

### 4.2 No Single TTL Fits All Data

| Data Type | Stale Sensitivity | Design Direction |
|---|---|---|
| Display name/avatar | Typically low | Longer cache, with privacy rules and invalidation |
| Subject ↔ external ID mapping | Medium; wrong mapping is very dangerous | Strict keying by tenant/issuer, versioned and invalidated on change |
| Standard groups | Medium to high | Bounded TTL, event-driven updates, measure convergence |
| Privileged roles | Very high | Strict freshness, independent checks, or fail closed |
| Account DISABLED / TERMINATED | Very high | Prioritized invalidation, preserve revocation records |
| JWKS public keys | Depends on rotation/compromise | Cached with refresh, defined handling for unknown `kid` |
| Introspection `active=true` | High for revocation | Short TTL matching risk and token lifetime |
| ABAC risk signals | Typically fast-changing | Context-aware, tight TTL per action type |

Specific TTL intervals must be derived from SLOs/RTOs, revocation deadlines, sync speeds, and system sensitivity. Do not treat this table as a mandate or copy fixed minute values across every organization.

### 4.3 Soft TTL and Hard TTL Example

A read-only profile might use `softTtl=2m`, `hardTtl=10m`. Past soft TTL, requests can be served from cache while an async worker refreshes **if policy permits**; past hard TTL when the source fails, the app must apply defined fallback behavior or return unavailable.

For privileged permissions, set `allowStale=false` and check policy/freshness immediately before execution. Choosing soft/hard TTLs never eliminates the need to consume **revocation events** from authoritative sources.

## 5. How Joiner – Mover – Leaver Changes Cache Design

### 5.1 Joiner: Negative Caching and Unsynced Accounts

When a new hire does not yet exist, a system may cache `NOT_FOUND` briefly to avoid repeated queries. Immediately after HR/IAM provisions the account, however, the negative cache causes the new hire to be reported as "nonexistent" even though the user exists in the source of truth.

Solutions:

1. Key negative caches explicitly by namespace and tenant.
2. Keep lifetimes short; never cache timeouts/5xx errors as "does not exist."
3. Purge negative cache entries upon user-creation events or confirmed workflow completion.
4. For provisioning, rely on **target-system readback** rather than treating a cache miss as proof the account has not been created.
5. Use idempotency keys for safe retries when account-creation calls time out ambiguously.

If a cache stores `subjectNotFound=true` without separating **true 404s** from **directory unavailable**, a brief outage can turn into prolonged Joiner failures.

### 5.2 Mover: Stale Role/Attribute Caches Create Excess Privileges

An employee leaves Finance at 10:00, yet an API still uses a group cache fetched at 09:59. Granting the new Support role may succeed while revoking `finance-approver` has not converged. This is **stale authorization**.

To control it:

- Every entitlement change carries an explicit version/sequence, or at least a mechanism to identify newer state.
- Publish invalidations by **subject + tenant + policy/role scope**, rather than clearing only a single instance's cache.
- Sensitive actions may require sufficiently fresh policy data; if unverifiable, **fail closed**.
- Audit logs record policy version, attribute version, and decision source for traceability.
- Use reconciliation to catch leftover roles across IdP, PDP, applications, and SCIM targets.

### 5.3 Leaver: Revocation Must Outrank Cache Convenience

Leaver handling requires blocking new logins, revoking sessions/tokens where applicable, removing roles/groups, and verifying zero remaining access at enforcement points.

Suppose `user.active=true` is cached for 30 minutes, access tokens remain valid for 10 minutes, and revocation events lag 15 minutes. You cannot state the risk window using a single TTL number: each app checks differently, may keep local sessions, or query multiple sources. Measure the **longest actual access-acceptance path**.

A viable workflow:

1. Durably persist the Leaver event with `subjectId`, `tenantId`, effective time, and version.
2. Block new token/session issuance across available systems.
3. Dispatch revoke/invalidate commands to caches, gateways, session stores, PDPs, and SCIM targets over verifiable paths.
4. On receiving the event, store a **deny** state or tombstone with sufficient version; prevent older replica refreshes from overwriting it.
5. Track acknowledged nodes/targets, failed targets, and residual age.
6. After recovery, reconcile desired state against actual state at each enforcement point.

**Never report "offboarding completed" merely because a cache key was deleted.** Verify state at the IdP/applications and any credentials, tokens, or sessions that could still remain valid.

### 5.4 Service Accounts and Third-Party Identities

Service accounts, workload identities, and contractor accounts also require owners, expirations, scopes, and revocation. Caching contractor `active`/`expiry` attributes too long can permit access after contract end. For machines, API keys or tokens issued by secondary issuers may remain valid independently of user caches; designs must cover all relevant access paths.

## 6. Cache Policies Under Conditional Fail-Closed Principles

### 6.1 When Fresh Data Cannot Be Fetched

Classify decisions using two questions: **is cached data still within the allowed staleness window?** and **does the action require current permission data?**

| Scenario | Recommended Behavior |
|---|---|
| Token fails signature, issuer, audience, or expiry | **Deny**; caches cannot fix invalid authentication evidence |
| Admin role lacks sufficiently fresh data | Deny or defer operation; never auto-grant privileges |
| Low-sensitivity profile read within hard TTL | May return cached copy under staleness and access policies |
| Directory timeout while checking if user is ACTIVE | Never turn timeout into `ACTIVE`; apply resource-approved policy |
| Leaver event received while read replica cache still says `ACTIVE` | Prioritize newer revocation state; block access across enforcement scope |
| Permission data past hard TTL while source remains down | Fail closed where mandatory conditions cannot be verified |
| Introspection endpoint fails while cache says `active=true` | Use only if TTL/risk policy permits; never extend TTL indefinitely |

Not every request must stop when an identity data source fails. A **pre-approved degraded mode** can permit a limited set of operations based on verified, unexpired evidence, while sensitive operations require fresh data.

### 6.2 A Decision Model

```mermaid
flowchart TD
    A["Request received"] --> B{"Token / session verified?"}
    B -- "No" --> DENY["401 / deny"]
    B -- "Yes" --> C{"Sufficiently fresh authorization decision?"}
    C -- "Yes" --> D{"Policy allows?"}
    C -- "No" --> E{"Permission source available?"}
    E -- "Yes" --> F["Fetch data and re-evaluate"]
    F --> D
    E -- "No" --> G{"Pre-approved degraded policy for this action?"}
    G -- "No" --> BLOCK["Safe deny / defer"]
    G -- "Yes" --> H{"Cache within hard TTL and no newer revocation signal?"}
    H -- "No" --> BLOCK
    H -- "Yes" --> D
    D -- "No" --> FORBID["403 / deny"]
    D -- "Yes" --> ALLOW["Execute and audit decision source/version"]
```

The diagram illustrates control sequencing, not a drop-in algorithm. If cached data cannot prove mandatory authorization conditions, never use the degraded path to skip token validation or grant new privileges.

## 7. Key Design: Avoiding Subject, Tenant, and Context Confusion

A cache key missing context components can cause **cross-tenant data leakage** or misapplied permissions.

### 7.1 Keying by Identity Namespace

ID `user-123` can exist in two tenants or two IdPs. In OIDC, the `(issuer, sub)` pair identifies a subject within an issuer; applications should map this pair to a verified **internal subject ID**.

An attribute cache key might look like:

```text
identity:v2:<tenantId>:<internalSubjectId>:<attributeSetVersion>
groups:v3:<tenantId>:<internalSubjectId>:<entitlementVersion>
decision:v5:<tenantId>:<subjectId>:<resourceId>:<action>:<policyVersion>:<contextHash>
```

These are **logical patterns**, not mandated formats. IDs and versions must be canonicalized and protected against namespace collisions. Never put emails, raw tokens, or sensitive attributes directly into keys exposed in logs/metrics.

### 7.2 Authorization Decision Cache Keys

For ABAC, decisions may depend on time, location, device posture, ownership, or transaction state. If the key omits required conditions, an `allow` from an earlier request becomes invalid for the next.

Options therefore include:

- Do not cache decisions for sensitive actions or rapidly changing contexts.
- Cache with full conditions and short TTLs while managing cardinality and memory footprint.
- Cache **cacheable policies or attributes** and re-evaluate at runtime instead of caching blanket `allow` results.
- Invalidate caches whenever policy/attribute versions change.

### 7.3 Never Use Shared Caches for Secrets

Never store plaintext passwords, OTPs, private signing keys, or refresh tokens in profile caches. If the system must store sensitive sessions or tokens, use a store engineered for credentials: encrypted, access-controlled, TTL-bounded, rotated, access-monitored, and exposure-limited. Never put raw bearer tokens into cache keys, traces, metric labels, or error messages.

## 8. Event-Driven Invalidation and Race Condition Control

### 8.1 Cache-Aside and Event-Driven Invalidation

Common pattern:

1. Application looks up data by cache key.
2. Valid cache hit: serve per policy.
3. Cache miss: query authoritative source, validate response, store with TTL/version.
4. On JML/policy changes, the source emits events or uses reliable CDC/outbox mechanisms.
5. Consumers receive events and delete/bump cache versions on relevant nodes.
6. Track ACKs and reconcile if consumers were offline or missed events.

```mermaid
sequenceDiagram
    participant HR as HR
    participant IAM as IAM + durable outbox
    participant B as Event bus
    participant C as Identity / policy cache
    participant P as Policy enforcement
    HR->>IAM: Leaver(user U, version 42)
    IAM->>IAM: Commit desired state + outbox
    IAM->>B: Publish revocation v42
    B->>C: Invalidate / deny U at v42
    C-->>B: ACK
    P->>C: Check U
    C-->>P: Disabled at v42
    P-->>P: Deny / terminate sensitive session
    Note over IAM,P: Reconcile and verify each enforcement point
```

Note: event emission alone does not guarantee every consumer receives and applies updates properly. Durable delivery, retries, dead-letter queues, backlog alerts, idempotent consumers, and target-state checks are required.

### 8.2 Risk of Out-of-Order Events

Example:

- `v41: U.ACTIVE` is emitted first.
- `v42: U.DISABLED` is emitted on Leaver.
- Consumer receives `v42` first due to retry/replay, then `v41` arrives late.

Applying "last message received wins" can **reactivate U**. Compare monotonic versions or authoritative sequencing; reject older snapshots/events and alert on conflicting data sources.

Where global per-object versions cannot be provided, design reconciliation and authoritative precedence rules. **Never use client clock timestamps as absolute ordering proof** when machines may experience clock skew.

### 8.3 Race Between Stale Read and Invalidation

Another scenario:

1. Request A experiences a cache miss and begins reading source version `v41`.
2. Event `v42 DISABLED` arrives; consumer deletes the cache and writes a deny/tombstone.
3. Request A receives the delayed `v41 ACTIVE` result and writes it back into cache.

To prevent resurrecting stale data, writes must be conditional on version or check a **revocation floor/tombstone** before storing. This is why a plain `DEL key` is insufficient for distributed JML systems.

Conceptual pseudocode:

```java
// Pseudocode: not a production implementation or specific Redis API.
void putIdentityIfNewer(String key, IdentitySnapshot incoming) {
    cache.atomicUpdate(key, current -> {
        long minVersion = revocationLedger.minAcceptedVersion(incoming.subjectId());
        if (incoming.version() < minVersion) {
            return current; // reject snapshot older than revocation decision
        }
        if (current != null && incoming.version() < current.version()) {
            return current; // reject overwriting with stale data
        }
        return incoming.withBoundedTtl();
    });
}
```

In production, `atomicUpdate` must be genuinely atomic in the backend; `revocationLedger` must be durable and synchronized across nodes. The code illustrates the invariant condition only and offers no consistency guarantee if implemented as two separate read/write calls.

### 8.4 Global Cache Purges Can Cause Overload

During mass revocations or policy deployments, thousands of cache misses hitting the directory/IdP simultaneously can trigger a **cache stampede/thundering herd**.

Mitigations:

- Concurrency limits, single-flight per key, or request coalescing.
- Backoff with jitter and sensible timeouts.
- Prefetch/cache warming for low-sensitivity data within allowed scope.
- Prioritize events: revocation/disablement must execute ahead of non-urgent profile refreshes.
- Cap stale reads via hard TTL and policy; never extend TTLs automatically to mask load.
- Maintain capacity headroom and monitor load on the source of truth when cache hit rates drop.

## 9. During Directory or IdP Outages: What Caching Helps and What It Cannot

### 9.1 Cases That Can Continue

- APIs with valid JWTs, cached trusted JWKS keys, and all authorization checks satisfied.
- Applications holding valid local sessions with healthy session stores and no immediate reauthentication requirement.
- Displaying low-sensitivity profile attributes from caches within approved hard TTLs.
- Selected read requests using verified policies/attributes under a bounded degraded policy.

### 9.2 Cases That Caching Alone Cannot "Rescue"

- New users lacking accounts/credentials who need the IdP/directory to issue a session.
- New access tokens needing issuance while the authorization server is in outage.
- JWTs carrying a `kid` without a trusted cached key; signatures cannot be verified.
- Insufficiently fresh Leaver state or privileged roles; continuing to grant access may violate policy.
- Suspected directory compromise; cached data itself may have been poisoned earlier.
- SCIM targets that have not received disable commands; IAM caching does not lock target accounts automatically.

**Graceful degradation** means providing partial service within safe limits, not returning HTTP 200 regardless of verification checks.

### 9.3 Example Condition Table

| Cached Data | Failing Source | Request | Viable Behavior |
|---|---|---|---|
| Valid public JWKS | IdP outage | API receives JWT with known `kid` | Verify signature and all claims; serve only if permissions valid |
| Profile name/photo within TTL | Directory outage | Display already-authorized profile | May display controlled stale data |
| `role=admin` with unverified freshness | PDP/directory outage | Modify IAM policy | Safe deny/defer |
| Introspection `active=true` within TTL | Authorization server outage | Standard API | Per risk/revocation policy; never extend TTL indefinitely |
| Negative cache `NOT_FOUND` | Provisioning just finished | Joiner login | Invalidate and re-query; do not report permanently nonexistent |
| Stale `ACTIVE` cache | Leaver event recorded | Any sensitive operation | Prioritize newer disabled/revocation state |

## 10. Example Cache Design with Explicit Metadata

An identity entry can be modeled with both data and freshness metadata:

```json
{
  "tenantId": "tenant-example",
  "subjectId": "person-0127",
  "accountState": "ACTIVE",
  "groups": ["support-agent"],
  "source": "iam-identity-read-model",
  "sourceVersion": 128,
  "fetchedAt": "2026-11-23T08:00:00Z",
  "softExpiresAt": "2026-11-23T08:02:00Z",
  "hardExpiresAt": "2026-11-23T08:05:00Z"
}
```

This is an **illustrative** schema, not a SCIM/OIDC standard or product requirement. Key fields:

- `tenantId` and `subjectId`: accurately scoped identifiers.
- `source` and `sourceVersion`: origin and version to detect staleness/conflicts.
- `fetchedAt`: observation timestamp, not necessarily when the source changed.
- `softExpiresAt` and `hardExpiresAt`: boundaries for refresh and hard stop.
- `accountState`, `groups`: security-significant data requiring invalidation.

A production version must specify serialization, validation, schema migration, personal data protection, and atomic write semantics.

### 10.1 Risk-Tiered Policy (Declarative Example)

```yaml
# Policy discussion sample, not standard IdP or Spring configuration.
identityCache:
  profile:
    softTtlSeconds: 120
    hardTtlSeconds: 600
    allowStaleWhileRevalidate: true
  privilegedEntitlements:
    hardTtlSeconds: 30
    allowStaleOnSourceError: false
    requireRevocationVersionCheck: true
  lifecycleState:
    allowStaleActiveAfterKnownDisable: false
    invalidationPriority: critical
  negativeLookup:
    hardTtlSeconds: 15
    neverCacheTimeoutAsNotFound: true
  audit:
    recordSourceVersion: true
    recordDecisionFreshness: true
```

Second values are design examples only; in practice, test risk, latency, load, scale, and revocation deadlines before choosing TTLs.

### 10.2 Java Example: Cache Decision Gate Does Not Replace Authentication

The snippet demonstrates **rejecting data past hard TTL** and **disallowing disabled states** in a check layer running after authentication. It is intentionally decoupled from any specific cache library and must not be used directly as an authorization engine:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

record IdentityView(
    String tenantId,
    String subjectId,
    String state,
    long version,
    Instant hardExpiresAt
) {}

final class CachedIdentityGate {
    private final Clock clock;

    CachedIdentityGate(Clock clock) {
        this.clock = clock;
    }

    boolean canUseForSensitiveDecision(Optional<IdentityView> cached,
                                       long minimumTrustedVersion) {
        if (cached.isEmpty()) return false;
        IdentityView identity = cached.get();
        if (!"ACTIVE".equals(identity.state())) return false;
        if (identity.version() < minimumTrustedVersion) return false;
        if (!Instant.now(clock).isBefore(identity.hardExpiresAt())) return false;
        return true;
    }
}
```

**Limitations of the example:** `minimumTrustedVersion` must come from a sufficiently trusted source; reading it from the same stale cache renders the version check worthless. This method does not check tokens, issuers, tenant bindings, roles, resources/actions, or policies—those must be validated separately before allowing access.

## 11. Privacy and Data Controls for Caches

An identity cache is a **copy of potentially sensitive data**, requiring protections commensurate with the source data:

1. **Data minimization**: cache only attributes needed for the flow; never replicate entire HR profiles unnecessarily.
2. **Least privilege**: applications should read only namespaces/keys for their tenant and purpose; avoid unpartitioned shared caches.
3. **Encryption**: TLS in transit; encryption at rest where appropriate; policy-compliant key management and backups.
4. **Retention**: TTLs, deletion, backup expiration, and personal data erasure requests must align with purpose.
5. **Logging**: never write tokens, passwords, OTPs, recovery codes, private keys, or raw personal profiles into traces.
6. **Tenant isolation**: enforce key prefixes, ACLs, deserialization controls, and application-side authorization; key prefixes alone are insufficient if cache credentials hold broad rights.
7. **Cache poisoning**: new entries must come from trusted, validated sources/issuers; never let clients arbitrarily supply claims or account states.
8. **Incident response**: have a procedure to invalidate poisoned caches/namespaces and rebuild from trusted sources.

Cache eviction does not delete data from **backups, replicas, snapshots, or logs**. Where erasure duties or retention caps apply, govern the entire replica lifecycle.

## 12. Metrics and SLOs for Identity Caching

Do not track cache hit ratio alone. High hit rates can coincide with slow permission revocation.

| Metric | Purpose |
|---|---|
| `cache_hit_ratio`, miss rate | Measure offloading efficiency; segment by data class without PII in labels |
| Cache lookup/fetch latency p95/p99 | Measure lookup cost and request serving speed |
| `entry_age` and hard TTL violations | Detect whether data is used past permitted age |
| Invalidation event lag / ACK lag | Measure speed of applying state/permission changes |
| Out-of-order/rejected stale updates | Detect replication/replay anomalies or race conditions |
| `revocation_propagation_latency` | Measure time from Leaver/Mover to each enforcement point |
| Residual access after disable | Detect permissions remaining usable past deadline |
| Source read errors/timeouts | Distinguish cache faults from directory/IdP outages |
| Retry/stampede rate and source QPS | Detect cache misses overloading the source |
| Negative-cache false misses | Measure Joiners blocked from access post-provisioning |
| Cache error/eviction/restart rate | Detect instance loss, undersized capacity, or failover |
| Authorization decisions with stale data | Track decisions relying on near-expiry/insufficiently fresh state |

### SLIs/SLOs and Error Budgets

You can define:

- **Cache availability SLI**: percentage of valid requests served cache lookups within latency bounds.
- **Freshness SLI**: percentage of responses/decisions using versions within the committed consistency window.
- **Revocation SLI**: percentage of Leaver/Mover requests reflected at enforcement points before deadline.
- **Source load protection SLI**: percentage of time the source stays below load limits without cache stampedes.

For example, `99.9% cache read under 20 ms` helps performance, yet `Leaver residual access > 15 minutes` still represents a severe security flaw. Cache availability and permission correctness require two distinct SLO sets.

Monitor **actual enforcement** (whether requests are still permitted), not just whether events entered a bus or cache keys were deleted.

## 13. Runbook: Cache Failures or Untrusted Data

### A. Detection and Triage

1. Confirm scope: cache backend down, network partition, key mismatch, stale data, invalidation backlog, or source-of-truth outage?
2. Separate legitimate cache misses from timeouts, deserialization errors, and erroneous negative caches.
3. Inspect end-to-end logins, token validation, policy decisions, JML queues, and privileged actions.
4. Check if Leavers, admin roles, or out-of-contract accounts are affected; if so, prioritize Security.

### B. Impact Mitigation

1. Enforce fail-closed for decisions requiring fresh permission data or mandatory revocation signals.
2. Keep low-sensitivity functions in pre-arranged degraded mode within allowed hard TTLs.
3. Curb cache stampedes via rate limits, single-flight, and retry/backoff; avoid mass-flushing caches unnecessarily.
4. Preserve durable event journals and continue ingesting JML requests; prioritize Leavers.
5. If cache poisoning is suspected, stop trusting affected entries/namespaces and isolate write sources per security runbook.

### C. Recovery and Synchronization

1. Restore cache connectivity/service; verify ACLs/TLS, capacity, and data integrity.
2. Verify source of truth and policy versions; repopulate caches in controlled order, prioritizing disabled/revoked states.
3. Replay invalidations from durable buses/outboxes by version; prevent old events from overwriting newer ones.
4. Test requests with valid tokens, bad signatures, wrong tenants, revoked roles, and Leaver accounts.
5. Watch miss/hit ratios, source QPS, event lag, and decision deltas before vs. after recovery.

### D. Reconciliation and Incident Closure

1. Compare desired vs. actual accounts/groups/roles across IdP, directory, PDP, and SCIM targets.
2. Confirm no unauthorized active sessions/tokens/access remain within required scope.
3. Reconcile audits and event gaps; recover evidence from alternate sources if needed.
4. Document root cause, timeline, MTTD/MTTR, RTO/RPO, freshness violations, and residual access windows.
5. Tune TTLs/invalidation/rate limits from measured findings, then re-drill the scenario.

**A cache showing normal hit rates after restart does not guarantee safe recovery**: stale Leaver states, poisoning, or un-replayed events may still linger.

## 14. Test Scenarios for Identity Data Caching

| Test | Expected Outcome | Evidence |
|---|---|---|
| IdP outage while APIs hold valid JWTs and cached JWKS | APIs process valid tokens per permissions; `iss`/`aud`/`exp` still enforced | Token validation logs, request success |
| New `kid` missing from cache while JWKS endpoint fails | Reject unverified token; never bypass signature | `unknown_kid`, 401 |
| Mover loses admin role while PDP cache holds older copy | Admin actions blocked past freshness bounds | Policy version, 403, event lag |
| Leaver disabled while invalidation consumer is offline | Durable events replayed; zero residual access past deadline | Replay logs, target readback, residual window |
| `v42 DISABLED` arrives before `v41 ACTIVE` | Cache never reverts to ACTIVE | Version comparison, state readback |
| Invalidation arrives between cache miss and stale source response | Stale snapshot does not overwrite tombstone | Race test, cache contents |
| Joiner created while negative cache holds `NOT_FOUND` | Invalidated and re-queried promptly | Account readback, login attempt |
| Directory times out on lookup | Timeout is not cached as nonexistent user | Error classification and cache keys |
| Redis/cache cluster restart | Planned load shedding; sensitive permissions handled safely | Error rates, source QPS, TTLs |
| Sudden 100% cache flush | No retry storm or IdP collapse | Request concurrency, backoff metrics |
| Tenant collision in cache key | Never returns info or permissions from another tenant | Isolation tests, denied access |
| Cache keys/tokens appearing in logs | Zero bearer tokens or sensitive PII leaked | Log inspection |
| SCIM target lacks disable while IAM cache updated | Target still reports pending; offboarding not marked complete | Target confirmation, workflow status |
| Cached ABAC decision when device posture changes | Re-evaluates or rejects stale decision if context no longer holds | Decision trace, context hash |

### Success Criteria for a Leaver Test

1. Create a test identity, grant a role, and confirm access prior to termination.
2. Emit a Leaver event at the authoritative source with event ID and version.
3. Temporarily block one invalidation consumer or SCIM path while keeping other paths active.
4. Probe every registered enforcement point; confirm access is denied before the defined deadline.
5. Restore the consumer/SCIM, replay events, reconcile, and measure convergence time.
6. Confirm stale `ACTIVE` cache copies do not reappear via races or replays.

Execute tests using authorized accounts and resources. **Deny** outcomes represent security success, not availability failures.

## 15. Anti-Patterns to Avoid

**"Set a 24-hour TTL on all IAM data to boost uptime."** Low-sensitivity profiles and privileged entitlements have different requirements. Uncontrolled long TTLs widen residual access windows.

**"A signed JWT proves the user is still ACTIVE."** A JWT proves a trusted issuer signed it and verification constraints hold; account/role status may have changed after issuance.

**"Deleting a cache key on Leaver means access is revoked."** Other apps, local sessions, issued tokens, or SCIM targets may remain live. Confirm at enforcement points.

**"On directory timeout, treat the user as not found."** Creates false negative caches, breaking Joiners/logins even after the directory recovers.

**"Cache allow decisions keyed by userId."** Resources, actions, tenants, policy versions, and context differ; improper reuse leads to privilege escalation or data leaks.

**"Last event received is the latest truth."** Out-of-order delivery can let stale ACTIVE overwrite newer DISABLED. Enforce versions and merge rules.

**"A 99% cache hit rate proves the system is safe."** Fast caching can coincide with sluggish revocation. Measure freshness and residual access.

**"Fall back when sources fail by letting all requests through."** Never skip signatures, issuer, audience, MFA, or mandatory authorization checks. Degraded modes must be pre-approved.

**"Flush the entire cache immediately after recovery."** Can cause a stampede that knocks the source back down. Use rate limiting, warm-up, and prioritize revocation states.

**"Store tokens and PII in shared Redis for convenience."** Caches hold sensitive data too; enforce tenant isolation, ACLs, encryption, retention, and safe logging.

## 16. Design and Operations Checklist

### Before Deployment

- [ ] Every cached attribute has a clear source of truth, owner, sensitivity tier, and purpose?
- [ ] TTLs, soft/hard expiration, negative caching, and stale policies segmented by risk?
- [ ] Account state, roles, ABAC attributes, and revocations have reliable invalidation?
- [ ] Cache keys include tenant, subject, resource/action/context, and version where needed?
- [ ] Event mechanisms support idempotent retries/replays and block out-of-order overwrites?
- [ ] Race conditions between stale reads and invalidations addressed?
- [ ] No passwords, OTPs, private keys, or raw bearer tokens stored in shared caches/logs?
- [ ] Audit records capture source, age, and version behind authorization decisions?

### During an Outage

- [ ] Isolated whether the fault lies in cache, IdP/directory, event bus, or policy engine?
- [ ] Never accepting invalid tokens or unverified privileged decisions?
- [ ] Keeping allowed functions in degraded mode strictly within approved TTLs?
- [ ] Prioritizing Leaver events and privileged role removals; tracking target-level confirmations?
- [ ] Protecting sources from stampedes and retry storms?

### After Recovery

- [ ] Replayed and reconciled invalidations for all interrupted consumers?
- [ ] Verified every Leaver/Mover, session, JWT/opaque token, and SCIM target?
- [ ] Measured residual access duration and decisions made with stale data?
- [ ] Reviewed logs, cache isolation, negative caches, and version-mismatch errors?
- [ ] Adjusted TTLs, load tests, and runbooks, and re-drilled similar scenarios?

## 17. Review Questions and Case Studies

### Case A — Group Cache Held Too Long

An API validates JWTs locally and reads `finance-approver` from a cache with a 20-minute TTL. At 10:00, an employee transfers via Mover to a new department; IAM revokes the role in the directory, but the invalidation consumer is disrupted.

**Task:** Analyze the residual access window, propose hard TTL sizing, versioning/revocation mechanisms, and financial-approval API behavior.

*Hint:* JWT validity is insufficient; PDP/PEP must verify current role validity and fail closed when permission data lacks required freshness.

### Case B — Leaver and Out-of-Order Events

A cache consumer receives `v52 DISABLED`, then receives `v51 ACTIVE` again from a retry. Meanwhile, a concurrent request reads a stale identity snapshot from a directory replica.

**Task:** Design atomic updates with versions/tombstones so neither old events nor delayed reads reopen access.

*Hint:* Version floors, conditional writes, durable events, and reconciliation.

### Case C — Negative Cache Blocks Onboarding

The IdP queries the directory for a Joiner and gets a timeout. Middleware caches `NOT_FOUND` for 30 minutes. Five minutes later, the directory recovers and the account is created, yet the user still cannot log in.

**Task:** Identify the classification error, how to fix negative caching, and invalidation triggers after provisioning.

*Hint:* Timeouts differ from not-found, short TTLs, create-event invalidation, and target-system readback.

### Case D — Wide Cache Flush Causes a Second Outage

After a 15-minute Redis outage, the cluster restarts and every API hits the directory simultaneously, pushing directory CPU and connection pools past limits. Operations proposes raising TTLs indefinitely.

**Task:** Provide load-shedding solutions and clear boundaries for when stale data may be served vs. denied.

*Hint:* Backoff/jitter, single-flight, controlled prewarming, sensitivity tiers, and hard TTLs.

### Case E — Cross-Tenant Authorization Cache

Two tenants share `userId=123`. A gateway caches `allow` decisions keyed only by `userId`, then reuses that decision for a request in the other tenant.

**Task:** Point out the risk, fix the cache key, and design a test catching the defect.

*Hint:* Trusted issuer/subject binding, tenant isolation, resource/action/context, and policy versions.

## 18. Key Takeaways

**Identity data caching** helps IAM cut latency and keep partial functions running when the IdP, directory, or policy service fails. Yet caches can let **stale permissions linger** without strict TTLs, invalidation, versioning, and decision boundaries. Across the **Joiner–Mover–Leaver** lifecycle, sound design prevents Joiner negative-cache lockouts, purges Mover stale roles, prioritizes Leaver revocations, and verifies enforcement at every access control point. A cache's worth lies not merely in hit rate, but in sustaining **valid service and safe access decisions** even under distributed system failures.
