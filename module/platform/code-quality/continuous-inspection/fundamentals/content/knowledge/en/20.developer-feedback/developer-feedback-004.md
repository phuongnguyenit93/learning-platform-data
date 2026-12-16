# Displaying Findings on the Code Being Modified

In a continuous code quality inspection workflow, developers need to see findings right on the code being changed to understand the issue and address it while the context is still clear. If every warning only lives in a separate dashboard, developers must manually locate the corresponding file, line, and commit; old findings can be confused with new issues, and reviewers waste time mapping analysis reports to the pull request (PR) diff.

Displaying findings directly on the diff helps shorten the feedback loop: the analysis tool identifies the location, CI links the finding to the revision and PR, and the review platform attaches an annotation to the appropriate line of code. However, annotations are only useful when they are in the right location, include clear explanations and actions, and do not flood the PR with duplicate or irrelevant warnings. This lesson explains how to bring findings onto the code being modified, how to handle locations outside the diff, and how to maintain accurate feedback across multiple commit updates.

## 1. What Is a Finding Displayed on the Diff?

A **finding** is a result from an analyzer, security scanner, testing tool, or code rule check. A finding typically has an identifier, rule ID, issue type, severity, message, file path, and line location.

An **inline annotation** is a display element attached to a specific location in the diff or PR code viewer. Readers can view the warning right next to the added or modified line instead of leaving the review context to look it up in another report.

A finding can be displayed in several forms:

- **Inline comment/annotation:** attached directly to a line of code in the diff.
- **File-level annotation:** attached to a file when the finding relates to the structure or the whole file, without a suitable new line.
- **PR summary/check:** summarizes finding counts, issue categories, severities, and quality gate status.
- **Link to detailed report:** opens the analyzer page to view the rule, history, data flow, or remediation guidance.

These forms complement each other. Inline annotations help resolve an issue in place; summaries indicate the overall status of the PR; detailed reports provide deeper context.

## 2. Why Display Findings Right on the Code Being Modified?

Feedback on the diff provides several practical benefits:

1. **Reduced time to locate issues:** authors know immediately which line to inspect.
2. **Preserved context:** readers see the surrounding logic and the changed portion on the same screen.
3. **Distinguishing new issues:** findings can be linked to the PR's diff and baseline.
4. **Improved discussion quality:** reviewers can discuss conditions and impacts right at the relevant line.
5. **Support for early fixes:** authors can remediate issues before the PR is merged.
6. **Creation of resolution history:** annotations can be linked to fix commits and re-analysis results.

Fast feedback is especially useful for findings about potential bugs, security, resource handling, boundary conditions, duplication, or maintainability rules. However, some findings require broader context and should not be forced into a single-line comment if that location could easily mislead.

## 3. Information Required to Place Annotations Accurately

To display a finding on the exact line, the system must link analysis data to the exact repository, revision, and diff.

| Information | Role |
|---|---|
| Project/repository | Identifies the analyzed codebase |
| Pull request ID | Identifies the change where feedback should be displayed |
| Source branch and target branch | Identifies both sides of the diff |
| Analyzed commit SHA | Ensures the finding belongs to the exact revision |
| File path | Identifies the file within the repository |
| Line or range | Identifies the finding's location in the file at that revision |
| Diff side | Distinguishes lines belonging to the new version (right/head) vs. the old version (left/base) |
| Rule ID and category | Explains the type of rule that produced the finding |
| Severity/priority | Helps readers understand the level of attention needed |
| Fingerprint/Finding ID | Tracks the same issue across analysis runs if supported by the platform |

If the commit SHA or PR metadata is missing, the platform may attach the report to the default branch or fail to map findings onto the diff. If paths in the report do not match repository paths, annotations may disappear or point to the wrong file.

## 4. Mapping Finding Locations to the Diff

Analyzers typically report locations by file path and line number of the analyzed revision. The review platform, however, needs to know which part of the PR diff that line corresponds to.

General mapping workflow:

1. Retrieve the exact commit SHA of the source branch being analyzed.
2. Retrieve the exact target branch and baseline/merge base per PR configuration.
3. Generate the diff between the two revisions according to platform policy.
4. Read the file path and line range from the finding.
5. Determine whether the line belongs to added, modified, deleted, or unchanged sections.
6. Determine the appropriate diff side: new lines on the head/right side or old lines on the base/left side.
7. Send the annotation to the review system using the mechanism supported by the platform.
8. If it cannot be attached accurately, place the finding in a file-level note or PR summary and keep a link to the source location.

### Mapping Diagram

