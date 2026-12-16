# Separating the Optimizer from the Executor and Integration Layer

A DSL typically begins from the need to describe rules, queries, workflows, or desired states. When a DSL enters a real system, it requires multiple components to turn a description into behavior: a parser reads syntax, a checker validates names and types, an optimizer improves the plan, an executor runs that plan, and an integration layer connects to databases, APIs, files, or message brokers.

If everything is collapsed into one layer, the optimizer may inadvertently call the database, the executor may re-parse syntax, a connector may alter expression semantics, and errors from one layer become hard to locate. When responsibilities are cleanly separated, each piece has a small contract, can be tested independently, and can be swapped without altering the DSL's meaning.

This lesson focuses on the boundaries among three components that are frequently mixed together:

- **Optimizer:** transforms a plan model to lower cost while preserving semantics.
- **Executor:** executes the chosen plan and manages the lifecycle of a run.
- **Integration layer:** provides access to data sources, services, and external systems.

To understand those boundaries, we need to examine the full pipeline from DSL source to result.

## 1. DSL Implementation Pipeline

A typical architecture can be organized as follows:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Parser]
    B --> C[AST]
    C --> D[Name resolution and type checking]
    D --> E[Logical IR]
    E --> F[Logical optimizer]
    F --> G[Physical planner]
    G --> H[Physical plan]
    H --> I[Executor]
    I --> J[Operator runtime]
    J --> K[Integration adapters]
    K --> L[Database / API / Files / Broker]
    J --> M[Result / Metrics / Trace]
~~~

Each stage has a distinct purpose:

1. The parser converts source into syntactic structure.
2. The resolver and type checker verify names, types, and expression validity.
3. The logical IR represents the request's meaning independently of backends.
4. The logical optimizer applies semantics-preserving transformations.
5. The physical planner selects concrete algorithms and operators based on capabilities, statistics, and cost.
6. The executor runs the physical plan, coordinating data flow, resources, cancellation, and errors.
7. Integration adapters perform I/O over defined protocols.

Not every system needs a separate physical planner. A small DSL can optimize a logical plan and interpret it directly. Even in a simple implementation, responsibilities and contracts should remain distinct.

### Why Are Multiple Representations Needed?

The AST reflects how the author wrote the DSL. The logical IR reflects meaning after names and types are resolved. The physical plan reflects how the system will carry out that meaning.

Consider a query:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

The AST may store `SELECT`, `FROM`, `WHERE`, and `GROUP BY` nodes matching syntactic structure. The logical IR can represent `Scan(orders)`, `Filter(status = PAID)`, and then `Aggregate(group by customer_id, sum(total))`. The physical plan can choose an index scan, hash aggregate, or sort aggregate.

If the optimizer operates directly on text or the AST, it has to understand syntactic details. If the executor receives an AST, it may end up resolving names, checking types, and picking strategies itself. Logical IR and physical plans establish cleaner boundaries.

## 2. Responsibilities of the Optimizer

The optimizer takes a valid logical plan and produces another plan with lower expected cost or better operational characteristics, while observable results continue to conform to DSL semantics.

An optimizer typically:

- Rewrites expressions using equivalence rules.
- Pushes filters closer to data sources when safe.
- Eliminates unnecessary projections or computations.
- Selects join order.
- Fuses compatible transformations.
- Removes redundant nodes.
- Prepares valid logical alternatives; in layered architectures, the physical planner chooses concrete operators from statistics and capabilities.

An optimizer should not:

- Open connections to databases itself.
- Send HTTP requests to fetch live data.
- Write files or mutate external state.
- Hold user sessions or credentials.
- Manage threads, retries, or cancellation of a run.
- Change results merely because a plan appears faster.

The optimizer may consume metadata, catalogs, statistics, or connector capabilities supplied through interfaces. It does not need to perform I/O directly to obtain planning information.

### The Optimizer Is a Model Transformation

A helpful mental model:

~~~text
optimizedPlan = optimize(logicalPlan, planningContext)
~~~

The input is an immutable model and a defined context. The output is a new model. Given the same plan, context, and optimizer version, the output should be deterministic when the system requires reproducible planning.

The optimizer must never silently mutate a plan object shared across requests. Using immutable nodes or copy-on-write prevents race conditions and makes plan caching safe.

