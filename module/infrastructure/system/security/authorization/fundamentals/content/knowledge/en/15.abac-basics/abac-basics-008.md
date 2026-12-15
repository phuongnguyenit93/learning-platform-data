# Attribute freshness: attribute recency in ABAC

An employee still holds a valid login token and the Approver role, yet an administrator has just revoked their tenant membership. A document was just moved from draft to confidential, yet the attribute cache at the Policy Information Point (PIP) still holds the old classification. An invoice was just marked paid, while the PDP is evaluating against a pending record read a few seconds earlier. In all three scenarios, the policy may be written correctly, yet the decision is still wrong because **input attributes no longer reflect current state**.

In Attribute-Based Access Control (ABAC), decisions depend on attributes of the **subject, resource, action, and environment/context**. Because attributes often originate from multiple data sources and are cached or propagated across multiple services, they can change before a decision is used. **Attribute freshness** describes how closely an attribute value reflects the effective state at the moment the policy must evaluate it.

This lesson belongs to the **ABAC Basics** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It focuses on how the PIP supplies trustworthy attributes, how the PDP evaluates freshness, how the PEP enforces decisions, and how to set age bounds, versioning, cache invalidation, permission revocation, and concurrent state handling. The goal is to ensure authorization decisions align with data from the **right source, right scope, and sufficient freshness**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why ABAC attributes can be properly formatted yet stale at decision time.
2. Distinguish **freshness**, correctness, validity, consistency, and availability of attributes.
3. Identify an attribute's data source, effective time, observed time, version, and provenance.
4. Define distinct freshness requirements for roles, tenant membership, owners, resource status, classification, and temporal context.
5. Design TTLs, cache keys, invalidation, event-driven updates, and bounded staleness mechanisms.
6. Determine when strongly consistent reads or write-time re-checks are needed.
7. Handle missing, overly stale, unverifiable, or conflicting attributes in a fail-closed manner.
8. Test revocation, TOCTOU, stale caches, clock skew, delayed events, and PDP/PIP unavailability.
9. Record sufficient audit details to explain which attribute values and versions backed each decision.

## 2. What is attribute freshness?

**Attribute freshness** is the degree to which an attribute value reflects the effective state of an entity at the moment it is used for an authorization decision. Attributes may be read from databases, identity providers, directories, business services, caches, event streams, or tokens. Each source has different update latencies and temporal semantics.

Examples:

- U-17 just had their Approver role revoked, yet the PIP still returns the role cached 10 minutes ago.
- Invoice I-500 was just paid, yet `resource.status` in cache is still pending.
- Document D-101 just changed to confidential classification, yet the search index still returns internal.
- U-29 just left tenant T-BETA, yet an old token still carries the membership claim.
- A request traverses multiple services, each reading an attribute snapshot from a different point in time.

In these cases, the policy engine may compute accurately over the received inputs and still produce an outcome incompatible with current reality. **Freshness is part of authorization input quality**, not a cosmetic cache property.

### 2.1. Freshness is not the same as correctness

| Concept | Question | Example |
|---|---|---|
| **Correctness** | Does the value match the source of truth? | Is `ownerId` the actual document owner? |
| **Freshness** | Does the value reflect a sufficiently recent state? | Has an ownership transfer just made been updated yet? |
| **Validity** | Is the value valid in type, domain, and expiration? | Does classification belong to a supported enum? |
| **Consistency** | Do sources/replicas observe the same state per contract? | Do PDP-A and PDP-B hold the same membership version? |
| **Availability** | Can the value be fetched when needed? | Does the PIP respond within its deadline? |
| **Provenance** | Is it known where the value came from and how it was verified? | Membership from official IAM, not from request body |

A value can be accurate yet stale; fresh yet from an untrusted source; validly signed yet revoked; or fast to read yet unsynchronized with another source.

### 2.2. Freshness is always tied to timing and purpose

A value like **department=Finance** changes infrequently; a few minutes of staleness may be acceptable in some applications. Conversely, **tenant membership**, **account disabled**, **admin permissions**, **resource status**, or **classification** may need near-immediate effect.

There is no single safe TTL for every attribute. Freshness requirements must derive from **the consequence if policy acts on a stale value**.

## 3. Freshness in the ABAC model

An ABAC decision typically evaluates these attribute groups:

| Group | Example attributes | Common sources | Risk if stale |
|---|---|---|---|
| **Subject** | userId, enabled, department, clearance, role, tenant memberships | IAM, HR, directory, session | Disabled user or former tenant member still granted access |
| **Resource** | tenantId, ownerId, status, classification, projectId | Business database, metadata service | Transferred or locked document still accessed |
| **Action** | action name, sensitivity, destructive flag | API/action registry, policy metadata | New handler not properly governed by policy |
| **Environment/context** | current time, network zone, device assurance, risk score | PEP, device service, risk engine | Security context no longer holds |
| **Relationship** | membership, sharing, delegation, assignment | Relationship/ACL store | Revoked relationship still honored |
| **Policy metadata** | policy version, minimum version, effective time | PAP/policy store | PDP uses outdated or not-yet-effective policy |

Example policy:

~~~text
PERMIT document:read WHEN
  subject.enabled == true
  AND subject.tenantMembership[resource.tenantId] == active
  AND subject.clearance >= resource.classification
  AND resource.deleted == false
  AND environment.deviceAssurance >= requiredAssurance
ELSE DENY
~~~

If `subject.enabled`, membership, clearance, or classification is not fresh enough, the PDP cannot be sure the policy still permits access. A logically sound policy reading stale attributes can still return an erroneous Permit.

