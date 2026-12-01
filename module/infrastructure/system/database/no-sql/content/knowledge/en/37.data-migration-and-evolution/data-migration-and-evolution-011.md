# Switching Write Authority, Read Routing, and Cutover Acceptance Criteria

A NoSQL-backed system needs to migrate from cluster A to cluster B while users continue placing orders continuously. The engineering team has backfilled millions of documents, enabled CDC to replicate changes, and observed that record counts on both clusters are nearly equal. However, if the API writes new orders to B while an old worker still writes to A, both systems can simultaneously act as the "source of truth" for the same Order. If clients read from B before CDC catches up, users may fail to see orders they just created. If a bug is discovered after cutover and traffic is routed back to A, writes that exist only in B may be lost.

Therefore, **cutover** in a distributed system is not merely editing a connection string or flipping DNS. It is the coordinated operation of transferring **write-acceptance authority**, controlling the **read path**, aligning **data state**, and verifying **business invariants and recoverability** before declaring completion.

This lesson belongs to the **Data Migration and Evolution** chapter of the **Database No SQL** module, explaining the workflow from source/target preparation, synchronization and observability, transferring writer authority, gradually shifting read traffic, through go/no-go gates, rollback/roll-forward, and post-cutover verification.

Examples involving MongoDB, Cassandra/ScyllaDB, DynamoDB, Redis, and search/read models illustrate **decision layers** only. There is no universal syntax or guarantee across all products; fencing, CDC, snapshots, consistency, and endpoint cutover mechanisms must be verified against the **actual engine, version, topology, and application**.

> **Core invariant:** At any defined point in time, for a given business key and cutover scope, only one **authoritative writer** may confirm mutations; any request acknowledged as successful must have a traceable business outcome across network errors, retries, rollouts, or rollbacks.

## 1. Cutover Differs From Data Copying and Application Deployment

Distinguish three activities:

| Activity | Question | What Remains Unproven |
|---|---|---|
| **Data migration/backfill** | Was historical data copied? | Do new writes go to the right place? |
| **Application deployment** | Are code/clients using the new config? | Have old workloads stopped writing? |
| **Write/read authority cutover** | Which store is the source of truth and where are clients routed? | Is target data valid, fresh enough, and recoverable? |

A 100% backfill does not prove CDC has applied every subsequent update. A deployment reporting 100% ready does not guarantee cron jobs, queue consumers, admin scripts, or mobile clients have stopped hitting the old endpoint. A quick read benchmark does not prove every user observes accurate post-write state.

## 2. Modeling Both Clusters by Authority, Not Just Location

Let:

- **A**: the source NoSQL cluster currently serving.
- **B**: the prepared target cluster.
- **W**: the set of APIs/workers capable of writing.
- **R**: the set of APIs/clients capable of reading.
- **Sync**: backfill + CDC/event propagation mechanisms, if used.
- **Control plane**: where epoch/owner/routing decisions are made and configuration is distributed.
- **Recovery ledger**: idempotency and commit-outcome metadata for reconciliation.

Logical state:

~~~text
Before:
  authoritativeWrite = A
  productionRead      = A
  B = shadow/replica candidate

