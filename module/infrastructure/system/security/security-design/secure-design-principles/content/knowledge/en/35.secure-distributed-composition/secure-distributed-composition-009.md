# Eventual Consistency and Access Permissions

Consider a document-sharing system: the document owner revokes a collaborator's view access, the permission management service returns "Revoked," yet a document-reading API keeps serving from a stale permission replica for several seconds. During that lag, the collaborator can still download the document even though access already looks removed in the UI. The system may be behaving **correctly under eventual data consistency**, while **violating security expectations** for permission revocation.

In the **Secure distributed composition** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, this lesson treats reliance on eventually consistent data as a **security architecture decision**. The goal is combining least privilege, secure defaults, defense in depth, fail-safe error handling, trust boundaries, and operability so access is never inadvertently broadened by lagging replicas, out-of-order events, or unprocessed messages.

There is no blanket answer that "eventual consistency is insecure." This model fits many low-sensitivity datasets, yet when `allow/deny` decisions depend on lagging state, the architecture must define **minimum freshness**, **effective revocation timing**, **risk bounds during unsynchronized windows**, and **verification methods**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain eventual consistency, stale reads, read replicas, caches, event propagation, and the gap between converging data and always-accurate access decisions.
2. Identify security windows when granting permissions, revoking access, locking accounts, changing roles, or transferring ownership in distributed architectures.
3. Classify operations by consistency needs; choose direct permission checks, ordered sync, versions/epochs, leases, or time-bounded caches based on risk.
4. Design `authorization` enforcement at resource-consumption points, protecting async tasks, read-model queries, and pre-issued URLs/tokens.
5. Handle dropped, duplicate, delayed, or out-of-order messages; measure revocation lag and run network-partition drills.
6. Establish clear acceptance criteria before putting eventual-consistency-dependent authorization decisions into production.

## 2. What Is Eventual Consistency?

A system exhibits **eventual consistency** when, once updates stop, replicas gradually converge toward the same state—assuming distribution/sync mechanisms operate within design assumptions. Between an update and convergence, replicas may return differing values. Eventual consistency itself **does not promise** every replica updates within a fixed deadline.

For example, at `t0`, the authoritative store holds `document:42, user:B, permission:read`. The owner revokes at `t1`. The authoritative store commits `DENY` at `t2`, yet an API in Region B reads a stale `ALLOW` replica until `t5`. If the API trusts that replica to decide permissions, a **revocation window** opens from `t2` until the new permission branch takes effect.

| Concept | Meaning | Security considerations |
| --- | --- | --- |
| Strong/linearizable read | Reads reflect a single consistent operation order at the right observation point | Helpful for decisions needing current permissions; verify source and storage guarantees |
| Eventual consistency | Replicas may temporarily disagree yet converge later | Insufficient alone for revocations needing immediate effect |
| Stale read | Reading state older than committed writes at the authority | Can falsely grant access or wrongly deny |
| Read-your-writes | Subject sees updates they just wrote | Improves UX; does not ensure **all** other services see the update |
| Monotonic reads | A session never reads state going backward in version | Prevents session flicker; does not replace permission checks elsewhere |
| Cache TTL | Policy limit on cache lifetime | Not a guarantee of immediate revocation; tokens/URLs and other caches still apply |
| Authorization snapshot | Deciding from a version/snapshot of permissions | Must define whether snapshots stay usable after revocation |

Key point: **"eventual" describes data convergence, whereas "permitted" is a business and security decision**. A valid `ALLOW` cannot be inferred merely because permission replicas will eventually catch up.

## 3. Placing Access Permissions in a Distributed Model

In microservice or multi-region architectures, permission checks may involve:

- **Identity provider (IdP):** verifies users, service identities, and session state.
- **Policy decision point (PDP):** evaluates rules and relationships across subject, action, and resource.
- **Policy enforcement point (PEP):** blocks or permits directly at APIs, services, workers, or download gates.
- **Authoritative permission store:** source of truth for roles, ACLs, sharing links, and revocation states.
- **Permission replicas or caches:** lower latency at the risk of serving stale data.
- **Event bus and consumers:** distribute `permission.granted`, `permission.revoked`, `role.changed` events.
- **Read models/search indexes:** serve visible resource lists in CQRS architectures, often updated asynchronously.
- **Object storage/CDN:** serve files via previously issued credentials or URLs.

A system can authenticate users flawlessly yet still enforce permissions wrongly if PEPs use stale policies or ACLs. Also distinguish **metadata read rights**, **content read rights**, **write execution rights**, **download-URL issuance rights**, and **continuing running tasks**; these paths often cross distinct enforcement boundaries.

### 3.1. Reference Architecture

```mermaid
flowchart LR
    U[User or workload] --> API[Gateway and business services]
    API --> PEP[PEP: check permission at operation]
    PEP --> PDP[PDP / policy engine]
    PDP --> A[(Authoritative permission store)]
    A --> O[Event outbox]
    O --> B[Event bus]
    B --> C[Version-checking consumer]
    C --> V[(Replica / cache / read model)]
    API --> D[(Data and object storage)]
    API --> W[Job queue]
    W --> J[Worker with own PEP]
    J --> PDP
    PEP --> L[(Independent audit)]
    J --> L
```