### 3.1. Which attributes need high freshness?

| Attribute | Typical risk level | Approach |
|---|---|---|
| Account disabled/suspended | High | Authoritative source, fast revoke signals, limit Permit caching |
| Tenant membership | High | Versioning or checks close to access time |
| Sensitive admin roles/permissions | High | Short TTL or direct lookup; prioritize revocations |
| Resource owner/ACL | High for private data | Current reads or per-resource invalidation |
| Resource status | High for write/approve/delete | Check at write point, transactions/conditional updates |
| Classification | High for confidential data | Versioned metadata, fail closed when missing/stale |
| Department/job title | Policy-dependent | Can cache longer if risk permits |
| Theme/language preference | Typically does not affect access | High security freshness not needed |

These are classification suggestions, not default TTL settings. Each system must define its revocation targets, data sources, and business consequences.

## 4. Three timestamps of an attribute

To evaluate freshness accurately, distinguish at least three timestamps:

1. **Effective time:** when the change takes business or security effect.
2. **Observed/updated time:** when the data source records the new value.
3. **Fetched time:** when the PIP or cache reads the value.

You may also add **event time** and **ingestion time** when data arrives via a message broker or pipeline.

Example: an employee's departure from a tenant takes effect at 10:00:00; IAM writes the change at 10:00:02; the event reaches the PIP at 10:00:04; the PIP refreshes cache at 10:00:05. Between 10:00:00 and the cache update, a request might observe the old membership.

~~~mermaid
sequenceDiagram
    participant IAM as IAM/source of truth
    participant E as Event bus
    participant PIP as PIP/cache
    participant PDP as PDP
    participant PEP as PEP/API

    Note over IAM: 10:00:00 membership effective revoked
    IAM->>IAM: Write version 42 at 10:00:02
    IAM->>E: Emit MembershipRevoked
    E->>PIP: Event arrives at 10:00:04
    PIP->>PIP: Invalidate cache / load version 42
    PEP->>PDP: Check request
    PDP->>PIP: Fetch current membership
    PIP-->>PDP: revoked, version 42
    PDP-->>PEP: Deny
~~~

**A recent `fetchedAt` does not prove a fresh value.** The PIP could have just queried a lagging replica and received an older version. Thus, freshness should rely on **source version/sequence or watermarks**, not merely the timestamp when the cache read occurred.

### 4.1. Source timestamps vs. local timestamps

Service clocks can suffer from clock skew. Comparing `updatedAt` across two systems without accounting for clock skew can misidentify which value is newer.

Prefer monotonically increasing versions, transaction sequences, event offsets, or watermarks issued by the authoritative source. Timestamps remain useful for setting maximum age limits, provided you know where they were generated, their trustworthiness, and maximum skew bounds.

## 5. Defining a freshness contract for each attribute

A **freshness contract** specifies the requirements the PIP/PDP must satisfy before using an attribute. A good contract states:

- Attribute name and entity scope.
- Authoritative source of truth.
- Data owner and update workflow.
- Effective time and versioning.
- Maximum acceptable staleness.
- How staleness or conflicts are detected.
- Behavior when data cannot be fetched.
- Invalidation/refresh/revocation mechanisms.
- Actions permitted to use caches vs. actions requiring current reads.

Example:

| Attribute | Authoritative source | Illustrative freshness requirement | Behavior when stale |
|---|---|---|---|
| subject.enabled | IAM | Revocations must propagate within seconds per SLO | Deny or unavailable; do not reuse old Permit |
| tenant membership | Membership service | Must meet minimum version after revocation | Do not allow sensitive access |
| invoice.status | Billing DB | Checked at write time | Conditional update fails; do not execute |
| document.classification | Document metadata DB | New version required before opening confidential content | Do not Permit if unverifiable |
| department | HR directory | May use cache per agreed SLA | Use value still within contract |
| current time | Trusted server clock | Read at evaluation time | Never use client-declared time |

Specific numbers must be set per system based on its threat model and SLA. Saying “revoke within seconds” is meaningful only when measured from effective time until PEP/PDP stops honoring the old permission.

### 5.1. Contracts must bind to actions

The same attribute can carry different freshness requirements depending on the action. Department may be cached for several minutes on a directory view, while approving large payments requires fresher membership and approval authority.

Specify freshness by **attribute × action × resource sensitivity**, not per attribute in isolation.

## 6. TTL: usage and limitations

**Time To Live (TTL)** defines how long a cached value may be reused from a defined anchor point. TTL is simple and helpful, yet it cannot guarantee immediate reflection of every change.

Example: the PIP caches tenant membership for 60 seconds. If a user is revoked right after a cache refresh, the cache may keep returning active membership for nearly 60 seconds. That is **bounded staleness** if the system truly enforces that bound—not immediate consistency.

### 6.1. Risk-based TTLs

| Data | Illustrative TTL example | Notes |
|---|---|---|
| Sensitive admin permissions | 0–a few seconds or live lookup | Depends on revocation ability and risk tolerance |
| Tenant membership | Few seconds to short | Needs event invalidation and clear fallback |
| Resource status for writes | Never rely on cache for final write decision | Conditional updates / transactions |
| Resource metadata for lists | Short, versioned | Query must apply current scope |
| Low-sensitivity department | Minutes, per source SLA | Acceptable delay if policy permits |
| UI capability hints | Short, per tenant/version | UX aid only; API still re-authorizes |

Do not copy these numbers verbatim as production configuration. Selecting a TTL requires weighing **maximum tolerated revocation delay**, request volume, data-source load, and invalidation capability.

### 6.2. When does TTL start?

A cache entry may track:

