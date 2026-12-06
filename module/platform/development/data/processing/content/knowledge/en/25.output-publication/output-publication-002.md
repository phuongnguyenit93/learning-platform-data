# Distinguishing Append, Replace, and Keyed Upsert

## 1. Correct Computation with Wrong Publication Can Still Yield Wrong Results

In **DATA_PROCESSING**, pipelines read data, normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, or batch, streaming, and distributed processing platforms. Final correctness does not depend solely on computation algorithms; it also depends on **how results are published** to databases, files, object storage, or event streams.

Suppose a regional revenue report is calculated accurately. Several errors can still happen:

- On every retry, the job **inserts** the same four summary rows again, causing consumers to double-count.
- A job reruns only November 29, yet **overwrites the entire table** holding 365 days of results.
- A job **upserts** the two regions that still have orders but forgets to delete the region that no longer has any; stale rows remain visible.
- Two workers write the same key: an older revision finishes after a newer revision and **regresses state**.
- A multi-partition result set is published **halfway**; consumers read half new, half old.
- The sink commits while the source checkpoint has not advanced; replay produces **duplicate side effects**.
- A late event alters an already-published window, but the system has no **correction** rule.

Three common modes:

- **Append**: add a new fact/event/row without automatically modifying or deleting previous rows.
- **Replace/overwrite**: publish a **complete result set** replacing the old set within a defined **scope**.
- **Upsert (keyed update)**: insert when the key does not exist, update when the key already exists; deletion requires an explicit **delete/tombstone** or equivalent rule.

**Core point:** appending a new snapshot does not mean replacing the old snapshot; upserting sent keys does **not** mean deleting unsent keys; replacing one scope does **not** grant permission to replace every other scope.

This lesson progresses from output contracts, arithmetic examples, and Java 17 illustrations of the three modes to consistency, retries, checkpoints, distributed execution, windows, and testing.

## 2. Comparison Table: Append, Replace, and Upsert

| Criterion | Append | Replace | Upsert |
| --- | --- | --- | --- |
| Unit of impact | One new fact/event | **Entire set** of a publication scope | Only the **specified keys** |
| Existing data | Preserved; new rows added | Replaced by new set within scope | Updated keys change; unmentioned keys remain |
| Primary key | Event/operation ID to suppress retry duplicates | Scope + result version + commit ID | Stable output key + key revision/sequence |
| Typical use cases | Audit logs, immutable facts, signed deltas | Daily/periodic snapshot reports | Current entity state, materialized views, keyed aggregates |
| Removing a vanished group | Not removed automatically | Group absent from new snapshot disappears | Must emit DELETE/tombstone |
| Replay of old operation | May append another row | Can be idempotent for same scope/version/payload | Can be idempotent for same key/revision/payload |
| Multi-key atomicity | Not guaranteed automatically | Achievable via transaction/manifest commit | Typically atomic per key only, if sink supports it |
| Consumer read model | Read event log / fold deltas / pick version | Read the committed snapshot | Read current rows or apply changelog |
| Common risks | Double-counting summary snapshots | Overwriting wrong scope, partial publish | Stale keys, missing tombstones, stale revision overwrite |

API names like `INSERT`, `mode("overwrite")`, or `ON CONFLICT UPDATE` **do not automatically prove correctness**. You must know whether the sink supports transactions, unique constraints, partition replacement, snapshot reads, and specific retry policies.

## 3. Lock Down Grain, Key, Scope, and Version Before Writing

Different keys answer different questions:

| Concept | Example | Purpose |
| --- | --- | --- |
| Source event ID | `(sourceId,eventId)` | Deduplicate retries of the same event |
| Entity key | `(tenantId,orderId)` | Select current revision, retract old values |
| Output key | `(businessDate,tenantId,region,currency)` | One current aggregate row |
| Publication scope | `(reportId,businessDate,ruleVersion)` | Result set to replace |
| Source cut | `snapshot-2026-11-29-0215` | Pin authoritative input set |
| Result version | `v1,v2,v3` | History of published releases/corrections |
| Key revision | `revision=11` for HCM | Change sequence for one output key |
| Writer epoch | `lease-epoch=42` | Fence out stale writers |
| Attempt ID | `attempt-2` | Trace execution attempt, **not a business version** |

**Grain** defines exactly what one output row represents: one transaction, one current order, one daily group, one event-time window, or one delta. Keys must include all distinguishing dimensions. If the output key is just `region`, tomorrow's HCM result overwrites today's, or tenant B overwrites tenant A.

### 3.1. Four Version Types Not to Conflate

- **Entity revision**: change sequence of a single order `(tenantId,orderId)`.
- **Output-key revision**: update sequence for a group `(date,tenant,region,currency)`.
- **Result version**: version of the **entire report snapshot**.
- **Attempt ID**: technical execution run, which can change when retrying **the same logical operation**.

For example, worker P1 retrying three times does not mean the business report should advance three versions. A new version is created only when the contract/source cut/valid correction calls for it.

### 3.2. Full Snapshots vs. Partial Snapshots

If P1 computes only HCM revenue, it can emit a **partial aggregate**. It has no right to replace the entire report covering HCM, HN, and DN unless the contract declares the scope is strictly P1's own data. To publish a **full snapshot**, reconcile all source partitions and key coverage before replacing.

## 4. Running Example: Snapshot v1 Corrected to v2

Current orders report for **tenant A**, date **2026-11-29**, all amounts in **USD cents**. Inputs have already resolved duplicates/revisions by `(tenantId,orderId)`; all orders below are `CONFIRMED`.

### 4.1. First Snapshot (v1)

| Order | Region | Amount cents |
| --- | --- | ---: |
| O01 | HCM | 10000 |
| O02 | HCM | 20000 |
| O03 | HN | 12000 |

Results v1:

| Group | Sum | Count |
| --- | ---: | ---: |
| A/HCM | 30000 | 2 |
| A/HN | 12000 | 1 |
| **Total** | **42000** | **3** |

### 4.2. Corrected Snapshot (v2)

O02 amends amount from 20000 down to 15000; O03 moves from region HN to DN while amending amount from 12000 down to 8000.

| Order | Region | Amount cents |
| --- | --- | ---: |
| O01 | HCM | 10000 |
| O02 | HCM | 15000 |
| O03 | DN | 8000 |

Results v2:

