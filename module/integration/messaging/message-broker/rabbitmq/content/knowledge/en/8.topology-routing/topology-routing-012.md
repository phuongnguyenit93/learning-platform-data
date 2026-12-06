# Building a Routing Verification Matrix Before Deploying RabbitMQ

In asynchronous messaging systems, a RabbitMQ configuration **can be syntactically valid yet wrong in business logic**: the exchange exists, all queues are created, and publishers receive confirms, yet payment events fail to reach the reconciliation queue—or an overly broad binding exposes events a service is not authorized to handle. These bugs are hard to catch merely by glancing at a diagram or publishing a single test message.

A **routing verification matrix** turns "which messages must go where, and must not go where" into verifiable test cases before deployment. This lesson belongs to the **Topology and Routing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, applying exchanges, queues, bindings, routing keys, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry/dead-letter, load limits, security, and cluster operations.

> **Scope:** Primarily AMQP 0-9-1 with direct, topic, fanout, and headers exchanges. A routing verification matrix describes **the destination queues of one publish under a known topology**, without proving end-to-end business processing is exactly-once. Any test that publishes/consumes should run against an **isolated test broker or vhost**, never modifying live data.

## 1. Why Do We Need a Routing Verification Matrix?

Suppose service `orders-api` emits `order.paid` to exchange `orders.events` and the operations team expects three groups to receive it:

- **Billing:** generates invoices.
- **Fulfillment:** prepares shipments.
- **Audit:** records events for auditing.

A publisher calling `basic.publish` cleanly is not enough to prove all three queues are wired properly. For example, suppose Audit's binding was deleted during a deploy while the other two queues still match; the message is not considered **completely unroutable**, so `mandatory=true` does not produce a returned message. Publisher confirms also **do not** return a list of expected business queues.

```mermaid
flowchart LR
    P[Orders API] -->|order.paid| X["Topic exchange<br/>orders.events"]
    X -->|order.paid| B["billing.jobs"]
    X -->|order.paid| F["fulfillment.jobs"]
    X -->|order.#| A["audit.jobs"]
    X -->|order.eu.*| E["europe.jobs"]
    B --> BC[Billing consumer]
    F --> FC[Fulfillment consumer]
    A --> AC[Audit consumer]
    E --> EC[EU consumer]
```

If the routing key is `order.paid`, queue `europe.jobs` **must not** receive it; if it is `order.eu.paid`, `europe.jobs` and `audit.jobs` are the matching queues in this diagram.

A good routing verification matrix answers simultaneously:

1. **Input:** which exchange, type, vhost, routing key, and headers?
2. **Required outputs:** which queues **must** receive one copy for a single publish?
3. **Forbidden outputs:** which queues **must not** receive it?
4. **Unrouted case:** must the message be returned, enter an alternate exchange, or be allowed to drop?
5. **Deployment preconditions:** which live topology, version, permissions, and configs must be verified before starting producers?

## 2. First, Record the Topology Contract

Before writing test rows, **capture the intended topology**. At minimum this includes exchanges, queues, and bindings in the right vhost. Never guess topology from folder names, bean names, or the behavior of one running consumer.

### 2.1. Exchange Table

| Vhost | Exchange | Type | Durable | Auto-delete | Role |
| --- | --- | --- | --- | --- | --- |
| `/orders` | `orders.events` | `topic` | `true` | `false` | Order lifecycle events |
| `/orders` | `payments.commands` | `direct` | `true` | `false` | Payment commands with exact routing keys |
| `/orders` | `system.broadcast` | `fanout` | `true` | `false` | General announcements to subscriber groups |

These sample tables represent a **hypothetical topology used in this lesson**, not built-in RabbitMQ defaults. In real deployments, also inspect `internal`, `arguments` (especially alternate exchange), and environment-specific policies.

### 2.2. Source–Destination Binding Table

| Source exchange | Destination queue | Binding key | Business intent |
| --- | --- | --- | --- |
| `orders.events` (topic) | `billing.jobs` | `order.paid` | Billing processes payments |
| `orders.events` (topic) | `billing.jobs` | `order.refunded` | Billing processes refunds |
| `orders.events` (topic) | `fulfillment.jobs` | `order.paid` | Fulfillment starts order prep |
| `orders.events` (topic) | `audit.jobs` | `order.#` | Audit tracks all order-domain events |
| `orders.events` (topic) | `audit.jobs` | `order.*` | **Overlapping** binding, used to test routing dedup |
| `orders.events` (topic) | `europe.jobs` | `order.eu.*` | Processes EU-region order events |
| `payments.commands` (direct) | `capture.jobs` | `payment.capture` | Processes capture command |
| `system.broadcast` (fanout) | `service-a.notice` | _(key ignored)_ | Receives system-wide announcements |
| `system.broadcast` (fanout) | `service-b.notice` | _(key ignored)_ | Receives system-wide announcements |

In the table, both `order.#` and `order.*` point to `audit.jobs`. When two bindings match one message, RabbitMQ still delivers **one copy into that queue for that publish**, not two copies because of two binding paths. Overlapping bindings are usually a smell worth reviewing, yet can be included in tests to ensure routing is not misunderstood.

### 2.3. Contract Metadata to Capture

