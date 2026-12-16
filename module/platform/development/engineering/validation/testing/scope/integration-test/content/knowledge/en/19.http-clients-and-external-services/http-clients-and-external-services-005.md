# Mapping Status Codes, Error Bodies, and Application-Level Exceptions

## Learning Objectives

When a Spring Boot service calls an external HTTP API, error handling does not stop at `404` or `503`. The client must read the status code, inspect the body, interpret business error codes, distinguish network errors from protocol errors, and translate them into exceptions and HTTP responses that match **the application's own contract**. Wrong mapping can cause the API to return "not found" when a dependency is broken, automatically retry an unsafe payment operation, expose internal partner details, or write to the database before realizing the request actually failed.

This lesson belongs to the **HTTP Clients and External Services** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Its goal is to design integration tests that verify real interactions across API, service, database, messaging, and external dependencies using JUnit 5, Spring TestContext, HTTP test servers, Testcontainers, fixtures, and data isolation so the suite stays stable in CI.

After this lesson, you will be able to:

- Distinguish **HTTP status**, **error body**, **transport exception**, **business exception**, and **application HTTP response**.
- Define a mapping table based on **per-endpoint semantics**, rather than blindly copying every upstream status downstream.
- Understand how Spring `RestClient`, `RestTemplate`, and `WebClient` surface error responses, and distinguish 4xx/5xx from timeouts, DNS, and connection errors.
- Handle missing, malformed JSON, schema-violating, oversized, or sensitive error bodies.
- Write integration tests for requests flowing through controller → service → HTTP client → a mock server listening on a real socket, using WireMock and MockMvc.
- Verify impacts on transactions/databases, retries, idempotency, circuit breakers, and events when a dependency fails.

## 1. Five Layers of Information in a Failed HTTP Call

Suppose an e-commerce application exposes an endpoint:

~~~http
GET /api/catalog/SKU-123/availability
~~~

The controller calls a partner's inventory service:

~~~http
GET /v1/stock/SKU-123 HTTP/1.1
Host: inventory-partner.example
Accept: application/json
~~~

The partner may return:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SKU_NOT_FOUND",
  "message": "Item SKU-123 does not exist",
  "requestId": "partner-req-83f2"
}
~~~

There are **five layers** to examine:

| Layer | Example | Testing question |
| --- | --- | --- |
| Upstream HTTP status | `404 Not Found` | What does the status mean **under the partner contract**? |
| Upstream error body | `{"code":"SKU_NOT_FOUND"}` | Does the body parse, and does the code match the status? |
| Adapter exception | `CatalogItemNotFoundException` | Did the application translate the external failure into the right internal concept? |
| Business decision | Do not create an order for a missing SKU | Were data, events, or side effects mutated wrongly? |
| Application HTTP response | `404` with `application/problem+json` | Do clients of the app receive a stable, safe contract? |

An upstream `404` **does not automatically** mean downstream should return `404`. If the upstream call hit a wrong path due to misconfiguration, that is an integration outage, not "SKU does not exist." Conversely, an upstream `404` with the defined business code `SKU_NOT_FOUND` can map to a downstream `404`.

### Error Flow Diagram

~~~mermaid
sequenceDiagram
    participant U as Application client
    participant C as Controller
    participant S as Service
    participant A as HTTP Adapter
    participant P as Partner API
    U->>C: GET /api/catalog/SKU-123/availability
    C->>S: getAvailability(SKU-123)
    S->>A: fetch(SKU-123)
    A->>P: GET /v1/stock/SKU-123
    P-->>A: 404 + {"code":"SKU_NOT_FOUND"}
    A->>A: Check status + safely parse body
    A-->>S: CatalogItemNotFoundException
    S-->>C: Propagate business exception
    C-->>U: 404 + ProblemDetail (public code)
~~~

The adapter layer interprets the **external contract**; the service layer decides business consequences; the web layer turns **internal** exceptions into the public contract. Separating these three responsibilities gives tests clear observation points.

## 2. Distinguishing Error Categories

### 2.1. HTTP 4xx: Bad Request or Missing Business Resource?

An upstream 4xx reflects the request **sent to upstream**, not necessarily a fault of the **application's** client.

For example:

- `400` from the partner because the adapter sent the wrong format is an internal integration bug. The downstream client sent a valid request; returning raw `400` blames the wrong caller.
- `401`/`403` from the partner due to an expired API key or wrong service-credential scope is an inter-service configuration/authorization failure; it should not become an end-user `401`/`403`.
- `404 + SKU_NOT_FOUND` is an expected business outcome; it can translate to an application `404` if that SKU is the resource the user requested.
- `409` from a partner rejecting stock reservation due to contention can become an application `409` if the conflict semantics match.
- `422` should pass through as `422` only if the application also publishes that constraint; if the adapter sent schema-invalid data, it is an integration error.
- `429` from the partner indicates dependency quota exhaustion. It **does not mean** the downstream client exceeded an application-managed rate limit.

### 2.2. HTTP 5xx: The Dependency Returned an Error Response

An upstream `500`, `502`, or `503` means the client received an HTTP response for that call, yet the dependency or its infrastructure failed to fulfill it. This differs from failing to connect or a read timeout.

Depending on the downstream contract, the application may return:

- `502 Bad Gateway` when receiving an invalid response or error from upstream while acting as a gateway.
- `503 Service Unavailable` when a feature is temporarily unavailable because of a dependency.
- `504 Gateway Timeout` when a call to a dependency times out, including certain upstream `504` responses with matching timeout semantics.
- A published fallback response, **only** when fallback data is permitted and does not hide dangerous failures.

There is no universal "all 5xx map to the same code" rule for every system. What matters is choosing a table, testing it faithfully, and keeping the contract stable.

### 2.3. Errors Without an HTTP Status

