# Cleaning Up Resources and Avoiding Tests Affecting Other Environments' Data

> **Chapter:** Testing  
> **Scope:** RabbitMQ AMQP 0-9-1, Java, Spring AMQP/Spring Boot, JUnit 5, and Testcontainers. Focuses on isolating queues, exchanges, bindings, messages, and broker configurations so tests never mutate data belonging to real applications or other test runs.

## 1. Problem: A Green Test Yet Another Environment Loses Data

Suppose a development team has an `orders.created` queue in an integration environment. A RabbitMQ test executes:

```java
rabbitAdmin.purgeQueue("orders.created", false);
rabbitTemplate.convertAndSend("", "orders.created", "test-order");
```

If the test application accidentally connects to the shared broker, `purgeQueue` will **delete pending messages** belonging to other services. If the test subsequently calls `deleteQueue("orders.created")`, the queue, its messages, and its bindings are all destroyed. The test may pass while breaking other systems.

Common root causes include sharing `localhost:5672`, reading production environment variables in CI, hardcoding queue names across tests, purging all queues in `@BeforeEach`, or mistakenly assuming `@Transactional` rolls back RabbitMQ operations.

By the end of this lesson, you will be able to:

1. Classify RabbitMQ resources that a test creates or can mutate.
2. Prioritize dedicated brokers/vhosts, unique resource names, and least-privilege credentials.
3. Distinguish `purgeQueue`, `deleteQueue`, `deleteExchange`, `removeBinding`, and auto-expiration mechanisms.
4. Write Spring Boot + Testcontainers integration tests that **verify the target broker** before any state-mutating operation.
5. Clean up resources in `@AfterEach` even when assertions fail, while understanding cleanup limits when processes are killed.
6. Reduce interference between parallel tests and establish isolation verification evidence in CI.

## 2. What Counts as a Test "Resource"?

RabbitMQ holds more than messages. A test can leave behind many kinds of resources:

| Resource | Example | Risk if shared |
| --- | --- | --- |
| Virtual host (vhost) | `/`, `/it-run-123` | Same vhost lets tests accidentally mutate other queues/exchanges |
| Exchange | `orders.events`, `it.routing.direct` | Altering bindings changes real event flows |
| Queue | `orders.created` | Purge/delete loses messages; other consumers can pull test data |
| Binding | `orders.events -> orders.created` | Test adds or removes bindings causing misrouting |
| Message | `test-order-123` | Polling/`basic.get` consumes data outside test scope |
| Consumer | `@RabbitListener`, `basic.consume` | Test consumer competes with real consumers, ACKing/NACKing messages |
| Connection/channel | Spring `CachingConnectionFactory` | Consumes broker resources; forgotten listeners leave unacked/backlogs |
| DLX/DLQ, retry queues | `orders.failed` | Test messages leak into operational alert/monitoring flows |
| Policies, users, permissions | `set_policy`, `configure` rights | Vhost-wide impact, hard to revert |
| Plugins/feature flags, cluster config | Federation, shovel, quorum settings | Affects shared system beyond a single test |

**Ownership principle:** Every resource must have a single **owner**, **lifetime scope**, and **explicit deletion procedure**. Tests must never run destructive operations without proving the resource belongs to the current test run.

```mermaid
flowchart TD
    A["Start integration test"] --> B{"Dedicated broker for this run?"}
    B -->|"Yes"| C["Testcontainers / isolated broker"]
    B -->|"No"| D{"Dedicated vhost + scoped permissions provisioned?"}
    D -->|"No"| E["Abort test: insufficient isolation"]
    D -->|"Yes"| F["Resource names prefixed with run ID"]
    C --> F
    F --> G["Declare dedicated queue/exchange/binding"]
    G --> H["Publish, consume, assert"]
    H --> I["Close consumers / clean up exact names"]
    I --> J["Verify and destroy test broker"]
```

## 3. Three Isolation Tiers: Broker, Vhost, and Resource Names

| Isolation tier | Protection level | When to use |
| --- | --- | --- |
| **Dedicated broker per suite/run** | Strongest: no other business data exists in the broker | Automated integration tests, CI, fault and chaos testing |
| **Dedicated vhost per run** | Queues/exchanges/bindings separated into vhost namespaces | Integration environments sharing a broker where vhosts can be provisioned |
| **Unique resource names** | Reduces name collisions and restricts cleanup to test-owned names | Extra safeguard everywhere; **does not replace** dedicated brokers/vhosts |

