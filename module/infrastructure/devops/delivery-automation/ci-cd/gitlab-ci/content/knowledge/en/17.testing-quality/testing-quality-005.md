# Isolating Test Data and Cleaning Up Resources After Testing

Testing in a CI/CD pipeline requires predictable data, independent environments, and reliable cleanup after execution. If multiple jobs or pipelines write to a shared database, bucket, or queue simultaneously, test results can become dependent on execution order. A job that fails mid-run can also leave behind schemas, files, or cloud resources that affect subsequent runs.

In GitLab CI/CD, each job usually gets its own workspace and service containers, but that does not automatically isolate external systems such as shared databases, Kubernetes clusters, object storage, or remote test services. You must design data lifecycles per test, job, or pipeline, assign traceable resource names, and run safe cleanup even when tests fail.

## 1. Why Must Test Data Be Isolated?

A reliable test suite must satisfy these properties:

- **Independent**: results do not depend on other tests running before or after.
- **Reproducible**: the same commit and configuration produce the same required input state.
- **Parallel-safe**: two jobs do not overwrite each other's data or delete each other's resources.
- **Cleanable**: temporary data and resources are deleted upon completion or reclaimed on expiration.
- **Isolated from real data**: tests use synthetic data or sanitized copies, never operating on production.

For example, two pipelines share the `orders` table in a shared test database. Pipeline A creates an order and checks the total amount; pipeline B deletes all orders to prepare its test. If B runs while A is verifying, A can fail even though the code did not change. This failure is caused by shared state, not necessarily an application bug.

## 2. Choosing the Right Isolation Scope

Not every test requires a brand-new database or cluster. Choose the smallest scope that still guarantees independence:

| Scope | Isolation Method | Best For |
|---|---|---|
| Test case | Transaction rollback, dedicated fixtures, or data created/deleted inside the test. | Unit tests and synchronous integration tests running within one transaction. |
| Test worker | Dedicated schema, database, or namespace per worker. | Parallel tests running inside the same job. |
| Job | Dedicated service container or database per job. | Integration tests on GitLab CI with ephemeral PostgreSQL, Redis, or brokers. |
| Pipeline | Dedicated namespace, database, or resource prefix per pipeline. | Multiple jobs in the same pipeline sharing one ephemeral test environment. |
| Shared environment | Access locking, controlled data resets, and managed cleanup. | Systems that are hard or expensive to provision dynamically; requires concurrency limits. |

Each GitLab job usually gets isolated service containers when declaring `services`. However, if multiple jobs connect to the same external database, they still require separate schemas/databases or proper locking and reset mechanisms.

`resource_group` can serialize jobs sharing a single resource, but it does not create isolated data. It is a coordination mechanism when separate environments cannot be provisioned, not a substitute for isolation.

## 3. Using Synthetic and Reproducible Test Data

Tests should create data tailored to their verification goals rather than relying on pre-existing data in a shared system.

### Fixtures and Factories

A fixture is a pre-defined dataset; a factory generates data parameterized for each test. Design meaningful, minimal datasets with explicit relationships between records.

For example, an order test suite can create:

- A synthetic customer with a test-specific ID.
- Two products with fixed prices.
- One order in the `pending` state.
- Order line items with known quantities and unit prices.

The test verifies the total from these values rather than querying a "latest" order created by another test. This avoids dependencies on timing, run order, and leftover data.

### Deterministic and Idempotent Data

Data seeding scripts should be safe to re-run without creating unexpected duplicate records. You can use unique business keys or a dedicated namespace per run. If new records must be generated, record resource IDs for precise cleanup.

Avoid unseeded random data when test outcomes must be reproducible. If randomness is used to cover broad cases, log the seed so the exact data can be reproduced.

### Never Use Production Data Directly

Never connect a test pipeline to a production database to run migrations, seeds, or cleanup. When testing against realistic data is necessary, use an anonymized copy or synthetic data in a controlled environment. Strip personally identifiable information and secrets before bringing data into CI.

## 4. Creating Unique Namespaces per Pipeline or Job

Resource names should include identifiers specific enough to prevent collisions across concurrent pipelines. GitLab provides useful predefined variables:

| Variable | Meaning | Usage |
|---|---|---|
| `CI_PROJECT_ID` | Current project ID. | Distinguish resources across projects. |
| `CI_PIPELINE_ID` | Pipeline ID. | Create a namespace shared within a single pipeline. |
| `CI_JOB_ID` | Job ID. | Create an isolated schema or resource per job. |
| `CI_COMMIT_REF_SLUG` | Normalized ref name. | Add branch/tag context to resource names. |
| `CI_NODE_INDEX` | Job index in parallel configs. | Partition data across parallel nodes/jobs. |
| `CI_NODE_TOTAL` | Total nodes in parallel configs. | Know the size of the parallel test group. |

Example creating a dedicated PostgreSQL schema per job:

```yaml
integration_tests:
  stage: test
  image: registry.example.com/ci/java-postgres:21
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: test_only_password
    DB_HOST: db
    DB_PORT: "5432"
  script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/create-test-schema.sh "$TEST_SCHEMA"
    - ./gradlew integrationTest -Dtest.db.schema="$TEST_SCHEMA"
  after_script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/drop-test-schema.sh "$TEST_SCHEMA" || echo "Schema cleanup needs review"
```

This example assumes the CI image includes Java, the PostgreSQL client, and the `create-test-schema.sh`/`drop-test-schema.sh` scripts. The password here is strictly for an ephemeral job database and must not be reused in real environments. With the Kubernetes executor, the service host is typically `localhost` instead of the `db` alias; adjust according to your executor.

`CI_PROJECT_ID`, `CI_PIPELINE_ID`, and `CI_JOB_ID` create a job-specific namespace. The cleanup step recomputes the same name rather than relying on shell variables exported in `script`, because `after_script` executes in a separate shell context.

## 5. Partitioning Data During Parallel Test Execution

GitLab can spawn multiple instances from one job using `parallel` or `parallel:matrix`. Parallel jobs receive distinct `CI_NODE_INDEX` values and can use them to isolate data.

```yaml
parallel_integration_tests:
  stage: test
  image: registry.example.com/ci/java-postgres:21
  parallel: 4
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: test_only_password
  script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/create-test-schema.sh "$TEST_SCHEMA"
    - ./gradlew integrationTest -Dtest.db.schema="$TEST_SCHEMA" -Dtest.partition="$CI_NODE_INDEX"
  after_script:
    - TEST_SCHEMA="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}"
    - ./ci/drop-test-schema.sh "$TEST_SCHEMA" || echo "Schema cleanup needs review"
```

In this example, each parallel job gets its own schema keyed by `CI_JOB_ID`; `CI_NODE_INDEX` maps the test partition. This avoids collisions even if the project runs multiple parallel job groups in the same pipeline. Even if each job already has its own PostgreSQL service container, separate schemas remain useful when multiple test workers inside a single job access that database simultaneously.

Never let a cleanup job delete every schema prefixed with `ci_` in a shared database. Only drop the schema created specifically for that project/pipeline/job or worker.

## 6. Choosing Transaction Rollback vs. Separate Schemas

Transaction rollback cleans up data quickly when tests run on a single database connection and all changes occur within that transaction.

| Approach | Advantages | Limitations |
|---|---|---|
| Transaction rollback | Fast, no need to delete individual records; fits synchronous data-operation tests. | Does not cover side effects committed over separate connections, message queues, files, or external services. |
| Delete fixtures by ID | Explicit, able to clean up committed data. | Must track IDs and delete in dependency order; cleanup itself can fail. |
| Dedicated schema/database | Strong isolation between jobs/workers; easy to drop an entire data area. | Takes time to create, requires database admin privileges, and hits schema/database limits. |
| Dedicated per-job database service | Near-complete environment isolation; easy to discard after job ends. | Uses more resources and startup time; not applicable to all external services. |

Transaction rollback is insufficient if the application publishes messages, calls external APIs, writes to object storage, or commits via another connection. In those cases, isolate side effects by namespace and perform corresponding cleanup.

## 7. Cleaning Up Within the Same Job Using `after_script`

