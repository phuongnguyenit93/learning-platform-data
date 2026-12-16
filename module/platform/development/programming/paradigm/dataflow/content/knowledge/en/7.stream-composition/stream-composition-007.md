# Semantics When One Input Completes Early in Stream Composition

## 1. Why Care About One Input Completing Early?

In **Dataflow Programming**, a graph can consume data from multiple sources, process branches independently, and then combine results. For instance, a quoting service may read product prices, inventory levels, and shipping estimates from three different streams. These sources do not necessarily emit the same number of elements or terminate at the same time.

Suppose the price stream emits 2 elements and then completes, while the inventory stream keeps emitting thousands more events. Once one input finishes, the composition operator must decide:

- Should it keep emitting results from the remaining active inputs?
- Can any more elements be paired from the completed input?
- How should already-buffered but unpaired elements be handled?
- Should remaining subscriptions be cancelled or kept waiting?
- If an input finishes without emitting a single element, does the combined result still make sense?

These decisions form the **completion semantics** of a stream composition operator. Without defining them explicitly, a pipeline can terminate too early, hang indefinitely, unintentionally drop data, or leak resources long after no further results can be produced.

In this lesson, we examine common operators—`merge`, `concat`, `zip`, `combineLatest`, `withLatestFrom`, and `forkJoin`—distinguish normal completion from errors and cancellation, and build contracts for finite inputs, optional inputs, and continuous streams in Java.

## 2. Three Terminal Signals in Reactive Streams

The Reactive Streams protocol defines key lifecycle signals on a subscription:

| Signal | Meaning | What happens next |
| --- | --- | --- |
| `onNext(value)` | Publisher emits one data element. | Subscriber may receive more based on demand. |
| `onComplete()` | Publisher finishes normally with no further elements. | This is the final terminal signal from that publisher. |
| `onError(error)` | Publisher terminates due to an error. | Also a final terminal signal; no subsequent `onNext`. |
| `cancel()` | Subscriber asks to stop receiving data on the subscription. | Publisher should stop emitting and release resources per contract. |

**Completion is not an empty element.** `onComplete()` states that the source will emit no more items. It does not emit `null`, `Optional.empty()`, or a default value on its own. If business logic needs to express "data not found," the source must either emit a meaningful marker value or complete empty, and the combinator must understand the distinction.

Distinguish three states:

1. **No data yet:** the source has not emitted yet, but may still emit in the future.
2. **No data (empty):** the source completed without emitting any elements, or the contract emitted an explicit absence value.
3. **Had data and completed:** the source emitted one or more elements and will emit no more.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    P->>S: onComplete()
    Note over P,S: Source ended normally
```

Inside a multi-input operator, **each source has its own lifecycle**. One source calling `onComplete` does not automatically mean the parent graph must complete; that decision belongs to the semantics of the operator combining A and B.

## 3. Completion Semantics of Common Composition Operators

Operator names vary across Reactor, RxJava, RxJS, Akka Streams, and streaming engines. The table below outlines **common semantics**, which do not replace the exact contract of the library you use.

| Operator | How data is combined | When one source completes early | When one source completes empty |
| --- | --- | --- | --- |
| **`merge`** | Emits interleaved elements from sources. | Continues receiving active sources; completes once all complete. | Empty source does not close other sources. |
| **`concat`** | Subscribes to and emits sources sequentially. | Once the current source completes, switches to the next source. | Moves immediately to the next source. |
| **`zip`** | Pairs elements by position; each output needs one item from every source. | Completes when no further pairs/tuples can be formed. | If that source cannot supply a pair item, usually zero results are emitted. |
| **`combineLatest`** | Whenever one source emits, combines with latest values of other sources. | If the completed source emitted a final value, others can keep combining with it; completes when no source can produce updates. | If one source completes before supplying a first value, a complete tuple cannot be formed. |
| **`withLatestFrom`** | Primary source emits; pulls latest values from auxiliary sources. | If an auxiliary source already emitted a value and completed, its last value is usually kept; primary drives output. | If an auxiliary completes empty, there is no value to combine with the primary source. |
| **`forkJoin`** | Waits for all sources to complete and takes each source's final value. | Usually emits one result only after all sources complete. | If any source has no final value, usually cannot emit a combined result. |

### 3.1. `merge`: One Source Finishing Does Not End the Stream

`merge(A, B)` emits items arriving from A or B in the order observed. If A emits `A1`, `A2` and completes, B can continue emitting `B1`, `B2`. The combined stream completes only when both A and B complete (barring errors or cancellation).

```mermaid
sequenceDiagram
    participant A as Source A
    participant B as Source B
    participant M as merge(A, B)
    A->>M: A1
    B->>M: B1
    A->>M: A2
    A->>M: onComplete
    Note over B,M: B still active
    B->>M: B2
    B->>M: onComplete
    Note over M: merge completes
