# Versioning Strategy

A system using a Domain-Specific Language (DSL) typically has multiple components evolving simultaneously: language syntax and semantics, API contracts, data schemas, business definitions, compiler/runtime, plugins, packages, and persisted data. When a component changes, producers and consumers may be running different versions. Without a versioning strategy, a seemingly minor change can cause the parser to reject old source, break API clients reading new responses, alter the semantics of running workflows, or render historical data unreadable.

A **versioning strategy** is a set of rules defining how versions of a component are identified, released, made compatible, selected, retained, upgraded, and retired. A sound strategy helps the system know exactly which version is in use, which changes are compatible, when migration is required, which consumers are affected, and how to roll back or continue processing old data.

For example, an application integrating a workflow DSL may have independent versions:

| Component | Example version | Meaning |
|---|---|---|
| DSL language | 2.1 | Supported syntax and semantics. |
| Workflow definition | FulfillOrder@7 | A specific business definition. |
| Engine runtime | 5.4.2 | Implementation executing the DSL. |
| API contract | /v2 | Communication contract with clients. |
| Data schema | Order@3 | Order data structure. |
| Plugin API | 4 | Extension contract that plugins must be compatible with. |
| Package | commerce-rules 1.8.0 | Released bundle of modules and dependencies. |

These versions are related but do not necessarily increment together. Engine 5.4 may support DSL language 1.x and 2.x; workflow definition 7 may use Order schema 3; API v2 may still return a schema component shared across multiple endpoints.

## 1. Why Is a Versioning Strategy Needed?

### Independent Evolution

Producers and consumers are not always deployed at the same time. An API server may already be on a new version while older client SDKs are still in use. A schema registry may store multiple versions so services can upgrade on their own schedules.

### Preserving Historical Data

Events, workflow instances, documents, or compiled artifacts created by an old version may need to be read back years later. If only the definition name is stored without the version, the runtime may interpret old data using new semantics.

### Controlling Breaking Changes

Changing field types, removing keywords, altering precedence, or changing rule conflict policies can break consumers. Versioning helps determine which changes require a new major version, a migration, or a compatibility layer.

### Reproducibility

When a business decision is produced, the organization may need to know which engine, language, definition, plugin, and schema versions generated the result. Version metadata enables reproduction or auditing.

### Rollback and Incident Response

If a new version causes failures, you need to know whether you can revert to the previous version, whether already written data is compatible, and which version in-flight instances will continue running with.

### Planned Deprecation

Versioning allows early announcements, usage measurement, consumer migration guidance, and scheduled retirement instead of abruptly deleting a contract.

## 2. Types of Versions in a DSL Ecosystem

You should not collapse everything into a single version number.

### Language Version

The language version defines the syntax, grammar, type rules, and runtime semantics of the DSL. For example, version 2 adds pattern matching or changes operator precedence.

### Definition Version

The definition version identifies a specific rule set, workflow, schema declaration, or query. Two definitions may use the same language version while having different business logic.

### Engine Version

The engine version identifies the implementation: parser, interpreter, compiler, scheduler, persistence adapter, and API runtime. A new engine may support multiple language versions.

### API Version

The API version identifies the communication contract over HTTP/RPC. It can change independently of internal schemas or the engine.

### Schema Version

The schema version describes data structure and semantics. It can be used by APIs, events, databases, files, or messages.

### Plugin/Extension API Version

This version defines the interfaces and lifecycle hooks that plugins must adhere to. The engine may keep the plugin API stable across multiple engine releases.

### Package/Module Version

The package version identifies an artifact containing DSL modules, function libraries, custom types, or definitions. Dependency resolution needs to know the exact package version.

### Runtime State Version

Persisted execution state may have its own serialization format version. A new engine needs to know how to read, migrate, or reject old state.

### Configuration Version

Configuration structures also evolve. A version can determine the fields, defaults, and interpretation of a configuration document.

## 3. Version Identity and Naming

A version is only useful when its identity is stable and unambiguous.

### Namespace and Name

Schemas or definitions should have a namespace/domain to avoid naming collisions. For example:

~~~text
com.example.orders.FulfillOrder
com.example.billing.InvoiceApproval
com.example.identity.Customer
~~~

### Version Attached to Identity

Identity can be represented as:

~~~text
com.example.orders.FulfillOrder@7
com.example.schemas.Order@3
com.example.dsl.language@2.1
~~~

### Immutable Identity

A published version should be treated as immutable. If the content changes, create a new version. If the same version is modified in place, consumers cannot tell whether the running artifact is the tested artifact.

### Content Hash

In addition to a version number, you can store a hash of the artifact or canonical content. Hashes help detect cases where the same version label has different content and support reproducible builds.

### Version Labels and Artifact Identity

Labels such as `latest`, `stable`, or `current` are aliases that change over time. Do not use aliases as historical identifiers. When an instance starts, resolve the alias to a specific immutable version and persist it.

### Version Metadata

A version record may include:
- Stable ID and version string.
- Artifact/content hash.
- Release timestamp.
- Owner and release channel.
- Language/runtime compatibility.
- Dependency versions.
- Changelog and migration notes.
- Lifecycle status.
- Signature/provenance.

