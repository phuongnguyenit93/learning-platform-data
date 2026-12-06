# Handling Slow Tasks, Retried Tasks, and Failed Nodes

> **Distributed Processing · DATA_PROCESSING** — When a data pipeline splits into partitions across multiple workers, completion time depends on more than average compute speed. A task may run **abnormally slow** (*straggler*), a worker may **disconnect or crash**, and the coordinator may need to **retry the same task**. If both attempts write results or an old worker keeps writing after losing ownership, even mathematically sound `SUM` logic produces wrong revenue. This lesson explains how to track **logical tasks, attempts, leases, checkpoints, output commits, and versions**, builds a Java 17 program illustrating these scenarios, and ties them into normalization, filtering, transformation, joins, grouping, aggregation, batch, streaming, state, time windows, backpressure, and reconciliation.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a **logical task/partition**, an **execution attempt**, a **worker/node**, an **intermediate partial result**, and **final publication**.
2. Analyze causes of slow tasks: **data skew**, oversized inputs, join fan-out, I/O, GC, state, checkpoints, network issues, or a degraded node.
3. Design policies for **timeouts, heartbeats, retries, backoff, speculative execution**, and **attempt caps**, avoiding launching so many duplicates that the cluster overloads further.
4. Explain why a **lost heartbeat** does not prove a worker is dead; understand **leases**, **fencing tokens/epochs**, and conditional commits to stop stale overwrites.
5. Design publication accepting **at most one winner per logical partition** within a generation and prevent retries from doubling results.
6. Handle **cross-partition** duplicates, business-state updates, wrong-cardinality joins, event-time windows, and CDC sources during retries.
7. Implement a Java 17 example simulating four partitions, a slow task, a lost node, transient errors, and duplicate completion callbacks; verify final outputs after selecting one partial per partition.
8. Apply these principles to batch, micro-batch, and distributed streaming; pinpoint checkpoints, source progress, state, and idempotent sinks.
9. Build metrics and fault-injection tests separating **completeness**, **correctness**, and **operability**.

## 2. Why One Slow Worker Can Stall an Entire Job

Suppose a batch job has four independent partitions:

```text
P0: Worker A finishes in  8 seconds
P1: Worker B finishes in 65 seconds   ← straggler
P2: Worker C finishes in  9 seconds
P3: Worker D finishes in 10 seconds
```

If results publish only once **all four partitions** finish, total completion time is close to the **slowest partition**, plus merge and commit. Fast processing on individual partitions cannot save a job held up by one straggler task.

For independent parallel tasks starting together, a conceptual view is:

\[
T_{\mathrm{stage}}\approx
\max(T_{P0},T_{P1},\ldots,T_{Pn})
+T_{\mathrm{merge}}+T_{\mathrm{commit}}.
\]

This is a **simplified model**. Real jobs also involve multi-stage dependencies, slot limits, shuffles, startup, queueing, retries, and resource scheduling.

### 2.1. Four Distinct Incident Types Commonly Confused

| Scenario | Observation | Possible Action | What Never to Infer |
|---|---|---|---|
| **Straggler** | Task still progresses, yet much slower than peers | Analyze skew/I/O; consider speculative attempt | "The worker is dead" |
| **Task failure** | Attempt throws an error or terminates | Classify error; retry within budget; log reason | "Every error is retryable" |
| **Node failure / unavailable** | Missed heartbeats, dropped connection, process exit | Reassign task to another worker; restore state | "The old task definitely has no remaining side effects" |
| **Duplicate / late completion** | Two attempts of one task or resent completion message | Accept only one winner; dedup/fence at commit | "Both look valid so add both" |

**Key takeaway:** timing/process failures and **data-semantic errors** are separate layers. You must both recover work and protect outputs from duplication or version regression.

## 3. Identifiers That Must Remain Separate

Example partition `P1` in a job:

```text
jobId               = sales-daily-2026-11-01
generation          = G17
inputSnapshot       = S42
logicalPartitionId  = P1

attempt 1:
  attemptId         = P1#1
  workerNode        = B
  state             = RUNNING / STRAGGLER

attempt 2:
  attemptId         = P1#2
  workerNode        = E
  state             = ACCEPTED

attempt 1 finishes later:
  completion        = IGNORED (P1 already has accepted result)
```

| Identifier | Scope | Purpose |
|---|---|---|
| `jobId/runId` | One execution or run of the data contract | Ties all actions and audits together |
| `inputSnapshot/manifestVersion` | Immutable source set or pinned source positions | Ensures retries read identical data |
| `logicalPartitionId` | Scope of work that must complete **logically once** | Tracks partition completeness |
| `attemptId` | One concrete execution try for a partition | Tracks retries, speculation, and side effects |
| `workerId/nodeId` | Execution resource running an attempt | Identifies slow or lost nodes |
| `leaseEpoch/fencingToken` | Current authority to commit or mutate state | Blocks stale owners from writing |
| `partialResultId` | Intermediate output of an attempt | Staging, checksums, reconciliation |
| `outputGeneration` | Complete published result set | Prevents mixing old and new batch/rebuilds |

One `logicalPartitionId` may spawn multiple attempts, yet **must never contribute multiple times to the same final result** when the contract expects each partition once.

### 3.1. Never Use `workerId` as an Idempotency Key

Worker B can process P1 and later process P3; retrying P1 may run on Worker E. Deduplicating by `workerId` fails to recognize that `P1#1` and `P1#2` are two attempts of **the same unit of work**.

A solid partial key typically includes:

```text
(jobId, manifestVersion, logicalPartitionId, algorithmVersion)
```

Staging tables can also store `attemptId`; the coordinator decides **which attempt wins**. If the algorithm or source dataset changes, mint a new **generation/contractVersion** rather than mixing under the old key.

## 4. Slow Tasks: Diagnose Root Cause Before Duplicating

### 4.1. Common Causes

1. **Data skew:** P1 holds far more records than P0; a hot tenant/key dominates data.
2. **Join fan-out:** one key matches many reference rows, multiplying one row into thousands.
3. **Sorting and shuffling:** P1 spills to disk or stalls waiting on network transfers.
4. **Garbage collection:** long JVM pauses under heap/state pressure.
5. **External dependencies:** slow HTTP/DB enrichment calls, exhausted connection pools.
6. **Node resources:** noisy CPU neighbors, degraded disks, packet loss, tight memory.
7. **Checkpointing or partial upload:** computation finishes yet state persistence or output upload drags.
8. **Configuration drift:** one worker runs a different schema, query, or slot count.
9. **Queue wait:** the task has not even started, just waiting in the scheduler; never confuse this with slow CPU execution.
10. **Oversized partition:** data boundaries were unbalanced from the start.

**A slow task does not mean a broken node.** If P1 contains 100x more data than P0, launching an identical copy on another node runs equally slowly and doubles cluster load.

### 4.2. Detecting Stragglers

Common combined signals:

- Most partitions in the stage have finished while a few drag on.
- `taskElapsedMs` is far above p50/p95 of **comparable-type, comparable-size tasks**.
- `progressRate` is unexpectedly low and not caused by queue wait.
- Host shows abnormal CPU/I/O/GC/network metrics.
- One partition has unusually high `bytesRead`, `joinOutputRows`, or `stateSize`.

Never treat a fixed rule like "over 60 seconds" as universal; a 20 GB backfill partition legitimately takes longer than a 20 MB one. Base thresholds on **observed metrics**, workloads, and SLAs.

