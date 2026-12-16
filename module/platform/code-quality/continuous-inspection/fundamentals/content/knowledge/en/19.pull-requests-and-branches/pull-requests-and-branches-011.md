# Platform and Plan Limitations on Branch and Pull Request Analysis

The ability to analyze branches and pull requests (PRs) depends on multiple layers: the source code hosting platform, the CI system, the code quality analysis service, and the active product edition or license plan. A repository may easily run CI pipelines for every branch, yet the analysis service may only support analyzing the main branch under its current plan. Conversely, the service may support PR analysis while the CI platform lacks granted permissions, configured integration, or enabled merge-gating rules.

Therefore, when designing continuous code quality evaluation, verify each layer's capabilities independently. Never assume that because CI runs on a branch, the quality service can store analysis history for that branch; nor treat a displayed PR status as proof that PR analysis ran within the right scope. Understand supported analysis types, edition/plan limits, integration prerequisites, and how results feed into quality gates.

## 1. Distinguishing branch analysis and pull request analysis

These two concepts appear together often yet serve distinct goals.

### Branch analysis

Branch analysis runs on a specific Git branch and stores outcomes as a separate analyzed branch in the quality service. Results can include findings, coverage, duplication, complexity, and quality trends for that branch. The service typically needs to know which branch is the main branch to establish baselines and comparisons.

Branch analysis is useful when teams maintain multiple long-lived development branches, maintenance branches, or release branches. It tracks the health of each independent development line. How the service retains history, compares branches, and caps analyzed branch counts varies by product.

### Pull request analysis (PR analysis)

PR analysis focuses on changes proposed for integration into a target branch. The service needs the source commit, target branch or base commit, diff scope, and new-code baseline. Outcomes typically emphasize new findings, coverage on new code, new duplication, and PR quality gate conditions.

PR analysis helps reviewers answer: does this change introduce new quality problems into the repository? Results can be sent back to the source hosting platform as check statuses, comments, or PR reports. This display capability is commonly called PR decoration or pull request reporting.

### PR analysis and PR decoration are not one single feature

Some products separate the ability to analyze PRs from the ability to display results in the PR UI. A scanner can run and generate reports in CI, yet posting statuses or comments onto the PR requires ALM binding, API permissions, and corresponding plan entitlement. Conversely, the Git platform may show a CI status check that does not prove the quality service evaluated the proper PR scope.

| Aspect | Branch analysis | PR analysis |
|---|---|---|
| Subject | A Git branch | A proposed change for merging |
| Reference point | Branch baseline or history | Merge base, target branch, or PR baseline per tool |
| Focus | Health and trends of the branch | New problems in the changed scope |
| Typical outputs | Branch-level reports, metric history | New findings, new code coverage, PR quality gate |
| UI integration | Branch dashboard | Statuses, checks, comments, or decoration on the PR |
| Common limits | Branch count, history, baseline, analysis volume | PR support, API permissions, lines of code, repo visibility, or edition |

Not all services implement these two features identically. Use the definitions and terminology from the documentation of the exact product in use.

## 2. Multiple independent limitation layers exist

When a branch or PR lacks expected results, the root cause may lie in any of the following layers:

1. **Source code hosting platform (VCS/ALM):** Does GitHub, GitLab, Bitbucket, Azure DevOps, or another platform provide the required PR events, APIs, permissions, and status check mechanisms?
2. **CI system:** Does the runner check out the exact commit, fetch enough Git history, detect source/target branches, and execute the scanner?
3. **Analysis service:** Does the product support branch analysis, PR analysis, PR decoration, and your repository type?
4. **Product plan or license:** Does the active edition, subscription, license, or feature entitlement unlock the needed features?
5. **Project configuration:** Are project key, main branch, ALM binding, tokens, rule profiles, quality gates, and baselines configured accurately?
6. **Repository policy:** Do branch protection, required checks, or merge policies enforce the exact analysis status?

