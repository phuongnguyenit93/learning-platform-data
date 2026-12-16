# Reading Logs, Diagnosing Startup Failures, and Preserving Evidence

## 1. Goal: Turn a Testcontainers Startup Failure into Investigable Evidence

In the **Testcontainers** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we use JUnit, Spring TestContext, and Testcontainers to test real interactions between APIs, services, databases, messaging, and external dependencies. An integration test needing real PostgreSQL, Kafka, or Redis typically must wait for containers to become ready before running assertions. When preparation fails, CI reports might display only “container could not be started” or “timed out waiting for container port to open”.

Those messages indicate **startup did not finish**, yet do not pinpoint the root cause. The Docker daemon might be unreachable; image pulling might have failed; the container process might have exited immediately; the port might be open while the service is unready; or the container might be healthy while the Spring application failed to connect.

This lesson focuses on three skills:

1. **Reading the right signals:** determining whether a failure belongs to Docker, the container process, the readiness wait mechanism, Spring context, or test behavior.
2. **Collecting logs and environment context in time:** capturing stdout/stderr, exception chains, images, container IDs, timestamps, and relevant configuration.
3. **Preserving reproducible evidence:** saving diagnostic artifacts in CI upon failure without exposing passwords, tokens, or sensitive data.

A failing test due to a container not starting **does not prove** business logic is broken. Conversely, setting a huge timeout so the test turns green **does not prove** the root cause was fixed.

## 2. Understanding the Execution Phases of a Run

Testcontainers executes across multiple stages. Naming the failing stage narrows the investigation area:

```mermaid
flowchart TD
    A["JUnit starts test"] --> B["Discover available Docker environment"]
    B --> C["Resolve/pull image"]
    C --> D["Create and start container"]
    D --> E["Container process running"]
    E --> F["Wait strategy confirms readiness"]
    F --> G["Spring TestContext creates datasource/client"]
    G --> H["Fixtures/migrations and test execution"]
    H --> I["Assertions and cleanup"]
    B -. failure .-> X["Host/Docker logs"]
    C -. failure .-> X
    D -. failure .-> Y["Docker state + startup exception"]
    E -. failure .-> Y
    F -. failure .-> Z["Container logs + wait strategy"]
    G -. failure .-> Q["Spring/application logs + dependency logs"]
    H -. failure .-> Q
```

| Phase | Observable signs | Priority evidence sources |
| --- | --- | --- |
| Docker discovery | “Could not find a valid Docker environment”, socket/daemon errors | JVM exception chain, Docker daemon/host status, access permissions. |
| Pull/resolve image | Missing tag, registry timeout/401, TLS, or rate limit | Image pull error, image name/tag/digest, network and registry. |
| Create/start container | Docker errors on ports, mounts, permissions, architecture, startup command | Container inspect/state if ID exists, Docker error, stderr if process started. |
| Process startup | Container exits early, restarts repeatedly, non-zero exit code | Container stdout/stderr, exit code, entrypoint/env/volumes. |
| Readiness | Process stays running yet wait strategy times out | Timestamped logs, wait condition, port/endpoint/healthcheck, host resources. |
| Spring context | Container is ready, yet beans/datasource/clients fail to initialize | Spring stack trace, resolved properties, migrations, and container logs. |
| Test execution | Test runs yet assertions fail or async checks time out | Request/response, correlation IDs, DB/event state, and application logs. |

In practice, one test failure can involve multiple layers. For example, Kafka is running yet advertised listeners return an unreachable address: the error may surface in the **Spring client** even though the container and bootstrap port were ready. Follow the causal chain instead of guessing from the final error line alone.

## 3. Which Logs Answer Which Questions?

“Check the logs” is too vague. A good investigation pairs the right log type with the right question.

