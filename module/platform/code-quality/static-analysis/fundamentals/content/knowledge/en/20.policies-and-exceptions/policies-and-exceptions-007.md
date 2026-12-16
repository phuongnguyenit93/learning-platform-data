# Distinguishing Suppression, Baseline, and Risk Acceptance

In the **Policies and Exceptions** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, every team using Java static analysis encounters an operational question: **when a tool reports an issue that cannot be fixed right away, should we suppress it, put it in a baseline, or accept the risk?**

These three mechanisms are not equivalent:

- **Suppression** affects **how a tool displays, ignores, or counts a warning** within a defined scope.
- **Baseline** is a **reference set of findings at a milestone** used to distinguish **existing findings** from **new findings**.
- **Risk acceptance** is an **authorized governance decision** permitting retention of a specific risk **under approved conditions and timeframe**.

A Java bug does not vanish by adding `@SuppressWarnings`, placing it in a baseline, or opening a "risk accepted" ticket. Conversely, a warning proven to be a *false positive* need not go through risk acceptance as though it were a real security flaw.

This lesson connects the topic to source/bytecode static analysis, CFG, data flow, abstract interpretation, nullness, taint, false positives/negatives, and integrating Java rules into IDE, build, and CI. The focus is separating **tool status**, **technical backlog**, and **decisions on real risks**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the distinct natures of **suppression, baseline, and risk acceptance**.
2. Identify when a finding is a real bug, false positive, or lacks sufficient evidence; never confuse "not reported" with "safe."
3. Choose narrow suppression scopes and recognize the risks of exempting entire classes, packages, or rules.
4. Understand baseline matching, fingerprints, and factors causing old findings to be misclassified as new or disappear.
5. Design a risk acceptance record with owner, approver, reason, scope, compensating controls, expiration, and reopen triggers.
6. Choose workflows for unfixed real bugs, false positives, existing findings, new findings, and scanner timeouts.
7. Read finding metrics accurately in CI quality gates and exception mechanisms across Java tools.
8. Write examples and exercises explaining why lowering warning counts does not automatically make a system safer.

## 2. Before Choosing an Exception: Classify the Finding

A **finding** is an engine output produced when a rule identifies a code pattern or potential violation. Depending on the checker, a finding may describe a definite bug, a potential hazard, or an unproven property.

| Outcome | What Can Be Asserted |
|---|---|
| **Confirmed issue** | Sufficient evidence that the property is violated |
| **Potential issue** | The model cannot rule out a violation |
| **False positive** | Evidence proves the finding does not reflect a real bug within the examined scope |
| **Needs investigation/UNKNOWN** | Insufficient facts to classify |
| **No warning** | No visible finding under the run's configuration/scope |
| **Proven safe for P** | Sound proof for property P under the model/assumptions |
| **Risk accepted** | Governance decision on a real risk, not an assessment of scanner accuracy |

Suppose the scanner warns of `NullPointerException` at `name.length()`. If a non-null guard protects every path to the call, the warning may be wrong due to lost CFG info. If an input genuinely carries `null` there, the bug is real. If a library returning `name` lacks a body or summary, the result may be **undetermined**.

### 2.1. Technical Analysis Differs from Business Decisions

A tool can detect `Statement.executeQuery(String)` receiving HTTP request data, or a resource leaking on an exceptional path. Yet whether **the system is temporarily allowed to operate with that risk** also depends on impact, environment, access controls, affected data, and organizational policy.

**A scanner is not a risk approver.** Tool-assigned severity is an input to evaluation, not a replacement for full risk assessment.

## 3. Comparing the Three Mechanisms

| Criterion | Suppression | Baseline | Risk Acceptance |
|---|---|---|---|
| Nature | Tool/report/gate mechanism | Result comparison anchor | Governance decision |
| Core question | "Should this finding be reported?" | "Is this finding new or old?" | "Is retaining this residual risk permitted?" |
| Unit | Rule, line, method, file, path, fingerprint | Finding identity and snapshot | Risk scenario, asset, scope |
| Effect | May hide from display or gate | May gate only new findings | Permits policy exception |
| Fixes code? | No | No | No |
| Proves safety? | No | No | No |
| Requires FP proof? | Depends on reason/policy | No | No; usually handles a real risk |
| Needs risk authority approval? | Depends on suppression kind | Not by default | Yes, per policy |
| Expiration | Per scope/review or tool | When comparing a new anchor; not auto-approval | Per approved timeframe/conditions |
| Primary risk | Masking new findings | Normalizing debt, bad matching | Expired exceptions, bypassed authority |

**One finding can simultaneously sit in the baseline, have a suppression, and carry a risk acceptance record.** Yet these are **three distinct states**—never collapse them into `CLOSED` and treat the bug as fixed.

## 4. Suppression: A Warning-Handling Directive, Not a Fix

**Suppression** tells a rule/finding mechanism that the tool **need not display, count, or block** within a specific scope. Enforcement differs across analyzers:

- In-source annotations or comments;
- Configuration files naming rules and paths;
- IDE inspection suppressions;
- "Ignore" or "dismiss" entries in a findings platform;
- Exceptions in CI quality gates.

Some tools skip creating findings inside suppressed regions; others still create findings and filter them from reports. **Never assume every tool supports the same annotations or suppression syntax.**

### 4.1. `@SuppressWarnings` in Java

Java provides the standard `java.lang.SuppressWarnings` annotation. Example:

~~~java
import java.util.List;

public final class LegacyAdapter {
    @SuppressWarnings("unchecked")
    static List<String> castLegacy(List<?> values) {
        for (Object value : values) {
            if (!(value instanceof String)) {
                throw new IllegalArgumentException(
                    "Only String values are allowed");
            }
        }
        return (List<String>) values;
    }
}
~~~

With `javac -Xlint:unchecked`, casting `List<?>` to `List<String>` can emit an unchecked warning when unsuppressed. `@SuppressWarnings("unchecked")` affects **matching compiler warnings**, without altering runtime casting rules.

