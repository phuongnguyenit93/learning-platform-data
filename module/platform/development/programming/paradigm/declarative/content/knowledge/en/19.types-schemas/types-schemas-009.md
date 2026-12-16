# Representing Executor Capabilities in Language Contracts

A declarative program describes desired results, rules, or state. The *executor* accepts that description, validates it, plans it, and produces results. However, not every executor supports the same set of features, data types, operators, execution models, or side-effect guarantees.

For example, two SQL engines may both accept `SELECT` and `JOIN` while differing on window functions, JSON types, `NULL` comparisons, collations, transaction isolation, or update syntax. Two engines for a DSL may both understand an expression while one supports streaming and the other handles only batch processing. If a program declares requirements without describing the capabilities it depends on, it may run in one environment yet fail or behave with different semantics in another.

A **language contract** must explicitly represent the capabilities an executor provides and the requirements a program needs. The contract helps determine where a program can run safely, which features it requires, which limits apply, and whether incompatibilities should raise errors or follow transformation rules.

## 1. What is an executor capability?

An executor is the component that carries out a declarative specification. Depending on the ecosystem, it may be:

- A database engine executing SQL.
- A stream runtime executing Java Stream pipelines or a data processing API.
- A logic engine solving facts and rules.
- A constraint solver finding solutions satisfying constraint sets.
- A DSL runtime interpreting or compiling domain expressions.
- A reconciler applying desired-state configurations to real resources.

An **executor capability** is an observable guarantee a program can rely upon: supported feature sets, processable data types, guaranteed semantics, execution models, permitted effects, and applied limits.

Examples:

| Executor | Advertisable capabilities |
|---|---|
| SQL engine | Recursive CTEs, window functions, JSON paths, specific transaction isolation |
| Stream runtime | Sequential/parallel execution, ordered streams, short-circuit operations |
| Logic engine | Recursion, negation, stratification, or a specific rule class |
| Constraint solver | Integer/real constraints, optimization objectives, problem size limits |
| Desired-state controller | Resource kinds, patch strategies, reconciliation, status conditions |
| DSL runtime | Supported operators, functions, effects, and grammar versions |

Capabilities are not merely internal details of how an engine is implemented. They must describe what program authors can rely upon when designing, validating, and deploying programs.

## 2. Language contracts have multiple layers

A contract should not list only syntax accepted by a parser. A program can parse cleanly yet fail to run because required data types, operators, or semantics are unsupported by the executor.

A contract can be divided into layers:

1. **Syntax/grammar:** which expression and statement structures are valid.
2. **Type contract:** data types, value domains, conversions, and compatibility rules.
3. **Operator/function contract:** which operators, built-in functions, aggregates, predicates, and extensions exist.
4. **Semantic contract:** evaluation rules, ordering, `NULL`, errors, overflow, time, and determinism.
5. **Execution contract:** batch/stream, sequential/parallel, distributed, cancellation, ordering, and backpressure.
6. **Effect contract:** allowed reads, writes, transactions, network, files, retries, and side effects.
7. **Resource contract:** limits on size, depth, memory, parameter counts, time, or concurrency.
8. **Compatibility contract:** language versions, capability versions, and compatibility rules.

These layers complement each other. JSON Schema can verify the structure of a descriptor or config, yet cannot prove the executor actually implements a function or honors published semantics.

## 3. Distinguishing syntax support from semantic support

A parser may recognize an expression that an executor cannot yet run. For instance, a DSL parser accepts:

```text
orders
  |> groupBy(customerId)
  |> window(orderBy = createdAt, preceding = 7d)
  |> sum(total)
```

Yet the executor may not support time-interval windows or aggregation over monetary types. Here:

- Syntax support: the expression is structurally valid.
- Type support: values and operators have compatible types.
- Capability support: can the executor perform the requested window and aggregate?
- Semantic support: does the executor apply the right interval rules, timezones, window bounds, and missing-value handling?

A reliable contract verifies all four layers before accepting a program to run. Parsing is only the first step.