| Group | Sum | Count |
| --- | ---: | ---: |
| A/HCM | 25000 | 2 |
| A/DN | 8000 | 1 |
| **Total** | **33000** | **3** |

Compared to v1:

- HCM must become `(25000,2)`, decreasing by 5000.
- HN **no longer appears**.
- DN must appear with `(8000,1)`.
- Total decreases by 9000; order count remains 3.

### 4.3. Appending Two Snapshots into the Same Table

~~~text
v1: A/HCM 30000 2
v1: A/HN  12000 1
v2: A/HCM 25000 2
v2: A/DN   8000 1
~~~

If consumers sum all rows as independent contributions:

\[
42000+33000=75000
\]

that is **wrong** compared to v2's current state of 33000. Appending snapshots is valid only if `resultVersion` is present and consumers know how to **select a single complete version** rather than summing all snapshots.

### 4.4. Scope-Accurate Replace

Once v2 is committed, the **current rows for the day scope** consist solely of A/HCM and A/DN. The old A/HN **vanishes** without needing an explicit per-group delete if replace truly covers the scope.

### 4.5. Upsert While Forgetting HN

~~~text
A/HCM = 25000
A/HN  = 12000  <- stale row
A/DN  =  8000
~~~

The total becomes 45000 instead of 33000. Upserting HCM and DN **does not automatically delete HN**. You must send a delete/tombstone for HN, or replace the entire scope snapshot.

## 5. Append: Adding Facts or Change Events Without Modifying Prior Rows

### 5.1. When Is Append Appropriate?

- **Immutable facts**: each event ID describes a new business occurrence, e.g., an uniquely identified transaction.
- **Audit trail**: recording each change, including `sourceVersion,operationType,who/when` as permitted.
- **Signed delta stream**: each `+/-amount` delta carries an ID and consumers know how to fold it into state.
- **Result history**: storing every report version while consumers read only the designated committed version.
- **Final-only window**: an event-time window emitted once per policy, with out-of-window corrections handled separately.

### 5.2. Append Is Not Idempotent by Default

~~~text
Attempt 1: append E01 succeeds
ACK lost
Attempt 2: append E01 again
Output may contain E01 twice
~~~

An idempotent mechanism can use `(sourceId,eventId)`, unique constraints, transactional appends, or consumer dedup. Using a fresh `attemptId` as the event identifier turns every retry into a **bogus new logical fact**.

### 5.3. Appending a Changelog Is Not Appending Current Snapshots

An event log may contain:

~~~text
O02 revision 1: HCM amount=20000
O02 revision 2: HCM amount=15000
O03 revision 1: HN amount=12000
O03 revision 2: DN amount=8000
~~~

This data is **history**, not four distinct orders. Consumers must pick the current revision, or use `UPDATE_BEFORE/UPDATE_AFTER` or well-defined deltas/retractions. Summing all amounts corrupts the report.

To reconstruct state from an event log, pin **ordering and replay horizon**, handle tombstones, idempotency, and checkpoint protocols. Append does not replace the step of materializing current state.

## 6. Replace: Swapping the Entire Set Within an Authoritative Scope

Replace publishes a **complete snapshot** for a scope, replacing that scope's prior set. The scope may be:

- An entire `(reportId,businessDate,ruleVersion)`.
- An output partition `(businessDate,tenantId)` if the candidate holds **all** data for that partition.
- A finalized window/period snapshot.
- A manifest generation pointing to a set of result files.

### 6.1. Do Not Overwrite Too Broadly

If a table stores 365 days and a job recomputes only November 29:

- **Right**: replace the November 29 scope.
- **Wrong**: wipe the entire 365-day table and write only November 29 data.
- **Wrong**: append v2 into the same partition while consumers still sum v1 rows.

Specify the exact `WHERE businessDate=...` scope or the sink's partition replacement mechanism; never just write "overwrite".

### 6.2. Stage Then Commit Once

~~~mermaid
flowchart TD
    A["Pin source cut, rules, scope"] --> B["Write full candidate v2 to staging"]
    B --> C["Verify manifest, sum/count, keys, checksums"]
    C --> D{"Quality gate PASS?"}
    D -- "No" --> E["Keep published version unchanged"]
    D -- "Yes" --> F["Atomic/conditional commit of result v2"]
    F --> G["Consumers read only committed v2"]
    G --> H["Clean up staging and old versions per retention"]
~~~

Multiple files in object storage **do not atomically replace themselves** simply because each file finished writing. You may need a transaction log or an **atomic manifest pointer**. With databases, use transactions or swap/partition replacement mechanisms at the proper isolation level.

### 6.3. Delete-Then-Insert Risks Exposing Gaps to Consumers

~~~text
DELETE rows for report day=29
-- crash after DELETE committed
INSERT rows for day=29 has not run
~~~

If DELETE and INSERT lack a transaction or versioned swap, consumers may observe an empty table or missing groups. The safe pattern is **complete staging -> quality gate -> single pointer/transaction publish**, and only then clean up old versions.

### 6.4. Full Replace Requires Proof of Fullness

A candidate with internally balanced sums/counts can still **be missing P2**. You need an independent source manifest/cut, complete source partitions, and reconciliation on grain, keys, currency, and schema/rule/reference versions. Without completeness evidence, never write `FINAL` merely because the job emitted some files.

## 7. Upsert: Updating Exact Keys and Handling Deletes Explicitly

### 7.1. A Stable Output Key Is Mandatory

A key might be:

\[
K=(businessDate,tenantId,region,currency,ruleVersion).
\]

Do not use bare `region`, which mixes dates/tenants/currencies. Do not include `attemptId` as part of the business key, because retries would create **new keys** rather than updating old values.

### 7.2. Upsert Needs a Revision Guard When Sources Update

~~~text
HCM revision 10: amount=30000
HCM revision 11: amount=25000
~~~

If revision 10's RPC completes after revision 11's RPC, a "last arrival wins" sink can **regress back to 30000**. Safe rules when revisions have authoritative ordering:

- `incomingRevision > currentRevision`: accept if data is valid.
- `incomingRevision == currentRevision`, same payload: **idempotent retry**.
- `incomingRevision == currentRevision`, different payload: **conflict**.
- `incomingRevision < currentRevision`: **stale**, reject or drop per observable policy.

Do not use worker wall-clock time for business ordering when the contract requires source revisions; clocks can skew and completion order is unstable.

