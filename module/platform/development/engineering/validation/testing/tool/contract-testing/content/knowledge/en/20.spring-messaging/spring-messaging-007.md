# Integrating Spring Integration Based on Application Needs

## 1. What Kind of Problems Does Spring Integration Solve?

A Spring application may need to ingest data from HTTP, files, message brokers, or legacy systems; then validate, transform, route, invoke business logic, and emit results elsewhere. If the entire flow is written as one giant method, code becomes tightly coupled to input protocols, processing logic, and output delivery. Adding a new data source or processing step forces teams to touch multiple components at once.

**Spring Integration** is the integration framework in the Spring ecosystem, providing components and Enterprise Integration Patterns (EIP) to build step-by-step message flows. Messages carry payloads and headers; channels link endpoints; adapters connect external systems; gateways expose request/reply calls; and routers, filters, transformers, splitters, and aggregators separate responsibilities inside the flow.

In module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, the primary focus remains contract testing for Java/Spring applications using Pact, Pact Broker, and Spring Cloud Contract. Spring Integration adds a common messaging context: contracts at the message boundary may pass through multiple internal steps before a service emits a reply or event. Testing must pinpoint the true external boundary and avoid mistaking an internal test channel for evidence of broker/consumer compatibility.

Running example:

- `checkout-service` receives a `ReserveStock` command.
- The flow validates data, transforms it into an internal command, and calls `ReservationService`.
- The outcome is transformed into `ReserveStockResult`.
- The reply is sent to a result channel; in real environments, an adapter/gateway can deliver the reply to a broker or calling system.

After this lesson, you will be able to:

1. Recognize when Spring Integration adds value and when a simple function/service suffices.
2. Distinguish `Message`, `MessageChannel`, endpoint, adapter, and gateway.
3. Choose the right EIP: filter, transformer, router, splitter, aggregator, service activator.
4. Build flows with the Java DSL and wire them to a Spring application.
5. Test flows with channel tests without depending on a real broker.
6. Identify contracts to protect at input/output boundaries and connect them to SCC/Pact.
7. Isolate state, handle errors, retries, idempotency, and observe flows in CI/CD.

## 2. Choosing the Right Tool: Spring Messaging, Spring Integration, or Spring Cloud Stream?

These three frequently appear together but serve different roles:

| Component | Primary role | When to use? |
|---|---|---|
| Spring Messaging | Core abstraction for `Message`, headers, `MessageChannel`, and handlers | When the application needs to represent and pass messages |
| Spring Integration | EIP framework with channels, endpoints, adapters, gateways, and DSL | When chaining multiple steps, protocols, or systems into a flow |
| Spring Cloud Stream | Abstraction for event-driven apps connecting brokers via binders | When services publish/consume messages with Kafka, RabbitMQ, or another binder |

Spring Integration can connect to brokers via channel adapters and can also work alongside Spring Cloud Stream. Do not add both simply because an application uses messages.

A practical rule of thumb:

- A simple handler receiving a message, calling a service, and returning a reply: a Spring Cloud Stream function or direct listener can suffice.
- A flow requiring payload transformation, filtering, routing, combining multiple sources, and calling multiple adapters: Spring Integration is often a good fit.
- A service simply emitting events via a binder: Spring Cloud Stream can be enough.
- An application integrating multiple protocols such as files, HTTP, mail, brokers, and legacy systems: Spring Integration helps organize adapters and flows.

**Do not choose a framework by feature count.** Choose based on the number of integration boundaries, routing/transformation complexity, observability needs, and actual operational requirements.

## 3. Messages Consist of Payload and Headers

In Spring Messaging, a message is a unit of data holding a payload and metadata:

```java
Message<ReserveStock> message = MessageBuilder
        .withPayload(new ReserveStock(
                "req-204", "order-42", "sku-42", 2))
        .setHeader("correlationId", "corr-204")
        .setHeader("schemaVersion", "1")
        .build();
```

Payloads typically hold business data; headers carry transport or control metadata:

| Component | Example | Meaning |
|---|---|---|
| Payload | `ReserveStock` | Command contents to process |
| `contentType` | `application/json` | Payload conversion guidance |
| `correlationId` | `corr-204` | Pairs request with reply |
| `messageId` | UUID | Identifies a specific message |
| `schemaVersion` | `1` | Schema version if standardized by the system |
| `replyChannel` | Channel object | Where replies go in internal flows |
| `errorChannel` | Channel object/name | Where errors route per configuration |

Headers are not a dumping ground for arbitrary business fields. For instance, `quantity` belongs in the payload; `correlationId` belongs in metadata. If consumers depend on a header, treat that header as part of the message contract and verify it just like the payload.

### Immutable Messages and Header Propagation

Spring messages are designed as immutable structures. To change a payload or header, construct a new message via builders/transformers. An endpoint may preserve certain headers from an inbound message when emitting a reply, yet you should never assume every header automatically survives every adapter or protocol boundary.

Explicitly decide:

- Which headers must stay intact, such as correlation IDs.
- Which headers are framework-generated and should not be relied upon by consumers.
- Which headers map to broker properties or HTTP headers.
- Which headers must be stripped because they contain internal or sensitive data.

## 4. MessageChannel: Connecting Processing Steps

Channels decouple senders from receivers. A sender sends a message to a channel; an endpoint receives the message from the channel and does work. Neither side needs to know the concrete class of the other.

Commonly used channels:

| Channel | Characteristics | Suitable use cases |
|---|---|---|
| `DirectChannel` | Invokes handler synchronously on the sending thread | Simple flows needing immediate execution |
| `QueueChannel` | Buffers messages in an internal queue; receiver polls | Decoupling send and receive timing in-process |
| `PublishSubscribeChannel` | Broadcasts messages to multiple subscribers | Multiple branches needing the same event |
| `ExecutorChannel` | Dispatches processing via an executor | Separating threads for controlled async execution |

Channel names do not have to match broker destinations. A channel may exist solely inside the application context; an adapter is what bridges that channel to an external queue, topic, or filesystem.

Example diagram:

```mermaid
flowchart LR
    A[Inbound adapter] --> B[ordersIn]
    B --> C[Validate]
    C --> D[Transform]
    D --> E[Route]
    E --> F[Reservation service]
    F --> G[reservationResults]
    G --> H[Outbound adapter]
```

In internal tests, adapters can be replaced with test channels. In contract tests, verify payloads and headers at the exact boundary visible to consumers or external systems.

## 5. Endpoints and Enterprise Integration Patterns

Spring Integration offers many endpoints, each addressing one responsibility:

| Pattern/endpoint | Function | Example usage |
|---|---|---|
| Channel adapter | Connects external sources/targets to a message channel | Reading files, receiving broker messages, sending emails |
| Messaging gateway | Provides a Java-typed interface to a message flow | Calling a request/reply flow |
| Service activator | Invokes a business service or method | Reserving stock, charging payments |
| Transformer | Converts payloads/formats | CSV row into a command |
| Filter | Lets only qualifying messages continue | Dropping messages missing an ID |
| Router | Selects target channel based on content/headers | Choosing cold-chain vs. standard branch |
| Splitter | Splits one message into multiple messages | One order into line items |
| Aggregator | Combines multiple messages into one result | Gathering checks across multiple items |
| Bridge | Connects two channels or forwards messages | Modularizing flows |
| Enricher | Adds header/payload metadata | Adding tenant or correlation context |
| Resequencer | Reorders messages by sequence | Handling parts arriving out of order |

Do not force every pattern into a single flow. Use a pattern only when clearly needed; unnecessary routers or aggregators make flows harder to trace and test.

### Examples of Selecting Patterns by Requirement

- Only converting JSON format into a Java command: transformer.
- Rejecting messages missing `requestId`: filter or validation handler.
- Selecting processing service by `warehouseId`: router.
- One order containing multiple items processed independently: splitter.
- Emitting a reply only after all warehouse results arrive: aggregator.
- Letting Java code invoke a flow and get a synchronous result: gateway.
- Ingesting data from a broker/topic: inbound channel adapter or binder.

