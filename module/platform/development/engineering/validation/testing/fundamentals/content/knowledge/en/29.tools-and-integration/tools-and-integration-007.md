# Versioning Test Code Alongside Product Code

> **Chapter:** Tools and Integration  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing foundations from distinguishing error, defect, and failure through verification, validation, and test levels and types; designing test cases; preparing data and environments; choosing manual vs. automated testing; defect reporting; and risk-based coverage evaluation.

## 1. Why Must Test Code Be Versioned Alongside Product Code?

A team is developing a ticketing service. A new commit changes seat-hold expiry from 10 minutes to 5 minutes and renames the API response field from `holdExpiresAt` to `expiresAt`. Product code is updated, yet the test suite still uses old fixtures, old assertions, and the old schema. CI turns red. One teammate temporarily disables the test to unblock merging; another runs tests on a separate branch and sees green. Nobody knows anymore which result reflects the build slated for release.

Another problem surfaces after release: the production artifact was built from commit A, while the test report was generated from commit B. The report reads “all tests passed,” yet it fails to prove the released artifact was tested. Without linking tests, sources, dependencies, fixtures, migrations, and artifacts, the team cannot reconstruct quality evidence.

**Versioning test code alongside product code** means storing, modifying, reviewing, tagging, and tracing test code through a version-control workflow that links directly to product code. The goal is ensuring every test result can answer: which tests ran, against which source/build, with which dependencies and data, under which configuration, and producing which artifacts.

Test code is part of the engineering system:
- It specifies expected behavior.
- It depends on APIs, schemas, fixtures, test runners, and environments.
- It requires code review, change history, ownership, and compatibility rules.
- It can contain bugs, flake, drift out of date, or produce misleading results.
- It must be re-runnable to investigate and reproduce evidence.

Versioning test code keeps tests and products synchronized, though it does not guarantee test quality by itself. Quality also depends on oracles, data, stability, scope, and result interpretation.

### Learning Objectives

After this lesson, learners will be able to:
- Explain why test code, fixtures, contracts, and test configs require version control.
- Choose between organizing tests in a monorepo vs. a separate repository.
- Design a repository layout that clarifies test ownership and test scope.
- Link test results to branches, commit SHAs, builds, and release artifacts.
- Manage branches, pull requests, reviews, and test updates alongside product changes.
- Version fixtures, contracts, dependencies, and database migrations.
- Track flaky test history, quarantine records, and restoration decisions.
- Apply release tags and retain CI artifact provenance.
- Reproduce test results locally and in CI using deterministic environments, commands, and data.
- Detect cases where a test report fails to prove the released artifact was verified.

## 2. What Needs to Be Under Version Control?

More than just test source files belong in version control. A test suite can depend on many types of artifacts.

| Component | Examples | Why version control matters |
|---|---|---|
| Test source | Unit, API, integration, UI tests | History of logic, assertions, and test scope. |
| Test configuration | Runner config, timeouts, tags, environment mappings | Reproduces how tests were executed. |
| Dependency manifest | Package manifest, build file | Tracks library and runner versions. |
| Lockfile | npm/pnpm/yarn lock, Gradle lockfile when used | Pins dependency resolution. |
| Fixtures/factories | Booking data, accounts, initial state | Recreates test preconditions. |
| Contracts/schemas | OpenAPI, event schemas, consumer contracts | Keeps producers and consumers aligned. |
| Migration tests | Schema migrations, seed migrations | Verifies data upgrades. |
| Test helpers | API clients, page objects, assertion helpers | Shows which tests are affected by shared edits. |
| CI definitions | Pipeline workflows, build/test scripts | Documents commands and report generation rules. |
| Test documentation | Runbooks, ownership, test strategy | Explains how to run tests and who owns them. |
| Baselines/snapshots | Visual baselines, performance baselines | Tracks controlled changes over time. |

Do not commit every generated file into Git. Test reports, screenshots, traces, and logs are normally CI artifacts governed by retention policies; small fixtures, contracts, and reviewed baselines belong in the repository. Large or sensitive datasets require dedicated storage with proper access control.

### 2.1. Distinguishing Source from Generated Artifacts

Examples:
- Test source: `booking-api.spec.ts`.
- Contract source: `booking-openapi.yaml`.
- Fixture source: `booking-fixtures.ts`.
- Generated test report: `junit.xml`.
- Generated coverage: `coverage/`.
- Failure screenshots/traces: CI artifacts.

Sources require review and version control. Generated artifacts should be archived by build/run ID, checksum, and retention policy rather than committed to the repository.

