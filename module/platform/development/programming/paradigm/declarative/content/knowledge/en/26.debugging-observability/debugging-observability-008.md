# Recording Specification, Data, and Environment Versions for Reproduction

## Objectives

After this lesson, you will be able to:

- Explain why reproducing a bug in a declarative system requires saving the specification, data, and execution environment.
- Distinguish content versions from schema, runtime, dependency, and execution plan versions.
- Identify the metadata to capture for a query, DSL, stream pipeline, or desired-state reconciler run.
- Build a reproduction bundle containing identifiers, timestamps, effective configuration, data snapshots, and execution traces.
- Distinguish exact replay, semantic replay, and approximate replay.
- Use hashes and immutable artifact references to identify inputs accurately.
- Combine logs, metrics, and distributed traces to follow an execution.
- Protect sensitive data when storing fixtures and sharing reproduction bundles.
- Replay an execution safely when the system has side effects.
- Establish an evidence-collection workflow so bugs reproduce reliably across developer machines and CI.

## 1. Why Record Specifications, Data, and Environments?

A declarative program describes the desired result, condition, or state. The engine interprets that description against concrete data and a specific environment. When results are wrong, saving only the error message is rarely enough to locate the cause.

For example, a query returns lower revenue than expected. The cause could sit in multiple layers:

- The query specification changed between two runs.
- A schema changed a field's type or meaning.
- Some payments were not yet committed at read time.
- The query used a different timezone to compute calendar dates.
- The optimizer picked a different execution plan after statistics updated.
- A filter depended on a feature flag or tenant context.
- An event arrived late, duplicated, or was read from a different offset.
- The runtime or database version had different semantics.

Saving only query text and a stack trace leaves you guessing which data, configuration, or engine version the failing run used.

Reliable reproduction requires recording **every input influencing the result**, along with the versions of the components interpreting those inputs.

~~~text
                 Reproduction context
                         |
       +-----------------+-----------------+
       |                 |                 |
       v                 v                 v
  Specification       Data state       Environment
       |                 |                 |
       +-----------------+-----------------+
                         |
                         v
                    Execution
                         |
             +-----------+-----------+
             |                       |
             v                       v
          Result                 Observability
                              logs / metrics / traces
~~~

### 1.1. A Run Has Multiple Input Layers

The outcome can be modeled as:

~~~text
Result = Execute(
    specification,
    data snapshot,
    effective configuration,
    runtime and dependencies,
    clock and time zone,
    execution plan,
    external service responses
)
~~~

Not every system needs to capture all of these pieces for every run. Whenever a factor can change semantics or outputs, you must be able to pinpoint the exact value used.

### 1.2. Reproduction Means Reconstructing Context

Reproducing is not simply re-running the same statement. A solid reproduction answers:

- Which specification was executed?
- Which data was read?
- What was the effective configuration?
- Which runtime and dependency versions ran?
- What state were the clock and timezone in?
- Which plan or execution strategy did the engine select?
- What responses did external dependencies return?
- What outputs and side effects were observed?

The more complete these answers, the narrower the root-cause search space.

## 2. Distinguishing Version Types

Do not collapse everything into one generic version field. Each layer has its own lifecycle and meaning.

| Layer | Examples | What Must Be Identified |
|---|---|---|
| Specification | SQL, DSL, rule, desired-state document | Content and logic version |
| Schema | JSON Schema, database schema, event schema | How data is interpreted |
| Application | Service build, commit SHA | Executable code |
| Engine | Query engine, rule engine, reconciler | Semantics and algorithms |
| Runtime | Java, JVM, operating system | Execution platform |
| Dependency | Driver, library, plugin | Behavior of dependent components |
| Configuration | Timeout, feature flag, timezone | Effective values at runtime |
| Data | Snapshot, fixture, source offset | Observed dataset |
| Execution plan | Query plan, DAG, workflow graph | How the engine executed |
| External contract | API version, provider response | External data and behavior |

An unchanged query text can still return different results if the database schema or collation changes. An unchanged DSL file can change meaning if a function's implementation version bumps.

### 2.1. Content Version vs. Semantic Version

