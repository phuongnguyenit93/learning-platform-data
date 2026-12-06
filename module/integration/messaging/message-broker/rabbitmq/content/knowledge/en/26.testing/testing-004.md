# Dynamic Broker Configuration and Isolating Virtual Hosts and Queues Across Tests

> **Chapter:** Testing  
> **Scope:** RabbitMQ integration testing with Java, Spring Boot, and Spring AMQP; dynamic broker connection provisioning with Testcontainers/`@DynamicPropertySource`, using `@ServiceConnection`, resource isolation via virtual hosts and unique queue names, resource lifecycle, cleanup, parallel test execution, and reliability verification.

## 1. Why Do RabbitMQ Tests Need Environment Isolation?

A system using RabbitMQ typically has several kinds of tests:

- Pure Java logic tests requiring no broker.
- Real send/receive tests with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings.
- Publisher confirms, consumer acknowledgements, retry, DLX/DLQ, and network failure tests.
- Load or resilience tests on a broker/cluster configured close to production.

If two tests simultaneously access the `orders.created.q` queue on a shared RabbitMQ instance, the following issues can occur:

1. Test A publishes a message and waits to receive it; Test B's consumer steals the message.
2. Test A calls `purgeQueue`, wiping the message Test B just published.
3. Test A declares `durable=false`, while Test B declares the same queue with `durable=true`, causing the broker to return `PRECONDITION_FAILED`.
4. A test fails mid-run and leaves behind queues, bindings, policies, or messages that break the next CI run.
5. Two parallel CI jobs share the same account, virtual host, and exchange/queue names; results depend on execution order.

These bugs make tests **flaky**: they pass in isolation, yet fail when the full suite runs. The root cause is not necessarily in business code; it may be **unintentionally shared broker state**.

The goal of this lesson is to give each test group a reproducible RabbitMQ environment, configure connections dynamically, and ensure tests do not step on each other's messages, queues, or topology.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish broker, virtual host, and queue isolation; choose the right level for test duration and cost.
- Use Testcontainers to provision RabbitMQ and pass host/port/user/vhost into Spring Boot before the `ApplicationContext` initializes.
- Write integration tests that send/receive via `RabbitTemplate` with dedicated queues/exchanges and clean up resources safely.
- Proactively create and delete virtual hosts in a shared broker when administrative privileges are available.
- Understand `@Container`, `@DynamicPropertySource`, `@ServiceConnection` lifecycles, `ApplicationContext` caching, and parallel test execution.
- Build a checklist to verify retry, DLX, quorum queues, ACKs, and publisher confirms in an isolated environment.

## 2. Three Isolation Levels When Testing

```mermaid
flowchart TD
    T[Test suite / CI] --> A[Dedicated broker per test class or test group]
    T --> B[Shared broker]
    B --> V1[Virtual host: it-orders]
    B --> V2[Virtual host: it-payments]
    V1 --> Q1[(Queue: it.orders.test-a...)]
    V1 --> Q2[(Queue: it.orders.test-b...)]
    V2 --> Q3[(Queue: it.payments.test-c...)]
```

| Isolation level | What is isolated? | Pros | Limitations |
| --- | --- | --- | --- |
| **Dedicated broker** | Queues, exchanges, bindings, users, policies, state, and most process-level broker resources | Easy to reproduce, minimal cross-test interference | Starting containers takes time and resources |
| **Dedicated virtual host** | AMQP namespace: queues, exchanges, bindings, and vhost-scoped permissions | Separates topology within the same broker; multiple suites can run in parallel | Shares CPU, disk, resource alarms, and broker-level cluster config |
| **Unique queue/exchange names** | Avoids resource name collisions if tests do not touch shared resources | Cheap, flexible, does not require admin rights to create vhosts | Tests still share vhost, permissions, policies, and other resources |

**Selection rule:** use a dedicated broker when changing broker-level settings, testing partitions/failures, or needing strong isolation. Use a dedicated vhost when running multiple test groups against a centralized broker. Use uniquely named queues/exchanges when sufficient to avoid collisions and tests do not touch shared resources.

### What Virtual Hosts Do Not Isolate

A virtual host is a logical namespace, **not a separate RabbitMQ server**. Virtual hosts on the same broker still share:

- Node/cluster CPU, RAM, disk, and network.
- Memory/disk alarms and certain broker-level resource control mechanisms.
- Enabled plugins, network availability, and broker restart timing.
- Node/cluster-level limits, depending on version and configuration.

Therefore, do not rely solely on a separate vhost and conclude that a performance measurement is unaffected by another test generating load on the same broker.

## 3. Broker Configuration Must Be Supplied at the Right Time

A static local configuration typically looks like:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
```

This configuration easily causes problems in CI: containers may be assigned a **random host port**, the Docker daemon may run through a different environment, and multiple jobs cannot simultaneously bind port 5672 on the host.

When using Testcontainers, retrieve configuration **from the running container**, for example:

```text
RabbitMQContainer
  host = container.getHost()
  mapped AMQP port = container.getAmqpPort()
  vhost = configured during broker creation / test setup
  user/password = credentials provided by test
            |
            v