### Logical Optimization vs. Physical Planning

These two activities are related yet distinct:

- **Logical optimization** transforms expressions or relations at the semantic level, such as pushing a filter through a projection when conditions hold.
- **Physical planning** selects execution strategies, such as hash join vs. nested-loop join, index scan vs. full scan, streaming aggregate vs. sort aggregate.

Some engines combine both steps in a cost-based optimizer. Even then, distinguishing them clarifies which rules preserve logic and which depend on backend characteristics.

## 3. Responsibilities of the Executor

The executor receives a validated physical plan and executes it. The executor owns the lifecycle of a single run:

- Creating the execution context.
- Allocating and releasing resources.
- Scheduling operators and tasks.
- Passing data between operators.
- Managing buffers and backpressure.
- Enforcing cancellation and timeouts.
- Handling runtime errors.
- Collecting metrics, traces, and profiles.
- Closing cursors, streams, transactions, or handles upon completion.

The executor should not rewrite queries using ad-hoc heuristics behind the optimizer/planner's back. If the executor discovers at runtime that another operator should be picked due to runtime conditions, that should be an explicit, observable adaptive-execution mechanism with a clear contract.

### The Executor Is Not a Connector

The executor coordinates a plan. A connector knows how to communicate with a specific external system. For example:

- The executor runs a `Scan` operator.
- The `Scan` operator calls the `DataSource` interface.
- A PostgreSQL adapter generates SQL and reads a `ResultSet`.
- A REST adapter calls an endpoint and converts responses into records.

The executor should not contain `if-else` branches per database or API. Otherwise, every new backend forces edits to the execution core.

### Execution Context

Each execution should have its own context:

~~~java
public record ExecutionContext(
    String requestId,
    Instant deadline,
    CancellationToken cancellation,
    Map<String, Object> parameters,
    ExecutionLimits limits
) {}
~~~

The context can carry deadlines, cancellation, bound parameters, authenticated tenant, memory limits, and trace context. Never use global mutable variables to store per-request info, as concurrent runs will overwrite one another.

Credentials or secrets must be supplied via a credential provider with clear scopes and lifecycles. Never record secrets inside logical plans, physical plans, explain outputs, or logs.

## 4. Responsibilities of the Integration Layer

The integration layer is the boundary between internal models and external systems. It translates normalized requests into concrete calls and converts returned payloads into forms the executor understands.

Common components:

- Database adapters.
- HTTP/API clients.
- File readers and writers.
- Message broker clients.
- Object storage adapters.
- Catalog and metadata providers.
- Secret/credential providers.
- Transaction or session adapters.

The integration layer owns protocol details, connection pools, serialization, authentication, timeouts, contracted retries, and error mapping. It must never alter the meaning of the DSL.

### Ports and Adapters

You can apply Ports and Adapters (Hexagonal Architecture):

~~~mermaid
flowchart LR
    A[DSL compiler and planner] --> P[Ports]
    E[Executor] --> P
    P --> D[Database adapter]
    P --> H[HTTP adapter]
    P --> F[File adapter]
    P --> Q[Queue adapter]
    D --> X[(Database)]
    H --> Y[Remote service]
    F --> Z[File storage]
    Q --> W[Message broker]
~~~

The core defines interfaces according to domain needs. Adapters implement those interfaces using specific technologies. The core does not depend directly on PostgreSQL drivers, cloud SDKs, or HTTP libraries.

### Example Port for a Data Source

~~~java
public interface DataSource {
    SourceSchema schema(SourceHandle source);

    ScanResult scan(
        ScanRequest request,
        ExecutionContext context
    );

    SourceCapabilities capabilities(SourceHandle source);
}
~~~

This is a conceptual interface; a production system may use cursors/iterators, reactive streams, or asynchronous publishers. What matters is clearly defining requests, results, capabilities, and lifecycles.

A PostgreSQL adapter can implement this port with JDBC. A REST adapter can call an API and map JSON to records. The executor knows only `DataSource`, never which implementation is behind it.

## 5. Contracts Between Layers

Layering pays off only when layers agree on data and error contracts.