| Source | What information does it hold? | When is it useful? |
| --- | --- | --- |
| **Build/JUnit console** | Test names, stack traces, exception chains, library versions, test outcomes | Start every diagnosis here to identify phase and failure timestamp. |
| **Testcontainers logs** | Docker discovery, image pulls, create/start, wait/timeouts, retries | When failures happen before test body runs or during setup. |
| **Container stdout/stderr** | In-container app logs: PostgreSQL, Kafka, Redis, HTTP services | Once the container is created or the process has started. |
| **Docker inspect/state** | Container ID, image ID, exit code, status, health status, networks, port mappings | Distinguishes exited containers from running-but-unready ones. |
| **Spring application logs** | Datasource URL, context startup, migration failures, bean creation, client connections | When containers are ready yet Spring or the use case fails. |
| **Network/CI host diagnostics** | Docker daemon health, memory/disk, DNS, registry access, CPU architecture | When many containers fail together or only CI is affected. |
| **Actual data** | Schema migrations, DB rows, events, cache keys, HTTP responses | Once past startup and verifying business contracts. |

**Container logs are not Docker daemon logs.** If the image was never pulled or Docker never created the container, calling `getLogs()` may return nothing. In that case, Testcontainers' stack trace and Docker/registry messages are the primary sources.

### 3.1. Read the Exception Chain from the Root

Abbreviated log example:

```text
org.testcontainers.containers.ContainerLaunchException:
  Container startup failed for image example/service:1.0
Caused by: org.rnorth.ducttape.RetryCountExceededException:
  Retry limit hit with exception
Caused by: org.testcontainers.containers.ContainerLaunchException:
  Timed out waiting for container port to open
```

The top line describes the **symptom** (“startup failed”). Deeper lines pinpoint the category: **the wait condition was not satisfied before timeout**. You still need to check whether the container is running, whether “ready” logs appeared, whether mapped ports match, and whether the host is overloaded.

If the root exception is “image not found”, tweaking wait strategies will never fix it. If the stack trace shows `BeanCreationException` from a Flyway migration, focus on datasource/schema rather than blaming Docker by default.

### 3.2. Build a Timeline Instead of Reading Only the Last 10 Lines

Example:

```text
10:15:02.101  JUnit starts CreateOrderIT
10:15:03.020  Testcontainers creates postgres:16-alpine
10:15:03.870  PostgreSQL starts process
10:15:05.140  PostgreSQL log: ready to accept connections
10:15:05.410  Spring creates datasource to mapped port
10:15:05.680  Flyway: migration V12 failed (constraint)
10:15:05.730  Spring context startup aborted
```

In this case, the container **started successfully**. The failure occurred during schema migration, not PostgreSQL startup. Truncating logs at “Spring context failed” loses the most actionable root cause.

When multiple systems log concurrently, align clocks, timezones, and correlation IDs; determine event order from actual timestamps rather than guessing from interleaved console output.

## 4. Capturing Logs Right from Container Creation

In Testcontainers Java, two common mechanisms are:

- **`withLogConsumer(...)`:** registers a consumer **before the container starts** to forward stdout/stderr frames into a logger or custom collector. Ideal for observing logs throughout startup.
- **`getLogs()`:** grabs a snapshot of container logs when container info is available. Ideal for capturing evidence on exceptions/test failures; must handle cases where Docker failed to create the container or logs are inaccessible.

Do not rely solely on calling `followOutput(...)` after the container starts when investigating **startup failures**: early signals may already be missed. Across most versions, `withLogConsumer(...)` is the convenient way to attach a logger prior to startup.

### 4.1. JUnit 5 Example: Streaming Logs and Snapshotting on Error

This example uses `nginx:1.27-alpine` to focus on start/log/readiness mechanics; it is an **illustrative image** whose tag should be verified and pinned per project standards before real use. The snippet depends on no specific business app. We intentionally **manage the container lifecycle manually** to catch exceptions at `start()`, rather than using `@Container` (which normally starts inside the JUnit extension before test methods).

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.RegisterExtension;
import org.junit.jupiter.api.extension.TestWatcher;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.output.Slf4jLogConsumer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Arrays;

import static org.assertj.core.api.Assertions.assertThat;

class DependencyStartupIT {

    private static final Logger LOG =
            LoggerFactory.getLogger(DependencyStartupIT.class);

