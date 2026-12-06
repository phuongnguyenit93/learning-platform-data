# Handling Conflicts When Keys Match With Differing Data

> **Chapter:** Deduplication  
> **Module:** DATA_PROCESSING — Designing pipelines for normalization, filtering, transformation, grouping, join, and aggregation with Java Collections and the Stream API; applying them to batch, streaming, and distributed processing, including state, time windows, backpressure, failures, and result verification.

A system receives two messages with the same `eventId = "pay-42"`. The first message records an amount of **100.00**, while the second records **120.00**. If you simply use `distinct()` or pick the first-arriving message, the system may silently drop one value. If you sum both, the system double-counts the same business transaction. If you keep the later-arriving record, results can shift whenever network conditions, retries, or partition ordering change.

**Two records sharing the same key are not necessarily identical copies.** They may be a verbatim redelivery, a versioned correction, a source bug, or two distinct entities mistakenly assigned the same key. Reliable deduplication requires a **conflict arbitration policy**, a decision audit trail, and clear bounds on latency, state retention, and determinism.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish `exact duplicate`, `semantic duplicate`, `same-key conflict`, and valid amendments (*versioned update*).
2. Design identifying keys and deduplication scope before selecting algorithms or state storage.
3. Choose among `reject/quarantine`, authoritative-source precedence, revision precedence, justified field-level merge, or manual reconciliation.
4. Use Java `record`, `Map`, `List`, `BigDecimal`, and the `Stream API` to group, compare normalized payloads, and produce deterministic outcomes.
5. Explain why arrival-time `last write wins` is usually non-reproducible, along with limitations of TTL, watermarks, checkpoints, and distributed execution.
6. Test idempotency, input-order independence, version arbitration, and the impact of amendments on joins/grouping/aggregation.

## 2. Defining What “Duplicate” Means

Before dropping records, agree on **identity** (fields identifying the same entity or event) and **payload** (fields carrying business content). For a payment event, `eventId` may uniquely identify an event; for order status, `orderId` may represent *an entity evolving across multiple revisions*. Both cases require different policies.

| Case | Example With Same `eventId` | Interpretation | Usually Appropriate Decision |
| --- | --- | --- | --- |
| Verbatim repeat | `rev=1, amount=100` appears twice, all relevant fields equal | Retry or replay of one exact version | Count once, increment duplicate metric |
| Semantically equivalent repeat | `" 100.0 "` and `"100.00"` with same currency and decimal policy | Different raw forms normalizing to identical payload | Can treat as duplicate **after valid normalization** |
| Same-revision conflict | `rev=1, amount=100` and `rev=1, amount=120` | Two conflicting values for same key and version | Quarantine/reconcile, or apply defined authoritative-source policy |
| Versioned amendment | `rev=1, amount=100` and `rev=2, amount=120` | Event has newer version per contract | If revision is meaningful and reliable, rev 2 replaces rev 1 |
| False key collision | Two tenants both have `eventId="42"` | Under-scoped key design | Use composite key (`tenantId`, `eventId`), do not drop record |
| Late-arriving record | Rev 1 arrives after rev 2 | Arrival order does not match version order | Do not replace rev 2 with rev 1 due to late arrival |

**Do not define the deduplication key using all payload fields.** If you use `(eventId, amount)` as the key, two records sharing `eventId` with different amounts turn into two distinct keys and will never be detected as a conflict. Conversely, using only `customerId` across all customer transactions mistakenly drops legitimate transactions.

### Event-Keyed vs. Entity-Keyed?

- **Immutable events:** one `eventId` must bind to a single payload. Same ID with a differing payload is an error or contract violation; permit replacement only via an explicit amendment mechanism.
- **Versioned entities:** `orderId` has multiple `revision` states. Same `(orderId, revision)` with differing payloads is a conflict; a higher revision can replace older state when the source guarantees increasing versions.
- **Commands:** `idempotencyKey` enables safely retrying command submissions. Same key with differing command parameters must return a conflict error instead of silently accepting it as the same request.

Source precedence, ID reuse rules, tenant scope, sequence ordering, and state retention duration are **part of the data contract**, not arbitrary implementation details.

## 3. Normalize Before Comparing, Without Losing Meaning

Raw string comparisons frequently produce false conflicts:

