# Time Synchronization and Timestamp/Lease Assumptions

In a **Database No SQL** cluster, multiple nodes write data, replicate logs, expire records, compete for leadership, handle retries, and run background jobs. All of these operations may use **time**, yet they do not necessarily use the same kind of clock or share the same guarantees. If one node runs 400 ms fast, another runs 600 ms slow, or the OS steps a clock backward, timestamp comparisons and lease expirations can produce behavior very different from what a developer expects.

For example, consider a task allowed to run on only one worker at a time:

~~~text
Worker A is granted a lease until "10:00:10"
A pauses due to GC or network loss
A's lease expires according to the coordinator
Worker B receives a new lease and starts writing
A resumes, still believing it is the owner
A also sends a write to NoSQL
~~~

If the database only checks a string field `owner=A` on the Java side, both workers can execute concurrently. Installing NTP on every host **does not by itself stop a stale worker from continuing to write**. The design must specify *who decides whether a lease is still valid*, *which clock is used*, *what maximum skew is tolerated*, and *whether the target write rejects stale owners*.

This lesson belongs to the **Cluster Operations** chapter of **Database No SQL**, covering practically:

- How **wall clocks, monotonic clocks, logical clocks, and hybrid logical clocks (HLC)** differ.
- **NTP/chrony/PTP**, clock offset, skew, drift, stepping, slewing, leap seconds, and monitoring limits.
- Time assumptions in **timestamp ordering, last-write-wins, TTL, CDC, auditing, replication, and session consistency**.
- **Leases, leader elections, distributed locks, fencing tokens, epochs/terms, and conditional writes**; separating timeouts from safety proofs.
- Examples across **Java**, **Cassandra**, **MongoDB**, **DynamoDB**, **Redis**, and coordination stores like **etcd/ZooKeeper**.
- How to test clock jumps, network partitions, process pauses, and failovers; and how to build monitoring, runbooks, and safe stop thresholds.

All numbers and diagrams are **illustrative calculation examples**, not accuracy guarantees for NTP, KMS, a JVM, or any specific NoSQL engine. Every system has distinct semantics; rely on your real configuration and failure model when protecting critical invariants.

> **Core Principle:** Time synchronization reduces skew and aids observability, yet **a timestamp is not a transaction order**, **a TTL is not a safe distributed lock**, and **an expired lease does not automatically halt actions from a stale owner**.

---

## 1. Why Must Cluster Operations Care About Time?

A node may use timestamps for many goals:

| Goal | Example | Common false assumption |
|---|---|---|
| Displaying history | `createdAt`, `updatedAt` | Increasing timestamps mean events occurred in that exact order |
| Conflict resolution | Last-write-wins | A faster clock always represents a newer write |
| Data expiration | TTL, token expiration | Data vanishes at the exact deadline on every node |
| Leases / leaders | Owner valid until time X | Every worker agrees exactly when X arrives |
| Deadlines | 200 ms request timeout | `currentTimeMillis` never jumps |
| Replication / CDC | Commit-to-visible lag | Subtracting two hosts' timestamps always gives true lag |
| Security | JWT `exp`, certificate validity | All hosts share identical absolute time |
| Auditing | Log correlation | Distributed logs can be ordered by timestamp alone |
| Scheduled jobs | Run at 02:00 | Timezone switches never duplicate or skip 02:00 |
| DR | Recovery Point Objective | Snapshot wall time matches exact commit order |

The common thread: each use case demands a distinct **time contract**. "NTP is enabled" is a useful operational baseline, not an answer for every row above.

## 2. Three Questions Before Using Any Timestamp

Any time-dependent design must answer:

1. **What is the time source?** OS wall clock, JVM monotonic clock, database server, broker, consensus revision, or client-supplied event time?
2. **How is reliability bounded?** Are offset and uncertainty bounds monitored; can the clock step backward/forward; does it survive reboots or regional outages?
3. **If the assumption breaks, what fails?** Merely skewed dashboard graphs by a few seconds, or duplicate payments, lost writes, authorization bypasses, or dual leaders?

Never write requirements as "clocks are always right." Specify **tolerance bounds and behavior when clocks become untrustworthy**.

## 3. Wall Clocks: Calendar Time

A **wall clock** represents instants on civil time scales, typically as UTC epoch time or Java `Instant`.

Example:

~~~text
2026-11-14T08:30:00Z
Unix epoch milliseconds: milliseconds since the epoch
~~~

Wall clocks suit:

- Recording `createdAt`/`updatedAt` for display and reporting.
- Real-world calendar schedules.
- Certificate/token validity windows.
- Persistent expiration timestamps read across restarts.
- Audit correlation where bounded clock skew is acceptable.

However, wall clocks can be **adjusted** by sync daemons, administrators, or hypervisors. They are not the right default for measuring elapsed durations or proving total transaction order.

## 4. UTC Differs from Display Time Zones

A UTC timestamp names a single unambiguous instant; `Asia/Ho_Chi_Minh` is a timezone used for local display and scheduling.

Example:

~~~text
Instant:       2026-11-14T08:00:00Z
Local display: 2026-11-14 15:00:00 +07:00
~~~

Store instants as canonical `Instant`/UTC epochs alongside a business timezone only when calendar scheduling needs it. Never store bare `"14/11/2026 15:00"` strings and compare them across regions without offsets.

**Using UTC does not mean clocks cannot drift.** Two machines both configured to UTC can still differ by several seconds.

## 5. Monotonic Clocks: Measuring Elapsed Time

A monotonic clock provides non-decreasing readings per its implementation contract, ideal for measuring **elapsed durations**.

In Java:

~~~java
long started = System.nanoTime();
try {
    executeDatabaseOperation();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordLatency(elapsedNanos);
}
~~~

`System.nanoTime()` uses an arbitrary JVM/implementation origin; it is **not a UTC timestamp**. Use it strictly for *differences between two reads in the same appropriate context*—never store it as `updatedAt` or compare it across two hosts.

Some monotonic clocks still undergo slight rate slewing for frequency sync; "monotonic" does not mean nanosecond-exact absolute physical pacing.

## 6. Why Never Measure Timeouts with `currentTimeMillis`?

This code:

~~~java
long started = System.currentTimeMillis();
callDatabase();
long elapsed = System.currentTimeMillis() - started;
~~~

breaks if the wall clock steps while the operation runs.

Example:

~~~text
Wall clock before sync: 12:00:00.500
NTP/admin steps back:   12:00:00.000
Actual operation took 100 ms
Measured elapsed can be negative
~~~

For timeouts, rate calculations, and benchmarks, use monotonic elapsed time (`System.nanoTime()`, `Duration` from a monotonic timer). For **calendar instants and persisted records**, use `Instant` with documented precision.

## 7. Monotonic Clocks Do Not Replace Persistent Timestamps

`System.nanoTime()` values:

- Have no shared UTC origin.
- Are not preserved across JVM restarts.
- Cannot be compared across nodes.
- Are unsuitable for persisting as global database lease expiries.
- Do not prevent process pauses, network delays, or deadlocks.
- Have OS/VM-specific suspend/clock-source semantics that must be verified.

Therefore, a worker may use it to **self-enforce a local execution deadline**, yet must never pass Worker A's `nanoTime` to Worker B for comparison on B's clock.

## 8. Three Quantities: Offset, Skew, and Drift

In clock operations:

- **Offset:** difference between a node's clock and a reference source at a given instant.
- **Clock skew:** relative difference between two clocks, or observed timestamp divergence depending on context.
- **Drift / rate error:** how fast or slow a clock ticks relative to reference time, commonly expressed in parts per million (*ppm*).
- **Jitter:** short-term measurement/offset noise driven by network and scheduler variance.
- **Uncertainty:** conservative error bound covering measurement error, path asymmetry, oscillator quality, and time since last sync.

Separate these terms in reports. "NTP offset = 5 ms" does not mean **every timestamp is within 5 ms**.

## 9. Skew Between Two Hosts Can Exceed Either Host's Individual Offset

Suppose reference time is \(t\).

~~~text
Node A clock = t + 80 ms
Node B clock = t - 90 ms
~~~

Each node sits within 100 ms of reference, yet:

\[
|C_A-C_B|=|80-(-90)|=170\text{ ms}
\]

If each node knows only a \(\pm\epsilon\) bound from UTC, pairwise skew can reach **\(2\epsilon\)**.

General rule:

\[
|C_A-C_B|\le \epsilon_A+\epsilon_B
\]

provided \(\epsilon_A,\epsilon_B\) are genuinely **proven upper bounds** under the failure model. Never treat the last measured offset as a zero-margin hard bound.

## 10. Drift in ppm: Calculation Example

If a clock has an assumed maximum rate error of \(d\) ppm and runs unsynchronized for \(T\) seconds, extra accumulated error approximates:

\[
\Delta t_{\text{drift}}\lesssim \frac{d}{10^6}T
\]

For example, \(d=50\text{ ppm}\), \(T=600\text{ s}\):

\[
\Delta t\lesssim\frac{50}{10^6}\times600
=0.03\text{ s}=30\text{ ms}
\]

If the last reliable sync had a 60 ms offset bound, ten minutes later the error budget needs at least **90 ms**, plus remaining uncertainty.

This is a **bounded illustrative example**, not a guarantee that every machine drifts at most 50 ppm.

## 11. Error Accumulates When Time Sources Disappear

A node loses NTP:

~~~text
Last reliable bound: 20 ms
Assumed maximum drift: 100 ppm
Time without sync: 1 hour
```

Additional drift:

\[
3600\times 100/10^6=0.36\text{ s}
\]

Total bound can reach roughly 380 ms before other uncertainties.

If an application assumes skew stays under 100 ms for lease decisions, this node must stop relying on that assumption. Upon losing sync, **safety policies may require halting bound-dependent actions**.

## 12. Measured Offset Is Not a Hard Bound

Network time measurements are skewed by:

- Network latency and asymmetric routing paths.
- Switch, host, and VM queueing.
- CPU scheduling and interrupt delays.
- Time-source accuracy.
- Oscillator/clock hardware quality.
- Leap handling.
- Source count and quorum agreement across sources.
- Unfinished slewing adjustments.

A dashboard showing only `last_offset=2ms` without `root dispersion`, source health, or uncertainty bounds is dangerously optimistic.

## 13. What Is a Clock Step?

**Stepping** jumps the wall clock instantaneously—e.g., from 12:00:10 backward to 12:00:07 or forward to 12:00:15.

This happens when:

- A host boots with a badly skewed clock.
- An admin manually runs `date`/time set.
- A time-sync daemon triggers an emergency step.
- VM snapshot restoration or live migration introduces clock discontinuities.

Consequences:

- Log timestamps jump backward.
- Schedulers misfire.
- Wall-time TTL checks expire early or late.
- Client-side `now < leaseUntil` checks break.
- Wall-clock latency metrics turn nonsensical.

## 14. What Is Clock Slewing?

**Slewing** gradually adjusts clock tick rate until the clock converges on reference time without jumping instantaneously.

Benefits:

- Avoids abrupt timestamp discontinuities.
- Safer for workloads sensitive to backward wall-time jumps.

Limitations:

- During correction, elapsed wall-clock rate is skewed.
- Large offsets take a long time to converge.
- Exact daemon/OS behavior varies.
- Monotonic clocks may still undergo rate adjustments depending on implementation.
- Slewing creates neither total order nor tight bounds if the reference source is untrusted.

Never infer from "no steps" that wall-clock leases can omit fencing.

## 15. Leap Seconds and Leap Smearing

UTC includes **leap seconds** per timekeeping authorities; operational environments handle them via pauses, steps, or **leap smearing** depending on provider and time source.

Risks:

- Two hosts using different leap policies diverge around the leap instant.
- Scheduled jobs violate assumptions.
- Metric deltas spike anomalously.
- Distributed logs reorder under wall time.

Never mix time sources with conflicting leap policies without evaluation. Standardize cluster time policy—or verify systems tolerate the uncertainty.

## 16. What Can NTP Do?

**Network Time Protocol (NTP)** synchronizes host wall clocks against network time servers. A daemon such as **chronyd** can:

- Cross-check multiple time sources.
- Estimate offset and frequency error.
- Slew the clock smoothly.
- Track source selection and sync health.
- Operate in holdover briefly when sources drop.

NTP is vital for logs, authentication, bounded-assumption leases, and operations. Yet **NTP is not a database consensus protocol** and cannot make every node tick in lockstep.

## 17. Designing Cluster Time Sources

Example topology:

~~~mermaid
flowchart TD
    Ref["Trusted time references"] --> T1["Time source A"]
    Ref --> T2["Time source B"]
    T1 --> H1["Database node 1 chrony"]
    T2 --> H1
    T1 --> H2["Database node 2 chrony"]
    T2 --> H2
    T1 --> H3["Java worker node chrony"]
    T2 --> H3
    H1 --> DB["NoSQL cluster"]
    H2 --> DB
    H3 --> API["Java application"]
~~~

In practice, you may use a cloud-managed time service or an internal hierarchy. Evaluate:

- Single or multiple trusted sources?
- Are sources genuinely independent?
- Reachable across all nodes, AZs, and regions?
- Are time exchanges authenticated/protected where threat models require it?
- Do redundant sources share identical leap-smear policies?
- Do alerts fire on sync loss or source switches?
- When sources vanish, do nodes **hold over, degrade, or halt critical work**?

## 18. How Chrony, ntpd, and PTP Differ

| Mechanism | Best fit | Limits to watch |
|---|---|---|
| NTP via chrony/ntpd | Server clocks over IP networks | Path asymmetry, daemon config, clock sources |
| PTP (Precision Time Protocol) | Networks with hardware timestamping & supportive topology | Complex switch/NIC/clock infrastructure |
| Cloud time service | Managed sync inside cloud environments | Provider, region, and leap-policy dependencies |
| Local monotonic clock | Intra-process durations & deadlines | Not UTC and non-comparable across hosts |
| Logical / HLC | Ordering / causality metadata | Does not replace wall clocks for calendar needs |

PTP can reach sub-microsecond accuracy in properly engineered setups, yet **never automatically gives a NoSQL application strong consistency**.

## 19. PTP Does Not Replace Consensus

Even with all hosts synchronized to microseconds, two writers can still:

- Write concurrently to two partitions.
- Miss each other's writes across a network partition.
- Execute conflicting conditional updates.
- Read from a stale follower.
- Hit transaction conflicts.
- Lose acknowledgments.

**Clock precision and distributed coordination are orthogonal axes.** Never cite PTP to skip CAS, quorum, or leader election where exclusive ownership is required.

## 20. Securing Time Sources Against Attacks

An attacker controlling a time source or spoofing NTP traffic can manipulate:

- Token and certificate validity windows.
- Scheduler triggers and audit timestamps.
- TTL/lease expirations tied to wall clocks.
- Log correlation and forensic evidence.

Controls include:

- Allowlisted, approved NTP sources.
- Network isolation and restricted UDP paths per architecture.
- Authenticated time protocols like **NTS** where supported and appropriate.
- Restricting privileges to modify system clocks.
- Separating administrative roles.
- Monitoring unexpected clock steps and source switches.
- Integrating host hardening with security telemetry.

NTS protects exchange integrity against tampering, **without guaranteeing absolute accuracy** if upstream sources or hardware fail.

## 21. Inspecting Chrony on Linux

Common read-only commands:

~~~bash
chronyc tracking
chronyc sources -v
chronyc sourcestats -v
timedatectl status
date -u
~~~

`chronyc tracking` reports fields such as:

- Reference ID / source.
- System time and last offset.
- RMS offset.
- Frequency / residual frequency.
- Skew.
- Root delay / dispersion.
- Leap status.

Interpret fields against your exact chrony version; **never treat a single `last offset` reading as a hard upper bound**. `date -u` only prints the locally reported wall time—it does not prove sync health.

## 22. Never Blindly Force `makestep` in Production

Chrony supports stepping the clock via config or commands. Stepping a live cluster node can break:

- Wall-time lease checks.
- Application expiration logic.
- Scheduled jobs.
- Log ordering.
- Token validation.
- Timestamp-based conflict resolution.

When a clock drifts severely, follow the **OS and database runbooks**, weigh service safety, and schedule properly. Never manually step a clock just to silence an alert without understanding application dependencies.

## 23. Checking NTP on Windows

On Windows nodes, common inspection commands include:

~~~powershell
w32tm /query /status
w32tm /query /peers
w32tm /stripchart /computer:time.example.invalid /samples:5 /dataonly
~~~

`time.example.invalid` is a placeholder; replace with your approved time source. These commands are **inspection examples**, not mandatory recipes for every Windows/Active Directory layout.

In mixed Windows/Linux clusters, align time-source trust and account for cross-OS skew bounds.

## 24. Containers and Host Clocks

A Java container normally shares the kernel/VM clock of its host rather than running an independent NTP daemon capable of fixing drift inside the container alone.

Therefore:

- Monitor clocks on the **host/node**, not only inside pods.
- Verify node-pool VM images and cloud time services.
- Never assume restarting a pod fixes host clock drift.
- When one Kubernetes node's clock drifts, every pod on that node suffers together.
- Where time namespaces/virtualization apply, verify exact semantics.

An app metric showing skewed wall time is often a symptom of the **underlying host**, not the JVM.

## 25. Time Zones and DST Are Not Clock Skew

A host displaying `UTC` and a host displaying `UTC+7` can represent the exact same instant—**not a seven-hour skew**—when offsets are explicit.

Common bug:

~~~text
Node A stores "2026-11-14 08:00:00" (UTC)
Node B parses it as "2026-11-14 08:00:00" (local +07)
~~~

Results shift by seven hours even with perfectly synced clocks.

In Java:

- Use `Instant` for absolute instants.
- Use `ZonedDateTime` for calendar schedules tied to a timezone.
- Standardize wire serialization on ISO 8601 / UTC.
- Never rely on the JVM default timezone when parsing offsetless strings.

## 26. Java: Separating Instants and Durations

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.Duration;

public final class AuditClock {
    private final Clock wallClock;

    public AuditClock(Clock wallClock) {
        this.wallClock = wallClock;
    }

    public Instant eventRecordedAt() {
        return wallClock.instant();
    }

    public Duration measureTask(Runnable task) {
        long started = System.nanoTime();
        task.run();
        return Duration.ofNanos(System.nanoTime() - started);
    }
}
~~~

`Clock` cleanly injects wall time for business tests, while `System.nanoTime()` measures elapsed task duration. This snippet intentionally lets exceptions propagate; production instrumentation should record duration inside `finally` when covering failures too.

## 27. Java: Deadlines Using Monotonic Elapsed Time

Avoiding wall-clock steps for local timeouts:

~~~java
import java.time.Duration;

public final class LocalDeadline {
    private final long startNanos = System.nanoTime();
    private final long timeoutNanos;

    public LocalDeadline(Duration timeout) {
        if (timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("timeout must be > 0");
        }
        timeoutNanos = timeout.toNanos();
    }

    public boolean expired() {
        return System.nanoTime() - startNanos >= timeoutNanos;
    }
}
~~~

Bound timeouts sensibly and account for overflow/cancellation. This class manages **intra-process** deadlines, never distributed leases or persistent expiries—restarts wipe local state.

## 28. Clock Jumps and Scheduled Jobs

If a scheduler runs on local wall time:

~~~text
Every day at 02:30 local time
```

In DST regions, 02:30 either vanishes or repeats twice on transition days. Even if operations run in Vietnam (no DST), multi-region clusters serve tenants in DST timezones.

Specify:

- Execution anchored on UTC or local business timezone?
- DST gap/overlap policy.
- Job idempotency.
- Misfire and recovery rules.
- Once per calendar day or strictly every 24 hours?
- Behavior when clocks step forward or backward?

Scheduled jobs need **durable execution records and idempotency**, never just `now == scheduledTime`.

---

## 29. Timestamps Do Not Prove Causality

Suppose two independent nodes:

~~~text
Node A records Event X at local 10:00:01.200
Node B records Event Y at local 10:00:01.100
~~~

You cannot conclude Y causally preceded X without tight clock bounds and network/transaction ordering.

Even with Y carrying a smaller timestamp, X may have committed first due to clock skew. Where ordering matters, use **sequences, versions, transaction log positions, or consensus terms** within scope.

## 30. Wall-Time Order Differs from Commit Order

An earlier write can commit later:

~~~text
Request A starts at 10:00:00.000
Request B starts at 10:00:00.050
B commits at 10:00:00.080
A commits at 10:00:00.200
```

If storing `requestedAt`, A's timestamp precedes B's; for **commit order**, B came first. Never use `requestedAt` to decide which committed write won.

A timestamp minted at a **coordinator** also differs from one minted inside a **source commit protocol**.

## 31. Event-Time Differs from Processing-Time

A CDC event:

~~~json
{
  "eventId": "E100",
  "eventTime": "2026-11-14T08:00:00Z",
  "publishedAt": "2026-11-14T08:00:03Z",
  "processedAt": "2026-11-14T08:02:10Z",
  "aggregateVersion": 41
}
~~~

Distinct meanings:

- `eventTime`: when the business event was stamped.
- `publishedAt`: when emitted/accepted by the broker per contract.
- `processedAt`: when handled by the consumer.
- `aggregateVersion`: authoritative entity state order at the source.

A consumer receiving E41 after E42 must still reject regressing current projection state. **Late-arriving events by timestamp are not always stale state**; analytics pipelines may still fold them into historical windows.

## 32. Broker Timestamps and Offsets

Kafka timestamps follow `CreateTime` or `LogAppendTime` per topic/broker config, whereas **offsets** identify exact record positions inside one partition.

~~~text
Partition 0:
  offset 99  -> Product A v10
  offset 100 -> Product B v20
  offset 101 -> Product A v11
~~~

Offsets guarantee ordering within a single partition—never a UTC timestamp or global product version across partitions. Never compare offsets across different partitions as a global sequence.

For auditing or business ordering, record the exact timestamp source and ordering scope rather than stamping `System.currentTimeMillis()` inside consumers on arrival.

## 33. MongoDB `ObjectId` Timestamps Are Not a Total Commit Order

MongoDB `ObjectId` embeds a creation timestamp (typically 1-second resolution) alongside process/random/counter bytes. It is not a **transaction commit timestamp** comparable strictly across producers.

Two documents inserted in the same second differ by random/counter bytes, and client clock skew shifts timestamp prefixes too.

Never use:

~~~text
Larger ObjectId => business write committed later
```

as an invariant. For per-entity ordering, atomically increment a `version` field at the source.

## 34. UUIDv7 / ULID Aid Time Locality, Not Consensus

Time-ordered ID formats embed timestamps to improve index locality and approximate chronological sorting.

However:

- Clock skew reorders generated IDs.
- Concurrent writers share time buckets.
- Monotonicity guarantees stay local to a single generator scope.
- ID creation time differs from DB commit time.
- Sorting by ID never resolves distributed write conflicts.

Use time-sortable IDs for storage/access patterns where helpful—**never as proof of linearizability**.

## 35. Lamport Clocks: Logical Ordering

A **Lamport logical clock** increments on local events and advances past incoming message counters to reflect *happens-before*.

Key property:

\[
a\rightarrow b \;\Rightarrow\; L(a)<L(b)
\]

The converse is **false**: \(L(a)<L(b)\) does not prove `a` caused `b`.

Tie-breaking by node ID yields a defined total order, yet that order equals neither physical time nor consensus commit order.

## 36. Vector Clocks: Tracking Concurrency

**Vector clocks** capture partial causality:

- \(V_a<V_b\) element-wise → `a` precedes `b`.
- Incomparable vectors → concurrent updates in the model.

Trade-offs:

- Metadata grows with actor count.
- Membership churn requires pruning/management.
- Merge/conflict rules still belong to the domain.
- Does not magically collapse concurrent updates into one true state.

Some NoSQL engines use causal metadata or custom version vectors; never assume standard vector clocks exist in arbitrary APIs.

## 37. Hybrid Logical Clocks (HLC)

An HLC pairs a physical time component with a logical counter to preserve message causality within a designed model.

Illustration:

~~~text
HLC = (physicalComponent, logicalCounter)
Write A: (1000, 0)
Receive causal event at similar physical time:
Write B: (1000, 1)
```

HLCs help produce useful ordered timestamps without relying solely on perfect physical clocks.

However:

- An HLC **is not consensus**.
- An HLC does not make locks/leases safe if underlying assumptions break.
- Causal timestamps alone do not make arbitrary multi-key transactions serializable.
- Real protocols pair HLCs with uncertainty windows, commit-wait, or max-offset bounds.

Never sprinkle HLCs into app code and claim linearizable reads.

## 38. Timestamp Oracles and Consensus Ordering

Some databases issue **transaction timestamps** from an authority/coordinator or combine consensus with bounded clock uncertainty. Guarantees depend strictly on the engine and protocol.

Critical distinctions:

~~~text
Local wall clock timestamp:
  independent value from one host

Commit sequence/term:
  agreed ordering or log position within a scope

HLC/transaction timestamp:
  ordering metadata under protocol-defined assumptions
```

Never treat Java-generated epoch milliseconds as equivalent to a **globally ordered database commit timestamp**.

## 39. Timestamp Uncertainty Is an Interval, Not Always a Point

When a time service or operational bound guarantees \(\pm\epsilon\), true real time lies within:

\[
t_{\text{real}}\in[C_i(t)-\epsilon_i,\;C_i(t)+\epsilon_i]
\]

Whenever two event intervals overlap, physical clock readings alone cannot establish absolute order.

Some database protocols explicitly wait out uncertainty bounds to provide external consistency under their contracts. **Never generalize a specialized uncertainty-wait implementation into a property of ordinary NTP.**

## 40. Last-Write-Wins Must Ask "Last" by Which Clock?

Different meanings of "last":

- Sent last by a client.
- Received last by a database node.
- Committed last by a transaction.
- Carrying the highest timestamp.
- Carrying the highest source aggregate version.
- Delivered last to a consumer.
- Chosen last by a conflict policy.

When a storage engine uses **timestamp-based last-write-wins (LWW)**, a write from a fast clock can beat a write that occurred later in real time. That is a *conflict resolution heuristic*, not proof of business recency.

## 41. Example: A Newer Write Overwritten by Skewed Clocks

~~~text
Real time t=100s:
  Node A clock=105s
  A writes status=PENDING with timestamp 105

Real time t=102s:
  Node B clock=101s
  B writes status=PAID with timestamp 101
