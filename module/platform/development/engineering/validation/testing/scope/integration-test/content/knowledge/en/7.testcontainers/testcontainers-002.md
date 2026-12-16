# Docker Prerequisites and Pre-Run Environment Checks

> **Chapter:** Testcontainers  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn integration test design to verify real interactions between APIs, services, databases, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, and Testcontainers as examples, emphasizing fixtures, transactions, data isolation, and CI stability.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. State the prerequisites for Testcontainers Java to start PostgreSQL, Kafka, or other dependent services via Docker Engine.
2. Check **Docker client → Docker daemon → container execution capability → JVM connectivity → service readiness** in the proper sequence.
3. Perform basic checks on Windows (Docker Desktop/WSL 2), Linux, macOS, and CI runners; distinguish the local host environment from the environment inside a container.
4. Write a JUnit 5 smoke test using `PostgreSQLContainer` and verify a real query, rather than merely observing that the container was created.
5. Diagnose daemon, socket permission, image pull, port mapping, memory, networking, and resource cleanup failures without arbitrarily skipping mandatory tests.
6. Separate **test infrastructure** failures from **business behavior** failures so the CI pipeline delivers accurate signals.

## 2. Why Does Testcontainers Need Docker?

Testcontainers is a library that lets Java tests spin up real dependencies in short-lived containers, such as:

- PostgreSQL for testing SQL, migrations, transactions, unique constraints, and locks.
- Kafka/RabbitMQ for testing publish/consume, serialization, and retries.
- Redis, MongoDB, or a sample HTTP service when the goal requires real dependency behavior.

JUnit or Spring TestContext **does not embed** databases/brokers on its own. Testcontainers needs to communicate with a container runtime supporting the Docker API to pull images, create containers, wait for readiness, retrieve connection details, and clean up resources. Docker Engine/Docker Desktop is the most common environment; some Docker API–compatible runtimes can work, but must be verified against the platform and Testcontainers version in use.

```mermaid
flowchart LR
    J[JUnit / Spring TestContext] --> TC[Testcontainers Java]
    TC --> API[Docker API]
    API --> D[Docker daemon / engine]
    D --> PG[(PostgreSQL container)]
    D --> K[(Kafka container)]
    J -->|JDBC URL + mapped port| PG
    J -->|bootstrap servers| K
```

**Important distinction:** having the `docker` command installed does not mean the daemon is running; a running daemon does not mean you have permission to create containers; a started container does not mean the service inside is **ready**; and a ready service does not mean the test application is connecting to the right address and port.

## 3. Prerequisites by Layer

| Layer | Prerequisite | How to verify | Error if missing |
|---|---|---|---|
| Java and dependencies | JDK, JUnit Jupiter, matching Testcontainers modules, and JDBC driver if using PostgreSQL | Project compiles and discovers tests | `ClassNotFoundException`, tests not discovered |
| Docker client | `docker` command available where the user runs commands | `docker --version` | `docker` not recognized |
| Docker daemon | Engine is running and client points to the right context/endpoint | `docker version`, `docker info` | Cannot connect to Docker daemon |
| Access permissions | User/process running tests can invoke the Docker API | `docker ps` or `docker run` as the same user | Permission denied on socket/pipe |
| Container mode | Capable of running Linux containers matching the images | Test-run a Linux image | Incompatible OS/platform error |
| Images and registry | Test images allowed to pull or already cached; registry/DNS/auth working | `docker pull` required images (when needed) | Pull timeout, unauthorized, rate limit |
| Resources | Sufficient RAM, CPU, disk, and available ports | `docker info`, Docker Desktop/runner resources | OOM, startup timeout, no space left |
| Network and ports | Test JVM can reach host/port mapped by Docker | Direct JDBC query or client connection | Container running but connection refused |
| Resource cleanup | Testcontainers can stop/remove resources it created | Observe tests and cleanup in the test environment | Leftover containers/networks, subsequent suites affected |

Not every test needs a broker or multiple databases. Preflight checks should reflect the **real dependencies** that a test group needs. A suite that only tests PostgreSQL repositories should not depend on Kafka due to a shared configuration starting unnecessary services.

### 3.1. Capability to Run Linux Containers

