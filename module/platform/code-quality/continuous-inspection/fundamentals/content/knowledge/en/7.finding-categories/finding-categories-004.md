# Distinguishing Automated Alerts from Confirmed Defects

A code analysis tool can flag a suspicious location, yet that alert does not automatically become a confirmed defect. The tool applies rules to the source code and provided data; the result is a signal that must be verified in real context. Some alerts reflect clear defects, some require specialist assessment, some do not apply, and some issues only appear during test execution or operation.

Accurately distinguishing finding categories helps teams prioritize work, avoid unnecessary code edits, and avoid missing critical risks. In a continuous inspection process, findings must be classified by the nature of the issue, verified with evidence, assessed for impact, and recorded with a resolution decision. Reducing alert counts is not a standalone goal; the goal is to understand and address real risks.

## Automated Alerts Are Signals, Not Verdicts

Rules usually search for a syntactic pattern, data flow, or structure prone to failure. When a pattern matches, the scanner creates a finding with a location, rule, category, severity, and sometimes data-flow details or remediation guidance.

A finding can be syntactically accurate yet cause no issue in its specific context. For example, a rule detects a potentially null variable, while the caller's contract guarantees the value was checked in an earlier layer. Conversely, a business-logic defect may not match any rule at all and only be discovered through tests, reviews, or operational feedback.

Distinguish three concepts:

- **Finding / alert:** a tool or reviewer has pointed out a sign needing inspection.
- **Confirmed defect:** there is evidence that the software's behavior or properties fail to meet agreed requirements, contracts, or standards.
- **Risk:** likelihood combined with impact if the issue is exploited or triggering conditions arise. An alert may indicate a latent risk before any defect is observed.

Therefore, do not call every finding a bug. Nor should a finding be dismissed simply because it cannot be reproduced immediately; some security vulnerabilities or rare conditions require data-flow and contextual analysis to verify.

## Common Finding Categories

Naming and classification may vary across tools, though the categories below are widespread in code quality analysis.

| Category | Meaning | Example | How to verify |
|---|---|---|---|
| **Bug** | Indicator that may cause incorrect program execution or unexpected behavior. | Wrong conditional branch, null dereference, unreleased resource. | Read control and data flow, check contracts, write a reproduction test, or prove the path is reachable. |
| **Vulnerability** | Exploitable security weakness affecting data, access control, or the system. | String-concatenated query from untrusted input, missing permission check, unsafe secret handling. | Trace data source to sink, identify trust boundaries, exploitation conditions, and safeguards. |
| **Code smell** | Sign of code that is hard to understand, hard to change, or prone to future bugs. | Overly complex function, duplicated logic, class with too many responsibilities. | Evaluate maintenance impact, change frequency, test difficulty, and refactoring benefit. |
| **Security hotspot** | Security-sensitive location needing human review to determine whether a vulnerability exists. | Code handling paths, cryptography, authentication, authorization, or input data. | Inspect actual usage, configuration, and defenses; clearly conclude whether risk exists or controls suffice. |
| **Test failure** | A test failed to meet expected results in a specific run. | Wrong assertion, unexpected exception, integration test unable to reach a service. | Distinguish product defect, test bug, test data, and environment failure; re-run under controlled conditions. |
| **CI / infrastructure failure** | A pipeline step failed to complete due to configuration or infrastructure. | Runner out of resources, dependency registry unreachable, expired token. | Inspect logs, dependent services, runner, and config; do not assume a source-code defect by default. |

### Bugs and vulnerabilities

Bugs focus on behavioral correctness. A defect can produce wrong calculations, incomplete data processing, crashes, or API contract violations. Severity of impact depends on triggering conditions and consequences for users or systems.

Vulnerabilities focus on the ability of an external actor or condition to exploit a weakness. Not every bug is a security vulnerability; not every vulnerability manifests as a failure in regular tests. When verifying, inspect whether the data source is trustworthy, what transformations the data undergoes, whether the usage point has proper controls, and who can influence that flow.

### Code smells and security hotspots

A code smell is typically a maintainability or design issue. It can increase the probability of future bugs but is not necessarily an active defect. A long function may still be correct and stable; refactoring should only happen when comprehension, testability, or changeability gains outweigh the cost and risk.

