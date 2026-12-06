# Splitting Unit, Integration, and End-to-End Tests into Appropriate Jobs

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on GitLab CI/CD pipeline design using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

A good testing pipeline does not lump every kind of test into a single command. Unit tests, integration tests, and end-to-end tests differ in scope, speed, dependencies, and diagnostics. Separating them into appropriate jobs enables fast failure feedback, provides the right services and resources for each test type, and clarifies the exact quality aspect each step verifies.

After this lesson, learners can distinguish the three testing tiers, design corresponding jobs and stages in `.gitlab-ci.yml`, declare required dependencies and services, collect test reports, organize parallel test execution, and handle slow or unstable tests.

## 1. Distinguishing the Three Testing Tiers

The three test tiers differ primarily in the scope they verify and the number of real components required to participate.

| Test Type | Verification Scope | Common Dependencies | Speed and Cost | Commonly Detected Defects |
| --- | --- | --- | --- | --- |
| Unit test | A single isolated function, class, or small component | Source code, test library, mocks/fakes | Fast; typically runs many tests | Logic bugs, boundary conditions, data handling, and exceptions |
| Integration test | Interactions between multiple components or with backing systems | Database, cache, message broker, filesystem, or test API | Moderate; requires starting services and preparing data | Query errors, mapping, transactions, serialization, communication, and configuration |
| End-to-end (E2E) test | Business workflow from the user entry point to the final outcome | Running application, frontend/API, database, related services, and browser or client | Slower and more resource-intensive | Broken business flows, multi-layer integration, navigation, and environment configuration |

Example for an order placement feature:

- Unit tests verify the total-calculation function correctly applies discounts and taxes.
- Integration tests verify the order service writes data properly to PostgreSQL and publishes an event to the message broker.
- E2E tests log in, add an item to the cart, pay via a mock gateway, and confirm the order appears in the UI.

A test is not classified solely by its folder name or framework. Look at the real components the test needs to spin up. A test calling a real database is usually an integration test; a test driving a browser through the entire application flow is usually an E2E test.

## 2. Designing Jobs Around the Characteristics of Each Test Type

A job should have a clear testing objective, observable runtime, and minimal dependency set. Stages can be organized as follows:

```mermaid
flowchart TD
    A[Commit or merge request] --> B[Build]
    B --> C[Unit tests]
    B --> D[Integration tests]
    C --> E[Quality gate]
    D --> E
    E --> F[Deploy review environment]
    F --> G[End-to-end tests]
    G --> H[Package or release]
```

Unit and integration tests can run in parallel after the build completes. E2E tests typically run after the application has been deployed to an isolated test environment. Pipelines can use `needs` to express direct dependencies, avoiding forcing a job to wait on unrelated jobs.

### Unit Test Job

Unit tests normally do not require a database or external services. The job should focus on installing dependencies, running tests quickly, and exporting reports:

```yaml
unit-tests:
  stage: test
  script:
    - ./scripts/test-unit.sh
  artifacts:
    when: always
    reports:
      junit: reports/unit/junit.xml
    paths:
      - reports/unit/
    expire_in: 1 week
```

This job can use a standard build image, dependency cache, and general-purpose runner. There is no need to declare service containers if tests already mock or fake external dependencies. If a unit test requires network access or a real database, review the test boundary because it may be testing more than a single small unit.

### Integration Test Job

Integration tests require the real components that the application interacts with. Declare them with `services` or provision a dedicated test environment. Example using PostgreSQL:

```yaml
integration-tests:
  stage: test
  image: node:22-bookworm
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-test-only"
    DATABASE_URL: "postgres://runner:ci-test-only@db:5432/app_test"
  script:
    - ./scripts/wait-for-postgres.sh db 5432
    - ./scripts/test-integration.sh
  artifacts:
    when: always
    reports:
      junit: reports/integration/junit.xml
    paths:
      - reports/integration/
    expire_in: 1 week
```

