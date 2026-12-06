# Managing State Lifecycle and Expiration

A pure `map` step can transform each record without remembering anything already processed. However, when you need to **count events per customer**, **deduplicate redeliveries**, **join two streams**, **compute windowed totals**, or **detect consecutive anomalies**, the pipeline must retain information from earlier records: that is **processing state**. State makes processing accurate, yet keeping it indefinitely consumes memory, disk, checkpoint time, and operational cost. Deleting it too early causes late events or redeliveries to lose metrics, double-count, or mismatch joins.

In the **Processing State** chapter of the **DATA_PROCESSING** module, this lesson clarifies state's **lifecycle**—from creation, updates, durable persistence, and recovery through expiration and eviction—how to determine **retention/TTL**, and how it relates to Java Collections, the Stream API, batch, streaming, distributed processing, time windows, load throttling, errors, and result verification.

> Foundational principle: **state is deleted when the processing contract permits it, never merely to free memory**. Removing a value from state can alter the business outcome of subsequent records.

## 1. What Is Processing State and Where Does It Live?

**State** is information a stage must retain across executions to decide subsequent outcomes. Examples:

| Problem | State to Retain | Common Key | Why `map` Alone Isn't Enough |
|---|---|---|---|
| Count activity per session | Event count, total bytes, last update time | `(tenantId, sessionId)` | Outcome depends on session history |
| Deduplicate redeliveries | Seen `eventId`s, checksums, or prior outcomes | `(sourceId, eventId)` | Need to know if the event was already applied |
| Windowed totals | Sum of amounts, line counts per window | `(customerId, windowStart, windowEnd)` | Multiple records contribute to one sum |
| Two-stream join | Records awaiting a match on either side | `joinKey` and timing metadata | Match may arrive later |
| Sliding average | Sum and count, or buffer of active items | `(sensorId, window)` | Must drop old contributions as the window slides |
| Reference table lookup | Lookup rows, versions, and validity | `productId`/`customerId` | Must pick the right snapshot/version |

Scopes of state to distinguish:

- **Local call state:** a `long sum` variable or temporary `HashMap` inside one batch; disappears when the function finishes.
- **Operator/task state:** kept across multiple records within the same process; lost if the process stops unless checkpointed.
- **Keyed state:** each key owns its slice of state, making partitioning across workers convenient while requiring key-aligned redistribution and recovery.
- **Window state:** state scoped to a time window and key, governed by late-data and window-closing rules.
- **Durable business state:** such as account balances or transaction ledgers; **never treat it** as a cache evictable via a short TTL merely due to low access frequency.

`java.util.stream.Stream` handles finite datasets conveniently, yet **does not automatically provide** checkpoints, timers, watermarks, distributed state stores, or backpressure for unbounded streams. When those capabilities are needed, the pipeline requires an appropriate runtime/state layer; Java Collections only implement part of the logic.

## 2. State Lifecycle: Create, Update, Expire, Evict, and Restore

A reference lifecycle:

```text
           valid event
ABSENT ------------------------> ACTIVE
                                   |
                              add / update
                                   |
                                   v
                                ACTIVE
                                   |
                       inactivity / deadline reached
                                   v
                                EXPIRED
                                   |
                      cleanup / timer / compaction
                                   v
                                EVICTED

ACTIVE -- checkpoint/snapshot --> DURABLE STATE IMAGE
                                      |
                              crash / reschedule
                                      v
                             RESTORED -> ACTIVE

ACTIVE -- business close/finalize --> FINALIZED -> RETAIN/ARCHIVE/DELETE
```

The statuses in this diagram are **conceptual**—not every framework uses these exact names:

1. **ABSENT:** no key exists yet; initialization rules apply when a record arrives.
2. **ACTIVE:** state exists and can accept additional valid records.
3. **EXPIRED:** past the time-limit policy; read/write logic **must not assume** the value remains valid.
4. **EVICTED:** state removed from memory/storage; physical eviction may lag behind logical expiration.
5. **FINALIZED:** business rules closed the outcome of a session/window. Finalizing and deleting are **two separate decisions**.
6. **CHECKPOINTED/RESTORED:** recovery snapshots form an orthogonal lifecycle axis. Having a snapshot **does not mean** outputs were published or side effects committed exactly once.

