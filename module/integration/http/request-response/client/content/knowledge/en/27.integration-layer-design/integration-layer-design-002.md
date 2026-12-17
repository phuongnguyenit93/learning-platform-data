# Designing Ports and Adapters to Swap Libraries While Preserving Application Contracts

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the HTTP client belongs to the integration layer: it constructs URIs, sends methods/headers/bodies, authenticates servers, handles responses, timeouts, retries, connection pools, and network errors. Business applications often need to call external systems, but business logic should never depend directly on a specific HTTP library.

This lesson belongs to the **Integration Layer Design** chapter and focuses on **designing ports/adapters to swap libraries while preserving application contracts**. We will establish an application-owned port, build adapters for Spring RestClient and JDK HttpClient, examine WebClient in reactive applications, translate partner DTOs/statuses/headers into meaningful application data types and errors, and run contract tests before swapping implementations.

Examples use Java 17+, Jackson, Spring Framework 6.1+, Spring Boot 3.x, Spring WebFlux/Reactor, and JUnit 5. Specific APIs must match the versions in use.

> **Principle:** The application layer defines **what it needs**, while the adapter decides **how to make the HTTP call**. Ports must not expose `RestClient`, `WebClient`, `HttpRequest`, `ResponseEntity`, Feign `RequestTemplate`, or provider-specific DTOs. When swapping libraries, replace the adapter and composition root configuration; keep application contracts and business rules unchanged.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain dependency direction in ports and adapters (hexagonal architecture).
2. Distinguish an application-contract port from an infrastructure adapter.
3. Design use-case-oriented interfaces instead of wrapping raw HTTP library APIs.
4. Use application-owned DTOs/value objects to prevent provider schema leakage.
5. Translate HTTP statuses, headers, response bodies, and transport exceptions into stable application results/errors.
6. Separate authentication, timeouts, retries, connection pools, and observability from business use cases.
7. Write adapters using Spring RestClient and JDK HttpClient for the same port.
8. Recognize when WebClient requires a dedicated reactive port and why the event loop must not be blocked.
9. Use a composition root/Dependency Injection to select adapters at runtime.
10. Test application services with fake ports and test adapters with an HTTP test server.
11. Swap HTTP libraries incrementally without changing the application contract.
12. Avoid generic HTTP wrappers, leaky DTOs, multi-layer retries, and global interceptors sending wrong credentials.

## 2. The Problem: Business Code Depending Directly on an HTTP Library

A business service may start out simple:

~~~java
@Service
public class OrderService {
    private final RestClient restClient;

    public OrderService(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("https://partner.example")
                .build();
    }

    public Order approve(String id) {
        return restClient.post()
                .uri("/v1/orders/{id}/approve", id)
                .retrieve()
                .body(PartnerOrderDto.class)
                .toDomain();
    }
}
~~~

This snippet has several architectural issues:

- The business service knows the partner's hostname, path, HTTP method, and endpoint.
- The business service depends on `RestClient` and the partner's DTO.
- Handling rules for 404/409/429/5xx easily leak into the service.
- Replacing `RestClient` with JDK `HttpClient` or Feign forces edits to business code.
- Unit tests must mock fluent API details of the HTTP library.
- Partner response schema changes can ripple into the domain/application model.
- Multiple services might configure inconsistent timeouts/retries/auth for the same upstream.

Ports and adapters establish a clear boundary: the application knows only the business operation it needs to perform and the result it expects.

## 3. Dependency Direction: The Application Owns the Port

In Ports and Adapters:

- **Application core:** use cases, application services, domain/application models, and ports.
- **Outbound adapter:** implements a port via HTTP, database, message broker, or SDK.
- **Composition root:** wires ports to concrete adapters via dependency injection/configuration.

~~~mermaid
flowchart LR
    U["Inbound adapter\nREST controller / job"] --> A["Application service"]
    A --> P["Outbound port\nOrdersGateway"]
    P -. "interface" .-> R["RestClient adapter"]
    P -. "interface" .-> J["JDK HttpClient adapter"]
    P -. "interface" .-> W["WebClient adapter"]
    R --> H["Partner Orders API"]
    J --> H
    W --> H
    C["Composition root / DI"] -. "select one implementation" .-> R
~~~

Source-code dependency arrows point toward the application-owned abstraction. Adapters depend on the port and implement it. Application services do not need to import HTTP client packages.

### 3.1. A Port Is the Application's Contract

A port answers: "What capability does this use case require from an external system?"

~~~java
public interface OrdersGateway {
    Optional<OrderSnapshot> findById(OrderId orderId);

    OrderSnapshot approve(
            OrderId orderId,
            ApprovalCommand command);
}
~~~

The name `OrdersGateway` expresses its integration role. Its methods express application needs: find an order and request approval. The port does not require callers to know GET, POST, status codes, or JSON field names.

Ports can be inbound or outbound:

- **Inbound port:** a use case invoked from outside, such as `ApproveOrderUseCase`.
- **Outbound port:** a capability the application needs from an external system, such as `OrdersGateway`.

This lesson focuses on outbound ports for HTTP integration.

### 3.2. Do Not Design a Port as a Generic HTTP Client

An interface like this is usually the wrong abstraction:

~~~java
public interface HttpPort {
    HttpResponse<byte[]> exchange(
            String url,
            String method,
            Map<String, String> headers,
            byte[] body);
}
~~~

It still forces the application to know the HTTP protocol, headers, serialization, response statuses, and bodies. The adapter merely forwards generic calls to another library; business code remains locked to the HTTP model.

Ports should express **the language of the use case**, not mirror the transport API.

## 4. Organizing Packages by Dependency Direction

One way to structure packages:

~~~text
com.example.orders
├── domain
│   ├── OrderId.java
│   ├── OrderSnapshot.java
│   └── ApprovalCommand.java
├── application
│   ├── ApproveOrderService.java
│   ├── port
│   │   └── out
│   │       └── OrdersGateway.java
│   └── error
│       ├── PartnerUnavailableException.java
│       └── PartnerRejectedException.java
├── adapter
│   └── out
│       └── partner
│           ├── restclient
│           │   └── RestClientOrdersAdapter.java
│           ├── jdk
│           │   └── JdkOrdersAdapter.java
│           ├── dto
│           │   ├── PartnerOrderResponse.java
│           │   └── PartnerApprovalRequest.java
│           └── mapping
│               └── PartnerOrderMapper.java
└── configuration
    └── PartnerHttpConfiguration.java
~~~

Key conventions:

- `domain` does not import Spring, Jackson, Feign, or JDK HTTP request classes.
- `application.port.out` does not import transport-specific types.
- `adapter.out.partner` is allowed to depend on HTTP libraries, JSON codecs, and provider DTOs.
- `configuration` is where concrete adapters are wired.
- Provider DTOs are not placed in the `domain` package.
- Do not let controllers or jobs instantiate HTTP clients themselves.

Package names are illustrative. You can organize by feature/module rather than global layers, provided dependency direction is preserved.

