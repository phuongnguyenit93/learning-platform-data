# Inner Joins, Outer Joins, and Unmatched Record Handling in Dataflow

In **dataflow** programming, multiple data streams often need to be combined to produce a more meaningful result. One stream carries order details while another carries payments; one carries product pricing while another carries risk assessments. A **join** operation pairs records based on keys and correlation conditions. However, two streams do not always contain matching records for every item: data can be missing, late, duplicated, or complete at different times.

This lesson belongs to the **Stream Composition** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on **inner joins**, **outer joins**, and handling **unmatched records**, from finite datasets to continuous streams. These concepts tie into pipeline design, stream composition, scheduling, backpressure, distributed processing, and asynchronous implementations using `CompletableFuture` or Reactive Streams.

## 1. What Is a Join in a Dataflow Graph?

A join is a multi-input transformation. It receives records from different streams, determines which records correspond according to a **join key** and optionally time conditions, and emits combined results.

For example, two sources emit data:

- `PriceEvent(orderId, amount, currency)`: pricing calculation for an order.
- `RiskEvent(orderId, level, checkedAt)`: risk assessment for an order.

We want to build an `OrderDecision` containing both price and risk level.

```mermaid
flowchart LR
    P["Price stream"] -->|"PriceEvent"| J["Join by orderId"]
    R["Risk stream"] -->|"RiskEvent"| J
    J -->|"OrderDecision"| O["Downstream"]
    J -.->|"Unmatched / timeout"| U["Unmatched handling stream"]
```

In the graph, a join is a node with multiple input ports. Each port has its own schema; the node must define keys, correlation conditions, how many records can be paired, waiting duration, and how to handle a missing counterpart.

**A join is not simply pairing two lists by position.** The first record of stream A does not automatically correspond to the first record of stream B. A meaningful correlation relationship is required, typically a business key such as `orderId`, `customerId`, or `deviceId`.

### Example

Price stream:

| orderId | amount |
| --- | ---: |
| A42 | 4500 |
| B51 | 12000 |
| C63 | 7000 |

Risk stream:

| orderId | level |
| --- | --- |
| A42 | LOW |
| C63 | HIGH |
| D77 | MEDIUM |

Record `B51` has no risk assessment; `D77` has no price record. An inner join emits only pairs with matching keys. An outer join can preserve unmatched records from one or both sides.

## 2. Join Keys and Correlation Conditions

### 2.1. Equality Join on Keys

Most common is joining when keys are equal:

\[
P.orderId = R.orderId
\]

In the example, `Price(A42)` can only match `Risk(A42)`. `Price(B51)` cannot match `Risk(D77)` even if both arrive close together.

A good key should be:

- **Stable:** unchanged across pipeline stages.
- **Semantically consistent:** both sides share the same format and conventions.
- **Sufficiently distinct:** prevents mispairing two different entities.
- **Preserved across transformations:** adapters and serializers keep the key intact.
- **Governed by a null/missing policy:** keys without values should not be treated as a shared match key unless explicitly specified.

When joining on multiple fields, use a composite key such as `(customerId, accountId)`. Normalize types, letter casing, whitespace, and time zones before joining if sources are heterogeneous.

### 2.2. Joining on Keys Plus Additional Conditions

Not all records sharing a key belong together. For instance, pairing a transaction with the exchange rate active at transaction time:

\[
transaction.currency = rate.currency
\]

and:

\[
rate.validFrom \le transaction.occurredAt < rate.validTo
\]

This is a keyed join plus a time-interval condition. If multiple rates match simultaneously, define how to select the valid record; otherwise a single transaction could produce unexpected multiple outputs.

### 2.3. Cardinality: One-to-One, One-to-Many, Many-to-Many

Suppose each key has:

- `m` records on the left.
- `n` records on the right.

If the join emits every pair satisfying equality, a single key can emit up to:

\[
m \times n
\]

results.

| Left side | Right side | Equality join pair count |
| ---: | ---: | ---: |
| 1 | 1 | 1 |
| 1 | 3 | 3 |
| 2 | 1 | 2 |
| 2 | 3 | 6 |
| 0 | 3 | 0 inner pairs; 3 right unmatched under full outer |

