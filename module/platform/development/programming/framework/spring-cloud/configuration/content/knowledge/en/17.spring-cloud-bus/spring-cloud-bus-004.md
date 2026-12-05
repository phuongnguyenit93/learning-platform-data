# POST /actuator/busrefresh and Remote Refresh Scope

## 1. Why Is busrefresh Needed?

When a Spring Boot application runs multiple instances, calling `POST /actuator/refresh` on one instance refreshes only that instance's configuration. Remaining instances keep their current `Environment` and bean state until they are individually refreshed or restarted.

Spring Cloud Bus solves broadcasting refresh signals to multiple applications connected to the same message broker. The `POST /actuator/busrefresh` endpoint publishes a refresh event across the Bus. Instances that receive the event and match the target scope refresh their own configuration.

For example, `payment-service` runs three instances behind a load balancer. After Config Server has picked up the new configuration, an operator can send one `busrefresh` request so all three instances receive the refresh signal, instead of calling each instance's endpoint separately.

`busrefresh` is a notification and refresh orchestration mechanism. It does not commit configuration to Git, does not automatically make Config Server fetch a new repository revision, and does not guarantee every bean in the application can be safely recreated.

## 2. Processing Flow from HTTP Request to Instances

```mermaid
flowchart LR
    O[Operator / pipeline] -->|POST /actuator/busrefresh| A[Bus-enabled application]
    A -->|RefreshRemoteApplicationEvent| B[(RabbitMQ / Kafka)]
    B --> C1[order-service instance 1]
    B --> C2[order-service instance 2]
    B --> C3[payment-service instance 1]
    C1 -->|refresh local Environment| S[Config Server]
    C2 -->|refresh local Environment| S
    C3 -->|refresh local Environment| S
```

General flow:

1. The operator calls the `busrefresh` endpoint on an application participating in the Bus.
2. The application publishes a `RefreshRemoteApplicationEvent` onto the message broker.
3. Registered applications receive the event from the broker.
4. Each instance checks whether the event's destination matches its Bus ID.
5. Targeted instances refresh their local configuration: updating `Environment`, rebinding `@ConfigurationProperties` beans, and clearing the `RefreshScope` cache.
6. `@RefreshScope` beans are recreated on the next invocation through their proxy.

The Bus distributes one event to many instances. Each instance still executes the refresh operation within its own process.

## 3. Preparing Dependencies and the Message Broker

Spring Cloud Bus uses Spring Cloud Stream to communicate with the broker. Common starters include RabbitMQ and Kafka:

```xml
<!-- Choose a binder matching your system's infrastructure. -->
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-amqp</artifactId>
</dependency>
```

Or using Kafka:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-kafka</artifactId>
</dependency>
```

Manage the Spring Cloud version with the BOM compatible with your project's Spring Boot version. Do not mix starter, Spring Cloud Stream, and Spring Boot versions from different release trains.

RabbitMQ configuration example:

```yaml
spring:
  application:
    name: payment-service
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
```

If using Kafka, configure bootstrap servers and authentication details according to the Kafka cluster policy:

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
```

Broker connection details must be provided via a secret store or managed environment variables. All instances must connect to the same Bus infrastructure and use compatible channel/binder configuration to receive the same events.

## 4. Exposing the busrefresh Endpoint

The application needs Spring Boot Actuator and the Spring Cloud Bus dependency. To expose the endpoint over HTTP, declare:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

Then send a POST to the endpoint:

```bash
curl -X POST http://payment-service:8080/actuator/busrefresh
```

This path is the Bus endpoint on the event-publishing application. It is not an endpoint on the Git provider or a Config Server configuration endpoint. The modern endpoint name is `busrefresh`; some older release trains used the hyphenated form `bus-refresh`, so check the documentation for the exact version deployed.

`management.endpoints.web.exposure.include` only controls which endpoints are exposed over HTTP. It does not configure authentication or authorization automatically. The endpoint must be protected via Spring Security, a gateway, or an appropriate administrative network.

## 5. Default Scope: Refreshing Every Instance on the Bus

When calling:

```bash
curl -X POST http://config-admin:8080/actuator/busrefresh
```

without specifying a destination, the event is sent to all eligible nodes participating in the Bus. Each instance receiving the event performs a local refresh.

This scope is useful when:

- A shared configuration change affects multiple services.
- Multiple applications share a property source or platform-wide configuration.
- Operators need to synchronize refreshes across the entire cluster after a release.

However, broadcasting across the entire Bus can cause many applications to query Config Server and reinitialize beans within a short window. If only one service is affected, target a narrower destination to reduce load and blast radius.

## 6. Targeting a Single Service or Instance via Destination

Spring Cloud Bus allows appending a destination to the endpoint path. The destination is matched against each instance's Bus ID using a `PathMatcher`, where `:` is the segment delimiter.

### Targeting a Specific Instance

Example:

```bash
curl -X POST http://config-admin:8080/actuator/busrefresh/customers:9000
```

Only the instance whose Bus ID matches `customers:9000` processes the event; other instances receive the message but ignore it because the destination does not match.

### Targeting All Instances of a Service

You can use a wildcard:

```bash
curl -X POST http://config-admin:8080/actuator/busrefresh/payment-service:**
```

The `payment-service:**` pattern targets every instance whose service ID starts with `payment-service`, regardless of subsequent identifier segments.

For example, if an application runs three instances with Bus IDs:

```text
payment-service:8080:instance-a
payment-service:8081:instance-b
payment-service:8082:instance-c
```

then the destination `payment-service:**` can match all three instances. Verify your system's actual Bus IDs before using patterns in production.

## 7. Bus IDs Must Be Unique

Each instance on the Bus needs a distinct ID so events are routed and processed properly. The default ID is generated from environment metadata, typically taking the form:

```text
app:index:id
```

Where:

- `app` is usually taken from `spring.application.name` or the platform-provided application name.
- `index` may come from the instance index, `spring.application.index`, server port, or a default value.
- `id` may come from a platform instance ID or a random value.

You can configure `spring.cloud.bus.id` when explicit control over the identifier is needed. When setting custom IDs, ensure every instance has a unique value. If multiple instances share the same ID, the Bus's duplicate-processing prevention mechanism may cause some instances to skip events unexpectedly.

Example setting a distinct index per instance:

```yaml
spring:
  application:
    name: payment-service
    index: ${INSTANCE_INDEX:0}
```

The `INSTANCE_INDEX` value must differ across instances of the same service. In Kubernetes, you can use a StatefulSet ordinal or a platform-assigned instance identifier; avoid using a static value shared by all replicas.

## 8. What Does busrefresh Do on Each Instance?

The `/actuator/busrefresh` endpoint corresponds to refreshing configuration across multiple instances. In Spring Cloud Bus, this operation:

- Refreshes property sources from the client's configuration source.
- Updates the local Spring `Environment`.
- Rebinds beans managed with `@ConfigurationProperties`.
- Clears the `RefreshScope` cache, destroying old target beans so new targets are created on the next call through their proxy.

This does not mean every singleton bean is recreated. Beans outside `RefreshScope` or third-party resources that do not support reconfiguration may retain old state. Some changes still require a restart.

For `@RefreshScope` beans, invalidation and recreation happen at two separate times. After the refresh event is processed, the old target is evicted from the cache. The new target is typically created lazily on the next access via its proxy.

## 9. Distinguishing refresh, busrefresh, and busenv

The three endpoints serve different purposes:

| Endpoint | Scope | Primary Effect |
|---|---|---|
| `POST /actuator/refresh` | One client instance | Reloads configuration and refreshes beans on that single instance. |
| `POST /actuator/busrefresh` | All instances or selected destination | Publishes an event so target instances refresh their configuration. |
| `POST /actuator/busenv` | All instances or selected destination | Publishes a key/value update into target nodes' `Environment`. |

`busenv` accepts a payload such as:

```json
{
  "name": "feature.preview-enabled",
  "value": "true"
}
```

`busenv` is not equivalent to re-reading a Git commit. If the goal is to fetch updated property sources from Config Server, use `busrefresh`. If the goal is to push a direct key/value change over the Bus, `busenv` is a separate endpoint and requires strict protection policies.

## 10. busrefresh Does Not Update Git or Config Server's Cache

Before publishing `busrefresh`, confirm Config Server already sees the new revision. The proper sequence is:

1. Commit and push configuration to the right repository/branch/tag.
2. Wait for Config Server to fetch Git per `refresh-rate` or run the configured sync mechanism.
3. Query the Config Server endpoint by application/profile/label to confirm the new value.
4. Send `POST /actuator/busrefresh` to the desired instance scope.
5. Verify clients receive the event, reload configuration, and apply the change.