Content version identifies stored content, such as a policy file's revision.

Semantic version describes behavioral or contract compatibility. Two distinct file contents can be semantically equivalent; conversely, the same source text can run differently when function implementations or engine semantics change.

Therefore, a reproduction bundle should capture both content identifiers and the versions of interpreting components.

### 2.2. Hashes Do Not Replace Artifacts

A hash checks whether two pieces of content match, but it cannot supply the content itself for reproduction.

A SHA-256 digest of a query or configuration is useful only if the underlying artifact remains retrievable from version control, an artifact store, or an immutable registry.

Store both:

- An immutable artifact reference.
- The content hash.
- The corresponding schema/version.
- Storage location and access controls.

Never use a mutable file path or branch name as the sole identifier, since contents there can change.

## 3. Recording Specification Versions

A specification may be SQL, a DSL, a rule set, a configured Java Stream pipeline, JSON/YAML configuration, or a desired-state document.

### 3.1. Original Content and Canonical Form

Keep the original source artifact so developers can read exactly what executed.

You can supplement it with canonical forms:

- Formatted SQL with parameter schemas.
- Parsed DSL normalized AST.
- Configuration after merging defaults and overrides.
- Rule sets after resolving imports or references.

Canonical forms aid comparison and diagnosis, yet they should not replace original source when comments, source locations, or declaration order carry meaning for tooling.

### 3.2. Recording Content Hashes

Hashes detect whether artifacts changed:

~~~text
specification:
  artifact: policies/discount-rule@revision-42
  sha256: 8c...f1
  languageVersion: 3
~~~

This structure is illustrative; hashes must be computed over bytes according to a defined canonicalization rule.

Standardize:

- Hash raw bytes or canonical representation?
- UTF-8 encoding or another encoding?
- Are line endings normalized?
- Are comments or whitespace stripped?
- Are imported references hashed separately or bundled?

Without clear canonicalization, two systems may compute different hashes for semantically identical content.

### 3.3. Recording Specification Dependencies

A DSL can reference external functions, schemas, or modules:

~~~text
rule: discount-policy
imports:
  - customer-functions@2.4
  - money-types@1.8
schema:
  - order-schema@7
~~~

Saving only the rule file without dependency versions risks replaying against a different implementation.

For queries, dependencies include views, stored procedures, UDFs, collations, and schemas. For desired state, dependencies include CRD/API versions, controller versions, and admission policies.

### 3.4. Recording Parameters Separately from Source

Avoid baking runtime values directly into source text. Record typed parameters and values per security policy:

~~~json
{
  "parameters": {
    "tenantId": {
      "type": "TEXT",
      "valueRef": "protected-fixture/tenant-17"
    },
    "minimumTotal": {
      "type": "DECIMAL",
      "value": "1000.00"
    }
  }
}
~~~

Sensitive identifiers or secrets can reference an access-controlled fixture. Ensure the reference persists and never points to mutable data.

## 4. Recording Schemas and Data Contracts

The same payload can be interpreted differently when schemas change.

For example, an amount field used to be an integer in minor units and later became a decimal in major units. Source query text stays identical, yet results differ by a scale factor if consumers ignore schema versions.

Record:

- Schema identifier and version.
- Compatibility mode.
- Data types and precision.
- Nullability.
- Default values.
- Enum versions.
- Timezone and timestamp semantics.
- Field mappings or transformation versions.

### 4.1. Schema Version Does Not Equal Data Snapshot

The schema defines structure and meaning. The snapshot defines which exact data was processed.

Reproducing a data bug requires both. The same snapshot under a different schema produces different outcomes, just as the same schema over a different snapshot does.

### 4.2. Schema Registries and Event Sources

For event streams, save:

- Event type.
- Schema ID/version.
- Producer version.
- Partition and offset.
- Event timestamp.
- Ingestion timestamp if available.
- Event ID or idempotency key.

This reveals which exact messages entered the pipeline and under which contract the consumer parsed them.

## 5. Recording Exactly What Data Was Read

Source data constantly mutates. Replay requires knowing which state the run observed.

Data states can be pinned differently depending on the system:

- Database snapshots or transaction snapshots.
- Backup/restore points.
- Versioned dataset fixtures.
- Object storage version IDs.
- Event log offset ranges.
- CDC checkpoints.
- Table partitions and ingestion batch IDs.
- Immutable file manifests.

Not every source supports immutable snapshots. Where original data cannot be frozen, explicitly document the achievable level of reproducibility.

### 5.1. Database Snapshots

A query may read multiple tables inside a transaction. If reads do not share one snapshot, results can mix states from different points in time.

A reproduction record should note:

- Database engine and version.
- Database/schema identifier.
- Transaction isolation level.
- Snapshot or transaction timestamp if exposed by the engine.
- Migration/schema version.
- Query parameters.
- Read replica or endpoint used if that affects freshness.
- Involved tables/views.

Snapshot identifiers are meaningful only within the database's specific mechanism. Never assume an arbitrary wall-clock timestamp suffices to restore a snapshot.

### 5.2. Versioned Fixtures

For tests or bug reports, build compact representative fixtures:

~~~text
fixture:
  id: paid-orders-edge-case-04
  revision: 3
  contentHash: sha256:...
  schema: order-schema@7
  records: 12
~~~

Fixtures must preserve foreign-key relationships, duplicates, nulls, and edge-case timestamps. When updating a fixture, bump its revision or create a new artifact; never silently overwrite fixtures used in regression tests.

### 5.3. Never Copy Production Data Indiscriminately

Production data may contain personal data, secrets, or access-restricted records.

Safer alternatives:

- Synthetic data generated from schemas.
- Controlled de-identified fixtures.
- Minimal snapshots containing only required fields.
- References to secure artifact stores with access controls and expirations.
- Hashes or summary statistics when raw values are unnecessary.

De-identification must preserve bug-triggering properties such as distributions, relationships, string lengths, and patterns. Stripping the condition that caused the failure renders the fixture useless.

## 6. Recording Stream Sources and Offsets

In stream processing, timestamps alone do not identify consumed inputs. You need log or source positions.

Example:

~~~yaml
source:
  topic: payments
  partitions:
    "0":
      startOffset: 1200
      endOffset: 1450
    "1":
      startOffset: 800
      endOffset: 940
  eventSchema: payment-event@5
  watermarkPolicy: bounded-out-of-orderness-30s
~~~

Interpret offset ranges per the source connector's semantics, including inclusive vs. exclusive end offsets and committed checkpoints.

### 6.1. Offsets and Event Time Are Orthogonal Dimensions

Offsets identify message positions in a log. Event time marks when business events occurred.

Replaying the same offset range replays the same messages, yet outcomes can still differ if:

- Watermark policies changed.
- Processing-time timers shifted.
- External lookups return newer data.
- Deduplication state was not restored.
- Schemas or function implementations changed.

Therefore, record both offsets and event-time policies.

### 6.2. Recording Checkpoints

A checkpoint may capture:

- Source offsets.
- Operator state.
- Watermarks.
- Timer states.
- Sink transaction metadata.
- Runtime/operator versions.

Replaying from offset zero without restoring state can yield different outputs than replaying from a checkpoint. Reproduction records must state the starting point clearly.

## 7. Recording the Execution Environment

The environment encompasses runtime, OS, dependencies, database drivers, engine plugins, and configuration.

Example:

~~~yaml
runtime:
  applicationBuild: "service-2026.12.09+8f31c2"
  javaVersion: "21.0.x"
  os: "linux-amd64"
  engine: "query-engine-4.2.1"
  databaseDriver: "jdbc-driver-9.1"
  locale: "en-US"
  timeZone: "UTC"
~~~

Example values illustrate structure only. A real reproduction bundle must pull values from the actual running runtime rather than filling in intended settings.

### 7.1. Recording Build Identity

Capture:

- Git commit or immutable build ID.
- Container image digest.
- Build tool and dependency lockfiles.
- Compiler/runtime versions.
- Plugin/module versions.
- Feature flags.
- Migration versions.

Container tags are mutable and can be repointed. Digests are far better identifiers for immutable images.

### 7.2. Recording Effective Configuration

