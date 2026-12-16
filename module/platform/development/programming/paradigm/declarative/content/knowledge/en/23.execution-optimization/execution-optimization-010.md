# Parallelization and Requirements for Ordering, Associativity, and Side Effects

In **Declarative Programming**, a program specifies the desired result or conditions to satisfy, while the engine decides how to execute it. The engine can partition data into chunks, execute chunks across multiple threads or machines, and combine results. This unlocks CPU utilization and boosts throughput, yet is safe only when parallel execution preserves the specification's meaning.

A sequential computation may rely implicitly on element order, shared state, or side effects. When parallelized, execution order can shift, multiple elements run concurrently, and intermediate results combine in a different tree structure. If operations lack the required algebraic properties or carry uncontrolled side effects, results can turn wrong, flaky, or hard to reproduce.

This lesson examines the requirements for safe parallelization: distinguishing observed order from execution order, understanding associativity and commutativity, identifying pure computations, structuring reductions, managing side effects, and verifying results between sequential and parallel runs.

## 1. Why does an engine parallelize?

A declarative pipeline often describes transformations or predicates over a dataset:

~~~java
long total = orders.stream()
    .filter(order -> order.isPaid())
    .mapToLong(Order::amountInCents)
    .sum();
~~~

The specification says: select paid orders, extract amounts, and sum them. If the dataset is large enough, the engine can split orders across partitions, sum each chunk, and add partial sums.

~~~mermaid
flowchart TD
    A[Input collection] --> B[Partition data]
    B --> C1[Worker 1]
    B --> C2[Worker 2]
    B --> C3[Worker 3]
    C1 --> D[Partial result]
    C2 --> E[Partial result]
    C3 --> F[Partial result]
    D --> G[Combine]
    E --> G
    F --> G
    G --> H[Final result]
~~~

Parallelization can:

- Cut completion time for a job when enough CPUs exist and work splits cleanly.
- Increase throughput by processing multiple partitions simultaneously.
- Leverage distributed data without shipping everything to one node.
- Let optimizers tailor execution strategies to dataset size and resources.

However, parallelization also introduces costs:

- Partitioning data and scheduling workers.
- Exchanging data between workers.
- Combining intermediate results.
- Synchronization or locking on shared state.
- Network transfer in distributed systems.
- Handling retries, timeouts, and worker failures.

For tiny datasets or trivial work, this overhead can outweigh benefits. A declarative query does not force the engine to execute in parallel.

## 2. Execution order and result order are different concepts

When describing a pipeline as ordered, clarify which order is guaranteed:

1. **Encounter order:** element order in the input source or logical order declared by the API.
2. **Execution order:** order in which workers actually start and finish computations.
3. **Result order:** order in which elements or results return to the caller.
4. **Side-effect order:** order of external actions such as logging, messaging, or database updates.

A pipeline can preserve result order while running elements in a different execution order. Conversely, a pipeline may omit result-order guarantees even when its input is ordered.

### Example

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(value -> value * 10)
    .toList();
~~~

With an ordered stream and an order-preserving terminal operation, the output list follows the source's logical order. That does not mean a worker processed 1, then 2, then 3, then 4. The map calls can execute concurrently and finish in any order.

If an action observes execution order—such as printing to the console inside map—log lines may interleave or vary across runs.

### Do not rely on worker execution order

If business rules require A before B, model the dependency explicitly or use sequential execution. Never assume writing A before B in source code forces parallel workers to run in that order.

## 3. Ordering in SQL and query engines

Relations in the relational model are sets or multisets of rows; SQL does not guarantee row order unless the query specifies ORDER BY.

~~~sql
SELECT id, total_amount
FROM orders
WHERE status = 'PAID';
~~~

The database may choose an index scan, table scan, parallel scan, or another plan. Returned row order can shift with plans, statistics, data, and load.

If a UI needs chronological ordering:

~~~sql
SELECT id, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at, id;
~~~

Adding a secondary key like id produces deterministic ordering when rows share created_at. Using ORDER BY created_at alone leaves tied timestamps underspecified.

