# Prioritizing by Risk, Exploitability, and Blast Radius

A continuous code quality inspection system can generate many findings after each commit or pull request (PR): potential bugs, code smells, complex functions, duplicated code blocks, vulnerable dependencies, and architectural boundary violations. Not every finding needs to be addressed at once. Teams must prioritize based on **actual risk**, considering the likelihood an issue occurs or is exploited, the consequences if it happens, and the scope of affected components.

A finding with high rule severity is not necessarily the highest risk in the current system. Conversely, a medium-severity alert can still warrant high priority if it sits on a sensitive data flow, can be triggered externally, or affects multiple services. Therefore, combine tool classification with evidence on exploitability, exposure level, business impact, and blast radius. The final decision needs rationale, an accountable owner, and an audit trail for later review.

## 1. Distinguishing Severity, Exploitability, and Risk

These three concepts are related but not synonymous:

- **Severity** describes the consequence or seriousness level assigned by a rule or classification system to an issue type. This is usually an attribute supplied by the scanner, rule, or policy.
- **Exploitability** describes how readily an actor can take advantage of an issue under real conditions. Examine entry points, required privileges, preconditions, reachability, and existing safeguards.
- **Risk** combines likelihood of occurrence or exploitation with consequence in a specific context. Risk also depends on blast radius, exposure level, and the value of affected assets or processes.

For example, a dependency scanner might assign high severity to a vulnerability in a library. If the application never calls the affected code and that component cannot be activated under the current configuration, exploitability may be lower than when the library is used directly on a path handling untrusted input. Even so, the conclusion must rest on the dependency tree, execution path, configuration, and vulnerability details; you cannot merely declare "unused" based on the package name alone.

For a code smell, there is no security exploitation in the usual sense. Teams can assess the **likelihood of bugs emerging** or **likelihood of causing an incident**, alongside the impact if that logic fails. Thus, do not mechanically apply a security exploitability scale to every finding type.

| Attribute | Question to answer | Common evidence sources |
|---|---|---|
| Severity | If triggered, what level of consequence does the classification assign? | Rule metadata, scanner, classification policy |
| Exploitability | How can the issue be triggered, from where, and with what privileges? | Data flow, config, dependency path, tests, threat model |
| Likelihood | How frequently are the failure or exploitation conditions likely to occur? | Input frequency, incident history, operating conditions, exposure |
| Impact | Which data, services, users, or processes are affected? | Data classification, architecture, business flows, operational requirements |
| Scope / blast radius | Is the issue confined to one function or does it span multiple modules/services? | Dependency graph, architecture, consumer list, and deployment topology |
| Confidence | Is evidence strong enough to confirm the finding? | Rule reliability, reproduction, review, and source artifacts |

Confidence also differs from severity. An alert with severe potential consequences but weak evidence needs rapid verification; do not downgrade severity just because it has not been reproduced yet. Conversely, a high-confidence finding with minor impact can be ranked behind more serious risks.

## 2. Assessing Exploitability

For findings related to security or dependency vulnerabilities, determine whether the issue can be triggered given how the system uses the component. Assessment must not stop at the CVSS score or severity displayed by the scanner.

### Factors to check

- **Attack vector:** can the issue be triggered over the network, external requests, user-uploaded files, queue messages, internal jobs, or only administrative actions?
- **Required privileges:** does the actor need an account, special role, write access, or prior host access?
- **Preconditions:** is the affected feature enabled, does configuration exercise the relevant code path, and can input reach the vulnerable point?
- **Reachability:** is the affected package or function actually on the application's execution path? Direct or transitive dependency? Does another version override the dependency?
- **Safeguards:** do authentication, authorization, input validation, sandboxing, network segmentation, or mitigating configs change exploitability?
- **Exploitation status:** is there evidence of active exploitation, public exploit code, or advisories from trusted sources? This information can change over time.

No single factor suffices to draw a conclusion. For example, not calling a package directly in application code does not prove a framework or plugin cannot invoke it indirectly. Inspect the dependency tree, framework-used APIs, runtime config, and reachability analyzer evidence if available.

### Triggerability in logic bugs

For non-security defects, ask:

- What conditions trigger the failure: empty data, high volume, timeouts, concurrency, or rare operations?
- Do those conditions occur during normal operation?
- Do existing tests cover the condition and verify the right outcome?
- Can the failure self-recover, or does it corrupt data, drop transactions, or halt service?
- Can it be reproduced via a test or minimal reproduction?

For example, a missing null-handling branch in a public API is far more likely to be triggered frequently than a branch appearing only on invalid internal migration data. Both must be assessed against input contracts and consequences rather than line counts or default severities alone.

## 3. Assessing Impact and Blast Radius