Configuration merges multiple sources: defaults, files, environment variables, command lines, remote configs, or feature flag services.

Saving only base config files is insufficient. Save **effective configuration** post-merge, or a manifest recording provenance and precedence for each value.

~~~yaml
effectiveConfig:
  timeoutMs:
    value: 5000
    source: environment
  maxRows:
    value: 10000
    source: application-default
  newPlanner:
    value: false
    source: feature-flag
~~~

Never store plaintext secrets. Use secret references/versions or safe fingerprints to track credential revisions without exposing values.

### 7.3. Recording Timezones, Locales, and Encodings

These defaults often originate from the host machine and vary across local, CI, and production environments.

Capture:

- ZoneId.
- Locale.
- Default charset if code relies on it.
- Calendar or tzdb version when calendar arithmetic matters.
- Decimal/rounding policies.
- Collation if queries rely on string comparison.

Ideally, code specifies these parameters explicitly rather than inheriting host defaults.

## 8. Recording Clocks and Randomness

Time and randomness can alter outputs even when source code and data match.

### 8.1. Clocks

For an execution, record:

- Start instant.
- End instant.
- Clock source.
- Business calendar timezone.
- Virtual clock or timer schedules in tests.
- Event-time watermarks in stream processing.

Start/end timestamps cannot replace a clock sequence if a program reads the clock repeatedly and results depend on call order. For exact test reproduction, use fixed or controllable clocks and record time-advancement schedules.

### 8.2. Random Seeds

If an execution uses randomness for sampling, jitter, partitioning, or tie-breaking, record both the seed and PRNG algorithm.

Identical seeds guarantee identical sequences only when:

- Algorithm and generator version match.
- Invocation ordering matches.
- Thread/partition assignment matches.
- No external entropy mixes in.

Parallel execution can consume random values in varying orders. Record the seeding strategy or per-partition seeds rather than a single global number.

### 8.3. Non-Deterministic IDs and Ordering

Random UUIDs, hash iteration orders, or concurrent scheduling can alter outputs across runs.

Distinguish:

- Values essential to semantics.
- Values meant solely for tracing.
- Ordering not guaranteed by contract.

When order is unspecified, compare outputs as sets or multisets. Do not force artificial ordering just to make tests pass if the contract does not require it.

## 9. Recording Execution Plans

A declarative specification leaves execution mechanics open. Engines pick plans based on statistics, indexes, configuration, or version.

For query engines, capture:

- Logical plan.
- Physical plan if available.
- Optimizer version.
- Relevant statistics or catalog versions.
- Index and schema metadata.
- Estimated/actual row counts when available.
- Operator metrics such as scans, joins, sorts, and spills.
- Query fingerprint.

For DSL engines, capture:

- Parsed AST or normalized AST.
- Semantic model.
- Function registry version.
- Compiled vs. interpreted mode.
- Plan hash.

For desired-state reconcilers, capture:

- Desired revision.
- Observed generation/resource version.
- Dependency states.
- Reconciliation diff or action plan.
- Controller build and policy version.

### 9.1. Different Plans Are Not Always Bugs

Two physical plans can differ yet yield semantically equivalent results. Optimizers are free to choose cheaper execution strategies.

When reproducing correctness bugs, compare semantics and data. When reproducing performance bugs, execution plans, statistics, and runtime behavior become paramount.

### 9.2. Plan Capture Has Overhead

You do not need full plans for every run. Instead:

- Capture query fingerprints and plan hashes for every execution.
- Capture full plans via sampling or on failure.
- Capture plans and operator metrics when latency exceeds thresholds.
- Bound artifact sizes.
- Redact sensitive literals or field names.

Ensure capturing plans neither degrades latency materially nor leaks sensitive data.

## 10. Reproduction Bundles

A reproduction bundle packages all artifacts and metadata required to reconstruct a run's context.

Example manifest:

~~~yaml
reproduction:
  id: run-7f31a2
  createdAt: "2026-12-09T10:15:30Z"
  purpose: "Investigate incorrect paid-order total"

specification:
  artifact: "queries/paid-total@revision-42"
  sha256: "sha256:..."
  languageVersion: "sql-dialect-v3"

