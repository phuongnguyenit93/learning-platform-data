# Combining Finding Data with Team Experience

Continuous code quality inspection generates abundant data: findings from static analysis, test results, coverage, duplication, complexity, change history, and quality gate statuses. This data shows what tools observed in the code. However, to decide which issues need addressing first, a team also needs knowledge of the business domain, architecture, system history, and real-world operational experience.

**Finding data** provides measurable, traceable, and comparable evidence. **Team experience** helps interpret that evidence in context that tools do not fully understand. When combining both sources methodically, teams can identify technical debt with real impact, avoid chasing single metrics, and choose improvements aligned with risk.

## 1. Two Complementary Sources of Knowledge

### Data from Tools and Processes

Quantitative data and technical reports can come from:

- **Static analysis:** latent bugs, vulnerabilities, security hotspots, code smells, and rule violations.
- **Test execution:** test pass/fail results, regression bugs, run duration, and untested cases.
- **Coverage:** line, statement, branch, or function coverage on new code and the overall project.
- **Duplication:** duplicated blocks, duplicated lines, and duplication ratio.
- **Complexity:** cyclomatic complexity, cognitive complexity, or other structural indicators.
- **Git history:** change frequency, rework counts, conflict-prone areas, and files frequently modified together.
- **CI/PR:** pipeline duration, rerun counts, quality gate statuses, PR size, and review duration.
- **Operations:** incidents, production errors, logs, alerts, recovery time, and user feedback.

These sources help teams answer questions such as: where findings appear, whether they recur, whether metrics are rising or falling, which code areas change often, and whether an issue has caused incidents.

### Team Experience and Understanding

Developers, reviewers, code owners, and operators can contribute context such as:

- Actual business rules and agreed exceptions.
- Critical functional flows, peak load periods, and operational requirements.
- Module history: design rationale, migrations, compatibility decisions, and legacy constraints.
- Dependencies not obvious in code, such as external system contracts or manual procedures.
- Failure scenarios that have occurred before without enough tool-detectable evidence.
- Pain points when reviewing, deploying, debugging, or modifying a component.
- Feasibility of improvements within current plans and impact on other teams.

Experience can reveal what dashboards cannot. For instance, a module with moderate complexity may frequently cause incidents due to timing dependencies or external state. Conversely, a duplication warning may lie in syntactically similar blocks belonging to two distinct business policies.

Experience should not stop at remarks like “this part is confusing” or “this module always breaks”. Convert that understanding into verifiable information: related PRs, incidents, sanitized logs, sample inputs, change history, contracts, or reproducing tests.

## 2. Why Not Rely Solely on Metrics?

Metrics summarize a specific property as defined by a tool. They do not represent overall software quality.

For example:

- **High coverage** shows many lines or branches executed, but does not prove assertions check the right outcomes.
- **High complexity** suggests control flow hard to understand or test, but does not by itself prove a bug exists.
- **High duplication** shows the tool detected similar blocks, but does not prove they share a single business rule that should be merged.
- **Rising finding counts** may come from new code creating issues, or from upgrading an analyzer, enabling more rules, or expanding scan scope.
- **Quality gate passed** only confirms configured conditions passed on a specific revision and baseline; it does not confirm all risks are eliminated.

If a team optimizes numbers alone, gaming behaviors can emerge: adding superficial assertions to raise coverage, disabling noisy rules, moving code into excluded directories, or extracting duplication into unsuitable abstractions. Such changes improve reports without lowering maintenance costs or real risks.

## 3. Why Not Rely Solely on Experience?

Experience provides context, yet it can also be limited by memory, personal perspective, and unverified assumptions.

A long-tenured member may believe a flow “rarely happens”, whereas operational logs show it occurs frequently. A team may grow accustomed to convoluted code and stop noticing the onboarding and review costs it imposes. A security warning may be brushed aside because no incident has happened yet, even though exploitation conditions have since changed.

To reduce bias:

- Require significant remarks to include examples, history, or verifiable data.
- Cross-check accounts against logs, tests, Git history, incidents, and actual configuration.
- Invite additional reviewers or owners when an issue spans multiple components.
- Record unverified assumptions and define how to test them.
- Revisit decisions when new data arrives or deployment context shifts.

