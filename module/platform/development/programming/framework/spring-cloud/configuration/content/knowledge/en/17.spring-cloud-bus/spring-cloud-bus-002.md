# Choosing a Bus Starter for RabbitMQ or Kafka

Spring Cloud Bus enables Spring Cloud applications to send and receive events through a shared message broker. In a centralized configuration setup, one instance can publish a refresh event so other instances receive the notification and reload configuration from Config Server. The Bus does not store configuration and does not send the entire new configuration content inside the event; it distributes notifications so clients take the corresponding action.

Spring Cloud Bus integrates with Spring Cloud Stream via binders. Two common options are RabbitMQ and Kafka, included in an application through two corresponding starters:

- `spring-cloud-starter-bus-amqp` uses the RabbitMQ binder.
- `spring-cloud-starter-bus-kafka` uses the Kafka binder.

The right choice usually depends on the message broker the organization already operates, the platform team's skills, security requirements, and monitoring practices. Refresh events typically generate low traffic; there is no need to deploy Kafka solely because a system has many applications, nor to add RabbitMQ if the platform already has a well-managed Kafka cluster.

## 1. Where Does Spring Cloud Bus Fit in the Architecture?

When configuration in Git changes, Config Server can serve the new version to clients. However, running applications need a signal to perform a refresh. Spring Cloud Bus provides the channel to send that signal through a broker.

```mermaid
flowchart TD
    G[(Git config repository)] --> CS[Spring Cloud Config Server]
    CS -->|Serve Environment when queried by client| A[Config Client A]
    CS -->|Serve Environment when queried by client| B[Config Client B]
    A -->|Refresh event| M[Spring Cloud Bus]
    M --> R[(RabbitMQ or Kafka)]
    R --> A
    R --> B
    B -->|Receive event and call back Config Server| CS
```

Basic flow:

1. The operations team updates configuration in Git and publishes a new commit or label.
2. Config Server can serve the new configuration by application, profile, and label.
3. A node publishes a Bus event, typically via the `/actuator/busrefresh` endpoint.
4. The broker delivers the event to nodes participating in the Bus.
5. Config Clients receive the event and perform a refresh via the Spring Cloud Context mechanism.
6. `Environment` and refresh-capable beans are updated according to each application's capabilities.

The Bus only carries control events. Clients still fetch configuration from Config Server; if Config Server has not seen the new commit yet or a client is pinned to an old label, the refresh may still receive old configuration.

## 2. Choosing the Right Starter

| Starter | Binder | Broker | Choose When |
|---|---|---|---|
| `spring-cloud-starter-bus-amqp` | Rabbit binder | RabbitMQ | The organization already operates RabbitMQ, is familiar with the exchange/queue model, and wants to use this broker for Bus events |
| `spring-cloud-starter-bus-kafka` | Kafka binder | Apache Kafka | The organization already has a Kafka cluster, manages topics/ACLs/monitoring, and wants to use existing messaging infrastructure |

Both starters provide Bus integration with their respective binders. Normally, each application chooses one starter based on the broker in use. Do not add both starters out of habit; if both binders are on the classpath, the application may need a default binder configuration or explicit binding routing. Only use multiple binders when the architecture genuinely requires it and it has been separately configured and tested.

Applications that need to send or receive Bus events must include the appropriate starter and connect to the same broker/destination. If you want to call the Bus endpoint on Config Server to publish events, Config Server also needs the Bus starter and corresponding broker configuration. If events are published from a Config Client, both the publishing node and receiving nodes must participate in the same Bus.

The Bus starter does not replace configuration starters. A Config Client still needs `spring-cloud-starter-config`; a Config Server still needs `spring-cloud-config-server`. Add the Bus starter to applications that need to send/receive events, and keep the Config Client or Config Server dependency matching each application's role.

## 3. Managing Versions with the Spring Cloud BOM

Do not pick a Bus starter version independently from Spring Boot and Spring Cloud. Use the Spring Cloud BOM compatible with your project's Spring Boot version to manage Config, Bus, Stream, and binder components.

Maven example with RabbitMQ:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

If using Kafka, replace the AMQP starter with:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-kafka</artifactId>
</dependency>
```

With Gradle, you can declare the BOM and starter as follows:

```groovy
dependencies {
    implementation platform("org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}")
    implementation "org.springframework.cloud:spring-cloud-starter-bus-amqp"
    implementation "org.springframework.boot:spring-boot-starter-actuator"
}
```

When choosing Kafka, replace `spring-cloud-starter-bus-amqp` with `spring-cloud-starter-bus-kafka`. In real-world projects, use a compatible Spring Cloud release train and inspect the dependency tree to avoid accidentally pulling in two binders or incompatible Stream versions.

## 4. Shared Bus Configuration

Nodes participating in the same Bus must agree on a logical destination and connect to the same broker or corresponding broker cluster. The default destination is typically `springCloudBus`; you can set a custom name via `spring.cloud.bus.destination`.

Example of shared configuration:

```yaml
spring:
  application:
    name: order-service
  cloud:
    bus:
      destination: springCloudBus
