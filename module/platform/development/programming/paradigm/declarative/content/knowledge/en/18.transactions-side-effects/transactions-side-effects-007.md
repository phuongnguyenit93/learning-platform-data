# Reordering Rights When Operations Have Dependencies or Side Effects

In declarative programming, authors typically describe the desired outcome, dataset to retrieve, or constraints to satisfy. The engine can choose how to execute: reordering operations, running branches in parallel, batching work, or skipping work that does not affect the outcome. Such optimizations are safe only when they preserve the observable behavior promised by the program.

Problems arise when operations have data dependencies or side effects. If operation B reads a value produced by A, B must observe A's result. If two operations update the same account, write a file, or emit events, ordering can change the final state or what external systems observe.

Therefore, reordering is not an arbitrary right of the engine. It is bounded by dependencies, commutativity, atomicity, and contracts regarding observable order. Designers must make those constraints explicit so the engine can optimize independent parts without breaking semantics.

## 1. When does reordering preserve the result?

Suppose a program has two operations:

```text
A: sum the total value of orders
B: count the number of customers
```

If A and B read independent data, mutate no shared state, and have no observable side effects, the engine can execute A before B, B before A, or both concurrently. Each computation's result does not depend on order.

Conversely:

```text
A: deduct 100,000 VND from the account balance
B: read the account balance to decide whether another withdrawal is allowed
```

B must see the post-A state if business rules require it. Reordering can cause B to read the stale balance and approve an invalid transaction.

A reordering is generally safe when:

- Operations do not depend on data produced by each other.
- They do not write to the same state in conflicting ways.
- They commute, or observable outcomes remain unchanged across orderings.
- No contract mandates a specific order, such as display order or event sequence.
- Parallel execution does not expose unexpected intermediate states.

This is a semantic criterion, not merely a performance criterion.

## 2. Modeling dependencies with read sets and write sets

To know whether two operations can be reordered, identify what state each operation reads and writes.

- **Read set (R):** data or state read by the operation.
- **Write set (W):** data or state the operation may modify.

Example:

| Operation | Read set | Write set |
| --- | --- | --- |
| Calculate order tax | Price, address, product category | In-memory tax result |
| Update balance | Current balance, transaction amount | New balance, transaction history |
| Send confirmation email | Email address, order details | External email system |
| Write audit | Actor, action, timestamp | Audit log |

For two operations A and B, ordering may need preservation if any of these relationships occur:

1. **Read after write (RAW):** A writes data that B reads. B must see the value produced by A.
2. **Write after read (WAR):** A reads data before B overwrites it. Reordering could make A read a different value.
3. **Write after write (WAW):** both A and B write the same state. Order can determine the final value.

Example with the same variable `balance`:

```text
A: balance = balance - 100
B: print(balance)
```

A writes `balance`, B reads `balance`: this is RAW, so if B is required to print the post-deduction balance, A must precede B.

```text
A: print(balance)
B: balance = balance - 100
```

A reads before B writes: this is WAR if observable output requires A to read the old balance.

```text
A: balance = 500
B: balance = 700
```

Two operations write the same location. Without a merge rule, execution order decides the final value.

### 2.1. Read/write sets are only the first step

Analyzing read/write sets helps uncover dependencies, yet indirect side effects must also be accounted for:

- A function calling a database or HTTP endpoint.
- A getter that lazily loads data or updates a cache.
- A callback writing logs or emitting business-significant metrics.
- An operation modifying global state, files, clocks, or random generators.
- A call updating a resource not directly visible in local code.

Without knowing a function's side effects, one cannot safely conclude the engine may reorder or call it multiple times.

## 3. Dependencies do not necessarily form a sequential chain

Suppose order processing includes these steps:

1. Verify shipping address.
2. Calculate tax.
3. Check customer credit limit.
4. Create the order once all conditions pass.

If the first three steps are independent, they can run in parallel. Only order creation must wait for all results.

