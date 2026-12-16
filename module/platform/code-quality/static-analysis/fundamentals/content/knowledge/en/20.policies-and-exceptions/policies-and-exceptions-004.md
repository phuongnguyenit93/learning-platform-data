# Distinguishing Rule Disabling, Report Filtering, Source Exclusion, and Localized Suppression

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study static analysis of Java source code and bytecode—from control-flow graphs, data flow, and abstract interpretation to rules detecting bugs and security risks. When integrating tools into **IDE, build, and CI**, a question just as important as detection algorithms is: **why did a warning appear, why did a warning disappear, and which policy altered the result?**

The **Policies and Exceptions** chapter focuses on four mechanisms that are very easy to confuse:

1. **Rule disabling:** stopping a checking rule from applying within its configured scope.
2. **Report filtering:** the rule may still run and generate results, yet only a subset of findings is shown or routed to a reporting channel.
3. **Source exclusion:** omitting certain files, directories, modules, or artifacts from the **analysis target set**, which can also affect building control and data flow.
4. **Localized suppression:** placing an exception for a finding/rule at a specific location or code scope, typically via annotations, comments, configuration, or exception-management records.

These four mechanisms are **not synonymous**. A dashboard showing fewer warnings may mean code was fixed, or it may mean a rule was disabled, findings were hidden, a module was excluded, or an exception was added. Without separating them, a team can accidentally create **false negatives in its reporting pipeline** without making the application any safer.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the four mechanisms and identify whether each affects **analysis, detection, display, or exception handling**.
2. Distinguish **code scanned as a target** from code present only on the **classpath** to support interprocedural analysis.
3. Read statuses accurately, including `0 findings`, `0 new issues`, `analysis passed`, `suppressed`, and `excluded`.
4. Explain why disabling a rule or excluding code can hide real bugs, and why display filtering is not proof of remediation.
5. Use Java examples and **illustrative, tool-agnostic** configurations to recognize a policy's scope of impact.
6. Evaluate a suppression request: **proven false positive, duplicate, accepted risk, or still insufficient information?**
7. Design review workflows, expirations, owners, and periodic audits for exceptions.
8. Build a checklist to verify **effective configuration and raw results** when integrating static analysis into Maven/Gradle, IDE, or CI.

## 2. How Is a Warning Produced and Seen?

Picture a conceptual analysis pipeline:

~~~mermaid
flowchart TD
    A["Repository / build artifacts"] --> B["Select modules, source sets, and source/bytecode targets"]
    B --> C["Build AST, CFG, call graph, data-flow/IR"]
    C --> D["Enabled rules and supporting models"]
    D --> E["Candidate findings / engine output"]
    E --> F["Apply suppression policies and classification"]
    F --> G["UI, severity, new-code, baseline filters"]
    G --> H["Dashboard, SARIF/report, IDE, and CI gate"]
    X["Source exclusion"] -.-> B
    Y["Disable rule"] -.-> D
    Z["Localized suppression"] -.-> F
    W["Report filtering"] -.-> G
~~~

**This diagram is a mental model, not a mandatory pipeline for every scanner.** A tool may handle suppressions **during rule execution** before creating findings, or filter data across multiple stages. Some filtering options run **before** analysis; when they do, they are no longer "pure report filtering" in the sense of this lesson.

Key takeaway: to know why a warning disappeared, verify the **processing layer** and **effective execution configuration**.

### 2.1. Four Distinct Questions

| Question | Related Mechanism |
| --- | --- |
| **Is the rule still run on this code?** | Rule enable/disable and rule scope |
| **Is the file/class still an analysis target?** | Include/exclude sources or artifacts |
| **Is a specific finding allowed to be ignored?** | Suppression and exception policy |
| **Are existing findings shown or gated?** | Report filters, baselines, severity, new-code filters |

You cannot deduce the answer to the first question from the answer to the fourth. For example, **0 displayed warnings** does not prove **0 findings detected by the engine**.

## 3. Comparison Table of the Four Mechanisms

| Criterion | Rule Disabling | Report Filtering | Source Exclusion | Localized Suppression |
| --- | --- | --- | --- | --- |
| **Typical scope** | A rule or rule group across project/profile | Findings by severity, status, new-code, or filter | Files, folders, modules, source sets, artifacts | Rule and code location/symbol or bounded region |
| **Does the rule run?** | No, for disabled rules | **Yes**, if pure post-processing filter | Not on excluded targets; context behavior varies by engine | Engine-dependent; may still run or drop finding early |
| **Is data still analyzed?** | Other rules may still analyze | Usually preserved | May miss parts of CFG/call graph/data-flow | Usually does not drop whole file, but must verify |
| **Can findings remain in raw results?** | Usually not created by the rule | Often yes | Not generated on unscanned targets; interprocedural effect varies | **Depends** on where the engine applies suppression |
| **Main risk** | Stops detecting the bug class checked by the rule | Confusing "hidden" with "fixed" | Losing scope and data paths | Overbroad or stale exceptions |
| **Valid use** | Rule inapplicable under approved policy | Prioritizing dashboards or report views | Code genuinely out of scope; style-only rules for generated code | Proven FP or approved exception close to the location |
| **Evidence to record** | Rule ID, rationale, owner, scope | Filter, raw count, report/gate semantics | Paths, artifacts, counts, dependency behavior | Finding/rule ID, symbol/location, reason, expiry/review |

