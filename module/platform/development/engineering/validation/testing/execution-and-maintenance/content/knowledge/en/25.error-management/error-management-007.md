# Linking Defects to Tests, Fix Commits, and Verification Evidence

A defect can be considered fully resolved only when the team can answer four questions: which test detected the bug, which code change fixed the root cause, which build or environment contains the fix, and which evidence confirms resolution. If a ticket holds only a bug description and `Closed` status, readers cannot tell which commit fixed it, which tests re-ran, or whether verification ran against the right build.

Linking defects to tests, commits, and evidence establishes a bidirectional traceability chain from detection through verification. This chain supports investigation, reviews, change audits, release risk assessment, and reopening defects if bugs recur. It also helps teams locate affected tests whenever a commit is modified or reverted.

## 1. Goals of bidirectional traceability

Traceability is more than pasting a ticket URL into a pull request. Each link must capture a concrete, verifiable relationship:

- Which test or run detected the defect?
- Which test case reproduces the defect prior to the fix?
- Which pull request and commit changed source code or configuration?
- Which build incorporated that commit and to which environment was it deployed?
- Which tests retested the original bug and which ran regression?
- Which artifacts, reports, or logs prove the outcome?
- If the bug returns, can we trace backward from the defect to the change and prior verification?

Bidirectional traceability means navigating from a defect to related tests, commits, builds, and evidence, as well as from any test or commit to affected defects, requirements, and verification runs. Maintain links in both directions instead of relying on one-way links inside ticket prose.

## 2. Linkage model from detection to verification

A common chain contains the following entities:

```mermaid
flowchart LR
    T[Test case] --> R[Test run / attempt]
    R --> D[Defect]
    D --> P[Pull request]
    P --> C[Commit / change]
    C --> B[Build / artifact]
    B --> E[Deployment environment]
    E --> V[Retest and regression]
    V --> A[Verification evidence]
    A --> D
```

Real-world relationships can be many-to-many. One defect may be detected by multiple tests; one pull request may fix multiple defects; one commit may be verified across multiple builds; one build may deploy to multiple environments. Therefore, never pack all relationships into a single text field. Use stable IDs, structured links, or junction records per entity.

| Entity | Identifier to store | Role in traceability |
|---|---|---|
| Defect | Defect key/ID | Bug record and disposition decisions |
| Test case | Stable test ID | Reusable scenario for detection or verification |
| Test execution | Run ID, test execution ID, attempt | Specific execution under defined configuration |
| Pull request | PR/MR ID and URL | Reviewed and discussed change |
| Commit | Full commit SHA | Immutable source code state under test |
| Build | Build ID, artifact digest, or image digest | Packaged software built from exact source |
| Deployment | Deployment ID, environment, timestamp | Where and when a build entered service |
| Evidence | Artifact ID/URL, report, trace, screenshot | Retest and regression proof |

## 3. Binding test cases and test runs to defects

A test case and a test run are distinct concepts. A test case describes a scenario runnable many times; a test run is one execution against a specific build, environment, and configuration. A defect should link to both the test case and the detecting run.

Test case metadata should include:

- A stable `test_id` that survives display renames or file moves where supported by the runner.
- Test name and description of verified behavior.
- Related requirements, acceptance criteria, or business flows.
- Component, API, browser, or platform in scope.
- Test role: defect detection, defect retest, or regression.

Test run metadata should include:

- `run_id`, `test_execution_id`, and attempt/retry number.
- Commit SHA, build ID, branch, and pipeline/job URL.
- Environment, browser/version, OS, locale, timezone, and relevant feature flags.
- Timestamp, worker, shard, seed, and fixture data.
- Test status, expected/actual, and reason code.
- Links to JUnit/JSON reports, logs, traces, screenshots, or videos.

When opening a defect from a test failure, link to both the test case and the specific execution. If a failure occurred on one attempt and passed on retry, retain both failing and passing attempts. A passing retry never replaces initial failure evidence.

Example test section inside a ticket:

```text
Defect: QA-1842
Test ID: profile.save.unicode-name
Test execution ID: run-4821/profile.save.unicode-name/attempt-0
Run ID: run-4821
Commit under test: 4b82d3... (full SHA in CI metadata)
Build: web-staging-2026.12.11.4
Environment: staging
Browser: Safari 18.x / iOS
Result: fail
Failure phase: assertion
Evidence: artifact://run-4821/test-results/profile-save/trace.zip
```

IDs above are illustrative. Always use real IDs and URLs issued by your ticket tracker, runner, and CI; never fabricate link-like strings without backing resources.

## 4. Linking defects to pull requests and fix commits

A pull request captures change intent and review history; a commit SHA identifies exact code content. Store both, because a PR may span multiple commits, get squashed, or be updated after review.

When opening a bugfix PR:

1. Reference the defect ID in the title, description, or metadata per repository convention.
2. Describe the confirmed root cause and how the change resolves it.
3. List new or updated tests reproducing the defect before the fix.
4. Note expected regression scope and residual risks.
5. Link the ticket to the PR/MR and vice versa.
6. After merge, record the actual commit SHA landed on the target branch.

Example PR body:

```text
Defect: QA-1842

Root cause:
Unicode name normalization stripped diacritics in one profile-update branch.

Changes:
- Preserve Unicode characters during normalization.
- Add unit tests for accented names.
- Add integration test for profile update API.

Verification:
- Test profile.save.unicode-name
- Validation and profile API regression
- CI run: <pipeline-URL>
```

Never treat an opened or merged PR as proof the defect is fixed in the target verification environment. A PR can be closed unmerged, a commit may not be deployed yet, or a deployment may run a different artifact. Traceability must record every link explicitly.

### Handling squash, rebase, and cherry-pick

Commit SHAs change when history is squashed or rebased. Record the final commit SHA that actually landed on the target branch after merge, not just a transient PR-branch SHA. If backported or cherry-picked to a release branch, record both original and backport SHAs along with their relationship. When a single PR addresses multiple defects, note which commits or files correspond to each defect if feasible.

## 5. Connecting commits to builds and deployments

A commit proves only that source code changed. To prove a fix exists in a test environment, link the commit to a specific build and deployment.

Build metadata should include:

- Build ID or pipeline run ID.
- Full commit SHA and source branch/tag.
- Artifact or container image digest.
- Dependency versions or lockfiles where needed for reproducibility.
- Build timestamp and CI step outcomes.
- Links to build logs and artifacts.

Deployment metadata should include:

- Deployment ID.
- Deployed build ID and artifact/image digest.
- Target environment, such as test, staging, or production.
- Start/end timestamps and deployment status.
- Relevant configurations or feature flags.
- Actor or automation initiating deployment.

Checking artifact digests prevents confusing two builds built from the same commit with differing configs or dependencies. For container images, store immutable image digests instead of mutable tags that can be overwritten. When promoting builds across environments, keep the same artifact identity to prove staging and production received the exact tested package.

## 6. Linking retest and regression evidence

Retest confirms the original defect is fixed. Regression verifies related features remain unaffected. Tickets should distinguish these two types of evidence.

### Retest evidence

Record at minimum:

- Verified defect ID.
- Test ID and test execution ID.
- Build/commit/artifact tested.
- Execution environment and configuration.
- Result, timestamp, tester or job.
- Post-fix expected/actual observations.
- Links to reports and supporting artifacts.

### Regression evidence

List executed related tests, each test's status, and reasons for any unexecuted tests. Scope should cover the modified component, callers, API contracts, relevant browsers/roles, and high-risk adjacent features. If any test is `skipped`, `blocked`, or `aborted`, explain its impact on the defect-closure decision.

Example verification table:

| Type | Test ID | Build | Result | Evidence |
|---|---|---|---|---|
| Retest | `profile.save.unicode-name` | `web-stg-1842` | Pass | Report + trace |
| Regression | `profile.save.validation` | `web-stg-1842` | Pass | JUnit |
| Regression | `profile.search.unicode` | `web-stg-1842` | Pass | Report |
| Regression | `profile.edit.safari` | `web-stg-1842` | Blocked | Environment health check |

The example shows a blocked regression test. The verifier must decide whether missing Safari coverage is acceptable or whether to wait for environment recovery before closing. Never omit that row from the report merely to create the illusion of a 100% green regression run.