Spring Environment
  spring.rabbitmq.host
  spring.rabbitmq.port
  spring.rabbitmq.virtual-host
  spring.rabbitmq.username
  spring.rabbitmq.password
            |
            v
ConnectionFactory -> RabbitTemplate / RabbitAdmin / @RabbitListener
```

Crucially, these values must be ready **before Spring creates the connection factory, `RabbitAdmin`, and listener containers**. Calling `System.setProperty(...)` inside a `@Test` method after the `ApplicationContext` has started is usually too late: the connection factory may already hold stale settings.

## 4. Maven Dependencies for Using a Real Broker in Integration Tests

Example Spring Boot project with `spring-boot-starter-amqp` for the application and test dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>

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
```

These are the common module names for **Testcontainers Java 1.x**; manage versions using the BOM matching Spring Boot/Testcontainers in the project. For newer Testcontainers lines that change module group/artifact names, use the exact artifact names and versions from that line's documentation; do not mix dependencies from two major versions.

Key imports in the examples:

- `org.testcontainers.containers.RabbitMQContainer`.
- `org.testcontainers.utility.DockerImageName`.
- `org.testcontainers.junit.jupiter.Container` and `Testcontainers`.
- `org.springframework.test.context.DynamicPropertyRegistry` / `DynamicPropertySource`.
- `org.springframework.amqp.rabbit.core.RabbitTemplate`.
- `org.springframework.amqp.core.AmqpAdmin`.

**Runtime requirement:** the test environment requires a Docker runtime compatible with Testcontainers; RabbitMQ inside the container must start sufficiently to accept AMQP connections. This is an **integration test with a real broker**, not a pure Java unit test. If CI lacks Docker, configure a test broker service another way; do not point tests at a production broker just to "make them run".

## 5. Dynamic Broker Using `RabbitMQContainer` and `@DynamicPropertySource`

This is a direct, easy-to-control approach that avoids binding fixed host ports. The example creates **a dedicated broker per test class**.

```java
package com.example.messaging;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest
class RabbitMqIsolationIT {

    private static final String USER = "it_user";
    private static final String PASSWORD = "it_password";
    private static final String VHOST =
            "/it_orders_" + UUID.randomUUID().toString().replace("-", "");

    @Container
    static final RabbitMQContainer RABBITMQ =
            new RabbitMQContainer(DockerImageName.parse("rabbitmq:4-management"))
                    .withEnv("RABBITMQ_DEFAULT_USER", USER)
                    .withEnv("RABBITMQ_DEFAULT_PASS", PASSWORD)
                    .withEnv("RABBITMQ_DEFAULT_VHOST", VHOST);

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBITMQ::getHost);
        registry.add("spring.rabbitmq.port", RABBITMQ::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> USER);
        registry.add("spring.rabbitmq.password", () -> PASSWORD);
        registry.add("spring.rabbitmq.virtual-host", () -> VHOST);
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    AmqpAdmin amqpAdmin;

    @Test
    void routesMessageThroughAnIsolatedExchangeAndQueue() {
        String id = UUID.randomUUID().toString();
        String exchangeName = "it.orders.exchange." + id;
        String queueName = "it.orders.queue." + id;
        String routingKey = "orders.created";

        DirectExchange exchange = new DirectExchange(exchangeName, false, false);
        Queue queue = QueueBuilder.nonDurable(queueName).build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with(routingKey);

        try {
            amqpAdmin.declareExchange(exchange);
            amqpAdmin.declareQueue(queue);
            amqpAdmin.declareBinding(binding);

            rabbitTemplate.convertAndSend(
                    exchangeName, routingKey, "event-123");

            Object received =
                    rabbitTemplate.receiveAndConvert(queueName, 5_000L);

            assertEquals("event-123", received);
        } finally {
            amqpAdmin.deleteQueue(queueName);
            amqpAdmin.deleteExchange(exchangeName);
        }
    }
}
```

### Why Does This Example Isolate Tests?

- `RabbitMQContainer` uses a **dynamically mapped AMQP port**. The test does not depend on fixed host port 5672.
- The container is managed by JUnit/Testcontainers' static `@Container` lifecycle; each test class gets its own container unless intentionally shared.
- The vhost inside the container is created from the `RABBITMQ_DEFAULT_VHOST` environment variable **before the broker starts**. The default user `it_user` created by the container corresponds to that vhost.
- `@DynamicPropertySource` registers suppliers so Spring uses the exact host/port/vhost/user/password when initializing the `ApplicationContext`.
- Each method execution creates fresh exchange/queue names using a UUID, preventing name collisions if methods are re-run or tests run in parallel on the same broker.
- `finally` ensures cleanup even when assertions fail.

For real code, specify a concrete, project-supported image tag rather than `latest`. The `rabbitmq:4-management` tag here illustrates the RabbitMQ 4 line with the management plugin; to test production compatibility, pin a specific verified version.

