# Distinguishing Testcontainers, Docker Compose, and Pre-Provisioned Service Environments

> **Chapter:** Testcontainers  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions between APIs, services, databases, messaging, and external dependencies. This lesson ties environment selection to JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create valuable and CI-stable test suites.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how **Testcontainers**, **Docker Compose**, and **pre-provisioned test services** differ in provisioning, orchestration, connectivity, isolation, and resource cleanup.
2. Select an environment based on scenario scope: a single database/broker for integration testing, multiple coordinating services, or organization-managed infrastructure/sandboxes.
3. Configure JUnit and Spring TestContext with **dynamic endpoints** instead of hardcoding hosts/ports; identify network boundaries when tests and services run in different locations.
4. Design fixtures, migrations, transactions, readiness, and cleanup suited to each option, especially when CI runs multiple jobs in parallel.
5. Articulate what a test **has proven** and what remains uncovered, avoiding equating “running a real container” with “an exact replica of production”.

## 1. One Testing Goal, Three Ways to Provide Dependencies

Suppose a Spring Boot application accepts `POST /orders`, executes `OrderService`, writes to PostgreSQL, and emits `OrderCreated` over Kafka. We want to verify that the API genuinely commits the record and, in a separate scenario, that the event reaches the broker.

There are at least three ways to provide PostgreSQL/Kafka to the test:

- **Testcontainers:** JUnit or test configuration code declares containers; Testcontainers interacts with the container runtime to provision them, retrieve actual addresses/ports, and manage lifecycles. Spring wires to these dependencies directly within the test.
- **Docker Compose:** A Compose file describes a group of services, images, networks, volumes, and healthchecks. The test runner or pipeline executes `docker compose up` and `docker compose down`; tests use configured or discovered addresses once services start.
- **Pre-provisioned service environment:** PostgreSQL/Kafka/staging/sandbox already stood up by another system. The test receives endpoints, credentials, namespaces, and access rights; environment orchestration owns availability and lifecycle.

Key commonality: **all three can run real PostgreSQL or Kafka**. Integration test quality still depends on whether the flow exercises real JDBC/brokers, whether versions/configs match, and whether assertions check side effects after commit/consumption.

## 2. Nature of Each Approach

### 2.1. Testcontainers

Testcontainers is a library allowing tests to manage containerized services programmatically. In Java, it commonly pairs with JUnit Jupiter and Spring Boot. A `PostgreSQLContainer` starts a real PostgreSQL engine on a dynamically mapped port. Tests retrieve `getJdbcUrl()`, `getUsername()`, `getPassword()`, or let Spring Boot `@ServiceConnection` configure the connection.

**Characteristics:**

- Declares dependencies close to test code, allowing per-scenario image/version selection.
- Runtime assigns host/port; avoids `localhost:5432` assumptions.
- Provides startup/readiness waits, log access, and container/test-scoped lifecycles.
- Suited to databases, brokers, caches, and services with manageable Docker images/readiness.
- Requires an available container runtime on developer workstations and CI; container startup incurs time cost.

**Does not automatically solve:** schema migrations, fixtures, cleanup, transaction isolation, event ordering, business assertions, or production traits such as replication, IAM, and network policies.

### 2.2. Docker Compose

Docker Compose is a tool for describing and orchestrating **a group of services** in YAML. Compose can launch APIs, PostgreSQL, Redis, Kafka, fake services, networks, volumes, and healthcheck definitions within one project. Usually lifecycles are controlled via commands from developers/CI; a tool or library can also drive Compose programmatically when configured.

**Characteristics:**

- Centralizes multi-service relationships and networking in a single file easy to run manually.
- Useful when a team already maintains a Compose stack for development or multi-component smoke/integration testing.
- Services on the same Compose network communicate by **service name**, such as `postgres:5432`.
- Tests running **on the host** typically require **published ports** mapped by Compose to the host; the service name `postgres` does not automatically resolve from a JVM outside the Docker network.
- A Compose file defines the environment, yet **does not create fixtures, run assertions, or clean up business data**.

Do not view Compose as a strict rival to Testcontainers: Testcontainers can orchestrate Compose via dedicated module APIs; Spring Boot also includes Docker Compose support for configured development workflows. Both mechanisms can work together, though each requires clear **lifecycle** ownership.

