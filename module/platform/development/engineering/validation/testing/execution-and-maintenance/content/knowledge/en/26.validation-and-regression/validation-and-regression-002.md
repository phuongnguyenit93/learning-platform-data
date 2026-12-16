# Verifying a fix on the right version and exact failing scenario

A defect is marked "fixed" when code changes are made, but that does not yet prove the fix resolved the bug in the artifact to be released. Tests might run on the latest commit in a workspace while the staging environment still uses an old image; regression tests might pass because input data differs from the bug-inducing scenario; or a pipeline checks the right branch but accidentally deploys a package built from a prior commit. Therefore, verifying a fix requires proving three things simultaneously: **the right change**, **the right artifact/version**, and **the exact failing scenario**.

A reliable process starts by saving evidence of the bug on the old version, creating a reproduction test with specific conditions, confirming the test fails before the fix, and then re-running the test on the artifact containing the fix. Afterward, it is necessary to inspect the actually deployed artifact, test adjacent behaviors at risk of impact, and store results traceable to commit, build, image digest, configuration, and environment.

## 1. Distinguishing fix verification from regression testing

These two activities are related but answer different questions:

- **Fix verification:** Does the specific scenario reported as buggy still reproduce on the version containing the fix?
- **Regression testing:** Did the change break previously working behavior in the same feature or dependent areas?

For example, a shipping fee calculation endpoint returns an incorrect fee when the address is in a suburban area and the order has a voucher. Fix verification must use the exact address, order type, voucher, zone configuration, and data version that produced the bug. Regression testing expands to urban addresses, orders without vouchers, free-shipping thresholds, multi-package orders, and other endpoints sharing the fee calculator.

| Activity | Goal | Primary evidence |
|---|---|---|
| Reproduce defect | Prove the bug exists on the old version under defined conditions. | Failing test, request/data fixture, logs, and expected/actual. |
| Fix verification | Prove the fix resolves the exact bug scenario. | Same regression scenario passing on the new artifact. |
| Regression testing | Detect side effects in related behavior. | Test results for impacted areas and appropriate suites. |
| Deployment verification | Prove the environment runs the exact tested artifact. | Commit/build ID/image digest/runtime version. |
| Release validation | Evaluate all release criteria. | Gates, reports, defect disposition, and evidence. |

Do not treat a single passing unit test run as sufficient for all five goals. The scope of evidence must match the risk and architecture of the change.

## 2. Start with a reproducible defect record

Before fixing, document the defect as an executable scenario. A description like "sometimes calculates fee wrong" is not enough to build a regression test.

A defect record should include:

- **Preconditions:** account state, data, permissions, feature flags, configuration, and dependencies.
- **Buggy version:** source revision, build number, artifact/image digest, and environment.
- **Reproduction steps:** ordered actions, APIs/UI/commands used.
- **Input:** payload, fixture, seed data, locale, timezone, and boundary values.
- **Expected result:** correct behavior per requirement/contract.
- **Actual result:** observed behavior, including response, state, or side effects.
- **Frequency:** always happens, conditional, or flaky with attempt counts.
- **Evidence:** test report, screenshot, log/trace ID, database observation, and timestamp.
- **Impact:** affected features, users, data, or dependent systems.

### 2.1. Expected and actual must be measurable

Avoid describing expected results with vague phrases like "works properly." Specify the values or invariants that must hold.

Example:

```text
Preconditions:
  customer_region = SUBURB
  order_subtotal = 420000 VND
  voucher = SHIP50
  shipping_policy_version = 17

Action:
  POST /api/checkout/shipping-quote

Expected:
  shipping_fee = 25000 VND
  quote_status = AVAILABLE

Actual on build 2026.12.08-184:
  shipping_fee = 0 VND
  quote_status = AVAILABLE
```

The values above are illustrative only. When logging real defects, use controlled fixtures and specify the source of the expected result, such as a business rule, acceptance criteria, or contract version.

### 2.2. Preserve the buggy version

Record the exact source commit and artifact that reproduced the bug. Storing only a branch name like `main` makes it impossible to know which code actually ran because branches move. Use commit SHA, build ID, and artifact digest.

If the bug only appears in staging, also record the deployment revision, image digest, configuration revision, feature flags, and schema/migration version. An environment might run the right image with different configuration, preventing reproduction.