## 6. Building an IntegrationFlow with the Java DSL

Suppose a flow receives `ReserveStock`, calls a service, and emits `ReserveStockResult`. Channels can be declared:

```java
package com.example.checkout;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;

@Configuration
public class ReservationChannels {
    @Bean
    MessageChannel reserveRequests() {
        return new DirectChannel();
    }

    @Bean
    PollableChannel reservationResults() {
        return new QueueChannel();
    }
}
```

Flow definition:

```java
package com.example.checkout;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;

@Configuration
public class ReservationFlowConfiguration {

    @Bean
    IntegrationFlow reservationFlow(ReservationService service) {
        return IntegrationFlow
                .from("reserveRequests")
                .transform(ReserveStock.class, service::reserve)
                .channel("reservationResults")
                .get();
    }
}
```

Here:

1. `from("reserveRequests")` starts the flow from the input channel.
2. `transform` invokes the service and converts the command into a result payload.
3. `channel("reservationResults")` sends the processed message to the output channel.
4. `get()` completes the flow declaration.

The example assumes `ReserveStock` and `ReservationResult` classes exist and `ReservationService.reserve` returns `ReservationResult`. Java DSL overloads can vary slightly across Spring Integration versions; use the API matching your chosen dependency.

### Separating Business Logic from Flow Orchestration

```java
@Service
public class ReservationService {

    public ReservationResult reserve(ReserveStock command) {
        if (command.quantity() <= 0) {
            return new ReservationResult(
                    command.requestId(),
                    false,
                    "INVALID_QUANTITY");
        }

        boolean available =
                "sku-42".equals(command.productId())
                && command.quantity() <= 5;

        return new ReservationResult(
                command.requestId(),
                available,
                available ? null : "INSUFFICIENT_STOCK");
    }
}
```

The flow orchestrates messages; the service executes business logic. Separating the two keeps service unit tests independent and lets flow integration tests focus on mappings, channels, headers, and endpoint order.

## 7. Adding Validation, Filters, and Transformers as Needed

Do not let messages missing required fields travel deep into business services. A flow can validate upfront:

```java
@Bean
IntegrationFlow validatedReservationFlow(
        ReservationService service,
        MessageChannel reservationResults) {

    return IntegrationFlow.from("reserveRequests")
            .<ReserveStock>filter(
                    command -> command.requestId() != null
                            && !command.requestId().isBlank()
                            && command.quantity() > 0)
            .transform(ReserveStock.class, service::reserve)
            .channel(reservationResults)
            .get();
}
```

The example above demonstrates a filter dropping invalid messages; filtering without a discard channel or error response makes dropped messages hard to observe. In real applications, pick one explicit behavior:

- Reject and route to an error flow.
- Emit a validation failure reply.
- Send to a quarantine/dead-letter destination.
- Record metrics/logs containing the correlation ID and rejection reason.

### Transformers

Transformers convert data representations without holding full business logic. For example, converting a transport payload into an internal command:

```java
public record ReserveStockMessage(
        String requestId,
        String orderId,
        String productId,
        Integer quantity) {}

public record ReserveStock(
        String requestId,
        String orderId,
        String productId,
        int quantity) {}
```

The transformer can check nulls/formats and build the typed command. If conversion fails, decide whether it routes to an error channel or becomes a validation reply.

## 8. Router: Branching Based on Data or Headers

An application may process stock by region or product category:

```java
@Bean
IntegrationFlow reservationRouter() {
    return IntegrationFlow.from("reserveRequests")
            .<ReserveStock, String>route(
                    command -> command.warehouseId(),
                    mapping -> mapping
                            .channelMapping("north", "northWarehouse")
                            .channelMapping("south", "southWarehouse")
                            .defaultOutputChannel("unknownWarehouse"))
            .get();
}
```

This is a conceptual example of routing by warehouse. In a real flow, each channel has its handler/service and the default branch must carry clear semantics. If the warehouse is unrecognized, never drop the message silently.

Contract tests should protect routing at the level consumers observe:

- Commands with valid warehouse IDs are handled by the expected branch.
- Replies preserve request/correlation IDs.
- Invalid warehouses return rejections or enter the published error route.

Do not expose internal channel names like `northWarehouse` in consumer contracts. Channels are implementation details unless they are public destinations.

## 9. Splitter and Aggregator When One Request Has Multiple Parts

Suppose an order has multiple line items, each checked independently. A splitter emits child messages:

```java
@Bean
IntegrationFlow splitOrderFlow() {
    return IntegrationFlow.from("ordersToSplit")
            .split(Order.class, Order::items)
            .channel("orderItems")
            .get();
}
```

Each child message needs enough metadata to know which order and position it belongs to. You can rely on splitter-provided sequence headers or dedicated business metadata depending on the pattern.

An aggregator waits for enough outcomes to build a combined response. Decide:

- Which correlation/sequence key groups messages.
- What release condition marks a group complete.
- Timeout behavior when a part is missing.
- How duplicate messages are handled.
- Whether to return partial results on timeout or reject the whole group.
- How group state is cleaned up to avoid memory leaks.

These are business and operational decisions, not mere endpoint settings. Contracts should describe the aggregated output consumers see; integration tests must verify ordering, timeouts, and duplicates when those factors matter.

## 10. Gateway: Invoking a Flow Like a Java API

A messaging gateway lets Java code invoke a flow through an interface rather than coupling directly to channels:

```java
@MessagingGateway
public interface ReservationGateway {
    @Gateway(
        requestChannel = "reserveRequests",
        replyChannel = "reservationResults")
    ReservationResult reserve(ReserveStock command);
}
```

Callers can invoke:

```java
ReservationResult result = reservationGateway.reserve(command);
```

Gateways fit synchronous request/reply at Java code boundaries. However, if actual execution runs asynchronously over a broker, callers should not assume the method call can wait forever for a reply. Clear timeouts, correlation, retry policies, and error semantics are required.

If a gateway is exposed to other services over HTTP or a message broker, place the contract at the external protocol. A Java interface is not a wire contract.

## 11. Adapters Connecting External Systems

Adapters bridge internal channels and external systems. Spring Integration provides adapters for many protocols and technologies; applications should add only those required by real needs.

| Source/target | Adapter role | Example |
|---|---|---|
| Filesystem | Inbound reads files, outbound writes files | Ingesting CSV files from an input directory |
| HTTP | Inbound/outbound gateways or suitable adapters | Calling partner APIs |
| Mail | Receiving/sending emails | Receiving order notifications |
| Message broker | Inbound/outbound channel adapters | Reading commands from queues, emitting events |
| TCP/UDP | Socket protocol connectivity | Integrating hardware or legacy systems |
| Database | Polling/adapters per use case | Reading changes or writing records via integration flows |

For example, a file flow often comprises: inbound file adapter → filename extension filter → read contents → CSV-to-command transformer → service activator → outbound adapter saving results. External file/API contracts should specify encoding, schema, column names, and error semantics—not just test Java objects after parsing.

### How Do Inbound and Outbound Adapters Differ?

- Inbound adapters convert data from an external system into Spring `Message`s for the flow to process.
- Outbound adapters take messages from a channel and send data outward.
- Gateways typically handle request/reply or two-way interactions; unidirectional adapters do not necessarily return synchronous results.

When using real broker adapters, contracts must specify the destination/topic/queue and payload/headers exchanged by producer and consumer. An internal channel test does not prove broker bindings, ACLs, or routing keys are right.

## 12. Error Channels and Error Handling in Flows

Message flows can fail at many points:

- Deserializing the inbound payload.
- Validation or transformation.
- Service activator calling a database/API.
- Router finding no matching branch.
- Outbound adapter failing to send a message.
- Aggregator timing out due to missing messages.

Do not collapse every error into a success response with a null payload. Distinguish:

| Error type | Example | Typically appropriate handling |
|---|---|---|
| Data error | Negative quantity, missing field | Validation failure/rejection or error reply |
| Business error | Insufficient stock | Business reply carrying a reason code |
| Transient error | Temporary DB/broker disconnect | Bounded retry with backoff |
| Unprocessable error | Incompatible schema | Quarantine/dead-letter and alert |
| Programming error | Unexpected null, broken invariant | Fail fast, log/trace, and fix code |