    private static final GenericContainer<?> WEB =
            new GenericContainer<>(DockerImageName.parse("nginx:1.27-alpine"))
                    .withExposedPorts(80)
                    .waitingFor(
                            Wait.forHttp("/")
                                    .forPort(80)
                                    .forStatusCode(200)
                    )
                    .withStartupTimeout(Duration.ofSeconds(90))
                    .withLogConsumer(
                            new Slf4jLogConsumer(LOG).withPrefix("nginx")
                    );

    @RegisterExtension
    static final TestWatcher ON_TEST_FAILURE = new TestWatcher() {
        @Override
        public void testFailed(ExtensionContext context, Throwable cause) {
            LOG.error("Test failed: {}", context.getDisplayName(), cause);
            snapshotLogs("test assertion failed");
        }
    };

    @BeforeAll
    static void startDependency() {
        try {
            WEB.start();
        } catch (RuntimeException startupFailure) {
            LOG.error("Dependency startup failed", startupFailure);
            snapshotLogs("container startup failed");
            try {
                WEB.stop();
            } catch (RuntimeException cleanupFailure) {
                startupFailure.addSuppressed(cleanupFailure);
            }
            // Preserve the original root cause so CI reports the real error.
            throw startupFailure;
        }
    }

    @AfterAll
    static void stopDependency() {
        if (WEB.isRunning()) {
            WEB.stop();
        }
    }

    @Test
    void respondsToReadinessEndpoint() throws Exception {
        String url = "http://" + WEB.getHost() + ":"
                + WEB.getMappedPort(80) + "/";

        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
        HttpResponse<Void> response = HttpClient.newHttpClient()
                .send(request, HttpResponse.BodyHandlers.discarding());

        assertThat(response.statusCode()).isEqualTo(200);
    }

    private static void snapshotLogs(String reason) {
        try {
            // May fail if Docker never created the container.
            String snapshot = WEB.getLogs();
            LOG.error("Container evidence [{}], last 100 lines:\n{}",
                    reason, lastLines(snapshot, 100));
        } catch (RuntimeException unavailable) {
            LOG.warn("Container logs unavailable: {}", reason, unavailable);
        }
    }

    private static String lastLines(String value, int limit) {
        String[] lines = value.split("\\R");
        return String.join("\n", Arrays.copyOfRange(
                lines,
                Math.max(0, lines.length - limit),
                lines.length
        ));
    }
}
```

**Prerequisites:** requires a JDK supporting `java.net.http` (Java 11+), JUnit Jupiter, AssertJ, SLF4J, Testcontainers, and working Docker. This template uses standard Testcontainers Java APIs; align imports and versions with your project. The test only proves container startup, HTTP readiness wait, and calling the endpoint; it does not test your system's application logic.

Key points of this pattern:

1. `withLogConsumer` is configured **before** `start()`, ensuring logs emitted as soon as the service launches flow to SLF4J.
2. `snapshotLogs` is a **best-effort extra log capture**; failures fetching logs are logged separately without masking the startup exception.
3. When `start()` throws, the test **rethrows the original failure**. Catching it to log and returning normally creates a false-green CI build.
4. `TestWatcher` snapshots logs when **test methods** fail; failures in `@BeforeAll` are caught by the dedicated `try/catch` because per-test watchers do not cover all lifecycle errors.
5. The container is managed manually here: **do not also add `@Container`/`@Testcontainers`** to the same instance, avoiding two lifecycles fighting over one container.

**Security note:** the sample logs snapshots directly to teach the diagnostic mechanism. In real environments, logs may contain passwords, tokens, URLs with credentials, user payloads, or config secrets. Restrict trusted log sources, redact sensitive values before printing/storing/sharing, and set proper artifact permissions. Truncating to 100 lines is **not** a redaction mechanism.

### 4.2. What About Automatic `@Container` Management?

With the JUnit extension:

```java
@Testcontainers
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withLogConsumer(
                            new Slf4jLogConsumer(
                                    LoggerFactory.getLogger("it.postgres")
                            )
                    );
}
```

The Testcontainers extension controls start/stop while `withLogConsumer` is already registered at field initialization. **Advantage:** concise, suitable for most integration tests. **Limitation:** if startup fails before the test body, `@Test` or `@AfterEach` is not a reliable place to capture snapshots. When guaranteed evidence capture on setup errors is required, configure a log consumer before start and attach lifecycle error handling at the harness/class level, or manage `start()` manually as in the previous example.

Do not mix `@Container` with manual `start()`/`stop()` calls on the same instance without understanding exact lifecycle interactions; doing so obscures when the container starts and stops.

## 5. Choosing Wait Strategies: “Container Running” Differs from “Service Ready”

A container can enter the **running** state as soon as the process spawns, yet the database may not accept connections, the broker may not accept requests, or the HTTP service may not have finished migrations. **Startup checks** verify the process is running; **wait strategies** define when the service is ready for test usage.

| Mechanism | Passing condition | When appropriate | Caution points |
| --- | --- | --- | --- |
| `Wait.forListeningPort()` | Exposed container port accepts connections | Simple port-based services | Open socket does not prove DB/schema/API is ready. |
| `Wait.forHttp("/health/ready")` | HTTP endpoint returns expected status | HTTP dependencies with reliable readiness endpoints | Match container port, path, status, and HTTP/HTTPS protocol. |
| `Wait.forLogMessage(regex, count)` | Logs match regex enough times | Services emitting stable ready signals in logs | Log text changes across versions; bad regex causes false timeouts. |
| `Wait.forHealthcheck()` | Docker healthcheck reports healthy | Images with HEALTHCHECK reflecting readiness | Depends on the image's healthcheck definition. |
| Dedicated module wait strategy | Built-in logic of that container class | PostgreSQL, Kafka, or services with dedicated containers | Avoid overriding specialized checks without knowing consequences. |

Example with a custom HTTP dependency:

```java
GenericContainer<?> dependency = new GenericContainer<>(
        DockerImageName.parse("my-registry/order-simulator:1.4.2"))
        .withExposedPorts(8080)
        .waitingFor(
                Wait.forHttp("/actuator/health/readiness")
                        .forPort(8080)
                        .forStatusCode(200)
        )
        .withStartupTimeout(Duration.ofSeconds(90));
