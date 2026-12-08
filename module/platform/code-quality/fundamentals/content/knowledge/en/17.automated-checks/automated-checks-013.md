# Verifying Fixes and Results After Ruleset Changes

In the `CODE_QUALITY_FUNDAMENTALS` module, we learn to evaluate the properties that make source code **reliable, understandable, and easy to change**. In the **Automated Checks** chapter, a "warnings cleared" result only has value when we know **what changed** and **what evidence proves the fix genuinely improved quality**.

Suppose a static analyzer flags a potential `NullPointerException`. A developer edits the code, reruns checks, and sees the warning disappear. That is an encouraging signal, yet questions remain: was business logic preserved? Did the warning vanish because the code handles it properly, because that line fell outside analysis scope, or because the rule was disabled? If the team also upgraded the analyzer or changed the ruleset at the same time, are before/after warning counts still directly comparable?

Conversely, tightening a rule to catch more bugs can jump dashboard alerts from 20 to 35 while **source code did not change at all**. That jump does not prove code got worse: it may simply mean detection expanded. Therefore, we must verify **two related yet independent axes of change**: fixes to code or workflows, and changes to **the checking ruleset**.

After this lesson, you will be able to:

- Distinguish check results, product behavior, and detection coverage.
- Establish a reproducible *baseline* before fixing code or changing rules.
- Verify whether a warning was genuinely resolved versus hidden, reclassified, or dropped from scope.
- Compare results when source code, configuration, tool versions, and CI paths change together.
- Verify fixes using regression tests, analyzer evidence, reviews, and appropriate integration tests.
- Design quality gates and change reports without mechanically chasing warning counts.

## 1. What makes a verification result trustworthy?

An **automated check result** is an observation produced by a check suite running against **one code revision**, with **one rule configuration**, **one environment**, and **one defined input set or analysis scope**.

We can model it simply as:

\[
R = Check(S, Q, T, E, P)
\]

Where:

- `S` (*source*) is the code revision and files analyzed.
- `Q` (*quality rules*) is the ruleset, severities, thresholds, waivers, and classification rules.
- `T` (*toolchain*) covers analyzer tools/versions, compilers, and required plugins.
- `E` (*environment*) is the JDK, OS, environment variables, dependencies, and execution conditions.
- `P` (*pipeline/scope*) is the command, branch, modules, test suite, exclusions, and quality gate applied.
- `R` is the outcome: warnings, pass/fail status, coverage reports, and diagnostic outputs.

This is a **reasoning model**, not an API or statistical formula of any specific tool. When multiple inputs shift at once, the delta between two results **cannot automatically be attributed to a code fix**.

### Three non-equivalent statements

| Statement | What is proven? | What remains unproven |
| --- | --- | --- |
| "Analyzer no longer reports warning A" | In this run, the tool emitted no finding A under current config | Behavior is right; rule stayed on; code stayed in scope |
| "Regression test for bug A passed" | Assertions passed under tested conditions | Bug is absent for all inputs or all environments |
| "Fix is verified" | Sufficient evidence meets defined acceptance criteria, covering behavior and check impact | Absolute zero remaining risk |

No single piece of evidence replaces the others. Warnings are not tests, tests are not complete specs, and green quality gates are not certificates that a system is guaranteed bug-free.

## 2. Code fixes and ruleset changes are two distinct axes

To attribute changes accurately, separate `S` (source) and `Q` (ruleset) when comparing:

| Source code | Ruleset | Question you can answer |
| --- | --- | --- |
| Unchanged | Unchanged | Is the baseline reproducible? Do environment or data cause variance? |
| **Changed** | Unchanged | How did the code fix change findings, tests, or behavior? |
| Unchanged | **Changed** | What did the new rules detect, drop, or reclassify on the same code? |
| **Changed** | **Changed** | Final results shifted, yet extra experiments are needed to isolate each axis's impact |

When both code and ruleset change in one PR, a persuasive comparison runs **both rulesets on the same code** or **before/after code under the same ruleset**. Where feasible, fill a four-cell matrix:

| | Old ruleset `Q0` | New ruleset `Q1` |
| --- | --- | --- |
| Old code `S0` | `R00`: baseline | `R01`: ruleset impact on old code |
| New code `S1` | `R10`: fix impact under old ruleset | `R11`: proposed release result |

From this matrix you can analyze:

- `R10` vs. `R00`: effect of the code fix **holding old rules fixed**.
- `R01` vs. `R00`: effect of changing rules **holding old code fixed**.
- `R11` vs. `R10`: effect of new rules **on new code**.
- `R11` vs. `R00`: combined shift; **does not** isolate cause by itself.

In practice, not every pipeline can run all four combinations easily. When a cell is missing, state the limitation explicitly. For example, a new rule supporting new Java syntax may not run reliably on an older analyzer; keep other variables as fixed as possible rather than claiming full attribution.

### Why "fewer warnings" is not automatically better

Suppose an analyzer reported 80 findings before an update and 50 afterward. Possible explanations include:

- 30 bugs were genuinely fixed.
- A batch of warnings changed severity and dropped below dashboard filters.
- A key directory was added to exclusions.
- Old rules were dropped, renamed, or deprecated.
- Analysis timed out halfway yet the pipeline collected a partial report.
- Filters switched to showing only *new code* instead of the whole codebase.

Therefore, inspect **active rules, file scope, execution completion, and specific findings**, never raw totals alone.

## 3. Establish a baseline before changing anything

A baseline is a **reproducible comparison point**, not merely a screenshot of yesterday's dashboard. Record at minimum:

1. **Code identity:** commit hash, branch, modules, and file scope.
2. **Toolchain:** analyzer, versions, plugins, Java runtime, and key dependencies.
3. **Ruleset:** config files, version IDs or checksums, rule IDs, severities, parameters, suppressions.
4. **Invocation:** build/test/analyze tasks, flags, relevant environment variables, timestamp.
5. **Structured results:** completion/pass/fail status, finding counts by rule/severity, finding IDs, analyzed files, skipped items.
6. **Test evidence:** related regression tests, executed test counts, skipped counts, failure logs, coverage if collected.

Illustrative baseline record:

```yaml
sourceRevision: a1b2c3d
module: checkout
analysis:
  engine: example-analyzer
  version: "4.2"
  rulesetRevision: quality-rules-v3
  includedPaths:
    - src/main/java
  excludedPaths:
    - generated-sources
  completed: true
tests:
  executed: 182
  failed: 0
  skipped: 2
findings:
  total: 14
  byRule:
    NULL_DEREFERENCE: 2
    COMPLEX_METHOD: 7
    UNUSED_CODE: 5
```

This is **hypothetical data** illustrating methodology, not a config or standard report schema of any specific tool. With real tools, export supported formats and keep secrets or sensitive fields out of public artifacts.

### Questions to answer before reading numbers

- Did the analyzer run **successfully and completely**, or did a step skip or error out?
- Does the file scope still cover the modified code?
- Were any rules toggled, re-rated in severity, or switched between warn and build-fail?
- Are results from the **same branch and scope** (full codebase vs. new code only)?
- Which tests **actually ran**, which were skipped/disabled, and did any fail in setup?
- Are runs using equivalent toolchains and versions?

Without answers to these questions, "total warnings dropped 20%" may describe a UI filter change rather than a trustworthy fix.

## 4. Verifying a warning fix in Java

Suppose a customer notification helper looks up an email without checking the repository's return value.

### 4.1. Original code and failure mode

```java
interface CustomerRepository {
    Customer findById(String customerId); // May return null if not found
}

record Customer(String id, String email) {}

final class CustomerNotifier {
    private final CustomerRepository repository;

    CustomerNotifier(CustomerRepository repository) {
        this.repository = repository;
    }

    String recipient(String customerId) {
        Customer customer = repository.findById(customerId);
        return customer.email().trim(); // Can throw NullPointerException
    }
}
```

A static rule may warn of a **possible null dereference** at `customer.email()`. Before fixing, confirm the **repository contract**: does it return `null` when missing, or always return a valid object and throw when absent? Here the comment documents `null` is possible.

Business requirement: when a customer is not found, the method must throw an error **with clear domain semantics**, rather than an unexpected `NullPointerException`. Handling blank or invalid emails must be specified separately; this example isolates the missing-customer case.

