# Replacing Execution Engines or Upgrading Tools and Checking Compatibility

A declarative specification often outlives the execution engine that created it. A SQL query may run on a new database engine; a Java Stream may run on a different JDK; a rule set may move to another rule engine; a constraint model may target a different solver; a desired-state manifest may be handled by a new controller or API version. Replacing an engine or upgrading versions can improve performance, security, and operability, yet it can also alter how data is parsed, optimized, executed, or interpreted.

Compatibility is more than "the program compiles" or "the query returns without errors." You must identify which contracts must hold: syntax, data types, results, ordering, exceptions, side effects, persistence formats, checkpoints, security boundaries, performance objectives, and rollback capability. A new engine may return the same results while producing a different plan; a solver may return a different solution that still satisfies constraints; a new controller may normalize defaults differently and change resource states.

A safe process starts by documenting the current contract and baseline, inspecting differences across versions, running conformance test suites, comparing outputs and side effects on representative data, and rolling out in observable, reversible stages. Never infer compatibility from a version number or a single smoke test alone.

## 1. Why Replace an Engine or Upgrade Versions?

Common drivers include:

- Supporting new features in SQL, DSLs, streams, or solvers.
- Fixing semantic bugs, security vulnerabilities, or data bugs.
- Improving planners, optimizers, parallelism, and resource management.
- Upgrading end-of-life JDKs, databases, frameworks, or runtimes.
- Replacing a commercial engine with another or migrating from on-premise to cloud.
- Improving scalability, observability, fault tolerance, and recovery.
- Reducing operational cost or simplifying dependencies.

Each driver carries specific risks. A security-patch upgrade may alter TLS defaults; switching database engines may change collation or isolation behavior; changing solvers may yield different optimal solutions when ties exist on the objective; upgrading reactive frameworks may change schedulers or cancellation behavior.

Before making changes, document measurable goals: vulnerabilities to remediate, features needed, target latency/throughput, versions to support, or cost reductions. Clear goals guide tests and acceptance criteria.

## 2. Distinguishing Specification, Contract, and Implementation

In a declarative architecture, keep these three layers separate:

| Layer | Content | Examples |
|---|---|---|
| Specification | What the user requests | Query, rule set, constraint model, desired-state manifest |
| Contract/semantics | Meaning and behavior that must hold | Types, nulls, ordering, effects, consistency, error model |
| Implementation | How the engine fulfills the contract | Query planner, stream runtime, solver algorithm, reconciler |

Replacing an implementation is safe only if the new implementation satisfies the contract the application relies upon. If the application relies on unguaranteed behavior—such as SQL row order without `ORDER BY`—upgrading the engine can expose a flawed assumption.

### 2.1. Document the Contract Before Upgrading

A minimal contract should specify:

- Input schemas, types, nullability, and defaults.
- Output schemas, cardinality, and ordering guarantees.
- Error codes, retryability, and failure semantics.
- Side effects and transaction boundaries.
- Determinism, idempotence, and consistency levels.
- Security/authorization and secret handling.
- Serialization, checkpoint, and state compatibility.
- Performance SLOs and resource limits.

Not every system needs every property. Simply record which properties are mandatory, which are unguaranteed, and which are permitted to change.

## 3. Compatibility Dimensions to Verify

A change can be compatible along one dimension while breaking another.

| Dimension | Question |
|---|---|
| Source compatibility | Does old source code/DSL still parse or compile? |
| API compatibility | Do public APIs, method signatures, and behaviors remain compatible? |
| Binary compatibility | Do compiled artifacts run on the new runtime/library? |
| Semantic compatibility | Do identical inputs preserve observable results and behavior? |
| Data compatibility | Can schemas, encodings, stored records, and checkpoints still be read? |
| Plan compatibility | Are old queries/plans supported or must they be recompiled? |
| Operational compatibility | Do deployments, configs, metrics, timeouts, and resource policies still fit? |
| Security compatibility | Do TLS, auth, permissions, secret resolution, and audits change? |
| Performance compatibility | Are latency, throughput, memory, I/O, and cost within thresholds? |

### 3.1. Source-Compatible Does Not Mean Behavior-Compatible

A method may still exist and compile cleanly while changing defaults, exceptions, or scheduling behavior. Conversely, an API may change signatures while migration tooling converts source and preserves semantics.

