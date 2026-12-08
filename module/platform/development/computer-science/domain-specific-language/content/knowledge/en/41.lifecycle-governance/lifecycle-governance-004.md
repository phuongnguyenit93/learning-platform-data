# Change Assessment in the DSL Lifecycle

A DSL (*Domain-Specific Language*) does not remain static after release. Over time, the development team needs to add syntax, fix compiler bugs, adjust the type system, update built-in functions, upgrade the runtime, modify plugin APIs, or revise security policies. Every change can impact existing programs, integrated applications, and operational workflows.

**Change assessment** is the process of determining which components, users, programs, data, and processes a proposed change will impact; estimating risks; identifying necessary verification checks; and deciding how to release, migrate, or roll back. This is a critical activity in DSL lifecycle governance because a tiny change in the compiler can affect thousands of running programs.

For example, suppose a team wants to change integer division from truncating toward zero to floor division. In terms of code, the change might reside inside a single evaluator function. Yet in terms of the product, the result of expressions involving negative numbers will change, programs calculating quotas may reach different decisions, and dependent applications will need to re-verify their outputs.

A change assessment must answer: what the change is, why it is needed, who is affected, what the compatibility level is, what risks exist, what needs testing, how it will be released, and how to recover if outcomes fall short of expectations.

## 1. Why is change assessment necessary?

DSLs are frequently used to encode business rules, policies, or workflows. When semantics change, programs may still parse and compile successfully while producing different results. This means DSL changes can have deeper effects than an ordinary API change.

Change assessment helps:

- Identify affected consumers and programs.
- Detect breaking changes prior to release.
- Define the scope of regression and compatibility tests.
- Estimate operational and security risks.
- Plan migrations for source code or configurations.
- Choose an appropriate rollout strategy.
- Establish success and rollback criteria.
- Record decisions and approvers.
- Reduce incidents caused by uncommunicated changes.

If a team only reviews code diffs, indirect semantic shifts can be missed. For instance, upgrading a `Decimal` library could alter rounding behavior even though neither the DSL source nor the evaluator changed.

## 2. Distinguishing change request, change assessment, and change implementation

These activities are related, though not identical.

| Activity | Question | Output |
|---|---|---|
| Change request | What do we want to change and why? | Proposal with goals and rationale |
| Change assessment | What does the change affect and what are the risks? | Scope, classification, tests, and plan |
| Change implementation | How is the change executed? | Code, config, schema, or documentation |
| Change verification | How do we confirm the change is correct? | Test results and evidence |
| Change approval | Who authorizes the release? | Recorded decision with audit trail |
| Change rollout | How is the change put into use? | Deployment and monitoring |
| Change closure | Did the outcome meet the goals? | Conclusion, follow-ups, and records |

Change assessment takes place before or alongside implementation so the team understands the scope and prepares controls. The assessment can be updated if additional impacts emerge during implementation.

### Example

A request to add optional chaining might begin with a change request describing the syntax and purpose. Assessment identifies the grammar, AST, type checker, evaluator, compiler backend, language server, documentation, and compatibility impacts. Implementation adds the feature. Verification validates semantics. Approval and rollout deliver the feature into a supported release.

## 3. Types of changes in a DSL

Changes can be categorized by the affected component.

### Language syntax

- Adding keywords or operators.
- Altering grammar.
- Changing precedence or associativity.
- Adding literals or patterns.
- Removing legacy syntax.
- Changing identifier or comment rules.

### Language semantics

- Changing type conversions.
- Altering null behavior.
- Changing evaluation order.
- Altering numeric precision.
- Changing scope or name resolution.
- Modifying error handling.
- Changing collection or concurrency semantics.

### Compiler and runtime

- Fixing the parser or type checker.
- Adding optimizations.
- Changing bytecode or IR.
- Upgrading backends.
- Altering the memory model.
- Changing the scheduler or execution limits.
- Changing cache formats.

### API and extensions