data:
  snapshotRef: "secure-fixtures/payments-snapshot-18"
  schemaVersion: "payment-schema@5"
  contentHash: "sha256:..."

environment:
  applicationBuild: "service@8f31c2"
  engineVersion: "query-engine@4.2.1"
  databaseVersion: "database@16.x"
  driverVersion: "jdbc@9.1"
  timeZone: "UTC"
  locale: "en-US"

execution:
  startedAt: "2026-12-09T10:15:00Z"
  clockMode: "fixed"
  randomSeed: 41821
  planHash: "sha256:..."
  isolationLevel: "REPEATABLE_READ"

observability:
  traceId: "4bf92f..."
  correlationId: "incident-2031"
  logArtifact: "artifacts/logs/run-7f31a2"
~~~

This example is illustrative. Real bundles need versioned schemas, validation, and access controls. Never embed secrets, tokens, or sensitive data directly inside manifests.

### 10.1. Manifests Are Not All the Data

Manifests usually point to external artifacts:

- Source specifications.
- Fixtures or snapshots.
- Runtime images.
- Execution plans.
- Logs and traces.
- Recorded external responses.

Each reference needs an explicit retention policy. A manifest pointing to deleted artifacts cannot reproduce anything.

### 10.2. Bundles Must Be Immutable

Once a bundle is created for an incident, never mutate it under the same ID. When adding artifacts or refining fixtures, publish a new revision linked to the original bundle.

This guarantees everyone knows the exact evidence behind any conclusion.

## 11. Three Levels of Reproduction

Not every bug can be replayed identically on another machine. Distinguish three levels:

### 11.1. Exact Replay

Exact replay aims to restore identical:

- Source and dependencies.
- Data snapshots.
- Configuration.
- Runtime.
- Clocks and randomness.
- Source offsets/checkpoints.
- External responses.
- Execution modes.

The goal is reproducing identical observable behavior. This is the hardest level, especially with distributed systems or external side effects.

### 11.2. Semantic Replay

Semantic replay preserves input meaning and contracts while allowing runtime or physical plans to differ.

For example, a query runs on a newer database version with a different plan, yet tests verify the result multiset and semantics match.

This level suits verifying correctness, compatibility, and logic regressions.

### 11.3. Approximate Replay

Approximate replay uses representative data or environments when exact originals cannot be restored.

For instance, a synthetic fixture matching distributions and relationships reproduces memory pressure. Outputs may not match byte-for-byte while still exposing the target failure class.

Label approximate replays clearly so they are never mistaken for exact proof.

| Level | Inputs | Goal | Limitations |
|---|---|---|---|
| Exact | Identical artifacts and state | Recreate original behavior | Hard with live dependencies |
| Semantic | Identical semantics and contracts | Verify equivalent outcomes | Plans/runtimes may vary |
| Approximate | Representative data/environment | Reproduce similar traits or failures | Does not prove identical outputs |

## 12. How Logs, Metrics, and Traces Support Reproduction

The three observability signals answer different questions.

- Logs record discrete events and details at a moment in time.
- Metrics measure trends and aggregates over time.
- Traces stitch steps of a request or workflow across services.

Link them using controlled execution IDs, trace IDs, correlation IDs, or domain identifiers.

### 12.1. Structured Logging

Structured logs support field-level querying and grouping:

~~~json
{
  "timestamp": "2026-12-09T10:15:30Z",
  "level": "ERROR",
  "event": "query_execution_failed",
  "executionId": "run-7f31a2",
  "traceId": "4bf92f...",
  "specRevision": "revision-42",
  "dataSnapshot": "payments-snapshot-18",
  "engineVersion": "4.2.1",
  "errorCode": "TYPE_MISMATCH"
}
~~~

Never log raw query parameters or payloads containing sensitive data. Log types, field paths, hashes, or protected references instead.

### 12.2. Metrics

Metrics highlight patterns:

- Error rate by engine version.
- Latency by query fingerprint.
- Retry counts.
- Cache hits/misses.
- Rows scanned and returned.
- Watermark lag.
- Reconciliation drift.
- Plan change rate.
- Timeouts or spills.