```mermaid
flowchart TD
    A[Analyzer generates finding] --> B[Read project, commit SHA, file, and line]
    B --> C[Read PR metadata and target branch]
    C --> D[Determine baseline and diff]
    D --> E{Is location within diff?}
    E -- Yes --> F[Map line and diff side]
    F --> G[Post inline annotation]
    E -- No --> H[Place in file-level or PR summary]
    G --> I[Link Finding ID and report]
    H --> I
    I --> J[Reviewer verifies and responds]
```

### New Lines, Old Lines, and Unchanged Lines

A diff typically has two sides:

- **Head/right side:** contents of the new revision in the PR.
- **Base/left side:** contents of the target branch before the change is merged.

Findings on new lines are usually suitable for inline display on the head side. Findings on deleted lines may only exist on the base side; some platforms support comments on the old side, while others only allow comments on new lines. Findings on unchanged lines may not have a valid position in the diff.

Do not attach an out-of-diff finding to the nearest new line just to create an annotation. Doing so can mislead the author into thinking the pointed-to line is the cause. When there is no suitable location, use a file-level annotation, PR summary, or link to the report with the original location.

### Range-Based Locations

Some findings span multiple lines, such as a block code smell or a multi-line expression. If the review platform supports range annotations, use the exact range. Otherwise, choose a directly relevant representative location and describe the span in the message. Do not stretch annotations across unrelated lines.

## 5. Example: Finding on a New Line of a PR

Suppose a PR adds order-processing code:

```java
public Order createOrder(Request request) {
    Customer customer = customerRepository.findById(request.customerId());
    return orderService.create(customer, request.items());
}
```

The analyzer detects that the customer lookup result may not exist, yet the code passes `customer` directly to the service. If the repository returns null, the subsequent flow may cause a runtime error or produce an unclear message.

The annotation should be attached to the line using `customer`, along with actionable information:

> **Possible null dereference — high severity**
>
> `findById` may not find a customer. Define the behavior when the ID does not exist and handle the empty case before calling `orderService.create`. Add tests for both valid and nonexistent IDs.

The author can fix it according to the application's contract, for example:

```java
public Order createOrder(Request request) {
    Customer customer = customerRepository.findById(request.customerId())
        .orElseThrow(() -> new CustomerNotFoundException(request.customerId()));
    return orderService.create(customer, request.items());
}
```

This is an illustrative example; the actual repository return type and API response format must follow the project design. The key point is that the annotation identifies the condition causing the issue, its impact, and how to verify, rather than just saying "fix null".

## 6. Structure of a Useful Annotation

A good annotation should be concise yet contain enough information for the author to know what to check.

It should include:

- **Issue name:** a short description, avoiding only technical rule names.
- **Severity or priority:** using the team's agreed convention.
- **Condition:** describes the situation that triggers the issue.
- **Impact:** explains potential consequences if left unaddressed.
- **Action:** suggests fix steps or evidence to add.
- **Source:** rule ID and link to the detailed report when needed.

Sample template:

```text
[High] Resource may not be closed

This path opens a stream but has an exit branch before closing the resource.
Use try-with-resources or an equivalent lifecycle management mechanism,
and add a test for the data-read failure case.

Rule: JAVA-RESOURCE-004
Finding: FND-812
```

Annotation content must be specific to the finding. Do not copy generic boilerplate messages verbatim if they fail to explain the condition or impact in the PR context.

### Avoiding Vague Messages

| Unhelpful Message | Better Message |
|---|---|
| "Fix this." | "This value may be null when the request lacks a customer ID; handle the not-found case and add a corresponding test." |
| "Complexity too high." | "Timeout and retry branches reside in the same method; consider extracting the retry decision if both responsibilities can be tested independently." |
| "Duplicate code." | "This block duplicates `OrderValidator`; verify both flows share the same rule before extracting a common validator." |
| "Security issue." | "Data from the request reaches the query; verify parameterization at the execution point and do not concatenate untrusted data into the statement structure." |

## 7. Displaying New Findings vs. Old Findings

PRs typically need to focus on new findings introduced or exposed by the current change. Old findings still matter, but repeating them on every PR creates noise and causes authors to ignore feedback.

A sensible organization:

- **New finding on an added/modified line:** prioritize inline display.
- **New finding outside the diff due to indirect impact:** display in the summary or file-level link, along with the reason it is related.
- **Unaffected old finding:** keep in the overall report or backlog; do not repeat inline comments on every PR.
- **Old finding modified or re-triggered:** consider displaying if the PR directly impacts the relevant condition or behavior.
- **Finding with an existing active issue:** link to the existing issue to avoid creating multiple duplicate comments.

To classify accurately, the system needs to use the agreed baseline, merge base, or new-code rule. Do not infer a finding is new merely because it just appeared on the dashboard; changes to the analyzer, profile, or scan scope can also cause old detections to appear for the first time.

## 8. Handling Findings Not Located on the Diff

