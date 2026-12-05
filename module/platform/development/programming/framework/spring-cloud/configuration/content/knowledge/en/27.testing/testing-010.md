# Keeping Tests Independent, Masking Secrets, and Cleaning Up Resources

Testing Spring Cloud Config often involves multiple components simultaneously: Config Server, a Git repository, Config Client, a message broker, Vault, or a mock service. If tests share repositories, network ports, credentials, or data across runs, results can depend on test execution order or the state of the runner's machine. Tests might pass on a developer's laptop yet fail in CI, or leave behind processes and data that corrupt subsequent runs.

A reliable test suite requires three principles: **isolating data and infrastructure**, **using dummy secrets and masking output**, and **cleaning up all test-created resources**. With Spring Cloud Config, this is especially critical because configuration is loaded early during startup and may contain credentials. This lesson explains how to build isolated fixtures per test, allocate dynamic ports, manage container and mock server lifecycles, and prevent secrets from appearing in Git fixtures, logs, or test reports.

## 1. Learning Objectives

After this lesson, you will be able to:

- Design tests independent of execution order and external environment state.
- Create temporary Git repositories, commits, and configuration files isolated per test or test class.
- Use `@TempDir`, random ports, and `@DynamicPropertySource` to avoid resource conflicts.
- Start Config Server, Config Client, mock servers, or Testcontainers with explicit lifecycles.
- Distinguish unit tests, slice tests, and integration tests to choose the right infrastructure level.
- Use dummy secrets instead of production credentials in tests.
- Prevent secret leaks across logs, assertion messages, test reports, HTTP traces, and Actuator.
- Clean up repositories, containers, files, processes, listeners, and contexts after tests finish.
- Handle parallel tests, timeouts, and mid-test failures without leaking resources.

## 2. Five Principles of an Independent Test

An independent test must create or receive a reproducible fixture and never rely on leftover state from another test.

| Principle | How to Apply | Pitfalls to Avoid |
| --- | --- | --- |
| Data isolation | Temp directories, dedicated repositories, dedicated namespaces, dedicated test profiles | Two tests writing to the same Git directory or modifying the same znode |
| Connection isolation | Random ports, isolated container networks, local mock endpoints | Hardcoding port `8888`, calling staging Config Server or production Git |
| Identity isolation | Dummy credentials and short-lived test-environment tokens | Using real Vault tokens, Git PATs, or passwords |
| Reproducibility | Fixtures with deterministic contents and revisions | Depending on a moving `main` branch on a remote |
| Cleanup | Lifecycle hooks, try-with-resources, and temporary directories | Leaving behind containers, processes, cloned files, or listeners |

A test is not independent if it only passes after another test creates data. Never use test execution order as an implicit setup mechanism.

## 3. Choosing the Right Testing Level

Not every test needs to spin up a real Config Server and Git backend.

| Test Type | Scope | Recommended Infrastructure |
| --- | --- | --- |
| Unit test | Config selection logic, mapping, validation, fallbacks | Mock `Environment`, repository interfaces, or collaborators |
| Spring context test | `@ConfigurationProperties` binding, profiles, and bean wiring | Spring TestContext with dedicated test properties |
| Config Server integration test | Git backend, application/profile/label, and Environment response | Real Config Server with a temporary Git repository |
| Config Client integration test | Config Data import, server connectivity, and property binding | Local Config Server or mock HTTP server |
| End-to-end test | Server, backend, client, and refresh working together | Isolated test infrastructure, optionally using Testcontainers |

Only use end-to-end tests for flows that unit/context tests cannot prove. Starting multiple containers for a simple binding check slows tests down and increases points of failure.

## 4. Creating a Temporary Git Repository per Test

Config Server's Git backend requires a readable repository. In tests, create repositories under a temporary directory rather than pointing to a real repository or shared remote.

JUnit 5 provides `@TempDir`. JUnit creates a temporary directory for the test and deletes it automatically after the test or test class finishes, depending on injection scope.

Example:

```java
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ConfigRepositoryFixtureTest {

    @TempDir
    Path temporaryDirectory;

    @Test
    void createsRepositoryInsideTemporaryDirectory() {
        Path workingTree = temporaryDirectory.resolve("config-work");
        Path bareRepository = temporaryDirectory.resolve("config-repo.git");

        // Create working tree and bare repository here.
        // Do not write to the project's repository or shared directories.
    }
}
```

### Creating a Repository with the Git CLI