### 2.3. Pre-Provisioned Service Environments

This refers to a database, broker, cache, or multi-service environment built and maintained outside the test lifecycle: an organization's integration/staging environment, a shared CI cluster, dedicated cloud test resources, or a vendor sandbox.

**Characteristics:**

- Tests receive endpoints/credentials from runtime configuration and are not responsible for starting or tearing down entire services.
- Can resemble operational topologies closer than local containers: TLS, IAM/ACL, managed databases, broker clusters, load balancers, service discovery.
- Valuable for testing compatibility between services and operational environments, or real API contracts with partners.
- Requires governance for **access permissions**, **data identifiers**, **namespaces**, **quotas**, **cleanup**, **versions/migrations**, **rate limits**, and incident diagnostics.
- Availability does not equal isolation: multiple tests or teams may share the same data source, consumer group, or account.

**Pre-provisioned does not automatically mean production.** Use dedicated test/staging resources and never allow integration tests to accidentally execute production transactions.

## 3. Comparison Matrix

| Criterion | Testcontainers | Docker Compose | Pre-provisioned services |
| --- | --- | --- | --- |
| **Who provisions?** | Library inside tests/extensions | Compose CLI, pipeline, or orchestrator | Infra, cloud, platform, or vendor teams |
| **Environment definition** | Java/Kotlin test config, images/modules | `compose.yaml` and environment | Terraform/platform config, environment registry, connection docs |
| **Typical lifecycle** | Tied to class/test suite or defined code lifecycle | Tied to Compose project, up/down commands | Persists across runs, governed by its own SLA/rules |
| **Endpoint discovery** | Container APIs, `@ServiceConnection`, `@DynamicPropertySource` | Published ports, `docker compose port`, in-network DNS, integration tools | Env vars, secret managers, service discovery/config |
| **Data isolation** | Dedicated containers isolate well; shared containers still require cleanup | Dedicated project/network/volume; manage names and cleanup | Often needs per-job tenant/schema/topic/prefix or dedicated resources |
| **Readiness** | Wait strategies and service startup | `healthcheck`, `depends_on`, `--wait`, or health polling | Health endpoints and pre-test verification |
| **Fault control** | High over test-owned containers/services | High if pipeline owns Compose project | More limited, bounded by permissions and environment policies |
| **Cost** | Per-container startup and image pulls | Stack startup and volume/network management | Resource upkeep, quotas, networking, security |
| **Best fit** | Scoped integration tests repeatable on PR/CI | Multiple services running together, unified dev/test stacks | Staging/cloud verification, partner sandboxes, specialized topologies |
| **Notable risks** | Missing Docker runtime, container lifecycle vs. context cache mismatch | Port/name/volume collisions, weak readiness, broken project cleanup | Shared data, config drift, permissions/secrets, outages, cost |

### Goal-Based Selection Flowchart

```mermaid
flowchart TD
    A["What integration needs verification?"] --> B{"Can dependencies be self-provisioned<br/>in CI?"}
    B -->|"Yes"| C{"A few dependencies or<br/>a whole service group?"}
    C -->|"A few dependencies"| D["Testcontainers directly<br/>from JUnit/Spring"]
    C -->|"Service group sharing topology"| E["Docker Compose with<br/>CI-managed lifecycle"]
    B -->|"No, or needs cloud/provider behavior"| F["Pre-provisioned environment<br/>/ staging / sandbox"]
    D --> G["Configure endpoints and<br/>assert across boundary"]
    E --> G
    F --> H["Dedicated credentials, namespace,<br/>permissions, and quotas"]
    H --> G
    G --> I["Fixtures + readiness + cleanup<br/>+ PASS evidence"]
```

This diagram is a **pragmatic decision rule**. A test suite can use PostgreSQL Testcontainers and HTTP stubs on PRs, Compose for multi-service scenarios, and staging/sandboxes for critical contract checks.

## 4. Scenario A — JUnit, Spring Boot, and PostgreSQL Testcontainers

**Goal:** send HTTP `POST /orders` through a real Spring Boot server and verify data commits to real PostgreSQL. Kafka is not required in this scenario; if a background worker runs automatically, explicitly configure how it is disabled or supplied with its own dependency.

