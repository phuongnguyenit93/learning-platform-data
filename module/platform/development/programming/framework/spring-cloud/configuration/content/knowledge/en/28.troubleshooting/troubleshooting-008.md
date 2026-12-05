# Bus Events Not Propagating Due to Duplicate IDs, Wrong Destination, or Broker Disconnection

Spring Cloud Bus uses a message broker to broadcast events such as configuration refreshes across Spring Boot instances. When calling `/actuator/busrefresh` fails to update some applications, the cause usually lies in one of three layers: **duplicate Bus service IDs, mismatched routing destinations, or producers/consumers unable to connect to the broker**.

To diagnose accurately, separate three easily confused concepts:

- **Bus service ID** (`spring.cloud.bus.id`): identifies an instance so the Bus knows the sender origin and target recipient.
- **Event destination**: a routing pattern in endpoints such as `/actuator/busrefresh/{destination}`, determining which instance or group of instances processes the event.
- **Broker destination** (`spring.cloud.bus.destination`): the external topic/destination name used by Spring Cloud Bus and the binder to exchange messages.

An HTTP success response from the endpoint does not prove the event reached every consumer. Check IDs, routing, broker connectivity, event traces/acks, and refresh outcomes on each instance.

## 1. Spring Cloud Bus Event Propagation Flow

Spring Cloud Bus builds on Spring Cloud Stream and a broker binder such as RabbitMQ or Kafka. The instance receiving the Bus endpoint call creates a remote application event; the binder sends the event through the broker; other instances receive the message and check origin/destination before processing it.

```mermaid
sequenceDiagram
    participant O as Operator
    participant A as Instance A
    participant B as Broker
    participant C as Instance B
    participant D as Instance C
    O->>A: POST /actuator/busrefresh
    A->>B: Publish RefreshRemoteApplicationEvent
    B-->>A: Deliver event
    B-->>C: Deliver event
    B-->>D: Deliver event
    Note over A,D: Each instance checks service ID and destination
    C->>C: Refresh Environment / beans
    D->>D: Refresh Environment / beans
```

Steps can fail independently:

1. The endpoint is not exposed or the request is rejected by Spring Security.
2. The sending instance fails to create the event or publish the message.
3. The broker receives the message, but consumers are not subscribed to the right destination.
4. Consumers receive the message but ignore it because the origin ID matches their local ID or the destination does not match.
5. The event is processed, yet Config Client fails to fetch new configuration.
6. The Environment changes, yet beans are not rebound/recreated according to their lifecycle.

Therefore, pinpoint which step the event stops at rather than checking only the HTTP endpoint.

## 2. Cause 1: Duplicate Bus Service IDs

Every instance participating in the Bus needs a unique service ID. It can be configured directly via `spring.cloud.bus.id`. If unset, Spring Cloud Bus builds an ID from environment metadata, usually in the form:

```text
app:index:id
```

Where:

- `app`: application name, usually taken from `spring.application.name`.
- `index`: instance index, taken from platform instance index, `spring.application.index`, local/server port, or a default value.
- `id`: platform-provided instance ID or a random value.

Exact fallback ordering can vary by runtime environment and version. When overriding `spring.cloud.bus.id`, ensure the value remains unique across all instances participating in the Bus.

### Why Do Duplicate IDs Cause Events to Be Ignored?

The Bus must avoid re-processing events emitted by the instance itself. It compares the sender's origin service ID with the receiving instance's service ID. If multiple instances share the same ID, one instance may treat an event emitted by another instance as its own and ignore it. As a result, the event is skipped on instances with duplicate IDs.

For example, two replicas both have:

```yaml
spring:
  application:
    name: billing-api
  cloud:
    bus:
      id: billing-api:0
```

When A emits an event, B also identifies itself as `billing-api:0`. Loop prevention can cause B to drop the event. This commonly happens when a fixed `spring.cloud.bus.id` is placed in a shared configuration file used by every replica.

### How to Fix Duplicate IDs

Do not assign the same full ID to every replica. Give each instance a distinct identifying component, such as setting `spring.application.index` from the pod ordinal or platform instance index:

```yaml
spring:
  application:
    name: billing-api
    index: ${INSTANCE_INDEX}
```

If you need to override the Bus ID directly, generate a unique value per instance:

```yaml
spring:
  cloud:
    bus:
      id: ${spring.application.name}:${INSTANCE_INDEX}:${INSTANCE_ID}
```

`INSTANCE_INDEX` and `INSTANCE_ID` must be supplied uniquely per pod/VM, not as shared variables across the deployment. On Kubernetes, you can use the pod name or StatefulSet ordinal as a distinguishing component; on other platforms, use the platform instance ID. Never put a fixed static value in Config Server for all replicas.

