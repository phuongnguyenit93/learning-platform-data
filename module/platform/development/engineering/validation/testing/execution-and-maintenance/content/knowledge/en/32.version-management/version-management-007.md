# Preserving Change History for Expectations, Fixtures, and Baselines

A test run can be reproduced and explained only when the team knows the exact requirement version, expected result, fixture data, and comparison baseline used. When expectations are edited directly after a test failure, fixtures are updated without history, or new baselines overwrite old ones, the team struggles to distinguish valid product changes from accidentally weakening test criteria.

**Preserving change history for expectations, fixtures, and baselines** means managing versions, provenance, approval status, and relationships among test assets across every change. Every run must trace back to the test code, requirement revision, expected/oracle, fixture/dataset, baseline, configuration, and build that produced the result.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, this history supports reproducible execution, failure analysis, regression testing, defect management, and test suite maintenance in CI/CD. When a result changes, the team can determine whether the change came from the product, requirement, data, oracle, or environment, then update the right asset while retaining evidence of earlier versions.

## 1. Why Must Test Assets Be Versioned?

A test suite consists of more than source code. A single run may depend on:

- Test code and libraries/frameworks.
- Requirements, acceptance criteria, and business rules.
- Expected results, assertions, and test oracles.
- Fixtures, seed data, data factories, and snapshots.
- Golden files or expected outputs.
- Performance/reliability baselines.
- Schemas, contracts, and migrations.
- Environment configurations, feature flags, and dependency versions.
- Test selection, tags, and quality gate policies.

If any of these components changes without clear versioning or references, old results may no longer be reproducible. For instance, a test report records `PASS` without storing the fixture revision; weeks later the data is updated, and the team cannot explain why the same test code yields a different actual result.

Versioning helps to:

1. Reproduce the exact conditions of an earlier run.
2. Distinguish approved expectation changes from editing assertions to mask defects.
3. Know which fixtures are compatible with which schemas/builds.
4. Detect baseline drift and unintended changes.
5. Compare results across releases on an equal footing.
6. Trace defects back to exact requirements, test data, and artifacts.
7. Roll back or restore test assets when an update introduces errors.
8. Preserve decision history instead of relying on the test author's memory.

## 2. Distinguishing Version Types

Do not use a single version number to represent every asset. Each component has its own lifecycle and reasons for change:

| Component | Version to Track | Example Change |
|---|---|---|
| Requirement | ID and revision | Approved edit to a business rule |
| Acceptance criteria | ID and revision | Adding a boundary condition |
| Expected result/oracle | Revision or commit | Expected output changes per requirement |
| Test case | Test ID and revision | Adding assertions or altering preconditions |
| Test code | Commit/tag/build | Refactoring helpers or fixing assertions |
| Fixture definition | Fixture ID and version | Adding fields or updating sample data |
| Fixture dataset | Dataset ID, version, digest | Updating seed rows or snapshots |
| Schema/contract | Schema/API version | Adding fields or changing enums |
| Golden baseline | Baseline ID/version | Accepting a new reference output |
| Performance baseline | Baseline ID and measurement profile | Updating after a valid benchmark |
| Environment/config | Config revision or manifest | Changing runtime, feature flags, or dependencies |
| Gate policy | Policy ID/version | Changing thresholds or required tests |

A build can involve different versions across assets. Reports should store a manifest referencing each version rather than recording only a generic label like `test-suite-v5`.

## 3. Distinguishing History from the Current Version

The **current version** is the asset selected for a branch, release, or test plan at a given point in time. **Version history** records earlier states, who changed them, why, approvals, and links to run outcomes.

Preserving history is not just keeping old files. You need to know:

- What changed?
- From which version to which version did it change?
- Why did it change?
- Which requirement or defect drove the change?
- Who authored and who reviewed it?
- From which build/release does the change take effect?
- Which test runs used that version?

If a system stores only the latest file without commit history, immutable artifacts, or version records, restoring older versions will not be reliable.

## 4. Authoritative Source Principles for Expected Results

Expected results must be derived from authoritative sources such as:

- Approved requirements and acceptance criteria.
- Business rules or domain invariants.
- API/event contracts.
- UX/accessibility specifications.
- Security/privacy policies.
- NFRs, SLAs, or performance objectives.
- Decision records with owners and effective dates.

When an authoritative source changes, expectations may need updating. However, the change must remain linked to the source revision. Never edit expectations solely because the current actual output differs from the old expected output.

Example:

~~~text
Requirement: REQ-ORDER-017
Revision: 4
Acceptance criterion: AC-ORDER-017-02
Expected revision: 3
Effective from: release 4.8
Change reference: CR-219
Approved by: order-domain-owner
~~~

These IDs and revisions are illustrative. Real systems must use identifiers from the organization's requirement or decision management tools.

## 5. Managing Expected Result Changes

When expectations change, follow this workflow:

1. Identify the changed requirement/contract/decision.
2. Record the old revision and new revision.
3. Describe the old behavior and new behavior.
4. Identify affected test cases, assertions, golden files, and reports.
5. Obtain confirmation of the new expectation from an authorized owner.
6. Update tests and related data.
7. Review diffs to ensure only necessary changes are made.
8. Run tests on the appropriate build.
9. Save evidence and effective release.
10. Keep old expectation history to explain earlier runs.

Do not batch-update snapshots or expected files merely because the pipeline reported differences. First determine whether the actual output reflects newly approved behavior or a defect.

## 6. Do Not Mix Expected with Actual

Expected is the result determined upfront from authoritative sources; actual is the result observed from a run. Both values must be stored separately.

A report should include:

- Expected value or expected condition.
- Actual value.
- Oracle/source reference.
- Requirement revision.
- Test case revision.
- Build and environment.
- Evidence links.

Do not use actual output from a recent run as the default expectation for the next run. That is a common way tests end up accepting defects and losing regression detection capability.

When golden files need updating, review the change as a test asset change affecting pass/fail criteria rather than treating it as file cleanup.

## 7. What Is a Fixture and Which Parts Need Versioning?

A fixture is prepared data or state providing deterministic input conditions for tests. Fixtures can be:

- Static seed data.
- Factories or builders creating entities.
- JSON/YAML/CSV resources.
- Database snapshots.
- File uploads or object storage samples.
- Mock/stub responses.
- Sample events/messages.
- Account, tenant, or permission setups.
- Datasets for performance or migration testing.

Fixture definition and fixture instance are two different things. A definition describes how data is created; an instance is the actual data created for a run. Version the definition and record the identity/digest of the instance whenever it affects results.

## 8. Fixture Definitions and Fixture Data

Example fixture definition:

~~~yaml
fixture:
  id: order-paid-basic
  version: 3
  schema_version: order-v2
  purpose: verify successful order confirmation
  owner: order-test-team
  records:
    customer:
      status: ACTIVE
      tier: STANDARD
    order:
      status: PENDING_PAYMENT
      currency: VND
      total_minor_units: 120000
  cleanup: delete_by_run_namespace
~~~

This fixture describes logical data for creating an order awaiting payment. When changing currency, state, or schema, update the version and evaluate tests using the fixture. Never edit shared fixtures without knowing which callers are impacted.

Fixture data can be generated per run ID or test ID. If generated data varies across runs, record the seed or generation parameters so it can be reproduced when needed.

## 9. Versioning Rules for Fixtures

A versioning convention that can be applied:

- **Major:** incompatible changes to schema or semantics; test consumers need updates.
- **Minor:** adding fields or scenarios backward-compatible with existing consumers.
- **Patch:** fixing sample data or minor defects without altering public semantics.

For example, fixture version `2.1.0` might add an optional attribute; version `3.0.0` changes how order status is represented so old consumers no longer understand it.

This is a recommended convention, not a mandatory standard. Organizations may use integer revisions or commit hashes. What matters is that consumers know which versions are compatible and which changes require migration.

Do not bump a version merely because a file was reformatted when contents and semantics are unchanged. However, if data edits alter expected outcomes, record a revision or change record.

## 10. Fixtures Must Have an Owner and Purpose

Shared fixtures easily become unowned assets. Every critical fixture should have:

- Fixture ID.
- Testing purpose.
- Owner.
- Version and schema version.
- Consumer tests/suites.
- Creation source or data origin.
- Preconditions and invariants.
- Cleanup policy.
- Classification/privacy level.
- Compatibility notes.

Fixtures with no remaining consumers may be cleanup candidates, but check references in test selection, CI jobs, release plans, and tooling before deleting.

## 11. Immutable Fixtures vs. Mutable Data

Fixture definitions should be treated as versioned artifacts. A test run should use a fixed revision rather than one modified mid-run.

For instance data:

- Use dedicated namespaces per run/worker/test.
- Prevent other tests from modifying shared records.
- Create data through versioned factories or seeds.
- Record IDs of created data.
- Clean up by ownership.
- Do not modify baseline fixtures while tests are running.

