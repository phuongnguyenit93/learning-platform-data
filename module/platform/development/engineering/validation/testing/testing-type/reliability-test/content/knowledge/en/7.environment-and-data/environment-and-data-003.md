# Provisioning Dependencies with Containers or Ephemeral Infrastructure

Reliability testing requires dependencies whose behavior is close enough to real systems to inject faults and observe meaningful reactions. A test may require a database, cache, message broker, external HTTP service, object storage, or a multi-node cluster. If each run uses a different configuration, shares data with another test, or relies on live external services, results will be hard to reproduce and root causes hard to pinpoint.

Containers and ephemeral infrastructure help create on-demand test environments with declarative configuration and clear lifecycles. Teams can start the needed dependencies, wait until ready, load test data, run scenarios, collect evidence, and then tear down the environment. For some tests, an ephemeral environment may be a group of cloud resources or a dedicated cluster provisioned via Infrastructure as Code (IaC).

Provisioning dependencies with containers does not automatically make an environment production-like. Containers generally suit testing protocols, application behavior, timeouts, retries, queues, caches, and many single-fault scenarios. Tests requiring verification of real storage durability, multi-region failover, quorum, cloud service limits, or managed-service behavior may require infrastructure closer to production. Environments must be chosen according to the hypothesis, with conclusions bounded by what the environment genuinely simulates.

## 1. Why Are Ephemeral Dependencies Needed?

An ephemeral dependency is a service or resource created for a single run, a test suite, or a bounded period. Once complete, test resources and data are reclaimed per procedure.

Key benefits:

- **Reproducible:** image versions, configs, ports, environment variables, and initial data are declared.
- **Isolated:** the test gets its own database, queues, and cache, limiting cross-interference.
- **Lifecycle-controlled:** can be created, awaited for readiness, tested, have logs collected, and destroyed in one workflow.
- **Intentional fault injection:** a container can be stopped, resources constrained, or network paths altered within a controlled scope.
- **Reduced reliance on shared environments:** no waiting on a fixed test service or sharing data with other teams.
- **Clean teardown:** test data and resources can be deleted after necessary evidence is saved.

For example, a checkout test can start an order database, Redis for caching, a broker, and an HTTP stub representing a payment gateway. The test creates orders, slows down the payment gateway, observes timeouts and retries, and inspects order state alongside queue events. Each run starts with deterministic data so results can be compared.

## 2. Selecting Environment Type by Test Objective

Not all dependencies need to be provisioned the same way. Choose the simulation level based on what must be proved.

| Environment Type | Usage | Suitable For | Limitations to Understand |
|---|---|---|---|
| Single container | Run one dependency such as a database or cache | Testing connectivity, schemas, timeouts, and basic behavior | Does not simulate multi-node topology or full cloud services |
| Multi-container via Compose | Create a group of services sharing a network and config | Testing multi-dependency flows and integration | Resources and network remain on the same machine or host environment |
| Test-framework-managed containers | Provision dependencies tied to test suite lifecycle | Giving each suite an isolated environment, parallel runs | Depends on framework, images, and cleanup handling |
| Ephemeral infrastructure via IaC | Provision networks, databases, queues, clusters, or cloud services in a test account | Integration testing with managed services, access permissions, and production-like topology | Time-consuming, costly, and requires resource and permission controls |
| Production-like dedicated environment | Use clusters or regions reserved for reliability testing | Failover, quorum, replication, recovery, and platform limits | Requires operational schedules, monitoring, and separate reclamation plans |

### 2.1. Single Container

A single container suits goals involving only one dependency. For example, checking that the application handles Redis refusing connections or PostgreSQL returning query errors. A simple environment reduces variables and eases root-cause isolation.

### 2.2. Multi-Container

Compose or an equivalent tool lets you declare multiple services on the same network. The application can call the database by service name rather than relying on changing IP addresses. This fits testing paths traversing multiple dependencies and asynchronous events.

### 2.3. Ephemeral Infrastructure