## 3. Creating a regression test from the failing scenario

A regression test must express the bug-inducing condition and verify a meaningful outcome. Choose the test layer based on where the bug occurs and the dependencies needed.

| Where the bug occurs | Typically suitable test layer | What to lock down |
|---|---|---|
| Calculation/validation function | Unit test | Inputs, boundaries, expected output, and dependency mocks. |
| Multiple classes or modules collaborating | Component/integration test | Wiring, persistence, transactions, and fixtures. |
| API contract or middleware | API/integration test | Headers, payload, status, schema, and auth context. |
| Browser/UI flow | UI end-to-end test | Browser version, viewport, user state, and backend fixture. |
| Message consumer/async job | Integration test with broker or equivalent harness | Message identity, delivery, retries, and terminal state. |
| Deployment/configuration | Smoke/deployment test | Artifact digest, runtime config, and health behavior. |

Do not default every defect to an end-to-end test. If the bug is in a pure function, a unit test is usually faster and more stable. If the bug depends on transactions, queues, or framework wiring, the test must cover the actual boundary causing the failure.

### 3.1. Convert reproduction steps into arrange-act-assert

A clear regression test typically has three parts:

1. **Arrange:** create the state and data corresponding to the defect.
2. **Act:** perform the exact operation that caused the bug.
3. **Assert:** verify the outcome and related invariants.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingQuoteTest {
    @Test
    void appliesSuburbanShippingFeeWhenVoucherIsPresent() {
        CheckoutInput input = new CheckoutInput(
            Region.SUBURB,
            420_000,
            "SHIP50"
        );

        ShippingQuote quote = shippingService.quote(input);

        assertEquals(QuoteStatus.AVAILABLE, quote.status());
        assertEquals(25_000, quote.shippingFee());
    }
}
```

This is an illustrative example; fixtures/services must be initialized according to the project's test setup. Assertions should check both the primary outcome and related invariants, without adding unrelated assertions that make the test hard to diagnose.

### 3.2. The test must fail on the buggy version

A new test that passes on both old and new versions does not prove it reproduces the defect. The test might be using the wrong fixture, missing the buggy code path, or having assertions that are too weak.

Verification process:

1. Run the regression test on the recorded buggy artifact/source revision.
2. Confirm the test fails with an expected/actual mismatch matching the defect.
3. Verify the failure is not due to setup, environment, or test harness issues.
4. Run the same test on the artifact containing the fix.
5. Confirm the test passes and evidence clearly records the executed version.

This is a controlled form of red-green verification. If the old version cannot be re-run because the environment changed, document the limitation and find alternative evidence; do not claim fail-before-fix was proven.

### 3.3. Keep tests deterministic

Regression tests need to control factors that can alter outcomes:

- Clock/timezone and boundary dates/times.
- Random seeds and data ordering.
- Locale, currency, encoding, and collation.
- Test data, IDs, and initial state.
- Network dependencies and service responses.
- Thread scheduling, races, and eventual consistency.
- Feature flags and runtime configuration.

For time bugs, inject a `Clock` or time provider instead of calling the system clock directly in tests. For data, use explicit fixtures/seeds rather than relying on leftover data from previous runs.

## 4. Identifying the right version to test

A fix may exist across different commits, branches, builds, and artifacts. Reports need to link them into verifiable provenance.

### 4.1. Layers of version identification

| Layer | Example | Used to confirm |
|---|---|---|
| Source revision | Git commit SHA | Which source code was built. |
| Change reference | PR/commit/issue ID | Which change resolves the defect. |
| Build ID | CI run number/build UUID | Which pipeline produced the artifact. |
| Package version | `2.18.0-rc.3` | Published package version. |
| Artifact digest | SHA-256/container image digest | Exact artifact contents. |
| Deployment revision | Release/deployment ID | Which artifact entered the environment. |
| Runtime configuration | Config/feature flag revision | Which config impacts behavior. |
| Data/schema version | Migration/schema/fixture revision | Which structure and data are used. |

Tags or version strings can be overwritten depending on the workflow. Digests are a more specific way to identify artifact content. For containers, store the image digest rather than only a tag like `latest` or `staging`.

### 4.2. Build once, promote the same artifact

If a pipeline builds one artifact for staging and rebuilds another for production, the two artifacts can differ even from the same source commit due to dependencies, timestamps, build arguments, or differing build environments.

A safer workflow is:

1. Build the artifact from an identified source revision.
2. Save the digest and build provenance.
3. Test that artifact in the verification environment.
4. Promote the exact same digest across environments per policy.
5. Verify the deployment is running the exact tested digest.

If a rebuild is unavoidable, treat the new artifact as a new target and re-run required checks. Do not use test results from artifact A to prove artifact B is verified.

### 4.3. Verify dependencies and build provenance

Save the dependency lockfile/SBOM or dependency list, compiler/runtime version, build flags, and artifact source. When a fix depends on a library or plugin, verify that the right dependency version made it into the package.

Build provenance should link source revision, builder identity, build parameters, and artifact digest. This helps detect cases of building the wrong branch, using stale caches, or pulling unexpected dependencies.

## 5. Ensuring the environment reproduces exact bug conditions

Even with the right code and artifact, environmental differences can skew test results.

Factors to record and compare:

- Runtime/JDK/Node/Python or application server version.
- OS, architecture, container base image, and resource limits.
- Database engine/version, schema migration, and isolation level.
- Browser/driver/device/viewport for UI tests.
- Service dependency versions and endpoints.
- Feature flags, environment variables, and configuration revision.
- Locale, timezone, currency, and encoding.
- Seed data, fixture version, and cache state.
- Network policy, proxy, TLS, and credential scope.

Not every environment needs to be identical if the goal is a compatibility matrix. However, it is essential to know which differences are intentional and which cell of the matrix the test is verifying.

### 5.1. Do not use leftover staging data as an implicit fixture

Tests should create or load fixtures with deterministic IDs that can be cleaned up and do not depend on execution order. If a defect only occurs when data has a specific history, create a sanitized dataset snapshot or a seed script that reproduces that state.

### 5.2. Feature flags are part of behavioral versioning

Two deployments with the same image digest but different feature flags can execute two different code paths. Record flag keys/values or revisions (excluding secrets) in test evidence. Confirm flags are toggled appropriately for the defect scenario.

### 5.3. Migrations and backward compatibility

If a fix includes a database migration, check both before/after schema versions and deployment order. With rolling deployments, old and new code may run concurrently for a period; migrations need to be compatible with both versions per the rollout strategy.

## 6. End-to-end fix verification workflow

```text
Defect recorded
       |
       v