Priority order: **dedicated broker → dedicated vhost → unique names**. An `it.` prefix does not stop an over-privileged client from purging a real queue in the same vhost, so prefixes alone are not a security boundary.

An auditable naming convention:

```text
it.<suite>.<runId>.<testId>.<resource>

it.cleanup.7a3e...d92.queue
it.cleanup.7a3e...d92.exchange
it.retry.7a3e...d92.dlq
```

Names should use characters friendly to topology tools and stay concise enough to read in Management UI. Using a `UUID` per run or per test prevents two pipelines from overwriting queues. Never reuse production queue names in tests even if payloads carry `test=true`.

**Dedicated vhosts:** RabbitMQ scopes exchanges/queues/bindings to vhosts, and users receive matching permissions. On a shared broker, the test account should only have `configure/write/read` inside the provisioned test vhost. Creating/deleting vhosts is a broker-level admin operation managed by pipeline provisioning—**never auto-delete `/` or any vhost not owned by the run**. Automated vhost creation is safe only with clear ownership and guaranteed cleanup even on CI failure.

## 4. Understanding `purge`, `delete`, and Queue Lifetimes Accurately

### 4.1. Spring AMQP Operations That Can Destroy Data

`AmqpAdmin` / `RabbitAdmin` exposes:

| Operation | Effect | Recommended in tests |
| --- | --- | --- |
| `purgeQueue(queueName, false)` | Removes **ready** messages from the queue; queue and bindings remain | Only on test queues **with verified ownership** |
| `deleteQueue(queueName)` | Deletes the queue and its messages, removing associated bindings | Clean up queues **created by the test itself** |
| `deleteQueue(name, unused, empty)` | Asks the broker to delete only if `unused`/`empty` conditions hold | Conditional cleanup; note failed tests may leave queues non-empty |
| `removeBinding(binding)` | Removes one specific binding | When that binding belongs to the test; never on shared bindings |
| `deleteExchange(exchangeName)` | Deletes the exchange, removing associated bindings | Clean up exchanges created strictly by the test |
| `declareQueue` / `declareExchange` | Declares topology; fails if arguments differ from existing resource | Use fresh names on test broker/vhost |

**Never use `purgeQueue` to reset state on a production queue.** It does not remove messages already delivered and currently `unacked`; those deliveries can return if consumers drop. Nor can `purgeQueue` be undone by database `@Rollback`.

In Spring AMQP, `purgeQueue(queue, false)` waits synchronously for the purge result. Never set `noWait=true` right before an assertion and assume messages were definitely cleared when the call returns.

### 4.2. `durable`, `auto-delete`, `exclusive`, and `x-expires` Are Not the Same

| Attribute | Primary behavior | Limitation for test cleanup |
| --- | --- | --- |
| `durable=true` | Queue definition survives broker restarts | Does not auto-delete after tests; requires explicit delete or broker teardown |
| `durable=false` | Queue does not survive broker restarts | Persists while broker runs; no auto-cleanup guarantee |
| `exclusive=true` | Queue belongs to one connection; broker deletes on connection close | Connection caches may live until suite end; does not auto-delete per method |
| `autoDelete=true` | Queue is deleted after last consumer unsubscribes, if it ever had a consumer | Queues polled only via `basic.get` without ever having a consumer may **never auto-delete** |
| `x-expires` | Broker deletes queue after being **unused** long enough | Does not delete instantly upon finish; not a replacement for explicit cleanup |
| Message TTL (`x-message-ttl`) | Messages expire inside the queue | **Does not delete the queue or bindings** |
| Spring's `AnonymousQueue` | Unique-named queue, usually transient/exclusive/auto-delete | Good for certain listeners/replies; must understand lifecycle and active consumers |

Per RabbitMQ, `auto-delete` triggers once a queue **has had at least one consumer** and the last consumer cancels. If a test only uses `RabbitTemplate.receiveAndConvert(queueName)` (polling with `basic.get`), `autoDelete` may never trigger. `x-expires` applies to idle queue time; redeclarations or `basic.get` calls can reset the idle timer.

Example creating an ephemeral queue for a listener on a **test broker**:

```java
Queue transientQueue = QueueBuilder
        .nonDurable("it.listener." + UUID.randomUUID())
        .exclusive()
        .autoDelete()
        .build();
rabbitAdmin.declareQueue(transientQueue);
```

An `exclusive` queue can only be accessed by **the connection that declared it** and typically works well with server-generated names to avoid races. In tests using multiple connections, verify exact connection scope. In the main example below, we pick a **durable queue inside an isolated container** and delete it explicitly to show cleanup without relying on queue flags.

