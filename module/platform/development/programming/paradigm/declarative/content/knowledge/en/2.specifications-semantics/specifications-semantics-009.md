# Observable Side Effects and Limits of Equivalent Substitution

In declarative programming, the author describes desired results, rules, or states; the engine is entitled to choose the execution strategy as long as that choice conforms to the declared semantics. Consequently, an optimization or refactoring is safe only when it preserves everything the program commits to its surrounding environment.

Two expressions can produce the same value on an example and still not be interchangeable. They may write different data, emit different message counts, throw exceptions at different times, terminate at different points, or return results in different orders. Those differences observable by callers, users, other systems, or operators are central when evaluating equivalence.

This article clarifies observable side effects, common levels of equivalence, and limits to keep in mind when optimizing SQL, Java Stream, logic/constraints, DSLs, and desired-state configurations.

## 1. What Counts as an Observable Side Effect?

A computation is often pictured as taking inputs and returning outputs. For a pure function, the same input always yields the same output, and calling it modifies no external state. For example:

~~~java
int square(int x) {
    return x * x;
}
~~~

With `square(4)`, the result is always 16. Calling the function writes no files, modifies no global variables, sends no network traffic, and mutates no objects visible to the caller.

Conversely, an operation has side effects when it interacts with state or the environment beyond its return value. For example:

~~~java
int charge(Account account, int amount) {
    account.balance -= amount;
    auditLog("charged " + amount);
    return account.balance;
}
~~~

Beyond the return value, this operation mutates the balance and writes a log entry. Looking only at the final balance while ignoring the log could mistakenly lead to concluding two implementations are equivalent.

The following behaviors are typically observable:

- **Return values:** data, result sets, solutions, or final states.
- **State mutations:** updates to databases, shared variables, files, resources, or configurations.
- **External interactions:** sending HTTP requests, emitting events, sending emails, writing logs, publishing messages to queues.
- **Exceptions and errors:** error types, trigger conditions, whether errors are caught, and effects already committed before failure.
- **Order and execution count:** element order, event order, number of function calls, or number of updates.
- **Progress and termination:** whether the program terminates or hangs, returns a solution or reports infeasible, short-circuits or processes all input.

Execution time and resource usage can also become observable behaviors if included in operational contracts, such as SLAs, timeouts, or memory limits. However, not every few-millisecond variance changes functional semantics. Distinguish result contracts from performance and operational requirements.

A detail can be treated as irrelevant only when no legitimate observer is permitted to rely on it. If another system reads logs, depends on event order, or consumes messages emitted by the operation, those details are already in scope.

## 2. Equivalence Has More Than One Level

When stating that two expressions or implementations are equivalent, specify what is being compared.

### 2.1. Value Equivalence

Two expressions are value-equivalent if they return the same result for all inputs within the defined domain.

For example, for non-overflowing integers under the semantics in question:

~~~text
x + 0
x
~~~

have the same value. Yet if the expression is expanded with a side-effecting function call, dropping that call can alter behavior.

Value equivalence is usually the easiest level to test, but it is insufficient for programs with mutable state or external interactions.

### 2.2. Final-State Equivalence

Two executions are final-state equivalent if, after completion, the state we care about is identical.

For example, two workflows might both bring a server configuration to three running replicas. However, one workflow might create and delete Pods multiple times, whereas the other updates once. The final state matches, yet events, disruption time, and cost differ.

Therefore, clarify which state is compared and whether intermediate states matter.

### 2.3. Execution-Trace Equivalence

A trace is the sequence of observable behaviors during execution, such as:

~~~text
read account
check limit
write transaction
emit PaymentCompleted event
return result
~~~

Two workflows can share the same final result yet differ in trace: one emits the event before recording the transaction, the other records the transaction first. If downstream systems consume events upon arrival, this order matters.

Trace equivalence requires guaranteed observations to match, potentially including event content, count, and order. In concurrent systems, also distinguish mandatory ordering from differing orders equally permitted by the contract.

### 2.4. Contextual Equivalence

