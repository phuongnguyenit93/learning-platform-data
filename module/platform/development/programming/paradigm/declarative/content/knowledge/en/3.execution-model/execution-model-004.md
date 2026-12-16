# Eager Evaluation, Lazy Evaluation, and Execution Triggers

In **Declarative Programming**, the author describes results, rules, or a desired state. A key follow-up question is: **when is the specification actually computed and what causes execution to start?** Some systems compute immediately upon receiving an expression; some merely store the description and wait until a result is requested; some receive a target state and adjust the environment gradually over multiple rounds.

Two common concepts are **eager evaluation** and **lazy evaluation**. Eager evaluation performs computations immediately when the required value is produced or the expression is invoked. Lazy evaluation defers computation until the value is actually needed. The start of evaluation may differ from completion: a query can be submitted and return data incrementally; a pipeline may run only when a terminal operation is invoked; a controller may receive configuration yet take multiple reconciliation cycles to reach the target state.

Distinguishing these milestones helps predict performance, when errors surface, side effects, memory usage, and program behavior. It also explains why a piece of code can appear to describe transformations without having read any data or invoked any external operations yet.

```mermaid
flowchart TD
    A[Write specification / build expression] --> B{Evaluation strategy}
    B -->|Eager| C[Compute immediately]
    B -->|Lazy| D[Store description or plan]
    D --> E{Value requested?}
    E -->|Not yet| D
    E -->|Yes| F[Trigger evaluation]
    C --> G[Results / side effects]
    F --> G
    G --> H[Consume or observe results]
```

## 1. Distinguishing Expression Construction, Evaluation, and Consumption

When reading a program, it helps to separate at least four milestones:

1. **Building the specification or expression:** the program constructs a query, pipeline, rule, DSL expression, or desired configuration.
2. **Triggering execution:** a call, terminal operation, query request, value access, or event causes the engine to start work.
3. **Evaluating and producing results:** the engine reads data, computes, infers, or alters state.
4. **Consuming results:** the program reads rows, iterates over a collection, fetches solutions, checks state, or passes results to the next step.

These milestones may occur nearly simultaneously in an eager program. Under lazy evaluation, they are often clearly separated. In streaming or state-control systems, evaluation and consumption can happen piecemeal or repeatedly.

For example, creating a Java Stream with `orders.stream().filter(...)` only builds a pipeline. Without a terminal operation, the source is not traversed. Calling `count()` or `collect(...)` triggers the pipeline. In SQL, constructing a string containing a query does not send the statement to the database; an `execute` call triggers the query, while cursor fetching may continue retrieving data afterward. In a desired-state system, writing new configuration submits a request; the controller may begin reconciling upon receiving an event, and actual state may reach the target only after multiple steps.

## 2. Eager Evaluation

**Eager evaluation** computes immediately when an expression or value is required under the language's rules. For example, when creating a new list by filtering an existing list, elements are typically checked right away and the resulting list is built before the expression returns.

```java
List<Order> paidOrders = orders.stream()
    .filter(Order::isPaid)
    .toList();

// After the line above, filtering is complete and paidOrders has been created.
int numberOfPaidOrders = paidOrders.size();
```

Here, the terminal operation `toList()` causes the Stream pipeline to run. The result is a materialized list. Reading `paidOrders.size()` simply reads the size of the already-built list; it does not re-filter `orders`.

Eager evaluation has several characteristics:

- Work and errors typically appear near the point where the computation is invoked.
- Results are stored for repeated use without recomputation, assuming the result structure is not unexpectedly mutated.
- Memory may be needed to hold all intermediate or final results.
- Computations that turn out not to be needed later may already have been performed.

Eager evaluation is useful when data is moderate in size, results are reused multiple times, early error detection is desired, or a stable point-in-time snapshot is needed. However, with very large data, materializing the entire result upfront can consume substantial memory and increase latency before the first element is usable.

## 3. Lazy Evaluation

**Lazy evaluation** defers computation until the result—or part of the result—is actually requested. Rather than immediately producing output data, the program may hold an expression, pipeline, iterator, query plan, or thunk (a computation packaged to run later).

Java Stream example:

```java
Stream<Order> paidOrderStream = orders.stream()
    .filter(Order::isPaid)
    .map(order -> enrich(order));

// No elements have been processed merely because the pipeline was created.
List<Order> paidOrders = paidOrderStream.toList();
long count = paidOrders.size();
```

Intermediate operations such as `filter` and `map` are lazy. The pipeline is evaluated only when a terminal operation such as `count`, `collect`, `forEach`, `reduce`, or `toList` is called. Only then does the Stream traverse the source and apply the necessary steps.

Lazy evaluation commonly brings the following benefits:

- Defers or avoids computation if the result is never requested.
- Can process large data element by element rather than holding all intermediate results.
- Can stop early once enough results are found, such as `findFirst`, `findAny`, or `anyMatch`.
- Allows the engine to fuse multiple pipeline steps and optimize order or data flow when semantics permit.

Lazy evaluation also has consequences to keep in mind:

- Errors may surface late, at the time results are consumed.
- Side effects inside processing functions occur only when the pipeline runs; if the pipeline has no terminal operation, those side effects may never happen.
- A data source might change between pipeline creation and consumption, depending on source characteristics and the API contract.
- Re-traversing may recompute or be disallowed, depending on the source and abstraction. Java Stream is one-shot: once a stream has been operated on or closed, it cannot be reused as a fresh stream.

Lazy does not mean non-executing. It means **execution is deferred to a trigger point**. If there is never a demand for the result, the computation may not take place.

## 4. Trigger Timing Is Part of How an API Is Used

A lazy abstraction usually has one or more triggering operations. Depending on the system, this trigger can be:

- Calling a terminal operation on a Java Stream.
- Reading the next element from an iterator or cursor.
- Requesting a value from a future, promise, or lazy property.
- Calling `execute` on a prepared query.
- Calling `solve`, `label`, or requesting a solution from a constraint solver.
- Emitting an event or updating a resource that prompts a controller to reconcile.

Do not assume every API follows the same trigger rules. Some APIs do all work on the first call; some run only enough to return part of the result; some launch a background job and return a handle to track later.

| Milestone | Question to Answer |
|---|---|
| Build specification | Does this step only construct a descriptive structure, or has it already read data? |
| Call API | Does the call perform computation, or just return an object representing the work? |
| Trigger | Which exact operation initiates evaluation? |
| Retrieve results | Are results produced all at once or incrementally? |
| Completion | Does the API report completion synchronously, return a future, or require polling state? |

When designing APIs, make these milestones clear in function names, documentation, and return types. A function named `buildQuery` typically implies constructing a description; `executeQuery` implies starting execution. If a call launches background work, return types such as `Future`, `Promise`, or a job handle help users recognize that the result is not yet ready.

## 5. Java Stream: Lazy Pipelines and Terminal Operations

Java Stream is a classic example of lazy evaluation. Intermediate operations such as `filter`, `map`, `flatMap`, `distinct`, and `sorted` construct the pipeline. Terminal operations such as `collect`, `reduce`, `count`, `forEach`, or `findFirst` trigger source traversal.

```java
Optional<Order> firstLargePaidOrder = orders.stream()
    .filter(Order::isPaid)
    .filter(order -> order.totalAmount() > 1_000_000)
    .findFirst();
```

When `findFirst()` is called, the Stream starts traversing and stops as soon as it finds the first matching element in encounter order. It does not need to process all orders once a match is found. This is an example of **short-circuiting** (evaluation that can stop early).

Non-short-circuiting terminal operations such as `toList()` typically must traverse the whole source to produce the full result. `anyMatch()` can stop as soon as one matching element is found; `allMatch()` can stop as soon as a failing element is found; `noneMatch()` can stop as soon as a matching element is found.

### Example of Unnecessary Intermediate Values

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
```

The pipeline does not have to create one list after `filter` and another after `map`. The runtime can fuse operations while traversing each element and allocate only the final result structure needed. This is one reason lazy pipelines can reduce intermediate allocations.

### Do Not Confuse Laziness with Arbitrary Side-Effect Skipping

```java
Stream<Order> pipeline = orders.stream()
    .peek(order -> audit(order));