### 4.2. Intentional fix

```java
import java.util.Objects;

final class CustomerNotifier {
    private final CustomerRepository repository;

    CustomerNotifier(CustomerRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    String recipient(String customerId) {
        Customer customer = repository.findById(customerId);
        if (customer == null) {
            throw new CustomerNotFoundException(customerId);
        }
        return customer.email().trim();
    }
}

final class CustomerNotFoundException extends RuntimeException {
    CustomerNotFoundException(String customerId) {
        super("Customer not found");
        // Do not blindly copy customerId into public messages or broad logs.
    }
}
```

At the API presentation edge, this exception can map to a stable business error code like `CUSTOMER_NOT_FOUND` per contract, without returning stack traces to users. If the app must also distinguish `null` or malformed emails, add corresponding logic and tests; fixing one dereference does not validate all related fields.

**A disappearing warning is insufficient to verify the fix.** You also need:

- Missing-customer behavior matching requirements.
- Existing-customer behavior preserved unintentionally unchanged.
- The analyzer still keeps null-dereference active and still scans this method.
- The fix did not swallow exceptions, drop cases, or silence the rule.

### 4.3. Two-branch regression tests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CustomerNotifierTest {
    @Test
    void returnsNormalizedEmailForExistingCustomer() {
        CustomerRepository repository =
                id -> new Customer(id, "  alice@example.test  ");
        CustomerNotifier notifier = new CustomerNotifier(repository);

        assertEquals(
                "alice@example.test",
                notifier.recipient("customer-1"));
    }

    @Test
    void failsExplicitlyWhenCustomerIsMissing() {
        CustomerRepository repository = id -> null;
        CustomerNotifier notifier = new CustomerNotifier(repository);

        assertThrows(
                CustomerNotFoundException.class,
                () -> notifier.recipient("missing"));
    }
}
```

These are **illustrative** JUnit 5 unit tests. In a real project, the repository interface may have multiple methods and need a real adapter or fake. These two cases verify behavior for two simulated inputs; they do not prove real DB states or email validity.

After running tests, verify the **list of actually executed tests** instead of reading only `BUILD SUCCESS`. If test tasks were skipped, suites did not run, or the analyzer lacked file permissions, verification conclusions must reflect those gaps.

## 5. When rulesets change, result meaning can change too

A "ruleset" is more than an on/off toggle list. All of these shape tool conclusions:

- **Rule ID and algorithm version:** the same ID in a newer analyzer may match different patterns.
- **Severity and category:** `ERROR`, `WARNING`, `INFO`, or security/maintainability tags per platform; relabeling changes dashboards without changing code.
- **Threshold parameters:** e.g., maximum cyclomatic complexity set to 10 versus 15.
- **Scope:** production sources, test sources, generated code, third-party paths, legacy versus new code.
- **Suppressions/waivers:** justified, time-bound, owned exceptions, both in-code annotations and config excludes.
- **Quality gate:** pipeline fail conditions, e.g., "zero new critical findings," differing from the full set of detected findings.
- **False-positive policy:** how FPs are confirmed, documented, and revisited on analyzer upgrades.

Suppose an analyzer flags high cyclomatic complexity at `V(G)>10`. The team raises the limit to `V(G)>15`; a method scoring 12 **no longer triggers an alert**, yet its control flow did not magically grow simpler. The delta reflects a **policy threshold edit**, not a code fix.

### 5.1. Classifying finding deltas by root cause

When comparing two reports, a vanished finding can fall into several categories:

| Change type | Example | Sound conclusion |
| --- | --- | --- |
| **Fixed by source** | Added `null` guard preserving contract | Fix evidence exists if tests and rules still apply |
| **No longer applicable** | Removed deprecated feature per requirement | Finding vanished because behavior scope was legitimately removed |
| **Rule disabled or threshold changed** | Raised complexity limit from 10 to 15 | Result shifted due to policy; does not prove code improved |
| **Severity/category changed** | Finding downgraded from warning to info | Dashboard count shifted while issue may persist |
| **File/path excluded** | Added `src/main/java` to excludes | Artificially clean report; main code is no longer checked |
| **Suppressed/accepted risk** | Added approved justified suppression | Risk accepted; **does not** mean bug was fixed |
| **Analyzer upgraded** | New version detects differently or alters fingerprints | Cross-check new algorithms/IDs before concluding |
| **Analysis incomplete** | Analyzer timed out and wrote partial output | Insufficient evidence; quality gates must not pass |

Conversely, **new** findings may stem from risky new code, newly enabled rules, patterns newly spotted by an upgraded engine, or scope expansion. Classify causes before demanding teams "fix all new errors."

### 5.2. Do not confuse finding counts with tracking the same issue

Reports may identify findings by rule, path, line, column, and tool-generated *fingerprints*. When refactoring shifts line numbers or renames files, an old finding can appear "resolved" while an almost identical "new" finding pops up.

When matching two reports:

1. Prefer **stable identifiers** or tool-native issue tracking when supported.
2. When IDs shift, match important cases manually via rule, code snippet/semantics, relative position, and commit diff.
3. Separate **matched**, **unmatched**, and **verified resolved**.
4. Never turn file renames, line shifts, or report format changes into claims of "hundreds of bugs fixed."

No finding-matching algorithm is infallible; for security or critical data comparisons, have someone familiar with the domain confirm.

### 5.3. Example changing rules on unchanged code

Given unchanged source code, before/after ruleset upgrade reports show (illustrative numbers):

| Metric | Old rules `Q0` | New rules `Q1` | Initial interpretation |
| --- | ---: | ---: | --- |
| Null-dereference | 3 | 3 | Count unchanged, yet still verify exact locations |
| Complexity | 12 | 5 | May reflect raised threshold or changed counting formula |
| Hardcoded secret | 0 | 4 | Likely due to newly enabled security rule |
| Total findings | 15 | 12 | Total dropped by 3, yet 4 new security warnings need triage |
| Analyzed files | 80 | 80 | File count looks unchanged; confirm exact file list |

Reporting only "dropped from 15 to 12" risks overlooking four new security alerts. A clearer report states: **"On identical code, Q1 cleared seven complexity findings and surfaced four hardcoded-secret findings; three null findings remain. Each security finding needs verification, alongside explaining the complexity threshold/counting change."**

## 6. Verifying that ruleset changes are intentional

Changing a ruleset is like changing code: it needs **intent, tests, review trails, and rollback paths**.

Checklist for a ruleset-change PR:

1. **State rationale:** reduce recurring FPs, boost security detection, support a newer Java version, or standardize modules?
2. **Show exact diff:** which rule IDs toggled, parameters, severities, suppressions, paths, thresholds, and tool versions changed.
3. **Predict impact:** which finding types will appear/disappear, and will different projects be affected differently?
4. **Compare on pinned code:** if practical, run `Q0` and `Q1` on the exact same commit and environment.
5. **Triage new findings:** real bugs, evidenced FPs, accepted behavior, or code needing refactoring?
6. **Verify coverage:** confirm main code was not accidentally excluded or analysis steps disabled.
7. **Evaluate quality gates:** are blocking criteria sensible, and is there a transition plan for legacy code?
8. **Record decision:** reviewer, rationale, open issues, deadlines, and post-rollout impact tracking.

### "Small" edits that can silently weaken controls

The config below is a **conceptual illustration**, not Checkstyle, SpotBugs, PMD, or SonarQube syntax:

```yaml
rulesetRevision: quality-rules-v4
rules:
  NULL_DEREFERENCE:
    enabled: true
    severity: error
  COMPLEX_METHOD:
    enabled: true
    severity: warning
    maxCyclomaticComplexity: 15