Impact describes what happens if a finding becomes an incident or is exploited. Scope, or blast radius, describes how many components, datasets, users, or processes can be affected.

### Impact dimensions

1. **Security and privacy:** unauthorized access, data exposure, data tampering, or access-control bypass.
2. **Data correctness:** miscalculated fees, wrong state updates, lost records, duplicate transaction processing, or corrupted related data.
3. **Availability:** service outages, elevated error rates, abnormal resource consumption, or slowdowns on critical flows.
4. **Business and customers:** impacts on payments, login, order processing, reporting, or user experience.
5. **Compliance and contracts:** violations of retention rules, privacy mandates, software licenses, or SLAs.
6. **Maintainability:** making small changes hard, increasing regression probability, or forcing simultaneous edits across many modules.

### Determining blast radius

To determine blast radius, consider:

- Is the finding in a single function, one module, one service, or a shared library?
- How many consumers call the API or use the affected package?
- Does the component execute on every request or only in a periodic job?
- How many environments or versions deploy this component?
- Can the error propagate to downstream data or dependent services?
- Are there containment mechanisms like transactions, retry policies, circuit breakers, or feature flags?

A bug in a shared library can affect multiple services even if only one line is flagged. A high-complexity function in a rarely used internal tool may have a smaller blast radius, though it still belongs in the maintenance backlog. Code scope and impact scope are two different concepts.

## 4. Estimating Risk in Context

A simple model can represent risk as:

\[
\text{Risk} \approx \text{Likelihood} \times \text{Impact}
\]

Here, likelihood reflects failure probability or exploitability under real conditions; impact reflects consequences. This is a mental model for relative comparison, not an exact formula unless inputs use calibrated scales.

Teams can use a qualitative matrix to assist categorization:

| Likelihood / Impact | Low | Medium | High |
|---|---|---|---|
| Low | Low | Low to medium | Medium |
| Medium | Low to medium | Medium | High |
| High | Medium | High | Very high |

This matrix is only an example. Organizations must define criteria for each level and how levels translate into actions. For instance, "high likelihood" may rest on a public entry point, common triggering conditions, or incident history; "high impact" may rest on losing critical data, disrupting core business flows, or affecting many customers.

Do not fabricate false precision by multiplying arbitrary labels like 1, 2, 3 without calibration guidance. If using numeric scores, publish the scale, data sources, weights, missing-data handling, and approval authority. Keep the underlying attributes so reviewers understand why a finding was ranked as it was.

### When is urgent priority required?

A finding generally requires elevation to high priority when reliable evidence shows severe consequences, practical triggerability, wide blast radius, or active exploitation. These signals must be evaluated under the organization's response process. Do not wait until every metadata field is populated if current evidence already indicates urgent risk; simultaneously record what is confirmed and what remains under investigation.

## 5. Classifying Findings by Issue Type

Classifying by finding type helps pick the right verification method and owner. Common groups include:

| Finding group | Examples | Evidence to inspect | How to assess priority |
|---|---|---|---|
| Bug / correctness | Null dereference, wrong condition, exception-handling defect | Data flow, tests, reproduction, boundary conditions | Reproducibility, data and service consequences |
| Security issue | Injection, missing access control, information disclosure | Entry point, data flow, required privileges, config, and data scope | Exploitability, data sensitivity, and exposure level |
| Dependency vulnerability | Package with affected version | Dependency tree, version, reachability, patch availability | Usage of vulnerable component and exploitation conditions |
| Reliability / performance | Resource leak, unbounded retries, expensive query | Runtime metrics, logs, load, resource lifecycle | Frequency, disruption potential, and service scope |
| Architecture violation | Wrong dependency direction, cyclic dependency, internal access | Dependency graph, interfaces, consumers, architectural rules | Change propagation and multi-module impact |
| Maintainability | High complexity, duplication, code smell | Code location, change history, tests, metric distribution | Churn rate, regression likelihood, and maintenance cost |
| Style / convention | Formatting, variable naming, unused imports | Rules, formatter, applicability scope | Usually automated or batched with edits; elevate if violating a critical convention |

A single finding can span multiple groups. For instance, improper exception handling is both a bug and a reliability concern; a dependency vulnerability can affect both security and availability. Multiple labels can be attached, but assign one primary owner and one consolidated priority to avoid overlapping handling by two teams.

## 6. Separating Priority from Scanner-Assigned Severity

Scanner severity is important input, yet priority is the team's operational decision. Priority answers: **when should we handle this relative to other findings?**

When determining priority, combine:

- Severity and finding type supplied by the rule/tool.
- Exploitability or likelihood of failure occurring.
- Impact and blast radius.
- Confidence of the evidence.
- Whether the finding belongs to new PR code or already existed in the baseline.
- Whether temporary mitigations exist.
- Fix cost, deployment dependencies, and risk of delay.

