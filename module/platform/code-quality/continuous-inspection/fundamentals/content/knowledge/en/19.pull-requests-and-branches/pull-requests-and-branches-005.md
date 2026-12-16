# Status Checks, Commit Statuses, and Line-Level Inline Feedback

When a pull request (PR) is created, the author needs to know how far builds and quality checks have progressed, whether any conditions failed, and which lines of code need fixes. A green or red badge at the top of the PR conveys the overall outcome, but is rarely enough to explain the cause. Reviewers need to open the right logs, inspect quality gate findings, and read comments directly at the relevant code lines.

In this workflow, three mechanisms are commonly encountered: **commit status** records the result of a check tied to a commit; **status check/check run** presents the execution status and outcome of a job or workflow; and **inline review comment/annotation** places feedback on a specific file and line of code. They complement one another yet have different meanings and lifecycles. This lesson falls under the scope of **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding how to distinguish, connect, and use them in continuous inspection, PR review, and CI.

## 1. Learning objectives

After this lesson, you can:

- Distinguish commit status, status check/check run, pipeline/job status, and inline review comment.
- Explain why statuses must be tied to the exact commit SHA and PR revision.
- Understand queued, in progress, success, failure, error, cancelled, and skipped states.
- Design required checks to protect the main branch and quality gates.
- Surface findings from static analysis, tests, and coverage into appropriate summaries or annotations.
- Attach feedback to the exact file, line, and diff version.
- Manage outdated comments when a PR is updated or rebased.
- Avoid common pitfalls such as stale statuses, duplicate check names, missing reports, or misplaced annotations.
- Design actionable, traceable, and developer-friendly feedback.

## 2. Three feedback mechanisms to distinguish

| Mechanism | Purpose | Binding scope | Example |
|---|---|---|---|
| **Commit status** | Records the outcome of a check on a commit. | Commit SHA and a context/name provided by the checking system. | `code-quality / success` for a commit. |
| **Status check / check run** | Displays execution state, outcome, and detailed info for a check run. | Commit or PR revision; may include workflow/job, logs, and annotations. | Job `static-analysis` is running, then finishes with failure. |
| **Inline review comment / annotation** | Places feedback at a specific code location so authors and reviewers see the issue in context. | File, line, or diff region of a revision. | Comment on a line calling an unsafe API or an untested branch. |

Commit status is usually a concise signal of an outcome. A check run can provide a richer lifecycle, logs, summaries, and annotations. Inline comments focus on location and the reason for review. A single finding can appear in the scanner report, be aggregated into a check result, and simultaneously be displayed as a line annotation.

### Do not equate status with comments

A check can fail because a quality gate failed even if no inline comments were generated, such as when new code coverage falls below the threshold. Conversely, an inline comment may be advisory only and not fail the check. Explicitly indicate which comments are informational and which relate to blocking conditions.

## 3. Commit status – outcomes tied to a commit

A commit status signals whether a specific check passed, failed, or is pending on a commit. In many code hosting systems, statuses are identified by a context or check name to distinguish different jobs.

Example contexts:

- `build / compile`
- `tests / unit`
- `quality / static-analysis`
- `quality / gate`

A single commit can receive multiple statuses from different systems. The repository uses these statuses to display results and, if branch protection is configured, enforces them as merge prerequisites.

### Why must it be tied to a commit SHA?

A SHA identifies specific commit contents. When a developer adds commits, modifies code, or rebases a branch, the PR can move to a different SHA. Results from an old SHA do not prove the new SHA has been checked.

For example:

1. PR revision A has SHA `abc123`; CI runs tests and returns success.
2. The developer pushes another commit creating revision B with SHA `def456`.
3. The success status on `abc123` still describes the result on revision A.
4. CI must re-run on `def456`; the PR should only be considered eligible when required checks for the current revision pass.

Do not attach a status from an old run onto a new SHA merely to turn the PR green. If a system uses synthetic merge commits or merge refs, understand which SHA the provider evaluates and display the exact revision in logs/reports.

### Context/name must be stable and unique

Check names must clearly distinguish their purpose. If two independent workflows emit statuses with the same context, results may overwrite each other or cause confusion depending on the platform. Use namespaced or explicit job names, such as `quality / unit-tests` and `quality / gate`.

When renaming a check, update branch protection or required-check policies. If the policy still demands the old name, PRs may wait indefinitely for a check that is no longer emitted.

## 4. Status checks and check runs

