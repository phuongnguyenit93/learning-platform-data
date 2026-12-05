# Distinguishing `busrefresh` from `busenv` and Change Persistence

Spring Cloud Bus enables multiple Spring Boot instances to exchange events over a message broker such as RabbitMQ or Kafka. In configuration management, two commonly used endpoints are `/actuator/busrefresh` and `/actuator/busenv`. Despite their similar names, they solve different problems: `busrefresh` instructs instances to refresh configuration and refreshable beans; `busenv` sends a key/value pair to update the running `Environment`.

The most important difference lies in where values are stored. `busenv` makes a local, temporary change in each application's memory; it does not write to Git, Config Server, or a parameter store. `busrefresh` also does not write configuration back to the backend: it instructs applications to reload configuration from their configured source. For a change to survive an instance restart, update the canonical configuration source first and then issue a refresh command.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of Spring Cloud Bus and the message broker in distributing events.
- Distinguish the effects of `/actuator/busrefresh` and `/actuator/busenv`.
- Determine which changes are persisted in Git or a parameter store and which exist only in process `Environment` memory.
- Send events to all instances, a single service, or a specific instance.
- Verify event delivery, effective values, and refresh status across nodes.
- Design workflows for updates, emergency overrides, rollback, and securing Bus endpoints.

## How Does Spring Cloud Bus Transmit Events?

Spring Cloud Bus connects applications in a distributed system through a broker. Each instance joining the Bus has its own identifier; when one instance publishes an event, the broker delivers it to nodes matching the destination. Receiving nodes then execute the corresponding action.

```mermaid
flowchart LR
    O[Operator or automation] -->|POST busrefresh / busenv| A[Issuing instance]
    A --> B[Spring Cloud Bus]
    B <--> Q[(RabbitMQ or Kafka)]
    Q --> C[order-service instance 1]
    Q --> D[order-service instance 2]
    Q --> E[inventory-service instance]
    C --> F[Environment / RefreshScope]
    D --> G[Environment / RefreshScope]
    E --> H[Environment / RefreshScope]
```

To enable the Bus, an application adds an appropriate transport starter—typically `spring-cloud-starter-bus-amqp` or `spring-cloud-starter-bus-kafka`—and configures the broker. If HTTP endpoints need to be invoked, the application also needs Spring Boot Actuator and must intentionally expose the endpoints. Because the Bus uses Spring Cloud Stream underneath, other binders can integrate according to the ecosystem and version in use.

Maven dependency example for RabbitMQ:

```xml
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

Let the Spring Cloud BOM manage versions compatible with Spring Boot. The broker must be available, instances must be able to connect, and appropriate authentication configuration must be used. The broker may handle message storage, acknowledgements, and redelivery depending on configuration, though that applies only to event transport. The Bus is still not a canonical configuration store and does not turn a runtime override into persisted configuration data.

## `busrefresh`: Refreshing Configuration and Refreshable Beans

Endpoint:

```text
POST /actuator/busrefresh
```

`busrefresh` publishes an event instructing receiving instances to run the refresh process. This action corresponds to refreshing each application: refreshing reloadable property sources, clearing the `RefreshScope` cache, and rebinding `@ConfigurationProperties` beans per Spring Cloud's mechanism. Consequently, beans using refresh-scope proxies can instantiate new targets on their next invocation.

For example, the team updated the payment gateway timeout in Git:

```yaml
payment:
  gateway:
    connect-timeout: 4s
```

Once the commit is present on the branch/label served by Config Server, send:

```bash
curl -X POST http://order-service:8080/actuator/busrefresh
```

Receiving instances re-fetch configuration from their current source and label, then update supported components. `busrefresh` does not create commits and does not modify files in Git. If the backend still returns the old value, a refresh will not conjure the new value.

`busrefresh` also does not guarantee every bean in the application changes. Singleton beans holding their own snapshots or resources constructed from old configuration may retain old state. Those beans must be designed using `@RefreshScope`, proper rebinding, or a dedicated resource replacement mechanism.

## `busenv`: Updating a Key/Value in the Running Environment

Endpoint:

```text
POST /actuator/busenv
```

The endpoint accepts JSON containing a property name and new value:

```json
{
  "name": "orders.max-items",
  "value": "25"
}
```

Example sending a change to instances participating in the Bus:

```bash
curl -X POST http://order-service:8080/actuator/busenv \
  -H "Content-Type: application/json" \
  -d '{"name":"orders.max-items","value":"25"}'