The `postgres:16-alpine` image, many Kafka images, and most typical Testcontainers Java examples are Linux images. On Windows with Docker Desktop, select **Linux containers** mode; with WSL 2, Docker Desktop needs WSL integration configured or an appropriate Linux Docker Engine. A Windows machine with the Docker CLI running in Windows containers mode may fail to run PostgreSQL Linux images.

On macOS, Docker Desktop or compatible runtimes run Linux containers inside a VM; therefore, ports and endpoints seen by the JVM should be verified through Testcontainers rather than assuming containers directly share `localhost`.

On Linux, the daemon usually runs on the same host; access to the Unix socket (commonly `/var/run/docker.sock`) must be granted to the user running tests. Avoid setting socket permissions to `777`: doing so opens Docker control to many processes and creates unnecessary risk.

### 3.2. Docker CLI Differs from the Docker API Used by the JVM

`docker context show` reports the context selected for the CLI, whereas the Java process can be affected by environment variables such as `DOCKER_HOST` or Testcontainers configuration. If the CLI works but JUnit reports no valid Docker environment, inspect **the environment of the test-executing process** (IDE, terminal, build container, CI runner), not just your personal terminal.

Related configuration variables should be used based on actual need, not copied indiscriminately:

| Configuration | Meaning | When to consider |
|---|---|---|
| `DOCKER_HOST` | Docker API endpoint address | Tests run against a remote daemon or non-default socket |
| `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH` | Authenticate TLS-enabled Docker endpoint | Remote daemon requires TLS |
| `TESTCONTAINERS_HOST_OVERRIDE` | Host the JVM uses to reach mapped ports in certain remote/container setups | Evidence shows the auto-detected host address is unreachable |
| `TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE` | Socket path for internal helper containers, e.g., resource reaper | Specific Docker socket layout has been verified |

Do not hardcode `DOCKER_HOST=tcp://localhost:2375` as a generic workaround. Unencrypted/unauthenticated TCP endpoints can be dangerous; Docker Desktop or local daemons usually already have proper discovery mechanisms. When an override variable is genuinely necessary, document where it is set, its value, access controls, and rationale.

## 4. Local Preflight: Check in Order

### 4.1. Step 1 — CLI and Context

In Windows PowerShell:

```powershell
docker --version
docker context show
docker version
```

`docker --version` only confirms the CLI is available. `docker version` typically prints both **Client** and **Server** sections; if only Client appears followed by a connection failure to Server, the problem lies with the daemon/context/permissions before Testcontainers is even involved.

On Linux/macOS, the same commands can be run in the shell. On Windows, re-run them in the **exact environment** used to execute JUnit: PowerShell, IDE terminal, or WSL. A CLI working on the Windows host does not automatically prove a JVM inside WSL or inside a container can reach the same Docker endpoint.

### 4.2. Step 2 — Daemon and Container Creation Capability

```powershell
docker info
docker ps
docker run --rm hello-world
```

Expected result: `docker info` returns Server information, `docker ps` reports no permission/daemon error, and `hello-world` runs and exits cleanly. On first run it may need to pull the image; if blocked by the registry, the issue lies in image downloading.

To specifically verify **Linux containers** mode, run a small Linux image:

```powershell
docker run --rm alpine:3.20 uname -s
```

Expected output is `Linux`. The image tag here is only for a preflight example; replace it with an image/version permitted by your organization. Running `hello-world` or `alpine` is a Docker smoke check; it **does not prove** PostgreSQL, Kafka, or real application networking is ready.

### 4.3. Step 3 — Daemon Permissions and Resources

Check engine resources for your environment, for example:

```powershell
docker info --format '{{.OSType}}'
docker info --format '{{.ServerVersion}}'
docker system df
```

With Docker Desktop, check the VM's RAM/disk limits. PostgreSQL may run fine alone while a parallel suite with multiple brokers/databases runs out of RAM or disk. In CI, a runner might have CPU/memory limits or lack permission to call the Docker API even when `docker` is in `PATH`.

Do not wipe images, volumes, or containers machine-wide just to “clean up” before tests. Those resources may belong to other projects. Use Testcontainers lifecycle/cleanup and pipeline-level isolation; investigate allocated resources before increasing parallelism.

### 4.4. Step 4 — Required Images and Registry

