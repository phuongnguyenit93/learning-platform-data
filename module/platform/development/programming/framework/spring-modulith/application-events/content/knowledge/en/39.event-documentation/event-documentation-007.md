# Describing Errors

Application events allow Spring Modulith modules to communicate through events describing what happened in the business domain. When a publisher, listener, or receiving system encounters an issue, development and operations teams need to describe errors consistently so they know what happened, which event is affected, whether it can be retried, and what to do next.

A good error description is more than an exception message. It is a diagnostic contract containing a stable error code, meaning, likely causes, event context, retryability, impact, and remediation steps. With Spring Modulith, documentation must specify whether an error occurred at the publish stage, the publication registry, an internal listener, or externalization; each stage has a different recovery path.

## 1. Why standardize error descriptions?

An event can pass through many components: the use case emitting the event, the Event Publication Registry tracking listeners, listeners executing business logic, externalization adapters sending messages to a broker, and consumers updating data in other systems. A generic message like `Event processing failed` does not tell you where the failure happened or who needs to act.

Structured error descriptions help to:

- Quickly locate the relevant event, listener, destination, and execution attempt.
- Distinguish transient errors eligible for retry from data or business errors requiring intervention.
- Reduce investigation time thanks to clearly documented causes and remediation steps.
- Enable dashboards to group errors by stable codes rather than parsing free-form exception strings.
- Establish a consistent contract across logs, alerts, operational APIs, and runbook documentation.
- Avoid writing payloads or sensitive data into error messages.

## 2. Identifying which stage the error belongs to

Before naming an error, identify the boundary where processing failed:

~~~mermaid
flowchart LR
    A[Publisher / use case] --> B[Event Publication Registry]
    B --> C[Internal listener]
    B --> D[Externalization listener]
    D --> E[Message broker]
    E --> F[External consumer]
    A -. error context .-> G[Error record / logs]
    B -. error context .-> G
    C -. error context .-> G
    D -. error context .-> G
    F -. error context .-> G
~~~

| Stage | Example error | Information to document |
| --- | --- | --- |
| Publish event | Invalid payload, failure registering publication | Use case, event type, transaction outcome, and reason publishing failed |
| Publication registry | Unable to write or read persistent publication | Listener target, publication ID, persistence adapter, and transaction state |
| Internal listener | Exception during business processing or projection update | Listener, event ID, aggregate ID/version, and how far side effects progressed |
| Externalization | Serialization or message sending failure | Destination, converter, content type, broker result, and publication state |
| External consumer | Deserialization or business processing failure | Consumer group, topic/partition/offset, event type/version, and side-effect state |

Do not conclude that a consumer failed solely because the externalization listener has not completed. Conversely, a completed externalization publication does not prove that the final consumer finished business processing.

## 3. Structure of an error description

An error catalog should use consistent fields. The following template can be used for each error:

| Field | Content to record |
| --- | --- |
| `code` | Stable error code, unique within the system scope |
| `title` | Short, searchable title |
| `description` | What failed and at which stage |
| `category` | Technical or business category |
| `severity` | Impact level and response priority |
| `retryable` | Whether it can be retried automatically or needs prior intervention |
| `symptoms` | Signs in logs, metrics, dashboards, or APIs |
| `causes` | Common root causes |
| `context` | Event, listener, destination, and correlation data to collect |
| `recovery` | Remediation and recovery steps |
| `owner` | Team responsible for handling it |

Not every system needs to store all fields in a single runtime object. This is a documentation and observability structure; only fields genuinely needed for operational flows should be stored in payloads or databases.

## 4. Error code conventions

Error codes must remain stable across deployments. A convention can use prefixes by domain and error group, for example:

| Illustrative code | Meaning |
| --- | --- |
| `EVENT-PUB-001` | Unable to register publication for event |
| `EVENT-LISTENER-001` | Listener failed while processing event |
| `EVENT-REGISTRY-001` | Unable to read or update the publication registry |
| `EVENT-EXT-001` | Unable to serialize or externalize event |
| `EVENT-CONSUMER-001` | Consumer unable to deserialize or process message |
| `EVENT-CONTRACT-001` | Payload incompatible with supported event contract |

