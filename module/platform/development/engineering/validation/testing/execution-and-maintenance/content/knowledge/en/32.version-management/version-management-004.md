# Synchronizing Tests with Release Branches and Patches

A product can be developed on the main branch while simultaneously maintaining multiple release branches and producing patches for deployed versions. When code changes on a branch, related tests must also be synchronized to the right version. If only code is backported without regression tests, defects can return in a subsequent patch. If new tests from the main branch are copied to an older branch without checking compatibility, the tests may fail to build or assert a contract that did not exist in that version.

Synchronizing tests with release branches and patches means managing test source, fixtures, configuration, dependencies, test data, and run evidence aligned with the product's release line. The goal is for every release or patch to have a verification suite matching the actual code, reproducible and traceable.

## 1. Why Must Tests Be Synchronized by Version?

A release branch typically represents a stabilized product line. The main branch continues receiving features and new changes; a release branch accepts only selected bug fixes; a hotfix branch may be created to handle an urgent issue on a deployed version.

If tests do not travel with those changes, the team may encounter:
- Code is backported, but the regression test is not backported.
- New tests use an API or schema that exists only on the main branch.
- A fix on a release branch is not merged forward into the main branch.
- A test is fixed on `main` yet remains flaky on a release branch.
- Test fixtures or migrations are incompatible with the older database version.
- CI runs tests with newer dependencies than the release build environment.
- Release candidate evidence is mistakenly attached to another commit.
- A patch is released without a test confirming the specific bug was fixed.

Proper synchronization lets the team know which tests apply to which version, which tests were added or changed by which patch, and exactly which artifact the test results verify.

## 2. Branch Types and Testing Purposes

Branch names depend on repository conventions. What matters is defining each branch's role and policy for accepting changes.

| Branch Type | Purpose | Expectations for Tests |
|---|---|---|
| Main/trunk | Continuous integration development | Contains tests for current behavior and new changes |
| Feature branch | Developing a feature or change | Has new/updated tests matching the feature code |
| Release branch | Stabilizing a version preparing for release | Accepts only tests matching release scope and approved fixes |
| Maintenance branch | Maintaining a released version | Keeps tests compatible with that version line's code, toolchain, and dependencies |
| Hotfix branch | Urgent bug fix on a specific release | Has regression tests reproducing the bug and checking related impacts |
| Support/LTS branch | Long-term support | Has test suite and environment pinned per support lifecycle |

A repository may use long-lived release branches, immutable release tags, or per-version maintenance branches. Follow the chosen policy and record explicit commits/tags as milestones. Do not infer versions solely from branch names.

### 2.1. Distinguishing Code Branches from Test Suite Versions

In a monorepo, tests are usually versioned alongside source code. Checking out a commit checks out both implementation and tests at that commit.

In a separate test repository model, the test suite may be versioned independently. This requires an explicit mapping among:
- Product release/version.
- Product commit or artifact build ID.
- Test suite tag/commit/version.
- Test framework and dependency set.
- Fixture/schema version.
- Environment profile and service versions.

Do not use a single test branch to verify all releases if the test suite depends on APIs or schemas that vary across versions. Pin the test suite version or maintain a compatibility matrix.

## 3. Identifying the Source of Truth for Each Release

Before synchronizing tests, identify the exact code and artifacts to verify:
- Release branch and commit SHA.
- Release tag if created.
- Build ID or artifact digest.
- Base commit used to cut the release branch.
- List of included patches.
- JDK/runtime and build tool versions.
- Dependency lock/version catalog.
- Database schema/migration level.
- Test suite revision and test configuration.

A commit SHA is a more reliable source identifier than a branch name. Branches move after merges or rebases. Release tags should be protected so they cannot be altered after release.

### 3.1. Release Manifest

A simple manifest can record:

```yaml
release:
  version: "4.8.2"
  branch: release/4.8
  commit: 7ac91e2
  artifact_digest: "sha256:..."
test:
  suite_revision: 7ac91e2
  framework: "JUnit 5"
  profile: release
  fixture_version: "orders-fixtures-18"
environment:
  java: "21"
  database: "PostgreSQL 16"
  image_digest: "registry/test-runner@sha256:..."
validation:
  regression_run: "run-482-rc2"
  result: PASSED
```