### How to Verify

- Log `spring.application.name`, `spring.application.index`, `server.port`, and the Bus ID after context startup.
- Compare IDs across all running replicas.
- Check whether the ID is overridden by an environment variable, command-line argument, or Config Server.
- Emit a test event and confirm target instances do not treat the origin as themselves.

On Kubernetes, inspect individual pods instead of looking only at the Deployment manifest; identical configuration files do not guarantee all pods have the same or different instance IDs unless verified.

## 3. Cause 2: Event Destination Mismatch

The destination on a Bus endpoint is a routing pattern used to decide which instances handle the event. It is not the broker topic name.

Example endpoint targeting a specific service ID:

```bash
curl -X POST \
  http://localhost:8080/actuator/busrefresh/customers:9000
```

Destinations are matched using Spring's `PathMatcher`, with `:` as the path separator. You can use wildcards to target all instances of a service:

```bash
curl -X POST \
  http://localhost:8080/actuator/busrefresh/billing-api:**
```

The `billing-api:**` pattern targets instances whose service ID starts with `billing-api`, regardless of the trailing index/instance ID segments.

### Common Destination Mistakes

| Mistake | Consequence |
| --- | --- |
| Using a service name that does not match `spring.application.name`/ID | No instances match the target pattern |
| Using an old port after changing deployment | Routes to a service ID that no longer exists |
| Misplaced `:` or wildcard syntax | `PathMatcher` fails to match the right instances |
| Sending a destination targeting one replica when intending the whole service | Other replicas ignore the event |
| Using a full ID when actual IDs include extra segments | Exact match fails |

### Destination Verification Procedure

1. Retrieve the actual service ID of a replica from logs, Actuator, or secure traces.
2. Compare it with the destination in the request.
3. To target all replicas, use a service pattern such as `billing-api:**`.
4. Test a specific destination first, then test the service-wide wildcard.
5. Check traces/acks to see which instances received the event.

Do not guess the destination from the Deployment name. The destination must match the service ID Spring Cloud Bus actually registered.

## 4. Distinguish Event Destination From Broker Destination

`spring.cloud.bus.destination` configures the destination/topic name Spring Cloud Bus uses on the external middleware. It does not select the target service or instance of an HTTP event.

Example:

```yaml
spring:
  cloud:
    bus:
      destination: springCloudBus
```

If one group of instances publishes to topic `springCloudBus` while another group subscribes to topic `config-events`, they will not exchange events even when the broker is healthy.

Three settings to keep separate:

| Setting | Example | Purpose |
| --- | --- | --- |
| `spring.cloud.bus.id` | `billing-api:3:pod-abc` | Instance identifier |
| Event destination | `billing-api:**` | Routes the event to target services/instances |
| `spring.cloud.bus.destination` | `springCloudBus` | Topic/destination name on the broker |

When using Config First Bootstrap, Spring Cloud Bus documentation notes that `spring.cloud.bus.destination` should be placed in `bootstrap.yml`/`bootstrap.properties`; if placed in a refreshed source and reset, the Bus may revert to the default destination. With the modern Config Data API, verify the property source and lifecycle of this property after refresh in the version you use.

## 5. Cause 3: Producer or Consumer Disconnected From the Broker

Spring Cloud Bus uses a Spring Cloud Stream binder. Common starters are `spring-cloud-starter-bus-amqp` for RabbitMQ and `spring-cloud-starter-bus-kafka` for Kafka. The right binder must be on the classpath along with broker connection settings.

RabbitMQ typically uses:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /platform
```

Kafka typically uses:

```yaml
spring:
  kafka:
    bootstrap-servers: kafka-1.internal:9092,kafka-2.internal:9092