## 5. Why Is Testcontainers the Default Choice for Integration Tests?

Testcontainers starts a dedicated RabbitMQ instance for the test suite lifecycle. It ensures:

- No dependency on RabbitMQ running on a laptop or shared integration brokers holding real data.
- Dynamically mapped AMQP **host/port**; no hardcoded `localhost:5672`.
- Creating vhosts, users, queues, and exchanges inside the container without touching external environments.
- Stopping and reclaiming the container after the suite, even when normal assertions fail.
- Running the exact desired RabbitMQ version locally and in CI.

**Access-control note:** Testcontainers controls Docker resources, while Spring Boot `@ServiceConnection` wires the test app to that container. You should still verify the endpoint before running any `delete/purge`, as custom configs or environment variables can cause surprises.

Use Spring Boot 3.5, Java 17+, JUnit 5, and Testcontainers **1.x** so the example dependencies and imports align. `build.gradle` (assuming Spring Boot plugin/dependency management is configured):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

`spring-boot-starter-amqp` in Spring Boot 3.5 uses RabbitMQ AMQP 0-9-1; on Spring Boot 4.2+, use `spring-boot-starter-rabbitmq`. Testcontainers 2.x changed modules and packages for several classes: pick dependencies and imports matching your BOM version rather than copying 1.x packages into a 2.x project.

## 6. Complete Example: Tests Creating Isolated Resources and Cleaning Up Reliably

The example uses a single Testcontainers broker for the class, yet **each test method** gets fresh UUID-based exchange and queue names. There is no `@RabbitListener` in this test so `receiveAndConvert` reads without competing consumers.

`RabbitResourceIsolationTest.java`:

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(classes = RabbitResourceIsolationTest.TestApp.class)
class RabbitResourceIsolationTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4-management");

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApp {
    }

    @Autowired
    AmqpAdmin admin;

    @Autowired
    RabbitTemplate rabbitTemplate;

    private String exchangeName;
    private String queueName;

    // True only after verifying the exact Testcontainers broker.
    private boolean targetVerified;

    private void verifyTargetBroker() {
        if (!rabbit.isRunning()) {
            throw new IllegalStateException(
                    "Refusing RabbitMQ operation: test container not running");
        }

        if (!(rabbitTemplate.getConnectionFactory()
                instanceof CachingConnectionFactory connectionFactory)) {
            throw new IllegalStateException(
                    "Refusing operation: unexpected ConnectionFactory");
        }

        // Intended for single-host/port fixtures, not custom addresses/routers.
        assertThat(connectionFactory.getHost())
                .isEqualTo(rabbit.getHost());
        assertThat(connectionFactory.getPort())
                .isEqualTo(rabbit.getAmqpPort());
    }

    @BeforeEach
    void createOwnedResources() {
        verifyTargetBroker(); // Fail closed before declare/delete commands.

        String id = UUID.randomUUID().toString().replace("-", "");
        String prefix = "it.cleanup." + id;
        exchangeName = prefix + ".exchange";
        queueName = prefix + ".queue";
        targetVerified = true;

        DirectExchange exchange =
                new DirectExchange(exchangeName, true, false);
        Queue queue = QueueBuilder.durable(queueName).build();

        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue)
                        .to(exchange).with("item.created"));
    }

    @Test
    void routesOnlyToQueueOwnedByThisTest() {
        String payload = "event-" + UUID.randomUUID();

        rabbitTemplate.convertAndSend(
                exchangeName, "item.created", payload);

        Object actual =
                rabbitTemplate.receiveAndConvert(queueName, 3_000L);

        assertThat(actual).isEqualTo(payload);
    }

    @Test
    void eachMethodUsesFreshTopology() {
        assertThat(exchangeName).startsWith("it.cleanup.");
        assertThat(queueName).startsWith("it.cleanup.");
        assertThat(admin.getQueueProperties(queueName))
                .isNotNull();
    }

    @AfterEach
    void deleteOnlyWhatThisTestCreated() {
        if (!targetVerified) {
            // If @BeforeEach failed before verify, delete nothing.
            return;
        }

        // Re-verify target before destructive operations.
        verifyTargetBroker();

        if (!exchangeName.startsWith("it.cleanup.")
                || !queueName.startsWith("it.cleanup.")) {
            throw new IllegalStateException(
                    "Refusing cleanup of unowned RabbitMQ resources");
        }

        // Delete queue first, then exchange, even if queue deletion throws.
        try {
            if (!admin.deleteQueue(queueName)) {
                throw new IllegalStateException(
                        "Cannot delete owned queue " + queueName);
            }
        } finally {
            if (!admin.deleteExchange(exchangeName)) {
                throw new IllegalStateException(
                        "Cannot delete owned exchange " + exchangeName);
            }
        }
    }
}
```

### 6.1. Why Is This Code Safer Than Purging a Fixed Queue?

- `@ServiceConnection` feeds `RabbitMQContainer`'s host/port into Spring Boot auto-configuration, avoiding external `spring.rabbitmq.host` settings.
- `verifyTargetBroker` checks the container is running and `CachingConnectionFactory` points to **the exact mapped host/port** prior to declaring or deleting.
- Each method generates UUID-suffixed names, preventing collisions with other tests running concurrently.
- `@AfterEach` is always invoked by JUnit after a test method, even when normal assertions fail.
- `targetVerified` prevents cleanup from running if preflight failed.
- Cleanup deletes **only the names owned by the method**, in queue-then-exchange order.
- Testcontainers stops the isolated broker after the suite; that acts as a second reclamation layer if tests are interrupted.

**Guardrail limitation:** Comparing `getHost()`/`getPort()` only fits single-address `CachingConnectionFactory` fixtures as shown here. With `addresses`, routing connection factories, proxies, TLS, or custom configurers, those getters may not reflect the real endpoint. With custom setups, inspect the actual connection's endpoint/vhost/identity or design fixtures that can connect strictly into the test network/container. Never treat host/port string comparisons as a general-purpose security boundary.

**Execution caveat:** This example is written for Spring Boot 3.5 + Testcontainers 1.x; compile and run in a real project to verify dependencies/BOM. This authored knowledge lesson describes test outcomes as **expected**, not freshly executed runs.

### 6.2. When You Only Need a Server-Named Ephemeral Queue

When a fixed binding name is unnecessary, `RabbitAdmin.declareQueue()` can create a **server-named**, exclusive/auto-delete/non-durable queue. Use the returned object instead of guessing the queue name:

```java
import org.springframework.amqp.core.Queue;

