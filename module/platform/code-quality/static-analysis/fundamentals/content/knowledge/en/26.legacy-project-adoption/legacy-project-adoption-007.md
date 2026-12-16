# Separating Bulk Changes, Automated Fixes, and Behavioral Changes

When bringing static analysis into a Java project that has existed for many years, teams often receive hundreds or thousands of warnings. Some can be fixed mechanically such as formatting, import renaming, or replacing deprecated APIs; others can be auto-suggested by IDEs or migration tools; and some require altering how the program handles data, exceptions, access control, or resource lifecycles. Putting all of these into one large PR makes it hard for reviewers to tell which lines were merely formatted, which came from automated recipes, and which actually changed behavior. When a production bug happens, root-causing and reverting also become difficult.

Therefore, adopting static analysis in a legacy project requires **separating bulk changes, automated fixes, and behavioral changes** into groups with distinct purposes, evidence, and verification methods. Proper separation speeds up review, preserves meaningful Git history, lowers merge conflicts, isolates regressions, and lets teams roll out quality gates gradually without turning cleanup into an uncontrolled rewrite.

This lesson belongs to the **Legacy Project Adoption** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. We apply static analysis principles for Java source/bytecode, CFGs, data flow, abstract interpretation, and bug/security rules to distinguish **what is a presentation edit, what is an automatable transformation, and what is a bug fix requiring semantic decisions**, organizing them into traceable review, build, and CI steps.

> **Principle:** A PR should have one clear change goal and one matching proof method. Bulk changes, automated fixes, and behavioral changes may all originate from static analysis, yet must not be treated as the same class of risk.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify legacy changes into **mechanical/presentation**, **controlled automation**, **semantic bug fixes**, and **broad design/scope changes**.
2. Explain why seemingly tiny edits—adding a null guard, swapping an API, closing a resource, or changing a SQL query—can alter behavior.
3. Plan multi-step migrations based on baselines, rule confidence, module scope, and rollback feasibility.
4. Distinguish **autofix**, **codemod/recipe**, **refactoring**, **bug fix**, and **behavior change**.
5. Design a workflow with dry-runs, diff reviews, batched application, testing, and tool provenance recording.
6. Use AST/type-aware transformations when symbol/overload preservation matters, avoiding context-blind regex edits on Java code.
7. Separate formatting/import cleanup from semantic fixes to keep Git diffs and reviews readable.
8. Inspect tricky cases such as exception behavior, null defaults, resource ownership, SQL parameterization, concurrency, and serialization.
9. Construct PRs/commits that are reviewable, cherry-pickable, revertible, and bisectable.
10. Roll changes into builds/IDEs/CI in phases while preserving finding traceability and regression verification.

## 2. Why Must Different Types of Changes Be Separated?

Imagine a PR with 4,000 changed lines:

- 2,500 lines rearranged by a formatter;
- 700 lines from a recipe replacing deprecated APIs;
- 500 lines adding null guards;
- 300 lines altering exception and resource handling.

A reviewer looking at a single diff struggles to determine:

- Did the formatter alter tokens or only whitespace?
- Did the recipe pick the right overloads and imports?
- Did a null guard turn an error into a business-invalid default value?
- Did a resource fix alter closing order or thrown exceptions?
- Did tests fail from changed behavior or formatting-induced snapshot noise?

When split by objective, each part can be verified with appropriate evidence. Formatting can use formatter checks confirming unchanged tokens; API migrations need compile/API tests; nullness fixes need null-branch and contract tests; transaction/error-handling edits need integration tests and business review.

### 2.1. Four Main Change Categories

| Category | Goal | Example | Primary Evidence |
|---|---|---|---|
| **Mechanical/bulk** | Standardize form or deterministic operations | Formatting, import order, line endings | Equivalent token/AST diff, formatter check |
| **Controlled automated fixes** | Apply rule/API/AST-based recipes | Swap deprecated API, add annotations, fix patterns | Recipe/version, preconditions, fixtures, and tests |
| **Semantic bug fixes** | Change code to eliminate bugs or vulnerabilities | Contract-aligned null guards, parameterized SQL | Regression tests, trace/evidence, review |
| **Broad design/behavior changes** | Adjust APIs, architecture, or workflows | Change error contracts, transaction boundaries, ownership | Design review, compatibility/integration tests, rollout |

Categories can overlap. An automated recipe can perform a bug fix; yet being **machine-generated** does not make an edit semantically safe. Classify by **the impact of the outcome**, not by who or which tool produced the diff.

### 2.2. Each Category Requires Different Review Questions

- **Mechanical:** Did it unexpectedly alter tokens, symbol bindings, or bytecode semantics?
- **Autofix:** Did the recipe satisfy preconditions, pick the right API/overload, and cover edge cases?
- **Bug fix:** Which execution path proves the bug? Does the fix preserve business contracts?
- **Design/behavior:** Who is affected? Are backward compatibility, migration plans, rollout, and rollback in place?

## 3. Separate by Meaning, Not Just Line Count

A PR changing one line can carry high risk if it swaps null for a default value. A PR changing 2,000 lines can carry low risk if it merely normalizes line endings and formatting under a pinned configuration. **Diff size is not a complete measure of risk.**

### 3.1. Impact-Based Classification Matrix

| Transformation Type | Can Alter Behavior? | Typical Risk | How to Verify |
|---|---|---|---|
| Whitespace/comment-only | Usually not, if truly trivia | Broken formatter/parser or mangled generated source | Token/AST comparison, compile |
| Import reorder | Usually not, yet can affect simple names on collisions | Wrong type or static member selected | Compile, symbol resolution |
| AST-aware local rename | Usually preserves semantics in scope | Reflection, framework conventions, serialization | Compile, tests, reference search |
| Deprecated API replacement | Possibly | Contracts, exceptions, nullability, performance | API-specific tests and review |
| Adding null guards | Yes | Defaults/fallbacks alter business behavior | Null contract tests |
| Try-with-resources | Possibly | Exception/suppression ordering, ownership | Normal/exception path tests |
| SQL parameterization | Aims to preserve semantics, yet must verify | Data types, escaping, dynamic identifiers | DB integration tests |
| Transaction/error-handling edits | Yes | Consistency, retries, rollbacks | Integration/contract tests |

### 3.2. Do Not Label Something "Mechanical" Simply Because a Recipe Ran Unattended

A recipe changing:

```java
String value = input.trim();
```

into:

```java
String value = input.strip();
```