## 3. Repository Organization: Monorepo or Separate Repository?

No single layout fits every team. Choose an organization model based on ownership, release cadence, dependencies, access control, and deployment topology.

### 3.1. Monorepo

Product code and tests live in the same repository, often sharing commits and pull requests.

Advantages:
- API and test changes can be reviewed in the same PR.
- A single commit SHA captures both product and test state.
- Easy to run CI on a unified checkout.
- Contract refactorings can update consumer tests simultaneously.
- Reduces the risk of test branches drifting from product branches.

Limitations:
- Large repositories can make CI heavy.
- Team ownership must be explicitly scoped by directory.
- Different test suites may need distinct runners and dependencies.
- Divergent release cadences can add complexity.

### 3.2. Separate Test Repository

Test automation or acceptance suites reside in a dedicated repository and exercise deployed services or applications.

Advantages:
- Test suites can maintain independent cadences and access controls.
- Easier to manage cross-service or multi-product tests.
- Can test multiple API releases/versions.
- Decouples test runner dependencies from the product build.

Limitations:
- Requires pinning exact product versions or environment builds.
- Requires contract compatibility mechanisms.
- Test commits and product commits do not stay automatically synchronized.
- Reports must record both the test repo SHA and product artifact digest.
- Easy to test the wrong environment or build when pointing at mutable endpoints.

### 3.3. Hybrid

Some tests live in the product repo:
- Unit, component, service, and contract tests close to code.
- Migration tests.
- Internal smoke tests.

Some tests live in a dedicated test repo:
- Cross-service E2E tests.
- Consumer journeys.
- Multi-version compatibility suites.
- Independent performance/resilience suites.

Regardless of model, every test run must identify the exact version of both the test source and the product artifact.

## 4. Example Repository Layout

A monorepo can be structured as follows:

~~~text
booking-platform/
├── services/
│   ├── booking-api/
│   │   ├── src/
│   │   ├── tests/
│   │   │   ├── unit/
│   │   │   ├── component/
│   │   │   └── integration/
│   │   └── migrations/
│   └── payment-adapter/
│       ├── src/
│       └── tests/
├── contracts/
│   ├── openapi/
│   ├── events/
│   └── consumer-pacts/
├── test-support/
│   ├── fixtures/
│   ├── factories/
│   ├── clients/
│   └── assertions/
├── e2e/
│   ├── api/
│   ├── ui/
│   └── journeys/
├── test-data/
│   ├── synthetic/
│   └── schemas/
├── scripts/
│   ├── test/
│   └── database/
├── .github/
│   └── workflows/
├── package.json
├── lockfile
└── README.md
~~~

This is an illustrative layout, not a rigid rule. Smaller teams can use simpler structures. What matters:
- Relevant tests sit close to components with clear owners.
- Shared helpers have contracts and code review.
- Contract sources are versioned.
- Migrations and migration tests are linked.
- E2E tests explicitly state dependencies and data setup.
- CI configs are reviewed like code.

### 4.1. Avoid Layouts with Unclear Ownership

One giant `tests/` directory mixing tests across many services makes it hard to:
- Identify reviewers.
- Locate tests impacted by a change.
- Run targeted subsets.
- Distinguish shared fixtures from local fixtures.
- Route failure investigations by component.

Organize by domain/component or test layer with published ownership.

## 5. Test Ownership and Review Responsibilities

Every test needs an owner responsible for its meaning and reliability. The owner is not necessarily the original author; it is the team or role responsible for maintaining it.

### 5.1. Ownership Breakdown

| Category | Typical owner | Responsibilities |
|---|---|---|
| Unit/component tests | Component-owning team | Keep tests accurate across refactors and behavior changes. |
| API/contract tests | Provider/consumer owners | Maintain contracts and compatibility. |
| Migration tests | Database/schema owner | Verify upgrades and rollback strategies. |
| Shared fixtures/helpers | Test platform or domain owner | Keep shared semantics stable. |
| E2E journeys | Product/domain team with QA | Preserve business-meaningful journeys. |
| CI pipelines | Build/platform engineering | Maintain pipelines, provenance, and artifact retention. |
| Flaky/quarantined tests | Test owner and triage owner | Investigate, fix, and restore tests. |

### 5.2. CODEOWNERS and Review Rules