### 7.3. Tombstones Must Be Retained Long Enough

When HN disappears:

~~~text
key=(day=2026-11-29,tenant=A,region=HN,currency=USD)
revision=2
operation=DELETE
~~~

If you physically delete the HN row without keeping a revision guard, a late-arriving revision 1 upsert can **resurrect HN**. A tombstone carrying key and revision rejects stale replays. Tombstone retention must cover the replay horizon, or another durable guard must exist.

### 7.4. Multi-Key Upsert Is Not Whole-Scope Replace

To transition from v1 to v2 requires:

~~~text
UPSERT HCM=(25000,2)
DELETE HN
UPSERT DN=(8000,1)
~~~

Each operation may be atomic **per single key**, yet a consumer reading between the three operations can see a mixed snapshot. If reporting requires a **consistent multi-key snapshot**, use multi-row transactions, write versioned rows then flip a published pointer, or emit a changelog with transaction/commit markers.

### 7.5. Key Changes Require Retracting the Old Contribution

When O03 moves HN -> DN:

\[
\Delta HN=(-12000,-1),\qquad
\Delta DN=(+8000,+1).
\]

An upsert targeting only DN knows nothing about HN unless the operator maintains **before state**. You must compute retraction/correction properly by entity key, or recompute and replace the scope's full snapshot.

## 8. Selection Table by Consumer Read Pattern

| Need | Mode to Prioritize | Requirements |
| --- | --- | --- |
| Store immutable transaction history | Append | Event ID, replay dedup |
| Current entity table | Upsert | Entity key, revision guard, tombstone |
| Complete daily report | Replace | Complete inputs, quality gate, atomic/versioned publish |
| Recompute old day on late event | Replace with new version | Consumers pick latest committed version |
| Only changed groups are emitted | Upsert | Include set of keys to delete |
| Stream aggregate emitting deltas | Append with signed changes | Idempotent delta ID, consumers understand folding |
| Stream aggregate emitting current totals | Upsert | Stable group/window key, monotonic revision |
| Need current snapshot across multiple groups | Replace or multi-key transaction | Separate per-key upserts are insufficient |
| Data split across multiple files | Replace manifest | Prevent consumers from reading staging |
| Report must audit every edit | Append history + published pointer | Do not sum snapshots like facts |

**Rule:** write down in the consumer contract whether data is a **new fact**, a **snapshot**, or a **changelog/delta**, and agree on how committed versions are identified. Never leave consumers guessing semantics from filenames or API names.

## 9. Java 17: Three Modes in One Self-Contained Example

The following program simulates a sink within **one JVM**, using Java 17 and Java Collections. The goal is to clearly see the **logical consequences of each write style**, not to implement a real database or broker.

- `AppendAudit` allows **one eventId bound to one payload**. Retries with matching ID/payload are no-ops; same ID with different content is rejected. This is **idempotent append behavior we added**, not an automatic property of every append sink.
- `ReplaceStore` keeps **one complete snapshot per Scope**. Candidates must match `expectedSum/expectedCount`, contain no out-of-scope groups, and have monotonically increasing versions. Retries with the same version/payload are allowed.
- `UpsertStore` holds the **latest revision per GroupKey**. Deletions are tombstones carrying revisions; stale updates are rejected.
- The code simulates the exact case where HCM updates its value, HN is deleted, and DN is added.
- Results should be reconciled against snapshot v2 from the table in Section 4.

### 9.1. Standalone Java 17 Code

~~~java
import java.time.LocalDate;
import java.util.*;

public final class PublicationModesExample {
    private PublicationModesExample() {}