`after_script` runs after `script` and handles post-execution tasks such as collecting diagnostics, removing temporary data, or closing connections. GitLab runs `after_script` in a separate shell context; shell variables created with `export` in `script` do not persist automatically. However, the job workspace remains accessible, so files written during `script` can be read.

Example:

```yaml
integration_tests:
  stage: test
  script:
    - TEST_RUN_ID="${CI_PROJECT_ID}-${CI_PIPELINE_ID}-${CI_JOB_ID}"
    - printf '%s\n' "$TEST_RUN_ID" > .test-run-id
    - ./ci/create-test-data.sh "$TEST_RUN_ID"
    - ./ci/run-integration-tests.sh "$TEST_RUN_ID"
  after_script:
    - |
      if [ -f .test-run-id ]; then
        TEST_RUN_ID="$(cat .test-run-id)"
        ./ci/cleanup-test-data.sh "$TEST_RUN_ID" || echo "Cleanup failed for $TEST_RUN_ID"
      fi
```

`after_script` runs whether the job succeeds or fails, provided the Runner can still execute post-processing. It is not guaranteed to run if the runner/host dies abruptly or the job is terminated before reaching that step. Moreover, errors in `after_script` do not alter the exit status of `script`; thus it serves as best-effort cleanup rather than the sole safeguard for reclaiming external resources.

Do not depend on shell variables created in `script` when writing `after_script`. Recompute them from predefined variables, read workspace files, or use an explicit data-passing mechanism.

## 8. Dedicated Cleanup Job When Resources Span Multiple Jobs

If a pipeline creates a test environment shared across multiple jobs, extract cleanup into a job in a final stage. This job must be configured to run even when tests fail.

```yaml
stages:
  - prepare
  - test
  - cleanup

prepare_test_environment:
  stage: prepare
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/create-test-environment.sh "$RESOURCE_KEY"

integration_tests:
  stage: test
  needs:
    - job: prepare_test_environment
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/run-tests-against-environment.sh "$RESOURCE_KEY"

cleanup_test_environment:
  stage: cleanup
  when: always
  needs:
    - job: prepare_test_environment
      artifacts: false
    - job: integration_tests
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/destroy-test-environment.sh "$RESOURCE_KEY"
```

`RESOURCE_KEY` is derived from the project and pipeline so setup, test, and cleanup recompute the exact same value. `when: always` instructs the cleanup job to run even if upstream jobs fail; `needs` specifies which jobs cleanup must wait on. The destroy script should be idempotent: if the resource was never created or was already deleted, it still finishes in a controlled manner.

This example assumes the runner holds scoped credentials to create/destroy test environments and the project provides the corresponding scripts. If setup fails before creating the resource, cleanup can still run; the destroy command must handle missing resources gracefully. Verify pipeline behavior on job cancellation or runner disconnection, since an unstarted cleanup job cannot be guaranteed to run in every infrastructure failure mode.

When cleanup fails, let the cleanup job fail visibly and alert operators. Do not mask all errors with `|| true` in a standalone cleanup job, as that leaves orphaned resources behind while showing a green pipeline.

## 9. Cleaning Up Resources Outside the Database

Integration tests can create many types of temporary resources:

| Resource | Isolation Method | Cleanup Method |
|---|---|---|
| Redis keys | Prefix by project/pipeline/job. | Delete keys matching the created prefix; never run `FLUSHALL` on a shared instance. |
| Message queue/topic | Unique queue/topic name per test run. | Delete the namespaced queue/topic after tests finish. |
| Object storage | Dedicated bucket or prefix per pipeline. | Delete only objects/prefixes created by the pipeline; handle pagination for large object counts. |
| Kubernetes namespace | Dedicated namespace per project/pipeline or label. | Delete the specific namespace; wait for contained resources to terminate and verify result. |
| Cloud resources | Tags containing project, pipeline, job, and creation timestamp. | Delete by recorded ID/tag with scope and permission checks. |
| Temporary files | Dedicated directory inside workspace or volume. | Remove the dedicated directory after tests; job workspaces are reclaimed by the Runner per executor. |