This is a structural template assuming the application has `POST /orders`, an `orders(request_id, sku, quantity)` table, and returns `201 Created` on success. Adapt the code below to your project's DTOs, schema, security, and migrations. Uses Spring Boot 3.1+, JUnit Jupiter, AssertJ, `spring-boot-testcontainers`, `org.testcontainers:postgresql`, and `org.testcontainers:junit-jupiter`.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsOrderInRealDatabase() {
        String requestId = UUID.randomUUID().toString();
        Map<String, Object> request = Map.of(
                "requestId", requestId,
                "sku", "BOOK-1",
                "quantity", 2);

        var response = http.postForEntity(
                "/orders", request, Map.class);
        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        Integer rows = jdbc.queryForObject("""
                select count(*) from orders
                where request_id = ? and sku = ? and quantity = ?
                """, Integer.class, requestId, "BOOK-1", 2);
        assertThat(rows).isEqualTo(1);
    }
}
```

**Evidence produced by this test:**

1. The HTTP request traversed the real Spring Boot server, controller/service, and repository (when used by the API).
2. A real JDBC connection reached the PostgreSQL container and executed SQL.
3. The persisted record was queried back after the HTTP request finished, rather than only doing `verify(repository.save())` on a mock.

**What this test does not yet guarantee:** transaction isolation under all concurrency cases, Kafka publication, production TLS/IAM settings, or external payments. Verifying those boundaries requires dedicated scenarios.

### Lifecycle and Spring Context Cache

- A static `@Container` with `@Testcontainers` normally starts a container for the test class and stops it once the class finishes.
- Spring TestContext **can cache application contexts** across test classes. If a cached context holds a JDBC URL to a stopped container, another class reusing that context can fail with confusing errors.
- `@DirtiesContext(AFTER_CLASS)` in the example discards the context after the class at the cost of slower startup. For large suites, you can keep a suite-wide container and manage caching/lifecycle centrally; never assume a static `@Container` lives across all test classes.
- Containers can be reused or shared intentionally, yet **do not automatically isolate data** across methods/classes. Proper fixtures and cleanup are still needed.

### Replacing `@ServiceConnection` with Dynamic Properties

If not using Spring Boot's `@ServiceConnection`, tests can register JDBC properties from container APIs:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

This snippet requires importing `@DynamicPropertySource` and `DynamicPropertyRegistry`; it is an **alternative** to `@ServiceConnection`, not normally used alongside it for the same datasource.

## 5. Scenario B — Docker Compose Managing a Group of Services

Suppose you want to test an application that simultaneously requires real PostgreSQL and Redis. A `compose.yaml` file for an **isolated test environment** might declare:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: test_user
      POSTGRES_DB: orders_test
      POSTGRES_PASSWORD: ${IT_DB_PASSWORD:?IT_DB_PASSWORD_REQUIRED}
    ports:
      - target: 5432
        host_ip: "127.0.0.1"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test_user -d orders_test"]
      interval: 2s
      timeout: 2s
      retries: 20

  redis:
    image: redis:7-alpine
    ports:
      - target: 6379
        host_ip: "127.0.0.1"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 20
```

Because `published` is omitted, Compose/Docker can allocate dynamic host ports; tests or pipelines must **query the actual port** and configure the application. In PowerShell on a workstation:

```powershell
# Sample values for a local test environment.
$env:IT_PROJECT = "orders-it-1842-w03"
$env:IT_DB_PASSWORD = "local-test-only"

docker compose --project-name $env:IT_PROJECT up -d --wait
docker compose --project-name $env:IT_PROJECT port postgres 5432
docker compose --project-name $env:IT_PROJECT port redis 6379

# After tests complete, clean up only the project owned by this job:
docker compose --project-name $env:IT_PROJECT down -v --remove-orphans
```

**Never run `down -v` on a shared Compose project**: it destroys volumes owned by that project. In CI, assign a unique project name per job/worker, perform cleanup in a pipeline `finally` step, and verify resource ownership. The password above is a **dummy** fixture; real credentials must come from a managed secret source.

### Where Are You Connecting From?