```

`my-registry/order-simulator:1.4.2` is only an **illustrative image name**, not guaranteed to exist. For real services, readiness paths and ports must follow that image's contract.

When using `Wait.forLogMessage`:

```java
.waitingFor(
        Wait.forLogMessage(".*Service ready to accept requests.*\\n", 1)
)
```

The regex must match **the exact log format emitted by the container**. If the service changes log wording in a new version, tests may time out even though the service works. Do not assume the application is broken without verifying readiness via an independent channel.

### 5.1. Timeouts Are Measurements, Not a Cure for Every Failure

On timeout, ask:

1. **Is there progress?** Do logs show schema initialization advancing, or is the process stuck?
2. **Is the wait condition valid?** Right HTTP path, right port, right DNS/localhost, does that log pattern still exist?
3. **Is CI slower than local?** Do CPU, RAM, I/O, image pulls, or fixture size increase startup duration?
4. **Is a configuration error permanently blocking readiness?** Missing env var, DB connection failure, permission error?
5. **Would raising the timeout yield better signal?** If no progress is occurring, raising timeouts only makes failures take longer.

Only increase `withStartupTimeout(...)` once you know the service is **initializing normally yet slower than the current budget**. Pick timeouts aligned with measured startup times and CI limits; never add `Thread.sleep(30000)` “just to be safe”.

## 6. Typical Failures with PostgreSQL, Kafka, Redis, and HTTP

### 6.1. PostgreSQL: Container Running Yet Spring Cannot Connect

Symptom:

```text
org.springframework.jdbc.CannotGetJdbcConnectionException
Caused by: java.net.ConnectException: Connection refused
```

Check:

- Did the `POSTGRES` container start and pass readiness?
- Is `spring.datasource.url` taken from `postgres.getJdbcUrl()`, or still pointing to fixed `localhost:5432`?
- Which port did Docker map to the host? Use `getMappedPort` or `PostgreSQLContainer`'s URL accessor.
- Is another Spring TestContext profile or property source overriding the datasource?
- If connection succeeded and SQL failed, are migrations/schemas/constraints valid?

`Connection refused` alone does not prove the database process crashed; often it simply means **pointing to the wrong host/port**. With Spring TestContext, a standard config pattern is:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

This snippet assumes `postgres` is a declared `PostgreSQLContainer<?>`. Never print passwords into diagnostic logs, even for test-only accounts.

If PostgreSQL already logged `ready to accept connections` yet Spring reports Flyway migration failed, **shift investigation to schema/migrations**. Increasing container startup timeout will not fix invalid SQL.

### 6.2. Kafka: Bootstrap Connects Yet Metadata Points to Unreachable Address

Kafka is especially sensitive to **advertised listeners**. You may see:

```text
Connection to node -1 (...) could not be established
Bootstrap broker ... disconnected
TimeoutException: Topic ... not present in metadata
```

These symptoms do not point to a single cause; check broker startup, listeners/advertised addresses, Docker-to-host networking, ACLs, topic creation, and client config in order. With a dedicated Kafka container, fetch the bootstrap URL from `getBootstrapServers()` and wire Spring via `spring.kafka.bootstrap-servers`:

```java
registry.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
);
```

This snippet assumes `kafka` matches your Testcontainers module. Never hardcode `localhost:9092` or guess bootstrap servers from container ports when Testcontainers supplies a standard accessor; mapped ports and advertised listeners can vary on every run.

If Kafka is ready yet tests wait forever for a consumer event, check **topic, group ID, serializer/schema, offsets, keys, and consumer state**. That is usually an execution/integration contract bug, not container startup.

### 6.3. Redis: Port Open Yet Client or Data Path Fails

With Redis:

```text
RedisConnectionFailureException
NOAUTH Authentication required.
ERR unknown command ...
```

`NOAUTH` indicates authentication config; `unknown command` points to server version or unsupported commands; connection failure suggests DNS, mapped port, or a dead Redis process.

Check `spring.data.redis.host`, `spring.data.redis.port` (or the properties matching your Spring version), Redis image/version, and Lettuce/Jedis client setup. If sharing a cache namespace, reading stale data may be a fixture bug **unrelated to container readiness**.

### 6.4. HTTP Service: Readiness Returns 200 Yet Business API Fails

A service can return HTTP `200` on `/health/ready` while `/v1/payments` returns `401`, `404`, or `500`. Wait strategies verify only the **defined readiness condition**, not every business contract.

When HTTP tests fail after readiness succeeds, capture request method/path, redacted headers, response status/body, latency, and application logs. Never use a single “container healthy” line to claim a dependent service works properly.

## 7. Ordered Diagnostic Workflow When CI Fails

A general-purpose troubleshooting workflow:

### Step 1 — Identify the Run and Failing Phase

Record test class/method, commit, job ID, timestamp, image, and profile. Read the full exception chain from JUnit/build output. Ask “did the test body even start?” and “did the container get an ID?” This separates setup errors from business scenario assertions.

### Step 2 — Collect Logs Before Resources Are Deleted

Capture Testcontainers/JVM console output and container stdout/stderr. If a container ID exists and the environment is still alive, inspect via Docker CLI:

```powershell
# Fetch timestamped logs; replace ID with that run's container ID.
docker logs --timestamps <container-id>