- Adding or removing built-ins.
- Changing function signatures.
- Altering host function contracts.
- Modifying plugin APIs.
- Changing capability permissions.
- Modifying SDKs or generated code.

### Tooling and operations

- CLI commands.
- Language server behavior.
- Formatter output.
- Build plugins.
- Configuration schemas.
- Package layouts.
- Deployment models.
- Monitoring and auditing.

### Policy and security

- Default permissions.
- Sandbox restrictions.
- Resource limits.
- Authentication requirements.
- Tenant isolation.
- Signing and artifact verification.

A single change request can affect multiple categories simultaneously. For example, adding a new operator impacts grammar, AST, type system, interpreter, compiler, formatter, language server, and documentation.

## 4. Defining change scope and objectives

The first step is accurately describing the current state and the desired state.

A change request should include:

- Change ID or name.
- Proposer and accountable owner.
- Problem to solve.
- Desired outcome.
- Components expected to change.
- Affected users or systems.
- Scope boundaries.
- Acceptance criteria.
- Target timeframe or release.

Avoid vague descriptions like "improve compiler" or "make runtime faster." State a concrete goal: "reduce compilation time for modules with over 10,000 declarations without changing diagnostics or generated outputs."

### In scope and out of scope

Explicitly stating what is allowed to change and what is excluded prevents unexpected scope creep. For example, a parser fix may not require changing language semantics or runtime APIs.

### Success criteria

Success criteria should be measurable or verifiable:

- Sample programs parse correctly.
- Diagnostics preserve source ranges.
- Compiler and interpreter produce identical results.
- No breaking API changes.
- Compilation time decreases per defined benchmark.
- Resource budgets are not exceeded.
- Migration tools handle all listed legacy syntax forms.

## 5. Analyzing the dependency graph

A change often propagates across many components. A dependency graph helps identify directly and indirectly impacted components.

Example when adding an operator:

```mermaid
flowchart TD
    A["Grammar"] --> B["AST node"]
    B --> C["Semantic analysis"]
    C --> D["Interpreter"]
    C --> E["Compiler IR"]
    E --> F["Backend"]
    A --> G["Formatter"]
    A --> H["Language Server"]
    D --> I["Runtime tests"]
    F --> J["Generated artifact tests"]
    G --> K["Formatting tests"]
    H --> L["Editor tests"]
    M["Documentation"] --> N["Examples"]
```

The assessment must examine:

- Which components read or produce the altered data?
- Which interfaces depend on that contract?
- Which artifacts need regeneration?
- Are caches or persisted representations affected?
- Which plugins or SDKs need updates?
- Which consumers rely on current behavior?
- Do external dependencies need upgrading?

Do not look only at direct dependencies. A change to the AST can affect the compiler, debugger, formatter, and serialized caches several steps downstream.

## 6. Analyzing affected consumers and users

DSL consumers can include:

- DSL program authors.
- Applications embedding the runtime.
- Services invoking the compiler API.
- Plugin developers.
- Compiler service operators.
- Build and deployment pipelines.
- Tooling such as IDEs, formatters, or language servers.
- Systems storing program revisions and compiled artifacts.

Determine which consumers use the altered API or behavior. A built-in function might only be used in one module, whereas changing null semantics could impact nearly all programs.

### Usage inventory

Telemetry, source scanning, or static analysis can estimate usage:

- How many programs invoke the changed symbol?
- Which versions are deployed?
- Which tenants or services depend on it?
- Are any production programs using deprecated syntax?
- Do any plugins depend on the old API?

Telemetry must respect privacy and avoid recording source code or sensitive data unnecessarily.

### Unknown consumers

Consumers are not always fully known, particularly for public SDKs or plugins. When full identification is impossible, the assessment should note the uncertainty and choose a more cautious rollout.

## 7. Compatibility assessment

Compatibility analysis determines whether existing consumers continue functioning with the new version.

Types of compatibility:

- **Source compatibility:** legacy DSL source still parses and compiles.
- **Semantic compatibility:** legacy source still produces the same results and side effects.
- **Binary compatibility:** legacy compiled artifacts still run on the new runtime.
- **API compatibility:** legacy host integrations or plugin APIs still work.
- **Data compatibility:** persisted programs, ASTs, or cache formats remain readable.
- **Operational compatibility:** resource, config, and deployment assumptions still hold.

A change can be compatible at one layer while breaking another. For instance, the compiler may still accept legacy source, yet the new runtime rejects a host function due to security policy.

### Compatibility matrix

| Change | Source | Semantics | Binary/API | Data |
|---|---|---|---|---|
| Add new built-in | Usually preserved | Preserved | May add API | Unchanged |
| Change operator precedence | May still parse | Potentially breaking | May preserve ABI | May affect artifacts |
| Remove built-in | Breaking if used | N/A for old source | Potentially breaking | May affect programs |
| Change cache format | Preserved | Can preserve | Not necessarily | Needs migration/invalidation |
| Tighten capability | Preserved | May alter behavior | Potentially breaking | Policy metadata needs updates |

## 8. Breaking change classification and risk levels

Not every change requires the same review rigor.

Classifications may include:

- **Patch-level compatible:** bug fix or improvement that does not change committed contracts.
- **Feature-compatible:** adds new capabilities without requiring existing consumers to change.
- **Potentially breaking:** certain programs or configurations might experience behavioral changes.
- **Breaking:** consumers must update source, APIs, or data.
- **Security-critical:** change required to remediate a vulnerability or restrict privileges.
- **Operationally significant:** change impacting performance, resources, or deployment.

Risk should evaluate both likelihood and impact severity. A rare edge case that can corrupt financial decisions still warrants high scrutiny.

### Risk dimensions

- Consumer reach.
- Severity if wrong.
- Detectability before production.
- Rollback feasibility.
- Dependency uncertainty.
- Migration complexity.
- Reproducibility and observability.
- Privileges and sensitive data involved.

Do not treat a numeric risk score as objective proof if the scoring methodology is unclear. When using scores, record criteria, assessors, and assumptions.

## 9. Assessing grammar changes

Grammar changes can impact the parser, error recovery, formatter, syntax highlighting, and source mappings.

Evaluate:

- Does a new token conflict with existing identifiers?
- Does the grammar introduce new ambiguities?
- Do precedence and associativity change?
- Does error recovery change?
- Are comment or whitespace rules affected?
- Do the language server and formatter support it?
- Can older parsers read the new source?
- Is a new language version required?

### Example: adding a keyword

If adding the keyword `match`, an older program may already use `match` as an identifier. The assessment must decide whether the keyword is reserved or contextual, and whether migration exists for legacy variable names.

### Parser compatibility

A new parser might parse legacy source into a different structure even though both are valid. Therefore, checking acceptance alone is insufficient; AST shape and semantics must be verified.

## 10. Assessing type system and semantic changes

Changes to the type checker or evaluator can have broad effects without altering syntax.

Examples:

- Changing implicit conversions.
- Altering type inference.
- Tightening generic bounds.
- Modifying nullability.
- Changing equality rules.
- Altering overflow behavior.
- Changing short-circuiting.
- Changing evaluation order.
- Modifying `Decimal` rounding.

Determine which programs might produce different results or transition from valid to invalid.

### Static analysis before migration

Source code can be scanned for affected patterns. For instance, when changing implicit conversions, the compiler can emit warnings for expressions relying on the old conversion.

### Differential evaluation

Run representative programs and inputs on both old and new runtimes, then compare results, errors, and side effects. Divergences must be classified as intentional changes or regressions.

## 11. Assessing built-in and host function changes

Built-in functions form part of the DSL's public surface. Changing signatures or semantics can impact programs and plugins.

Assess:

- Names and overloads.
- Argument counts and types.
- Default values.
- Return types.
- Nullability.
- Exception behavior.
- Side effects.
- Permissions/capabilities.
- Performance and resource consumption.
- Deprecation and replacement.

If a host function has side effects, inspect retries, idempotency, and transaction boundaries. A change to timeouts or error mapping can also impact workflows even if the signature stays identical.

## 12. Assessing compiler, runtime, and bytecode compatibility

The compiler and runtime may be released independently. A compiled artifact can depend on bytecode format, runtime APIs, or the built-in registry.

The assessment must determine:

- Which compiler version produced the artifact?
- Does the new runtime read old artifacts?
- Is source recompilation required?
- Does the bytecode schema change?
- Can caches or persisted IR be reused?
- Are migrations or version adapters available?
- Are plugin binaries compatible?

If bytecode format changes, a reader for older formats may be needed during a transition period, or a recompilation tool must be provided.

### Runtime support matrix

A support matrix helps users identify valid compiler/runtime combinations.

| Compiler | Language version | Minimum runtime | Status |
|---|---|---|---|
| 5.0 | 2.3, 2.4 | 3.5 | Supported |
| 5.1 | 2.4, 2.5 | 3.8 | Supported |
| 4.8 | 2.2, 2.3 | 3.2 | Legacy |

The example merely illustrates formatting. Real projects must publish verified versions.

## 13. Assessing data and schema migrations

DSL programs may be stored in databases, repositories, or registries. Compiled artifacts, AST caches, and metadata may also be persisted.

Schema changes must examine:

- Can old records still be read?
- Do new fields have defaults?
- Must deleted fields be retained for compatibility?
- Can the schema be rolled back?
- Does migration risk data loss?
- Is dual-read or dual-write required?
- Must old caches be invalidated?
- Do backups and restores remain compatible?

### Expand-and-contract

A safe migration approach splits work into steps:

1. Expand the schema to support both old and new formats.
2. Deploy readers compatible with both.
3. Switch writers to the new format.
4. Migrate legacy data.
5. Confirm no consumers rely on the old format.
6. Remove old fields or readers in a subsequent release.

Do not change schemas and reader/writer code simultaneously if multiple instances run different versions without a compatibility plan.

## 14. Assessing security and privacy impact

A change can expand or narrow DSL privileges.

Questions:

- Does it add built-ins that access data?
- Does it open filesystem, network, or reflection access?
- Do new capabilities enforce resource limits?
- Is tenant isolation preserved?
- Could logs or diagnostics leak sensitive data?
- Does the sandbox change?
- Do plugins gain additional permissions?
- Could secrets enter caches or artifacts?
- Are new audit events needed?

Security improvements sometimes introduce breaking changes. For instance, a new runtime may reject functions lacking granted capabilities. The assessment must identify which programs will be blocked and how to grant appropriate least privileges.

## 15. Assessing performance and resource impact

A semantic change may be functionally correct yet increase compilation or execution time.

Assess:

- Compile time.
- Runtime latency.
- Throughput.
- Memory usage.
- Allocation rate.
- Cache hit rate.
- Number of host function calls.
- Database/network calls.
- Bytecode or artifact size.
- Concurrency and queueing.

### Benchmark baseline

Before changing code, capture a baseline on representative workloads. After implementation, run the same benchmark in the same environment to compare.

Benchmarks should record hardware, runtime version, input size, warmup, iteration count, and measurement method. Never draw conclusions from a single run or an unstable machine.

### Resource budget

If a change adds a feature capable of producing larger ASTs or bytecode, inspect memory limits and instruction budgets. New features can open denial-of-service vectors against untrusted inputs.

## 16. Checking dependency and toolchain impact

Changes may bring in new dependencies or upgrade parser generators, compiler backends, serializers, or build plugins.

The assessment must review:

- Direct and transitive dependencies.
- Licenses.
- Security advisories.
- Toolchain versions.
- Binary compatibility.
- Build reproducibility.
- Cache keys and invalidation.
- Container images.
- SBOM and provenance.
- Plugin permissions.

