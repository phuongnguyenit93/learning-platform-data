# Versioned Configuration Management and Policy Change Review

## Learning Objectives

After this lesson, you can:

- Distinguish **tool configuration**, **quality/security policy**, **baselines**, **suppressions**, and **risk acceptance exceptions**.
- Design **policy-as-code** in Git, versioning rulesets, profiles, analysis scopes, and quality gate criteria without confusing display changes with fixed code.
- Explain why Java scan outcomes depend on **commit, tool/engine, rule pack, JDK, bytecode, dependencies, entry points, source/sink models, and effective configuration**.
- Assess the impact of a policy change via **config diffs, before–after runs, classification of new/disappeared findings, and positive/negative control tests**.
- Design exception lifecycles with **narrow scope, rationale, owner, appropriate approval, expiration, and next review triggers**.
- Distinguish **proven false positives**, **tool limitations**, **accepted risks**, **compensating controls**, and **fixed findings**.
- Apply policies across IDE, build, and CI with traceability, preventing silent edits, and keeping secrets out of configs and logs.
- Build review checklists for critical rule changes, large baselines, bulk suppressions, and expiring exceptions.

This lesson belongs to the **Policies and Exceptions** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module introduces static analysis of Java source/bytecode using CFGs, data flow, abstract interpretation, and bug/security rules, while teaching how to read warnings, spot false positives, and integrate tools into IDE, build, and CI. **Policy** is the layer deciding **how** the organization acts on those analysis results, rather than replacing analyzer accuracy itself.

> **Core thesis:** "Zero warnings remaining on the dashboard" does not mean "zero bugs remaining." Warnings can vanish because **rules were disabled, scope narrowed, severities lowered, baselines/suppressions changed, dependencies shifted, or scanners failed to finish**. Every policy change therefore needs **versioning, diffs, impact evidence, and approvers**.

## 1. Five Concepts That Must Be Separated

| Concept | Question Answered | Example |
|---|---|---|
| **Analysis configuration** | What does the scanner analyze and with which models? | Enabled/disabled rules, classpath, modules, nullness defaults, call depth |
| **Policy** | Which results must be reviewed, fixed, or block release? | Reject new Critical findings in injection categories |
| **Quality gate** | What automated condition passes/fails a job? | Fail PR when unaccepted high-priority new findings exist |
| **Baseline/suppression** | Which findings are treated as known or hidden by convention? | List of findings predating gate enforcement |
| **Exception/waiver** | Who allows temporary non-compliance, why, and until when? | Verified finding accepted for one release with a remediation plan |

An easily confused example:

```text
Rule NULL_DEREFERENCE detects 12 findings.

Policy A:    Display all 12; block build if any new finding appears.
Policy B:    Display all 12; block only Critical level.
Baseline:    Mark 9 findings as "known."
Suppression: Hide 2 findings at specified sites.
Waiver:      Temporarily accept 1 finding with an owner.
```

**The number of potential issues in code does not change** when picking B over A, updating baselines, suppressing, or granting waivers. What changes are **reporting status and governance decisions**.

### Separating Detection from Decision

A general model:

\[
Findings = Analyze(P, M, Rules, Scope, Config)
\]

\[
Decision = Gate(Findings, Severity, Baseline, Suppressions, Exceptions, Policy).
\]

Here `P` is code/artifacts and `M` represents environment and dependency models. Both functions may live inside the same tool, yet architecturally **detection** should stay separate from **triage/gating**.

If the gate PASSes, we only know **the decision under configured policy** is PASS; it does not prove the program is bug-free.

## 2. Why Must Configuration Be Versioned?

Suppose Java source is unchanged:

```java
final class Greeting {
    static int length(String value) {
        return value.length();
    }
}
```

One scan reports `POSSIBLE_NULL_DEREFERENCE`. The next scan stops reporting it. Possible causes:

1. The rule was disabled.
2. The rule stayed on, yet default nullness switched from **UNKNOWN** to **NON_NULL**.
3. Classpath/method summaries or caller sets changed.
4. The module containing `Greeting` was excluded.
5. Baselines or suppressions hid the finding.
6. The engine was upgraded and changed its algorithm.
7. Analysis timed out or the job displayed only changed lines.

Without recording the **effective configuration of both runs**, you cannot tell whether a finding vanished because **code became safer** or because **policies/models differed**.

### Goals of Versioning

- **Traceability:** know who changed rules, when, and why.
- **Reproducibility:** reconstruct exact conditions of a shipped result.
- **Reviewability:** clearly see whether a change expands or shrinks detection.
- **Rollback:** restore a safe profile when a new config causes unexpected effects.
- **Access control:** prevent one person from disabling a rule and self-approving.
- **Measurement:** explain finding-count fluctuations across versions.

Git revisions are a strong anchor; for tools using **server-managed rule packs or profiles**, also store **snapshots/digests of the configuration actually applied**.

## 3. Policy-as-Code: Design Principles

**Policy-as-code** defines governance rules as machine-readable configuration that can be reviewed and checked automatically like source code changes.

Desirable properties:

- Stored under **version control** with change history and review workflows.
- Uses machine-readable structure, **schemas**, and validation constraints.
- Separates **analysis profiles** from **quality gates** and **exception registries**.
- Every exception has an owner and expiration; no "anonymous permanent exceptions."
- Contains no passwords, tokens, secret keys, or customer data.
- Includes tests catching disabled rules, overly broad include/exclude globs, or unreviewed baseline edits.
- Every scan records the **policy revision/digest**.

### Conceptual Configuration Example