qualityGate:
  failOnNewErrors: true
scope:
  include:
    - src/main/java
  exclude:
    - generated-sources
```

If `maxCyclomaticComplexity` was previously 10, raising it to 15 requires review as a **policy decision**. Perhaps the team confirmed 10 created unhelpful noise in this domain; or perhaps someone just wanted a green pipeline. Alert metrics never substitute for design reasoning.

Changing `exclude` to `src/main/java` would let the quality gate pass by skipping nearly all production code. Good pipelines **verify scan scope** or alert when analyzed file counts drop suddenly, rather than merely checking "zero ERRORs."

### 6.1. Testing detection with positive and negative fixtures

When analyzer rules can be tested, maintain small fixtures with **expected findings** and **expected non-findings**:

- **Positive fixture:** code intentionally containing the flaw pattern the rule must catch.
- **Negative fixture:** similarly shaped valid code that must not trigger false alerts.
- **Boundary fixture:** cases right at and one step past thresholds, or new Java syntax supported by the analyzer.

For a "possible null dereference" rule, a positive fixture might be `Customer customer = repository.findById(id); customer.email();` when `null` is allowed. A negative fixture checks `customer == null` and handles it explicitly before calling `email()`. Analyzers vary in annotation recognition, CFG construction, and interprocedural depth; tailor fixtures to real tool capabilities.

A rule failing to flag its positive fixture after an upgrade is a signal to investigate: rule disabled, pattern out of scope, interpretation changed, or engine bug. Conversely, a negative fixture triggering alerts calls for FP analysis, not disabling the rule project-wide.

### 6.2. Suppressions are acceptance or deferral, not fixes

When a finding is an FP or legitimate exception, suppression can be reasonable. Each suppression should record:

- Rule ID and narrowest possible scope.
- Concrete technical/business rationale, linking to an issue or review decision where appropriate.
- Owner or review process.
- Re-verification trigger or date if risk context can shift.
- Verification that the suppression **does not** mask unrelated flaws of the same group.

Never scatter suppressions to bypass quality gates or avoid fixing real security defects. Even when a rule stops surfacing an accepted risk, quality reports must distinguish **resolved** from **accepted/suppressed**.

## 7. Quality gates: block real risks, not chase raw counts

A **quality gate** is a CI/CD condition deciding whether a change meets minimum controls. It can combine compilation, automated tests, style checks, bug patterns, security checks, dependency risk, new-code scope rules, and more.

An internal policy might require:

| Condition | Signal to check | What not to infer |
| --- | --- | --- |
| Build/compile succeeds | Code compiles on chosen toolchain | Business behavior is definitely right |
| Mandatory regression tests pass | Executed cases and assertions succeeded | Zero bugs outside those cases |
| Zero new confirmed critical bugs | Findings in new code under active ruleset | Legacy code is automatically debt-free |
| Static analysis completed in right scope | Analyzer finished, files and rules match | Zero false negatives |
| No unjustified suppression growth | Exceptions reviewed and traceable | All root causes resolved |
| Related API/DB contracts tested | Specific integrations verified | All production environments match test |

**Fail closed or fail open when a check tool breaks?** That is a risk and operational decision:

- For mandatory controls, never mark a change passed simply because the analyzer crashed, timed out, or failed to load rules.
- If emergency override procedures exist during check-infra outages, require an approver, bounded scope/expiry, and compensating checks; never equate "tool unavailable" with "no findings."
- For non-blocking advisory checks, surface status as **inconclusive / no result**, rather than displaying a pass.

Quality gates work when they **protect real risks** understood by developers. High-FP thresholds train teams to ignore warnings; overly lax thresholds foster false safety. Tune gates from investigation outcomes, not desired pass percentages.

## 8. Pre- and post-change verification workflow

A workflow usable in code review or CI, scaled to risk:

**Step 1 — State the problem and success criteria.** What was the original alert, business impact, or risk? Which behavior should the fix alter? If changing rulesets, what detection gain or noise reduction is targeted?

**Step 2 — Lock baseline.** Record commit, file set, rules, tool version, config, executed test count, and relevant findings. Save comparable structured outputs, not just total-count screenshots.

**Step 3 — Isolate variables.** Specify whether the PR edits code, rules, toolchain, scan scope, or a mix. When mixed, use the Section 2 matrix to separate effects where feasible.

**Step 4 — Design verification.** Write or pick regression tests capturing the real flaw; keep control cases to catch over-corrections. For rule edits, test positive, negative, and representative findings.

**Step 5 — Apply fix or config update.** Keep diffs small and reviewable. If both code and rules must change, justify why and separate commits or measurement phases if possible.

**Step 6 — Rerun under matching conditions.** Confirm **every mandatory step actually ran and finished**: compile, unit tests, relevant integration tests, analyzer, quality gate, and report export. Note any differences if conditions could not stay identical.

**Step 7 — Reconcile each finding and test result.** Classify resolved, new, persistent, reclassified, suppressed, out-of-scope, or unmatched; verify old alerts were fixed rather than hidden.

**Step 8 — Review evidence and decide.** Never read pipeline colors alone. Reviewers verify intent, risks, business behavior, and remaining gaps.

**Step 9 — Keep post-merge traceability.** Retain ruleset versions and reports to investigate future alerts. For cross-repo or cross-team ruleset updates, monitor FP rates, triage times, and escaped defects, tuning with justification.

### Process diagram

```mermaid
flowchart TD
    A["Issue detected / rule edit proposed"] --> B["Confirm contract and baseline"]
    B --> C["Separate changes: code / ruleset / environment"]
    C --> D["Define tests and pass criteria"]
    D --> E["Edit code or config"]
    E --> F["Run tests + analyzer + quality gate"]
    F --> G{"Ran completely and comparable?"}
    G -->|No| H["Log blocker, restore check integrity"]
    H --> F
    G -->|Yes| I["Reconcile findings and behavior"]
    I --> J{"Meets criteria without losing scope?"}
    J -->|No| K["Investigate root cause, revise fix"]
    K --> E
    J -->|Yes| L["Review, archive evidence, monitor"]
