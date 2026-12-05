# Data Errors

## Objectives

Application events carry information from the publishing module to listeners. If the data in an event is malformed, incomplete, or no longer aligned with the business state, a listener can fail. Treating every case with the same retry strategy easily allows a single unprocessable event to consume resources, create a backlog, and slow down valid events.

**Data errors** are errors that arise when event data does not satisfy the contract or the preconditions required for a listener to process it. You need to determine whether the error lies in the payload structure, business semantics, references to other data, or update ordering. Each category has a different remedy: reject immediately at ingress, perform bounded retries, wait for data to arrive, quarantine for repair, or emit a new business event.

After this lesson, you will be able to:

- Distinguish structural errors, schema errors, semantic errors, and data-reference errors.
- Validate events at the publish/consume boundary while keeping business rule ownership inside the module that owns the data.
- Classify recoverable data errors versus errors that cannot be retried with the same payload.
- Persist durable failure records or quarantine entries and coordinate with the Event Publication Registry.
- Correct data, replay events in a controlled manner, and test and observe data errors.

## 1. Identifying Types of Data Errors

Not every event listener failure is caused by invalid data. Classify by root cause before choosing an action.

| Error Category | Examples | Usually Appropriate Handling |
| --- | --- | --- |
| Structural error | Missing `orderId`, wrong timestamp type, string exceeding limit. | Reject at the ingress boundary or quarantine the received message. |
| Schema/version error | Event uses an unsupported version, enum contains a new value unknown to the consumer. | Upgrade the consumer/mapper or quarantine for version-specific handling. |
| Semantic error | Negative amount, invalid currency, disallowed state. | Check rules inside the module owning the business logic; reject or record a business outcome. |
| Missing reference | `customerId` does not exist yet because the customer-creation event has not been processed. | Can retry/wait within a deadline if the data is expected to appear. |
| Stale or out-of-order data | Event version 4 arrives after version 5; old snapshot overwrites newer data. | Check sequence/version, ignore stale snapshots, or wait for gaps depending on semantics. |
| No-longer-valid data | Order was cancelled before the listener processed the inventory reservation event. | Read authoritative state and handle according to current business rules. |

### Deterministic vs. Recoverable Errors

A deterministic error generally continues to occur if the same payload is sent again under the same conditions. For example, a payload missing a required field or containing a currency code outside the contract. Immediate retries will not make the payload valid.

A recoverable (transient/eventually resolvable) error may clear once a dependency or related data becomes ready. For instance, a customer reference has not been created yet due to out-of-order event delivery, or a lookup service is temporarily unreachable. In this case, you can retry with backoff and a deadline.

Do not conclude an error is permanent solely from a generic exception. `EntityNotFoundException` may indicate genuinely bad data, or it may mean the event arrived before the entity-creation event. Consider the contract, emission order, and data recoverability.

### Distinguishing Data Errors from Business Rejections

An unaccepted request can be a valid outcome. For example, the Inventory module determines stock is insufficient, or the Payment module declines a transaction due to a limit. This is not necessarily a technical listener error. Express the outcome using business events/responses such as `InventoryUnavailable` or `PaymentRejected` rather than throwing an exception and retrying endlessly.

## 2. Placing Validation at the Right Boundaries

Validation should happen where data enters a contract. The goal is to catch invalid data early and produce understandable errors without turning listeners into owners of another module's rules.

### Before Publishing an Event

The publishing module must ensure the event reflects an accepted business change. If the incoming command is invalid, reject the command before mutating the aggregate or publishing an event.

Example:

```java
public record PlaceOrder(
        UUID customerId,
        List<OrderLineInput> lines) {}

@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(PlaceOrder command) {
        if (command.customerId() == null || command.lines().isEmpty()) {
            throw new InvalidOrderCommandException("Order data is incomplete");
        }

        Order order = Order.place(command);
        orders.save(order);
        events.publishEvent(OrderPlaced.from(order));
        return order.getId();
    }
}
```

This is an illustrative example. In a real application, you should also check for `lines` being `null`, validate each line, and let the aggregate/domain service enforce invariants. If the transaction rolls back, events published within that transaction are not processed as committed changes when using post-commit listeners.

### When Receiving an Event

A listener should verify the structure and version of an event before invoking business logic. With strongly typed Java internal application events, the compiler checks part of the structure; however, data can still be semantically invalid, originate from an older version, or be produced by code that violates the contract. With messages from a broker, an adapter must also decode and validate the payload before translating it into an application command/event.