```

TLS, SASL, certificates, truststores, and credentials depend on the broker and binder. Do not check only hostname and port; verify DNS, network policies, TLS handshakes, authentication, authorization, vhosts/clusters, and topology.

### Signs of Broker Connection Errors

- Logs show `Connection refused`, timeouts, DNS resolution failures, or TLS handshake errors.
- RabbitMQ reports authentication failure, access refused, or inaccessible vhost/exchange.
- Kafka reports broker unavailable, metadata timeout, authentication/authorization errors, or consumer failing to join group.
- Producer fails to publish messages or the binder repeatedly reconnects.
- Consumers never receive events even though the publishing endpoint was called.

Check logs on both the sending instance and receiving instances. A producer connecting to the broker does not prove every consumer can connect; credentials, network policies, or DNS can differ across pod groups.

## 6. Check the Binder and Topology

Once broker reachability is confirmed, inspect the Spring Cloud Stream configuration:

- The right binder implementation is present in dependencies/classpath.
- Producers and consumers point to the same broker cluster and logical destination.
- RabbitMQ: exchange, queue, bindings, vhost, and configure/read/write permissions.
- Kafka: topic, partitions, consumer group, ACLs, and bootstrap metadata.
- Producer and consumer TLS/SASL/credentials are compatible.
- No active profile or environment variable overrides the broker destination.

With Bus, Spring Cloud Stream manages middleware bindings. Do not manually create an arbitrary queue/topic and assume Bus will automatically use it if binder/destination properties do not point there.

## 7. Use Tracing and Acknowledgements to Find Which Instances Received the Event

Spring Cloud Bus can trace `RemoteApplicationEvent`s with:

```yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true
```

When a `TraceRepository` is present, traces can display emitted events and acknowledgements from service instances. Tracing helps distinguish:

- Event was never emitted.
- Event was emitted, but no ack was received from consumers.
- Consumers acked, yet the application still lacks the expected configuration values.

You can handle acks via `@EventListener` for `AckRemoteApplicationEvent` and `SentApplicationEvent` if your application needs custom telemetry. Confirm ack support is enabled in your configuration and version.

Example trace details might include:

```json
{
  "signal": "spring.cloud.bus.ack",
  "type": "RefreshRemoteApplicationEvent",
  "id": "event-id",
  "origin": "billing-api:8080",
  "destination": "billing-api:**"
}
```

Do not treat an ack as proof that business beans are now using the new value. An ack shows the event was received/processed by the Bus mechanism; you still must verify Config Client's Environment, refresh result, and bean lifecycles.

Traces can contain application names, instance IDs, and destinations. Expose trace/Actuator endpoints only on protected management networks; never record secrets or full configuration in traces.

## 8. Diagnose From the Outside In

Follow these steps sequentially to isolate the issue quickly:

### Step 1: Check Endpoint and Access Permissions

```bash
curl -i -X POST \
  http://config-client:8080/actuator/busrefresh
```

If you receive 404, check Actuator dependencies and exposure:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

If you receive 401/403, check Spring Security, authentication, and authorities for the endpoint. Do not open Bus endpoints publicly just to debug.

### Step 2: Confirm Bus Is Enabled

Check starter dependencies and properties:

```yaml
spring:
  cloud:
    bus:
      enabled: true
      refresh:
        enabled: true
      env:
        enabled: true
```

If an application disabled Bus or the refresh event listener, the endpoint will not produce the expected effect.

### Step 3: Compare Instance IDs

Collect the Bus ID of every replica and look for duplicates. Specifically check for overrides on `spring.cloud.bus.id` or `spring.application.index` shared across all replicas.

### Step 4: Check Event Destination

Compare the request destination against actual service IDs. Use a pattern like `service-name:**` when targeting all instances of a service.

### Step 5: Check Broker Destination and Connectivity

Compare `spring.cloud.bus.destination`, binder, broker endpoints, credentials, and topology across producers and consumers. Read reconnect logs on each instance.

### Step 6: Check Event Traces and Acks

Enable tracing in a protected environment and inspect event ID, origin, destination, and which instances acked. If acks are missing, revisit IDs, routing, and the broker.

### Step 7: Check Config Server and Config Client

If consumers received the event yet values did not change, call Config Server directly with the right application/profile/label. Then verify whether the client fetched the new revision, whether `Environment` updated, and whether beans rebound/refreshed.

## 9. Symptom and Cause Matrix

| Symptom | Priority Cause to Check | Evidence to Look For |
| --- | --- | --- |
| Only the emitting instance sees the change | Consumers not receiving the event or duplicate IDs | Missing acks from other replicas; repeated IDs |
| No replicas receive the event | Producer publish failure or wrong broker destination | Broker connection errors; mismatched topic/exchange |
| One service updates, another service does not | Destination targets only one service or ACL/broker topology differs | Trace destination; consumer subscriptions |
| Only certain replicas ignore the event | Duplicate IDs on a subset of replicas or consumer disconnected | List of IDs and per-pod logs |
| Event arrives but refresh fails | Config Server error, wrong label, or Config Client cannot load source | Config fetch error, HTTP status, and revision |
| Event acked yet beans hold old values | Bean is not in refresh scope or does not rebind | New Environment with old beans/caches |
| After refresh, events revert to default broker destination | `spring.cloud.bus.destination` property was reset | Property source value before/after refresh |

## 10. Multi-Replica Deployment Example With Unique IDs

On Kubernetes, you can inject the pod name via the Downward API as the instance index:

```yaml
env:
  - name: INSTANCE_INDEX
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
```

Then configure Spring:

```yaml
spring:
  application:
    name: billing-api
    index: ${INSTANCE_INDEX}