```mermaid
flowchart TD
    A[Request] --> B[Validate address]
    A --> C[Calculate tax]
    A --> D[Check customer limit]
    B --> E[Create order]
    C --> E
    D --> E
```

The graph specifies mandatory dependencies. It does not force the three independent checks into a specific order. The engine may pick any execution schedule respecting the graph's edges.

### 3.1. Partial order and total order

**Total order** specifies an order between every pair of operations—for example, A then B then C.

**Partial order** specifies ordering only where dependencies exist—for example, A and B must both finish before C, without constraining whether A or B runs first.

In declarative and parallel systems, partial order is usually the better model. It preserves necessary constraints while letting the engine exploit independent work.

### 3.2. Happens-before

The *happens-before* relation expresses ordering that must be guaranteed between events. If A happens-before B, A's results or effects must be established before B observes the relevant state.

Happens-before can come from:

- Task dependency edges.
- Language-guaranteed program order.
- Synchronization via locks, monitors, futures, or barriers.
- Transaction commit/visibility.
- Message ordering within a partition or an ordered stream contract.

Do not infer happens-before from source line order when operations run on different threads or separate systems.

## 4. Commutativity and associativity govern ordering freedom

Two operations A and B **commute** if swapping their order does not change observable outcomes:

\[
A(B(s)) = B(A(s))
\]

where `s` is the initial state. For instance, adding two independent amounts to an arithmetic total usually commutes:

\[
(x + a) + b = (x + b) + a
\]

Yet consider full behavior. If each addition also emits an ordered event, the two operations are no longer externally equivalent even if the final sum matches.

**Associativity** means regrouping operations does not alter the result:

\[
(a + b) + c = a + (b + c)
\]

Associativity is crucial for parallel reductions: the engine can partition data into chunks, compute partial results, and combine them.

### 4.1. Example of commuting operations

If two operations only add values to a total with no intermediate limits:

```text
A: total = total + 10
B: total = total + 20
```

The final result is 30 plus the initial total, regardless of whether A or B runs first, provided updates execute safely without losing concurrent writes.

### 4.2. Example of non-commuting operations

```text
A: balance = balance * 2
B: balance = balance + 10
```

With `balance = 5`:

- A then B: `5 * 2 + 10 = 20`.
- B then A: `(5 + 10) * 2 = 30`.

Order changes the result, so a deterministic order rule must exist or the computation must be redesigned.

### 4.3. Mathematical commutativity does not guarantee execution safety

Two additions commute mathematically yet can still lose updates if two threads read the same value and overwrite each other. Atomic operations, locks, transactions, or concurrent data structures are needed to prevent lost updates.

Similarly, floating-point arithmetic is not strictly associative due to rounding errors. Parallel reductions can produce slightly different results when grouping changes. If bit-for-bit determinism is required, choose a deterministic computation strategy.

## 5. SQL: optimizers may reorder internals while preserving query semantics

SQL describes the relational result to retrieve. Authors specify `SELECT`, `JOIN`, `WHERE`, `GROUP BY`, and predicates; the database optimizer chooses the execution plan.

Example:

```sql
SELECT c.customer_id, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID'
GROUP BY c.customer_id;
```

The optimizer may push filters down near source tables, change join order, pick indexes, or choose a hash join over a nested-loop join. These changes are allowed as long as query result semantics match the SQL contract and engine assumptions.

### 5.1. SQL does not guarantee row order without `ORDER BY`