### LIMIT, OFFSET, and deterministic order

LIMIT/OFFSET without ORDER BY does not define a stable page. Even with ORDER BY, a non-unique sort key lets tied rows swap positions across queries.

For pagination, define a total order, usually by appending a unique key:

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at, id
LIMIT 50 OFFSET 100;
~~~

For frequently changing data, keyset pagination can be steadier and faster than OFFSET, yet still requires an explicit sort key and continuation condition.

### Optimizers can reorder processing

Database optimizers can:

- Push predicates down near data reads.
- Reorder joins.
- Pick different indexes.
- Split aggregates or scans across chunks.
- Run query fragments across multiple workers.

These rewrites are valid when preserving SQL semantics. Never write queries assuming the database evaluates the left operand of AND before the right, or executes predicates in textual order.

## 4. Associativity is the core requirement for parallel reduction

A binary operator ⊗ is associative if:

\[
(a \otimes b) \otimes c = a \otimes (b \otimes c)
\]

Changing how elements are grouped does not alter the result.

For non-overflowing integer addition:

\[
(a+b)+c = a+(b+c)
\]

Thus the engine can compute:

- Worker 1: a + b.
- Worker 2: c + d.
- Combiner: (a + b) + (c + d).

instead of adding element by element in one strict chain.

### Associativity vs. commutativity

Associativity lets you regroup parentheses. Commutativity lets you swap operand order:

\[
a \otimes b = b \otimes a
\]

| Property | What it allows changing | Example |
|---|---|---|
| Associative | Operand grouping | (a+b)+c = a+(b+c) |
| Commutative | Operand order | a+b = b+a |
| Identity element | Combining with neutral value | a+0 = a |
| Closure | Output stays in type domain | Integer + Integer → Integer in target type |

Parallel reduction requires an associative operator and a valid identity. Commutativity lets the engine freely reorder partitions too; without commutativity, the engine can still parallelize by preserving encounter order and combining chunks in sequence.

### Non-commutative yet associative example

String concatenation is associative:

\[
(a+b)+c = a+(b+c)
\]

yet not commutative:

\[
a+b \ne b+a
\]

If the input has an order and the system preserves chunk order when combining, string concatenation can split across chunks and concatenate in order. If the engine freely shuffles chunk order, results break.

## 5. Identity and monoid structure

A set together with an associative operator and an identity element forms a monoid. This structure guides reduction design:

- Elements belong to a common value domain.
- Combining is closed over that domain.
- Combining is associative.
- An identity e exists such that e ⊗ a = a and a ⊗ e = a.

Examples:

| Operation | Identity | Watch-outs |
|---|---|---|
| Integer addition | 0 | Overflow and numeric range |
| Numeric multiplication | 1 | Overflow and precision |
| Min on numbers | Domain maximum | Empty-input representation |
| Max on numbers | Domain minimum | Empty-input representation |
| Set union | Empty set | Element equality semantics |
| String concatenation | Empty string | Element ordering |
| Boolean AND | TRUE | Two-valued Boolean semantics |
| Boolean OR | FALSE | Two-valued Boolean semantics |

For min/max, pick the identity from the type domain—or better, use Optional or an empty-aware accumulator rather than a sentinel value that might occur in real data.

### Why does identity matter?

Engines may create empty partitions, initialize per-worker accumulators, or combine trees of arbitrary shape. A wrong identity corrupts results on empty inputs or empty partitions.

Never pick an arbitrary identity just to satisfy compiler types. Define what empty inputs mean for business semantics.

## 6. Operations unsafe under regrouping

Not every familiar operation is strictly associative in computer arithmetic:

### Floating-point numbers

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);
~~~

Under IEEE 754, floating-point addition loses precision through rounding at each operation. Different groupings can yield different results. Consequently, summing doubles can drift slightly under parallel execution or altered reduction order.