It **is not automatically a universal mechanism** for rules in Checkstyle, PMD, SpotBugs, Error Prone, or security tools. Each tool has its own rule IDs, parsers, and suppression features; verify against the active configuration/version.

### 4.2. Broader Scope Means Greater Risk

| Scope | Advantage | Risk |
|---|---|---|
| Single finding/fingerprint | Very narrow | Fingerprint may change |
| Single expression or line | Tied close to cause | Refactoring may misalign comments |
| Single method | Less config overhead | Masks new findings added to the method |
| Single class/file | Easy for legacy code | Masks many new call sites |
| Single package/path | Convenient for generated/legacy code | Loses broad signal |
| Project-wide rule | Cuts noise very fast | Disables an entire hazard category |
| Single module | Fits phased rollout | Major blind spot if unreviewed |

For a single proven false positive, **suppress at the smallest scope** the tool supports and record **rule, evidence, reason, owner, and review triggers**.

### 4.3. Suppression Differs from Exclusion

- **Suppression:** how a finding or rule is handled changes; the code **may** still be inspected by the analyzer.
- **Exclusion:** code/files/modules may **not be scanned at all**.

Both can lower dashboard warning counts, yet exclusion can remove an entire region's behavior from checking scope. CI reports must state **excluded modules**, not only finding numbers.

## 5. Runnable Java Example: Suppression Does Not Prevent Exceptions

`SuppressionDemo.java` below uses JDK 11+ with no external libraries:

~~~java
import java.util.Arrays;
import java.util.List;

public final class SuppressionDemo {
    @SuppressWarnings("unchecked")
    static List<String> checkedLegacyList(List<?> raw) {
        for (Object item : raw) {
            if (!(item instanceof String)) {
                throw new IllegalArgumentException(
                    "All elements must be strings");
            }
        }
        return (List<String>) raw;
    }

    @SuppressWarnings("unchecked")
    static String unsafeLegacyRead() {
        List<?> raw = Arrays.asList(42);
        List<String> typed = (List<String>) raw;
        return typed.get(0);
    }

    public static void main(String[] args) {
        List<String> names =
            checkedLegacyList(Arrays.asList("An", "Binh"));
        System.out.println("First verified element: "
            + names.get(0));

        try {
            System.out.println(unsafeLegacyRead());
        } catch (ClassCastException ex) {
            System.out.println(
                "Suppression did not prevent ClassCastException");
        }
    }
}
~~~

Run:

~~~bash
javac -Xlint:unchecked SuppressionDemo.java
java SuppressionDemo
~~~

Expected output:

~~~text
First verified element: An
Suppression did not prevent ClassCastException
~~~

What to understand:

- `@SuppressWarnings("unchecked")` inserts no runtime type check and does not make casts right.
- `checkedLegacyList` checks **current elements** before casting; if the list can still be mutated via an uncontrolled alias, that check is not a permanent invariant.
- `unsafeLegacyRead` still throws `ClassCastException` because the actual element is `Integer`.
- Never substitute compiler or scanner silence for **evidence that code is genuinely safe**.

## 6. When Is Suppression Justified?

A fitting case is a **verified false positive**:

~~~java
static int lengthOrZero(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

For an **unreassigned local parameter** here, all paths reaching `text.length()` passed `text!=null`. If an analyzer still warns of nullness, it may be a false positive from incomplete CFG state refinement.

Workflow:

1. Exact rule and exact flagged expression?
2. Any path reaching the expression while bypassing the guard?
3. Was the variable modified, or do aliases/fields/concurrency alter the facts?
4. Do body/bytecode, JDK, and analyzer models match running code?
5. If false positive is proven, fix model/rule first; if unavailable, suppress narrowly with rationale.
6. Keep regression tests and re-review suppressions after code/tool updates.

**You cannot apply this reasoning to arbitrary field reads.** Example:

~~~java
class Holder {
    volatile String value;

    int length() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }
}
~~~

If another thread writes `value=null` between the two reads, the warning may be well-founded. A local snapshot ensures both operations use the **same reference**:

~~~java
int length() {
    String current = value;
    return current == null ? 0 : current.length();
}
~~~

A snapshot does not solve every synchronization problem, yet eliminates the ambiguity of reading a field twice in this simple check.

## 7. Baseline: Managing Known Findings vs. New Findings

A **baseline** is a reference result set from a chosen scan or milestone used for comparison in subsequent runs.

~~~text
Initial analysis:
    Baseline findings: 120

Later analysis:
    Matched to baseline: 117
    New findings: 3
    Baseline entries not matched: 3
~~~

These numbers illustrate the matching algorithm only. **Do not assume the three unmatched findings were fixed**: they could vanish from disabled rules, excluded files, partial scans, or changed fingerprints.

### 7.1. A Baseline Is Not Risk Approval

A baseline can contain real bugs, false positives, uninvestigated findings, and separately documented risks. **"This finding existed before"** does not prove that:

- It is harmless;
- Anyone approved keeping the risk;
- It is a false positive;
- It no longer needs fixing;
- It is safe in production.

### 7.2. Gate PASS with 0 New Findings

~~~text
Total current findings: 120
Baseline matched: 120
New findings: 0
CI quality gate: PASS
~~~

Here, **120 findings still exist**. Gate PASS may merely state **no new findings emerged under current policy and baseline matching**. That operational state differs from "zero bugs" or "proven safe."

## 8. Fingerprints and Traps When Comparing Against Baselines

A baseline must determine whether a finding today corresponds to one from the reference snapshot. Features involved in identification may include:

- Rule ID;
- File/path, method/class symbol;
- Code line or surrounding AST structure;
- Source-to-sink path;
- Bytecode/instruction metadata;
- An engine-generated fingerprint.

**Each tool uses its own algorithm.** Never assume fingerprints match across tools or stay invariant across versions.

