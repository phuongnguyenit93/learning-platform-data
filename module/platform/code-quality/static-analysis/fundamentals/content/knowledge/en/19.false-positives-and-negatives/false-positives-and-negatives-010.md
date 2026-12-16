# Evaluating Consequences of Disabling Rules, Excluding Files, or Narrowing Analysis Scope

> **Context:** This lesson belongs to the **False Positives and Negatives** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module builds foundations in static analysis of Java source code and bytecode—CFGs, data flow, abstract interpretation, bug and security rules, false positive identification, and integrating analyzers into IDEs, builds, and CI. This lesson focuses on a high-impact operational decision: **when a development team disables a rule, excludes files, or shrinks scan scope to cut noise or runtime cost, what detection capability are they giving up?**

**Core thesis:** *Fewer warnings* can come from better code, more accurate models, **or because the tool no longer observes part of the bugs**. You cannot conclude "quality improved" solely from dashboard issue counts.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **disabling a rule**, **lowering severity**, **suppressing one warning**, **excluding files/paths/modules**, and **narrowing analysis by scope, depth, or run mode**.
2. Explain the impact of each intervention on **true positives**, **false positives**, **false negatives**, proof scope, and trace quality.
3. Compute and interpret **precision** and **recall** on labeled sample sets, recognizing how dropping issues can hurt recall.
4. Analyze Java examples involving null dereference, multi-module SQL injection, resources, and generated code to spot blind spots caused by exclusions.
5. Distinguish **whole-program**, **single-module**, **changed-files**, **new-code**, **diff-only**, and **incremental** scans without assuming they are equivalent.
6. Assess consequences of missing bytecode, dependencies, call graphs, source/sink/sanitizer models, and budget overruns.
7. Design **least-invasive** noise reductions with owners, evidence, expirations, removal triggers, and compensating controls.
8. Interpret IDE/build/CI outputs and write honest risk reports detailing **what was and was not checked**.

## 2. Three Similar-Looking Decisions That Lose Different Information

Imagine an analyzer running the following rules on a Java project:

- `NULL_DEREFERENCE`: detects dereferences of potentially `null` references;
- `SQL_INJECTION`: finds untrusted input paths reaching SQL sinks;
- `RESOURCE_LEAK`: detects resources that may not be closed;
- `ARRAY_BOUNDS`: finds potentially out-of-bounds array accesses;
- `STYLE_JAVADOC`: checks an API documentation convention.

These are **illustrative rule names**, not official rule IDs from SpotBugs, PMD, Sonar, or any specific product.

Three types of changes:

1. **Disabling `NULL_DEREFERENCE` project-wide:** the scanner may still read the code yet **stops emitting results for that rule** wherever it previously checked.
2. **Excluding `src/main/java/com/example/legacy/**`:** a set of files/classes may stop being checked by **multiple rules**; losses can extend far beyond the noisy warning category.
3. **Scanning only changed files:** unchanged files can still matter for call graphs, taint flows, contracts, and existing risks; results focus on newly edited regions rather than all code.

Exact effects depend on the analyzer: some tools still use excluded files as **interprocedural context** while hiding findings inside them; others omit those files/classes from modeling entirely. Read the **semantics of the exclude option** before predicting exact consequences.

### 2.1. Impact Matrix

| Intervention | What Usually Changes? | Information Gaps to Verify |
|---|---|---|
| **Disable a rule** | Rule stops generating/counting issues | Real bugs of that rule's property are missed |
| **Lower severity** | Finding priority or gate behavior changes | Do users/CI still see findings? Does the gate skip them? |
| **Suppress in one place** | One specific finding/pattern is hidden | Does suppression mask new bugs at the same site? |
| **Exclude file/path** | Region not scanned or not reported | Do other rules lose coverage? Does data flow across it break? |
| **Exclude module/dependency** | Component outside analysis graph | Are call graphs, library summaries, and runtime paths missing? |
| **Scan changed files** | Reporting limited to edits | Are old bugs and interactions between new and old code detected? |
| **Scan only new code** | Gate focuses on new issues per baseline | Old issues persist; is baseline matching accurate? |
| **Reduce call depth/path budget** | Fewer paths or contexts explored | Do long paths, loops, or recursion turn into `unknown`? |
| **Abort engine on timeout** | Part of analysis never finishes | Does the report state incomplete or stay silent? |

**Note:** "Not emitting warnings" and "not analyzing code" are not always identical. Some tools still analyze files for data flow while hiding issues; others drop files from the call graph outright. Confirm via docs and tests for the exact version.

## 3. Starting from Definitions of TP, FP, and FN

To evaluate configuration changes, you need a set of real bugs verified by **explicit criteria**. Notation:

- **TP – true positive:** a warning pointing to a real violation of the checked property;
- **FP – false positive:** a warning where no violation occurs, or the rule's defined policy criteria are not met;
- **FN – false negative:** a real defect within the evaluation scope that the reporting system fails to surface;
- **TN – true negative:** a non-bug case not warned on.

Terms must be applied on the **same counting unit**: unique bug, source location, issue, method, or test case. One bug can spawn multiple warnings; never mix counting units casually.

### 3.1. Two Key Ratios

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

- **Precision:** among emitted warnings, what fraction reflect real bugs?
- **Recall:** among real bugs in the ground-truth set, what fraction were detected?

When a denominator is 0, record the ratio as **undefined by formula**, rather than entering 100%.

### 3.2. Example: Cleaner Dashboard yet More Missed Bugs

Suppose an internal benchmark has **12 verified real bugs**. Under initial configuration:

```text
TP = 9
FP = 6
FN = 3

Precision = 9 / (9+6) = 60%
Recall    = 9 / (9+3) = 75%
Total findings = 15
```

Rule `X` is considered "noisy": it produces **1 TP** and **5 FPs** on the same benchmark. Disabling `X` while keeping other rules unchanged:

```text
TP = 8
FP = 1
FN = 4

Precision = 8 / (8+1) ≈ 88.9%
Recall    = 8 / (8+4) ≈ 66.7%
Total findings = 9
```

| Metric | Before Disabling X | After Disabling X |
| --- | ---: | ---: |
| Warnings | 15 | 9 |
| TP | 9 | 8 |
| FP | 6 | 1 |
| FN | 3 | 4 |
| Precision | 60% | ≈ 88.9% |
| Recall | 75% | ≈ 66.7% |

