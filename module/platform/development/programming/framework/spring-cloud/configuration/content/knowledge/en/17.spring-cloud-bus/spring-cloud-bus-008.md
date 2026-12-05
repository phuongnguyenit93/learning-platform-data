# Delayed, Duplicate, or Missed Events and State Reconciliation

Spring Cloud Bus broadcasts events through a message broker so multiple Spring Boot instances receive notifications such as configuration refresh requests. In distributed environments, events can arrive late, be redelivered multiple times, or miss an instance. These situations do not necessarily mean centralized configuration is broken; they show that emitting a notification and each instance actually applying the configuration are two separate steps.

With default refresh events, the Bus primarily tells clients they need to re-fetch configuration. The real source of configuration remains Config Server and its backend. Therefore, safe operations require tracking both event delivery and the revision each instance is running, then reconciling and bringing drifted instances back to the desired state.

This lesson explains the causes and symptoms of delayed, duplicate, out-of-order, or missed events; how to observe them with Bus trace and broker metrics; how to design idempotent handling; and a reconciliation workflow to ensure instances converge on the same configuration version.

After this lesson, you will be able to:

- Distinguish sending an event, broker acceptance, instance receipt, and the application applying configuration.
- Diagnose delayed, redelivered, out-of-order, or unreceived events.
- Understand the limits of acknowledgements and the mechanism preventing an instance from reprocessing events it emitted itself.
- Design safe refreshes when the same notification is processed multiple times.
- Reconcile each instance's configuration revision against the desired state.
- Use Bus trace, broker metrics, retries, and dead-letter queues appropriate for your binder.
- Build a recovery procedure for instances that missed a refresh event.

## 1. A Bus Event Is a Notification, Not a Configuration Payload

Spring Cloud Bus uses Spring Cloud Stream and the corresponding binder to distribute messages via a broker such as RabbitMQ or Kafka. When an operator calls **POST /actuator/busrefresh**, the Bus emits a refresh event to instances within the target scope. This endpoint refreshes the `RefreshScope` cache and rebinds **@ConfigurationProperties** beans per Spring Cloud's mechanism. See [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html).

Remember that a refresh event is not a full snapshot of every property. It is a signal asking instances to reload configuration. Clients still pull data from Config Server using their configured application, profile, and label.

~~~mermaid
sequenceDiagram
    participant Op as Operator / Pipeline
    participant Bus as Spring Cloud Bus
    participant Broker as RabbitMQ / Kafka
    participant A as Instance A
    participant B as Instance B
    participant Config as Config Server

    Op->>Bus: POST /actuator/busrefresh
    Bus->>Broker: Publish refresh event
    Broker-->>A: Deliver event
    Broker-->>B: Deliver event
    A->>Config: Fetch configuration
    B->>Config: Fetch configuration
    Config-->>A: Environment / revision
    Config-->>B: Environment / revision
    A->>A: Refresh scope / rebind
    B->>B: Refresh scope / rebind
~~~

Therefore, distinguish the following states:

| State | Meaning |
|---|---|
| **Sent** | The emitting application sent the event and the Bus recorded the send action |
| **Broker accepted** | The broker accepted the message under the broker/binder acknowledgement mechanism |
| **Received / Bus ack** | An instance received the event and emitted a Bus acknowledgement |
| **Refresh completed** | The instance fetched configuration and completed the corresponding refresh process |
| **Applied and healthy** | Application components actually use the new revision and operate normally |

These states are not equivalent. A successfully sent event does not prove every instance received it. A Bus acknowledgement also does not by itself prove all new resources initialized cleanly or that the instance is ready to serve traffic.

## 2. Why Can Events Arrive Late?

A delayed event occurs when the time between publishing and instance processing exceeds expected thresholds. Common causes include:

- **Broker backlog:** a queue or topic has a large volume of queued messages waiting to be processed.
- **Consumer lag:** consumers process slower than messages are published to the broker.
- **Unstable network:** connections between applications and the broker drop and reconnect.
- **Overloaded instance:** CPU, thread pools, garbage collection, or I/O slow down the listener.
- **Slow refresh:** the instance receives the event on time, but calling Config Server, Git, or the config backend is slow.
- **Rebalance or rolling deployment:** consumers pause temporarily while instances restart or consumer groups rebalance.
- **Broker recovery:** broker failover, reconnects, or leader elections increase message delivery latency.

Identify at which stage the delay happens. If the broker has not delivered the message yet, investigate queue depth, consumer lag, and connectivity. If the instance received the event but the refresh drags on, inspect Config Server call latency, Git fetches, bean rebinding, resource teardown callbacks, and new target creation.

For instance, a cluster-wide refresh can cause many instances to call Config Server and the Git backend simultaneously. If the backend is overloaded, events are delivered on time yet application takes a long time. In that case, monitor both the broker and Config Server instead of merely increasing message retry counts.

## 3. Why Can Events Be Processed Repeatedly?

Some message brokers and binders support redelivery. Messages can be redelivered when a consumer finishes processing but the acknowledgement to the broker is lost, the consumer stops mid-processing, or a transient failure causes the broker to return the message to the queue. Producers may also resend when the previous attempt's outcome is unclear; operators might invoke the endpoint multiple times after seeing no response.

Common causes:

- A consumer processes the event but stops before acknowledging completion to the broker.
- Connection drops immediately after processing, leaving the broker unaware the consumer finished.
- Binder retry or redelivery configuration.
- A pipeline retries an HTTP request after a timeout even though the first publish succeeded.
- An operator resends the same request while uncertain of the previous outcome.
- Multiple systems emit refresh events for the same change.

Spring Cloud Bus includes a mechanism to detect events emitted by an instance itself so it avoids reprocessing them when they loop back from the message queue. This mechanism relies on the instance's service ID. It protects against self-origin event loops; it is not an exactly-once guarantee or a general deduplication mechanism for all duplicate events. Instance service IDs must be unique, or event routing and origin detection can fail. See [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html).

With default refresh events, duplicate processing typically causes the client to reload the same configuration state and refresh scope once more. If a new target was already created after the first refresh, a second refresh can evict that new target from the cache so another target is created on the next access. Thus, resource-closing callbacks and bean recreation logic must be safe when refreshes are triggered multiple times.

For custom events with business side effects—such as creating resources, sending notifications, or updating data—implement an idempotency key and deduplication at the application layer. Never rely on the broker or Bus delivering an event only once.

## 4. Out-of-Order Events

When multiple events are published close together, they may be processed in a different order than operators expect. Ordering guarantees depend on the broker, partitions, queues, concurrency, retries, and how instances consume messages. Never assume cluster-wide global ordering for all events.

Example:

1. The pipeline publishes an event for configuration revision R10.
2. Shortly after, the pipeline publishes an event for R11.
3. Instance A processes R10 first, then R11.
4. Instance B receives R11 first, while R10 is delayed and processed afterward.

With the default **RefreshRemoteApplicationEvent**, the event mainly asks the client to re-fetch configuration from Config Server. If both fetches read the same current config source, a late old event may still load the latest state. However, if a system sends custom events directly carrying old values or revisions and applies that payload, out-of-order delivery can revert the application to stale state.

Do not compare commit SHAs alphabetically to decide which revision is newer. A Git commit hash is an identifier, not a sequence number. If rollout ordering must be controlled, attach a monotonically increasing **generation** or sequence number to each configuration release.

Example rollout record:

~~~yaml
rollout:
  generation: 42
  application: order-service
  profile: prod
  label: main
  git-revision: 7d2f8c1
~~~

When an instance receives a refresh signal, it reads the current rollout state from a trusted coordination source. If the already-applied generation is equal to or newer than the target generation, the instance can skip duplicate work. If the desired generation is higher, the instance fetches configuration, verifies the revision, and records the new state.

