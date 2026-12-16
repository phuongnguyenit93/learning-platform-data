# Exclusion Paths and the Risk of Missing Critical Code

In a Java project, a static analysis tool can report **0 warnings** even when the code contains severe bugs. One often overlooked reason is that **the file or module containing the bug never entered the analysis pipeline**. For instance, an exclusion `**/security/**` can accidentally drop HTTP authentication filters; `**/*Generated*` can drop a handwritten class; or a task scans only `src/main/java` of the `app` module while skipping the `gateway` module that houses access-control logic.

This lesson belongs to the **Analysis Scope** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It focuses on defining, applying, and auditing **exclusion paths** for Java source and bytecode static analysis tools—to prevent **false negatives caused by unscanned code**, interpret warnings in context, and build reliable quality gates across IDEs, builds, and CI.

**Overarching principle:** finding no bugs in the scanned part **does not prove** the excluded part is safe. Independently verify **required scope**, **actually processed scope**, **approved exemptions**, and **rule completion status**.

## Learning Objectives

After this lesson, you can:

1. Distinguish **include**, **exclude**, **ignore**, **suppression**, **baseline**, and **skip** across processing stages.
2. Identify overly broad glob/regex/path patterns that can drop critical business or security code.
3. Reconcile **source**, **bytecode**, **build task**, **classpath**, **module**, and **rule** scope when using Java analysis tools.
4. Inventory units requiring inspection, measure **execution coverage**, and catch files lacking results.
5. Explain why a file absent from a report does not mean it was analyzed clean.
6. Design workflows for **exclusion review**, sentinel testing, report provenance checks, and `PASS/FAIL/INCOMPLETE` quality gates in CI.
7. Practice investigating zero-finding outcomes caused by wrong scope, skipped tasks, or misconfigured exclusions.

## 1. What Is “Analysis Scope”?

**Analysis scope** is the set of units a tool is instructed and able to inspect. A “unit” can be:

- A `.java`, `.kt`, or configuration file in a source scanner.
- A class/method in `.class` files or `.jar` archives in a bytecode scanner.
- A module, source set, or selected class collection in a build.
- A **(code unit, rule)** pair for analyzers applying different rules per unit.

For example, if an analyzer receives only files under `service-a/src/main/java/**`, its results **do not automatically extend** to `service-b`, `service-a/src/test/java`, or `service-a/build/generated/sources/**`.

### 1.1. “0 Findings” Does Not Reveal the Denominator

Suppose a repository has 250 production Java files, yet 150 files are excluded. The analyzer returns:

```text
Findings: 0
Successfully analyzed: 100 Java files
Excluded: 150 Java files
```

The accurate statement is “no findings were reported across the 100 scanned files under the enabled rules.” **You cannot say** “all 250 files were verified clean.”

Severity escalates if the 150 excluded files contain **authentication, authorization, payment, cryptography, security logging, database access, or personal-data processing**.

### 1.2. Valid Exclusions Are Not Unintentional Omissions

A project may intentionally skip certain files:

- Files generated from schemas and governed by a separate process.
- Vendored copies or third-party libraries evaluated via SCA/SBOM and separate processes.
- Documentation, examples, or fixtures outside the release surface.
- Test artifacts for rules **meaningful only for production**.

Yet a valid exemption must be **explicitly documented, narrowly scoped, and backed by risk-acceptance policy**. It must not be inferred solely from folder names like “generated,” “legacy,” “test,” or “vendor”: those folders can still hold compiled, executed code.

## 2. A File Can Disappear at Many Stages

A Java analysis pipeline typically includes:

```text
        [Repository / source inventory]
                      |
                      v
       [Build module + source-set selection]
                      |
                      v
       [File discovery / include-exclude]
                      |
                      v
       [Parse source or compile bytecode]
                      |
                      v
       [Class selection / call-graph scope]
                      |
                      v
         [Apply each analysis rule]
                      |
                      v
     [Suppression / baseline / severity filter]
                      |
                      v
        [Emit report, upload, CI gate]
```

A “scope hole” can occur at **any point** before a report appears. More importantly, a tool can finish successfully **within its own configured scope**, even when that scope omits a module required by project policy.

| Stage | How a unit gets lost | Observed outcome |
|---|---|---|
| **Build task** | Job never invokes the analyzer task for `gateway` | No report for that module |
| **Source set** | Selects only `main`, skipping a custom production source set | Analyzer never sees that source set's source/classes |
| **File discovery** | Glob `**/security/**` excludes the entire security package | Files are never parsed |
| **Parser/compiler** | Unsupported syntax or bytecode version | Files/classes fail processing |
| **Call graph/analysis** | Missing classpath, reflection, timeouts | Some callees or rules are incompletely checked |
| **Suppression/baseline** | Findings filtered after detection | Code was scanned, yet warnings do not appear |
| **Report/CI** | Stale report, empty report, upload failure | Dashboard does not reflect current run |

**Distinguish three situations:** undiscovered files, discovered files that failed analysis, and analyzed files whose findings were hidden. They require **different fixes**.

## 3. How Do Include, Exclude, Ignore, and Suppression Differ?

Terms vary across tools, yet can be separated by **operational meaning**:

| Mechanism | When it can act | What is no longer assured? |
|---|---|---|
| **Include** | When selecting inputs | Files outside the include set are not inspected |
| **Exclude path** | When selecting files/classes/modules or applying a rule | Excluded units may not have been analyzed by that rule |
| **Ignore** | Tool-dependent: may act at discovery or reporting | Check the tool's exact semantics |
| **Rule disable** | Before running a rule | Cannot conclude that rule's property was checked |
| **Suppression** | Inside the rule engine or at reporting | Findings may be skipped or hidden even though code was scanned |
| **Baseline** | Typically when separating old and new findings | “0 new” does not mean “0 total” |
| **Build skip** | Before the analyzer runs | No evidence the analyzer scanned during this build |
| **Analyzer timeout/error** | During analysis | Incomplete portions have no reliable result |

**There is no universal meaning for `exclude`.** In one tool, a setting prevents **reading files**; in another, a filter only **hides bug instances from reports**. Fixes and actual coverage differ completely. When writing policy, specify **tool/version, rule, phase, and affected unit**.

### 3.1. Suppression Is Not Proof a File Is Clean

Suppose a file is scanned and a rule detects 5 issues, all belonging to the baseline:

```text
Raw findings:         5
Accepted baseline:    5
New findings:         0
```

The zero reflects only **new-issue display policy**. By contrast, if a file was excluded at discovery, the tool may **not know** the file exists. Hence, never collapse `EXCLUDED` and `ANALYZED_WITH_SUPPRESSED_FINDINGS` into one “clean” state.

## 4. Globs, Regexes, and Absolute Paths: Similar-Looking Patterns Behave Differently

One cause of missed code is misunderstanding the path matcher.

### 4.1. Globs Are Not Regexes

In many glob engines, common symbols mean:

- `*`: matches characters within a single path segment; some engines vary.
- `?`: matches one character.
- `**`: in many tools, matches across multiple directory levels.
- `/`: path separator per tool syntax.

Yet these meanings are **not completely uniform**. Some tools use Java regexes, some use Ant-style globs, some use literal path lists, and some match against **class/package names** rather than paths. Each example below is an **illustrative model**, not syntax copyable verbatim to every analyzer.

| Illustrative pattern | Typical intended meaning | Risk to check |
|---|---|---|
| `**/generated/**` | Skip all `generated` directories | Drops generated code actually inside the production artifact |
| `**/security/**` | Skip any `security` directory | Completely loses authentication and authorization checks |
| `**/*Test*.java` | Skip files with `Test` in the name | May match `PaymentTestSupport.java` in production |
| `**/legacy/**` | Skip old code | Legacy code may still process real traffic/transactions |
| `src/test/**` | Skip test sources | Valid for production rules; invalid when checking test rules |
| `**/build/**` | Skip build outputs | Fine for source analyzers; wrong if excluding classes a bytecode analyzer needs |
| `**/*.java` | Select Java sources | Does not include Kotlin, XML configs, classfiles, or other generated artifacts |

Never guess exactly which files match just by reading a pattern: **inspect the matcher's actual output list on the real repository**.

### 4.2. Technical Details That Easily Surprise You

1. **Relative to what root?** Repository root, module root, working directory, or the path passed to the scanner?
2. **Slash normalization:** Does the tool accept `/`, `\\`, or normalize both?
3. **Case sensitivity:** Are `Security` and `security` treated identically? May depend on OS or matcher.
4. **Matching files vs. directories:** Does `src/**` include files directly inside `src`?
5. **Start/end anchors:** Does a regex without `^...$` behave differently from an equivalent glob?
6. **Leading dots and hidden files:** Does a directory like `.generated` match normally?
7. **Symbolic links and path canonicalization:** Does the scanner follow links and match original or resolved paths?
8. **Monorepos/multi-module:** `src/main/java/**` relative to repo root differs from `module-a/src/main/java/**`.
9. **Include/exclude precedence:** Include first then exclude, exclude then re-include, or “last rule wins”? Tool-dependent.

Selected paths are **part of the inspection contract**, so verify them rather than inferring from config names.

## 5. Realistic Scenario: One Exclude Makes Authorization Code Vanish

Suppose a Java repository has:

```text
shop/
  app/
    src/main/java/com/acme/shop/controller/OrderController.java
  gateway/
    src/main/java/com/acme/shop/security/AccessGate.java
    src/main/java/com/acme/shop/security/TokenFilter.java
    src/main/java/com/acme/shop/http/RequestRouter.java
  billing/
    src/main/java/com/acme/shop/payment/PaymentService.java
  generated/
    schemas/
```

Team policy requires **all production Java classes in `app`, `gateway`, and `billing`** to be checked for nullness, selected security rules, and resource rules. Yet a source scan config uses:

```yaml
# ILLUSTRATIVE: not config syntax for any specific tool.
analysis:
  include:
    - "**/src/main/java/**/*.java"
  exclude:
    - "**/security/**"  # Overly broad and unapproved.
```

Both `AccessGate.java` and `TokenFilter.java` are dropped from inputs if the matcher interprets globs as described. The report may show `0 security findings` even though those two files hold critical permission checks.

### 5.1. Code That Can Be Missed

Consider a simple class (in package `com.acme.shop.security`):

```java
package com.acme.shop.security;

public final class AccessGate {
    private AccessGate() {}

    private static boolean hasAdminRole(String role) {
        return "ADMIN".equals(role);
    }

    public static void handleAdminAction(String role) {
        hasAdminRole(role);       // Return value of check ignored!
        performPrivilegedAction();
    }

    private static void performPrivilegedAction() {
        // Illustrative sensitive action.
    }
}
```

Here, calling `hasAdminRole(role)` **has no effect** on invoking `performPrivilegedAction()`. If callers can pass an unauthorized role, this is an **authorization logic bug** in the example.

A rule checking **ignored authentication/check return values** or a data-flow authorization rule could catch this **if** the class is scanned and API contracts are modeled. Once excluded at discovery, the rule **never gets a chance** to see the code.