```

The diagram stresses two independent gates: **checks ran properly** and **results met criteria**. A pipeline whose analyzer was skipped yet shows green is never evidence of meeting required controls.

## 9. Use result reports to explain change, not just count alerts

A post-change report should clarify:

| Data category | Questions to answer |
| --- | --- |
| Source scope | Which files/modules changed and which were actually analyzed? |
| Tool and ruleset | What changed in tool version, checksum/config, rule IDs/thresholds/severities? |
| Pipeline status | Did compile/tests/analyzer run completely, with any skips or downgraded failures? |
| Original issue | Does the original finding still appear on matching code and rule? |
| Behavioral evidence | Which regression case failed before and passed after; which control tests stayed green? |
| New findings | What did new rules catch; which are real bugs, FPs, or pending review? |
| Suppressions | How many exceptions added/removed and what rationale backs each? |
| Residual risks | Which integration tests did not run, which alerts remain untriaged, what env assumptions remain? |
| Decision | Who reviewed, approved or requested changes, and what post-merge follow-up applies? |

### Illustrative report for a fix alongside a ruleset upgrade

Suppose a team upgrades its ruleset from `v3` to `v4` while fixing the null dereference in `CustomerNotifier`. A clear summary report could read:

> **Scope:** checkout code from commit `C0` to `C1`; ruleset from `v3` to `v4`; verified identical toolchain and production source set.
>
> **Target issue:** on `C0/v3`, null-dereference flagged `CustomerNotifier.recipient` when customer is missing. On `C1/v3` and `C1/v4`, that finding cleared; rule remains active and method remains in scan scope.
>
> **Regression tests:** missing-customer case failed pre-fix with `NullPointerException`, passes post-fix with `CustomerNotFoundException`; valid-email customer case remains green.
>
> **Ruleset impact:** holding code fixed at `C1`, `v4` added two new resource-handling warnings. One is a confirmed defect queued for fix; the other is under review, not yet marked FP.
>
> **Limits:** real repository and HTTP API protocol not yet tested in integration environment; do not infer full service correctness from unit tests and analyzer alone.

This is a hypothetical example of reporting methodology, not a live repository run. The point is enabling readers to distinguish **fix effectiveness**, **ruleset impact**, and **verification gaps**.

### Do not treat alert-reduction percentage as the sole metric

If findings fall from 50 to 40 with truly unchanged tool and scope, you can state **reported findings fell by 10 (20%)**. Yet also compare type and severity:

- One new critical security alert can outweigh ten cleared style warnings.
- One new suppression removes a warning from reports without altering risk.
- Changing finding grouping/fingerprints alters total counts.
- When rulesets change, denominators and statistical meaning shift.

Instead, track **verified findings**, **density within clear scope**, **remediation lead time**, **FP rate**, and **escaped incidents** where reliable data exists. Never turn metrics into targets teams game by optimizing displayed numbers.

## 10. CI example: keeping mandatory checks enforced and statuses explicit

In a Java project, automation typically follows these stages:

```text
1. Check out exact commit
2. Provision pinned toolchain and dependencies
3. Compile and run relevant tests
4. Run analyzer with versioned ruleset
5. Export findings report, scope, and completion status
6. Compare target findings and apply quality gate
7. Attach artifacts/reports to PR for review
```

Steps must be configured so **failure of a mandatory step never turns into pass**. Depending on CI platform, inspect exit-code handling, conditional execution, caching, missing artifacts, and final status aggregation.

Hypothetical conceptual structure, not valid YAML for a specific CI tool:

```yaml
pipeline:
  revision: pinned-commit-revision
  toolchain:
    java: "21"
    analyzer: "pinned-version"
  steps:
    - name: compile
      required: true
    - name: unit-tests
      required: true
    - name: static-analysis
      required: true
      ruleset: quality-rules-v4
      assertScopeContains:
        - src/main/java
    - name: quality-gate
      required: true
  evidence:
    keep:
      - test-results
      - analysis-report
      - analyzed-file-list
      - ruleset-metadata