```

Spring Cloud Bus can construct a service ID from the application name, index, and instance ID. This ensures every pod gets a distinct index segment. If you set `spring.cloud.bus.id` manually, verify the colon-separated format and guarantee uniqueness.

In local development, each instance can use a different port to differentiate itself. When running multiple instances on the same port or inside containers with identical internal ports, do not assume server port alone will produce unique IDs; provide an explicit index/instance ID.

## 11. Handling Broker Disconnections

During a broker outage:

1. Determine whether producers, consumers, or both lost connectivity.
2. Check broker health, DNS, routing, firewalls/network policies, TLS, and credentials.
3. Restore the broker or connectivity before re-emitting refresh events.
4. Verify binders reconnected and topology/consumer subscriptions are ready.
5. Send a test event to a narrow destination.
6. Check traces/acks and revisions on every instance.
7. If an instance was offline while an event was emitted, proactively run a catch-up refresh or restart/rollout per runbook once it returns.

Do not assume events emitted while the broker was offline are guaranteed to be replayed after broker recovery. Retention and redelivery depend on the broker, binder, topology, queues/topics, acknowledgements, and durability settings. For critical changes, reconcile actual revisions across clients and emit a catch-up refresh once the system stabilizes.

## 12. Verify the Difference Between Broker Destination and Event Route

Illustrative configuration:

```yaml
spring:
  application:
    name: billing-api
    index: ${INSTANCE_INDEX}
  cloud:
    bus:
      id: ${spring.application.name}:${INSTANCE_INDEX}:${INSTANCE_ID}
      destination: config-events
```

Where:

- `id` is the instance's unique identifier.
- `destination: config-events` is the shared middleware destination name across Bus nodes.
- When calling `/actuator/busrefresh/billing-api:**`, the path segment is the event route targeting all instances of service `billing-api`.

All nodes must share the broker destination `config-events` while having unique IDs. Do not change `destination` to `billing-api:**`; that is an event routing pattern, not a topic/exchange name.

If using Config First Bootstrap, place the broker destination in bootstrap configuration as recommended by Spring Cloud Bus documentation so the value is not reset during refresh. With the Config Data API, verify configuration and property sources after refresh in the version you use.

## 13. Secure Endpoints and Broker During Troubleshooting

Bus endpoints can broadcast commands that alter configuration across many instances. You should:

- Expose `busrefresh`/`busenv` only when genuinely needed.
- Require authentication and appropriate roles for operators/pipelines.
- Restrict management endpoints to internal networks or management interfaces.
- Protect the broker with TLS, credentials, and ACLs on exchanges/topics/queues.
- Never log passwords, tokens, or payloads containing secrets.
- Audit who triggered events, timestamps, destinations, and outcomes.
- Do not use `busenv` to modify secrets or sensitive data without controls.

## 14. Checklist for Fixing Non-Propagating Bus Events

- [ ] `/actuator/busrefresh` endpoint is exposed and callers are authorized.
- [ ] `spring-cloud-starter-bus-amqp` or `spring-cloud-starter-bus-kafka` matches the broker in use.
- [ ] `spring.cloud.bus.enabled` and `spring.cloud.bus.refresh.enabled` are not disabled.
- [ ] Every replica has a unique `spring.cloud.bus.id`.
- [ ] `spring.application.index`/instance ID is not shared unintentionally.
- [ ] Event destination matches the target service ID or wildcard.
- [ ] `spring.cloud.bus.destination` is identical across all nodes participating in the Bus.
- [ ] Producers and consumers connect to the broker, authenticate, and hold required permissions.
- [ ] Broker topology and binder are properly configured.
- [ ] Traces/acks confirm which instances received the event.
- [ ] Config Server returns the right application/profile/label/revision.
- [ ] Config Client Environment and beans actually reflect the new values.
- [ ] Catch-up refresh procedures exist for offline instances or missed events.

## 15. References

- [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html): service ID structure, destination paths, and uniqueness requirements.
- [Spring Cloud Bus — Configuration](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html): broker destination, tracing, and acknowledgements.
- [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html): `/actuator/busrefresh`, `/actuator/busenv`, and how to expose endpoints.
- [Spring Cloud Stream Reference](https://docs.spring.io/spring-cloud-stream/reference/): binders and middleware configuration.

When Bus events do not propagate, check in order: each instance's service ID, event destination, broker destination, and binder connectivity. Duplicate IDs can cause an instance to ignore an event as if it sent it; a wrong destination prevents matching; and a broker outage keeps messages from reaching consumers. After fixing, verify via traces/acks and revisions on every Config Client rather than relying solely on the HTTP response of the event-emitting endpoint.