The same binding key behaves differently under different **exchange types**: direct matches exact strings, topic matches words and wildcards, fanout ignores keys. Therefore also record:

- **Vhost:** the same exchange name in two vhosts refers to two separate resources.
- **Exchange type:** direct/topic/fanout/headers and relevant arguments.
- **Binding target:** destination queue or exchange; if exchange-to-exchange bindings exist, include indirect paths.
- **Binding key/arguments:** topic patterns, header matching, alternate exchange.
- **Queue properties:** type, durable, auto-delete/exclusive, DLX, TTL, max-length, or policies that affect observability.
- **Owner:** which team manages each exchange, queue, and binding, and which topology version is deployed.

Only when these details are explicit does the routing matrix have enough context to compute expected results accurately.

## 3. Build a Routing Matrix with Concrete Expected Outcomes

Table convention below: **✓** means *the queue must receive exactly one message for a single publish*; **—** means *the queue must not receive the message from that publish*. Each row tests **one send**, excluding retries and redeliveries.

### 3.1. Matrix for Topic Exchange `orders.events`

| Test ID | Routing key | `billing.jobs` | `fulfillment.jobs` | `audit.jobs` | `europe.jobs` | Notes |
| --- | --- | :---: | :---: | :---: | :---: | --- |
| T01 | `order.paid` | ✓ | ✓ | ✓ | — | Audit matches **two** bindings yet receives only one copy |
| T02 | `order.refunded` | ✓ | — | ✓ | — | Fulfillment does not handle refunds |
| T03 | `order.shipped` | — | — | ✓ | — | Audit receives all `order.#` |
| T04 | `order.eu.paid` | — | — | ✓ | ✓ | `order.*` does not match three words |
| T05 | `order.eu.shipped` | — | — | ✓ | ✓ | EU routes via `order.eu.*` |
| T06 | `order.eu.paid.extra` | — | — | ✓ | — | `*` matches **one** word, not two |
| T07 | `order` | — | — | ✓ | — | `#` can match **zero extra words** |
| T08 | `payment.paid` | — | — | — | — | No binding matches: completely unroutable |
| T09 | `orderline.paid` | — | — | — | — | Avoid confusing string prefix with word `order` |

This matrix covers:

- **Happy paths:** T01, T02.
- **Selective paths:** T03–T05.
- **Wildcard boundaries:** T06, T07, T09.
- **Negative case:** T08.
- **Overlapping bindings:** T01 and T02 on `audit.jobs`.

Never write tests by checking `startsWith("order")`: topic exchanges split routing keys by **dots**, so `order.*` and `order.#` are not equivalent to arbitrary prefix matching.

### 3.2. Expressing the Destination Set as a Contract

The table can be written concisely as destination sets:

```text
T01  order.paid           -> {billing.jobs, fulfillment.jobs, audit.jobs}
T02  order.refunded       -> {billing.jobs, audit.jobs}
T03  order.shipped        -> {audit.jobs}
T04  order.eu.paid        -> {audit.jobs, europe.jobs}
T05  order.eu.shipped     -> {audit.jobs, europe.jobs}
T06  order.eu.paid.extra  -> {audit.jobs}
T07  order                -> {audit.jobs}
T08  payment.paid         -> {}
T09  orderline.paid       -> {}
```

`{}` means **no queue** in the evaluated topology receives the message, assuming **no alternate exchange** or extra routing path exists. If an alternate exchange is configured, extend the table to queues reached through it.

**Why test forbidden queues too?** A matrix checking only whether Billing **receives** `order.paid` might miss `analytics.jobs` accidentally pulling sensitive payment payloads via an overly broad binding. Testing negative paths catches **over-routing** as well as **under-routing**.

## 4. Matrix Must Match Each Exchange Type

### 4.1. Direct Exchange: Exact Match

For `payments.commands` (direct) with binding `payment.capture` → `capture.jobs`:

| Routing key | Should `capture.jobs` receive? | Explanation |
| --- | :---: | --- |
| `payment.capture` | ✓ | Exact match |
| `payment.capture.eu` | — | Direct does not prefix-match |
| `payment.*` | — | `*` in a routing key is not a wildcard |
| `payment.cancel` | — | No binding with this key |

### 4.2. Fanout Exchange: Ignores Routing Key

For `system.broadcast` with bindings to `service-a.notice` and `service-b.notice`:

| Routing key on publish | `service-a.notice` | `service-b.notice` |
| --- | :---: | :---: |
| Empty string `""` | ✓ | ✓ |
| `anything` | ✓ | ✓ |
| `order.paid` | ✓ | ✓ |

Fanout uses **existing bindings** to pick destination queues and **does not filter by routing key**. An unbound third queue does not receive messages merely by residing in the same vhost.

### 4.3. Headers Exchange: Must Test Message Properties

With a headers exchange, routing conditions come from **headers** and binding arguments such as `x-match=all` or `x-match=any` per configuration. Example:

```text
Exchange: documents.headers (headers)

Binding to reports.pdf:
  x-match = all
  documentType = report
  format = pdf

Binding to reports.any:
  x-match = any
  documentType = report
  format = pdf
```