If the application needs ordered results, declare it:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at, order_id;
```

Without `ORDER BY`, row order is not guaranteed. Execution plans can change with indexes, statistics, data distribution, database versions, or parallel execution.

If deterministic order is needed when multiple rows share `created_at`, add a tie-breaker key like `order_id`.

### 5.2. Do not rely on predicate order inside `WHERE`

Do not write expressions that are safe only if the left predicate is evaluated before the right predicate. Optimizers can rewrite predicates or choose different plans.

For example, if a type cast can fail on invalid data, never assume a string-filtering predicate always runs before the cast. Use safe conversion functions, normalized data, or query structures whose semantics do not depend on evaluation order.

### 5.3. SQL functions with side effects restrict optimization

User-defined functions may read external state, write data, send messages, or read clocks. If a query depends on how many times or in what order a function runs, optimizer predicate pushdown, join reordering, or parallelism can cause unexpected behavior.

Do not use side-effecting functions as an implicit way to control ordering in declarative queries. Separate state-mutating commands into operations with explicit boundaries and ordering.

## 6. Java Stream: encounter order and side effects

Java Stream describes a data processing pipeline through operations such as `filter`, `map`, `sorted`, `distinct`, `reduce`, and `collect`. Streams can evaluate lazily and run sequentially or in parallel.

Example:

```java
List<String> names = people.stream()
    .filter(Person::isActive)
    .map(Person::name)
    .sorted()
    .toList();
```

The pipeline describes the data to obtain. Intermediate operations usually do not run until a terminal operation is called. Stream implementations can optimize traversal, fuse operations, or parallelize within contract limits.

### 6.1. Encounter order

Encounter order is the order in which a stream source defines its elements. List streams have an encounter order; sources like `HashSet` do not commit to a stable order.

Operations can preserve, establish, or discard ordering depending on source characteristics and operators. If the application requires ordering, use an ordered source and an appropriate terminal operation.

### 6.2. `forEach` and `forEachOrdered`

```java
items.parallelStream()
    .forEach(this::process);
```

On a parallel stream, `forEach` does not guarantee actions run in encounter order. Elements can be processed across multiple threads.

To execute actions in encounter order:

```java
items.parallelStream()
    .forEachOrdered(this::writeInOrder);
```

`forEachOrdered` preserves action order per encounter order, though it can limit terminal-step parallelism. Use it only when ordering is part of the output contract.

### 6.3. Avoid side effects inside `map` and `filter`

Do not use intermediate operations to mutate external variables or write data:

```java
List<Result> results = items.parallelStream()
    .map(item -> {
        auditLog.add("processing " + item.id()); // dangerous side effect
        return transform(item);
    })
    .toList();
```

Side effects may run on multiple threads, in varying orders, or not run for every element in pipelines with valid short-circuiting or optimizations. Sharing `auditLog` is unsafe if the collection does not support concurrent updates.

Let intermediate operations produce new values and use appropriate collectors to gather results. When side effects are needed, separate them into an explicit step with proper synchronization, retries, and error handling.

### 6.4. `reduce` requires suitable operations

A parallel reduction can split data into chunks and combine partial results. Therefore, accumulator/combiner functions must satisfy associativity and the identity contract of `reduce`.

Integer summation example:

```java
int total = values.parallelStream()
    .reduce(0, Integer::sum);
