# Managing Test Code Alongside Source and Execution Configuration

Test code, product code, and execution configuration together produce a test result. When source code changes while tests follow a different version, or when tests run with unmanaged configuration and dependencies, the team cannot easily tell which exact combination a CI result reflects. A run may pass on a developer machine yet fail in CI because of differences in runtime, browser, data, feature flags, or dependent service versions.

Managing test code alongside source and execution configuration helps the team trace relationships across product changes, tests, data, dependencies, and environments. The goal is that every run can identify the exact revision tested, reproduce the required conditions, and explain the result later.

## 1. Components That Require Version Management

A test run usually depends on more components than just test files:

| Component | Examples | Information to Manage |
| --- | --- | --- |
| Product source | Java, TypeScript, service code | Commit SHA, branch, release/tag |
| Test source | Unit, API, integration, UI, contract tests | Commit SHA, suite/module version |
| Build configuration | Maven/Gradle, npm scripts, compiler options | Configuration files and plugin versions |
| Dependency | JUnit, Playwright, testcontainers, mock libraries | Version and lockfile |
| Runtime/toolchain | JDK, Node.js, Python, browser, driver | Version or image digest |
| Test configuration | Profile, timeout, feature flag, endpoint | Configuration file, schema, and revision |
| Test data | Fixture, seed, factory, dataset | Version, checksum, or dataset ID |
| Environment definition | Container, service compose, infrastructure code | Commit and image digest |
| CI pipeline | Workflow, job, reusable action | Revision of the pipeline and action |
| Test result/artifact | JUnit XML, logs, traces, screenshots | Run ID, attempt ID, checksum, and generating source |

Not all data should be stored directly in Git. Source code, manifests, non-secret configurations, migrations, and small fixtures are usually suitable for version control. Secrets, real personal data, and large artifacts should be stored in dedicated systems with explicit access controls, retention, and references.

## 2. Why Should Tests Stay with Source?

When tests verify a product change, the two parts are usually closely coupled. A pull request that changes a business rule should update the corresponding tests in the same change set. Reviewers can inspect the implementation and verification evidence in one context; CI runs the tests on the exact commit under review.

Benefits:

- Tests and source are reviewed together.
- A single commit can be checked out to obtain the matching code and tests.
- Git history shows which change altered both behavior and tests.
- CI verifies the exact candidate commit rather than an independent test branch whose version may have drifted.
- `bisect` or `revert` can be used to locate the revision that introduced a regression.
- API, schema, or contract changes can ship together with corresponding tests and migrations.

Putting tests in the same repository does not mean every test must live in the same directory as production code. Tests can be organized by module or layer, provided that version relationships and builds are clearly managed.

## 3. When to Use the Same Repository vs. a Separate Repository

### Same Repository

Suitable when tests depend directly on the structure, API, or behavior of the product and must change synchronously. This is usually the simplest choice for unit tests, component tests, integration tests, and most regression tests of an application.

### Separate Repository

Can be suitable when a test framework is shared across multiple products, tests are released as an independent product, or the testing team needs a separate release cadence. When separating them, you must manage the compatibility contract between the test package and product versions.

| Criterion | Same Repository | Separate Repository |
| --- | --- | --- |
| Source/test synchronization | Easy to update in the same pull request | Requires coordinating revisions or package releases |
| Change history | A single commit can capture end-to-end changes | History is split across multiple repositories |
| Reproducibility | Checking out one commit retrieves both source and tests | Requires a manifest pinning multiple repositories |
| Test reuse | Requires internal modules/packages | Easy to publish shared packages |
| Primary risks | Large repository, complex pipelines | Version drift and compatibility mismatch |

If tests are kept separate, do not reference a continuously moving branch such as `main` to run release testing. Pin the test repository to a commit SHA or an immutable tag, and record that reference in the run manifest.

## 4. Directory Structure and Ownership Boundaries

The structure should show which module a test belongs to and which configuration applies to each layer. Example:

~~~text
project/
  src/
    main/
    test/
      unit/
      component/
      integration/
      contract/
      e2e/
  test-support/
    fixtures/
    builders/
    assertions/
  config/
    test/
      defaults.yml
      local.example.yml
      ci.yml
  infra/
    test-environment/
      compose.yml
      containers/
  .github/
    workflows/
      test.yml
  pom.xml
  mvnw
  mvnw.cmd
~~~

This is only one way to organize a project. Gradle, npm, or monorepo projects may use different structures. What matters is that each test suite has a defined owner, run command, dependencies, and configuration. Shared test support should be managed like an internal API: helper changes can affect multiple suites and should undergo review along with compatibility checks.