This diagram is illustrative. Depending on requirements, the PDP may read freshness-controlled replicas or the authoritative store. Crucially, **PEPs remain accountable at every enforcement point**, including workers and content downloads; UI filters or search listings never suffice for authorization.

## 4. How Desynchronization Windows Become Attack Paths

### 4.1. Confirmed Revocation Yet Still Effective on Replicas

Suppose user B previously had read access to document X. The owner revokes it at the origin, yet a nearby API uses an event-updated cache. If the event lags, B can still call `GET /documents/X`. This is a **decision freshness policy** flaw rather than an authentication bug.

### 4.2. Account Locked While Sessions/Tokens Stay Valid

An account is locked due to suspected compromise. The IdP persists `disabled`, yet signed, unexpired access tokens may still be accepted by offline-verifying services. If services verify only signature and expiry without risk-appropriate status revocation checks, locking the account fails to halt operations.

### 4.3. Role Changed After Job Enqueued

A user requests an export while holding permission, then loses it before the worker executes. If the worker trusts `authorized=true` in the job payload, the export completes post-revocation. This is a **time-of-check to time-of-use (TOCTOU)** vulnerability.

### 4.4. Cross-Service Operations With Divergent Permission Snapshots

Gateway sees the `editor` role revoked while an internal service still sees `editor` in a stale cache. If Gateway forwards requests and the service skips action-level rechecks, unauthorized writes can run.

### 4.5. Permissions Change Yet Pre-Issued Download URLs Still Work

A pre-signed URL may be honored by object storage independently of current ACL tables. Revoking sharing in the app does not automatically revoke issued URLs. Design short TTLs, permission-checking download proxies, or link-invalidation mechanisms.

## 5. Risk Table by Permission Change Type

Not all permission updates carry equal stakes. Updating a user display name tolerates higher lag; locking a compromised account accessing confidential data usually demands fast blocking.

| Change | When replica lags | Primary risk | Recommended consistency requirement |
| --- | --- | --- | --- |
| Granting new view access | Old replica still denies | Legitimate user disruption | Bounded lag tolerable; show pending state |
| Revoking read access to sensitive docs | Old replica still allows | Data disclosure | Require sufficiently fresh decisions or extra blocking/revocation controls |
| Elevating admin privileges | Old replica misses new rights | Temporary user denial | Grant only once verified; never "compensate" with broad rights |
| Demoting admin privileges | Old replica still allows edits | Unauthorized privileged writes | Prioritize high freshness and commit-time verification |
| Locking account or revoking session | Services accept old tokens/sessions | Compromised account keeps acting | Revocation controls enforced at sensitive action points |
| Changing ownership or tenant | Consumers use stale ownership | Cross-tenant access, wrong-target edits | Check authoritative state at read/write points |
| Changing data retention policy | Jobs apply old policy | Storing/exporting data against policy | Bind policy version and check conditions before irreversible actions |

A helpful rule is separating **consequences of stale allow** from **consequences of stale deny**. Stale deny causes friction; stale allow causes data exposure or privilege escalation. Still, in emergency-rescue operations, false denials can also carry severe consequences; provide designed, audited emergency flows rather than dropping controls.

## 6. Distinguishing Effective Points of Permission Changes

Saying "revocation succeeded" is ambiguous if services disagree on meaning. Clarify these milestones:

1. **Command accepted:** server received request, not yet necessarily durable.
2. **Source committed:** authoritative permission store persisted the new state.
3. **Decision visible:** PDP/PEP can evaluate decisions under the new version.
4. **Propagated:** affected replicas, caches, and read models received updates or invalidations.
5. **Enforced on active capabilities:** already-issued sessions, jobs, URLs, leases, or credentials are handled per revocation policy.
6. **Verified:** evidence from telemetry or enforcement-point checks matches system commitments.

If the system guarantees only step 2, the UI should accurately state "Request recorded" or specify committed enforcement scope/lag. Never claim "All access blocked" without verifying other enforcement points and pre-existing capabilities.

### 6.1. Timeline Diagram of a Stale Allow

```mermaid
sequenceDiagram
    participant O as Document owner
    participant A as Authoritative permission store
    participant B as Event bus
    participant C as Region B permission cache
    participant P as Document read API
    O->>A: Revoke user B on document X
    A-->>O: Committed version 8
    A->>B: permission.revoked v8
    Note over B,C: Event delayed
    P->>C: Check B permission on X
    C-->>P: ALLOW from version 7
    Note over P: Stale allow if P trusts cache alone
    B->>C: permission.revoked v8
    C-->>P: Subsequent checks: DENY
```

To eliminate this window for actions requiring immediate revocation, redesign the decision path or blocking mechanism; merely speeding up the event bus never yields absolute instantaneous guarantees.

## 7. Defining Sources of Truth and Enforcement Points

Every permission type needs an **authoritative source**. Document sharing lives in the sharing service; account status lives in the IdP; transfer limits live in the financial service. Never let multiple consumers edit local ACLs as equal sources of truth without provably safe conflict resolution.

Sensitive requests should verify at minimum:

- **Subject:** verified user/workload identity; distinguish initiator from executing service.
- **Action:** read, edit, export, share, delete, approve, or alter permissions.
- **Resource:** concrete object, tenant, current state, and sensitivity level.
- **Context:** step-up auth conditions, device, purpose, expiry, session, and trusted signals.
- **Permission/policy version:** which state drives the decision, and is its freshness adequate?
- **Enforcement point:** which service/worker/storage actually permits or blocks, and is it audited?

Separating **PDP** from **PEP** helps organize policies, yet never put the PEP solely at the gateway if backends are reachable via message queues, internal services, or task schedulers. Whenever final data paths have multiple callers, every caller must pass proportional permission checks.

## 8. Pattern 1: Authoritative Permission Checks for Sensitive Actions

For actions where stale allow is unacceptable, evaluate against the authoritative permission store with required consistency at execution time—e.g., restricted exports, ownership changes, admin grants, payments, or deletions.

```text
handle_sensitive_action(request, verified_session):
    actor = authenticate(verified_session)
    resource = load_authoritative_resource(request.resource_id)
    if actor is invalid or resource is unavailable:
        return deny_or_defer()

    decision = authz_service.check_fresh(
        actor = actor,
        action = request.action,
        resource = resource,
        required_consistency = "authoritative"
    )
    if decision != ALLOW:
        return deny_or_defer()

    # Ensure state and permission preconditions still hold at commit.
    return execute_under_transaction_or_version_fence(
        actor, resource, decision.policy_version, request
    )
```

This is **architectural pseudocode**, not an off-the-shelf API. Checking permissions and mutating data may require single-store transactions, optimistic concurrency, compare-and-swap, bounded locks, or version-binding protocols. Checking the authority minutes before executing **still suffers TOCTOU** without commit-time guardrails.

### 8.1. When Online Checks Are Unavailable

For sensitive actions, never silently convert `UNKNOWN` to `ALLOW`. Options:

1. Return a transient retryable error.
2. Place the request in `pending` state **without executing side effects**.
3. Use a pre-designed emergency channel with independent verification, narrow scope, and auditing if business truly requires it.

Avoid both extremes: "every action must hit the origin" and "caches are always fine." Freshness demands should reflect **consequences** and **ability to contain post-action fallout**.

## 9. Pattern 2: Versions, Epochs, and Ordering Checks

When the same permission object changes repeatedly, events can arrive out of order. Example:

```text
v10: Grant view permission to user B
v11: Revoke view permission from user B

Consumer receives v11 first, then receives v10 from a retry.
If overwriting by "last event wins," revoked permissions turn back on.
```

The typical fix assigns **authoritatively increasing versions** per permission set or object; consumers apply only events newer than seen versions. Versions must be issued atomically with source changes; wall-clock timestamps from hosts are not reliable total ordering sources.

### 9.1. Out-of-Order-Resistant Consumer Pseudocode

```text
apply_permission_event(event):
    require(validated_event_origin(event))
    require(valid_schema_and_scope(event))

    transaction:
        current = permission_projection[event.permission_key]
        if event.version <= current.version:
            acknowledge_duplicate_or_stale(event)
            return

        if event.version > current.version + 1:
            mark_gap_and_reconcile_from_authority(event.permission_key)
            return

        permission_projection[event.permission_key] = {
            value: event.new_value,
            version: event.version
        }
        commit()
```

This pseudocode enforces **contiguous versions**; not every system requires `current + 1`. If events carry trusted full snapshots, you can apply the highest version without every prior delta; if delta events, skipping gaps corrupts read models. Match rules to your event contract.

### 9.2. Authorization Epochs

Some designs bind an **epoch** or `permissions_version` to accounts, tenants, or objects. On revocation, the authority increments the epoch. Tokens or capabilities carrying older epochs are rejected **if enforcement points learn the new epoch in time**. Merely adding an epoch field to tokens while PEPs read current epochs from stale caches fails to eliminate stale allows.

Versions/epochs help **detect stale data**; enforcing fast revocation still requires reliable verification/propagation, bounded TTLs, or sufficiently consistent central blocking points.

## 10. Pattern 3: Bounded Permission Caches and Invalidation

Not every low-sensitivity read needs a direct origin ACL query. Caches reduce latency and PDP load, yet need a risk-calibrated **freshness contract**.

### 10.1. Classifying Cacheable Decisions

| Decision class | Example | Approach |
| --- | --- | --- |
| Verified access to public content | Viewing public articles | Cache appropriately, checking public-state versions if needed |
| Normal internal document reads | Team members viewing internal docs | Short-lived cache acceptable if stale-allow risk is evaluated and accepted |
| Sensitive data exports | Downloading thousands of records | Check fresh permissions at creation and execution; avoid long caches |
| Modifying ACLs, locking accounts, transferring owners | Altering others' rights | Query authoritative store and enforce commit-time preconditions |
| Financial control actions | Transfers, limit changes | Match business consistency needs and write-time checks |

Caches should store **scoped decisions**: actor, action, resource, tenant, required purpose/context, policy version, and expiration. If the cache key is just `document_id`, user A's `ALLOW` can serve user B. If the key omits `action`, view permissions can pass for edit permissions.