The password in this example is only for an ephemeral CI database, not for real environments. For sensitive data or shared services, manage credentials through CI/CD variables/secrets and expose them only to jobs that need them.

The job must check readiness before running tests. A container in the running state does not guarantee the database is ready to accept connections. The `wait-for-postgres.sh` script should attempt connections within a bounded timeout, return a clear error if it expires, and never loop infinitely.

### End-to-End Test Job

E2E tests require a running application. You can deploy a dedicated review environment for the pipeline or launch a temporary stack inside the job. Example of an E2E job receiving the URL of a review environment:

```yaml
e2e-tests:
  stage: e2e
  image: mcr.microsoft.com/playwright:v1.51.0-noble
  variables:
    E2E_BASE_URL: "$REVIEW_APP_URL"
  script:
    - test -n "$E2E_BASE_URL"
    - ./scripts/wait-for-http.sh "$E2E_BASE_URL/health"
    - npx playwright test
  artifacts:
    when: always
    reports:
      junit: reports/e2e/junit.xml
    paths:
      - reports/e2e/
      - test-results/
    expire_in: 1 week
```

The Playwright image must match the Playwright version used in the project; pin the appropriate image version instead of using an arbitrary mutable tag. `REVIEW_APP_URL` must be produced by the deploy review job or supplied by a managed test environment. If E2E tests require data, seed dedicated data for the pipeline and clean it up after execution.

## 3. Using `stages` and `needs` to Express Dependencies

`stages` group jobs into phases and provide a default execution order. Jobs in the same stage can run in parallel when runners and resources permit. `needs` lets a job declare direct dependencies, allowing the pipeline to start work earlier once its inputs are ready.

Example:

```yaml
stages:
  - build
  - test
  - deploy-review
  - e2e

build-app:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/

unit-tests:
  stage: test
  needs:
    - job: build-app
      artifacts: false
  script:
    - ./scripts/test-unit.sh

integration-tests:
  stage: test
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/test-integration.sh dist/

deploy-review:
  stage: deploy-review
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  script:
    - ./scripts/deploy-review.sh dist/
  environment:
    name: review/$CI_COMMIT_REF_SLUG

e2e-tests:
  stage: e2e
  needs:
    - job: deploy-review
      artifacts: false
  script:
    - ./scripts/test-e2e.sh "$REVIEW_APP_URL"
```

`unit-tests` and `integration-tests` both wait on the build but can run in parallel. The integration job fetches artifacts because it needs the build output; unit tests only need the build status, so they skip downloading artifacts. The deploy review job waits for the build and both test groups. E2E tests start only after the review environment is ready.

In a real pipeline, `deploy-review` needs to pass the URL to `e2e-tests` via an explicit mechanism, such as a dotenv report generated from the environment URL or an appropriately scoped environment variable. Do not assume shell variables from an earlier job automatically exist in a later job.

## 4. Choosing Suitable Runners and Images for Each Tier

Not every test type needs to run on the same runner or the same image. Select the environment based on the tools and permissions the tests require:

| Job | Typical Image/Runner | Key Requirements |
| --- | --- | --- |
| Unit | Project build image; general-purpose Linux runner | Matching JDK/Node/.NET SDK, dependency cache, and moderate resources |
| Integration | Build image plus database/cache/broker services | Networking between job and services, readiness checks, ports, and isolated test data |
| E2E | Browser automation or client test image | Compatible browser/driver, sufficient CPU/RAM, environment URL, and restricted access |

If E2E tests require a browser, avoid installing mismatched browser and driver versions on every run. Use a standardized image aligned with the test framework version. If integration tests need a database, use a per-job service container instead of a long-lived shared database whenever possible.

Runners with access to staging or production should not be used indiscriminately for tests from forks or untrusted code. Separate runners by trust level, protected refs, and environment permissions. Tests that do not need production secrets must never be granted those secrets.