The codes above are application-defined conventions for illustration, not built-in Spring Modulith error codes. Never reuse a published code for a different meaning. If root causes change while the error meaning stays the same, keep the code and update the cause details.

Never embed event IDs, order IDs, timestamps, or exception messages into error codes. Those values belong to the context of an individual occurrence; codes must remain low-cardinality so dashboards and alerts can group reliably.

## 5. Error classification and retryability

An error description must explicitly answer whether it should be retried. Reference classification:

| Category | Example | Retry? | Action |
| --- | --- | --- | --- |
| Transient infrastructure | Temporary database disconnect, network reset, broker unavailable | Bounded | Back off, check dependencies, and retry within budget |
| Dependency throttling | HTTP 429, broker quota, or rate limit | Conditional | Honor `Retry-After`, reduce concurrency or rate |
| Serialization/contract | Missing required field, wrong data type, unsupported schema | Do not retry as-is | Fix payload, schema, or consumer version |
| Business rejection | Invalid order state, unmet business precondition | Usually no | Record business outcome or route to exception workflow |
| Authorization/configuration | Expired credentials, misconfigured ACL, missing permission | Only after fixing root cause | Alert owner and update configuration |
| Unknown outcome | Request timed out, yet target system may have applied side effect | Needs verification | Query state or retry with idempotency key |

Retryability is a property of an error in context, not just the exception class. For instance, HTTP 503 is usually retryable; HTTP 400 usually is not. However, a 400 caused by malformed data can only be solved by fixing data, whereas a 401 caused by recently rotated credentials can recover once configuration is updated.

Do not mark `retryable=true` without retry limits, backoff, idempotency, and a termination path when retries are exhausted. Unbounded retries can build backlogs and overload dependencies further.

## 6. Sample error record for logs and observability

Example JSON error record for a failed listener:

~~~json
{
  "code": "EVENT-LISTENER-001",
  "title": "Inventory listener failed",
  "category": "TRANSIENT_DEPENDENCY",
  "severity": "ERROR",
  "retryable": true,
  "eventId": "7d8b2c1a-...",
  "eventType": "OrderConfirmedV2",
  "listener": "inventoryProjectionListener",
  "aggregateId": "order-123",
  "aggregateVersion": 17,
  "correlationId": "flow-456",
  "attempt": 2,
  "dependency": "inventory-database",
  "exceptionType": "TransientDataAccessException",
  "occurredAt": "2026-11-25T10:30:00Z"
}
~~~

This is an illustrative application-defined error record. Include only fields that are actually available and useful. Never store full payloads, addresses, tokens, payment details, or exception messages that may contain sensitive data.

Keep `code` and `category` stable; `eventId`, `correlationId`, `attempt`, `dependency`, and `occurredAt` vary per occurrence. If an exception message must be saved for investigation, restrict access permissions and redact sensitive data before writing.

## 7. Writing cause and symptom descriptions

The description should answer three questions: what happened, what is affected, and what is the current state.

Insufficient example:

> Event failed.

Better example:

> Listener `inventoryProjectionListener` failed to update the projection for event `OrderConfirmedV2` because the database connection timed out. The publication to the listener remains incomplete; the event can be retried after the database recovers. The projection update state is unconfirmed.

A good description avoids asserting unverified facts. If a timeout occurred after sending a request to an external system, state explicitly that the outcome is unknown instead of claiming the operation failed completely.

Symptoms should map directly to observable signals:

- The error code appears in logs or error records.
- Pending publications increase or aged incomplete publications appear.
- Listener failure rate rises.
- Processing latency exceeds SLO.
- Externalization send failures or consumer lag increases.
- DLT/quarantine receives more messages.

## 8. Describing errors per Spring Modulith stage

### 8.1. Publisher and transaction

**Example:** a use case fails to publish an event or the transaction rolls back.

