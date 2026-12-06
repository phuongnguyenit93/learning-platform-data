# Joining by Time Conditions and Correlation Scope

In a **DATA_PROCESSING** pipeline, identical keys alone are not enough to conclude two records should be joined. A user can initiate multiple login sessions, a product can have multiple price versions, a payment transaction can arrive before its order event is processed, and a device can resend data after minutes offline. Joining solely on `userId`, `productId`, or `orderId` without evaluating **time** and **correlation scope** risks linking unrelated events, multiplying outputs, or picking stale reference values.

Within **Joining and Enrichment**, this lesson focuses on **temporal joins** (joining with time conditions) and **correlation scope** (the boundary of records eligible to match). These form the foundation for designing normalization, filtering, transformation, grouping, joining, and aggregation steps with **Java Collections and the Stream API**, while managing state, time windows, late-arriving data, backpressure, error handling, and result verification across **batch, streaming, and distributed processing**.

## 1. Why Can Same-Key Joins Still Go Wrong?

Consider attributing an ad *click* to a preceding *impression*. Hypothetical rule:

> A click links only to an impression for the **same user and same campaign**; the impression must occur **no later than the click** and **less than 10 minutes before the click**. If multiple impressions qualify, pick the **newest by event time**, breaking ties by ascending `impressionId`.

Data on the same date in timezone `Asia/Ho_Chi_Minh`:

| Type | ID | userId | campaignId | Event time |
|---|---|---|---|---|
| Impression | I1 | U1 | A | 10:00:00 |
| Impression | I2 | U1 | A | 10:06:00 |
| Impression | I3 | U2 | A | 10:01:00 |
| Impression | I4 | U1 | B | 10:02:00 |
| Click | C1 | U1 | A | 10:07:00 |
| Click | C2 | U1 | A | 10:17:00 |
| Click | C3 | U2 | A | 10:09:00 |
| Click | C4 | U1 | B | 10:02:00 |
| Click | C5 | U1 | A | 10:16:00 |

Joining only on `userId` matches C1 to I1, I2, **and I4**, even though I4 belongs to another campaign. Joining only on `campaignId` lets C1 match I3 from another user. Filtering keys properly without a time bound lets C2 match I1/I2 despite exceeding the window.

Correct output under the **illustrative rule**:

| Click | Chosen impression | Explanation |
|---|---|---|
| C1 | **I2** | Both I1 and I2 qualify; I2 is closer to C1 |
| C2 | **None** | C2 is 11 minutes after I2, past the limit |
| C3 | **I3** | Same U2/A, 8 minutes apart |
| C4 | **I4** | Same U1/B; simultaneous events are allowed to match |
| C5 | **None** | C5 is exactly 10 minutes after I2, **excluded** by the half-open interval |

This dataset has **5 clicks**, **3 matched clicks**, and **2 clicks without a qualifying impression**. "Unmatched" does not automatically mean "bad event"; handling for records lacking counterparts must be explicitly defined.

## 2. A Join Contract Has Three Independent Parts

A temporal join can be expressed as three combined conditions:

~~~text
MATCH(left, right)
    = CORRELATES(left, right)
      AND TIME_CONDITION(left, right)
      AND QUALITY_CONDITION(left, right)
~~~

**Correlation scope** determines which records belong to the same business context; the **time condition** selects records within the valid interval; the **quality condition** excludes records with malformed schemas, duplicate IDs, wrong statuses, or unmet constraints.

| Component | Question | Example |
|---|---|---|
| Correlation key | Which records belong to the same entity or request? | `(tenantId,userId,campaignId)` |
| Time direction | Must the right side occur before, after, or around the left? | Impression no later than click |
| Valid range | What time difference is permitted? | Within 10 minutes |
| Interval boundaries | Are start/end timestamps inclusive? | `[start,end)` |
| Clock | Use event time, ingestion time, or processing time? | Each event's `occurredAt` |
| Cardinality | At most how many right records can one left record match? | Each click picks at most one impression |
| Multi-candidate tie-breaking | Which wins if several qualify? | Newest, ties broken by ascending ID |
| Unmatched records | Drop, keep as null, wait, or quarantine? | Keep click as `UNMATCHED` |
| Late arrivals | Update previously published outputs? | Upsert by `clickId` within deadline |
| Retention | How long to hold state waiting for counterparts? | Driven by time condition + watermark/lateness |
| Replay | Can results recompute safely? | Dedup by event ID and idempotent sink |

**Never let a bare join substitute for these decisions.** For example, `Map.get(key)` might return a record without verifying it has the right timestamp, version, or correlation scope.

## 3. Correlation Scope: Full Keys and Business Boundaries

*Correlation scope* is the set of conditions bounding which records **are eligible** to match. It is not merely a single `correlationId` string; scope can span tenant, user, session, campaign, order, event type, business version, and time.

### Overly Broad Keys Cause Mis-Joins

Using only `userId=U1` when attributing clicks to impressions mixes campaign A with campaign B. In multi-tenant systems, if user IDs are unique only within each tenant, omitting `tenantId` can link data across tenants—creating not just wrong metrics, but a data-access boundary breach.

### Overly Narrow Keys Drop Valid Links

If a source generates a fresh `requestId` on every retry, using `requestId` as the join key prevents two deliveries of the same transaction from meeting. Likewise, using `sessionId` when sessions rotate mid-flow breaks valid links.