## 5. Build the Application Model Before Writing the Adapter

A port needs stable data types defined by the application/domain.

### 5.1. Value Objects for Identifiers

~~~java
public record OrderId(String value) {
    public OrderId {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid order id");
        }
    }
}
~~~

This validation is an illustrative rule for the ID format accepted by the application. If real IDs allow Unicode or other characters, define rules according to the domain contract rather than copying arbitrary regexes from a URL encoder.

### 5.2. Application Snapshot

~~~java
import java.time.Instant;

public record OrderSnapshot(
        OrderId id,
        OrderStatus status,
        Instant updatedAt,
        String partnerReference) {}

public enum OrderStatus {
    PENDING,
    APPROVED,
    REJECTED,
    CANCELLED
}
~~~

`OrderSnapshot` is the model the application needs. It contains no serialization-only annotations or types such as `JsonProperty`, `ResponseEntity`, `HttpHeaders`, or provider envelopes.

If `partnerReference` does not belong to the business language, keep it in the adapter or a separate integration metadata model. Do not add every partner field to the domain just because the API response includes them.

### 5.3. Commands Expressing Intent

~~~java
public record ApprovalCommand(
        String approvedBy,
        String reason,
        String idempotencyKey) {

    public ApprovalCommand {
        if (approvedBy == null || approvedBy.isBlank()) {
            throw new IllegalArgumentException("approvedBy is required");
        }
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("reason is required");
        }
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException(
                    "idempotencyKey is required");
        }
    }
}
~~~

The application passes the approval intent and business data. The adapter decides the JSON request body, idempotency header, and specific endpoint.

Do not put `HttpHeaders` inside `ApprovalCommand`. If tenant/correlation/deadline data is needed, create a meaningful context type at the application boundary rather than passing an arbitrary header map.

## 6. Defining Outbound Ports by Use Case

~~~java
import java.util.Optional;

public interface OrdersGateway {
    Optional<OrderSnapshot> findById(OrderId orderId);

    OrderSnapshot approve(
            OrderId orderId,
            ApprovalCommand command);
}
~~~

The contract should specify semantics clearly:

- `findById` returns `Optional.empty()` if the order does not exist per contract; upstream failures remain errors.
- `approve` returns the snapshot after the partner confirms success.
- If the partner returns conflict because the order was already processed, the adapter maps it to an appropriate business error.
- If a request times out after the body was sent, the outcome may be unknown; the caller must use an idempotency key or query status.
- The port does not promise that every error is retryable.

A good port is usually small and cohesive. If one interface lumps together orders, invoices, files, auth, health checks, and pagination across multiple upstreams, it likely reflects technical organization rather than a use case's needs.

### 6.1. Ports Do Not Need to Mirror Endpoints 1:1

A partner API might expose 12 endpoints while the application needs only two capabilities. The port does not need to expose all endpoints. An adapter can make multiple HTTP calls to fulfill a single port method if the application contract requires it.

Conversely, a single HTTP endpoint can serve multiple ports/use cases. Port boundaries follow application capabilities, not URL counts.

### 6.2. Synchronous or Asynchronous Contract?

If the application is blocking MVC/job workers, a synchronous port may fit:

~~~java
Optional<OrderSnapshot> findById(OrderId id);
~~~

If the application is genuinely reactive end-to-end, the port can use `Mono`/`Flux`:

~~~java
public interface ReactiveOrdersGateway {
    Mono<Optional<OrderSnapshot>> findById(OrderId id);

    Mono<OrderSnapshot> approve(
            OrderId id,
            ApprovalCommand command);
}
~~~

This makes the application contract depend on the Reactor API. That is a reasonable choice if Reactor is the application's intentional programming model, but a `WebClient` adapter must not force a blocking application to go reactive just to call one upstream.

A more neutral abstraction could use `CompletionStage` or `Flow.Publisher`, though each carries trade-offs around cancellation, backpressure, and composition. Choose based on the application's architecture, not the adapter's preference.

**Never** implement a blocking port by calling `WebClient.block()` on a Reactor event loop. If bridging two execution models is unavoidable, do so at a boundary with explicit schedulers/lifecycles and test under load.

## 7. Stable Application Errors Across Multiple Adapters

Each HTTP library has its own exception taxonomy:

- JDK: `IOException`, `HttpTimeoutException`, `InterruptedException`.
- Spring: `RestClientResponseException`, `ResourceAccessException`, `WebClientResponseException`.
- Apache HC5: `HttpHostConnectException`, `ConnectTimeoutException`, protocol/response exceptions.
- Feign: `FeignException`, `RetryableException`.

Do not force application services to catch all of these. Adapters translate them into errors meaningful to the application.

### 7.1. Example Exception Taxonomy

~~~java
public class PartnerUnavailableException extends RuntimeException {
    public PartnerUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PartnerAuthenticationException extends RuntimeException {
    public PartnerAuthenticationException(String message) {
        super(message);
    }
}

public class PartnerRejectedException extends RuntimeException {
    private final String reasonCode;

    public PartnerRejectedException(String reasonCode, String message) {
        super(message);
        this.reasonCode = reasonCode;
    }

    public String reasonCode() {
        return reasonCode;
    }
}

public class PartnerThrottledException extends RuntimeException {
    private final java.time.Duration retryAfter;

    public PartnerThrottledException(java.time.Duration retryAfter) {
        super("Partner rate limit reached");
        this.retryAfter = retryAfter;
    }