If testing state transitions, create dedicated instances for that scenario. Do not share one global record across multiple tests merely for convenience.

## 12. Managing Fixtures Across Schemas and Migrations

When database schemas or API contracts change, fixtures can become invalid:

- New required fields.
- Renamed or removed enum values.
- Changed relationships or foreign keys.
- Changed precision/currency representations.
- Changed nullability or defaults.
- New event schema versions.
- Added constraints or unique keys.

Each fixture should declare compatible schema/contract versions. During migrations, you may need to:

1. Create a new fixture version.
2. Keep old fixtures for still-supported release branches.
3. Write adapters/migrations if datasets must be reused.
4. Run validation against new fixtures.
5. Update consumers in batches.
6. Remove old fixtures once no consumers remain.

Do not change shared fixture schemas without running consumer tests or establishing compatibility scope.

## 13. Using Data Factories Instead of Duplicating Fixtures

Data factories construct targeted data and reduce nearly identical files. A good factory:

- Has explicit inputs.
- Has stable defaults.
- Supports seeds or deterministic identifiers when needed.
- Allows overriding relevant fields.
- Creates no hidden side effects.
- Is versioned and tested for critical semantics.
- Returns resource IDs for cleanup.

Pseudocode example:

~~~java
OrderFixture order = orderFactory
    .withFixtureVersion("3.1.0")
    .forRun(runId)
    .withStatus(PENDING_PAYMENT)
    .withCurrency("VND")
    .build();
~~~

This is an illustrative API. Factories should create run-isolated data while recording metadata about fixture version and seed. Avoid factories whose defaults shift implicitly with dates, timezones, or environments.

## 14. Managing Snapshot Data

Large database snapshots or datasets may need storage outside Git. When so, maintain a manifest:

- Snapshot ID/version.
- Schema version.
- Generating source/environment.
- Timestamp.
- Dataset size/record count.
- Checksum/digest.
- Storage location/reference.
- Access classification.
- Retention/expiry.
- Restore procedure.

Do not treat file names or URLs as sufficient to identify a snapshot. Digests detect content tampering; storage references locate the exact artifact; restore procedures confirm usability.

Snapshots containing sensitive data must be sanitized or tokenized per policy before storage/sharing. Never put production dumps containing PII or secrets into repositories merely to simplify testing.

## 15. What Is a Baseline?

A baseline is an accepted reference benchmark used to evaluate new results. A baseline can be:

- Golden output or snapshot.
- Approved UI screenshot.
- Reference calculation output.
- Performance latency/throughput.
- Memory/resource profile.
- Reliability/error rate.
- Dataset checksum or row count.
- Compatibility matrix.
- Approved quality metric.

Baselines must specify scope and measurement conditions. A latency number without workload, runner, dataset, and measurement window is not a reliable baseline.

## 16. Distinguishing Baselines from Expected Results

Expected results are derived from requirements/contracts for a test. A baseline is a reference point or artifact used for comparison, typically produced from a reviewed version.

Example:

- Expected: the response must have status `CONFIRMED` and total amount matching business rules.
- Baseline: an approved golden response file for a specific dataset and contract version.
- Actual: the response obtained from the current run.

A baseline can be one way to store expectations, though not every expectation is a baseline. Expectations can be computed directly from rules; baselines can represent complex outputs needing comparison.

Never update a baseline merely to make new actuals pass. Prove that the change in actuals reflects approved behavior or a valid measurement environment change.

## 17. Versioning Golden Files and Baseline Snapshots

Golden files are commonly used for:

- JSON/XML responses.
- Rendered documents.
- Screenshots/visual snapshots.
- Report outputs.
- Serialization formats.
- Generated configurations.

Each golden file should carry:

- Baseline ID/version.
- Test ID and requirement reference.
- Input fixture version.
- Product/build version that generated the output.
- Tool/renderer version.
- Normalization rules.
- Approval record.
- Digest if stored outside Git.

If outputs contain timestamps, random IDs, or nondeterministic fields, define normalization explicitly. Do not strip fields from comparison if they carry business meaning or signal defects.

## 18. Process for Updating Golden Baselines

When a snapshot comparison fails:

1. Verify exact build, fixture, and tool versions.
2. Compare expected and actual at the field/pixel/structure level.
3. Classify the discrepancy: intended change, product defect, environment drift, or nondeterminism.
4. Locate an approved requirement/change request if intended behavior changed.
5. Create a new baseline candidate rather than immediately overwriting the active baseline.
6. Review the diff with the appropriate owner.
7. Run tests on deterministic data and environments.
8. Approve the candidate and attach version/effective release.
9. Retain the old baseline in history/retention.
10. Update test reports and mappings.