## 5. Synchronizing Source and Test Changes in Commits

When a source change alters behavior, the pull request should include tests confirming the new behavior or updating existing tests. Reference workflow:

1. Create a branch from a defined base revision.
2. Modify source and related tests in the same change set when they are directly coupled.
3. Update migrations, fixtures, or configuration if the change requires them.
4. Run targeted and related tests locally.
5. Inspect the diff to ensure tests still assert the intended contract.
6. Open a pull request describing the behavior change and execution evidence.
7. CI checks out the exact commit under review and runs tests according to policy.
8. Merge only after required gates and reviews pass.

Do not update expected values just to make a test pass without verifying that the requirement actually changed. If the new behavior is intentional, clearly document the contract change, compatibility impact, and required migrations.

A test-only commit can still be valid, for example to increase coverage for existing behavior. That commit should describe the requirement or risk being covered and run against the exact source revision.

## 6. Branches, Commits, and Tags

Use branches to isolate changes, small meaningful commits, and immutable tags to mark release milestones.

Useful conventions:

- Branch names tied to the issue or change objective.
- Commit messages describing the behavior or configuration changed.
- Pull requests linked to issues, requirements, or defects.
- Release tags never moved after release.
- Build artifacts recording commit SHA and version rather than branch name alone.
- Test reports recording the actual source revision and test revision.

Example:

~~~text
git switch -c fix/order-total-rounding
git add src test
git commit -m "Fix order total rounding and add regression coverage"
git rev-parse HEAD
~~~

These commands illustrate operations on the current branch. In a pipeline, capture the SHA from the actual checkout and include it in report metadata. Do not use a branch name as the sole identifier because branch contents change with new commits.

## 7. Versioning Test Suites

Not every project needs a separate version number for individual test files. When tests and source share a repository, the commit SHA is usually sufficient to identify both precisely. A separate version is useful when the test suite is released or consumed independently.

Distinguish among:

- Product version: version of the application or service under test.
- Test suite version: version of the test suite or test package.
- Test data version: version of fixtures/datasets.
- Environment version: version of images, runtimes, and infrastructure.
- Pipeline version: revision of workflows and reusable actions.

If releasing a test suite independently, semantic versioning can be applied according to its compatibility contract:

| Test Suite Change | Reference Version Level |
| --- | --- |
| Internal bug fix without changing usage interfaces | Patch |
| Compatible new tests, options, or report fields | Minor |
| Breaking changes to interfaces, config schemas, or runner behavior | Major |

Do not bump a version just because a new test case is added if the suite has no independent release convention. The commit SHA and manifest remain more accurate evidence than a generic version label.

## 8. Managing Dependencies and Lockfiles

Test dependencies can directly affect results. Changing JUnit, Playwright, browser drivers, testcontainers, or build plugins can alter test discovery, timing, assertions, report formats, and retry handling.

Recommended practices:

- Declare dependency versions explicitly.
- Commit lockfiles or dependency locks when supported by the ecosystem.
- Pin versions of build plugins and toolchains.
- Avoid dynamic versions such as `latest` or uncontrolled ranges in critical CI runs.
- Update dependencies via separate pull requests or reviewable change sets.
- Run relevant test suites after upgrades.
- Record dependency resolution in build logs or manifests.
- Maintain a process for security updates and handling end-of-life dependencies.

Maven example declaring a concrete version:

~~~xml
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <version>5.11.4</version>
  <scope>test</scope>
</dependency>
~~~

Gradle example using a version catalog:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

Versions in these examples only illustrate syntax and are not recommendations for current version selection. Use versions tested and approved by the project.

## 9. Managing Execution Configuration

Configuration that affects results must be managed alongside source history. Examples: test profiles, timeouts, locales, timezones, feature flags, base URLs, browser options, parallelism, retry policies, and dependent service endpoints.

Principles:

- Store non-secret default and CI configurations in the repository.
- Separate environment-specific values using clearly named overlays.
- Define schemas or validation for configuration to catch invalid keys and missing values.
- Avoid undocumented differences in defaults for the same key between local and CI.
- Record effective values in reports if they affect behavior.
- Use environment variables or a secret manager for sensitive information.
- Never commit tokens, passwords, private keys, or real personal data.
- Provide an example file so runners know which variables are required.

Example test configuration file:

~~~yaml
test:
  timeoutSeconds: 30
  locale: vi-VN
  timezone: Asia/Ho_Chi_Minh
  parallelism: 4
  retry:
    maxAttempts: 1
service:
  baseUrl: http://localhost:8080
~~~

Actual configuration files may use profiles or environment variables. Reports should record the resolved profile and configuration values; never log secrets or tokens.

