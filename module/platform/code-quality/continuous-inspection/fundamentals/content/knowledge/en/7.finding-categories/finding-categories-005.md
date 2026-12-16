# True Positives, False Positives, and False Negatives

A code analysis tool may flag a line of code as dangerous even when context shows it is safe. That is a false positive. Conversely, a real issue may exist while the tool raises no alert at all. That is a false negative. Both affect the quality of continuous inspection: false positives waste team time and gradually cause alerts to be ignored; false negatives create a false sense of security while risk remains.

To use rules and quality profiles effectively, teams must separate finding correctness from issue type and severity. A finding can be a bug, vulnerability, or code smell; each finding can also be valid, a false alarm, or undetected. This lesson falls within **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding how to classify results, verify alerts, measure detection quality, and refine rules based on evidence.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish true positives, false positives, false negatives, and true negatives.
- Explain precision and recall, as well as the limitations of both metrics.
- Separate finding correctness from issue type, severity, confidence, and priority.
- Verify an alert using source code, data flow, tests, and real-world context.
- Investigate causes that lead a tool to produce false positives or miss issues.
- Tune rules, quality profiles, analysis scope, and quality gates without unintentionally degrading detection capability.
- Manage exceptions and track detection quality across CI runs.

## 2. Four Outcomes When a Tool Analyzes Code

To classify results, compare two things: **whether an issue actually exists** and **whether the tool raised an alert**. Once reality is verified, each case belongs to one of four groups:

| Ground truth | Tool raises alert | Classification | Meaning |
|---|---|---|---|
| Issue exists | Yes | **True positive (TP)** | The alert corresponds to a real issue. |
| No issue exists | Yes | **False positive (FP)** | The tool alerted, but context does not satisfy the issue condition. |
| Issue exists | No | **False negative (FN)** | A real issue exists, but the tool did not detect it. |
| No issue exists | No | **True negative (TN)** | The tool did not alert and no issue exists within the evaluated scope. |

```mermaid
flowchart TD
    A[A situation in code] --> B{Issue exists in reality?}
    B -- Yes --> C{Did tool raise an alert?}
    B -- No --> D{Did tool raise an alert?}
    C -- Yes --> TP[True positive: correct detection]
    C -- No --> FN[False negative: missed issue]
    D -- Yes --> FP[False positive: false alert]
    D -- No --> TN[True negative: correctly silent]
```

Example with a rule detecting SQL queries built by string concatenation:

- **TP:** user-controlled data is concatenated directly into a SQL statement and the tool flags the exact site.
- **FP:** the tool flags a safely parameterized query because it fails to recognize the framework's wrapper API.
- **FN:** a dangerous query inside a helper or call path not tracked by the rule receives no alert.
- **TN:** a query properly uses parameters and the tool raises no alert.

TN is often hard to count in practice. Teams cannot easily enumerate every defect-free code snippet to confirm the tool handled every one correctly. Therefore, precision/recall reports must state the evaluated sample set, how ground truth was established, and sample limitations.

## 3. Separating Correctness from Issue Type and Severity

The following classification dimensions answer different questions:

| Dimension | Question | Example |
|---|---|---|
| **Issue type** | Which group does the issue belong to? | Bug, vulnerability, code smell, architecture violation. |
| **Finding correctness** | Does the alert reflect a real issue? | TP or FP; an undetected issue is an FN. |
| **Severity** | If the issue is real, how technically serious is it? | Critical, high, medium, low per tool/policy scale. |
| **Confidence** | How certain is the tool that the rule condition occurred? | High, medium, low, or tool-reported probability. |
| **Priority** | How urgently should the team handle it? | Prioritized by product impact, likelihood, scope, and deadlines. |

Do not call an issue a false positive merely because it has low severity or the team decides not to fix it yet. If an issue is real with minor impact, it is still a true positive; the team can assign low priority or record accepted risk. Conversely, a high-severity alert can still be a false positive if context proves the dangerous condition cannot occur.

Confidence also does not replace verification. A high-confidence rule can still false-alarm due to missing context; a low-confidence alert can point to a risk worth checking in a critical area.

## 4. What Do Precision and Recall Measure?

Precision and recall are commonly used to evaluate the quality of a detector on a labeled sample set.

**Precision** answers: among the alerts the tool raised, how many are valid?

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

Low precision means many invalid alerts, increasing triage effort and risking team distrust of the tool.

**Recall** answers: among the real issues present in the sample set, how many did the tool detect?

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

Low recall means many real issues are missed. For high-impact security or correctness issues, misses can cause severe consequences.

### Calculation example

Suppose a team evaluates a rule on 100 expert-verified cases:

- 30 cases have a real issue and the tool alerts correctly (TP = 30).
- 10 alerts do not correspond to real issues (FP = 10).
- 5 real issues are not detected by the tool (FN = 5).
- 55 cases have no issue and receive no alert (TN = 55).

Then:

\[
\text{Precision} = \frac{30}{30+10} = 75\%
\]

\[
\text{Recall} = \frac{30}{30+5} \approx 85.7\%
\]

The rule detects roughly 85.7% of issues in the sample, yet one quarter of its alerts are false positives. The team must weigh both sides before using the rule as a merge-blocking condition.

### Limitations when reading precision and recall

- Results reflect only the evaluated sample; an unrepresentative sample can produce flattering yet meaningless numbers.
- Ground truth must be verified by knowledgeable reviewers with consistent labeling guidelines.
- A single issue may appear multiple times in multiple places; counting by finding, file, or root cause yields different numbers.
- Precision/recall vary by language, framework, rule configuration, and repository type.
- Do not compare two tool versions without noting differences in scope, samples, and labeling methods.

There is no single universal precision or recall threshold for every rule. Merge-blocking rules require reliability and usefulness matched to the violation's impact. For critical security rules, teams may accept extra investigation to maintain high recall; for low-risk style alerts, high precision may matter more to reduce noise.

## 5. Why Do Tools Produce False Positives?

False positives typically happen when a rule sees a syntactic pattern that looks dangerous without understanding enough context to confirm whether the condition truly occurs.

### Lack of framework or abstraction awareness

A tool may fail to recognize an API wrapper, helper, or library that safely handles data. For example, a rule looking for string concatenation in SQL sees a query-building function without knowing values were already parameter-bound earlier.

### Incomplete data-flow analysis

A taint-analysis rule may fail to understand that data was validated, encoded, or sanitized by a custom function. It continues marking the data as untrusted and alerts at the sink, even though the real path has proper controls. It can also happen when the tool fails to recognize a valid sanitizer due to missing configuration.

### Incorrect analysis configuration and scope

Patterns for sources, tests, generated code, excluded directories, or classpath may be wrong. The tool may miss dependencies, use the wrong framework version, or lack required build configuration, causing it to misinterpret the code.

### Overly broad or out-of-context rules

A rule enabled for all packages may not suit test code, adapters, backward-compatibility code, or a project-specific convention. If a rule matches form alone without considering component role, alerts will spike.

### Inconsistent baselines and metadata

An old issue may show up as new if the baseline changes. Missing SCM metadata or wrong reference commits can also cause issue locations and statuses to be misinterpreted. This is a reporting-output problem; verify it before labeling the rule a false positive.

## 6. Why Do Tools Miss Issues?

False negatives are dangerous because the pipeline can stay green while the issue persists. Common causes include:

### Rule not enabled or does not exist

The quality profile may not enable the appropriate rule, or the analyzer version may lack detection for a new defect pattern. Relying solely on default profiles can leave framework- or domain-specific risks unchecked.

### Overly broad scope exclusions

Exclusion patterns may accidentally omit team-owned source code, critical modules, configuration files, or security-handling paths. Periodically review analysis scope and exclusion rationales.

### Tool cannot follow actual execution paths

Static analysis may fail to trace data across reflection, dynamic dispatch, callbacks, dependency injection, serialization, or messaging systems. A call path hidden behind multiple abstraction layers can exceed the analyzer's model.

### Missing build data or configuration

If CI does not download all dependencies, analyzes the wrong source set, lacks generated metadata, or uses wrong compiler settings, the analyzer may skip parts of the code or fail to build accurate dependency relationships.

### Tests do not check critical conditions

Unit tests can execute a line of code without checking the outcome. Without assertions, boundary cases, or simulations of unauthorized access, a logic bug can survive even with passing tests and high coverage. This is a limitation of test evidence, not necessarily a static-analyzer failure.

### Analyzing only new code

Changed-code analysis is helpful for preventing new issues, though it will not uncover all legacy issues on its own. If a vulnerability sits in unchanged code, a PR pipeline may not surface it under a new-code-only policy. Combine full scans with periodic reviews.

## 7. Workflow for Verifying an Alert

When a tool raises a finding, follow these steps:

1. **Read the rule and triggering conditions.** Identify what pattern the rule looks for, what conditions are required, and what issue type it targets.
2. **Open the code and calling context.** Inspect where data is created, checked, transformed, and used; do not read only the flagged line.
3. **Trace the data flow or dependencies.** For security issues, identify source, sanitizer/validator, and sink. For architectural issues, identify source module, target module, and dependency path.
4. **Look for independent evidence.** Check tests, logs, contracts, framework configs, dependency graphs, or relevant API docs.
5. **Assign a reasoned status.** Determine true positive, false positive, insufficient information, or verified issue with accepted risk.
6. **Choose an action.** Fix code, add tests, configure the rule, narrow exceptions, or convert to a tracked task.
7. **Re-run and document.** Verify results on the exact commit, saving rationale and owner if the finding is waived or deferred.

