# Recognizing Vendor Lock-In Costs and Designing Clear Exit Contracts

Declarative systems let users describe what to achieve rather than writing the entire execution sequence themselves. SQL engines decide how to read and join data; rule engines decide how to evaluate rules; workflow engines orchestrate tasks; desired-state platforms continuously compare desired state against actual state. This abstraction keeps applications focused on the domain, yet it can also create deep dependency on a single vendor.

Vendor dependency (*vendor dependency*) is not inherently bad. A specialized service can lower operational costs, boost performance, or provide capabilities a team prefers not to build in-house. Risk arises when switching costs exceed expectations because semantics, data, state, APIs, operational workflows, or team skills have become tightly bound to one platform.

To keep a realistic exit path, identify dependencies early and establish **explicit contracts** at system boundaries: defining data, semantics, capabilities, errors, transactions, security, limits, observability, and state export/recovery. Contracts clarify what can be swapped, what needs adapters, what will require rewriting, and which costs are knowingly accepted.

## 1. What Is Vendor Lock-In?

Vendor lock-in occurs when a system becomes so dependent on a vendor or implementation that migrating to another provider or implementation becomes difficult, costly, or risky. Dependencies can live in source code, data, semantics, runtimes, operational processes, or commercial terms.

Examples in declarative systems:

- Queries relying heavily on database-specific SQL functions.
- DSLs tied to a parser, type system, and runtime available in only one product.
- Pipelines using proprietary connectors with no way to export schemas/state.
- Workflows relying on platform-specific retry order, timers, and transaction semantics.
- Controllers storing internal state in an undocumented format.
- Infrastructure specs relying on cloud-specific resource types, expressions, and policies.

### 1.1. Distinguishing Proprietary Features from Dangerous Lock-In

A proprietary feature can deliver clear value. Lock-in becomes dangerous when:

- No formal description of semantics or storage formats exists.
- Data and state cannot be extracted in a usable form.
- Most business logic sits inside proprietary extensions.
- Switching costs are unmeasured or unplanned.
- No tests exist to verify an alternative implementation fulfills the contract.
- Leaving the platform requires prolonged downtime or loss of history.

The goal is not eliminating all dependencies. The goal is understanding which dependencies are accepted, what value they provide, and what conditions enable replacing them when needed.

### 1.2. Portability Is Not Binary

A workload can be syntactically portable yet semantically or operationally non-portable. For instance, two SQL engines both accept `SELECT`, `JOIN`, and `GROUP BY`, while handling timezones, nulls, collations, decimals, transactions, or streaming watermarks differently.

Therefore, never ask only "can this SQL/DSL run elsewhere?" Ask:

- Are the results identical?
- Are errors and side effects identical?
- Can data and state migrate?
- Can the system meet the same SLOs and cost targets?
- Can the team operate and debug incidents on the new platform?

## 2. Layers That Create Vendor Dependency

A declarative system spans multiple layers; each introduces its own lock-in profile.

| Layer | Dependency Examples | Replacement Cost |
| --- | --- | --- |
| Language/syntax | SQL dialects, DSL syntax, proprietary functions | Rewriting queries, rules, templates, and tooling. |
| Semantics | Nulls, time, ordering, transactions, retries, consistency | Results or behavior may shift; requires business verification. |
| Planner/runtime | Optimizer hints, execution graphs, UDF ABIs | Re-tuning, rewriting extensions, re-benchmarking. |
| Connectors/integration | APIs, auth, CDC, proprietary sinks/sources | Building adapters, swapping credentials, handling schemas and retries. |
| Data formats/storage | Table formats, catalogs, metadata, proprietary state | Exporting/importing, migrating partitions, checking integrity. |
| Operations | Monitoring, deployments, IAM, backups, recovery | Rebuilding runbooks, alerts, automation, and team skills. |
| Governance | Policies, audits, lineage, retention | Migrating permissions, histories, and audit evidence. |
| Commercial | Licensing, egress, support, minimum commitments | Termination fees, data transfer fees, contract terms. |

Analyzing each layer prevents underestimating switching costs merely because source code looks easy to port.

## 3. Identifying Dependency Costs

Lock-in costs go beyond license fees. Consider direct costs, switching costs, and opportunity costs.

### 3.1. Direct Costs