```yaml
# Self-defined descriptive template; NOT a config file you can
# feed directly into any specific analyzer product.
schema_version: 1
policy_id: "java-static-analysis-main"
revision: "example-policy-revision-3"

analyzer:
  engine: "EXAMPLE_ANALYZER"
  version: "EXAMPLE_PINNED_VERSION"
  profile_digest: "EXAMPLE_PROFILE_SHA256"

scope:
  include_modules: [":api", ":service", ":repository"]
  include_tests: false
  exclude_globs:
    - "**/generated/**"

rules:
  enabled:
    - "NULL_DEREFERENCE"
    - "RESOURCE_LEAK"
    - "SQL_TAINT_FLOW"
  disabled: []

gate:
  mode: "new-findings"
  block_rule_groups: ["security-critical", "correctness-high"]
  on_incomplete_analysis: "fail"

baseline:
  digest: "EXAMPLE_BASELINE_SHA256"

exceptions:
  source: "APPROVED_EXCEPTION_REGISTRY"
```

**Rule names, fields, and `EXAMPLE_*` values are purely illustrative.** Real configuration syntax depends on your scanner/build plugin. Never copy an example and assume a tool understands it.

### Avoid One Monolithic Config File

In large projects, you can separate:

| Component | Responsibility | Edit Authority |
|---|---|---|
| Rule profile | Select rules, analysis options, default severities | Code-quality/security governance team |
| Build/scan configuration | Source roots, classpath, JDK, time/memory budgets | Build/platform team with module owners |
| Gate policy | PR/release blocking criteria and incomplete handling | Release-quality decision makers |
| Baseline | Verified historical finding inventory | Reviewed with diff-checking tools |
| Exception registry | Waivers/accepted risks with owners, expiries | Authorized risk approvers |

Splitting structure aids reviewing each change type accurately; **it does not mean every system must have five separate files**.

## 4. Lock Down the "Effective" Configuration, Not Just Committed Files

A tool may draw configuration from multiple sources:

```text
             Policy in Git
                    |
       Project/profile defaults
                    |
       Module-specific overrides
                    |
       CLI flags / CI variables
                    |
          Server-side profile
                    |
                    v
        Effective scan configuration
```

Actual precedence **depends on each tool**. The diagram merely shows multiple layers can interact. Never assume "CLI always beats server" or "Git config always wins."

Example:

```text
Git policy:          SQL_TAINT_FLOW = enabled
CI command override: SQL_TAINT_FLOW = disabled
Run report:          0 SQL findings
```

If only the Git file is archived, reviewers may believe the rule ran. A trustworthy scan therefore logs:

1. **Selected policy revision**.
2. **Resolved configuration after all overrides** (with secrets redacted).
3. **Engine/rule/profile versions** actually loaded.
4. **Modules/files scanned** and skipped.
5. **Applied suppressions/baselines**.
6. **Scan status**: complete, incomplete, timed out, or failed.

### Dynamic Configurations

With UI-edited or server-managed rule profiles, a profile named `"default"` can change between scans. Record **revisions, snapshots, or content digests**. **A profile name is not proof of immutability.**

## 5. Policy Version and Tool Version Are Not Identical

There are at least four version axes:

\[
V=(V_{policy},V_{engine},V_{rules},V_{environment}).
\]

| Axis | What Can Change? |
|---|---|
| **Policy revision** | Build-blocking conditions, baselines, scope, or exceptions |
| **Analyzer engine** | Improvements to CFG, aliases, summaries, call graph, parser/bytecode |
| **Rule pack/models** | Added sources/sinks, updated library contracts, adjusted severities |
| **Environment** | JDK, dependencies, generated sources, runtime profiles, deployment config |

Upgrading `V_{engine}` can alter warning counts even when policy files stay identical. Updating `V_{policy}` can change the gate without altering detection.

### Semantic Versioning for Policies: Optional, Yet Must Be Documented

If an organization uses `major.minor.patch` numbering:

- **Major**: substantial compliance change, e.g., starting to block a security rule family.
- **Minor**: phased addition of rules with a transition window.
- **Patch**: metadata edits, descriptions, or narrow justified scope tweaks.

This is only an **optional internal convention**, not a universal standard for analyzer configs. **Commit SHA/digests** should still be used to pinpoint exact contents.

## 6. Which Changes Must Be Reviewed?

Not all policy changes carry the same risk.

| Change | Typical Risk | Required Review Evidence |
|---|---|---|
| Enable new rule | Flood of warnings, potential FPs | Canary scan, TP/FP examples, remediation plan |
| Disable rule | FNs from lost detection | Rationale, impact assessment, proper approval |
| Lower severity | Findings may stop blocking builds | Real risk, before/after gate comparison |
| Change default nullness | FPs/FNs across many callers | Positive/negative fixtures per Java semantics |
| Add security source/sink | Changes many taint paths | Model accuracy, input data, dependencies |
| Drop a sanitizer model | Extra potentially spurious warnings | Matching JDBC/template/encoding examples |
| Edit include/exclude | Files or modules go unscanned | List of excluded files and sensitivity level |
| Bulk baseline increase | Real bugs marked "existing" | Finding-level diff, owners, burn-down plan |
| Add broad suppression | Hides future findings too | Smallest scope, evidenced rationale |
| Renew exception | Prolonged exposure to risk | Current evidence, owner, deadline, fresh approval |
| Switch full → incremental | Can miss affected callers | Cache/invalidation mechanics, full-scan cross-check |

A **"config-only" change can be as critical as editing security code** if it blinds the scanner to dangerous paths.

### Ask About the Direction of Bias

- Did the change **reduce warnings** by proving paths safer, or by scanning less?
- Did it **increase warnings** by catching more real bugs, or via a noisier model?
- Does performance gain trade away **completeness within the declared scope**?
- Is there monitoring for **regressions** after merge?

## 7. Java Example: Changing Nullness Policy Can Create False Negatives

Suppose a method has no annotations:

```java
final class NameFormatter {
    static int length(String name) {
        return name.length();
    }
}
```

If callers may pass null, `length(null)` throws `NullPointerException`. Without contracts, a checker may default to **UNKNOWN/MAYBE_NULL** and warn.

An administrator wanting fewer warnings sets an assumption:

```text
unannotated_parameters = NON_NULL
```

If the new rule treats every unannotated parameter as non-null **without contracts enforced across callers**, the warning can vanish while `length(null)` remains reachable. This is a **policy/model-induced false negative**.

**Not every checker shares the same settings or defaults.** `unannotated_parameters` is an **illustrative** option name, not a standard CLI flag.

### Regression Pair to Preserve

```java
final class NullnessPolicyFixtures {
    static int unsafe(String name) {
        return name.length(); // NPE if name == null.
    }

    static int safe(String name) {
        return name == null ? 0 : name.length();
    }
}
```

If the test harness defines `name` as **nullable**:

| Fixture | Expectation for Feasible-NPE Rule |
|---|---|
| `unsafe` | **Finding present** at dereference |
| `safe` | **No finding** for null dereference |

If after a policy edit both emit **zero warnings**, that cannot be called an improvement because the real bug case was dropped.

## 8. Security Rules: Changing Source/Sink Models Also Changes Analysis Policy

Consider:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class Repository {
    static void unsafeQuery(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql).close();
        }
    }

    static void safeQuery(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, rawId);
            statement.executeQuery().close();
        }
    }
}
```

Here `rawId` is assumed to come from **untrusted input**, a prerequisite for the taint rule. Querying via `PreparedStatement` with proper parameter binding separates **value** from **SQL syntax** at that placeholder. String concatenation embeds input into dynamic SQL.

Changing the rule profile to:

- drop `Statement.executeQuery` from the **sink** list can miss a dangerous flow;
- treat `String.strip()` as an **SQL sanitizer** can create FNs;
- flag every `PreparedStatement.setString` regardless of placeholders can create FPs;
- omit marking request parameters as **sources** can miss every path.

### Regressions After Rule Changes

Keep at least two fixtures:

```text
Repository.unsafeQuery -> expected PRESENT (SQL_TAINT_FLOW)
Repository.safeQuery   -> expected ABSENT  (SQL_TAINT_FLOW)
```

Ensure **the harness marks `rawId` as tainted**, or includes a real HTTP caller in the fixture. Otherwise absence may result from **an undeclared source** rather than rule accuracy.

**Note:** eliminating SQL injection does not prove an endpoint enforces proper data-access controls; authorization is a separate property.

## 9. Quality Gates: Differences Among Detection, Reporting, and Build Blocking

A policy may apply several steps:

```text
Analyze all eligible code
         |
         v
  Raw findings + scan status
         |
         v
  Baseline + suppression state
         |
         v
  Exceptions + severity policy
         |
         v
  Gate: PASS / FAIL / INCOMPLETE
```

**Never merge `INCOMPLETE` into `PASS`.** A scanner timeout, missing classpath, or skipped module provides zero evidence that the module has no warnings.

### Three Gate Models

| Gate | Advantage | Limitation |
|---|---|---|
| **Zero findings** | Strict and simple to define | Hard on legacy code; depends on rule quality |
| **Zero new findings** | Stops new debt without blocking all legacy code | Existing findings can linger; needs reliable baselines |
| **Risk-based gate** | Prioritizes by severity and impact | Requires transparent severity/exception governance |

An organization can combine them: forbid new severe findings, plan backlog burn-down, and require review for disputed FPs.

### Changing Severity Does Not Fix Bugs

If `SQL_TAINT_FLOW` drops from `HIGH` to `LOW` and the gate only blocks HIGH:

```text
Raw SQL finding remains.
Severity in policy changed.
Gate may flip FAIL -> PASS.
Java code and real risk did not change.
```

Thus severity changes must be reviewed as **governance decisions**, not technical fixes.

## 10. Baseline: Recording Known Debt, Not Erasing Debt

A **baseline** is the set of known findings used to separate old results from new findings. It may reference fingerprints, rule IDs, locations, or data from an approved scan.

Good characteristics:

- Records the **commit/artifact and profile** that produced the baseline.
- Lists actual findings or fingerprints, not just a total count.
- Assigns owners for critical issue categories.
- Tracks **additions, removals, and shifts** relative to the previous baseline.
- Baseline updates require **review**, never auto-updating after every failed CI run.

### Example of a Falsely "Cleaned" Baseline

```text
Before change:
  40 raw findings
  30 baselined findings
  10 new findings -> FAIL

After auto-accepting all into baseline:
  40 raw findings
  40 baselined findings
   0 new findings -> PASS
```

The code still has **40 findings**. Bumping the baseline did not fix the 10 new bugs. If CI exists to stop new bugs, auto-baselining everything **defeats the gate's purpose**.

### Fingerprints and Line Shifts

A finding's line number shifts when comments are added. Thus "line changed" should not always count as a new or vanished finding. When supported by the tool, use **rule ID + logical location + dataflow signature + fingerprint** and inspect ambiguous cases.

No fingerprint algorithm survives every refactor cleanly; review when findings mismatch.

## 11. Suppression Is a Scoped Technical Action

**Suppression** instructs a tool not to display or count specific findings under supported rules. Pseudo-annotation example:

```java
final class LegacyExample {
    @SuppressWarnings("EXAMPLE_RULE_ID")
    static void legacyOperation() {
        // Example method.
    }
}
```

**`EXAMPLE_RULE_ID` is an illustrative name.** Not every static analyzer honors `@SuppressWarnings` or identical IDs. Some use config files, custom comments, baselines, or triage UIs.

### Risk of Overbroad Suppression

```text
Do not:
  suppress all security findings across every file in a package
  over a single false positive in one expression.

Do:
  smallest scope supported by tool,
  exact rule,
  exact location,
  evidenced rationale,
  linked issue and review date.