```text
Raw A: eventId=" pay-42 ", region=" hcm ", amount="100.0"
Raw B: eventId="pay-42",   region="HCM",   amount="100.00"

If contract permits:
  eventId -> strip
  region  -> trim, uppercase, map aliases via standard table
  amount  -> BigDecimal with scale=2, same currency unit

Canonical A == Canonical B
=> Two deliveries carry identical business content, treatable as duplicate.
```

Normalization must rely on source metadata. **Never guess** in these cases:

- `"00123"` and `"123"` may be distinct IDs; parsing as a number strips leading zeros.
- `"1,250"` can mean `1.250` or `1250` depending on locale; define the source explicitly.
- `100 USD` and `100 VND` are not equivalent; if converting currencies, fix exchange rate, timestamp, and rounding rules.
- `null` and `0` differ; a missing field cannot be turned into `0` to make two payloads match.
- Timestamps representing the same instant may carry different offsets; compare as `Instant` if the contract defines an absolute instant, while retaining local time info if business rules rely on local wall time.
- Changing case on codes is safe only when the namespace defines them as equivalent.

When reference data is involved, pin `schemaVersion`, `normalizationRuleVersion`, and lookup snapshots. If two nodes use different alias tables, one node may classify a pair of records as a duplicate while another classifies it as a conflict.

### Payload Comparison vs. Byte Comparison

Byte-level comparison of JSON/text can treat two equivalent objects as different due to field ordering, whitespace, or number formatting. Using a `record` with parsed/normalized fields provides **semantic equality**; still, watch out that `BigDecimal.equals` distinguishes scale (`100.0` differs from `100.00`). If the business domain treats those representations as equivalent, normalize scale or compare consistently with `compareTo`.

Payload hashes or fingerprints can accelerate duplicate detection, yet **matching hashes are not absolute proof of equal payloads** because collisions can occur. When correctness is critical, verify canonical content or establish collision-handling policies with accepted risk.

## 4. Conflict Resolution Policies

No single policy fits every column and data source.

| Policy | When to Use | Risks or Conditions |
| --- | --- | --- |
| **Quarantine** entire conflicting key | High accuracy required; unclear which copy is right | Reduces data coverage, requires reconciliation and backfill workflows |
| **Reject** conflicting update | Once recorded, a key/revision cannot change content | Must return error feedback to source and keep audit trail |
| **Highest revision wins** | Revisions issued by authoritative source, monotonic per key | Unreliable revisions or multiple independent writers break “max” |
| **Source precedence** | Clear hierarchy of authoritative sources per field category | Must resolve ties at same precedence and version rules |
| **Event time / sequence** | Clear “latest event” rule with consistent tie-breaker | Clock skew, identical timestamps, `eventTime` may not equal revision |
| **Field-level merge** | Different sources legitimately own different fields | Must not arbitrarily merge into a state that never existed |
| **Deterministic representative** | System accepts a contract-approved tie-breaker (e.g., source ID) | Determinism **does not prove** the chosen representative is correct |
| **Last write wins by processing time** | Only when business genuinely wants last-written record and accepts variance | Retries, backlogs, and run schedules can change results |

**Warning on “newest”:** `eventTime`, `ingestedAt`, `processedAt`, `updatedAt`, and `revision` are not synonymous. Rev 2 can arrive before or after rev 1; event time may stay unchanged during bug fixes. If “latest revision” is required, rely on a **contracted revision/sequence**, not “whichever message arrived last.”

### A Concrete Policy to Study and Verify

This lesson uses the following rule set:

1. Business key is `eventId` (assumed unique within the illustrative dataset).
2. Each `revision` is a state version, monotonically increasing from the source.
3. For the same `(eventId, revision)`, equal canonical payloads are duplicates.
4. For the same `(eventId, revision)` with differing canonical payloads, mark a conflict and **quarantine the entire key**. Do not pick arbitrarily.
5. If all revisions of a key are conflict-free, select the highest revision.
6. Output records duplicates, conflicts, accepted state, and rule version to support replay.

This is a **conservative** choice: a conflict even on an older revision isolates the key despite a newer revision existing. Production systems may allow an authoritative source to resolve history or isolate only one revision, provided that rule is documented before implementation.

## 5. Decision Diagram

