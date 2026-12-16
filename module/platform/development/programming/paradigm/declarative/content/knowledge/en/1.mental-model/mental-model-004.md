# Core Components: Specification, Data, Execution Engine, and Result

In **Declarative Programming**, the author describes the result, rules, or state to be achieved. The execution engine (engine) decides how to turn that description into a concrete outcome. Therefore, to understand a declarative program, we should look at four components: **specification**, **data**, **execution engine**, and **result**.

These four components form a mental model; they do not necessarily correspond to four separate files or four separate processes. In SQL, they can appear together within a single query and database management system. In Java Stream, they reside in the data source, the operation pipeline, the Stream library, and the resulting collection. With desired-state configuration, the specification describes the target state, the current state supplies the data to compare against, the controller performs convergence, and the system cluster is the resulting state.

```mermaid
flowchart LR
    S[Specification<br/>What to achieve] --> E[Execution Engine<br/>Interpret, plan, execute]
    D[Data<br/>Inputs and current state] --> E
    E --> R[Result<br/>New value or state]
    R -. verify against requirement .-> S
```

## 1. Specification: Describing What to Achieve

The **specification** is the part that expresses the program's requirements. It answers questions such as:

- Which records need to be retrieved?
- Which conditions must always hold true?
- How should the data be transformed or aggregated?
- What state does the system need to reach?

A specification can be an SQL query, a chain of operations on a Java Stream, a set of logic rules, constraint expressions, a DSL (domain-specific language), or a configuration file describing a desired state.

For example, the requirement "calculate total revenue per customer from paid orders, then keep only customers with total revenue above one million" describes what must be present in the result. The specification does not need to dictate which loop to traverse orders with, which intermediate data structure to use, or how many threads to split the work across.

A good specification needs to be clear enough for the engine to interpret without guessing intent. Details that affect correctness must be stated explicitly: filter conditions, grouping, units of measurement, missing-value handling, rounding rules, output order if order matters, and edge-case handling.

The specification also defines the **semantics** of the requirement. For instance, in SQL, a query without `ORDER BY` makes no guarantee about row ordering. If users require a list sorted by descending revenue, that order must be written as part of the query. If two customers have the same revenue and their relative order matters, a tie-breaking criterion must be added for deterministic results.

## 2. Data: What the Specification Applies To

**Data** is the input information the engine uses to evaluate or execute the specification. Data can be:

- Rows in database tables.
- Lists of objects in memory.
- Events, messages, or records read from an external source.
- Events and the current state of a system that needs adjustment.
- Base facts that a logic engine uses for inference.

Data usually comes with structure or a schema: field names, data types, relationships, and valid bounds. The specification references that structure. For instance, the condition `status = 'PAID'` only makes sense when the data has a `status` field with matching value conventions.

Specification and data play different roles. The specification states the rules to apply; data provides the values against which the rules are evaluated. The same specification run against two different datasets can produce two different results. Conversely, the same dataset can be used by multiple specifications to answer different questions.

This boundary is sometimes not physically separated into two distinct places. A configuration file may contain both desired parameters and resource identifiers; a query may embed literal filter values directly. What matters is distinguishing them semantically: which part states the requirement, and which part is the information requested for processing.

Data quality directly affects the outcome. Duplicate records, wrong types, missing fields, stale data, or inconsistent data can cause a correct specification to still produce results that violate expectations. Thus, schema, completeness, validity, freshness, and data provenance must be examined alongside the specification.

## 3. Execution Engine: Interpreting and Deciding How to Execute

The **execution engine (engine)** is the component that understands the specification, combines it with data, and performs the necessary work. Depending on the technology, the engine can be a database management system, a pipeline execution library, a logic inference engine, a DSL interpreter, or a controller orchestrating system state.

An engine typically performs several tasks:

1. **Parsing and validation:** verifying syntax, field names, data types, and conditions the specification must meet.
2. **Planning:** translating the specification into an executable plan.
3. **Optimization:** choosing an appropriate execution strategy based on data, indexes, resources, estimated cost, or parallelism opportunities.
4. **Execution or orchestration:** reading data, computing, inferring, invoking needed operations, or adjusting system state.
5. **Returning results and operational telemetry:** providing output values, new state, errors, metrics, or execution traces depending on the engine.

This is why two declarative programs with the same meaning can be executed in different ways. A database management system can choose a full table scan, use an index, or reorder certain operations if doing so still preserves query semantics. The author states what to retrieve; the optimizer selects a plan suited to current data and resources.