This is a common source of confusion:

| Where does the test/application run? | Typical PostgreSQL address | Explanation |
| --- | --- | --- |
| **JVM on host/CI runner**, Compose publishes dynamic ports | `127.0.0.1:<published-port>`, when Docker engine is on same host with matching bind | Must retrieve published port from `docker compose port` or runner-generated config |
| **Another container on the same Compose network** | `postgres:5432` | Docker DNS resolves the service name within the network |
| **A job container outside the Compose network** | Topology-dependent: published address or attached network | `localhost` inside a job container is that container itself |
| **Remote Docker daemon or Docker Desktop with custom bridging** | Depends on host/routing exposed by Docker | Never assume an endpoint is reachable from everywhere |

If CI uses a helper script running `docker compose port`, that script can export `IT_DB_URL` and `IT_REDIS_HOST/PORT` to tests. Values must be supplied **before Spring context initializes**. Do not let tests guess hostname `postgres` when running outside the Compose network.

### Docker Compose Does Not Replace Assertions

Healthchecks confirm services are ready at the declared connection/check level; they **do not** prove the application connected, migrations are right, Kafka events were consumed, or orders persisted. Suites still must create fixtures, invoke real APIs/services, and assert business state.

Docker Compose fits when orchestrating an entire **topology**. However, if each JUnit class only needs a PostgreSQL container, a full Compose stack increases cost and makes pinpointing failing services harder.

### Relationship to Testcontainers and Spring Boot Docker Compose Support

Testcontainers offers Compose integrations in certain modules/versions: tests can ask a Compose stack to start and retrieve endpoints through framework APIs. This is a **combination of two mechanisms**, not a fourth category.

Spring Boot includes Docker Compose support for configured scenarios, though relying on it depends on **Spring Boot version and how the application starts**. Never assume placing a Compose file in a repository automatically spins up/tears down environments for every JUnit integration test; define explicit ownership of up/down, properties, and readiness.

## 6. Scenario C — Connecting to a Pre-Provisioned Service Environment

Suppose the organization operates a PostgreSQL integration cluster, a team-shared Kafka cluster, and a partner payment sandbox. Tests have no authority to start/stop these services, receiving settings through CI secrets/config instead:

```text
IT_DB_JDBC_URL       = <test environment JDBC URL>
IT_DB_USERNAME       = <test principal>
IT_DB_PASSWORD       = <CI secret>
IT_KAFKA_BOOTSTRAP   = <broker endpoints>
IT_KAFKA_TOPIC       = <job-allocated topic>
IT_KAFKA_GROUP       = <per-job consumer group>
IT_PAYMENT_BASE_URL  = <sandbox URL>
IT_PAYMENT_API_TOKEN = <sandbox secret>
IT_NAMESPACE         = <job/run/worker prefix>
```

In Spring Boot, you can use a dedicated profile such as `application-external-it.yml` (configuration illustration only):

```yaml
spring:
  config:
    activate:
      on-profile: external-it
  datasource:
    url: ${IT_DB_JDBC_URL}
    username: ${IT_DB_USERNAME}
    password: ${IT_DB_PASSWORD}
  kafka:
    bootstrap-servers: ${IT_KAFKA_BOOTSTRAP}
    consumer:
      group-id: ${IT_KAFKA_GROUP}

app:
  events:
    order-topic: ${IT_KAFKA_TOPIC}
  payment:
    base-url: ${IT_PAYMENT_BASE_URL}
    api-token: ${IT_PAYMENT_API_TOKEN}
  integration:
    namespace: ${IT_NAMESPACE}
```

`app.*` names are an **illustrative configuration contract** for the app; actual `@ConfigurationProperties`/property binding beans are required. Missing mandatory variables should cause tests to **fail fast** with messages that do not leak secrets. Never set production defaults for endpoints or sandbox tokens.

A JUnit test class might simply declare:

```java
@ActiveProfiles("external-it")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderAgainstProvisionedServicesIT {
    // Dependencies come from environment configuration.
    // Test prepares fixtures strictly within its assigned namespace,
    // sends real HTTP requests, and verifies corresponding database/broker state.
}
```

