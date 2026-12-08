# Entitlement cache freshness: Ensuring entitlement data is sufficiently fresh

## 1. Why is cache freshness a business logic security concern?

In the **Entitlement Rules** chapter, an entitlement is a product benefit enjoyed by a subject: using report export, accessing paid content, holding extra seats, or using a resource type. Benefits may come from subscriptions, contracts, add-on purchases, or time-bounded grant decisions.

Caching reduces latency and read load. However, a syntactically valid cache entry may no longer be accurate in business terms: a plan was canceled, a feature was revoked, a member left the tenant, or the entitlement period ended.

This lesson falls under **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**: protecting business invariants, state machines, object-level permissions, transactions, and idempotency against abusive sequences. For entitlement caches, the security question is:

> At the moment this operation executes, what evidence does the system have permitting use of the cached entitlement?

For example, a user warms the export entitlement cache, then has the entitlement revoked, yet keeps calling the API across nodes still holding stale entries. If the API allows every cache hit without checking freshness, revocation in the DB is no longer enough to protect actual behavior.

OWASP recommends denying by default and checking permissions on every request. Checking via cache must still satisfy authorization and freshness policies, rather than merely proving once that the user used to have access. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 2. Identifying exactly what is being cached

Not all data containing the word "permission" or "entitlement" shares the same scope:

| Data | Example | What that cache does not prove |
| --- | --- | --- |
| Entitlement snapshot | Tenant has export feature, 20-seat limit | That the user may export a specific object |
| Membership/role | User is admin of tenant A | That plan A still retains paid benefits |
| Object-level permission | User may view report R | That the export feature entitlement still holds |
| Final decision | Allow U to export R in context C | That conditions will remain true on the next request |
| Remaining quota | 3 export runs left | That two parallel requests cannot consume the same run |
| Signed token | Contains claim `export=true` | That the claim is not stale or revoked |

This lesson caches **entitlement snapshots scoped by tenant, subject, and target application**. Object permissions, session conditions, and dynamic quota amounts continue to be checked at the appropriate layers.

If caching final decisions, keys and version metadata must cover all decision inputs: subject, tenant, action, resource, policy, and influencing context attributes. Omitting one input can cause one person's or resource's result to be served for another target.

Even the freshest entitlement does not permit violating business invariants. Having the invite-member feature does not mean creating a 21st seat when the contract purchased only 20 seats. Quota contention must be controlled atomically at the point of write.

## 3. A typical entitlement revocation incident

Suppose tenant `T1` has user `U1` and data export rights:

| Timestamp | Event |
| --- | --- |
| 10:00:00 | Node A caches snapshot revision 42, including export right |
| 10:00:02 | Admin revokes right; DB commits revision 43 |
| 10:00:03 | Invalidation event has not reached node A yet |
| 10:00:04 | U1 calls export via A; cached revision 42 still exists |
| 10:00:05 | Invalidation arrives at A |

If export is an operation requiring current entitlements at job acceptance, the 10:00:04 request must not rely solely on revision 42.

Shortening TTLs bounds part of the drift window but does not create instant revocation guarantees. Even a one-second TTL leaves a one-second window without a source check mechanism. Conversely, an event arriving very fast most of the time does not prove an upper bound when the network fails.

Separate three concepts:

- **Storage TTL:** how long the cache retains an entry before eviction.
- **Accepted staleness bound:** the maximum age of stale data a decision may use.
- **Actual revocation latency:** from when a change takes effect until execution paths stop honoring old rights.

A cache layer's TTL is merely one component of the other two quantities.

## 4. Freshness contracts

### 4.1. Choosing requirements per operation

The figures below are illustrative design assumptions, not universal standards for every product:

| Operation type | Sample contract | Processing path |
| --- | --- | --- |
| Display plan/feature badges in UI | May lag up to 30 seconds | Cache with bounded source age |
| Read a low-sensitivity feature approved by product | May use snapshot up to 5 seconds old | Check deadline and scope on every use |
| Export sensitive data, modify rights, accept paid/costly commands | Rights must be accurate at business arbitration point | Check authoritative source in the transaction or equivalent protocol |
| Denial result | May cache briefly, e.g., 2 seconds | Do not let negative caches block new rights beyond SLA |

UI caches are not authorization evidence for APIs. A request sent from a button still visible in the UI must still pass server-side checks.

For operations using bounded stale data, the product must explicitly accept the post-revocation lag window. Never label a design "real-time" if it relies solely on events and TTLs.

### 4.2. Data age measured from the source

An entry should store:

~~~text
tenant_id, subject_id, audience
revision, schema_version, policy_model_version
source_verified_at
fresh_until
next_transition_at
entitlements
~~~

`source_verified_at` is the timestamp when the snapshot was verified at the authoritative source under the chosen protocol. It is not the time the entry was copied from Redis into RAM.

Let B be the maximum staleness and ε be a safety margin for controlled clock skew:

~~~text
fresh_until = min(
    source_verified_at + B - ε,
    next_transition_at
)
~~~

The usage condition is `decision_at < fresh_until`; at the exact deadline, re-verification is required. This requires `B > ε` and proper time synchronization rules. Without provable skew bounds, a hard time limit cannot be claimed purely from clock comparisons.

Even a primary read needs a snapshot contract: the verification timestamp must correspond to the consistent data read. Do not read from an old transaction snapshot and stamp it "just verified" with current time.

Reading from a lagging replica and setting `source_verified_at = now` hides the data's true age. Replicas may satisfy freshness commitments only with proof they have caught up to the needed marker/revision; average lag metrics do not prove that.

### 4.3. Do not reset data age when copying between layers

Suppose L2 holds an entry verified 25 seconds ago under a 30-second contract. When L1 fetches that entry, L1 has at most 5 seconds left minus the safety margin; it must not grant a fresh 30 seconds.

The following operations must not extend entitlement validity:

- Cache hits.
- Copying L2 to L1.
- Refreshing tokens from old claims directly.
- Request retries.
- Re-writing an old snapshot under a new key.
- Replaying old events or restoring cache from backups.

An entry may be retained past `fresh_until` to aid observability or coordinate refreshes, yet it is no longer eligible to authorize rights under the old contract.

### 4.4. Time itself changes entitlements even if revision stays unchanged

A grant effective at 12:00 or expiring at 18:00 can alter decisions without a new DB write at that timestamp.

`next_transition_at` must consider the nearest business milestone that could alter outcomes: grant start/end, trial end, scheduled pause/resume, or contract expiration. Once that milestone arrives, recompute rather than pushing the deadline forward.

Do not let TTLs outlive grant expiration. Do not wait for a job to emit an "expired" event before stopping access.

## 5. Cache scope and versions

### 5.1. Keys must isolate subjects properly

A snapshot key may take the form:

~~~text
entitlement:{tenant_id}:{subject_id}:{audience}:{schema_version}:{policy_model_version}
~~~

Components must be canonically encoded to avoid collisions from arbitrary string concatenation. Tenant and subject come from the authenticated session/context, never by trusting an arbitrary header as proof of access.

If a snapshot truly depends only on a shared account and not on individual users, account-benefit data can be separated from membership data. Every request must still verify the current user belongs to that account.

Never store `allow=true` under a key containing only `user_id` if the result also depends on tenant, app, resource, or action.

### 5.2. A revision is meaningful only when it covers all inputs

A simple example uses a monotonically increasing `entitlement_revision` per `(tenant, subject, audience)` aggregate. Any change potentially affecting the snapshot must increment that revision in the same source transaction.

If rights also depend on tenant-wide policies, membership, or catalog plans outside that aggregate, track corresponding dependency versions, such as:

~~~text
subject_entitlement_revision
tenant_policy_revision
membership_revision
policy_model_version
~~~

Do not sum revisions into a single number and compare greater/less. Compare each dimension per the defined protocol. A grant event does not prove membership remains active.

In this lesson's transaction examples, the source is assumed to fold all entitlement inputs into an aggregate sharing a revision. Object permissions and other conditions are still checked separately under the required synchronization scope.

### 5.3. Highest known revision is not necessarily latest at source

Suppose a node knows the minimum revision is 42 and the entry is also 42. That does not prove the DB does not already have 43; event 43 may simply not have arrived yet.

A local watermark only rejects revisions older than what the node already knows. To have current rights for strict operations, check the revision at the authoritative source or use a synchronous mechanism with equivalent guarantees.

During data recovery, never reset revisions and reuse old keys. Add a deployment/recovery epoch to separate data generations and invalidate snapshots from prior generations.

## 6. State machine for entry lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Missing
    Missing --> Loading: Read source
    Loading --> Usable: Valid scope, time, and version
    Loading --> Missing: Load failed or generation changed
    Usable --> Stale: Reached fresh_until or business milestone
    Usable --> Invalidated: Newer revision known
    Usable --> Unknown: Lost freshness evidence
    Stale --> Loading: Re-verify
    Invalidated --> Loading: Load matching revision
    Unknown --> Loading: Restore trusted source
~~~

`Usable` means only that the entry is eligible for reuse under the chosen contract. It does not by itself confirm every action is allowed.

`Unknown` differs from `DENY`: the system does not know current rights, e.g., the DB is unreachable. For operations needing strict authorization, unknown state must never become allow. APIs may return an appropriate transient error rather than claiming the user definitely lacks rights.

Before each use, re-check scope, validity, business milestones, and watermarks. Never attach a `usable=true` flag at load time and trust it forever.

## 7. Updating the source and emitting invalidations

### 7.1. Entitlement changes and revisions must be atomic

A revocation command may follow this sequence:

~~~text
BEGIN on primary DB
  Lock relevant entitlement aggregate.
  Verify tenant, admin permissions, state, and approval if required.
  Check command idempotency so the operation is not re-applied.
  Update grant or benefit state.
  Increment entitlement_revision.
  Write audit and outbox event carrying the new revision.
COMMIT

Worker reads committed outbox and emits invalidation.
~~~

If a grant is updated without incrementing the revision, old entries can look completely valid by version. If the revision increments yet the event is lost because the process crashes after commit, TTLs and source-check paths must still protect according to the contract; the outbox gives the event a chance to be retried.

Never emit invalidation as if a change completed before the transaction commits. Consumers might read stale state or observe a revision that never existed if the transaction rolls back.

### 7.2. Events should carry evidence to evict stale snapshots

Example internal payload:

~~~json
{
  "eventId": "evt-739",
  "tenantId": "T1",
  "subjectId": "U1",
  "audience": "reporting-api",
  "revision": 43,
  "changeType": "ENTITLEMENT_CHANGED"
}
~~~

This payload is illustrative, not a vendor format. Event ID detects redeliveries; revision tracks aggregate progress. The two fields do not replace one another.

For invalidation-only events, consumers can do:

~~~text
known_revision_floor = max(known_revision_floor, event.revision)
evict entries with revision < known_revision_floor
~~~

Updating the watermark and evicting entries must be coordinated atomically within the relevant cache scope. Event 42 arriving after event 43 must not push the watermark back down to 42.

If events carry deltas to rebuild state, taking max does not suffice. Skipping a delta can leave the snapshot missing data; verify contiguous sequences or reload the full snapshot from the source.

### 7.3. Every cache tier needs its own contract

A system might have:

~~~text
Entitlement DB
  → snapshot in Redis
  → in-RAM cache per node
  → decisions in worker/gateway
  → client UI or token
~~~