A stricter formulation is **contextual equivalence**. Two expressions are contextually equivalent if replacing one with the other inside any permitted context leaves no observer able to distinguish them under the chosen contract.

This can be pictured as:

~~~text
Context[expression A]  and  Context[expression B]
              |
              v
    Compare valid observations
              |
      Indistinguishable
              |
              v
    Contextual equivalence
~~~

In practice, it is not necessary to prove this for every imaginable program. Define system boundaries, guaranteed observation types, and input assumptions, then check substitution within that scope.

For instance, if an API only promises an unordered result set, two queries returning the same rows with the same multiplicities can be deemed equivalent despite different internal orders. If the API promises a sorted list, order becomes part of the contract and must be preserved.

## 3. Conditions for Safe Expression Substitution

Safe substitution depends on language semantics and the execution environment. Start with these questions:

1. **Are outputs identical for all valid inputs?** Consider boundary values, empty data, missing values, and special data types.
2. **Are exceptions and termination preserved?** One expression might throw, hang, or produce no solution while the other finishes normally.
3. **Are side effects identical?** Compare mutated state, service call counts, messages, and logs.
4. **Is observable ordering preserved?** Especially important for transactions, ordered streams, events, and concurrency.
5. **Do the engine's assumptions still hold?** Optimizations may rely on pure functions, stable inputs, fully declared dependencies, or associative operations.
6. **Are operational requirements still met?** A correct computation exceeding timeouts or memory limits may violate the service contract.

A useful rule of thumb: an operation may be reordered, fused, eliminated, repeated, or deferred only when every behavior it could expose is preserved or lies outside the contract.

### 3.1. Pure Functions Expand Transformation Freedom

A pure function mutates no external state and its result depends solely on inputs. With such functions, engines or authors generally have much greater freedom to:

- Precompute a result and reuse it (memoization).
- Evaluate lazily only when the result is genuinely needed.
- Fuse compatible transformations.
- Reorder independent computations when transformation preserves results.
- Partition work for parallel processing when the combiner has suitable properties.

For instance, if `normalize` is pure and always terminates, `normalize(value)` can be computed once and reused in multiple places without altering any side effects.

### 3.2. Idempotency Does Not Mean Side-Effect-Free

An idempotent operation yields the same state outcome whether executed once or multiple times under defined conditions. For example, applying `replicas = 3` multiple times can keep the same desired state.

Yet the operation may still write logs, emit events, call APIs, or consume resources on each request. Thus:

- **Pure:** no observable side effects, and result depends on inputs.
- **Idempotent:** repeating the operation causes no further changes to the state under consideration after the first execution.
- **Deterministic:** identical inputs and relevant environment produce the same behavior/outcome under the considered model.

These three concepts are related but not interchangeable. An HTTP PUT setting resource state may be idempotent in final state yet still record multiple requests. A function can be deterministic while still mutating a global variable. A pure function is typically deterministic within the same evaluation context, though system-wide determinism still depends on data sources and environment.

## 4. SQL: Algebraic Optimizations Must Respect SQL Semantics

Relational databases can rewrite queries to pick efficient execution plans. Pushing filter predicates closer to data sources, reordering joins, or picking different aggregation methods are often beneficial. However, SQL has characteristics that make naive algebraic rewrites invalid in some cases.

### 4.1. Moving a Condition Across a LEFT JOIN Can Change Results

Consider a query finding customers and their paid orders:

~~~sql
SELECT c.id, o.id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
WHERE o.status = 'PAID';
~~~

Conditions in `WHERE` apply after the join. For customers with no matching orders, columns of `o` are `NULL`; `o.status = 'PAID'` does not evaluate to true, so those rows are dropped.

If the condition is moved into `ON`:

~~~sql
SELECT c.id, o.id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
   AND o.status = 'PAID';
~~~

the result retains customers without paid orders, with order columns set to `NULL`. Two queries can look very similar yet not be equivalent because predicate placement alters outer-join meaning.

### 4.2. NULL and Three-Valued Logic

