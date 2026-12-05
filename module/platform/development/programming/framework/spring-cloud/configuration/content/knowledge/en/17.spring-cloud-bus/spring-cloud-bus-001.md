# Role of the Bus in Propagating Changes to Multiple Clients

In systems with multiple Spring Boot applications, centralized configuration is typically stored in Git and served via Spring Cloud Config Server. When a value changes, each Config Client must re-fetch the configuration and apply the change. Calling the refresh endpoint individually for every instance is tedious and error-prone as the number of services or replicas grows.

**Spring Cloud Bus** handles event distribution by connecting Spring applications through a message broker such as RabbitMQ or Apache Kafka. One application publishes a refresh event onto the Bus; applications participating in the Bus receive the event and perform a refresh according to the specified scope. The Bus propagates the change signal to multiple clients, while Config Server remains the source that provides the new configuration content.

## 1. The Problem with Refreshing Each Client Individually

Suppose a system has three services, each running multiple replicas:

```text
orders-service       3 instances
inventory-service    2 instances
payment-service      4 instances
```

If a shared property in `application-prod.yml` changes, the instances need to receive the new configuration. Without an event distribution mechanism, operators must know the address of every instance and trigger a refresh individually. This approach easily leads to issues:

- One or more instances are missed.
- The number of administrative requests grows with the number of replicas.
- It is difficult to synchronize refresh timing across multiple services.
- Deployment scripts must maintain a changing list of instance addresses.
- Adding a new service requires updating the manual refresh process.

Spring Cloud Bus provides a shared event channel so instances receive signals from a single publishing point. Instead of calling each client directly, the system publishes one event to the broker; components registered with the Bus listen on that same channel.

## 2. What Is Spring Cloud Bus?

Spring Cloud Bus is a mechanism for transmitting events between Spring Cloud applications through a message broker. The Bus is commonly used to broadcast configuration changes, but it can also transmit other appropriate types of `RemoteApplicationEvent`.

Key components:

| Component | Role |
|---|---|
| Config Server | Reads configuration from Git or another backend and serves it to clients. |
| Config Client | Receives configuration from Config Server and updates `Environment` on refresh. |
| Spring Cloud Bus | Creates, sends, receives, and routes events between applications. |
| Message broker | Transfers messages between nodes; for example, RabbitMQ or Kafka. |
| Actuator endpoint | Provides administrative operations such as `busrefresh` to publish refresh events. |

The Bus is not a configuration store and does not replace Config Server. The Bus only distributes events; upon receiving a refresh event, clients still need to fetch the new configuration from Config Server.

## 3. Change Propagation Architecture

A system typically consists of a Config Server and multiple Config Clients all connected to a single broker:

```mermaid
flowchart TD
    G[(Git config repository)] --> CS[Config Server]
    OP[Operator / webhook] -->|Trigger refresh| CS
    CS -->|Publish refresh event| B[(RabbitMQ / Kafka)]
    B --> O[orders-service instances]
    B --> I[inventory-service instances]
    B --> P[payment-service instances]
    O -->|Fetch latest config| CS
    I -->|Fetch latest config| CS
    P -->|Fetch latest config| CS
```

Basic sequence:

1. The operations team updates configuration in Git or the Config Server backend.
2. An administrative action or webhook creates a refresh event.
3. The publishing application sends a message to the broker via Spring Cloud Bus.
4. Bus nodes connected to the broker receive the message.
5. The Bus inspects routing information to determine which node or group of nodes should process it.
6. Selected Config Clients re-fetch configuration from Config Server.
7. Spring updates `Environment`, rebinds supported beans, and refreshes targets in `@RefreshScope`.

Nodes may receive the event almost simultaneously, though completion times are not necessarily identical. Latency also depends on the broker, network, Config Server load, and backend read time.

## 4. Required Brokers and Dependencies

Spring Cloud Bus uses a Spring Cloud Stream binder to integrate with a broker. Two common choices are RabbitMQ and Kafka. Each application needs the Bus dependency and the corresponding binder to participate in the same system.

Gradle example using RabbitMQ:

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.cloud:spring-cloud-starter-bus-amqp'
}
```

Example using Kafka:

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.cloud:spring-cloud-starter-bus-kafka'
}
```

Choose the starter matching the broker used by your system; you do not need both if the architecture uses only one binder. Manage dependency versions through the Spring Cloud release train compatible with your project's Spring Boot version.

### RabbitMQ Configuration

Configuration example for an application with Bus:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    bus:
      destination: springCloudBus
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
```

Spring Cloud Bus uses the AMQP binder to send and receive events over RabbitMQ. `destination` specifies the messaging destination name shared by participating nodes; if omitted, the default name is typically `springCloudBus`.

### Kafka Configuration

If using Kafka, configure broker bootstrap servers instead of RabbitMQ:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    bus:
      destination: springCloudBus
  kafka:
    bootstrap-servers: kafka-1.internal:9092,kafka-2.internal:9092
```

The Kafka binder uses a topic corresponding to the Bus destination. Nodes must connect to the right cluster and have appropriate publish/consume permissions.

