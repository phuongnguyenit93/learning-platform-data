# Disabling or Changing Externalization

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow modules to exchange information through event contracts. When an event needs to cross outside the application, Spring Modulith supports marking the event with externalization metadata—such as the **@Externalized** annotation—and delegating forwarding to the corresponding externalization mechanism and integration.

Externalization creates a boundary between internal events and the messages external systems receive. That boundary may need to change when a consumer stops using data, an environment needs outbound paused, a destination is moved, a broker is replaced, or an event contract needs a version bump. Every change must preserve publication tracking and avoid losing or duplicating business effects.

## 1. Understanding the scope of externalization properly

An application event can serve listeners inside the application while simultaneously being externalized to another system. For example:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("inventory.stock-reserved.v1")
public record StockReserved(
    UUID eventId,
    UUID reservationId,
    Instant occurredAt,
    int quantity
) {}
~~~

The value in **@Externalized** expresses the logical target used by the externalization mechanism to route the event. Physical destinations such as topics, queues, or endpoints also depend on the integration and application configuration. Keeping logical targets stable keeps event contracts less coupled to infrastructure details.

An internal listener can still handle the same application event:

~~~java
@Component
class ReservationProjectionListener {

    @ApplicationModuleListener
    void on(StockReserved event) {
        // Update internal projection.
    }
}
~~~

Therefore, distinguish the following actions:

| Action | Impact scope |
|---|---|
| Remove externalization metadata from an event type | Stops new publications of that event type from being externalized; internal listeners can still receive the event |
| Pause outbound adapter | Keeps events on the application side during the pause if storage and retry mechanisms are designed properly |
| Change logical target | Routes new publications to a different logical destination |
| Change physical destination | Updates the mapping from logical target to topic, queue, or endpoint |
| Change broker or protocol | Swaps transport integration while keeping event contracts compatible |
| Shut down external consumer | Consumer stops receiving or processing; the producer continuing to emit events can still build backlog |

Turning off a consumer does not mean disabling externalization on the producer. Similarly, removing the annotation from an event type does not automatically resolve publications already recorded prior to the change.

## 2. Choosing the right way to disable

Before making changes, clearly identify the scope to disable:

- One event type no longer needs to be sent externally.
- One specific target or consumer needs to stop receiving.
- One environment such as local or test does not need real outbound delivery.
- All outbound traffic needs a temporary pause during maintenance.
- An old destination needs decommissioning after migrating to a new destination.

The narrower the scope, the easier it is to control impact on other consumers.

### Permanently disabling one event type

If an event is no longer an integration contract with external systems, you can remove **@Externalized** from the event type:

~~~java
import java.time.Instant;
import java.util.UUID;

public record StockReserved(
    UUID eventId,
    UUID reservationId,
    Instant occurredAt,
    int quantity
) {}
~~~

The event remains an application event. Internal listeners continue receiving the event through existing publishing and listener mechanisms. Only the metadata requesting externalization is removed for new publications once the application version containing the change is deployed.

Before removing the annotation, confirm external consumers have stopped depending on the event, or have a migration plan to another contract. If the event is used by multiple consumers, check each consumer rather than assuming one consumer stopping means no consumer needs the event anymore.

Publications created before deploying the change may still sit in the Event Publication Registry. Handle them according to the cutover decision: finish delivering to the old target, forward under control, or route to a manual handling workflow. Never delete incomplete records merely to clear status.

### Pausing outbound delivery

Pausing fits broker maintenance, credential rotation, incident investigation, or traffic throttling. This is a time-bounded operational state, so preserve the ability to resume delivery once systems are ready.

You can declare an application-owned configuration property:

~~~yaml
app:
  events:
    externalization:
      enabled: true
~~~

The name **app.events.externalization.enabled** in this example is an application property, not a built-in property automatically understood by Spring Modulith. The application must wire this property into the outbound adapter or listener performing external event delivery.