## 4. Semantic Versioning

Semantic Versioning (SemVer) typically represents versions in the form MAJOR.MINOR.PATCH:

~~~text
MAJOR.MINOR.PATCH
2.4.1
~~~

Common conventions:
- **MAJOR:** changes incompatible with the previous contract.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** compatible bug fixes without intentionally changing the contract.

### Example

Version 2.3.1 can be bumped to 2.3.2 to fix a parser bug while preserving the grammar contract; to 2.4.0 to add an optional keyword or API; and to 3.0.0 to remove legacy syntax or make incompatible semantic changes.

### Pre-release

Suffixes such as `alpha`, `beta`, or `rc` can be used:

~~~text
3.0.0-alpha.1
3.0.0-beta.2
3.0.0-rc.1
~~~

Pre-release tags indicate the artifact is not yet a stable release. The dependency resolver must explicitly handle whether a version range accepts prereleases.

### Build Metadata

Build metadata can be used to record a build identifier:

~~~text
2.4.1+build.583
~~~

According to SemVer, build metadata does not determine version precedence. Do not use this metadata to represent semantic changes.

### SemVer Does Not Automatically Prove Compatibility

Version 2.4.0 is not automatically compatible just because the MINOR number increased. Teams must maintain a compatibility policy and test suite. A seemingly additive change can still break strict consumers or exhaustive enum switches.

### Version 0.x

During initial development, some projects use `0.x` to signal an unstable API. The policy must be clearly documented because tooling may interpret `0.x` versions differently.

## 5. Component-Specific Versioning

Each layer should have its own rules based on its contract.

| Component | Version unit | Changes to consider |
|---|---|---|
| Language grammar | Language major/minor | Keywords, productions, precedence. |
| Language semantics | Language version | Evaluation order, null, overflow, truthiness. |
| Definition | Immutable revision | Specific rule/workflow content. |
| API | API major or operation revision | Paths, requests, responses, errors. |
| Schema | Schema revision | Fields, types, constraints, defaults. |
| Engine | Runtime release | Bug fixes, performance, persistence. |
| Plugin API | Interface major/minor | Lifecycle hooks and extension contracts. |
| Persisted state | Serialization version | Field/state representation. |
| Config | Config schema version | Fields, defaults, meaning. |

### Language Syntax and Semantics

Adding a keyword can be a MINOR change if the new keyword does not turn a previously valid identifier into a reserved word. If it claims an old identifier name, the change can be breaking. Changing precedence can alter the meaning of existing source even when the grammar still parses successfully.

### Definition Revision

A workflow definition whose business logic changes should have its own revision. You can use monotonically increasing revisions or content-addressed IDs. SemVer does not necessarily apply to every definition.

### Engine Release

An engine version can increment PATCH for runtime bug fixes. However, if a bug fix changes behavior that users rely on, release notes must state this clearly and include compatibility considerations.

## 6. Backward, Forward, and Full Compatibility

Compatibility describes the ability of different versions to work together.

### Backward Compatibility

A newer consumer or runtime can read/accept data produced by an older version.

For example, a new engine still parses workflow definition v1 and reads persisted state v2.

### Forward Compatibility

An older consumer can read data produced by a newer producer, typically by ignoring unknown fields or preserving unknown enum values.

### Full Compatibility

Both new-reading-old and old-reading-new work according to policy.

### Source Compatibility

Old DSL source still parses and type-checks under the new compiler.

### Binary/Wire Compatibility

Old and new serialized payloads can still be exchanged according to the protocol contract.

### Behavioral Compatibility

The same input and definition produce the same outcome/observable behavior. This is harder than structural compatibility because a new implementation may keep the schema while changing evaluation semantics.

### Persistence Compatibility

A new engine can load state or events written by an older engine.

### Plugin Compatibility

A plugin built against one API version can load and operate in a different runtime version.

### Compatibility Matrix

With multiple versions, a clear matrix should be established:

| Producer | Consumer | Expectation |
|---|---|---|
| API v1 | Client v1 | Supported during migration period. |
| API v2 | Client v1 | Supported only if a compatibility adapter exists. |
| Schema v3 | Consumer v2 | Check forward compatibility policy. |
| Engine v5 | State v4 | Requires compatible reader/migration. |
| Engine v6 | Plugin API v4 | Load only if the API range allows it. |

## 7. Evaluating Breaking Changes

A single change can break multiple contract layers simultaneously.

Common examples:

- Removing a field or keyword that is in use.
- Changing a field's type, nullability, or unit.
- Adding a required field without a compatible default.
- Changing enum codes or discriminators.
- Narrowing a numeric range.
- Changing operator precedence or associativity.
- Changing evaluation order or short-circuit behavior.
- Changing a default value.
- Changing rule priority or conflict resolution.
- Changing lifecycle states or terminal semantics.
- Changing persisted state format without a reader or migration.
- Removing a plugin hook or changing a method signature.
- Changing API status/error shapes that clients depend on.

### Syntactic Breaking Change

Old source fails to parse or parses into a different structure.

### Semantic Breaking Change

Source still parses but produces different results. This category is dangerous because compilation may succeed while business behavior silently changes.

### Operational Breaking Change