## 10. Managing Test Data and Fixtures

Test data is part of the execution conditions. If fixtures change without versioning, the same commit can produce different results over time.

Manage:

- Seed scripts and fixture files along with their change history.
- Dataset ID, version, or checksum.
- Schema version and required migrations.
- Factory/builder code and data generation rules.
- Dedicated test accounts and namespaces per run.
- Reset and cleanup procedures and handling of leftover data.
- Synthetic data instead of real personal data.
- References to large datasets in a versioned artifact/data store.

Do not commit large database dumps or secrets to make tests reproducible. You can store deterministic data-generation scripts and references to snapshots managed in an appropriate system. If a snapshot is no longer available, report the reproducibility limitation.

## 11. Versioning Test Environments

Test environments should be defined as code and versioned. Container images, service images, browsers, drivers, runtimes, databases, and message brokers can change results.

For example, container images should pin immutable tags or digests:

~~~yaml
services:
  database:
    image: postgres:16.4
  application:
    image: registry.example.test/app:1.8.2
~~~

In environments requiring strict reproducibility, pin digests instead of tags alone, since tags can be updated. The example above illustrates structure; replace with registries and versions approved by the organization.

Minimum items to record:

- OS or base image.
- Runtime and toolchain versions.
- Browser and driver versions if UI tests are present.
- Database, broker, and service dependency versions.
- Infrastructure definition revision.
- Feature flags and environment configuration.
- Region/locale/timezone if they affect behavior.

Do not assume local and CI are identical merely because they run the same test command. Compare environment fingerprints when results differ.

## 12. Managing Migrations and Schema Compatibility

When source code changes database or event schemas, tests and migrations must be versioned together. If tests run against a schema different from the application revision, results may not reflect a system that can actually be deployed.

For database migrations:

- Put migrations under version control alongside the source that owns the schema.
- Give migrations clear ordering and identifiers.
- Test upgrading from supported schemas, not only creating a fresh empty database.
- Verify existing data after migration.
- Verify rollback or forward-fix strategies according to policy.
- Maintain compatibility during rolling deployments if multiple versions run simultaneously.
- Tie test runs to the actual schema/migration revision.

For event/API contracts, version schemas and test consumer/provider compatibility. Changing required fields or semantics can be a breaking change even if the code compiles cleanly.

## 13. Versioning CI/CD Pipelines

The pipeline is part of the execution environment. A workflow change can prevent test discovery, switch profiles, check out the wrong commit, or skip artifacts.

Version-manage:

- Workflow YAML and build/test scripts.
- Reusable workflows or shared actions.
- Container image and action references.
- OS/runtime/browser matrices.
- Triggers and test selection.
- Timeout, retry, parallelism, and fail-fast policies.
- Artifact uploads, retention, and report aggregation.
- Runner permissions and secret scopes.

When using external actions, prefer pinning by immutable commit SHA or an organization-approved pinning mechanism. For internal reusable workflows, record the exact revision so you know which pipeline generated a report.

## 14. Manifest Linking Source, Tests, and Environment

A run manifest lets others know the exact combination tested. Example:

~~~yaml
run:
  id: regression-2026-12-11-0042
  pipeline_revision: ci-workflow-sha
source:
  repository: orders-service
  commit: product-commit-sha
test:
  repository: orders-service
  commit: product-commit-sha
  suite: regression
  selection: regression-manifest-v7
dependencies:
  lockfile_checksum: sha256-example
environment:
  image_digest: sha256-image-example
  runtime: jdk-21
  database: postgres-16
configuration:
  profile: ci
  config_revision: config-commit-sha
data:
  fixture_version: orders-fixture-v12
result:
  report_ref: artifacts/regression-0042/junit.xml
~~~

This is a structural example. References and checksums in real reports must be values captured from the actual run. Do not leave placeholders in reports published as execution evidence.

Manifests should be generated automatically from checkout, build tools, container runtime, and test runner. Avoid manually entering revisions because typos are common.

## 15. Reproducing an Old Run

When investigating a regression, reproduce the exact original combination before varying factors one by one:

1. Retrieve the run ID and manifest of the run.
2. Check out the exact source commit.
3. Check out the exact test revision if tests reside in a separate repository.
4. Install dependencies according to the recorded lockfile.
5. Use the exact runtime, browser, container images, and service versions.
6. Load the exact test configuration and fixture version.
7. Initialize data to the defined starting state.
8. Execute with the same test selection and execution policy.
9. Compare raw reports and artifacts against the original run.
10. Document any factor that can no longer be reproduced.