This table describes **common tendencies**, not a universal contract across all tools. Check documentation and logs for the actual scanner version before stating precisely whether a rule ran or findings remain in raw output.

## 4. Rule Disabling: Changing Detection Capability

**Disabling a rule** means the rule no longer checks cases within the scope where it was turned off. For instance, if a scanner has a rule detecting null dereferences, turning it off leaves the application **unchecked by that rule**, even though the Java code can still throw `NullPointerException`.

~~~java
final class ProfileService {
    static int unsafeLength(String displayName) {
        return displayName.length(); // Potential NPE when displayName == null
    }
}
~~~

A nullness check may warn on a call `unsafeLength(null)`. **Disabling the nullness rule does not make `displayName` non-null** and does not alter runtime behavior.

### 4.1. Illustrative Configuration

~~~yaml
# HYPOTHETICAL CONFIG; NOT syntax for any specific tool.
rules:
  possible-null-dereference:
    enabled: false
  possible-sql-injection:
    enabled: true
~~~

In this model, the nullness rule does not run, while the SQL injection rule remains active. How a scanner toggles rules—via profiles, rule sets, plugins, or CLI flags—depends on that specific tool.

### 4.2. What Scope Does Disabling a Rule Affect?

Ask:

- Is the rule disabled **organization-wide**, for one repo, one module, or one job?
- Do IDE and CI use **the same profile**?
- Is there another rule with a different ID detecting a similar bug class?
- Is the rule re-enabled at the release/security gate?
- Has the impact on recall and previously real bug paths been evaluated?

Disabling a rule because of many FPs is a decision to **reduce inspection coverage**; making it safe requires evidence and alternative controls, not just writing "noise reduced."

### 4.3. Rule Disabling Differs from Lowering Severity

Lowering severity from "high" to "info" **does not necessarily disable the rule**. It may still emit findings while no longer failing CI at a threshold. That is typically a **reporting/gating change**, not a detection-algorithm change.

## 5. Report Filtering: Results May Still Exist

A **pure report filter** affects **viewing, exporting, or counting findings in certain metrics** after detection has already occurred.

Suppose an engine emits:

~~~text
Raw findings:
  F-001: possible-null-dereference, severity=medium
  F-002: possible-sql-injection, severity=high
  F-003: dead-code, severity=low
~~~

A dashboard showing only `high` findings might display:

~~~text
Visible findings after severity filter:
  F-002: possible-sql-injection, severity=high
~~~

**This does not mean F-001 and F-003 were fixed or do not exist.** They are merely hidden from that view, provided the filter is truly post-processing.

### 5.1. Filter/Report Types Easily Misinterpreted

| Filter / Report | What May Happen | What Must Not Be Concluded |
| --- | --- | --- |
| **Severity threshold** | Only high/critical warnings shown | Medium/low has no remaining bugs |
| **New code / changed lines** | Only new findings in PR shown | Legacy code has no bugs |
| **Baseline** | Pre-existing findings hidden/marked | Old bugs were fixed |
| **Issue status** | Closed/accepted/false-positive hidden | Every hidden issue is an FP |
| **Branch/module view** | Shows findings from one branch/module | Whole repository was checked |
| **Ownership/team view** | Shows only one team's findings | Other modules have no bugs |

### 5.2. Comparing Raw, Suppressed, and Visible Counts

An operational report should separate these result sets when supported by the tool:

~~~text
Analyzed target count      : files/classes/modules actually scanned
Detected findings          : findings produced by the engine (if measurable)
Suppressed findings        : findings exempted by policy (if exported by engine)
Hidden by reporting filter : findings absent from a specific view
Visible findings           : findings shown in the UI
Gate-blocking findings     : findings counted toward build-failure conditions
~~~

This is a **measurement model**, not mandatory fields on every scanner. Some engines drop findings when applying suppressions so no raw count remains to query; in that case, rely on the metrics and logs the engine actually exposes rather than guessing hidden counts.

### 5.3. Where in the Pipeline Does Filtering Happen?

A filter placed on a **dashboard** may affect display only. Yet a CLI argument named `exclude` or `filter` might stop the scanner from **analyzing** files/rules upfront. Therefore, before calling something "report filtering," confirm it **does not alter targets or the active rule set**.

## 6. Source Exclusion: Changing What Is Analyzed

**Source exclusion** removes items such as files, folders, source roots, modules, source sets, or artifacts from the target scope processed by the analyzer.

Suppose a Java system has:

~~~text
project/
  api/
    src/main/java/...
    src/test/java/...
  domain/
    src/main/java/...
  worker/
    src/main/java/...
  generated/
    src/main/java/...
~~~