Runtime behaviors such as timeouts, retries, queues, or transaction boundaries change, causing the system to operate differently.

### Security Breaking Change

Authorization, field visibility, or secret handling changes. This may be a necessary change, but it must be announced and checked against consumers.

### Consumer Inventory

Before releasing a breaking change, you need to know who uses the field, keyword, endpoint, or plugin API. Without usage data, impact assessment is just guesswork.

## 8. Versioning for the DSL Language

The language version should determine both grammar and semantics.

For example, a source file may declare:

~~~text
languageVersion "2.1";

workflow FulfillOrder {
    ...
}
~~~

Or the version is specified in the manifest/project configuration.

### Explicit Language Version

Pinning the language version in source or project metadata tells the parser which grammar and semantics to apply. This improves reproducibility.

### Default Language Version

If source does not declare a version, the compiler may use a default version. Changing the default across compiler releases can cause the same source to parse differently; a clear migration policy is required.

### Feature Flags

Some languages use feature flags to enable new syntax before bumping the major version. Feature flags must be pinned in the compilation context and recorded alongside the artifact.

### Deprecation

Old keywords/functions may continue working while emitting warnings. Warnings should clearly indicate the replacement, planned removal version, and how to migrate.

### Language Compatibility Mode

A new compiler may support a compatibility mode for old source. Compatibility mode must be tested as a formal language profile rather than an unmanaged collection of workarounds.

### Separating Syntax and Semantics Versions

Grammar version may remain unchanged while built-in function semantics change due to runtime updates. If that affects results, semantics must be versioned or runtime/library versions pinned.

## 9. API Versioning

API versioning allows servers and clients to evolve independently.

### URI Path Versioning

For example:

~~~text
GET /api/v1/orders/123
GET /api/v2/orders/123
~~~

The advantage is visibility and clear routing. The drawback is that the version appears in the resource path and can create multiple parallel endpoints.

### Header Versioning

The client sends the version in a header:

~~~http
Accept: application/vnd.example.orders-v2+json
~~~

The advantage is keeping URIs stable. The drawback is lower visibility in browsers, and caches/proxies must handle the `Vary` header properly.

### Query Parameter

For example:

~~~text
GET /orders/123?api-version=2026-01
~~~

This approach is easy to test, though care is needed with cache keys and canonical URLs.

### Content Negotiation

The server selects the representation based on the `Accept` header or media type. Multiple schema representations can be supported on the same resource.

### Per-Endpoint vs. Whole-API Versioning

Some APIs version the entire contract by major version; others version independently per operation or resource. Per-operation versioning is more flexible but increases documentation and client complexity.

### Response Version Metadata

Responses can include the API version or schema version used. This helps clients and logs identify the actual contract applied.

### Error Contracts

Error responses also need versioning. Clients should rely on stable error codes rather than parsing message text.

## 10. Data Schema Versioning

Schemas can evolve independently from APIs or engines.

### Immutable Schema Revisions

Once a schema revision is published, its content should be immutable. New schemas reference old versions or create dependency snapshots.

### Additive Changes

Adding an optional field is usually easier to keep compatible if consumers ignore unknown fields and old producers do not need to send that field.

### Field Renames

A direct rename can look like removing an old field and adding a new field to consumers. Aliases or migration mappings can be used.

### Field Splits/Merges

Splitting `fullName` into `givenName`/`familyName` or merging address fields requires data transformation. Lossless conversion is not always possible.

### Type Changes

Changing `Integer` to `Decimal` or `String` to an enum may require adapters and migrations. You must verify whether old data can be represented in the new type.

### Null/Default Evolution

Changing a field from optional to required or nullable to non-nullable can break consumers. Defaults can also alter the semantics of historical data.

### Schema Registry

A registry stores schema IDs, versions, compatibility modes, references, owners, and lifecycles. Producers may be required to register schemas and pass compatibility checks before publishing.

## 11. Event and Message Versioning

Events are often stored long-term and consumed by many services. Versioning must preserve historical readability.

### Event Envelope

An envelope may contain:

~~~json
{
  "eventId": "evt-2048",
  "eventType": "OrderPlaced",
  "schemaVersion": "3",
  "occurredAt": "2026-11-15T04:00:00Z",
  "producer": "orders-service",
  "payload": {
    "orderId": "ORD-1001"
  }
}
~~~

### Immutable Events

Never modify already published events. When meaning changes, emit a new event version or a new event type; historical records keep the contract in effect when emitted.

### Upcasting

Consumers can transform old events into a new internal model when reading. Upcasters must be deterministic and versioned.

### Downcasting

If data must be sent to old consumers, an adapter can translate the new representation to the old one. Unrepresentable fields and data-loss policies must be defined.

### Event Type Versioning

You can use a single event type with a schema version, or create distinct versioned event names. The choice must be consistent and supported by registry and consumer routing.

### Replay

When replaying event history, event schemas and projection semantics must be pinned. If new projection code changes the outcome, that constitutes rebuilding a new projection rather than altering event history.

### Unknown Fields/Enums

Consumers need a clear policy: ignore, preserve, or reject. For event forwarding, preserving unknown fields can prevent data loss.