If publications are tracked by the Event Publication Registry, the pause path must ensure publications are not marked complete while messages have not been sent. One design approach is having the outbound listener signal an intentional pause error, keeping publications in an incomplete state and configuring the retry coordinator not to resubmit continuously while the flag is off. Once re-enabled, the coordinator dispatches due publications.

Example of a gate check inside an application-managed adapter:

~~~java
@Component
class ExternalEventSender {

    private final ExternalizationProperties properties;
    private final MessageTransport transport;

    ExternalEventSender(
            ExternalizationProperties properties,
            MessageTransport transport) {
        this.properties = properties;
        this.transport = transport;
    }

    void send(ExternalMessage message) {
        if (!properties.isEnabled()) {
            throw new ExternalizationPausedException(
                "Outbound event externalization is paused"
            );
        }

        transport.send(message);
    }
}
~~~

**ExternalizationProperties**, **MessageTransport**, and **ExternalizationPausedException** are application abstractions in the example, not default Spring Modulith configuration API names. If the send call occurs inside a registry-tracked listener, the exception must propagate out of the listener so the publication is not marked successful. The retry coordinator must recognize the paused state and avoid hammering retries while outbound remains locked.

Never use a no-op implementation that returns success when the flag is off. Doing so can cause the registry to mark publications complete even though messages never reached external systems, leading to message loss without a recovery trail.

Also distinguish properties read only at application startup from flags changeable at runtime. With standard Spring Boot configuration, editing config files typically requires a restart or a refresh mechanism supported by the application. Do not assume changing YAML automatically updates running beans.

## 3. Changing targets without breaking contracts

The target identifies where an event type is routed logically. When changing a target, clarify why:

- Consumers are migrating to a new processing group.
- The old destination needs renaming or splitting by domain.
- External systems have a new contract version.
- Multiple environments need different mappings for the same logical target.

If only the physical topic or queue changes, keep the event's logical target stable and update the mapping in integration configuration. This keeps domain events free of broker, cluster, or environment names.

If the consumer contract genuinely changes, you can introduce a newly versioned target:

~~~java
@Externalized("inventory.stock-reserved.v2")
public record StockReservedV2(
    UUID eventId,
    UUID reservationId,
    Instant occurredAt,
    int quantity,
    String warehouseCode
) {}
~~~

Changing from **inventory.stock-reserved.v1** to **inventory.stock-reserved.v2** is a contract change. Consumers on v1 will not automatically understand v2 payloads. Deploy compatible consumers beforehand or concurrently according to an agreed rollout plan.

For backward-compatible changes, prefer adding optional fields with clear defaults or handling rules. Avoid changing meanings of existing fields, units of measure, timezones, or state interpretations without versioning. A payload that still parses syntactically yet shifts business meaning can still cause severe defects.

Do not generate new event IDs merely because the target changed. If the same business event is sent across two destinations during a migration window, keep identifiers stable so consumers can deduplicate. Also explicitly document which destination is authoritative to avoid double processing across two pipelines.

## 4. Changing physical destinations or brokers

Logical targets and physical destinations should be treated as two separate layers:

~~~text
Application event
    |
    v
Externalization metadata
    |
    v
Logical target: inventory.stock-reserved
    |
    v
Integration mapping
    |
    +--> Broker topic / queue
    |
    +--> HTTP endpoint
    |
    +--> Other event-receiving system
~~~

For example, the event continues declaring target **inventory.stock-reserved**, while integration configuration maps this target to the current environment's topic. Each environment can use a different destination without altering the event type.

When switching brokers or transports, verify these factors:

| Component | What to verify |
|---|---|
| Serialization | Does the new payload preserve field names, data types, and compatibility rules |
| Headers | Are event ID, correlation ID, content type, and routing metadata forwarded intact |
| Ordering | Do consumers require ordering by aggregate or partition key |
| Delivery semantics | Does the new broker alter acknowledgements, retries, or redelivery behavior |
| Security | Are credentials, TLS, ACLs, and publish permissions provisioned for the application |
| Retries | How are connection errors, timeouts, and throttling classified and retried |
| Monitoring | Are metrics, logs, and alerts configured for the new destination |