These layers are relatively independent. For instance, GitHub can fire `pull_request` events, CI succeeds, and the scanner uploads reports to the service, yet the service plan lacks PR analysis support. Another case is a service supporting PR analysis whose token lacks repository status-write permissions, leaving results invisible on the PR.

## 3. What do Git platforms and CI provide?

The source hosting platform manages repositories, branches, PRs, and access control. CI runs builds, tests, scans, and publishes results. Each platform uses different names and configs, yet verify these capabilities:

| Capability | Questions to check |
|---|---|
| PR events | Does the pipeline trigger when PRs are created, updated, closed, or synchronized? |
| PR metadata | Does the job receive PR number, source SHA, target branch, and base SHA? |
| Git history | Does checkout provide enough history and merge base per scanner requirements? |
| Tokens and API permissions | Does the job hold permissions to read the repo and write statuses/comments if needed? |
| Status checks | Can the platform receive statuses from CI or the analysis service? |
| Branch protection | Can the exact check be required to pass before merging? |
| Fork PRs | Does the pipeline run safely on fork PRs without exposing sensitive secrets? |
| Monorepos | Are affected projects, modules, or directories scoped accurately for the PR? |

Platforms like GitHub, GitLab, Bitbucket, and Azure DevOps all support CI/PR workflows and check integrations, yet permission names, APIs, events, and branch protection rules differ. Follow your active platform's documentation and verify actual permissions on tokens or service connections.

### CI running does not guarantee PR analysis exists

A pipeline can invoke a scanner on every commit and save reports as artifacts. However, if the scanner receives no PR metadata or the service lacks PR analysis capability, the output may just be a plain branch analysis. In that case, findings may not be classified against the PR's new code and quality gates may use a different baseline.

Therefore, inspect scanner logs and input parameters to verify the actual analysis type. Never rely solely on a job name like `pull-request-quality` or the fact that a PR event triggered the pipeline.

## 4. Which features can editions and plans restrict?

Code quality services may offer multiple editions or plans. Capabilities and limits can differ across self-hosted installations, cloud offerings, free tiers, paid tiers, or enterprise licenses.

Capabilities commonly requiring verification include:

- **Branch analysis:** Does it support analyzing multiple branches beyond the main branch?
- **PR analysis:** Can it analyze changes per PR and compute new findings?
- **PR decoration:** Can it post statuses, comments, or reports directly onto PRs?
- **Repository visibility:** Does it support private, organization, or project repos per account tier?
- **Scale limits:** What are limits on lines of code (LOC), projects, branch counts, scan counts, storage, or concurrency?
- **History and retention:** How long are metrics, findings, and branch results retained?
- **Advanced rules and governance:** Are policy governance, portfolios, security reporting, or advanced quality gates included?
- **Integration support:** Are specific ALM platforms, monorepos, or multi-instance setups supported?

Do not assume every product shares the same restriction model. Some gate features by edition or license; cloud services may meter by subscription, organization, LOC, or quotas; some cap project or analysis counts. Plan names and feature matrices can also change over time.

### Never guess entitlements from plan names alone

Names like Free, Community, Developer, Team, Enterprise, or Cloud do not carry uniform meanings across vendors. Even within a single product, quota calculation and edition names can evolve across versions. Verify using:

1. Official feature matrix documentation for the exact product and version.
2. Organization subscription, license, or entitlement administration pages.
3. Active server and plugin configurations deployed in your environment.
4. Contracts or administrator confirmation when features depend on organizational licensing.
5. A non-production test project trial to confirm real behavior.

Never treat observations from a different product or edition as proof for your active plan.

## 5. Capability verification matrix before designing pipelines

Before committing to a PR quality gate, build a matrix for your exact environment.