Avoid using high-cardinality values like user IDs, raw SQL, or execution IDs as metric labels. Keep those in sampled, retention-managed logs or trace attributes.

### 12.3. Distributed Tracing

A trace can reveal:

~~~text
API request
    |
    v
Parse specification
    |
    v
Resolve schema
    |
    v
Build execution plan
    |
    v
Read database snapshot
    |
    v
Execute operators
    |
    v
Write result
~~~

Each span should carry minimal sufficient context: component, operation, version, duration, status, and a link to the reproduction bundle.

Traces pinpoint where slowdowns or failures happened. They do not carry enough data for replay on their own; link them to snapshot, spec, and configuration artifacts.

### 12.4. Correlation IDs and Execution IDs

Correlation IDs connect logs or messages within one business workflow. Execution IDs identify one specific run.

A workflow can span multiple executions due to retries or reconciliations. Never share one ID across all runs when you need to separate each run's inputs and outputs.

## 13. Layered Debugging

When an execution returns an incorrect result, structured investigation isolates the layer:

1. **Input identity**: are spec revision, parameters, and schema right?
2. **Data identity**: are the snapshot, offset, or fixture right?
3. **Environment**: which build, engine, dependencies, timezone, and config ran?
4. **Semantic analysis**: how did the parser/type checker/validator interpret expressions?
5. **Execution plan**: which plan did the optimizer pick, and did it change from good runs?
6. **Runtime state**: are operator state, caches, watermarks, or checkpoints right?
7. **External dependencies**: what did external APIs or services return?
8. **Side effects**: did transactions, retries, or sinks execute redundantly?

### 13.1. Comparing Good Runs vs. Failing Runs

Build a diff table across two reproduction bundles:

| Component | Good Run | Failing Run |
|---|---|---|
| Spec hash | A | A |
| Schema version | 5 | 5 |
| Data snapshot | S18 | S19 |
| Engine version | 4.2.0 | 4.2.1 |
| Time zone | UTC | UTC |
| Feature flag | false | true |
| Plan hash | P10 | P12 |

In this example, multiple factors changed simultaneously. You cannot conclude the engine version caused the bug until data snapshot and feature flag effects are isolated.

Use reproduction bundles to run single-variable or controlled experiments.

### 13.2. Bisection and Controlled Experiments

With versioned artifacts, replay the same fixture across revisions to locate the first commit introducing the failure.

Hold fixed:

- Data fixture.
- Clock.
- Configuration.
- Runtime where possible.
- External responses.

Vary one factor deliberately at a time. This prevents mistaking correlation for causation.

## 14. Reproducing Bugs Across Engine Types

### 14.1. SQL and Query Engines

Capture:

- Query source and parameters.
- Schema/migration versions.
- Database version and driver.
- Transaction isolation/snapshot.
- Key statistics and index metadata.
- Execution plan.
- Timezone, collation, and session settings.

If a bug occurs only on production data, build a de-identified fixture or controlled snapshot preserving the cardinality, nulls, and duplicates involved.

### 14.2. Java Stream Pipelines

Capture:

- Application build and JDK.
- Source collection or dataset fixture.
- Parallel vs. sequential mode.
- Comparator and collector implementations.
- Locale/clock if mappers depend on them.
- Random seed if sampling is used.
- Input order when semantics rely on encounter order.

A Stream pipeline with side-effecting lambdas is sensitive to parallel execution and call order. When reproducing, record execution mode and avoid relying on order guarantees the API does not provide.

### 14.3. DSLs and Rule Engines

Capture:

- Source files and content hashes.
- Language/grammar version.
- Parsed or normalized AST.
- Function registry/plugin versions.
- Symbol table/schema.
- Type-checker diagnostics.
- Interpreter/compiler version.
- Runtime context and allowed capabilities.

If parser and evaluator versions diverge, the same source may be interpreted differently. Bundles must pin them as a compatible set.

### 14.4. Constraint Solvers

Capture:

- Variable declarations and domains.
- Constraint set and version.
- Objective function.
- Solver/version.
- Search strategy or configuration.
- Random seed if the solver uses heuristics.
- Time limits and termination reasons.
- Solution or proof artifacts if supported by the solver.

