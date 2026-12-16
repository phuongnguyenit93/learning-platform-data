# Containers and Ephemeral Environments Per Run

A test suite may depend on the application, databases, message queues, authentication services, and numerous environment settings. If these components are manually installed on a shared machine, results can easily be affected by software versions, leftover data, or changes made by another team. Rebuilding an environment after a run can also be time-consuming.

**Containers and ephemeral environments** help create a testing context that can be spun up, used, and torn down aligned with the lifecycle of a test run or pull request. A container packages a process along with its required dependencies; an ephemeral environment combines multiple containers, configurations, networking, and data to form a complete system for a test batch. Each run can receive its own namespace so parallel runs rarely collide and execution conditions remain reproducible.

## 1. Distinguishing Images, Containers, and Ephemeral Environments

These three concepts are related but not synonymous:

- **Container image:** an immutable package from a usage perspective, containing the filesystem, libraries, runtime, and default configuration to launch a process. An image is built once and can be used across many runs.
- **Container:** a running instance of an image, with its own process, networking, temporary writable filesystem, and resource limits. A container can be stopped or deleted without altering the underlying image.
- **Ephemeral test environment:** a coordinated collection of resources—such as application containers, databases, caches, message brokers, configuration, seed data, and internal networking. The environment is created for a specific purpose or run and then reclaimed.

For example, the `orders-api` image can be launched as a container for run `ci-8421`. That same run also has PostgreSQL and Redis containers, all connected to a private network. Together, this collection forms the run's test environment. Another run with a different namespace will have its own containers, volumes, and data.

| Component | Question to Answer |
|---|---|
| Image | Which software is running, with what version and dependencies? |
| Container | Which process is running from that image, with what configuration and limits? |
| Ephemeral environment | Which services, networks, data, and configurations together create the test conditions? |
| Test run | Which test suite ran in that environment, against which build, and what results did it produce? |

Containers help package and isolate processes, but a single container by itself is not a complete environment. If tests require databases, dependent services, and data, those must be declared and managed within the same lifecycle.

## 2. Why Provision Environments Per Run?

Ephemeral environments solve common problems encountered when multiple developers or CI jobs share a single system:

- **Reducing machine differences:** images fix runtimes and dependencies, preventing situations where one machine has different libraries or versions from another.
- **Data isolation:** each run uses its own database, schema, volume, or namespace; data from one run does not alter another run's results.
- **Parallel execution:** multiple pull requests or workers can spin up their own environments without competing for the same containers and service ports.
- **Defect reproduction:** the team can spin up the exact same image, configuration, and fixture version to investigate a discovered bug.
- **Resource reclamation:** after collecting logs and results, the system can destroy containers, networks, volumes, and namespaces to prevent accumulation of stale resources.
- **More realistic integration testing:** tests can use real databases, caches, brokers, or simulators within a controlled scope instead of relying on a shared system.

Ephemeral environments are especially useful for integration tests, contract tests, end-to-end tests, migration testing, and stateful tests. For pure unit tests, launching an entire stack is usually unnecessary; only use containers for dependencies that the unit tests genuinely require.

## 3. Choosing the Appropriate Isolation Level

You do not always need to spin up a complete replica of the system. Choose the smallest level that still reproduces the risk under verification.

| Environment Level | How It Is Organized | When Appropriate |
|---|---|---|
| Single container | One container for a database, broker, or mock service. | Tests need one specific dependency; the rest runs inside the test process. |
| Compose stack | Multiple containers and networks declared in a Compose file. | Integration or end-to-end tests require a group of cooperating services. |
| Testcontainers | Test code creates and destroys dependency containers within framework fixtures or lifecycle hooks. | Tests need dynamic dependencies, random ports, and lifecycles tied directly to the test suite. |
| Kubernetes namespace | Dedicated namespace with deployments, services, configs, and data for a run or pull request. | System deploys on Kubernetes and needs testing close to cluster configuration. |
| Preview environment | Each pull request gets its own URL and deployment, often combining namespaces or temporary infrastructure. | UI testing, integration flows, or allowing reviewers to verify changes. |

Broader isolation increases startup overhead, resource consumption, and cleanup time. A Compose stack for integration testing is usually faster and simpler than provisioning a full cluster. Conversely, if a bug depends on Kubernetes ingress, service mesh, policies, or controllers, running everything inside a single container may fail to reproduce the issue.

## 4. Designing Reproducible Images

Environment quality starts with the image. If an image changes uncontrollably, the same test run can yield different results even when test code is unchanged.

