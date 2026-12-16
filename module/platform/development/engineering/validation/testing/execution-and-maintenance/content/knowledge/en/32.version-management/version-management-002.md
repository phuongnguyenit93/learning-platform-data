# Linking Requirements, Test Cases, Automation, and Results by Version

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, a test result is meaningful only when the team knows the exact version tested, which requirement needed verification, which test case represented that requirement, which automation executed the test, and what evidence was produced. If these links rely only on file names, branch names, or a summary report, the team struggles to prove which requirements a release satisfies, assess impact when requirements change, and retain history when tests are edited.

Versioned traceability means maintaining identified, historical relationships among **requirements**, **test cases**, **automation**, **test executions/results**, and **releases/builds**. Each relationship must have a clear version scope to answer: for this release, which requirement revision applied, which test case revision verified it, which automation script ran, and which result serves as evidence.

## 1. Why Is Versioned Linking Needed?

Testing artifacts change over time. A requirement may be clarified or adjusted; a test case may gain steps or change expected results; automation may be refactored; a product may produce multiple builds for a single release version. If only current links are stored, the history of earlier releases is overwritten and old reports can no longer be explained.

For example, requirement `REQ-PAY-014` originally specified that the system records only one transaction upon receiving a payment webhook. In revision 2, the requirement added handling for delayed webhooks. Test case `TC-PAY-031` was updated to cover duplicate and out-of-order events. Automation `AT-PAY-031` also changed fixtures and assertions. If the release 3.7 report points only to the current test name, readers could mistakenly assume the older version was verified by the new test.

Versioned traceability helps:

- Prove the scope of requirements verified for each release/build.
- Detect new or changed requirements lacking corresponding tests.
- Identify test cases that are outdated relative to the active requirement revision.
- Know which automation actually executed a test case and which script version was used.
- Trace backward from a failure to the related requirement, test, commit, and artifact.
- Compare quality across releases without overwriting historical results.
- Support impact analysis, regression testing, audits, and release decisions.

## 2. Distinguishing Version Types

Do not use a single `version` field for every artifact. Each layer has its own lifecycle and needs an appropriate identifier.

| Version Type | Description | Identifier to Store |
|---|---|---|
| Product/release version | Published or planned product release version | `3.8.0`, release train, or release ID |
| Build/artifact version | A specific build produced from source code and build inputs | Build ID, commit SHA, image digest, artifact checksum |
| Requirement revision | Reviewed/baselined version of requirement content | Requirement ID + revision or immutable revision ID |
| Test case revision | Test case content at the time of verification | Test case ID + revision |
| Automation revision | Script, test code, fixtures, and automation configuration used | Commit SHA or automation package version |
| Test suite version | Set of tests and manifest used in a run | Suite ID + manifest revision |
| Environment version | Combination of OS, runtime, browser, database, and supporting services | Environment ID + image/service digests |
| Test run/execution ID | A specific execution instance | Run ID, job ID, attempt ID |

Release version and build version are not synonymous. A `3.8.0` release may go through multiple builds during bug fixing before release. Conversely, multiple services in a distributed system may be deployed with different artifact versions within the same release train. Reports must identify the exact artifacts actually tested.

If the product uses Semantic Versioning, MAJOR/MINOR/PATCH rules help interpret the degree of API or behavioral change according to project policy. Do not assume every system uses SemVer; use the official release ID or version scheme and store immutable commits/artifacts to distinguish builds.

## 3. Traceability Model from Requirements to Results

The basic traceability chain consists of the following objects and relationships:

1. **Requirement:** requirement or acceptance criterion to verify.
2. **Test case:** scenario, conditions, execution steps, and expected result used to check the requirement.
3. **Automation:** code and configuration that automatically execute a test case or part of a test case.
4. **Test execution:** a test run on a specific build and environment.
5. **Test result/evidence:** status, logs, reports, screenshots, traces, and produced artifacts.
6. **Release/build baseline:** set of requirements, tests, automation, configurations, and artifacts applicable to a version.

