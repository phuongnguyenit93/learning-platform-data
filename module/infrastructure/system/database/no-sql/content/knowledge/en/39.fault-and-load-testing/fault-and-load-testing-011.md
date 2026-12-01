# Evaluating Convergence, Lost Updates, and Invariants After Fault Recovery

A distributed NoSQL system may experience a network partition, lose connectivity to a replica, switch leaders, or stall a CDC consumer. Once the fault heals, nodes come back online and gradually sync their data. However, **identical data does not mean correct data**. If two users independently increment a counter from 0 to 1 across two isolated partitions, a system using last-write-wins (LWW) picks one snapshot during reconciliation. Afterward all replicas hold the value 1, even though two independent increments were acknowledged as successful.

For a booking application, this distinction is critical: two bookings may both confirm for a single remaining room; a payment may be captured while the booking vanishes; a canceled order may resurrect; search may keep displaying sold-out rooms; or client retries may apply a business effect twice. A system can **converge to an invalid state** while availability dashboards stay green.

This lesson belongs to the **Fault and Load Testing** chapter in the **NoSQL Database** module. It guides how to design post-recovery checks after network partitions, failovers, or backlogs: defining scoped convergence, separating lost updates from stale reads, reconciling acknowledged intents, measuring time-to-converge, verifying invariants across records and stores, running controlled fault injection, and issuing evidence-backed verdicts. A Java 17 program directly simulates **LWW converging while losing an update**, contrasted with a single authority using CAS and idempotency.

> **Core principle:** Never declare "recovery succeeded" merely because replicas are online, nodes return matching values, or API error rates dropped. You must prove that **operations meant to survive are still present**, **invalid operations were not applied**, and **business invariants hold post-recovery**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish connectivity recovery, availability, replication convergence, and business correctness.
2. Specify cutoffs, keyspaces, replica/partition scopes, and read consistency for comparisons.
3. Distinguish **safety** from **liveness** properties.
4. Recognize lost updates via LWW, blind overwrites, failovers, CDC gaps, and retries.
5. Understand preconditions for CAS, conditional writes, quorums, and CRDTs.
6. Capture operation histories covering `SUCCESS`, `REJECTED`, `ABORTED`, and `UNKNOWN`.
7. Design fault injections and concurrent same-key workloads.
8. Measure replication lag, CDC backlogs, repair throughput, and time-to-converge.
9. Verify invariants across inventory, payments, versions, deletes, and tenant isolation.
10. Issue `PASS`/`FAIL`/`INDETERMINATE` verdicts backed by investigation runbooks.

## 2. Running Example: Bookings Across Three Failure Zones

Suppose:

~~~text
                         Booking API
                        /     |     \
                     Zone A  Zone B  Zone C
                       |      |      |
                     DB A   DB B   DB C
                        \     |     /
                         Replication
                              |
                             CDC
                              |
                         Search index
~~~

At 10:00, a partition prevents two groups of nodes from communicating. During the fault, writes may be accepted, blocked, or fail depending on quorum/leader status and consistency contracts. At 10:05, the network heals and replicas start catching up. Search may still lag behind.

Separate the questions:

- **Is the network fault over?**
- **Does the write API meet its SLO again?**
- **Have replicas reached the same commit position?**
- **Did any ACKed write disappear after healing?**
- **If conflicts occurred, were they resolved per business rules?**
- **Are payments, bookings, and inventory still consistent?**

"Cluster healthy 3/3" answers none of the remaining questions.

## 3. Four Recovery Milestones

~~~text
t0  Network/node fault active
       |
t1  Fault healed; connectivity restored
       |
t2  User-facing APIs satisfy latency/error SLO
       |
t3  Relevant replicas/projections caught up
       |
t4  Business reconciliation completed
~~~

| Milestone | What It Proves | What It Does Not Prove |
|---|---|---|
| `t1` | Nodes can communicate again | Replicas may still lag |
| `t2` | API is serving within SLO | Updates may still be missing |
| `t3` | Data converged up to cutoff | Converged value may be wrong |
| `t4` | Invariants and accepted effects verified | Ongoing drift still needs monitoring |

Depending on the system, `t2` can happen before `t3`; `t4` requires independent reconciliation. **Never stop testing at `t1`.**

## 4. Safety and Liveness

Two classes of requirements:

- **Safety:** bad things never happen. For example, a room with capacity=1 never gets two confirmed bookings; one payment intent never charges twice.
- **Liveness:** once operating conditions permit, required work eventually finishes. For example, replicas catch up, backlogs drain, and consumers process missing events.

A system may preserve safety by rejecting writes when quorum is lost, trading off availability. A system allowing local writes in multiple zones keeps serving yet must resolve conflicts. **Tests must specify each operation's exact contract** rather than demanding every write succeed under any partition.

## 5. Defining Convergence at a Consistent Cutoff

For replicas \(R_1, R_2,\ldots,R_n\) hosting a logical keyspace and the set of valid operations up to cutoff \(W\):

\[
State(R_i,W)=State(R_j,W)
\]

across all replica pairs in scope.

This defines logical convergence; running two ad hoc reads at different times and comparing directly is not enough. Specify:

- **Keyspace:** tenants, entity types, partitions, shards.
- **Cutoff:** commit positions, versions, or vector watermarks.
- **Read semantics:** primary/quorum/linearizable/eventual/snapshot.
- **Equivalence:** which fields must match, TTL/deletes, and schema mappings.
- **Conflict policy:** LWW, CAS, merge, or application resolution.
- **Liveness condition:** is the workload quiescent or still accepting writes?

Two replicas returning the same value on one read does not prove the entire cluster has converged.

## 6. Eventual Consistency Promises No Fixed Second Count

In eventually consistent systems, once updates stop and anti-entropy/repair runs under design assumptions, replicas eventually converge. **No fixed convergence deadline follows from the name alone.**

An application-defined SLO might look like:

~~~text
After fault heals:
  99% eligible source changes visible in search < 10s
  replica repair backlog drained within 20 minutes
  zero critical records unresolved at cutoff
~~~

Test these targets under real load; they are not built-in defaults of any NoSQL engine. If one critical key never catches up, a high percentile still fails correctness.

## 7. Quiescence vs. Continuously Writing Workloads