can alter the set of whitespace characters handled and carry different Java API requirements. Even if a tool applies this thousands of times without prompting, it can still be a **behavioral change**. Likewise, replacing `Collections.unmodifiableList(list)` with `List.copyOf(list)` is not pure syntax cleanup: differences in null elements, snapshot/copy semantics, and mutability of backing data can affect the program.

### 3.3. Stating the Objective of Each PR

A PR should briefly answer:

```text
Objective:
Scope:
Change type:
Behavior expected to preserve or change:
Evidence:
Remaining risks:
Rollback:
```

If one PR must answer multiple unrelated objectives, consider splitting it before review.

## 4. Preparing Before Touching Legacy Code

### 4.1. Capture Baseline and Project State

Before bulk edits, record:

- Commit SHA and working tree status;
- JDK/compiler, source release, and target bytecode;
- Maven/Gradle wrapper and plugin versions;
- Analyzer versions, rule packs/profiles, and suppression configs;
- Scanned modules/source sets/targets;
- Finding counts by rule/category and scan completeness;
- Test/build status, duration, and pre-existing failures.

Without a baseline, the team struggles to separate new alerts introduced by edits from pre-existing alerts.

### 4.2. Determine How Trustworthy the Test Suite Is

Legacy projects may lack tests or cover only happy paths. Before major refactoring, identify:

1. Unit tests for critical contracts;
2. Integration tests for databases, filesystems, HTTP, messaging;
3. Tests for null, empty, invalid inputs, and exception paths;
4. Golden/snapshot tests sensitive to formatting;
5. API/serialization compatibility checks;
6. Build profiles and modules routinely skipped in CI.

Where tests are missing for affected behavior, add **characterization tests** before changing code. Characterization tests intentionally record current behavior so the team notices if behavior shifts; then decide whether old behavior was right or buggy.

### 4.3. Freeze Migration Configuration

To make a remediation wave reproducible, pin:

```text
JDK/compiler and source release
build wrapper and plugin versions
formatter configuration
analyzer and rule-pack versions
codemod/recipe versions
dependency lock/resolution state
suppression and baseline version
```

Upgrading formatter, analyzer, and recipes mid-stream changes diffs for multiple simultaneous reasons. Whenever possible, change one dimension at a time or record the exact version combination and reason.

### 4.4. Save Evidence Before Making Changes

Save JSON/SARIF reports, build logs, test results, and scan stats per commit. These artifacts help:

- Compare findings before/after;
- Prove rules/profiles were not accidentally disabled;
- Investigate false positives/negatives;
- Revert a batch without losing history;
- Know precisely which recipe/tool made which change.

## 5. Mechanical/Bulk Changes: Keep Diffs Readable

Mechanical changes typically include:

- Normalizing line endings;
- Formatting with an agreed formatter/version;
- Sorting imports;
- Trimming trailing whitespace;
- Normalizing file encodings or trailing newlines;
- Purely textual pattern fixes that do not affect token semantics.

### 5.1. Even Mechanical Changes Need Verification

Not every formatting edit is harmless across all environments. For example:

- Formatters may alter text blocks or literals if config/version changes;
- Import reordering can hit simple-name or static-import collisions;
- Line endings can break scripts/resources compared byte-for-byte;
- Unicode normalization can alter identifiers or string literals;
- Formatting generated code can alter checksum-verified artifacts.

For normal Java source, a stably configured formatter usually alters presentation only. Still verify via compilation and appropriate comparison rather than assuming all formatters share identical semantics.

### 5.2. Separating Formatter-Only PRs

Workflow:

1. Choose a pinned formatter and version;
2. Run dry-run or generate a patch on the baseline commit;
3. Confirm the diff contains only intended edits;
4. Run compilation and basic tests;
5. Commit separately with a clear message like `chore: apply Java formatting`;
6. Only then begin semantic fixes on the formatted base.

If a formatter PR is too large, split by module while keeping **identical formatter configuration** and avoiding logic edits in the same batch.

### 5.3. Why Formatting First Helps Later Steps?

Once formatting is done upfront, subsequent logic-fix PRs have small, clean diffs. `git blame` can be configured to ignore formatting commits if desired; reviewers are also less distracted by thousands of indentation lines.

However, large formatting commits can trigger merge conflicts when many feature branches are open. Pick a quiet window with few long-lived branches, notify the team, and coordinate branch rebases/merges.

### 5.4. Do Not Mix Renames and Formatting

Bulk class/package renames can create file delete/add entries or path moves, making formatter diffs hard to inspect. Separate structural renames/refactors from formatting if Git rename detection struggles or review tools display them poorly.

## 6. Autofixes and Codemods: Machines Generate Diffs, Humans Own Semantics

### 6.1. Distinguishing Concepts

| Concept | Description | Example |
|---|---|---|
| **Autofix** | Tool fixes a specific finding | IDE quick-fix for one warning |
| **Codemod** | Pattern or structural code transformation | Swapping an API across many files |
| **Recipe** | Configurable migration rule with preconditions | Recipe replacing deprecated APIs |
| **Refactoring** | Structural code change aiming to preserve semantics | Extract method, rename symbol |
| **Bug fix** | Correcting wrong behavior | Preventing NPE or SQL injection |
| **Behavior change** | Intentionally altering contracts/outcomes | Changing fallback or exception contract |

A tool may label a feature "refactoring" or "safe fix," yet the team must still evaluate its **actual scope of guarantees**.

### 6.2. Regex vs. AST/Type-Aware Transformations?

Regex may suit bounded, verified textual edits, yet does not understand:

- Java syntax and nested expressions;
- Overload resolution;
- Method owner types;
- Scope and symbol bindings;
- Comments/string literals;
- Generic substitutions;
- Inheritance and method overrides.

For example, replacing every `.trim()` with `.strip()` via regex may alter:

- Custom methods named `trim`;
- Text inside comments/strings;
- Types other than `String`;
- APIs with different contracts;
- Modules not yet on Java 11.

AST/type-aware codemods can inspect receiver types and method symbols before editing. They still require testing because type resolution, classpath, and recipe assumptions can fail.

### 6.3. Preconditions and Postconditions

A good recipe should specify:

```text
Preconditions:
    exact source/API pattern matches
    receiver and overload resolve to expected symbol
    language level supports replacement
    dependencies/config are compatible

Transformation:
    apply the smallest intended edit

Postconditions:
    code parses and compiles
    intended rule/finding changes as expected
    unrelated findings remain stable
    tests and behavior checks pass
```

If preconditions cannot be verified, the recipe should **skip and report why** instead of guessing.

### 6.4. Dry-Runs and Statistics

