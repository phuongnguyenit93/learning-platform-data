# Publishing and Verifying Message Contracts in the Same Broker Lifecycle

## 1. Goal and Real-World Scenario

In a Java/Spring microservice architecture, **order-service** emits an **OrderPlaced** event when an order is confirmed. **fulfillment-service** receives the event from Kafka/RabbitMQ to schedule packing. Both services can compile and pass independent unit tests, yet a change in field name, JSON type, or message metadata on the producer can still break the consumer.

**Pact message contract testing** connects consumer needs with the producer through an automatically verifiable contract. The consumer declares a message interaction and processes a sample message; Pact outputs a **pact file**. The producer uses the Pact verifier to call real message-generation logic and verify payloads and metadata against the Pact. **Pact Broker** manages Pacts and verification results by application version to support CI/CD and deployment decisions.

This lesson belongs to the **Pact Messaging** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Within the scope of contract testing using Pact, Pact Broker, and Spring Cloud Contract on Java/Spring, this lesson covers **the complete lifecycle** from consumer message Pact publication, provider verification by the producer, and versioning to `can-i-deploy`. It also clarifies which parts of Kafka/RabbitMQ transport are **not tested by Pact**.

After this lesson, you can:

- Correctly identify the message consumer, producer/provider, and role of Pact Broker.
- Write Pact interactions for JSON events, selecting matching rules for contents and metadata.
- Structure consumer tests to process sample payloads using real handlers.
- Structure provider verification using real message factories/serializers instead of hardcoded JSON.
- Publish Pacts and verification results with accurate consumer/provider versions and branches.
- Understand pending/WIP Pacts, version selectors, `can-i-deploy`, and recording deployments.
- Diagnose incidents when Pacts fail to load, schemas mismatch, metadata is missing, or publishing fails.

## 2. Pact Broker Is Not a Message-Transport Broker

| Component | Purpose | Operational data |
| --- | --- | --- |
| **Kafka/RabbitMQ** | Distributes business events from producer to subscribers. | Topics, queues, partitions, offsets, keys, deliveries, ACKs. |
| **Pact Broker** | Stores contracts and version-based compatibility verification results. | Pact JSON, pacticipants, consumer versions, provider versions, verification results, branches. |

Real `OrderPlaced` events travel over Kafka/RabbitMQ; **never publish business events to Pact Broker**. Pact files are published to Pact Broker; **never send Pact files as business messages over Kafka**. Pact Broker does not read offsets, manage partitions, or decide event delivery counts.

In our example:

~~~text
order-service (message PROVIDER/producer)
       |
       v
Kafka topic orders.events
       |
       v
fulfillment-service (message CONSUMER/subscriber)
~~~

**The provider name in the Pact must be `order-service`**, not Kafka, `orders.events`, or a cluster name. One `order-service` application can emit multiple event types, and multiple consumers can read the same event.

## 3. Designing the Contract for the OrderPlaced Event

Example contents:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-2026-101",
  "customerId": "CUS-42",
  "totalAmount": 125000,
  "currency": "VND",
  "occurredAt": "2026-12-12T10:15:30Z"
}
~~~

Example message metadata:

~~~text
contentType = application/json
eventType   = OrderPlaced
~~~

Fulfillment-service uses `eventType` to pick the handler; `orderId` to create a packing request; `totalAmount` to apply business policies; `eventId` for tracing/deduplication; and `occurredAt` to record timing. If the consumer only supports `schemaVersion = 1`, that is a **discriminating** value that needs protection.

Not all fields share the same rule:

| Component | Example | Suggested contract rule |
| --- | --- | --- |
| `eventType` | `OrderPlaced` | Equality, because the consumer branches on event type. |
| `schemaVersion` | `1` | Equality if the consumer only supports v1. |
| `eventId` | `evt-1001` | String/pattern; ID changes per event. |
| `orderId` | `ORD-2026-101` | Identifier string/pattern. |
| `customerId` | `CUS-42` | String/pattern when used by consumer. |
| `totalAmount` | `125000` | Integer/number in agreed currency units. |
| `currency` | `VND` | Equality if consumer only supports VND. |
| `occurredAt` | UTC timestamp | Format/regex understood by consumer parser. |
| `contentType` metadata | `application/json` | Equality if decoder depends on media type. |

Sample values for `eventId` and `occurredAt` give consumer tests deterministic data; **they do not force the real producer to emit the exact sample ID/timestamp**. Conversely, a matcher merely stating `eventType` is a string would be too loose: `PaymentCaptured` is also a string, yet fulfillment does not process it as `OrderPlaced`.