If the scanner is configured to analyze only `api/src/main/java`, the `domain` and `worker` modules may **not be treated as targets**.

### 6.1. Why Safety Cannot Be Inferred from Missing Targets

~~~java
// worker/src/main/java/.../ReportWorker.java
final class ReportWorker {
    static String sqlForOwner(String owner) {
        return "SELECT id FROM reports WHERE owner = '" + owner + "'";
    }
}
~~~

Suppose `owner` comes from an untrusted message queue. This method can contribute to a SQL injection path if its output executes through a raw SQL API.

A job scanning only `api` reporting `0 SQL warnings` **does not prove** data paths in `worker` were checked. If the intended scope is **the entire system**, this is a coverage gap; if the job was scoped to scan `api` only, state explicitly that **worker is out of scope**, rather than blaming the scanner's internal logic.

### 6.2. Illustrative Source Exclusion Configuration

~~~yaml
# HYPOTHETICAL; not a standard Gradle/Maven/scanner config file.
targets:
  include:
    - "api/src/main/java/**"
    - "domain/src/main/java/**"
  exclude:
    - "**/generated-examples/**"
    - "**/old-fixtures/**"
~~~

Patterns with `**` merely illustrate scope expressions; glob syntax, precedence of `include`/`exclude`, and application to source vs. bytecode vary by tool.

### 6.3. Excluding Targets vs. Removing Dependencies from Classpath

Distinguish:

~~~text
TARGET SET:
  Files/classes on which rules must run and report findings

ANALYSIS CLASSPATH:
  Classes/JARs needed to resolve types, calls, inheritance, or build summaries
~~~

An external library may **not be a target for style warnings**, yet must remain on the classpath or be modeled with summaries for interprocedural data-flow analysis.

If callees are dropped from context altogether, the analyzer may miss method bodies, return relations, or side effects; if bytecode stays as context without emitting library findings, certain paths can still be analyzed properly. **These two behaviors depend on the engine and configuration policy**, not to be guessed from a single exclude line.

### 6.4. Not Scanning Tests Does Not Mean Removing Tests from the Build

In Maven/Gradle, skipping rules on `src/test/java` **differs** from not compiling tests, not running tests, or deleting test dependencies. These actions have different effects and must be stated clearly in the job.

## 7. Source Exclusion and Generated Code: A Case Requiring Attention

Generated sources can come from annotation processors, OpenAPI, protobuf, mapper generators, or frameworks. Many teams want to avoid style warnings on generated code because it cannot be edited by hand. However, **generated code can also sit on taint paths or call graphs**.

Suppose:

~~~text
HTTP Controller (hand-written)
  -> GeneratedMapper (generated)
  -> DomainService (hand-written)
  -> Repository (hand-written)
  -> SQL sink
~~~

If the tool **does not construct data flow through `GeneratedMapper`**, it can lose a real source-to-sink path.

### 7.1. Two Very Different Policy Approaches

| Policy Toward Generated Code | Consequences to Verify |
| --- | --- |
| **Do not display style findings** on generated code | May still keep classes/flows as context, if tool supports it |
| **Completely exclude generated source/bytecode** from analysis | May lose type resolution, call graph, and data flow |
| **Keep generated code as dependency/summary** | May preserve partial flows; model must be verified |
| **Scan generated source only for security rules** | Can cut style noise while keeping security checks |

**No single policy is always right.** The choice depends on whether generated code runs in production, how the scanner separates rule targets from data-flow context, and system risk.

### 7.2. Source Scanning vs. Bytecode Scanning

Excluding `src/generated/java` from a source scanner does not automatically exclude generated classes from a bytecode scanner if they already reside in `build/classes` or a JAR. Conversely, scanning source while skipping compiled artifacts may leave bytecode rules with no input.

For accurate audits, record the **exact toolset, inputs, and actual targets**.

## 8. Localized Suppression: A Narrow-Scope Exception

**Localized suppression** allows a specific warning/rule **not to be reported or counted** at a specified code location or scope.

The scope can be:

- An expression/line (if supported by the tool).
- A local declaration or statement.
- A method.
- A class.
- A file or region.
- A **rule ID + symbol/location** pair managed outside source.

**"Localized" does not automatically mean strictly one line.** An annotation placed on a method can apply to the **entire method**, hiding new findings added later.

### 8.1. Standard Java `@SuppressWarnings` Example

Java provides the `@SuppressWarnings` annotation so the compiler or tools recognizing it can ignore designated warnings:

~~~java
final class LegacyAdapter {
    @Deprecated
    static String oldApi() {
        return "legacy";
    }

    @SuppressWarnings("deprecation")
    static String callOldApi() {
        return oldApi();
    }
}
~~~

In this example, `"deprecation"` is a warning category recognized by standard Java compilers. The annotation **does not change** the return value, fix legacy code, or create new runtime guarantees.

**Key point:** `@SuppressWarnings("some-security-rule")` **does not guarantee** that a rule in an arbitrary static-analysis engine will be suppressed. Tools use different rule IDs, annotations, comments, or config files; some **do not** honor `@SuppressWarnings` for their rules.

