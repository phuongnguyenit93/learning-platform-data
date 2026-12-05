# Handling Broker Connection Failures in Spring Modulith

When application events are externalized to Kafka, RabbitMQ, or another message broker, the application must handle scenarios where the broker is temporarily unreachable. Failures can occur during broker maintenance, network interruptions, DNS errors, expired TLS certificates, rotated credentials, or when the broker denies write permissions. If the application only sends messages in memory and ignores errors, a committed business event may never reach the receiving system.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, connection errors must be handled together with the Event Publication Registry and the broker adapter. The registry can retain the state of incomplete publications when durable storage is configured; the adapter is responsible for forwarding events to the destination; retry policies and observability help the system recover in a controlled manner. The goal is to avoid losing track of event delivery when the broker is temporarily unavailable, while preventing excessive retry load or duplicate business side effects.

## 1. Where Do Broker Connection Failures Affect the Flow?

An externalization flow typically begins with a business transaction:

1. The source module updates business data.
2. The publisher emits an application event, such as `OrderCompleted`.
3. Spring Modulith records the publication to be delivered to listeners or externalization adapters according to configuration.
4. The adapter dispatches the event to the broker.
5. The broker acknowledges message receipt according to its mechanism.
6. The publication is marked completed once the delivery step is deemed successful.

If the broker cannot be reached at step 4, the listener/adapter may fail. With a persistent Event Publication Registry and proper configuration, incomplete publications can continue to be tracked and retried later. This is especially critical when the business transaction has already committed before the adapter attempts to send the message: an external send failure must not erase the fact that an event still needs to be delivered.

```mermaid
flowchart TD
    A[Business transaction commits] --> B[Event Publication Registry]
    B --> C[Externalization adapter]
    C --> D{Connected to broker and sent?}
    D -->|Yes, broker confirmed| E[Mark publication completed]
    D -->|No or ambiguous outcome| F[Retain incomplete publication]
    F --> G[Controlled backoff and retry]
    G --> C
    F --> H[Observe and intervene if needed]
```

The diagram illustrates operational principles. Actual state depends on the adapter, transaction phase, broker confirmation mechanism, and the registry repository configured by the application. An in-memory-only repository does not preserve publications across restarts.

## 2. Classifying Errors Before Retrying

Not every error can be resolved by resending immediately. You must distinguish between transient connection errors, persistent configuration errors, and ambiguous send outcomes.

| Error group | Examples | Handling approach |
| --- | --- | --- |
| Broker unavailable | Broker restarting, upgrading, or port not open yet | Wait for connection recovery, retry with backoff |
| Network errors | DNS resolution failure, connection refused, timeout, lost route | Check DNS, firewall, network policy, and broker address; retry if transient |
| TLS or authentication errors | Expired certificate, wrong truststore, invalid username/password | Fix certificates or credentials; avoid aggressive retries while config is unchanged |
| Authorization or routing errors | Producer lacks write permission, topic/exchange missing, mismatched routing key | Fix ACLs, destination, or topology before resending |
| Payload errors | Serializer failure, message exceeds limit, invalid schema | Fix contract or data; quarantine publication for manual handling |
| Ambiguous send outcome | Timeout after sending, connection dropped before receiving acknowledgement | Treat message as possibly delivered to broker; retries must pair with idempotency |

This classification helps choose the right action. Retries help when a broker has just restarted, but they cannot fix an invalid TLS certificate, revoked write permissions, or an unserializable payload.

## 3. Distinguishing Connection Errors from Confirmation Errors

A producer can encounter two distinct situations:

- **Unable to establish a connection or send the request:** the client knows the operation could not complete because the broker was unreachable.
- **Sent, but confirmation was not received:** the broker may have received the message, yet the acknowledgement was lost or arrived after the timeout.

The second situation has an ambiguous outcome. If the producer resends, the broker may receive a duplicate. Therefore, do not treat a timeout as definitive proof that the message never reached the broker.

