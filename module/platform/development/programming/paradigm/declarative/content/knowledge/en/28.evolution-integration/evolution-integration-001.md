# Setting Boundaries Between Declarative Descriptions and Imperative Processing

## Lesson Objectives

In a real-world system, declarative programming and imperative programming often coexist. The declarative part describes the desired results, rules, constraints, or target state; the imperative part orchestrates the concrete operations required to bring the system to that goal. This lesson helps you define the boundary between the two parts, organize integration, and control side effects when an engine executes a declarative description.

After this lesson, you will be able to:

- Distinguish declarative intent from imperative operation sequences within the same processing flow.
- Determine which parts belong in SQL, Java Stream, rule sets, constraint solvers, DSLs, or desired-state configurations.
- Design orchestration layers and adapters to execute declarative descriptions without leaking side effects into expressions or rules.
- Clearly assign responsibilities for transactions, ordering, retries, idempotency, and error handling.
- Test specifications, engines, and side-effecting operations separately; evaluate correctness before optimizing.

## 1. Why Is a Clear Boundary Needed?

A declarative program focuses on **what must be true**. For example, a SQL query describes the set of records to retrieve; a logic rule describes when a conclusion is inferred; a manifest describes the desired state of a service. The engine is responsible for interpreting the description and choosing an execution strategy consistent with its semantics.

An imperative program focuses on **the steps to execute**. It may open connections, call APIs, write data, catch errors, wait for a condition, retry, or coordinate multiple services in a specific order.

The two approaches solve different kinds of problems. Declarative descriptions separate policy and intent from execution details. Imperative orchestration makes ordered steps, time dependencies, or external effects explicit. Mixing them easily leads to the following problems:

- Business rules are scattered across callbacks, loops, and control branches, making policies difficult to inspect or change.
- An expression that appears to only transform data makes network calls or writes to a database, causing the result to depend on the order and number of times the engine evaluates the expression.
- Orchestration logic is embedded inside a DSL or configuration, making specifications hard to test and hard to reuse.
- It is unclear who owns retries, transactions, execution order, and recovery when an operation fails.

A good boundary does not mean everything must be written in a single style. It clarifies where describing intent ends and where the system begins executing concrete effects.

## 2. Identifying the Declarative and Imperative Parts

| Component | Typically Declarative | Typically Imperative |
|---|---|---|
| Data querying | Filter predicates, projections, joins, grouping, and result ordering in SQL | Opening connections, managing statement lifecycles, mapping driver errors, and deciding when to run the query |
| Collection processing | Filter, map, and grouping pipelines in Java Stream | Orchestrating I/O, writing results, sending messages, and handling individual attempts |
| Logic and constraints | Facts, inference rules, value domains, and validity conditions | Loading data, invoking the solver, applying solutions, and handling the no-solution case |
| DSL | Syntax describing domain-level policies or workflows | Reading input, checking permissions, invoking the engine, mapping results, and managing integration errors |
| Desired state | Target state, version, replica count, or desired configuration | Observing actual state, generating corrective actions, and tracking results |

This is a classification by responsibility, not an absolute boundary of each technology. A Java Stream can contain callbacks with side effects, but that does not make side effects a safe part of the declarative model. A DSL can also describe workflow ordering; in that case, you must clearly identify which engine owns the ordering semantics and who executes the effects.

A useful question when reviewing a piece of code is: **if the engine re-evaluates, reorders, or runs this part in parallel where its semantics allow, is the observed result still correct?** If the answer depends on the callback being called exactly once, in an exact order, or on a specific thread, the code may contain side effects unsuitable for the declarative part.

## 3. Principles for Setting Boundaries

### 3.1. Keep Intent and Policy in an Inspectable Form

Place stable business conditions into an appropriate query, rule, constraint, schema, or DSL. For example, the condition under which an order qualifies for a discount should be represented as a named, testable rule rather than repeating `if` branches across multiple adapters.

Not every rule needs a custom DSL. A pure function with a clear name is sometimes the simplest and most maintainable representation. Only move rules into a specialized engine when the system genuinely needs capabilities such as inference, constraint solving, query optimization, or externally managed configuration.

### 3.2. Let the Engine Own the Execution Strategy

When using SQL, describe relations and conditions; let the database optimizer choose the query plan. When using a constraint solver, provide variables, domains, and constraints; let the solver find a solution using its algorithm. When using a desired-state controller, provide the target state; let the reconciliation loop compare and adjust the actual state.

Do not rely on a specific physical plan if the engine's contract does not guarantee it. For example, the order of SQL rows is not guaranteed if the query has no `ORDER BY`; the invocation order of callbacks in a parallel pipeline should likewise not be used as a business orchestration mechanism.