Upgrading a parser generator can cause large diffs in generated code even when the grammar is unchanged. Inspect diffs, compiler compatibility, and artifact reproducibility.

## 17. Selecting tests based on impact

The test plan should be derived from the impact analysis.

Common test groups:

- Parser and grammar tests.
- Type checker and static semantic tests.
- Interpreter/evaluator tests.
- Compiler backend tests.
- Differential tests between old and new versions.
- Contract tests for host APIs.
- Plugin compatibility tests.
- Serialization and data migration tests.
- Security tests.
- Performance benchmarks.
- End-to-end workflow tests.
- Rollback and recovery tests.

### Regression scope

If operator precedence changes, tests must cover AST and evaluation. If cache format changes, tests must cover restore, invalidation, and fallback. If capabilities change, tests must check allowed and denied calls per tenant.

Not every change needs the exact same full test suite. However, the assessment must justify why the selected test groups sufficiently control risk.

## 18. Migration strategy

When changes are incompatible, select a transition approach.

Strategies include:

- **Source migration:** updating DSL source to new syntax.
- **Automated codemod:** reviewable source transformation tools.
- **Compatibility mode:** runtime temporarily supports legacy semantics.
- **Dual-version support:** running two language/runtime versions side by side.
- **Data migration:** converting persisted programs or artifacts.
- **Adapter layer:** mapping old APIs to new APIs.
- **Deprecation window:** warning before removal.

### Automated migration

Codemods must provide:

- Input language version.
- Output language version.
- Transformation rules.
- Source mappings.
- Dry-run diffs.
- Diagnostics for cases that cannot be converted automatically.
- Idempotency so repeated runs do not corrupt source.

Do not auto-migrate every program if the transformation cannot guarantee semantic equivalence. Ambiguous cases require manual review.

## 19. Rollout strategy

Changes can be deployed across multiple stages.

### Big-bang rollout

All consumers move to the new version at once. Simple as a final state, yet high risk if the system is large or rollback is difficult.

### Phased rollout

Roll out by tenant group, service, region, or traffic percentage. Monitor errors and metrics between phases.

### Canary

A small cohort of consumers runs the new version first. If metrics and behavior meet criteria, expand gradually.

### Shadow evaluation

Run programs on the new version in parallel without using new outputs to trigger side effects. Compare results against the current version.

Shadow evaluation is especially valuable for semantic changes, though calling host functions with side effects twice must be avoided. Use snapshots, fakes, or read-only capabilities.

## 20. Feature flags and compatibility switches

Feature flags allow enabling changes per tenant, program, or environment.

Example:

```text
runtime:
  languageVersion: "2.5"
  features:
    newDecimalRounding: true
    strictNullChecks: false
```

Flags need:

- Owner.
- Default value.
- Scope.
- Toggle timeline.
- Metrics.
- Expiry or removal plan.
- Compatibility rules.

Do not accumulate flags indefinitely. Each flag multiplies behavioral combinations requiring testing. Once migration completes, remove flags and old code as planned.

## 21. Rollback and recovery plan

Rollback must be designed before release, rather than figuring out how to revert only after an incident occurs.

The assessment should answer:

- Can we revert to the previous compiler/runtime version?
- Are old artifacts still stored?
- Are schema migrations reversible?
- Which program revisions have been converted?
- Are there irreversible side effects?
- Is compensation needed?
- Who holds rollback authority?
- What is the target recovery time?

If data changes are irreversible, backups, forward-fixes, or compensating migrations may be needed instead of a simple rollback.

### Rollback triggers

Define triggering conditions:

- Error rate exceeds threshold.
- Result mismatch exceeds limit.
- Significant latency spike.
- Crashes or resource exhaustion.
- Security policy bypassed.
- Unexpected tenant impact.

Triggers should be measurable and tied to an authorized decision maker.

## 22. Approval and change governance