**How to read:** precision rises because remaining warnings carry less noise, yet **a real bug previously caught is now unreported**. Teams watching only total issues or precision miss the recall drop.

This is a **hypothetical calculation example** with labeled bugs and non-interacting rules. In practice, changing rules/scan scope can also shift call graphs, summaries, or resource budgets, so TP/FP/FN can interact in more complex ways.

### 3.3. Reducing FPs Need Not Cause FNs, yet Must Not Be Assumed Harmless

If a specific finding is proven **infeasible**, suppressing that exact finding may remove only an FP. However:

- The rule may detect **real bugs elsewhere**;
- The same location may introduce a new bug in a later commit;
- Overly broad suppression configs can mask many events;
- When rule versions change, the old FP cause may already be fixed;
- CI reports may lose visibility into existing risks.

Hence, *"we should address FPs"* does not mean *"we should disable the rule everywhere."*

## 4. When Does Disabling a Rule Completely Increase Risk?

Example:

```java
import java.util.Map;

final class RegistrationService {
    static int userNameLength(Map<String, String> form) {
        String name = form.get("userName");
        return name.length();
    }
}
```

If `form` is non-null yet lacks `userName`, `Map.get` can return `null` and `name.length()` throws `NullPointerException`.

An enabled nullability checker can warn here.

### 4.1. What Happens When the Null-Dereference Rule Is Disabled?

The runtime situation still exists in code:

```text
input form = {}
  -> form.get("userName") = null
  -> name.length()
  -> NullPointerException
```

Disabling the rule **does not alter Java runtime**. It only removes visibility via that static analysis channel.

If a team fixes an FP in another class by disabling the rule project-wide, they can miss:

- Unguarded dereferences in new controllers;
- Nullable returns from repositories in another service;
- Null array/collection elements;
- Uninitialized instance fields;
- Nullable data flowing across calls.

Other bugs might still be caught by tests, compilers, or other rules; hence do not claim *all* NPEs will be missed. More accurately: **one defect-detection control layer has been removed**.

### 4.2. Fixing Code by Contract Instead of Disabling the Rule

If `userName` is required:

```java
static int userNameLength(Map<String, String> form) {
    if (form == null) {
        throw new IllegalArgumentException("form is required");
    }

    String name = form.get("userName");
    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("userName is required");
    }
    return name.length();
}
```

If the contract permits a missing name and specifies a default, handling differs. **Do not insert arbitrary guards just to silence the scanner**; follow API and business contracts.

### 4.3. When Might Disabling a Rule Be Reasonable?

Global rule disablement can be considered when it is proven that:

- The rule **does not match project standards** (e.g., a convention the organization does not follow);
- The detector has a very high FP rate while its TP detection value on the codebase has been measured;
- The rule completely or nearly completely overlaps another control with equivalent proven coverage;
- Operational cost vastly outweighs value and compensating controls exist;
- The decision is approved, version-pinned, and **scheduled for re-review**.

"Annoying rule" or "red PR" alone is never sufficient grounds to disable a critical security rule.

## 5. Disabling Rules, Lowering Severity, Removing from Gates, and Suppressing: Four Distinct Effects

Suppose a rule reports potential null dereferences in several places.

### 5.1. Disable Rule

```text
Rule NULL_DEREFERENCE: disabled
```

Depending on the product, the rule stops running or its output is omitted from reports. **Detection capability for that rule is lost or hidden.**

### 5.2. Lower Severity

```text
Rule NULL_DEREFERENCE: severity = INFO
```

If the tool still emits findings, the team retains visibility yet may pay less attention or stop failing gates. This can reduce disruption compared to disabling, **provided an owner actively tracks the backlog**.

### 5.3. Keep Rule Active Without Blocking PRs

```text
Run rule on CI
Publish findings
Quality gate blocks only accepted high-confidence rules
```

This keeps warnings available for periodic triage. The risk is issues getting ignored without backlog tracking, reminders, and owners. **Having information without action** still causes real harm.

### 5.4. Suppress a Specific Finding

Depending on the engine, a suppression can bind to a class, method, source line, rule ID, or fingerprint.

Example **illustrating intent**, not valid syntax for every tool:

```text
Suppress:
  rule: NULL_DEREFERENCE
  location: ReportAssembler.renderFixedBanner
  reason: Proven path guard; analyzer merges mutually exclusive conditions
  evidence: test + control-flow argument
  owner: team-reporting
  expires: 2027-03-31
```

This is a conceptual record, **never paste directly into production configs**. Check exact syntax and matching behavior per tool.

### 5.5. Preferred Noise-Reduction Order

1. **Verify the warning:** real bug, technical FP, policy mismatch, or incomplete?
2. **Fix real bugs** per contract.
3. **Improve precision** by fixing models, truthful annotations, or explicit guards/invariants.
4. **Narrowly suppress** a proven FP with documented rationale.
5. **Adjust gate/severity** under policy so PRs aren't blocked while findings still get reviewed.
6. **Disable the rule globally** only after coverage impact is measured and risk acceptance is recorded.

This is governance guidance, not an absolute sequence for every rule type. For instance, an inapplicable style rule can be disabled right after confirming policy.

## 6. Excluding Files: Can Drop Multiple Rules at Once

Suppose a repository has:

```text
src/main/java/com/acme/web/OrderController.java
src/main/java/com/acme/domain/OrderService.java
src/main/java/com/acme/data/OrderRepository.java
src/main/java/com/acme/legacy/LegacySqlBuilder.java
src/test/java/com/acme/OrderServiceTest.java
```

A team excludes:

```text
src/main/java/com/acme/legacy/**
```

because `legacy` has many style and nullability warnings.

**Core question:** Does the exclusion only hide issues inside that folder, or does it also remove all methods in that folder from the **data-flow/call graph** used by other security rules?

If `LegacySqlBuilder` sits on the data chain from HTTP to SQL execution, the impact can far exceed the saved style warnings.

### 6.1. Java Example: Helper Excluded from Scan Area

```java
// Web layer
final class OrderController {
    static String orderByQuery(String sortByFromRequest) {
        return LegacySqlBuilder.buildOrderQuery(sortByFromRequest);
    }
}

final class LegacySqlBuilder {
    static String buildOrderQuery(String sortBy) {
        return "SELECT id FROM orders ORDER BY " + sortBy;
    }
}
```