- `sourceUpdatedAt`: when the source changed;
- `sourceVersion`: version at the source;
- `fetchedAt`: when the PIP read it;
- `expiresAt`: when the cache entry may no longer be used;
- `effectiveAt`: when the value took effect.

Avoid setting TTL simply as **fetchedAt + 60s** if replicas can lag indefinitely. Ensure the read source meets the freshness contract before starting the reuse window.

### 6.3. Negative caching

Caching “no membership” or “permission not found” also needs clear policy. An overly long negative cache can keep users locked out after being granted access; conversely, caching a lookup error as “no data” and interpreting it as a default state can produce wrong decisions.

Distinguish **attribute value = absent** from **fetch failed** and **unknown**. Never turn a connection error into “no Deny found, therefore Permit.”

## 7. Cache invalidation and event-driven freshness

TTL alone only bounds data age by wall time. For sensitive changes, systems often need **active invalidation**.

### 7.1. Event-driven invalidation

When membership is revoked, the IAM source emits a **MembershipRevoked** event with `subjectId`, `tenantId`, and `version`. The PIP consumes the event to evict the cache or mark older versions invalid.

~~~mermaid
flowchart LR
    A["IAM / Membership source"] --> B["Transaction + Outbox"]
    B --> C["Event bus"]
    C --> D["PIP cache invalidator"]
    D --> E["Evict entry / raise minimum version"]
    E --> F["PDP reads new attribute"]
    F --> G["PEP enforces new decision"]
~~~

To avoid losing events, a common pattern writes data changes and outbox events in the same transaction; a publisher sends events with retries. Consumers must be idempotent, handle duplicates, and monitor lag.

### 7.2. Invalidation does not mean every node is updated

Events can be delayed, lost, duplicated, or arrive out of order. If a version-41 event arrives after version 42, the consumer must not overwrite newer cached data with older data. Use a **monotonic version check**: accept only versions newer than the currently held version.

Periodic reconciliation comparing caches against the authoritative source is also needed. Event-driven updates reduce latency, yet should not be the sole proof that all replicas are in sync.

### 7.3. Versioned attributes

An attribute can be represented alongside metadata:

~~~json
{
  "name": "tenantMembership",
  "subjectId": "U-17",
  "tenantId": "T-ALPHA",
  "value": "revoked",
  "source": "membership-service",
  "sourceVersion": 42,
  "effectiveAt": "2026-11-28T10:00:00Z",
  "observedAt": "2026-11-28T10:00:02Z",
  "fetchedAt": "2026-11-28T10:00:05Z"
}
~~~

This JSON illustrates a schema; timestamps are not real operational data. Version 42 lets the PDP/PIP compare against prior versions and detect a replica returning version 41.

## 8. Freshness of attributes across multiple sources

ABAC frequently combines multiple systems:

- IAM provides identity, roles, enabled flag, tenant membership.
- HR provides department, employment status, manager.
- Billing DB provides invoice status, amount, creator.
- Document service provides owner, classification, lifecycle status.
- Device/risk service provides assurance, device posture, risk score.
- Policy store provides policy version and effective time.

One decision might receive `subject.enabled` at version 42, `tenantMembership` at version 40, and `invoice.status` at version 91. **One fresh attribute does not make the whole snapshot fresh.**

### 8.1. Snapshots and consistency vectors

The PIP can construct an **attribute snapshot** carrying a `requestId` and per-source metadata. Example:

~~~json
{
  "snapshotId": "authz-snapshot-901",
  "subject": {
    "enabled": { "value": true, "sourceVersion": 42 },
    "tenantMembership": { "value": "active", "sourceVersion": 42 }
  },
  "resource": {
    "status": { "value": "pending", "sourceVersion": 91 },
    "createdBy": { "value": "U-29", "sourceVersion": 91 }
  },
  "context": {
    "evaluatedAt": "2026-11-28T10:05:00Z"
  }
}
~~~

Snapshots help audits and the PDP see which values were used. However, versions from two distinct sources **cannot be compared directly** without a shared versioning relationship. IAM version 42 is neither newer nor older than Billing DB version 91 just because the number is smaller.

When policy requires multiple sources to align at a business milestone, use correlation IDs, transaction boundaries, causal tokens, or explicit state-publishing workflows. Without such mechanisms, never pretend a snapshot represents a globally consistent transaction.

### 8.2. Disagreements between sources

Suppose IAM reports membership active while the Tenant service reports suspended. First, determine **which source is authoritative** for the specific attribute. Policy must not arbitrarily choose whichever value is more permissive. If conflicts cannot be resolved within the contract, return an indeterminate state and do not Permit sensitive actions.

### 8.3. Derived attributes

A derived attribute such as **isFinanceApprover** may be computed from department, role, and tenant membership. If the derived attribute is cached longer than its inputs, it can stay true after the role or membership has been revoked.

Derived attributes should carry dependency/version metadata or be recomputed when inputs change. During invalidation, track the dependency graph to evict affected derived values too.

## 9. Freshness of token and session claims

A JWT can carry role, tenant, or clearance claims. A valid signature proves the issuer minted the token and it has not been tampered with; **it does not prove every claim still reflects current state**.

Example token payload:

~~~json
{
  "sub": "U-17",
  "tenant": "T-ALPHA",
  "roles": ["InvoiceApprover"],
  "iat": 1795860000,
  "exp": 1795863600
}
~~~

If U-17 is removed from T-ALPHA after the token is issued, the tenant claim becomes stale. The system must define how to handle this:

- Access tokens with short, risk-appropriate lifetimes.
- Token introspection or server-side role/membership lookups for sensitive actions.
- Permission versions or security stamps to detect outdated tokens.
- Revocation lists/events or session invalidation.
- Re-checking tenant membership before using a claim as scope.

**Token expiration is not an instant revocation mechanism.** With a 60-minute token lifetime, membership changes could take up to 60 minutes to take effect unless another mechanism exists.

## 10. Freshness per policy category

### 10.1. Tenant membership

When a user leaves a tenant, new requests should not keep getting allowed via stale membership caches past the published bound. Define the authoritative source, revocation events, maximum propagation delay, and fallback behavior when the PIP is unreachable.

### 10.2. Ownership and sharing

When Document D-101 transfers ownership from U-17 to U-29 or sharing is revoked, the PIP must update relationships. U-17's cached Permits must be invalidated or given a sufficiently short TTL per sensitivity. For confidential files, reading current relationships at content-download time may be necessary.

### 10.3. Resource status

For write actions like approve/delete, do not rely solely on cached status. The PDP might evaluate an invoice as pending, while it transitions to paid before the API writes. Use transactions or conditional updates checking status in the database.

### 10.4. Classification and clearance

Escalating classification from internal to confidential must take effect according to security requirements. If the PIP has not yet received the new metadata, do not use the old classification to grant access. Subject clearance also requires an authoritative source and suitable revocation mechanism.

### 10.5. Environment attributes

Device posture, network zone, or risk score can fluctuate rapidly. An evaluation from session start may not suffice for a sensitive operation hours later. Specify which attributes must be re-evaluated per request, per session, or upon step-up actions.

### 10.6. Time-based policies

Policies may use business hours, expiration dates, or embargo times. Use a reliable server clock with clear timezone and boundary definitions. Never use client-supplied timestamps to prove a request falls within an allowed window.

## 11. TOCTOU: attributes can change after PDP evaluation

**TOCTOU (Time Of Check to Time Of Use)** occurs when checked state differs from state at execution time.

Example:

1. 10:00:00 PIP reads Invoice I-500 with `status=pending`, version 91.
2. 10:00:01 PDP returns Permit for `invoice:approve`.
3. 10:00:02 Another request pays the invoice; `status` becomes `paid`, version 92.
4. 10:00:03 The first API still executes UPDATE based on the stale decision unless it re-checks.

~~~mermaid
sequenceDiagram
    participant A as Approve API
    participant P as PDP/PIP
    participant DB as Billing DB
    participant B as Payment API

    A->>P: Check invoice status
    P-->>A: pending, version 91
    A->>P: Permit approve
    B->>DB: Mark invoice paid
    DB-->>B: version 92
    A->>DB: Update based on version 91
    DB-->>A: Conflict / no row updated
~~~

A sound design uses **optimistic concurrency** or transactions to update only if version/status match what was checked. Example:

~~~sql
UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version;
~~~

If affected rows equal 0, the request fails and must handle the conflict. However, this SQL statement locks only invoice state; if the policy also depends on membership/clearance that may have just been revoked, you need a matching permission consistency strategy (such as versions/leases or re-checking within an appropriate transaction).

### 11.1. Decision leases or version fences

In some architectures, the PDP returns **decision metadata** containing `policyVersion`, attribute versions, and a validity deadline. The PEP executes only if:

- Policy version meets the minimum required level.
- Critical attributes have not exceeded their maximum age.
- Resource version has not changed.
- Decision has not expired and binds to the exact subject/action/resource/request.

This is a form of **version fence**. It helps the PEP catch stale decisions, though only if the PEP can inspect current versions and trust the version issuer.

Never treat a time-limited Permit as “permanent authorization.” Once the lease expires, re-evaluate.

## 12. PIP: cache and refresh design

The PIP should distinguish data states:

| State | Meaning | Handling |
|---|---|---|
| **Fresh** | Meets freshness contract | Can supply to PDP |
| **Stale but bounded** | Aged, yet within policy-approved bounds | Use only for approved actions/contexts |
| **Expired** | Exceeds maximum age | Refresh or refuse to supply |
| **Unknown** | Value unknown | Do not guess |
| **Unavailable** | Source unreachable | Indeterminate/error per contract |
| **Conflicting** | Sources disagree on value/version | Resolve via source authority or do not Permit |

### 12.1. Stale-while-revalidate is not safe by default

A cache can serve an old value immediately while refreshing in the background to cut latency. This suits low-sensitivity display data, yet is dangerous for membership, admin permissions, owner, classification, or resource status when policy requires current values.

If using stale-while-revalidate, specify **which attributes**, **which actions**, and **maximum stale age** are acceptable. Never apply it blanket-wide across all attributes.

### 12.2. Caching by entity and version

Do not cache a composite permission object stripped of metadata. You may cache:

- subject membership by `(subjectId, tenantId)`;
- resource metadata by `(resourceType, resourceId)`;
- role/permission by `(roleId, policyVersion)`;
- relationships by `(subjectId, resourceId, relation)`;
- environment risk by session/device and expiration.

Each entry should carry `sourceVersion`, `observedAt/fetchedAt`, and `expiresAt`. Cache keys must include tenant or scope whenever values are tenant-dependent. Without scope, a value from T-ALPHA could be served for T-BETA.

### 12.3. Refresh on demand and prefetching

- **Refresh on demand:** When a decision is needed, the PIP fetches a fresh value if the entry is stale. Ensure requests finish within deadlines.
- **Prefetching:** Preload frequently used attributes to reduce latency. Manage versions, invalidation, and inactive subjects/resources.
- **Push updates:** Sources emit events on change; consumers update caches by version.
- **Periodic reconciliation:** Periodically compare caches with authoritative sources to catch missed events.