```

If the engine picks the larger timestamp, `PENDING` beats `PAID` even though B wrote later in real time.

Adding retries or replicas will not fix this. You need **clock discipline**—and more importantly, **domain ordering, CAS, or transactions** for state transitions that must never regress.

## 42. Cassandra: Timestamps in Reconciliation

Apache Cassandra resolves mutations using engine reconciliation where **write timestamps** drive last-write-wins at the appropriate granularity.

Timestamps may come from clients/drivers or server coordinators per API/config. Skew across producers or coordinators alters conflict winners.

Key points:

- Timestamps are not a linearizable commit order.
- A write stamped far in the future can shadow subsequent normal writes.
- LWT/conditional writes follow separate consensus semantics—never mix them casually with arbitrary client timestamps.
- Tombstones, TTLs, repair, and compaction all interact with timestamps.
- Clock sync only reduces risk; critical invariants still need atomic primitives.

## 43. Cassandra CQL: Timestamps and TTLs

Example CQL (context-dependent capability illustration):

~~~sql
INSERT INTO product_status (
    tenant_id, product_id, status
) VALUES (
    't17', 'p101', 'ACTIVE'
) USING TIMESTAMP 1794650000000000;

UPDATE session_cache
USING TTL 600
SET payload = '...'
WHERE tenant_id = 't17'
  AND session_id = 's100';
~~~

Meaning:

- `USING TIMESTAMP` sets the mutation's **write timestamp in microseconds** per CQL.
- `USING TTL` sets lifetime in seconds for the affected columns/rows.

Never confuse these two clauses. The timestamp value here is illustrative, **not a mandatory current-date constant**. Use client-assigned timestamps only when you fully understand conflict rules, valid ranges, and driver/server versions.

## 44. Cassandra: Far-Future Timestamps

A client running minutes or hours fast can stamp mutations far into the future.

Under larger-timestamp-wins reconciliation, later legitimate updates carrying normal timestamps fail to overwrite the record—leaving data seemingly "stuck."

Mitigations:

- Sync clocks and alert on future skew.
- Prevent clients from passing arbitrary write timestamps unless required.
- Monitor anomalous timestamps.
- Use CAS/LWT or data models that do not hinge business state on LWW timestamps.
- Maintain data-repair runbooks anchored on authoritative sources rather than writing ever-larger fake timestamps.

## 45. Cassandra TTLs and Time-Bound Tombstones

TTLs expire cells/rows per engine rules; expired data and tombstones participate in reconciliation, compaction, and repair.

Monitor:

- Node clock health.
- Version-specific TTL semantics.
- Tombstone accumulation.
- Repair schedules.
- Consistency levels.
- `gc_grace_seconds` and delete propagation per design (always verify against engine docs).
- Impact of long-offline nodes returning.

**Raising TTL** does not cure skewed clocks, and **slashing grace/deletion retention** carelessly risks resurrecting deleted data in failure scenarios.

## 46. MongoDB Wall-Clock `Date` Differs from Logical Cluster Time

In MongoDB:

- BSON `Date` stores epoch milliseconds as a document field.
- MongoDB tracks internal logical `operationTime`/`clusterTime` metadata for replication and causal sessions.
- Driver-tracked `operationTime`/`clusterTime` is not a caller-minted Java `Instant`.
- `ObjectId` embeds a timestamp prefix yet is not commit order.

Separate **audit wall timestamps** from **source versions / logical cluster times** used for ordering and consistency.

## 47. MongoDB: Server-Set Wall Time Still Needs a Contract

MongoDB update operators can stamp server time where supported, conceptually:

~~~javascript
db.orders.updateOne(
  { _id: "order-100" },
  { $currentDate: { updatedAt: true } }
);
~~~

Benefit: avoids relying directly on client clocks for `updatedAt`.

Limitations:

- Still uses the executing server's **wall clock**.
- Does not by itself prove failover or distributed ordering.
- Multiple writes can share the same millisecond resolution.
- Does not replace `version`/CAS for update ordering.
- Never use `updatedAt` as an exclusive lock token.

## 48. MongoDB: TTL Indexes Are Not Exact Lease Expirations

TTL indexes asynchronously delete eligible expired documents per database policy.

However:

- TTL sweeps run asynchronously in the background.
- Expired documents can **remain readable** until swept.
- Deletion speed shifts with load, replication, and TTL monitor intervals.
- TTL does not automatically block clients from reading expired docs.
- Visibility and deletion depend on deployment and read concern.

If `session.expiresAt` governs authorization, **reads and auth checks must reject expired sessions directly**—never wait for the background TTL sweep.

## 49. DynamoDB: TTL Is Eventual Cleanup

Amazon DynamoDB TTL uses an expiration attribute (epoch seconds in the required format) and deletes expired items **asynchronously**—with no promise of instant removal at the exact second.

Example item:

~~~json
{
  "pk": "SESSION#s100",
  "tenantId": "t17",
  "expiresAt": 1794650400
}
~~~

Reading applications must enforce business expiration checks themselves to reject expired sessions immediately. TTL attributes are never conditional lease/lock authorities or auth enforcement.

Never assume DynamoDB exposes `serverNow()` inside every `ConditionExpression`; conditions comparing timestamps often use **client-computed time**, requiring explicit skew and authority handling.

## 50. DynamoDB: Conditional Writes Do Not Rely Solely on Timestamps

Given an Inventory item:

~~~text
version=41
available=2
```

Two clients read v41. A conditional update requires `version=41`, decrements `available`, and increments `version`. Only one writer wins per API atomicity; the loser must re-read.

That is **state/version ordering**, unlike picking "whichever client timestamp is larger." To prevent overselling, conditional writes beat `UPDATE if updatedAt < clientNow`.

## 51. Redis: Server-Managed TTL Still Does Not Make a Global Lock

Redis supports server-side expiration:

~~~text
SET session:s100 value EX 600
TTL session:s100
PTTL session:s100
```

Expiration runs against Redis server time per Redis rules, yet risks remain:

- Key expires while a stalled Java worker remains unaware.
- Async Redis failover/replication can lose lock keys depending on topology.
- An old owner may still have long operations in flight.
- App timeouts/cancellations do not mean DB writes never happened.
- Overly short TTLs let two workers overlap.

Thus **Redis TTL is an expiration timer**, while safe distributed exclusivity demands protocols and downstream guards.

## 52. Redis `EXPIRE` Does Not Replace Business Auth Checks

If a token/session expires:

~~~text
expiresAt = 10:00:00
Redis key expiration eventually removes session object
```

Reads near the boundary must enforce policy: reject once past `expiresAt`, even if the Redis key lingers momentarily or comes from a secondary cache.

Conversely, premature Redis eviction under memory pressure is a cache availability issue—not proof that the user's session was revoked by business rules.

## 53. Timestamp Metadata Needs Explicit Timezones and Precision

Schema example:

~~~json
{
  "createdAt": "2026-11-14T08:00:00.123Z",
  "sourceVersion": 42,
  "expiresAtEpochSeconds": 1794650400,
  "lastAppliedLogPosition": "shard-1/position-1002"
}
~~~

Four distinct fields:

- `createdAt`: wall time.
- `sourceVersion`: per-entity logical ordering.
- `expiresAtEpochSeconds`: absolute expiration per contract.
- `lastAppliedLogPosition`: replay checkpoint within a log/shard.

Never mix them up. Mixing milliseconds, microseconds, and seconds causes bugs **off by 1,000×**.

## 54. 32-Bit Epochs and Unit Mismatches

Classic bug:

~~~text
Java epoch milliseconds: 1794650000000
DynamoDB TTL expects epoch seconds: 1794650000
```

Passing milliseconds where seconds are expected pushes expiration millennia into the future; passing seconds where milliseconds are expected expires items decades in the past.

Best practices:

- Embed units in field names (`EpochSeconds`, `EpochMillis`).
- Explicitly call `Instant.getEpochSecond()` vs `Instant.toEpochMilli()`.
- Validate numeric ranges.
- Test boundaries, timezones, and overflow.
- Never guess units from magnitude heuristics in production paths.

## 55. Java: Timestamp Types

~~~java
import java.time.Instant;
import java.time.Duration;

Instant createdAt = Instant.now();
Instant expiresAt = createdAt.plus(Duration.ofMinutes(15));

long ttlEpochSeconds = expiresAt.getEpochSecond();
long auditEpochMillis = createdAt.toEpochMilli();
~~~

Inject `Clock` into services instead of calling `Instant.now()` directly in testable logic. Never add local calendar offsets when the contract means *15 elapsed minutes*, as DST shifts calendar arithmetic.

---

## 56. What Is a Lease?

A **lease** is a **time-bounded right** to hold or operate on a resource, granted by an authority or protocol.

Example:

~~~text
Resource: partition-17
Lease holder: Worker A
Lease identifier: L-100
Term/fencing token: 72
Lease expiration: per authority
~~~

Leases support:

- Shard leader elections.
- Single-owner scheduled jobs.
- Compaction/snapshot coordination.
- CDC partition assignment.
- Queue consumer ownership.
- Conditional write authority over an interval.

Unlike a local Java mutex, distributed leases must survive **multiple hosts, network drops, pauses, failovers, and skewed clocks**.

## 57. Leases Differ from Permanent Locks

A lock without expiration stays stuck forever if its holder crashes. Lease expiration restores **liveness**.

Yet bounded duration introduces overlap risk:

~~~text
Worker A holds lease
Worker A pauses longer than TTL
Coordinator expires lease
Worker B acquires
Worker A resumes
~~~

Without resource-side enforcement, A and B can write concurrently.

Leases enable recovery from dead owners; **they do not automatically block zombie owners**.

## 58. Who Is the Authority Deciding Lease Validity?

Different models:

- Consensus-backed coordination stores (e.g., etcd/ZooKeeper APIs).
- Database conditional lease records with explicit time/authority semantics.
- Redis TTL locks with deployment-specific failover/quorum caveats.
- Internal NoSQL leader/primary elections.
- In-process timers for single-JVM scheduling only (never distributed leases).

Designs must answer:

1. Who grants leases?
2. Who measures/signals expiration?
3. Who issues monotonically increasing terms/tokens?
4. What happens if the authority loses quorum?
5. Where does the target resource verify ownership?
6. Can lease renewals race with revocations/failovers?
7. When a caller times out, how are unknown outcomes reconciled?

Never let workers self-declare "I am leader because `Instant.now()` hasn't passed my target."

## 59. Wall-Clock Lease Expiries Require Strong Assumptions

If a coordinator grants wall-clock expiry `E` and the holder checks its own clock:

~~~text
holder may be slow by 500 ms
coordinator clock may be fast by 500 ms
```

The holder can still believe its lease is valid **nearly a full second after** the coordinator expired it, before even adding network latency.

Proving zero overlap by time alone demands **proven relative clock skew/uncertainty bounds, drift bounds, network deadlines, and safety margins**. Whenever those bounds break, protocols must fail closed or rely on fencing/authority gates.

## 60. Uncertainty Budget Example

Illustrative assumptions (not guarantees):

~~~text
Node A offset bound: ±60 ms
Node B offset bound: ±70 ms
Additional uncertainty budget: 30 ms
```

Conservative pairwise bound:

\[
\epsilon_{\text{pairwise}}
\le60+70+30=160\text{ ms}
\]

A holder self-checking wall expiry `E` must stop **earlier by an adequate safety margin**, never running right up to `now == E`. Still, a 160 ms margin **is not a proof by itself** without accounting for network delays, renewal/ACK ambiguity, process pauses, or time-source failures.

**A safety margin is a protocol parameter backed by explicit assumptions, never an intuitive guess.**

## 61. Monotonic Lease Clocks and Process Pauses

A holder can track a local monotonic deadline upon grant:

~~~java
long leaseStarted = System.nanoTime();
long maxLeaseNanos = java.time.Duration.ofSeconds(10).toNanos();

boolean locallyExpired =
    System.nanoTime() - leaseStarted >= maxLeaseNanos;
~~~

Benefit: local self-expiration is immune to wall-clock steps (per monotonic clock semantics).

Limitations:

- Time spent waiting for grant responses must be subtracted.
- Process pauses can outlast the entire window.
- Network writes sent before expiry can still commit afterward.
- Process restarts wipe local deadlines.
- Nodes cannot compare `nanoTime` across hosts.
- Renewals can race with revocations/failovers.

Never mistake this local deadline check for a **distributed exclusivity guarantee**.

## 62. Why Lease Duration Must Never Start Upon Receiving the Response

Example:

~~~text
t0 Coordinator issues lease for 10 seconds
t0+8s Network response finally reaches worker
t0+8s Worker starts its own 10-second timer
```

The worker believes it holds the lease until `t0+18s`, while the coordinator already expired it at `t0+10s`.

Protocols must track **request start time, round-trip latency, and true remaining duration**, or obtain proven remaining time from the authority. Never start a full lease timer upon response receipt without subtracting elapsed uncertainty.

## 63. Leases and GC Pauses

A JVM can pause due to:

- Stop-the-world GC.
- Safepoints / diagnostic dumps.
- OS process suspension.
- CPU starvation.
- Hypervisor VM pauses.
- OS signals / debuggers.

During a pause, the lease can expire and shift to another worker. Upon resuming, Java code **must never trust a cached local boolean `isLeader=true`**.

Critical boundaries require **lease revalidation, fencing tokens, or authoritative conditional mutations**.

## 64. Leases and Network Partitions

Diagram:

~~~mermaid
flowchart TD
  A["Worker A holds lease term 7"] --> Split["Network partition"]
  Split --> Old["A cannot contact authority"]
  Split --> Quorum["Authority quorum remains reachable"]
  Quorum --> New["Worker B acquires term 8"]
  Old --> Sink["NoSQL target"]
  New --> Sink
~~~

If A loses connectivity to the coordinator yet stays connected to the data sink, missing heartbeats will not stop A from writing. This **zombie holder** requires sink-side fencing or authority verification before committing.