```

The destination name should be consistent within the same environment. Different destinations can be used for development, staging, and production to prevent events from a test environment from affecting production services.

Each node needs a unique Bus identifier. `spring.cloud.bus.id` can be configured explicitly if the environment's default ID generation does not guarantee uniqueness. An identifier typically combines the application name with an instance ID, pod name, or another unique value. Avoid letting two instances share the same ID, as event identification and routing can become unpredictable.

You do not need to reconfigure all of Spring Cloud Stream if the Bus starter already provides a default binder and your needs are basic Bus usage. Only add binder configuration when you need to specify broker settings, security, destination, or environment-specific operational options.

## 5. Configuring RabbitMQ with `spring-cloud-starter-bus-amqp`

RabbitMQ fits well when the organization already uses RabbitMQ for messaging and has processes for managing exchanges/queues, virtual hosts, users, and permissions. The Rabbit binder connects to RabbitMQ using Spring Boot's connection configuration.

Configuration example:

```yaml
spring:
  application:
    name: order-service
  cloud:
    bus:
      destination: springCloudBus
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /platform
    ssl:
      enabled: true
```

The `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` variables must be supplied from a secret manager or the platform's secrets management mechanism. Do not commit passwords to the Git config repository or configuration files distributed to all clients.

Points to align when operating RabbitMQ:

- Bus nodes connect to the right cluster, virtual host, and destination.
- Users have the required permissions to declare or use exchanges/queues per broker policy.
- TLS is enabled and certificates are verified.
- Monitoring is in place for connections, exchanges, queues, consumers, and publish/consume errors.
- Each environment has appropriate destination boundaries and access permissions.

RabbitMQ is often an easy choice if the operations team already runs an HA cluster, manages vhosts, and has queue-handling experience. There is no need to stand up a separate RabbitMQ instance just to send a few refresh events if another messaging platform already meets the need.

## 6. Configuring Kafka with `spring-cloud-starter-bus-kafka`

Kafka fits well when the organization already has a Kafka cluster and standardized management of topics, brokers, ACLs, TLS/SASL, monitoring, and consumers. The Kafka binder uses Spring Cloud Stream's Kafka binder configuration.

Configuration example:

```yaml
spring:
  application:
    name: order-service
  cloud:
    bus:
      destination: springCloudBus
    stream:
      kafka:
        binder:
          brokers: kafka-1.internal:9093,kafka-2.internal:9093
          configuration:
            security.protocol: SASL_SSL
            sasl.mechanism: SCRAM-SHA-512
            sasl.jaas.config: ${KAFKA_SASL_JAAS_CONFIG}
```

`KAFKA_SASL_JAAS_CONFIG` is a sensitive value and must come from a secret manager or secure injection in the deployment environment. Do not write credentials into the repository. Broker names, ports, and SASL mechanisms in the example must match the actual cluster configuration.

With the Kafka binder, note:

- `spring.cloud.stream.kafka.binder.brokers` configures brokers for the binder; do not assume that declaring `spring.kafka.bootstrap-servers` alone configures Spring Cloud Stream's Kafka binder.
- `spring.cloud.bus.destination` defines the logical destination used by the Bus; with Kafka, this destination maps to a topic according to the binder.
- ACLs must be granted to applications to create/read/write the topic per deployment policy.
- Monitor broker health, partitions, consumer lag, and authentication errors.
- Enable TLS/SASL according to platform security standards.

Kafka is useful when it is already the organization's standard messaging infrastructure or when centralized governance of event streams is needed. However, Bus events are only refresh control signals; do not use them as a configuration history store or a replacement for Git/Config Server.

## 7. Triggering a Refresh via the Bus

To send a refresh event over HTTP, an application needs Actuator and must expose the corresponding Bus endpoint. Example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

Send a POST to the endpoint on a node participating in the Bus:

```bash
curl --fail --silent --show-error \
  --request POST \
  https://config-server.internal/actuator/busrefresh