If tests use PostgreSQL:

```powershell
docker pull postgres:16-alpine
```

A manual pull is **not mandatory** if Testcontainers can pull images automatically. It is useful for separating network/registry/auth errors from test code errors. In enterprise environments, registries may restrict images or require mirrors; ensure PostgreSQL, Kafka, and helper images used by your Testcontainers version are permitted.

For better test reproducibility, pin specific version tags or digests according to project policy; avoid relying on `latest`. A tag does not guarantee byte-for-byte immutability over time the way a digest does. Also verify that the image supports the runner's CPU architecture (e.g., x86_64 vs. ARM64).

### 4.5. Step 5 — Verify Connectivity from the Test JVM Itself

This is the most valuable step: run a JUnit smoke test so Testcontainers auto-discovers the daemon, creates PostgreSQL, waits for startup, and executes **real SQL**. If this test PASSES, you have much stronger evidence than `docker ps` or `docker run hello-world` succeeding.

## 5. JUnit 5 Smoke Test: Real PostgreSQL

### 5.1. Java Prerequisites

The example assumes the project has:

- JUnit Jupiter and engine to discover/run tests.
- Testcontainers for JUnit Jupiter and the PostgreSQL module at compatible versions.
- PostgreSQL JDBC driver on the test runtime classpath.
- A JDK compatible with the project's library versions.
- An available Docker Engine and `postgres:16-alpine` image.

No Spring context is needed for this smoke test. That way, if the test cannot start the container, you can isolate the issue to Java dependencies/Docker before inspecting Spring configuration or business logic.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PostgreSqlContainerReadinessIT {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void postgresAcceptsJdbcQueryFromTestJvm() throws Exception {
        assertTrue(postgres.isRunning());

        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             PreparedStatement statement =
                    connection.prepareStatement("select 1");
             ResultSet result = statement.executeQuery()) {
            assertTrue(result.next());
            assertEquals(1, result.getInt(1));
        }
    }
}
```

**What this test verifies:**

1. Testcontainers locates the Docker runtime and has permission to operate it.
2. The PostgreSQL image is pulled/used and the container starts.
3. The startup wait strategy completes, and the JDBC URL/host/mapped port provided by Testcontainers works.
4. The test JVM executes `select 1` over a real JDBC connection.

**What this test does not verify:** application migrations, JPA mappings, APIs, business transactions, Kafka, or the outcome of an order flow. Those verifications belong to subsequent integration tests.

Do not hardcode default port `5432` in test JDBC URLs. Testcontainers may map the container port to a **dynamically assigned host port**. Always use `getJdbcUrl()`, or `getHost()` plus `getMappedPort(5432)` when a protocol lacks a specialized accessor.

### 5.2. Interpreting Smoke Test Failures

| Where the smoke test fails | First suspect | Next action |
|---|---|---|
| No Docker environment detected | Docker daemon, socket, permissions, `DOCKER_HOST` variable | Run `docker version` and `docker info` under the same user/process |
| Unable to pull image | Registry, DNS, proxy, authentication, image architecture | Try `docker pull`, check image allowlist |
| Container starts then exits | Config/image, memory, process startup | Read container logs in Testcontainers output |
| Container stays running but startup times out | Readiness/healthcheck, CPU/RAM, or internal dependency | Inspect logs, resources, wait strategy |
| JDBC connection refused/timeout | Docker host mapping, networking, remote daemon | Use Testcontainers-provided JDBC URL, trace path from JVM |
| JDBC `select 1` fails | Driver, credentials, database readiness | Check dependencies and PostgreSQL logs |

Do not fix a `connection refused` error with `Thread.sleep(10000)` and hope. Readiness must be based on real service signals (e.g., JDBC connectivity), and startup timeouts should have reasonable bounds for CI load.

## 6. From Smoke Test to Spring TestContext

Once the Docker smoke test is stable, add application configuration. For example, Spring Boot 3.1+ supports `@ServiceConnection` to wire PostgreSQL into the test context as follows:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class IntegrationContainerConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
@Import(IntegrationContainerConfig.class)
class DataSourceIntegrationIT {
    @Autowired JdbcTemplate jdbc;

    @Test
    void springDataSourceUsesRunningPostgres() {
        Integer value = jdbc.queryForObject("select 1", Integer.class);
        assertThat(value).isEqualTo(1);
    }
}
```