If Config Server still returns old values, clients will receive `busrefresh` and simply reload the old values. Therefore, do not use `busrefresh` to fix an issue that actually lies in Git fetching or label resolution.

Similarly, if a client pins its label to a fixed tag or commit, `busrefresh` continues fetching that exact label. Bus events do not switch labels to a new release automatically.

## 11. The Bus Is Asynchronous: HTTP Success Does Not Mean Every Node Has Finished Refreshing

The Bus sends events through a message broker. A successful publish and all instances completing processing are two separate states.

A successful HTTP response indicates that the endpoint accepted/processed the request to emit the event according to the version's behavior. It is not a synchronous confirmation that every client has:

- Received the message.
- Called Config Server successfully.
- Rebound configuration successfully.
- Instantiated a new target when accessed.
- Completed post-refresh business verification.

Instances that are down, disconnected from the broker, network-partitioned, or excluded by destination will not process the event like healthy active instances. You must monitor the broker, consumer status, and client-side refresh outcomes.

For critical changes, include a post-refresh verification step, such as checking metrics, logs, health indicators, or a safe business request to each instance.

## 12. Tracing Events and Confirming Instance Receipt

Spring Cloud Bus supports event tracing. You can enable:

```yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true
```

When the environment provides a suitable `TraceRepository`, sent events and acknowledgements can be observed to see which node emitted an event, its destination, and which instances sent an ack. In some Actuator versions or configurations, the trace endpoint may not be enabled by default; check observability capabilities for your exact release train.

In addition to tracing, monitor:

- Broker connections and consumer lag/queue depth.
- Counts of published and received events.
- Bus ID and destination of each event.
- Errors when clients fetch from Config Server or rebind configuration.
- Errors recreating `@RefreshScope` beans on the first access after refresh.
- Time elapsed from event publication until all instances report the new state.

You can listen for events such as `AckRemoteApplicationEvent` or `SentApplicationEvent` to integrate acknowledgements into your monitoring system. An ack proves a node processed or acknowledged the event at the Bus level; business health checks are still needed to confirm the application actually works with the new configuration.

## 13. Securing the busrefresh Endpoint and Broker

`busrefresh` can alter the behavior of many applications in a single call. If the endpoint is exposed, unauthorized callers could repeatedly trigger refreshes or force all clients to hit Config Server and recreate resources simultaneously.

Apply these safeguards:

- Expose `busrefresh` only on applications that need to publish events.
- Protect the endpoint with authentication and authorization; allow only authorized service accounts or operators.
- Restrict access to the administrative network or through a gateway with appropriate policies.
- Protect RabbitMQ/Kafka with TLS, authentication, ACLs, and least-privilege publish/consume permissions.
- Do not allow every application to publish every event type if the architecture can restrict permissions by channel/topic.
- Audit refresh frequency, caller, destination, and outcome.
- Do not log secrets or full configuration payloads.

For changes affecting a single service, target a narrow destination instead of broadcasting across the entire Bus. This reduces blast radius and concurrent load.

## 14. Common Errors and Troubleshooting

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `POST /actuator/busrefresh` returns 404 | Endpoint not exposed, missing Actuator/Bus dependency, or path differs by version. | Check dependencies, exposure configuration, and release train endpoint name. |
| HTTP succeeds but client config does not change | Broker did not deliver event to client, client not on Bus, or Config Server still serves old value. | Check broker, Bus connectivity, tracing, and Config Server endpoint. |
| Only a few instances refresh | Destination mismatch, instance disconnected from broker, or duplicate Bus IDs. | Inspect Bus IDs, destinations, consumers, and per-replica health. |
| Service destination called but no instance receives | Pattern error or actual service ID differs from expected. | Check actual Bus IDs and use the matching path matcher pattern. |
| Client refreshes but bean still uses old value | Bean is not `@RefreshScope`, singleton copied the value, or library holds old resources. | Check rebinding, proxies, internal caches, and whether restart/reconfigure is needed. |
| Bean fails on first request after refresh | New target is created lazily and constructor/`@PostConstruct` fails. | Inspect target initialization logs, roll back config, or restore dependencies. |
| All clients overload Config Server simultaneously | Full Bus broadcast causes many nodes to fetch at once. | Target service destinations, stagger rollouts, or tune cache/fetch policies. |
| Broker has message but client does not process | Consumer error, security ACL, wrong binder, or mismatched message destination. | Check broker logs, binder configuration, permissions, and event tracing. |