**Design principles:**

1. Identify the **entity or business process** to correlate: a transaction, session, campaign, shipment, or sensor reading.
2. Pick a key **stable long enough** across that scope; never let a transient connection ID stand in for a business ID.
3. Add **namespace/tenant/source** when IDs are unique only within a sub-scope.
4. When using `correlationId`, verify when it is minted, whether it is unique or reused, and whether it propagates across services.
5. Normalize keys per schema rules. Never silently `trim`/lowercase/strip diacritics if those IDs carry distinct meanings.
6. Route `null`, missing, or wrongly typed keys to validation/quarantine rather than lumping them all under one `null` group.
7. Verify that the source or reference table is authorized for the corresponding tenant/group before joining.

### Distinguishing Event ID, Entity ID, and Correlation ID

| Field | Primary purpose | Usually interchangeable? |
|---|---|---|
| `eventId` | Identify **one event** to prevent replay duplicates | No — many events belong to one entity |
| `orderId` or entity ID | Identify a business **entity** | No — one order can have many events |
| `correlationId` / trace ID | Link steps of one processing flow or request | No — traces can change on retry or span only one request |
| `sessionId` | Bound a single session | No — sessions expire and rotate |
| `tenantId` | Partition identity space and access control | Typically **part** of a key, rarely the sole join key |

In the click/impression example, `(userId,campaignId)` works **only under the assumption all data shares one tenant**. Multi-tenant production systems must put `tenantId` into schemas, validation, correlation keys, and partitioning policies.

## 4. Time Conditions: Direction, Boundaries, and Time Semantics

For impression `i` and click `c`, the rule is:

~~~text
scope(i) = scope(c)
AND i.occurredAt <= c.occurredAt
AND c.occurredAt < i.occurredAt + 10 minutes
~~~

Equivalently, when timestamps and arithmetic lie in valid bounds:

~~~text
0 <= c.occurredAt - i.occurredAt < 10 minutes
~~~

This is a **half-open interval**: an impression at the exact click time can match; an impression exactly **10 minutes** before the click cannot. Test this boundary explicitly and enforce identical semantics across Java, SQL, and streaming engines.

### Common Temporal Join Patterns

| Pattern | Example condition | Use case |
|---|---|---|
| **Range/interval join** | `0 <= paymentTime - orderTime < 30m` | Payments within 30 minutes after order |
| **Symmetric interval** | `abs(tA - tB) <= 5s` | Pairing two readings occurring close together |
| **As-of join** | Pick latest version with `validFrom <= eventTime` | Price enrichment at transaction time |
| **Validity interval join** | `validFrom <= t AND t < validTo` | Selecting reference record for effective interval |
| **Session-scoped join** | Same session within active session window | Correlating user actions per session |
| **Windowed join** | Two sources sharing key and time window | Joining events within a processing window |

**Interval joins and as-of joins are not synonymous.** An interval join can yield **multiple** pairs inside a window; an as-of join typically selects **the single best version** in chronological order. If each left record may have at most one partner, define candidate-selection rules or data constraints rather than a time interval alone.

### Event Time, Ingestion Time, and Processing Time

- **Event time** answers "when did the event actually happen?", fitting business relationships and historical queries.
- **Ingestion time** answers "when did the system receive the event?", fitting load and ingest-lag monitoring.
- **Processing time** answers "when did the worker process it?", affected by queues, retries, and load.

For instance, an impression occurs at 10:00 yet arrives at 10:07; a click occurs at 10:04 and arrives at 10:05. By **event time**, the impression preceded the click. By **ingestion time**, the click arrived before the impression. Picking the wrong clock flips the join outcome even though business facts didn't change.

Use `Instant` (explicit UTC/offset) or equivalent for timestamps. Use `LocalDateTime` only alongside an explicit timezone contract; never subtract timestamps from separate machines assuming synchronized clocks. With IoT data, source clock skew can make an event appear to "arrive before it occurred"; validate clock reliability rather than silently rewriting occurrence times to worker clocks.

## 5. Java 17 Example: Scoping Correctly and Picking the Latest Candidate

The example uses the dataset from Section 1, employing `record`s for structure and `Instant` for comparing absolute instants. Place it in `TemporalCorrelationJoin.java` and run with Java 17.

**Implemented policy:**

