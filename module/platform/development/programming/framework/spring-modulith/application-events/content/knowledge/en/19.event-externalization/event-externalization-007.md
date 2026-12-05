# Internal Non-Externalized Events

A Spring Modulith application can use application events so modules exchange information without directly calling each other's implementations. Most events serve purely internal coordination within an application: updating projections, writing internal audit logs, performing follow-up calculations, or triggering another business step. These events do not need to become messages sent to Kafka, RabbitMQ, or an external system.

Keeping internal events within the application scope protects module boundaries, reduces the number of contracts to maintain, and prevents internal implementation details from accidentally becoming integration APIs. Spring Modulith supports externalization for selected events. Therefore, the design must clearly define which events are allowed to cross the process boundary and which events are consumed strictly inside the current application context.

## Objectives

After this lesson, you can:

- Distinguish internal application events from integration events published outside the application.
- Design non-externalized internal events and explicitly select events permitted for publication.
- Understand the roles of `@Externalized`, publishers, listeners, and externalization configuration.
- Prevent overly broad event selection rules from leaking data or internal details.
- Test both internal handling behavior and the absence of outbound messages.
- Monitor publications and govern contract changes when an event genuinely requires integration.

## 1. Distinguishing internal events and integration events

An application event is an object published within the Spring application context. Listeners in the same application can receive that event according to the configured listener mechanism. Calling `ApplicationEventPublisher.publishEvent(...)` by itself does not equate to sending a message over the network or publishing data to a message broker.

Externalization is the step that converts a selected event into a message deliverable to another system. That step requires an externalization mechanism and corresponding transport infrastructure. An internal event does not need to participate in that step.

| Characteristic | Internal event | External integration event |
|---|---|---|
| Scope of use | Modules within the same application | Other applications, services, or partners |
| Purpose | Coordinate internal processing and preserve module boundaries | Notify external consumers of a meaningful event |
| Contract | May reflect internal models and evolve with the application | Must be stable, with compatibility rules and version management |
| Data | May hold data for internal use cases | Contains only data permitted for sharing and needed by consumers |
| Transport | Spring application event mechanism | Externalization mechanism plus broker or transport adapter |
| Consumers | Listeners in the application context | Consumers in other processes or systems |

For example, in the orders module, `OrderPricingCalculated` may solely be used by the orders module to update the next processing step. Another event such as `OrderConfirmed` may carry sufficiently stable business meaning to notify shipping or analytics systems. Both events may arise in the same workflow yet have different scopes and contract requirements.

Do not treat every published event as an integration message. If every internal state change is emitted to a broker, modules inadvertently turn their implementation structure into an external contract. Consumers will end up depending on details never designed to endure long-term.

## 2. Keep events in the application context by default

An event that only needs to be handled inside the application can be a plain Java record. Do not attach externalization metadata to that event:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderPricingCalculated(
    UUID orderId,
    BigDecimal total,
    String currency
) {}
```

The business-owning module emits the event via `ApplicationEventPublisher`:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
class OrderPricingService {

    private final ApplicationEventPublisher events;

    OrderPricingService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void publishCalculatedPrice(
            UUID orderId, BigDecimal total, String currency) {
        events.publishEvent(
            new OrderPricingCalculated(orderId, total, currency)
        );
    }
}
```

Another module within the same application can listen to the event:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderSummaryListener {

    @ApplicationModuleListener
    void on(OrderPricingCalculated event) {
        // Update summary data within the application scope.
    }
}
```

`@ApplicationModuleListener` is a suitable choice when using Spring Modulith's module listener mechanism, including the post-commit and asynchronous processing semantics it provides per application configuration. Whether you choose a synchronous listener or a module listener, the event remains an internal application event unless an externalization mechanism selects it.

The key point is that an internal event does not need to implement a shared integration interface, does not need a topic name, and does not need a schema tailored for external consumers. Keep data types and names close to their business meaning within the application.

## 3. Selecting events allowed for externalization

Spring Modulith provides the `@Externalized` annotation to mark events for externalization in annotation-based externalization setups. For example, an integration event can be defined separately:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmed(
    UUID orderId,
    Instant occurredAt,
    int schemaVersion
) {}
```

The value `orders` is the target used by externalization configuration to route or identify the publishing destination. How the target maps to a concrete destination depends on the application's integration and transport configuration.