- Licenses, subscriptions, and usage fees per query, request, compute unit, or data volume.
- Storage, network egress, and API call charges.
- Connector, extension, support, or premium-feature fees.
- Minimum spend commitments, reserved capacity, and termination penalties.
- Costs of running two platforms in parallel during transition.

### 3.2. Technical Exit Costs

- Rewriting SQL, DSLs, UDFs, workflows, or infrastructure specs.
- Moving data, catalogs, schemas, metadata, and histories.
- Migrating state, checkpoints, timers, offsets, and workflow progress.
- Replacing connectors, IAM, secrets, networking, and encryption.
- Rebuilding monitoring, alerting, tracing, backups, and recovery.
- Re-verifying semantics, performance, reliability, and security.

### 3.3. Human and Organizational Costs

- Training staff on a new engine or cloud.
- Maintaining two skill sets during transition.
- Updating support workflows, on-call rotations, and escalations.
- Transferring ownership, documentation, and team accountability.
- Engineering time spent on migration rather than product delivery.

### 3.4. Opportunity Costs

A platform may hinder adopting better tools or deploying into other regions/environments. If dependency blocks architectural evolution, regional expansion, price negotiation, or customer requirements, that too is a cost.

### 3.5. Estimating Total Exit Cost

A simple analytical model:

\[
TCO_{exit} = C_{rewrite} + C_{data} + C_{state} + C_{integration} + C_{operations} + C_{parallel} + C_{risk}
\]

Where:

- `C_rewrite`: rewriting queries, DSLs, rules, and extension code.
- `C_data`: exporting, transferring, importing, and verifying data.
- `C_state`: migrating checkpoints, offsets, timers, and workflow progress.
- `C_integration`: swapping connectors, identities, networking, and APIs.
- `C_operations`: rebuilding operational tooling and workflows.
- `C_parallel`: running two environments concurrently during cutover.
- `C_risk`: contingency for downtime, output discrepancies, and incidents.

This is an analytical framework, not a rigid accounting formula. Every term needs documented assumptions, an owner, and an estimate confidence level.

## 4. Distinguishing Syntactic Portability from Semantic Portability

Two engines can accept the exact same statement while returning different results.

### 4.1. SQL Dialects

Standard SQL provides a common baseline, yet databases add vendor extensions. Differences can appear in:

- Date/time functions and timezones.
- String collations and Unicode comparison.
- Numeric types, precision, overflow, and casts.
- Null semantics in extensions or functions.
- `LIMIT`, pagination, and ordering.
- JSON, arrays, structs, and semi-structured data.
- Transaction isolation and locking.
- DDL, indexes, partitions, and materialized views.
- Optimizer hints and execution extensions.

A query parsing cleanly on two engines does not prove equivalent outputs. Test on datasets containing nulls, duplicates, boundary values, timezones, and relevant collations.

### 4.2. DSLs and Rule Engines

DSLs may share similar syntax while differing in:

- Scoping and name resolution.
- Type inference and coercion.
- Evaluation order and short-circuiting.
- Null/missing semantics.
- Rule priority and conflict resolution.
- Error recovery and diagnostics.
- Side effects, retries, and transaction boundaries.

If business logic relies on undocumented behavior, porting the DSL can alter decisions without raising syntax errors.

### 4.3. Streaming and Time Semantics

Two streaming engines may both support event-time windows while differing in watermarks, allowed lateness, triggers, state cleanup, output modes, and recovery. Translating window syntax alone does not guarantee identical outputs when late events or replays occur.

### 4.4. Desired-State and Infrastructure DSLs

Two platforms may both accept `replicas: 3`, while differing in rollout mechanics, health checks, replacements, dependency ordering, drift detection, and rollbacks. Contracts must describe target state and convergence behavior, not just YAML shapes.

## 5. Establishing Explicit Contracts at Boundaries

A *contract* specifies what a component provides and what it expects from other components. It enables swapping implementations without forcing every caller to change.

A solid contract should cover:

1. **Data contract:** schemas, types, nullability, encoding, units, and evolution.
2. **Semantic contract:** outcomes, ordering, time, consistency, and transactions.
3. **Capability contract:** which features are supported, conditional, or unsupported.
4. **Error contract:** error codes, retryability, partial results, and cancellation.
5. **Resource contract:** size limits, durations, concurrency, and quotas.
6. **Security contract:** identities, authorization, encryption, and secret handling.
7. **Operational contract:** metrics, logs, traces, backups, recovery, and SLOs.
8. **Lifecycle contract:** versioning, deprecation, export, and migration.

