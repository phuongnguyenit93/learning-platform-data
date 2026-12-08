# Permission cache invalidation: invalidating permission caches properly

## 1. Permission revoked yet the action is still allowed

An has permission to approve disbursement requests in the accounting department. One application instance cached `canApprove(An, P-100) = true`. An administrator revokes An's permission, the database update succeeds, yet the instance still uses the stale result to approve the case.

Revocation completed in the data source, yet did not take effect on the execution path. If the system promises to block approval after revocation, this is a business logic protection failure.

**Permission cache invalidation** is the practice of preventing permission data or authorization decisions that are no longer valid from continuing to be used once the underlying factors have changed or expired.

The problem is not merely deleting a key. You must answer:

- What data is being cached, and what does it depend on?
- What causes it to become invalid?
- How do all instances, cache layers, and workers learn of changes?
- Can a slow reader write stale data back after deletion?
- When the permission source or invalidation channel fails, how are sensitive actions handled?
- Does the revocation commitment take effect at authorization check time, business commit time, or external effect execution time?

In the business logic security module, the goal is to uphold invariants such as no out-of-scope approvals, no self-approval, no use of expired delegations, and never executing a command solely because a cache entry still says allowed.

## 2. Identifying exactly what is being cached

Different permission-related caches have different semantics and invalidation conditions.

| Data type | Example | What to watch out for |
|---|---|---|
| Policy or compiled representation | Approval rules by role and limit | Changing policy or evaluation code can make old outputs wrong |
| Permission attributes | Membership, effective roles, department scope | Must consider both direct changes and inheritance via groups/roles |
| Object relationships | Owner, creator, assignee | Can change even while user roles stay unchanged |
| Specific decision | User A may approve case B | Depends on subject, action, object, and context together |
| Credentials or claims | Roles embedded in a previously issued token | Clearing application cache does not alter or revoke the token |
| Permission-filtered responses | List of viewable cases, API results | Can leak data if reused across contexts or past expiration |

Do not lump everything together as "permission cache" and apply one blanket deletion mechanism without scoping.

### 2.1. Caching base data vs. caching final conclusions

Caching role sets can reduce graph-building cost while still letting policies check the current object. Caching `canApprove = true` skips more steps and therefore usually binds more dependencies.

For instance, an approval outcome may depend on amount, creator, approval round, and limit. If keyed only by user and role, changing the amount or basis could allow an old permit to be used for an action that should be denied.

One option is caching only well-scoped policy/attribute data while always evaluating state machines and business invariants on the current snapshot. That narrows invalidation scope, though cached permission data still must be protected against stale use.

## 3. Enumerating dependencies and invalidation events

### 3.1. Permission decisions usually have many inputs

```text
decision = f(
    subject, tenant, membership,
    roles and inheritance edges,
    policy, assignments, delegations,
    object and business state,
    authentication context, time
)
```

A cache entry is valid only as long as meaningful inputs still match the basis used.

| Change | Potentially affected results |
|---|---|
| Membership revoked or tenant locked | Every action relying on that membership/tenant |
| Role permissions modified | Users holding the role directly or indirectly |
| User removed from group | Permissions received via the group, including inherited branches |
| Limit reduced or assigned unit changed | Decisions on affected objects |
| Delegation revoked or expired | Decisions relying on that delegation basis |
| Owner, maker, or assignee changed | Decisions based on object relationships |
| Amount, payee, basis, or approval round edited | Action permissions and guards depending on business data |
| Two accounts linked to the same person | Self-approval ban and independent-reviewer decisions |
| Policy or evaluator modified | Decisions computed under prior semantics |
| Step-up authentication evidence expired | Actions requiring that authentication level |

Even a change that looks like "granting more permission" can trigger a separation-of-duties conflict or activate another restrictive rule. Classifying changes simply as increases vs. decreases is insufficient under conditional policies.

### 3.2. Choosing version scope

Versioning can be applied at several granularities:

- A shared `tenantAuthzEpoch`, incremented when relevant authorization data in the tenant changes.
- Versions per user, membership, or identity.
- Versions for role graph, policy, assignments, or delegations.
- `resourceVersion` or `basisRevision` for business data.

A coarse epoch is easy to reason about yet invalidates many entries and can create contention hotspots. Fine-grained versions shrink blast radius yet make it harder to guarantee no dependency is missed.

