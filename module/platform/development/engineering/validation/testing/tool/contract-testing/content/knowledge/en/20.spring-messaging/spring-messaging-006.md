# Spring Cloud Stream Integration and Test Binder Mechanism

## 1. Context: Testing Message Flows Without a Real Broker

A Spring application can send and receive messages via Kafka, RabbitMQ, or another messaging platform. When writing contract tests, teams need to verify two things:

- The application produces the exact message consumers expect.
- The application receives messages and executes its published behavior.

If every test run required starting a real broker, local development and CI runs would be slow and heavily dependent on networking, credentials, and infrastructure state. Spring Cloud Stream provides the **Binder** abstraction so applications work with destinations without coupling business code to a specific broker. The project also provides a **Test Binder** to test message flows in memory.

Example where `inventory-service` receives a stock reservation command and emits an event:

~~~text
order-service
    |
    | InventoryReservationRequested
    v
inventory-commands
    |
    v
inventory-service
    |
    | InventoryReserved
    v
inventory-events
    |
    v
fulfillment-service
~~~

In tests, Test Binder can provide in-memory bindings and destinations to feed messages into consumers or capture messages from producers. This lets you test serialization, function wiring, and part of application behavior without Kafka/RabbitMQ running.

This lesson belongs to the **Spring Messaging** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The module practices contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract (SCC), from consumer interactions to provider verification, stub generation, and CI/CD. The lesson focuses on integrating Spring Cloud Stream with Test Binder while distinguishing Test Binder from SCC's message verification mechanism.

After this lesson, you will be able to:

1. Explain the role of a Binder in Spring Cloud Stream.
2. Configure Test Binder for a test context.
3. Use `InputDestination` to send messages to a binding and `OutputDestination` to capture output messages.
4. Test producers using `StreamBridge` or function-based bindings.
5. Distinguish binding name, destination, and consumer group.
6. Connect Test Binder with provider contract verification strategies.
7. Recognize behaviors that require supplemental testing against a real broker.

## 2. What Are Spring Cloud Stream and a Binder?

Spring Cloud Stream is a framework for building message-driven applications on Spring. It provides a programming model for producers and consumers, binding configuration, message conversion, and middleware connectivity through binder implementations.

A **binder** is an adapter connecting an application's bindings to a messaging system. Examples:

| Binder | System typically connected |
|---|---|
| Kafka binder | Apache Kafka |
| Rabbit binder | RabbitMQ |
| Test binder | In-memory message channels for testing |

Applications typically work with binding names and logical destinations. The binder is responsible for mapping them to a specific transport.

### Decoupling Business Code from the Broker

~~~java
@Component
public class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    public InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        streamBridge.send("inventoryEvents-out-0", event);
    }
}
~~~

Business code calls `publish`. Binding name `inventoryEvents-out-0` is configured to map to destination `inventory-events`. In production, the Kafka/Rabbit binder handles sending; in tests, Test Binder can supply the corresponding binding.

Do not instantiate `KafkaTemplate` directly in every service just to emit events if the architectural goal is using Spring Cloud Stream abstractions. Conversely, if an application intentionally uses a Kafka client directly, Test Binder will not automatically replace that Kafka client.

## 3. Three Concepts to Distinguish: Binding, Destination, and Group

This is a frequent source of configuration errors.

| Concept | Example | Meaning |
|---|---|---|
| Binding name | `inventoryEvents-out-0` | Binding name in the Spring Cloud Stream application model |
| Destination | `inventory-events` | Logical topic/queue/destination the binder maps to |
| Consumer group | `inventory-service` | Consumer group sharing message consumption per broker/binder semantics |

With the function-based model, Spring Cloud Stream typically generates binding names by convention:

- `reserveInventory-in-0`: first input binding of function `reserveInventory`.
- `reserveInventory-out-0`: first output binding of function `reserveInventory`.

Binding names are identifiers inside the application; destinations are logical resource names on the middleware. Do not arbitrarily change `sentTo('inventory-events')` to `sentTo('inventoryEvents-out-0')` or vice versa without verifying which name the SCC verifier observes.