### 5.2. Fixing Code and Fixing Scope Are Two Independent Tasks

The logic fix may be:

```java
public static void handleAdminAction(String role) {
    if (!hasAdminRole(role)) {
        throw new SecurityException("Forbidden");
    }
    performPrivilegedAction();
}
```

At the same time, fix the **exclude pattern**. Fixing only the code while keeping `**/security/**` in scope exclusions lets future bugs continue slipping past.

Conversely, removing the exclude without fixing the logic leaves the bug intact. **Coverage and correctness must be addressed in parallel.**

## 6. Exclusions in Source Analyzers Differ from Bytecode Analyzers

Java analysis typically involves at least two input forms:

- **Source-level:** `.java` files, ASTs, symbols/annotations, imports.
- **Bytecode-level:** `.class` files and `.jar` archives, instructions, CFGs, call graphs, metadata, and dependencies.

Some rules require both source and classpath; another tool inspects bytecode only. Hence “excluding `build/**`” affects the two differently.

### 6.1. Distinguishing Examples

| Common tool/category | Typical inputs | How exclusions must be understood |
|---|---|---|
| Checkstyle | Java source code and check config | File sets, suppressions/filters, and specific task scope |
| PMD Java rules | Java source code and rule sets | Source directories, file exclusions, and rule suppressions |
| SpotBugs | Java bytecode and detectors | Analyzed classes/JARs; filters may control bug instances/reporting |
| Source/bytecode taint analysis | AST/IR, classpath, call graph, summaries | Entry points, class/module scope, and rule coverage |
| ArchUnit | Classes imported from compiled classes | Imported class/package sets, architectural rules |
| SCA/dependency scanner | Artifacts/manifests, dependency resolution | Dependency scopes, lockfiles, build config, and component inventory |

This table describes **what kind of information to check**, not a guarantee that every tool version shares the same exclusion mechanism. Read docs for the **exact tool/version in use** to see which settings drop actual inputs versus merely hiding results.

### 6.2. When Source Scanning Is Complete Yet Bytecode Is Missing

For example, `app/src/main/java` was inspected by Checkstyle/PMD, while a SpotBugs task receives only `app/build/classes/java/main`, and `gateway/build/classes/java/main` was never built or never wired into the task.

Then:

- The source analyzer report for `app` may be complete for `app`.
- The bytecode analyzer report **proves nothing** about `gateway`.
- Two `0 findings` numbers cannot be summed into “the whole system is clean.”

Build a **scope matrix by tool × module × source set × rule** to spot this gap.

### 6.3. Classpath and Entry Points Are Also Scope Limits

An analyzer may read `gateway` classes yet lack dependencies to resolve a callback, interface implementation, or reflective class. For interprocedural rules, missing call edges can make source-to-sink paths disappear or turn unknown.

**Reading a file does not mean all related behavior was modeled.** Thus, “parsed 100% of Java files” is a useful coverage signal, yet does not prove 100% of every data-flow rule ran completely.

## 7. Folders Easily Mis-Excluded Despite Being Critical

Folder names can create the impression of “secondary code.” Review these carefully:

| Folder / code type | Why might it be critical? | Question before excluding |
|---|---|---|
| `security/`, `auth/`, `filters/` | Identity checks, permissions, tokens, request admission | Is this a production security boundary? |
| `gateway/`, `interceptors/` | Middleware, routing, endpoint protection, logging | Could we miss a critical entry point? |
| `payment/`, `billing/` | Money, transactions, payments, idempotency | Are financial/security rules mandatory here? |
| `legacy/` | Can still receive real traffic and data | Is the code executed or packaged in releases? |
| `generated/` | Can generate controllers, serializers, or runnable code | Is generated code reviewed/scanned at another layer? |
| `integration/` or custom source sets | Can hold production adapters or integration tests | Which source sets build the release artifact? |
| `shared/`, `common/` | Broadly reused utilities where bugs spread widely | Is code on sensitive processing paths? |
| `migrations/`, `db/` | SQL/schema migrations altering data | Are there dedicated rules for SQL/config? |
| `scripts/`, `deployment/` | Scripts or configs that may handle secrets/permissions | Is there an appropriate scanner for these formats and policies? |

If a rule targets Java ASTs only, it cannot inspect SQL/config scripts simply by widening include patterns. Yet **tool limitations** must be explicitly surfaced and paired with suitable checks, rather than treating unsupported files as clean.

### 7.1. “Generated” Does Not Guarantee No Inspection Needed

An auto-generated serializer or client still gets packaged into the production artifact. A team can choose to:

1. Inspect the **generator/template** and inspect sample outputs.
2. Scan generated bytecode with appropriate rules.
3. Grant an exemption for selected style rules on generated source.
4. Block releases when an uncontrolled generator is used or emits unapproved new code.

What matters is **where it is checked and who owns responsibility**. Never turn off all security rules on generated code merely because developers do not want to hand-edit machine-generated files.

## 8. Exclusion Policies Should Have Evidence and Owners

A good exclusion is an **auditable decision**, not a trick to lower warning counts.

Example exemption record:

```yaml
# ILLUSTRATIVE policy record, not an analyzer config file.
id: EXC-021
tool: source-analyzer
pathPattern: "**/build/generated/sources/annotationProcessor/**"
affectedRules: ["formatting", "naming"]
reason: "Code produced by annotation processor; style rules checked on templates."
owner: "platform-build"
approvedBy: "code-quality-owner"
reviewAfter: "2027-03-01"
compensatingControl: "Production bytecode is still scanned by safety rules."
```