### 4.3. When Does Speculative Execution Help?

**Speculative execution** launches an extra attempt of the **same logical task** on another worker when the active attempt looks abnormally slow. If the copy finishes first, the job ends earlier.

```mermaid
flowchart TB
    P["Logical task P1"] --> A["Attempt P1#1<br/>Slow Worker B"]
    P --> B["Speculative P1#2<br/>Worker E"]
    B --> C["P1#2 finishes first"]
    C --> D{"Coordinator<br/>picks one winner"}
    A --> E["P1#1 finishes late"]
    D --> F["Staging: only P1#2<br/>is accepted"]
    E --> G["P1#1 is ignored;<br/>not added twice"]
```

Speculation is **not** a default setting for every task:

- If **data skew** is the cause, the duplicate reads the same heavy data and stays slow.
- If source quotas or sinks are overloaded, running two copies doubles I/O pressure.
- If tasks perform non-idempotent side effects (charging cards, sending emails, mutating external APIs), speculative copies are **unsafe**.
- For stateful streaming operators, duplicating requires checkpoint/ownership/commit protocols—unlike copying a pure `map` function.
- If data was local on the original node and re-reading over the network is costly, the copy may run even slower.

**Rule:** speculate only tasks with **fixed inputs, deterministic computation, per-attempt isolated output staging**, and atomic winner selection.

## 5. Retries: A Task May Run Many Times, Yet Contribute Only Once

An attempt can fail from timeouts, dropped nodes, or network errors returning results. The coordinator must classify failures:

| Cause | Retry? | Conditions |
|---|---|---|
| Worker killed / disconnected | Usually yes | Source still readable, state recoverable, spare slot exists |
| Object storage timeout / 503 | Possible | Retry budget, backoff, pinned source version |
| Transient DB overload | Possible | Request caps to prevent retry storms |
| File checksum differs from manifest | **Never silently retry with the new file** | Investigate source version mismatch |
| Invalid JSON/schema | Never fixed by retrying | Quarantine and emit data error |
| Duplicate business ID with differing payload | Never pick latest arrival arbitrarily | Flag conflict |
| Deterministic code bug | Retrying repeatedly is futile | Fix code/tests first |
| Sink timeout after possible commit | Outcome uncertain | Inspect idempotency key / transaction before deciding |

### 5.1. Same Input Requires Same Content Identity

Retrying P1 requires identical:

```text
snapshotVersion = S42
partitionRange  = P1
referenceVersion = R7
schemaVersion = v3
algorithmVersion = a5
eventTimeScope = [start,end)
```

Never let `P1#1` read an older object version and `P1#2` read a newer object version while treating both as the same logical task. Reading the same filename or path **is not enough** to guarantee immutable contents.

### 5.2. Retry Budgets and Backoff

Bound retries by:

- Max attempts per partition (e.g., at most three attempts).
- Remaining job/stage time budget and queue wait limits.
- Cluster-wide retry rate per time unit.
- Error class (transient network vs. deterministic data error).
- Source/sink capacity and external service quotas.

```text
P2#1 → worker C lost
jittered backoff
P2#2 → worker F recovers
P2#2 → partial succeeds
```

If 2,000 partitions retry instantaneously after a cluster hiccup, read/write traffic multiplies. Throttle via admission control, concurrency caps, rate limits, and backpressure.

### 5.3. Lost ACK Does Not Mean the Task Failed

Consider:

```text
Worker A writes partial P0 successfully
Coordinator accepts P0
ACCEPT response packet drops
Worker A resends P0 completion notice
```

The second notice must return **already accepted/exists**, adding no second contribution. Similarly, if both `P0#1` and `P0#2` complete, the coordinator must never add both.

Enforce this guarantee at the **authoritative commit point**, never solely in a worker's transient memory.

## 6. Failed Nodes: Heartbeats, Leases, and Network Assumptions

### 6.1. Node-Loss Detection Is Never Exact

A coordinator may monitor heartbeats:

```text
Worker C sends heartbeats every 2 seconds
Coordinator hears nothing for 10 seconds
→ marks worker C as SUSPECT/UNAVAILABLE
→ schedules recovery retry for its tasks
```

These numbers are examples, not universal settings.

Heartbeats get delayed by network partitions, GC pauses, CPU starvation, or coordinator slowness itself. A node **may still be executing its task** even when the coordinator loses sight of it. Therefore **write fencing** is mandatory rather than just "trusting the old worker is dead."

### 6.2. Leases and Fencing Tokens

A **lease** grants time-bounded ownership under a protocol. When a lease expires or transfers, the coordinator grants ownership to a new worker. Yet the old worker may keep running unaware it lost authority.

A common safeguard uses **monotonically increasing fencing tokens/epochs** per ownership grant:

```text
P2 / owner=C / fencingEpoch=11
Coordinator misses C's heartbeats, reassigns:
P2 / owner=F / fencingEpoch=12

Worker C tries to write with epoch=11 → rejected by storage/sink
Worker F writes with epoch=12        → accepted
```

**The decisive check happens where outputs are written**, typically via transactions or conditional writes. Passing an epoch in messages without checking it at the sink fails to stop stale writers.

Also distinguish:

- **Attempt number:** task retry counter, often purely coordination metadata.
- **Fencing epoch:** token issued and enforced by an **authoritative** ownership mechanism.
- **Business version:** version of an order or domain record.
- **Output generation:** version of the entire published report.

Never equate "highest attempt number" with an order's business version.

### 6.3. Split-Brain and Coordinator Failover

If two coordinators both believe they are leader, both may dispatch tasks or commit outputs. Require authoritative leader election/transactions, epochs, and state-update checks.

A newly elected coordinator must reload **durable state**: which partitions are accepted, which generation is published, and which source checkpoints hold. Relying solely on an in-memory `HashMap` inside the old coordinator causes failover to reprocess/double-write incorrectly.

### 6.4. Canceling Old Tasks Is Only a Resource Optimization

Once `P1#2` wins, the coordinator can ask `P1#1` to cancel. However:

- Cancellation signals can arrive late.
- Threads may ignore or block interruption.
- RPCs or database transactions may already be in flight.
- A response sent earlier may still arrive after ownership changes.

Thus **cancellation never replaces idempotent commits and fencing**. It primarily frees resources sooner.

## 7. Task, Attempt, and Result Lifecycle

A suggested state machine:

```mermaid
flowchart TB
    P["Logical task PENDING"] --> R["One or more attempts RUNNING"]
    R -->|Abnormally slow| S["Additional SPECULATIVE attempt"]
    R -->|Transient error / node lost| T["Retry if budget remains"]
    S --> V["Attempt writes partial to staging"]
    T --> R
    R --> V
    V --> C{"Commit checks snapshot,<br/>partition, epoch, winner"}
    C -->|First valid| A["PARTITION ACCEPTED"]
    C -->|Winner exists| I["DUPLICATE/STALE → ignore"]
    C -->|Bad version / fenced| F["FENCED / FAILED"]
    A --> Q["All partitions present?"]
    Q -->|No| R2["Wait on remaining tasks"]
    Q -->|Yes| G["Global dedup + merge + reconcile"]
    G --> U["Staging READY → atomic publish"]
```

### 7.1. Why Is Staging Needed?

If every attempt writes directly:

```text
INSERT INTO revenue_by_region(region, amount)
VALUES ('North', 50000);
```