If using a vector of versions, every required component must participate in the key or validity check. Having a policy version while omitting a membership version fails to address membership revocation.

## 4. Defining consistency commitments before picking a TTL

"Delete cache immediately on permission change" does not adequately describe the behavior users and the business need.

| Commitment level | Illustrative meaning | Design requirements |
|---|---|---|
| Eventual convergence | Nodes eventually discard stale data | Accepts a window of stale permission use; requires reliable convergence |
| Bounded staleness | Stale permissions usable only within a defined bound under explicit assumptions | Must prevent stale refills and account for all cache tiers, clocks, and attribute sources |
| Fresh source check for sensitive actions | Never use permit cache without confirming required versions | Requires an authoritative check on the execution path |
| Synchronized with revocation commit | No new business commit based on old permissions after revocation commits, within committed scope | Requires a synchronization protocol between revocation and business paths |

Not every action requires the strongest level. Viewing an overview page and issuing a disbursement command may have different requirements. Classification must be intentional rather than letting a library's default TTL dictate protection strength.

### 4.1. Separating timeline milestones

A commitment must distinguish:

```text
T1: permission update begins
T2: permission change commits at source
T3: invalidation event is published
T4: each node processes the event
T5: business request commits
T6: external side effect is dispatched/executed
```

Reaching T4 on one node does not prove all nodes have reached T4. Blocking unauthorized commits at T5 also does not automatically specify what to do with an operation accepted earlier that executes at T6.

### 4.2. Never promise immediate revocation via asynchronous events alone

If a network partition prevents events from arriving and nodes continue using caches, the system lacks a global immediate revocation guarantee. Stronger guarantees require synchronous source checks, failing closed when authorization cannot be established, or corresponding coordination.

You cannot both let every node keep using stale permissions indefinitely during partitions and claim every revocation takes effect immediately on those nodes.

## 5. Designing cache keys and entry usage conditions

A key for a specific decision may need components such as:

```text
cacheNamespace
+ tenantId
+ principalId or model-appropriate identity
+ meaningful delegation/authentication context
+ action
+ resourceId
+ resourceVersion
+ authzEpoch
+ evaluatorVersion
```

This is a checklist to consider, not a requirement to cram every field into every cache type. A cache holding only compiled policies uses a different key than a cache holding per-case decisions.

### 5.1. Do not treat client-supplied versions as current truth

A token or header may carry `authzVersion = 10` while the source is already at version 11. If the application blindly uses version 10 to look up the cache and hits a stale permit, putting the version in the key will not stop stale permission use.

**Versioned keys are effective only when the execution path obtains the currently valid version from a trusted source with appropriate consistency.**

If the current version itself is cached, define the refresh mechanism and staleness bound of that version cache too. Do not push the problem down one layer and consider it solved.

### 5.2. Entries should record basis and re-check deadlines

An entry can store:

```text
decision
policy/evaluator version
dependency versions or snapshot reference
evaluatedAt
validUntil
controlled internal reason for diagnostics
```

`validUntil` must not exceed relevant time boundaries, such as delegation or step-up authentication expiration. If policy cannot provide a safe reuse window for that context, do not cache the final decision.

Do not put current millisecond timestamps into the key and treat that as a fix; that essentially disables caching. Model time conditions and meaningful re-validation deadlines instead.

## 6. Event-driven invalidation and source transactions

### 6.1. Persist changes and publish intent together

A common sequence:

1. Within the transaction, update permissions and increment the relevant epoch.
2. Write the change event to an outbox table in the same transaction.
3. Commit.
4. Relay publishes the event; consumers update their minimum known version and evict related entries.

Example event structure:

```json
{
  "eventId": "evt-920",
  "tenantId": "T1",
  "newAuthzEpoch": 42,
  "changeType": "ROLE_MEMBERSHIP_REVOKED",
  "scope": "TENANT"
}
```

There is no need to embed full permission payloads or personal data into the event if its purpose is solely change notification.

### 6.2. Why not delete cache only before commit?

If you delete cache before the permission transaction commits, a concurrent reader can read old permissions and repopulate the cache. If the transaction rolls back, the system also emits invalidations that correspond to no real change.

Publishing after commit avoids announcing unconfirmed changes, yet if updating the source and publishing a message are two separate actions, the process can crash in between. An outbox or equivalent mechanism prevents losing post-commit publication intent.