    private static void required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing " + field);
        }
    }

    public record Scope(LocalDate day, String ruleVersion) {
        public Scope {
            Objects.requireNonNull(day, "day");
            required(ruleVersion, "ruleVersion");
        }
    }

    public record GroupKey(
            Scope scope,
            String tenantId,
            String region,
            String currency) {
        public GroupKey {
            Objects.requireNonNull(scope, "scope");
            required(tenantId, "tenantId");
            required(region, "region");
            required(currency, "currency");
        }
    }

    public record Totals(long sumMinor, long count) {
        public Totals {
            // Example: active-order groups have sum>=0, count>0.
            // Refunds/negative deltas require a different contract.
            if (sumMinor < 0 || count <= 0) {
                throw new IllegalArgumentException(
                        "Invalid group totals");
            }
        }
    }

    public record AuditEvent(String eventId, String payload) {
        public AuditEvent {
            required(eventId, "eventId");
            required(payload, "payload");
        }
    }

    public static final class AppendAudit {
        private final Map<String, AuditEvent> events =
                new LinkedHashMap<>();

        public synchronized void append(AuditEvent event) {
            Objects.requireNonNull(event, "event");
            AuditEvent previous = events.putIfAbsent(
                    event.eventId(), event);

            if (previous != null && !previous.equals(event)) {
                throw new IllegalStateException(
                        "Conflicting event ID: " + event.eventId());
            }
        }

        public synchronized List<AuditEvent> readAll() {
            return List.copyOf(events.values());
        }
    }

    public record PublishedSnapshot(
            long version,
            Map<GroupKey, Totals> groups) {
        public PublishedSnapshot {
            if (version <= 0) {
                throw new IllegalArgumentException(
                        "version must be positive");
            }
            groups = Map.copyOf(
                    Objects.requireNonNull(groups, "groups"));
        }
    }

    public static final class ReplaceStore {
        private final Map<Scope, PublishedSnapshot> latest =
                new HashMap<>();

        // Replaces all groups of a scope after
        // the candidate passes internal checks.
        public synchronized void publish(
                Scope scope,
                long version,
                Map<GroupKey, Totals> completeGroups,
                long expectedSum,
                long expectedCount) {

            Objects.requireNonNull(scope, "scope");
            Map<GroupKey, Totals> immutable = Map.copyOf(
                    Objects.requireNonNull(
                            completeGroups, "completeGroups"));

            long actualSum = 0L;
            long actualCount = 0L;

            for (var entry : immutable.entrySet()) {
                if (!entry.getKey().scope().equals(scope)) {
                    throw new IllegalArgumentException(
                            "Row outside publication scope");
                }

                actualSum = Math.addExact(
                        actualSum, entry.getValue().sumMinor());
                actualCount = Math.addExact(
                        actualCount, entry.getValue().count());
            }

            if (actualSum != expectedSum
                    || actualCount != expectedCount) {
                throw new IllegalStateException(
                        "Candidate fails sum/count quality gate");
            }

            PublishedSnapshot candidate =
                    new PublishedSnapshot(version, immutable);
            PublishedSnapshot previous = latest.get(scope);

            if (previous != null) {
                if (version == previous.version()
                        && candidate.equals(previous)) {
                    return; // Retry with identical content.
                }
                if (version <= previous.version()) {
                    throw new IllegalStateException(
                            "Stale or conflicting result version");
                }
            }

            // Atomic reference replacement inside this JVM only.
            latest.put(scope, candidate);
        }

        public synchronized PublishedSnapshot current(
                Scope scope) {
            return latest.get(scope);
        }
    }

    public record VersionedRow(
            long revision,
            Totals value,
            boolean deleted) {
        public VersionedRow {
            if (revision <= 0) {
                throw new IllegalArgumentException(
                        "revision must be positive");
            }
            if ((deleted && value != null)
                    || (!deleted && value == null)) {
                throw new IllegalArgumentException(
                        "Invalid tombstone/value combination");
            }
        }
    }

    public static final class UpsertStore {
        private final Map<GroupKey, VersionedRow> rows =
                new HashMap<>();

        public synchronized void apply(
                GroupKey key, VersionedRow incoming) {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(incoming, "incoming");

            VersionedRow previous = rows.get(key);

            if (previous != null) {
                if (incoming.revision() < previous.revision()) {
                    throw new IllegalStateException(
                            "Stale keyed update for " + key);
                }

                if (incoming.revision() == previous.revision()) {
                    if (incoming.equals(previous)) {
                        return; // Retry does not mutate state.
                    }
                    throw new IllegalStateException(
                            "Conflicting revision for " + key);
                }
            }

            // Retain tombstones to prevent stale replays from resurrecting keys.
            rows.put(key, incoming);
        }

        public synchronized Map<GroupKey, Totals> visible(
                Scope scope) {
            Objects.requireNonNull(scope, "scope");
            Map<GroupKey, Totals> result = new HashMap<>();

            for (var entry : rows.entrySet()) {
                if (entry.getKey().scope().equals(scope)
                        && !entry.getValue().deleted()) {
                    result.put(
                            entry.getKey(),
                            entry.getValue().value());
                }
            }
            return Map.copyOf(result);
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Scope scope = new Scope(
                LocalDate.of(2026, 11, 29),
                "confirmed-v1");

        GroupKey hcm = new GroupKey(
                scope, "A", "HCM", "USD");
        GroupKey hn = new GroupKey(
                scope, "A", "HN", "USD");
        GroupKey dn = new GroupKey(
                scope, "A", "DN", "USD");

        // APPEND: duplicate event ID with identical content is a retry.
        AppendAudit audit = new AppendAudit();
        audit.append(new AuditEvent("E01", "O01-confirmed"));
        audit.append(new AuditEvent("E02", "O02-confirmed"));
        audit.append(new AuditEvent("E03", "O03-confirmed"));
        audit.append(new AuditEvent("E01", "O01-confirmed"));

        check(audit.readAll().size() == 3,
                "Duplicate append was not suppressed");

        Map<GroupKey, Totals> v1 = Map.of(
                hcm, new Totals(30000L, 2L),
                hn, new Totals(12000L, 1L));
        Map<GroupKey, Totals> v2 = Map.of(
                hcm, new Totals(25000L, 2L),
                dn, new Totals(8000L, 1L));

        // REPLACE: v2 contains strictly the two active groups.
        ReplaceStore replacements = new ReplaceStore();
        replacements.publish(
                scope, 1L, v1, 42000L, 3L);
        replacements.publish(
                scope, 2L, v2, 33000L, 3L);
        replacements.publish(
                scope, 2L, v2, 33000L, 3L);

        PublishedSnapshot published =
                replacements.current(scope);
        check(published.version() == 2L
                && published.groups().equals(v2)
                && !published.groups().containsKey(hn),
                "Replace kept a stale group");

        // UPSERT: update HCM, delete HN, and insert DN.
        UpsertStore upserts = new UpsertStore();
        upserts.apply(
                hcm, new VersionedRow(
                        1L, new Totals(30000L, 2L), false));
        upserts.apply(
                hn, new VersionedRow(
                        1L, new Totals(12000L, 1L), false));

        upserts.apply(
                hcm, new VersionedRow(
                        2L, new Totals(25000L, 2L), false));
        upserts.apply(
                hn, new VersionedRow(2L, null, true));
        upserts.apply(
                dn, new VersionedRow(
                        1L, new Totals(8000L, 1L), false));

        // Retry with same revision/payload must be a no-op.
        upserts.apply(
                hcm, new VersionedRow(
                        2L, new Totals(25000L, 2L), false));

        check(upserts.visible(scope).equals(v2),
                "Upsert view differs from expected v2");

        boolean staleRejected = false;
        try {
            upserts.apply(
                    hn, new VersionedRow(
                            1L, new Totals(12000L, 1L), false));
        } catch (IllegalStateException expected) {
            staleRejected = true;
        }

        check(staleRejected,
                "Old update resurrected a deleted key");

        System.out.println(
                "APPEND_EVENTS=" + audit.readAll().size());
        System.out.println(
                "REPLACE_VERSION=" + published.version());
        System.out.println(
                "REPLACE_GROUPS=" + published.groups().size());
        System.out.println(
                "UPSERT_EQUALS_REPLACE="
                        + upserts.visible(scope).equals(v2));
        System.out.println(
                "HN_TOMBSTONED="
                        + !upserts.visible(scope).containsKey(hn));
        System.out.println(
                "STALE_REJECTED=" + staleRejected);
    }
}
~~~

### 9.2. Expected Output

~~~text
APPEND_EVENTS=3
REPLACE_VERSION=2
REPLACE_GROUPS=2
UPSERT_EQUALS_REPLACE=true
HN_TOMBSTONED=true
STALE_REJECTED=true
~~~

`REPLACE_GROUPS=2` means **two aggregate rows**, not two orders. The two groups A/HCM and A/DN have `sum(count)=3` because there are still three orders in total.

### 9.3. Do Not Overinterpret the Example's Guarantees