## 4. Capability groups that should be modeled

### 4.1. Syntax and structural capabilities

This group describes language constructs the executor understands:

- Projection, filtering, joins, grouping, and ordering.
- Nested expressions, lambdas, recursion, or subqueries.
- Pattern matching, rule declarations, or constraint blocks.
- Schema references, imports, and module composition.
- Syntax versions or dialects.

Avoid coarse flags like `supportsAdvancedQuery = true`. Split into stably named capabilities such as `query.join.left`, `query.window.basic`, or `logic.recursion.linear`, so programs require only what they actually use.

### 4.2. Data type capabilities

An executor may support a type only within certain ranges or precision:

- 32-bit or 64-bit integers.
- Decimals with maximum precision/scale.
- Timestamps with or without timezones.
- JSON objects, arrays, and path operations.
- Binary, UUID, enums, ranges, or geometry.
- Ordered or unordered collections.

Type capabilities should describe domains and semantics, not just type names. For example, `decimal` may be supported up to precision 18; a program requiring precision 30 cannot be treated as compatible.

### 4.3. Operator and function capabilities

An engine may support `SUM` yet not custom aggregates; `JOIN` yet not lateral joins; numeric comparisons yet not locale-aware collation.

Describe functions by identifier, type signature, and semantics:

```text
function: money.add
inputs: [Money(currency), Money(currency)]
output: Money(currency)
semantics:
  currencies_must_match: true
  rounding: none
```

Signatures and semantics matter more than simply saying "supports `add`." Two implementations with the same function name may differ on rounding rules or overflow handling.

### 4.4. Execution model capabilities

An executor may provide:

- Batch processing.
- Streaming and bounded buffering.
- Sequential or parallel execution.
- Distributed execution.
- Incremental recomputation.
- Cancellation and timeouts.
- Backpressure.
- Deterministic ordering or partial ordering guarantees.

These capabilities affect how programs are authored and restrict side effects. For example, a pipeline with side effects must not assume single-pass encounter order when the executor is permitted to parallelize.

### 4.5. Effect and transaction capabilities

An executor may be read-only, or may write, perform network calls, emit events, and manage transactions. Contracts must describe:

- Which effects are permitted.
- Whether transactions exist.
- Supported transaction scope and isolation.
- Whether rollback or compensation exists.
- Whether operations are idempotent.
- Whether automatic retries occur and under what conditions.
- Whether atomicity holds across multiple resources.

Do not infer an executor supports transactions simply because it supports writes. Writing a database and calling an external API may span separate consistency boundaries.

### 4.6. Resource and scale limits

Capabilities may also carry limit parameters:

- Maximum bind parameters.
- Expression or recursion depth.
- Batch size.
- Maximum partitions or workers.
- Maximum precision/scale.
- Execution time or memory limits.
- Payload or schema size.

Distinguish fixed engine limits from dynamic per-run quotas. `maxParameters = 65535` may be a technical limit; `availableWorkers = 4` may fluctuate by time or tenant.

## 5. Representing capabilities via structured descriptors

A capability descriptor can use YAML or JSON to publish an executor's profile. The example below illustrates a schema for a query DSL rather than a mandatory standard of any specific framework:

```yaml
language:
  id: report-query
  contract-version: 2

executor:
  id: analytics-engine
  version: 5.4.1

capabilities:
  features:
    - query.projection
    - query.filter
    - query.join.inner
    - query.join.left
    - query.window.basic
    - aggregate.sum
    - aggregate.count

  types:
    decimal:
      max-precision: 38
      max-scale: 18
    timestamp:
      timezone-aware: true
    json:
      path-query: true

  execution:
    modes: [batch, streaming]
    parallel: true
    cancellation: true

  effects:
    allowed: [read]
    transaction: false

  limits:
    max-parameters: 10000
    max-expression-depth: 64
```

This descriptor tells which features, type limits, execution modes, effects, and resource caps the engine supports. Programs can compare their requirements against the descriptor before submitting work to the executor.

