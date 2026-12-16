# Choosing SQL, Streams, Rule Engines, Solvers, or Direct Code by Requirement

## Objectives

After this lesson, you will be able to:

- Select an execution tool based on data shape, decision type, and operational requirements.
- Distinguish relational queries, collection-processing pipelines, rule inference, constraint solving, and sequential control.
- Evaluate performance, correctness, testability, explainability, and side effects of each option.
- Recognize when to combine multiple approaches within the same system.
- Write a design review stating selection rationale, alternatives, and risks to control.

## 1. Start from Requirements, Not Technology

A delivery dispatch system may need to perform several tasks: retrieve eligible orders, compute display metadata, apply delivery policies, assign orders to vehicles, and finally claim trips and send notifications. These tasks have different shapes. Picking a single tool for all of them can make the model hard to understand or operate.

Declarative programming expresses the data to retrieve, transformations, rules, or desired states. Still, each declarative style has its own sweet spot:

- **SQL** expresses relational datasets to query or update.
- **Java Stream** expresses transformation pipelines over elements in a stream handled by a Java program.
- **Rule engines** evaluate multiple business rules over facts and produce conclusions or events.
- **Constraint/optimization solvers** find assignments for interdependent decisions.
- **Direct control code** expresses step ordering, lifecycles, state, and side effects requiring explicit coordination.

Before choosing, clarify five questions:

1. Where does the data reside: in a database, in application memory, or in a decision model to be constructed?
2. Is the task mainly filtering/aggregating data, transforming individual elements, applying policies, finding a global plan, or orchestrating a workflow?
3. Are conditions independent, or can one choice affect the validity of many other choices?
4. How frequently do rules change, who is responsible for changing them, and who needs to see explanations for outcomes?
5. What guarantees must the system uphold under errors, retries, concurrency, or external writes?

No single technology wins on every criterion. A good decision matches business semantics at an acceptable operational cost.

## 2. When Should You Use SQL?

SQL is typically the first choice when data resides in a relational database and the work primarily involves filtering, joining, grouping, sorting, or set-based updates.

For example, a dispatch service needs orders awaiting delivery in a zone with the earliest promised pickup deadlines:

```sql
SELECT order_id, destination_zone, promised_at, package_weight
FROM delivery_order
WHERE status = 'READY'
  AND destination_zone = :zone
  AND promised_at >= CURRENT_TIMESTAMP
ORDER BY promised_at, order_id;
```

The specification defines the set of rows to retrieve. The database optimizer can select indexes, join orders, access methods, and execution plans using statistics, table structure, and cost estimates.

Parameter syntax like `:zone` depends on the library or driver executing the query. Always bind parameters via the driver API instead of concatenating input strings into SQL.

SQL fits well when:

- Computations map naturally to relational operations.
- Datasets are large and moving everything to the application wastes network or memory.
- You want to leverage database indexes, transactions, and integrity constraints.
- You want to filter and aggregate data close to storage.

Consider alternatives when logic involves complex control steps, external service calls, or finding a solution satisfying global constraints. Cramming a long orchestration algorithm into one massive query hurts testability, observability, and maintainability.

When reviewing SQL, also check:

- Do filter conditions leverage indexes; does the actual query plan fit the data size?
- Does the query return unnecessary columns or rows?
- Do joins multiply rows or alter semantics when `NULL` appears?
- Does transaction isolation meet requirements when multiple workers claim orders concurrently?
- Do batch updates lock too many rows or hold transactions open too long?

In particular, reading an order as `READY` does not mean a worker has claimed it. You need a conditional write or appropriate locking/synchronization so two workers cannot claim the same order.

## 3. When Should You Use Java Stream?

Java Stream fits when data is already in application memory and you need a sequence of operations such as filtering, mapping, sorting, or aggregating.

For example, after loading eligible orders, the application builds a list of order IDs exceeding a weight threshold:

```java
List<String> heavyOrderIds = orders.stream()
    .filter(order -> order.packageWeightKg() >= 10.0)
    .sorted(Comparator.comparing(Order::promisedAt))
    .map(Order::id)
    .toList();
```

