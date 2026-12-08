# Compatibility Testing

## What Is Compatibility Testing in DSLs?

A Domain-Specific Language (DSL) is often used long-term across diverse applications, projects, and environments. Over time, grammars expand, type systems improve, compilers evolve, host APIs update, plugins upgrade, and execution backends shift. These changes can break parsing of legacy DSL sources, alter outputs, or create behavioral differences across versions.

**Compatibility testing** verifies that components of the DSL ecosystem continue collaborating properly when versions, environments, schemas, runtimes, or dependencies change. The goal is not merely confirming programs still run, but ensuring published guarantees across syntax, semantics, data types, APIs, artifacts, persisted data, and runtime behavior are upheld.

For instance, an application uses a DSL to express rules:

~~~text
RULE discount {
  WHEN customer.level == "GOLD"
  THEN order.total * 0.15
}
~~~

When upgrading the runtime from version 1 to version 2, you must determine:

- Does legacy source still parse?
- Do equality and null semantics stay intact?
- Does `Decimal` retain the same precision?
- Does the host function `customer.level` keep a compatible signature?
- Can compiled artifacts built on version 1 load in version 2?
- Do legacy plugins work with the new runtime?
- Do rule outcomes change for identical inputs?
- If intentional changes occur, what migrations or version declarations are needed?

A single test on the new version cannot answer these questions. Compatibility testing must inspect version pairs or matrices, artifact formats, and contracts between the DSL and host application.

In a DSL ecosystem, compatibility testing typically encompasses:
- Source compatibility: whether legacy source remains valid.
- Syntax compatibility: whether grammar and parsing behavior remain stable.
- Semantic compatibility: whether identical source and inputs preserve meaning.
- API compatibility: whether host bindings, plugins, and extensions remain compatible.
- Binary/artifact compatibility: whether ASTs, bytecode, or compiled modules load cleanly.
- Data compatibility: whether legacy data and schemas read accurately.
- Runtime compatibility: whether behavior, performance contracts, and resource semantics hold.
- Environment compatibility: whether the DSL runs across supported runtimes, OSes, databases, or backends.

## Why Do DSLs Need Compatibility Testing?

DSLs often form part of product data and configuration. DSL sources may live in databases, repositories, workflow histories, or customer-managed storage. A runtime change can impact thousands of existing rules or running process instances.

### Protecting existing source code

Users expect a valid rule written today to load cleanly after an upgrade unless an explicit breaking change is announced. Compatibility tests catch newly added keywords, altered precedence, or type inference shifts that break existing sources.

### Protecting business semantics

A subtle change in null handling, numeric conversion, timezones, or operator precedence can alter business decisions. Source still parses and executes without errors yet yields wrong results. Semantic compatibility must be verified via input/output contracts.

### Supporting runtime upgrades

Host applications may upgrade the compiler or interpreter independently of DSL sources. Compatibility tests clarify which versions upgrade directly, which require migrations, and which artifacts must be rebuilt.

### Protecting the extension ecosystem

Plugins, custom functions, connectors, and host bindings often follow independent release lifecycles. Compatibility tests catch API signature, lifecycle hook, or capability shifts that break plugins.

### Protecting persisted data and running workflows

Long-running workflows created under older definition versions continue executing after newer system versions deploy. The runtime must read legacy state, events, and serialized data—either by pinning definition versions or running controlled migrations.

### Reducing release risk

Compatibility regressions often stay hidden in new-version unit tests because those tests use new syntax. Running test suites against historical fixtures provides confidence prior to release.

## Compatibility Dimensions to Test

Compatibility is not a single property. A DSL may be syntactically compatible yet semantically incompatible, or source-compatible yet plugin-incompatible.