| Layer | Accepts | Returns | Not responsible for |
|---|---|---|---|
| Parser | DSL source | AST and syntax diagnostics | Query execution |
| Resolver/type checker | AST, catalog, type environment | Typed AST or logical IR | Business I/O |
| Logical optimizer | Logical IR, rule set | Rewritten logical IR | Opening connections |
| Physical planner | Logical IR, statistics, capabilities | Physical plan | Running operators |
| Executor | Physical plan, execution context | Results, metrics, runtime errors | Parsing DSL |
| Adapter | Port request, context | Data/response or integration error | Changing semantics |

### Typed IR

The IR should store enough information that downstream layers never have to guess:

- Node kind.
- Data type.
- Nullability.
- Resolved field/source identity.
- Expression semantics.
- Source location for diagnostics.
- Provenance or lineage if needed.

Example:

~~~java
public sealed interface LogicalNode
    permits ScanNode, FilterNode, ProjectNode, AggregateNode {}

public record FilterNode(
    LogicalNode input,
    TypedExpression predicate
) implements LogicalNode {}

public record ScanNode(
    SourceHandle source,
    List<ResolvedField> fields
) implements LogicalNode {}
~~~

Nodes should be immutable. The optimizer constructs new nodes instead of mutating shared inputs.

### Plans and Execution Requests Are Two Separate Things

A plan describes how to process data. An execution request supplies parameters and context for a single run. Never embed sensitive data or per-request values into a cached plan.

For instance, a plan has predicate `status = parameter(:status)`. An execution request binds `:status` to `PAID`. If changing parameter values alters cardinality or plan choice, the engine may need parameter-sensitive planning; that policy must be explicit.

## 6. Optimizations Must Preserve Semantics

An optimizer may apply a rewrite only when there is justification that the new expression is equivalent under DSL semantics.

### Filter Pushdown Example

Initial logical plan:

~~~text
Project(customer_id, total)
  Filter(status = "PAID")
    Scan(orders)
~~~

Can be rewritten as:

~~~text
Project(customer_id, total)
  Scan(orders, pushedFilter = status = "PAID")
~~~

If the data source can filter using the exact same semantics, fewer records travel back to the executor. This can reduce network, memory, and CPU usage.

### Conditions for Safe Pushdown

Confirm that:

- The connector supports the corresponding operators and data types.
- `NULL`/`unknown` rules match.
- Collation and case sensitivity are compatible.
- Timezone, precision, and rounding match.
- Cast and overflow semantics match.
- Functions share identical meaning.
- The predicate has no side effects or volatility that alters results.

For instance, case-insensitive string comparison in a database may differ from comparison in the Java runtime. Pushing a predicate to the source without checking collation can drop or add records.

### Projection Pushdown

If a query needs only two columns, the connector can read just those two columns instead of the entire row. However, columns needed by filters, joins, sorts, partitioning, and security policies must still be preserved, even if they do not appear in the final output.

### Join Reordering

For pure relational joins, some join orders are equivalent and differ in cost. Yet outer joins, lateral joins, window operations, volatile functions, or row limits can make reordering unsafe.

The optimizer must know join types, null semantics, cardinalities, and constraints before reordering.

## 7. Rule-Based and Cost-Based Optimizers

### Rule-Based Optimization

A rule-based optimizer applies conditional rewrites:

- Constant folding.
- Predicate simplification.
- Filter pushdown.
- Projection pruning.
- Elimination of redundant operators.
- Combining compatible projections.

Examples:

~~~text
Filter(true, input)  -> input
Filter(x > 10 AND x > 5, input) -> Filter(x > 10, input)
Project(a, Project(a, input)) -> Project(a, input)
~~~

Rewrites are valid only when expression semantics and data types are preserved. Never assume classical Boolean reductions apply if the DSL has different `unknown`/`null` semantics.

### Coordinating Rewrites and Termination Conditions

An optimizer often has interacting rules. Rewrite A may produce a pattern recognized by rewrite B; B may then re-enable A. Therefore, never run rules in an unbounded loop.

Common strategies:

- Divide the optimizer into phases, such as normalization, predicate rewrites, projection pruning, and join optimization.
- Run rules only on node kinds they support.
- Use fixed-point iteration with an iteration cap, stopping when the plan fingerprint stops changing.
- Track rule application counts and detect rewrite cycles.
- Enforce time or node-count budgets for planning on large queries.