### Configuration Example

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
          group: inventory-service
        inventoryEvents-out-0:
          destination: inventory-events
          content-type: application/json
~~~

Here:

- `reserveInventory-in-0` is the binding name.
- `inventory-commands` is the input destination.
- `inventory-service` is the consumer group.
- `inventoryEvents-out-0` is the output binding name used by the publisher.
- `inventory-events` is the output destination.

Some setups use `Supplier`/`Function` beans to create output bindings instead of `StreamBridge`. Choose the approach matching your application structure, and do not invent arbitrary binding names while forgetting to declare their mappings.

## 4. What Does Test Binder Do?

**Spring Cloud Stream Test Binder** is a binder implementation designed for testing, allowing applications to send and receive messages over in-memory channels. It helps test wiring and behavior at the message boundary without running an external broker.

In tests, key abstractions include:

- `InputDestination`: sends messages into an application's input binding.
- `OutputDestination`: receives messages from an application's output binding.
- `@EnableTestBinder`: enables Test Binder in the Spring test context per the usage pattern of the corresponding version.

Consumer test flow:

~~~text
Test code
  -> InputDestination.send(...)
  -> input binding
  -> application function/consumer
  -> service/repository
  -> assert state or output message
~~~

Producer test flow:

~~~text
Test code
  -> call application service/publisher
  -> StreamBridge or output binding
  -> Test Binder
  -> OutputDestination.receive(...)
  -> assert payload and headers
~~~

Test Binder is not a full Kafka simulator and does not replace a real broker for every kind of integration test. It provides an in-memory message environment well suited for testing logic and bindings.

## 5. Adding the Test Binder Dependency

With Maven, the test dependency typically looks like:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-stream-test-binder</artifactId>
    <scope>test</scope>
</dependency>
~~~

With Gradle:

~~~groovy
dependencies {
    testImplementation("org.springframework.cloud:spring-cloud-stream-test-binder")
}
~~~

Manage versions via a Spring Cloud release train/BOM compatible with your project's Spring Boot and Spring Cloud Stream versions. Do not pick the latest Test Binder version independently of the remaining Spring Cloud dependencies.

### Keep the Dependency Out of Production Runtime

Test Binder is testing infrastructure. Keep the dependency in test scope (`test` or `testImplementation`) to avoid packaging the test binder into production applications.

In multi-module builds, only modules testing message flows need this dependency. Do not add Test Binder to every module out of habit.

## 6. Enabling Test Binder in the Test Context

A test class can use:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.stream.binder.test.EnableTestBinder;

@SpringBootTest
@EnableTestBinder
class InventoryMessagingTest {
}
~~~

`@EnableTestBinder` activates Test Binder configuration for the test context per the API of your Spring Cloud Stream version. Once properly configured, tests can inject `InputDestination` and `OutputDestination`.

Some release trains auto-configure the test binder based on classpath dependencies or vary in how test infrastructure is enabled. Check the documentation for the exact version pinned in your build. Do not copy annotations/imports from another project on a different Spring Cloud Stream version without confirming.

Never enable Test Binder on the main application class. It is a test-environment choice, not a production binder.

## 7. Testing Producers with OutputDestination

Suppose the provider has an event model:

~~~java
public record InventoryReserved(
    String reservationId,
    String sku,
    int quantity
) {}
~~~

Publisher:

~~~java
@Component
public class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    public InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        boolean sent = streamBridge.send("inventoryEvents-out-0", event);
        if (!sent) {
            throw new IllegalStateException("Could not publish inventory event");
        }
    }
}
~~~

Test:

~~~java
@SpringBootTest
@EnableTestBinder
class InventoryEventPublisherTest {

    @Autowired
    InventoryEventPublisher publisher;