| Compatibility dimension | Guarantee to preserve | Example regression |
|---|---|---|
| Source | Legacy source remains accepted | New keyword breaks old identifier parsing |
| Syntax | Grammar and precedence remain stable | Expressions parse in a different grouping |
| Semantic | Results and side effects obey contract | `NULL` comparisons change outcomes |
| Type | Types, coercions, and overloads stay stable | `Decimal` gets lowered to floating point |
| API | Host function/plugin interfaces stay stable | Parameter type changes or gets dropped |
| Artifact | Bytecode/ASTs/plans load cleanly | Serialized AST becomes unreadable |
| Data | Schemas and persisted states read properly | Legacy fields get misinterpreted |
| Runtime | Lifecycle, errors, and resource behavior stay stable | Cancellation stops propagating |
| Backend | Identical DSL runs cleanly across supported backends | SQL dialect differs in semantics |
| Environment | Supported runtimes and platforms work | A JDK or OS stops functioning |

### Source compatibility

Source compatibility is usually the foremost commitment to DSL authors. Clarify scope: must legacy source run untouched, or can it rely on automated migration?

### Behavioral compatibility

Two versions may parse identical source yet behave differently. Compare results, exceptions, diagnostics, events, transactions, and side effects against the contract.

### Backward and forward compatibility

- Backward compatibility: newer versions read or run inputs/artifacts created by older versions.
- Forward compatibility: older versions handle inputs/artifacts from newer versions within defined bounds.
- Cross-version compatibility: components at different versions communicate or cooperate.

Forward compatibility typically has limits. For instance, an older parser might ignore new metadata fields in an extensible format, yet cannot understand new syntax operators absent from the old grammar.

## Versioning the DSL and Related Components

A system needs explicit versioning for the source language and related artifacts.

### Language version

The language version specifies the grammar and semantics a source targets. It can be declared directly in files:

~~~text
LANGUAGE_VERSION "2.1"

RULE discount {
  ...
}
~~~

Or metadata may live in a module manifest. Never infer language version solely from file creation dates or host application versions.

### Runtime version

The runtime version identifies the concrete implementation of the parser, evaluator, compiler, host adapters, and supporting libraries. One newer runtime can support multiple older language versions.

### Grammar version

Grammar versions or fingerprints help caches, parsers, and tooling identify compatible syntactic structures. Two runtimes declaring the same language version with different grammar implementations can still differ in bugs or behavior.

### Schema version

The DSL may reference domain schemas, type catalogs, or host API schemas. Schema versions must be tracked separately because source syntax may stay fixed while host fields or types evolve.

### Artifact format version

Serialized ASTs, bytecode, compiled modules, or execution plans require format versions. Never assume artifact format versions automatically match language versions.

### Plugin/API version

Extension APIs may version independently. Plugin manifests should declare compatible runtime/API ranges.

### Compatibility matrix

A support table can document:

| DSL language | Runtime | Host API | Plugin API | Status |
|---|---|---|---|---|
| 1.x | Runtime 2.x | Host API 1.x | Plugin API 1.x | Supported |
| 2.x | Runtime 2.x | Host API 2.x | Plugin API 2.x | Supported |
| 1.x | Runtime 3.x | Host API 2.x | Plugin API 1.x | Legacy support |
| 2.x | Runtime 1.x | Host API 1.x | Plugin API 2.x | Unsupported |

Values above are illustrative. Real matrices must be published, tested, and updated per release policy.

## Semantic Versioning and Compatibility Policies

Semantic Versioning (SemVer) normally uses `MAJOR.MINOR.PATCH`:

- `MAJOR`: incompatible changes under published contracts.
- `MINOR`: backward-compatible feature additions.
- `PATCH`: bug fixes compatible with published behavior.

For DSLs, clarify which component each version applies to: language, runtime, host API, plugin API, or artifact format.

### When is a change breaking?

Examples:
- Removing a supported operator or keyword.
- Changing precedence so existing expressions yield different results.
- Changing null semantics.
- Changing return types of host functions.
- Changing numeric precision rules.
- Dropping a serialized artifact format.
- Altering event schemas so legacy consumers fail to read them.
- Tightening validation so previously valid source is rejected.

Not every implementation edit is a breaking change. Optimizing the parser while preserving grammar and semantics can be a patch or minor change per policy.

### Bug fixes vs. behavioral compatibility

Older versions may have bugs where actual results diverged from specifications. Fixing a bug can alter behavior for users relying on that buggy behavior.

Release notes should distinguish:
- Specified behavior kept compatible.
- Legacy buggy behavior now fixed.
- Changes requiring migration.
- Changes enabled only via new language feature flags.