Spring Integration includes error channels and error-message handling. In synchronous flows, exceptions can propagate back to callers; in asynchronous flows, error messages can route to configured error channels. Exact behavior depends on endpoints, pollers, executors, and adapters.

### Error Routing Example

A flow can route errors to a dedicated channel for observation:

```java
@Bean
MessageChannel integrationErrors() {
    return new DirectChannel();
}

@Bean
IntegrationFlow errorLoggingFlow() {
    return IntegrationFlow.from("integrationErrors")
            .handle(ErrorMessage.class, (message, headers) -> {
                Throwable cause = message.getPayload().getCause();
                // Log with correlationId; never log secrets or sensitive payloads.
                return null;
            })
            .get();
}
```

This illustrates an error flow; to receive errors from a specific endpoint, configure `errorChannel` on that endpoint, poller, or adapter. Declaring a bean named `integrationErrors` alone does not automatically route every application error to it.

### Do Not Let Logs Replace an Error Contract

If consumers expect a rejection reply, the contract must describe that reply's payload, status, and headers. Logging an exception on the provider is not a response consumers can act upon. Conversely, transport failures should not always be converted into business replies.

## 13. Pollers, Concurrency, and Back-Pressure

Some sources do not push event-driven messages and must be polled, such as file directories or databases. Pollers control frequency and processing bounds:

```java
@Bean
IntegrationFlow inboundFiles() {
    return IntegrationFlow
            .from(Files.inboundAdapter(new File("data/in"))
                            .patternFilter("*.csv"),
                    endpoint -> endpoint.poller(
                            Pollers.fixedDelay(1000)
                                    .maxMessagesPerPoll(10)))
            .channel("rawCsvFiles")
            .get();
}
```

This example uses Spring Integration file support; dependencies, APIs, and how processed files are marked must match your project version. Never use a local directory in production if multiple instances poll the same location without safe locking/claiming.

Concurrency increases throughput but can alter processing order. If two messages update the same order, proper idempotency or business locking is required. Back-pressure and poll limits help avoid reading faster than downstream handlers can process.

Operational parameters to decide:

- Poll interval and max messages per poll.
- Executor/thread pool size.
- Queue/channel capacity.
- Timeouts for gateways/remote calls.
- Retry/backoff and retry limits.
- Retention duration for messages inside aggregators.
- Behavior when downstream slows down or stops.

These parameters affect when and how many times messages get processed. Contract schemas still need stability, while integration/operational tests must also check retry, ordering, and timeout semantics if consumers depend on them.

## 14. Testing Spring Integration Flows Through Channels

Flow tests should send messages through the input channel and receive messages from the output channel. This verifies wiring, transformers/handlers, and header propagation within the application context.

Example:

```java
@SpringBootTest
class ReservationFlowTest {

    @Autowired
    MessageChannel reserveRequests;

    @Autowired
    PollableChannel reservationResults;

    @Test
    void transformsCommandAndPublishesResult() {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        Message<ReserveStock> input = MessageBuilder
                .withPayload(command)
                .setHeader("correlationId", "corr-204")
                .build();

        assertThat(reserveRequests.send(input)).isTrue();

        Message<?> output = reservationResults.receive(1000);

        assertThat(output).isNotNull();
        assertThat(output.getHeaders().get("correlationId"))
                .isEqualTo("corr-204");
        assertThat(output.getPayload())
                .isInstanceOf(ReservationResult.class);

        ReservationResult result =
                (ReservationResult) output.getPayload();
        assertThat(result.reserved()).isTrue();
    }
}
```

This assumes the flow and channel beans from earlier sections along with compatible Spring Integration Test/AssertJ dependencies. `DirectChannel` runs synchronously so messages typically process during `send`; `QueueChannel` buffers output for tests to poll. When using `ExecutorChannel` or async pollers, tests must await results with bounded timeouts and clear channels between runs.

### Testing the Negative Path