    @Autowired
    OutputDestination output;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void publishesInventoryReserved() throws Exception {
        publisher.publish(new InventoryReserved("R-42", "SKU-42", 2));

        Message<byte[]> message =
            output.receive(1000, "inventoryEvents-out-0");

        assertThat(message).isNotNull();

        JsonNode payload = objectMapper.readTree(message.getPayload());
        assertThat(payload.get("reservationId").asText()).isEqualTo("R-42");
        assertThat(payload.get("sku").asText()).isEqualTo("SKU-42");
        assertThat(payload.get("quantity").asInt()).isEqualTo(2);
    }
}
~~~

This is an illustrative example. Projects need matching imports, binding config, Jackson converters, and Spring Cloud Stream versions. The received payload may be `byte[]` when serialized; actual types depend on converters and test setup.

### Why Test Through OutputDestination?

A unit test mocking `StreamBridge` proves the publisher called the expected method with an object, but leaves bindings, message conversion, and output channels untested. Test Binder extends coverage across this integration layer.

Even so, this test does not yet prove a real Kafka broker receives the message or a production consumer group reads it.

## 8. Testing Consumers with InputDestination

Suppose the application has a consumer function:

~~~java
@Configuration
class InventoryFunctions {

    @Bean
    Consumer<InventoryReservationRequested> reserveInventory(
            InventoryApplicationService service
    ) {
        return request -> service.reserve(
            request.sku(),
            request.quantity()
        );
    }
}
~~~

Binding:

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
          content-type: application/json
~~~

Test:

~~~java
@SpringBootTest
@EnableTestBinder
class InventoryCommandConsumerTest {

    @Autowired
    InputDestination input;

    @Autowired
    InventoryRepository repository;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void reservesInventoryFromCommand() throws Exception {
        InventoryReservationRequested command =
            new InventoryReservationRequested("SKU-42", 2);

        byte[] payload = objectMapper.writeValueAsBytes(command);
        input.send(
            new GenericMessage<>(payload),
            "reserveInventory-in-0"
        );

        Inventory item = repository.findBySku("SKU-42").orElseThrow();
        assertThat(item.availableQuantity()).isEqualTo(3);
    }
}
~~~

The test sends a message to the input binding. Test Binder routes the message to the consumer function, and then the test verifies the result through repository/service state.

This is an illustrative skeleton; the repository requires initial fixtures, transaction/test cleanup, and appropriate imports. If the consumer executes asynchronously, assertions must wait for results via a bounded synchronization mechanism rather than an arbitrary sleep.

## 9. Using Test Binder with the Function-Based Programming Model

Spring Cloud Stream supports `Supplier`, `Function`, and `Consumer` beans. Binding names are generated from the function name and input/output direction.

Example:

~~~java
@Bean
Function<InventoryReservationRequested, InventoryReserved> reserveInventory() {
    return request -> new InventoryReserved(
        "R-42",
        request.sku(),
        request.quantity()
    );
}
~~~

Conventional binding names:

~~~text
reserveInventory-in-0
reserveInventory-out-0
~~~

Tests can:

1. Send the request via `InputDestination` to binding `reserveInventory-in-0`.
2. Receive the outcome via `OutputDestination` from binding `reserveInventory-out-0`.
3. Verify the payload after conversion.

Configuration example:

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
        reserveInventory-out-0:
          destination: inventory-events
~~~

In tests, prefer the binding names created by the function model. Destination is the logical resource name, not necessarily the parameter `InputDestination`/`OutputDestination` expects in every setup. Check your version's Test Binder API if using explicit binding aliases or dynamic destinations.

## 10. Using StreamBridge for Output Bindings

`StreamBridge` is helpful when the application emits messages from a regular service method instead of returning outputs from a `Supplier`/`Function`.

Example:

~~~java
public void publish(String sku, int quantity) {
    InventoryReserved event =
        new InventoryReserved("R-42", sku, quantity);

    streamBridge.send("inventoryEvents-out-0", event);
}
~~~

When the binding is declared:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory-events
          content-type: application/json
~~~

Test Binder can provide an output channel for this binding. Consumer tests receive messages via `OutputDestination` using binding name `inventoryEvents-out-0`.