This is an illustrative structure. Actual values must come from the pipeline and generated artifacts. If the test suite resides in another repository, `suite_revision` must point to the test repository's commit/tag rather than copying the product commit.

## 4. Rules for Synchronizing Tests When Cutting a Release Branch

When cutting a release branch, confirm the test baseline accompanies the source:
1. Identify the base commit and cut time.
2. Verify new feature tests have been merged into the base.
3. Run build and test discovery on the release branch.
4. Check that fixtures, config, and dependencies are compatible with the release version.
5. Record the test suite revision or commit alongside release metadata.
6. Run baseline regression and save the report.
7. Freeze or protect the branch according to release policy.
8. Tie every test change after branch cut to a specific change or defect.

Do not assume every test on `main` belongs on the release branch. A test for an un-backported feature may not apply. Conversely, tests protecting shared behavior must be retained if that behavior exists on the release.

### 4.1. Verifying Test Discovery After Branch Cut

After creating the branch, verify:
- Test engine and provider still discover tests accurately.
- Tags/filters do not accidentally exclude mandatory tests.
- Test resources and fixtures are packaged.
- Build profile selects the right source sets.
- Integration tests call the right endpoint/service versions.
- No new test references classes or properties existing only on `main`.
- Test report counts and test lists match the baseline.

A green pipeline that discovers zero tests is an invalid result. Record discovered, skipped, disabled, and executed counts for comparison across branches.

## 5. Backporting Code and Regression Tests Together

Backporting brings a change from another branch into a release/maintenance branch. When backporting a bug fix, you normally need to include:
- The fix code.
- Regression tests proving the prior bug and post-fix behavior.
- Required fixtures/test data.
- Config or dependency changes needed for the test to run.
- Related documentation or metadata if required by process.

Do not merely cherry-pick code and rely on `main` tests having passed. Tests on `main` may not run on the release branch or may not verify the older version's behavior accurately.

### 5.1. Controlled Backport Process

1. Identify the fix commit and original issue.
2. Check whether the commit already contains the regression test.
3. Assess whether the test is compatible with the release branch's API/schema.
4. Cherry-pick or apply the changes per repository workflow.
5. Resolve conflicts in both source and tests.
6. Run the new test on the release branch.
7. Run the regression suite per impact analysis.
8. Save the report and link it to the patch/release candidate.
9. Merge-forward the fix and test to `main` or active branches.
10. Verify no duplicate or missing tests across other version lines.

If a test must be rewritten for an older API, document the differences and ensure assertions still verify the same business invariant.

### 5.2. Git Backport Example

```bash
git switch release/4.8
git pull --ff-only
git cherry-pick -x 7ac91e2
git status --short
```

Depending on the repository, commit `7ac91e2` may contain both the fix and the test. The `-x` option records the source commit in the cherry-pick message, aiding traceability. After resolving conflicts, inspect the staged diff before continuing and run the appropriate tests on the release branch.

Do not use this example in place of the organization's branch protection or review processes. If the original commit includes unrelated changes, split the commit or create a reviewed backport commit.

## 6. Choosing Between Cherry-Pick and Merge

| Sync Method | When Appropriate | Points to Watch |
|---|---|---|
| Cherry-pick | Selecting a specific fix/test for a release branch | Produces a new commit SHA; must preserve traceability |
| Merge | Syncing a batch of changes or merging forward per branch strategy | May pull in changes outside release scope |
| Rebase | Keeping linear history on branches where rewriting is allowed | Unsuitable for shared/protected branches if policy forbids rewriting |
| Manual port | Fix/test requires adaptation for older APIs or schemas | Needs review to ensure equivalent semantic behavior |
| Patch file | Applying small changes under emergency procedures | Easy to lose context; must record source and review thoroughly |

No single strategy fits every branch. Shared release branches usually require stable history; hotfixes may use cherry-picks to select exact commits. Regardless of method, record the change source and verify results on the target branch.