The generation in this example is metadata managed by the deployment workflow; it is not a default field automatically added by Spring Cloud Bus to every refresh event.

## 5. Missed or Unprocessed Events

An instance can miss an event in these scenarios:

- The instance was not running or not connected to the broker when the event was published, while the queue/topic configuration does not retain messages for that consumer.
- Consumer group, queue binding, subscription, or retention is not configured for replay needs.
- The instance uses a destination or service ID that does not match the event target.
- Multiple instances accidentally share the same service ID, causing the Bus to misidentify origins or misroute.
- Broker ACLs, network policies, or credentials prevent the instance from subscribing.
- The consumer fails repeatedly and the message is dropped or routed to a dead-letter destination per binder configuration.
- The message expired past retention or the consumer offset already advanced past it.

You cannot assume an event will automatically replay simply because the broker is Kafka or RabbitMQ. Durability, retention, queue durability, consumer groups, acknowledgements, retries, and dead-letter behavior depend on both the broker and binder configuration. Inspect your environment's actual settings.

Spring Cloud Bus requires a unique service ID per instance. You can configure **spring.cloud.bus.id**; by default the ID is derived from application and instance metadata. When running multiple replicas outside a platform that auto-assigns indexes, supply a distinct index or ID for each instance. See [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html).

Illustrative per-replica identity example:

~~~yaml
spring:
  application:
    name: order-service
  cloud:
    bus:
      id: order-service:replica-1:pod-7f8c
~~~

This configuration is illustrative; identifier values must differ across replicas. Never share one static ID across all replicas.

## 6. Observing Events with Bus Trace

Spring Cloud Bus supports tracing events and acknowledgements. In current versions providing the **/actuator/bustrace** endpoint, you can enable:

~~~yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh,bustrace
~~~

Then read:

~~~text
GET /actuator/bustrace
~~~

Trace can record:

- Timestamp when the event was published.
- Event ID.
- Event type, such as **RefreshRemoteApplicationEvent**.
- Origin service.
- Destination.
- Acknowledgements from instances.

Current Spring Cloud Bus documentation uses **spring.cloud.bus.trace.enabled=true** and requires exposing the **bustrace** endpoint. Older versions may use different trace mechanisms or endpoints; check documentation for your project's release train. See [Spring Cloud Stream — Bus Configuration and Tracing](https://docs.spring.io/spring-cloud-stream/reference/bus/configuration.html).

Illustrative trace payload example:

~~~json
{
  "timestamp": "2026-11-27T10:15:00Z",
  "origin": "config-admin:8080",
  "destination": "order-service:**",
  "id": "4c2a4b8a-6d10-4a7a-a40a-ec4a0e2b1a90",
  "type": "RefreshRemoteApplicationEvent",
  "signal": "spring.cloud.bus.sent"
}
~~~

An instance receiving the event can emit a trace acknowledgement with the same event ID. From this, operators can identify which instances acknowledged receipt and which have not appeared in the trace.

However, a trace acknowledgement is only one signal in the processing chain. It does not replace verifying that the application fetched the right revision, recreated beans cleanly, and passed readiness checks.

By default in current versions, Bus trace uses **InMemoryTraceRepository**. In-memory data can be lost when an instance restarts and is unsuitable as a long-term audit log. If centralized querying or rollout audit trails are needed, supply an appropriate `TraceRepository` or forward trace events to a centralized observability system.

## 7. Combining Broker Metrics and Application Metrics

Bus trace reveals the event path at the Bus layer. Broker metrics help pinpoint delivery issues, while application metrics confirm the applied configuration state.

