# Running a Real Broker with Testcontainers or Containers by Test Lifecycle

> **Chapter:** Testing  
> **Scope:** Java/JMS integration testing with Apache ActiveMQ Artemis and ActiveMQ Classic using real brokers running in Docker. Focuses on **container lifecycle**, dynamic endpoint allocation, waiting for broker readiness, wiring Spring Boot configuration to the container, and cleaning up resources after tests. Examples use JUnit 5, Testcontainers, and Spring Boot 3.x/Jakarta Messaging.

## 1. Why Do Integration Tests Need a Real Broker?

A unit test can mock `JmsTemplate` or a publisher interface to confirm that a service calls the right method. It cannot test:

- Does the broker accept connections and authenticate the user and protocol?
- Is the queue created/resolved properly?
- Are persistent messages stored and read back?
- Does a JMS transaction rollback cause messages to be redelivered?
- Do headers, selectors, delivery modes, and provider-specific behaviors match the broker in use?
- Is the client actually compatible with the Classic/Artemis version in the deployment environment?

A real broker lets you test the **protocol and semantics between client and server**. However, integration tests do not replace unit tests: pure business tests should still run fast with mocks/fakes at appropriate boundaries.

```mermaid
flowchart TB
    T["JUnit 5 test"] --> TC["Testcontainers lifecycle"]
    TC --> D["Docker daemon"]
    D --> B["Real ActiveMQ broker"]
    T --> APP["Spring Boot application"]
    APP --> CF["JMS ConnectionFactory"]
    CF --> B
    T --> ASSERT["Send / receive / commit / rollback assertions"]
    B --> ASSERT
```

**Principle:** a test must own the lifecycle of the broker it depends on, or have an explicit contract with an external container. Never let a test silently use a developer's locally running broker at `localhost:61616`; results would then depend on personal machine state.

## 2. Choosing How to Manage Containers

| Approach | Lifecycle | Best suited when | Risks to manage |
|---|---|---|---|
| **Testcontainers static `@Container`** | One container for the whole test class; extension starts/stops automatically | Most Spring/JUnit integration tests | Spring context cache may hold a ConnectionFactory pointing to a stopped container |
| **Testcontainers instance `@Container`** | One container per test method | Tests require completely isolated broker state | Slow startup, high CPU/RAM consumption |
| **Manual `GenericContainer.start()/stop()`** | Test directly controls start/stop timing | Non-Spring Test Context tests or custom lifecycles | Must guarantee cleanup even when assertions/tests fail |
| **CI-managed Docker Compose/containers** | Pipeline starts before tests and tears down afterward | Standing up multiple services or staging-like environments | Tests do not own the container; must wait for readiness and clean up resources explicitly |

With one broker per test class, **static `@Container`** is usually the cleanest option. If a test needs to verify restart/persistence or failover, design dedicated containers and storage/networking for that test; do not treat the default `@Container` lifecycle as an HA environment.

### 2.1. Distinguishing Container Lifecycle from Broker Lifecycle

- **Container start:** Docker creates and runs the container process.
- **Broker ready:** the broker has initialized its journal/store, acceptors, and security policies; merely opening a TCP port does not guarantee readiness.
- **JMS connection ready:** a real client can establish a connection/session with the right protocol and credentials.
- **Test complete:** assertions have finished; Testcontainers then tears down the container according to its lifecycle.

`Wait.forListeningPort()` only checks that the port is listening. **The first JMS connection in the test is what confirms the broker and client communicate successfully.** If the image has a health check or version-stable readiness log, you can add a matching wait strategy; avoid hard-coding log strings without pinning the image version.

## 3. Preparing Dependencies for Spring Boot 3.x and Testcontainers

Maven example using Spring Boot dependency management and the Testcontainers BOM. The Testcontainers version is pinned for reproducible tests; projects can upgrade versions together per dependency policy.

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.testcontainers</groupId>
      <artifactId>testcontainers-bom</artifactId>
      <version>1.20.4</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <!-- Choose the provider the application actually uses. -->
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

With Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(platform("org.testcontainers:testcontainers-bom:1.20.4"))
    testImplementation("org.testcontainers:testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    implementation("org.springframework.boot:spring-boot-starter-artemis")
}
```

**Select only one provider for standard test profiles.** If the classpath has both Classic and Artemis starters simultaneously, Spring Boot may find multiple auto-configuration candidates; when you genuinely need to test both providers, split test modules/profiles or configure each `ConnectionFactory` explicitly. Spring Boot 3.x uses `jakarta.jms`; do not mix old `javax.jms` clients into the same example.

## 4. Standing Up an Artemis Container with `GenericContainer`

The example uses a version-pinned Artemis image. The image tag is part of the test fixture: when upgrading the broker, do so intentionally and rerun the integration suite.

### 4.1. Container Lifecycle per Test Class

```java
import java.time.Duration;
import java.util.UUID;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
class ArtemisMessagingIT {

    private static final String USER = "it_user";
    private static final String PASSWORD = "it_password";

    @Container
    static final GenericContainer<?> artemis =
        new GenericContainer<>(
            DockerImageName.parse("apache/activemq-artemis:2.37.0"))
            .withEnv("ARTEMIS_USER", USER)
            .withEnv("ARTEMIS_PASSWORD", PASSWORD)
            .withEnv("ANONYMOUS_LOGIN", "false")
            .withExposedPorts(61616)
            .waitingFor(Wait.forListeningPort())
            .withStartupTimeout(Duration.ofMinutes(2));

    @DynamicPropertySource
    static void brokerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.artemis.mode", () -> "native");
        registry.add("spring.artemis.broker-url",
            () -> "tcp://" + artemis.getHost()
                + ":" + artemis.getMappedPort(61616));
        registry.add("spring.artemis.user", () -> USER);
        registry.add("spring.artemis.password", () -> PASSWORD);
    }

    @Autowired
    ConnectionFactory connectionFactory;

    // Test methods are added below.
}
```

**Lifecycle explanation:**

- `@Testcontainers` registers the JUnit 5 extension to manage `@Container` fields.
- `static @Container` starts one broker before the test class and stops it after the class; all tests in the class share the container.
- `withExposedPorts(61616)` tells Docker to publish the broker port. Testcontainers maps it to a **dynamic host port**, never assuming the host port is always `61616`.
- `getHost()` and `getMappedPort(61616)` construct an endpoint reachable by the test JVM, even in CI using a remote Docker host.
- `@DynamicPropertySource` injects URL/user/password into the Spring Environment **before the application context creates ConnectionFactory**.
- `withStartupTimeout` bounds startup time; if the broker fails to open the port, the test fails instead of hanging forever.

Official Artemis images typically use `ARTEMIS_USER` and `ARTEMIS_PASSWORD` to create credentials; pin the image tag and verify the environment variable contract of the exact image in use. If your organization uses an internal image, adapt the image/env section to the controlled fixture.

### 4.2. Why Not Hard-Code `localhost:61616`?

Docker usually maps container port 61616 to a random host port to avoid collisions:

```text
Container port: 61616
Host:           127.0.0.1
Mapped port:    32791 (example, not fixed)
Broker URL:     tcp://127.0.0.1:32791
```

If test configuration still points to `tcp://localhost:61616`, the test may accidentally connect to another local broker, or fail when that port is not published. Using `getHost()`/`getMappedPort()` is the way to obtain the Docker-assigned endpoint.

**Do not publish web console port 8161 if tests do not need it.** Expose only the ports the tests actually use to minimize exposure.

### 4.3. Readiness Must Be Checked at the Right Layer

```java
// Add this method to the ArtemisMessagingIT class in Section 4.1.
@Test
void canCreateRealJmsConnection() throws Exception {
    try (Connection connection = connectionFactory.createConnection()) {
        assertNotNull(connection);
        // Creating a connection succeeds as a JMS protocol smoke check.
    }
}
```

This is an **additional method inside the `ArtemisMessagingIT` class in Section 4.1**; do not create a second subclass. The same container and Spring context are used for both the smoke test and message tests.