These are **illustrative classes that must be placed in an appropriate Spring Boot project**; they require the `spring-boot-testcontainers` dependency and Spring JDBC, along with actual context configuration. `@ServiceConnection` allows Spring Boot to generate connection details from the container, avoiding manual copying of URL, port, username, and password.

Choose an appropriate lifecycle management approach:

- `@Container` with the JUnit extension manages containers at class/method scope depending on the field; convenient for smoke tests and standalone tests.
- `@Bean @ServiceConnection` in `@TestConfiguration` lets Spring manage the container alongside the application context; useful when Spring TestContext caches and reuses the DataSource.
- If manually managing a long-lived static container, ensure the daemon, host port, and container lifecycle remain valid while the context is reused.

Do not confuse **context reuse** with **database isolation**. Two tests sharing a PostgreSQL container can still pollute each other's data; use separate fixtures, unique keys, ownership-based cleanup, or isolated schemas/containers when needed.

## 7. Preflight in CI: Same Assumptions, Same Results

### 7.1. The Runner Must Provide the Docker API to the Test Process

There are three common setups:

| Runner setup | Advantages | Conditions to verify |
|---|---|---|
| Tests run directly on a Linux VM with Docker Engine | Relatively simple, mapped ports usually easy to reach | Engine running, user has permissions, registry reachable |
| Tests run inside a build container with host Docker socket | Can use the host's runtime | Socket mounted properly, test container can reach host mapped ports, security policy allows it |
| Tests use a sidecar/remote Docker daemon (DinD or remote API) | Isolates daemon per job | `DOCKER_HOST`/TLS/hostname correct, service ready, network from test process to mapped ports works |

With Docker-in-Docker or a mounted host socket, `localhost` inside the **build container** is not necessarily the host of sibling containers. This is a common root cause when Docker CLI can start PostgreSQL but the JVM cannot connect to the mapped port. Verify with a smoke test from the **exact container running JUnit**; configure `TESTCONTAINERS_HOST_OVERRIDE` only after understanding the network topology.

Exposing the Docker socket to a job grants broad privileges over the Docker host. For pipelines executing untrusted code, use isolated runners and proper access policies; do not open an unauthenticated TCP Docker API to fix Testcontainers errors.

### 7.2. Check Sequence in the Pipeline

A CI-provider-agnostic sequence:

```mermaid
flowchart TD
    A[Runner starts] --> B{Docker API reachable?}
    B -->|No| BF[FAIL: infrastructure error]
    B -->|Yes| C{Can launch Linux container?}
    C -->|No| CF[FAIL: permissions / platform / image]
    C -->|Yes| D{Testcontainers PostgreSQL smoke PASS?}
    D -->|No| DF[FAIL: image / readiness / mapped port]
    D -->|Yes| E[Run integration tests with fixtures]
    E --> F{Business assertions PASS?}
    F -->|No| FF[FAIL: integration behavior]
    F -->|Yes| G[PASS: verified suite]
```

Example preflight commands on a **Linux runner preconfigured with Docker**:

```bash
docker version
docker info
docker run --rm alpine:3.20 uname -s

# Then run the JUnit smoke test and integration suite
# using the Maven/Gradle task actually configured by the project.
```

Do not assume an `integrationTest` task exists in every project. With Maven Surefire/Failsafe or Gradle, verify test discovery and execution tasks so `*IT` tests are not **compiled successfully yet silently skipped**. The lines above illustrate check ordering, not a complete CI configuration.

If CI permanently lacks Docker (for instance, certain sandboxed environments or locked-down runners), do not silently treat skipping all integration tests as PASS. Switch to a runner with container support or separate a mandatory integration job with an explicit status; unit tests can still run in environments without Docker.

### 7.3. Reproducibility and Execution Cost

To reduce flaky tests and unnecessary restarts:

1. Use pinned image tags/digests appropriately, controlling PostgreSQL/Kafka and Testcontainers library versions.
2. Only start containers belonging to the test's scope; avoid pulling Kafka into all repository tests.
3. Use service-appropriate wait strategies and bounded timeouts; avoid guessing sleep durations in seconds.
4. Limit parallelism according to runner resources; multiple concurrent PostgreSQL/Kafka instances can cause OOM.
5. Leverage cached Spring TestContext where beneficial, while still isolating data using fixtures, unique keys, transactions, and proper cleanup.
6. Ensure jobs preserve logs/diagnostics on failure, avoiding self-deletion of evidence before analysis.

## 8. Common Docker and Testcontainers Errors

### 8.1. `Could not find a valid Docker environment`

**Meaning:** Testcontainers could not locate or access a suitable Docker daemon from the JVM.

**Check in order:**

1. Does `docker version` show a Server section from the exact same terminal/user?
2. Is Docker Desktop/Engine running? Are context and `DOCKER_HOST` pointing to the wrong endpoint?
3. Do the IDE, Gradle daemon, and runner container share the same environment and permissions as the working terminal?
4. Is the Linux socket or Windows named pipe accessible?
5. If Docker runs on a remote host, are TLS and network routing configured properly?

Do not start by disabling the resource reaper or setting infinite startup timeouts; those actions cannot fix a missing daemon.

### 8.2. `Permission denied` on Docker Socket

On Linux, the user executing JUnit may not belong to a group authorized to use the Docker API. Remedies depend on system policy: grant access to the proper user/runner, configure rootless Docker, or switch runners; membership in the `docker` group grants privileges equivalent to managing the daemon and should be weighed carefully. Avoid `chmod 777 /var/run/docker.sock`.

On Windows, verify Docker Desktop permissions, context, Linux container mode, and differences across PowerShell/WSL/IDE.

### 8.3. `ImagePullBackOff`, Unauthorized, or Pull Timeout

Testcontainers may pull images from a registry and be blocked by proxy, DNS, authentication, or rate limits. Running `docker pull <image:tag>` with the same runtime helps isolate the problem quickly. In corporate networks, establish clear image mirrors/allowlists; pre-pulling images in CI can help, though it does not replace registry access policies.

### 8.4. Container Started but Tests Cannot Connect

Commonly caused by using `localhost:5432` instead of the mapped port, incorrect networking when tests run inside a container, or an unready database. Retrieve endpoints from Testcontainers:

```java
String url = postgres.getJdbcUrl();
String host = postgres.getHost();
int hostPort = postgres.getMappedPort(5432);
```

These values are meaningful once the container has started. All tests should avoid fixed host ports; two parallel jobs can both use container port `5432` mapped to distinct host ports.

### 8.5. Resource Reaper (Ryuk) Fails to Start

Testcontainers Java versions typically use a helper container to clean up resources if the JVM terminates abnormally. Some daemons/CI environments restrict socket mounts, privileged operations, or required communication, causing the resource reaper to fail at startup.

Read the specific cause in the logs and inspect the Docker API, socket permissions, networking, and runtime policies. Do not set `TESTCONTAINERS_RYUK_DISABLED=true` as a default workaround: disabling the resource reaper can leave containers, networks, or volumes behind after failed jobs. If organizational constraints genuinely require disabling it, establish an alternative cleanup mechanism and explicitly acknowledge the limitation.

### 8.6. Transaction, Fixture, or Parallelism Bugs Mistaken for Docker Errors

If `PostgreSqlContainerReadinessIT` PASSES while `OrderApiIT` fails with duplicate keys, stale data, or wrong state, the cause most likely lies in fixtures, migrations, transactions, or business logic. Do not restart Docker to mask the bug:

- Give each test its own request keys/IDs and construct independent Givens.
- Query by test-owned data rather than asserting `count(*)` across a shared table.
- Clean up data by ownership; never `TRUNCATE` tables used in parallel.
- Verify exact commit/rollback timing; `@Transactional` on a test can roll back test operations, but will not automatically roll back side effects in other threads/processes.
- For Kafka, use unique event/correlation IDs and a wait deadline; read messages at the right offset and verify the **final side effect** when that is the goal.

## 9. Stratifying Evidence to Know What Is Being Verified