If you switch brokers while preserving the logical target and external event contract, consumers can migrate in phases. However, never treat two brokers as identical in ordering, delivery acknowledgements, or message semantics. Those properties must be verified against the actual integration.

## 5. Safe destination migration workflow

A destination migration typically includes these steps:

1. **Contract inventory:** list event types, logical targets, current destinations, consumers, owners, and retention policies.
2. **Prepare new destination:** create topics or queues, grant publish/consume permissions, configure schemas and dashboards.
3. **Prepare consumers:** deploy consumers capable of reading the current contract and deduplicating by event ID.
4. **Choose cutover strategy:** switch directly when safe stop-and-drain is feasible, or dual-publish during transition when zero downtime is required.
5. **Switch producer:** update mapping or target per the chosen strategy.
6. **Monitor backlog:** watch incomplete publications, message counts on old and new destinations, error rates, and latency.
7. **Drain old destination:** stop consumers or tear down old infrastructure only after confirming zero remaining messages require processing.
8. **Finalize migration:** document the new target and destination, updating runbooks and operational permissions.

During dual-publish, the same event may appear on both destinations. Consumers must use event IDs or idempotency keys to prevent business effects from applying twice. If there are multiple independent consumers, each consumer should have its own deduplication namespace so one consumer does not inadvertently block another.

Never change a target and delete the old destination in one unmonitored step. Publications created before cutover may still carry old routing info or await retry. Inspect them before deciding to resubmit, drain, or migrate manually.

## 6. Handling pending publications during changes

The Event Publication Registry tracks publication status so the application knows whether a publication is complete or still incomplete. This matters when disabling or changing externalization, because code changes only affect new publications under the new version; they do not automatically resolve all pre-existing publications.

Before cutover, classify pending publications:

| Status | Handling approach |
|---|---|
| Not yet sent to old destination | Send via old target or reroute under control |
| Sent but completion unconfirmed | Check whether consumer may have received it; rely on event ID deduplication before resending |
| Failed due to temporarily unavailable destination | Keep incomplete and retry once destination recovers |
| Old destination decommissioned | Route through controlled migration/replay procedure |
| Event no longer used by consumers | Evaluate skip policy or manual handling; leave an audit trail of the decision |

Never manually alter registry status via SQL or bulk-delete incomplete records. Those actions can destroy recovery capability or leave the system unaware of which events were delivered. Use recovery APIs provided by your deployed Spring Modulith version and the application's operational runbooks.

When changing targets, do not assume older publications automatically pick up new mappings. Determine when targets are captured in your integration and test the behavior of persisted publications. If uncertain, run a sample publication through an integration test environment before migrating in bulk.

## 7. Distinguishing disabling externalization from disabling internal events

A common configuration mistake is disabling too broadly. For instance, removing the entire application event processing mechanism to stop sending to a broker can simultaneously halt internal listeners, projections, or post-commit business steps.

Keep these layers distinct:

- **Event producer** creates application events after business state changes.
- **Internal listener** processes events inside the application or module boundary.
- **Externalization listener/adapter** forwards marked events to external systems.
- **Transport** delivers messages to a broker or endpoint.
- **External consumer** receives and processes messages.

If the goal is solely stopping outbound delivery, changes belong in the corresponding externalization listener, adapter, or mapping. Keep producers and internal listeners active so modules within the application do not lose their business flows.

If you intend to retire an event completely, evaluate both the producer and internal listeners. That is a broader business change and requires a separate rollout plan.

## 8. Retries, idempotency, and compensation during pauses

While outbound is paused, publications can accumulate. Once re-enabled, avoid dumping the entire backlog at once if the broker or consumers have bounded processing capacity.