For example, a warning on line 42 shifts to line 62 after adding comments. Line-number matching alone could misclassify it as new. Conversely, overly loose matching can **accidentally merge two distinct findings**.

### 8.1. Why a "Disappeared" Finding Is Not Necessarily Fixed

After configuration edits:

- Rule disabled;
- Module excluded;
- Different dependencies/JDK;
- Scanner timeout;
- System changed fingerprints;
- Source and bytecode fell out of sync;
- New suppression added;
- Code actually fixed.

Verify the true cause before recording a "fixed" count.

### 8.2. Baselines Manage Legacy Debt Without Legalizing New Debt

A sensible policy can:

1. Scan fully within a defined scope;
2. Triage critical findings;
3. Lock a baseline for backlog permitted under a burn-down plan;
4. Block **new** findings by severity;
5. Create backlog tickets/owners for old findings;
6. Periodically burn down and review the backlog.

**Do not update the baseline automatically just to turn CI green.** For critical security findings, policy may require fixing before release or permitting exceptions only via special authority.

## 9. Risk Acceptance: Decision by an Authorized Party

**Risk acceptance** is a decision that a **real or plausibly impactful** risk may be retained **within defined scope, conditions, and timeframe**. Authority and approval criteria depend on organizational rules and mandatory requirements.

Example: a legacy service depends on a library with a known vulnerability. The team cannot upgrade right away due to compatibility changes, yet the service runs only in a restricted-access environment. Temporary acceptance with compensating controls and a remediation plan may be **proposed**. However, **proposed does not mean approved**; some risk classes cannot be retained regardless of proposals.

### 9.1. What Must a Risk Record Answer?

| Content | Question |
|---|---|
| **Risk ID and finding links** | Which findings and versions does this risk cover? |
| **Scenario description** | What bad outcome can happen, and what triggers it? |
| **Asset and environment** | Which services, endpoints, data, networks, artifacts are affected? |
| **Technical evidence** | Which traces, APIs, sources/sinks, exceptions, summaries, or proofs apply? |
| **Impact and likelihood** | How is it rated under organizational criteria? |
| **Compensating controls** | Which active controls mitigate it, and who checks them? |
| **Residual risk** | After controls, what remains unaddressed? |
| **Remediation plan** | When will it be fixed, under which ticket, and by whom? |
| **Owner** | Who monitors and owns the risk? |
| **Approver** | Who holds authority to approve this risk level? |
| **Approval/expiry** | When was it approved, and when does it expire? |
| **Reopen triggers** | What conditions force early re-evaluation? |
| **Audit trail** | Who proposed/approved, linked docs, and edit history? |

A developer-added `// accepted risk` comment cannot replace a formal assessment, authorized approval, and expiration date.

### 9.2. Acceptance Differs from Remediation and Mitigation

- **Remediation/fix:** modifying code, dependencies, or architecture to eliminate the hazard.
- **Mitigation:** reducing likelihood or impact, e.g., network limits, monitoring, or input validation.
- **Risk acceptance:** agreeing to retain **residual risk** after evaluation under approved conditions.
- **Risk transfer/avoidance:** other risk-management strategies; not synonymous with acceptance.

A risk-accepted decision **does not turn a vulnerability into a false positive** and does not automatically create a scanner suppression.

## 10. Risk Acceptance Record Template

~~~yaml
risk_acceptance:
  id: "RISK-EXAMPLE-42"
  finding_ids:
    - "SCAN-EXAMPLE-17"
  asset: "legacy-admin-service"
  environment: "restricted-production"
  scenario: "Unpatched vulnerability in a deployed dependency"
  covered_artifact: "service-version-under-review"
  technical_evidence: "Link to reviewed scan trace and assessment"
  inherent_risk: "As assessed by authorized process"
  compensating_controls:
    - "Access restricted to approved administrative network"
    - "Monitoring and incident response ownership"
  residual_risk: "Documented in the risk assessment"
  owner: "named-responsible-team"
  approver: "authorized-risk-approver"
  approval_date: "YYYY-MM-DD"
  expiry_date: "YYYY-MM-DD"
  remediation_ticket: "WORK-EXAMPLE-9"
  reopen_if:
    - "The service becomes internet-accessible"
    - "The dependency or exposed operation changes"
    - "A compensating control stops working"
  status: "PROPOSED"
~~~

This is an **illustrative academic data structure**, not an official schema of any tool or proof an actual risk was approved. `PROPOSED` means **not yet approved**. In practice, fill verified facts, obtain proper approval, and preserve decision history.

### 10.1. Why Does Acceptance Need an Expiration Date?

Risk can shift if:

- An internal endpoint becomes internet-facing;
- Handled data becomes more sensitive;
- A dependency exposes a new attack surface;
- Exploit evidence or impact becomes more severe;
- Compensating controls are disabled or fail to operate effectively;
- Tools discover a previously unexamined source-to-sink path;
- Code, permissions, or deployment models change;
- New legal/regulatory requirements take effect.

Thus, approval needs **an expiration and re-evaluation conditions**; never grant indefinite approval by default.

## 11. Java Security Example: Three Choices That Do Not Fix SQL Injection

Suppose `name` comes from an untrusted HTTP request and reaches a repository:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

final class UnsafeRepository {
    void findByName(Connection db, String name)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement statement = db.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
~~~

A taint analyzer with source models, actual/formal flow, and sink models can warn that **data is concatenated directly into SQL syntax** at `Statement.executeQuery(String)`.

Three common bad responses:

1. **Suppress the SQL injection rule** so the report stops turning red;
2. **Add the new finding to the baseline** so it stops counting as new;
3. **Mark it false positive** because an exploit payload has not been tested yet.

None of the three **fixes SQL construction**. If the hazard is real, it remains regardless of what the dashboard displays.

### 11.1. Remediation at the SQL Value Position

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class SafeRepository {
    void findByName(Connection db, String name)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);
            ps.executeQuery();
        }
    }
}
~~~