Suppose the caller passes the return to a SQL execution API. `sortByFromRequest` is untrusted and the helper concatenates it directly into a **SQL identifier/expression** position.

If the helper is dropped from analysis altogether, the analyzer can fail to see **where input enters SQL syntax** or lack a return summary, breaking the source-to-sink path.

### 6.2. Do Not Assume Every Analyzer Breaks the Flow

Some tools still:

- Analyze the helper to build the call graph while omitting issues inside excluded files;
- Use the helper's bytecode as context;
- Apply built-in summaries for returns and sinks;
- Or treat unresolved calls as `Unknown` and warn conservatively.

Therefore, rather than asserting "excluding file X always causes FNs," **verify the engine's exclusion semantics** and test a concrete source-to-sink path.

### 6.3. Business-Appropriate Fix Quality

For sort-column selection, do not merely cap length or strip quotes. Map inputs to an **allowed set of constant column names**:

```java
static String allowedSortColumn(String requested) {
    if ("created".equals(requested)) {
        return "created_at";
    }
    if ("total".equals(requested)) {
        return "total_amount";
    }
    throw new IllegalArgumentException("unsupported sort column");
}

static String buildOrderQuery(String requested) {
    return "SELECT id FROM orders ORDER BY "
            + allowedSortColumn(requested);
}
```

`PreparedStatement` placeholders bind **values**, not column names directly. API contracts must specify allowed sort keys and how invalid keys fail.

### 6.4. Do Not Exclude by "Noise" While Ignoring Criticality

A noisy `legacy` folder is often where technical debt accumulated. It can also hold critical data-handling code. Improving rules/triage by category is safer than hiding an entire directory simply due to high issue volume.

## 7. Excluding Generated Code: Right or Wrong Depending on Function

Generated code can include:

- DTOs, record-like methods, mappers;
- Client/server stubs from OpenAPI/protobuf;
- ORM metadata or bytecode enhancements;
- Code produced by annotation processors or template generators;
- Security adapters, serializers/deserializers;
- Build-generated code packaged into production artifacts.

A common choice is excluding `generated/**` from *style warnings*. This **can make sense** if style rules are not meant for machine-generated code and that code is deterministically regenerated.

However, disabling **all security checks** on generated code creates blind spots if generated code:

- Accepts client data at boundaries;
- Maps data with wrong access controls;
- Executes SQL queries or filesystem calls;
- Uses libraries with unsafe settings;
- Gets packaged into deployed runtime artifacts.

### 7.1. Distinguishing Exclusion Goals

| Exclusion Purpose | Potentially Reasonable? | What Must Be Checked |
| --- | --- | --- |
| Skip style rules on unedited generated files | Often reasonable | Rule checks style only; generator is deterministic |
| Omit findings in generated files while keeping call-graph edges | Possible | Tool supports these semantics without breaking source–sink flows |
| Remove generated code from SAST security flows | High risk | Does the code handle sensitive logic or create sources/sinks? |
| Skip files absent from release artifacts | Possible | Proven files are never compiled, packaged, or loaded at runtime |
| Skip test fixtures from production bug gates | Possible | Test code holds no real credentials/data and never runs in production |

### 7.2. "Generated Code" Does Not Replace "Does This Code Run?"

A machine-generated file still has runtime behavior. Being auto-generated **is not a security property**.

If generated code is ever hand-edited or the generator changes versions, directory-wide suppressions can hide newly introduced bug paths unnoticed.

## 8. Excluding Tests: Separating Production Execution from Pipeline Risks

An organization may choose:

```text
Scan production Java classes for runtime bug rules
Run separate policy for test sources
```

This reduces noise on rules targeting deployed artifacts only. Yet `src/test` is not always "harmless":

- Tests may contain real API keys/secrets committed by mistake;
- Integration tests may call real services or databases;
- Fixtures may hold sensitive data;
- Test helpers may be copied into production code;
- Test build plugins and code generation can have CI side effects.

Thus excluding `RESOURCE_LEAK` on test code does not mean **disabling secret scanning or dependency policies in tests**.

**Scoping rules by asset category** beats a blanket "skip all tests" rule when safety goals differ.

## 9. Scanning One Module Instead of the Whole Project: Risk of Breaking Interprocedural Paths

Consider a multi-module Java system:

```text
web-api
  -> user-service
      -> data-access
          -> JDBC
```

Data flow:

```text
HTTP request (web-api)
  -> UserService.findByName(input) (user-service)
  -> UserRepository.query(input) (data-access)
  -> Statement.executeQuery(sql)
```

If scanning only `user-service`:

- The HTTP source may lie out of scope;
- The JDBC sink may lie out of scope;
- Propagation segments across modules may still be read via dependency bytecode or summaries **if supported by the engine**;
- Yet you cannot assume the analyzer observed the complete source-to-sink route.

### 9.1. Three-Snippet Example

```java
// web-api
static void handle(String nameFromHttp, UserService service) {
    service.search(nameFromHttp);
}

// user-service
static final class UserService {
    void search(String input) {
        UserRepository.find(input);
    }
}

// data-access
static final class UserRepository {
    static void find(String value) {
        String sql = "SELECT id FROM users WHERE name = '" + value + "'";
        // Assume sql is passed to Statement.executeQuery here.
    }
}
```

If the analyzer has only `user-service` code and treats `UserRepository.find` as an opaque call, the taint path can be lost. If it conservatively propagates taint across unknown calls, it may emit less specific warnings. **How the engine handles unresolved external calls determines the exact impact.**

### 9.2. Distinguish "No Reports in Module" from "Module Unseen"

Different systems may:

- Analyze the full graph yet **report** only on files inside the module;
- Parse/index code solely within the module;
- Resolve dependencies without stepping into implementations;
- Rely on dependency summaries;
- Use versioned cached whole-program facts.

When inspecting a "project scope" setting, ask: does it restrict **reporting sites**, **graph-building inputs**, or **both**?

## 10. Changed Files, Changed Lines, and New Code Are Not Identical

Three scopes commonly seen in CI:

1. **Changed files:** analyze or report on files modified in the commit/PR.
2. **Changed lines:** attribute issues only to newly added/edited lines.
3. **New code period/baseline:** fail the gate only on issues deemed new by date, branch, fingerprint, or history.