A leader-election service picking B is useless if the database unconditionally accepts writes from A.

## 65. What Is a Fencing Token?

A **fencing token** is a **monotonically increasing ownership number/term/revision** issued by the authority.

~~~text
A acquires lease -> token 71
Lease expires
B acquires lease -> token 72
```

The target resource tracks `maxAcceptedFencingToken` and **rejects operations carrying older tokens** once a newer token is seen.

A sound token must:

- Never be reused for the same resource/generation.
- Reflect authority-guaranteed ordering.
- Accompany every protected mutation.
- Be checked atomically at the sink—never checked in JVM memory before an unconditional DB write.
- Pair with business version/idempotency to prevent lost updates.

Random UUIDs identify owners yet **lack monotonic ordering** to fence stale owners numerically.

## 66. A Fencing Timeline

~~~text
t0 A holds token=71
t1 A pauses
t2 Lease for A expires
t3 B receives token=72
t4 B writes target with token=72
t5 A resumes, writes with token=71
t6 Target rejects A (71 < maxAccepted=72)
~~~

When the sink checks tokens at commit time, A cannot **overwrite B** in this timeline.

**Critical caveat:** If A writes at `t3.5` **before the sink learns about `token=72`**, tracking `maxAcceptedToken` alone at the sink still lets A commit. Guaranteeing zero post-expiry overlap requires an explicit authority/epoch gate or proven lease bounds—not merely waiting for B's first write. Never market fencing as magic without defining the exact linearization point.

## 67. Fencing and Version CAS Solve Two Different Problems

- **Fencing token:** separates old vs new worker/job ownership.
- **Business version:** blocks updates from stale entity state / lost updates.
- **Idempotency key:** prevents duplicate execution of the same business intent.
- **Lease expiration:** restores liveness when an old owner dies.
- **Consensus term/revision:** establishes authority order within scope.

A critical write may require all three:

~~~text
if incomingFencingToken validForResource
and expectedBusinessVersion == currentVersion
and idempotencyKey not processed:
    apply mutation
~~~

To stay safe, all checks must execute inside an **atomic write/transaction boundary** at the authoritative source. Checking in app code before sending an unguarded DB write still races.

## 68. Checking Tokens Only in Java Still Leaves TOCTOU

Wrong:

~~~text
Worker A reads authority: term=71, A valid
A pauses
Worker B acquires term=72
A resumes and writes NoSQL unconditionally
~~~

This is **time-of-check to time-of-use (TOCTOU)**.

Safety requires:

- Checking the condition atomically inside the storage mutation; or
- A coordination/ownership protocol blocking writes immediately on revocation; or
- Fencing tokens with explicit handling of pre-visibility races per failure model; or
- A data-owner/transaction protocol enforcing exclusivity.

Never treat `if (leaseValid()) repository.save()` as atomic.

## 69. In-Memory `isLeader` Flags Are Only Caches

A flag:

~~~java
private volatile boolean isLeader;
~~~

can help toggle job scheduling, yet:

- Cannot detect authority revocation during network partitions.
- Does not protect already queued async writes.
- Can stay `true` across long pauses.
- Cannot compare precedence against another leader.
- Never replaces terms, revisions, or lease tokens.

Use a **lease manager** to gate scheduling, paired with **sink-side guards** for critical data.

## 70. Redis `SET NX PX` for Expiring Locks

Example lock key:

~~~text
SET lock:job:tenant17 random-owner-token NX PX 10000
```

- `NX` sets only if absent.
- `PX 10000` sets TTL in milliseconds.
- Value stores a unique token distinguishing the owner for unlock/renew.

This is an **expiring mutual-exclusion attempt**. It lacks strict guarantees under async Redis failover/partitions, supplies no monotonic fencing token, and cannot stop a worker paused past TTL from writing afterward.

Whether it fits depends on **side-effect severity and deployment assumptions**, never just `OK`.

## 71. Redis: Unlocks Must Verify the Owner

Wrong:

~~~text
DEL lock:job:tenant17
```

because A can delete a lock just acquired by B after A's TTL expired.

Lua script illustrating atomic compare-and-delete on one Redis key:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

`ARGV[1]` is the random owner token stored at acquisition. This stops A from deleting **B's lock**, yet **does not turn lock possession into permanent write authority against an external database**.

## 72. Redis: Renewals Must Also Be Conditional

Heartbeats must never run:

~~~text
PEXPIRE lock:job:tenant17 10000
```

without verifying owner token; it could accidentally extend another owner's lock.

Illustrative Lua script:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
~~~

Callers must treat `0` as **lost ownership**, halt protected work, and never assume a timed-out renewal succeeded. Critical business writes still require sink guards or proper coordination.

## 73. Redis Replication / Failover Can Break Locks

In Redis topologies using async replication:

~~~text
A acquires lock on primary
Primary fails before replica sees write
Replica promoted
B acquires same lock on new primary
```

Both clients received lock acquisition success. That is why **a Redis key under async failover** is not a consensus-backed distributed lock for operations prohibiting overlap.

If adopting multi-node algorithms like Redlock, study **clock, network, and failure assumptions** carefully—never assume it replaces fencing or consensus.

## 74. etcd Leases and Leader Election

**etcd** provides leases, key attachments, transactions, and revisions backed by consensus within its supported cluster scope.

A typical design:

1. Create a lease with a TTL.
2. Attach an ownership key to the lease.
3. Use a compare-and-swap transaction so only one contender wins.
4. Maintain keepalives and watch for lease loss.
5. Use an ordered revision/term as the fencing token per protocol.
6. Enforce ownership at the sink or via an equivalent gate.

Never treat a random `lease ID` as monotonically ordered; only an **authority-issued integer revision or sequence** serves ordered fencing.

## 75. etcd Lease Expiration Still Does Not Freeze a Running JVM

Even after etcd deletes a key on lease expiry, the old worker:

- May not receive the watch event during a partition.
- May be paused.
- May be mid-way through a slow SQL/NoSQL call.
- May flush a buffered write after expiry.

Thus etcd leader election is **far stronger than ad-hoc locks**, yet every external side effect still requires **zombie-worker fencing and transaction boundaries**.

## 76. ZooKeeper: Ephemeral Nodes and Sessions

ZooKeeper uses sessions and **ephemeral znodes** for ownership and leader election patterns.

When a session expires per coordinator semantics, its ephemeral znode disappears and another contender wins. Yet the old client may remain unaware while partitioned or paused.

Key reminders:

- Session timeout is not a wall-clock `expiresAt` compared independently by JVMs.
- Sequential znode ordering supports leader election recipes.
- Downstream state still needs fencing or version/epoch guards per protocol.
- Never use random node IDs as total ordering without guarantees.

## 77. MongoDB Lease Records: An Easy Pattern to Get Wrong

Model:

~~~json
{
  "_id": "job-100",
  "owner": "worker-A",
  "leaseUntil": "2026-11-14T08:10:00Z",
  "token": 71
}
~~~

If two clients check local `Instant.now()` to claim:

~~~text
if leaseUntil < myLocalNow:
    claim lease
```

skewed clocks cause premature or late claims, and non-atomic check-then-update races let both claim simultaneously.

You need **atomic conditional mutations** plus an explicit *time authority/uncertainty* model—never call a document with `expiresAt` a safe distributed lease just because it lives in MongoDB.

## 78. MongoDB: Atomic CAS Protects Owner/Version, Not Clocks

Suppose a `findOneAndUpdate` filter checks:

~~~javascript
{
  _id: "job-100",
  ownerVersion: 71,
  leaseUntil: { $lte: clientNow }
}
~~~

and updates owner/token. The filter+update is atomic on one document, blocking **two contenders matching the same version**. Yet `clientNow` still comes from the client; clock skew distorts whether **the lease actually expired**.

Strong safety requires an authority timing contract, source-issued terms/epochs, downstream guards, or a dedicated coordination service.

## 79. DynamoDB Conditional Lease Records Carry Similar Risks

A DynamoDB item:

~~~json
{
  "pk": "LEASE#job-100",
  "owner": "worker-A",
  "expiresAt": 1794650100,
  "fencingToken": 71
}
~~~

can be claimed via a **conditional `UpdateItem`** so only one contender wins atomically.

However:

- Client-computed `expiresAt` is not server-authoritative real time.
- DynamoDB TTL async deletion does not prove exact expiration timing.
- Conditional writes guard the state transition as written, yet time comparisons still depend on skew bounds/authority.
- Strongly consistent reads never substitute for conditional writes.
- Multi-region concurrent writers need explicit conflict policies.

Never rely on DynamoDB background TTL deletion to grant hard-deadline exclusivity.

## 80. Lease Renewals Must Check Owner Generation

Safer renewal model:

~~~text
renew(resource, expectedOwnerToken, newExpiry):
    conditional update if
      currentOwnerToken == expectedOwnerToken
      and currentLeaseIsRenewableUnderAuthorityPolicy
    then update expiry
~~~

If the owner token no longer matches, renewal fails. If the request times out, never assume renewal succeeded; **reconcile status** or stop before the local safety deadline.

Never extend a lease via an unconditional write—you could extend a dead owner's lease or overwrite B.

## 81. Example: One Lease Claimed by Two Nodes Due to Clock Skew

Suppose:

~~~text
Coordinator's expiry time: real t=10.0s
Node A clock runs slow: t - 0.4s
Node B clock runs fast: t + 0.3s
~~~

At real `t=9.8s`:

- A reads ~9.4s and thinks the lease is still valid.
- B reads ~10.1s and concludes it expired if trusting its own clock.

Without atomic authority coordination, both believe they own the lease.

Even with DB CAS picking one owner, A must still be **blocked from writing** once B is granted ownership. Sound designs cover both **acquisition** and **stale-holder execution**.

## 82. Lease Loss Must Fail Closed for Critical Side Effects

When keepalive fails within its budget:

- Stop pulling new work under that lease.
- Never retry external side effects indefinitely.
- Cancel or mark stoppable work as aborted.
- Never return success ACKs for unverified commits.
- Re-verify ownership/generation before critical mutations.
- Keep committed/in-flight work idempotent.
- Treat in-flight writes with lost responses as **unknown outcome**.

Never write "if the coordinator is unreachable, stay leader for 5 more minutes" unless the protocol explicitly proves a safe extension bound.

## 83. Work Started Before Expiry Can Still Commit After Expiry

Timeline:

~~~text
t0 A validates lease
t1 A sends remote write
t2 lease expires
t3 B becomes leader
t4 remote storage commits A's old write
~~~

Validating at `t0` does not block committing at `t4`. Protecting invariants requires defining the **linearization point**:

- Does storage verify term/epoch inside the commit?
- Does a lease authority participate in the commit?
- Is the fencing token installed before B acts?
- Does business CAS block stale updates?
- Is there an idempotent compensating workflow for external side effects?

"Check the lease before sending" is only part of the safety case.

## 84. Monotonic Terms/Epochs Must Survive Authority Restarts

If an authority restarts and reissues `token=1` after previously issuing `token=1000`, the sink can no longer distinguish old owners from new ones.

Mint tokens/generations from:

- Consensus revisions/log indexes with durable guarantees.
- Durable transactional database counters.
- Identity generations incremented across rebuilds.
- Clean authority partitioning.

Never put `new AtomicLong(1)` inside a worker and call it a globally unique monotonic fencing token.

## 85. Fencing Tokens Need Proper Scoping

Example:

~~~text
Lease for partition-17: token=72
Lease for partition-18: token=45
~~~

Never compare 72 and 45 globally if the authority guarantees sequences per partition only. Scope tokens as:

~~~text
(resourceId, generation, token)
~~~

Database mutations must check **the matching resource** so one tenant or job cannot accidentally fence another.

## 86. Fencing Does Not Replace External API Idempotency

Worker A calls `ChargeCard(operationId=K1)` before losing its lease, times out, and Worker B retries under a new term.

Even with B's fresh token, the payment gateway may have processed A's request. You still need **business idempotency keys** and outcome reconciliation with the provider.

Fencing limits stale owners inside controlled storage; it cannot un-send an SMS, email, or card charge.

## 87. Token Mismatches Are Not Always Transient Errors

If the sink rejects a write because `fencingToken=71` while current is 72:

~~~text
Outcome = STALE_OWNER
~~~

The worker must not retry token 71 a hundred times. Instead:

- Halt work.
- Clear leadership cache.
- Emit stale-owner attempt metrics.
- Reconcile job ownership.
- Never report success.
- Reconcile any prior unknown side effects.

Never lump fencing rejections with network timeouts; their recovery paths are opposite.

## 88. A Lease Alone Is Not Enough for Inventory Decisions

Suppose a service "holds a lease" to sell the last item, yet concurrent races can still interleave commits.

A stronger design enforces a **conditional write on authoritative stock**:

~~~text
UPDATE Inventory
SET available = available - 1
WHERE available >= 1
~~~

with matching atomicity/transactions. Leases reduce contention and coordinate workers, while **the final business invariant must be enforced at the authoritative write point**.

## 89. Leases for Background Jobs Differ from Business Writes

| Use case | Risk when two workers overlap | Protection approach |
|---|---|---|
| Cache rebuild | Wasted work, possible stale overwrite | Versioned refresh, idempotency |
| Compaction / reindex orchestration | Load and consistency risk | Job generations + resource guards |
| CDC partition consumer | Duplicate events, checkpoint races | Per-partition ownership + idempotent sink |
| Notification sender | Duplicate notifications | Stable notification ID, inbox/outbox |
| Payment job | Double charge | Provider idempotency key + state machine |
| Inventory reservation | Overselling | Atomic conditional source write |
| Critical shard leader | Split-brain data corruption | Consensus terms, sink fencing/commit gates |