Send an invalid quantity or out-of-stock product:

```java
ReserveStock invalid = new ReserveStock(
        "req-invalid", "order-43", "sku-42", 0);

reserveRequests.send(MessageBuilder
        .withPayload(invalid)
        .setHeader("correlationId", "corr-invalid")
        .build());

Message<?> output = reservationResults.receive(1000);
assertThat(output).isNotNull();
```

Then check `reserved=false` and the exact reason code. Asserting merely "an output exists" is too weak: the output could be a wrong reply or an error message with the wrong schema.

### Cleaning State Between Tests

A `QueueChannel` can retain messages from an earlier test. Each test must consume all expected messages, drain/clear queues using supported APIs, and reset service fixtures. For parallel tests, use isolated contexts/channels or unique IDs so tests never read each other's messages.

## 15. Distinguishing Unit Tests, Flow Tests, Contract Tests, and Broker Integration Tests

A sound testing strategy divides responsibilities:

| Test type | Verifies | Does not automatically prove |
|---|---|---|
| Service unit test | Pure business rules | Channel wiring, adapters, broker |
| Spring Integration flow test | Channel, endpoint, transformer, router wiring, and internal headers | Real broker, network, ACLs |
| Contract test | Payload/headers/destination at published boundaries | All internal branches or broker failures |
| Adapter integration test | Mapping between messages and external protocols | Identical production cluster behavior |
| End-to-end test | Chain across multiple services and infrastructure | Rare failure modes or scalability |

Flow tests using internal channels run fast and reliably, yet never call them broker contract verification. Add integration tests with RabbitMQ/Kafka/Testcontainers when broker configuration, serialization, routing, acknowledgements, or consumer groups matter.

## 16. Placing Contracts at the Right Spring Integration Boundary

A flow has multiple internal channels:

```text
external queue
  -> inbound adapter
  -> rawCommands
  -> validation
  -> validCommands
  -> domain transformer
  -> reservationService
  -> reservationResults
  -> outbound adapter
  -> external reply destination
```

External consumers never see `rawCommands` or `validCommands`. They see the destination, payload, and headers on inbound/outbound queues. Therefore:

- Input contracts protect messages producers send to the destination the inbound adapter consumes.
- Output contracts protect messages downstream consumers read from the destination the outbound adapter emits to.
- Internal flow tests protect mapping, validation, and routing across internal channels.
- Adapter/broker tests verify serialization and transport behavior.

If a contract is written against an internal channel and treated as a public commitment, the team inadvertently locks implementation details. You can rename an internal channel without breaking consumers; conversely, changing a public header while keeping internal channel names identical can still break consumers.

### Spring Cloud Contract

SCC can describe message inputs/outputs and generate verification/stubs depending on the integration module. With Spring Integration, pick the right message verifier and configure test targets so generated tests trigger the flow and capture output from the right channel/destination. DSL, plugin, binder, and integration module versions must be compatible.

Do not assume an HTTP contract test automatically verifies every message adapter. If a flow relies on a file inbound adapter, broker channel, or poller, tests must exercise the real adapter or isolate it using appropriate test channels.

### Pact

Pact supports asynchronous message contracts where consumers describe the messages they need to receive and providers verify messages created by producer logic. Pact Broker stores contracts and verification records per participant/version. An internal Spring Integration test does not automatically count as Pact verification; you need Pact interactions, provider message verification, and proper result publishing.

## 17. Versioning and Message Schema Compatibility

Messages can sit in a broker longer than a single deployment. New consumers can read older messages left in queues; old providers can emit messages to newer consumers. Compatibility must therefore be evaluated from both reader and writer directions.

| Schema change | Common risk | Safe path |
|---|---|---|
| Adding optional field | Old readers may ignore or reject unknown fields | Check unknown-field policy and older consumers |
| Adding required field | Old messages lack the field | Supply defaults/migration or version schema |
| Renaming field | Old readers miss the key | Keep old field during migration window |
| Changing number to string | Deserializers may fail or coerce differently | Add a new field or new contract |
| Deleting field | Old consumers lose data | Delete only after consumers retire |
| Changing enum values | Strict consumers may reject | Define unknown-value/fallback handling |
| Changing routing header | Adapters/consumers miss messages | Version destination/header or migrate in lockstep |

