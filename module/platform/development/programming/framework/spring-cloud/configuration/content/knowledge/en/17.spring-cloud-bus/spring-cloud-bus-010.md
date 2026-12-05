# Securing Bus Endpoints, Broker Connections, and Event Payloads

Spring Cloud Bus uses a message broker to transmit events between multiple Spring Boot applications. This approach lets Config Clients receive refresh commands without calling each instance manually. However, the Bus introduces two additional surfaces to protect: HTTP management endpoints such as `/actuator/busrefresh` and connections to brokers such as RabbitMQ or Kafka. Event contents must also be treated as internal data, since certain event types can carry property keys and configuration values.

A secure deployment independently governs who can invoke endpoints, who can publish/consume on the broker, and what data is placed inside events. TLS protects data in transit, authentication identifies clients, and authorization limits which clients can send or receive which events. None of these layers replaces the others.

## Learning Objectives

After this lesson, you will be able to:

- Identify Bus endpoints capable of altering configuration on one or more instances.
- Expose and authorize administrative endpoints strictly following least privilege.
- Configure RabbitMQ or Kafka connections using protected credentials.
- Restrict broker access by vhost, exchange, topic, and consumer group.
- Explain the metadata and payload typically present in a `RemoteApplicationEvent`.
- Assess the risks of emitting `EnvironmentChangeRemoteApplicationEvent` or custom events.
- Monitor, troubleshoot, and operate the Bus without leaking secrets.

## 1. Architecture and Protection Boundaries

Spring Cloud Bus connects applications through a broker. One application sends an event to a shared destination; the broker delivers the message to subscribed instances. Each receiving instance inspects the destination and performs the corresponding action, such as refreshing `Environment`.

```mermaid
flowchart LR
    A[Operator / CI pipeline] -->|HTTPS + token| B[Actuator Bus endpoint]
    B --> C[Spring Cloud Bus publisher]
    C -->|TLS + broker credentials| D[(RabbitMQ / Kafka)]
    D -->|TLS + consumer identity| E[Config Client A]
    D -->|TLS + consumer identity| F[Config Client B]
    D -->|TLS + consumer identity| G[Config Client C]
    E --> H[Refresh local Environment]
    F --> I[Refresh local Environment]
    G --> J[Refresh local Environment]
```

There are three main security boundaries:

| Boundary | Question to Answer | Controls |
|---|---|---|
| HTTP management endpoint | Who is allowed to request a broadcast or modify `Environment`? | HTTPS, authentication, authorization, network restriction, and selective exposure. |
| Message broker | Which applications may publish/consume on the Bus destination? | TLS, dedicated accounts, vhost/topic ACLs, and secret rotation. |
| Event payload | What data does the message contain and who can read it? | Minimal payload, no secrets, log control, and broker access control. |

The Bus endpoint and the broker are two independent layers. Someone unauthorized to call Actuator could still cause impact if they obtain broker credentials with publish privileges; conversely, permission to invoke the endpoint should never equate to administrative access over the entire broker.

## 2. Bus Endpoints That Must Be Controlled

Common endpoints provided by Spring Cloud Bus via Spring Boot Actuator:

| Endpoint | Effect | Risk If Called Without Authorization |
|---|---|---|
| `POST /actuator/busrefresh` | Publishes an event asking matching applications to refresh configuration. | Causes many instances to reload configuration simultaneously, driving load to Config Server or reinitializing beans. |
| `POST /actuator/busrefresh/{destination}` | Sends refresh to instances matching the destination, if supported by the version. | Unintentionally impacts a service or group of instances. |
| `POST /actuator/busenv/{name}/{value}` | Broadcasts an `Environment` property change to receiving applications. | Alters runtime behavior and may distribute sensitive values. |

Exact paths, HTTP methods, and destination routing support depend on the Spring Cloud Bus version. Verify the actual endpoints exposed in your project's release train rather than assuming identical behavior across all versions.

`busrefresh` typically sends an event instructing clients to refresh themselves; it does not send the entire `application.yml` or full Git configuration in the message. Receiving clients execute a local refresh and fetch configuration from Config Server through the configured mechanism.