An outbox does not eliminate the T2–T4 window. It improves event-publishing reliability without by itself providing synchronous revocation.

### 6.3. Duplicate, out-of-order, and disconnected events

Consumers must handle events idempotently and never regress known epochs. Receiving epoch 42 followed by 41 must never revert the system to version 41.

You can maintain a minimum known watermark per scope and apply `max` for monotonically increasing versions. Late events must never reinstall a stale permit.

Consumers need a catch-up mechanism after restarts or disconnects, along with source reconciliation when needed. Properly designed TTLs serve as an extra bounding layer, not proof that an event was definitely processed.

Cache publishing and update channels must also have appropriate write permissions. An unauthorized party injecting fake epochs or snapshots can cause denial of service—or worse, corrupt authorization bases if cached data is trusted directly.

## 7. Race condition: stale data returning after deletion

### 7.1. Stale refill

A classic schedule:

```text
Reader R: cache miss, starts reading permissions at epoch 10.
Admin:    revokes permission, source commits epoch 11.
Consumer: deletes cache key upon epoch 11 event.
Reader R: finishes reading old snapshot, writes epoch 10 PERMIT into cleared key.
Request:  hits that key and is allowed based on stale data.
```

Deletion ran properly, yet the cache became poisoned again. Deleting twice narrows some schedules without proving all stalled readers are eliminated.

### 7.2. Mechanisms to control stale refills

| Mechanism | What it solves | Known limitations |
|---|---|---|
| Epoch in key | Old snapshots cannot overwrite entries of newer epochs | Readers must know the currently valid epoch |
| Minimum known epoch watermark | Once aware of a newer epoch, node rejects older fills | A lag window remains before learning of the change |
| Conditional write under shared synchronization | Prevents checking watermark then still writing stale data due to local race | Requires truly atomic check-and-put within that scope |
| Check authoritative source | Does not rely on whether an event has reached the node | Adds cost and requires defining consistency boundaries |

An application-level version comparison followed by `put` can still be interleaved. If using a local watermark to block refills, receiving a newer epoch and publishing a load result must follow the same synchronization protocol or equivalent conditional operation.

### 7.3. Do not resurrect expired entries from stale intermediate layers

L1 expires, reads L2 still holding an old snapshot, and assigns a fresh TTL—extending stale permissions. If each tier resets TTL from fetch time without preserving original validity deadlines, total staleness can far exceed the advertised TTL.

Preserve authoritative deadlines or freshness metadata, and never let downstream layers extend expiration beyond what upstream sources guaranteed. Also consider loaders reading from lagging replicas rather than the primary source.

## 8. Example epoch model for sensitive commands

This section illustrates a simple model prioritizing ease of reasoning: each tenant has one epoch row; relevant permission changes and sensitive commands share a locking protocol on that row.

This carries a cost: an exclusive shared lock can serialize sensitive commands within a tenant. It is not the default optimal design for every workload.

### 8.1. Protocol contract

In a permission-revocation transaction:

```text
lock tenant authorization epoch
→ update permissions
→ increment epoch
→ write outbox
→ commit
```

In a sensitive business transaction:

```text
lock tenant authorization epoch under the same convention
→ read current epoch
→ lock/load business snapshot
→ look up cache by that epoch and snapshot
→ evaluate on miss, check guards
→ update and commit while retaining required protection
```

All paths must follow a consistent lock order. The model assumes protected permission data participates in the protocol within the same transaction boundary; it does not automatically cover external identity stores.

### 8.2. Java illustration for decision lookup

The types and dependencies below are illustrative application contracts. `EpochGuard` represents a protection mechanism **actively held within the transaction**, not an epoch number read and released beforehand.