A status check is how a repository displays the result of an inspection. On some platforms, a check run is a richer object than a commit status, capable of holding execution state, conclusion, summary, logs, and annotations. Other platforms use pipeline/job statuses or commit statuses with their own structure.

A check run typically includes:

- **Name:** name of the job or check type.
- **Head SHA:** commit to which the result applies.
- **Status:** whether it is running or finished.
- **Conclusion/result:** final verdict upon completion.
- **Started/completed time:** start and end timestamps.
- **Summary/details URL:** explanation and link to the report or logs.
- **Annotations:** findings with specific file locations.

Exact field names and status sets vary by API/provider. Pipeline designs must use the platform's actual concepts rather than assuming every provider shares the same schema.

### Status and conclusion are two distinct dimensions

In APIs with a check-run lifecycle, `status` describes which execution phase the job is in, whereas `conclusion` describes the outcome after completion. For instance, a check may have status `completed` and conclusion `success`, `failure`, `cancelled`, `timed_out`, or an equivalent platform-specific value. Never assign a final conclusion while the job is still running.

## 5. Common statuses

| Status | Meaning | How to interpret in a PR |
|---|---|---|
| **Queued / Pending** | Scheduled or waiting for a runner/system to process. | No final result yet; PR continues waiting for required check. |
| **In progress / Running** | Job is currently executing. | Cannot yet be treated as passed. |
| **Success / Passed** | Job completed and met defined conditions. | Satisfies the corresponding required check. |
| **Failure / Failed** | Job ran, but the check did not pass. | Fix tests, findings, or quality gate conditions. |
| **Error** | Could not complete due to runner, service, configuration, or communication failure. | No reliable quality result yet; investigate or retry per policy. |
| **Cancelled** | Job was canceled before completion. | Must not be treated as passed; verify whether a replacement run exists. |
| **Skipped / Not applicable** | Job did not run due to skip conditions or non-applicability. | Verify skipping complies with policy; required check may still remain unsatisfied. |
| **Neutral / Advisory** | Completed without issuing a mandatory pass/fail, or informational only. | Display result and meaning according to repository policy. |

Status names may differ across GitHub, GitLab, Bitbucket, or other CI systems. What matters is distinguishing "running," "ran and failed," "could not run," and "not applicable." Never automatically turn error, cancelled, or unknown into success.

## 6. Required checks and branch protection

Branch protection or merge policies can require a set of checks to complete successfully before allowing a merge. These checks are commonly called required checks or required status checks.

Example policy:

- Build must succeed.
- Mandatory unit tests must pass.
- Static analysis must complete and the quality gate must have no new blocking findings.
- Coverage report must be valid and new code coverage must meet the agreed threshold.
- Review approvals must satisfy repository requirements.

### Choosing which checks should be required

Include only checks that meaningfully protect quality and operate reliably in the required set. A required check should:

- Have a clear owner and purpose.
- Be emitted consistently across every applicable PR type.
- Be tied to the exact commit SHA.
- Have clear terminal states and never pass when data is missing.
- Provide logs/reports that help developers remediate issues.
- Have an operational procedure when runners or external services fail.

If a check runs only for certain file paths, ensure policy handles skipping properly. If a required check is never emitted due to a path filter, PRs can hang. You can use an always-running orchestration check to aggregate conditional jobs.

### Required checks do not replace review

Automated checks catch many defects but do not fully grasp business intent, design trade-offs, or product requirements. Reviewers still need to evaluate architecture, contracts, maintainability, and decisions that cannot be automated.

## 7. Inline review comments and annotations

An inline comment is feedback attached to a specific file and line of code. It lets readers see the problem right where it occurs, reducing time spent hunting through general logs.

Inline feedback can be used for:

- Static analysis findings with exact locations.
- Critical logic branches lacking test coverage.
- Security risks at a specific API call or data flow.
- Contract violations or nullability issues.
- Maintainability improvement suggestions tied directly to a line of code.
- Reviewer questions asking the author to clarify a snippet.

### Automated annotations vs. human review comments

These two can look similar visually but differ in origin and purpose:

| Type | Source | Purpose | Lifecycle |
|---|---|---|---|
| **Automated annotation** | Scanner, linter, test/coverage tool, or CI. | Surface findings by rule and location. | Created/updated per analysis run; may disappear once the finding is resolved. |
| **Review comment** | Reviewer or PR participant. | Discuss, ask questions, request changes, or record decisions. | Supports threads, replies, resolution, and discussion history. |
| **General PR comment** | Human or bot. | Summarize results, provide guidance, or hold overall discussion. | Attached to the PR rather than a specific line. |