**Logical expiration differs from physical deletion.** A system may treat a key as expired immediately at its deadline while scanning and reclaiming bytes only in a later cleanup pass. Another may delete upon the next access (*lazy expiration*) or run periodic timers. Consequently, `expired_entries` and `physical_state_bytes` metrics do not necessarily drop simultaneously.

## 3. TTL: When Does Expiration Start and Refresh?

**TTL (time to live)** is how long state remains valid under a defined policy. Under **processing-time** TTL:

\[
expiresAt = lastRelevantTime + TTL.
\]

But what is `lastRelevantTime`? This must be explicit in the contract:

| Policy | TTL Measured From | Effect |
|---|---|---|
| **From creation** (*expire-after-create*) | First time the key is created | Updates do not extend the deadline; fits state capped at a fixed lifespan |
| **From last write** (*expire-after-write*) | Most recent successful update | "Hot" state stays alive; fits active sessions with open-ended duration |
| **From last access** (*expire-after-access*) | Most recent valid read or write | Even reads keep state alive; risks holding many keys due to read traffic alone |
| **By business deadline** | `sessionEnd`, `windowEnd`, or due date | Cannot be arbitrarily extended by traffic |
| **By event time / watermark** | Event timestamps and stream progress | Handles out-of-order and late events per window rules |

Example 10-minute TTL measured from **last write**:

```text
10:00 create session S -> expected expiry 10:10
10:07 write update     -> new expiry 10:17
10:12 read             -> still expires 10:17 (if reads DO NOT refresh)
10:17                  -> logically expired, even if cleanup hasn't run yet
```

**Never share one TTL merely because multiple states live in `Map`s.** Interactive sessions, event deduplication, change history, and join buffers have different semantics; design each around acceptance horizons and output guarantees.

### Expiration Boundaries

An explicit rule typically treats state as valid when `now < expiresAt` and expired when `now >= expiresAt`. At the exact deadline, this picks the **half-open interval** `[createdOrUpdatedAt, expiresAt)`. Apply one consistent rule across processing, tests, serialization, and cleanup to prevent inconsistent handling right on the boundary.

## 4. Processing Time, Event Time, and Ingestion Time

Three non-interchangeable clocks:

- **Event time:** when the event actually occurred according to the normalized payload.
- **Processing time:** when the operator processes the record, usually the processing host's clock.
- **Ingestion/receive time:** when the source or ingestion tier recorded the event; may differ from each downstream stage's processing time.

Suppose an event occurred at 10:00, yet network congestion delayed arrival at the operator until 10:20:

| State Retention Policy | Perspective | Risk |
|---|---|---|
| 5-min processing-time TTL after receipt | State lives until ~10:25 | Simple to implement, yet depends on scheduling and load |
| Event-time deadline at 10:05 | Event may arrive **after** its expected deadline | Must account for watermarks and late-data policies |
| Event-time window with allowed lateness | Retains state until runtime considers the window closed to updates | Requires windowed state, timers, and checkpoints |

Specifically, **never use `Instant.now() - eventTime > TTL` to discard a late event** when the contract specifies event-time processing. A single node's wall clock does not prove the window is finalized across all partitions. Likewise, never let arbitrary client-supplied timestamps extend a replay-protection cache TTL without bounds and validation.

## 5. Java 17: Managing State with Write-Based TTL

The example below is an **in-memory, single-threaded state store** tracking activity counts and total bytes per `(tenantId,sessionId)`. A 10-minute TTL resets on **every successful write**. It models an **unclosed active session**, not a revenue ledger or durable business record.

For testability, callers pass `Instant processingNow` into each operation rather than reading the system clock implicitly. In a real runtime, time sources require consistent policies, timers, and protection against clock shifts; this example omits those features.

### 5.1. State Types and Contract

