# Application Structure: Configuration, Handlers, Services, and DTOs

An RSocket application using Spring Boot should be organized so that each component has a clear responsibility: configuration sets up transports and codecs, handlers receive routes and map messages, services execute business logic, and DTOs define the data exchanged between client and server. This structure makes the application easier to test, evolve from request-response to streaming, and switch between TCP and WebSocket transports without coupling business logic to connection details.

RSocket supports request-response, fire-and-forget, request-stream, and request-channel. These interaction models differ in payload cardinality and directionality, yet they can share the same controller-handler, service, and DTO structure. A handler receives data from RSocket, calls a service that returns a `Mono` or `Flux`, and lets Spring convert the result into protocol frames. Services focus on business rules; DTOs keep the contract stable across client and server versions.

## 1. Separating Responsibilities by Layer

A typical structure can be divided into the following groups:

| Component | Responsibility | Example |
|---|---|---|
| `config` | Configures transport, codecs, metadata, security, and shared beans | `RSocketConfiguration` |
| `handler` or `web` | Receives routes, reads payloads/metadata, invokes services, and defines interaction models | `DeviceHandler` |
| `service` | Executes use cases and coordinates repositories and dependencies | `DeviceService` |
| `domain` | Internal domain models and business rules | `Device`, `DeviceState` |
| `dto` or `contract` | Request/response types exchanged over the network | `DeviceQuery`, `DeviceStatusDto` |
| `repository` | Data access using an appropriate API, preferring reactive when inside a non-blocking pipeline | `DeviceRepository` |
| `error` | Business exceptions, error codes, and error mapping | `DeviceNotFoundException` |

Example directory tree:

```text
src/main/java/com/example/realtime/
├── RealtimeApplication.java
├── config/
│   ├── RSocketConfiguration.java
│   └── SecurityConfiguration.java
├── handler/
│   ├── DeviceHandler.java
│   └── TelemetryHandler.java
├── service/
│   ├── DeviceService.java
│   └── TelemetryService.java
├── repository/
│   └── DeviceRepository.java
├── domain/
│   ├── Device.java
│   └── DeviceState.java
├── dto/
│   ├── DeviceQuery.java
│   └── DeviceStatusDto.java
└── error/
    ├── DeviceNotFoundException.java
    └── ApiError.java
```

This is a reference layout, not a mandatory Spring structure. For small applications, some packages can be combined; for larger systems, you can organize by feature such as `device`, `telemetry`, `orders`, with separate handlers, services, and DTOs inside each feature. The key is to avoid letting a controller simultaneously decode protocol frames, hold all business logic, query the database, and format responses.

## 2. Project Configuration and RSocket Transport

A Spring Boot application needs RSocket support dependencies. With Gradle, you can use the starter managed by Spring Boot dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
    implementation 'org.springframework.boot:spring-boot-starter-validation'

    // Add a data starter suited to your system, such as R2DBC,
    // if services use a reactive database.
}
```

Do not manually pin individual Spring Messaging, Reactor, or RSocket versions when Spring Boot dependency management already manages them. Choose a Spring Boot release line compatible with your JDK and the rest of the project's libraries.

Example TCP server configuration in `application.yml`:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000

server:
  shutdown: graceful
```

For WebSocket, configure the transport and mapping path according to the Spring Boot version in use, for example:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
      port: 8080
```

TCP and WebSocket are transport choices; business routes and services should not depend on which transport the client uses to connect. `server.shutdown: graceful` is Spring Boot's lifecycle setting for framework-supported web servers; do not assume it automatically replaces draining procedures for every RSocket TCP transport. Check the specific transport and manage lifecycle explicitly if the application binds a server outside auto-configuration.

Java configuration classes should only declare components that require customization. For example, if the application needs custom codecs or metadata extractors, it can provide `RSocketStrategies`:

```java
@Configuration
public class RSocketConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
            .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
            .build();
    }
}
```

Typical imports include `RSocketStrategies`, `Jackson2JsonEncoder`, `Jackson2JsonDecoder`, and `@Configuration`/`@Bean`. The example illustrates registering JSON codecs; in real applications, check the default codecs already configured by Spring Boot to avoid adding duplicate decoders or accidentally dropping codecs needed for other data types. Customize only when the contract requires specific formats or metadata.

## 3. DTOs as the Network Exchange Contract

A DTO (Data Transfer Object) describes the data crossing the client-server boundary. A DTO should not be a database entity or an internal domain object. Sending entities directly can cause storage schema changes to unintentionally alter the API; entities may also contain internal fields that should not be exposed.

Example request and response for a device status route:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record DeviceQuery(
    @NotBlank
    @Size(max = 80)
    String deviceId
) {}
```