Lock buggy version + reproduction conditions
       |
       v
Create regression test and evidence
       |
       v
Test fails on buggy artifact?
       | Yes
       v
Build artifact containing fix
       |
       v
Test passes on exact new artifact?
       | Yes
       v
Verify artifact/deployment identity
       |
       v
Run regression per blast radius
       |
       v
Evaluate defect + quality gates
       |
       v
Save evidence and release decision
```

If the test does not fail on the old version, go back and verify whether the test reproduces the right conditions. If the test fails on the new version, keep the defect open and analyze the cause. If the deployment does not match the tested artifact, you cannot conclude the environment has verified the fix.

### 6.1. Before fixing: baseline

- Identify defect ID and acceptance criteria.
- Select the buggy source revision/artifact.
- Restore relevant data and configuration.
- Run the scenario multiple times if the bug is intermittent.
- Save expected/actual results, logs, traces, and environment metadata.
- Create a regression test with specific assertions.

### 6.2. After fixing: fix verification

- Identify the commit containing the fix and build from that commit.
- Verify the regression test is included in the right artifact/test suite.
- Run the same scenario and same fixtures used before the fix.
- Confirm both expected results and side effects are correct.
- Check that the test actually ran and was not unintentionally skipped/filtered/quarantined.
- Save attempts, test reports, and artifact digest.

### 6.3. After fix verification: regression scope

Select tests based on blast radius:

- Same modified function/class/module.
- Related callers/callees and API contracts.
- Shared libraries, common utilities, or data models.
- Database queries/indexes/transactions/migrations.
- Async events, consumers, retries, and idempotency.
- UI flows or clients interacting with the changed API.
- Permissions, feature flags, and backward compatibility.

Scope can expand based on risk level, change size, and bug history. Do not run the entire heavy suite for every small change if policy allows selective execution; however, document the rationale and which suites were not run.

## 7. Selecting regression scope by blast radius

Blast radius is the scope of components/behaviors potentially affected by a change. It can be determined from dependency graphs, code ownership, API contracts, schemas, call graphs, and incident history.

| Change | Minimum regression to consider |
|---|---|
| Validation fix in a service | Unit boundary tests, API validation tests, and caller contracts. |
| Query/index fix | Repository tests, transaction/concurrency tests, and query performance checks. |
| Message schema fix | Producer/consumer compatibility, old message replay, and DLQ behavior. |
| Shared library fix | Consumer module tests and compatibility with supported versions. |
| Auth middleware fix | Anonymous/authenticated/role/tenant scenarios and security regression. |
| UI component fix | Component tests, keyboard/accessibility, and flows using that component. |
| Deployment config fix | Smoke tests, health/readiness, rollout/rollback, and config validation. |

### 7.1. Test selection can rely on a dependency graph

If tooling knows which tests are affected by changed files/modules, targeted regression can run first. However, selection should be conservative: shared code, reflection, dynamic loading, or dependency injection can make graphs incomplete. For high-risk changes, supplement with broader suites.

### 7.2. Layering by time and risk

- Pull request: unit/component tests and direct regression tests.
- Pre-merge/pre-release: integration, contract, and impacted-area regression.
- Nightly: full regression, cross-browser/device, long-running, and stability tests.
- Release candidate: deployment verification, smoke, migration, and critical end-to-end flows.

This is a reference model; projects need to set gates according to feedback time and actual risk levels.

## 8. Confirming the exact running artifact

A test report only proves an artifact was tested if it records the exact artifact identity. Deployment verification must reconcile this identity with runtime.

Metadata example:

```yaml
source_revision: 8f1a2d7c4e...
change_reference: PR-1842
build_id: ci-2026-12011
package_version: 2.18.0-rc.3
artifact:
  type: container-image
  reference: registry.example.test/checkout@sha256:abc123...
