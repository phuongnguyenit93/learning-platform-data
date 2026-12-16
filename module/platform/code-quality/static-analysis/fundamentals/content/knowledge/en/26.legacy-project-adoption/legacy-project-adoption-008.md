# Reviewing Policies When Upgrading Tools, JDKs, or Frameworks

## 1. Why Can Version Upgrades Change Analysis Policies?

A long-lived Java project has used the same static analysis rules for years. CI runs steadily, a baseline exists, and teams are accustomed to alert levels. When upgrading the analyzer, JDK, or framework, teams may see new warnings appear despite unchanged application commits; old warnings vanish or move; rule IDs, severities, or fingerprints change; an API or annotation gets interpreted differently; newer bytecode goes unsupported by an older analyzer; or scan duration spikes and causes CI timeouts.

Treating this as merely bumping a version number risks accidentally disabling critical rules, invalidating baselines, or blocking developers with floods of unclassified warnings.

The lesson **"Reviewing Policies When Upgrading Tools, JDKs, or Frameworks"** belongs to the **Legacy Project Adoption** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module helps learners understand static analysis of Java source and bytecode, CFGs, data flow, abstract interpretation, bug-detection rules, and security risks, how to read alerts/false positives, and how to integrate analyzers into IDEs, builds, and CI. This lesson focuses on **keeping quality and security policies consistent across a legacy codebase when analysis platforms or runtime environments change**.

After this lesson, learners will be able to:

1. Distinguish **analysis policy** from the specific configuration of a tool version.
2. Inventory current rulesets, severities, baselines, suppressions, exclusions, quality gates, and build scope.
3. Assess the separate impacts of upgrading analyzers, JDK/compilers, and frameworks/dependencies.
4. Spot changes in rule IDs, default profiles, semantics, source/sink models, bytecode support, and fingerprints.
5. Design controlled comparisons to separate code-change effects from tool/platform-change effects.
6. Migrate baselines and suppressions under control while retaining history and exception rationale.
7. Execute a staged rollout: pilot, shadow runs, triage, new-code gates, and gradual expansion.
8. Verify outcomes via fixtures, regression tests, scan completion, and migration reports.

## 2. Policy and Configuration Are Two Distinct Layers

**Policy** states what the organization wants to protect and how much risk it accepts. **Configuration** expresses that policy via rules, profiles, severity levels, exclusions, and build invocations.

Example policy:

```text
Objectives:
  - Do not ship verified SQL injection into releases.
  - Detect null dereferences likely to cause production failures.
  - Introduce no new resource leaks.
  - Keep feedback fast enough for developers to act inside pull requests.

Scope:
  - Project-owned Java code.
  - Production modules and application entry points.

Exceptions:
  - Must have owner, rationale, scope, and review date.
```

One analyzer version may represent a policy with different rule IDs than an earlier version. Therefore, **never let profile names or lists of rule IDs constitute your entire policy**. Record intent at the category, risk, scope, and desired-behavior levels; then map to each version's configuration.

| Policy Component | Question to Answer |
|---|---|
| Objectives | Which defect/security risk classes need control? |
| Scope | Which modules, source sets, generated code, and dependencies belong in scope? |
| Rules | Which rules/categories are mandatory, recommended, or advisory? |
| Severity | Which impact levels must block, warn, or be triaged? |
| Confidence | How strong must evidence be to fail a gate? |
| Baseline | How is legacy debt tracked and bounded? |
| Suppression | Who can exempt, within what scope, and for how long? |
| Gate | Which conditions fail, warn, or mark a build incomplete? |
| Review | Who owns rules, models, exceptions, and review schedules? |
| Evidence | Which reports, versions, classpaths, and scan statuses must be saved? |

## 3. Four Change Types to Distinguish

When an upgrade touches multiple layers, classify:

1. **Analyzer/tool change:** engine, plugin, ruleset, parser, default profile, report format.
2. **JDK/compiler change:** analyzer runtime, source language level, compiler, target bytecode, APIs, and annotations.
3. **Framework/dependency change:** APIs, annotations, proxies/DI, lifecycles, source/sink/sanitizer models.
4. **Application code change:** logic, contracts, call graphs, heap effects, and module structure.

One pull request can alter all four. Without separating them, teams struggle to tell whether new alerts come from code bugs, new rules, new models, or new environments.

### Do Not Conflate the Analyzer-Running JDK with the Target JDK

A tool may run on one JDK while analyzing source/bytecode compiled for a different target, depending on tool support. When upgrading JDKs, state explicitly:

- JDK running Maven/Gradle/analyzer.
- Compiler/toolchain JDK.
- Java language level and corresponding **--release** or source/target flags.
- Generated bytecode/classfile version.
- JDK/APIs used to resolve symbols.

Saying "upgraded to Java 21" does not reveal whether the analyzer parses Java 21 source, reads which classfile version, or resolves APIs against which JDK.

## 4. Inventorying the Current State Before Upgrading

Do not start by turning on a new profile and comparing warning counts. First record the old state:

```text
Project / repository:
Baseline commit:
Analyzer engine and plugin versions:
JDK running the build:
Compiler toolchain / --release:
Framework and dependency versions:
Enabled rule IDs / profiles:
Required policy categories:
Severity and confidence mapping:
Suppressions and exclusions:
Baseline reference:
Modules / source sets / generated code:
Classpath and module path:
CI tasks and completion status:
Raw reports and timestamps:
```

This is a **sample inventory**, not a mandatory tool format. If a field is unknown, record **unknown** or **not recorded**. Never guess versions or scopes from filenames.

### Collecting What Actually Runs

Inspect:

- Plugin/versions in POM or Gradle build scripts.
- Effective Maven POM and active profiles.
- Gradle task graph and resolved dependencies.
- Analyzer config files actually read by the build.
- Server/dashboard rule profiles if applicable.
- Commands/flags passed by CI.
- Influencing environment variables and toolchains.
- Raw reports from the latest completed scan.

A config file in the repository may not be what actually runs if CI overrides it with profiles, config stores, or command-line options.

## 5. Locking Down a Reproducible Baseline

A baseline is the reference point separating old debt from new changes. Before upgrading, record:

1. Specific commit.
2. Specific tool/plugin versions.
3. JDK, compiler target, and dependency graph.
4. Ruleset/profile, severities, and exclusions.
5. Module/source-set scope.
6. Completed scan status.
7. Raw reports and triaged records if available.
8. Lists of suppressions/accepted risks and owners.

**Never use a report from a failed or module-missing scan as a complete baseline.** If the old scan lacked complete data, mark the baseline partial and note what needs re-scanning.

### Baselines Are Not Suppressions

- **Baseline:** snapshot of findings existing at a commit/tool configuration.
- **Suppression:** directive or config excluding a finding/rule from results within a specific scope.
- **Accepted risk:** decision with an accountable person accepting a risk temporarily or conditionally.

These three concepts relate yet do not replace each other. Deleting a finding from a baseline does not fix code; adding a suppression does not prove a finding is a false positive.

## 6. Reading Changes When Upgrading Analyzers

An upgrade can change:

- Parsers and support for new syntax/classfiles.
- Rules added, removed, renamed, or split into multiple rules.
- Old rules changing logic, thresholds, or default severities.
- Type inference, nullness contracts, and interprocedural summaries.
- Framework/library models.
- Fingerprint and source-location calculation.
- Report schemas, SARIF output, or integration APIs.
- Cache schemas, task behavior, and performance.

| Item | Question |
|---|---|
| Added rules | Do new rules fit policy and need immediate gating? |
| Removed/renamed rules | Were any mandatory rules dropped or renamed? |
| Changed semantics | Did rules alter detection methods or assumptions? |
| Severity defaults | Did levels shift without editing configs? |
| Suppression syntax | Are old annotations/comments/configs still recognized? |
| Baseline fingerprints | Can old/new findings still be matched stably? |
| Input support | Which JDKs, bytecodes, annotations, frameworks gained support? |
| Output format | Can adapters/dashboards parse the new reports? |
| Performance | Did runtime, memory, timeouts, or caches change? |

Release notes are vital, yet do not replace testing on the real codebase. A new rule may add value in one module and noise in another.

## 7. Changes to Rule IDs and Profiles

Rule IDs may be:

- Preserved while semantics change.
- Renamed or re-namespaced.
- Split from one broad rule into several specialized rules.
- Merged from several old rules.
- Moved from the default profile to an optional profile.
- Changed in severity level or deprecation status.

Old baselines/suppressions keyed on old rule IDs may stop matching new rules.

### Building a Migration Mapping Table

| Old Rule/Category | New Rule/Category | Relationship | Action |
|---|---|---|---|
| Legacy null check | Null dereference rule A | Partially equivalent | Inspect findings and suppressions |
| Generic SQL rule | SQL construction + taint rule | One-to-many | Re-triage sources/sinks and baseline |
| Old resource rule | Resource ownership rule | Semantics changed | Run fixtures and review false positives |
| Deprecated API rule | New rule in same category | Replacement | Update policy mapping |
| Removed rule | No replacement | Potential coverage loss | Assess gap and compensating control |

Names in the table are **fictional labels**. In real work, pull IDs from release/tool inventories. Never map rules merely because two names sound similar.

### Do Not Blindly Migrate Suppressions One-to-One

A suppression for an old rule can silence multiple new rules if annotation scope is overly broad. Conversely, old suppressions might fail to apply to new rules and flood warnings. Check every mapping for:

- Same property/risk or not.
- Same source/sink and scope or not.
- Whether new rules add cases the old suppression must not hide.
- Whether suppression scope is method/class/package or entire module.
- Whether the suppression can be replaced by a code fix or tighter model.

## 8. Upgrading JDKs: Reviewing Source, Compiler, and Bytecode

JDK upgrades affect multiple layers:

### Java Language

- New syntax breaks old parsers or gets skipped.
- Pattern matching, records, sealed types, switch expressions, or new syntax can alter CFG/ASTs.
- Generic inference and overload resolution depend on compiler/language levels.
- Annotation processing may generate different sources.