### 3.2. Binary-Compatible Does Not Mean Data-Compatible

An application may load a new library without linkage errors while failing to read checkpoints or serialized objects from an older version. Runtime linkage and persisted data require separate test suites.

## 4. Backward, Forward, and Rolling Compatibility

These terms commonly apply to APIs, schemas, and protocols:

- **Backward compatibility:** newer versions can read or process data/specifications created by older versions within committed bounds.
- **Forward compatibility:** older versions can process data/specifications created by newer versions as designed, typically by ignoring unknown fields or using extension points.
- **Rolling compatibility:** multiple versions coexist during an upgrade while safely exchanging data and coordinating.

For example, during a rolling controller upgrade, old and new controllers may read the same resource API. If the new version writes a field that the old controller misinterprets or strips, rolling upgrades can cause drift. Define writer/reader compatibility and upgrade ordering.

### 4.1. Expand-and-Contract Migration

A standard schema/API rollout pattern:

1. **Expand:** add new fields/APIs so older versions continue functioning.
2. Deploy readers capable of understanding both old and new formats.
3. Switch writers to the new format.
4. Backfill or migrate legacy data.
5. Verify no consumers still depend on the old format.
6. **Contract:** remove old fields/APIs in a subsequent release.

Never switch writers and drop old readers in the same step while instances run mixed versions.

## 5. Version Pinning and Execution Provenance

To reproduce an outcome or investigate regressions, you must know which engine and configuration ran the specification.

Record at minimum:

- Engine/runtime name and exact version/build.
- JDK, database driver, framework, and extension versions.
- Specification revision or content hash.
- Schema/API version and migration level.
- Planner settings, capability profiles, and relevant feature flags.
- Parameter class or input snapshot reference per policy.
- Execution plan fingerprint if available.
- Checkpoint/state format version.

Do not record only `latest` or a bare major version when reproducibility matters. Version pinning makes builds/deployments deterministic; provenance tells you which versions actually executed.

### 5.1. Lockfiles and Dependency Graphs

In build tools, locking dependencies or storing resolved dependency graphs prevents subsequent builds from silently pulling newer transitive dependencies. Inspect plugins, drivers, native libraries, and extensions—not just direct dependencies.

### 5.2. Reproducible Builds Do Not Guarantee Reproducible Execution

Identical build artifacts can still behave differently due to data, clocks, random seeds, runtime flags, external services, or physical environments. Record build provenance and execution provenance separately.

## 6. Capability Negotiation Instead of Version-Number Checks Alone

Two engines with the same version number or from different vendors can support different feature sets. Instead of checking only `version >= X`, negotiate capabilities:

```text
Capabilities:
  supportsRecursiveQuery: true
  supportsJsonPath: true
  supportsWindowFunctions: true
  supportsTransactionalCheckpoint: false
  supportsAsyncCleanup: true
  maxIdentifierLength: 128
```

A capability profile lets the compiler/planner choose appropriate syntax or strategies. Query the actual capabilities of the connected engine, not merely capabilities advertised by a client library.

### 6.1. Feature Detection and Fallbacks

If an engine lacks an operator, the compiler may select an equivalent fallback or reject compilation with a clear diagnostic. Fallbacks are safe only when semantics are preserved; never silently swap an exact operation for an approximate one.

### 6.2. Capabilities May Depend on Configuration

A feature may be supported by the engine yet disabled by settings, edition, or permissions. Capability responses should reflect what is usable in the current execution context.

## 7. SQL Engine and Database Driver Upgrades

When upgrading databases or drivers, check both query semantics and protocol/runtime behavior.

Areas prone to change:

- SQL dialects, reserved keywords, and parser behavior.
- Type mappings between database and driver.
- `NULL`, collation, case sensitivity, and string comparison.
- Decimal precision/scale, overflow, and rounding.
- Date/time, timezones, and daylight-saving behavior.
- Transaction isolation, locking, and deadlock handling.
- JSON, array, binary, and large object mappings.
- Prepared statements, parameter type inference, and plan caches.
- Error codes, retryability, and connection failover.
- Authentication, TLS defaults, and certificate validation.

### 7.1. Compare Results Using the Right Semantics

SQL usually returns bags/multisets; there is no guaranteed order unless the query specifies `ORDER BY`. Compare outputs between two engines using ordered equality only when ordering is part of the contract. Otherwise, compare multisets including duplicates.