```java
import java.time.Duration;
import java.time.Instant;

record SessionKey(String tenantId, String sessionId) {}

record SessionStats(long eventCount, long totalBytes) {}

record StateCell(SessionStats stats, Instant expiresAt) {}
```

Sample contract:

1. `tenantId` and `sessionId` are non-`null`/non-blank; `bytes >= 0`.
2. Each valid event increments `eventCount` by one and adds the supplied bytes to `totalBytes`.
3. Every successful write refreshes `expiresAt = processingNow + TTL`.
4. Whenever `processingNow >= expiresAt`, prior state is considered expired.
5. Never accept replays or redeliveries as "new events" if unique counting is required: **deduplicate upstream** or track additional identity state.
6. Never use this state where lifetime cumulative totals per user are required; session TTL intentionally permits "starting over."

### 5.2. Minimalist State Implementation with Boundary Checks

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemorySessionState {
    private final Map<SessionKey, StateCell> cells = new HashMap<>();
    private final Duration ttl;

    InMemorySessionState(Duration ttl) {
        Objects.requireNonNull(ttl, "ttl");
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        this.ttl = ttl;
    }

    private static void validateKey(SessionKey key) {
        if (key == null
                || key.tenantId() == null || key.tenantId().isBlank()
                || key.sessionId() == null || key.sessionId().isBlank()) {
            throw new IllegalArgumentException("Invalid session key");
        }
    }

    private static boolean expired(StateCell cell, Instant now) {
        // State is valid within [lastWrite, expiresAt).
        return !now.isBefore(cell.expiresAt());
    }

    SessionStats add(SessionKey key, long bytes, Instant now) {
        validateKey(key);
        Objects.requireNonNull(now, "now");
        if (bytes < 0) {
            throw new IllegalArgumentException("bytes must be non-negative");
        }

        StateCell previous = cells.get(key);
        if (previous != null && expired(previous, now)) {
            previous = null; // old state is logically expired
        }

        SessionStats next = previous == null
            ? new SessionStats(1L, bytes)
            : new SessionStats(
                Math.addExact(previous.stats().eventCount(), 1L),
                Math.addExact(previous.stats().totalBytes(), bytes)
            );

        // Write state only after all validations and math succeed.
        Instant expiresAt = now.plus(ttl);
        cells.put(key, new StateCell(next, expiresAt));
        return next;
    }

    Optional<SessionStats> get(SessionKey key, Instant now) {
        validateKey(key);
        Objects.requireNonNull(now, "now");
        StateCell cell = cells.get(key);
        if (cell == null) {
            return Optional.empty();
        }
        if (expired(cell, now)) {
            cells.remove(key); // lazy eviction
            return Optional.empty();
        }
        return Optional.of(cell.stats());
    }

    int evictExpired(Instant now) {
        Objects.requireNonNull(now, "now");
        int removed = 0;
        Iterator<StateCell> values = cells.values().iterator();
        while (values.hasNext()) {
            if (expired(values.next(), now)) {
                values.remove();
                removed++;
            }
        }
        return removed;
    }
}
```

`Math.addExact` surfaces `long` overflow explicitly. `Instant.plus(ttl)` can also throw if the result exceeds `Instant`'s range; callers must handle that per policy. The code completes all arithmetic before `put`, so calculation failures never leave a half-updated cell. If prior state had expired yet an error occurs, the old cell may remain physically in the map; `get` still treats it as expired.

**Intentional limitations of the example:**

- `HashMap` and these methods are **not thread-safe**. A single-threaded operator can use it directly; multi-threaded use requires synchronization/ownership or an atomic store.
- Callers must supply monotonically progressing `now` values; the sample does not block backward clock jumps. Production runtimes need proper time/timer sources.
- No checkpoints, transactions, persistent state, business deadlines, retries, or state migration.
- The invariant "one `add` call equals one new event" holds **only after deduplicating replays** per contract.
- `evictExpired` scans the full map: `O(S)` in retained sessions. For large state, use state-backend timers, indexes, or native TTL rather than scanning everything per record.

### 5.3. Checking Deadlines and Re-Initialization

```java
import java.time.Duration;
import java.time.Instant;

