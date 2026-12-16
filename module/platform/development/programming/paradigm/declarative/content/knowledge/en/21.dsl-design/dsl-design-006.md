# Representing Specifications as Data Instead of Executing During Construction

A DSL (*Domain-Specific Language*) can let users describe queries, rules, workflows, or desired states using familiar function calls. When designing a DSL, you must decide whether those calls perform work immediately or produce a description that can be inspected and executed later.

If a DSL executes eagerly during construction, each call typically causes side effects or computes partial results right away. This is simple for small operations, yet makes it hard to analyze full intent, optimize, validate before running, persist, dispatch to another executor, or explain how a result was produced.

If a DSL represents specifications as data, builder calls construct a structure such as an AST (*Abstract Syntax Tree*) or query plan. That structure describes **what to do**, while a separate stage decides **how and when to execute it**. The system can type-check, validate capabilities, optimize, translate to another dialect, log, store, or execute the specification once construction is complete.

This is a foundational technique in declarative programming: separating the description of intent from the execution of intent.

## 1. Two Interpretations of a DSL Call

Consider an API with the syntax:

```java
query.from("orders")
    .where("status = 'PAID'")
    .select("order_id", "total");
```

On the surface, we do not yet know what this call does. There are two very different designs.

**Eager execution:** `from` opens a connection or loads data, `where` filters rows, and `select` projects columns and may return data immediately. Each step depends on the previous step's result.

**Constructing a specification (deferred/staged execution):** the calls create nodes describing the `orders` source, the predicate `status = PAID`, and the projection of `order_id` and `total`. No query has been sent to the database yet. A separate command such as `execute()` or `compile()` moves the specification to the next stage.

```mermaid
flowchart LR
    A[DSL builder calls] --> B[Specification / AST]
    B --> C[Validate]
    C --> D[Normalize and optimize]
    D --> E[Plan or compile]
    E --> F[Executor]
    F --> G[Result]
```

The difference lies at the execution boundary. When the builder only produces data, callers can inspect, validate, transform, or save the specification before any query or side effect occurs.

## 2. Specifications Are Structured Data

A specification should not be just a raw string containing statements. It can be represented as typed nodes:

- `TableScan("orders")`: reads a data source.
- `Filter(predicate)`: keeps rows satisfying a condition.
- `Project(fields)`: selects output fields.
- `Join(left, right, condition)`: combines two sources.
- `Sort(input, keys)`: orders results.
- `Limit(input, count)`: bounds row count.

Example structure:

```text
Project(
  input = Filter(
    input = TableScan("orders"),
    predicate = Equal(Column("status"), Literal("PAID"))
  ),
  fields = [Column("order_id"), Column("total")]
)
```

This is a data tree describing transformations. It has not read any table, opened any connection, or returned any data rows.

### 2.1. ASTs Differ from Command Strings

With a raw SQL string, finding all filter conditions or reordering operations requires re-parsing text. With an AST, predicates and projections are already distinct typed nodes with explicit parent-child relationships.

An AST makes it possible to:

- Traverse structure without ad-hoc string parsing.
- Validate column names, data types, and operators.
- Detect duplicate or contradictory conditions.
- Normalize expressions and optimize safely.
- Produce diagnostics attached to specific nodes.
- Generate SQL, logical expressions, or different execution plans.

Strings remain useful at input/output boundaries, while internal structures should be rich enough to represent the semantics promised by the DSL.

### 2.2. Specifications Can Be Traversed Like Data

When a specification is an object tree, tooling can print the tree, count joins, locate predicates accessing sensitive fields, estimate complexity, or check whether a query limits result size. These analyses run without executing the real query.

## 3. Distinguishing Construction, Compilation, and Execution

A DSL can have multiple stages with distinct responsibilities:

| Stage | Responsibility | Any business side effects? |
|---|---|---|
| Build/construct | Create specification objects from DSL calls | Typically no |
| Parse | Transform DSL text into an AST | No, if the parser is pure |
| Validate | Check structure, types, permissions, and static capabilities | Typically no |
| Normalize | Convert equivalent forms into canonical shape | No |
| Optimize | Transform plans while preserving semantics | Should not |
| Plan/compile | Select operators and generate executor representation | Usually no business execution yet |
| Execute | Run queries, rules, or actions | Possible |
| Commit/publish | Confirm changes or emit external results | Yes |

This boundary lets users know exactly when data is read, resources are allocated, or external state changes.

### 3.1. Not Every Stage Needs a Separate Public API

A small library might only expose `build()` and `execute()`, yet internally it should still preserve boundaries between validation, planning, and execution. As the system grows, those stages can be exposed as separate APIs.

### 3.2. Method Names Must Signal Execution Timing

Names like `where`, `select`, and `join` typically indicate adding an operation to a specification. Names like `execute`, `collect`, `subscribe`, `commit`, or `publish` signal an execution or side-effect boundary.

Never let a method named `filter()` silently query the network or write to a database. If a method performs I/O, its name and documentation must make that explicit.

## 4. A Typed AST in Java

Sealed interfaces and records can model a finite set of nodes. The following example requires Java 17 or later:

```java
sealed interface Expr
    permits Column, Literal, Equal, GreaterThan, And {}

record Column(String name) implements Expr {}

record Literal(Object value) implements Expr {}

record Equal(Expr left, Expr right) implements Expr {}

record GreaterThan(Expr left, Expr right) implements Expr {}

record And(Expr left, Expr right) implements Expr {}
```

A predicate can be constructed as data:

```java
Expr paidOrder = new And(
    new Equal(new Column("status"), new Literal("PAID")),
    new GreaterThan(new Column("total"), new Literal(0))
);
```

This expression has not touched a database. It simply creates an object describing a condition. A validator can verify that the `status` column exists and that `total`'s type is comparable with a numeric literal.

### 4.1. Builder API Hides AST Details

Users do not have to instantiate nodes manually:

```java
PredicateSpec predicate = allOf(
    eq(column("status"), value("PAID")),
    gt(column("total"), value(0))
);
```

Functions `allOf`, `eq`, `column`, and `value` create immutable objects underneath. The builder keeps the DSL readable; the AST preserves an analyzable structure.

### 4.2. Use Specific Types Instead of `Object` When Possible

The example above uses `Object` for literals to stay concise, but a production implementation should use more explicit literal types such as `StringLiteral`, `DecimalLiteral`, `BooleanLiteral`, `TimestampLiteral`, or a `TypedValue`. That enables the type checker to catch type errors before runtime.

## 5. Typed DSLs: Letting Data Types Guard Specification Structure

A typed DSL can prevent certain invalid structures at compile time. For example, a query builder can distinguish data sources, Boolean expressions, and value expressions:

```java
interface ValueExpr<T> {}

interface PredicateExpr extends ValueExpr<Boolean> {}

record Eq<T>(ValueExpr<T> left, ValueExpr<T> right)
        implements PredicateExpr {}
```

With this signature, `Eq<T>` requires both sides to share type `T`. Users cannot easily compare a `String` with an `Integer` unless the builder provides an explicit conversion.

### 5.1. Compile-Time Type Checking vs. Runtime Validation

Java's type system checks only what the API expresses statically. Database schemas can change, column names can come from configuration, or DSL text can be loaded from files. Therefore, runtime validation against live metadata is still necessary.

A solid design combines:

- Generic types to prevent structural mismatches at compile time.
- Schema metadata to verify real columns and types.
- Runtime validation to check permissions, capabilities, and environment limits.

### 5.2. Type Erasure and Domain Types

Java generics undergo type erasure at runtime. If an executor needs actual data types to bind parameters or generate SQL, the DSL must preserve explicit type tokens, metadata, or schema references—it cannot always infer them from generic parameters at runtime.

## 6. Query DSL Example That Does Not Query During Construction

A query specification can contain source, predicate, and projection:

```java
record QuerySpec(
    String source,
    List<String> selectedFields,
    Expr predicate
) {}

QuerySpec spec = new QuerySpec(
    "orders",
    List.of("order_id", "total"),
    new Equal(new Column("status"), new Literal("PAID"))
);
```

Creating `spec` only allocates objects. No SQL has been sent to the database. An executor can process this object in a later step:

```java
QueryPlan plan = planner.plan(spec, schemaRegistry);
List<Row> rows = executor.execute(plan, connection);
```

API names `planner` and `executor` are illustrative. The essential point is that the builder holds no connection and performs no I/O while constructing the specification.

### 6.1. Specifications Can Be Printed or Inspected

```java
String debugView = specPrinter.print(spec);
```

`debugView` can render the query in a human-readable format. This is a view for inspection, not necessarily a stable serialization format. Never use debug strings as cache keys or storage protocols without a versioning contract.

### 6.2. One Specification Can Have Multiple Executors

The same `QuerySpec` can be:

- Generated into SQL for PostgreSQL.
- Generated into SQL for another DBMS if semantics match.
- Turned into an in-memory processing pipeline.
- Turned into a remote query sent to an analytics service.

This holds only when each executor supports the required capabilities and provides equivalent semantics for the operators used.

## 7. Deferred Execution and When Data Is Read

Deferred execution means constructing a pipeline or specification first and executing it later. Execution timing affects which data state is observed.

Example:

```java
QuerySpec spec = query()
    .from("orders")
    .where(eq(column("status"), value("PAID")))
    .select("order_id", "total");

// Between these two steps, the database may change.

List<Row> result = executor.execute(spec);
```

Data is read when `execute` runs, not when `where` is called. If a consistent snapshot is needed, the executor must run within an appropriate transaction or snapshot. Holding onto a specification longer does not hold onto a data snapshot.

### 7.1. Immutable Specifications

Immutable specifications allow:

- Safe reuse across multiple threads.
- Stable hashes or cache keys.
- Comparing two versions of a specification.
- Preventing unexpected mutation after validation.
- Sharing between compiler and executor.

If a builder is mutable for ergonomics, produce an immutable specification when `build()` completes. Thereafter, the executor must not mutate the input object.

### 7.2. Reuse Does Not Mean Reusing Results

The same specification can be executed repeatedly. Yet each run may read different data, use different permissions, or run in a different transaction. For reproducible results, freeze the data snapshot, parameters, schema, and relevant execution context.

## 8. Java Streams: Lazy Pipelines Are Not Independent ASTs

Java Streams illustrate part of deferred execution:

```java
Stream<Order> paidOrders = orders.stream()
    .filter(Order::isPaid)
    .map(Order::normalize);

// Intermediate operations have not traversed the data yet.

List<Order> result = paidOrders.toList();
```

Intermediate operations like `filter` and `map` are typically lazy; terminal operations like `toList`, `count`, or `forEach` trigger the pipeline.

However, a Java Stream is not automatically an AST that can be inspected or serialized the way a DSL query object can. Lambdas like `Order::isPaid` are executable code; the Stream API provides no general contract to inspect lambda logic, translate it into SQL, or ship it to a remote executor.

Distinguish between:

- **Lazy computation:** deferring execution until a terminal operation runs.
- **Specification as data:** representing logic with structured data nodes so it can be inspected, validated, transformed, or serialized.

A DSL can adopt a Stream-like builder syntax while still needing dedicated expression objects if it must analyze intent rather than just store lambdas.

## 9. Expression Trees vs. Executable Lambdas

Suppose you need to describe the condition `age >= 18`.

Java lambda:

```java
Predicate<Person> adult = person -> person.age() >= 18;
```

Expression data:

```java
Expr adultExpression = new GreaterThan(
    new Column("age"),
    new Literal(17)
);
```

The lambda can be invoked directly on a `Person` object, yet there is no standard API to extract its internal expression structure. The expression tree explicitly captures the column, operator, and literal; the compiler can inspect it and generate corresponding SQL.