You can use `ProcessBuilder` to run the Git CLI if Git is installed in CI. Each test should have its own working directory, dummy Git identity, and local remote.

```java
static void runGit(Path workingDirectory, String... arguments)
        throws IOException, InterruptedException {
    List<String> command = new ArrayList<>();
    command.add("git");
    command.addAll(List.of(arguments));

    Process process = new ProcessBuilder(command)
            .directory(workingDirectory.toFile())
            .redirectErrorStream(true)
            .start();

    String output;
    try (var input = process.getInputStream()) {
        output = new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }

    int exitCode = process.waitFor();
    if (exitCode != 0) {
        throw new IllegalStateException(
                "Git command failed with exit code " + exitCode
                + "; output: " + redact(output));
    }
}
```

This is an illustrative helper. In real code, set a process timeout, avoid commands that could hang indefinitely, and handle output/stderr reading to avoid deadlocks. Never pass credentials on the command line because process lists or CI logs can expose values. Fixtures should use `file://` or local paths requiring no tokens.

Example setup steps:

```java
Path work = temporaryDirectory.resolve("work");
Path bare = temporaryDirectory.resolve("remote.git");
Files.createDirectories(work);

runGit(work, "init", "-b", "main");
runGit(work, "config", "user.name", "Config Test");
runGit(work, "config", "user.email", "config-test@example.invalid");

Files.writeString(work.resolve("orders.yml"), """
        orders:
          retry-count: 2
          banner: test-fixture
        """);

runGit(work, "add", "orders.yml");
runGit(work, "commit", "-m", "Create test configuration");
runGit(temporaryDirectory, "init", "--bare", bare.toString());
runGit(work, "remote", "add", "origin", bare.toString());
runGit(work, "push", "-u", "origin", "main");
```

Adjust the commands above to your Git version and runtime environment. If Config Server should clone from the bare remote, use the file URI produced by `bare.toUri()`. Never manually concatenate `file://` strings when paths may contain special characters.

### Why Does Every Test Need Its Own Repository?

If test A pushes a new commit to `main`, test B may read that commit instead of the original fixture. Under parallel execution, one test may be checking out a branch while another test updates refs. Dedicated repositories eliminate this contention and let each test control the exact commit/tag/branch under test.

## 5. Using Random Ports Instead of Hardcoding Ports

Two concurrently running tests must never bind the same fixed port `8888` or `8080`. The port may already be used by another process or claimed by another test.