### Deprecation policy

An API or syntax may be marked deprecated before removal. Policies should define:
- Version where warnings begin.
- Support duration.
- Migration tooling.
- Earliest version eligible for removal.
- Handling of legacy source.
- Diagnostics and telemetry to gauge usage.

Deprecations need clear roadmaps so users are never caught off guard.

## Testing Backward Source Compatibility

Backward source compatibility verifies that valid sources from previous versions remain accepted by newer parsers/compilers per commitments.

### Golden source corpus

Maintain a representative DSL source corpus covering released versions:

~~~text
compatibility/
  language-v1/
    basic-rule.dsl
    nested-expression.dsl
    imports.dsl
    workflow.dsl
  language-v2/
    typed-query.dsl
    new-patterns.dsl
~~~

Each fixture needs language version metadata and a testing objective. The corpus should cover:
- Basic syntax.
- Nested expressions.
- Modules/imports.
- Function overloading.
- Generics or collections.
- Error recovery.
- Comments and encodings.
- Grammar boundary cases.
- Deprecated constructs.
- Feature-flagged constructs.

### Parsing with the new runtime

Run the new runtime's parser over legacy sources under their declared language versions. Verify:
- Parse success or diagnostics matching contract.
- Appropriate AST shapes.
- Undrifted source spans.
- Legacy identifiers are not misparsed as new keywords outside policy.
- Imports and module resolution still work.

### AST snapshots

Serialize a stable representation of the AST or canonical tree for comparison. Strip unstable fields such as memory addresses or random internal IDs.

AST snapshots detect grammar drift well, though they do not replace behavioral tests. Two differently structured ASTs can still share identical semantics when representations change intentionally.

### Parser differential tests

Run identical sources through old and new parsers, comparing:
- Parse outcomes.
- Diagnostics.
- Canonical ASTs.
- Source mappings.
- Language feature flags.

When differences are expected, document matching expectations and migration notes.

## Testing Semantic Compatibility

Semantic compatibility tests whether identical source and inputs produce equivalent results under contract.

### Reference behavior

Save canonical input/output sets for critical DSL constructs:

~~~text
Input:
  customer.level = "GOLD"
  order.total = 1000

DSL:
  discount = order.total * 0.15

Expected:
  discount = Decimal("150.00")
~~~

When upgrading the runtime, rerun fixtures and compare outputs. Define equality per the type system: `Decimal` precision, timestamp zones, collection ordering, and duplicate semantics.

### Side-effect contracts

For DSLs with actions, verify:
- Host function call counts.
- Emitted events.
- Database mutations.
- Transaction commits/rollbacks.
- Retries and idempotency.
- Authorization decisions.
- Compensation.

Comparing only final return values misses altered side effects.

### Error compatibility

New versions might alter exception types or diagnostic codes. Determine whether the contract guarantees error codes, categories, source locations, or message text.

Usually, error codes and categories stay more stable than message wording. Tests should prioritize fields belonging to public contracts.

### Null, numeric, and temporal semantics

Frequent regression areas:
- `NULL` in comparisons, `IN`, and `NOT`.
- `Decimal` scale and rounding.
- Integer overflow.
- Floating-point associativity.
- String collation.
- Unicode normalization.
- Timezones and daylight saving.
- Date boundaries.
- Empty collections.
- Missing fields and defaults.

Maintain dedicated fixtures for each semantic area.

## Testing API Compatibility Between DSL and Host

DSLs commonly invoke functions, actions, or services registered by the host. Host API changes can break DSL sources or corrupt runtime bindings.

### Function signatures

A function contract may specify:

~~~text
FunctionContract
  name
  parameterNames
  parameterTypes
  optionalParameters
  returnType
  nullability
  purity
  sideEffectClass
  requiredPermissions
  errorContract
~~~

Changing parameter names, overload resolution, return types, or nullability can be breaking depending on how the DSL resolves calls.

### Additive changes

Adding new functions is usually compatible unless it creates overload ambiguity or shadows identifiers already used differently. Adding overloads can redirect legacy calls to different signatures, still warranting compatibility tests.

