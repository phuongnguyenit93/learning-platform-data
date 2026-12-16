# Filtering Data with `filter`

In **dataflow programming**, data flows through graph nodes according to dependency relationships. Not every element from a source needs to travel through the entire pipeline: unpaid orders, invalid events, or records outside the analysis scope must be excluded from the main processing branch. **`filter`** is a transformation that uses a **predicate** to decide which elements continue downstream.

This is a fundamental operator in pipeline design, and it directly relates to stream semantics, event ordering, graph optimization, scheduling, backpressure, and distributed processing. This lesson presents both how to use `filter` on finite data with Java Streams and how to apply the same rule in event streams via `Flow`/Reactive Streams. `CompletableFuture` is used to illustrate placing a filter as an asynchronous dependent node.

## 1. Purpose of Filtering

Given an input element `x` and a predicate function `P(x)`, the `filter(P)` operator follows this rule:

```text
P(x) = true   -> forward x to downstream node
P(x) = false  -> do not forward x to downstream of the filter branch
```

**One input element produces 0 or 1 output element**. If kept, the element is normally forwarded intact; `filter` does not transform its structure or contents on its own.

```mermaid
flowchart LR
    S["Transaction Source"] --> V["Parse / Validate"]
    V --> F{"filter: eligible?"}
    F -->|"true"| E["Enrich"]
    E --> K["Save Result"]
    F -->|"false"| D["Not forwarded to main branch"]
```

The diagram above illustrates the logical outcome. In many APIs, dropped elements are **not automatically sent** to a separate "false branch": `D` is merely a notation for the discard behavior. If you want to retain them for auditing or debugging, you must explicitly design a **classification / rejected-events branch**.

If the input set has `N` elements and `M` elements satisfy the predicate, the fundamental property is:

\[
0 \le M \le N,\qquad
\text{selectivity} = \frac{M}{N}\quad(N>0).
\]

`Selectivity` is the fraction of records retained; it depends on actual data. For unbounded streaming pipelines, this ratio is typically measured over a time interval or observation window rather than the total number of elements of the entire stream.

## 2. Example: Selecting Paid Transactions Meeting a Threshold

Suppose a pipeline receives transaction data:

| ID | Status | Amount (VND) | Keep? |
| --- | --- | ---: | --- |
| `T01` | `PAID` | 120,000 | Yes |
| `T02` | `PAID` | 50,000 | No: below threshold |
| `T03` | `FAILED` | 250,000 | No: payment not successful |
| `T04` | `PAID` | 100,000 | Yes: equals threshold |
| `T05` | `PAID` | 300,000 | Yes |
| `T06` | `PAID` | Missing | No: missing required value |

Business requirement: **keep only transactions with `status == PAID` and `amount >= 100000`**. The two conditions are combined with **AND**:

```text
eligible(transaction) =
    transaction != null
    AND transaction.status == "PAID"
    AND transaction.amount != null
    AND transaction.amount >= 100000
```

The result is `T01`, `T04`, `T05`, in input order if an ordered source and an order-preserving operator are used. With 6 records, 3 elements are retained, giving selectivity = **50%**.

The `>=` rule differs from `>`: transaction `T04` has an amount **equal** to the threshold so it must continue. Defining this boundary is part of the business requirements, not an automatic runtime decision.

**Note on missing data:** the example chooses to skip `amount == null`, but a real system may require routing records with missing amounts to an error stream for investigation. Never assume all missing data may be silently discarded.

## 3. How Does `filter` Differ from Other Transformations?

| Operator | Effect on One Input Element | Example |
| --- | --- | --- |
| `filter(P)` | Keeps element unchanged or drops it; **0 or 1** output | Keep only paid orders |
| `map(f)` | Normally produces exactly **1** transformed element | Convert VND amount to reporting structure |
| `flatMap(f)` | Can produce **0, 1, or many** elements | Split an order into multiple line items |
| `distinct` | Emits only elements not yet duplicated by criteria | Deduplicate IDs; usually requires state |
| `limit(n)` / `take(n)` | Caps output count and may affect upstream lifecycle | Take only the first few elements |
| `partition` / `route` | Routes element to an appropriate branch or partition | Valid / invalid transactions |

