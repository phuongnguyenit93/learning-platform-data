# The spring.cloud.bus.id Identifier and Duplicate ID Errors Across Instances

Spring Cloud Bus connects multiple Spring Boot application instances via a message broker to distribute events such as configuration refreshes. Each instance needs a service ID so the Bus can identify the origin, determine target recipients, and avoid reprocessing events emitted by that instance itself.

The `spring.cloud.bus.id` property lets you specify this identifier. The ID must be unique among instances participating in the Bus. If multiple replicas share the same ID, they can all treat an event as self-emitted and ignore it; as a result, the refresh command is published, yet target instances fail to process it as expected.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the role of `spring.cloud.bus.id` in instance identification and event routing.
- Describe the default ID structure `app:index:id` and the environment sources used to construct each segment.
- Distinguish an application's name from each replica's unique ID.
- Recognize why duplicate IDs cause the Bus to ignore events.
- Configure unique IDs when running locally, in containers, in Kubernetes, or on Cloud Foundry.
- Use destination patterns to send events to a single instance or all instances of a service.
- Diagnose duplicate ID errors and verify the effective IDs of running instances.

## 2. Why Does Every Instance Need a Bus ID?

A service may run multiple replicas to increase availability. For example, a system has three replicas of `order-service`:

```text
order-service instance A
order-service instance B
order-service instance C
```

All three connect to the same broker and subscribe to Bus events. When one instance publishes a refresh event, the message broker delivers it to subscribed instances.

The Bus needs to know:

- Which instance published the event.
- Which instance is the intended recipient if the event specifies a target destination.
- Which instance should ignore a message it emitted itself to avoid duplicate processing.

`spring.cloud.bus.id` is the service ID of a single instance. It is not simply a shared service name for all replicas. If every replica sets `spring.cloud.bus.id=order-service`, the Bus can no longer distinguish individual instances.

## 3. Default ID Structure

Each instance has a service ID. It can be set directly via `spring.cloud.bus.id`. If unset, Spring Cloud Bus constructs the ID from the environment in the form:

```text
app:index:id
```

The three segments mean:

| Segment | Preferred Source | Meaning |
| --- | --- | --- |
| `app` | `vcap.application.name`, if present; otherwise `spring.application.name` | Application/service name |
| `index` | `vcap.application.instance_index`, `spring.application.index`, `local.server.port`, `server.port`, then `0` | Index or port distinguishing the instance |
| `id` | `vcap.application.instance_id`, if present; otherwise a random value | Additional instance identifier |

A generated ID might look like:

```text
orders:2:7f3a91
```

Here `orders` is the application name, `2` is the instance index, and `7f3a91` represents the instance identifier segment. Exact values depend on the deployment environment.

The ID can be overridden using `spring.cloud.bus.id`. This value is expected to be a colon-separated (`:`) list of identifiers, ordered from least specific to most specific. The multi-segment structure allows destination patterns to target a group of instances or a single instance.

## 4. Distinguishing Application Name from Instance ID

`spring.application.name` is normally identical across replicas of the same service:

```yaml
spring:
  application:
    name: orders
```

That is expected because all three replicas belong to the `orders` service. However, the Bus ID must differentiate each replica. You can visualize this as:

| Replica | Application name | Instance index | Custom Bus ID |
| --- | --- | --- | --- |
| A | `orders` | `0` | `orders:0` |
| B | `orders` | `1` | `orders:1` |
| C | `orders` | `2` | `orders:2` |

Sharing the same application name lets the group of instances be recognized as one service. The index or specific ID lets the Bus distinguish each member.

Do not set a single static value for `spring.cloud.bus.id` in a shared configuration file loaded by every replica. Each instance's unique identifier must be supplied per instance by the deployment platform.

## 5. What Happens When Multiple Instances Share the Same ID?

Spring Cloud Bus must prevent an instance from reprocessing an event it published itself. The Bus checks the sender's service ID against the current instance's service ID. This check prevents duplicate processing for both the initial application event and messages received back from the broker.

If multiple instances share the same ID, the problem unfolds as follows:

1. Instance A publishes a Bus event with source ID `orders:0`.
2. The broker delivers the message to subscribed instances.
3. Instance A compares the source ID with its own ID and ignores the event because it originated from itself.
4. Instance B also has ID `orders:0`, so it likewise thinks the event was emitted by itself and ignores it.
5. Instance C, if sharing the same ID, ignores it as well.

As a result, the event was published and distributed by the broker, yet no replica performs the expected refresh.

```mermaid
sequenceDiagram
    participant A as Instance A (orders:0)
    participant Broker as Message Broker
    participant B as Instance B (orders:0)
    participant C as Instance C (orders:0)
    A->>Broker: Publish event (origin=orders:0)
    Broker-->>A: Deliver event
    A->>A: ID matches origin, ignore own event
    Broker-->>B: Deliver event
    B->>B: ID matches origin, mistakes for own event and ignores
    Broker-->>C: Deliver event
    C->>C: ID matches origin, mistakes for own event and ignores
```

This is why duplicate IDs produce confusing symptoms: publishing logs show no error, the broker is healthy, yet refreshes never reach the replicas.

## 6. Configuring Unique IDs with `spring.application.index`

The Spring Cloud Bus documentation recommends setting `spring.application.index` to a unique value per instance when running outside Cloud Foundry. This is a clean way to distinguish replicas using a platform-provided index.

Shared configuration example:

```yaml
spring:
  application:
    name: orders
    index: ${INSTANCE_INDEX}
```

If you do not set `spring.cloud.bus.id` manually, the Bus can use `spring.application.index` when building the `index` segment of the default ID. If you want an explicit, readable ID, you can set:

```yaml
spring:
  application:
    name: orders
    index: ${INSTANCE_INDEX}
  cloud:
    bus:
      id: ${spring.application.name}:${spring.application.index}
```

In this example, `INSTANCE_INDEX` must differ between replicas. Do not set a shared constant like `0` in a ConfigMap or configuration file used by all Pods.

If your custom ID contains only `application name` and `index`, then `index` itself must be unique. If you include an additional instance identifier segment, ensure that segment also differs across replicas. Do not place `:` inside a segment unless you want it interpreted as a delimiter between ID parts.

## 7. Configuration Across Deployment Environments

### Running Multiple Instances Locally

When running multiple processes on the same machine, pass different indexes:

```bash
java -jar orders.jar --server.port=8081 --spring.application.index=local-a
```

```bash
java -jar orders.jar --server.port=8082 --spring.application.index=local-b
```

Both processes share the same application name but have distinct instance indexes. With a custom ID formatted as `app:index`, they get IDs `orders:local-a` and `orders:local-b`.

Different ports are also a source of distinction in default ID generation. However, do not rely on ports when replicas run in separate containers and all listen on the same internal port, such as `8080`.

### Docker or Container Platforms

You can pass a separate index via environment variables for each container:

```yaml
services:
  orders-a:
    image: example/orders:latest
    environment:
      SPRING_APPLICATION_NAME: orders
      SPRING_APPLICATION_INDEX: orders-a

  orders-b:
    image: example/orders:latest
    environment:
      SPRING_APPLICATION_NAME: orders
      SPRING_APPLICATION_INDEX: orders-b
```

This example shows two containers with different indexes. When using an orchestrator to scale replicas, use per-instance metadata or environment variables instead of a shared hard-coded value.

### Kubernetes

In Kubernetes, the Pod name can be injected into the container via the Downward API. A Pod name is unique within a namespace at any point in time and can serve as the instance index:

```yaml
env:
  - name: SPRING_APPLICATION_INDEX
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
```

Kubernetes assigns the Pod name directly to `SPRING_APPLICATION_INDEX`. The application reads this variable into `spring.application.index`.

Example `application.yml`:

```yaml
spring:
  application:
    name: orders
    index: ${SPRING_APPLICATION_INDEX}
  cloud:
    bus:
      id: ${spring.application.name}:${spring.application.index}
```

If a manifest uses environment variable substitution syntax within the same `env` list, verify declaration ordering and Kubernetes expansion behavior. A simpler approach is to set `SPRING_APPLICATION_INDEX` directly via `fieldRef` for `metadata.name` and let Spring read that variable.