Never use auto-accept-all for new snapshots in CI. Tools may generate candidates, yet an authorized person must confirm intended changes.

## 19. Visual Baselines and Allowed Tolerances

Visual regression baselines must specify:

- Viewport and device scale factor.
- Browser/engine and version.
- Fonts and font rendering.
- OS/container image.
- Locale/timezone.
- Data and state.
- Animations/transitions.
- Screenshot capture point.
- Pixel/region tolerances.

Two images can differ due to anti-aliasing or font rendering without indicating a product regression. However, widening tolerances excessively can hide layout defects. Tolerances must be measured, reviewed, and scoped by region or content type where appropriate.

Never compare screenshots captured under a different viewport, font, or browser than the baseline and conclude the product is broken. Record sufficient environment details to reproduce.

## 20. Performance Baselines Require Measurement Conditions

Performance baselines should record:

- Workload profile and request mix.
- Concurrency and arrival rate.
- Dataset size and fixture version.
- Runner/host CPU, memory, and network.
- Runtime/JVM/browser/database versions.
- Warm-up and cache state.
- Measurement duration and sample count.
- p50/p95/p99 latency.
- Throughput and error rate.
- Resource utilization.
- Baseline build and commit.

Performance comparisons are valid only when measurement conditions are equivalent or normalized using a documented method. If runners change, do not update the baseline merely because new readings differ; run control comparisons or calibrate with evidence.

## 21. Statistical Baselines and Tolerances

Performance and reliability exhibit natural variance. A single measurement is rarely enough to establish regression.

A baseline can store:

- Number of runs.
- Median and percentiles.
- Dispersion or confidence intervals.
- Outlier policy.
- Measurement window.
- Tolerance/regression threshold.
- Comparison method.

Illustrative policy example:

~~~text
Metric: API p95 latency
Baseline median across accepted runs: 240 ms
Allowed regression: 10%
Workload: 150 requests/second, fixed request mix
Dataset: perf-orders-v4
Runner: perf-medium-v2
Decision: compare repeated runs and confidence range
~~~

Numbers are illustrative. Thresholds must reflect SLAs/NFRs and approved baselines. Never apply a single uniform tolerance across all metrics; error rate, throughput, and memory require distinct interpretations.

## 22. Baseline Drift

Baseline drift is the gradual shift of reference benchmarks without an explicit decision. It occurs when:

- Snapshots are updated on every failure.
- Performance thresholds are relaxed bit by bit.
- Fixtures change, altering outputs.
- Browser/renderer versions change without baseline management.
- Benchmark datasets evolve over time.
- Someone alters expectations to match actuals.

To detect drift:

1. Preserve baseline history and diffs.
2. Record reason, owner, and approval for every revision.
3. Track metrics over time.
4. Compare against current requirements/SLAs.
5. Never treat the preceding baseline as the sole standard if it has drifted away from objectives.

A baseline is a measurement tool, not a permanent definition of quality. When an old baseline no longer satisfies requirements, recalibrate against authoritative sources rather than defending an obsolete number.

## 23. Baseline Drift vs. Intended Change

A change can legitimately cause output to differ from the baseline:

- Requirements change.
- Approved UX design updates.
- API contracts add fields.
- Algorithms change per new business rules.
- Performance improves and new targets are approved.

Distinguish:

| Discrepancy Type | Action |
|---|---|
| Approved intended behavior change | Create a new baseline candidate and update traceability |
| Product defect | Keep old baseline, fix the product |
| Environment drift | Restore environment or create a separate baseline if platform legitimately changed |
| Nondeterministic output | Fix instability source or define tolerance/oracle |
| Unclear requirement | Await owner decision; do not self-accept baseline |

## 24. Storing Test Assets in Git vs. Artifact Storage

Not every asset belongs directly in Git:

| Asset Type | Typically Suitable Storage |
|---|---|
| Test code, small fixtures, expected JSON/YAML | Git |
| Fixture schemas, factories, generators | Git |
| Small golden files | Git if diffs and reviews are useful |
| Large database snapshots | Versioned artifact/object storage with digests |
| Large visual/video corpora | Artifact storage or specialized baseline store |
| Raw performance samples | Artifact storage; summaries/manifests in Git or reports |
| Sensitive datasets | Access-controlled store, sanitized/tokenized |
| Test run reports | CI artifact store with retention and immutable references |