```

**Fits:** combining independent event streams where each item can be processed standalone without pairing against a positional item in another stream.

**Does not fit:** requiring every output to contain one value from every source. `merge` only interleaves events; it does not pair corresponding elements.

### 3.2. `concat`: Completion Triggers Switching to the Next Source

`concat(A, B)` subscribes to A first. Only after A completes does it subscribe to B. If A finishes early, B starts sooner; if A never completes, B may never be subscribed at all.

```mermaid
sequenceDiagram
    participant A as Source A
    participant C as concat(A, B)
    participant B as Source B
    C->>A: subscribe A
    A->>C: A1
    A->>C: A2
    A->>C: onComplete
    Note over C: Switch to source B
    C->>B: subscribe B
    B->>C: B1
    B->>C: onComplete
    Note over C: concat completes
```

This suits ordered pipelines such as "read header first, then body" or "run initialization before starting the main stream." Remember that `concat` **does not run sources concurrently**; if concurrency is desired, pick another operator.

### 3.3. `zip`: Terminates When No More Pairs Can Be Formed

`zip(A, B)` pairs elements by position:

```text
A: A1, A2, complete
B: B1, B2, B3, B4, ...

zip:
   (A1, B1)
   (A2, B2)
   complete
```

Once A completes and no buffered A elements remain to pair, no further tuple can be created. B may still have data, but B elements without counterparts in A will not produce output. Operators typically cancel remaining sources once no more pairs are possible.

An important detail: if A has completed while still having previously buffered A elements, `zip` can continue pairing those queued elements with B until no valid pairs remain. Thus, **"one source completes" and "`zip` completes immediately" are not always the same instant**; queued items must be accounted for.

Practical example: zipping a list of names with a list of scores by position is valid only when both sources have compatible cardinality. If the score source has fewer items, remaining names get no score. If business logic must keep unmatched records, use an outer join or represent missing results explicitly.

### 3.4. `combineLatest`: Retains the Final Value of a Completed Source

`combineLatest(A, B)` normally waits for every source to emit at least one value. Thereafter, each emission from A or B combines the new value with **the latest known value of the other source**.

```text
A: A1, A2, complete
B: B1, B2, B3, complete

combineLatest:
   (A1, B1)
   (A2, B1)
   (A2, B2)
   (A2, B3)
   complete
```

After A completes, `A2` can still be retained as A's latest value; B keeps emitting and produces `(A2, Bn)`. Once B also completes, the combined stream completes.

If A **completes without ever emitting a value**, the operator has no A value to form a complete tuple. In typical implementations, the output completes without emitting any results, potentially as soon as emitting becomes impossible. Check exact behavior—especially cancelling remaining sources and buffer draining—against your library.

`combineLatest` fits UIs combining configuration state, user state, and live updates. Still, ask: **how long does a completed source's final value remain valid?** Retaining the last exchange rate after the rate feed disconnects could produce stale decisions.

### 3.5. `withLatestFrom`: Primary Source Controls Output Emission

`withLatestFrom(main, auxiliary)` differs from `combineLatest` in that **only events from `main` trigger output**. Whenever `main` emits, the operator reads the latest value from `auxiliary` to form a tuple.

For example, every time the user clicks "Submit," grab the latest validation config:

```text
config: C1, C2, complete
click:  click1, click2, click3, complete