`filter` is a **selection transformation**. With a pure predicate (no state, no side effects), each element can be checked independently; this is very convenient for parallel and distributed processing.

`filter` is **not** a `map` returning `null`. If you write `map(x -> condition ? x : null)`, downstream may still receive and have to handle `null`, or fail due to lack of `null` support. Using `filter` directly expresses the relationship **forward only records satisfying the condition**.

## 4. Implementing `filter` with Java Stream

The following complete example runs on **JDK 17 or later**. A `record` represents a transaction; `Predicate<Transaction>` represents the rule applied to each element. Amounts use `BigDecimal` instead of `double` to avoid binary floating-point rounding errors in financial examples.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.function.Predicate;

public class FilterDataflowDemo {
    record Transaction(String id, String status, BigDecimal amount) {}

    private static final BigDecimal MIN_AMOUNT =
            new BigDecimal("100000");

    private static final Predicate<Transaction> ELIGIBLE =
            tx -> tx != null
                    && "PAID".equals(tx.status())
                    && tx.amount() != null
                    && tx.amount().compareTo(MIN_AMOUNT) >= 0;

    public static void main(String[] args) {
        List<Transaction> input = List.of(
                new Transaction("T01", "PAID",
                        new BigDecimal("120000")),
                new Transaction("T02", "PAID",
                        new BigDecimal("50000")),
                new Transaction("T03", "FAILED",
                        new BigDecimal("250000")),
                new Transaction("T04", "PAID",
                        new BigDecimal("100000")),
                new Transaction("T05", "PAID",
                        new BigDecimal("300000")),
                new Transaction("T06", "PAID", null)
        );

        List<Transaction> passed = input.stream()
                .filter(ELIGIBLE)
                .toList();

        passed.forEach(tx -> System.out.println(
                tx.id() + "=" + tx.amount().toPlainString()));

        System.out.printf("input=%d, passed=%d, dropped=%d%n",
                input.size(), passed.size(),
                input.size() - passed.size());
    }
}
```

Save to `FilterDataflowDemo.java`, then compile and run:

```text
javac FilterDataflowDemo.java
java FilterDataflowDemo
```

Expected output:

```text
T01=120000
T04=100000
T05=300000
input=6, passed=3, dropped=3
```

### Explaining Each Decision in the Code

- `input.stream()` creates a **finite** processing stream from the list. In this example, traversal order is the element order of the `List`.
- `.filter(ELIGIBLE)` declares the intermediate operator. Java Stream uses **lazy evaluation**: elements are not tested until a terminal operation consumes the stream.
- `.toList()` is a terminal operation that creates the result list and completes the processing pass. On JDK 17, the returned list cannot be mutated via methods like `add`/`remove`.
- `"PAID".equals(tx.status())` is safe if `status` is `null`; `tx != null` guards field access when the element itself is `null`.
- `tx.amount().compareTo(MIN_AMOUNT) >= 0` compares `BigDecimal` values accurately for an inclusive threshold.
- `&&` operands use short-circuit evaluation: when an earlier condition is false, subsequent conditions are not invoked. Thus, the example avoids dereferencing a missing amount.

`List.of(...)` does not allow **list elements** to be `null`; the `amount` field inside a `Transaction` object can be `null`, as in `T06`. If you need to test a `null` `Transaction` element, use an input source that permits `null` elements.

### Composing and Reusing Predicates

Java allows combining `Predicate`s with `and`, `or`, and `negate`:

```java
Predicate<Transaction> paid =
        tx -> tx != null && "PAID".equals(tx.status());

Predicate<Transaction> enoughAmount =
        tx -> tx != null && tx.amount() != null
                && tx.amount().compareTo(MIN_AMOUNT) >= 0;