**Do not let a test that merely proves connectivity claim to have verified business logic.** Check HTTP responses, committed rows, broker messages, and downstream effects per actual goal.

### Prerequisites When Using Pre-Provisioned Environments

1. **Test-dedicated environment:** endpoints, identities, and accounts separated from production. When testing external providers, use sandbox/test accounts.
2. **Least privilege:** each job can be given its own database/schema, topic, namespace, or tenant. Avoid sharing a superuser across all tests.
3. **Availability and versioning:** healthchecks exist, schema/migrations are confirmed applied, and ownership of service upgrades is clear.
4. **Data identification:** unique test run IDs, correlation IDs, idempotency keys, consumer groups, and resource prefixes.
5. **Scoped cleanup:** delete only test-owned data; never `TRUNCATE` or `DROP` shared databases unless exclusively allocated.
6. **Failure policy:** separate business bugs from network outages, expired credentials, quotas, and environment schema drift.
7. **Cost and concurrency:** bound request volume, broker retention, sandbox rate limits, and concurrent jobs appropriately.

## 7. Distinguishing Realism, Isolation, and Production Similarity

These three concepts are easily lumped together, yet they are **three distinct axes**:

| Axis | Question | Example |
| --- | --- | --- |
| **Implementation realism** | Does the test traverse the real engine/protocol under test? | PostgreSQL Testcontainers runs real PostgreSQL; an HTTP stub does not run a real payment provider |
| **Isolation** | Can tests rerun and run in parallel without interfering with other tests? | Dedicated DB container, per-run topic, dedicated schema/tenant |
| **Production similarity** | Do versions, permissions, TLS, topology, failover, and configs match operations? | A staging cluster with ACL/TLS/replication is closer to production than a local container |

A dedicated PostgreSQL container is **highly isolated** and runs real SQL, yet does not verify replication/failover on a managed cluster. Conversely, a staging database close to production can expose IAM/TLS issues, yet if multiple tests share one schema it easily causes fluctuating results. No single axis automatically replaces the other two.

### Two Counterexamples

- A test uses Docker Compose and real PostgreSQL, yet mocks `OrderRepository`: even though PostgreSQL started, the scenario **never hits the database**, so it proves nothing about SQL/migrations/transactions.
- A test uses Testcontainers and executes API → real DB, yet asserts only HTTP 201: the test can miss corrupted rows or duplicates. Assert business state from the database after commit.

Select environments to gather **sufficient evidence** at reasonable cost; do not pick based solely on tool names.

## 8. Process for Choosing an Environment for a Scenario

### Step 1: Lock Down the Test Question

For example: “When `POST /orders` succeeds, one order row and one outbox record commit in the same transaction; retrying with the same idempotency key creates no extra row.” This requires real PostgreSQL or an equivalent engine faithful to the dialect/constraints in use.

### Step 2: Trace the Traversed Boundaries

```text
JUnit HTTP client -> Spring API -> OrderService -> PostgreSQL
                                      |
                                      -> Outbox writer (same DB)
Outbox relay -> Kafka -> Consumer -> Read model (separate scenario)
```

If verifying only HTTP → DB, you do not need to launch Kafka and the consumer. If the goal is confirming messages are genuinely received, include the broker/consumer in that scenario.

### Step 3: Categorize Dependencies by Need

- **Specific engine/protocol dictates bugs:** prefer real dependencies in Testcontainers/Compose.
- **Multiple services must coordinate as a topology:** Compose with an isolated project or multiple Testcontainers wired over a test-managed network.
- **Managed service/provider behaviors or ACL/TLS:** pre-provisioned/staging/sandbox environments.
- **Need to force rare external service faults:** HTTP stubs/fakes right at the protocol boundary, while keeping internal databases/brokers real.

### Step 4: Plan Configuration and Ownership

For each dependency, answer:

```text
Dependency:
  Who starts and who stops it?
  Where do endpoints/ports come from?
  Who provides credentials; are real secrets needed?
  Which namespace/fixture belongs to this test run?
  How is readiness determined?
  Who runs migrations/provisioning?
  Which resources are cleaned up, and when?
  On failure, which logs/metrics prove which boundary broke?
```

### Step 5: Decide Which Pipeline Runs What