For exact monetary totals, use a decimal type like BigDecimal with defined precision and rounding policies. Note that BigDecimal operations with bounded MathContext precision or per-step rounding can also depend on grouping order; check the specific contract.

### Integer overflow

Java int/long addition wraps on overflow, making machine addition associative modulo word size. Yet if business semantics forbid overflow, wrapping is wrong even when groupings match.

Use Math.addExact to detect overflow. In parallel runs, exceptions can trigger in different partitions and report in nondeterministic order. Define error policies and domains before parallelizing.

### Subtraction and division

Subtraction is not associative:

\[
(a-b)-c \ne a-(b-c)
\]

Division is not associative either. Never use them directly as parallel reduction combiners unless reformulated into a valid associative accumulator.

For instance, computing an average must not average sub-averages when partitions have unequal sizes. Track sum and count instead:

~~~java
record AverageState(long sum, long count) {
    AverageState combine(AverageState other) {
        return new AverageState(
            Math.addExact(sum, other.sum),
            Math.addExact(count, other.count)
        );
    }

    double average() {
        return count == 0 ? 0.0 : (double) sum / count;
    }
}
~~~

This example assumes no sum overflow and an empty-input policy returning 0. In production business logic, returning Optional or rejecting empty data may be preferable to returning 0.

## 7. Design accumulators rather than thinking only of final values

To parallelize an aggregation, specify:

1. Accumulator type.
2. How to create an empty accumulator.
3. How to fold one element into an accumulator.
4. How to combine two accumulators.
5. How to extract the final result.

Example counting paid orders:

~~~java
long count = orders.parallelStream()
    .filter(Order::isPaid)
    .count();
~~~

The engine counts each partition and adds counts. Count addition has identity 0 and associativity.

For averages, accumulators need at least sum and count. For variance, use numerically stable accumulators such as Welford's algorithm with valid state-combination formulas. Never average partition averages when partition sizes can differ.

### Collectors in Java Stream

A Collector encapsulates parallelizable accumulation via supplier, accumulator, combiner, and finisher:

~~~java
Map<String, Long> paidCountByCountry = orders.parallelStream()
    .filter(Order::isPaid)
    .collect(Collectors.groupingByConcurrent(
        Order::countryCode,
        Collectors.counting()
    ));
~~~

Using a proper collector lets the library manage accumulators and combining. Choose collectors matching ordering and thread-safety needs. Concurrent collectors mutate a shared map and do not preserve encounter order the way standard groupingBy can.

## 8. Reduce in Java Stream

The Stream API offers multiple reduce overloads. With parallel streams, identity, accumulator, and combiner must obey contracts so results stay independent of partitioning.

### Reduce with identity and accumulator

~~~java
int total = values.parallelStream()
    .reduce(0, Integer::sum);
~~~

Identity 0 must be a true identity for addition; addition must be associative over the value domain used.

### Reduce with explicit combiner

~~~java
int total = values.parallelStream()
    .reduce(
        0,
        (left, right) -> left + right,
        Integer::sum
    );
~~~

Accumulator and combiner must be compatible. On identical data, outputs must match regardless of how the engine splits partitions.

### Do not misuse mutable identities

A common bug:

~~~java
List<String> result = values.parallelStream()
    .reduce(
        new ArrayList<>(),
        (list, value) -> {
            list.add(value);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

A mutable identity can be shared across partitions and mutated concurrently or corrupted. Use collect with a supplier that allocates a fresh container per accumulation:

~~~java
List<String> result = values.parallelStream()
    .map(Object::toString)
    .collect(Collectors.toList());
~~~

Use reduce for combining immutable values; use collect for accumulating into mutable containers per Collector contracts.

## 9. Encounter order in Java Stream

Streams from ordered sources such as List carry encounter order. Some operations preserve logical order; certain terminal or intermediate operations relax that requirement.

| API/operation | Ordering semantics |
|---|---|
| map/filter on ordered stream | Preserves encounter order of remaining elements |
| sorted | Establishes order per comparator |
| forEach | Does not guarantee processing order on parallel streams |
| forEachOrdered | Invokes action in encounter order |
| findFirst | Picks first element in encounter order if present |
| findAny | May pick any matching element |
| unordered | Relaxes encounter-order constraint for subsequent steps |

### forEach and forEachOrdered

~~~java
items.parallelStream().forEach(this::process);
~~~

Calls to process can run concurrently in nondeterministic order.

~~~java
items.parallelStream().forEachOrdered(this::writeInOrder);
~~~

forEachOrdered ensures actions execute in encounter order, though it can limit parallelism during consumption. Earlier pipeline transformations may still run in parallel where allowed.

If writeInOrder mutates external resources, handle errors and idempotency explicitly. Preserving order does not automatically provide transactions or rollback.

### unordered does not force shuffling

Calling unordered allows the engine to drop encounter-order guarantees. The engine may still yield the same order on a given run, yet applications must never rely on it.

## 10. Pure and stateless transformations

A pure function has two defining traits:

- Same inputs in the same environment yield the same output.
- No observable side effects beyond its return value.

Example:

~~~java
int normalizedPrice(int cents) {
    return Math.max(0, cents);
}
~~~

This function parallelizes trivially because each invocation is independent and mutates no shared state.

Stateful counter example:

~~~java
int nextNumber() {
    return sharedCounter++;
}
~~~

The output depends on call order and shared state. Concurrent calls without synchronization cause race conditions and lost updates.

The Stream API generally requires behavioral parameters to be non-interfering and stateless. That lets the engine partition pipelines without mutating the source or depending on external mutable accumulation.

### Stateless does not mean thread-safe

A lambda may hold no fields of its own yet still call a non-thread-safe service. Inspect every dependency invoked by the function, not just local lambda variables.

## 11. Side effects and race conditions

A side effect is any observable change beyond returning a value: mutating variables, writing files, updating databases, sending messages, calling APIs, or mutating shared objects.

Example:

~~~java
List<Order> paid = new ArrayList<>();

orders.parallelStream()
    .filter(Order::isPaid)
    .forEach(paid::add);
~~~

ArrayList is not thread-safe under concurrent adds. Results can drop elements, corrupt structure, or throw exceptions.

Fix using a collector:

~~~java
List<Order> paid = orders.parallelStream()
    .filter(Order::isPaid)
    .toList();
~~~

Collectors let Stream manage result assembly safely per contract. Yet if each element updates an external system, a collector does not solve external side effects.

### Atomic does not mean business-correct

~~~java
AtomicLong total = new AtomicLong();

orders.parallelStream()
    .filter(Order::isPaid)
    .forEach(order -> total.addAndGet(order.amountInCents()));
~~~

AtomicLong prevents lost increments across concurrent threads. Still:

- Every update contends on one shared write hotspot.
- Update order is non-reproducible.
- Overflow can still happen.
- If the callback performs additional work, actions are not wrapped in one transaction.

For aggregations, reduce expresses intent more cleanly than mutating shared atomic variables per item.

## 12. External side effects and limits of parallelization

These actions are often unsafe under uncontrolled concurrency:

- Sending emails or SMS.
- Charging or refunding payments.
- Updating order status.
- Writing to a shared file.
- Calling rate-limited APIs.
- Publishing messages where consumers require order.
- Writing audit logs requiring strict sequence.

Never bury these inside map/filter/reduce as if they were pure calculations. Separate deciding what work to do from executing external actions.

A safer pattern:

1. Use a pure pipeline to compute the list of commands to execute.
2. Attach an idempotency key and required payload to each command.
3. Dispatch commands via a bounded-concurrency queue or worker pool.
4. Track status, retries, and errors per contract.
5. Reconcile commands with uncertain outcomes.

Separating the two phases lets you test decision logic independently of external systems. Dispatching commands still needs transactional outbox or idempotency mechanisms when strong reliability is required.

## 13. Ordering, side effects, and short-circuiting

A sequential pipeline can stop immediately once a condition is settled:

~~~java
boolean allowed = checks.stream().allMatch(Check::passes);
~~~

allMatch is short-circuiting: it can stop upon seeing false. In a parallel stream, multiple elements may already be dispatched to workers before false is discovered. The engine cancels or skips remaining work when feasible, yet does not guarantee already-running callbacks stop instantaneously.

Therefore, never use short-circuiting to control side-effect counts. If callbacks send emails, write audit logs, or increment external counters, extra callbacks may still execute even after the final Boolean result is determined.

### findFirst and findAny

~~~java
Optional<Order> first = orders.parallelStream()
    .filter(Order::isPaid)
    .findFirst();
~~~

findFirst must respect encounter order and may require coordination across partitions.

~~~java
Optional<Order> any = orders.parallelStream()
    .filter(Order::isPaid)
    .findAny();
~~~

findAny can return any match, aiding parallel throughput. Use it only when any matching element is interchangeable per business rules.

## 14. Associativity of common aggregations

| Aggregation | Can partition and combine? | Conditions/limits |
|---|---|---|
| Count | Yes | Count and combine via addition |
| Integer sum | Yes | Explicit overflow range and error policy |
| Floating-point sum | Yes, though rounding may vary | Accept tolerance or use exact numeric types |
| Min/Max | Yes | Defined identity or empty state |
| Average | Yes | Retain sum and count; never average unweighted averages |
| Set union | Yes | Stable element equality |
| String concatenation | Yes if order preserved where required | Non-commutative |
| List concatenation | Yes if combined in proper order | Non-commutative |
| Sequential subtraction | Not directly | Non-associative |
| Pick first element | Must preserve ordering | Cannot combine arbitrarily |
| External API calls | Not a pure reduction | Requires concurrency and retry control |

An operation may be mathematically associative yet still perform poorly on a backend if memory or data-exchange costs grow too large.

## 15. Associativity is not enough with the wrong accumulator

Suppose we want an average:

~~~text
partition 1: 10, 20
partition 2: 100
~~~

Partition averages are 15 and 100. Averaging those two gives 57.5, whereas the true average across all three numbers is about 43.33.

Averages cannot combine via unweighted averaging of sub-averages. A valid accumulator carries sufficient state:

~~~java
record AverageState(long sum, long count) {
    AverageState add(long value) {
        return new AverageState(
            Math.addExact(sum, value),
            Math.addExact(count, 1)
        );
    }

    AverageState combine(AverageState other) {
        return new AverageState(
            Math.addExact(sum, other.sum),
            Math.addExact(count, other.count)
        );
    }
}
~~~

After combining all partitions, divide sum/count exactly once. If sums might overflow, use wider types, BigInteger, or overflow rejection policies. For decimals, lock down precision and rounding rules.

## 16. Parallelization in distributed systems

In distributed databases or data engines, partitions live across machines. Typical flow:

1. Read data per partition.
2. Run local filters/maps.
3. Shuffle or exchange data when grouping/joining requires it.
4. Aggregate locally.
5. Combine final results.

Associative and commutative operations shine here because the engine can aggregate across varied network topologies.

### Shuffling has costs

Group-by or join queries may ship data across the network. If keys skew heavily, one partition receives massive volume and bottlenecks (data skew).

Optimization must weigh:

- Input size and post-filter size.
- Partition count and per-partition size.
- Serialization/deserialization cost.
- Shuffle volume.
- Network throughput.
- Data skew and hot partitions.
- Disk spill potential.
- Combine and materialization costs.

Never crank up worker counts blindly. More workers can worsen overhead, contention, and shuffle traffic.

### Associative combine and partial aggregation

When an aggregate has an identity and associative combiner, the engine pre-aggregates locally before shipping over the network. For example, counting by country computes per-country counts on each partition and sums matching-key counts afterward.

For ordered string or list concatenation, carry partition order or sequence keys if output must preserve input order.

## 17. SQL optimizers and conditions limiting transformations

Relational algebra unlocks many rewrites for optimizers to find faster plans. Yet certain features restrict transformations:

- Outer joins and NULL can break predicate pushdown across joins.
- LIMIT/OFFSET and window functions depend on ordering.
- Volatile functions like current time or random can change outputs if call counts or timings shift.
- Side-effecting UDFs violate purity assumptions.
- Transaction isolation and concurrent mutations affect query visibility.
- Locking queries and sequence generators carry distinct semantics.

For instance, moving a right-table filter in a LEFT JOIN from ON to WHERE drops null-extended rows, turning its effect into an inner join.

~~~sql
-- Keep every customer; join only PAID orders.
SELECT c.id, o.id
FROM customer c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
~~~

~~~sql
-- WHERE removes rows without a PAID order.
SELECT c.id, o.id
FROM customer c
LEFT JOIN orders o
  ON o.customer_id = c.id
WHERE o.status = 'PAID';
~~~

The two queries are not equivalent. The optimizer may push predicates only when logic rules permit.

## 18. Volatile, nondeterministic, and user-defined functions

Engines must know whether functions can be precomputed, cached, or re-evaluated:

| Function category | Behavior | Optimization impact |
|---|---|---|
| Pure/deterministic | Same input yields same output, no side effects | Can fold, reorder, or cache under matching types/context |
| Statement-stable | Constant within one statement, varies across statements | Optimize only within guaranteed scope |
| Volatile/nondeterministic | May vary on every call | Never arbitrarily fold or deduplicate |
| Side-effecting | Mutates external state | Must control ordering, call counts, and errors |

For instance, random() or current timestamp must not be folded at plan creation and reused indefinitely. An audit-logging UDF must not run inside a plain predicate where the optimizer alters call counts or order.

DSLs supporting UDFs should declare metadata for determinism, null behavior, cost, and side effects. Backends must reject or safely lower expressions when contracts cannot be preserved.

## 19. Exceptions, cancellation, and retries

In parallel pipelines, multiple partitions run concurrently. If one worker throws:

- Other workers may already have finished or still be running.
- The observed exception might not be the earliest in input order.
- Cancellation does not necessarily halt in-flight work instantly.
- Some side effects may already have occurred before failure surfaces.

Retries may rerun a partition or an entire task depending on the engine. Pure computations fit best: rerunning them produces no external side effects. Where side effects exist, add idempotency keys, deduplication, checkpoints, or suitable transactions.

Never assume parallel execution provides exactly-once side effects. Exactly-once is a property of the end-to-end protocol and storage system, never an automatic gift of a parallel API.

### Cancellation is not rollback

Canceling a task tells the engine to stop remaining work when feasible. It does not undo:

- An HTTP request already received by a server.
- A message already published.
- A file already written.
- A database transaction already committed.

When side effects happen, design explicit compensations or workflow state machines.

## 20. Concurrency in Java: ForkJoin and parallel streams

Parallel streams normally share the JVM's common ForkJoinPool. The framework splits tasks, workers steal and execute chunks, and results merge.

Considerations:

- Parallel streams fit CPU-bound, sizable, splittable work.
- Blocking I/O stalls pool workers and starves unrelated tasks.
- The common pool is shared; other workloads in the JVM compete for it.
- Avoid nesting parallel streams without understanding effective parallelism and overhead.
- Parallelism depends on runtime config and environment; never hardcode worker-count assumptions.

When you need custom executors, timeouts, backpressure, or blocking I/O control, choose explicit concurrency tools rather than treating parallel streams as a universal solution.

### Splitting overhead

Mapping a few hundred elements lightly rarely justifies parallelizing. Speedups appear once computational work outweighs fork/join, scheduling, and combining overhead.

Benchmark on representative data, hardware, and realistic load. Never extrapolate performance solely from CPU core counts.

## 21. Ordering in event and message processing

Some domains require processing events for the same aggregate in strict order:

~~~text
OrderCreated
PaymentAuthorized
OrderShipped
OrderCompleted
~~~

Processing the third event before the second produces invalid state. You can parallelize across independent aggregates while preserving sequential order within each partition key.

Common design:

- Partition by aggregate ID.
- Use sequence numbers or versions to detect out-of-order arrivals.
- Make consumers idempotent.
- Define retry and dead-letter policies.
- Use optimistic concurrency or transactions when updating state.

This is dependency-bounded parallelism: independent work runs concurrently while precedence-constrained work runs sequentially.

## 22. Testing parallel correctness

Running once and comparing output is insufficient. Test properties and concurrency edge cases:

### Comparing sequential vs. parallel

For pure transformations, execute the same specification in both modes and compare per semantics:

~~~java
List<Result> sequential = input.stream()
    .map(this::pureTransform)
    .toList();

List<Result> parallel = input.parallelStream()
    .map(this::pureTransform)
    .toList();

assertEquals(sequential, parallel);
~~~

Compare order only when the contract requires ordered output. For sets or multisets, compare using matching semantics.

### Testing varied partitionings

Vary input sizes, input orders, partition counts, and combining trees. If an operation claims associativity, results must hold invariant across groupings within its defined domain.

### Testing race conditions

- Run repeatedly under high concurrency.
- Use duplicate keys to trigger contention.
- Verify no lost or duplicated updates.
- Use stress tests and concurrency testing tools where warranted.
- Watch for deadlocks, starvation, and wait times.

### Testing side effects and retries

- Verify commands carry stable idempotency keys.
- Simulate timeouts after an external system accepted a request.
- Simulate worker crashes after emitting a side effect yet before checkpointing.
- Verify retries cause no duplicate actions.
- Reconcile uncertain outcomes.

## 23. Benchmarking and measuring effectiveness

Benchmarks must compare identical semantics and data:

| Metric | Question |
|---|---|
| Wall-clock latency | How long does one request take? |
| Throughput | How many requests/records complete per second? |
| CPU utilization | Are workers computing or waiting? |
| Allocations/GC | How many objects do task splitting and merging allocate? |
| Lock contention | Do synchronization points kill parallelism? |
| Network/shuffle | How much data moves between nodes? |
| Tail latency | How are the slowest requests affected? |
| Result correctness | Do outputs match the sequential contract? |

For Java microbenchmarks, use JMH instead of naive loops easily distorted by JIT, warm-up, and dead-code elimination. Measure both small and large inputs to find the break-even threshold.

A parallel implementation that runs faster yet returns wrong results, drops required order, or duplicates side effects is an invalid optimization.

## 24. Safe design patterns

### Map then reduce with an associative operator

~~~java
long totalPaid = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::amountInCents)
    .sum();
~~~

Conditions: filter and map are pure; sum has explicit numeric range and overflow policy; no per-order side effects are needed.

### Immutable intermediate state

~~~java
record Stats(long count, long total) {
    Stats combine(Stats other) {
        return new Stats(
            Math.addExact(count, other.count),
            Math.addExact(total, other.total)
        );
    }
}
~~~

Immutable accumulators simplify reasoning and prevent shared-object mutation. Still specify overflow and empty-identity behavior.

### Parallel across aggregates, sequential within an aggregate

~~~text
Partition events by aggregate ID
    -> process each aggregate in sequence order
    -> run independent aggregate partitions concurrently
    -> persist versioned state
~~~

This preserves intra-aggregate dependencies while exploiting concurrency across independent aggregates.

### Separating decisions from external actions

~~~text
Pure rule evaluation
    -> immutable commands
    -> bounded concurrent dispatcher
    -> idempotent external operation
    -> durable outcome
~~~

The pure pipeline parallelizes aggressively since it only computes. The dispatcher manages concurrency and error handling within external system limits.

## 25. Checklist before enabling parallel execution

Before letting the engine parallelize, answer:

1. Must results preserve encounter order?
2. Is side-effect order part of business requirements?
3. Is the combining operation associative?
4. Does an accurate identity exist for empty inputs or empty partitions?
5. Is commutativity required to reorder partitions?
6. Are computations pure, stateless, and deterministic?
7. Is there mutable state or non-thread-safe dependencies?
8. Can numeric types overflow or lose precision?
9. Do functions use volatile values, randomness, I/O, or side effects?
10. Can retries/cancellations rerun work or leave partial effects?
11. Are dataset sizes and CPU work large enough to offset task-splitting overhead?
12. Have sequential vs. parallel outputs and benchmarks under realistic load been verified?

If semantic questions remain unanswered, keep sequential execution until the contract is clear.

## 26. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Parallel means faster | Parallelism adds overhead; tiny or blocking tasks can run slower |
| Ordered streams process sequentially | Encounter order can be preserved in output even when workers run concurrently |
| forEach keeps source order | Parallel forEach does not guarantee encounter order |
| Associative means commutative | Associativity allows regrouping; commutativity allows reordering |
| Using atomics makes side effects safe | Atomics protect single updates, not multi-step business transactions |
| Averaging averages is always valid | Must keep sum and count or weights |
| Floating-point sums never vary | Regrouping can alter rounding bits |
| Short-circuiting stops remaining calls | Parallel workers may already be processing additional elements |
| Cancellation undoes side effects | Cancellation is not rollback |
| Parallel streams guarantee exactly-once | Exactly-once requires idempotency protocols and persisted state |
| SQL returns rows in query order | Only ORDER BY defines output ordering |
| Optimizers must keep predicate order | Optimizers may alter plans whenever semantics hold |
| Events in one aggregate can parallelize freely | Dependencies and event ordering within an aggregate must hold |
| Adding workers always raises throughput | Contention, skew, and shuffle overhead can reduce throughput |

## 27. Connection to declarative programming

Declarative specifications separate what to achieve from step-by-step execution mechanics. Engines can partition data, schedule work, use indexes, run in parallel, or combine results. That freedom exists strictly within program semantics.

| Dimension | Semantic question | Engine consequence |
|---|---|---|
| Ordering | Must results or side effects keep order? | Preserve encounter order or enforce dependencies |
| Associativity | Can combining groupings change? | Split reductions into partial results |
| Commutativity | Can partition order change? | Greater freedom when combining |
| Identity | What do empty inputs/partitions produce? | Initialize accumulators properly |
| Purity | Do functions mutate external state? | Safer reordering and retries |
| Determinism | Do identical inputs yield identical outputs? | Governs caching and constant folding |
| Side effects | Can external actions repeat or reorder? | Requires idempotency, ordering, and transactions |

A well-crafted declarative program specifies not just desired outputs, but enough semantic properties for the engine to know which rewrites are permitted. Once ordering, associativity, and side effects are clear, parallelization becomes a verifiable execution choice rather than a risky speed assumption.

## 28. Self-check questions

A system sums paid order amounts and emits an OrderSummaryReady event afterward. Data is split across partitions and processed by multiple workers.

Determine:

- Which steps are pure computations eligible for parallelization?
- Which accumulators are needed for sums and averages?
- What is the identity for each aggregation?
- Why can subtraction not serve directly as a combiner?
- When can string concatenation parallelize while preserving order?
- Why can double sums vary when groupings change?
- If a partition fails after emitting a message, how should retries work?
- How do you keep event order within one order while parallelizing across orders?
- Which ORDER BY does a SQL query need for stable pagination?
- Which tests and benchmarks prove parallel mode preserves semantics?

Then explain:

- The difference between encounter order, execution order, result order, and side-effect order.
- The difference between associativity and commutativity.
- Why parallel reductions need valid accumulators and combiners.
- Why atomic counters are not always a good aggregation strategy.
- Why short-circuiting is not a reliable control for side effects.
- Why cancellation does not undo an external request.
- When an optimizer may reorder joins or predicates.
- Why parallel execution does not automatically guarantee exactly-once.

Safe parallelization starts with understanding the computation and its contract. Only when the engine can split, combine, and reorder while preserving observable outputs does it gain trustworthy room to optimize performance.
