# Checking Spring AMQP or JMS Support by Version

## Lesson Objectives

Contract testing for message-driven services must verify payloads, headers, destinations, routing, and send/receive behavior. In Java/Spring, two common choices are **Spring AMQP** (commonly used with RabbitMQ) and **JMS** (Java Message Service, which can run on ActiveMQ Artemis or other JMS brokers). However, not every version of Spring Boot, Spring Cloud Contract, Spring AMQP, JMS API, and broker client is mutually compatible.

This lesson guides you on **checking Spring AMQP or JMS support against your exact toolchain versions**, identifying which messaging adapter contract tests actually use, and designing tests without assuming every broker is supported identically.

This lesson belongs to module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**: hands-on automation of contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, version management, and CI/CD.

After this lesson, you will be able to:

- Distinguish message contracts from HTTP request/response contracts.
- Distinguish Spring AMQP, JMS API, Spring Cloud Stream binders, and Spring Integration.
- Read compatibility baselines across Spring Boot, Spring Framework, Spring Cloud release trains, Spring Cloud Contract, and broker clients.
- Check `javax.jms` vs. `jakarta.jms` namespaces when upgrading stacks.
- Identify which message verifier/adapter is in use and which transports it supports.
- Distinguish testing via test binders, mock message channels, and real brokers.
- Design provider state, message fixtures, acknowledgements, retries, and cleanup.
- Integrate message contract tests into the Maven/Gradle lifecycle and CI.
- Diagnose failures caused by dependency mismatches, missing adapters, wrong destinations, serialization, or broker topology.

## 1. Where Do Message Contracts Differ from HTTP Contracts?

HTTP contracts typically describe one request and one response tied to an endpoint. Message contracts describe one or more messages sent across a destination, exchange, queue, topic, or channel.

Example where Checkout emits an order-created event:

~~~text
Producer: checkout-service
Destination: orders.created
Message:
  eventId: evt-42
  orderId: order-42
  customerId: customer-17
  totalMinor: 398000
  currency: VND
  occurredAt: 2026-12-12T10:15:00Z
~~~

Inventory Service consumes the message and updates stock. The contract here is not just a JSON body. Consumers may depend on:

- Destination name, routing key, or logical channel.
- Message payload and the data type of each field.
- Content type, encoding, and schema version.
- Message headers, correlation ID, tenant ID, or trace context.
- Key/partition key if ordering or partitioning applies.
- Delivery semantics: at-most-once, at-least-once, or duplicate handling.
- Acknowledgements, retries, dead-lettering, and ordering when consumers rely on that behavior.
- Compatibility rules when adding, removing, or changing fields.

A contract test does not always need a real broker to verify all of the items above. Yet the test must state clearly **which message boundary it verifies and what evidence remains out of scope**.

## 2. Distinguishing Spring AMQP, JMS, Spring Cloud Stream, and Spring Integration

These technologies are related, yet their names are not interchangeable.

| Technology | Role | Example APIs/concepts | What to confirm |
| --- | --- | --- | --- |
| Spring AMQP | Abstraction and integration for AMQP brokers, typically RabbitMQ | `RabbitTemplate`, `@RabbitListener`, `Message`, `Exchange`, `Queue`, `Binding` | Spring AMQP version, Rabbit client, broker compatibility |
| JMS | Standard Java/Jakarta messaging API | `JmsTemplate`, `@JmsListener`, `ConnectionFactory`, `javax.jms` or `jakarta.jms` | JMS API namespace, provider client, and broker version |
| Spring Cloud Stream | Functional/binder-model abstraction | `Supplier`, `Function`, `Consumer`, bindings, binder | Spring Cloud release train, binder implementation, and test binder |
| Spring Integration | Messaging framework and adapters | `MessageChannel`, Gateway, channel adapters, endpoints | Integration version and specific adapter |

### 2.1. Spring AMQP Is Not JMS

Spring AMQP typically targets RabbitMQ and the AMQP model: exchanges, queues, bindings, and routing keys. Applications can publish via `RabbitTemplate` or consume via `@RabbitListener`.

JMS is a broker-protocol-independent messaging API. Applications work with `ConnectionFactory`, `JmsTemplate`, `MessageProducer`, `MessageConsumer`, or listener containers. A JMS provider may be ActiveMQ Artemis or another JMS-compliant product.

A Spring application can use both, yet their dependencies and test adapters differ. Do not add a JMS dependency expecting it to provide `RabbitTemplate`, and do not use a Spring AMQP test setup to verify a JMS destination.

### 2.2. A Spring Cloud Stream Binder Is Not Raw Spring AMQP

Spring Cloud Stream provides a message-driven abstraction via bindings and binders. The Rabbit binder may use Spring AMQP underneath, yet testing an application through the Stream test binder does not prove the entire Rabbit topology or raw `RabbitTemplate` configuration works.

Similarly, testing a `Consumer<Message<OrderCreated>>` function through Test Binder does not automatically verify JMS `JmsTemplate` or `@JmsListener`.

Before picking a test mode, identify which API the application calls:

- Raw Spring AMQP.
- JMS API via Spring JMS.
- Spring Cloud Stream.
- Spring Integration adapters.
- An internal abstraction wrapping those APIs.

