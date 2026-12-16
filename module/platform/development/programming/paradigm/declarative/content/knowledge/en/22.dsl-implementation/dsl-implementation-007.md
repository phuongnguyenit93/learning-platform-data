# Compiling Specifications into Execution Plans or Target Languages

## 1. From Declarative Intent to an Executable Program

A declarative specification describes conditions, relationships, constraints, or desired state. It does not necessarily prescribe every imperative instruction the runtime must run. To carry out the specification, the system must transform that description into a form a specific engine can process.

For example, the requirement:

~~~text
Find paid orders with total amount of at least 100 USD
created within the last 30 days.
~~~

can be compiled into:

- A SQL query for the database to filter data.
- A Java predicate to filter an in-memory collection.
- A logical expression fed into a rule engine or constraint solver.
- An execution plan consisting of scan, filter, join, and projection steps.

Similarly, a desired-state specification such as replica count equal to 3 can be compiled into a plan reconciling current state against target state.

This transformation process is commonly called compilation, translation, or lowering. The terminology varies by system, yet the shared goal is preserving the meaning of the specification in the target environment.

A good compiler must answer:

- Is the specification valid syntactically and type-wise?
- Which data or symbol does each name bind to?
- Does the backend support every operation?
- Should it generate a logical plan or target code?
- Which optimizations preserve semantics?
- How are runtime values passed in?
- How are results explained and traced back to source locations?
- How do we detect when a target cannot accurately represent the requirement?

## 2. Distinguishing Source, Plan, and Execution

Three concepts are often conflated:

| Concept | Role | Example |
| --- | --- | --- |
| Source specification | Intent described by the user | Order filtering condition |
| Logical plan | Operational structure at the semantic level | Scan, Filter, Join, Project |
| Physical plan or target program | How a specific backend executes | SQL, index scan, hash join, Java predicate |

Source answers what must be achieved. Logical plan describes the required data transformations. Physical plan or target program describes how an engine carries out those transformations.

SQL text is not necessarily a physical execution plan. Databases typically receive SQL, parse it, and optimize further to choose indexes, join algorithms, access order, and execution strategy. Similarly, a Java `Predicate` is only a conditional expression; the `Stream` runtime decides how to traverse the collection when a terminal operation is invoked.

For desired state, a compiled plan may simply enumerate the required changes. A separate controller or reconciler executes those changes.

## 3. Compilation Is Not Execution

A system should separate at least three phases:

1. **Compile:** validate source and produce a plan or target artifact.
2. **Bind:** supply runtime parameters and context to the plan.
3. **Execute:** send the plan to the engine or run the target program.

For example, a query can be compiled once:

~~~sql
SELECT id, total
FROM orders
WHERE status = ?
  AND total >= ?
~~~

Then `status` and `minimumTotal` are bound on each invocation. The same compiled query can be reused across many input values if schema, semantics, and backend remain compatible.

Separating compilation from execution enables validating specifications before production use, reusing plans, and controlling execution permissions.

## 4. General Compiler Pipeline

A typical pipeline:

~~~text
Declarative source
       |
       v
Lexing and parsing
       |
       v
Syntax tree / AST
       |
       v
Name resolution
       |
       v
Type and semantic checking
       |
       v
Typed AST
       |
       v
Lowering to intermediate representation
       |
       v
Normalization and optimization
       |
       v
Backend selection and capability checking
       |
       v
Target code or execution plan
       |
       v
Target validation and packaging
       |
       v
Bind runtime inputs
       |
       v
Execute in target engine
~~~

Not every compiler needs every distinct layer. Small DSLs may combine several steps. However, the responsibilities of each step still need clear boundaries so errors are caught in the right place.

## 5. Compiler Inputs Are Not Just Source Text

The meaning of a source can depend on extensive metadata:

- Schemas of objects, tables, or resources.
- Data types and domain types.
- Namespaces and symbol catalogs.
- Catalog of permitted functions.
- Measurement units and conversion rules.
- Null semantics and collation.
- Timezone, clock, and calendar.
- Backend dialect and supported capabilities.
- Grammar version and semantic contract.
- Permissions of the tenant or principal compiling.

The compiler must receive these inputs through an explicitly versioned context. Without a schema or function catalog, the compiler cannot verify that an identifier resolved properly.

Do not let the compiler silently read global state or the host machine's environment. Doing so causes the same source to compile into different outputs without any audit trail.

## 6. Parsing and AST