| Observability Layer | Metrics or Data to Track | Question to Answer |
|---|---|---|
| Publisher | Sent event count, publish errors, publish latency | Did the refresh command emit the event? |
| Broker | Queue depth, consumer lag, unacked, redeliveries, DLQ count | Are messages waiting, redelivered, or sent to DLQ? |
| Bus | Sent, ack, event ID, origin, destination, timestamp | Which instances received the event? |
| Config Client | Fetch duration, refresh success/failure, bind errors | Could the client fetch and process configuration? |
| Application | Applied generation/revision, apply timestamp, readiness | Which config is the instance using and is it healthy? |

Attach the following non-sensitive metadata to logs or metrics:

- Application, profile, label.
- Git commit SHA or config revision.
- Rollout generation.
- Event ID and origin.
- Instance ID.
- Timestamps for event receipt, refresh start, and apply completion.
- Success/failure outcome along with standardized error codes.

Never log the entire `Environment`, passwords, tokens, or private keys. If you need to verify a sensitive value, log only presence/absence or an irreversible fingerprint per security policy.

## 8. Designing Idempotent Processing

An idempotent operation can be executed multiple times without corrupting the final state. For configuration refreshes, the goal is that multiple events requesting the same state do not cause unnecessary side effects or leave stale resources behind.

A processing workflow should:

1. Identify target application/profile/label and desired generation.
2. Check the instance's current revision.
3. If the instance has already applied that generation, log duplicate/no-op.
4. If a newer revision is requested, fetch configuration from Config Server.
5. Verify the response matches the expected application, profile, label, and revision.
6. Apply the refresh; callbacks closing old resources must be safe under repeated calls.
7. Force creation or verification of new targets if needed.
8. Record the applied generation only after verification succeeds.

Pseudocode example for a custom event handler:

~~~java
public void handle(ConfigRefreshRequested event) {
    long desiredGeneration = rolloutState.currentGeneration();

    if (desiredGeneration <= appliedState.generation()) {
        return; // Duplicate event or state is already newer
    }

    refreshFromConfigServer();

    ConfigRevision fetched = configRevisionReader.currentRevision();
    if (!fetched.matches(rolloutState.expectedRevision())) {
        throw new IllegalStateException("Fetched revision does not match rollout");
    }

    verifyCriticalBeans();
    appliedState.markApplied(desiredGeneration, fetched);
}
~~~

This pseudocode illustrates the principle, not a handler to copy verbatim for default Spring Cloud Bus events. The default `RefreshRemoteApplicationEvent` does not carry a custom rollout generation automatically. To use generations, store rollout state in a coordination source or build an appropriate custom event/handler.

For custom events causing side effects, store processed event IDs or idempotency keys in a durable data store. Update processing state atomically alongside the side effect; storing event IDs only in memory is insufficient across instance restarts.

## 9. State Reconciliation When Instances Miss Events

Reconciliation is the process of comparing each instance's actual state against the desired configuration state, then correcting drift. This is a critical recovery mechanism because an event bus should not be the sole store of target state.

The desired-state source can be the deployment pipeline or a control plane storing:

- Rollout generation.
- Git commit SHA or backend revision.
- Application, profile, and label.
- Rollout start timestamp.
- List of instances expected to apply the change.

Each instance should report its actual state:

- Applied generation.
- Fetched revision.
- Timestamp of most recent successful refresh.
- Health status after recreating beans.
- Most recent error if refresh failed.

Example table:

| Instance | Desired generation | Applied generation | Revision | Status |
|---|---:|---:|---|---|
| order-0 | 42 | 42 | **7d2f8c1** | In sync |
| order-1 | 42 | 41 | **4ab31d0** | Needs reconciliation |
| order-2 | 42 | 42 | **7d2f8c1** | In sync |
| order-3 | 42 | 0 | None | Not applied |

In this example, `order-1` and `order-3` need attention. The pipeline should not see a published event and conclude the rollout is finished.

A reconciliation loop can consist of:

~~~mermaid
flowchart TD
    A["Read desired generation and revision"] --> B["Collect applied state from each instance"]
    B --> C{"All instances in sync?"}
    C -->|Yes| D["Mark rollout complete"]
    C -->|No| E["Identify missing or drifted instances"]
    E --> F["Check broker, Config Server, and refresh errors"]
    F --> G["Send targeted refresh or ask instance to self-reconcile"]
    G --> H["Verify revision and health"]
    H --> B
~~~

Reconciliation can be triggered in three ways:

- **At instance startup:** the client reads configuration and reports the applied revision before readiness flips to ready.
- **Periodically:** a controller or scheduled job compares desired/applied generations and requests a refresh on drift.
- **After incidents or rollouts:** the pipeline inspects every instance and re-emits events only to out-of-sync subsets.

Avoid aggressive polling loops that overload Config Server and the Git backend. Use bounded intervals, jitter, and backoff; refresh only when a genuine revision change is detected.

## 10. Retries, Dead-Letter Queues, and Replaying Messages

Retries help when errors are transient, such as Config Server timeouts or brief broker disconnects. However, infinite retries can trap failing messages, create backlogs, and delay other events.

A dead-letter queue/topic retains messages that remain unprocessable after exhausting retries. Specific settings depend on the binder:

- With the Kafka binder, DLQ must be explicitly enabled and consumers need a group; DLQ is not enabled by default. Once configured retries are exhausted, failing records can be routed to a dead-letter topic. See [Kafka Dead-Letter Topic Processing](https://docs.spring.io/spring-cloud-stream/reference/kafka/kafka-binder/dlq.html).
- With the Rabbit binder, DLQ and retry settings use binder-specific properties. Do not copy Kafka configuration verbatim to RabbitMQ.
- Some binders or configurations may drop failing messages, requeue them, or route to a DLQ. Check documentation for the binder in use instead of assuming identical behavior everywhere.

When replaying messages from a DLQ:

1. Identify event ID, origin, destination, and root error.
2. Distinguish transient errors from permanent errors.
3. Fix the underlying cause before replaying.
4. Limit replay attempts and record the operator executing them.
5. Check whether the event still matches the current desired generation.
6. If the event is stale, discard it and run reconciliation so the instance fetches the current state.
7. Verify applied revision and health after processing.

Never blindly replay an old event into an environment that has already moved to a newer revision. For default refresh notifications, re-fetching current state is usually better than trying to apply an old snapshot. For custom events carrying payloads, check the generation before applying.

## 11. How Routing and Service IDs Affect Reconciliation

Spring Cloud Bus uses service IDs to route events. Endpoints can target a specific instance or all instances of a service via destination patterns. Example:

~~~text
POST /actuator/busrefresh/order-service:9000
POST /actuator/busrefresh/order-service:**
~~~

The destination **order-service:**** targets instances of the service whose IDs match the pattern. Verify actual service IDs before emitting events; if IDs are not unique or patterns fail to match, some instances will skip messages. See [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html).

Correct routing does not replace reconciliation. An event sent to a service-wide pattern can still arrive late or miss an instance temporarily disconnected from the broker. The expected instance list must be reconciled against the list of instances reporting applied state.

## 12. Operational Workflow for a Configuration Rollout

An auditable workflow should follow these steps:

1. **Create revision:** the pipeline records the Git commit or config revision, application/profile/label, and incrementing generation.
2. **Verify Config Server:** call the environment endpoint to confirm Config Server serves the right revision before publishing events.
3. **Record desired state:** persist desired generation and revision in the orchestration system.
4. **Emit Bus event:** send the refresh event to the target service or instance; record the event ID.
5. **Monitor delivery:** inspect sent/ack entries in Bus trace and broker queue depth/consumer lag.
6. **Monitor apply:** each instance reports fetched revision, refresh duration, and health status.
7. **Reconcile:** locate instances missing acknowledgements, missing applied state, or running an old revision.
8. **Targeted recovery:** fix broker/Config Server issues, replay if appropriate, or trigger instance self-reconciliation.
9. **Confirm completion:** mark the rollout complete only when all in-scope instances reach the desired generation or are handled under an approved exception policy.

A single acknowledgement should not be the sole criterion for completing a rollout. Completion criteria should rely on each instance's actual configuration state and health.

## 13. Securing Endpoints and Operational Data

The **busrefresh**, **busenv**, and trace endpoints can have wide impact or expose operational metadata. Always:

- Expose only necessary endpoints.
- Protect them with authentication and authorization; restrict who can emit refreshes.
- Restrict destinations to prevent accidentally refreshing the entire system.
- Protect the broker with TLS, ACLs, and dedicated credentials.
- Never place secrets or sensitive configuration content inside custom events.
- Retain audit records for requester, timestamp, reason, event ID, and target scope.
- Restrict access to Bus trace and DLQs because metadata can reveal internal topology or service names.

Repeated refresh events can load Config Server and cause many targets to be destroyed and recreated. Manage event-publishing permissions with the same rigor as configuration deployment permissions.

## 14. Common Errors

| Symptom | Possible Cause | How to Check or Fix |
|---|---|---|
| Event sent yet an instance has no ack | Instance disconnected, wrong destination, or duplicate service ID | Inspect broker subscriptions, Bus trace, and per-replica IDs |
| Event arrives late | Queue backlog, consumer lag, or slow refresh | Compare sent/ack timestamps against broker and Config Server metrics |
| An instance refreshes multiple times | Redelivery, pipeline retry, or repeated operator calls | Correlate event ID, origin, and refresh logs; make processing idempotent |
| Instance acks yet still runs old revision | Ack reflects event receipt only; refresh/fetch may have failed | Check applied revision, refresh errors, and readiness |
| Some instances miss events after restart | Queue/topic retention or consumer group did not preserve position | Check durability, offsets, subscriptions, and replay policy |
| Old event arrives after new event | Concurrent publishes, retries, or differing processing order | Use monotonically increasing generations and always reconcile desired state |
| DLQ grows continuously | Consumer hits permanent errors or misconfigured retry policy | Inspect exceptions, fix root cause, then perform controlled replay |
| Rollout reports success while instances drift | Checked publish/ack only without checking applied state | Add per-instance and revision reconciliation |

## 15. Self-Check

1. Why must we distinguish event sent, broker accepted, instance acked, and configuration actually applied?
2. What causes can delay delivery of a refresh event?
3. Why does the Bus ignore events emitted by the origin itself yet still not guarantee exactly-once delivery for all events?
4. If two refresh events arrive out of order, why is a monotonically increasing generation more useful than comparing Git SHAs?
5. Why does a Bus acknowledgement not prove new target beans initialized cleanly?
6. How do the broker, binder, and consumer group affect the ability to replay missed events?
7. What data must be recorded to compare desired state against each instance's applied state?
8. When should you replay a DLQ versus discarding an old event and running reconciliation?
9. Why must service IDs be unique in a Bus deployment?
10. What condition should be used to mark a configuration rollout complete?

Set up a test environment with Config Server, two or three Config Client instances, and a broker. Emit a refresh event and simulate three scenarios: slowing down a consumer, sending duplicate requests, and temporarily disconnecting one instance from the broker. Record event ID, origin, destination, sent/ack timestamps, broker lag, and the revision each instance runs. Then restore connectivity and run reconciliation to bring every instance to the same generation. Finally, verify that duplicate events cause no unsafe side effects and that the rollout is marked complete only after each instance reaches the desired revision.

## References

- [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
- [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html)
- [Spring Cloud Stream — Bus Configuration and Tracing](https://docs.spring.io/spring-cloud-stream/reference/bus/configuration.html)
- [Spring Cloud Stream — Kafka Dead-Letter Topic Processing](https://docs.spring.io/spring-cloud-stream/reference/kafka/kafka-binder/dlq.html)