- Both events share `userId` and `campaignId`.
- Click falls inside `[impressionTime, impressionTime + 10 minutes)`.
- Among multiple qualifying impressions, pick the **newest**; break timestamp ties by **ascending `impressionId`**.
- Each click gets at most one match. Unmatched clicks still return with `Optional.empty()`.
- Assumes valid IDs and no duplicate events; ingestion must validate and deduplicate beforehand.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public final class TemporalCorrelationJoin {
    static final Duration WINDOW = Duration.ofMinutes(10);

    record Scope(String userId, String campaignId) {
        Scope {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(campaignId, "campaignId");
            if (userId.isBlank() || campaignId.isBlank()) {
                throw new IllegalArgumentException("Empty scope");
            }
        }
    }

    record Impression(
            String impressionId, Scope scope, Instant occurredAt) {
        Impression {
            Objects.requireNonNull(impressionId, "impressionId");
            Objects.requireNonNull(scope, "scope");
            Objects.requireNonNull(occurredAt, "occurredAt");
        }
    }

    record Click(String clickId, Scope scope, Instant occurredAt) {
        Click {
            Objects.requireNonNull(clickId, "clickId");
            Objects.requireNonNull(scope, "scope");
            Objects.requireNonNull(occurredAt, "occurredAt");
        }
    }

    record MatchResult(String clickId, Optional<String> impressionId) {}

    static boolean withinWindow(Impression imp, Click click) {
        // Events must share the same correlation scope.
        if (!imp.scope().equals(click.scope())) {
            return false;
        }

        // Interval [impressionTime, impressionTime + 10 minutes).
        return !click.occurredAt().isBefore(imp.occurredAt())
                && click.occurredAt().isBefore(
                        imp.occurredAt().plus(WINDOW));
    }

    static MatchResult correlate(
            Click click, List<Impression> impressions) {

        Comparator<Impression> preference = Comparator
                .comparing(Impression::occurredAt)
                .reversed()                       // Most recent timestamp
                .thenComparing(Impression::impressionId); // Tie-break by ID

        Optional<String> chosen = impressions.stream()
                .filter(imp -> withinWindow(imp, click))
                .sorted(preference)
                .map(Impression::impressionId)
                .findFirst();

        return new MatchResult(click.clickId(), chosen);
    }

    public static void main(String[] args) {
        Scope u1a = new Scope("U1", "A");
        Scope u1b = new Scope("U1", "B");
        Scope u2a = new Scope("U2", "A");

        // UTC timestamps matching 10:xx in Asia/Ho_Chi_Minh.
        List<Impression> impressions = List.of(
                new Impression("I1", u1a,
                        Instant.parse("2026-11-29T03:00:00Z")),
                new Impression("I2", u1a,
                        Instant.parse("2026-11-29T03:06:00Z")),
                new Impression("I3", u2a,
                        Instant.parse("2026-11-29T03:01:00Z")),
                new Impression("I4", u1b,
                        Instant.parse("2026-11-29T03:02:00Z"))
        );

        List<Click> clicks = List.of(
                new Click("C1", u1a,
                        Instant.parse("2026-11-29T03:07:00Z")),
                new Click("C2", u1a,
                        Instant.parse("2026-11-29T03:17:00Z")),
                new Click("C3", u2a,
                        Instant.parse("2026-11-29T03:09:00Z")),
                new Click("C4", u1b,
                        Instant.parse("2026-11-29T03:02:00Z")),
                new Click("C5", u1a,
                        Instant.parse("2026-11-29T03:16:00Z"))
        );

        List<MatchResult> results = clicks.stream()
                .map(click -> correlate(click, impressions))
                .toList();

        results.forEach(result -> System.out.println(
                result.clickId() + " -> "
                + result.impressionId().orElse("UNMATCHED")));

        long matched = results.stream()
                .filter(r -> r.impressionId().isPresent())
                .count();
        System.out.printf(
                "clicks=%d matched=%d unmatched=%d%n",
                results.size(), matched, results.size() - matched);
    }
}
~~~

Expected output:

~~~text
C1 -> I2
C2 -> UNMATCHED
C3 -> I3
C4 -> I4
C5 -> UNMATCHED
clicks=5 matched=3 unmatched=2
~~~

Key takeaways:

1. An unmatched click is modeled with **`Optional.empty()`**, never silently dropped when business rules require auditing unmatched records.
2. `Instant` establishes unambiguous chronological ordering; the example uses a consistent date and timezone.
3. `withinWindow` makes boundary checks obvious in code. If real timestamps could approach `Instant.MAX`, guard `plus(WINDOW)` against overflow or compare `Duration.between` safely.
4. `sorted` with a secondary comparator yields deterministic candidate selection across partition arrival orders.
5. The demo scans all impressions per click for clarity, costing up to **O(C × I)** checks for C clicks and I impressions. Large datasets require scope/time indexing rather than full scans.
6. If policy dictates **each impression can be consumed by at most one click**, this example does **not** solve that yet—that is a one-to-one matching problem requiring consumed-state tracking and multi-click priority rules.

## 6. Optimizing Joins with Scope and Time-Range Indexes

On large datasets, scanning `List<Impression>` per click burns CPU. One design for batch or state stores builds a two-level index:

~~~text
Map<Scope, NavigableMap<Instant, List<Impression>>>
     |
     +-- Scope(U1,A)
     |     +-- 10:00 -> [I1]
     |     +-- 10:06 -> [I2]
     |
     +-- Scope(U2,A)
     |     +-- 10:01 -> [I3]
     |
     +-- Scope(U1,B)
           +-- 10:02 -> [I4]
~~~

For a click at `t`, inspect only impressions satisfying:

~~~text
t - 10 minutes < impressionTime <= t
AND same scope
~~~

Using a `NavigableMap` sorted by `Instant`, query `subMap(t.minus(window), false, t, true)` and scan from newest to oldest. When multiple impressions share a timestamp, pick the ID per tie-breaking rules; sort each timestamp's list by ID or take the minimum ID explicitly.

### When Is This Index Helpful?