```mermaid
flowchart LR
    R[Requirement ID + revision] -->|verified by| T[Test case ID + revision]
    T -->|automated by| A[Automation ID + revision]
    T -->|executed as| X[Test execution]
    A --> X
    B[Release/build baseline] --> X
    E[Environment manifest] --> X
    X --> O[Test result + evidence]
    O -->|traces to| R
```

Relationships are typically many-to-many:

- One requirement can be verified by multiple test cases across different layers.
- One test case can help verify multiple requirements if its content genuinely covers each requirement.
- One test case can have multiple automation implementations, such as running on different browsers or having both automated and manual executions.
- One automation can execute a group of test cases.
- One test case can be executed multiple times across builds, environments, shards, and attempts.

Do not force relationships into a single `requirement_id` column in a test file if that cannot represent many-to-many mappings or change history. Mappings can be stored in a test management tool, versioned metadata, or a dedicated traceability store.

## 4. Standardizing Identifiers

Stable identifiers are the foundation for joining data across tools. Display names may change; IDs must be preserved or have replacement mappings.

Example conventions:

| Object | Example ID | Rule |
|---|---|---|
| Requirement | `REQ-PAY-014` | Never reuse an ID for a different requirement |
| Requirement revision | `REQ-PAY-014@rev3` | Immutable once baselined |
| Test case | `TC-PAY-031` | Stable even when the test file moves |
| Test case revision | `TC-PAY-031@rev5` | Changes only upon managed content changes |
| Automation | `AT-PAY-031` | Identifies the automated implementation |
| Automation revision | commit `a1b2c3d` or package digest | Pinpoints the exact automation code executed |
| Release | `REL-3.8.0` | Release ID per product convention |
| Build | `build-8421` | A concrete artifact, not merely a branch name |
| Test run | `RUN-2026-12-11-042` | Unique identifier for an execution run |

Avoid using test names or file paths as primary IDs because they change during refactoring. If an external system assigns its own ID, store that ID alongside the internal ID and issuing source. Do not regenerate IDs simply because you migrate management tools.

## 5. Building a Requirement Baseline for Each Version

Before test planning, determine the requirement revisions applicable to the release. A release baseline should state:

- Requirement IDs and revisions brought into scope.
- Approval status of each requirement.
- Release version and module/service scope.
- Changes accepted after the baseline was created.
- Requirements excluded from the release and why.
- Approver or requirement management source.

Do not use current requirement text to interpret results of an old release if the revision has changed. When requirements change between two releases, create a new revision and re-evaluate mappings/tests requiring updates.

Example:

| Requirement | Revision in 3.7.0 | Revision in 3.8.0 | Change |
|---|---:|---:|---|
| `REQ-PAY-014` | 2 | 3 | Added delayed webhook handling |
| `REQ-PAY-021` | 1 | 1 | Unchanged |
| `REQ-PAY-026` | — | 1 | New requirement for reconciliation |

In this example, `REQ-PAY-026` was not in the scope of release 3.7.0. It must not be counted as a missing test for the older release when it did not exist in that baseline; conversely, release 3.8.0 requires appropriate mappings and results before release.

## 6. Linking Requirements to Test Cases

Each mapping must state which requirement a test case verifies and to what extent. Do not link solely based on similar names.

Relationship types that can be used:

- `VERIFIES`: the test directly verifies the requirement or acceptance criterion.
- `PARTIALLY_VERIFIES`: the test covers part of the requirement; the uncovered portion must be described.
- `SUPPORTS`: the test supports verification but is not standalone proof.
- `REGRESSION_FOR`: the test was created to prevent a historical defect related to the requirement.
- `NEGATIVE_COVERAGE`: the test verifies prohibited behavior, such as an unauthorized user being unable to access a resource.

For each mapping, also record:

- Requirement ID and revision.
- Test case ID and revision.
- Relationship type and covered scope.
- Applicability conditions: module, environment, configuration, or persona.
- Mapping status: active, proposed, deprecated, or superseded.
- Reviewer and effective time.

If a requirement has multiple acceptance criteria, split mappings to the criterion level when individual criteria must be proven. A composite test may cover multiple criteria, provided its steps and assertions clearly show which criteria are verified.

## 7. Managing Test Cases by Revision

A test case describes its objective, preconditions, data, execution steps, and expected result. When these change, you need to know which revision applied to each release.

A test case should contain at minimum:

- Stable ID and name.
- Requirement/criterion being verified.
- Objective and protected risk.
- Preconditions, data, and initial state.
- Steps or actions to perform.
- Expected result and side effects to check.
- Test level, environment, and dependencies.
- Owner, reviewer, and revision.
- Lifecycle status: draft, active, deprecated, or retired.

When modifying a test case, record the reason for change and its impact on mappings. If expected results change due to a new requirement revision, do not silently overwrite the old test; create a new revision and link it to the corresponding requirement revision. If fixing only typos or metadata that does not affect behavior, policy may allow metadata updates without creating a new content revision, while still preserving audit history.

Do not reuse a test case ID for another purpose. If a test is split into two cases, create new IDs for the new tests and record `split_from`; if merged, record `merged_from` to preserve traceability history.

## 8. Linking Test Cases to Automation

Automation is the implementation that executes a test case. The mapping must show whether automation covers the entire test case or only part of it, on which platforms it runs, and where it is maintained.

An automation mapping should contain:

- Target test case ID and revision.
- Automation ID and revision/commit.
- Framework, runner, and entry point.
- Required environment, browser, runtime, or services.
- Scope of automated assertions.
- Remaining manual portions if the test case is not fully automated.
- Automation owner and active/deprecated status.

Do not mark a test case as automated merely because a related script exists. The script might only verify setup or an intermediate step. Record automation percentage or scope per criterion/step if needed, and count it as automated only when the critical outcomes of the test case are verified automatically.

A test case may be executed manually in an initial release and automated in a later release. History should reflect the change in verification method without losing older manual results.

## 9. Linking Results to the Exact Version Executed

Test results must reference a snapshot of the actual inputs. A minimal result record should link:

- Release version and build/artifact ID.
- Commit SHA or digest of source/artifact.
- Requirement ID/revision in the baseline.
- Test case ID/revision.
- Automation ID/revision if executed automatically.
- Test suite/manifest revision.
- Environment ID and supporting service versions.
- Run ID, job ID, shard ID, attempt, and timestamp.
- Status, duration, error/expected/actual, and evidence references.

Do not overwrite the first attempt's result with retries or results from a newer build. Each execution/attempt is a separate record. Aggregated release status is computed from selected executions according to policy, but reports must still trace back to original attempts.

## 10. Distinguishing Test Status, Execution Result, and Requirement Status

These three status layers answer different questions:

| Layer | Example Statuses | Meaning |
|---|---|---|
| Test case lifecycle | `DRAFT`, `ACTIVE`, `DEPRECATED`, `RETIRED` | Is the test case maintained and in use? |
| Execution result | `PASSED`, `FAILED`, `BLOCKED`, `SKIPPED`, `NOT_RUN`, `INFRA_ERROR` | What was the outcome of a specific execution? |
| Requirement verification | `VERIFIED`, `FAILED`, `PARTIAL`, `NOT_VERIFIED`, `NOT_APPLICABLE` | Is the requirement in the baseline verified per policy? |

An `ACTIVE` test case can fail in a run. A `PASSED` execution does not automatically make a requirement `VERIFIED` if the requirement has multiple mandatory tests and another test has not run. Requirement status `NOT_APPLICABLE` may be used only when scope and exclusion decisions are approved; never use it to hide skipped tests.