An open TCP port does not prove credentials, protocol, broker security, or queue policies are correct. If `createConnection()` fails, inspect container logs, user/password, protocol acceptors, and the mapped endpoint.

## 5. Testing Send/Receive and Rollback Against a Real Broker

A meaningful test should go through the real provider client, use an isolated destination, and verify results from the broker. The following example uses `jakarta.jms.JMSContext` with **a transacted session**.

### 5.1. Testing Persistent Messages and Redelivery

```java
// Add this method to the ArtemisMessagingIT class in Section 4.1.
@Test
void persistentMessageIsRedeliveredAfterRollback() throws Exception {
    String queueName = "it.orders."
        + UUID.randomUUID().toString().replace("-", "");
    String body = "order-42";

    try (JMSContext context =
             connectionFactory.createContext(
                 JMSContext.SESSION_TRANSACTED)) {

        Queue queue = context.createQueue(queueName);
        JMSProducer producer = context.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);
        JMSConsumer consumer = context.createConsumer(queue);

        context.start();

        producer.send(queue, body);
        context.commit(); // Commit the send transaction.

        Message first = consumer.receive(5_000L);
        assertNotNull(first, "Broker did not deliver the message");
        assertInstanceOf(TextMessage.class, first);
        assertEquals(body, ((TextMessage) first).getText());

        context.rollback(); // Do not ACK the first delivery.

        Message redelivered = consumer.receive(5_000L);
        assertNotNull(redelivered, "Expected redelivery after rollback");
        assertTrue(redelivered.getJMSRedelivered());
        assertEquals(body, ((TextMessage) redelivered).getText());

        context.commit(); // Acknowledge the second delivery.
    }
}
```

**Reading the test in order:**

1. Generate a unique queue name so tests do not accidentally read messages from previous runs.
2. Create a JMS context in `SESSION_TRANSACTED` mode.
3. Producer sends a persistent message and commits the send transaction.
4. Consumer receives the message, then the test calls rollback so delivery is unacknowledged.
5. Consumer receives the message again; `JMSRedelivered` must indicate this is a redelivery.
6. Commit the second receive so the queue retains no test messages.

`createQueue()` creates a client-side destination handle; whether the **physical queue is auto-created** depends on broker policy. The test fixture must pre-provision the queue or enable appropriate auto-create in the test broker configuration. Do not assume production also enables auto-create.

### 5.2. A Note on Redelivery Assertions

JMS defines the `JMSRedelivered` flag to signal that a delivery was previously attempted but not successfully acknowledged. If a test only checks that the body is the same without checking this flag, it proves the message was received again but does not clearly verify redelivery semantics.

`JMSXDeliveryCount` can provide additional delivery-count evidence depending on provider/JMS version, but you should not rely on it if the broker/client in use does not supply that property. Verify your actual provider and cap retries to avoid poison-message loops.

### 5.3. Tests Must Isolate Destinations

Isolation techniques:

- Prefix queue names with `it.` and append a UUID per test.
- Give each test class its own broker if test state interferes across classes.
- If using fixed queues, drain messages and verify the queue is empty before/after tests.
- If auto-creating queues, enforce resource limits and delete test queues via the appropriate management API; never purge business queues.
- Include `runId`/`eventId` in bodies/properties to correlate logs when tests time out.

Do not share one queue across parallel tests without a mechanism to distinguish messages. Otherwise, tests can consume each other's messages and produce false positives.

## 6. Variant for ActiveMQ Classic

Classic and Artemis both support JMS, but use different clients/protocols and broker configurations. Testcontainers `GenericContainer` can run a Classic image and pass the dynamic endpoint into Spring Boot.

### 6.1. Classic Container

```java
@Container
static final GenericContainer<?> classic =
    new GenericContainer<>(
        DockerImageName.parse("apache/activemq-classic:5.18.5"))
        .withExposedPorts(61616)
        .waitingFor(Wait.forListeningPort())
        .withStartupTimeout(Duration.ofMinutes(2));
```

Spring Boot properties for Classic:

```java
@DynamicPropertySource
static void classicProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.activemq.broker-url",
        () -> "tcp://" + classic.getHost()
            + ":" + classic.getMappedPort(61616));
    // Register user/password per the test image's security fixture.
}
```

Application dependencies use `spring-boot-starter-activemq` instead of `spring-boot-starter-artemis`. Choose a Classic client **compatible with Spring Boot 3.x's Jakarta JMS namespace**; do not mix an old `javax.jms` Classic client into the same context. Classic 5.x brokers can communicate over OpenWire with a compatible client, but you must test the version matrix rather than relying solely on an open TCP port.

**Credentials:** default users and credential environment variables vary by image tag/entrypoint. Do not copy `admin/admin` or env variable names from one image to another without checking the fixture configuration. Create dedicated test credentials with minimum required permissions and never use production passwords.

### 6.2. When to Split Tests by Provider?

| Goal | Recommended fixture |
|---|---|
| Verify app running on Artemis | Artemis image + Artemis client + `spring.artemis.*` |
| Verify app running on Classic | Classic image + Classic-compatible client + `spring.activemq.*` |
| Compare the same JMS contract on both | Two separate test profiles/CI jobs, same contract tests with different provider fixtures |
| Verify Classic Network of Brokers | Multiple Classic containers with dedicated connector configs and network |
| Verify Artemis HA/replication | Primary/backup containers, network, storage, and fault injection matching the HA model |

Do not enable both starters and let auto-configuration guess which broker to connect to. If both providers are needed in the same JVM, declare named/qualified `ConnectionFactory` and `JmsTemplate` beans explicitly; separate test runs are usually easier to diagnose.

## 7. Manual Container Lifecycle

Not every test needs `@Testcontainers`. In plain JUnit tests, you can start/stop `GenericContainer` directly:

```java
import java.time.Duration;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

class ManualArtemisLifecycleTest {

    private static GenericContainer<?> broker;

    @BeforeAll
    static void startBroker() {
        broker = new GenericContainer<>(
            DockerImageName.parse("apache/activemq-artemis:2.37.0"))
            .withEnv("ARTEMIS_USER", "it_user")
            .withEnv("ARTEMIS_PASSWORD", "it_password")
            .withEnv("ANONYMOUS_LOGIN", "false")
            .withExposedPorts(61616)
            .waitingFor(Wait.forListeningPort())
            .withStartupTimeout(Duration.ofMinutes(2));

        broker.start();
    }

    @AfterAll
    static void stopBroker() {
        if (broker != null) {
            broker.stop();
        }
    }

    // Create ConnectionFactory after startBroker(), using getHost()
    // and getMappedPort(61616) to connect in tests.
}
```

`@BeforeAll`/`@AfterAll` make the lifecycle explicit, but the test must ensure `stop()` runs even if setup or assertions fail. The Testcontainers JUnit extension usually manages cleanup more safely; use manual lifecycle only for specific reasons.

**Do not use this pattern verbatim with `@SpringBootTest` if the Spring context initializes before `@BeforeAll` runs.** Spring needs the broker endpoint when loading configuration; in that case, use static `@Container` with `@DynamicPropertySource`, or explicitly manage context bootstrap order.

### 7.1. Container per Test Method

If every test must start from a clean broker, declare `@Container` as an **instance field**:

```java
@Testcontainers
class IsolatedBrokerTest {

    @Container
    GenericContainer<?> broker =
        new GenericContainer<>(
            DockerImageName.parse("apache/activemq-artemis:2.37.0"))
            .withEnv("ARTEMIS_USER", "it_user")
            .withEnv("ARTEMIS_PASSWORD", "it_password")
            .withExposedPorts(61616)
            .waitingFor(Wait.forListeningPort());

    @Test
    void testOne() {
        // Fresh container for this test method.
    }

    @Test
    void testTwo() {
        // Different container; shares no broker state with testOne.
    }
}
```

This increases isolation at the cost of broker startup time. Choose it only when test state cannot be cleaned safely or the test deliberately verifies bootstrapping from an empty state.

## 8. Spring Test Context Cache and Stopped Containers