The destination name and binder configuration must match across Config Server and all Config Clients participating in the same Bus. If applications use different destinations or brokers, they will not receive the same event stream.

## 5. Configuration on Config Server and Config Client

To publish events from Config Server, the server needs Actuator, Spring Cloud Bus, and a binder. Example with RabbitMQ:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
    bus:
      destination: springCloudBus
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

Each Config Client that needs to receive events also requires the Bus starter, broker connection configuration, and Config Client setup. Example:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    bus:
      destination: springCloudBus
```

The client example above uses the Config Data API to fetch configuration. The Bus can be used alongside the Config Data API; a refresh event instructs the client to reload configuration sources according to the mechanism of the Spring Cloud version in use.

If an application uses the legacy bootstrap context, bootstrap must be enabled for the project's version and Config Client declared via the legacy mechanism. Whether using legacy bootstrap or the Config Data API does not change the Bus's role as the event transport channel between nodes.

## 6. Publishing Refresh Events with busrefresh

Spring Cloud Bus provides the `busrefresh` Actuator endpoint. Sending an HTTP POST to this endpoint publishes a refresh event onto the Bus:

```bash
curl -X POST http://config-server:8888/actuator/busrefresh
```

The endpoint typically needs to be exposed via Actuator configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

When an event is published, Config Clients participating in the same Bus receive the message and perform a refresh. Each client fetches the current configuration from Config Server. There is no need to send a separate HTTP request to every replica.

Events can be published from another Bus-enabled application instead of Config Server, provided the endpoint is enabled and the application can publish to the same Bus. However, operational workflows usually place the publishing point on Config Server or a controlled administrative component for easier traceability.

### Refreshing a Group or a Single Application

When only one service needs to receive changes, you can use the endpoint's destination path to restrict the target:

```bash
curl -X POST http://config-server:8888/actuator/busrefresh/orders-service:**
```

The destination is matched against the service IDs of Bus nodes; a pattern such as `orders-service:**` can select instances belonging to that service. Verify the actual service IDs and pattern syntax in the version you are using before deploying to production. If destination is omitted, the event is generally broadcast to all matching nodes on the Bus.

Targeting reduces the number of clients that must refresh, though care is required when modifying shared configuration in `application.yml` or a shared profile. If multiple applications depend on that key, refreshing only one service can leave other clients running with stale values.

## 7. How the Bus Works with Config Server and Git Webhooks

A common workflow is:

1. A developer commits changes to configuration files and merges into the deployed branch.
2. The Git server sends a webhook to Config Server or an automation system.
3. Config Server detects that the relevant resources have changed.
4. A monitor/automation component publishes a refresh event via Spring Cloud Bus.
5. Clients receive the event, query Config Server, and update their configuration.

Spring Cloud Config Monitor can receive webhooks from a source control system and publish events for affected applications when integrated with the Bus. If webhooks are not used, the operations team can invoke `busrefresh` after confirming the commit is ready.

It is essential to ensure Config Server already sees the new configuration version before clients refresh. If the webhook arrives too early or the server has not updated its repository state, clients may fetch the old version again. Design the workflow so the ordering of commit, repository update, and event publication is controlled.

## 8. Bus ID, Destination, and Event Routing

Each node participating in the Bus has a service identifier to distinguish origin and destination. The Bus ID is typically constructed from the application name along with instance information such as port or index. In multi-replica systems, identifiers must be sufficiently unique so the Bus can target the right node.

You can set `spring.cloud.bus.id` when a custom ID convention is needed:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    bus:
      id: orders-service:${INSTANCE_ID:local}
      destination: springCloudBus
```

If you set a custom ID, ensure every instance has a unique ID. Duplicate IDs can route events to the wrong scope or cause nodes to be identified as the same target.

`destination` has two meanings that should be distinguished in operations:

- `spring.cloud.bus.destination` identifies the shared messaging channel, such as the exchange or topic joined by all nodes.
- The destination passed to the `busrefresh` endpoint is used to restrict which nodes/services receive the event based on Bus ID.

Renaming the messaging channel on some applications without updating the rest splits the system into separate Bus groups, preventing events from reaching all clients.

## 9. What Does Bus Refresh Do on the Client Side?

When a Config Client receives a refresh event, it executes the configuration refresh process according to the Spring Cloud Context mechanism:

- Re-fetches configuration from Config Server.
- Updates property sources in `Environment`.
- Publishes an environment change event so supported components can update.
- Rebinds eligible configuration beans.
- Invalidates targets in `@RefreshScope`; new targets are created on next access.

The Bus does not automatically turn every property into runtime-reloadable configuration. Changes such as `server.port`, `@ConditionalOnProperty` conditions, implementation selection at startup, or already-created infrastructure connections may require a restart or a specialized reconfiguration procedure.

Therefore, a successful Bus refresh only proves the refresh signal was processed by the client mechanism. You must verify actual bean and resource behavior before concluding all changes have taken effect.

## 10. Securing the Broker and Administrative Endpoints

Because the Bus can broadcast events that alter the configuration of many services, both the broker and administrative endpoints must be protected.

Key principles:

- Allow only necessary service accounts to connect to the broker.
- Use TLS for broker connections when supported by infrastructure.
- Grant publish/consume permissions scoped to the exact destination; do not use a broker account with broad administrative privileges for every application.
- Store usernames, passwords, tokens, and certificates in a secret manager or the platform's secrets management mechanism.
- Protect `/actuator/busrefresh` with authentication and authorization; restrict access to the administrative network.
- Expose only required Actuator endpoints; do not expose all endpoints publicly.
- Log who requested the refresh, timestamp, destination, and processing outcome; avoid logging secret values.
- Authenticate webhooks and restrict webhook sources before converting them into Bus events.

If unauthorized parties can call `busrefresh`, they can trigger mass refreshes and create traffic spikes on Config Server and the broker. If they can publish other configuration events, the impact can be even broader. Treat the Bus as a high-privilege internal control channel.

## 11. Reliability, Load, and Operational Limits

Spring Cloud Bus depends on the message broker and each node's connection. If the broker goes down, applications can continue running with their loaded configuration, though new refresh events may not be delivered. Once the broker recovers, you need a process to verify state and replay refreshes if necessary.

Factors to account for:

- **Eventual consistency:** clients may complete refreshes at different times.
- **Broker availability:** events depend on the broker, network, and binder.
- **Config Server capacity:** a broadcast can cause many clients to call Config Server simultaneously, creating a load spike.
- **Retries and partial failures:** one client may fail to fetch configuration even while others succeed.
- **Version drift:** if clients fetch configuration at different times while a branch is changing continuously, they may receive different commits.
- **Events do not replace rollouts:** startup-only changes still require a controlled restart.

To reduce load, limit destination scope when appropriate, avoid firing refreshes continuously for every minor commit, and consider coordinating by service group. For changes requiring tight synchronization, use a pinned release version and rollout process rather than relying solely on broadcast events.

## 12. Monitoring and Troubleshooting the Bus

When a client does not receive new configuration, inspect layer by layer:

1. Has Config Server read the new commit or backend state?
2. Is the `busrefresh` endpoint exposed and does the caller have POST permission?
3. Is the publishing application connected to the broker and publishing successfully?
4. Do Config Server and clients use the same broker cluster, virtual host/namespace, and Bus destination?
5. Is the client connected to the broker, consuming messages, and configured with a valid Bus ID?
6. Does the destination pattern match the client's Bus ID?
7. Can the client fetch from Config Server and update `Environment`?
8. Do the beans consuming configuration support rebinding or `@RefreshScope`, or does the change require a restart?

Common symptoms:

| Symptom | Causes to Check |
|---|---|
| No clients refresh | Endpoint not exposed, publisher not connected to broker, wrong destination, or broker failure. |
| Only a subset of clients refresh | Destination pattern, Bus ID, or applications using different brokers/destinations. |
| One instance within a service does not refresh | Instance disconnected from broker, duplicate/invalid ID, consumer error, or excluded by destination. |
| Event published but value unchanged | Config Server still returns old version, client fetch failed, or key overridden by higher-priority source. |
| Environment changed but infrastructure unchanged | Property requires restart or bean is not designed for refresh. |
| Config Server overloaded after broadcast | Many clients fetching concurrently; narrow scope, throttle/coordinate, or reduce event frequency. |

Monitor broker connection health, publish/consume errors, refresh counts, Config Server fetch duration, and the percentage of clients receiving the expected configuration version. Logs should include application name, Bus ID, destination, and correlation/timestamp for cross-node correlation.

## 13. Configuration Release Workflow with the Bus

An operational workflow can include:

1. Review and merge configuration changes into an approved branch/tag.
2. Confirm Config Server reads the new version via the Environment API.
3. Identify affected applications by application/profile and shared keys.
4. Choose a full Bus broadcast or a specific destination.
5. Send `POST /actuator/busrefresh` or the endpoint with an appropriate destination.
6. Monitor each client receiving the refresh, fetching configuration, and applying it successfully.
7. Verify actual bean and resource behavior; trigger a rollout/restart for startup-only changes.
8. Record commit/label, service list, refresh timestamp, and outcome for audit or rollback.

Do not treat a successful HTTP response from the event-publishing endpoint as proof that all clients have applied the configuration. Have health/telemetry checks or per-service verification procedures in place.

## 14. Summary

- Spring Cloud Bus propagates events between Spring applications via a broker such as RabbitMQ or Kafka.
- The Bus reduces the need to call refresh on each instance individually; Config Server still supplies the updated configuration content.
- Applications need the Bus starter, a binder, and connections to the same broker/destination to join one event stream.
- `POST /actuator/busrefresh` publishes a refresh event; a destination can restrict target nodes by Bus ID.
- Git webhooks or administrative actions can trigger events after Config Server sees the new version.
- Clients receiving the event fetch configuration, update `Environment`, and refresh supported beans; the Bus does not restart applications.
- Secure the broker, Actuator endpoints, webhooks, and secrets; monitor publish/consume status and each client's refresh results.
- For startup-only changes or deployments requiring strict synchronization, combine the Bus with rollout/restarts and version checks rather than relying on broadcasts alone.