Put only the fields actually needed into your policy management system. The essentials are:

- **Narrow pattern** targeting exact directory, rule, and source set.
- **Concrete justification** and evidence the code is checked elsewhere.
- **Owner** and approver of the exemption.
- **Review date** when repository structure or tool versions change.
- **Compensating control** when excluded code still runs in production.

Avoid leaving patterns like `**/legacy/**` as permanent exemptions if code in that directory remains reachable from critical entry points.

## 9. Measuring Coverage with Sets, Not Just Counting Findings

To audit accurately, establish an **inventory** independent of the analyzer's input selection.

Notation:

- `P`: set of candidate units in the project scope under consideration, determined from repository/build inventory.
- `X`: set of units **validly excluded by policy** with approved justification.
- `E = P \setminus X`: set of units **required** to be inspected.
- `A`: set of units **successfully analyzed by the analyzer for the required rules**.
- `U = E \setminus A`: set of units lacking evidence of complete inspection.

One scope-completion condition is:

\[
U=\varnothing.
\]

Execution coverage metric:

\[
C_{\text{execution}} = \frac{|E\cap A|}{|E|}\times100\%\quad\text{when }|E|>0.
\]

If `E` is **unexpectedly empty** in a mandatory production module, treat that as a sign to inspect discovery/config; never assign 100% automatically.

### 9.1. Hand-Calculation Example

A repository has:

```text
P: 150 Java source files in declared release scope
X:  20 generated files, approved to exclude from source style checks
E: 130 files required for those style checks

A: 122 files successfully analyzed
U:   8 files unexpectedly skipped or failed
```

Then:

\[
C_{\text{execution}} = 122/130 \times 100\% \approx 93{,}85\%.
\]

Even though the analyzer reports `0 findings`, **8 required files lack successful results**. This check's quality gate must be marked **INCOMPLETE**.

**Important:** `X=20` in this example applies only to **the stated style checks**. If those same 20 files must pass bytecode security rules, they **do not belong in `X`** for the security matrix. No single universal exclude list fits all rules.

### 9.2. Counting Files Alone Can Hide Missing Rules

Suppose `AuthFilter.java` parses cleanly and runs 4 out of 5 rules; the taint rule times out. File-only coverage may report “scanned,” yet a mandatory check failed to finish.

A more accurate unit is the tuple:

```text
(module, artifact/source set, class-or-file, rule-id)
```

With corresponding statuses:

```text
ANALYZED
EXCLUDED_BY_APPROVED_POLICY
NOT_DISCOVERED
SKIPPED_UNEXPECTEDLY
TIMED_OUT
PARSE_FAILED
RULE_FAILED
UNKNOWN
```

Tracking coverage by `(unit, rule)` pinpoints a heavy rule's gap without falsely claiming the file was never parsed.

## 10. Manifest: Knowing Which Files Were Expected and Which Were Scanned

A **manifest** is a verifiable list of input units and their statuses. A good report stores not just findings, but **what was inspected**.

Illustrative JSON example:

```json
{
  "commit": "abc123",
  "tool": "example-static-analyzer",
  "ruleset": "java-security-v2",
  "policyScope": {
    "requiredUnits": 130,
    "approvedExclusions": 20
  },
  "execution": {
    "successfullyAnalyzed": 122,
    "unexpectedlySkipped": 6,
    "timedOut": 2,
    "unresolved": 0
  },
  "findings": [],
  "status": "INCOMPLETE"
}
```

Despite `"findings": []`, status remains `INCOMPLETE` because 8 required units did not finish. This is more honest than “scan succeeded / 0 issues.”

### 10.1. Do Not Use a Broken Filter's Output as the Sole Source of Truth

Suppose a scanner uses `include: app/**` and lists only matching files. It may report:

```text
Discovered: 82
Analyzed:   82
Completion: 100%
```

Yet project policy requires both `app` and `gateway`, totaling 115 files. That 100% figure is **accurate only relative to the inventory the scanner itself saw**. Using the same broken source for both numerator and denominator hides the missing `gateway` module.

The fix is an **independent expected inventory**, e.g. derived from modules/source sets declared in the build and a list of release production artifacts, then compared against the scanner's manifest.

### 10.2. Tracking Files with Stable Identifiers

To reconcile accurately, normalize:

- Paths relative to the **declared repository root or module root**.
- Forward slashes `/` across platforms by convention.
- Module and source set names.
- Class or artifact identifiers for bytecode analyzers.
- Rule IDs and tool versions.
- Commit SHA or relevant checksums.

If an analyzer emits absolute paths with temporary workspaces like `/home/runner/work/...` while the expected inventory uses `D:/...`, normalize with tested rules; **never treat identical filenames in two different modules as the same unit**.

## 11. Multi-Module Java: Files Exist in the Repo, Yet Tasks Never Run

In multi-module Gradle or Maven builds, a newly added module is not automatically wired into every analysis tool's lifecycle.

Example:

```text
root/
  app/
  gateway/
  billing/
  build.gradle.kts
  settings.gradle.kts
```

Suppose the pipeline invokes analysis tasks only on `app` and `billing`. `gateway` is still compiled or packaged by another workflow, yet **no analyzer task runs on it**.

### 11.1. Checking with Gradle

These commands are **investigative suggestions**, not guarantees that every project defines these exact tasks:

```bash
./gradlew projects
./gradlew :gateway:tasks --all
./gradlew :gateway:check --info
```

Check:

1. Is `gateway` included in the current multi-project setup?
2. Is the analyzer plugin applied to `gateway`?
3. Is the analyzer task wired into `check` or the CI lifecycle actually executed?
4. Did the task report `SKIPPED`, `NO-SOURCE`, `UP-TO-DATE`, `FROM-CACHE`, or run in full?
5. If cached, do keys and artifacts match current code, rule set, and tool version?
6. For bytecode analyzers, do `gateway`'s `.class` inputs actually exist and match the right version?

`UP-TO-DATE` and `FROM-CACHE` are not errors by default: they **can be valid** when cache/incremental input tracking is sound. However, `NO-SOURCE` on a module expected to hold production code is a signal requiring investigation.

### 11.2. Checking with Maven

In Maven, verify which modules are in the reactor, which goals are bound to which phases, and which profiles are active. A command like:

```bash
mvn verify
```

runs only plugins/executions configured for selected modules. It **does not guarantee** every available analyzer ran on every module.

If a CI profile disables a plugin or sets skip flags, record **profile names, modules, plugin goals, and actual scope** in the report.

## 12. Source Sets, Generated Code, and Release Artifacts

In Java, “all of `src/main/java`” is just a common assumption. A project can have custom source sets, annotation processing, or build steps generating extra code.

```text
module/
  src/main/java/
  src/test/java/
  src/integrationTest/java/
  build/generated/sources/annotationProcessor/java/main/
  build/classes/java/main/
  build/libs/module.jar
```

### 12.1. Distinguish Three Questions

1. **Which code is committed in the repository?**
2. **Which code is compiled or generated into bytecode?**
3. **Which code is packaged and executable in the production artifact?**

These three sets need **not match**. A source-level analyzer may skip generated Java while a bytecode analyzer scans the corresponding classes. Conversely, a source scan on the repo does not ensure every class packaged in the JAR came from scanned sources.

For security checks, reason **from the release artifact** and runnable entry points. For style checks, a different scope may be chosen provided it is stated clearly.

### 12.2. Non-Java Code Needs Appropriate Scanners

A Java rule set will not detect bugs in:

- SQL migrations.
- YAML/XML security or dependency configs.
- Dockerfiles, deployment manifests.
- Front-end JavaScript.
- Policy files used by gateways/proxies.

If those files matter, apply **rules/tools tailored to their format**, rather than adding their paths to a Java-only analyzer's include list and assuming they were checked.

## 13. PR-Only Scans, Incremental Analysis, and Lingering Vulnerability Risks

Many systems run analysis only on files **changed in a pull request** to save time. This is useful, yet distinct from whole-system inspection.

### 13.1. “Unchanged” Does Not Mean “Unrelated”

Suppose a PR edits `sanitize` in module A while a dangerous sink in module B stays untouched:

```text
PR changed:
    module-a/Sanitizer.java

Unchanged:
    module-b/SqlGateway.java
```

Scanning only changed files and ignoring module B can **miss** a newly introduced interprocedural taint path. Interprocedural rules require enough scope to see **source, propagation, and sink**; a single-file window may be insufficient.

### 13.2. Incremental Caches Need Proper Invalidation

A tool can reuse cached results for unchanged code. Yet a method's dependencies, classpath, annotations, or rule set can change, invalidating stale results.

Reliable incremental analysis must track which inputs render **a summary or finding stale**. Without sound invalidation, `0 new findings` is merely a signal from **incremental scope**, not upgradeable into clean verification of the entire release.

### 13.3. Coordinated Policy

A practical approach:

- **Fast IDE/PR:** scan changed parts with suitable rules for early feedback.
- **Mandatory CI:** verify critical modules and rules within policy scope.
- **Release/periodic:** run full scans or reconcile verified cached results.
- **After include/exclude config changes:** re-run checks over affected scope; never keep an old `PASS` badge when scope premises changed.

No single schedule fits every organization; the crux is **never labeling PR-diff results as a full scan**.

## 14. Verifying Exclusions with Sentinel Tests

An exclude config can **look reasonable** while matching the wrong files. Beyond reading configuration, teams can create a **sentinel test** to verify rules and scope.

A **sentinel** is a test code sample/unit engineered to trigger **an expected, automatically verifiable finding** under an enabled rule.

### 14.1. Test Scenario in an Isolated Environment

1. Choose a rule **confirmed active** with a simple, stable violation pattern.
2. Place a fixture in a directory **that must be scanned**, using an isolated branch/test workspace (never ship intentional bugs into production).
3. Run the analyzer with the exact CI configuration.
4. Confirm the report contains a **finding with the expected rule ID and fixture path**.
5. Place an equivalent fixture in an **approved excluded** directory and verify it is not counted among **required units**.
6. Deliberately test a lookalike path that **should not be excluded**, e.g. `security-review` vs. `security`, to catch overly broad patterns.
7. Remove fixtures from production artifacts after testing.

Example fixture tree:

```text
fixtures/expected-included/Sentinel.java
fixtures/expected-excluded/generated/Sentinel.java
fixtures/expected-included/security/SecuritySentinel.java
```

Depending on the tool, fixtures may need to sit **in a valid source set, compile to classfiles, or be imported into architecture tests**, not merely sit outside the build.

### 14.2. Do Not Check Only “Warning” vs. “No Warning”

If the rule is disabled, even the included fixture emits no finding. In that case, zero warnings in the excluded directory **does not prove the exclude works**.

Verify simultaneously:

```text
Included fixture:
    discovered = true
    analyzed = true
    expected rule finding = present

Approved excluded fixture:
    recognized by policy = true
    excluded status = recorded

Accidentally excluded critical fixture:
    expected to be analyzed
    if absent -> FAIL scope verification
```