When investigating, verify in order: whether Config Server returns the right value, whether the Bus endpoint published, whether the broker received the message, whether instances have matching Bus IDs/destinations, whether client refresh succeeded, and whether new beans were instantiated cleanly.

## 15. Recommended Operational Workflow

1. Review and merge configuration changes; record repository, commit, application, profile, and label.
2. Confirm Config Server fetched the new revision via its configuration endpoint.
3. Choose the refresh scope: entire Bus, one service, or one instance.
4. Verify target instances are online and have unique Bus IDs.
5. Send `POST /actuator/busrefresh` with the appropriate destination.
6. Monitor broker events, acks/tracing, and client refresh logs.
7. Verify rebound properties, refresh-scoped beans, and business health.
8. If an instance missed the event or a new target fails, handle that instance individually or perform a planned restart.
9. Record caller, timestamp, destination, commit/label, and verification outcome for auditing.

For high-risk changes, refresh one test instance or service first, verify behavior, and then expand the scope.

## 16. Hands-On Lab

### Step 1: Connect Two Instances to the Bus

Run two instances of `payment-service`, add `spring-cloud-starter-bus-amqp` or `spring-cloud-starter-bus-kafka`, configure the broker, and ensure both instances have distinct Bus IDs.

**Expected result:** both instances connect to the broker and can receive Bus events.

### Step 2: Expose busrefresh

Add Actuator and configure `management.endpoints.web.exposure.include` to include `busrefresh`. Protect the endpoint with your test environment's security policy.

**Expected result:** `POST /actuator/busrefresh` is exposed and only authorized identities can invoke it.

### Step 3: Broadcast Across the Entire Bus

Change a property in Git, verify Config Server returns the new value, and invoke `busrefresh` without a destination.

**Expected result:** both instances receive the event and refresh `Environment`.

### Step 4: Target One Service or Instance

Start another service as well, then call destination `payment-service:**`. Verify that only the selected payment instances process the event. Next, test targeting a specific instance destination.

**Expected result:** understand the difference between broadcast, service-level targeting, and instance-level targeting.

### Step 5: Verify Target Beans and Acknowledgements

Create a `@RefreshScope` bean exposing an instance ID, enable Bus trace if supported in your environment, trigger `busrefresh`, and invoke the bean on each instance.

**Expected result:** confirm old targets are invalidated, new targets are created upon access, and events/acks are observable at the Bus level.

### Step 6: Failure Drill

Stop one consumer or use a mismatched destination in the test environment. Observe the difference between the HTTP response, broker delivery, and actual refresh state.

**Expected result:** know how to distinguish a successful publish from all instances having applied the configuration.

## 17. Self-Check

1. How does `POST /actuator/busrefresh` differ from `POST /actuator/refresh` in scope?
2. Which component does the Bus use to distribute events between instances?
3. When no destination is specified, to what scope is a `busrefresh` event sent?
4. How do you target all instances of a single service?
5. What is the role of Bus ID and why must it be unique?
6. What does `busrefresh` do to the `RefreshScope` cache and `@ConfigurationProperties`?
7. Why doesn't `busrefresh` automatically update Git or Config Server's cache?
8. Does HTTP success prove all clients have finished refreshing?
9. How can you observe events and acknowledgements?
10. How does `busenv` differ from `busrefresh`?
11. When should you target one service instead of broadcasting to the entire Bus?

After completing this lab, you can use `POST /actuator/busrefresh` to refresh configuration remotely, choose the right scope across the whole Bus/service/instance, verify Bus IDs, and track event processing results on each node.

## References

- [Spring Cloud Bus – Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html): `busrefresh`, `busenv`, and effects on `RefreshScope`/`ConfigurationProperties`.
- [Spring Cloud Bus – Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html): destination, Bus ID, and routing to services/instances.
- [Spring Cloud Bus – Quickstart](https://docs.spring.io/spring-cloud-bus/reference/quickstart.html): RabbitMQ/Kafka binders and how to enable the Bus.
- [Spring Cloud Bus – Configuration and Tracing](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html): event tracing and acknowledgements.