### 9.1. When Are Lambdas Still a Good Choice?

If logic runs strictly inside the same JVM, needs to call business methods directly, and requires no inspection or translation to external executors, lambdas are usually simpler. Do not create an AST merely because everything can theoretically be modeled as an AST.

### 9.2. When Is Expression Data Needed?

Expression data fits when you need to:

- Generate database queries.
- Persist rules and re-run them later.
- Inspect or explain policies.
- Optimize expressions.
- Dispatch the same specification to multiple executors.
- Transmit specifications across processes or networks.
- Enforce allowlists and safety bounds.

## 10. Interpreter: Executing an AST with a Dedicated Engine

When a specification is data, an interpreter can traverse nodes and compute outcomes. Example with a small arithmetic AST:

```java
sealed interface ArithmeticExpr
    permits NumberLiteral, Add, Multiply {}

record NumberLiteral(long value) implements ArithmeticExpr {}
record Add(ArithmeticExpr left, ArithmeticExpr right)
    implements ArithmeticExpr {}
record Multiply(ArithmeticExpr left, ArithmeticExpr right)
    implements ArithmeticExpr {}

static long evaluate(ArithmeticExpr expr) {
    return switch (expr) {
        case NumberLiteral n -> n.value();
        case Add a -> evaluate(a.left()) + evaluate(a.right());
        case Multiply m -> evaluate(m.left()) * evaluate(m.right());
    };
}
```

This is a Java 21 example because pattern matching for `switch` was finalized in Java 21. On Java 17, you can implement it with `instanceof` patterns or a visitor. `long` carries Java's silent overflow semantics; if the domain requires overflow detection, the evaluator must use `Math.addExact`/`multiplyExact` or another numeric type.

An AST can be executed in several ways:

- An interpreter evaluating nodes directly.
- A compiler lowering the AST to bytecode or machine code.
- A translator converting the AST to SQL or another DSL.
- A planner creating an operator graph for a distributed engine.

Choosing which mechanism to use is the executor's responsibility; the specification does not need to embed execution algorithms.

## 11. Validating Before Executing

Separating specification from execution allows validation before touching resources.

Validation steps can include:

1. AST structure is valid and no nodes have missing fields.
2. Table, column, rule, or resource names exist.
3. Operand types are compatible.
4. Operators and functions belong to the capability profile.
5. The caller is authorized for the data sources and requested effects.
6. Tree depth, node count, join count, and query bounds fit within quotas.
7. The specification contains no forbidden effects under the active execution mode.

For example, a read-only query can be rejected if its AST contains `Delete`, `Update`, or side-effecting functions. Rejecting during validation prevents running partway through before discovering an operation is disallowed.

### 11.1. Validation Does Not Replace Runtime Enforcement

Access rights, quotas, or resource states can change between validation and execution. The executor must still re-verify dynamic checks at execution time. Static validation is not a permanent permission pass.

### 11.2. Diagnostics Should Point to Source Nodes

If the AST is parsed from DSL text, every node should retain source range or origin metadata. When the validator detects an `unknown column`, it can pinpoint the exact expression that produced that node.

## 12. Normalizing and Optimizing Specifications Before Execution

Once logic is structured data, an optimizer can transform the tree without manipulating text strings.

Example:

```text
Filter(
  Filter(TableScan("orders"), status = "PAID"),
  total > 0
)
```

can be normalized to:

```text
Filter(
  TableScan("orders"),
  AND(status = "PAID", total > 0)
)
```

Possible transformations include:

- Merging stacked filters.
- Pruning unused projections.
- Constant folding.
- Eliminating identity nodes.
- Pushing predicates closer to data sources when semantics allow.
- Choosing join orders or operator implementations.

### 12.1. Optimizations Must Preserve Semantics

Not every transformation that looks syntactically equivalent is safe. SQL has three-valued logic; floating point has rounding error; expressions can have side effects or observable failures. The optimizer may only apply rules verified for the corresponding node types and execution model.