For complex analysis rules, the sentinel should represent a bug pattern the checker genuinely supports; never infer all rules catch the same pattern. Sentinel outcomes prove **the scanner pipeline and rule operate on that fixture**, not that every bug can be found.

## 15. Testing Include/Exclude Policies by Matching Checks

Before approving a pattern, build an **expected test table**. Example for a hypothetical config excluding strictly `build/generated/sources/**` inside a module:

| Path relative to module | Expected | Reason |
|---|---|---|
| `src/main/java/com/acme/security/AuthFilter.java` | INCLUDE | Production authorization code |
| `src/main/java/com/acme/payment/ChargeService.java` | INCLUDE | Production financial code |
| `src/main/java/com/acme/legacy/OldHandler.java` | INCLUDE | Legacy still resides in runtime artifact |
| `build/generated/sources/annotationProcessor/java/main/Meta.java` | EXCLUDE from selected source style checks | Specific generated source policy |
| `src/main/java/com/acme/generated/ManualAdapter.java` | INCLUDE | Folder name looks generated, yet team owns code |
| `src/test/java/com/acme/AuthFilterTest.java` | RULE-DEPENDENT | Tests may be out of production rule scope yet in test rules |
| `build/classes/java/main/com/acme/security/AuthFilter.class` | TOOL-DEPENDENT | Bytecode analyzer may need to INCLUDE |

Then run the **exact tool's matcher check or a verified fixture script** to confirm real outcomes. The expected table is policy; matcher output is evidence.

### 15.1. Do Not Use Overly Broad Substring Patterns

If a rule filters paths by checking “contains `test`,” it can confuse:

```text
src/main/java/com/acme/TestPaymentGateway.java
src/main/java/com/acme/ContestService.java
src/test/java/com/acme/PaymentGatewayTest.java
```

The name `TestPaymentGateway` does not prove it is test source. Likewise, `legacy` in a package name does not prove code never executes.

**Prefer verified module/source-set boundaries first**, then narrow path patterns. Never use an ambiguous regex to substitute for build metadata you already have.

## 16. Risk-Based Exclusions and High-Criticality Code

Sometimes analysis budgets are bounded and heavy rules cannot run on every method. In such cases, classify **priority and risk levels of reduced-coverage areas** rather than silently dropping code.

### 16.1. Areas to Protect with Priority

- Entry points receiving external requests or messages.
- Authentication, authorization, RBAC/ABAC, token validation.
- SQL/query handling, file paths, command invocation, serialization, and secrets.
- Payment, billing, inventory, transaction policies.
- JNI/native calls and reflection/plugin code at trust boundaries.
- Modules handling sensitive data with high blast radius when wrong.
- Code shared by many modules or acting as central integration points.

A simple nullness rule can run project-wide, while heavier interprocedural taint rules prioritize deep checks on critical entries/sinks. Still, if security policy declares an area **mandatory**, timeouts/skips must mark the gate **INCOMPLETE**; never report “no risk” when evidence is missing.

### 16.2. Exclusions Must Have Compensating Controls

If code cannot be scanned by the current analyzer, compensating options include:

- Another static analyzer supporting the relevant syntax/bytecode/APIs.
- Targeted security review for mandatory code.
- Integration testing, fuzzing, or contract testing for critical paths.
- Dependency/SCA scanning for third-party code.
- Generator/template controls and output verification.
- Upgrading tool versions or improving classpaths to remove the technical blocker behind the exclusion.

**Compensating controls do not turn excluded code into “scanned.”** Reports must state what lacked coverage, who accepted it, and what supplemental evidence was used.

## 17. Quality Gates Must Separate Analysis Outcomes from Completeness

A CI policy should distinguish three main outcomes:

| Status | Meaning | Action |
|---|---|---|
| `PASS` | Right scope, mandatory rules finished; no findings exceeding policy | Can proceed to next step per policy |
| `FAIL` | Findings violate policy in analyzed portions | Fix or process an approved exemption |
| `INCOMPLETE` | Could not prove required scope/rules completed | Do not treat as clean; investigate scope/errors |

If **both findings and incompleteness** occur, report **two status dimensions** (e.g., `INCOMPLETE + FINDINGS_PRESENT`) instead of dropping findings or turning the job green.

### 17.1. Illustrative Gate Logic

```text
function evaluate(run, policy):
    if not run.started:
        return INCOMPLETE("Analyzer not run")

    if not run.reportIsCurrent or not run.reportIsValid:
        return INCOMPLETE("Missing/stale/invalid report")

    expected = inventoryFromApprovedPolicy(policy)
    successful = unitsSuccessfullyAnalyzed(run)

    if expected is unexpectedly empty:
        return INCOMPLETE("Suspicious empty scope")

    if any unit in expected not in successful:
        return INCOMPLETE("Missing required units or rules")

    if run.hasUnresolvedRequiredRuleErrorOrTimeout:
        return INCOMPLETE("Analysis error or timeout")

    if run.findingsExceedPolicyThreshold:
        return FAIL("Policy findings present")

    return PASS("Complete for declared scope and rules")
```

This is **pseudocode**, not a Gradle/PMD/SpotBugs API. When implementing, inspect the actual statuses emitted by each tool.

### 17.2. Exit Code 0 Is Not Enough

A process returning exit code 0 may mean only “no fatal program error occurred” or “no findings crossed threshold.” It does not automatically guarantee:

- Every module's task ran.
- Include/exclude sets matched policy.
- All interprocedural rules finished without timing out.
- Reports belong to the right commit.
- No findings were hidden by suppressions or baselines.