`name` may still be untrusted in origin, yet it is **bound as data** rather than concatenated into SQL syntax. This is the right defense for query values. Placeholders normally do not replace **table/column names** directly, so dynamic SQL structure requires a separate allowlist design.

### 11.2. If Fixing Before Release Is Impossible

Check against project policy:

1. Can the risky feature be disabled or isolated temporarily?
2. Is the flaw in a mandatory pre-release blocker category?
3. Which compensating controls can reduce exposure?
4. Who holds authority to approve residual risk?
5. Does the record specify scope, owner, expiry, reopen triggers, and remediation ticket?
6. If policy allows, how does the quality gate reflect the exception **without hiding the finding**?

Never use standalone suppression to **bypass approval duties**. Risk acceptance never overrides mandatory organizational or legal requirements.

## 12. Case Study: False Positive vs. Risk Accepted

Consider:

~~~java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

In the Java CFG, the `text==null` branch ends at `return`. Reaching `text.length()`, local parameter `text` is unreassigned and non-null. If a checker warns `MAYBE_NULL` at the call, this may be a **false positive from lost branch-join precision**.

Reasonable handling:

- Verify control flow and reported location;
- Check the analyzer used matching source/bytecode, JDK, and ruleset;
- Improve path sensitivity/models if feasible;
- Suppress **that exact rule/location** with evidenced comments if the analyzer cannot be fixed yet;
- Add regression tests for tool upgrades.

Do not file a **real `NullPointerException` risk acceptance** when proof shows the error path is infeasible.

### 12.1. A Similar Example Where the Warning May Be Real

~~~java
final class SharedHolder {
    private volatile String value;

    int length() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }
}
~~~

Another thread can modify field `value` between the two reads. `volatile` does not merge two reads into one snapshot. Thus, borrowing the local-parameter argument to suppress this finding is unfounded.

A clean change enabling simple reasoning:

~~~java
int length() {
    String current = value;
    return current == null ? 0 : current.length();
}
~~~

This illustrates why suppression must rely on **true execution semantics**, not merely seeing an `if` statement.

## 13. Baseline During Static Analysis Adoption in Legacy Projects

Suppose Java rules are enabled on a repository for the first time:

~~~text
Nullness findings: 45
Resource findings: 18
Style findings: 117
Total findings: 180
~~~

A rollout policy might:

1. Prioritize verifying and fixing high-impact findings;
2. Create a baseline from the backlog approved for phased management;
3. Block **new findings** in PRs by rule/severity;
4. Assign owners and debt-reduction milestones for existing findings;
5. Review the baseline after tool upgrades and coverage changes;
6. Forbid folding new findings into the baseline just to pass CI.

After one sprint:

~~~text
Initial baseline: 180
Current matched-to-baseline: 160
New findings: 2
Current visible total: 162
CI gate: FAIL if new finding violates policy
~~~

**20 unmatched findings are not necessarily 20 fixed bugs.** Check code edits, scan scope, fingerprints, and tool config.

### 13.1. A Baselined Finding Still Needs an Owner

If it is an old nullness issue in a repository module, the baseline avoids blocking unrelated PRs. Still, the finding needs a ticket, priority, and plan. For security issues unacceptable under policy, being "old" does not grant permission to stay forever.

## 14. Decision Tree: Picking a Mechanism by Situation

~~~mermaid
flowchart TD
    A["Analyzer emits finding"] --> B{"Enough triage evidence?"}
    B -->|No| U["Needs investigation / UNKNOWN"]
    B -->|Yes| C{"False positive?"}
    C -->|Yes| D["Fix rule/model or narrow suppression with evidence"]
    C -->|No| E{"Fixable before release?"}
    E -->|Yes| F["Fix + tests + re-scan"]
    E -->|No| G{"Policy allows retaining risk?"}
    G -->|No| H["Block / escalate / remediate"]
    G -->|Yes| I["Risk assessment and authorized approval"]
    I --> J["Controls + owner + expiry + fix plan"]
    D --> K["Re-review when code/tool changes"]
    F --> K
    J --> K
~~~

**Baseline is a temporal classification axis**, not a substitute branch for triage. An **existing** finding can still be a real bug needing remediation or a false alarm needing removal.

### 14.1. Quick Decision Table

| Situation | Action |
|---|---|
| Real bug, fixable | Fix code, regression tests, and re-scan |
| Evidenced false positive | Fix model or narrow suppression, record reason |
| Existing findings in backlog | Baseline to control new findings, keep owners |
| Real bug not immediately fixable | Risk assessment, approval if policy allows, never fake FP |
| Scanner timeout or missing dependency | Record UNKNOWN/incomplete, fix analysis |
| New finding in PR | Triage and enforce quality gate; do not auto-baseline |
| Warning from unmodeled library | Add model/contract or investigate; do not rush suppression |
| Broadly noisy tool | Review rules/precision and benchmarks; avoid disabling detection wholesale |

## 15. Labels Easily Misinterpreted

A findings platform might display:

| Label | Must Verify |
|---|---|
| **False positive** | Evidence that the rule warned wrongly for the property/scenario |
| **Not applicable** | Rule does not apply to this code region/context |
| **Won't fix** | Decision not to fix; **not automatically a risk approval** |
| **Mitigated** | Controls reduce likelihood/impact, yet residual risk still needs evaluation |
| **Risk accepted** | Valid governance decision with scope and expiration |
| **Suppressed/ignored** | A tool/gate mechanism; does not prove the bug is absent |
| **Baselined/existing** | Finding existed at the reference snapshot; handling status undetermined |
| **Resolved/fixed** | Verify actual code fix rather than mere finding disappearance |

A finding might hold simultaneous statuses:

~~~text
Technical issue: OPEN
Baseline: EXISTING
Risk decision: ACCEPTED_UNTIL_EXPIRY
Remediation ticket: PLANNED
CI exception: SCOPE_LIMITED_AND_APPROVED
~~~

Do not collapse all of this into `RESOLVED` if code remains unfixed. Track **technical status** and **governance status** separately.

