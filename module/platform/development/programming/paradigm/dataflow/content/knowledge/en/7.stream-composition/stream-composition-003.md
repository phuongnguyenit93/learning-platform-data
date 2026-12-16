# Combining Latest Values and Output Emission Contracts

> **Key idea:** A *latest* composition retains the most recent value received from each source. Once all sources have provided at least one value, each update from any source can produce a new result by combining **that source's new value with the latest retained values of the remaining sources**. Therefore, you must clearly define **when the first result is emitted, which events trigger subsequent emissions, and what state each emitted result represents**.

This lesson belongs to the **Stream Composition** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on `combineLatest` and output emission contracts in dataflow/reactive pipelines, relating them to `zip`, `merge`, `withLatestFrom`, state management, time, ordering, backpressure, and Project Reactor.

## 1. The Problem: Combining Current Selection and Quantity

An order screen has two independent state streams:

- `product`: the currently selected product.
- `quantity`: the quantity the user wants to buy.

Whenever either changes, the screen needs to display the latest combined value:

~~~text
product:  Coffee ─────────────── Tea ───────────────
quantity:          1 ───── 2 ─────────────── 3 ─────
output:            Coffee × 1
                          Coffee × 2
                                      Tea × 2
                                                Tea × 3
~~~

When `product` emits `Coffee` but `quantity` has not emitted anything yet, the system does not have enough data to produce a result. When `quantity` emits `1`, the first result appears. Thereafter, an update from either source can produce a new result based on the latest pair of values.

~~~mermaid
flowchart LR
    P["product stream"] --> LP["Hold latest product"]
    Q["quantity stream"] --> LQ["Hold latest quantity"]
    LP --> C["combineLatest"]
    LQ --> C
    C --> O["product × quantity"]
~~~

This is the **combine-latest-state** pattern, commonly used in UIs, dynamic configuration, telemetry, dashboards, and computations depending on multiple time-varying values.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the latest-value retention rule and first-emission condition of `combineLatest`.
2. Distinguish `combineLatest` from `zip`, `merge`, `withLatestFrom`, and `sample`.
3. Write examples combining multiple sources using Project Reactor.
4. Define the contract regarding triggers, input values, ordering, completion, and errors.
5. Identify cases where a latest result is not a synchronized snapshot or a consistent transaction.
6. Design rate limits, backpressure, and stale-state policies.

## 2. Semantics of combineLatest

Suppose there are two sources A and B. The combinator maintains two state slots:

~~~text
latestA = no value yet
latestB = no value yet
~~~

When receiving an element from A, update `latestA`. When receiving an element from B, update `latestB`. **Only when both slots have values** can the combinator emit a complete result.

General rules:

1. Each source emits new values.
2. The runtime updates the latest value of whichever source emitted.
3. If any source has never emitted yet, do not emit a result.
4. Once all sources have values, invoke the combiner function with the tuple of latest values.
5. On each subsequent emission from any source, update the corresponding slot and emit a new result per the operator's contract.

With `N` sources `S_1, S_2, \ldots, S_N`, the combined state has the form:

\[
L = (l_1, l_2, \ldots, l_N)
\]

where `l_i` is the latest value received from source `S_i`. Once every `l_i` exists, a new signal from any source can trigger a result emission:

\[
R = f(l_1, l_2, \ldots, l_N)
\]

This is a semantic description. Exact state retention, signal serialization, queueing, and demand coordination depend on the implementation.

### 2.1. Timeline Example

Suppose two sources emit in the following sequence:

| Time | Event | latest A | latest B | Result |
| --- | --- | --- | --- | --- |
| `t_1` | A emits `a1` | `a1` | None | Not emitted |
| `t_2` | B emits `b1` | `a1` | `b1` | `(a1, b1)` |
| `t_3` | A emits `a2` | `a2` | `b1` | `(a2, b1)` |
| `t_4` | B emits `b2` | `a2` | `b2` | `(a2, b2)` |
| `t_5` | B emits `b3` | `a2` | `b3` | `(a2, b3)` |

Output is:

~~~text
(a1, b1)
(a2, b1)
(a2, b2)
(a2, b3)
~~~

No result is emitted at `t_1` because B has no value yet. After `t_2`, each update emits a new result, reusing the unchanged value from the other source.

Each result does **not** represent a fresh pair of positionally aligned elements. `(a2, b1)` reuses `b1` emitted earlier; it does not wait for `b2`.

### 2.2. One Source Emits Multiple Times Before the Other Emits Once

~~~text
A: a1 ─── a2 ─── a3 ─────────────
B:                         b1 ──
output:                    (a3,b1)
~~~

When B finally emits `b1`, the latest value of A is `a3`. `a1` and `a2` are never emitted in separate pairs because no B value existed at those times to combine with.

This matters when designing state sources: if an output is expected right from the start, each source needs a **valid initial value** or a representation for the not-ready state.

## 3. Output Emission Contracts Must Be Explicitly Defined

`combineLatest` is more than a function combining parameters; it establishes an observable contract for downstream. Before using it, answer these questions:

| Contract aspect | Question | Common `combineLatest` behavior |
| --- | --- | --- |
| **Initialization** | When is the first result emitted? | After every source has emitted at least one value |
| **Trigger** | Which events produce a new result? | Every new signal from any source after initialization |
| **Values** | What are the inputs to the combiner? | The tuple of latest values across all sources |
| **Duplicates** | Are results re-emitted if values do not change? | Possibly; does not automatically deduplicate by value |
| **Ordering** | How are near-simultaneous updates observed? | In the signal order serialized/processed by the runtime; no global clock |
| **Completion** | What happens when a source completes? | The final value of a completed source may still be retained while other sources remain active |
| **Error** | What happens if one source errors? | Typically the error propagates to the combined stream and terminates it |
| **Cancellation** | What happens when downstream cancels? | Source subscriptions are cancelled per the protocol and implementation |

These are typical `combineLatest` behaviors; read your specific library's documentation, especially for `delayError` variants, empty sources, and multi-source overloads.

### 3.1. First Result and Initial Values

A source that has not emitted yet prevents the combinator from forming a complete tuple. There are three ways to handle this:

- **Wait for real data:** appropriate when no reliable initial state exists yet.
- **Emit an initial value:** appropriate when the application has a business-approved default, such as an initial quantity of 1.
- **Represent an unready state:** use types such as `Optional`, `Maybe`, or a `Loading/Unknown` state rather than pretending real data exists.

In Reactor, `startWith` can prepend an initial value to a source:

~~~java
Flux<Integer> quantityWithInitial = quantity.startWith(1);
~~~

The value `1` here must be a **valid initial value**. If the user has not chosen a quantity and defaulting to 1 violates business logic, do not insert it just to force `combineLatest` to emit early.

`defaultIfEmpty` has different semantics: it emits a default value only if the source completes without emitting any elements; it does not emit immediately while the source is still active.

### 3.2. Source Completion

Under common `combineLatest` semantics:

- If a source has emitted a value and then completes, its last value can still be retained to combine with subsequent updates from other sources.
- When all sources complete, the combined stream completes.
- If a source completes without ever emitting a value, a complete tuple cannot be formed; many implementations complete the combined stream without emitting any results.

Example:

~~~text
A: a1 ─ a2 ─ complete
B:    b1 ─────── b2 ─ complete
output:
     (a1,b1)
         (a2,b1)
                  (a2,b2)
~~~

After A completes, `a2` remains the latest value to combine with `b2`. Because A emits no further updates, no additional result is emitted simply because A completed.

### 3.3. Errors and Cancellation

Normally, an error from one source fails and terminates the combined stream. Some libraries provide error-delaying variants, but you should verify:

- Are remaining sources still consumed?
- Are results emitted before the error preserved?
- Is the error emitted immediately or only after all sources complete?
- Does cancelling remaining sources actually stop external I/O tasks?

If each source is an independent service, errors may need to be turned into **data states** (such as `ServiceState.Error`) so a dashboard keeps displaying the status of other services. Doing so changes the output contract: errors are no longer terminal signals for the entire pipeline.