### 7.2. NULL and Outer Joins

Test `NULL`s, empty inputs, unmatched outer joins, and three-valued logic. Two dialects may accept identical queries while differing in extensions or implicit coercions. Do not rely on implicit casts when portability matters.

### 7.3. Plan Changes Are Not Automatically Semantic Bugs

A new engine may choose an index scan over a sequential scan, change join order, or enable parallelism. Verify result correctness first, then measure actual metrics. A different yet correct plan may be an improvement; a correct yet slower plan is a performance regression.

### 7.4. Driver/Server Compatibility Matrix

Verify driver versions against server versions, authentication modes, protocols, and connection pools. Newer drivers may use different protocols or defaults; newer servers may deprecate legacy authentication.

## 8. Java, JDK, and Java Stream Compatibility

Upgrading the JDK can affect compilers, runtimes, garbage collectors, JIT, TLS providers, reflection access, and dependencies. For Java Streams, verify API-guaranteed semantics and do not rely on implementation details.

Key areas to test:

- Source/target bytecode levels and module access.
- Newly added, deprecated, or removed APIs.
- Generic inference and compiler diagnostics.
- Parallel stream behavior, thread safety, and common-pool contention.
- Ordering and encounter-order guarantees.
- Reduction identities, associativity, and combiner correctness.
- Exception propagation and cancellation/short-circuit behavior.
- Resource-backed stream closing behavior.
- Performance/GC under representative workloads.

### 8.1. Do Not Rely on Side Effects in Intermediate Operations

Stream implementations may skip certain behavioral parameters if the terminal result is already determined. If code uses `peek` or `map` to write mandatory audits or side effects, optimizations or JDK upgrades can expose the flawed assumption. Business effects belong in operations with explicit execution guarantees.

### 8.2. Parallel Reductions Must Satisfy Their Contract

Accumulators and combiners must obey parallel reduction semantics. A calculation correct only sequentially can fail when partitioned or merged in another order. Test both sequential and parallel modes with empty inputs, duplicates, and boundary values.

### 8.3. Do Not Infer Runtime Performance from Isolated Microbenchmarks

JIT warmup, allocations, GC, common-pool contention, and concurrent workloads can change outcomes. Use benchmarks with warmup, multiple iterations, representative data, and end-to-end latency measurements.

## 9. Replacing Logic Engines and Rule Engines

Two rule engines may use different evaluation strategies: forward chaining, backward chaining, agenda ordering, conflict resolution, or incremental evaluation. An identical rule set does not guarantee identical rule firing order.

Before replacing an engine, verify:

- Fact schemas, type coercions, and null/missing semantics.
- Rule salience/priority and conflict resolution.
- Agenda strategies and whether firing order is guaranteed.
- Recursion, negation, and stratification.
- Duplicate fact handling and truth maintenance.
- Incremental update/retraction semantics.
- Side effects during rule firing and retry behavior.
- Termination, cycle detection, and execution limits.

### 9.1. Compare Fact-Set Closures

If the contract requires only the final inferred fact set, compare normalized fact sets rather than firing order. If firing order produces business effects, test the effect sequence separately or make rules pure so order does not matter.

### 9.2. New Engines Can Derive Different Facts Due to Semantic Differences

Check defaults for duplicates, negation-as-failure, nulls, and variable bindings. Never port syntax alone and assume equivalence.

## 10. Replacing Constraint Solvers

A new solver may use different search algorithms, propagation, and branching heuristics. The same model can yield a different solution when multiple feasible or tied-optimal solutions exist.

The contract must clarify:

- Must the solver return any feasible solution or an optimal solution?
- Is the objective exact or approximate?
- How are tolerance and rounding defined?
- How do `UNSAT`, `SAT`, `OPTIMAL`, `FEASIBLE`, and `UNKNOWN` differ?
- Can timeouts return an incumbent solution?
- Is determinism required when multiple solutions exist?
- Do variable orderings or random seeds affect outputs?
- Are serialized constraints/models versioned?

### 10.1. Different Solutions Do Not Mean Wrong Solutions

If two solutions both satisfy all constraints and achieve the same objective within tolerance, differences can be valid. Tests should check invariants and objective values rather than pinning a single golden solution unless deterministic tie-breaking is required.

### 10.2. Never Turn Timeouts into UNSAT