InMemorySessionState state =
    new InMemorySessionState(Duration.ofMinutes(10));
SessionKey key = new SessionKey("tenant-A", "session-01");
Instant t0 = Instant.parse("2026-11-29T10:00:00Z");

SessionStats s1 = state.add(key, 100L, t0);
// s1 = SessionStats(eventCount=1, totalBytes=100)
// expiresAt = 10:10

SessionStats s2 = state.add(key, 50L, t0.plusSeconds(120));
// s2 = SessionStats(eventCount=2, totalBytes=150)
// new expiresAt = 10:12

boolean stillActive = state.get(
    key, t0.plusSeconds(11 * 60)
).isPresent(); // true

boolean expiredAtBoundary = state.get(
    key, t0.plusSeconds(12 * 60)
).isEmpty(); // true, right at expiresAt

SessionStats newSession = state.add(
    key, 25L, t0.plusSeconds(13 * 60)
);
// eventCount = 1, totalBytes = 25: prior state already expired
```

Key consequence: **evicting state and then receiving new data restarts counters from scratch**. That matches "an active session ends after 10 minutes without writes," yet is **wrong** if the requirement is "lifetime bytes per account." TTL must align with the right grain and business lifecycle.

## 6. TTL Does Not Replace Event-Time Window Closing Rules

A five-minute tumbling window, such as `[10:00, 10:05)`, contains events with `eventTime >= 10:00` and `eventTime < 10:05`. If two extra minutes of late updates are allowed, window state may need to persist even after an initial result is emitted.

```text
Event-time window:  [10:00 ---------------- 10:05)
                                         |
                                   window end
                                         |
                   + 2 min allowed lateness
                                         v
                                    10:07 mark
                                         |
                       watermark passes mark per policy
                                         v
                       stop accepting updates / cleanup
```

The exact cleanup point, strict `>` vs. `>=`, and late-record handling depend on the runtime and contract. **Never assume** that when a host's wall clock reads 10:07 all events for that window have arrived: watermarks track event-time progress, not wall-clock time. Some engines emit provisional outputs, issue updates/retractions as late events arrive, and clean up once allowed lateness expires.

### Lifecycle of a Window

1. **Open:** accept events belonging to the window; maintain accumulators.
2. **Accumulate:** increment/recompute per-key totals; deduplicate replays if sources can redeliver.
3. **Trigger/emit:** publish provisional results or watermark-triggered outputs.
4. **Late update:** accept late records still within allowed lateness; update published values via `UPDATE`, retraction, or upsert.
5. **Finalize:** past the contracted update deadline; results are considered final within committed scope.
6. **Cleanup:** delete accumulators, timers, and helper buffers; retain metadata/metrics needed for reconciliation.

**Emitting a result does not mean deleting state immediately.** Evicting the accumulator right after the first emit leaves late events with no baseline to update accurately. Also distinguish window state retention from sink output retention: finalized outputs may need years of retention even when compute state is reclaimed right after finalization.

### Sliding Windows and Session Windows

- **Sliding windows:** one event can belong to **multiple overlapping windows**; keep accumulators per `(key, window)` or use an equivalent optimized algorithm. Evicting part of state must not drop contributions from other windows.
- **Session windows:** boundaries depend on activity gaps (*session gap*). Late events can **merge two prior sessions**; a simple "10 minutes after last processing-time write" cannot faithfully model event-time sessions.
- **Global / unbounded windows:** without triggers and retention, state risks growing infinitely. Define explicit output emission, compensation, and cleanup rules.

## 7. Deduplication State: TTL Must Cover Replay Risk

Event deduplication typically stores `(sourceId,eventId)` along with metadata showing whether the event was applied. If state expires, a later redelivery can be treated as **new**:

```text
10:00    evt-81 processed, sink adds 1000 cents
10:00    state seen(evt-81) stored with 24h TTL
Day +1   state evicted upon exceeding TTL
Day +3   source replays evt-81
         -> deduplicator misses key
         -> risk of adding 1000 cents a second time