### Removing or changing a function

When a function is removed or changes signature:
- The compiler must emit clear diagnostics.
- Deprecated overloads may remain during transition windows.
- Migration tools can rewrite calls.
- The new runtime must clarify whether legacy source versions remain supported.

### Host binding behavior

Both signatures and behavior form the contract:
- Error mapping.
- Transaction participation.
- Timeouts.
- Cancellation.
- Idempotency.
- Authorization.
- Side effects.
- Determinism.
- Thread safety.

Keeping a function's name and types while flipping it from pure to side-effecting can break optimizer or caching semantics.

### Contract tests

Host adapters can share a contract test suite confirming implementations comply with:
- Input validation.
- Output schemas.
- Error categories.
- Null handling.
- Permission enforcement.
- Transaction propagation.
- Retry semantics.

## Testing Plugin and Extension Compatibility

Plugins may be developed and released independently of the DSL runtime. Verify both binary compatibility and behavior.

### Plugin manifests

Manifests may declare:

~~~text
PLUGIN inventory-connector {
  VERSION "3.2"
  DSL_RUNTIME ">=2.0 <4.0"
  HOST_API ">=2.1 <3.0"
  PROVIDES {
    FUNCTION inventory.available
    ACTION inventory.reserve
  }
}
~~~

The runtime must check version ranges before loading plugins rather than trusting package names or file presence.

### Extension API compatibility

Changes can impact:
- Interface methods.
- Constructors or factories.
- Lifecycle callbacks.
- Event types.
- Context objects.
- Classloader behavior.
- Threading models.
- Permission manifests.
- Serialization contracts.

### Binary compatibility

When plugins compile to bytecode or binary artifacts, verify ABI/API compatibility across runtime and compiler targets. A plugin that compiles yet fails to load due to mismatched method signatures or dependency versions is still a bug.

### Plugin compatibility matrix

Run plugin tests against:
- Minimum supported runtime version.
- Latest runtime version.
- Lowest and highest host API versions.
- Published dependency versions.
- Required platforms or architectures.

### Unknown extension nodes

If an AST or serialized artifact contains plugin-defined nodes, a runtime lacking that plugin must report a clear error or apply specified compatibility fallbacks. Never silently skip nodes that affect semantics.

## Testing Binary and Compiled Artifact Compatibility

Many DSLs store not just source, but ASTs, bytecode, query plans, workflow definitions, or compiled artifacts to cut startup costs.

### Artifact metadata

Artifacts may carry:
- Language version.
- Runtime/compiler version.
- Artifact format version.
- Grammar fingerprint.
- Host API fingerprint.
- Dependency versions.
- Target platform.
- Content digest.
- Build metadata.

When loading artifacts, the runtime must validate compatibility prior to deserializing or executing.

### Producer-consumer matrix

Test combinations:
- Artifact built by old compiler, loaded on new runtime.
- Artifact built by new compiler, loaded on old runtime.
- Artifact built on platform A, run on platform B if supported.
- Artifact referencing differing plugin versions.
- Artifact built under differing feature flags.
- Truncated or corrupted artifacts.

### Rebuilds and migrations

When artifact formats are incompatible, options include:
- Rebuilding from source.
- Migrating serialized representations.
- Running compatibility adapters.
- Rejecting loads with diagnostics requiring redeployment.

Never deserialize an incompatible artifact and continue executing under the assumption that missing fields will pick up valid defaults.

### Cache compatibility

Parse caches, AST caches, and compiled plan caches need distinct version namespaces. When the parser or compiler changes, stale caches may need invalidation. Caches are regenerable data, never the authoritative source of programs.

## Testing Data and Schema Compatibility

DSLs may store persisted data, workflow states, query schemas, or serialized objects. Schema evolution must be tested independently of source compatibility.

### Additive schema changes

Adding optional fields can be compatible if older readers ignore unknown fields and newer writers supply appropriate defaults. However, this depends on the serialization format and contract.

### Removing or renaming fields

Deleting or renaming fields can break resolution in legacy source, stored workflows, or plugins. Provide aliases, migrations, or versioned schemas.