In SQL, predicates can evaluate to `TRUE`, `FALSE`, or `UNKNOWN`. `NULL = NULL` does not return `TRUE`; it yields `UNKNOWN`. In `WHERE`, only rows evaluating to `TRUE` are kept.

Therefore, replacing:

~~~sql
WHERE amount <> 0
~~~

with another expression requires accounting for `amount IS NULL`. SQL logic cannot be assumed identical to two-valued logic in mathematics or conventional programming languages.

### 4.3. SQL Uses Bag Semantics and Guarantees No Order Without ORDER BY

SQL query results normally follow bag (multiset) semantics: the same row can appear multiple times. Hence:

~~~sql
SELECT customer_id FROM orders
UNION ALL
SELECT customer_id FROM archived_orders;
~~~

is not equivalent to `UNION` if duplicate rows exist, because `UNION` deduplicates whereas `UNION ALL` preserves multiplicity.

Additionally, without `ORDER BY`, applications must not rely on row order. Execution plan changes can alter return order even when row sets and multiplicities remain unchanged. Combining `LIMIT` or pagination without stable ordering can also cause repeated reads to return different subsets.

### 4.4. Impure Functions Further Restrict Optimizations

Functions reading current time, random numbers, sequences, or user-defined functions may depend on external state. If a function has side effects, calling it fewer times, more times, or in a different order can change behavior.

Do not rely on SQL expression evaluation order to control workflow. For example, do not put data writes inside a function called from `WHERE` and assume it runs exactly once per row in a specific order. The database is allowed to pick plans within SQL semantics and the function's contract.

When optimizing queries, verify results as multisets, check `NULL` values, verify required ordering, and audit stateful functions. Use `EXPLAIN` to inspect plans; use tests on representative data to confirm semantics after changes.

## 5. Java Stream: Lazy Evaluation and Side Effects

Java Stream describes a pipeline of data source, intermediate operations, and terminal operation. Most intermediate operations are evaluated lazily. Thus, writing a step in a pipeline does not imply that step is guaranteed to execute on every element.

### 5.1. Short-Circuiting Alters How Many Elements Are Processed

~~~java
Optional<Integer> firstPositive = numbers.stream()
    .map(n -> {
        audit(n);
        return n;
    })
    .filter(n -> n > 0)
    .findFirst();
~~~

`findFirst()` can stop as soon as the first positive element is found. Hence, `audit(n)` is not necessarily invoked for every element in `numbers`. Replacing `findFirst()` with `toList()` and taking the first element may process the entire source and generate more logs.

Both approaches might return the same first element for a suitable data source, yet they are not equivalent in the number of `audit` calls. If logging is a guaranteed behavior, do not hide it in an intermediate pipeline step and assume it always runs.

### 5.2. Do Not Use `peek` or Intermediate Lambdas to Guarantee Side Effects

`peek` is useful for inspecting a pipeline during debugging, but should not be used as a business mechanism for writing audit records, sending messages, or mutating state. Some pipelines can be optimized to skip intermediate steps that do not affect the final result. Short-circuiting terminal operations may also stop before consuming the entire source.

Functions passed to Stream should not interfere with the data source and should avoid mutating shared state during processing. When collecting data, use `collect` with an appropriate collector; when performing intentional side effects, place them in an explicit orchestration step with defined error, order, and execution-count policies.

### 5.3. Parallelism Exposes Assumptions About Order and Shared State

~~~java
List<Integer> results = numbers.parallelStream()
    .map(n -> n * 2)
    .toList();
~~~

If the transformation is pure and the source is ordered, `toList()` preserves the stream's encounter order. However, functions may run on multiple threads and execution timestamps will not be sequential.

The following example is unsafe:

~~~java
List<Integer> output = new ArrayList<>();

numbers.parallelStream()
    .forEach(n -> output.add(n * 2));
~~~

`ArrayList` does not support concurrent writes from multiple threads this way. Results may be corrupted or throw errors. Even with a synchronized collection, insertion order can differ from source order. If ordering is required, use operations guaranteeing encounter order such as `forEachOrdered` or an appropriate collector.

### 5.4. Reordering `map` and `filter` Requires Conditions