Do not set a shared `INSTANCE_INDEX=0` variable across a multi-replica Deployment when `spring.cloud.bus.id` is composed directly from application name and index. All Pods would then share the same Bus ID.

### Cloud Foundry

Cloud Foundry provides `vcap.application.name`, `vcap.application.instance_index`, and `vcap.application.instance_id`. Spring Cloud Bus can use these values to build the default ID, so manual index configuration is usually unnecessary when platform metadata is properly supplied.

When running on other platforms, you must provide a distinct value per instance. Never assume Cloud Foundry-specific environment variables exist in Docker or Kubernetes.

## 8. Routing Events with Destinations

Spring Cloud Bus endpoints can accept a destination to limit which instances handle an event. Destinations are matched using a `PathMatcher` with a colon (`:`) as the delimiter.

Example IDs:

```text
orders:0
orders:1
orders:2
payments:0
```

A destination like `orders:1` targets the instance with that exact ID. The destination `orders:**` can target all instances belonging to the `orders` service, regardless of trailing ID segments.

Example sending refresh to all `orders` instances:

```bash
curl -X POST "http://localhost:8080/actuator/busrefresh/orders:**"
```

Example targeting a single instance:

```bash
curl -X POST "http://localhost:8080/actuator/busrefresh/orders:1"
```

The exact path must match the application's endpoint and management port configuration. Expose `busrefresh` only when necessary and protect it with authentication, authorization, and network restrictions.

If IDs collide, even a specific destination can match multiple instances unexpectedly. Therefore, uniqueness is required both for self-origin filtering and for accurately routing to a single replica.

## 9. Example of a Duplicate ID Bug in Production

Suppose an `orders` Deployment has three Pods. The team places the following in a ConfigMap:

```yaml
spring:
  application:
    name: orders
  cloud:
    bus:
      id: orders:0
```

The ConfigMap is mounted into all three Pods, so every Pod gets ID `orders:0`. When the first Pod sends `busrefresh`, all Pods receive a message whose source ID matches their local ID and can ignore it.

Typical symptoms:

- The `/actuator/busrefresh` endpoint returns success on the issuing Pod.
- The broker shows a published message and reports no connection errors.
- Replica logs show no expected target refreshes or rebinds.
- Sending the event repeatedly still does not update the replicas.

How to fix:

1. Remove the shared static Bus ID value.
2. Provide a unique index per Pod, such as the Pod name.
3. Build the ID from the application name and unique index, or let the Bus generate a default ID from the environment.
4. Restart the Pods so they reinitialize their IDs.
5. Verify each instance's ID before retrying the refresh.

## 10. How to Check the Effective ID of Each Instance

When investigating, collect the ID of every replica rather than only reading config files. Effective values may be overridden by environment variables, command-line arguments, or platform configuration.

Ways to inspect:

- Check `spring.cloud.bus.id`, `spring.application.name`, and `spring.application.index` in each instance.
- Inspect environment variables received by the process, while avoiding printing or logging other secrets in the same environment.
- Check platform instance metadata such as Pod name, container ID, or instance index.
- Use startup logs or Bus logs at an appropriate level if your version and configuration log the service ID.
- Send an event with an exact destination in a test environment and confirm only the intended instance handles it.

If Actuator `env` is enabled to view effective values, that endpoint must be protected because it can expose sensitive configuration. Do not expose diagnostic endpoints publicly just to look up a Bus ID.

A verification table you can use during deployment:

| Instance | `spring.application.name` | `spring.application.index` | Effective `spring.cloud.bus.id` | Unique? |
| --- | --- | --- | --- | --- |
| Pod A | `orders` | `orders-7f9c` | `orders:orders-7f9c` | Yes |
| Pod B | `orders` | `orders-a12d` | `orders:orders-a12d` | Yes |
| Pod C | `orders` | `orders-c831` | `orders:orders-c831` | Yes |

## 11. Common Causes of Duplicate IDs