withLatestFrom(click, config):
  (click1, C1)
  (click2, C2)
  (click3, C2)
  complete
```

If `auxiliary` emitted `C2` and completed, `C2` typically remains as the latest value for subsequent clicks. If `auxiliary` completes empty, no config exists to pair; some libraries end output early because no result can be formed, while exact primary-source lifecycle details depend on the API.

### 3.6. `forkJoin`: Waits for Final Results of All Finite Sources

`forkJoin` fits finite tasks such as loading a user profile, permissions, and UI settings. It waits for all sources to complete and emits a tuple of each source's final value. If one source emits nothing, no final value exists to form a complete result; many libraries complete empty or cancel remaining sources.

Never use `forkJoin` on unbounded sources without bounding mechanisms like `take(1)` or `timeout`; if any source never completes, the combined result will never emit.

## 4. Comparison Across the Same Two Streams

Given:

```text
Source A: 1, 2, complete
Source B: x, y, z, complete
```

Conceptual outputs:

| Operator | Observable output | Reason |
| --- | --- | --- |
| `merge(A, B)` | `1, x, 2, y, z` in actual arrival order | Emits every item; A finishing still waits for B. |
| `concat(A, B)` | `1, 2, x, y, z` | Runs A completely before subscribing to B. |
| `zip(A, B)` | `(1,x), (2,y)` then complete | No A element left to pair with z. |
| `combineLatest(A, B)` | May include `(1,x), (2,x), (2,y), (2,z)` | Uses A's final value after A completes. |
| `withLatestFrom(B, A)` | `(x,1), (y,2), (z,2)` if A emitted before each B emission | B is primary; A provides latest value. |

These outputs show logical relationships; actual interleaving in `merge` and `combineLatest` depends on emission schedules, demand, schedulers, and subscriber timing. If B emits `x` before A emits its first value, `withLatestFrom(B, A)` typically drops that B event because no auxiliary value exists yet.

## 5. Empty Completion: A Case Requiring Explicit Decisions

A source can complete normally without emitting any items:

```text
PriceStream:   complete (no prices)
StockStream:   stock1, stock2, ...
```

For `zip`, no pairs can be formed. For `combineLatest`, no initial price ever exists to combine. For `merge`, stock items still flow through. For `concat`, the operator moves to the next source. For a business flow where price is mandatory, empty completion may have to be treated as an **application-level data error**, even though at the protocol level it is normal completion.

Distinguish:

| Input state | Example | Interpretation |
| --- | --- | --- |
| Not emitted yet, not completed | Publisher still awaiting I/O | Unknown yet whether data exists. |
| Empty completion | Publisher calls `onComplete` before any `onNext` | No value exists in this run. |
| Emits `Optional.empty()` then completes | A message explicitly states "not found." | A data item represents absence. |
| Emits value then completes | Final price available. | Final value may be retained if operator allows. |
| Errors before emitting | `onError` due to API timeout or rejection. | Failure, not normal absence. |

**Do not use `null` to signal absence** in Reactive Streams; the protocol and many libraries forbid emitting null. Use an explicit data type such as `Optional`, `Either`, or a status-bearing result record.

## 6. Defining Policies When a Branch Completes Early

Before picking an operator, classify each input:

### 6.1. Mandatory Inputs

For instance, generating an invoice requires price and tax information. If either source completes empty, the system cannot calculate a valid invoice.

Appropriate policies:

- Treat absence as a business error and signal an error with cause.
- Stop remaining branches once forming a result is impossible.
- Log the completion reason and correlation ID for traceability.
- Never substitute a default if doing so could distort money or access control.

### 6.2. Optional Inputs

For instance, an order may or may not have a promo code. The promotion source completing empty can be interpreted as "no promotion," if the business contract permits.

Appropriate policies:

- Express absence explicitly via `Optional<Promotion>` or a status record.
- Define default values and when they apply.
- Distinguish "no promotion" from "promotion service failed."
- When retaining a final value, specify a TTL so stale data is not reused.

### 6.3. State-Supplying Inputs

For instance, the primary stream is clicks or order events, while the auxiliary stream is configuration. Once config finishes emitting and completes, the system may continue using the final config if treated as a long-lived valid snapshot. If config has an expiration, emit an expired state or apply a TTL.

### 6.4. Potentially Unbounded Inputs

A metrics stream or device event stream may never complete. If an operator requires all inputs to complete before emitting output, the pipeline will never finish. Use windows, checkpoints, periodic snapshots, or an explicit termination protocol instead of waiting for unbounded sources to complete.

## 7. Errors and Cancellation: Do Not Confuse with Early Completion

`onComplete` is normal termination. `onError` is abnormal termination due to failure. Composition operators can react differently to these two signals.

### 7.1. Fail-Fast vs. Delay-Error

For many operators, default behavior is **fail-fast**: one source erroring fails the output and cancels remaining sources. Some libraries provide **delay-error** variants: continue consuming remaining sources and emit errors only after they complete or once an error-aggregation policy triggers.

| Policy | Behavior | Fits when |
| --- | --- | --- |
| **Fail-fast** | Error on one branch stops composition; cancels other branches if supported. | Result needs all valid inputs; continuing is pointless. |
| **Delay-error** | Collects remaining data/results before reporting errors. | Full batch must be processed or multiple errors aggregated. |
| **Fallback** | Turns error into an explicitly typed fallback value. | Auxiliary source can be substituted under business rules. |
| **Retry** | Resubscribes or reruns failed portion per policy. | Transient errors with safe or idempotent operations. |

Never turn every error into absence by using `onErrorResume`/`exceptionally` to return a default without recording the cause. Downstream may mistakenly assume valid data was supplied.

### 7.2. Cancelling Remaining Sources

Once `zip` knows no more pairs can be produced, it may cancel remaining sources to save resources. However, cancellation is a **request**, not a guarantee that underlying I/O or background work stops instantly. Running HTTP clients, database queries, or callbacks need explicit cancellation support.

If an operator keeps holding an auxiliary source after output finishes, it can leak subscriptions, sockets, timers, or buffers. When designing components, specify:

- Who owns each subscription?
- When downstream output cancels, which upstreams must cancel?
- When one branch completes empty and no result is possible, are remaining branches stopped?
- If remaining branches have side effects, could cancellation leave partial effects mid-flight?

### 7.3. Retries Can Produce Duplicate Data

If source A emits several items and then errors, retrying A from scratch may re-emit earlier items. Paired with B, output can duplicate or mispair. Define checkpoints, offsets, event IDs, and sink idempotency; never treat retry as simply "try again until it works."

## 8. Java 17 Example: Combining Finite Tasks with Optional Input

`CompletableFuture` and `CompletionStage` represent **a single async result or failure**, not a multi-element stream. Still, they illustrate a key principle: one branch can complete early with "no value" while another is still running; composition makes a decision only once required stages finish.

Example: the system fetches a mandatory product price and optional inventory data. If inventory returns no record, the app sends the order for manual review rather than assuming stock is available.

```mermaid
flowchart LR
    P["Fetch price: CompletionStage<Price>"] --> J["thenCombine"]
    I["Fetch inventory: CompletionStage<Optional<Inventory>>"] --> J
    J --> D["OrderDecision"]