then `P1#1` and `P1#2` can both insert **50,000** for one event. Selecting a winner *after both have written* is too late to undo the side effect.

Better design:

1. Each attempt writes partials into isolated staging keyed by `(job,partition,attempt)`.
2. Verify snapshot, schema, checksums, counts, and partition bounds.
3. Elect one winning attempt **via transaction or CAS** on `(job,partition)`.
4. Merge only accepted partials.
5. Once all partitions complete and reconcile, publish the new **output generation** atomically.

Accepting one partial **per partition** still does not suffice if events **duplicate across partitions** or joins multiply rows. Verify **across the entire business data scope**.

### 7.2. Partials Differ from Output Generations

`Partial(P1)` may be valid while the overall job still cannot publish because P2 is unfinished. Until then, partials stay in staging; production dashboards and APIs must not read half-baked results.

A generation reaches `READY` only when every mandatory partition succeeds under the **same snapshot/algorithm**, and becomes `PUBLISHED` upon atomic pointer swap or commit transaction.

## 8. Java 17: Simulating Stragglers, Node Loss, and Clean Retries

This hands-on exercise uses an **in-memory sequential coordinator** and fixed data to simulate completion callbacks arriving **in varied orders**. It does not spin up real threads/nodes or actual heartbeats/leases/timers; it teaches the **logical decisions** determining which results are accepted across multiple attempts.

### 8.1. Data and Contract

- Four logical partitions `P0,P1,P2,P3` in simulated snapshot `S42`, each with **3 raw records** (12 total).
- Any attempt reads its exact partition and builds a `Partial` holding parsed/validated outcomes per contract, including rejected records.
- `P0#1` succeeds; `P1#1` lags, speculative `P1#2` wins, and `P1#1` reports late and is ignored.
- Worker C running `P2#1` is marked lost; a delayed callback is simulated and **FENCED**; `P2#2` runs on F and succeeds.
- `P3#1` hits a transient I/O error; `P3#2` succeeds, then its duplicate completion notice arrives and is ignored.
- The coordinator accepts **at most one partial per logical partition**. Differing content for the same partition/snapshot triggers a conflict rather than picking randomly.
- Duplicate `eventId` `E02` appears in **both P0 and P1**, requiring **global dedup after selecting winning partials**. This simulation centralizes dedup; production can shuffle by `eventId` or use a state store.
- Only `PAID` counts toward revenue; `CANCELLED` is filtered out. Region snapshot maps `C01→North`, `C02→South`; `C99` is unmatched.
- Group by **5-minute UTC tumbling windows from event time** using `Instant`; amounts are integer VND, non-negative, yet policy accepts only **positive** amounts.
- The job publishes only when **all four partitions** are present, share `S42`, and reconcile counts/totals.

### 8.2. Fixed Source Table

| Partition | Event | Customer | Status | Amount (VND) | Event time (UTC) | Meaning |
|---|---|---|---|---:|---|---|
| P0 | E01 | C01 | PAID | 100000 | 09:00:10 | North / 09:00 window |
| P0 | E02 | C02 | PAID | 80000 | 09:01:00 | South / 09:00 |
| P0 | E03 | C01 | CANCELLED | 40000 | 09:03:00 | Business filter |
| P1 | E04 | C01 | PAID | 50000 | 09:02:00 | North / 09:00 |
| P1 | E05 | C02 | PAID | 70000 | 09:06:00 | South / 09:05 |
| P1 | E02 | C02 | PAID | 80000 | 09:01:00 | Duplicate E02 from P0 |
| P2 | E06 | C01 | PAID | 30000 | 09:07:00 | North / 09:05 |
| P2 | E07 | C99 | PAID | 20000 | 09:02:20 | Missing reference |
| P2 | E08 | C02 | PAID | `"bad"` | 09:04:00 | Invalid amount |
| P3 | E09 | C01 | PAID | 20000 | 09:05:15 | North / 09:05 |
| P3 | E10 | C02 | PAID | 40000 | 09:09:00 | South / 09:05 |
| P3 | E11 | C02 | PAID | 60000 | 09:04:10 | South / 09:00 |

Data has **12 raw**, **1 invalid**, **1 global duplicate**, **1 filtered**, **1 unmatched**, and **8 included events**. True total is **450,000 VND** across four `(windowStart,region)` groups.