### Example: SQL query alert

Suppose an analyzer alerts on a query built in `CustomerRepository`:

```java
String sql = "select * from customers where id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);
```

If the rule simply flags every SQL query in repositories, the alert may be a false positive because the input is passed via parameter binding. However, check the actual API and execution path before concluding. If code has a helper that builds the SQL string by concatenating `customerId` before calling `prepareStatement`, using `PreparedStatement` afterward does not make the concatenated string safe.

After verification, the team can configure the analyzer to recognize the safe wrapper API or refine the rule for proper context. Do not exclude all of `CustomerRepository`, as that could hide other dangerous queries.

## 8. Workflow for Investigating a Missed Issue

No alerts does not mean no issues. When a defect is found through code review, manual testing, an incident, or security testing, use it as a sample to evaluate detection capability:

1. **Reproduce and confirm the issue.** Record inputs, conditions, and impact to establish ground truth.
2. **Identify the scope of the miss.** Which file, module, data type, or call path contained the issue?
3. **Check profile and version.** Was the relevant rule enabled? Does the analyzer support the language and framework in use?
4. **Check scope and configuration.** Was the file excluded? Did CI analyze the right source set, dependencies, and build variants?
5. **Check analysis limitations.** Did the issue involve reflection, dynamic dispatch, cross-service data flow, or business logic that rules do not model?
6. **Create a regression sample.** Add a minimal example illustrating the defect pattern to test the rule or analyzer after adjustments.
7. **Add compensating controls.** If the tool cannot detect it reliably, use tests, contracts, architecture rules, reviews, or appropriate runtime controls.
8. **Monitor after changes.** Re-run against known samples, similar safe cases, and the repository pipeline.

For example, a vulnerability is found in a new endpoint where the analyzer raised no alert. The team confirms the endpoint reads request data and passes it to a query through a custom helper. Investigation reveals the helper was not declared as a sink in analyzer configuration. The team can add a model for the helper, create sample tests with dangerous input and a safe case using parameter binding, then re-run the analyzer to check both detection capability and false alerts.

## 9. Tuning Rules and Quality Profiles

The goal of tuning is to increase alert usefulness while preserving the ability to detect real issues.

### When false positives need reduction

- Verify API wrappers, sanitizers, and framework abstractions are genuinely safe before configuring them.
- Narrow rules to the proper code types or applicability scopes.
- Adjust source/test/generated-code patterns based on repository structure.
- Update analyzer versions if newer releases improve framework understanding.
- Add sample tests for both dangerous and safe cases to validate changes.

### When false negatives need reduction

- Enable appropriate rules and check which quality profile CI actually uses.
- Expand analysis scope to overlooked critical source sets or modules.
- Configure sources, sanitizers, sinks, or framework models if the analyzer supports them.
- Add architecture tests, contract tests, or business-logic tests for risks static analysis cannot verify.
- Run periodic full scans to catch issues outside PR diffs.

### Controlling configuration changes

Every rule/profile change should include:

- Rationale and example findings prompting the change.
- Scope of affected repositories, languages, and modules.
- Before/after results on a labeled sample set.
- Reviewer and approver.
- Effective version or rollout date.
- Rollback plan if the change increases false negatives or floods alerts.

Do not disable a rule organization-wide just because a few alerts are hard to handle. When an exception is necessary, scope it to the specific rule, file, module, or finding per tool capabilities.

## 10. Exceptions and Resolution Statuses

Tools use different status names, yet teams should maintain clear meanings:

| Decision status | Meaning | How to manage |
|---|---|---|
| **Confirmed / True positive** | Verified that a real issue exists. | Fix, mitigate risk, or create a backlog item with priority and owner. |
| **False positive** | Verified that the rule condition does not reflect an issue in this context. | Record evidence and tune the rule or apply a narrow exception. |
| **Accepted risk / Won't fix** | Real issue, but the team decides to accept risk or leave unfixed for now. | Record rationale, approver, scope, and review date. |
| **Needs review / Unknown** | Insufficient evidence to conclude. | Assign verifier and deadline; never treat as false positive automatically. |
| **Fixed / Resolved** | Issue has been fixed and re-confirmed. | Run analyzer/tests on a new commit to verify. |

Exceptions must have the narrowest possible scope, rationale, accountable owner, and review date. If the tool supports suppression comments or an issue workflow, use a traceable mechanism. Avoid whole-directory suppressions or permanently disabling rules when an issue occurs in only one spot.

## 11. Incorporating Classification into Quality Gates