**Note on cleanup:** if `declareExchange` fails before the queue is created, `deleteQueue` may not be necessary. The example uses `finally` to show the principle of always cleaning up; in dedicated test infrastructure, you can check resource existence and log cleanup errors separately so they do not mask the original assertion failure.

### Which Test Classes Have Permission to Create Topology?

The example above only requires `AmqpAdmin` to be auto-configured by Spring Boot. If the application sets `spring.rabbitmq.dynamic=false` or lacks `AmqpAdmin`, you must supply an appropriate admin bean yourself or manage topology in test setup. Do not assume that declaring `@Bean Queue` guarantees the broker has finished creating it.

## 6. `@ServiceConnection`: A More Concise Option in Supported Spring Boot Versions

With Spring Boot **3.1+** and Testcontainers integration, `@ServiceConnection` can automatically generate connection details for the application from the container, reducing the number of properties to register manually.

Conceptual example:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RabbitServiceConnectionIT {

    @Container
    @ServiceConnection
    static final RabbitMQContainer RABBITMQ =
            new RabbitMQContainer(DockerImageName.parse("rabbitmq:4-management"));

    // @Autowired RabbitTemplate / @Test ...
}
```

You must add the `spring-boot-testcontainers` test dependency matching Spring Boot, alongside Testcontainers' RabbitMQ module. `@ServiceConnection` tells the framework that the container is a source of **RabbitMQ connection details**. This works well when you only need a test broker with standard connection settings.

When intentionally creating a **non-default dedicated vhost** or needing control over credentials, verify that the connection details of your configuration supply the exact vhost. If discrepancies arise due to API/container customizers, use `@DynamicPropertySource` or a configuration supported by your Spring Boot version to supply exact values. Do not combine `@ServiceConnection` with a set of conflicting `spring.rabbitmq.*` overrides without controlling precedence.

| Technique | Pros | When to choose |
| --- | --- | --- |
| `@DynamicPropertySource` | Full control over host/port/vhost/credentials, works across many Spring Test versions | Tests needing a custom vhost, custom queue names, or complex environments |
| `@ServiceConnection` | Less boilerplate, framework wires the matching service type | Supported by Spring Boot, standard test broker |
| Static properties in `application-test.yml` | Simple if the test broker is already statically provisioned by CI | Only when the endpoint is truly stable and not an uncontrolled shared environment |

## 7. Using a Shared Broker with Dedicated Virtual Hosts per Suite

In large CI setups, tests sometimes share a staging/test RabbitMQ broker to reduce container startup time. In that case, **a dedicated vhost per test suite or CI job** separates namespaces.

Example list:

```text
it-orders-pull-1023
it-payments-pull-1024
it-shipping-pull-1025
```

Vhost names should be unique per **run/suite**; avoid using only the service name if two pipelines for the same service can run concurrently.

### Vhost Provisioning Flow

```mermaid
sequenceDiagram
    participant CI as CI Test Setup
    participant Admin as Broker Admin / RabbitMQ Management API
    participant Broker as RabbitMQ
    participant App as Spring Test Application
    CI->>Admin: Create vhost with unique name
    Admin->>Broker: add_vhost
    CI->>Admin: Grant permissions to test user on vhost
    Admin->>Broker: set_permissions
    CI->>App: Provide vhost, host, port, and credentials
    App->>Broker: Connect to the right vhost
    App->>Broker: Declare test queue/exchange/binding
    App->>Broker: Publish/consume and assertions
    App-->>CI: Test results
    CI->>Admin: Clean up this run's vhost
    Admin->>Broker: delete_vhost
```

You can use RabbitMQ administrative commands (run in a broker/container environment with permissions) to create a vhost and grant permissions:

```bash
rabbitmqctl add_vhost it-orders-run-1023
rabbitmqctl set_permissions -p it-orders-run-1023 it_user ".*" ".*" ".*"

# Run only after all tests owning the vhost have stopped:
rabbitmqctl delete_vhost it-orders-run-1023
```

The commands above **illustrate administrative operations**, not commands required inside every test. The broker must have user `it_user` and appropriate admin privileges; do not create powerful credentials or grant broad permissions on production vhosts from tests. With the RabbitMQ Management HTTP API, you can create/delete vhosts and set permissions using admin credentials; if the vhost contains special characters like `/`, the URL path must be properly percent-encoded.

**Ordering is critical:** the vhost must exist and the test user must have permissions before Spring opens the AMQP connection. If you create the vhost in `@BeforeEach` after the Spring `ApplicationContext` has already connected, listeners may already have failed startup. Perform provisioning during **test setup/CI bootstrap before the application initializes its context**.

### Supplying Corresponding Properties

```yaml
spring:
  rabbitmq:
    host: test-broker.internal
    port: 5672
    virtual-host: it-orders-run-1023
    username: it_user
    password: test-secret-from-ci