### 5.1. Contracts Must Describe Observable Semantics

For instance, rather than writing "supports aggregates," specify:

- How `SUM` handles nulls.
- Result types and precision.
- Whether empty sets yield `null` or `0`.
- Whether duplicates are preserved or eliminated.
- Whether results carry ordering guarantees.
- Whether overflows fail or saturate.

These details determine whether an engine is actually replaceable.

### 5.2. Contracts Should Not Lock In Implementation Details

Contracts should describe guarantees callers may depend on without promising internal algorithms. For example, guaranteeing "rows ordered by `created_at` ascending with `id` tie-breaker" is far more flexible than promising "always uses B-tree index X."

Implementations can swap indexes, join strategies, or schedulers without breaking the contract as long as external outputs and guarantees hold.

### 5.3. Capability Profiles

Not every engine supports every feature. Publish a versioned capability profile:

```yaml
engine_contract:
  contract_version: "2.1"
  sql:
    recursive_cte: supported
    lateral_join: conditional
    user_defined_aggregate: unsupported
  semantics:
    null_comparison: sql_three_valued
    decimal_overflow: error
    result_order_without_order_by: unspecified
  streaming:
    event_time: supported
    late_event_updates: conditional
    exactly_once_sink: connector_dependent
```

This is an illustrative example. Each value must be verified against the real engine and connectors. Capability profiles let applications decide which features are safe to use rather than guessing from product names or versions.

## 6. Adapters and Anti-Corruption Layers

Adapters translate between stable application contracts and vendor-specific APIs.

```mermaid
flowchart LR
    A[Domain specification] --> B[Stable application contract]
    B --> C[Provider adapter]
    C --> D[Vendor engine / service]
    D --> C
    C --> B
    B --> E[Application result]
```

Adapters can handle:

- Type and schema translation.
- Error code mapping to a shared error model.
- Transaction, retry, and timeout mapping.
- Selecting equivalent capabilities.
- Normalizing timestamps, decimals, and null semantics.
- Hiding vendor-specific APIs from domain/application layers.

### 6.1. Adapters Cannot Invent Semantics a Provider Lacks

If a provider lacks atomic multi-sink transactions, an adapter cannot turn multiple independent writes into a true transaction merely by renaming APIs. It can implement sagas/compensation or outboxes, yet those are distinct semantics that must be documented.

### 6.2. Avoid Turning Adapters into a Second DSL

If an adapter accumulates heavy business logic and provider-specific branches, the abstraction becomes harder to maintain than calling APIs directly. Keep adapters focused on contract and capability translation; keep domain logic in independently testable layers.

### 6.3. Anti-Corruption Layers

An anti-corruption layer shields the domain model from external concepts. For instance, the domain uses `CustomerId` and `Money`, while the provider uses string keys and custom-scaled decimals. The translation layer defines mappings and validation.

Never let vendor-specific types, status codes, or exceptions spread across the codebase.

## 7. Designing Data Contracts and Exchange Formats

Data contracts must define both schemas and interpretation. Open formats such as JSON, CSV, Avro, or Parquet ease exchange, yet open formats alone do not guarantee portability.

### 7.1. Schemas Are More Than Column Lists

Data contracts should record:

- Field names and types.
- Nullability and defaults.
- Units, currencies, and timezones.
- Encoding, collation, and normalization.
- Enum/status semantics.
- Primary keys and uniqueness.
- Ordering if applicable.
- Evolution and compatibility rules.
- Data quality constraints.

For example, `amount: decimal(12,2)` is incomplete without currency, rounding mode, and overflow policy.

### 7.2. Schema Evolution

Schema edits can include:

- Adding optional fields.
- Adding required fields.
- Renaming or removing fields.
- Changing types or precision.
- Changing enum semantics.
- Changing timestamp meaning.

Distinguish backward, forward, and full compatibility under concrete contracts. Never assume adding a column is always safe if consumers run `SELECT *` or use positional serializers.

### 7.3. Canonical Data Models