### 12.2. Keep Both Original and Optimized Versions

For diagnostics, debugging, or auditing, retain the original specification and produce the optimized plan separately. Do not overwrite the authored specification with the optimized AST, because users need to inspect original intent and node origins.

## 13. Query Plans Are a Stage Downstream of Specifications

A specification describes domain-level intent: filter paid orders, group by customer, sum revenue. A query plan describes how the executor intends to run it: index scan, hash join, sort, aggregate, or remote exchange.

```mermaid
flowchart TD
    A[Domain specification] --> B[Type and semantic validation]
    B --> C[Logical plan]
    C --> D[Logical optimization]
    D --> E[Physical planning]
    E --> F[Physical operators]
    F --> G[Execution]
```

Separating the two layers allows the same specification to be planned differently depending on database statistics, indexes, partitions, worker availability, or executor capabilities.

### 13.1. Specifications Should Not Include Physical Details Prematurely

If a DSL author must choose between `HashJoin` and `NestedLoopJoin` in every query, they are describing implementation rather than intent. Hints can be allowed when needed, but hints should remain separate from mandatory semantics and the executor may ignore or reject them per the contract.

### 13.2. Logical Plan vs. Physical Plan

A logical plan captures operational meaning independently of implementation. A physical plan selects concrete operators, ordering, and resources. Both are inspectable data; only the physical executor performs real work.

## 14. Serializing and Storing Specifications for Later Execution

Because specifications are in-memory objects, they can be persisted or sent across processes via serialization. This enables:

- Storing rules and workflows.
- Re-running scheduled reports.
- Dispatching queries to remote workers.
- Auditing approved specifications.
- Diffing revisions and reproducing executions.

Illustrative JSON representation:

```json
{
  "language": "report-query",
  "version": 2,
  "node": {
    "type": "filter",
    "input": {"type": "scan", "source": "orders"},
    "predicate": {
      "type": "eq",
      "left": {"type": "column", "name": "status"},
      "right": {"type": "string", "value": "PAID"}
    }
  }
}
```

### 14.1. Schema Versioning

When new nodes or fields are added, the serialization format needs versioning. Decoders must know how to handle older versions: support them directly, migrate them, or reject them with clear diagnostics.

Do not serialize Java objects using mechanisms tied to internal classes and treat that as a long-term format. A wire format with an explicit schema and version is better suited for persistence and cross-version communication.

### 14.2. Serialization Does Not Mean a Specification Is Safe

A JSON AST can contain function IDs, resource references, or expensive expressions. The decoder must validate the schema, enforce size/depth limits, allowlist node types, and verify authorization before execution.

Never deserialize arbitrary objects from untrusted sources using mechanisms that can instantiate arbitrary classes or invoke unexpected code.

## 15. Builder API: Creating Clear, Immutable Structures

A Builder lets users construct specifications without invoking individual AST node constructors directly.

Illustrative API:

```java
QuerySpec spec = Query.from(Orders.TABLE)
    .where(Orders.STATUS.eq("PAID"))
    .where(Orders.TOTAL.gt(Money.of("0", "VND")))
    .select(Orders.ID, Orders.TOTAL)
    .build();
```

Each `where` call returns a new builder or updates a mutable builder; `build()` creates an immutable specification. Implementation should be consistent and execute no queries during construction.

### 15.1. Immutable Builders

An immutable builder returns a new builder instance on each call. This supports safe sharing and prevents concurrent mutation, though it allocates intermediate objects. For large DSLs, use an internally mutable builder that freezes upon `build()`.

### 15.2. Never Let Builders Hold Open Resources

A builder must never open connections, hold transactions, subscribe to streams, or acquire locks just to assemble a specification. Resources should only be allocated at the `execute`/`subscribe`/`commit` stage with explicit lifecycles.

### 15.3. Fluent APIs Are Not Automatically Declarative