If using undeclared dynamic destinations, verify naming, binding creation, and message retrieval against your `StreamBridge`/Test Binder version. For contract tests, explicitly declaring bindings usually makes tests easier to read and more stable.

## 11. Headers and Content Type in Test Binder

Messages contain more than payloads; headers influence routing, conversion, and consumer behavior.

Example sending a message with headers:

~~~java
Message<InventoryReserved> message =
    MessageBuilder.withPayload(
        new InventoryReserved("R-42", "SKU-42", 2)
    )
    .setHeader("event-version", "1")
    .setHeader("correlationId", "corr-1009")
    .build();

streamBridge.send("inventoryEvents-out-0", message);
~~~

In tests, verify both the payload and the headers consumers actually rely on:

~~~java
Message<byte[]> received =
    output.receive(1000, "inventoryEvents-out-0");

assertThat(received).isNotNull();
assertThat(received.getHeaders().get("event-version")).isEqualTo("1");
~~~

Header names, data types, and whether headers survive serialization depend on the binder/converter. Do not assert broker-generated internal headers such as offset, partition, or delivery tag unless they are part of a public contract.

### Content Type

For JSON payloads, configuring the proper content type keeps converter serialization/deserialization consistent. Do not assert only on a Java object before sending; inspect the received bytes/JSON to catch wrong types or missing fields.

## 12. Isolating Data and Messages Between Tests

Test Binder runs inside the Spring test context with in-memory message channels. That does not mean every test starts with empty queues or reset database state.

Principles:

- Use isolated data per test.
- Reset repository/database fixtures.
- Consume all output messages produced by the test.
- Do not let messages from an earlier test be misread by the next test.
- Use separate destinations if parallel tests need isolation.
- Control retries and asynchronous consumer behavior.
- Avoid sharing mutable singleton fixtures across test classes.

For instance, a test that emits two events but receives only one may leave the second event in the output channel. The next test could mistakenly read it if sharing the same binding/context.

If a test suite requires strong isolation, consider separate contexts, separate destinations, or version-supported test infrastructure resets. Do not assume `@DirtiesContext` is the default solution for every test; it increases context startup time.

## 13. Test Binder and Spring Cloud Contract

Spring Cloud Contract (SCC) has its own contract DSL and message verifier layer. With output message contracts, SCC can generate provider tests from `outputMessage` and `triggeredBy(...)`.

These layers hold distinct responsibilities:

| Layer | Role |
|---|---|
| SCC DSL | Describes output messages committed by the provider |
| Generated provider test | Calls trigger methods and verifies output per contract |
| SCC `MessageVerifier` abstraction | Provides message send/receive interface for generated verification |
| Spring Cloud Stream | Provides binding abstractions for producers/consumers |
| Test Binder | Provides in-memory binders for the test context |

Do not treat `InputDestination`/`OutputDestination` and SCC's `MessageVerifier` as the same API. They belong to different integration layers. When running SCC generated tests with Spring Cloud Stream, a compatible adapter/integration is required so the message verifier observes the exact binding/destination served by Test Binder.

### Annotations Do Not Replace Each Other

- `@EnableTestBinder` enables Test Binder for the Spring Cloud Stream test context per the corresponding version.
- `@AutoConfigureMessageVerifier` configures SCC's message verification support when the workflow/version requires it.

The two annotations solve different problems. Combine them only when the SCC messaging integration and Spring Cloud Stream release train in use support that combination. Adding both annotations does not automatically guarantee generated tests connect to the right destination.

Before integrating, confirm:

1. SCC plugin/verifier version.
2. Spring Cloud Stream version.
3. Whether the message verifier adapter supports the transport/binder in use.
4. That Test Binder initializes within the same Spring test context.
5. That `triggeredBy` invokes the right application service/publisher.
6. That `outputMessage.sentTo(...)` matches the destination observed by the verifier.

If no direct adapter fits, you can still use Test Binder for application-level message tests and use SCC's verification mechanism under its supported configuration separately. Do not claim two test paths are equivalent if they do not exercise the same integration path.