### Compiler and Bytecode

- Classfile version changes.
- Compilers emit different bytecode even for nearly identical source.
- Synthetic/bridge methods, lambdas, and line tables can change.
- Older bytecode analyzers may fail to understand newer classfiles.

### APIs and Runtime

- New JDK APIs can shift overloads, contracts, and resource behavior.
- Deprecated/removed APIs affect API-misuse rules.
- Nullness annotations or contracts from libraries/JDKs may be interpreted differently.

### Questions to Answer

1. Can the analyzer run on the new JDK?
2. Does the analyzer understand the project's source level and bytecode target?
3. Do compiler and analyzer share the same dependency resolution?
4. Do test fixtures represent new syntax?
5. Are new warnings coming solely from compiler lints or annotation processors?
6. Do rules relying on JDK API models need updates?

## 9. Upgrading Frameworks: Models and Contracts Can Change

Frameworks provide more than methods. They define **entry points, lifecycles, dependency injection, proxies, callbacks, annotations, and data flows** that analyzers must model.

For example, when upgrading Spring/Jakarta or other frameworks:

- Annotations marking controllers/routes change packages or semantics.
- DI/proxies create new call paths.
- Lifecycle callbacks and exception handling shift.
- Validation/binding transfers request data into domain objects differently.
- ORM/JDBC abstractions relocate query execution.
- Security filters/interceptors shift authorization placement.
- New APIs enter source/sink/sanitizer models.

### Reviewing Along Data Flows

```text
HTTP source
   |
   v
Request binding / validation
   |
   v
Controller / handler
   |
   v
Service / domain transformation
   |
   v
Repository / SQL sink
```

When frameworks change, verify:

- Does the analyzer still recognize entry points?
- Do source models capture request/header/path/body data properly?
- Is validation/encoding modeled accurately for the specific sink?
- Do sink models cover the actual APIs used by the new version?
- Do authorization checks remain on every protected path?
- Do proxies/reflection alter the call graph?

Never assume a method named **sanitize** is a sanitizer. Semantics must be verified per sink type and framework version.

## 10. Dependency Upgrades Can Change Results Even When APIs Stay Identical

A library preserves a method signature while changing its body:

```java
// Old version: returns a non-null default value.
static String displayName(String input) {
    return input == null ? "guest" : input;
}
```

```java
// New version: forwards null.
static String displayName(String input) {
    return input;
}
```

Caller source is unchanged yet the callee's nullness summary changed. An analyzer using models or dependency bytecode may report a new warning. Thus, **a stable API signature does not guarantee a stable behavioral summary**.

Dependency updates require checking:

- Version and checksum/artifact identity.
- Public APIs and annotations.
- Bodies/bytecode of key methods.
- Transitive dependencies and classpath order.
- Framework models and analyzer library models.
- Source/sink/sanitizer behavior.
- Compatibility notes per organizational process.

## 11. Four-Run Comparison Matrix to Isolate Causes

A helpful technique is a 2 × 2 matrix:

| Run | Code | Analysis Stack |
|---|---|---|
| A | Old commit | Old analyzer/JDK/framework |
| B | Old commit | New analyzer/JDK/framework |
| C | New commit | Old analyzer/JDK/framework |
| D | New commit | New analyzer/JDK/framework |

Interpretation:

- **A -> B:** changes due to tool/platform on identical code.
- **A -> C:** changes due to code on identical analysis stack.
- **B -> D:** impact of new code under the new stack.
- **C -> D:** impact of the new stack on new code.

If you run only A and D, new warnings can originate from any dimension. The matrix separates:

1. Bugs introduced by new code.
2. Pre-existing bugs uncovered by new rules.
3. Semantics or call graphs shifted by new JDK/framework.
4. Interactions between new code and new models.

This is a diagnostic method; four full scans are not always needed. Representative benchmarks/fixtures work when cost is high, provided limits are documented.

## 12. Classifying Findings After an Upgrade

Every new, disappeared, or changed finding needs classification:

| Label | Meaning | Action |
|---|---|---|
| **Newly detected legacy issue** | Old code, uncovered by new rule/model | Triage as newly surfaced legacy debt |
| **Newly introduced defect** | Code change created a new bug | Fix before merge/release per policy |
| **Tool behavior change** | Rule semantics/defaults shifted | Assess rule and migration |
| **Framework/JDK behavior change** | Platform/model altered analysis | Verify contract and runtime |
| **Resolved** | Old finding gone after valid fix or change | Verify with tests and re-scan |
| **Moved/relocated** | Same issue yet location/fingerprint shifted | Link old and new findings |
| **Duplicate** | Multiple reports for one root cause | Group issue, keep provenance |
| **False positive** | Finding has no violation per evidence | Record reason, consider rule/model |
| **Unknown/incomplete** | Missing facts or incomplete scan | Do not auto-close; gather evidence |

**A newly detected legacy issue is not a newly introduced defect.** This distinction prevents rollouts from penalizing teams for better tooling.

## 13. Baseline Migration: Preserving History Without Legitimizing Debt