In this example, `totalAmount` uses integer VND. If two systems assume different currency units, an integer matcher alone is insufficient business protection; explicitly agree on minor units, scale, or decimals.

## 4. Comparison with HTTP Contracts

| Question | HTTP request/response Pact | Asynchronous message Pact |
| --- | --- | --- |
| What does the consumer do? | Sends HTTP request and reads response. | Receives event and processes contents/metadata. |
| What does the interaction contain? | Method, path, headers, status, body. | Message contents, metadata, matchers, provider state. |
| What does the consumer test use? | Real HTTP client against Pact mock server. | Sample message from Pact passed through real handler/decoder. |
| What does provider verification do? | Calls HTTP endpoint of real provider. | Calls producer code generating real message and matches. |
| Needs Kafka running? | Not applicable. | Not strictly required for pure payload verification. |
| Checks topics, keys, offsets? | No. | Not by default. |

Pact Specification can support multiple messaging styles, such as asynchronous and some synchronous message interactions. This lesson uses an **asynchronous `OrderPlaced` event**; library APIs and Pact file structure must match the actual interaction type and version.

## 5. Diagram of a Pact Broker Lifecycle

~~~mermaid
sequenceDiagram
    participant C as Fulfillment CI
    participant B as Pact Broker
    participant P as Order producer CI
    participant F as OrderEventFactory
    C->>C: Run Pact consumer message tests
    C->>C: Generate Pact file with message interaction
    C->>B: Publish Pact with consumer version/branch
    P->>B: Select and fetch Pacts to verify
    B-->>P: Contents + metadata + matchers + states
    P->>P: Prepare provider state
    P->>F: Generate message via real code
    F-->>P: Actual payload and metadata
    P->>P: Pact verifier matches
    P->>B: Publish result with provider version
    C->>B: can-i-deploy for environment
    B-->>C: Compatibility evidence
~~~

There are **two distinct publish actions**:

1. Consumer publishes **Pact artifact**: which contract a version of `fulfillment-service` requires.
2. Provider publishes **verification result**: which version of `order-service` generated a message satisfying that contract.

The Broker does not automatically run provider verification just because a consumer published a Pact. Provider pipelines must be triggered via build policies, webhooks, or appropriate schedules. **An uploaded Pact does not mean the Pact has been successfully verified.**

## 6. Consumer-Driven Dependency Direction

Order-service can emit messages to multiple subscribers:

~~~text
order-service
   +--> fulfillment-service   needs orderId, totalAmount
   +--> notification-service  needs customerId, orderId
   +--> analytics-service     needs occurredAt, campaignId
~~~

Each consumer can create its own Pact. When `order-service` wants to change its JSON schema, provider CI must fetch and verify **Pacts corresponding to active or upcoming deployed consumer versions**, not just fulfillment's Pact alone.

Consumer-driven contracts reflect fields consumers genuinely use. If fulfillment does not use `campaignId`, do not copy the entire producer DTO and lock `campaignId` just because it is present. If notification uses `customerId`, notification's Pact must protect that field even when fulfillment ignores it.

## 7. Distinguishing Contents, Metadata, and Transport

~~~text
Message contents:
  {"eventType":"OrderPlaced","orderId":"ORD-2026-101",...}

Application metadata:
  contentType = application/json
  eventType   = OrderPlaced

Kafka transport:
  topic = orders.events
  key = ORD-2026-101
  partition = 3
  offset = 10427
~~~

**Contents** are the payload deserialized by the consumer; **metadata** consists of properties contracts can verify when applications depend on them. **Topic/partition/offset/routing** belong to transport. Never assume a Kafka header is captured by Pact if tests do not supply it and the verifier does not match it.

If an event has a valid body yet the producer publishes to the wrong Kafka topic, Pact message verification can still PASS. To verify actual topics/keys/headers, write integration tests with Kafka/RabbitMQ or Testcontainers.

## 8. Declaring a Message Pact with Pact JVM

Example Java Pact DSL for an asynchronous message:

~~~java
import au.com.dius.pact.consumer.MessagePactBuilder;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.core.model.messaging.MessagePact;
import java.util.Map;

@Pact(consumer = "fulfillment-service", provider = "order-service")
MessagePact orderPlacedPact(MessagePactBuilder builder) {
    return builder
        .given("Order ORD-2026-101 has been confirmed")
        .expectsToReceive("OrderPlaced event v1")
        .withMetadata(Map.of(
            "contentType", "application/json",
            "eventType", "OrderPlaced"))
        .withContent(new PactDslJsonBody()
            .stringType("eventId", "evt-1001")
            .stringValue("eventType", "OrderPlaced")
            .integerValue("schemaVersion", 1)
            .stringType("orderId", "ORD-2026-101")
            .stringType("customerId", "CUS-42")
            .integerType("totalAmount", 125000)
            .stringValue("currency", "VND")
            .stringMatcher(
                "occurredAt",
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                "2026-12-12T10:15:30Z"))
        .toPact();
}
~~~