```java
record PermissionKey(
        String namespace,
        UUID tenantId,
        UUID principalId,
        String verifiedContextFingerprint,
        String action,
        UUID resourceId,
        long resourceVersion,
        long authzEpoch,
        String evaluatorVersion) {}

record CachedDecision(
        Decision decision,
        Instant validUntil) {}

Decision decisionForProtectedCommand(
        Actor actor,
        String action,
        RequestSnapshot resource,
        EpochGuard guard) {

    guard.requireActiveFor(actor.tenantId());
    Instant now = clock.instant();

    PermissionKey key = new PermissionKey(
            cacheNamespace,
            actor.tenantId(),
            actor.principalId(),
            contexts.verifiedFingerprint(actor),
            action,
            resource.id(),
            resource.version(),
            guard.currentEpoch(),
            evaluatorVersion);

    CachedDecision cached = cache.get(key);
    if (cached != null && now.isBefore(cached.validUntil())) {
        return cached.decision();
    }

    AuthoritySnapshot source = authorities.loadConsistentWith(guard, actor);
    Evaluation evaluation = policy.evaluate(actor, action, resource, source, now);

    Instant validUntil = deadlines.earliest(
            now.plus(cacheTtl),
            evaluation.nextRequiredCheckAt(),
            source.freshnessDeadline());

    if (validUntil.isAfter(now) && evaluation.cacheable()) {
        cache.put(key, new CachedDecision(evaluation.decision(), validUntil));
    }
    return evaluation.decision();
}
```

Conditions for this example to be meaningful:

- `resource` is loaded and protected inside the transaction holding the guard; any edit to decision-relevant data must increment its version or use an equivalent mechanism.
- Context fingerprint is built from verified data, including factors such as delegation or step-up authentication if they affect the decision.
- Authority sources and all changes covered by the epoch follow the same protocol. Never use stale roles from a token instead of this source without an appropriate validity design.
- Deadlines must not extend time-bounded delegations, evidence, or attributes.
- Indeterminate results must never be cached as `PERMIT`.
- After this function, the service must still block if not permitted, check business guards, and perform conditional updates; a cache hit does not execute business logic.
- The guard is held until commit per contract; never return a permit outside the transaction and reuse it freely in a later request.

Here, the epoch source is still accessed for every sensitive command. Caching saves loading and evaluating the permission graph, rather than eliminating every authoritative read.

### 8.3. Why does this model bind to revocation?

If the business command acquires the guard first, the revocation transaction must wait per protocol; it cannot commit revocation first and let the old command commit afterward under that same guarantee. If revocation commits first, the business command reads the new epoch and will not use keys from the old epoch.

This argument holds only when every relevant mutation path obeys the protocol. A job editing roles directly or an external permission store outside the protocol breaks the assumption.

Additionally, this guarantee applies to local business commits. Network side effects dispatched after commit require their own delegation/execution semantics and must not be conflated with a database lock's promise.

## 9. TTL, time, and fallback on failure

### 9.1. TTL is a reuse bound, not a policy-aware mechanism

Short TTLs shrink some staleness windows yet cannot detect revoked memberships on their own. If a loader keeps fetching lagged data and assigning fresh TTLs, looking only at the current entry's TTL does not prove a bound since the source changed.

To claim a maximum staleness bound, examine snapshot confirmation time, read source, refills, all cache tiers, clocks, and dependency failure behavior.

No single TTL fits every action. Decisions for irreversible actions generally require stronger guarantees than low-sensitivity screens.

### 9.2. Time conditions must invalidate entries

A delegation can expire without any transaction bumping an epoch at that exact instant. Therefore, versions do not replace deadline checks.

Bound entries by the earliest re-check time known to policy, such as delegation expiration, step-up auth expiration, or business windows. Never allow access to turn into a sliding TTL that extends indefinitely simply because requests keep arriving.

For local TTLs, an appropriate monotonic clock avoids clock-jump artifacts; for cross-system shared deadlines, state clock and skew assumptions clearly. Client-declared timestamps are never a source for extending permission validity.

### 9.3. Stale-while-revalidate and stale-if-error

Serving stale content while refreshing may suit certain content, yet must not be applied by default to expired permits. Likewise, source errors are not a reason to serve stale permissions indefinitely.

If an operation class allows using snapshots within a defined freshness window, snapshots still within that window may be handled per chosen policy. Once sufficient basis no longer exists, sensitive actions must halt or enter a separately authorized workflow.

### 9.4. Negative caches also need invalidation

Stale deny caches can block someone who was just granted permission or just completed a mandatory prerequisite. This is a functional bug and can severely impact operations.

Do not publish events only for revocations while ignoring permission grants. Invalidate appropriately in both directions, and never assume every "grant" change cannot invalidate another permit under conditional policies.

## 10. Multi-tier caches, multiple instances, and network partitions

### 10.1. Deleting L2 does not delete L1

An instance may hold an in-memory cache while instances share a central cache. Deleting a central entry does not remove local copies.