Queue created = admin.declareQueue();
if (created == null) {
    throw new IllegalStateException("Queue declaration failed");
}
String actualQueueName = created.getActualName();

try {
    rabbitTemplate.convertAndSend("", actualQueueName, "test-only");
    // Assert based on actualQueueName.
} finally {
    // Only once broker/test identity is verified:
    admin.deleteQueue(actualQueueName);
}
```

Use the snippet above strictly with an admin connected to a **test broker**. Exclusive queues are bound to the declaring connection; if a test uses multiple connection factories or reconnects, `RESOURCE_LOCKED` can occur. With fanout/topic topologies, you can bind the server-named queue to the test's own exchange.

## 7. Cleanup Must Run After Assertion Failures

A test typically has multiple points that can throw: declare, publish, receive, convert, assertions, callbacks. Therefore, **never place `delete` after assertions as the last line of the method**:

```java
@Test
void fragileTest() {
    admin.declareQueue(new Queue("shared.queue"));
    rabbitTemplate.convertAndSend("", "shared.queue", "payload");

    assertThat(someResult()).isEqualTo("expected");

    admin.deleteQueue("shared.queue"); // Skipped if assertion fails!
}
```

Put cleanup in `@AfterEach` or `finally`, and create resources **only after verifying the environment**. If setup fails midway between declaring exchange and queue, teardown should still attempt cleaning what was created: in the main example, `targetVerified=true` is set before declarations and both names are saved prior to calling the broker.

However, a test process killed by `SIGKILL` or CI machine power loss will not run `@AfterEach`. That is why a stronger outer isolation layer is needed: lifecycle-managed containers, dedicated vhosts with TTLs, or a reaper job collecting test resources by **assigned run ID**. Never run cleanup jobs matching every queue containing `test`, which easily deletes resources owned by others.

### 7.1. Should Delete Operations Be Asserted to Succeed?

If cleanup fails, surface a **cleanup error** instead of silently swallowing it. A test may pass functionally yet fail cleanup; pipelines need visibility into leaked resources. For example, inspect the boolean return of `deleteQueue` and `deleteExchange` to raise errors.

In the sample code, if both deleting the queue and deleting the exchange throw, an exception from `finally` can mask the earlier failure. In production test frameworks, use a cleanup manager that collects all failures and attaches suppressed exceptions, while keeping the rule of never touching outside-ownership resources.

### 7.2. Avoid Auto-Reviving Topology After Deletion

`RabbitAdmin` can redeclare `Declarable` beans in the Spring `ApplicationContext` whenever a connection re-establishes. If test topology is registered as singleton `@Bean Queue/Exchange/Binding` objects and then deleted manually in `@AfterEach`, a subsequent reconnect may **redeclare** what you thought was deleted.

For ephemeral resources scoped to one test method, declare them directly via `admin.declareQueue`/`admin.declareExchange` as shown here rather than also registering persistent Spring beans. If `redeclareManualDeclarations` is enabled or a custom admin caches runtime declarations, review its policy before deleting. On Testcontainers brokers, stopping the container at suite end wipes any remaining topology.

## 8. Measures Insufficient to Prove Isolation

| Measure | Why insufficient? | What to add |
| --- | --- | --- |
| `@ActiveProfiles("test")` | Test profile can still read real broker secrets/overrides | Dedicated broker/endpoint and guard |
| `@Transactional` + `@Rollback` | DB rollback does not undo RabbitMQ publishes, ACKs, purges, or declarations | Separate broker/vhost and dedicated RabbitMQ cleanup |
| `@DirtiesContext` | Closing Spring context **does not delete** durable queues/exchanges on the broker | Delete test-owned resources or destroy container |
| `autoDelete=true` | Queues that never had a consumer may not auto-delete | Explicit cleanup or suitable queue TTL |
| `durable=false` | Queue remains while the broker stays running | Explicit delete or destroy broker |
| `message TTL=5s` | Only messages expire; exchanges/queues/bindings remain | Queue TTL or delete |
| Naming `test.queue` | Two parallel pipelines still share the same name | Prefix + run ID / UUID |
| Only `purgeQueue` in `@BeforeEach` | Destroys data if target is wrong; unacked messages are untouched | Create fresh queues, never purge shared queues |
| Asserting test method passes | Does not check leftover resources, unlike passing cleanup | Teardown + resource leak verification |

**Note:** RabbitMQ queue `auto-delete` and `x-expires` govern queue lifecycle, not whether consumers finished processing messages. Retry, dead-letter, and quorum queue settings each have distinct conditions; never use them as a generic cleanup mechanism.

## 9. Parallel Testing and Avoiding Cross-Interference

Two concurrent tests easily mix data if:

- Both use a queue named `it.orders.queue`.
- One test purges the queue while the other awaits a message.
- Two listeners read the same queue; one steals a message the other test is asserting on.
- One test swaps bindings or deletes an exchange while the other publishes.
- `RabbitTemplate.setReturnsCallback(...)` is overwritten in a shared context.
- Tests share one vhost and overwrite vhost-wide policies or default DLXs.

Mitigations:

1. **Each test method** gets its own UUID/prefix when changing topology or asserting empty queues.
2. **Each suite/run** gets its own broker/vhost when running destructive or fault tests.
3. Never let business listeners consume a queue used by a test inspecting raw routing. If testing listeners, give each test its own queue and manage consumer lifecycles.
4. When publishing, attach a unique `messageId` or `correlationId` to identify which test owns the message.
5. In parallel tests, never store shared `queueName`/`exchangeName` in static mutable fields across methods.
6. When testing crashes/recovery/chaos, dedicate a broker/container **to that test alone** rather than sharing with normal suites.
7. Never use `Thread.sleep(500)` to synchronize cleanup; use latches/events, bounded receives, and observable conditions with timeouts.

Example race condition:

```text
Test A: publish A --> queue=it.shared
Test B: purge it.shared
Test A: receive times out
Test B: publish B --> it.shared
Test A: receives B -> wrong assertion