```

Suppressing an entire package can hide a **real future finding**. Such a "green build fix" creates **operational false negatives**: the engine may detect internally while gates/reports drop it.

### Suppression ≠ False Positive Proof

A suppressed finding could be:

- A verified FP.
- A temporarily accepted real risk.
- An out-of-scope / non-applicable finding.
- A tool modeling limitation.
- Or an unsubstantiated suppression.

Thus reason codes must be specific; never use `"false positive"` as a catch-all for hiding warnings.

## 12. Exception Categories and Acceptance Rationales

A **policy exception** is not necessarily a false positive:

| Decision Type | Required Evidence | Meaning |
|---|---|---|
| **FALSE_POSITIVE_VERIFIED** | Proof the error path is infeasible under rule/scope | Warning does not reflect the defined violation |
| **NOT_APPLICABLE** | Rule or threat model does not apply to this component | Should not be labeled an exploitable bug |
| **ACCEPTED_RISK** | Violation/hazard remains; authorized party accepts it | Unfixed, has owner and expiration |
| **COMPENSATING_CONTROL** | Verified control reduces likelihood/impact | Control effectiveness must be monitored |
| **TOOL_LIMITATION** | Unmodeled case or unresolved FP | Track tool improvements and detection gaps |
| **FIXED** | Code/config fixed and re-verified | No remaining reason to keep a waiver |

**Accepted risk** means an authorized party decided to **temporarily carry** potential consequences. It does not make the bug "non-existent."

**Compensating controls** like firewalls, restricted DB privileges, or runtime validation reduce risk, yet do not erase unsafe source–sink paths in source code. State clearly which property is mitigated and operational evidence.

### Do Not Mark "FP" Merely Because It Wasn't Reproduced Yet

Race conditions or SQL taint paths can be hard to reproduce. Running a few tests without errors **does not prove a path infeasible**.

Use FP only with reliable arguments or data about **rules, Java semantics, inputs, call graphs, and environment**. Otherwise use **NEEDS_INVESTIGATION** or equivalent.

## 13. Minimum Exception Record: Scope, Owner, Expiry, Evidence

Example organization-defined YAML record:

```yaml
# ILLUSTRATIVE TEMPLATE, not a standard scanner format.
exception_id: "WAIVER-EXAMPLE-042"
policy_revision: "example-policy-revision-3"
rule_id: "RESOURCE_LEAK"
status: "APPROVED_TEMPORARY"
reason_code: "ACCEPTED_RISK"

scope:
  module: ":legacy-importer"
  symbol: "com.example.legacy.Importer.readOne"
  finding_fingerprint: "EXAMPLE_FINGERPRINT"
  affected_artifact: "EXAMPLE_ARTIFACT_ID"

risk:
  description: "Example legacy resource-handling path"
  impact: "Potential resource exhaustion"
  exposure: "INTERNAL_ONLY_EXAMPLE"
  compensating_control: "EXAMPLE_RESOURCE_LIMIT"

ownership:
  owner_team: "legacy-maintainers"
  reviewer_role: "security-approver"
  approval_reference: "EXAMPLE_APPROVAL_RECORD"

dates:
  approved_on: "2026-12-14"
  expires_on: "2027-01-31"
  next_review_on: "2027-01-15"

remediation:
  tracking_issue: "EXAMPLE-ISSUE-123"
  target_release: "EXAMPLE_RELEASE"
  verification_plan: "Regression test + full scan of module"
```

All `EXAMPLE_*` values are **hypothetical**, not representing any executed risk acceptance. Dates illustrate lifecycle structure, not universal organizational limits.

### Why Do Those Fields Matter?

| Field | What Can Go Wrong If Omitted? |
|---|---|
| `rule_id` and fingerprint | Waiver accidentally hides a different finding |
| Module/symbol/artifact | Exception spreads to new out-of-scope code |
| Reason code | Cannot tell FPs apart from real risks |
| Owner | Nobody accountable for fixing and revisiting |
| Approver | Unclear who held authority to accept risk |
| Expiration date | Exception lives forever unreviewed |
| Issue/verification plan | No remediation roadmap |
| Policy revision | Unknown which rule set governed approval |

**Never store secrets, tokens, customer data, or sensitive payloads** in public exception registries. Detailed evidence can reside in access-controlled systems referenced by ID.

## 14. Principles for Setting Exception Lifetimes and Renewals

An **indefinite** waiver easily becomes a way to bypass policy. Set **explicit expirations or mandatory review dates** aligned with risk level and internal standards.

Reference lifecycle:

```text
 Finding appears
         |
         v
 Verify rule + error path
         |
    +----+-------------------+
    |                        |
    v                        v
 Fix immediately     Propose exception
    |                        |
    v                   Assess risk
 Test + scan                 |
    |                   Approved properly?
    v                        |
  FIXED                  +---+----+
                         |        |
                        no       yes
                         |        |
                     REJECTED  ACTIVE
                                  |
                         reaches review/expiry
                                  |
                     +------------+-----------+
                     |            |           |
                   FIXED       RENEWED     EXPIRED
```

### What Must Happen Upon Expiration?

Per organizational policy, the system can:

- **Stop applying the waiver to the gate**, returning the finding to actionable status.
- **Block releases** for designated risk categories.
- **Escalate** to owner and reviewer.
- Require fresh approval if renewal is still needed.

Never auto-renew without **updated evidence on risk and deployment impact**.

**Note:** Not all systems enforce expiry out of the box. You may need a scheduled registry-check job or audit workflow; never claim a tool auto-expires waivers without verifying.

## 15. Reviewing Policy Changes Like Source Code Changes

A PR changing policy should answer at least:

1. **Motivation:** What real problem does this solve?
2. **Diff:** Which rules, severities, scope, baselines, models, or gates changed?
3. **Expected impact:** Where will findings increase or drop across modules?
4. **Evidence:** What did before–after runs on the same snapshot produce?
5. **Detection safety:** Do positive fixtures still warn? Do negative fixtures stay quiet?
6. **Cost:** Did scan duration, memory, or timeouts change?
7. **Ownership:** Who reviews and who has approval authority?
8. **Rollout:** Immediate enforcement, canary, or phased rollout?
9. **Rollback:** How to revert if unexpected effects occur?
10. **Post-rollout monitoring:** Which metrics or checks confirm the policy actually took effect?

### Sample PR Description

```text
Policy change: Enable SQL_TAINT_FLOW for :service and :repository
Reason: Previously unscanned JDBC data flows
Old profile digest: EXAMPLE_OLD_HASH
New profile digest: EXAMPLE_NEW_HASH
Source snapshot: EXAMPLE_COMMIT