## 7. Storing evidence for durable retrieval

Artifacts must reside in storage with appropriate access permissions and retention. Ephemeral URLs or local paths on deleted workers do not provide durable traceability.

Common evidence types include:

- JUnit/XML, JSON, or HTML test reports.
- Runner and relevant service logs.
- Browser traces, screenshots, and videos.
- Request/response metadata, request IDs, correlation IDs, and trace IDs.
- Build manifests, commit SHAs, and artifact digests.
- Deployment records and health checks.
- Timestamped retest/regression results.

Tie each artifact to `run_id`, `test_execution_id`, or defect ID for easy lookup. Use stable naming, never overwrite artifacts from prior runs, and keep initial failure evidence even when retries pass. Across multi-browser or sharded pipelines, include job/browser/shard in artifact names to avoid collisions.

Configure retention according to organizational policy and defect lifecycles. Open tickets or high-severity defects may require longer retention than routine pull-request runs. If artifacts approach expiry, archive long-lived references or note expiry dates so investigators can pull evidence in time. Avoid hoarding raw videos and HAR dumps indefinitely without bounds.

## 8. Linkage record model

Traceability relationships can live inside tickets, test management systems, or JSON metadata. Example consolidated record:

```json
{
  "defect_id": "QA-1842",
  "test_links": [
    {
      "test_id": "profile.save.unicode-name",
      "test_execution_id": "run-4821/profile-save/attempt-0",
      "run_id": "run-4821",
      "role": "found-by",
      "status": "fail"
    },
    {
      "test_id": "profile.save.unicode-name",
      "test_execution_id": "run-4910/profile-save/attempt-0",
      "run_id": "run-4910",
      "role": "retest",
      "status": "pass"
    }
  ],
  "pull_requests": [
    {
      "id": "PR-731",
      "url": "<pull-request-url>",
      "merged_commit": "<full-commit-sha>"
    }
  ],
  "builds": [
    {
      "build_id": "web-stg-1842",
      "commit_sha": "<full-commit-sha>",
      "artifact_digest": "sha256:<digest>"
    }
  ],
  "deployments": [
    {
      "deployment_id": "deploy-stg-918",
      "environment": "staging",
      "build_id": "web-stg-1842"
    }
  ],
  "verification": {
    "status": "verified",
    "retest_evidence": ["<artifact-url>"],
    "regression_run_id": "run-4910"
  }
}
```

This structure is illustrative, not a mandatory schema for any single tool. Replace placeholder values with system-generated IDs and URLs. In practice, test runs, PRs, builds, and deployments can reside in separate records linked by ID. Avoid manually duplicating metadata across systems when CI and VCS integrations can sync it automatically.

## 9. End-to-end workflow from defect to closure

A practical team workflow:

1. **Detection:** test runner logs test ID, run ID, attempt, commit, build, environment, and artifacts.
2. **Defect creation:** ticket records reproduction steps, expected/actual, severity/priority, and link to the failing test execution.
3. **Triage:** confirm product defect, component, owner, and impact scope.
4. **Fix:** PR references defect ID, describes root cause, and adds or updates regression tests.
5. **Review/merge:** record PR ID and final post-merge or cherry-pick commit SHA.
6. **Build:** link commit to build ID and artifact digest.
7. **Deploy:** record deployment ID, target environment, and deployed build.
8. **Retest:** run the detecting test on the new build; save result and artifacts.
9. **Regression:** run related tests; record list and per-test status.
10. **Verification:** QA audits the linkage chain and evidence, moving the defect to Verified/Closed per workflow.

If retest fails, return the defect to active work and link the new attempt. If backported to another branch, create corresponding commit/build/deployment links for that branch. Never use staging evidence to claim production received the fix without verifying matching builds or digests.

## 10. Automating linkage in CI/CD

Manual ID entry invites missing or wrong links. Automate parts of the chain:

- Capture commit SHA, branch, PR number, pipeline ID, and job ID from CI environment variables.
- Enforce defect ID references in PR titles/bodies or commit metadata per repo rules.
- Have test reporters embed `run_id`, `test_id`, `test_execution_id`, and attempt into JSON/JUnit or sidecar metadata.
- Emit build manifests containing commit SHA, artifact digest, and build ID.
- Have deployment jobs record build ID, digest, environment, and deployment ID.
- Have retest jobs upload reports and link artifacts to defects or test management via authorized APIs.
- Run pre-closure checks: PR/commit present, build deployed, and required retest/regression evidence attached.

Do not let CI auto-close defects merely because a retest job turned green without checking build identity, target environment, and regression scope. Automation can suggest `Ready for Verification`; an authorized reviewer confirms closure once evidence suffices.

If commit messages use auto-close keywords, understand your VCS and tracker rules. Merging to the default branch does not mean the fix is deployed or verified. Prefer linking PRs without auto-closing until QA finishes retesting.

## 11. Ensuring link quality and integrity

Wrong or stale links are worse than missing links because they create false confidence. Periodically verify:

- Does the defect ID in the PR exist and match the issue actually fixed?
- Is the commit SHA included in the build submitted for retest?
- Does the deployment's artifact digest match the tested build?
- Did the test execution run on the claimed run and commit?
- Are reports complete with statuses, timestamps, and artifacts?
- Are artifact URLs still accessible with proper read permissions?
- Do closed defects have passing retests and adequate regression scope?
- When retries occurred, is the initial failing attempt still preserved?

When tickets move, projects rename, or artifact stores migrate, update links or maintain redirects. Avoid local workstation paths; use durable IDs and centralized URLs.

## 12. Security and access control for evidence

Logs, traces, screenshots, HAR files, and test payloads may contain tokens, cookies, emails, personal data, or internal URLs. When linking artifacts to defects:

- Sanitize secrets and personal data before upload.
- Never embed tokens or credentials in URLs, filenames, or PR descriptions.
- Restrict ticket and artifact access by role.
- Use synthetic data wherever possible and label sanitized data explicitly.
- Set appropriate retention, especially for sensitive artifacts.
- Verify verifier access rights so links do not fail with permission errors.

Do not attach full database dumps or complete request payloads when only a few fields are needed to reproduce. Evidence should suffice for verification while minimizing exposed data.

## 13. Metrics for evaluating traceability

Monitor linkage health with metrics such as:

| Metric | Measurement | Meaning |
|---|---|---|
| Defect-to-test coverage | Share of defects linked to detecting test ID and execution | Ability to trace back to discovery |
| Defect-to-change coverage | Share of fixed defects linked to PR/commit | Ability to trace code changes |
| Fix-to-build coverage | Share of fix commits linked to builds and artifacts | Ability to identify software packages containing fixes |
| Verification evidence coverage | Share of closed defects with retest and regression evidence | Completeness of verification proof |
| Broken-link rate | Share of unreachable artifact/PR/build links | Durability of storage and links |
| Reopen after close | Share of closed defects reopened | Fix and verification quality |

Define denominators clearly. For example, unfixed defects should not count as missing fix commits; rejected or duplicate defects may be excluded from fix-to-build denominators with explicit justification. Track trends over time and across teams rather than judging individuals on a single metric.

## 14. Pre-closure defect checklist

- [ ] Defect links to the test case that detected it.
- [ ] Initial failing test execution/run ID and attempt are recorded.
- [ ] Ticket records environment, build, commit, and detection evidence.
- [ ] PR references the exact defect ID and describes root cause and fix.
- [ ] Post-merge commit SHA is saved; backports have separate links if applicable.
- [ ] Build ID and artifact/image digest identify the exact package with the fix.
- [ ] Deployment record specifies which environment received the build.
- [ ] Retest ran against the right build with expected/actual and reports saved.
- [ ] Regression lists executed tests, statuses, and reasons for unexecuted tests.
- [ ] Artifacts remain accessible, properly permissioned, and within retention.
- [ ] Evidence is sanitized of secrets and personal data.
- [ ] Authorized reviewer audited the linkage chain before closure.

Linking defects to tests, fix commits, and verification evidence turns bug resolution into an auditable chain. When every entity carries stable IDs, builds and deployments are verified by digest, retest/regression preserve artifacts, and links work in both directions, teams know exactly where a defect was found, which change fixed it, and which evidence proved the fix.