A solver failing to find a solution before a deadline may return `UNKNOWN` or an equivalent status. Adapters must never map timeouts to `UNSAT`; that is a severe semantic change.

## 11. DSL Parsers, Compilers, and AST Evolution

When upgrading parsers/compilers or replacing a DSL implementation, check:

- Grammar and operator precedence.
- Identifier normalization, Unicode, and case sensitivity.
- Name resolution, scoping, and overload resolution.
- Type inference and coercion.
- Error locations and source mapping.
- AST node schemas and serialization.
- Macro/template expansion and hygiene.
- Deprecations, warnings, and unknown-field handling.
- Deterministic normalization/canonicalization.

### 11.1. Golden AST Tests

For representative DSL sources, store canonical ASTs or semantic representations. After upgrades, compare meaningful structure while ignoring unstable metadata such as memory addresses. Golden tests detect parser drift but do not replace runtime semantic tests.

### 11.2. Unknown Syntax and Forward Compatibility

When an old parser sees a new node, define the policy clearly: fail with an error, retain an extension node, or ignore minor fields. Ignoring unknown semantic fields is dangerous because the old engine appears to process a policy it actually skipped.

### 11.3. Source Compatibility and Migration Tools

When changing grammar, provide deprecation warnings, formatters, or migration tools that rewrite old source to new syntax. Run migrations on copies, inspect diffs, and verify semantic equivalence before overwriting sources.

## 12. Desired-State Controllers and API Schema Evolution

A new controller may change defaulting, field ownership, validation, reconciliation order, or API versions.

Areas to verify:

- API versions and conversion webhooks.
- Default values and nullable/omitted field semantics.
- Unknown-field pruning or preservation.
- Immutable fields and update strategies.
- Ownership/conflicts across multiple controllers.
- Status conditions and readiness semantics.
- Retry/backoff and finalizer behavior.
- Resource deletion, orphan handling, and garbage collection.
- Server-side apply/merge semantics if used.

### 12.1. Omitted, Null, and Default Are Not Identical

An omitted field may receive a default; a field set to `null` may delete or keep a value depending on schema/patch semantics. Upgrading API versions can alter defaults or conversions. Test omitted, explicit `null`, and explicit values separately.

### 12.2. Reconciliation Must Preserve Idempotence and Convergence

After upgrading a controller, run multiple reconciliation passes and verify convergence to a fixed point. A new controller should not continuously churn timestamps/generations or overwrite fields owned by another controller.

### 12.3. API Version Rollback

If a new controller writes fields an old controller does not understand, rolling back the binary may not restore behavior. Know whether new data can be read by the older version and whether reverse migration is required.

## 13. Serialization, Checkpoints, and Persisted Plans

Artifacts that survive across deployments can carry version dependencies:

- Serialized ASTs/DSLs.
- Query plan caches.
- Stream checkpoints and operator state.
- Rule repositories or compiled rule packages.
- Constraint models and solver state.
- Desired-state resource manifests.
- Workflow execution state and retry payloads.

Every artifact needs a versioned schema, compatibility rules, and a migration strategy. Never deserialize with a new class/runtime assuming legacy data remains valid.

### 13.1. Reader/Writer Compatibility

Verify that the new version reads old artifacts; for rolling upgrades, verify whether the old version can read new artifacts. If not, you may need to stop old writers, migrate artifacts, and then enable new readers.

### 13.2. Stateful Stream Checkpoints

Checkpoints can contain operator state, key partitioning, offsets, and schemas. Changing engines or parallelism may require supported state migrations or savepoints. Never delete old checkpoints before verifying successful restores and keeping backups.

### 13.3. Cache Invalidation

Plan caches or compiled DSL caches should be keyed by engine version, schema revision, capabilities, and relevant configuration. Serving stale caches to a new runtime can cause errors or unintended legacy semantics.

## 14. Semantic Drift: Small Differences with Big Impacts

An upgrade can alter subtle details missed by happy-path tests:

- `NULL`, missing, and default values.
- Integer overflow, decimal rounding, and floating-point reductions.
- String collation, Unicode normalization, and case sensitivity.
- Date/time, timezones, and daylight saving.
- Ordering, tie-breakers, and parallel execution.
- Exception types, error codes, and retry classification.
- Timeouts, cancellation, and in-flight work.
- Transaction isolation, snapshot visibility, and lock timing.
- Duplicate handling and idempotency.
- Authorization, secret resolution, and redaction.