Place `@Externalized` intentionally on integration events. Internal events like `OrderPricingCalculated` above do not carry this annotation. When using annotation-based event selection, it is not marked as an event to externalize.

However, the annotation is no substitute for verifying configuration. An application can customize event selection criteria, mappings, or the externalization pipeline. If configuration selects all events by package, superclass, or an overly broad predicate, an internal event can still enter the pipeline despite lacking the annotation. Therefore, inspect both event metadata and the actual selection conditions.

### Using an allowlist for the external boundary

A controllable governance practice is maintaining a list of approved integration events. The illustration below is a design-level policy, not a Spring Modulith API:

```java
Set<Class<?>> externalEventTypes = Set.of(
    OrderConfirmed.class,
    ShipmentDispatched.class,
    InvoiceIssued.class
);
```

When reviewing externalization configuration, cross-check selected event types against this allowlist. If the application uses `@Externalized`, the allowlist should match the events that are annotated and approved. If custom predicates or mappings are used, the selection criteria must express that same policy.

Do not use an entire domain package as an externalization filter if that package also contains internal events. Do not select every published object simply to reduce configuration. Explicit event type selection ensures internal changes do not automatically become integration contract changes.

## 4. Separating internal events from integration contracts

An internal event typically reflects the needs of the current module. An integration event reflects what external consumers need to know. These two needs change at different cadences, so consider using two separate data types.

For example, `OrderPricingCalculated` may carry `BigDecimal total`, currency, and intermediate calculation fields. External consumers only need to know the order was confirmed:

```java
@Externalized("orders")
public record OrderConfirmed(
    UUID orderId,
    Instant occurredAt,
    int schemaVersion
) {}
```

When confirming an order, the module can publish both the internal event needed for coordination steps and the integration event meant for external systems. Only the integration event is selected for externalization. If different external consumers need different data, consider separate contracts or a schema with explicitly managed optional fields.

Avoid directly externalizing JPA entities, aggregates, or objects holding lazy relationships. Those objects typically carry persistence structure, proxies, internal fields, and relationships unsuitable for wire contracts. Create small, immutable payloads containing identifiers and necessary business information.

An integration event should answer:

- What happened in the business domain?
- Which business object is involved?
- When did the event occur?
- Which data fields does the consumer need to react?
- Does the consumer have a way to identify the schema version or event type?

Do not place sensitive information, tokens, credentials, or unnecessary personal data into events. When consumers need more data, consider offering an API or controlled query mechanism rather than broadcasting the entire aggregate.

## 5. Auditing the externalization pipeline

An application may have multiple steps between event publication and broker delivery: event selection, payload transformation, target resolution, serialization, and transport dispatch. When an internal event is unintentionally externalized, pinpoint which step brought it into the pipeline.

Review in the following order:

1. **Event type:** Does the event carry `@Externalized` or equivalent metadata?
2. **Selection criteria:** Does externalization configuration select events by annotation, package, superclass, or another predicate?
3. **Mapping:** Does any mapper transform internal events into external payloads or targets?
4. **Publishing listener:** Does any custom listener or adapter accept a broader set of events than intended?
5. **Transport:** Does any producer send payloads to a broker or endpoint?
6. **Tests:** Do tests assert that internal events do not appear at the externalization output?

Do not assume an event without `@Externalized` can never leave the application if custom externalization configuration exists. Runtime configuration is what ultimately decides which events are selected.

### Distinguishing the registry from externalization

The Event Publication Registry and externalization are related yet perform two distinct roles. The registry tracks event publications to listeners inside the application, indicating which listeners have completed and which publications remain incomplete. Externalization decides which events are converted into external messages and dispatches them via configured transport.

An event being recorded by the registry does not mean it was sent to a broker. Likewise, an internal event not being externalized does not mean it lacks listeners or publication tracking. Observe listener status and transport output as two separate signals.

## 6. Testing to guard the boundary

A test that only verifies an internal listener ran is not enough to prove an event was not externalized. Verify the outbound side as well using a test double, embedded broker, or integration test suited to your application's infrastructure.

Scenarios to include in the test suite:

| Scenario | Outcome to verify |
|---|---|
| Publish internal event | Expected internal listeners receive the event |
| Publish internal event | No corresponding message is sent to an external destination |
| Publish `@Externalized` event | Externalization pipeline picks up the event when configured |
| Event not in allowlist | Not converted into an external message |
| New event added to domain package | Not automatically externalized without approval |
| Predicate or mapping changes | Tests catch unintended expansion of selected events |
| Payload with sensitive fields | Contract tests or payload checks confirm sensitive data is stripped |