In a first lab:

~~~text
Seed → Write → Inject fault → Concurrent writes
     → Heal → Stop new writes → Await catch-up
     → Compare replicas and business invariants
~~~

Once writers stop, the finite operation set is straightforward to reconcile. That is a **quiescent test**.

In production, writes rarely stop. You therefore need snapshot/commit cutoffs and **per-partition applied watermarks**, excluding post-cutoff events from the comparison. Under continuous writes, two reads seconds apart need not show identical state.

## 8. Commit Position Is Not Wall-Clock Time

Example:

~~~text
businessTime       10:00:00
sourceCommitTime   10:00:03
cdcObservedTime    10:00:05
targetAppliedTime  10:00:07
queryVisibleTime   10:00:08
~~~

Business `createdAt` can differ from commit order. Client clock skew can break causal ordering in timestamps.

Prefer:

- Source commit sequences / CDC resume positions where guaranteed.
- Monotonic aggregate versions issued by the authority.
- Vector positions for multi-partition streams.
- Monotonic clocks for elapsed durations inside a process.
- UTC timestamps for correlation, noting clock skew explicitly.

## 9. Vector Watermarks

Suppose a source has three partitions:

~~~text
Required cutoff:
  P0=100, P1=200, P2=300

Target applied:
  P0=120, P1=199, P2=350
~~~

The target **has not caught up** because `P1` is short by one event. Never look at the maximum offset `350` and assume all partitions are synced.

Check further:

- Were offsets recorded after **durable apply**, not just message receipt?
- Are there gaps or unsubscribed partitions?
- How do consumers handle duplicate or out-of-order events?
- Is there a gap where the snapshot watermark meets CDC?
- Were poison events in the DLQ handled or silently skipped?

Not every provider uses numeric offsets like this example; apply your exact stream's semantics.

## 10. Stale Reads Differ from Lost Updates

~~~text
Replica A: version=9
Replica B: version=8
~~~

If `B` is catching up and eventual reads are permitted, this may be a **temporary stale read**, not permanent data loss.

Conversely:

~~~text
Replica A: count=1
Replica B: count=1
ACKed unique increments: 2
~~~

The system converged, yet one increment was lost.

**Only after reading at the proper cutoff/consistency contract and reconciling operation IDs can you conclude either way.**

## 11. Lost Updates: Common Causes

| Mechanism | Example | How to Detect |
|---|---|---|
| Read-modify-write race | Two clients read v7 and both write v8 | Version/CAS history |
| LWW conflict | Two regions ACK two values | Conflict/intent logs |
| Failover rollback | Write ACKed at insufficient durability | Election/write concern |
| CDC gap | Committed event missing at target | Per-partition watermarks/diffs |
| Out-of-order apply | Event v7 beats v9 | Version guard |
| Blind restore | Snapshot v7 overwrites live v9 | Conditional repair manifest |
| Delete resurrection | Old replica pushes deleted record | Tombstone/TTL audit |
| Duplicate retry | One business intent applied twice | Idempotency key |

Do not automatically call every anomaly a database bug. A database may obey its LWW contract faithfully while that contract fails a requirement to preserve every incremental business effect.

## 12. Example: LWW Converges Yet Loses an Increment

Two replicas both start at `counter=0`. During a partition:

~~~text
Replica A:
  req-A reads 0 → writes 1 → ACK

Replica B:
  req-B reads 0 → writes 1 → ACK

After heal:
  LWW chooses B's snapshot
  both replicas store count=1
~~~

Conclusion:

~~~text
Converged state?        YES
ACKed distinct intents? 2
Required increment sum? 2
Final stored count?     1
Business correctness?   FAIL
~~~

If the app treats this as a register with LWW semantics, dropping one concurrent value matches the API. Yet if clients expect both independent increments **to be preserved**, the business contract is violated. **Convergence and intent preservation are two separate assertions.**

## 13. LWW and Clock Skew

Suppose Region A's clock runs ahead:

~~~text
Region A timestamp 10:05:10 → write X
Region B timestamp 10:05:03 → write Y later in real time
~~~

If conflict resolution picks the largest client-supplied timestamp, `X` beats `Y` even though `Y` occurred later in real time.

Questions:

- Are timestamps generated by server or client?
- Does the engine use hybrid logical clocks or causal metadata?
- On equal timestamps, what is the tie-breaker?
- Are two updates concurrent or causally ordered?
- Should users or domain logic merge field-by-field?

Never assume "last writer" means "most recent business action."

## 14. CAS, Optimistic Concurrency, and Limits

Pattern:

~~~text
Read version 7
Compute updated state
Write IF current.version == 7

Success → version 8
Conflict → re-read and re-evaluate
~~~

Authority-side CAS prevents one writer from silently overwriting another's update. However:

- Check and mutation must form **one atomic database operation**.
- Every participating writer must follow the protocol.
- Single-document CAS does not span multiple documents transactionally.
- CAS executed independently in **two regions** can still conflict after replication if local writes are allowed.
- A timeout can mean `UNKNOWN`, not automatically rejected.

## 15. CRDTs and Mergeable Operations

In a grow-only counter (G-Counter), each replica tracks its own slot:

~~~text
A component = 3
B component = 4

Merge: component-wise maximum
Read: 3 + 4 = 7
~~~

Merges must be **associative, commutative, and idempotent**. Never naively add two total counters together, or already-replicated events double-count.

### Business Boundaries

A G-Counter preserves increments and converges, yet cannot prevent **overselling** against a hard `capacity=1` cap. Two regions can both grant one local booking. Enforcing hard limits requires authority, quorums, escrow quotas, or another protocol.

## 16. Vector Versions and Causal Conflicts

Some designs carry causal metadata:

~~~text
Version A: [zoneA:4, zoneB:2]
Version B: [zoneA:3, zoneB:3]
~~~

Neither vector strictly dominates the other, indicating concurrent updates. Instead of picking a winner by clock, the system can surface the conflict for domain merging.

Do not assume every NoSQL store provides vector clocks. A scalar aggregate version suffices for single-authority keys; vector metadata helps only when the data model and API support it.

## 17. Deletes and Data Resurrection

~~~text
10:00 Replica A holds voucher V1
10:01 Replica B receives DELETE V1
10:02 Network heals
10:03 Replica A streams old V1
~~~