This snippet illustrates **the intent and flow of the consumer DSL**; `MessagePactBuilder`, metadata APIs, imports, and how messages are injected into JUnit tests can vary across Pact JVM/Pact Specification versions. When bringing into a real project, pick compatible Pact consumer/verifier packages and align APIs with the chosen version.

**`given`** names the precondition the provider will build; **`expectsToReceive`** sets the interaction description; **`withContent`** stores the payload and matchers; **`withMetadata`** describes metadata meaningful to the consumer. Never add HTTP methods/paths/statuses to an asynchronous message contract out of habit from HTTP Pact.

## 9. Java/Spring Consumer Handler Using the Actual Message Bytes

DTO:

~~~java
public record OrderPlacedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long totalAmount,
    String currency,
    String occurredAt
) {}
~~~

Handler:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;

public final class OrderPlacedHandler {
    private final ObjectMapper mapper;
    private final FulfillmentService service;

    public OrderPlacedHandler(
        ObjectMapper mapper,
        FulfillmentService service
    ) {
        this.mapper = mapper;
        this.service = service;
    }

    public void handle(byte[] payload) throws IOException {
        OrderPlacedEvent event =
            mapper.readValue(payload, OrderPlacedEvent.class);
        if (!"OrderPlaced".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported event");
        }
        service.schedulePacking(
            event.eventId(),
            event.orderId(),
            event.totalAmount());
    }
}
~~~

`FulfillmentService` is an application business dependency, not a Pact class. In consumer Pact tests, you can mock `FulfillmentService` to assert calls, yet never mock `OrderPlacedHandler`/the JSON decoder under test.

In production, a Kafka adapter can call the same handler:

~~~java
@KafkaListener(topics = "orders.events", groupId = "fulfillment")
public void onEvent(byte[] contents) throws IOException {
    handler.handle(contents);
}
~~~

Message Pact consumer tests call the handler directly with sample bytes; **no real Kafka is required** to prove parsing works. Still, this test does not prove the Kafka listener subscribed to the right topic or commits offsets properly.

## 10. JUnit 5: Consumer Processing the Pact Message

Some Pact JVM JUnit 5 consumer versions support supplying sample messages to tests:

~~~java
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.messaging.Message;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import java.util.List;
import static org.mockito.Mockito.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderPlacedConsumerPactTest {
    // The orderPlacedPact(...) method sits in this test class.

    @Test
    @PactTestFor(pactMethod = "orderPlacedPact")
    void understandsOrderPlaced(List<Message> messages) throws Exception {
        FulfillmentService service = mock(FulfillmentService.class);
        OrderPlacedHandler handler =
            new OrderPlacedHandler(new ObjectMapper(), service);

        byte[] payload =
            messages.get(0).getContents().getValue();
        handler.handle(payload);

        verify(service).schedulePacking(
            "evt-1001", "ORD-2026-101", 125000L);
    }
}
~~~

In the example, message types and `byte[]` accessors must be checked against your exact Pact JVM version; library releases may inject messages using different abstractions. What matters is that **the sample message genuinely passes through the decoder/handler fulfillment uses** and assertions guard behavior, rather than merely asserting the message list is non-null.

If the test manually `new`s an `OrderPlacedEvent` without deserializing JSON, field name changes in payloads can slip through. If the test mocks the handler itself, it fails to prove the consumer can read the message. If the handler uses custom Jackson settings, supply that exact configuration rather than a test `ObjectMapper` differing from production.

## 11. What Does a Pact File Contain?

A message Pact typically records consumer/provider names, interaction descriptions, provider states, contents, matching rules, metadata, and Pact Specification metadata. **Simplified explanatory** example, not a verbatim file emitted by Pact JVM:

~~~json
{
  "consumer": {"name": "fulfillment-service"},
  "provider": {"name": "order-service"},
  "interactions": [
    {
      "description": "OrderPlaced event v1",
      "providerStates": [
        {"name": "Order ORD-2026-101 has been confirmed"}
      ],
      "contents": {
        "eventId": "evt-1001",
        "eventType": "OrderPlaced",
        "schemaVersion": 1,
        "orderId": "ORD-2026-101",
        "totalAmount": 125000
      },
      "metadata": {"contentType": "application/json"}
    }
  ],
  "metadata": {
    "pactSpecification": {"version": "3.0.0"}
  }
}
~~~