## 12. Workflow and Rule Definition Versioning

Business definitions have their own lifecycle and typically require immutable revisions.

### Revision Numbers

A workflow may be stored as:

~~~text
FulfillOrder@5
FulfillOrder@6
FulfillOrder@7
~~~

Revision 7 can become the new version for instances started after publication. Old instances continue on their pinned revision.

### Active Revision

The registry can mark an active revision for new executions. Aliases such as `active`/`latest` must resolve to a concrete revision at startup.

### Pinning per Instance

A process instance stores:
- Definition ID/revision.
- Language version.
- Engine/runtime version.
- Package/plugin versions.
- Input schema version.
- Config/feature profile if it affects semantics.

### Rule Packages

Rule sets can be published as versioned packages. Decision requests should record the package revision that produced the decision if auditing/replay matters.

### Version Dependencies

A workflow may invoke subprocesses or import rule packages. Dependencies must be pinned or resolved according to clear policies. Using `latest` dynamically can make executions non-reproducible.

### In-Flight Executions

When a new definition is published, running instances may continue on the old version, be migrated, or be drained. The policy must be defined per workflow type.

## 13. Engine and Runtime Versioning

The engine version is the version of the implementation, not the version of the definition.

### Runtime Releases

An engine release may contain parser fixes, performance optimizations, a new evaluator, scheduler changes, or persistence adapter updates.

### Supported Language Versions

Each engine release should publish its supported language versions and corresponding feature profiles.

### Runtime Compatibility

A compiled artifact may depend on a compiler version or IR version. The runtime needs to validate artifact compatibility before loading.

### Persisted State Readers

A new engine needs to read old state or run migrations. If unsupported, it must fail early with clear diagnostics rather than partially loading and crashing on resume.

### Plugin API Compatibility

Plugins must declare compatible versions/ranges. Engine startup can verify plugin descriptors before initialization.

### Rolling Deployments

During a rollout, two engine versions may run concurrently. Queue messages, state, and schemas must be compatible during the overlap window.

### Runtime Bug Fixes

Bug fixes can change the behavior of programs that previously relied on an old bug. Release notes must distinguish intended corrections from compatibility impacts.

## 14. Dependency Versioning and Package Management

DSL modules often import function libraries, custom types, plugins, or schema packages.

### Exact Pinning

Pinning exact versions makes builds and executions reproducible:

~~~text
dependency "commerce-types" version "3.2.1";
dependency "tax-functions" version "1.7.0";
~~~

### Version Ranges

Ranges like `3.x` provide flexibility, but resolution outcomes change over time if new dependencies are published. Builds need a lockfile or resolved dependency manifest.

### Lockfiles

A lockfile records the exact resolved artifact, version, and hash. It ensures developer environments, CI, and production use the same dependency graph.

### Transitive Dependencies

Package A depends on B; package B depends on C. The resolver must detect conflicts if A requires C v1 while B requires C v2 and the runtime does not support both.

### Dependency Graph

The graph must be resolved deterministically. A clear policy is needed for nearest version, highest compatible version, or conflict failure.

### Reproducible Builds

Build artifacts should record compiler, plugin, library, grammar, and dependency hashes. If a package registry alters content under the same version, hash verification will detect it.

### Supply Chain

Resolve artifacts only from trusted registries, verify signatures/provenance where required, and maintain a process to revoke vulnerable dependencies.

## 15. Version Ranges and Compatibility Policies

Version ranges describe sets of accepted versions, though syntax and semantics vary across package managers.

Illustrative examples:

~~~text
>= 2.3.0 and < 3.0.0
^2.3.0
~2.3.0
~~~

### Caret Ranges

In many ecosystems, a caret permits compatible updates according to SemVer. You must understand the exact behavior for `0.x` versions and prereleases in the package manager in use.

### Tilde Ranges

Usually restricts updates within a minor line, though exact behavior depends on the tool.

### Exact Versions

Exact pins suit production runtimes or reproducible builds, in exchange for requiring an active update workflow.

### Compatibility Declarations

A package may declare:
- Supported engine range.
- Supported language range.
- Plugin API range.
- Schema dependency range.
- Runtime state format range.

### Resolver Behavior

When no version satisfies a range, the resolver should fail explicitly and pinpoint the dependency conflict. Do not silently select the nearest version if doing so could alter semantics.

### Locking the Resolved Graph

After resolution, save a lockfile or deployment manifest so other environments do not re-resolve against newer registry state.

## 16. Migration Strategy

Migration transitions source, schemas, persisted state, or dependencies from an old version to a new version.

### Source Migration

May change keywords, syntax, import paths, or expression structures. Migration tools should produce reviewable new source and preserve mappings from old locations to new locations.

### Data Migration

Converts old records/schemas to new structures. Must handle nulls, defaults, invalid historical data, and potential data loss.

### Runtime State Migration

Transitions in-flight process instances to a new state format or definition. Requires mapping current steps, variables, pending timers, tasks, and compensation state.

### Dependency Migration

Updates package/plugin versions, refreshes lockfiles, and checks transitive compatibility.

### Expand and Contract