This is a frequent cause of unexpected output explosion: duplicate keys appearing in both streams. If business rules require one-to-one, validate uniqueness or establish which record is canonical before joining. Do not silently pick the first item from a list without deterministic ordering and precedence rules.

## 3. Inner Join: Emitting Only Matched Pairs

An **inner join** emits results only when matching records exist on both sides. Unmatched records do not appear in inner-join output.

```mermaid
flowchart LR
    P["Price: A42, B51, C63"] --> J["INNER JOIN"]
    R["Risk: A42, C63, D77"] --> J
    J --> O["Output: A42, C63"]
```

Result:

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| C63 | 7000 | HIGH |

`B51` is omitted because there is no `Risk(B51)`; `D77` is also absent because there is no `Price(D77)`.

### 3.1. When Does Inner Join Fit?

- A report needs only transactions that already have data from both systems.
- A computation step makes sense only when both results exist.
- A pipeline processes synchronized data where the contract guarantees both sides exist for every key.
- A reconciliation step seeks the intersection of two datasets.

**Producing zero output** can be valid inner-join behavior, not necessarily an error. However, if business stakeholders need to know which records were dropped, add metrics, an anti-join, or a separate unmatched stream.

### 3.2. Inner Join Does Not Automatically Deduplicate

If `Price(A42)` appears twice and `Risk(A42)` appears three times, a standard equality join can emit six pairs. To emit only one result, explicitly define:

- Pick the latest record by `version` or `updatedAt`.
- Deduplicate by `eventId`.
- Group and aggregate before joining.
- Reject non-unique keys as contract violations.

## 4. Outer Joins: Retaining Unmatched Records

Outer joins extend inner joins by keeping unmatched records from one or both sides. Missing counterpart data is typically represented by an absent marker (such as SQL `NULL`), `Optional.empty()`, or a dedicated result type.

### 4.1. Left Outer Join

A **left outer join** preserves all records from the left side. When one or more right records match, corresponding pairs are emitted; otherwise, a result is emitted with the right side absent.

```mermaid
flowchart LR
    P["Left: Price"] --> J["LEFT OUTER JOIN"]
    R["Right: Risk"] --> J
    J --> O["A42 + LOW; B51 + absent; C63 + HIGH"]
```

Result on our example:

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| B51 | 12000 | Absent |
| C63 | 7000 | HIGH |

`D77` still does not appear because a left outer join does not retain right-only records.

Use a left outer join when the left stream is the primary record set and the right stream provides supplemental information that may not exist yet—for example, keeping all orders and attaching shipping info if available.

### 4.2. Right Outer Join

A **right outer join** preserves all records from the right side. Records without a left partner still appear with the left side absent.

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| C63 | 7000 | HIGH |
| D77 | Absent | MEDIUM |

A right outer join is useful when the right stream is the primary dataset. In many designs, swapping the two inputs and using a left outer join makes intent easier to read.

### 4.3. Full Outer Join

A **full outer join** keeps all records from both sides:

| orderId | amount | risk |
| --- | ---: | --- |
| A42 | 4500 | LOW |
| B51 | 12000 | Absent |
| C63 | 7000 | HIGH |
| D77 | Absent | MEDIUM |

`B51` is unmatched on the right; `D77` is unmatched on the left. Both remain in the output so they can be enriched later, reconciled, alerted on, or compensated.

### 4.4. Summary Diagram

```mermaid
flowchart TB
    subgraph L["Left records"]
        L1["A42"]
        L2["B51"]
        L3["C63"]
    end
    subgraph R["Right records"]
        R1["A42"]
        R2["C63"]
        R3["D77"]
    end
    L1 <-->|"match"| R1
    L3 <-->|"match"| R2
    L2 -.->|"unmatched left"| X["Retained by outer join"]
    R3 -.->|"unmatched right"| X
```

Summary table:

| Join type | Keeps matched pairs | Keeps unmatched left | Keeps unmatched right |
| --- | --- | --- | --- |
| Inner | Yes | No | No |
| Left outer | Yes | Yes | No |
| Right outer | Yes | No | Yes |
| Full outer | Yes | Yes | Yes |

## 5. Unmatched Records

An unmatched record is not automatically an error record. It can be:

- Valid data whose counterpart has not been emitted yet.
- A record missing in the source system.
- A late or out-of-order event.
- Key inconsistency between two sources.
- A record filtered out in an upstream step.
- A duplicate record whose counterpart already matched another version under deduplication rules.
- An entity that legitimately exists in only one system.