Git is convenient for review and history yet unsuitable for large binaries/datasets. External storage must provide immutable versions/references, checksums, retention, and access controls. Never use URLs pointing to mutable files and assume contents stay identical.

## 25. Creating a Manifest for a Test Run

A run manifest links the required versions:

~~~yaml
test_run:
  run_id: run-8421
  product:
    version: 4.8.2-rc.3
    commit: a1b2c3d4
    artifact_digest: sha256:example-product
  tests:
    commit: e5f6a7b8
    suite_version: 6.2.0
  requirements:
    - id: REQ-ORDER-017
      revision: 4
  expected:
    - id: EXP-ORDER-017-02
      revision: 3
  fixtures:
    - id: order-paid-basic
      version: 3.1.0
      digest: sha256:example-fixture
  baselines:
    - id: api-order-response
      version: 5
      digest: sha256:example-baseline
  environment:
    image: test-runner-2026.12
    config_revision: cfg-104
  gate_policy:
    id: release-candidate-quality
    version: 3
~~~

This is an illustrative schema, not a standard format across all CI providers. Placeholder digests must not be used in real checks. Real manifests must point to accessible artifacts, record complete versions, and be generated automatically by pipelines whenever possible.

## 26. Attaching Versions to Test Reports and Defects

Reports should record more than test names and pass/fail. Link:

- Product build/commit/artifact digest.
- Test code commit/suite version.
- Requirement/AC revisions.
- Expected/oracle revisions.
- Fixture/dataset versions and seeds.
- Baseline IDs/versions/digests.
- Environment image/config revisions.
- Dependency/browser/runtime versions.
- Run/attempt IDs and timestamps.
- Gate policy version.

When filing a defect, preserve the manifest of the failing run. When a developer fixes code and QA retests on another build, create a new retest record; never mutate metadata of the earlier run.

## 27. Reproducibility: Recreating an Exact Previous Run

To reproduce a failure, restore full conditions:

1. Check out the exact product commit/build.
2. Use the exact test code revision.
3. Restore requirement/expected revisions.
4. Fetch the exact fixture/dataset version and seed.
5. Apply the exact schema/contract and migration state.
6. Restore environment/configuration/feature flags.
7. Use exact dependency/runtime/browser versions where relevant.
8. Apply the corresponding baseline.
9. Execute the exact test selection and command.
10. Save the new run and compare against old evidence.

If any component cannot be restored, document the discrepancy and its impact. Never claim exact reproduction merely by running the same test name on a newer build.

## 28. Deterministic Fixtures and Seeds

Random data broadens coverage, yet seeds or generation parameters must be saved for reproduction:

- Random seed.
- Generator version.
- Input constraints.
- Locale/timezone.
- Clock source.
- Identity/namespace.
- Dataset revision.

If seeds are generated fresh per run, log the seed in reports before tests begin. When tests fail, replay using that seed. Never log seeds if they actually represent secrets or tokens; typical test seeds are non-sensitive yet still require classification per policy.

## 29. Versioning Test Environments and Dependencies

Fixtures and baselines cannot be reproduced if runtimes drift uncontrollably. Record:

- Container image digests or immutable tags.
- OS/architecture.
- JDK/Node/Python/browser versions.
- Database/queue/cache versions.
- Test framework and plugin versions.
- External service/sandbox versions.
- Locale/timezone.
- Feature flag/config revisions.

Pin dependencies or lockfiles for tests needing reproducibility. Dependency updates require compatibility reviews and regression runs; never rely on mutable tags like `latest` as the sole evidence of an environment.

You do not necessarily keep every old environment forever. Set retention based on release support, compliance, and investigative needs. For unsupported environments, store manifests and note that exact replay is no longer possible.

## 30. Branches, Commits, and Pull Requests for Test Assets

Changes to expectations, fixtures, or baselines should go through version control:

- Create dedicated branches or change sets.
- Update assets alongside related test/requirement mappings.
- Keep diffs small and reviewable.
- Reference change/defect/requirement IDs.
- Require owner reviews by asset type.
- Run validation and consumer tests.
- Merge with traceable commits.
- Tag/release assets when consumed outside the repository.

Example commit messages:

~~~text
test(fixtures): add order schema v3 dataset
test(expected): align confirmation result with AC-ORDER-017 rev 4
test(baseline): approve checkout visual snapshot v6
~~~