When building images for testing, you should:

1. **Choose explicitly versioned base images:** avoid floating tags like `latest` in pipelines requiring reproducibility.
2. **Lock dependencies:** use lockfiles or pinned dependency versions; install strictly from the lockfile during build.
3. **Build from identified source:** attach the commit SHA, build ID, or version to image metadata.
4. **Prefer immutable images:** in release or strictly traceable test pipelines, record the exact image digest used, not just the tag name.
5. **Minimize unnecessary content:** install only the runtime and tools needed by the application or test runner to reduce size and attack surface.
6. **Run as a low-privilege user:** avoid running the application and test runner as root unless technically required.
7. **Do not bake secrets into images:** inject credentials at runtime from a secret store; never put them in Dockerfiles, build arguments, layers, image history, or artifacts.
8. **Inspect images before use:** scan for vulnerabilities and update base images according to team policy.

Minimal Dockerfile example for a Python application:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=10001:10001 . ./
USER 10001:10001

EXPOSE 8080
CMD ["python", "-m", "orders_api"]
```

This is an illustrative example. In real pipelines, pin the base image by digest, use appropriate lockfiles, and build within a minimal context. Never pass passwords or tokens via `ARG` or bake them into layers. If certificates or secrets are needed at runtime, mount them from a secret store with read-only minimal permissions and short lifespans.

## 5. Spinning Up an Ephemeral Stack with Docker Compose

Docker Compose works well when tests require multiple cooperating services. The Compose file describes services, networks, volumes, health checks, and dependencies; the runner provides a separate namespace per run.

The following example brings up an API and PostgreSQL:

```yaml
services:
  db:
    image: postgres:16.4
    environment:
      POSTGRES_DB: orders_test
      POSTGRES_USER: orders_test
      POSTGRES_PASSWORD: local-only-test-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_test -d orders_test"]
      interval: 3s
      timeout: 2s
      retries: 20
    volumes:
      - db_data:/var/lib/postgresql/data

  api:
    image: ${ORDERS_API_IMAGE:?ORDERS_API_IMAGE must be set}
    environment:
      DATABASE_URL: postgresql://orders_test:local-only-test-password@db:5432/orders_test
      APP_ENV: test
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"]
      interval: 5s
      timeout: 3s
      retries: 20
    ports:
      - "127.0.0.1::8080"

volumes:
  db_data:
```

The password in this example is a placeholder value for a local database inside an ephemeral environment. For CI or shared environments, use appropriate secret injection and never use credentials with access to real systems. In systems requiring strict reproducibility, pin the PostgreSQL image by digest rather than version tag alone.

To run an isolated stack, construct a project name from a sanitized run ID:

```bash
export RUN_NAMESPACE="test-${CI_PIPELINE_ID}-${CI_JOB_ID}"
export ORDERS_API_IMAGE="registry.example.test/orders-api@sha256:replace-with-approved-digest"