Optimization opportunities depend on how the specification is written and the semantic guarantees the engine can rely on. Pure functions, side-effect-free expressions, and associative transformations generally create more opportunities for optimization or parallel execution. Conversely, order-dependent operations, reading/writing shared state, or calling external services can limit reordering or work partitioning.

The engine is also tied to concrete operational details: version, configuration, resource limits, scheduling strategy, error handling, and consistency levels. Hence, the same specification does not automatically guarantee identical performance or behavior across every engine. One must understand the guarantees provided by the engine in use.

## 4. Result: Value Produced or State Achieved

The **result** is what the engine produces after applying the specification to the data. The form of the result depends on the problem:

- A set of rows or an aggregated value from an SQL query.
- A collection, object, or computed value from a Java Stream.
- One or more solutions, or a true/false conclusion from a logic engine.
- A plan, validated configuration, or evaluated expression from a DSL.
- Resource state that has converged to the desired state in an orchestration system.

Results must be evaluated against the specification's meaning. A program running without errors only proves the engine carried out some work; it does not prove the result meets business requirements. We must check the result against defined conditions, invariants, or expected output examples.

For data-reading queries, the result is typically the returned data. For desired-state configurations, the result can be changes in the external world: creating resources, updating configurations, or restarting a component. Some engines continue observing the system and readjust when actual state drifts from target state. In such cases, the result does not necessarily appear the moment the specification is submitted; it may be reached after a convergence period.

## 5. Viewing the Four Components Across Technologies

| Technology | Specification | Data | Execution Engine | Result |
|---|---|---|---|---|
| SQL | Query, filter conditions, grouping, joins, and ordering | Relevant tables, rows, schema, and indexes | Database management system, parser, optimizer, and executor | Queried row set or value |
| Java Stream | Pipeline of `filter`, `map`, `groupingBy`, `reduce`... | Collection, array, or Stream source | Stream API and Java runtime | Collection, aggregated value, or terminal pipeline action |
| Logic/constraint | Facts, rules, and constraints | Facts, value domains, and states to consider | Inference engine or constraint solver | Conclusion, solution set, or satisfying assignment |
| DSL/desired-state config | Resources and desired properties | Current state alongside environment information | Interpreter, controller, or orchestration system | Evaluated value or adjusted actual state |

This table helps highlight a commonality despite different syntax and operational mechanics: a specification must always be interpreted within a data context by an engine, and we need to define what result proves the requirement has been met.

## 6. Example 1: SQL Query

Suppose there is an `orders` table with columns `customer_id`, `total_amount`, and `status`. The requirement is to calculate the total amount of paid orders per customer, then keep only customers with a total above one million.

```sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000;
```

In this example:

- **Specification:** `WHERE` identifies qualifying orders; `GROUP BY` defines grouping by customer; `SUM` computes the total; `HAVING` filters groups by total revenue.
- **Data:** rows in `orders`, data types of each column, and the convention that `PAID` represents a paid order.
- **Execution engine:** the database management system parses the query, plans it, possibly uses an index or chooses an appropriate scan and grouping method, and executes the plan.
- **Result:** each row represents a qualifying customer along with their corresponding total amount.

We do not instruct the engine on what order to read the table or which grouping algorithm to use. If output ordering is required, `ORDER BY` must be added, such as `ORDER BY revenue DESC, customer_id`. If `total_amount` can be `NULL`, aggregation rules must be understood and a decision made on whether missing data requires special handling.

## 7. Example 2: Java Stream Pipeline

Given an in-memory list of orders, computing totals per customer can be expressed with Stream:

```java
Map<String, Long> revenueByCustomer = orders.stream()
    .filter(Order::isPaid)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.summingLong(Order::totalAmount)
    ));

List<Map.Entry<String, Long>> result = revenueByCustomer.entrySet().stream()
    .filter(entry -> entry.getValue() > 1_000_000L)
    .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
    .collect(Collectors.toList());
```

Here, `orders` is the data; filtering, grouping, summing, subsequent filtering, and sorting form the pipeline specification; the Stream API along with the Java runtime is the execution engine; `result` is the resulting list.

Stream intermediate operations are generally evaluated lazily: the pipeline only describes transformations, while a terminal operation like `collect` triggers traversal and computation. This lets the library coordinate steps during processing. However, Java Stream does not automatically make all code declarative. If passed functions have side effects, depend on shared state, or rely on unguaranteed ordering, results can be unpredictable, especially when using parallel processing.

## 8. Example 3: Logic Rules and Constraints