The description must indicate whether the transaction committed. If the transaction rolled back, never describe the event as a successfully delivered publication. If an error occurred while registering a publication inside the transaction, explicitly record the transaction outcome and event type.

Information to collect: use case, event type, aggregate ID/version, transaction outcome, exception class, and correlation ID.

### 8.2. Event Publication Registry

**Example:** a publication remains incomplete because a listener threw an exception or registry persistence is unreachable.

Distinguish listener failures from registry state persistence failures. The registry tracks publications to listeners; an incomplete publication is a signal requiring investigation or configured recovery. Never treat this state as proof that the event was lost or that an external consumer failed.

Information to collect: publication identifier if provided by the adapter, listener target, creation timestamp, incomplete status, latest error, and publication age.

### 8.3. Internal listener

**Example:** a listener updating a projection hits a constraint violation or database dependency error.

The description must note which listener failed, which side effects committed or did not commit, whether the error is retryable, and preconditions for safe retry. If the listener executed side effects outside the database before failing, verify that state before redelivering the event.

Information to collect: event ID, event type, listener, aggregate ID/version, attempt, dependency, exception class, and idempotency status.

### 8.4. Externalization

**Example:** a serializer fails to convert a payload into a message or the producer cannot send to the broker.

Distinguish serialization failures from send failures. Serialization errors generally do not vanish when retrying the same payload; broker unavailability errors may be transient. The description should include destination, content type, event type/version, producer result, and externalization publication state.

Information to collect: logical destination, adapter, serializer/converter, broker response, correlation ID, and attempt.

### 8.5. External consumer

**Example:** a consumer cannot deserialize the payload or business processing fails.

This is the stage after the broker has received the message. Error records must specify consumer group, topic, partition/offset if available, event type/version, and side-effect state. Do not use the publishing application's publication status to conclude that the consumer finished.

## 9. Example exception with a stable error code

An application can map technical exceptions to internal error codes for logging and observability. Example:

~~~java
public enum EventErrorCode {
    LISTENER_FAILED("EVENT-LISTENER-001"),
    EXTERNALIZATION_FAILED("EVENT-EXT-001"),
    CONTRACT_UNSUPPORTED("EVENT-CONTRACT-001");

    private final String code;