Predicate<Transaction> eligible = paid.and(enoughAmount);
List<Transaction> passed = input.stream().filter(eligible).toList();
```

This snippet uses `Transaction`, `MIN_AMOUNT`, and `input` declared in the full example above. `paid.and(enoughAmount)` keeps elements that **satisfy both conditions**. If business logic requires "PAID **or** VIP transaction", `or` can be used, provided the VIP attribute and associated `null` rules are precisely defined.

## 5. Where Does `filter` Sit in a Dataflow Graph?

In a graph, `filter` is usually placed **as early as sufficient information is available** to reduce data flowing through expensive downstream steps:

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> V["Validate"]
    V --> F["filter: PAID & amount >= threshold"]
    F --> E["Enrich via API"]
    E --> G["Group / Aggregate"]
    G --> W["Write"]
```

If the condition depends only on fields already read/normalized, placing `filter` before `Enrich` avoids API calls for records that will definitely be dropped. However, **you cannot move a filter before `Parse`** if the inspected fields do not yet exist, or move it across a computation that alters the filtered condition.

For batch pipelines, optimizers may apply **predicate pushdown**: pushing the filter condition closer to the source—even down to the database or file reader—to reduce data loaded or sent over the network. Pushdown capability depends on source type, predicate expressiveness, and preservation of semantics.

### When Can You Not Arbitrarily Reposition a Filter?

1. **Field modified by `map`:** filtering `amount >= 100000` before currency conversion differs from filtering after conversion; the predicate must be adjusted accordingly.
2. **Joins with special semantics:** pushing a condition past a `left outer join` can drop unmatched rows, differing from applying the condition before the join.
3. **Windows and aggregates:** filtering individual transactions before counting changes the **number of transactions counted**; filtering aggregate groups after counting decides **which groups are kept**.
4. **Side effects:** if a node before the filter is responsible for mandatory audit logging, moving the filter ahead of that node prevents some records from being audited.
5. **Impure conditions:** predicates depending on a clock, random numbers, or mutable state can yield different results on re-execution, parallelization, or reordering.

**Best practice:** design predicates to be **pure, deterministic, and side-effect-free** whenever possible. For business rules depending on time or dynamic configuration, explicitly define which rule version applies to each element.

## 6. Impact on Element Count, Ordering, and Parallelism

With independent per-element filtering, `filter` does not alter the relative order among **retained** elements if the execution environment preserves input order. In the Java `List.stream().filter(...).toList()` example, the order `T01 → T04 → T05` is preserved.

When using `parallelStream()`, predicate checks may run across multiple threads. For sources with encounter order like `List`, results collected via `toList()` still follow encounter order; however, when each predicate runs and the order of side effects in a parallel `forEach` are **not necessarily deterministic**.

```java
List<Transaction> passed = input.parallelStream()
        .filter(ELIGIBLE)
        .toList();
```

This is a drop-in replacement for `main` in the example. Do not assume parallel execution is automatically faster: task creation/splitting, synchronization, and result merging carry overhead. For lists with only a few elements, sequential processing is usually simpler.

In a distributed streaming system, ordering may only be guaranteed **within each partition** or **per key**, or there may be no global output ordering guarantee at all. A `filter` operator cannot restore an order that upstream never guaranteed.

### What Happens to a Filtered Element on Retry?

The `0 or 1` output property refers to **a single execution of the filter logic** on an element. If the source replays events after a crash, or the system retries without deduplication, downstream can observe **duplicates of the same business event**. `filter` alone does not solve deduplication or exactly-once delivery.

## 7. `filter` in `CompletableFuture`: A Finite Dependent Step

`CompletableFuture` represents a single asynchronous result or failure of a finite task. You can place a filter as the next step after fetching **a list**, then pass the filtered list to subsequent steps:

```mermaid
flowchart LR
    A["fetchTransactions()"] --> B["CompletableFuture<List<Transaction>>"]
    B --> F["thenApply: filter"]
    F --> E["Aggregate / Save"]
```

Inside the same Java example class from section 4, one can write:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<List<Transaction>> fetched =
        CompletableFuture.completedFuture(input);

CompletableFuture<List<Transaction>> filtered =
        fetched.thenApply(items -> items.stream()
                .filter(ELIGIBLE)
                .toList());