Combining these techniques usually works better than relying on TTL alone, though it adds complexity. Measure lag and define behavior when the event bus or source is unavailable.

## 13. PDP: evaluating freshness before evaluating policy

The PDP can receive attribute envelopes instead of raw values:

~~~json
{
  "attribute": "resource.classification",
  "value": "confidential",
  "source": "document-service",
  "sourceVersion": 118,
  "effectiveAt": "2026-11-28T09:58:00Z",
  "observedAt": "2026-11-28T09:58:01Z",
  "maxAgeMs": 5000
}
~~~

This example only illustrates the structure. The PDP must verify metadata came from a trusted PIP, versions are valid, timestamps fall within bounds, and the attribute applies to the exact entity under evaluation.

### 13.1. Freshness evaluation pseudocode

~~~ts
type AttributeEnvelope<T> = {
  value: T;
  source: string;
  sourceVersion: number;
  effectiveAt: number;
  observedAt: number;
  fetchedAt: number;
};

type FreshnessRule = {
  maxObservedAgeMs: number;
  maxSourceLagMs: number;
  requiredSource: string;
};

type FreshnessResult =
  | { state: "fresh" }
  | { state: "stale"; reason: string };

function checkFreshness<T>(
  item: AttributeEnvelope<T>,
  rule: FreshnessRule,
  nowMs: number
): FreshnessResult {
  if (item.source !== rule.requiredSource) {
    return { state: "stale", reason: "UNTRUSTED_SOURCE" };
  }

  const observedAge = nowMs - item.observedAt;
  const sourceLag = item.fetchedAt - item.observedAt;

  if (observedAge < 0 || sourceLag < 0) {
    return { state: "stale", reason: "INVALID_CLOCK_ORDER" };
  }

  if (observedAge > rule.maxObservedAgeMs) {
    return { state: "stale", reason: "ATTRIBUTE_TOO_OLD" };
  }

  if (sourceLag > rule.maxSourceLagMs) {
    return { state: "stale", reason: "SOURCE_LAG_TOO_HIGH" };
  }

  return { state: "fresh" };
}
~~~

This is TypeScript pseudocode to explain the contract. In a real system, never trust **source**, version, or timestamps just because the JSON contains those fields; envelopes must be produced by a trusted PIP or verified via signatures/transport identity. Clocks between source and PIP can skew; bound clock skew or prefer source-issued sequences/versions.

### 13.2. Freshness checks must depend on attribute and action

A rule might require:

- tenant membership no older than 2 seconds for `invoice:approve`;
- department no older than 15 minutes for `dashboard:read`;
- `resource.status` checked at the DB on updates;
- classification meeting a minimum version when opening confidential content.

These numbers are illustrative examples. When an attribute is stale, the PDP can ask the PIP to refresh; if a sufficiently fresh value cannot be obtained before the deadline, the PDP returns `Indeterminate` or an equivalent error. **Never silently relax freshness standards to preserve availability.**

## 14. Fail closed when freshness is not met

When a required attribute is too old, missing, or unverifiable, the system lacks grounds to return Permit. The PEP must block sensitive actions.

| Attribute state | Example | Appropriate outcome |
|---|---|---|
| Fresh and valid | Active membership at new version | PDP proceeds with evaluation |
| Stale within policy bounds | Department cache within SLA | May proceed |
| Stale beyond bounds | Admin membership cache expired | Refresh; if unable, do not Permit |
| Unknown/missing | `createdBy` absent | Indeterminate/Deny per policy; never assume |
| Unavailable | IAM timeout | Do not reuse stale Permit outside contract |
| Conflicting | IAM active, tenant source suspended | Resolve authority; if unclear, do not Permit |
| Revoked version newer than cache | sourceVersion 42 revoked, cache version 41 active | Version fence/invalidation blocks old version |

### 14.1. Deny and Indeterminate carry distinct semantics

- **Deny:** Policy had sufficient data and determined the subject is not permitted.
- **Indeterminate:** Could not evaluate due to missing or untrusted attributes, source errors, policy errors, or freshness violations.
- **NotApplicable:** No matching rule; per combining/default policy, never becomes Permit automatically.
- **Unavailable:** Decision could not be obtained from PDP/PIP within timeout.

All states other than a valid Permit must block execution, yet audits and HTTP responses should distinguish them. Deny may return 403; dependency/freshness failures may return 503 per API contract. Avoid recording source failures as “user lacks permission” if that distorts operational metrics.

### 14.2. Never auto-fallback to stale values

If the PIP cannot reach a source, that does not justify grabbing any cached value. A **last-known-good attribute** may be used only when the freshness contract for that specific attribute and action permits it, source/version is verified, and no newer revocation/invalidation event exists.

For admin privileges, tenant membership, high classifications, or sensitive write actions, the safe choice is usually to withhold Permit whenever required freshness cannot be verified.

## 15. Freshness in collection queries and batch operations

A list screen may evaluate access over thousands of documents. Fetching each attribute individually increases latency and the risk of inconsistent snapshots.

### 15.1. Versioned batch fetches

The PIP can batch-read required owners, classifications, and tenant memberships, provided it returns per-value metadata. Never apply a single shared timestamp to claim all attributes are fresh when they came from different replicas or sources.

### 15.2. Filter before pagination

Queries must filter by tenant/visibility before computing totals, facets, or page slices. If permissions change during pagination, cursors should bind to appropriate scopes/versions or re-evaluate queries. Never let total counts reveal documents whose access was revoked.

### 15.3. Bulk actions