| Design | Advantage | Trade-off |
|---|---|---|
| Scan all impressions | Simple to learn and test | O(C × I) CPU on large data |
| `Map<Scope,List<Impression>>` | Scans only matching scope | Still linear in impressions per scope |
| `Map<Scope,NavigableMap<Instant,...>>` | Efficient time-range lookups | Higher RAM, more complex state updates and eviction |
| DB table indexed on `(scope,time)` | Leverages durable storage/indexes | I/O, transaction, and multi-query costs |
| Streaming keyed state by scope | Retains state only for bounded window | Watermarks, TTL, checkpoints, and partitioning setup |
| Batch sort-merge/range join | Fits pre-sorted/partitioned sources | Sort/shuffle costs, skew, and multi-candidate handling |

As data grows, indexes need **retention/cutoffs** and cleanup. Never retain every impression in RAM forever waiting for future clicks. Yet evicting too early drops valid late-arriving clicks.

## 7. Multiple Valid Pairs: Defining Cardinality and Selection Rules

A plain `JOIN` on key and time range emits **all qualifying pairs**. Click C1 in the example has two qualifying impressions: I1 and I2.

If SQL/Java emits both pairs, C1 produces **two rows**. Downstream `COUNT(clickId)` or revenue sums per row will double-count.

| Desired semantics | Output for C1 | Implication |
|---|---|---|
| **All matches** | (C1,I1), (C1,I2) | One click emits multiple rows; use when business needs all links |
| **Latest preceding match** | (C1,I2) | At most one impression/click; requires tie-breaker |
| **Earliest preceding match** | (C1,I1) | Different output; must be specified upfront |
| **One-to-one matching** | Depends on assignment order and consumed state | Cannot be solved with `GROUP BY clickId` alone |
| **Existence/semi join** | C1 qualifies as having at least one impression | No need to emit specific matched pairs |
| **Anti join** | Only clicks lacking valid impressions | Fits discrepancy checks; needs late-data handling |

Each option answers a different business question. **Never blindly apply `distinct()` to fix cardinality explosions**: it can mask join bugs or drop legitimate links.

### Maintaining Identity and Lineage

Post-join outputs should retain:

- `leftEventId` (e.g., `clickId`), `rightEventId` (e.g., `impressionId`).
- Normalized correlation key, tenant, and schema version as needed.
- `leftOccurredAt`, `rightOccurredAt`, and join/commit timestamp for reconciliation.
- `joinPolicyVersion`, match type, preliminary/final status.
- `correlationReason` or unmatched reason code, if required.

If an event replays post-checkpoint, sinks should use a stable result key such as `(joinPolicyVersion, clickId)` for "one impression per click" semantics. When applying late-data revisions, update that exact key instead of appending another match and inflating counts.

## 8. SQL: Interval Joins and Deterministic Candidate Selection

The examples below use **PostgreSQL-style** syntax for interval arithmetic. Other databases use dialect-specific syntax.

### Retrieve All Pairs Within the Window

~~~sql
SELECT
    c.click_id,
    i.impression_id,
    c.occurred_at AS click_time,
    i.occurred_at AS impression_time
FROM clicks AS c
JOIN impressions AS i
  ON i.user_id = c.user_id
 AND i.campaign_id = c.campaign_id
 AND i.occurred_at <= c.occurred_at
 AND c.occurred_at < i.occurred_at + INTERVAL '10 minutes';
~~~

C1 receives **two** pairs (I1 and I2). That satisfies an *all-match interval join*, yet **does not** fulfill "select the newest impression".

### Pick Latest by Event Time, Tie-Break by ID

In PostgreSQL, use `LEFT JOIN LATERAL`:

~~~sql
SELECT
    c.click_id,
    chosen.impression_id
FROM clicks AS c
LEFT JOIN LATERAL (
    SELECT i.impression_id
    FROM impressions AS i
    WHERE i.user_id = c.user_id
      AND i.campaign_id = c.campaign_id
      AND i.occurred_at <= c.occurred_at
      AND c.occurred_at < i.occurred_at
          + INTERVAL '10 minutes'
    ORDER BY i.occurred_at DESC, i.impression_id ASC
    LIMIT 1
) AS chosen ON TRUE;
~~~

`LEFT JOIN LATERAL` preserves clicks lacking counterparts, with `chosen.impression_id` as SQL `NULL`. Expected output matches the Java example.

For **multi-tenant** data, include `tenant_id` on both sides and in the equality predicate, alongside appropriate access controls. The SQL example is intentionally simplified assuming a single tenant.

**Do not confuse SQL NULL with a nonexistent record.** A `LEFT JOIN` may match a real counterpart row whose selected column happens to be null. When distinction is needed, inspect a non-null counterpart key and explicit join status per schema.

### Indexing and Determinism

An index on `(user_id,campaign_id,occurred_at)` can accelerate finding scope-and-time candidates; actual benefit depends on the query planner, data distribution, cardinality, and DBMS. Multi-predicate conditions must always be verified with `EXPLAIN` and benchmarks.

Every criterion in `ORDER BY` must be deterministic. If `impression_id` is neither unique nor stable, add a secondary event/version key. **Never rely on natural database storage order** to pick "the first row".

## 9. Temporal Lookup / As-Of Join: Enriching with Effective-Time References

Another critical join pattern enriches transactions with **time-versioned prices or attributes**.

Suppose a product price table:

| productId | validFrom | validTo | price |
|---|---|---|---:|
| P1 | 01/11 00:00 | 15/11 00:00 | 100 |
| P1 | 15/11 00:00 | 01/12 00:00 | 120 |

A P1 order occurring on **10/11** must use price **100**, whereas an order on **20/11** uses **120**, regardless of what today's latest price is.

Validity interval condition:

~~~text
order.productId = price.productId
AND price.validFrom <= order.occurredAt
AND order.occurredAt < price.validTo
~~~

A reference table may use `validTo = null` to signify open-ended validity **by contract**, though never assume null means that in every source. Reference SQL:

~~~sql
SELECT o.order_id, o.product_id, p.price
FROM order_lines AS o
LEFT JOIN product_prices AS p
  ON p.product_id = o.product_id
 AND p.valid_from <= o.occurred_at
 AND (
      p.valid_to IS NULL
      OR o.occurred_at < p.valid_to
 );
~~~

This is a **valid-time join**, commonly encountered in well-managed *SCD Type 2* dimension tables.

### Pitfalls of Historical Tables

- **Overlapping effective intervals:** one transaction can match multiple prices; prevent overlaps or enforce auditable precedence rules.
- **Time gaps:** no price is effective at transaction time; return unmatched/quarantine per business rules rather than falling back to today's price.
- **Retroactive edits:** historical prices change after report publication; require versions/snapshots and reconciliation.
- **Timestamp alignment:** `validFrom` and `validTo` must share the same time reference or convert timezones accurately.
- **Two time concepts:** *valid time* is when a price applied in business reality; *system time* is when the system recorded that price. Reproducing "what did the report know on day X?" requires a **bitemporal** model, not valid-time alone.

As-of joins typically seek the **most recent record no later than lookup time**, subject to valid-interval bounds. Failing to check `validTo` or staleness bounds can match an expired reference record. The name "as-of" does not substitute for an explicit validity contract.

## 10. Batch: Full Data Available, Yet Snapshots and Cutoffs Still Required

With finite batches, both inputs can be read completely, indexed by correlation key and time, and joined. Output reliability hinges on snapshot scope:

1. **Define business period:** e.g., events from 00:00 up to 24:00 Vietnam time, even if late arrivals sync after midnight.
2. **Define ingestion cutoff:** accept only records received before what cutoff? Never conflate occurrence date with ingestion date.
3. **Read consistent versions:** if the reference table mutates between queries, a batch can read "half old, half new".
4. **Validate and deduplicate before joining** by event ID/version; two duplicate event copies double joined pairs.
5. **Reconcile output counts:** left records, matched, unmatched, candidates, and conflicts.
6. **Persist output version and completion status:** finalize publication only after sink writes succeed and scope is verified.

Suppose Nov 28's report runs at 00:05 on Nov 29, while offline events from 23:59 sync at 03:00. Without a late-arrival/backfill policy, a valid business match is missed forever. Emit preliminary outputs and reprocess/backfill on a reconciliation schedule if needed.

### Reconciling at the Same Grain

Under the contract **at most one impression per click**:

~~~text
clicks_seen = matched_clicks + unmatched_clicks
5 = 3 + 2
~~~

For an all-match join, **pair** count can exceed click count and must not use the equation above to count joined rows. When errors are filtered or quarantined, include those branches in the accounting equation.

## 11. Streaming: Remembering Both Sides and Handling Out-of-Order Arrivals

In a live stream, a counterpart record may not have arrived when one side is processed. Correct event-time predicates aren't enough; you must manage **two-sided state**, time progress, and wait-termination policies.

Example:

~~~text
Business events:
  10:00 Impression I1 occurs
  10:04 Click C1 occurs

System arrival order:
  10:05 Click C1 arrives first
  10:07 Impression I1 arrives later
~~~

If we retain only impressions **seen prior to the click**, C1 gets flagged unmatched despite I1 having a valid event time. Stream joins must buffer unmatched clicks or revise outputs when impressions arrive late.

### Conceptual Processing Flow

~~~mermaid
flowchart TD
    A[Impression stream] --> V1[Validate keys, timestamps, and dedup]
    B[Click stream] --> V2[Validate keys, timestamps, and dedup]
    V1 --> P[Partition by scope]
    V2 --> P
    P --> S[Two-sided keyed state + event-time index]
    S --> M{Valid candidates exist?}
    M -->|Yes| R[Apply latest-selection and tie-breaker rules]
    M -->|Not yet| W[Wait per watermark and lateness]
    W --> M
    R --> O[Upsert result by clickId]
    W -->|Wait bound elapsed| U[UNMATCHED/side output per contract]
    O --> C[Checkpoint state, offsets, and sink]
    U --> C
~~~

This diagram is a **logical model**, not a default configuration for any framework. Waiting and termination signals must tie to real watermarks; never spin in infinite wait loops.

### Watermarks, Allowed Lateness, and When to Declare Unmatched

**Watermarks** reflect the engine's estimate of event-time progress; they never guarantee zero older events remain in flight. For a click at `t`, qualifying impressions must have event time **≤ t** and **> t - 10 minutes**. Thus, asserting "no qualifying impression remains" depends on the watermark and allowed lateness **of the impression source**, not merely elapsed processing-time seconds.

An illustrative policy:

- Hold unmatched clicks in keyed state by scope.
- When a new impression arrives, check whether it matches waiting clicks or **improves** an already-chosen impression.
- Emit provisional outputs if low latency is required, tagged `provisional=true`, supporting **upsert/retraction**.
- Transition unmatched to **final** only once event-time markers and contracted lateness bounds indicate no newer candidates can arrive.
- Events arriving past the deadline route to side output, reconciliation, or policy handling—never silently updating figures when the sink lacks update support.

A click provisionally paired with I1 may need to switch to I2 if I2 has an event time **closer to the click** yet arrived later. Under a "latest preceding" rule, **having a current match does not mean the match is final**.

### When Can State Be Evicted?

- Impression `i` at `ti` can only match clicks in **`[ti, ti + 10 minutes)`**. Once click watermarks/cutoffs pass that upper bound plus allowed lateness, impression state can be evicted.
- Click `c` at `tc` must wait for impressions with event time **≤ tc** that could still arrive late. Evicting clicks depends on the impression watermark and lateness bounds.
- If a source has idle partitions, combined watermarks can stall; engines may need idle-partition detection, without equating **disconnects** with **safe idleness**.
- **Processing-time** TTLs are simpler on some platforms yet risk evicting state before watermarks advance during heavy backlogs, dropping valid matches.

Never set `TTL=10 minutes` and assume the entire join window is covered; factor in **ingest lag, out-of-order skew, allowed lateness, replays, and recovery time**.

## 12. Time Conditions Across Two Streams Cannot Be Inferred from Processing Order

Typical anti-patterns:

| Wrong approach | Consequence |
|---|---|
| Joining only against records "already seen" in a Map | Misses counterparts arriving out of order |
| Substituting `System.currentTimeMillis()` for `occurredAt` | Backlogs warp business event times |
| Assigning one batch-arrival timestamp to an entire batch | Child events land in wrong time windows |
| Overwriting occurrence time on retry | Replays match different counterparts |
| Evicting state immediately after emitting a match | Cannot replace match if a closer candidate arrives late |
| Using one branch's watermark to close both sides | Prematurely finalizes when the other branch lags |
| Treating one quiet partition as whole-source completion | Drops data when that partition recovers |

In two-source temporal joins, define explicit **completion signals for each side** and distinguish bounded sources, idle sources, and disconnected sources. A period of "no messages" does not prove older event-time records won't follow.

## 13. Distributed Processing: Partitioning, Hot Keys, and Consistency

If impressions and clicks for the same scope land on two workers **not sharing state**, one worker misses its counterpart. Systems therefore partition both streams by the **same correlation key** (e.g., `tenantId,userId,campaignId`) or share coordinated state stores/lookups.

Key considerations:

| Risk | Impact | Mitigation |
|---|---|---|
| Different keys/normalization between sources | Related records land on different partitions | Unify schemas, serializers, and key rules |
| High-traffic scope | Hot key, oversized state, latency spikes | Narrow scope or design secondary partitioning/indexing preserving correctness |
| Joins with many candidates | Pair explosion and network shuffle | Bound time windows; choose all-match vs. one-best |
| Worker rebalance | State resides on former worker | Checkpoint/restore keyed state; fence ownership |
| Crash after sink write, before checkpoint | Replay re-emits matches | Stable result key + idempotent upsert/transaction |
| Crash after checkpoint, before sink write | Dropped matches | Coordinate output commits with source progress |
| Inconsistent clock/collation policies | Workers pick different candidates | Uniform policy/version; compare absolute instants |
| Insufficient retention | State evicted before counterpart arrives | Derive TTL from watermarks, lateness, and SLOs |

Overly broad scopes (e.g., `campaignId` alone on a campaign reaching millions) concentrate massive state onto one key. Adding `userId` both **aligns with business logic** and spreads load. However, adding arbitrary keys solely to reduce skew while breaking correlation semantics is unacceptable; use partitioning/indexing schemes that preserve all valid pairs.

### Never Treat "Exactly Once" as an Inherent Join Property

A join can uniquely determine the right match by event time, yet outputs still duplicate if sources replay or sinks aren't idempotent. Ensure:

1. Per-source deduplication by defined event ID and namespace.
2. Checkpointed keyed/temporal correlation state.
3. Stable result keys, e.g., `clickId + policyVersion` for one-best joins.
4. Idempotent upserts/transactions or framework-supported exactly-once sinks.
5. Tested replays and late updates so numbers aren't added twice.

## 14. Routing Unmatched Records, Errors, and Unknowns

"No match" can mean several distinct things:

| Situation | Interpretation | Possible action |
|---|---|---|
| Scope lacks required fields | Invalid data | Quarantine/repair; never auto-join on nulls |
| Valid scope, no candidate in finalized batch | Truly unmatched in snapshot | Left join with `UNMATCHED` status or side output |
| Stream has received only one side | **PENDING**, incomplete data | Wait within state/watermark budget |
| Counterpart outside time limit | Violates temporal policy | Unmatched with reason `OUTSIDE_WINDOW` if determinable |
| Multiple candidates | Ambiguous if no selection rule exists | Apply policy or quarantine conflict |
| Duplicate counterpart IDs, differing payloads | Source data conflict | Inspect/dedup/quarantine; never pick arbitrarily |
| Reference store timed out | Match unverifiable | Retry/fail; **never** mark unmatched |
| Watermark passed, late event arrives | Out of policy deadline | Side output/backfill or audited correction |