| Message headers | `reports.pdf` (`all`) | `reports.any` (`any`) |
| --- | :---: | :---: |
| `documentType=report`, `format=pdf` | ✓ | ✓ |
| `documentType=report`, `format=csv` | — | ✓ |
| `documentType=invoice`, `format=pdf` | — | ✓ |
| `documentType=invoice`, `format=csv` | — | — |

Do not test only routing keys with headers exchanges; tests must send **actual headers** with matching data types (string, number, boolean...). Value types and encoding can prevent two headers from matching even when logs look identical.

## 5. Defining Scope and PASS/FAIL Criteria

A route test case should record at least:

| Test case field | Example | Why needed? |
| --- | --- | --- |
| ID | `T01` | Easy tracing when CI fails |
| Vhost | `/orders` | Avoid testing the wrong environment |
| Source exchange/type | `orders.events` / `topic` | Identifies routing algorithm |
| Routing key + headers | `order.paid` | Routing input |
| `messageId`/`eventId` | `routing-test-T01-...` | Distinguishes test messages from others |
| Expected destinations | Billing, Fulfillment, Audit | Queues that **must** receive |
| Forbidden destinations | Europe | Queues that **must not** receive |
| Unroutable expected? | No | Checks `basic.return` when `mandatory=true` |
| Expected count per queue | `1` or `0` | Catches misunderstood overlapping routing |
| Test setup/cleanup | Dedicated test vhost and temporary queues | Avoids polluting production |

**PASS** criteria for one publish in an isolated test environment:

1. Broker accepts the publish per publisher confirm, or reports the status expected for a failure test case.
2. **Every expected queue** holds exactly one copy carrying that `eventId`/`messageId`.
3. **Every forbidden queue** holds zero messages carrying that identifier.
4. Unrouted cases receive `basic.return` when `mandatory=true`, **if no alternate exchange exists** and the protocol supports this check.
5. After testing, queues hold no leftover test data and test topology is cleaned up per test permissions.

In production systems, **publisher confirm does not mean all consumers finished processing**. Checking only routed copy counts in tests does not replace idempotency, payload integrity, retries, or application security.

## 6. Designing the Pre-Deploy Routing Test Suite

A **routing contract test** has two complementary layers:

1. **Static topology check:** compares intended exchange, queue, and binding definitions against live broker topology or deployment-pipeline declarations. Catches wrong types, missing bindings, extra bindings, wrong vhosts, or mismatched parameters.
2. **Integration routing test (broker routing test):** on a test RabbitMQ instance, creates topology, publishes uniquely identified messages, and inspects destination queues. Verifies **actual routing behavior**, including matching/overlapping and non-matching cases.

Neither layer replaces the other. Static checks catch a **missing Audit queue** even when messages still route to Billing; publish/consume integration tests verify the broker interprets `*`, `#`, and bindings as contracted.

### 6.1. Safe Integration Workflow

```mermaid
flowchart TD
    A[Prepare routing matrix] --> B[Initialize isolated test broker/vhost]
    B --> C[Declare exchanges, queues, and bindings]
    C --> D[Verify topology properties]
    D --> E[Publish one case with unique messageId]
    E --> F[Await publisher confirm, record returned messages]
    F --> G[Read messages from every test queue]
    G --> H{Queue set and copy counts match?}
    H -->|Yes| I[PASS case, run next case]
    H -->|No| J[FAIL and print expected/actual diff]
    I --> K{More cases?}
    K -->|Yes| E
    K -->|No| L[Clean up test topology, output report]
```

**Never run `basicGet`, purge, or delete on production queues** just to test routing. `basicGet` actually pulls messages off the queue, and purge/delete destroys business data. The test suite must use an **isolated vhost, dedicated test exchanges/queues, or an authorized test broker/container**, with no competing business consumers consuming test messages.

### 6.2. Avoiding False Results from Stale Test Data

Each case needs a unique `messageId`/`eventId`. Choose one of two strategies:

- **Create fresh topology per run** with random suffixes; no leftover messages from earlier runs sit in queues.
- **Use a fixed isolated topology** and ensure all queues are empty beforehand, verifying messages by ID. Avoid this when other applications can publish into the same queues.

Waiting for **publisher confirm** verifies the broker accepted the publish under its confirmation rules, whereas calling `Thread.sleep(100)` and treating an empty queue as strong proof is unreliable. Queue checks must use **proper synchronization**, reasonable timeouts, topology snapshots, and no competing consumers.

### 6.3. Distinguishing Copy-Count Checks from Business Processing Checks

In routing tests, `basic.get` can inspect test queues that have no consumers. After verifying payload/ID, the test **ACKs** to clear the queue. In production, consumers may pick up and ACK so fast that `messages_ready` stays 0 even when routing works properly; rely on tracing, event IDs, consumer metrics, and business outcome logs instead of queue depth alone.

## 7. Java Client Example: Testing Multiple Queues and Overlapping Bindings