A common database/API strategy:
1. Add the new structure while keeping the old structure.
2. Deploy producers capable of dual-writing both representations or consumers capable of dual-reading.
3. Switch consumers to the new structure.
4. Backfill historical data.
5. Stop writing the old structure.
6. Remove the old structure in a later release.

### Migration Idempotency

Running a migration twice must not corrupt data or create duplicates. Use migration IDs, checkpoints, and transactional batches.

### Migration Validation

After migration, verify record counts, invariants, checksums, or sample semantic comparisons. Provide error reporting for failed records and a retry mechanism.

### Rollback

Rolling back code does not necessarily roll back data. For one-way migrations, a forward fix or compatibility reader may be needed instead of a reverse migration.

## 17. Versioning and Deployment Strategy

The deployment method determines how long multiple versions can coexist.

### Big-Bang Upgrade

All producers and consumers are upgraded simultaneously. Easy to conceptualize, but often difficult in large systems and carries downtime risk.

### Rolling Upgrade

Replaces instances gradually. During the transition, old and new versions run concurrently; contracts must support overlap.

### Blue-Green Deployment

Provisions a new environment, verifies readiness, switches traffic, and drains the old environment. Requires managing message ownership and active executions.

### Canary Release

Routes a small percentage of traffic or a subset of tenants to the new version. Compares error rates, latency, and business outcomes before expanding.

### Shadow Execution

Runs the new version on a copy of inputs to compare outputs without emitting real side effects. Useful for rule engines and decision DSLs.

### Feature Flags

Enables new features per tenant or cohort. Flags must be versioned/pinned if they affect the semantics of long-running executions.

### Rollback Window

Maintain artifact, schema, and runtime state compatibility long enough to roll back. Do not delete old versions immediately after a new deployment succeeds.

## 18. Deprecation and End-of-Life

Deprecation announces that a feature/version will lose support in the future.

### Deprecation Lifecycle

Statuses may include:
- Active.
- Deprecated.
- Sunset scheduled.
- Read-only/maintenance.
- Retired.

### Deprecation Metadata

A field/function/keyword may record:
- Version in which it was deprecated.
- Replacement.
- Planned removal version/date.
- Migration guide.
- Owner/contact.

### Warnings

The compiler or validator can warn when source uses deprecated syntax. Warnings should have stable codes so CI can configure policies.

### Usage Telemetry

Counting consumers or definitions still using an old feature helps decide sunset timing. Telemetry must respect privacy and access policies.

### Sunset Notice

Notices should specify the end-of-support date, impact, replacement, and how to check usage.

### Retention

A version retired from starting new executions may still need to be retained for reading historical data or auditing.

### Long-Lived Consumers

Do not assume every consumer upgrades immediately. Adapters, compatibility endpoints, or extended maintenance support may be needed for teams with slow deployment schedules.

## 19. Reproducibility, Audit, and Provenance

Versioning is valuable when you can accurately reconstruct the environment that produced a result.

An execution record may store:

~~~json
{
  "executionId": "exec-2048",
  "definition": {
    "id": "FulfillOrder",
    "revision": "7",
    "contentHash": "sha256:..."
  },
  "languageVersion": "2.1",
  "engineVersion": "5.4.2",
  "schemaVersions": {
    "Order": "3",
    "Customer": "2"
  },
  "dependencies": {
    "commerce-types": "3.2.1",
    "tax-functions": "1.7.0"
  }
}
~~~

### Artifact Immutability

Store the artifact or its content hash. A version label alone is insufficient if the registry allows overwrites.

### Environment Fingerprint

Record configuration fingerprints, plugin versions, feature flags, and relevant runtime options. Never include secrets in fingerprint records.

### Replay

Replay requires the same definition, language semantics, dependencies, inputs, and a deterministic environment. If external side effects exist, replay should use simulation/mock services or read-only mode.

### Auditability

Decision logs can record engine/definition/schema versions to explain why a result was produced at that point in time.

### Provenance

Record the source repository, commit, build pipeline, signer, and publishing actor. This establishes where an artifact originated.

## 20. Versioning for Databases and Persisted Execution State

Database schemas and workflow states have specific requirements.

### Database Migration Version

Migration tools typically record applied migration IDs. Migrations must have an explicit ordering and undergo review.

### State Serialization Version

A workflow instance may store JSON/bytes for variables, step positions, and timers. The envelope needs a state format version so the engine knows how to decode it.

### Reader/Writer Compatibility

New readers can be deployed first, followed by new writers. During a rolling upgrade, old readers might encounter new state if writers roll out first; deployment order must be designed intentionally.

### Lazy Migration

Records can be migrated when read or resumed. This avoids large batch migrations but complicates the runtime path and requires tracking how many old records remain.

### Eager Migration

Migrate all data before switching the runtime. Easier to operate once complete, but can take significant time and require downtime or a dual-write strategy.

### Mixed-Version State

If multiple engine versions process a partition concurrently, ensure no writer produces state that other readers cannot understand.

### Checkpoint Migration

If an execution uses checkpoints, migrations must update checkpoints and event sequences consistently so recovery does not replay incorrectly.

## 21. Compatibility Testing

Compatibility should never be inferred solely from version numbers.

### Schema Compatibility Checks