Git platform ownership files can enforce reviews from the right groups when files in specific areas change. Regardless of tooling, the aims are:
- Critical tests get qualified reviewers.
- Shared fixtures are not altered arbitrarily.
- Contract changes receive provider/consumer review.
- Migrations are reviewed by schema owners.
- CI pipeline edits are reviewed by build owners.

Do not use ownership rules as an excuse to rubber-stamp reviews. PR authors must still describe impact and provide test evidence.

### 5.3. Unowned Tests Risk Rotting

Warning signs:
- Repeated failures nobody claims.
- Tests skipped for weeks.
- Incompatible fixtures left unfixed.
- Assertions deleted without explanation.
- Nobody knows which requirement a test protects.

Assign owners, review dates, and escalation rules for critical tests.

## 6. Branches, Commits, and Product/Test Alignment

A **branch** is an isolated line of development. A **commit** is a snapshot of changes with a unique identifier in Git history. The **commit SHA** enables tracing the exact source state tested.

### 6.1. When Tests Live in the Same Repository

In a monorepo, tests and product code can share a commit:

~~~text
Commit 8f31a2c
├── services/booking-api/src/hold.ts
├── services/booking-api/tests/hold.spec.ts
├── contracts/openapi/booking.yaml
└── test-support/fixtures/booking.ts
~~~

One PR updates both seat-hold logic and its tests. CI checks out that commit, executes tests, and tags the report with SHA `8f31a2c`.

Reviewers see code and tests evolving together. Ensure CI does not accidentally check out a newer branch head or evaluate a stale artifact.

### 6.2. When Tests Live in a Separate Repository

A test run must record at minimum:
- Test repository URL/identity.
- Test commit SHA.
- Product image/package digest or build ID.
- Environment/deployment ID.
- API/contract version.
- Test configuration version.

Example:

~~~json
{
  "testRepository": "booking-e2e",
  "testCommit": "4ac9d18",
  "productImage": "registry.example/booking-api@sha256:abc123...",
  "deploymentId": "qa-2026-0412",
  "contractVersion": "booking-api-v3",
  "environment": "qa"
}
~~~

Values are illustrative. Reports must capture actual identifiers emitted by the CI/build system.

### 6.3. Never Use Branch Names as Sole Evidence

Names like `main`, `release/3.4`, or `latest` move over time. To reproduce results, record commit SHAs and artifact digests. Branch names provide only convenient context.

## 7. Pull Requests: Updating Tests Alongside Behavior Changes

When product behavior changes, affected tests must be addressed in the same changeset or via an explicitly linked plan.

A PR should answer:
- Which behavior changed?
- Which requirement/contract was updated?
- Which tests were added, modified, or removed?
- Why are older tests no longer valid?
- Did fixtures, schemas, or migrations change?
- Are compatibility tests needed for older consumers?
- Which CI checks ran and on which commit?
- What risks or rollout notes apply?

### 7.1. Reviewing Test Diffs

Reviewers should check:
- Do assertions verify the right expected result?
- Would the test actually fail prior to the fix when the defect existed, if verifiable?
- Does the test depend on clocks or execution order?
- Do fixtures provide state isolation?
- Do mocks hide real behavior that needs verification?
- Does the test run at the right layer?
- Is cleanup safe?
- Were any critical tests deleted or skipped?

### 7.2. When Tests Must Change Before the Product

Test-first or contract-first PRs can follow a structured sequence:
1. Update contract/acceptance tests per agreed requirements.
2. New tests may fail against the current implementation.
3. Develop product changes to satisfy the contract.
4. Re-run CI along the same branch/commit lineage.
5. Merge once gates pass.

Test-first does not mean tolerating red tests indefinitely. PRs require explicit status and plans.

## 8. Release Branches and Cherry-Picking

Release branches often receive selected fixes from mainline. Cherry-picking a product fix without its corresponding test or fixture update leaves the release branch with new code and stale tests.

Practical rules:
- Link product fixes and test fixes in the same change/PR.
- When cherry-picking separately, document related commits and rationale.
- Verify test commits match product commits on the release branch.
- Re-run tests on the release candidate after merging/cherry-picking.
- Never use mainline reports to claim a release branch is verified.

Example:
- Mainline commit M1 fixes an expiry bug.
- Test commit M2 adds boundary cases.
- The release branch pulls M1 yet omits M2.
- The release build runs, yet lacks the regression test guarding the expiry fix.

Inspect the actual test code present on the release branch rather than relying on PR history on `main`.

## 9. Pinning Dependencies and Test Runners