Expand–Migrate–Contract strategy:

1. Expand: producer emits new fields/metadata while keeping the old form.
2. Migrate: consumers update gradually and test against both old and new messages.
3. Contract: remove old fields once no consumer or backlog depends on them.

A schema version header helps when multiple versions genuinely coexist, but do not add version headers merely for decoration. Define a policy: which versions consumers support, which version producers emit, and where unrecognized versions route.

## 18. Observing Flows and Operational Handling

An integration flow needs traceability from input to output:

- Correlation ID or trace context.
- Message ID and schema version.
- Flow/endpoint name and destination.
- Time spent queued, processing duration, and retry count.
- Counts of accepted, rejected, filtered, and dead-lettered messages.
- Error channel activity and outbound send status.

Logging full payloads can expose sensitive information. Usually log only approved metadata, error codes, and correlation IDs. When debugging payloads, use redaction in test environments.

### Useful Metrics

| Metric | Question answered |
|---|---|
| Messages received | Is the flow receiving inputs? |
| Messages processed | Are handlers completing? |
| Messages filtered/rejected | How many messages are invalid? |
| Processing duration | Which step is slow? |
| Queue depth/lag | Is downstream falling behind? |
| Retry count | Are transient errors repeating? |
| Dead-letter count | Which messages failed permanently? |
| Reply latency | How long do consumers wait for replies? |

Keep metric label cardinality bounded. Never put request IDs or message IDs into metric labels because they blow up cardinality; those IDs belong in logs and traces.

## 19. CI/CD: Checking Flows and Contracts Before Release

A pipeline can be organized as:

```text
Commit
  -> compile and unit tests
  -> Spring Integration flow tests (channels, routing, headers)
  -> input/output contract verification
  -> adapter/broker integration tests where required
  -> package immutable application artifact
  -> publish contract/stub/verification evidence
  -> compatibility check for active consumers
  -> deploy
```

Gates should ensure:

| Gate | Evidence |
|---|---|
| Flow wiring | Messages travel through the right channels/endpoints |
| Payload conversion | JSON/schemas convert properly |
| Header propagation | Correlation and required metadata are preserved |
| Error path | Validation, business, and system failures are distinguished |
| Idempotency | Duplicates cause no unintended side effects |
| Contract | Input/output schemas and destinations satisfy consumers |
| Adapter | Routing/ack/serialization match broker/protocol where needed |
| Version identity | Contracts/tests/stubs tie to immutable application builds |
| Consumer compatibility | Active consumer versions hold passing verification |

If using Pact Broker, consumers publish Pacts, providers publish verification results, and release pipelines can run `can-i-deploy` for the exact participant/version/environment. If using SCC, generated tests/stubs must be built and published per version. **Green Spring Integration channel tests do not automatically become Pact Broker verification results.**

Never deploy an artifact rebuilt from different source than the verified version. Record artifact digests alongside application versions so release gates and deployments reference the exact tested artifact.

## 20. Common Errors When Integrating Spring Integration

| Symptom | Possible cause | Resolution |
|---|---|---|
| Message sent successfully but no output | Flow channels unwired or endpoint inactive | Check `IntegrationFlow` bean and channel names |
| Message processed twice | Broker redelivery, retries, or non-idempotent handler | Use request/message ID and persist deduplication outcome |
| Reply drops correlation ID | Transformer/adapter fails to propagate header | Standardize header mapping and assert output |
| Flow test green but broker receives nothing | Only internal channels tested | Add adapter/broker integration tests |
| Router silently drops messages | Missing default route/discard handling | Add default/error channel and metrics |
| Aggregator holds groups forever | Missing completion condition/timeout | Configure timeout, expiry, and cleanup |
| Flaky tests (green/red) | Shared queues/fixtures or async execution | Isolated state, bounded timeouts, drain channels |
| Poller reads files repeatedly | Files not moved/claimed/marked | Define file lifecycle and duplicate prevention |
| Error channel receives no errors | Endpoint lacks `errorChannel` configuration | Check specific poller/adapter/endpoint |
| Payload wrong type | Content type/converter/schema mismatch | Check raw payload and conversion settings |
| Consumer cannot read older messages | Breaking schema change | Version and roll out via Expand–Migrate–Contract |
| Flow overly complex | Too many patterns in one pipeline | Split flows along boundaries and keep only needed patterns |