Therefore, distinguish **temporarily unmatched** from **finally determined unmatched**. In finite batches where both datasets have been completely read, you can know for certain which keys have no counterpart. In unbounded streams, not seeing a counterpart right now does not prove it will not arrive later.

### 5.1. Three Common Handling Patterns

1. **Keep and emit immediately per policy:** fits when the contract allows the other side to be absent at processing time.
2. **Wait for a period or window:** fits asynchronously arriving data; emit unmatched once expired.
3. **Quarantine or alert:** used when a missing counterpart is anomalous and requires reconciliation.

Never assign a business default like `risk=LOW` merely because `RiskEvent` is absent. "No assessment result" differs from "assessed and found low risk."

### 5.2. Representing Missing Data

Output can be represented as:

```json
{
  "orderId": "B51",
  "price": {
    "amountMinor": 12000,
    "currency": "VND"
  },
  "risk": null,
  "matchStatus": "UNMATCHED_RIGHT"
}
```

`risk: null` is just one representation. Distinguish among:

- No corresponding risk record exists.
- A risk record exists, but an inner field is null.
- A risk record exists with value `"UNKNOWN"`.
- Indeterminate because the join timed out.
- Rejected due to invalid schema.

If these states mean different things to the business, use `matchStatus` or an explicit result type instead of collapsing everything into null.

## 6. Anti-Join and Semi-Join: Finding Missing or Existing Counterparts

Two related operations help handle unmatched items without necessarily combining full payloads:

- **Left anti-join:** emits left records that have no right counterpart.
- **Right anti-join:** emits right records that have no left counterpart.
- **Semi-join:** emits a left record if at least one right counterpart exists, without multiplying left records by the counterpart count.

In our example:

| Transformation | Output orderId |
| --- | --- |
| Left semi-join (Price with Risk) | A42, C63 |
| Left anti-join (Price without Risk) | B51 |
| Right anti-join (Risk without Price) | D77 |

Anti-joins are very useful for reconciliation: finding unpaid orders, customers lacking profiles, or events without corresponding responses. Semi-joins work well when only existence checking is needed without merging columns from both sides.

### 6.1. Distinguishing Anti-Join from Filter

A filter evaluates each record independently using its own fields. An anti-join needs to know **whether a record exists in another stream**; it requires state or a lookup key set. In continuous streams, concluding "no counterpart" requires a termination timestamp or window close.

## 7. How Do Batch Joins and Stream-Stream Joins Differ?

### 7.1. Batch Joins on Finite Data

In batch processing, both datasets are finite and completely readable. After indexing by key, the system can definitively determine which keys are unmatched across the two read sets.

For example:
- Load the entire Price dataset.
- Load the entire Risk dataset.
- Join by `orderId`.
- Emit unmatched records once the absence of a matching key is confirmed.

Batches can sort-merge both datasets or execute a hash join. The choice depends on data size, memory, and key distribution.

### 7.2. Stream-Stream Joins

In streaming, both sources emit events over time. One event may arrive first while its counterpart arrives seconds or minutes later. A continuous join must keep state to remember waiting events.

```mermaid
sequenceDiagram
    participant P as Price stream
    participant J as Join state
    participant R as Risk stream
    participant O as Output
    P->>J: Price(A42, 10:00:02)
    Note over J: Store Price(A42), do not emit unmatched yet
    R->>J: Risk(A42, 10:00:08)
    J->>J: Pair by orderId and time condition
    J-->>O: Joined(A42)
```

Emitting unmatched immediately upon receiving `Price(A42)` before `Risk(A42)` arrives would draw the wrong conclusion simply because risk arrived six seconds later. Hence stream outer joins typically need a **window**, **timeout**, **watermark**, or another completion rule.

## 8. Event Time, Processing Time, Windows, and Watermarks

### 8.1. Two Types of Time

- **Event time:** when the event actually occurred or was stamped in the source payload.
- **Processing time:** when the system receives/processes the event.

The two times can differ due to network lag, buffering, retries, clock skew, or delayed batch uploads.

For instance, a transaction occurs at 10:00:02 but reaches the system at 10:00:40. A join using processing time might fail to pair it with a risk event processed at 10:00:10 even though both belong to the same business window. Using event time requires clock rules, watermarks, and late-event policies.