On connection refused, DNS lookup failure, TLS handshake failure, connect timeout, or read timeout, the application may **not have received any HTTP status or error body**. Never fabricate a partner HTTP 500 to represent those failures.

In Spring synchronous HTTP clients, these are typically wrapped in `ResourceAccessException`/`RestClientException` or request-factory exceptions. In `WebClient`, errors may surface via `WebClientRequestException`. Inspect the root cause when distinguishing timeouts from connection failures rather than relying purely on exception message text.

| Situation | HTTP response from upstream? | Adapter outcome category |
| --- | --- | --- |
| `404` with valid error JSON | Yes | Defined business error |
| `503` with `Retry-After` | Yes | Dependency temporarily unavailable |
| `200` with invalid JSON/schema body | Yes | Upstream protocol/contract violation |
| Read timeout before full response arrives | May lack usable response | Transport timeout |
| DNS fails to resolve | No | Transport/connectivity failure |
| TLS certificate error | No valid HTTP response | Transport/security configuration failure |
| Client interrupted or cancelled while reading | Not necessarily | Cancellation/I/O error depending on client |
| Request serialization error before sending | No | Client-side integration failure |

## 3. An Intentional Illustrative Mapping Table

Suppose the inventory partner specifies:

- `GET /v1/stock/{sku}` returns `200` with `{"sku":"SKU-123","available":5}`.
- `404` with `code=SKU_NOT_FOUND` means the SKU does not exist in the partner's catalog.
- `409` with `code=STOCK_CONFLICT` means inventory data is in conflict.
- `429` means the partner is rate-limiting requests.
- `500–599` are partner infrastructure errors.
- Error bodies follow JSON `code`, `message`, `requestId`; the body may be absent during infrastructure outages.

The application's public contract returns errors as `ProblemDetail` with its own `code` field:

| Input from dependency | Internal exception | Application response | Reason |
| --- | --- | --- | --- |
| `200` + valid payload | None | `200` + availability JSON | Success |
| `404` + `SKU_NOT_FOUND` | `CatalogItemNotFoundException` | `404` / `CATALOG_ITEM_NOT_FOUND` | Same "SKU does not exist" meaning |
| `409` + `STOCK_CONFLICT` | `InventoryConflictException` | `409` / `INVENTORY_CONFLICT` | Published business conflict |
| `429` | `PartnerUnavailableException` | `503` / `INVENTORY_TEMPORARILY_UNAVAILABLE` | Upstream quota, not client's quota |
| `500`, `502`, `503` | `PartnerUnavailableException` | `503` / `INVENTORY_TEMPORARILY_UNAVAILABLE` | Dependency failing |
| Upstream `504` | `PartnerTimeoutException` | `504` / `INVENTORY_TIMEOUT` | Timeout in dependency chain |
| Connection refused, DNS, handshake failure | `PartnerUnavailableException` | `503` / `INVENTORY_TEMPORARILY_UNAVAILABLE` | No upstream HTTP status |
| Connect/read timeout | `PartnerTimeoutException` | `504` / `INVENTORY_TIMEOUT` | Wait deadline expired |
| `200` with invalid/missing payload fields | `UpstreamProtocolException` | `502` / `INVENTORY_UPSTREAM_INVALID_RESPONSE` | Violates success contract |
| Unexpected `204`, unhandled `3xx`, `404` with wrong code/body, unexpected `400` or `401` | `UpstreamProtocolException` | `502` / `INVENTORY_UPSTREAM_INVALID_RESPONSE` | Does not match published protocol/semantics |

This is an **illustrative application contract**, not a requirement of HTTP or Spring. Other endpoints might preserve upstream status, choose `502` over `503`, or add retries/fallbacks. What is essential is that **status and error code are matched together**, rather than relying on a single attribute.

### Core Mapping Rules

~~~mermaid
flowchart TD
    A["Call dependency"] --> B{"HTTP response received?"}
    B -->|No| C{"Timeout?"}
    C -->|Yes| D["PartnerTimeoutException → 504"]
    C -->|No| E["PartnerUnavailableException → 503"]
    B -->|Yes| F{"Status and body match success contract?"}
    F -->|Yes| G["Return success data"]
    F -->|No| H{"HTTP status?"}
    H -->|404 + SKU_NOT_FOUND| I["Domain not found → 404"]
    H -->|409 + STOCK_CONFLICT| J["Domain conflict → 409"]
    H -->|429 or transient 5xx| K["Dependency unavailable → 503"]
    H -->|504 upstream timeout| D
    H -->|Other / invalid body| L["Protocol failure → 502"]
~~~

For published error codes, **status and code must match as a valid pair**. For example, a `500` containing `"code":"SKU_NOT_FOUND"` must never turn into `404` simply because the body contains a familiar string; the status indicates the call actually failed differently.

## 4. Safe and Extensible Error Body Design

A partner may return custom JSON, RFC 9457 Problem Details, reverse-proxy HTML, WAF error pages, or empty bodies. The client must tolerate all of these shapes.

### Example Partner Error Body

~~~json
{
  "code": "SKU_NOT_FOUND",
  "message": "Inventory item is missing",
  "requestId": "p-63a19"
}
~~~

### Example Public Application ProblemDetail

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Requested product was not found",
  "code": "CATALOG_ITEM_NOT_FOUND"
}
~~~

`ProblemDetail` is Spring's type for describing HTTP errors in the Problem Details model; APIs can add a stable `type` URI, `instance`, or correlation ID. In this example, `code` is an extension field published by the **application**, not the third-party error code.

**Never copy raw upstream error bodies directly to downstream clients.** External messages can expose sensitive details (internal paths, stack traces, echoed tokens), HTML, unsafe text, or wording incompatible with public language/contracts.

### Inspecting Error Bodies in Order