Conceptual key example:

```text
authz:<tenant>:<principal>:<action>:<resource>:<policy-version>:<context-class>
```

Do not put sensitive identifiers directly into logs or exposed key names. Design data protection, key size bounds, cache invalidation, and cardinality limits.

### 10.2. TTL Does Not Promise Immediate Revocation

Suppose TTL = 30 seconds. A cached permission right before revocation may stay usable for nearly 30 seconds **assuming** the cache honors TTL, never self-extends stale allows, handles clocks/timing properly, and no other replicas or tokens outlive it. TTL limits **only that cache layer**, not the entire system.

Event invalidation shortens normal lag, yet if events drop or networks partition, TTL remains the upper bound. For operations disallowing stale allows, never claim "we have invalidation, so it's safe"—enforce fresh checks or block while unsynchronized.

### 10.3. Is Stale-While-Revalidate Appropriate?

Returning stale cached data while refreshing asynchronously is common for low-sensitivity content. For **sensitive ALLOW decisions**, stale-while-revalidate widens stale-permission windows exactly when revocation occurs. Forbid serving expired `ALLOW`s on actions requiring current permissions; when decision sources fail, return `UNKNOWN` and handle per fail-secure policy.

## 11. Sessions, Access Tokens, and Issued Capabilities

An API may be guarded by JWTs or other tokens. Distinguish:

- **Valid signature:** token was signed by a trusted issuer and is untampered.
- **Valid lifetime:** token falls within its verified validity window.
- **Current permission validity:** the user still holds rights to the resource and action at usage time.

The first two **do not prove the third**. If a token embeds role `admin` at issuance, revoking the role does not automatically update existing tokens. Options include short-lived tokens, authoritative session/token status checks, versions/epochs, resource-scoped rights, or service-enforced session revocation.

### 11.1. Choosing Strategies by Risk

| Token / capability type | Strength | Revocation risk | Mitigation |
| --- | --- | --- | --- |
| Long-lived self-contained token | Fast offline verification | Old permissions remain until expiry without extra checks | Suitable short lifetimes; step-up/online checks for sensitive operations |
| Short-lived token | Shrinks stale usage window | Window still persists until expiry | Define acceptable lifetime and refresh flow |
| Introspected token | Can check server-side status | PDP/IdP must be reachable; introspection caches can still lag | Define TTLs, fail secure, and load caps |
| Resource/action-narrow capability | Bounds leak blast radius | Still usable until expiry without revocation controls | Bind targets, recipients, lifetimes, and usage preconditions |
| Direct signed URL | Efficient storage/CDN downloads | Downloads can continue after app ACL changes | Short TTLs, object bounds, proxy/indirection for fast revocation |

No single strategy solves every case. A URL with a five-minute TTL remains usable throughout its window; if near-immediate revocation is needed, enforce permission checks at a download proxy or storage layer supporting live denial. Rotating a shared signing key breaks many legitimate links; understand scope and consequences.

### 11.2. Permission Changes Mid-Download Stream

A check before streaming starts does not inherently halt already-sent bytes. Architectures must define policies for in-flight transfers: let legally started transfers finish, block subsequent chunks/batches, or terminate streams upon detecting revocation. Choices depend on sensitivity, enforcement capabilities, and product commitments; **never promise "instant revocation"** once data has already reached clients or been copied.

## 12. Async Tasks and Sagas: Checking Permissions at the Right Time

Background jobs can outlive user sessions. Steps `request accepted` → `job queued` → `worker started` → `data exported` → `file delivered` may span minutes. Determine at each sensitive step whether permissions must be re-evaluated.

### 12.1. Minimal Job Contract

```json
{
  "job_id": "export_job_92",
  "created_at": "2026-12-03T02:10:00Z",
  "requested_by": "principal_pseudonymous_4a",
  "tenant_id": "tenant_12",
  "action": "customer.export",
  "resource_scope": "team_8_customers",
  "purpose": "customer_support",
  "request_authz_version": 51,
  "expires_at": "2026-12-03T02:20:00Z",
  "schema_version": 2
}
```

This is sample data. Workers **must never trust** `tenant_id`, `requested_by`, or `request_authz_version` from client-crafted messages. Queues/brokers must authenticate publishers and receiving workloads; jobs are created by permission-checked services with explicit scopes, expirations, and duplicate protections.

### 12.2. Job Execution Pseudocode With Fresh Permission Checks

```text
run_export_job(job):
    require(validated_job_origin(job))
    require(job.state == PENDING and job.not_expired())

    actor = resolve_authoritative_principal(job.requested_by)
    target = resolve_authoritative_scope(job.tenant_id, job.resource_scope)
    decision = authz.check_fresh(actor, job.action, target)
    if decision != ALLOW:
        mark_job_denied_and_audit(job)
        return

    # Jobs may run long: bound segments and recheck before
    # irreversible actions like publishing links or transferring data.
    data = collect_authorized_pages(job, max_pages, max_bytes)
    if authz.check_fresh(actor, job.action, target) != ALLOW:
        discard_unpublished_output_and_audit(job)
        return

    publish_with_scoped_policy(job, data)
    audit(job, "completed")
```