```

**Java 17+** code, saved as `EarlyCompletionDemo.java`:

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class EarlyCompletionDemo {
    record Price(long cents) {}
    record Inventory(boolean available) {}
    record Decision(
            long priceCents,
            boolean inventoryKnown,
            boolean available,
            String status) {}

    static CompletionStage<Decision> decide(
            CompletionStage<Price> priceStage,
            CompletionStage<Optional<Inventory>> inventoryStage) {

        return priceStage.thenCombine(inventoryStage, (price, inventory) -> {
            if (inventory.isEmpty()) {
                // Inventory input completed normally but with no value.
                return new Decision(
                        price.cents(), false, false, "REVIEW_REQUIRED");
            }

            boolean available = inventory.get().available();
            return new Decision(
                    price.cents(),
                    true,
                    available,
                    available ? "READY" : "OUT_OF_STOCK");
        });
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletionStage<Price> price =
                    CompletableFuture.supplyAsync(() -> {
                        try {
                            Thread.sleep(150);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(e);
                        }
                        return new Price(1299);
                    }, pool);

            // This stage already completed early; empty is explicit absence.
            CompletionStage<Optional<Inventory>> inventory =
                    CompletableFuture.completedFuture(Optional.empty());

            Decision result = decide(price, inventory)
                    .toCompletableFuture()
                    .get(2, TimeUnit.SECONDS);

            System.out.println(result);
        } finally {
            pool.shutdown();
        }
    }
}
```