```

In real CI setups, translate these ideas into supported syntax, ensure steps emit real named artifacts, avoid undeclared variables, and protect secrets. This snippet illustrates **what evidence to retain**, not a copy-paste config.

### Statuses that must stay distinct

| Status | Meaning |
| --- | --- |
| `PASSED` | Step ran and satisfied conditions within defined scope |
| `FAILED` | Step ran and violated check criteria |
| `SKIPPED` | Step did not run due to configured conditions |
| `ERROR/BLOCKED` | Check could not complete due to toolchain, environment, or execution error |
| `INCONCLUSIVE` | Output produced yet insufficient to conclude, e.g., missing report sections |

Exact labels vary by platform, yet never conflate **did not run** with **ran cleanly**. If an analysis task fails contacting a license server or dependency repo, an empty report must never pass as "no issues found."

### Strategy when a new ruleset triggers many findings

When adopting a new rule in a legacy codebase, consider a transition plan:

1. Trial against baseline to measure impact and classify samples.
2. Fix critical or genuinely high-risk findings promptly regardless of age.
3. Where policy allows, manage legacy debt under a reviewed baseline and gate **new or modified code**.
4. Assign owners, priorities, and paydown schedules so baselines do not become permanent graveyards.
5. Periodically track FP rates and real bug catches, tuning rules with evidence.

"New code only" policies can preserve velocity during debt paydown, yet never justify leaving dangerous legacy flaws unaddressed indefinitely. Enforcement scope should reflect risk consequences.

## 11. Common mistakes when verifying post-change results

| Mistake | Why conclusions fail | Better practice |
| --- | --- | --- |
| Looking only at green PR badge | Hides skipped tasks or narrowed scan scope | Inspect logs, per-step statuses, test counts, analyzed files |
| Editing code and disabling rule in the same PR, claiming fixed | Conflates code and config impact | Run axis-separated comparisons and keep rule audit trails |
| Raising thresholds so warnings vanish | Changes detection policy without improving behavior | Justify thresholds and impact; edit code only for real benefit |
| Adding package-wide suppressions | Can mask unrelated future defects | Narrowest suppression with rationale and review schedule |
| Deleting assertions so tests pass | Drops protection for required behavior | Keep grounded assertions; verify spec if expectations changed |
| Analyzer fails yet emits empty report | Creates false pass and breaks before/after comparisons | Mark mandatory checks BLOCKED/INCONCLUSIVE on failure |
| Comparing warning counts across tool versions as equal | Detection logic and rule IDs may shift | Hold versions steady or document non-equivalence |
| Testing only the failing case, skipping controls | Fix may break valid paths | Regression-test both failure and happy paths |
| Tracking only line numbers in reports | Refactoring shifts lines and breaks tracking | Use fingerprints/semantics and review critical findings |
| Treating all new findings as code bugs | Newly enabled rules or expanded scope may be responsible | Classify root cause and risk before acting |
| Optimizing solely for gate pass rates | Encourages dropping hard checks or hiding risks | Track evidence quality, real findings, and real impact |

All of these share one flaw: **judging a single number or final status without checking what produced it**. Reliable verification traces the chain from change rationale to measurement, fix, outcome, and conclusion limits.

## 12. Practice exercises

### Exercise 1 — Separating the four code-and-rule combinations

Suppose code `S0` has three null warnings and five complexity warnings under ruleset `Q0`. Keeping code unchanged while upgrading to `Q1` uncovers two more null spots and drops three complexity warnings due to a higher threshold. Fixing code to `S1` under `Q0` resolves two of the three original null spots.

Build a four-cell table for `S0/Q0`, `S0/Q1`, `S1/Q0`, `S1/Q1`. Fill only cells backed by given data—do not guess missing cells. State what additional run is required to determine `S1/Q1`.

### Exercise 2 — Warnings vanished without a real fix

A PR adds a class-wide suppression annotation and raises complexity limit from 10 to 20. Before the PR there were four findings; afterward there are zero. Write a technical assessment avoiding equating "no longer displayed" with "code improved," and list evidence required before approving the PR.

### Exercise 3 — From null warning to regression suite

Based on `CustomerNotifier`, write test cases for an existing customer, a missing customer, and an invalid email per a contract you propose. Distinguish bugs an analyzer can warn about from business bugs needing tests. Confirm null rules stay enabled post-fix.

### Exercise 4 — Analyzer changes algorithm

On the exact same commit, a newer analyzer reports more findings than the older version even though the rule config file did not change. List variables to check: rule implementations, plugins, scope, supported annotations, fingerprints, analyzed file types, and completion status. Write an appropriate conclusion before blaming source code.

### Exercise 5 — Quality gate green because checks skipped

A pipeline reports `BUILD SUCCESSFUL`; inspecting logs reveals both test and static analysis tasks were skipped due to conditional rules. State the accurate status for each evidence type and propose how mandatory quality gates should avoid passing in that scenario.

### Exercise 6 — Upgrading security ruleset

After enabling a hardcoded-secret rule, the tool flags one real key, two dummy strings in unit tests, and one pattern match in documentation. Propose verification, triage priority, access restrictions on findings, and justified suppressions where apt. Explain why the rule should not be turned off entirely due to false positives.

### Exercise 7 — Evidence-backed change report

Draft a report for a PR fixing code and changing rulesets following Section 9's template. At minimum include before/after commits, before/after rules, analysis scope, test status, resolved findings, new findings, suppressions, remaining risks, and review decision. Readers must be able to see **why** results changed.

### Exercise 8 — Evaluating a "new code only" policy

A repository holds hundreds of legacy warnings, and the team wants a gate blocking only critical warnings in new code. Propose entry criteria for this transition policy, how to manage legacy debt, risk classes that cannot be deferred, and review milestones later on.

### Exercise 9 — Positive and negative rule fixtures

Design two small Java snippets for a potential-`null` access rule and two snippets for a complexity threshold: one right at the threshold, one just above it. State expected findings under the tested analyzer's counting rules; if the tool disagrees, what data must you gather to separate a rule bug from misreading its convention?

**Self-assessment criteria:** ability to isolate variables, create reproducible baselines, triage findings by evidence, write proper regression tests, verify analyzer scope, explain quality gates, and state unverified gaps. Answers saying only "warnings dropped" or "CI is green" are insufficient.

## Key takeaways

**Verifying fixes** requires proving key behaviors hold or were corrected per contract, rather than watching warnings disappear. **Verifying after ruleset changes** requires preserving baselines and explaining shifts in rules, tool versions, scope, thresholds, severities, and suppressions. When both code and rulesets change together, isolate each axis's effect where practical. Combine regression tests, complete analyzer outputs, meaningful quality gates, and evidence reviews to draw calibrated conclusions. The goal is source code that is **reliable, understandable, and easy to change**, not dashboards with as few alerts as possible.