```mermaid
flowchart TD
    A["Receive record + source + version"] --> B["Parse and normalize key/payload"]
    B --> C{"Valid key and payload?"}
    C -->|No| Q["INVALID -> quarantine / reject"]
    C -->|Yes| D["Lookup state by key + revision"]
    D --> E{"Same revision already present?"}
    E -->|No| F["Add revision candidate"]
    E -->|Yes| G{"Canonical payloads equal?"}
    G -->|Yes| H["DUPLICATE -> increment metric"]
    G -->|No| I["CONFLICT -> store distinct variants"]
    F --> J{"Any conflict across key?"}
    H --> J
    I --> K["Quarantine key + audit"]
    J -->|Yes| K
    J -->|No| L["Select highest revision"]
    L --> M["Emit accepted snapshot"]
    K --> N["Reconcile / fix source / backfill"]
```

Important note: the diagram depicts **logical decisions over collected data**. In streaming, state can change as additional records arrive. Already-published outputs cannot be assumed permanently final if a conflicting record for the same revision arrives later. In that case, a contract must exist to retract, amend, or flag published outputs as conflicting.

## 6. Java 17: Order-Independent Conflict Detection

The following example processes a batch of transaction events containing `eventId`, `revision`, `region`, `amount`, and `eventTime`. Assumptions:

- `eventId` uniquely identifies one event within the batch; `revision >= 1`.
- `region` accepts only `HCM` or `HN` under the illustrative normalization rules.
- `amount` uses a decimal point, is non-negative, and has at most two significant decimal places; no automatic unit or locale conversion.
- `eventTime` is an ISO-8601 timestamp representing `Instant`; part of the payload, **not** used as revision.
- Malformed data triggers **fail-fast** in this example. Production pipelines can route invalid records to an error stream and continue processing valid ones.