These differ from:

4. **Whole-project analysis:** inspects a broader declared set of modules/classes.
5. **Incremental analysis:** updates prior results; may retain whole-program facts if invalidation and caching are sound.

### 10.1. Bugs in Unchanged Files Can Still Arise from New Changes

Example:

```java
// Unchanged: ReportPrinter.java
static int printLength(String title) {
    return title.length();
}
```

New caller in a modified file:

```java
// Modified: ReportController.java
static int handle(boolean missing) {
    String title = missing ? null : "ready";
    return ReportPrinter.printLength(title);
}
```

If checking issues only on **new lines of ReportController**, the tool may emit no warning at `title.length()` in `ReportPrinter`—even though **the dangerous call path was just created** by new code.

An interprocedural engine might report at the new call site or apply `printLength`'s summary to still catch it; do not assume diff-only always misses it. What must be verified is **where findings are emitted and cross-file propagation semantics**.

### 10.2. "No New Issues" Does Not Mean "No New Bugs"

A bug can:

- Arise from a new caller while its sink lies in an old file;
- Gain reachability on previously dead code;
- Emerge from dependency config changes with untouched Java source;
- Surface only on a newer JDK/bytecode target;
- Be matched as "existing" by an issue matcher even though a dangerous path just appeared.

"Fail only on new issues" policies help pay down debt incrementally, yet require **complementary controls** for systemic risks and cross-file interactions.

## 11. Why Can Lowering Analysis Depth Create Blind Spots?

Not just files/rules; systems can bound:

- Call-chain depth;
- Symbolic execution paths;
- Loop unroll counts;
- Expanded methods or classes;
- Fixed-point iterations;
- Memory and wall-clock time;
- Context-sensitivity precision;
- Points-to set or summary sizes.

Example long chain:

```text
HTTP source
  -> controller.validate
  -> service.normalize
  -> helper.forward
  -> repository.buildSql
  -> JDBC sink
```

If call depth reaches only `helper.forward` and the engine lacks conservative summaries, it may **fail to prove** the flow to the sink. A sound interpretation must classify long paths as **insufficient information**.

### 11.1. Depth and Sensitivity Are Not Quite the Same

- **Depth limit:** bounds how many call layers, loops, or paths are expanded.
- **Context sensitivity:** distinguishes callers/call sites/receivers when analyzing a callee.
- **Path sensitivity:** distinguishes branch conditions.
- **Field/array sensitivity:** distinguishes heap locations.

Reducing any dimension affects TP/FP differently. A conservative model losing precision usually **increases FPs** rather than directly dropping bugs, whereas an engine that stops exploring and treats unexplored paths as safe risks FNs. Inspect **guarantees and unknown-handling semantics**.

### 11.2. Accurate Results Need an Incomplete/Unknown State

An ideal system distinguishes:

```text
SAFE (within declared scope and assumptions)
POSSIBLE_ERROR
UNKNOWN/INCOMPLETE (budget exhausted or missing models)
```

These are **conceptual labels**; exact product UIs vary.

If a scanner times out on part of the code yet the dashboard displays "0 issues," never interpret that as the entire area being proven safe.

## 12. Narrowing Scope Can Also Distort Results in the *Scanned* Area

A common belief is: "We only skipped module `billing`; conclusions inside `web` remain identical."

That may fail whenever analysis needs interprocedural facts:

```text
web -> billing -> payment gateway
```

If `billing` contains:

- Validation guaranteeing inputs are non-null;
- Sanitizers for untrusted sources;
- Side effects writing fields;
- Methods that throw exceptions;
- Return and ownership contracts;

then dropping `billing` from the call graph can cause the analyzer to:

- **Over-warn** in `web` by missing validation/sanitizers;
- **Miss bugs** by losing data flow or side effects;
- Return `Unknown`;
- Or preserve accuracy if complete, accurate summaries exist.

**You cannot predict the impact solely from excluded file counts.** Understand **dependencies between checked properties and excluded code**.

### 12.1. Helper Guard Example

```java
static String requireNonNullName(String value) {
    if (value == null) {
        throw new IllegalArgumentException("name required");
    }
    return value;
}

static int displayLength(String raw) {
    String name = requireNonNullName(raw);
    return name.length();
}
```

With an accurate summary "normal return of `requireNonNullName` is non-null," the analyzer proves the sink safe. If the helper is treated as unknown, a conservative model marks the return `MaybeNull` and warns redundantly.

Conversely, treating unknown returns as always non-null removes the FP here yet **misses** real bugs in helpers that return null. That is why unresolved-call strategies matter.

## 13. One Config Change Can Affect Multiple Rules

Use a dependency matrix:

| Altered Area/Element | Potentially Affected Rules | Why |
| --- | --- | --- |
| Controllers | Taint sources, authorization, input validation | Entry data and trust boundaries |
| Repository/SQL adapters | SQL injection, resource leaks, exception flows | Sinks and query lifecycles |
| DTOs/mappers | Nullability, deserialization, taint propagation | Fields, returns, validation |
| Domain services | Business invariants, null, arithmetic, concurrency | Core logic and state |
| Library JARs | Interprocedural, runtime API modeling | Call graphs, exceptions, side effects |
| Generated clients | SSRF, credential handling, serialization | Outgoing HTTP sinks, token propagation |
| Test/config code | Secret scanning, integration side effects | Sensitive data and CI behavior |
| Build configuration | Overall scanner scope and bytecode version | Scanned artifacts/classpaths |

Examine **ripple effects** rather than merely counting lines in an excluded directory.

## 14. Designing an Experiment to Measure Impact Before Applying

A change-evaluation workflow:

### Step 1 — State a Specific Rationale

For instance: "Rule `NULL_DEREFERENCE` accounts for 40% of findings, causing reviewers to ignore new warnings."

The rationale must be more concrete than "too many issues."

### Step 2 — Record the Baseline State

Save:

```text
commit, tool version, rule pack, config hash
classpath/JDK and scanned artifact
scan scope: modules, paths, languages
findings by rule, module, severity, issue state
timeouts, unknowns and skipped inputs
quality gate thresholds, baseline
```

### Step 3 — Adjudicate a Labeled Sample

Pick a representative set of issues; verify TP/FP/inconclusive via code traces, contracts, tests, and reviewers. Avoid sampling only easy-to-suppress cases. Never force "unverified" into FP.