Not every change needs the same level of approval. A documentation typo differs from changing permissions or bytecode formats.

Tiers may include:

- Routine change: reviewed via standard development workflow.
- Compatibility-sensitive: requires reviewers who understand language/runtime contracts.
- Security-sensitive: requires the security owner or delegate.
- Data migration: requires the data owner and recovery plan.
- Production rollout: requires the operational owner.

Change records should store:

- Description and rationale.
- Impact assessment.
- Risks and assumptions.
- Test evidence.
- Migration/rollback plan.
- Reviewers and approvers.
- Release and deployment timestamp.
- Post-rollout outcomes.

Approval should rest on evidence and policy rather than being a checkbox formality.

## 23. Communication and change documentation

Users must know about changes before being impacted.

Channels may include:

- Changelog.
- Release notes.
- Migration guide.
- API reference.
- Deprecation warnings.
- In-product notifications.
- Developer portal.
- Subscription emails or notices.
- Support bulletins.

Communications should state the version, effective date, affected consumers, and required actions. Semantic or security-default changes require more prominent communication than internal changes.

## 24. Post-deployment monitoring

After rollout, confirm the change achieved its goal without unintended consequences.

Monitor:

- Error and diagnostic rates.
- Parse/compile success.
- Runtime result distribution.
- Latency and throughput.
- Memory and resource usage.
- Host function denials.
- Plugin failures.
- Cache misses or invalidations.
- Migration completion.
- Rollback or compatibility flag usage.
- Support tickets and user feedback.

For semantic changes, monitor output mismatch rates between old and new runtimes on appropriate samples. Data must be scoped and protected under privacy policy.

### Closing the change

After an observation period, the change owner records:

- Whether goals were met.
- Incidents encountered.
- Whether rollback was necessary.
- Remaining migration backlog.
- Follow-up actions.
- Whether docs and changelogs are updated.

## 25. Sample change assessment record

A record can follow this structure:

```yaml
changeId: DSL-CHG-042
title: Change Integer division semantics
owner: language-runtime-team
reason: Align division behavior with documented language contract
components:
  - evaluator
  - compiler-backend
  - language-reference
compatibility:
  source: compatible
  semantic: potentially-breaking
  binary: compatible
  data: no-change
risk:
  level: high
  rationale: Negative integer expressions may produce different results
tests:
  - evaluator-boundary-tests
  - interpreter-compiler-differential
  - production-program-scan
migration:
  required: true
  guide: docs/migrations/integer-division.md
rollout:
  strategy: canary
rollback:
  trigger: result-mismatch-rate-above-threshold
approval:
  required: language-owner
```

This is a conceptual template. Organizations can add fields matching their workflows, while maintaining a single authoritative source and tracking the assessment's change history.

## 26. End-to-end example: changing Decimal semantics

Suppose the current runtime uses half-up rounding in certain Decimal operations, whereas the new specification mandates half-even.

### Change request

The goal is unifying rounding across the interpreter, compiler backend, and serialization.

### Impact analysis

Involved components:

- Decimal evaluator.
- Constant folding.
- Compiler backend.
- Built-in rounding functions.
- Serializer.
- Documentation and examples.
- Programs calculating prices, taxes, and rates.
- Host integrations receiving Decimal outputs.

### Compatibility assessment

Source may still compile, but certain outputs change on tie values. This is a potentially-breaking semantic change.

### Test plan

- Unit tests for tie values.
- Boundary and negative values.
- Interpreter/compiler parity.
- Constant-folding on/off.
- Serialization round-trip.
- Golden tests for pricing programs.
- Scan of production programs using Decimal division or rounding.

### Rollout

- Release preview runtime.
- Run shadow evaluation on a representative snapshot.
- Compare results and list affected programs.
- Publish migration guide.
- Enable via canary.
- Monitor mismatch and error rates.

### Rollback

If mismatches exceed thresholds or business outcomes are unacceptable, switch consumers back to the old runtime or toggle the feature flag per policy. Legacy program revisions and artifacts must be preserved for recovery.