Design leases around **overlap consequences**, never one default TTL for all jobs.

## 90. "Heartbeats Are Succeeding" Is Not Proof of Safety

A worker can send healthy heartbeats while wedged:

- Job thread blocked on I/O.
- App event loop stalled.
- Deep internal task backlog.
- Broken network path to the data sink.
- DB switched terms after failover.

Heartbeats measure only one liveness path—never data correctness, absence of stale writes, or forward progress.

Monitor **lease keepalive state, actual progress watermarks, checkpoint age, downstream errors, and fencing rejections** together.

---

## 91. Safety vs Liveness in Leases

Two properties to separate:

- **Safety:** forbidden bad states never happen under the failure model—e.g., two owners never commit conflicting writes.
- **Liveness:** the system keeps making progress—e.g., when A dies, B eventually takes over.

Lease TTLs provide **liveness**: dead holders do not lock resources forever. Without fencing or sink authority checks, however, B can start while paused A still runs—breaking **safety**.

Every design must specify *when B becomes owner* and *what blocks A from causing effects afterward*.

## 92. Lost Clock Bounds Void Clock-Dependent Lease Promises

Suppose a protocol states:

~~~text
Maximum relative clock skew: 100 ms
Maximum uncertainty budget: 200 ms
Lease length: 10 seconds
~~~

A node losing NTP for hours or stepping 3 seconds can no longer assume 100 ms skew.

For operations needing strict exclusivity, the system must:

1. Stop accepting new lease work.
2. Halt or restrict lease-dependent writes.
3. Reconcile unknown-outcome writes.
4. Restore trusted time sync.
5. Verify authority terms and sink fencing state.
6. Resume only once metrics and assumptions satisfy policy.

Never "mute the NTP alert" and assume safety holds.

## 93. One Shared Bad NTP Source Can Mislead the Whole Cluster

Nodes showing near-zero offset relative to **the same broken reference** may all be wrong relative to real UTC.

A safety audit must check:

- Is the upstream time source trustworthy?
- Are there independent sources with sound selection logic?
- Are leap-smear / leap-second policies consistent?
- Is there severe network path asymmetry?
- Could the source be spoofed or tampered with?
- Does a time-server outage leave nodes trusting stale bounds indefinitely?

**Small intra-cluster offset** does not prove **accurate absolute UTC**, though each serves distinct needs.

## 94. Negative Lag from Subtracting Two Hosts' Timestamps

Suppose:

~~~text
Producer wall clock = real time + 300 ms
Consumer wall clock = real time - 200 ms
Real transfer time = 50 ms
```

Using `publishedAt` from producer and `receivedAt` from consumer:

\[
\text{naiveLag}=50-300-200=-450\text{ ms}
\]

Negative lag does not mean messages traveled backward in time; it exposes **clock skew or mismatched timestamp definitions**.

Track pipelines using **source commit/log positions, consumer applied watermarks, trace metadata, and uncertainty bounds**. Never use `abs(naiveLag)` to hide telemetry defects.

## 95. Forensic Timelines Need More Than Wall Timestamps

After an incident:

~~~text
Node A logs leader-election 09:59:59.900
Node B logs data-write      09:59:59.850
Node C logs checkpoint      10:00:00.100
```

Wall timestamps may invert *happens-before* under clock skew. Investigations require:

- Consensus terms, revisions, and epochs.
- Transaction IDs and commit-log positions.
- Aggregate versions.
- Event IDs and idempotency keys.
- Trace and span IDs.
- Broker offsets per partition.
- NTP offsets/uncertainties at incident time.
- Network partition and node restart logs.

Preserve raw audit logs intact; build a **normalized timeline** separately noting methodology and uncertainty.

## 96. OS Suspend and Monotonic Clocks

Java `System.nanoTime()` reflects JVM/OS clock-source semantics. Across different environments, elapsed readings across **host suspend, VM pauses, or clock adjustments** can vary.

If a lease must expire after 10 real-world seconds even across VM suspends, verify runtime and authority semantics explicitly. Never assume a local timer proves zero real time elapsed during a freeze.

After any **long pause**, workers must re-verify ownership before critical actions.

## 97. Request Deadlines Differ from Leases

A **deadline** bounds how long a caller waits. A **lease** grants time-bounded authority to act on a resource.

~~~text
HTTP deadline = 500 ms
Worker lease TTL = 10 seconds
DB write may commit after client timeout
~~~

An HTTP timeout does not prove the write rolled back. An expired lease does not halt an already-sent remote transaction. Both require **idempotent operation IDs and unknown-outcome reconciliation** for impactful writes.

## 98. Deadline Propagation and Retries

A path through Gateway → Java API → NoSQL driver layers multiple timeouts.

If the Gateway budgets 1 second while the driver budgets 30 seconds of retries, Java keeps firing attempts long after the caller gave up.

Best practices:

- Measure elapsed/remaining budget via local monotonic clocks.
- Propagate deadline budgets per contract.
- Bound retries and backoff.
- Propagate cancellation where supported.
- Classify unknown commits.
- Offload long-running work beyond HTTP responses to durable async jobs.

Never overload one vague `expiresAt` field as HTTP timeout, session TTL, and lease expiry all at once.

## 99. JWTs and Certificate Validity Depend on Time Too

JWTs carry `exp`/`nbf`; TLS certificates carry `notBefore`/`notAfter`. A skewed verifier rejects valid tokens/certs or accepts expired ones.

Libraries may offer **clock leeway** for JWTs, yet wider leeway widens exposure past expiration.

Keep auth services synced, bound leeway tightly by policy, and enforce revocation. **Never widen leeway to hours just to hide broken host time sync.**

## 100. Client-Supplied Audit Timestamps Are Not Authoritative

An API receives:

~~~json
{
  "action": "APPROVE",
  "approvedAt": "2099-01-01T00:00:00Z"
}
~~~

If this field governs approval ordering or lease validity, a client can forge future dates.

Distinguish:

- **Client event-time** for domain UI/forms.
- **Authoritative `recordedAt`** stamped by the server/source.
- **Aggregate version** incremented atomically.
- **Commit-log position** managed by the database/stream.

Never use user-controlled wall timestamps for authorization or exclusivity.

## 101. Clock-Driven Cleanup Jobs Can Destroy Data Early

A cleanup job deletes documents:

~~~text
DELETE WHERE expiry <= Instant.now()
```

If the host clock runs an hour fast, data disappears prematurely.

For destructive maintenance:

- Use trusted time / authority policies.
- Include business status/version predicates.
- Use soft-deletes or tombstones where appropriate.
- Preview via dry runs and audit logs.
- Rate-limit deletions.
- Maintain verified backups/restores.
- Halt jobs when clock uncertainty exceeds bounds.

Separate background TTL index sweeps from *business expiration*, even when both read `expiresAt`.

## 102. Clocks, Key Rotation, and Backups

A backup named `backup-02-05` and a key rotation at `02:00 local` do not prove which key version encrypted that backup—especially under skew or mismatched timezones.

Record explicitly:

- Immutable encryption key reference.
- Backup snapshot/log position.
- Rotation run ID/version.
- UTC timestamp with explicit offset.
- Restore metadata/manifest.
- Decryption canary verification.

Likewise, a snapshot's `createdAt` is not automatically its commit cutoff if the backup engine tracks an internal checkpoint.

## 103. If Using Timestamp-Based LWW, State the Policy Explicitly

Some domains accept dropping a concurrent update via largest-timestamp wins, provided rules are crystal clear:

- Server time or client time?
- Acceptable clock skew bound?
- Tie-breaker for equal timestamps?
- Audit and conflict reconciliation?
- Which region holds authority in multi-region writes?
- User/tenant risk exposure?
- Manual conflict resolution support?

**LWW is a winner-selection rule**, never proof of true commit ordering.

---

## 104. Observing Per-Node Clock Health

Key signals:

| Signal | Meaning | Watch out for |
|---|---|---|
| Sync state | Is the time daemon synchronized? | `service running` is not enough |
| Selected source | Which reference is trusted? | Shared faulty upstream source |
| Estimated offset | Estimated divergence from reference | Not a worst-case bound |
| Frequency / skew | Rate error and uncertainty | Know daemon units |
| Root delay / dispersion | Upstream error contribution | Never ignore |
| Holdover age | Duration without good sync | Drift accumulates |
| Clock steps | Recent wall-time jumps | Impacts TTLs and leases |
| Leap status | Timescale / event handling | Sources may disagree |
| Per-node max absolute offset | Cluster outlier | Averages hide outliers |
| Clock-dependent app errors | JWT/TLS/TTL/lease anomalies | Multiple possible causes |

A dashboard showing `lastOffset=2ms` while ignoring that the host lost sync hours ago cannot support bounded-skew protocols.

## 105. Measure Skew Cluster-Wide, Not Just Averages

~~~text
Node A:  +10 ms
Node B:  -15 ms
Node C: +2,000 ms
```

An average of 665 ms hides Node C far less clearly than max absolute offset and per-node charts. Opposite-signed offsets can even average near 0 while pairwise skew is huge.

Watch closely:

- Leaders and lease authorities.
- Database nodes accepting client timestamps.
- Kafka/CDC producers and consumers.
- Auth and token verifiers.
- JVM hosts running critical scheduled jobs.
- DR and backup operators.

## 106. Prometheus: Offset Is an Observational Metric

If an exporter exposes `node_timex_offset_seconds`, example query:

~~~promql
max by (cluster) (
  abs(node_timex_offset_seconds)
)
~~~

Verify exact metric/label names and units per exporter. This is an **estimated offset** for alerting—not a formal distributed-lease bound proof.

If a node disappears from scrapes or drops metrics, fire a separate **no-data** alert rather than treating missing data as `offset=0`.

## 107. Prometheus: Unsynchronized Nodes

For collectors exposing `node_timex_sync_status` with 0/1 semantics:

~~~promql
count by (cluster) (
  node_timex_sync_status == 0
)
~~~

Verify whether this gauge exists and what `0` means in your exact exporter version, and alert on stale scrapes too.

For chrony, dedicated exporters can expose `tracking`, `sources`, `dispersion`, and time since last sync.

## 108. Monitoring Leases and Ownership

Conceptual metrics:

~~~text
lease_acquire_total{resourceClass,result}
lease_renew_total{resourceClass,result}
lease_renew_latency_seconds_bucket{le}
lease_ownership_lost_total{reason}
lease_local_safety_deadline_expired_total
lease_stale_token_rejected_total
lease_authority_unavailable_total
lease_work_aborted_total
lease_inflight_unknown_commit_total
lease_current_term{resourceClass}
```

Avoid high-cardinality raw resource IDs in metric labels; use controlled traces/logs for per-key debugging.

**Lease renewal success** does not prove the job is making progress; track progress/checkpoint watermarks too.

## 109. Align Charts on One Incident Timeline

An incident dashboard should place side by side:

1. Per-node NTP/chrony sync status and offsets.
2. Source selections, step/slew events, and holdover durations.
3. Coordination terms, leader changes, and lease-renew failures.
4. JVM GC pauses and thread starvation.
5. DB query/transaction p95/p99.
6. Fencing/CAS rejected writes.
7. Data/version anomalies (future timestamps).
8. CDC/replication lag and watermarks.
9. Token and certificate validation errors.
10. Deploys, failovers, VM migrations, and admin changes.

**Temporal correlation** does not prove causation, yet immediately surfaces hypotheses to test.

## 110. Tie Alert Thresholds to Safety Bounds

Illustrative operational YAML:

~~~yaml
hostClock:
  requiredSync: true
  warningEstimatedOffsetMs: 50
  criticalEstimatedOffsetMs: 150
  maxHoldoverSeconds: 300
  onCritical:
    - withdrawCriticalLeaseHolders
    - investigateSourceAndClockSteps
~~~

These numbers are **not universal defaults**. If a lease protocol requires skew below 20 ms, a 150 ms threshold fires far too late. Derive alerts from your **uncertainty budget and safety case**, not aesthetic chart thresholds.

## 111. Java: Inject `Clock` to Test Business Expiration

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class SessionPolicy {
    private final Clock clock;

    public SessionPolicy(Clock clock) {
        this.clock = clock;
    }

    public Instant expireAfter(Duration ttl) {
        return clock.instant().plus(ttl);
    }

    public boolean expired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

`Clock` makes expiry boundaries, clock offsets, and timezones cleanly unit-testable at the app layer.

**It is not a distributed time authority**: `Clock.fixed` or `Clock.offset` in a Java unit test never changes clocks inside Redis, MongoDB, or KMS.

## 112. Java: Unit-Testing Exact Expiry Boundaries

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Instant expires = Instant.parse("2026-11-14T09:00:00Z");

SessionPolicy p1 = new SessionPolicy(
    Clock.fixed(
        Instant.parse("2026-11-14T08:59:59.999Z"),
        ZoneOffset.UTC
    )
);

SessionPolicy p2 = new SessionPolicy(
    Clock.fixed(expires, ZoneOffset.UTC)
);

assert !p1.expired(expires);
assert p2.expired(expires);
~~~

Java `assert` runs only when `-ea` is enabled; use JUnit assertions in real test suites. Verify `now >= expiresAt` semantics explicitly rather than relying on background TTL deletion.

## 113. Java: Simulating Two Skewed Hosts

~~~java
import java.time.Clock;
import java.time.Duration;

Clock base = Clock.systemUTC();
Clock nodeFast = Clock.offset(base, Duration.ofSeconds(3));
Clock nodeSlow = Clock.offset(base, Duration.ofSeconds(-3));
~~~

Test scenarios:

- Early/late session expiration.
- Source version vs client timestamp.
- Business approval ordering.
- Client-computed TTLs.
- Lease claims using local wall time.
- JWT leeway.

This test **does not skew clocks on MongoDB/Redis/etcd servers**. Real infrastructure behavior requires isolated integration/fault tests.

## 114. Java: Illustrative Lease Authority Interface

~~~java
import java.time.Duration;

public interface LeaseAuthority {
    LeaseGrant acquire(String resourceId, String workerId);

    RenewOutcome renew(
        String resourceId,
        long fencingToken,
        Duration requestedDuration);

    void release(String resourceId, long fencingToken);
}

public record LeaseGrant(
    String resourceId,
    long fencingToken,
    Duration grantedDuration) {}

public enum RenewOutcome {
    RENEWED,
    OWNERSHIP_LOST,
    AUTHORITY_UNAVAILABLE,
    UNKNOWN_RESULT
}
~~~

These types illustrate design patterns, not etcd/MongoDB/Redis implementations. `UNKNOWN_RESULT` is vital: a response timeout must never map to `RENEWED`.

## 115. Java: Conservative Deadline After Acquire

Local pattern:

~~~java
long requestStartedNanos = System.nanoTime();

LeaseGrant grant = authority.acquire(resourceId, workerId);

long elapsed = System.nanoTime() - requestStartedNanos;
long ttlNanos = grant.grantedDuration().toNanos();
long marginNanos =
    java.time.Duration.ofMillis(500).toNanos();

long remainingNanos = ttlNanos - elapsed - marginNanos;

if (remainingNanos <= 0) {
    stopAndReconcile(grant);
} else {
    runOnlyWithinLocalDeadline(grant, remainingNanos);
}
~~~

Capturing the start timestamp **before the call** subtracts slow network round-trips. `500 ms` is an assumption, not a universal safety margin; clock rate error, process pauses, grant timing, authority semantics, and sink-side write guards still need rigorous design.

## 116. Java: Never Read Mutable Leadership Flags in Stale Callbacks

An async callback created under token 71 might execute after token 72 was issued.

Wrong:

~~~text
onCallback():
  writeToDb(currentGlobalToken)
```