Before scan:
  Raw rule findings: 0 (rule not active in scope)
  Skipped modules:   none

After scan:
  Raw rule findings: 7
  Confirmed findings: 2
  Needs investigation: 5
  Scan complete: yes

Regression controls:
  unsafe SQL fixture -> expected PRESENT
  parameterized SQL fixture -> expected ABSENT

Owner: EXAMPLE_TEAM
Review: security + maintainers
Rollout: advisory -> enforce
Rollback: restore previous policy revision
```

**These are illustrative hypothetical numbers**, not results from a real executed scan.

## 16. Impact Assessment: Compare Identical Inputs When Changing Policy

To isolate the difference caused by **policy**, keep other inputs fixed:

\[
\Delta_{policy} =
Report(P,T,R,C_{new},S) -
Report(P,T,R,C_{old},S),
\]

where `P` is the code/artifact snapshot, `T` is tool/engine, `R` is rule model when separable, and `S` is scope and environment. Minus here denotes **comparing finding/status sets**, not naive arithmetic subtraction.

### Before/After Matrix

| Case | Before | After | Interpretation |
|---|---|---|---|
| New finding appears | Absent | Present | Expanded rule/scope/model or over-reporting; triage |
| Finding disappears | Present | Absent | Narrowed rule/scope/model, suppression, or fixed FP; trace cause |
| Finding stays, severity changed | HIGH | LOW | Gate impact changed, not fixed code |
| Finding stays, baseline changed | New | Existing | Debt tracking changed, not behavior |
| Job completion flipped | COMPLETE | INCOMPLETE | Cannot compare coverage directly |
| Equal finding counts | 10 | 10 | **Does not prove** identical finding sets |

**Compare IDs/locations/flows**, not counts alone. Five TPs could vanish while five new FPs appear, leaving the total identical.

### Three Comparisons of Different Strength

- **Raw finding set:** what did the engine detect before filters?
- **Visible finding set:** what do users see after suppressions/baselines?
- **Gate decision:** how did organizational rules decide PASS/FAIL?

All three can shift independently; review reports should display them clearly.

## 17. Phased Policy Rollout

For a new rule producing many warnings, enabling a repo-wide blocking gate immediately can disrupt work and encourage mass suppression. A controlled path:

| Stage | Goal | Exit Criteria |
|---|---|---|
| **Exploration** | Full scan, measure volume, sample TP/FP ratio and cost | Precision/coverage evidence collected |
| **Advisory** | Display findings without blocking historical cases | Clear owners and remediation plan |
| **New-code gate** | Stop new issues, govern baseline | Reliable fingerprints, scope, and incomplete handling |
| **Broaden enforcement** | Burn down backlog and widen gates | Sufficient tooling, tests, and exception workflow |
| **Maintenance** | Monitor drift, expiring waivers, rule updates | KPIs and owned review cadence |

**Never turn advisory into a hidden default.** If nobody views findings, tracks metrics, or owns remediation, exploration generates no basis for improvement.

### When Is a Canary Scan Useful?

Major rule changes can be piloted on:

- a small yet diverse module;
- a representative project group;
- both source and bytecode if supported;
- fixtures containing known FPs/FNs;
- matching dependencies and JDKs.

Canary results catch FP spikes or timeouts before full rollout. Still, **canaries do not replace full scans**, and a small sample cannot prove coverage across every module.

## 18. Testing Policies Like Engineering Products

Policy test suites can be split into three layers:

| Test Layer | What to Assert | Example |
|---|---|---|
| **Schema/invariant test** | Valid config, accurate rule names, exceptions have expiry | Reject a waiver missing an owner |
| **Semantic fixture test** | Rule catches TPs and stays silent on TNs | Nullness guard vs. real null dereference |
| **End-to-end CI test** | Policy resolves and applies in scanner/gate | Enable rule → buggy fixture makes quality gate FAIL |

### Small Acceptance Matrix

```text
Fixture                      Raw finding      Gate
-------------------------------------------------
SafeNullGuard.java           ABSENT           PASS
UnsafeNullUse.java           PRESENT          FAIL
ParameterizedQuery.java      ABSENT           PASS
StringConcatenatedSql.java   PRESENT          FAIL
ExpiredWaiverCase.java       PRESENT          FAIL/ESCALATE
IncompleteScanCase.java      UNKNOWN          FAIL/INCOMPLETE
```

Gate expectations depend on the **illustrative suite's policy**. In production, severities, owners, or waivers may differ, yet tests must confirm the **exact specified decision**.

### Crucial Warning About Positive Controls

If tests cover only safe fixtures, a config edit **disabling the entire scanner** lets every test PASS. You must include **positive controls** with real bugs proving the engine still detects and the gate processes findings.

### Never Treat "0 Warnings" as Evidence When Scans Are Incomplete

Pipelines should **FAIL or mark INCOMPLETE** when:

- parser/build steps fail;
- classpaths or bytecode are missing;
- required files/modules are skipped;
- tools time out or run out of memory;
- rules are disabled outside allowed lists;
- reports are filtered before assertions.

The goal is preventing broken jobs from turning into **false PASSes**.

## 19. Illustrative CI Pipeline Structure

```text
          Pull request policy/code
                    |
                    v
         Validate policy schema
                    |
                    v
     Check owners / expiry / approvals
                    |
                    v
       Pin source + JDK + dependencies
                    |
                    v
         Build source and bytecode
                    |
                    v
          Resolve effective config
                    |
                    v
    Run analyzer on scoped/full targets
                    |
          +---------+----------+
          |                    |
      COMPLETE             INCOMPLETE
          |                    |
          v                    v
  Check fixture oracles    FAIL / ESCALATE
          |
          v
   Apply approved exceptions
          |
          v
      Evaluate quality gate
          |
          v
     Store report + provenance