When upgrading tools, old baselines can stop matching because fingerprints change, rule IDs rename, locations remap, findings split/merge, or grouping algorithms change.

### Baseline Migration Workflow

1. Preserve the old baseline and raw reports untouched.
2. Run the new version on the same old commit.
3. Use rule mappings/fingerprints to build candidate links.
4. Review new, disappeared, and relocated findings.
5. Verify root causes before marking resolved/duplicate.
6. Build a new baseline with clear commit, tool version, and scope.
7. Retain links to the old baseline for audit.
8. Confirm the new baseline does not mask findings newly surfaced by new rules.

Do not overwrite old baselines and lose the ability to explain why counts shifted. Never auto-accept all new findings into the baseline merely to turn CI green.

### Versioned Baselines

A trustworthy baseline should bind to:

```text
Repository + commit
Analyzer engine + plugin version
Rule inventory/profile
JDK + compiler target
Framework/dependency graph
Module/source-set scope
Suppression/exclusion configuration
Scan completion status
```

If any result-affecting factor changes, the baseline must be **revalidated** or regenerated under control.

## 14. Suppressions Must Be Reviewed Under New Rule Semantics

Common suppression forms vary by tool:

- Annotations on methods/classes/fields.
- Comment directives in source.
- Rule exclusions by file/package/module.
- Ignore lists or baselines in reports/dashboards.
- Quality profiles disabling a rule.

Not every tool understands the same syntax. Compiler **@SuppressWarnings** does not automatically suppress all rules of PMD, SpotBugs, Error Prone, or other platforms.

### Inventorying Every Suppression

| Field | Data to Record |
|---|---|
| Tool/rule ID | Which rule does the suppression affect? |
| Location/scope | An expression, method, class, package, or module? |
| Reason | Why is the finding a false positive or approved exception? |
| Evidence | Which contract, test, invariant, or model supports it? |
| Owner | Who is accountable? |
| Created/expiry | When was it created and when must it be reviewed? |
| Version | On which analyzer/framework version was it verified? |

### After Upgrading, Verify Suppressions Still Hold

1. Does the old rule ID still exist?
2. Did new semantics widen or narrow?
3. Does the suppression now mask new finding types?
4. Can scope be narrowed?
5. Can code fixes or updated models replace the suppression?
6. Do exceptions still have rationale and owners?

**Do not clone suppressions in bulk** just to make new reports resemble old ones. Retain evidence-backed exceptions, review expired ones, and handle new findings per policy.

## 15. Severity and Confidence: Do Not Let New Defaults Alter Policy

Analyzers can change default severities between versions. A rule once `INFO` may become `MAJOR`, or a platform may rename `CRITICAL`/`BLOCKER` tiers.

Separate:

- **Impact/severity:** what is the consequence if the finding is true.
- **Confidence:** how strong is the analytical evidence.
- **Priority:** when should the team address it.
- **Gate action:** warn, fail build, block release, or require review.

A high-severity security finding with low confidence may need security triage; do not auto-downgrade severity just because proof is hard, nor default to blocking every module if policy is undefined.

| Category/Risk | Source Severity | Confidence | Policy Gate Action |
|---|---|---|---|
| Verified SQL injection | High/Critical | High | Block per release policy |
| Possible null dereference | Medium | Medium | Gate new code or require triage |
| Style convention | Low | High | Advisory or non-blocking |
| Analyzer timeout | Not finding severity | Unknown | Scan incomplete/fail per policy |

Levels in the table are examples, not mandatory standards. Use your organization's defined taxonomy and thresholds.

## 16. Quality Gates When Legacy Codebases Carry Heavy Debt

Turning on all new rules and failing on all historical findings can lock up a project. Suppressing all new findings forfeits the value of the upgrade.

A balanced strategy:

1. **Legacy baseline:** record triaged, owned old findings.
2. **New-code gate:** block new findings introduced by current changes per policy.
3. **Critical-risk gate:** handle prohibited severe risks separately, even in legacy code.
4. **Remediation plan:** divide old debt by category, owner, and milestones.
5. **Scheduled full review:** periodically work down findings sitting in the baseline.

### Do Not Use Baselines to Hide Severe Vulnerabilities

Baselines only separate history. They are not permission to auto-accept every finding. Known vulnerabilities may still require blocking releases under risk policy.

## 17. Phased Rollout

```text
Phase 1: Inventory
  Collect configs, baseline, scope, versions, and policies.
       |
       v
Phase 2: Pilot
  Pick representative modules, run new stack, and compare.
       |
       v
Phase 3: Shadow mode
  Collect new findings without blocking the whole team.
       |
       v
Phase 4: Triage + migration
  Classify, update models, baseline, and suppressions.
       |
       v
Phase 5: New-code gate
  Enforce quality gates on new changes.
       |
       v
Phase 6: Broader rollout
  Expand modules, monitor performance and old debt.
```

### Choosing a Representative Pilot

Do not pick only the simplest module. Pilots should cover:

- A module with framework entry points.
- A module with persistence/SQL.
- A domain module with minimal framework coupling.
- A module using generated code or annotation processors if present.
- A legacy module with heavy suppressions/baselining.

The goal is catching different change modes early, not producing pretty numbers.

## 18. Shadow Mode Needs Time Bounds and Exit Criteria

In shadow mode, the new tool runs and logs reports without blocking merges. This helps measure new rule/model findings, spot false positives and duplicates, verify report adapters, gauge runtime/memory/caching, and find missing classpath/framework models.

Shadow mode, however, must not drag on forever. Define upfront:

```text
Exit criteria:
  - Required high-risk rules execute successfully.
  - No unexplained scan failures in pilot scope.
  - New findings triaged or assigned.
  - Baseline migration reviewed.
  - CI time budget accepted.
  - Owners and exception policy agreed.
```

If criteria remain unmet, keep shadow status and log blockers; do not switch to gating merely because a target date arrived.

## 19. Reviewing Build Integration After Upgrades

### Maven

Verify:

- Plugin versions and execution goals.
- Bound lifecycle phases.
- Active profiles and effective POM.
- Compiler plugin/toolchain and **--release** options.
- Dependency/plugin resolution.
- Report outputs and fail-on-error/fail-on-violation settings.
- Module aggregation and inheritance.

General inspection commands:

```bash
mvn help:effective-pom
mvn -pl service-a -am verify
```

These commands are helpful only once corresponding plugins are configured; **verify** does not run every analyzer by default.

### Gradle

Verify:

- Plugin versions and convention plugins.
- Task registrations/dependencies.
- Java toolchains and compiler options.
- Source sets and generated sources.
- Configuration cache/build cache compatibility.
- Report outputs and quality gate behavior.

Inspection commands:

```bash
./gradlew tasks
./gradlew :service-a:check
./gradlew :service-a:dependencies --configuration compileClasspath
```

On Windows, **gradlew.bat** may be used. Configuration/task names vary with plugins or custom build logic; inspect the real task graph before concluding the analyzer ran.

## 20. Reviewing IDE and Local Workflows

Developers may see different results than CI because:

- IDE plugins have not upgraded yet.
- Project SDK differs from the build toolchain.
- IDE uses out-of-sync classpath/indexes.
- Inspection profiles differ from repository rulesets.
- IDEs run incremental scans while CI runs full scans.
- Suppression directives understood by the IDE are ignored by the CLI analyzer.

### Unifying the Experience

1. Document required plugin/inspection versions.
2. Import projects from the standard build model.
3. Store shared configs in the repository where tools support it.
4. Provide local commands matching CI.
5. Document intentional differences between quick checks and full analysis.
6. When IDE and CI diverge, compare JDK, classpath, source sets, rule versions, and commits before concluding.

## 21. Framework Models: Testing Sources, Sinks, and Sanitizers with Fixtures

When upgrading frameworks or analyzers, models can go stale. A small test suite should cover:

| Role | Example Fixture | What to Verify |
|---|---|---|
| Entry point/source | HTTP request parameter | Analyzer detects the right entry point |
| Propagation | Controller calls service then repository | Values track across methods |
| Sink | SQL execution or process launch | Rule detects exact execution API |
| Sanitizer/guard | Operation allowlist or parameter binding | Model does not falsely mark safe |
| Authorization | Route/handler and access check | Check -> operation relation holds |
| Callback/lifecycle | Framework callback | Call graph includes needed targets |

Do not run just one demo app. Use fixtures with positive and negative cases, recording framework versions to catch model drift.

### SQL Model Regression Example

Vulnerable case:

```java
String sql = "SELECT id FROM users WHERE name = '" + requestName + "'";
statement.executeQuery(sql);
```

Parameter-binding case:

```java
PreparedStatement ps =
    connection.prepareStatement("SELECT id FROM users WHERE name = ?");
ps.setString(1, requestName);
ps.executeQuery();
```

A capable analyzer must distinguish concatenating data into SQL syntax from binding values as parameters. Exact results still depend on rules/models/versions and must be tested.

## 22. Migrating Nullness Rules and Annotations

Upgrading JDKs, frameworks, or nullness libraries can alter:

- Annotation packages.
- Meaning of **@Nullable**/**@NonNull**.
- Package/class-level nullness defaults.
- Inheritance and override contracts.
- Contracts of APIs returning `Optional`, collections, or callbacks.
- How analyzers read type-use annotations and bytecode metadata.

An unrecognized annotation can flip a method from "non-null" to "unknown," or vice versa. Maintain fixtures for:

1. Non-null return contract methods.
2. Nullable return methods.
3. Override contracts.
4. Parameter nullness across callers/callees.
5. Generic/container element nullness if supported by rules.
6. Annotations retained in source yet missing from bytecode or differing in retention.

Do not mass-edit annotations to silence warnings before verifying actual contracts.

## 23. Baselines and Fingerprints When Locations Shift

After compiler or formatter upgrades, the same finding can shift lines/columns. Fingerprints may also shift because AST/bytecode nodes changed, rule IDs or categories changed, method signatures changed via compiler/generics, generated source mappings shifted, or grouping algorithms changed.

### How to Handle

- Keep both old and new raw reports.
- Compare module, class, method, rule family, expression, and trace.
- Link candidate findings instead of auto-closing.
- Verify root causes before migrating baselines.
- Record why findings vanished: fix, rule removal, scope change, or tool behavior change.

A fingerprint is only a matching mechanism. **Never treat a hash as proof that two findings represent the exact same bug.**

## 24. Suppression Expiry and Technical Debt

Every exception should record:

```text
Rule/category:
Location/scope:
Reason:
Evidence:
Owner:
Created at:
Review/expiry date:
Compensating control (if any):
Verified tool/framework version:
```

When upgrading:

1. List expired exceptions.
2. Check whether findings still appear.
3. Verify rule semantics and scope.
4. Delete suppressions if fixed or no longer valid.
5. Narrow suppressions if new rules broadened.
6. Record accepted risk if an exception remains needed.

Never turn unexpiring suppressions into baseline management. An exception without an owner or review date usually becomes unowned debt.

## 25. Scan Completion and Timeouts Are Part of Policy

After upgrading, analyzers can run slower due to added interprocedural rules, expanded framework models, larger call-graph/points-to analyses, cache schema invalidation, new parser costs, or CI workers lacking memory/CPU.

A low-finding report can be caused by scan timeouts. Therefore, gates must distinguish:

```text
PASS:
  Required scope completed and policy thresholds satisfied.

FAIL:
  Required policy violated or mandatory scan failed.

INCOMPLETE:
  Scope/rules not fully evaluated; no safety conclusion.
```

Status names are examples. What matters is **timeouts, missing modules, and parse failures must never count as clean scans**.

### Do Not Fix Timeouts by Silently Disabling Rules

Before shrinking scope or dropping rules:

- Measure which phase consumes time.
- Inspect caches and parallelism.
- Check memory pressure and dependency resolution.
- Check whether new rules/models need tighter tuning.
- Try incremental scans while retaining periodic full scans.
- If policy must change, record the risk trade-off and approvals.

## 26. Sample Migration Case

Suppose a legacy project has three modules:

```text
web       : Spring controllers, request binding
service   : business logic, validation
repository: JDBC access and SQL
```

The team upgrades the analyzer and framework together. The new run shows:

- 18 new nullness warnings in `service`.
- 9 new SQL taint findings from `web` to `repository`.
- 6 old warnings disappeared because rule IDs changed.
- CI runtime doubled.

### Do Not Jump to Conclusions

Classify across four dimensions:

1. **Code:** did the commit change logic? If not, new findings may be newly detected legacy issues.
2. **Tool:** did the release add rules or change semantics/fingerprints?
3. **Framework:** did source models start recognizing more request mappings?
4. **Execution:** did the scan finish all modules using the right classpath?

### Action Plan

1. Run the new analyzer on the old commit to isolate tool/framework effects.
2. Compare old/new rule IDs and build a reviewed mapping.
3. Verify the 9 taint paths with `source -> sink` fixtures.
4. Check the 18 nullness findings against contracts and call paths.
5. Link the 6 vanished old findings with new findings if sharing root causes.
6. Measure duration by module/rule and locate bottlenecks.
7. Update the new baseline after triage, keeping the old baseline for audit.
8. Run shadow mode, then enable gates for high-risk findings and new code.

Numbers in this scenario are hypothetical illustrative data, not measurements from a real project.

## 27. Governing Exceptions When a New Rule Creates Heavy Noise

A new rule can produce many findings due to overly conservative framework models. Three distinct options exist:

| Option | When Appropriate | Evidence Needed |
|---|---|---|
| Fix code | Real violation or unclear contract | Reproducer/test and behavior-preserving fix |
| Improve model/config | Tool misreads API/framework or lacks contract | MRE, model tests, and impact scope |
| Suppress/accept risk | Finding verified false positive or approved exception | Rationale, owner, scope, expiry |

Never disable an entire category just because one rule is noisy. Nor raise severity thresholds to hide warnings when policy requires triaging them.

### Exception Workflow

1. Requester provides finding and evidence.
2. Rule owner/security owner evaluates.
3. Determine narrowest suppression or model fix.
4. Record expiration and owner.
5. Re-verify after the next upgrade.

## 28. Testing Migrations with a Fixed Regression Suite

A regression suite should cover:

- Positive fixtures for mandatory categories.
- Negative fixtures for valid guards/sanitizers.
- Multi-module/call-flow cases.
- Framework source/sink cases.
- Annotation/nullness contract cases.
- Resource/exception paths.
- Supported bytecode classfile versions.
- Generated sources and lambda/bridge methods if applicable.
- Suppression behavior.
- Report location/fingerprint migration.

### Compare Expected Behavior, Not Just Warning Snapshot Counts

| Fixture | Old Tool | New Tool | Migration Expectation |
|---|---|---|---|
| Nullable return -> dereference | Finding | Finding | Preserve detection |
| Guard dominates sink | No finding | No finding | Introduce no FP |
| HTTP -> SQL concatenation | No finding | Finding | Record new coverage, triage |
| Parameterized SQL | No finding | No finding | No regression |
| Unsupported classfile | Failed | Completed | Improve support if release commits to it |
| Expired suppression | Suppressed | Visible | Review and address |

Exact results depend on tools and rulesets. This table is a testing framework, not a behavioral guarantee for every analyzer.

## 29. Rollbacks and Compatibility Windows

Upgrading an analyzer can catch severe new bugs yet also destabilize builds. Prepare:

- Old version pinned for temporary rollback.
- Old baselines/reports stored separately.
- Cleanly revertible new config.
- A parallel/shadow run window where needed.
- Decisions on who has rollback authority and what triggers it.
- Plans ensuring rollback never becomes an excuse to ignore verified high-risk findings.

Rollback only restores prior operational state; it **does not resolve** bugs newly uncovered by the newer version. Create issues/owners for critical findings even when temporarily rolling back.

## 30. Migration Reports So Reviewers Understand Changes

An upgrade report should include:

```text
Upgrade:
  analyzer / plugin:
  JDK / compiler:
  framework / dependencies:

Scope:
  repository / commit:
  modules / source sets:
  exclusions:

Policy changes:
  added / removed / changed rules:
  severity / confidence mapping:
  suppression changes:
  gate changes:

Results:
  file/module completion:
  rule execution status:
  findings added / removed / moved:
  true / false / unknown triage:
  runtime / memory:

Baseline:
  old reference:
  new reference:
  mapping decisions:

Limitations:
  missing models:
  failed or partial scans:
  deferred categories:

Approval:
  owners:
  review date:
```

This is a suggested template. If a field was not measured, write **not measured**; never enter guessed numbers as real results.

## 31. Checklist Before Enabling a New Quality Gate

| Check | Passing Condition |
|---|---|
| Policy inventory | Objectives/categories/scope confirmed |
| Tool versions | Engine, plugin, and profile pinned/recorded |
| JDK/compiler | Runtime, toolchain, release, and bytecode levels clear |
| Framework models | Needed entry points, sources/sinks/sanitizers tested |
| Rule mapping | Added/removed/renamed/changed rules reviewed |
| Baseline | Commit, report, scope, and scan status recorded |
| Suppressions | Owner/reason/scope/expiry verified |
| Differential runs | Tool/platform delta separated from code delta |
| Regression fixtures | Positive/negative/path cases pass properly |
| Build integration | Maven/Gradle tasks genuinely run analyzer |
| CI completion | Timeout/failed/partial never count as pass |
| Developer workflow | IDE/local commands and CI aligned |
| Rollout | Shadow/pilot, exit criteria, and rollback in place |
| Ownership | Owners assigned for rules, models, baselines, and exceptions |

## 32. Practice Exercises

### Exercise A — Pre-Upgrade Inventory

A project has 12 Maven modules running an older analyzer on JDK 17. The profile has 120 rules, yet the team does not know how many actually execute. There are 300 suppressions and a six-month-old baseline.

1. List data to collect before upgrading the analyzer.
2. Identify fields that must tie to the baseline.
3. Explain how to verify the scan completed all 12 modules.
4. Why does rule count in the profile not prove rule coverage?

### Exercise B — Isolating Effects with the 2 × 2 Matrix

One change upgrades both framework and analyzer while editing application code. Describe the four runs A/B/C/D and explain what cause each comparison isolates.

### Exercise C — Changed Rule IDs

An old security rule splits into two new rules. 40 suppressions use the old rule ID.

1. Why should IDs not be bulk-replaced via search/replace?
2. What evidence is needed to map them?
3. How do you check whether old suppressions unintentionally hide new rules?
4. When should suppressions be removed and code fixed instead?

### Exercise D — JDK Upgrade

A project moves compiler target from Java 17 to Java 21 while the analyzer runtime stays on another JDK via toolchain.

1. List versions/levels that must be distinguished.
2. List syntax, bytecode, and API fixtures to run.
3. How do you detect the analyzer failing to parse new classfiles?
4. Why can you not inspect only the JDK installed on the CI runner?

### Exercise E — Framework Source/Sink Model

After upgrading a framework, a new HTTP endpoint uses a different mapping annotation. SQL taint rules stop tracing from request to repository.

1. Identify sources, propagation, sinks, and models that may have changed.
2. Create one positive fixture and one negative fixture.
3. Specify evidence needed before concluding a tool regression.
4. If the model does not support it yet, how should limitations and gates be recorded?

### Exercise F — Baseline Migration

After upgrading, 50 new findings appear, 20 old findings disappear, and 15 shift locations.

Design a table classifying newly detected legacy, newly introduced, resolved, moved, duplicate, false positive, and unknown. State why the 50 new findings cannot automatically be treated as commit-introduced bugs.

### Exercise G — Shadow Mode and Rollout

One module has heavy old debt, one handles payments, and one has minimal framework coupling. Select a pilot, define exit criteria, establish high-risk gates, and plan expansion.

### Exercise H — Suppression Review

A package-level suppression was created three years ago for false positives. The new analyzer has broader rule semantics.

1. What owner/reason/evidence should be gathered?
2. How is current scope checked?
3. Propose how to narrow or replace it with a model/fix.
4. Set expiry/review timing.

### Exercise I — CI Timeout

After upgrading, runtime doubles and one module times out. The dashboard shows fewer findings.

Write an accurate scan-status report, list data to collect, and propose optimizations before disabling rules or dropping modules.

### Completion Criteria

| Competency | Completed When |
|---|---|
| Separating policy/config | States objectives and per-version mappings |
| Inventory | Records tool/JDK/framework/scope/rules/baseline |
| Differential analysis | Separates code delta from platform/tool delta |
| Rule migration | Has mappings, evidence, and rule-ID review |
| Baseline/suppressions | Preserves history, owners, reasons, and expiries |
| Framework/JDK tests | Has fixtures for parsers, bytecode, sources/sinks, contracts |
| Quality gates | Separates pass/fail/incomplete and rolls out in phases |
| Reporting | States findings, scan completion, limits, and decisions |

## 33. Misconceptions to Avoid

1. **"Upgrading an analyzer is just changing a version number."** Rule semantics, models, reports, and caches can change.
2. **"The runner JDK equals the Java target."** Runtime, compiler toolchain, and bytecode levels can differ.
3. **"Same rule ID means same semantics."** Implementations or assumptions may have changed.
4. **"Changed rule ID means the old finding vanished."** The same root cause may be reported under a new ID.
5. **"Old baselines always work with new tools."** Fingerprints, scopes, and rule mappings can differ.
6. **"Old suppressions must migrate as-is."** New rules may carry different scope/meaning.
7. **"Every new warning is a bug from the new commit."** New tools/frameworks may surface old debt.
8. **"Zero warnings means a successful scan."** Timeouts or skipped modules can yield empty reports.
9. **"Unchanged API signatures mean unchanged summaries."** Method bodies/library behavior can still differ.
10. **"Framework upgrades do not affect static analysis."** Entry points, proxies, annotations, and models can shift.
11. **"Disabling noisy categories is a fast migration."** It can create coverage gaps.
12. **"Adding all new findings to the baseline is safe."** That can legitimize untriaged risks.
13. **"High severity means high confidence."** Impact and evidence are distinct attributes.
14. **"Shadow mode can last forever."** Needs exit criteria and owners.
15. **"Quality gates must fail all legacy code immediately."** Use new-code gates and controlled remediation plans.
16. **"Rollback solves everything."** Newly surfaced findings still need tracking.
17. **"One pilot-module scan proves all modules are compatible."** Frameworks, classpaths, and source sets can differ.
18. **"No need to retain old reports after migration."** Loses auditability and delta explanation.
19. **"Enabled rule equals executed rule."** Needs execution and completion evidence.
20. **"Raising timeouts is enough for performance."** Find bottlenecks while keeping mandatory scope/rules.

## 34. End-of-Lesson Self-Check Questions

1. Distinguish analysis policy from analyzer configuration.
2. Which fields must be collected before upgrading tools/JDKs/frameworks?
3. Why must commit, classpath, and scan completion be pinned when building a baseline?
4. How do baselines differ from suppressions and accepted risks?
5. In what ways can rule IDs change?
6. Why should suppressions not be migrated automatically by rule name?
7. How do JDK runtime, compiler toolchain, source level, and bytecode target differ?
8. Which framework changes affect call graphs and taint models?
9. Why can a dependency body change trigger caller warnings despite unchanged API signatures?
10. How does the A/B/C/D matrix isolate causes of change?
11. Distinguish newly detected legacy issues from newly introduced defects.
12. When did a finding vanish due to a fix versus a removed rule or changed scope?
13. What must be reviewed in analyzer release notes?
14. How do severity and confidence affect quality gates?
15. Why should baselines not hide critical security findings?
16. What owner, reason, evidence, and expiry does a good suppression need?
17. What exit criteria does shadow mode require?
18. How should pilot modules be chosen to be representative?
19. Do Maven `verify` and Gradle `check` run every analyzer by default?
20. What causes IDE and CI results to diverge?
21. Which fixtures test source/sink/sanitizer models after a framework upgrade?
22. When a scanner times out, what status must the report show?
23. How do you preserve baseline history when moving to new fingerprints?
24. When is rollback needed, and what does rollback fail to resolve?
25. Which limitations must a complete migration report include?

**Remember:** Upgrading an analysis tool, JDK, or framework is a **change capable of impacting quality and security policies**. Start with an inventory and reproducible baseline; identify which rules, compiler, bytecode, dependency, and framework models changed; use controlled runs to separate code effects from tool/platform effects; review rule IDs, suppressions, severities, and fingerprints; then roll out through pilot, shadow mode, and new-code gates. **Retain old reports, evidence, and exception owners; do not mistake new findings for new code bugs, empty scans for clean scans, or accept new baselines before triage.** A sound migration preserves necessary coverage, lowers legacy code risk, and keeps actionable feedback flowing to developers in IDEs, builds, and CI.