### 8.3. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class DistributedAttemptsDemo {
    enum Status { PAID, CANCELLED }

    record RawOrder(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Order(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(Order order) implements ParseResult {}
    record Bad(String eventId, String reason) implements ParseResult {}

    record Task(
        String partitionId, String snapshotId, List<RawOrder> rows
    ) {
        Task {
            rows = List.copyOf(rows);
        }
    }

    record Attempt(
        String partitionId, int number, String node, String snapshotId
    ) {}

    record Partial(
        String partitionId, String snapshotId, List<ParseResult> rows
    ) {
        Partial {
            rows = List.copyOf(rows);
        }
    }

    record Enriched(Order order, String region) {}
    record GroupKey(Instant start, String region) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }

    static String normalize(String text) {
        return text == null
            ? null : text.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String id = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String statusText = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Bad("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Bad(id, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Bad(id, "MISSING_CUSTOMER");
        if (!"PAID".equals(statusText)
                && !"CANCELLED".equals(statusText))
            return new Bad(id, "INVALID_STATUS");

        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+"))
            return new Bad(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Bad(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null
                || raw.occurredAtText().isBlank())
            return new Bad(id, "MISSING_TIMESTAMP");

        try {
            Instant eventTime = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();

            return new Good(new Order(
                id, orderId, customerId,
                Status.valueOf(statusText), amount, eventTime));
        } catch (DateTimeParseException ex) {
            return new Bad(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static Partial buildPartial(Task task) {
        return new Partial(
            task.partitionId(), task.snapshotId(),
            task.rows().stream()
                .map(DistributedAttemptsDemo::parse)
                .toList());
    }

    static final class Coordinator {
        private final Map<String, Task> manifest = new TreeMap<>();
        private final Map<String, Partial> accepted = new TreeMap<>();
        private final Map<String, Integer> attemptNumbers =
            new HashMap<>();
        private final Set<Attempt> issued = new HashSet<>();
        private final Set<Attempt> failed = new HashSet<>();
        private final Set<String> offlineNodes = new HashSet<>();

        private int attemptsStarted;
        private int acceptedCount, ignoredCount, fencedCount;
        private int failedCount, lostNodes;

        Coordinator(List<Task> tasks) {
            for (Task t : tasks) {
                if (manifest.putIfAbsent(
                        t.partitionId(), t) != null) {
                    throw new IllegalArgumentException(
                        "DUPLICATE_PARTITION " + t.partitionId());
                }
            }
        }

        Attempt start(String partition, String node) {
            Task task = manifest.get(partition);
            if (task == null || accepted.containsKey(partition)
                    || offlineNodes.contains(node)) {
                throw new IllegalStateException(
                    "CANNOT_START " + partition);
            }

            int number = attemptNumbers.merge(
                partition, 1, Integer::sum);
            Attempt attempt = new Attempt(
                partition, number, node, task.snapshotId());
            issued.add(attempt);
            attemptsStarted++;
            System.out.printf(
                "START %s#%d %s%n",
                partition, number, node);
            return attempt;
        }

        void nodeLost(String node) {
            if (offlineNodes.add(node)) {
                lostNodes++;
            }
            System.out.println("NODE_LOST " + node);
        }

        void markFailed(Attempt attempt, String reason) {
            if (!issued.contains(attempt) || !failed.add(attempt)) {
                throw new IllegalStateException(
                    "UNKNOWN_OR_ALREADY_FAILED_ATTEMPT");
            }
            failedCount++;
            System.out.printf(
                "FAILED %s#%d %s%n",
                attempt.partitionId(), attempt.number(), reason);
        }

        void finish(Attempt attempt, Partial partial) {
            if (!issued.contains(attempt)) {
                throw new IllegalStateException(
                    "UNISSUED_ATTEMPT");
            }
            if (offlineNodes.contains(attempt.node())
                    || failed.contains(attempt)) {
                fencedCount++;
                System.out.printf(
                    "FENCED %s#%d %s%n",
                    attempt.partitionId(), attempt.number(),
                    attempt.node());
                return;
            }

            Task expected = manifest.get(attempt.partitionId());
            if (expected == null
                    || !expected.snapshotId().equals(
                        attempt.snapshotId())
                    || !expected.snapshotId().equals(
                        partial.snapshotId())
                    || !attempt.partitionId().equals(
                        partial.partitionId())
                    || expected.rows().size() != partial.rows().size()) {
                throw new IllegalStateException(
                    "PARTIAL_MANIFEST_MISMATCH");
            }

            Partial previous = accepted.putIfAbsent(
                attempt.partitionId(), partial);
            if (previous != null) {
                if (!previous.equals(partial)) {
                    throw new IllegalStateException(
                        "CONFLICTING_PARTIAL");
                }
                ignoredCount++;
                System.out.printf(
                    "DUPLICATE_IGNORED %s#%d %s%n",
                    attempt.partitionId(), attempt.number(),
                    attempt.node());
                return;
            }

            acceptedCount++;
            System.out.printf(
                "ACCEPT %s#%d %s%n",
                attempt.partitionId(), attempt.number(),
                attempt.node());
        }

        boolean complete() {
            return accepted.keySet().equals(manifest.keySet());
        }

        List<ParseResult> acceptedRows() {
            if (!complete()) {
                throw new IllegalStateException(
                    "MISSING_PARTITION");
            }
            // Read accepted partials ONLY; NEVER read all attempts.
            return manifest.keySet().stream()
                .flatMap(id -> accepted.get(id).rows().stream())
                .toList();
        }

        void summary() {
            System.out.printf(
                "logicalTasks=%d attemptsStarted=%d accepted=%d " +
                "ignored=%d fenced=%d failedAttempts=%d " +
                "nodeFailures=%d complete=%s%n",
                manifest.size(), attemptsStarted, acceptedCount,
                ignoredCount, fencedCount, failedCount,
                lostNodes, complete());
        }
    }

    static Instant windowStart(Instant time) {
        long seconds = Math.floorDiv(
            time.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(seconds);
    }

    static RawOrder row(
        String eventId, String orderId, String customer,
        String status, String amount, String time
    ) {
        return new RawOrder(
            eventId, orderId, customer, status, amount, time);
    }

    public static void main(String[] args) {
        String snapshot = "S42";

        List<Task> tasks = List.of(
            new Task("P0", snapshot, List.of(
                row("E01", "O101", "C01", "PAID", "100000",
                    "2026-11-01T09:00:10Z"),
                row("E02", "O102", "C02", "PAID", "80000",
                    "2026-11-01T09:01:00Z"),
                row("E03", "O103", "C01", "CANCELLED", "40000",
                    "2026-11-01T09:03:00Z")
            )),
            new Task("P1", snapshot, List.of(
                row("E04", "O104", "C01", "PAID", "50000",
                    "2026-11-01T09:02:00Z"),
                row("E05", "O105", "C02", "PAID", "70000",
                    "2026-11-01T09:06:00Z"),
                row("E02", "O102", "C02", "PAID", "80000",
                    "2026-11-01T09:01:00Z")
            )),
            new Task("P2", snapshot, List.of(
                row("E06", "O106", "C01", "PAID", "30000",
                    "2026-11-01T09:07:00Z"),
                row("E07", "O107", "C99", "PAID", "20000",
                    "2026-11-01T09:02:20Z"),
                row("E08", "O108", "C02", "PAID", "bad",
                    "2026-11-01T09:04:00Z")
            )),
            new Task("P3", snapshot, List.of(
                row("E09", "O109", "C01", "PAID", "20000",
                    "2026-11-01T09:05:15Z"),
                row("E10", "O110", "C02", "PAID", "40000",
                    "2026-11-01T09:09:00Z"),
                row("E11", "O111", "C02", "PAID", "60000",
                    "2026-11-01T09:04:10Z")
            ))
        );

        Coordinator c = new Coordinator(tasks);
        Attempt p0a1 = c.start("P0", "A");
        Attempt p1a1 = c.start("P1", "B");
        Attempt p2a1 = c.start("P2", "C");
        Attempt p3a1 = c.start("P3", "D");

        c.finish(p0a1, buildPartial(tasks.get(0)));

        // Worker C is marked offline; stale callback gets fenced.
        c.nodeLost("C");
        c.finish(p2a1, buildPartial(tasks.get(2)));

        // P3 hits transient I/O error; coordinator will retry.
        c.markFailed(p3a1, "TRANSIENT_IO");

        // P1#1 lags; new speculative attempt finishes first.
        Attempt p1a2 = c.start("P1", "E");
        c.finish(p1a2, buildPartial(tasks.get(1)));
        c.finish(p1a1, buildPartial(tasks.get(1))); // late result

        Attempt p2a2 = c.start("P2", "F");
        c.finish(p2a2, buildPartial(tasks.get(2)));

        Attempt p3a2 = c.start("P3", "G");
        Partial p3Result = buildPartial(tasks.get(3));
        c.finish(p3a2, p3Result);
        c.finish(p3a2, p3Result); // duplicate completion ACK

        c.summary();

        List<ParseResult> raw = c.acceptedRows();
        List<Bad> invalid = raw.stream()
            .filter(r -> r instanceof Bad)
            .map(r -> (Bad) r).toList();

        List<Order> valid = raw.stream()
            .filter(r -> r instanceof Good)
            .map(r -> ((Good) r).order()).toList();

        // Must dedup across P0 and P1, not just per worker.
        Map<String, Order> unique = new LinkedHashMap<>();
        int duplicateEvents = 0;
        for (Order order : valid) {
            Order before = unique.putIfAbsent(
                order.eventId(), order);
            if (before == null) continue;
            if (!before.equals(order)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID " + order.eventId());
            }
            duplicateEvents++;
        }

        List<Order> paid = unique.values().stream()
            .filter(o -> o.status() == Status.PAID)
            .toList();

        Map<String, String> reference = Map.of(
            "C01", "North", "C02", "South");

        List<Order> unmatched = paid.stream()
            .filter(o -> !reference.containsKey(o.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(o -> Optional.ofNullable(
                    reference.get(o.customerId()))
                .map(region -> new Enriched(o, region))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = included.stream().collect(
            Collectors.toMap(
                e -> new GroupKey(
                    windowStart(e.order().occurredAt()),
                    e.region()),
                e -> new Totals(1L, e.order().amount()),
                Totals::merge
            )
        );

        System.out.printf(
            "raw=%d valid=%d invalid=%d duplicateEvents=%d " +
            "unique=%d filtered=%d paid=%d unmatched=%d " +
            "included=%d groups=%d%n",
            raw.size(), valid.size(), invalid.size(),
            duplicateEvents, unique.size(),
            unique.size() - paid.size(), paid.size(),
            unmatched.size(), included.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing(
                    (Map.Entry<GroupKey, Totals> e) ->
                        e.getKey().start())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                entry.getKey().start(),
                entry.getKey().region(),
                entry.getValue().count(),
                entry.getValue().revenue().toPlainString()));

        long reportCount = report.values().stream()
            .mapToLong(Totals::count).sum();
        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString());

        invalid.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(o ->
            System.out.println("UNMATCHED " + o.eventId()));

        if (!c.complete()
                || raw.size() != invalid.size() + valid.size()
                || valid.size() != duplicateEvents + unique.size()
                || unique.size()
                   != unique.size() - paid.size() + paid.size()
                || paid.size() != unmatched.size() + included.size()
                || reportCount != included.size()
                || revenue.compareTo(
                    new BigDecimal("450000")) != 0) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }
    }
}
```

### 8.4. Expected Output

```text
START P0#1 A
START P1#1 B
START P2#1 C
START P3#1 D
ACCEPT P0#1 A
NODE_LOST C
FENCED P2#1 C
FAILED P3#1 TRANSIENT_IO
START P1#2 E
ACCEPT P1#2 E
DUPLICATE_IGNORED P1#1 B
START P2#2 F
ACCEPT P2#2 F
START P3#2 G
ACCEPT P3#2 G
DUPLICATE_IGNORED P3#2 G
logicalTasks=4 attemptsStarted=7 accepted=4 ignored=2 fenced=1 failedAttempts=1 nodeFailures=1 complete=true
raw=12 valid=11 invalid=1 duplicateEvents=1 unique=10 filtered=1 paid=9 unmatched=1 included=8 groups=4
2026-11-01T09:00:00Z | North | count=2 | revenue=150000
2026-11-01T09:00:00Z | South | count=2 | revenue=140000
2026-11-01T09:05:00Z | North | count=2 | revenue=50000
2026-11-01T09:05:00Z | South | count=2 | revenue=110000
reportCount=8 reportRevenue=450000
REJECT E08 INVALID_AMOUNT
UNMATCHED E07
```

### 8.5. Two Layers of Duplicate Prevention

There are **two distinct duplicate types** to handle separately.

**Attempt / partition layer:**

```text
P1#1 and P1#2 both read P1.
If both partials are summed:
  every record in P1 counts twice.

Coordinator ACCEPTS only one partial for P1.
```

**Business event layer:**

```text
P0 contains E02.
P1 contains E02 with identical content.
Even after picking one P0 partial and one P1 partial,
E02 still appears twice across two logical partitions.

Global dedup by eventId removes the extra copy of E02.
```

Final results require **both guarantees**, never just one.

### 8.6. End-to-End Reconciliation

```text
Logical partitions:
  required = 4
  accepted = 4
  missing = 0

Attempt execution:
  started = 7
  accepted completion reports = 4
  ignored reports = 2
  fenced reports = 1
  failed attempt (no completion report) = 1

Note: started does not equal the sum of all per-call
"completion report" statuses, since one attempt may emit
multiple completion messages or none at all.
In the demo:
  7 distinct attempts started.
  P0#1, P1#2, P2#2, P3#2 accepted;
  P1#1 returned late, P3#2 returned twice;
  P2#1 response fenced; P3#1 failed.
  4 + 1 (P1#1) + 1 (P2#1) + 1 (P3#1) = 7 distinct attempts.

Raw data after accepting exactly one partial per partition:
  raw = 12
  invalid = 1
  valid = 11

  valid = duplicateEvents + unique
        = 1 + 10

  unique = filtered + paid
         = 1 + 9

  paid = unmatched + included
       = 1 + 8

  included = SUM(report.count) = 8

09:00 North: 100000 + 50000 = 150000
09:00 South:  80000 + 60000 = 140000
09:05 North:  30000 + 20000 =  50000
09:05 South:  70000 + 40000 = 110000

reportRevenue = 150000 + 140000 + 50000 + 110000
              = 450000 VND
```

Distinguish **completion report counts** from **distinct attempts**; one attempt can resend completions due to lost ACKs, while a failed attempt sends none. Never mechanically add `accepted + ignored + fenced + failed` and equate it to attempt counts in every system.

### 8.7. Limitations of the Java Model

- `Coordinator` uses `HashMap`/`HashSet` **sequentially inside one JVM**; `finish()` is not a multi-machine atomic transaction. Production needs durable storage/transactions/CAS, leader epochs, and commit protocols.
- `nodeLost()` is a **manual orchestration event**, not real heartbeat failure detection. `FENCED` is only a simulator decision; it **cannot protect external sinks** if old workers hold direct write credentials.
- `Partial` checks `snapshotId` and row count. It **does not check source bytes/checksums**; a forged matching snapshotId with altered bytes would pass. Production must verify trusted object versions/manifests/checksums.
- `P1#1` and `P1#2` share identical input; Java assumes identical `Partial`s. If outputs differ due to impure code, shifting references, or non-deterministic sorts/tie-breakers, `CONFLICTING_PARTIAL` demands investigation.
- `acceptedRows()` pulls all outputs into one process for clarity; distributed engines **shuffle global dedup and aggregation** by key instead of holding billions of events in coordinator RAM.
- The program lacks a **real-time scheduler**, waits, retry budgets, backpressure, state checkpoints, event-time watermarks, idempotent DB sinks, and real crash recovery.
- The example uses independent payment events. For **state snapshots across revisions of the same `orderId`**, enforce business versions and retract old contributions instead of deduplicating `eventId` alone.
- `BigDecimal` handles VND here; production needs currency/precision/rounding rules and counter overflow checks.
- The demo illustrates **logical correctness**, not throughput, latency, or end-to-end exactly-once. Compilation/testing sit outside authoring steps.

## 9. When Two Valid Results Arrive for the Same Partition

### 9.1. Both Attempts Return Identical Content

```text
P1#1 → partial checksum X
P1#2 → partial checksum X
```

With fixed snapshot and algorithm and equivalent partials, the coordinator accepts one result. Never recount P1 just because two workers computed the same answer.

### 9.2. Both Attempts Return Different Results

```text
P1#1 → 3 records, sum=200000
P1#2 → 3 records, sum=210000
```

This demands investigation:

- Input mutated between attempts.
- Join reference snapshots diverged.
- Impure logic or `Instant.now()` violated contracts.
- `double` arithmetic changed across merge orders.
- Same `eventId` had conflicting source payloads.
- One attempt missed/duplicated reads or split the task improperly.

Never "pick the larger one" or "pick whoever finished later" without a proven rule. Reconcile source versions, checksums, row counts, output hashes, and lineage logs.

### 9.3. Partials Whose State Cannot Combine Naively

Partial `SUM` and `COUNT` merge via `(sum,count)` after ensuring clean partitioning. However:

- **AVG of AVGs** is wrong when partitions differ in size; retain `(sum,count)`.
- **Cross-partition `COUNT DISTINCT`** cannot sum local distinct counts when IDs appear across partitions; merge sets or compatible sketches.
- **`MIN/MAX`** merges on append-only inputs, yet deleting/updating extrema requires more than a single scalar to retract.
- **Exact median** cannot derive from `(sum,count,min,max)` alone.
- **1:N joins** multiply rows pre-aggregate; an associative sum will not cure a bad fan-out.

Associativity is a **requirement of partial merging**, not proof that the upstream pipeline preserved semantics.

## 10. When a Node Fails Right During Sink Writes

A tricky failure mode:

```text
Worker A computes P0.
Worker A sends INSERT to the database.
Database commits successfully.
Database ACK is lost.
Worker A dies.
Coordinator retries P0 on Worker B.
Worker B sends INSERT again.
```

Without an idempotency key on the write, data duplicates. Enforce protection at the **receiving sink**:

- Unique key per contribution based on `eventId` or `(job,partition,generation)` matching the grain.
- Conditional `UPSERT`/CAS by business version.
- Transactions coordinating state/offsets and outputs where feasible.
- Outbox/inbox or durable mutation logs for cross-system side effects.
- Reconciliation checking uncertain commits before retrying.

**Client timeouts or worker deaths never prove the sink failed to commit.**

### 10.1. Conceptual Winner Selection Using a Unique Constraint

```sql
-- Conceptual PostgreSQL-flavored SQL.
-- Production requires real transactions and unique constraints.
CREATE TABLE accepted_partition (
    job_id TEXT NOT NULL,
    manifest_version TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    partial_object_ref TEXT NOT NULL,
    PRIMARY KEY (job_id, manifest_version, partition_id)
);

INSERT INTO accepted_partition (
    job_id, manifest_version, partition_id,
    attempt_id, partial_object_ref
)
VALUES (
    :job_id, :manifest_version, :partition_id,
    :attempt_id, :partial_object_ref
)
ON CONFLICT (job_id, manifest_version, partition_id)
DO NOTHING;
```

The primary key enforces **one winning row per partition** across competing writers. Yet by itself it **does not**:

- Verify the partial's checksum, schema, or reference snapshot.
- Verify the writer still holds a valid epoch/lease.
- Stop an attempt from emitting **other side effects** outside this table.
- Atomically publish the whole report when only 3/4 partitions exist.
- Flag conflicting outputs between two attempts as a conflict metric.

Verify authority, integrity, and commit outcomes across the whole protocol. When `INSERT` hits a conflict, read the accepted row and compare metadata/hashes rather than assuming the whole report is published.

## 11. Recovering Stateful Streaming Is Harder Than Retrying a Batch Shard

An immutable batch task recomputes from fixed inputs. Streaming operators continuously track state, timers, and source progress:

```text
Operator keyed state:
  eventId dedup
  orderId → currentOrderVersion
  (window,region) → (count,sum)
  timers, watermark

Source progress:
  offsets/sequence per partition

Sink:
  current result version / changelog transaction
```

When a node holding operators dies, you cannot simply boot `new Worker()` with an empty `HashMap` at the **latest offset**. That wipes prior state and skips needed history.

### 11.1. Recovering From Checkpoints

Conceptual protocol:

1. Engine persists a **consistent** checkpoint of state and source positions.
2. On worker failure, coordinator locates the latest valid committed checkpoint.
3. New worker restores state, timers, watermarks, and partition assignments per engine guarantees.
4. Source replays events post-checkpoint from the aligned positions.
5. Sink applies outputs transactionally/idempotently so replays never double-count.
6. System monitors backlog, catch-up duration, and retention boundaries.

`Exactly-once` holds **only where source, state backend, and sink all participate in that protocol**. A non-idempotent external HTTP call can still execute twice.

### 11.2. Checkpoints and Offsets Must Align

Suppose P1 added `E01` to state and then crashed:

| Restored State | Restored Offset | Risk |
|---|---|---|
| Already includes E01 | Still before E01 | Replay may add E01 twice |
| Missing E01 | Already past E01 | E01 may be lost |
| Aligned state/offset pair | Matches checkpoint boundary | Sound basis for recovery per engine guarantees |

If the sink already published outside the checkpoint, also block stale outputs or out-of-order retries via `resultVersion/generation` or transactional sinks.

### 11.3. Rescaling and Re-Partitioning

When a cluster scales up/down, an `orderId` may switch owners. Persist and migrate per-key state while preventing the old owner from committing after the new owner takes over.

Migrating state, watermarks/timers, and queues depends closely on the engine. Rolling your own distributed consistency across JVMs with ad-hoc `HashMap`s will not hold up.

## 12. Event Time, Watermarks, and Slow Tasks

A slow partition worker can hold back **watermark progress** on a multi-source operator:

```text
Partition A reached eventTime 09:20
Partition B congested, only at 09:04
Partition C temporarily idle
```

If watermark logic waits on slow partitions, window `[09:00,09:05)` stays open even though A is far ahead. If B/C are marked idle too soon to force the watermark forward, resuming events become **late**.

**Task elapsed time, processing-time timeouts, and event-time watermarks are not the same thing.**

### 12.1. Wait Caps Must Never Drop Valid On-Day Events

An event with `occurredAt=09:02` delayed by backlog until `09:15` still belongs to event-time window `[09:00,09:05)`. Whether it still updates an already-emitted window depends on:

- Current watermark and allowed lateness policy.
- Remaining state / TTL.
- Whether the sink supports updates/retractions.
- Side outputs / backfill / correction paths for overly late events.

Never swap `eventTime` for processing time just to pretend an event wasn't late.

### 12.2. Speculation Does Not Replace Watermarks

Speculative copies may finish one task sooner, yet **do not prove** older event times from other sources have arrived. Never treat "a winning attempt finished" as proof that a window or accounting period is complete.

## 13. Batch, Micro-Batch, and Distributed Systems: Different Recovery Points

| Model | Work Unit | On Failure | Scope Requiring Protection |
|---|---|---|---|
| **Batch with immutable manifest** | File, range, partition, shuffle task | Retry task/attempt, recompute partial | One accepted partial per partition, exact snapshot, atomic publish |
| **Micro-batch** | Finite offset slice per batch | Replay micro-batch, restore cross-batch state | State+offset checkpoint, idempotent sink |
| **Continuous streaming** | Operator/keyed partition + state/timers | Restore checkpoint, rebalance, replay | State ownership, watermarks, event-time correctness, output versions |
| **Distributed with side effects** | External-effecting RPC/task | Commit outcome may be uncertain | Fencing, idempotency keys, transactions/outbox |
| **Backfill / rebuild** | Historical snapshot + CDC catch-up | Retry generation without overwriting live | Snapshot/H, staging, versions, conditional cutover |

### 13.1. Batch Retries Do Not Solve Global Dedup

If both P0 and P1 contain `E02`, accepting exactly **one P0 partial and one P1 partial** still leaves two copies of `E02`. Deduplicate globally by `eventId` before summing revenue, or route events by ID to a single owner.

### 13.2. Micro-Batch Retries Must Not Multiply State

Suppose micro-batch N adds 100,000 in revenue to the sink, then its checkpoint rolls back and batch N reruns. If the sink applies another `+100,000` delta lacking a mutation ID, totals inflate. Enforce transactional commits or idempotent mutations keyed by `(batchId,groupKey,sequence)`.

### 13.3. Backfills Must Never Overwrite Newer Live Versions

A backfill reading an older snapshot may finish **after** the live job. "Finished later" does not mean fresher data. Use source/business versions or fenced generations/cutovers:

```text
1. Build G2 from snapshot S42 in staging.
2. Catch up CDC past boundary H matching the snapshot.
3. Deduplicate and reconcile G2 against the source.
4. Atomic CAS: publishedGeneration G1 → G2.
5. Old G1 workers cannot overwrite G2.
```

Obtain `H` from a consistent snapshot/log protocol; an arbitrary system timestamp does not replace a log position.

## 14. Load Throttling and Preventing Retry Storms

### 14.1. Spawning More Copies Can Worsen Stragglers

If P1 stalls because object storage returns 503s, launching 20 speculative copies of P1 multiplies requests and prolongs the outage.

Bound:

- **Max speculative attempts** per logical task.
- **Fraction of tasks speculated** within a stage.
- **Max in-flight / slots** per worker and cluster.
- **Retry budgets**, exponential backoff, and jitter.
- **Queue wait time** and per-attempt deadlines.
- **Rate limits** by source, tenant, API, and sink.
- **Buffers/state/memory** per partition.
- **Priority** of essential retries over performance-only speculative attempts.

### 14.2. Fix the Root Cause

If P1 holds a hot key causing join fan-out:

- Normalize and check cardinality pre-join.
- Broadcast small version-pinned reference tables.
- Split data at a mergeable grain.
- Salt keys or use multi-stage aggregation **when semantics hold**.
- Bound memory/shuffle/spill, optimize queries, and tune partition counts.
- Size resource requests/limits proportionally to partitions.

Never split a stateful operator arbitrarily by key if it gives the same `orderId` two competing write owners.

### 14.3. Backpressure Must Pair With Safe Retention

When consumers slow while sources keep emitting, broker backlogs grow. Throttling via pause/slow-poll relieves downstream pressure, yet watch **retention**: if log segments expire before consumers catch up, data is lost.

"Timeout and ack-drop the event" breaks accuracy without side outputs/compensation. **Overload failures must be classified separately from invalid business data.**

## 15. Observing and Diagnosing Stalled Jobs

### 15.1. Per-Logical-Task and Per-Attempt Metrics

| Metric | Question Answered |
|---|---|
| `logical_tasks_expected` | How many partitions are mandatory? |
| `logical_tasks_accepted` | How many partitions have winners? |
| `logical_tasks_missing` | Which partitions still block publication? |
| `attempts_started_total` | How many attempts ran per partition? |
| `attempt_duration_ms_p50/p95/p99` | Spread across peer attempts |
| `attempt_progress_rate` | Is the task moving or stuck? |
| `speculative_attempts_total` | How many copies launched? |
| `speculation_wins_total` | How often did copies finish faster? |
| `stale_completion_ignored_total` | How many late completions were ignored after a winner existed? |
| `fenced_writes_total` | How many stale writers were rejected? |
| `attempt_retry_total{reason}` | Retries by node, I/O, quota, or other cause? |
| `node_heartbeat_age_ms` | Which nodes look unavailable? |
| `node_failures_total` | How many node state transitions occurred? |
| `partial_checksum_mismatch_total` | Partials failing source verification? |
| `source_partition_bytes` | Input-size skew? |
| `join_fanout_rows` | Is a join exploding rows? |
| `state_bytes/GC_pause_ms` | State/heap bottlenecks? |
| `checkpoint_duration_ms` | State save/restore duration |
| `sink_commit_conflicts_total` | Write contention during commit? |
| `job_time_to_complete_ms` | End-to-end job SLA |
| `consumer_lag/watermark_lag` | Is streaming lagging behind source/event time? |

**Never use unbounded-cardinality `attemptId` or `eventId` as metric labels.** Keep detailed IDs in appropriately retained traces/logs while aggregating metrics by stage, node, reason, or bounded groups.

### 15.2. Logs Sufficient for Traceability

A partial log record should capture:

```json
{
  "jobId": "sales-daily-2026-11-01",
  "generation": "G17",
  "manifestVersion": "S42",
  "partitionId": "P1",
  "attemptId": "P1#2",
  "nodeId": "E",
  "algorithmVersion": "revenue-v2",
  "sourceVersion": "S42",
  "sourceChecksum": "actual partition checksum",
  "rowCount": 3,
  "commitDecision": "ACCEPTED"
}
```

Here `sourceChecksum` is a **conceptual field name**, not computed in the Java example. Production logs should record real byte checksums, omit sensitive payloads, and correlate traces across coordinator, worker, and sink.

### 15.3. Distinguish Finished Computation from Committed Tasks

A job may show:

```text
P0 completed + accepted
P1 computation completed, commit pending
P2 retry pending
P3 accepted
```

Counting "worker-finished" tasks misleads if P1 is not yet coordinator-accepted and P2 has no partial. Publication eligibility relies on **accepted logical partitions** against the manifest, never raw attempt callbacks.

## 16. Verifying Failure Handling: Fault Injection and Reconciliation

### 16.1. Mandatory Test Scenarios

| Scenario | How to Induce | What Must Hold |
|---|---|---|
| Slow but live worker | Slow one partition markedly | Never falsely declare node dead; detect skew |
| Speculative attempt wins | Launch `P1#2` before `P1#1` ends | Only one partial accepted for P1 |
| Old attempt arrives late | Deliver `P1#1` after `P1#2` | P1 not double-added |
| Duplicate completion ACK | Send same completion twice | Revenue unchanged |
| Node lost mid-run | Kill / mark worker unavailable | Task rescheduled if budget allows |
| Old node recovers | Stale worker reports after owner change | Fencing blocks stale writer |
| Delayed heartbeat on live node | Brief network block | No duplicate effect despite false suspicion |
| Coordinator crash/failover | Switch leader mid-commit | Reloads accepted partitions from durable store |
| Source content mutates at same path | Alter bytes, keep filename | Checksum/object version catches mismatch |
| Differing partials across attempts | Same partition yields different output hashes | Flag conflict; never pick larger |
| Cross-partition duplicate event | P0 and P1 share `E02` | Global dedup applies at right scope |
| N:M join | Multiple items/promos per order | No false revenue inflation |
| Sink commits, ACK lost | Kill post-commit pre-ACK | Idempotent retry, no duplication |
| Streaming state restore | Crash post-process pre-checkpoint | State/offset/sink align |
| Slow watermark partition | Delay one partition | Window closure follows policy |
| Retry storm | Widespread 503s/timeouts | Backoff, jitter, caps prevent overload |
| Backfill ends after live | Run G2 slower than G1 | Generations/versions prevent regression |
| Retention expired | Huge consumer lag | Alerting or recovery workflow triggers |
| Missing partition | Only 3/4 partials present | Complete generation never published |
| Parse error row | Invalid amount | Quarantined with reason, never dropped silently |

### 16.2. Scheduler-Level Invariants

```text
requiredLogicalPartitions = acceptedPartitions + missingPartitions

In a READY generation:
  missingPartitions = 0
  acceptedPartitions = requiredLogicalPartitions

Per (job,manifest,partition):
  committed winners = 1

Per winning partial:
  source snapshot / algorithm / reference contract matches
```

Under *speculation*, **started attempts can exceed partitions** and **completion reports can exceed attempts**. Never assert those counts are equal.

### 16.3. Data-Level Invariants

```text
raw = invalid + valid
valid = duplicateEvents + uniqueEvents
uniqueEvents = filtered + businessEligible
businessEligible = unmatched + included

SUM(report.count) = included
SUM(report.revenue) = SUM(included.amount)
```

These identities depend on the pipeline's **classification order** and assume one event contributes to one group. With sliding windows, many-to-many joins, or negative-amount ledger entries, adjust the formulas instead of applying them blindly.

### 16.4. Comparing Against a Baseline

On the same manifest, snapshot, and algorithm:

1. Run sequentially with zero faults to get a per-`(window,region)` baseline.
2. Run distributed with varied attempt completion orders.
3. Retry partitions, duplicate completions, and kill/revive nodes.
4. Compare **counts, sums, dedup/conflict counts, keys, and source coverage** against the baseline.
5. Verify the sink holds one published generation with zero stale-writer regressions.

For money, use `BigDecimal` or integer minor units with locked rounding. With `double`, bit-for-bit totals can drift with addition order; define explicit tolerances if floating-point is used.

## 17. Common Pitfalls

1. **"One partition with two attempts means two partial results."** Only one winner may commit per contract.
2. **"A slow task means the node died."** It may be skew, I/O, GC, or slow dependencies.
3. **"Speculation always speeds things up."** It can multiply traffic and overload sources/sinks.
4. **"The old worker was canceled so it cannot write."** In-flight I/O or transactions may still finish.
5. **"Missing heartbeats prove the worker stopped."** Network partitions and GC pauses cause false suspicions.
6. **"Lease expiry means sinks need not check the old owner."** Authoritative sink fencing is still required.
7. **"Higher attempt number means newer business version."** These are unrelated versioning dimensions.
8. **"One winner per partition means events are globally deduped."** The same `eventId` can span partitions.
9. **"SUM is associative so adding all partials is always safe."** Contributions may duplicate or be missing.
10. **"Retrying the same path guarantees identical data."** Underlying objects at that path may have changed.
11. **"Client timeout proves the server did not commit."** The commit may already have succeeded.
12. **"One worker's completion flag is enough to publish a batch."** All partitions and reconciliation are required.
13. **"Checkpointing state alone makes source offsets unnecessary."** Restarts risk dropping or double-counting events.
14. **"Having checkpoints makes external HTTP APIs exactly-once."** External side effects need idempotency.
15. **"Whichever worker finishes later overwrites whoever finished earlier."** It might carry an older source version.
16. **"A fast partition's watermark represents the whole cluster."** Slow/idle partitions still hold older event times.
17. **"Once backfill finishes, immediately replace live outputs."** Needs catch-up, versioning, and atomic cutover.
18. **"Using `parallelStream` is distributed processing."** Runs in one JVM with no multi-node coordinator/checkpoints.
19. **"Looking only at average task runtime."** Straggler tails govern total job latency.
20. **"Retry every error."** Invalid schemas, conflicts, and deterministic bugs never resolve via infinite retries.
21. **"Logging is enough to prevent duplicates."** Commit constraints/idempotency must hold at the authoritative store.
22. **"Grand total revenue matches so all groups are right."** Date/region errors from joins/timezones can cancel out.
23. **"Just set `maxAttempts` really high."** Fuels retry storms and masks root causes.

## 18. Practice Exercises

1. Explain the differences among `jobId`, `logicalPartitionId`, `attemptId`, `workerId`, `fencingEpoch`, and `generation`.
2. A stage's four tasks finish in 8, 9, 10, and 65 seconds. Why is the stage stalled by the slowest task? In which cases does speculation help?
3. `P1#1` and `P1#2` both finish with **identical** partials. How many partials should the coordinator keep, and why?
4. If `P1#1` and `P1#2` return **different** outputs from the same manifest, list at least five possible causes.
5. A worker loses heartbeats for 10 seconds and submits results after its task was rescheduled. Why is a fencing token needed at the sink?
6. Contrast **retries** after failed attempts with **speculative execution** while the first attempt runs. How do their resource bounds differ?
7. In the Java example, there are four logical partitions yet seven attempts. Explain all seven attempts and why only four results are accepted.
8. Why was `P2#1` `FENCED` while `P1#1` was `DUPLICATE_IGNORED`? How do their rejection conditions differ?
9. A completion notice for `P3#2` arrives twice. Why must P3's partial not be added twice?
10. From the data table, prove `raw=12,valid=11,duplicateEvents=1,unique=10,filtered=1,unmatched=1,included=8`.
11. Compute North and South revenue across both 5-minute windows, verifying the 450,000 VND total.
12. If you skip global dedup on `E02` while still accepting one partial per partition, what wrong revenue total results? (Hint: +80,000 VND.)
13. If an order joins two customers because a reference table has two overlapping effective versions, how does a downstream `SUM` break?
14. A node sends `INSERT`, the database commits, and the node dies before receiving ACK. Design unique keys/idempotency/transactions so retries never duplicate rows.
15. Contrast a task checksum mismatch against an HTTP 503: which must never silently retry against a newer source version?
16. A coordinator crashes after accepting 3/4 partitions. What durable state must it read on restart to avoid mis-running or mis-accepting?
17. Propose retry budgets, backoff, and max speculative attempts for a source capped at 100 req/s cluster-wide.
18. A hot key puts 90% of data in P1. Why does spawning a copy of P1 fail to help? Propose a safe repartitioning strategy.
19. In streaming, state has added `E01` while offsets restore before `E01`. What condition keeps replay from doubling revenue?
20. If an old worker still sends window-state updates after ownership shifts to a new worker, what must storage/sinks do?
21. With event time `09:02` and processing time `09:15`, do task timeouts and watermarks govern the same thing?
22. A micro-batch recomputes while the sink already received the old batch's delta. How do you guard mutations by `(batchId,groupKey,sequence)`?
23. If backfill `G2` from an old snapshot finishes after live `G1`, how do you ensure `G2` publishes only after CDC catch-up and reconciliation?
24. Design a distributed stage metrics dashboard: at least 10 metrics covering stragglers, retries, fencing, node failures, lag, and sink conflicts.
25. Build a fault-injection matrix testing node kills, network partitions, lost ACKs, duplicate completions, partial mismatches, skew, and mid-checkpoint crashes.
26. Compare **"exactly one partial accepted per partition"** with **"each business event counted once."** Why are these two independent invariants?
27. An `AVG` runs locally across shards with varying row counts. Which partial state enables accurate merging across retries and partition rebalancing?
28. If a sink lacks transactions and triggers external side effects outside a DB, what outbox/inbox or reconciliation mechanism would you use?
29. Describe an alerting workflow when `taskElapsedP99` spikes while `CPU` is low and `externalDependencyLatency` is high. Should you speculate immediately?
30. In a 4-partition job where 3 partitions have winners and the last fails on a deterministic data error, when is publication permitted? How should `BLOCKED/FAILED` reporting differ from `COMPLETED`?

**Key Takeaway:** In **distributed processing**, one **logical task** may run multiple **attempts**, yet must preserve **source scope and a single authoritative outcome per partition**. Stragglers may call for skew fixes or controlled speculation; retries need budgets and idempotency; lost nodes require restoring **state, offsets, timers, and ownership** while blocking stale writers via sink fencing. Even then, handle **global dedup, join cardinality, event-time windows, state, and output versions**, since algebraically valid partial merges do not automatically yield accurate business reports. From Java Collections/Stream API to batch, streaming, and multi-node systems in **DATA_PROCESSING**, publish only when **every mandatory partition is accepted, outputs reconcile, and the generation commits consistently**.