The code below can be saved as `DedupConflictDemo.java` and run on Java 17+.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public class DedupConflictDemo {
    record Raw(
        String eventId,
        long revision,
        String region,
        String amount,
        String eventTime
    ) {}

    // Payload is canonical; holds no delivery-dependent fields.
    record Payload(String region, BigDecimal amount, Instant eventTime) {}

    record Event(String eventId, long revision, Payload payload) {}

    record Conflict(String eventId, long revision, List<Payload> variants) {
        Conflict {
            variants = List.copyOf(variants);
        }
    }

    record Result(
        Map<String, Event> accepted,
        List<Conflict> conflicts,
        int duplicateCount
    ) {
        Result {
            accepted = Map.copyOf(accepted);
            conflicts = List.copyOf(conflicts);
        }
    }

    static Event canonicalize(Raw raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.revision() < 1) {
            throw new IllegalArgumentException("revision must be >= 1");
        }

        String id = Objects.requireNonNull(
            raw.eventId(), "eventId").strip();
        String region = Objects.requireNonNull(
            raw.region(), "region").strip().toUpperCase(Locale.ROOT);

        if (id.isBlank() || !Set.of("HCM", "HN").contains(region)) {
            throw new IllegalArgumentException("Invalid eventId/region");
        }

        String amountText = Objects.requireNonNull(
            raw.amount(), "amount").strip();
        if (!amountText.matches("[0-9]+(\\.[0-9]+)?")) {
            throw new IllegalArgumentException("Invalid decimal format");
        }

        // Reject digits beyond meaningful cent precision.
        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        Instant time = Instant.parse(Objects.requireNonNull(
            raw.eventTime(), "eventTime").strip());

        return new Event(
            id, raw.revision(), new Payload(region, amount, time)
        );
    }

    static Result resolve(List<Raw> rawEvents) {
        Objects.requireNonNull(rawEvents, "rawEvents");

        // TreeMap gives deterministic key/revision iteration;
        // every revision of a key is checked, not just the latest one.
        Map<String, NavigableMap<Long, List<Event>>> byKey =
            new TreeMap<>();

        for (Raw raw : rawEvents) {
            Event event = canonicalize(raw);
            byKey.computeIfAbsent(
                    event.eventId(), ignored -> new TreeMap<>())
                .computeIfAbsent(
                    event.revision(), ignored -> new ArrayList<>())
                .add(event);
        }

        Comparator<Payload> payloadOrder = Comparator
            .comparing(Payload::region)
            .thenComparing(Payload::amount)
            .thenComparing(Payload::eventTime);

        Map<String, Event> accepted = new TreeMap<>();
        List<Conflict> conflicts = new ArrayList<>();
        int duplicateCount = 0;

        for (var keyEntry : byKey.entrySet()) {
            String key = keyEntry.getKey();
            NavigableMap<Long, List<Event>> versions = keyEntry.getValue();
            boolean hasConflict = false;

            for (var revisionEntry : versions.entrySet()) {
                List<Event> occurrences = revisionEntry.getValue();

                // Record equality on Payload relies on normalized data.
                List<Payload> variants = occurrences.stream()
                    .map(Event::payload)
                    .distinct()
                    .sorted(payloadOrder)
                    .toList();

                // Each exact repeat beyond one copy per canonical
                // payload counts as a duplicate.
                duplicateCount += occurrences.size() - variants.size();

                if (variants.size() > 1) {
                    conflicts.add(new Conflict(
                        key, revisionEntry.getKey(), variants
                    ));
                    hasConflict = true;
                }
            }

            // Conservative policy: conflict at any revision
            // suppresses publishing a winner for this key.
            if (!hasConflict) {
                var latestRevision = versions.lastEntry();
                accepted.put(key, latestRevision.getValue().get(0));
            }
        }

        return new Result(accepted, conflicts, duplicateCount);
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            new Raw(" pay-42 ", 1, " hcm ", "100.0",
                    "2026-11-29T01:00:00Z"),
            new Raw("pay-42", 1, "HCM", "100.00",
                    "2026-11-29T01:00:00Z"), // canonical duplicate
            new Raw("pay-42", 2, "HCM", "120.00",
                    "2026-11-29T01:00:00Z"), // new revision
            new Raw("pay-99", 1, "HN", "20.00",
                    "2026-11-29T01:05:00Z"),
            new Raw("pay-99", 1, "HN", "25.00",
                    "2026-11-29T01:05:00Z"), // same-revision conflict
            new Raw("pay-07", 1, "HN", "0",
                    "2026-11-29T01:10:00Z") // 0 is a valid value
        );

        Result first = resolve(input);
        if (first.duplicateCount() != 1 ||
            first.conflicts().size() != 1 ||
            first.accepted().size() != 2 ||
            first.accepted().get("pay-42").revision() != 2 ||
            first.accepted().containsKey("pay-99")) {
            throw new AssertionError("Wrong conflict resolution: " + first);
        }

        // Reversing input order does not alter output under the same policy.
        List<Raw> reversed = new ArrayList<>(input);
        Collections.reverse(reversed);
        Result second = resolve(reversed);

        if (!first.equals(second)) {
            throw new AssertionError("Order-dependent result");
        }

        System.out.println("Accepted: " + first.accepted().keySet());
        System.out.println("Conflicts: " + first.conflicts().size());
        System.out.println("Duplicates: " + first.duplicateCount());
    }
}
```

Meaningful outcomes:

- `pay-42`: one canonical duplicate at revision 1 is counted once; valid revision 2 becomes current state with amount `120.00`.
- `pay-99`: two different payloads at **the same revision 1** are recorded in the conflict list; no winner is published.
- `pay-07`: amount `0` is a valid value, not treated as missing or duplicate.
- `resolve(input)` and `resolve(reversed)` are equivalent under `Result.equals`. Conflicts are traversed in key/revision order and payload variants are sorted deterministically.

**Note:** `Map.copyOf` produces an unmodifiable map yet **does not guarantee iteration order**. The example checks by key and equality rather than relying on print order of `keySet()`. If a sink needs ordered output, build/sort a list by key at the output boundary.

### Why Is This Approach Safer Than “Overwriting in a Map”?

An easy-to-write but dangerous pattern:

```java
Map<String, Event> latest = new HashMap<>();
for (Event event : events) {
    latest.put(event.eventId(), event); // last arrival wins
}
```

If `pay-42` appears with amounts `100` and `120`, the loop picks whichever came last in read order. Reordering the batch yields a different result. Using `Map.put` also makes conflicts vanish from reports without any audit trail. In the main example, all revisions/candidates are inspected before making a decision, and iteration order never alters the winner.

`distinct()` on `Event` also cannot replace arbitration rules: records with different amounts are unequal and both remain in the output; using only `eventId` as a key set silently drops a record without knowing whether its content conflicted.

## 7. Designing Outputs: Decisions Must Be Traceable

Do not return merely a “post-dedup list.” Every decision should carry appropriate metadata:

| Field | Example | Purpose |
| --- | --- | --- |
| `identityKey` | `(tenantA, pay-42)` | Defines business scope |
| `revision` / `sourceSequence` | `2` | Distinguishes updates from stale records |
| `decision` | `ACCEPTED`, `DUPLICATE`, `CONFLICT`, `SUPERSEDED`, `INVALID` | Explains why records were kept/dropped |
| `canonicalPayload` or fingerprint | `HCM/120.00/time` | Reconciles payloads without depending on raw strings |
| `sourceId` and source position | topic, partition, offset, file and line | Traces disputed messages |
| `ruleVersion` | `dedup-revision-v1` | Reproduces decisions after logic changes |
| `firstSeenAt` / `lastSeenAt` | Receipt timestamps | Analyzes latency and retries; never used by default to pick winner |
| `resolutionReason` | `same-revision-different-payload` | Supports investigation and quarantine |
| `resolvedBy` / authoritative source | `customer-ledger-v3` | Evidence when a conflict is resolved |

In sensitive systems, you do not need to log entire raw payloads. Store access-controlled versions, fingerprints, and pointers to originals; logging must adhere to retention windows and data-protection policies.

### Do Not Create “Hybrid” Data by Arbitrary Merging

Suppose one message says `status = PAID, amount = 100`, while another at the same revision says `status = CANCELLED, amount = 120`. Taking `status` from the first and `amount` from the second invents a state that **no source ever confirmed**.

Field-level merging is valid only under an explicit contract specifying field ownership, update order, atomicity across coupled fields, and handling of absent values. If fields must change together (e.g., `amount` coupled with `currency` or `invoiceVersion`), keep them as a single unit.

## 8. Batch: Resolving Conflicts When Reading Multiple Files/Sources

In batch processing, all candidates for a key can be collected before determining a winner. Over a finite dataset:

```text
read files / DB
  -> validate schema
  -> canonicalize identity & payload
  -> group by (business key, revision)
  -> classify duplicate / conflict
  -> resolve revisions per policy
  -> accepted + quarantine + metrics
  -> join / group / aggregate