The parser transforms a source string into an Abstract Syntax Tree. The AST preserves expression structure independently of whitespace or line breaks.

Source example:

~~~text
order.status == PAID
and order.total >= minimumTotal
~~~

can produce the tree:

~~~text
And
  |
  +-- Equal
  |     +-- Field(order.status)
  |     +-- EnumValue(OrderStatus.PAID)
  |
  +-- GreaterOrEqual
        +-- Field(order.total)
        +-- Parameter(minimumTotal)
~~~

The AST should keep source spans including file, line, column, and offset. When the compiler finds a type error on a node, diagnostics can point directly to that expression in source.

The AST should also clearly distinguish field references, parameters, literals, function calls, operators, and declarations. Do not keep everything as strings for downstream stages to re-parse.

## 7. Name Resolution and Typed AST

Name resolution links names in the source to concrete symbols:

- Fields in a schema.
- Input parameters.
- Enum values.
- Registered functions.
- Other specifications or rules.
- Types or namespaces.

For example, the name `PAID` must resolve to `OrderStatus.PAID` if context determines it is an enum member of `OrderStatus`. If multiple candidates exist with no clear disambiguation rule, the compiler must report an ambiguous name.

The type checker attaches types to every node:

~~~text
Equal<Boolean>
  Field<OrderStatus>(order.status)
  EnumValue<OrderStatus>(PAID)

GreaterOrEqual<Boolean>
  Field<Money<USD>>(order.total)
  Parameter<Money<USD>>(minimumTotal)
~~~

After this step, the compiler can rule out many errors before generating target code. For example, `Mass` cannot be compared with `Money` unless an explicit conversion is defined.

## 8. Why Do We Need an Intermediate Representation?

An Intermediate Representation (IR) sits between the source language and backends. An IR helps the compiler decouple DSL semantics from syntactic details and target details.

If you translate source directly to SQL or Java inside the parser:

- The parser must know too much about backends.
- Every backend must re-implement name resolution and type checking.
- Shared optimization across multiple targets becomes difficult.
- Testing that two backends preserve identical semantics becomes difficult.
- Syntax changes can force modifications across every backend.

With an IR, a pipeline can be shared:

~~~text
DSL A ----\
           \
DSL B ------> Typed IR ---> SQL backend
           /             \-> Java backend
DSL C ----/                -> Solver backend
                          -> Desired-state backend
~~~

The IR does not have to be a single format. A system may have scalar IR, relational IR, rule IR, and resource/state IR, because these domains have distinct structures and semantics.

## 9. Designing Domain-Specific IRs

A relational IR may include:

| Node | Meaning |
| --- | --- |
| `Scan` | Read a relation |
| `Filter` | Keep rows matching a predicate |
| `Project` | Select or compute output columns |
| `Join` | Combine two relations |
| `Aggregate` | Group and compute aggregates |
| `Sort` | Order rows |
| `Limit` | Cap row count |
| `Distinct` | Remove duplicate rows |

Scalar IR describes expressions:

- Literals.
- Parameters.
- Field access.
- Comparisons.
- Boolean operators.
- Arithmetic operators.
- Casts or unit conversions.
- Function calls with resolved signatures.

Rule IR can carry conditions, decisions, priorities, and conflict policies. Resource IR can carry resource identities, desired attributes, dependencies, and lifecycle constraints.

Do not force a workflow with retries, compensation, and side effects into relational operators just to share a compiler. Separating IRs by domain keeps semantics understandable and backends controllable.

## 10. Example Logical Relational Plan

Specification:

~~~text
from orders
where status == PAID
  and total >= minimumTotal
select id, total
~~~

can lower to a logical plan:

~~~text
Project(id, total)
        |
Filter(status = PAID AND total >= :minimumTotal)
        |
Scan(orders)
~~~

This plan describes the relational result to produce. It does not yet decide whether the database uses a table scan or an index scan.

An optimizer can reorder operations when algebraic rules and semantics allow. For instance, projection can be pushed closer to scan to read only the needed columns.

## 11. Lowering: Translating High-Level Constructs into Simpler IR

Lowering replaces a high-level construct with more primitive constructs while preserving semantics.

For example, a DSL with:

~~~text
between(order.total, 100 USD, 500 USD)
~~~

can be lowered to:

~~~text
order.total >= 100 USD
and order.total <= 500 USD
~~~

This is valid only if `between` is defined as inclusive of both endpoints. If `between` semantics are half-open or have special null handling, lowering must preserve that behavior.