Expected output:

```text
Decision[priceCents=1299, inventoryKnown=false, available=false, status=REVIEW_REQUIRED]
```

Here:

1. The inventory stage completes immediately with `Optional.empty()`.
2. The price stage is still running and finishes later.
3. `thenCombine` waits for both stages to finish normally before constructing `Decision`.
4. The application clearly distinguishes "no inventory data" from "out of stock"; absence yields `REVIEW_REQUIRED`.

If either stage completes **exceptionally**, the combined stage also ends with an error. Whether the other stage gets cancelled or continues running is not automatically guaranteed by `thenCombine`; to halt I/O, wire cancellation policies to the appropriate client/executor.

**Limitation:** this composes two finite results rather than simulating multi-stream `onComplete`. `Optional.empty()` is a completed result carrying an explicit absence value; a `Publisher` completing empty does not emit `Optional.empty()` unless the application explicitly emits one.

## 9. Stream Examples: Choosing Operators by Output Semantics

In Reactive Streams libraries like Reactor or RxJava, the operators below express distinct semantics. This is **illustrative pseudocode in common API style**, not a runnable Java program without adding the corresponding library dependency:

```java
// Two finite sources
Flux<String> prices = Flux.just("P1", "P2");
Flux<String> stocks = Flux.just("S1", "S2", "S3");

// All events; one source finishing early does not stop the other.
Flux<String> allEvents = Flux.merge(prices, stocks);

// Pair by position; only two pairs since prices is shorter.
Flux<String> pairs = Flux.zip(prices, stocks)
        .map(tuple -> tuple.getT1() + "-" + tuple.getT2());

// Combine latest values once each source has at least one value.
Flux<String> latest = Flux.combineLatest(
        prices, stocks,
        (p, s) -> p + "-" + s);

// Run the second source after the first source completes.
Flux<String> sequential = Flux.concat(prices, stocks);
```

Do not reuse the same hot publisher or single-subscription publisher across multiple expressions unless the library/source supports multiple subscriptions. In real code, construct fresh cold publishers or use intentional sharing/replay mechanisms. With `Flux.combineLatest`, if a source completes empty, a complete tuple cannot be created; verify completion policies in your library version.

### 9.1. JDK Flow Does Not Provide Built-In Stream Composition Operators

`java.util.concurrent.Flow` defines `Publisher`, `Subscriber`, `Subscription`, and `Processor`. It **does not include built-in** operators like `merge`, `zip`, or `combineLatest` as Reactor/RxJava do. To use those compositions in Java, either:

- Implement operators yourself following the Reactive Streams protocol; or
- Use a library providing those operators and verify semantics for your version.

When implementing manually, ensure proper demand handling, single terminal signaling, no emissions after terminal signals, upstream cancellation, and buffer cleanup.