```

The YAML above illustrates the properties. Production must never store plaintext passwords in a repository; CI should inject credentials from a secret store. When using Testcontainers, similarly **do not hardcode host/port**; read them from the container API.

### Permissions Within Each Vhost

RabbitMQ has `configure`, `write`, and `read` permissions scoped per virtual host. Tests that need to create topology must have appropriate permissions. When topology declaration is unnecessary, narrower permissions can be granted. The broker administrator account used to create vhosts has higher privileges and should be separated from the credentials used by the test application.

Do not grant every test user broker-wide management permissions for cleanup convenience. Restrict the user to that run's test vhost, and let test infrastructure teardown delete the vhost.

## 8. Isolating Queue, Exchange, and Binding Names Within the Same Vhost

Even with a dedicated vhost per suite, **tests within a suite may still run in parallel**. If two methods both use `it.orders.q`, they can still steal each other's messages.

### Generating Unique Names per Test

One naming convention:

```text
it.<module>.<test-name>.<run-id>.<random-id>
```

Examples:

```text
it.orders.publishCreated.1023.6fb59a...
it.orders.retryToDlq.1023.3bc912...
```

Names must not contain sensitive data. Mind broker/client resource name length limits and practical naming conventions; avoid stuffing full test display names into queue names if they are too long or contain awkward characters.

Java:

```java
String suffix = java.util.UUID.randomUUID().toString();
String queueName = "it.orders.q." + suffix;
String exchangeName = "it.orders.x." + suffix;
String routingKey = "orders.created";
```

Use fresh names for both the test exchange and queue. If a test does not need a custom exchange, it can send to the **default exchange** with the queue name as the routing key; however, testing routing through topic/direct exchanges requires declaring separate exchanges/bindings.

### When Listeners Have Hardcoded Queue Names via Annotations

For example:

```java
@RabbitListener(queues = "app.orders.created.q")
public void consume(String body) {
    // ...
}
```

If tests start multiple `ApplicationContext` instances pointing to a shared vhost with a fixed queue name, listeners can **compete for deliveries** and break assertions. There are two options:

1. Read the queue name from a property **before context creation**, e.g., `@RabbitListener(queues = "\${app.orders.queue}")`, and supply a distinct `app.orders.queue` per test class/context.
2. Use a dedicated broker/vhost so production topology remains intact without altering annotations.

The first option is useful in tests where the architecture allows configuring queue names. If multiple test methods in **one cached context** each need a different queue, annotations normally do not swap queues simply because a test variable changes after the listener has started. In that case, isolate per test class or explicitly manage listener container and context lifecycles.

### Why `purgeQueue` Alone Is Insufficient

`purgeQueue` removes **ready** messages remaining in the queue; it does not separate messages currently **unacked** by another consumer. In parallel tests, purging can break another test using the same queue; nor does it resolve bindings, policies, active consumers, or queue-type conflicts. Thus **unique queues/vhosts** are better than "purging the queue before every test" for avoiding races.

## 9. Auto-Delete, Exclusive, and Manual Cleanup

RabbitMQ provides resource lifecycle attributes:

| Declaration | Meaning | Caveat when used in tests |
| --- | --- | --- |
| `durable=false` | Queue does not survive a broker restart | Does not mean it auto-deletes when the test finishes |
| `autoDelete=true` | Queue is deleted after the last consumer unsubscribes, if it ever had a consumer | Tests that only publish/receive via `basic.get` may never trigger deletion |
| `exclusive=true` | Queue belongs only to the connection that created it; typically deleted when that connection closes | Can conflict if `RabbitAdmin`, `RabbitTemplate`, and listeners use different connections |
| `AnonymousQueue` | Queue with an auto-generated name, convenient for temporary cases | Must understand auto-delete/exclusive lifecycle and not share immutable names across tests |
| `deleteQueue` | Deletes the specified queue | Never accidentally delete shared or production queues |
| `deleteExchange` | Deletes the specified exchange | Only delete exchanges owned by the test |

**Practical rule:** whichever test creates a resource is responsible for deleting it; never delete resources owned by another test or environment.

```java
String queueName = "it.events." + UUID.randomUUID();
Queue queue = QueueBuilder.nonDurable(queueName).build();

amqpAdmin.declareQueue(queue);
try {
    // Arrange -> Act -> Assert
} finally {
    amqpAdmin.deleteQueue(queueName);
}
```

When a test fails, cleanup must still execute. When a test uses a dedicated container per class, stopping the container also destroys ephemeral broker resources; however, explicit cleanup keeps tests disciplined, especially when sharing a container across methods.

### Warning for Parallel Tests

Suppose tests A and B share **the same** exchange named `it.exchange`. A finishes first and calls `deleteExchange("it.exchange")`; B fails while publishing. Even if the two tests have independent queues, the exchange is still shared mutable state and must be managed according to **ownership scope**:

- Suite-wide shared resources: created once before the suite, cleaned up once after the suite.
- Method-scoped resources: use unique names for exchanges, queues, and bindings alike.
- Never use a shared `@AfterEach` to delete "all queues starting with `it.`" while other tests are running.

## 10. Spring `ApplicationContext` Caching and Dynamic RabbitMQ Config

Spring Test can **cache the `ApplicationContext`** across test classes for speed. This is helpful, but causes confusion when different test classes must connect to different brokers/vhosts.

For example:

```text
TestClass A -> broker A, vhost A -> Spring context X
TestClass B -> broker B, vhost B -> needs Spring context Y

