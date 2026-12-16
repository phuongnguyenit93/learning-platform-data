# What the Author Decides vs. What Is Delegated to the Execution System

Declarative programming starts by describing the desired result, the rules that must be satisfied, or the desired state. The author decides **the meaning of the requirement**; the execution system decides **how to fulfill the requirement** among the ways that preserve that meaning. This is the core division of responsibility in declarative programming.

This division does not mean the author merely states a vague wish and leaves the machine to guess. The author still must determine which data is considered, which conditions must be true, how a valid result is defined, which ordering is meaningful, and which side effects are permitted. Once those points are clear, the execution system can choose the data access plan, traversal strategy, execution schedule, degree of parallelism, or state convergence approach.

## 1. Two Layers of Decisions

We can distinguish two questions:

- **What do we want to be true?** This belongs to the author: results, rules, constraints, dependency relationships, and observable guarantees.
- **How do we achieve it?** This usually belongs to the execution system: plans, specific algorithms, operation ordering that does not affect semantics, resource allocation, and execution mechanisms.

| Concern | Author Decides | Execution System Decides |
|---|---|---|
| Meaning | Input data, conditions, results, and business rules | How to represent and process those requirements |
| Relations | Which records relate, which task depends on which task | How to organize joins, dependency graphs, or schedules |
| Ordering | Which ordering changes the result or observable behavior | Actual ordering when multiple equivalent options exist |
| Resources | Limits, performance targets, and operational requirements | Choosing access paths, execution structures, and work partitioning |
| State and errors | Desired state, validity conditions, error policies, and side effects | Retry mechanisms, synchronization, scheduling, and updates to satisfy the contract |

The critical boundary is that **the execution system's freedom of choice exists only where semantics permit**. If the author requests the result sorted in ascending order, the execution system must guarantee that order. If no order is requested and order is not part of the contract, the execution system may choose a more convenient way to return results.

Declarative programming thus shifts focus from directing each step to defining a contract. Program quality heavily depends on the clarity and completeness of that contract.

## 2. What Does the Author Need to Decide?

### 2.1. Defining Observable Results

Describe results using verifiable conditions. For instance, "retrieve paid orders, calculate revenue per customer, and keep only customers with revenue of at least ten million VND" is clearer than "process the order list".

A sufficiently clear requirement typically answers:

- What is the scope of input data?
- Which conditions define a valid element?
- Which fields or states does the result contain?
- Are there grouping, deduplication, or priority rules?
- What must the result guarantee when data is missing, duplicated, or invalid?

The execution system cannot infer an unexpressed business rule on its own. For example, if two records share a timestamp, choosing which record comes first is a business decision; a sorting algorithm cannot invent that rule by itself.

### 2.2. Declaring Constraints and Relations

The author must state the conditions every valid result has to satisfy. For data queries, these may be filter conditions, joins, and grouping conditions. For constraint problems, they may be value domains, exclusion conditions, and optimization objectives. For desired-state configurations, they may be replica counts, versions, or access policies.

Dependencies must also be described. If a packaging task may only run after tests pass, that relation is part of the requirement. If two tasks are independent, the author generally does not need to force them into a fixed execution sequence.

### 2.3. Specifying Order When Order Matters

Not every order is an implementation detail. Three cases must be distinguished:

1. **Order is part of the result.** For example, the list must be sorted newest first.
2. **Order is part of a business rule.** For example, apply discount before calculating tax, if pricing rules require it.
3. **Order is merely an implementation strategy.** For example, which table to read first in a join when the final result does not change.

The author must declare the first two cases. For the third case, it can be left for the execution system to choose. Accidentally relying on an unguaranteed order is a common design mistake.

### 2.4. Defining Side Effects and Operational Guarantees

Reading data, computing, and mutating state carry different levels of risk. The author needs to clarify which operations only produce results and which operations write data, send messages, call external services, or make changes that are hard to undo.

Decisions such as transaction boundaries, idempotency, retry policies, conflict handling, and consistency levels usually must be stated explicitly in the design. The execution system may provide mechanisms to carry them out, yet it cannot decide on behalf of the business when multiple policies could all be valid.

## 3. What Is the Execution System Permitted to Decide?

Once the contract is clear enough, the execution system can choose many details:

- **Execution plan:** choosing specific operations or algorithms to produce the result.
- **Data access path:** using indexes, scanning data, caching, or appropriate data combination strategies.
- **Schedule and parallelism:** partitioning work, allocating threads or resources, and scheduling independent tasks.
- **Traversal and evaluation strategy:** deferring computation, evaluating partially, or reorganizing operations when semantics permit.
- **Convergence mechanism:** comparing current state against desired state, then creating or updating resources to shrink the difference.

This degree of freedom depends on the technology. An SQL query optimizer can substantially change physical plans. Java Stream provides pipelines and lazy evaluation; when using parallel processing, the library and runtime handle partitioning and coordinating work. A constraint solver searches for solutions according to the declared model. A desired-state controller continuously observes and adjusts actual state.

One should not assume every DSL shares the same degree of freedom. A DSL may declare relations and objectives, or it may simply be an alternative syntax for writing a sequence of commands. One must understand the semantics and contract of the specific engine.

## 4. The Same Division Across Common Models

### 4.1. SQL: Describing the Result Set, Letting the Database Choose the Plan

For example, a requirement to calculate revenue by customer for paid orders:

~~~sql
SELECT
    customer_id,
    SUM(amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 10000000
ORDER BY revenue DESC;
~~~

The author decides:

- Only consider orders with **status = 'PAID'**.
- Group by **customer_id**.
- Sum **amount** and filter groups by the revenue threshold.
- Return results ordered by descending revenue.

The database decides how to execute: full table scan or index scan, choosing table join order if joins exist, using hash aggregation or sort aggregation, and when to sort results. Multiple physical plans can produce the exact same result set.

**ORDER BY** is an important part of the contract: if omitted, the application must not assume rows will always appear in a stable order. When needing to understand the database's choice, the plan can be inspected with **EXPLAIN** or an equivalent tool. Plans help evaluate performance; normally an application should not be written to depend on a fixed physical plan unless that is an explicit requirement.

SQL also allows mutating data. With **UPDATE**, **INSERT**, or **DELETE**, the author must specify the exact scope of affected records and required transaction guarantees. Using declarative syntax does not make side effects disappear.

### 4.2. Java Stream: Describing an Element-Processing Pipeline

~~~java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .filter(Objects::nonNull)
    .distinct()
    .sorted()
    .toList();
~~~

The pipeline above describes conditions and transformations: keep paid orders, extract customer names, drop **null** values, deduplicate, and sort. The author defines the meaning of the operations and the result to obtain.

Intermediate operations like **filter** and **map** usually do not run immediately. Evaluation happens when a terminal operation like **toList()** is present. Traversal mechanics and evaluation timing belong to Stream's engine. If switching to **parallelStream()** or calling **parallel()**, work can be split across multiple threads; processing functions should then avoid shared state prone to contention.

One should not rely on lambda invocation order or side effects inside lambdas to control workflow. For instance, incrementing a shared counter inside **map** can produce wrong or unpredictable results when the pipeline runs in parallel. If element order is needed, use a data source and operations with matching ordering guarantees; **forEachOrdered** can be used when processing order must be preserved at the terminal step, though it may also limit parallelism.

Stream is declarative in how pipelines are described, yet it is not a general optimizer free to rewrite every operation arbitrarily. The author still needs to understand the characteristics of each operation and the data source's contract.

### 4.3. Logic and Constraints: Describing Conditions to Find Solutions

Suppose three tasks A, B, and C must be scheduled into three time slots, one task per slot, and A must happen before C. The constraint model can be described in pseudocode:

~~~text
slot(A) in {1, 2, 3}
slot(B) in {1, 2, 3}
slot(C) in {1, 2, 3}

all_different(slot(A), slot(B), slot(C))
slot(A) < slot(C)

solve satisfy
~~~

The author defines value domains and valid conditions. The solver finds a value assignment satisfying the conditions. The author does not need to list step-by-step trials of slots for A, then B, then C.

If multiple solutions exist, asking to find an arbitrary solution does not imply there is a unique solution or that the same solution will always be returned on every run. If the best solution is needed, an objective function must be declared, such as minimizing total wait time. If deterministic output is required, tie-breaking criteria or additional guarantees must be specified. The solver is responsible for searching; the author is responsible for defining what constitutes a valid solution and what constitutes the best one.

### 4.4. DSLs and Desired-State Configuration: Describing Relations or Target State

A DSL (domain-specific language) provides a language close to a business domain. For example, a build DSL may declare:

~~~text
task test depends_on compile
task package depends_on test
task publish depends_on package
~~~

The author specifies the dependency graph. The engine can run independent tasks concurrently and pick a suitable execution schedule, provided dependency relations are respected. If the DSL instead requires sequentially calling **run_compile()**, **run_test()**, and **run_package()**, it may carry imperative semantics even if the syntax looks like configuration.

With desired state, the author describes the target state. The example below requests a Kubernetes Deployment with three replicas:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: example/api:v2
~~~

The author specifies the resource name, replica count, labels, and image version. Components in the control plane schedule, create, or replace Pods and continue comparing actual state against the desired configuration. The author does not need to issue commands to create the first Pod, then the second, then the third.

Actual state may not reach target state immediately after applying the configuration. Controllers take time to converge; resources may not be ready or an update may fail. Therefore, operational applications should observe readiness status, rollout progress, and errors rather than treating successful configuration submission as proof the system has reached the desired state.

## 5. How to Draw Boundaries in a Design

The following process can be used when designing a query, pipeline, constraint model, or configuration:

1. **Write the desired result using verifiable conditions.** Clarify inputs, outputs, and business rules.
2. **List mandatory constraints.** Specify filter conditions, dependencies, limits, edge cases, and optimization criteria.
3. **Mark meaningful ordering.** Require ordering only when it affects the result or observable behavior.
4. **Identify side effects and error policies.** State where data is written, transaction boundaries, retry handling, conflicts, and repeated operations.
5. **Verify the contract and execution behavior.** Test results or solutions, then use query plans, logs, traces, and operational metrics to evaluate performance, stability, and convergence.

Each kind of engine has different verification methods:

| Model | Checking Meaning | Checking Execution Strategy |
|---|---|---|
| SQL | Row set, values, groups, ordering, and transaction behavior | **EXPLAIN**, indexes, query latency, and resource usage |
| Java Stream | Pipeline output, boundary elements, and correctness under parallel execution | Timing, memory, thread contention, and data source characteristics |
| Logic/constraint | Whether solutions satisfy all constraints and objectives | Solve time, solution count, search limits, and behavior when unsatisfiable |
| DSL/build graph | Dependency relations and output of each task | Schedule, parallelism, caching, and failed-task handling |
| Desired state | Target configuration and readiness conditions | Convergence progress, rollout, events, error states, and recoverability |

Good testing separates **semantic correctness** from **meeting operational requirements**. A query may return the right result yet run too slowly. A controller may accept a valid configuration yet fail to converge due to lack of resources. A pipeline may pass sequentially yet fail in parallel because a handler has side effects. Both aspects must be evaluated.

## 6. Common Mistakes When Dividing Responsibility

- **Underspecified conditions:** The author omits how to handle missing values, duplicate data, or ties. The engine falls back to its defaults, which may differ from business expectations.
- **Implicit ordering assumptions:** The program relies on SQL row order, collection iteration order, or task completion order even though the contract does not guarantee it.
- **Putting side effects into declarative expressions:** Lambdas mutating shared variables, computation functions writing data, or rules with order-dependent behavior make outcomes hard to control.
- **Over-constraining:** Forcing independent tasks to run sequentially or demanding a specific physical plan without business justification sacrifices optimization opportunities.
- **Confusing target state with current state:** Submitting a desired configuration does not mean resources are ready; convergence must be tracked.
- **Delegating business decisions to the engine:** Choosing the winning record on conflict, selecting the best solution, or deciding whether to retry an unsafe operation are policies that must be designed explicitly.

When a workflow requires strict ordering, multiple side-effecting steps, or decisions depending on the outcome of the prior step, an imperative orchestration layer may fit better. For example, an SQL query can declare the set of invoices to charge, while calling the payment gateway needs an explicit workflow covering idempotency keys, transactions, timeouts, and retries. Declarative code can determine *what work needs to be done* while orchestration code controls *how side effects are executed*.

## 7. Guiding Principle to Remember

The author owns meaning: results, rules, constraints, meaningful ordering, and side-effect policies. The execution system owns strategy: plans, schedules, work partitioning, and mechanisms to achieve that state.

A good declarative design gives the execution system enough information so it does not have to guess the business rules, while leaving enough room for the engine to pick an efficient execution approach. Whenever you need to control a detail, determine clearly whether that detail affects correctness, observability, or operational requirements, or is merely a habit of implementation style.