Good lowering needs formal rules, tests, and source mapping. Never assume two similar-looking expressions are equivalent.

## 12. Desugaring and Normalization

Desugaring converts convenient syntax into core constructs. Normalization puts expressions into a standard form convenient for optimization or comparison.

Example:

~~~text
not (A or B)
~~~

can normalize to:

~~~text
not A and not B
~~~

by De Morgan's law if logic is two-valued and node semantics permit this transformation.

In three-valued logic, or when side effects or observable exceptions exist, equivalence must be checked separately. An algebraic law true in pure Booleans is not automatically true for every DSL.

## 13. Target Backends and the Capability Model

Each backend should advertise its capabilities:

| Capability | SQL backend | Java backend | Solver backend |
| --- | --- | --- | --- |
| Scalar comparison | Yes | Yes | Yes |
| Relational join | Yes | Possible via collections | Model-dependent |
| Decimal arithmetic | Per dialect/type | Per Java type | Per supported theory |
| Null logic | SQL three-valued | Must be modeled | Must be encoded |
| Regex | Per dialect/extension | Per permitted library | Restricted |
| Recursive rules | Per CTE/engine | May need custom runtime | Solver-dependent |
| Side effects | Via procedures/extensions | Can invoke code | Usually unsuitable |

The capability model should be inspectable data, not flags scattered inside code generators.

Before compiling, the compiler matches IR nodes against the target's capabilities. If a backend lacks support for a construct, it can:

- Lower to an equivalent construct.
- Pick another backend.
- Partition the plan into multiple stages.
- Report an unsupported-operation error.

Never emit approximate SQL or drop a predicate just to push compilation through.

## 14. Backend Selection and Partitioning

One specification can be executed across multiple engines:

- Database handles scans, joins, and aggregations.
- Java handles a domain function that cannot be pushed down to the database.
- A constraint solver solves part of the constraints.
- A service adapter reads resource metadata.

The compiler can split the plan into stages:

~~~text
Database stage
  Scan -> Filter -> Project
       |
       v
Application stage
  Domain calculation -> Decision
       |
       v
Solver stage
  Constraint check
~~~

Partitioning must consider:

- How much data must move?
- Does transferring across backends expose sensitive data?
- Are semantics equivalent across stages?
- Can a consistent snapshot be maintained?
- What is the serialization/deserialization cost?
- Which stage is the bottleneck?

Pushing all logic to the database is not always best. Holding all data in the JVM can also exhaust memory. Choose split points based on capabilities, semantics, and cost.

## 15. Compiling to SQL

Given the logical plan:

~~~text
Project(id, total)
  Filter(status = PAID AND total >= :minimumTotal)
    Scan(orders)
~~~

The SQL backend can generate:

~~~sql
SELECT o.id, o.total
FROM orders AS o
WHERE o.status = ?
  AND o.total >= ?
~~~

Values `PAID` and `minimumTotal` must be passed via bind parameters or an equivalent parameter mechanism. Never interpolate user input directly into SQL strings.

The backend must map IR types to appropriate SQL types. For example, `Money` can be represented by `DECIMAL` paired with a currency column, or a normalized domain structure. The chosen representation affects comparisons and indexing.

## 16. Parameter Binding and Distinguishing Identifiers from Values

Parameter binding is for values:

~~~sql
WHERE status = ?
  AND total >= ?
~~~

Table names, column names, schemas, or sort directions generally cannot be replaced by bind parameters. If the DSL allows selecting a field:

~~~text
sort by requestedField
~~~

the compiler must resolve `requestedField` against the schema catalog and allow only allowlisted identifiers. Never interpolate arbitrary field names directly into SQL.

Parameter binding helps:

- Prevent SQL injection via values.
- Decouple the plan from specific data.
- Increase prepared-statement reuse.
- Preserve type metadata during binding.

However, bind parameters do not by themselves protect dynamic identifiers or flawed query-assembly logic. Those must still be constructed from a validated AST.

## 17. SQL Dialects and Feature Negotiation

Databases vary in:

- `LIMIT`/`OFFSET` or `FETCH` syntax.
- `Boolean` types.
- JSON operators.
- Array semantics.
- Regex functions.
- Date/time functions.
- Recursive CTEs.
- Null ordering.
- Collation.
- Generated columns and index features.

A SQL backend needs a dialect profile with a concrete version. The compiler can use capabilities to pick a compatible lowering.

If a feature has no equivalent representation on the active dialect, reject it or pick a proven-correct fallback. Never drop a feature or change meaning silently.