| Cause | Why It Collides | Remediation |
| --- | --- | --- |
| Hard-coding `spring.cloud.bus.id` in a shared ConfigMap | Every replica receives the same string | Build IDs from per-instance metadata |
| Setting `spring.application.index=0` for all replicas | The index no longer distinguishes instances; if custom ID only uses app:index, they collide | Supply a unique index per replica |
| Using the same `.env` file for multiple containers | Instance ID variable holds the same value | Inject per-container or orchestrator-provided variables |
| Relying on `server.port` as index across separate containers | Containers typically listen on the same internal port | Use Pod name, instance index, or platform-assigned ID |
| Cloning the same config across environments without changing IDs | Multiple instances on the same Bus share name and ID | Add a namespace/segment distinguishing environments if sharing a broker and separating targets |
| Configuring a static ID in remote config | Clients receive the same value from Config Server | Keep instance-specific IDs in local deployment sources, not a shared remote value |
| Upgrading or changing ID generation without checking old replicas | Some instances retain old IDs while others use new ones | Perform a coherent rollout and verify the ID list post-deployment |

Note: the default ID may contain a random `id` segment when the platform does not supply `vcap.application.instance_id`. However, for systems needing predictable routing and clear observability, set a unique `spring.application.index` per instance as recommended by the Spring Cloud Bus documentation.

## 12. Procedure for Resolving Duplicate IDs

1. **List instances:** gather every replica connected to the same Bus/broker.
2. **Collect effective IDs:** inspect `spring.cloud.bus.id` or the components used to generate the default ID.
3. **Find duplicates:** compare full IDs, not just application names.
4. **Identify configuration source:** find whether the ID is set in a ConfigMap, environment variable, local file, startup flag, or remote configuration.
5. **Design unique IDs:** pick an index or instance ID that is stable over the replica's lifecycle and unique among all instances on the Bus.
6. **Update deployment:** inject per-instance values; avoid setting one fixed string for the entire Deployment.
7. **Restart/rollout:** ensure all running instances adopt the new IDs.
8. **Verify:** check IDs after startup, send a refresh event to one instance and to the whole service.
9. **Monitor:** confirm every replica receives and processes events; inspect logs and post-refresh config state.
10. **Document:** record the ID generation convention, index source, and how to verify during scale-up/scale-down.

## 13. ID Design Principles in Multi-Environment Systems

When multiple environments share a broker, IDs should express enough scope to avoid collisions and keep destination patterns readable. Segments can be structured like:

```text
<service>:<environment>:<instance>
```

Example:

```text
orders:prod:orders-7f9c
orders:prod:orders-a12d
orders:staging:orders-31bc
```

If environments already use separate brokers or destinations, repeating everything in the ID is not strictly required. What matters is that IDs are unique within the Bus scope they join and destination patterns match the chosen structure.

Guidelines:

- Keep the application/service segment stable so an entire service can be targeted with a wildcard.
- Use a unique instance segment for each replica.
- Include an environment segment if multiple environments share a broker and require destination separation.
- Avoid `:` inside any segment because it serves as the ID delimiter.
- Do not place instance-specific values in a shared configuration file loaded by all replicas.
- When a Pod/container is recreated, ensure the new ID does not collide with active instances.

## 14. Pre-Deployment Checklist for Spring Cloud Bus

- [ ] Every instance has a unique `spring.cloud.bus.id` within the Bus scope.
- [ ] If using the default ID, you understand how `app`, `index`, and `id` are populated.
- [ ] If using a custom ID, segments are colon-delimited (`:`) and never duplicated across replicas.
- [ ] `spring.application.index` is supplied per instance when stable identification is needed.
- [ ] No single Bus ID is hard-coded in a ConfigMap or shared file for all replicas.
- [ ] You do not rely on `server.port` when containers share the same internal port.
- [ ] Destination patterns have been tested for both a single instance and a whole service.
- [ ] Bus endpoints are selectively exposed and protected by security controls.
- [ ] Refresh has been tested across multiple replicas and all intended instances processed the event.
- [ ] Logs/metrics or checks exist to catch duplicate IDs during scaling.

## 15. References

- [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html)
- [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
- [Spring Cloud Bus — Configuration](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)