Systems must honor deletion, tombstone, and TTL semantics so deleted records never reappear unexpectedly.

Risks:

- Tombstones purged earlier than the repair window.
- A replica staying offline too long.
- Old backup restored with unconditional overwrites.
- Delete event missing from CDC.
- TTL expiration skewed by clock drift.
- Uninvalidated caches.

If data must stay deleted for privacy or retention compliance, **resurrection is a business failure even if all replicas converged**.

## 18. After Healing, Much Work Remains

~~~text
Network healed
  |
  +→ leader/quorum stabilization
  +→ pending replication delivery
  +→ repair/stream missing segments
  +→ conflict resolution
  +→ compaction/tombstone reconciliation
  +→ CDC/search/cache catch-up
  +→ accepted intent reconciliation
  +→ business invariant verification
~~~

Not every engine implements hinted handoff, Merkle repair, or transaction logs alike. A node reporting `UP` does not mean all of these phases finished.

## 19. Backlogs and Drain Rates

Suppose:

~~~text
Backlog after fault:       600,000 events
New writes arriving:        1,000 events/s
Consumer apply capacity:    1,200 events/s
~~~

\[
NetDrainRate=1200-1000=200\;\mathrm{events/s}
\]

\[
DrainTime=\frac{600000}{200}
=3000\;\mathrm{s}=50\;\mathrm{minutes}
\]

If the consumer processes only 900 events/s against 1,000/s arriving, the backlog **keeps growing** after healing. These calculations assume steady rates, uniform event costs, and zero retries/poison events.

**Sustained apply throughput—not brief burst throughput—governs catch-up.**

## 20. Recovery Capacity and SLO Impact

Streaming 1 TiB over two hours:

\[
RequiredRate\approx\frac{1024\times1024\;\mathrm{MiB}}{7200\;\mathrm{s}}
\approx146\;\mathrm{MiB/s}
\]

Roughly 1.22 Gbps of payload before protocol overhead, disk read/write amplification, and live client requests.

During repair:

- Disk IOPS and bandwidth rise.
- CPU for compression, checksums, and serialization climbs.
- Network congestion can occur.
- Hot caches get evicted from RAM.
- Foreground p95/p99 may degrade.

Never let repair consume every resource and break user SLOs; enforce rate limits and recovery budgets aligned with targets.

## 21. Timestamps to Record

~~~text
t_fault_start
t_heal_confirmed
t_quorum_healthy
t_api_slo_recovered
t_replica_cutoff_reached
t_search_cutoff_visible
t_business_verified
~~~

\[
TimeToReplicaConverge=
t_{\mathrm{replica\_cutoff\_reached}}
-t_{\mathrm{heal\_confirmed}}
\]

\[
TimeToBusinessRecovery=
t_{\mathrm{business\_verified}}
-t_{\mathrm{heal\_confirmed}}
\]

Measuring from another anchor (incident detection or fault start) is fine if **definitions are stated explicitly** so numbers with different starting points are never compared.

## 22. SLIs and Metrics to Monitor

| Group | Metrics / Evidence |
|---|---|
| Quorum/replicas | Membership, leader, per-replica lag |
| Repair | Pending ranges/hints/streaming bytes |
| CDC | Per-shard offsets, oldest event age, DLQ |
| Search | Source-commit-to-visible lag |
| Storage | Disk IOPS/throughput, compaction, free space |
| CPU/network | Saturation, retransmits, cross-zone throughput |
| User-facing | Request rate, p95/p99 latency, error ratio |
| Correctness | Missing/extra keys, value/version mismatches |
| Intents | ACKed, rejected, unknown, duplicate effects |
| Domain | Booking/ledger/tenant invariant violations |

A dashboard showing `lag=0` can mislead if a consumer skipped a partition or checkpointed before durable apply. Verify per-partition completeness.

## 23. Verifying Booking Invariants

For a room with `capacity=1` on a given date:

\[
\sum_{b\in Confirmed(room,date)}units(b)\le1
\]

Post-partition, you could end up with:

~~~text
Region A: Booking B101 confirmed
Region B: Booking B102 confirmed
After heal: inventory register says available=0
~~~

The counter matches across all replicas while **two confirmations exist**. The oracle must inspect:

- Full room/date/tenant key.
- Booking statuses and accepted intent IDs.
- Inventory allocation records.
- Holds, expirations, and cancellations.
- Related payment and notification side effects.
- Conflict compensation if promises were made to two guests.

Never inspect a single `available` field and declare zero double-bookings.

## 24. Verifying Payments and Ledgers

Transferring 100 units:

~~~text
Debit A 100
Credit B 100
~~~

When protected by a contractual transaction/invariant:

\[
TotalDebits=TotalCredits
\]

Yet balanced totals can mask **one missing transaction and one extra transaction of the exact same amount**. Verify:

- Per-transaction ID uniqueness.
- Currency and minor-unit precision.
- Zero double captures/refunds per intent.
- Booking-to-payment reconciliation.
- Outcomes after retries and CDC duplicates.
- Authoritative external payment provider evidence.

Never take event counts as proof that all payment side effects succeeded accurately.

## 25. State Machines, Versions, and Idempotency

A booking:

~~~text
PENDING(v1) → CONFIRMED(v2) → COMPLETED(v3)
                 |
                 +→ CANCELLED(v3)
~~~

Post-fault:

- Old events must never overwrite newer versions against protocol.
- Retrying an intent must not create a second booking.
- Never re-run charges, emails, or loyalty awards if already executed.
- Valid `DELETE`s must never resurrect unexpectedly.
- A `BookingRestored` event must not be treated as a brand-new booking.

A **final state hash** cannot replace verifying operation history and external side effects.

## 26. Tenant Isolation

Two tenants can share identical display reservation IDs:

~~~text
tenant:T1/reservation:R101
tenant:T2/reservation:R101
~~~

Manifests and reconciliation must key on the **full authoritative business key**, not just `R101`. A repair script matching the wrong tenant leaks data even if naive counts and hashes still match.

Check network/access routing, CDC tenant filters, authorization, secure logs, and cross-tenant record pollution after failover.

## 27. Multi-Layer Reconciliation