1. **HTTP code:** Evaluate the status category first and identify valid status/code pairs.
2. **Size limit:** Never read multi-MB error responses onto the heap; cap body bytes read for mapping and logging.
3. **Format:** Parse JSON defensively; do not assume the body always carries an accurate `Content-Type: application/json`.
4. **Schema:** Verify `code` is a non-empty string belonging to the published set of values.
5. **Semantics:** Map to a business error only when **both** status and code match.
6. **Public information:** Return the application's normalized message and code; if information is missing, use the appropriate gateway/dependency error.
7. **Internal observability:** Record status, allowlisted error code, latency, and validated/bounded request/correlation ID; redact credentials and sensitive payloads.

If a body cannot be parsed, do not treat it as success, and do not infer "not found" from a `404` lacking sufficient data. A stable fallback like `502 INVENTORY_UPSTREAM_INVALID_RESPONSE` tells clients this is a dependency/contract failure.

## 5. Spring HTTP Clients and How They Report Errors

| Client | Success | HTTP 4xx/5xx response | Connection/timeout error |
| --- | --- | --- | --- |
| `RestClient` (Spring Framework 6.1+) | `retrieve().body(...)` or `toEntity(...)` | Default throws exception on error status; customize with `onStatus(...)` | Usually via `ResourceAccessException` or `RestClientException` |
| `RestTemplate` | `getForObject(...)`, `exchange(...)` | Default `ResponseErrorHandler` throws `HttpClientErrorException` / `HttpServerErrorException` by status | `ResourceAccessException` |
| `WebClient` | `retrieve().bodyToMono(...)` | Default `WebClientResponseException` for 4xx/5xx; customize with `onStatus(...)`/`exchangeToMono(...)` | `WebClientRequestException` or reactive stack timeout exception |
| Spring Cloud OpenFeign | HTTP client interface | Typically `FeignException`, customizable `ErrorDecoder` | Retryer/transport-specific exceptions |

Exact exception names depend on framework version and underlying request factory, so **test final behavior** rather than coupling assertions to message text or non-contract implementation class names.

### Common Pitfall with WebClient

`retrieve()` normally turns error statuses into `WebClientResponseException` when no handler is registered. Conversely, `exchangeToMono(...)` lets you handle status/body manually; if an error branch fails to emit the right exception/response, the application can silently treat an error as success. With reactive clients, always consume or release the body using the proper API to prevent connection/data-buffer leaks.

### Avoid Masking Errors with Broad Catch Handlers

Catching `Exception` around an entire service and returning `null`/an empty list easily turns a dependency outage into "no data." Convert only **explicitly identified** errors, preserve proper logs/correlation, and let unexpected programming bugs surface through their own handling path.

## 6. Example RestClient Configuration with Finite Timeouts

Code snippets from here on illustrate Spring Boot 3.2+, Spring Framework 6.1+, and Java 17+. Real applications need appropriate dependencies, package declarations, security config, and bean names.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfiguration {

    @Bean("inventoryRestClient")
    RestClient inventoryRestClient(Environment environment) {
        var requestFactory = new SimpleClientHttpRequestFactory();

        // Example: finite timeouts so threads are never held indefinitely.
        requestFactory.setConnectTimeout(1_000);
        requestFactory.setReadTimeout(1_500);

        return RestClient.builder()
                .baseUrl(environment.getRequiredProperty(
                        "app.inventory.base-url"))
                .requestFactory(requestFactory)
                .build();
    }
}
~~~

Application configuration property:

~~~yaml
app:
  inventory:
    base-url: https://inventory-partner.example
~~~

Timeouts must be chosen based on SLO, client type, retry count, and total deadline of inbound requests. `connectTimeout` bounds TCP connection setup; `readTimeout` bounds reading data in this request factory. Across other clients/pools/HTTP2, timeout names and scopes may vary. Never treat these two settings as the total deadline across a multi-attempt sequence.

**Note:** In integration tests, `app.inventory.base-url` must point to an **HTTP test server on the test machine/container**, never calling production or shared environments.

## 7. Creating Application Exceptions Independent of the HTTP Client

The service/controller layer need not know about library-specific `HttpClientErrorException` or `WebClientResponseException`. Define exceptions expressing application semantics:

~~~java
class CatalogItemNotFoundException extends RuntimeException {}

class InventoryConflictException extends RuntimeException {}

class PartnerUnavailableException extends RuntimeException {
    PartnerUnavailableException() {}
    PartnerUnavailableException(Throwable cause) {
        super(cause);
    }
}

class PartnerTimeoutException extends RuntimeException {
    PartnerTimeoutException() {}
    PartnerTimeoutException(Throwable cause) {
        super(cause);
    }
}

class UpstreamProtocolException extends RuntimeException {
    UpstreamProtocolException() {}
    UpstreamProtocolException(Throwable cause) {
        super(cause);
    }
}
~~~

`PartnerUnavailableException` expresses **cannot rely on the partner right now**, without assuming the partner returned `503`. Causes can be HTTP 503, 429, connection refused, or DNS failure.

Never dump raw upstream bodies into `exception.getMessage()` and send them straight to the client. If you need status/partner codes for metrics, use typed, validated fields with bounded lengths and avoid logging raw responses. In services calling multiple partners, you can define common error categories plus adapter-specific metadata, while keeping public APIs on domain error codes.

## 8. Implementing the RestClient Adapter: Reading Status and Body Properly

Partner success contract:

~~~json
{"sku":"SKU-123","available":5}
~~~

The adapter must verify:

- Body is non-null and parses as JSON.
- `sku` in the body matches the requested SKU.
- `available` is a non-negative integer; do not let primitive `int` hide a missing field behind default `0`.
- Status matches the success contract (e.g., `200`, rather than silently accepting `204` as valid data).
- Error responses are parsed with a byte limit and safe fallback.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.InputStream;
import java.io.IOException;
import java.net.SocketTimeoutException;
import java.net.http.HttpTimeoutException;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