For Kafka, distinguish between the client placing a record into its send pipeline and the broker confirming according to producer configuration. For AMQP, publisher confirms and whether a message was routed to a queue are distinct signals; a successful publish confirm does not necessarily prove a consumer processed the message. How Spring Modulith's adapter integrates these signals should be verified for the specific version and configuration.

A custom adapter must observe asynchronous send results and report success to the registry only when the defined confirmation condition is met. If the send method returns a future or callback but the adapter does not await or handle failures on that result, the listener can finish normally too early and mark the publication completed even though the broker never received the message.

## 4. Role of the Event Publication Registry

The Event Publication Registry tracks event publications to associated listeners. In an externalization flow, the registry helps the application identify incomplete deliveries when an adapter fails, provided the event is tracked by the registry and the repository is properly configured.

To recover across restarts, use a persistent repository compatible with Spring Modulith and ensure the transaction manager and datasource are configured properly. If the registry only stores state in memory, process termination loses tracking state. In that case, retries within the same process lifetime might still work, but you cannot rely on RAM state to recover after an application restart.

The registry and broker have distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| Event Publication Registry | Tracks events to deliver to listeners/externalization and publication status |
| Externalization adapter | Forwards events to the broker per contract and target configuration |
| Message broker | Receives, persists, or routes messages per broker guarantees |
| Consumer | Processes messages and manages idempotency in the receiving system |

The registry does not replace the broker, nor is it a general-purpose message queue. It records publication state inside the application so it is possible to know whether event delivery has completed or remains incomplete.

## 5. Designing Multi-Layer Retries

An effective retry policy coordinates the broker client, publication recovery mechanism, and operational procedures. Avoid configuring multiple layers to retry rapidly and unboundedly, as the actual number of send attempts can multiply dramatically.

### Short Client-Level Retries

Kafka or AMQP clients typically have built-in retry mechanisms for brief transient communication errors. Configuration must bound wait time and total send time so requests do not hang indefinitely. Concrete values depend on the broker, Spring Boot, client library, and system SLOs.

Client-level retries suit brief disruptions such as a dropped connection during broker node failover. They should not become an infinite loop masking a prolonged outage.

### Application-Layer Publication Retries

If the adapter fails and the publication remains incomplete, the application can retry at the publication layer after a waiting period. Spring Modulith provides mechanisms for working with incomplete publications; exact APIs and activation settings depend on the version in use.

With a persistent registry, the application can configure replaying outstanding publications on startup. Common example property:

```yaml
spring:
  modulith:
    events:
      republish-outstanding-events-on-restart: true
```

Verify properties and startup behavior against your project's Spring Modulith release line. Republishing on restart is a recovery mechanism; it does not replace runtime retries with backoff, nor does it fix broker configuration errors automatically.

### Retries with Backoff and Jitter

Instead of retrying continuously, progressively increase the delay between attempts and add jitter so multiple instances do not reconnect simultaneously.

Illustrative bounded wait schedule:

| Attempt | Reference delay |
| --- | ---: |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 onward | Up to 30 seconds, plus jitter |

This is an example to visualize exponential backoff, not a Spring Modulith default or a fixed recommendation for every broker. Choose bounds based on fault tolerance windows, traffic volume, timeouts, and broker capacity.

### Manual Retries

Some publications may fail due to persistent data or configuration errors. In those cases, operators need to inspect event details, listener, publication timestamp, and exception, resolve the root cause, and then republish. Spring Modulith provides the `IncompleteEventPublications` abstraction to build workflows for managing incomplete publications; use the API appropriate to your project version rather than manually editing state via SQL.

## 6. Preventing Retry Storms

When a broker goes down, all producer instances may attempt to reconnect at once. If each instance retries aggressively, the broker can become overloaded the moment it recovers. This phenomenon is commonly called a retry storm or thundering herd.

Mitigation measures:

- Use bounded exponential backoff with jitter.
- Limit in-flight send requests and concurrent retry attempts.
- Configure appropriate connection timeouts, send timeouts, and confirmation timeouts.
- Use a circuit breaker if you need to pause adapter calls during prolonged broker outages; when the circuit is open, failures must still be propagated so publications are not mistakenly marked completed.
- Separate transient errors from non-self-healing configuration errors.
- Monitor the growth rate of incomplete publications and storage capacity.
- Avoid restarting the entire application repeatedly just because the broker is temporarily unreachable.

A circuit breaker only throttles calls to a failing target. It does not persist events and does not replace the Event Publication Registry. If an adapter catches an exception and returns as if the send succeeded, the registry may lose any chance of knowing the publication is incomplete. On failure, the adapter must propagate the error outcome per contract so tracking works properly.

## 7. Configuring by Broker Type

Spring Modulith provides integrations for messaging technologies such as Kafka and AMQP. Connection settings belong to the respective client; the externalization integration connects event publications to the broker. Choose the right adapter, manage dependency versions through a compatible BOM, and verify how the adapter confirms send outcomes.

### Kafka

With Kafka, pay attention to bootstrap servers, DNS, TLS/SASL, producer acknowledgements, timeouts, retries, and producer idempotence. General illustrative configuration:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    producer:
      acks: all
      properties:
        enable.idempotence: true
```

This is an illustrative producer configuration. `acks=all` and idempotence strengthen reliability within the Kafka producer/broker scope as configured, but do not create end-to-end exactly-once semantics from the application's database transaction to consumer side effects. Also configure appropriate timeouts and retries, and verify the broker has sufficient replicas and matching replication policies.

When troubleshooting, check bootstrap addresses, DNS, broker status, topic ACLs, TLS/SASL, and producer logs. If the error is authorization or a missing topic, unlimited retries only delay recovery.

### AMQP and RabbitMQ

With AMQP, pay attention to broker addresses, virtual hosts, credentials, TLS, exchanges, routing keys, queue bindings, and publisher confirms. An illustrative Spring Boot configuration enabling publisher confirms and returns:

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    publisher-confirm-type: correlated
    publisher-returns: true
```

Verify property names and behavior against the Spring Boot/Spring AMQP version in use. Publisher confirms let the producer know the broker confirmed the publish; publisher returns help detect unroutable messages under the appropriate configuration. Confirms and returns do not mean the consumer has processed the message.

When troubleshooting, check DNS and broker ports, credentials, publish permissions, exchange existence, routing keys, and queue bindings. If the broker received the message but the acknowledgement was lost, resending can still produce a duplicate message.

### Do Not Mix Configurations Across Brokers

An application should only configure the adapter matching the broker used for that flow. Do not copy Kafka configuration verbatim to AMQP or vice versa. Each client has its own confirmation, retry, routing, and connection recovery model.

## 8. Distinguishing Broker Failures from Consumer Failures

The broker receiving a message does not mean the consumer processed it successfully. A producer may connect normally while the consumer is down, lacks read permissions, is lagging, or fails repeatedly during deserialization.

| Symptom | Area to check first |
| --- | --- |
| Producer cannot open connection | DNS, network, broker listener, TLS, and credentials |
| Producer connects but publish is rejected | ACLs, topic/exchange, routing, and broker limits |
| Producer gets confirm but consumer sees no message | Routing, subscriptions, consumer group, queue bindings, and offsets |
| Consumer receives message but processing fails | Schema, deserialization, business logic, database, and consumer dependencies |
| Message processed repeatedly | Timeouts/acknowledgements, retries, and consumer idempotency |

Separating symptoms avoids futile producer retries when the problem lies in the consumer. If a consumer is stopped, messages may still sit in the topic or queue per broker retention and durability. When the consumer comes back online, it must resume from the right position per the broker's model.

## 9. Handling Messages with Ambiguous Outcomes

A tricky scenario occurs when the producer sends a message, the broker may have received it, yet the connection drops before the producer gets confirmation. From a timeout alone, the application cannot know for sure whether the message was recorded.