## 4. Distinguishing combineLatest from Other Composition Operations

The following operators all accept multiple sources, but their emission semantics differ:

| Operator | When does it emit? | How does it combine data? | Appropriate scenario |
| --- | --- | --- | --- |
| **combineLatest** | After all sources have values, on each update from any source | Takes the latest value from each source | Combining current state |
| **zip** | When every source has a corresponding next element | Pairs by position / N-th element | Pairing positionally correlated sequences |
| **merge** | Whenever any source emits | Forwards individual elements without forming tuples | Consolidating same-type events |
| **withLatestFrom** | When the primary source emits | Takes the primary element and the latest values from auxiliary sources | Reacting only to primary events |
| **sample** | When a sampler/tick source emits or at sampling intervals | Reads the latest value at sample time | Periodic snapshots, reducing update frequency |

### 4.1. combineLatest vs. zip

~~~text
A: a1 ───── a2 ───── a3 ─────
B:    b1 ───── b2 ───── b3 ──

zip:
   (a1,b1)   (a2,b2)   (a3,b3)

combineLatest:
   (a1,b1)   (a2,b1)   (a2,b2)   (a3,b2)   (a3,b3)
~~~

`zip` waits for a corresponding element on every source and consumes them in pairs. `combineLatest` retains old values for reuse when another source emits.

If A emits 100 times while B emits once, `combineLatest` may emit many results using that same B value. `zip` produces at most as many pairs as the shorter source's element count.

### 4.2. combineLatest vs. withLatestFrom

Suppose a dashboard has a `refreshClick` stream and a `configuration` stream:

- `combineLatest(refreshClick, configuration)` emits when **either click or configuration** changes, once both have values.
- `withLatestFrom(configuration)` makes `refreshClick` the primary source: only when a **click** occurs does it combine with the latest configuration.

This is the key distinction between "every change must update the output" and "only the primary event triggers output creation."

Not every library has the exact method name or overload `withLatestFrom`; it is a common semantic pattern in reactive libraries. When using Project Reactor, check the available APIs or model it with appropriate operators rather than assuming a method exists in your version.

### 4.3. combineLatest vs. sample

`combineLatest` reacts to every source update after initialization. If one source emits very fast, output can also become very fast.

`sample` typically grabs only the latest value when a clock/tick source fires or at sampling instants. For instance, a dashboard may only need updates 4 times per second even when telemetry arrives thousands of times per second. You can combine `sample` or `throttle` with latest semantics depending on your library.

## 5. Project Reactor Example: Combining Two State Streams

Project Reactor provides `Flux.combineLatest`. The example below uses `Sinks.Many` to emit values in a controlled sequence, making initialization and trigger conditions easy to observe.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

public class CombineLatestDemo {
    public static void main(String[] args) {
        Sinks.Many<String> product =
            Sinks.many().multicast().onBackpressureBuffer();

        Sinks.Many<Integer> quantity =
            Sinks.many().multicast().onBackpressureBuffer();

        Flux<String> view = Flux.combineLatest(
            product.asFlux(),
            quantity.asFlux(),
            (name, count) -> name + " x " + count
        );

        // Subscribe before emitting data.
        view.subscribe(System.out::println);

        product.tryEmitNext("Coffee");
        // Nothing printed yet: quantity has no value.

        quantity.tryEmitNext(1);
        // Coffee x 1

        quantity.tryEmitNext(2);
        // Coffee x 2

        product.tryEmitNext("Tea");
        // Tea x 2

        quantity.tryEmitNext(3);
        // Tea x 3

        product.tryEmitComplete();
        quantity.tryEmitComplete();
    }
}
~~~

Step-by-step walk-through:

1. `product` and `quantity` are two independent emitters.
2. `Flux.combineLatest` subscribes to both sources and holds their latest values.
3. `Coffee` produces no output yet because no quantity is available.
4. Once quantity `1` arrives, the first complete value tuple is emitted.
5. Subsequent updates from either source produce a new combined snapshot.
6. When both sources complete, the combined stream completes.