// Without a terminal operation, the pipeline is not consumed.
```

Do not rely on `peek` or intermediate functions to perform mandatory side effects. A terminal operation may optimize away evaluating certain steps if the result does not depend on them. Use dedicated APIs with clear intent for writes, messaging, or service calls.

Beyond Streams, Java also illustrates eager vs. deferred argument evaluation through suppliers:

```java
String value1 = optional.orElse(expensiveDefault());
String value2 = optional.orElseGet(() -> expensiveDefault());
```

`orElse` takes an argument evaluated before the method call happens, so `expensiveDefault()` is called even when the Optional has a value. `orElseGet` accepts a `Supplier`; the supplier is invoked only when the Optional is empty. This difference can significantly impact performance and side effects.

## 6. SQL: Query Submission Timing vs. Row Fetching Timing

SQL is a declarative language because a query describes the dataset to retrieve or modify. However, SQL should not be pinned to a single lazy model. In an application using JDBC, the following milestones typically occur:

```java
PreparedStatement statement = connection.prepareStatement(
    "SELECT id, name FROM customers WHERE active = ?"
);
statement.setBoolean(1, true);

ResultSet resultSet = statement.executeQuery(); // Submit and execute query
while (resultSet.next()) {                       // Read each result row
    System.out.println(resultSet.getString("name"));
}
```

`prepareStatement` creates a prepared statement and may allow the DBMS to parse or pre-prepare part of the work. `executeQuery` triggers the query. `ResultSet.next()` requests the next row. Depending on the driver, protocol, and fetch settings, data may be transferred in batches or buffered more extensively in memory. Thus calling `executeQuery` does not necessarily mean the entire result has been downloaded to the application.

On the DBMS side, the optimizer may generate a plan before running; some operators may need to read or sort substantial data before returning the first row, while others can stream rows. For example, filtering and some projections can process row-by-row; `ORDER BY` or a global aggregation may need to process much or all of the input before producing complete results.

The key takeaway is that **a declarative language does not solely dictate when results are materialized**. That timing also depends on the engine, driver, cursor, query shape, and how the application consumes data.

## 7. Logic and Constraints: Demand-Driven Inference, Propagation, and Search

In logic programming, facts and rules may be loaded or compiled beforehand, yet answers are usually sought only when queried. In a Prolog system, the query:

```prolog
?- reachable(a, X).
```

is a request triggering inference to find `X` values satisfying `reachable(a, X)`. The engine may find one answer and wait for the user to ask for the next one (backtracking). Depending on the engine, the search strategy may be demand-driven: expanding only branches relevant to the current query.

For constraint problems, distinguish **posting constraints**, **constraint propagation**, and **solution search**:

1. When posting a constraint, conditions such as `x + y = 10` are added to the model.
2. The solver may propagate immediately to narrow domains and detect conflicts early.
3. When a concrete solution or all solutions are needed, the solver performs search or value assignment (labeling/search).

Some systems run propagation immediately as constraints are posted; others defer part of the work until a solve or labeling command. Therefore, "lazy evaluation" does not mean "zero computation until the end": a solver may eagerly compute domain narrowing and defer combinatorial search until requested.

For example, with `x + y = 10`, `x` in `1..9`, and `y` in `8..9`, the solver can deduce `x` is narrowed to `1..2` before choosing specific values. Only when the search procedure is invoked does it try choices according to a search strategy. If an empty domain arises during propagation, the system can report a conflict without testing every combination.

## 8. DSLs: Distinguishing Building a Description from Interpreting It

A DSL may provide an API or syntax for users to construct a declarative expression. For example, a query builder can build an abstract syntax tree (AST):

```java
Query query = query()
    .from("orders")
    .where(eq("status", "PAID"))
    .select("customer_id", "total_amount");