Rule order can affect convergence speed and plan shape. Even when order is not part of semantics, keep it deterministic for reproducibility and plan comparison. If the optimizer fails to converge within budget, the system must return the nearest valid plan or report a planning error per policy, never hang requests indefinitely.

### Cost-Based Optimization

A cost-based optimizer estimates candidate costs and picks a plan with suitable cost:

~~~text
cost(plan) =
  cpuCost
  + ioCost
  + networkCost
  + memoryCost
  + startupLatency
~~~

This is a conceptual model. Real engines vary in formulas, weights, and constraints.

The optimizer may need:

- Row count / cardinality estimates.
- Distinct value counts.
- Data size and average row width.
- Index/partition metadata.
- Network throughput and latency.
- Memory budgets.
- Connector capabilities.
- Runtime statistics from prior runs.

Stale or wrong statistics can yield slow plans. Expose both estimates and actuals for diagnosis.

### Do Not Let the Cost Model Alter Semantics

The cost model picks only among plans already proven valid. A cheaper plan that returns a different result is not a valid optimization.

## 8. Connector Capabilities and the Pushdown Contract

Connectors vary in capability. A database may support filter, projection, aggregation, and limit pushdown; a REST API may support filtering on only certain fields; a CSV file may support only runtime projection.

Capabilities can be modeled as:

~~~java
public record SourceCapabilities(
    Set<ExpressionOperator> filterOperators,
    boolean projectionPushdown,
    boolean aggregationPushdown,
    boolean limitPushdown,
    Set<DataType> supportedTypes
) {}
~~~

The optimizer uses capabilities advertised by the adapter to decide which operations can be pushed down. Capabilities are not just booleans; complex systems may need constraints per type, function, collation, isolation, or transaction.

### Pushdown Is a Confirmed Offer

An interface can return what was accepted and what remains:

~~~java
public record PushdownResult(
    SourceScan acceptedScan,
    List<LogicalExpression> residualPredicates
) {}
~~~

The connector confirms which parts it can execute. The executor still enforces residual predicates at runtime. Never drop a predicate just because a connector received the request; confirm precisely which portion the connector commits to executing.

### Capabilities Can Depend on Specific Sources

Two tables in the same database engine can have differing capabilities due to views, permissions, or data types. Attach capabilities to a specific source/handle or metadata snapshot rather than assuming an entire connector shares identical features.

## 9. Separating Planning Context from Execution Context

The optimizer needs metadata to plan. The executor needs runtime data to run. The two contexts may share certain references yet should not be mixed.

| Planning context | Execution context |
|---|---|
| Schema/catalog snapshot | Bound parameters |
| Statistics and cardinalities | Deadlines and cancellation |
| Connector capabilities | Connection/session handles |
| Cost model configuration | Memory/CPU quotas |
| Optimizer rule version | Trace/request identity |
| Target backend constraints | Authenticated tenant/principal |

The planning context should have a version or fingerprint. When schemas, statistics, or capabilities change, cached plans may become invalid.

The execution context lives for a single run and must be cleaned up upon completion. Never cache connections or tenant contexts inside shared plans.

## 10. Side Effects and Optimizer Purity

The optimizer is easiest to test when it is pure: the same input plan and context yield the same output plan, make no external service calls, and mutate no global state.

Benefits:

- Safe to run multiple times without side effects.
- Easy to test equivalence and idempotence of rewrites.
- Easy to cache planning outputs.
- Independent of network availability.
- Safe to run in parallel across independent plans.

### Do Not Execute Business Functions Inside the Optimizer

Suppose the DSL has a function `lookupCustomerRisk(customerId)`. If the optimizer invokes that function to estimate a predicate, it has turned planning into runtime evaluation. Results can drift between planning and execution while causing network side effects.

Instead:

- Classify functions by semantics: immutable, stable, or volatile.
- Constant-fold only functions proven pure with all inputs available.
- Let runtime operators execute functions needing runtime data.
- Supply statistics to the planning context as time-bounded snapshots.

Volatility classification names vary by engine; what matters is that the contract states whether a function depends on time, external state, or side effects.

### The Executor Is Permitted to Have Side Effects

It is normal for the executor and adapters to perform I/O. However, side effects must live inside operators/adapters with explicit contracts, managed with proper transactions, retries, and idempotency.

Do not cache a publish/deploy execution as if it were a pure file transformation. Plans can be cached; side-effecting execution outcomes require dedicated policies.