```

No single TTL fits every pipeline. Account for **producer retry windows**, **log retention**, **potential outages**, **recovery/backfill scenarios**, and **business audit requirements**. If historical replays months later are possible, a 24-hour dedup cache TTL **is insufficient** unless the sink enforces a durable idempotency key or replay workflows use another duplicate-prevention mechanism.

Metadata to store with seen keys:

| Attribute | Purpose |
|---|---|
| `eventKey` | Unique identity within the published namespace |
| `payloadFingerprint` or verification digest | Distinguish identical redeliveries from **same ID with conflicting content** |
| `firstSeenAt` / `lastSeenAt` | Track replay age and TTL enforcement |
| `processingVersion` | Support auditing and migrations |
| `resultReference` | Track where effects were written to avoid double writes |

Payload hashes can collide and do not replace full business-content verification when high assurance is needed. You must also decide whether **redeliveries** refresh TTL: extending on every replay allows continuously replayed keys to live forever; not refreshing allows replays near the deadline to slip past protection. Pick a defensible policy and test the boundary.

## 8. Join State: How Long to Wait Without Dropping Matches?

A temporal/window join retains records from both sides until they can match later arrivals. Example:

```text
Left:  order O7 at eventTime=10:02
Right: product price P at eventTime=10:01 (arrives at 10:06)

If left state is deleted at 10:05 for "exceeding 3 min processing time",
the later right event can no longer match accurately.
```

Join retention depends on:

- Join contract: equality, interval, window, or as-of join; which time span can match.
- Which side can arrive late, maximum supported skew, and each side's watermark.
- Whether historical outputs may be revised when reference data updates.
- Whether the join is inner, left, anti, or outer; **the time to declare "no match"** usually arrives only after closing the search window.
- Handling updates/deletes on reference records, plus retraction policies.

For instance, a **streaming left outer join** cannot immediately emit "no match" just because the right side hasn't arrived when left arrives. If it emits a provisional record with `null` on the right, it may need to **update/retract** when the match arrives later. If only final outputs are desired, wait until watermarks and allowed lateness are satisfied while protecting the required state.

**Join state TTL should never be chosen solely by RAM size.** Shrinking TTL creates false unmatched records and drops valid matches, skewing post-join KPIs.

## 9. Checkpoints, Snapshots, and State Recovery

In-RAM state vanishes on a worker crash. To recover, runtimes create **checkpoints** or **snapshots** capturing:

1. State values and their keys.
2. Source progress/offsets per partition.
3. Window metadata, watermarks, and timers per engine capabilities.
4. State schema/version for decoding on restore.
5. Information needed to coordinate output writes on retry.

Failure pattern:

```text
Source event E
  -> update keyed state
  -> publish output
  -> checkpoint source progress
                        |
                 crash mid-sequence
                        v
                  restore + replay