Therefore, **manifests, report provenance, logs, and completion statuses** are essential supporting signals.

## 18. Synthesis Scenario: A Green Badge on an Under-Scoped Scan

A project has three production modules:

```text
app:      80 Java files
gateway:  35 Java files
billing:  45 Java files
----------------------
Total:   160 Java files
```

Policy requires **all 160 files** to undergo a set of security rules. Actual CI run:

- `app`: 80 files scanned cleanly, 0 findings.
- `billing`: 40 files scanned cleanly, 5 files timed out on the taint rule.
- `gateway`: 35 files dropped by an unintended `**/gateway/**` pattern.
- Dashboard shows `0 critical findings` and the wrapper task exits cleanly.

Policy evaluation:

```text
Expected required:              160
Successfully analyzed:          120
Timed out:                        5
Unexpectedly excluded:           35
Missing required result:         40

Findings reported:                0
Execution coverage:           75.0%
Final quality gate:     INCOMPLETE
```

Someone glancing only at `0 critical findings` might assume request-handling code in `gateway` is safe. In reality, **the entire `gateway` module has zero analysis results**.

### 18.1. Recommended Remediation Sequence

1. Confirm 160 files is the accurate inventory of required scope.
2. Verify `**/gateway/**` actually caused the 35 missing files, rather than a parser error or missing task.
3. Narrow/remove the exclusion per policy and test the matcher against `TokenFilter.java` and `AccessGate.java`.
4. Investigate the 5 timeouts in `billing`; keep status incomplete until resolved or governed by an explicit policy exception.
5. Re-run the analyzer across **the entire required scope** with the same ruleset and verified artifact/commit.
6. Verify manifests, reports, logs, and quality gate; handle any new findings by severity.
7. Add regression tests so future PRs cannot accidentally exclude `gateway` again.

**Never “fix” the metric by lowering the denominator to 120 files** when policy still requires 160. The denominator must come from **approved inspection requirements**, not merely whatever the analyzer happened to see.

## 19. False Positives, False Negatives, and Unknowns

### 19.1. False Negative Due to Exclusion

A real NPE sits in `AuthFilter.java`, yet the file is excluded. The analyzer reports 0 NPEs. This is a **coverage detection gap**, not evidence of flawed nullness reasoning on the code it did inspect.

### 19.2. False Positive Due to Incomplete Scope/Model

A taint rule may lack a summary for a library or implementation, conservatively assuming data remains unsanitized and flagging an actually unfeasible dangerous path. This can be a **conservative-modeling false positive**, needing a completely different fix from an excluded security file.

### 19.3. Unknown Due to Incomplete Analysis

If the scanner times out or fails to parse a required file, there is insufficient evidence to call that file **clean** or **dirty**. The honest status is `UNKNOWN/INCOMPLETE`, while preserving all findings reported elsewhere.

### 19.4. Two-Way Triage on Findings

When reviewing a warning in code A, do not dismiss it because “no path to code B appears in the call graph.” If class B was excluded, lacked classpath entries, or was never compiled, a **missing call edge** may have distorted the model.

Concluding “no path reaches a sink” is reliable only within verified **entry points, classpaths, class sets, rules, and runtime models**.

## 20. Code Review Audit Process for Exclusion Changes

When a PR modifies `include/exclude`, review it as a change affecting **safety control boundaries**, not harmless formatting.

1. **Identify the reason:** timeout, false positive, generated code, speedup, or module reorganization?
2. **Diff the file set before/after:** which files/classes/rules newly lost coverage?
3. **Flag sensitive areas:** did authentication, authorization, payment, database, or resource management disappear?
4. **Check policy:** is the exclusion rule-specific or scanner-wide? Approved by owners?
5. **Check the matcher:** does the pattern match unintended folders, case differences, slashes, or module roots?
6. **Check artifacts:** do excluded files ship in the production JAR/deployment?
7. **Reconcile coverage:** expected inventory, analyzed units, and timeouts/skips after the change.
8. **Check sentinels:** positive fixtures still get analyzed; negative fixtures are skipped only per policy.
9. **Record exemption and review date:** never let vague patterns live indefinitely.
10. **Re-run full-scope checks:** do not reuse stale reports from before the config change.

An effective reviewer question:

> “Can we list the exact files/rules losing coverage from this PR, the approval rationale, and evidence that critical code remains verified?”

This is far more concrete than asking only “is the build green?”

## 21. Self-Check Exercises

### Exercise 1 — Scope and Conclusions

An analyzer scans 70/90 production Java files with zero findings. The remaining 20 files fall outside the include pattern. Can we conclude all 90 files are clean? What do you need to know about those 20 files?

### Exercise 2 — Overly Broad Glob

Suppose a tool uses multi-level globs like the examples in this lesson. A policy excludes `**/security/**` in a project containing `src/main/java/.../security/AuthFilter.java`. What risk arises? Propose how to replace the pattern or policy.

### Exercise 3 — Source and Bytecode

A PMD task scans all `src/main/java` of `app`, yet a SpotBugs task receives only `app/build/classes/java/main` and lacks `gateway`. Can we combine two “0 warnings” outcomes into “both `app` and `gateway` are clean”? Why?

### Exercise 4 — Generated Code

A team excludes `**/generated/**` from all rules. A generated controller gets packaged into the production JAR. State two questions to answer before approving this exclusion.

### Exercise 5 — Calculating Coverage

Given `P` of 200 units, `X` of 20 approved exclusions for a rule, and `A` containing 171 required units successfully analyzed, compute `|E|`, `|U|`, and `C_execution`. What should the gate status be if there are zero findings?