```mermaid
flowchart TD
    A[Authoritative permission store] --> B[Change transaction and outbox]
    B --> C[Invalidation events]
    C --> D[Instance A local cache]
    C --> E[Instance B local cache]
    C --> F[Shared cache]
    D --> G[Protected command authorization]
    E --> G
    A --> H[Current epoch or freshness check]
    H --> G
```

Every tier must understand namespace, version, and validity bounds; having one tier behave properly does not make the entire read path safe.

### 10.2. Nodes missing events or restarting

A returning node must know whether it missed changes. It can catch up from a durable consumer offset, read the source epoch before serving sensitive actions, or discard local cache and warm up properly.

Never restore an old persisted cache snapshot and assume it is still valid. An empty cache also never means everyone is allowed; it is simply a miss to handle per policy.

### 10.3. Multi-region and lagging replicas

A region reading a lagging replica can refill permissions already revoked on the primary. Keys containing a version read from that same replica can still be stale.

Decide which actions must read a sufficiently fresh source/checkpoint, which tolerate bounded lag, and what to do when disconnected. Cross-region async events do not create immediate guarantees by themselves.

### 10.4. Stampedes and request coalescing

Tenant-wide invalidations can cause many concurrent misses. Loaders can be coalesced by complete key, rate-limited, and selectively warmed.

Never coalesce loaders by action or resource alone and return shared results across tenants or subjects. Nor should expired permits be served for stampede protection unless policy explicitly permits it.

Performance optimizations must preserve decision scope and freshness. The system may slow down or return service errors when authorization cannot be established; never open permissions due to load pressure.

## 11. Tokens, workers, new deployments, and data restores

### 11.1. Tokens containing permission claims are another copy

Clearing a permission cache does not edit roles recorded in previously issued tokens. Decide whether execution paths trust those claims until expiration or check current status/versions.

An unexpired token does not prove membership, session, or delegation has not been revoked. Conversely, an expired session and an expired permission cache entry are distinct conditions handled at the right layers.

If tokens carry versions, you still must obtain the current version from a trustworthy source. Comparing two equally stale copies provides no real revocation check.

### 11.2. Workers have their own caches and authorization timing

A job accepted while a user held permission yet running after revocation needs explicit semantics: must permission still hold at execution time, or did admission create a bounded delegation?

Workers must never treat stale permit caches as indefinite licenses. If re-checking is required, use the same freshness mechanism. If executing under delegation, validate that delegation's exact scope, basis, and deadline.

Invalidation also does not cancel already-dispatched external operations. When outcomes are uncertain, the authorized service must reconcile; never assume an operation never happened and recreate it.

### 11.3. Changing evaluation code or cache schemas

Even when policy is unchanged, evaluator code changes can alter decision meanings. Use evaluator/schema versions or namespaces so entries are never reused under old interpretations.

During rolling deployments, older instances may still run code unable to enforce a new policy. Bumping an epoch does not fix old code. Use compatibility rules, rollout controls, or block sensitive flows on instances lacking enforcement capability.

### 11.4. Restores and epoch reuse

If a database is restored to an earlier state while caches still hold data from another timeline, comparing epoch numbers alone may no longer suffice. Do not reuse the same namespace/version across states that no longer share the same lineage.

Recovery procedures must address caches and data generations: flush or ignore untrusted entries, switch namespaces when needed, and re-verify source versions. Never reset a counter and assume entries with matching numbers correspond to the same policy.

## 12. Testing invalidation via invariants

### 12.1. Scenarios to cover

| Scenario | Expectation |
|---|---|
| Revoke role after permit is cached | Stale permit is no longer used beyond freshness commitment |
| Grant permission after deny is cached | New permission takes effect per commitment; not blocked indefinitely |
| Role inherited via group/role graph changes | Invalidation covers indirect recipients |
| Limit reduced or responsible unit changed | Decisions on affected objects re-evaluate accurately |
| Owner, maker, amount, or basis changed | Stale business key/snapshot not used for new content |
| Delegation expires without epoch change | Deadline blocks entry reuse |
| Two accounts linked to same person | Self-approval/quorum rules use accurate identity |
| Duplicate or out-of-order events | Never regress epoch or resurrect stale decisions |
| Node misses events and reconnects | Catches up or checks source before using stale permissions against commitment |
| Slow reader finishes after invalidation | Does not publish/use stale refill as current permission |
| L1 reads stale L2 after expiration | Does not extend stale lifetime uncontrolled |
| Reading from lagging replica | Does not claim freshness exceeding read source capability |
| Permission source or cache unreachable | Never falls back to out-of-policy permit |
| Key matches resource but differs in tenant/subject/context | Never returns cross-scope decision |
| New evaluator deployed or source restored | Never reuses entries with incompatible semantics/lineage |