- `AppendAudit` adds event-ID dedup on its own. **Real append sinks can still add duplicates** without unique constraints, transactions, or consumer dedup.
- `ReplaceStore.publish` only updates an immutable map reference under `synchronized` inside a single JVM. **There are no durable transactions**, source manifests, or storage commits in the code.
- `UpsertStore` serializes per-key updates, but **does not update HCM, HN, and DN as a multi-key transaction**. Consumers can observe intermediate states.
- `VersionedRow(deleted=true)` retains the tombstone revision. If revision guards are purged too early, replaying old events can resurrect keys.
- `Totals` assumes active-order group results have non-negative sums and positive counts. With returns/refunds or signed deltas, **a different contract is required**; a negative delta does not imply a data error.
- `Math.addExact` in the quality gate prevents silent `long` overflow. If reports span multiple currencies, never add them without unit normalization and a reference version.
- `Map.copyOf` prevents silent mutation of published results in the JVM; it does not automatically provide checksums, WAL, checkpoints, ACLs, or cross-machine fencing.

### 9.4. Why Is `HashMap.putAll` Not Production Upsert?

`putAll` can replace values by key **in memory**, but provides none of:

- Old/new revision ordering rules.
- Idempotency on source replay.
- A durable sink transaction.
- Server-enforced unique constraints.
- Deletes/tombstones and anti-resurrection guards.
- Multi-key atomicity.
- Fencing to block stale writers.

Use Java Collections to **understand the algorithm**, then design the publish protocol around the real capabilities of your database, broker, or object store.

## 10. Batch: Replace Scope After Quality Gate

A batch job may read a finite snapshot and produce a daily report. Here, **replacing the complete set** is usually straightforward to define:

1. Pin input snapshot, source manifest, and rule/reference versions.
2. Each worker computes partials into staging, tagged with `partitionId` and `attemptId`.
3. Select **one committed partial per logical partition**.
4. Merge and reconcile `sum/count`, output grain, unique groups, and currency.
5. Write the candidate output into a new version.
6. The quality gate checks **all source partitions present** and valid data.
7. Switch the published pointer/transaction once, with version guard/fencing.
8. Keep old versions in retention for rollback and auditing if needed.

A worker holding only 20% of the input must not replace the **entire** report while 80% is missing. If outputs are partitioned per tenant/day and each worker holds **one complete tenant/day**, it can replace that sub-scope with an appropriate manifest.

### 10.1. A Computed Partial Is Not Yet a Committed Partial

~~~text
Read input -> computed in RAM
            -> written to staging
            -> selected as committed partial
            -> all partitions covered
            -> global result validated
            -> publication committed
~~~

Crashes at different points have different consequences. If a job wrote staging but died before commit, consumers must not treat staging as FINAL. If the sink committed but the ACK was lost, retries must have a way to identify the same logical publication.

## 11. Streaming and Micro-Batch: Snapshots, Deltas, and Current Values

A stream has micro-batches:

~~~text
Micro-batch 1: HCM receives +100
Micro-batch 2: HCM receives +50
Current total: HCM=150
~~~

Three ways to emit:

- **Append facts/deltas:** emit `+100` and `+50` with unique operation IDs; consumers fold to 150.
- **Upsert current value:** emit `HCM=100` then `HCM=150` with increasing revisions.
- **Replace a finalized snapshot:** publish full current state at a defined source cut/epoch.

**Wrong:** appending two snapshots `HCM=100` and `HCM=150` and having consumers sum them to 250. You must distinguish a **new contribution** from a **new state snapshot**.

### 11.1. Micro-Batch Boundaries Are Not Business Boundaries

A micro-batch may hold only the first half of a count/event-time window. If the job replaces the whole window after each micro-batch before data is complete, it must mark the state **PRELIMINARY**. Never call a partial snapshot FINAL just because a micro-batch finished.

### 11.2. A Stream Has No Global EOF

In unbounded streaming, "final result" must refer to a **source offset cut, event-time window, or commit epoch**. Upserting keyed aggregates suits current-view dashboards, whereas replace can suit periodic snapshots or corrections after a window closes. Appending a changelog suits consumers needing history with enough state to reconstruct views.

## 12. Event-Time Windows and Late Events

For a window:

\[
W=[startInclusive,endExclusive)
\]

An output key may be:

\[
(tenantId,groupKey,windowStart,windowEnd,currency,ruleVersion).
\]

If a late event arrives within the window's **allowed lateness**, already-emitted aggregates can change:

- If emitting **append** snapshots, consumers must pick the latest version or understand retractions; do not sum two absolute totals.
- If emitting **upsert**, increment revisions per `(groupKey,window)`.
- If emitting **replace**, build a **complete** window/period candidate and publish atomically.
- If emitting `FINAL` only once, the policy must state how events beyond the grace period are handled.

A **watermark** is an event-time progress signal per policy—not a source offset or absolute proof that every prior event has arrived. Late corrections after FINAL are usually a **new result version**; do not disguise them as retries of the old snapshot/rule/source cut.

### 12.1. When Dimensions/Versions Change

A revenue report by `customerTier` may need recomputation when the tier reference table changes. If an order shifts from GOLD to SILVER, retract the contribution from GOLD and add it to SILVER, or replace the properly scoped snapshot. Store `dimensionVersion` or `asOfTime` to explain why group sets changed.

### 12.2. When a Group Disappears

A group with no remaining eligible records may **disappear from the new aggregate output**. If the sink uses upsert, omission **is not a delete command**. You must diff old/new key lists or emit authoritative deltas/tombstones. If the sink uses scope-accurate replace, the old group vanishes after commit.

## 13. Retries, Checkpoints, and Commits Form One Contract

### 13.1. Four Non-Equivalent Milestones

| Milestone | Meaning | Safely Published? |
| --- | --- | --- |
| **READ** | Reader received event from source | No |
| **COMPUTED** | Worker computed map/sum in RAM | No |
| **STAGED** | Candidate/partial written to staging area | Not necessarily |
| **VALIDATED** | Quality gate PASS | Not yet, if uncommitted |
| **PUBLISHED** | Sink confirms authoritative commit/version | Yes, within sink protocol scope |
| **SOURCE CHECKPOINTED** | Source position and state pinned consistently | Must verify alignment with output boundary |