Some properties cannot be fully simulated with local containers, such as managed databases, IAM, private DNS, network load balancers, availability zones, cloud snapshots, or provider failover mechanisms. When verifying those properties, provision an isolated cloud environment with IaC, tag resources with the test identifier, and apply budgets and auto-reclamation schedules.

Do not spin up ephemeral infrastructure merely because tools allow it. First define the hypothesis, the required evidence, and why simpler environments cannot prove it.

## 3. Designing Dependency Topology for a Test

Topology is how components connect and depend on one another. Start from the business flow and include only the dependencies needed to test the hypothesis.

Example topology for an order placement flow:

~~~mermaid
flowchart LR
    T[Test runner] --> A[Checkout application]
    A --> DB[(Database)]
    A --> R[(Redis cache)]
    A --> Q[Message broker]
    A --> P[Payment stub]
    Q --> W[Worker]
    W --> N[Notification stub]
    W --> DB
~~~

For each node, specify:

- Role and behavior to be tested.
- Software or image version.
- Critical configuration: timeouts, retries, persistence, replication, or authentication.
- Ports and network aliases used by the application.
- Initial data and reset method.
- Health checks or readiness checks.
- Logs, metrics, and traces to collect.
- Stop conditions and how resources are reclaimed.

Keep the topology as small as possible while still exercising the needed behavior. A cache invalidation test does not need to stand up the entire payment system. An outbox test needs a database and broker, but can use a lightweight worker instead of the full notification service.

## 4. Declaring Dependencies with Containers

Compose lets you describe multiple services in a file stored alongside source code. The following example illustrates a database, cache, and HTTP stub; image tags are illustrative only, and real projects should pin verified versions and consider pinning digests for stronger reproducibility.

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: reliability_test
      POSTGRES_USER: test_user
      POSTGRES_PASSWORD: test_only_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test_user -d reliability_test"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks:
      - test_net

  cache:
    image: redis:7
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks:
      - test_net

  payment_stub:
    image: wiremock/wiremock:3
    networks:
      - test_net

networks:
  test_net:
    driver: bridge
~~~

This is an illustrative configuration for a local test environment. Passwords are for test data only; do not use production credentials. In real pipelines, pin versions or digests, store secrets using CI mechanisms, restrict permissions, and review image configurations before use.

### 4.1. Networking and Service Names

Containers on the same network can call each other using service names and internal ports. For example, the application can use hostname **db** and the database port within the network. Do not configure the application to call fixed container IP addresses since addresses may change upon recreation.

When the test runner runs outside the container network, connectivity may differ. Ports can be published to the host using dynamic port allocation to avoid conflicts between parallel runs. If the test runner also runs inside a container, prefer the internal network and expose only necessary ports.

### 4.2. Readiness and Health Checks

A running container does not guarantee the dependency is ready. The database may still be initializing schemas, the broker recovering logs, or the stub not yet loading mappings. Wait for health checks or execute application-level readiness checks.

Do not merely check that the process is alive. Readiness should confirm that operations required by the test actually work—for instance, connecting to the database and running a simple query, publishing/consuming a test message, or calling a stub endpoint.

### 4.3. Startup Order

Startup order does not replace readiness. One service may be created before another yet still not be ready for traffic. The application should have bounded startup retries, or the test harness should wait until dependencies are ready before executing scenarios.

Avoid using fixed long sleeps as the sole wait mechanism. Startup duration varies with machine speed, load, and image caching. Polling a readiness condition with a clear overall timeout is more reliable.

## 5. Managing Versions, Configs, and Reproducibility

An environment is reproducible only when critical inputs are controlled:

- Dependency images and versions.
- Application version and schema migrations.
- Timeout, retry, pool, TTL, and persistence configurations.
- Non-sensitive environment variables and how test secrets are provided.
- Seed data, reference data, and initialization order.
- Locale, timezone, encoding, and clock assumptions.
- Network, ports, DNS aliases, and resource limits.
- Test harness version and fault injection scripts.

Do not use floating image tags like **latest** for tests requiring long-term reproducibility. When an image changes without code changes, dependency behavior can also change. Pin versions or digests, and record actual applied configurations in the report.