Spring TestContext can **cache the ApplicationContext** for reuse across test classes with equivalent configurations. Meanwhile, a static Testcontainers container stops when its test class finishes. Those two lifecycles do not always align:

```text
Test class A:
  Container A starts
  Spring context A creates ConnectionFactory pointing to hostPort A
  Tests run
  Container A stops

Test class B:
  Spring may reuse context A
  ConnectionFactory still points to expired hostPort A
  Test B fails to connect
```

Three ways to handle this:

1. **One singleton container for the whole suite:** suitable when tests share one broker fixture; manage its lifecycle in a base test class and stop only after the entire suite.
2. **Dedicated context per test class:** use `@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)` when you need to close the context after the class, preventing reuse of a ConnectionFactory pointing to a stopped container.
3. **Separate profiles/configurations:** when providers, ports, or broker topologies differ, ensure Spring creates distinct contexts per differing property/configuration.

`@DirtiesContext` closes the Spring context; it does **not** delete broker data or replace Testcontainers cleanup. Conversely, Testcontainers stops the broker but does not automatically refresh cached Spring beans.

Do not enable Testcontainers reusable containers by default in CI. Reuse can carry state across runs and make tests depend on stale data; if used for local development, keep it clearly separated from tests validating isolation.

## 9. Container Networking, Ports, and Broker Topology

### 9.1. Host Port and Container Port Are Two Different Concepts

When the test JVM runs on the host:

```java
String brokerUrl = "tcp://" + broker.getHost()
    + ":" + broker.getMappedPort(61616);
```

When an application container connects to a broker **on the same Docker network**, do not use the host-mapped port. Create a network and alias:

```java
import org.testcontainers.containers.Network;

static final Network network = Network.newNetwork();

static final GenericContainer<?> broker =
    new GenericContainer<>(
        DockerImageName.parse("apache/activemq-artemis:2.37.0"))
        .withNetwork(network)
        .withNetworkAliases("artemis")
        .withExposedPorts(61616);
```

Another container on the same network can connect to:

```text
tcp://artemis:61616
```

This is an **internal Docker network address**, not an endpoint for the host JVM. Using `getMappedPort()` from inside another container may not route as expected. Decide explicitly whether the test client runs on the host or inside a container.

### 9.2. HA Tests Require Multiple Containers and Real Fault Models

A single broker container suffices for send/receive, selectors, transactions, and redelivery. It is **not enough** to verify:

- ActiveMQ Classic shared-store master/standby or Network of Brokers.
- Artemis primary/backup shared-store or replication.
- Client failover when the active node is killed.
- Split-brain, quorum, storage outages, and recovery RTO/RPO.

Those tests require multiple broker containers, connector/HA configuration, dedicated network/storage, health checks, and controlled fault injection. Never mark an "HA test PASS" simply because a single broker container started successfully.

## 10. Persistence and Restarts: Is Container Data Preserved?

Containers by default use an ephemeral filesystem layer. When a container is removed, data in its writable layer is lost. Therefore, container tests **do not automatically prove persistence across creating a new container**.

Distinguish:

- **Restarting the process inside the same container:** data in the data directory may survive if the broker shuts down/restarts properly.
- **Stopping/starting the same container object:** inspect Testcontainers/Docker behavior and the image's data path; do not infer storage durability merely from calling `start()`.
- **Removing and recreating a new container:** requires a volume/bind mount targeting the exact persistent data directory and compatible broker config.
- **Backup/restore:** must test snapshots/backups created via real procedures, rather than substituting a live directory mount while writes occur.

If durability is the goal, first identify the **actual data directory of the image/version**, mount a named volume or host directory to that exact path, and verify file ownership and shutdown/recovery procedures. Never mount a guessed path; a wrong mount path lets the broker keep writing to temporary filesystem space while the test falsely assumes data is durable.

### 10.1. When Is a Volume Needed?