```

Addition has identity 0 and is associative within non-overflowing integers. Using subtraction causes regrouping to yield results differing from sequential evaluation.

### 6.5. Stateless and stateful operations

`map` and `filter` are typically stateless when their functions do not depend on mutable state across elements. `sorted` and `distinct` are examples of operations that may require state or inspecting multiple elements.

Stateful operations may require extra buffering or synchronization, reducing parallel scalability. Supplied functions must still avoid interfering with the source and avoid unsafe shared state.

## 7. Logic and constraints: solutions may have no natural order

In logic programming or constraint programming, authors describe relations to satisfy rather than a sequence of search steps. A solver can choose variable ordering, constraint propagation, or search heuristics.

Scheduling example:

- Each task must be assigned a time slot.
- Two tasks sharing a room cannot overlap.
- A task may start only after its predecessor finishes.
- Some tasks may run concurrently.

The solver finds an assignment satisfying the constraints. If multiple solutions exist, the order in which solutions are discovered is not necessarily stable or prioritized unless the model defines an optimization objective or explicit ordering rules.

### 7.1. Search order is not solution semantics

A solver may find solution A before solution B due to heuristics, variable order, or solver version. If the application needs the lowest-cost solution, declare an objective function and optimization criteria rather than relying on the first solution found.

### 7.2. Never attach side effects to solution search trials

Solvers explore branches, backtrack, and discard partial choices. If every attempt sends emails, writes to a database, or creates external resources, those side effects remain even when the branch is not part of the final solution.

Let the solver produce a pure data result. Only after selecting and validating a solution should the application run a separate command to persist or apply the outcome.

## 8. Side effects make ordering part of the contract

Side effects are observable changes outside a computation's return value, such as:

- Writing to a database or file.
- Sending an email, webhook, or message.
- Updating a cache or shared state.
- Altering balances, inventory, or order status.
- Writing audit logs where sequence matters.
- Calling a payment service or external system.

Two computations can return the same value yet produce different side effects if reordered. Example:

```text
A: send email "Order confirmed"
B: update order status to CONFIRMED
```

If A runs before B and B fails, the customer receives confirmation for an unconfirmed order. If B runs before A and email sending fails, the order is confirmed without notifying the customer. Both orderings carry risk without explicit failure handling.

### 8.1. Separating pure calculations from actions

Good designs commonly split into:

1. Pure calculation and validation: produce a decision or plan.
2. Internal state commit: transaction or atomic operation.
3. External side-effect emission: outbox, messaging, or retryable workflow.

```text
Input
  |
  v
Pure calculation / validation
  |
  v
Command plan
  |
  v
Database transaction
  - update business state
  - write outbox event
  |
  v
Commit
  |
  v
Publisher -> email / message / external API
```

Separating steps clarifies which ordering is mandatory and where retries can occur without duplicating side effects.

### 8.2. Idempotency does not replace ordering

Idempotency allows an action to be sent repeatedly without duplicating effects for a given key or identity. However, it does not by itself resolve two different actions arriving out of order.

For example, `SetStatus(CONFIRMED)` and `SetStatus(CANCELLED)` may each be idempotent individually, yet if cancellation arrives first and a stale confirmation arrives afterward, the final state can violate business rules. Versioning, sequence numbers, state transition guards, or stale-event handling rules are needed.

## 9. Transactions protect a group of changes, not all business ordering

Transactions normally provide atomicity for managed resource operations: commit all or roll back per contract. Yet transactions do not make out-of-database operations atomic, nor do they define every business ordering automatically.

Example within one transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 'B';

INSERT INTO transfers(source_id, target_id, amount)
VALUES ('A', 'B', 100);

COMMIT;
```

Statements execute within the transaction in statement order, yet protection against concurrent transactions depends on isolation, locking, constraints, and the database. To enforce non-negative balances, include an update condition or appropriate constraint; simply wrapping statements in a transaction is insufficient.

### 9.1. Isolation and serializability

Isolation governs how transactions observe changes from concurrent transactions. Serializable aims for outcomes equivalent to some serial order of transactions, though databases may abort a transaction on serialization conflict and require retrying.

Serializability does not mean every statement in the application runs globally one at a time. It is a property of transaction schedules over managed database resources and semantics.

### 9.2. Normal database rollback cannot undo emails or HTTP calls

If a transaction makes an HTTP call and later rolls back, the external service does not automatically know to undo it. For out-of-database side effects, consider:

- Transactional outbox to record event-emission intent in the same transaction.
- Idempotency keys to guard against duplicate processing.
- Bounded retries with error classification.
- Sagas/compensation for multi-service processes.
- Audits and workflow states to enable recovery.

## 10. Event ordering in asynchronous systems

Message brokers and event streams typically guarantee ordering within a bounded scope, such as a partition or key. Never assume global ordering across all messages or all partitions.

Example events for the same order:

```text
OrderCreated(version=1)
OrderPaid(version=2)
OrderShipped(version=3)
```