The example below illustrates the test concept using a spy on a message sending gateway. The names `OutboundMessageGateway` and `outboundGateway` represent hypothetical application components:

```java
@SpringBootTest
class InternalEventExternalizationTests {

    @Autowired
    ApplicationEventPublisher events;

    @MockitoSpyBean
    OutboundMessageGateway outboundGateway;

    @Test
    void internalEventDoesNotReachExternalGateway() {
        events.publishEvent(
            new OrderPricingCalculated(
                UUID.randomUUID(), new BigDecimal("125.00"), "USD"
            )
        );

        verifyNoInteractions(outboundGateway);
    }
}
```

This is an illustrative pattern for applications with a custom gateway; spy annotations and test synchronization must be adapted to your Spring Boot version, messaging mechanism, and actual listeners. If listeners run asynchronously, the test must wait for an appropriate completion condition before asserting no message was sent. Avoid fixed `sleep` intervals, which slow down tests and cause flakiness.

In addition to internal tests, maintain contract tests for externalized integration events. Contract tests should verify event names, targets, schemas, timestamp formats, nullability rules, and consumer compatibility. That way, both keeping internal events contained and preserving external contracts are verified.

## 7. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Externalizing every application event | Leaks module details and creates hard-to-maintain contracts | Only select approved integration events |
| Selecting events by an overly broad package | New internal events may be broadcast automatically | Use an allowlist or narrow predicate, backed by tests |
| Using the same class for internal and external use | Internal changes can break consumers | Create dedicated integration payloads |
| Putting entities or large objects in payloads | Schema couples to persistence and risks data leaks | Use immutable, minimal DTO/event contracts |
| Treating the registry as synonymous with the broker | Misreads lifecycle and complicates debugging | Monitor publication registry and transport separately |
| Testing only internal listeners | Fails to detect events leaking externally | Assert against outbound gateway or broker |
| Adding `@Externalized` out of habit | Events may become unintended contracts | Review purpose, consumers, data, and target before marking |

One telltale warning sign is external consumers beginning to depend on events whose names or payloads reflect internal algorithmic details. When that happens, revisit the boundary: either the event was externalized by mistake, or the system needs a more stable integration event.

## 8. Observability and change governance

For internal events, monitor listener failures, processing duration, and incomplete publications by module. For externalization, monitor successful message sends, send failures, latency from event creation to message acceptance, targets, and event groups. Keeping these two metric groups separate helps distinguish internal processing errors from integration boundary failures.

Logs and traces should carry event ID or correlation ID, event type name, relevant listener or target, and processing outcome. Avoid using individual event identifiers as high-cardinality metric labels. For internal events, avoid logging full payloads if they may contain sensitive data.

Whenever adding an event to the externalized set, review these points:

- Is there an external consumer that genuinely needs this event?
- Who owns the schema and is responsible for communicating changes?
- Does the payload contain strictly the minimum necessary data?
- Are backward compatibility rules and a version upgrade plan in place?
- Do tests verify the target and payload?
- Are dashboards, alerts, and failed-message handling procedures ready?

Removing externalization from an event already used by consumers is also a contract change. Notify and migrate consumers according to plan before stopping publication. The allowlist policy should be managed as part of the integration API, with clear ownership and change history.

## 9. Decision workflow

```mermaid
flowchart TD
    A[Module creates application event] --> B{External consumers exist?}
    B -->|No| C[Keep event internal]
    C --> D[Publish in application context]
    D --> E[Internal listener handles it]
    B -->|Yes| F[Design dedicated integration event]
    F --> G[Review payload, schema, and sharing permissions]
    G --> H{Approved for externalization?}
    H -->|No| C
    H -->|Yes| I[Annotate and select in externalization config]
    I --> J[Map and send via transport]
    J --> K[Monitor outcome and contract]
```

When a module publishes an event, start by asking who needs to consume it. If only modules inside the same application need the information, keep the event within the application context and exclude it from externalization. Only when a clear integration need exists should you create or select an integration event, define a stable payload, and test the outbound path. That boundary lets Spring Modulith support flexible internal communication without turning every change in the application into a commitment to external systems.