Compare new schemas against published schemas under backward/forward/full compatibility policies.

### Source Compatibility Tests

Parse and type-check an old DSL corpus using the new compiler. Save AST/semantic snapshots to detect unexpected changes.

### Behavioral Regression

Run representative definitions and inputs through old and new runtimes, comparing outcomes/event traces according to policy.

### Plugin Compatibility

Load old plugins in the new runtime and run lifecycle/extension tests.

### Persisted State Compatibility

Create state with the old engine and read/resume it with the new engine. Verify that state and side effects are neither lost nor duplicated.

### Consumer-Driven Contract Tests

Consumers describe their assumptions about the API/schema; producers run tests to confirm the contract still holds.

### Compatibility Matrix Automation

CI can test supported producer/consumer version pairs. The matrix should be bounded to combinations that can genuinely be deployed together.

### Negative Compatibility Tests

Verify that the engine explicitly rejects unsupported versions, incompatible plugins, or unmigratable state; it must never partially parse and run incorrectly.

## 22. Version Resolution in a DSL Project

A DSL project may need to lock language, module, and runtime versions.

Illustrative manifest example:

~~~yaml
project:
  name: order-platform
  languageVersion: "2.1"
  engineRange: ">=5.4.0 <6.0.0"

dependencies:
  commerce-types: "3.2.1"
  tax-functions: "1.7.0"

definitions:
  FulfillOrder:
    revision: "7"
    schema:
      Order: "3"
~~~

### Resolution Phase

The resolver reads the manifest, locates artifacts, checks ranges, solves the dependency graph, and generates a lockfile.

### Lockfiles

The lockfile records exact versions, hashes, and source registries. Developers and CI use the same lockfile to prevent resolution drift.

### Language/Runtime Compatibility

The manifest can pin the language version and engine range. The engine must verify that the combination is supported before starting.

### Environment Overrides

Do not let production automatically pull `latest` packages if the project requires reproducibility. Overrides must go through explicit release/deployment changes.

### Multiple Environments

Dev/staging/prod may run the same definition revision with different configs. If config affects semantics, record the config version/fingerprint in execution metadata.

## 23. Versioning and Semantic Changes in DSLs

Not every grammar change is a semantic change, and vice versa.

### Keyword Additions

Adding a new keyword can conflict with old identifiers. Contextual keywords or language versions can reduce breaking impact.

### Operator Precedence

Changing precedence alters the AST even though the source remains valid. This may require a new language version or migration warnings.

### Default Behavior

Changing default timeouts, null handling, or retry policies can alter the behavior of source that omits those options. Defaults must be treated as part of the contract.

### Built-In Functions

Changing the implementation or return type of a built-in function can break source. Library versions or language versions need pinning.

### Numeric Semantics

Overflow, rounding, division precision, and comparison semantics must remain stable or be versioned.

### Null/Truthiness Semantics

Changing how null, missing values, or truthiness are handled can affect wide swaths of rules/conditions. This is a semantic breaking change.

### Evaluation Order

Changing evaluation order can alter side effects. Do not treat this as a harmless optimization.

### Runtime Default Libraries

An engine might load a new built-in library per engine release. If results must be reproducible, dependency versions need independent pinning.

## 24. API and Schema Versioning During Migration

A change often proceeds across multiple steps.

For example, changing a response field `total` from a number to a `Money` object:

~~~json
{
  "total": {
    "amount": "125.50",
    "currency": "USD"
  }
}
~~~

This can be rolled out as:
1. Add a new `totalMoney` field to the existing response.
2. Keep the old `total` field during the transition period.
3. Update new clients to prefer `totalMoney`.
4. Monitor usage of the old `total` field.
5. Announce the sunset date.
6. Create a new major API version or drop the old field per policy.

### Dual Fields

Dual fields make migration easier but risk mismatches. Define which field is authoritative and verify whether the two fields remain equivalent.

### Adapter Layer

The server can map the new internal model to the old response for legacy clients. Adapters require tests and a sunset date.

### Consumer Migration Order

If a producer emits a new field before consumers understand it, strict consumers may fail. If consumers deploy first, they must fall back when the producer has not yet sent the new field.

### Contract Ownership

The producer is responsible for publishing the schema/API; the consumer is responsible for upgrading clients. Agree on a timeline and confirm readiness before removing the old contract.

## 25. Versioning and Security

Versioning also affects security posture.

### Vulnerable Dependencies

A package version with a vulnerability must be replaced. Version pinning does not mean keeping old versions forever; a security update process is essential.

### Revocation

A registry may mark an artifact as revoked due to compromise or severe defects. The runtime needs a policy on blocking new loads versus continuing already running instances.

### Signature Verification

Verify signatures/provenance before loading plugins or executable artifacts. Hashes only verify integrity if the expected hash comes from a trusted source.

### Security Policy Versions

Authorization policies or schema redaction policies may have their own versions. Audit records need to know which policy was applied.

### Historical Replay

Replays should not uncontrollably re-trigger secrets or side effects under current permissions. Use a replay mode with restricted capabilities.

### End-of-Life and Patch Support

An older version may stop receiving features while still needing security patches during a maintenance window. Publish a clear support policy.