### 8.2. Windowed Joins

For Price and Risk streams, we may require matching `orderId` and timestamps within a bounded gap:

\[
key(P)=key(R)\quad \land\quad |t_P-t_R|\leq \Delta
\]

For example `\Delta=5 minutes`. A Price event at 10:00 can match Risk events within the defined interval around that instant. This interval must reflect business rules rather than arbitrary guesses.

Common window types:

| Window | How it works | Example |
| --- | --- | --- |
| Tumbling | Fixed, non-overlapping intervals | Every 1 minute |
| Sliding | Fixed intervals that can overlap | 5 minutes, updated every 1 minute |
| Session | Groups events by inactivity gaps | Closes session after 10 minutes without events |

For interval joins, specify exact open/closed bounds—for example `t_R ∈ [t_P - 2m, t_P + 5m]`—instead of vaguely stating "within 5 minutes."

### 8.3. Watermarks Determine When Unmatched Can Be Concluded

A watermark estimates a stream's event-time progress: the runtime treats events prior to that timestamp as mostly arrived, according to system assumptions and lateness policies. A watermark is **not an absolute guarantee** that no older event will ever arrive.

Suppose a Price event has `t_P` and the matching condition permits Risk up to `5 minutes` late. The system may conclude Price is unmatched only once the Risk-side watermark crosses the upper matching bound (plus allowed lateness if the framework defines it). Before the watermark passes that point, a valid matching Risk can still arrive.

For full outer joins, progress on **both sides** is needed to finalize left-unmatched and right-unmatched items. Output watermarks in many engines are governed by the slower side; exact rules depend on the engine.

### 8.4. Late Events and Previously Emitted Results

If an event arrives after the join has already emitted unmatched:

- Drop the late event per policy.
- Send it to a late-event channel for reconciliation.
- Emit an update/retraction if the sink supports mutable/correctable results.
- Retain state longer to wait for late arrivals, trading off higher memory and latency.

If downstream is strictly append-only, emitting unmatched and later emitting a matched pair can double-count data. Explicitly define outputs as **final results**, **versioned updates**, or **compensating/retraction events**.

## 9. Java 17 Example: Full Outer Join on Two Finite Datasets