Deleting from Redis does not automatically clear every node's RAM. Redis tracking watches only Redis mutations configured for tracking; it does not know the business DB just edited a grant unless the application updates or invalidates the Redis path.

Redis documentation describes both client-side cache invalidation and staleness risks when invalidation notifications drop on disconnect. Never treat an active invalidation subscription declaration as proof that notifications still arrive. See [Redis client-side caching reference](https://redis.io/docs/latest/develop/reference/client-side-caching/).

Each tier must preserve time/version provenance and react appropriately when invalidation ceases. One tier silently extending TTLs can break the guarantee of the entire system.

## 8. Race condition: stale snapshot returning after eviction

### 8.1. Calling DEL on a key is not enough

Consider two processes:

| Step | Reader A | Writer/consumer B |
| --- | --- | --- |
| 1 | Reads snapshot revision 42 from source | |
| 2 | Stalls before writing cache | Revokes right, commits revision 43 |
| 3 | | Receives event 43 and deletes cache |
| 4 | Writes snapshot 42 back to cache | |
| 5 | Next request reads stale allow | |

This is a stale fill: old data is published after invalidation. A cache miss after deletion does not guarantee the next populate uses fresh data.

Redis also documents races between read responses and invalidation notifications across connections. The takeaway for applications is to manage in-flight loads as well, not only existing entries. See [avoiding race conditions in Redis docs](https://redis.io/docs/latest/develop/reference/client-side-caching/#avoiding-race-conditions).

### 8.2. Coordinating generation and revision floor

A mechanism within each cache domain can work as follows:

~~~text
Start load:
  capture current load_generation of the key

Receive invalidation for revision r:
  increment generation
  raise revision_floor to max(revision_floor, r)
  evict old entry

Publish load result:
  in one atomic operation:
    generation must equal generation captured at load start
    snapshot.revision must be >= revision_floor
    scope/schema must match
    snapshot is not past usage expiration
  otherwise -> discard result, re-verify per contract
~~~

Generation prevents a response from an invalidated load from overwriting data. Revision floor prevents snapshots older than known revisions from being accepted even if they arrive from a replica or another cache tier.

Doing "read floor then SET in a subsequent command" still races. Use CAS, suitable mutexes, or atomic server-side operations. When using multiple keys in Redis Cluster, design key placement compatible with the chosen mechanism's atomicity constraints.

Redis documentation on placeholder techniques does not create cross-DB-and-Redis transactions by itself. The application protocol must still span writers, read sources, and all cache tiers.

### 8.3. Tombstones must not vanish too early

After deleting an entry, retain the revision floor/generation as a guard against resurrecting old data. If that marker is evicted while an old load request can still return, the stale snapshot can be published again.

Marker retention time must derive from in-flight work lifecycle bounds and recovery protocols. If latency cannot be bounded, do not pick an arbitrary TTL and claim safety is proven. Persist the floor durably or verify at the source before re-publishing.

When a node/cache restarts and loses watermarks, its initial state is unknown. Never initialize floor to 0 and accept any snapshot from an unverified replica or backup.

### 8.4. What this mechanism does not guarantee

Generation/floor blocks data older than what the cache already knows. It does not detect revision 43 when event 43 has not yet arrived.

Therefore:

- For rights allowing bounded staleness, source-age deadlines must still be checked.
- For rights requiring current accuracy, a source check path at the arbitration point is still necessary.
- Loading a fresh snapshot does not by itself verify object permissions or prevent duplicate quota spending.

## 9. Rights must be current at business write time

### 9.1. Using cache as candidate data

For critical operations, cached snapshots can avoid recomputing all permissions, yet current grounds must still be verified inside the transaction.

A simple example with an aggregate guard table:

~~~sql
SELECT revision, administratively_blocked
FROM entitlement_guard
WHERE tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND audience = :audience
FOR UPDATE;
~~~

Placeholders must be bound via the driver. Assume every writer modifying benefits locks/updates the same guard, and the guard covers all entitlement inputs in the example.

In PostgreSQL, this row lock forces conflicting writers/lockers to wait until the current transaction finishes. See [PostgreSQL 18 row locking docs](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

If tenant policies, membership, or object permissions live in other aggregates, verify and synchronize those dependencies via corresponding protocols. An entitlement guard does not automatically lock the entire authorization system.

### 9.2. The arbitration point must coincide with the business effect

Pseudocode:

~~~text
BEGIN on authoritative source
  Verify tenant/subject context.
  Lock guards and objects in a consistent order.
  Capture decision_at after acquiring necessary locks.

  Read current revision/state.
  If candidate cache matches scope, revision, and time validity:
      reuse snapshot
  Else:
      read and compute rights from consistent source data

  Verify entitlement, membership, object permissions, and business state.
  Atomically check/consume quota if needed by operation.
  Write business effect, command idempotency, and outbox.
COMMIT
~~~

Never read the current revision, close the transaction, and then write the business effect seconds later without re-checking. Revocation could happen in between.

PostgreSQL `CURRENT_TIMESTAMP`/`now()` returns transaction start time, whereas `clock_timestamp()` returns the time at invocation. If waiting for a lock crossed grant expiration, adopt a policy capturing time after waiting rather than judging by the old timestamp. See [PostgreSQL 18 date/time docs](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

Lock down business ordering: operations accepted under lock prior to revocation can be treated as valid; operations arbitrated after revocation commits must see the new grounds. "Immediate revocation" does not automatically imply retroactively cancelling all previously accepted work.

Never hold DB locks while awaiting HTTP calls or processing long reports. For async work, the transaction may simply accept a job. Policy must state whether jobs keep admission-time rights or must re-verify at execution/delivery. If revocation must affect running jobs as well, add worker-side checks or fencing.

### 9.3. Idempotency is not a license to use stale rights

An already-completed command may be retried after revocation. After checking permission to view results, the system may return permitted history, yet must not re-create effects or grant fresh rights from an old snapshot.

An unaccepted command must be evaluated against current rights. Never let clients send an old "authorization decision ID" and turn it into perpetual execution permission.

Simultaneously, caches do not prevent double spending. Even when entitlements remain valid, requests with the same or different keys still require business constraints, idempotency, and transactions suited to the written effect.

## 10. Failures, multi-region setups, and tokens

### 10.1. Separating cache outages from authorization source outages

| Scenario | Handling under contract |
| --- | --- |
| Cache unreachable, entitlement DB healthy | Read source with load control |
| Entry expired, source unreadable | Do not grant new rights for operations requiring verification |
| Lost invalidation, source still readable | Re-verify or switch to strict path; do not extend old age |
| Watermark lost after restart | Mark unknown, bootstrap from trusted source |
| High consumer lag | Monitor and apply defined mode-switching thresholds |
| UI only needs reference display | May show stale data with appropriate indicator; API still checks itself |

For a contract permitting stale data up to B seconds, losing events does not permit exceeding B. The system may stop using cache earlier upon losing evidence. Never extend the deadline on every fallback because "the source is down".

`stale-while-revalidate` helps some display content. It is usable for authorization only if policy truly accepts that window and enforces deadlines; never apply it automatically to data exports or permission changes.

### 10.2. Refreshes and cache stampedes

Single-flight, short load locks, or refresh throttling reduce load. They do not prove a snapshot is fresh enough. Fetched responses must still pass generation, revision, and deadline checks.

Early refreshes may use jitter so keys do not expire simultaneously. Jitter must never push `fresh_until` past commitments; it may bring refresh timestamps earlier or reschedule background work within bounds.

When caches go cold en masse, rate-limit source reads and return controlled errors if needed. Never switch to `allow=true` by default to shed load.

### 10.3. Multiple regions and emergency revocation

A partitioned region may keep serving stale snapshots. Revocation commitments must span every serving region, not just the DB write region.

For strict operations, route to the authoritative source or stop granting access when unable to verify. An asynchronously replicated denylist across regions shares the same latency problem; calling it "emergency revoke" does not make it atomic.

If a post-revocation window is tolerated, measure and document bounds along with assumptions on clocks, read sources, and processing times. Do not substitute average latency for upper bounds.

### 10.4. Tokens carrying entitlement claims can still go stale

A token signature proves the payload was not altered relative to a trusted key; it does not prove entitlements remained unchanged since issuance.

Short-lived tokens limit part of the staleness window. Comparing current revisions/sessions still requires a verification source or corresponding revocation protocol.

Never issue new tokens by copying old claims and resetting the issued-at timestamp without re-verifying. Doing so can preserve revoked rights across many refresh cycles.

## 11. Java illustration: checking snapshot reuse conditions

The function below serves only **read paths permitted to use bounded stale data**. It does not authorize actions, guarantee current DB revisions, or replace invalidation coordination protocols.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class EntitlementCachePolicy {
    public record Scope(
            String tenantId,
            String subjectId,
            String audience,
            int schemaVersion,
            int policyModelVersion) {
        public Scope {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(audience);
        }
    }

    public record Entry(
            Scope scope,
            long revision,
            Instant sourceVerifiedAt,
            Instant freshUntil,
            Instant nextTransitionAt) {
        public Entry {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(sourceVerifiedAt);
            Objects.requireNonNull(freshUntil);
            Objects.requireNonNull(nextTransitionAt);
            if (revision < 1) {
                throw new IllegalArgumentException("Invalid revision");
            }
        }
    }

    public static boolean mayReuseForBoundedRead(
            Entry entry,
            Scope expectedScope,
            long knownRevisionFloor,
            boolean cacheGenerationTrusted,
            Instant decisionAt,
            Duration maximumSourceAge) {
        Objects.requireNonNull(expectedScope);
        Objects.requireNonNull(decisionAt);
        Objects.requireNonNull(maximumSourceAge);

        if (maximumSourceAge.isNegative() || maximumSourceAge.isZero()) {
            throw new IllegalArgumentException("Invalid freshness budget");
        }

        if (entry == null || !cacheGenerationTrusted) {
            return false;
        }
        if (!entry.scope().equals(expectedScope)
                || entry.revision() < knownRevisionFloor) {
            return false;
        }
        if (decisionAt.isBefore(entry.sourceVerifiedAt())
                || !decisionAt.isBefore(entry.freshUntil())
                || !decisionAt.isBefore(entry.nextTransitionAt())) {
            return false;
        }

        Duration sourceAge =
                Duration.between(entry.sourceVerifiedAt(), decisionAt);
        return sourceAge.compareTo(maximumSourceAge) < 0;
    }
}
~~~

Scope, generation, and revision floor come from trusted system state, never parameters self-certified by clients. `maximumSourceAge` is the per-endpoint configured budget after accounting for necessary safety margins.

If there is no future business milestone, a sentinel like `Instant.MAX` can be used for `nextTransitionAt`, provided storage/serialization supports that representation. Do not blindly write it to DB timestamp types with narrower value ranges.

Example for an entry verified at `10:00:00Z`:

- `fresh_until = 10:00:05Z`: checking at exact 10:00:05 must reload.
- Copying the entry from L2 to L1 at 10:00:04 does not alter `source_verified_at`.
- If floor is known to be 43 and entry is 42, discard the entry even before the deadline.
- If entry is 43 and floor is 43, the function still does not prove the DB lacks 44.
- If the clock read steps backward prior to verification time, the function forbids using the entry.

Returning `true` only allows using the snapshot as input on a bounded read path. Specific benefits, object permissions, and remaining business conditions must still be evaluated afterward.

In async code, never check the entry before queuing and reuse that boolean result indefinitely. Re-check at policy-selected boundaries, or persist an accepted decision with clear scope and lifecycle.

## 12. Entitlement cache abuse sequences

| Sequence | Goal | Invariant to protect |
| --- | --- | --- |
| Warm cache then get revoked, keep calling across nodes | Exploit nodes still holding stale allow | Freshness and source path per endpoint |
| Switch tenant while keeping old user/token | Use another tenant's snapshot | Cache scope and current membership |
| Call another action with the same cached decision | Widen decision scope | Full key/inputs or snapshots with separate action checks |
| Generate load so slow refresh crosses invalidation | Write stale snapshot back | Generation, revision floor, and atomic publish |
| Wait for out-of-order events | Restore rights via old event | Non-decreasing revisions |
| Repeatedly refresh token before expiry | Prolong revoked claims | Never refresh entitlement age from old payloads |
| Use feature right at grant expiration | Exceed purchased time | Deadlines never exceed business milestones |
| Send concurrent quota-consuming requests | Exceed limits despite valid rights | Atomic quantity updates |
| Deliberately trigger timeout/fallback branches | Turn source failures into allow | Unknown does not grant access outside contract |
| Replay old command after revocation | Create new effects using historical grounds | Idempotency and checks for new commands |
| Serve stale negative cache after upgrade | Delay newly granted rights | Granting latency SLAs, invalidation, and deny TTLs |
| Exploit cache keys across differing schemas or models | Read results computed under old rules | Model versions and compatibility checks |

HMACs or signatures on cache envelopes can detect payload tampering in some threat models. They do not make an old revision current. Cache write permissions must also be restricted to authorized components; self-service APIs must never accept a client-sent allow snapshot to populate shared caches.

Perform tests only on accounts, data, and environments controlled by your team. The goal is proving invariants across request combinations, not merely testing whether caching works.

## 13. Testing freshness and race conditions

### 13.1. Test matrix

| Category | Scenario | Result to prove |
| --- | --- | --- |
| Scope | Same user, different tenant/audience | Snapshots not shared across wrong scopes |
| Expiration | Before, at, after `fresh_until` | Reusable only prior to deadline |
| Business milestone | Grant expires before TTL | No access granted past grant expiration |
| Grant start | Negative cache crosses `valid_from` | Re-verified at the exact start milestone |
| Multi-tier | L2 is 25s old, L1 assigns new TTL | Source age is not reset |
| Revision | Entry 42, floor 43 | Not reused |
| Undelivered event | DB at 43, node knows only 42 | Strict path still blocks revoked rights |
| Out-of-order events | Receive 43 then 42 | Watermark does not regress |
| Missing delta | Lose part of update stream | Missing items detected or full snapshot reloaded |
| Stale fill | Invalidation arrives before stale load response | Stale load result not published |
| Restart | Lose watermark, backup snapshot exists | Bootstraps/verifies; does not blindly trust snapshot |
| Replica lag | Returns low revision despite just being read | Not stamped fresh without sufficient proof |
| Lost invalidation | Connection drops, local still holds allow | Not used past contract; switches mode appropriately |
| Source failure | Entry expired and DB unreadable | No fallback allow for strict operations |
| Negative cache | Just purchased additional feature | Does not deny longer than provisioning SLA |
| Token | Refresh old claims after revocation | Does not extend rights solely from old token |
| Quota | Two requests both see one run left | Cannot record two consumptions |
| Command | Retry after commit and after revocation | Does not spawn new effects from old decision |
| Clock | Skew or backward jump before verified time | Does not extend rights beyond commitment |
| Deployment | Schema/model or epoch changed | Does not serve incompatible snapshots |

Do not assert only cache hit/miss or HTTP status. Inspect revision used, decision source, scope, deadline, business effect count, and audits after commit/rollback.

### 13.2. Testing stale fills with synchronization barriers

Use test coordination instead of waiting for random races:

1. Reader reads snapshot 42 and pauses right before publishing to cache.
2. Writer revokes right, commits 43, and emits event.
3. Consumer raises floor/generation and evicts old snapshot.
4. Let reader resume.
5. Verify publishing 42 is rejected.
6. Next request takes the reload or source-check path rather than receiving allow from 42.

Repeat with L1/L2, slow read responses, consumer retries, and evicted floor markers. If evicting the floor causes tests to fail, the system needs floor retention/recovery rules matching job lifecycles.

### 13.3. Testing arbitration points against revocation

Use two DB connections on the same guard:

- One case where the business request acquires the lock first: records outcome based on rights at pre-revocation acceptance.
- One case where revocation commits first: business request sees the new revision and does not execute the forbidden action.
- One case where the request waits on the lock past grant expiration: captures timestamp after waiting rather than using transaction start time to bypass expiration.

Do not test only the Java boolean helper; this test requires real write paths and the application's real locking protocol. If the effect is a job, additionally check execution-time rights per chosen policy.

### 13.4. Testing operation chains and faults

A sample sequence:

~~~text
grant right
→ populate cache on two nodes
→ revoke
→ drop event on one node
→ copy L2 to L1
→ retry command
→ refresh token
→ restart one node
→ request sensitive operation
~~~

After each step, confirm:

- No entry used out of scope or past deadline.
- Source age never shrinks due to copy/refresh.
- Known revisions never regress.
- Invalidated snapshots do not resurrect from stale loads.
- Strict operations never rely entirely on potentially stale caches.
- Failures produce no duplicate effects or quota overruns.

Pseudocode and code in this lesson are design illustrations; they do not constitute a complete integration suite for a specific framework or production system.

## 14. Observability, audits, and deployment

### 14.1. Recording decision grounds

Logs/audits should be able to record:

- Tenant, subject, audience, action, and appropriate target identifier.
- Request/command ID and decision source: L1 cache, L2, or DB.
- Entry revision, revision floor, and source revision if checked.
- `source_verified_at`, `decision_at`, `fresh_until`, and relevant business milestones.
- Endpoint mode: bounded read or strict source check.
- Reason codes such as `CACHE_EXPIRED`, `REVISION_TOO_OLD`, `SCOPE_MISMATCH`, or `AUTHORITY_UNAVAILABLE`.
- Job acceptance grounds and version passed to workers, if any.

Never log access tokens or full sensitive data listings. Clients also must not choose a weaker freshness mode to bypass an endpoint's checks.

### 14.2. Measuring efficiency alongside safety

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Cache hit rate and source read latency | Optimization effectiveness |
| Source age at decision time | How old data actually is |
| Latency from commit to invalidation per region | Change propagation quality |
| Loads blocked by generation/revision | Races caught |
| Source fallbacks and denials due to unverifiable state | Behavior during outages |
| Discrepancies when reconciling cache vs. source | Detects bad entries or missing dependencies |
| Decisions exceeding freshness budget | Contract violations needing attention |

Sampling reconciliation helps catch bugs but does not replace mandatory checks on critical requests. A low error rate can still concentrate on sensitive entitlements.

### 14.3. Policy changes and emergency handling

When tightening freshness budgets, existing entries must obey the new limit at usage time; do not wait for their old TTLs to expire. Schema/model changes require key versioning or envelope compatibility checks.

Emergency revocation procedures must specify which path remains verifiable if the event bus/cache fails, which regions are serving, and when to stop accepting operations. Operators must have visibility into unverified states rather than mistaking cache hits for a healthy system.

Fix data using audited commands that update revisions/outbox per protocol. Editing grants directly or manually deleting keys can miss other caches, lose stale-fill guards, or allow stale snapshots to return.

Freshness becomes part of business rules when every execution path knows how stale its inputs may be, what evidence it checks, and how it reacts when that evidence no longer suffices.