## 7. Merge-Forward After a Hotfix

When a hotfix is applied to a release branch, the change usually needs to propagate back to `main` and active maintenance branches. Skipping this step can cause the bug to reappear in the next release.

Conceptual flow:

```mermaid
flowchart TD
    M[Main branch] --> R[Release branch]
    R --> H[Hotfix branch]
    H --> F[Fix code + regression test]
    F --> V[Validate target release]
    V --> P[Release patch]
    F --> MF[Merge-forward to main]
    MF --> N[Next release]
    P --> E[Evidence linked to patch]
```

Merge-forward workflow:
1. Identify the released or approved hotfix commit.
2. Merge/cherry-pick the fix and regression test back to `main`.
3. Resolve conflicts according to current behavior on `main`.
4. Run corresponding regression tests on `main`.
5. Sync to other release branches where the fix applies.
6. Record which branches received the change and which are not applicable.
7. Update defect/patch tracking to prevent duplicate backports.

If `main` already has an equivalent fix implemented differently, copying code verbatim is unnecessary. However, verify that regression tests protect the same invariant and record the corresponding commit.

## 8. Synchronizing Tests When Tests Need New APIs or Differing Behavior

A test written on `main` may call APIs that do not exist on a release branch. Do not force new tests onto an old branch by adding meaningless workarounds.

Options:
- Write the test against the shared contract present in both versions.
- Split tests by version capability.
- Use version-conditional adapters/helpers.
- Maintain separate test source sets per release line.
- Do not backport the test if the behavior does not exist yet, documenting the reason and alternative tests.
- Verify backward compatibility using dedicated contract tests.

### 8.1. Test Compatibility Matrix

| Behavior/API | Release 4.7 | Release 4.8 | Main |
|---|---|---|---|
| Legacy order endpoint | Present | Present | Deprecated |
| New order response field | Absent | Present | Present |
| New pricing rule | Absent | Partial | Present |
| Regression test for legacy flow | Mandatory | Mandatory | Compatibility suite |
| Test for new field | Not applicable | Mandatory | Mandatory |

This table is only an example. Actual matrices should be built from API/schema capabilities and per-version support policies. Non-applicable tests must be marked explicitly rather than mistaken for passes.

## 9. Synchronizing Fixtures, Schemas, and Test Data

Test code may be compatible while fixtures or data migrations are not. When backporting tests, review:
- Schema versions and migrations present in the release branch.
- Whether columns, enums, indexes, and constraints exist.
- Whether seed scripts use new fields.
- Whether snapshots were created from a compatible database version.
- Whether test data uses IDs or formats present only on `main`.
- Whether cleanup is safe against the older schema.
- Whether event payloads or serialized fixtures have the right version.

If a new test depends on a new schema, backport the corresponding migration if it falls within patch scope and is approved. Otherwise, write a test compatible with the release schema or mark it not applicable.

Do not use snapshots from `main` to test a release branch if the snapshot contains newer data or schema. That can cause false passes or failures due to mismatched fixture versions.

## 10. Pinning Dependencies and Toolchains by Release Line

A release branch may use a different JDK, Maven/Gradle, test framework, or browser version than `main`. Tests must run with the matching toolchain.

Record and pin:
- JDK/runtime vendor and version.
- Maven/Gradle wrapper.
- Test framework and provider versions.
- Plugins, annotation processors, and code generators.
- Database/container image digests.
- Browser and driver versions for UI tests.
- Dependency lockfile/version catalog.
- OS/architecture if relevant differences exist.
- Integration dependency service images/versions.

Do not upgrade a release branch's dependencies just to make tests build if doing so expands release scope unintentionally. Evaluate upgrades separately and run compatibility regressions.

### 10.1. Maven and Gradle

Maven wrapper:

```bash
./mvnw -version
./mvnw -pl order-service -Dtest=OrderServiceTest test
```

Gradle wrapper:

```bash
./gradlew --version
./gradlew :order-service:test --tests "com.example.OrderServiceTest"
```