Test code behavior can shift across library versions:
- Assertion libraries.
- Browser automation engines.
- HTTP clients.
- Database drivers.
- Mock servers.
- Test containers.
- Compilers/transpilers.
- Runtimes and browser binaries.

### 9.1. Manifests and Lockfiles

Manifests declare desired dependencies; lockfiles record exact resolved versions. Commit lockfiles whenever supported by the ecosystem so CI and local environments use identical dependencies.

Example:

~~~json
{
  "scripts": {
    "test:unit": "vitest run",
    "test:api": "playwright test --project=api",
    "test:e2e": "playwright test --project=chromium"
  },
  "devDependencies": {
    "@playwright/test": "1.52.0",
    "vitest": "3.1.0"
  }
}
~~~

Versions are illustrative. Do not copy them as universal recommendations; use versions verified and locked by your project.

### 9.2. Preventing Dependency Drift

- Avoid wide version ranges for critical runners without an explicit policy.
- Prevent CI from silently downloading unpinned browser binaries.
- Review lockfile diffs.
- Record runtime/toolchain versions.
- Schedule dependency updates deliberately.
- Run relevant suites after upgrading versions.
- Separate runner-update regressions from product defects.

## 10. Versioned Fixtures, Factories, and Test Data

A fixture is prepared data or state for running tests. A factory generates parameterized test data. Fixtures and factories are code with behavior and can harbor bugs too.

Booking fixture example:

~~~typescript
type BookingFixture = {
  showId: string;
  seatId: string;
  customerId: string;
  status: "AVAILABLE" | "HELD" | "CONFIRMED";
};

function availableSeatFixture(
  suffix: string
): BookingFixture {
  return {
    showId: "SHOW-" + suffix,
    seatId: "A12",
    customerId: "CUSTOMER-" + suffix,
    status: "AVAILABLE"
  };
}
~~~

When schemas evolve, update fixtures alongside the change or maintain explicit compatibility adapters. Never let tests insert records missing newly required fields that silently fall back to outdated database defaults.

### 10.1. Fixtures Need Owners and Version Context

Document:
- Target schema/API version.
- Data states and preconditions.
- Synthetic data sources.
- Seeding and cleanup mechanisms.
- TTL or lifecycle.
- Consumer tests relying on the fixture.
- Breaking changes and migrations.

### 10.2. Avoid Shared Mutable Fixtures

If multiple tests mutate the same record, outcomes depend on order and concurrency. Prefer:
- Immutable fixtures or factories creating fresh records.
- Test/run-scoped namespaces.
- Owner-scoped cleanup.
- State resets between tests.
- Transaction rollbacks or ephemeral environments where suitable.

## 11. Contract and Schema Compatibility

API contracts, event schemas, and consumer expectations must be versioned. Schema changes can impact producers, consumers, fixtures, and tests.

### 11.1. Typically Compatible vs. Breaking Changes

| Change | Compatibility risk |
|---|---|
| Adding an optional response field | Usually compatible if consumers ignore unknown fields. |
| Adding a required request field | Potentially breaking for older clients. |
| Removing/renaming a field | Usually breaking. |
| Changing a field type | Potentially breaking. |
| Altering enums or error semantics | Potentially breaking. |
| Changing defaults or state transitions | Potentially breaking even without schema edits. |
| Changing event ordering/meaning | Can break consumer logic. |

“Additive” is not universally safe. Consumers may enforce strict schemas or exhaustive enum checks. Always verify actual compatibility policies.

### 11.2. Consumer/Provider Tests

- Consumer contracts specify required fields and behavior.
- Provider verification checks whether the service satisfies the contract.
- Contract artifacts are versioned and tied to builds.
- Breaking changes require a migration/versioning strategy.
- Test old consumers against new providers where needed.
- Never edit contract files to make tests pass without owner approval.

### 11.3. Contract Drift

Contract drift occurs when documentation/schemas diverge from actual service behavior—for example, OpenAPI still documents a 10-minute expiry while the service enforces 5 minutes. Mitigate by:
- Reviewing contract diffs.
- Running contract tests.
- Synchronizing consumers.
- Updating fixtures and documentation.
- Recording effective versions.

## 12. Database Migrations and Test Compatibility

Database schemas evolve over their own lifecycle. Migrations can add columns, alter types, enforce constraints, backfill data, or drop fields. Test code must match the schema at every rollout stage.

### 12.1. Migrations Belong in Version Control

Track:
- Migration scripts.
- Migration ordering/versions.
- Schema baselines.
- Seed data versions where applicable.
- Migration tests.
- Rollback/forward-fix strategies.
- Compatibility assumptions.