Consider two pipelines:

~~~java
stream.map(this::normalize)
      .filter(this::isValid)
~~~

and:

~~~java
stream.filter(this::isValid)
      .map(this::normalize)
~~~

These two steps cannot be swapped automatically. Results match only if filtering before vs. after normalization selects the same elements, normalization has no side effects, and both operations handle errors and special values compatibly. If normalization converts whitespace-only strings into empty strings, the validity predicate may give different answers before vs. after normalization.

This example shows that pipeline transformations must rest on function properties and data domains, not merely syntactic shape.

## 6. Logic and Constraints: Same Solution Does Not Mean Identical Behavior

In logic and constraint programming, authors describe relations, value domains, and validity conditions. Solvers may use search, constraint propagation, backtracking, or heuristic strategies to find solutions.

If two models share the same solution set, they may be equivalent in solution set. Yet if the program asks only for a first solution, search order becomes observable:

- Model A might return solution `(x=1, y=9)`.
- Model B might return solution `(x=2, y=8)`.
- Both satisfy constraints and share the same objective value.

If the contract only asks for any valid solution, this difference is acceptable. If consumers rely on which solution comes first or enumeration order, the two models may not be interchangeable.

Similarly, when multiple optimal solutions share the same cost, declaring only an objective function may not determine a single unique solution. If stable results are required, add tie-breaking rules, priority orders, or secondary criteria.

Do not place side effects inside constraint-checking functions or objective functions. Solvers can invoke these functions repeatedly, in varying orders, or during backtracking. Writing business logs, sending requests, or incrementing counters inside constraint functions makes results depend on search strategy. Keep model descriptions as pure as possible and execute side effects after an accepted solution is obtained.

## 7. DSLs, Build Graphs, and Desired State

### 7.1. Build Graphs and Caching Depend on Complete Input Declarations

A build engine can run independent tasks in parallel and skip tasks when outputs are cached. That is safe only if outputs are genuinely determined by declared inputs and all dependencies are fully specified.

Suppose a compile task reads an environment variable `FEATURE_FLAG` without declaring it as an input. The build engine might reuse a cached result from a prior run even though the variable changed. Similarly, if a task silently reads a config file or writes to a shared directory, the engine may parallelize or skip tasks under false assumptions.

To preserve semantics, declare all dependencies affecting outputs, isolate outputs of independent tasks, and avoid relying on incidental order. If a task has external side effects like publishing packages or sending notifications, do not treat it as freely cacheable or re-runnable without an explicit policy.

### 7.2. Desired-State Controllers Often Reconcile Multiple Times

In desired-state systems, authors describe target states. The controller observes current state, computes drift, and performs adjustments. This process repeats until the system converges.

A reconciliation pass can be interrupted or retriggered by timeouts, new events, or unstable states. Therefore, control actions must be designed to repeat safely: check state before creating, update by stable keys, use deduplication for external actions, and persist progress when needed.

However, two implementations yielding the same final state can still generate different update counts, events, or rollouts. If a reconciliation loop sends a notification on every pass, the controller might spam notifications even when desired state has not changed. If notifications are part of the contract, record emission markers or design an event stream with deduplication.

### 7.3. Declarative Syntax Does Not Automatically Guarantee Declarative Semantics

A DSL can look like configuration while still invoking operations in a fixed sequence underneath. Conversely, an imperative-looking API can describe a target state and let a controller converge autonomously.

Therefore, when evaluating a substitution, ask what the engine truly guarantees: can tasks rerun, can they be skipped via cache, is order preserved, can functions be invoked multiple times, and how are mid-flight failures recovered? Naming or syntax alone is insufficient to conclude two implementations are equivalent.

## 8. Side Effects in Concurrent and Distributed Systems

In a single-threaded sequential flow, function call order is directly observed. With multiple threads or services, behaviors interleave. Data-independent operations can run in parallel, but if they write to the same resource or emit ordered events, outcomes can depend on scheduling.

For example, two requests both read a balance of 100 and each deducts 80. Without proper synchronization or transactions, both can see sufficient balance and create a negative balance. Reordering or increasing concurrency alters observable results.