| Verification level | Sufficient evidence to PASS | Must not be inferred |
|---|---|---|
| **CLI** | `docker --version` returns output | That the daemon is running |
| **Daemon** | `docker info` shows Server | That the target container can start |
| **Container** | `docker run --rm ...` PASSES | That PostgreSQL or Kafka is ready |
| **Testcontainers smoke** | JUnit starts PostgreSQL, `select 1` PASSES | That migrations/business APIs are correct |
| **Spring integration** | DataSource uses real PostgreSQL, query/migration PASSES | That API transactions or messaging are correct |
| **API → DB integration** | Request and state committed properly | That downstream messages were processed |
| **Messaging integration** | Producer/broker/consumer exchange properly, side effects verified in scope | That the entire E2E experience succeeded |

**Test conclusions must match evidence boundaries.** A Docker preflight test is a prerequisite for running reliable integration tests; it is not substitute evidence for business requirements.

## 10. Practical Exercises

### Exercise 1 — Diagnose by Signal

Given the following scenarios, identify the failing layer and the next verification step:

| Scenario | Reference answer |
|---|---|
| `docker --version` succeeds, but `docker info` reports cannot connect | CLI is present; daemon/context/permissions not met; check Docker Desktop/Engine and endpoint |
| `docker run hello-world` PASSES, but `postgres:16-alpine` pull times out | Specific registry/image or network issue; test `docker pull postgres:16-alpine` |
| PostgreSQL container running, but JDBC to `localhost:5432` refused | Use Testcontainers-provided JDBC URL/mapped port; check host topology |
| Smoke test `select 1` PASSES, application migration fails | Docker works; investigate Flyway/Liquibase, schema, or DB version |
| Test passes alone, fails with duplicate key when run in parallel | Fixtures share keys, cleanup/transactions or test state leaking |
| Kafka consumer receives message, but payment is not recorded | Broker delivery does not guarantee consumer side effect; inspect handler/DB/transaction |

### Exercise 2 — Design CI Preflight

Suppose a Spring Boot project has three groups: pure unit tests, repository integration tests with PostgreSQL, and messaging integration tests with Kafka + PostgreSQL. Propose a pipeline such that:

1. Unit tests do not require Docker.
2. The integration job fails fast if the daemon is unreachable.
3. The PostgreSQL smoke test PASSES before running repository integration tests.
4. Kafka starts only in broker tests, with appropriate image and timeout settings.
5. Parallel tests share no business data; CI preserves logs with correlation IDs on failure.

**Hint:** Separate jobs or test tasks along dependency boundaries, pin images, add `docker info` and the smoke test, keep SQL fixtures keyed individually; configure test discovery properly and require integration jobs to PASS before merge per project policy.

## 11. Checklist Before Running Integration Tests with Testcontainers

- [ ] JDK, JUnit Jupiter, JDBC driver, and Testcontainers modules match the project.
- [ ] Docker daemon is running; CLI and JVM in the same environment can access the Docker API.
- [ ] Runner/IDE/user has permission to create containers; Windows hosts can run Linux containers when images require them.
- [ ] PostgreSQL/Kafka and helper images can be pulled, CPU architecture matches, and registry access is allowed.
- [ ] RAM, disk, CPU, and parallelism fit the expected containers.
- [ ] Code uses `getJdbcUrl()`, `getHost()`, `getMappedPort()`, or connection details; no hardcoded host ports.
- [ ] JUnit smoke test starts the container and executes a real operation (e.g., `select 1`) and PASSES.
- [ ] Spring TestContext and container lifecycles are properly coordinated; migrations run under the test profile.
- [ ] Fixtures and transactions are independent; cleanup does not affect parallel tests.
- [ ] Brokers/HTTP stubs start only when needed by test scope; async checks use correlation IDs and bounded timeouts.
- [ ] CI clearly distinguishes daemon/image/readiness failures from business assertion failures; mandatory tests are never silently skipped.

## 12. Summary

Before using Testcontainers to verify APIs, services, databases, or messaging, confirm that the **Docker daemon is reachable from the process running JUnit**, with permission to launch Linux containers, sufficient resources, and image-pulling capability. Execute preflight checks in order—from `docker version`, `docker info`, and `docker run` through a JUnit smoke test running a real PostgreSQL query. Only then expand to Spring TestContext, fixtures, transactions, and business assertions. This layered approach speeds up environment diagnostics, avoids masking data bugs, and keeps the integration test suite stable and meaningful in CI.