On Windows use `mvnw.cmd` and `gradlew.bat`. Save the wrapper version and JDK version with logs. Do not log only a globally installed Maven/Gradle version if the pipeline actually invokes the wrapper.

## 11. CI Policies by Branch Type

Pipelines should reflect each branch's risk and purpose. Feature branches can run fast tests; release branches need broader regression; hotfix branches should focus on the fixed defect and impacted flows.

| Trigger/Branch | Recommended Checks |
|---|---|
| Pull request to main | Unit, component, contract, and impact-based regression |
| Merge to main | Broader regression and integration smoke |
| Release branch update | Release regression, compatibility, and migration checks |
| Hotfix branch | Defect regression test, impacted suite, and smoke |
| Release candidate tag | Release verification suite, full evidence, and pinned artifacts |
| Maintenance branch | Tests compatible with that version's toolchain/dependencies |
| Scheduled validation | Full suite, compatibility matrix, and test health |

This is a structural suggestion; actual scope should follow release policies and product criticality.

### 11.1. Do Not Use One Filter for All Branches

Test tags or suite selectors may differ across release lines. Avoid a hardcoded filter that skips an older branch's tests or runs new tests on an unsupported version.

Every pipeline should log:
- Branch, commit SHA, and build ID.
- Test suite revision.
- Test selector/filter and rule version.
- Tests discovered, executed, skipped, and disabled.
- Runtime/dependencies/environment.
- Gate result and exceptions if any.
- Artifact/report paths.

## 12. Selecting Regression Scope for Patches

Patches are often small in source size yet can have a large blast radius if modifying shared libraries, security logic, transactions, or schemas.

Select regression scope based on:
1. Original defect and reproduction steps.
2. Modified code paths.
3. Related callers/consumers and contracts.
4. Data and migrations.
5. Config, feature flags, and dependencies.
6. Severity if the bug recurs.
7. Component regression history.
8. Feasibility of running full regression on the target branch.

For a hotfix, minimally include:
- Regression test proving the defect is fixed.
- Negative/boundary tests for related conditions.
- Consumer or contract tests if API behavior changed.
- Integration smoke tests for core business flows.
- Compatibility tests with older versions if the patch alters schemas/protocols.

If full suite execution before release is impossible, document unrun portions, rationale, risks, and compensating checks. Never interpret a passing smoke test as a passing full regression.

## 13. Keeping Test Results Tied to Exact Commits and Artifacts

Test results are valuable only when you know exactly which code they verified.

Each test run should attach:
- Product commit SHA.
- Test source commit SHA or suite version.
- Build ID/artifact digest.
- Release/patch ID.
- Branch and trigger.
- Toolchain and dependency versions.
- Test data/fixture versions.
- Environment image/config.
- Test selection and report.
- Timestamp and attempt ID.

If code changes after tests run, earlier results do not automatically validate the new commit. Re-run affected checks or verify the change does not impact tested scope per policy.

### 13.1. Test Evidence for a Release Candidate

Release evidence should contain:
- Release candidate version and commit.
- Artifact digest.
- Test suite revision.
- List of executed tests and statuses.
- Skipped/quarantined tests with waiver IDs if any.
- Regression scope and selection rationale.
- Environment/toolchain.
- Open defects and risk acceptance decisions.
- Necessary test reports, logs, and artifacts.
- Release approver.

Preserve raw failures from each attempt. If a retry passes, report fail-then-pass explicitly rather than recording a clean pass.

## 14. Handling Test Conflicts During Backports

Test conflicts usually reflect differences in APIs, fixtures, frameworks, or behavior across versions. Do not resolve conflicts by deleting assertions or dropping tests to make builds green.

Process:
1. Read the original test and understand the behavior it protects.
2. Compare implementations in the source branch and target branch.
3. Identify contract/API/schema differences.
4. Choose a porting approach that preserves the invariant to verify.
5. Update fixtures or adapters if needed.
6. Review assertions after resolution.
7. Run the test on the target branch.
8. Verify the test still fails if the defect is reproduced (when verifiable).
9. Document differences relative to the source test.