```

`busenv` updates `Environment` on target instances using a high-priority runtime property source. An environment change event is published so supported components can react—for example, `@ConfigurationProperties` beans are rebound by Spring Cloud Context.

The key point to remember is that this change exists only in process memory. `busenv` does not call Config Server to store the value, does not write to Git, and does not update a parameter store. The `EnvironmentManager` documentation describes this type of change as local but volatile, added to a high-priority property source in `Environment`.

Because `busenv` is not equivalent to refreshing scope, do not assume every `@RefreshScope` target has its cache evicted solely from a `busenv` event. If a refresh-scoped bean must be recreated from the newly changed value, run an appropriate refresh step and verify the result on the exact Spring Cloud version in use.

## Comparing the Two Endpoints

| Criterion | `busrefresh` | `busenv` |
|---|---|---|
| Purpose | Instruct instances to refresh configuration and supported beans | Inject a key/value pair into the running `Environment` |
| Input data | Usually no body required; applications reload their current config source | Property name and new value in POST body |
| Primary effect | Refresh property sources, clear `RefreshScope` cache, rebind `@ConfigurationProperties` | Add/update runtime value in a high-priority property source; emit environment change event |
| Writes to Git/Config Server | No | No |
| Persistence | Depends on saved configuration source; refresh only reloads that source | Volatile; does not persist as a durable change in the backend |
| On instance restart | Canonical values are reloaded from the config source | Runtime override is lost unless saved separately in another source |
| Suitable scenario | Distributing changes already committed to the canonical config source | Temporary, controlled override for an operational incident |

Do not use `busenv` as a long-term configuration release workflow. It is useful for intentional runtime operations, but if a value must survive restarts or apply to future new instances, write the change into the canonical configuration source.

## Persistence: Canonical Source, Events, and Runtime State

In a Config Server architecture, keep these three layers distinct:

1. **Canonical configuration source:** Git, object storage, or a parameter service. This stores reviewed, versioned values reused when instances start.
2. **Bus events:** messages telling instances to refresh or update a property. The broker transports events; an event itself is not a configuration release.
3. **Runtime Environment:** the in-memory set of property sources in each instance. `busenv` adds overrides to this layer; `busrefresh` requests reloading the config source and refreshing beans via supported mechanisms.

```mermaid
flowchart TD
    G[Git / parameter store] --> C[Config Server]
    R[POST busrefresh] --> Q[(Message broker)]
    V[POST busenv key/value] --> Q
    Q --> I[Config Client instances]
    I -->|busrefresh: re-fetch source| C
    C --> E[Environment and RefreshScope]
    I -->|busenv: add volatile override| E
    E --> P[Beans consuming config]
```

### Example 1: Durable Change

The team wants to change the payment timeout from 3 seconds to 4 seconds for all production instances:

1. Edit `order-service-prod.yml` in the configuration repository.
2. Open a pull request, review, and run YAML/validation checks.
3. Merge the commit into the branch or tag used by Config Server.
4. Confirm Config Server returns 4 seconds for the target application, profile, and label.
5. Send `POST /actuator/busrefresh` so running instances load the new configuration.
6. Verify each instance received the value and related beans/resources applied it.

The 4-second value is stored in Git, so newly launched instances afterward also receive it. The Bus simply helps already-running instances update faster.

### Example 2: Temporary Runtime Override

During an incident, the team needs to temporarily disable a feature:

```json
{
  "name": "features.new-checkout.enabled",
  "value": "false"
}
```

Send via `busenv` so instances receive the override. This value can take effect immediately after the event is processed and relevant beans react. However, the Git file still holds the old value. Newly launched instances do not inherit the previous runtime override; when a process is replaced or restarted, the volatile change disappears.

After resolving the incident, the team must decide whether to keep or discard the change:

- If keeping it, update the feature flag in the canonical config source, review/commit, and run `busrefresh`.
- If it was only temporary, clear the override using the reset procedure supported for your version or a controlled restart; then confirm the effective value returns to the canonical source.

Do not assume calling `busrefresh` automatically removes overrides created by `busenv`. Because the override lives in a high-priority runtime property source, verify property source precedence and the reset behavior of your specific Spring Cloud version. Without a verified reset mechanism, restarting the instance is a clear way to clear volatile state, provided the canonical source already holds the desired value before restart.

## Targeting a Single Service or Instance

If no destination is specified, Bus events are typically broadcast to all matching nodes. You can narrow the event using the destination path segment:

```text
POST /actuator/busrefresh/order-service:**
POST /actuator/busenv/order-service:8081
```

The first example targets instances whose service ID matches `order-service:**`; the second targets one instance with ID `order-service:8081`. Destinations are matched by `PathMatcher` using `:` as the delimiter.

Each node must have a unique Bus ID to prevent events from being ignored or misrouted. The default ID is built from the application name and instance details such as port/index/instance ID. You can configure `spring.cloud.bus.id` when explicit identity control is required; in multi-replica environments, ensure every instance has a unique identifier segment.

Target a single service or instance only when the impact scope is clear. If a change affects all nodes sharing configuration, verify rollout safety and cross-version compatibility before broadcasting.

## Endpoint Configuration and Protecting Modification Privileges

Expose only the endpoints you need:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,busrefresh,busenv
```