Before bulk application, output:

- Expected files/methods to change;
- Matched counts;
- Skipped counts due to unresolved types/ambiguous overloads;
- Sample diffs per pattern;
- Modules lacking sufficient classpath;
- Estimated change volume and build/test cost.

A good dry-run catches an overly broad recipe before it writes code.

## 7. Automated Fixes Must Be Bounded and Reproducible

### 7.1. Properties of a Trustworthy Migration Recipe

1. **Deterministic:** Same inputs/config/version produce identical output (within tool guarantees).
2. **Scoped:** Edits only intended targets.
3. **Idempotent:** Re-running introduces no further unintended changes.
4. **Reviewable:** Each transformation type is explainable.
5. **Reproducible:** Tool/recipe versions and inputs are recorded.
6. **Fail-visible:** Unresolvable cases are reported explicitly rather than silently treated as success.
7. **Reversible:** Commit/patch/artifact exists for rollback.
8. **Tested:** Positive, negative, edge cases, and integration tests exist.

### 7.2. Idempotence Does Not Replace Correctness

If running a recipe twice produces no further diff, that is a good sign of idempotence. Yet a recipe can **consistently apply the wrong fix**. Verify expected behavior as well as pre/postconditions.

### 7.3. Recording Codemod Provenance

Each batch should record:

```text
base commit
tool name and version
recipe ID and version
configuration/profile
source level and classpath
selected modules/paths
dry-run counts
applied/skipped/failed counts
result commit and test evidence
```

That way, if a recipe proves buggy, the team can locate the exact affected commits/batches and decide whether to re-run or revert.

## 8. When Does an Autofix Become a Behavioral Change?

Some transformations preserve semantics under clear preconditions. Others **touch observable behavior directly**.

### 8.1. Adding Null Guards with Default Values

Before:

```java
int quantity(String raw) {
    return Integer.parseInt(raw);
}
```

After:

```java
int quantity(String raw) {
    if (raw == null) {
        return 0;
    }
    return Integer.parseInt(raw);
}
```

The edit prevents throwing on the null path, yet `0` may mean **setting quantity to zero**. If null originally represented "no data," "not provided," or "use configured value," this edit can introduce a business bug.

Instead of picking arbitrary defaults, inspect the contract: reject input, use `Optional`, require callers to provide it, apply a domain-specific default, or handle errors at the boundary.

### 8.2. `Objects.requireNonNull` Also Shifts Failure Points

Adding:

```java
this.customer = java.util.Objects.requireNonNull(customer);
```

can make errors fail earlier in a constructor rather than later at dereference. This is often a welcome fail-fast improvement when the constructor contract requires non-null, yet remains a change in failure timing/exception type requiring checks on callers, serialization/deserialization, dependency injection, and API compatibility.

### 8.3. SQL Parameterization

Concatenation:

```java
String sql =
        "SELECT id FROM users WHERE name = '" + userInput + "'";
statement.executeQuery(sql);
```

Converted to:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (var prepared = connection.prepareStatement(sql)) {
    prepared.setString(1, userInput);
    try (var rows = prepared.executeQuery()) {
        // consume rows
    }
}
```

is a necessary change to bind data instead of letting input enter SQL syntax. Yet verify:

- Parameter types match columns;
- Dynamic table/column/order-by identifiers are handled separately, as placeholders cannot replace identifiers;
- Transactions, statement/result-set lifecycles, and exception handling;
- Collation, casting, and driver/database behavior;
- Query plans/performance where real differences arise.

Security goals do not remove the need for business-logic testing.

### 8.4. Resource Cleanup via Try-With-Resources

Before:

```java
InputStream input = Files.newInputStream(path);
try {
    return input.readAllBytes();
} finally {
    input.close();
}
```

After:

```java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

The two snippets can differ in handling **the primary exception and close exceptions**. Try-with-resources preserves exceptions thrown inside the body as the primary exception and records close exceptions as suppressed exceptions. A `finally` calling `close()` can let a `close()` exception mask the original exception. Switching is usually better, yet check contracts, logging, and tests.

### 8.5. Replacing `trim()` with `strip()`

`String.trim()` and `String.strip()` do not apply identical whitespace rules. `strip()` uses Unicode whitespace definitions; `trim()` uses legacy character-code rules. Swapping can affect parsing, validation, key lookups, or persisted data. This is an API migration capable of altering behavior, needing Unicode/boundary data tests and source-level verification.

### 8.6. Changing Collection APIs

Swapping an unmodifiable wrapper for an immutable copy can alter:

- Whether changes in the backing collection remain visible;
- Handling of null elements;
- Identity/aliasing;
- Serialization or performance.

A recipe inspecting only method names without object lifecycles can break contracts.

## 9. Splitting PRs and Commits by Purpose

A migration sequence can be broken into PRs:

```text
PR 1: Establish baseline and enable report-only analysis
PR 2: Apply formatting/import normalization
PR 3: Apply verified mechanical codemods
PR 4+: Fix confirmed bug/security findings by domain
PR N: Enable new-code quality gate
PR N+1: Reduce legacy baseline in planned batches
```

This is a suggested sequence. A project might need to fix a severe vulnerability immediately before the formatter PR; prioritize by risk and release constraints. What matters is **each change has its own purpose and evidence**.

### 9.1. One PR, One Primary Risk Type

| PR | Content | Review Focus |
|---|---|---|
| `chore/format-java` | Formatting, import order | Presentation changes only, build stays intact |
| `refactor/migrate-api-x` | Recipe swapping one API | Preconditions, overloads, compatibility |
| `fix/null-contract-orders` | Fixing null handling in orders | Contracts, null/empty cases, regressions |
| `fix/sql-parameterization` | Binding SQL parameters | Security, DB semantics, query behavior |
| `feat/error-contract-v2` | Changing error responses | API compatibility, consumers, rollout |

Branch/PR names are examples. Pick a scope small enough for reviewers to understand, yet large enough to form a coherent, buildable/testable unit.

### 9.2. Mechanical Commits Before Behavioral Commits

If a batch includes both formatting and bug fixes, commits can be split inside one PR when:

- The review tool displays individual commits cleanly;
- Each commit is self-explanatory;
- CI validates the final state;
- Reviewers can inspect diffs commit by commit.

Separate PRs, however, usually make branch protection and rollbacks cleaner. For massive changes, **multiple small PRs** are generally easier to manage than one PR mixing commit types.

### 9.3. Do Not Over-Split to the Point of Breaking Coherence