    public java.time.Duration retryAfter() {
        return retryAfter;
    }
}

public class PartnerProtocolException extends RuntimeException {
    public PartnerProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

These are application-level errors. They do not necessarily carry HTTP status codes. If the application needs to distinguish conflict, not-found, throttled, or unavailable, represent them with stable types/codes rather than forcing callers to know 429 or 503.

### 7.2. Do Not Map Every Error to Unavailable

Wrong:

~~~java
try {
    return callPartner();
} catch (Exception e) {
    throw new PartnerUnavailableException("Partner failed", e);
}
~~~

This collapses mapping bugs, 401 bad credentials, 403 missing permissions, 404 business absence, 409 conflicts, and malformed JSON into the exact same error. Retries/circuit breakers will make wrong decisions, and dashboards will lose diagnostic clarity.

| Upstream/Transport Error | Common Application Meaning |
| --- | --- |
| DNS/connect reset/connect timeout | Partner unavailable |
| Response timeout | Partner timeout/unavailable; outcome depends on operation |
| HTTP 401 | Partner authentication/configuration failure |
| HTTP 403 | Partner authorization/configuration failure |
| HTTP 404 | Empty result or not found per port contract |
| HTTP 409/422 | Business rejection/conflict |
| HTTP 429 | Partner throttled; may carry retry-after |
| HTTP 5xx | Partner unavailable/transient per contract |
| 2xx but schema-invalid JSON | Partner protocol failure |
| TLS trust/hostname failure | Integration security/configuration failure |
| Caller interrupt/cancel | Propagate cancellation; do not turn into retryable error |

### 7.3. Unknown Outcome After Timeout

A POST `approve` may have been processed by the partner while the response was lost. The adapter must not pretend it was "definitely not executed." The application needs a way to reconcile: idempotency key, lookup by command ID, or status query.

The port contract should describe the unknown-outcome case if the business needs to distinguish it. Never retry side-effectful commands solely because transport threw a timeout.

## 8. The Adapter Is an Anti-Corruption Layer

The adapter is responsible for translating between two models:

~~~mermaid
flowchart LR
    A["Application service"] --> P["OrdersGateway port"]
    P --> D["Partner HTTP adapter"]
    D --> Q["Build URI, headers, body"]
    Q --> H["HTTP library"]
    H --> R["Partner response/status"]
    R --> M["Map DTO + status + errors"]
    M --> P
~~~

The adapter performs:

1. Receiving application commands/value objects.
2. Building URIs, methods, headers, and request bodies per partner API.
3. Obtaining credentials from the configured auth mechanism.
4. Sending requests via the HTTP engine.
5. Inspecting status and response headers.
6. Deserializing provider DTOs.
7. Validating data from upstream.
8. Mapping provider DTOs to application models.
9. Mapping transport/protocol/status failures to application errors.
10. Emitting metrics/traces safely.

The adapter should not contain business decisions such as "is this order allowed to be approved in this tenant" if that belongs to application/domain rules. It only interprets partner responses according to the contract.

## 9. Provider DTOs Belong Only in the Adapter

Example partner response:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerOrderResponse(
        @JsonProperty("order_ref") String orderReference,
        @JsonProperty("state") String state,
        @JsonProperty("modified_at") String modifiedAt,
        @JsonProperty("partner_extra") String partnerExtra) {}
~~~

Partner request:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerApprovalRequest(
        @JsonProperty("approved_by") String approvedBy,
        @JsonProperty("approval_reason") String reason) {}
~~~

Mapper:

~~~java
import java.time.Instant;

public final class PartnerOrderMapper {
    public OrderSnapshot toApplication(PartnerOrderResponse response) {
        if (response.orderReference() == null
                || response.state() == null
                || response.modifiedAt() == null) {
            throw new PartnerProtocolException(
                    "Partner order response misses required fields", null);
        }

        try {
            OrderStatus status = switch (response.state()) {
                case "WAITING" -> OrderStatus.PENDING;
                case "ACCEPTED" -> OrderStatus.APPROVED;
                case "DECLINED" -> OrderStatus.REJECTED;
                case "VOID" -> OrderStatus.CANCELLED;
                default -> throw new PartnerProtocolException(
                        "Unknown partner order state: " + response.state(), null);
            };

            return new OrderSnapshot(
                    new OrderId(response.orderReference()),
                    status,
                    Instant.parse(response.modifiedAt()),
                    response.orderReference());
        } catch (PartnerProtocolException e) {
            throw e;
        } catch (RuntimeException e) {
            throw new PartnerProtocolException(
                    "Partner order fields do not match the application contract",
                    e);
        }
    }

    public PartnerApprovalRequest toPartner(ApprovalCommand command) {
        return new PartnerApprovalRequest(
                command.approvedBy(),
                command.reason());
    }
}
~~~

Mapping `WAITING` to `PENDING` is illustrative; actual mapping must follow the partner contract and domain semantics. Unknown enum values must not silently become `PENDING`, as that could mislead the application about state. `partner_extra` is ignored if the application does not need it.

**Never place provider-specific annotations on domain models.** If JSON field names change, only the adapter mapper/DTO changes; the port and application service remain unaware.

## 10. Spring RestClient Adapter

`RestClient` fits blocking applications. Build an adapter implementing `OrdersGateway` directly.

### 10.1. Adapter Code

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.time.Duration;
import java.util.Optional;

public final class RestClientOrdersAdapter implements OrdersGateway {
    private final RestClient client;
    private final PartnerOrderMapper mapper;
    private final ObjectMapper objectMapper;

    public RestClientOrdersAdapter(
            RestClient client,
            PartnerOrderMapper mapper,
            ObjectMapper objectMapper) {
        this.client = client;
        this.mapper = mapper;
        this.objectMapper = objectMapper;
    }

    @Override
    public Optional<OrderSnapshot> findById(OrderId id) {
        try {
            return client.get()
                    .uri("/v1/orders/{id}", id.value())
                    .accept(org.springframework.http.MediaType.APPLICATION_JSON)
                    .exchange((request, response) -> {
                        int status = response.getStatusCode().value();

                        if (status == 404) {
                            return Optional.empty();
                        }
                        if (status == 401 || status == 403) {
                            throw new PartnerAuthenticationException(
                                    "Partner rejected client credentials");
                        }
                        if (status == 429) {
                            throw new PartnerThrottledException(
                                    parseRetryAfter(
                                            response.getHeaders()
                                                    .getFirst("Retry-After")));
                        }
                        if (status >= 500) {
                            throw new PartnerUnavailableException(
                                    "Partner server error: " + status, null);
                        }
                        if (!response.getStatusCode().is2xxSuccessful()) {
                            throw new PartnerRejectedException(
                                    "HTTP_" + status,
                                    "Partner rejected order lookup");
                        }

                        PartnerOrderResponse dto =
                                objectMapper.readValue(
                                        response.getBody(),
                                        PartnerOrderResponse.class);

                        return Optional.of(mapper.toApplication(dto));
                    });
        } catch (ResourceAccessException e) {
            throw new PartnerUnavailableException(
                    "Could not reach partner", e);
        } catch (PartnerAuthenticationException
                 | PartnerThrottledException
                 | PartnerUnavailableException
                 | PartnerRejectedException
                 | PartnerProtocolException e) {
            throw e;
        } catch (Exception e) {
            throw new PartnerProtocolException(
                    "Invalid partner order response", e);
        }
    }

    @Override
    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        try {
            return client.post()
                    .uri("/v1/orders/{id}/approve", id.value())
                    .header("Idempotency-Key", command.idempotencyKey())
                    .body(mapper.toPartner(command))
                    .exchange((request, response) -> {
                        int status = response.getStatusCode().value();

                        if (status == 401 || status == 403) {
                            throw new PartnerAuthenticationException(
                                    "Partner rejected client credentials");
                        }
                        if (status == 409 || status == 422) {
                            throw new PartnerRejectedException(
                                    "APPROVAL_REJECTED",
                                    "Partner rejected approval");
                        }
                        if (status == 429) {
                            throw new PartnerThrottledException(
                                    parseRetryAfter(
                                            response.getHeaders()
                                                    .getFirst("Retry-After")));
                        }
                        if (status >= 500) {
                            throw new PartnerUnavailableException(
                                    "Partner approval outcome may be unknown: "
                                            + status, null);
                        }
                        if (!response.getStatusCode().is2xxSuccessful()) {
                            throw new PartnerRejectedException(
                                    "HTTP_" + status,
                                    "Partner rejected approval");
                        }

                        PartnerOrderResponse dto =
                                objectMapper.readValue(
                                        response.getBody(),
                                        PartnerOrderResponse.class);
                        return mapper.toApplication(dto);
                    });
        } catch (ResourceAccessException e) {
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown", e);
        } catch (PartnerAuthenticationException
                 | PartnerThrottledException
                 | PartnerUnavailableException
                 | PartnerRejectedException
                 | PartnerProtocolException e) {
            throw e;
        } catch (Exception e) {
            throw new PartnerProtocolException(
                    "Invalid partner approval response", e);
        }
    }