~~~text
Connectivity
    |
Replica/partition watermark
    |
Exact keyset and canonical values
    |
ACKed-intent versus committed-effect history
    |
Business invariants
~~~

Matching counts is not enough:

~~~text
Source keys: A,B,C
Target keys: A,B,D
~~~

Both have `count=3`, yet `C` is missing and `D` is extra. Likewise, replicas can converge on **the same wrong record**. Check identities, values, and domain rules together.

## 28. Canonical Comparison and Bucket Hashes

To compare replicas and targets:

- Include full key and tenant.
- Canonicalize logical fields (not raw JSON strings).
- Preserve numeric precision, units, and `null`/missing semantics.
- Normalize instants/timezones per contract.
- Do not sort arrays when element order carries meaning.
- Compare versions, TTLs, and tombstones.
- Never log PII/secrets to debug hash mismatches.

For large datasets, bucket by `hash(fullBusinessKey) mod N`, computing exact counts and deterministic digests over sorted key/value pairs, then drill into mismatched buckets. A simple XOR hash is unsafe because duplicates cancel out.

**Hash equality does not prove business correctness**—it only verifies the chosen representation matches.

## 29. Recording Operation History

~~~json
{
  "runId": "fault-561",
  "operationId": "op-101",
  "intentId": "reserve-B101",
  "clientId": "writer-A",
  "fullKey": "T1/R1/2026-11-20",
  "kind": "RESERVE",
  "invokedAtMonoNs": 1000000,
  "completedAtMonoNs": 2400000,
  "result": "SUCCESS",
  "reportedVersion": 8,
  "faultPhase": "partition-active"
}
~~~

A timed-out request:

~~~json
{
  "operationId": "op-102",
  "intentId": "reserve-B102",
  "result": "UNKNOWN",
  "errorCategory": "RESPONSE_TIMEOUT"
}
~~~

Do not log only exception text. Capture invoke/complete times, read/write concerns, retry counts, region, session, and stable intent IDs per API.

## 30. `SUCCESS`, `REJECTED`, `ABORTED`, `UNKNOWN`

| Outcome | What Must Be Checked |
|---|---|
| `SUCCESS` | API confirmed per consistency/durability contract |
| `REJECTED` | Condition/validation explicitly declined |
| `ABORTED` | Transaction confirmed uncommitted |
| `UNKNOWN` | Server may have committed while response dropped |

A post-commit timeout is not an abort. If a retry uses a **different ID**, one intent can produce two effects even though each individual write was atomic.

A sound checker returns `INDETERMINATE` whenever evidence is insufficient.

## 31. Fault Injection Points Must Be Meaningful

~~~text
Client → Coordinator → Replica
   |          |            |
   |          +→ ACK       +→ Peer replication
   |
   +→ CDC consumer → Search
~~~

Faults:

1. Drop request before server receives it.
2. Reset socket while request is in flight.
3. Drop ACK after server commits.
4. Sever replica→replica link.
5. Partition between zones/regions.
6. Kill leader in an authorized lab.
7. Throttle disk/network/CPU to slow repair.
8. Pause CDC, reorder/duplicate events in test harness.

Never describe a client-side socket reset as an internal quorum partition; the two tests validate different scopes.

## 32. Fault × Correctness Matrix

| ID | Fault / Scenario | Post-Heal Oracle |
|---|---|---|
| F1 | One replica offline | Catches up to cutoff |
| F2 | Partition between zones | Quorum/authority policy holds |
| F3 | Leader crash after ACK | Durable writes survive per contract |
| F4 | ACK lost after commit | Idempotency, unknown resolution |
| F5 | Two writers read same version | Zero silent lost updates under CAS |
| F6 | Multi-region concurrent same-key writes | Conflict policy and intent preservation |
| F7 | CDC pause | Backlog drains / freshness recovers |
| F8 | Duplicate CDC delivery | Zero duplicate business effects |
| F9 | Out-of-order events | Monotonic versions |
| F10 | Delayed tombstone | Zero data resurrection |
| F11 | TTL expires during partition | Lifecycle honored |
| F12 | Repair under hot-key peak | Tail latency and convergence SLO |
| F13 | Restore old backup | Never overwrites valid newer writes |
| F14 | Search rebuild | Logical mapping and cutoff accurate |
| F15 | Cross-region routing failover | Zero split-brain bookings |
| F16 | Clock skew | Conflict resolution behaves as designed |

Always record engine, version, topology, and documented guarantees when setting expected results.

## 33. Realistic Contended Workloads

~~~text
Low contention:
  100,000 requests on 100,000 keys

High contention:
  10,000 requests on 10 keys
  with one heavily accessed key
~~~

To expose lost-update races, drive **concurrent writers on the same key** using barriers or randomized schedules, not just high aggregate QPS. Run multiple rounds, keep seeds, and log offered load, throughput, and errors.

A closed-loop load generator reduces arrival rate when the server slows down; to measure real bursts, understand open-loop vs. closed-loop pacing and avoid coordinated omission.

## 34. Three Test Phases

### Baseline

1. Record DB product/version, RF, topology, and consistency settings.
2. Seed a representative dataset with known versions.
3. Verify initial invariants.
4. Run fault-free load to capture baseline p99 and lag.
5. Verify operation history and watermark collection.

### Fault Active

1. Inject authorized, bounded faults.
2. Keep concurrent reads and writes running per policy.
3. Log `SUCCESS`/`REJECTED`/`UNKNOWN`.
4. Capture quorum, leader, CDC, and lag telemetry.
5. Never silently discard timed-out requests.

### Heal / Verify

1. Remove fault and verify genuine healing.
2. Quiesce test scope or establish a common watermark.
3. Wait for per-partition catch-up within the contract deadline.
4. Compare keys, values, versions, and accepted intents.
5. Run domain invariant validators.
6. Measure the recovery timeline.
7. Report `PASS`/`FAIL`/`INDETERMINATE` with evidence.

## 35. When to Declare `PASS`, `FAIL`, or `INDETERMINATE`

| Verdict | Criteria |
|---|---|
| `PASS` | All contractual assertions verified with evidence |
| `FAIL` | Evidence proves violation of documented guarantees/invariants |
| `INDETERMINATE` | Missing watermarks, unresolved critical `UNKNOWN`s, or conflicts |
| `INVALID_TEST` | Out-of-scope fault, flawed setup, or invalid oracle |