The following code illustrates an in-memory batch full outer join on `orderId`. Each side may contain multiple records per key; with `m` price records and `n` risk records, it emits all matching pairs (`m × n`). Records present on only one side are retained with `Optional.empty()` for the other side.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public class FullOuterJoinExample {
    record Price(String orderId, long amountMinor, String currency) {}
    record Risk(String orderId, String level) {}

    record JoinedOrder(
        String orderId,
        Optional<Price> price,
        Optional<Risk> risk
    ) {}

    record IndexedRisk(int index, Risk value) {}

    static List<JoinedOrder> fullOuterJoin(
            List<Price> prices, List<Risk> risks) {
        Map<String, List<IndexedRisk>> risksByOrder = new HashMap<>();

        for (int i = 0; i < risks.size(); i++) {
            Risk risk = risks.get(i);
            risksByOrder
                .computeIfAbsent(risk.orderId(), ignored -> new ArrayList<>())
                .add(new IndexedRisk(i, risk));
        }

        Set<Integer> matchedRiskIndexes = new HashSet<>();
        List<JoinedOrder> result = new ArrayList<>();

        for (Price price : prices) {
            List<IndexedRisk> matches =
                risksByOrder.getOrDefault(price.orderId(), List.of());

            if (matches.isEmpty()) {
                result.add(new JoinedOrder(
                    price.orderId(), Optional.of(price), Optional.empty()
                ));
                continue;
            }

            for (IndexedRisk match : matches) {
                matchedRiskIndexes.add(match.index());
                result.add(new JoinedOrder(
                    price.orderId(),
                    Optional.of(price),
                    Optional.of(match.value())
                ));
            }
        }

        // Retain Risks without any corresponding Price.
        for (int i = 0; i < risks.size(); i++) {
            if (!matchedRiskIndexes.contains(i)) {
                Risk risk = risks.get(i);
                result.add(new JoinedOrder(
                    risk.orderId(), Optional.empty(), Optional.of(risk)
                ));
            }
        }

        return result;
    }

    public static void main(String[] args) {
        List<Price> prices = List.of(
            new Price("A42", 4500, "VND"),
            new Price("B51", 12000, "VND"),
            new Price("C63", 7000, "VND")
        );

        List<Risk> risks = List.of(
            new Risk("A42", "LOW"),
            new Risk("C63", "HIGH"),
            new Risk("D77", "MEDIUM")
        );

        fullOuterJoin(prices, risks).forEach(System.out::println);
    }
}
```

Output consists of four logical rows:

```text
JoinedOrder[orderId=A42, price=Optional[Price[orderId=A42, amountMinor=4500, currency=VND]], risk=Optional[Risk[orderId=A42, level=LOW]]]
JoinedOrder[orderId=B51, price=Optional[Price[orderId=B51, amountMinor=12000, currency=VND]], risk=Optional.empty]
JoinedOrder[orderId=C63, price=Optional[Price[orderId=C63, amountMinor=7000, currency=VND]], risk=Optional[Risk[orderId=C63, level=HIGH]]]
JoinedOrder[orderId=D77, price=Optional.empty, risk=Optional[Risk[orderId=D77, level=MEDIUM]]]
```

The lines above show how Java `record` and `Optional` format values in this example.

**Characteristics and limitations:**

- This joins two complete finite sets already in memory; it does not handle late-arriving streaming events.
- Average complexity is near `O(P + R + J)` using hash maps, where `P` and `R` are record counts on each side and `J` is the number of emitted results. With many duplicate keys, `J` can grow up to the product of counts per key.
- The code tracks unmatched risk records by index so two distinct records with identical contents are not accidentally collapsed.
- The example assumes valid non-null `orderId`s. Production code must validate keys, cap sizes, check schemas, handle nulls, and sort output if deterministic order is required.
- `Optional.empty()` represents an absent counterpart; do not confuse it with an existing record containing a nullable field.

## 10. Asynchronous One-to-One Example with CompletableFuture

When each side provides one result for a known key, `CompletableFuture` can model waiting for and combining the two sources. Example of a left outer join: price is always present, while risk may be absent.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class AsyncLeftJoinExample {
    record Price(String orderId, long amountMinor) {}
    record Risk(String orderId, String level) {}
    record Joined(String orderId, Price price, Optional<Risk> risk) {}

    static CompletableFuture<Price> fetchPrice(String orderId) {
        return CompletableFuture.supplyAsync(
            () -> new Price(orderId, 4500)
        );
    }

    static CompletableFuture<Optional<Risk>> fetchRisk(String orderId) {
        return CompletableFuture.supplyAsync(() -> {
            // Illustration: no risk record exists for this order.
            return Optional.empty();
        });
    }

    public static void main(String[] args) {
        String orderId = "B51";

        CompletableFuture<Price> priceFuture = fetchPrice(orderId);
        CompletableFuture<Optional<Risk>> riskFuture =
            fetchRisk(orderId);

        CompletableFuture<Joined> joinedFuture =
            priceFuture.thenCombine(
                riskFuture,
                (price, risk) -> {
                    if (risk.isPresent()
                            && !price.orderId().equals(
                                risk.get().orderId())) {
                        throw new IllegalArgumentException(
                            "Mismatched orderId"
                        );
                    }
                    return new Joined(orderId, price, risk);
                }
            );

        System.out.println(
            joinedFuture.orTimeout(5, TimeUnit.SECONDS).join()
        );
    }
}
```

This example models a one-to-one left outer join: `Price` is the required left side, and `Optional<Risk>` indicates whether the right side exists. `thenCombine` runs only when **both futures complete normally**. If calling the risk service fails, that is an error rather than an unmatched record; treating transient errors as missing data requires a business-approved fallback policy and dedicated observability.

If both sides may lack data, use `CompletableFuture<Optional<Price>>` and `CompletableFuture<Optional<Risk>>` and combine the two Optionals. The case where both are empty can be skipped or emitted as a distinct result depending on the contract. `CompletableFuture` does not manage unbounded stream windows, watermarks, or state retention; it fits finite asynchronous results.

## 11. Stream-Stream Joins with Reactive Streams