because the old job's callback accidentally grabs the new token and bypasses fencing.

Bind **term and operation ID to each work item at creation**, propagate them across retries, enforce sink CAS/fencing before critical effects, and handle stale-owner rejections. `volatile boolean isLeader` is only a status cache, never authorization.

## 117. Java: `finally` Does Not Make Distributed Locks Safe

~~~java
try {
    performJob();
} finally {
    leaseAuthority.release(resourceId, token);
}
~~~

If the process crashes, `finally` never runs; lease TTL recovers liveness. If `release` runs late after B took over, **`release` must verify `token`** so it never revokes B's ownership.

More importantly, a remote write sent by A before `finally` can commit after the lease expired—requiring sink-side protection.

## 118. Retries vs Stale-Owner Failures

A `LeaseLostException` / `STALE_FENCING_TOKEN` must never retry the same token like a transient network blip.

Classification:

| Outcome | Typical action |
|---|---|
| Authority / network timeout | Reconcile or halt per safe deadline |
| Renewed | Continue within granted window |
| Ownership lost | Halt critical work |
| Stale fencing token | Never retry stale token |
| Business version conflict | Re-read current state; resolve domain conflict |
| Unknown commit | Check operation ID before replaying |
| Source throttling | Bounded backoff |
| Invalid payload | Quarantine/fix; never retry indefinitely |

Never collapse all of these into `false` and rerun an entire payment job.

## 119. GC Pauses and Lease Renewal

Worker A holds a 10s lease, hits a 20s GC pause, and Worker B acquires the new lease. After GC:

- A cannot trust `isLeader`.
- A must abandon work under the old term.
- In-flight I/O may have already committed or still be pending.
- The sink needs term/version guards.
- External calls need idempotency.
- Metrics must record long pauses and stale-write attempts.

Correlating `jvm_gc_pause_seconds` with renewal failures aids forensics, yet **correlation is not a safety guarantee**.

## 120. Network Partitions Between Authority and Sink

A cannot reach etcd yet still reaches the database. B reaches the etcd quorum and receives a new term.

Key questions:

- Does A stop on its local deadline?
- Does the sink know B is the new owner per protocol?
- Does A have pending writes that might commit late?
- Does `maxSeenToken` fencing have a gap before B's first write?
- Does business CAS block stale updates?
- Once the partition heals, are state and checkpoints reconciled?

This differs sharply from **killing A**, because A remains alive and actively executing.

## 121. Restoring a Coordination Store Snapshot

Suppose the authority previously issued term 100, while an older snapshot holds term 80. Restoring and issuing term 81 breaks monotonic fencing.

Plan for:

- Safely advancing authority epoch/generation past prior highs.
- Aligning sink high-water marks.
- Blocking stale clients before reopening writes.
- Preserving consensus membership/revision semantics.
- Verifying zero term reuse.
- Testing restores while old workers are still running.

Never treat coordination-store backups like stateless config files.

## 122. Time Sync and Data-Loss Recovery

A long-offline replica has clock skew. Upon return:

- Cassandra write timestamps/tombstones need engine-aligned reconciliation.
- MongoDB logical replication order must never be judged by wall time.
- TTL/cleanup may behave unexpectedly.
- User reads might hit a stale replica.
- Cached lease metadata may be invalid.
- Transaction and CDC checkpoints require validation.

Rejoin sequences must follow **database recovery protocols and time-health checks**, not just a successful TCP handshake.

## 123. Risks of Manually Stepping Time in Production

An operator wants to force `chronyc makestep` or set OS time to clear an offset alert.

Before acting, verify:

1. Does the node hold critical leases?
2. Does the server use client/server timestamps for LWW?
3. Could cleanup jobs delete data prematurely?
4. How will certificate/token validity react?
5. Is a broken NTP upstream source the root cause to fix first?
6. Are there a maintenance plan and rollback steps?
7. What rejoin/verification steps follow the step?

Never step a production node's clock just to clear a red alert without understanding storage and coordination semantics.

## 124. A Time-Sync Incident Runbook

~~~text
TRIGGER
  Clock drift or uncertainty exceeds the system's policy.

ASSESS
  1. Identify affected nodes, leaders, services and regions.
  2. Check time sources, last sync, offset and dispersion.
  3. Check steps, VM migration, OS/daemon changes.
  4. Determine whether lease safety bound remains valid.
  5. Inspect LWW future writes, TTL, auth/certificate failures.

CONTAIN
  6. Withdraw lease-sensitive workers if bound is broken.
  7. Stop destructive cleanup that needs trusted time.
  8. Preserve source versions/terms/operation IDs.
  9. Rate-limit retries and protect unknown commits.

RECOVER
 10. Restore trusted sync under OS/database playbook.
 11. Verify authority terms and sink fencing state.
 12. Reconcile business records affected by bad timestamps.
 13. Check replica/CDC catch-up and session validity.
 14. Rejoin nodes only after time-health and ownership checks.

CLOSE
 15. Confirm application SLO and business invariants.
 16. Record evidence and root cause.
 17. Improve alerting and fault-injection coverage.
~~~

Cluster step-downs and clock fixes must follow approved procedures. This template is not an automated command script.

## 125. Runbook for Dual Leaders

~~~text
TRIGGER
  Two workers report ownership or stale writes appear.

IMMEDIATE
  Identify resource, generation, term and authority state.
  Stop unsafe writes from uncertain owners.
  Preserve trace IDs, retries and in-flight operation IDs.
  Verify coordinator quorum and network partition.
  Verify sink-side term checks and stored max token.

RECOVER
  Establish one owner through authoritative protocol.
  Reconcile both owners' committed writes.
  Fix stale or duplicate external effects with idempotency.
  Restore checkpoints/projection consistency.
  Ensure no old worker can rejoin under reused term.

VERIFY
  Old term is rejected in critical write path.
  New term progresses.
  No business invariant violated.
  Monitoring and runbook documented.
~~~

Never bulk-delete lock/lease records to "reset" if recovery could grant overlapping ownership.

## 126. When to Use Consensus Instead of Custom TTL Locks

Prefer consensus/revision-backed authorities when:

- Concurrent commits by two leaders cause severe data corruption.
- Strong ownership ordering is required.
- Network partitions or multi-region writes occur.
- Long pauses or retries are common.
- Work triggers critical external side effects.
- Recovery must prove safety after failover.
- No simple atomic DB conditional write replaces lock ownership.

A Redis expiring key may suffice for a **best-effort cache rebuild** where overlap only wastes CPU and outputs are version-guarded; it is not safe by default for preventing double charges.

## 127. Not Every Job Needs a Distributed Lease

Simpler patterns suffice when:

- Operations are idempotent and duplicates are harmless.
- Queues deliver at-least-once paired with deduplication.
- The source DB supports atomic conditional claims on records.
- Routing/partition assignment gives each shard a fixed owner.
- Parallel tasks write versioned outputs safely.
- A primary scheduler tracks durable execution IDs.

Leases are tools. Adding an unneeded distributed lease introduces extra KMS, NTP, and authority failure modes.

## 128. When an "Unknown Commit" Occurs, Timestamps Cannot Answer

A worker sends a write at 10:00:00, times out at 10:00:01, and its lease expires at 10:00:02.

Timestamps alone cannot tell whether the write committed before lease expiry. The server might have committed before the response dropped, or committed late.

Use:

- Stable operation IDs.
- Authoritative outcome lookups / reconciliation.
- Transaction commit semantics.
- Idempotency markers.
- Fencing and business version guards.
- Outbox/ledgers where needed.

**A timeout is a client observation**, never proof of a database abort.

## 129. Cross-Region Clocks Do Not Create an Automatic Global Leader

Two regions have tight NTP/PTP sync yet lose connectivity to each other. Both can keep accepting local writes.

If the domain demands a single global owner:

- Designate a single writer region via authority.
- Run consensus/quorum across configured failure domains.
- Enforce fencing at the authoritative sink.
- Define explicit failover policies.
- Prevent stale-owner side effects.
- Define conflict reconciliation and auditing if concurrent writes are permitted.

NTP does not create networks, quorums, or atomic multi-region commits.

## 130. Ordering-Source Reference Table

| What you need to know | Appropriate source | Never substitute |
|---|---|---|
| How long a request took | Monotonic elapsed time | Wall-time delta across clock steps |
| When a user created a record | Server `Instant` | Global transaction order |
| Which aggregate state is newer | Source version | Client-supplied `createdAt` |
| Next event in one partition | Broker offset | Timestamps from other partitions |
| How far CDC has applied | Source log / resume position | Consumer local wall clock |
| Resource owner | Authority term / lease | Local boolean `isLeader` |
| May a stale owner write? | Sink-side fencing / commit gate | "I just renewed" |
| Has a token expired? | Trusted wall-expiry policy | Redis background TTL cleanup |
| Exactly one payment? | Business idempotency / ledger | Lease TTL alone |
| Reportable data age? | Source versions + time bounds | Raw timestamp subtraction |

## 131. Top 30 Common Mistakes

1. Measuring benchmark latency with `System.currentTimeMillis()`.
2. Persisting `System.nanoTime()` as an expiry across JVM restarts.
3. Equating UTC configuration with clock accuracy.
4. Treating `last_offset` from NTP as a hard upper bound.
5. Forgetting pairwise skew can reach the sum of two nodes' bounds.
6. Ignoring accumulated drift during unsynchronized holdover.
7. Stepping clocks arbitrarily while services hold leases.
8. Using `updatedAt` instead of an atomic version.
9. Comparing Kafka offsets across different partitions.
10. Treating `ObjectId`/ULID sorting as commit order.
11. Using DynamoDB TTL deletion as a lock authority.
12. Relying on MongoDB's TTL monitor for instant permission revocation.
13. Unlocking Redis with `DEL` without checking the owner token.
14. Renewing Redis locks without checking the owner token.
15. Treating async-replicated Redis locks as consensus locks.
16. Trusting `isLeader=true` after a long GC pause.
17. Starting a full lease TTL timer upon receiving a delayed response.
18. Passing the latest fencing token inside callbacks from older work.
19. Dropping business CAS because a fencing token exists.
20. Retrying stale-owner errors like transient network timeouts.
21. Reusing terms after an authority restore.
22. Skipping sink checks when the authority issues a new term.
23. Treating timeouts as proof of DB write rollback.
24. Confusing heartbeat success with job progress or safety.
25. Omitting TTL cleanup lag from authorization tests.
26. Fixing negative lag telemetry by taking `abs()`.
27. Monitoring only cluster-average offset, hiding outlier nodes.
28. Setting huge JWT leeway to mask broken host time sync.
29. Skipping network-partition and zombie-worker tests.
30. Assuming a bigger lease TTL fixes race conditions.

## 132. Application Specifications Should Pick Tailored Fallbacks

| Data / operation | Behavior when clock sync degrades | Why |
|---|---|---|
| Public catalog reads | Serve per freshness policy | No exclusive write needed |
| Billing / ledger writes | Fail closed / authoritative condition | Must never double-charge |
| Inventory reservations | Conditional source write | Clock skew must not break invariants |
| Search reindex | Postpone / retry | Overlap wastes resources |
| User session validation | Trusted expiry policy; fail closed on doubt | Security time boundary |
| TTL cleanup | Pause destructive jobs if bounds break | Prevent premature deletion |
| Lease-based leader | Withdraw / revalidate authority | Block stale owners |
| CDC consumer | Continue by offset/idempotency if safe | Log order can be clock-independent |
| Audit / event-time ingest | Record uncertainty and provenance | Preserve best-effort forensics |