```

For a Gradle project, an **illustrative** command sequence:

```bash
# Use the project's Gradle wrapper.
./gradlew --no-daemon clean classes

# The policyCheck/staticAnalysis task names below are examples
# CONFIGURED BY THE PROJECT ITSELF, not built-in Gradle tasks.
./gradlew --no-daemon policyCheck staticAnalysis
```

**Do not execute the commands in this lesson.** When applying in practice, substitute the actual tasks/CLI supported by your project and scanner.

### IDE and PR Differences Can Be Reasonable

IDEs may use fast checks and partial classpaths; CI may scan all modules post-build. Policy should:

- publish corresponding **coverage levels**;
- keep core rule versions aligned where feasible;
- avoid claiming IDE "proved safety" on code missing full dependencies;
- record profile versions when triaging discrepancies.

## 20. Versions, Provenance, and Reproducibility

To compare two scans reliably, save an **analysis manifest**:

```yaml
# Metadata TEMPLATE, not a real scan result.
analysis_run:
  id: "EXAMPLE_JOB_ID"
  completion: "COMPLETE"
  timestamp_utc: "2026-12-14T03:00:00Z"

source:
  commit: "EXAMPLE_FULL_GIT_SHA"
  working_tree_clean: true
  module_scope: [":api", ":service", ":repository"]

build:
  jdk: "EXAMPLE_JDK_VENDOR_VERSION"
  dependency_lock_digest: "EXAMPLE_LOCK_SHA256"
  bytecode_digest: "EXAMPLE_ARTIFACT_SHA256"

analysis:
  engine_version: "EXAMPLE_ENGINE_VERSION"
  rules_digest: "EXAMPLE_RULES_SHA256"
  effective_config_digest: "EXAMPLE_CONFIG_SHA256"
  baseline_digest: "EXAMPLE_BASELINE_SHA256"
  policy_revision: "EXAMPLE_POLICY_COMMIT"
  mode: "full"

results:
  raw_findings: 25
  suppressed_findings: 3
  approved_exceptions: 2
  new_blocking_findings: 1
  report_digest: "EXAMPLE_REPORT_SHA256"
```

**All numbers and `EXAMPLE_*` strings are completely hypothetical.** `raw_findings` must not be read as "25 real bugs"; it represents 25 raw findings in the example.

### Common Provenance Mistakes

| Missing Record | Consequence |
|---|---|
| Recording branch name only | Ref may now point to another commit |
| Recording Git SHA only | Working tree may be dirty, generated code differs |
| Recording analyzer CLI version only | Rule pack or server profile may differ |
| Recording config file only | CLI overrides may alter effective config |
| Recording finding count only | Cannot tell which findings appeared or vanished |
| Recording JAR hash only | Cannot rebuild JAR if artifact was deleted |
| Omitting incomplete status | Empty report may reflect scanner failure |

**Hashes prove integrity only against original artifacts.** Re-running requires access to the matching artifacts, configurations, and rule profiles.

## 21. Policy Change Permissions and Separation of Duties

Not every project needs a complex permission model, yet some changes carry enough risk to warrant **independent review**.

Example role split:

| Role | Responsibility |
|---|---|
| **Proposer** | Describes problem and authors policy change |
| **Rule owner / security reviewer** | Evaluates precision, detection, and source/sink model impact |
| **Build/platform owner** | Confirms scope, runtime, classpath, CI, and rollback |
| **Risk approver** | Permits exceptions within delegated authority |
| **Finding owner** | Fixes issue, verifies, and tracks deadlines |
| **Auditor/reviewer** | Audits decision history, evidence, and expired waivers |

### Separate Self-Proposal from Self-Approval of Risk

For sensitive edits like **disabling security rules**, **large baseline bumps**, or **waiving severe bugs**, require review by an independent authority if organizational policy permits.

No single list of job titles fits every company; map roles to **actual policies and authorities**. What matters is that every decision has an **accountable person and an audit trail**.

### Protecting the Policy Repository

- Use branch protection/reviews on sensitive configuration paths.
- Restrict direct edits to server profiles if they bypass Git review.
- When off-Git edits are unavoidable, require **sync-back or saved snapshots/tickets**.
- Verify integrity/digests when CI downloads policies.
- Never allow untrusted workflows to edit policy and self-approve.

## 22. Operational Metrics: Count What Matters

Instead of watching `findings_total` alone, track:

| Metric | Meaning | Limitation |
|---|---|---|
| **Raw findings by rule** | Signal volume from engine | Does not mean every finding is a bug |
| **New vs. existing** | New debt relative to baseline | Depends on fingerprints and baselines |
| **Confirmed FP rate on triaged sample** | Noise in reviewed sample | Sample may be biased |
| **Confirmed bug findings** | Warnings with real-bug evidence | Does not reveal missed FNs |
| **Active/expired waivers** | Risk-acceptance status | Count does not express severity |
| **Waiver age/renewals** | Lingering debt and exception reliance | Should be grouped by risk tier |
| **Scan coverage/completeness** | Were required modules, rules, bytecode scanned? | PASS gate does not ensure coverage |
| **Policy drift** | Differences between Git files and effective profiles | Requires capturing effective config |
| **Regression fixture health** | Rules still catch TPs and ignore FPs? | Proves only on included fixtures |

A dashboard showing fewer warnings may signal **improvement**, or **narrowed scope / disabled rules**. Always pair numbers with policy revisions and completion statuses.

### Precision, Recall, and Limits

Given ground truth on a labeled test set:

\[
Precision = \frac{TP}{TP+FP},
\qquad
Recall = \frac{TP}{TP+FN}.
\]

These ratios **apply only to the defined test cases and counting rules**. 100% recall on fixtures does not prove a tool catches every real-world Java bug. Likewise, zero FPs on a small sample does not prove a rule never over-reports.

## 23. Synthesis Scenario: Changing Policy on a Multi-Module Application

Suppose a Java application contains:

```text
:api         -> receives HTTP requests
:service     -> enforces contracts and authorization
:repository  -> executes JDBC queries
:legacy      -> older code not yet fully analyzed
```

Old policy scanned only `:api` and `:service`. The team wants to enable `SQL_TAINT_FLOW` and expand to `:repository`, while giving legacy code time to remediate.

### Step 1 — Identify the Real Change

```text
Old:
  modules = [:api, :service]
  SQL_TAINT_FLOW = disabled
  gate = zero new HIGH findings