Example event contract:

```java
public record OrderPlaced(
        UUID eventId,
        int schemaVersion,
        UUID orderId,
        UUID customerId,
        long totalAmountMinor,
        String currency,
        Instant occurredAt,
        long aggregateVersion) {}
```

A validator can return a list of issues rather than stopping at the first error:

```java
public record DataIssue(String field, String code, String detail) {}

@Component
class OrderPlacedValidator {

    List<DataIssue> validate(OrderPlaced event) {
        List<DataIssue> issues = new ArrayList<>();

        if (event.eventId() == null) {
            issues.add(new DataIssue("eventId", "REQUIRED", "Event ID is missing"));
        }
        if (event.orderId() == null) {
            issues.add(new DataIssue("orderId", "REQUIRED", "Order ID is missing"));
        }
        if (event.totalAmountMinor() < 0) {
            issues.add(new DataIssue("totalAmountMinor", "OUT_OF_RANGE", "Amount cannot be negative"));
        }
        if (event.currency() == null || !event.currency().matches("[A-Z]{3}")) {
            issues.add(new DataIssue("currency", "INVALID_FORMAT", "Expected a 3-letter currency code"));
        }
        if (event.schemaVersion() != 1) {
            issues.add(new DataIssue("schemaVersion", "UNSUPPORTED", "Unsupported event version"));
        }

        return List.copyOf(issues);
    }
}
```

The code snippet only illustrates how to collect structural errors. Do not place all business rules into a shared validator. For instance, whether an order is allowed to transition to `CONFIRMED` must be decided by the Order module based on the aggregate's authoritative state.

## 3. Schema Validation and Semantic Validation

These two validation layers serve different purposes:

| Layer | Question | Examples |
| --- | --- | --- |
| Schema/structural validation | Does the payload match the contract shape? | Is `eventId` a valid UUID, is `occurredAt` parseable, are required fields present? |
| Semantic validation | Are the values meaningful and valid in the business domain? | Does the order exist, do amounts match, does the state permit the operation? |

Schema validation is typically performed at the adapter/serialization boundary. Semantic validation requires calling the API or domain logic of the module that owns the data. Avoid letting an event-receiving module query internal tables of the publishing module directly just to validate data.

### Event Versioning

Event contracts can evolve over time. When adding fields, changing enums, or shifting semantics, consumers need to know which versions are supported. You can use a `schemaVersion` field, an event type version, or metadata provided by a serializer/schema registry.

Principles:

- Keep consumers able to read versions still within their support window.
- Add new fields in a backward-compatible way with defaults when the format allows.
- Do not change the meaning of a field while keeping the same name/type.
- When encountering an unsupported version, explicitly record `UNSUPPORTED_VERSION`; do not guess and try to parse it with another DTO.
- Retain the original payload or a sufficient reference so it can be reprocessed after the consumer is upgraded, according to data policy.

### New Enum Values

If a producer emits `shipmentStatus = "RETURNING"` while the consumer only knows `CREATED`, `IN_TRANSIT`, and `DELIVERED`, the consumer may fail during deserialization or switch handling. Explicitly decide how to handle unknown values: reject and quarantine, map to `UNKNOWN` if the contract allows, or upgrade consumers before producers emit new values.

Do not silently map every unfamiliar value to another meaningful state. Doing so can corrupt projections or business decisions without producing a clear error.

## 4. Missing References and Out-of-Order Events

An event can be structurally valid yet reference data that does not exist yet. For example, `OrderPlaced` arrives at the Reporting module before the customer projection receives `CustomerRegistered`. This may be a delivery-ordering issue rather than a corrupt payload.

Before marking an event as non-retryable, determine:

- Could the referenced data be created by another event currently in flight?
- Do the two events share a partition/key or have guaranteed ordering?
- Can it be looked up via the owning module's public API?
- Is there a business deadline after which the reference is considered invalid?

### Waiting-for-Data Policy

If the reference may appear shortly, you can retry with backoff and a time limit. Once the deadline expires, move it to quarantine with a code like `REFERENCE_NOT_FOUND_TIMEOUT` for operator review.

If events depend on per-aggregate ordering, use a sequence/version managed by the source. A consumer that detects a version gap can hold the event waiting for the missing version instead of applying a later event and corrupting state.