```

**Checkpoints do not by themselves guarantee end-to-end exactly-once.** If the sink already accepted output while state/offsets remained uncommitted, replay can re-write the output. You need coordinated checkpoints/transactions, durable-key idempotent/upsert sinks, or an equivalent protocol matching the commitment level.

### Expiration Considerations During Restore

A state cell with `expiresAt=10:10` is checkpointed at 10:05; the job stops until 10:30 and then restores. Under processing-time TTL, the old deadline has passed by contract: state may be treated as expired once accessed or cleaned up. However, runtimes vary in how they persist TTL metadata, perform lazy cleanup, or handle clock semantics.

Test these scenarios:

- Restoring after deadlines have passed;
- Restoring right near deadlines;
- Clock skew or timezone differences across nodes;
- Timers registered before a crash that have not yet fired;
- State migration between two schema/TTL versions.

Never extend all state deadlines by downtime duration unless **explicitly intended by business rules**. Conversely, if retention relies on event time/watermarks, the checkpointed watermark progress—not restore-time host wall clocks—governs expiration.

## 10. Keyed State and Distribution: Ownership, Rebalancing, Hot Keys

In distributed processing, events for the same key must meet that key's state. Suppose summing by customer:

```text
event KH01 -> hash(KH01) -> worker A -> state[KH01]
event KH02 -> hash(KH02) -> worker B -> state[KH02]
event KH01 -> hash(KH01) -> worker A -> state[KH01]
```

If two KH01 events reach two workers that **neither share nor merge state**, both compute separate subtotals and emit incomplete or overcounted outputs. You need per-key ownership or a state store supporting atomic updates and valid merges.

Operational issues:

| Scenario | Risk | Management Strategy |
|---|---|---|
| Rescaling from 2 to 4 workers | State not routed to new key owners | Restore/repartition using the new key mapping |
| Extremely hot key | Exhausts CPU/RAM and builds lag on one worker | Monitor key skew; decompose state if merge allows |
| Clock/TTL drift across nodes | Same key gets conflicting deadlines | Uniform config/versioning; engine-managed timers |
| Worker crash and replay | Stale state misaligned with offsets | Coordinated checkpoints and sink idempotency |
| Changing ID normalization | `kh01` and `KH01` may shift owners | Migrate keys alongside state, not just code |
| State backend fills up | Slow checkpoints, OOM | Bound retention, capacity, alerts, recovery plan |

Keyed aggregation state can be split if the merge operation is associative and follows a sound strategy, yet **not all state can be split arbitrarily**. Deduplication, for example, requires one authoritative source of truth per `eventKey`; splitting the same key across workers with separate `HashSet`s introduces races and breaks uniqueness.

### State and Backpressure

When downstream slows down, queues and state can grow together. Raising TTL to "avoid losing data" does not fix overload; shrinking TTL to "save RAM" breaks semantics. Manage throughput, checkpoint duration, queues, buffers, concurrency limits, overflow policies, and backpressure. Alert before state backends or storage hit their ceiling rather than waiting for tasks to be killed.

## 11. State Sizing, Cleanup, and Retention Budgets

Active state entries depend on key arrival rate, retention duration, and value size. First-order estimate:

\[
\text{activeKeys} \approx \text{newDistinctKeysPerSecond} \times \text{retentionSeconds}
\]

assuming keys have similar lifetimes, infrequent refreshes, and fairly steady arrival rates. This **is not an exact formula** when keys repeat often, TTL refreshes on updates, or retention follows event time.

Illustrative example: 500 new sessions per second, each retained 20 minutes with minimal extension; active sessions approach `500 × 1200 = 600,000`. If each entry holds 200 bytes of payload and metadata, raw data alone is ~120 MB; **actual memory** can be far higher due to object headers, `HashMap` buckets, serialization, timers, caches, GC, and checkpoints. Never treat 120 MB as an absolute RAM forecast.

### Cleanup Strategies

| Mechanism | Advantage | Drawback / What to Verify |
|---|---|---|
| **Lazy eviction on access** | Simple; no background scans | Unvisited keys continue occupying physical memory |
| **Periodic sweep** | Reclaims expired keys regularly | Large scans can cause latency spikes and CPU load |
| **Per-key / deadline timers** | Proactive cleanup near deadlines | High timer counts; must handle deadline updates and restore |
| **State-backend native TTL** | Built-in lifecycle management | Cleanup semantics may be lazy; physical bytes may lag |
| **External state store TTL** | Scales beyond local RAM | Higher access latency; backend consistency/TTL limits |
| **Batch compaction/cleanup** | Suited for disk/LSM stores | Compaction introduces latency and I/O overhead |

**TTL does not guarantee immediate byte deletion from disk or backups/checkpoints.** If legal or internal policies require erasing personal data, account for snapshots, backups, sinks, logs, and reference stores; operator logical expiration **does not replace** durable data-deletion workflows.

## 12. State, Failures, and Result Consistency

A stateful pipeline must define behavior on every failure point:

| Failure Point | What Can Happen | What Must Be Guaranteed |
|---|---|---|
| Parse/validate before update | Record violates schema/units | Never create bogus state; classify rejections clearly |
| Sum overflow | A `long` accumulator exceeds bounds | Never persist half-updated state; fail or use wider types |
| State updated, sink not written | Replay may re-update state | Checkpoints/transactions or dedup/idempotency |
| Sink written, checkpoint missing | Replay may re-emit output | Replay-tolerant sink with stable output keys |
| Cleanup fires right as late event arrives | Needed state is already gone | Sound late-event, watermark, and retention policies |
| State schema changes | Old state fails to restore | Tested migrations/versioning |
| State backend full or unavailable | Stalls/timeouts, possible retries | Backpressure, bounded retries, incident alerts without silent drops |

**Never mask errors by fabricating default state and continuing** when source data may be duplicated, missing keys, or out of version order. For instance, `DELETE`/retraction events cannot execute properly if the prior state needed to subtract an old contribution was evicted prematurely.

### State Must Be Versioned

An older entry stores `sumCents: long`; a new version adds `currency` and `lastEventTime`. Changing Java types in code does not automatically convert checkpointed entries. Define migration and schema compatibility rules: store versions in state metadata, build conversion tools, or rebuild state from a trustworthy event log when feasible.

When changing TTL, decide:

- Do existing deadlines stay unchanged?
- Will active keys adopt the new TTL on their next update or via bulk migration?
- Under which version did old state expire, and how is that decision audited?
- Does it affect replayability, window recomputation, or prior-period reconciliation?

Changing `ttl=24h` to `ttl=1h` is a **semantic change** if it breaks a committed 24-hour replay protection guarantee—not merely a memory optimization.

## 13. Monitoring State Lifecycle

Emit metrics at **operator boundaries and by contract version**, avoiding high-cardinality personal IDs as labels:

| Metric | Question It Helps Answer |
|---|---|
| `state_entries_active` | How many keys are currently valid? |
| `state_entries_expired` | How many keys expired logically? |
| `state_entries_evicted` | How many keys were physically cleaned up? |
| `state_bytes_estimate` | What is the state footprint and growth rate? |
| `ttl_expiry_age` | How long after deadlines are keys physically removed? |
| `late_events_after_cleanup` | Are events arriving that still needed state after it vanished? |
| `dedup_replays_after_ttl` | Are replays arriving past the protection horizon? |
| `window_open_count` / `window_finalized_count` | How many windows are open vs. finalized? |
| `checkpoint_duration` / `checkpoint_size` | How expensive is state checkpointing? |
| `restore_duration` / `restore_failures` | Can state recover cleanly during incidents? |
| `state_schema_version` / `ttl_policy_version` | Are all workers running the same contract? |
| `processing_lag` / `backpressure_time` | Is overload inflating state retention and latency? |

Define `expired` and `evicted` clearly: are they **state transition counts**, **current key gauges**, or **cleanup event counts**? Never mix incompatible scopes to infer live key counts. Metrics may reset on restores; document per-run/per-worker scopes and aggregation rules.

## 14. Testing TTL and Lifecycle Contracts

| Case | Action | Expected Result |
|---|---|---|
| Non-existent key | `get` before `add` | Returns empty without creating state |
| Fresh creation | `add` valid event | Accurate count and bytes; deadline set |
| Write before expiry | `add` at minute 7 with 10m TTL | Under write-TTL, deadline extends to minute 17 |
| Read before expiry | `get` at minute 12 | Present with minute 17 deadline; reads do not extend |
| Exactly at deadline | `get` when `now == expiresAt` | Expired under `[start,end)` |
| Delayed cleanup | Key untouched until minute 20 | Logically expired; physically may linger until sweep |
| Write after expiry | `add` a new event | Starts fresh session state rather than adding to old session |
| Invalid TTL | TTL zero or negative | Rejected |
| Invalid data | Blank key, negative bytes | Rejected; state remains untouched |
| Overflow | Byte/event sum exceeds `long` | Detected without leaving partial state |
| Replay | Same `eventId` sent twice | Counted once when dedup is applied—not relying on TTL alone |
| Late event | Old event-time arrives past processing-time deadline | Handled per late-data contract, not blindly as new |
| Watermark boundary | Event arrives right on window edge | Accepted/rejected per confirmed threshold |
| Restore past TTL | Checkpointed before deadline, restored after | Follows runtime TTL semantics |
| Rescale | Worker count changes and partitions shift | Keys and values restore to correct owners |
| Schema migration | Old state lacks new field | Restored/migrated cleanly or fails explicitly |
| State ceiling hit | Burst of new sessions, slow sink | Backpressure/alerts trigger without silent drops |
| Policy retention | Shrinking TTL in new version | Does not violate committed replay/completion horizons |

Direct checks against `InMemorySessionState`:

```java
import java.time.Duration;
import java.time.Instant;