    private static Duration parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return Duration.ZERO;
        }
        try {
            return Duration.ofSeconds(Long.parseLong(value));
        } catch (NumberFormatException ignored) {
            return Duration.ZERO; // Production: parse HTTP-date too.
        }
    }
}
~~~

This is a mapping skeleton illustrating boundaries. Production must parse both `Retry-After` formats (delay-seconds and HTTP-date) and retry only if the delay fits within the deadline and the operation is safe. Status mapping can be extracted into a shared helper. The `exchange` callback checks status itself; do not expect `retrieve()` status handlers to run for you.

The response body is read inside the callback so response lifecycle is explicit. For 4xx/5xx, if a diagnostic body is needed, read with a size limit and never place sensitive raw payloads into exceptions/logs.

### 10.2. RestClient Configuration Lives Outside the Adapter

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerHttpConfiguration {

    @Bean
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://api.partner.example")
                .defaultHeader("Accept", "application/json")
                .build();
    }

    @Bean
    OrdersGateway ordersGateway(
            RestClient partnerRestClient,
            PartnerOrderMapper mapper,
            ObjectMapper objectMapper) {
        return new RestClientOrdersAdapter(
                partnerRestClient, mapper, objectMapper);
    }
}
~~~

Bean configuration is the composition root. In practice, configure the request factory/HTTP engine with connection pool, connect/read timeouts, TLS, proxy, observation, and auth. The adapter never builds a new `RestClient` per request.

When integrating multiple upstreams, create separate clients per logical destination/trust boundary. Never attach a global Bearer interceptor to a client that can call multiple hosts.

## 11. JDK HttpClient Adapter for the Same Port

When swapping Spring `RestClient` for JDK `HttpClient`, the application contract remains `OrdersGateway`. Only the adapter implementation changes.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Optional;
import java.util.function.Supplier;

public final class JdkOrdersAdapter implements OrdersGateway {
    private final HttpClient http;
    private final URI baseUri;
    private final Supplier<String> accessToken;
    private final ObjectMapper objectMapper;
    private final PartnerOrderMapper mapper;

    public JdkOrdersAdapter(
            HttpClient http,
            URI baseUri,
            Supplier<String> accessToken,
            ObjectMapper objectMapper,
            PartnerOrderMapper mapper) {
        this.http = http;
        this.baseUri = baseUri;
        this.accessToken = accessToken;
        this.objectMapper = objectMapper;
        this.mapper = mapper;
    }

    @Override
    public Optional<OrderSnapshot> findById(OrderId id) {
        URI uri = baseUri.resolve("/v1/orders/" + id.value());

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken.get())
                .GET()
                .build();

        HttpResponse<String> response;
        try {
            response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new PartnerUnavailableException(
                    "Partner request interrupted", e);
        } catch (IOException e) {
            throw new PartnerUnavailableException(
                    "Could not complete partner request", e);
        }

        int status = response.statusCode();
        if (status == 404) {
            return Optional.empty();
        }
        if (status == 401 || status == 403) {
            throw new PartnerAuthenticationException(
                    "Partner rejected client credentials");
        }
        if (status == 429) {
            throw new PartnerThrottledException(
                    parseRetryAfter(
                            response.headers().firstValue("Retry-After")
                                    .orElse(null)));
        }
        if (status >= 500) {
            throw new PartnerUnavailableException(
                    "Partner server error: " + status, null);
        }
        if (status / 100 != 2) {
            throw new PartnerRejectedException(
                    "HTTP_" + status, "Partner rejected order lookup");
        }

        try {
            PartnerOrderResponse dto = objectMapper.readValue(
                    response.body(), PartnerOrderResponse.class);
            return Optional.of(mapper.toApplication(dto));
        } catch (IOException e) {
            throw new PartnerProtocolException(
                    "Invalid partner order response", e);
        }
    }

    @Override
    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        URI uri = baseUri.resolve(
                "/v1/orders/" + id.value() + "/approve");

        String json;
        try {
            json = objectMapper.writeValueAsString(mapper.toPartner(command));
        } catch (IOException e) {
            throw new PartnerProtocolException(
                    "Could not encode partner approval request", e);
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Content-Type", "application/json")
                .header("Authorization", "Bearer " + accessToken.get())
                .header("Idempotency-Key", command.idempotencyKey())
                .POST(HttpRequest.BodyPublishers.ofString(json))
                .build();

        HttpResponse<String> response;
        try {
            response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown", e);
        } catch (IOException e) {
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown", e);
        }

        int status = response.statusCode();
        if (status == 401 || status == 403) {
            throw new PartnerAuthenticationException(
                    "Partner rejected client credentials");
        }
        if (status == 409 || status == 422) {
            throw new PartnerRejectedException(
                    "APPROVAL_REJECTED", "Partner rejected approval");
        }
        if (status == 429) {
            throw new PartnerThrottledException(
                    parseRetryAfter(
                            response.headers().firstValue("Retry-After")
                                    .orElse(null)));
        }
        if (status >= 500) {
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown: " + status,
                    null);
        }
        if (status / 100 != 2) {
            throw new PartnerRejectedException(
                    "HTTP_" + status, "Partner rejected approval");
        }

        try {
            PartnerOrderResponse dto = objectMapper.readValue(
                    response.body(), PartnerOrderResponse.class);
            return mapper.toApplication(dto);
        } catch (IOException e) {
            throw new PartnerProtocolException(
                    "Invalid partner approval response", e);
        }
    }

    private static Duration parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return Duration.ZERO;
        }
        try {
            return Duration.ofSeconds(Long.parseLong(value));
        } catch (NumberFormatException ignored) {
            return Duration.ZERO; // Production: parse HTTP-date too.
        }
    }
}
~~~

The example assumes `OrderId` restricts characters to a safe path segment and `baseUri` points to an origin root (with no path prefix). If IDs allow other characters or the upstream hosts its API under a path prefix, use a URI builder to encode path segments and join the base path properly instead of string concatenation. The base URI must come from trusted configuration with HTTPS and a host allowlist.

The snippet uses `ofString()` for readability; if responses can be very large, use an appropriate streaming handler. JDK `HttpClient` should be configured once and reused. Java 17 lacks a lifecycle `close` method like some application-managed pooled HTTP clients.

### 11.1. Same Port, Different Adapter