A safe policy usually accepts possible duplicate delivery and requires idempotent consumers. Every event should have a stable identifier like `eventId`. The consumer can store this identifier in an inbox table with a unique constraint and perform business changes in the same transaction:

```java
@Transactional
public void handle(OrderCompleted event) {
    if (inboxRepository.existsById(event.eventId())) {
        return;
    }

    orderProjection.apply(event.orderId());
    inboxRepository.save(new InboxEntry(event.eventId()));
}
```

This is an illustrative example. In real deployments, checking and writing the inbox must be guarded by a unique constraint so two concurrent executions cannot both pass the check. If the consumer calls an external system, use an idempotency key supported by that system or a dedicated reconciliation process.

Kafka producer idempotence can eliminate certain duplicates caused by internal producer retries within the supported session and configuration scope. It does not replace consumer-side idempotency when the application republishes after a restart or when acknowledgement outcomes are ambiguous.

## 10. Readiness, Liveness, and Business Intake Capacity

An unavailable broker does not necessarily mean the entire application must stop. If business transactions and the persistent registry still write to the same database, the application can continue accepting requests and hold pending publications. Once the broker recovers, the adapter resumes processing outstanding publications.

The decision to continue accepting requests should be grounded in business requirements:

- If events can tolerate bounded delivery delays, the application can keep serving while the registry persists durably and backlog stays within thresholds.
- If an operation is only valid once an external system has received the message, block that operation or use an explicit confirmation workflow.
- If the registry/database cannot persist publications, the application can no longer guarantee retaining events for later delivery; this is a more severe condition than a broker-only outage.
- If backlog exceeds thresholds or wait times grow too long, throttle or pause accepting certain requests dependent on the event flow.

Liveness probes should reflect whether the process is still alive and healthy. Avoid causing continuous automatic restarts just because a broker is temporarily unreachable. Readiness may incorporate broker state or backlog if service policy requires it, while avoiding turning an asynchronous dependency into a single point of failure that halts unrelated features.

## 11. Observing Connection Failures and Backlog

To detect incidents early, monitor both broker connectivity and publication state. Looking solely at exception logs is insufficient to know how many events are still awaiting delivery.

Useful metrics include:

- Producer connection state and reconnect counts.
- Failed publish counts by broker, destination, and exception type.
- Send duration and acknowledgement wait time.
- Incomplete publication count and age of the oldest publication.
- Rate of newly created publications vs. completion rate.
- Backlog size and backlog growth/drain rate.
- Retry counts, publications needing manual intervention, and recovery outcomes.
- Consumer lag, queue depth, and dead-letter counts as exposed by the broker.

Logs should contain event type, `eventId`, publication ID if available, destination, correlation ID, sanitized broker endpoint, and exception class. Never log passwords, tokens, connection strings containing credentials, or full payloads if payloads carry sensitive data.

Alert when incomplete publications grow steadily, the oldest publication breaches SLO thresholds, reconnects spike abnormally, or the broker rejects publishes due to authentication/authorization. Alerts should specify the destination and error group so operators know directly where to inspect.

## 12. Incident Recovery Runbook

When a broker loses connectivity, operators can follow this workflow:

1. **Scope the incident:** which broker, which destination, which producer instances, and when errors began.
2. **Classify the error:** network, DNS, TLS, authentication, authorization, routing, timeout, or payload.
3. **Inspect the registry:** count of incomplete publications, age of the oldest publication, and associated exceptions.
4. **Fix the root cause:** restore broker/network, rotate credentials/certificates, fix ACLs or topology.
5. **Confirm broker readiness:** verify producers can connect and publish a test message safely.
6. **Resume retries:** use backoff-enabled retries or the supported publication recovery API.
7. **Check duplicate handling:** verify consumer idempotency and monitor duplicate deliveries if any.
8. **Monitor backlog drain:** confirm completion rate exceeds creation rate until backlog returns to normal thresholds.
9. **Record post-mortem:** document outage duration, impact, remediation, and preventive actions.

