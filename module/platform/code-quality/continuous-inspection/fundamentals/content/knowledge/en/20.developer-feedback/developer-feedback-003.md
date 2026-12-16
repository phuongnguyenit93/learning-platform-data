# Notifications Must Clearly State the Problem, Evidence, and Next Action

Feedback from Continuous Inspection is only useful when the recipient understands three things: **what the problem is, where the evidence is, and what to do next**. A notification that only reads "Quality Gate failed" or "code smell detected" states a status but does not yet help the developer identify the cause, assess the impact, or start fixing it.

A good notification must direct the recipient to the exact finding, the exact commit, and the exact code snippet; explain which rule or condition was violated; provide enough evidence to verify; and suggest an appropriate next action. Notifications must also distinguish between actual issues, warnings needing review, and infrastructure errors, so recipients do not have to guess whether they need to fix code, add tests, verify a risk, or re-run the pipeline.

In a continuous inspection workflow across commits, pull requests, and CI, the closer feedback is to the time a change is created, the lower the cost of fixing usually is. However, sending too many duplicate alerts or alerts lacking context can cause developers to ignore even important information.

## 1. Three Questions Every Notification Must Answer

A notification can be short or detailed depending on the channel, but should answer three core questions:

| Question | Required Content | Example |
|---|---|---|
| What is the problem? | Finding name, rule, metric, or Quality Gate condition violated | Request data is concatenated directly into an SQL query |
| Where is the evidence? | File, line, commit, trace, measured value, and analysis scope | `OrderRepository.java:42`, source-to-sink trace, commit SHA |
| What to do next? | Concrete action, owner, or verification step | Use a prepared statement, add special-input tests, and re-run analysis |

Notifications can supplement severity, impact, owner, due date, and links to rules or internal guides. However, this information should support decision-making, not dilute the three main questions.

### Status Notifications vs. Actionable Notifications

Two common forms of notifications:

- **Status notification:** indicates that the pipeline is running, the build completed, or the Quality Gate failed.
- **Actionable notification:** points out the specific condition, evidence, and next steps to handle it.

For example, "Build failed" is a status notification. "Unit test `OrderServiceTest.shouldRejectExpiredOrder` failed at assertion X; check expiration handling changes in commit Y" is an actionable notification.

A good system usually has both: status helps track the CI flow, while finding details help developers resolve the issue.

## 2. Components That Should Be in a Finding Notification

A finding can be presented with the following components:

| Component | Purpose |
|---|---|
| Short title | Summarizes the problem in specific language |
| Finding type / Rule ID | Indicates which bug, vulnerability, code smell, or rule triggered |
| Severity / Priority | Helps determine handling urgency |
| Primary location | File, line, or symbol where the issue is flagged |
| Commit / PR context | Identifies the code revision and pull request involved |
| Evidence | Snippet, dataflow trace, metric value, test output, or gate condition |
| Impact | Explains potential consequences in the system context |
| Next action | Suggests fix, verification, adding tests, or requesting review |
| Owner / Due date | Clarifies responsibility and deadline if required by process |
| Links | Opens the finding, rule description, logs, or related documentation |

Not every channel displays all fields in full. An inline PR comment should be brief and focused on the code snippet; a CI report can contain a summary and links to detail pages. What matters is that information is not lost: recipients must have a way to go from a short notification to the full evidence.

## 3. Writing Titles That State the Specific Problem

Titles should help the reader immediately understand the issue type and primary location or impact. Avoid generic titles such as:

- "Code quality issue"
- "Something went wrong"
- "Please fix this"
- "Quality Gate failed"

Write more specifically instead:

- "SQL query directly concatenates data from request"
- "New-code coverage is below the 80% threshold"
- "Expired-order handling branch lacks tests"
- "Function `calculateTotal` exceeds project complexity threshold"
- "Pull request introduces one new Critical vulnerability"

If there are multiple findings, titles should distinguish each type rather than repeating the same generic sentence. For summary notifications, the title can state the status and count, while details of each finding appear below.

## 4. Providing Sufficiently Precise Locations

A notification must help the recipient open the exact analyzed code snippet. Locations should be tied to:

- Repository and module.
- Relative file path within the repository.
- Line or line range.
- Symbol, function, or class if supported by the tool.
- Commit SHA or link to the specific revision.
- Pull request ID when the finding belongs to a PR.

Example:

~~~text
Repository: order-service
Pull request: #184
Commit: a1b2c3d
File: src/main/java/com/example/OrderRepository.java
Location: line 42
Rule: java:S2077 (rule ID example)
~~~

The rule ID here only illustrates the format; actual IDs must come from the tool in use.

### Locations May Shift After New Commits

Line numbers can shift when the author edits or rebases. Therefore, notifications should link to the analyzed commit or finding ID rather than just writing "line 42". If an old notification is viewed on a new commit, the interface should indicate which revision the finding belongs to and whether it still exists.