For example, two findings with the same high severity:

- Finding A is in a dependency used on a public endpoint, receives untrusted data in the affected component, and has a patch available.
- Finding B is in an internal tool not deployed to production, has no external entry point, and runs only in a restricted workflow.

Finding A may need higher priority because actual reachability and impact are greater. Still, verify assumptions about environment, usage, and version before concluding. Never downgrade B permanently just because it is rarely used today; deployment status can change.

An illustrative priority scale:

| Priority | Interpretation | Reference action |
|---|---|---|
| P0 – Urgent | Evidence of severe active risk or major potential impact requiring immediate handling | Trigger incident/risk workflow; notify owner and decision-makers per policy |
| P1 – High | Significant exploitability or defect likelihood, major impact, or critical-flow effect | Prioritize fixing before release or per policy SLA |
| P2 – Medium | Real risk with bounded triggering conditions or impact | Schedule in near-term plan, assign owner, and track |
| P3 – Low | Minor impact, low likelihood, or primarily maintenance cost | Handle alongside related work or in improvement backlog |

Exact level names and timelines must follow organizational policy. The table illustrates phrasing and does not set a universal SLA for every team.

## 7. Prioritizing New-Code Findings vs. Legacy Findings

New findings introduced by a PR deserve attention because the team has change context and can fix them before merge. For legacy findings, teams need to reassess current risk and prioritize by impact, churn rate, exposure, and maintenance cost.

### New findings in a PR

- Confirm the finding was genuinely introduced by the current diff.
- Inspect location, rule, severity, and original evidence.
- Evaluate whether it affects changed business flows or components.
- Prioritize fixing within the PR if the finding carries meaningful risk and fix scope is reasonable.
- If an exception is needed, record approver, rationale, mitigations, and review deadline.

### Pre-existing findings

- Confirm the finding still exists in the current commit; it may have been fixed while the scanner is stale or fingerprints changed.
- Determine deployment scope and current risk; never assume old findings are low risk.
- Prioritize high-churn areas, critical paths, or areas with incident history.
- Create an owned backlog item with completion criteria; consider fixing when a subsequent PR touches that area.

A baseline helps separate PR accountability, not excuse leaving vulnerabilities or critical defects in legacy code. When an urgent risk is discovered, handle it according to risk level even if the finding is not in new code.

## 8. Distinguishing False Positives from Risk Acceptance

These two decisions carry different meanings:

- **False positive:** the finding does not reflect an issue in the verified context—for instance, guarantees prevent the flagged path from executing. Requires technical evidence, rule ID, verifier, and narrow suppression scope if needed.
- **Risk accepted:** the issue is real or cannot be ruled out, yet the organization decides to temporarily accept the risk based on impact, mitigations, and business rationale. Requires an authorized approver, owner, expiration date, and re-evaluation conditions.

Do not mark false positive just because a finding is hard to fix or you want to avoid a gate blocking a PR. Nor use risk accepted to hide an uninvestigated finding. If data is missing, keep it in a needs-verification status and gather more details.

An exception record might look like:

```yaml
risk_decision:
  finding_id: finding-123
  classification: risk_accepted
  priority: P2
  rationale: "Affected feature is gated behind a feature flag; dependency replacement plan has been created."
  impact: "Limited impact on one internal flow."
  mitigations:
    - "Keep feature flag disabled in production."
    - "Monitor related runtime alerts."
  owner: team-payments
  approved_by: service-owner
  review_by: "2026-07-15"
```

This is an illustrative structure. Approval details, deadlines, and risk-acceptance authority must follow internal policy. Upon expiration, exceptions must be reviewed; never auto-renew merely because the finding still exists.

## 9. Connecting Classification to Rules, Quality Profiles, and Quality Gates

A **Rule** detects a condition or issue pattern. A **Quality profile** selects rules, parameters, and classification levels for a language or scope. A **Quality gate** applies agreed conditions to analysis results to decide PR or check status.

To support risk-based prioritization:

- Rules need descriptions, finding types, default severities, triggering conditions, and verification guidance.
- Profiles must remain consistent between local environments and CI; rule or severity changes must be versioned.
- Gates should block verifiable mandatory conditions, such as new findings in defined severe categories or core architectural violations.
- Context-dependent judgments like reachability, business impact, or risk acceptance may require owner review rather than deriving automatically from severity.
- Gate results must store each condition, value, scope, configuration version, and pass/fail/not-evaluated reason.

Do not build a gate solely around total issue counts or a composite severity score. Two PRs with the same finding count can carry vastly different risks. Gate conditions should specify which finding types, new-code scopes, severities, or risk attributes are enforced.