`busenv` carries higher risk because environment-change events can carry both the key name and the new value. Expose this endpoint only if there is a clear use case, and never use it to transmit passwords, tokens, private keys, or personal data.

## 3. Expose Only Necessary Endpoints

Spring Boot Actuator must not expose all administrative endpoints over HTTP. A minimal configuration exposes only `health`, `info`, and the Bus endpoint actually needed:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

Add `busenv` only when the application specifically needs to update runtime properties via the Bus:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh,busenv
```

Never use `include: "*"` in production merely for inspection convenience. If another endpoint is needed, add its ID explicitly after assessing the data and actions it permits.

You can separate the management port from the business traffic port:

```yaml
server:
  port: 8080

management:
  server:
    port: 9001
```

Separating ports makes it easier to apply dedicated firewalls, network policies, or gateways to administrative traffic. A separate port alone does not create security; you must still restrict source networks and protect endpoints with authentication/authorization.

## 4. Securing Endpoints with Spring Security

The following example illustrates Spring Boot 3 and Spring Security 6: only principals with authority `SCOPE_config:refresh` may call Bus endpoints via POST. `health` and `info` are permitted per the example's policy; all other Actuator endpoints are denied in this security chain.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ManagementSecurityConfiguration {

    @Bean
    SecurityFilterChain managementSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/actuator/**")
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health", "/actuator/info").permitAll()
                .requestMatchers(
                    HttpMethod.POST,
                    "/actuator/busrefresh",
                    "/actuator/busrefresh/**",
                    "/actuator/busenv",
                    "/actuator/busenv/**"
                ).hasAuthority("SCOPE_config:refresh")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .csrf(csrf -> csrf.ignoringRequestMatchers(
                "/actuator/busrefresh",
                "/actuator/busrefresh/**",
                "/actuator/busenv",
                "/actuator/busenv/**"
            ))
            .build();
    }
}
```

This is a security chain for management paths; the application may need another chain for business APIs. JWT configuration requires the appropriate issuer/JWK or decoder settings. If not using OAuth2 Resource Server, substitute your organization's standard authentication mechanism.

In this example, the management chain uses stateless bearer tokens and exempts only the Bus paths from CSRF protection. Apply this pattern only when credentials are sent explicitly in the `Authorization` header rather than relying on automatic cookies/sessions. If a browser could send credentials via cookies, retain CSRF protection and require a CSRF token. Never disable CSRF application-wide.

Permissions should be separated by action when multiple operations teams exist. For example, a pipeline may be allowed to broadcast refreshes after a release, while permission to mutate `Environment` via `busenv` is restricted to a specialized admin group or disabled entirely.

## 5. Calling Endpoints Safely from a Pipeline

The pipeline should retrieve a short-lived token from a secret store or identity provider, then call the endpoint over HTTPS:

```bash
curl --fail-with-body -X POST \
  -H "Authorization: Bearer ${BUS_REFRESH_TOKEN}" \
  https://catalog-management.internal/actuator/busrefresh
```

Never hard-code tokens into committed scripts, shared command-line arguments, or pipeline logs. Use secret masking and scope token permissions strictly to calling the refresh endpoint.

If refreshing a single destination, use a targeted endpoint supported by your Bus version, for example:

```bash
curl --fail-with-body -X POST \
  -H "Authorization: Bearer ${BUS_REFRESH_TOKEN}" \
  https://catalog-management.internal/actuator/busrefresh/catalog-service:9001
```

The destination pattern must match actual `spring.cloud.bus.id` values and the application's `PathMatcher` rules. Never assume a bare service name always selects a single instance. Test on a canary instance and verify which instances receive the event before using in production.

HTTP success usually only indicates the endpoint accepted or published the event in its handling flow. It does not prove all consumers received it, refreshed successfully, or recreated beans. Pipelines need a verification step after emitting events.

## 6. The Broker Connection Is a Separate Security Layer

Spring Cloud Bus uses a Spring Cloud Stream binder to connect to a message broker. Every application participating in the Bus needs the matching starter, such as:

| Broker | Common Dependency |
|---|---|
| RabbitMQ | `spring-cloud-starter-bus-amqp` |
| Kafka | `spring-cloud-starter-bus-kafka` |

Spring Boot and Spring Cloud versions must align within the same release train. Choose the binder matching your organization's message broker platform and avoid adding multiple binders if the application has no need to run them.

All applications in the same Bus must share the same destination to exchange events, unless the architecture intentionally separates Buses:

```yaml
spring:
  cloud:
    bus:
      destination: config-bus
```

This destination name is an example. With RabbitMQ, it maps to the corresponding messaging resources created/used by the binder; with Kafka, it is typically a topic. Consistent naming keeps instances connected to a single event channel.

## 7. Configuring RabbitMQ with TLS and a Dedicated Virtual Host

RabbitMQ configuration example:

```yaml
spring:
  rabbitmq:
    host: ${BUS_RABBITMQ_HOST}
    port: 5671
    username: ${BUS_RABBITMQ_USERNAME}
    password: ${BUS_RABBITMQ_PASSWORD}
    virtual-host: /config-bus
    ssl:
      enabled: true
  cloud:
    bus:
      destination: config-bus
```

In this example, credentials come from environment variables supplied by a secret store or deployment platform. Port `5671` is commonly used for AMQPS; confirm port and certificate details against your actual broker setup.

Create separate accounts for Config Server and Config Client groups. Grant least-privilege permissions on the required vhost and exchanges/queues. Avoid using the `guest` account, administrator accounts, or a single credential shared across all workloads.

In RabbitMQ, vhost rights and exchange/queue permissions must match the binder's expectations. Some resources can be auto-declared by the binder if the account has `configure` permission; if the organization pre-provisions resources, remove `configure` permission and grant only the needed `read`/`write` rights. Inspect the exact exchange, queue, and routing key names created by your binder version before authoring policies.

TLS protects data in transit. If mutual authentication is required, configure truststore/keystore or an SSL bundle per your Spring Boot version and organizational PKI policy. Never disable hostname or certificate verification to work around TLS errors.

## 8. Configuring Kafka with SASL_SSL and ACLs

Kafka binder configuration example:

```yaml
spring:
  cloud:
    bus:
      destination: config-bus
    stream:
      kafka:
        binder:
          brokers: ${BUS_KAFKA_BROKERS}
          configuration:
            security.protocol: SASL_SSL
            sasl.mechanism: SCRAM-SHA-512
            sasl.jaas.config: ${BUS_KAFKA_JAAS_CONFIG}
```

`BUS_KAFKA_JAAS_CONFIG` contains login configuration supplied by a secret store. Never commit JAAS values containing real usernames/passwords to Git. For clusters using OAuth or mTLS, select the corresponding authentication mechanism instead of copying SCRAM settings.

An application's Kafka principal needs ACLs on the Bus topic and corresponding consumer group. Producer rights normally require write access to the topic; consumer rights require read access to the topic and group membership. Never grant cluster-wide rights or topic creation/deletion rights if the application does not need them.

When running multiple environments, separate credentials and topics/destinations per environment so production events are never consumed by test consumers or vice versa. ACLs should be scoped per service or workload group and verified during credential rotation.

## 9. Instance Identifiers and Destinations

Spring Cloud Bus needs an instance identifier to route events. You can configure `spring.cloud.bus.id` following your system's convention. IDs must be unique within the Bus scope; if multiple instances share the same ID, destination routing may behave unexpectedly.

Example configuring an ID with application, port, and instance segments:

```yaml
spring:
  application:
    name: catalog-service
  cloud:
    bus:
      id: ${spring.application.name}:${server.port}:${INSTANCE_ID}
```

`INSTANCE_ID` must be uniquely provisioned by the application's runtime platform. Destinations are typically matched against IDs using `PathMatcher`; patterns can target one instance or a group. Verify destination syntax for the exact Spring Cloud Bus version in use.

Never include sensitive information in a Bus ID. IDs can appear in logs, traces, or event and broker metadata.

## 10. Contents of a RemoteApplicationEvent