Real files may differ in layout with Pact Specification V4 or message plugins; the example also omits `matchingRules`. **Sample bodies do not replace matching rules**: `eventId` may allow variation while `eventType` must preserve `OrderPlaced`. Never hand-edit JSON artifacts to change contracts; update the Pact DSL and regenerate.

## 12. Publishing the Pact File with the Right Consumer Version

Pact JVM can output files per pair:

~~~text
fulfillment-service-order-service.json
~~~

Artifacts usually land in build directories like `build/pacts` or `target/pacts`, or wherever `pact.rootDir` points. CI must ensure Pacts come from **the current commit's test run**, not stale files left over from older builds.

Illustrative CI command:

~~~bash
# Pipeline command example only; not executed in this lesson.
pact-broker publish build/pacts \
  --consumer-app-version "$CI_COMMIT_SHA" \
  --branch "$CI_COMMIT_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Credentials must be supplied by a secret manager/CI via Pact Broker CLI-supported mechanisms; never hardcode tokens into Pact JSON or source code.

**Consumer version** should be a commit SHA or sufficiently specific build ID. Branches help select in-development Pacts, yet do not replace versions. If fulfillment builds A and B publish different Pacts under the same fixed version like `latest`, the Broker lacks reliable data to tell which build requires which fields.

**Publishing a Pact does not prove the producer is compatible.** It only records what contract one consumer version expects.

## 13. Provider Verification for Message Pacts

When `order-service` fetches a message Pact from the Broker, the verifier executes these steps:

1. Select Pacts targeting provider **`order-service`**.
2. Identify message interactions and matching rules.
3. Set up provider state before generating the event.
4. Invoke **the `order-service` code responsible for generating message content**.
5. Obtain payload bytes and appropriate metadata.
6. Match actual contents and metadata against the Pact.
7. Aggregate pass/fail and publish verification results under the provider version.

**Unlike HTTP Pact**, the verifier does not by default send `GET` or `POST` to a controller for a response. For asynchronous messages, it typically invokes a **message provider method** to produce the real message. Kafka/RabbitMQ also do not strictly need to run just for this contract check.

~~~text
Order domain service
     |
     v
Order event factory + serializer  <--- Pact message verifier
     |
     v
KafkaTemplate / Outbox publisher  <--- Integration test with real broker
~~~

Crucially, the message provider method must **share serialization/assembly code with the production publisher**. A method returning a hand-written JSON string tailored to pass matchers produces a false green while the real producer emits different data.

## 14. Example order-service Message-Generation Code

Producer event DTO:

~~~java
public record OrderPlacedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long totalAmount,
    String currency,
    String occurredAt
) {}
~~~

Encoder using Java/Spring serializer:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class OrderEventEncoder {
    private final ObjectMapper mapper;

    public OrderEventEncoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public byte[] encode(OrderPlacedEvent event)
        throws JsonProcessingException {
        return mapper.writeValueAsBytes(event);
    }
}
~~~

Example fixture constructing an event:

~~~java
OrderPlacedEvent event = new OrderPlacedEvent(
    "evt-1001",
    "OrderPlaced",
    1,
    "ORD-2026-101",
    "CUS-42",
    125000L,
    "VND",
    "2026-12-12T10:15:30Z"
);

byte[] messageBody = encoder.encode(event);
~~~

In real applications, producers may generate `eventId`, timestamps, and contents from databases or domain events. Pacts should use type/format matchers for dynamic values. If the system uses Avro or Protobuf instead of JSON, use the matching serializer and Pact plugin/toolchain; never substitute fake JSON to pass verification.

## 15. Pact JVM JUnit 5 Provider Verification

In Pact JVM versions supporting message verification, a provider test class typically needs:

- **`@Provider`** with name `order-service`.
- **`@PactBroker`** or a local Pact loader.
- **`@State`** to prepare producer input data.
- **`@PactVerifyProvider`** with a description matching the message interaction.
- **`MessageTestTarget`** for message contracts instead of `HttpTestTarget`.
- **`@TestTemplate`** and `PactVerificationInvocationContextProvider` to drive the verifier.

Illustrative example:

~~~java
import au.com.dius.pact.provider.junit5.MessageTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.PactVerifyProvider;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("contract-test")
@Provider("order-service")
@PactBroker(url = "https://pact-broker.example.test")
class OrderMessageProviderPactTest {

    @Autowired
    OrderTestFixture fixture;

    @Autowired
    OrderEventEncoder encoder;