| Pipeline | Typical suitable scenarios | Reason |
| --- | --- | --- |
| **PR / every commit** | Testcontainers for real DB/broker; HTTP stub for external providers | Fast, reproducible checks for core integration bugs |
| **Grouped integration suite** | Multi-service Compose stack, or dedicated Testcontainers network | Multiple apps running together to verify flows |
| **Scheduled / pre-release staging/sandbox** | Provider contracts, cloud IAM, TLS, managed brokers/databases | Verifies aspects local containers cannot represent |
| **Controlled production smoke** | Only safe, explicitly designed/approved checks | Validates operational config; never run arbitrary data-creating tests |

This is a reference structure; priorities must reflect real risk. A critical test group can run Compose on PRs if startup is stable, or a Testcontainers setup can spin up multiple containers in place of Compose.

## 9. CI Stability: What Differs Is Not Just the Tool

### 9.1. Readiness Is More Than an Open Port

PostgreSQL can open a socket before migrations complete. Kafka can accept connections before topics exist or consumers subscribe. Healthchecks, wait strategies, and probes must match the conditions tests need. For asynchronous flows, use bounded polling on **output evidence**, never fixed `Thread.sleep`.

### 9.2. Transactions and Rollbacks

An HTTP request to `@SpringBootTest(RANDOM_PORT)` runs on a server thread/transaction separate from the JUnit method. `@Transactional` on the test method **does not automatically roll back** writes committed by the server. This holds true whether PostgreSQL runs via Testcontainers, Compose, or a pre-provisioned instance. Clean up data explicitly or isolate schemas/databases.

### 9.3. Isolation by Tier

| Tier | Testcontainers | Docker Compose | Pre-provisioned services |
| --- | --- | --- | --- |
| **Process/container** | Container per test class/suite | Project per job/suite | Usually shared server/cluster |
| **Database/schema** | Dedicated DB possible; shared containers still need separation | DB/schema per project, proper migrations | Per-job schema/tenant/DB if provisioned |
| **Kafka topic/group** | Dedicated topic/group if sharing broker | Dedicated topic/group in stack or per job | Critical when cluster is shared |
| **Business fixture** | Unique IDs + cleanup | Unique IDs + cleanup | Unique IDs/namespaces; delete only owned data |

A dedicated container does not stop test methods inside it from contending for data. Similarly, using distinct Compose project names separates project-managed networks/volumes, yet does not isolate an **external cloud service** that both projects connect to.

### 9.4. Cost, Caching, and Restarts

Testcontainers incurs image pull and container startup costs; Compose incurs whole-stack startup costs; pre-provisioned environments incur upkeep, quotas, networking, and secret management costs. Optimize startup only after ensuring isolation. Reusing containers/contexts with mismatched lifecycles introduces flaky tests; conversely, booting a full stack for every method can make CI too slow.

### 9.5. Failure Signals to Diagnose

| Signal | Initial analysis |
| --- | --- |
| `Cannot connect to Docker daemon` | Testcontainers/Compose lacks container runtime or permissions |
| `Address already in use` | Fixed Compose port or another service holds port; switch to dynamic mapping |
| JDBC URL points to stopped container | Spring context cache outlived Testcontainers lifecycle |
| Kafka consumer receives no records | Wrong topic/group/offset, topic uncreated, didn't wait for consumer readiness, or broker failure |
| Passes alone, fails in parallel | Colliding fixtures, shared topics/schemas, overly broad cleanup |
| Staging fails only during peak hours | Possible quota, environment load, network, or race; classify via logs and metrics |
| Provider sandbox returns 401/429 | Bad credential/scope or exceeded rate limit; not automatically a business bug |
| Compose healthcheck green yet API test fails | Service ready does not mean business endpoints/DB migrations/consumers are ready |

Never skip tests when infrastructure errors surface. Preserve root-cause reports, separate pipelines if needed, and fix the unstable config/lifecycle.

## 10. Case Study Exercise: Choosing Environments for Three Requirements

**Context:** a learning platform has `Enrollment API`, PostgreSQL, Kafka, Redis, and a payment provider. The team has Docker-capable CI runners, a Compose stack used in development, and a provider-supplied payment sandbox.