For costly cloud or cluster resources, pair pipeline cleanup with a scheduled reaper (janitor) based on tags and TTL. This handles pipelines that are canceled or runners that vanish before cleanup executes. The janitor must scope deletions strictly by project/owner and delete only resources with clear ownership markers; never use fuzzy name matching or overly broad wildcards.

## 10. Making Cleanup Safe and Idempotent

A solid cleanup script can run multiple times safely and will never delete unrelated resources.

Core principles:

1. Attach owner labels/tags with project, pipeline, job, and test type.
2. Store resource IDs or recompute a unique resource key rather than searching and deleting by generic names.
3. Verify the resource belongs to the current project/pipeline before deleting.
4. Delete in reverse creation order when resources have dependencies.
5. Treat already-absent resources as a successfully cleaned state.
6. Set bounded timeouts and retries; avoid infinite hangs that stall pipelines.
7. Log deleted resource names/IDs and unrecoverable errors.
8. Never log secrets or personal data in cleanup logs.

Illustrative shell script:

```bash
#!/usr/bin/env bash
set -euo pipefail

resource_key="${1:?resource key is required}"

if ! [[ "$resource_key" =~ ^ci-[0-9]+-[0-9]+$ ]]; then
  echo "Refusing unexpected resource key: $resource_key" >&2
  exit 2
fi

if ./ci/resource-exists.sh "$resource_key"; then
  ./ci/destroy-resource.sh "$resource_key"
  echo "Removed test resource: $resource_key"
else
  echo "Test resource already absent: $resource_key"
fi
```

This is an illustrative example; `resource-exists.sh` and `destroy-resource.sh` must verify owner metadata on the target system, not just the name. The regex check is only an initial input guard, not a substitute for verifying resource ownership.

## 11. Managing Resources on Pipeline Cancellation or Timeout

No single cleanup hook is guaranteed to run under every failure mode. Runners can lose connectivity, nodes can terminate, or pipelines can be canceled before cleanup starts. Temporary resources therefore need out-of-band reclamation.

Combine these layers:

- `after_script` for quick cleanup within the same job.
- A cleanup job with `when: always` for resources spanning multiple jobs.
- TTL or a scheduled janitor to reclaim orphaned resources.
- Owner labels/tags to trace pipeline-created resources.
- Timeouts on both tests and cleanup so pipelines do not hold resources indefinitely.
- Alerts when cleanup jobs fail or resources outlive their expected lifetime.

TTL must align with the longest test duration and debugging needs. If TTL is too short, resources may be deleted while tests are still running; if too long, costs and stale clutter accumulate.

## 12. Avoiding Race Conditions and Accidental Data Deletion

Race conditions often arise when two jobs update or clean up a shared data region concurrently.

Dangerous example:

```bash
psql "$DATABASE_URL" -c "DELETE FROM orders;"
```

This command deletes every order in the database accessible by the credential. If the database is shared, it can destroy another job's data or non-test environments.

Instead, scope operations by run namespace/ID:

```bash
psql "$DATABASE_URL" -v run_id="$TEST_RUN_ID" \
  -c "DELETE FROM test_orders WHERE test_run_id = :'run_id';"
```

Adapt the example to match your schema and PostgreSQL client parameter binding syntax. For critical data, prefer prepared statements or application scripts with parameter binding over string concatenation in SQL.

If data cannot be partitioned, use `resource_group` to serialize jobs:

```yaml
shared_environment_tests:
  stage: test
  resource_group: shared-test-environment
  script:
    - ./ci/reset-shared-test-environment.sh
    - ./ci/run-integration-tests.sh
```

`resource_group` prevents jobs in the same resource group from running concurrently according to GitLab's processing policy. However, it does not stop external systems or another pipeline outside that resource group from modifying data. Shared environments still need access controls and controlled resets.

## 13. Saving Reports and Cleanup Traces

When tests fail, reports and logs help distinguish functional bugs from environment issues. Collect JUnit reports even when tests fail:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/run-integration-tests.sh
  artifacts:
    when: always
    reports:
      junit: "reports/junit/**/*.xml"
    paths:
      - reports/
    expire_in: 1 week
