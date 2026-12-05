# External Dependency Errors

Application events frequently trigger work that must call a system outside the module or outside the application: an inventory service, payment gateway, shipping system, partner API, or another internal service. These systems can be slow, temporarily down, rate-limited, or return data errors. When a listener processing an event encounters an error from an external dependency, the application must decide whether to retry, defer, move to a recovery workflow, or require operational intervention.

In Spring Modulith, listener errors occur after the business transaction that published the event has committed. Therefore, failures when calling external services usually cannot roll back the initial change. Reliable event delivery requires combining error classification, timeouts, bounded retries, idempotency, dependency isolation, and tracking of incomplete publications.

## 1. What Is an External Dependency Error?

An external dependency error is an error that occurs when a listener calls a component it does not directly control. For example, Orders confirms an order and emits `OrderConfirmed`; the Fulfillment listener calls a carrier API to create a shipment request. The API may time out, return HTTP 503, or reject the data.

~~~mermaid
sequenceDiagram
    participant O as Orders
    participant DB as Orders DB
    participant R as Event Publication Registry
    participant L as Event listener
    participant X as External service
    O->>DB: Commit order
    O->>R: Register publication
    R->>L: Deliver OrderConfirmed
    L->>X: Call API to create shipment request
    X-->>L: Timeout / 503
    L-->>R: Report processing error
    Note over R,L: Publication incomplete
~~~

External dependencies can fail even when listener code has not changed. Therefore, handlers must be designed for slow or unavailable dependencies rather than assuming every network call succeeds.

## 2. Classify Errors Before Retrying

Do not treat every exception the same way for retries. First determine whether the error can self-recover:

| Error Category | Examples | Common Handling Approach |
| --- | --- | --- |
| Transient network error | Connection reset, temporary DNS resolution failure, connect timeout | Retry with backoff and attempt limit |
| Overloaded dependency | HTTP 429, 503, 502, or 504 | Slow down, respect `Retry-After`, bounded retry |
| Data/contract error | HTTP 400, payload missing required field, incompatible schema | Do not retry as-is; fix data or contract |
| Authentication/authorization error | HTTP 401 or 403, expired credentials, wrong ACL | Alert and fix configuration; retry after root cause is resolved |
| Business rejection | Insufficient inventory, invalid order, disallowed state | Apply business rules or route workflow; do not retry infinitely |
| Unknown outcome | Request timeout after server may have executed side effect | Look up state or resend with a stable idempotency key |

The tricky part is that a timeout does not always mean the operation failed. The server may have created the shipment request, with the response lost on the way back. If the client resends a create request without idempotency, the system may create two shipment requests.

## 3. Set Timeouts on Every Network Call

Timeouts bound how long a listener waits for a dependency. Without timeouts, a single request can hold threads, connections, and transaction resources far too long when the target system hangs.

Define separately:

- **Connect timeout:** maximum time to establish a connection.
- **Response/read timeout:** maximum time to wait for response data.
- **Call/deadline timeout:** total time limit for the entire call, including any retries.

Timeouts must fit the dependency's SLA and the listener's time budget. If each call waits 30 seconds and retries 5 times, a single event can tie up a worker for several minutes. Calculate the maximum total duration, including backoff, and ensure it fits the thread pool, processing time, and recovery policy.

For example, with an HTTP client, timeout configuration should be centralized in a shared bean rather than letting each listener choose a different value. Exact values depend on the client, such as `RestClient`, `WebClient`, or whichever HTTP client the application uses.

## 4. Bounded Retries and Backoff

Retries are appropriate when an error is likely to clear after a brief interval. Use a finite attempt count and increasing delays to avoid hammering an overloaded dependency.

For instance, a call can try up to four times, starting after 500 ms, multiplying by 2, and capping at 5 seconds. These numbers are illustrative only; tune them according to SLA, API limits, and actual recovery times.

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;

import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Service;

@Service
class ShippingGateway {

    private final ShippingClient client;

    ShippingGateway(ShippingClient client) {
        this.client = client;
    }

    @Retryable(
            retryFor = {
                    ConnectException.class,
                    SocketTimeoutException.class
            },
            maxAttempts = 4,
            backoff = @Backoff(
                    delay = 500,
                    multiplier = 2.0,
                    maxDelay = 5_000))
    public ShippingResult createShipment(
            CreateShipmentRequest request, String idempotencyKey) {
        return client.createShipment(request, idempotencyKey);
    }
}
~~~

This is an illustrative example using Spring Retry; the application needs the retry dependency and configuration, such as enabling retry annotation processing via `@EnableRetry`. The method must be invoked through a Spring proxy; self-invocation within the same bean can bypass the interceptor. Check the actual exception types thrown by your HTTP client and include only retryable errors in the list.

Do not retry validation errors or permanent business errors. For HTTP 429 or 503, if the dependency returns `Retry-After`, consider honoring that duration. In multi-worker environments, add jitter to backoff to keep all workers from retrying at the exact same moment.

## 5. Avoid Stacking Retries Across Multiple Layers