Minor lag in a historical analytics projection may be permitted by policy, whereas double charges, cross-tenant leaks, and oversells usually carry zero tolerance. Never relax pass criteria post hoc just to turn a run green.

## 36. Java 17: Simulating Convergence and Lost Updates

The lab below needs no external database. Part one simulates two independent replicas accepting increments during a partition, followed by LWW picking one snapshot. Part two shows a **single in-JVM authority** using CAS to preserve both intents and make retries idempotent.

Create `ConvergenceLostUpdateLab.java`:

~~~java
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;

public final class ConvergenceLostUpdateLab {
    record ReplicaSnapshot(
            long timestamp,
            int count,
            Set<String> acceptedIds) {}

    static ReplicaSnapshot localAccept(
            ReplicaSnapshot before,
            String requestId,
            long timestamp) {
        Set<String> ids = new HashSet<>(before.acceptedIds());
        ids.add(requestId);
        return new ReplicaSnapshot(
                timestamp,
                before.count() + 1,
                Set.copyOf(ids));
    }

    static ReplicaSnapshot mergeLww(
            ReplicaSnapshot a,
            ReplicaSnapshot b) {
        return a.timestamp() >= b.timestamp() ? a : b;
    }

    record AuthorityState(
            long version,
            int count,
            Set<String> processedIds) {}

    enum Result { APPLIED, ALREADY_APPLIED }

    static final class OneAuthority {
        private final AtomicReference<AuthorityState> state =
                new AtomicReference<>(
                        new AuthorityState(0, 0, Set.of()));

        Result increment(String requestId) {
            for (;;) {
                AuthorityState before = state.get();
                if (before.processedIds().contains(requestId)) {
                    return Result.ALREADY_APPLIED;
                }
                Set<String> ids =
                        new HashSet<>(before.processedIds());
                ids.add(requestId);
                AuthorityState after = new AuthorityState(
                        before.version() + 1,
                        before.count() + 1,
                        Set.copyOf(ids));

                if (state.compareAndSet(before, after)) {
                    return Result.APPLIED;
                }
                // Retry after reading the latest state.
            }
        }

        AuthorityState read() {
            return state.get();
        }
    }