Several techniques help clarify contracts:

- **Transactions and isolation levels:** define which operations must appear atomic and which conflicts are permitted.
- **Locks or compare-and-set:** protect updates predicated on previously read state.
- **Idempotency keys and deduplication:** prevent a retried request from causing duplicate side effects.
- **Outbox or transactional messaging:** synchronize state writes with event emission via a recoverable mechanism.
- **Ordering keys or partitions:** define the scope within which message order must be preserved.
- **Retry policies:** specify which operations are retryable, retry limits, and handling of unknown outcomes after timeouts.

Timeouts are especially critical: the client may not know whether the server executed the operation. Retrying a non-idempotent request can cause double side effects. This is why contracts for external actions must be designed alongside retry mechanisms.

## 9. Process for Verifying a Substitution or Optimization

When refactoring, changing engines, or enabling parallel optimizations, follow this process:

### Step 1: Write Down the Observable Contract

List required outputs, mutated state, emitted events, required ordering, possible errors, and operational bounds. Do not write merely "both snippets return the same value."

### Step 2: Identify Transformation Assumptions

For example:

- Is the function pure and always terminating?
- Can inputs contain `NULL`, `NaN`, infinity, or duplicates?
- Is there a dependency on encounter order?
- Can the engine call the function multiple times, defer it, or skip a step?
- Are other tasks running concurrently on the same state?

Documenting assumptions helps reviewers see which conditions must be guarded by code or tests.

### Step 3: Test Results and Side Effects

Do not compare only return values. Record before/after state, request counts, event counts, critical logs, exception types, and guaranteed action ordering. Use boundary data and failure cases to surface differences hidden by normal data.

### Step 4: Test Under Different Execution Conditions

If the engine supports multiple plans or parallelism levels, test across relevant modes. For SQL, compare results and inspect plans. For Stream, run both sequentially and in parallel when production supports it. For controllers or workflows, test retries, interruptions, and repeated reconciliation.

### Step 5: Measure Performance Separately from Correctness

A substitution may preserve semantics yet run slower or use more memory. Conversely, a faster execution might violate ordering or drop side effects. Record both correctness and operational metrics to decide whether to accept the change.

The table below guides verification by model:

| Model | Behaviors to Preserve | Substitution Risks | Verification Approach |
|---|---|---|---|
| SQL | Row set and multiplicities, `NULL`, required ordering, transactions | Changing outer joins, dropping duplicates, moving filters, impure functions | Compare multiset results, test `NULL`/duplicates, confirm `ORDER BY` and transactions |
| Java Stream | Values, committed encounter order, exceptions, and required side effects | Short-circuiting, lazy evaluation, parallelism, stateful lambdas | Compare results, side-effect call counts, parallel tests, and boundary data |
| Logic/constraints | Solution set, optimal solutions, and tie-breaking rules | Changing search order, first solution, side-effecting constraint functions | Verify solution set or validity, objective values, and stability |
| DSL/build graph | Dependencies, outputs, and external tasks | Missing cache inputs, parallel execution, skipping or re-running tasks | Declare complete inputs, test cache behavior, retries, and dependency order |
| Desired state | Target state, convergence progress, and committed events | Repeated reconciliation, duplicate updates, duplicate rollouts or notifications | Test before/after state, retries, interruptions, and deduplication |

## 10. Concluding Principle

Equivalent substitution always requires a clear observation boundary. Matching return values is not enough if the program also mutates state, emits events, throws exceptions, relies on order, or can be retried. Matching final states is not enough if intermediate steps matter to other systems.

Declarative engines can optimize aggressively because they understand the contract the author described. Yet optimization power exists only within that contract's boundaries. Pure functions, complete dependency declarations, clear ordering rules, and deliberate side-effect policies give engines greater execution freedom while preserving correctness.

When evaluating a substitution, ask: **Who can observe a difference, what are they allowed to rely on, and does the contract require preserving it?** Answering these three questions separates a safe optimization from a semantic change disguised as a refactoring.
