# Severity, Confidence, and Likelihood of Impact

Continuous Inspection can generate many findings from code analysis, testing, and security tools. If a team only looks at alert counts or tool-assigned severities, fix decisions easily become inconsistent: issues needing immediate attention get overlooked, while low-impact alerts slow down pull requests.

To prioritize accurately, three concepts need to be distinguished:

- **Severity:** How large would the consequence be if the finding is valid and the issue occurs?
- **Likelihood:** How likely is the issue to actually be triggered, exploited, or cause impact in the specific environment?
- **Confidence:** Does the tool's evidence indicate that the finding truly represents the described issue?

These three factors answer three different questions. An alert with very serious consequences but low confidence needs rapid verification. An alert with high confidence but minor impact can be scheduled through normal planning. A serious vulnerability that is exploitable from a public endpoint and confirmed with clear evidence typically requires high priority.

## 1. Distinguishing Finding Category and Severity

Before scoring severity, understand what kind of issue the tool is reporting. Depending on the platform and ruleset, findings can fall into categories such as:

| Finding type | Meaning | Example |
|---|---|---|
| Bug | Code pattern likely to cause incorrect behavior or functional failure | Null dereference, wrong boundary condition, unreleased resource |
| Vulnerability | Exploitable weakness affecting system security or integrity | SQL injection, broken access control, unsafe input handling |
| Security hotspot | Sensitive code requiring review to determine whether usage is safe in context | Query construction, file path handling, encryption configuration |
| Code smell | Code structure that increases the cost of understanding, modifying, or extending | Overly complex function, mixed responsibilities, duplicated logic hard to keep in sync |
| Metric condition | A quality metric or threshold is not met | New-code coverage below target, duplication above threshold |

Finding type indicates the nature of the issue and the appropriate verification method. Severity describes the potential consequence. For example, two findings may both be bugs, but one affects only a display message while the other can corrupt a payment amount; they should not receive the same priority.

Similarly, a security hotspot is not automatically a confirmed vulnerability. A hotspot must be reviewed to conclude whether risk exists. Likewise, a code smell typically reflects maintenance cost rather than an immediate functional failure.

## 2. Severity: Consequence if the Issue Occurs

Severity describes how serious the consequence would be if the finding is valid and the failure condition occurs. Names and the number of levels can vary across tools. A common general classification:

| Level | Interpretation | Example impact |
|---|---|---|
| Blocker / Critical | Can cause very severe consequences, compromise safety, or break core functionality | Bypassing access controls, widespread sensitive data exposure, corrupting critical transactions |
| Major / High | Significantly affects functionality, data, or operability | A main business flow may fail, data may be corrupted under specific conditions |
| Minor / Medium | Limited impact or a relatively clear workaround exists | An uncommon case causes an error in part of a feature, some operations must be retried |
| Info / Low | Small direct impact, mostly an improvement signal or preventive warning | Unclear naming, structure could be simpler, an inconsistent practice |

The levels above are a reference interpretation, not a mandatory standard. Some tools use Blocker, Critical, Major, Minor, Info; others use Critical, High, Medium, Low, or a custom scale.

When evaluating severity, ask:

- What behavior could fail or be abused?
- Which data, users, services, or processes are affected?
- Can the impact propagate to other systems or is it contained within one component?
- Can the consequences be recovered or reversed?
- Are mitigations already in place?

Severity should not be assigned based solely on line count or fix difficulty. A small change can produce major consequences if it sits on an authentication boundary or handles transactions.

## 3. Likelihood: Probability the Issue Actually Causes Impact

Likelihood describes how probable it is for an issue to be triggered or exploited under real operating conditions. For bugs, this may be the probability that failure-inducing input or state occurs. For vulnerabilities, this may be the probability that an attacker reaches and exploits the data path. For code smells, the team can consider the probability that the structure leads to defects or slows down future changes.

A qualitative scale can be used:

| Level | Interpretation | Reference indicators |
|---|---|---|
| High / Likely | High probability of occurring under current conditions | Frequently called path, common input, or reachable public endpoint |
| Medium / Possible | Can occur when certain specific conditions arise | Requires special state, specific configuration, or multi-step sequence |
| Low / Unlikely | Unlikely to occur in the current environment | Rarely used path, requires many restrictive conditions, or effective mitigations exist |

These levels should be grounded in system evidence. Useful factors include:

- **Reachability:** Can the code be called from an active flow? Is there a data path from an input source to the sensitive point?
- **Exposure:** Is the component accessible from the Internet, internal network, admin tasks, or only a restricted job?
- **Input control:** Who controls the input? Is the data validated, normalized, or constrained?
- **Usage frequency:** Is the code path called frequently or only in rare cases?
- **Preconditions:** What conditions are required for the failure to occur? Can those conditions occur simultaneously?
- **Mitigations:** Do other controls prevent or reduce the impact? Are those controls verified and operating reliably?

Do not conclude likelihood is low merely because no error has been seen in production. A lack of recorded incidents may reflect missing monitoring, lack of matching traffic, or an undetected issue.

## 4. Confidence: Certainty of the Finding

Confidence expresses how certain it is that an alert accurately reflects an issue in the analyzed code. This is an assessment of the **finding's evidence**, not the severity of consequences and not the probability that an attacker will successfully exploit it.

Some tools assign confidence using High, Medium, Low, or a custom scale. If a tool does not provide this field, the team can record certainty during triage.

| Level | Interpretation | Example |
|---|---|---|
| High | Direct evidence, clear path or violation condition | Scanner identifies untrusted input flowing to a query without parameterization |
| Medium | Supporting signs exist, but more context or path inspection is needed | Detects a potentially null value without knowing whether initialization is always guaranteed |
| Low | Alert relies on assumptions or lacks critical context | Rule detects a risky syntactic pattern without knowing whether an enclosing layer validates input |

High confidence does not mean the issue is definitely exploitable in production. It only states that the tool or reviewer has strong evidence that the flagged code condition genuinely exists. Exploitability still depends on likelihood and environmental safeguards.

Conversely, low confidence does not mean it can be ignored. If potential severity is very high, the team should prioritize verification to rule out risk. A high-impact finding with insufficient evidence needs to be escalated to someone with the right expertise.

## 5. Combining the Three Factors to Prioritize

A practical approach is to evaluate sequentially:

1. Identify the finding type and possible consequences.
2. Estimate severity based on scope and extent of damage.
3. Estimate likelihood based on reachability, triggering conditions, and mitigations.
4. Assess confidence based on evidence, data paths, and reproducibility.
5. Choose an action: fix immediately, verify further, place in backlog, or record a controlled exception.

A qualitative severity × likelihood matrix can support prioritization:

| Severity / Likelihood | Low | Medium | High |
|---|---|---|---|
| Critical | High: verify mitigations and schedule urgent remediation | Very high: prioritize fix | Very high: handle urgently |
| High | Medium: assign owner and monitor | High: prioritize in near-term cycle | Very high: resolve before release per policy |
| Medium | Low: schedule appropriately | Medium: place in prioritized backlog | High: handle early |
| Low | Low: monitor or improve when convenient | Low to medium | Medium: review since it may affect frequent paths |

This matrix is only a decision-support tool. Labels like "high" or "low" must be defined by the team according to product risk. Do not treat scores generated from ordinal levels as exact mathematical probabilities. For serious security issues, organizational policy may require remediation or verification regardless of a low likelihood rating.

Confidence is used alongside the matrix to determine verification effort:

- **High severity, high likelihood, high confidence:** strong evidence of a high-risk issue; prioritize immediate remediation.
- **High severity, low likelihood, high confidence:** real issue but rare triggering conditions; evaluate mitigations and remediation plan.
- **High severity, low confidence:** do not ignore; escalate for urgent expert verification and gather additional evidence.
- **Low severity, high confidence:** real finding with minor consequences; handle via backlog or maintainability practices.
- **Low confidence, low severity:** perform a quick check if cheap, then tune the rule or record a false positive when evidence supports it.