A bug fix needing caller and callee edits to build may belong in one PR. A migration recipe swapping an API and its corresponding imports is one unit. Splitting by purpose does not mean splitting file by file regardless of dependencies; it means **not mixing unrelated goals**.

## 10. Migration Rollout Order in Legacy Projects

A practical approach:

1. **Inventory:** Identify modules, builds, JDKs, tools, and debt levels.
2. **Baseline:** Run the analyzer report-only, saving findings and scan health.
3. **Stabilize tests:** Add characterization tests in high-risk regions.
4. **Normalize presentation:** Formatting/imports/line endings in separate batches.
5. **Pilot codemod:** Pick a representative module, dry-run, and review the recipe.
6. **Mechanical migration:** Apply verified transformations in batches.
7. **Behavioral fixes:** Fix triaged findings by domain/owner.
8. **New-code gate:** Block new findings on sufficiently reliable rules.
9. **Legacy reduction:** Address the baseline by risk and plan.
10. **Release enforcement:** Require full scans/gates only once coverage and exception workflows mature.

### 10.1. Choosing a Representative Pilot

Do not pick only the easiest module if it lacks databases, concurrency, or frameworks used elsewhere. The pilot should contain:

- Several common patterns;
- Reproducible builds and tests;
- Relatively complete dependencies/classpath;
- Code owners ready to review;
- Positive/negative cases for critical rules.

Pilots measure accuracy and cost, not merely whether the tool starts up.

### 10.2. Batching Along Natural Boundaries

Split by:

- Module/service;
- Rule category (nullness, resources, SQL, API misuse);
- Package/owner;
- API migration version;
- Confidence and impact level.

Do not slice arbitrarily into 500-line batches if those lines cut across coupled changes. Every batch needs **an owner, scope, test plan, and rollback path**.

### 10.3. Do Not Change Analyzers and Code Simultaneously Without a Baseline

If one PR upgrades the analyzer version, enables 50 new rules, changes source level, runs autofixes, and edits code for findings, it becomes hard to tell whether findings vanished due to code fixes, changed rule semantics, or missing scope. Pin versions throughout a migration or perform a dedicated upgrade step running differential analysis on the same commit before applying fixes.

## 11. Batched Autofix Workflow

A repeatable workflow:

```mermaid
flowchart TD
    A["Select rule/recipe and module"] --> B["Pin tool, recipe, JDK, classpath"]
    B --> C["Dry-run and collect match/skip stats"]
    C --> D{"Preconditions reliable enough?"}
    D -->|"No"| E["Narrow scope or add models/tests"]
    E --> C
    D -->|"Yes"| F["Generate patch on dedicated branch"]
    F --> G["Review diff by transformation"]
    G --> H["Compile, test, rerun analyzer"]
    H --> I{"Results acceptable?"}
    I -->|"No"| J["Fix recipe/patch or rollback batch"]
    J --> C
    I -->|"Yes"| K["Commit, record provenance, and merge"]
```

### 11.1. Dry-Runs Are Not Rubber Stamps

Read the counts:

```text
matched: 820
applied: 790
skipped: 25
failed: 5
```

These numbers are examples. Understand **why 25 cases skipped** and **5 failed**. Skips may stem from unresolved types, unsupported syntax, or ambiguous overloads; those may be the trickiest code and must not be silently ignored.

### 11.2. Review Samples Before Repo-Wide Application

Sample:

- Simple cases;
- Different overloads/receivers;
- Nested expressions/lambdas;
- Generated code;
- Oldest source level;
- Modules with custom frameworks/models;
- Cases the recipe expects to skip.

Sample review verifies whether the recipe matches the right symbol kinds. If a sample is wrong, stop before producing thousands of edits.

### 11.3. Re-Run the Analyzer on the Same Profile After Each Batch

Expected outcomes go beyond dropping finding counts. Check:

- Did target rule findings vanish at the right spots?
- Did unrelated findings shift unexpectedly?
- Did scan health and target coverage hold steady?
- Did the fix introduce new findings?
- Does the report tie to the right commit?
- Do builds/tests pass at the right source/target versions?

### 11.4. Do Not Loop Recipes Infinitely to "Clean Up"

A non-idempotent recipe can keep mutating outputs across runs. If a second run still edits files, investigate:

- Ordering dependencies across recipes;
- Formatters running after codemods and re-editing code;
- One recipe generating patterns matched by another;
- Builds/code generators emitting fresh sources;
- Uninvalidated caches/indexes.

Re-run only once you know why and control execution order.

## 12. Handling Findings by Confidence and Impact

A legacy baseline can hold many warnings. Do not fix in file order or by easiest-first volume without weighing risk.

### 12.1. Triage Matrix

| Impact | Evidence/Confidence | Action |
|---|---|---|
| High | High | Prioritize immediate fix/mitigation with regression tests |
| High | Unknown | Investigate quickly, add models/traces, security review |
| Low | High | Batch into fixes by owner/category |
| Low | Low | Pilot/report-only; check FPs and rule config |

Severity, confidence, and priority may be defined differently across tools. Keep raw metadata alongside versioned internal mappings; never collapse every `High` into identical urgency.

### 12.2. Distinguishing FP, Accepted Risk, and Unresolved

- **Verified false positive:** evidence shows the bug path does not apply; fix model or add narrow suppression.
- **Real bug:** viable bug path exists; fix code or mitigate.
- **Accepted risk:** bug/risk persists yet has time-bounded approval.
- **Unresolved:** insufficient evidence; never auto-label FP.
- **Not analyzed:** scope/rule did not run or scan ended incomplete.

Never convert hard-to-fix alerts into suppressions just to reach zero warnings.

### 12.3. Prioritize Along the Bug Path, Not Just the Location

A SQL injection finding may traverse controllers, helpers, mappers, and repositories. Patching only the sink with context-mismatched encoding can silence the alert while leaving the vulnerability intact. Read the **source-sink trace**, sanitizer/binder contracts, and proper control points.

Similarly, an NPE on one line may stem from a flawed caller contract. Fixing at the boundary may beat scattering null checks at every dereference, yet requires checking all callers and API semantics.

## 13. Measuring Migration Outcomes

### 13.1. Finding Counts Are Insufficient

A migration wave can lower alert counts because:

- Rules were disabled;
- Modules were excluded;
- The analyzer failed to parse the source level;
- Missing classpath left call graphs incomplete;
- Scans timed out or ran partially;
- Suppressions became overly broad.

Track simultaneously:

| Group | Metrics |
|---|---|
| **Coverage** | Targets/modules/methods scanned; unresolved classes; skipped files |
| **Findings** | New, fixed, remaining, confirmed FP, accepted risk |
| **Quality** | Regression bugs, TP/FP/FN evidence, passing tests |
| **Process** | Review time, batch duration, conflict/revert rate |
| **Build** | Compile/test times, analyzer runtime, peak memory |
| **Governance** | Active waivers/suppressions, owners, and expiries |

### 13.2. Before-and-After Baselines

Example:

```text
Before:
  120 nullness findings
   35 resource findings
   12 security findings
  scan coverage: 100% required modules

After:
   65 nullness findings
   18 resource findings
    4 security findings
  scan coverage: 100% required modules
```

These numbers are illustrative. To conclude real improvement, know whether those 55 nullness, 17 resource, and 8 security findings disappeared due to **real fixes**, FP triage, or changed rules/scope. Confirmed FPs should be reported separately, not counted as bug fixes.

### 13.3. Tracking Regressions and Cost

A good autofix wave should not cause:

- Rising flaky test rates;
- Altered compile/runtime targets;
- Degraded API binary/source compatibility;
- Unusual spikes in merge conflicts;
- Build times exceeding SLA;
- Shrinking scan coverage;
- Rapidly growing unowned waivers/suppressions.

## 14. Testing Behavioral Changes: Contract First, Code Second

Before fixing a finding that could alter behavior, write down:

```text
Current behavior:
Expected behavior:
Inputs affected:
Outputs/exceptions affected:
Compatibility constraints:
Data migration implications:
Rollback plan:
```

### 14.1. Characterization Tests

If unsure how the current system handles an input, add a test describing current behavior before editing. For example:

```java
@Test
void legacyParserRejectsMissingQuantity() {
    assertThrows(
            NumberFormatException.class,
            () -> parseQuantity(""));
}
```

This is an illustrative JUnit 5 example. Afterwards, the product/domain owner can decide whether empty input should be rejected, treated as zero, or take a default. New tests express **the chosen contract**, instead of accidentally picking defaults while silencing warnings.

### 14.2. Necessary Boundary Tests

- Null, empty, whitespace-only;
- Unicode and encodings;
- Large/small values, overflows;
- Duplicates and ordering;
- Invalid inputs and exceptions;
- Timeouts/retries;
- Concurrent calls/races;
- Resource close/failure;
- Database transactions/rollbacks;
- Serialization/version compatibility.

Not every change needs all of these; pick tests matching affected contracts.

### 14.3. Before/After and Differential Behavior Testing

For semantics-preserving refactors, run identical inputs against old and new implementations in a test harness comparing outputs/exceptions/side effects. This works well for parsers, serializers, mappers, and business rules.

However, if the goal is **bug fixing**, old outputs may be wrong. Expected results must then come from requirements or an independent oracle, not the old implementation.

### 14.4. Contract/API Compatibility

When modifying public methods, check:

- Signatures, checked exceptions, and generic types;
- Nullness annotations and documented preconditions;
- Serialization formats;
- HTTP response/status/error schemas;
- Database schemas/queries;
- Behavior of legacy clients.

Internal refactoring may preserve APIs, yet altering method contracts or exception types is a behavioral/API change needing proper review.

## 15. Splitting Batches in Git: Review, Revert, and Bisect

### 15.1. Commit Messages Must State Intent

For example:

```text
chore: normalize Java formatting
refactor: migrate deprecated date API usage
fix: preserve null contract in order quantity parsing
fix(security): bind user input in customer lookup
```

These are illustrative conventions. What matters is commit messages telling readers **the change type and objective**.

### 15.2. Scoped Reverts

When a formatting batch is standalone, it can be reverted without undoing bug fixes. When a PR mixes formatting and behavior changes, a partial revert can cause conflicts or break compilation.

Before merging large batches:

1. Confirm the PR/commit can be reverted independently;
2. Do not let later batches depend on unmerged outputs of earlier ones without documenting it;
3. Preserve migration ordering and dependencies;
4. Verify reverts/rollbacks for high-impact changes.

### 15.3. Git Blame and Rename Detection

Formatting commits can point `git blame` to the normalization commit. Some systems let `blame` ignore formatting commits, yet require saving that commit hash and checking your review tools.

Rename detection relies on similarity heuristics; renaming and reformatting entire files at once can defeat Git rename tracking. Separating renames from formatting keeps history clearer.

### 15.4. Do Not Rewrite History Once Others Depend on the Branch

Force-pushes/rebases make sense on personal branches, yet migration batches already merged/cherry-picked elsewhere need coordination. Record commit IDs and migration sequences so teams know what to rebase or apply.

## 16. Handling Generated Code, Vendored Code, and Dependencies

Not every file in a repository is maintained directly by the team.

| Code Type | Handling Approach |
|---|---|
| **Generated source** | Fix the source generator/schema/recipe; avoid patching generated output that gets overwritten |
| **Vendored code** | Check licenses/upstream policy; may need upstream patches or controlled exclusions |
| **Third-party dependency** | Upgrade/replace the dependency; never edit JARs in caches directly |
| **Test fixtures** | Retain intentionally unsafe code if testing scanners; label clearly and scope separately |
| **Migration scripts** | Check compatibility with existing data and deployment ordering |
| **Generated API clients** | Fix generator config/spec and regenerate with pinned versions |

### 16.1. Generated Code Can Still Serve as Analysis Context

You may exclude generated files from style reporting to cut noise, without necessarily omitting them from call graphs/data flow. If an auto-generated mapper passes request data to a SQL sink, the analyzer needs mapper bodies or summaries to see the bug path.

### 16.2. Do Not Edit Dependency Caches as Source

If SpotBugs or an analyzer reports a bug inside a library, identify its artifact coordinates/version and upstream status. Typical remedies are upgrading the dependency, replacing the library, configuring models, or issuing a time-bounded waiver. Editing JARs in local Maven caches produces irreproducible changes.

## 17. When Should Suppressions Be Used Instead of Immediate Fixes?

Suppressions may be needed when:

- A finding is verified as a false positive;
- A framework contract is not yet modeled by the analyzer;
- A generated code area cannot be edited directly yet has compensating controls;
- A formal risk acceptance exists while awaiting a fix.

Never use suppressions to substitute for:

- An unreviewed recipe;
- An untested API migration;
- A broken scanner or missing classpath;
- A finding lacking sufficient evidence;
- A batch migration failing the build.

### 17.1. Distinguishing False Positive from Accepted Risk