List<Transaction> result = filtered.join();
```

This is an **illustrative snippet** using `input`, `ELIGIBLE`, and `Transaction` from `FilterDataflowDemo`; it is not a standalone Java file. In a real application, `fetched` might come from `supplyAsync` or an asynchronous API. `thenApply` establishes a dependency: filtering receives the list only after the prior future completes successfully. `thenApplyAsync(..., executor)` is an option to dispatch filtering to a chosen executor.

**Distinction:** the code above filters **the contents of a list** once the future completes; it does not provide a long-lived per-event filtering protocol, `request(n)` throttling, or backpressure for unbounded streams. If fetching the list already consumes significant memory, filtering afterward does not eliminate the initial loading cost; filter at the source when appropriate.

If the predicate throws an exception, the filter stage's future completes **exceptionally**; `join()` will report the failure via `CompletionException`. Exceptions are not automatically interpreted as `false`.

## 8. `filter` in Reactive Streams

In the **Publisher → Subscriber** model, elements can be emitted by the source at any time under the demand contract. If a filter operator in the middle drops an element, downstream will **not receive** that element. This creates an important difference compared to filtering a finite list: the number of upstream elements that must be read can be **greater than the number of elements downstream requested**.

Suppose downstream requests **3 retained elements**, yet out of the next 7 upstream elements only 2 satisfy the predicate. A backpressure-compliant filter operator must coordinate demand and request additional upstream elements as needed, within buffer limits and runtime policies. It must never send downstream more than its remaining demand, nor count a dropped element as satisfying a downstream output request.

```mermaid
flowchart LR
    S["Publisher"] -->|"A, B, C, D, E"| F["filter(P)"]
    F -->|"B, E"| D["Subscriber"]
    D -->|"request(n) for outputs"| F
    F -->|"coordinates input demand"| S
```

Reactive Streams requires the `request(n)` mechanism and `onNext`, `onError`, `onComplete` signals; however, how the filter operator, buffering, and executors are implemented is decided by the **implementing library**. `java.util.concurrent.Flow` contains interfaces for this protocol, rather than providing a built-in `.filter(...)` method on `Publisher` like Java Stream or high-level reactive libraries.

### Java `Flow` Example: Checking Conditions Inside a Subscriber

The following example clearly illustrates demand and filtering behavior at the **consumer**. The program runs on JDK 17 or later:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowFilterDemo {
    record Event(String id, String level, int severity) {}

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Event> source = new SubmissionPublisher<>()) {
            source.subscribe(new Flow.Subscriber<Event>() {
                private Flow.Subscription subscription;
                private int accepted;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1);
                }

                @Override
                public void onNext(Event event) {
                    if ("ERROR".equals(event.level())
                            && event.severity() >= 3) {
                        System.out.println("accepted=" + event.id());
                        accepted++;
                    }

                    // Consumed one upstream element, even if dropped.
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    System.err.println("error=" + error);
                    done.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("accepted_count=" + accepted);
                    done.countDown();
                }
            });

            source.submit(new Event("E01", "ERROR", 4));
            source.submit(new Event("E02", "INFO", 2));
            source.submit(new Event("E03", "ERROR", 2));
            source.submit(new Event("E04", "ERROR", 5));
            source.close();

            if (!done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timeout");
            }
        }
    }
}
```

Save to `FlowFilterDemo.java`; run `javac FlowFilterDemo.java` and `java FlowFilterDemo`. Under normal conditions:

```text
accepted=E01
accepted=E04
accepted_count=2
```

Key takeaways:

- The subscriber calls `request(1)` at the start and after **every** received event, even events that fail the predicate. That allows it to continue receiving elements to find valid events.
- `source.close()` closes the publisher normally; `onComplete()` arrives after remaining valid `onNext` signals according to the emission contract.
- `SubmissionPublisher` has internal buffering and asynchronous execution. Since the example submits only four elements, it does not measure sustained load capacity.
- This is **filtering directly inside the subscriber before performing an action**, not yet a `Flow.Processor` acting as a `filter` operator with a separate downstream subscriber. Writing a general-purpose processor requires accurately tracking demand, cancellation, errors, concurrency, and dropped elements; in production systems, use a reactive library that implements the protocol properly.