### Exercise 6 — Exclusion vs. Suppression

One file has 3 baselined findings; another file was excluded during discovery. Should both carry the label `ANALYZED_CLEAN`? Why?

### Exercise 7 — PR-Only Scan

A PR modifies only `Sanitizer.java`, which has a data path into untouched `SqlGateway.java`. Why can scanning only changed files miss a new bug? Which analysis needs broader scope?

### Exercise 8 — Sentinel

A fixture with an intentional defect sits in `included`, yet the scanner emits no finding; the `excluded` fixture also emits none. Can we conclude exclusions work properly? Give at least three alternative hypotheses.

### Exercise 9 — Empty Report, Skipped Task

Gradle returns `NO-SOURCE` for an analyzer on `gateway`, even though the module holds production classes. How should the quality gate respond? What should be checked?

### Exercise 10 — Directory Rename

A `security` directory is renamed `Security`. In environment A, the exclude pattern still matches; in environment B, it fails to match. Why the discrepancy? How do you write tests independent of faulty assumptions?

### Exercise 11 — Rule-Level Matrix

A file runs 4 rules: 3 complete, while 1 taint rule times out. Can the file be marked `ANALYZED` across all checks? What is a better manifest structure?

### Exercise 12 — Policy Review

A PR adds exclude `**/legacy/**` citing “too many false positives.” Code in `legacy` still serves production requests. Propose better alternatives than turning off the entire scanner on that folder.

### Suggested Answers

- **Exercise 1:** No. Know whether the 20 files are mandatory scope or approved exclusions, whether they run in production, and whether another scanner covers them; unverified status is `INCOMPLETE`.
- **Exercise 2:** Rules may drop all security logic; exclude narrowly by exact generated/test fixture paths and rules, keeping production security inside mandatory scope.
- **Exercise 3:** No. PMD and SpotBugs check different inputs/rules; `gateway` was never scanned by the bytecode analyzer, so conclusions apply strictly per tool/scope.
- **Exercise 4:** Is the generated controller scanned at bytecode level or checked at generator/template level? Which security rules still apply to the production artifact, and who owns exemption review?
- **Exercise 5:** `|E|=200-20=180`; `|U|=180-171=9`; `C=171/180×100%=95%`. Gate is `INCOMPLETE` while 9 required units remain unfinished.
- **Exercise 6:** No. The baselined file was scanned and has accepted/hidden findings; the excluded file may never have been scanned. Neither equals `ANALYZED_CLEAN`.
- **Exercise 7:** Summary/propagation changed in file A and created a new taint path to sink B; interprocedural analysis with sufficient callees/entries/sinks in scope—or accurately invalidated incremental caches—is required.
- **Exercise 8:** No. The rule may be disabled, the fixture's source set unselected, parsing failed, the fixture not actually violating the contract, or reports filtered.
- **Exercise 9:** `INCOMPLETE`. Check source sets, module tasks, applied plugins, file discovery, compiler outputs, configurations, and manifests; never treat `NO-SOURCE` as clean when inventory expects code.
- **Exercise 10:** Matchers may be case-sensitive or case-insensitive depending on OS/tool/config. Verify with path tables and tests on the target CI environment instead of guessing.
- **Exercise 11:** No. Track `(file/class, rule)` units with individual statuses; the taint rule is `TIMED_OUT` and total required scope is incomplete.
- **Exercise 12:** Triage false positives per rule, improve summaries/annotations, use justified suppressions or narrow rule-level exemptions, prioritize scanning production-executed legacy code, and set a review deadline.

## 22. Operator Checklist for Static Analysis

- [ ] An independent inventory exists for **modules, source sets, files/classes, and required rules**.
- [ ] Includes/excludes are verified against **exact path roots and matcher semantics**.
- [ ] No overly broad pattern accidentally drops **security, gateway, payment, data-access, or production legacy code**.
- [ ] Approved exclusions record **reason, owner, rule scope, and review deadline**.
- [ ] Source analyzers and bytecode analyzers each have separately defined scopes.
- [ ] Generated code is classified by **runtime artifact and compensating controls**, not merely folder name.
- [ ] Build/CI actually invokes tasks on every mandatory module with no unexpected `NO-SOURCE`.
- [ ] Report manifests record **analyzed, excluded, skipped, timed out, failed**, not just finding counts.
- [ ] `0 findings` does not automatically become PASS while required units/rules remain incomplete.
- [ ] Reports/cached results match **commit, tool version, ruleset, and classpath**.
- [ ] Exclusion changes include a **scope diff**, matcher/sentinel tests, and review as a risk-control change.
- [ ] Source sets, languages, or artifacts unsupported by the Java analyzer have appropriate supplemental verification workflows.

## 23. Summary

**Exclusion paths are inspection-scope decisions**, not fixes inside the program. An overly broad glob or regex can cause files handling authentication, authorization, payments, and critical data processing to go **unanalyzed** while dashboards still display **0 findings**.

To trust Java static analysis results, separate **include/exclude during discovery**, **failures during rule execution**, **suppression/baseline in reporting**, and **skipped tasks in the build**. Then use an independent inventory and manifest to prove required code/rules completed; wherever evidence is lacking, record **INCOMPLETE**, not “clean.”

When designing IDEs, builds, and CI, apply narrow, owned exclusions, verify patterns with real tests, prioritize high-risk code, and always reconcile **requested scope** against **actually scanned scope**. This is foundational for ensuring static analysis warnings, false-positive rates, and green badges carry real meaning.