New:
  modules = [:api, :service, :repository]
  SQL_TAINT_FLOW = enabled
  gate = zero new HIGH findings
```

This **expands detection scope** and **adds a rule**, rather than changing module behavior.

### Step 2 — Pilot on the Same Snapshot

Hold constant:

- commits/sources/bytecode of modules;
- JDK and dependencies;
- analyzer/engine;
- time and environment budgets;
- changing only the target policy.

Compare **raw findings, source–sink paths, completion statuses, and runtime**. Do not compare only post-gate displayed counts.

### Step 3 — Classify Results

Suppose the pilot reveals:

| Finding | Cause | Recommendation |
|---|---|---|
| F1: request ID concatenated into SQL | Real dangerous path | Fix with bind parameters, regression tests |
| F2: valid `PreparedStatement` flagged | Possible JDBC model FP | Verify and record fixture to fix model |
| F3: legacy code lacking immediate fix owner | Real hazard needing assessment | Temporary waiver if approved, clear expiry |
| F4: finding on skipped module | Insufficient data | INCOMPLETE; never mark safe |

### Step 4 — Approved Change

The PR includes:

1. Config/rule diff.
2. Before/after report.
3. Expectations for `unsafeQuery` and `safeQuery` fixtures.
4. Finding list with owners.
5. Specific waiver for F3, without suppressing all of `:legacy`.
6. Rollback plan if the scanner blows its budget or produces excessive FPs.

### Step 5 — Post-Merge

CI confirms the effective profile matches the revision and the scan completes. If F1 stays unfixed, the gate enforces per policy. F3 is exempted from the gate **only within approved scope and timeframe**. Upon waiver expiry, F3 must be re-evaluated or return to actionable status.

**Lesson:** Policy governance is not merely flipping `enabled=true`; it governs **observability scope, finding quality, and risk acceptance decisions**.

## 24. Common Mistakes

| Mistake | Why It Is Wrong | Prevention |
|---|---|---|
| "Disable rule because it's noisy" | Can mask real bugs | Investigate FPs, add fixtures, refine scope/summaries |
| "Severity LOW means zero risk" | Severity is a prioritization policy | Separate raw findings from gates |
| "Baselining all old bugs removes debt" | Changes only new/existing status | Review baselines and maintain fix plans |
| "Expired waivers auto-remove by tool" | Not all products support this | Run expiry-check jobs and escalations |
| "Suppression annotation means false positive" | Suppression does not prove safety | Record reason codes and evidence |
| "Same Git commit means identical scan" | Tools, configs, JDK, dependencies vary | Save manifests/effective configs |
| "0 findings means SAFE" | Could be skips, timeouts, or narrow scope | Check completion, coverage, positive controls |
| "Review only warning count delta" | Equal totals can hold totally different sets | Compare rules, locations, dataflows, gates |
| "Enable security rule and block everything day one" | Encourages mass suppression | Canary/advisory then controlled rollout |
| "Exceptions only need a chat promise" | Untraceable authority and deadlines | Registry with owner, approval, expiry |
| "Server profile is default so always identical" | Server profiles can change | Snapshot or digest applied configs |
| "Approved waiver means code is fixed" | Risk may still exist | Separate `ACCEPTED_RISK` from `FIXED` |

## 25. Self-Check Exercises

For each item, identify the **impact on detection, reporting, or gate**, and what evidence to record. When multiple valid options exist, pick the one fitting the risk-review model described.

### Exercise A — Disappearing Rule

A PR changes `SQL_TAINT_FLOW: enabled` to `disabled`, and CI security findings drop to 0. Can we conclude the code became safer?

### Exercise B — Same Rule, Different Nullness Default

Previously the checker treated unannotated Java parameters as UNKNOWN; after editing, it treats them as NON_NULL. `NameFormatter.length(null)` still throws NPE. If warnings vanish, what hazard emerges?

### Exercise C — Automatic Baseline

CI finds 8 new findings, and the next job auto-writes those 8 into the baseline before evaluating the gate. Why is this weak governance?

### Exercise D — Evidenced FP

An NPE warning in a guarded branch is proven infeasible. Which reason code applies? Should the entire package containing the method be suppressed?

### Exercise E — Accepted Real Risk

A potential resource leak is temporarily accepted by an authorized party because it cannot be fixed in time. Should it be labeled `FALSE_POSITIVE`?

### Exercise F — Ownerless Waiver

An exception records only `rule_id` and `expires_on`, with no owner, finding fingerprint, or approval. What is missing for auditable governance?

### Exercise G — Expiry

A waiver expired, yet the current system still silently skips the finding. What process change is needed?

### Exercise H — Lowered Rule Severity

A rule moves from HIGH to LOW; the raw finding remains, yet the gate stops blocking. What changed? Is this a bug fix?

### Exercise I — Incomplete Tool Run

The analyzer times out, emits 0 findings, and a wrapper translates exit status to success. How should the quality gate handle this?

### Exercise J — Is "Config in Git" Enough?

Repo policy enables a rule, yet CI passes an override disabling it. Which metadata helps detect this discrepancy?

### Exercise K — Positive Control

A policy suite only tests the safe fixture `safe(String s)`; after an edit disables the whole scanner, every test PASSes. Which test type is missing?

### Exercise L — Source/Sink Configuration

Removing `Statement.executeQuery` from SQL sinks makes `Repository.unsafeQuery`'s finding vanish. What tests are needed before approving?

### Exercise M — Scope Change

Old policy scanned `:api` and `:service`; new policy scans only `:api`. Warnings drop sharply. Why can't that count measure code quality?

### Exercise N — Same Count

Both before and after a policy edit show 12 findings, yet 4 old findings vanished and 4 new ones appeared. Can the two results be declared equivalent?

### Exercise O — Dependency Audit

With identical commit and rule profile, JDBC library versions or method summaries differ. Must the result difference come from policy?

### Exercise P — Long-Term Risk Acceptance

A waiver was renewed multiple times with no real remediation plan left. Which facts must be reviewed before deciding next steps?

### Exercise Q — Classifying "Incomplete"

A module is skipped due to missing bytecode. The organization wants to count it as "zero findings." Why is that misleading?

### Exercise R — Source-to-Sink and Firewall

A SQL injection path remains in source, yet the DB account has restricted privileges. Can the finding become FIXED or FP solely because of low DB privileges?

### Explained Answers

| Exercise | Answer |
|---|---|
| **A** | **No.** Detection was disabled; bugs weren't fixed. Review impact, keep positive fixtures, and require approval evidence. |
| **B** | **False negatives** can arise if NON_NULL violates actual callers; verify contracts/entrypoints and two-way regressions. |
| **C** | Auto-baselining turns new findings into "existing," neutralizing gates against new debt. Review each finding or enforce explicit handling. |
| **D** | `FALSE_POSITIVE_VERIFIED` when proven for exact rule/scope. Suppress only the needed scope; never suppress the whole package. |
| **E** | **No.** Use `ACCEPTED_RISK`, with owner, approver, expiration, controls, and remediation plan. |
| **F** | Missing narrow finding/location ID, owner, reason, risk evidence, and approval record. |
| **G** | Add automated expiry checks or review workflows, invalidate waivers per policy, escalate, and demand fresh approval for renewals. |
| **H** | Changed **policy/gate priority**, not code. Raw findings still need tracking; review the reason for lowering severity. |
| **I** | Status must be **INCOMPLETE/FAIL/ESCALATE** per policy; never interpret an empty report as SAFE. |
| **J** | Store effective config, normalized CLI args, server profile revision, enabled rule list, logs, and policy digest. |
| **K** | **Positive control** with expected-present real bugs, plus checks for enabled rules and completed scans. |
| **L** | Keep `unsafeQuery` expected-present and `safeQuery` expected-absent under right source/sink models; review repo-wide impact. |
| **M** | Shrinking detection scope lowers warnings without improving code quality. Compare identical scope and completion status. |
| **N** | **No.** Compare rule sets, locations, flows, and filter states; equal counts can hide completely different root causes. |
| **O** | **No.** Dependencies and summaries are separate inputs; pin and record classpaths/artifacts, tool models, and builds. |
| **P** | Re-examine actual exposure, permissions, compensating controls, renewal history, owner, environment shifts, fix feasibility, and acceptance authority. |
| **Q** | Zero findings from **not analyzing** means missing data; never count as TN. Record skipped/incomplete and fix build/classpath. |
| **R** | **Not automatically.** Privileges may reduce impact yet do not remove dangerous SQL source–sink flows in code. Separate risk mitigation from fix/FP. |

## 26. Pre-Release Review Checklist for New Policies

A practical checklist:

1. **Clear goals:** Which safety property or code standard does each rule/gate serve?
2. **Reviewed diffs:** Are changes to enabled/disabled rules, scope, severities, baselines, and suppressions listed?
3. **Policy revision:** Are commits/digests pinned and file/schema/owners identified?
4. **Effective config:** Were actual CLI/server/project overrides inspected?
5. **Finding impact:** Were raw and visible findings compared by rule/location/flow on the same source snapshot?
6. **Positive/negative fixtures:** Do real-bug cases still warn and safe cases stay quiet?
7. **Detection scope:** Were any modules, classpaths, generated sources, or callers accidentally dropped?
8. **Completion:** Are timeouts, parser failures, missing bytecode, and skipped modules marked incomplete?
9. **Baseline:** Are new findings prevented from being marked existing without review?
10. **Suppressions:** Are they narrow by rule/finding, justified, and unable to hide future bugs?
11. **Waivers:** Do they have reason codes, owners, approvals, expiries, issues, and review conditions?
12. **Risk evaluation:** Are FPs distinguished from accepted risks and compensating controls?
13. **Approvals:** Do high-risk changes have authorized independent reviewers, avoiding self-approval?
14. **Reproducibility:** Are JDK, analyzer/rule versions, dependencies, source/bytecode, and policy digests recorded?
15. **Rollout:** Are canary/advisory stages, rollback plans, and monitoring metrics ready for high-impact edits?
16. **Secrets:** Are credentials and sensitive data kept out of widely shared configs and reports?
17. **Audit:** Can findings, policy edits, waivers, and gate decisions trace back to commits/jobs/approvals?
18. **Re-evaluation:** Is there a cadence checking expiring waivers, baseline aging, and profile drift?

**Key takeaway:** Managing static analysis policy means managing **what is observed, what counts as a violation, who may accept risk, and for how long**. Versioning configurations enables reproducibility; reviewing diffs explains why warnings appear or vanish; control tests and scope checks prevent **false PASSes**; and owned, evidenced, time-bound exceptions curb "hiding bugs to pass gates." A good policy does more than produce clean dashboards: it preserves **Java detection trustworthiness, decision traceability, and remediation accountability** across IDE, build, and CI.