Reactive Streams defines how a publisher emits elements based on demand, but Java's `Flow` interfaces **do not provide built-in inner/outer join operators**. A two-source join requires a component with two independent receiving sides, keyed/windowed state, and an output publisher. In practice, libraries like Reactor or RxJava, or stream processing engines, provide join/window operators with specific semantics.

### 11.1. Architecture of a Join Operator

```mermaid
flowchart LR
    P["Publisher<Price>"] --> LP["Left subscriber"]
    R["Publisher<Risk>"] --> RP["Right subscriber"]
    LP --> S["Join state: key + time + matches"]
    RP --> S
    S --> O["Publisher<Joined>"]
    O --> D["Downstream subscriber"]
```

A join component must handle:

1. Receiving `onSubscribe` from both sides and managing demand separately.
2. Validating schemas, keys, and timestamps.
3. Retaining records waiting for partners by key/window.
4. Emitting results per join cardinality when matches occur.
5. Emitting unmatched records for outer joins when watermarks/timeouts allow.
6. Cleaning up expired state and releasing memory.
7. Throttling both upstreams within buffer bounds when downstream demand is low.
8. Handling cancellation, errors, and completion independently for each side.

A `Flow.Processor<T,R>` interface describes only a single upstream subscription; it does not represent two input publishers on its own. To join two streams, build a component with **two internal Subscribers** sharing state and one downstream publisher, or use a library offering join operators. Never assume a plain `Processor` can cover full stream-stream joins.

### 11.2. Interval Join Pseudocode

The following describes logical algorithm steps, **not compilable Java API**:

```text
onPrice(price):
    validate(price)
    candidates = riskState[price.orderId]
                 where abs(risk.eventTime - price.eventTime) <= 5 minutes

    if candidates not empty:
        for each risk in candidates:
            emit Joined(price, risk)
            mark both records matched
    else:
        store price in pendingPriceState[price.orderId]

onRisk(risk):
    validate(risk)
    candidates = priceState[risk.orderId]
                 where abs(price.eventTime - risk.eventTime) <= 5 minutes

    if candidates not empty:
        for each price in candidates:
            emit Joined(price, risk)
            mark both records matched
    else:
        store risk in pendingRiskState[risk.orderId]

onWatermarkAdvance():
    expire records whose matching time interval is closed
    emit unmatched records for LEFT/RIGHT/FULL OUTER policy
    remove expired state
```

To avoid unintentionally pairing a record multiple times, the algorithm must define cardinality: can each record match **every** qualifying record, or match only once? The sketch above illustrates time-constrained many-to-many matching; production implementations must control duplicates, state, and output.

### 11.3. Backpressure in Two-Source Joins

If the Price side emits fast and the Risk side is slow, the join must hold many pending Prices. Accepting elements unboundedly causes continuous state growth. A sound design needs:

- Limits on pending records per key/window.
- Independent demand throttling across the two sources where the protocol supports it.
- Waiting time limits and an unmatched policy.
- Monitoring of hot keys driving large state.
- Handling when one side finishes early while the other continues.
- Preventing a fast upstream from exhausting memory and starving the other side's progress.

In outer joins, backpressure and unmatched emission timing are directly linked: waiting longer for partners increases state; emitting early reduces state but increases the risk of needing result corrections if data arrives late.

## 12. Stream Completion and Unmatched Records

One side completing is a critical scenario. Suppose the Price stream completes while the Risk stream continues.

- Inner join can no longer emit new pairs requiring additional Prices beyond what arrived.
- Left outer join (Price on the left) can finalize pending Prices as lacking Risk once the contract guarantees no more Prices and the Risk lateness policy is satisfied.
- Right outer join must continue waiting for Prices while Risk keeps emitting.
- Full outer join must retain unmatched Risks to match future Prices if applicable, concluding unmatched only when the counterpart side has completed or watermarks/timeouts permit.

**Completion signals** and **watermarks** are not equivalent. Completion indicates the source will emit no further elements on that subscription; a watermark reflects event-time progress and may still permit late events under policy.

If sources never complete, streaming outer joins require windows/TTLs/timeouts or another state-cleanup mechanism. Unmatched records cannot be held in memory indefinitely.

### 12.1. Classifying Unmatched States