## 18. SQL `NULL` and Three-Valued Logic

SQL uses `TRUE`, `FALSE`, and `UNKNOWN` when expressions involve `NULL`. For example:

~~~sql
NULL = 10
~~~

evaluates to neither `TRUE` nor `FALSE`, but `UNKNOWN`.

If the DSL uses two-valued Booleans, the compiler cannot always translate predicates directly to SQL without considering nullability. It may need to:

- Guarantee via schema that fields are `NOT NULL`.
- Add explicit `IS NOT NULL` conditions.
- Lower `Option` checks to `IS NOT NULL`.
- Model `UNKNOWN` in the IR.
- Reject translation if semantics cannot be preserved.

DSL example:

~~~text
isPresent(customer.middleName)
and customer.middleName == "An"
~~~

must be lowered faithfully according to `Option` semantics. One backend must not return `UNKNOWN` while another returns `FALSE` if the application distinguishes those outcomes.

## 19. Compiling to Java Predicates or Streams

A type-checked predicate can compile into Java:

~~~java
Predicate<Order> eligible =
    order -> order.status() == OrderStatus.PAID
        && order.total().compareTo(minimumTotal) >= 0;
~~~

Then:

~~~java
List<Order> result = orders.stream()
    .filter(eligible)
    .toList();
~~~

The compiler can generate lambda source, bytecode, or an evaluator executing directly on the typed IR. Code generation is unnecessary if an interpreter is already fast enough and easier to control.

If generating code, generate strictly from a validated AST/IR. Never use `eval` or compiler invocations to execute arbitrary user strings.

## 20. Differences Between Java Predicates and SQL Predicates

A Java `Predicate` returns a two-valued `boolean` unless it throws an exception. A SQL predicate can evaluate to `UNKNOWN`.

Java `String` comparison, `BigDecimal` arithmetic, timezones, nulls, and collection semantics can also differ from the database.

Java example:

~~~java
order.total().compareTo(minimumTotal) >= 0
~~~

is not equivalent to SQL:

~~~sql
total >= ?
~~~

if `total` can be `NULL` or `minimumTotal` has a different type or scale.

The Java backend must:

- Define a null policy.
- Use appropriate domain types.
- Specify rounding and overflow.
- Preserve evaluation order when observable.
- Avoid side-effecting functions when the optimizer may reorder.

## 21. Stream Laziness and Execution Timing

Java `Stream`s are typically lazy. Intermediate operations like `filter` and `map` only describe a pipeline; the terminal operation triggers data traversal.

~~~java
Stream<Order> selected = orders.stream()
    .filter(eligible);

List<Order> result = selected.toList();
~~~

Compilers emitting `Stream` pipelines must understand stream lifetimes, single-use consumption, and terminal-operation semantics.

Do not compile a specification into a pipeline with side effects inside predicates if the pipeline may short-circuit, run in parallel, or re-evaluate. Predicates should be pure and stable for the same input.

## 22. Compiling to Logic or Constraint Solvers

A constraint:

~~~text
age >= 18
and balance >= 0
and country in allowedCountries
~~~

can be translated into expressions for a logic engine or solver.

The compiler must determine:

- Whether each variable's domain is finite or infinite.
- Whether numbers are integer, real, or bit-vector.
- Whether strings, sets, and sequences are supported.
- What semantics quantifiers and negation have.
- Whether constraints can be solved in finite time.
- Whether solver outcomes are `SAT`, `UNSAT`, or `UNKNOWN`.

Not every predicate can translate to a constraint solver. Arbitrary functions or computations outside supported theories can make translation invalid.

## 23. Keeping Solver Results Meaningful

Solver outcomes are typically richer than true/false:

| Result | Meaning |
| --- | --- |
| `SAT` | At least one assignment satisfies all constraints |
| `UNSAT` | No assignment satisfies all constraints |
| `UNKNOWN` | Solver could not conclude within current bounds |
| `TIMEOUT` | Time budget exhausted |
| `ERROR` | Invalid input or theory |

If the application needs a concrete solution, the backend can return a model. If it needs to explain why no solution exists, an unsat core or diagnostics on conflicting constraints may be required.

Never turn `UNKNOWN` or `TIMEOUT` into `SAT` just to produce a default result.

## 24. Compiling into a Desired-State Plan

Desired-state specifications describe the target state to reach:

~~~yaml
service:
  name: checkout
  replicas: 3
  image: registry.example/checkout:v4
~~~

The compiler or planner can construct a typed desired-state model:

~~~text
Resource(Service, "checkout")
  replicas = 3
  image = "registry.example/checkout:v4"
~~~

Next, the reconciler compares this model against observed state to produce a change plan:

~~~text
Current replicas: 2
Desired replicas: 3
Plan: increase replica count by 1
~~~

Compiling desired state does not immediately mutate the system. It creates a reviewable model or plan. Applying the plan belongs to the execution/controller layer with separate authorization.

## 25. Idempotence and Reconciliation

A desired-state controller typically repeats:

1. Read desired state.
2. Observe current state.
3. Compute diff.
4. Generate or execute actions.
5. Re-observe until target state is achieved.

Reconciliation must be idempotent: running again with the same current state and desired state creates no unnecessary changes.

Plans should describe the target end-state rather than just a sequence of operations dependent on the previous run. For instance, setting replicas to 3 is generally safer to retry than an imperative command to increment replicas by 1 without inspecting current state.

## 26. Selecting Backends by Semantics and Cost

Backend selection can weigh:

- Does the backend support the operation?
- Do type/null/time semantics match?
- Where does the data currently reside?
- How large is the data?
- How expensive is network transfer?
- Does the backend have appropriate indexes or solver theories?
- Are transactions or snapshots required?
- Must results be deterministic?

A query can be pushed down to the database if predicates translate accurately. A function existing only in a domain service may need to execute in the application layer. Complex constraints may require a solver.

Do not pick a backend based on a single benchmark if it does not preserve semantics.

## 27. Optimization: Transform Only When Proven

A compiler can optimize via:

- Constant folding.
- Predicate simplification.
- Common subexpression elimination.
- Projection pruning.
- Predicate pushdown.
- Join reordering.
- Dead branch elimination.
- Partial evaluation.
- Parameter specialization.

Every optimization requires applicability preconditions. For example, you can simplify:

~~~text
status == PAID and true
~~~

to:

~~~text
status == PAID
~~~

if `true` is a Boolean literal and the expression has no extra semantics.

Do not reorder function calls with side effects, time dependencies, or observable exceptions as though they were pure predicates.

## 28. Constant Folding and Partial Evaluation

Constant folding precomputes expressions depending only on constants:

~~~text
maxItems = 10 * 2
~~~

can be replaced by:

~~~text
maxItems = 20
~~~

Partial evaluation fixes parameters known at compile time while retaining runtime-dependent parts.

For example, the schema version and function catalog are known at compile time; `order.total` is known only at runtime. The compiler can resolve functions and fields upfront, then generate a plan taking `order` at runtime.

Do not bake runtime secrets or personal data into compiled artifacts unless necessary. In particular, constant folding must never leak secret values into generated code, logs, or caches.

## 29. Predicate Pushdown

Predicate pushdown moves filters closer to the data source:

~~~text
Project
  |
Filter(status = PAID)
  |
Scan(orders)
~~~

can often run directly inside the database instead of loading all orders into the application.

However, pushdown is valid only if the database and the IR share identical semantics for that predicate. Differences to verify:

- Null semantics.
- Collation.
- Decimal precision.
- Timezone.
- Function behavior.
- Security/tenant filters.

If a predicate cannot translate faithfully, the compiler can keep that filter in the application stage and push down only the sub-parts proven equivalent.

## 30. Projection Pruning and Join Reordering

Projection pruning eliminates columns not needed for the output:

~~~text
Project(id, total)
  Filter(status = PAID)
    Scan(orders)
~~~

If the filter needs `status` while the output does not, the database only needs to read `id`, `total`, and `status`; it does not need to load the entire row.

Join reordering changes join order to shrink intermediate results. For pure inner joins, many orders may yield equivalent results. For outer joins, lateral joins, `LIMIT`, volatile functions, or null-sensitive conditions, reordering can alter results.

The optimizer must understand join kinds and semantics, never applying rules based solely on tree shape.

## 31. Cost-Based Optimization

A cost-based optimizer estimates plan costs:

- Expected row count.
- Predicate selectivity.
- Columns to read.
- Data size.
- Index availability.
- CPU, memory, and I/O.
- Network transfer.
- Function or solver cost.

Example:

~~~text
Plan A: scan 10 million rows, filter in application
Plan B: index scan 50 thousand rows, filter in database
~~~

Plan B can be cheaper with an appropriate index, yet the optimizer needs reliable statistics.

Never confuse estimated cost with actual runtime. Plans must be monitored via execution metrics and adjusted when data distributions shift.