The Spring Modulith Event Publication Registry can track incomplete listeners and support publication recovery per configuration. Spring Retry or Resilience4j can retry a dependency call inside a listener. These are two different layers:

| Layer | Retry Scope | Error Examples |
| --- | --- | --- |
| Dependency call retry | A single HTTP or RPC operation within the current listener execution | Timeout, 503, connection reset |
| Publication recovery | Redelivering an application event to the listener when publication is incomplete | Listener exits with exception or process stops mid-processing |
| Message broker retry | External consumer received message but failed processing | Kafka consumer fails writing read model |

If a listener retries a call four times and then the publication is redelivered three times, the dependency can receive up to twelve requests for the same event. Calculate the total retry budget across layers, set time limits, and record attempts to prevent unintended retry multiplication.

Do not catch the final exception and return normally just so the registry marks the publication complete. If the business work has not succeeded, let the error propagate or record an explicit pending/deferred state by design. Conversely, if the listener handed off responsibility to a durable queue and the enqueue committed successfully, the publication may complete because the handoff leg succeeded; the queue consumer will have its own retry lifecycle.

## 6. Idempotency When a Dependency May Have Executed Side Effects

For operations that create or mutate data in an external system, retries must use a stable idempotency key. You can use `eventId` or a pre-generated business ID preserved across every attempt.

~~~java
import org.springframework.modulith.events.ApplicationModuleListener;

@ApplicationModuleListener
void on(OrderConfirmed event) {
    var request = new CreateShipmentRequest(
            event.orderId(),
            event.deliveryAddress());

    shippingGateway.createShipment(
            request,
            event.eventId().toString());
}
~~~

This example assumes the shipping API supports idempotency keys and returns the same result for duplicate keys. If the external API does not support them, the application needs another mechanism such as querying by external reference, reconciling before resending, or a manual handling workflow when the outcome is unknown.

Storing processed `eventId` values solely in the application's database is insufficient to prevent duplicate side effects at an external system if the server already executed the operation but the client lost the response. The deduplication key must be understood by the target system or there must be a way to verify operation status remotely.

## 7. Circuit Breakers, Bulkheads, and Rate Limits

Finite retries can still overwhelm a dependency if all listeners send requests simultaneously. Additional safeguards limit blast radius:

- **Circuit breaker:** when the failure rate crosses a threshold, short-circuits calls for a period. It then transitions to half-open to probe a few requests before closing again.
- **Bulkhead:** limits concurrent requests to a dependency so failures in that dependency do not exhaust all application workers.
- **Rate limiter:** caps request rate to match the external service's quota.
- **Concurrency limit:** controls how many listeners or workers process in parallel.

A circuit breaker does not replace retries. While the circuit is open, requests are typically rejected fast; retrying continuously in this state merely wastes resources. Coordinate policies: retry transient errors within a budget, use a circuit breaker to block calls during sustained degradation, and use a durable queue to hold work for later processing.

Fallbacks should only be used when the business clearly defines an alternative outcome. For example, you might record `SHIPMENT_PENDING` and let a worker process it later. Do not pretend shipment creation succeeded or mark the event finished if the external system has not confirmed it.

## 8. Keep Transactions Short and Decouple Long-Running Work

`@ApplicationModuleListener` processes events after the publishing transaction commits, and the listener runs in its own transaction as configured by Spring Modulith. If the listener calls a slow API while a transaction is open, database transactions and connections can be held longer than necessary.

For fast dependencies with short timeouts, a direct call may suffice. For slow or unstable dependencies, consider splitting into two steps:

1. The listener writes a durable integration request to the database with the event ID and `PENDING` status, then commits.
2. A separate worker picks up the request, calls the external dependency with timeout, retry, idempotency, and circuit breaker, and then writes the outcome in a short transaction.

~~~mermaid
flowchart TD
    A[Application event] --> B[Listener writes integration task]
    B --> C[(Task table / outbox)]
    C --> D[Worker picks up task]
    D --> E[Call external dependency]
    E -->|Succeeded| F[Mark COMPLETED]
    E -->|Transient error| G[Set next_attempt_at]
    G --> D
    E -->|Non-retryable error| H[Quarantine / action required]
~~~

In this model, the application event publication completes once the task is durably recorded. Calling the external service has its own state, retries, and observability. If using an outbox, ensure writing the task and mutating business data occur within the appropriate shared transaction; workers must use locks or a claiming mechanism to prevent multiple instances from unintentionally processing the same task.

Not every call needs to be split into a separate worker. Choose based on response time, SLA, criticality, and the dependency's fault tolerance.

## 9. Final Failure Handling and Quarantine

When retries are exhausted and the dependency still fails, do not let the event vanish or retry endlessly. Decide the next business state:

- **Pending:** the work still needs to complete and will be retried after a longer interval.
- **Quarantined:** the message or task is isolated for investigation because data or contract is invalid.
- **Rejected:** the business explicitly rejects it and the workflow-owning module must be notified.
- **Compensation required:** a prior step completed and a compensating action is needed.

A quarantine record should retain `eventId`, event type, dependency, request reference, attempt count, last failure timestamp, exception type, and correlation ID. Store payloads only when truly necessary, with access control and sensitive data masking.