Migrations must run before the test generates traffic. If the test suite uses a different schema from the running application version, errors can be misattributed as reliability bugs. Verify migration success, schema version, and seed data before baseline measurements begin.

## 6. Readiness, Liveness, and Usability Checks

These three check types answer different questions:

| Check | Question | Example |
|---|---|---|
| Liveness | Is the process alive and able to continue running? | Endpoint or internal probe confirming the process is not hung |
| Readiness | Is the component ready to receive work? | Database accepts queries, broker is ready |
| Functional smoke check | Does critical behavior work properly? | Write then read a test record, publish then consume a message |

Do not include all dependencies in the application's liveness check if a transient failure in one dependency would cause the orchestrator to continuously restart the whole application. Distinguish process health from the ability to serve a specific function. Readiness can indicate the application should stop receiving new traffic while liveness remains healthy.

For a business flow, smoke checks should verify minimal end-to-end outcomes. A database responding to **SELECT 1** does not prove migrations ran, write permissions are correct, or business transactions can commit.

## 7. Test Data and Clean State

Ephemeral dependencies need identifiable and recreatable test data. Random data without seeds or correlation IDs makes reconciliation difficult.

Data design principles:

- Use unique IDs per experiment and per entity.
- Record seed, version, and data creation timestamp.
- Separate data across suites or workers when running in parallel.
- Generate enough data to test load without exceeding environment resource limits.
- Enable recreation from scratch using versioned migrations and seed scripts.
- Do not copy personal data or production secrets into test environments.
- Define data deletion rules after required evidence has been saved.

One organizational approach is prefixing order IDs, event IDs, or test tenants with the experiment ID. When the test ends, records generated during that run can be precisely queried and reconciled.

### 7.1. Resetting Between Runs

Data reset can be performed by destroying containers and volumes, creating a fresh database, dropping test schemas, or using transaction rollbacks depending on the test type. Choose a method that does not lose evidence before collection.

For recovery testing, do not reset immediately after the test passes. First export logs, metrics, traces, snapshots, event lists, and reconciliation results. Only then tear down the environment.

### 7.2. Isolation in Parallel Runs

Two suites sharing a database or queue can corrupt each other's results. For example, one suite clears a queue while another measures backlog. To isolate:

- Create separate networks and resources per suite or experiment.
- Use distinct database/schema/queue names.
- Use dynamic ports if publishing to the host.
- Set concurrency limits so total load does not exceed machine capacity.
- Do not share stateful volumes across independent tests.

## 8. Managing Persistence and Container Lifecycle

Containers can be deleted and recreated; data in the writable layer should not be treated as durable storage. Clearly identify which dependencies use ephemeral data and which need persistence to test backups, restarts, or recovery.

| Storage Option | Characteristics | When to Use |
|---|---|---|
| Container writable layer | Tied to container lifecycle and lost when container is deleted | Temporary data not needed after the run |
| Anonymous volume | Creates dedicated storage; requires understanding tool deletion behavior | Dependency data that must survive container restarts |
| Named volume | Named with lifecycle independent of container | Testing restarts, snapshots, or local persistence |
| Bind mount | Mounts host directory into container | Loading fixtures or extracting artifacts/logs |
| Ephemeral cloud storage | Resources outside the host machine | Testing snapshots, backup, restore, or managed services |

For durability tests, confirm data is written to the intended storage type under test. If a database writes only to the container's ephemeral filesystem, results do not prove durability of production volumes. Conversely, if the goal is to verify application recovery when a container restarts while data persists in a volume, retain the volume across the restart and delete it only after reconciliation completes.

Illustrative Docker Compose commands:

~~~bash
# Start dependencies in the compose file
docker compose up -d

# View service status and health
docker compose ps

# Collect logs before teardown
docker compose logs --no-color > dependency-test.log

# Stop and remove containers, networks, and compose-managed volumes
docker compose down -v
~~~

The **docker compose down -v** command deletes volume data belonging to the Compose project. Use it only after confirming the right test project and saving required evidence. Do not run cleanup commands on shared projects or environments not belonging to the test.

## 9. Building Controlled Mock Dependencies and Stubs