## 32. Explain Plans and Explainability

A compiler should be able to present a plan prior to execution:

~~~text
Logical plan
  Project(id, total)
    Filter(status = :status AND total >= :minimum)
      Scan(orders)

SQL backend
  SELECT id, total
  FROM orders
  WHERE status = ?
    AND total >= ?

Parameters
  status: OrderStatus
  minimum: Money<USD>
~~~

Explain output should reveal:

- Which source node produced each plan node.
- Which backend was chosen.
- Which operations were pushed down.
- Which operations remain in the application.
- Parameters and their types.
- Which optimizations applied.
- Which capabilities are constrained.

Never include sensitive parameter values in default explain logs.

## 33. Source Mapping Across Multiple Lowerings

After multiple passes, one IR node may derive from several source expressions. Conversely, one source expression may emit multiple target nodes.

The compiler must track provenance:

~~~text
SQL predicate:
  total >= ?

Source:
  pricing.dsl:12:7
  order.total >= minimumTotal
~~~

Source maps support:

- Pinpointing type or unsupported-operation errors.
- Explaining why a rule fired.
- Linking SQL plans back to DSL source.
- Tracing generated code to specifications.
- Auditing when policy versions change.

Do not keep only line numbers after parsing. Maintain mappings across nodes that are cloned, folded, inlined, or split.

## 34. Determinism and Reproducible Compilation

The same source, compiler version, and compile context should produce equivalent plans.

To achieve this:

- Pin grammar and semantic versions.
- Pin schema and function catalog versions.
- Avoid depending on map iteration order.
- Never read system clocks or implicit environment variables.
- Normalize identifiers and literals.
- Specify the backend dialect/version explicitly.
- Use deterministic tie-breaking rules in the optimizer.

Two plans need not have identical node ordering if the compiler uses different optimizations, yet they must be semantically equivalent and explainable.

## 35. Plan Caches and Cache Keys

A plan cache avoids repeated compilation. Cache keys must capture every factor affecting semantics:

- Normalized source or source hash.
- Grammar/semantic version.
- Schema version.
- Function catalog version.
- Backend and dialect version.
- Type/unit catalog version.
- Compilation options.
- Tenant or security context if it affects visibility.

Do not cache solely by raw source text. The same source can resolve differently when schemas or function catalogs change.

Parameter values typically do not belong in the cache key when plans are parameterized. However, if the compiler specializes plans by literal value or selectivity, explicitly record the specialization context.

## 36. Invalidation and Lifecycle of Compiled Artifacts

A compiled plan can go stale when:

- The schema changes.
- A function is removed or changes semantics.
- A database dialect upgrades versions.
- A unit catalog changes.
- A new policy version is published.
- Tenant permissions change.

Artifacts need dependency metadata to know when recompilation is required. Do not rely purely on time-based expiration when exact dependency invalidation can be determined.

For published plans, decide whether to keep running the old version or recompile automatically. For policies governing business decisions, keeping immutable versions and publishing new versions usually aids auditing.

## 37. Transaction and Snapshot Consistency

Compilation typically does not read business data, whereas execution plans often require a consistent snapshot.

For example, a query determining eligibility relies on customer tier, order status, and account balance. If those are read at different times, the decision could rest on an inconsistent state.

The execution contract must specify:

- Transaction boundaries.
- Isolation levels.
- Snapshot timestamps or versions.
- Whether data sources share the same consistency model.
- Whether retries rerun the entire plan or just one stage.
- Whether the decision is persisted in the same transaction as subsequent actions.

The IR can express snapshot or consistency requirements, but backends must verify they can satisfy them.

## 38. Security During Compilation and Execution

The compiler and backends must enforce:

- Identifiers resolve only within authorized namespaces.
- Field access adheres to tenant and principal rules.
- Function allowlists.
- Query parameter binding.
- AST size and node-count caps.
- Recursion and depth limits.
- Solver timeouts and memory budgets.
- SQL statement timeouts.
- Generated code cannot access arbitrary runtime APIs.
- Plan artifacts are verified for origin and version.

Never let a DSL become a backdoor to reflection, filesystem, network, or processes. If external capabilities are needed, expose narrow APIs with permissions, timeouts, and auditing.

## 39. Distinguishing Compile-Time Errors from Runtime Errors