### 8.2. Do Not Use Suppression as a Bug Fix

~~~java
static int unsafe(String input) {
    return input.length();
}
~~~

If `input` can be null without a guard, NPE risk remains **despite suppression**. The real action is fixing the contract or control flow:

~~~java
static int lengthOrZero(String input) {
    return input == null ? 0 : input.length();
}
~~~

Returning `0` is an illustrative business policy, not a universal rule. Throwing an intentional exception when null is invalid is another option, provided the precondition is clear.

### 8.3. Suppression via Comments or External Files

A tool may allow an inline/preceding comment marker, or an external exception file keyed by `rule ID`, `path`, and `location`. Exact syntax **is not standardized** across SpotBugs, Checkstyle, SonarJava, Semgrep, CodeQL, and other engines.

Conceptual template:

~~~text
SUPPRESSION RECORD (descriptive, NOT directly executable):
  rule: possible-null-dereference
  source: src/main/java/example/LegacyParser.java
  symbol: LegacyParser.parse(...)
  location: verified expression
  rationale: false positive confirmed via guard and path proof
  owner: quality-team
  review-trigger: code or analyzer model changes
~~~

A suppression in such a system may exist in **reporting output** or be applied **prior to output generation**, depending on the engine. Do not assume raw SARIF/JSON always retains suppressed findings.

## 9. One Java Bug, Four Different Policies

Consider:

~~~java
final class Greeting {
    static int length(String userName) {
        return userName.length();
    }
}
~~~

Suppose the method is called with `null` from a valid entry point, so a real NPE path exists.

| Action | Can the Nullness Rule Emit a Finding? | Does the Code Stop Throwing NPE? |
| --- | --- | --- |
| **Disable nullness rule** | No, for the disabled rule | **No** |
| **Filter reports below High** | May have emitted, but hidden from view | **No** |
| **Exclude Greeting file from targets** | Not checked as target; interprocedural effect varies | **No** |
| **Suppress warning at Greeting.length** | This finding may be ignored/hidden | **No** |
| **Add proper guard or contract** | Rule may stop warning because path is now safe | **Potentially yes**, for the handled bug |

The difference lies in **program behavior**, not dashboard colors. Only proper changes to code/contracts/models backed by verification evidence let you conclude the real hazard has been addressed.

### 9.1. Finding-Count Drop Is Not a Standalone Safety Metric

Suppose before/after a config change:

~~~text
Before policy change:
  visible = 120

After policy change:
  visible = 15
~~~

You cannot infer that 105 bugs were fixed. Those 105 warnings may have been filtered, suppressed, disabled, or dropped from targets. To assess, compare **the same commit, same tool, same scope, and raw/configuration data**, classifying why each group of findings disappeared.

## 10. Suppression Governance: FP, Accepted Risk, and Duplicate

An approved suppression must rest on an **accurate finding classification**.

| Situation | Truth Assessment | Handling |
| --- | --- | --- |
| **Proven false positive** | Bug path is infeasible or property is not violated | Fix rule/model or narrow suppression with rationale |
| **True positive, fixable** | Real bug | Prioritize code fix and add tests |
| **True positive, risk accepted** | Bug remains real | Risk decision with owner, reason, and review cycle; may need exception |
| **Duplicate** | Multiple findings share one root cause | Merge issues/reports; do not auto-treat copies as FPs |
| **Unverified** | Insufficient TP/FP evidence | Keep under investigation; do not suppress permanently |
| **Outside rule scope** | Rule does not define the property of interest | Switch to suitable rule/check; document scope |

### 10.1. Accepted Risk Is Still Risk

If a real resource leak is confirmed yet the team agrees to defer it due to low impact scope, do not mark it **false positive** just to keep the dashboard clean. It is **accepted risk** or **deferred remediation**, requiring an owner and review date.

### 10.2. Suppressing "Because the Scanner Is Wrong" Needs Evidence

Example:

~~~java
static int lengthSafe(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
~~~

If the scanner still warns of null dereference at `input.length()`, a review can prove the `input==null` branch exits via `return` before the use. This **may** be an FP due to the rule or model data. Yet before suppressing, still verify:

- Is the scanner analyzing **the exact source and bytecode of the commit**?
- Is there another overload/method with the same name?
- Is any dynamic mutation involved? (In this snippet, local `String input` is not reassigned.)
- Which exact statement does the finding point to for the dereference?

Once verified, narrow suppression can make sense while the rule/model is fixed. **Evidence must accompany the decision.**

## 11. Suppression Scope: Broader Means Riskier

A class- or package-level annotation can mask more warnings than intended. A file ignore pattern can accidentally match an entire folder after refactoring.

### 11.1. Comparing Breadth

| Scope | Benefit | Risk |
| --- | --- | --- |
| **One rule at one expression** | Very few other findings affected | Tool may not support it |
| **One rule at one method** | Easy to maintain, ties to method contract | New bugs of the same rule inside the method may be masked |
| **One rule on a file/class** | Convenient for generated/legacy code | Masks new issues in that file/class |
| **Rule group on a module** | Cuts noise at scale | Approaches disabling rules on the module |
| **Repo-wide wildcard** | Easy to configure | Hard to prove no coverage loss |

The default principle should be the **smallest, most transparent scope possible**. If the tool lacks the desired granularity, document the limitation and add compensating controls.

### 11.2. Suppressions Can Affect New Code Over Time

A finding suppressed today because a guard held can become a real bug when a developer edits the method and drops the guard. If the exception applies to the whole method, the new bug may be **hidden**.

Therefore, re-review suppressions when:

- The method or code region changes.
- Dependencies/contracts change.
- The analyzer or rule version is upgraded.
- Organizational triage rules change.
- Exception expiry or risk-acceptance review date arrives.

## 12. Decision Sequence: Fix Code, Fix Model, or Add Exception?

A practical review workflow:

~~~mermaid
flowchart TD
    A["Receive finding / request to hide warning"] --> B["Confirm commit, module, rule, and path"]
    B --> C{"Real bug with evidence?"}
    C -->|Yes| D{"Can root cause be fixed?"}
    D -->|Yes| E["Fix code, contract, or config and retest"]
    D -->|Not yet| F["Manage accepted risk, owner, and review date"]
    C -->|No, proven FP| G["Fix analyzer/model or narrow evidence-backed suppression"]
    C -->|Unclear| H["Investigate further: guards, call chain, classpath, witness"]
    E --> I["Rescan with same scope/rules"]
    F --> I
    G --> I
    H --> B
    I --> J["Record decision; verify no unintended coverage loss"]
~~~

The diagram illustrates how to pick a **remediation path**, not a replacement for internal security rules or organizational approval policies.

### 12.1. Reasonable Priority Order

1. **Fix the real bug in code or API contract** if possible.
2. **Fix the analysis model** if the issue comes from missing summaries, false taint propagation, or conditions the tool missed.
3. **Narrow suppression** for proven FPs or formally decided exceptions.
4. **Report filtering** to prioritize work while keeping underlying data and counts transparent.
5. **Disable rule or exclude source** only with clear scope/policy justification and assessment of lost detection.

There is no rigid universal order for every organization; e.g., an inapplicable style rule can be disabled right away. For critical security rules, however, disabling/excluding requires proper risk evaluation.

## 13. Rule Profile Policies Across IDE, Build, and CI

A Java team may use layered checks:

~~~text
IDE:
  quick feedback, selected fast rules, user-dependent scanner

Pull request:
  approved rule set, report new issues, valid baseline

Main branch CI:
  full production module scope per policy

Release/security gate:
  critical rules + dependency checks + exception audit
~~~

This is a **suggested workflow framework**, not a default configuration for any specific tool. Avoid situations where the IDE warns on nullness while CI **has the nullness rule disabled** without anyone knowing.

### 13.1. Distinguish "PR Gate" from "Full Scan"

A policy may:

- Analyze the entire repository and only **gate** new findings on changed lines.
- Analyze only modified files.
- Use incremental analysis with caching and dependency graphs.
- Display new-issue reports while keeping old findings in the baseline.

These approaches have **different coverage**. "PR passed, 0 new issues" speaks only to the **PR gate condition**; it does not prove the system is bug-free in existing code.

### 13.2. Build Failure Conditions

A CI rule may fail when an unresolved high-severity finding exists, or when the **scanner failed/timed out**. These two statuses should be separated:

~~~text
CODE QUALITY GATE:
  Did any finding violate configured thresholds?

ANALYSIS COMPLETENESS GATE:
  Did the scanner complete and scan all required targets?
~~~

A job emitting no findings because the scanner failed to read bytecode **should not be counted as a code-quality pass**. Per team policy, scanner failures may need to fail the pipeline or raise an incomplete status for investigation.

## 14. Tracking Metrics Without Misleading the Team

Do not use `visible warning count` alone to measure security or quality progress. Separate these metrics if supported by the engine:

| Metric | What You Need to Know |
| --- | --- |
| **Analyzed modules/files/classes** | Actual scope vs. expectations |
| **Enabled/disabled rules** | Which bug classes are on/off |
| **Raw findings** | Findings recorded by the engine, when available |
| **Suppressed findings** | Exception counts/reasons, if reportable |
| **Visible findings** | Issues users see in the view |
| **Gate-blocking findings** | Findings causing CI to fail |
| **Baseline findings** | Legacy alerts under management |
| **New findings** | Alerts arising from recent changes |
| **Unresolved symbols / skipped files** | Areas prone to false negatives |
| **Suppression expiry/review debt** | Exceptions due for re-review |

A policy change can lower visible counts while raw counts and real risk stay unchanged. Dashboards should show **why numbers changed**, rather than turning every drop into a bug-fixing achievement.

### 14.1. Precision/Recall Cannot Be Computed from a Standalone Warning Count

- **Precision** requires knowing how many findings are TP vs. FP against trustworthy ground truth.
- **Recall** requires knowing how many real bugs were missed (FN).
- Simply hiding findings can alter precision/recall **of the displayed set** while the engine itself has not changed.
- Disabling rules or excluding code can raise FNs across the overall evaluation scope.

With only `0 visible findings`, there is not enough information to infer recall or absence of bugs.

## 15. Example Combining Multiple Mechanisms in One Pipeline

Suppose a project contains:

~~~text
app-api/
  src/main/java/.../HttpAdapter.java
  src/test/java/.../HttpAdapterTest.java
core/
  src/main/java/.../AccountService.java
batch-worker/
  src/main/java/.../ReportWorker.java
generated-mapper/
  build/generated/sources/.../MapperImpl.java
~~~

The team wants to prioritize security findings on pull requests. There are four different proposals:

| Proposal | Mechanism | Question to Ask |
| --- | --- | --- |
| "Disable XSS rule repo-wide" | **Disable rule** | Is the rule truly unsuitable, or are FPs pointing to a better model? |
| "Dashboard shows High/Critical only" | **Report filter** | Are raw/medium findings still tracked and used at another gate? |
| "Exclude `batch-worker` from scan" | **Source exclusion** | Does the worker handle untrusted input or contain important sinks? |
| "Ignore one warning in `AccountService.parse`" | **Localized suppression** | Is there FP evidence, exact rule ID, narrow scope, owner/review? |

### 15.1. Danger of Picking the Wrong Policy Mechanism

If the worker reads partner CSVs and passes data through the generated mapper to SQL, excluding the entire worker module or generated mapper from **data-flow analysis** can lose a real injection path.

If the goal is merely cutting style warnings on generated code, the preferred approach is **filtering style diagnostics on generated code while keeping data-flow context**, when the tool supports it. If unsupported, document the coverage reduction and consider alternatives.

### 15.2. Do Not Treat Every Style Warning as a Security Finding

Toggling a variable-naming or line-count rule has a different impact than toggling a SQL injection rule. Good policy evaluates **the property and the consequence of missing it**, rather than applying one template to every rule.

## 16. Differences Among Baseline, Suppression, and Filter

These three terms sometimes appear side by side in dashboards:

### 16.1. Baseline

A **baseline** is typically the set of findings known at a reference point. PR policy may require **not introducing new findings** relative to the baseline while managing legacy debt.

A baseline does not prove old findings are wrong. It merely **separates legacy debt from new debt**. If the baseline is updated carelessly, new bugs can be swallowed into the "existing" bucket.

### 16.2. Suppression

A **suppression** is an intentional exception for a finding/rule/location, such as a proven false positive. It should have clear rationale, owner, and scope. Depending on the tool, suppressions live in source or config and may affect the engine or reporting at different stages.

### 16.3. Report Filter

A **filter** selects which subset of results is **viewed or gated**. A finding missing from a view because of a filter **does not automatically gain** a suppression decision or false-positive status.

### 16.4. Issue Workflow State

States such as `open`, `in progress`, `false positive`, `accepted risk`, `resolved`, or `won't fix` are **assessments/actions**, not scanner execution evidence. Do not lump all "closed" states into one "bug-free" bucket.

## 17. Verifying Policy Changes on Actual Results

Before and after modifying configuration, compare **the same commit, same artifacts, and same environment**, unless changing the tool/version itself is what is being tested.

### 17.1. Before–After Comparison Matrix

~~~text
Version/revision      : identical
Scanner + rule profile: record explicitly
Modules/source sets   : compare expected vs analyzed
Input artifacts       : source roots, class dirs, JARs
Rule IDs enabled      : before / after
Exclude patterns      : before / after
Suppressions          : added / removed / expanded
Reporting filters     : before / after
Raw / visible findings: compare if available
Scan status           : completed / partial / skipped
~~~

A warning can vanish for five reasons:

1. **Bug fixed** and the error path is no longer feasible.
2. **Rule/model changed** so it no longer flags the same path.
3. **Source/artifact excluded** from targets.
4. **Finding suppressed/hidden** by policy.
5. **Incomplete results** from build issues, timeouts, skips, or missing classpath.

Determine the true reason before marking "resolved."

### 17.2. Positive and Negative Tests for Rules and Policies

When tuning a rule or suppression, use verification cases:

~~~java
final class NullnessPolicyExamples {
    static int bad(String value) {
        return value.length(); // Risky if callers allow null
    }

    static int guarded(String value) {
        return value == null ? 0 : value.length();
    }
}
~~~

In a nullness-aware analysis test environment:

- **Positive control:** the rule should detect `bad` if no contract excludes null.
- **Negative control:** the rule should not report an NPE in `guarded` for this code.
- **Suppression check:** an exception added for a specific location must not accidentally mask a new finding elsewhere.
- **Scope check:** the module containing these cases was actually scanned.

You cannot infer from a single test case that a rule is accurate for every Java program; it only proves **specific configuration behavior** on the verified cases.

## 18. Managing Exceptions as Engineering Assets

A suppression or source exclusion can reduce coverage, so manage it like any change that impacts test assurance.

### 18.1. Recommended Metadata Fields

~~~text
Exception ID:
Rule ID and category:
Tool and version:
Location / module / source set:
Decision: FP / accepted risk / non-applicable rule
Evidence:
Reason for exception:
Owner:
Approver:
Created date:
Review-by date or review trigger:
Fallback control:
Reference to issue or change:
Expected coverage impact:
~~~

This is a **governance template**, not a file format for any specific scanner.

### 18.2. Risk-Based Approval Requirements

- Disabling an **inapplicable style rule** may only need a code-quality team decision.
- Disabling a **security source-to-sink rule** or excluding a module receiving external input should be reviewed by the appropriate quality/security owners.
- Suppressing a proven FP can be done narrowly with evidence during code review.
- Accepting a real risk must be marked **accepted risk**, never converted into a false positive.

These are **general engineering recommendations**; exact approval authority is determined by organizational policy.

### 18.3. Expiration and Re-Evaluation

Exceptions should include:

- **Triggers:** code changes, rule/model upgrades, dependency changes.
- **Review deadline:** especially for temporary exceptions or accepted risks.
- **Accountable contact:** responsible individual or team.
- **Traceability:** commit/PR and evidence behind the decision.

If a suppression becomes unnecessary after code fixes or scanner upgrades, remove it to **restore detection** if the code later changes.

## 19. Common Configuration and Reasoning Mistakes

| Mistake | Why It Is Wrong | Right Practice |
| --- | --- | --- |
| "0 visible findings means 0 bugs" | Could be filters, baselines, disabled rules, or source exclusions | Reconcile scope, rules, raw data, and scan status |
| Disabling an entire security rule due to a few FPs | Can miss many real bugs | Triage FPs, improve models, narrow exceptions |
| Excluding generated code from all analysis just to cut style noise | Can break interprocedural data-flow paths | Separate style reporting from data-flow context if supported |
| Treating every accepted risk as an FP | The risk is still real | Keep TP classification and separate acceptance decision |
| Adding arbitrary `@SuppressWarnings` assuming scanners honor it | Engines differ on supported keys and syntax | Check tool docs and output logs |
| Suppressing an entire class to silence one warning | New bugs of the same rule can be hidden | Use narrow scope and review triggers |
| Looking only at the dashboard without checking branch/filters | May show only partial data | Record filters, scope, and related counts |
| Not verifying source/bytecode matches the commit | Scan may use stale artifacts | Rebuild and check versions, JDK, classpath |
| Scanner timed out yet job still passes | Incomplete results | Track completeness separately and configure the gate |
| Treating raw and visible counts as the same set | Different policy layers | Name and define each metric explicitly |

## 20. Practice Exercises with Answers

### Exercise A — Identify the Right Mechanism

A dashboard hides all `Low`-severity findings while the scanner still runs those rules and retains them in the raw report.

**Question:** Which of the four mechanisms is this?

**Answer:** **Report filtering**. It is not disabling rules; findings still exist at the initial result layer as described.

### Exercise B — Disabling a Nullness Rule

~~~java
static int unsafeLength(String input) {
    return input.length();
}
~~~

The team disables `possible-null-dereference` and reports zero remaining warnings.

**Question:** Is the code safer?

**Answer:** No. If called with `null`, the method still throws `NullPointerException`. Disabling the rule only **removes a detection mechanism**. Inspect and fix the code/contract rather than equating a policy change with a bug fix.

### Exercise C — Excluding the Worker Module

CI scans `api` and `core`, excluding `worker` from targets. The worker reads queue messages and executes raw SQL.

**Question:** Can the whole application be declared injection-free?

**Answer:** No. The worker is out of scope. Verify the queue → worker → repository path, add the module to an appropriate scan or document the job's limits; if the risk is critical, verify via another scan job as well.

### Exercise D — Localized Suppression vs. Rule Disabling?

An NPE warning is proven an FP because the `null` path always returns before the dereference. The team wants to hide the warning only in that one method while checking everywhere else.

**Question:** Which mechanism should be chosen?

**Answer:** **Narrow suppression for the rule/location**, if supported by the tool, with evidence and review triggers; far better than disabling the whole nullness rule. Also check whether the model/rule can be improved to avoid suppression altogether.

### Exercise E — Non-Universal Annotations

A developer adds:

~~~java
@SuppressWarnings("some-security-rule")
static void run() {
    // ...
}
~~~

**Question:** Is the scanner's security rule guaranteed to be ignored?

**Answer:** No. `@SuppressWarnings` only applies to categories/keys recognized by the compiler or specific tool. Check rule IDs, supported scopes, and scanner logs/output; annotations do not fix runtime behavior.

### Exercise F — What Is a Baseline?

A repository has 300 old warnings in its baseline. A pull request introduces no new findings, and the dashboard shows `0 new issues`.

**Question:** Are the 300 old warnings gone?

**Answer:** No. We only know the PR introduced no new findings relative to the baseline rules. Check **total/raw/baseline** counts and individual issue statuses to know whether old bugs were fixed.

### Exercise G — Generated Mapper and Taint

Data path:

~~~text
HTTP input -> Controller -> GeneratedMapper -> Repository -> SQL sink
~~~

The team wants to skip style findings on `GeneratedMapper`.

**Question:** Must `GeneratedMapper` be excluded entirely from the analyzer?

**Answer:** No. If supported by the tool, exclude **style diagnostics** on generated code while preserving classes/summaries for data-flow tracking. Dropping source/bytecode altogether can lose real taint paths.

### Exercise H — Is Accepted Risk an FP?

A real resource leak is reproduced. The team agrees to defer the fix and suppress the warning for one release.

**Question:** Can the finding be marked false positive?

**Answer:** No. It is a **true positive with accepted/deferred risk**, requiring an owner, rationale, scope, and review date. Suppression does not change the fact that the bug still exists.

### Exercise I — Analyzing Finding Drops

Before the change, CI reported 80 visible findings; afterward only 10. No code commits fixed bugs, yet the profile disabled two rules and the dashboard added a severity filter.

**Question:** Can it be reported that "70 bugs were fixed"?

**Answer:** No. The drop may stem from **disabled rules and filtering**. Compare before/after configs, raw findings if available, and actual artifacts; only findings removed by actual bug fixes can be recorded as remediated.

### Exercise J — Overly Broad Suppression

A class-level suppression annotation was originally added to silence one FP. Months later, a new method introduces a bug under the same rule and goes unreported.

**Question:** Which mechanism caused the risk, and how should the policy change?

**Answer:** **Overly broad class-level suppression**. Narrow it to method/expression or exact rule-location, attach a review trigger on code edits, and test with positive controls to detect new bugs.

### Exercise K — Scan Success Yet Missing Artifacts

Pipeline reports `SUCCESS`, 0 warnings. The scanner failed to resolve a JAR containing implementations, and one module read 0 classes.

**Question:** Can we conclude there are no bugs?

**Answer:** No. Check **analysis completeness** separately, verify artifacts/source sets/classpath, and fix gate configuration. Having zero warnings when targets were unread or the call graph was incomplete **is not proof of safety**.

### Exercise L — Building a Decision Table

Four requests exist:

1. The naming convention rule should not apply to generated files.
2. A nullness FP has a proven path guard.
3. The dashboard should show only new PR findings.
4. A queue-listener module is unscanned and handles external input sources.

**Suggested answers:**

| Request | Better Direction |
| --- | --- |
| 1 | Adjust **style rule scope** or filter style reporting on generated files; keep data-flow context if needed |
| 2 | Fix the model or use **localized suppression** with evidence and review |
| 3 | **New-code report filter/baseline**, explicitly noting it is not a full safety claim |
| 4 | **Expand source/module targets**, fix classpath/models; never use suppression to hide missing coverage |

## 21. Policy and Exception Review Checklist

Before merging a change that reduces warnings, check:

1. **Which mechanism is it?** Disable rule, report filter, source exclusion, or suppression?
2. **Which exact rule IDs, paths, modules, source sets, and artifacts** changed?
3. **Is less code analyzed**, or are fewer findings displayed?
4. **Does it affect call graph, heap, or taint propagation** through excluded files/classes?
5. **Are any real findings masked**, and is there a valid risk decision?
6. **Is false-positive evidence sufficient**, or just a guess?
7. **Is the suppression as narrow as possible**, with owner and review trigger?
8. **Does the new report use the same commit, JDK, dependencies, and rule profile** for comparison?
9. **Are raw and visible findings separated** when supported by the engine?
10. **Is scanner success/completeness checked independently** of `0 warnings`?
11. **Do positive/negative controls confirm** the rule still catches real bugs outside suppressed regions?
12. **Is the decision traceable** via PR/issue with a scheduled re-evaluation point?

## 22. Key Takeaways

- **Disabling a rule** stops a type of check from running in the disabled scope. It changes **detection capability**, not Java bug behavior.
- **Report filtering** changes **which findings are displayed or counted in gates**, when implemented as post-processing. Findings may still remain in raw results.
- **Source exclusion** changes the **target code/artifact set**; depending on the tool, it can also sever CFG/call graph/data-flow paths, especially for generated code or libraries.
- **Localized suppression** is an exception for **one rule/finding in a specific scope**; granularity and application stage depend on the scanner. Method- or class-wide suppressions can hide future bugs.
- **Proven false positives, duplicates, and accepted risks are three distinct situations.** Never call a real bug an FP just because it was accepted or deferred.
- **Baselines, severity filters, new-code views, suppressions, and disabled rules** affect metrics differently. Fewer warnings **do not prove** fewer real bugs.
- Across **IDE, Maven/Gradle, and CI**, track simultaneously **enabled rules, analyzed modules/classes, scanner status, exceptions, raw/visible findings, and gates**.
- A good policy chooses the **smallest evidence-backed scope**, reviews according to risk, and re-checks when code or rules/models change. **0 visible warnings does not mean 0 bugs.**
