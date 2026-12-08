# Version Testing

## 1. What Is Version Testing?

**Version testing** is the process of verifying that a version of a DSL (Domain-Specific Language), compiler, runtime, plugin, schema, or artifact operates according to its published contract and remains compatible with every component it must interoperate with.

A DSL ecosystem typically involves multiple independent versions:

- Language version defining syntax and semantics.
- Compiler version analyzing source and emitting artifacts.
- Runtime version executing artifacts.
- Artifact format version defining package, bytecode, or IR layout.
- Runtime ABI version defining linking contracts.
- Plugin API version defining extensibility contracts.
- Schema version defining data structures.
- Language server and IDE extension versions powering developer tooling.

A project may compile cleanly on a new compiler yet fail to run on an older runtime. Source may still parse while producing different outcomes because operator semantics changed. A migration may update a schema cleanly while leaving older application versions unable to read stored records.

Version testing uncovers these gaps before releases or environment upgrades, validating both single-version behavior and cross-version interactions.

## 2. Why Is Version Testing Necessary?

DSLs often power long-lived projects, workflows, and applications. Whenever compilers, runtimes, or schemas upgrade, teams need assurance that existing programs continue working reliably.

Version testing helps:

1. Catch breaking changes before users upgrade.
2. Confirm compiler and runtime compatibility.
3. Verify whether older artifacts still load and execute.
4. Ensure semantics do not drift unintentionally.
5. Verify migrations convert source, schemas, and configs accurately.
6. Surface incompatible dependencies or plugins.
7. Preserve build and deployment reproducibility.
8. Validate deprecation warnings and API replacements.
9. Provide objective evidence for release and support matrices.
10. Lower operational risk when rolling out new versions to live environments.

Incrementing a version number never proves compatibility on its own. SemVer policies, release notes, and compatibility matrices must be proven by testing across supported version combinations.

## 3. Scope and Categories of Version Testing

Version testing spans several focused areas:

| Category | Goal |
|---|---|
| Language compatibility | Does old source remain valid and preserve semantics? |
| Compiler regression | Does the new compiler produce accurate outputs? |
| Runtime compatibility | Does the runtime execute artifacts from supported compilers? |
| Artifact compatibility | Are packages, bytecode, ASTs, or IR readable across versions? |
| API compatibility | Are public APIs and plugin contracts preserved? |
| Schema compatibility | Do data and schemas interoperate between old and new apps? |
| Migration testing | Do upgrade tools transform assets accurately? |
| Tooling compatibility | Do IDEs, language servers, formatters, and debuggers align? |
| Dependency compatibility | Do direct and transitive dependencies satisfy constraints? |
| Deployment compatibility | Can artifacts, runtimes, configs, and infrastructure ship together? |

A single release often spans multiple categories. Upgrading the compiler while holding the runtime steady still requires language compatibility, artifact compatibility, and regression suites; upgrading schemas demands migration testing and backward-compatibility verification.

## 4. Distinguishing Version from Compatibility

A version identifies a release. Compatibility is the ability of two components or versions to interoperate under a contract.

Example:

~~~text
Compiler 4.2 -> Artifact format 3
Runtime 5.0 -> Supports artifact format 2 and 3
Runtime 4.8 -> Supports artifact format 2 only
~~~

Compiler `4.2` is compatible with Runtime `5.0` yet incompatible with Runtime `4.8`. You cannot deduce this purely from version numbers.

### 4.1. Backward Compatibility

Newer versions continue supporting source, APIs, or artifacts produced by older versions within the published support scope.

For example, a new compiler keeps parsing DSL version 2 syntax and preserves legacy semantics when source declares version 2.

### 4.2. Forward Compatibility

Older components handle data or artifacts produced by newer versions to a defined degree—typically harder than backward compatibility because older tools lack awareness of new features.

For example, an older reader may ignore unrecognized optional metadata fields, though it cannot interpret new bytecode instructions automatically.

### 4.3. Source Compatibility

Source compatibility means legacy programs compile or convert with minimal edits. It does not guarantee identical runtime behavior.

### 4.4. Binary and ABI Compatibility