A fluent call chain can still be imperative if each call triggers immediate side effects. Declarativeness depends on API semantics, not on dots and method chaining.

## 16. Separating Specifications from Execution Context

A specification describes computation or intent. Execution context provides what is needed to run it:

- Connection or session.
- Tenant and security principal.
- Transaction manager.
- Clock or reference timestamp.
- Quotas, timeouts, and cancellation tokens.
- Executor capability profile.
- Metrics, tracing, and audit context.

Never embed credentials or connection objects inside a specification. The same specification can execute under multiple contexts; permissions and resources must be supplied at runtime.

### 16.1. Parameter Binding

Values that vary across runs should be modeled as parameter nodes rather than concatenated into strings:

```text
Filter(
  TableScan("orders"),
  Equal(Column("customer_id"), Parameter("customerId", Long))
)
```

At execution time, the context supplies `customerId`. Parameter binding enables plan reuse and prevents SQL injection. Table and column names are usually identifiers that cannot be bound as literal parameters; identifiers must be resolved via schema/allowlists and quoted according to the dialect.

## 17. Composition: Combining Specifications Without Running Them

When specifications are data, smaller sub-specifications can be built and composed into larger ones:

```java
PredicateSpec isPaid = eq(column("status"), value("PAID"));
PredicateSpec isLarge = gt(column("total"), value(1_000_000));

QuerySpec report = query("orders")
    .where(and(isPaid, isLarge))
    .select("order_id", "total")
    .build();
```

`isPaid` and `isLarge` are reusable data objects. They have not touched any data source. A compiler can merge them, type-check them, or inject tenant predicates before execution.

### 17.1. Composition Needs Clear Rules

When combining two specifications, define:

- Are they combined via `AND` or `OR`?
- Is operator ordering preserved?
- Do both sources share the same schema/type environment?
- Are there duplicate projections or aliases?
- Are there conflicting limits or orderings?
- How are node origins and source ranges preserved?

Never combine SQL or DSL text strings using arbitrary string concatenation. Compose ASTs using defined algebraic operations.

### 17.2. Injecting Policies in a Composition Layer

An application can attach tenant or authorization predicates to a specification before passing it to the executor. However, security predicates must be injected at a trusted boundary and the executor must still verify authorization. Never allow callers to strip protective conditions by submitting arbitrary ASTs.

## 18. Safety: Data ASTs Still Need Controls

Representing a specification as data does not automatically make it safe. An AST could request sensitive tables, call side-effecting functions, or generate extremely expensive queries.

Controls should include:

- Allowlisting supported node types and operators.
- Resolving tables, columns, and functions via a controlled schema registry.
- Binding literal values instead of concatenating strings.
- Checking tenant, authorization, and effects server-side.
- Limiting node count, depth, recursion, join count, and query timeout.
- Rejecting impure functions or disallowed side effects.
- Recording audit logs of specifications and execution contexts.
- Never trusting capability metadata self-reported by clients.

### 18.1. Denial of Service via Large Specifications

A valid AST can still be overly deep, overly wide, or trigger a massive Cartesian product. Parsers and validators need size bounds; planners need quotas; executors need timeouts, cancellation, and concurrency limits.

### 18.2. Never Let ASTs Call Arbitrary Java Methods

If a DSL permits a `CallMethod(className, methodName)` node, users can turn the DSL into arbitrary code execution. Instead, define a function registry with stable IDs, type signatures, declared effects, and explicit permissions.

## 19. Error Model and Source Locations

When a specification is an AST, diagnostics can attach directly to nodes:

- `UNKNOWN_FIELD`: field does not exist.
- `TYPE_MISMATCH`: incompatible operand types.
- `UNSUPPORTED_OPERATOR`: executor does not support the operator.
- `CAPABILITY_MISSING`: required feature missing.
- `RESOURCE_LIMIT`: specification exceeds bounds.
- `UNAUTHORIZED_SOURCE`: caller lacks permission to access the source.
- `EXECUTION_FAILURE`: failure during execution.