Stopping on a timeout does not mean UNSAT. Reproductions must distinguish SAT, UNSAT, UNKNOWN, timeout, and resource exhaustion.

### 14.5. Desired-State Reconcilers

Capture:

- Desired spec revision.
- Actual state snapshot/resource version.
- Controller build.
- API/schema versions.
- Policy and admission configurations.
- Dependency readiness.
- Reconciliation diff/action plan.
- Retry counts and triggering events.

If live controllers continue mutating actual state, replaying an old run against a live cluster is not an exact replay. Use fixtures or sandboxes to recreate the state.

## 15. Replaying Safely When Side Effects Exist

Never replay a production execution directly if it could:

- Charge money or post transactions.
- Send emails or SMS.
- Publish messages to live topics.
- Modify infrastructure.
- Call billable APIs.
- Delete or overwrite data.

Replays require a safe execution mode.

### 15.1. Dry-Run

Dry-runs compute plans or predicted mutations without applying side effects.

For desired-state controllers, dry-run shows which resources would be created, updated, or deleted. For queries, use EXPLAIN or plan-only modes. For workflows, run up to the effect boundary and swap effect handlers for recorders.

Define dry-run boundaries explicitly: does it read live data, call external APIs, or write audit events?

### 15.2. Sandboxes and Fake Sinks

Redirect outputs to:

- Isolated databases.
- Test broker topics.
- Mock HTTP servers.
- Fake email sinks.
- Separate resource namespaces.
- Effect recorders capturing actions instead of executing them.

This lets you verify payloads and effect ordering without impacting live systems.

### 15.3. Idempotency and Deduplication

If side effects must be replayed, honor sink contracts using idempotency keys or deduplication boundaries.

Generating a new execution ID for a replay should not make a side effect appear as a new business transaction when simulating the original command. Preserve domain command IDs or isolate replay namespaces.

### 15.4. Replay Is Not Rollback

Rolling back a database transaction cannot unsend emails or undo external API calls. Multi-effect workflows require compensations or saga semantics. Reproduction should favor sandboxes and recorded responses.

## 16. Security and Access Control for Reproduction Bundles

Reproduction bundles can hold queries, data snapshots, configs, logs, traces, and internal metadata. Treat them as potentially sensitive artifacts.

Principles:

- Collect only necessary fields.
- Redact tokens, passwords, private keys, and secrets.
- De-identify PII when creating fixtures.
- Use access-controlled references instead of embedding raw data.
- Set retention and expiration policies.
- Audit who creates, reads, and downloads bundles.
- Encrypt in storage and transit per policy.
- Never feed secrets into hash inputs or logs.
- Restrict replay capabilities in production.
- Separate read access to artifacts from permission to trigger side effects.

### 16.1. Hashing Is Not Data Masking

Hashing low-entropy domains like statuses or region codes is vulnerable to dictionary attacks. Never rely on unkeyed hashes as a substitute for sensitive data protection.

To verify content without revealing values, use keyed HMACs, access-controlled artifacts, or tokenization per policy.

### 16.2. De-Identified Fixtures

De-identification must preserve failure-inducing traits:

- Cardinality.
- Duplicates.
- Null distributions.
- Key relationships.
- String lengths.
- Relative timestamps.
- Skew or outliers.
- Key distributions.

A fixture that strips user names while leaving emails, phone numbers, or tokens still leaks sensitive data. Review fixtures under organizational data policies.

## 17. Testing Reproduction Bundles

Bundles themselves are testable artifacts.

Verify:

- Manifest schema validity.
- All artifact references resolve.
- Hashes match defined bytes or canonical forms.
- Dependency versions resolve cleanly.
- No secrets appear in manifests or logs.
- Fixtures load cleanly inside sandboxes.
- Clocks and seeds apply accurately.
- Plan/trace references are retrievable.
- Replays declare exact, semantic, or approximate mode explicitly.
- Expired bundles are rejected per policy.

### 17.1. Manifest Round-Trips

~~~text
manifest
   |
   v
serialize
   |
   v
stored artifact
   |
   v
deserialize
   |
   v