This example shows how a change in a single arithmetic operation requires multi-layer assessment rather than inspecting just one evaluator file.

## 27. Common pitfalls in change assessment

**Looking only at the code diff.** Impacts can ripple across compiler, runtime, plugins, and consumers. Use dependency graphs and usage inventories.

**Treating every bug fix as a harmless patch.** Fixing buggy behavior can change outputs. Evaluate semantics and active programs.

**Confusing source and semantic compatibility.** Compiling cleanly does not mean results remain identical. Verify both.

**Ignoring persisted artifacts.** Bytecode, caches, or program metadata may become unreadable after an upgrade. Build a compatibility matrix and migration plan.

**Failing to identify consumers.** A public API may be used outside the development team. Acknowledge unknown consumers and roll out cautiously.

**Not deriving tests from risk.** Generic test runs can miss critical impacts. Derive test plans from impact analysis.

**No rollback triggers.** When an incident hits, the team does not know when to halt rollout. Define measurable thresholds prior to release.

**Shadow runs causing side effects.** Running two runtimes could send duplicate messages or write duplicate records. Use read-only capabilities and snapshots.

**Feature flags without expiration.** Behavioral combinations multiply and complicate testing. Assign owners and removal deadlines.

**Unreviewed automated migrations.** Codemods can alter semantics. Provide dry-run diffs and verify outcomes.

**Rubber-stamp approvals.** Approvers lack evidence to evaluate changes. Attach test results, risks, and rollback plans to the change record.

**No post-rollout monitoring.** Defects may surface only under real workloads. Monitor metrics and user feedback in phases.

## 28. Change assessment process for a DSL

Follow this sequence:

1. Record the change request with goals, rationale, and success criteria.
2. Classify the change by language, compiler, runtime, API, data, security, or operations.
3. Define in-scope and out-of-scope boundaries.
4. Build the dependency graph and consumer inventory.
5. Determine source, semantic, binary, API, data, and operational compatibility.
6. Analyze breaking changes and risk dimensions.
7. Assess security, privacy, performance, and dependency impacts.
8. Create a risk- and scope-based test plan.
9. Define migration, deprecation, or compatibility strategies.
10. Select a rollout strategy and feature flags if needed.
11. Establish rollback triggers and recovery plans.
12. Record approvals, owners, and evidence.
13. Update changelogs, release notes, and migration documentation.
14. Monitor post-rollout and validate success criteria.
15. Close the change record and track follow-up actions.

## 29. Self-check questions

1. What is change assessment, and how does it differ from implementation or verification?
2. Why does a DSL require a dedicated change assessment for semantics?
3. Which components can be impacted when adding an operator?
4. How do dependency graphs and usage inventories help define scope?
5. How do source, semantic, binary, API, and data compatibility differ?
6. Why can a bug fix introduce breaking behavior?
7. Which factors must be checked in a grammar change assessment?
8. How can type system and evaluator changes impact existing programs?
9. When runtime or bytecode changes, how should a compatibility matrix be constructed?
10. How can schema migration apply expand-and-contract?
11. How should a security impact assessment evaluate capabilities and tenant isolation?
12. How should performance baselines be established and compared?
13. How should a test plan be derived from impact analysis?
14. What guarantees does an automated codemod require?
15. How do canary, phased rollout, and shadow evaluation differ?
16. Why must shadow evaluation avoid side effects?
17. How should rollback triggers be defined prior to release?
18. What approvals and evidence should a change record preserve?
19. How do you monitor a semantic change after deployment?
20. Draft an assessment for changing the DSL's null semantics, covering consumers, compatibility, tests, migration, rollout, and rollback.

Change assessment helps teams understand the impact of a technical decision before it reaches production. When scope, compatibility, risks, tests, migration, rollout, and rollback are clearly defined, a DSL can evolve across many versions while remaining controlled and traceable.