### Type evolution

Changing `Integer` to `Decimal` or `String` to `Enum` affects conversions, validation, and queries. Never assume type widening is automatically compatible; verify semantics and serialization.

### Unknown fields

Readers may:
- Reject unknown fields.
- Ignore unknown fields.
- Preserve unknown fields across round-trips.
- Store them in an extension map.

Policies must be explicit. Ignoring fields can drop data when an older component reads and rewrites newer objects.

### Persisted workflow state

Workflow instances store state names, variable schemas, pending timers, task IDs, and event histories. Newer versions must read legacy state or run migration scripts. Tests should create and persist instances on older versions, then load them on newer versions.

### Migration tests

Run migrations on copies of fixtures from earlier releases and verify:
- No data loss.
- Invariants hold.
- References update properly.
- Rollback migrations or recovery plans are defined.
- In-flight processes resume cleanly.

## Testing Runtime and Environment Compatibility

DSLs may depend on host runtimes, operating systems, architectures, databases, timezones, locales, and backends.

### Runtime compatibility

Test supported runtime versions:
- JDK or CLR versions.
- Garbage collector behavior if impacting resource contracts.
- Reflection or classloading.
- Threading and async runtimes.
- Serialization libraries.
- Native dependencies.

### Operating systems and architectures

DSLs with host actions invoking executables or file APIs may behave differently across Windows, Linux, and macOS. Test path separators, case sensitivity, file permissions, line endings, process handling, and native libraries.

### Databases and backends

If DSL queries compile to SQL or backend-specific operations, verify:
- SQL dialects.
- Type mappings.
- Collations.
- `NULL` behavior.
- Transaction isolation.
- Date/time functions.
- JSON/array support.
- Index capabilities.
- Error mappings.

### Locales and timezones

Never let DSL semantics implicitly depend on host machine locale. If the DSL formats/parses dates or compares strings, test across supported locales and timezones to confirm behavior.

### Containers and deployment environments

If the DSL runs inside containers, inspect runtime images, permissions, filesystem mounts, environment variables, network policies, and resource limits. A base image update can alter the JDK, locale, or shared libraries without touching DSL source.

## Testing Concurrent Multi-Version Compatibility

During rollouts, producers and consumers may run different versions simultaneously. For example, a newer host service emits events processed by older workers.

### Rolling upgrades

Deployments rarely replace every instance instantaneously. Test:
- Old and new runtimes reading shared sources or message schemas.
- Events emitted mid-rollout.
- Cache namespaces never mixing artifacts.
- Persisted states readable by all coexisting supported versions.
- Clean rollbacks to previous versions.

### N-1 and N-2 compatibility

A common policy supports sources or artifacts from the preceding one or two major/minor versions. The exact `N-1`/`N-2` window must be published clearly.

### Mixed-version hosts

If host applications and DSL runtimes upgrade independently, test host/runtime combinations:
- New host with old runtime.
- Old host with new runtime.
- Old plugin with new host.
- New worker consuming events from old producer.
- Old worker consuming events from new producer.

Not every combination must be supported. Unsupported combinations must be rejected early via startup validation or deployment gates.

### Rollback compatibility

Successful upgrades coupled with failed rollbacks are a frequently overlooked risk. If a new version writes data unreadable by the old version, rolling back the application fails to restore service.

Use expand-and-contract migrations:
1. Expand the schema so both old and new versions read it.
2. Deploy the new version.
3. Shift traffic and migrate data.
4. Remove legacy fields only after old versions cease running and the rollback window closes.

## Conformance Suites and Reference Implementations

A strong way to verify compatibility is maintaining a conformance suite specifying mandatory DSL behavior.

### Language conformance tests

Each test can include:
- DSL source.
- Language version.
- Expected parse result.
- Expected diagnostics.
- Expected evaluation result.
- Expected error category.
- Feature flags.
- Runtime requirements.

Implementations or runtime versions run the same suite to prove compliance.

### Reference interpreters

A simple reference interpreter can act as the semantic oracle. Optimized runtimes or backend-specific compilers execute the same inputs and compare outputs.

Reference implementations should prioritize clarity and semantic accuracy rather than runtime speed.

