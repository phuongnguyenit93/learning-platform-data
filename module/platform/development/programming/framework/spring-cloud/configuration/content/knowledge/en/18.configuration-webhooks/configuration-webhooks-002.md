# Enabling spring-cloud-config-monitor and prerequisites for using the Bus

When configuration in Git changes, Config Server can read the new content, but running Config Clients do not automatically know that they need to reload their configuration. One way to trigger this is by sending a webhook from the source control system to Config Server. **`spring-cloud-config-monitor`** provides an endpoint that receives change notifications, analyzes affected files, and determines which applications need to refresh.

To propagate events to multiple clients, Config Server must be integrated with **Spring Cloud Bus** and a message broker. Monitor receives the webhook and determines the application scope; the Bus handles publishing the event to participating clients. Both components have distinct responsibilities and must be configured properly for the automated workflow to function end to end.

## 1. Role of spring-cloud-config-monitor

`spring-cloud-config-monitor` is an extension for Spring Cloud Config Server that provides an endpoint to receive notifications from source code management systems such as GitHub, GitLab, Bitbucket, or Gitea in supported webhook formats.

When a push or repository change occurs, the source control system sends an HTTP POST to the monitor endpoint. Monitor parses the payload, extracts added, modified, or removed file paths, and maps those paths to configuration application names.

For example:

- Modifying `orders-service-prod.yml` can identify the affected application as `orders-service`.
- Modifying `inventory-service.yml` can identify the affected application as `inventory-service`.
- Modifying a shared file such as `application.yml` has a broad scope because multiple applications may inherit properties from this file.

Monitor turns source-control event information into an appropriately scoped refresh signal. It does not store configuration, does not replace the Git backend, and does not itself guarantee that every client has successfully applied the new values.

## 2. Required dependencies on Config Server

To enable the monitor endpoint, add the `spring-cloud-config-monitor` dependency to the Config Server application. If you want webhooks to trigger distributed refreshes, Config Server also needs Spring Cloud Bus and the binder corresponding to your broker.

Gradle example using RabbitMQ:

```gradle
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-config-server'
    implementation 'org.springframework.cloud:spring-cloud-config-monitor'
    implementation 'org.springframework.cloud:spring-cloud-starter-bus-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

If the system uses Kafka, replace the Bus AMQP starter with the appropriate Kafka binder:

```gradle
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-config-server'
    implementation 'org.springframework.cloud:spring-cloud-config-monitor'
    implementation 'org.springframework.cloud:spring-cloud-starter-bus-kafka'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

Manage dependency versions using a Spring Cloud release train compatible with your project's Spring Boot version. Do not add multiple binders simultaneously if the architecture only uses a single broker.

Config Server still needs to be enabled with `@EnableConfigServer`:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

When the monitor dependency is on the classpath, the monitor endpoint is exposed at `/monitor`. This is a Config Monitor endpoint, not the `/actuator/monitor` Actuator endpoint.

## 3. How the /monitor endpoint receives webhooks

The source control system is configured to send webhooks to a public or internal URL of Config Server, for example:

```text
POST https://config.example.internal/monitor
```

Webhooks are typically sent on push events. The payload contains a list of commits and the added, modified, or removed file paths. Illustrative push-style payload example:

```json
{
  "commits": [
    {
      "added": [],
      "modified": [
        "application.yml",
        "orders-service-prod.yml"
      ],
      "removed": []
    }
  ]
}
```

The actual payload format depends on the Git provider and the selected event type. Config Monitor supports common webhook formats, but you must verify your provider and Spring Cloud version. Do not assume every custom webhook has a compatible structure.

High-level processing flow:

1. Config Server receives a POST at `/monitor`.
2. Monitor identifies the payload type and extracts the changed file paths.
3. Monitor determines the corresponding applications from the filenames/paths according to configuration conventions.
4. If the Bus is configured, a remote refresh event is published for the affected applications.
5. Matching clients receive the event, query Config Server, and reload configuration.

For shared files like `application.yml`, the impact scope may span multiple applications. Test the mapping for each type of path before enabling webhooks in production.

## 4. How monitor maps changed files to applications

Config Monitor uses file paths in the payload to identify which applications need to refresh. Under common Config Server file conventions:

| Changed file or path | Potentially affected application scope |
|---|---|
| `orders-service.yml` | `orders-service` |
| `orders-service-prod.yml` | `orders-service` |
| `inventory-service.yml` | `inventory-service` |
| `application.yml` | Shared configuration, may affect multiple applications |
| `application-prod.yml` | Shared configuration for applications requesting the `prod` profile |

The mapping depends on how the repository is organized and on monitor's parser. If files are placed in nested directories or use custom filenames, verify that paths are recognized properly. The application name in the filename must match the `spring.application.name` that the client sends to Config Server.

Monitor primarily determines the application scope from path changes. The specific profile a client runs with is still requested by the client when fetching configuration. A change in `orders-service-prod.yml` may cause `orders-service` instances to receive a refresh event; each instance loads configuration for its own active profiles.

For shared configuration, consider the broad broadcast scope. If `application.yml` changes, refreshing only one service can leave other applications holding stale values. Choose a refresh strategy matching the impact scope of the configuration keys.

## 5. Conditions required for monitor to propagate over the Bus

There are two scenarios to distinguish:

**Config Monitor only:** Config Server receives the webhook and analyzes changes. However, without an event distribution mechanism to clients, receiving the webhook does not automatically cause remote instances to reload configuration.

**Config Monitor combined with Spring Cloud Bus:** Config Server has the Bus starter and binder and is connected to the broker; the relevant Config Clients also participate in the same Bus. When monitor publishes a remote refresh event, the Bus distributes the event to matching nodes.

To use Bus fan-out, the following conditions are required:

1. Config Server has `spring-cloud-config-monitor` to receive webhooks.
2. Config Server has the Spring Cloud Bus starter and binder for the chosen broker.
3. Config Server connects to the broker successfully and has permission to publish.
4. The Config Clients that need to receive events also have the corresponding Bus starter/binder.
5. Clients connect to the same broker cluster and compatible messaging destination.
6. Each node has an appropriate Bus ID for event routing.
7. Clients can still reach Config Server to fetch configuration after receiving the event.

If the Bus is missing on Config Server or clients, or if nodes use different brokers/destinations, the webhook may be received without producing the expected distributed refresh. In that case, an alternative mechanism is needed, such as calling `/actuator/refresh` directly on each instance or using a separate orchestration system.

## 6. Configuring Config Server with Monitor and Bus

Example Config Server using Git and RabbitMQ:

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
          default-label: main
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
        include: health,info
```

The `/monitor` endpoint does not need to be added to `management.endpoints.web.exposure.include` because it is not an Actuator endpoint. The exposure configuration above applies only to the selected Actuator endpoints.

Broker credentials must be supplied via a secret manager or the platform's secret management mechanism. Do not commit real usernames or passwords to the repository.

## 7. Configuring Config Client to join the Bus

Each client needs the corresponding Bus dependency and broker connection settings. Example using RabbitMQ:

```gradle
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
    implementation 'org.springframework.cloud:spring-cloud-starter-bus-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

Example client configuration using the Config Data API:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    bus:
      destination: springCloudBus
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
```

Config Server and clients must join the same Bus channel used by the system. In multi-replica environments, ensure each instance has a distinct identifier and is not inadvertently isolated onto a different destination.

If the system uses Kafka, use the Bus Kafka starter and configure `spring.kafka.bootstrap-servers` along with the corresponding security settings. Do not mix a RabbitMQ binder on Config Server with a Kafka binder on clients unless an explicitly designed bridge architecture is in place.

## 8. End-to-end flow from Git push to client refresh

An automated flow typically proceeds as follows:

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Git as Git provider
    participant CS as Config Server + Monitor
    participant Broker as RabbitMQ / Kafka
    participant Client as Config Clients
    Dev->>Git: Push config commit
    Git->>CS: POST /monitor (webhook)
    CS->>CS: Parse changed paths
    CS->>Broker: Publish refresh event
    Broker-->>Client: Deliver event
    Client->>CS: Fetch current Environment
    CS-->>Client: PropertySources
    Client->>Client: Refresh supported beans
```

Steps must occur in the proper order:

1. The commit must be pushed to a branch/tag that Config Server reads from.
2. Config Server must see the new content before clients re-fetch.
3. The webhook must reach the right endpoint and the payload must be recognized by monitor.
4. The Bus must deliver the event to the clients needing updates.
5. Clients must retrieve the new configuration and apply the changes.