For dataflow findings, a single line may not suffice. Provide secondary locations or a trace so the reader can follow the source, data propagation steps, and sink. For complexity or coverage, linking to a clearly scoped function, file, or report is usually more useful than a line without context.

## 5. Evidence Must Enable Self-Verification

Evidence is the most critical part for turning an alert into verifiable information. The type of evidence depends on the finding type:

| Finding Type | Evidence to Display |
|---|---|
| Bug | Potentially faulty location, execution condition, data type, or reproduction test |
| Vulnerability | Source, propagator, sink, dataflow trace, and control context |
| Security hotspot | Sensitive operation, usage context, and questions for the reviewer to verify |
| Code smell | Specific structure, rule, and reason for maintainability impact |
| Coverage | Metric, current value, threshold, new-code scope, and test report |
| Duplication | Relevant locations/blocks, duplicated line count, and denominator scope |
| Complexity | Function/module, measured metric, current value, and threshold |
| Build/test failure | Job, test case, error log, timestamp, and commit |

Do not send only a conclusion such as "may be unsafe" if the tool has a concrete trace. Conversely, do not dump a very long log without pointing out the error line or section to inspect.

### Distinguishing Observed Facts from Inferences

Notifications should clearly state what the tool observed versus what is an evaluation:

- Observation: "New-code coverage is 72%."
- Policy: "Quality Gate requires at least 80%."
- Conclusion: "The coverage condition failed."
- Action: "Add tests for unexecuted branches or re-verify the report scope."

Avoid asserting "the code has a bug" if the scanner only detected a potentially risky pattern. Use phrasing matching the certainty level: "potentially", "needs verification", or "confirmed" when backed by corresponding evidence.

## 6. Explaining Impact Instead of Repeating the Rule Name

Rule names are often useful to people already familiar with the tool, but do not necessarily explain the consequences. Notifications should answer why the recipient should care.

Example:

**Insufficient information**

~~~text
Rule S2077 violated.
Please fix.
~~~

**Contextual notification**

~~~text
Problem: customerId value from HTTP request is concatenated directly into the SQL query.

Location: OrderRepository.java, line 42.
Evidence: request parameter -> string concatenation -> executeQuery(sql).

Impact: Input data could affect query structure.

Action: Switch to PreparedStatement and pass customerId via a placeholder. Add tests with special-character inputs, then re-run inspection.
~~~

The second notification explains why the finding appeared and guides the fix right at the boundary between data and query syntax.

Impact should be tied to actual context. Do not use a single exaggerated consequence statement for every finding. A code smell usually affects readability or change cost; a vulnerability may affect security; low coverage means a lack of execution evidence rather than proving a bug exists.

## 7. Next Actions Must Be Specific and Proportional

A good notification should not generically ask to "improve quality". The action must describe steps the recipient can take.

Examples:

| Finding | Useful Action |
|---|---|
| SQL injection | Use parameterized queries; check other query paths using the same data; add tests |
| Null dereference | Clarify return contract; handle null case; test both present and missing data branches |
| Low coverage | Open report to find uncovered branches; add tests with assertions for the corresponding behavior |
| Duplication | Review blocks; verify identical business rules before extracting shared logic |
| High complexity | Extract meaningful predicates or responsibilities; preserve order and behavior; run regression tests |
| Quality Gate failed | Check specific failing conditions and metrics within the exact scope |
| Scanner unavailable | Check connection, token, service, and retry per policy; do not edit code just to handle infrastructure errors |

Suggestions should be evidence-based and not force a single solution when multiple valid options exist. For example, with duplication, do not automatically demand creating a shared abstraction if two code snippets only look syntactically similar but belong to different policies.

### Clearly State Post-Fix Verification Steps

Actions should end with how to confirm the result:

- Run relevant tests.
- Re-run the scanner on the new commit.
- Confirm the finding disappeared or has an appropriate resolution.
- Check the Quality Gate on the exact commit.
- Update status and record evidence if the finding requires manual review.

Do not ask developers to simply mark a finding as Resolved without corresponding evidence.

## 8. Feedback Across IDE, Pull Request, and CI

Each channel suits different types of information and timing.

| Channel | Timing | Content to Prioritize |
|---|---|---|
| IDE / local analysis | While writing code or before commit | Exact location, rule, short fix hint, and documentation link |
| Commit check | After pushing commit | Result for the exact commit, new findings, and check status |
| Pull request inline | During code review | Issues tied to the diff, evidence, and concrete action |
| PR summary | When pipeline completes | Gate summary, new finding counts, metrics, and unmet conditions |
| CI job summary | End of pipeline | Build/test/analysis state, link to report, and error handling steps |
| Dashboard / digest | Periodic | Trends, backlog findings, finding age, and priority areas |