## 11. Transactions, Retries, and Cancellation

The optimizer should not decide whether to retry a write operation. Retries are a runtime policy bound to operator and connector semantics.

### Retries Must Account for Idempotency

- Reads can usually be retried if snapshot semantics allow.
- Writes need idempotency keys or transactions to prevent duplicate writes.
- Sending messages may require producer transactions or deduplication.
- Side-effecting API calls must account for whether a timeout occurred before or after the server applied the operation.

### Transaction Boundaries

Transactions may be managed by the executor or provided by a connector/session adapter. Define which operators a transaction spans, when commits/rollbacks happen, and how failures across disparate sources are handled.

You cannot assume a single ACID transaction spans a database, an HTTP service, and a message broker simultaneously. Multi-system workflows may require sagas, outboxes, or compensations.

### Cancellation and Timeouts

Cancellation must propagate from the execution context to operators and adapters. Adapters must cancel queries, close streams, or abort requests when protocols support it. The executor must guarantee cleanup on both failures and timeouts.

Because the optimizer holds no runtime resources, it does not participate in closing connections or canceling requests.

## 12. Error Model Across the Pipeline

Each layer should distinguish errors within its responsibility:

| Error | Detection layer | Example |
|---|---|---|
| Syntax error | Parser | Missing parenthesis |
| Name resolution error | Resolver | Field or function does not exist |
| Type error | Type checker | Adding duration to currency |
| Invalid rewrite | Optimizer validation/tests | Rewrite violates rule semantics |
| No feasible plan | Physical planner | No operator satisfies constraints |
| Runtime error | Executor/operator | Out of memory, operator failure |
| Integration error | Adapter | Database timeout, HTTP 503 |

Errors should carry stable error codes, understandable messages, source locations when available, the originating layer, and correlation metadata. Never expose credentials, tokens, or sensitive data in diagnostics.

The optimizer should never turn a connector error into a fake plan. When connector capabilities are insufficient, the planner can pick a runtime execution strategy or report unsupported capability, depending on the contract.

## 13. Explain Plans and Observability

A DSL engine should explain why it selected a plan.

### Explain

Explain can display:

- Pre-optimization logical plan.
- Applied rewrites.
- Post-optimization logical plan.
- Selected physical operators.
- Accepted connector pushdowns.
- Residual filters running inside the executor.
- Cost estimates and statistics snapshot.

Example:

~~~text
PhysicalPlan
  HashAggregate(groupBy=customer_id)
    PostgreSQLScan(
      table=orders,
      pushedFilter=status = 'PAID',
      columns=[customer_id, total]
    )
~~~

### Explain Analyze

Explain Analyze actually runs the query and adds actual rows, elapsed time, memory, bytes read, network transfer, and operator timings. Because it executes the query, require appropriate permissions and warnings; never confuse it with static explain.

### Per-Layer Metrics

Measure separately:

- Parse/resolve/type-check latency.
- Optimization time and rewrite counts.
- Planning time.
- Queue wait and scheduling time.
- Operator CPU/memory.
- Connector latency and retry counts.
- Rows/bytes read and transferred.
- Cancellations and timeouts.

Measuring only total elapsed time makes it hard to tell whether bottlenecks sit in the optimizer, executor, or external systems.

## 14. Testing Each Layer Independently

### Optimizer Tests

The optimizer needs unit tests for every rewrite:

- Input plan before transformation.
- Expected output plan.
- Applicability conditions.
- Conditions where the rule must reject/not fire.
- Semantic equivalence verification.

Property-based tests can generate expressions and verify:

- Evaluation before and after rewrites yields identical results across valid inputs.
- Rewrites preserve null semantics.
- Rewrites preserve types and nullability.
- Rewrites are idempotent when designed to be.
- No infinite rewrite loops occur.

For query engines, run differential tests over fixture datasets comparing a simple reference interpreter against the optimized engine.

### Planner Tests

Verify that the planner:

- Picks only operators supported by the connector.
- Never picks operators violating type or ordering constraints.
- Reflects statistics in cost estimates.
- Produces explainable plans.
- Falls back cleanly when capabilities are absent.

### Executor Tests

Use fake operators/sources to verify:

- Data flows accurately between operators.
- Backpressure neither drops nor duplicates records.
- Cancellation halts operators.
- Resources close on both success and failure.
- Deadlines propagate down to adapters.
- Runtime errors map accurately.

### Adapter Contract Tests

Every adapter should run a shared contract test suite:

- Accurate schema mapping.
- Correct `NULL` and type conversions.
- Working timeouts/cancellation.
- Pagination/streaming without losing records.
- Preserved transaction semantics.
- Advertised capabilities match actual behavior.
- External system errors map stably.

### End-to-End Tests

Finally, run real DSL sources through the parser, optimizer, planner, executor, and adapters to verify the entire pipeline. End-to-end tests do not replace unit/contract tests because failures become harder to pinpoint.

## 15. Integration Example: Query DSL Across Two Data Sources

Suppose a query reads orders from PostgreSQL and region data from a REST service. DSL specification:

~~~text
query "paid-orders-by-region"
  from postgres.orders
  join rest.customer-regions
    on orders.customer_id == customer-regions.customer_id
  where orders.status == "PAID"
  group by customer-regions.region
  select region, count(orders.id)
~~~

Pipeline execution:

1. The parser builds the AST.
2. The resolver locates both sources and validates fields.
3. The type checker confirms join keys share compatible types.
4. Logical IR describes `Scan`, `Join`, `Filter`, `Aggregate`, and `Project`.
5. The optimizer pushes the `status` filter down to PostgreSQL if semantics match.
6. The planner selects a PostgreSQL scan and a REST adapter scan, then picks a join strategy.
7. The executor streams data from both sources, executes the join, and aggregates.
8. Adapters handle connections, HTTP pagination, timeouts, and mapping.

### Not Every Join Can Be Pushed to One Source

PostgreSQL cannot natively join with a REST service unless a federation mechanism is provided. The planner can choose to:

- Read the smaller dataset from REST and broadcast it into the join.
- Read both sources and run a hash join inside the executor.
- Use a cached/snapshot copy of region data if semantics permit.

The optimizer needs statistics and capabilities to choose a strategy. The executor runs the chosen plan; adapters handle specific protocols.

### Check Semantics Before Optimizing

If the REST source returns data that mutates while the query runs, snapshot consistency must be defined. If the PostgreSQL scan runs inside a transaction while the REST call lacks a shared snapshot, results may reflect two different points in time.

This is an integration semantics and consistency issue. It cannot be solved merely by reordering operators.

## 16. Caching at the Right Layer

Different caches have different semantics:

| Cache | Contents | Invalidation condition |
|---|---|---|
| Parse cache | AST per source/version | Source or grammar version changes |
| Logical plan cache | Typed logical IR | Source, schema, catalog, or parameter shape changes |
| Optimized plan cache | Rewritten plan | Optimizer rules/version or planning context changes |
| Physical plan cache | Operator plan | Statistics, capabilities, backend, or cost model changes |
| Result cache | Result data | Data freshness, authorization, and parameters change |
| Connector metadata cache | Schemas/capabilities | Source metadata or permissions change |

Never cache execution context or credentials inside plans. Result caches must account for tenant, authorization, and data freshness; never key purely by query text.

A plan cache key may require:

- Canonical query/IR fingerprint.
- Schema/catalog version.
- Bound parameter types or shapes.
- Optimizer/planner version.
- Connector capability fingerprint.
- Relevant statistics version.
- Backend/session constraints.

An incomplete cache key risks reusing a wrong plan; an overly broad cache key lowers hit rates.

## 17. Safely Extending the Optimizer and Connectors

### Optimizer Rule Plugins

If allowing rule registration:

- Rules must declare which node kinds they handle.
- Rules need preconditions and postconditions.
- Phases or execution order must be explicit.
- Iteration caps must apply.
- Semantic tests must exist.
- Rules must not perform arbitrary I/O.

A rule plugin should never mutate executor state or access credentials.

### Connector Plugins

New connectors must implement the published ports and declare:

- Supported source types.
- Schema and type mappings.
- Predicate/function support.
- Projection/aggregation/limit pushdown.
- Transaction/isolation behavior.
- Streaming/pagination behavior.
- Timeouts, retries, and cancellation.
- Authentication and secret handling.

Never let the optimizer infer capabilities from a connector's name alone. Capabilities must be declared and verified by contract tests.