These are illustrative conventions. Exact prefixes are optional, yet commits must describe the asset type and rationale for change.

## 31. Reviewing Expected Result Changes

Reviewers must verify:

- Is the requirement revision real and approved?
- Does the new expectation accurately reflect the requirement?
- Do assertion edits weaken the test?
- Were negative paths and boundaries dropped?
- Are golden diffs reasonable and properly scoped?
- Were test data/fixtures updated?
- Do older reports/defects retain original metadata?
- Is the effective build/release recorded?

Business behavior requires a domain/product owner. API schemas require an API owner. Security baselines require a security owner. Test authors should not self-approve high-risk changes when policy demands independent review.

## 32. Reviewing Fixture Changes

Fixture diffs must be reviewed for semantics, not just syntax:

- Do new fields have the right types and meanings?
- Do defaults alter test consumers?
- Do records satisfy invariants and relationships?
- Does the dataset still represent the scenario?
- Is there any sensitive data or secret?
- Is cleanup safe?
- Is the schema version accurate?
- Which fixture consumers need updates?

If a fixture is shared across suites, run consumer tests or compatibility checks. Never alter a shared fixture to fix one test if doing so silently feeds different data to other suites.

## 33. Reviewing Baseline Changes

Baseline reviews must distinguish intended changes from defects:

- Is there a supporting requirement/change request?
- Is the input fixture at the right revision?
- Did tools/browsers/renderers change?
- Were new normalizations introduced?
- Are there out-of-scope diffs?
- Were tolerances loosened excessively?
- Do performance runs use the same workload and runner?
- Did an authorized owner approve?

Never approve a baseline solely because diffs look small or because the pipeline needs to go green. A single changed pixel or field can signal a critical bug depending on behavior.

## 34. Resolving Conflicts When Multiple Branches Update the Same Asset

Conflicts often arise when multiple branches edit the same expectation, fixture, or golden file:

1. Identify each branch's requirement revision and target release.
2. Determine which changes are approved and their effective dates.
3. Compare diffs semantically rather than merely merging text.
4. Check fixture/schema compatibility.
5. Create a combined baseline candidate when both changes are valid.
6. Re-run consumer tests on the merged outcome.
7. Record decisions and preserve history for both changes.

Never resolve conflicts simply by picking the newest file by timestamp. Two branches may represent different requirements or different release lines.

## 35. Compatibility Between Test Asset Versions and Products

One test suite may support multiple product versions. Maintain a compatibility matrix:

| Test Asset | Product 4.7 | Product 4.8 | Product 5.0 |
|---|---|---|---|
| Test suite 6.1 | Supported | Supported | Unknown |
| Fixture schema v2 | Supported | Adapter required | Unsupported |
| Fixture schema v3 | Unsupported | Supported | Supported |
| API baseline v4 | Supported | Legacy contract | Unsupported |
| API baseline v5 | Unsupported | Current contract | Supported |

This illustrative table shows the latest asset is not always compatible with every product version. CI must pick the right fixtures, expectations, and baselines for the branch/release under test.

Do not update assets on `main` and assume older release branches automatically remain compatible. Maintain backports or version pins when supporting multiple releases.

## 36. Versioning and Backward Compatibility

When schemas/contracts change, determine:

- Are old consumers still supported?
- Are new fields optional or required?
- Do new enums break consumer parsing?
- Are removed fields deprecated beforehand?
- Can old fixtures be converted?
- Which releases still need old baselines?
- Which test suites must run for compatibility?

Test fixture versioning should reflect real compatibility. Labeling a change "minor" when it breaks existing consumers violates versioning semantics.

## 37. Managing Baselines by Release

Baselines can be scoped to:

- Product releases.
- API contract versions.
- Browser/renderer versions.
- Performance environment profiles.
- Dataset versions.
- Locale/device matrices.

A new release may introduce a new baseline while an older release still needs its old baseline to verify hotfixes. Do not delete old baselines simply because a newer baseline exists.

When support for a release expires, apply retention policies and keep at least the manifests/decisions needed for audits. Large artifacts may be archived or moved to colder storage tiers, provided references remain traceable within the required retention window.

## 38. Retention and Recoverability

Retention should reflect:

- Release support windows.
- Defect investigation windows.
- Compliance/audit requirements.
- Privacy/data retention policies.
- Storage costs.
- Regenerability from generators.

Do not retain sensitive data indefinitely merely because it belongs to an old fixture. Keep fixture definitions and sanitized datasets while purging raw snapshots per policy.

Before deleting artifacts:

1. Identify owners and consumers.
2. Verify whether releases remain supported.
3. Check for open defects/audits.
4. Preserve manifests/digests if policy allows.
5. Archive or delete per retention rules.
6. Update references so none point to deleted artifacts.

## 39. Verifying Test Asset Integrity in CI

Pipelines can verify:

- Manifests parse cleanly.
- All IDs/versions resolve.
- Digests match downloaded contents.
- Fixture schema validation passes.
- Golden baselines exist.
- Requirement revisions are valid.
- Test code and fixtures are compatible.
- No references point to expired artifacts.
- No assets were modified outside reviewed commits.

If a digest mismatches, do not run tests with that asset. If baselines or fixtures fail to resolve, mark outcomes `blocked`/`inconclusive` instead of `pass`.

Never substitute checksums for semantic review. Digests prove contents match a reference; they do not prove contents are correct or approved.

## 40. Detecting Out-of-Process Asset Modifications

Warning signs:

- Golden files change without a change request.
- Fixtures in storage have digests differing from manifests.
- Expectations in a branch are edited after pipeline runs.
- Test reports point to nonexistent revisions.
- Assets are fetched from mutable URLs.
- Baseline owners or approval records are missing.

Actions:

1. Stop using unverified assets.
2. Preserve raw reports and observed digests.
3. Compare against repository/artifact history.
4. Identify the actor or pipeline that updated them if audit logs exist.
5. Restore approved revisions.
6. Create a change record if an official update is needed.

Never overwrite with another copy without preserving evidence of the discrepant content.

## 41. Example: Updating Expectations After a Business Rule Change

The old requirement specified confirming orders when the payment provider returned `SUCCESS`. The new requirement demands confirming only after the callback signature is verified.

Workflow:

1. Business/security owners approve the new requirement revision.
2. Related test cases map to the new revision.
3. New expectations require both a valid callback and a valid signature.
4. Fixtures gain callbacks with valid and invalid signatures.
5. Negative tests confirm invalid signatures leave order state unchanged.
6. Response/event baselines update as candidates.
7. Review expectations, fixtures, and evidence.
8. Record the effective release while retaining old expectations for historical runs/releases.

Do not merely flip expectations from `SUCCESS` to `CONFIRMED` while omitting signature checks. Rule changes must bring matching scenarios, fixtures, and traceability.

## 42. Example: Upgrading a Fixture Schema

A service adds a `payment method` field to the order schema:

- Fixture v2 lacks the new field.
- Fixture v3 includes the field per the new schema.
- Product 4.8 accepts v2 via a compatibility adapter.
- Product 5.0 requires v3.

CI must select fixtures appropriate to the product version. Compatibility tests for 4.8 must verify the adapter works; tests for 5.0 must verify the required field. Never mutate fixture v2 in place, as doing so breaks replayability for older releases.

## 43. Example: Updating a Performance Baseline

A release updates runtimes and runner images, and p95 latency rises by 8%. Before accepting a new baseline:

1. Verify workload and dataset are unchanged.
2. Benchmark on both old and new runners to isolate environment impact.
3. Compare across multiple runs rather than a single sample.
4. Cross-check SLAs/NFRs and error rates.
5. Determine whether latency rose due to runtime, product code, or runner.
6. If accepting the change, create a baseline candidate and approval.
7. Record the new runner profile alongside its effective date.

Never raise a baseline from `240 ms` to `260 ms` solely because the new build measures `260 ms`. Determine whether that level remains within targets and has owner approval.

## 44. Rolling Back Expectations, Fixtures, or Baselines

Rollbacks must preserve history:

- Identify the current revision and the prior approved revision.
- Identify affected test runs/builds.
- Restore the exact asset version or pin the manifest.
- Run validation and consumer tests.
- Document rollback rationale and decision-maker.
- Retain the faulty candidate for investigation if needed.
- Never delete audit trails or older reports.

If the new baseline was already used in a release, rolling back may cause subsequent reports to differ. Clearly record effective timestamps and which releases continue using the old baseline.

## 45. Managing Asset Deprecation

Before removing old expectations, fixtures, or baselines:

1. Mark deprecated and document replacements.
2. Identify active consumers.
3. Identify release branches that still need them.
4. Allow a transition window per policy.
5. Warn in pipelines when consumers use deprecated assets.
6. Delete only after zero references remain and owners confirm.
7. Retain history/manifests per retention policy.

Do not delete an asset immediately upon creating a new version if older releases still require testing or defect investigation.