```java
import java.time.Instant;

public record DeviceStatusDto(
    String deviceId,
    String state,
    Instant observedAt,
    String firmwareVersion
) {}
```

`DeviceQuery` defines the input and data constraints. `DeviceStatusDto` contains only the information needed by the client. Fields can be added following compatibility rules, but existing field meanings or data types should not be changed without a versioning plan.

For DTOs, define:

- Field names, data types, units of measurement, and timestamp formats.
- Required fields, optional fields, and default values.
- String length limits, element count limits, and payload size limits.
- Compatibility rules when adding or removing fields.
- Which information is safe to expose publicly and which is internal-only.
- MIME types and codecs used for serialization/deserialization.

Avoid using `Map<String, Object>` for every request just to skip defining DTOs. Dynamic types weaken contract checking, complicate validation, and easily cause errors when client and server versions differ. Use flexible structures only when the schema is genuinely user-defined and backed by clear validation mechanisms.

## 4. Handlers Receive Routes and Coordinate Interactions

In Spring Messaging, `@MessageMapping` marks a method that handles an RSocket route. The handler is responsible for reading payloads and metadata, validating input at the boundary, invoking the service, and returning a result type matching the interaction model.

Example request-response handler:

```java
import jakarta.validation.Valid;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class DeviceHandler {
    private final DeviceService deviceService;

    public DeviceHandler(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.status")
    public Mono<DeviceStatusDto> status(
            @Valid @Payload DeviceQuery query) {
        return deviceService.getStatus(query.deviceId());
    }
}
```

The handler does not need to know how the service queries the database. It only receives the contract and delegates the call to the service. Spring turns `Mono<DeviceStatusDto>` into a request-response reply.

For streaming routes, the return type is `Flux`:

```java
@MessageMapping("devices.telemetry")
public Flux<TelemetryDto> telemetry(@Payload TelemetryQuery query) {
    return telemetryService.stream(query.deviceId());
}
```

For request-channel, a handler can accept an input `Flux` and return an output `Flux`:

```java
@MessageMapping("chat.channel")
public Flux<ChatReplyDto> chat(@Payload Flux<ChatMessageDto> incoming) {
    return incoming.concatMap(chatService::reply);
}
```

`concatMap` processes each message in order and waits for the inner publisher to complete before moving to the next message. If business rules allow parallel processing, you can use `flatMap` with bounded concurrency; specify clearly whether replies are allowed to complete out of order.

Fire-and-forget can be represented by a handler returning no response payload or `Mono<Void>`, depending on the framework contract and implementation. Distinguish between the server having received a request and a background task having completed; if the client needs confirmation, request-response is usually more appropriate.

## 5. Services Contain Business Logic and Stay Reactive

Services should express use cases in terms of domain types or mapped DTOs. Interfaces decouple handlers from concrete implementations:

```java
public interface DeviceService {
    Mono<DeviceStatusDto> getStatus(String deviceId);
}
```

An implementation can work with a reactive repository:

```java
@Service
public class DefaultDeviceService implements DeviceService {
    private final DeviceRepository repository;

    public DefaultDeviceService(DeviceRepository repository) {
        this.repository = repository;
    }

    @Override
    public Mono<DeviceStatusDto> getStatus(String deviceId) {
        return repository.findById(deviceId)
            .switchIfEmpty(Mono.error(
                new DeviceNotFoundException(deviceId)))
            .map(device -> new DeviceStatusDto(
                device.id(),
                device.state().name(),
                device.observedAt(),
                device.firmwareVersion()
            ));
    }
}
```