| Status | Meaning | Suggested action |
| --- | --- | --- |
| Pending | No partner yet, window still open | Keep waiting |
| Final unmatched | Window closed or other side completed | Emit unmatched per contract |
| Late match | Partner arrives after conclusion | Late channel, update/retraction, or drop per policy |
| Invalid key | Correlation relationship cannot be determined | Error/quarantine |
| Duplicate | Repeated record by event identity | Deduplicate or handle idempotently |
| Timed out | Exceeded partner wait limit | Emit explicit timeout state; do not treat as a match |

A timed-out event is not identical to a "nonexistent" event. If reconciliation is needed, retain the reason code and wait duration.

## 13. Distributed Joins: Partitioning, State, and Recovery

In multi-worker systems, the two streams must be routed so counterparts can find each other. If `Price(A42)` lands on worker 1 while `Risk(A42)` lands on worker 4, a local join cannot pair them.

### 13.1. Repartitioning by Key

A common strategy is partitioning both sides by the same `orderId`:

```mermaid
flowchart LR
    P["Price events"] --> HP["Partition by orderId"]
    R["Risk events"] --> HR["Partition by orderId"]
    HP --> W1["Join worker 1"]
    HR --> W1
    HP --> W2["Join worker 2"]
    HR --> W2
```

Both streams must use **the same partitioner, the same partition count, and the same key-normalization rules** during a compatible operational period. Changing partition counts can move keys to different workers; plan migrations or state-restoring rebalances.

### 13.2. Hot Keys and State Growth

A `customerId` with abnormally high event volume can concentrate load on one partition. One worker then holds excessive state and slows down even when the cluster overall still has capacity.

Mitigations:
- Monitor key distributions and state sizes.
- Choose keys with cardinality aligned to join goals.
- Use sub-keys or salting where business logic permits, then re-aggregate.
- Bound windows, TTLs, and pending records per key.
- Consider specialized handling for hot keys.

Never split a key across multiple partitions if doing so breaks exact matching or per-key ordering requirements.

### 13.3. Checkpointing, Replay, and Exactly-Once

A worker may crash after storing one side but before emitting the result. Upon recovery, the system must restore join state and source offsets/positions consistently.

Verify:
- State checkpointing for both sides.
- Processed offsets/acks and pending events.
- Whether the sink supports transactions or idempotency keys.
- Whether replays duplicate results already emitted before a crash.
- Whether late events may amend already-committed outputs.

A logically correct join does not automatically guarantee exactly-once processing. That guarantee depends on source protocols, checkpoints, state backends, sinks, and the engine's transaction boundaries.

## 14. Testing Joins and Unmatched Records

### 14.1. Minimal Test Matrix

| Case | Input | Inner | Left | Full |
| --- | --- | --- | --- | --- |
| Same key on both sides | L(A), R(A) | A | A | A |
| Left only | L(B) | No output | B + absent | B + absent |
| Right only | R(C) | No output | No output | absent + C |
| Multiple right same key | L(D), R(D1), R(D2) | 2 pairs | 2 pairs | 2 pairs |
| Multiple both sides | L(E1,E2), R(E1,E2,E3) with key E | 6 pairs | 6 pairs | 6 pairs |
| Null/missing key | L(null), R(null) | Per contract | Per contract | Per contract |
| Late within window | L before R | Match if state remains | Match if state remains | Match if state remains |
| Arrives after window closes | L first, R too late | No match | Late/unmatched policy | Late/unmatched policy |

The table assumes equality joins, all matching pairs emitted, and an open window for the in-window late case. For `null`, many systems do not treat null as equal to null; define explicit semantics instead of assuming defaults.

### 14.2. Invariants to Verify

- Inner join emits only when both sides satisfy matching conditions.
- Left outer join retains all left records the exact number of times required by cardinality.
- Right outer join retains all right records.
- Full outer join retains records from both sides, including unmatched ones.
- Unmatched records emit only when waiting/completion rules allow concluding.
- Duplicate records follow uniqueness or many-to-many rules.
- No cross-key mispairing occurs.
- Late events, retries, and replays do not generate invalid or out-of-contract duplicate outputs.
- Buffers/state are bounded and released when windows/TTLs expire.

### 14.3. Operational Observability

Track:
- Record counts received per input.
- Matched pair counts and left/right unmatched counts.
- Pending record counts per key/window.
- Join latency and unmatched waiting time.
- Late event, duplicate, invalid key, and timeout counts.
- State size, queue depth, watermark lag, and backpressure.
- Updated/retracted result counts if late corrections are supported.