The code below is an example **routing contract test runnable against a pre-created test vhost**. It creates unique queues and exchanges for a single run, **never touching production topology**. The test vhost must have an account permitted to configure/write/read.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public class RoutingMatrixContractTest {
    record Case(String routingKey, Set<String> expected) {}

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/routing-test"); // Test-only vhost
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("routing-ci-test");
             Channel channel = connection.createChannel()) {
            String suffix = UUID.randomUUID().toString();
            String exchange = "rt.orders." + suffix;
            Map<String, String> queues = Map.of(
                    "billing", "rt.billing." + suffix,
                    "fulfillment", "rt.fulfillment." + suffix,
                    "audit", "rt.audit." + suffix,
                    "europe", "rt.europe." + suffix);

            try {
                channel.exchangeDeclare(
                        exchange, BuiltinExchangeType.TOPIC, false);
                for (String queue : queues.values()) {
                    channel.queueDeclare(queue, false, false, false, null);
                }
                channel.queueBind(queues.get("billing"), exchange, "order.paid");
                channel.queueBind(queues.get("billing"), exchange, "order.refunded");
                channel.queueBind(queues.get("fulfillment"), exchange, "order.paid");
                channel.queueBind(queues.get("audit"), exchange, "order.#");
                channel.queueBind(queues.get("audit"), exchange, "order.*");
                channel.queueBind(queues.get("europe"), exchange, "order.eu.*");

                // Callback invoked on the Java client's response thread.
                Set<String> returnedIds = ConcurrentHashMap.newKeySet();
                channel.addReturnListener(
                        (replyCode, replyText, ex, key, props, body) ->
                                returnedIds.add(props.getMessageId()));
                channel.confirmSelect();

                List<Case> cases = List.of(
                        new Case("order.paid",
                                Set.of("billing", "fulfillment", "audit")),
                        new Case("order.refunded", Set.of("billing", "audit")),
                        new Case("order.eu.paid", Set.of("audit", "europe")),
                        new Case("order", Set.of("audit")),
                        new Case("payment.paid", Set.of()));

                for (Case test : cases) {
                    String id = UUID.randomUUID().toString();
                    AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                            .messageId(id)
                            .contentType("text/plain")
                            .build();
                    channel.basicPublish(
                            exchange, test.routingKey(), true, props,
                            id.getBytes(StandardCharsets.UTF_8));
                    channel.waitForConfirmsOrDie(10_000);

                    // With mandatory=true, return arrives before the matching confirm.
                    boolean returned = returnedIds.contains(id);
                    if (returned != test.expected().isEmpty()) {
                        throw new AssertionError("Unexpected return: " + test);
                    }

                    for (var entry : queues.entrySet()) {
                        String label = entry.getKey();
                        GetResponse got = channel.basicGet(entry.getValue(), false);
                        boolean shouldReceive = test.expected().contains(label);
                        if ((got != null) != shouldReceive) {
                            throw new AssertionError(
                                    "Route mismatch: " + test.routingKey()
                                    + " -> " + label);
                        }
                        if (got != null) {
                            String receivedId = got.getProps().getMessageId();
                            if (!id.equals(receivedId)) {
                                throw new AssertionError("Wrong messageId");
                            }
                            channel.basicAck(
                                    got.getEnvelope().getDeliveryTag(), false);
                            // Verify no second copy from the same publish.
                            GetResponse duplicate = channel.basicGet(
                                    entry.getValue(), false);
                            if (duplicate != null) {
                                throw new AssertionError(
                                        "Duplicate delivery in test queue: " + label);
                            }
                        }
                    }
                }
                System.out.println("Routing matrix: PASS");
            } finally {
                // Delete only resources created in the test vhost.
                for (String queue : queues.values()) {
                    if (channel.isOpen()) {
                        channel.queueDelete(queue);
                    }
                }
                if (channel.isOpen()) {
                    channel.exchangeDelete(exchange);
                }
            }
        }
    }
}
```

**Key steps explained:**

1. The test creates a **unique exchange and four queues** in vhost `/routing-test`.
2. It declares six bindings, including two overlapping bindings `order.#` and `order.*` onto `audit`.
3. `basicPublish(..., mandatory=true, ...)` emits **one message per test case** with a distinct `messageId`.
4. Publisher confirms verify broker publish handling; the return callback checks cases with zero destination queues.
5. `basicGet(queue, false)` inspects every test queue, asserting presence/absence and ID, then calls `basicAck` to clear the delivery.
6. Finally the test deletes **only its own resources**, never purging shared queues.

**Limitations and notes:** This illustrates a **sequential** test with no other consumers and only one message under test at a time. It does not fully handle reconnects, node failures, or rollback if setup/cleanup fails; real test frameworks need environment-level cleanup, overall deadlines, and detailed per-row reporting. If any queue contains a message other than the ID under test, the test must **FAIL** instead of accidentally ACKing foreign messages; run only in isolated environments. Verifying zero duplicates after redelivery/re-publish belongs in **a separate reliability test suite**.

The example uses RabbitMQ Java client APIs; add dependencies and TLS settings if required by your test environment. Never open a new connection per message in production apps just because a test demo handles a few cases this way.

## 8. Declaring and Testing Routing with Spring AMQP

With Spring Boot/Spring AMQP, declaring `Exchange`, `Queue`, and `Binding` as **Spring beans** is convenient. In integration test suites, name resources for the test environment to avoid colliding with real application topology.