Not every issue can be attached to an added or modified line. Some cases include:

- A finding on an unchanged line where the PR changed a caller or related contract.
- A finding in another file due to an indirect configuration or schema change.
- A finding related to an entire class, method, or data flow.
- A finding on a deleted line where the platform does not support base-side comments.
- A finding in legacy code unrelated to the current PR.

Handling approach:

1. Verify the relationship between the change and the finding.
2. If related, place it in the PR summary or a file-level comment and explain the connection.
3. Preserve the original path, location, and revision so reviewers can trace it.
4. If unrelated to the PR, keep the finding in the dashboard/backlog and do not create misleading annotations.
5. If it needs to be handled outside the PR, create or link an issue according to the team's workflow.

## 9. Updating Annotations Across New Commits

During review, the author may push additional commits, rebase, or edit files. Line numbers in older findings may no longer be accurate. An annotation must be tied to the analyzed revision; when a PR receives a new revision, the pipeline must re-run or update statuses through the mechanism supported by the platform.

Situations to handle:

- **Shifted lines:** use Finding ID/fingerprint or the platform's tracking mechanism to link the same issue; update the location if identifiable.
- **Code fixed:** re-run analysis and verify whether the finding still exists or has been resolved.
- **Code deleted:** check whether the corresponding logic was removed or moved elsewhere.
- **File renamed/moved:** check path mapping and rename detection capability.
- **Rebase/force push:** do not treat annotations or statuses from an old commit as evidence for the new HEAD.
- **Rule/analyzer changed:** record the new version because finding counts can change even if code did not.

Comments on lines no longer in the diff may be marked as outdated by the platform. Outdated only means the comment location no longer matches the current diff; it does not prove the finding was fixed. A fresh analysis result and behavioral verification are required before closing.

## 10. Workflow for Integrating Findings into a PR

A reference workflow:

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI Pipeline
    participant Analyzer as Analyzer
    participant Review as PR Review
    participant Reviewer as Reviewer
    Dev->>CI: Push commit / open PR
    CI->>Analyzer: Analyze source SHA and baseline
    Analyzer-->>CI: Finding, rule, file, and line
    CI->>CI: Validate revision and map diff
    CI->>Review: Post inline annotations and PR summary
    Review-->>Reviewer: Display findings on modified code
    Reviewer->>Dev: Feedback at relevant location
    Dev->>CI: Push fix commit
    CI->>Analyzer: Re-analyze new revision
    Analyzer-->>CI: New finding status
    CI->>Review: Update annotations/checks
```

### Implementation Steps

1. CI checks out the exact revision and retrieves PR metadata.
2. Run the analyzer with the agreed configuration and version.
3. Collect findings with rule ID, severity, file path, line range, and fingerprint if available.
4. Validate that findings belong to the exact commit SHA and project.
5. Retrieve the PR diff and determine annotatable locations.
6. Convert findings into inline annotations, file-level notes, or summaries as appropriate.
7. Publish results via the integration/API supported by the review platform.
8. Update check status and link to the full report.
9. On new commits, re-run analysis and synchronize old/new annotations.

## 11. Report Formats and Integration Mechanisms

Platforms may support multiple ways of exchanging data:

- **Standardized report formats:** such as SARIF for tools and platforms that support it.
- **Review system APIs:** creating review comments, file annotations, or check results.
- **CI-native annotations:** converting analyzer results into annotations in formats supported by the runner.
- **Integration apps:** quality platforms syncing findings to PRs via an app or webhook.

Do not assume every platform supports the same data fields or comment limits. Before implementing, verify:

- Are line-level and range-level comments supported?
- Are both base-side and head-side lines supported?
- Is there a limit on comment count or payload size?
- Can old comments be updated or closed?
- Can finding ID, rule ID, and report links be attached?
- Does the authentication mechanism have least-privilege permissions?
- Do PRs from forks or external repositories have restricted write permissions for comments?

If permission to post annotations is unavailable, the pipeline should still output the report and check status for reviewers to access. Do not grant broad permissions just to post comments if the platform offers a token or app mechanism with a narrower permission scope.

### Example Intermediate Finding Structure

The following format is only an intermediate model illustrating the data to be mapped, not a mandatory schema for SARIF or a specific API:

```yaml
finding:
  id: FND-812
  rule_id: JAVA-RESOURCE-004
  category: reliability
  severity: high
  message: "Resource may not be closed on all paths."
  location:
    path: src/main/java/com/example/ReportReader.java
    start_line: 42
    end_line: 47
  revision:
    commit_sha: 4a9c21e
    pull_request: 128
  diff_mapping:
    side: RIGHT
    inline_supported: true
  fingerprint: "stable-finding-key"