A security hotspot is a reminder to inspect a sensitive area of code. The tool has not concluded a vulnerability exists. For instance, a decryption function needs inspection, yet if data is always authenticated and keys are managed properly, the hotspot can be evaluated as protected. Conclusions must rely on actual implementation and evidence, not merely the rule name.

## Reading a Finding's Details

When opening an alert, examine all information provided by the tool instead of reading only the title:

- **Rule ID and description:** which rule triggered, what issue pattern it searches for, and what the rule's limitations are.
- **Location:** repository, file, line, and related code region. The flagged line may be only the detection site while the root cause lies elsewhere.
- **Issue type:** bug, vulnerability, code smell, hotspot, or tool-specific category.
- **Severity:** seriousness level under the tool's classification system.
- **Effort / remediation estimate:** estimated fix effort if supplied by the tool; this is an estimate, not a time commitment.
- **Confidence or evidence:** certainty level, data flow, source and sink locations, or rule-provided evidence.
- **Status and history:** new or existing finding, already confirmed, fixed, accepted, or awaiting review.
- **Code revision:** commit SHA and corresponding PR to ensure the finding belongs to the right snapshot.

Tool-assigned severity is useful input but requires context verification. An alert in an internal library unreachable from outside may have lower exploitability than a similar alert on a public endpoint. Conversely, a small bug in authentication or payment processing can have major impact.

## Severity Differs from Priority

Two concepts often confused:

- **Severity:** consequence if the issue occurs or is exploited. It usually reflects impact on confidentiality, integrity, availability, data, or product behavior.
- **Priority:** the order in which the team decides to act based on risk, timing, scope, release commitments, and capacity.

A high-severity finding often needs high priority, yet priority still depends on context. For instance, an Internet-exploitable vulnerability in a sensitive-data flow requires urgent action. A low-severity code smell in a rarely changed module can be scheduled later. A medium-severity finding in an upcoming release change may be prioritized immediately to avoid adding technical debt.

Teams can use a simple matrix to guide decisions:

| Impact level | Likelihood / triggering conditions | Common priority guidance |
|---|---|---|
| Very high | Can occur in live flows or has a clear exploitation path | Handle urgently; consider blocking merge/release. |
| High | Triggering conditions are achievable with significant impact | Prioritize in current PR or schedule nearest fix. |
| Medium | Limited conditions or localized impact | Fix within appropriate scope, track, and assign an owner. |
| Low | Small likelihood or impact, primarily affecting maintainability | Group into backlog or address when touching the related area. |

This is a discussion guide, not a universal severity scale for all organizations. Teams must define product-specific criteria and adhere to existing incident response and security workflows.

## Alert Verification Workflow

A solid triage workflow turns alerts into auditable decisions.

1. **Confirm the exact revision:** check project, branch, commit SHA, file, and line. If the alert comes from an old report, run or open results for the current commit.
2. **Understand the rule:** read the description, triggering conditions, examples, and targeted issue type. Do not rely only on the title or severity.
3. **Read the context:** inspect neighboring lines, callers, input data, configuration, and safeguards before/after the flagged site.
4. **Check likelihood:** determine what conditions execute that path, who controls the data, and whether any branch prevents the issue.
5. **Seek independent evidence:** use tests, logs, data-flow tracing, requirement docs, Git history, or review by an appropriate specialist.
6. **Assess impact and scope:** identify potentially affected data, users, services, and environments; check whether the finding is in new or legacy code.
7. **Record the conclusion:** confirm defect, determine false positive, mark hotspot reviewed, accept risk with approval, or move to awaiting more evidence.
8. **Verify after remediation:** re-run tests and analysis on the new commit; check that the issue is resolved without introducing other defects.

Not every finding must be reproduced with a test. A defect can be proven through control-flow or contract analysis; a vulnerability can be confirmed via data flow and trust boundaries. Conversely, a failing-to-reproduce test does not by itself prove an alert is a false positive, especially when conditions are rare or configuration-dependent.

## Distinguishing False Positive, Accepted Risk, and Won't Fix