### Versioning Interfaces

IR nodes, plan schemas, and connector SPIs can evolve. Version interfaces and maintain a compatibility policy. Never serialize long-lived plans and assume a newer engine version will always read them.

If plans are persisted or sent across processes, enforce schema versions, validation, and migration strategies.

## 18. Common Anti-Patterns

**Optimizer calling the database for live results.** Planning becomes network-dependent, side-effecting, and non-reproducible. Use statistics snapshots or contracted metadata providers.

**Executor re-parsing DSL.** Syntax logic and runtime become entangled. Parse and validate before executing.

**Connector silently rewriting queries.** Results may diverge semantically. Connectors must execute only negotiated pushdowns and accurately report what they support.

**Optimizer holding connections or credentials.** Plans become tied to single requests and uncacheable. Credentials belong to the integration/execution context.

**Sharing one mutable plan across requests.** Causes race conditions and parameter leaks. Use immutable plans with isolated per-run contexts.

**Pushing down every predicate.** Differences in `NULL`, collation, timezones, or function volatility produce wrong results. Push only proven semantically equivalent parts.

**Retrying every runtime error.** Writes or message sends can be duplicated. Retries require error classification and idempotency.

**Caching results without tenant isolation.** Risks leaking another tenant's data. Cache keys and authorization must be bound together.

**Relying solely on end-to-end tests.** When failures occur, isolating the broken layer is difficult. Add optimizer, executor, and adapter contract tests.

## 19. Workflow for Designing Boundaries

When implementing a DSL engine, answer these sequentially:

1. Does the AST represent pure syntax or already contain type/name resolution?
2. Is the logical IR independent of backends?
3. Which rewrites are proven to preserve semantics?
4. Through which interfaces does the optimizer obtain metadata?
5. How does the physical planner use capabilities and statistics?
6. How does the executor manage cancellation, memory, transactions, and backpressure?
7. Which I/O, mapping, and error handling belong to adapters?
8. How is pushdown negotiated, and where do residual predicates execute?
9. How are plan caches invalidated when schemas/statistics/capabilities change?
10. What unit, property, or contract tests cover each layer?
11. Does the explain plan show applied rewrites and selected operators?
12. Can a connector be swapped without editing the optimizer or executor?

If questions about semantics or data ownership cannot be answered yet, hold off on deep optimization. First establish inter-layer contracts and which data each layer may read or modify.

## 20. Production Readiness Checklist for a DSL Engine

- Parser and resolver emit a clean typed IR.
- IR and physical plans carry structure, versions, and source provenance.
- Optimizer performs zero I/O or side effects.
- Every rewrite has applicability preconditions and equivalence tests.
- Cost-based planning uses statistics with explicit sources and timestamps.
- Connector capabilities are published and contract-verified.
- Pushdown preserves residual predicates when a connector cannot accept everything.
- Executor enforces deadlines, cancellation, resource limits, and cleanup.
- Retries match idempotency and transaction semantics.
- Adapters handle protocols, credentials, and error mapping.
- Plan caches exclude request context and secrets.
- Result caches account for tenant, authorization, and freshness.
- Explain outputs and metrics separate planning, execution, and integration.
- Unit, property, contract, and end-to-end tests each cover their role.
- Interface/IR/connector versions have an evolution policy.

## 21. Self-Check Questions

1. Why should the optimizer never open database connections?
2. How does a logical IR differ from an AST and a physical plan?
3. Distinguish logical optimization from physical planning.
4. What is the executor responsible for during a single run?
5. Which details should an integration adapter own?
6. Why must filter pushdown check `NULL`, collation, and volatility?
7. Which statistics and capabilities does a cost-based optimizer need?
8. How does the planning context differ from the execution context?
9. What preconditions are required before retrying a write operation?
10. Why do plan caches and result caches have different invalidation rules?
11. Which tests prove that an optimizer preserves semantics?
12. How can a new connector be added without modifying the core?

A DSL engine scales cleanly when each layer has one responsibility and a clear contract. The optimizer transforms models via provable rewrites; the planner selects operators from capabilities and cost; the executor coordinates a run; and adapters talk to external systems. Maintaining these boundaries makes it possible to swap backends, extend rules, and tune performance while keeping semantics, side effects, and testability under control.