A pipeline that reads events from a log, aggregates in RAM, and commits source offsets **before** the sink has durable results can **lose contributions** on crash. Conversely, if the sink already appended successfully while the source checkpoint did not advance, replay can create **duplicates**.

**End-to-end exactly-once does not emerge automatically** from `upsert`, `ConcurrentHashMap`, or source offsets. It depends on the source connector protocol, state backend, checkpointing, sink transactions/idempotency, and consumers.

### 13.2. Append After Lost ACK

~~~text
Source event E01 -> sink append succeeds
ACK is lost
Worker retries E01
~~~

Without a stable event ID and dedup, the sink may write two E01 records. A new `attemptId` must never become a new logical event ID. When the sink has unique keys/transactions or consumer dedup with sufficient retention, retries become no-ops.

### 13.3. Replace After Crash

~~~text
Candidate v2 staged, quality gate PASS
Commit v2 succeeds
Worker crashes before receiving ACK
Worker retries same (scope, resultVersion, payload)
~~~

If the sink recognizes the same logical publication, the retry can return the committed result **without creating another version**. If every retry increments the version, a technical failure gets misinterpreted as multiple business corrections.

### 13.4. Upsert After Restoring an Old Checkpoint

~~~text
HN revision 2 = DELETE committed
Worker restarts from an earlier state/offset
Replays HN revision 1 = 12000
~~~

If the tombstone/revision guard is still active, revision 1 is rejected. If logic simply runs `put(key,value)`, HN can be **resurrected** despite the published correction.

**Checkpoints must include whatever state is needed for version checks, dedup, keyed state, open windows/timers, and source positions** per the engine protocol. Never checkpoint only `sum` and assume replays will work cleanly.

## 14. Distributed Processing: One Partial and One Authoritative Commit

A report has three source partitions `P0,P1,P2`. Worker A writes partial P1 then dies before the scheduler receives the ACK; worker B reruns P1:

~~~text
P1 attempt-1 => (sum=7000,count=3)
P1 attempt-2 => (sum=7000,count=3)
~~~

Summing both partials is **wrong**, even though `sum/count` is associative. Solution:

1. Pin `sourceSnapshotId`, `ruleVersion`, and the expected partition manifest.
2. Each worker writes partials to staging with `partitionId` and `attemptId`.
3. Choose exactly **one committed partial** per `(logicalRun,snapshotId,partitionId,ruleVersion)`.
4. Merge valid partials, verify full coverage and no overlapping partitions.
5. Reconcile `sum/count`, key counts, grain, currency, and data conditions.
6. Write candidate `resultVersion` to staging.
7. Commit the version with a conditional transaction/manifest pointer.
8. Expose the newly committed version to consumers, never unfinished attempts/staging.

### 14.1. Fencing Stale Owners

Worker A has epoch 41 and stalls due to GC/network. Scheduler reassigns ownership to B at epoch 42; B publishes v3. A wakes up and attempts to publish v2.

The sink must verify the **fencing token/owner epoch/monotonic result version** at the commit boundary. With "last arrival wins", A could overwrite the newer version. Checking worker status on a dashboard is **insufficient** to stop already-dispatched side effects.

### 14.2. Repartitioning Does Not Change Business Grain

Scaling 4 -> 12 workers changes physical partition counts, yet **the same input cut/rules** must yield equivalent business results. If P1 splits into P1a/P1b, prove the new sets **neither overlap nor leave gaps** relative to old P1. Never merge both P1 and P1a/P1b if they share records.

### 14.3. Hot Keys and Contention

If 90% of events belong to HCM, many workers upserting HCM may contend and deliver old/new updates out of order. Local pre-aggregation reduces write amplification, but you must still resolve **dedup/revisions by OrderKey** and emit proper deltas before aggregating by RegionKey. Do not blindly salt revisions of the same entity across uncoordinated owners.

## 15. Different Sinks Support Different Boundaries

| Sink | Append | Replace | Upsert | What Must Be Verified |
| --- | --- | --- | --- | --- |
| Relational database | Insert event rows | Delete+insert in transaction / partition swap if supported | Unique-key update with version guard | Isolation, constraints, multi-row transactions |
| Object storage | Write new objects | Versioned files and manifest/transaction log | No native row-upsert on plain objects | Atomic published pointer, reader snapshots |
| Event broker | Append changelog | Not typically replacing whole log | Compacted keyed topic/tombstones for consumer views | Partition ordering, compaction, retention |
| Key-value store | Insert new keyed facts | Namespace/version swap if supported | Conditional put/CAS per key | Stale revisions, multi-key transactions |
| Search/index | Add documents | Reindex and swap alias if supported | Index by stable document ID | Refresh visibility, deletes, concurrency |

This table describes **principles**, not guarantees for a specific vendor/version. A compacted broker log may still keep older versions on disk per retention, while the **upsert view** is the latest state consumers materialize per key. Object storage completing individual file writes **does not atomically replace multiple files**.

### 15.1. SQL Illustrating a Stable Key

~~~sql
CREATE TABLE daily_totals (
    business_date DATE NOT NULL,
    tenant_id VARCHAR(80) NOT NULL,
    region VARCHAR(80) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    sum_minor BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    result_revision BIGINT NOT NULL,
    PRIMARY KEY (
        business_date, tenant_id, region, currency
    )
);
~~~

This is an example table, not a production schema covering all requirements. Upsert/conditional update syntax varies by database. The business idea when committing v2 as a whole:

~~~text
BEGIN TRANSACTION
  VERIFY source cut, writer epoch, expected result revision
  UPSERT HCM = (25000,2)
  DELETE HN (with version guard)
  UPSERT DN = (8000,1)
  VERIFY result count/sum and key coverage
COMMIT
~~~

The snippet above is a **pseudo-transaction**, not verbatim executable SQL. If the sink lacks multi-key transactions, use versioned snapshots/published manifests so consumers never observe half-old, half-new state.

### 15.2. Do Not Keep Only the Current View When Auditing Is Required

A current table showing HCM=25000 does not tell you it used to be 30000 or why it dropped. You can keep an **append-only audit/changelog** containing source cuts, event IDs, entity/key revisions, rule versions, and commit IDs alongside a **materialized current view** maintained via upsert. The two products have different grains and read patterns.

### 15.3. Cleaning Up Old Versions Must Account for Active Readers