docker compose -p "$RUN_NAMESPACE" up -d --wait
pytest tests/integration
docker compose -p "$RUN_NAMESPACE" logs --no-color > "${RUN_NAMESPACE}-logs.txt"
docker compose -p "$RUN_NAMESPACE" down --volumes --remove-orphans
```

This is an illustrative sequence for a POSIX-style shell; replace pipeline variables and image digests with real CI values. `-p` creates a project namespace so container, network, and volume names are isolated per run. The `down --volumes` command deletes data for that project, so only use it when the project name is uniquely generated and verified. In a real pipeline, place cleanup inside a `finally`/`always` mechanism so it still executes if tests fail or are cancelled.

Never use a fixed project name across parallel runs. If two jobs call `up` or `down` on the same project, they may share a database or one job may delete the other job's containers.

## 6. Service Readiness and Initialization Order

A container in the `running` state does not guarantee the application is ready to accept requests. The process may still be running migrations, loading data, waiting on the database, or warming caches. If tests begin too early, results will flake and are often mistaken for product bugs.

Design readiness around verifiable signals:

- **Dependency health checks:** database accepts connections, broker is ready for clients, cache responds to ping.
- **Application readiness:** health endpoint returns ready status after required dependencies and migrations complete.
- **Initialization complete:** schema is migrated, fixtures are seeded, test accounts are created, and required states are confirmed.
- **Bounded timeout:** wait within an explicit limit; upon timeout, report which service failed to become ready along with relevant logs.

Avoid using `sleep 30` as the sole waiting mechanism. A fixed wait can be unnecessarily long on fast machines and still too short when CI is busy. Poll the health endpoint or readiness state with increasing backoff intervals and a maximum timeout. If a service fails its health check, collect logs before teardown to diagnose the cause.

A typical sequence is: create network and dependencies → wait for dependencies to become healthy → run migrations → seed data → start or confirm application readiness → run tests. You can start the app and database concurrently if orchestration supports readiness dependencies; what matters is that tests start only once all prerequisites pass.

## 7. Creating Isolated Environments Per Run and Worker

Each run requires a unique identifier. You can construct namespaces from pipeline ID, job ID, pull request number, or a run UUID. Names should be short, platform-valid, and free of sensitive data.

Examples:

```text
test-pr-481-job-2
test-pipeline-8421-shard-0
test-run-7f3a91
```

Namespaces should be applied consistently to:

- Compose project names or Kubernetes namespaces.
- Containers, networks, volumes, databases/schemas, and queues/topics.
- Tenants, buckets, or data directories created by tests.
- Artifact, log, and report names tied to the run.
- Resource management locks or leases, if any.

When a run splits into multiple shards, decide which resources are shared and which are per-shard. For instance, an application image can be shared because it is immutable; databases and business data should be separated per shard if tests perform writes. If a shared database is necessary, partition schemas or data namespaces so tests do not update the same records.

Do not merely give containers distinct names while sharing a mutable database or account. Isolation must cover all resources that can influence results, not just the application process.

## 8. Using Testcontainers to Manage Dependencies from Test Code

Testcontainers lets tests launch dependencies in containers and manage their lifecycle directly. This is useful when each test suite requires a specific database or service version and you want to avoid manual developer setup.

Example using Java, JUnit, and PostgreSQL:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class OrderRepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16.4")
            .withDatabaseName("orders_test")
            .withUsername("orders_test")
            .withPassword("local-only-test-password");

    @Test
    void databaseStartsAndAcceptsConnections() {
        assertTrue(database.isRunning());
        // Initialize datasource from database.getJdbcUrl(),
        // database.getUsername(), and database.getPassword().
    }
}
```

This example focuses on illustrating container lifecycle. Projects must add Testcontainers dependencies matching their JUnit version and PostgreSQL driver, and use organization-approved image versions. A static `@Container` typically shares the container across the class scope; if tests need clean state per method, reset the schema/data or choose an appropriate container lifecycle.

Testcontainers automatically picks an available host port and provides the mapped JDBC URL. Retrieve the URL from the running container rather than hardcoding ports. This avoids conflicts when multiple suites run in parallel on the same machine.

## 9. Managing Data and State in Ephemeral Environments

A fresh container does not automatically guarantee fresh data. If long-lived named volumes are used, databases can retain data from prior runs. If tests call external services or shared databases, state may persist even after containers are removed.

To ensure independence:

1. Use dedicated volumes per project or run; only reuse volumes intentionally with a reset mechanism.
2. Run migrations from the exact application or schema version under test.
3. Seed minimal, identifiable, reproducible data.
4. Create test accounts and tenants per run or worker if tests mutate state.
5. Clean up data scoped to the run's namespace; never delete data outside ownership boundaries.
6. Verify cleanup even when tests fail, time out, or runners are cancelled.

For migration tests, prepare data representing pre-migration state, then verify data and schema after upgrading. Always creating a blank database can miss bugs that only surface when upgrading existing data.

Never place production data or copies containing unmasked personal information into shared images or volumes. Prefer synthetic data. When anonymized data is needed, follow organizational data governance and access control procedures.

## 10. Collecting Evidence Before Destroying the Environment

Ephemeral environments are built to be destroyed, yet test evidence must be retained per policy. If teardown runs before collecting logs, traces, or reports, the team can lose critical investigation data.

Before deleting resources, collect essential artifacts:

- Test reports, per-case statuses, and run ID.
- Application and dependency stdout/stderr logs.
- Build ID, commit SHA, image tag, and image digest.
- Configuration, schema/migration, and seed data versions.
- Health check details, readiness timestamps, and startup errors.
- Screenshots, traces, or secret-scrubbed requests/responses as needed.
- Inventory of created resources and cleanup status.

Never store passwords, tokens, cookies, private keys, or auth headers in artifacts. Before uploading, sanitize logs and verify reports mask sensitive values. Retain evidence according to project retention policies; do not retain entire filesystems or environment volumes without a clear need.

## 11. Automated Cleanup and Handling Abandoned Environments