## 10. Designing Contracts for Early-Completing Inputs

Every multi-stream composition component should document:

| Contract attribute | Questions to answer |
| --- | --- |
| **Input roles** | Which inputs are mandatory, optional, or state-only? |
| **Cardinality** | Can each input emit 0, 1, or many elements? |
| **Completion policy** | When one source completes, continue, stop, switch to next, or retain last value? |
| **Empty policy** | Is empty completion valid, explicit absence, a business error, or fallback? |
| **Error policy** | Fail-fast, delay-error, retry, or fallback? |
| **Timeout** | How long to wait for inputs? On expiry, return partial results or error? |
| **Cancellation** | When downstream stops, which sources must be cancelled? |
| **Buffering** | Where are unpaired elements held, and with what limits? |
| **Staleness** | How long is the last value of a completed source valid? |
| **Observability** | Are there metrics for early completions, empties, timeouts, cancels, and unmatched values? |

### 10.1. Policy Templates by Scenario

| Scenario | Suggested policy |
| --- | --- |
| Price and tax both mandatory | Wait for both; missing either is a business error or invalid result. |
| Optional promo code | Empty completion means no promo; service failure must still be distinguished. |
| Multiple independent log streams | Use `merge`; one source completing does not stop others. |
| Pairing two lists by position | Use `zip` if cardinality matches; otherwise specify remainder handling. |
| Config state + primary events | Use `withLatestFrom`/`combineLatest` depending on which side triggers output; set TTL on final config. |
| Loading multiple finite resources | Use `forkJoin` or a barrier if final results from all sources are needed. |
| Unbounded sources needing periodic reports | Use time/count windows or buffers; do not wait for full source completion. |

## 11. Buffers, Backpressure, and Unpaired Elements

Multi-input composition operators may have to hold items temporarily in memory. For instance, if A rapidly emits `A1...A1000` while B emits nothing, `zip` may buffer A items waiting for B. If B stalls indefinitely, buffers risk growing unboundedly unless the operator and upstream enforce limits.

Mitigations:

- Use **bounded buffers** with explicit full-buffer policies: backpressure, error, drop, or spill to durable storage.
- Cap per-branch concurrency and prefetch.
- Use `zip` only for positional pairing; avoid using it to synchronize two sources with wide rate gaps without accounting for buffers.
- Use timeouts/windows to limit partner wait times.
- Track waiting item counts, rate skew, oldest item age, and dropped counts.
- When a source completes, free remaining unpairable items under an explicit policy.

Reactive Streams uses `request(n)` to propagate demand, yet **backpressure does not replace completion semantics**. Demand answers "how many more elements does the subscriber want?"; completion answers "will the source emit any more elements?" Operators must handle both.

For instance, `zip` may request a bounded batch from each source; if one source completes, the operator must stop requesting endlessly from the remaining source once no further pairs are possible. Conversely, `merge` still relies on downstream demand to throttle active sources.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `zip` for sources without guaranteed matching cardinality | Excess items in the longer source produce no output. | Use keyed join / outer join or represent missing data. |
| Using `merge` expecting paired tuples | Produces disjoint items, losing correspondence. | Use `zip` or keyed join. |
| Using `combineLatest` for data needing version synchronization | New A values can pair with stale B values. | Attach version/sequence IDs and validate before emitting. |
| Waiting for all sources to complete in unbounded pipelines | Output never finishes. | Use windows, snapshots, or periodic triggers. |
| Treating empty as error or fallback without rules | Inconsistent business results. | Declare an empty policy per input. |
| Swallowing all errors into default values | Hides upstream outages behind seemingly valid data. | Log/emit errors and separate fallback from absence. |
| Failing to cancel active branches once output becomes impossible | Leaks subscriptions, timers, I/O, or buffers. | Define cancellation propagation. |
| Retaining final values indefinitely | Stale data drives fresh decisions. | Add TTLs, timestamps, and stale-value policies. |
| Retrying the entire graph without deduplication | Duplicate outputs or side effects. | Use event IDs, idempotency, and checkpoints. |