### 8.1. Example Fixture Declaration with `Declarables`

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RoutingTestTopology {
    @Bean
    Declarables routingTestDeclarables() {
        TopicExchange exchange =
                new TopicExchange("test.orders.events", false, false);
        Queue billing = new Queue("test.billing.jobs", false, false, false);
        Queue audit = new Queue("test.audit.jobs", false, false, false);

        return new Declarables(
                exchange,
                billing,
                audit,
                BindingBuilder.bind(billing).to(exchange).with("order.paid"),
                BindingBuilder.bind(billing).to(exchange).with("order.refunded"),
                BindingBuilder.bind(audit).to(exchange).with("order.#"),
                BindingBuilder.bind(audit).to(exchange).with("order.*"));
    }
}
```

`RabbitAdmin` can declare these resources when the `ConnectionFactory` initializes and automatic declaration is active. **Load this configuration only in test profiles and an isolated vhost**, never letting it auto-declare `test.*` queues inside a production vhost. If multiple `RabbitAdmin`s/`ConnectionFactory` beans exist, verify which admin declares onto which broker.

### 8.2. Testing Behavior in Spring

Illustrative integration helper assuming the topology above is declared and **no listeners are consuming the two test queues**:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.util.UUID;

public class SpringRoutingProbe {
    private final RabbitTemplate template;

    public SpringRoutingProbe(RabbitTemplate template) {
        this.template = template;
    }

    public void verifyPaid() {
        String id = UUID.randomUUID().toString();
        template.convertAndSend(
                "test.orders.events",
                "order.paid",
                "contract-test",
                message -> {
                    message.getMessageProperties().setMessageId(id);
                    return message;
                });

        Message billing = template.receive("test.billing.jobs", 2_000);
        Message audit = template.receive("test.audit.jobs", 2_000);

        if (billing == null || audit == null
                || !id.equals(billing.getMessageProperties().getMessageId())
                || !id.equals(audit.getMessageProperties().getMessageId())) {
            throw new AssertionError("Routing mismatch for order.paid");
        }
    }
}
```

The example checks only **the two required queues**. In a full test suite, check **all forbidden queues**, negative cases, returned messages, and publisher confirms against expectations. `RabbitTemplate.receive` consumes from the test queue to inspect it, so **never use it on business queues**. For tests running live listeners, observe outcomes via a test sink tracking `eventId`s with timeouts instead of racing `receive` against listeners.

This method does not configure publisher confirms or cleanup, and `convertAndSend` returning normally does not prove durable confirmation. You can integrate `CorrelationData`, callbacks/futures, JUnit, and Testcontainers per your stack, always separating **routing**, **publish confirmation**, and **consumer processing** in assertions.

### 8.3. Do Not Confuse Spring Tests with Pure Java Logic Tests

- **Unit tests** of routing key builders catch mapping bugs like `order.paid` turning into `orders.paid` without needing a broker.
- **Static topology tests** catch wrong, missing, or extra bindings in configuration declarations.
- **Integration tests against a real RabbitMQ** catch how the broker matches wildcards, headers, default/alternate exchanges, and enqueues messages.
- **End-to-end tests** verify consumers read, ACK, and apply the right business effects.

No single test type replaces all four. Critical logic should be covered at the right layer so CI runs fast while catching real bugs.

## 9. Reconciling Desired Topology Against the Broker Before Deploying

Besides sending test messages, inspect the **metadata** of the intended topology against the live deployment. The goal is catching drift: someone created a manual binding, a queue changed type, or staging differs from production.

### 9.1. Inspecting via RabbitMQ CLI

In an authorized operational environment, for vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable auto_delete arguments
rabbitmqctl list_queues -p /orders name type durable auto_delete consumers
rabbitmqctl list_bindings -p /orders \
  source_name source_kind destination_name destination_kind routing_key arguments
```

The example uses `\` for POSIX shell line continuation; in PowerShell, put all parameters of each command on a single line. Supported CLI fields may vary by version; check `rabbitmqctl help` on the running broker.

Compare output against the approved **exchange/queue/binding contract**, not merely checking "does the exchange exist". On a topic exchange, an extra binding like `order.#` can flood a queue with unintended events without raising any protocol error.

### 9.2. Inspecting via Management UI and HTTP API

In the RabbitMQ Management UI:

1. Open **Exchanges** and verify `orders.events` has the right vhost, type, and arguments.
2. Open exchange details and check every **source → destination binding**, key, and arguments.
3. Open **Queues and Streams** and verify destination queues exist with the right type, state, and consumers.
4. Check dashboard/metrics if traffic is live, yet **never** treat `messages_ready=0` as proof a queue is not receiving events (consumers may ACK very fast).

The Management HTTP API can read topology:

```http
GET /api/exchanges/%2Forders             # Exchanges in vhost /orders
GET /api/queues/%2Forders                # Queues in vhost /orders
GET /api/bindings/%2Forders              # Bindings in vhost /orders
```

Here `%2Forders` is URL-encoded vhost `/orders`; handle URL encoding, authentication, and API permissions properly in your HTTP client. In automation, **read** live topology before deploying and output a diff:

```text
EXPECTED:
  orders.events(topic) --[order.paid]--> billing.jobs
  orders.events(topic) --[order.paid]--> fulfillment.jobs
  orders.events(topic) --[order.#]-----> audit.jobs

ACTUAL:
  orders.events(topic) --[order.paid]--> billing.jobs
  orders.events(topic) --[order.#]-----> audit.jobs

DIFF:
  MISSING binding: orders.events --[order.paid]--> fulfillment.jobs
RESULT: FAIL deployment gate
```

**Never auto-remediate all drift by deleting unexpected bindings.** An unlisted binding may belong to another approved service. Identify owners, management scope, and contract versions; modify or delete only resources within authorized tool scope.

### 9.3. Accounting for Alternate Exchanges, Exchange-to-Exchange, and DLX

Simple routing matrices assume one exchange routes straight to queues. In advanced topologies:

- **Alternate exchange (AE):** can catch messages when the primary exchange routes to no queue. Then `expectedDestinations` must include the AE path; do not assume a message missing primary bindings will be returned.
- **Exchange-to-exchange binding:** messages can traverse intermediate exchanges before reaching queues; compute **all valid paths** instead of inspecting only direct bindings.
- **Dead-letter exchange (DLX):** triggers **only after a message leaves a queue due to a dead-letter condition**, such as non-requeued reject, TTL expiration, or length limits. DLX is not automatically a destination queue of the initial publish.
- **Default exchange `""`:** a special direct exchange with automatic bindings per queue name; test publishes with `exchange=""` and routing key equal to queue name when the topology uses it.

For advanced routes, build **two matrices** if needed: an initial publish matrix and an error/retry/DLX matrix. Never mix them in one table and accidentally count DLQ messages as initial routing copies.

## 10. Turning the Routing Matrix into a CI/CD Gate

A pre-deployment pipeline can include:

```mermaid
flowchart TD
    A[Pull request modifying topology or routing keys] --> B[Lint names, schemas, ownership]
    B --> C[Unit test routing key / header builders]
    C --> D[Static diff against expected topology]
    D --> E[Integration routing matrix on test RabbitMQ]
    E --> F[Test negative paths, returns, confirms]
    F --> G{All cases PASS?}
    G -->|No| H[Block deploy and output diff report]
    G -->|Yes| I[Approve migration / staging smoke test]
    I --> J[Controlled rollout]
    J --> K[Re-read topology, monitor per queue]
```

**Gate levels to distinguish:**

| Stage | Check | On failure |
| --- | --- | --- |
| Pre-PR merge | Routing-key mapping and schema conventions | Block merging contract-breaking code |
| CI on test broker | Positive/negative/boundary routing matrix | Block build/deploy |
| Staging | Topology matches contract, integration and consumer smoke tests | Block production release |
| Pre-deploy production | **Read-only drift check** on right vhost with scoped permissions | Halt rollout, investigate drift |
| Canary/rolling rollout | Publisher errors/returns/confirm latency, queue routing, consumer outcomes | Halt rollout expansion, run recovery |
| Post-deploy | Monitor queue depth, ACKs, DLQs, business errors | Alert, controlled rollback/migration |

In Infrastructure-as-Code environments, version the routing matrix **alongside topology definitions**. Publisher data/routing-key contracts should be tested at the same version; if one side changes without the other, CI must flag the discrepancy before apps run.

Never deploy tests that publish into a production vhost and create temporary observer queues assuming it is harmless: adding bindings or queues alters target sets, adds load, and creates unintended side effects. If a real canary is required, use a **dedicated test route** designed and approved by operations.

## 11. Topology Changes: Rollout Order and Rollback

A routing matrix must accompany a **change plan**, especially when multiple services depend on one event. New config can pass tests yet fail in production if publishers start before consumer queues/bindings are created.

### 11.1. Adding a New Destination Queue

Suppose `order.paid` needs a new queue `fraud.review` alongside Billing, Fulfillment, and Audit:

1. **Confirm contract:** which events will `fraud.review` receive? Does it need historical events or only events going forward?
2. **Provision queue and binding** in the right vhost before publishers emit expected new events.
3. **Start/verify consumers** or confirm the queue can safely hold backlog until consumers start.
4. **Update routing matrix:** T01 adds `fraud.review`; other rows must still match expectations.
5. **Deploy and observe:** inspect queue, consumer ACKs, retry/DLQ, and actual event counts early on.

**Important:** a queue bound today **does not retroactively receive events published before the binding took effect**. If history is needed, design backfill/replay from a reliable data source rather than treating RabbitMQ exchanges as event stores.

### 11.2. Changing Exchange Type or Routing Keys

Suppose `orders.events` is a direct exchange and the team wants topic routing for `order.eu.*`. Never re-declare the same name from `direct` to `topic` in production: RabbitMQ normally returns `406 PRECONDITION_FAILED` when an existing exchange definition is incompatible.

A transition strategy:

- Create a **new versioned exchange**, e.g., `orders.events.v2` of type `topic`.
- Declare new queues/bindings; run the v2 routing matrix in test/staging.
- Cut over publishers incrementally, using a bridge/dual-publish **only when** duplicate handling is in place.
- Monitor all consumers and backlog progress during transition.
- Retire the old version only after zero publishers/consumers depend on it and cleanup is approved.