Do not multiply High/Medium/Low labels directly to produce a seemingly precise number. If an organization uses a quantitative score, it needs definitions, calibrated data, and rules converting scores into actions.

## 6. Examples of Evaluating Findings

### Example A: Null dereference on the payment flow

A scanner detects a potentially null value used in a total-amount calculation function.

- **Severity:** High if it can fail transactions or miscalculate amounts; exact level depends on business impact.
- **Likelihood:** Medium or High if valid inputs can still produce a null state in a common flow.
- **Confidence:** High if the data path and dereference site are clearly identified.
- **Action:** Reproduce with a test for the missing-data case, fix the check or data contract, and re-run tests and inspection.

### Example B: SQL injection on a public endpoint

A scanner identifies request data concatenated directly into a query string.

- **Severity:** Critical or High depending on database account privileges and the data the endpoint can affect.
- **Likelihood:** High if the endpoint is public, input is user-controlled, and no effective safeguard exists.
- **Confidence:** High if taint analysis shows a clear source-to-sink flow; if context is missing, review further.
- **Action:** Prioritize remediation, use parameterized queries, check access controls, and add appropriate security tests.

### Example C: Code smell in an internal reporting function

A long function has many branches and mixes querying, data formatting, and logging.

- **Severity:** Usually Low or Medium since it mainly increases change cost; can be higher if it causes errors in critical reports.
- **Likelihood:** Medium if the feature changes frequently or branches are hard to test.
- **Confidence:** High if the rule clearly measures complexity and function structure.
- **Action:** Review responsibilities, extract logic when it makes the code easier to understand, and add tests for important branches.

### Example D: Security hotspot at a file-path handling call

A tool flags code concatenating a path from a request parameter.

- **Potential severity:** High if it allows accessing files outside the permitted area.
- **Likelihood:** Indeterminate until it is known whether input is normalized and directory-restricted.
- **Confidence:** The tool may be certain the sensitive call exists, but has not confirmed a vulnerability.
- **Action:** Review path normalization, check canonical path and directory boundaries, then record the conclusion with evidence.

These examples show that a finding should not be handled solely by its severity label. Deployment context and evidence confidence can change priority order.

## 7. False Positives, Accepted Risk, and Handling Statuses

Triage must distinguish three situations:

- **False positive:** The finding does not reflect an actual issue in the code context. For example, the scanner misses a validation step already performed safely in the calling layer.
- **Accepted risk:** The issue is real or risk remains, but an authorized person decides to temporarily accept it based on rationale, mitigations, and a review deadline.
- **Won't fix / Deferred:** The team decides not to fix at the moment or defers to a later time. Requires rationale and an accountable owner.

Do not use false positive to close a finding just because fixing it takes time. If an issue is real but mitigated in another layer, document that layer's path and evidence. When accepting risk, specify the approver, affected scope, mitigations, and review date.

A triage record should include:

| Field | Content |
|---|---|
| Finding ID | Stable identifier of the finding |
| Rule / category | Rule and issue category |
| Severity | Potential consequence |
| Likelihood | Probability of occurrence in the specific environment |
| Confidence | Certainty of the evidence |
| Evidence | Code location, data path, supporting tests, or logs |
| Decision | Fix, verify, false positive, accepted risk, or defer |
| Owner | Accountable person |
| Review date | Date to re-evaluate if not permanently resolved |

## 8. Using Quality Profiles and Quality Gates in Their Proper Roles

The Quality Profile determines which rules are used to detect issues. The Quality Gate determines which conditions must pass for a change to be accepted under the team's workflow.

These two mechanisms should be designed around three factors:

- **Profile:** Enable rules matching the language, architecture, application type, and risk. Set consistent parameters and severities.
- **Gate:** Select conditions that genuinely need to block, such as new high-severity vulnerabilities, critical bugs, or new-code coverage thresholds.
- **Triage:** Define who can confirm false positives, who can accept risk, and what evidence must be stored.

Not every finding needs to fail the Quality Gate. A minor code smell can go to the backlog; a highly exploitable vulnerability may need to block merge. Policy must be documented so developers understand why the same pipeline state leads to different actions.