### Test vectors

Test vectors can cover:
- Operator precedence.
- Numeric boundaries.
- Null semantics.
- Type coercion.
- Function overloading.
- Collection behavior.
- Date/time.
- Error handling.
- Side-effect contracts.
- Serialization.

### Conformance reports

Reports should record:
- Implementation/version.
- Test suite version.
- Supported language features.
- Passed/failed/skipped counts.
- Known deviations.
- Platform.
- Host API version.

Never apply a blanket "compliant" label while features remain untested.

## Differential Testing and Cross-Version Testing

Differential testing runs identical programs across multiple implementations or versions and compares outcomes.

### Cross-version execution

Given fixed source and inputs:
1. Execute on the old runtime.
2. Execute on the new runtime.
3. Collect results, diagnostics, and side effects.
4. Normalize unstable fields.
5. Compare per contract.
6. Classify differences.

Avoid comparing raw serialized output when map ordering or internal IDs are unguaranteed.

### Cross-backend differential testing

A DSL may run on both an in-memory interpreter and an SQL backend. Running identical queries over matching datasets exposes discrepancies in nulls, collations, numeric precision, and ordering.

### Metamorphic testing

When expected outputs are hard to specify directly, check invariants that must hold:
- Parse, pretty-print, then reparse yields equivalent canonical ASTs.
- Running the same pure expression repeatedly with identical context yields identical results.
- Migrations preserve invariants.
- Unchanged source under identical parser config yields identical canonical ASTs.
- Two backends return matching results per DSL semantics.

### Fuzzing grammars and serialization

Fuzzing DSL sources or serialized artifacts uncovers parser crashes, deserialization bugs, and unstable behavior. Fuzz inputs must run sandboxed under resource bounds with saved seeds for reproduction.

## Testing Deprecation and Migration

Incompatible changes need structured transition paths.

### Deprecation warnings

Compilers or language servers can emit warnings when source uses syntax/APIs scheduled for removal. Warnings should include:
- Stable diagnostic code.
- Version when deprecated.
- Planned removal version, if announced.
- Suggested replacement.
- Source span.

### Migration tools

Migration tools can rewrite:
- Old keywords to new keywords.
- Old function calls to new APIs.
- Type aliases to canonical types.
- Old fields to new schemas.
- Old configuration options to new options.

Migrations should be idempotent or version-marked so repeated runs do not corrupt source.

### Migration correctness

Tests must confirm:
- Legacy source transforms cleanly.
- Migrated source parses cleanly.
- Semantics remain equivalent within documented bounds.
- Comments and formatting are preserved if required by the tool.
- Diagnostics pinpoint constructs requiring manual migration.
- Failed migrations never leave partially written files.

### Dual support windows

Both old and new syntax may coexist temporarily. Specify whether old syntax parses cleanly, warns, or fails in each language version.

### Removal tests

When removing a feature, tests on the new version must verify:
- Legacy source versions follow policy.
- Diagnostics are accurate.
- Migration paths work.
- No implicit fallbacks create unpredictable behavior.

## Golden Tests, Snapshots, and Contract Fixtures

Golden tests save expected results to detect changes across versions.

### Golden sources and ASTs

Save sources, canonical ASTs, and diagnostics. Strip unstable data such as timestamps or random node IDs from snapshots.

### Golden execution results

Save inputs, outputs, error categories, and side-effect records. For temporal or random data, inject deterministic clocks/random sources.

### Golden plans

For query or workflow DSLs, store logical/physical plans or state graphs. Snapshot contract-critical structures rather than internal details so harmless implementation refactors do not create churn.

### Snapshot update reviews

When golden files change, reviewers must distinguish:
- Non-semantic representation improvements.
- Intentional behavioral changes.
- Regressions.
- Wrongly updated test fixtures.

Never auto-accept every new snapshot just to pass tests.

## Testing Performance Compatibility

Compatibility also encompasses performance contracts, particularly for DSLs on request paths or high-volume workloads.

### Performance regressions

A new runtime may preserve results while parsing far slower, consuming more memory, or issuing extra queries.