Teardown should be a mandatory part of the workflow, independent of whether tests pass. A run can be cancelled due to timeouts, lost runners, or pipeline errors; therefore, both proactive cleanup and fallback reclamation mechanisms are needed.

A typical lifecycle workflow includes:

1. **Allocate:** create namespace and attach owner, run ID, creation timestamp, and TTL.
2. **Provision:** launch images, networks, volumes, dependencies, and configuration.
3. **Ready:** verify health, migrations, seeds, and accounts.
4. **Execute:** run tests, record results, and capture evidence.
5. **Collect:** upload sanitized reports and logs before destroying resources.
6. **Destroy:** delete containers, networks, volumes, namespaces, and temporary resources owned by the run.
7. **Verify cleanup:** confirm no unexpected resources remain; log cleanup errors if any.

Attach labels or annotations to temporary resources such as `owner=ci`, `run_id=...`, `created_at=...`, and `expires_at=...`. A janitor job can discover resources past their TTL and reclaim them per policy. The janitor must verify owner, status, and scope before deleting; never use broad name-matching rules that might hit shared environments.

If cleanup fails, log the remaining resources, reason, and follow-up action. Do not mark a run as cleaned merely because the teardown command was invoked without verifying the outcome.

## 12. Integrating Ephemeral Environments into CI/CD

In a pipeline, the environment should be created after identifying the target build and configuration, then bound to the run ID. A conceptual flow:

```mermaid
flowchart TD
    A[Pull request or pipeline starts] --> B[Identify commit and image digest]
    B --> C[Create unique run ID and namespace]
    C --> D[Launch containers and dependencies]
    D --> E{Health and readiness met?}
    E -->|No| F[Collect startup logs and mark environment error]
    E -->|Yes| G[Migrations and data seeding]
    G --> H[Run test suite]
    H --> I[Collect sanitized reports, logs, and traces]
    F --> I
    I --> J[Teardown and verify cleanup]
    J --> K[Publish results with run metadata]
```

Pipelines must distinguish environment errors from product defects. If the database fails to become ready, tests were never executed; results should indicate blocked or environment setup failure per convention, rather than spawning false product defects from tests that could not start.

For pull request preview environments, you should:

- Create deployments from the pull request commit and link them to the PR.
- Use dedicated namespaces, hostnames, and data for the PR.
- Provide required secrets only to trusted jobs; untrusted pull requests must not freely read privileged secrets.
- Set a TTL on preview environments and destroy them when the PR closes or expires.
- Record the image digest and config revision so the tested build can be recreated.
- Protect preview endpoints with appropriate authentication to avoid exposing test data or internal services publicly.

## 13. Example Run Lifecycle

Suppose the pipeline needs to verify changes to an order service. Tests require the API, PostgreSQL, and Redis. Each pipeline job creates its own ephemeral environment.

1. The pipeline receives commit `a13b7c2`, builds the API image, and records its digest in metadata.
2. The runner creates namespace `test-pipeline-8421-job-2` and uses Compose to launch PostgreSQL, Redis, and the API.
3. Health checks confirm the database and Redis are ready; the API reports readiness after migrations complete.
4. Fixtures create a tenant, an operator account, and several products with run-scoped identifiers.
5. The test suite exercises order creation, status updates, and out-of-stock error handling flows.
6. The runner collects test reports, service logs, and commit/image/config metadata; logs are scrubbed of secrets.
7. Teardown deletes containers, networks, and volumes for the namespace. The runner verifies resources were reclaimed.
8. The pipeline stores reports alongside the run ID so reviewers can trace results back to the exact commit.

If two pull requests execute concurrently, each has its own namespace, volumes, and data. One failing run does not alter the other run's database. If a failure only occurs in CI, the team can recreate the corresponding image and configuration to investigate without depending on leftover state on an old runner machine.

## 14. Understanding Limitations and Risks

Containers help standardize environments but do not resolve every difference between local and production:

- **Kernel and platform differences:** containers share the host kernel; behavior can differ across Linux, Windows, CPU architectures, or container runtimes.
- **Infrastructure differences:** DNS, load balancers, ingress, TLS termination, service meshes, IAM, and network policies may not be replicated in Compose.
- **External dependencies:** sandboxes or mocks do not necessarily match real providers' behavior, limits, or latency.
- **Resources:** CPU, RAM, disk, and container limits can cause tests to time out or hit OOM if improperly configured.
- **Startup time:** image pulls, builds, migrations, and seeding can slow pipelines; caching images and dependencies helps speed things up while preserving integrity.
- **Security:** containers share the host kernel, so standard containers should not be treated as a strong security boundary for untrusted code. Restrict permissions, capabilities, mounts, and networking, and use appropriate sandboxes/VMs when stronger isolation is needed.
- **Data persisting outside containers:** shared databases, object storage, or SaaS services may retain data after teardown; dedicated namespaces and cleanup are required.