| Test type | Volume needed? | What it proves |
|---|---|---|
| Send/receive in a single run | Usually no | Basic protocol and routing |
| Commit/rollback/redelivery | Usually no | JMS transaction behavior on a running broker |
| Restart broker process in the same container | Possibly no, if data directory stays intact | Recovery after process restart |
| Recreate container and retain messages | **Yes** | Persistence across container replacement |
| Backup/restore or node migration | **Yes**, plus snapshot/restore procedure | Actual storage recovery capability |

A volume does not turn a single broker into HA. If testing replication, each node needs its own topology and storage per the HA policy.

## 11. Running Tests in CI and Troubleshooting Startup Failures

### 11.1. Runner Prerequisites

CI runners must have a Docker daemon or Testcontainers-compatible environment. Before debugging code, verify:

- The Docker daemon is running and the test user has access permissions.
- The runner can pull from the image registry for the right CPU architecture.
- Network/pull rate limits/proxies allow fetching the image.
- Random host ports published by Docker are reachable from the test JVM.
- RAM/CPU are sufficient to run the broker and application concurrently.
- Container logs are preserved when jobs fail.

Do not skip the entire integration suite simply because a runner lacks Docker in a release pipeline. If tests are defined as **required**, the pipeline must provide Docker; skip profiles should only be used for explicitly noted local workflows.

### 11.2. Sequential Pipeline Example

```yaml
steps:
  - name: Verify Docker
    run: docker info

  - name: Run unit and integration tests
    run: ./mvnw verify

  # Testcontainers automatically stops containers created by tests.
  # Retain test reports and logs if the verify step fails.
```

This is an **illustrative pipeline sequence snippet**; `steps` and `run` syntax must be placed inside your actual CI configuration (GitHub Actions, GitLab CI, or internal system). Do not copy it as a standalone YAML file expecting CI to parse it directly.

### 11.3. Capturing Container Logs on Failure

Testcontainers can provide container logs for diagnostics. Example in teardown or a failure hook:

```java
String brokerLogs = broker.getLogs();
System.err.println(brokerLogs);
```

Do not print credentials or sensitive message payloads to CI logs. You can use a log consumer/CI artifact to store logs under control; avoid logging full production-like traffic.

### 11.4. Common Failure Table

| Symptom | Common cause | Resolution |
|---|---|---|
| Docker environment not found | Docker daemon/socket unavailable | Check runner, socket permissions, and Docker context |
| Image pull timeout | Registry/proxy/rate limit | Pin image, cache valid images, or configure a mirror |
| Container started but JMS connect fails | Port listening before broker ready, wrong credentials/protocol | JMS smoke test, readiness log/healthcheck, and inspect logs |
| `Connection refused` | Wrong host port used or broker not listening yet | Use `getHost()`/`getMappedPort()` and startup timeout |
| Spring app still connects to old port | Context cache or property not overridden | Check `@DynamicPropertySource` and context lifecycle |
| Queue does not exist | Auto-create disabled or destination unprovisioned | Provision queue in fixture or enable matching test policy |
| Test receives stale messages | Queue state shared across tests | Dedicated destination, cleanup, and eventId |
| Passes locally, fails in CI | Docker networking, architecture, resources, or timing | Collect container logs, increase timeouts reasonably, remove hard-coded ports |
| Flaky when run in parallel | Shared queue/credentials/state or broker resource exhaustion | Dedicated queues, limit concurrency, avoid shared mutable fixtures |
| Restart test loses messages | Container data layer wiped or wrong volume path | Mount exact persistent data directory and verify recovery |

## 12. What Should Be Checked at Each Layer

| Layer | Appropriate assertions | What not to infer |
|---|---|---|
| **Container lifecycle** | Container start, port mapping, stop/cleanup | Broker is business-ready |
| **Broker readiness** | JMS connection/session created successfully | Queue policies and consumers process properly |
| **JMS protocol** | Send/receive, headers, selector, persistent delivery | DB side effects committed |
| **Transaction** | Commit/rollback, redelivery, ACK behavior | Exactly-once business processing |
| **Application** | Handler results, database state, idempotency | Broker HA or RPO=0 |
| **HA/DR** | Multi-node failover, data reconciliation, RTO/RPO | Every failure domain is protected |