## 14. Example Combining an SCC Contract and Spring Cloud Stream Test Binder

Illustrative contract:

~~~groovy
Contract.make {
    description "Publishes InventoryReserved after reservation"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Provider base class:

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryContractBase {

    @Autowired
    ReservationService reservationService;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void prepare() {
        fixture.reset();
        fixture.createSku("SKU-42", 5);
    }

    public void publishInventoryReserved() {
        reservationService.reserve("SKU-42", 2);
    }
}
~~~

If your project's SCC release train and adapter support using Spring Cloud Stream Test Binder, test configuration can enable Test Binder in that context. Binding config maps output to `inventory-events`, and the message verifier captures output from the matching channel/destination.

**This is a conceptual integration layout, not a promise that pasting two annotations works across every version.** The adapter/verifier and binder configuration must follow the documentation for the versions in use. Otherwise, generated tests may time out even while a standalone `OutputDestination` test passes.

## 15. Test Binder Is Not a Real Broker

Test Binder is very useful, yet it does not simulate all Kafka/RabbitMQ semantics.

| Behavior | Suitable for Test Binder? | Real broker test needed? |
|---|---|---|
| Function wiring and basic message flow | Yes | Not always |
| Payload mapping and many app headers | Yes, within the converter/config used | Possibly if real serializer/binder differs |
| Producer/consumer code paths | Yes | Yes |
| Broker authentication/TLS | Cannot prove | Yes |
| Topic/queue provisioning and ACLs | Cannot prove | Yes |
| Consumer group rebalancing | Does not replace broker behavior | Yes |
| Kafka partition assignment/ordering | Not fully simulated | Yes |
| Retries, DLQs, and broker delivery semantics | Only checks configured logic within test binder scope | Yes |
| Transactions/exactly-once behavior | Cannot prove production semantics | Yes |
| Network failures/broker outages | Does not simulate real infrastructure | Yes |

A passing Test Binder test means the tested message flow met expectations in the in-memory test environment. It does not prove production Kafka/Rabbit configuration is valid.

## 16. When Do You Need to Test Against a Real Broker?

Add integration tests with a real broker or broker container when behavior depends on:

- Actual binder serialization/deserialization.
- Partition keys, partition counts, or ordering.
- Consumer groups and offset management.
- Retries, dead-letter topics/queues, and error handlers.
- Authentication, TLS, and ACLs.
- Transactions or delivery guarantees.
- Topic/queue provisioning.
- Network timeouts and reconnects.

Testcontainers or dedicated integration environments can start Kafka/RabbitMQ in CI. Since this is heavier, it typically runs in a separate stage rather than replacing all fast Test Binder unit/integration tests.

### Layered Strategy

~~~mermaid
flowchart TD
    A["Unit tests: domain logic"] --> B["Test Binder: binding + message flow"]
    B --> C["SCC provider contract verification"]
    C --> D["Broker integration tests"]
    D --> E["Deploy/release gates"]
~~~

Layers complement one another:

- Unit tests verify business rules.
- Test Binder tests verify in-memory message flows.
- SCC provider tests verify behavior against contracts.
- Broker integration tests verify transport semantics.

Not every test needs to run against a real broker. Select test layers according to the risks and behaviors to protect.

## 17. Configuring a Dedicated Test Profile

A test profile can hold the binding properties the application needs:

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands-test
          content-type: application/json
        inventoryEvents-out-0:
          destination: inventory-events-test
          content-type: application/json
~~~

Dedicated test destinations distinguish runs from other environments when test infrastructure requires concrete resource names. With the in-memory Test Binder, `destination` remains a logical name used by the binding; it does not mean a real Kafka topic is created.

Never copy production broker credentials into a test profile. Test Binder needs no Kafka/Rabbit credentials to run in memory.

## 18. Test Binder with Messages Containing Headers

A consumer test can send a Spring `Message`:

~~~java
Message<byte[]> command = MessageBuilder
    .withPayload("""
        {"sku":"SKU-42","quantity":2}
        """.getBytes(StandardCharsets.UTF_8))
    .setHeader(MessageHeaders.CONTENT_TYPE, MimeTypeUtils.APPLICATION_JSON)
    .setHeader("correlationId", "corr-1009")
    .build();

input.send(command, "reserveInventory-in-0");
~~~

The snippet shows:

- Payload is JSON bytes.
- `contentType` drives format conversion.
- `correlationId` is an application header.
- `InputDestination` sends into the input binding.

If a test sends a plain string when the consumer expects a JSON object, conversion may fail or yield a different payload type. Test the exact format the real producer sends.

## 19. Testing Output with Multiple Messages

One operation can emit multiple events. Tests must receive the right number of messages without dropping any:

~~~java
Message<byte[]> first =
    output.receive(1000, "inventoryEvents-out-0");
Message<byte[]> second =
    output.receive(1000, "inventoryEvents-out-0");

assertThat(first).isNotNull();
assertThat(second).isNotNull();
~~~

This is an illustrative skeleton. If event ordering is committed behavior, assert order explicitly. If order is not guaranteed, match by event identifiers or expected sets instead of assuming receive order.

Do not call `receive` excessively without checking for null; each call can block until timeout and slow the suite down. If the contract expects only one event, receive one event and confirm no unintended extra events arrive using an appropriately bounded check.

## 20. Consumer Groups and Test Isolation

Consumer groups dictate how multiple consumer instances share messages on a broker. Test Binder does not fully replicate Kafka/Rabbit group semantics.

In application config, a group can be declared:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands
          group: inventory-service
~~~

For Test Binder, verify whether and how the `group` property is applied in your test binder version. Never use a passing Test Binder test as proof that production consumer groups are configured properly.

With broker integration tests, verify:

- The group ID is right.
- Two consumers in the same group achieve intended load sharing.
- Consumers in different groups receive separate copies per broker semantics.
- Offsets/acknowledgements commit properly.

## 21. Testing Errors and Retries

A consumer may throw an exception while processing a message. Test Binder can help verify some application-level error handling paths, though real retries and DLQs depend on the binder and broker.

Example:

~~~java
@Bean
Consumer<InventoryReservationRequested> reserveInventory(
        InventoryApplicationService service
) {
    return request -> service.reserve(
        request.sku(),
        request.quantity()
    );
}
~~~

If the service throws an error:

- Tests can verify exceptions or error handlers inside the application context.
- Broker integration tests must verify retry policies, dead-letter routing, and acknowledgements.

Do not assume Test Binder creates DLQ topics/queues like Kafka/Rabbit binders. Check the behaviors supported by your specific binder version.

## 22. Diagnosing Common Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Cannot inject `InputDestination` | Missing Test Binder dependency/configuration | Check test scope, `@EnableTestBinder`, and version |
| Cannot inject `OutputDestination` | Auto-configuration inactive or wrong context | Check Test Binder setup |
| Input never reaches consumer | Wrong binding name or function unselected | Check `spring.cloud.function.definition` and `*-in-0` |
| Output not captured | Wrong output binding/destination or publisher never sent | Check `StreamBridge` binding name and `OutputDestination.receive` |
| Payload is bytes instead of object | Message converter / Content-Type | Decode with right format or configure converter |
| Missing JSON fields | Serializer/DTO mapping mismatch | Inspect payload before and after conversion |
| Header vanished | Header not propagated or filtered by converter | Check message headers and binder behavior |
| Test timeout | Message not sent, wrong binding, or async handling | Check producer, consumer, timeout, and destination |
| Message from earlier test | Shared context/channel, test did not drain | Isolate destination and receive all messages |
| SCC generated test timeout | SCC verifier not wired to Test Binder or wrong `sentTo` | Check adapter/version and destination |
| Test Binder passes, Kafka fails | Differences in binder/broker semantics | Add broker integration tests |
| Passes in IDE, fails in CI | Different dependencies/BOM or classpath | Compare dependency management and test profiles |
| Port/destination conflict | Multiple tests sharing an external resource | Use isolated contexts/containers/destinations |

### Investigation Steps

1. Verify the exact Spring Cloud BOM and Spring Cloud Stream version.
2. Confirm `spring-cloud-stream-test-binder` is on the test classpath.
3. Confirm Test Binder is enabled in the test context.
4. Check binding names generated from function definitions.
5. Check destination mappings.
6. Check payload types, content types, and headers.
7. If using SCC, check the message verifier adapter separately.
8. If failures happen only against a real broker, investigate binder/broker semantics instead of blindly tweaking Test Binder tests.

## 23. Integrating with Spring Cloud Contract Provider Tests

A provider message contract can use:

~~~groovy
Contract.make {
    description "Publishes InventoryReserved after reservation"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Provider base class:

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryContractBase {

    @Autowired
    ReservationService reservationService;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void prepare() {
        fixture.reset();
        fixture.createSku("SKU-42", 5);
    }

    public void publishInventoryReserved() {
        reservationService.reserve("SKU-42", 2);
    }
}
~~~

For generated SCC tests to run with Spring Cloud Stream, the message verifier must connect to the right messaging test infrastructure. If using Test Binder, ensure the compatible adapter is present and Test Binder is enabled in the same test context. `@AutoConfigureMessageVerifier` is not the annotation that enables Test Binder; conversely, `@EnableTestBinder` does not generate contract verification tests.

A practical strategy is:

1. Write application-level Test Binder tests using `InputDestination`/`OutputDestination`.
2. Write SCC contracts and generated provider tests via the supported message verifier adapter.
3. Run broker integration tests for semantics that in-memory binders do not simulate.

If your release train does not provide direct integration as desired, do not force APIs from different layers into one test. Keep Test Binder tests standalone and use the verifier mechanism supported by that SCC version's docs.

## 24. CI/CD Integration

A message testing pipeline can be split into stages:

~~~mermaid
flowchart TD
    A["Checkout Spring application + contracts"] --> B["Unit tests"]
    B --> C["Test Binder message-flow tests"]
    C --> D["SCC generated provider contract tests"]
    D --> E{"Contract tests pass?"}
    E -->|No| F["Fail build and retain reports"]
    E -->|Yes| G["Broker integration tests when needed"]
    G --> H{"Transport checks pass?"}
    H -->|No| F
    H -->|Yes| I["Package/publish stubs or application artifact"]
    I --> J["Consumer CI uses pinned artifact version"]
~~~

Record:

- Spring Boot and Spring Cloud release train versions.
- Spring Cloud Stream and Test Binder versions.
- SCC plugin/verifier versions.
- Test binder profile/configuration.
- Generated provider test reports.
- Message payload/header mismatches if any.
- Broker integration test reports.
- Provider commit and published artifact version.

Do not treat green Test Binder tests as sufficient for production deployment if the system relies on untested Kafka/Rabbit features.

## 25. Distinguishing Test Binder, Stub Runner, and Pact Mock Server

These three tools serve different purposes:

| Tool | What does it simulate? | Where is it typically used? |
|---|---|---|
| Spring Cloud Stream Test Binder | Message bindings/channels inside a Spring app | Testing producer/consumer message flows |
| Spring Cloud Contract Stub Runner | HTTP stubs generated from SCC contracts (and supported workflows) | Consumer tests using provider stubs |
| Pact mock server | HTTP interactions or message expectations per Pact consumer SDK | Consumer-driven contract tests |

Do not use Test Binder in place of WireMock HTTP stubs when consumers call a REST API. Do not use Stub Runner to simulate Kafka topics if the boundary is a message transport without the corresponding workflow configured in your project. Pick the tool matching the integration boundary.

## 26. Practice Exercise: Testing Command and Event

**Context:** `inventory-service` is a Spring Boot provider:

- Receives `InventoryReservationRequested` from binding `reserveInventory-in-0`.
- Updates stock.
- Emits `InventoryReserved` via binding `inventoryEvents-out-0`.

### Requirements

1. Add the Test Binder dependency in test scope.
2. Enable Test Binder in the Spring test context.
3. Send a command through `InputDestination`.
4. Verify repository/service state after consumer processing.
5. Receive output through `OutputDestination`.
6. Verify JSON payload and `correlationId`.
7. Explain how binding name differs from destination.
8. Write an SCC `outputMessage` contract for the event.
9. Explain why SCC `MessageVerifier` and Test Binder are two distinct layers.
10. List at least three behaviors that need testing against real Kafka/Rabbit.

### Reference Configuration

~~~yaml
spring:
  cloud:
    function:
      definition: reserveInventory
    stream:
      bindings:
        reserveInventory-in-0:
          destination: inventory-commands-test
          content-type: application/json
        inventoryEvents-out-0:
          destination: inventory-events-test
          content-type: application/json
~~~

### Reference Test Skeleton

~~~java
@SpringBootTest
@EnableTestBinder
class InventoryFlowTest {

    @Autowired
    InputDestination input;

    @Autowired
    OutputDestination output;

    @Test
    void receivesCommandAndPublishesEvent() {
        // 1. Prepare stock fixture.
        // 2. Send JSON command to reserveInventory-in-0.
        // 3. Receive event from inventoryEvents-out-0.
        // 4. Assert event type, SKU, quantity, and headers.
        // 5. Assert business state after processing.
    }
}
~~~

This is a skeleton for learners to complete according to their project's DTOs, repositories, and binder version. It does not replace generated SCC provider tests or broker integration tests.

## 27. Adoption Checklist

- [ ] Spring Boot, Spring Cloud release train, and Spring Cloud Stream versions are compatible.
- [ ] Test Binder dependency resides only in test scope.
- [ ] Test context enables Test Binder per the API version in use.
- [ ] Function definitions are declared properly.
- [ ] Binding names `*-in-0`/`*-out-0` are clearly identified.
- [ ] Destination mapping is not confused with binding name.
- [ ] Consumer tests use `InputDestination` to send the right message type.
- [ ] Producer tests use `OutputDestination` to receive from the right output binding.
- [ ] `StreamBridge` sends to configured bindings/destinations.
- [ ] Content type and serialization are tested.
- [ ] Payloads and key application headers are asserted.
- [ ] Fixtures/database state reset cleanly and stale messages do not leak across tests.
- [ ] Async handling has reasonable timeouts/synchronization.
- [ ] SCC `MessageVerifier` adapter is configured separately when running generated contracts.
- [ ] `@AutoConfigureMessageVerifier` is not confused with `@EnableTestBinder`.
- [ ] Test Binder is not assumed to fully simulate Kafka/Rabbit.
- [ ] Broker integration tests cover auth, partitions/groups, retry/DLQ, and delivery semantics when needed.
- [ ] CI records dependency versions and test reports.
- [ ] Stub/application artifacts are published only after passing proper verification gates.

## 28. Summary

**Spring Cloud Stream integration and the Test Binder mechanism** allow testing message flows in Spring applications without running a real broker for every test. Spring Cloud Stream provides the binding and binder abstractions; Test Binder provides in-memory channels; `InputDestination` feeds messages into input bindings; and `OutputDestination` captures messages from output bindings. Both `StreamBridge` and the function-based programming model can be tested through this mechanism when bindings are properly configured.

In contract testing, distinguish Test Binder from Spring Cloud Contract's message verifier. Test Binder handles in-memory message infrastructure, while the SCC DSL, generated tests, and `MessageVerifier` describe, trigger, and verify contracts. The two layers work together only when the integration adapter and versions are compatible; `@EnableTestBinder` does not replace `@AutoConfigureMessageVerifier`.

Test Binder is well suited for bindings, conversion, and basic application message flows, but does not prove production brokers are configured properly for partitions, consumer groups, security, retries, DLQs, transactions, or delivery guarantees. Combining Test Binder tests, SCC provider verification, and risk-based broker integration tests gives Java/Spring teams evidence-backed control over message contracts and stable CI/CD pipelines.