If a webhook arrives before Config Server's backend updates its repository state, clients may fetch an older version. With a Git backend, verify repository fetch/refresh behavior and the `version` in the Environment response when confirming a commit.

## 9. Securing the webhook endpoint

A webhook is an HTTP endpoint capable of triggering refreshes across many applications. If anyone can send payloads to `/monitor`, they can trigger unnecessary refreshes, putting load on Config Server, the broker, and clients.

Protective measures:

- Only allow incoming webhooks from controlled networks or sender sources.
- Validate webhook signatures according to the Git provider's mechanism before accepting the payload.
- If using a shared secret, store it in a secret manager and never log it.
- Use TLS to protect payloads in transit.
- Enforce authentication/authorization at a reverse proxy or in Spring Security appropriate for the webhook mechanism.
- Rate-limit and size-limit requests; reject anomalous payloads.
- Audit the repository, event type, commit ID, changed paths, and processing timestamp.
- Do not trust application/path fields from the payload without validation and normalization.

Do not assume that installing `spring-cloud-config-monitor` automatically verifies webhook signatures for all Git providers. Check the capabilities of your running version and place a signature verification layer at the gateway, reverse proxy, or an appropriate webhook handler before a payload can trigger a refresh.

## 10. Common errors

| Symptom | Cause to check | Resolution |
|---|---|---|
| Git push succeeds but no refresh occurs | Webhook not configured or wrong `/monitor` URL. | Check webhook delivery logs and HTTP response. |
| `/monitor` returns an error | Payload does not match a supported provider format or endpoint is not registered. | Check dependencies, version, event type, and payload. |
| Monitor receives payload but clients do not receive event | Config Server missing Bus/binder or unable to connect to broker. | Check Bus dependency, broker logs, and publish status. |
| Some clients do not refresh | Client missing Bus starter, wrong destination, lost broker connection, or mismatched Bus ID. | Inspect individual instances and Bus configuration. |
| Refresh completes but values stay stale | Config Server has not read new commit or client has a higher-priority property source. | Check `version`, `propertySources`, and client-side Environment. |
| Shared file changes but only one app refreshes | Mapping/path or destination targeted only a single application. | Determine impact scope and publish refresh to all apps inheriting the shared file. |
| Refresh causes load spikes | Single webhook triggers broadcast to too many clients. | Narrow scope, batch changes, or orchestrate in groups. |

## 11. Testing and operating webhooks

Before enabling webhooks in production, test with a small change and verify each stage:

1. Create a commit modifying a single application-specific file.
2. Confirm the Git provider sends the expected event to `/monitor`.
3. Check Config Server logs to see if the path and application were identified properly.
4. Confirm Config Server sees the new commit via the Environment API.
5. Verify the event is published to the broker.
6. Observe clients receiving the event and starting to fetch configuration.
7. Verify that the `Environment` and consuming beans reflect the new values.
8. Test a change in `application.yml` to confirm multi-application scope is handled properly.

Record the commit ID, the event ID from the Git provider, the list of applications identified by monitor, the Bus destination, and the refresh outcome. This information aids traceability if a service fails to receive a change.

A successful HTTP response from `/monitor` only indicates the request was accepted by the endpoint's handler; it does not prove all clients have downloaded and applied the configuration. Observe the broker and clients to confirm completion.

## 12. Summary

- `spring-cloud-config-monitor` adds the `/monitor` endpoint to Config Server to receive change webhooks from source control systems.
- Monitor inspects added/modified/removed files and maps paths to affected applications.
- Monitor does not replace Config Server and is not a message broker.
- To propagate refreshes to multiple clients, Config Server and clients need Spring Cloud Bus, a binder, and connections to the same broker/destination.
- Git webhooks trigger the workflow; Config Server must see the new commit before clients re-fetch.
- Application-specific files usually map to one application; shared files like `application.yml` can affect multiple applications.
- Secure `/monitor` with webhook verification, TLS, network restrictions, and request controls; do not assume the monitor dependency verifies signatures by itself.
- Monitor every stage from webhook, monitor, and broker to Config Client; do not treat the webhook HTTP response as proof that all instances refreshed successfully.