| Concern | RestClient Adapter | JDK Adapter |
| --- | --- | --- |
| Request construction | Fluent Spring API | `HttpRequest.Builder` |
| JSON mapping | Message converters or Jackson | Jackson directly |
| Status handling | `ClientHttpResponse` inside `exchange` | `HttpResponse.statusCode()` |
| Timeouts | Request factory/client config | `HttpRequest.timeout`, connect timeout |
| Connection management | Depends on request factory/engine | JDK client implementation |
| Errors | Spring exceptions + mapping | IOException/timeout/interruption + mapping |
| Application contract | `OrdersGateway` | `OrdersGateway` |

The application service does not change when switching from the first adapter to the second. That is the practical value of ports and adapters.

## 12. WebClient and the Reactive Boundary

`WebClient` is not merely another HTTP library. It is typically used with Reactor and non-blocking execution. There are two architectural choices:

1. The application contract is blocking; use a `RestClient`/JDK synchronous adapter.
2. The application contract is reactive; define a reactive port and implement it with `WebClient`.

Do not implement a synchronous port with `WebClient` and call `block()` on every request without evaluating schedulers, thread usage, and cancellation.

### 12.1. Reactive Port When the Application Is Already Reactive

~~~java
import reactor.core.publisher.Mono;

public interface ReactiveOrdersGateway {
    Mono<Optional<OrderSnapshot>> findById(OrderId id);

    Mono<OrderSnapshot> approve(
            OrderId id,
            ApprovalCommand command);
}
~~~

This port depends on Reactor; that is an intentional architectural decision. Reactive use cases compose via `Mono`/`Flux` rather than blocking.

### 12.2. WebClient Adapter Fragment

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class WebClientOrdersAdapter
        implements ReactiveOrdersGateway {

    private final WebClient client;
    private final PartnerOrderMapper mapper;

    public WebClientOrdersAdapter(
            WebClient client, PartnerOrderMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public Mono<Optional<OrderSnapshot>> findById(OrderId id) {
        return client.get()
                .uri("/v1/orders/{id}", id.value())
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status == 404) {
                        return Mono.just(Optional.empty());
                    }
                    if (status == 401 || status == 403) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerAuthenticationException(
                                                "Partner rejected credentials")));
                    }
                    if (status == 429) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerThrottledException(
                                                parseRetryAfter(
                                                        response.headers()
                                                                .asHttpHeaders()
                                                                .getFirst("Retry-After")))));
                    }
                    if (status >= 500) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerUnavailableException(
                                                "Partner server error: " + status,
                                                null)));
                    }
                    if (!response.statusCode().is2xxSuccessful()) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerRejectedException(
                                                "HTTP_" + status,
                                                "Partner rejected lookup")));
                    }

                    return response.bodyToMono(PartnerOrderResponse.class)
                            .map(dto -> Optional.of(
                                    mapper.toApplication(dto)));
                })
                .onErrorMap(
                        org.springframework.web.reactive.function.client
                                .WebClientRequestException.class,
                        error -> new PartnerUnavailableException(
                                "Could not reach partner", error))
                .onErrorMap(
                        org.springframework.core.codec.DecodingException.class,
                        error -> new PartnerProtocolException(
                                "Invalid partner order response", error));
    }

    @Override
    public Mono<OrderSnapshot> approve(
            OrderId id, ApprovalCommand command) {
        return client.post()
                .uri("/v1/orders/{id}/approve", id.value())
                .header("Idempotency-Key", command.idempotencyKey())
                .bodyValue(mapper.toPartner(command))
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status == 401 || status == 403) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerAuthenticationException(
                                                "Partner rejected credentials")));
                    }
                    if (status == 409 || status == 422) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerRejectedException(
                                                "APPROVAL_REJECTED",
                                                "Partner rejected approval")));
                    }
                    if (status == 429) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerThrottledException(
                                                parseRetryAfter(
                                                        response.headers()
                                                                .asHttpHeaders()
                                                                .getFirst("Retry-After")))));
                    }
                    if (status >= 500) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerUnavailableException(
                                                "Approval outcome may be unknown",
                                                null)));
                    }
                    if (!response.statusCode().is2xxSuccessful()) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerRejectedException(
                                                "HTTP_" + status,
                                                "Partner rejected approval")));
                    }

                    return response.bodyToMono(PartnerOrderResponse.class)
                            .map(mapper::toApplication);
                })
                .onErrorMap(
                        org.springframework.web.reactive.function.client
                                .WebClientRequestException.class,
                        error -> new PartnerUnavailableException(
                                "Approval outcome may be unknown", error))
                .onErrorMap(
                        org.springframework.core.codec.DecodingException.class,
                        error -> new PartnerProtocolException(
                                "Invalid partner approval response", error));
    }

    private static Duration parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return Duration.ZERO;
        }
        try {
            return Duration.ofSeconds(Long.parseLong(value));
        } catch (NumberFormatException ignored) {
            return Duration.ZERO; // Production: parse HTTP-date too.
        }
    }
}
~~~

This fragment illustrates status mapping. Production must parse the HTTP-date format of `Retry-After` as well and cap error bodies if reading diagnostics. `exchangeToMono` lets the adapter control status and body lifecycle; branches not consuming the body call `releaseBody()` to free resources.

A reactive port is an intentional application choice. Do not introduce `Mono` into a blocking port merely because the adapter uses `WebClient`.

### 12.3. Cancellation and Backpressure

A reactive port must preserve cancellation semantics. When a caller cancels a subscription:

- `WebClient`/connector can cancel the request/response stream best-effort.
- Downstream should not continue scheduling side effects.
- Cancellation does not roll back a side effect already committed at the partner.
- Do not swallow cancellation and convert it into success.
- Queues and prefetching must be bounded.

## 13. Adapters Do Not Decide Business Policy on Behalf of the Application

An adapter can be responsible for:

- Mapping HTTP 404 to `Optional.empty()` if the port defines not-found as absence.
- Mapping 409/422 to `PartnerRejectedException`.
- Parsing `Retry-After`.
- Converting connect/read/TLS failures into integration errors.
- Deserializing and validating provider schemas.

The application/service or decorator is responsible for:

- Whether to retry this use case.
- Whether POST may be retried.
- How many attempts and what total deadline apply.
- How to reconcile via idempotency key when the outcome is unknown.
- Whether business fallbacks/circuit behavior are permitted.
- Whether the use case fails or uses cached results when the partner is unavailable.

An adapter must not silently retry every request because it does not know the use case's side-effect/idempotency semantics.

### 13.1. Retry Decorator at the Port Boundary

~~~java
public final class RetryingOrdersGateway implements OrdersGateway {
    private final OrdersGateway delegate;
    private final RetryPolicy policy;

    public RetryingOrdersGateway(
            OrdersGateway delegate, RetryPolicy policy) {
        this.delegate = delegate;
        this.policy = policy;
    }

    @Override
    public Optional<OrderSnapshot> findById(OrderId id) {
        return policy.execute(() -> delegate.findById(id));
    }

    @Override
    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        // Retry only when the partner guarantees the idempotency key
        // and policy has verified the operation is replayable.
        return policy.executeIdempotently(
                command.idempotencyKey(),
                () -> delegate.approve(id, command));
    }
}
~~~

