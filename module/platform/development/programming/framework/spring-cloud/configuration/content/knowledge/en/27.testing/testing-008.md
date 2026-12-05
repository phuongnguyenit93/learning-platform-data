# Using Testcontainers for Brokers, Vault, Consul, or ZooKeeper

Spring Cloud Config frequently integrates with external systems: Git or secret stores as configuration sources, Consul/ZooKeeper providing service discovery or KV, and RabbitMQ/Kafka transporting Spring Cloud Bus events. Unit tests can verify binding and logic using mocks, but they do not prove the application interacts properly with real protocols, authentication, port mapping, or actual service versions.

**Testcontainers** enables integration testing by launching real dependencies in dedicated test containers, supplying dynamic endpoints to Spring Boot, and tearing down containers afterward. This tests the real path of configuration and messages while keeping the test environment reproducible, isolated, and independent of any long-lived shared service.

## 1. When Is Testcontainers Needed?

Use Testcontainers when test outcomes depend on the real behavior of an external system:

- RabbitMQ/Kafka: exchanges, queues/topics, consumer groups, acknowledgments, retries, and delivery.
- Vault: KV engines, paths, policies, tokens, leases, and access-denied responses.
- Consul: KV paths, ACLs, service registration, and Config Client integration.
- ZooKeeper: namespaces, znodes, ACLs, connection sessions, and context lookups.
- Config Server/Git: HTTP responses, application/profile/label, clone/fetch, and revision metadata.

Mocks are useful for unit logic and easily simulated errors. However, mocks cannot detect wrong queue names, API differences between server versions, TLS errors, missing ACL permissions, or a client sending requests to the wrong port. Testcontainers adds a verification layer against real services.

| Test Type | Dependencies | Objective |
| --- | --- | --- |
| Unit test | Mock/stub | Business logic, mapping, and control branches |
| Binding test | Small Spring context | `@ConfigurationProperties`, conversion, validation |
| Integration test | Testcontainers | Real communication with brokers, Vault, Consul, ZooKeeper, or Config Server |
| End-to-end/staging | Production-like deployment | Multi-service flows, network policies, TLS, HA, and operations |

Testcontainers does not replace unit tests. Only put necessary dependencies into containers so each test stays fast and sharply focused.

## 2. Dependencies and Runtime Environment

With JUnit 5, the core dependency is Testcontainers JUnit Jupiter. Dedicated modules may provide container classes for specific services; if a module or API is unavailable in the version in use, `GenericContainer` can be used with official images.