Intermediate operations like `filter`, `sorted`, and `map` describe a pipeline. The pipeline generally executes only when a terminal operation like `toList`, `collect`, `count`, or `forEach` is invoked. This allows Stream to fuse processing steps and avoid allocating intermediate collections after each simple step.

`Stream.toList()` was introduced in Java 16. On older Java versions, use `collect(Collectors.toList())` with the appropriate collector import.

Stream fits well when:

- Inputs are already loaded into memory and can be traversed as a stream of elements.
- Transformations are per-element or combine under clear rules.
- You want a concise, readable pipeline easily tested with sample data.

Stream does not replace a database engine. With millions of rows in a database, fetching everything just to `filter` in Java wastes resources and misses SQL optimizations. Push suitable filtering and aggregation down to the database, then use Stream for processing truly belonging in the application layer.

Avoid putting uncontrolled side effects inside pipeline stages:

```java
// Avoid: mutating shared state inside a pipeline.
orders.parallelStream().forEach(order -> sharedTotal.add(order.amount()));
```

With parallel execution, processing order can differ from input order; shared state risks race conditions if accumulators are not thread-safe, or contention if synchronized. Even with `AtomicLong`, updates remain shared side effects that can become bottlenecks. If an aggregation can be expressed via `reduce` or a proper collector, use that combination model and verify operator associativity. Use parallel streams only after measurements show gains outweigh splitting, synchronization, and combining overhead.

When reviewing Streams, check:

- Is the pipeline easier to read than an equivalent loop?
- Is any stream consumed multiple times or reused after closing?
- Do lambdas depend on external mutable variables?
- Is stable ordering required where parallel `forEach` offers no guarantee?
- Can data be processed in batches or streamed from the source instead of holding everything in memory?

## 4. When Should You Use a Rule Engine?

A rule engine fits when business logic comprises many independently changing rules evaluated against a set of facts, and you need to know which rules fired.

For example, delivery priority policies may depend on customer tier, item type, and zone. Pseudocode illustration:

```text
RULE "Prioritize member customers"
WHEN
    order.memberTier = GOLD
    AND order.status = READY
THEN
    emit PriorityDecision(order.id, HIGH)

RULE "Restrict fragile items from standard routes"
WHEN
    order.fragile = true
    AND route.serviceLevel = STANDARD
THEN
    emit RouteRestriction(order.id, route.id)
```

This is illustrative syntax, not runnable code for a specific engine. The idea is that rules inspect input facts and emit conclusions or events. The application then consumes those conclusions to make final decisions.

Rule engines are useful when:

- Rule counts grow and rules have different business owners.
- Rules change frequently with policies or configuration.
- Decisions must be explained via the list of matched rules.
- Multiple conditions can apply simultaneously to a fact or group of facts.

Evaluate carefully when:

- Logic is actually just a few stable `if` branches; adding a rule engine raises deployment and operational overhead.
- Rules have complex precedence, mutual exclusion, or mutual triggering.
- Outcomes depend on activation order, agenda handling, or the engine's conflict-resolution strategy.
- Rules can re-trigger repeatedly and loop when facts are continuously updated.

A rule engine does not automatically make business logic clear. You must define how multiple matching rules are resolved, priorities, loop prevention, ruleset versioning, and decision audit trails. Avoid calling payment services, sending emails, or writing storage from inside rule actions if re-evaluation could repeat side effects. Let the engine emit decisions/events, and let an orchestration layer execute side effects safely.

## 5. When Should You Use a Constraint or Optimization Solver?

Solvers fit when selecting multiple interdependent values. Each individual choice may look valid, yet their combination violates capacity, resource conflicts, deadlines, or cost limits.

For example, assigning orders to delivery vehicles must satisfy:

- Each order is assigned to a compatible vehicle.
- Total order weight on a vehicle does not exceed capacity.
- The vehicle must be permitted to serve that zone.
- Orders with overlapping delivery windows cannot share a vehicle if travel time is insufficient.
- Total travel distance or cost must be minimized.

We can express the idea as a constraint model:

```text
decision vehicle[order] in eligibleVehicles(order)

for each vehicle:
    sum(weight[order] for assigned orders) <= vehicle.capacity

for each conflicting pair of orders:
    assignedVehicle[first] != assignedVehicle[second]
    OR deliveryWindowsDoNotOverlap(first, second)

minimize totalTravelCost(assignments)
```

This is pseudocode conveying model structure; `deliveryWindowsDoNotOverlap` must be defined using actual timestamps and travel times. The solver searches for assignments satisfying constraints and optimizes the objective if present.

Solvers fit well when:

- Many decision variables interact.
- You need a feasible solution or an optimal one under an objective function.
- Writing exhaustive search or nested `if`s would be hard to maintain and prove correct.
- Business rules map cleanly to variables, domains, and checkable constraints.

Be cautious when variable counts and constraint structure make solve times unpredictable. Many combinatorial optimization problems grow steeply in difficulty with input size. Set time limits, track solver status, and define a policy when only a feasible—not proven optimal—solution is found.

Clearly distinguish outcomes:

- **Feasible:** at least one solution satisfying constraints was found.
- **Optimal:** a solution was found and proven to achieve the model's optimal objective.
- **Infeasible/unsatisfiable:** the solver proved no solution exists.
- **Unknown/timeout:** no conclusion reached within the run budget; never interpret this as no solution exists.

If the business accepts near-optimal solutions, document time budgets, acceptable solution quality, and how the application handles unconfirmed optimality. Never silently drop a hard constraint just to get a faster answer.

## 6. When Should You Use Direct Control Code?

Direct code fits when work requires explicit step ordering, state management, error handling, external service calls, or coordinating side effects.

For instance, once a vehicle assignment decision exists, claiming the trip must check current state and record the change atomically:

```java
transaction.execute(() -> {
    boolean claimed = orderRepository.claimIfReady(orderId, vehicleId);
    if (!claimed) {
        throw new OrderAlreadyClaimedException(orderId);
    }

    outboxRepository.append(
        new DeliveryAssignedEvent(orderId, vehicleId)
    );
});
```

This illustrates a transaction performing a conditional update and writing an outbox event. Another worker reads the outbox to send notifications or publish events. Exact details depend on the database and transaction library.

Direct code fits well when:

- Step sequence is a core part of the business contract.
- Retries, timeouts, compensation, locking, transactions, or multi-service coordination are required.
- The algorithm mutates state over time or depends on external interactions.
- A declarative model would obscure control flow or complicate debugging.

Do not rewrite a simple set query as a row-by-row loop if the database handles it better. Equally, do not hand-roll a complex constraint solver out of deeply nested branches when a solver fits. Direct code is the right choice when control flow itself is what needs to be expressed.

When reviewing direct code, check state before and after each step, idempotency on retry, transaction boundaries, mid-flight failure recovery, and prevention of duplicate events. When an external operation cannot share a database transaction, use an appropriate coordination protocol such as outbox/inbox or compensation.

## 7. Comparison Table for Reviews

| Criterion | SQL | Java Stream | Rule Engine | Solver | Direct Code |
|---|---|---|---|---|---|
| Natural unit | Relational row sets | Pipeline elements | Facts and rules | Variables, domains, constraints | Execution steps and state |
| Typical runtime | Database engine | JVM | Rule engine | Constraint/optimization engine | Application runtime |
| Strongest fit | Filtering, joining, grouping, set updates | In-memory transforms and aggregations | Applying many policies | Finding feasible/optimal assignments | Orchestration and side effects |
| Typical optimization | Indexes, join order, query plans | Pipelines, collectors, optional parallelism | Fact indexing, agendas, matching | Propagation, search, heuristics | Programmer-chosen algorithms and data structures |
| Explainability | Query and source data; plans aid tuning | Pipeline stages and inputs | Can record fired rules | Can provide solutions, objectives, status | Application-designed traces/logs |
| Common risks | Poor queries, locks, isolation issues | Memory, stream side effects, parallelism | Rule conflicts/loops, opaque agendas | Solve time, flawed models, timeouts | Complex branching, retries, state bugs |
| Operational cost | Schemas, indexes, transactions | JVM and pipeline management | Ruleset management, versions, agendas | Solver resources, run limits | Code, observability, process recovery |