Do not use automated annotations to impersonate reviewers or generate floods of duplicate threads on every CI run. Bots must be clearly identifiable, with links to the rule and source report.

## 8. Anchoring annotations accurately to the diff

For a comment to appear in the right place, the system typically needs:

- File path within the repository.
- Start line and possibly end line.
- Diff version or commit to which that location belongs.
- Diff side (old file vs. new file) if required by the API.
- Finding description, severity, or category.
- Rule ID and explanation link when appropriate.

### Why can comments become outdated?

When a developer edits a file, adds commits, rebases, or alters the diff, the commented line may no longer exist or may have shifted positions. The platform may mark the thread outdated, show the old position, or disallow creating new annotations on lines outside the current diff.

Bots should use locations from the report of the exact revision and verify lines fall within the provider-supported diff. Never take line numbers from an old report and post them onto a new PR revision. If a finding persists after lines shift, re-analyze and generate new annotations at current locations; do not create duplicate comments just because line numbers changed.

### Commenting on new lines vs. old lines

Some APIs only allow review comments on lines within the diff. Findings on unchanged lines may need to appear in the summary or report instead of inline comments. Some platforms support file-level discussions or out-of-diff positions with different semantics. Respect API limits rather than forcing annotations onto invalid locations.

## 9. Contents of a useful inline comment

A good comment should help the author understand the problem and the next step.

It should include:

1. **Specific issue:** what is concerning and how it manifests on this line.
2. **Impact:** why it matters in the current context.
3. **Trigger condition:** when the bug or risk can occur.
4. **Remediation guidance:** suggested fix or documentation for further reading.
5. **Source:** rule ID, analyzer, and report link if needed.

Example:

> **Possible SQL injection – High**
>
> The value `customerId` coming from the request is concatenated directly into the query string. Use parameter binding so input data is not interpreted as part of SQL. See rule `java:S3649` and this analysis run's report for additional context.

The example above illustrates comment structure only; rule IDs must be verified against the analyzer in use. Automated comments should avoid claiming a guaranteed exploit when the analyzer has only detected an unverified pattern.

### Avoiding noisy comments

- Do not repeat the same finding from every job if the same report already has an annotation.
- Do not write vague remarks like "bad code" or "please refactor."
- Do not dump full stack traces or lengthy reports into inline comments.
- Do not post comments on every single line if multiple findings share one root cause.
- Do not phrase advisory comments in mandatory tones when policy does not block.
- Do not let bots and reviewers open redundant threads on the same item.

## 10. Connecting findings, check results, and inline feedback

A well-structured workflow can operate as follows:

```mermaid
flowchart TD
    A[PR revision / commit SHA] --> B[CI build and tests]
    B --> C[Static analysis and coverage]
    C --> D[Validate report and line mapping]
    D --> E[Quality gate]
    E --> F[Publish status/check result]
    D --> G[Publish annotations or inline feedback]
    F --> H[Branch protection]
    G --> I[Developer fixes at location]
    I --> J[New commit and re-run CI]
    J --> A
```

In this flow:

- Status/check result communicates overall state and can block merges.
- Summary provides finding counts, metrics, and gate conditions.
- Inline annotations take the author directly to the lines needing attention.
- Report links provide full details and analysis ID traceability.

If a gate fails due to coverage, there may not be a single line to comment on. Display a summary with the current metric, threshold, and links to uncovered files/branches. If a gate fails due to a vulnerability on a specific line, you can create both a blocking check and a corresponding annotation.

## 11. Designing stable check names, contexts, and states

A repository may have multiple workflows, jobs, and analyzers. Check names should be clear, stable, and non-conflicting.

Example naming structure:

| Check name | Scope |
|---|---|
| `ci / build` | Compilation/packaging. |
| `ci / unit-tests` | Mandatory unit tests. |
| `quality / static-analysis` | Rule analysis and findings. |
| `quality / coverage` | Coverage report and metric verification. |
| `quality / gate` | Pass/fail decision per policy. |

### Operational rules

- Do not rename checks frequently without updating required-check configuration.
- Do not let multiple workflows emit the same context with different meanings.
- Use an aggregate check if multiple jobs have conditional execution rules.
- Emit pending/in-progress statuses early so the PR shows work is underway.
- Emit success only after required reports are verified and policy evaluation completes.
- If an older run is superseded, ensure the PR receives results for the latest revision.
- When a job is canceled due to a new commit push, show cancelled status and wait for the new run.

## 12. Handling PR updates, rebases, and multiple runs