## 21. Practice Exercise: Picking Just Enough Patterns and Testing Message Boundaries

Build a small flow for `checkout-service`:

1. Create `ReserveStock` and `ReservationResult`.
2. Create a `DirectChannel` for input and a `QueueChannel` for output.
3. Use the Java DSL to receive messages, invoke `ReservationService`, and forward outcomes to the output channel.
4. Propagate `correlationId` from input to output.
5. Write a flow test sending a message to the input channel and receiving a reply from the output channel.
6. Add a filter for invalid quantities; decide explicitly between rejecting and emitting a validation reply.
7. Add a router by `warehouseId` if the business domain genuinely supports multiple warehouses.
8. If an order has multiple items, try a splitter and aggregator with clear completion conditions/timeouts.
9. Write input/output contracts at public boundaries; avoid exposing internal channel names if consumers do not see them.
10. Deliberately alter a field/header to prove contract/flow tests catch mismatches.
11. Add integration tests with the real broker/binder if routing, acknowledgements, or serialization are required.
12. Attach test reports and artifacts to the application version; check consumer compatibility before release.

### Results Log

| Scenario | Expected outcome | Suitable test |
|---|---|---|
| Valid command | Reply `reserved=true` with correlation preserved | Flow test + output contract |
| Invalid quantity | Reject or validation reply per policy | Negative flow test |
| Missing warehouse | Default/error route triggered | Router test |
| Two items in one order | Aggregate all results or controlled timeout | Splitter/aggregator test |
| Repeated request ID | Does not create double side effects | Idempotency integration test |
| Broker unreachable | Retry/backoff/DLQ per policy | Broker integration test |
| Output field changed | Consumer contract verification fails | SCC/Pact contract test |

Do not record PASS solely because a service method returned the right object. Confirm the message passed through the channel/adapter under test and the output has the right payload/headers at the boundary.

## 22. Checklist and Self-Assessment Questions

- [ ] Clearly justify why Spring Integration is needed instead of a simple function.
- [ ] Message payload and headers are clearly separated.
- [ ] Internal channels are distinguished from public broker destinations.
- [ ] Each endpoint/pattern has a clear responsibility.
- [ ] Flow DSL orchestrates; services hold business logic.
- [ ] Default/error paths exist for invalid messages.
- [ ] Correlation ID is propagated and verified.
- [ ] Retries, ACKs, duplicates, and idempotency have policies.
- [ ] Channel tests are not mistaken for broker integration tests.
- [ ] Contracts protect the exact input/output boundaries consumers see.
- [ ] Fixtures, queues, and state are isolated between tests.
- [ ] CI/CD keeps contract versions, verification, and artifacts immutable.

Self-assessment questions:

1. How does Spring Integration's role differ from Spring Cloud Stream's?
2. When do you choose `DirectChannel`, `QueueChannel`, and `PublishSubscribeChannel`?
3. How does an adapter differ from a gateway?
4. Why should internal channels not be published as contracts if consumers cannot see them?
5. What risk arises when a filter drops messages without a discard/error route?
6. How does a correlation ID differ from a message ID and an idempotency key?
7. What can Test Binder/channel tests not prove about a real broker?
8. How do you keep contracts and generated verification linked to application versions?

**Core takeaway:** Spring Integration shines when an application must organize multi-step communication into a structured message flow. Pick channels, adapters, gateways, and EIPs based on real needs; keep business logic separate from orchestration; verify both payloads and headers; and place contracts at the external boundaries consumers actually observe. When flow tests, contract verification, and broker integration tests hold clear separate responsibilities, teams can refactor internal implementations while preserving cross-application compatibility.