```

**Do not sort the entire batch just to pick “the last record read.”** File order, SQL queries without `ORDER BY`, and multi-worker scheduling can vary. When using `max(revision)`, revisions must reflect true business ordering. When two distinct sources update the same entity, specify which source is authoritative or how cross-source versions compare.

A batch verification strategy:

1. Lock the input set and rule version.
2. Run the resolution policy.
3. Permute inputs, split into chunks, and recombine in different orders.
4. Compare accepted sets, conflict sets, and metrics by **key/semantics**, not map iteration order.
5. Reconcile conflicting keys against raw sources and root causes.

For huge batches, collecting everything into `Map<String, List<Event>>` can exceed memory. Partition by key, use external sort, or use an intermediate database. Still, partitioning must route **all potentially conflicting candidates of the same key** to the same arbiter, or perform a consistent state-merge step.

## 9. Streaming: State, Late Arrivals, and TTL

In streaming, you cannot wait for “all data” because streams can be unbounded. A keyed operator typically holds state:

```text
Key = (tenantId, eventId)
State:
  seen revisions + canonical payload(s)
  highest accepted revision (if conflict-free)
  conflict status + reason
  expiry / last-event metadata
  source offset / checkpoint reference

New event
  -> canonicalize
  -> lookup state by key/revision
  -> duplicate? conflict? new revision?
  -> update state/checkpoint
  -> emit decision or correction to sink