For bulk approve, each invoice can have a different status or creator. A collection-level Permit is insufficient when policy depends on per-invoice attributes. Evaluate each item or use a batch decision with per-item results and ensure data does not change before writes.

**Partial success** vs. **all-or-nothing** must be specified. If some items are stale or cannot be evaluated, never silently process all items as allowed.

## 16. Event ordering, clock skew, and distributed systems

Freshness grows more complex with asynchronous events, replicas, and multiple regions.

### 16.1. Out-of-order events

Suppose membership version 42 is revoked, yet an older version-41 active event arrives late. The consumer must discard events older than the current version. Use monotonically increasing sequences/versions and idempotent handling.

### 16.2. Clock skew

If source A records `updatedAt` 10:00:05 while source B's clock runs 4 seconds fast, direct timestamp comparison can fail. Synchronize clocks, enforce clock-skew bounds, or use versions/causal ordering instead of timestamps alone.

### 16.3. Replica lag

The PIP just refreshed from a read replica that has not yet received the revocation transaction. `fetchedAt` is fresh, yet `sourceVersion` is stale. Contracts may require a **minimum version** or primary/quorum reads for sensitive actions.

### 16.4. Multi-region

Two regions can receive events at different times: one region revoked membership while another still caches active. If security requires rapid global effect, implement prioritized revocations, global version fences, or temporarily block sensitive actions in unsynchronized regions.

### 16.5. Lost or delayed event buses

Event invalidation optimizes updates, yet cannot be the sole mechanism if a lost event leaves access open indefinitely. Maximum TTLs, reconciliation, and consumer-lag alerts enforce bounds. Critical revocations may need synchronous paths or a kill switch.

## 17. Practical example: verifying freshness before allowing invoice approval

Suppose the policy requires:

- Subject is enabled.
- Subject holds `invoice:approve` in the invoice's tenant.
- Tenant membership is active and sufficiently fresh.
- Invoice is in `pending` status.
- Approver is not the creator.
- Required attributes come from trusted sources.

~~~ts
type AttrState<T> = {
  value: T;
  sourceVersion: number;
  observedAtMs: number;
  source: string;
};

type SubjectAttrs = {
  userId: string;
  enabled: AttrState<boolean>;
  tenantMembership: AttrState<"active" | "revoked">;
  canApprove: AttrState<boolean>;
};

type InvoiceAttrs = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: AttrState<"pending" | "approved" | "paid">;
};

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

function fresh<T>(
  attr: AttrState<T>,
  expectedSource: string,
  maxAgeMs: number,
  nowMs: number
): boolean {
  return (
    attr.source === expectedSource &&
    nowMs >= attr.observedAtMs &&
    nowMs - attr.observedAtMs <= maxAgeMs
  );
}

function decideInvoiceApproval(
  subject: SubjectAttrs,
  invoice: InvoiceAttrs,
  nowMs: number
): Decision {
  if (!fresh(subject.enabled, "iam", 3000, nowMs)) {
    return { effect: "Indeterminate", reason: "SUBJECT_ENABLED_STALE" };
  }
  if (!fresh(subject.tenantMembership, "membership", 2000, nowMs)) {
    return { effect: "Indeterminate", reason: "MEMBERSHIP_STALE" };
  }
  if (!fresh(subject.canApprove, "iam", 3000, nowMs)) {
    return { effect: "Indeterminate", reason: "PERMISSION_STALE" };
  }
  if (!fresh(invoice.status, "billing-db", 1000, nowMs)) {
    return { effect: "Indeterminate", reason: "INVOICE_STATUS_STALE" };
  }

  if (!subject.enabled.value) {
    return { effect: "Deny", reason: "SUBJECT_DISABLED" };
  }
  if (subject.tenantMembership.value !== "active") {
    return { effect: "Deny", reason: "TENANT_MEMBERSHIP_REVOKED" };
  }
  if (!subject.canApprove.value) {
    return { effect: "Deny", reason: "MISSING_APPROVE_PERMISSION" };
  }
  if (subject.userId === invoice.createdBy) {
    return { effect: "Deny", reason: "SELF_APPROVAL" };
  }
  if (invoice.status.value !== "pending") {
    return { effect: "Deny", reason: "INVOICE_NOT_PENDING" };
  }

  return { effect: "Permit", reason: "APPROVAL_ALLOWED" };
}
~~~

This is illustrative code demonstrating freshness contracts, not a complete policy engine. TTL values are purely explanatory. Real systems must verify the invoice's **tenantId** matches membership scope, trustworthy source identities, meaningful versions, and binding of attributes to the exact user/resource. This code alone does not prevent races after returning Permit; the API still needs conditional invoice updates and current-version/condition checks at write time.

### 17.1. Checking versions at the enforcement point

The PDP can return metadata:

~~~json
{
  "effect": "Permit",
  "policyVersion": "v13",
  "attributeVersions": {
    "subject.enabled": 42,
    "subject.tenantMembership": 42,
    "subject.canApprove": 42,
    "resource.status": 91
  },
  "evaluatedAt": "2026-11-28T10:05:00Z",
  "decisionExpiresAt": "2026-11-28T10:05:02Z"
}
~~~

The PEP can use attribute/resource versions to detect stale decisions. However, if the membership source has already advanced to version 43 (revoked) and the PEP has no way to learn that, comparing a snapshot against itself is insufficient. A version fence or appropriate authoritative-source check is required.

## 18. Testing attribute freshness