## 16. Suppression, Baseline, and Risk Approval Can Coexist

Example:

~~~text
Finding: SEC-EXAMPLE-9
Detected: verified security issue
Baseline: matched existing finding
Technical suppression: only for specified tool and file
Risk acceptance: approved under defined conditions
Expiry: finite review date
Remediation: scheduled and assigned
~~~

Accurate interpretation:

- **Baseline** says the finding appeared in the earlier snapshot.
- **Suppression** governs how a tool handles the finding.
- **Risk acceptance** grants permission to carry residual risk within an approved timeframe/scope.
- **Remediation** is the corrective work still pending.

When approval expires, the finding **may remain in the baseline** because the baseline is historical data; however, governance exemption **does not auto-renew**. CI and release processes must check whether the risk decision remains valid under policy.

Approval from a security owner also **does not auto-generate a scanner suppression**. If a technical policy exception is needed, configure it cleanly and link it to the risk record.

## 17. Exception Lifecycles Must Include Re-Evaluation

~~~mermaid
flowchart TD
    A["New finding"] --> B["Triage and verification"]
    B --> C{"Proven false positive?"}
    C -->|Yes| D["Fix model/rule or narrow suppress"]
    C -->|No| E{"Real bug and immediately fixable?"}
    E -->|Yes| F["Fix code + regression checks"]
    E -->|No| G["Risk assessment per policy"]
    G --> H{"Permitted and approved?"}
    H -->|No| I["Block / escalate / fix"]
    H -->|Yes| J["Bound scope, controls, owner, expiry"]
    J --> K["Monitor and review periodically"]
    K --> L{"Expired / context changed?"}
    L -->|Yes| M["Reassess, revoke, or remediate"]
    L -->|No| K
    D --> N["Review after code/tool changes"]
    F --> N
~~~

Every exception must be:

- **Traceable:** finding ID, rule, file, artifact, version;
- **Explainable:** why exempted or accepted;
- **Checkable:** guards, CFG, sources/sinks, paths, runtime evidence;
- **Bounded:** never bleeding into other rules, data, or endpoints;
- **Tracked:** owner, status, deadline, compensating controls;
- **Revocable:** when conditions cease holding;
- **Auditable:** who requested, who approved, who changed it, and why.

A suppression sitting in source for years with no known rationale is **operational debt**, not a permanently guaranteed stable decision.

### 17.1. Roles and Authorities

| Role | Responsibility |
|---|---|
| Developer/author | Gather traces, explain findings, propose fixes or suppression rationales |
| Code reviewer/tech lead | Verify technical evidence and exemption scope |
| Security/risk owner | Assess assets, impact, and residual risk |
| Authorized approver | Approve/reject risk within delegated authority |
| CI/platform owner | Configure gates, baseline controls, expiry checks, audit trails |
| Service owner | Operate compensating controls, track and remediate per plan |

This is an **illustrative accountability model**, not a fixed policy. Approval authorities must be defined by the organization.

## 18. Suppressions Must Bind to the Right Rule and Location

An **illustrative** technical exception record:

~~~yaml
technical_suppression:
  rule_id: "POSSIBLE_NULL_DEREFERENCE"
  file: "src/main/java/com/acme/LegacyAdapter.java"
  method: "safeLength"
  fingerprint: "<tool-generated-id>"
  reason: "False positive; null branch returns before dereference"
  supporting_evidence: "Link to CFG review and regression test"
  ticket: "QUALITY-EXAMPLE-42"
  owner: "java-platform-team"
  review_if:
    - "Method body changes"
    - "Analyzer version changes"
  status: "PROPOSED"
~~~

This **is not universal tool syntax**. In real products, suppression may use annotations, comments, dedicated configs, or policy records. Never assume `review_if` is automatically enforced by the scanner.

### 18.1. Assessing Breadth

When reviewing a suppression, ask:

1. Can we exempt just **one finding** instead of the entire method?
2. Should we exempt one **rule** or just one location?
3. Can the rationale be noted near code so future maintainers understand it?
4. If the method gains a new dangerous line, will its warning be hidden too?
5. Does the tool detect **unused suppressions** once the underlying issue is fixed?
6. After upgrading rule versions, does the old rationale still hold?
7. Does the suppression affect IDE and CI identically?

If a suppression is too broad, a new finding can vanish from reports unreviewed—a form of **lost bug-detection signal**, distinct from algorithmic false negatives.

## 19. Finding Sets in CI: Know the Processing Order

To illustrate reporting, let:

- `F` be the set of findings detected by the scanner before a given filtering step;
- `S` be the findings suppressed by that step;
- `B` be the findings matched to the baseline;
- `N` be new findings relative to the baseline.

In **one concrete reporting model**, you might compute:

\[
Visible = F\setminus S
\]

\[
New = Visible\setminus B
\]

Yet **this is not a mandatory formula for every tool**. One engine may skip suppressed rules upfront, generating no raw finding. Another platform keeps suppressed findings in a database, applies the baseline before suppression, or checks severity thresholds after every step.

### 19.1. Example Reading Counts

~~~text
Raw findings detected: 120
Suppressed findings: 5
Visible findings: 115
Baseline-matched visible findings: 110
New visible findings: 5
CI gate: FAIL (new high-severity finding exists)
~~~

In this hypothetical case:

- **120** findings were recorded prior to suppression;
- **5** findings were suppressed under technical policy;
- **115** findings remain visible;
- **110** findings belong to the baseline, still not guaranteed fixed or approved;
- **5** findings are new under matching;
- The gate FAILs due to policy on new severe findings.

Never infer that the **5 suppressed findings** are all false positives, or that all **110 baseline findings** are risk-accepted.

### 19.2. Raw Totals Are Not Always Measurable

If an engine skips suppressed regions **before creating findings**, reporting cannot accurately infer how many findings were skipped. State observation limits clearly rather than inventing `raw_total = visible + ignored` without data.