IDE notifications should be fast and close to the edited location. PR inline should only show issues related to changed parts. CI summary needs to show whether the entire run completed and whether the Quality Gate passed. Dashboards are better suited for tracking trends than replacing actionable notifications at the time of occurrence.

## 9. Send Only New Findings or Meaningful Changes

If every pipeline run re-sends all old findings, recipients become overloaded. Distinguish between:

- New findings appearing in the commit or PR.
- Old findings that still exist unchanged.
- Findings that have been fixed.
- Findings that were reopened.
- Findings whose severity, location, or evidence changed.
- Quality Gate status transitions.
- Pipeline failures due to infrastructure errors.

A reasonable notification policy might:

- Send immediate notifications for new high-severity findings.
- Display old findings on a dashboard or periodic report.
- Only re-notify when a finding is reopened or changes significantly.
- Group multiple findings of the same type into one summary.
- Not post a new comment if the same finding already has an active comment.
- Send a separate notification when the Quality Gate transitions from Passed to Failed or vice versa.

Deduplication must use a finding identifier or stable key based on rule, component, location, and code revision depending on tool capabilities. Do not compare message text alone because messages can change across rule versions.

## 10. Distinguishing Quality Gate Failures from Pipeline Errors

A pipeline can fail for many reasons. Notifications need to indicate the exact failure type so recipients act appropriately.

| Situation | Status to Display | Next Action |
|---|---|---|
| Build error | Build Failed | Check compile error and dependencies |
| Test failure | Tests Failed | Check test case and assertions |
| Scanner unreachable | Analysis Error / Infrastructure Failure | Check service, token, network, or retry |
| Scanner complete, gate failed | Analysis Completed, Quality Gate Failed | Check failing conditions and findings |
| Analysis running | Pending / In Progress | Wait for final result |
| Input report missing | Analysis Incomplete or import error | Check test/coverage reports and paths |
| Result belongs to old commit | Stale / Superseded | Run or wait for analysis of current commit |

Do not display all of the above situations as a single "CI failed" status. If the scanner could not run, there is no evidence to say the code failed the Quality Gate. If the gate failed due to an actual finding, retrying does not replace resolving the issue.

## 11. Writing Notifications for Coverage, Duplication, and Complexity

Metric notifications need to state full values, thresholds, operators, and scope.

### Coverage

**Notification lacking context**

~~~text
Coverage too low: 72%.
~~~

**Actionable notification**

~~~text
Failing condition: New code coverage = 72%, required >= 80%.

Scope: new code in pull request #184.
Commit: a1b2c3d.

Action: Open the coverage report, identify untested branches or lines, add tests with assertions for the corresponding behavior, and re-run CI.
~~~

### Duplication

~~~text
Failing condition: Duplication on new code = 4.2%, max threshold 3%.

Scope: pull request #184.
Evidence: 18 lines across duplicate blocks listed in the report.

Action: Review blocks to determine which logic is truly shared. If governed by the same business rule, consider extracting; if responsibilities differ, document why they are kept separate.
~~~

### Complexity

~~~text
Finding: Function calculateInvoice has cognitive complexity exceeding the profile threshold.

Location: InvoiceService.java, calculateInvoice().
Evidence: multiple levels of conditions and exception handling branches.

Action: Review exclusion conditions, consider guard clauses or extracting named predicates. Preserve check order and add tests for key branches.
~~~

The numbers and thresholds above are only examples. Actual notifications must pull metrics and policies from the analysis result tied to the commit.

## 12. Notifications for Security Hotspots and Findings Requiring Review

Security Hotspots usually require someone with domain expertise to verify context. Notifications should not claim it is a confirmed vulnerability if the tool merely flagged a sensitive operation.

An appropriate notification should state:

- Sensitive operation and location.
- Relevant data or input.
- Usage context.
- Questions the reviewer needs to verify.
- Corresponding control documentation or guidelines.
- Owner or team responsible for review.

Example:

~~~text
Review required: Endpoint constructs a file path from a request parameter.

Location: FileExportService.java, line 68.
Evidence: request parameter is used in a file open operation.
To verify: Is the path checked to stay within an allowed directory and prevent path traversal?

Action: Review canonicalization, allowlist, and file access permissions; record the decision with evidence in the finding.
~~~

If the review confirms an actual issue, move to the vulnerability remediation workflow. If not, clearly document the safeguard and classification reason according to the tool's workflow.

## 13. Keeping Notifications Concise, Readable, and Traceable

A notification does not need to contain the entire trace or log. It needs to show the most important part and link to details.

A compact structure:

~~~text
[Severity] [Issue Type] — [Location]

Problem:
[Concrete description]

Evidence:
[Rule/metric/trace/values and scope]

Impact:
[Potential consequences]

Action:
[Fix or verification steps]

Context:
[Commit/PR/branch] · [Finding ID] · [Report link]
~~~