Stubs or fake services simulate the contract of external dependencies. They are useful when exact control over responses, latency, error codes, or transaction states is needed.

A payment stub can provide modes to:

- Return immediate success.
- Return transient errors.
- Return non-retryable errors.
- Respond slower than the client timeout.
- Process the transaction but drop the response.
- Return the same result on repeated idempotency keys.
- Return pending status and transition to settled when queried.

For a stub to be useful, keep its contract close to the real dependency:

- Request/response schemas and status codes.
- Authentication rules at the level being tested.
- Idempotency and transaction IDs.
- Timeouts, retries, and rate limits.
- Intermediate states and possible errors.

Stubs do not prove the real provider behaves that way. They test how the application handles defined responses. When verifying provider TLS, IAM, quotas, latency, or failover, run an integration test in an environment permitted to call the real service or official sandbox.

## 10. Injecting Faults in Container Environments

Containers facilitate creating certain well-scoped faults:

| Fault | How to Create in Test Environment | What to Observe |
|---|---|---|
| Dependency stops | Stop dependency container | Timeouts, retries, readiness, and recovery |
| Dependency slow startup | Use entrypoint or stub delaying readiness | Startup retries and overall timeout |
| Slow HTTP responses | Configure stub to delay responses | Latency, timeouts, pools, and retries |
| HTTP returns errors | Stub returns 5xx or protocol errors | Error classification and fallbacks |
| Cache disconnect | Stop cache container or block connection path | Load on origin, stale policy, and circuit breakers |
| Consumer stops | Stop worker at a controlled processing point | Redelivery, idempotency, and backlog |
| Resource constraints | Set CPU or memory limits on test container | Saturation, OOM, latency, and rejection behavior |
| Network disruption | Use network emulation tools on test network | Packet loss, latency, resets, and recovery time |

Do not treat stopping a container as simulating every type of dependency incident. For example, process exit differs from slow responses, network-isolated nodes, full disks, or replica lag. Choose faults matching the behavior to test and document how they are injected so others can reproduce them.

### 10.1. Observable and Reversible Faults

Each fault requires:

- Experiment ID and resource scope.
- Application time and removal time.
- Intensity and duration.
- How to confirm the fault is active.
- Stop conditions if impact spreads out of scope.
- How to confirm the system returned to its baseline state.

If using proxies or network fault tools, configurations must be restricted to the test network and removed after the test. A leftover rule can cause subsequent runs to fail inexplicably.

## 11. Readiness and Dependency Startup in CI

The test pipeline should manage lifecycles in a clear order:

1. Select pinned configurations and images.
2. Create isolated network and dependencies.
3. Wait for health checks and functional readiness.
4. Run migrations and seed data.
5. Start the application or test runner.
6. Confirm baseline before injecting faults.
7. Run scenarios and collect evidence.
8. Remove faults, verify recovery, and reconcile data.
9. Export artifacts and logs.
10. Destroy temporary dependencies and resources.

If any step fails, the pipeline must still execute cleanup in a finally block or equivalent teardown step. Cleanup must not destroy logs or reports needed for investigation.

Pseudocode example:

~~~text
experiment_id = create_unique_id()
environment = start_dependencies(config, experiment_id)

try:
    wait_until_ready(environment, startup_deadline)
    apply_schema_and_seed(environment, experiment_id)
    verify_baseline(environment)
    run_reliability_scenario(environment, experiment_id)
    remove_faults(environment)
    verify_service_and_data_recovery(environment)
finally:
    export_logs_metrics_and_test_results(environment, experiment_id)
    destroy_temporary_environment(environment)
~~~

This is a conceptual flow, not a specific library API. In implementation, ensure export runs before destroy and teardown executes even if the test throws an error or times out.

### 11.1. Do Not Use Sleep Instead of Readiness

A fixed wait can be too short on slow machines or wasteful on fast ones. Use health checks or poll a functional operation with a deadline. If the deadline expires, report which dependency was not ready, the last check result, and relevant startup logs.

### 11.2. Overall Pipeline Timeouts

Set separate timeouts for:

- Resource provisioning.
- Dependency startup.
- Migrations and seeding.
- Test scenarios.
- Recovery and reconciliation.
- Cleanup.