With Spring Boot integration tests:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ConfigServerHttpTest {

    @LocalServerPort
    int port;

    @Test
    void servesEnvironment() {
        URI uri = URI.create("http://localhost:" + port + "/orders/dev/main");
        // Send HTTP request and verify response.
    }
}
```

`RANDOM_PORT` lets Spring Boot choose an available port for the test server. Client tests must use the injected value rather than assuming a default port.

If a test starts its own mock server, container, or socket, use that tool's random port API and close the server during lifecycle teardown. Do not probe for a free port by opening and closing a socket before the server binds; a race condition can occur between the two operations.

## 6. Passing Dynamic Properties with `@DynamicPropertySource`

In tests, Config Server typically runs on a random port. `@DynamicPropertySource` lets you register dynamic properties from a fixture or container for beans and components reading properties during Spring context creation.

Skeleton example:

```java
@SpringBootTest(
        classes = OrdersApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersConfigClientTest {

    static ConfigServerFixture configServer;

    @BeforeAll
    static void startConfigServer() {
        configServer = ConfigServerFixture.start();
    }

    @DynamicPropertySource
    static void configServerProperties(DynamicPropertyRegistry registry) {
        registry.add("orders.api.base-url", configServer::baseUrl);
    }

    @AfterAll
    static void stopConfigServer() {
        if (configServer != null) {
            configServer.close();
        }
    }
}
```

This is an illustrative structure; `ConfigServerFixture` represents a test-created fixture. `@DynamicPropertySource` works well for properties read by beans during context creation. Do not assume it can supply `spring.config.import` or properties read very early by the Config Data resolver; those values must be available before the Config Data processing phase.

If a random port URL must be passed into Config Data import, start the client after the fixture server is ready and supply the import location via `SpringApplication` command-line arguments:

```java
try (ConfigServerFixture server = ConfigServerFixture.start()) {
    SpringApplication clientApplication =
            new SpringApplication(OrdersApplication.class);

    try (ConfigurableApplicationContext context = clientApplication.run(
            "--spring.application.name=orders",
            "--spring.profiles.active=test",
            "--spring.config.import=configserver:" + server.baseUrl())) {
        OrdersProperties properties = context.getBean(OrdersProperties.class);
        // Assertions on configuration loaded from Config Server.
    }
}
```

Command-line arguments are added to the Environment before Spring Boot processes Config Data. In real tests, pass any additional required test properties and ensure `ConfigServerFixture.close()` stops the server after the client context has closed.

Never replace `spring.config.import` with production or staging URLs in tests. If a URL is read too early, use a mechanism that supplies properties before the Config Data loader executes.

## 7. Isolating Profiles and Property Sources

Tests must explicitly specify application name, active profile, label, and any required overrides. Avoid letting the developer machine's environment implicitly dictate profiles.

Example test properties:

```java
@SpringBootTest(properties = {
        "spring.application.name=orders",
        "spring.profiles.active=test",
        "spring.cloud.config.label=test-fixture"
})
class OrdersConfigurationTest {
}
```

When testing Config Client with Config Data import, inspect the actual property source ordering. `@SpringBootTest(properties=...)`, `@DynamicPropertySource`, `@TestPropertySource`, system properties, and environment variables can have different priorities. Do not guess the final value solely by reading YAML files.

Principles:

- Use a `test` profile or a dedicated fixture profile, never `prod`.
- Do not depend on `SPRING_PROFILES_ACTIVE` set on the CI machine.
- Set the application name explicitly so requests hit the right context.
- Use labels/branches/tags created specifically inside the fixture.
- Do not let tests call `System.setProperty` without restoring previous values.
- If a test must modify the `Environment`, create a fresh context or restore property sources in `finally`.

## 8. Using Testcontainers for Real Infrastructure

When testing interactions with ZooKeeper, Vault, RabbitMQ, Kafka, or a Git service, Testcontainers can launch services in test-only containers.

RabbitMQ example:

```java
@Testcontainers
class ConfigBusIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:3.13-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }
}
```

Adjust the example to the Testcontainers version and RabbitMQ module in use. Pin a specific tested image tag instead of `latest` so CI produces reproducible results.

Testcontainers manages container lifecycles through its JUnit integration. With a static `@Container`, the container is generally shared within the test class scope; with an instance field, the container can be started/stopped per test. Choose the scope matching your isolation requirements.

Do not enable reusable containers in CI when tests require clean state. Reused containers can retain volumes, queues, topics, or secrets from previous runs. If sharing a container to save time, each test must still create uniquely named namespaces, databases/schemas, queues, or data and delete them afterward.

## 9. Mocking Servers When a Real Backend Is Unnecessary

Not every Config Client test needs a real Config Server. For tests covering HTTP response handling or connection errors, WireMock or a mock web server can be used.

Appropriate cases:

- Checking that the client sends the right application/profile/label.
- Checking that the Environment response contains the expected property sources.
- Testing HTTP 401/403, 404, 5xx, or timeouts.
- Testing retry/backoff and transient error handling.
- Testing error responses or malformed JSON.

Mock servers must run on a random port and be stopped after the test. Stubs must be reset between tests so request mappings from earlier tests do not affect later ones.

Do not mock everything in one test and conclude that Git backend or Config Data integration works. Keep a small set of integration tests using a real Config Server and Git fixture to verify components connect properly.

## 10. Using Dummy Secrets in Tests

Tests do not need production credentials to prove configuration mechanisms work. Use clearly fake values that cannot access any real system.

Example:

```yaml
payments:
  api-key: TEST_ONLY_NOT_A_REAL_KEY
  username: test-user
  password: test-password-not-valid