A canonical model reduces pairwise mappings across providers. Yet a lowest-common-denominator model strips critical capabilities, while an overly broad model turns into a union of every vendor quirk.

Keep the domain model sized to business needs, using explicit extensions/capabilities for non-standard features. Never force all providers into an artificial abstraction.

### 7.4. Table Formats and Catalogs

For data lakes or analytics platforms, inspect separately:

- File formats.
- Table formats and transaction logs.
- Catalog/metadata services.
- Partitioning and schema evolution.
- Snapshots/time travel.
- Delete/update semantics.
- Access control and encryption metadata.

Exporting Parquet files alone does not migrate a table if transaction logs, snapshots, delete vectors, schema history, or catalog metadata are lost. Migration contracts must include necessary metadata.

## 8. Migrating State, Not Just Data

For streaming, workflows, and desired-state controllers, state can matter even more than code.

Types of state to identify:

- Consumer offsets and event positions.
- Window state, timers, and watermarks.
- Checkpoints/savepoints.
- Workflow task statuses, retry counts, and scheduled timers.
- Rule engine sessions or agenda state.
- Controller generations, resource versions, and reconciliation progress.
- Idempotency keys and outbox positions.

### 8.1. Are State Formats Documented?

If checkpoints are readable only by an exact runtime build or proprietary binary, changing engines may require replaying full event histories or rebuilding state from scratch. Assess retention costs and replay durations before selecting a platform.

### 8.2. Replaying Instead of Migrating State

Replaying from an event log can rebuild state when:

- History is complete and retained.
- Event ordering/timestamps are deterministic.
- Historical logic and schema versions are restorable.
- Side effects are guarded against re-triggering externally.
- Replay throughput fits the cutover window.

Replay is not free. Months of history can take hours or days to rebuild.

### 8.3. Migrating State with Reconciled Checkpoints

A strategy may pause new inputs, capture a checkpoint, export state under contract, import into the new engine, reconcile counts/checksums, and resume from an agreed offset. Avoid gaps or duplicate processing at the cutover boundary.

### 8.4. Exactly-Once and Side Effects

State migrations can reprocess events. If sinks are non-idempotent or lack compatible commit protocols, duplicate emails, payments, or messages can fire. Design deduplication, outboxes, idempotency keys, or compensation.

## 9. Contracts for Time, Ordering, and Consistency

These areas commonly cause subtle discrepancies.

### 9.1. Time Contracts

Clarify:

- Event time, ingestion time, or processing time.
- Timestamp units and timezones.
- Watermark strategies.
- Allowed lateness and late-event policies.
- Window boundaries.
- Timer/retry semantics.
- Clock skew and replay handling.

Two engines both advertising "5-minute windows" can yield different outputs if watermarks or window boundaries differ.

### 9.2. Ordering Contracts

Never rely on physical ordering without explicit guarantees. Where ordering is needed, define sort keys and tie-breakers. In partitioned streams, ordering may hold only within a partition or per key.

### 9.3. Consistency and Transaction Contracts

Specify:

- Read consistency or isolation levels.
- Atomicity across single writes or multiple sinks.
- Commit and rollback boundaries.
- Retries after timeouts.
- Partial results and duplicate behavior.
- Idempotency and deduplication.

Never label a pipeline "transactional" broadly when only one stage runs inside a transaction.

## 10. Contracts for Errors, Retries, and Cancellation

Applications need to know which errors are retryable and what state remains after timeouts.

An error contract should define:

- Stable error codes/categories.
- Phase: parse, analysis, planning, execution, commit.
- Retryable vs. permanent.
- Retry-after/backoff hints if available.
- Whether partial outputs or side effects already occurred.
- Cancellation semantics.
- Correlation IDs and diagnostic context.

Example shared error model:

```json
{
  "code": "CONNECTOR_TIMEOUT",
  "phase": "EXECUTION",
  "retryable": true,
  "operationId": "op-1042",
  "partialCommit": false,
  "correlationId": "trace-7f21"
}
```

Adapters map vendor-specific errors into the shared model without stripping investigative details. Retain `providerCode` in a controlled extension field.

## 11. Contracts for Capabilities and Proprietary Extensions

Applications can use vendor features while explicitly tracking dependency exposure.

Classify features:

- **Portable core:** inside the shared contract with at least one verified alternative implementation.
- **Conditional capability:** supported only when provider/connector conditions hold.
- **Provider extension:** proprietary feature isolated behind an adapter.
- **Unsupported:** no equivalent implementation; callers must choose an alternative behavior.

### 11.1. Capability Negotiation

At startup or deploy time, applications query adapters for capability profiles. If a query needs `recursive_cte` and the provider lacks it, fail at deployment/validation rather than waiting for production failure.

### 11.2. Never Silently Fall Back to Different Semantics

If Provider A supports atomic transactions while Provider B offers only eventual consistency, adapters must never silently fall back without surfacing it. Callers must know which contract applies.

### 11.3. Feature Flags for Extensions

Vendor-specific features should be enabled deliberately and tracked for usage. Attach metadata to queries/jobs showing how much of the workload depends on an extension—crucial input when estimating exit costs.

## 12. Contract Tests and Portability Tests

Contract documents only help when tests verify implementations fulfill them.

### 12.1. Contract Conformance Tests

A suite can verify:

- Schema and type mappings.
- Null, duplicate, ordering, and decimal semantics.
- Error codes and retryability.
- Transaction/commit behavior.
- Timezone, timestamp, and window boundaries.
- Capability profiles.
- Export/import and recovery behavior.

Running the same test suite across adapters/providers catches divergences.

### 12.2. Golden Tests

For key queries or rules, build business-confirmed input fixtures and expected outputs. Run across the current engine and candidate alternatives, comparing under contract:

- Bag equality if unordered.
- Ordered equality if order is guaranteed.
- Decimal/tolerance rules.
- Error outcomes for invalid inputs.
- Side effects and commit states where relevant.

Never compare outputs as raw text strings when order or formatting is outside the contract.

### 12.3. Differential Testing

Run identical workloads through two implementations and compare outputs, diagnostics, and state transitions. Use boundary fixtures: nulls, duplicates, timezones, overflows, skew, late events, and retries.

### 12.4. Performance Portability

A query can be accurate on both engines while running far slower on the replacement. Benchmark representative workloads and document thresholds for latency, throughput, memory, I/O, and cost.

### 12.5. Export/Import Testing

Do not merely test that export writes a file. Import it into a target environment and check:

- Row counts and checksums.
- Schemas and metadata.
- Required partition/snapshot histories.
- Access permissions and encryption.
- State, offsets, and ability to resume processing.
- Query outputs post-import.

## 13. Designing Exit Plans Before You Need Them

An exit plan is an actionable procedure to switch providers or self-host an alternative implementation. It requires more substance than "we can migrate if needed."

An exit plan should specify:

1. Trigger: what conditions prompt leaving the provider?
2. Scope: which workloads, data, state, connectors, and integrations are affected?
3. Target: which replacement provider or architecture is selected?
4. Gaps: which semantics/capabilities lack equivalents?
5. Data plan: export, transfer, import, validation, and retention.
6. State plan: checkpoints, replay, offsets, and cutover boundary.
7. Application plan: rewrites, adapters, and feature replacements.
8. Operations plan: IAM, secrets, monitoring, backups, recovery, and on-call.
9. Validation: contract, correctness, performance, and security tests.
10. Rollback: return conditions and preventing split-brain/duplicates.
11. Cost/timeline: staffing, schedule, fees, and risks.
12. Ownership: who owns each workstream.

### 13.1. Test Data Exports Periodically

Waiting until a migration is urgent to test export can reveal incomplete exports or multi-day export durations too late. Run periodic test exports, check checksums, and measure timings.

### 13.2. Rehearse Migrations

Run rehearsals on representative workloads or datasets. Measure actual timings, uncover missing tools, validate runbooks, and estimate downtime.

### 13.3. Define Bounded Rollback

Once the new system accepts writes, reverting to the old system is rarely trivial. Clarify source of truth, replication direction, write freezes, reconciliation, and handling writes generated during cutover.

## 14. Migration Strategies

No single migration strategy suits every system.

### 14.1. Big-Bang Migration

Switch the entire workload at once.

Suits small scopes with acceptable downtime and simple state transfer. High risk when dependencies or rollbacks are complex.

### 14.2. Strangler Pattern