If the objective is verifying production compatibility, identify what must be simulated accurately and what can be mocked. For infrastructure-related risks, test in an environment close to real deployment architecture rather than extrapolating from a simple container stack.

## 15. Tracking Environment Cost and Effectiveness

Ephemeral environments consume CPU, RAM, disk, image storage, and pipeline time. Tracking key metrics helps choose the right isolation level:

| Metric | Operational Meaning |
|---|---|
| Provisioning time | Time from requesting the environment until readiness is achieved. |
| Test execution time | Time to run tests after the environment is ready. |
| Cleanup time | Time to reclaim resources after collecting evidence. |
| Environment failure rate | Percentage of runs unable to start tests due to provisioning or readiness errors. |
| Leaked resource count | Number of containers, volumes, namespaces, or resources still existing past TTL. |
| Resource utilization | CPU, RAM, disk, and network consumed per run or worker. |
| Reproducibility rate | Percentage of runs reproducible from saved image/config/data revisions. |

If provisioning takes up most of the pipeline duration, consider image caching, registries close to runners, parallel dependency startup, or switching to Testcontainers for tests needing only a couple of services. If resources leak, fix teardown and janitor jobs before scaling up parallel workers.

## 16. Common Pitfalls

- **Using floating image tags:** the same tag can point to different contents over time; pin versions and record digests when traceability is needed.
- **Sharing a namespace across runs:** containers or volumes from different jobs may be shared or accidentally deleted.
- **Checking only that containers are running:** the process may not be ready; use health checks and readiness checks with timeouts.
- **Using fixed `sleep` instead of readiness:** produces unreliable waits and masks unready dependencies.
- **Sharing mutable databases or accounts:** parallel tests can overwrite data and cause flaky tests.
- **Destroying environments before collecting evidence:** logs and traces needed for investigation can be lost.
- **Skipping cleanup on pipeline failure:** leftover resources increase cost and cause conflicts in subsequent runs.
- **Deleting volumes or namespaces without verifying ownership:** can destroy shared environments or data outside the run's scope.
- **Baking secrets into images:** credentials can persist in layers, history, or registries long after tests finish.
- **Treating containers as full production replicas:** network, IAM, kernel, and infrastructure differences can still alter results.
- **Increasing concurrency without checking quotas:** runners can run out of RAM, disk, or ports, triggering widespread environment failures.

## 17. Ephemeral Environment Checklist

**Before running**

- [ ] Identify unique run ID, owner, and namespace.
- [ ] Select explicitly versioned images; record digests when reproducibility is needed.
- [ ] Declare all services, networks, volumes, dependencies, and configurations.
- [ ] Verify secrets are injected at runtime, not stored in images or repositories.
- [ ] Define CPU, RAM, disk quotas, and concurrency limits.
- [ ] Identify seed data, accounts, and namespaces requiring isolation.
- [ ] Configure health checks, readiness checks, and bounded timeouts.

**During execution**

- [ ] Start tests only after dependencies and the application are ready.
- [ ] Monitor container status, resource utilization, and startup errors.
- [ ] Keep images, configs, and namespaces immutable within the same run.
- [ ] Tag results and logs with the exact run ID, build, and worker.
- [ ] Mask secrets and sensitive data in logs, reports, and artifacts.

**After execution**

- [ ] Collect reports, logs, traces, and metadata before teardown.
- [ ] Run cleanup even when tests fail or are cancelled.
- [ ] Delete only containers, networks, volumes, and namespaces owned by the run.
- [ ] Verify cleanup and record any remaining resources.
- [ ] Enforce TTL and janitor jobs for abandoned resources.
- [ ] Store image digests, config revisions, seed versions, and run IDs for reproducibility.

When containers and ephemeral environments are managed per-run across their full lifecycle, teams can rebuild dependencies, isolate data, run tests in parallel, and reclaim resources reliably. The essential conditions are clearly identified images and configs, confirmed readiness before tests start, evidence collected before teardown, and every resource tied to a specific owner and namespace. This makes test results reproducible and traceable throughout the CI/CD workflow.