If the same assertions cannot be kept due to version-specific behavior, split tests by capability or document applicability conditions. Do not use overly broad conditionals that silently skip critical checks.

## 15. Managing Test-Only Changes and Non-Applicable Tests

Not every test change on `main` needs backporting. Examples:
- Tests for new features absent on the release branch.
- Helper refactors used only by tests in new modules.
- New tests depending on a framework version not approved on the release line.
- Tests for behavior removed in older versions.
- Replacement tests for contracts modified post-release.

Decisions not to backport also require traceability:
- Test/change ID.
- Non-applicable branch/version.
- Rationale.
- Alternative test or control.
- Reviewer/owner.
- Links to release notes or issues if applicable.

Do not skip a fix's regression test merely because it lives in a test-only commit. That test may be essential verification evidence for the patch.

## 16. Managing Multiple Concurrent Release Lines

When maintaining multiple versions, keep a branch and sync status matrix:

| Release Line | Branch | Fix Backported | Regression Test | Validation |
|---|---|---|---|---|
| 4.7.x | release/4.7 | Yes/No | Yes/No | Run ID |
| 4.8.x | release/4.8 | Yes/No | Yes/No | Run ID |
| 5.0.x | release/5.0 | Yes/No | Yes/No | Run ID |
| Main | main | Yes/No | Yes/No | Run ID |

Actual tables must record concrete statuses rather than ambiguous checkmarks. If a fix does not apply to a branch, record N/A along with reason and reviewer.

### 16.1. Tracking Patch Propagation

For each defect fix:
- List branches required to receive the fix.
- Record the source commit and corresponding commit on each branch.
- Record the regression test commit or test ID.
- Record conflict/porting decisions.
- Record CI runs and release versions.
- Mark non-applicable branches with reasons.
- Confirm merge-forward completion.

Issue trackers or patch manifests can serve as tracking sources. Do not rely on memory or commit message titles to know how far a patch has propagated.

## 17. Cross-Version Compatibility Testing Strategy

When a product supports multiple API, schema, or client versions, test compatibility intentionally:
- Old consumer with new producer.
- New consumer with old producer if supported.
- New database schema with old application version during rollout.
- New application version with old schema during deployment.
- Event producers/consumers across schema versions.
- Migration upgrades and rollbacks.
- Config defaults across release lines.

Not every version pair needs testing. Select the matrix per compatibility policy and deployment order. Document which pairs are supported, which are unsupported, and why.

### 17.1. Schema Rollout Example

If deployment uses expand-and-contract:
1. First release adds nullable fields or compatible structures.
2. New application reads/writes according to compatibility rules.
3. Backfill data and verify.
4. Consumers are upgraded.
5. Later release removes old fields.

Tests must cover transitional states, not just the final schema. If a release branch can run concurrently with `main` against the same database, test version combinations per deployment policy.

## 18. End-to-End Patch Release Process

An applicable workflow:

1. **Triage defect:** assign defect ID, severity, and affected versions.
2. **Reproduce:** record command, data, config, and bug evidence.
3. **Identify targets:** choose target release branch/tag and base commit.
4. **Write regression test:** demonstrate the bug on the target branch before fixing when feasible.
5. **Fix code:** keep patch scope small and reviewable.
6. **Backport tests:** bring compatible tests and fixtures onto the target branch.
7. **Run impacted regression:** direct tests, consumers, contracts, and critical journeys.
8. **Run release validation:** add migration/compatibility/security checks based on risk.
9. **Save evidence:** tie results to commits and artifacts.
10. **Review and approve:** confirm test scope, known risks, and release notes.
11. **Build patch artifact:** pin commit, version, and checksum.
12. **Merge-forward:** propagate fix/tests to `main` and related release lines.
13. **Post-release monitoring:** watch for defect recurrence and update regression suites.