Separate **valid unmatched** from **lookup failures**. A reference API returning HTTP 503 does not mean "customer doesn't exist"; a database query timeout must never become `Optional.empty()` like a clean key miss.

Contracts may define explicit statuses:

~~~text
MATCHED_PROVISIONAL
MATCHED_FINAL
PENDING
UNMATCHED_FINAL
INVALID_KEY
INVALID_TIME
AMBIGUOUS
SOURCE_UNAVAILABLE
LATE_OUT_OF_POLICY
~~~

Not every application needs all of them, yet preserving distinction lets downstream consumers and operators separate quality incidents from business outcomes.

## 15. Time Precision and Boundary Conditions

With timestamps and intervals, boundary tests are mandatory:

- `clickTime == impressionTime`: **matches** in our example.
- `clickTime == impressionTime + 10 minutes`: **does not** match.
- `clickTime` before impression even by 1 nanosecond: **does not** match if clicks must follow impressions.
- `clickTime` `9 minutes 59 seconds 999,999,999 ns` after impression: **matches**.
- Two impressions sharing exact event time: break tie by `impressionId ASC`, never arrival order.
- Source clock skew of a few minutes: data can appear out of bounds; flag/audit clock skew per contract rather than silently altering timestamps.

An often overlooked detail is **timestamp precision**: Java `Instant` carries nanosecond precision, whereas databases or brokers may store milliseconds or microseconds. If `validTo` truncates to seconds while events carry nanoseconds, boundary comparisons can flip due to rounding/truncation. Define timestamp units and conversion rules across every layer.

When windowing by **local calendar day**, never assume every day has 86,400 seconds: DST timezones have shorter and longer days. For the 10-minute interval here, `Duration.ofMinutes(10)` on `Instant` captures exact physical duration; for "end of business day", use calendars and business timezones to compute boundaries.

## 16. Observability, State Budgets, and SLOs

A temporal join must be not only accurate, but also operable within CPU, RAM, state-storage, and latency budgets.

| Metric | Meaning |
|---|---|
| `left_events_received_total`, `right_events_received_total` | Inputs on each side |
| `left_events_valid_total`, `right_events_valid_total` | Records passing validation |
| `join_candidates_examined_total` | Candidates inspected |
| `join_matched_total` | Left records matched under one-best contract |
| `join_unmatched_total` | Left records finalized unmatched |
| `join_pending_total` | Records awaiting counterparts |
| `join_ambiguous_total` | Multi-candidate cases when policy forbids auto-pick |
| `join_corrections_total` | Matches revised by late events/versions |
| `join_time_gap_seconds` | Event-time gap between matched pairs |
| `join_state_entries`, `join_state_bytes` | State entry count and byte footprint |
| `join_state_evictions_total` | Entries evicted by retention |
| `watermark_lag_seconds` | Event-time progress lag |
| `late_events_total` | Events arriving late per policy |
| `join_processing_latency_seconds` | Processing/matching latency |
| `checkpoint_age_seconds`, `sink_commit_failures_total` | Recovery health signals |

Track **candidate count distribution per left record** (p50/p95/p99/max) to catch hot keys and cardinality spikes. Metric labels should hold only low-cardinality dimensions such as pipeline name, source type, status, and policy version; never put raw `clickId`, `userId`, or `orderId` into metric labels.

### Example State Budget

Suppose source A produces 2,000 events/sec and must retain 15 minutes for matching. If every event sits in state for the full duration:

~~~text
2,000 events/s × 15 × 60 s = 1,800,000 state entries
~~~

If each measured entry averages 300 bytes including overhead in the model, those entries alone take roughly **540 MB**, before counting indexes, checkpoints, serializers, buffers, GC, source B state, and engine memory. These figures are **illustrative estimates**, not default recommendations.

Measure under realistic load: retention, timestamp skew, unmatched rates, candidate counts, hot keys, payload sizes, checkpoint size/duration, and broker backlog recovery. If state exceeds budget, narrow the contract via business decisions, improve indexing/storage, apply backpressure, or change architecture—never silently shrink TTL and drop matches while reporting full coverage.

## 17. Business and Technical Test Suite

| Scenario | Test data | Expectation |
|---|---|---|
| Same scope, within window | C1 at 10:07, I2 at 10:06 | Matches I2 |
| Multiple qualifying candidates | C1 sees I1 and I2 | Picks I2 as latest preceding |
| Different user | C1 and I3 | No match |
| Different campaign | C1 and I4 | No match |
| Equal to start boundary | C4 at 10:02, I4 at 10:02 | Matches |
| Equal to expiration boundary | C5 at 10:16, I2 at 10:06 | No match due to open right bound |
| Beyond range | C2 at 10:17, I2 at 10:06 | No match |
| Click precedes impression | Click 10:01, impression 10:02 | No match |
| Timestamp tie between impressions | I7 and I8 both at 10:06 | Picks smaller `impressionId` |
| Missing scope | `campaignId=null` | Quarantine; never group under shared null key |
| Two tenants share user/campaign | Tenant T1 and T2 | Zero cross-tenant joins |
| Source replay | Two messages with same `eventId` | Deduped, zero duplicated matches |
| Conflicting payloads, same event ID | Same ID, differing content | Conflict detected per policy |
| Click arrives before impression | C1 received before I2 | Still matches when state/watermark allows |
| Newer impression arrives late | C1 provisionally matches I1, I2 arrives later | Upserts to I2 or keeps provisional per policy |
| Past allowed lateness | I2 arrives after cutoff | Side output/backfill or published handling |
| Counterpart source timeout | Lookup fails | `SOURCE_UNAVAILABLE`, never marked unmatched |
| Expired reference record | Order time exactly at `validTo` | Does not match old version due to half-open bound |
| Overlapping history table | Two prices effective simultaneously | Detects multi-candidate conflict |
| SQL all-match vs. one-best | One click sees two impressions | All-match emits 2 rows; one-best emits 1 |
| Repartitioning | Key moves to another worker | State recovers; zero lost or duplicate results |
| Crash after sink, before checkpoint | Worker restarts | Idempotent result key, zero double counts |
| Completely empty input | No clicks | Emits no bogus matches; honors source completion mode |
| High load / hot key | One scope floods events | Accurate outputs within state budget |