Root cause: two tests own the same queue.
```

Maintain an audit log of resource identifiers per test run without exposing credentials (run ID, queue, exchange, test vhost) to trace cleanup bugs.

## 10. If You Must Use a Shared Integration Broker

Some organizations cannot spin up containers in CI. In that case, do not use an account with access to production `/` and try to "clean up carefully". Design **dedicated per-pipeline vhosts**:

```text
Shared integration RabbitMQ broker
    /app-shared          <- shared integration services
    /it-run-20261128-a   <- run A, restricted user A
    /it-run-20261128-b   <- run B, restricted user B
```

Minimum workflow:

- Pipeline **provisions** an isolated test vhost and test user, recording vhost name, run ID, and owner.
- Test user gets `configure/write/read` permissions only inside that run's vhost. Where possible, restrict resource regexes to prefix `it.<runId>.`.
- Tests receive only the provisioned vhost's URI/credentials and enforce a fail-closed guard on missing/mismatched target.
- Create prefixed resources and delete them from an ownership list. When the run finishes, the pipeline tears down **only that run's exact vhost ID**.
- If a pipeline dies, a separate admin janitor reclaims expired test vhosts using trusted metadata/registry with audit logs—never matching across the broker by generic `test` prefixes.
- Forbid running `purgeQueue`, `deleteExchange`, `delete_vhost`, or global policies on shared environments outside granted scopes.

RabbitMQ AMQP 0-9-1 does not let normal clients create vhosts directly; vhost provisioning runs via admin tools/Management API with elevated permissions. Never embed broker admin credentials in every team's test code.

If neither dedicated vhosts nor scoped test users can be provisioned, run only unit/in-process tests and explicitly report that no safe integration environment is available.

## 11. Test Data and Consumer Risks

Even without purging or deleting, tests can **consume data from another environment**:

```java
// If orders.created is a shared queue, this mutates live state!
Object event = rabbitTemplate.receiveAndConvert("orders.created");
```

`receiveAndConvert` consumes and removes messages from the queue; it is not a read-only peek. Deliveries can be ACKed, depriving real business consumers of processing them. Likewise, a `@RabbitListener(queues = "orders.created")` in a test context can become a competing consumer against real services.

Safe testing practices:

- Create **dedicated** queues bound to **dedicated** exchanges on a test broker.
- Never attach test listeners to production queues, not even just for logging.
- Never use real user data or production payloads unnecessarily; generate synthetic events with dedicated IDs.
- If a test needs sample inspection from a shared system, use observation APIs/metrics or an authorized copy—never `basic.get` on live business queues.
- For retry/DLQ tests, use the **run's** own DLQ, retry queue, and delay exchange rather than pushing test errors into live alert queues.
- For confirm/return tests, verify correlation IDs and touch only exchanges/queues in the test vhost; never send test requests into live fanout exchanges.

Notably, `AcknowledgeMode.NONE`, `AUTO`, or `MANUAL` only govern ACK timing—**none of them turns queue reads into read-only inspection**.

## 12. Properly Cleaning Up DLQs, Retries, TTLs, and Quorum Queues

Reliability tests often create multiple interrelated resources:

```mermaid
flowchart LR
    P["Test producer"] --> X{{"it.main.exchange"}}
    X --> Q[("it.main.queue")]
    Q -->|"reject requeue=false"| DX{{"it.dead.exchange"}}
    DX --> DQ[("it.dead.queue")]
    DQ -->|"optional retry flow"| RX{{"it.retry.exchange"}}
    RX --> RQ[("it.retry.queue")]