### Step 4 — Propose the Minimal Intervention

For example:

- Fix a missing library summary;
- Fix annotations that mismatch runtime;
- Add contract-aligned guards;
- Suppress a single proven FP;
- Move an inapplicable style rule out of the production gate;
- Keep security rules on a separate scan schedule rather than disabling permanently.

### Step 5 — Run A/B on Identical Artifacts with Other Rules Fixed

Compare:

```text
Config A: current
Config B: proposed
Same source revision, classpath, JDK, build artifact
Same scanner version and comparable resource budget
```

If scopes differ, record **scope difference as the experimental variable**, never comparing raw finding counts while ignoring how many files/call paths were inspected.

### Step 6 — Test Known Bug Fixtures

Maintain Java examples containing:

- Real null-dereference bug;
- Real multi-module SQL source-to-sink bug;
- Resource leak on an exceptional path;
- False positive example with infeasible branch conditions;
- Safe API/validation case.

Check whether the new config still catches critical real bugs while eliminating verified FPs.

### Step 7 — Assess Coverage and Risk Shifts

Measure **remaining active rules**, **scanned files/modules/bytecode**, **unknowns/timeouts**, and **TP/FP shifts on samples**.

### Step 8 — Conditional Approval

For high-risk/security rules or broad exclusions, require an owner, goal, rationale, compensating controls, review expiry, and rollback plan.

### Step 9 — Post-Rollout Monitoring

Re-evaluate whenever rule versions, dependencies, code, or threat models change. A sound decision today may become unsafe in a later release.

## 15. Coverage: Clarify the Denominator and Meaning

A dashboard may state "Coverage 98%." What is that number?

- 98% of **lines of code** visited by the scanner?
- 98% of **included files**?
- 98% of **repository modules**?
- 98% of **enabled rules**?
- 98% of **classpath classes resolved**?
- 98% of **paths** explored?
- 98% of **known bugs** detected in a benchmark?

These concepts **differ**. No universal metric states "98% of all feasible Java behaviors checked" from a file-inclusion ratio.

### 15.1. Deceptive File-Count Example

Suppose 1,000 Java files are tracked. The scanner includes 990 files and excludes 10 files handling authorization, SQL sinks, and payment policies.

File inclusion rate:

\[
990/1000 = 99\%
\]

Yet those 10 small files may sit on the **most sensitive paths**. Never conclude "99% file coverage equals 99% security protection."

### 15.2. Enabled-Rule Ratio Trap

If 100 style rules are enabled and one SQL injection rule is disabled:

```text
Enabled rules = 100/101 ≈ 99%
```

That statistic still omits a critical security property. Measure coverage by **asset group, rule category, sources/sinks, and critical business flows**, not raw totals.

## 16. Do Not Equate Scan Speed with Control Value

A team can cut CI time from 20 minutes to 5 minutes by dropping interprocedural analysis. That is a real productivity gain, yet its cost must be quantified:

| Cost-Reduction Option | Benefit | Risk to Measure |
| --- | --- | --- |
| Dependency-accurate caching/incremental | Avoids re-running unchanged work | Cache invalidation, artifact provenance |
| Fast PR scans + scheduled deep scans | Fast PRs | Detection lag until deep scan; are releases blocked when needed? |
| Lower path budgets | Lower CPU/solver cost | Drops long error paths; incomplete results |
| Non-blocking style rules | Less review friction | Unowned backlogs easily ignored |
| Exclude generated styling | Less noise on unedited code | Never strip security analysis from runtime-executed generated code |
| Scan fewer modules | Major time savings | Missing cross-module edges, sinks/sources |
| Drop scanner entirely | Fastest | Eliminates a static detection control layer |

### 16.1. Two-Tier Strategy

Teams can combine:

- **Fast PR checks:** high-confidence rules, lightweight lint, helpful quick null/security checks, timely feedback.
- **Deep full scans:** interprocedural, heap/taint, expensive rules on release artifacts, scheduled periodically or before releases.
- **Release policy:** specifies when deep scans must complete, exception criteria, and approvers.
- **Monitoring:** tracks issues discovered post-merge; never treat scheduled scans as instant assurance.

A periodic deep scan **is not equivalent** to checking every commit before merge. If bugs can ship to production before the deep scan runs, that delayed-detection risk must be documented.

## 17. Risk Register for Configuration Exceptions

A decision can be recorded using a template:

```text
Change ID: EXC-2026-014
Type: Narrow suppression / Rule disable / Path exclusion / Scope reduction
Exact scope: [rule ID, file/class/method, modules, CI stage]
Reason: [proven FP, tool issue, cost, policy mismatch]
Evidence: [path condition, tests, benchmark, tool documentation]
Expected benefit: [fewer FPs / lower runtime]
Potential lost detection: [specific defect classes]
Affected assets: [critical data/paths/modules]
Compensating controls: [unit/integration/security tests, review, deep scan]
Owner: [team]
Approver: [responsible authority]
Date and expiration: [date]
Re-enable condition: [tool upgrade or risk threshold]
Rollback instruction: [restore rule/exclusion and rescan]
```

This is a governance template, **not an executable config**. Avoid writing secrets, personal data, or sensitive production paths into public logs.

### 17.1. Criteria for Well-Founded Approval

A trustworthy exception typically answers:

1. **Specifically what is removed?** Which rule/path/module/depth/version chain?
2. **Which real bugs will this control no longer find?**
3. **Why is that risk accepted?** FP metrics, cost, business goals.
4. **What compensating controls exist?** Tests, reviews, other scanners, full scans.
5. **Who is accountable and when does it expire?**
6. **When is it automatically or manually re-evaluated?**

If you cannot state clearly what is lost, the change has not been fully evaluated.

## 18. CI Gates, Baselines, and "Not Blocking" vs. "Not Detecting"

A report might state:

```text
Static analysis: PASSED
New High issues: 0
Existing issues: 48
Excluded paths: 3
Skipped classes: 7
Unknown external calls: 12
Quality gate: PASS
```

Valid conclusion:

> Under the current rules, scope, baseline, and gate, no **new emitted High issue** failed the gate.

Invalid conclusion:

> The project has no vulnerabilities or every class was adequately checked.

### 18.1. A Config Change Can Beautify Dashboards Without Fixing Code