This pseudocode is illustrative. For large jobs, decide whether revocation between pages halts immediately; use per-batch checks, short permission leases, or cancellation support. Each strategy trades off a chosen window. Workers must enforce policies on actual data read rather than trusting an `authorized` checkbox from enqueue time.

### 12.3. Sagas Do Not Guarantee Secure Rollbacks

In multi-service flows, sagas coordinate steps and compensations. Yet "sent an email with attachments" or "transferred data externally" cannot be undone with a simple reverse event. Therefore:

1. Place authentication, authorization, and consistency checks **before hard-to-reverse effects**.
2. Keep state `pending` until required preconditions are verified.
3. Use idempotency keys to stop retries from doubling execution.
4. Distinguish compensations that truly reverse state from those that only mitigate impact.
5. Preserve audits, correlation IDs, and evidence when steps fail.

## 13. Reliable Event Delivery With Outbox/Inbox

A common flaw: a service writes permissions to its DB, then publishes an event to a broker. If the process crashes post-commit yet pre-publish, replicas may **never receive** the event. "Eventual consistency" fails to converge without recovery paths.

### 13.1. Transactional Outbox

Designs commonly use **transactional outbox**: ACL changes and outbox entries commit in the **same transaction** at the authoritative store. Publishers read the outbox and emit events with retries; consumers apply them idempotently.

```mermaid
sequenceDiagram
    participant C as Resource owner
    participant A as AuthZ Service + DB
    participant O as Outbox Publisher
    participant B as Event Bus
    participant R as Consumer Replica
    C->>A: revoke(resource, principal)
    A->>A: Transaction updates ACL and writes outbox v19
    A-->>C: Commit succeeded
    O->>A: Read unpublished outbox
    O->>B: permission.revoked v19
    B->>R: Deliver event
    R->>R: Verify origin, version, idempotency
    R-->>B: Acknowledge after durable write
```

Outbox shrinks event loss between DB commit and publish, yet provides no global exactly-once guarantee. Events can still duplicate, arrive late, or require retries; consumers need **inbox/deduplication**, version handling, and periodic reconciliation.

### 13.2. Permission Event Contracts

Permission events should include:

| Field | Purpose |
| --- | --- |
| `event_id` | Identifies event for deduplication |
| `aggregate_id` / `permission_key` | Authoritative state key and ordering unit |
| `aggregate_version` | Detects stale/new updates, handles reordering |
| `event_type` | Distinguishes grant, revoke, policy change, account disable |
| `occurred_at` and `published_at` | Measures timing and lag; never replaces version ordering |
| `tenant`, `resource_ref`, `actor_ref` | Defines scope with data-minimization policies |
| `policy_version` | Links to governing rule set |
| `schema_version` | Consumer compatibility and upgrades |
| `correlation_id` | Links request chains and audits |

For sensitive events, publishers and consumers require least-privilege pub/sub permissions, protected authenticated channels, and schema validation. Never broadcast full identifiable PII/ACLs to every subscriber merely to sync one permission change.

### 13.3. Duplicates, Drops, Reordering, and Poison Events

- **Duplicates:** replaying `v19` must not repeat side effects like sending links or double-granting.
- **Reordering:** never let `grant v18` overwrite `revoke v19`; check versions at consumers.
- **Drops/gaps:** reconcile against the permission source, rebuild projections, or block high-freshness actions until caught up.
- **Poison events:** schema-invalid messages must not loop forever blocking queues; route to restricted failure queues, alert, and handle with auditing.
- **Network partitions:** when revocations cannot propagate, enforce cache/lease and freshness rules; never treat `last_successful_sync` as permanent.

## 14. CQRS, Search Indexes, and Data Visibility

CQRS splits authoritative writes from event-updated **read models**. Serving "list of documents a user can view" from search indexes or materialized views is a common pitfall.

### 14.1. What Can Stale Read Models Expose?

Even if content-download endpoints check fresh permissions, stale search listings can still leak **document titles**, **owners**, **record existence**, **snippets**, **result counts**, or sensitive states. Classify metadata sensitivity and protect search results, autocomplete, and faceted counts by risk.

Design pattern:

1. Read models find **candidates** matching queries without acting as final access authority.
2. Serving layers recheck permissions on each candidate using sufficiently fresh sources/versions, especially before returning sensitive metadata.
3. Design pagination and total counts carefully; filtering after global counts leaks counts of out-of-scope resources.
4. Content-fetch and link-generation APIs continue checking permissions at enforcement points.

For huge datasets, per-candidate authorization has notable cost. Consider tenant-scoped indexes, per-principal projections, or policy-aware search paired with version/freshness checks and extra validation on sensitive hits. This is a **quantifiable architectural trade-off**, not an excuse to skip permission checks.

### 14.2. Transferring Ownership Between Tenants

When an object moves from tenant A to B, neither tenant should read simultaneously during updates just because read models briefly hold two entries. Objects need explicit transfer states, authoritative operations, and blocking/fresh checks on content reads. Ownership invariants must hold regardless of index update speed.

## 15. Session Consistency, Snapshots, and Fencing