Experience is a vital knowledge source, but it must be turned into reviewable evidence and decisions.

## 4. Workflow for Combining Data and Experience

An evaluation cycle can be organized into six steps:

```mermaid
flowchart TD
    A[Collect findings and metrics] --> B[Verify data accuracy and scope]
    B --> C[Add business, architectural, and operational context]
    C --> D[Assess impact and risk level]
    D --> E[Prioritize and choose action]
    E --> F[Fix code, test, or plan improvements]
    F --> G[Re-measure and record results]
    G --> A
```

### Step 1: Collect Relevant Data

Select findings and metrics tied to the area under review. For each result, know the project, branch, commit SHA, rule ID, analyzer version, quality profile, baseline, and run timestamp.

Do not pair coverage from one commit with findings from another, or compare duplication ratios before and after exclusion scopes changed without noting it. Data from mismatched scopes leads to wrong conclusions.

### Step 2: Verify Data Quality

Before interpreting, confirm:

- Scanners and analyzers ran successfully.
- Test, coverage, and analysis reports belong to the right revision.
- Rule sets and baselines did not change unexpectedly.
- Findings are not duplicated or mapped to wrong paths.
- Pending, failed, and analysis error statuses are properly distinguished.
- Missing data is recognized as missing, never treated as zero or a passing result.

### Step 3: Add Context

Consult people who know the code area to learn:

- Which features use this code and who can trigger it?
- What data passes through the component and is it sensitive?
- Does the component have contracts with other services or teams?
- Why does this area change frequently?
- Are there related incidents or regression bugs?
- Does the current design have constraints requiring extra caution when modifying?

Context should be documented concisely and tied to specific findings or issues so others can review it.

### Step 4: Assess Impact and Risk

Combine likelihood with consequences if an issue materializes. Consider security, data correctness, service availability, user experience, operational costs, and blast radius.

A high-severity finding may need reachability verification. A low-severity code smell in a flow edited weekly and prone to regressions may merit priority improvement. Conversely, an anomalous metric in auto-generated code may have little relevance to the maintainability of team-owned code.

### Step 5: Choose Action

Depending on evidence, the team may:

- Fix a bug or vulnerability immediately.
- Add tests for untested branches or edge cases.
- Refactor code where complexity or duplication drives up change costs.
- Log technical debt and schedule remediation by priority.
- Adjust rules or quality profiles if a tool emits unsuitable warnings, after verification.
- Accept time-bounded risk with proper authorization if an immediate fix is unfeasible.

### Step 6: Re-measure and Learn from Outcomes

After fixing, rerun checks on the new revision. Compare metrics, tests, findings, and real-world behavior. Note what improved, what stayed unchanged, and which assumptions need revisiting.

If the same type of finding keeps appearing, the team may need better documentation, review guidelines, rule sets, test templates, or architecture. The feedback loop pays off when lessons are applied to subsequent changes.

## 5. Combining Specific Evidence Sources

Not every issue needs the same dataset. Pick sources relevant to the question being answered.

| Question | Quantitative / Technical Data | Experience Needed |
|---|---|---|
| Does a complex method need splitting? | Complexity, LOC, branch coverage, edit count | Business rules, readability, responsibility boundaries |
| Should duplication be extracted? | Duplicated blocks, locations, change history | Do they share meaning, owner, and reasons to change? |
| Is a low-coverage module risky? | Line/branch coverage, test results, complexity | Which feature the module handles, criticality, and operations |
| Is a security finding critical? | Rule, severity, source-to-sink, scanner result | Who can access it, which data is affected, real controls |
| Why does a module cause frequent incidents? | Incidents, change frequency, failure rate, logs | Architecture history, dependencies, deployment, and operations |
| Is a large PR hard to review? | Diff size, file count, module count, review time | Relatedness of changes and reason for bundling them |

Do not collect every metric for every decision. Excessive data untied to a question creates noise and slows down triage.

## 6. Example 1: High Complexity in a Payment Flow

An analyzer flags a payment-processing method for high cyclomatic complexity. The dashboard also shows many branches and low branch coverage. Looking only at metrics, the team might decide to split the function immediately. However, context is needed.