`RetryPolicy` is an application/infrastructure policy abstraction that must be concretely defined. This example alone does not prove POST safety: the partner must enforce the idempotency key per contract and the caller must know how to handle unknown outcomes. Do not retry simultaneously in the decorator, adapter, and HTTP engine without a total attempt budget.

### 13.2. Circuit Breakers and Bulkheads

Ports can be wrapped in resilience decorators or guarded at the adapter boundary. Wherever placed, keys must align with the exact downstream/operation. Token endpoint, Orders API, and Payments API are distinct dependencies.

- Circuit breakers should not trip on 400/401/403 if those are request/configuration errors.
- Bulkheads limit in-flight operations.
- Rate limiters limit call rates.
- Timeouts must align with business deadlines.
- Metrics must separate transport failures from business rejections.

## 14. Context: Correlation, Tenant, Deadline, and Idempotency

Some request metadata must cross layers. Do not turn the port into a `Map<String, String>` of headers.

You can use a context type:

~~~java
import java.time.Instant;

public record IntegrationCallContext(
        String correlationId,
        String tenantId,
        Instant deadline,
        String idempotencyKey) {}
~~~

The port can accept context explicitly:

~~~java
public interface OrdersGateway {
    Optional<OrderSnapshot> findById(
            OrderId id, IntegrationCallContext context);

    OrderSnapshot approve(
            OrderId id,
            ApprovalCommand command,
            IntegrationCallContext context);
}
~~~

The adapter maps relevant fields to HTTP headers:

- `correlationId` → `X-Correlation-Id` per partner contract.
- `tenantId` → tenant header if required by API and allowed by policy.
- `deadline` → remaining timeout budget; do not send arbitrary timestamps if unsupported by partner.
- `idempotencyKey` → `Idempotency-Key` if the partner supports these semantics.

Do not pass raw inbound `Authorization` headers into context to forward blindly. Authentication should be managed by adapter/client configuration. Do not rely on `ThreadLocal` as the sole mechanism for tenant/correlation in reactive flows; context propagation must fit the execution model.

## 15. Authentication and Destination Belong to Adapter Configuration

Application services should not manually construct Basic/Bearer headers. Adapters obtain tokens via a credential provider or Spring Security authorized-client manager, then attach them for the proper upstream.

Example dependency:

~~~java
public interface PartnerAccessTokenProvider {
    String accessToken();
}
~~~

The adapter uses the provider to retrieve tokens. The application port still knows nothing about OAuth client credentials, token endpoints, or refresh behavior.

Each downstream should have its own client configuration when any of these differ:

- Base URL/host allowlist.
- OAuth registration/audience/scope.
- TLS truststore/client certificate.
- Proxy route.
- Connection pool.
- Timeouts.
- Rate limits/circuit breaker.

Do not use a global interceptor that attaches the Orders token to every URL. If an adapter receives a `next` URL from a response, validate the destination before attaching credentials.

## 16. Composition Root: Swapping Adapters via Configuration

The application service injects only the port:

~~~java
public final class ApproveOrderService {
    private final OrdersGateway orders;

    public ApproveOrderService(OrdersGateway orders) {
        this.orders = orders;
    }

    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        OrderSnapshot current = orders.findById(id)
                .orElseThrow(() ->
                        new OrderNotFoundException(id));

        if (current.status() != OrderStatus.PENDING) {
            throw new OrderCannotBeApprovedException(id);
        }

        return orders.approve(id, command);
    }
}
~~~

Spring configuration selects the implementation:

~~~java
@Configuration(proxyBeanMethods = false)
public class OrdersAdapterConfiguration {

    @Bean
    OrdersGateway ordersGateway(
            RestClient partnerRestClient,
            PartnerOrderMapper mapper,
            ObjectMapper objectMapper) {
        return new RestClientOrdersAdapter(
                partnerRestClient, mapper, objectMapper);
    }
}
~~~

When switching to the JDK adapter, change only the bean:

~~~java
@Bean
OrdersGateway ordersGateway(
        HttpClient partnerHttpClient,
        URI partnerBaseUri,
        PartnerAccessTokenProvider tokens,
        ObjectMapper objectMapper,
        PartnerOrderMapper mapper) {
    return new JdkOrdersAdapter(
            partnerHttpClient,
            partnerBaseUri,
            tokens::accessToken,
            objectMapper,
            mapper);
}
~~~

Never register two beans implementing the same port simultaneously without explicit qualifiers/selection. Use profiles/properties/conditional configuration with validation to ensure only one adapter is active.

## 17. Testing: Application Services Need No HTTP Mocks

Application services test using fake ports:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class ApproveOrderServiceTest {

    @Test
    void approvesPendingOrderThroughPort() {
        OrderId id = new OrderId("A-101");
        OrderSnapshot pending = new OrderSnapshot(
                id, OrderStatus.PENDING,
                Instant.parse("2026-01-01T00:00:00Z"), "partner-1");
        OrderSnapshot approved = new OrderSnapshot(
                id, OrderStatus.APPROVED,
                Instant.parse("2026-01-01T00:01:00Z"), "partner-1");

        OrdersGateway fake = new OrdersGateway() {
            @Override
            public Optional<OrderSnapshot> findById(OrderId requested) {
                return Optional.of(pending);
            }

            @Override
            public OrderSnapshot approve(
                    OrderId requested, ApprovalCommand command) {
                assertEquals(id, requested);
                return approved;
            }
        };

        ApproveOrderService service = new ApproveOrderService(fake);
        OrderSnapshot result = service.approve(
                id,
                new ApprovalCommand("operator-7", "verified", "idem-001"));

        assertEquals(OrderStatus.APPROVED, result.status());
    }
}
~~~

The test knows nothing about `RestClient`/JDK/JSON/HTTP statuses. It verifies only the use case and port interaction. Fakes must reflect real contracts; do not turn a fake into an implementation with different semantics from production.

### 17.1. Testing Application Rules Avoid Calling the Partner When Invalid

~~~java
@Test
void rejectsNonPendingOrderBeforeCallingApprove() {
    OrderId id = new OrderId("A-102");
    OrderSnapshot alreadyApproved = new OrderSnapshot(
            id, OrderStatus.APPROVED,
            Instant.parse("2026-01-01T00:00:00Z"), "partner-2");

    AtomicInteger approveCalls = new AtomicInteger();

    OrdersGateway fake = new OrdersGateway() {
        @Override
        public Optional<OrderSnapshot> findById(OrderId requested) {
            return Optional.of(alreadyApproved);
        }

        @Override
        public OrderSnapshot approve(
                OrderId requested, ApprovalCommand command) {
            approveCalls.incrementAndGet();
            throw new AssertionError("Must not call partner");
        }
    };

    var service = new ApproveOrderService(fake);

    assertThrows(OrderCannotBeApprovedException.class, () ->
            service.approve(
                    id,
                    new ApprovalCommand("operator-7", "review", "idem-002")));

    assertEquals(0, approveCalls.get());
}
~~~