record PartnerAvailability(String sku, Integer available) {}
record InventoryAvailability(String sku, int available) {}
record PartnerError(String code) {}

@Service
class PartnerInventoryClient {
    private static final int ERROR_BODY_LIMIT = 8 * 1024;

    private final RestClient http;
    private final ObjectMapper json;

    PartnerInventoryClient(
            @Qualifier("inventoryRestClient") RestClient http,
            ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    InventoryAvailability getAvailability(String sku) {
        try {
            PartnerAvailability payload = http.get()
                    .uri("/v1/stock/{sku}", sku)
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .onStatus(
                        status -> status.value() >= 300,
                        (request, response) -> {
                            int status =
                                    response.getStatusCode().value();
                            PartnerError error =
                                    readErrorSafely(response.getBody());

                            if (status == 404
                                    && "SKU_NOT_FOUND".equals(error.code())) {
                                throw new CatalogItemNotFoundException();
                            }
                            if (status == 409
                                    && "STOCK_CONFLICT".equals(error.code())) {
                                throw new InventoryConflictException();
                            }
                            if (status == 504) {
                                throw new PartnerTimeoutException();
                            }
                            if (status == 429 ||
                                    (status >= 500 && status <= 599)) {
                                throw new PartnerUnavailableException();
                            }
                            // Unknown code or status/code combination:
                            throw new UpstreamProtocolException();
                        })
                    .body(PartnerAvailability.class);

            if (payload == null
                    || payload.sku() == null
                    || !sku.equals(payload.sku())
                    || payload.available() == null
                    || payload.available() < 0) {
                throw new UpstreamProtocolException();
            }

            return new InventoryAvailability(
                    payload.sku(), payload.available());

        } catch (ResourceAccessException e) {
            if (causedByTimeout(e)) {
                throw new PartnerTimeoutException(e);
            }
            throw new PartnerUnavailableException(e);

        } catch (RestClientException e) {
            // For example: 200 body could not be deserialized.
            throw new UpstreamProtocolException(e);
        }
    }

    private PartnerError readErrorSafely(InputStream body) {
        if (body == null) {
            return new PartnerError(null);
        }

        try {
            byte[] raw = body.readNBytes(ERROR_BODY_LIMIT + 1);
            if (raw.length > ERROR_BODY_LIMIT) {
                return new PartnerError(null);
            }

            JsonNode root = json.readTree(raw);
            if (root == null || !root.isObject()) {
                return new PartnerError(null);
            }

            JsonNode code = root.path("code");
            if (!code.isTextual()
                    || code.textValue().length() > 80) {
                return new PartnerError(null);
            }

            return new PartnerError(code.textValue());

        } catch (IOException | RuntimeException ignored) {
            // Body/parse error: never expose raw data to public API.
            return new PartnerError(null);
        }
    }

    private static boolean causedByTimeout(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof SocketTimeoutException
                    || current instanceof HttpTimeoutException) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }
}
~~~

**Limitations of the example:** This is an illustrative adapter for a simple `GET` contract. If the HTTP client auto-follows redirects, `3xx` statuses may not reach `onStatus`; redirect policies should be configured and tested separately, especially when calling URLs with credentials. Different request factories may wrap timeouts differently. If your framework/client throws another exception type before entering `onStatus`, check and normalize for your runtime.

### Why Use `onStatus`?

Default `retrieve()` throws generic HTTP exceptions for 4xx/5xx; `onStatus` allows **explicit decisions** based on status and error body. This is especially useful when:

- `404` with a known code is an expected business outcome.
- `404` without a valid body must be a protocol failure.
- `429` is upstream quota, requiring a dependency-unavailable response.
- `500` must never turn into `404` just because the body says "not found."

If the error body exceeds the size limit or has broken JSON, the adapter still returns a predictable exception. Raw data never enters public messages. In production, also consider controlled logging, content type, charset, compressed responses, and buffer limits suited to the real client.

### Handling Invalid 2xx Responses

In the example, `204 No Content` produces a null payload and `UpstreamProtocolException` because the contract specifies `200` with a body. If the partner defines `204` as "no stock," explicitly define those semantics and test them separately, rather than defaulting `null` to "quantity 0" when a resource is actually missing.

Also note: `RestClientException` from HTTP message conversion (e.g., failing to parse JSON into the record) maps to a protocol exception; this differs from a transport timeout. Tests target **public behavior** rather than depending on which concrete exception class a framework uses underneath.

## 9. Translating Internal Exceptions into ProblemDetail

The web layer knows only business errors and normalized dependency errors. Example controller:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record AvailabilityResponse(String sku, int available) {}

@RestController
@RequestMapping("/api/catalog")
class AvailabilityController {
    private final PartnerInventoryClient inventory;

    AvailabilityController(PartnerInventoryClient inventory) {
        this.inventory = inventory;
    }