This table reflects general tendencies. Specific libraries or engines may behave differently; measure and inspect implementation docs before committing to performance or explainability claims.

## 8. Choosing by Problem Shape

Use this question sequence as an initial filter:

```text
                         Task to solve
                               |
               Relational data to query/aggregate?
                    / Yes             \ No
                  SQL                  |
                         In-memory collection to transform?
                              / Yes          \ No
                            Stream            |
                        Many independent, frequently changing policies?
                              / Yes          \ No
                         Rule engine          |
                    Many coupled choices needing a plan?
                              / Yes          \ No
                           Solver         Direct code
```

This diagram is a guide, not a rigid mutually exclusive decision tree. Real systems frequently traverse multiple branches. For instance, SQL loads candidate orders, Stream normalizes attributes in memory, a rule engine evaluates policies, a solver assigns vehicles, and orchestration code records outcomes.

When a task can be done two ways, compare end-to-end total cost. A Stream filter looks short, yet pulling millions of rows over the network makes SQL vastly superior. Conditions can be written as `if`s, yet if policies are updated by multiple teams and every decision must be explained, a rule engine pays off. Conversely, for a few stable conditions, a clearly named Java method is easier to maintain.

## 9. A Hybrid Design for a Delivery Service

Suppose the service has four requirements:

1. Find ready orders by zone and deadline.
2. Evaluate priority and service restrictions by policy.
3. Assign orders to vehicles by capacity, zone, and time window.
4. Claim trips, emit events, and notify users.

A possible division of responsibilities:

| Step | Suggested Tool | Rationale |
|---|---|---|
| Fetch candidate orders | SQL | Filter by status, zone, and deadline close to source data |
| Normalize or aggregate loaded attributes | Java Stream | Pipeline over in-memory orders |
| Evaluate priority policies | Rule engine | Multiple changing rules needing audit trails |
| Assign vehicles and check conflicts | Solver | Decisions jointly depend on capacity and time |
| Claim trips, write outbox, coordinate retries | Direct code | Requires transactions, state checks, and side-effect control |

Boundaries between these steps require explicit data contracts. For example, the rule engine emits `PriorityDecision`, the solver takes orders with attributes and constraints and returns `VehicleAssignment`, and the orchestration layer verifies results against current state before committing. If another worker already claimed an order, the system excludes or re-solves the conflicting subset under defined policy.

Crucially, never assume a step's output remains valid indefinitely after that step finishes. Data can change between querying, rule evaluation, solving, and committing. Define snapshot cutoffs, policy versions, solution validity windows, and handling when final verification fails.

## 10. Evaluating Performance and Operational Cost

Never decide solely from line count or microbenchmarks. Define representative load and measure at real boundaries.

### Performance

- For SQL: measure query latency, rows read, rows returned, execution plans, index usage, and lock hold times.
- For Stream: measure item counts, allocations, boxing/unboxing, sorting cost, and actual parallel gains.
- For rule engines: measure fact loading time, rule matches, activations, agenda size, and tracing overhead.
- For solvers: measure time to feasible solution, time to prove optimality, memory, model size, timeout rates, and objective quality.
- For direct code: measure per-step latency, service call counts, lock contention, retries, and failure recovery time.

### Modifiability and Operations

Include deployment, training, observability, debugging, upgrades, versioning, and incident response costs. A dedicated engine can make rules flexible while introducing a new runtime, data model, release pipeline, and skill requirement.

Ask who may change rules, who approves changes, whether changes require app deployments, and how rollbacks work. Without clear answers, configurability brings severe operational risk.

## 11. Testing Correctness by Tool

Each approach needs tests matched to its semantics:

| Tool | Core Testing Focus |
|---|---|
| SQL | Edge-case data, `NULL`s, duplicate joins, concurrent transactions, and query plans on representative data |
| Java Stream | Empty inputs, single items, duplicates, ordering, aggregations, and parallel safety if enabled |
| Rule engine | Individual rules, multi-rule matches, priorities, conflicting rules, repeated firing, rule versions, and explanation traces |
| Solver | Valid solutions, infeasible problems, edge cases, objective accuracy, timeouts, and independent solution validation |
| Direct code | State transitions, mid-flight failures, retries, idempotency, timeouts, transactions, and duplicate side effects |