The contract verifier must test the exact integration boundary the service actually uses.

## 3. A Compatibility Baseline Must Be Established First

Record these minimum components:

~~~text
Java runtime:
Spring Boot:
Spring Framework:
Spring Cloud release train:
Spring Cloud Contract:
Spring AMQP:
Spring JMS:
JMS API namespace:
Broker client:
Broker server:
Test framework:
Build tool:
~~~

Do not fill in versions from random online examples or pin Spring Cloud Contract in isolation. Use your project's dependency management and the corresponding compatibility matrix.

### 3.1. Spring Boot and Spring Cloud Must Be Compatible

Spring Cloud components are managed via release trains compatible with a specific Spring Boot range. Upgrading Boot while keeping an old Spring Cloud Contract plugin/starter can break compilation, generated tests, auto-configuration, or runtime behavior.

Principles:

1. Pick the Spring Boot version matching your project's supported Java and Spring Framework baseline.
2. Pick the Spring Cloud release train compatible with that Boot version.
3. Use the Spring Cloud BOM/release train to manage Spring Cloud dependencies.
4. Pick the Spring Cloud Contract version belonging to that Spring Cloud train.
5. Check the Spring AMQP or Spring JMS version managed by Boot dependency management.
6. Override dependency versions only with clear justification, compatibility evidence, and regression checks.

Never upgrade `spring-cloud-contract-verifier` or the Maven plugin independently to an arbitrary version while bypassing dependency management.

### 3.2. JMS Namespace: javax.jms vs. jakarta.jms

This upgrade boundary frequently causes compile or runtime errors.

- Spring Boot 2 / Spring Framework 5 stacks typically belong to the `javax` generation.
- Spring Boot 3 / Spring Framework 6 moved to the Jakarta EE namespace, where the JMS API is `jakarta.jms`.
- The broker client, Spring JMS integration, and application code must share the same namespace.

A project cannot simply rewrite `import javax.jms` to `jakarta.jms` and assume every library is compatible. Older broker clients may still reference the legacy namespace.

Example imports from the two generations:

~~~java
// Legacy namespace
import javax.jms.ConnectionFactory;

// Jakarta namespace
import jakarta.jms.ConnectionFactory;
~~~