```

Dummy values should carry prefixes such as `TEST_ONLY`, `DUMMY`, or `NOT_A_REAL_SECRET` for easy identification. Never use a string resembling a real token copied from a live environment.

For Vault tests, spin up a Vault dev/test instance or mock backend and issue test-only policies/tokens. Tokens should have least privilege and short lifetimes. Never use a root token or production token just because a test needs to read a secret.

For Git authentication tests, use local repositories or dummy credentials. Never embed PATs in remote URLs because URLs can appear in logs, exceptions, or process arguments.

## 11. Masking Secrets in Logs and Test Reports

A test can accidentally print secrets in many places:

- Application logs while binding `@ConfigurationProperties` or debugging `Environment`.
- HTTP request/response logging.
- Assertion failure messages.
- Exception messages containing URLs with credentials.
- CI test reports, screenshots, or artifacts.
- Actuator `/env`, `/configprops`, and diagnostic endpoints.
- Trace span attributes or metric tags.

Never log an entire configuration object if it has password/token fields. Instead, log application name, profile, release ID, and non-sensitive check outcomes.

Safe assertion example:

```java
assertThat(properties.getApiKey()).isNotBlank();
assertThat(properties.getApiKey()).startsWith("TEST_ONLY");
```

Avoid assertion messages that interpolate secret values directly into output:

```java
// Not recommended: failure message may print sensitive values.
assertThat(actualSecret)
        .as("API key was %s", actualSecret)
        .isEqualTo(expectedSecret);
```

If secrets must be compared, report a generic outcome or an irreversible fingerprint per internal policy. Do not use weak hashes of short secrets as security evidence; low-entropy values can be dictionary-attacked.

### Avoid Overly Verbose Logging in CI

HTTP, Spring Environment, or Vault client loggers at DEBUG/TRACE levels can print headers, payloads, and sensitive metadata. Enable them only temporarily in isolated environments with redaction and restricted log access. Turn them off after investigation.

### Actuator in Tests

Do not broadly expose `/actuator/env` or `/actuator/configprops` merely for assertions. If a test needs to inspect values, inject `Environment` or the properties bean directly in the test and assert only the needed fields. If testing an endpoint is mandatory, use test security settings and verify the response contains no secrets.

## 12. Cleaning Up Resources with Explicit Lifecycles

Every resource created by a test must have a clear owner and closing point.

| Resource | How It Is Created | How It Is Cleaned Up |
| --- | --- | --- |
| Fixture directory/files | `@TempDir` or `Files.createTempDirectory` | JUnit cleans `@TempDir` automatically; manually created dirs deleted in `finally` |
| Git process | `ProcessBuilder` | Set timeout, destroy process if needed, and wait for termination |
| Git repository/clone | Dedicated temp directory | Delete directory after server/context has closed |
| Embedded server | `@SpringBootTest` or test fixture | Closed by JUnit/Spring context; custom servers call `stop()`/`close()` |
| Mock HTTP server | WireMock/MockWebServer | `stop()` after test and reset stubs |
| Container | Testcontainers | JUnit extension stops container; remove volumes/data if created separately |
| Executor/threads | `ExecutorService` | `shutdown()`, await termination, then `shutdownNow()` if timed out |
| Listener/subscription | Event listener or broker consumer | Unregister/close subscriptions and connections |
| System property | `System.setProperty` | Restore prior value in `finally` |

### Using try-with-resources

For objects implementing `AutoCloseable`, prefer try-with-resources:

```java
try (ConfigServerFixture server = ConfigServerFixture.start()) {
    // Run test while fixture is active.
}
```

When the block exits, `close()` is called even if an assertion throws an exception. This is better than calling cleanup only at the end of the test, which can be skipped when a test fails early.

### Using `@AfterEach` and `@AfterAll`

JUnit lifecycle hooks suit resources that cannot be expressed with try-with-resources:

```java
class ConfigFixtureTest {

    private ConfigServerFixture server;