Migrate one domain/workload at a time behind adapters or routing layers. The legacy system continues serving unmigrated portions.

Limits blast radius per cutover, at the cost of operating two systems and maintaining stable contracts during transition.

### 14.3. Dual-Run and Shadow Traffic

Send identical inputs to old and new systems while only one triggers official side effects. Compare outputs, latencies, resources, and diagnostics.

If the new system sends emails, processes payments, or writes production data, shadow runs risk duplicate side effects. Use mocked sinks, read-only modes, or side-effect suppression.

### 14.4. Data-First Migration

Move data and metadata first, then migrate workloads. Suits large datasets needing separate import verification.

### 14.5. Logic-First Migration

Standardize contracts, isolate vendor-specific logic, and introduce adapters first, then swap engines or connectors. Reduces structural risk without eliminating semantic gaps.

## 15. Example: Migrating a SQL Pipeline to Another Engine

Suppose an existing pipeline runs:

```sql
SELECT
  customer_id,
  DATE_TRUNC('day', paid_at) AS paid_day,
  SUM(amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id, DATE_TRUNC('day', paid_at);
```

Before migrating, list every contract detail to verify:

| Topic | Question to Verify |
| --- | --- |
| Timestamp | Is `paid_at` a UTC instant or a local timestamp? |
| `DATE_TRUNC` | Which timezone governs day boundaries? |
| Decimal | Does `amount` keep identical precision/scale and overflow behavior? |
| Null | How are null `paid_at` or `amount` values handled? |
| Duplicates | Are duplicate orders kept or deduplicated by ID? |
| Grouping | Do null keys and collations share identical semantics? |
| Output order | Is `ORDER BY` required? |
| Incremental updates | Can late orders update past aggregates? |
| Transactions | Do outputs commit atomically or allow partial writes? |

Build fixtures around midnight boundaries, DST transitions if local timezones apply, precision limits, nulls, and duplicates. Execute on both engines, compare outputs under contract, and benchmark on representative data.

If the new engine lacks a `DATE_TRUNC` with matching semantics, write a time-normalizing adapter/function—and test it independently without relying on machine default timezones.

## 16. Example: Migrating Workflows or Stream State

Suppose a pipeline uses:

- 5-minute event-time windows.
- 2-minute watermark delay.
- 10-minute allowed lateness.
- Checkpoints every 30 seconds.
- Upsert sinks keyed by `(device_id, window_start)`.

When migrating engines, do not merely translate window syntax. Verify:

- Watermark strategies and idle-partition behavior.
- Window boundaries and timestamp precision.
- How long late events remain accepted.
- Update/upsert and key semantics.
- Whether state exports/imports cleanly or requires replay.
- Offset/checkpoint cutovers without dropping or duplicating events.
- Sink idempotency during replay.
- Recovery from mid-commit failures.

If the new engine cannot import checkpoints, replay the event log from a defined offset/snapshot. Account for replay duration and prevent unintended side effects.

## 17. Deciding When to Adopt Proprietary Features

Vendor features can be well worth their lock-in cost. Make the trade-off deliberately.

A decision matrix can evaluate:

| Criterion | Question |
| --- | --- |
| Value | What performance, reliability, or velocity does the feature unlock? |
| Blast radius | How many workloads or domains will depend on it? |
| Substitutability | Do other providers offer equivalent capabilities? |
| Exit cost | How much logic, data, state, and ops work would migration require? |
| Data access | Can data be exported completely, automatically, and verifiably? |
| Contract | Are semantics documented and tested? |
| Commercial | What are pricing, egress, commitments, and exit clauses? |
| Operational | Can the team operate it during provider outages? |

### 17.1. Record Exceptions

When approving a vendor extension, record:

- The feature and dependent workloads.
- Expected benefits.
- Which contract/capability is extended.
- Approver and review date.
- Exit path and estimated cost.

This makes dependencies deliberate architectural choices rather than accidental drift.

### 17.2. Do Not Over-Abstract Everything Prematurely

A lowest-common-denominator abstraction across multiple providers introduces limits and conditional branches. If a workload runs on one provider with no portability requirement, premature abstraction complicates code without meaningfully lowering risk.

Place contracts at high-value boundaries: data exchange, domain APIs, side effects, security, state, and integration. You do not need to hide every implementation detail.