This example uses buffered multicast sinks for demonstration. In production systems, choose the appropriate sink/adapter type and buffer bounds; do not treat this example's buffer configuration as a default overload policy for production.

### 5.1. Combining Three Sources

Suppose we need to combine:

- Payment service status.
- Number of pending orders.
- Configured alert threshold.

~~~java
Flux.combineLatest(
    paymentState,
    pendingOrders,
    alertThreshold,
    (state, pending, threshold) ->
        new DashboardState(state, pending, pending >= threshold)
);
~~~

This illustrates the API shape; the sources and `DashboardState` are application-defined. Once all three have emitted, every update from any source produces a `DashboardState` using the latest two values from the other sources.

If `pendingOrders` changes continuously, results may emit repeatedly while `paymentState` and `alertThreshold` stay constant. That suits a dashboard reflecting current state, but may be undesirable if downstream only wants an alert when **the threshold is crossed for the first time**. In that case, add previous/current state comparison or a state-transition detection operator.

## 6. Latest Values Do Not Mean a Synchronized Snapshot

This is the most important limitation of latest semantics.

Suppose two services update the same workflow:

~~~text
Account service: balance = 100  ───────── balance = 80
Order service:   pending = 2 ─── pending = 3
~~~

`combineLatest` may emit the following results:

~~~text
(balance=100, pending=2)
(balance=100, pending=3)
(balance=80,  pending=3)
~~~

Each result uses the latest values **observed by the combinator** at the moment the signal was processed. However, those two values may have been produced at different times, or even reflect two business versions that do not belong to the same transaction.

For instance, `balance=80` may already reflect a deduction after an order was placed, while `pending=2` is still stale because the order source has not emitted its new event yet. The combined output is a **transiently valid state relative to signal arrival**, not a transactionally consistent snapshot of the entire system.

### 6.1. When Is Latest Sufficient?

Latest works well when the business question is:

- "What is the most recent reading from each sensor right now?"
- "What view does the current configuration produce combined with current service status?"
- "When the user updates a filter or time range, what preview reflects the latest selections?"

### 6.2. When Must You Use Timestamps, Versions, or Keyed Joins?

If the requirement is "two records belonging to the same transaction," "data at the same point in time," or "all fields from the same version," an additional contract is required:

- **Timestamp:** attach occurrence time and an acceptable skew tolerance.
- **Version/sequence:** combine only compatible or monotonically aligned versions under the same key.
- **Correlation key:** pair events sharing the same `orderId`, `transactionId`, or `requestId`.
- **Window/watermark:** define time boundaries and handle late-arriving data.
- **Snapshot from a consistent source:** if transactional consistency is required, read state from a single source with a shared transaction/version.

`combineLatest` itself does not execute transactions, synchronize clocks, or check whether values belong to the same version.

## 7. Near-Simultaneous Updates and Output Ordering

Two sources can emit almost simultaneously. If both A and B update after initialization, the combinator may process the two signals in either serialized order:

~~~text
Previous state: (a1, b1)

A emits a2:
    (a2, b1)

B emits b2:
    (a2, b2)
~~~

Or if B is processed first:

~~~text
Previous state: (a1, b1)

B emits b2:
    (a1, b2)

A emits a2:
    (a2, b2)
~~~

Both sequences are valid. Never assume two close updates will always coalesce into **a single** `(a2,b2)` emission. Depending on the runtime, intermediate snapshots may be emitted.

If you only want to emit when **both sources have changed within the same cycle**, `combineLatest` is not enough; design a barrier, periodic zip, window/timestamp, or explicit version protocol.

### 7.1. Keep Combiner Functions Pure and Fast

The `combinator` function is invoked frequently—every time any source updates. Therefore:

- Prefer pure computations without direct database writes or email sending.
- Avoid long blocking API calls inside the combiner.
- Do not assume each value pair occurs only once.
- If an output matches the previous one and re-emission is unnecessary, consider `distinctUntilChanged` with an appropriate equality rule.
- If side effects are needed, separate them into a downstream stage with idempotency and error handling.