Excluding `legacy/**` can make 20 dashboard issues vanish. Yet if `legacy` code is still packaged and executed, **application behavior did not change**.

Hence, when issue counts drop sharply after a scanner config change, require:

- Config diff;
- List of hidden/unscanned findings;
- Impact on rules and modules;
- Results from old vs. new configs on the same artifact;
- Approval and compensating controls.

### 18.2. Baselines Help Manage Debt Without Erasing It

Baselines enable a "no new debt" policy while preserving existing issues. Key conditions:

- Baseline issues stay visible and owned;
- Issues are re-evaluated when code/impact changes;
- Matching never misclassifies new issues as existing;
- Findings are not silently suppressed by line-number/source-mapping shifts.

### 18.3. Turning Rules to "Information Only" Requires a Handling Channel

If a rule stops failing gates yet still logs alerts, a backlog/triage process is required. Otherwise, **the formal existence of a report** does not ensure anyone sees or addresses the risk.

## 19. Concrete Example: Excluding to Hide an FP Can Hide a Nearby TP

Consider:

```java
final class ReportService {
    static int safeLength(boolean allowed) {
        String value = null;
        if (allowed) {
            value = "ready";
        }
        if (allowed) {
            return value.length();
        }
        return 0;
    }

    static int unsafeLength(boolean allowed) {
        String value = null;
        if (allowed) {
            value = "ready";
        }
        return value.length();
    }
}
```

### 19.1. Warning May Be an FP in `safeLength`

A path-insensitive analysis may join `value ∈ {null,non-null}` after the first branch and warn in `safeLength`. Yet paths reaching `value.length()` always have `allowed==true` and `value=="ready"`. No input triggers NPE there in this code.

### 19.2. Warning Is a TP in `unsafeLength`

With `allowed=false`, `value==null` at the dereference. That is a real bug with a witness.

### 19.3. Three Handling Choices

| Decision | `safeLength` | `unsafeLength` |
| --- | --- | --- |
| Keep rule, fix analysis/guard, or narrowly suppress one FP | Noise removed at verified FP | TP is still detected |
| Exclude entire class `ReportService` | FP may vanish | TP in the same class may also be hidden |
| Disable nullability project-wide | Eliminates this alert class | Loses control layer across many classes |

**Lesson:** A single rule or file often contains **both false warnings and real warnings**. Avoid broad tools to fix localized cases.

## 20. Why Even a Single-Line Suppression Needs Ongoing Tracking

Suppose at one point in time:

```java
static int safe(boolean flag) {
    String text = null;
    if (flag) {
        text = "ok";
    }
    if (flag) {
        return text.length();
    }
    return 0;
}
```

A specific suppression for the FP warning at `text.length()` may be justified.

After refactoring, the code becomes:

```java
static int nowUnsafe(boolean flag) {
    String text = null;
    if (flag) {
        text = "ok";
    }
    return text.length();
}
```

If the suppression automatically sticks to the location/rule and continues hiding the finding after refactoring, **the new bug can be missed**.

Therefore:

- Suppressions should document **which invariant** makes the error path infeasible;
- Reviewers must re-check whenever methods, call chains, guards, or API contracts change;
- Tests should protect the original reasoning;
- Expirations or review triggers should apply rather than treating suppressions as permanent.

### 20.1. Fingerprint Stability Matters

Engines identify findings differently (by symbol, AST, line, rule, fingerprint). A suppression may track the "right place" or accidentally swallow a new bug depending on matching logic. Never assume it filters only the single historical case forever.

## 21. Measuring Risk by Business Flows, Not Just File Ratios

For a multi-module Java application, identify **critical business flows**:

```text
Login / authentication
Order creation / pricing calculation
Multi-tenant data access
Payment execution
Customer file uploads
Webhook and queue processing
Exporting reports containing sensitive data
```

Then map **sources, sinks, invariants, and rule categories**:

| Flow | Properties Needing Verification | Consequence of Narrowing Scope |
| --- | --- | --- |
| HTTP → repository → SQL | SQL injection, parameterization | Broken trace or missed sink |
| User ID → tenant data | Authorization/IDOR | Other rules still pass despite data exposure |
| Order → price → database | Overflow, currency, transaction invariants | Misses pricing bugs or missing atomicity |
| File upload → filesystem | Path traversal, file constraints | Misses source or sensitive file ops |
| Secret → logging | Sensitive data exposure | Misses secret sources or logging sinks |
| Stream → close | Resource ownership/lifecycle | Drops exceptional paths; misreports or misses leaks |

**Note:** Not every static analysis rule inherently understands business authorization or distributed atomicity. This matrix identifies **needed controls**, without claiming one analyzer guarantees every property in the table.

## 22. Pre-Change Verification Checklist for Configurations

- [ ] Read the rule definition and verified at least a representative sample of warnings?
- [ ] Separated TP, FP, policy mismatch, and unknown/incomplete?
- [ ] Does this intervention hide **reports**, drop **analysis**, or change **quality gates**?
- [ ] Exactly which rules/files/paths/modules/classes are affected?
- [ ] Do sources/sinks/validators/callees reside inside the excluded area?
- [ ] Do critical business flows pass through the excluded area?
- [ ] Are excluded files truly absent from runtime artifacts?
- [ ] Does generated code carry security behaviors or sensitive data?
- [ ] If using diff/new-code-only, how are existing issues and cross-file interactions handled?
- [ ] Do scan A and B share identical classpath/JDK/dependency versions?
- [ ] Does the scanner expose timeouts/skipped classes/unknowns?
- [ ] Measured at least a TP/FP/FN sample or known test fixtures?
- [ ] Is a disabled rule replaced by an equivalent, evidenced control?
- [ ] Considered **narrower** noise-reduction options before disabling/excluding broadly?
- [ ] Does the decision have an owner, approver, expiry, and rollback plan?
- [ ] Can the CI dashboard distinguish fixed issues from hidden issues?
- [ ] Re-run full/deep scans before release when required?
- [ ] Documented evidence and remaining limitations in issues/PRs/release notes?

## 23. Scenario Exercises

These exercises ask you to identify **what information is lost**, not merely pick whatever minimizes dashboard counts.

### Exercise 1 — 18 Fewer Issues Without Code Changes

After disabling a rule, the dashboard drops from 30 to 12 findings; zero Java files were edited. Can the team report "fixed 18 bugs"? What information must be gathered before accepting the change?