## 18. Anti-Patterns That Increase Lock-In

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Using undocumented proprietary features | Unknown which workloads depend on them | Capability inventories and exception registers. |
| Testing only syntax on new engines | Results may silently diverge | Semantic conformance and golden tests. |
| Letting vendor types leak across domain | Every layer requires edits when switching | Canonical/domain models and adapters. |
| Never rehearsing data exports | Missing metadata discovered too late | Periodic exports, checksums, and import tests. |
| Ignoring checkpoints/state | Data exists, yet processing cannot resume cleanly | State migration/replay plans. |
| Relying on default timezones/collations | Results vary by environment | Declare explicitly in contracts. |
| Silent fallbacks | Semantics change unnoticed | Capability negotiation and explicit failures. |
| Comparing license costs alone | Ignores egress, staffing, and migration | Full-lifecycle TCO analysis. |
| Never rehearsing rollbacks | Cutover risks split-brain or duplicates | Rehearse and establish sources of truth. |
| Putting all domain logic in adapters | Integration layer becomes a bottleneck | Keep domain logic outside adapters. |

## 19. Process for Managing Vendor Dependencies

A practical workflow:

1. **Inventory:** list vendor-dependent SQL extensions, DSL features, UDFs, connectors, storage, APIs, and operations.
2. **Classify:** portable core, conditional capability, provider extension, or unsupported.
3. **Measure usage:** which queries/jobs use proprietary features, how often, and how critical.
4. **Define contracts:** data, semantics, errors, resources, security, operations, and lifecycle.
5. **Isolate boundaries:** place adapters/anti-corruption layers at integration and domain seams.
6. **Write conformance tests:** golden, differential, state, failure, and performance tests.
7. **Verify exports:** can data, metadata, state, and audits be extracted?
8. **Estimate exit costs:** rewrites, data, state, integration, ops, parallel run, and risk.
9. **Rehearse migrations:** run representative workloads/datasets, time them, and spot gaps.
10. **Monitor new dependencies:** review new extensions and version contract changes.
11. **Maintain exit plans:** owners, triggers, targets, rollbacks, and review schedules.

## 20. Checklist Before Committing to a Declarative Platform

Before making a long-term commitment, answer:

- Can all data and metadata be extracted in documented formats?
- Can state, checkpoints, and offsets be exported or replayed to resume?
- Does the language follow open standards or provide clear capability profiles?
- Are critical semantics documented as testable contracts?
- Can conformance tests run on an alternative implementation?
- Do UDFs/plugins tie into proprietary ABIs or runtimes?
- Are error, retry, cancellation, and transaction behaviors explicit?
- Can identities, policies, audits, and secrets migrate?
- Can monitoring, backups, and recovery be rebuilt elsewhere?
- Are egress, parallel-run, and termination costs known?
- Has a partial export/import workflow been rehearsed?
- Who owns the exit plan, and when is it reviewed?

If critical answers remain unclear, make resolving them a prerequisite before expanding adoption or signing long-term commitments.

## 21. Connection to Declarative Programming

Declarative programming separates specifications from execution mechanisms. This creates the opportunity to swap engines while keeping business logic intact—but only when boundaries and semantics are well-defined.

A highly replaceable architecture typically features:

- Domain specifications decoupled from internal vendor APIs.
- Data contracts explicitly stating schemas and value semantics.
- Capability profiles exposing conditional support transparently.
- Adapters isolating proprietary APIs and error models.
- Tested state/data export and replay procedures.
- Contract tests verifying outputs, errors, and side effects.
- Exit plans covering operations, security, cost, and rollback.

Not every system needs multi-provider portability. Yet every critical system should know what it depends on, what value it receives in return, and what leaving would take.

## Conclusion

Vendor lock-in can reside in syntax, semantics, runtimes, connectors, data formats, state, operations, and commercial contracts. Syntactic portability does not guarantee semantic portability; exporting raw data files does not mean metadata, checkpoints, or operational workflows transferred cleanly.

Identify dependencies, define verifiable contracts, publish capability profiles, isolate extensions behind adapters, test semantics against alternative implementations, and rehearse exports/imports and rollbacks. When exit plans have clear owners, timelines, cost estimates, and test evidence, organizations can capture a vendor's full value while preserving future freedom of choice.