# Container status and exit code.
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' <container-id>

# Host-mapped ports.
docker port <container-id>
```

These commands are **investigative instructions**, runnable only with access to the relevant Docker host. If Testcontainers already deleted the container after failure, `docker inspect` will find nothing; attaching log consumers prior to start and saving artifacts early is therefore essential.

### Step 3 — Read Logs Chronologically

Locate the **first causally relevant error message**: permission denied, missing environment variable, database recovery failed, bind port error, invalid configuration, or connection timeout. Trailing lines like “retrying” or “startup failed” are usually downstream consequences.

### Step 4 — Cross-Check Against Readiness

If the process ran, inspect the exact `Wait.forHttp`, `Wait.forLogMessage`, listening port, or healthcheck condition. Separate “not ready yet” from “ready yet Spring used the wrong URL”. For specialized containers, check whether overriding the default wait strategy weakened verification.

### Step 5 — Inspect Resolved Configuration

Compare:

| Value | Expected source | Easy-to-spot mistake |
| --- | --- | --- |
| Image name/tag/digest | Pinned test config | CI pulled a different image than local, or tag does not exist. |
| Database JDBC URL | `postgres.getJdbcUrl()` | Fixed port used, or wrong datasource profile active. |
| Kafka bootstrap | `kafka.getBootstrapServers()` | Advertised listeners or network unreachable. |
| Redis host/port | `redis.getHost()` and `getMappedPort(6379)` | Confused Docker host with JVM host. |
| HTTP base URL | `container.getHost()` + mapped port | Health path right yet client calls wrong port. |
| Migration/schema | Migration version at commit | Schema differs from production or migration skipped. |

Never print tokens, passwords, or full connection URLs containing credentials. When logging connection values, keep only host/port and masked details.

### Step 6 — Reproduce Under Equivalent Conditions

Re-run **the same commit, same image digest/version, same profile, same migrations/fixtures**. If it fails only on CI, compare CPU/memory/architecture/networking/permissions and Docker daemon health. A single green rerun indicates flakiness, and is **not sufficient** to close the issue without identifying the triggering condition.

### Step 7 — Fix the Root Cause, Then Tighten the Signal

For example, if Spring used the wrong URL, fix property binding and keep the real connectivity assertion. If a wait strategy matched log text that changed across image versions, switch to a readiness endpoint or steadier signal. If CI lacks CPU, allocate adequate resources and keep a measured startup budget. Never add blanket retries/timeouts to every failure.

## 8. Preserving Evidence After the CI Job Ends

The best logs lose their value if trapped in a truncated console or deleted alongside the container right when tests finish. A minimal evidence bundle should include:

| Artifact | Contents to keep | Purpose |
| --- | --- | --- |
| `test-results.xml` or JUnit report | Test names, statuses, stack traces, durations | Locate failing tests and determine phase. |
| `build-console.log` | Testcontainers, Docker/registry errors, Spring context exceptions | Captures failures before containers are created. |
| `containers/<name>.log` | Timestamped stdout/stderr if available; bounded size | Read container process and readiness errors. |
| `environment.txt` | App commit, CI job ID, OS/arch, Docker/Testcontainers versions, image tag/digest, profile | Reproduce exact failure conditions. |
| `timeline.txt` | Start/pull/ready/Spring context/failure timestamps, correlation IDs | Correlate multiple log streams. |
| `diagnostics.txt` | Container state/exit code, port mappings, wait condition, resource snapshot if available | Distinguish process exit from bad waits or resource exhaustion. |

Depending on your environment, upload a `build/test-evidence/` directory as a pipeline artifact. **Illustrative** GitHub Actions example:

```yaml
- name: Upload integration-test evidence
  if: failure()
  uses: actions/upload-artifact@v4
  with:
    name: integration-test-evidence
    path: build/test-evidence/
    if-no-files-found: warn
    retention-days: 7