| Stage | Example | Handling |
| --- | --- | --- |
| Parse | Missing closing parenthesis | Fix source |
| Name resolution | Unknown field | Check schema/name |
| Type checking | `Mass` compared with `Money` | Fix expression or model |
| Lowering | Backend lacks operation support | Pick another backend or representation |
| Code generation | Invalid target artifact | Report compiler error |
| Binding | Missing required parameter | Supply runtime input |
| Execution | Database timeout | Retry or return error per policy |
| Decision | Valid condition leads to reject | Return business outcome |

A rejected decision is not a compiler error. Similarly, a solver returning `UNSAT` is not a syntax error. Accurate classification helps callers respond appropriately.

## 40. Testing the Compiler Layer by Layer

A compiler test suite should mirror the pipeline:

1. Parser tests: source builds the expected AST.
2. Resolution tests: identifiers point to the right symbols.
3. Type tests: valid/invalid operations are classified properly.
4. Lowering tests: high-level constructs lower to the right IR.
5. Optimization tests: rewrites preserve semantics.
6. Backend tests: IR generates the right target output.
7. Binding tests: parameters and types pass accurately.
8. Integration tests: target engines return expected results.
9. Security tests: identifiers, functions, and resource limits are enforced.
10. Compatibility tests: older versions retain published behavior.

Golden tests are helpful for comparing IR or generated SQL, yet do not replace execution-result verification.

## 41. Differential Testing Across Backends

If a specification can run on both SQL and Java, feed the same inputs and compare outcomes:

~~~text
Specification
   |                  |
   v                  v
SQL backend       Java backend
   |                  |
   v                  v
Database result   Predicate result
   |                  |
   +--------+---------+
            |
            v
      Compare outcomes
~~~

Tests should cover:

- `Null` or missing fields.
- Minimum/maximum boundaries.
- Varying decimal scales.
- Strings differing in casing.
- Unicode normalization.
- Timestamps across timezone boundaries.
- Empty collections.
- Unit conversions.
- Duplicate rows and join cardinalities.

When discrepancies surface, establish which semantics are canonical and fix the diverging backend or restrict supported expressions.

## 42. Property-Based and Metamorphic Testing

Property-based testing generates varied inputs automatically to verify invariants.

Examples:

- Compiling the same source and context produces semantically equivalent plans.
- Adding redundant parentheses does not alter AST semantics.
- Renaming a resolved alias to a fresh unique alias does not alter results.
- Varying parameter values does not change parameterized plan structure.
- Filter pushdown does not alter the result set.
- Equivalent unit conversions preserve decisions within the precision contract.

Metamorphic tests check relationships across runs even when exact outcomes for arbitrary inputs are unknown beforehand.

## 43. Performance Testing and Plan Regression

Performance tests should measure:

- Compile latency.
- Plan cache hit/miss ratios.
- IR node count.
- Optimization duration.
- Generated query size.
- Database execution time.
- Rows scanned vs. rows returned.
- Memory and network transfer.
- Solver runtime.
- Application evaluation time.

Plan regressions can occur when statistics, schemas, or compiler versions change. Recording explain plans and metrics across versions exposes when the optimizer chooses worse plans.

Do not optimize around one tiny fixture and extrapolate to production data. Use representative data distributions and test worst cases.

## 44. End-to-End Example: Compiling a Query DSL to SQL

### Source Specification

~~~text
query EligibleOrders {
  from Order as order
  where order.status == OrderStatus.PAID
    and order.total >= parameter.minimumTotal
    and order.createdAt >= parameter.since
  select order.id, order.total
}
~~~

### Compile Context

~~~text
Schema:
  Order.id          : OrderId
  Order.status      : OrderStatus
  Order.total       : Money<USD>
  Order.createdAt   : Instant

Parameters:
  minimumTotal      : Money<USD>
  since             : Instant

Target:
  PostgreSQL dialect profile
~~~

### Logical IR

~~~text
Project
  fields: [Order.id, Order.total]
  |
Filter
  AND(
    Equal(Order.status, OrderStatus.PAID),
    GreaterOrEqual(Order.total, Parameter(minimumTotal)),
    GreaterOrEqual(Order.createdAt, Parameter(since))
  )
  |
Scan(Order)
~~~

### Generated SQL

~~~sql
SELECT o.id, o.total
FROM orders AS o
WHERE o.status = $1
  AND o.total >= $2
  AND o.created_at >= $3
~~~

Placeholder syntax depends on the driver and dialect. The backend must emit valid parameter syntax for the target.

### Bind Contract