Build boundary datasets covering these semantics. Tests using only common valid inputs are rarely sufficient to catch drift.

## 15. Plan Regressions and Performance Compatibility

A new engine may build a different physical plan even when logical semantics match. Separate two questions:

1. Are results and effects still correct?
2. Does the new plan meet latency, throughput, memory, I/O, and cost objectives?

Collect:

- Estimated vs. actual cardinality.
- Scan types, join orders, and join algorithms.
- Partition pruning, pushdown, and materialization.
- CPU, wall-clock latency, and peak memory.
- Network bytes, spill, and remote calls.
- Retry, timeout, and cancellation rates.
- Cost across workloads and concurrency levels.

Do not lock down the entire plan fingerprint if the engine is allowed to re-optimize. Add guards for key properties such as avoiding full scans on large tables, enforcing partition pruning, or keeping latency within budget.

### 15.1. Benchmark on Identical Snapshots

Compare two versions against the exact same dataset snapshot, parameter set, and workload mix. If data differs, cardinalities and plans differ due to inputs rather than the engine.

### 15.2. Warmup and Cache State

Distinguish cold starts from steady state. JIT, connection pools, buffer caches, and plan caches make initial runs slower. Reports should document warmup policies and iteration counts.

### 15.3. Load Test with Concurrency

A query that runs fast in isolation can create contention under concurrent requests. Test with realistic mixed workloads, not solely single-operation microbenchmarks.

## 16. Side-Effect and Transaction Compatibility

Replacing an engine can change how often or in what order functions evaluate, rules fire, retries occur, and cleanup runs. This is especially hazardous when computations have side effects.

Before upgrading, clarify:

- Which functions/operators are pure vs. effectful.
- Transaction boundaries and commit points.
- Which effects retries may repeat.
- Within which boundaries exactly-once guarantees hold.
- Whether cancellation stops remote work or only stops the caller from waiting.
- How cleanup runs on completion, error, cancellation, and shutdown.
- Whether outboxes/inboxes or idempotency keys must be preserved.

### 16.1. Do Not Dual-Run Directly Against Live Side-Effecting Sinks

Running the same workflow on old and new engines can send two emails, trigger two payments, or publish two messages. Shadow execution should use read-only inputs and mocked/isolated sinks. When testing writes, use sandboxes or dedicated idempotency boundaries.

### 16.2. Compare Effect Ledgers

Beyond outputs, record executed effects: database writes, message publishes, external calls, and resource mutations. Compare ledgers by type, count, and guaranteed ordering.

## 17. Conformance Suites and Contract Tests

A conformance suite verifies that an engine satisfies the language contract. Tests should be implementation-agnostic and runnable against both old and new engines.

A suite can cover:

- Parser/AST conformance.
- Type/name-resolution conformance.
- Null, ordering, numeric, and temporal semantics.
- Error codes, source locations, and retryability.
- Transaction, effect, and cancellation contracts.
- Serialization/checkpoint compatibility.
- Security, authorization, and redaction.
- Performance smoke tests and resource limits.

### 17.1. Golden Tests

Store canonical outputs, ASTs, and diagnostics for defined cases. Version golden data and review intentional changes. Never bulk-update golden files merely to pass tests; explain semantic differences first.

### 17.2. Differential Testing

Run identical specifications and inputs on old and new engines and compare. Choose comparators per contract: ordered sequences, multisets, exact decimals, tolerances, valid solution sets, or final desired states.

### 17.3. Property-Based and Metamorphic Tests

Generate boundary inputs, duplicates, nulls, skew, partitions, and concurrency. Metamorphic relations verify that equivalent rewrites or data partitionings preserve invariants. Bound generators with fixed seeds for reproducibility.

### 17.4. Two-Way Migration Tests

If rollback is supported, verify artifacts written by the new version can be read by the old version or converted back cleanly. Otherwise, rollouts require an explicit barrier before writing the new format.

### 17.5. Example Engine-Independent Contract Harness

A harness can run identical fixtures across implementations using per-case semantic comparators:

```java
interface DeclarativeExecutor {
    EngineCapabilities capabilities();
    ExecutionResult execute(Specification spec, ExecutionContext context);
}

record ConformanceCase(
    String name,
    Specification specification,
    ExecutionContext context,
    ResultComparator comparator
) {}

void verify(DeclarativeExecutor candidate, List<ConformanceCase> cases) {
    for (ConformanceCase testCase : cases) {
        ExecutionResult actual = candidate.execute(
            testCase.specification(), testCase.context()
        );
        testCase.comparator().assertEquivalent(actual);
    }
}
```

This is an illustrative skeleton, not a standard library API. `ResultComparator` may compare ordered sequences, multisets, numeric tolerances, valid solution sets, or final desired states. Each case should also verify error/effect ledgers and resource cleanup when covered by the contract.

## 18. Shadow, Canary, and Progressive Rollout

Do not shift an entire workload at once when changes carry substantial risk.

A rollout can proceed through:

1. **Offline validation:** run conformance suites and benchmarks on snapshots.
2. **Shadow:** send copies of inputs to the new engine without allowing production writes.
3. **Canary:** shift a small slice of traffic or controlled tenants.
4. **Compare:** track output diffs, errors, latency, resources, and side effects.
5. **Ramp up:** increase traffic once all thresholds pass.
6. **Full rollout:** migrate the entire workload.
7. **Retire old engine:** only after observation confirms the rollback window has closed.

### 18.1. Choose Representative Canaries

Canaries should include normal workloads and risky cases: large queries, parameter skew, tenants with unusual data, long streams, recursive rules, or stateful checkpoints. Picking only lightweight requests biases evaluation.

### 18.2. Shadow Mode Must Never Create Unintended Effects

The new engine needs read-only sinks or sandboxes. Blocking only database writes while still allowing outbound HTTP, messages, or emails leaves side effects active. Identify every effect boundary.

### 18.3. Compare with Sampling and Privacy

You do not need to store full payloads to compare. Compare normalized hashes, aggregate diffs, or allowlisted fields. For sensitive data, apply tokenization/redaction and restrict access to diff records.

## 19. Rollback and Recovery Strategy

Design rollback before deploying. Clarify:

- Can binaries revert to the old version?
- Are new schemas/configs/checkpoints compatible with the old version?
- Is there a reverse migration or backup restore?
- How quickly can traffic route back to the old engine?
- Does the old engine still have valid credentials, capacity, and dependencies?
- Do already-occurred side effects require compensation?
- Can data written by the new engine be read by the old engine?

### 19.1. Binary Rollback Differs from Data Rollback

Reverting images/containers does not reverse schema migrations or external resource mutations. If the new version wrote an incompatible format, rolling back binaries can render current data unreadable.

### 19.2. Roll-Forward Is Sometimes Safer

If a migration wrote data that cannot be read backward, patching forward with a compatible release may be safer than forcing a rollback. Base the decision on data compatibility and recovery plans.

### 19.3. Keep the Old Engine Available Long Enough

During the rollback window, retain the ability to run the old engine: images, dependencies, credentials, configs, and capacity. Never delete old artifacts immediately after a canary passes.

## 20. Deprecation and Migration of DSLs/APIs

When changing syntax or APIs, follow a deprecation path:

1. Mark as deprecated and document the replacement.
2. Emit warnings with source locations.
3. Provide usage-finding and safe automated migration tools.
4. Support both old and new syntax during transition.
5. Measure adoption and announce removal dates.
6. Remove legacy APIs in a major version or scheduled release.

Never auto-rewrite when semantics are non-equivalent. Migration tools should output diffs and require human review for ambiguous cases.

### 20.1. Semantic Versioning Is Only a Signal

SemVer expresses a project's compatibility policy expectations, not proof. A dependency may violate contracts in a patch release; a major release may preserve most behavior while changing key defaults. Read changelogs, migration guides, and run real tests.

### 20.2. Time-Bounded Feature Flags

Feature flags toggle new behavior during rollout. Every flag needs an owner, default, metrics, and removal date; too many flags create untestable configuration combinations.

## 21. Security and Operational Compatibility

Upgrades can change security defaults or observability:

- TLS protocols/ciphers and certificate validation.
- Authentication plugins or token audiences.
- Secret provider integrations and credential refreshes.
- Default permissions or service accounts.
- Redaction in logs/traces/errors.
- Audit event schemas and retention.
- Timeouts, retries, connection pools, and rate limits.
- Resource quotas, sandboxes, and extension loading.

Never treat a successful connection as proof of security compatibility. Test allowed access, denied access, secret rotation, and redaction across all output paths.