If events are full snapshots, a newer snapshot version can supersede an older one. If events are deltas, skipping a delta can lose changes; preserve ordering or reload authoritative state via an allowed API.

Do not use timestamps as the sole ordering key if clocks across instances can drift. Aggregate versions or monotonically increasing sequences are usually better grounds.

## 5. Classifying and Routing Data Errors

After validation, the listener or adapter must pick a clear action. A simple policy:

```mermaid
flowchart TD
    A[Receive event] --> B{Structure and version valid?}
    B -->|No| Q[Quarantine with validation issues]
    B -->|Yes| C{Referenced data ready?}
    C -->|Not yet, within deadline| R[Retry or wait for version]
    C -->|Permanently invalid| Q
    C -->|Yes| D{Business rules accept?}
    D -->|No| N[Record business rejection/result event]
    D -->|Yes| S[Execute business logic]
    S -->|Succeeded| E[Complete listener]
    S -->|Transient error| R
    S -->|Unclassified error/budget exhausted| Q
```

Key actions:

- **Reject at ingress:** use when a producer/API sends invalid data and an error can be returned directly to the caller before creating an event.
- **Retry/wait:** use when dependent data may become ready or the error is transient.
- **Business rejection:** record a valid business outcome, such as `OrderRejected`, rather than treating it as a listener error.
- **Quarantine/dead-letter:** store the event and error when the payload cannot be processed automatically or the retry budget is exhausted.
- **Manual review:** require an authorized person to fix the data, upgrade the consumer, or decide the next action.

Do not infinitely retry a payload with a bad schema or missing required fields. Likewise, do not immediately quarantine every `not found` error if the event can arrive before its referenced data.

## 6. Storing Durable Failure Records and Quarantine Entries

When a listener cannot process an event automatically, enough information must be stored to find the root cause and decide on replay. A failure record might have this structure:

```sql
CREATE TABLE event_data_failure (
    id                UUID PRIMARY KEY,
    event_id          UUID NOT NULL,
    listener_id       VARCHAR(160) NOT NULL,
    event_type        VARCHAR(200) NOT NULL,
    schema_version    INTEGER,
    failure_category  VARCHAR(40) NOT NULL,
    error_code        VARCHAR(120) NOT NULL,
    issues_json       JSON,
    payload_reference VARCHAR(500),
    attempt_count     INTEGER NOT NULL,
    first_failed_at   TIMESTAMP WITH TIME ZONE NOT NULL,
    last_failed_at    TIMESTAMP WITH TIME ZONE NOT NULL,
    quarantined_at    TIMESTAMP WITH TIME ZONE,
    resolution_status VARCHAR(32) NOT NULL
);

CREATE UNIQUE INDEX ux_event_data_failure_listener
    ON event_data_failure (event_id, listener_id);
```

These fields help identify the event, listener, contract version, error category, list of validation issues, and processing status. If payloads need to be retained, consider storing them in a separate store and recording only `payload_reference`; cap sizes and enforce access control.

If per-attempt history is required, use a separate `event_data_failure_attempt` table rather than overwriting all details on a single row. Each attempt should record the timestamp, error code, chosen route, and consumer version.

### Do Not Lose Errors When Recording Quarantine

The failure record must commit durably before the listener exits along the quarantine branch. If the listener catches an exception, writes the record, and returns, the Event Publication Registry may record the listener as completed. This only confirms the listener handed processing responsibility over to quarantine; it does not mean the business operation succeeded.

If writing the failure record fails, let the error propagate out so the publication can still be retried/resubmitted per configuration. Do not swallow quarantine-write errors and exit the listener, as that could treat the event as processed with no trace of the error remaining.

Depending on transaction boundaries, a separate transaction may be needed for the failure record. Only use `REQUIRES_NEW` when the current transaction is clearly understood and you recognize the failure record can commit independently of the listener transaction. Test thoroughly to ensure the record is not unintentionally rolled back and does not record a misleading state when another business transaction fails.

## 7. Coordinating with the Spring Modulith Event Publication Registry

The Spring Modulith Event Publication Registry tracks application event publications to managed listeners and the completion status of each publication. For listeners such as `@ApplicationModuleListener`, incomplete publications can be detected and resubmitted according to the mechanism configured by the application.

When handling data errors, distinguish two situations:

1. **Listener cannot process yet and has not durably handed off:** let the exception propagate out. The publication remains incomplete so retries/resubmissions can continue.
2. **Listener has successfully persisted a failure record/quarantine entry:** the listener may finish per policy because responsibility has been durably handed off. The failure record still maintains its own data-error status.

Example:

```java
@Component
class OrderPlacedProjectionListener {

    private final OrderPlacedValidator validator;
    private final OrderProjection projection;
    private final EventDataFailureRecorder failures;

    OrderPlacedProjectionListener(
            OrderPlacedValidator validator,
            OrderProjection projection,
            EventDataFailureRecorder failures) {
        this.validator = validator;
        this.projection = projection;
        this.failures = failures;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        List<DataIssue> issues = validator.validate(event);
        if (!issues.isEmpty()) {
            failures.quarantine(event, "order-overview", issues);
            return;
        }

        projection.apply(event);
    }
}
```

The example assumes `quarantine` returns only after the failure record has been durably saved. If this method throws an error while saving, the exception must escape the listener. `projection.apply` also needs transactionality and idempotency to handle cases where the listener is redelivered after a crash window.

The Event Publication Registry is not a full historical event store and does not replace failure records. The registry answers whether a publication to a listener has completed; the failure record answers how the event failed data validation and how it is being resolved.

## 8. Fixing Data and Replaying Events

Replay is only safe once the root cause is understood and prior side effects are verified. Recommended workflow:

1. Look up the event by `event_id`, `listener_id`, event type, and error code.
2. Inspect the original payload or reference, schema version, validation issues, and attempt history.
3. Identify the authoritative data source and root cause: producer bug, bad source data, consumer missing version support, or out-of-order delivery.
4. Fix the root cause at the source or upgrade the consumer/mapper.
5. Check whether the event already caused partial side effects; verify inbox/idempotency records and business state.
6. Record the requester, reason, timestamp, and replay scope.
7. Execute a controlled replay, monitor outcomes, and keep links to the original failure record.

### Should You Edit the Original Payload?

Do not silently alter event history as if the producer had emitted different data. If the original event was wrong, there are two options depending on business requirements:

- If you simply need to re-run the same event after the consumer is fixed, replay the original payload and preserve the original `eventId` so idempotency recognizes duplicates.
- If business data was corrected and produces a new fact, emit a new event with a new `eventId`, linking `causationId` or `correctionOf` back to the original event.

For instance, fixing a customer's display name can emit `CustomerProfileCorrected`; do not rewrite the old `CustomerRegistered` event. Storing correction events preserves history and lets other consumers know what changed.

If an old payload must be transformed so a new consumer can read it, do so through a versioned, clearly audited adapter/translator. Do not edit messages directly in a live Kafka topic.

## 9. Protecting Data and Privacy

Failure records and quarantine stores often contain payloads or detailed error data, so they can become concentrations of sensitive data.

- Store only the fields necessary for investigation and replay.
- Do not write tokens, passwords, credentials, or full payment details into logs/error messages.
- Encrypt stored payloads and restrict read access to quarantine.
- Enforce retention/cleanup policies for failure records, payloads, and attempt histories.
- Audit all payload views, replays, data edits, and event skips.
- When source data is deleted or anonymized, define how projections and retained quarantine entries are updated.

Do not use entire payloads as metric labels or log keys, as doing so can leak data and create massive cardinality. Use event type, listener, error code, and version as dimensions; specific identifiers belong in access-controlled logs/traces.

## 10. Testing Data Errors

Tests must verify validation, route selection, transactions, and replay capabilities.

| Scenario | What to Verify |
| --- | --- |
| Missing required field | Validator returns the right field/code; event does not reach the projection. |
| Invalid format or schema version | Event is rejected/quarantined with a specific reason. |
| Semantically invalid value | Owning module rejects per rules; not misclassified as a transport error. |
| Reference not yet present | Retries/waits per deadline; not quarantined prematurely. |
| Reference missing past deadline | Quarantined with error code and attempt history. |
| Stale event arrives late | Version/sequence prevents overwriting newer data. |
| Writing failure record fails | Exception propagates out; publication is not treated as handed off. |
| Quarantine commit succeeds | Listener completes per policy; failure record retains error status. |
| Replay after root-cause fix | Event is processed per policy, with error and replay history linked. |
| Duplicate during replay | Idempotency prevents repeated side effects. |

Example validator unit test:

```java
@Test
void reportsInvalidAmountAndCurrency() {
    OrderPlaced event = new OrderPlaced(
            UUID.randomUUID(),
            1,
            UUID.randomUUID(),
            UUID.randomUUID(),
            -100L,
            "vnd",
            Instant.now(),
            1L);

    List<DataIssue> issues = validator.validate(event);

    assertThat(issues)
            .extracting(DataIssue::code)
            .contains("OUT_OF_RANGE", "INVALID_FORMAT");
}
```

Example router test:

```java
@Test
void quarantinesDeterministicValidationFailure() {
    List<DataIssue> issues = List.of(
            new DataIssue("currency", "INVALID_FORMAT", "Invalid currency"));

    listener.on(invalidOrderPlaced);

    verify(failures).quarantine(
            invalidOrderPlaced,
            "order-overview",
            issues);
    verifyNoInteractions(projection);
}
```

Unit tests verify validator/router logic. Integration tests must cover failure record commits, transaction rollbacks, the Event Publication Registry, and resubmission. For post-commit listeners, tests must explicitly commit the transaction; tests that roll back by default may not trigger the listener as expected.

## 11. Observability and Operations

Track data errors as a dedicated operational stream. Useful metrics:

- Count of quarantined events by event type, listener, schema version, and error code.
- Validation error rate over total received events.
- Age of the oldest event in quarantine and mean time to resolution.
- Count of events waiting for references, expired-deadline events, and out-of-order events.
- Retry/replay counts, replay success rate, and re-quarantined event count.
- Count of incomplete publications in the Event Publication Registry.
- Count of failure-record write failures.

Logs/traces should include `event_id`, `event_type`, `listener_id`, `schema_version`, `aggregate_id`, `aggregate_version`, `correlation_id`, `attempt`, `error_code`, and the chosen route. Do not log full payloads if they contain sensitive data.

Configure alerts by impact: a payment event with invalid data demands faster alerting than an unimportant description update event. Dashboards should allow searching by event ID and viewing validation issues, publication status, attempt history, and resolution decisions.

Operational runbooks should define who owns each event type, when replays are allowed, when source data must be corrected, and who is authorized to skip an event. Every manual action must include a reason and an audit trail.

## 12. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Infinitely retrying bad-schema payloads | A single bad event creates backlog and continuous logs. | Classify deterministic/transient; quarantine when auto-recovery is impossible. |
| Putting all validation in a shared listener | Event-receiving module inadvertently owns publishing module's rules. | Separate schema validation from semantic validation; call the owner's API/domain. |
| Treating every `not found` as permanent | Out-of-order events get quarantined prematurely. | Determine whether the reference can appear and set a deadline. |
| Swallowing exceptions during quarantine writes | Publication may complete without any failure record. | Exit only after durable handoff; throw an exception if writing fails. |
| Editing original payloads without audit | Loses traceability of what the producer actually emitted. | Use correction events or a versioned, audited translator. |
| Replaying without checking side effects | May execute the business operation twice. | Check state and use a stable event ID/idempotency key. |
| Confusing Event Publication Registry with error store | Cannot see root causes or history of invalid data handling. | Store failure records/quarantine separately. |
| Storing sensitive payloads unbounded | Increases data exposure risk and storage costs. | Minimize, encrypt, enforce access control, and set retention. |

## 13. Implementation Workflow

When implementing data error handling for application events in Spring Modulith:

1. Define event contracts, schema versions, and which module owns each business rule.
2. Validate commands before publishing and validate structure/version at the event-receiving boundary.
3. Separate schema validation, semantic validation, reference errors, and business rejections.
4. Distinguish deterministic errors, recoverable errors, and data-waiting deadlines.
5. Choose reject, retry, business result, or quarantine for each error category.
6. Persist durable failure records with event ID, listener, version, error code, and validation issues.
7. Coordinate with the Event Publication Registry; finish the listener only after processing or durable handoff.
8. Design idempotent correction/replay that preserves history and audit trails.
9. Test invalid data, out-of-order events, rollbacks, quarantine-write failures, and replays.
10. Monitor validation failure rates, quarantine age, retries/replays, and incomplete publications.

Effective data error handling begins with knowing precisely where data is invalid and who owns that rule. When validation sits at the right boundaries, errors are classified, quarantine is durably stored, and replay is controlled, Spring Modulith modules can keep communicating via application events while preserving business data integrity and traceability.