The service is responsible for mapping domain objects to DTOs and enforcing business rules. Handlers should not construct SQL queries, make authorization decisions, or handle complex domain branching.

Keep the pipeline non-blocking end to end whenever possible. If a repository uses synchronous JDBC/JPA, do not invoke it directly on the EventLoop. Prefer R2DBC or reactive APIs; if a blocking library must be integrated, isolate the call onto an appropriate scheduler and bound concurrency. Do not call `.block()` inside a handler or a service invoked from a reactive pipeline.

## 6. DTOs, Domain, and Repositories Should Not Depend on Each Other

Data typically flows in this direction:

```mermaid
flowchart LR
    A[RSocket frame] --> B[Spring message conversion]
    B --> C[Request DTO]
    C --> D[Handler]
    D --> E[Service / use case]
    E --> F[Repository / external client]
    F --> G[Domain result]
    G --> H[Response DTO]
    H --> I[Spring encoder]
    I --> J[RSocket response frame]
```

DTOs are the external contract; domain objects are the internal model; repositories are the data retrieval/persistence detail. Services sit in the middle to coordinate. When switching from one database engine to another, handlers and DTOs should not have to change if the business contract remains the same.

Do not return entities with lazy relations or ORM proxies directly over RSocket. Serialization can trigger unintended queries, cause session errors, or leak unauthorized data. Map explicitly to a DTO before returning a response.

## 7. Configuring Codecs and Metadata as Needed

An RSocket payload has data and metadata. Codecs convert DTOs to bytes and back; metadata extractors turn metadata entries into headers or values usable in handlers.

For custom metadata, client and server must agree on MIME types and register decoding rules. For instance, you can define `TenantMetadata` or `TraceMetadata`, then extract them into headers so handlers can read them via `@Header`. Do not stuff tenant IDs, trace IDs, or tokens into business DTOs when they represent request control information.

Guiding principles:

- Use data for business content; use metadata for routing, tracing, tenant context, or authentication credentials as defined by the contract.
- Limit data and metadata sizes before deep decoding.
- Accept only supported MIME types; reject or ignore optional entries according to compatibility policies.
- Do not log access tokens, session keys, or sensitive payloads.
- Do not trust a tenant ID or role sent by a client unless it has been authenticated and authorized on the server.

## 8. Handling Errors at the Handler Boundary

Services should emit domain-meaningful exceptions such as `DeviceNotFoundException`, `DeviceOfflineException`, or `QuotaExceededException`. Handlers or a centralized error-handling layer map those errors to an appropriate response or error contract.

Example exception:

```java
public class DeviceNotFoundException extends RuntimeException {
    public DeviceNotFoundException(String deviceId) {
        super("Device not found: " + deviceId);
    }
}
```

You can use `@MessageExceptionHandler` in a controller or a centralized error-handling mechanism to standardize responses. Decide clearly which errors are application-level errors for a single stream, which should terminate the connection, and which should be represented as a status-bearing response DTO. Never return stack traces, SQL statements, or secret information to clients.

If a `Mono` completes empty, the client may receive an empty completion instead of a DTO. Define what empty completion means for each route; if you need to distinguish `NOT_FOUND`, `FORBIDDEN`, and `EMPTY_RESULT`, use structured result codes or errors according to your contract.

## 9. Organizing Configuration by Environment

Do not hardcode hosts, ports, credentials, or payload limits inside services. Use `application.yml`, profiles, and `@ConfigurationProperties` for values that vary across environments:

```yaml
app:
  rsocket:
    remote:
      host: ${RSOCKET_REMOTE_HOST:localhost}
      port: ${RSOCKET_REMOTE_PORT:7001}
    limits:
      max-command-bytes: 262144
      max-concurrent-streams: 200
```

Bind them into a properties class:

```java
@ConfigurationProperties(prefix = "app.rsocket")
public record RSocketAppProperties(
    Remote remote,
    Limits limits
) {
    public record Remote(String host, int port) {}
    public record Limits(int maxCommandBytes, int maxConcurrentStreams) {}
}
```

Register properties with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties`. Validate configuration values at startup to catch bad ports, negative limits, or invalid concurrency early. Obtain credentials from a secret manager or managed environment variables rather than committing them to source control.

## 10. Application Startup and Dependency Injection

The main class should only bootstrap Spring Boot:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class RealtimeApplication {
    public static void main(String[] args) {
        SpringApplication.run(RealtimeApplication.class, args);
    }
}
```

Spring manages bean lifecycles and injects dependencies via constructors. Constructor injection makes dependencies explicit, simplifies mocking in unit tests, and prevents partially initialized objects.

Avoid instantiating services with `new` inside handlers if the service needs repositories, transactions, or configuration managed by Spring. Avoid using static mutable state to store sessions, tenants, or connections; many requests and streams can execute concurrently within the same process.

## 11. Testing by Layer

Layering enables focused testing:

| Test Type | Target | What to Verify |
|---|---|---|
| DTO unit test | DTO/validator | Required fields, lengths, boundary values |
| Service unit test | Service | Business rules, not-found cases, dependency errors, domain mapping |
| Handler test | Handler | Route invokes the right service and returns the expected `Mono`/`Flux` type |
| Codec test | `RSocketStrategies` | DTO serialization/deserialization and accurate metadata extraction |
| Integration test | RSocket client/server | Routes, transport, interaction models, errors, and cancellation |
| Context test | Spring Boot | Bean wiring, properties, and startup/shutdown lifecycle |

Example service test using `StepVerifier`:

```java
StepVerifier.create(deviceService.getStatus("device-42"))
    .expectNextMatches(status ->
        status.deviceId().equals("device-42"))
    .verifyComplete();
```

For request-stream or request-channel, test element counts, ordering, demand, errors, and cancellation. Integration tests should run over the actual transport deployed by the application, because handler unit tests do not verify TCP/WebSocket configuration, serialization, or wire-level metadata.

## 12. Common Structural Mistakes

- Putting all business logic inside `@MessageMapping`, making handlers hard to test and reuse.
- Using database entities as request/response DTOs, exposing internal structure and sensitive data.
- Letting services depend directly on `RSocketRequester` or protocol frames when the use case does not need transport awareness.
- Calling blocking JDBC/JPA on the EventLoop.
- Calling `block()` in handlers or arbitrarily calling `.subscribe()` in services, breaking pipeline error and cancellation tracking.
- Using `Map<String, Object>` for every payload, bypassing validation and versioning.
- Leaving payload, metadata, concurrency, or buffer sizes unbounded.
- Hardcoding hosts, ports, tokens, and timeouts in source code instead of environment configuration.
- Returning internal errors or stack traces directly to clients.
- Sharing mutable state across multiple streams without proper isolation.

## 13. Practical Design Rules

1. Place transport, codec, metadata, and security configuration in `config`.
2. Use handlers for routes and forwarding requests to services.
3. Keep business logic in services and access data through repositories.
4. Use dedicated DTOs for requests/responses; never serialize internal entities directly.
5. Return `Mono` for results of at most one element and `Flux` for multi-element streams.
6. Keep pipelines non-blocking; isolate blocking dependencies if they cannot yet be replaced.
7. Validate payloads and metadata at boundaries, and enforce size and concurrency limits.
8. Standardize errors by contract; distinguish empty results, not-found, validation, and infrastructure errors.
9. Manage configuration via profiles/properties rather than hardcoding environment details.
10. Test DTOs, services, handlers, codecs, transports, and lifecycle layer by layer.

A Spring Boot RSocket application is easy to evolve when configuration manages transports and codecs, handlers receive routes, services execute reactive business logic, and DTOs maintain clear data contracts. This separation allows switching from TCP to WebSocket, adding metadata, or extending from request-response to streaming without tying business layers to frame and connection details.