A source may re-emit the same value; many implementations do not automatically deduplicate. The output contract should specify whether every signal must emit or only emit when **the result value actually changes**.

## 8. Backpressure and Fast Emitters

Suppose:

- Source A updates 100 times/sec.
- Source B updates 2 times/sec.
- Downstream processes only 20 results/sec.

Once both sources have initialized, every update from A or B can trigger composition. Potential output throughput approaches the sum of update signals from both sources (aside from termination, filtering, or other limits), not merely 2 results/sec.

Although `combineLatest` conceptually retains only **one latest value per source** for its combined state, the runtime may still need queues to coordinate signals and demand. Thus, you cannot assume total pipeline memory is strictly O(number of sources).

Control options:

1. **Backpressure:** let downstream request element counts matching its consumption capacity when sources support Reactive Streams.
2. **Sample/throttle/debounce:** emit only on a cadence or after a quiet period if business logic permits.
3. **Distinct:** suppress unchanged results to reduce redundant updates.
4. **Bounded buffer:** cap waiting signals and define full-buffer behavior.
5. **Split streams:** use the high-frequency stream for detailed processing and a separate latest stream for dashboards.
6. **Monitoring:** measure source rates, emission counts, queue depth, latency, and drop/error counts.

In Reactive Streams, `Subscription.request(n)` expresses demand in element counts, not events per second. If an external source is push-only and cannot be slowed down, an adapter must enforce buffering, dropping, sampling, queueing, or overload signaling.

## 9. Hot/Cold Sources and Initial Values

When composing multiple Publishers, understand source lifecycles:

- **Cold publisher:** each subscriber can trigger a fresh source execution. Two independent subscriptions may read different data snapshots.
- **Hot publisher:** emits events over time regardless of when subscribers attach; late subscribers may miss earlier values.
- **Replay/latest source:** can replay the most recent value(s) to new subscribers depending on configuration.

`combineLatest` needs one value from each source to initialize. If a source is hot and a subscriber attaches after the initial emission has already passed, it may have to wait until the next emission. Use a replay/latest or state publisher when new subscribers need the current value immediately.

Do not use unbounded replay solely to solve initialization: replaying full history can blow up memory. When only current state matters, retaining **latest** is usually preferable.

## 10. Keyed Composition and Multiple Entities

A common misconception: `combineLatest(A, B)` typically holds **one latest value for the entire source A and one latest value for the entire source B**. It does not automatically maintain a separate latest pair per `customerId` or `orderId`.

Consider two streams:

~~~text
A: (customer=1, balance=100)
   (customer=2, balance=200)

B: (customer=1, tier=Gold)
   (customer=2, tier=Silver)
~~~

Applying a single global `combineLatest` allows the latest value of A to belong to customer 2 while the latest value of B belongs to customer 1. The result `(customer=2, tier=Gold)` mispairs two different entities.

When latest state is needed **per key**, partition/group by key first, or use a keyed state store/join:

~~~mermaid
flowchart TD
    A["Balance stream"] --> KA["Partition/group by customerId"]
    B["Tier stream"] --> KB["Partition/group by customerId"]
    KA --> J["Latest state join by customerId"]
    KB --> J
    J --> O["Customer view"]
~~~

The contract must then specify:
- Which key defines a group.
- Initial values per key.
- When a key is deleted or expires.
- How many keys can be retained concurrently.
- How late or duplicate events are handled.

This is a stateful keyed-join problem; it cannot be solved by hoping a global `combineLatest` will align keys on its own.

## 11. Output Contract Design Checklist

Before shipping a latest composition to production, document:

| Question | Decision to record |
| --- | --- |
| Which sources participate? | List of sources, data types, and ownership |
| Where do initial values come from? | Wait for real data, `startWith`, replay, or Unknown state |
| What is the trigger? | Any source updating, or only a primary source |
| What does a result represent? | Latest observed values, versioned snapshot, or keyed result |
| Is deduplication needed? | Compare inputs or outputs; which equality rule applies |
| What ordering is guaranteed? | Per subscription, per key, per partition, or none required |
| How do completion/errors behave? | Empty source, early completion, single-source error, retries |
| How is load controlled? | Demand, bounded buffers, sampling, throttling, overload policy |
| How does state expire? | TTL, eviction, replay window, cancellation |
| What is measured? | Source rates, output counts, latency, queue depth, drops/errors |