## 26. SemVer and Other Version Models

SemVer is not the only option.

| Model | Characteristics | Suitable for |
|---|---|---|
| Semantic versioning | MAJOR.MINOR.PATCH indicating compatibility intent. | Libraries, runtimes, and packages. |
| Date-based version | Based on release date/month. | Scheduled API or service releases. |
| Monotonic revision | Incrementing number per definition change. | Workflow/rule revisions. |
| Content-addressed | Identity derived from content hash. | Immutable artifacts, build caches. |
| Calendar versioning | Year/month or year/month/day. | Product release trains. |
| Schema ID registry | Registry-issued ID paired with version metadata. | Event/schema serialization. |

### Date-Based Versions

For example, `2026-11` or `2026.11.15`. Define timezone/cutoff rules and do not infer compatibility merely from a newer date.

### Monotonic Revisions

Revision 8 is newer than revision 7, but that does not indicate compatibility level. Release notes and compatibility metadata are needed.

### Content-Addressed Identity

Hashes identify immutable content. However, hashes do not convey ordering, compatibility, or business meaning; they are commonly paired with version labels.

### Combining Models

A definition may have revision 7 and a content hash; the engine uses SemVer; the API uses major versions; and the schema registry issues schema IDs. This is completely normal when each identity type has a clear role.

## 27. Releasing a New Version

A release process should verify both artifact integrity and consumer impact.

1. Identify the changes and affected version types.
2. Classify additive, compatible, breaking, semantic, or operational changes.
3. Update schema/language/API versions per policy.
4. Create migration guides and deprecation notices if needed.
5. Run parser/semantic regression corpora.
6. Run schema/API compatibility checks.
7. Check plugin/dependency compatibility.
8. Produce immutable artifacts and content hashes.
9. Publish to the registry/package repository.
10. Deploy according to canary/rolling/blue-green policy.
11. Monitor errors, latency, business outcomes, and consumer usage.
12. Expand rollout or roll back according to defined criteria.
13. Record release metadata and support lifecycle.

### Release Notes

Release notes should cover:
- Added features.
- Changed behavior.
- Deprecated features.
- Removed features.
- Migration steps.
- Compatibility matrix.
- Known limitations.
- Security fixes.

### Release Approval

Breaking changes may require review from owners, consumer teams, security, and data governance depending on the contract.

### Release Channels

Channels may include stable, preview, beta, or LTS. Consumers must know which channel is approved for production.

## 28. Java: Representing Version and Compatibility Metadata

A simple model can separate versions by component:

~~~java
public record RuntimeCompatibility(
    String engineVersion,
    String languageVersion,
    String pluginApiVersion,
    String stateFormatVersion
) {}

public record DefinitionReference(
    String definitionId,
    String revision,
    String contentHash,
    String languageVersion
) {}

public record ExecutionMetadata(
    String executionId,
    DefinitionReference definition,
    RuntimeCompatibility runtime,
    Map<String, String> schemaVersions,
    Map<String, String> dependencyVersions
) {}
~~~

This model helps persist version metadata alongside executions. In real implementations, use dedicated version types rather than free-form `String`s so parsing, comparison, and range validation are safer.

### Version Value Object

A `Version` value object can parse major/minor/patch, prerelease, and build metadata. Avoid lexical string comparisons; for example, `2.10.0` is greater than `2.9.0`, whereas string sorting yields the opposite result.

### Compatibility Service

A service can verify that the runtime supports the language version, plugin API range, and state format version before loading.

~~~java
CompatibilityResult check(
        EngineCapabilities engine,
        ProjectManifest manifest) {
    // Resolve supported ranges and report incompatibilities.
    throw new UnsupportedOperationException("Illustrative API");
}
~~~

### Explicit Failure

If versions are incompatible, return diagnostics listing the component, requested version, supported range, and remediation. Never silently downgrade versions without notification.

## 29. Observability for Version Adoption

Versioning requires data to track how far consumers have transitioned.

### Version Usage Metrics

Track:
- Active executions by definition revision.
- Request counts by API version.
- Event consumers by schema version.
- Loaded plugin versions.
- Persisted state still in old formats.
- Usage of deprecated keywords/functions.
- Migration successes/failures.

### Consumer Inventory

A catalog records services, teams, environments, and version dependencies. It identifies whom to notify before a sunset.

### Migration Progress

Dashboards can display migrated record counts, remaining legacy records, error counts, and throughput.

### Sunset Readiness

Remove an old version only when usage drops within acceptable bounds, consumer owners confirm, and fallback policies are ready.

### Avoid Sensitive Labels

Metric labels should not contain arbitrary tenant IDs or user data if cardinality is high or sensitive data could leak. Use aggregation and controlled dimensions.

## 30. Common Mistakes in Versioning Strategies

**Using one version number for everything.** Language, engine, schemas, and definitions have different lifecycles. Separate version identities.

**Using `latest` for historical executions.** Replay results can change with new definitions. Pin immutable revisions at execution start.

**Modifying published artifacts.** Different content under the same version label breaks reproducibility. Publish a new version and store hashes.

**Assuming MINOR is always safe.** Strict consumers or hidden semantics can still break. Run compatibility tests against real behavior.