## 5. Managing Test Data

Test data determines result repeatability. The three testing tiers typically handle data preparation and cleanup differently:

- **Unit:** use in-memory fixtures, factories, mocks, or fakes. Tests should not depend on execution order or shared data.
- **Integration:** create a dedicated database/schema or namespace per job; run migrations and minimal seed data; clean up data upon completion or use ephemeral per-job services.
- **E2E:** create an isolated tenant/user/cart/order per pipeline or shard; avoid shared accounts and shared data that cause tests to contend with one another.

Never put personal data or unsanitized production dumps into a test environment. Test data should be synthetic, anonymized, or contain only artificial information. Credentials used for testing must have least privilege, short lifetimes, and no access to production resources.

### Avoiding Order-Dependent Tests

A test must prepare its own data and clean up what it creates. If test B only succeeds after test A because A creates a shared record, parallel execution can make results unstable. Use independent fixtures, transaction rollbacks, or dedicated namespaces so tests can run in any order.

### Isolating Across Pipelines and Shards

When multiple pipelines run concurrently, use a unique identifier based on `CI_PIPELINE_ID`, `CI_JOB_ID`, or the shard index to create an isolated schema/tenant. Do not use a single fixed database name across all pipelines if runners can execute concurrently.

Example:

```yaml
integration-tests:
  variables:
    TEST_SCHEMA: "ci_${CI_PIPELINE_ID}_${CI_JOB_ID}"
  script:
    - ./scripts/create-test-schema.sh "$TEST_SCHEMA"
    - ./scripts/test-integration.sh "$TEST_SCHEMA"
  after_script:
    - ./scripts/drop-test-schema-if-exists.sh "$TEST_SCHEMA"
```

`after_script` can run when `script` fails, but it is not a guaranteed cleanup mechanism in every scenario, such as a killed runner or a disconnected host. For external resources, use a TTL or periodic cleanup job to reclaim orphaned data.

## 6. Collecting Test Reports and Quality Metrics

GitLab can display JUnit reports, coverage, and other quality reports in the merge request/pipeline UI. Jobs must generate the declared format and output path.

```yaml
unit-tests:
  script:
    - ./scripts/test-unit.sh --junit reports/unit.xml
  artifacts:
    when: always
    reports:
      junit: reports/unit.xml
    paths:
      - reports/unit.xml
    expire_in: 7 days
```

`reports:junit` lets GitLab parse test results and display total tests, failed tests, and related details. `paths` lets users download the report file as a regular artifact. Ensure the report is generated even when tests fail if investigation is needed; `when: always` cannot produce a report if the process terminates before writing the file.

### Coverage

Coverage can be extracted from a GitLab-supported report format or from test tool output via a `coverage:` regex. The regex must match the actual output line of the tool. Do not reuse one generic regex across different languages/frameworks if output formats differ.

Illustrative example:

```yaml
unit-tests:
  script:
    - ./scripts/test-with-coverage.sh
  coverage: '/TOTAL.*\s+(\d{1,3}%)/'
```

The regex is only an example; inspect your project's test tool output to avoid empty or inaccurate coverage reporting. If a minimum threshold is needed, create a dedicated quality gate or use the test tool's coverage threshold configuration to fail the job when requirements are not met.

### Keeping Secrets Out of Artifacts

Test reports and logs can contain request headers, tokens, connection strings, or sensitive data. Store only the required report directories, redact sensitive data, and set an appropriate `expire_in`. Do not upload the entire workspace just to keep a single JUnit file.

## 7. Controlled Parallel Test Execution

Unit tests can usually be split by package/module because they run fast and have few dependencies. Integration and E2E tests can also be sharded, but require data isolation and avoiding resource contention.

GitLab supports `parallel` to run multiple instances of the same job:

```yaml
unit-tests:
  stage: test
  parallel: 4
  script:
    - ./scripts/test-unit.sh --shard "$CI_NODE_INDEX/$CI_NODE_TOTAL"
```