A recovery plan needs to:

- Limit the number of publications resubmitted per batch.
- Use backoff for transient errors and jitter when multiple instances retry concurrently.
- Respect rate limits or retry windows requested by target services.
- Monitor oldest publication age and estimated backlog drain time.
- Keep event IDs stable so consumers handle duplicate deliveries safely.
- Escalate publications exhausting retry budgets to manual handling with alerts.

Externalization typically must tolerate duplicate message delivery. Consumers must be idempotent: persist processed event IDs alongside business updates in an appropriate transaction, or use idempotency keys supported by target systems. Never assume a successful publish means the consumer completed business processing.

Compensation is likewise not the default answer to backlog handling. Only trigger compensation when business state requires a compensating action. If a message is merely delayed while business state remains valid, continuing event delivery is usually right. If an external operation succeeded but the response was lost, reconcile by event ID before retrying or compensating.

## 9. Testing externalization changes

Tests should verify both internal behavior and outbound behavior. A useful test suite covers:

1. **Disabling an event type:** the event is still published internally and internal listeners run; no new external publication occurs for the event type whose metadata was removed.
2. **Pausing outbound:** the listener/adapter sends no messages; publications are not falsely marked complete; incomplete state remains recoverable.
3. **Resuming outbound:** due publications resend and complete once the listener genuinely succeeds.
4. **Changing target:** new publications use the selected target; old and new consumers honor contracts during transition.
5. **Changing destination:** messages carry complete payload, headers, and event IDs; permissions and serialization work.
6. **Pre-existing publications:** publications created prior to cutover follow migration policy without misrouting or loss.
7. **Redelivery:** resending the same event produces no duplicate business effects.
8. **Restart:** incomplete publications remain recoverable after application restart when the registry is configured with durable storage.
9. **Rollback:** old mappings can be restored or old destinations drained without destroying publication trails.

In integration tests, use an appropriate test transport or test broker to confirm messages actually reach the destination. Merely asserting that a send method was called is insufficient when failures can happen in serialization, connectivity, delivery acknowledgements, or consumers.

## 10. Observing and governing changes

Before and after changes, monitor at least these metrics:

| Metric | Operational meaning |
|---|---|
| External publication count | Number of publications created or sent by target |
| Incomplete publication count | Volume of unfinished outbound work |
| Oldest incomplete age | Longest wait duration of any pending publication |
| Retry count by target | Targets or destinations experiencing recurring errors |
| Delivery latency | Time from event creation to successful send |
| Consumer lag | Gap between published messages and processed messages |
| Exhausted/manual-review count | Publications requiring human intervention |

Logs should include event ID, publication ID, logical target, destination, listener, attempt number, correlation ID, and error code. Never log credentials, tokens, or sensitive payloads. During migrations, attach a change/cutover tag so logs from the same rollout can be queried together.

Alerts should trigger on publication age and backlog trends rather than a single send error. An isolated failure may recover automatically; growing backlogs or aging publications breaching SLAs signal the need for action.

## 11. Checklist before disabling or changing

Before deploying, confirm:

- Whether the change scope is one event type, one target, one destination, one environment, or all outbound.
- Which consumers depend on the event and who owns each consumer.
- How existing incomplete publications will be handled.
- Whether event IDs and idempotency keys suffice to guard against redelivery.
- Whether logical targets and physical destinations are hardcoded inside the event contract.
- Whether the change halts internal listeners or post-commit business workflows.
- Whether the retry coordinator recognizes the paused state and avoids tight retry loops.
- Whether metrics, alerts, runbooks, and a rollback plan exist.
- Whether criteria for completing migration and retiring the old destination are clear.

Disabling or changing externalization is an integration boundary change. By keeping internal events stable, managing targets and destinations intentionally, preserving incomplete publications, and requiring consumers to handle duplicates safely, an application can change its event receivers while maintaining consistency and resilience across Spring Modulith module communication.