Likewise, if a module is excluded, do not call it "0 findings." It belongs to **unscanned scope**.

## 20. Quality Gates Must Separate Multiple Statuses

A pipeline may output:

~~~text
STATIC ANALYSIS: COMPLETED
SCANNED MODULES: web, service, persistence
EXCLUDED MODULES: none
NEW HIGH-SEVERITY FINDINGS: 0
BASELINED FINDINGS: 37
SUPPRESSED FINDINGS: 4
ACTIVE RISK ACCEPTANCES: 1
EXPIRED RISK ACCEPTANCES: 0
QUALITY GATE: PASS
~~~

How to read it:

- **Completed:** tool reported finishing the configured scope;
- **New high = 0:** no new findings meeting this threshold after matching/filtering;
- **Baselined = 37:** existing findings remain to track;
- **Suppressed = 4:** technical exceptions exist; understand why;
- **Active risk acceptance = 1:** assuming this comes from a trustworthy governance system, one risk decision needs tracking;
- **Gate PASS:** satisfies **release policy**, **does not prove all safety properties**.

A pipeline should distinguish at least:

| Status | Meaning |
|---|---|
| **Tool execution failed** | Scan failed to run properly; 0 findings cannot be used |
| **Partial/timeout/UNKNOWN** | Regions/paths were not sufficiently analyzed |
| **Policy PASS/FAIL** | Satisfies/violates defined release criteria |
| **No warnings** | No visible findings under current config |
| **Property SAFE** | Sound proof for a specific property under assumptions |
| **Approved exception** | Governance decision with scope and timeframe |

If a tool times out and the system treats "zero new findings generated" as PASS, that is a **gate design / result interpretation bug**, not evidence that source code is safe.

## 21. Changes That Require Re-Evaluating Exceptions

| Event | What to Review |
|---|---|
| Suppressed method edited | Do guards or invariants still hold? |
| Suppression moved from line to class | Does it mask new warnings? |
| Scanner/ruleset upgraded | Did rule semantics and baseline fingerprints change? |
| JDK or dependency upgraded | Are bytecode/library behaviors/contracts still valid? |
| New module excluded | How much did coverage drop? |
| Endpoint made public | Does exposure exceed old approval scope? |
| Compensating control disabled | Did residual risk increase? |
| Handled data became sensitive | Did security/legal impact change? |
| New exploit technique or trace found | Does old risk assessment still hold? |
| Risk acceptance expired | Should it block, be fixed, or get fresh approval? |
| Finding disappeared from report | Actually fixed or due to matching/scope shifts? |
| Refactor altered source/bytecode | Do fingerprints and suppression sites still bind properly? |

Never treat acceptance or suppression as a **permanent license** valid across all versions, environments, and assets.

## 22. Metrics to Track

| Metric | Governance Value | Interpretation Risk |
|---|---|---|
| **New findings** | Catches regressions vs. baseline | Matching/coverage may be flawed |
| **Existing findings** | Remaining debt | Not implicitly approved |
| **Suppression count** | Size of rule-exempted area | Tool may not count raw suppressed items |
| **High-severity open** | Priority issues | Scanner severity does not replace assessment |
| **Expired acceptances** | Exceptions needing immediate action | Must pull from approval system |
| **Time to triage** | Responsiveness | Fast does not mean accurate |
| **Time to fix** | Remediation capability | Must factor in finding type and scope |
| **Baseline debt trend** | Progress burning down backlog | Disappeared matches are not necessarily fixes |
| **Coverage/completeness** | Trustworthiness of numbers | Exclusions/timeouts skew conclusions |
| **Suppression review age** | Risk that old reasons grew stale | Needs review when code/tools change |

**Optimizing solely for zero warnings is the wrong goal.** A dashboard with few findings because little code was scanned or many findings were suppressed is less trustworthy than a system that discloses issues transparently and governs them well.

## 23. Implementing Across IDE, Build, and CI

### 23.1. IDE: Fast Feedback

IDE inspections may support local suppression, yet:

- Rule IDs/engines may differ from build analyzers;
- Uncompiled code, indexing, or classpaths may be incomplete;
- An IDE suppression may have zero effect on compiler or CI checks;
- A finding can be temporarily hidden while real risk persists.

Never treat "no warnings in IDE" as a system-wide result.

### 23.2. Build: Exact Source/Bytecode and Dependency Graph

In Java builds, ensure matching:

- JDK/source level;
- `.java` and `.class` artifacts;
- Dependencies/classpath/module path;
- Annotation processors, generated code;
- Library summaries and models;
- Rule configuration and suppression parsers.

For example, if an annotation has `SOURCE` retention only, a bytecode-only analyzer cannot see it. Config-file suppressions may need version control and consistent loading across local and CI environments.

### 23.3. CI: Combining Technical Signals and Governance

A clear quality gate should:

1. Fail or report explicitly when tools fail to run or complete per policy;
2. Compare current findings against a versioned baseline;
3. Evaluate new findings by severity/category;
4. Publish unfixed existing findings;
5. Publish suppressions, exclusions, and reasons;
6. Verify governance exceptions remain valid before waiving gates;
7. Record artifacts/tools/configs and audit trails;
8. Prevent PRs from auto-renewing risk acceptances or auto-baselining critical findings without review.

Some Java tools focus on AST/style; others read bytecode or perform taint analysis. **There is no universal standard** ensuring `@SuppressWarnings`, baseline formats, and approvals work identically across tools. Always verify against the exact product docs and version in use.

## 24. Step-by-Step Rollout Workflow for a Java Project

**Phase A — Preparation**

1. Choose tools/rulesets and list property types: nullness, bounds, resources, taint, style.
2. Inventory modules, dependencies, entry points, and excluded code.
3. Define authorities for developers, reviewers, security owners, and authorized approvers.
4. Specify risk classes that are **mandatory to fix** or non-waivable.

**Phase B — Initial Scan Triage**