Never delete incomplete publications just to silence alerts. Never mark publications completed via SQL without evidence that the broker received the message under the system's confirmation criteria. When manual intervention is required, use the API or operational tooling designed for the registry and record both the operator and outcome.

## 13. Testing Connection Failure Scenarios

Happy-path tests only verify the broker receives messages when every component is healthy. Controlled failure scenarios are needed to verify resilience and recovery.

| Scenario | What to verify |
| --- | --- |
| Broker down at application startup | Application behaves per chosen readiness/startup policy; errors are clearly observable |
| Broker stops while application runs | Incomplete publications are retained in the persistent registry |
| Transient DNS or network failure | Client retries within bounds without creating a tight call loop |
| Invalid credentials or TLS | Classified as a configuration error needing remediation, clearly alerted, not retried infinitely |
| Broker rejects publish | Adapter propagates failure so registry does not mistakenly mark success |
| Timeout after send | System tolerates the possibility the message reached the broker and consumer handles idempotently |
| Broker recovers | Outstanding publications are redelivered and backlog drains |
| Application restarts with pending publications | Persistent registry retains data and recovery runs per configuration |
| Duplicate consumer delivery | Unique constraint/inbox prevents duplicate business effects |

Test against a real broker in an isolated environment, such as test containers or a broker integration environment. Mocks can be useful for error-classification unit tests, but they do not prove real adapter reconnect, acknowledgement, routing, or transaction behavior.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Keeping events only in memory | Restarts lose events awaiting delivery | Use a persistent Event Publication Registry when recovery is required |
| Catching and ignoring exceptions | Registry may assume listener completed even though message was never sent | Propagate errors per contract so publications stay incomplete |
| Retrying continuously without backoff | Creates a retry storm and hinders broker recovery | Use exponential backoff, jitter, and retry limits |
| Retrying credential/TLS errors as transient | Wastes resources without any chance of self-recovery | Classify configuration errors and require root-cause remediation |
| Assuming timeout means definitely not sent | Can produce duplicate messages on resend | Design for at-least-once and idempotent consumers |
| Marking publication completed right after enqueuing to client buffer | Loses track of messages if async send fails later | Wait for completion signal per adapter semantics |
| Restarting the app on every broker glitch | Increases downtime and causes boot loops | Use reconnects and publication persistence |
| Deleting failed publications with SQL | Loses track of undelivered events | Recover via API and operational workflows |
| Monitoring only connection status | Hides whether backlog is growing | Monitor incomplete publications and backlog age |

Another mistake is assuming that broker recovery means all events have already been delivered. After connectivity returns, backlog may take time to drain. Monitor drain rate, concurrency limits, and consumer capacity; a sudden load spike can re-overload the broker or consumers.

## 15. Design Workflow for a Module

When preparing an externalization flow resilient to connection failures, proceed in order:

1. Identify the broker, destinations, and event delivery timeliness requirements.
2. Select business events to externalize and define stable payload contracts.
3. Configure a persistent Event Publication Registry if publications must survive restarts.
4. Choose the appropriate Kafka/AMQP adapter and configure connections, TLS, credentials, ACLs, routing, and acknowledgements.
5. Define timeouts, short client retries, publication-layer backoff, and retry limits.
6. Ensure send failures propagate back to tracking; never swallow exceptions or mark completion prematurely.
7. Design idempotent consumers to handle ambiguous acknowledgements and redeliveries.
8. Define readiness policies and business intake behavior during broker outages.
9. Test broker outages, network failures, timeouts, restarts, retries, and backlog recovery.
10. Set up dashboards, alerts, and operational runbooks for incomplete publications.

Spring Modulith helps applications track application event publications and organize externalization through adapters. When combining a persistent registry, broker-aligned send confirmations, backoff retries, idempotent consumers, and backlog observability, a system can weather broker disconnections while preserving event delivery recovery aligned with business needs.