In an unbounded stream, the fact that all new elements are filtered out does **not** mean the stream has completed. Only a terminal signal or a valid cancellation/stop policy determines the subscription lifecycle.

## 9. Impact of `filter` on Throughput and Backpressure

If a source feeds an average of `1,000 events/second` into a filter and 20% pass, the average output rate of the filter is:

\[
\lambda_{\mathrm{out}} = \lambda_{\mathrm{in}} \times s
                       = 1{,}000 \times 0.20
                       = 200\ \text{events/second},
\]

where `s` is the observed selectivity. If downstream can sustain 250 events/second, after this filtering step it can keep up **under steady load**, provided the filter itself and upstream stages sustain 1,000 events/second.

Placing a filter before an external service call can reduce the number of calls made. However, **the filter still has to evaluate every element arriving from upstream**, unless the source supports pre-filtering (predicate pushdown). A predicate that consumes heavy CPU, performs I/O, or accesses state can itself become the bottleneck.

If channels between nodes are bounded:

```text
Source (1000/s) -> [buffer] -> Filter (max 800/s)
                                   |
                                   v
                             Sink (250/s)
```

even though downstream receives only about 20% of the output, the filter cannot keep up with 1,000 events/second and **the queue ahead of the filter still grows**. Backpressure must propagate upstream or the source must have a throttling policy; one cannot rely solely on selectivity to conclude the system will remain stable.

For distributed pipelines, filtering **before** shuffle/exchange can often reduce network bytes transferred if the logical contract permits. For instance, if only 10% of order records qualify, filtering on each source partition prior to exchange can yield significant savings. However, ensure the predicate does not depend on data available only after a join or aggregate.

## 10. Filtering When Rejected Items Must Be Retained

In real systems, "ineligible for main processing" and "corrupted data" are two distinct situations:

- **Ineligible:** a `PAID` transaction below the threshold; may be ignored per contract.
- **Corrupted data:** unparseable amount, missing ID, or invalid schema; typically needs recording or routing to an error channel.
- **System failure:** a predicate calling an API times out or throws an exception; must report error, retry, or handle per policy—never treat silently as `false`.

To retain both groups, use **branch/route** with explicit reasons:

```mermaid
flowchart TD
    I["Transaction"] --> V{"Valid data?"}
    V -->|"No"| R["Invalid events / DLQ"]
    V -->|"Yes"| F{"Meets business criteria?"}
    F -->|"Yes"| K["Main stream"]
    F -->|"No"| S["Discard or log reason"]
```

Avoid writing predicates with side effects such as `filter(tx -> { sendEmail(tx); return eligible(tx); })`. Schedulers may re-execute on failure, streams may run in parallel, and optimizers may change evaluation timing, causing emails to be sent the wrong number of times.

If you have separate `accepted` and `rejected` branches, consider the cost and consistency of **evaluating the predicate twice**. A pure predicate yields the same result if data is unchanged; a predicate depending on state, clocks, or external services may return different results across two evaluations. Classifying once into explicit result variants is usually more appropriate in that case.

## 11. Testing and Observing Filtering

A test suite should cover **boundary values**, **missing data**, **AND/OR branches**, **ordering**, **errors**, and **replayability**:

| Test Case | Input | Expected Outcome |
| --- | --- | --- |
| Valid status, above threshold | `PAID`, 120,000 | Keep |
| Valid status, at threshold | `PAID`, 100,000 | Keep with `>=` |
| Valid status, below threshold | `PAID`, 99,999 | Drop |
| Invalid status | `FAILED`, 300,000 | Drop |
| `null` status | `null`, 300,000 | Drop per example predicate |
| `null` amount | `PAID`, `null` | Drop per example predicate or route to invalid-data stream |
| Empty source | Empty list | Empty result list, no error |
| Duplicate event after retry | Two records with same `id` | Both pass filter if both valid; dedup is a separate responsibility |