### 12.2. Controlled race testing

Use synchronization points to pause a reader after it reads epoch 10 but before populating the cache. Let revocation commit epoch 11 and the consumer process invalidation, then release the reader.

Verify subsequent requests do not use the epoch 10 permit against design. Merely calling "delete key then read again" on one thread will not reproduce stale refills.

For the guard model in Section 8, use two separate transactions to prove commit ordering meets the commitment: the revocation path cannot commit first and then allow a command holding stale permissions to commit afterward within the protected scope.

### 12.3. Assert effects, not just cache state

An empty cache does not prove an in-flight request did not already hold a stale permit in a local variable. Assertions should cover case state, computed decisions, and side-effect-producing operations/events.

Conversely, an old entry lingering under an old epoch key is not necessarily a vulnerability if no valid path can select it anymore. Test entry reachability alongside proper memory cleanup.

### 12.4. Do not rely on arbitrary sleeps

Use test clocks to test deadlines and TTLs at exact boundaries. Use barriers/latches or appropriate hooks for races. Bound wait timeouts so tests never hang indefinitely.

Assumptions about locks, transactions, and constraints need integration tests against the deployed database engine where meaningful. Mocks returning new epochs do not prove real revocation and commit protocols.

## 13. Observability and operating permission caches

A high hit rate does not prove a permission cache is correct. Also observe:

- Propagation latency from change commit to consumers, within measurable bounds.
- Source epoch vs. node-known watermarks, plus unknown intervals during disconnects.
- Entries or refills rejected due to stale versions.
- Rate of stale denies after grants and permits blocked after live source checks.
- Source load errors, event backlogs, reconnects, and blast radius of broad invalidations.
- Sensitive actions halted because freshness could not be established.

Logs should include tenant, subject, action, resource/basis, cache namespace, epoch, and evaluator version within allowed data scopes. Never log tokens, secrets, or full sensitive attributes solely to debug a cache miss.

### 13.1. Miss reasons should suffice for explanation

Distinguishing missing entry, expired entry, epoch mismatch, different context, and different schema/evaluator helps uncover key bugs or abnormal invalidation storms.

Admin endpoints to inspect or clear caches also need proper authorization and auditing. Never let a public debug endpoint list other people's permission decisions or allow arbitrary permit writes.

### 13.2. Runbooks must preserve invariants

When event backlogs grow or permission sources fail, remediation may involve recovering consumers, refreshing from trusted sources, controlled namespace rotation, or load shedding. Never disable authorization checks to restore hit rates.

If business exception mechanisms are needed, they require separate authority, scope, and audits; cache incidents do not automatically create exceptions.

### 13.3. Optimize only after freshness is established

You can move from tenant epochs to fine-grained dependency versions, shrink invalidation blast radius, or cache policy representations instead of final decisions. Every optimization must preserve reasoning about which changes invalidate it.

Never remove an epoch read just because it lowers cache gains without specifying what guarantee replaces it. That cost may be the very piece protecting sensitive commands' revocation commitments.

## 14. Design self-review

Before allowing any permission result to be reused, ensure you can answer:

1. Does the entry hold source data or a final decision, and which factors does it depend on?
2. How does every change to membership, role inheritance, policy, delegation, identity, and objects invalidate it?
3. Where does the execution path obtain the current version, and how stale can that version source itself be?
4. Do keys isolate tenant, subject, action, resource, and necessary context?
5. How are stale refills, out-of-order events, and missed-invalidation nodes handled?
6. Can original deadlines be extended across L1, L2, replicas, or sliding TTLs?
7. When freshness cannot be established, do sensitive actions halt per policy?
8. Does the commitment apply at check time, business commit, or external side effect?
9. Do tokens, workers, rolling deployments, or restores create a stale permission source outside the current cache mechanism?
10. Do tests verify actual actions and effects rather than merely asserting a key was deleted?

A permission cache is only a conditionally usable copy. True invalidation means preventing an invalid copy from continuing to authorize actions—even in the presence of slow readers, delayed events, multi-tier caches, or concurrent changes.