If a requirement is verified by multiple tests, an aggregation rule is needed: all mandatory tests must pass, or a representative set per defined criteria. This rule must reside in the test plan/quality gate and be applied consistently.

## 11. Reference Traceability Data Model

For large systems, separate entities and relationships rather than storing everything in one table or test file.

| Entity | Primary Key | Key Links |
|---|---|---|
| `release_baseline` | `release_id` | Product version, scope, build/artifact manifest |
| `requirement_revision` | `requirement_revision_id` | Requirement ID, revision, approval state |
| `test_case_revision` | `test_case_revision_id` | Test case ID, revision, content snapshot |
| `requirement_test_link` | `link_id` | Requirement revision, test case revision, relation, scope |
| `automation_revision` | `automation_revision_id` | Automation ID, commit/package digest, framework |
| `test_automation_link` | `automation_link_id` | Test case revision, automation revision, coverage scope |
| `test_run` | `run_id` | Release/build, suite, environment, start/end time |
| `test_execution` | `execution_id` | Run, test case revision, automation revision, attempt, status |
| `evidence_artifact` | `artifact_id` | Execution, artifact type, immutable URI/checksum |

Mapping tables should support many-to-many relationships and effective status. For instance, one test case revision can link to two requirement revisions; one requirement revision can have multiple test cases. When a mapping is replaced, mark it superseded or record `valid_to` instead of deleting history.

### 11.1. Example Mapping Record

```yaml
requirement_test_links:
  - link_id: LINK-PAY-014-TC031-R3
    requirement:
      id: REQ-PAY-014
      revision: 3
    test_case:
      id: TC-PAY-031
      revision: 5
    relation: VERIFIES
    coverage_scope:
      criteria: [AC-1, AC-2, AC-3]
      environments: [linux-node22, windows-node22]
    status: ACTIVE
    approved_by: qa-payments-lead
    valid_from_release: 3.8.0

test_automation_links:
  - automation_link_id: AUTO-LINK-031-5
    test_case:
      id: TC-PAY-031
      revision: 5
    automation:
      id: AT-PAY-031
      revision: a1b2c3d
    coverage_scope: [AC-1, AC-2, AC-3]
    framework: playwright
    status: ACTIVE
```

This is an illustrative structure. Field names, taxonomy, and revision mechanisms must align with the actual management system. `valid_from_release` identifies from which release a mapping takes effect; for time-bounded mappings, add an end milestone or superseded status.

## 12. Example Result Tied to a Specific Build and Revision

```json
{
  "run_id": "RUN-2026-12-11-042",
  "release": {
    "version": "3.8.0-rc.2",
    "build_id": "build-8421",
    "commit_sha": "a1b2c3d",
    "artifact_digest": "sha256:example-digest"
  },
  "requirement": {
    "id": "REQ-PAY-014",
    "revision": 3
  },
  "test_case": {
    "id": "TC-PAY-031",
    "revision": 5
  },
  "automation": {
    "id": "AT-PAY-031",
    "revision": "a1b2c3d"
  },
  "environment": {
    "id": "linux-node22-postgres16",
    "image_digest": "sha256:env-example"
  },
  "execution": {
    "attempt": 1,
    "status": "PASSED",
    "duration_ms": 1840,
    "started_at": "2026-12-11T03:14:32Z"
  },
  "evidence": [
    "reports/RUN-2026-12-11-042/payments/junit.xml",
    "traces/trace-example"
  ]
}
```

This record pinpoints that requirement revision 3 was verified by test case revision 5, with automation revision tied to the commit and build 8421 artifact. Digest values in the example are placeholders; real systems must store actual checksums/digests or immutable references to artifacts.

## 13. Managing a Baseline for a Release

A release baseline should be created when release scope is locked. It brings together:

- Release version, build candidate, and commit/artifact manifest.
- Approved requirement revisions.
- Applicable test case revisions and mappings.
- Automation revisions and test suite manifest.
- Required environment, configuration, and test data.
- Quality gates, mandatory tests, exceptions, and approval decisions.