Consumers must apply events using appropriate versions or sequences. If `OrderShipped` arrives before `OrderPaid`, the consumer can buffer the event, retry, trigger synchronization, or apply recovery rules. Relying solely on message arrival time can cause invalid states.

### 10.1. Ordering keys and partitions

If the broker preserves order within a partition, events requiring ordering can share a partition key so they land in the same partition. In return, that partition can become a throughput bottleneck. Guarantee scope must be verified against the actual broker and configuration.

### 10.2. Versioned events help detect stale data

Each aggregate can increment a version after each change. Consumers compare event version with current version to spot duplicate, stale, or out-of-order events.

Not every event with a lower version can simply be ignored. Some systems need full history or sequential event processing. Rules must match business requirements.

## 11. Desired state and reconciliation do not promise a single step order

In desired-state systems, users describe a target state. A controller observes current state, computes the diff, and performs necessary changes.

A controller can run repeatedly. Hence, actions should be idempotent or capable of detecting already-applied state. Change ordering needs constraints only where real dependencies exist.

Application deployment example:

```text
1. Create network
2. Create database
3. Start service
4. Update route
```

The service needs the network and database ready before serving requests. Yet pulling images and preparing secrets can happen concurrently if the platform permits. A controller can retry a failed step without re-running prior steps whose target state is already met.

### 11.1. Readiness differs from resource existence

An existing database resource is not necessarily ready to accept connections. Required dependencies may be readiness conditions, not merely object creation order.

### 11.2. Controllers must tolerate intermediate states

In distributed systems, some resources may be updated while others are still pending. Controllers must observe, retry, and converge toward desired state. Never assume the entire change occurs as a single atomic transaction.

## 12. How to decide which operations may be reordered

For any pair of operations A and B, answer:

1. What state do A and B read?
2. What state do A and B write?
3. Are there RAW, WAR, or WAW dependencies?
4. Do the operations commute and associate within the actual data domain?
5. Are there order-sensitive observable side effects?
6. Can they run concurrently without losing updates or violating invariants?
7. Is there an external ordering contract such as event sequence or audit sequence?
8. If one fails mid-way, does the other need rollback, retry, or compensation?

Outcomes can be classified:

| Analysis outcome | Handling |
| --- | --- |
| No dependencies, no side effects, independent results | Safe to reorder or run in parallel. |
| Data dependencies present | Declare dependencies and preserve necessary happens-before edges. |
| Shared state writes that commute and update safely | Can parallelize if write mechanism prevents lost updates. |
| Shared state writes that do not commute | Enforce explicit order, transactions, or coordination. |
| External side effects | Separate from pure computation; use outbox, idempotency, retries, or compensation. |
| Side effects not fully known | Do not assume reorderability; clarify contracts or isolate side effects. |

## 13. Example: redesigning a side-effecting pipeline

Suppose the following code processes orders:

```java
orders.parallelStream().forEach(order -> {
    inventory.reserve(order.items());
    payment.charge(order.payment());
    email.sendConfirmation(order.email());
    orderRepository.markConfirmed(order.id());
});
```

This code has multiple issues:

- `parallelStream().forEach` does not guarantee order across orders.
- One step can succeed and a later step fail.
- Payment may charge while email or database updates fail.
- Retries can reserve stock or charge again.
- Operations touching the same product or account can contend.
- There are no clear transaction boundaries or compensation workflows.

A better design separates computation, commits, and side effects:

```text
Validate commands
       |
       v
Build execution plan
       |
       v
For each order, coordinate required state changes
       |
       v
Transaction:
  reserve inventory
  create pending order
  write outbox event
       |
       v
Commit
       |
       v
Payment workflow with idempotency key
       |
       v
Confirm or compensate order
       |
       v
Publish notification event
```

Independent orders can be processed in parallel when resources do not conflict and each workflow has appropriate identities/idempotency. Steps within the same order have clear dependencies and must be coordinated per business state.

This is an architectural example, not a mandatory template. Some systems must reserve stock before charging; others authorize payment first. Ordering must reflect policy and provider compensability.