Binary compatibility concerns linking or loading compiled artifacts. ABI compatibility covers calling conventions, data layouts, symbols, and runtime contracts.

### 4.5. Behavioral Compatibility

Behavioral compatibility requires observable behavior to stay intact per contract even when internal implementations change.

## 5. Semantic Versioning and Testing

SemVer uses `MAJOR.MINOR.PATCH`:

- MAJOR: incompatible changes.
- MINOR: backward-compatible additions.
- PATCH: compatible bug fixes.

Testing verifies each release honors its promise:

| Release type | Testing expectation |
|---|---|
| Patch | Regression fixes with no unintended breaking changes |
| Minor | New features work; legacy source/APIs keep working |
| Major | Breaking changes identified; migration and upgrade paths tested |
| Pre-release | Experimental features, compatibility risks, and migrations documented |

A bug fix can still alter outputs for programs that inadvertently relied on the broken behavior. Release notes must highlight behavioral changes, and tests must separate intended bug fixes from contract regressions.

### 5.1. Language Version Distinct from Compiler Version

Compiler `5.x` may support several language versions. Source should declare its language version so compiler upgrades never silently alter semantics.

Example:

~~~text
languageVersion = 3
~~~

Test suites should run identical source across multiple compiler versions with `languageVersion` pinned to verify the contract.

## 6. Compatibility Matrix

A compatibility matrix enumerates supported, tested version combinations.

Illustrative example:

| Compiler | Language version | Artifact format | Supported runtimes |
|---|---|---|---|
| 3.8 | 2 | 2 | Runtime 4.x |
| 4.2 | 2, 3 | 2, 3 | Runtime 4.x, 5.x |
| 5.0 | 3, 4 | 3, 4 | Runtime 5.x, 6.x |

Production matrices must specify minor/patch ranges, platforms, ABIs, and feature capabilities wherever relevant.

### 6.1. Selecting Combinations to Test

Testing the full Cartesian product of every compiler, runtime, plugin, and platform is rarely feasible. Prioritize:

- All officially supported pairs.
- Boundary versions.
- Newest and oldest versions inside the support window.
- Most widely deployed combinations.
- High-risk combinations or those touched by recent changes.

Mark untested combinations explicitly as unsupported or unverified—never implicitly compatible.

### 6.2. Compatibility Gates

Build and deployment pipelines can check manifests against the matrix:

~~~text
project compiler: 4.2.1
project runtime: 5.0.2
artifact format: 3

matrix result: supported
~~~

If a combination is unsupported, fail the pipeline with a diagnostic stating requested versions alongside valid combinations.

## 7. Source Compatibility Testing

Source compatibility suites run a corpus of real-world DSL programs accumulated across versions.

Corpora should include:

- Basic programs.
- Common types and functions.
- Generics and overloads.
- Macros or extensions if supported.
- Representative queries and workflows.
- Deprecated syntax.
- Edge cases and expected compile errors.

A workflow:

1. Select source written for older versions.
2. Compile with the new compiler.
3. Capture warnings and errors.
4. Compare outputs or semantics against baselines.
5. Verify which differences are intentional.

### 7.1. Compile-Only Compatibility

Compile-only tests verify syntactic and type acceptance without proving runtime behavior. Pair them with runtime execution tests for semantically critical programs.

### 7.2. Warning Compatibility

New compilers may emit new warnings on deprecated syntax. Verify warnings highlight accurate locations without turning into errors unless policy dictates.

### 7.3. Source Formatting

New formatters may change layout details. If projects enforce formatting checks, inspect diffs and verify formatters never alter semantics.

## 8. Semantic Regression Testing

Semantic regression tests confirm identical programs and inputs uphold behavioral contracts across compiler or runtime upgrades.

Example:

~~~text
let result = 10 / 4
assert result == expectedValue
~~~

Pin types and numeric semantics explicitly in tests so assertions stay unambiguous.

Semantic areas requiring test coverage:

- Scope and name resolution.
- Type inference and overload resolution.
- Evaluation order.
- Short-circuiting.
- Null and missing values.
- Numeric overflow and rounding.
- Strings and Unicode.
- Date/time and timezones.
- Exception propagation.
- Side effects and transactions.
- Concurrency and cancellation.
- Query ordering and aggregation.
- Workflow state transitions.