A baseline does not necessarily freeze the entire repository. It freezes the identifiers and revisions needed to explain results. If changes occur after baselining, create a new revision or baseline, document the reason, and re-evaluate affected tests.

For release candidates, multiple builds may be produced. Each build needs its own runs and results; the final release report must name the exact approved build/artifact. Do not carry over pass results from an earlier build to prove a later build if code, dependencies, or configuration changed.

## 14. End-to-End Linking Process from Requirement to Tests and Automation

A practical workflow starting when a requirement is received:

1. **Register requirement:** assign stable ID, revision, owner, acceptance criteria, and approval status.
2. **Analyze testability:** determine conditions, data, observable outcomes, and risks.
3. **Create test case:** assign ID, revision, steps, expected result, test level, and environment.
4. **Create mapping:** link each criterion to test cases capable of verifying it.
5. **Review coverage:** identify criteria lacking tests or only partially covered.
6. **Automate:** link the test case to an automation ID/revision and record automated scope.
7. **Integrate with CI:** configure triggers, environments, shards, artifacts, and quality gates.
8. **Create release baseline:** freeze applicable requirement/test/automation revisions.
9. **Execute and store results:** attach build, environment, revisions, and evidence to each run.
10. **Aggregate verification status:** compute requirement and release statuses per approved rules.

```mermaid
flowchart TD
    A[Requirement approved] --> B[Assign ID and revision]
    B --> C[Write test case and expected result]
    C --> D[Map requirement - test case]
    D --> E{Coverage sufficient?}
    E -->|No| F[Add tests or record gap]
    F --> D
    E -->|Yes| G[Link automation and revision]
    G --> H[Create release baseline]
    H --> I[Run tests on build and environment]
    I --> J[Store results and evidence]
    J --> K[Aggregate requirement/release status]
    K --> L[Review quality gate and approve]
```

## 15. Managing Requirement Changes and Impact Analysis

When a requirement changes, do not merely update text. Query mappings to determine:

- Which test cases are verifying the old revision?
- Which acceptance criteria changed or were removed?
- Which automation needs updates due to changed expected results or data?
- Which tests need to be added to cover new criteria?
- Which releases/builds are affected?
- Are prior results still valid for the new requirement revision?

Old results remain valid for the old revision in their corresponding baseline. Do not flip historical results to pass for a new revision merely because the requirement ID stayed the same.

A simple impact table:

| Change | Mappings to Review | Action |
|---|---|---|
| Acceptance criterion added | Requirement revision → test case | Add tests or expand existing tests |
| Expected behavior changed | Test case revision and automation | Update oracle, fixtures, and regression tests |
| API schema changed | Producer/consumer contract tests | Run contract and compatibility checks |
| Data model/migration changed | Data, repository, and workflow test cases | Run migration tests and check existing data |
| Supported environment changed | Test case and environment mappings | Expand execution matrix |
| Requirement removed | Mappings, tests, and release baseline | Mark deprecated/retired after approval |

## 16. Managing Test Case and Automation Changes

Test cases and automation can change independently. For example, a test case remains unchanged while the script is refactored; or the test case updates expected results and automation must follow.

When automation changes, record:

- Commit/package revision and tool/framework version.
- Test case revision being executed.
- Changes to fixtures, test data, and mocks.
- Supported environments and runners.
- Which assertions or verification steps changed.
- Verification results of the new automation compared against the previous version.

If automation breaks while the test case remains valid, do not mark the requirement as no longer needing testing. Temporary manual execution may be used if policy allows, recording the executor and evidence. If only part of a test case is automated, reports must indicate the remaining manual portion.

## 17. Computing Coverage and Verification Status by Version

Do not publish a single "test coverage" percentage without a denominator. Track distinct metrics instead:

**Requirement traceability coverage**:

\[
\frac{\text{Number of baseline requirements mapped to valid tests}}{\text{Total applicable requirements in baseline}} \times 100\%
\]

This metric measures traceability completeness, not whether tests have run or passed.

**Requirement execution coverage**:

\[
\frac{\text{Number of requirements with complete planned executions}}{\text{Total requirements needing verification in baseline}} \times 100\%
\]

A requirement counts as having complete execution only when all mandatory tests/environments in the test plan have valid results. If policy permits a representative test, that policy must be defined upfront.

**Requirement pass rate** can be computed over requirements with a final verdict according to per-requirement aggregation rules. Report failed, partial, blocked, and not-verified requirements separately; do not omit them just to inflate percentages.

**Automation coverage**:

\[
\frac{\text{Number of eligible test cases automated}}{\text{Total test cases eligible for automation}} \times 100\%
\]

The definition of "eligible" must be explicit. A manual test requiring hardware or human judgment may be excluded from the denominator; a test that only automates setup without verifying outcomes does not count as fully automated.

When computing by module, release, or environment, use raw counts and explicit denominators. Do not take a simple unweighted average of module percentages of different sizes when reporting system-wide rates.

## 18. Aggregating Results in a Version Matrix

For systems with multiple modules or environments, use a matrix to view scope and outcomes. Example:

| Requirement | Test Case | Release 3.7.0 / Linux | Release 3.8.0 / Linux | Release 3.8.0 / Windows |
|---|---|---|---|---|
| `REQ-PAY-014@2` | `TC-PAY-031@4` | Passed | Superseded by rev 3 | Superseded by rev 3 |
| `REQ-PAY-014@3` | `TC-PAY-031@5` | Not in baseline | Passed | Failed |
| `REQ-PAY-021@1` | `TC-PAY-044@2` | Passed | Passed | Passed |
| `REQ-PAY-026@1` | `TC-PAY-052@1` | Not in baseline | Passed | Not run |

This matrix illustrates that results must be tied to requirement/test revisions and environments. `Superseded` is not a test failure; it indicates the older mapping/revision is no longer the active mapping for the newer release. `Not in baseline` differs from `Not run`: the former is out of scope, whereas the latter is in scope but lacks an execution.

In real reports, each cell should link to a run ID and evidence. When multiple attempts exist, display the aggregated status per policy while still allowing drill-down into attempt history.

## 19. Traceability-Based Quality Gates

Quality gates should check completeness and validity of the traceability chain, not just pass counts.

Conditions that can be enforced:

- All mandatory requirements in the release baseline have approved revisions.
- Every mandatory requirement maps to active, non-superseded test cases.
- Every critical criterion has verification evidence or an approved exception.
- Executed test cases reference the correct revisions.
- Automation results reference the exact automation revision and build/artifact.
- Mandatory environments, shards, and tests have valid reports.
- No critical requirement is failed, blocked, or not verified outside policy.
- Quarantined/skipped tests are displayed separately with owner, reason, and expiration.
- Evidence is stored immutably or has verifiable checksums/URIs.

If a requirement has a mapping but tests have not run, traceability coverage may be 100% while execution coverage is unmet. Gates must check those two conditions separately. If tests passed on a different build than the released build, those results do not prove the final artifact was verified.

## 20. Organizing Evidence and Auditability

Evidence should be stored with sufficient metadata to reconstruct results:

- Run ID, execution ID, and attempt.
- Requirement/test/automation revisions.
- Release version, build ID, commit SHA, and artifact digest.
- Environment manifest, runner, runtime, and service versions.
- Timestamp, timezone, status, duration, and error details.
- Raw reports, logs, traces, screenshots/videos, and test data references.
- Executor or automation identity.
- Review decisions, exceptions, and approvals.

Retain original artifacts per retention policy. If reports are transformed or aggregated, record the converter version and link back to the source. Do not store unnecessary secrets, tokens, or personal data in traceability records; use secure references and role-based access control.