The recovery workflow must specify who handles it, how to fix the root cause, how to replay, and how to prevent duplicate side effects. Do not automatically replay the entire quarantine as soon as a dependency comes back online; data or business errors may still remain.

## 10. Coordinating with the Event Publication Registry

The Event Publication Registry tracks publications to listeners. When a listener finishes successfully, the publication is marked completed; if the listener throws an error, the publication can remain incomplete to be detected and recovered per configuration.

To recover after application shutdown, configure durable persistence for the registry. Monitor incomplete publications and the age of the oldest publication. Establish a retry or publication-resubmission process aligned with your Spring Modulith version and operational policy.

The registry records that the listener completed; it does not by itself prove an external system finished the business action. If the listener merely enqueues work, completion means the task was durably handed off. If the listener calls an API directly, mark completion only after the outcome is confirmed according to the dependency's contract.

The registry is also not an indefinite business history store. Completed publications can be purged per retention rules. If long-term auditing or reconciliation is needed, store integration results and business audit trails in a dedicated model.

## 11. Listener and Gateway Design Example

The listener should orchestrate work; the gateway is responsible for talking to the dependency and mapping technical errors into error types the application understands:

~~~java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Component
class ShipmentRequestedListener {

    private final ShipmentApplicationService shipments;

    ShipmentRequestedListener(ShipmentApplicationService shipments) {
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        shipments.requestShipment(event);
    }
}

@Service
class ShipmentApplicationService {

    private final ShippingGateway gateway;

    ShipmentApplicationService(ShippingGateway gateway) {
        this.gateway = gateway;
    }

    public void requestShipment(OrderConfirmed event) {
        var request = CreateShipmentRequest.from(event);
        gateway.createShipment(request, event.eventId().toString());
    }
}
~~~

The example separates responsibilities for easier testing. In real deployments, ensure post-retry exceptions still propagate up to the listener if the work did not complete. If the application moves to a durable task model, the service creates the task and a worker executes the network call in a separate step.

## 12. Testing Dependency Errors

Tests should cover both normal responses and failure scenarios:

1. Dependency returns success; listener finishes and publication is marked complete.
2. Dependency times out or returns 503; retry count and backoff match configuration.
3. Dependency returns 400 or 403; listener does not retry pointlessly.
4. Dependency executes side effect but response is lost; retry with the same idempotency key does not create a duplicate record.
5. Circuit breaker opens; new requests fail fast and do not exhaust workers.
6. Retries exhausted; publication remains recoverable or task moves to quarantine per policy.
7. Application stops mid-processing; after restart, the registry or task store allows resuming.
8. Dependency recovers; pending tasks are processed and projections/business state converge.

Use an HTTP mock server or fake gateway to simulate timeouts, status codes, and slow responses. Assert request counts, idempotency keys, and final state; avoid fixed `Thread.sleep` waits for retries when you can synchronize using conditions and timeouts.

## 13. Observability and Operations

Monitor per dependency and per event type:

| Metric | Purpose |
| --- | --- |
| Request latency p50/p95/p99 | Detect slow dependencies |
| Timeouts and error rate | Distinguish network, server, and business errors |
| Retry attempts | See whether retries are spiking abnormally |
| Circuit breaker state | Know whether the dependency circuit is closed, open, or half-open |
| Pending publication count/age | Detect incomplete listeners in the registry |
| Pending task age | Track work handed off but not yet finished |
| Quarantine/DLT count | Track messages needing investigation |

Logs should include `eventId`, `eventType`, `correlationId`, dependency name, attempt, timeout, HTTP status or exception class, and processing timestamp. Do not log tokens, credentials, or full sensitive payloads.

A runbook for dependency outages should answer: which dependency is degraded, what state the circuit breaker is in, whether backlog is growing, which errors are retried, which require manual intervention, and how to replay safely after recovery. When the dependency comes back up, ramp processing load gradually to avoid a thundering herd of requests.

## 14. Mistakes to Avoid

- Omitting timeouts on HTTP/RPC calls.
- Retrying validation, authentication, or permanent business errors.
- Retrying infinitely or using too-short backoff when a dependency is overloaded.
- Omitting idempotency keys when a request may have created a side effect before the response was lost.
- Catching exceptions and returning normally even though the work did not complete.
- Letting gateway, listener, and broker retries multiply without an overall retry budget.
- Holding a transaction or database connection open while waiting on a long network call.
- Treating publication completion as proof that an external system finished the business operation.
- Deleting pending publications or quarantine entries just to clean a dashboard without fixing the root cause.

## Conclusion

External dependency errors are normal in asynchronous systems. With Spring Modulith, classify errors before retrying, set clear timeouts and retry budgets, use idempotency keys for remote side effects, protect dependencies with circuit breakers/bulkheads, and split long-running work into durable tasks when needed. The Event Publication Registry helps track incomplete listeners; processing state at external systems must be managed and observed separately. Organizing things this way keeps events from getting lost, prevents duplicate side effects, and enables controlled recovery when dependencies fail.