| Required capability | Git/CI platform | Analysis service / plan | Verification evidence |
|---|---|---|---|
| Trigger on PR | PR events and source/target metadata | Scanner recognizes exact PR analysis mode | CI logs and scanner parameters |
| Identify diff | Exact SHA checkout, base branch fetched, sufficient history | Service supports PR analysis with matching baseline | Source SHA, base SHA, merge base, and file list |
| Branch analysis | Pipeline runs on target branches | Edition/plan supports branch analysis | Project view or logs showing branch key/name |
| PR analysis | CI can invoke scanner on PRs | Edition/plan supports PR analysis | Dedicated PR outcome, new findings, and gate details |
| PR decoration | Token has status/comment write access | ALM integration licensed and configured | Status or comment posted on PR |
| Required checks | Branch protection/merge policy enforces checks | Gate emits meaningful, stable statuses | PR blocked when required check fails |
| History and metrics | Artifact/run history retained | Plan retains required history | Past run results remain accessible |
| Scale | CI runners and quotas meet load | LOC, project, branch, or scan quotas suffice | Usage page, quota logs, and processing times |

This matrix prevents confusing "can run scanner" with "fully supports PR analysis." If any capability lacks evidence, mark it unverified and assign an owner to confirm.

## 6. How to read a vendor feature matrix

When checking edition or plan docs, do not search only for the keyword "branch." Verify exact behavior and conditions:

- Does the item refer to branch analysis, PR analysis, or PR decoration only?
- Are target branches other than the main branch supported?
- Are PRs from forks or private repositories supported?
- Does it require ALM binding via app, webhook, OAuth, or dedicated tokens?
- Is the feature capped by LOC, project count, branch count, or retention duration?
- Does it apply to your self-hosted server version or only cloud offerings?
- Are minimum scanner, plugin, or server versions required?
- Do concurrency or quota limits throttle PR feedback times?

A blurb reading "supports pull requests" might not clarify whether it merely imports PR statuses or performs fresh diff analysis. Read configuration guides and sample outputs to understand completely.

### Distinguish three levels of confirmation

1. **Feature availability:** the vendor documents that the edition/plan includes the feature.
2. **Configuration readiness:** the organization configured ALM binding, permissions, projects, and scanners properly.
3. **Operational verification:** an actual PR produced the right analysis type, commit binding, scope, and policy-compliant status updates.

Only when all three hold should teams rely on that feature as a mandatory merge condition.

## 7. Examples of platform and plan limitations

The scenarios below are illustrative only and do not assert any specific vendor's edition matrix.

### Scenario A: CI supports PRs yet service analyzes only the main branch

The Git platform fires PR events and CI runs builds and tests successfully. The scanner runs, yet the active service tier supports only main branch analysis. Outputs may be saved as CI artifacts while the service creates no separate PR analysis and does not classify findings by PR new code.

How to handle:

- Verify branch/PR analysis capabilities of your edition or plan.
- Do not treat main-branch reports as PR analysis results.
- Keep running tests, linters, and local checks executable in CI.
- If service-level PR quality gates are needed, evaluate upgrading plans or adopting an organization-approved alternative analyzer.

### Scenario B: Service supports PR analysis yet lacks status-write permissions

The scanner analyzes the PR properly and the quality gate finishes on the service. However, the token only has read access to the repository, preventing the service from posting statuses or comments onto the PR.

How to handle:

- Inspect ALM binding and app/token permissions.
- Grant least-privilege write permissions for checks/statuses per platform docs.
- Verify PR events and repository/project identifiers match.
- Re-run a test PR and confirm statuses bind to the exact commit.

This is a configuration/permissions gap, not necessarily an edition limit.

### Scenario C: Branch analysis exists yet branch count or volume is capped

The team wants to track multiple long-lived release branches. The service supports branch analysis, yet the plan or license caps branch counts, code volume, or projects. Exceeding limits can cause analyses to be rejected, discarded, or lose historical retention.

How to handle:

- Check quotas and how the vendor meters limits.
- Prioritize the main branch and actively maintained branches genuinely needing tracking.
- Define branch cleanup policies for retired branches per product guidelines.
- Do not delete projects or history without understanding impacts on reporting and auditing.
- Forecast usage from actual LOC, project counts, branch counts, and scan frequency.