```

This step works only if **the test harness populated that evidence folder beforehand**; uploading itself does not collect logs from Docker. With Maven, directories typically sit under `target/`; with Gradle, under `build/`; exact paths are chosen by the project. Other CI systems provide equivalent artifact steps.

### 8.1. Protecting Secrets and Personal Data

Container logs can inadvertently capture:

- Database passwords/connection strings.
- HTTP `Authorization`, cookies, API tokens, or sensitive header fields.
- User payloads, emails, personal IDs, or messages containing business data.
- Environment variables, config files, or private keys.

**Never upload raw `docker inspect`, full environment dumps, or unredacted logs publicly.** Retain only fields required for diagnosis, apply verified redaction, restrict read permissions, and set retention expirations. Check `withLogConsumer` output too, since it can stream straight to the CI console **before** any artifact filtering runs.

When full stack traces are needed yet logs are huge, store full logs in an access-controlled artifact store and put a redacted summary in the report. Note any log truncation so investigators know the evidence was capped.

### 8.2. A Sample “Failure Dossier”

```text
Run ID:           ci-2026-12-12-142
Test:             CreateOrderIT.shouldPersistNewOrder
Application:      commit 8a2c... (example)
Java/Testcontainers: versions from resolved dependencies
Docker image:     postgres:16-alpine; digest from runtime image metadata
Spring profile:   integration-test
Failure stage:    Spring context / Flyway migration
Container state:  running; PostgreSQL readiness OK
Root cause:       migration V12 failed at SQL constraint creation
Evidence:         junit.xml, build-console.log, postgres.log, migration.log
Next action:      review migration V12 against supported schema
```

These values are **purely hypothetical**, not an actual CI run report. This format gives another engineer enough context to start investigating without asking “which image was it running?” or “did the container actually crash?”.

## 9. Distinguishing Startup Failures from Flaky Integration Tests

Not every failure occurring “before assertions” has the same root cause.

| Failure category | Characteristics | Priority handling |
| --- | --- | --- |
| **Deterministic startup error** | Always fails with same image/config: missing env, file, schema, permissions | Fix image/command/config/migration; never mask with retries. |
| **Readiness mismatch** | Process healthy yet Wait condition cannot succeed | Fix readiness path/port/log regex and timeout budget. |
| **Resource pressure** | Fails only on runners low on RAM/CPU/I/O; slow startup logs | Measure resources, resize runner or balance load and timeouts with evidence. |
| **Network/registry transient** | Occasional image pull timeout, DNS blip, rate limit | Inspect registry/network, cache images, bounded retry at the right layer. |
| **Fixture/order dependence** | Passes alone, fails in full suite | Isolate DB/cache/topics/keys, cleanup, and parallelism settings. |
| **Asynchronous assertion timeout** | Broker ready yet consumer data never appears | Wait conditionally with timeout, inspect event ID, consumer group, and logs. |

Adding `withStartupAttempts(3)` or rerunning tests can help with select transient infrastructure errors, yet **never replaces diagnosis**. Excessive retries hide deterministic bugs, lengthen pipelines, and distort suite reliability metrics. When retrying, preserve the **first failure**, log attempt counts, and record causes before allowing a pass.

### 9.1. When to Wait on a Condition Instead of Fixed Sleeps?

For asynchronous consumers after containers are ready:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject(
                "select count(*) from processed_events where event_id = ?",
                Integer.class,
                eventId
        );
        assertThat(count).isEqualTo(1);
    });
```