If Spring accidentally reuses X, B's connection factory
may still use A's host/port/vhost.
```

`@DynamicPropertySource` registers suppliers, but these properties must be consumed when Spring creates the beans. If subclasses inherit the same `@DynamicPropertySource` method while dynamic values change per subclass, context caching may mismatch.

Ways to prevent this:

- Use **one stable broker per `ApplicationContext` scope** and do not change configuration across tests sharing that context.
- Organize each test class/group with genuinely distinct profiles, test properties, or context setups when different vhosts are needed.
- When Spring risks reusing a context with a new broker, use `@DirtiesContext` on the test class or configure an appropriate caching strategy so the context is recreated.
- Do not change `spring.rabbitmq.virtual-host` between methods and expect listeners/connections to reconfigure automatically.
- Avoid shutting down a singleton container while another context still holds a `ConnectionFactory` bean pointing to it.

```java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class IsolatedRabbitMqContextIT {
    // This test class has an isolated context/broker configuration.
}
```

`@DirtiesContext` is a tool to **control context reuse**, not a mechanism to create vhosts or clean queues. Overusing it slows down tests by reinitializing the `ApplicationContext`; use it only when needed and measure the cost.

## 11. Sharing a Container for Speed: When Is It Safe?

There are two patterns:

- Dedicated broker per test class: strong isolation, but multiple containers are started.
- Shared broker/container across multiple test classes: faster after warm-up, but state is easily shared.

If using a static singleton container for the whole suite, you must:

1. Define the container's lifecycle precisely and prevent it from being stopped while other tests still use it.
2. Provide a separate vhost or unique names for each test class/group.
3. Ensure tests do not alter broker-wide policies, plugins, or resource limits that affect other groups.
4. Register Spring properties at the proper scope and avoid cached contexts pointing to cleaned-up brokers/vhosts.
5. Clean up resources by owner; never run global purge/delete while other tests run.
6. Bound parallelism according to Docker/RabbitMQ/CI resources.

**Beware of Testcontainers reuse mode:** reusing a container across runs can retain broker state longer than expected. Do not enable reuse solely for speed while ignoring isolation, lifecycle, and cleanup. A broker holding leftover messages from a previous run is a very hard-to-diagnose source of flakiness.

In CI with multiple runners, a shared container inside one JVM process is not automatically shared across those runners; if actually sharing an external CI broker, separate vhosts/run IDs must be used.

## 12. Dedicated Virtual Host vs. UUID-Named Queues: Deciding by Test Type

| Test case | Recommended isolation level | Reason |
| --- | --- | --- |
| Unit tests for routing key builders, message mappers | No broker needed | Fast; pure Java or mocks |
| Publish/receive via default exchange | Unique queue in test broker | No delivery contention |
| Topic exchange routing/binding | Unique exchange and queue | No topology collisions |
| Listeners consuming the wrong queue in parallel | Dedicated vhost or broker; separately configured queue name | Prevents competing consumers |
| DLX, TTL, retry queues | Dedicated vhost or unique entire topology | Prevents dead-lettering from affecting other tests |
| Classic/quorum queue attribute compatibility | Dedicated broker/vhost, explicit queue name | Does not change shared queue types |
| Publisher confirms and mandatory returns | Dedicated test broker or controlled topology | Needs control over routing and publish timing |
| Broker restarts, resource alarms, or plugin config | **Dedicated broker** | Vhosts do not isolate broker-level settings |
| Load/performance tests | Dedicated broker/cluster | Prevents resource contention from skewing metrics |

If a test involves multiple retry/DLQ queues, apply **the same suffix** to the entire topology belonging to that test (work exchange, work queue, retry exchange, retry queue, DLX, DLQ, bindings). Renaming only the work queue while sharing a DLQ still causes tests to compete for failed messages.

## 13. Deterministically Waiting for Message Outcomes

RabbitMQ and `@RabbitListener` operate asynchronously. A test like:

```java
rabbitTemplate.convertAndSend("it.exchange", "created", payload);
assertEquals(1, repository.count());
```

can fail because the assertion runs **before** the listener receives and commits to the DB. Avoid `Thread.sleep(2000)` as a hard wait; it is slow on fast machines and flaky on slow CI.

Use **eventually assertions** with a timeout, such as the Awaitility library:

```java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

rabbitTemplate.convertAndSend(exchangeName, routingKey, payload);

await().atMost(Duration.ofSeconds(10))
       .pollInterval(Duration.ofMillis(100))
       .untilAsserted(() ->
               assertEquals(1L, repository.countByEventId(eventId)));