    @BeforeEach
    void setup(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @State("Order ORD-2026-101 has been confirmed")
    void confirmedOrderExists() {
        fixture.prepareConfirmedOrder(
            "ORD-2026-101", "CUS-42", 125000L);
    }

    @PactVerifyProvider("OrderPlaced event v1")
    byte[] produceOrderPlaced() throws Exception {
        OrderPlacedEvent event =
            fixture.orderPlacedEventFor("ORD-2026-101");
        return encoder.encode(event);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

The example describes the **technical flow**, not a compiled project. `OrderTestFixture` is an application-built helper. Imports/packages of annotations, loaders, `MessageTestTarget`, and message return types (`String`, `byte[]`, message-with-metadata...) depend on Pact JVM and Pact Specification versions. Align with exact library APIs when integrating into a project.

### Explaining the Test Lifecycle

1. JUnit initializes the Spring Boot test application context.
2. Pact downloads message Pacts to verify from the Broker.
3. The verifier identifies declared provider states.
4. The `@State` handler creates the order and related data in the test database.
5. The `@PactVerifyProvider` method builds `OrderPlacedEvent` using `order-service` code.
6. The application's encoder serializes it to bytes.
7. Pact matches the payload against expected contents/matching rules.
8. The verifier builds results and can publish to the Broker if configured.

**If the Pact includes metadata**, such as `contentType` and `eventType`, provider code must return **both message contents and metadata** via an API supported by your Pact JVM version. The example above only illustrates raw payloads; do not claim metadata was matched if the real adapter did not supply it.

## 16. Metadata May Require a Message-with-Metadata Adapter

When the real producer sends:

~~~text
contents = OrderPlaced JSON
metadata:
  contentType = application/json
  eventType = OrderPlaced
~~~

the application can model:

~~~java
public record OutgoingMessage(
    byte[] body,
    java.util.Map<String, Object> metadata
) {}
~~~

Code creating the actual message:

~~~java
OutgoingMessage outgoing = new OutgoingMessage(
    encoder.encode(event),
    Map.of(
        "contentType", "application/json",
        "eventType", "OrderPlaced")
);
~~~

Provider verification must **convert `outgoing` into the result type accepted by that Pact JVM version**, such as an abstraction holding bytes and metadata. Do not assume a method returning raw bytes verifies Kafka headers. Conversely, do not put transport headers meaningless to the consumer into the Pact just because they always appear in test environments.

If fulfillment uses `eventType` metadata to select handlers, tests must ensure **both the provider logic generating metadata and consumer logic reading metadata** are verified at the appropriate layer.

## 17. Provider State and Data Isolation

A state such as:

~~~text
Order ORD-2026-101 has been confirmed
~~~

requires `order-service` test setup:

- Order exists in the test database.
- Business status is `CONFIRMED`.
- Customer, total amount, and currency fit the intended event.
- Fixtures can be recreated independently for each interaction.
- Never touch production data or depend on execution order.

In systems using a transactional outbox:

~~~text
Order transaction
    -> write order
    -> write outbox row/event
    -> outbox publisher sends to Kafka
~~~

The Pact verifier should invoke the event-generation or serialization code **genuinely belonging to the production path**. However, proving the outbox row commits, the publisher runs, sends to the right topic, handles retries, and gets consumer ACKs requires separate integration tests. **Pact message verification tests the data contract, not the full event pipeline by default.**

If `@State` setup and data-reading logic run in separate transactions, uncommitted records may be invisible. In Spring/JPA, `saveAndFlush` does not mean the transaction committed. Pick the right fixture/transaction strategy for the real test environment.

## 18. Selecting Pacts from the Broker for Relevant Consumer Versions

Suppose the Broker holds:

~~~text
fulfillment-service v1.4 -> order-service: OrderPlaced v1
fulfillment-service v1.5 -> order-service: OrderPlaced v1 adding currency
notification-service v3.2 -> order-service: needs customerId
analytics-service v2.7 -> order-service: needs occurredAt
~~~

Provider `order-service` can affect multiple subscribers at once. **Verifying only fulfillment's latest Pact** can miss contracts of notification and analytics, or older fulfillment versions still running in production.

When fetching Pacts from the Broker, ensure:

1. Exact provider name.
2. Broker access rights and valid credentials.
3. Consumer version selectors matching active branches/environments/versions.
4. Clear test scope: at least one interaction verified when relevant Pacts exist.
5. Pact Specification and message plugins supported by both consumer and provider toolchains.
6. Never replace a published Pact version's file with content no longer matching its original commit.

Pact Broker offers selection by branches, environments, and pending/WIP Pact features depending on config and version. **Pending Pacts do not mean the provider is compatible**: that is a policy managing build-blocking and new-contract rollouts, not a PASS result.

## 19. Publishing Verification Results Tagged with the Exact Provider Version

After `order-service` verification finishes, the pipeline must publish results under the **exact version of the tested producer code**. Common Pact JVM configurations include:

~~~properties
# Illustrative: replace placeholders with CI-supplied values.
pact.verifier.publishResults=true
pact.provider.version=ORDER_SERVICE_COMMIT_SHA
pact.provider.branch=main
~~~

Property names and branch support can differ across Pact JVM versions. What matters is that the provider version is a traceable commit SHA or build ID, **never constantly `latest`**.

| Identifier | Example | Meaning |
| --- | --- | --- |
| Consumer version | `fulfillment-commit-a12` | Version that generated the Pact. |
| Provider version | `order-commit-b73` | Version that ran the verifier. |
| Event ID | `evt-1001` | Business message identifier, not application version. |
| Schema version in payload | `1` | Event structure version, distinct from app version. |

### Two Different Failure Types

**Verification fail:** content or metadata generated by the provider mismatches the Pact; may also stem from state setup, serializer, or API mismatch. **Publish result fail:** the verifier may pass locally yet the Broker never receives results due to URL, credentials, network, or missing version. The second case **leaves no compatibility evidence on the Broker**; never infer PASS from build logs alone.

A passing verification for `order-service` version B does not prove version C remains compatible, and a result for fulfillment Pact A does not prove a new fulfillment Pact D passes.

## 20. can-i-deploy and Environment Data

Once Pacts and verification results exist, pipelines run **`can-i-deploy`** to check whether a candidate version is safe alongside related versions in the target environment.

Illustrative CI command:

~~~bash
# Illustrative, not executed in this lesson.
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$ORDER_SERVICE_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Pact Broker requires deployment/release records when workflows target environments. After a successful deployment, CI should record the deployed version via Broker-supported mechanisms. If environment records are stale or missing, check results may not reflect what is actually running.

**Never use results from another environment or another provider version to authorize deployment.** Compatibility is a relationship between specific versions and environment policy, not a global badge on a service.

## 21. Changing Message Schemas and Migration

Suppose `order-service` wants to change to:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "ORD-2026-101",
  "totalAmount": {
    "minorUnits": 125000,
    "currency": "VND"
  }
}
~~~

In v1, fulfillment reads `totalAmount` as an integer. In v2, `totalAmount` is an object. That is a structural change, not automatically compatible just because JSON remains valid. Dropping `customerId` can also break `notification-service`, which relies on that field.

A migration process can be:

1. Inspect deployed consumer versions and their Pacts.
2. Keep supporting v1 events while old consumers remain, or dual-emit v1/v2 per agreed strategy.
3. New consumers support schema v2 and publish corresponding Pacts.
4. Producer verifies required Pacts across coexisting versions.
5. Retire v1 only after relevant consumers have upgraded and `can-i-deploy` has sufficient evidence.

**`schemaVersion` in the event differs from app version on Pact Broker.** Event version describes payload structure; app version identifies a build/commit of `order-service` or `fulfillment-service`. The Broker does not treat `schemaVersion=2` as a substitute for provider version.

## 22. Breaking-Change Detection Matrix

| Producer change | Impact on consumer using v1 | Reason |
| --- | --- | --- |
| Different `eventId` per message | Usually compatible | String/pattern matchers allow dynamic IDs. |
| `totalAmount` 125000 changed to 180000 | Usually compatible when matching type | Dynamic values may vary. |
| `totalAmount` integer changed to string `"125000"` | Breaking when Pact requires integer | JSON type changed. |
| `eventType` `OrderPlaced` changed to `PaymentCaptured` | Breaking | Consumer branches by `eventType`. |
| `schemaVersion` 1 changed to 2 | Breaking if consumer only supports v1 | Parser/DTO may reject it. |
| Remove `orderId` | Breaking when required field | Consumer loses order identifier. |
| Add optional `salesChannel` | Potentially compatible | Depends on decoder/matchers. |
| Drop `contentType` metadata | Breaking if consumer relies on this metadata | Decoder lacks format info. |
| Valid JSON yet wrong Kafka topic | Pact payload test may miss it | Must test transport. |
| Event arrives twice | Pact message test does not catch it automatically | Requires idempotency testing. |

Assessments above must reflect real matching rules and consumer behavior. Never assume **adding a field is always compatible** if the consumer's Jackson config enables `FAIL_ON_UNKNOWN_PROPERTIES` or the parser enforces strict shapes.

## 23. What Pact Message Contracts Do Not Check by Default

Pact protects **message contents/metadata and version compatibility** when tests are written properly. It does not prove on its own:

- Producer publishes to the right Kafka topic or RabbitMQ exchange/queue.
- Routing keys/partition keys are right.
- Broker connectivity and SASL/TLS/ACL permissions are valid.
- Consumers receive messages in order.
- Offset commits, ACK/NACK, and replays work properly.
- Retries, backoff, and dead-letter queues operate.
- At-most-once/at-least-once/exactly-once semantics hold.
- Consumers process duplicate messages idempotently.
- Transactional outboxes actually publish to the broker.
- Latency or throughput meets operational targets.

A supplementary integration test can use:

~~~text
real order-service
    -> Kafka Testcontainers
    -> read record from real topic
    -> assert topic/key/headers/contents
    -> pass record to consumer adapter if needed
~~~

**Pact Broker does not replace Kafka**, and Pact verification does not replace integration/resilience tests. Separating evidence layers keeps tests fast without overpromising.

## 24. Spring Cloud Contract, WireMock, and Schema Registry

| Topic | Pact message contract | Spring Cloud Contract messaging | Schema registry |
| --- | --- | --- | --- |
| Contract source | Consumer describes message interactions. | DSL usually owned by producer or shared repo. | Versioned schemas per subject. |
| Consumer test | Processes sample payload from Pact. | Stub/trigger/test per SCC toolchain. | Decodes/validates against schema if integrated. |
| Provider test | Producer generates real message; verifier matches Pact. | Generated tests verify publisher against DSL. | Checks serialization/schema compatibility. |
| Artifact | Pact + matchers + metadata. | Contracts, generated tests/stubs. | Versioned schemas. |
| Version compatibility | Pact Broker and verification results. | Artifact versions + CI. | Registry compatibility rules + CI. |

Schema registry can complement Pact; it does not prove a specific consumer handles business logic properly when a new enum appears or metadata changes. Spring Cloud Contract also has messaging contract mechanisms, yet does not generate Pact artifacts or verification results on Pact Broker.

**WireMock mainly mocks HTTP**; it is not a Kafka broker by default and is not a way to create message Pacts via ordinary HTTP mappings.

## 25. CI/CD Across the Same Broker Lifecycle

~~~mermaid
flowchart TD
    A["Commit fulfillment"] --> B["Message consumer Pact tests"]
    B --> C{"Tests green and new Pact valid?"}
    C -->|No| X["Stop publishing"]
    C -->|Yes| D["Publish Pact + consumer version"]
    D --> E["Pact Broker"]
    F["Commit order-service"] --> G["Provider CI fetches relevant Pacts"]
    E --> G
    G --> H["@State prepares data"]
    H --> I["Producer code generates real message"]
    I --> J["Pact verifier matches"]
    J --> K["Publish result + provider version"]
    K --> L["can-i-deploy"]
    L --> M{"Sufficient evidence for environment?"}
    M -->|Yes| N["Deploy and record deployment"]
    M -->|No| O["Investigate mismatch or missing verification"]
~~~

**Consumer CI:** runs message tests, verifies Pact files come from the current build, publishes by commit/branch, uses secrets for the Broker, and never ignores errors when tests fail to run.

**Provider CI:** selects enough relevant Pacts, builds states, emits messages from real serializers, verifies contents/metadata, publishes results under `order-service` commit, and evaluates `can-i-deploy`.

**Never treat 0 verified interactions as compatibility success.** A misconfigured selector can leave the pipeline loading zero Pacts. Report explicitly how many contracts/interactions ran and check Broker state after publishing.

## 26. Common Troubleshooting

| Symptom | Cause | Fix direction |
| --- | --- | --- |
| Consumer test green yet no Pact file | Wrong test task/output, file in another folder | Check JUnit execution and Pact JVM output directory. |
| Pact publish 401/403 | Wrong token, URL, or Broker permissions | Supply right secret; never hardcode credentials. |
| Provider sees no Pacts | Wrong provider name or selector | Verify pacticipant/consumer versions. |
| Message verifier never calls method | Description differs from `@PactVerifyProvider` or wrong target | Check interaction mapping. |
| `@State` not found | State name differs between Pact and test | Align names, ensure right fixture setup. |
| JSON `totalAmount` wrong type | Serializer switched integer to string | Fix code or coordinate migration. |
| Metadata mismatch | Method only returns bytes without metadata | Check your Pact JVM version's metadata adapter. |
| Producer verification green yet Kafka fails to emit | Routing/topic/publisher bug | Add integration tests with broker. |
| New Pact not understood by verifier | Incompatible Pact Specification/plugins | Align tooling versions. |
| Broker missing verification result | Publishing disabled, missing version, or network error | Check config and Broker results. |
| `can-i-deploy` rejects | Missing verifications or stale deployment records | Inspect versions and environments. |
| Test flake | Shared fixtures, overly strict equality on IDs/timestamps | Isolate data, use proper matchers. |

When debugging, read the **actual Pact artifact**, matching rules, interaction descriptions, provider states, actual payloads/metadata, versions, and publish outcomes; looking only at a green build badge is never enough.

## 27. Practical Exercise

System setup:

~~~text
fulfillment-service F1: receives OrderPlaced v1
notification-service N1: receives OrderPlaced v1
order-service O1: emits OrderPlaced v1
~~~

Producer wants to release O2:

~~~json
{
  "eventId": "evt-2002",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "ORD-2026-101",
  "totalAmount": {
    "minorUnits": 125000,
    "currency": "VND"
  }
}
~~~

**Exercise A:** Identify what can affect F1/N1: `totalAmount` changing from integer to object and `customerId` being dropped. Explain why each consumer's Pact catches different bugs.

**Exercise B:** Put in order: consumer test → pact file → publish under consumer version → producer fetches pact → producer message verification → publish result under provider version → `can-i-deploy` O2 before deployment.

**Exercise C:** Producer verification returns PASS yet no result appears on the Broker. Check `publishResults`, provider version/branch, credentials, URL, network, and selectors. Never treat local PASS as proof the Broker received it.

**Exercise D:** If O2 no longer supports v1, propose a transition roadmap supporting both event versions or upgrading consumers before retiring v1; tie in Pact versions and deployment environments.

### True or False?

1. Pact Broker receives business `OrderPlaced` events like Kafka.
2. Consumer Pact tests can process sample messages without real Kafka.
3. Producer verifiers can invoke the event factory/serializer to produce the actual message.
4. Passing provider verification proves Kafka retries and partitioning work.
5. Passing results for provider O1 automatically apply to O2.
6. If a consumer depends on metadata, asserting JSON body alone is sufficient.

**Answers:** (1) False; Pact Broker manages contracts. (2) True for pure message contract tests. (3) True. (4) False, integration/resilience tests are required. (5) False. (6) False.

## 28. Practical Implementation Checklist

- [ ] Consumer/provider accurately assigned by message receive/emit direction.
- [ ] Pact Broker clearly distinguished from Kafka/RabbitMQ transport.
- [ ] Consumer tests pass sample payloads through real decoders and handlers.
- [ ] Contracts describe contents, metadata, and matchers the consumer actually needs.
- [ ] `eventType` and `schemaVersion` avoid overly loose matchers when consumers rely on them.
- [ ] Dynamic `eventId`/timestamps are not arbitrarily locked to sample values.
- [ ] Pact artifacts come from the current test run, containing no secrets or real personal data.
- [ ] Pacts are published with traceable consumer versions and branches.
- [ ] Provider CI selects Pacts of relevant consumer versions.
- [ ] Provider states are prepared independently with deterministic fixtures.
- [ ] Producer verification generates messages via real production serializer code.
- [ ] Provider message source methods match interaction descriptions accurately.
- [ ] Metadata is supplied and verified when required by contracts.
- [ ] Pact Specification/plugin/JVM versions are supported by both sides.
- [ ] Verification results are published with exact provider versions/branches.
- [ ] Stale results are never assumed to carry over to new versions.
- [ ] `can-i-deploy` uses accurate environments and deployment/release records.
- [ ] Separate integration tests cover Kafka/RabbitMQ routing, keys, retries, offsets, and idempotency.
- [ ] Pipelines catch failures to load Pacts or scenarios where zero interactions are verified.

## 29. Conclusion

The message Pact lifecycle in Pact Broker connects two pieces of evidence:

~~~text
Fulfillment consumer test
    -> Message Pact file (contents + metadata + matchers)
    -> Publish under fulfillment version
    -> Pact Broker
    -> Order-service provider verification
    -> Generate message via real producer code
    -> Match and publish result under order-service version
    -> can-i-deploy for target environment
    -> Deploy, record deployment
~~~

Three boundaries to remember: **Pact Broker does not transport business events**; **message contract verification does not automatically verify Kafka routing/delivery**; and **compatibility always binds to the exact Pact and provider versions actually verified**.

When consumers publish accurate contracts, producers verify payloads/metadata from production code, and CI/CD gates on Broker data before deployment, engineering teams catch integration-breaking event changes early while keeping Kafka/RabbitMQ tests at the proper infrastructure layer.