### Scenario D: PR decoration exists without a mandatory gate

The PR shows comments or quality summaries, yet the repository does not require that status to pass before merging. Reviewers can see findings while the workflow still permits merges.

How to handle:

- Verify which status check is emitted and who owns it.
- Configure branch protection or merge policies to require that exact check.
- Verify behavior on scanner errors, timeouts, or missing reports.
- Never allow "pending" or "skipped" states to be treated as "passed."

## 8. Designing workflows when a feature is unsupported on the active plan

If the service lacks support for an analysis type, teams should adopt an explicit workflow and document its boundaries. Never simulate PR results by renaming a standard branch analysis.

Options to consider:

1. **Maintain main branch analysis:** continue monitoring overall main branch health while using CI for tests and independent PR checks.
2. **Use another tool for PRs:** adopt a diff- or PR-capable tool after reviewing integration compatibility and security policies.
3. **Upgrade edition/plan:** if PR or branch analysis is mandatory, evaluate cost, quotas, and required entitlements.
4. **Limit tracked branches:** analyze only long-lived branches genuinely needing tracking when branch counts or quotas are tight.
5. **Use controlled internal checks:** rely on lint, unit tests, coverage, and CI reports during review while explicitly stating they do not replace service-level PR analysis.

Each option needs acceptance criteria and an owner. When PR quality gates are unavailable, branch protection can still enforce other CI checks, provided they are not named or presented as full PR analysis replacements.

## 9. End-to-end verification flow for branch/PR integration

A controlled trial confirms the entire chain from Git to the analysis service.

1. Pick a test repository and a PR with small, observable code edits.
2. Verify active edition/plan/license and entitled features.
3. Configure ALM binding, check project binding, and verify token permissions.
4. Configure CI to receive exact PR number, source SHA, target branch, and base SHA.
5. Check out enough Git history; verify merge base and changed file list.
6. Run the scanner in PR or branch mode per product docs.
7. Inspect logs to confirm actual analysis mode, project key, branch/PR key, and config used.
8. Open the analysis service and confirm results belong to the exact PR or branch.
9. Check new findings, coverage, duplication, complexity, and quality gate in scope.
10. Verify the PR receives statuses or decoration if supported.
11. Test a gate-failure case in the test repo to verify merge policy blocks properly.
12. Save evidence including commit SHA, CI run, scanner version, edition/plan, and results.

### Verification diagram

```mermaid
flowchart TD
    A[Select test repository and PR] --> B{Does current plan support PR analysis?}
    B -->|No| C[Choose fallback option or upgrade plan]
    B -->|Yes| D[Check ALM binding and permissions]
    D --> E[CI checks out exact commit and sufficient Git history]
    E --> F[Run scanner in PR mode]
    F --> G{Does service create properly scoped PR result?}
    G -->|No| H[Inspect metadata, config, and logs]
    H --> E
    G -->|Yes| I{Is PR decoration supported and configured?}
    I -->|Yes| J[Verify status/comment on PR]
    I -->|No| K[Evaluate results in dashboard/CI]
    J --> L[Check quality gate and merge policy]
    K --> L
    L --> M[Record evidence and document support scope]
    C --> M
```

## 10. Configuring scanners and pipelines for the right analysis type

Parameter names vary across tools. Some scanners accept flags like project key, branch name, pull request key, target branch, and report paths; some integrations auto-detect metadata from the CI provider. Use parameters supported by official docs for your deployed version.

Conceptual configuration example:

```text
# Branch analysis (illustrative parameters)
scanner \
  -Dproject.key=order-service \
  -Dbranch.name=release/2.x

# Pull request analysis (illustrative parameters)
scanner \
  -Dproject.key=order-service \
  -Dpullrequest.key=247 \
  -Dpullrequest.branch=feature/payment \
  -Dpullrequest.base=main
```