This illustrative snippet assumes Awaitility, `JdbcTemplate`, `processed_events` table, and `eventId` are configured. It waits for **business evidence** rather than `Thread.sleep(...)`. On timeout, preserve the event ID, message metadata, and consumer logs. Do not tweak the Kafka container's wait strategy when the failure actually happened post-startup inside the consumer.

## 10. Anti-Patterns That Make Startup Hard to Diagnose

1. **Catching and swallowing exceptions.** Tests report green even when containers fail to start; never swallow `ContainerLaunchException` or setup errors.
2. **Only raising timeouts.** If the image or readiness URL is wrong, waiting longer only slows down CI.
3. **Printing only the top line of stack traces.** Hides `Caused by` pointing to Docker, SQL migrations, networking, or the application.
4. **Attaching log consumers too late.** Registering after `start()` misses logs emitted right before the process exits.
5. **Assuming `container.isRunning()` equals ready.** Running does not guarantee ports, APIs, schemas, or broker metadata are ready.
6. **Hardcoding host/port.** `localhost:5432`/`localhost:9092` break when Testcontainers dynamically maps ports or runs on a remote Docker host.
7. **Overriding a specialized container's wait strategy unchecked.** Strips valuable default readiness checks from the specialized class.
8. **Dumping logs with secrets into public artifacts.** Evidence collection must pair with redaction and proper access controls.
9. **Relying on container reuse or leftover fixtures.** A green local run may simply come from prior state, proving nothing about clean-environment startup.
10. **Labeling every error “Testcontainers flaky”.** Require concrete evidence across image, Docker host, process, readiness, or application before classifying.

## 11. Scenario-Based Diagnostic Exercises

### Scenario A — Container Exits Before Ready

CI reports:

```text
Container startup failed
docker inspect: Status=exited, ExitCode=1
service.log: FATAL: missing mandatory configuration file
```