Never modify a migration already applied to shared environments if policy requires forward-only migrations. Rewriting history causes environments to diverge.

### 12.2. Expand-and-Contract

For breaking schema changes, apply a multi-step strategy:

1. **Expand:** add new columns/fields while old code still works.
2. Deploy code capable of reading/writing both old and new formats.
3. Backfill data.
4. Switch consumers/producers to the new fields.
5. Verify no dependencies on old fields remain.
6. **Contract:** drop old fields in a subsequent release once safe.

Tests must cover:
- Old code against the expanded schema.
- New code against the expanded schema.
- Backfills and legacy data.
- Mixed-version deployments if applicable.
- Schema contracts after dropping old fields.

### 12.3. Migration Tests Go Beyond “Script Ran Without Crashing”

Verify:
- Post-migration schema.
- Data preservation.
- Constraints and indexes.
- Defaults and nullability.
- Backfill correctness.
- Transactions, locking, and execution duration.
- Application compatibility.
- Rollback or forward-recovery per policy.

Never test destructive migrations on real data just to see what happens. Use controlled environments with snapshots/backups.

## 13. Storing and Managing Flaky Test History

A **flaky test** can yield different results across runs under supposedly equivalent conditions due to timing, state, dependencies, or unstable test design.

Flaky history helps distinguish:
- Product regressions.
- Test defects.
- Environment issues.
- Infrastructure instability.
- Nondeterministic behavior needing investigation.

### 13.1. Data to Record

- Test ID/path.
- Commit SHA and product build.
- CI run ID.
- First-attempt outcome.
- Retry outcomes.
- Browser/runner/environment.
- Error signature.
- Failure frequency/rate over time.
- Owner.
- Tracking issue link.
- Quarantine date and rationale.
- Restoration criteria.

Never record only the final retry outcome. If attempt 1 failed and retry passed, history must preserve both.

### 13.2. Quarantine Does Not Eliminate Responsibility

Flaky tests may be temporarily quarantined so critical suites remain trustworthy signals, provided there is:
- A clear owner.
- A tracking issue.
- A risk assessment of the protected behavior.
- A deadline or review date.
- An alternative check if available.
- Criteria for re-entering the gate.
- Never counting quarantined tests as PASS.

If a quarantined test protects high-risk behavior, escalate the resulting release gap.

### 13.3. Do Not Use Retries to Mask Flakiness

Retries can collect extra diagnostics or reduce false alarms under controlled policies. However, reports must display the initial failure, retries, and final outcome. Never silently overwrite a failed first attempt as `PASS` without preserving history.

## 14. Release Tags and Verified Test Versions

Git tags commonly name a release commit. A release tag should bind the verified source state and the artifacts built from it.

### 14.1. Tags Must Point to Specific Commits

Example:

~~~text
v3.4.0
  |
  v
Commit 8f31a2c
  ├── product source
  ├── test source
  ├── contracts
  ├── fixtures
  └── migrations
~~~

If test code lives in a separate repository, the release record must reference:
- Product tag/commit.
- Test suite tag/commit.
- Contract version.
- Dependency lockfile.
- Artifact digest.
- CI runs and evidence.

### 14.2. Immutable Tags per Policy

Once a release tag is published, never move it to another commit. If a re-release is needed, create a new version/tag or follow an audited correction workflow. Sign tags when policy requires provenance verification.

### 14.3. Release Notes Should Link Test Evidence

Release notes or release records should identify:
- Build/tag.
- Commit SHA.
- Test suite version.
- Test results.
- Known issues.
- Migration version.
- Artifact digest.
- Approval/decision records.

Never use a `latest` tag or branch head as historical release evidence.

## 15. CI Artifact Provenance: Proving Where Artifacts Came From

**Artifact provenance** is verifiable information about the origin and build process of an artifact: source commit, pipeline, builder, dependencies, configuration, and associated build/test steps.

For testing, provenance answers:
- Which commit built the artifact?
- Which commit held the test code?
- Which pipeline and runner image versions ran?
- Which dependencies were resolved?
- Which test commands ran?
- Which run produced the test report?
- Which artifact digest was tested?
- Which artifact was deployed/released?

### 15.1. Minimum Metadata for a CI Run