If a pre-fix regression test cannot be created due to environment constraints or difficulty reproducing, record the reason and provide alternative evidence. Never claim a test reproduced a defect unless it was actually observed.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Backporting code while forgetting tests | Bug can return | Backport fix and regression tests together |
| Running main tests against old releases | Build fails or checks non-existent contracts | Check API/schema compatibility |
| Not merging hotfixes forward | Bug reappears in the next release | Track patch propagation |
| Using only branch name as identifier | Exact tested commit is unknown | Attach SHA, artifact digest, and suite revision |
| Using fixtures from newer versions | Wrong test state or false passes | Pin fixtures/schemas per release |
| Using newer dependencies on release branches | Results do not reflect release toolchain | Pin wrappers and dependencies |
| Resolving conflicts by deleting assertions | Loss of regression protection | Port tests preserving business invariants |
| Filtering out tests silently | False green gate | Log discovered/executed/skipped |
| Not saving first-attempt results | Retries hide failures | Store every attempt separately |
| Not documenting N/A branches | Unclear why fix was not backported | Document rationale and reviewer |
| Test reports not linked to artifacts | Cannot trace release evidence | Store commit and digest in manifest |

## 20. Sample Patch/Test Synchronization Manifest

A manifest can record patch status across branches:

```yaml
change:
  defect_id: BUG-4821
  fix_summary: Prevent duplicate order creation on retry
  source_branch: hotfix/4.8.2
  source_commit: 7ac91e2

targets:
  - branch: release/4.8
    product_commit: 2bf8410
    fix_commit: 7ac91e2
    regression_test: OrderRetryIdempotencyTest
    test_status: present
    validation_run: run-482-rc2
    result: passed

  - branch: main
    product_commit: 5d20a19
    fix_commit: 9c2d4ab
    regression_test: OrderRetryIdempotencyTest
    test_status: adapted
    validation_run: run-main-912
    result: passed

  - branch: release/4.7
    applicability: not-applicable
    reason: "Affected retry implementation was introduced in 4.8"
    reviewed_by: order-service-owner

evidence:
  artifact_digest: "sha256:..."
  test_suite_revision: "9c2d4ab"
  report: "artifacts/BUG-4821/regression-report.xml"
```

This is an illustrative schema. Real values must come from Git, CI, and release metadata. If tests were ported manually, record the new commit and describe differences; do not attach the source commit as if both commits were identical.

## 21. Checklist for Synchronizing Tests with Releases and Patches

**Branches and Source**
- [ ] Branch, commit SHA, and release tag are identified.
- [ ] Product artifact/build ID is identified.
- [ ] Corresponding test suite revision or version is recorded.
- [ ] Test discovery and test selection are verified on the target branch.
- [ ] No unrecorded source/test changes exist.

**Backports and Merge-Forward**
- [ ] Regression tests accompany bug fixes when appropriate.
- [ ] Tests are compatible with target branch APIs, schemas, and dependencies.
- [ ] Conflicts are resolved without removing critical assertions.
- [ ] New tests and impacted regression run on the target branch.
- [ ] Hotfixes are merged forward to `main`/related branches.
- [ ] Non-applicable branches have documented rationale and reviewer.

**Environment and Data**
- [ ] JDK, wrapper, framework, and plugins are pinned.
- [ ] Fixtures, seeds, and schemas match the version.
- [ ] Dependency/service versions are recorded.
- [ ] Test data and cleanup are compatible with the release line.
- [ ] Environment/config are linked to the run.

**Evidence and Release**
- [ ] Reports attach commit SHA, artifact digest, and suite revision.
- [ ] Discovered/executed/skipped/quarantined counts are recorded.
- [ ] First-attempt failures and retries are distinguished.
- [ ] Regression scope and unrun portions are explicitly documented.
- [ ] Known risks, waivers, and approvals are linked.
- [ ] Patch propagation matrix is updated.
- [ ] Artifacts and evidence are preserved for traceability.

Synchronizing tests with release branches and patches ensures each version is verified with matching test source, fixtures, toolchains, and compatible dependencies. During backports, bring appropriate regression tests alongside fixes; after hotfixes, merge forward or record why not applicable. Tie test results to exact commits and artifacts, track patches across each release line, and preserve evidence of every attempt so releases remain verifiable and reproducible.