A result is auditable only when reviewers can locate source data and understand execution conditions. A "Passed" row in a dashboard without build, revision, and evidence is insufficient to certify a release.

## 21. Managing Distributed Systems and Multiple Service Versions

In multi-service architectures, a release may be a deployment manifest comprising multiple artifact versions. For example, frontend `web-5.4.1`, order service `orders-3.8.0`, and payment service `payments-2.6.3` tested together in an integration run.

In this case, the run must store:

- Release/deployment manifest ID.
- Artifact digest of each service.
- API/event schema versions between services.
- Test cases and contract mappings for producers/consumers.
- Environment and dependency versions.
- Test results per service pair or workflow.

Do not tie results only to the version of the service currently being modified. An integration bug may stem from a specific producer-consumer version combination. A compatibility matrix should show tested combinations, supported combinations, and unverified combinations.

## 22. Traceability Reports and Dashboards

A useful dashboard should support drill-down along multiple dimensions:

1. **By release:** requirement status, test coverage, automation coverage, failed/blocked/not-run items, and quality gates.
2. **By requirement:** revision, acceptance criteria, linked test cases, results, and defects.
3. **By test case:** revision, automation mapping, execution history, environments, and flaky/retry history.
4. **By automation:** commit/package revision, framework, runner, executed test cases, and automation errors.
5. **By build/environment:** artifacts, manifests, test matrix, and per-run results.
6. **By defect:** affected requirements, regression tests, build where detected, and build verifying the fix.

Display `NOT_MAPPED`, `NOT_RUN`, `BLOCKED`, `FAILED`, `PARTIAL`, `PASSED`, `QUARANTINED`, and `NOT_APPLICABLE` distinctly. Colors help differentiate states, but must be paired with text labels and definitions.

## 23. Common Mistakes

- Linking requirements only by test name without storing revisions.
- Using release version in place of build ID or commit SHA.
- Treating test case and automation as the same object.
- Overwriting test results on retry or when a newer release re-runs.
- Using current requirement revisions to interpret old releases.
- Counting mapped tests as executed tests.
- Counting a test case with a setup script as fully automated.
- Ignoring remaining manual steps in a test case.
- Failing to store environment manifests or artifact digests.
- Aggregating results across multiple service versions without preserving the deployment manifest.
- Counting `NOT_RUN`, `SKIPPED`, or `BLOCKED` as pass.
- Deleting old mappings when tests or requirements are replaced.

## 24. Versioned Traceability Checklist

- [ ] Release baseline identifies exact requirement IDs/revisions and applicable scope.
- [ ] Product version, build ID, commit, and artifact digest are distinguished.
- [ ] Requirements and test cases have stable IDs and immutable revisions post-baseline.
- [ ] Each mapping specifies relationship, criteria, scope, and effective status.
- [ ] Test cases describe preconditions, data, steps, and expected results.
- [ ] Automation mappings specify automation ID/revision and automated scope.
- [ ] Remaining manual steps are clearly indicated if a test is not fully automated.
- [ ] Each execution references the exact build, requirement/test revisions, and environment.
- [ ] Retries/attempts are stored separately; initial outcomes are never overwritten.
- [ ] Requirement verification status is aggregated per defined policy.
- [ ] Traceability coverage, execution coverage, and automation coverage are calculated separately.
- [ ] Quality gates verify completeness of mappings, executions, and evidence.
- [ ] Old mappings retain history when requirements/tests change or are retired.
- [ ] Dashboards allow tracing from release to requirement, test, automation, and artifact.
- [ ] Evidence is protected, has provenance, and is accessible per permissions.

Linking requirements, test cases, automation, and results by version enables the team to prove what was tested on the exact released artifact. When each artifact has its own identifier and revision, mappings preserve history, executions tie to builds and environments, and quality gates distinguish mappings from execution outcomes, test reports provide end-to-end traceability from release to requirements and concrete evidence without losing context from prior versions.