    @GetMapping(
        path = "/{sku}/availability",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    AvailabilityResponse availability(@PathVariable String sku) {
        InventoryAvailability result =
                inventory.getAvailability(sku);

        return new AvailabilityResponse(
                result.sku(), result.available());
    }
}
~~~

`@RestControllerAdvice` defines the public error contract:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorHandler {

    @ExceptionHandler(CatalogItemNotFoundException.class)
    ResponseEntity<ProblemDetail> itemNotFound() {
        return problem(HttpStatus.NOT_FOUND,
                "CATALOG_ITEM_NOT_FOUND",
                "Requested product was not found");
    }

    @ExceptionHandler(InventoryConflictException.class)
    ResponseEntity<ProblemDetail> conflict() {
        return problem(HttpStatus.CONFLICT,
                "INVENTORY_CONFLICT",
                "Inventory data has a conflict");
    }

    @ExceptionHandler(PartnerUnavailableException.class)
    ResponseEntity<ProblemDetail> unavailable() {
        return problem(HttpStatus.SERVICE_UNAVAILABLE,
                "INVENTORY_TEMPORARILY_UNAVAILABLE",
                "Inventory check is temporarily unavailable");
    }

    @ExceptionHandler(PartnerTimeoutException.class)
    ResponseEntity<ProblemDetail> timeout() {
        return problem(HttpStatus.GATEWAY_TIMEOUT,
                "INVENTORY_TIMEOUT",
                "Inventory system took too long to respond");
    }

    @ExceptionHandler(UpstreamProtocolException.class)
    ResponseEntity<ProblemDetail> invalidResponse() {
        return problem(HttpStatus.BAD_GATEWAY,
                "INVENTORY_UPSTREAM_INVALID_RESPONSE",
                "Could not read response from inventory system");
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code, String detail) {

        ProblemDetail body =
                ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(status.getReasonPhrase());
        body.setProperty("code", code);

        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(body);
    }
}
~~~

What to verify:

- Response carries the exact status per table, `Content-Type: application/problem+json` header, and consistent `status` and `code`.
- Public messages are stable and never contain partner `requestId` or internal stack traces.
- Unknown partner errors are never exposed with statuses or messages violating the contract.
- Error responses do not lose required properties during serialization, especially `code`.

**Never use `@ExceptionHandler(Exception.class)` to turn every exception into a dependency error.** Programming, database, validation, and security errors have distinct meanings; handle them under appropriate application rules so bugs are not masked.

## 10. Designing Integration Tests with a Real HTTP Server

To test the adapter, create scenarios where the partner **actually returns an HTTP response** or **fails to respond**. Directly mocking `PartnerInventoryClient` or `RestClient` verifies only mocked logic and proves nothing about HTTP statuses, headers, error bodies, timeouts, or response conversion through the real client.

A test server such as **WireMock** or **MockWebServer** opens a local port, accepts requests from the real HTTP client, and returns fixture-controlled statuses/bodies.

~~~mermaid
flowchart LR
    T["JUnit + MockMvc"] --> C["Spring MVC Controller"]
    C --> S["Real Service/Adapter"]
    S --> H["Real RestClient"]
    H --> W["WireMock on localhost"]
    W --> H
    S --> D["PostgreSQL Testcontainer (if stateful)"]
    T --> V["Assert status, body, SQL, side effects"]
    C --> T
    D --> V
~~~

Distinguish three test tiers:

| Tier | What is actually tested | Limitations |
| --- | --- | --- |
| Mapping function unit test | Status/code → exception table | Does not test HTTP client/serialization |
| `MockRestServiceServer` or matching client mock | Client request/response with mock request factory | Does not prove socket, DNS, TLS, or container behavior |
| `SpringBootTest + MockMvc + WireMock` | Controller, service, RestClient, real HTTP call to mock server | Inbound HTTP is simulated by MockMvc, not over an inbound socket |
| `SpringBootTest(RANDOM_PORT) + WireMock` | Real inbound HTTP and real outbound HTTP, request transactions | Higher cost; DB/broker still need separate test dependencies |

The last group fits when you also need to test filters, server encoding, disconnects, or ingress timeouts. `MockMvc + WireMock` is usually fast enough to catch critical mapping bugs.

## 11. Writing JUnit 5 + WireMock + MockMvc Tests

Example uses the **WireMock 3.x Java API**; actual versions and imports/dependencies must align with the project. The code below sits in one test class assuming the beans/controllers from sections 6–9 are scanned by the application.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class InventoryErrorMappingIT {
    private static final WireMockServer partner =
            new WireMockServer(options().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add("app.inventory.base-url", partner::baseUrl);
    }

    @Autowired MockMvc mvc;

    @BeforeEach
    void resetStubs() {
        partner.resetAll();
    }

    @AfterAll
    static void shutdownPartner() {
        partner.stop();
    }

    @Test
    void success_returnsAvailabilityFromRealHttpClient()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-OK"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-OK","available":7}
                    """)));

        mvc.perform(get("/api/catalog/SKU-OK/availability"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sku").value("SKU-OK"))
            .andExpect(jsonPath("$.available").value(7));

        partner.verify(exactly(1),
            getRequestedFor(urlEqualTo("/v1/stock/SKU-OK")));
    }

    @Test
    void notFoundWithKnownCode_mapsToPublic404()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-MISSING"))
            .willReturn(aResponse()
                .withStatus(404)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "code":"SKU_NOT_FOUND",
                      "message":"Internal inventory record missing",
                      "requestId":"partner-secret-trace"
                    }
                    """)));

        mvc.perform(get("/api/catalog/SKU-MISSING/availability"))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.code")
                .value("CATALOG_ITEM_NOT_FOUND"))
            .andExpect(content().string(
                org.hamcrest.Matchers.not(containsString(
                    "partner-secret-trace"))));
    }

    @Test
    void partner503_mapsToPublic503() throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-DOWN"))
            .willReturn(aResponse()
                .withStatus(503)
                .withBody("<html>proxy unavailable</html>")));

        mvc.perform(get("/api/catalog/SKU-DOWN/availability"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code").value(
                "INVENTORY_TEMPORARILY_UNAVAILABLE"));
    }

    @Test
    void unknown404Body_isGatewayFailureNotDomainNotFound()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-UNKNOWN"))
            .willReturn(aResponse()
                .withStatus(404)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"UNEXPECTED_ENDPOINT"}
                    """)));

        mvc.perform(get("/api/catalog/SKU-UNKNOWN/availability"))
            .andExpect(status().isBadGateway())
            .andExpect(jsonPath("$.code").value(
                "INVENTORY_UPSTREAM_INVALID_RESPONSE"));
    }

    @Test
    void invalidSuccessBody_isGatewayFailure()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-BADJSON"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-BADJSON","available":"not-a-number"}
                    """)));

        mvc.perform(get("/api/catalog/SKU-BADJSON/availability"))
            .andExpect(status().isBadGateway())
            .andExpect(jsonPath("$.code").value(
                "INVENTORY_UPSTREAM_INVALID_RESPONSE"));
    }
}
~~~