| Case | Nature | Appropriate Record |
|---|---|---|
| Analyzer warns NPE yet contract proves non-null receiver | False positive | Evidence-backed suppression/model correction |
| SQL injection is real yet needs time to fix | Accepted risk | Waiver, owner, expiry, mitigation |
| Module not scanned | Not analyzed | Scan gap; do not suppress finding |
| API lacks model so trace is unclear | Unresolved | Review/model task |

### 17.2. Time-Bounded Exceptions

A waiver needs:

- Accountable owner;
- Risk-appropriate approver;
- Specific scope/rule/finding;
- Rationale and evidence;
- Expiration/review date;
- Compensating controls;
- How to verify once fixed.

When recipes/rules/tool versions change, check whether waivers still apply to new findings; never automatically carry broad waivers across every finding of a rule.

## 18. Connecting Migrations to Build, IDE, and CI

### 18.1. IDE: Quick-Fixes at the Point of Editing

IDEs work well for:

- Showing findings at exact source locations;
- Small quick-fixes with previews;
- Symbol-aware renames/refactors;
- Displaying contracts or rule docs;
- Re-running inspections on the edited file/module.

Yet a passing quick-fix in an IDE does not prove the whole repository is fixed. IDEs may use different JDKs, classpaths, generated sources, or analyzer profiles than CI. On commit, CI must still verify **the exact build configuration and full required scope**.

### 18.2. Build: Preserving Versions and Task Ordering

Maven/Gradle should pin plugin/recipe versions and configure analyzers for source release, classpath, and modules. Typical steps needed:

1. Resolve dependencies;
2. Generate sources if needed by the analyzer;
3. Compile if the analyzer reads bytecode;
4. Run analyzers/recipes in the proper phase;
5. Save reports and diagnostics;
6. Run tests;
7. Evaluate quality gates.

Not every analyzer requires compilation upfront; source-only checks can run earlier. Follow the plugin's actual dependency graph.

### 18.3. CI: Separating Report-Only, Autofix Proposals, and Gates

A pipeline can look like:

```text
PR validation:
    compile + tests
    static analysis report
    show findings and suggested fixes
    block only on trusted new-code rules

Scheduled migration job:
    run codemod dry-run
    produce patch/artifact
    require human review before applying

Release validation:
    complete required scans
    verify waivers/suppressions
    enforce release policy
```

**Do not let CI auto-commit semantic patches straight to the main branch** without explicit review/approval workflows. It can generate patch artifacts/branches, yet code edits must still undergo review and checks per repository policy.

### 18.4. Autofix-on-Save and Autofix-on-Build

Automatic autofix in IDE/on-save can be handy for formatters and rules with unambiguous semantics. For behavioral changes, prefer previews or separate proposals. If builds mutate sources themselves, be careful:

- Builds are no longer purely reproducible from source checkouts;
- CI can pass on a modified workspace while the PR lacks the patch;
- Artifacts may no longer match the commit SHA;
- Developers struggle to tell what code was actually built.

In CI, prefer **check mode** to verify sources are normalized; if auto-applying is needed, emit patch artifacts and require review before merging.

## 19. Controlling Compatibility and Rollout

### 19.1. Public APIs and Consumers

Behavioral changes can impact:

- Java callers in other modules/repositories;
- REST/GraphQL clients;
- Message consumers/producers;
- Serialized objects and persisted data;
- Plugins/extensions;
- Scripts or batch jobs;
- Downstream libraries consuming binary artifacts.

Before merging, identify internal/external consumers and how compatibility is tested. When altering APIs, consider deprecation windows, adapters, or versioned endpoints.

### 19.2. Databases and Persisted Data

A bug fix altering queries or mappings can affect data:

- Changing null/empty handling;
- Altering collation/case normalization;
- Shifting sort orders;
- Changing precision/scale during parameter binding;
- Altering transaction boundaries;
- Changing migration/backfill logic.

Verify against realistic data in safe environments, migration scripts, rollback/forward-fix paths, and compatibility across concurrently running app versions.

### 19.3. Feature Flags and Staged Rollouts

For major behavioral changes, roll out via:

1. Deploy code supporting both old and new behavior;
2. Enable feature flags in test/staging environments;
3. Monitor metrics/logs;
4. Gradually ramp by tenant/traffic/module;
5. Keep rollback or flag-off paths ready;
6. Remove compatibility paths on schedule once stable.

Not every bug fix needs a feature flag. Use them only when risk, blast radius, or reversibility justifies the extra operational mechanism.

### 19.4. When Rollbacks Are Not Simple

If a migration changed schemas, wrote data in new formats, or altered public APIs used by consumers, reverting code alone may fall short. Distinguish:

- **Code rollback:** revert commit;
- **Config rollback:** toggle flag off or restore config;
- **Data rollback:** restore/transform data;
- **Forward fix:** ship another fix forward when rollback is unsafe.

Before deploying a data-impacting behavioral change, write the rollback/forward-fix plan upfront.

## 20. Example Migration Plan for a Legacy Java Service

Suppose the `Orders` service has:

- Java source level 11;
- 180 modules/package groups;
- Many nullness and resource warnings;
- Several string-concatenated SQL queries;
- Inconsistent formatting;
- Database integration tests runnable in CI.

### 20.1. Phase A: Inventory and Baseline

Record commit, JDK, build wrapper, dependency versions, analyzer/ruleset, and scope. Run report-only with verified scan completeness. Triage high-evidence SQL injection and resource leaks first; do not rush to auto-fix all nullness warnings.

### 20.2. Phase B: Normalize Presentation

Lock a Java 11-compatible formatter, dry-run, sample-check, and open a formatter-only PR. Run compile, unit tests, and inspect diffs. Notify long-lived branches to minimize merge conflicts.

### 20.3. Phase C: Safe Codemods

Select a fixture-backed recipe to replace deprecated APIs. Pilot on `Orders`, inspect receivers/overloads and skipped cases. Once solid, batch by package/module; record recipe versions, counts, and reports.

### 20.4. Phase D: Domain Behavioral Fixes

SQL injection: switch parameter values to bind parameters, keep dynamic identifiers inside proper allowlists, and verify DB integration tests.

Resource leaks: clarify ownership, add `try-with-resources` for method-opened resources, and verify exception/suppressed behavior.

Nullness: determine contracts at every boundary; never default null to zero/empty blindly. Add tests for null, empty, and invalid inputs.

### 20.5. Phase E: Enable Gates

Once rules have positive/negative fixtures and complete scans, enable new-code gates for trustworthy security/correctness groups. Keep legacy baselines owned with reduction plans. Expand rule categories based on confidence and fix capacity.