```

This is a conceptual model; retaining full history forever is not mandatory. State compaction must be designed carefully so an older record is never mistaken for “never seen.”

### 9.1. Losing History Causes Missed Conflicts

If state keeps only the highest revision, after receiving rev 2 the system may forget rev 1's payload. When another record with **the same rev 1 yet a different payload** arrives late, the operator may treat it as “stale” and drop it without detecting the historical conflict.

There are two main options: retain per-revision markers for the window of responsibility, or explicitly state in the contract that past-revision conflicts are no longer detected after that deadline and route anomalies to another reconciliation path. **The conflict-detection horizon must be a contract clause**, especially for financial transactions.

### 9.2. TTL and Windows Are Not Equivalent to Global Keys

`TTL` caps retained keys/revisions to reduce state and assist backpressure. If a repeat arrives after TTL, it may be treated as new and pass through again. TTL guarantees deduplication **only within the specified state-retention window**, not for all time.

When deduplicating within 5-minute windows, keys should include the window scope if “unique per key per window” is the exact requirement; however, the same `eventId` landing in two windows due to bad timestamps or late updates can cause double counting. With globally identifying event keys, arbitrarily adding windows to dedup keys usually **weakens** duplicate protection.

Watermarks coordinate window closure by event time, yet **do not eliminate all late events**. If a same-revision conflict is detected after rev 2 was already emitted, the system must emit a correction/retraction decision or flag the published output for review.

### 9.3. Retries, Checkpoints, and Sinks

If an operator marks `seen` and crashes **before the sink commits output**, replayed records may be skipped and output lost. If the sink writes successfully and the operator crashes **before checkpointing state**, retries can make the sink write twice.

Hence, dedup is only one part of end-to-end idempotency. Coordinate state, checkpoints, source offsets, and sinks under the system's delivery semantics. Common techniques:

- Sink uses `upsert` keyed by meaningful version, avoiding additive increments on every retry.
- Transactions or commit protocols binding source progress with output writes when supported by the platform.
- A decision changelog keyed by `(key, revision)` so the sink can apply corrections or drop repeats.
- Aggregations designed to accept valid deltas/retractions when a newer revision replaces an older one.

Never label merely “having `Set<String> seen`” as **exactly-once**. Verify the full lifecycle: source → operator state → sink → retry/recovery.

## 10. Distributed: All Candidates of a Key Need a Shared Arbiter

When multiple partitions or workers process concurrently, a `ConcurrentHashMap` shared **within one JVM** does not provide consistency across nodes. If two nodes accept a key before seeing each other, both can trigger side effects.

Architectural options depending on platform:

- **Partition by business key:** route every record for `(tenantId, eventId)` to the same keyed operator. Define rebalancing and state checkpointing.
- **Persist decisions in an atomic store:** unique constraints, compare-and-set, transactions, or appropriate coordination so multiple consumers cannot both win.
- **Route candidates through a merge stage:** in distributed batch, partition by key, arbitrate revisions, then merge results under the same rules.
- **Deterministic merge rules:** when merging state across nodes, propagate **conflict information too**, not just an arbitrary winner.

A merge can pick `max(revision)` when conflict-free, yet must never discard evidence of two opposing payloads at the same `(key, revision)`. With multi-source concurrency lacking a total revision, vector clocks, causal metadata, or business arbitration may be required; comparing local timestamps alone cannot guarantee causality.

**Backpressure** can raise latency, prolong state retention, and cause old versions to arrive after new ones. Capacity planning must measure per-key state size, retained revisions, conflict rate, processing latency, and sink update costs.

## 11. Impact of Conflicts on Join, Group, and Aggregate

Conflict resolution must precede operations that are hard to reverse. For example, `pay-42` has amount `100` at rev 1 and `120` at rev 2.

| Handling | Revenue Added for `pay-42` | Consequence |
| --- | ---: | --- |
| Sum both rev 1 and rev 2 | 220 | Double-counts a transaction |
| Pick rev 1 only because it arrived first | 100 | Loses valid amendment |
| Pick later-arriving record | 100 or 120 | Result varies with arrival/replay schedule |
| Pick highest revision per contract | 120 | Accurate if revisions monotonically increase without conflicts |
| Differing payloads at same revision | Not yet accepted | Quarantine or arbitrate via authoritative source |

If an event already contributed `100` to a sum and rev 2 changes it to `120`, **do not add another `120`**. Emit a `+20` delta, or use upsert and recompute the aggregate from exact state. If `region` also changes, subtract `100` from the old group and add `120` to the new group; if `eventTime` changes, the result may shift to another window.

Example:

```text
Rev 1: pay-42 -> (HCM, window 01:00, amount 100)
Rev 2: pay-42 -> (HN,  window 01:05, amount 120)