### 5.1. Feature IDs must be stable

Capability names should be namespaced and clear:

- `query.join.left` instead of `advancedJoin`.
- `type.decimal.precision-38` or parameter `maxPrecision: 38`.
- `execution.streaming` instead of `fastMode`.
- `effect.database.write` instead of `fullAccess`.

Never tie capabilities to internal class names or volatile implementation names. IDs must reflect observable contracts and follow versioning rules.

### 5.2. Booleans vs. parameterized capabilities

Booleans fit simple yes/no features such as cancellation support. Yet many capabilities have levels or parameters:

```yaml
decimal:
  supported: true
  max-precision: 38
  max-scale: 18

window:
  supported: true
  frame-types: [rows, range]
  max-partition-keys: 8
```

If you only state `window: true`, the program cannot tell which frame types are supported or what limits apply. Descriptors should be specific enough to decide compatibility.

## 6. Separating engine capabilities from single-run configuration

Not every runtime value is a capability. Distinguish:

| Information kind | Example | Nature |
|---|---|---|
| Capability | Engine supports streaming | Relatively stable per version/implementation |
| Limit | Maximum 10,000 parameters | Contract bound of engine or deployment |
| Runtime configuration | Parallelism set to 4 | Configurable per run/deployment |
| Runtime availability | 2 idle workers currently free | Fluctuates continuously |
| Execution result | Query timed out | Outcome of a single run |

An executor may have parallel execution capability while a deployment sets parallelism to 1. Conversely, setting `parallelism = 8` does not guarantee the engine preserves correct parallel semantics for every operator.

A descriptor can publish both capabilities and effective configuration, yet must label them distinctly so callers do not mistake transient settings for long-term guarantees.

## 7. Type capabilities and conversion rules

Data types are a core contract component because executors may convert, round, or reject values under different rules.

For example, two engines both accept `DECIMAL` yet have different precision limits:

```text
Program requires:
  decimal precision >= 28
  scale >= 4

Executor A:
  max precision = 38
  max scale = 18
  compatible = yes

Executor B:
  max precision = 18
  max scale = 6
  compatible = no
```

Beyond value ranges, contracts must clarify:

- Does overflow error, saturate, or wrap around?
- Does decimal-to-integer conversion truncate or round?
- Are timestamps stored in UTC or with offsets?
- Do string comparisons use binary collation or locale rules?
- Does `NULL` follow three-valued logic?
- Do JSON numbers preserve precision or convert to floating point?
- Do collections preserve order?

If these rules differ, a program can produce different answers even when both executors claim to support the same type name. Capability contracts must publish semantics that affect outcomes.

## 8. Operator capabilities and function signatures

A DSL may let users call built-in or extension functions. Contracts must specify functions by name, input/output types, nullability, and semantics.

For example:

```yaml
functions:
  - id: aggregate.sum
    signatures:
      - inputs: [Integer]
        output: Integer
      - inputs: [Decimal]
        output: Decimal
    semantics:
      null-inputs: ignored
      empty-input: null

  - id: string.normalize
    signatures:
      - inputs: [String, Locale]
        output: String
    semantics:
      unicode-normalization: NFC
```

`SUM` may overload for integer and decimal, while empty-set results, null handling, and overflow must be specified. String normalization must state Unicode normalization form and locale behavior if results serve as keys or comparisons.

### 8.1. Overload resolution

If a call can match multiple signatures, the contract needs overload selection rules: exact match, widening conversion, numeric promotion, or rejecting ambiguity. Never let engines arbitrarily pick unspecified overloads, as that harms portability.

### 8.2. User-defined functions

An executor may allow registering user-defined functions. When doing so, specify:

- Function ID and version.
- Type signature.
- Purity or effects.
- Determinism.
- Vectorization/parallelization eligibility if relevant.
- Runtime artifact or module required.

Two engines are compatible only if they provide equivalent implementations for required functions—not merely because both accept the same name.

## 9. Execution capabilities and ordering guarantees

Executors can evaluate the same expression in different ways:

- Sequential or parallel.
- Eager or lazy.
- Batch or streaming.
- Local or distributed.
- Materialize full results or emit incrementally.

These modes affect ordering, evaluation timing, cancellation, and side effects.

### 9.1. Ordering guarantees

A pipeline may guarantee preserving encounter order or return an unordered result set. If a program requires results ordered by creation time, capabilities must confirm the engine supports ordering and the corresponding sort operation.

Never treat an order observed during one run as a guarantee unless published in the contract. Parallel execution can finish items in a different order than inputs arrived.

### 9.2. Streaming and backpressure

A streaming executor can emit results before reading all input. Yet streaming capability must include conditions such as bounded buffering, backpressure, ordering, and cancellation. Writing `streaming: true` alone is misleading if the runtime buffers everything in memory.

### 9.3. Parallel execution and side effects

If operators are parallelized, actions with side effects may run concurrently or in nondeterministic order. Contracts must specify which effects are allowed inside parallel pipelines, or reject programs containing unsafe effects.

## 10. Effect capabilities: reads, writes, and side effects

A language contract can declare the effects a program requires:

```yaml
program:
  effects:
    requires:
      - database.read
      - database.write
      - event.publish
```

An executor can publish:

```yaml
executor:
  effects:
    supports:
      - database.read
      - database.write
    guarantees:
      database.write:
        transaction: local
        rollback: true
      event.publish:
        transactionally-atomic-with-database: false
```

In this example, the executor lacks `event.publish`, so the program is incompatible. If an engine can write to a database yet cannot publish events, do not treat the two effects as equivalent.

### 10.1. Read-only is a security-relevant capability

An executor may run under a read-only profile where programs can only read. This is not merely an optimization; it is an effect restriction. Ensure both planner and runtime enforce the policy rather than trusting source-level declarations alone.

### 10.2. Transaction scope must be explicit

A generic `transaction` capability is too vague. Specify the scope: a single database connection, multiple tables within one database, multiple resource managers, or distributed transactions. Also publish isolation levels, rollback behavior, and transaction limits.

## 11. Resource limits are part of the contract

A program can be syntactically and type-valid yet exceed executor limits. For example, a query has 50,000 bind parameters when the engine caps at 10,000; a constraint solver receives 1 million variables when configuration caps at 100,000.

Capability descriptors should describe statically checkable limits:

```yaml
limits:
  max-parameters: 10000
  max-expression-depth: 64
  max-recursion-depth: 1000
  max-payload-bytes: 1048576
```

Some limits are hard engine bounds; others depend on config or quotas. Clarify scope and enforcement timing:

- Syntax/compile-time limits.
- Planning limits.
- Per-request limits.
- Per-tenant limits.
- Cluster-wide limits.
- Load-dependent runtime limits.

If a dynamic limit cannot be known upfront, the executor should still advertise the limit category and how exceeding it is reported.

## 12. Program-side capability requirements

Programs can also declare the minimum capabilities they require. For example:

```yaml
program:
  language: report-query
  contract-version: 2
  requires:
    features:
      - query.join.left
      - query.window.basic
      - aggregate.sum
    types:
      decimal:
        min-precision: 28
        min-scale: 4
    execution:
      modes: [batch]
      ordering: stable
    effects:
      allowed: [read]
```

An executor is selected only if it satisfies all required capabilities. If a feature is optional, declare explicit fallbacks or how the program degrades gracefully. Never mark critical features optional and let engines silently skip them.

### 12.1. Required vs. optional capabilities

Distinguish:

- **Required:** reject the program if missing.
- **Optional:** program has an alternative path or can omit the functionality.
- **Preferred:** not mandatory, though executors supporting it are preferred.

For example, parallel execution might be preferred for speed, whereas `decimal.precision >= 28` may be required for financial accuracy.

### 12.2. Capabilities should not be checked only on the client

Clients can inspect descriptors to select an executor, yet the executor must re-verify requirements upon receiving the program. Trusting only the client lets direct requests or stale descriptors bypass checks.