**Test server lifecycle:** The test uses a static WireMock started before Spring resolves `@DynamicPropertySource`; WireMock provides a real endpoint on a random port. When multiple test classes reuse the `ApplicationContext` cache, ensure the server's lifetime is never shorter than the context lifetime holding the created client bean. You can share an extension/context lifecycle per suite or restrict context caching when needed.

### What the Tests Proved

- Real `RestClient` sent requests to the right path on the mock HTTP server.
- Upstream status/body traversed `retrieve().onStatus`, the adapter, exceptions, and advice.
- Public responses carried the right error code and status without leaking restricted partner details.
- Non-JSON error payloads were still handled intentionally on 5xx responses.
- Type-invalid success bodies did not turn into fake valid data.

### What the Tests Did Not Prove

WireMock simulates responses from fixtures. It **does not prove** the real partner implements the exact schema, nor does it test production TLS/credentials or real external DNS errors. That requires bilateral contract tests, sandbox/consumer-driven contract checks, or controlled testing against the real system when permitted.

## 12. Expanding the Negative Test Case Matrix

One `404` test and one `503` test are not enough. Maintain an explicit matrix:

| Stub/condition | Expectation | Additional assertion |
| --- | --- | --- |
| `200` valid body | `200`, accurate data | Request sent with exact method/path/headers |
| `200` missing `available` | `502` | Does not silently default to `0` |
| `200` negative available | `502` | Domain does not accept nonsensical data |
| `200` body SKU differs from request | `502` | Does not return stock of another SKU |
| `204` when contract specifies `200` | `502` | Does not turn null into "out of stock" |
| `404` + `SKU_NOT_FOUND` | Public `404` | Clean public code and message |
| `404` empty body, HTML, or unknown code | `502` | Does not falsely report "not found" |
| `409` + `STOCK_CONFLICT` | `409` | Does not record "reserved successfully" |
| `409` with non-matching code | `502` | Does not treat every `409` as a business conflict |
| Unexpected `400`/`401`/`403` | `502` per sample contract | Does not convert into end-user permission error |
| `429` + `Retry-After` | `503` | Policy-bound retries; never copy header unconditionally |
| `500`/`502`/`503`, broken error body | `503` | No HTML/trace leak |
| Upstream `504` | `504` | Distinguishes timeout error |
| Read timeout | `504` | Client stops waiting within finite bound |
| Connection refused | `503` | No fake upstream status |
| Oversized error body | Status-based fallback | Does not load entire body/error into memory |
| Unexpected redirect | Per redirect policy | Never sends credentials to unknown host |

**On security:** A `401` caused by an unauthenticated API user must be produced by **the application's security layer**. A `401` from a partner due to wrong service credentials must be handled as a dependency/integration error. Despite sharing the same number, the two events carry different meanings and remediation owners.

## 13. Timeouts and Connection Errors: Testing Without the Internet

WireMock can delay responses to force a read timeout. With the 1,500 ms read timeout from section 6, an illustrative test:

~~~java
@Test
void slowPartner_mapsTo504() throws Exception {
    partner.stubFor(get(urlEqualTo("/v1/stock/SKU-SLOW"))
        .willReturn(aResponse()
            .withStatus(200)
            .withFixedDelay(3_000)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"sku":"SKU-SLOW","available":3}
                """)));

    mvc.perform(get("/api/catalog/SKU-SLOW/availability"))
        .andExpect(status().isGatewayTimeout())
        .andExpect(jsonPath("$.code").value("INVENTORY_TIMEOUT"));
}
~~~

This code is a **test method added to `InventoryErrorMappingIT` in section 11**. The fixed delay must exceed the client read timeout by a clear margin to avoid CI timing jitter. The test server will remain busy handling that request briefly; teardown must be managed properly without using arbitrary `Thread.sleep` waits.

To test **connection refused**, you can point the client to a local port known to have no listener, though guessing free ports can flake in CI. Prefer a controlled fake server capable of closing sockets, or a test request factory designed to emit deterministic I/O errors, keeping at least one group of real-HTTP tests for critical network behaviors.

### Distinguishing Timeouts Across Phases

| Phase | Meaning | Expected rule |
| --- | --- | --- |
| Cannot establish TCP connection in time | Connect timeout | Dependency timeout/unavailable per contract |
| Connected, no response in time | Read/response timeout | `504` per sample contract |
| DNS/TLS failure | Connectivity/configuration error | `503` or `502` per contract, logged internally |
| Total duration across retries exceeds deadline | Overall deadline | Cancel remaining attempts, return stable error |
| Downstream client cancels request | Cancellation | Stop unnecessary work when possible; test side effects separately |

Do not tune only `readTimeout` and assume you bounded the total duration of a request with 3 retries, backoff, and connection-pool wait. Design an end-to-end **time budget** and verify attempt counts/latencies at the appropriate layer.

## 14. Retry, Rate Limit, and Idempotency

Retries introduce new behavior, not just "nicer status handling." If an adapter retries, each error also affects dependency call counts, latency, and side effects.

### Reference Policy

| Condition | Auto-retry? | Reason |
| --- | --- | --- |
| Inventory `GET` receives `503` or brief timeout | Possibly, bounded count | GET is read-only; mitigates transient glitches |
| `GET` receives `404 + SKU_NOT_FOUND` | No | Stable business outcome |
| `GET` receives `400` from malformed request | No | Retrying repeats a configuration bug |
| `429` with `Retry-After` | Possibly within time/quota budget | Respect rate limits, avoid retry storms |
| Payment-creation `POST` hits read timeout | **Do not retry blindly** | Upstream may have committed before timeout |
| `POST` with idempotency key and contract support | Possibly, under explicit rules | Repeating request does not duplicate side effects |
| `409` business conflict | Usually no | Needs state resolution, not endless repetition |

A payment request hitting read timeout **does not prove payment did not happen**. To prevent double charges, maintain stable idempotency keys/correlation IDs, transaction status lookup APIs, or reconciliation flows. Tests must verify the same key does not create two records/charges when network errors happen after upstream commits.

### Checking Attempt Counts

Suppose the app has a policy to retry once on `503` for `GET`. The test must stub a concrete sequence and call WireMock `verify(exactly(2), getRequestedFor(...))`. If retry is not configured, expect exactly one request. Avoid writing tests that check "just got 200," because a client retrying 100 times would still return 200 while overloading upstream.

In CI, prefer very short/configurable backoffs, fake clocks/schedulers when testing algorithms, or separate integration tests that truly need to wait. Avoid long delays that make suites slow and flaky.

### Never Copy `Retry-After` Unconditionally

The `Retry-After` header can be delta-seconds or an HTTP-date. Parsers must tolerate empty/malformed values, enforce a maximum cap, and consider deadlines and clock skew. A partner-supplied value must never force the app to wait indefinitely or automatically translate into a downstream `429` if that 429 is not the application's own rate limit.

## 15. Circuit Breaker, Fallback, and Bulkhead

When a dependency fails frequently, the application may use a circuit breaker to stop sending requests temporarily. This adds a failure path **with no HTTP response**:

~~~mermaid
flowchart TD
    A["Inbound request"] --> B{"Circuit breaker allows call?"}
    B -->|No, OPEN| C["Fallback or PartnerUnavailableException"]
    B -->|Yes| D["Call partner HTTP"]
    D --> E{"Success?"}
    E -->|Yes| F["Return data and update metrics"]
    E -->|No| G["Map error / retry per policy"]
    G --> H["Circuit breaker records failure"]
~~~

What to verify:

- When the breaker is **OPEN**, no requests reach WireMock; the public API returns the proper error/fallback.
- When the breaker is **HALF_OPEN**, probe request counts and state transitions match configuration.
- An expected business `404` should not be counted as "dependency broken" if breaker policy excludes that exception.
- Fallbacks must never fabricate "in stock" without evidence; for inventory or payment data, a wrong fallback can be worse than a `503`.
- Bulkheads cap resources (threads/connections/concurrency); bulkhead rejections must map explicitly or normalize to dependency-unavailable per contract.

This illustrates the principles independent of a specific library. With Resilience4j or equivalents, reset state per fixture/context; shared breaker state between tests creates order dependencies.

## 16. Database State, Transactions, and Side Effects on Upstream Errors

Because this lesson belongs to the integration testing module, it does not stop at response codes. Suppose a service implements "reserve stock":

1. Receive `POST /api/orders`.
2. Check stock via partner HTTP.
3. If valid, save `Order` in PostgreSQL.
4. Write `OrderCreated` outbox and publish after commit.

If the partner returns `503`, the application must return the contracted error **and must not create a committed order or success event**. If DB writes happen before calling the partner, the service must define appropriate transactions/compensation.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as OrderService
    participant P as Partner HTTP
    participant D as PostgreSQL
    participant O as Outbox/Broker
    C->>S: POST /api/orders
    S->>P: Check inventory
    P-->>S: 503 Service Unavailable
    S-->>C: 503 public ProblemDetail
    Note over D,O: No successful order/outbox row
~~~

Meaningful integration assertions:

| Case | HTTP response | DB state | Messaging |
| --- | --- | --- | --- |
| Partner 200, valid request | `201` | New order committed | Outbox/success event emitted once |
| Partner 404 missing SKU | `404` | No new order created | No `OrderCreated` emitted |
| Partner 409 conflict | `409` | No "reserved" state recorded | No success event emitted |
| Partner 429/503 | `503` | No new order created | No success event emitted |
| Partner timeout | `504` | Per recovery/compensation contract | No false event emitted |
| Partner 200 with invalid body | `502` | Invalid data not used | No success event emitted |

**Database transactions do not automatically roll back partner HTTP calls.** If upstream executed a side-effecting action before failing/timing out, rolling back the app's DB does not undo that remote side effect. For reservation/payment flows, use idempotency, sagas/compensation, or reconciliation per business architecture.

### Testing with Testcontainers When Real Data Is Involved

- Run PostgreSQL via Testcontainers with the application's real migrations.
- Use `@SpringBootTest` to run real controller, service, repository, and HTTP adapter; WireMock replaces only upstream.
- Seed isolated fixtures for orders/customers using per-test UUIDs or namespaces.
- For tests verifying **post-commit** state, avoid `@Transactional` on the test method while assuming the server/request committed as in production.
- After the request, query repositories/JDBC from an appropriate transaction to inspect real rows/outbox/events.
- Use a Kafka/RabbitMQ container or contract-aligned fake when proving real message delivery. Async events require bounded polling.
- Clean up all committed data along with related object keys, outbox rows, and consumer offsets/topic fixtures.

In `@SpringBootTest + @AutoConfigureMockMvc`, if the test method opens a transaction, synchronous controllers/services can join the test transaction and roll back at the end, masking `AFTER_COMMIT` checks. With `RANDOM_PORT`, server requests run on another thread so test transaction rollback **does not automatically roll back** server transactions.

## 17. Logging, Tracing, and Security During Error Mapping

In distributed environments, two different IDs exist:

- **Application correlation/trace ID:** managed by the app or observability framework across requests and internal spans.
- **Partner-returned request ID:** auxiliary support metadata, which is **untrusted external data**.

Tests should verify:

- Partner requests include the contracted correlation header; access tokens never leak into public responses.
- Public error responses omit raw internal URLs, tokens, secrets, cookies, stack traces, upstream HTML, or unnecessary PII.
- Metrics classify cleanly: `upstream_http_status`, `mapped_error_code`, latency, timeouts, retries, circuit-open—avoiding high-cardinality labels like arbitrary SKUs or request IDs.
- Logs for missing or corrupt bodies capture bounded diagnostics without dumping raw sensitive bodies.
- `Retry-After` or custom partner headers are validated and forwarded only when permitted by contract.

**A subtle security bug:** never let clients send arbitrary URLs used as `baseUrl`/redirect targets for outbound HTTP clients. That enables SSRF or leaking credentials to unauthorized hosts. Integration tests can verify the adapter only calls allowlisted hosts and does not follow cross-host redirects with credentials.

## 18. Consumer-Driven Contracts and Partner Changes

WireMock stubs reflect **our assumptions** and do not guarantee the real partner still obeys them. When a partner changes error schemas, statuses, or headers, you need a drift-detection strategy:

- **Consumer-driven contracts** (e.g., Pact) define requests and required provider responses; providers verify them in their pipeline when coordinated.
- **Sandbox integration** tests the app against a partner-provided test environment, using fixtures/idempotency to avoid real-data impact.
- **Versioned schema fixtures** retain old/new payload samples for client upgrades.
- **Monitoring** catches spikes in `UpstreamProtocolException`, unknown status/code pairs, or deserialization failures post-deploy.
- **Intentional tolerance** when partners add optional fields (allowing unknown JSON fields) while still rejecting missing required fields or type changes.

| Partner change | Impact | Required test |
| --- | --- | --- |
| Adds optional JSON field | Often harmless | Success/error parsing still works |
| Renames `code=SKU_NOT_FOUND` to `ITEM_ABSENT` | Can turn business 404 into 502 | Old/new fixtures, controlled mapping update |
| Changes 503 error body to HTML | JSON parser fails | Still maps 503, no HTML leak |
| Returns `200` missing `available` | Data could default to 0 | Protocol failure 502 |
| Returns `Retry-After` as HTTP-date | Retry logic may misparse | Test both seconds and HTTP-date |
| Changes URL/redirect host | Failure or credential leak risk | Security/redirect policy tests |
| Adds new 429 quota | Retry storm if unrecognized | 503 mapping and bounded retry |
| Changes 404 semantics | App reports wrong reason | Pre-release contract review |

Never assume a new error code means the same thing as an old one merely due to similar naming. Update contracts based on real semantics and guard them with tests.

## 19. Hands-On Exercise

**Context:** Your catalog service calls an external inventory API via Spring `RestClient`. The public endpoint must return availability or normalized errors, while never creating committed orders/events when the dependency fails.

Tasks:

1. Define the mapping table from upstream status + error code → internal exception → public status/code as in section 3.
2. Configure `RestClient` with finite timeouts and a property-driven base URL; override the URL in tests with a random-port WireMock server.
3. Implement a size-bounded error body parser validating `code` type with fallback for empty/malformed JSON.
4. Implement `onStatus(...)` and distinct exceptions for not-found, conflict, unavailable, timeout, and protocol failure.
5. Implement `@RestControllerAdvice` returning normalized `ProblemDetail` without echoing raw upstream messages.
6. Write JUnit 5 + Spring TestContext + WireMock + MockMvc tests for 200, 404 known code, 404 unknown code, 409, 429, 503, 504, 204, and 200 invalid body.
7. Write a timeout test using a WireMock delay longer than the configured read timeout; verify `504` is returned without hanging indefinitely.
8. If retries exist, stub one 503 followed by 200, verifying exact attempt count, backoff/deadline, and no retry on business 404.
9. If the service persists orders and events, integrate PostgreSQL/broker Testcontainers, assert **no** order/outbox rows are committed on any error branch, and clean up committed data.
10. Add fixtures for two error schema versions to catch breaking partner contract changes.

**Completion criteria:** The status/code table is consistently implemented in the adapter, the controller exposes a stable public error contract, the real HTTP client is tested against a socket-level mock server, timeouts/retries are bounded, and DB/messaging state never reports false success when dependencies fail.

## 20. Checklist When Reviewing an HTTP Client Integration Test

| Question | Expected evidence |
| --- | --- |
| Are HTTP responses distinguished from transport failures? | Separate tests for 4xx/5xx vs. timeout/connection errors |
| Are both status and error body code checked? | 404 with valid code maps to domain; 404 unknown code maps to protocol |
| Are missing, corrupt, or oversized error bodies handled? | Negative fixtures do not cause exceptions leaking internals |
| Are invalid 2xx payloads caught? | Tests for missing fields, wrong types, SKU mismatches |
| Is public mapping stable and safe? | `ProblemDetail` status/code, no raw upstream echo |
| Is the real HTTP client used in integration tests? | WireMock/MockWebServer receives requests on a test port |
| Are timeouts finite and distinguished? | Connect/read/overall budget per runtime client |
| Are retries conditional and bounded? | Assert attempt counts; avoid blind retries of non-idempotent calls |
| Are 429, `Retry-After`, and circuit breakers covered? | Tests for quota/fallback/circuit-open when features exist |
| Are request method, URI, and headers verified? | WireMock verifies exact endpoint without leaking credentials |
| Is partner schema drift tested? | Contract fixtures and consumer-provider verification where available |
| Is DB state verified after failures? | No committed order/outbox on error, tested with real repositories |
| Are messaging/`AFTER_COMMIT` semantics tested? | Events emitted post-commit; no success event on failure |
| Are fixtures and CI resources isolated? | Dynamic ports, reset stubs, test namespaces, cleanup |
| Are mock server limits understood? | No claims of testing TLS/DNS/production providers without real checks |

**Key takeaway:** HTTP error mapping is part of the **business contract**. Read status and error body as two distinct signals, normalize them into meaningful application exceptions, return safe public error bodies, and test the real path through the HTTP client. A good integration test also proves that **when a dependency fails, databases, messages, and side effects never report false success**.