### Exercise 2 — Computing Precision and Recall

A validation set has 12 real bugs. Config A has 9 TPs, 6 FPs, 3 FNs. Rule X produces 1 TP and 5 FPs. Disabling X leaves other rules unchanged. Compute precision/recall before and after; explain why "higher precision" alone is insufficient to disable X.

### Exercise 3 — New Caller, Sink in Old File

```java
// ReportPrinter.java, unmodified
static int printLength(String text) {
    return text.length();
}
```

```java
// ReportController.java, added in PR
static int handle(boolean missing) {
    return ReportPrinter.printLength(
        missing ? null : "ok");
}
```

CI fails only on issues located on **new lines**. If the tool flags NPE in `ReportPrinter`, can CI pass? Is there a real bug path? Propose reporting/gate adjustments.

### Exercise 4 — Excluded SQL Helper

Java flow:

```text
HTTP query parameter
  -> WebController
  -> LegacySqlBuilder (excluded)
  -> Repository
  -> Statement.executeQuery
```

Name two ways a tool might treat an excluded helper and their consequences. To cut style warnings in the helper, what lower-risk alternative exists?

### Exercise 5 — One FP and One TP in the Same Class

```java
static int safe(boolean enabled) {
    String value = null;
    if (enabled) value = "ok";
    if (enabled) return value.length();
    return 0;
}

static int unsafe(boolean enabled) {
    String value = null;
    if (enabled) value = "ok";
    return value.length();
}
```

The analyzer reports possible NPE in both methods. Explain the actual paths and the consequence of excluding the entire class.

### Exercise 6 — OpenAPI-Generated Code

A team excludes `generated/**` from all rules because "only machines wrote it." A generated adapter receives HTTP requests and ships in the JAR. Why is "no security scan needed" unfounded? Which rule categories should be separated?

### Exercise 7 — Test Code Also Has Security Policies

A team wants to drop `src/test/**` due to resource-leak warnings. A test file contains a real token committed accidentally. Should secret scanning on test code be dropped at the same time? Why or why not?

### Exercise 8 — Restricting Analysis to One Module

An app has three modules: `web-api` receives HTTP data; `domain-service` transforms it; `data-access` builds SQL. Scanning only `domain-service` affects which parts of the source-to-sink flow? If the scanner retains dependency bytecode/summaries, how can outcomes differ?

### Exercise 9 — Call-Depth Limit

A taint rule expands only 3 call levels, while the real path needs 5 levels. The scanner reports 0 findings. Can you say the path is proven safe? Why is an `Unknown` status better than silence?

### Exercise 10 — Lowering Severity vs. Disabling

Team A disables `RESOURCE_LEAK`. Team B keeps emitting findings yet lowers severity to `INFO` so PRs aren't blocked. Which config retains more triage data? What governance prevents Team B from becoming "reports exist yet nobody reads them"?

### Exercise 11 — External Call Left Out of Scope

An external API can return `null`. Without bytecode, three models: (a) return `Unknown`, (b) return always `NonNull`, (c) verified accurate summary. Compare FP/FN risks when callers invoke `result.length()`.

### Exercise 12 — "99% of Files Scanned"

A repo has 1,000 Java files; 990 are included. The remaining 10 contain authorization and SQL execution. Can you infer 99% of security risk was checked? Name two complementary metrics.

### Exercise 13 — Comparing Two Configs Across Different Artifacts

Config A scans a JAR built with JDK 17; Config B scans a JAR built with JDK 21 with different dependencies. Is comparing raw issue counts fair? To test the effect of a rule config, what must stay fixed?

### Exercise 14 — Suppression Turns Stale After Refactor

An NPE warning was verified FP because a guard guaranteed `value!=null`. After refactoring, the guard is removed and `value` can be null, yet the suppression still hides the warning. Name measures to catch this and triggers for reviewing suppressions.

### Exercise 15 — Deep Scan Runs Weekly

PR CI runs a quick scan; full taint scan runs on weekends; the app deploys mid-week. What risk arises? When should pre-release deep scans or extra reviews be required?

### Exercise 16 — Directory Absent from Artifacts

A folder holds sample code that is never compiled, tested, or packaged. It has many style warnings. Can it be excluded from production style scans? Which evidence must be kept? Does that mean secrets scanning is unnecessary?

### Exercise 17 — No SQL Injection Warning, yet Missing Authorization

A service uses `PreparedStatement` properly so no SQL injection warns, yet queries by `orderId` without checking tenant ownership. Why can you not disable all security scanning? Which extra rules/controls must be examined?

### Exercise 18 — Baseline Hides Reachability Changes

An issue in an old method carries a baseline fingerprint; a new PR adds a caller capable of passing `null` to that method. The "no new issues" gate passes. Why does issue status fail to represent new risk?

### Exercise 19 — Editing Annotations to Silence Warnings

A team puts `@NonNull` on a library return even though the implementation can return `null`. The analyzer trusts the annotation so findings vanish. Is this a genuine security improvement?

### Exercise 20 — Proposing a Reasonable Exception

A rule has 70% confirmed FPs in a 50-issue sample, yet includes several critical security TPs. The team wants to disable the rule because CI is too slow. Propose a plan covering FP reduction, CI tiering, metrics, approvals, expirations, and rollback triggers.

## 24. Suggested Answers