```

The collector uses this metadata to locate the exact position in the diff. If `inline_supported` is false or the location does not exist in the diff, the finding is routed to the summary or detailed report.

## 12. Reducing Noise and Avoiding Excessive Comments

If every finding creates a comment, a PR can be flooded with dozens or hundreds of notifications. Readers struggle to identify critical issues, reviewers waste time, and authors may ignore all annotations.

Ways to reduce noise:

- Only create inline annotations for new findings or findings genuinely related to the diff.
- Prioritize vulnerabilities, bugs, and high-severity findings per policy.
- Group repeated findings by rule or file when multiple locations share the same root cause.
- Cap the number of direct annotations; show the rest in a linked summary.
- Do not create a new comment if the same finding already has an open comment.
- Use a stable fingerprint or ID to update status instead of re-posting.
- Collapse or group low-priority info while retaining the full report.
- Allow readers to expand and view low-level findings when needed.

Display thresholds must be transparent. If a rule does not create an inline comment because it is outside the diff or below the priority threshold, the PR summary should report the count and provide a link to the report. Never silently drop findings.

## 13. False Positives, Exceptions, and Developer Feedback

Developers need a way to respond to inaccurate or inapplicable findings. However, a "dismiss" button or a "false positive" comment should not automatically disable a rule project-wide.

A sound workflow:

1. The author states why the finding does not apply in the specific context.
2. Attach evidence such as data flow, tests, configuration, or contracts.
3. A reviewer or code owner verifies it.
4. If it is a rule/analyzer bug, escalate to the profile maintainer for review.
5. If an exception is needed, record scope, owner, reason, and review date.
6. If the finding is a real issue, keep the annotation and require a fix.

Developer feedback can also improve rules: which detections are frequently noisy, which messages are confusing, which suggestions do not fit the framework, and which locations need more context. Aggregate feedback periodically to refine profiles and documentation.

## 14. Security and Permissions When Posting Annotations

Annotations often contain internal paths, class names, code snippets, or data flow details. When posting to a PR, adhere to repository access controls and organizational data policies.

- Do not include tokens, passwords, private keys, or personal data in comments.
- Avoid copying entire sensitive code blocks into messages; use locations and short descriptions.
- Grant least-privilege write permissions for comments/checks to the integration.
- Do not leave secrets in pipeline logs or report artifacts.
- Handle PRs from forks or untrusted sources carefully; do not grant broad write permissions to jobs executing untrusted code.
- Record the annotation source and revision for traceability.

## 15. Measuring the Effectiveness of Inline Feedback

Success should not be measured solely by the number of comments posted. Trackable metrics include:

- Time from when a finding appears to when the author views or verifies it.
- Time from when a finding is confirmed to when a fix commit is pushed.
- Rate of annotations confirmed as real issues.
- Rate of false positives or inapplicable findings.
- Rate of annotations marked outdated without a new verification result.
- Number of duplicate comments per finding.
- Rate of new findings resolved before merge.
- Developer feedback on message clarity and actionability.

Metrics should be interpreted alongside PR size, project type, and risk level. Do not use closed comment counts to rank individuals; that can encourage closing warnings hastily.

## 16. Checklist for Displaying Findings on Modified Code

- [ ] Analyzer report is tied to the exact project, PR, and commit SHA.
- [ ] Target branch, baseline, and diff are accurately determined.
- [ ] File paths and line ranges map to the revision under review.
- [ ] New lines are placed on the head/right side; old lines use the base/left side if supported by the platform.
- [ ] Out-of-diff findings are displayed via summary/file-level notes, not arbitrarily attached to the nearest line.
- [ ] Annotations state the issue, condition, impact, and actionable next step.
- [ ] Rule ID, severity, and link to detailed report are accessible.
- [ ] New findings are distinguished from old findings by baseline.
- [ ] Duplicate comments are merged or updated using finding ID/fingerprint.
- [ ] Old annotations are marked outdated when the revision changes and re-verified before closing.
- [ ] Policies limit comment volume and prioritize critical severities.
- [ ] False positives/exceptions require evidence, an owner, and an expiration when appropriate.
- [ ] Integrations use least-privilege permissions and do not expose sensitive data.
- [ ] PR summary reflects findings that could not be attached inline.
- [ ] CI updates check status on the exact revision after every push.

## Conclusion

Displaying findings on the code being modified helps developers and reviewers address issues directly within the PR context. For feedback to be reliable, the system must bind findings to the exact commit SHA, file path, line range, baseline, and diff side; only create inline annotations when the location truly fits. Out-of-diff findings must be placed in file-level notes or PR summaries, while old annotations must be synchronized and re-verified on new commits. Concise messages with clear conditions, impacts, and actions—combined with noise-reduction mechanisms and proper integration permissions—turn analysis reports into actionable feedback across commits, PRs, and CI.