InMemorySessionState store =
    new InMemorySessionState(Duration.ofMinutes(10));
SessionKey key = new SessionKey("tenant-A", "session-01");
Instant start = Instant.parse("2026-11-29T10:00:00Z");

if (store.get(key, start).isPresent()) {
    throw new AssertionError("Unknown key must be absent");
}

store.add(key, 100L, start);
store.add(key, 50L, start.plusSeconds(7 * 60));

SessionStats beforeExpiry =
    store.get(key, start.plusSeconds(16 * 60)).orElseThrow();
if (beforeExpiry.eventCount() != 2
        || beforeExpiry.totalBytes() != 150L) {
    throw new AssertionError("Incorrect active state");
}

if (store.get(key, start.plusSeconds(17 * 60)).isPresent()) {
    throw new AssertionError("State must expire at deadline");
}

SessionStats next = store.add(
    key, 25L, start.plusSeconds(18 * 60)
);
if (next.eventCount() != 1 || next.totalBytes() != 25L) {
    throw new AssertionError("Expired session must restart");
}
```

These tests verify the **write-TTL** contract, not production checkpointing. For end-to-end verification, simulate crashes after sink commits yet before acks, restarts past deadlines, multi-partition rescaling, late reference data, and replays past TTL. Compare outputs against a batch run over the same finalized dataset, **documenting late/eviction differences** if the two environments carry distinct guarantees.

## 15. Pre-Implementation State Design Checklist

1. **What does state hold?** Transient session state, window state, dedup markers, join buffers, or durable business data?
2. **What is the key?** Does it include `tenantId`, `sourceId`, version, or window to isolate namespaces properly?
3. **When is it created and updated?** Are invalid, duplicate, or late events allowed to mutate state?
4. **Which clock governs expiration?** Processing time, event time, last write, last access, or business deadline?
5. **What is the exact TTL boundary?** At `now == expiresAt`, is the key expired?
6. **Who cleans up state?** Timers, lazy eviction, compaction, or engine backend? How is physical cleanup lag handled?
7. **How far back can replays reach?** Does dedup TTL genuinely cover contracted retries, outages, and backfills?
8. **When are windows finalized?** How are watermarks, allowed lateness, provisional/update/retraction emits, and cleanup defined?
9. **What goes into checkpoints?** Are state, source progress, timers, schema versions, and sink idempotency coordinated?
10. **How is it distributed?** Are keyed ownership, rescaling, hot keys, migration, and config consistency verified?
11. **What if state is lost?** Can it rebuild from event logs/snapshots? Could side effects fire twice?
12. **What are resource limits?** Memory/disk budgets, key counts, checkpoint times, cleanup overhead, backlogs, and alert thresholds?
13. **What is reconciled?** Input/accepted/rejected counts, state entries, late data, replays, and totals across matching scopes?
14. **Is deletion complete?** Do logical TTL, physical state, checkpoints, backups, and sinks have aligned policies?

**Conclusion:** Managing state is more than attaching a TTL to a `Map`. Every state type needs an explicit **grain, key, owner, validity duration, finalization boundary, and recovery mechanism**. State can expire logically before bytes are reclaimed, a window can emit outputs while still accepting late updates, and an evicted dedup marker can cause replays to trigger duplicate effects. By tying state lifecycles to data contracts, event time, checkpoints, sink idempotency, and boundary tests, a DATA_PROCESSING pipeline both bounds resource usage and protects correctness across batch, streaming, and distributed execution.