Track:
- Parse/compile latency.
- Evaluation latency.
- Allocations and retained heap.
- Cache hit ratios.
- Query counts.
- Host call counts.
- Workflow step durations.
- Throughput and tail latency.

### Benchmark corpora

Use representative corpora:
- Small and large sources.
- Multi-import modules.
- Deep expressions.
- Multi-join queries.
- High-transition workflows.
- Multi-extension plugins.
- Concurrent executions.
- Cold and warm caches.

### Avoid overly sensitive thresholds

CI benchmarks fluctuate with hardware and load. Run in controlled environments across multiple samples and compare distributions. Smoke tests can check generous bounds while deep benchmarks run separately.

### Resource compatibility

If a new version consumes more memory or threads, it may break older host environments. Monitor CPU, memory, file handles, network calls, and cancellation behavior.

## Compatibility Testing for DSLs with Language Servers

Language servers provide parsing, diagnostics, completion, hover, navigation, and refactoring for editors. They must stay compatible with both language versions and LSP clients.

### Editor and protocol versions

Verify:
- Client capability negotiation.
- Supported LSP protocol versions.
- `didOpen`/`didChange` document versions.
- Completion item capabilities.
- Diagnostic formats.
- Semantic tokens.
- Cancellation.
- Workspace folder handling.
- Dynamic registration.

### Language version awareness

The language server must parse sources under the language version declared in the project or file. If a newer server silently uses a newer grammar on legacy sources, editor diagnostics diverge from runtime compiler behavior.

### Shared parser behavior

If the compiler and language server use separate parsers or configurations, editors may accept source that the runtime rejects. Compatibility suites should run a shared corpus across both.

### Cache and index versions

AST caches, symbol indexes, and compiled artifacts need versioned namespaces. When the language server upgrades, stale caches must invalidate or migrate.

### Editor compatibility matrix

Test key supported clients and versions while separating protocol conformance from editor-specific UI behavior.

## Compatibility Testing in CI/CD and Release Processes

Compatibility suites should run as part of release gates.

Illustrative pipeline:

~~~text
Build candidate runtime
        |
        v
Run unit and semantic tests
        |
        v
Run previous-version source corpus
        |
        v
Run API and plugin compatibility matrix
        |
        v
Run artifact and data migration tests
        |
        v
Run cross-backend / environment tests
        |
        v
Run performance regression suite
        |
        v
Generate compatibility report
        |
        v
Release approval
~~~

### Version matrix automation

CI can build multiple runtime or host versions and run shared fixtures. Pin toolchains, dependencies, and container images for reproducible results.

### Compatibility gates

Release gates may require:
- Zero unexpected source parse regressions.
- Zero semantic differences outside allowlists.
- Passing plugin API contracts.
- Passing artifact migrations.
- Passing supported runtime matrices.
- Performance regressions within limits.
- Updated deprecation warnings and migration guides.

### Release candidates

Run suites against release candidates before publishing. Canary or shadow execution can compare behavior on non-side-effecting workloads.

### Shadow execution

Identical inputs evaluate on old and new runtimes in a non-committing mode. Comparing results detects behavioral drift. Ensure shadow runtimes never trigger real external actions or leak data.

### Rollouts and rollbacks

Monitor post-rollout metrics:
- Parse failures.
- Runtime exceptions.
- Semantic decision drift.
- Plugin load failures.
- Artifact load failures.
- Latency and memory.
- Migration errors.

Rollback plans must account for data formats and persisted states written by the newer version.

## Managing Compatibility Contracts and Documentation

Compatibility can only be tested when contracts are documented.

A compatibility contract may state:
- Language version.
- Runtime version range.
- Host API version range.
- Plugin API range.
- Artifact format versions.
- Supported platforms.
- Deprecated features.
- Breaking changes.
- Migration requirements.
- Error/diagnostic guarantees.
- Performance expectations, if any.

### Public vs. internal APIs

Not every internal class or AST node is part of the public contract. If plugin authors are allowed to access a type, it effectively becomes a versioned API. Clearly separate public, experimental, and internal APIs.

### Experimental features

Experimental features can evolve faster yet must be clearly flagged with explicit policies. Never let experimental features implicitly turn into stability commitments.