No single fallback suits every service. Safety and business requirements dictate behavior.

---

## 133. Safety Test Suite for Clocks and Leases

Before enabling a lease design in production, test **in an isolated environment** across these scenarios:

| Scenario | What to inject | What to assert |
|---|---|---|
| Fast clock | Worker A runs 2s fast | Cannot claim ownership early against protocol |
| Slow clock | Worker A runs 2s slow | Stops critical writes after revocation |
| Wall step backward | Step wall clock backward | Local durations stay accurate; owner revalidates |
| Wall step forward | Step clock forward | No premature deletions or runaway jobs |
| Time-source outage | Sever trusted NTP in test | Holdover bound enforced; fail-closed past limit |
| Long JVM pause | Pause A > lease TTL | B progresses; stale A cannot commit unlawfully |
| Lost renewal reply | Authority renews, response drops | A does not assume success |
| Unknown acquire | Acquire response drops | No second conflicting grant/owner |
| Network partition | A isolated from authority, sees sink | A blocked at write commit gate |
| Coordinator failover | Authority restarts / changes term | Terms never reuse |
| Sink snapshot rollback | Restore old high-water token | Stale owner still rejected |
| Redis failover | Unreplicated primary lock lost | No double execution of critical effects |
| Delayed TTL cleanup | Expired item stays on disk | Business expiry still rejects access |
| Future timestamp | Cassandra client sends far-future stamp | Future-winner anomaly detected |
| Negative cross-host lag | Opposite-signed clocks | Telemetry does not fake lag |

Never manipulate clocks on **production hosts** for testing. Time services, auth, and databases share that infrastructure.

## 134. Assert Safety, Not Just Availability

A sound fault test checks two categories:

**Safety assertions**

- Two conflicting commits never both succeed when prohibited by protocol.
- Stale owner tokens are rejected at the authority term/commit gate.
- Inventory never oversells.
- Same operation ID never double-charges.
- Tombstoned documents never resurrect.
- Expired sessions are rejected per policy.
- Data is never purged early by a fast clock.

**Liveness assertions**

- After A loses ownership, B acquires work within recovery budget.
- Once authority quorum returns, the cluster resumes processing.
- Jobs never deadlock or stay quarantined indefinitely.
- Backlogs and CDC advance and reconcile.
- Clients receive clear outcomes or an API to look up unknown operations.

If a test only asserts "B succeeded," it has not proven A was blocked.

## 135. A Test Harness for Zombie Holders

Pseudocode:

~~~text
authority = FakeLeaseAuthority()
sink = SinkWithTermGate()

grantA = authority.acquire(resource="r1", holder="A")
pause("A")

advanceAuthorityClockBeyondAExpiry()
grantB = authority.acquire(resource="r1", holder="B")
sink.installAuthorizedTerm(grantB.term)
sink.apply(term=grantB.term, mutation="B update")

resume("A")
result = sink.apply(term=grantA.term, mutation="A old update")

assert result == STALE_OWNER
assert sink.value == "B update"
```

`installAuthorizedTerm` represents **the real protocol informing the sink of the new term**. Never assume such a function exists automatically in MongoDB, DynamoDB, or Redis. If production remembers only the highest token seen upon writes, you must test **A writing before B** to uncover the fencing gap.

## 136. Testing Lost Renewal Responses

Two cases:

~~~text
Case 1:
  A sends renew.
  Authority commits renewal.
  Response is lost.

Case 2:
  A sends renew.
  Request never reaches authority.
  Client receives timeout.
```

In both cases, A sees only **unknown outcome** and cannot tell from the timeout whether the lease renewed.

Assertions:

- Worker obeys a conservative local deadline.
- An owner/term reconciliation path exists.
- Critical work halts if unverified before the window closes.
- No duplicate external side effects fire.
- `unknown` is never coerced to `true`.

## 137. Time Synchronization Test Program

A deployment can combine:

1. **Unit tests:** Java `Clock.fixed` / `Clock.offset`.
2. **Driver integration:** test conflicts, versions, and TTLs in a NoSQL sandbox.
3. **Virtual clock / fault injection:** host tests for skew, steps, and holdover.
4. **Coordination tests:** lease pauses, losses, renewals, and network partitions.
5. **Disaster recovery:** restore skewed authority/sink snapshots.
6. **Soak / load tests:** contention, GC pauses, retry storms, and high clock offset.
7. **Security:** expired JWTs, certificate validity, and untrusted timestamps.
8. **Observability:** verify metrics/alerts trigger and runbooks work.

Record **OS/JVM/driver/DB versions, topology, fault durations, and assertions** so every test is reproducible.

## 138. Time-Feature Selection Matrix by NoSQL Engine

| Capability | Cassandra | MongoDB | DynamoDB | Redis |
|---|---|---|---|---|
| Write timestamp | Timestamp-driven reconciliation semantics | App `Date` differs from logical cluster time | App timestamp attribute if stored | App value/clock; server expiration separate |
| TTL cleanup | Cell/row TTL and tombstone semantics | Background TTL index cleanup | Async item deletion | Server-side key expiration |
| Atomic conditional update | LWT within scope | Single-document atomic filter/update | `ConditionExpression` | Commands/Lua within scope |
| Multi-record transaction | Limited by primitives/versions | Multi-doc tx where supported | `TransactWriteItems` within limits | `MULTI`/`EXEC` within Redis scope |
| Leader / lock | Client clock is not a default lease | Lease document needs dedicated protocol | Conditional lease needs clock assumptions | `SET NX PX` has limitations |
| Ordering metadata | Partitions, consistency, timestamps | Oplog / `clusterTime` / resume tokens | Stream sequences / shards | Stream IDs per stream |
| Clock dependencies | LWW timestamps, TTLs | Audit `Date`/TTLs; never confuse with logical order | Epoch-second TTLs, conditional times | Key expiry/TTL, failover behavior |

This is a **conceptual map**, not a complete feature matrix. Verify exact APIs, transaction/consistency scope, and version behavior before production design.

---

## 139. Exercise A — Skew Between Two Nodes

Node A runs 80 ms fast and Node B runs 90 ms slow relative to the same UTC reference.

**Question:** What is the relative skew?

**Solution:** \(80-(-90)=170\) ms. Two nodes each within 100 ms of UTC can still exhibit pairwise skew exceeding 100 ms.

## 140. Exercise B — Bound When Both Hosts Carry Error

Assume each host has a **proven** clock error of at most ±60 ms.

**Question:** What is the pairwise skew bound?

**Solution:** At most \(60+60=120\) ms under the model, before accounting for unmodeled errors.

## 141. Exercise C — Drift Accumulation

Assumed maximum drift is 50 ppm; the host loses sync for 10 minutes.

**Question:** Roughly how much additional error can accumulate?

**Solution:**

\[
600\times50/10^6=0.03\text{ s}=30\text{ ms}
\]

## 142. Exercise D — Holdover Exceeding Tolerance

Last trustworthy bound was 20 ms, drift is 50 ppm, and the host loses sync for 40 minutes. The protocol allows at most 100 ms uncertainty.

**Question:** Is the protocol assumption still valid?

**Solution:** Drift adds up to 120 ms, totaling ~140 ms before other errors. The node must not run the protocol assuming a 100 ms bound still holds.

## 143. Exercise E — UTC and Time Zones

An event stores `2026-11-14T08:00:00Z`.

**Question:** What time does it display in `Asia/Ho_Chi_Minh`?

**Solution:** 15:00 on 2026-11-14 (`+07:00`). The underlying instant is unchanged.

## 144. Exercise F — Cross-Process Monotonic Clocks

A sends its JVM `System.nanoTime()` to B to serve as an absolute lease expiration.

**Question:** Is this valid?

**Solution:** No. `nanoTime` is an elapsed-time counter with an arbitrary origin, non-comparable across JVMs or hosts.

## 145. Exercise G — Wall Clock for Latency

A GET takes 100 ms, and mid-call the host wall clock steps backward by 1 second.

**Question:** What can subtracting `currentTimeMillis()` yield?

**Solution:** Negative/corrupt duration; use monotonic elapsed time.

## 146. Exercise H — Small Offset Yet Lost Sync

`chronyc tracking` shows a tiny last offset, yet the time source has been unreachable for 2 hours.

**Question:** Does that prove the clock remains within bound?

**Solution:** No. Inspect holdover age, drift bounds, dispersion, reference trust, and time since last valid sync.

## 147. Exercise I — Cluster-Wide Faulty Time Server

Every host syncs to one misconfigured NTP server running 10 seconds off.

**Question:** Does near-zero pairwise skew prove UTC accuracy?

**Solution:** No. All hosts share the bad source; verify reference trust and independent checks.

## 148. Exercise J — Lamport Order

Lamport timestamp of `a` = 5, of `b` = 8.

**Question:** Can you conclude `a` *happened-before* `b`?

**Solution:** No. *Happens-before* implies smaller timestamps, not the converse.

## 149. Exercise K — HLC Instead of Transactions?

Two services write concurrent values, both tagged with HLCs.

**Question:** Does an HLC prevent lost updates automatically?

**Solution:** No. You need CAS, transactions, or conflict protocols; HLC is ordering metadata, not an atomic commit.

## 150. Exercise L — Larger `ObjectId`

Document A's `ObjectId` sorts greater than B's.

**Question:** Did A definitely commit after B?

**Solution:** No. `ObjectId` timestamps/generation do not equal commit order.

## 151. Exercise M — LWW and a Fast Clock

Node A running 5 seconds fast writes `status=PENDING`; two real seconds later, B writes `PAID` with a lower timestamp.

**Question:** Which status can timestamp LWW keep?

**Solution:** `PENDING` can win despite happening earlier in real time. Use domain versions and atomic state transitions.

## 152. Exercise N — Future Timestamps in Cassandra

A Cassandra client sends a write timestamp far in the future.

**Question:** What happens?

**Solution:** Subsequent normal writes carry smaller timestamps and lose reconciliation; fix timestamp sources and run corrective repair per engine semantics.

## 153. Exercise O — MongoDB `Date` vs `clusterTime`

An app uses client-assigned `createdAt` instead of `clusterTime` to order write history.

**Question:** Is that sufficient?

**Solution:** No for commit/causal ordering. Wall timestamps and logical cluster metadata have different meanings and scopes.

## 154. Exercise P — MongoDB TTL

A session expired, yet its document remains because the TTL monitor has not swept it.

**Question:** May the app keep authorizing it?

**Solution:** No if business policy considers it expired. Enforce trusted expiry checks on read/auth paths.

## 155. Exercise Q — DynamoDB TTL Milliseconds

A TTL field expects epoch seconds, yet the client writes epoch milliseconds.

**Question:** What is the risk?

**Solution:** Wrong unit/range prevents expected expiration cleanup. Use `Instant.getEpochSecond()` and unit-explicit schemas.

## 156. Exercise R — Redis Expired Key and Leadership

A acquires `SET NX PX` for 10s, pauses 20s, and B acquires the lock. A resumes.

**Question:** Does A still hold authority to update the business database?

**Solution:** Cannot be assumed from old flags/tokens; requires authority, fencing, sink guards, and idempotency.

## 157. Exercise S — Delayed Redis Unlock

A sends `DEL lock:key` after B already acquired the key.

**Question:** What is wrong?

**Solution:** Unconditional unlock deletes B's lock. Use atomic compare-and-delete with a unique owner token.

## 158. Exercise T — Delayed Lease Response

Authority grants a 10s TTL, response arrives 8s later, and the worker starts a 10s timer upon receipt.

**Question:** What goes wrong?

**Solution:** The worker can operate 8s past authority expiration. Subtract elapsed/uncertainty per safe lease protocols.

## 159. Exercise U — Unseen Fencing Token

B receives token 72 but has not written to the sink yet. A writes with token 71 before B; the sink stores `maxToken=71`.

**Question:** Does `token >= maxSeen` at the sink stop A?

**Solution:** No. You need an authority/term gate or lease correctness proof closing the gap before B's first write.

## 160. Exercise V — JVM Pause

A holds a 10s lease, pauses 20s in GC, and B acquires ownership at 10s.

**Question:** Is `volatile isLeader` sufficient?

**Solution:** No. A resumes seeing the stale flag; you need revalidation/stop plus sink-side fencing/conditional writes.

## 161. Exercise W — Renewal Timeout

A worker sends a renewal request and receives no reply.

**Question:** What can it conclude?

**Solution:** Unknown outcome—neither certain success nor failure. Reconcile or halt critical work before the local safety deadline.

## 162. Exercise X — Fencing Token Reset After Restart

An authority previously issued token 500, restarts, and issues token 1.

**Question:** Is token 1 valid to fence stale holders?

**Solution:** No for the same resource/generation. Maintain durable monotonic terms or advance generation/epoch.

## 163. Exercise Y — Partial-Network Split-Brain

A loses access to the coordinator yet reaches the DB; B holds coordinator quorum.

**Question:** Does a `kill-A` unit test cover this?

**Solution:** No. Test a live zombie A trying to write after B holds the new term.

## 164. Exercise Z — Leases and Payments

A sends a payment without receiving an ACK, loses its lease, and B retries under a new term.

**Question:** Does fencing inside MongoDB prevent a double charge at the payment gateway?