`CI_NODE_INDEX` and `CI_NODE_TOTAL` can be used to partition tests if the tool supports it. With `parallel: 4`, GitLab creates four job instances. If the script does not partition tests by index, all four jobs will rerun the same test suite, wasting resources without shortening execution time.

`parallel:matrix` can be used to run tests across multiple runtime versions or operating systems:

```yaml
compatibility-tests:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
        OS_IMAGE: ["ubuntu", "alpine"]
  image: "registry.example.invalid/ci/java-$JAVA_VERSION:$OS_IMAGE"
  script:
    - java -version
    - ./scripts/test-compatibility.sh
```

Images constructed from matrix variables must exist and be valid for each combination. This example requires the registry to host the corresponding images; avoid dynamic strings if GitLab cannot resolve the image or if tags are unmanaged. For E2E tests, limit the shard count to avoid overloading the review environment or external services.

## 8. Selecting Tests by Pipeline Type

It is not always necessary to run the entire E2E suite on every push. You can run fast unit tests on every branch/MR, integration tests for backend-related changes, and full E2E tests on merge requests or the default branch.

Example using `rules`:

```yaml
unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - ./scripts/test-unit.sh

integration-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/test-integration.sh

e2e-tests:
  stage: e2e
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/test-e2e.sh
```

`rules` are evaluated in order. If no rule matches, the job is not added to the pipeline. In real projects, coordinate `workflow:rules` with job rules to avoid unintentionally creating duplicate push and merge request pipelines.

Do not use rules to skip mandatory tests just because they take long to run. If the E2E suite is too slow, shard it, select a well-justified subset based on changes, or run the full suite at a clear checkpoint before release.

## 9. Handling Flaky Tests and Timeouts

A flaky test is one that sometimes passes and sometimes fails with the same code and inputs due to timing, shared data, network dependencies, execution order, or an unstable environment. Retries can reduce pipeline blocking from transient errors, but should never mask broken tests.

Common causes include:

- E2E tests waiting for a fixed duration instead of waiting for UI/API conditions.
- Integration tests sharing a database, port, or account across multiple jobs.
- Order-dependent tests or leftover data from previous runs.
- Services not yet ready when tests begin.
- Tests depending on external services, public networks, or rate limits.
- Runners running out of CPU/RAM when multiple jobs run in parallel.
- Tests failing to clean up temporary processes, containers, or data.

Remediation measures:

1. Use readiness/condition-based waits instead of fixed sleeps whenever possible.
2. Isolate data, schemas, tenants, and accounts per pipeline/job.
3. Set appropriate timeouts for individual tests and the overall job.
4. Save screenshots, browser traces, service logs, or reports on failure, while redacting secrets.
5. Track flake frequency and assign owners to fix root causes.
6. Retry only likely transient errors; do not turn retries into a substitute quality gate.

GitLab allows configuring `retry` at the job level, but retrying an entire job re-runs many already-passing tests and increases load. If the test framework supports per-test retries, use them sparingly and report flaky tests separately. A test that passes only after a retry still needs investigation.

## 10. Diagnosing Failures in a Testing Tier

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Unit test fails fast | Logic, fixture, dependency, or compilation error | Read assertions/stack trace and rerun the test in isolation |
| Integration test connection refused | Service not ready, wrong alias/port, or containers not on the same network | Check service logs, readiness, hostname, and port |
| Integration test fails in parallel | Shared data/schema/port or order-dependent test | Isolate namespaces per job and inspect cleanup |
| E2E test timeout | App not ready, browser mismatch, unstable selector, or slow environment | Check health endpoint, browser version, trace, and screenshot |
| Job missing report | Test tool did not generate the file, wrong path, or job stopped before writing | Check logs, `artifacts:reports`, and workspace |
| Test job does not appear | `rules` or `workflow:rules` did not match | Check pipeline source, ref, and rule order |
| Job pending | No matching runner or concurrency exhausted | Check tags, runners, resources, and dependency status |
| Test fails only on CI | Timezone, locale, OS, architecture, permissions, or env var differences | Compare image, runtime, config, and metadata between local and CI |