Quality gates must reflect both impact and finding confidence. Rules can be grouped into:

- **Block merge:** new high-impact issues backed by well-verified rules, e.g., severe vulnerabilities or critical boundary violations.
- **Require review:** alerts that may be valid but need context evaluation, or lack confidence to block automatically.
- **Monitor:** legacy issues, low-risk code smells, or trend metrics needing an owner and plan.

When a rule has many false positives, automatic merge blocking can train teams to override gates routinely. Before enabling a gate, evaluate precision on a representative sample and verify the exception-handling workflow. For high security risks, consider recall and supplementary controls to reduce misses.

Do not make precision/recall the sole condition of a gate. Those metrics are usually computed on evaluation samples and are not always available per PR. Gates need conditions measurable and verifiable when the pipeline runs.

## 12. Tracking Detection Quality Over Time

Teams can monitor several signals:

| Signal | What to observe | How to interpret |
|---|---|---|
| **Confirmed false-positive rate** | FP count over total triaged alerts. | Sustained increases may indicate noisy rules or configuration. |
| **Late-discovered issues** | Bugs or vulnerabilities found after the analyzer ran on that commit. | May suggest FNs or missing scope; verify whether the issue fell within rule capabilities. |
| **Triage time** | Time from alert creation to decision. | Long delays may reflect missing context, owners, or unclear reports. |
| **Actioned alert rate** | Fixed/closed findings vs. findings requiring action. | Indicates ability to turn results into improvements; never optimize via bulk closing. |
| **Active exceptions** | Count, scope, age, and owners of suppressions/accepted risks. | Long-lived or overly broad exceptions need review. |
| **Regression sample pass rate** | Whether known defect and safe samples classify accurately after rule updates. | Verifies whether analyzer/profile changes improved or regressed detection. |

Do not report FP or FN counts as though the entire codebase's ground truth were known. State the evaluated sample, labeling method, timeframe, and data limits. A finding uncovered via an incident is an important signal, yet insufficient alone to conclude an entire analyzer has low recall without knowing applicability scope.

## 13. End-to-End Example: Input Validation Rule

A team enables a rule detecting request data passed into a query. On the first PR, the rule reports three findings:

1. One finding is in a query built by direct string concatenation with a request parameter. The team verifies this is a TP and requires fixing via parameter binding.
2. One finding is inside a helper using prepared statements with proper binding. The team checks implementation and tests, confirming this is an FP because the analyzer missed the wrapper.
3. Another query path triggers no alert. During review, the team discovers it routes through a dynamic query helper outside the analysis model. This is an FN pattern needing investigation.

The team adds regression samples for all three situations, configures the safe helper, and models the appropriate sink. The analyzer is re-run on the samples and the PR. The desired result is alerting on the dangerous concatenated query, staying silent on the safe helper, and flagging the risky dynamic query path. If the analyzer cannot model that path, the team adds mandatory tests and reviews for the affected module.

The team documents the profile change, verification evidence, approver, and effective version. The quality gate blocks only new findings with appropriate confidence and impact; findings lacking sufficient data move to review with an owner and deadline.

## 14. Classification and Verification Checklist

### For a new alert

- [ ] Read the rule, issue type, severity, and confidence.
- [ ] Opened source code and relevant calling context.
- [ ] Traced data flow or dependencies when needed.
- [ ] Checked tests, contracts, framework configs, or independent evidence.
- [ ] Classified as TP, FP, or insufficient info; not confused with accepted risk.
- [ ] Recorded owner, action, and rationale if not fixed immediately.

### When a missed issue is discovered

- [ ] Confirmed the issue and reproduction conditions.
- [ ] Checked rule, quality profile, analyzer version, and scan scope.
- [ ] Checked source sets, file exclusions, and build/SCM metadata.
- [ ] Created regression samples illustrating both dangerous and safe cases.
- [ ] Tuned the rule or added appropriate tests/compensating controls.
- [ ] Re-ran against samples and pipeline to ensure no new false alerts were introduced.

### Detection quality governance

- [ ] Rules have clear owners, purposes, and applicability scopes.
- [ ] Profile changes undergo review and keep change history.
- [ ] Exceptions have narrow scope, rationale, and review dates.
- [ ] Gates block high-impact risks with appropriate confidence.
- [ ] Precision/recall are reported alongside sample details and labeling methods.
- [ ] Full scans and changed-code analysis are combined to control both legacy debt and new issues.

Accurate classification keeps teams away from two extremes: trusting every alert blindly or ignoring alerts after seeing too many false alarms. Verify each finding with context and evidence, tune rules under control, and use tests and reviews to catch what tools cannot yet detect. That way, continuous inspection becomes a reliable feedback source for every commit and PR.