Freshness tests must prove not only that new values are read, but also that **stale values stop being used beyond limits**.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Fresh attributes, right source, valid version | PDP can proceed with evaluation |
| 2 | `subject.enabled` cache still active after revoke | No Permit from cache past allowed limit |
| 3 | Tenant membership stale beyond contract | Indeterminate/blocked |
| 4 | Owner just transferred from U-17 to U-29 | U-17 no longer gets Permit past limit |
| 5 | Pending invoice becomes paid before UPDATE | Conditional update fails |
| 6 | Classification changes from internal to confidential | Old metadata not used to grant access |
| 7 | Valid token yet membership revoked | Current membership governs per policy |
| 8 | PIP timeout when refreshing required attribute | Do not use stale value outside contract |
| 9 | Attribute missing or null | Never assign favorable default |
| 10 | Source not in allowlist | Do not trust attribute |
| 11 | Recent `fetchedAt` yet old `sourceVersion` from replica lag | Staleness caught via version/watermark |
| 12 | Revoke event arrives before older active event | Discard event with lower version |
| 13 | Invalidation event delivered twice | Consumer is idempotent |
| 14 | Event bus disconnected | TTL/reconciliation still bounds staleness |
| 15 | PIP clock ahead of source | Clock skew handled; no wrong conclusion |
| 16 | Timestamp in the future | Attribute treated as invalid |
| 17 | Department cache still within freshness contract | Usable for allowed actions |
| 18 | Same department, yet sensitive action requires fresh lookup | PDP requests refresh |
| 19 | Snapshot holds versions from multiple sources | Never compare versions across distinct namespaces |
| 20 | Derived `isApprover` not invalidated after revoke | Test catches and blocks stale derived attribute |
| 21 | Cached Permit keyed only by URL | Never reused for different principal/resource |
| 22 | Cached Deny after role was just granted | Refreshed per TTL/invalidation to avoid indefinite lockout |
| 23 | List query has some stale items | Does not leak out-of-scope items |
| 24 | Bulk approve includes an already-paid invoice | That item is not processed |
| 25 | PDP evaluated on resource version 91, DB already at 92 | PEP/DB rejects due to version mismatch |
| 26 | Revoke event arrives slower than SLO | Propagation lag alert fires |
| 27 | Two regions hold different membership versions | Drift detected; sensitive actions follow safe fallback |
| 28 | Policy freshness threshold modified | Regression tests verify each action category |
| 29 | Attribute envelope `sourceVersion` tampered with | Integrity/authentication check catches it |
| 30 | Audit of a Permit decision | Records appropriate attribute versions, source, policy version, and `evaluatedAt` |

### 18.1. Fault injection

In a test environment, simulate:

- PIP returning stale caches;
- read-replica lag;
- delayed revocation events;
- out-of-order events;
- clock skew;
- IAM timeouts;
- membership version incrementing between check and use;
- resource status changing between PDP Permit and DB update.

For every case lacking sufficiently fresh data per contract, assert that **sensitive action executions equal 0**. For TOCTOU, assert the DB is never updated based on an old version.

## 19. Auditing and operating freshness

An ABAC decision needs sufficient audit trail to answer: **Which values did the PDP use, from which source, at which version, and at what time?**

| Audit field | Meaning |
|---|---|
| `principalId` / `action` / `resourceId` / `tenantId` | Specific request |
| `policyId` / `policyVersion` | Evaluated rule |
| `attributeName` / `source` | Attribute and source |
| `sourceVersion` | Version at source |
| `observedAt` / `fetchedAt` | Relevant timestamps |
| `freshnessState` / `ageMs` | Fresh, stale, unknown, and age |
| `decision` / `reasonCode` | Permit, Deny, or Indeterminate |
| `snapshotId` / `requestId` | Links decision data |
| `enforcementOutcome` | Whether PEP executed or blocked |

You do not necessarily have to log raw PII or detailed classifications if doing so creates separate risks. You can log hashes, versions, or reason codes while storing detailed data in an access-controlled audit store.

### 19.1. Metrics to monitor

- P50/P95/P99 attribute age by source and attribute type.
- PIP cache hit, miss, refresh failure, and stale response rates.
- Event propagation lag, consumer lag, invalidation failures.
- Rate of PDP returning Indeterminate due to attribute freshness.
- Number of Permits rejected at the PEP due to version fences/decision expiry.
- Time from revocation `effectiveAt` until stale Permits stop occurring.
- Version drift across caches, replicas, and authoritative sources.
- Rate of TOCTOU conflicts when resource status changes.

**Revoke propagation latency** is a key security metric: it measures from when revocation takes effect until PEPs/PDPs stop honoring the old permission. A low average with a high P99 can still leave a significant exposure window.

### 19.2. Runbook when freshness is violated

1. Identify affected attributes and actions.
2. Identify authoritative source, current version, and cache/replica versions.
3. Check event lag, consumer failures, read-replica lag, and clocks.
4. Confirm the PEP is blocking actions when freshness contracts are breached.
5. Invalidate or refresh caches per procedure; never manually edit permission data without an audit trail.
6. Inspect any Permit decisions issued during the stale window and assess actual access that occurred.
7. Restore synchronization, run regression/fault-injection tests, and write a post-incident review.

## 20. Common mistakes

### Mistake 1: Assuming recently fetched means fresh

The PIP may have just queried a lagging replica and received a stale value. **A recent `fetchedAt` does not replace `sourceVersion`/watermarks.**

### Mistake 2: Using the same TTL for every attribute

Department and admin membership carry different risks. **TTLs must match attribute × action × sensitivity**, not cache convenience.

### Mistake 3: Trusting an unexpired JWT as proof of active roles

A JWT can remain valid after a user has been revoked. You need appropriate token lifetimes, lookups, versions, or revocation checks.