For a PR summary notification:

~~~text
Quality Gate: FAILED

Commit: a1b2c3d
New findings:
- 1 High vulnerability
- 2 code smells
- New code coverage: 72% (required: 80%)

Next actions:
1. Review vulnerability at [file:line].
2. Add tests for uncovered new-code paths.
3. Re-run checks on the updated commit.

View full analysis: [report link]
~~~

Placeholders in the examples must be replaced with real data from the system. Do not fabricate links or display finding IDs or commit SHAs that do not belong to that analysis run.

### Avoid Exposing Sensitive Data

Logs, traces, or snippets may contain tokens, personal data, SQL with real data, or internal paths. Display only what is needed to explain the finding; mask or strip secrets and sensitive data. Permissions to view detailed reports must follow the access controls of the repository and analysis system.

## 14. Tone and Phrasing

Notifications should describe code and behavior, not judge the author. Avoid phrases like "You wrote this wrong", "This code is terrible", or "Do better". Instead, state conditions and evidence:

- "Data from the request is concatenated into the SQL query at this location."
- "The expired-order handling branch is not executed in current tests."
- "This function has multiple levels of conditions; consider extracting exclusion checks."
- "Coverage report was not imported, so the condition cannot be evaluated."

Do not use severity to apply pressure or turn every finding into an urgent incident. Severity must reflect impact per rules and policies; priority can be adjusted based on project context and handling capacity.

## 15. Who Receives Notifications and Who Is Accountable?

Not every finding needs to be sent to the entire team. Routing should be based on module ownership, CODEOWNERS, assignee, finding type, or organizational rules.

| Information Type | Appropriate Recipients |
|---|---|
| Finding in PR diff | PR author and reviewers |
| Severe vulnerability | Component owner and security team per process |
| Test failure | Code author and relevant test owner |
| Gate policy change | Quality manager or repository owner |
| Old backlog finding | Module owner or backlog maintainer |
| Scanner/CI infrastructure failure | Pipeline owner or platform team |

Notifications should indicate the next responsible person whenever possible. If the owner is unknown, route to the team responsible for the module rather than arbitrarily assigning it to the commit author.

Avoid sending the same finding across too many channels without purpose. PR comments, email, chat, and dashboards can coexist, but there should be one authoritative source for updating status and history.

## 16. Measuring Feedback System Quality

Do not measure only the number of notifications sent. Teams need to know whether notifications help recipients act quickly and accurately.

| Metric | Meaning |
|---|---|
| Time to first action | Time from notification to first action |
| Time to triage | Time from detection to triage decision |
| Time to resolve | Time from detection or confirmation to resolution |
| Notification duplication rate | Rate of duplicate notifications |
| False-positive feedback rate | Rate of findings reported as false positives |
| Reopen rate | Rate of closed findings that reappear |
| Actionability feedback | Recipient assessment of whether notifications contain enough info to act |
| Gate failure recovery time | Time from gate failure to the next valid result |

Metrics need consistent time anchors and denominators. For example, time to resolve can be measured from when the scanner detects the finding or from when it is confirmed. Do not use comment counts or notification counts as the sole measure of feedback effectiveness.

Developer feedback can be collected through periodic reviews: which notifications are helpful, which are repetitive, which rules lack context, and which suggested actions are unsuitable. Use that feedback to improve rules, templates, and routing.

## 17. Checklist for Reviewing a Continuous Inspection Notification

- [ ] Title describes a specific issue.
- [ ] Finding type and Rule ID are identified when available.
- [ ] Severity/priority matches policy and evidence.
- [ ] File, line, symbol, and commit/PR context are accurate.
- [ ] Verifiable evidence is included: trace, snippet, metric, test output, or gate condition.
- [ ] Metric scope is clearly stated: new code, PR, branch, or whole project.
- [ ] Impact is explained proportionally, without exaggeration.
- [ ] Next action is concrete and appropriate for the finding type.
- [ ] Owner or responsible team is assigned when needed.
- [ ] Link to the finding/report/rule documentation is provided.
- [ ] Old findings are not re-sent repeatedly if there is no significant change.
- [ ] Quality Gate failures are distinguished from build, test, or infrastructure failures.
- [ ] No secrets or sensitive data are exposed in snippets/logs.
- [ ] Recipients can verify the fix with tests and a new analysis.

## Conclusion

Continuous Inspection notifications are valuable when they clearly state the problem, evidence, and next action. Locations must be tied to the exact commit; evidence must suffice for recipients to verify; impact must match the level of certainty; and actions must specify how to fix or investigate.

Combining feedback through the right channels, right recipients, deduplication, and links to detailed reports reduces handling time without overloading developers. When teams measure time to triage, time to resolve, reopen rate, and feedback on usefulness, the notification system can improve continuously alongside code quality.