## 46. Troubleshooting Versioned Test Assets

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Same test code gives different results across two runs | Different fixture or config revision | Compare run manifests, seeds, and environments |
| Expectations changed without requirement change | Assertions updated directly | Restore approved expectations and open a review |
| Snapshot mismatch after browser upgrade | Different renderer/fonts/environment | Pin environment or create a separate baseline candidate |
| New fixture breaks legacy suite | Breaking schema/semantics change | Create major fixture version and compatibility adapter |
| Performance baseline fluctuates | Inconsistent workload/runner/cache | Standardize profile and run multiple samples |
| Old report cannot be reproduced | Missing asset versions or expired artifacts | Add manifests/retention for new runs |
| Digest mismatch | Asset modified or wrong download | Invalidate asset, verify storage, restore right version |
| Golden files batch-accepted | Unreviewed auto-updates | Generate candidates, review diffs, require approval |
| Release branch uses incompatible fixture | Incorrect version pin | Use compatibility matrix and lock assets |
| Fixture contains sensitive data | Unsanitized snapshot | Stop sharing, handle per privacy policy, rebuild clean dataset |
| Unknown which tests use a fixture | Missing consumer mapping | Inventory usages and add owners/traceability |
| Rollback alters old report interpretation | Asset versions were not pinned | Restore manifest per run and version history |

## 47. Anti-Patterns to Avoid

- **Editing expectations to pass tests:** legitimizes buggy behavior.
- **Overwriting shared fixtures:** alters test conditions across suites silently.
- **Using the latest baseline for all releases:** loses ability to verify older releases.
- **Storing mutable URLs instead of versions:** contents can change without trace.
- **Omitting seeds:** prevents reproducing random-data failures.
- **Using production dumps as fixtures:** creates privacy and security risks.
- **Auto-accepting golden snapshots:** bakes defects into baselines.
- **Treating checksums as approval:** integrity does not prove semantic correctness.
- **Collapsing all asset versions into test suite version:** hides which component changed.
- **Omitting environment manifests:** cannot tell product drift from environment drift.
- **Deleting old baselines as soon as new ones arrive:** breaks replayability.
- **Lacking fixture owners:** assets go stale or change uncontrollably.
- **Modifying data without bumping revisions:** consumers remain unaware semantics changed.
- **Skipping compatibility checks:** legacy release branches stop running.
- **Updating baselines from one sample:** reacts to noise instead of regressions.

## 48. Checklist for Preserving Expectations, Fixtures, and Baselines History

**Expectations and Requirements**

- [ ] Expectations link to requirement/AC/contract IDs and revisions.
- [ ] Actual and expected values are stored separately.
- [ ] Expectation changes have rationale, owner, and approval.
- [ ] Effective releases/builds are recorded.
- [ ] Old expectation history is retained for supported runs/releases.

**Fixtures and Data**

- [ ] Fixtures have IDs, versions, schema versions, and owners.
- [ ] Definitions and instances are distinguished.
- [ ] Data factories use deterministic seeds/parameters where needed.
- [ ] Runs/workers have isolated namespaces and ownership-based cleanup.
- [ ] Snapshots have digests, storage references, retention, and restore procedures.
- [ ] Sensitive data is sanitized per policy.

**Baselines**

- [ ] Baselines have scope, version, source, and approval.
- [ ] Golden files record input fixture/tool versions and normalization rules.
- [ ] Performance baselines record workload, runner, dataset, and measurement profile.
- [ ] Tolerances are approved with rationale.
- [ ] Candidates are reviewed before becoming active baselines.
- [ ] Old baselines are retained per release/retention policy.

**Run Provenance and Operations**

- [ ] Run manifests record product/test/requirement/expected/fixture/baseline/environment/gate versions.
- [ ] Artifacts have immutable references and digests where appropriate.
- [ ] CI verifies integrity and compatibility before execution.
- [ ] Reports and defects preserve the manifest of the original run.
- [ ] Rollbacks/deprecations have owners, effective dates, and audit history.
- [ ] Compatibility matrices stay updated for supported releases.

Preserving change history for expectations, fixtures, and baselines ensures every test result can be interpreted in the exact context that produced it. Version each asset type under its own lifecycle, link them through run manifests, keep expectations separate from actuals, and update baselines only after verifying approved changes. When fixtures have schemas and owners, artifacts carry digests and retention, and CI checks provenance alongside compatibility, the team can reproduce failures, compare releases, and maintain test suites without losing evidence from past runs.