## 10. Finding Prioritization and Handling Workflow

A workflow can follow these steps:

```mermaid
flowchart TD
    A[Finding from scanner or review] --> B[Confirm commit, rule, and evidence source]
    B --> C{Sufficient data to evaluate?}
    C -- No --> D[Add report, context, or reproduction]
    D --> B
    C -- Yes --> E[Assess likelihood / exploitability]
    E --> F[Assess impact and blast radius]
    F --> G[Cross-check severity, confidence, and baseline]
    G --> H[Select priority and owner]
    H --> I{Blocking risk present?}
    I -- Yes --> J[Fix or apply approved exception process]
    I -- No --> K[Schedule and monitor]
    J --> L[Re-run checks and store evidence]
    K --> M[Review on schedule / when context changes]
    L --> N[Update finding status]
    M --> N
```

For each finding, store at a minimum:

1. Finding ID, rule ID, issue type, and description.
2. Commit SHA, PR, file/location, baseline, and inspection run.
3. Tool-supplied severity, confidence if present, and scanner/profile version.
4. Evidence of exploitability or failure conditions.
5. Impact, blast radius, and affected components/data.
6. Priority, owner, status, and remediation deadline.
7. False positive or risk accepted decision, rationale, and approver if applicable.
8. Post-fix verification results and link to the new run.

## 11. Practical Example: Prioritizing Alerts in a Payment PR

A PR adds payment functionality and CI generates three findings:

| Finding | Initial data | Context-based evaluation |
|---|---|---|
| A – API error handling | Scanner warns error return from payment provider may be ignored | Endpoint is called on the primary payment flow; swallowing errors could show wrong status. Verify with tests and prioritize high if path is confirmed. |
| B – Dependency vulnerability | Dependency scanner flags HTTP library in affected version range | Check dependency tree, reachability, whether the endpoint receives untrusted input, and patch status. If vulnerable code is called on a public flow, exploitability and impact rise. |
| C – Complexity | Rule flags receipt-formatting function exceeding complexity threshold | Function runs in an internal job, handles no permissions or sensitive data; complexity raises maintenance cost but can be scheduled if current reliability is unaffected. |

The team does not sort merely by default severity. They verify finding A with tests to see if errors corrupt transaction state; analyze finding B using the dependency graph and library usage; examine finding C alongside churn history and regression risk. Then the owner sets fix order, documents rationale, and updates the PR. If a finding must be temporarily accepted, a time-bound exception with mitigations is saved with the check results.

After fixes, CI re-runs on the new commit. Resolved findings must be confirmed by fresh analysis results; do not close merely because a developer marks it done. If the scanner still alerts due to fingerprint or configuration differences, investigate the discrepancy and store evidence before updating status.

## 12. Monitoring and Calibrating Prioritization

Prioritization is not a one-time decision. Risk can shift when a service is exposed externally, dependencies are upgraded, new data is classified sensitive, or architecture moves to another deployment model.

Teams should track:

- Time from detection to confirmation, fix, and finding closure.
- Count of open P0/P1/P2/P3 findings and age of each finding.
- New findings on new code vs. pre-existing findings from baseline.
- False-positive rate and false-alarm causes by rule/profile.
- Count of active, overdue, and renewed exceptions.
- Findings reappearing after closure.
- Incidents or regressions linked to previously deprioritized findings.

If a rule generates excessive false positives, review its configuration, scope, or interpretation. If severe defects slip past checks, review profiles, tests, input data, and missing verification steps. If exceptions repeatedly expire overdue, review approval authority and capacity to execute remediation.

Do not use closed-finding count as the sole measure of effectiveness. Closing many low-level findings while major risks remain can make dashboards look cleaner without improving safety or reliability. Combine finding age, risk level, evidence quality, and operational outcomes.

## 13. Practical Principles

- Use tool severity as input; set priority based on likelihood/exploitability, impact, and blast radius.
- Check attack vectors, required privileges, preconditions, and reachability before concluding exploitability.
- Assess impacts on data, security, availability, business operations, and maintainability.
- Separate confidence from severity; clearly document what is verified and what remains uncertain.
- Prioritize new PR findings when risk is significant, while maintaining an owned backlog for legacy findings.
- Distinguish false positives from risk accepted; both require rationale and proper audit trails.
- Design quality gates around specific conditions and verifiable evidence, not total alert counts alone.
- Revisit priorities when deployment context, dependencies, data, or blast radius change.

When teams prioritize findings using evidence on exploitability, impact, and blast radius, CI becomes a grounded decision-support system. Teams can tackle threats to data, services, and business flows first while managing remaining technical debt under clear, traceable plans.