    @BeforeEach
    void setUp() {
        server = ConfigServerFixture.start();
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.close();
            server = null;
        }
    }
}
```

When multiple resources depend on one another, clean up in reverse creation order: stop the client first, close the server, stop the broker/container, and then delete the repository directory. Never delete a repository while Config Server might still be reading from it.

## 13. Managing Spring ApplicationContext and `@DirtiesContext`

Spring TestContext caches application contexts to speed up execution. This can allow singleton beans or static state to persist across multiple test methods.

If a test mutates singleton state, system properties, or context state in an unrecoverable way, `@DirtiesContext` can mark the context to be closed and recreated. However, this annotation slows tests down and should not be the default solution for every test.

Prefer:

- Avoiding mutating singleton bean state in tests whenever possible.
- Using dedicated fixtures and resetting state after each test.
- Creating a distinct context when a test genuinely needs different startup configuration.
- Applying `@DirtiesContext` with narrow scope when a test dirties the context irrecoverably.
- Avoiding static mutable fields to share configuration across test classes.

`@DynamicPropertySource` is typically evaluated when the context is created. If a static property source changes between tests while the context is cached, the context may keep using old values. When different startup values are needed, use a distinct context configuration, separate context lifecycle, or proper reset mechanism.

## 14. Parallel Tests Must Not Contend for Resources

JUnit can run tests in parallel; Maven/Gradle can also run multiple forks. Design dedicated resource names for each test.

Examples:

- Each test gets its own temp directory.
- Each test creates its own Git repository and branch.
- Use random ports instead of a fixed `8888`.
- Create queues/topics/database schemas with unique suffixes.
- Do not use a shared znode path that another test could delete.
- Do not mutate the same `System` property across parallel tests.
- Do not share a Vault path across concurrently running tests.

If sharing a container to save time, data inside must be namespaced by test ID and removed upon completion. If isolation cannot be guaranteed, disable parallel execution for that test group and document the reason.

Do not use `Thread.sleep()` to wait for Config Server or Bus. Use Awaitility or polling with timeouts to wait for concrete conditions, such as endpoint readiness, a new property revision, or event ACKs. Polling must have a deadline so tests do not hang forever.

## 15. Ensuring Cleanup Even When Tests Fail

Cleanup must run when:

- An assertion fails.
- Config Server startup throws an exception.
- Git cloning fails.
- A container fails to become ready.
- A test times out or is interrupted.
- A test is skipped after the fixture was partially created.

Fixtures should be designed to tolerate partial initialization and make `close()` safe when some components were never created.

Example:

```java
final class ConfigServerFixture implements AutoCloseable {

    private Process process;
    private Path repositoryDirectory;