| Field | Example |
|---|---|
| Run ID | `ci-84521` |
| Product commit | `8f31a2c` |
| Test commit | `8f31a2c` or `4ac9d18` |
| Branch/tag | `release/3.4` |
| Builder/runner | CI runner image digest |
| Toolchain | Runtime/compiler/test runner versions |
| Dependencies | Lockfile digest |
| Test command | `npm run test:api` |
| Environment | `qa-deployment-412` |
| Product artifact | Image/package digest |
| Test result | JUnit/report artifact |
| Coverage | Report and metric scope |
| Timestamps | Start/end times |
| Approval | Gate/decision record |

### 15.2. Reports Must Bind to the Exact Artifact

If tests ran against a QA deployment of image digest A, yet production receives digest B, you cannot claim the report verified B without proof that B matches A identically or was tested separately.

Prefer promoting the exact same immutable artifact across environments. If rebuilding is required, capture fresh provenance and verify equivalence per policy.

### 15.3. Test Reports Are Artifacts Too

Archive:
- JUnit/XML or result formats.
- Coverage reports.
- Failure screenshots/videos/traces.
- Filtered console/network logs.
- Environment manifests.
- Test data/fixture versions.
- Commit and artifact references.

Set retention based on investigative needs, compliance, and storage budgets. Never store secrets or unauthorized personal data.

## 16. CI Pipelines Must Run the Right Sources in the Right Order

A pipeline might consist of:

~~~text
Checkout exact commit
        |
        v
Resolve locked dependencies
        |
        v
Build product artifact
        |
        v
Run unit/component tests
        |
        v
Validate API/event contracts
        |
        v
Run migration and integration tests
        |
        v
Deploy immutable artifact to test environment
        |
        v
Run API/UI E2E and smoke tests
        |
        v
Collect reports, coverage and provenance
        |
        v
Evaluate gates and publish decision evidence
~~~

Exact ordering depends on the system. Some tests run in parallel; others wait for artifacts or environments. Crucially, the pipeline must record dependency and build identities for every job.

### 16.1. CI Config Is Code

Pipeline definitions need:
- Code review and version control.
- Clear ownership.
- Pinned versions of actions/plugins/runners where possible.
- Secure secret handling.
- Least-privilege permissions.
- Artifact retention policies.
- Failure handling.
- Re-run procedures.
- Traceability linking runs to commits and releases.

Pipeline edits can silently disable tests even when test sources remain untouched. Review pipeline changes as quality-impacting engineering changes.

## 17. Reproducibility: Re-Running Under Identical Conditions

**Reproducibility** is the ability to re-run a process with defined inputs, versions, and conditions to obtain comparable, explainable outcomes.

Not every test needs identical timestamps or random IDs, yet tests must control sources of variation or record them sufficiently for investigation.

### 17.1. Factors to Pin or Record

- Product commit/artifact digest.
- Test commit.
- Runtime/compiler/test runner.
- Dependency lockfile.
- Browser/container/OS image.
- Environment config.
- Feature flags.
- Locale/timezone.
- Clock or time source.
- Random seed.
- Test data/fixture version.
- External service sandbox version/behavior.
- Test command and parameters.

### 17.2. Deterministic Tests

A deterministic test yields the same outcome when re-run under equivalent conditions. Techniques include:
- Fixed clocks.
- Seeded randomness.
- Unique test data namespaces.
- Controlled dependency responses.
- Stable selectors.
- Condition-based waits instead of fixed sleeps.
- Cleanup and isolation.
- Order independence.

Do not mock every dependency when the goal is verifying real integration. Document which pieces are substituted and which are verified against real dependencies.

### 17.3. Record Executed Commands

Example:

~~~bash
git checkout 8f31a2c
npm ci
npm run test:api -- --project=api
npm run test:e2e -- --project=chromium
~~~

These commands illustrate a Node project. Other projects should use their version-controlled package managers and scripts. Avoid `npm install` or ad-hoc dependency updates when the goal is reproducing a lockfile state.

## 18. When Test and Product Repos Have Different Cadences

With separate repositories, a test suite can release independently. Maintain a compatibility matrix:

| Test suite version | Product version | Contract version | Status |
|---|---|---|---|
| tests 2.4 | service 3.3 | API v2 | Supported |
| tests 2.5 | service 3.4 | API v3 | Supported |
| tests 2.4 | service 3.4 | API v3 | Needs verification |
| tests 2.5 | service 3.2 | API v2 | Unknown |

This table illustrates tracking. Never infer compatibility from adjacent version numbers alone.

### 18.1. Compatibility Policy

Specify:
- Which product versions the test suite supports.
- Which contract versions are accepted.
- Support duration for older versions.
- Deprecation criteria.
- Who is responsible for updates.
- How to test when a provider releases before a consumer.
- How to test when a test suite releases before a product.