### 8.1. Golden Tests

Golden tests store expected outputs for fixed inputs; diffs surface any shifts under new compilers.

Useful for:

- Generated source.
- Bytecode or normalized IR.
- Diagnostics.
- Documentation.
- Serialized artifacts.

Never regenerate golden files blindly without reviewing diffs, as updates can mask breaking changes or bugs.

### 8.2. Differential Testing

Run identical source on old and new compilers/runtimes and compare outputs, categorizing:

- Intentional changes.
- Fixed bugs.
- Unintended regressions.
- Permitted nondeterminism.

Where backends allow bounded nondeterminism, compare invariants or normalized outputs instead of exact byte streams.

### 8.3. Property-Based Testing

Generate diverse inputs verifying universal invariants—for example, serialize/deserialize round-trips preserve values, or format/reparse round-trips preserve ASTs and semantics per contract.

## 9. Compiler Version Testing

Validate new compilers across every pipeline stage:

- Lexing and parsing.
- Name resolution.
- Type checking.
- Semantic analysis.
- Optimization.
- Code generation.
- Artifact packaging.
- Diagnostics and source mapping.

Parser edits can break old source; optimizer edits can alter edge-case results; codegen edits can emit artifacts incompatible with supported runtimes.

### 9.1. Compiler Regression Corpora

Maintain fixtures covering valid source, error cases, and corner cases. Add a dedicated regression fixture for every resolved bug.

### 9.2. Compiler Output Comparison

Compare ASTs, IR, bytecode, or generated code while normalizing meaningless metadata such as temporary IDs or timestamps when checking semantic equivalence.

### 9.3. Diagnostic Compatibility

Diagnostic phrasing evolves across releases. When external tools or tests match diagnostics, keep diagnostic codes stable while refining message text.

## 10. Runtime and ABI Compatibility Testing

Runtimes must validate artifacts produced by every compiler in the compatibility matrix.

Tests should cover:

- Artifact loading.
- Symbol and function resolution.
- Calling conventions and data layouts.
- Standard library behavior.
- Exception and error mapping.
- Memory and resource behavior.
- Runtime API deprecations.
- Artifact metadata validation.

Example matrix:

~~~text
compiler 4.2 -> runtime 5.0: supported
compiler 4.2 -> runtime 4.8: unsupported
compiler 3.8 -> runtime 5.0: supported via format 2
~~~

### 10.1. Artifact Formats

Version artifact formats independently when layout changes independently of compiler releases. Verify:

- New readers load legacy artifacts.
- Old readers reject newer artifacts with clear errors.
- Unknown optional fields obey forward-compatibility rules.
- Corrupted artifacts are detected.
- Signatures or checksums validate prior to loading where required.

### 10.2. ABI

When runtime ABIs change, test function calls, object layouts, exceptions, memory ownership, and native extensions. Artifacts may load cleanly yet crash or corrupt data under ABI mismatches.

## 11. API and Plugin Compatibility

Frameworks and workbenches often expose public extension APIs:

- Compiler extension APIs.
- Parser/AST APIs.
- Runtime function registries.
- Language server protocols.
- Debug adapter APIs.
- Build plugin APIs.

API compatibility tests should verify:

- Public methods or symbols are not removed prematurely.
- Signatures and generic bounds preserve contracts.
- Visibility and defaults do not shift unexpectedly.
- Older plugins load across the supported range.
- Deprecated APIs emit accurate warnings and replacements.
- Binary compatibility holds where ecosystems mandate it.

### 11.1. Plugin Fixtures

Keep sample plugins built against legacy API versions and test loading or compiling them against new framework releases per matrix.

### 11.2. Capability Negotiation

Plugins or LSP clients support varying capability sets. Test fallbacks when capabilities are absent and confirm servers never send protocol features unannounced by the client.

### 11.3. Extension APIs

Mark internal APIs lacking compatibility guarantees explicitly. Never let public API tests implicitly promise stability for internal hooks.

## 12. Schema Compatibility