| Parameter | Type | Runtime value |
| --- | --- | --- |
| `$1` | `OrderStatus` | `PAID` |
| `$2` | `Money<USD>` | `100.00 USD` |
| `$3` | `Instant` | Cutoff timestamp |

### Execute and Explain

The database may choose an index scan or sequential scan based on statistics and indexes. The compiler creates logical SQL; the database optimizer decides the physical plan. Explain output should link query nodes to source spans so operators can trace them.

## 45. Example: Same Specification to Java

If the same predicate must filter an in-memory collection:

~~~java
Predicate<Order> eligible = order ->
    order.status() == OrderStatus.PAID
        && order.total().compareTo(minimumTotal) >= 0
        && !order.createdAt().isBefore(since);

List<OrderSummary> result = orders.stream()
    .filter(eligible)
    .map(order -> new OrderSummary(order.id(), order.total()))
    .toList();
~~~

The compiler must ensure:

- `Money` comparisons use matching currency and decimal semantics.
- `createdAt` and `since` share timeline/precision.
- Null fields follow the contract.
- The predicate is pure and has no side effects.
- The projection produces the expected output type.

The SQL backend and Java backend can share the typed IR, yet each target requires its own type adapters and semantic rules.

## 46. Desired-State Plan Example

Source:

~~~yaml
deployment:
  name: checkout
  replicas: 3
  image: checkout:v4
~~~

Current state:

~~~yaml
deployment:
  name: checkout
  replicas: 2
  image: checkout:v3
~~~

The desired-state planner computes the diff:

~~~text
Resource: deployment/checkout

Changes:
  replicas: 2 -> 3
  image: checkout:v3 -> checkout:v4

Dependencies:
  image availability check

Plan status:
  requires approval before apply
~~~

The plan should express dependencies, preconditions, expected effects, and how drift is detected. The reconciler must handle retries and partial state if real-world operations do not complete atomically.

## 47. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Translating source directly to target string | Hard to check types and semantics | Use typed AST/IR |
| Assuming SQL text is a physical plan | Misunderstands how the DB executes | Distinguish logical and physical plans |
| Ignoring backend capabilities | Emits unsupported target code | Capability negotiation |
| Dropping unsupported predicates | Wrong results or data leaks | Reject or partition carefully |
| Interpolating values into SQL strings | SQL injection | Bind parameters |
| Silently altering null semantics | Backends return differing results | Model null in the IR |
| Reordering effectful expressions | Behavior changes | Optimize only pure expressions |
| Caching solely by source text | Stale plans on schema changes | Key cache by dependencies/versions |
| Omitting source mapping | Hard to debug generated plans | Provenance/source maps |
| Treating compile as execute | Hard to review and enforce permissions | Separate compile, bind, and execute |
| Reconciling via blind increment/decrement | Retries produce wrong state | Plan against desired/current state |

## 48. Compiler and Backend Implementation Checklist

Before putting a compiler into production, verify:

- Are the source grammar and semantic version pinned?
- Are schemas, types, and function catalogs versioned?
- Does the AST store source spans?
- Is name resolution deterministic?
- Does the type checker handle null, units, money, and time?
- Is the IR expressive enough for domain semantics?
- Do lowerings have formal rules and equivalence tests?
- Do backends explicitly declare capabilities?
- Are unsupported operations cleanly rejected?
- Are SQL values parameter-bound?
- Are dynamic identifiers allowlisted?
- Do Java predicates preserve laziness and purity contracts?
- Does the solver distinguish `SAT`, `UNSAT`, `UNKNOWN`, and `TIMEOUT`?
- Do desired-state plans ensure idempotence and preconditions?
- Does the optimizer avoid rewriting impure expressions?
- Do cache keys include schema/backend/function versions?
- Do plans provide explain output and source mappings?
- Are transaction/snapshot requirements preserved?
- Are differential, property, security, and performance tests in place?
- Do compile, bind, and execute have separate lifecycles and permissions?

## Conclusion

Compiling a declarative specification is the process of preserving meaning while translating from business-oriented descriptions into plans or languages a target engine can execute. Typed ASTs validate names and types; the IR decouples source from backends; lowering and optimization transform expressions; capability models verify that targets can represent requirements; and backends generate SQL, Java, solver inputs, or desired-state plans.

Most importantly, never trade away semantics to emit target code. Nulls, types, units, time, evaluation order, side effects, transactions, and access permissions must all be preserved or handled under an explicit contract. When the compiler keeps source mappings, versions, explain plans, and cross-backend equivalence tests, specifications can be reused across engines with consistent, traceable results.