### 20.6. End-of-Phase Evidence

```text
baseline and final report revisions
formatter/tool/recipe versions
PRs grouped by change type
tests and build results
finding disposition: fixed / FP / accepted risk / unresolved
scan coverage and diagnostics
rollback/forward-fix notes for behavior changes
```

Never rely on "warnings reduced by 80%" as sole proof. Know **which warnings were genuinely fixed, which were reclassified, and whether coverage stayed intact**.

## 21. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Mixing formatter and behavior fixes | Diffs hard to review, hard to revert | Split PRs/commits by goal |
| Treating every autofix as safe | Unintended contract changes | Review preconditions/postconditions |
| Using regex on Java syntax | Corrupts wrong overloads, comments, strings | Use AST/type-aware codemods when needed |
| Picking arbitrary null defaults | Business bugs, data loss | Establish contracts before fixing |
| Running recipes repo-wide at once | Wide breakage, hard to isolate | Pilot and batch with bounds |
| Ignoring skipped transformations | Hardest modules go unaddressed | Report skipped/failed and assign owners |
| Changing tools/rules/source level at once | Unclear why findings changed | Pin versions or use differential baselines |
| Turning off rules to make CI green | False negatives and hidden debt | Triage, narrow suppressions, justified gates |
| Treating empty reports as clean | Failed/partial scans misinterpreted | Check health and coverage |
| Editing generated output | Overwritten on regeneration | Fix generators/schemas |
| Editing JARs in local cache | Irreproducible in CI/other machines | Upgrade dependencies or fix upstream |
| Reverting code while forgetting data/schemas | Incompatible data | Maintain rollback/forward-fix plans |
| Running only happy-path tests | Regressions on null/exception/concurrency | Test contracts and edge paths |
| Not saving recipe provenance | Hard to audit/reproduce | Pin and record tool/recipe/config versions |

### 21.1. Signals to Stop a Batch

Stop and investigate if:

- Match counts spike unexpectedly compared to dry-run;
- Recipes edit out-of-scope files;
- Compiler errors rise;
- Unrelated findings vanish in bulk;
- Scan completeness drops;
- Test behavior shifts outside target scope;
- Suppressions get inserted automatically without review;
- A batch cannot be reverted independently.

Never keep running a recipe merely because it already touched many files.

## 22. Worked Exercises with Answers

### Exercise 1. A PR with Multiple Change Types

A PR modifies 1,500 files: a formatter adjusts indentation, a recipe swaps deprecated APIs, and a developer adds null defaults and alters error handling.

**Question:** Which groups should it be split into?

**Answer:** Split formatter-only, verified API codemods, nullness fixes, and behavior/error-contract changes. Each group needs separate proof: token/compile checks, recipe fixtures, null contract tests, and integration/API compatibility tests. Never use line count to judge risk.

### Exercise 2. Automated Recipe Requiring No Review

A recipe labeled "safe modernization" replaces every `trim()` with `strip()` across 900 files.

**Question:** Can this be treated as a mechanical change?

**Answer:** Not by default. Both APIs have different whitespace rules and source/API requirements. Resolve receiver types and source levels properly, test Unicode/boundaries, and batch with review.

### Exercise 3. Null Guard Using Zero

An autofix turns `Integer.parseInt(raw)` into `raw == null ? 0 : Integer.parseInt(raw)`.

**Question:** Why could this introduce a new bug?

**Answer:** Null may mean missing/invalid/default-from-config. Returning zero alters domain behavior. Determine contracts and test null/empty/invalid inputs per business requirements before picking a handler.

### Exercise 4. Formatting and Renaming Together

A batch renames 80 classes and reformats the entire repo; Git shows numerous file deletes/adds.

**Question:** What should be done to keep reviews readable?

**Answer:** Separate structural renames/refactors from formatter commits if possible. Check rename detection, compile, and keep history clear. If coupled in one PR by dependencies, split commits and review commit by commit.

### Exercise 5. Regex Editing Method Names

A script swaps every `.trim()` for `.strip()`, including classes defining custom `trim` methods.

**Question:** How do you prevent mis-edits?

**Answer:** Use an AST/type-aware codemod checking receiver types and method symbols. Add negative fixtures for custom types, comments/strings, and older source levels; dry-run to inspect skipped/ambiguous matches.

### Exercise 6. Dry-Run Has Many Skips

A recipe matches 1,000 sites, applies 700, skips 280 due to unresolved types, and fails 20.

**Question:** Should the batch count as a success because 700 sites were fixed?

**Answer:** Not yet. Classify the remaining 300 cases, identify missing modules/classpath and failure reasons. Never silently drop the hardest sites; save a manifest and handle separately.

### Exercise 7. Try-With-Resources

An autofix replaces `try/finally` with `try-with-resources`.

**Question:** Why are exception-path tests required?

**Answer:** Primary and suppressed exception handling differs. Verify exceptions from the body, exceptions from `close`, ownership, and closing order across multiple resources. This change can affect observable behavior.

### Exercise 8. SQL Placeholders and Dynamic Identifiers

A developer switches customer name values to `?`, yet table names are still concatenated from request inputs.

**Question:** Is SQL injection completely eliminated?

**Answer:** Not necessarily. Placeholders bind values only, never table/column identifiers. Dynamic identifiers require allowlists or safe query designs; tests must cover full statements and all data sources.

### Exercise 9. Formatter Fails Snapshot Tests

After a formatter-only PR, 200 snapshot tests fail because text outputs have different whitespace.

**Question:** Should all snapshots be updated immediately?

**Answer:** First determine whether snapshots check presentation or behavior. If output contracts shifted unintentionally, the formatter was no longer purely mechanical. Update snapshots only after reviewing content and ensuring no regressions are masked.

### Exercise 10. Findings Vanish After Exclusions

After migration, security findings drop by half while the generated mapper module was excluded from analysis context.

**Question:** Can you conclude security improved?

**Answer:** No. Reduced coverage can sever source-sink paths and create false negatives. Keep generated code as context where needed, verify scan health, and compare identical scopes before/after.

### Exercise 11. Upgrading Analyzer and Editing Code Simultaneously

One PR upgrades the analyzer version, enables new rules, and applies 300 autofixes.

**Question:** What makes reviewing difficult?

**Answer:** You cannot tell whether findings changed due to analyzer semantics, rule scope, or code fixes. Run differential checks on the same commit, pin versions during migrations, or separate analyzer upgrades with a baseline.

### Exercise 12. False Positive and Accepted Risk

Finding A is proven an FP; finding B is a real SQL injection that cannot be fixed in the current release.