Tests closer to the real system provide stronger integration-contract coverage, but are slower and harder to isolate. Keep a small, stable suite on every PR and a deeper HA/fault-injection suite on a schedule or dedicated pipeline.

## 13. Pre-Merge Checklist

- [ ] Tests use a **version/digest-pinned** broker image, not `latest`.
- [ ] The Testcontainers JUnit extension manages start/stop, or manual lifecycle cleans up on every exit path.
- [ ] The broker endpoint uses dynamic host and mapped port, not a fixed port on the machine.
- [ ] Wait strategy has a timeout; the first test verifies an actual JMS connection.
- [ ] User/password are dedicated test credentials, never production secrets.
- [ ] Spring properties are supplied via `@DynamicPropertySource` before the context builds ConnectionFactory.
- [ ] Test destinations are isolated; queue auto-create/provisioning is explicit.
- [ ] Tests cover send/receive and at least one core semantic like transaction rollback/redelivery.
- [ ] Container lifecycle does not conflict with the Spring context cache.
- [ ] Container logs and test reports are accessible on CI failure.
- [ ] Docker daemon and image registry are available in required CI stages.
- [ ] Durability/restart tests mount a volume at the exact data path; ephemeral containers are not confused with persistent stores.
- [ ] HA tests use multi-node topologies and dedicated fault injection, rather than inferring from single-broker tests.

## 14. Practice Exercises

1. Why is `static @Container` appropriate when a test class has multiple test methods, and when should an instance `@Container` be used?
2. A test using `tcp://localhost:61616` passes locally but fails in CI. Explain host port mapping and fix it with `getHost()`/`getMappedPort()`.
3. `Wait.forListeningPort()` passed, yet `ConnectionFactory.createConnection()` failed. List the readiness layers to inspect.
4. A Spring context was cached from test class A, while Testcontainers stopped broker A. Why might test class B still use the old URL? Give two fixes.
5. You need to test persistent messages across container replacement. Why must the volume mount the exact data directory and compatible broker configuration?
6. A send/receive test runs against Artemis while the production application uses Classic. What does that test prove and what does it leave unproved?
7. Why do shared queue names cause parallel integration tests to consume the wrong messages?
8. A transaction rollback test receives the message again with `JMSRedelivered=true`. Which semantics does that prove? Does it prove exactly-once?
9. When should CI/Docker Compose-managed broker containers be used instead of `@Container`?
10. To test Artemis primary/backup failover, what additional containers, networks, storage, and measurements are required beyond a single broker?

## 15. References

- [Testcontainers — JUnit 5 Quickstart](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `@Container` annotations, and lifecycle.
- [Testcontainers — Generic Container](https://java.testcontainers.org/features/creating_container/): `GenericContainer`, exposed ports, wait strategies, and startup timeout.
- [Testcontainers — Networking](https://java.testcontainers.org/features/networking/): mapped ports, host access, and container network aliases.
- [Testcontainers — Lifecycle and Singleton Containers](https://java.testcontainers.org/test_framework_integration/manual_lifecycle_control/): class/suite container management and manual lifecycle.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): injecting dynamic endpoints into the Spring Test Context.
- [Spring Boot — Artemis](https://docs.spring.io/spring-boot/reference/messaging/jms.html): Artemis starter and connection properties.
- [ActiveMQ Classic — Docker](https://activemq.apache.org/components/classic/documentation/docker-image): Classic broker image and configuration.
- [ActiveMQ Artemis — Docker](https://artemis.apache.org/components/artemis/documentation/latest/docker.html): image, environment variables, and running Artemis containers.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): JMS context, transactions, delivery modes, and redelivery semantics.

**Takeaway:** Integration tests must validate **real brokers and real clients**, but results are only trustworthy when container lifecycles are managed cleanly, dynamic endpoints are wired properly into Spring, broker readiness is verified via a JMS connection, and queue state is isolated. `@Container` automates start/stop; volumes are needed only when testing persistence across restarts/recreates; HA requires multiple brokers and a dedicated fault model.