validate references and hashes
~~~

When serializing manifests as JSON/YAML, validate required fields, schema versions, and unknown-field policies. Never let parsers silently drop critical fields without compatibility rules.

### 17.2. Reproduction Smoke Tests

In CI or dedicated debug environments, run sample bundles periodically to verify:

- Artifact stores remain reachable.
- Runtime images still exist.
- Fixtures load successfully.
- Engines can parse specs.
- Outputs semantically match baselines.
- Side effects route to fake sinks.

This catches rotting bundles early before deleted artifacts or missing dependencies render old incidents unreproducible.

## 18. Common Misconceptions

**"Saving the stack trace is enough."** False. Stack traces omit specs, data snapshots, configs, and runtime versions.

**"Saving the query text reproduces the query."** Insufficient. You also need parameters, schemas, snapshots, session settings, and engine context.

**"Same source hash means same result."** False. Data, dependencies, clocks, configurations, and execution plans can differ.

**"Saving start timestamp suffices for time."** Insufficient if the code reads clocks repeatedly or uses timers. Capture clock modes or replayable time schedules.

**"Same random seed always yields identical output."** Not guaranteed if generator versions, call order, or parallel scheduling differ.

**"Same offset range guarantees identical stream results."** Insufficient if watermarks, state, schemas, external lookups, or sink semantics differ.

**"Different execution plans mean optimizer bugs."** False. Plans can differ while staying semantically equivalent.

**"Hashes alone store artifacts."** False. Hashes verify integrity; you still need artifact references to retrieve content.

**"We can replay in production to inspect side effects."** Dangerous. Replays require dry-run, sandboxes, fake sinks, or idempotency boundaries.

**"De-identifying means deleting names."** Insufficient. Remaining columns and relationships can still re-identify individuals.

**"Exact replay is always achievable."** Not always. External dependencies, clocks, distributed scheduling, and purged data can limit you to semantic or approximate replay.

## 19. Workflow for Creating a Reproduction Bundle

When an execution produces an incorrect result or hard-to-reproduce error, follow these steps:

1. **Identify the execution**: assign execution ID, correlation ID, and incident reference.
2. **Freeze the specification**: record source artifacts, revisions, hashes, and language versions.
3. **Record schemas**: save schema IDs/versions, migrations, and contract dependencies.
4. **Identify data**: capture snapshots, fixtures, object versions, or source offsets/checkpoints.
5. **Record effective configuration**: capture defaults, overrides, feature flags, and provenance per setting.
6. **Record runtime**: capture app build, engine, JDK/OS, drivers, and dependency versions.
7. **Record time**: capture start/end instants, clock mode, ZoneId, locale, watermarks, and timer states.
8. **Record randomness**: capture seeds and generator strategies if applicable.
9. **Record execution plans**: capture ASTs, logical/physical plans, plan hashes, or reconciliation diffs.
10. **Link observability**: attach trace IDs, log artifacts, and metric windows.
11. **Protect data**: redact secrets, minimize PII, and enforce access controls.
12. **Declare replay level**: exact, semantic, or approximate.
13. **Run in a sandbox**: swap external effects for fakes or dry-run.
14. **Compare outcomes**: verify correctness, side-effect logs, latency, and resource metrics.
15. **Store regression artifacts**: preserve immutable bundles alongside regression tests.

## Conclusion

Reproducing a declarative system bug demands far more than source code and stack traces. Outcomes depend on specification versions, schemas, read data, effective configuration, runtimes, clocks, randomness, execution plans, and external dependencies. Without identifying these inputs, two runs can appear identical while consuming different contexts.

Build immutable reproduction bundles with artifact references and hashes, data snapshots or source offsets, effective configurations, runtime versions, clocks/timezones, seeds, and trace contexts. Separate exact replay from semantic and approximate replay, and document limitations when environments cannot be restored completely.

Observability detects and traces executions, while reproduction bundles preserve the context needed to reconstruct them. When replays involve side effects, rely on dry-runs, sandboxes, fake sinks, and idempotency boundaries. Structured evidence capture makes bugs reproducible, comparable, and fixable with proof rather than guesswork.