### 3.3. Keep Expressions and Rules Free of Side Effects

Prefer pure functions: the same inputs produce the same output, without mutating external state or calling other services. Purity enables the engine to evaluate, cache, optimize, or parallelize within the bounds of its semantics.

Move read/write operations, network calls, event emission, and state updates into the orchestration layer or adapters. If an engine requires a callback, that callback should transform data or return a decision; avoid turning callbacks into places that perform external work.

### 3.4. Clarify the Contract on Both Sides

Inputs to the declarative part need clear types, units, value domains, and default rules. Outputs need to define how valid results, empty results, and evaluation errors are represented. The imperative layer is responsible for converting data from external systems into the domain model and vice versa.

### 3.5. Place Side Effects After the Decision

A flow is often easier to understand when split into three phases:

1. **Prepare:** load the required data and validate inputs.
2. **Evaluate:** run the query, pipeline, rules, or solver to produce a result or decision.
3. **Apply:** persist data, emit messages, or call services according to a clear execution policy.

In some systems, phases may interleave due to memory limits, streaming, or latency requirements. In such cases, explicitly document where side effects occur and the semantics when stopping midway.

## 4. Example: SQL Describes the Dataset, the Application Orchestrates Access

Suppose a service needs to fetch paid orders for a customer. SQL describes the desired result:

```sql
SELECT id, customer_id, total_amount, created_at
FROM orders
WHERE customer_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC;
```

The query specifies the columns to retrieve, the filter conditions, and the result order. It does not force the application to specify which index the database must use, how to scan the table, or how to combine physical operators. The query optimizer can select a plan based on current statistics and indexes.

The imperative wrapper around the query manages parameters and resources:

```java
String sql = """
    SELECT id, customer_id, total_amount, created_at
    FROM orders
    WHERE customer_id = ?
      AND status = 'PAID'
    ORDER BY created_at DESC
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setObject(1, customerId);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Map each row to the application's result object.
        }
    }
}
```

The Java code decides when to acquire a connection, pass parameters, and close resources. Using `PreparedStatement` passes data as parameters, avoiding direct concatenation of input values into SQL strings. For write operations or groups of operations requiring atomicity, the service layer must also define transaction boundaries and error handling.

Do not turn a query into multiple individual reads inside a loop when the same requirement can be expressed with a single relational query. Doing so can introduce N+1 queries and cause data access costs to scale with the number of records.

## 5. Example: Java Stream Transforms Data, the Orchestration Loop Executes Side Effects

Java Stream allows describing a collection processing pipeline. The following example filters overdue invoices and creates versions with calculated penalty fees:

```java
List<Invoice> chargeCandidates = invoices.stream()
    .filter(Invoice::isOverdue)
    .map(invoice -> invoice.withPenalty(calculatePenalty(invoice)))
    .toList(); // toList() is available since Java 16
```

The example assumes `isOverdue`, `calculatePenalty`, and `withPenalty` do not mutate external state; `withPenalty` produces a new value. The pipeline describes how data is transformed. The Stream engine decides how to traverse elements according to the chosen sequential or parallel mode.

Persisting data should stay in the visible orchestration part:

```java
for (Invoice invoice : chargeCandidates) {
    invoiceRepository.save(invoice);
    outboxRepository.save(OutboxMessage.chargeRequested(invoice));
}
```

In an application using a transactional outbox, both save operations must occur within the same database transaction. A separate outbox publisher process sends the payment request externally after the transaction commits. This organization avoids calling the payment gateway directly inside the pipeline and handles cases where the process crashes after writing data but before sending the message.

When sending a payment request, the adapter should use a stable identifier as an idempotency key if the provider supports it. If a request times out, the application may not know whether the provider already processed it; resending with the same key helps prevent double charging. Retries, backoff, attempt limits, and final state transitions must belong to an explicitly designed orchestration policy.

## 6. Examples: Rules, Constraints, DSLs, and Desired State

### 6.1. Logic and Constraints

A logic rule describes a relationship between facts. The illustrative example below uses Datalog-style notation; the exact syntax depends on the engine:

```text
eligible_for_review(Order) :-
    order_is_paid(Order),
    order_total(Order, Amount),
    Amount >= review_threshold.
```

The rule defines when an order is eligible for review. The logic engine is responsible for inferring conclusions from the set of facts and rules. The application part loads data, invokes the engine, and decides what to do with the list of conclusions. Rules should not directly send emails or update external systems.

Constraints typically describe conditions that a solution must satisfy. For example, a scheduling assignment might require:

```text
start_time + duration <= deadline
assigned(Worker, Task) -> has_required_skill(Worker, Task)
```

The solver searches for an assignment satisfying the constraints or reports that no solution was found within the configured limits. The orchestration layer must define how to react when there is no solution, when a timeout occurs, or when multiple equivalent solutions exist; it must not assume the solver always returns exactly one solution.

### 6.2. DSL

A DSL can allow domain experts to declare policies in a language close to the problem domain. A good DSL has well-defined grammar, data types, validation rules, and execution semantics. The architecture typically consists of parsing, semantic checking, building an intermediate model, and passing that model to the engine.

The imperative integration layer is responsible for reading the DSL document, authenticating the submitter, checking versions, invoking the engine, and translating errors into a form users can act on. An arbitrary DSL expression must not be allowed to call any application API directly; doing so destroys control over permissions and side effects.

### 6.3. Desired-State Configuration

Example of a configuration describing a target state:

```yaml
workload:
  image: registry.example.com/billing:2.4.0
  replicas: 3
```

The document declares that the workload should run the specified image with three replicas. The reconciliation controller observes the actual state, compares it against the target state, and performs the necessary changes. Because the loop may run repeatedly, corrective operations should be idempotent: running again when the state has already converged to the target must not cause unintended side effects.

Configuration authors do not need to describe each replica-creation command sequentially, but they still need to know whether the engine supports the configuration field, which versions are accepted, and where error states are reported.

## 7. Placing Boundaries in an Integration Architecture

A commonly useful structure keeps declarative descriptions close to the domain, places the engine behind a clear port, and isolates external systems inside adapters:

```mermaid
flowchart TD
    A[Application or API] --> B[Imperative orchestration]
    B --> C[Declarative specification]
    C --> D[Evaluation engine]
    D --> E[Result or decision]
    E --> B
    B --> F[Integration port]
    F --> G[Database, API, or message broker adapter]
    G --> H[External system]
```

The orchestrator knows when to evaluate the specification and when to apply the result. The engine knows the semantics of the specification without needing to know HTTP authentication details, credentials, or how to send emails. The adapter knows how to communicate with the external system without deciding business policy itself.

In the ports and adapters architecture, a port is a contract used by the core; an adapter implements that contract for a specific technology. This organization makes it possible to swap a database, API provider, or engine without rewriting all domain rules.

When integrating a DSL or configuration format from another system, an anti-corruption layer may be needed. This layer translates concepts, types, and errors from the external model into the internal model, preventing external terminology and assumptions from spreading into the domain core.

## 8. Decisions That Must Belong to the Orchestration Layer

Declarative descriptions do not automatically solve all operational concerns. Before implementing, clearly assign ownership for the following decisions:

| Concern | Questions to Answer |
|---|---|
| Ordering | Which steps must be sequential? Which steps are allowed to run in parallel? |
| Transactions | Which changes must commit or roll back together? Where are transaction boundaries? |
| Retries | Which errors are retryable? Are there backoff, attempt limits, and deadlines? |
| Idempotency | If a request is sent multiple times, how are duplicate effects prevented? |
| Timeouts and cancellation | When an engine or external service runs too long, who sets the timeout and cancels the work? |
| Partial failures | If some operations have already succeeded, does the system continue, compensate, or enqueue for processing? |
| Observability | How are specifications, evaluations, decisions, and external operations correlated in logs or traces? |
| Authorization | Who is allowed to provide specifications, and which resources may a specification affect? |

There is no single right choice for every system. For example, a retry policy suitable for a read query may be unsafe for a payment creation operation without an idempotency key. A database transaction also cannot automatically guarantee atomicity with an HTTP call to another service.

If a workflow requires multiple steps spanning multiple services, consider the saga pattern or a workflow orchestrator. Describing the steps and state transition conditions can be declarative, while actions, timeouts, retries, and compensating operations still require concrete execution contracts.

## 9. Common Design Mistakes

**Putting side effects in declarative callbacks.** A Stream or rule engine callback sends emails, writes business logs, or updates a database. The engine may evaluate the callback multiple times or in parallel, producing unpredictable results. Have callbacks return values and move decisions to the orchestration layer.

**Letting adapters decide policy.** A payment adapter applies free-shipping conditions or chooses penalty rates itself. When a second adapter is added, policies are duplicated and easily drift apart. Put policies in the domain model or testable specifications; adapters only translate and execute requests.

**Letting a DSL become an unrestricted programming language.** If a specification can arbitrarily call the filesystem, network, or application code, permissions and side effects become very hard to control. Provide an allowlisted set of operations, clear data types, static checks, and resource limits.

