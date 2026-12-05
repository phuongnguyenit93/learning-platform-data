# Configuring the Broker and Connections on Config Server and Clients

Spring Cloud Bus distributes events across multiple Spring Boot applications through a message broker. In a Spring Cloud Config setup, Config Server and Config Clients connect to the broker so an event such as a refresh can be sent from one instance and received by others.

For the Bus to work, participating components must use compatible broker settings: the same binder type, the same broker address, the same destination, and appropriate credentials. Config Server is typically the point that publishes events after configuration has been updated; each Config Client receives the event and re-reads configuration from Config Server. The broker distributes the signal, while the configuration content itself is still fetched from Config Server according to each client's application, profile, and label.

## 1. Connection Architecture

Spring Cloud Bus relies on a Spring Cloud Stream binder to connect to a message broker. Two common choices are RabbitMQ and Apache Kafka. In a deployment, Config Server and Config Clients must join the same Bus destination to send and receive events over the same channel.

```mermaid
flowchart LR
    Git[(Config Repository)] --> CS[Config Server]
    CS -->|Read configuration| C1[Config Client A]
    CS -->|Read configuration| C2[Config Client B]
    CS -->|Read configuration| C3[Config Client C]
    CS <-->|Publish / consume events| B[(RabbitMQ or Kafka)]
    C1 <-->|Consume / publish events| B
    C2 <-->|Consume / publish events| B
    C3 <-->|Consume / publish events| B
```

Role of each component:

| Component | Responsibility |
|---|---|
| Config Repository | Stores managed configuration versions |
| Config Server | Serves `Environment` by application/profile/label and can publish Bus events |
| Config Client | Receives events, reloads configuration from Config Server, and updates `Environment` |
| Message broker | Forwards events between applications participating in the Bus |
| Actuator Bus endpoint | Provides an HTTP endpoint for operators to publish events such as refresh |

The Bus does not push full YAML or properties contents through the broker. The event tells clients that an action is needed; each client connects to Config Server to retrieve the configuration matching its own identity. Therefore, Config Server must remain reachable from clients at refresh time.

## 2. Choosing the Broker and Dependencies

Each application participating in the Bus needs the Spring Cloud Bus dependency matching the chosen broker. With Maven, you can use one of the following two starters:

**RabbitMQ:**

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-amqp</artifactId>
</dependency>
```

**Apache Kafka:**

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bus-kafka</artifactId>
</dependency>
```

Config Server and every Config Client need the corresponding starter if they participate in sending/receiving events. Clients still need `spring-cloud-starter-config`; Config Server still needs `spring-cloud-config-server`. The component exposing the HTTP trigger needs Spring Boot Actuator.

Example core dependencies for a Config Server using RabbitMQ:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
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

Example core dependencies for a Config Client:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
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

If using Kafka, replace `spring-cloud-starter-bus-amqp` with `spring-cloud-starter-bus-kafka` across all applications joining the same Bus. Manage Spring Boot and Spring Cloud versions with a compatible BOM; do not mix starter versions across release trains manually.

## 3. Shared Bus Configuration

Participating applications must agree on the Bus destination. The common property is `spring.cloud.bus.destination`; if omitted, Spring Cloud Bus uses the default destination of the version in use (typically `springCloudBus`). Setting the destination explicitly makes server and client configurations easier to compare:

```yaml
spring:
  cloud:
    bus:
      destination: config-events
```

This value must be consistent across Config Server and all Config Clients joining the same Bus. If a client uses a different destination, it may connect to the broker successfully but fail to receive events published on the other destination.

Do not share a single destination across systems that do not share the same trust boundary or operational lifecycle. Separate destinations by environment or service group to prevent events from a test environment from affecting production.

## 4. Configuring RabbitMQ on Config Server and Clients

With RabbitMQ, each application needs the broker address, virtual host, and assigned credentials. Example configuration using environment variables for sensitive settings:

```yaml
spring:
  rabbitmq:
    addresses: ${BUS_RABBITMQ_ADDRESSES:localhost:5672}
    username: ${BUS_RABBITMQ_USERNAME}
    password: ${BUS_RABBITMQ_PASSWORD}
    virtual-host: ${BUS_RABBITMQ_VHOST:/config}
    ssl:
      enabled: ${BUS_RABBITMQ_SSL:false}

  cloud:
    bus:
      destination: config-events
```

The local example uses `localhost:5672` and TLS disabled for illustration. In shared environments, supply the broker URL, username, password, and virtual host from a secret manager or deployment platform; enable TLS and verify certificates according to infrastructure policy.

Apply the corresponding connection configuration on Config Server and each Config Client. Applications must have publish and consume permissions on the required destination. Provision dedicated accounts or least-privilege permissions per application group rather than using a broker administrator account.

RabbitMQ typically uses exchanges/queues managed by the binder based on the destination and binding configuration. There is no need to create topology manually if applications are configured for automatic binder declaration and accounts have appropriate permissions. If infrastructure requires manual topology management, align destination names, exchanges, queues, and access permissions with your version's binder configuration.

### 4.1. Configuring with Host and Port

If not using `addresses`, you can declare host and port separately:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    username: ${BUS_RABBITMQ_USERNAME}
    password: ${BUS_RABBITMQ_PASSWORD}
    virtual-host: /config
    ssl:
      enabled: true
```

Port `5671` is commonly used for AMQPS, though the actual endpoint depends on broker configuration. Do not assume changing the port alone enables TLS; you must enable SSL and configure an appropriate truststore/certificate.

## 5. Configuring Kafka on Config Server and Clients

With Kafka, applications must point to the same cluster and use the same destination topic for the Bus:

```yaml
spring:
  kafka:
    bootstrap-servers: ${BUS_KAFKA_BOOTSTRAP_SERVERS:localhost:9092}
    properties:
      security.protocol: ${BUS_KAFKA_SECURITY_PROTOCOL:PLAINTEXT}

  cloud:
    bus:
      destination: config-events
```

The example above uses `PLAINTEXT` for a local lab. In production environments, use `SASL_SSL` or the security mechanism supported by the Kafka cluster, and provide truststores/credentials via a secret manager or protected environment variables.

Illustrative SASL configuration example:

```yaml
spring:
  kafka:
    bootstrap-servers: ${BUS_KAFKA_BOOTSTRAP_SERVERS}
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: ${BUS_KAFKA_SASL_JAAS_CONFIG}

  cloud:
    bus:
      destination: config-events
```

`BUS_KAFKA_SASL_JAAS_CONFIG` must be supplied as a secret; never write a JAAS string containing usernames/passwords into the repository. The SASL mechanism name and security protocol must match the Kafka cluster listener configuration.

The Kafka binder manages producers/consumers and subscriptions per destination. Verify ACL permissions for topics, consumer groups, and metadata operations required by the binder. If the topic is pre-created, confirm retention, replication factor, and partition count match cluster operational standards.

## 6. Keeping Bus Configuration Consistent Across Applications

A system with Config Server and multiple clients can share a common Bus configuration block. Example local file or deployment configuration for each application:

```yaml
spring:
  cloud:
    bus:
      destination: config-events

  rabbitmq:
    addresses: ${BUS_RABBITMQ_ADDRESSES}
    username: ${BUS_RABBITMQ_USERNAME}
    password: ${BUS_RABBITMQ_PASSWORD}
    virtual-host: ${BUS_RABBITMQ_VHOST:/config}
    ssl:
      enabled: true