```

One test can create up to three exchanges, three queues, and multiple bindings. Deleting only the main queue leaves orphaned DLQs, retry queues, and exchanges behind.

Maintain an **owned-resource registry** instead of re-hardcoding names during cleanup:

```java
// Pseudocode: illustrates the registry principle only.
Deque<String> ownedQueues = new ArrayDeque<>();
Deque<String> ownedExchanges = new ArrayDeque<>();

// When declaration succeeds or may have succeeded on the broker:
ownedExchanges.push(exchangeName);
admin.declareExchange(exchange);
ownedQueues.push(queueName);
admin.declareQueue(queue);

// @AfterEach on verified test broker:
// 1. Stop/close run's consumers.
// 2. Delete created queues.
// 3. Delete exchanges.
// 4. Log cleanup errors and never delete resources outside the registry.
```

When using **quorum** queues, do not assume they support every `exclusive`/`auto-delete` combination like classic queues. Quorum queues are durable by design, not ephemeral per-request queues. When testing quorum queues, create unique names on a test broker/cluster and delete them explicitly per test lifecycle.

`x-expires` works as a **fallback reclamation layer** for idle test queues, deleting a queue only after RabbitMQ sees it unused long enough; it does not clean up immediately upon assertion finish. Scope test-vhost queue TTL policies narrowly; never apply `.*` regex policies on shared environments without vhost-wide approval.

With message TTL, expired messages can dead-letter to a DLQ, leaving test data sitting in another queue on the broker. Cleanup must account for the entire dead-letter path.

## 13. Controlling Test Execution and CI

A reliable integration test pipeline enforces scope checks across stages:

| Stage | What to guarantee | Evidence |
| --- | --- | --- |
| Before test | Test container/vhost initialized, isolated credentials | Container ID, mapped endpoint, vhost |
| Before declare/publish | Connection target matches environment and owner | Guard passes, explicit run ID |
| Before purge/delete | Resource name is in the run's ownership registry | Exact name match, never wildcards |
| During test | No external consumer stealing from queue; isolated callbacks | Consumer count, correlation ID |
| After each method | Method's queues/exchanges deleted or cleanup error raised | Teardown outcome |
| After suite | Test container/vhost reclaimed | Testcontainers lifecycle or provisioner |
| After CI failure | No stale resources past retention policy | Cleanup job keyed by run ID, audit logs |

Useful implementation practices:

- Separate `unitTest` and `integrationTest` tasks; integration tests state Docker requirements clearly and read only test config.
- Do not enable `withReuse(true)` in CI when the goal is a completely clean broker per pipeline.
- Pin controlled RabbitMQ image tags instead of silently pulling `latest`; schedule deliberate upgrades.
- When running parallel pipelines, never share vhosts, queues, or callback namespaces.
- Reclaim only containers owned by the current run; never run `docker system prune` or delete all containers on shared CI runners.
- Export only sanitized logs and test reports; strip passwords/credential URIs from artifacts.
- When a test broker cannot start or a guard fails, **fail the test**; never fall back to `localhost:5672`.

**Why doesn't restarting the context roll back broker state?** Resetting a Spring context closes connections/consumers, yet does not undo published data. RabbitMQ can retain durable queues and messages after the test app exits. Broker resource cleanup must be designed into tests, not assumed from shutting down Spring.

## 14. Detecting Resource Leaks After Tests

A suite can pass while steadily accumulating queues on a long-lived test broker. Monitor:

| Metric or signal | Meaning on abnormal increase |
| --- | --- |
| Queues/exchanges prefixed with finished run IDs | Resources not deleted or cleanup job failed |
| Queue `messages_ready` left after test | Test data not consumed/cleaned |
| Queue `messages_unacknowledged` | Active consumer left open or hung ACK |
| Live consumer/connection count | Listener not stopped or context unclosed |
| `RESOURCE_LOCKED` | Exclusive queue held by another connection |
| `PRECONDITION_FAILED` | Test reused a queue name with mismatched arguments |
| `ACCESS_REFUSED` | Wrong vhost, under-privileged user, or wrong target environment |
| CI cleanup failures | Functional test passed while resources leaked |

**Never list production queues to "verify" cleanup** when tests lack permission to inspect that data. On a Testcontainers broker, query Management API or `AmqpAdmin.getQueueProperties` for specific run-owned queue names. After `deleteQueue`, `getQueueProperties` can return `null` once gone; if it throws due to connection loss, treat that as an infrastructure failure rather than declaring cleanup passed.

If you need full checks for leftover exchanges/bindings, query Management API with test-vhost-scoped credentials or inspect the test container. Never grant broad admin rights merely to assert a queue was deleted.

## 15. Hands-On Experiments with Verification Criteria

### Experiment A — Dedicated Queue per Test Method

1. Run `RabbitResourceIsolationTest` with Docker/Testcontainers.
2. Log `exchangeName`/`queueName` (without credentials).
3. Verify both test methods get distinct UUIDs and each receives only its own payload.
4. Once each method completes, confirm its queue/exchange no longer exists in the test broker.

**Pass:** No resource name reused across methods, zero leftover queues/exchanges from prior methods.

### Experiment B — Cleanup Still Runs After Assertion Failure

Add a method in the Testcontainers suite:

```java
@Test
void intentionallyFailsToExerciseTeardown() {
    rabbitTemplate.convertAndSend(
            exchangeName, "item.created", "from-failing-test");

    assertThat("actual").isEqualTo("expected"); // Intentional failure.
}
```

After the test turns red, verify `@AfterEach` teardown still executes and deletes the test's queue/exchange. Remove or disable this experiment from the main suite once verified.

**Pass:** The test fails on the assertion without leaving behind its queue/exchange.

### Experiment C — Verifying Fail-Closed on Invalid Target

In an **isolated test fixture**, intentionally configure `RabbitTemplate` to point to an endpoint mismatching Testcontainers. Call `verifyTargetBroker()` before declaring. Confirm the test aborts without executing delete or purge. Test only with a dummy broker or a second test container; **never** use real credentials/environments to "test accidental deletion".

**Pass:** The guard halts state-mutating operations immediately upon detecting a mismatched target.

### Experiment D — Two Parallel Tests

Run two independent methods, each generating UUID-named resources. Publish to each method's queue with run-ID-tagged payloads and assert accurate receipt. Compare against the broken design using a fixed queue name to explain the race without needing destructive real purges.

**Pass:** Zero mixed messages, neither test deletes the other's resources.

### Experiment E — Auto-Delete vs. Explicit Deletion

Create an `autoDelete=true` queue with no consumer, polling only with `receiveAndConvert`; observe that you cannot rely on auto-delete to remove it automatically. Call `admin.deleteQueue` **on that test queue** to reclaim it. Repeat with a server-named exclusive queue and close its connection, explaining the differing lifecycle triggers.

**Pass:** Articulate the differences between auto-delete, exclusive, queue TTL, and explicit deletion.

### Experiment F — DLQ/Retry Cleanup

Create a set of main queue, retry queue, DLQ, and two exchanges using the run prefix. Route a failed message into the DLQ; inspect the resource registry and tear down everything. After the suite, confirm no test messages remain in any queue owned by the run.

**Pass:** Cleanup covers DLQ and retry queues rather than deleting only the main queue.

## 16. Strategy Selection by Scenario

| Scenario | Recommended strategy | Avoid |
| --- | --- | --- |
| Unit test checking publisher calls right exchange/key | Mock `RabbitTemplate` or pure unit test | Starting a broker and purging a real queue |
| Integration test for direct/topic/fanout | Testcontainers, unique queue/exchange per test | Sharing one exchange and swapping bindings |
| Testing listeners and ACKs | Dedicated queue, dedicated test listener, bounded wait | Attaching test listeners to business queues |
| Testing retries and DLQ | Isolated broker/vhost, full retry/DLQ namespace | Using a DLQ that feeds live operational alerts |
| Testing quorum failover, node kills | Dedicated destructible test cluster | Stopping nodes in a shared cluster |
| CI lacks Docker yet provides integration broker | Provisioned test vhost and restricted user | Falling back to default `/` vhost |
| Parallel multi-test/multi-suite execution | Run-scoped UUID/prefix and ownership registry | `purgeQueue("test.queue")` in `@BeforeEach` |
| Retaining test data for debugging | Keep isolated test broker/container with expiry | Deleting shared resources to "reset" |
| Pipeline killed mid-teardown | Container lifecycle + janitor keyed by run ID | Wildcard-deleting every queue containing `test` |

## 17. Self-Check Questions

1. Why don't `@Transactional` and `@Rollback` undo a `RabbitAdmin.purgeQueue` command?
2. Does `purgeQueue` affect `messages_ready` or also `unacked` messages?
3. What can go wrong when two tests share a fixed queue and one purges in `@BeforeEach`?
4. Why isn't an `it.` prefix enough to protect data when an account has permissions on a shared vhost?
5. Does `durable=false` guarantee a queue self-deletes right after a test?
6. Will an `autoDelete=true` queue that never had a consumer definitely be deleted?
7. When should you use an `exclusive` or server-generated queue name?
8. Why doesn't message TTL clean up exchanges and bindings?
9. Does `@DirtiesContext` guarantee all durable queues declared by a test are deleted?
10. When `@BeforeEach` declares the exchange successfully yet fails declaring the queue, how should teardown behave?
11. If a test fails because of a wrong broker endpoint, which resources should cleanup delete?
12. What can happen when a test calls `receiveAndConvert("orders.created")` on a queue used by a live service?
13. Why must you check all DLQ/retry queues of a run instead of only the main queue?
14. Is a Testcontainers static container shared across a class safe for parallel methods? What else is required?
15. When a test hits `PRECONDITION_FAILED` declaring an old queue name, what should you check before "cleaning up" by deleting the queue?
16. When is a dedicated vhost needed even with Testcontainers, and who should hold permissions to create/delete vhosts?
17. What state does a cleanup pipeline leave behind if it disconnects before deleting resources, and how should it be detected?
18. If a test broker is temporarily unavailable, why is falling back to `localhost:5672` dangerous?

## References

- [Spring AMQP — Configuring the Broker (RabbitAdmin / AmqpAdmin)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Asynchronous Consumer and Auto-delete Queues](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot 3.5 — Testcontainers and @ServiceConnection](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)
- [Spring AMQP 3.2 — AbstractConnectionFactory getHost / getPort](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/AbstractConnectionFactory.html)
- [RabbitMQ — Queues: Exclusive and Auto-delete](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — TTL and Queue Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Access Control: Users and Permissions](https://www.rabbitmq.com/docs/access-control)
- [Testcontainers for Java — RabbitMQ module](https://java.testcontainers.org/modules/rabbitmq/)