A PR evolves over time. One PR can accumulate many commits, many CI runs, and many review threads.

### Pushing a new commit

When the author pushes a new commit:

- CI must re-run applicable checks for the new SHA.
- Old statuses still belong to the old SHA; do not reuse them for the new result.
- Annotations must be recomputed from the new report.
- Old comments may be marked outdated or remain as discussion history.

### Rebase

Rebasing can generate new SHAs even when content changes are equivalent. Required checks must complete on the revision the platform uses for merge decisions. Do not reuse old statuses if the provider requires checks on the new SHA.

### Rerunning jobs

Rerunning the same workflow can create a new attempt for the same commit. Reports should record run ID/attempt and tool version to distinguish them. If a rerun succeeds after an infrastructure error, preserve attempt history so reviewers understand the final outcome.

### Multiple scanner runs

A PR might trigger scanners on push, on PR open, and in a merge queue. Define which run is the authoritative source, how old statuses are replaced, and how duplicate annotations are avoided. Summaries should state the commit SHA and analysis ID.

## 13. Distinguishing comments, review requests, and resolving threads

An inline review comment may be a question, suggestion, or change request. Depending on the platform, threads can be replied to, resolved, or reopened. Resolving a thread does not automatically mean the analyzer finding has vanished.

For example:

- A reviewer resolves a thread after the author explains a design choice. That is a review discussion state.
- The scanner still detects the same vulnerability on the new commit. The required check must still fail per policy.
- The author fixes the code and the scanner no longer detects the finding. The bot can update the summary/check; the old thread is kept as history or handled according to team convention.

Do not treat resolving a comment as proof of remediation. Closing a finding must be verified via the source revision and a fresh analysis run.

## 14. Feedback from continuous inspection tools

| Source | Status/check | Appropriate inline feedback |
|---|---|---|
| **Build/compiler** | Build pass/fail and log link. | Compile errors can attach to file/line if compiler supplies source locations. |
| **Unit/integration tests** | Test suite pass/fail/error and summary. | Test failures can link to test file or source location when mapping is clear. |
| **Static analysis** | Finding count, quality gate result, and analysis link. | Findings with accurate locations and actionable guidance. |
| **Coverage** | Coverage metric and gate threshold. | Can annotate uncovered new code regions if supported; otherwise use summary/file report. |
| **Duplication** | Duplicated lines/blocks and threshold. | Anchor clone group locations or link to related segments. |
| **Complexity** | Metrics per function/class and threshold. | Comment on high-complexity functions when located in the diff with concrete suggestions. |
| **Architecture tests** | Pass/fail per dependency rule. | Usually summary or link to dependency path; inline only when source location is clear. |

Not every metric has an appropriate line location. Do not fabricate inline comments for an aggregate metric; put it in the check summary or detailed report.

## 15. Example CI integration with statuses and annotations

Suppose a PR adds an order lookup endpoint. CI runs build, unit tests, static analysis, and coverage.

Results:

- `ci / build`: success on the current SHA.
- `ci / unit-tests`: success; test report has 124 tests, zero failures.
- `quality / static-analysis`: completed with 1 vulnerability finding and 2 advisory findings.
- `quality / coverage`: valid report; new code coverage is 78%, repository threshold is 80%.
- `quality / gate`: failure due to a blocking vulnerability and coverage below threshold.

The PR displays two inline annotations:

1. At the query-building line, the bot describes the injection risk, trigger condition, and parameter-binding guidance.
2. At a new function, the bot highlights an uncovered error branch if the report supports exact line locations.

The summary explicitly states 78% coverage against an 80% threshold, links to the report, and includes the commit SHA. The two advisory findings are listed separately without inflating the blocking condition count. The developer fixes the query, adds tests for the error branch, and pushes a new commit. CI re-runs on the new SHA; old checks remain as history for the prior revision. The gate passes only once new reports are complete and all mandatory conditions are met.

## 16. Security and permissions when publishing statuses/comments

CI bots typically need permissions to read the repository, write statuses/checks, and optionally create review comments. Grant least privilege according to function.

- Separate read permissions for source/reports from write permissions for statuses or comments whenever possible.
- Grant review-comment creation permissions only to workflows that truly need annotations.
- Never put tokens or secrets into inline comments, summaries, or logs.
- For PRs from forks or untrusted sources, follow the platform's protections for secrets and permissions.
- Do not execute scripts provided by an untrusted PR inside a job that has repository write permissions without proper isolation/controls.
- Record bot identity, workflow/run ID, and report source for auditing.
- Avoid putting sensitive data or internal details not meant for disclosure into comment contents.