```

If choosing Kafka, replace the `spring.rabbitmq` section with the corresponding `spring.kafka` block. Do not configure half the applications for RabbitMQ and the other half for Kafka on the same Bus destination expecting them to communicate automatically; the two brokers do not share messages without a purpose-built bridge.

Values that must remain consistent:

- Bus starter/binder type.
- Cluster or broker address.
- `spring.cloud.bus.destination`.
- Authentication mechanism and publish/consume permissions.
- TLS, trust chain, and network policies.
- Per-instance identity configuration if the organization customizes Bus IDs.

Spring Cloud Bus generates an instance identifier to avoid reprocessing events emitted by the instance itself and to support routing. By default, the framework builds the ID from application/instance metadata. If you customize `spring.cloud.bus.id`, guarantee that the ID is unique for every running instance; duplicate IDs can cause unexpected routing or event suppression.

## 7. Exposing the Refresh-Publishing Endpoint

To send refresh events via the Bus, the publishing application needs the Bus starter and the `busrefresh` Actuator endpoint. Example on Config Server:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

Once new configuration has been committed to the backend and Config Server can read the new version, send a POST:

```bash
curl -i -X POST "https://config-server.internal/actuator/busrefresh"
```

The endpoint publishes a refresh event onto the Bus. Participating Config Clients receive the event and reload configuration from Config Server. Each client uses its own application/profile/label to fetch the right configuration set.

If you want to publish events from a Config Client or another administrative application, that application must also join the same Bus and have publish permission. Usually, a clear single publishing point—such as Config Server or a control service—is chosen to simplify access control and auditing.

### 7.1. Scoping Refreshes to a Target Destination

Some versions of Spring Cloud Bus support an endpoint with a destination path to restrict the event to a matching group of applications/instances. Example endpoint form:

```text
POST /actuator/busrefresh/{destination}
```

The destination is matched against applications' Bus identifiers according to the rules of the version in use. Check your version's documentation and test in staging before using in production. If destination is omitted, the refresh event is typically broadcast to participating Bus instances.

## 8. Verifying Broker Connectivity and the First Event

Verify each layer before attempting a system-wide refresh:

1. **Network check:** from Config Server and each client, confirm DNS, routes, firewalls, and broker ports are reachable.
2. **Authentication check:** confirm username/password, virtual host, or Kafka ACLs are accepted.
3. **TLS check:** verify certificates, hostnames, and trust chains if using TLS.
4. **Binder check:** inspect startup logs to confirm the binder creates connections and bindings successfully.
5. **Destination check:** confirm all applications use the same `spring.cloud.bus.destination`.
6. **Instance identity check:** ensure Bus IDs do not collide if customized.
7. **Test event:** call `busrefresh` in a test environment and observe event-receipt logs on clients.
8. **Configuration check:** verify clients read the new values from Config Server and refresh-capable beans applied the changes.

To inspect the broker at the infrastructure level, use RabbitMQ or Kafka administration tools to observe connections, exchanges/topics, queues/consumer groups, message rates, and consumer lag. Do not rely solely on Config Server returning HTTP 200: the endpoint may accept the request while clients still fail to receive the event if bindings or destinations are misconfigured.

## 9. Monitoring and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Config Server fails to start | Missing Bus starter, invalid broker URL, or invalid credentials | Check dependencies, binder logs, hostname, and broker permissions |
| Client connects to broker but misses events | Mismatched destination, binding failure, or client not in the same Bus | Compare `spring.cloud.bus.destination`, binder config, and consumer logs |
| Some clients receive, others do not | Network, credentials, ACLs, or instance-specific consumer binding | Check connections, consumer status, and individual client logs |
| `busrefresh` returns `404` | Endpoint not exposed or wrong management path/port | Check `management.endpoints.web.exposure.include`, base path, and management port |
| `busrefresh` returns `401`/`403` | Missing authentication, permissions, or blocked by CSRF | Inspect `SecurityFilterChain` and admin endpoint permissions |
| Client receives event but config unchanged | Config Server lacks new data or client uses wrong profile/label | Call the Environment endpoint and inspect client metadata |
| Some beans retain old values | Bean does not support rebind/refresh scope or copied the value | Inspect bean lifecycle, `@RefreshScope`, and runtime behavior |
| Events duplicated or routed abnormally | Duplicate custom Bus IDs or unexpected apps publishing events | Check instance IDs and event origin/destination logs |
| Kafka consumer lag increases | Slow client processing, overloaded broker, or suboptimal consumer config | Monitor lag, throughput, partitions, and consumer errors |
| RabbitMQ queue builds backlog | Clients stopped consuming, wrong queue binding, or access permissions | Check queue depth, consumer count, connections, and broker logs |

When an event is received but a client fails to fetch configuration, investigate the client-to-Config-Server path separately from the client-to-broker path. These two connections serve different purposes and can fail independently.

## 10. Securing the Broker and Administrative Endpoints

Because the Bus can broadcast signals that change the behavior of many applications, both the broker and the event-publishing endpoint are critical administrative components.

- Use TLS for connections between applications and the broker; verify certificates instead of ignoring trust errors.
- Provision dedicated accounts or principals with least-privilege permissions to publish/consume only the intended destination.
- Separate broker vhosts, topics, or ACLs across dev, staging, and production.
- Store credentials in a secret manager or the platform's secret system; never commit passwords, SASL JAAS strings, or private keys.
- Restrict network access to the broker and management endpoints.
- Protect `/actuator/busrefresh` with authentication, authorization, and HTTPS.
- Audit who published events, timestamps, destinations, and outcomes; do not log secret contents.
- Monitor broker availability, connection counts, queue depth, or consumer lag.

Do not expose all Actuator endpoints just to use the Bus. Expose only necessary endpoints and configure explicit access rules. With Spring Security, POST requests may require a CSRF token depending on configuration; do not disable CSRF globally just to make the endpoint work.

## 11. Workflow for Updating Configuration Across Multiple Clients

A safe operational workflow can follow these steps:

1. Modify configuration in Git, JDBC, Vault, or the active backend; review and release versions per workflow.
2. Verify Config Server returns the new values for a representative application/profile/label.
3. Confirm Config Server and clients are connected to the same broker, destination, and security setup.
4. Issue `POST /actuator/busrefresh` from an authorized administrative point.
5. Observe event logs on clients and consumer status on the broker.
6. Verify each application group loaded the new configuration; inspect beans and business functionality.
7. Monitor errors, latency, and instance health after refresh.
8. If a change causes an incident, restore the previous configuration version and publish a new refresh event—or perform a rolling restart if the property cannot be hot-reloaded.

The Bus distributes events; it does not guarantee every bean can be hot-reloaded. Settings affecting server ports, SSL contexts, pools, or startup-only resources may still require a restart/redeploy. For high-impact changes, refresh a small group and verify before expanding the scope.

## 12. Deployment Checklist

- [ ] Config Server has the Bus starter matching the selected broker.
- [ ] All Config Clients needing events have the same Bus starter/binder.
- [ ] All applications point to the right broker cluster.
- [ ] `spring.cloud.bus.destination` matches across the same Bus scope.
- [ ] Credentials, TLS, vhost/topic, and ACLs are verified.
- [ ] Default or custom Bus ID is unique per instance.
- [ ] Actuator exposes `busrefresh` on the right management port/base path.
- [ ] The event-publishing endpoint is protected by authentication and authorization.
- [ ] Tested an event in staging and confirmed clients receive the event.
- [ ] Verified clients reload configuration and beans apply the new values.
- [ ] Broker monitoring and a rollback/restart plan are in place.

When Config Server and Config Clients connect to the same broker, use a consistent destination, and have appropriate permissions, Spring Cloud Bus can distribute refresh events to many instances. Stable operations require verifying both paths: event delivery through the broker and each client's configuration reload from Config Server. Combining security, monitoring, and post-refresh verification ensures configuration changes are applied in a controlled manner across the system.