DSLs reference database, event, API, and domain object schemas. Schema evolution can break compilation or silently alter runtime behavior.

Schema changes include:

- Adding optional fields.
- Adding required fields.
- Removing fields.
- Renaming fields.
- Changing types.
- Modifying enum values.
- Changing defaults.
- Changing constraints.
- Changing relationships or cardinality.

### 12.1. Backward-Compatible Schema Changes

Adding optional fields is less disruptive than deletions or type shifts, yet still impacts code generators, serializers, and wildcard queries.

### 12.2. Forward-Compatible Readers

Legacy readers ignore unrecognized fields when formats permit, though ignoring fields carrying new invariants or semantic overrides may be unsafe.

### 12.3. Schema Contract Tests

Test cross-version producer/consumer pairs:

~~~text
producer v2 -> consumer v1
producer v1 -> consumer v2
producer v2 -> consumer v2
~~~

Not every direction must pass; matrices document which directions are guaranteed.

## 13. Migration Testing

Migration tests validate tools converting source, schemas, artifacts, or configs from older to newer versions.

Migrations include:

- Updating DSL syntax.
- Renaming APIs or functions.
- Converting schemas.
- Migrating workflow definitions.
- Upgrading artifact formats.
- Updating build manifests.
- Updating config keys.

Example:

~~~text
old:
  requireReview(orderId)

new:
  requireManualReview(orderId)
~~~

Structural source migrations must operate via parsers/ASTs instead of global string replacements that corrupt comments or strings.

### 13.1. Migration Fixtures

Maintain project fixtures per supported source version. Run migrations and verify:

- Outputs parse cleanly.
- Type checking passes.
- Semantics hold or change strictly per migration spec.
- Comments and key formatting remain intact.
- Imports and dependencies update.
- Diagnostics flag un-automatable cases.

### 13.2. Idempotency

Idempotent migrations yield identical outputs whether run once or twice, catching tools that duplicate edits or corrupt already migrated source.

### 13.3. Lossy Migrations

When information cannot be preserved automatically, tools must report cases requiring human decisions rather than silently dropping or fabricating data.

### 13.4. Rollback

For data or artifact migrations, test backup restoration and reverse migrations where defined—recognizing not all transformations are invertible.

## 14. Deprecation Testing

Deprecation announces that an API or syntax is discouraged and scheduled for removal.

Tests must verify:

- Old APIs still work within supported versions.
- Warnings highlight accurate spans.
- Replacements are named accurately.
- Replacement APIs exhibit matching semantics.
- Removal happens strictly in the announced version.
- Migration tools convert common patterns.

Example:

~~~text
@deprecated(since = "4.2", replacement = "requireManualReview")
function requireReview(orderId: OrderId)
~~~

Warnings should carry stable diagnostic codes for IDE and CI integration. Avoid turning deprecations into hard errors prematurely outside policy.

## 15. Dependency and Toolchain Testing

DSL toolchains rely on:

- Parser generators.
- Runtime libraries.
- Build plugins.
- Formatters.
- Documentation generators.
- IDE extensions.
- Native compilers.
- Package managers.

When upgrading dependencies, verify:

- Version ranges and lockfiles.
- Transitive dependencies.
- Checksums or signatures.
- Licenses and security advisories.
- API compatibility.
- Platform support.
- Reproducible builds.

### 15.1. Dependency Matrix

When compilers support multiple JDKs or OSes, test across platform matrices:

| Compiler | JDK | OS | Result |
|---|---|---|---|
| 4.2 | 17 | Linux | Supported |
| 4.2 | 21 | Linux | Supported |
| 4.2 | 21 | Windows | Supported |
| 4.2 | 11 | Linux | Unsupported |

This table is illustrative. Mark combinations `Supported` only when actually tested or formally committed.

### 15.2. Lockfile Verification

Verify builds honor lockfiles and checksums. If resolvers pull newer versions outside lockfiles, test results no longer validate the declared combination.

## 16. Testing IDEs, Language Servers, and Formatters

Developer tooling often ships on release cycles independent from compilers.

Tests should cover:

- IDE detection of language version.
- Grammar-accurate syntax highlighting.
- Completion aligned with updated schemas and symbols.
- Hover displaying accurate docs.
- Diagnostic parity with the compiler.
- Rename and go-to-definition accuracy.
- Semantics preservation across formatting.
- Debugger compatibility with artifact source maps.
- LSP capability negotiation with older clients.

### 16.1. Editor Compatibility

Extensions specify minimum editor versions. Test activation, command registration, document sync, and protocol features.

### 16.2. Formatter Compatibility

New formatters may revise layout without altering semantics. Parse before and after formatting to compare ASTs or run conformance suites.

### 16.3. Language Server / Compiler Parity

When language servers embed separate compiler libraries, version drift causes IDEs to accept code that builds reject or vice versa. Test parity on shared corpora.

## 17. Testing Generated Artifacts and Documentation

Compilers and generators produce:

- Source code.
- Bytecode.
- Schemas.
- API references.
- Documentation sites.
- Workflow bundles.

Version tests verify:

- Outputs carry expected format versions.
- Generated code compiles on target toolchains.
- Cross-references and source maps are valid.
- Docs match current language-version semantics.
- Artifacts load on supported runtimes.
- Outputs are deterministic to promised bounds.

Golden-file tests work well when volatile metadata like timestamps or paths are normalized.

## 18. Query and Workflow Compatibility

DSL queries and workflows carry specialized semantics requiring regression coverage across versions.

### 18.1. Query Compatibility

Test:

- Null and missing-value behavior.
- Ordering and pagination.
- Aggregate semantics.
- Join cardinality.
- Numeric conversions.
- Timezones.
- Backend pushdowns.
- Authorization policies.
- Query plan correctness.

Identical queries on upgraded engines must preserve results per contract or document intended changes.

### 18.2. Workflow Compatibility

Test:

- Loading legacy workflow definitions.
- Which version running instances resume under.
- Event schema compatibility.
- Retry and timeout semantics.
- Activity API continuity.
- Compensation and replay semantics.

Long-running workflows often stay pinned to their launch definition version. Never apply new semantics to active instances automatically without migration policies.

## 19. Deployment and Runtime Upgrade Testing

Deployment tests confirm artifacts, runtimes, configurations, and schemas work together live.

Scenarios:

- Upgrading runtime while keeping legacy artifacts.
- Upgrading artifacts while keeping runtimes within support range.
- Rolling upgrades with coexisting old and new instances.
- Blue-green deployments.
- Application rollbacks after schema migrations.
- Worker restarts while workflows are paused.
- Restoring backups and resuming execution.

### 19.1. Expand-and-Contract Migrations

A safe schema upgrade flow:

1. Expand: add new fields/structures alongside legacy structures.
2. Deploy code reading both formats.
3. Migrate data.
4. Switch writers to the new format.
5. Confirm zero consumers use legacy structures.
6. Contract: drop legacy structures in a later release.

Test intermediate mixed states, not merely initial and final schemas.

### 19.2. Rolling Upgrades

During rolling upgrades, multiple runtime versions coexist. Verify events, messages, and artifacts emitted by new versions can be read by older workers.

## 20. Layered Test Strategy

Organize version testing into layers:

| Layer | Scope | Purpose |
|---|---|---|
| Unit | Type rules, parser rules, migration functions | Catch localized defects |
| Conformance | Semantic rules and expected behavior | Verify DSL contracts |
| Compatibility | Compiler/runtime/API matrices | Verify version combinations |
| Integration | Databases, connectors, plugins, build tools | Verify interoperability |
| End-to-end | Build, deploy, execute workflows/queries | Verify full flows |
| Upgrade/migration | Source, schema, and artifact upgrades | Verify upgrade paths |
| Performance regression | Latency, throughput, memory, build times | Catch regressions |
| Security regression | Dependencies, policies, artifact integrity | Prevent recurring flaws |

Low-level suites run on every change; broad matrices run on schedules or release candidates. Release gates select sufficient coverage for key risks.

## 21. Test Data and Versioned Fixtures

Label fixtures explicitly with versions:

~~~text
fixtures/
  language-v2/
  language-v3/
  artifact-format-v2/
  artifact-format-v3/
  schema-v4/
  schema-v5/