Use `eventId`, `orderId`, `windowStart`, and trace IDs for tracing. Avoid using `orderId` as a high-cardinality metric label; place it in structured logs or traces instead.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Joining by element position | Mispairing when streams arrive out of order | Join by key or correlation predicate |
| Assuming inner join keeps all records | Silently drops unmatched records | Pick outer/anti join or add metrics |
| Emitting unmatched immediately on missing partner | Wrong conclusions for delayed streams | Use windows, timeouts, or watermarks |
| Using null for all absence types | Blurs absent, null, invalid, timeout | Use explicit status types or `matchStatus` |
| Assuming keys are always unique | Output multiplies by `m × n` | Enforce uniqueness/dedup or support many-to-many |
| Using `zip` for keyed streams | Pairs by position rather than key | Use keyed join or index by key |
| Retaining state indefinitely | Unbounded memory growth | Configure windows/TTLs/completion and cleanup |
| Treating watermarks as absolute guarantees | Drops or mishandles late events | Add allowed lateness and correction policies |
| Assuming `Flow` includes join operators | Wrong abstraction design | Use an operator library or two subscribers + state |
| Acking immediately on receipt | Crash can drop or duplicate data | Ack aligned with processing/commit boundaries |
| Partitioning two sources differently | Counterparts land on different workers | Repartition both sides by the same key |
| Treating timeouts as nonexistence | Masks slow/broken sources | Distinguish timeouts from final unmatched |

## 16. Practice Exercises

**Exercise 1 — Choosing a Join Type.** A report must show all orders, even those without shipping details yet. The orders stream is primary; the shipments stream may lack records. Which join should be used?

*Hint:* Left outer join with orders on the left. Every order appears; missing shipment fields are represented explicitly.

**Exercise 2 — Finding Unmatched Records.** Stream A has keys `A`, `B`, `C`; stream B has keys `A`, `C`, `D`. What does left anti-join of A with B return? What does right anti-join of B with A return?

*Hint:* Left anti-join returns `B`; right anti-join returns `D`.

**Exercise 3 — Cardinality.** For key `X` with 3 records on the left and 4 records on the right, how many pairs does an equality join emit at most if every pair satisfies the predicate?

*Hint:* `3 × 4 = 12` pairs. If business rules expect one result, define selection or pre-join aggregation rules.

**Exercise 4 — Unmatched in Streams.** `Price(A42)` occurs at 10:00, and `Risk(A42)` may arrive up to 5 minutes late. Why not emit unmatched immediately at 10:00?

*Hint:* Because `Risk(A42)` can still validly arrive afterward. Wait for the window/watermark/timeout to close per event-time rules.

**Exercise 5 — CompletableFuture.** A price is always available, while risk lookup returns `CompletableFuture<Optional<Risk>>`. Why does `thenCombine` with the price future fit a one-to-one left outer join?

*Hint:* Both lookups must complete, with price required and risk allowed to be absent via `Optional.empty()`. Future failures must still be distinguished from absence.

**Exercise 6 — Flow.** Why shouldn't a single plain `Flow.Processor<Price, Joined>` receive both Price and Risk?

*Hint:* `Processor` standardizes one upstream subscription. Joining two sources requires two input subscribers sharing state or a specialized operator.

**Exercise 7 — Late Events.** A full outer join has emitted `Price(A42)` as unmatched; 30 seconds later `Risk(A42)` arrives. State two possible policies.

*Hint:* Route the late event to a reconciliation channel while keeping the unmatched output; or emit an update/retraction if downstream supports it. Either policy must avoid double counting and explicitly bound lateness.

## Conclusion

**Inner joins** emit only matched pairs; **left/right outer joins** retain all records from one side; **full outer joins** retain records from both sides even when no counterpart is found. Anti-joins identify missing records, while semi-joins check existence without multiplying payloads.

In finite data, unmatched records can be determined after reading both datasets completely. In continuous streams, "no counterpart seen yet" is only temporary until windows, watermarks, timeouts, or completion permit a conclusion. When building pipelines with `CompletableFuture` or Reactive Streams, clearly define keys, cardinality, event time, state retention, late events, backpressure, acks, and replayability. Those contracts keep stream joins accurate even when sources arrive out of sync or experience failures.