## 13. Capability negotiation between program and executor

Capability negotiation is the two-sided contract exchange determining whether execution can proceed.

A general flow:

```mermaid
sequenceDiagram
    participant P as Program
    participant C as Capability registry
    participant E as Executor
    P->>C: Request executor for contract v2
    C-->>P: Descriptor and capability profile
    P->>P: Compare requires against supports
    P->>E: Submit program + requirements
    E->>E: Re-verify capabilities and policy
    alt Compatible
        E-->>P: Accepted + execution plan
    else Incompatible
        E-->>P: Unsupported capability diagnostic
    end
```

Negotiation may occur at compile time, deployment, runtime connection, or just before execution. Appropriate timing depends on executor stability and whether capabilities vary by tenant or configuration.

### 13.1. Comparing required sets against supported sets

For boolean features, the basic rule is:

\[
RequiredFeatures \subseteq SupportedFeatures
\]

For parameterized capabilities, check domain relations. For instance, the program requires `minPrecision = 28`; the executor offers `maxPrecision = 38`, satisfying it. An executor with `18` does not.

For execution modes, if the program requires `streaming` while the executor only supports `batch`, they are incompatible unless an explicitly specified and accepted transformation exists.

### 13.2. Negotiation must check semantics

Two engines both advertising `query.window.basic` yet differing on frame boundary rules may be incompatible. Descriptors should include semantic versions or profiles so callers know precisely which guarantees apply.

## 14. Capability versioning and compatibility

At least three versions should be distinguished:

1. **Language contract version:** version of the syntax and semantic specification.
2. **Executor version:** version of the engine implementation.
3. **Capability version:** version of a specific capability or semantic profile.

An executor can upgrade versions while maintaining an older capability contract. Conversely, a capability can change semantics without changing overall syntax; such changes require dedicated versioning or a new language contract version.

### 14.1. Adding new capabilities

Adding optional features is usually backward-compatible if older programs do not require them and old semantics stay intact. However, adding a function overload can make existing calls ambiguous if overload resolution changes.

### 14.2. Removing capabilities or tightening limits

Removing functions, lowering maximum precision, or changing `NULL` handling semantics can break existing programs. Provide deprecation windows, replacement announcements, and tools checking dependent programs.

### 14.3. Semantic versioning alone is insufficient without feature IDs

Publishing engine version `5.4.1` alone does not tell which concrete features are available or which semantics are enabled. Capability IDs and contract versions describe support accurately, especially when one engine has varying plugins, extensions, or profiles.

## 15. Multi-stage validation

A well-structured execution pipeline checks the contract before running expensive operations or causing side effects.

1. **Parse:** check grammar and structure.
2. **Schema validation:** verify descriptors and configs match expected shape, fields, types, and required properties.
3. **Type checking:** verify expression types, overloads, and conversions.
4. **Capability checking:** match features, types, effects, and limits against the executor.
5. **Semantic validation:** check relationships and semantic rules verifiable ahead of runtime.
6. **Planning:** build an execution plan matching verified capabilities.
7. **Runtime enforcement:** enforce quotas, authorization, and dynamic conditions during execution.

Schema validation and capability checking answer different questions. Schema validation asks "is the descriptor structured properly?"; capability checking asks "can this executor fulfill the program's requirements with the right semantics?".

## 16. Fallbacks, lowering, and transformation limits

If an executor lacks a feature, the system can:

- Reject with clear diagnostics.
- Select another executor with suitable capabilities.
- Lower the program into simpler primitives (*lowering*).
- Use an alternative implementation with equivalent semantics.
- Skip an optional feature if permitted by contract.

For example, a DSL has `window.basic`, while an executor only supports `groupBy` and `sort`. A compiler can lower the window into group, sort, and scan if it can prove identical semantics. If ordering, frame boundaries, or null handling cannot be preserved, reject instead of silently changing results.

### 16.1. Fallbacks must not silently weaken contracts