Resolution statuses must have clear meanings. Exact labels depend on the tool, but usage should stay consistent:

| Decision | When to use | Required evidence or approval |
|---|---|---|
| **Confirmed** | Evidence shows the finding reflects a real issue. | Description of triggering conditions, impact, and remediation plan. |
| **False positive** | Rule flags an issue, yet context proves the condition cannot occur or does not apply. | Concrete technical rationale, checked locations, and evidence of safeguards or path constraints. |
| **Accepted risk** | Issue is real or cannot yet be eliminated, but the organization decides to temporarily accept it. | Risk assessment, scope, authorized approver, mitigations, and review deadline. |
| **Won't fix** | Team has valid justification not to fix the finding, e.g., code slated for removal or fix cost/risk outweighs benefit. | Rationale, accountable owner, and impact assessment; security risks must follow exception policy. |
| **Fixed** | Code has been changed to resolve the issue. | Fix commit, tests, or analysis confirming on the new revision. |
| **Deferred** | Issue is confirmed but moved to a later date. | Ticket, owner, priority, and re-evaluation milestone. |

False positive does not mean "do not want to fix." If an issue is real but accepted for business reasons, record accepted risk or an equivalent status. Misusing statuses distorts reports, obscures risks, and prevents future readers from understanding prior decisions.

When accepting risk, exceptions should be narrow in scope and reviewable. Never disable an entire rule just because one specific finding does not apply. If a rule generates many false positives, the Quality Profile maintainer should review configuration or refine the rule under a controlled process.

## Example: Null Alert in Order Processing

Suppose a scanner flags `order.getCustomer().getEmail()` for a possible null dereference. Before concluding, the reviewer must check:

- Can `order` be null at the call site?
- Can `getCustomer()` return null according to the data contract?
- Does any validation run before calling this function?
- Is that validation applied to every call path or only one endpoint?
- Could data be restored from a legacy database or message queue in an incomplete state?

If a valid call path can supply an order without a customer, the finding is a well-founded potential bug. The team can confirm the expected business contract, add proper handling, and write tests for the missing-customer case. If all call paths are protected by mandatory validation, typed constraints, or reliable invariants, the team can evaluate the alert as a false positive and record explicit evidence.

If the scanner only flags the call site while the actual cause lies where `order` is created, do not merely add a null check operator to silence the alert. The fix must reflect the business contract: reject invalid data, return an appropriate result, or handle missing customers as required. Then re-test and re-analyze to confirm behavior.

## Example: Security Hotspot in a Data Query

Suppose a hotspot appears at a query statement using an input value. The reviewer must determine whether that value can be user-controlled and how the query is constructed.

- If input is concatenated directly into the SQL string without parameterization or proper controls, it may be a vulnerability needing a fix.
- If the statement uses a parameterized query, parameters are bound correctly, and dynamic table/column names are restricted via an allowlist, the hotspot can be evaluated as protected.
- If only part of the data is cleaned, inspect all paths and all usage points; calling a function named `sanitize` does not by itself prove the data is safe.

The conclusion should document the data source, parameter passing method, safeguards, and inspected scope. If evidence is lacking or security expertise is needed, keep it awaiting verification and route to an accountable person. Do not mark false positive merely because current tests have not reproduced it.

## When Is a Test Failure a Product Defect?

A test failure is evidence that one test run did not pass, but the root cause can belong to several categories:

- **Code regression:** the change causes behavior to no longer satisfy assertions or contracts. This is usually a product defect needing a fix.
- **Wrong or outdated test:** assertions no longer match updated requirements, invalid fixtures, or tests relying on uncontracted implementation details.
- **Flaky test:** test passes and fails intermittently due to race conditions, timing, execution order, or unstable dependencies. Flaky tests remain a test-quality problem requiring investigation.
- **Test environment:** service, database, network, credentials, or runner unavailable. This can be an infrastructure failure rather than a product code defect.
- **Test data:** input data does not reflect specified conditions or is shared across runs.

To classify, inspect stack traces, logs, run history, repeatability, and environment differences. If a test fails after a change and reproduces on the same commit, check code and assertions. If it only fails when an external service is disrupted, log the infrastructure incident and re-run after recovery. Do not blindly retry indefinitely and treat a green pipeline as proof the defect vanished.