In a rule system, we can describe the conditions under which a person qualifies:

```prolog
eligible(Person) :-
    active(Person),
    age(Person, Years),
    Years >= 18,
    not suspended(Person).
```

Facts such as `active(alex)` and `age(alex, 21)` are data. The rule `eligible(Person)` is the specification. When the engine is asked to check `eligible(alex)`, the inference engine attempts to match the facts against the conditions in the rule. The result may be a `true`/`false` conclusion; in a general query, the engine can return multiple `Person` values satisfying the rule.

In a constraint problem, the specification typically states value domains and conditions to satisfy, such as `x + y = 10`, `x > 0`, `y > 0`. The solver finds one or more suitable value assignments. The author describes the valid solution set, while the concrete search strategy belongs to the solver. If there are multiple solutions and an optimal one is needed, the specification needs an additional objective function or selection rule.

## 9. Example 4: Desired-State Configuration

A deployment configuration can describe that an application needs three running replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:1.0
```

The `spec` section describes the desired state. The current state of the cluster, resource info, and Pod statuses are the data the orchestration system must observe. The controller is part of the execution engine: it compares current state against target state and creates, deletes, or adjusts resources to reduce the gap. The desired result is a Deployment with three replicas matching the configuration.

This example shows that a declarative result can be **system state**, not merely a returned value. Controllers typically run repeatedly to keep converging when errors happen or actual state changes. Therefore, convergence time, retry capability, idempotency, and side effects of adjustment actions must be considered.

## 10. How to Inspect a Declarative Model

When reading or designing a declarative program, answer these four questions in order:

1. **What does the specification say?** Rewrite the requirement in plain language; identify conditions, invariants, meaningful ordering, and edge cases.
2. **Where does the data come from and is it trustworthy?** Check schema, types, missing values, duplicate data, freshness, and access permissions.
3. **What does the engine guarantee?** Learn how the engine interprets the specification, optimizes, handles errors, runs in parallel, and manages side effects.
4. **What result proves the requirement is right?** Define the output or target state, then verify it with examples, invariants, or acceptance criteria.

Several useful testing approaches:

- **Example-based testing:** prepare small inputs with known expected outputs and compare actual outputs.
- **Invariant testing:** check properties that must always hold, such as total revenue counting only paid orders or every resource after convergence having required configuration.
- **Edge-case testing:** try empty data, `NULL` values, duplicate records, thresholds right on the boundary, multiple solutions, or uncreatable resources.
- **Side-effect testing:** observe writes, network calls, resource creation, and behavior on reruns. For infrastructure configuration, inspect change plans or use a staging environment before applying.
- **Measuring performance on representative data:** inspect query plans, latency, memory, number of service calls, and resource utilization. Correct results on small data do not speak to real-scale operational behavior.

Note that **declarative does not mean side-effect-free**. A `SELECT` query typically only reads data, whereas write queries can mutate the database. A desired-state controller can create or delete resources. A Stream pipeline can invoke functions that log, mutate state, or call services if the author puts such operations inside. The boundary between computation and external action must be made explicit.

## 11. Common Confusions

| Confusion | Accurate Understanding |
|---|---|
| The specification is how the program runs | The specification describes requirement meaning; the engine chooses an execution plan under semantic guarantees. |
| If the data is right, the result is guaranteed to be right | The result also depends on the specification, how the engine interprets it, and data quality at runtime. |
| Every engine executes the exact same specification identically | Semantic standards, versions, and engine-specific limitations must be verified. |
| Running without errors means meeting the requirement | Actual output or state must be checked against acceptance conditions. |
| Declarative is always pure and causes no changes | Some engines write data, call services, or adjust resources. |
| Desired state takes effect the instant configuration is submitted | Many systems need time for the controller to observe and converge toward the target state. |

## 12. Self-Check for Understanding

Suppose an operations team declares that a service needs to run two replicas, use a new image version, and receive traffic only when health checks pass. Try classifying:

- Which configuration lines describe the **specification**?
- Which information belongs to **data** that the engine must observe, such as current replica status and health check results?
- Which component acts as the **execution engine** and decides to create, update, or remove replicas?
- Which signs prove the **result** has been achieved, and how long should we wait to confirm the system converged?

If these four parts can be distinguished, we can analyze a declarative system without being tied to the specific syntax of SQL, Java Stream, logic languages, or configuration files. We know where the requirement lives, which data affects it, which parts the engine is responsible for executing, and what to observe to conclude the program works properly.