This is an example for environments needing both endpoints; if `busenv` is not needed, omit it from the exposure list. Because these endpoints can alter runtime behavior across many instances, you should:

- Enable TLS over the network and authenticate callers.
- Separate authorization permissions for refresh operations from `Environment` modification operations.
- Allow access only from the administrative network or trusted automation systems.
- Audit caller, timestamp, endpoint, destination, and the modified property name.
- Never send passwords, tokens, private keys, or sensitive data via `busenv`; event payloads may traverse brokers, logs, and tracing systems.
- Protect RabbitMQ/Kafka with credentials, TLS, publish/consume permissions, and appropriate network policies.
- Avoid broadly exposing other Actuator endpoints such as `env`, `configprops`, or `shutdown` unless required.

`busenv` is especially sensitive because it can override a property with high precedence. Only authorized operators should use it, and every override should have a ticket/change record, justification, expiration time, and rollback step.

## Verifying Event Delivery and Effective Changes

A successful HTTP request only indicates that the endpoint on the issuing node accepted the request. It does not prove every instance received the event and applied the new value.

To trace Bus events, enable tracing in suitable environments:

```yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true
```

When a `TraceRepository` is present, tracing can record sent events and acknowledgements from instances. Depending on the Spring Boot version and tracing setup, the endpoint displaying traces may differ; inspect your application's telemetry rather than assuming a trace endpoint is always available.

Verification checklist:

1. Confirm the broker is healthy and instances are connected to the right destination/topic.
2. Record event ID, origin, and destination if tracing is enabled.
3. Check logs/acks from instances expected to receive the event.
4. For `busrefresh`, verify Config Server serves the expected commit/label and check the effective value on each instance.
5. For `busenv`, check the key/value in `Environment` and confirm the runtime property source takes precedence.
6. Exercise a business operation using that property to confirm actual behavior.
7. Identify unresponsive nodes and handle them separately; do not treat a successful broadcast as proof all nodes are synchronized.

## Testing Persistence

In a test environment, test at least these scenarios:

| Scenario | Outcome to Verify |
|---|---|
| Edit Git then send `busrefresh` | Running instances receive values from the new commit |
| Send `busenv` without editing Git | Running instances receive the override; repository remains unchanged |
| Launch a new instance after `busenv` | New instance fetches values from canonical source and does not inherit the volatile override |
| Restart an instance that received `busenv` | Runtime override disappears; startup value comes from reloaded config source |
| Send `busenv`, then `busrefresh` | Verify runtime property source and effective value separately; do not assume refresh removes override |
| Target one service or instance | Only nodes matching the destination process the event |
| Temporary broker outage | Observe unprocessed events, retry/ack behavior, and state after broker recovery |

Do not use real secrets in tests. For sensitive configuration, test only property names or dummy values and ensure logs do not print payloads.

## Recommended Operational Workflows

For standard configuration changes:

1. Edit the canonical configuration source (Git or parameter service).
2. Review, run validation checks, and publish a clear version/label.
3. Verify Config Server returns the expected value.
4. Send `busrefresh` to the appropriate instance scope.
5. Monitor event acknowledgements, effective values, and application health.
6. If errors occur, roll back the config source to a known-good commit/version and publish `busrefresh` again.

For emergency overrides:

1. Record justification, approver, key, value, and destination scope.
2. Evaluate whether `busenv` is suitable and does not touch secrets or immutable startup properties.
3. Send the override to the target service/instance and verify each node.
4. Set a time limit for the override and monitor behavior after applying.
5. Promote the change into a durable commit/version if keeping it; otherwise, reset or restart using a tested procedure.
6. Verify no unintended runtime overrides remain.

## Conclusion

`busrefresh` and `busenv` both distribute changes over Spring Cloud Bus, yet carry distinct semantics. `busrefresh` instructs instances to reload configuration from their current source, clear the `RefreshScope` cache, and rebind `@ConfigurationProperties`. `busenv` adds or updates a key/value in target instances' runtime `Environment`.

Changes made by `busenv` are volatile and are not saved to Git, Config Server, or a parameter store. The broker only transports events; it does not convert runtime overrides into persistent configuration. To ensure changes survive restarts, update the canonical configuration source, publish a version/commit, and send `busrefresh`. For emergency overrides, enforce auditing, limit scope, set an expiration, and maintain a tested reset procedure.

## References

- [Spring Cloud Bus – Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
- [Spring Cloud Bus – Quickstart and Brokers](https://docs.spring.io/spring-cloud-bus/reference/quickstart.html)
- [Spring Cloud Bus – Configuration and Tracing](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)
- [Spring Cloud Context – EnvironmentManager API](https://javadoc.io/doc/org.springframework.cloud/spring-cloud-context/3.1.9/org/springframework/cloud/context/environment/EnvironmentManager.html)