These parameter names merely illustrate the distinction between the two analysis modes; they are not universal syntax across scanners. Some products disallow specifying branch or PR analysis across all editions. Some CI integrations auto-detect metadata and require omitting manual flags. Passing wrong or conflicting flags can make the scanner emit the wrong analysis type.

### Avoiding duplicate project and branch keys

When branch analysis is supported, follow the tool's stable branch naming conventions. When PR analysis is supported, use the platform-supplied PR key rather than fabricating fake branch names. Avoid creating multiple project keys for the same repository to bypass edition limits; doing so fragments history, metrics, and governance permissions.

## 11. Assessing the impact of limitations on quality gates

A quality gate is meaningful only when evaluating the right object and data. If a project lacks PR analysis, a passing main-branch gate does not prove the current PR meets new-code criteria.

Before making a gate a required check, verify:

- Is the gate evaluated on PRs, branches, or only the main branch?
- Do coverage conditions apply to new code or the entire project?
- Which baseline classifies findings as new?
- Does the active edition/plan support that gate?
- Do statuses sent to the PR accurately reflect `passed`, `failed`, `pending`, `skipped`, or analysis errors?
- Does branch protection require the right check from the right status publisher?
- When quotas run out, licenses expire, or connectivity drops, does the pipeline fail closed or fail open?

For checks guarding merges, define missing-result behavior explicitly. When a mandatory step has not run or analysis is unfinished, status must never be interpreted as pass. Fail-open vs. fail-closed policies must weigh availability, risk tolerance, and organizational incident procedures.

## 12. Monitoring changes in plans, licenses, and quotas

Product entitlements can shift when an organization upgrades, downgrades, expires a license, changes subscriptions, or exceeds quotas. These shifts can affect active pipelines without a single line of source code changing.

Maintain tracking records for:

- Product name, deployment model, and server/cloud version.
- Active edition, plan, or license and expiration date if applicable.
- Confirmed branch analysis, PR analysis, and PR decoration capabilities.
- Limits on LOC, projects, branches, analyses, concurrency, and retention where applicable.
- Administrators or teams owning ALM bindings and licenses.
- Last feature-matrix review date and renewal timeline.
- Alerts for quotas, license expiration, or entitlement changes.

When plans change, re-verify open PRs and long-lived branch pipelines. Do not wait until a release branch stops receiving analysis to realize a feature became restricted.

## 13. Checklist before committing to branch or PR analysis support

- [ ] Git platform, CI provider, and analysis service are clearly identified.
- [ ] Branch analysis, PR analysis, and PR decoration are distinguished.
- [ ] Edition/plan/license is verified against the official feature matrix and admin console.
- [ ] Support for private repos, forks, monorepos, and specific ALM platforms is confirmed.
- [ ] Quotas for LOC, projects, branches, analyses, concurrency, and retention are verified if applicable.
- [ ] CI receives exact source SHA, target branch, base SHA, and PR key.
- [ ] Git history and merge base suffice for accurate scoped analysis.
- [ ] Scanner logs confirm exact analysis mode and project/branch/PR identity.
- [ ] ALM binding and tokens hold least-privilege required permissions.
- [ ] Findings, coverage, duplication, complexity, and quality gates belong to the exact analysis subject.
- [ ] PR decoration is verified separately from analysis capability.
- [ ] Branch protection requires exact status checks and never treats pending/skipped as passed.
- [ ] Operational fallback exists when entitlements are missing, quotas exhaust, or services go down.
- [ ] Verification evidence and feature ownership are documented.

Platform and plan limitations on branch or pull request analysis must be evaluated across the entire chain from Git platform and CI to the analysis service and product tier. By cleanly distinguishing branch analysis, PR analysis, and PR decoration, verifying entitlements, integration permissions, quotas, and Git scope, teams can design quality gates grounded in actual capability and avoid merge decisions built on unsupported or unverified outputs.