### 18.2. Do Not Let Test Suites Drift Against `latest`

If an E2E repo always targets a `latest` environment, today's run can differ from tomorrow's even with an unchanged test commit. Pin deployment IDs or artifact digests for each run and archive them.

## 19. Workflow Example: Changing Seat-Hold Expiry

Suppose requirements change the hold duration from 10 minutes to 5 minutes.

### 19.1. Same Repository

1. Update requirements/contracts if hold duration is part of public behavior.
2. Update service logic.
3. Update unit tests for boundaries before, at, and after 5 minutes.
4. Update API tests and fixtures.
5. Update migrations if schemas/state require changes.
6. Review product and test diffs in the same PR.
7. Run CI on the PR's commit SHA.
8. Merge to produce the release commit/tag.
9. Build and verify the release candidate.
10. Bind the test report to the artifact digest.

### 19.2. Separate Test Repository

1. Product team publishes the updated contract version.
2. Test owner updates compatible tests and fixtures.
3. Test suite commit SHA is recorded on the run.
4. Environment deploys the exact product artifact.
5. CI runs the suite pinned to the contract version.
6. Report records both product digest and test SHA.
7. Release decision references the exact run.

### 19.3. Required Evidence

- Product commit/build.
- Test commit.
- Contract version.
- Fixture/data version.
- Migration version.
- CI run ID.
- Test report.
- Coverage/risk report.
- Artifact digest.
- Release tag.

If any element is missing, document the limitation rather than claiming the entire release was verified.

## 20. Investigating Test Failures Using Version History

When CI fails, do not inspect only the latest log. Compare:
- Before and after product commits.
- Before and after test commits.
- Dependency lockfile diffs.
- Fixture/schema diffs.
- Runner/browser image changes.
- Pipeline definition changes.
- Environment deployment changes.
- Test flaky history.
- Test reports and artifact digests.

### 20.1. Suggested Diagnostic Tree

~~~text
Test failure
   |
   +-- Product code changed?
   |      +-- Yes: inspect product diff and behavior.
   |
   +-- Test code/fixture changed?
   |      +-- Yes: inspect assertion, setup and contract.
   |
   +-- Dependency/runner changed?
   |      +-- Yes: compare versions and reproduce.
   |
   +-- Environment/artifact changed?
   |      +-- Yes: verify deployment identity and config.
   |
   +-- Same inputs, different result?
          +-- Inspect flaky history, timing, shared state.
~~~

Multiple causes can strike simultaneously. Retain evidence from the first failure; never erase history by storing only the passing retry.

## 21. Common Mistakes When Versioning Test Code

| Mistake | Consequence | Better practice |
|---|---|---|
| Versioning only product code | Tests drift untracked or become irreproducible. | Version test sources, configs, and fixtures. |
| Test repo pointing to `latest` | Unknown which build was tested. | Pin deployment IDs/digests. |
| Using branch names instead of commit SHAs | Branches move; runs cannot be reconstructed. | Record immutable SHAs. |
| Merging product changes without tests | New behavior lacks regression evidence. | Review tests in the same PR or linked changes. |
| Cherry-picking without test fixes | Release branch lacks regression protection. | Link commits and re-run on release candidates. |
| Not committing lockfiles | Dependency drift between local and CI. | Commit and review lockfiles. |
| Shared mutable fixtures | Order- and concurrency-dependent tests. | Use factories, namespaces, and isolated resets. |
| Editing contracts to make tests pass | Masks breaking changes. | Review contract changes with provider/consumer owners. |
| Editing already-applied migrations | Environments diverge in schema history. | Create new migrations per policy. |
| Unowned quarantines | Critical tests get forgotten. | Assign owners, issues, expiry dates, and restore criteria. |
| Saving only retry outcomes | Loses flakiness and initial failures. | Record full attempt history. |
| Reports unlinked from artifacts | Cannot prove the release artifact was tested. | Save digests and provenance. |
| Moving release tags | Corrupts release history integrity. | Enforce immutable tags and auditing. |
| Omitting environment records | Hard to reproduce failures. | Save environment manifests. |
| Committing reports/logs containing secrets | Information leakage. | Enforce artifact access controls and masking. |

## 22. Practice Exercise: Proving Tests Verified the Right Release Candidate

### Scenario