Some datastores provide consistency tokens, read timestamps, snapshot versions, or "read at least version X" semantics. These help clients or services request reads **no older than a known update** when properly supported.

For instance, after a document owner commits revocation at `version=27`, an API receiving requests can mandate evaluating against permission state `>=27` instead of arbitrary replicas. However, if the API does not know `v27` occurred, it cannot request an unknown version. Define how minimum-version hints are passed, protected, and enforced at PEPs.

### 15.1. Preventing TOCTOU With Fencing Tokens

A **fencing token** is a monotonically increasing generation/sequence issued by an authority to block stale actors after newer ones. For example, a worker holds lease generation 41; permissions are revoked and generation increments to 42. Storage or write services accept requests only with still-valid generations compared against updated origin state.

Never call a `version` field in a message strong fencing if the receiver **skips comparing it** at write time or can be fooled by stale state. You need a trusted sequence issuer and enforcement at the final resource.

### 15.2. Do Not Try to Solve Everything With Distributed Transactions

Heavy cross-service transactions increase complexity and hurt availability while still failing to control already-sent emails, URLs, or external tasks. Identify **invariants needing synchronous enforcement at decision points**, allowing eventual convergence on auxiliary data where acceptable—e.g., view counts converge asynchronously, whereas funds transfers require matching strong verification at transaction time.

## 16. Safety During Network Partitions: Freshness, Availability, and Fail Secure

In distributed architectures, one region may keep taking requests while disconnected from the authoritative permission store. Serving `ALLOW` indefinitely from cache to maximize availability can keep revoked permissions alive far longer than intended. Denying everything can halt even public features.

Designs must classify **capabilities** rather than setting one blanket rule:

| Operation | When permission source unavailable | Condition to continue |
| --- | --- | --- |
| Reading public content | May use stable cache | Confirmed public, independent of unknown personal permissions |
| Viewing low-sensitivity internal data | Depends on risk appetite | Cache unexpired and policy permits bounded stale reads |
| Reading confidential docs recently revoked | Never rely on unverifiable stale allows | Require fresh checks or temporarily block |
| Bulk exporting personal data | Defer/deny when required checks unavailable | Execute only with sufficient authorization proof at export time |
| Altering roles/ACLs, issuing high-privilege tokens | Deny/defer if updates and order cannot commit | Authoritative source must be reachable and durable |
| Emergency rescue operations | Per approved runbook | Strong auth, narrow scope, time bounds, independent audit |

**Fail secure** upholds mandatory invariants on failure; it does not mean "deny all traffic" on every feature. Yet when it is **impossible to tell** whether elevated permissions still hold, turning `UNKNOWN` into `ALLOW` is an explicit risk decision, never a harmless fallback.

### 16.1. Handle `UNKNOWN` Carefully

Explicitly separate three PDP outcomes:

```text
ALLOW   = Valid allow decision at required freshness.
DENY    = Valid deny decision.
UNKNOWN = Insufficient data, version, availability, or trust.
```

`UNKNOWN` differs diagnostically from `DENY`, yet for sensitive operations **grants no permissions**. UIs can say "Unable to verify permissions right now; operation not performed" instead of concluding the user permanently lacks access. This separation helps operators and users handle errors correctly.

### 16.2. Shrinking Attack Surface in Degraded Mode

When fresh permission checks are unavailable, keep non-sensitive features up while restricting exports, policy edits, signed-URL creation, permission updates, or credential issuance. Enforce degraded-mode caps on servers and workers, not merely hiding UI buttons.

## 17. Measuring Revocation Time and Convergence Lag

A "fast revocation" architecture needs meaningful measurements. Distinguish these intervals:

```text
T_commit      = when permission authority durably records revocation
T_published   = when event is successfully emitted
T_consumed    = when consumer receives and processes
T_applied     = when replica/cache applies revoked version
T_effective   = when critical PEPs stop allowing the revoked operation

Propagation lag = T_applied - T_commit
Effective revocation lag = T_effective - T_commit
```

In practice, `T_effective` needs explicit scope: "all enforcement points in Regions A and B," "no new jobs created," or "no download links accepted." Never claim honest revocation times by measuring only consumer event processing while ignoring API caches, sessions, or signed URLs.

### 17.1. Useful Metrics

| Metric | Question to answer | Common misinterpretation |
| --- | --- | --- |
| Outbox publish lag | How long until permission updates hit the bus? | Does not reflect PEP adoption |
| Consumer lag and replica age | Are any regions/consumers falling behind? | Counting received events does not prove accurate enforcement |
| Version gaps by resource/tenant | Are there dropped or reordered events awaiting reconciliation? | Timestamp-only checks can miss gaps |
| `UNKNOWN` rate at PDP | How many operations couldn't verify permissions? | Low rate might mean errors silently flipped to `ALLOW` |
| Cache hit rate by action type | Which decisions rely on caches? | High hit rates do not prove safety |
| Effective revocation time at PEP | How long to block a revoked subject's requests? | Must test live across all access channels |
| Jobs/links surviving post-revocation | How long do issued capabilities persist? | Depends on revocation definition and enforcement points |
| Stale allows observed in drills | Did out-of-policy access occur during convergence? | Hard to see solely from origin logs |