~~~

Each fixture needs metadata:

- Fixture creation version.
- Source compiler or runtime.
- Expected result.
- Migration path if applicable.
- Linked test cases.

Never regenerate all historical fixtures with a new compiler without archiving originals, or regression baselines vanish.

## 22. Test Matrices and CI Automation

A CI matrix validates compiler/runtime pairs:

~~~yaml
strategy:
  matrix:
    compiler: ["3.8", "4.2", "5.0"]
    runtime: ["4.8", "5.0", "6.0"]
~~~

Filter matrices by supported compatibility ranges rather than running invalid or unsupported combinations indiscriminately.

### 22.1. Fast Checks vs. Full Matrix

- Pull requests: unit tests, conformance subsets, corpus compilation, API checks.
- Nightly: full compatibility matrix, integration suites, performance regressions.
- Release candidates: migrations, deployments, security scans, end-to-end tests.

### 22.2. Fail-Fast

If a manifest demands compiler `4.2` while CI invokes `5.0`, fail immediately on mismatch rather than producing misleading test results.

### 22.3. Test Result Provenance

Tag test reports with compiler/runtime versions, lockfile hashes, platforms, and fixture revisions so pass results unambiguously map to released combinations.

## 23. Performance Compatibility

New versions can preserve correctness while degrading performance.

Metrics to compare:

- Parse/compile duration.
- Startup duration.
- Runtime latency p50/p95/p99.
- Throughput.
- CPU and memory footprint.
- GC pauses.
- Query rows/bytes scanned.
- Workflow queue wait times.
- Artifact sizes.

### 23.1. Baselines

Maintain versioned benchmarks on controlled workloads. Never compare numbers across dissimilar hardware to claim speedups or regressions.

### 23.2. Thresholds

Enforce regression budgets—for instance, p95 latency cannot exceed an agreed percentage on critical workloads, factoring in measurement variance and noise.

### 23.3. Never Trade Correctness for Speed

If an optimization accelerates execution by altering semantics, that constitutes a compatibility regression unless explicitly versioned and announced.

## 24. Security Compatibility

Version upgrades can shift authentication, authorization, serialization, or sandboxing.

Verify:

- Legacy policies enforce identical permissions.
- Default permissions do not widen silently.
- Artifact signatures verify properly.
- Tokens and credentials parse accurately.
- Deserializers reject unsafe formats.
- Sandboxes and resource limits stay enforced.
- New dependencies carry no known vulnerabilities.

Passing functional tests never implies compatibility if an upgrade inadvertently broadens access controls.

## 25. Testing Rollback and Recovery

Rollback tests prove systems revert cleanly to prior stable versions within supported bounds.

Key questions:

- Are older artifacts retained and verifiable?
- Can the older runtime read the active schema?
- Are active configs readable by older application code?
- Can running workflows continue uninterrupted?
- Are data migrations reversible?
- Do external side effects require compensation?

Remember: rolling back applications is not rolling back data—test both paths together.

## 26. Result Management and Triage

Classify version-test failures by root cause:

- Test infrastructure failure.
- Unsupported version combination.
- Expected breaking change.
- Unexpected source incompatibility.
- Semantic regression.
- Artifact/ABI incompatibility.
- Migration defect.
- Performance regression.
- Security regression.

Log every failure with:

- Versions and platform.
- Source fixture or artifact digest.
- Test case ID.
- Expected vs. actual outcomes.
- Relevant logs/traces.
- Impact severity.
- Owner and resolution decision.

Never ignore failures simply because a combination is uncommon. If published as supported, either fix the defect or update the support matrix transparently.

## 27. Common Version Testing Mistakes

### Testing Only the Latest Version

Users on older supported versions remain unprotected. Retain fixtures and matrices across the entire support window.

### Checking Compilation Alone

Source compiles while runtime behavior shifts. Add semantic regression and runtime execution suites.

### Skipping Legacy Artifacts

New runtimes fail loading previously shipped bundles. Keep artifact fixtures from every supported version.

### Testing Migrations Only on Toy Projects

Real-world imports, comments, and scale expose bugs hidden by tiny fixtures. Test sanitized production-scale corpora.