For systems with many legacy issues, a gate can be applied to new code to prevent new risk from accumulating while tracking and resolving existing technical debt as planned. The scope of "new code", baseline, and reference branch must be consistent.

## 9. A Repeatable Triage Process

A finding triage workflow should have clear steps:

1. **Intake:** Associate the finding with repository, commit, pull request, pipeline run, and configuration version.
2. **Classify:** Identify as bug, vulnerability, hotspot, code smell, or metric violation.
3. **Assess severity:** Estimate consequences if the issue occurs.
4. **Assess likelihood:** Inspect the actual path, reachability, triggering conditions, and mitigations.
5. **Assess confidence:** Check rule evidence, code location, source-to-sink flow, and reproducibility.
6. **Prioritize and assign:** Select action, owner, and appropriate due date.
7. **Remediate or decide:** Fix, verify further, record false positive, or accept risk under proper authority.
8. **Verify and close:** Re-run analysis and related tests, then update status with evidence.
9. **Calibrate:** Review recurring alerts, false positives, and prioritization rules to improve profiles/gates.

Illustrative diagram:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Continuous Inspection"]
    B --> C["Detect and classify"]
    C --> D["Assess Severity"]
    D --> E["Assess Likelihood"]
    E --> F["Assess Confidence and evidence"]
    F --> G{"Need further verification?"}
    G -->|Yes| H["Reproduce / Review / Gather evidence"]
    H --> F
    G -->|No| I["Prioritize and assign Owner"]
    I --> J{"Decision"}
    J -->|Fix| K["Fix code and test"]
    J -->|False positive| L["Record rationale and evidence"]
    J -->|Accepted risk| M["Approval, mitigation, review date"]
    K --> N["Re-run Inspection"]
    L --> O["Update status"]
    M --> O
    N --> O
```

The process must retain decision history. When someone reviews a finding months later, they must understand why the issue was fixed, dismissed, or temporarily accepted.

## 10. Tracking Triage Decision Quality

Beyond source-code metrics, teams can track triage activity quality:

| Metric | Meaning | Usage |
|---|---|---|
| Time to triage | Time from detection to initial decision | Identifies findings being neglected |
| Time to remediate | Time from confirmation to fix and verification | Tracks issue-resolution capability |
| False-positive rate | Percentage of findings verified as false positive | Spots noisy rules or configurations |
| Reopened findings | Number of closed findings that reappear or are reopened | Checks fix quality and closure criteria |
| Accepted-risk aging | Duration accepted risks remain unresolved | Prompts re-evaluation of mitigations and decisions |
| Findings by severity and likelihood | Distribution of findings by consequence and probability | Identifies risk groups needing priority |

These metrics should be used to improve processes and allocate resources, not to rank individuals or incentivize closing alerts quickly without evidence.

## 11. Finding Classification Checklist

- [ ] Identified the finding type and the rule that generated it.
- [ ] Severity describes the consequence if the issue occurs.
- [ ] Likelihood is based on reachability, triggering conditions, and mitigations.
- [ ] Confidence reflects certainty of evidence, not confused with severity.
- [ ] Finding includes code location, data path, logs, or supporting tests where appropriate.
- [ ] High-severity, low-confidence issues are verified promptly.
- [ ] False positives have rationale and evidence.
- [ ] Accepted risks have an approver, scope, mitigation, and review date.
- [ ] Quality Gate blocks the right critical conditions and new-code scope is clearly defined.
- [ ] After fixes or decision changes, results are re-analyzed and history is preserved.

## Conclusion

Severity describes consequence, likelihood describes the probability of occurring in the real environment, and confidence describes the strength of evidence that a finding is valid. Distinguishing these three factors helps teams prioritize sensibly: quickly verifying alerts with major consequences but insufficient evidence, urgently resolving serious issues with high likelihood, and appropriately scheduling low-impact findings.

When finding classification is combined with Quality Profiles, Quality Gates, a triage workflow, and traceable evidence, Continuous Inspection becomes a consistent risk-management mechanism. Teams can focus on genuinely important issues, reduce alert noise, and improve code quality through evidence-based decisions.