    EventErrorCode(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
~~~

An error code should not replace the original exception. When logging, record the stable code together with the exception class and controlled stack trace. Never send stack traces to clients or consumers as part of a public contract.

Example business exception carrying a code and cause:

~~~java
public class EventHandlingException extends RuntimeException {

    private final EventErrorCode errorCode;

    public EventHandlingException(
            EventErrorCode errorCode,
            String message,
            Throwable cause) {
        super(message, cause);
        this.errorCode = errorCode;
    }

    public EventErrorCode errorCode() {
        return errorCode;
    }
}
~~~

Do not wrap every exception into one generic type if doing so loses retry classification information. Preserve the cause chain and assign distinct categories based on error type, dependency, and side-effect state.

## 10. Documenting a complete error

Example entry in an error catalog:

### EVENT-EXT-001 — Unable to externalize event

**Description:** The externalization adapter could not convert the application event into a message or could not send the message to the configured destination.

**Impact scope:** Events marked for externalization may not have reached the broker. The externalization listener publication may remain incomplete depending on where the failure occurred.

**Possible causes:**

- The serializer does not support a data type in the payload.
- Incompatible schema or type metadata.
- Broker unavailable or connection timed out.
- Wrong destination or producer account lacks send permissions.

**Retryability:**

- Bounded retries are allowed for transient broker/network failures.
- Do not infinitely retry serializer, schema, or misconfigured destination errors.
- For timeouts with unknown outcomes, check whether the broker already received the message before resending; consumers must be idempotent.

**Investigation context:** event ID, event type/version, destination, serializer, content type, correlation ID, broker response, and publication state.

**Remediation:**

1. Determine whether the failure occurred at serialization or send.
2. If payload/schema is invalid, fix the contract or converter and retest with sample payloads.
3. If the broker failed, inspect health, ACLs, network, and quotas.
4. Once the root cause is resolved, resubmit the publication following application procedures.
5. Monitor publication completion and verify the message appears at the broker/consumer at the expected stage.

**Owner:** Team owning the integration adapter or messaging platform.

This entry is an application-defined example. Code names, owners, and concrete steps should be standardized in the organization's error catalog.

## 11. Distinguishing technical errors from business outcomes

Not every unsuccessful result is an exception. For example, an order rejected for failing eligibility rules may be a valid business outcome rather than a listener error.

| Scenario | How to describe |
| --- | --- |
| Insufficient inventory under business rules | Business outcome such as `RESERVATION_REJECTED`; record business reason |
| Database timeout while writing projection | Technical failure; evaluate retryability |
| Payload violates schema | Contract/data error; fix payload or consumer |
| Broker credentials expired | Configuration/authorization failure; owner must update credentials |

Making this distinction keeps dashboards from counting every business rejection as a system failure and prevents retrying operations that should never be retried.

## 12. Describing errors and publication state

In Spring Modulith, the Event Publication Registry tracks publications to listeners. When a listener completes, the publication is marked completed; when a listener fails, the publication can remain incomplete for configured recovery.

Error documentation should clearly state the relevant state while avoiding inventing state names not provided by the framework. You can describe it using these concepts:

- Publication has been registered for the listener.
- Listener is processing or not yet completed.
- Listener completed successfully.
- Publication remains incomplete after an exception or interruption.
- Publication is resubmitted according to the recovery procedure.

Do not assume the registry automatically stores all attempt counts, exceptions, or retry schedules. If the application needs those fields, instrument or store them in a dedicated error/task store.

Nor is the registry a long-term event store. Completed publications may be purged by retention policies; error catalogs and long-term audit trails belong in dedicated storage.

## 13. Security in error messages

Error records are often accessed more broadly than business payloads. Therefore, record only the information needed for investigation:

- Prefer event ID, event type, listener, destination, and correlation ID.
- Never log access tokens, secrets, credentials, or encryption keys.
- Mask personal data, payment details, and addresses.
- Never include full payloads in exception messages or alerts.
- Control access to stack traces, DLTs, and error details.
- Limit retention duration and audit when operators view or replay failed data.

Error messages can appear in logs, dashboards, alert emails, or operational APIs. Treat every one of these surfaces as data that must be protected.

## 14. Checklist for writing and updating the error catalog

For each new error, verify:

1. The error code is stable and not already used for another meaning.
2. The title clearly describes the failed action or stage.
3. Causes and symptoms are distinguished from hypotheses.
4. Required event ID/type, listener, destination, and correlation context are listed.
5. Retryability, retry limits, and recovery preconditions are explicitly stated.
6. Already-committed side effects or unknown states are addressed.
7. Remediation steps are ordered and actionable.
8. Owner and priority level are defined.
9. Sensitive information is stripped or masked.
10. Dashboards, logs, and runbooks use the exact same error code.

When error behavior changes, update the error catalog alongside the code and alerts. Do not immediately delete old codes if logs, dashboards, or operational docs still need historical lookup.

## 15. Mistakes to avoid

- Using a single `Event failed` message for all stages.
- Using exception messages as stable error codes.
- Setting `retryable=true` without a retry budget or idempotency.
- Treating business outcomes as technical errors to retry.
- Claiming an event was lost or a consumer failed without evidence.
- Logging full payloads, tokens, or personal data.
- Losing the exception cause chain when mapping to an error code.
- Assuming the Event Publication Registry automatically stores all error details and attempts.
- Using error codes containing event IDs or order IDs, causing cardinality explosions.
- Failing to specify an owner and the next remediation step.

## Conclusion

Error descriptions for application events must show at which stage an error occurred, which event and listener are affected, known causes, retryability, and recovery actions. Standardizing error codes, categories, severities, event context, and recovery steps ensures logs, dashboards, and runbooks speak the same language about an incident. In Spring Modulith, always distinguish the publication registry, internal listeners, externalization, and external consumers; document verified states and protect sensitive data. That makes errors easy to locate, classify, and resolve consistently.