On valid correction:
  (HCM, 01:00) -> -100
  (HN,  01:05) -> +120
```

An `append`-only sink needs explicit correction events understood by downstream consumers; an `upsert` state table can replace rows by key, yet downstream aggregations must still handle changes properly. Reordering stages to aggregate before dedup usually destroys the data needed to prevent double counting.

### Joining With Reference Data

If a conflicting key enters a join, it can multiply rows and assign wrong attributes. Only join records decided as `ACCEPTED` or handled under explicit rules. When outputs require auditing, record `resolutionVersion` and `sourceVersion` to explain why an event joined to a specific reference row.

## 12. Measuring Decision Quality

Besides total record counts, track:

| Metric | Suggested Definition | Purpose |
| --- | --- | --- |
| `duplicate_occurrences` | Canonical repeat count beyond one copy per key/revision/payload | Measure retries and replays |
| `conflicting_key_count` | Business keys containing at least one revision with differing payloads | Measure source reliability |
| `conflicting_revision_count` | Conflicting `(key, revision)` pairs | Locate where conflicts cluster |
| `superseded_revision_count` | Valid revisions lower than the winner | Measure version updates |
| `invalid_row_count` | Records failing parse/schema/key validation | Separate data quality from conflicts |
| `quarantine_age` | Age of unresolved conflicts | Manage reconciliation debt |
| `late_duplicate_after_ttl` | Repeats arriving after retention window, if exact store exists | Evaluate TTL length |
| `aggregate_correction_count` | Times aggregates subtract/add due to version changes | Measure downstream churn |

Always publish the **denominator** of every ratio: raw events, unique keys, or `(key, revision)` pairs; never compare two sources with different denominators. A single record can be a duplicate at one revision while still belonging to a conflicting key, so metrics do not necessarily sum to raw input unless mutually exclusive categories are defined.

At the sink boundary, record decisions with `key`, `revision`, `ruleVersion`, and `sourcePosition` for root-cause tracing. When sensitive data must be masked, keep metadata or traceable pointers instead of logging sensitive payloads openly.

## 13. Testing Conflict Cases Properly

A test checking only “row count decreases after dedup” is insufficient. Include records sharing keys with differing payloads and assert the exact decisions.

| Scenario | Input | Expected Outcome |
| --- | --- | --- |
| Verbatim duplicate | Same key/revision/payload twice | One canonical content kept, duplicate incremented |
| Post-normalization duplicate | `" 100.0 "` and `"100.00"` under defined unit/scale | No false conflict |
| Same-revision conflict | `(e1, rev1, 100)` and `(e1, rev1, 120)` | Quarantined; both variants retained |
| Valid newer revision | `(e1, rev1, 100)` and `(e1, rev2, 120)` | Picks rev 2 |
| Older rev arrives later | Rev 2 arrives before rev 1 | Still picks rev 2 |
| Conflict on older rev | Rev 2 exists; two differing payloads arrive at rev 1 | Alert/quarantine per conservative policy |
| Key collision across tenants | Two tenants, same `eventId` | Not merged if key includes tenant |
| Missing value vs. zero | `amount=null` vs. `amount=0` | Not treated as equivalent |
| Reordered input | Multiple permutations of same record set | Identical accepted/conflicts and metrics |
| Data arriving after TTL | Replay after state expiration | Behaves per TTL contract; never claim infinite dedup |
| Correction moves region/window | New rev changes both amount and time | Subtract from old group, add to new group once |
| Crash between state and sink | Replay after failure | No lost or double-applied effects in chosen delivery model |

### Invariants Verifiable via Property-Based Testing

1. **Batch order invariance:** for the same input multiset and policy, permutations must not change winners or conflicts.
2. **Duplicate idempotency:** adding a copy of an existing canonical candidate must not change accepted/conflicts; only the duplicate count changes.
3. **Revision monotonicity:** when conflict-free and source guarantees revision order, the winner has the key's highest revision.
4. **No silent conflicts:** two distinct canonical payloads at the same key/revision always yield a conflict or an evidenced arbitration decision per policy.
5. **No double counting:** summing final state matches applying exact per-revision deltas/retractions, including across replays.
6. **Deterministic serialization:** if hashing outputs, sort by total key order, normalize numbers/dates, and fix schema/version before serializing.

You can extend `main` in the Java example with this test:

```java
List<DedupConflictDemo.Raw> sameRevisionConflict = List.of(
    new DedupConflictDemo.Raw(
        "e-1", 7, "HCM", "100", "2026-11-29T01:00:00Z"),
    new DedupConflictDemo.Raw(
        "e-1", 7, "HCM", "120", "2026-11-29T01:00:00Z")
);