Spring Cloud Bus transports remote events based on the `RemoteApplicationEvent` class. An event carries metadata for routing and identification, plus a payload specific to the event type.

Common metadata fields include:

| Component | Meaning |
|---|---|
| Event type | Action or event kind, such as refresh or environment change. |
| Event ID | Identifier aiding tracking and duplicate handling per framework rules. |
| `originService` | ID of the service/instance emitting the event. |
| `destinationService` | Target recipient or routing pattern; may match multiple instances. |
| Specific payload | Data needed for that concrete event type. |

Field names, serialization layout, and wire headers depend on the Spring Cloud Bus version, Spring Cloud Stream binder, and message converter. Do not write external consumers based on a guessed sample JSON; if integration is needed, use supported APIs/event classes and inspect the actual schema of your release train.

### RefreshRemoteApplicationEvent

A refresh event mainly carries information required for routing and instructing receiving instances to run local refreshes. It does not need to carry full `PropertySource` contents or passwords from Config Server. Receiving instances reload configuration from their configured source.

### EnvironmentChangeRemoteApplicationEvent

An environment-change event can carry property key names and values to apply. This is why the `busenv` endpoint must be strictly guarded: transmitted values can be broadcast to many instances and retained in brokers, logs, or traces depending on infrastructure settings.

### Custom RemoteApplicationEvent

Applications can define custom events when transmitting business or operational notifications between services. Such event classes must be registered/scanned per your Spring Cloud Bus version's mechanism, and sending/receiving apps must share compatible classes and schemas. With custom events, applications commonly use `@RemoteApplicationEventScan` to register the package containing remote event classes. Restrict scanned packages and include only reviewed event types; never scan a broad package containing unrelated classes.

Custom payloads should be small, schema-versioned, and contain only the data consumers need to act. Never send large domain objects, tokens, credentials, private keys, or personal data without explicit justification and appropriate safeguards.

## 11. Never Put Secrets Inside Events

A message broker is not a secret manager. Events may persist in queues/topics, backups, dead-letter queues, traces, or broker administration consoles. Therefore:

- Never send passwords, API tokens, private keys, cookies, or credentials in event payloads.
- Never use `/actuator/busenv` to distribute secrets across instances.
- Send only a secret reference name or version identifier when consumers can fetch the value directly from a secret store with their own privileges.
- Never log full serialized events in production.
- Restrict broker message read permissions and retention periods according to operational requirements.
- Enable TLS in transit and broker encryption at rest where supported by the platform.

For example, instead of sending `database.password` alongside its new value, the event should only notify that the secret version changed. Each instance authorized to read the secret store fetches the approved version itself. This avoids spreading secrets over the message bus and preserves per-workload access boundaries.

## 12. Governing Custom Events and Schema Compatibility

Custom events expand Bus capabilities but also widen the data-processing surface. Before deploying, clearly define:

1. Which event classes are allowed to be emitted and which applications may consume them.
2. Which payload fields are required, their data types, and size limits.
3. Schema versioning and how new or deprecated fields are handled.
4. How consumers handle duplicate or delayed events.
5. Whether logs, traces, and dead-letter queues mask sensitive data.

Applications sharing a Bus are often deployed independently. When evolving event classes, use backward-compatible changes during rolling upgrades: older consumers safely ignore new fields, or producers avoid sending newly required fields until all consumers are upgraded. Never change the semantics of an active field without a migration plan.

Event handlers should be idempotent if actions can be replayed. Use event IDs or business keys to detect duplicate handling where appropriate; never assume every broker/binder guarantees each consumer sees a message only once under all failure modes.

## 13. Observing and Auditing the Bus

Bus operations require monitoring across the endpoint, broker, and consumers:

- Bus endpoint call counts, caller identity, and HTTP status codes.
- Successful/failed event publish counts and broker authentication errors.
- Consumer lag, queue depth, unacknowledged messages, and dead-letter counts.
- Event type, origin, destination, event ID, and emit/receive timestamps.
- Count of instances receiving events and subsequent refresh outcomes.
- Broker connections, TLS handshakes, credential expirations, and ACL denials.