## 22. Sample Upgrade Workflow

A reusable workflow:

```mermaid
flowchart TD
    A[Define contract and upgrade goal] --> B[Inventory versions and dependencies]
    B --> C[Review compatibility and migration notes]
    C --> D[Build conformance and regression suite]
    D --> E[Offline tests and benchmark]
    E --> F{All gates pass?}
    F -->|No| G[Fix, adapt or stop upgrade]
    G --> C
    F -->|Yes| H[Shadow execution with isolated sinks]
    H --> I[Canary rollout]
    I --> J{Semantic, security and SLO gates pass?}
    J -->|No| K[Rollback or roll forward safely]
    J -->|Yes| L[Progressive rollout]
    L --> M[Observe and retire old version after window]
```

### 22.1. Pre-Canary Gates

Do not deploy if contract tests fail, migrations lack backups, rollback has not been rehearsed, or shadow mode can trigger unintended side effects.

### 22.2. In-Canary Gates

Monitor semantic diffs, error rates, retries, latency percentiles, memory, CPU, connections, checkpoint restores, and security events. Set automated halt thresholds before rolling out.

### 22.3. Exit Gates

Retire the old engine only after the rollback window expires, new artifacts are verified, zero legacy consumers remain, and recovery procedures are updated.

## 23. Common Mistakes When Upgrading Engines

- Checking only compilation or startup.
- Relying on version numbers without checking capabilities.
- Comparing SQL outputs by order without an ordering contract.
- Assuming every solver solution must be identical.
- Failing to test nulls, overflows, timezones, duplicates, and boundaries.
- Ignoring checkpoints, plan caches, and serialized artifacts.
- Running dual-runs against production sinks with side effects.
- Benchmarking only one query or one tenant.
- Bulk-updating golden files without reviewing semantic diffs.
- Rolling back binaries with no data/schema rollback plan.
- Enabling feature flags with no owner or removal date.
- Failing to verify auth, secret rotation, and redaction after upgrading.
- Shutting down the old engine before the rollback window ends.

## 24. Compatibility Verification Checklist

1. Are upgrade goals and success metrics defined?
2. Is the current contract—inputs, outputs, errors, effects, ordering, and consistency—documented?
3. Are engine, runtime, driver, plugin, and dependency versions inventoried?
4. Are source/API/binary/semantic/data/operational/security/performance compatibilities evaluated separately?
5. Are actual capabilities detected rather than inferred from version numbers?
6. For SQL, are `NULL`s, duplicates, collations, decimals, timezones, transactions, and plan regressions tested?
7. For Java Stream, are sequential/parallel modes, ordering, reductions, closing, and side effects tested?
8. For logic/rule engines, are fact closures, duplicates, agendas, recursion, and firing effects tested?
9. For constraint solvers, are `SAT`/`UNSAT`/`UNKNOWN`, objectives, tolerances, timeouts, and multiple solutions tested?
10. For DSL compilers, do golden AST, type/name resolution, diagnostics, and migration tests exist?
11. For desired-state controllers, are defaults/nulls, field ownership, idempotence, and convergence tested?
12. Do serialized ASTs, plan caches, checkpoints, workflow states, and schemas have version/migration strategies?
13. Do shadow/canary runs isolate all side effects and sensitive data?
14. Do differential comparators match semantics: ordered, multiset, tolerance, solution set, or final state?
15. Do benchmarks use identical snapshots, parameter classes, warmups, and concurrency?
16. Do security tests cover TLS, auth, least privilege, secret resolution, and redaction?
17. Have rollback/roll-forward, backups, and recovery been rehearsed?
18. Do feature flags, deprecations, and migration tools have owners, metrics, and deadlines?
19. Is provenance recorded linking executions to engine versions, configs, and specification revisions?
20. Are rollout halt criteria and the old-engine retirement schedule clear?

Replacing an execution engine or upgrading tool versions is an implementation change that can impact semantics, data, side effects, and operations. Document the contract upfront, evaluate every compatibility dimension, verify artifacts that persist across deployments, and run conformance/differential tests on representative inputs. Shadowing, canaries, observability, and rollback contain the impact when discrepancies emerge. Conclude an upgrade is safe only when outputs and effects fulfill the contract, security has not regressed, persisted state is recoverable, and performance stays within defined thresholds.