Maven example with BOM and JUnit Jupiter:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>${testcontainers.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Gradle example:

```kotlin
dependencies {
    testImplementation(platform("org.testcontainers:testcontainers-bom:$testcontainersVersion"))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:rabbitmq")
}
```

Manage Testcontainers versions with a single BOM so all modules share the same release line. Artifacts and packages of specialized modules can change across major versions; check the documentation for the exact version pinned in your project. Never pull the latest individual version into a project running an older Spring Boot/Spring Cloud version without verifying compatibility.

Testcontainers requires a Docker-compatible container runtime accessible from the test process, such as Docker Engine or a supported compatible environment. In CI, the runner must have permission to connect to the daemon/socket or runtime endpoint. If no runtime is available, tests must be explicitly marked/skipped via clear environment configuration; never turn a missing Docker error into a false passing test.

## 3. Container Lifecycle with JUnit 5

The JUnit Jupiter extension manages containers via `@Testcontainers` and `@Container`:

```java
@Testcontainers
class BrokerIntegrationTests {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:3.13-management"));

    @Test
    void brokerStarts() {
        assertThat(rabbit.isRunning()).isTrue();
    }
}
```

- A `static` container field starts once for the test class and stops after the class completes.
- A non-`static` container field starts/stops per test method lifecycle.
- Shared containers save time, but tests must isolate data and queues/keys so they do not depend on execution order.
- Per-test containers increase isolation but slow down the suite.

Choose the lifecycle based on data type. If tests alter broker configuration, delete KV paths, or create Vault policies, use explicit cleanup or separate containers so tests do not interfere with one another.

## 4. Supplying Dynamic Endpoints to Spring Boot

Testcontainers usually maps container ports to random host ports. Do not hardcode `localhost:5672`, `8200`, `8500`, or `2181` because host ports can change across runs and machines.

`@DynamicPropertySource` registers runtime values into the Spring `Environment`:

```java
@Testcontainers
@SpringBootTest
class BillingMessagingIntegrationTests {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:3.13-management"));

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }
}
```

Values are retrieved after the container starts. Other services can be registered similarly:

| Service | Spring Properties Typically Required |
| --- | --- |
| RabbitMQ | `spring.rabbitmq.host`, `spring.rabbitmq.port`, username/password |
| Kafka | `spring.kafka.bootstrap-servers` |
| Vault | `spring.cloud.vault.uri`, token/authentication properties |
| Consul | `spring.cloud.consul.host`, `spring.cloud.consul.port` |
| ZooKeeper | `spring.cloud.zookeeper.connect-string` |

Some Spring Boot versions support `@ServiceConnection` for recognized container types. When a container/module has a compatible service connection factory, this annotation can automatically provide `ConnectionDetails` to auto-configuration. Not every `GenericContainer` or Spring Cloud integration has automatic service connections; `@DynamicPropertySource` remains the explicit and universal approach.

**Note on Config Data import:** `spring.config.import` is processed very early while preparing the `Environment`. If the container address is needed by the resolver to locate an import, ensure the import location value is available prior to the Config Data resolution phase. You can pass it via test/system properties set before Spring Boot starts or use an initializer suitable for your version; do not assume every dynamic property added later can alter an import that has already been processed.

## 5. Testing RabbitMQ for Spring Cloud Bus

RabbitMQ is a common broker for Spring Cloud Bus. Tests can start the container, supply host/port, and verify producers/consumers actually exchange messages.

Example test configuration:

```java
@Testcontainers
@SpringBootTest
class BusRabbitIntegrationTests {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:3.13-management"));

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
        registry.add("spring.cloud.bus.enabled", () -> "true");
    }

    @Test
    void applicationConnectsToRealBroker() {
        assertThat(rabbit.isRunning()).isTrue();
        // Assert actual integration bean/health in the application.
    }
}
```

To test Bus thoroughly, do not merely assert the container is running. Verify:

1. The application establishes a connection to the broker.
2. Required exchanges/queues or topology are created.
3. One instance publishes a refresh event or test message.
4. Consumers receive the event within a bounded time.
5. The event reaches the intended destination and is not processed repeatedly with unintended side effects.
6. When the broker stops or the connection drops, the application logs errors and recovers per retry/reconnect policy.

If testing `/actuator/busrefresh`, enable the endpoint and configure Spring Cloud Bus in the test application. An HTTP success response from the publishing endpoint does not prove every consumer refreshed; tests must observe results on consumers or each client's revision.

## 6. Testing a Kafka Broker

If production uses Kafka, test with a real Kafka broker rather than assuming RabbitMQ and Kafka share identical semantics. Differences in topics, partitions, consumer groups, offsets, acknowledgments, and redelivery can affect how Bus events are distributed.

Testcontainers provides a Kafka module in corresponding versions. General example:

```java
@Testcontainers
class KafkaIntegrationTests {

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer(
                    DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }
}
```

Package/class names and image compatibility for the Kafka container depend on the Testcontainers major version. On some older lines, the API may use a different package or Confluent images; follow the exact module documentation and compatibility strategy for the version in use.

Tests should create dedicated topics/consumer groups per test run, wait for consumer assignment with a bounded condition, and verify message keys/payloads/correlation IDs. Avoid fixed `Thread.sleep` calls to wait for consumers because they slow tests down and cause flakiness; use Awaitility or polling assertions with explicit timeouts.

## 7. Testing Vault with a Container

Vault is well suited for testing Spring Cloud Vault Config Data, KV paths, tokens, and policies. Use a dedicated Vault container if provided by the pinned module, or `GenericContainer` with the official Vault image.

Example dev-mode setup in tests using `GenericContainer`:

```java
static final String TEST_VAULT_TOKEN = "test-root-token";

@Container
static final GenericContainer<?> vault =
        new GenericContainer<>(DockerImageName.parse("hashicorp/vault:1.17"))
                .withExposedPorts(8200)
                .withEnv("VAULT_DEV_ROOT_TOKEN_ID", TEST_VAULT_TOKEN)
                .withEnv("VAULT_DEV_LISTEN_ADDRESS", "0.0.0.0:8200")
                .withCommand("server", "-dev")
                .waitingFor(Wait.forHttp("/v1/sys/health")
                        .forPort(8200)
                        .forStatusCode(200));
```

Retrieve the dynamic URI:

```java
String vaultUri = "http://" + vault.getHost() + ":" +
        vault.getMappedPort(8200);
```

Dev mode uses a privileged token and settings unsuitable for production. Only use dummy tokens inside isolated test containers; never use real Vault root tokens, mount production data, or expose container ports to untrusted networks.

A Vault test can verify:

- Config Client reads the expected KV context/path.
- KV v1 or KV v2 is configured to match the backend mount.
- Tokens with `read` permission access the right paths.
- Tokens lacking policies are rejected.
- Secrets bind into properties without printing plaintext to logs.
- Lease/renewal or token renewal works as configured if the application uses those features.

If a test needs to verify policies, initialize dedicated KV engines, secrets, and policies inside the container before creating the Spring context. After the test, the container is destroyed to wipe test data.

## 8. Testing Consul Config

A Consul container enables testing KV contexts, profiles, and ACLs against a real Consul Agent. Use the specialized Consul module or `GenericContainer`.

Example with a Consul dev agent:

```java
@Container
static final GenericContainer<?> consul =
        new GenericContainer<>(DockerImageName.parse("hashicorp/consul:1.18"))
                .withExposedPorts(8500)
                .withCommand("agent", "-dev", "-client=0.0.0.0")
                .waitingFor(Wait.forHttp("/v1/status/leader")
                        .forPort(8500)
                        .forStatusCode(200));
```

Register the endpoint:

```java
@DynamicPropertySource
static void consulProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.cloud.consul.host", consul::getHost);
    registry.add("spring.cloud.consul.port",
            () -> consul.getMappedPort(8500));
}
```

Consul dev mode usually disables ACLs and uses simplified settings for testing. To test ACLs, start Consul with ACLs enabled, bootstrap dedicated policies/tokens, and pass a test token to the application. Never rely on dev mode to conclude production policies are secure.

Test cases should include:

- Writing keys to `prefix/application,profile` and verifying Config Client reads them properly.
- Checking default context and application-specific context precedence order.
- Verifying the profile separator matches the path.
- Testing missing keys, optional imports, and ACL failures.
- Confirming KV updates are picked up by the client after refresh per version policy.

## 9. Testing ZooKeeper Config

A ZooKeeper container tests real znode paths, contexts, and ACLs. Use `ZookeeperContainer` if supported by the Testcontainers module in use, or `GenericContainer` with a ZooKeeper image.

Example:

```java
@Container
static final GenericContainer<?> zookeeper =
        new GenericContainer<>(DockerImageName.parse("zookeeper:3.9"))
                .withExposedPorts(2181)
                .withEnv("ZOO_4LW_COMMANDS_WHITELIST", "ruok")
                .waitingFor(Wait.forListeningPort());
```

`Wait.forListeningPort()` only confirms the client port is open, not that a ZooKeeper session can be established. After the container starts, use the application's own ZooKeeper client/Curator to connect and wait for the `SyncConnected` state within a finite timeout. If the image provides a reliable health check or startup log, combine it with an appropriate wait strategy.

Register the connect string:

```java
@DynamicPropertySource
static void zookeeperProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.cloud.zookeeper.connect-string", () ->
            zookeeper.getHost() + ":" + zookeeper.getMappedPort(2181));
}
```

Test automatic contexts by root/application/profile, explicit contexts if used by the application, key precedence, ACLs, and behavior on session loss. For ACL tests, start ZooKeeper with appropriate authentication settings; a default container does not prove production ACLs are enforced.

## 10. Waiting for Containers to Be Ready Properly

A container in the running state does not guarantee the service inside is ready to accept requests. Docker only confirms the process/container is running; the application may not have opened ports, finished bootstrapping, or created topology yet.

Testcontainers provides wait strategies:

- `Wait.forHttp(...)`: waits for an HTTP endpoint to return the expected status.
- `Wait.forListeningPort()`: waits for a listening port.
- `Wait.forLogMessage(...)`: waits for a characteristic startup log line.
- Container/image health checks if reliably configured.

Example:

```java
new GenericContainer<>(DockerImageName.parse("hashicorp/consul:1.18"))
        .withExposedPorts(8500)
        .waitingFor(Wait.forHttp("/v1/status/leader")
                .forPort(8500)
                .forStatusCode(200));
```

Do not use `Thread.sleep(5000)` as a readiness check. CI machines vary in speed; fixed sleeps both slow the suite down and can still execute before the service is ready. If a service requires extra bootstrap steps like creating a KV mount or queue, wait for endpoint readiness first and then run an explicit initialization step.

## 11. Data Initialization and Cleanup

Tests need deterministic data independent of execution order. Use `@BeforeAll` or initialization helpers to create:

- Dedicated RabbitMQ exchanges/queues/bindings.
- Kafka topics and consumer groups suffixed per test run.
- Vault KV mounts, secret paths, and test policies.
- Dedicated Consul KV prefixes.
- Dedicated ZooKeeper znode namespaces.

When a fresh container is created per class, destroying the container wipes the data. When sharing a static container across multiple tests, delete keys/queues/topics after tests or use unique namespaces so earlier tests do not affect later ones.

Do not enable container reuse by default in CI because stale state can persist across runs. Reuse can help during local development, but tests must clean up after themselves and never rely on data from prior runs.

## 12. Testing Spring Cloud Config Client Together with a Backend

To verify that Config Client actually loads configuration from a backend, combine Testcontainers with `@SpringBootTest` or a dedicated integration context.

Example for Consul Config:

1. Start the Consul container.
2. Write required keys into the test context, e.g., `config/billing-api,prod`.
3. Supply the Consul host/port and active profile to the application.
4. Start Config Client with the corresponding Config Data import.
5. Retrieve the `@ConfigurationProperties` bean and assert bound values.
6. Update keys, trigger refresh if the feature is used, and verify beans/Environment per actual lifecycle.

With Vault or ZooKeeper, the flow is similar while data preparation and authentication differ. Do not assert only HTTP 200 from the backend; confirm the final properties used by the application and their property sources.

When testing Config Server with a Git backend, attach a dedicated test Git repository or local fixture repository. Tests should verify application/profile/label, revision metadata, and how the server responds when a branch/label does not exist.

## 13. Testing Failures and Recovery

Testcontainers enables controlled failure conditions:

| Scenario | How to Test | Expected Outcome |
| --- | --- | --- |
| Broker stops | Stop container or sever network | Producer/consumer logs error and reconnects per policy |
| Vault token lacks permission | Use a token without read policy on path | Request rejected; application does not mistakenly use another secret |
| Consul context missing | Omit key creation or use wrong path | Optional/fail-fast behavior as configured |
| ZooKeeper loses session | Restart container or drop connection | Client reconnects and reloads context per policy |
| Slow backend startup | Inject controlled startup delay | Wait strategy/startup retry works without fixed sleeps |
| Config Server disconnected | Stop server or block network | Client startup/refresh reacts properly to optional, retry, and fallback settings |

Failure tests must have timeouts, stop conditions, and cleanup. Never let tests hang indefinitely when a dependency is unavailable. For destructive tests like restarting a broker or backend, use a dedicated container per test class to avoid disrupting parallel tests.

## 14. Parallel Tests and Container Sharing

JUnit can run tests in parallel. If multiple tests share a static container, they can overwrite each other's keys, delete queues, or alter policies.

Ways to isolate:

- Create separate containers per class or test when clean state is required.
- Suffix topics, queues, KV paths, and znodes with a test identifier.
- Avoid deleting entire namespaces while other tests are running.
- If a container must be shared, use fixture management helpers and synchronize state-mutating operations.
- Never depend on test ordering or values written by an earlier test.

For brokers, separate topics/queues are a solid way to test consumers independently. For Vault/Consul/ZooKeeper, separate namespaces make cleanup exact and reduce the risk of deleting another test's data.

## 15. CI Integration

CI runners require a Docker-compatible runtime and access to image registries. A typical pipeline:

1. Build the application and run unit/binding tests first.
2. Run the integration test suite requiring Testcontainers.
3. Pull version/digest-pinned images.
4. Start containers and wait for readiness.
5. Run tests with dynamic endpoint ports.
6. Collect container logs when tests fail.
7. Stop and remove containers/networks/volumes according to lifecycle.
8. Publish test reports and classify failures as code issues, infrastructure issues, or missing container runtime.

In CI, avoid using the `latest` image tag because unexpected image updates can make today's tests behave differently from yesterday's. Pin explicit image tags or digests, update deliberately, and re-run the suite when upgrading.

If CI runs in an environment that forbids Docker-in-Docker, use a remote Docker daemon or a runner with a supported runtime. Secure the socket/daemon because control over Docker is typically equivalent to elevated privileges on the host.

## 16. Diagnosing Flaky Tests

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Container running but test gets connection refused | Service not ready yet or wrong port mapping | Add a wait strategy matching the protocol/health endpoint |
| Tests pass locally, fail in CI | Different runtime, CPU, DNS, architecture, or image pull | Pin images, check daemon, and increase timeouts reasonably |
| Tests depend on ordering | Data in shared container not cleaned up | Use separate namespaces or separate containers |
| Kafka consumer receives no messages | Topic/group not ready, or offset/assignment incomplete | Wait for consumer condition; check topic/group and timeout |
| Vault test gets 403 | Wrong token or policy | Check auth path, mount, policy, and test token |
| Consul/ZooKeeper test reads wrong key | Context path/profile/root differs from expectation | Safely log metadata/path and inspect KV/znode fixtures |
| Fixed port already in use | Another test or process uses the same host port | Use dynamically mapped ports from Testcontainers |
| Container does not stop | Test killed or misconfigured lifecycle | Use the JUnit extension, inspect container logs, and check CI cleanup |

When a test fails, collect container logs, image/tag, startup duration, mapped ports, and request paths. Never print tokens, passwords, or plaintext secrets in test output.

## 17. Security in Integration Tests

Containerized tests can still leak data if real credentials are used or sensitive responses are logged:

- Use dummy tokens/passwords valid only inside test containers.
- Do not mount production secrets or personal Docker credentials unnecessarily.
- Never expose container ports to public networks; use Testcontainers' local port mapping.
- Use official images or vetted internal images with pinned versions.
- Do not log full Config Server responses, Vault secrets, or Actuator `env` outputs.
- Use test ACLs/policies when authorization must be verified; never treat dev mode as equivalent to production.
- Clean up data, volumes, and networks according to lifecycle; avoid leaving test containers holding secrets after tests finish.

Vault/Consul dev mode usually uses simplified settings, may disable ACLs, or uses privileged tokens. They are useful for basic flow tests but do not replace dedicated tests for TLS, ACLs, policies, and production authentication methods.

## 18. Checklist for Selecting Services and Test Scope

| Production Dependency | What Testcontainers Should Verify |
| --- | --- |
| RabbitMQ | Connections, exchanges/queues, Bus events, reconnects, and redelivery |
| Kafka | Bootstrap servers, topics, consumer groups, offsets, and Bus events |
| Vault | KV paths/versions, tokens, policies, secret binding, and renewal if used |
| Consul | KV contexts, profiles, ACLs, service/config integration |
| ZooKeeper | Znode contexts, profiles, ACLs, sessions, and reconnects |

Before adding a container to the test suite, answer:

- [ ] Is a real protocol/server needed, or is a mock sufficient for the test objective?
- [ ] Are compatible Testcontainers modules/APIs and image versions pinned?
- [ ] Does CI provide a Docker-compatible runtime?
- [ ] Does the container have a wait strategy aligned with service readiness?
- [ ] Are ports retrieved dynamically instead of hardcoded?
- [ ] Are Spring properties supplied before the right initialization phase?
- [ ] Does test data have isolated namespaces and cleanup?
- [ ] Do tests have clear timeouts, assertions, and failure diagnostics?
- [ ] Are tokens/credentials dummy data omitted from logs?
- [ ] Are negative cases tested for connection errors, permissions, and missing contexts?

## 19. References

- [Testcontainers for Java](https://java.testcontainers.org/): JUnit 5, container lifecycle, wait strategies, and module documentation.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): Testcontainers integration and `@ServiceConnection`.
- [Spring Cloud Bus Reference](https://docs.spring.io/spring-cloud-bus/reference/): broker configuration and event distribution.
- [Spring Cloud Vault Reference](https://docs.spring.io/spring-cloud-vault/reference/): Vault authentication, Config Data, and secret backends.
- [Spring Cloud Consul Reference](https://docs.spring.io/spring-cloud-consul/reference/): Consul Config and service discovery.
- [Spring Cloud Zookeeper Reference](https://docs.spring.io/spring-cloud-zookeeper/reference/): ZooKeeper Config and discovery.

Testcontainers creates a realistic, reproducible integration environment for brokers and configuration backends. By pinning images, waiting for protocol-level readiness, allocating dynamic ports, isolating data, and testing failure cases, teams can catch discrepancies between mocks and real services early. The test suite should focus on the contracts used by the application: connectivity, permissions, paths/contexts, message delivery, binding, and resilience.