You can enable Bus tracing if supported by your version and configuration, provided trace read permissions are restricted and payloads containing config values are not logged. Logs should focus on investigative metadata rather than dumping entire messages.

An HTTP 2xx from the endpoint does not mean all instances finished refreshing. Include a post-emit verification step, such as checking the Config Server revision, health/readiness, and a safe config indicator on each instance.

## 14. Diagnosing Endpoint and Broker Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| HTTP 404 | Endpoint not exposed, wrong base path, or endpoint absent in current version | Check Actuator exposure, management port, and endpoint IDs. |
| HTTP 401 | Missing or invalid token | Check issuer, audience, expiry, and pipeline credentials. |
| HTTP 403 | Principal lacks authority or blocked by CSRF protection | Check security rules, scopes/roles, and CSRF policy. |
| Endpoint returns success but clients do not react | Broker publish/consume error, wrong destination, or clients not subscribed to same Bus | Check publisher logs, binder, broker ACLs, and consumers. |
| Broker connection refused | Host, port, DNS, firewall, or broker unavailable | Check network connectivity and broker health. |
| TLS handshake failed | Certificate, truststore, hostname, or protocol mismatch | Inspect certificate chains and mutual TLS settings. |
| SASL/AMQP authentication failed | Wrong username/password, SASL mechanism, vhost, or ACL | Verify credentials and permissions on the specific resource. |
| Only some instances receive events | Different destination, Bus ID, broker cluster, or consumer group | Compare configuration and metadata across instances. |

Investigate in order: HTTP endpoint → application publish → broker message receipt → consumer subscription → event routing → local refresh action. Do not change tokens, ACLs, destinations, and Bus IDs all at once, as doing so obscures the root cause.

## 15. Safe Refresh Release Workflow

A pipeline can operate in this sequence:

1. Verify the configuration commit/tag has been reviewed.
2. Confirm Config Server is serving the expected application, profile, and label.
3. Call the Bus endpoint using a short-lived token scoped strictly to refresh.
4. Record event ID, origin, and destination at a safe metadata level.
5. Monitor broker publish/consume and the status of receiving instances.
6. Verify health, readiness, and revision/config version on instances.
7. If a subset of instances fails to update, target that specific destination or perform a rolling restart per runbook.
8. If the new configuration causes errors, roll back the revision and emit a refresh using a tested procedure.

For high-risk changes, refresh a canary first before broadcasting system-wide. Rate-limit event emission to prevent repeated bean reinitialization, Config Server spikes, or concurrent connection storms to databases.

## 16. Key Takeaways

- Spring Cloud Bus distributes events via a broker; Actuator endpoints are only one way to emit events.
- Expose `busrefresh` and `busenv` only when needed; protect them with HTTPS, authentication, and authorization.
- Brokers need TLS, dedicated credentials, and ACLs scoped by vhost/topic/consumer group.
- Endpoint security and broker security are two independent layers; both must be configured.
- `RemoteApplicationEvent` carries routing metadata and an event-specific payload; wire layout depends on version/binder.
- Refresh events do not need to carry full configuration; receiving clients reload `Environment` themselves.
- `busenv` and custom events can carry configuration values; never put secrets in payloads.
- Track event IDs, origin, destination, broker health, and consumer state; HTTP success does not prove all instances refreshed.
- Use compatible schemas, idempotent handlers, and canary/rollback workflows for critical changes.

When endpoints, the broker, and event payloads are all protected together, Spring Cloud Bus can distribute refresh actions across many applications while preserving access boundaries. Treat every event as operational data that may be stored, read, and replayed; keep payloads minimal and verify outcomes at every layer before considering a refresh wave complete.

## References

- [Spring Cloud Bus Reference](https://docs.spring.io/spring-cloud-bus/reference/)
- [Spring Cloud Bus – Actuator Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/actuator.html)
- [Spring Boot – Actuator Endpoint Security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Cloud Stream – Binder Configuration](https://docs.spring.io/spring-cloud-stream/reference/spring-cloud-stream/binding-properties.html)