### Unconditionally Regenerating Golden Files

Baselines overwrite and regressions vanish silently. Inspect every diff and keep expected results versioned.

### Neglecting Intermediate States

Rolling upgrades and expand-and-contract fail mid-transition even when end states pass. Test intermediate states explicitly.

### Bloated Untargeted Matrices

CI wastes compute without raising real confidence. Scope matrices by support policy and risk.

### Omitting Versions from Test Reports

Teams cannot tell which compiler or runtime produced a green build. Record complete test provenance.

### Ignoring Performance and Security

Functional checks pass while latency spikes or permissions leak. Maintain performance and security regression suites.

## 28. Process for Testing a Version Upgrade

Follow a structured workflow:

1. **Review release notes and support matrix.** Identify breaking changes, deprecations, and version ranges.
2. **Lock the test toolchain.** Record compiler, runtime, plugins, dependencies, and platforms.
3. **Assemble the corpus.** Include representative source, artifacts, schemas, queries, and workflows.
4. **Run the baseline.** Record expected outputs and metrics on the old version.
5. **Run the new compiler/runtime.** Capture compilation, runtime, and diagnostic outcomes.
6. **Verify the compatibility matrix.** Execute supported and boundary combinations.
7. **Run migration tests.** Upgrade source, schemas, artifacts, and configurations.
8. **Verify plugins and tooling.** Test IDEs, language servers, formatters, and build integrations.
9. **Run performance/security regressions.** Compare latency, resource usage, and security policies.
10. **Test deployment and rollback.** Exercise intermediate rolling states and recovery paths.
11. **Triage discrepancies.** Distinguish expected shifts, regressions, and unsupported combinations.
12. **Update docs and support matrices.** Publish verified coverage and known limits.

## 29. End-to-End Example: Upgrading a DSL Compiler

A project currently runs compiler `4.2`, runtime `5.0`, language version `3`, and artifact format `3`, planning an upgrade to compiler `5.0`.

### 29.1. Preparation

- Read compiler `5.0` release notes.
- Confirm language version `3` remains supported.
- Confirm runtime `5.0` reads any updated artifact format.
- Gather source corpora and artifacts from the current release.

### 29.2. Testing

1. Compile the corpus with compiler `4.2` as baseline.
2. Compile the identical corpus with compiler `5.0` pinned to language version `3`.
3. Compare diagnostics, normalized IR, and generated artifacts.
4. Execute new artifacts on runtime `5.0`.
5. Execute old artifacts on newer runtimes where matrix promises support.
6. Run conformance tests covering null, numeric, scope, and evaluation-order semantics.
7. Run query and workflow integration suites.
8. Run deprecation migrations.
9. Measure compile times and runtime latency.
10. Rehearse staging deployment and rollback to older artifacts.

### 29.3. Illustrative Results

| Check | Outcome |
|---|---|
| Source compilation on language version 3 | Pass |
| Runtime loading artifact format 3 | Pass |
| Semantic conformance | Pass |
| Plugin API compatibility | Pass |
| Migration fixtures | 1 case requires manual edit |
| Compile time | +4% |
| Runtime p95 | No significant change |
| Rollback | Pass with current schema |

Numbers illustrate sample report output. Real upgrades must attach run IDs, environments, and artifact identities.

### 29.4. Release Decision

Because one migration case requires manual intervention, release notes and migration guides must document it explicitly. Never claim 100% automated migration when fixtures prove manual intervention is needed.

## 30. Conclusion

Version testing verifies that DSL compilers, runtimes, languages, artifacts, schemas, plugins, and tooling interoperate cleanly per support policy. It spans source compatibility, semantic regression, ABI and artifact compatibility, API/plugin compatibility, migration, deployment, performance, and security.

An effective strategy pairs compatibility matrices, versioned source/artifact corpora, conformance suites, golden/differential tests, and migration fixtures. CI must stamp every result with exact toolchain and environment provenance, while release workflows validate intermediate rollout states and rollback paths.

Integrating version testing into ongoing development and release pipelines catches breaking changes early, proves clear migration paths, and lets DSLs upgrade while protecting previously deployed programs and data.