If dual-publishing the same event to v1 and v2, a queue wired to both paths can receive **two copies from two publishes**. The rule "multiple matching bindings still yield one copy per queue" **does not eliminate** duplicates from two separate publish calls.

### 11.3. Rollback Considerations

Rolling back publisher code without rolling back topology is acceptable if **the old contract remains supported**. However, rolling back by deleting a new binding can starve running consumers of new messages.

A rollback runbook should answer:

1. Which publisher versions emit which routing keys?
2. Can old and new bindings coexist?
3. Has the new queue already received messages? Who handles that backlog if rollout stops?
4. Will reverting to the old path introduce duplicates?
5. What evidence proves rollback succeeded: target queues, confirms/returns, ACKs, and business state?

Never treat **deleting exchanges/queues** as a default rollback step; deleting a queue destroys unprocessed messages. Prefer preserving data and using backwards-compatible configs/migrations to revert safely.

## 12. Reusable Template Tables for Real Projects

When starting an integration module, build three tables: **topology**, **routing matrix**, and **acceptance criteria**. Backend, QA, SRE, and business owners should review them together.

### Template A — Topology Inventory

| Vhost | Source exchange/type | Destination type/name | Binding key / headers | Owner | Purpose |
| --- | --- | --- | --- | --- | --- |
| `/demo` | `example.events` / topic | Queue `service-a.jobs` | `entity.created` | Team A | Processes creation events |
| `/demo` | `example.events` / topic | Queue `service-b.jobs` | `entity.#` | Team B | Tracks all states |

### Template B — Required / Forbidden Matrix

| ID | Exchange | Routing key + headers | Queues **must receive** | Queues **must not receive** | Return expected | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | `example.events` | `entity.created` | A, B | None | No | Happy path |
| R02 | `example.events` | `entity.deleted` | B | A | No | Excludes group A |
| R03 | `example.events` | `entity.invalid` | B | A | No | Allowed for domain-wide audit |
| R04 | `example.events` | `other.created` | None | A, B | Yes* | Matches nothing in topology |

`*` Return expectation applies only when `mandatory=true` is enabled, no alternate exchange routes it, and no unlisted routes exist.

### Template C — Release Gates

| Check | PASS expectation | Responsible owner |
| --- | --- | --- |
| Exchange type and vhost | Matches approved config | Infrastructure/SRE |
| Binding set and routing keys | No missing/extra routes within managed scope | Backend + queue owners |
| Positive routing tests | Reaches all required queues with exact copy count | QA/Backend |
| Negative routing tests | Avoids forbidden queues; detects unroutable messages | QA/Backend |
| Publisher confirms/returns | Enabled/handled per message-delivery SLO | Backend publisher |
| Consumer ACK, retry, DLQ | Completes accurately and idempotently | Backend consumer |
| Capacity/quorum | Queues sized and fault-tolerant per requirements | SRE |
| Rollback/recovery | Plan exists for draining/handling pending events | Business owner + SRE |

Store tables in a reviewable, version-controlled format such as Markdown/YAML inside the **topology contract** repository. You do not have to automate every row on day one, yet **every significant binding change** should include tests and expected destinations.

## 13. Common Mistakes When Building and Using a Routing Matrix

| Mistake | Why dangerous? | How to avoid |
| --- | --- | --- |
| Listing only queues that **must** receive | Misses unintended over-routing into other queues | Also list queues that **must not** receive |
| Omitting vhost and exchange type | Same name in different environments or semantics | Key identifiers by vhost + exchange/type |
| Counting bindings as message counts | One queue with two matching patterns expected to get two copies | Expect **one copy/queue/publish** |
| Assuming fanout requires matching keys | Misses queues fanout delivers to despite different keys | Check fanout by binding, not routing key |
| Using `startsWith` to simulate topic | Ignores `*` single-word and `#` zero-or-more-word rules | Test against real broker or verified matcher |
| Treating confirm ACK as proof for all queues | Missing one queue still routes to another | Reconcile topology and verify every queue |
| Checking only queue depth | Fast consumers keep depth at 0 | Use event IDs, deliver/ack rates, and logs |
| Testing on production queues | Can consume, ACK, purge, or taint real data | Use isolated test env/vhost |
| Ignoring replay/DLQ | Re-driving to original exchange broadcasts back to already-succeeded groups | Test dedicated retry routes and idempotency |
| Not versioning routing keys/schemas | Old consumers choke on new events or misread | Plan backwards compatibility and phased rollouts |
| Passing test just because no exception was thrown | Message might have reached zero queues | Assert returned messages and expected queue set |
| Blaming binding bugs for duplicate events | Duplicates may come from publisher retries or redeliveries | Correlate `eventId`, publish attempts, delivery tags |

### Misleading Signals

**"The exchange still exists, so routing works."** False. Check bindings, exchange type, and destination queues.

**"`mandatory=true` did not return, so all queues received it."** False. It only proves the message was not completely unrouted under applicable rules; it does not confirm every expected group.

**"Every queue has at least one consumer, so business processing succeeds."** False. Consumers can error, fail to ACK, retry, or stall on slow downstreams.

**"Same `eventId` in two queues is duplication to eliminate."** False if two independent groups are supposed to receive that event. Deduplicate **within each business/consumer group**, never deleting valid copies meant for another group.