**Versioning syntax without versioning semantics.** Source still parses while outputs change. Specify language/runtime semantics and default behaviors.

**Not saving dependency locks.** Today's build and tomorrow's build may resolve different packages. Save lockfiles/resolved manifests.

**Lacking a migration plan.** Consumers do not know how to convert fields, state, or source. Publish migration guides and adapters.

**Rolling back binaries without considering data.** The new runtime may have written state/schemas that the old version cannot read. Design reader/writer compatibility before deploying.

**Deleting old versions too early.** Historical events or long-running workflows still need old artifacts. Retain according to dependency and audit policies.

**Not tracking consumer usage.** Teams do not know who still relies on deprecated contracts. Maintain inventories and telemetry.

**Overly broad version ranges.** Resolvers may pick untested dependencies. Pin via lockfiles and compatibility matrices.

**Using string comparison for versions.** Version ordering can go wrong. Parse into structured values and compare using precedence rules.

**Conflating API versions and schema versions.** A single schema may be shared across multiple endpoints. Manage contracts along their proper boundaries.

**Skipping plugin compatibility checks at startup.** Errors surface only when a feature is invoked for the first time. Validate the extension graph before the engine becomes ready.

## 31. Process for Building a Versioning Strategy

A practical process may include:

1. **Build an inventory:** list language, definitions, engine, APIs, schemas, plugins, packages, configs, and state formats.
2. **Define identity:** namespaces, immutable versions, content hashes, and owners.
3. **Choose version models:** SemVer, revisions, date-based, or content-addressed per artifact type.
4. **Define compatibility:** backward, forward, full, source, behavioral, wire, and persistence.
5. **Classify changes:** additive, breaking, semantic, operational, and security.
6. **Pin dependencies:** exact versions or ranges backed by lockfiles and resolved graphs.
7. **Design migrations:** source, schemas, APIs, workflow instances, and persisted state.
8. **Design deprecation:** warnings, replacements, sunset dates, and support windows.
9. **Automate checks:** schema compatibility, parser corpora, plugin matrices, and state migrations.
10. **Create a deployment plan:** rolling, canary, blue-green, shadow, or coordinated releases.
11. **Record provenance:** engine/runtime, artifact hashes, dependencies, and configuration fingerprints.
12. **Track adoption:** consumer inventory, usage metrics, and migration dashboards.
13. **Preserve a rollback path:** old artifacts, data compatibility, and recovery plans.
14. **Retire systematically:** decommission versions only when usage and retention policies allow.

## 32. Pre-Release Checklist

Before publishing a language, API, schema, definition, or engine version, confirm:

- Does the version belong to the right component and have a stable identity?
- Are published artifacts immutable and accompanied by content hashes?
- Are language/engine/schema/plugin compatibility ranges declared?
- Have changes been classified for source, behavioral, wire, and persistence impact?
- Is the consumer inventory complete?
- Have compatibility checks run across supported versions?
- Do definitions and executions pin exact versions?
- Does the dependency graph have a lockfile/resolved manifest?
- Are migrations idempotent, checkpointed, and validated?
- Can historical events/state still be read?
- Do API/schema deprecations include replacements and sunset plans?
- Do release notes document breaking/semantic changes?
- Are canary/shadow/rollback strategies clearly defined?
- Have security patches and artifact provenance been verified?
- Are version usage metrics and migration progress observable?
- Are old artifacts retained long enough for replay, audit, and long-running instances?

## 33. Deliverables of a Versioning Strategy

A complete versioning strategy for a DSL ecosystem typically delivers:

- **Version inventory:** language, definitions, engine, APIs, schemas, plugins, packages, configs, and state formats.
- **Identity model:** namespaces, immutable revisions, SemVer/date/revision policies, and content hashes.
- **Compatibility policy:** backward, forward, full, source, behavioral, wire, and persistence compatibility.
- **Change classification:** additive, breaking, semantic, operational, and security changes.
- **Dependency resolution:** version ranges, lockfiles, registries, transitive dependencies, and deterministic resolution.
- **Pinning model:** exact definition/schema/runtime/dependency versions for execution and builds.
- **Migration strategy:** source, API, schema, database, event, and in-flight state migration.
- **Deprecation lifecycle:** warnings, replacements, sunset dates, support windows, and retirement.
- **Deployment strategy:** rolling, blue-green, canary, shadow execution, and rollback.
- **Reproducibility/provenance:** artifact hashes, engine builds, dependency versions, and config fingerprints.
- **Compatibility automation:** schema/API checks, parser regression, plugin matrices, and state reader tests.
- **Adoption observability:** consumer inventory, version usage, migration progress, and sunset readiness.

A versioning strategy enables DSLs and applications to evolve while preserving interoperability and reproducibility. Language, definition, engine, API, schema, plugin, and persisted state versions must be separated because each component has its own contract. Published versions should be immutable, dependencies resolved with locks, executions pinned to specific revisions, and compatibility verified through testing rather than inferred from MAJOR/MINOR/PATCH numbers. When migration, deprecation, deployment overlap, rollback, and retention are designed together, systems can upgrade incrementally, continue processing historical data, and control semantic changes without surprising consumers.