Test **temporal precision**, **cardinality**, **missing/late-data states**, **post-replay outputs**, and **checkpoint/sink states** independently. Checking output row counts without comparing pair IDs and event times misses subtle bugs.

### Example Audit Invariant

Under a policy where every valid click holds one of three statuses—**MATCHED**, **UNMATCHED**, or **PENDING**—at an observation point:

~~~text
validated_clicks
    = matched_clicks
    + unmatched_clicks
    + pending_clicks
~~~

Any `INVALID/QUARANTINE` branch belongs upstream of validation; never include invalid records in the denominator for valid clicks.

For finalized results after both sources complete and all pending items resolve:

~~~text
final_valid_clicks = final_matched_clicks + final_unmatched_clicks
~~~

This invariant applies only to **one-best** where each click is classified once. For *all-match* or multi-partner joins, track **pair counts** and **distinct click counts** via separate metrics.

## 18. Common Pitfalls and How to Avoid Them

1. **Joining solely on entity ID:** omitting session/tenant/campaign or time leads to false links.
2. **Using arrival time instead of occurrence time:** retries and backlogs shift business links.
3. **Forgetting half-open boundaries:** events right on the 10-minute mark double-count or break policy.
4. **Assuming interval joins are always one-to-one:** a single click can have multiple qualifying impressions.
5. **Picking the first element in an unordered List/Map:** outputs vary across runs, partitions, or replays.
6. **Picking latest without a tie-breaker:** simultaneous events resolve nondeterministically.
7. **Using `Map<Scope,Event>` keeping only the most recent event when history is needed:** drops valid candidates for late-arriving older clicks.
8. **Emitting unmatched immediately upon missing a counterpart:** counterparts can arrive late.
9. **Failing to revise provisional matches when a better candidate arrives:** corrupts attribution or enrichment metrics.
10. **Setting TTL equal to join window without lateness margin:** evicts state during pipeline delays.
11. **Not defining a lookup-failure state:** timeouts get recorded as "no counterpart".
12. **Failing to version reference tables:** historical transactions get joined with today's prices.
13. **Failing to guard against overlapping validity intervals:** transactions unexpectedly match multiple price versions.
14. **Mismatching partition keys across two sources:** workers never see each other's state.
15. **Omitting pre-join dedup or idempotent sinks:** restarts multiply pairs and totals.
16. **Skipping post-join cardinality checks:** downstream grouping/aggregation inflates base metrics.

## 19. Design Checklist for Time- and Scope-Based Joins

- [ ] Defined the exact **correlation scope** (tenant, entity, session, campaign, event type, source as needed).
- [ ] Correlation key has schema, validation, missing/null policy, and uniform normalization.
- [ ] Selected **event time, ingestion time, or processing time** matching business semantics.
- [ ] Time predicate specifies direction, duration, `[start,end)` boundaries, units, and timezone.
- [ ] Distinguished interval joins, as-of joins, validity joins, and windowed joins.
- [ ] Specified cardinality: all matches, one-best, one-to-one, semi/anti join, and tie-breakers.
- [ ] Defined policies for `PENDING`, unmatched, invalid records, lookup timeouts, interrupted sources, and late events.
- [ ] For historical prices/references, defined `validFrom/validTo`, snapshots/versions, overlap/gap rules, and retroactive edits.
- [ ] For batch, defined snapshots, cutoffs, dedup, reconciliation, source completion, and sink commits.
- [ ] For streaming, defined two-sided state, watermarks, allowed lateness, TTL, idle partitions, and corrections/upserts.
- [ ] For distributed systems, aligned scope partitioning across both sides, checkpoint/restore state, and hot-key handling.
- [ ] Estimated cardinality, state bytes, latency, and backpressure under realistic traffic.
- [ ] Tested time boundaries, multiple candidates, out-of-order events, replays, crashes, cross-tenant isolation, and post-commit outputs.

**Takeaway:** Joining properly is never as simple as two records sharing a key. In DATA_PROCESSING, **correlation scope** decides *who may match whom*, **time conditions** decide *when two records relate*, and **selection rules and state** decide *how many pairs emit, how late data is handled, and how outputs publish*. A trustworthy temporal join preserves event time, bounds resources, and supports deterministic verification and recovery from batch to streaming and distributed systems.