A clear contract makes it explicit to readers that results are **snapshots of the latest observed values**, not by default simultaneous or transactionally atomic data.

## 12. Practice Scenario: Weather Dashboard

**Problem:** A dashboard consumes three sources:

- `temperature`: latest temperature.
- `humidity`: latest humidity.
- `threshold`: alert threshold updated by operators.

The dashboard emits a state containing all three values plus a flag `alert = temperature > threshold`. Humidity is for display only.

Answer the following:

1. When can the first result be emitted?
2. Should updates from any source produce a new result?
3. If `threshold` has not emitted yet, should the dashboard wait or use a default? What condition determines the choice?
4. If `temperature` emits 20 times/sec while the dashboard only needs 2 updates/sec, what can be applied?
5. If data comes from multiple weather stations, can a single shared `combineLatest` serve all stations?
6. If temperature and humidity must belong to the same measurement record, does `combineLatest` guarantee this?

<details>
<summary>Suggested Solution</summary>

- The first result emits only when `temperature`, `humidity`, and `threshold` all have values, unless a source is initialized with a valid starting state.
- Every update from any of the three sources produces a new snapshot under `combineLatest` semantics.
- Use a default for `threshold` only if business rules establish that value as valid. If unknown, represent `Unknown` or wait.
- You can sample/throttle/debounce the output stream if the dashboard does not need every update; pick the policy matching latency requirements.
- Multiple stations require separate latest state per `stationId`, not one global latest tuple.
- If both values must belong to the same measurement, combine them into one event/record or join by `measurementId`/timestamp with explicit rules. A global `combineLatest` does not guarantee that consistency.

</details>

### Self-Check Questions

1. **Why doesn't `combineLatest` emit as soon as source A has a value?** Because at least one other source still has no value to form a complete tuple.
2. **After initialization, what triggers a new result?** An update from any source.
3. **Does `combineLatest` consume each element once in pairs?** No; it can reuse the latest value of other sources.
4. **How does `zip` differ from `combineLatest`?** `zip` pairs corresponding elements by position; `combineLatest` combines latest state.
5. **Is a latest result a transactional snapshot?** No; values may have been produced at different times or versions.
6. **How do you combine latest values per customer?** Group/partition by key and manage per-group state.
7. **Should you emit every result when a dashboard updates too rapidly?** Only if required; otherwise sampling/throttling or `distinct` can reduce load.

## 13. Key Terms

| Term | Meaning |
| --- | --- |
| **Latest value** | Most recent value observed from a source |
| **combineLatest** | Combines latest values across all sources once every source has emitted |
| **Trigger source** | A source whose update triggers result emission |
| **Initialization barrier** | Condition that every source has supplied an initial value |
| **withLatestFrom** | Primary source emits and pulls latest values from auxiliary sources |
| **zip** | Positional pairing across sources |
| **Snapshot consistency** | Degree of temporal/version alignment among combined values |
| **Hot publisher** | Source emitting independently of when subscribers attach |
| **Replay/latest** | Mechanism supplying history or the latest value to new subscribers |
| **Backpressure** | Coordinating demand to control element emission rate |
| **Keyed state** | Latest state maintained separately per business key |

## 14. Conclusion

`combineLatest` fits when downstream needs to reflect **the combined latest state from multiple sources**. It waits for every source to supply an initial value, and thereafter each update from any source can produce a new result reusing the latest values of the remaining sources.

The critical element is the **output emission contract**: specify first values, triggers, completion/error behavior, ordering, deduplication, and snapshot consistency semantics. When data must share a version or key, add explicit correlation; when sources emit fast, apply demand, bounded buffers, and load-shedding policies. Understanding these rules helps build dataflow/reactive pipelines that reflect the exact state the business expects.