**Question:** should you increase the timeout? What evidence should be preserved?

**Hint:** No. This is a configuration error in the process; check image entrypoint, env/mounts/paths, and permissions. Save image/version, exit code, FATAL line, **redacted** config, and exception chain. After fixing config, re-run from a clean container.

### Scenario B — Nginx Responds 200 Yet Wait.forLogMessage Times Out

Container stays running and `curl` to the mapped port returns `200`. The test waits for `"Started application"` which never appears in the image's logs.

**Hint:** This is a **mismatched wait strategy**. Switch to an HTTP readiness check genuinely reflecting service health, or adjust the regex to stable logs. Never raise timeout waiting for a string that will never be logged.

### Scenario C — PostgreSQL Ready Yet Migration Fails

PostgreSQL logs “ready to accept connections”; afterward Spring reports `FlywayException: migration V13 failed`.

**Hint:** Container startup succeeded. Keep Spring/Flyway logs, migration ID, DB image, and relevant schema snapshot; inspect SQL and migration state. Do not blame Docker.

### Scenario D — Kafka Works Locally Yet Times Out on CI

Kafka started in a container, and the producer lost connection after bootstrap. CI uses a fixed `localhost:9092` bootstrap configuration.

**Hint:** Compare advertised listeners, host, and mapped port; use `getBootstrapServers()`. Keep broker logs, client exception chain, port mappings, and CI profile; re-run only after fixing the property to verify.

### Scenario E — Container Already Gone Before Running `docker logs`

Testcontainers deletes the container immediately on failure; the CI runner exits before anyone can inspect it.

**Hint:** Attach a log consumer before `start()`; catch setup failures via appropriate hooks/lifecycles; snapshot `getLogs()` while still reachable (best effort), and save JUnit/build output. Export redacted files as CI artifacts with explicit retention. There is no need to keep containers alive indefinitely just to investigate.

### Capstone Practice Exercise

Design an integration test with PostgreSQL Testcontainers and an auxiliary HTTP service. Assume startup fails randomly 1 out of 20 times in CI. Write an evidence collection plan covering: (1) JUnit logs and exception chain; (2) tags/digests of both images; (3) Docker container states and mapped ports; (4) timestamped PostgreSQL/HTTP logs; (5) duration from start to readiness; (6) redacted Spring datasource/base URL; (7) CPU/memory/runner metadata. Then classify failures into **Docker/image**, **process**, **readiness**, **Spring wiring**, or **test assertion** before proposing any retries or timeout increases.

## 12. Checklist When Receiving a Startup Failure Report

- [ ] Identified test class/method, CI job, commit, and failure timestamp.
- [ ] Read the complete exception chain, knowing whether failure happened before or after test body.
- [ ] Separated Docker discovery/image pull/create/start, readiness, Spring context, and assertions.
- [ ] Collected container stdout/stderr if the container was created and logs were reachable.
- [ ] Recorded image version/digest, container exit code/state, and port mappings where available.
- [ ] Verified the wait strategy matches the service version and right mapped port/endpoint.
- [ ] Inspected resolved datasource/bootstrap/base URLs rather than assuming defaults.
- [ ] Preserved application logs, migration logs, and correlation IDs for the run.
- [ ] Masked secrets/sensitive data, configured read permissions and artifact retention.
- [ ] Attempted reproduction under identical conditions and stated a testable root-cause hypothesis.
- [ ] If adding retries/timeouts, backed it with evidence of slow startup or transient errors and kept the initial failure.

## Conclusion

Effective Testcontainers diagnostics start by **identifying the exact failing phase**, then gathering the matching logs and environment context. A **running** container, a **ready** service, a **successfully initialized** Spring context, and **passing business assertions** represent four distinct levels of evidence. Using `withLogConsumer` for early observation, `getLogs()` for snapshots when reachable, wait strategies tied to real readiness signals, and CI artifacts with timestamps and correlation IDs makes failures reproducible and fixable based on facts. All evidence must be stored securely, with secrets redacted and paired with image/config/commit metadata so a technical failure never turns into a meaningless rerun.