After switching the published pointer v1 -> v2, consumers may still be reading v1 under an older snapshot. Deleting v1 files immediately can crash active readers mid-read. Configure retention/GC around active readers, rollbacks, and checkpoints; publishing v2 does not mean all v1 files are safe to delete.

## 16. Consumers Must Understand the Data Contract

Producers must state clearly in schemas/manifests:

- Is this an **immutable fact**, an **absolute current snapshot**, or a **signed delta/changelog**?
- Should consumers read all rows or only `latest committed resultVersion`?
- Which tenant/date/currency/window/rule dimensions form the output key?
- What do updates/deletes and tombstones mean?
- Does a post-FINAL correction replace a snapshot or add a delta?
- Do reads across multiple GroupKeys require the **same commit epoch**?
- Is reading uncommitted staging/partial attempts prohibited?
- If the same event/change arrives again, which field does the consumer deduplicate on?

### 16.1. Per-Key Atomic Writes Are Not Scope-Wide Atomic Reads

A database can commit each row atomically, yet a reader querying HCM at t1 and HN at t2 can still observe **two different versions**. One complete new file does not guarantee a 100-file table switched versions simultaneously. For a consistent snapshot, you need **snapshot isolation, transactions, or manifest selection** per sink capabilities.

### 16.2. Distinguishing Absolute Values from Deltas

If a producer emits two current values `HCM=100` and `HCM=150`, consumers must pick only the latest version so current=150. If a producer emits deltas `+100` then `+50` with distinct operation IDs, consumers can fold them to 150. **Appending absolute totals and then summing those totals** gives 250—broken semantics.

### 16.3. Global Version vs. Per-Key Version

One report may comprise HCM at revision 7 and DN at revision 2, both belonging to **resultVersion 15**. If consumers only inspect `max(keyRevision)`, they cannot tell which keys belong to the same snapshot. A shared publication marker/version is required when reports need global consistency.

## 17. Metrics and Operational Observability

| Metric | Question to Answer |
| --- | --- |
| `current_published_version_by_scope` | Which version is currently active? |
| `publication_commit_duration` | How long did commit take? |
| `publication_commit_failures` | How many times did validation PASS but publish FAIL? |
| `candidate_staging_age` | Are candidates orphaned in staging? |
| `append_duplicate_suppressed` | How many same-event-ID retries were deduplicated? |
| `append_event_id_conflicts` | Did same ID with different content appear? |
| `upsert_stale_rejections` | Did stale revisions attempt to write? |
| `upsert_same_revision_conflicts` | Same key/version with different payload? |
| `tombstones_written` / `tombstone_age` | Key deletions and how long version guards are kept? |
| `keys_inserted/updated/deleted` | Why did the current view size change? |
| `expected/committed_source_partitions` | Does full replace have complete inputs? |
| `aggregate_sum_diff` / `aggregate_count_diff` | Does arithmetic match manifest/reference? |
| `output_key_duplicates` | Are there two current rows for one business key? |
| `fencing_rejections` | Were writers with expired leases blocked? |
| `sink_retry_count` / `idempotency_hit_count` | Are replays causing side effects? |
| `consumer_visible_result_version` | Which version are consumers observing? |
| `source_checkpoint_age` | How far back will a restart replay? |
| `late_correction_count` | How many reports/windows were amended? |
| `storage_version_count` / `gc_lag` | Are old versions and tombstones bloating storage? |

Measure **publication speed** alongside **latency, correctness, and availability**. A sink writing 10,000 rows/second while keeping stale groups or losing commit markers is not a success.

Never attach high-cardinality `eventId` or `orderId` directly as metric labels; use secured traces/logs, quarantine stores, manifests, and lineage for granular inspection.

## 18. Test Matrix for the Three Modes

| Scenario | PASS Criterion |
| --- | --- |
| Append new event ID | Exactly one logical fact added |
| Retry append with same ID/payload | No additional logical fact if contract requires idempotency |
| Append same ID with different payload | Conflict |
| Append two snapshots v1 and v2 | Consumers do not sum both into current |
| Replace v1 -> v2 | Current scope contains only v2 keys |
| HN absent in v2 | Old HN disappears after replace |
| Replace day 29 | Does not delete day 28, 30, or other tenants |
| Replace missing source P2 | Do not publish |
| Replace candidate fails sum/count | Quality gate FAIL |
| Retry replace same version/payload | No-op |
| Replace same version with different payload | Conflict |
| Replace older version after newer | Rejected |
| Upsert new key | Current row inserted accurately |
| Upsert higher revision | Current value updated accurately |
| Retry same key/revision/payload | No-op |
| Same key/revision, different payload | Conflict |
| Stale key revision arrives late | Stale rejected |
| Upsert tombstone | Key vanishes from visible view |
| Replay prior to tombstone | Key does not resurrect |
| Move HN -> DN | HN deleted and DN inserted |
| Crash amid three keyed updates | Do not declare global snapshot FINAL until all committed |
| Source amount 0 | Count still increments if record is eligible |
| Two currencies | Not summed directly across units |
| Source offset commits before sink | Crash test catches lost contribution |
| Sink commits before checkpoint | Replay does not duplicate side effects |
| Stale writer after lease loss | Fencing blocks write |
| Late event after window FINAL | Correction or side-output emitted per policy |
| Window PRELIMINARY then FINAL | Consumers do not sum two absolute snapshots |
| Change worker/partition count | Same cut/rules yield identical business result |
| Consumer reads latest version | Never observes unfinished staging/partials |
| Valid empty candidate | Full replace can produce empty snapshot if source coverage complete |
| Tombstone GC'd | Old replays cannot resurrect within pinned horizon |

### 18.1. Append Invariants

1. Each logical event ID has at most one recognized contribution within the dedup scope.
2. Retrying the same ID/payload does not alter current state once processed by the consumer.
3. Duplicate event IDs with differing payloads must raise conflicts rather than picking by arrival order.
4. Appended absolute snapshots must never be interpreted as summed deltas.

### 18.2. Replace Invariants

1. After committing version v, **the entire visible set in scope equals candidate v**.
2. Scopes outside the replace boundary remain untouched.
3. Candidates pass source completeness, sum/count, uniqueness, and quality gates before commit.
4. Retrying the same `(scope,version,payload)` does not create another logical publication.
5. Lower versions or stale writers cannot overwrite a newly committed version.

### 18.3. Upsert Invariants