Step timeouts must fit within the overall pipeline deadline. Do not let a hung dependency hold CI worker resources indefinitely.

## 12. Ephemeral Infrastructure via IaC

When cloud services or multi-node topologies are needed, use IaC to provision reproducible resources. An ephemeral stack may include networks, subnets, security groups, databases, caches, brokers, service accounts, and log sinks.

Design should include:

- **Naming:** include experiment ID in resource names or tags.
- **Ownership:** record owner, purpose, and expiration time.
- **Least privilege:** permissions strictly sufficient to create, observe, and delete test resources.
- **Network boundary:** restrict ingress/egress to the required environment.
- **Budget:** limit instance types, storage size, duration, and resource counts.
- **Secrets:** use secret managers or ephemeral identities; do not store secrets in repos or logs.
- **Observability:** enable appropriate metrics, logs, traces, and audits.
- **Cleanup:** include a destroy step and mechanisms to detect orphaned resources.

Do not use production accounts or production data merely for convenient test environment creation. If testing a managed service is necessary, prefer a test project, subscription, or account with separate permissions and budgets.

### 12.1. Drift and Reproducibility

Drift occurs when actual infrastructure diverges from IaC declarations due to manual edits or out-of-band updates. Before a test, verify that actual config matches declared versions. Save the IaC commit or version with results so the environment can be rebuilt later.

### 12.2. Automatic Reclamation

Ephemeral resources need TTLs or expiration schedules, owner tags, and cleanup mechanisms when pipelines are canceled. However, TTLs do not replace verifying successful teardown. Reports must record which resources were created, which were deleted, and which require manual handling.

## 13. Limitations of Containers in Reliability Testing

Containers typically share the host kernel. This means some behaviors do not resemble independent machines or services:

- Host kernel, filesystem, or network bugs can affect multiple containers simultaneously.
- Host CPU and memory contention can skew latency results.
- Bridge networks do not fully represent inter-region cloud latency, routing, and packet loss.
- Local volumes do not prove durability of distributed storage or backup services.
- A single database container does not simulate replication, quorum, leader election, or multi-region failover.
- Restarting a container is not the same as losing an entire availability zone.
- A broker container image does not automatically simulate all limits, quotas, and behaviors of a managed broker service.

Therefore, write conclusion scopes explicitly. For example:

- Can conclude the application handles a database container refusing connections properly.
- Cannot conclude a cloud database can fail over within RTO based solely on that test.
- Can conclude consumers tolerate message redelivery under the test broker model.
- Cannot conclude the production broker service guarantees durability without checking actual config and storage type.

Combining multiple environment tiers often works well: containers for fast repeatable tests; ephemeral infrastructure for integration tests and platform properties; dedicated environments for large-scale failover or recovery.

## 14. Environment Selection Matrix

| Test Objective | Recommended Environment | Key Evidence |
|---|---|---|
| Timeouts and retries on slow HTTP dependency | Stub container or virtual service | Traces, latency, retry counts, and responses |
| Cache miss and invalidation | Cache container with database | Origin/cache versions, stale duration, and origin load |
| Queue redelivery and idempotency | Broker and consumer containers | Event IDs, delivery counts, and side effects |
| Migrations and startup readiness | Database container | Health, schema version, and smoke checks |
| CPU/memory pressure on a service | Resource-limited container | Saturation, OOM, latency, and error rates |
| Database replication/failover | Multi-node test cluster or equivalent service | Election timeline, replication lag, and commit reconciliation |
| Backup/restore with RPO/RTO | Production-like test storage and database | Restore duration, data point, and reconciliation |
| Multi-region failover or cloud quotas | Ephemeral cloud infrastructure or dedicated environment | Routing, failover, RTO/RPO, and audit |

Choose the simplest environment capable of proving the hypothesis, without generalizing results beyond the environment's scope.

## 15. Complete Example: Provisioning Ephemeral Dependencies for Checkout

Suppose the goal is to test checkout when the payment provider is slow and the broker temporarily stops consuming. The test environment includes:

- Database container storing orders and outbox.
- Cache container holding lookup state.
- Broker container receiving events.
- Payment stub capable of slow responses or dropped responses.
- Checkout app and worker.
- Test runner generating transactions with unique IDs.

### 15.1. Initialization

1. Create network and containers per pinned configurations.
2. Wait for database, cache, and broker readiness.
3. Run migrations and seed product/inventory data.
4. Load mappings for the payment stub.
5. Confirm checkout can create a test transaction and read state.
6. Record baseline success rate, latency, queue age, and resources.

### 15.2. Fault Injection

1. Configure payment stub to delay responses beyond checkout's timeout.
2. Send a batch of test transactions with unique idempotency keys.
3. Verify transactions enter a verification-needed state on ambiguous responses.
4. Pause consumers while checkout continues creating a bounded number of valid orders.
5. Monitor outbox, broker backlog, queue age, and checkout latency.

### 15.3. Recovery and Reconciliation

1. Remove delay on payment stub and query status of pending transactions.
2. Restart consumers and observe backlog draining.
3. Verify each event ID produces at most one business side effect.
4. Check that caches are invalidated or updated to the new version.
5. Reconcile orders, payments, outbox, broker, and read models.
6. Record function recovery time, backlog drain time, and reconciliation completion time.
7. Export logs, metrics, traces, and reports before destroying the environment.

### 15.4. Illustrative Pass Criteria

- No duplicate payments for a single logical transaction.
- No order confirmed when inventory or payment state does not meet conditions.
- Committed events are persisted and processed after broker/consumer recovery.
- Queue backlog drains within the set time limit.
- Cache converges within the stale limit without version regression.
- Test transactions and events are fully reconciled.
- All timestamps and evidence are saved before teardown.

## 16. Evidence Collection and Safe Cleanup

Before destroying the environment, export:

- Image versions, Compose/IaC config, and application commit.
- Experiment ID, seed, and list of test entities.
- Logs from each dependency and application.
- Metrics on latency, errors, CPU, memory, queue depth, event age, and retries.
- Traces with correlation IDs.
- Snapshots or data artifacts needed to check recovery.
- Timeline of fault, impact, mitigation, and recovery.
- Reconciliation results and conclusions against defined criteria.

After saving evidence:

1. Remove fault injections and confirm no temporary network rules or proxies remain.
2. Stop the application and workers.
3. Destroy containers, networks, volumes, or cloud resources matching the experiment ID.
4. Confirm no orphaned resources remain.
5. Verify teardown pipeline success and save results.

Do not delete volumes before completing tests requiring restarts, backup/restore, or reconciliation. Do not delete logs before exporting artifacts. Cleanup must target only the experiment's resources; do not run broad commands on shared environments.

## 17. Pre-Run Checklist

- [ ] Test objective and hypothesis are defined.
- [ ] Environment type matches the properties to prove.
- [ ] Topology includes only necessary dependencies and has a connection diagram.
- [ ] Images, versions, configurations, and IaC are pinned or versioned.
- [ ] Networks, ports, DNS aliases, and test secrets are controlled.
- [ ] Health checks and functional readiness are verified.
- [ ] Migrations, seed data, and experiment ID are prepared.
- [ ] Parallel suites have isolated resources and data.
- [ ] Persistence and volume lifecycle match test objectives.
- [ ] Fault injection has defined scope, duration, stop conditions, and removal method.
- [ ] Logs, metrics, traces, and reconciliation data are ready.
- [ ] Simulation limits of containers or ephemeral infrastructure are explicitly documented.
- [ ] Timeouts exist for startup, testing, recovery, and cleanup.
- [ ] Evidence is exported before destroying resources.
- [ ] Teardown confirms only the intended test resources were reclaimed.

Containers and ephemeral infrastructure provide a reproducible foundation to test dependencies under controlled conditions. Environment reliability depends on well-defined topology, versions, readiness, data, persistence, and lifecycles. By selecting the right simulation level, collecting sufficient evidence, and documenting limits explicitly, teams can reproduce faults, compare behavior across runs, and evaluate recoverability without mistaking test-environment results for production guarantees.