**Assuming the engine guarantees order or single evaluation.** Many engines optimize execution and do not guarantee those details. Rely only on guarantees documented in the engine's contract; if ordering is a business requirement, represent it using structures or orchestration with explicit ordering semantics.

**Over-declaring.** A short sequential process with many interdependent steps may be easier to understand when written imperatively. Do not build a custom DSL or engine if the learning, operational, and debugging costs outweigh the benefits.

## 10. Testing Boundaries and Evaluating Engines

Test each responsibility separately, then test the full integration path:

1. **Specification tests:** verify that queries, rules, constraints, DSLs, or configurations produce correct results on edge cases. For rules, test both eligible and ineligible cases; for constraints, test feasible solutions and unsatisfiable scenarios.
2. **Transformation function tests:** test pure functions with representative inputs, empty/null values, boundary data, and invalid data. Results must not depend on global state or prior call order.
3. **Engine contract tests:** verify that the engine in use supports the syntax, types, version, and semantics expected by the application. Test behavior on timeouts, parse errors, or empty results.
4. **Adapter tests:** verify data mapping, query parameters, connection errors, timeouts, and resource closing. For write operations, test transactions and idempotency at the appropriate contract level.
5. **Integration and recovery tests:** simulate failures after partial work completes, mid-execution process crashes, and redelivered messages. Verify the final state does not produce duplicate effects.

When evaluating performance, measure both engine evaluation time and I/O cost introduced by the orchestration layer. For SQL, inspect query plans and data access counts. For Stream, inspect intermediate data volume, parallelism, and collection cost. For solvers, measure solving time and behavior when exceeding limits. For reconciliation, track loop counts and actual update counts.

Optimize only after verifying semantic correctness. For instance, parallelizing a pipeline whose callback writes data may appear faster in a single benchmark run while introducing race conditions or duplicate writes. Valid optimizations must preserve observable outcomes according to the system contract.

## 11. Process for Evolving Legacy Imperative Code Toward Clear Boundaries

When existing software mixes rules and operations, you can separate them incrementally:

1. **Trace one business flow:** record inputs, decisions, output data, and all side effects. Identify where queries, rules, conditions, and external system calls occur.
2. **Name the policies:** extract business conditions into pure functions, named queries, or testable rules. You do not need to build a new DSL yet.
3. **Define the contract:** specify input/output types, errors, versions, and limits the engine must follow.
4. **Separate adapters:** group database, HTTP, message broker, or filesystem operations behind integration ports. Keep orchestration in one readable place.
5. **Reset transaction and recovery boundaries:** define commits, rollbacks, retries, idempotency, and partial failure handling.
6. **Compare behavior before and after:** use the same test dataset or run in shadow mode if appropriate. Reconcile expected decisions and side effects before switching the primary flow.
7. **Measure and refine:** inspect performance, observability, and operational cost. Add a specialized engine only when its benefits are proven.

During the transition, preserve traceability from each decision back to the exact specification version that produced it. This is especially important when DSLs, rules, or configurations change independently from application code.

## 12. Design Review Checklist

Before putting a declarative component into production, verify:

- [ ] The specification describes a named intent, rule, or target state with clear meaning.
- [ ] Inputs, outputs, data types, units, and default values are defined.
- [ ] Callbacks and expressions do not rely on side effects, call order, or evaluation counts outside the contract.
- [ ] The engine and engine version are specified; limits and error semantics are understood.
- [ ] The orchestration layer clearly owns transactions, ordering, timeouts, retries, and cancellation.
- [ ] Operations that may be retried have appropriate idempotency or duplicate-detection mechanisms.
- [ ] Adapters isolate external system details and do not decide business policy on their own.
- [ ] Specification tests, adapter tests, and partial-failure recovery tests exist.
- [ ] Logs or traces link the specification version to evaluations and executed operations.

## 13. Practice Exercise

A refund processing service currently uses a Java loop to read each order, check eligibility conditions, query payment history, and call the refund API directly inside the loop.

Propose how to divide responsibilities:

1. Which conditions should become declarative queries or rules?
2. Which data must be loaded before evaluation? How can N+1 queries be avoided?
3. Which parts belong to imperative orchestration and the payment adapter?
4. Where are idempotency keys, transactions, or outboxes needed to handle timeouts and retries?
5. How will you test to prove that separating boundaries does not alter refund decisions?

A good design should explain both the business outcome and how the system behaves when a step fails. The goal of setting boundaries is to make intent easy to inspect, engines easy to replace within contract limits, and side effects easy to control as the system evolves.