DedupConflictDemo.Result result =
    DedupConflictDemo.resolve(sameRevisionConflict);

if (!result.accepted().isEmpty() ||
    result.conflicts().size() != 1 ||
    result.duplicateCount() != 0) {
    throw new AssertionError("Conflict was silently resolved");
}
```

## 14. Mistakes to Avoid

| Mistake | What Can Happen | Fix |
| --- | --- | --- |
| Using `Map.put(key, value)` and calling it dedup | Last record in read order silently wins | Compare canonical payload, revision, and policy before writing |
| Using `distinct` on full objects thinking it dedups by `eventId` | Differing payloads remain | Group by business key, classify by revision |
| Using hash as sole uniqueness proof | Risk of wrong merge on hash collision | Store canonical payload or run extra check |
| Using `Instant.now()` / processing time as version | Replays produce different winners | Use authoritative revision/sequence |
| Merging two tenants on a matching string ID | Drops valid events | Define keys with namespace/tenant |
| Replacing `null` with `0` before comparison | Masks real conflicts | Keep missing and invalid states explicit |
| Keeping only current revision while promising full historical conflict checks | Late conflicting records get missed | Retain history per contract scope or publish limits |
| Setting short TTL then promising forever exactly-once | Late replays get counted again | Design source-state-sink and retention to match requirements |
| Picking a record without saving a reason | Impossible to reconcile | Log decision, rule version, source position |
| Adding every message to aggregates before arbitration | Double counting or bad corrections | Dedup/resolve first, or support exact retractions/updates |

## 15. Applied Exercise

A payment platform receives events from a primary source and a backup source. Each record contains `tenantId`, `paymentId`, `revision`, `status`, `amount`, `currency`, `eventTime`, `sourceId`, and `sourceOffset`. Data can be redelivered multiple times; revisions occasionally arrive out of order; both sources can emit differing payloads for the same payment and revision.

Prompt:

1. Specify the **business key** and **version key**, explaining why you cannot dedup solely by `amount` or solely by `paymentId` across multiple tenants.
2. Define payload fields to compare after canonicalization; state which fields must not be normalized arbitrarily because doing so could alter meaning.
3. Design a decision table for duplicates, same-revision conflicts, new-revision corrections, stale records, and schema-invalid payloads.
4. Choose an arbitration policy between primary and backup sources and explain how to handle conflicting records of equal trust.
5. Write Java 17 code generating `Conflict` and `ResolutionDecision` with `ruleVersion` and provenance; ensure reversing input order does not alter outputs.
6. Propose streaming keyed state with TTL, checkpoints, retries, and upsert/retraction sink; state the exact guaranteed duplicate-protection horizon.
7. Given rev 1 in `HCM` amount `100` and rev 2 updating to `HN` amount `120`, describe updates for two windowed aggregates. How do you handle a third record with the same rev 2 yet amount `130`?
8. Build a test suite of at least eight cases, including canonical duplicates, concurrent partitions, late-arriving conflicts, replay after checkpoint, and window-moving edits.

**Completion criteria:** a reviewer can trace why every key was accepted, superseded, or isolated, which record served as the source of truth, whether results reproduce across replays, and whether joins/aggregates avoid double effects.

## Key Takeaways

**Same key does not mean same data, and the later-arriving record is not necessarily the right one.** In `DATA_PROCESSING`, deduplication must distinguish verbatim repeats, canonical equivalents, valid revisions, and payload conflicts; each category needs an explicit decision and audit trail. Java Collections and the Stream API help group and compare records, yet contracts for identity, revisions, authoritative sources, TTL, and sinks determine whether outcomes are accurate.

When moving from batch to streaming or distributed processing, keep arbitration rules reproducible, synchronize state with published outputs, and verify that amending a record **replaces or corrects** its prior contribution in aggregates. That is how you prevent duplicates without dropping valid data or silently hiding conflicting records.