This is an application policy test, not an adapter test.

## 18. Adapter Contract Tests with MockWebServer

Adapter tests must verify HTTP behavior and mapping. `MockWebServer` creates a loopback HTTP server to record requests and return controlled responses.

### 18.1. Verifying the RestClient Adapter Sends the Right Request

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.util.Optional;

class RestClientOrdersAdapterTest {

    @Test
    void mapsPartnerResponseIntoApplicationModel() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "order_ref": "A-101",
                              "state": "ACCEPTED",
                              "modified_at": "2026-01-01T00:00:00Z",
                              "partner_extra": "ignored"
                            }
                            """));

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            var adapter = new RestClientOrdersAdapter(
                    client,
                    new PartnerOrderMapper(),
                    new ObjectMapper());

            Optional<OrderSnapshot> result =
                    adapter.findById(new OrderId("A-101"));

            assertTrue(result.isPresent());
            assertEquals(OrderStatus.APPROVED, result.get().status());

            RecordedRequest request = server.takeRequest();
            assertEquals("GET", request.getMethod());
            assertEquals("/v1/orders/A-101", request.getPath());
            assertEquals("application/json",
                    request.getHeader("Accept"));
        } finally {
            server.shutdown();
        }
    }
}
~~~

This is an adapter contract test. If the adapter configures an auth interceptor, verify that the request carries a fake Bearer token in the right place; do not print tokens in assertion failure messages.

### 18.2. Verifying Status Mapping

| Mock Response | Expected Port Result |
| --- | --- |
| 200 valid JSON | `Optional.of(OrderSnapshot)` |
| 404 | `Optional.empty()` |
| 401/403 | `PartnerAuthenticationException` |
| 409/422 on approve | `PartnerRejectedException` |
| 429 + Retry-After | `PartnerThrottledException` |
| 503 | `PartnerUnavailableException` |
| 200 malformed JSON | `PartnerProtocolException` |
| Disconnect/timeout | `PartnerUnavailableException` or outcome-unknown per operation |

Do not assert only the exception class; verify that 404 is not mapped to unavailable and 401 is not auto-retried. For POST, verify that the idempotency key is sent.

### 18.3. Running the Same Contract Suite Across Two Adapters

You can create an abstract contract test or test factory accepting an adapter factory:

~~~java
interface OrdersGatewayContract {
    OrdersGateway createAdapter(MockWebServer server);
}
~~~

Then run the same cases for statuses, DTO mapping, request methods/paths/headers, and idempotency against both the `RestClient` adapter and the JDK adapter. This reduces the risk of a new adapter unintentionally altering semantics.

## 19. Architecture Testing and Dependency Leakage

Unit tests alone cannot guarantee that domain/application packages do not import infrastructure. Use ArchUnit or module boundaries to enforce:

- `domain` package does not depend on Spring HTTP, Apache, OkHttp, or Feign.
- `application.port` package does not depend on Spring HTTP or Reactor if the port is blocking.
- Adapters are allowed to depend on application ports and HTTP libraries.
- Configuration may depend on adapters for wiring.
- Provider DTOs are referenced only in adapters/mapping/tests.

ArchUnit concept example:

~~~java
noClasses()
    .that().resideInAPackage("..domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage(
        "org.springframework..",
        "org.apache.hc..",
        "okhttp3..",
        "feign..");
~~~

This is a fragment; you need ArchUnit API imports integrated into the project's test suite. Do not block all `java.net` dependencies if the domain has valid reasons to use `URI`/value types; rules must reflect real boundaries.

## 20. Swapping HTTP Libraries While Keeping the Application Contract

A safe migration can follow this sequence:

1. **Capture the current contract:** document methods, status mappings, DTO semantics, timeouts, retries, auth, TLS, proxy, and pagination behavior.
2. **Define the port:** design around the use case and application model, not the old library's fluent API.
3. **Extract mappers/DTOs:** move provider JSON types out of application/domain.
4. **Wrap the old implementation in an adapter:** keep existing behavior while services switch to the port.
5. **Write application tests:** fake ports to prove use cases do not depend on HTTP.
6. **Write adapter contract tests:** verify request/response/status/error semantics.
7. **Implement the new adapter:** implement the same port and run the same contract suite.
8. **Compare operational configuration:** pools, TLS, proxy, timeouts, retries, metrics, and shutdown lifecycle.
9. **Select the adapter in the composition root:** use a rollback-capable feature/config rollout.
10. **Observe production:** latency, error classes, pending pool acquires, retry counts, and partner quotas.
11. **Remove the old implementation:** only after behavior and operations stabilize.

Avoid changing the HTTP library, API contract, timeouts, retries, TLS, and response mapping all in the same release unless necessary. Separating changes makes regressions easier to diagnose.

### 20.1. Do Not Run Two Side-Effect Adapters in Parallel Just to Compare

For read-only GETs, shadow requests can be helpful if the upstream permits them. For POST approve/payment/create, calling both old and new adapters can execute side effects twice. Never use dual-write/shadow calls for commands unless idempotency and the partner contract explicitly permit it.

### 20.2. Rollback Must Swap Implementations, Not Business Rules

If the new adapter fails, the composition root can switch back to the old adapter. The application service continues calling the same port. If rollback requires editing the business service, the boundary is not stable enough or the two adapters implement different semantics.

## 21. Observability at the Adapter Boundary

Each adapter should emit telemetry per logical downstream and operation:

| Signal | What to Record |
| --- | --- |
| Request duration | Total HTTP exchange duration |
| Status class | 2xx/4xx/5xx and specific status in internal telemetry |
| Transport error | DNS/connect/TLS/timeout/reset |
| Mapping error | JSON/schema/unknown enum |
| Pool pending | Waiting for connections |
| Retry attempts | Attempts per operation and policy |
| Circuit state | Closed/open/half-open |
| Correlation ID | Trace/request correlation |
| Partner latency | Distinguish token endpoint and business API |

Never use access tokens, secrets, raw cursors, order IDs, or PII as metric labels. Do not log full `Authorization` headers/bodies. Error mapping should retain internal causes for diagnostics, while messages returned to callers omit secrets and sensitive response bodies.

### 21.1. Separate Upstream Dependencies

If an adapter must call an OAuth token endpoint before the Orders API, those two dependencies must have separate metrics. A token endpoint 503 does not mean the Orders API is returning 503. When using circuit breakers, key by downstream endpoint/operation and prevent one dependency from tripping the breaker for another.

### 21.2. Do Not Emit Duplicate Telemetry at Every Layer

If the HTTP engine, adapter decorator, and application service all emit spans/metrics for the same attempt, define clear parent/child spans and naming. The application span measures the use case; the adapter span measures the dependency call; retry attempts can be child spans/events. Avoid counting one request as three requests on dashboards.

## 22. Common Anti-Patterns

**"A port just needs to wrap RestClient."** False. A port like `exchange(url, method, headers, body)` is still an HTTP abstraction.

**"Put the interface inside the adapter and have the service import it."** Wrong dependency direction. The application owns the abstraction it needs.

**"Domain models with partner JsonProperty annotations."** Leaks provider schema into the domain; create separate DTOs and mappers.

**"Return ResponseEntity from a port."** Forces callers to know Spring HTTP semantics; return application models/results.

**"Return WebClient Mono from a blocking application because the adapter uses WebClient."** Exposes implementation choice in the contract. Choose reactive contracts only when the application architecture is intentionally reactive.

**"Use WebClient and call block() in every method."** Can block the event loop and forfeits reactive benefits; choose a consistent execution model.

**"Map every error to PartnerUnavailableException."** Loses the distinction between auth, rejection, not-found, throttling, and protocol errors.

**"Retry every IOException/5xx."** Operations may have already committed side effects; use idempotency/outcome reconciliation and deadlines.

**"Adapter makes approval business decisions."** Business rules belong in application/domain; adapters only communicate and map.

**"Global interceptor attaches tokens to every URL."** Risks sending credentials to wrong hosts/redirects.

**"Create a new HTTP client per request."** Wastes pool/connection reuse and fragments configuration.

**"Test application services only by mocking RestClient."** Locks tests to the fluent API; use fake ports for business tests and an HTTP test server for adapter tests.

**"Two adapters implementing the same port are automatically equivalent."** False. Run a contract suite to verify status/error/mapping/idempotency semantics.

**"Swapping implementations needs no pool/TLS/proxy tracking."** Each engine has different defaults and lifecycles; operational parity must be verified.

## 23. Production Checklist

- [ ] Ports are application-owned and placed at the application boundary.
- [ ] Ports describe use cases/capabilities rather than mirroring generic HTTP APIs.
- [ ] Domain/application models are independent of provider DTOs and HTTP libraries.
- [ ] Provider DTOs, JSON mapping, and status mapping live inside adapters.
- [ ] Adapters handle only transport, protocol validation, and translation.
- [ ] Business rules live inside application/domain.
- [ ] Error taxonomy distinguishes unavailable, auth, rejection, throttling, protocol, and not-found.
- [ ] Unknown outcomes of side-effectful requests are modeled and reconciled.
- [ ] Timeouts/retries/deadlines are not multiplied across layers.
- [ ] Retries apply only to idempotent operations or operations with a partner idempotency contract.
- [ ] Authentication/token providers and TLS/proxy configs are scoped properly per downstream.
- [ ] Raw headers/Bearer tokens are never forwarded to non-allowlisted URLs.
- [ ] Connection pools/clients are reused and closed per lifecycle.
- [ ] Blocking vs. reactive contracts match the application execution model.
- [ ] Reactor event loops are never blocked.
- [ ] The composition root explicitly selects one adapter.
- [ ] Application tests use fake ports.
- [ ] Adapter tests verify requests, responses, statuses, headers, and mapping.
- [ ] The same contract suite runs across alternative adapters.
- [ ] Architecture tests block dependency leakage.
- [ ] Observability distinguishes use-case spans from upstream request attempts.
- [ ] Credentials, tokens, and sensitive payloads are never logged.
- [ ] Migrations include rollout, rollback, and no blind dual-calls on side effects.

## 24. Capstone Practice Exercise

An Orders application currently uses Spring `RestClient` to call a Partner API. The team wants to migrate some integrations to JDK `HttpClient` and `WebClient` while keeping the application service unchanged.

Tasks:

1. Draw the current dependency graph and identify business classes importing `RestClient`/Partner DTOs.
2. Define `OrdersGateway` with methods matching the use case.
3. Create `OrderId`, `OrderSnapshot`, `ApprovalCommand`, and error types at the application/domain boundary.
4. Move provider DTOs and `WAITING`/`ACCEPTED`/`DECLINED` mappings into the adapter.
5. Implement the `RestClient` adapter for `findById` and `approve`.
6. Write JUnit fake-port tests for `ApproveOrderService`.
7. Write `MockWebServer` tests for 200/404/401/403/409/429/503/malformed JSON.
8. Implement the JDK `HttpClient` adapter for the same port; run the same contract suite.
9. Compare timeouts, connection pooling, TLS, proxies, and metrics between the two adapters.
10. If the application is reactive, define a separate reactive port and implement the `WebClient` adapter.
11. Prove the event loop is never blocked and cancellation propagates.
12. Write a retry decorator that retries only GET or commands with a partner-supported idempotency key.
13. Simulate a POST timeout after partner commit; design status reconciliation.
14. Create composition-root configuration to select the adapter via property/profile.
15. Write an ArchUnit rule preventing domain/application ports from importing Spring HTTP types.
16. Run the migration in staging, compare latency/error rate/pool pending metrics, and verify rollback.
17. Verify that two adapters are never called in parallel for side-effect commands during shadow testing.
18. Document the contract for each port: semantics, errors, deadlines, and idempotency.

### Self-Check Questions

**1.** Which layer does a port belong to?  
**Answer:** A port describes a capability the application needs, so it typically belongs to the application layer; the domain may own an abstraction if it is a dependency of a domain rule.

**2.** What is an adapter's job?  
**Answer:** Implement the port using a specific technology and translate protocols/DTOs/errors into the application contract.

**3.** Why shouldn't a port accept `HttpHeaders`?  
**Answer:** It couples the application contract to HTTP/Spring and allows transport details to leak into use cases.

**4.** Should a port return `ResponseEntity<T>`?  
**Answer:** Usually no. The adapter should map status/body into an application result or error.

**5.** Why shouldn't provider DTOs be the domain model?  
**Answer:** Partner schemas can change independently; an adapter mapper absorbs changes and protects the application/domain.

**6.** When does a reactive port make sense?  
**Answer:** When the application architecture is intentionally reactive and use cases compose non-blocking streams; not merely because the adapter uses `WebClient`.

**7.** Who decides whether to retry a POST?  
**Answer:** Application policy/orchestration based on operation semantics and idempotency contracts; the adapter supplies the necessary errors/metadata.

**8.** When can a new adapter safely replace an old one?  
**Answer:** When it implements the same port and passes the same contract tests for request semantics, mapping, errors, timeouts, and idempotency.

**9.** What does the composition root do?  
**Answer:** Wires ports to concrete implementations via dependency injection/configuration.

**10.** Why not shadow-call both adapters for POST approve?  
**Answer:** It can execute side effects twice; shadow traffic is safe only when operations are read-only or backed by clear idempotency and partner contracts.

> **Key Takeaway:** A port is an **application-owned contract**; an adapter is a **replaceable implementation**. Keep provider DTOs, HTTP statuses, headers, serialization, TLS, and client-specific exceptions inside adapters. The application receives only models and errors with business meaning. When replacing `RestClient` with JDK `HttpClient` or `WebClient`, keep the port and contract tests stable, select the adapter at the composition root, and re-verify timeouts, retries, pooling, security, and observability.