environment:
  name: staging
  deployment_id: deploy-781
  config_revision: cfg-92
  feature_flag_revision: flags-31
database:
  schema_version: 117
test:
  suite_revision: regression-v42
  regression_test_id: checkout.shipping.suburban-voucher
```

Values are illustrative only. Digests in actual reports must be complete and pulled from registry/deployment metadata, not placeholders.

### 8.1. Reading identity from runtime

Build info can be exposed via a health/info endpoint or controlled deployment metadata. Post-deploy tests need to read the build ID/image digest from the exact instance receiving traffic. If a load balancer distributes across multiple replicas, check all replicas or check according to the rollout strategy.

### 8.2. Avoiding caches that test the wrong version

CDNs, browser caches, service workers, package caches, and mutable container tags can cause clients to run old code. When verifying a fix:

- Use immutable artifact digests.
- Check response/build headers or deployment metadata.
- Refresh caches through a controlled process when caching is part of the scenario.
- Confirm the browser/service worker runs the expected asset revision.
- Do not add arbitrary cache-busting if it alters the behavior under test.

## 9. Testing boundary cases and side effects

A fix might resolve the reported input while breaking near-boundary cases. Regression suites should verify boundaries and related invariants.

For the shipping fee example, cases may include:

| Case | Purpose |
|---|---|
| Urban address, no voucher | Ensure default logic is unchanged. |
| Suburban address, no voucher | Check delivery zone branching. |
| Suburban address, valid voucher | Reproduce the exact defect. |
| Expired or invalid voucher | Do not apply improper discounts. |
| Order just below/above free-shipping threshold | Check boundary conditions. |
| Multi-package or multi-item-type order | Check fee aggregation. |
| Retry same request/idempotency key | Do not create duplicate quotes/charges. |
| Different locale/currency | Do not cause rounding or currency unit errors. |

### 9.1. Verify both outcomes and side effects

A correct response does not guarantee correct state. For write operations, check records, events, audit entries, or transaction outcomes per the contract. For async APIs, confirm terminal state and message processing rather than just checking `202 Accepted`.

Do not query the database directly to assert every internal detail if the public contract is sufficient. However, for persistence/transaction defects, check persistence at the right boundary to avoid false positives.

### 9.2. Check idempotency and retries

If a test resends a request after a timeout, confirm the same idempotency key does not create duplicate side effects. Timeout/retry fixes can inadvertently alter processing counts or event ordering.

### 9.3. Check backward compatibility

If APIs/schemas are used by older clients, run contract tests against older payloads/versions. A fix can work for new clients while breaking un-upgraded clients.

## 10. Distinguishing test failures from invalid environments

When a regression test fails, determine whether the test ran against the right target and conditions.

| Result | Interpretation | Action |
|---|---|---|
| Assertion fails on right artifact/environment | Fix did not resolve it or introduced regression. | Keep defect open, analyze evidence. |
| Test not selected/run | No verification evidence yet. | Fix selection/manifest and re-run. |
| Worker/infra error before assertion | Cannot conclude functionality. | Restore infra and re-run; keep infra failure separate. |
| Artifact digest mismatch | Tested wrong version. | Deploy/promote right artifact and re-verify. |
| Wrong fixture/schema/config | Test scenario is not equivalent. | Restore conditions and re-run. |
| Flaky test, inconsistent outcomes | Evidence insufficiently stable. | Collect attempt history, identify nondeterminism. |
| Test passes on right artifact, regression scope passes | Verification evidence within executed scope. | Evaluate gates and save evidence. |

Do not turn `INFRA_ERROR`, `NOT_RUN`, or `INCONCLUSIVE` into `PASSED`. Undetermined results must be recorded accurately to avoid false release conclusions.

## 11. Handling flaky tests during fix verification

If the original bug was intermittent, a single pass after fixing is not enough. Determine frequency, conditions, and differences across attempts.

### 11.1. Controlled repetition

Run the exact same artifact, fixture, and configuration multiple times. Record seed, worker, attempt, environment, and trace ID. Do not change multiple variables at once, as it makes it hard to tell which factor changed the outcome.

### 11.2. Do not use retries to hide failures

Reports must preserve first-attempt and final results. If a test fails then passes, record `PASSED_AFTER_RETRY` or an equivalent status and flag the flaky signal. Quality gates may have retry policies, but initial failures must not be erased.

### 11.3. Categorizing sources of variance

- Race conditions and shared mutable state.
- Shared data or incomplete cleanup.
- Overly tight timeouts or slow dependencies.
- Uncontrolled randomness/clock/timezone.
- Test order dependencies.
- Service readiness or eventual consistency.
- Worker/infra failures.

Only close the defect when evidence sufficiently proves the root cause has been addressed and the test is stable per established criteria.

## 12. Integrating into CI/CD

CI should produce a provenance chain from source to report:

```text
Commit / Pull Request
        |
        v