## 13. Testing Completion Semantics

For every multi-input operator, cover at least these test cases:

1. **Both sources emit and complete:** verify output and ordering.
2. **Source A completes before B after emitting:** check whether B continues and A's last value is used.
3. **Source A completes empty:** verify whether output completes empty, continues, or errors per contract.
4. **Source B completes before A emits:** check behavior of primary/auxiliary-dependent operators.
5. **One source errors before first item:** verify fail-fast or delay-error.
6. **One source errors after several items:** verify emitted output, retries, and duplicate risk.
7. **Downstream cancels:** verify upstreams are cancelled and resources released.
8. **One very fast source, one very slow source:** check buffers, demand, and memory.
9. **One source never completes:** verify timeouts, windows, or snapshots.
10. **Stale final values:** verify stale-value policy for `combineLatest`/`withLatestFrom`.

A good test checks not only the output list, but also **when complete/error signals occur**, cancellation counts, dropped counts, and subscription counts.

## 14. Hands-On Exercise: Composing Quote and Inventory Streams

**Scenario:** an e-commerce service has three sources:

- `PriceStream` emits price updates by `sku` and may complete after loading the price table.
- `StockStream` emits continuous inventory changes and may never complete.
- `OrderStream` emits orders; each order needs current price and latest inventory status.

**Design requirements:**

1. Choose an operator to unify inventory events from multiple warehouses; explain why one warehouse completing does not stop the others.
2. Choose how to combine price updates with inventory; define which side triggers output.
3. If `PriceStream` completes after emitting its final price, how long may the system use that final price? When should prices be marked stale?
4. If `PriceStream` completes empty for a SKU, should that order wait, error, or route to manual review?
5. If `StockStream` never completes, how do you report status and terminate processing for a specific order?
6. Specify timeouts, buffer limits, backpressure, cancellation, and idempotency when a source errors and retries.

**Suggested architecture:**

```mermaid
flowchart TB
    p["PriceStream"] --> pc["Hold latest price by sku"]
    s1["Warehouse A"] --> m["merge"]
    s2["Warehouse B"] --> m
    s3["Warehouse C"] --> m
    m --> sc["Aggregate stock by sku"]
    o["OrderStream"] --> k["keyBy(sku)"]
    pc --> j["Combine latest price + stock"]
    sc --> j
    k --> j
    j --> d["OrderDecision"]
    d --> out["Checkout / Review / Reject"]
```

You can use **`merge`** to unify independent warehouses; one warehouse completing lets the remaining two continue emitting. The price table can be loaded as a finite snapshot retaining the latest price per SKU; apply a TTL or version to detect staleness. Orders act as the primary trigger for decisions while prices and inventory represent latest state; thus a `withLatestFrom`-style design fits if each order needs one snapshot at processing time. If each price/inventory change must also re-evaluate open orders, `combineLatest` or keyed state fits better.

If a SKU has no price, distinguish **absent from a valid snapshot** vs. **price service failed**. If inventory arrives slowly, orders can wait within a bounded timeout before routing to `REVIEW`; never hold unbounded buffers. Once an order completes or downstream cancels, release that order's waiting state.

## 15. Key Takeaways

**There is no single rule across all operators when one input completes early.** `merge` continues with remaining active sources; `concat` moves to the next source; `zip` stops when no more tuples can be formed; `combineLatest` can continue reusing the completed source's last value; `withLatestFrom` pulls the latest auxiliary value when the primary emits; `forkJoin` waits for final results from finite sources.

When designing stream composition, distinguish **no data yet, empty completion, completion after emitting, error, and cancellation**. Then specify mandatory vs. optional inputs, fallback policies, TTLs on final values, timeouts, buffers, backpressure, and cancellation. An explicit completion contract ensures graphs behave properly even when sources differ in rate, cardinality, and lifecycle.