Never adopt SLOs like "99.9% revoked in 1 second" until proven by architecture. Define acceptable limits per action class, then measure at relevant PEPs. Low averages never preclude tail outliers stuck in one region or idle worker.

### 17.2. Version-Aware Auditing

An audit event for sensitive access decisions might record:

```json
{
  "event_type": "authorization.decision",
  "occurred_at": "2026-12-03T02:13:07Z",
  "service": "document-api",
  "region": "region-b",
  "request_id": "req_381",
  "principal_ref": "principal_pseudonymous_4a",
  "resource_ref": "document_42",
  "action": "document.download",
  "decision": "deny",
  "policy_version": 12,
  "resource_acl_version": 27,
  "decision_source": "authoritative_check",
  "freshness_status": "verified"
}
```

This is a synthetic event, not a universal schema. Logs need verified identities, correlation IDs, and freshness context for investigation, without tokens, document contents, or unnecessary personal data. Audit systems also need protection against tampering/deletion by potentially compromised workloads.

## 18. End-to-End Design Example: Multi-Region Document Sharing

### 18.1. Context

A collaboration platform runs `Region A` and `Region B`. The origin ACL store persists sharing links and pushes events to permission caches in each region. Lookup and file-download APIs run in both regions; PDF export jobs and download URLs run asynchronously. Owners expect that revoking a collaborator's access stops them from downloading confidential files.

Current system:

1. `POST /permissions/revoke` writes `DENY` at origin and returns HTTP 200.
2. An event goes onto a queue to clear caches in both regions.
3. `GET /documents/:id` trusts cached `ALLOW`s up to 5 minutes.
4. API generates 30-minute download URLs honored directly by object storage.
5. Export jobs assume enqueue-time permissions remain sufficient at publish time.

**Weaknesses:** a successful revocation at origin fails to stop APIs using stale caches, live URLs, or queued jobs. Lowering TTL from 5 minutes to 5 seconds shrinks one window yet leaves 30-minute links active.

### 18.2. Safety Requirements

- Sensitive metadata and content reads must check permissions with matching freshness.
- Revocations increment origin versions; old grant events cannot overwrite revokes.
- Refuse issuing new download URLs once the subject loses rights.
- For fast-revocation documents, avoid long-lived direct URLs unless storage can block at download time.
- Workers recheck permissions before generating files and before publishing/granting downloads; jobs cancel or halt safely when rights expire.
- Accept ACL events only from trusted services with outbox, deduplication, and gap reconciliation.
- Audits provide evidence showing which permission version each enforcement point applied.

### 18.3. Redesigned Revocation Flow

```mermaid
sequenceDiagram
    participant O as Owner
    participant A as AuthZ Authority
    participant E as Outbox and Bus
    participant P as API/PEP
    participant W as Export Worker
    participant S as Storage Download Gate
    O->>A: Revoke principal B on document X
    A->>A: Commit ACL v28 and outbox
    A-->>O: Committed v28
    A->>E: permission.revoked v28
    E->>P: Invalidate cache / update version
    E->>W: Invalidate pending capability
    P->>A: Fresh check for sensitive download
    A-->>P: DENY v28
    P-->>O: Revocation status per verified commitment
    W->>A: Recheck before publish
    A-->>W: DENY v28
    W->>W: Discard unpublished output
    S->>A: Fresh download check if policy requires
```

This diagram shows intended checkpoints. Not every component receives events simultaneously, and owner feedback must reflect real guarantees. If the download gate cannot run online checks, design narrow capabilities, matching TTLs, and clearly disclose revocation limits for already-issued URLs.

### 18.4. Partitioning Actions by Consistency Requirements

| Action | Recommended decision path | When consistency data insufficient |
| --- | --- | --- |
| Display view counters | Eventual read model | Show delayed counts with note if needed |
| List confidential document titles | Read model with sufficiently fresh permission checks before revealing metadata | Hide unverified results |
| Read confidential document content | PEP checks ACL via committed-freshness source/mechanism | Deny/defer |
| Generate download URL | Check fresh permissions and scope URL tightly | Do not create link |
| Execute background export | Check at enqueue and pre-publish, with job cancellation | Do not publish output |
| Revoke/transfer ownership | Ordered commit at authoritative source | Never claim done if commit fails |
| Search low-sensitivity data | Cache/read model per approved TTL | May serve safely classified data |

### 18.5. Acceptance Criteria

Do not just verify "the event appeared in the queue." Test using an actually revoked account across **every path**: content reads, search/metadata, issued URLs, tokens, export jobs, and services across both regions. Results must match documented revocation contracts. If one path is allowed slower convergence, document the bound, alerting, and risk acceptance.

## 19. Common Design Mistakes