### Compatibility notes

Release notes should document:
- What remains compatible.
- What is deprecated.
- What behavior changed.
- What requires rebuilding/migrating.
- Unsupported version combinations.
- How to run the compatibility checker.

### Support windows

State support durations for older versions and security update policies clearly. Do not leave users guessing whether legacy runtimes remain supported indefinitely.

## Common Mistakes in Compatibility Testing

### Checking only compile success

Source may compile while runtime behavior silently shifts. Maintain semantic fixtures and side-effect contracts.

### Testing only new syntax

Tests written purely in newer grammar miss broken legacy sources. Maintain corpora from prior releases.

### Comparing unnormalized outputs

Timestamps, map order, or generated IDs may differ despite equivalent semantics. Normalize non-contract fields prior to comparison.

### Neglecting plugin/API checks

Host bindings and extensions frequently break silently. Maintain contract suites and version matrices.

### Ignoring persisted artifacts and states

Source compatibility does not guarantee legacy serialized ASTs, bytecode, or workflow instances load. Test artifact and data migrations.

### Neglecting mixed-version deployments

Rolling upgrades create windows where differing producer/consumer versions coexist. Test transition compatibility.

### Accepting all new golden snapshots

New snapshots might conceal regressions. Review diffs and confirm whether semantic changes were intentional.

### Neglecting rollback testing

New runtimes may write data unreadable by older runtimes. Migrations must support rollback windows or recovery plans.

### Failing to version caches

AST or compiled caches from older parsers/compilers can be misread. Include format and toolchain fingerprints in cache keys.

### Omitting deprecation windows

Removing features abruptly leaves users no migration path. Provide warnings, migration tools, and clear removal schedules.

### Testing only one environment

Differences across OSes, runtimes, databases, and locales alter behavior. Maintain matrices matching support policies.

## Workflow for Building a DSL Compatibility Test Suite

A practical workflow:

1. **Draft compatibility contracts:** define commitments for source, syntax, semantics, APIs, artifacts, data, and runtime.
2. **Version all components:** language, grammar, runtime, host API, plugin API, and artifact formats.
3. **Collect historical fixtures:** sources, inputs/outputs, diagnostics, plugins, and persisted data from supported releases.
4. **Build conformance suites:** test syntax, types, nulls, numerics, errors, side effects, and host bindings.
5. **Test backward compatibility:** run legacy sources/artifacts on candidate runtimes.
6. **Test forward and mixed-version compatibility:** strictly across published combinations.
7. **Test APIs/plugins:** signatures, behavior, lifecycles, and permission contracts.
8. **Test schemas and migrations:** legacy data, workflow states, serialized artifacts, and rollbacks.
9. **Run differential tests:** compare old/new runtimes and distinct backends.
10. **Run performance compatibility:** benchmark parsing, evaluation, memory, and throughput.
11. **Automate CI matrices:** pin environments and publish compatibility reports.
12. **Manage deprecations:** warnings, migration tools, support windows, and removal tests.
13. **Control releases:** gates, canaries, shadow execution, and rollback plans.
14. **Maintain contracts:** update documentation, fixtures, and version matrices after every release.

Each compatibility test should explicitly document the version pair under test, the verified contract, input data, and justification for any accepted differences. That makes the test suite readable, reproducible evidence rather than an opaque CI script.

## Conclusion

Compatibility testing ensures a DSL continues honoring published contracts as the language, runtime, host APIs, plugins, artifacts, schemas, or environments evolve. It must span multiple dimensions: source and syntax, semantics and types, APIs and extensions, serialized artifacts and persisted data, runtimes and backends, as well as multi-version deployments.

A high-value test suite combines a historical source corpus, conformance suite, semantic fixtures, API contract tests, artifact migration tests, differential testing, and performance regression tests. Versioning, deprecation, migration, and compatibility matrices must be established upfront so users know which combinations are supported and which changes require action.

Compatibility testing should run automatically in CI and act as a release gate. Combined with mixed-version deployment tests, shadow execution, canaries, and rollback planning, teams can upgrade DSLs safely while protecting existing sources, data, and business behavior.