When investigating, separate three questions: was the test job created in the pipeline; did a runner execute the job; and did the test fail inside the application/service environment. This triage prevents modifying test code when the real issue lies in `rules`, runners, or services.

## 11. Reference Pipeline for the Three Test Tiers

The consolidated example below illustrates build, unit, integration, and E2E stages. Scripts, report paths, images, and URLs should be adapted to the actual application structure.

```yaml
stages:
  - build
  - test
  - deploy-review
  - e2e

build-app:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

unit-tests:
  stage: test
  needs:
    - job: build-app
      artifacts: false
  script:
    - ./scripts/test-unit.sh
  artifacts:
    when: always
    reports:
      junit: reports/unit/junit.xml
    expire_in: 1 week

integration-tests:
  stage: test
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-test-only"
    TEST_DATABASE_URL: "postgres://runner:ci-test-only@db:5432/app_test"
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/wait-for-postgres.sh db 5432
    - ./scripts/test-integration.sh dist/
  artifacts:
    when: always
    reports:
      junit: reports/integration/junit.xml
    expire_in: 1 week

deploy-review:
  stage: deploy-review
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  script:
    - REVIEW_APP_URL="$(./scripts/deploy-review.sh dist/)"
    - test -n "$REVIEW_APP_URL"
    - printf 'REVIEW_APP_URL=%s\n' "$REVIEW_APP_URL" > review.env
  artifacts:
    reports:
      dotenv: review.env
    expire_in: 1 day
  environment:
    name: review/$CI_COMMIT_REF_SLUG

e2e-tests:
  stage: e2e
  needs:
    - job: deploy-review
      artifacts: true
  script:
    - ./scripts/wait-for-http.sh "$REVIEW_APP_URL/health"
    - ./scripts/test-e2e.sh "$REVIEW_APP_URL"
  artifacts:
    when: always
    reports:
      junit: reports/e2e/junit.xml
    paths:
      - reports/e2e/
    expire_in: 1 week
```

In this example, the build produces `dist/`; unit tests verify isolated logic; integration tests use a PostgreSQL service; deploy review provisions a temporary environment; and E2E tests run against the URL passed via a dotenv artifact. The deploy review job runs only after unit and integration tests succeed under default dependency behavior. If the deploy script produces the URL differently, adjust the `review.env` generation accordingly and never write credentials into a dotenv report.

For large projects, you can split unit, integration, and E2E configurations into separate YAML files and use `include`, while keeping clear conventions for job names, stages, report paths, and dependencies so maintainers can follow the full pipeline.

## 12. Test Job Design Checklist

- Each job has a clear testing objective and scope.
- Unit tests do not start external services unless necessary.
- Integration tests declare dedicated services, readiness checks, credentials, and data.
- E2E tests have an isolated application environment, browser/client, and data.
- `stages`/`needs` accurately represent dependencies and allow independent branches to run in parallel.
- JUnit/coverage reports have valid paths and are saved even on test failure when needed for investigation.
- Artifacts contain only necessary reports or outputs, with no secrets.
- Parallel/sharded setups divide tests and data without contention.
- Timeouts and retries are configured deliberately; flaky tests have owners and remediation plans.
- Runners and secrets are scoped according to pipeline trust level.
- `rules` do not accidentally skip mandatory quality gates or trigger duplicate pipelines.

Separating unit, integration, and E2E tests into dedicated jobs lets the pipeline communicate exactly what is being verified, which environment is needed, and which tier failed. When dependencies, data, reports, and runners are clearly organized, teams get rapid feedback on every commit while retaining a comprehensive verification gate before release.