If a dependency or image has been deleted, full reproducibility cannot be claimed. Document the missing piece and use preserved artifacts/caches if policy permits.

## 16. Releasing and Compatibility Between Test Suites and Products

If a test suite is released separately, define a compatibility matrix. For example, a contract test version may support a certain range of product versions; a newer version may require a newer schema.

| Component | Must Record |
| --- | --- |
| Test suite release | Version, commit, release date |
| Product release | Supported versions or commits |
| Runtime | Tested version range |
| Test data/schema | Compatible versions |
| Environment | Verified images or profiles |
| Breaking changes | Changes to config, commands, report schemas, or dependency APIs |

Do not assume the latest test suite always works with older products. When running a compatibility matrix, each combination needs its own run ID and manifest.

## 17. Handling Version Drift Across Source, Tests, or Config

Version drift commonly occurs when a test suite is updated independently, a pipeline uses a different branch, or configuration is modified outside the repository.

When drift is detected:

- Identify the actual revision of each component.
- Compare against the manifest or release compatibility matrix.
- Check whether tests are asserting the contract of a different product version.
- Verify config schemas and migrations.
- Re-run on a supported combination.
- Mark invalid runs as `NOT_COMPARABLE`.
- Create a change request to synchronize versions and add automated checks.

Do not modify test expectations to mask a version mismatch. First determine which product, test, and config are authoritative for the release being evaluated.

## 18. Change Management and Rollback

Every test/config change needs history and a path back to a known revision:

- Use pull requests to review code, fixtures, dependencies, and pipelines.
- Split large changes into commits with clear intent.
- Keep tags or release artifacts immutable.
- Save the run manifest before updating toolchains.
- Upgrade dependencies in small batches to isolate root causes easily.
- When a regression appears, revert or forward-fix following release procedures.
- Do not force-update released tags or alter old reports to hide history.
- If rolling back configuration, record the restored revision and re-run relevant gates.

Test code rollbacks and product code rollbacks must be coordinated. A new test may not run against an older product; a product rollback may require a compatible test revision. Manifests help identify matching revision pairs.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Versioning only source, not tests | Unknown which tests produced the result | Record test commit or suite release |
| Separate test repo always running latest branch | Non-reproducible results | Pin commit or immutable tag |
| Not committing lockfiles | Dependency resolution drifts over time | Use lockfiles and explicit versions |
| Using mutable container tags | Same config creates different environments | Pin digests when strict reproducibility is needed |
| Committing secrets into config | Credential leakage | Use secret manager/CI secrets |
| Saving only profile name without resolved values | Cannot explain local/CI differences | Save config fingerprint and non-sensitive values |
| Editing fixtures without bumping version | Old results hard to reproduce | Version seeds/datasets |
| Changing pipelines without review | Tests skipped or run on wrong revision | Version workflows and actions |
| Running migrations only on empty databases | Misses real data upgrade bugs | Test from supported schemas |
| Moving an already-used release tag | Loses artifact immutability | Publish a new tag |
| Saving only summaries and discarding raw reports | Difficult to analyze specific tests/attempts | Store raw reports and artifacts per retention policy |

## 20. Checklist for Versioning Test Code, Source, and Configuration

- [ ] Identify repositories owning source, tests, fixtures, and configuration.
- [ ] Update tests alongside behavior changes in the same change set when appropriate.
- [ ] Every run records source commit and test revision.
- [ ] Independent test suites have versions and compatibility contracts.
- [ ] Dependencies and build plugins have explicit versions.
- [ ] Lockfiles are stored and enforced in CI.
- [ ] Runtimes, browsers, drivers, and container images are pinned or recorded.
- [ ] Default and CI configurations are versioned; secrets stay outside the repository.
- [ ] Test data, seeds, fixtures, and schema revisions are identified.
- [ ] Migrations and contract schemas are compatibility-tested.
- [ ] Pipelines, reusable actions, and test selections are versioned.
- [ ] Run manifests link source, tests, config, environment, and data.
- [ ] Raw reports and artifacts have run IDs, retention, and references.
- [ ] Old runs can be checked out and reproduced within stated limits.
- [ ] Compatibility matrices are used when test suites release separately.
- [ ] Pull request reviews cover related source, test, config, and pipeline changes.
- [ ] Rollbacks preserve revision history and do not alter old reports.

Managing test code alongside source and execution configuration is how test results stay anchored to the exact versions and conditions that produced them. When source and tests stay synchronized, dependencies and environments are pinned, fixtures and configurations are versioned, pipelines are managed as code, and every run has a complete manifest, the team can reproduce results, investigate regressions, and ship changes with clear traceability evidence.