```

This snippet assumes the test has the Awaitility dependency, repository, and `eventId` variable; it illustrates the method of verifying final outcomes, not a complete test class. Choose a timeout large enough for CI infrastructure and workload, yet not unbounded so real bugs are not masked.

### Distinguishing Observation Milestones

1. **Publisher method return:** only tells you the client made the call; confirm may still be pending.
2. **Publisher confirm ACK:** the broker accepted responsibility according to queue type and publish settings.
3. **Message appears in queue:** observable or verifiable via consumption.
4. **Listener invocation:** the consumer started processing, not necessarily committed.
5. **Business state committed:** business operation completed in the database.
6. **Consumer ACK:** the broker was notified that the delivery was handled.
7. **DLQ holds failed message:** the system moved the error per topology/policy, not that the bug is fixed.

Tests must **assert at the right milestone** for the requirement. If a test verifies idempotency, asserting only broker message count is insufficient; you must assert DB/API side effects are not duplicated.

## 14. Testing Listener Isolation in Spring Boot

When using `@RabbitListener`, keep in mind that the listener container usually starts automatically when the `ApplicationContext` initializes, changing queue state even before the test method executes.

A listener configured to obtain its queue name from a property:

```java
package com.example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final OrderService service;

    public OrderCreatedListener(OrderService service) {
        this.service = service;
    }

@RabbitListener(queues = "${app.orders.queue}")
    public void handle(String event) {
        service.handle(event);
    }
}
```

For a test class, provide `app.orders.queue` as a unique queue name for that class **before the context starts**, and ensure that queue exists or the topology bean creates that exact name. If the same name is used across two contexts, competing consumers will still occur; instead of mutating properties per test method, pick a fixed name per context.

If a test only checks publish/route via `RabbitTemplate.receiveAndConvert(...)`, avoid letting the application listener consume the queue the test is reading. You can use a test-specific queue with no listener, or disable listener auto-startup in that test and manage container start/stop explicitly. Do not rely on luck for execution order between two consumers.

### Never Reuse Production Queues for Tests

Never let tests use the production vhost and call `purgeQueue` or `deleteQueue`. Those actions can destroy real messages. Always use explicit test brokers, vhosts, and credentials; design safeguards such as `it.*` naming, restricted permissions, and environment checks before running cleanup operations.

## 15. Testing Publisher Confirms, Returns, and Routing

When testing reliable publishing:

- Enable publisher confirms on the connection factory, e.g., `spring.rabbitmq.publisher-confirm-type=correlated`.
- Enable `spring.rabbitmq.publisher-returns=true` and set mandatory on the template if detecting unroutable messages.
- Create **test-specific** exchanges/bindings so you can deliberately construct routable and unroutable cases.
- Wait for confirms/returns using correlated APIs/callbacks, not just waiting for `convertAndSend` to return.
- Attach an event ID so that if the same logical event is retried, consumers can deduplicate.

Example configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

A publisher ACK **does not prove a message has a destination queue**; an unroutable publish can still be confirmed by the broker. With mandatory enabled, returned messages distinguish unroutable outcomes. Tests must also verify the right vhost; an exchange with the same name in a different vhost is a **different** resource, not a shared exchange.

### Choosing Verification Scenarios

| Test | Setup | What to assert |
| --- | --- | --- |
| Successful route | Unique exchange, queue, binding matching key | Exact body in queue |
| Return on unroutable | Exchange exists, no matching binding, mandatory | Returned message metadata present |
| Publisher confirm | Correlated confirm type and correlation data/callback | ACK/NACK result observed |
| Dead-letter | Unique work queue, DLX, DLQ, error/reject without requeue | Message appears in the exact DLQ |
| Consumer redelivery | Worker does not ACK then stops connection | Message received again, business logic not duplicated |
| Message TTL | Appropriate queue/TTL and sufficient clock margin | Message expires per semantics, without expecting millisecond precision |

Do not cram every verification into one giant test. Distinct failure modes should have distinct test cases so failures are easy to diagnose.

## 16. Testing DLX/DLQ and Retries Without Affecting Other Tests

A failure-testing topology includes:

```mermaid
flowchart LR
    P[Test Publisher] --> E{it.jobs.exchange.X}
    E --> Q[(it.jobs.queue.X)]
    Q -->|reject requeue=false| D{it.jobs.dlx.X}
    D --> DLQ[(it.jobs.dlq.X)]
    DLQ --> A[Test assertion / inspection]