**Solution:** No. Use stable business payment idempotency keys and provider outcome reconciliation.

## 165. Exercise AA — Expired Tokens and a Slow Clock

A JWT verifier runs 3 minutes slow.

**Question:** What is the risk?

**Solution:** Accepts tokens already expired in real time; enforce time sync, tight leeway, and revocation controls.

## 166. Exercise AB — Local-Time Schedules

A scheduler triggers at 02:30 in a DST region.

**Question:** Can 02:30 disappear or occur twice?

**Solution:** Yes per timezone rules. Define gap/overlap/misfire handling and job idempotency.

## 167. Exercise AC — Commit Timeouts

A write is sent before lease expiry, times out on the client, and the lease then expires.

**Question:** Does that prove the write did not commit?

**Solution:** No. Inspect operation ID / transaction outcomes rather than blindly re-issuing non-idempotent writes.

## 168. Exercise AD — Kafka Offsets

Offset 100 in partition 0 and offset 100 in partition 1.

**Question:** Do they share a global order?

**Solution:** No. Offsets are per-partition, not UTC timestamps or source entity versions.

## 169. Exercise AE — Negative CDC Lag

Producer runs 300 ms fast, consumer 200 ms slow, true transit 50 ms.

**Question:** What does naive lag subtraction produce?

**Solution:** `-450 ms` due to skew; use source positions and uncertainty bounds rather than treating it as negative latency.

## 170. Exercise AF — Higher-Accuracy PTP

A cluster achieves sub-microsecond PTP sync.

**Question:** Can you drop conditional updates when selling the last item?

**Solution:** No. Clock precision never replaces atomicity or coordination protecting invariants.

## 171. Exercise AG — Key Reuse and Generations

Resource ID P is deleted at generation 1, term 100; recreated at generation 2, term 1.

**Question:** Is comparing 100 and 1 as a continuous sequence valid?

**Solution:** No. Track `(generation, term)` per authority and identity lifecycle.

## 172. Exercise AH — Restoring Fencing High-Water Marks

Sink restores to `maxToken=70` while authority sits at term 73.

**Question:** May writers resume immediately?

**Solution:** Not by default. Recovery must align epochs/high-water marks, block old workers, and verify term guards.

## 173. Exercise AI — Retrying Stale Tokens

The sink returns `STALE_OWNER` for token 71 while current term is 72.

**Question:** Does retrying token 71 with backoff help?

**Solution:** No; the stale token is permanently invalid. Halt work, reconcile, and never swap the new term onto stale work.

## 174. Exercise AJ — Clock Steps and Cleanup

A node clock jumps forward one hour and cleanup deletes every record with `expiresAt <= now`.

**Question:** What is the risk?

**Solution:** Premature data deletion. Halt destructive jobs when clocks are untrusted; use authority/conditional guards and backup restores.

## 175. Exercise AK — Leader Election vs Business Version

Event A carries lease term 8 and aggregate version 40; Event B carries term 9 and aggregate version 39.

**Question:** Should B be discarded simply because 39 < 40?

**Solution:** Check protocol rules: terms and business versions are separate axes. B may fail business CAS while A is a stale owner. Enforce distinct rules for both rather than comparing unrelated numbers.

## 176. Exercise AL — `last_offset` and Source Trust

Hosts report zero offset against the same misconfigured time server.

**Question:** Does that prove timestamps match UTC?

**Solution:** No; the shared upstream may be wrong. Verify independent trusted references and source health.

## 177. Exercise AM — Fixing NTP by "Stepping"

A production clock drifts by 2 minutes. An operator wants to step the leader immediately.

**Question:** What must be checked first?

**Solution:** Lease/TTL/timestamp/auth assumptions, upstream time validity, runbook steps, and leader withdrawal/rejoin plans—never step blindly at the risk of data corruption.

## 178. Exercise AN — Computing a Safety Budget

Node A has a 60 ms bound, Node B has 70 ms, and extra network/measurement margin is 30 ms.

**Question:** What is the conservative model relative bound?

**Solution:** \(60+70+30=160\) ms—provided those values are real proven bounds, and never treated alone as a complete lease safety proof.

---

## 179. Designer and Operator Checklist

**Clocks and synchronization**

1. Are persisted timestamps stored with explicit UTC/offsets?
2. Does Java separate wall time from monotonic elapsed duration?
3. Are cross-host `nanoTime` comparisons avoided?
4. Are NTP/chrony/PTP upstream sources approved?
5. Are time-source trust and leap handling uniform?
6. Are source reachability, offset, and uncertainty monitored?
7. Are pairwise skew bounds evaluated rather than just `last_offset`?
8. Is accumulated drift accounted for during holdover/sync loss?
9. Are unexpected clock steps/slews monitored?
10. Do alerts catch unsynced nodes, missing metrics, and outliers?
11. Are container/VM host clocks monitored?
12. Are time settings locked down via config and permissions?
13. Do critical tasks fail closed when clock bounds break?
14. Are timezone, DST, and epoch-unit boundaries tested?
15. Do production clock adjustments require runbooks and approvals?

**NoSQL timestamps and TTLs**

16. Is the clock minting `createdAt`/`updatedAt` explicitly defined?
17. Are client timestamps barred from acting as commit order?
18. Are aggregate source versions used to prevent lost updates?
19. Do Cassandra clients follow clear write-timestamp rules?
20. Are far-future timestamps and clock skew monitored?
21. Are Cassandra tombstones, TTLs, and repairs operationally coordinated?
22. Are MongoDB `ObjectId`, `Date`, and `clusterTime` kept distinct?
23. Are MongoDB TTL indexes barred from acting as exact auth deadlines?
24. Does DynamoDB TTL strictly use epoch seconds?
25. Are expired-but-present DynamoDB items rejected on read/auth paths?
26. Is Redis expiration barred from acting as an automatic business lock?
27. Are event-time, publish-time, and processing-time separated?
28. Are source log positions/offsets scoped accurately?
29. Are cross-partition Kafka offsets prevented from acting as global order?
30. Are multi-region concurrent writes handled per domain rules?
31. Is cross-host latency measured with clock uncertainty in mind?
32. Are destructive cleanup jobs guarded against fast clocks?

**Leases and ownership**

33. Does an authoritative lease/leader protocol exist?
34. Are lease issuer and expiration authority explicit?
35. Are lease clock assumptions documented as bounds?
36. Do holders enforce conservative monotonic local deadlines?
37. Are grant round-trip/response delays subtracted from usable lease windows?
38. Are `renew unknown` and `renew rejected` handled distinctly?
39. Does critical work halt on lease loss or broken clock bounds?
40. Are GC pauses longer than lease TTL tested?
41. Are authority/sink network partitions tested?
42. Are fencing tokens sourced from monotonic durable storage?
43. Are tokens scoped by resource and generation?
44. Does the sink check tokens/terms atomically at commit?
45. Is the race before a new leader's first write addressed?
46. Is business version/CAS paired with fencing where needed?
47. Do external side effects carry stable idempotency keys?
48. Do lease releases and renewals check owner tokens conditionally?
49. Are unconditional Redis `DEL` unlocks banned?
50. Are Redis failover assumptions verified before relying on locks?
51. Are in-memory Java `isLeader` flags prevented from acting as authority?
52. Is term reuse prevented across authority restarts/restores?
53. Do sink restores preserve fencing high-water/epoch marks?
54. Is failover behavior defined when coordination quorum is lost?

**Observability, testing, and recovery**

55. Are per-node clock/chrony dashboards paired with leader transitions?
56. Are lease-renew errors, losses, and stale-token rejections metered?
57. Is actual task progress tracked beyond raw heartbeat success?
58. Are JVM GC pauses and network delays correlated?
59. Do alerts catch far-future timestamps and negative-lag anomalies?
60. Do audit timelines include versions, terms, and trace IDs?
61. Are forward and backward wall-clock steps tested?
62. Are NTP outages and holdover thresholds tested?
63. Is expired-but-present TTL behavior tested?
64. Are stale-owner writes after a new term tested?
65. Are lost commit/renew responses tested?
66. Are authority and sink snapshot rollbacks tested?
67. Does a fail-closed runbook exist for lease-sensitive writers?
68. Does a data-correction runbook exist for future client timestamps?
69. Is there a plan for expired JWTs/TLS certs caused by skew?
70. Are safety/liveness acceptance criteria verified independently?

## 180. Sample Time-Synchronization and Lease Contract

~~~yaml
cluster: InventoryNoSqlProduction
timePolicy:
  persistence:
    timestampRepresentation: UTCInstant
    epochUnit: explicitByField
    timezoneForDisplay: perBusinessContext
  osClock:
    trustedSources: multipleApprovedSources
    leapHandling: documented
    sourceAuthentication: accordingToThreatModel
    offsetMonitored: true
    uncertaintyMonitored: true
    stepsAlerted: true
    maximumHoldover: derivedFromDriftBudget
    unsafeClockAction: withdrawLeaseSensitiveWriters
  java:
    localDuration: System.nanoTime
    persistedTime: java.time.Instant
    injectableWallClock: true
    neverCompareNanoTimeBetweenHosts: true
  ordering:
    mutableAggregate:
      authority: sourceVersion
      mutationControl: atomicConditionalWrite
    audit:
      wallTime: serverRecorded
      traceIdAndCommitMetadata: included
    cdc:
      sourceLogPosition: tracked
      duplicateEvents: idempotent
      lateEvents: evaluatedPerPipeline
    noGlobalOrderingFromClientTimestamps: true
  ttl:
    sessionExpiry: verifyAtRead
    cleanupMayBeAsynchronous: true
    dynamodbEpochUnits: seconds
    mongodbTtlIndexIsNotAuthority: true
    redisKeyExpiryIsNotBusinessLease: true
  lease:
    resourceKey: tenantIdAndPartition
    coordinator: consensusAuthorityWhenStrictExclusivityNeeded
    monotonicLocalDeadline: conservative
    renewUnknownOutcome: stopOrReconcile
    clockBoundFailure: failClosedForCriticalWork
    term:
      source: durableMonotonicRevision
      scope: resourceAndGeneration
    sink:
      atomicFencingCheck: required
      businessVersionCas: whenNeeded
      newTermVisibilityGap: explicitlyAddressed
    sideEffects:
      stableIdempotencyKey: required
      unknownCommitReconciliation: required
  observability:
    - nodeClockOffsetAndUncertainty
    - timeSourceHealth
    - clockSteps
    - leaseAcquisitionAndRenewal
    - staleOwnerRejections
    - gcPauses
    - timestampAnomalies
    - replicaAndCdcWatermarks
  faultTests:
    - clockFastAndSlow
    - clockStepBackAndForward
    - timeSourceLoss
    - longJvmPause
    - renewalResponseLost
    - authorityNetworkPartition
    - sinkRejectsOldTerm
    - authoritySnapshotRestore
    - expiredTtlDocumentStillPresent
    - futureTimestampConflict
~~~

This YAML is a **design document**, not runnable configuration for chrony, Java, Redis, Cassandra, MongoDB, DynamoDB, or etcd. Implement and verify guarantees against your real providers, engines, and versions.

## 181. Runbook for Changing Production Clock or Lease Settings

~~~text
BEFORE
  Record current time sources, offset, uncertainty per node.
  Record current leaders, terms, lease holders and deadlines.
  Identify timestamp-LWW, TTL and cleanup-sensitive services.
  Verify backup, monitoring and data repair readiness.
  Choose maintenance window with quorum headroom.

CHANGE
  Apply OS/time-source settings according to host playbook.
  Avoid unplanned wall-clock steps.
  Withdraw/rejoin critical lease holders where appropriate.
  Keep term monotonic and sink fencing state consistent.
  Monitor p99, retries, lease renew failures and clock offset.

VERIFY
  Time-health threshold and trusted source policy pass.
  No stale holder can commit after authority transition.
  Authorization/TTL boundaries work.
  Replication/CDC and scheduled jobs progress normally.
  Unknown commits are reconciled.
  Audit result and rollback decision.
~~~

Never roll changes one node at a time blindly if doing so breaks coordination quorum. Sequence operations according to real **cluster membership and fault tolerance**.

## 182. Conclusion

In **Database No SQL**, time synchronization is an essential operational baseline, never a substitute for consistency protocols.

- **Wall clocks** serve schedules, auditing, and calendar instants; they can step or slew and require tracking timezones, units, and offsets.
- **Monotonic clocks** fit duration and deadline measurement in Java, never global persisted timestamps.
- **NTP/chrony/PTP** shrink skew, yet bounds still depend on upstream trust, dispersion, and holdover drift.
- **Logical clocks, HLCs, and commit versions** provide protocol-specific ordering semantics—never treat client wall timestamps as consensus order.
- **TTLs** handle expiration/cleanup rather than instant business authorization or hard distributed leases.
- **Leases** bound leadership/job ownership, yet GC pauses and partitions still create zombie workers.
- **Fencing tokens, terms, atomic sink checks, business CAS, and idempotency** complement one another, while pre-visibility races before the sink learns a new term must still be closed.
- **Runbooks and fault tests** must prove safety under clock jumps, lost renewals, coordinator failures, and snapshot restores—not just healthy-state throughput.

> **Good time synchronization improves observability and narrows skew. Distributed correctness comes from explicitly defining ordering, ownership, commit gates, and behavior when clock assumptions break.**

Every time you write a timestamp field or grant a lease, ask: **who mints this time, how is the error bound proven, what happens when a node pauses or partitions, and at the authoritative write point, what blocks the stale owner?** That is the foundation of safe NoSQL cluster operations.