## 14. Self-Check Exercises and Case Studies

### Exercise 1 — Compute a Topic Matrix

A topic exchange `shipments.events` has bindings:

```text
shipping.jobs      <- shipment.created
warehouse.jobs     <- shipment.*
audit.jobs         <- shipment.#
audit.jobs         <- shipment.*
europe.jobs        <- shipment.eu.*
```

Build a table for routing keys `shipment.created`, `shipment.cancelled`, `shipment.eu.created`, `shipment.eu`, and `shipment`. For each row, list the destination queue set and copy count at `audit.jobs`.

**Hint:** `shipment.eu.created` has three words; `shipment.*` matches two words; `shipment.#` matches 0 or more words after `shipment`.

### Exercise 2 — Catching a Missing Binding That `mandatory` Misses

An `order.paid` event must reach Billing, Audit, and Risk. On staging, the Risk binding vanished while the other two queues still received messages. The publisher got confirm ACKs and saw zero returned messages.

Explain why this **does not contradict** RabbitMQ behavior, write row T01 for the three queues, and propose at least two pre-production rollout checks.

### Exercise 3 — Fanout and Competing Consumers

A fanout exchange binds two queues `email.notifications` and `push.notifications`; the Email queue has three consumers. How many routed copies does one `notification.created` publish create? Do all three Email consumers each receive a copy?

**Hint:** count **destination queues**, not consumer count.

### Exercise 4 — Headers with `all` and `any`

A headers exchange has two queues:

- `pdf.reports`: `x-match=all`, `kind=report`, `format=pdf`.
- `all.pdf`: `x-match=any`, `kind=report`, `format=pdf`.

Write a 4-row matrix for `report/pdf`, `report/csv`, `invoice/pdf`, `invoice/csv`. Note explicitly that headers travel in **message properties**, not the routing key.

### Exercise 5 — Migrating from Direct to Topic

Exchange `catalog.events` is currently direct, and developers want to route `catalog.eu.item-created` to a new group using wildcards. Sketch a migration plan to a versioned exchange, write before/after matrices, and note duplicate risks if dual-publishing.

### Exercise 6 — Replaying a Message from DLQ

Billing processed `order.paid` cleanly, while Audit failed and sent the message to its DLQ. An operator re-drives it to `orders.events` with the same routing key. What can happen to Billing? Propose an Audit-only retry path and idempotency preconditions.

### Exercise 7 — Designing a CI Failure Report

Define a FAIL report structure containing: `testId`, `vhost`, `exchange`, `routingKey`, `messageId`, `expectedQueues`, `actualQueues`, `unexpectedQueues`, `missingQueues`, confirm/return outcome, timestamp, and topology version. Suggest how to log **without exposing sensitive payloads**.

## 15. Pre-Deployment Sign-Off Checklist

| Check | Complete when |
| --- | --- |
| Does the topology contract have owners and versions? | Present and peer-reviewed |
| Are exchange names/types/vhosts exact? | Matched broker declarations against source of truth |
| Are all bindings inventoried? | Keys, arguments, and destination types documented |
| Exist both positive and negative matrices? | Covers normal, boundary, and unrouted cases |
| Tested overlapping topic wildcards? | Verified one copy per queue per publish |
| Tested direct/fanout/headers if used? | Yes, matching each exchange's rules |
| Accounted for alternate/DLX/intermediate exchanges? | Separate tables included if applicable |
| Broker tests isolated from real data? | Run inside an isolated broker/vhost |
| Publisher confirms/returns monitored? | Separated acceptance from routing |
| Checked each consumer group? | ACKs, retry/DLQ, and idempotency verified |
| Migration and rollback plans exist? | Includes halt triggers and backlog handling |
| Post-deploy monitoring ready? | Queue metrics, errors, returned messages, business outcomes |

## 16. Summary

**Building a routing verification matrix before deployment** turns RabbitMQ diagrams into **testable contracts**. For every exchange/routing key/headers input, you must know the exact **set of queues that must receive, queues that must not receive, and behavior when unrouted**. Constructing matrices per exchange type exposes missing bindings, overly broad bindings, mistaken wildcards, over-routing, and missing destination queues.

In Java/Spring AMQP practice, combine **static topology checks** with **`messageId`-tracked integration tests** in isolated environments, assert expected vs. actual per queue, and layer publisher confirms/returns and consumer ACK/retries at each stage. Never rely solely on confirm ACKs or `mandatory` outcomes to claim all consumers received the right events. When integrating into CI/CD, version the matrix alongside topology definitions and verify drift, rollouts, and rollbacks in a controlled way.

### References

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, bindings, and routing.
- [RabbitMQ – Tutorial 4, Routing (Java)](https://www.rabbitmq.com/tutorials/tutorial-four-java): direct routing and binding keys.
- [RabbitMQ – Tutorial 5, Topics (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java): topic patterns, `*`, and `#`.
- [RabbitMQ – Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): distinguishing publish confirmation and delivery handling.
- [RabbitMQ – Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): querying exchanges, queues, and bindings.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `Declarables`, `RabbitAdmin`, exchanges, queues, and bindings.