Build artifact + digest
        |
        v
Publish immutable artifact
        |
        v
Run regression tests on that artifact
        |
        v
Deploy same digest to validation environment
        |
        v
Verify runtime digest + config revision
        |
        v
Run smoke / deployment regression
        |
        v
Aggregate evidence + evaluate gates
```

### 12.1. What metadata should pipelines store?

- Commit SHA and PR/change reference.
- Build ID, builder, and essential build parameters.
- Package version and artifact/image digest.
- Dependency/SBOM revision if available.
- Test suite revision and test selection/manifest.
- Environment/deployment ID, config/flag revision.
- Schema/migration version and fixture revision.
- Test results per invocation/attempt.
- Evidence URI/checksum and timestamp.

### 12.2. Block reports that do not match the artifact

Before aggregating results into a gate pass, the aggregator or pipeline must check that test reports match the expected artifact digest. If a report lacks a digest or has a different digest, mark it `INCOMPLETE`/`ARTIFACT_MISMATCH` per schema; do not use those results to prove a fix.

### 12.3. Reruns must record the exact source revision

Reruns on the same commit to investigate flaky tests can link to the same change while keeping distinct run/attempt IDs. Reruns after code changes are new runs on a new source revision. Do not merge results from two revisions into a single test pass.

## 13. Git and Maven examples for verifying the right commit

Get the source revision:

```bash
git rev-parse HEAD
git show --stat --oneline HEAD
```

Run selective regression tests using Maven Surefire (example):

```bash
./mvnw -Dtest=ShippingQuoteTest test
```

Run the verify suite per project configuration:

```bash
./mvnw -B verify
```

Commands are examples only. Test names, modules, profiles, and lifecycles must match the actual build. Ensure commands run in a checkout of the right commit and do not use stale cached artifacts unexpectedly.

### 13.1. Comparing the fix commit with base

During review, check diffs and commit ancestry to verify the fix is present in the candidate build. Do not rely on PR titles or branch names. Build pipelines should embed the actual commit SHA into artifact metadata.

### 13.2. Checking image digests

If using a container registry, retrieve the digest after publishing and verify the deployment references that exact digest. A tag may point to a different image after the next push; the digest is the identity of the image content.

## 14. Saving verification evidence

Evidence needs to let reviewers answer: which test ran, on which code/artifact, in which environment, with what inputs, what happened, and what limitations exist.

A validation record may include:

```yaml
defect_id: QA-1842
fix_commit: 8f1a2d7c4e...
source_revision: 8f1a2d7c4e...
build_id: ci-2026-12011
artifact_digest: sha256:<full-digest>
environment: staging
deployment_id: deploy-781
config_revision: cfg-92
schema_version: 117
regression_test:
  test_case_id: checkout.shipping.suburban-voucher
  result_on_old_version: FAILED_AS_EXPECTED
  result_on_fixed_version: PASSED
  attempts: 1