### Requirement A — Verify Course Enrollment Transaction

When a user enrolls, the API must insert `enrollments` and `outbox_events` in one transaction; if a database unique constraint is violated, no orphaned outbox record may exist.

**Suggested option:** PostgreSQL **Testcontainers** per class/suite, Spring Boot full context or appropriate slice, real migrations, unique fixtures. Assert HTTP response and committed tables. Kafka is out of scope if only verifying the outbox row. Docker Compose is also valid if tests have isolated lifecycles/fixtures and stable startup.

### Requirement B — Verify Kafka → Redis Flow Between Two Services

Enrollment service emits `EnrollmentCreated`; a consumer updates a Redis read model. The test must verify the record reaches the broker, is actually processed by the consumer, and the corresponding Redis key eventually exists properly.

**Suggested option:** a Compose stack containing application + Kafka + Redis, or a Testcontainers group sharing a network, depending on how the team manages services. Use dedicated topics/groups or correlation IDs, verify consumer readiness before emitting the event, and poll Redis with a deadline. Whether using Compose or Testcontainers, the requirement to assert Redis after consumption stays the same.

### Requirement C — Verify Provider Accepts Payment Request

The payment client sends an API key, idempotency key, and payload. The team wants to know whether the provider accepts the request and test status matches the current contract.

**Suggested option:** **pre-provisioned** provider-managed sandbox using CI test secrets, test account/identifiers, and clear quotas. On PRs, HTTP stubs still check serializers, headers, timeouts, and reproducible error paths. Results from stubs never replace provider-side evidence.

### Answer Matrix

| Requirement | Mandatory real dependency | Provisioning choice | PASS evidence | Limitations |
| --- | --- | --- | --- | --- |
| **A. Transaction** | PostgreSQL | Testcontainers or isolated Compose | No orphaned state in DB; migrations/constraints valid | Does not prove Kafka publication |
| **B. Messaging** | Kafka, Redis, consumer | Compose or Testcontainers network | Event traverses broker and Redis read model converges | Does not prove cloud IAM/cluster topology if local |
| **C. Provider contract** | Provider sandbox | Pre-provisioned environment | Provider accepts valid request per test contract | Sandbox cannot guarantee all production behavior |

## 11. Environment Design Checklist Before Writing Integration Tests

- [ ] I know whether the verification target is SQL/transactions, protocols, inter-service, provider contracts, or cloud operations.
- [ ] I chose Testcontainers, Compose, or pre-provisioned services based on **evidence to collect**, not mere tool preference.
- [ ] I identified the owner/tool managing **start, readiness, stop, and cleanup** for each dependency.
- [ ] Tests never hardcode dynamic hosts/ports; Spring receives connections from `@ServiceConnection`, `@DynamicPropertySource`, or environment config.
- [ ] With Compose, I understand the distinction between in-network Docker DNS service names and published ports for host processes.
- [ ] With pre-provisioned environments, credentials and permissions are test-scoped, never using production values or committing secrets.
- [ ] Migrations/schemas, topics/groups, caches, and related resources are prepared before assertions.
- [ ] I defined data isolation tiers: container, project, schema, namespace, topic, group, key, and fixture.
- [ ] Cleanup affects only test-owned resources; never wipes shared environments.
- [ ] Assertions observe outcomes after **commit**, **publication**, or **consumption** matching the goal.
- [ ] Async scenarios use bounded polling, never fixed sleeps.
- [ ] Spring context caching and dependency lifecycles do not conflict.
- [ ] CI can re-run and parallelize safely, with logs sufficient to separate app bugs from environment errors.
- [ ] I documented what remains unverified (TLS, IAM, failover, cluster topology, production provider).

## Key Takeaway

**Testcontainers** binds real dependency provisioning to JUnit/Spring code, fitting scoped and repeatable integration tests. **Docker Compose** describes and orchestrates a group of services, suited for multi-component topologies with clearly managed project lifecycles. **Pre-provisioned service environments** test operational/contract aspects beyond local simulation, yet require managing credentials, namespaces, quotas, and shared data. All three deliver value only when tests traverse the real boundary under verification, use proper fixtures/transactions, and assert business outcomes in isolation with stability in CI.