For critical decisions, build an independent validator from the business contract. For instance, after the solver assigns vehicles, a separate validator verifies capacities, zones, and time conflicts. The validator must not simply re-call the solver's internal functions or expressions, as that repeats the exact same modeling bugs.

When two implementations of the same rule exist, use differential testing: run identical data through both, compare outputs, and analyze diffs. This helps when migrating from `if` statements to a rule engine or pushing filters from Stream down to SQL. Pre-define acceptable differences, such as unspecified row ordering when SQL omits `ORDER BY`.

## 12. Design Review Template

A useful review records decisions and evidence so future teams can re-evaluate when load, business needs, or org structure change.

```text
Requirement:
  What task must be solved and what defines correctness?

Input characteristics:
  Data sources, size, rate of change, lag, and consistency.

Choice:
  SQL / Stream / Rule Engine / Solver / Direct Code / Hybrid.

Rationale:
  How does the tool match the computation shape and semantics?

Alternatives:
  What else could be used and why was it rejected?

Optimization and limits:
  Workload size, time budgets, memory, timeouts, and alert thresholds.

Side effects:
  Where data is written, transactions, retries, idempotency, and error handling.

Testing:
  Edge cases, conflict cases, representative data, and independent validators.

Observability and explainability:
  Logs, metrics, traces, policy versions, and decision rationale.

Revisit triggers:
  When will load, rule counts, or business needs outgrow the current choice?
```

For example, if picking a solver for vehicle routing, document solve time limits, max orders per batch, `unknown` handling, post-solve validators, and policy when orders are claimed before commit. If picking a rule engine, specify multi-match resolution, ruleset versioning, and duplicate side-effect prevention.

## 13. Signs a Design Needs Re-Evaluation

- SQL returns too much data for the application to filter again; push suitable predicates down to the database.
- Streams contain multiple external state updates; separate pure calculations from side-effect execution.
- A rule engine holds only a handful of rarely changing conditions; compare engine cost against a simple policy module.
- A rule engine has mutually triggering rules without priority policies or loop limits; clarify execution semantics.
- A solver frequently times out or is used for independent choices; review the model and whether a solver is truly needed.
- The solver returns solutions that the application commits without re-checking; add a validator and handle resource contention.
- Direct code has deeply nested branches searching for a global combination; consider a constraint model.
- Every policy change requires editing multiple places; centralize rules and assign ownership.

## 14. Applied Exercises

### Exercise 1 — Pick the Tool for Each Step

A service must:

1. Fetch the 500 newest orders per zone from the database.
2. Normalize recipient names and build display labels from those 500 orders.
3. Apply 30 priority rules modified monthly by operations.
4. Assign the 500 orders to vehicles by capacity and time windows.
5. Claim trips and send notifications.

Choose a tool for each step, give rationale, and specify data contracts between steps. A sound approach may combine SQL, Stream, a rule engine, a solver, and orchestration code. Explain what conditions would make you change your choices.

### Exercise 2 — Identify Risks

A team implements `parallelStream().forEach(...)` to simultaneously sum totals and update a shared balance. List at least three risks and propose how to separate calculation from side effects.

### Exercise 3 — Interpret Solver Outcomes

A solver returns `unknown` when its 2-second limit expires without finding a solution. A team member concludes this batch of orders cannot be assigned to vehicles. Explain why that conclusion is unfounded and suggest next metrics or actions.

### Exercise 4 — Review a Rule Engine

Two rules match the same order: one raises priority, the other restricts delivery routes. Identify what must be known about the agenda, firing order, conclusion combination, and conflict testing. Propose an output structure enabling the application to log decision rationale without sending notifications during rule evaluation.

## Conclusion

SQL fits relational data and set-based operations; Java Stream fits pipelines over in-memory data; rule engines fit evolving policies requiring matched-rule auditability; solvers fit decisions with coupled constraints; direct code fits orchestration, state, and side effects. In real systems, combine them across clear contract boundaries, validate outcomes before committing, and revisit choices using actual load metrics and business requirements.