5. Run the scanner and verify completion status;
6. Triage severe findings first;
7. Verify false positives using CFG/data flow and actual versions;
8. File tickets for real bugs, unverified findings, and backlog tracking.

**Phase C — Applying Mechanisms**

9. Fix code where fixable;
10. Apply narrow suppression for evidenced false positives when models cannot yet be fixed;
11. Establish a baseline to stop new debt;
12. For unfixed real risks, use risk acceptance only when permitted by policy with valid approval.

**Phase D — Regression Control**

13. On PRs, inspect new findings and all suppression/baseline changes;
14. Track approvals, expirations, controls, and review triggers;
15. After fixes, run unit/integration tests and rescan;
16. After tool/JDK upgrades, reconcile baseline matching and coverage;
17. Report new/existing/suppressed/accepted/expired/incomplete counts separately.

## 25. Practice Exercises

### Exercise 1 — Choosing the Right Three Mechanisms

A repository has 40 old findings, of which 5 are proven false positives and 3 are real security hazards that cannot be fixed right away.

**Question:** Which mechanism manages the backlog in CI, which suits the false alarms, and which must tie to a governance decision?

### Exercise 2 — Baseline and Quality Gate

~~~text
Total findings: 75
Matched to baseline: 75
New findings: 0
Gate: PASS
~~~

**Question:** Can we assert all 75 findings are risk-accepted or the app has no bugs?

### Exercise 3 — Overly Broad Suppression

A developer only needs to exempt one evidenced unchecked cast, yet places `@SuppressWarnings("unchecked")` on the entire class.

**Question:** If a new invalid cast appears in another method of that class, what can happen? What should be done?

### Exercise 4 — Nullness False Positive