### Mistake 4: Using stale-while-revalidate for every policy

Serving stale membership to cut latency can preserve access after revocation. Use stale values only when the contract explicitly allows it.

### Mistake 5: Relying solely on event invalidation

Event buses can lose or delay messages. Versions, maximum TTLs, reconciliation, and alerts are needed.

### Mistake 6: Failing to handle out-of-order events

An older active event arriving after a newer revoke can resurrect permissions. Consumers must enforce monotonic version checks.

### Mistake 7: Assuming timestamps from different services are directly comparable

Clock skew and differing timestamp origins lead to wrong freshness conclusions. Use versions/sequences or clock-skew bounds.

### Mistake 8: Checking permissions once and writing unconditionally

Resource status/owner can change after Permit. Conditional updates/transactions and re-checks of critical attributes are required.

### Mistake 9: Conflating missing, false, and unavailable

Absent membership, `membership=false`, and inability to read membership are three distinct states. Never interpret a fetch error as a valid attribute value.

### Mistake 10: Auditing only Permit/Deny

Without source/version/age, it is hard to explain why the PDP used stale data. Record appropriate freshness metadata.

### Mistake 11: Derived attributes lacking dependency tracking

`isApprover` can go stale after a role changes. Track input sources and invalidate derived values.

### Mistake 12: Having no revocation SLO

“Eventual consistency” without a measurable bound leaves old permissions alive too long. Define maximum revocation delay and monitor P99.

## 21. Scenario exercise

A SaaS product has a policy:

> Users may read a document if they are an active tenant member, their clearance is high enough for the document's classification, and the document has not been recalled.

Sources:

- IAM provides `enabled`, `clearance`, and `membership`.
- Document DB provides `classification` and `status`.
- PIP caches IAM for 30 seconds and Document metadata for 10 seconds.
- Event bus emits `MembershipRevoked` and `ClassificationChanged`.
- Two PDP replicas run in two regions.

A user's membership is removed at 10:00:00. The event reaches region A at 10:00:02 and region B at 10:00:12. Meanwhile, the user calls the API in region B at 10:00:05. Region B's PIP still has active membership in cache.

**Questions:**

1. Why can the policy be correct while region B still produces the wrong result?
2. Does a 30-second cache satisfy the revocation requirement? What information is needed to decide?
3. How can you detect a recent `fetchedAt` paired with an old `sourceVersion`?
4. How should sensitive requests in region B be handled before the revoke event arrives?
5. If classification changes to confidential and the event is lost, what backup mechanism catches it?
6. What should audits record to investigate a Permit issued during a stale window?

**Suggested answers:**

1. Region B's PDP evaluated using a stale membership cache; the data no longer reflects the `effectiveAt` state.
2. You need to know the maximum tolerated revocation delay, cache source, replica lag, event propagation, and how the PEP checks versions. A 30-second TTL may exceed the SLO.
3. Compare `sourceVersion` against the authoritative source's minimum version/watermark, not just the fetch timestamp.
4. If the action requires current membership and it cannot be verified, do not Permit; refresh/read the authoritative source or return a temporary error.
5. Maximum TTL, reconciliation, version comparison, event-lag alerts, and periodic verification queries.
6. Principal, action, resource, tenant, policy version, attribute value/state or hash, source, `sourceVersion`, `observedAt/fetchedAt`, age, region, decision, and `requestId`.

## 22. Attribute freshness implementation checklist

- [ ] List all subject/resource/action/context attributes used by policies.
- [ ] Identify authoritative sources and owners for each attribute.
- [ ] Distinguish `effectiveAt`, source `updatedAt`, `observedAt`, and `fetchedAt`.
- [ ] Attach meaningful `sourceVersion`/sequences or watermarks.
- [ ] Define freshness contracts by attribute × action × resource sensitivity.
- [ ] Ensure TTLs have measurable bounds not exceeding maximum revocation delay.
- [ ] Include subject/resource/tenant scope in cache keys where needed.
- [ ] Implement event invalidation with outbox, retries, idempotency, and monotonic version checks.
- [ ] Put reconciliation in place to catch lost events or replica lag.
- [ ] Track dependencies and invalidate derived attributes.
- [ ] Handle revocation and versioning for JWT/session claims.
- [ ] Have PIP distinguish fresh, stale, expired, unknown, unavailable, and conflicting states.
- [ ] Ensure PDP refuses overly stale attributes for sensitive actions.
- [ ] Ensure PEP blocks execution whenever a trustworthy Permit is absent.
- [ ] Verify status/version at write time for write actions to prevent TOCTOU.
- [ ] Enforce per-resource freshness in batch/list/export without leaking counts/facets.
- [ ] Define multi-region propagation SLOs and version-drift handling.
- [ ] Record policy version, attribute source/version/age, and `requestId` appropriately in audits.
- [ ] Monitor stale rates, event lag, revoke latency, and Indeterminate metrics.
- [ ] Run fault-injection tests covering stale caches, lost/out-of-order events, clock skew, and replica lag.

## Key takeaways

**Attribute freshness is the requirement that ABAC attributes still reflect effective state when the PDP uses them to make a decision.** A freshly fetched value is not necessarily fresh if a replica lags; a valid JWT does not guarantee membership is still active; a just-returned Permit does not guarantee the resource remains unchanged when the PEP writes. Define authoritative sources, versions, and freshness contracts per attribute/action; combine TTLs, event invalidation, reconciliation, and version fences; distinguish stale from missing/unavailable; and re-check at write time to prevent TOCTOU. Whenever required attributes cannot be verified as sufficiently fresh, **never grant Permit from stale data outside the contract**.