## Coordinating Classification in Pull Requests and CI

A single PR can receive multiple types of feedback at once. Classify each item and route it to the right owner:

| Finding | Primary responsible party | Outcome needed before merge |
|---|---|---|
| New bug in changed code | Author and reviewer | Fix or reasoned resolution decision; test confirming behavior. |
| Vulnerability | Author with security specialist or system owner | Remediation and security verification per process. |
| Code smell | Author and reviewer | Appropriate refactoring, or an owned ticket if deferred. |
| Security hotspot | Appropriately skilled reviewer with code owner | Evidenced conclusion on safeguards or vulnerability needing fix. |
| Test failure | Author, test owner, or CI owner depending on cause | Test passing on final commit; flaky or environment causes logged and addressed. |
| CI infrastructure failure | Pipeline/infrastructure maintainer | Reliable pipeline and checks re-run on the exact commit. |

A Quality Gate can block a PR on configured conditions, such as adding no severe bugs or vulnerabilities, new-code coverage meeting a threshold, or duplication within limits. Reviewers must still read findings outside gate conditions and evaluate context. A passing gate does not prove every alert was reviewed; a failing gate alone does not indicate whether the cause is a product defect or missing analysis data.

## Recording Auditable Decisions

A well-handled finding should leave enough trail for others to understand the decision. Depending on the tool, this may reside in issue status, PR comments, tickets, or risk management systems. Record:

- Rule ID, finding type, severity, and code location.
- Repository, commit SHA, and related PR.
- Scenario or data flow inspected.
- Confirming evidence or rationale for inapplicability.
- Impact, likelihood, and scope of impact.
- Decision: fix, false positive, accepted risk, deferred, or won't fix.
- Exception approver and review date if applicable.
- Test or analysis run used to verify the fix.

Avoid vague notes like "checked", "no impact", or "scanner wrong." State concrete conditions and evidence. For security findings, do not post sensitive data, tokens, or exploit details in public places; use channels and access controls aligned with organizational policy.

## Improving Classification Quality Over Time

If a team frequently encounters the same type of false alert, analyze the root cause: is the rule too broad, the profile unsuitable, code lacking clear invariants, or documentation insufficient? Rules can be tuned, annotations added, or narrow exclusions configured, though changes must be reviewed and monitored for impact on detection coverage.

Metrics that can help evaluate the triage process:

- Time from finding appearance to classification.
- Rates of confirmed, false positive, and accepted risk findings by rule or category.
- Number of open severe findings and their age.
- Ratio of findings fixed in PR vs. moved to backlog.
- Defects escaping CI or review and discovered after merge.
- Breakdown of test failures by product, flaky tests, and infrastructure.

Do not optimize by driving down alert counts at all costs. A low false-positive rate is desirable, yet overly broad exclusions can make real issues vanish from reports. Review numbers alongside concrete cases, audit sample decisions, and verify whether critical vulnerabilities or bugs are detected on time.

## Finding Classification Checklist

- [ ] Finding belongs to the right repository, file, commit, and PR.
- [ ] Read the rule, issue type, severity, and tool-supplied evidence.
- [ ] Inspected context, data path, and related safeguards.
- [ ] Distinguished bug, vulnerability, code smell, security hotspot, test failure, and infrastructure failure.
- [ ] Assessed likelihood, impact, and scope of impact.
- [ ] Distinguished severity from priority.
- [ ] False positive or accepted risk decisions include appropriate rationale and evidence.
- [ ] Exceptions include approver, scope, and review date when needed.
- [ ] Fixed findings are confirmed by tests or analysis on a new commit.
- [ ] Conclusions are documented so others can understand and audit them.

Distinguishing automated alerts from confirmed defects is a key step in turning scanner output into valuable action. Bugs and vulnerabilities require verification by behavior and data flow; code smells require weighing maintenance cost; security hotspots require human evaluation; test and CI failures require tracing to true root causes. When teams use severity and priority properly, document exceptions responsibly, and verify fixes on new commits, continuous inspection focuses on real risks and improves code quality on evidence.