    public static void main(String[] args)
            throws Exception {
        ReplicaSnapshot initial =
                new ReplicaSnapshot(0, 0, Set.of());

        // Simulate two independent ACKed writes during
        // a partition, both based on the old state.
        ReplicaSnapshot a =
                localAccept(initial, "req-A", 10);
        ReplicaSnapshot b =
                localAccept(initial, "req-B", 11);

        ReplicaSnapshot finalA = mergeLww(a, b);
        ReplicaSnapshot finalB = mergeLww(a, b);
        int acknowledgedUniqueIntents = 2;

        System.out.println(
                "LWW converged=" + finalA.equals(finalB));
        System.out.println(
                "LWW count=" + finalA.count());
        System.out.println(
                "LWW acceptedIntents="
                    + acknowledgedUniqueIntents);
        System.out.println(
                "LWW noLostUpdate="
                    + (finalA.count() == acknowledgedUniqueIntents));

        OneAuthority authority = new OneAuthority();
        ExecutorService pool =
                Executors.newFixedThreadPool(2);
        CountDownLatch go = new CountDownLatch(1);
        try {
            Future<Result> first = pool.submit(() -> {
                go.await();
                return authority.increment("req-A");
            });
            Future<Result> second = pool.submit(() -> {
                go.await();
                return authority.increment("req-B");
            });
            go.countDown();
            first.get();
            second.get();

            AuthorityState result = authority.read();
            System.out.println(
                    "CAS count=" + result.count());
            System.out.println(
                    "CAS uniqueIds="
                        + result.processedIds().size());
            System.out.println(
                    "CAS retry="
                        + authority.increment("req-A"));
            System.out.println(
                    "CAS noLostUpdate="
                        + (result.count() == 2
                        && result.processedIds().size() == 2));
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Compile and run:

~~~bash
javac ConvergenceLostUpdateLab.java
java ConvergenceLostUpdateLab
~~~

Illustrative output:

~~~text
LWW converged=true
LWW count=1
LWW acceptedIntents=2
LWW noLostUpdate=false
CAS count=2
CAS uniqueIds=2
CAS retry=ALREADY_APPLIED
CAS noLostUpdate=true
~~~

### Explanation

Both replicas converge to the same snapshot under LWW, yet one increment vanished from `count`. CAS on a single authority accepts both distinct intents while retrying the same ID adds nothing extra. If the domain has `capacity=1`, the authority must **reject the second intent via its predicate** rather than using an unbounded counter.

### Limitations

- This is an in-memory Java simulation, **not a distributed NoSQL engine**.
- `AtomicReference` protects one JVM only and is not durable across crashes.
- A single authority rejects writes when unreachable; different tradeoff from multi-region local writes.
- Real LWW uses engine-specific conflict, timestamp, and tie-breaker semantics.
- It does not simulate I/O, repair, leader elections, or external side effects.
- Never substitute this lab for testing real NoSQL deployments under failure.

## 37. Extending the Java Lab

1. Add Replica C and additional writes.
2. Run merges in varied orders.
3. Add a G-Counter with per-replica components.
4. Prove merge idempotency under duplicate deliveries.
5. Add retries carrying the same business intent ID.
6. Add `stockLimit=1` and let two regions reserve concurrently.
7. Compare state convergence against hard-capacity invariants.

The goal is recognizing that **each data type and conflict policy needs its own oracle**—there is no single "merge until equal" rule that fits every domain.

## 38. MongoDB: Replica Sets and Rollbacks

For MongoDB, tests must record write concern, read concern, topology, and election state.

### Scenario

1. Write known booking IDs while the cluster is healthy.
2. Inject a partition or leader failover in an authorized staging cluster.
3. Keep writing with pinned consistency settings.
4. Track ACKed operations by write concern.
5. After healing, read back from the authority in matching mode.
6. Verify durably committed writes still exist.
7. Inspect change streams, versions, transactions, and rollback evidence.

A secondary returning a stale version **does not prove a permanent lost write**. Conversely, a write ACKed at a weaker level lacks the durability guarantee of a majority-acknowledged write under appropriate settings.

## 39. Cassandra: Consistency Levels and Anti-Entropy

In Cassandra, distinguish:

- RF, placement, and read/write consistency levels.
- Hinted handoff and anti-entropy repair.
- Tombstones, TTLs, and compaction.
- LWW timestamp conflicts.
- LWTs where the domain needs CAS within supported limits.
- Partition-level and hot-key behavior.

~~~text
Seed dataset
→ Isolate one replica
→ Write with known CL
→ Heal
→ Observe hints/repair
→ Read at agreed CL/cutoff
→ Verify missing/extra/values/deletes
→ Validate business invariants
~~~

Hints do not replace full repair. Never compare raw SSTable record counts against live logical rows, since tombstones and expired TTLs may remain physically on disk. Never tweak `gc_grace_seconds` in production just to force a test pass.

## 40. DynamoDB: Global Tables and Concurrent Writes

For DynamoDB Global Tables, verify the exact **table mode, replication/consistency mode, and policy version** in use. Same-item writes across multiple regions may trigger contract-defined conflict resolution. A conditional update executed inside one region does not automatically enforce a **global invariant** when two regions concurrently accept local writes.

Tests must verify:

- Which region ACKed each intent?
- Which actions carry conditional or transactional guarantees?
- Do conflicting versions appear on healing?
- Have streams/shards applied past the watermark?
- Does the final item preserve business intents?
- Were any double bookings or missed payment events created?

Never generalize one LWW assumption across all offerings and modes without checking product documentation.

## 41. Redis: Asynchronous Replication and Failover

Redis `INCR` is atomic within a single instance, yet failover and durability are separate concerns.

- The master may ACK before the replica receives the write depending on replication mode.
- Failing over to a lagging replica can drop writes per contract.
- Client timeouts followed by retrying `INCR` can double-increment.
- TTLs and cache invalidation can expose stale values.
- Redis Cluster multi-key operations face hash-slot constraints.

If Redis acts as a cache, rebuild from the authority and measure freshness and stampedes. If Redis acts as a primary store, verify persistence/replica policies and recovery guarantees. `WAIT` or replica ACKs **do not equate to absolute durability under all failure modes**.

## 42. Search/CDC: Reconciling Against Projections

Source:

~~~text
Listing L1 PUBLISHED → searchable
Listing L2 DRAFT     → excluded
Listing L3 DELETED   → removed
~~~

Three source records correspond to one valid search document. Post-partition, CDC may lag, skip, duplicate, or reorder events; bulk search indexing may suffer per-item failures.

**Oracle:** compute the expected projection from the source at cutoff `W`, then compare IDs, fields, versions, deletions, and freshness per mapping. Never require `raw source count == search count` when projections filter or reshape records.

## 43. Managed NoSQL: Fault Injection Limits

A managed provider may prohibit direct manipulation of nodes or quorum. In that case:

- Test client→DB network faults through an approved proxy.
- Test consumer pauses/restarts and application retries.
- Run provider-supported failover drills.
- Use sandboxes to model multi-region conflicts.
- State clearly that client network tests **do not equal** internal replica partitions.
- Verify product documentation for guarantees you cannot fault-inject directly.

Never inject destructive faults in production without authorization, guardrails, cleanup, and rollback plans.

## 44. Repairs Can Cause New Lost Updates

~~~text
Source backup: Booking R101 version 7
Target live:   Booking R101 version 9
Repair:        unconditional replace from backup v7
~~~

After the "fix," target matches the backup yet **lost valid `v9`**.

Safe workflow:

1. Identify authority and cutoff.
2. Classify missing, extra, value, and version conflicts.
3. Produce a dry-run manifest, provenance, and approvals.
4. Preserve legitimate post-snapshot writes.
5. Apply conditional updates/CAS or unique inserts.
6. Never resurrect TTL-expired or legitimate deletes.
7. Canary before batching widely.
8. Watch CDC, payment, and booking side effects.
9. Re-run reconciliation and log unresolved cases.

**Repairs must protect valid live data**, not blindly force replicas to identical bytes.

## 45. Sample Acceptance Gate

~~~yaml
experiment: "post-fault-convergence"
scope:
  entities: ["Booking", "Inventory", "Payment"]
  cutoff: "documented per-partition watermark"
  regions: ["A", "B", "C"]
acceptance:
  criticalMissingAcknowledgedWrites: 0
  duplicateBusinessEffects: 0
  inventoryInvariantViolations: 0
  paymentInvariantViolations: 0
  tombstoneResurrections: 0
  unresolvedCriticalUnknownOutcomes: 0
  replicaConvergence: "within agreed objective"
  searchFreshness: "within agreed SLO"
evidence:
  operationHistories: "required"
  sourceTargetWatermarks: "required"
  reconciliationManifest: "required"
  domainOwnerSignoff: "required"
~~~

This is an illustrative test contract, not a default tool configuration. Thresholds must be approved by product and ops teams **before testing**, never relaxed after failures appear.

## 46. Sample Experiment Report

~~~text
Run ID: fault-561-01
Fault: replica link partitioned
Fault duration: 10 minutes
Heal confirmed: 10:10:00 UTC
Quorum healthy: 10:10:20
Replica cutoff reached: 10:13:40
Search cutoff visible: 10:15:10
Domain verification done: 10:15:50

ACKed unique intents:        1,150,000
Rejected intents:               50,000
Unknown outcomes:                  200
Unknowns reconciled:               199
Unresolved unknowns:                 1
Missing critical effects:            0
Duplicate business effects:          0
Inventory invariant failures:        0
Payment invariant failures:          0
Data resurrections:                  0

Verdict: INDETERMINATE
Reason: one critical unknown outcome unresolved
Owner: Booking platform on-call
~~~

Figures are hypothetical. One unresolved critical payment or booking intent cannot become `PASS` just because replicas caught up.

## 47. Runbook: Replicas Fail to Converge

1. Confirm the fault has genuinely healed.
2. Check leader, quorum, membership, and routing.
3. Record RF, topology, and consistency settings.
4. Establish a common cutoff.
5. Inspect per-node/per-shard lag, hints, and repair progress.
6. Check disk IOPS, compaction, CPU, and network capacity.
7. Check CDC gaps, DLQs, and missing partitions.
8. Compare affected full keys, values, versions, and tombstones.
9. Separate transient lag from permanent conflicts.
10. Run repair per engine contract.
11. Revalidate source, target, and business invariants.
12. Document RCA and add a regression test.

Never simply bump read consistency on one read and assume the replica caught up.

## 48. Runbook: Converged Yet Lost Updates Detected

1. Export ACKed business intent IDs.
2. Reconcile against durably committed effects at the authority.
3. Inspect retries and `UNKNOWN` outcomes.
4. Check for non-CAS read-modify-write paths.
5. Inspect LWW timestamps and clock skew.
6. Inspect failover write concerns and rollbacks.
7. Check for CDC gaps or out-of-order application.
8. Separate mergeable conflicts from cases needing compensation.
9. Repair with CAS and approvals—never unconditional overwrites.
10. Re-run the exact fault under concurrent load.

If LWW obeyed its contract while the business requires keeping every increment, change the **data model, authority, or conflict protocol** rather than waiting longer.

## 49. Runbook: Business Invariant Broken Post-Recovery

1. Gate critical write paths if harm is ongoing.
2. Identify the source of truth and read under proper consistency.
3. Preserve histories, IDs, versions, and evidence.
4. Audit confirmed bookings, inventory, and payment ledgers.
5. Check duplicate side effects, deletes, and cross-tenant mixing.
6. Distinguish pre-existing defects from recovery-induced failures.
7. Build domain-owner-approved compensation, refunds, or rebookings.
8. Apply conditional repairs/transactions at proper boundaries.
9. Rebuild or reconcile search, caches, and CDC if needed.
10. Re-verify invariants, freshness, and owner sign-off.

Never tweak a counter just to make numbers match while business records still hold two conflicting promises.

## 50. Common Pitfalls

| Pitfall | Consequence | Better Approach |
|---|---|---|
| Green node = recovered | Replicas still lag | Measure milestones `t1–t4` |
| Equal replicas = correct | LWW may have dropped updates | Check intents and invariants |
| `sleep(5s)` as convergence test | No cutoff or evidence | Watermarks + deadlines |
| Timeout equals abort | Commit ACK may have dropped | `UNKNOWN` + reconciliation |
| LWW preserves all increments | One version wins | CAS/CRDT/domain merge |
| Higher timestamp is always newer | Clock skew | Causal/version semantics |
| Single-region CAS ensures global safety | Multi-region conflicts | Global authority protocol |
| CRDT counter prevents oversell | Cannot enforce hard caps | Escrow/quorum/authority |
| Hints replace repair | Missing anti-entropy | Follow repair policy |
| Lag 0 proves zero gaps | A shard may be skipped | Full watermark reconciliation |
| Reading stale replica = lost write | May be temporary stale read | Authoritative read |
| Redis replica ACK is absolute | Limited durability | Failover testing |
| Search count must equal source | Different projections | Logical projection comparison |
| Full restore to force equality | Drops valid newer updates | Conditional merge |
| High QPS suffices to test races | Keys may not contend | Hot-key workloads |
| Counts/hashes alone suffice | Misses business logic | Cross-record invariants |
| Zero exceptions = correct | Logical corruption | Intent/history validators |
| `PASS` with critical `UNKNOWN`s | Incomplete proof | `INDETERMINATE` |

## 51. Hands-On Exercises

### Exercise 1 — Convergence

Two replicas both return value `7`. Give three reasons why you still cannot declare recovery complete.

### Exercise 2 — Safety and Liveness

A database rejects writes when quorum is lost to prevent split-brain. Which property is prioritized and which is temporarily reduced?

### Exercise 3 — Timeline

Heal at 10:05, quorum healthy at 10:05:20, replica cutoff at 10:09, domain verified at 10:11. Compute time-to-converge and time-to-business-recovery from heal.

**Hint:** 4 minutes and 6 minutes.

### Exercise 4 — LWW

Two zones ACK increments from 0 to 1; post-heal LWW settles on 1. Why is there a lost business update despite state convergence?

### Exercise 5 — CAS

Two clients both read version 7. Write CAS pseudocode and the re-evaluation step after a conflict.

### Exercise 6 — CRDT

A G-Counter holds `A=3`, `B=4`. How do you merge? Why must you not sum two replicated total counters?

### Exercise 7 — Global Safety

Two zones concurrently reserve a `capacity=1` room. Why does a converging CRDT counter fail to prevent two bookings?

### Exercise 8 — Vector Clocks

Compare `[A:4,B:2]` and `[A:3,B:3]`. Does either vector dominate the other?

### Exercise 9 — Clock Skew

Client B's clock lags 7 seconds behind. Why can client-timestamp LWW pick the wrong business winner?

### Exercise 10 — Tombstones

An old replica resurrects a deleted voucher. Design a post-heal test to catch this.

### Exercise 11 — TTLs

An expired voucher reappears after restore. Which TTLs, privacy rules, and commit/delete evidence must be checked?

### Exercise 12 — Backlogs

600,000-event backlog, 1,000/s arrival rate, and 1,200/s apply rate. Calculate drain time.

**Hint:** 50 minutes at constant rates.

### Exercise 13 — Growing Backlogs

If arrivals are 1,000/s and apply capacity is 900/s, how much does the backlog grow after 10 minutes?

**Hint:** 60,000 events.

### Exercise 14 — Watermarks

Cutoff `P0=100, P1=200, P2=300`; target sits at `120, 199, 350`. Has the system converged to the full cutoff?

### Exercise 15 — Search

Source booking is accurate while search still shows a canceled booking. Is this a replica convergence or projection freshness issue?

### Exercise 16 — MongoDB

Design a leader-failover test comparing two write concerns. Why must you read authoritative state?

### Exercise 17 — Cassandra

Explain the difference between hinted handoff and anti-entropy repair. How do tombstones affect both?

### Exercise 18 — Cassandra LWW

An old value carries a newer timestamp than a `DELETE`. List what you must inspect before declaring resurrection.

### Exercise 19 — DynamoDB

Why do per-region conditional updates not automatically resolve global concurrent write conflicts across every Global Tables mode?

### Exercise 20 — Redis

Master ACKs `INCR` and fails over to an unreplicated replica. Which tests evaluate atomicity, durability, and freshness separately?

### Exercise 21 — Java Lab

Run `ConvergenceLostUpdateLab.java`; explain `LWW converged=true` alongside `LWW noLostUpdate=false`.

### Exercise 22 — CAS Loops

Why must a Java CAS loop re-read state after a failed `compareAndSet`?

### Exercise 23 — Idempotency

A request times out after commit and retries with a new ID. Design a check catching the two business effects.

### Exercise 24 — Inventory

`available=0` yet two confirmed bookings exist. Which keys and ledgers must be reconciled?

### Exercise 25 — Payments

Ledger totals balance while one transaction is missing and another is extra. Why is per-ID reconciliation mandatory?

### Exercise 26 — Equal Counts

Source holds keys `A,B,C`; target holds `A,B,D`. Total counts match; classify missing and extra items.

### Exercise 27 — CDC Gaps

Consumer `lag=0` while one partition was skipped. Design watermark and keyset checks.

### Exercise 28 — Fault Phases

Compare replica partitions, post-commit lost ACKs, and clock skew. Which outcome classes must be captured?

### Exercise 29 — Hot-Key Workloads

Compare 100 clients/100 keys against 100 clients/1 key. Which test surfaces lost-update races more readily?

### Exercise 30 — Load Generators

Why can a closed-loop load test mask tail latency during backend saturation?

### Exercise 31 — Fixed Sleeps

Replace a `sleep(5000)` check with cutoffs, SLO deadlines, and invariant checks.

### Exercise 32 — Repairs

Source backup is `v7` while live production is `v9`. Why does unconditional replacement destroy valid writes?

### Exercise 33 — Acceptance

Propose replica convergence SLOs and zero-tolerance invariants for payments and inventory.

### Exercise 34 — `UNKNOWN`

Zero mismatches remain, yet one payment intent stays `UNKNOWN`. What should the verdict be, and what extra evidence is needed?

### Exercise 35 — Synthesis Exercise

A room-booking app uses MongoDB as booking authority, Cassandra for event history, Redis for caching, DynamoDB for inventory, and a search projection. Under a 10-minute network partition at peak load:

1. Identify the source of truth and replication/projection boundaries.
2. Document consistency policies and failure assumptions.
3. Design an `ACKed`/`rejected`/`unknown` intent history.
4. Define a common cutoff and per-partition watermarks.
5. Run concurrent workloads on hot booking keys.
6. Analyze LWW, CAS, lost updates, and retry duplicates.
7. Measure repair and CDC backlog drain.
8. Verify no-oversell, ledgers, TTLs, and tenant isolation.
9. Design conditional repairs, canaries, and runbooks.
10. Issue an evidence-backed `PASS`/`FAIL`/`INDETERMINATE` verdict.

**Hint:** A cluster that converges while losing one ACKed booking or confirming two bookings for one room is still a **correctness `FAIL`**.

## 52. Operational Checklist

1. Recorded exact engine, version, topology, RF, and consistency modes?
2. Defined authoritative source for every business entity?
3. Separated connectivity, API recovery, convergence, and correctness?
4. Verified fault injection hit the intended path?
5. Defined clear common cutoffs or quiescence?
6. Tracked watermarks across all required partitions?
7. Verified durable apply rather than receipt alone?
8. Compared full keys, canonical values, and versions?
9. Distinguished transient stale reads from permanent mismatches?
10. Captured `ACKed`/`rejected`/`unknown` intent sets?
11. Checked for missing, extra, and duplicate effects?
12. Accounted for LWW, conflict resolution, and clock skew?
13. Enforced CAS/conditional writes where business rules require them?
14. Tested global invariants under multi-region local writes?
15. Checked for tombstone/TTL data resurrection?
16. Verified booking capacity per room and date?
17. Verified payments/ledgers per ID and currency?
18. Verified idempotency across retries and CDC?
19. Verified state-machine version monotonicity?
20. Enforced full tenant keys and access isolation?
21. Checked search and caches against mappings and freshness?
22. Measured repair capacity under sustained peak load?
23. Measured time-to-converge from confirmed heal?
24. Measured API p95/p99 and errors during repair?
25. Resolved or flagged all `UNKNOWN` outcomes?
26. Enforced fault test guardrails and cleanup?
27. Prepared conditional repair manifests and approvals?
28. Saved histories, evidence, owners, and regression tests?
29. Issued `PASS`/`FAIL`/`INDETERMINATE`/`INVALID_TEST` verdict?
30. Monitored for post-experiment drift?

## 53. Summary

1. **Restored connectivity does not mean data converged; convergence does not mean data is correct.**
2. **Convergence must specify scope, cutoff, and read semantics**, not compare two arbitrary reads at different times.
3. **Eventual consistency sets no automatic deadline**; measure backlogs, repair lag, and time-to-converge.
4. **Lost updates take many forms:** read-modify-write races, LWW conflicts, failover rollbacks, CDC gaps, retries, or blind restores.
5. **LWW can drop acknowledged business intents** even when all replicas end up identical.
6. **CAS, CRDTs, quorums, and transactions each have distinct scopes**; choose based on business invariants and data models.
7. **Verify correctness across stores and side effects**, from bookings/inventory to payments, idempotency, TTLs, and tenant isolation.
8. **Never treat an `UNKNOWN` commit outcome as an abort**; use stable intent IDs and reconciliation.
9. **Fault testing requires concurrency, operation histories, watermarks, and post-heal checks**, not uptime metrics alone.
10. **Faulty repairs can introduce fresh lost updates**, so require conditional writes, dry runs, canaries, and approvals.
11. **The Java lab shows convergence differs from correctness**; it does not replace testing real databases under failure.
12. **Declare `PASS` only with complete evidence**, explicitly disclosing unresolved items and owners.

**Practical rule:** Once network or replica faults heal, prove **"did replicas reach the same cutoff?", "do acknowledged writes still hold?", "did any retry duplicate effects?", "were deletes/TTLs honored?", and "do bookings, inventory, and ledgers preserve invariants?"** Only when every one of these answers rests on authoritative data and operation histories has a system truly **converged while remaining correct**.