1. Each key holds a single current value at the highest accepted revision, or a tombstone.
2. Same key/revision with different payload is a conflict.
3. Keys **absent from the operation** are not deleted automatically.
4. Tombstones/version guards prevent stale replays within the guaranteed horizon.
5. Per-key atomicity does not make the multi-key current view a consistent snapshot.

### 18.4. Property-Based and Fault Injection Testing

A solid test suite should permute delivery orders from the same logical changes:

- Reorder revisions and replay a single revision multiple times.
- Send the same operation ID with two different payloads.
- Crash after sink commit but before ACK/offset checkpoint.
- Crash between writing v2 files and committing the manifest.
- Crash amid UPSERT HCM, DELETE HN, and UPSERT DN.
- Send a lower-revision update after a tombstone.
- Rerun the same source cut/rules with varying worker counts.
- Create keys with the same region but different dates/tenants/currencies.
- Have both old-epoch and new-epoch workers attempt to publish.
- Inject late events or dimension corrections after FINAL.
- Use large amounts to test `long` overflow and decimal policies.
- Have consumers read between keyed writes to verify consistency requirements.

The Java example in Section 9 is a **single-JVM** simulation and does not prove real sink atomic commits/transactions. Always test real connectors and consumers in integration tests.

## 19. Practice Exercises with Answers

### 19.1. Recomputing a Daily Revenue Report

V1 has HCM=30000, HN=12000. V2 has HCM=25000, DN=8000. If both are **full snapshots**, which mode fits?

**Answer:** **Replacing the daily scope** with a new resultVersion is usually clearest. Upsert can also work if emitting **update HCM, delete HN, insert DN** with suitable consistency. Appending both snapshots works only if consumers pick one version rather than summing them.

### 19.2. Upserted Yet HN Still Appears on the Dashboard

V2 upserted HCM and DN; HN was not sent.

**Answer:** Upsert does not automatically delete absent rows. You need a DELETE/tombstone for HN, or a full-scope replace.

### 19.3. Two Workers Emit the Same Revision with Different Amounts

Worker A sends HCM revision 11 sum 25000; worker B sends HCM revision 11 sum 27000.

**Answer:** **Conflict**—never randomly accept whichever arrives last. Reconcile source cut, rule version, entity/delta lineage, and revision authority.

### 19.4. An Append Event Succeeded but the ACK Was Lost

Producer retries E01 with the same ID.

**Answer:** Safe only if the sink/consumer enforces idempotency on E01. Blindly appending every attempt produces duplicates.

### 19.5. Replace Deletes Other Days

A job computing only November 29 overwrites the entire 365-day results table.

**Answer:** Wrong publication scope. Replace only the relevant partition/day or commit a versioned snapshot with an appropriate manifest.

### 19.6. Why Don't Three Keyed Operations Automatically Form One Snapshot?

After updating HCM, a consumer reads before HN is deleted.

**Answer:** It may observe **HCM from v2 and HN from v1**. You need a multi-key transaction or a versioned publish pointer when reporting requires atomic snapshots.

### 19.7. Window Emits Preliminary Then Correction

Window 10:00–10:10 emits total 100, then total 120 when a late event arrives.

**Answer:** If emitting **two absolute snapshots**, consumers pick the higher-versioned 120. If **deltas**, emit `+100` and `+20` with unique operation IDs. Appending 100 then 120 and summing to 220 is wrong.

### 19.8. Tombstone Purged Too Early

HN is deleted at revision 20; the tombstone expires after one hour. Two days later the source replays revision 19.

**Answer:** Without another durable revision guard, HN risks resurrecting. Retention must match the replay horizon or use another stale-update defense.

### 19.9. Workers Scaled from 4 to 12

Same source cut, rules, and scope, different worker count.

**Answer:** Output must be equivalent in business grain and defined arithmetic. Changing parallelism does not justify a different business result version; retries/repartitioning must preserve coverage and avoid double-counting partials.

### 19.10. Need Both Audit History and Current Balance

**Answer:** Use an **append-only change log** for history and an **upsert materialized view** for current state, or versioned snapshots if full-period reads are needed. Document clearly that the two products carry different semantics.

## 20. Publication Mode Implementation Checklist

- **Grain:** Does an output row represent a fact, current entity, keyed aggregate, window, or delta?
- **Mode:** Are append, replace, or upsert chosen by semantics rather than API names?
- **Key:** Are tenant, date, currency, region, window, and ruleVersion included?
- **Scope:** Which date/tenant/partitions does replace affect, and does the candidate cover the full scope?
- **Completeness:** Are source manifest, cut, reference versions, and partial coverage pinned?
- **Numerics:** Are sum/count, amount=0, nulls, overflow, currency/rounding verified?
- **Version:** Are source revision, output-key revision, result version, and attempt ID distinguished?
- **Delete:** Does a vanished group receive a tombstone/delete or full replace?
- **Retry:** Stable operation ID; lost ACKs do not duplicate contributions?
- **Ordering:** Stale late updates rejected; same revision with differing payload detected?
- **Atomicity:** Do we need per-key atomicity or multi-key snapshots, and does the sink truly support it?
- **Publication:** Staging -> quality gate -> conditional commit; consumers never read unfinished builds?
- **Checkpoint:** Are source positions, state, and sink side effects aligned on consistent boundaries?
- **Streaming:** Are watermarks, late corrections, PRELIMINARY/FINAL, and tombstones under contract?
- **Distributed:** Are ownership, partial retries, rebalances, fencing, and commit registries covered?
- **Consumer:** Do consumers pick the latest committed version or fold deltas/changelogs?
- **Retention:** Are history, tombstones, and manifests retained long enough for replays/rollbacks?
- **Verification:** Are missing DELETEs, stale revisions, wrong-scope overwrites, multi-key crashes, retries, and consumer readbacks tested?

**Conclusion:** **Append** suits facts/changes with independent IDs and meanings; **replace** suits producing a **complete result set** for a defined scope and publishing it consistently; **upsert** suits **current state on stable keys**, provided you enforce revision guards, deletes/tombstones, and multi-key publication boundaries where needed. In DATA_PROCESSING, correctness does not end at `collect()` or `groupingBy()`: you must design **grain, scope, versioning, checkpoints, transactions, and consumer read contracts** so Java Collections/Stream API, batch, streaming, and distributed pipelines never drop, duplicate, or mispublish results.