~~~java
static int lengthSafely(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

A scanner still reports a null dereference at `value.length()`. **Question:** What must be proven before suppressing?

### Exercise 5 — Shared Field and Nullness

~~~java
volatile String text;

int getLength() {
    if (text != null) {
        return text.length();
    }
    return 0;
}
~~~

**Question:** Can the warning be called a false positive by default? Write a version using a local snapshot.

### Exercise 6 — New Finding Folded into Baseline

A PR introduces concatenating HTTP input into raw SQL. CI flags a new finding. The author regenerates the baseline including the finding so the gate PASSes.

**Question:** Is this appropriate? What steps are required?

### Exercise 7 — Time-Bound Approval

A risk is temporarily approved for 30 days; the technical finding stays unfixed. Upon expiration, it still matches the baseline.

**Question:** Is the approval still valid? Does the baseline change automatically? What must happen?

### Exercise 8 — Fingerprint Shift

A scanner upgrade causes 100 old findings to appear as 140 "new" findings.

**Question:** Can developers immediately be blamed for adding 140 bugs? Which factors must be compared?

### Exercise 9 — Suppression and Runtime

`unsafeLegacyRead()` in `SuppressionDemo` carries `@SuppressWarnings("unchecked")` yet still throws `ClassCastException`.

**Question:** Why doesn't that contradict suppression? What does a passing build prove?

### Exercise 10 — Unknown Library Behavior

The scanner reports a resource leak because `helper.consume(stream)` lives in a JAR lacking body/summary, and the caller does not close the stream.

**Question:** Should it be closed as false positive? Should risk be accepted immediately? What evidence must be gathered?

### Exercise 11 — Missing Approval Authority

A developer adds `// risk accepted until next quarter` without an owner, risk assessment, or approver.

**Question:** Is this comment enough to waive the CI gate? What does the record need?

### Exercise 12 — "Clean" Scanner Due to Lost Coverage

Findings drop from 200 to 80 after a pipeline edit, yet `persistence` is no longer in scan scope.

**Question:** Can "120 bugs fixed" be reported? How do you verify?

### Exercise 13 — Suppression vs. Exclusion

Module `legacy` has zero warnings because it was dropped from the analyzed module list.

**Question:** Is this necessarily per-finding suppression? What must the report state?

### Exercise 14 — Context Changed

Risk acceptance was approved when an endpoint was internal-only. After release, the endpoint becomes publicly reachable on the Internet.

**Question:** Does the old approval remain valid by default? What action is needed?

### Exercise 15 — One Finding, Multiple Statuses

A confirmed security bug is in the baseline, unfixed, and has **no** risk approval.

**Question:** Should it be labeled `RESOLVED`, `ACCEPTED`, or `OPEN + EXISTING + NOT_APPROVED`? Why?

### Exercise 16 — Misleading Dashboard

A dashboard reports:

~~~text
Visible findings: 0
Suppressed findings: 20
Excluded module count: 2
Unresolved risk approvals: unknown
~~~

**Question:** Can you say "no remaining technical debt or security hazards"? What extra details are needed?

### Exercise 17 — Warning No Longer Appears

A previously suppressed finding disappears after a tool upgrade. Nobody edited the code.

**Question:** Can the suppression be deleted and the code marked fixed? What must be checked?

### Exercise 18 — Risk Acceptance Approved Yet Tool Still Reports

Governance approved retaining a hazard for 45 days. The CI scanner still emits the finding and the gate FAILs.

**Question:** Is the scanner wrong? If policy allows waiving the gate, what mechanism must be governed?

### Exercise 19 — Zero New Yet Partial Scan

CI scans only half the modules due to dependency errors, returns 0 new findings, and marks `PASS`.

**Question:** What is the interpretation error? Which status should be reported?

### Exercise 20 — Designing Exception Tests

**Question:** Propose at least four regression cases verifying that the suppression/baseline/gate system does not accidentally mask new bugs, while ensuring a proven false positive stops creating noise.

## 26. Suggested Answers

**Exercise 1.** Baseline separates new findings from the backlog; narrow suppression fits the 5 false positives if the model cannot yet be fixed; the 3 real hazards require fixing or authorized risk assessment/approval if policy allows retaining them.

**Exercise 2.** No. A baseline is a historical anchor, not approved risk. Gate PASS only states no new findings appeared under current config; 75 findings still exist.

**Exercise 3.** Warnings for new casts may be hidden. Shrink suppression to the minimal location/method supported by the tool and record reason, tests, and review triggers.

**Exercise 4.** Verify the null branch exits before dereference, the local is not reassigned, and the scan uses matching source/bytecode. Then record CFG evidence or improve the rule before narrowly suppressing.

**Exercise 5.** No. The field can change between two reads under concurrency. Example: `String current=text; return current==null ? 0 : current.length();`. That specifically eliminates the double-read field hazard.

**Exercise 6.** Never use a baseline update to bypass new findings. Verify source-to-sink, fix with appropriate APIs (e.g., `PreparedStatement` for SQL values) or follow valid risk policy decisions if allowed.

**Exercise 7.** An expired approval does not auto-renew just because the finding stays baselined. Reassess, fix, revoke the exception, or obtain fresh approval per workflow. The baseline can still record history.

**Exercise 8.** No. Compare code edits, ruleset, scanner version, fingerprints/matching, JDK/dependencies, scan scope, and suppressions/exclusions.

**Exercise 9.** Suppression only affects matching unchecked-cast diagnostics; it does not make runtime casts safe. Passing the build does not prove absence of `ClassCastException`.

**Exercise 10.** Insufficient data. Inspect library body/bytecode, ownership contract, exceptional paths, and actual JAR version. Once risk is confirmed, apply fix/assessment policy; never guess false positive or approval.

**Exercise 11.** No. Needs risk ID, scope, scenario, evidence, impact, controls, owner, authorized approver, effective/expiry dates, remediation, and audit trail.

**Exercise 12.** No. Findings may have disappeared because the module went unscanned. Compare scope and tool status, rescan with identical coverage, and verify code fixes before recording debt reduction.

**Exercise 13.** No. This may be scope exclusion rather than per-finding suppression. Report unanalyzed modules and limit conclusions accordingly.

**Exercise 14.** Not by default. Exposure changed, so reopen assessment, review controls and scope, and re-approve or fix/block.

**Exercise 15.** Keep `OPEN + EXISTING + NOT_APPROVED`; baselining does not close technical status, and lacking approval or remediation prevents `ACCEPTED`/`RESOLVED`.

**Exercise 16.** No. Zero visible may stem from 20 suppressed findings and two unscanned modules. Require scanner status, scope, raw counts if available, severities, baseline debt, and active/expired approvals.

**Exercise 17.** Cannot conclude yet. Check if the rule changed/disabled, fingerprints shifted, scan coverage changed, or raw reports differ. If suppression is truly unneeded, remove after review, yet never mark "fixed" without code changes and evidence.

**Exercise 18.** The scanner is not wrong to keep finding the issue. Approval is a governance state, not disabling a rule. If policy permits, the CI/platform owner can configure a **narrow, expiring gate exception linked to the approved risk record**, keeping the finding in audits.

**Exercise 19.** This is **INCOMPLETE/PARTIAL/UNKNOWN** relative to required scan scope, not proof of zero new findings repo-wide. Gates should handle scan failures/partials per policy rather than defaulting to PASS.

**Exercise 20.** Examples: (1) false-positive guard with narrow suppression: does not falsely fail gate; (2) real null dereference added in another method: still raises warning; (3) new raw SQL injection added post-baseline: not auto-baselined, blocked by gate; (4) old baselined issue after line shift/refactor: matching or review explains it; (5) expired approval: gate exemption ceases taking effect; (6) excluded/timed-out module: reports incompleteness instead of 0 issues.

## 27. Checklist Before Accepting an Exception

1. **Which exact finding?** Rule ID, method, source/bytecode, location, and artifact?
2. **Technical status?** True positive, false positive, or unverified?
3. **Evidence present?** CFG/path condition, data-flow trace, witness, or library contract?
4. **Can code be fixed?** Fix cost vs. impact and required tests?
5. **Smallest suppression?** Could it mask new findings elsewhere?
6. **Which baseline milestone?** Rule/JDK/tool versions and reliable fingerprint matching?
7. **Existing debt has an owner?** Backlog ticket and roadmap present?
8. **Which risks need approval?** Permitted to retain under policy?
9. **Proper authority?** Approver, residual risk, controls, and scope validated?
10. **Timeframe and triggers?** Expiry, exposure/dependency shifts, control failures?
11. **Audit trail present?** Requester/approver, reason, ticket, and versions?
12. **CI transparent?** New, existing, suppressed, excluded, accepted, expired, incomplete separated?
13. **Source vs. bytecode aligned?** Classpath/JDK/annotation retention and generated code?
14. **Regressions guarded?** Real-bug cases still caught and FP cases explained?
15. **Honest reporting language?** Gate PASS never phrased as "program proven safe"?

## 28. Summary

- **Suppression** adjusts **how warnings are emitted, displayed, or counted in tools/pipelines**. It may be needed for proven false positives, yet neither fixes code nor removes risk.
- **Baseline** stores **findings at a reference milestone** to prioritize stopping new bugs. It does not make old findings safe or implicitly approved.
- **Risk acceptance** is a **governance decision to retain residual risk** within defined scope, timeframe, and conditions, with authorized approval and monitoring accountability.
- A single finding may **simultaneously be baselined, suppressed, and validly accepted**; all three states must be tracked independently.
- **False positives** require evidence of CFG, data flow, library models, or feasibility. **Unfixed real bugs** require remediation or proper risk workflows—never pretend they are false positives.
- **Fewer warnings do not prove higher quality** when scan coverage shrank, suppressions grew, fingerprints shifted, or tools timed out.
- Across **IDE, build, and CI**, workflow quality depends on **detecting, classifying, disclosing, authorizing appropriately, enforcing expirations, and verifying regressions**.

**Key question:** "Do we want to **cut noise from false alarms**, **manage a backlog to prevent new bugs**, or **conditionally accept a real risk**? Each goal demands a different mechanism, different evidence, and a different level of accountability."