    @Override
    public void close() {
        if (process != null && process.isAlive()) {
            process.destroy();
            try {
                if (!process.waitFor(5, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                    process.waitFor(5, TimeUnit.SECONDS);
                }
            } catch (InterruptedException ex) {
                process.destroyForcibly();
                Thread.currentThread().interrupt();
            }
        }

        // Only delete repository after process/server has stopped.
        // @TempDir can manage the directory automatically if the fixture is created inside it.
    }
}
```

This is an illustrative skeleton; real code should handle timeouts and cleanup errors so they do not mask the original test exception. If cleanup fails, log clearly which resource failed to close, without printing credentials or secrets.

## 16. Cleaning Up Backend Data and Out-of-JVM State

Some state lives outside the test directory:

- RabbitMQ queues/exchanges.
- Kafka topics/consumer groups.
- ZooKeeper znodes.
- Vault KV paths or tokens.
- Database rows/schemas.
- Git branches/tags in a test remote.
- Service registry registrations.

These resources must have dedicated namespaces or prefixes, such as `test-${randomId}`. After the test, delete only the namespace created by that test. Never run wildcard deletions across a shared mount, topic, or namespace.

With ZooKeeper, create znodes under a dedicated test root and delete that root only after client sessions have closed. With Vault, use a test mount/namespace or uniquely prefixed path; revoke tokens after the test. With databases, use transaction rollbacks where appropriate or temporary schemas/databases.

If test backends run in disposable containers, prefer destroying both the container and volumes rather than trying to reuse state known to be dirty.

## 17. Avoiding Dependencies on Real Networks and Environments

Default tests should never call:

- Production Git remotes or uncontrolled public repositories.
- Staging/production Config Servers.
- Real Vault instances holding operational secrets.
- Shared ZooKeeper ensembles.
- Message brokers shared with live workloads.
- Unstable external DNS or APIs.

If integration with external services must be tested, create a separate smoke test group with test credentials and run it in an intentional pipeline. Never let ordinary unit/integration tests depend on VPNs, user accounts, or another team's service availability.

When using Testcontainers, CI runners must have Docker or a compatible runtime. If absent, configure a dedicated test profile to conditionally skip the container integration test group, rather than silently marking those tests as passed. Report clearly which test group was skipped.

## 18. Independent Testing Matrix for Spring Cloud Config

| Scenario | Fixture | What to Verify | Cleanup |
| --- | --- | --- | --- |
| Git label selection | Temporary bare Git repository with dedicated branch/tag/commit | Config Server returns the right revision for the label | Delete temp repository after server stops |
| Profile precedence | Application/profile files in temp repo | Specific values override shared values in the right order | Delete fixture directory |
| Config Client startup | Local Config Server on random port | `spring.config.import` loads properties properly | Close context/server |
| Config Server unavailable | Mock server or test port with no listener | Mandatory import fails; optional import falls back | Stop mock server, close context |
| Refresh | Temp repo with new commit or updated mock response | Client picks up new revision and beans handle it properly | Close Bus/mock server, delete repo |
| Bus propagation | Dedicated RabbitMQ/Kafka container | Event reaches the intended client instances | Stop consumers, container, and delete queues/topics |
| Vault backend | Vault test container/dev server | ACL restricts paths properly and dummy secrets are read | Revoke tokens, delete test paths/container |
| ZooKeeper backend | ZooKeeper test container | Client reads the right context and ACLs | Close session, delete test root/container |
| Secret masking | Dummy secrets in fixture | Logs/reports contain no secret values | Delete log/artifact files per policy |

## 19. Workflow for Building a Reusable Test Fixture

1. **Define scope:** choose unit, context, integration, or end-to-end test.
2. **List dependencies:** identify which of Git, Config Server, broker, Vault, ZooKeeper, or database are truly needed.
3. **Choose isolated fixtures:** temp directories, random ports, containers, or mock servers.
4. **Create dummy data:** test-only application names, profiles, labels, secrets, and revisions.
5. **Configure dynamically:** pass test URLs/ports/credentials via `@DynamicPropertySource` or an appropriate mechanism.
6. **Wait for readiness:** run assertions only once servers/backends are genuinely ready.
7. **Run assertions:** verify responses, binding, refresh, and required behavior.
8. **Mask outputs:** filter secrets out of logs, exceptions, reports, and traces.
9. **Close resources:** use try-with-resources, JUnit lifecycles, or Testcontainers extensions.
10. **Verify cleanup:** confirm processes, containers, ports, files, and backend namespaces have been released.
11. **Run repeatedly and in parallel:** execute isolated tests multiple times to uncover ordering dependencies.

## 20. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Tests pass individually but fail in the full suite | Shared files, ports, system properties, or singleton state | Create dedicated fixtures and reset state after each test |
| Tests fail intermittently in CI | Fixed ports, timing, or network dependencies | Use random ports, readiness polling, and mock/local backends |
| Config Server returns unexpected commits | Shared Git repository/branch modified by another test | Create dedicated bare repos inside `@TempDir` |
| Second test run fails | Leftover containers, znodes, queues, or files | Add idempotent cleanup and dedicated namespaces |
| Test reports contain passwords/tokens | Assertions or logs print configuration values | Use dummy secrets, redact output, and assert only presence/format |
| Config Client ignores random port URL | Import location supplied after Config Data bootstrap or cached context holds old value | Supply import location before Config Data processing and manage context lifecycles |
| Parallel tests delete each other's data | Shared paths/schemas/topics | Include test ID in resource names and clean up only the matching namespace |
| Tests hang when server fails to start | No startup timeout or unclosed process | Set deadlines and clean up processes/containers on setup failure |
| `@DirtiesContext` makes suite too slow | Annotation applied too broadly | Narrow scope, reset fixtures, or split test contexts |
| Cleanup hides original assertion failure | `close()` throws an exception overriding the root error | Collect cleanup errors separately and preserve the original exception as primary cause |

## 21. Pre-CI Test Checklist

- [ ] Tests do not depend on execution order or data from other tests.
- [ ] Git repository, branch, tag, and commit fixtures are created in isolation.
- [ ] Config Server/mock servers use random ports.
- [ ] URLs and ports are passed dynamically before Config Client loads Config Data.
- [ ] Profile, application name, and label are declared explicitly.
- [ ] No calls to production/staging Git, Vault, ZooKeeper, brokers, or Config Servers.
- [ ] All test credentials are dummy values or test-only credentials.
- [ ] Logs, assertions, exceptions, traces, and reports contain no secrets.
- [ ] Sensitive Actuator endpoints are not exposed outside test scope.
- [ ] Container images are pinned to specific versions.
- [ ] Containers, processes, executors, listeners, and contexts have explicit lifecycles.
- [ ] Temporary directories and backend namespaces are cleaned up even when tests fail.
- [ ] Parallel tests do not contend for ports, branches, paths, queues, or tokens.
- [ ] Timeouts exist for startup, HTTP requests, processes, and asynchronous assertions.
- [ ] `Thread.sleep()` is never used instead of condition polling with deadlines.
- [ ] Tests were run repeatedly and verified to leave no dangling resources after the suite.
- [ ] Test groups skipped due to missing Docker/infrastructure are reported explicitly, never faked as passes.

## 22. References

- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Spring Cloud Config — Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