A team is releasing `booking-service` 4.2.0:
- Product source is tagged `v4.2.0` at commit `P42`.
- E2E tests live in a separate repository at commit `T18`.
- CI runs tests against environment `qa-latest`.
- Mid-run, the environment gets redeployed from a different commit.
- Final report says only “E2E: 312 passed.”
- Booking fixtures share a single account.
- One callback test is flaky: first attempt FAIL, retry PASS.
- Database migration `042` adds a new column; running old code against the new schema was never tested.
- Release notes list only the product tag, omitting test suite version and artifact digest.

### Requirements

1. List the missing evidence needed to tie tests to the product artifact.
2. Propose minimum metadata for the test run.
3. Propose how to pin the environment and product image.
4. Identify which fixtures must be isolated or generated via factories.
5. Propose how to record flaky history and handle quarantine if needed.
6. Specify compatibility tests for migration `042`.
7. Propose required release tags and release records.
8. Describe how to reproduce the test run from specific commits.
9. Identify owners for the test suite, fixtures, contracts, and pipeline.
10. Write criteria under which the report can serve as release evidence for 4.2.0.

### Suggested Solutions

- Missing product image digest, deployment ID, test repo SHA in the report, contract version, lockfile digest, runner/toolchain versions, and CI run ID.
- Pin product artifact `P42` or its built digest; do not use `qa-latest`.
- Freeze deployments during a test run; each run must target a fixed environment identity.
- Account and booking fixtures need run/test-scoped namespaces with owner-scoped cleanup.
- Retain both the first-attempt FAIL and retry PASS; create an issue, owner, deadline, and restore criteria if quarantined.
- Migration tests must verify the expanded schema, data preservation, and old/new code compatibility matching the rollout strategy.
- Release records must reference the product tag, test suite tag/commit, contracts, migrations, artifact digest, and reports.
- Reproduce via checking out SHAs, installing from lockfile, matching runner image, environment manifest, fixture version, and recorded commands.
- Assign owners per area; contract changes require provider/consumer review.
- Accept the report as evidence only when exact artifacts, test suite, environment, dependencies, outcomes, and limitations are established.

## 23. Test and Product Versioning Checklist

**Repositories and ownership**
- [ ] Are required test sources, configs, fixtures, and contracts under version control?
- [ ] Does layout clarify components and owners?
- [ ] Do shared helpers have owners and reviews?
- [ ] Do critical tests have assigned maintenance responsibility?
- [ ] Are CI definitions reviewed like code?

**Branches and commits**
- [ ] Are test runs linked to product commit SHAs?
- [ ] Are test repo SHAs recorded when repositories are separate?
- [ ] Do PRs update tests when behavior changes?
- [ ] Do release branches include both product fixes and related test fixes?
- [ ] Are cherry-picks re-verified on release candidates?
- [ ] Are branch names/`latest` avoided as sole evidence?

**Compatibility and data**
- [ ] Are dependencies, runners, and browsers pinned?
- [ ] Are lockfiles committed and reviewed?
- [ ] Do fixtures have schemas/versions and lifecycles?
- [ ] Is test data isolated, synthetic, and safely cleaned up?
- [ ] Is contract/provider/consumer compatibility verified?
- [ ] Do migrations test data preservation and mixed-version compatibility where needed?
- [ ] Does flaky history retain both first failures and retries?

**Releases and provenance**
- [ ] Do release tags point to exact commits and stay immutable per policy?
- [ ] Is the test suite version recorded in release records?
- [ ] Do CI reports bind run ID, product digest, and test SHA?
- [ ] Are runners, toolchains, dependencies, and environments recorded?
- [ ] Is the tested artifact the exact artifact promoted/released?
- [ ] Do evidence artifacts have retention and access controls?
- [ ] Can a run be reproduced from the archived metadata?

## 24. Key Takeaways

**Test code is part of the engineering system and requires version history, ownership, review, and reproducibility just like product code.** Keep test sources with product code whenever that keeps changes synchronized; when splitting repositories, pin both the test commit and the product artifact. Version fixtures, contracts, dependencies, migrations, and pipelines so outcomes never drift with environments or `latest`.

A test report has release value only when you can trace which test suite ran on which product build, with which runner/dependencies/config and data. Preserve flaky history, avoid hiding failures behind retries, enforce immutable release tags per policy, and archive CI artifact provenance. When investigating, compare product diffs, test diffs, fixtures, contracts, migrations, dependencies, and environments.

Before declaring a release tested, ask: **“Can I check out the exact test commit, identify the exact product artifact, recreate dependencies and environment, and explain why this report proves this exact released artifact was verified?”**