Each node should retain source ranges or origins if parsed from DSL text or files. When the compiler transforms the AST, propagate origins so diagnostics on optimized or generated nodes still point back to authoring locations.

If the specification was built via a Java API rather than text, attach source metadata such as builder name, module, or caller location at an appropriate level. Do not rely solely on stack traces, because optimization or async execution can lose the original call stack.

## 20. Testing: Building Must Not Execute; Execution Produces Results

Separating specification construction from execution establishes clean test boundaries:

| Test | What to verify |
|---|---|
| Builder test | DSL calls produce the expected AST structure |
| Immutability test | Specifications remain unchanged after `build()` |
| Validation test | Mistyped/unsupported nodes are rejected prior to execution |
| Optimizer test | Optimized plans preserve the semantics of original plans |
| Serialization round-trip | Encode/decode preserves structure and version |
| Executor test | Identical specifications return results per the contract |
| No-side-effect test | Building/inspecting/validating opens no connections and writes no data |
| Security test | ASTs cannot bypass allowlists, tenant isolation, or permissions |
| Cross-executor test | Compatible executors produce equivalent results |

### 20.1. Verifying No Execution Happens During Construction

Use a fake executor or spy to verify the builder performs no I/O:

```java
QuerySpec spec = Query.from("orders")
    .where(eq(column("status"), value("PAID")))
    .build();

assertThat(fakeExecutor.executionCount()).isZero();
```

Then invoke `execute(spec)` and verify the execution count increments exactly once. Tests should also check connection acquisition or repository calls if the builder has access to those dependencies.

### 20.2. Property-Based Testing for ASTs

Generate random valid ASTs within bounds and check invariants:

- Every node has a valid type.
- Serializing and deserializing preserves semantics.
- Normalization does not change evaluator results.
- Optimized plans are equivalent to unoptimized plans on sample datasets.
- Oversized ASTs are rejected before execution.

## 21. When Is Representing Specifications as Data Unnecessary?

Not every API needs an AST. If the goal is running a small in-process calculation, a lambda or regular method call can be clearer and far simpler.

Representing specifications as data has costs:

- Designing node schemas and versioning.
- Writing validators, visitors, serializers, and executors.
- Handling source mapping and diagnostics.
- Managing compatibility across executors.
- AST structures can be heavier than a simple lambda.

Use specification-as-data when you need inspection, optimization, serialization, auditing, authorization, or multi-environment execution. If you only need a one-off local calculation without those capabilities, a simpler abstraction is usually better.

## 22. Checklist for Designing a Specification-as-Data DSL

1. Do builder calls create data or perform immediate I/O/side effects?
2. Are boundaries between `build`, `validate`, `plan`, and `execute` clear?
3. Does the AST have sufficiently specific node types and semantics?
4. Are specifications immutable after `build()`?
5. Are literals and parameters explicitly typed, avoiding unsafe string concatenation?
6. Can specifications be inspected and printed without executing?
7. Does runtime validation check schemas, capabilities, permissions, and quotas?
8. Does the optimizer have semantics-preserving rules and preserve origins?
9. Are logical specifications separated from physical execution plans?
10. Does serialization have schema versions and a compatibility policy?
11. Is execution context separated from specifications with secrets kept outside?
12. Are node/function allowlists and depth/size limits enforced?
13. Does composition have clear operations and merge rules?
14. Do diagnostics include source locations or origin metadata?
15. Do tests prove builders do not execute and executors only run at expected boundaries?
16. Is a real AST needed, or do lazy lambdas suffice for the use case?

When a DSL represents specifications as data, builders create an inspectable model rather than executing eagerly. The AST captures intent and types; validators verify structure, schemas, permissions, and capabilities; optimizers transform under strict controls; planners choose how to run; and executors actually read, write, or trigger side effects. This clear boundary makes a DSL testable, persistable, portable, and runnable across multiple executors while letting users know precisely when a description turns into action.