After:
  authoritativeWrite = B
  productionRead      = B (per each operation's policy)
  A = frozen archive, rollback candidate, or decommissioned
~~~

The goal is not merely flipping the `authoritativeWrite` value, but ensuring **every executing actor** obeys that decision—including instances that have not yet picked up updated configuration.

## 3. Invariants That Must Be Written Down Before Switching Writers

Example ordering system:

1. One `orderId` has at most one authoritative commit outcome.
2. Reserved seats/stock never exceed capacity.
3. The same `idempotencyKey` never creates two orders or charges payment twice.
4. Customer from tenant A never views or mutates tenant B's data.
5. An API requiring read-your-writes observes writes according to contract.
6. Deletes, TTLs, and privacy suppressions remain effective even after replay or rollback.
7. `OrderConfirmed` has matching source data and outbox/reconciliation state.
8. Writes acknowledged before cutover are not lost during handoff.
9. Writes acknowledged after cutover are not lost during rollback handling.

You must also define **scope**: whole cluster, single tenant, partition range, or a set of business keys. Tenants can be migrated independently only when no cross-tenant invariant or global uniqueness constraint spans the scope.

## 4. Common Cutover Patterns

| Approach | Concept | Cost / Tradeoff |
|---|---|---|
| **Brief write freeze** | Stop accepting writes, drain CDC, lock A, enable B | Brief availability window, easier to establish a consistent cut |
| **Blue/green with single writer** | B shadows while only A is active; then handoff | Requires fencing and in-flight management |
| **Gradual per-tenant/key switch** | Each scope has owner A or B | Complex routing, cross-key transactions, owner metadata |
| **Active dual writes** | App sends writes to both A and B | Partial commits, out-of-order updates, duplicate side effects hard to control |
| **Source → outbox/CDC → target** | Single writer, B catches up asynchronously | Lag and checkpoint/barrier correctness |
| **Read-first cutover** | Read from B early while writes remain on A | Viable only if freshness contracts permit |

No option is universally best independent of downtime limits, RPO, throughput, data model, and consistency needs. Lower downtime almost always trades off for **higher protocol complexity**, never for free.

## 5. Authoritative Write Control: Single-Writer Is an Enforced Property

**Single-writer authority** does not mean running only a single process. Multiple API instances may write concurrently as long as every write for a given scope flows through **the single authoritative owner** and obeys atomically enforced conditions.

Wrong:

~~~text
Operator flips DNS to B.
Old pod still resolves A.
Old pod commits Order O1 on A.
New pod commits Order O2 on B.
Both return HTTP 200.
~~~

This creates **application-layer split brain**, even when both A and B themselves are healthy. Changing an environment variable, DNS record, or feature flag is a *routing hint*, insufficient to revoke write authority from old actors.

Controls should include:

- **Owner registry/epoch** per scope.
- **Write gate** at the API or storage boundary, preferably enforced at the commit point.
- **Fencing token** preventing old owners from committing after handoff.
- Planned revocation/restriction of A's write credentials or network permissions.
- In-flight operation handling and an idempotency ledger.
- Audit records of who changed ownership, when, and at which recovery position.

## 6. Fencing Epochs and Tokens: Blocking Stale Writers From Returning

A logical mechanism:

~~~text
Epoch 41:
  owner(scope X) = A

Cutover:
  transition under authoritative control
  epoch becomes 42
  owner(scope X) = B

Write request carries epoch.
Storage/gate rejects stale epoch 41.
~~~

If worker A suffers a stop-the-world pause and resumes under the old epoch, **the stale write must be rejected at an enforcement point unaffected by whether A has reloaded config**.

Conceptual example using a conditional transaction inside an **authority store with appropriate semantics**:

~~~text
if persistedOwner(scope) == A and epoch == 41:
    atomically set owner(scope) = B, epoch = 42
else:
    reject transition
~~~

However, **checking the epoch on the client before writing is insufficient**: between the check and the commit, ownership may have changed. You need atomic fencing at the authoritative DB/gateway, or a freeze/drain protocol making stale commits impossible. When A and B are two independent storage systems, a registry alone does not create an atomic cross-DB commit; you must design concrete enforcement points and failure handling.

## 7. Lease Timeouts Do Not Solve Split Brain by Themselves

Suppose a writer holds a 30-second lease. During a network partition, the old owner may miss revocation, pause for GC, and later wake up. If it still holds credentials to write to A, lease "expiration" in the control plane cannot stop the stale write on its own.

Distinguish:

- **Lease:** determines who *should* hold write permission over time.
- **Fencing token:** proves a write originates from the latest generation, verified where writes are accepted.
- **Write revocation:** blocks writes at the old endpoint after handoff.
- **Clock:** never use OS wall clocks across two nodes as absolute proof of commit ordering.

Epoch/token ordering must be monotonic and durable under the authority mechanism's semantics. For systems lacking the required atomic enforcement, choose **freeze/drain + controlled cutover** instead of claiming zero downtime using an in-memory lease.

## 8. Why Direct Dual Writes Easily Corrupt State

Scenario:

~~~text
App writes Order O1 to A -> SUCCESS.
App writes Order O1 to B -> TIMEOUT.
App returns failure.
Client retries.
A may already have committed O1.
B may or may not have committed O1.
~~~

Or:

~~~text
Update v10 reaches B after update v11.
B ends up with stale v10 unless version checks prevent it.
~~~

Dual writes can be viable within a tightly engineered migration protocol, provided you answer:

1. Which store determines user-facing success?
2. If one write commits and the other fails, how is it resolved?
3. If an ACK is lost, how is the outcome determined?
4. Is per-business-key ordering preserved?
5. How are deletes and TTLs synchronized?
6. Are idempotency, retry/backoff, and reconciliation enforced?
7. When cutting over writers, how are all old-path writes terminated?

For most workflows, **a single authoritative writer + durable outbox/CDC to B** is far easier to reason about operationally than two competing writes.

## 9. Read Routing Is Not Write Authority

The read path can differ from the write path per endpoint:

~~~mermaid
flowchart LR
    API["Application"] --> ROUTE{"Read router"}
    ROUTE -->|Authoritative| A[("Source A")]
    ROUTE -->|Shadow or allowed eventual| B[("Target B")]
    A --> SYNC["CDC / change log"]
    SYNC --> B
    WRITE["Write router / gate"] -->|Only authorized owner| A
~~~

Before switching writers, B can serve **shadow reads** or reads tolerating bounded staleness. However, any API returning data to users must satisfy its consistency/freshness contract.

Examples per endpoint:

- Point read right after create/update: read-your-writes.
- Inventory/checkout confirmation: authoritative or matching consistency guarantees.
- Catalog browse: eventual read within freshness budget.
- Search analytics: explicitly bounded staleness allowed.
- Permission/revocation checks: must reflect fresh policy per security contract.

**Never shift 100% of reads to B just because total record counts look close.** You need proof that B is sufficiently fresh and has the right indexes, schema, and query semantics for that request class.

## 10. Read-Your-Writes and Session Consistency During Migration

Suppose a client POST succeeds on A at 10:00:00 while B experiences 4 seconds of CDC lag. If an immediate GET routes to B, the response may return 404 or stale state.

Options:

- Keep latency/freshness-sensitive reads on A until write authority moves.
- Use a **session watermark / commit token**; read from B only once the projection has applied up to that token.
- Route users to the authoritative owner per request/session.
- Return a pending/asynchronous status when permitted by the business contract.
- Use native strong/quorum reads where B supports them in scope.
- Use guarded fallback routing without leaking cross-tenant data.

**Low average global CDC lag does not guarantee read-your-writes on every partition.** You need per-partition/key positions or a barrier strong enough for the read path in use.

## 11. Read Targets Must Be Independently Verified for Queries and Permissions

Source and target may hold identical data yet behave differently on reads due to:

- Missing or unbuilt indexes.
- Different query planners across engines or versions.
- Null vs. missing fields, collation, or numeric precision.
- Unstable pagination/sort tie-breakers.
- TTL, soft-delete, and tombstone semantics.
- Missing tenant filters or authorization checks on the target.
- Different sorting, aggregation, or case-insensitive search rules.
- Data model transformations causing key mismatches.
- Cache warm-up and connection pool limits.

Shifting read traffic requires testing **correctness and performance**, not merely byte synchronization. In particular, switching read targets can break deterministic pagination or expose another tenant's data if query builders change.

## 12. Backfill + CDC: Conditions for B to Truly Catch Up

Before handoff, B typically requires two feeds:

1. **Historical snapshot/backfill** of existing data.
2. **Change stream/CDC/outbox** capturing mutations occurring during backfill.

A logical pipeline:

~~~mermaid
flowchart TD
    S["Choose supported snapshot boundary S"] --> B["Backfill historical data"]
    B --> C["Replay ordered changes after S"]
    C --> D["Catch-up to target barrier T"]
    D --> E["Reconcile keys/versions/invariants"]
    E --> F["Eligible for cutover decision"]
~~~

The hard part is not copying raw bytes, but proving:

- Zero gaps between the snapshot and CDC start position.
- Every change has idempotency or version checks on replay.
- Updates and deletes apply in proper per-scope order.
- Every partition/shard tracks a reliable recovery watermark.
- Slower backfill writes never overwrite newer CDC updates.
- Consumers hold enough history access; stream retention has not expired.
- Every entity has valid target schema/encoding.
- Manifests and checkpoints persist durably across worker crashes.

**Near-zero CDC lag does not mean B is complete** if backfill skipped keys or a quiet partition stopped emitting events.

## 13. Watermarks: Distinguishing Offset, Source Version, and Applied Version

A system can track:

- **Source committed position**: where A acknowledged the write.
- **Captured position**: where the connector read the log.
- **Published position**: where the event hit the transport/broker.
- **Applied position**: where B executed and ACKed per durability contract.
- **Verified position**: where data/contract evidence was reconciled.

Example:

~~~text
Source committed:  offset 12.450
CDC captured:      offset 12.449
Broker published:  offset 12.448
B durable applied: offset 12.402
B reconciliation:  verified through 12.350
~~~

Here you cannot claim "B caught up to 12,450." Track **positions per partition/shard**, because multi-partition CDC streams lack a single global total order.

Monotonically advancing offsets do not guarantee every write was applied if consumers route errors to a DLQ or execute non-idempotent updates. Watermarks must pair with **error and completeness accounting**.

## 14. Barrier Cutover: Closing A's Historical Segment

A **barrier** is a semantic checkpoint proving to operators that all valid writes belonging to A's epoch have been processed or have an explicit recovery plan.

Example with a write freeze:

~~~text
T0: Stop accepting new writes to A.
T1: Wait for in-flight A writes/unknown outcomes.
T2: Record source stable position/barrier P.
T3: Wait B durably applies all required changes <= P.
T4: Reconcile business state through P.
T5: Revoke A write authority; grant B writer authority.
T6: Resume new writes only at B.
~~~

This sequence is illustrative. Concrete protocols must define whether freezing occurs at API, gateway, or storage, how in-flight writes are handled, per-shard offsets, and how authority transitions survive control-plane crashes.

If A can still accept writes after P, barrier P **is no longer sufficient** to prove B holds every pre-cutover write from A. That is why **fencing, draining, and revocation** are mandatory parts of the protocol.

## 15. Danger Point: In-Flight Requests at Handoff

Suppose a request begins on A at 10:00:00 and takes 10 seconds due to queuing or network stalls:

~~~text
10:00:00: request R starts at A (epoch 41)
10:00:03: owner registry switches to B (epoch 42)
10:00:08: request R commits on A if not fenced
10:00:10: R returns success
~~~

If B took ownership and CDC closed at a barrier before 10:00:08, R's write may disappear from the new world.

Controls:

- **Close admission** so no new A operations start.
- **Drain** in-flight operations within a bounded deadline.
- **Fence** stale writers at the commit point—not just by flipping an app flag.
- **Resolve unknown outcomes** using stable operation IDs.
- **Capture the final source position** only after cut conditions hold.
- **Deduplicate** requests retried after handoff.
- Retain A logs until backups and reconciliation succeed.

For operations exceeding the deadline, determine whether they can be canceled cleanly or have an **UNKNOWN** outcome. Never assume a timeout meant "definitely not committed."

## 16. Timeouts, Idempotency, and Unknown Outcomes

Scenario:

~~~text
Client sends POST /orders with idempotencyKey=K1 to A.
A commits Order O1001.
Network drops before client receives response.
Cutover to B occurs.
Client retries K1 on B.
~~~

If the idempotency ledger was not migrated and checked, B may create a second Order O1002. Therefore:

- Deduplication state / idempotency keys must sit inside the **converged migration scope**.
- The ledger should store **intent fingerprint + final business outcome** where appropriate.
- Retries with the same key must return the known authoritative outcome rather than creating a new intent.
- If the outcome is `UNKNOWN`, reconcile with the source or ledger before irreversible actions.
- External provider side effects (payments/emails) need stable external references and reconciliation.
- Idempotency record TTLs must span the retry and cutover window.

**Do not just count Orders before and after**: duplicate side effects can surface in payment processors or downstream event consumers.

## 17. Never Ignore Deletes, TTLs, and Tombstones

Backfills copying only live documents fail when paired with CDC replay:

~~~text
t0: A has customer C.
t1: Backfill exports C.
t2: Privacy request deletes C on A.
t3: CDC delete event delayed.
t4: B starts serving reads using backfilled C.
~~~

B can expose a deleted record. You need:

- Durable delete/tombstone events on the sync path.
- Version/epoch checks so stale backfill writes never resurrect deleted records.
- Aligned TTL policies and expiration timestamps between A and B.
- An external privacy suppression ledger outside data snapshots when needed.
- Read authorization enforced on B, even during shadow and canary modes.
- Holding off read cutover until delete propagation meets contract.

With LWW and timestamp-based merges, account for clock skew and event ordering; never treat host wall clocks from multiple machines as default ground truth.

## 18. Comparing A/B Data: Counts Are Only Step One

A reconciliation checklist:

| Layer | Question | Example |
|---|---|---|
| Coverage | Are all partitions/tenants in scope? | Keyspace/range inventory |
| Count | Do document/key counts match? | Per-tenant/per-partition counts |
| Identity | Are there duplicate or missing primary keys? | Key lists, reliable digests |
| Content | Are field values and types preserved? | Canonical hashes / sample / full diff |
| Version | What version is B at relative to A? | Source version / commit position |
| Deletion | Have tombstones/TTLs/privacy converged? | Deleted-key suppression |
| Integrity | Do business invariants hold? | Inventory, order state, idempotency ledger |
| Schema | Are indexes/validators/permissions right? | Explain/metadata diffs |
| Derived | What is search/cache/analytics freshness? | Watermarks, sample queries |
| History | Were outbox/CDC/side effects preserved? | Event IDs, inbox/dedup |

While A and B both process continuous mutations, comparing hashes at arbitrary timestamps yields false diffs. Meaningful comparison requires a **common logical cutoff** or a policy verifying "B version >= chosen source version" before checking the business contract.

## 19. Reconciling by Key, Version, and Canonicalization

Document example:

~~~json
{
  "tenantId": "t01",
  "orderId": "O1001",
  "status": "CONFIRMED",
  "totalMinor": 240000,
  "sourceVersion": 17
}
~~~

A comparator can:

1. Select a scope/partition and cutoff.
2. Read A and B at the required consistency level.
3. Canonicalize types and field ordering **without stripping business-meaningful fields**.
4. Compare content/primary identity, version, and deleted state.
5. Classify missing, stale, divergent, or intentionally transformed records.
6. Route mismatches into an owned remediation work queue.
7. Update counts and re-verify after repair.

Fast hashing detects changes efficiently, though you must mind **hash collisions, canonical serialization, and identical input scope**. Sample comparisons yield statistical confidence only—never absolute proof that every key matches.

## 20. Per-Tenant / Per-Key Cutover: Conditions for Safe Use

Switching ownership tenant-by-tenant can shrink blast radius:

~~~text
owner(tenant t01) = B, epoch 42
owner(tenant t02) = A, epoch 41
owner(tenant t03) = A, epoch 41
~~~

However, it is safe only if:

- Invariants stay largely scoped within a single tenant.
- Unique indexes, quotas, counters, and payment ledgers do not depend on global cross-store writes.
- Every API, event worker, cron task, and admin script shares identical routing rules.
- Cross-tenant queries know how to read and aggregate across both stores cleanly.
- The cutover registry offers strong consistency for owner/epoch state.
- Rebalancing and partial migration failures have explicit recovery workflows.
- Per-tenant rollback never drops writes existing solely in B.

Services with cross-tenant foreign references or globally monotonic identifiers often cannot migrate tenant-by-tenant without redesigning semantics.

## 21. Pre-Cutover Compatibility: Two Code Generations Must Coexist

Before switching traffic, ask:

- Can the old application version read records written under B's new schema?
- Can the new application version read A's old schema during a rollback?
- Did schema/index changes follow expand → backfill → switch → contract?
- Do serializers preserve numeric precision, unknown enum values, and null/missing distinctions?
- Do query capabilities, compound indexes, pagination, and collations differ?
- Are service account permissions, TLS, DNS, and endpoints tested and working?
- Do downstream event consumers handle schema evolution gracefully?
- Are TTL, retention, and security policies active on B?

**Deploying dual-schema-compatible code before cutover** reduces rollback lock-in. Yet it still does not automatically revert data written solely under a new model; a separate migration/reconciliation plan is still required.

## 22. Shadow Reads and Canary Reads: Measuring Without Impacting Users

**Shadow read** dispatches an auxiliary query to B while returning A's response:

~~~text
User GET -> A response returned to user
           \-> B shadow query asynchronously for comparison
~~~

Requirements:

- Shadow reads trigger zero writes or business side effects.
- Shadow latency never blocks the primary response.
- Bound sampling, rate, concurrency, and PII handling.
- Compare identical identity, tenant, and authorization contexts.
- Enforce equivalent query/field semantics while permitting intentional transforms.
- Log mismatch category, version, and lag without dumping raw PII.
- Enforce a circuit breaker if B slows down so A stays protected.
- Evaluate B's indexes, CPU, and connection pools as test traffic scales.

Canary reads can shift **a small percentage of user-facing traffic** to B once consistency contracts allow it. Shadow success does not guarantee canary success, because concurrency, cache locality, and user-visible tail latency can differ.

## 23. Routing Reads by Operation Class

Rather than flipping a global `READ_TARGET=B` for every API, partition by data contract:

| Operation | While A Writes | Once B Writes | Condition |
|---|---|---|---|
| Checkout/stock | A | B | Read authoritative state |
| Read newly created Order | A | B | Read-your-writes |
| Catalog browse | A, shadow B | Canary then B | Freshness budget |
| Search/reports | Shadow or B if permitted | B/read model | CDC watermark and query correctness |
| Admin export | A | B under RBAC | Tenant scope, audit, PII |
| Permission/revocation | Authoritative auth store | New authoritative auth store | Security freshness |
| Diagnostics | Bounded A/B | B or isolated replica | Protect OLTP SLO |

Some read paths tolerate eventual consistency, yet business confirmations or access control checks must never downgrade consistency merely to cut over sooner.

## 24. Session Stickiness and Commit Tokens

Clients that just wrote need to read back accurate results. Options:

- **Sticky authoritative routing:** post-write reads continue hitting the authoritative writer.
- **Commit token/watermark:** writes return a token; B serves reads only after applying up to that token.
- **Version predicate:** B is valid only if `record.version >= requiredVersion`.
- **Bounded wait:** if B misses the catch-up deadline, route back to the owner or respond per contract.

Example:

~~~text
POST /orders -> 201, orderId=O1001, sourceVersion=23
GET /orders/O1001 requires version >= 23
B currently has version 21
=> wait within deadline OR route to authoritative owner
~~~

Tokens must reflect engine/replication semantics. Arbitrary timestamps from two machines never prove commit order; fallbacks must always validate tenant permissions and avoid infinite retry loops or load storms.

## 25. Control-Plane Routing Often Misses Hidden Clients

Traffic can route via app flags, DNS, service meshes, driver pools, worker configs, scheduled jobs, admin scripts, partner integrations, or mobile clients.

~~~text
10:00 route switch points to B.
10:01 most API pods use B.
10:03 old long-running worker still holds A connection.
10:05 delayed queue message causes write to A.
~~~

Updating configuration **does not switch every client simultaneously**. Inventory every write-capable actor and enforce commit-boundary checks that reject stale writers.

## 26. DNS TTL, Connection Pools, and Stale Endpoints

DNS TTL expiry does not force drivers to close existing open TCP connections. SDKs maintain server discovery, topology caches, pools, TLS sessions, retries, and client-side routing.

Ask:

1. When do drivers pick up new endpoints?
2. Can existing pooled connections keep writing to A after the flag flips?
3. Are controlled pool drains or rolling restarts needed?
4. Could retries bounce between A and B and alter business semantics?
5. Does B have matching credentials, TLS certs, and region policies?
6. Do metrics separate active connections/requests to A vs. B?
7. Can A write privileges be revoked while keeping A readable for reconciliation?

**DNS TTL is not a fencing token.** As long as A still accepts commits, stale clients can trigger split brain.

## 27. State Machine of the Cutover Process

~~~mermaid
stateDiagram-v2
    [*] --> PREPARE
    PREPARE --> SHADOW
    SHADOW --> FREEZE_A
    FREEZE_A --> DRAIN_A
    DRAIN_A --> CATCH_UP_B
    CATCH_UP_B --> FENCE_A
    FENCE_A --> ACTIVATE_B
    ACTIVATE_B --> VERIFY_B
    VERIFY_B --> COMPLETE
    PREPARE --> ABORTED
    SHADOW --> ABORTED
    FREEZE_A --> ABORTED
    DRAIN_A --> ABORTED
    CATCH_UP_B --> ABORTED
    VERIFY_B --> RECOVERY
    RECOVERY --> COMPLETE
~~~

- **PREPARE/SHADOW:** A retains write authority; B replicates and handles test reads.
- **FREEZE/DRAIN:** stop new writes, resolve in-flight operations and unknown outcomes.
- **CATCH_UP:** B converges to a stable barrier.
- **FENCE:** close every remaining commit path to A.
- **ACTIVATE:** grant write ownership to B under the new generation.
- **VERIFY:** verify SLOs, correctness, and write exclusivity.
- **COMPLETE:** reached only after acceptance criteria pass and recovery paths remain viable.

Exact ordering must match the engine and **write-gate enforcement point**. Some protocols must fence before finalizing the barrier; never treat an illustrative diagram as a cross-DB guarantee across two independent clusters.

## 28. Pre-Cutover Preflight Checklist

An operational checklist:

1. Clusters, scopes, tenant/key ranges, regions, and endpoints verified.
2. Owners, incident commander, DBA, CDC, app, SRE, and support on standby.
3. Backups, checkpoints, and rollback/roll-forward plans validated.
4. Target B schemas, indexes, validators, TTLs, and roles verified.
5. Backfill, CDC, DLQs, and stream retention healthy.
6. Quorum, replicas, disk/memory/network headroom healthy on A and B.
7. Lag, apply, and reconciliation watermarks pass per partition.
8. Old/new apps and drivers compatible; retry/idempotency verified.
9. Freeze, drain, fencing, and routing switches rehearsed.
10. Dashboards, synthetic probes, and on-call contacts ready.
11. Shadow-read mismatches triaged and resolved.
12. Security verified: TLS, RBAC, tenant isolation, data residency.
13. Go/no-go thresholds and stop authority documented.
14. No conflicting backups, rebalances, or unexpected index builds running.

This is a **live cutover operations** checklist—not an automated authoring QA step.

## 29. Write Freeze and Admission Control

When using a write-freeze cutover window:

- Block new writes at API/gateway AND across workers, crons, and admin paths.
- Allow reads on A where appropriate.
- Return transient errors or durably queue requests per business contract.
- Bound deadlines, queue backlogs, and retries.
- Measure denied, deferred, and queued writes.
- Never ACK success merely upon placing a message in an in-memory queue.
- Prepare safe resumption if the transition aborts.

HTTP 503 with `Retry-After` suits some APIs; checkout/payment flows may need stable business intents, idempotency, and dedicated response semantics. **Freezing blocks new admission—it does not resolve writes already in flight.**

## 30. Draining In-Flight Operations and Unknown Write Outcomes

Even after freezing admission, there remain:

- Running HTTP requests and driver operations.
- Commands sent to the DB awaiting ACKs.
- Open transactions or pending conditional writes.
- Retries, queued tasks, and background jobs.
- Outbox dispatches or external side effects.

Draining covers:

1. Waiting for active writes to reach zero across measured paths.
2. Stopping workers/crons from spawning new writes.
3. Recording every operation ID with an `UNKNOWN` outcome.
4. Reconciling against the authoritative ledger to establish committed vs. rejected.
5. Capturing a stable source barrier matching storage semantics.
6. Never declaring drained solely because HTTP in-flight count equals zero.

A dropped ACK **does not mean the write failed to commit**. Stable idempotency keys and outcome ledgers must migrate to B alongside business data; unresolved `UNKNOWN` states require recovery before permitting side-effecting retries.

## 31. Fencing A: Blocking Old Writers at the Commit Boundary

| Layer | Effect | Limitation |
|---|---|---|
| App flag | Easy rollout | Stale pods haven't reloaded |
| API/gateway | Blocks public traffic | Workers / direct internal writes bypass it |
| Worker admission | Prevents new queued jobs | Already-running tasks persist |
| DB role/ACL | Revokes write grants at source | Propagation lag, other identities |
| Storage epoch/version check | Rejects stale generation at commit | Requires DB/protocol support |
| Network policy | Cuts old data paths | Existing sockets/paths must be evaluated |
| Quiesce/offline A | Strongest write shutdown | Requires maintenance/downtime |

Apply **defense in depth**. Granting B write access before shutting down all A writes invites overlap; locking A too early while unknown outcomes persist complicates reconciliation. Sequence steps via an owned runbook rehearsed against failures.

## 32. Authority Handoff Requires Auditing and Intermediate States

A logical event sequence:

~~~text
CUTOVER_STARTED(scope=t01, from=A, to=B, epoch=41)
ADMISSION_CLOSED(scope=t01)
OLD_WRITES_DRAINED(scope=t01, barrier=P)
TARGET_APPLIED_BARRIER(scope=t01, barrier=P)
OLD_WRITER_FENCED(scope=t01)
OWNER_SWITCHED(scope=t01, owner=B, epoch=42)
NEW_WRITER_PROBE_SUCCEEDED(scope=t01)
CUTOVER_VERIFIED(scope=t01)
~~~

Transitions must persist durably with owners, audit logs, and access control. If an orchestrator script crashes between `OLD_WRITER_FENCED` and `OWNER_SWITCHED`, a **temporary no-writer state** is safer than letting both A and B accept writes. Recovery paths must specify how to resume or abort cleanly.

**A registry update does not constitute an atomic transaction across two independent NoSQL databases.** Enforce write exclusivity on each data plane.

## 33. Probing the New Writer With Controlled Operations

Once B takes authority, execute synthetic probes or guarded canary transactions verifying:

- B accepts writes with expected durability/consistency.
- Reads on B satisfy read-your-writes contracts.
- Conditional updates and version conflicts are enforced.
- A rejects stale writes in scope, even via old client paths.
- Events/outbox entries from B flow cleanly downstream.
- Retries with identical idempotency keys produce zero duplicates.
- Security and tenant-isolation rules pass.
- Metrics and audit logs explicitly show B as active owner.

A successful `PING` does not prove writer correctness. Production probes must never distort business counters or pollute datasets outside policy.

## 34. Expanding Read Traffic by Contract, Not Just Percentage

A phased schedule:

~~~text
Shadow B only
 -> 1% canary for allowed noncritical reads
 -> 5% user-facing reads
 -> 25-50% if stability holds
 -> 100% eligible routes
 -> critical read-your-writes flows after specific checks
~~~

Percentages are illustrative. Some workflows must switch reads and writes together per owner atomically rather than splitting partial rollouts. Choose scope by customer session, tenant, partition, or route semantics.

Monitor:

- Missing results and cross-tenant reads.
- Version and read-after-write mismatches.
- p95/p99 latency, request errors, timeouts, and throttles.
- Target query plans and index coverage.
- Cache warm-up, hot partitions, and disk pressure.
- Fallback rates and load hitting the old source.
- CDC lag and read-model age.
- Business outcomes: duplicates, oversells, invalid states.

## 35. Measurable Go/No-Go Acceptance Criteria

| Category | Required Evidence |
|---|---|
| **Coverage** | All partitions/shards/tenants in scope migrated |
| **CDC** | B applied >= stable A barrier; zero gaps or unresolved DLQ |
| **Integrity** | Zero unexplained business-invariant mismatches |
| **Write ownership** | A accepts zero new commits; B commits post-handoff |
| **Read semantics** | Session freshness/consistency met; schemas/filters/indexes valid |
| **Security** | TLS, RBAC, tenant boundaries, deletion/privacy enforced |
| **Latency/availability** | Error, p99, and throughput SLOs met under representative load |
| **Cluster health** | Quorum/replicas, headroom, I/O, and background jobs stable |
| **Recovery** | Backups, owned rollback/roll-forward plans, clear RPO/RTO |
| **Client inventory** | All write-capable API/worker/admin paths accounted for |
| **Observability** | Epoch, routing, A/B write attempts, lag, and diffs visible |
| **Governance** | Change approval, explicit GO signoff, documented stop authority |

**Near-zero lag is insufficient** if consumers stalled, missed partitions, or skipped records into a DLQ. Verify source progress, target applied state, coverage, and business reconciliation.

## 36. Example Acceptance Thresholds for an Ordering System

These numbers are **illustrative only** and must be tuned to real SLOs and capacity:

~~~yaml
cutover:
  scope: "tenant-batch-7"
  freezeDeadlineSeconds: 90
  maxUnknownWritesBeforeActivation: 0
  requireSourceWriteFenced: true
  requireTargetAppliedThroughBarrier: true
  requireNoUnresolvedCdcGaps: true
  requireNoCriticalBusinessMismatch: true
  canary:
    minimumRequests: 10000
    maxErrorRate: 0.001
    maxP99Ms: 350
  approvals:
    - application-owner
    - database-operator
    - incident-commander
~~~

Systems with **unknown operations** can still proceed if every operation sits safely in a durable reconciliation ledger—not every system requires zero. Choosing 0 here shows that policy must be **quantified and conditional**; never copy thresholds verbatim to production.

Beyond p99, compare business success/unknown rates, data-loss exposure, replication lag, permissions, and failback cost. Low-traffic keys or tenants need synthetic probes or longer observation windows.

## 37. Stop Conditions: Signals That Halt Cutover

- Authoritative owner A/B cannot be confirmed, or both accept writes.
- Any partition/shard fails to reach the applied barrier.
- CDC log gaps, unhandled DLQ failures, or un-converged deletes appear.
- Duplicate business effects, oversells, or invalid state transitions occur.
- Unexplained reconciliation mismatches affect critical collections.
- Quorum/replication degrades or disk headroom drops below safe bounds.
- p99 or error-budget burn exceeds thresholds.
- Security policies or tenant isolation fail.
- Target B lacks working encryption keys, certs, or restore readiness.
- Stale APIs/workers continue writing to A after fencing.
- Effective routing/configuration state cannot be verified.
- The incident commander loses confidence in safe recovery under the plan.

**Stopping does not automatically mean routing writes straight back to A.** Once B has accepted authoritative writes, blindly reverting to A without reverse sync drops data. Classify the response as **abort before activation**, **pause after activation**, or **roll forward/repair**.

## 38. Rollback Before vs. After B Accepts Writes Are Two Different Problems

### 38.1. Before B Becomes Authoritative Writer

While A remains owner and B only receives shadow/CDC updates:

- Halt the pipeline/canary.
- Keep reads and writes running on A as before.
- Fix schema, indexes, transforms, or data on B.
- Re-run backfill/replay once root cause is resolved.
- No business writes **exist solely in B** requiring reverse migration.

Rollback here is relatively straightforward, though you must still ensure **shadow queries cause no side effects** and do not overload A.

### 38.2. After B Has Accepted Authoritative Writes

Suppose:

~~~text
10:00 cutover owner A -> B
10:02 B commits Order O2001
10:03 B commits Order O2002
10:04 query performance on B degrades
10:05 operator proposes routing everything back to A
~~~

Because A never received O2001 or O2002, immediate failback destroys acknowledged business facts. That cannot be solved by flipping an env var.

Options:

- **Roll forward**: keep B as writer, fix indexes/config/queries or shed load.
- **Temporary read routing**: keep writes on B while shifting only semantically safe reads.
- **Reverse synchronization**: sync B → A with checkpoints, conflict rules, and fencing B before re-enabling A.
- **Controlled pause/repair**: pause writes, reconcile, and perform reverse handoff as a fresh migration.

Never decide "A looks healthy so route writes back to A" without **all B-only writes** and a replay plan for side effects.

## 39. Reverse CDC/Failback Needs the Same Rigor as Forward Cutover

If B→A failback is planned, prepare before cutover:

1. Does B emit logs/CDC rich enough to reconstruct writes?
2. Does A support schemas/fields for records created on B?
3. How are deletes, TTLs, and privacy changes propagated in reverse?
4. Are event IDs, versions, and the idempotency ledger preserved?
5. Will writes with external side effects avoid re-execution?
6. What happens if A suffered accidental writes while supposedly fenced?
7. Can a stable barrier be established on B and verified applied on A?
8. Can B's write authority be fenced before re-activating A?
9. If B suffers total outage, what is the maximum failback RPO?
10. If no reverse path exists, who holds authority to decide roll-forward vs. disaster restore?

A **parallel reverse stream** alone does not guarantee safe failback. You must govern ordering, schema compatibility, source versions, and exact committed outcomes.

## 40. Rolling Forward Can Be Safer Than Rolling Back

Suppose B suffers a suboptimal index or query plan while writes remain accurate:

- Shed heavy read load on B per policy.
- Temporarily divert read-only analytics to an appropriate replica.
- Build/repair indexes with strict throttling and I/O caps.
- Cap report concurrency and retry budgets.
- Keep B as writer to preserve every acknowledged write.
- Verify correctness and p99 after every adjustment.

Rolling forward never means "keep going while corrupting data." If oversells, unauthorized access, or corruption occur, **pause/contain** per stop policy before repairing or restoring properly. Decide based on **business invariants and preserving committed writes**, not merely operational convenience.

## 41. Read Rollback Differs From Write Rollback

Once B is writer, reading from A may be unsafe because A lags behind. Fall back reads to A only when:

- A has replication/reverse sync caught up to the needed version.
- The read is eventual within an approved freshness budget.
- Session tokens and version checks are verified.
- Permissions and deletions in A do not violate security contracts.
- The app distinguishes response sources and avoids cascading fallback loops.

A naive "B timeout → ask A" fallback can return **stale prices or stale inventory**, driving erroneous business actions. Gate fallbacks per operation rather than enabling them globally.

## 42. Expanding Multi-Region: Authority and Consistency Are Not Single Addresses

In multi-region topologies:

- Some systems write in one region while others read eventually.
- Some allow multi-writer topologies with engine-defined conflict resolution.
- Some have specialized consensus/quorum scopes.
- Some enforce data residency or latency constraints.
- Some accept region-local queued writes while committing authoritatively elsewhere.

Before switching region writers, verify:

1. Which region owns commit authority according to the product?
2. Can concurrent writes target the same key across two regions?
3. How does the engine resolve conflicts, and does that preserve domain invariants?
4. On cross-region link failure, what write ACK contract applies?
5. Do remote reads preserve monotonic reads or read-your-writes?
6. How do network RTT, egress cost, failover, and cache warm-up affect SLOs?
7. Post-failover, what prevents the old writer region from reopening unintentionally?

**Do not equate multi-region replication with a fenced single-writer protocol.** Changing region routing, changing consistency levels, and switching the authoritative writer are three distinct, coupled decisions.

## 43. MongoDB: Replica Set Failover Differs From Cluster Migration

In MongoDB, distinguish:

- **Replica set election:** native primary failover inside one replica set. Drivers discover topology changes automatically; never force a "dual primary."
- **Cluster-to-cluster migration:** independent clusters A and B requiring snapshot + change stream, backup/restore, or supported migration tooling with a dedicated cutover protocol.
- **Sharded clusters:** routers (`mongos`), shards, and config metadata carry constraints different from a single replica set.

When migrating A→B, verify:

- Read/write concerns, read preferences, and driver server selection.
- Change stream resume tokens, oplog retention windows, and sharded semantics.
- Unique indexes, schema validators, TTL indexes, and collations.
- Document/key counts and canonical BSON field types.
- Update/delete ordering and oplog-backed catch-up.
- Cross-collection transactions and outbox state.
- Credential/connectivity lifecycle ensuring stale apps cannot write to A.
- Backup/PITR and restore drills on target B.

A `majority` write ACK on **A** does not automatically replicate the record to **B**. A change-stream consumer watermark helps, yet you must still verify **coverage** and failure paths.

### 43.1. Example Order Document Migration

~~~json
{
  "tenantId": "t01",
  "orderId": "O1001",
  "status": "CONFIRMED",
  "sourceVersion": 42,
  "idempotencyKey": "req-opaque-1001"
}
~~~

Target B must reject a late version-41 update after version 42 if the model requires monotonic versions; however, version fields and update predicates must be atomically enforced as supported by the engine, not merely checked in application memory.

## 44. Cassandra/ScyllaDB: Switching Writers and Routing by Token/DC

For wide-column deployments, examine:

- Partition keys and token-aware routing.
- Replication factors, placement, and keyspace schemas.
- Read/write consistency levels, especially local vs. cross-DC.
- Repair, streaming, compaction, and tombstone state.
- Driver contact points and topology discovery.
- Timestamp-based conflict resolution (LWW) and clock skew.
- Lightweight transactions (LWT/CAS) where used, along with scope and cost limits.
- TTLs and delete tombstones.
- Hot partitions and write amplification on B.

Updating contact points so clients prefer another DC **does not automatically fence writes in the old DC**, especially across separate clusters or when old apps retain CQL permissions. When using native replicas inside a single ring, distinguish **changing the preferred coordinator** from **changing the authoritative store**; semantics differ completely from cross-cluster migrations.

Never assume Cassandra/ScyllaDB offers multi-key distributed transactions solely via consistency levels. Business invariants require appropriate atomic modeling or reconciliation workflows.

## 45. DynamoDB: Table Migration, Streams, and Global Replication

A table A to table B migration plan:

- Backfill via controlled export or capacity-bounded scans.
- Capture mutations via Streams or an equivalent pipeline with retention and retry handling.
- Preserve keys, conditional writes, and idempotency state.
- Configure GSIs, TTLs, IAM policies, and KMS encryption.
- Monitor RCU/WCU consumption, throttling, errors, and hot keys.
- Cut over application table mappings and routing under control.
- Revoke old IAM principals' write permissions on A after handoff.
- Distinguish on-demand backups/PITR from live CDC and cutover state.

Certain operations support strong reads on base tables under specific conditions, yet you cannot generalize that to every GSI, region, or topology. With Global Tables/multi-region setups, conflict resolution and consistency must match **actual service guarantees**; never fabricate single-writer guarantees merely by changing a region env var.

Equal item counts between source and target tables **do not prove Streams never missed a delete or that conditional checks still hold**.

## 46. Redis: Transferring Ownership When TTLs, Locks, and Sessions Matter

Redis may act as:

- A warmable cache.
- A session/token store.
- Lock/lease/idempotency coordination state.
- A data store for queues, counters, or business state.

When Redis is a **cache**, read routing can shift gradually while budgeting cache-miss load against the source. When it stores **authoritative coordination/business state**, cutover carries higher risk:

- Absolute TTL or remaining lifetime must match policy.
- Keyspace/slot routing and hot keys.
- Persistence, replication, and failover semantics.
- Lock owners/leases and fencing of stale workers.
- In-flight commands and pipelining.
- Idempotency keys, session invalidations, and token revocations.
- Redis ACLs and network permissions.

**Moving a Redis lock key to a new instance does not automatically stop an old worker from executing side effects.** Downstream databases guarded by locks need fencing tokens or invariant enforcement; otherwise a paused worker can still write after losing its lease.

## 47. Search Indexes and Caches: Reads Can Cut Over Independently, Writes Usually Cannot

OpenSearch/Elasticsearch indexes and caches are typically **derived read models**, not authoritative writers for Orders or Inventory.

You can:

1. Build index B from snapshot A.
2. Replay CDC while preserving tombstones and deletes.
3. Run shadow search queries and compare results, scores, and sorts under suitable rules.
4. Verify freshness watermarks and index mappings.
5. Gradually shift read aliases/routers via canary.
6. Retire the old index per retention policy after a safe window.

Scores and rankings can legitimately differ across engine or index versions; do not always enforce byte-exact result equality. Validate semantic requirements: required docs, tenant isolation, deletions, pagination, freshness, and p99. Never use eventual search indexes to allocate stock or confirm payments.

## 48. Security and Operational Permissions During Cutover

A cutover can fail security even when latency and counts look spotless:

- B receives a broader service account than A.
- New query paths omit the tenant filter.
- Legacy services retain superuser credentials on A.
- Temporary debugging firewall rules on B remain open.
- CDC connectors read records outside migration scope.
- Backfill artifacts or logs leak PII, secrets, or tokens.
- Backup/restore KMS keys fail in the target region.
- Audit logs miss owner epochs or write revocations.
- Unapproved failbacks execute ad hoc.

Cutover gates must include **security acceptance**: RBAC/tenant isolation, TLS/certificate validation, network routes, credential lifecycles, access auditing, and privacy-delete propagation. Never disable authentication just to dodge downtime.

## 49. Java: An Epoch Write Gate Is Only Part of Fencing

Illustrative contract:

~~~java
public record WriteAuthority(
        String scope, String owner, long epoch) {}

public record WriteIntent(
        String scope, String operationId,
        String expectedVersion, byte[] payload) {}

public record CommitOutcome(
        String operationId, String status, String objectId) {}

public interface AuthorityRegistry {
    WriteAuthority current(String scope) throws Exception;
}

public interface ConditionalOrderWriter {
    CommitOutcome commitWithEnforcedEpoch(
        WriteIntent intent, long requiredEpoch) throws Exception;
}

public final class CutoverAwareOrderService {
    private final AuthorityRegistry registry;
    private final ConditionalOrderWriter targetWriter;

    public CutoverAwareOrderService(
            AuthorityRegistry registry,
            ConditionalOrderWriter targetWriter) {
        this.registry = registry;
        this.targetWriter = targetWriter;
    }

    public CommitOutcome writeToB(WriteIntent intent)
            throws Exception {
        WriteAuthority authority = registry.current(intent.scope());
        if (!"B".equals(authority.owner())) {
            throw new IllegalStateException(
                "Target B is not authoritative");
        }
        // Real fencing must happen atomically at a trusted
        // commit boundary; this precheck alone is not enough.
        return targetWriter.commitWithEnforcedEpoch(
            intent, authority.epoch());
    }
}
~~~

**This illustrates a contract, not a turnkey production implementation.** Reading the owner and then writing has an inherent race window. `commitWithEnforcedEpoch` must genuinely enforce authority at storage or a trusted gateway; when two independent databases share no atomic authority, a separate freeze/drain/revoke protocol is required. `operationId` also requires an idempotency ledger so retries cannot trigger duplicate effects.

## 50. Change Manifest for a Single Handoff

~~~yaml
changeId: CHG-533-EXAMPLE
scope:
  type: tenant-batch
  ids: [t01, t02]
source: A
target: B
phase: CATCH_UP
epochBefore: 41
epochAfter: 42
sourceBarrier:
  shard-a: "position-101"
  shard-b: "position-230"
requirements:
  noUnresolvedCdcGap: true
  targetAppliedThroughBarrier: true
  oldWriterFenced: true
  criticalBusinessMismatches: 0
  readYourWritesProbe: required
  securityAndDeletionProbe: required
readCanaryPercent: 1
recovery:
  beforeActivation: abort-to-A
  afterActivation: roll-forward-or-reverse-handoff
owners: [application, database, oncall]
~~~

This is a **change-record template**, not a product configuration file. Production requires durable state transitions, validation, mutual exclusion against concurrent changes, permissions, auditing, rollback signoffs, and crash recovery if orchestration halts mid-flight.

## 51. Dashboard for the Cutover Window

| Panel | Signals |
|---|---|
| Users | Rate, p95/p99, errors, business success/unknown |
| Read routing | A/B request distribution by endpoint and client version |
| Write owner | Owner, epoch, rejected stale-writer attempts |
| Source A | Post-freeze writes/s, active operations, connections |
| Target B | Committed writes, conditional conflicts, errors |
| CDC | Source/captured/published/applied position per shard |
| Completeness | Backfill ranges, DLQ, reconciled keys/mismatches |
| Freshness | Read-your-writes failures, data age/version |
| Integrity | Oversells, duplicate intents, invalid transitions |
| Infrastructure | Quorum, disk, CPU, cache, pool wait, hot partitions |
| Security | Authorization denials, TLS, privacy suppression |
| Recovery | Backup age, barriers, reverse-path readiness |

Maintain **identical scope and time windows** when comparing A and B. Clean p99 at 1% canary does not prove resilience at 100% traffic. Annotate timelines with freeze, barrier, fence, owner switch, canary steps, and rollout versions.

## 52. Rehearsable Cutover Runbook

**Preparation**

1. Finalize scope, invariants, business RPO/RTO, and downtime budget.
2. Confirm approvals, on-call coverage, stop authority, and recovery plans.
3. Verify B's schemas, indexes, permissions, secrets, and backups.
4. Verify backfill, CDC ordering/coverage, and client inventory.
5. Deploy dashboards, synthetic probes, and fencing mechanisms.

**Shadow and Go/No-Go**

6. Run shadow reads; compare correctness, lag, and latency by version.
7. Reconcile tombstones/privacy suppressions, DLQs, and hot partitions.
8. Validate capacity and performance against representative traffic.
9. Record exact pre-activation rollback procedure.
10. Record owned GO/NO-GO decision.

**Switching Writers**

11. Close write admission across API, worker, and admin paths.
12. Drain in-flight work and account for `UNKNOWN` outcomes.
13. Capture stable source barrier per supported protocol.
14. Confirm B durably applied through the barrier and invariant checks pass.
15. Fence old writer A; verify stale requests are rejected.
16. Switch owner/epoch to B via authoritative mechanism.
17. Enable writes on B and probe conditional/idempotent operations.

**Switching Reads and Post-Cutover**

18. Ramp reads gradually according to consistency contracts.
19. Monitor p99, errors, freshness, privacy, and business outcomes.
20. If guardrails breach, pause/contain—**never blindly fail writes back to A**.
21. Verify all write-capable clients migrated; retain A for recovery.
22. Declare COMPLETE only after the full acceptance window elapses.
23. Update backups/DR, routing configs, IAM, audits, and runbooks.

The order of barrier, fence, and owner transition may vary depending on the engine's point of enforcement. Production runbooks must be tailored and rehearsed rather than copied blindly from conceptual templates.

## 53. Phase-Based Failure Matrix

| Incident | Phase | Response |
|---|---|---|
| B missing partition | PREPARE | Halt, backfill/repair |
| CDC gap / expired retention | CATCH_UP | Do not declare caught up; reseed |
| A commits past barrier | FREEZE/FENCE | Halt, fix fencing, reconcile |
| Old worker still writing to A | Post-switch | Contain, assess split brain |
| B missing idempotency state | Activation | Pause affected intents, reconcile |
| Stale reads on B | READ_CANARY | Disable offending read route, inspect watermarks |
| Very high p99 on B | VERIFY | Shed load / roll forward; avoid blind rollback |
| Cross-tenant read | Any | Stop/contain immediately, fix policy |
| KMS/backup unavailable | Preflight | NO-GO until recovery is ready |
| Lost B write ACK | Post-activation | Ledger/outcome reconciliation |
| Control plane crash | Handoff | Maintain safe no-writer / stable owner state |
| Both clusters commit concurrently | Post-switch | Fence/contain, audit, repair |

What drives recovery is **phase, source of truth, and acknowledged writes**, not merely whichever metric looks red.

## 54. Fault Injection and Chaos Rehearsal

In isolated staging environments, test:

1. Killing a backfill worker after writing data but before saving checkpoints.
2. Inducing CDC lag and log retention gaps.
3. Replaying duplicate and out-of-order updates for a business key.
4. Leaving a stale app holding an open connection to A.
5. Committing a write while dropping its ACK.
6. Crashing the control plane mid-epoch transition.
7. Evolving B's schema while old workers emit legacy payloads.
8. Spiking B's read p99 during canary.
9. Injecting a delete/privacy event mid-backfill.
10. Attempting a worker write after admission freeze.
11. Colliding two concurrent migration scopes.
12. Crashing after business commit before outbox dispatch.

Tests must prove **single-writer authority, zero loss of acknowledged outcomes, intact tenant/privacy boundaries, and executable recovery paths**; merely seeing "all pods Running" is nowhere near enough.

## 55. Incident A — Both Clusters Accept Writes After Cutover

Scenario:

~~~text
10:00 owner registry says B, epoch=42.
10:01 new pods write only B.
10:02 old worker commits O3001 to A.
10:03 B commits a different update to O3001.
10:04 reconciliation detects divergent records.
~~~

Never pick whichever has the newest `updatedAt`, enable blind bidirectional sync, or delete one copy arbitrarily. Instead:

1. **Contain:** stop old writers and verify fencing.
2. **Preserve:** retain audits, operation IDs, versions, and source logs.
3. **Scope:** find all post-barrier writes on both A and B.
4. **Classify:** committed/unknown/rejected outcomes and duplicate side effects.
5. **Resolve:** determine the valid state via invariants, not wall clocks alone.
6. **Repair:** run idempotent replay or compensation per domain policy.
7. **Verify:** zero lost acknowledged Orders, zero oversells, zero PII exposure.
8. **Prevent:** enforce commit-boundary fencing and fault tests.

**Split brain is a correctness failure** that may require pausing affected writes even while p99 looks healthy.

## 56. Incident B — B Returns 404 Immediately After a Successful POST

~~~text
10:00:00 POST commits O1 on A; response 201.
10:00:01 GET routed to B.
10:00:01 B has not applied O1.
10:00:01 Client sees false 404.
~~~

Hypotheses: CDC lag, missing partition, premature read routing, unrefreshed index, wrong key transformation, buggy tenant filter, or missing session watermark.

Resolution: keep GETs on the authoritative owner; read from B only once `version >= commit token`; enforce bounded wait or explicit pending/error handling per contract; fix missing CDC/index paths before widening canary. Do not cache false 404s long-term or let clients create duplicate Orders due to missed reads.

## 57. Incident C — CDC Lag Cannot Catch Up

Assumptions:

~~~text
Source new writes:     8,000 events/s
Target apply capacity: 6,500 events/s
Current backlog:      1,800,000 events
~~~

At those rates, backlog **grows by ~1,500 events/s**. Once source writes stop, the lower bound to clear the existing backlog at 6,500 events/s is roughly **277 seconds**, before accounting for retries, partition skew, and reconciliation.

Actions:

1. Measure per-partition apply throughput, lag, and DLQs.
2. Check capacity throttling, hot keys, index builds, and CPU/I/O.
3. Throttle backfill jobs competing against CDC.
4. Increase parallelism only when per-key ordering stays intact.
5. Extend log retention/archival as supported by the engine.
6. Consider a bounded write freeze so source position stabilizes.
7. Calculate the drain window from measured apply throughput.
8. Enforce NO-GO if log gaps or missing events occurred.

"Consumer is running" does not prove it is converging toward the cutover barrier.

## 58. Incident D — Write Timeout Right at the Cutover Boundary

~~~text
Client sends reservation with idempotencyKey K.
A commits reservation.
ACK lost, client sees timeout.
Cutover to B.
Client retries K at B.
~~~

If K's ledger entry is missing on B, the app may allocate a second reservation or emit duplicate external side effects.

Design:

- Use stable intent IDs/fingerprints and an outcome ledger.
- Migrate ledgers/outboxes alongside business state.
- On retry, never create a new intent if K already committed.
- Use storage-enforced conditional state transitions.
- Route `UNKNOWN` outcomes into an owned, deadline-bound reconciliation workflow.
- Pass stable external payment references rather than regenerating new IDs.
- Distinguish transient network retries from genuine business conflicts.

**A successful cutover must protect in-flight requests whose ACKs were lost**, not only documents sitting neatly at a checkpoint.

## 59. Exercise A — Designing Writer Handoff for an Ordering System

Context:

~~~text
A receives 5,000 writes/s.
B backfill complete.
CDC lag ranges from 2 to 20 seconds.
API has 20 pods and 6 background workers.
Some writes use conditional stock updates.
A and B are independent NoSQL clusters.
Business accepts at most 60 seconds write downtime.
~~~

Tasks:

1. Define A/B authority in each phase.
2. Inventory all writers beyond the HTTP API.
3. Design a barrier accounting for the 6 running workers.
4. Identify ledger/idempotency state that must migrate.
5. Specify freeze/drain and unknown-outcome policies.
6. Explain why changing connection strings is insufficient.
7. Design supported fencing or write-shutdown mechanisms.
8. Justify the ordering of barrier–fence–owner switch.
9. Given 20-second CDC lag, which metrics predict whether the 60-second window holds?
10. Specify verification probes for writer B.
11. If B commits 100 new writes and read p99 degrades, how do you recover/roll back?
12. Write at least five NO-GO criteria.

## 60. Exercise B — Consistency-Driven Read Routing

Endpoints:

~~~text
POST /orders            creates order, returns 201.
GET  /orders/{id}       users expect immediate result.
GET  /catalog           accepts staleness <= 15 seconds.
GET  /inventory/final   must not oversell.
GET  /search            eventual index.
GET  /admin/export      sensitive multi-tenant data.
~~~

Questions:

1. Which endpoints can move reads to B while A still writes?
2. Which endpoints require authoritative reads or version tokens?
3. Define policies when CDC lag is 8 seconds vs. 30 seconds.
4. Design shadow-read metrics and a sampling plan.
5. If GET returns 404 on B while A holds the record, what class of bug/state is it?
6. Which caches/indexes can still be stale even when CDC lag is low?
7. Where must tenant boundaries be enforced?
8. When search scores/rankings legitimately shift, what criteria compare equivalence?
9. After B becomes writer, when is read fallback to A permissible?
10. Select dashboard SLIs and stop conditions.

## 61. Exercise C — GO / NO-GO Decision

Observations:

| Signal | Observation |
|---|---|
| Backfill key ranges | 100% |
| CDC partitions applied past barrier | 17/18 |
| Unresolved DLQ records | 3 |
| Business inventory mismatch | 0 |
| Tenant authorization test | Pass |
| Shadow read mismatch | 0.03%, uncategorized |
| API p99 canary | 280 ms |
| API p99 SLO | 350 ms |
| Free disk on B | 23% |
| Old worker write path revoked | Unconfirmed |
| Restore drill on B | Pass |
| Change owner/on-call | Ready |

Questions:

1. Can you issue GO right now? Why or why not?
2. Identify hard blockers, soft warnings, and missing evidence.
3. Under what conditions could a 0.03% mismatch be acceptable?
4. Why is 17/18 partitions insufficient for the full scope?
5. Which risks does passing canary p99 mitigate, and which remain unaddressed?
6. How do you prove old workers are fenced?
7. Outline remediation steps and preflight re-check conditions.
8. If free disk drops rapidly, should rollout pacing adjust?
9. Who signs the GO/NO-GO decision and what audit records are saved?
10. If a bug emerges after B goes active, when is failback viable?

**Hint:** When one partition has not crossed the barrier and old writers remain unfenced, never activate B as cluster-wide writer just because throughput and p99 look great.

## 62. Common Misconceptions

| Misconception | Why It Fails | Right Approach |
|---|---|---|
| "100% backfill means cutover is done" | Recent writes and deletes may be missing | CDC + barrier + reconcile |
| "Both clusters online equals HA" | Risks dual authority | Fencing / single writer |
| "DNS switch fences the old writer" | Connection pools, caches, persistent sockets | Commit-boundary enforcement |
| "Lease timeout stops stale workers" | GC/network pauses let old workers resume | Fencing tokens |
| "Dual write always beats CDC" | Partial commits and ordering bugs | Single authority + durable sync |
| "Lag=0 means data matches" | Missing partitions or skipped DLQs | Coverage + applied watermarks |
| "Equal counts are enough" | Versions, deletions, and PII can differ | Key/invariant reconciliation |
| "Every GET can read eventually" | Violates read-your-writes or access rights | Per-operation read contracts |
| "Fast canary means fast production" | Different traffic mixes and concurrency | Representative load/SLIs |
| "POST timeout means definitely uncommitted" | ACK may simply have been lost | Idempotency/outcome ledgers |
| "Post-cutover we can always switch writes back to A" | Loses B-only acknowledged writes | Reverse sync / roll forward |
| "Reading fallback from A is always safe" | A can serve stale state | Owner/version/freshness checks |
| "Client-side epoch check suffices" | Check-then-commit race condition | Commit-boundary enforcement |
| "Wall-clock timestamps establish order" | Clock skew and reordering | Source commit positions/versions |
| "CDC is globally ordered across clusters" | Many streams order per partition only | Per-partition barriers/cuts |
| "Deletes don't need replay" | Backfill can resurrect deleted data | Tombstones and suppression |
| "Same index name means same queries" | Planners, collations, and types differ | Query-semantics validation |
| "Correct data on B means correct permissions" | IAM/RBAC rules are independent | Security acceptance checks |
| "Pods Ready means safe cutover" | Old workers, CDC, and quorum still matter | Multi-layer gates |
| "On errors, enable writes on both A and B" | Split brain destroys invariants | Safe owner or no-writer state |
| "GO/NO-GO is operator gut feeling" | Lacks verifiable evidence | Measurable acceptance contracts |
| "Lower consistency to stop timeouts" | Breaks correctness guarantees | Protect business invariants |

## 63. Self-Check Questions

1. How do backfill, application deployment, and cutover differ?
2. How do source of truth and write authority differ from server hostnames?
3. Does single-writer mean only one OS process may run?
4. Why do two independent clusters accepting writes simultaneously cause split brain?
5. How does a fencing epoch differ from a lease timer?
6. What race condition occurs when checking epochs only on the client before writing?
7. How can direct dual writes partially commit?
8. How do captured, published, and applied CDC watermarks differ?
9. What conditions define a stable source barrier?
10. Why does log retention limit cutover safety?
11. How can an in-flight write commit after a routing switch?
12. How must unknown write outcomes be handled before retrying?
13. Must the idempotency ledger sit inside migration scope?
14. Why must tombstones and TTLs synchronize accurately?
15. Where do matching counts fail to prove data equivalence?
16. What does comparing two databases at the same logical cutoff accomplish?
17. When is independent per-tenant or per-key cutover valid?
18. How do shadow reads differ from canary reads?
19. What routing, tokens, or version checks enforce read-your-writes?
20. Why can reads on B return false 404s?
21. Can DNS TTL revocation fence old writers?
22. How does freezing admission differ from draining in-flight writes?
23. Which phases should a cutover state machine record?
24. What evidence proves A is genuinely fenced?
25. Which business, DB, SLO, and security evidence does a GO/NO-GO gate need?
26. Why is lag=0 insufficient for GO?
27. How does pre-activation rollback differ from post-activation rollback?
28. Does reverse CDC automatically guarantee safe failback?
29. When is rolling forward safer than reverting to A?
30. Under what conditions is read fallback to A safe once B writes?
31. How does MongoDB replica election differ from cluster-to-cluster migration?
32. Does a Cassandra consistency level establish a global cutover fence?
33. Do DynamoDB Streams replace backups and PITR?
34. Why do Redis locks still require downstream fencing?
35. Can search index aliases cut over independently of the transactional source?
36. Which tests detect security regressions on target B?
37. Why do cutover dashboards need scope and epoch dimensions?
38. What incidents can forgotten background workers cause?
39. If CDC covers 17/18 partitions, is the whole scope ready?
40. What defines COMPLETE, and who holds signoff authority?

## 64. Summary: Transferring Authority, Not Merely Connections

Migrating a NoSQL store from A to B must simultaneously protect **a single authoritative writer**, **consistency-aligned read routing**, and **completeness of data and business outcomes**. Backfills, CDC, connection strings, and canaries are supporting tools—not substitutes for a formal handoff protocol. Every write acknowledged on A must converge or reconcile before B takes ownership; every write acknowledged on B must be preserved when evaluating failback.

Practical cycle:

~~~text
1. Define business invariants, scope, SLOs, and RPO/RTO.
2. Inventory all writers, readers, workers, secrets, and routes.
3. Build B with full schemas, indexes, security, and backups.
4. Run backfill + CDC with checkpoints, tombstones, and version rules.
5. Run shadow reads and reconcile at the same logical cutoff.
6. Verify capacity, query correctness, and go/no-go evidence.
7. Freeze admission, drain in-flight work, and reconcile unknown outcomes.
8. Capture the source barrier; verify B durably applies through it.
9. Fence A and transfer owner/epoch to B.
10. Enable writes on B and probe conditional/idempotent operations.
11. Shift read traffic per operation consistency contracts.
12. Monitor p99, business invariants, privacy, and stale routes.
13. On failure, choose abort/contain/roll-forward/reverse-handoff per phase.
14. Record audit trails, update backup/DR, and safely decommission old paths.
~~~

**Core takeaway:** *Declare cutover successful only with proof that no old writer can commit out of turn, every acknowledged business outcome remains intact, and read and recovery paths meet their contracts with users.*