| Mistake | Why it is dangerous | Architectural fix |
| --- | --- | --- |
| `JWT signature valid` treated as sufficient | Token roles may have been revoked | Live permission checks for sensitive actions; token revocation strategies |
| Cache returns `ALLOW` on policy timeout | Turns network loss into access grant | `UNKNOWN` state and fail secure per action type |
| Cache key omits actor/tenant/action | Reuses someone else's decision | Full key scoping and policy version |
| Late `grant` event revives revoked rights | Consumer overwrites by arrival order | Authoritative versions, idempotency, event gap handling |
| Checking only at gateway | Workers/internal endpoints bypass | PEPs at all enforcement points |
| Using search index as authority | Lagging index lists revoked resources | Recheck permissions before returning sensitive data |
| Checking permissions only at job enqueue | Job executes after rights changed | Recheck before effects; cancel/lease/fencing |
| Revoking ACL without considering signed URLs | Old links still download files | Short TTLs, gated downloads, capability revocation |
| Publishing events outside DB commit | Crashes lose change notifications | Transactional outbox, retries, reconciliation |
| Reporting revocation "complete" at commit | Users assume all PEPs already block | Clarify effective milestones and guarantee scope |
| Measuring only average event lag | Misses stuck replicas/workers | Track tail latency and verify at PEPs |
| Using host timestamps as absolute versions | Clock skew reorders writes | Ordered versions/sequences from authority |

## 20. Practice Exercise

### Scenario

A SaaS has three services: `identity`, `documents`, and `export-worker`. Permissions live in `identity`; changes emit via an event bus to a Redis cache in `documents`. User tokens live 60 minutes; permission caches live 10 minutes. Export jobs pass API checks and run 5–20 minutes later. Object storage issues 1-hour signed URLs. When an admin locks a suspected compromised account, `identity` immediately reports "Locked" on DB write while other services receive events best-effort.

**Requirements:**

1. Draw trust boundaries and identify **at least six** places stale permissions can still be used after locking the account.
2. Distinguish `command accepted`, `source committed`, `replica applied`, and `effective at PEP`; rewrite UI copy to avoid false promises.
3. Propose strategies for document reads, sensitive exports, ownership changes, and aggregate stats; explain which need fresh checks.
4. Describe how versions/epochs, outbox, and idempotent consumers stop old grant events from overwriting revocations.
5. Propose policies for live tokens, queued/running jobs, and issued signed URLs; highlight irreversible limits.
6. Design `documents` and worker behavior when disconnected from the PDP for 30 minutes without defaulting to `ALLOW`.
7. Write **at least eight negative tests**, covering reordered events, dropped events, stale caches, network partitions, replayed jobs, tenant-missing cache keys, live URLs, and mid-transaction permission changes.
8. Define metrics, audit fields, and acceptance criteria proving account locks take effect across critical enforcement points.

### Reference Hints

Stale windows can live in self-contained tokens, Redis caches, read replicas, search indexes, job queues/workers, signed URLs, CDNs, and in-flight requests. Sensitive paths need fresh checks at use time or strong leases/versions; low-sensitivity paths can use approved cache TTLs. Outboxes committing alongside origin updates stop write/publish message loss, yet consumers still handle retries, duplicates, gaps, and reordering. Token and URL revocation need separate mechanisms; without live revocation, issued lifetimes remain residual exposure. Crucially, measure enforcement at PEPs rather than confirming only DB or queue updates.

## 21. Design Review Checklist

- [ ] Identified sources of truth for accounts, roles, ACLs, resource ownership, and policies.
- [ ] Every sensitive action has a PEP at execution time; never rely solely on UIs or gateways.
- [ ] Classified impacts of stale `ALLOW` and stale `DENY` per operation type.
- [ ] Documented consistency levels, freshness bounds, and when access decisions take effect.
- [ ] Permission caches have full scoping, proper TTLs, invalidation, and explicit stale behavior.
- [ ] Never turn PDP `UNKNOWN` errors into `ALLOW` for protected operations.
- [ ] Revoked permissions carry versions/epochs or equivalents enforced at consumption points.
- [ ] ACL events have authenticated origins, versions, schemas, idempotency, and gap handling.
- [ ] Origin permission writes and outboxes prevent message loss across commit/publish boundaries.
- [ ] Replicas/read models have reconciliation and lag threshold alerts.
- [ ] Workers/jobs check permissions at right moments with expirations, idempotency, and cancellation.
- [ ] Tokens, sessions, leases, signed URLs, and storage/CDN caches have dedicated revocation policies.
- [ ] Multi-step writes guard against TOCTOU via proper transactions/versions/fencing.
- [ ] During network partitions, the system degrades by risk while maintaining least privilege.
- [ ] Audits log actor, resource, action, decision, policy/version, decision source, and correlation ID.
- [ ] Tested delayed, duplicate, dropped, reordered events, expired caches, old tokens, and active jobs.
- [ ] Metrics verify effective revocation at PEPs, not just event consumption.
- [ ] UI messages and runbooks accurately describe commit, propagation, and unrevocable limits.

## 22. Key Takeaways

**Eventual consistency does not inherently make a system insecure; risk arises when access decisions require fresh state yet trust stale data.** Secure distributed architectures identify sources of truth and enforcement points, classify operations by stale-allow consequences, design versions/epochs with distribution and reconciliation, and check permissions at the right time before sensitive effects. Caches, tokens, jobs, and signed URLs have independent lifecycles and need dedicated revocation bounds. When permissions cannot be verified, systems preserve secure defaults and report accurate status; when announcing revocation, you must know which PEPs enforce that guarantee and how it is verified.