Those two `ConnectionFactory` types are completely different at the Java binary level. If a dependency was compiled against the old namespace while the app uses the new one, `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, or wiring failures can occur.

### 3.3. Spring AMQP Must Also Follow the Boot BOM

Spring AMQP does not use the JMS namespace to talk to RabbitMQ. Still, Spring AMQP, the Spring Rabbit client, and Spring Boot auto-configuration must remain mutually compatible.

Do not force a brand-new Spring AMQP version onto a project running an older Boot version without verifying compatibility. Inspect the actual dependency tree and BOM rather than trusting a version number written in a single POM file.

## 4. How to Inspect Resolved Dependencies and Versions

A successful project build does not guarantee every messaging adapter is on the classpath. Inspect the dependency graph.

With Maven, diagnostic commands include:

~~~bash
mvn help:effective-pom
mvn dependency:tree
~~~

Focus on finding:

- `spring-cloud-contract-verifier` and its matching plugin.
- `spring-cloud-contract-stub-runner` if consumers use Stub Runner.
- `spring-rabbit`/Spring AMQP and the Rabbit Java client if using AMQP.
- `spring-jms`, JMS API, and the provider client if using JMS.
- Spring Cloud Stream binder if the app uses Stream.
- Related test libraries and adapters.

Do not infer that `spring-boot-starter-amqp` pulls in an SCC AMQP verifier adapter automatically. Identify the exact adapter provided by your Spring Cloud Contract version or implemented by the project.

### 4.1. Checking the Dependency Tree for Multiple Versions

For example, a project might accidentally resolve:

~~~text
spring-boot-starter-amqp
  -> spring-rabbit: version A
some-messaging-library
  -> spring-rabbit: version B
test-support
  -> spring-cloud-contract-verifier: version C
~~~

If Maven mediation picks an incompatible version, errors may surface only at test context startup or listener creation.

Remediation:

- Use BOM/dependency management to align versions.
- Exclude conflicting transitive dependencies only when you understand what pulled them in.
- Never use exclusions to paper over a missing adapter.
- Record resolved versions in CI build reports.
- Run tests in both compile/test phases and required integration phases.

## 5. How Does Spring Cloud Contract Support Messaging via Adapters?

Spring Cloud Contract separates contract specification from how messages are sent and received. Generated provider tests and consumer stubs need a mechanism wired to the real messaging technology.

Architecturally, verify these parts:

1. **Contract DSL:** describes inbound or outbound messages.
2. **Contract generator:** generates provider-side tests or stub mappings.
3. **Message verifier/adapter:** sends messages into the provider or captures output messages from the provider.
4. **Application wiring:** connects the verifier to channels, listeners, templates, or destinations.
5. **Test infrastructure:** broker, in-memory binder, test channel, or test double.
6. **Provider state:** prepares data and state so messages are processed properly.

Not every SCC release includes the same adapters, dependencies, and setup for Spring AMQP, JMS, Stream, or Integration. Consult the docs for your exact version and test actual integration capabilities.

### 5.1. Built-in Adapters vs. Custom Adapters

If your toolchain version includes a suitable adapter for the project's messaging technology, use that module/dependency and configure it per that version's docs.

If no direct adapter exists:

- You may use Spring Integration or another supported abstraction if it matches the application's actual message path.
- You may implement a bridge via the `MessageVerifier`/extension API offered by your Spring Cloud Contract version, if that extension point is supported.
- You may write a custom test adapter for the message boundary, keeping clearly documented that it is custom integration.
- Do not assume compiling with Spring AMQP/JMS means the SCC generator already knows how to publish/consume messages.

Custom adapters must check serialization, destination mapping, headers, timeouts, acknowledgements, and cleanup—not merely send a JSON string.

### 5.2. Questions to Answer Before Claiming "Supported"

| Question | Required evidence |
| --- | --- |
| Does this SCC version accept message contracts? | Plugin/generator docs and generated source |
| Is there an adapter for the API in use? | Dependency/module or custom verifier implementation |
| Does the adapter match the AMQP/JMS namespace? | Compile/runtime compatibility across the dependency graph |
| Can messages be published to required destinations? | Test sending message to endpoint/provider |
| Can output messages be received/consumed? | Test capturing from output channel/destination |
| Are headers and payloads verified? | Assertions / generated verifier behavior |
| Does provider state run before the interaction? | Generated test lifecycle and state setup |
| Does the test use a real broker or a test binder? | Explicit test target/configuration |
| Does CI actually run the generated tests? | Test reports and failure behavior |

Claiming support solely because a dependency was added to the POM is insufficient.

## 6. Describing Message Contracts: Payload, Headers, and Destination

Example `OrderCreated` event:

~~~json
{
  "eventId": "evt-42",
  "orderId": "order-42",
  "customerId": "customer-17",
  "totalMinor": 398000,
  "currency": "VND"
}
~~~

Headers might include:

~~~text
contentType: application/json
eventType: OrderCreated
schemaVersion: 2
correlationId: corr-42
tenantId: tenant-demo
~~~

A complete contract should account for:

- **Destination:** queue/topic/channel or logical name.
- **Payload:** field names, types, required/optional/nullability.
- **Headers:** content type, event type, schema version, correlation metadata.
- **Serialization:** JSON, Avro, or actual wire format.
- **Routing:** exchange/routing key, JMS destination, topic subscription, or binder binding.
- **Delivery behavior:** acknowledgement, redelivery, ordering, and duplicate handling when part of the boundary.
- **Failure behavior:** reject, retry, dead-letter, or error channel per policy.

### 6.1. Do Not Confuse Logical Destination with Physical Destination

A consumer may depend only on a logical destination such as `orders.created`. In deployment, that logical destination might map to a specific exchange/queue.

Contracts should reflect the abstraction level owned by consumers. If consumers explicitly configure routing keys or queue names, those may belong in the contract. If physical topology is platform-managed behind a binder, you do not necessarily need to hardcode internal queue names into contracts.

### 6.2. Right Payload with Wrong Headers Can Still Break Consumers

For instance, if the payload is valid JSON yet `contentType` changes to `text/plain`, the consumer converter may fail to deserialize JSON. Likewise, a wrong `eventType` or schema version can make consumers pick the wrong handler.

Therefore, do not assert only the JSON body. Tests must verify the headers consumers and providers actually depend on.

## 7. Checking Spring AMQP by Version

Spring AMQP is commonly used with RabbitMQ. Applications publish using `RabbitTemplate` and consume using `@RabbitListener`.

Example publisher:

~~~java
@Service
class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publish(OrderCreated event) {
        rabbitTemplate.convertAndSend(
            "orders.exchange",
            "orders.created",
            event
        );
    }
}
~~~

Example listener:

~~~java
@Component
class InventoryOrderListener {

    @RabbitListener(queues = "inventory.orders")
    void onOrderCreated(OrderCreated event) {
        // Process event and update inventory
    }
}
~~~

This is a Spring AMQP example; exchange, queue, binding, converter, and error handling configuration depend on the application. A message contract test should verify the real publisher/listener boundary rather than merely invoking Java methods directly.

### 7.1. Checking the AMQP Stack Versions

Confirm:

- Spring Boot version and dependency management.
- Resolved Spring AMQP / Spring Rabbit version.
- Rabbit Java client version.
- RabbitMQ server version or Testcontainers image version.
- Spring Cloud Contract verifier/plugin version.
- Messaging adapter used by generated tests.
- Jackson/converter configuration and message payload types.

If the project uses the Spring Cloud Stream Rabbit binder, add the binder version and binder test support to the baseline. Do not confuse Stream's test binder with testing `RabbitTemplate` directly.

### 7.2. Testing with a Real Broker via Testcontainers

When verifying topology, exchanges, queues, routing keys, acknowledgements, or broker client behavior, use a pinned-version RabbitMQ test instance:

~~~java
@Testcontainers
@SpringBootTest
class RabbitOrderContractIT {

    @Container
    static RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:PINNED_TEST_VERSION");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }
}
~~~

`PINNED_TEST_VERSION` is a placeholder; pick an image version compatible with your environment and Spring AMQP client. Never use the `latest` tag in CI when reproducibility matters.

This test verifies connections, exchange/queue declarations, and broker message delivery. You still need fixtures, publisher/listener assertions, cleanup, and timeouts. A running container alone does not prove contract body/headers are valid.

### 7.3. When to Use a Test Channel Instead of a Real Broker?

If the goal is verifying publisher/listener mapping logic or generated contract interactions without Rabbit topology, a test channel / in-memory adapter can run faster.

However, a test channel does not prove:

- Exchanges exist and bindings route properly.
- Rabbit virtual host/queue permissions are right.
- Broker delivery/ack/requeue behaviors hold.
- Serialization through the real Rabbit client works.
- Connection recovery and network behaviors behave properly.

Maintain at least one integration suite against a real broker when these behaviors matter to the system.

## 8. Checking JMS by Version

JMS provides a common API for sending and receiving messages. In Spring, applications typically use `JmsTemplate`, `@JmsListener`, and `ConnectionFactory`.

Example producer:

~~~java
@Service
class ShipmentEventPublisher {

    private final JmsTemplate jmsTemplate;

    ShipmentEventPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    void publish(ShipmentCreated event) {
        jmsTemplate.convertAndSend("shipments.created", event);
    }
}
~~~

Example listener:

~~~java
@Component
class ShipmentListener {

    @JmsListener(destination = "shipments.created")
    void receive(ShipmentCreated event) {
        // Handle shipment event
    }
}
~~~

This uses the Spring JMS API; the broker provider, destination type, converter, and transaction mode require proper configuration.

### 8.1. Checking JMS API Namespace and Provider

Before writing contract tests, determine:

- Whether the application uses `javax.jms` or `jakarta.jms`.
- Which Spring Boot/Spring Framework version manages Spring JMS.
- Which broker client version is compatible with that namespace.
- Whether the broker is ActiveMQ Artemis, IBM MQ, or another provider.
- Whether tests use an embedded/test broker, Testcontainers, or a mock connection factory.
- Whether the SCC adapter can work with that JMS API/provider.

Do not merely check whether `spring-jms` appears in the dependency tree. The JMS provider client and contract test adapter must also be compatible.

### 8.2. Testing JMS with a Test Broker Instance

When verifying queues/topics, message headers, delivery modes, acknowledgements, or selector behavior, run a compatible test broker instance.

Example test structure:

~~~java
@SpringBootTest
class ShipmentJmsContractIT {

    @Autowired
    JmsTemplate jmsTemplate;

    @Test
    void publishesShipmentCreatedMessage() {
        ShipmentCreated event =
            new ShipmentCreated("ship-42", "order-42");

        jmsTemplate.convertAndSend("shipments.created", event);

        // Receive from a test destination or observe through
        // a test consumer configured for this interaction.
    }
}
~~~

This is an illustrative skeleton, not a complete test: it needs an isolated destination, bounded receive timeout, body/header assertions, and cleanup. If a publisher test sends to a shared queue, the application's consumer may grab the message before the test observer sees it. Isolate destinations or control listener lifecycles.

### 8.3. JMS Queues and Topics Have Different Semantics

- **Queue:** one message is typically delivered to one consumer in a competing-consumers model.
- **Topic:** messages fan out to subscriptions per subscription/durable subscription policy.

A queue test does not prove topic behavior. If contracts require broadcast or durable subscriptions, test the exact destination type and subscription setup.

### 8.4. Transactions and Acknowledgements

JMS listeners can execute inside transactions. Tests need to determine:

- At what point is a message ACKed/committed when the handler succeeds?
- Do exceptions roll back and trigger redelivery?
- Is there a redelivery limit or dead-letter policy?
- Can messages be processed multiple times?
- Is the handler idempotent?

Payload contract tests do not automatically verify these operational semantics. Use dedicated integration tests for transactions, ACKs, and retries when consumers depend on them.

## 9. Comparing AMQP and JMS When Selecting a Test Adapter

| Criterion | Spring AMQP | JMS / Spring JMS |
| --- | --- | --- |
| Common model | Exchange, queue, binding, routing key | Queue, topic, subscription |
| Sending API | `RabbitTemplate` | `JmsTemplate` |
| Receiving API | `@RabbitListener` | `@JmsListener` |
| Example brokers | RabbitMQ | ActiveMQ Artemis, IBM MQ |
| Protocol/API | AMQP via Rabbit client | JMS API via provider client |
| Destination semantics | Exchange/queue/routing | Queue/topic/subscription |
| Namespace concern | Not JMS `javax`/`jakarta` | Must align `javax.jms` or `jakarta.jms` |
| Test infrastructure | Rabbit test broker / Testcontainers | JMS provider test broker / Testcontainers |
| What test binders may skip | Exchange/queue topology, broker permissions | Provider-specific destinations, selectors, transaction behavior |

Do not choose AMQP or JMS merely because a contract testing library happens to have sample code for it. Choose based on the transport the application uses and confirm the adapter supports the actual versions.

## 10. Contract DSL for Messages in Spring Cloud Contract

Spring Cloud Contract can describe message interactions via its DSL. Exact structure varies by version, though conceptually you can distinguish:

- Input message: message the provider receives and processes.
- Trigger: test setup/action triggering the message flow.
- Output message: message emitted by the provider.
- Destination/channel: where messages are sent or received.
- Body/headers: data and metadata to verify.

Conceptual example for a provider emitting an event after receiving a command:

~~~groovy
Contract.make {
    label("order-created")

    input {
        messageFrom("orders.create")
        messageBody([
            orderId: "order-42",
            customerId: "customer-17"
        ])
        messageHeaders {
            header("contentType", "application/json")
        }
    }

    outputMessage {
        sentTo("orders.created")
        body([
            eventId: "evt-42",
            orderId: "order-42",
            status: "CREATED"
        ])
        headers {
            header("contentType", "application/json")
        }
    }
}
~~~

This is a conceptual sketch; exact method names or syntax are not guaranteed to apply verbatim to every SCC release. Some contracts use `triggeredBy(...)` to call a test setup method instead of sending an inbound message directly. Consult the DSL reference for your exact SCC version and inspect generated test sources.

### 10.1. HTTP DSL Does Not Automatically Turn Into Message DSL

Do not take an HTTP contract with `request`, `response`, and `urlPath` and simply replace `urlPath` with a queue name. Message contracts have no HTTP status codes or URL paths in the same sense.

Instead, describe:

- Message source/destination.
- Payload.
- Headers.
- Trigger/state.
- Expected output message or observable side effect.

### 10.2. Generated Tests Need to Know How to Send and Receive Messages

Contract source only specifies the interaction. Generated provider tests require an adapter to:

- Publish input messages to the right channel/destination, if the provider receives input.
- Activate provider state or trigger methods if the contract uses a trigger.
- Consume output messages from the right destination.
- Match payloads and headers.
- Wait for a bounded time.
- Clean up message/broker state so interactions do not interfere with one another.

If no adapter is in the dependency graph, generated code may fail to compile or the test context may fail to construct a verifier. That is why Spring AMQP/JMS support must be verified by version rather than solely by contract syntax.

## 11. Test Binder, In-Memory Channels, and Real Brokers

Three kinds of test infrastructure are often grouped together as "message tests," yet their evidence differs.

| Infrastructure | Tests well | Does not automatically prove |
| --- | --- | --- |
| In-memory channel / test binder | Payload mapping, function logic, basic headers | Broker topology, network, provider-specific semantics |
| Mock/stub adapter | Processing branches for predefined messages/exceptions | Real publish/consume through broker client |
| Real broker test | Connections, destinations, routing, converters, acks, partial retries | Production cluster, network policies, all distributed failure modes |

### 11.1. Using Test Binder When the Application Uses Spring Cloud Stream

Test Binder enables fast testing of function/binding logic. However, if the production binder is RabbitMQ, Test Binder does not prove exchanges, queues, routing keys, DLQs, or Rabbit permissions are valid.

If a contract only requires verifying payload/header behavior, Test Binder may suffice at one layer. If routing/broker semantics are required, supplement with tests against the corresponding binder/broker.

### 11.2. Using a Real Broker Selectively

Real brokers add value when changes involve:

- Queue/topic/exchange declarations.
- Routing/bindings or selectors.
- Real serialization/converters.
- Acknowledgements, transactions, and redelivery.
- Dead-letter routing.
- Broker client upgrades.
- Connection recovery or security credentials.

You do not need a real broker for every unit test. Use layered testing for fast feedback while retaining essential integration evidence.

## 12. Provider State and Isolating Message Test Data

Provider state must establish preconditions so the message handler yields the expected outcome.

Example state:

~~~text
Given:
  order-42 exists and is awaiting inventory reservation

When:
  provider receives OrderCreated for order-42

Then:
  provider emits InventoryReservationRequested
  message contains orderId=order-42
  message has schemaVersion=2
~~~

Good provider state:

- Creates fixtures with unique IDs per interaction.
- Is repeatable.
- Does not depend on messages from earlier tests.
- Avoids shared queues/topics when background consumers exist.
- Resets database/caches and test broker state.
- Avoids uncontrolled timestamps/random values in exact matchers.

### 12.1. Draining Queues Before and After Interactions

If a queue retains messages from an earlier test, a consumer test may read an old response and pass falsely. If an application listener runs concurrently with a test observer, the listener may steal messages first.

Solutions:

- Use per-test-case queues or unique correlation IDs.
- Purge/reset destinations during setup when safe and appropriate.
- Disable background listeners when tests only observe the publisher.
- Use isolated routing keys/destinations per suite.
- Clean up messages after asserting.
- Never purge a shared queue while other tests are running.

### 12.2. Correlation ID and Message Identity

When messaging is asynchronous, tests should not wait merely for "any message." They must identify the exact message belonging to the interaction.

Use appropriate correlation IDs, business keys, or event IDs:

~~~text
correlationId: contract-test-42
eventId: evt-contract-42
orderId: order-contract-42
~~~

Matchers can check an exact correlation ID when fixtures are fixed, or check patterns/types when system-generated. Avoid overly loose matchers that match messages from other tests.

## 13. Serialization and Schema Evolution

Message payloads are serialized before publishing and deserialized by consumers. Contracts must consider JSON property naming, number types, enum values, date/time formats, nullability, and schema versions.

Example change:

~~~json
{
  "orderId": "order-42",
  "totalMinor": 398000,
  "currency": "VND"
}
~~~

Adding a new field:

~~~json
{
  "orderId": "order-42",
  "totalMinor": 398000,
  "currency": "VND",
  "source": "mobile"
}
~~~

Adding a field may be compatible if consumers ignore unknown fields and schemas/serializers allow it. Yet never assume every consumer is tolerant:

- Consumers using strict schema validation may reject new fields.
- Constructor/record mappings may expect exact properties.
- New enum values can break deserialization.
- Changing `totalMinor` from number to string is a breaking type change.
- Renaming fields or changing timezone formats can make consumers misinterpret data.

### 13.1. Checking Headers Is Also Schema Checking

Headers like `eventType`, `schemaVersion`, `contentType`, and correlation metadata are part of the message contract if consumers depend on them.

Do not test only the JSON payload and skip content type. A message with a valid body but wrong content-type header can be handled completely differently by converters.

### 13.2. JSON Converters and Custom Serializers

Spring AMQP and Spring JMS have different converters depending on configuration. If production uses a Jackson converter with a naming strategy or custom modules, tests should use the same setup or include an integration test proving real serialization.

Do not produce expected JSON with the exact same serializer implementation and compare only internal objects; that can hide wire-format bugs.

## 14. Acknowledgements, Retries, and Dead-Lettering

Payload contracts usually do not cover full delivery semantics. If consumers/providers depend on operational behavior, add integration tests.

### 14.1. Acknowledgements

In AMQP, listener acknowledgement mode determines when the broker considers a message processed. In JMS, acknowledgement/session transactions carry their own semantics.

Tests should clarify:

- When a handler succeeds, when is the message ACKed/committed?
- When a handler throws an exception, is the message requeued, rolled back, or rejected?
- Can duplicate processing occur?
- Is there a redelivery limit?
- Do duplicate events create double side effects?

### 14.2. Retries and Dead-Lettering

A failing message may retry with backoff and then route to a dead-letter queue/topic. Real-broker tests fit checking actual broker/client policies.

Do not put full retry timings into consumer contracts if consumers do not observe them. However, if the system promises zero dropped events or relies on DLQs operationally, test those behaviors in integration/operational tests.

### 14.3. Idempotency

Message delivery can often repeat. Consumers must handle duplicate events safely when system semantics provide at-least-once delivery.

A test can send the same `eventId` twice and verify only one logical side effect occurs. This is typically a supplemental business/integration invariant alongside message shape contracts.

## 15. Configuring Test Dependencies by Version

There is no single dependency set shared by all AMQP/JMS stacks. Build the test dependency set from your compatibility baseline.

### 15.1. Example Dependency Group for Spring AMQP

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
~~~

These are illustrative foundational pieces and do not imply these two dependencies alone supply an SCC adapter for RabbitMQ. Add the version-appropriate test support/adapter or verified custom integration. Spring Boot dependency management should manage Spring AMQP and the Rabbit client whenever possible.

### 15.2. Example Dependency Group for JMS

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
~~~

The broker starter dependency is only an example for one specific JMS provider. If using ActiveMQ Artemis, IBM MQ, or another provider, choose the matching starter/client and ensure the namespace aligns with your Spring Boot generation.

Do not assume `spring-cloud-contract-verifier` automatically adds a JMS broker client or adapter. Inspect transitive dependencies, generated test sources, and runtime context.

### 15.3. Dependency Management Should Have One Version Source

A POM structure should let BOMs manage compatible versions rather than declaring every dependency independently:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-dependencies</artifactId>
      <version>PROJECT_BOOT_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>PROJECT_CLOUD_TRAIN</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Placeholders must be replaced with version pairs supported by the Spring Cloud compatibility matrix. If using the Spring Boot parent POM, avoid re-importing the same BOM unnecessarily. The point is clear version alignment, not blindly copying this POM without verification.

## 16. Procedure for Checking Support by Version

When a team asks "Does SCC support our version of Spring AMQP/JMS?", follow an evidence-based procedure:

1. Record Spring Boot, Framework, Cloud train, SCC, AMQP/JMS API, broker client, and broker server versions.
2. Cross-check the Spring Cloud release train against Spring Boot.
3. Verify the SCC version includes the corresponding message contract DSL/generator.
4. Identify the real messaging adapter used or the extension point you can implement.
5. Check whether the adapter uses `javax.jms` or `jakarta.jms` for JMS.
6. Compile a small contract with an input/output message.
7. Inspect the generated test source to confirm the right adapter/destination is called.
8. Run tests against a test binder / mock channel for fast logic verification.
9. Run at least one integration test with the matching broker if topology/delivery behavior is required.
10. Intentionally break payload/headers/destination to prove tests can fail.
11. Confirm CI detects when tests are not generated or not run.
12. Record the compatibility outcome alongside dependency versions and adapter rationale.

### 16.1. Support Check Outcomes Should Be Classified Clearly

Do not just write "supported" or "unsupported." Use specific classifications:

| Outcome | Meaning |
| --- | --- |
| Supported by tested adapter | Version-matched adapter exists; generated tests run and verify the message boundary |
| Supported through framework abstraction | Tests use Spring Integration/Stream abstraction; raw broker API unverified |
| Custom adapter required | SCC lacks a suitable direct adapter; team implements and owns the bridge |
| Compile-only | Dependencies compile, runtime test not yet proven |
| Not compatible | Namespace/version/API mismatch prevents adapter from working |
| Not verified | No test evidence yet; do not claim support |

Example record:

~~~text
Stack: Spring Boot PINNED_BOOT_VERSION, Spring Cloud PINNED_CLOUD_TRAIN
Contract tool: Spring Cloud Contract PINNED_SCC_VERSION
Messaging API: Spring AMQP
Broker: RabbitMQ PINNED_TEST_IMAGE
Adapter: ADAPTER_NAME_AND_VERSION
Transport test: broker-backed integration test
Result: Supported by tested adapter
Evidence: generated provider test + consumer message assertion
~~~

This is a report template, not a default outcome for every project.

## 17. Integrating Message Contract Tests into the Maven Lifecycle and CI

A pipeline can separate tests by cost:

~~~text
validate / compile
    |
    v
unit tests
    |
    v
generated message contract tests
    |
    v
broker-backed integration tests
    |
    v
verify
    |
    v
publish verification/build artifacts
~~~

Example organization:

- Unit tests check mapping/handler logic fast.
- Generated SCC tests run in the `test` phase if they do not need an external broker.
- Broker-backed integration tests use the `IT` suffix and Failsafe when requiring Testcontainers or a test broker service.
- `mvn verify` runs through `integration-test` and `verify` per Failsafe configuration.
- Stub publication happens only after required provider contract tests PASS.

Do not bind tests requiring real RabbitMQ/JMS brokers to every `mvn test` if it slows developer loops needlessly. Yet CI releases must still run required broker-backed checks when release policies demand them.

### 17.1. Do Not Confuse a Passing Test with a Published Result

If tests ran yet results were not published/recorded under the right version, compatibility dashboards or release gates may lack evidence.

For Pact message contracts, publish Pact artifacts and provider verification results per Pact workflow/version. For Spring Cloud Contract, manage contract sources, generated test reports, and stub artifacts via the Maven repository workflow. The two systems can coexist, but do not automatically translate artifacts for each other.

## 18. Layered Troubleshooting

| Symptom | Possible cause | Where to check |
| --- | --- | --- |
| `ClassNotFoundException` for `javax.jms` or `jakarta.jms` | API namespace mismatch with provider client | Check Boot generation, imports, and dependency tree |
| `NoSuchMethodError` in Spring AMQP | Version mismatch between Boot, Spring AMQP, and client | Check BOM and resolved versions |
| SCC generated test fails to compile | Missing messaging adapter or API mismatch | Inspect generated source and test classpath |
| Contract source parses but produces no message tests | Generator does not discover message contracts/source path | Check plugin discovery and generated source count |
| Test compiles but no message reaches consumer | Wrong destination/binding/adapter or broker unready | Check routes, queues/topics, and logs |
| Message has right body but consumer rejects | Wrong header/content type/schema version | Assert headers and converter config |
| Rabbit listener receives no message | Wrong exchange/queue/binding/routing key | Test topology against real broker |
| JMS listener receives no message | Wrong destination type, selector, or subscription | Check queue/topic and provider config |
| Test reads stale message | Shared queue, missing cleanup | Isolate destinations/correlation |
| Test times out intermittently | Listener startup race or too-low timeout | Await readiness and use bounded polling |
| Message processed twice | Redelivery/ack semantics or duplicate delivery | Test idempotency and broker config |
| Test binder passes but Rabbit production fails | Binder does not simulate real topology/client | Add Rabbit broker integration test |
| JMS test passes with mock connection factory but broker fails | Tested only API calls | Add test with real JMS provider |
| Provider state misses data | Uncommitted transaction or async timing | Check state setup, transactions, and polling |
| CI lacks verification evidence | Results/versions not published properly | Check report/publish steps |

### 18.1. Ordered Diagnostics

When a test fails, check in sequence:

1. Dependency/version compatibility.
2. Whether generated tests use the right adapter.
3. Whether the Spring application context and listener containers start up.
4. Whether broker endpoints/credentials/destinations are right.
5. Serialization and headers.
6. Provider state, transactions, and fixtures.
7. Acknowledgement/retry/dead-letter behavior.
8. CI publication and version metadata.

Never loosen contract matchers just to make a test pass when the root cause is a dependency mismatch or a message routed to the wrong destination.

## 19. Design Mistakes to Avoid

### 19.1. Calling All Messaging AMQP

JMS and AMQP are different APIs and protocols. Choose adapters matching the technology the application actually uses.

### 19.2. Using Test Binder to Claim Real Broker Compatibility

Test Binder can verify function logic, yet it does not prove Rabbit exchanges, queues, bindings, or JMS provider behavior.

### 19.3. Verifying Only the Payload

Consumers may need `contentType`, event type, schema version, or correlation IDs. Headers are part of the contract whenever behavior depends on them.

### 19.4. Assuming Adding a Starter Is Enough

Starters bring only part of the stack onto the classpath. SCC adapters, verifier integration, broker clients, test support, and namespaces must still align.

### 19.5. Ignoring javax.jms vs. jakarta.jms

These are distinct binary APIs. Do not blindly exclude dependencies or swap imports without verifying the broker provider.

### 19.6. Sharing One Queue Across Parallel Tests

Tests can consume each other's messages, time out, or pass falsely. Use isolated destinations/correlation and explicit cleanup.

### 19.7. Putting Delivery Guarantees into Body Contracts

At-least-once delivery, acknowledgements, redelivery, and ordering are behaviors of the messaging infrastructure/application. They need dedicated integration tests and cannot be proven by JSON schemas alone.

### 19.8. Publishing Stubs Without Provider Verification

Stubs reflect the contract source while the real provider implementation might violate it. Run generated provider tests against the implementation.

## 20. Practice Exercise

You have two Java/Spring services:

- `checkout-service` emits `OrderCreated`.
- `inventory-service` receives the event and creates a reservation request.

The team is evaluating Spring AMQP/RabbitMQ vs. JMS.

### Part A — Compatibility Check

1. Record Spring Boot, Spring Cloud train, Spring Cloud Contract, Java, and build tool versions.
2. Identify whether the application uses raw Spring AMQP, JMS, or Spring Cloud Stream.
3. If choosing JMS, determine the `javax.jms` or `jakarta.jms` namespace.
4. Check broker client and broker server versions.
5. Inspect the dependency tree for the SCC messaging adapter and version conflicts.
6. Classify support status: tested adapter, framework abstraction, custom adapter, compile-only, or unverified.

### Part B — Writing the Message Contract

7. Describe destination and payload for `OrderCreated`.
8. Add headers `contentType`, `eventType`, `schemaVersion`, and `correlationId`.
9. Specify required/optional fields and matchers.
10. Create provider state so `order-42` is in a processable state.
11. Verify generated tests send messages to the right destination or invoke the right provider method.
12. Verify output events if specified by the contract.

### Part C — Infrastructure Testing and CI

13. Run a fast test with an in-memory channel / test binder if the architecture allows.
14. Run a RabbitMQ test instance if using Spring AMQP and topology is required.
15. Run a compatible JMS test broker if using JMS.
16. Send duplicate messages and verify idempotency.
17. Simulate handler exceptions and test retry/ack/dead-letter behavior per policy.
18. Isolate destinations and correlation IDs so parallel tests do not cross-consume messages.
19. Run generated provider tests in CI and fail if zero tests are generated.
20. Publish verification/build evidence tied to an immutable provider version.

**Success criteria:** the team identifies a compatible toolchain/version baseline; knows which adapter verifies the Spring AMQP or JMS boundary; distinguishes test binders from real brokers; verifies payloads, headers, destinations, and required delivery behavior; and maintains clear provider verification and CI evidence.

## 21. Checklist Before Claiming AMQP/JMS Support

### Compatibility

- [ ] Spring Boot and Spring Cloud release trains are compatible.
- [ ] Spring Cloud Contract plugin/verifier is managed by the matching release train.
- [ ] Spring AMQP or Spring JMS version is determined from dependency management.
- [ ] JMS API namespace matches the Spring/broker client.
- [ ] Broker client and test broker image are pinned.
- [ ] Dependency tree has no severe API conflicts.

### Contract Adapter

- [ ] Contract DSL describes inbound/outbound messages accurately.
- [ ] Adapter/`MessageVerifier` actually supports the API the application uses.
- [ ] Generated test sources target the right destination/channel.
- [ ] Payload, headers, content type, and schema version are verified.
- [ ] Provider state runs properly and data is isolated.
- [ ] If using a custom adapter, the team owns the implementation and tests its compatibility.

### Test Infrastructure

- [ ] Test binder/mock channels are distinguished from real brokers.
- [ ] Broker-backed integration tests exist when topology/delivery behavior matters.
- [ ] Queues/topics/destinations are isolated.
- [ ] Correlation IDs distinguish the right messages.
- [ ] Acknowledgements/retries/dead-lettering are tested separately if required.
- [ ] Cleanup and transaction boundaries are handled.

### CI/CD

- [ ] Generated tests actually run in the Maven/Gradle lifecycle.
- [ ] CI fails when required message tests are not generated or not run.
- [ ] Dependency versions and broker images are reproducible.
- [ ] Provider verification results attach to immutable versions.
- [ ] Stub/Pact artifacts are published after mandatory tests PASS.
- [ ] Support is never claimed solely because dependencies compiled.

## Conclusion

**Checking Spring AMQP or JMS support must rely on the entire compatibility baseline and the adapter actually running in contract tests.** Spring AMQP with RabbitMQ, JMS with provider clients, Spring Cloud Stream binders, and Spring Integration are distinct integration paths. Spring Boot/Spring Cloud/Spring Cloud Contract versions, broker clients, JMS namespaces, and test adapters must align; a dependency sitting in the POM does not prove generated message verification works. Use test binders for fast feedback, test broker instances when verifying topology/delivery, and isolated provider state/fixtures. Claim "supported" only after generated tests run, verify the right message boundary, and CI records evidence under a traceable version.