Operations notes that the method handles transaction states from an external payment gateway; some states occur only on timeouts or delayed callbacks. The code owner confirms these branches prevent double-recording payments. Git history shows the method is often edited after integration incidents.

Combining evidence:

1. High complexity and low branch coverage show the flow has many untested paths.
2. Incidents and Git history show this is an area with real operational risk.
3. Domain knowledge identifies delayed callbacks and duplicate handling as critical scenarios.
4. The team prioritizes adding tests for timeout states, duplicate callbacks, and event ordering; afterward, they separate state verification where responsibility boundaries are clear.
5. CI confirms new tests, branch coverage, and regression checks pass on the new revision.

Improvement decisions are grounded in both metrics and operational risk, rather than just lowering complexity to make reports look clean.

## 7. Example 2: Duplication Between Two Business Modules

An analyzer flags two similar blocks in the order management module and warranty management module. Both share the same structure checking dates and statuses.

A reviewer inspects the content and finds one block checks return-eligibility deadlines while the other checks warranty periods. Syntax matches, yet rule sources, date calculations, and business owners differ. PR history also shows the two policies routinely change independently.

The team decides to keep the two code blocks independent while documenting the rationale in the review. If a truly generic technical primitive exists—such as a date-comparison helper containing no business policy—the team can share that primitive. The duplication finding is handled by context instead of blindly merging entire blocks.

## 8. Example 3: Low Coverage in a Legacy Module

A dashboard shows an old module has low overall line coverage. This module handles several critical background jobs yet rarely changes. Some members assume the module is stable because incidents have been rare.

The team cross-checks the data:

- Low coverage shows many lines remain unexecuted in current tests.
- Git history shows infrequent changes, yet each change tends to affect multiple components.
- Incident history records a data-processing error when a job restarted after interruption.
- Operators explain jobs can be manually retried after failures.

The team does not need to write tests for every line at once. They prioritize tests for retry paths, duplicate-data handling, and error recovery; then add tests for modified parts in subsequent PRs. The quality gate enforces new-code coverage and prevents overall trend degradation, while the backlog tracks remaining legacy gaps.

This example shows how operational experience can reorder the priority of a low metric. A rarely changing area can still carry high risk if failure impact is large.

## 9. Turning Team Knowledge into Technical Debt Records

When an issue cannot be resolved inside the current PR, log it in the backlog or technical debt register. Records preserve context so decisions do not depend on one individual's memory.

A record should include:

| Field | Content |
|---|---|
| ID and title | Short identifier, issue description |
| Component | Related module, service, file, or business flow |
| Tool evidence | Finding ID, metrics, commit, quality report, or CI run |
| Team context | History, constraints, incidents, and actual usage |
| Impact | Effect on users, data, security, or operations |
| Likelihood | Conditions and frequency under which the issue may trigger |
| Handling direction | Fix bug, refactor, add tests, change rule, or accept risk |
| Owner | Responsible person or team |
| Estimate | Work scope and required dependencies |
| Priority | Priority level with rationale |
| Review date | Re-evaluation timing or exception expiration |
| Completion criteria | Evidence demonstrating the issue is resolved |

Illustrative record example:

```yaml
technical_debt:
  id: TD-042
  title: "Add recovery tests for background sync job"
  component: background-sync
  evidence:
    - "coverage: low branch coverage in retry handler"
    - "incident: job rerun created duplicate records"
    - "git: handler frequently edited during bug fixes"
  context: "Job can be manually retried by operators after a timeout."
  impact: "Risk of synced data inconsistency."
  action: "Add regression tests and clarify idempotency mechanism."
  owner: data-platform-team
  priority: high
  done_when:
    - "Tests cover retries and duplicate delivery"
    - "CI confirms regression suite passes"
```

This is a structural example, not a mandatory schema. Do not put tokens, personal data, or confidential content into the technical debt register; use reference IDs pointing to controlled evidence stores when needed.

## 10. Prioritizing Technical Debt with Data and Judgment

Not all technical debt shares the same priority. Assess along these dimensions:

- **Impact:** consequences if the issue occurs.
- **Likelihood:** probability of occurrence or recurrence.
- **Exposure:** degree to which the component is exposed or reachable.
- **Change frequency:** how often the area is modified.
- **Repair cost:** effort and risk required to fix.
- **Business criticality:** importance of the function to users and the organization.

A simple qualitative model can use a likelihood-versus-impact matrix:

| Likelihood / Impact | Low | Medium | High |
|---|---|---|---|
| Low | Monitor | Schedule | Prioritize in near cycle |
| Medium | Schedule | Medium priority | High priority |
| High | Medium priority | High priority | Handle early per risk process |

This is a discussion aid, not an exact calculation. Security vulnerabilities, data issues, or compliance obligations may require dedicated prioritization workflows. Fix cost must also be weighed: a large refactor can be broken into small steps to lower risk while still making progress.

Team experience explains why an area matters or is hard to edit; data checks how frequently it happens and its blast radius. Both should appear in prioritization rationale.

## 11. Embedding Evidence Synthesis into Commits, PRs, and CI

### At Commit Time

Developers run quick checks, read findings, and spot new issues. When encountering an area with a history of defects or special dependencies, they note context in the commit/PR description or link to a technical issue.

### When Opening or Updating a PR

Reviewers compare findings against the diff, business requirements, tests, and change history. Code owners supply knowledge of component architecture and risk. If a metric is disputed, the team checks definitions, baselines, and tool versions before concluding.

### In CI

CI produces reproducible evidence: build/test results, coverage, analyzer findings, duplication, complexity, and quality gate statuses. Results must map to the exact commit SHA and configuration used.

CI cannot replace team judgment. For findings needing context, PRs should link to reports and review workflows so responsible owners record conclusions. Mandatory conditions can be enforced via quality gates; architectural decisions or risk acceptances require proper approval workflows.

### After Merging

Monitor whether improvements reduce incidents, curb recurring bugs, ease PR reviews, or shift metrics in the expected direction. If outcomes diverge from expectations, revisit assumptions and implementation.

## 12. Mistakes When Combining Data and Experience

| Mistake | Consequence | How to Fix |
|---|---|---|
| Trusting metrics without checking definitions | Compares mismatched scopes or indicator types | Check tool, version, baseline, and denominator |
| Ignoring findings because “never seen a bug” | Misses untriggered latent risks | Verify conditions, exposure, and impact |
| Using personal experience as final verdict | Decisions hard to verify and prone to bias | Record examples, logs, incidents, and assumptions |
| Prioritizing only easy-to-fix findings | High-risk issues persist | Prioritize by impact, likelihood, and obligations |
| Optimizing a single metric in isolation | Cosmetic changes without quality gains | Evaluate alongside tests, architecture, and operations |
| Failing to record context | Team loses knowledge when owners leave | Maintain decision records and a technical debt register |
| Not re-measuring after improvement | Unknown whether actions worked | Set completion criteria and compare post-fix results |

## 13. Checklist for Combining Data and Experience

- [ ] Findings and metrics match the exact project, branch, commit, and baseline.
- [ ] Analyzer version, quality profile, and scan scope are recorded.
- [ ] Missing data, analysis errors, and true zero results are distinguished.
- [ ] Git history, incidents, or related changes are checked when needed.
- [ ] Code owners or operators are consulted for critical context.
- [ ] Assumptions and observations are converted into verifiable evidence.
- [ ] Impact, likelihood, exposure, and fix cost are evaluated.
- [ ] Priority decisions have clear rationale and an owner.
- [ ] Unaddressed technical debt is logged with completion criteria.
- [ ] Post-fix tests/analyzers rerun and verify results on the new revision.
- [ ] Team reviews effectiveness and updates rules, guidelines, or practices as needed.

## Conclusion

Finding data and metrics reveal what signals exist in code, how it changes, and what checks observed. Team experience adds business, architectural, historical, and operational context to understand how much those signals matter. By verifying data, adding context, assessing impact, prioritizing with rationale, and re-measuring after improvements, teams manage technical debt more substantively. This feedback loop grounds decisions in commits, PRs, and CI on both reproducible evidence and the expertise of the people responsible for the system.