```

Each test needs its own:

- Work exchange and work queue.
- Dead-letter exchange and dead-letter queue.
- Corresponding routing keys/bindings if collisions are possible.
- Retry queue and TTL/arguments if testing delayed retries.

Note that **`requeue=true` messages do not go to the DLX**; they return to the queue per broker policy and can create a poison-message loop. When asserting DLQ arrival, use reject/NACK without requeue or an error/recoverer leading to a final reject, and verify DLX/bindings are declared.

If a test uses a `quorum` queue, the broker must support quorum queues and replica policies; a single-node test can check basic API/topology, but **does not prove fault tolerance on node loss**. To verify HA, a dedicated cluster test broker is required.

## 17. Running Tests in Parallel: Avoiding Subtle Races

For example, JUnit Jupiter running multiple methods in parallel:

```text
Test A: declare exchange it.common.x
Test B: declare exchange it.common.x
Test A: delete it.common.x
Test B: publish to it.common.x -> NOT_FOUND
```

Even though A and B use differently named queues, **the shared exchange is still shared mutable state**. Other races include:

1. One test alters vhost policies/permissions while another test declares a queue.
2. Test cleanup runs too early while a listener is still handling a delivery.
3. Spring `ApplicationContext` caching causes containers A and B to connect to what was thought to be different brokers.
4. Spring auto-declaration recreates a queue right after a test deletes it because a connection reopened.
5. An earlier test leaves a message with the same event ID, tricking a later test into thinking idempotency behaved incorrectly.
6. Vhost setup or cleanup runs while another CI job is still using that vhost.

Mitigations:

- Resource names must be unique per owner/lifecycle.
- If a shared resource is unavoidable, coordinate properly and restrict test parallelism; avoid deleting while consumers remain active.
- Stop initialized test listeners before deleting queues they consume if lifecycle demands it.
- Do not enable parallel execution for suites sharing broker-level settings without designing isolation first.
- For failure injection such as broker stop/restart, use a dedicated broker instead of sharing with other tests.

### Do Not Change Ports Manually After Container Restart

When stopping and restarting a container, the mapped port may change or connections may reset. If the Spring context continues holding the previous connection factory or cached connections, tests may fail unexpectedly. For restart tests, align container and Spring context lifecycles, or create a new context once the broker has its new endpoint. Do not assume property suppliers automatically update already-initialized beans when a container changes ports.

## 18. Cleaning Up After Tests and Handling Leaks

A teardown strategy matching ownership:

| Resource | Who creates? | When to clean up? |
| --- | --- | --- |
| Method-scoped queue/exchange | Test method | `finally` or `@AfterEach` once no consumers remain |
| Class-scoped queue/exchange | `@BeforeAll`/test configuration | `@AfterAll` after listeners have stopped |
| Suite/run-scoped virtual host | CI/test provisioning | After the entire suite using it completes |
| Class-scoped broker container | Testcontainers `@Container` | Per class lifecycle |
| Singleton broker container | Test infrastructure | When no contexts/tests remain using it |
| Test policies/users on shared broker | Admin provisioning | Per ownership and controlled cleanup |

In addition to normal cleanup, include a **reaper** or periodic process that detects orphaned vhosts/test queues left behind when a runner is killed abruptly. Delete only based on tags/prefixes or reliable metadata after confirming **no live run** owns them. Automatically deleting every vhost with a similar name without verifying ownership can break other tests.

Test accounts should not have permissions to delete another team's virtual host. Real messages and error headers can contain PII; test environments should use synthetic payloads and restrict access/logging.

## 19. Designing a Stable Test Suite

Example test structure for a RabbitMQ module:

```text
RabbitTopologyIT
  - declaresTopicExchangeAndBindings
  - rejectsIncompatibleQueueDeclaration

RabbitPublishingIT
  - routesPersistentMessage
  - returnsUnroutableMandatoryMessage
  - capturesPublisherConfirm

RabbitConsumingIT
  - processesMessageAndAcknowledges
  - redeliversAfterConsumerFailure
  - ignoresDuplicateEventId

RabbitRetryAndDlqIT
  - retriesTemporaryError
  - deadLettersNonRetryableError
  - preservesMessageMetadata

RabbitIsolationIT
  - usesUniqueQueuePerTest
  - neverTouchesOtherVirtualHost