// Up to here, this may still just be an AST describing the query.
Result result = engine.execute(query);
```

Calling `from`, `where`, and `select` may only construct or extend an AST. `execute` asks the engine to validate, compile, or interpret the AST and fetch results. Another DSL might evaluate immediately on every call. Read the DSL contract to know whether the API is building a description or executing an action.

A DSL can also mix eager and lazy stages. For instance, a parser may parse syntax eagerly but only build a query plan; data reading still waits until `execute` (lazy). A template engine may pre-parse templates yet compute certain field values only at render time. Therefore, inspect each stage of a DSL rather than labeling the entire system with a single word.

## 9. Desired State: Submitting a Request and Triggering a Reconciliation Loop

In a desired-state system, configuration declares the state to achieve. When a user updates the configuration, the system stores the desired state. A controller receives a change event, reconcile schedule, or another signal and compares the current state against the target state.

```mermaid
flowchart TD
    A[User submits desired configuration] --> B[Store desired state]
    B --> C[Event / schedule triggers controller]
    C --> D[Read current state]
    D --> E{Target state satisfied?}
    E -->|Yes| F[Wait for next change]
    E -->|No| G[Perform corrective actions]
    G --> H[Observe result]
    H --> D
```

This is an **asynchronous, convergent coordination** model, sharing a similarity with deferral because full application of the target state happens after the request is accepted. However, it is not identical to lazy expression evaluation. The controller actively executes external operations, may retry, receives new events, and runs periodically even without an explicit call requesting a value.

Important milestones include:

- **Accepted:** the system has received or stored the configuration.
- **Reconcile started:** the controller has begun processing the request.
- **Progressing:** resources are being created or updated.
- **Ready/Converged:** desired-state conditions are satisfied.
- **Failed/Degraded:** an error occurred or the system cannot progress toward the desired state under current conditions.

An API or management UI should distinguish "request accepted" from "state achieved." If it only returns success upon saving configuration, users still need a mechanism to observe convergence status.

## 10. Comparing Evaluation Timing Across Models

| Model | When Building Specification | Main Trigger Point | How Results Are Produced |
|---|---|---|---|
| Eager collection computation | Usually computes immediately upon transformation call | Collection-building call | Produces full result before returning |
| Java Stream | Builds a lazy pipeline | Terminal operation | Traverses source; may short-circuit or run in parallel |
| SQL/JDBC | Prepares statement or query plan | `executeQuery`/`executeUpdate`; then fetch | Engine runs plan; driver receives results per configuration |
| Logic | Loads/compiles facts and rules | Querying a goal | Searches for answers; may yield one solution at a time and backtrack |
| Constraint | Creates variables and posts constraints | Propagation may happen immediately; solve/labeling triggers search | Narrows domains then searches for one or more solutions |
| DSL/query builder | Builds expression or AST | `compile`, `evaluate`, `execute`, or `render` | Interprets or compiles description into results |
| Desired state | Submits and stores target state | Event, schedule, or reconcile loop | Controller incrementally adjusts toward a converged state |

This table shows that eager/lazy is a useful axis of classification, yet insufficient on its own to describe every system. Also ask whether work is synchronous or asynchronous, returns results all at once or incrementally, runs once or repeatedly, and produces side effects.

## 11. Impact on Performance, Errors, and Side Effects

### Memory and Latency

Eager evaluation makes completion timing easier to predict but may require memory for the entire result. Lazy evaluation can reduce memory and yield the first element sooner, though it is not always faster. An operation like `sorted()` needs to inspect all elements to determine order; thus a pipeline with lazy intermediate operations may still require substantial materialization or buffering at a specific stage.

### When Errors Surface

Under eager evaluation, computation errors typically surface at the call creating the result. Under lazy evaluation, errors may surface when an element is requested or when the terminal operation runs. Under asynchronous processing, errors may be delivered via future, promise, callback, or task status. Callers need to know where errors arrive and how resources are released when errors occur.

### Side Effects

If a lazy expression contains functions that send email, write data, or call services, side effects happen only when the expression is evaluated. If evaluated multiple times, side effects may repeat. If the engine short-circuits, some elements or steps may not be processed. Therefore, avoid putting mandatory actions inside transformations that may be deferred, skipped, or re-evaluated.

### Data Changing Over Time

Between building a description and triggering it, source data may change. A query executed later may see a different state; an iterator may reflect changes depending on the collection; a controller always observes the latest state under the system's synchronization mechanism. If a consistent snapshot is needed, use transactions, snapshot isolation, immutable data, or the platform's corresponding mechanism.

## 12. How to Choose the Right Model

Neither eager nor lazy is superior in all cases. Use the following criteria:

| Need | Consideration |
|---|---|
| Small result, used multiple times | Eager evaluation and caching the result can be simple and avoid recomputation. |
| Large or unbounded source | Lazy/streaming enables piece-by-piece processing and bounds memory. |
| Can stop once a result is found | Use short-circuiting APIs like `findFirst`, `anyMatch`, or queries with appropriate limits. |
| Need to detect errors as early as possible | Eager validation or structural checks before deferring work. |
| Long-running or I/O-bound work | Consider asynchronous APIs, cancellation, timeouts, and error reporting. |
| System state must be maintained continuously | Use a reconcile/desired-state model and expose progressing, ready, and failed statuses. |
| Need repeatable, stable results | Clearly define snapshots, caching, memoization, or recomputation rules. |

A solid design often combines multiple approaches. For example, the parser may be eager to report syntax errors immediately, the query plan built upfront, data read lazily via a cursor, and final aggregation completed only once the application consumes all results.

## 13. Testing Execution Timing

Tests should verify not only final values, but also when actions are performed:

1. **Invocation counting:** use a counting helper to confirm a lazy pipeline has not run before the terminal operation and runs the expected number of times when consumed.
2. **Short-circuit testing:** confirm `anyMatch` or `findFirst` does not process elements after sufficient results are found.
3. **Deferred error testing:** create an element that throws an error and verify whether the error surfaces when building the pipeline or when consuming that element.
4. **Mutating source testing:** modify the source between description creation and execution to understand whether the API uses a snapshot or reads new state.
5. **Multiple consumption testing:** determine whether an abstraction can be re-traversed, recomputes, or is single-use.
6. **Side-effect testing:** confirm writes or service calls are not unexpectedly duplicated, skipped, or run out of order.
7. **Asynchronous testing:** distinguish when a request is accepted, when work starts, when it completes, and when errors are published.

In Java Stream, `AtomicInteger` can be used in a test example to observe invocation counts, though such side effects must not serve as pipeline business logic. In SQL, track `execute` time, time-to-first-row fetch, and total read time. In desired-state systems, observe timestamps and status conditions across reconciliation cycles.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Creating a Stream means data has been processed | Intermediate operations only build the pipeline; the terminal operation triggers evaluation. |
| Lazy means not executing | Lazy only defers execution until there is demand or a trigger signal. |
| Eager is always faster because it computes once | Eager may compute unused parts and retain large amounts of data in memory. |
| Lazy always saves memory | Steps like sort or group may require large buffers even in a lazily evaluated pipeline. |
| Submitting configuration successfully means desired state is reached | Submission and convergence are two distinct milestones; observe the controller and actual state. |
| Every API returning an iterator or future has the same execution timing | Each API specifies differently when work starts, how data is fetched, caching, and completion. |
| Any side effect can be placed in a lazy pipeline | Short-circuiting, non-consumption, or re-evaluation can cause side effects to be skipped or repeated. |

## 15. Self-Check Questions

Suppose you have the pipeline:

```java
Stream<String> names = users.stream()
    .filter(User::isActive)
    .map(user -> loadDisplayName(user));

// Some other processing here...
List<String> result = names.limit(10).toList();
```

Ask yourself:

- At what point are `filter` and `map` evaluated?
- How can `limit(10)` reduce the number of elements processed?
- If `loadDisplayName` calls an external service, where do side effects and errors appear?
- If `toList()` or another terminal operation is not called, what happens?
- If the result needs to be used multiple times, should you keep the pipeline or materialize the result into a collection?

Next, compare with an SQL query via JDBC: when is the statement sent to the database, when does the application retrieve the first row, and what determines whether data is buffered or transferred in batches? Finally, for desired state, why does an "accepted configuration" status not prove the system is ready?

By clearly identifying when a specification is created, when the engine is triggered, how results are generated, and when results are consumed, you can much more accurately predict the cost, errors, and side effects of a declarative program. This is an essential skill when working with SQL, Java Stream, logic/constraints, DSLs, and desired-state control systems.