regression_scope:
  suite_revision: regression-v42
  planned: 42
  passed: 42
  failed: 0
  not_run: 0
evidence:
  test_report: artifacts/run-1842/junit.xml
  logs: artifacts/run-1842/log-query.json
  trace: artifacts/run-1842/trace-ref.json
decision: VERIFIED
```

This is an illustrative structure; `FAILED_AS_EXPECTED` is a descriptive label for baseline results, not necessarily a standard test framework enum. Digests must be replaced with full values from the artifact registry.

### 14.1. Evidence needs to be immutable

Store reports and artifacts by run/build ID; record checksums to detect tampering. Do not use a mutable path like `latest/test-report.xml` as the sole evidence, as subsequent runs will overwrite it.

### 14.2. Attach logs/traces to test attempts

For distributed bugs, store request IDs, correlation IDs, trace IDs, job/message IDs, and attempt IDs in the report. IDs must belong to the exact attempt that produced the evidence. Do not reuse a trace ID from a previous run for a later rerun.

### 14.3. Explicitly note verification limitations

If only unit tests ran without integration or deployment verification, explicitly state the scope. If the test could not reproduce on the old version, record `baseline_not_reproduced`. If staging differs from production, list relevant differences. An honest report separates what was proven from what was not tested.

## 15. Closing defects based on verifiable criteria

Before transitioning a defect to verified/closed, verify:

- The regression test reproduces the exact scenario and fails on the buggy version, if the baseline is still reproducible.
- The test passes on the fixed artifact with the recorded digest.
- Runtime/deployment is confirmed running the right artifact.
- Expected results and related invariants are all satisfied.
- Regression scope by blast radius passed or has approved exceptions.
- No tests were unintentionally skipped/quarantined within required scope.
- No unclassified failures/infrastructure gaps remain.
- Evidence, source revision, environment, and policy are saved.
- Defect owner/reviewer confirms results per team workflow.

If any criterion is unmet, appropriate statuses may be `FIXED_PENDING_VERIFICATION`, `VERIFICATION_BLOCKED`, or an internal equivalent; do not close a defect just because the commit merged.

## 16. Diagnosing when fix verification fails

| Symptom | Possible cause | How to check |
|---|---|---|
| Test passes locally but fails on CI | Differing runtime/config/data or concurrency. | Compare environment manifests, seeds, runtimes, and resource limits. |
| Test passes but bug still appears in staging | Staging runs old artifact or different config/flags. | Reconcile image digest, deployment ID, and config revision. |
| Regression test passes on both old and new versions | Test fails to reproduce defect or weak assertions. | Run baseline and check fixtures/expected conditions. |
| Test fails on new version but not the original defect | Secondary regression or wrong environment. | Compare stack traces, trace IDs, data, and blast radius. |
| Test missing from report | Wrong filter/tag/quarantine or manifest. | Reconcile expected test list with executed invocations. |
| Results vary across runs | Flaky test or shared state. | Compare attempts, seeds, workers, timing, and resource contention. |
| Report does not match deployed package | Rebuilt artifact, mutable tag, or stale cache. | Check build provenance and artifact digest. |
| Migration causes old tests to fail | Incompatible schema or wrong deploy order. | Check migration version and rolling deployment sequence. |
| API returns right response but data is wrong | Side effects/transactions not asserted. | Check state through appropriate contracts or persistence boundaries. |

Do not resolve these issues by increasing timeouts or repeatedly rerunning without identifying the root cause. Preserve failure evidence and classify test failures, infra failures, artifact mismatches, or environment mismatches.

## 17. Anti-patterns to avoid

| Anti-pattern | Consequence | Appropriate practice |
|---|---|---|
| Testing only on the latest branch | Does not prove deployed artifact contains the fix. | Bind reports to commit/build/digest. |
| Using mutable tags like `latest` | Unknown which exact image ran. | Save and promote image digests. |
| Writing regression tests without running on the buggy version | Test does not prove it reproduces the defect. | Confirm fail-before-fix when possible. |
| Asserting only status codes | Can miss wrong state/side effects. | Assert contracts and related invariants. |
| Using uncontrolled environment data | Non-reproducible results. | Explicit fixtures/seeds/versions. |
| Retrying until pass | Masks flaky behavior or regressions. | Limit retries, preserve attempt history. |
| Merging infra errors into pass | False green release gate. | Keep `INFRA_ERROR`/`INCONCLUSIVE`. |
| Running unscoped regression | Wastes resources or misses dependencies. | Select by blast radius and risk. |
| Closing defects right after merging code | Runtime/artifact and failing scenario unverified. | Close after evidence meets criteria. |
| Overwriting old reports on rerun | Loses evidence of initial failure. | Store each run/attempt separately and link them. |

## 18. Fix verification and regression checklist

### Defect and baseline

- [ ] Defect ID, owner, and acceptance criteria exist.
- [ ] Buggy source revision/build/artifact recorded.
- [ ] Preconditions, inputs, expected, and actual recorded.
- [ ] Logs/traces/test evidence and environment metadata saved.
- [ ] Regression scenario reproduces exact bug conditions.
- [ ] Checked that test fails on baseline if reproducible.

### Fix and artifact

- [ ] Fix commit identified by SHA.
- [ ] Build ID/package version/artifact digest saved.
- [ ] Tests ran on the artifact containing the fix, not just workspace.
- [ ] Dependency/runtime/build provenance matches.
- [ ] Deployment runs the exact tested digest.
- [ ] Config, feature flags, schema, and fixture versions recorded.

### Regression and results

- [ ] Regression test passes on exact bug scenario.
- [ ] Boundary/negative/side-effect cases considered.
- [ ] Blast radius and regression scope identified.
- [ ] Fail/skip/not-run/infra results distinguished.
- [ ] Retries and flaky signals reported transparently.
- [ ] Required regression suites passed or have approved exceptions.

### Evidence and decision

- [ ] Reports contain run/test/attempt IDs and artifact identity.
- [ ] Evidence has URIs/checksums and is not overwritten.
- [ ] Log/trace references exist for distributed bugs.
- [ ] Test scope limitations and unverified areas stated clearly.
- [ ] Defects closed only when verification criteria are met.

## 19. Maintaining validation and regression in CI/CD

Put regression tests in the right suites and run them automatically when changes affect related code areas. Save test selection manifests to know which tests were planned vs actually executed. Keep reports bound to commit, build ID, and artifact digest; when deploying, verify runtime executes that exact digest.

Track metrics such as defect reopen rate, regression failure rate, first-attempt pass rate, flaky rate, unexecuted test count, time from fix to verified, and deployment mismatch rate. Metrics need denominators and scope to avoid misinterpretation.

When tests or applications change, review regression scenarios to ensure they still check the right contract. When dependencies, runtimes, database schemas, or feature flags change, update validation manifests and baselines in a controlled way. If a test is no longer appropriate, fix or remove it through an audited process; never silently delete a test that previously caught a defect.

A fix is only verified when you can trace from the defect to the regression scenario, from the scenario to the right artifact, and from the artifact to the inspected deployment. When the test fails on the old version and passes on the new version under identical conditions, and the appropriate regression scope also passes, the team has clear evidence to evaluate the fix and make a release decision.