**Question:** How should both findings be handled?

**Answer:** A can be narrowly suppressed or have its model fixed with evidence. B needs a risk waiver with owner, approver, expiry, and mitigation. Never mark B as FP just to make dashboards green.

### Exercise 13. Non-Idempotent Recipe

Running a recipe a second time modifies 300 files already touched in the first run.

**Question:** What should be done?

**Answer:** Halt the batch and investigate recipe ordering, formatters, generated sources, cache invalidation, or self-triggering patterns. Idempotence does not prove correctness, yet lacking idempotence demands explanation before repeating runs.

### Exercise 14. Unclear Resource Ownership

The analyzer flags a method not closing an `InputStream` parameter.

**Question:** Should `close()` be auto-inserted inside the method?

**Answer:** Not before determining ownership. The caller may own the stream and close it later; closing inside the callee can break callers. Check contracts/API models and lifecycle tests.

### Exercise 15. Baseline Drops Due to Scan Timeout

After a fix wave, reports show fewer findings, yet logs show an analyzer timed out on half the modules.

**Question:** Can migration be declared complete?

**Answer:** No. Incomplete scans cannot prove findings were fixed. Re-run with full scope, record diagnostics, and compare matching rules/profiles/commits.

### Exercise 16. Reverting a Behavioral Change

A behavioral change deployed and wrote data in a new format; reverting code breaks older app versions trying to read that data.

**Question:** Why was a Git-revert-only rollback plan insufficient?

**Answer:** Data/schemas changed and are not backward compatible. Plan data rollbacks, dual-read/dual-write, or forward-fixes upfront before deployment.

### Exercise 17. Package Rename and Reflection

A codemod updates package/class references yet misses string class names loaded via reflection.

**Question:** Why can AST renames still fall short?

**Answer:** Reflection strings, config files, serialization names, and framework conventions can sit outside symbol references tracked by refactoring engines. Run extra searches, integration tests, and runtime config checks.

### Exercise 18. Slicing Batches by 500 Lines

A team splits 10 PRs at exactly 500 changed lines each, yet one PR leaves callers and callees out of sync.

**Question:** Is splitting this way good?

**Answer:** Not necessarily. Batch boundaries should follow natural module/owner/rule/dependency lines to form buildable/testable units. Diff size never replaces coherence.

### Exercise 19. CI Mutates Sources Automatically

CI runs a formatter in write mode; builds pass yet no patch was committed to the PR.

**Question:** What is wrong with provenance?

**Answer:** Artifacts were built from a modified workspace while commit source still differs. Use check mode or emit reviewed patch artifacts/commit proposals; confirm artifacts match exact source revisions.

### Exercise 20. Plan for a Legacy Module

A module has 500 style warnings, 40 nullness warnings, 3 SQL injection findings, and lacks database tests.

**Question:** Where should work begin?

**Answer:** Capture baseline/scan health; triage the 3 SQL findings and add DB characterization/integration tests; normalize style in a separate mechanical PR; fix nullness by contract; enable new-code gates for verified rules. Never let 500 style warnings obscure security risks.

## 23. Checklist Before Merging a Migration Batch

1. **Goal:** Does the PR state one primary goal and change category?
2. **Baseline:** Are pre-change commit, JDK, tool/rule versions, scope, and scan health saved?
3. **Classification:** Are mechanical, autofix, bug fix, and behavior changes separated?
4. **Recipe:** Are versions, preconditions, postconditions, dry-run, and counts recorded?
5. **Scope:** Were only intended targets edited; do skipped/failed cases have owners?
6. **AST/types:** Did the recipe resolve types/overloads/symbols properly when semantics depend on them?
7. **Idempotence:** Do re-runs avoid unintended further edits?
8. **Formatting:** Are formatter-only edits isolated from logic with pinned configs?
9. **Contract:** Were null/default/exception/resource/API/DB behaviors defined upfront?
10. **Tests:** Are positive, negative, edge, exception, and integration tests appropriate?
11. **Compatibility:** Were source level, target bytecode, public APIs, and consumers verified?
12. **Generated/dependency:** Were generator/upstream sources fixed properly rather than patching caches?
13. **Suppression:** Are FP and accepted risk distinguished; do exceptions have scope/owner/expiry?
14. **Analyzer rerun:** Same profile and full required scope; are new/disappeared findings explained?
15. **Build/CI:** Were artifacts built from the right commit/source; are reports and diagnostics saved?
16. **Diff review:** Can each change group be understood and behavioral parts identified?
17. **Git history:** Can commits/PRs be reverted or bisected by batch?
18. **Rollout:** Are compatibility, feature flags, or staged rollouts included where risk demands?
19. **Rollback:** Were code, config, and data rollback/forward-fix plans considered?
20. **Owner:** Does every batch, waiver, and unresolved finding have an accountable owner?

## 24. Summary

1. **Bulk changes, autofixes, and behavioral changes carry different risks**; classify by actual impact, not by whether a machine or human created the diff.
2. **Formatting/import cleanup** should be isolated into mechanical batches using pinned formatters/versions and checked for unintended semantic shifts.
3. **Codemods/recipes** require preconditions, type/AST resolution, dry-runs, scope, idempotence, provenance, and postconditions; automation never replaces review accountability.
4. Transformations like null defaults, `requireNonNull`, SQL parameterization, `try-with-resources`, `trim/strip`, and collection APIs can change behavior/contracts and require targeted tests.
5. **Baselines, characterization tests, and tool versions** distinguish legacy bugs, new regressions, and analyzer/profile shifts.
6. Splitting PRs/commits by goal simplifies review, rollback, blame, and bisect, while keeping coupled edits inside buildable units.
7. **Findings need triage by impact and evidence**; FP, accepted risk, unresolved, and not analyzed must never be merged together.
8. Generated code, vendored code, and dependencies must be addressed at their real sources; generated implementations may still be needed as analysis context.
9. CI/IDE/build workflows should separate reports, autofix proposals, and gates; artifacts must tie to exact source commits.
10. A good migration tracks **findings, coverage, tests, behavior, performance, suppressions, and rollback readiness**, not merely reduced warning counts.

**Conclusion:** Separating bulk changes, automated fixes, and behavioral changes lets legacy projects adopt static analysis in a reviewable, controllable way. Normalize presentation in dedicated batches, apply codemods after verifying preconditions, and address bug/contract fixes with tests and business review. When every batch has a baseline, provenance, owner, evidence, and rollback path, teams can shrink quality debt step by step while protecting application behavior, data, and release reliability.