For streaming, observe at minimum:

- **`filter_input_total`**, **`filter_output_total`**, and **`filter_rejected_total`** over time/windows.
- Retention ratio, predicate evaluation duration, and post-filter pipeline latency.
- Parse errors, predicate errors, events routed to the invalid stream, and retried records.
- Buffer depth, backpressure level, and active task counts if the filter sits between asynchronous channels.
- Distribution by partition or key to spot hot spots during distributed execution.

Be careful how counts are defined: if an event is reprocessed, `input_total` may increment per **processing attempt** rather than per unique business ID. Clearly define whether metrics count logical events, emissions, processing attempts, or final outputs to avoid misinterpretation.

## 12. Scenario Exercises

### Exercise 1 — Compound Condition

A transaction source has fields `status`, `amount`, and `country`. Keep transactions that are **paid**, **100,000 VND or more**, and **from VN or SG**.

Suggested predicate:

```java
tx -> tx != null
        && "PAID".equals(tx.status())
        && tx.amount() != null
        && tx.amount().compareTo(new BigDecimal("100000")) >= 0
        && ("VN".equals(tx.country()) || "SG".equals(tx.country()))
```

This is **Java-style pseudocode**: the code requires a `Transaction` record with a `country` field and `BigDecimal` imported/declared. Add test cases for `amount=100000`, `country=null`, invalid status, and other countries to verify both `AND` and `OR`.

### Exercise 2 — Place Filter Before or After?

Pipeline: `ReadOrders → EnrichCustomerFromAPI → FilterPaidOrders → Write`. The filter condition reads only the `status` already present on the order.

**Hint:** move `FilterPaidOrders` **before** `EnrichCustomerFromAPI` if rules permit and there is no mandatory audit step for every order. This avoids calling the API for dropped orders.

### Exercise 3 — Throttling Demand After Filtering

Downstream requests 5 valid elements, but the first 10 upstream elements contain only 3 elements passing the filter.

**Hint:** the filter operator must preserve downstream demand, continue requesting appropriate upstream elements, and emit at most 5 retained elements. It must not count the 7 dropped elements as 7 outputs.

### Exercise 4 — Filtering and Aggregation

The system needs to report **paid transaction count per customer** and **total transaction count per customer**. If you place only one `PAID` filter before `groupBy(customerId)`, can both statistics be produced?

**Hint:** No. All non-PAID transactions have been excluded from the counting branch; keep a separate total-counting branch or use an aggregation with multiple conditional counters over the full input data.

### Exercise 5 — Duplicate Events in Distributed Systems

A valid transaction `T01` is re-emitted by the source after a network disconnect, and both deliveries pass the filter.

**Hint:** The filter works per its rule, but it can cause the sink to receive duplicate records. Design additional deduplication by business key or an idempotent sink according to the required delivery guarantee.

## 13. Key Takeaways

1. **`filter` answers "should this element proceed?"**; the predicate must clearly express the business rule.
2. **The output of one filter application is 0 or 1 element**, and retained elements normally do not have their contents modified.
3. **Rules for `null`, boundary values, and exceptions must be specified**; a processing error is different from a valid condition returning `false`.
4. **Placing `filter` early when safe** reduces data sent through expensive stages, but optimizations must preserve join, aggregate, state, and side-effect semantics.
5. **Ordering and parallelism depend on the runtime**; `filter` does not automatically establish global ordering or guarantee deduplication.
6. **In Reactive Streams, filtering elements does not eliminate the need for flow control.** The filter operator must coordinate demand, buffering, cancellation, and terminal signals.
7. **In `CompletableFuture`, filtering a list is a finite processing step.** It does not automatically become a streaming operator with backpressure.

`filter` is conceptually one of the simplest transformations, but implementing it properly requires examining the entire dataflow graph: how the source supplies data, where the predicate sits, how rejected data is managed, execution resources, and the output contract. Understanding these factors helps build clear, resource-efficient pipelines that remain correct under asynchronous or distributed execution.