```

The node receiving the request publishes a refresh event through the broker. Matching Bus nodes receive the event and refresh configuration via the Spring Cloud Context mechanism. The endpoint must require authentication, authorization, and restriction to the administrative network. Never publicly expose an endpoint that can trigger mass refreshes.

Some versions support routing refreshes to a target group via a destination on the endpoint, such as `/actuator/busrefresh/{destination}`. Syntax and destination naming conventions should be verified against the version in use before applying; always test in staging first.

If you need to alter environment properties instead of requesting a refresh, Spring Cloud Bus also provides the `busenv` endpoint in supported versions. This is a broad-impact control operation requiring strict permission control and review of the keys being modified. Do not use `busenv` to distribute passwords, tokens, or private keys.

## 8. RabbitMQ vs. Kafka: Comparison by Operational Needs

| Criterion | RabbitMQ | Kafka |
|---|---|---|
| Familiar model | Exchanges, routing keys, queues, and consumers | Topics, partitions, producers, and consumer groups |
| Suitable when | RabbitMQ is already in place and lightweight pub/sub messaging is needed | Kafka already serves as the shared event/messaging platform |
| Operations | Manage vhosts, exchanges, queues, connections, and consumers | Manage clusters, topics, partitions, replication, ACLs, and consumer lag |
| Binder configuration | `spring.rabbitmq.*` and Rabbit binder options | `spring.cloud.stream.kafka.binder.*` |
| Security | TLS, user/password, vhosts, and permissions | TLS, SASL, ACLs, and broker/client configuration |
| System scale | Suitable for control events and queue-based messaging | Suitable for large streaming/event platforms; Bus still emits only control notifications |
| Adoption cost | Low if RabbitMQ is already operated | Low if Kafka is already operated; higher if stood up separately |

For configuration refreshes, event volume is typically small. Therefore, the decisive criteria are usually existing infrastructure, reliability, authorization capabilities, operational skills, and observability—rather than peak throughput benchmarks.

## 9. Should You Install Both Starters?

Normally, no. An application should choose a single default binder for the Bus to avoid ambiguous configuration. When both Rabbit and Kafka binders are on the classpath, Spring Cloud Stream may require specifying a default binder or configuring multiple binders explicitly.

Install both only when there is a specific architectural need—for example, some bindings use RabbitMQ while others use Kafka. In that case, configure binder names, binding-to-binder mappings, and per-binder properties according to the Spring Cloud Stream documentation for your version. Do not add both Bus starters for "redundancy" because the two brokers do not automatically synchronize messages with each other.

If you want to migrate the broker from RabbitMQ to Kafka, perform it as a planned deployment change: swap dependencies, binder configuration, broker permissions, destination, test all nodes, and roll out coherently. A node publishing to RabbitMQ will not automatically deliver events to a node listening only on Kafka.

## 10. Security and Environment Isolation

Bus events can cause many applications to reload configuration simultaneously. Unauthorized callers who can publish events can drive load against Config Server or trigger wide-ranging changes. Therefore, both the broker and control endpoints must be secured.

- Use dedicated broker accounts per application or application group, with least-privilege permissions.
- Enable TLS; use SASL/ACL with Kafka and user/vhost permissions with RabbitMQ.
- Do not share development and production credentials.
- Separate destinations by environment or trust boundary; never let staging and production unintentionally listen to the same destination.
- Ensure `spring.cloud.bus.id` is unique for every node.
- Protect `/actuator/busrefresh` and `/actuator/busenv` with authentication, authorization, and an administrative network.
- Do not log sensitive payloads, credentials, or the entire `Environment` in event logs.
- Monitor publish failures, consumer failures, lag, and per-application refresh status.

The Bus does not replace Config Server access control. A node receiving an event still needs authorization to access Config Server and the backend to retrieve configuration. Secure both paths independently: the broker for receiving events and Config Server for retrieving property sources.

## 11. Operating When a Broker or Node Fails

If the broker is unavailable, nodes may be unable to publish or receive Bus events. Config Server can still serve configuration over HTTP; the issue is that refresh notifications do not reach clients.

Scenarios to prepare for:

| Incident | Impact | Remediation |
|---|---|---|
| Broker goes down | Unable to send/receive Bus events during outage | Restore the broker; then issue a controlled replay refresh or restart clients |
| A client loses broker connection | That instance may miss events | Check consumer health and proactively refresh the instance after reconnection |
| Config Server has not seen new commit | Clients receive event but reload old configuration | Verify Git fetch, label, and Config Server response before mass refresh |
| A client lacks permission to read config | Receives event but refresh fails | Fix Config Server/backend authorization and verify the instance individually |
| Some replicas fail to process event | Configuration across replicas may drift | Inspect each instance and execute a controlled compensating refresh/restart |
| Nodes have mismatched destinations | Nodes do not receive the same event | Align `spring.cloud.bus.destination` and environment configuration |

Do not assume that because the broker accepted a message, all clients refreshed successfully. You need logs, metrics, or a confirmation mechanism per node. For critical changes, combine the Bus with rollout/restarts and post-change readiness checks.

## 12. Integration Testing Before Production Use

A minimal test setup should include two instances of the same Config Client and one Config Server, all connected to a test broker.

1. Start the RabbitMQ or Kafka broker in the test environment.
2. Start Config Server and two client instances with the same Bus destination but distinct IDs.
3. Verify both clients can reach Config Server and receive initial configuration.
4. Change a non-sensitive key in Git, then confirm Config Server returns the new value for the target label.
5. Send POST `/actuator/busrefresh` from a protected node.
6. Confirm both clients receive the event, refresh, and use the new value if the bean supports hot updates.
7. Disconnect one instance from the broker to verify detection of missed events.
8. Restore the connection and verify the compensating refresh or restart workflow.

In testing, do not check only the HTTP status of the event-publishing endpoint. Verify the outcome on every instance, because a successful publish does not prove all consumers processed the event successfully.

## 13. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `/actuator/busrefresh` endpoint missing | Bus starter not added, Actuator missing, or endpoint not exposed | Check dependencies, version compatibility, and management exposure |
| Endpoint returns 401/403 | Missing authentication or caller authorization | Verify security policy and operator identity |
| Endpoint returns success but clients do not refresh | Client lacks Bus starter, mismatched broker/destination, or consumer error | Check dependencies and broker connection on each node |
| RabbitMQ connection refused | Wrong host/port, vhost, credentials, or TLS | Verify network, user permissions, vhost, and certificates |
| Kafka authentication failed | Wrong SASL config, ACL, or broker endpoint | Check binder configuration, secrets, and topic ACLs |
| Only some nodes receive event | Disconnected node, wrong ID/destination, or consumer error | Monitor each instance and detect nodes that missed events |
| Refreshed but still receiving old config | Config Server has not fetched new commit or client uses old label | Verify Config Server response before publishing Bus event |
| Two binders present and app fails to start | Unclear default binder or conflicting multi-binder configuration | Keep only the required starter or configure multi-binder explicitly |
| Development triggers refresh in production | Two environments share an unisolated destination/broker | Separate destinations, broker credentials, and network policies per environment |

## 14. Starter Selection Checklist

Before adding dependencies, answer in order:

1. Does the organization already operate RabbitMQ or Kafka in production?
2. Does the platform team have procedures for credentials, TLS, ACLs, and monitoring for that broker?
3. Can Config Client nodes and the publishing node connect to the same broker/destination?
4. Do environments or application groups need separation via destinations and broker permissions?
5. Who is allowed to call the Bus endpoint and how will per-node refresh completion be confirmed?
6. If the broker goes down, how will the system perform compensating refreshes or restarts?

If the organization uses RabbitMQ as its standard messaging platform, choose `spring-cloud-starter-bus-amqp`. If Kafka is the standard event platform and operations already manages topics/ACLs/consumers, choose `spring-cloud-starter-bus-kafka`. If no broker exists yet and only a few instances need refreshing, consider whether triggering refresh via orchestration is simpler and more appropriate than deploying an additional message broker.

## 15. Learning Objectives

After this lesson, you should be able to:

- Explain the role of Spring Cloud Bus and the relationship between the Bus, broker, and Config Server.
- Select `spring-cloud-starter-bus-amqp` or `spring-cloud-starter-bus-kafka` appropriately based on messaging infrastructure.
- Declare dependencies with a compatible Spring Cloud BOM.
- Configure RabbitMQ via `spring.rabbitmq.*` and the Kafka binder via `spring.cloud.stream.kafka.binder.*`.
- Explain destination, Bus ID, and the requirements for nodes to participate in the same Bus.
- Use a protected `/actuator/busrefresh` endpoint to send refresh events.
- Analyze the impact when the broker, a consumer, or Config Server encounters a failure.
- Design tests and monitoring to verify that each instance processed the refresh.

**Self-check:** An organization already runs a Kafka cluster with standard TLS, SASL, and ACLs; Spring Boot services need to receive refresh events via the Bus. Select the starter, identify the Kafka binder configuration namespace, configure a shared destination, and explain why adding the RabbitMQ starter at the same time does not automatically create a failover mechanism. If a client loses its broker connection when an event is published, how should you inspect and restore that instance's configuration state?