## 14. Testing reorderability and side effects

Running a test once in a single order is insufficient to prove two operations are independent. Test relevant execution schedules and contention cases.

### 14.1. Testing commutativity

For two operations claimed to commute, compare outcomes:

```text
run(A then B, initialState)
run(B then A, initialState)
```

Compare full state and observable effects, not just return values. If events or audit logs exist, verify whether their order is part of the contract.

### 14.2. Testing concurrency

- Run two concurrent updates on the same resource.
- Verify no updates are lost.
- Check invariants after both finish.
- Simulate timeouts, deadlocks, or serialization failures.
- Verify retries produce no duplicate side effects.

### 14.3. Testing mid-step failures

Fail each side-effecting step at different points. Confirm final state is recoverable, events are not lost, retries do not duplicate transactions, and compensations are recorded.

### 14.4. Testing ordering contracts

If events must follow versions, verify consumers handle out-of-order events. If SQL output needs ordering, verify queries include `ORDER BY` with deterministic tie-breakers. If Streams need encounter order, verify ordered sources and suitable terminal operations.

## 15. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| Engines can reorder anything in declarative programs. | Reordering is valid only when semantics and promised observables are preserved. |
| Two operations not reading the same variable are definitely independent. | They may share indirect side effects via database, files, network, or global state. |
| Writing the same numeric value can always run in parallel. | Must check commutativity, intermediate invariants, and atomic mechanisms to prevent lost updates. |
| SQL executes predicates strictly in written `WHERE` order. | Optimizers can transform predicates; never rely on unguaranteed evaluation order. |
| SQL returns rows in table storage order. | Only `ORDER BY` establishes result order. |
| `parallelStream().forEach()` preserves `List` order. | `forEach` does not guarantee encounter order; `forEachOrdered` has a different contract. |
| `map` and `filter` always run once per element in order. | Pipelines can be lazy, short-circuit, or parallel; avoid side effects in intermediate operations. |
| Transactions make every side effect atomic. | Transactions manage only resources under the transaction manager; emails/HTTP need separate mechanisms. |
| Idempotency solves all ordering issues. | It prevents duplicate effects for the same logical action, not out-of-order arrival of different actions. |
| Desired-state controllers run each step once. | Reconciliation can repeat and observe intermediate states; actions must be idempotent or state-aware. |

## 16. Process for designing ordering constraints

When an engine or pipeline has reordering freedom, follow these steps:

1. **Define observable behavior:** which results, states, events, logs, or orderings belong to the contract?
2. **List read/write sets:** include indirect side effects of functions and providers.
3. **Identify dependencies:** mark RAW, WAR, and WAW.
4. **Check commutativity/associativity:** including bounds, rounding, and intermediate invariants.
5. **Separate pure computations from commands:** so calculation parts can reorder and parallelize safely.
6. **Declare partial order:** keep only necessary edges; avoid forcing everything into a single chain.
7. **Guard concurrent updates:** use transactions, atomic updates, locks, versions, or constraints.
8. **Design side effects:** outbox, idempotency, retries, and compensation per action lifecycle.
9. **Specify output order explicitly:** use `ORDER BY`, encounter-order operations, sequence numbers, or ordering keys when required.
10. **Test multiple schedules:** swap orderings, run concurrently, inject failures, and verify invariants hold.

## Conclusion

Engines may reorder operations only when doing so preserves semantics and externally promised effects. RAW, WAR, and WAW dependencies, shared state, non-commutativity, and side effects impose constraints that must be modeled explicitly. Independent operations can form a partial order so engines can parallelize or optimize schedules.

SQL optimizers, Java Streams, logic solvers, and desired-state controllers each choose execution paths within their contracts. When side effects exist, separate pure computation from actions, protect invariants with transactions or concurrency controls, and govern events with ordering, versioning, idempotency, or compensation. The goal is freeing engines to optimize genuinely independent work while preserving critical business order.