If a program requires atomic transactions while the executor offers only eventual consistency, that is not an equivalent fallback. If a program requires stable ordering while the executor returns unordered results, sorting afterward does not fix intermediate calculations or side effects that depended on initial order.

Every lowering pass needs applicability conditions, equivalence proofs or tests, and documented limits.

### 16.2. Selecting an executor instead of transforming

When multiple executors exist, capability descriptors help schedulers route to a fitting engine. Selection must consider required capabilities, versions, security policies, data locality, deployment regions, and quotas. Never pick an engine solely because it has more features if it lacks data access permission or operational compliance.

## 17. Portability profiles and common subsets

A language can run across multiple executors by defining a common capability subset (*common subset*). Programs using only the common subset migrate easily; programs using vendor-specific extensions must declare those dependencies.

Example:

| Capability | Engine A | Engine B | Portable profile |
|---|---:|---:|---:|
| Projection/filter | Yes | Yes | Yes |
| Inner join | Yes | Yes | Yes |
| Left join | Yes | Yes | Yes |
| Recursive query | Yes | No | No |
| Window range frame | Yes | Limited | Conditional |
| Decimal precision 38 | Yes | Max 18 | No |
| Streaming | Yes | No | No |

A common subset does not mean intersecting feature names while ignoring semantics. Types, null handling, collation, timezones, ordering, and transaction behavior must all be compared.

### 17.1. Core profiles vs. dedicated extensions

You can define:

- `core`: minimum features present on every executor.
- `portable`: shared features tested across supported implementations.
- `extension.vendorX`: capabilities specific to one engine.

Programs can require `core` plus optional extensions. This organization separates portable parts from vendor-coupled parts.

## 18. Examples of capability contracts in SQL and Java Streams

### 18.1. SQL dialects

A SQL program may require:

```yaml
requires:
  features:
    - sql.window.row_number
    - sql.cte.recursive
    - sql.json.path
  semantics:
    null-comparison: three-valued
    timestamp: timezone-aware
  transaction:
    isolation: repeatable-read
```

Executors must publish their dialect and support levels. Two engines both understanding `SELECT` does not mean both support recursive CTEs, JSON path queries, or identical transaction isolation semantics.

### 18.2. Java Stream pipelines

A pipeline may require:

```java
long count = orders.parallelStream()
    .filter(Order::isPaid)
    .count();
```

If a DSL describes this pipeline across runtimes, the contract should distinguish:

- Does the runtime support parallel execution?
- Does the source have suitable `SIZED`, `ORDERED`, or `CONCURRENT` characteristics?
- Is the predicate pure and thread-safe?
- Is the reduction associative so parallelizing stays correct?
- Must results preserve encounter order?

Not every pipeline can be safely parallelized. Capability `parallel` only states the runtime has parallel execution support; operator and effect contracts must still verify conditions for result equivalence.

## 19. Capabilities in logic, constraints, and desired state

### 19.1. Logic engines

Logic engines can advertise support for recursion, negation, stratified rules, incremental evaluation, or rule language dialects. If a program requires recursion while the engine supports only non-recursive rules, reject or transform under proven semantics.

### 19.2. Constraint solvers

Solvers can support integer arithmetic, linear constraints, nonlinear constraints, optimization objectives, and specific proof types. Solving may carry time limits, variable limits, or algorithm completeness bounds. Distinguish `SAT`, `UNSAT`, and `UNKNOWN`/timeout; timeouts are never proof of unsatisfiability.

### 19.3. Desired-state controllers

Controllers can advertise resource kinds, API versions, patch strategies, reconciliation modes, finalizers, or status conditions. A manifest may satisfy the schema yet target a resource version or field unsupported by the controller. Thus, API schemas and controller capability profiles must be verified together.

## 20. Error model when capabilities are unmet

Diagnostics should state:

- Which feature or type capability is missing.
- What value the program required.
- What value the executor supports.
- The expression or resource location involved.
- The contract/executor version checked against.
- Whether fallbacks or alternative executors exist.

Example:

```text
UNSUPPORTED_CAPABILITY
feature: query.window.range
required: frame = RANGE, interval = 7 days
available: ROWS frame only
executor: analytics-engine 5.4.1
location: report.dailyRevenue.window
suggestion: select an executor with query.window.range
```

Capability errors should be separated from syntax errors, type errors, authorization errors, quota errors, and runtime errors. Clear classification tells callers whether to edit the program, switch executors, request permissions, or reduce load.

## 21. Conformance testing for executors

Descriptors are merely claims. To trust them, test whether implementations actually uphold advertised capabilities.

A conformance test suite can include:

1. **Feature tests:** run minimal programs for each capability.
2. **Type tests:** check precision, scale, overflow, nullability, and coercion boundaries.
3. **Semantic tests:** verify ordering, null behavior, timezones, collations, and error semantics.
4. **Effect tests:** verify read-only mode, transactions, rollbacks, and side-effect policies.
5. **Limit tests:** test right up to limits and beyond limits.
6. **Compatibility tests:** run fixtures from older contract versions against newer executors.
7. **Negative tests:** verify unsupported features are rejected before any side effects.
8. **Cross-engine tests:** compare results across executors within a portability profile.
9. **Fault tests:** timeouts, cancellations, connection drops, and resource exhaustion.

### 21.1. Golden tests and property-based tests

Golden tests store inputs and expected outputs for key semantic cases. Property-based tests generate diverse inputs and verify invariants such as count preservation, monotonicity, or equivalence between sequential and parallel runs.

Do not test only happy paths. Differences in `NULL`, overflow, window boundaries, ordering, and errors typically surface at edge values.

### 21.2. Descriptors and implementations must ship together

Capability descriptors should be versioned, tested, and released alongside the executor artifact or API endpoint exposing them. If a descriptor claims support for a new feature that the runtime binary has not yet implemented, negotiation will admit unrunnable programs.

## 22. Security and trust boundaries for capabilities

Capability descriptors can influence executor selection and permit programs to invoke effects. Therefore, never trust descriptors from unauthenticated sources when they govern data access or system mutations.

Principles:

- Authenticate descriptor sources and versions.
- Have executors re-validate requirements server-side.
- Capabilities do not replace authorization; supporting `database.write` does not mean a caller may write to any table.
- Resource limits must be enforced at runtime, not merely described in metadata.
- Extensions or plugins require permission and version controls.
- Never expose sensitive internal details in public descriptors.

Capabilities answer "what can the executor do?"; authorization answers "what is this subject allowed to do in the current context?". Both questions must be checked separately.

## 23. Capability contract design checklist

1. Which language and contract version are in use?
2. Does the executor publish stable, namespaced feature IDs?
3. Are syntax, type, operator, and semantic support described separately?
4. Do types declare domains, precision, scale, and conversion semantics?
5. Do functions have clear signatures, overload resolution, null, and error behavior?
6. Do execution modes specify ordering, parallelism, streaming, cancellation, and backpressure?
7. Do effects distinguish read/write/network/event and transaction scopes?
8. Do resource limits state units, scope, and enforcement timing?
9. Are capabilities, configuration, and runtime availability distinguished?
10. Do programs declare required, optional, and preferred capabilities?
11. Does negotiation check semantics and capability parameters?
12. Does the executor re-verify requirements before executing?
13. Are fallbacks/lowerings semantics-preserving and tested?
14. Are common subsets and vendor extensions separated?
15. Are descriptors versioned and shipped in sync with implementations?
16. Are conformance, negative, and cross-engine tests in place?
17. Are capabilities and authorization checked separately?
18. Are diagnostics clear enough when a capability is unmet?

A language contract does not only describe the syntax in which programs are written; it also defines what capabilities an executor must possess to run programs with the promised types, semantics, effects, and limits. Structured descriptors publish capabilities; program requirements state minimum conditions; negotiation and validation catch incompatibilities prior to execution; conformance tests verify claims match implementation. When these pieces are versioned and tested, declarative programs can move across executors while preserving their committed semantics.