- **Exercise 1:** No. 18 hidden findings do not equal 18 fixed bugs. Inspect config diffs, vanished issue lists, TPs/FPs, scope, classpaths, unknown states, and scanned artifacts.
- **Exercise 2:** Initially precision `9/15=60%`, recall `9/12=75%`. After disabling X: TP=8, FP=1, FN=4, precision `8/9≈88.9%` and recall `8/12≈66.7%`. Evaluate the severity of the lost TP and compensating controls.
- **Exercise 3:** With `missing=true`, the caller passes `null` to `printLength` causing a real NPE. A gate keyed strictly to new-line positions can pass even though the sink sits in an old file. Preserve cross-file call traces, watch newly reachable issues, and gate on PR impact.
- **Exercise 4:** The engine may omit the helper from the graph breaking propagation, or compute summaries/bytecode while suppressing findings inside the helper. Verify via testing. Exclude only style rules in that area rather than all SAST.
- **Exercise 5:** `safe` dereferences only when `enabled=true` and `value="ok"` → no NPE; warning may be a technical FP. `unsafe(false)` throws NPE → TP. Excluding the class can hide both.
- **Exercise 6:** Generated code can still execute at runtime and handle inputs/security sinks. You may drop inapplicable style rules, yet must keep security rules and inspect actually packaged bytecode.
- **Exercise 7:** Do not automatically drop secret scanning; it checks a different asset/policy than resource ownership. Scope by rule category and continue auditing credentials and sensitive data in tests.
- **Exercise 8:** HTTP sources and SQL sinks may sit outside the scanned module; interprocedural flows break without cross-module graphs/summaries. If the engine reads full dependency implementations or summaries, some analyses retain paths. Check exact `scope` semantics.
- **Exercise 9:** No. Exceeding call-depth means insufficient coverage; `Unknown` signals inconclusive status rather than equating silence with safety. Analyze deeper or review/test that path.
- **Exercise 10:** Team B retains more data if findings are still emitted. Yet it needs owners, backlogs, review schedules, and escalation policies; without triage, keeping reports has little value.
- **Exercise 11:** (a) Conservative models may raise FPs while avoiding unfounded assumptions; (b) risks FNs when actual returns are null; (c) accurate summaries valid for the runtime version improve precision.
- **Exercise 12:** 99% counts files only, not 99% of sensitive flows. Measure critical-flow coverage, source/sink/call-graph completeness, and rule coverage per asset.
- **Exercise 13:** No. Differing JDKs, dependencies, and artifacts introduce confounding variables. Hold commit, toolchain, classpath, binary hash, scanner/rule versions, configs, and budgets fixed, varying only the rule setting under test.
- **Exercise 14:** Suppressions need owners, invariant/path-proof notes, branch tests, and expirations/review triggers whenever guards/refactors change; when the invariant breaks, remove the suppression and re-scan.
- **Exercise 15:** Bugs can deploy before deep scans run. For critical flows or high-risk releases, require pre-release deep scans or extra reviews; when found late, evaluate rollback/hotfix per policy.
- **Exercise 16:** Can exclude from production style scans if proven absent from builds/runtime; keep build config and source-set evidence. Yet secrets and repository policies may still apply to that directory.
- **Exercise 17:** SQL injection is only one defect class; authorization, tenant isolation, and data exposure remain. Verify permissions against authenticated principals and test cross-tenant access rather than expecting scanners to catch all business access-control bugs.
- **Exercise 18:** Old fingerprints can mask new error paths introduced by new callers. Baselines track existing debt without automatically reflecting reachability changes; inspect cross-file analysis and issue-matching semantics.
- **Exercise 19:** No. Annotations alter analyzer assumptions without altering Java runtime. If the implementation returns null, silence can be an FN. Verify postconditions and align implementation and annotations.
- **Exercise 20:** First verify whether the FP sample is representative; fix library models/annotations and clarify invariants; narrowly suppress proven FPs; consider lightweight PR scans plus pre-release deep scans; measure TP/FP/FN, runtime, unknowns, and critical flows; establish owner, approver, expiry, reopen triggers, and rollback. Never disable globally merely due to high FP counts.

## 25. Practice Writing a Configuration Comparison Report

Example of a team evaluating an exclusion:

```text
Config A:
  Modules: web, service, data, legacy
  Rules: NULL, RESOURCE, SQL_INJECTION, STYLE
  Findings: 74
  Status: completed within scope A

Config B:
  Modules: web, service, data
  Rules: NULL, RESOURCE, SQL_INJECTION, STYLE
  Excluded: legacy
  Findings: 39
  Status: completed within scope B
```

An assessment should add:

| Question | Evidence to Collect |
| --- | --- |
| What kinds of issues are the 35 omitted ones? | Diff finding IDs by rule, module, severity, and state |
| How many are proven FPs? | Review path conditions, API contracts, tests |
| Were any TPs lost? | Real-bug fixtures, benchmarks, and triage |
| Is legacy included in runtime artifacts? | JAR/classpath/build provenance |
| Do source–sink flows traverse legacy? | Call graphs/taint summaries |
| Which scope does `completed` cover? | Analysis scope, unknowns, skipped classes |
| Are less invasive alternatives available? | Rule-specific exclusions, local suppressions |
| How is the exception governed? | Owner, approver, expiry, compensating controls |

Supported conclusion:

> Config B emits 35 fewer findings **because inspection/reporting scope changed**. There is no evidence the corresponding bugs were fixed. Verify whether legacy code runs and affects security flows before using B as a release gate.

Unfounded conclusion:

> Code quality improved proportionally to the drop in issue count.

## 26. Summary

- **Disabling rules, suppressing, excluding, and narrowing scope are distinct interventions.** Know whether a change hides reports, skips analysis, or alters quality gates.
- **Fewer findings do not mean fewer bugs.** Precision can rise while recall drops and real bugs go undetected.
- **A proven FP should be handled with minimal scope**, avoiding hiding TPs in the same rule/class/module.
- **Generated code, legacy code, and small files can still be sensitive** if they contain sources, sinks, validation, or deployed logic.
- **Changed-code gates do not automatically cover cross-file interactions.** New callers can make bugs in old files reachable.
- **Path/call-depth limits or missing libraries must be treated as unknown/incomplete** lacking coverage guarantees; never treat them as safe.
- **A/B comparisons must run on identical artifacts and equivalent inputs.** Metrics should include TP, FP, FN, critical-flow coverage, skipped classes, and execution cost.
- **Green CI proves only that the current gate passed.** Hidden issues can still exist at runtime.
- **Security-impacting exceptions require an owner, evidence, bounds, compensating controls, re-review deadline, and rollback path.**

**Key terms:** true positive, false positive, false negative, precision, recall, rule disable, exclusion, suppression, severity, scan scope, changed-files, new-code baseline, interprocedural analysis, call graph, taint propagation, soundness, unknown/incomplete, compensating control, risk acceptance, quality gate, regression test.

**Further reading:** Data-flow analysis, abstract interpretation, and soundness theory; official documentation on exclusions, suppressions, and baselines for the **exact version** of your scanner; organizational secure coding and risk-acceptance policies. Rule names, measurements, and configurations in this lesson are **hypothetical teaching examples**, not performance claims or guarantees of any specific product.