```

Each group should define its broker/vhost/queue scope. For example:

- `RabbitTopologyIT`: dedicated broker or dedicated vhost, since it tests incompatible declarations.
- `RabbitPublishingIT`: unique exchange + queue per method; no competing listeners.
- `RabbitConsumingIT`: queue name per class/context and side effects verified via eventually assertions.
- `RabbitRetryAndDlqIT`: full namespace isolation for all DLX/retry queues.
- `RabbitIsolationIT`: verifies two vhosts or two test classes cannot see each other's resources.

Strong tests can run standalone, repeatedly, in any order, and in parallel **within their designed isolation scope**. They do not depend on another test "cleaning the broker" for them.

## 20. Hands-On Lab: Dynamic Broker Provisioning and Running Two Parallel Tests

**Scenario:** An order system emits `orders.created` events. Two test methods must run in parallel without stealing messages or leaving stale resources behind.

### Part A — Dynamic Broker

1. Create a static `RabbitMQContainer` for the test class and use `@DynamicPropertySource` to supply host, mapped port, user/password, and virtual host.
2. Verify the Spring `ApplicationContext` connects to the provisioned broker without relying on `localhost:5672`.
3. Write an integration test using `AmqpAdmin` to declare a direct exchange, queue, and binding.
4. Publish `event-123` using `RabbitTemplate`, receive the message, and assert the body matches.

### Part B — Method-Level Queue Isolation

1. Generate a distinct UUID suffix per method.
2. Apply the suffix to both the exchange and the queue.
3. Have both methods declare topology and publish concurrently.
4. Assert each test receives only its own payload.
5. Clean up in `finally` and verify no test resources remain on the broker.

### Part C — Virtual Host Isolation

1. If admin access is available on a shared test broker, create `it-orders-A` and `it-orders-B`.
2. Grant separate credentials/permissions, or at minimum ensure each test only accesses its own vhost.
3. Use the exact same queue name `orders.created.q` in **both vhosts**.
4. Send a message into vhost A; verify the identically named queue in B does not receive it.
5. Clean up the vhosts after both tests' connections/consumers have closed.

### Part D — Failure Test and Observations

1. Intentionally share an exchange between two tests and have one delete the exchange early; observe the failure and explain the race.
2. Re-run with separate exchanges to eliminate that failure.
3. With an auto-starting listener, try having it read the same queue as `RabbitTemplate.receiveAndConvert`; explain why assertions race.
4. Fix by using a test queue without a listener or configuring context per class.
5. Run the suite 10 times and record outcomes; never treat a single pass as proof of proper isolation.

### Completion Criteria

- Broker connections are provisioned dynamically, with no hardcoded ports.
- Every test has clear ownership over its vhost or queue/exchange.
- Tests run repeatedly and in parallel within allowed bounds, independent of order.
- Never purge/delete resources belonging to other tests or production.
- Assertions check messages/routing/side effects at the proper milestone.
- When a test fails, cleanup executes or a process detects orphaned resources.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Hardcoding `localhost:5672` in container tests | CI fails due to different mapped port | Use `getHost()` and `getAmqpPort()` |
| Creating vhost in `@BeforeEach` after context connects | Connection factory points to old/missing vhost | Provision before Spring context startup |
| Renaming only the queue while sharing and deleting the exchange | `NOT_FOUND` race when another test publishes | Make every test-owned resource unique |
| Using `purgeQueue` before every test for isolation | Deletes another test's messages, ignores unacked | Unique queues/vhosts |
| Letting two test listeners consume the same fixed queue | Messages stolen by the other worker | Configure queue per context or use dedicated vhost/broker |
| Using an `exclusive` queue but declaring/consuming across connections | `RESOURCE_LOCKED` or access errors | Use regular queues or consistent connection management |
| Thinking `autoDelete` always deletes the queue right after the test | Leftover resources if trigger conditions are not met | Explicit cleanup |
| Not managing context caching | New test class reuses old connection | Keep config stable per context, `@DirtiesContext` when needed |
| Enabling Testcontainers reuse while forgetting cleanup | Old test state persists across runs | Manage lifecycle and reaper explicitly |
| Treating a vhost as full CPU/disk isolation | Performance tests suffer noisy-neighbor interference | Dedicated broker/cluster for load tests |
| Using fixed `Thread.sleep` to wait for a listener | Flaky or slow tests | Eventually assertions and timeouts |
| Calling `deleteQueue` on a shared name inside `@AfterEach` | Breaks parallel suites | Follow ownership; unique names or suite-level teardown |
| Using production credentials for integration tests | Risk of data loss and credential exposure | Separate test broker/vhost/user |
| Treating publisher confirm as proof of consumer processing | Assertion checks the wrong milestone | Assert broker confirm, delivery, and side effects separately |
| Changing broker-wide policies in a shared vhost | Other tests impacted | Dedicated broker for broker-level changes |

## 22. Self-Check Questions

1. Why can two tests sharing `orders.created.q` fail when run in parallel even if both pass individually?
2. Which RabbitMQ resources does a virtual host isolate? Does it isolate broker RAM and disk usage?
3. How does Testcontainers provide AMQP endpoints to avoid hardcoding port 5672?
4. Should `@DynamicPropertySource` run before or after Spring creates the `ConnectionFactory`?
5. When can `@ServiceConnection` be used instead of `@DynamicPropertySource`?
6. Why is declaring a `nonDurable` queue insufficient to auto-clean resources after a test?
7. Why can an `exclusive` queue cause errors if a test uses multiple connections?
8. Why doesn't a suite-dedicated vhost guarantee two methods in the same suite won't steal each other's messages?
9. When a test changes the vhost but Spring reuses an old `ApplicationContext`, what risk arises?
10. Why is `Thread.sleep(1000)` a weak way to wait for a `@RabbitListener` to finish?
11. With retry/DLX, which resources must carry unique names so they do not mix messages with other tests?
12. Why must a test verifying broker restarts or resource alarms have its own dedicated broker?

## 23. Takeaway

**Reliable RabbitMQ testing starts with controlling the environment.** Testcontainers provisions a broker with dynamic endpoints; `@DynamicPropertySource` or `@ServiceConnection` injects connection details into Spring before the application connects. A dedicated broker provides the strongest isolation; a dedicated vhost isolates AMQP namespaces; unique queue/exchange names prevent collisions across test methods inside one vhost.

With Java/Spring AMQP, do not settle for a test that merely "sends a message": manage **lifecycle, ownership, cleanup, context caching, competing listeners, ACK timing, and eventually assertions**. When testing publisher confirms, retries, dead-lettering, or quorum queues, use dedicated topologies and assert at the exact guarantee level. A high-quality integration test suite must be repeatable, order-independent, and never touch another test's resources.

## References

- [Spring Framework Test — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html)
- [Spring Boot — Testcontainers / Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Testcontainers Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
- [Testcontainers Java — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Access Control / Permissions](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