If a bot lacks permission to post inline comments, it can still publish a check summary and report link within its granted permissions. Do not escalate a token to full repository write access just to post an annotation.

## 17. Troubleshooting status and annotation issues

| Symptom | Possible cause | What to inspect |
|---|---|---|
| PR stays pending even though CI finished | Required check name mismatch, status sent to wrong SHA, or check was skipped. | Check required-check name, head SHA, and event/run metadata. |
| PR is green despite report having blocking findings | Gate is not wired to required check or errors were converted to success. | Check mapping between scanner result, gate, and status publisher. |
| New status gets overwritten by old result | Multiple workflows share the same context or post status to wrong revision. | Check name/context, SHA, and run ordering. |
| Inline comment does not appear | Line is outside diff, wrong path, or token lacks permissions. | Check diff anchor, API response, and permissions. |
| Comment appears on wrong line | Report belongs to another commit or line mapping shifted. | Cross-check analysis SHA, source revision, and diff version. |
| Old comment remains after fix | Thread is human review history or bot lacks annotation lifecycle management. | Distinguish user threads from automated annotations; check new report. |
| Duplicate identical comments appear | Every rerun posts new annotations without matching finding identity. | Deduplicate by rule ID, path, line/range, fingerprint, and analysis revision. |
| Check fails to run on some PRs | Path filter or workflow condition skipped a required job. | Check trigger conditions and orchestration check. |
| Scanner report is empty yet status is success | Scanner received no source or report was not validated. | Check file count, scope, report validity, and success criteria. |

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing commit status with inline comment. | A pass/fail result fails to explain findings at code lines. | Use status/check for outcomes and annotations for locations. |
| Attaching old status to new commit. | PR may merge without verifying the new revision. | Tie every result to the exact SHA and re-run after push/rebase. |
| Using duplicate check names across jobs. | Results overwrite each other or required check becomes ambiguous. | Use stable, unique names/contexts. |
| Treating error or skipped as success. | PR may merge while mandatory results are missing. | Distinguish states and verify skip conditions. |
| Creating annotations from old reports. | Comments point to wrong lines or outside diff. | Recompute positions from the current revision's report. |
| Commenting every aggregate metric as an inline finding. | PR gets cluttered with non-actionable line comments. | Use summaries/reports for metrics without clear line locations. |
| Recreating the same comment on every CI run. | Bot spam erodes reviewer trust. | Deduplicate by finding identity and manage lifecycle. |
| Treating a resolved thread as a fixed finding. | Quality gate violations may persist. | Close findings only after re-scanning the new revision. |
| Granting overly broad tokens to bots. | Increases risk when processing untrusted PRs. | Apply least privilege and isolate write-privileged jobs. |

## 19. Checklist for designing status checks and inline feedback

### Commit status and check run

- [ ] Each check has a clear, non-conflicting name/context.
- [ ] Results are tied to the exact commit SHA and PR revision.
- [ ] Running status and final conclusion are clearly separated.
- [ ] Pass, fail, error, cancelled, skipped, and unknown have explicit handling.
- [ ] Required checks are synchronized with branch protection/merge policy.
- [ ] Check summaries list pass/fail conditions and link to reports.

### Inline feedback

- [ ] Annotations come from the report of the exact revision.
- [ ] File paths and lines/ranges are valid within the current diff.
- [ ] Comments explain the issue, impact, trigger condition, and remediation.
- [ ] Advisory and blocking findings are distinguished.
- [ ] Duplicate findings are deduplicated; old comments have a clear lifecycle.
- [ ] Metrics without specific line locations are shown in summaries/reports.

### Operations and security

- [ ] New pushes/rebases trigger re-runs of necessary checks on the new SHA.
- [ ] Skipped checks have valid justification and do not stall required checks unexpectedly.
- [ ] Reruns and multiple workflows do not improperly overwrite statuses.
- [ ] Bots use least privilege; tokens and sensitive data never appear in comments/logs.
- [ ] Logs, run IDs, analysis IDs, and troubleshooting steps exist for wrong statuses/comments.
- [ ] Findings are closed only with evidence from a fresh report.

Commit statuses and status checks indicate how far a revision has been verified and whether mandatory conditions pass. Inline review comments deliver feedback to exact code locations so developers can understand and fix issues. When both are tied to the exact SHA, follow a clear lifecycle, never confuse errors with success, and provide actionable content, PRs become the central place for both quality decisions and the evidence needed to improve code.