```

Store only reports and files needed for debugging. Do not upload database dumps containing sensitive data, `.env` files, access tokens, or private keys. Cleanup logs should record resource IDs, timestamps, and outcomes without printing credentials.

Caching is not a reliable mechanism for storing mandatory test state. Do not use cache to pass unique resource IDs between jobs; when passing runtime values, use dotenv report artifacts or recompute from predefined variables whenever possible.

## 14. Complete Pipeline Example: Provision, Test, and Clean Up Environment

The following example creates a per-pipeline test environment, runs integration tests, and tears down the environment even if tests fail:

```yaml
stages:
  - prepare
  - test
  - cleanup

prepare_test_environment:
  stage: prepare
  image: registry.example.com/ci/test-env-cli:stable
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/create-test-environment.sh "$RESOURCE_KEY"

integration_tests:
  stage: test
  image: registry.example.com/ci/test-runner:stable
  needs:
    - job: prepare_test_environment
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/load-fixtures.sh "$RESOURCE_KEY"
    - ./ci/run-integration-tests.sh "$RESOURCE_KEY"
  artifacts:
    when: always
    reports:
      junit: "reports/junit/**/*.xml"
    paths:
      - reports/
    expire_in: 1 week

cleanup_test_environment:
  stage: cleanup
  image: registry.example.com/ci/test-env-cli:stable
  when: always
  needs:
    - job: prepare_test_environment
      artifacts: false
    - job: integration_tests
      artifacts: false
  script:
    - RESOURCE_KEY="ci-${CI_PROJECT_ID}-${CI_PIPELINE_ID}"
    - ./ci/destroy-test-environment.sh "$RESOURCE_KEY"
```

This example assumes the CLI images and scripts are already built, the runner has scoped permissions to provision/destroy test resources, and scripts attach owner metadata via `RESOURCE_KEY`. The cleanup job must handle cases where the environment was never created or was already reclaimed. If the environment is provisioned in the cloud, credentials should only be authorized for tagged test resources.

Execution flow:

1. `prepare_test_environment` creates an environment keyed uniquely to the project and pipeline.
2. `integration_tests` waits for the prepare job, loads dedicated fixtures, and runs tests against that environment.
3. GitLab saves JUnit reports and report files even if tests fail, provided files were generated.
4. `cleanup_test_environment` waits for both jobs and uses `when: always` to attempt reclaiming the environment.
5. A scheduled janitor handles orphaned resources if the pipeline is canceled or a runner fails before cleanup.

If multiple test jobs must run in parallel within the same environment, assign distinct namespaces per job/worker or design conflict-free fixtures. Never let parallel jobs delete or reset the entire shared environment simultaneously.

## 15. Checklist Before Enabling Integration Tests on CI

- Input data is synthetic or safely sanitized.
- Each test/job/pipeline has an appropriate namespace or resource key.
- Fixtures are reproducible and seeding is idempotent.
- Parallel tests do not share records or schemas they might overwrite.
- Transaction rollback is used only when it covers all test side effects.
- Cleanup runs after both passing and failing tests.
- Cleanup scripts are idempotent, bounded by timeouts, and verify resource ownership.
- Cleanup jobs use `when: always` if resources persist across multiple jobs.
- A janitor/TTL exists for canceled pipelines or disconnected runners.
- No wildcards or global delete commands run against shared databases or clusters.
- Test reports are preserved without containing secrets or sensitive data.
- Logs/alerts trigger when cleanup fails or resources exceed their lifetime.

## 16. Key Takeaways

Isolate data per test, worker, job, or pipeline so runs never depend on each other's state. Use synthetic fixtures, unique identifier keys, and idempotent seeding; choose transaction rollback when all changes live inside a single transaction, or separate schemas/namespaces when external side effects occur. `after_script` suits best-effort cleanup within a job, while a cleanup job with `when: always` handles resources spanning multiple jobs. Because runners or pipelines can fail before cleanup executes, attach owner metadata and rely on TTL/janitors to reclaim orphaned resources. Cleanup must target only the current run's resources, remain safe to repeat, and never delete production data or another job's data.
