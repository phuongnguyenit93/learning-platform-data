# Distinguishing Mocking a Java Client from a Mock HTTP Server

In Java unit testing, a common need is to isolate an external system: the application calls an API to fetch product prices, check inventory, process payments, or send notifications. There are at least two distinct ways to "mock an API":

1. **Mock the Java client with Mockito**: replace the Java object the service calls—such as a `CatalogClient` interface—with a test double. The test creates no real HTTP requests.
2. **Use a mock HTTP server**: keep the real Java client/HTTP adapter, but point the target address to a test server (typically running on `127.0.0.1`). In this case, real code still sends requests and receives responses over the HTTP protocol.

These two approaches are not equivalent ways of writing the same thing. They verify **two different boundaries**. Mocking the Java client makes business tests fast and isolated; an HTTP mock server tests integration details such as HTTP method, path, headers, status code, body, and how the adapter translates HTTP errors into Java errors.

This lesson belongs to the **External Dependencies** chapter of the test double and Mockito practice module. We will write a real `QuoteService`, an adapter using `java.net.http.HttpClient`, and two types of tests using **JUnit Jupiter (JUnit 5)**, then determine when WireMock, MockWebServer, or integration tests with a real service are needed. The focus is on mocking just enough so tests do not break on refactoring while still providing solid evidence at the network boundary.

## 1. Ask the Right Question Before Choosing a Test Double

A service may call a Java port, which in turn implements HTTP:

~~~mermaid
flowchart LR
    T["JUnit test"] --> S["QuoteService<br/>business logic"]
    S --> C["CatalogClient<br/>Java interface"]
    C --> A["JdkCatalogClient<br/>HTTP adapter"]
    A --> H["JDK HttpClient"]
    H --> R["External Catalog API"]
~~~

There are two natural isolation points:

~~~mermaid
flowchart TB
    subgraph U["Business test"]
        UT["JUnit + Mockito"] --> US["Real QuoteService"]
        US --> UM["CatalogClient mock"]
        UM -. "Creates no HTTP requests" .-> UN["External API"]
    end
    subgraph I["HTTP adapter test"]
        IT["JUnit"] --> IA["Real JdkCatalogClient"]
        IA --> IH["Real HttpClient"]
        IH --> IM["Mock HTTP server<br/>127.0.0.1:port"]
    end
~~~

**Business test prompt:** "When an order has 3 items at 1,250 cents each, the total is 3,750 cents; if the quantity is invalid, do not look up the price." There is no need to spin up HTTP to prove that formula and validation branch.

**Adapter test prompt:** "Does it send `GET /v1/prices/SKU-7` and header `Accept: text/plain`? Is a `404` response mapped to `CatalogNotFoundException`?" If you mock `CatalogClient` directly, these questions remain unverified because the real HTTP adapter never runs.

| Criterion | Mock Java Client (Mockito) | HTTP Mock Server |
| --- | --- | --- |
| Real code executed | Service/SUT; the client is replaced with a mock. | Real HTTP adapter and HTTP client; the remote server is replaced. |
| Creates HTTP requests | No. | Yes, to the test server. |
| Verifies URI, method, headers, and body over the wire? | No, unless the test only inspects Java objects created by the SUT. | Yes, if the server records them and the test asserts them. |
| Controlling responses | `when(...).thenReturn(...)`, `thenThrow(...)`. | Sets HTTP status, headers, body, delay, and connection behavior per server capabilities. |
| Cost | Low, no sockets or context required. | Higher: opens a loopback port, runs client/server, cleans up resources. |
| Bugs easily caught | Wrong formula, wrong business branch, wrong collaborator call. | Wrong HTTP method/path/headers, body parsing, status mapping, encoding. |
| Cannot prove | The real HTTP path. | That real production service is up or that the remote contract will not change. |

You may need **both types of tests** at different layers. What you should avoid is starting an HTTP server just to test simple multiplication, or only mocking the Java client and claiming HTTP integration has been tested.

## 2. Three Terms Often Lumped Together as "Mock"

### 2.1. Mocking a Business Port

~~~java
interface CatalogClient {
    long loadUnitPriceCents(String sku);
}
~~~

A Mockito mock of `CatalogClient` replaces the entire behavior of the adapter. It does not use `HttpClient`, open sockets, or parse HTTP status codes. It is the ideal test double when testing `QuoteService`.

### 2.2. Mocking the Java HTTP Client Directly

You can mock `java.net.http.HttpClient` or a wrapper around it, stub `send(...)`, and return a fake `HttpResponse<String>`. You can then capture the `HttpRequest` argument to inspect the URI, method, or headers **created by the adapter**. However, **no real request is sent over TCP**, and issues occurring on the network, in response decoding, redirects, or TLS will not be verified.

This approach is useful for some narrow adapter unit tests, but it is not equivalent to an HTTP mock server. With `HttpClient.send(...)` taking a generic response body handler, direct mocking can also leave tests with more complex matchers/captors than a small test server.

### 2.3. HTTP Mock Server

An HTTP mock server receives **real HTTP requests** from the client under test and returns **HTTP responses defined by the test**. It can run in the same JVM while still going over a loopback socket, or in a separate test process/container.

Common tools:

- **WireMock:** convenient when you need to declare stubs by URL, headers, JSON/body, state, latency, and verify requests.
- **OkHttp MockWebServer:** simulates endpoints using queued responses, reads back recorded requests, and tests HTTP clients sequentially.
- **JDK `HttpServer`:** built into the JDK, suitable for demonstrating simple HTTP exchanges, though it lacks high-level stub/verify DSLs.
- **Spring `MockRestServiceServer`:** intercepts requests of a suitably configured Spring client inside the JVM; very useful for `RestTemplate`/`RestClient`, but **does not necessarily open a TCP socket like WireMock/MockWebServer**. Do not equate every tool with "server" in its name.

The term "mock server" here refers to a **test server**; it does not mean Mockito mocked the Java client object.

## 3. Business Boundary: Real `QuoteService` and `CatalogClient` Port

Let us build an easy-to-calculate scenario. The pricing system returns **unit price in cents** as an integer `long`; the service validates inputs, fetches the price, and computes the total using `Math.multiplyExact(...)`.

~~~java
import java.util.Objects;

interface CatalogClient {
    long loadUnitPriceCents(String sku);
}

record QuoteResult(
    String sku,
    int quantity,
    long unitPriceCents,
    long totalCents
) {}

final class QuoteService {
    private final CatalogClient catalog;

    QuoteService(CatalogClient catalog) {
        this.catalog = Objects.requireNonNull(catalog);
    }

    QuoteResult quote(String sku, int quantity) {
        if (sku == null || !sku.matches("[A-Z0-9-]+")
                || quantity <= 0) {
            throw new IllegalArgumentException("SKU hoặc số lượng sai");
        }

        long unitPrice = catalog.loadUnitPriceCents(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException("Đơn giá không hợp lệ");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        return new QuoteResult(sku, quantity, unitPrice, total);
    }
}
~~~

The SUT is `QuoteService`, and `CatalogClient` is a **direct dependency** that can be replaced with a mock, stub, or fake. By decoupling the port from the protocol, the service does not need to know URIs, HTTP headers, JSON, or remote API timeouts.

Contracts to protect:

1. For `SKU-7`, quantity `3`, and unit price `1_250` cents, the result is `3_750` cents.
2. Invalid input must be rejected **before calling** the client.
3. If the client returns invalid price data, the service throws an error.
4. Details of how unit prices are fetched over HTTP belong in **separate adapter tests**.

If the service directly uses `HttpClient` and mixes URI construction with pricing rules, it becomes hard to isolate why a test failed: a business error or a protocol error? This is why an interface boundary makes both design and testing clearer.

## 4. Business Tests with Mockito: No HTTP Server Needed

JUnit Jupiter combines with `MockitoExtension` to create a mock for `CatalogClient`. The test calls the **real `QuoteService`** and never mocks the SUT itself:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock CatalogClient catalog;
    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog);
    }

    @Test
    void tinhDungTongTienTuDonGiaClientTraVe() {
        // Given: isolate the result from the external pricing system.
        when(catalog.loadUnitPriceCents("SKU-7"))
            .thenReturn(1_250L);

        // When: real business algorithm.
        QuoteResult actual = service.quote("SKU-7", 3);

        // Then: business outcome.
        assertEquals(
            new QuoteResult("SKU-7", 3, 1_250L, 3_750L),
            actual
        );

        // Useful when sending the exact SKU through the port is part of the contract.
        verify(catalog).loadUnitPriceCents("SKU-7");
    }

    @Test
    void soLuongSaiThiKhongHoiApiGia() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote("SKU-7", 0)
        );

        verifyNoInteractions(catalog);
    }

    @Test
    void donGiaAmThiBaoLoi() {
        when(catalog.loadUnitPriceCents("SKU-7"))
            .thenReturn(-10L);

        assertThrows(
            IllegalStateException.class,
            () -> service.quote("SKU-7", 2)
        );
    }
}
~~~

Here `when(...).thenReturn(...)` does not "fake the network." It merely sets the return value for a **Java method call**. The tests need no internet, server, TCP port, or sleep time. If `JdkCatalogClient` is deleted or the HTTP path in the adapter is broken, these three business tests **can still pass**—which is completely right for the scope they test.

### Reading Verification at the Right Level

`verify(catalog).loadUnitPriceCents("SKU-7")` means the mock received a matching call. There is no need to verify every interaction just to have more assertions. `verifyNoInteractions(catalog)` is valuable on the validation branch because **the contract mandates never querying the pricing API when input is invalid**.

If you only write `when(catalog...).thenReturn(...)` and then call `catalog.loadUnitPriceCents(...)` directly to assert that it returns `1_250L`, you are only testing the stub the test itself created; you are not testing `QuoteService`.

## 5. Real HTTP Adapter: Using JDK `HttpClient`

Now we test a **different** class: the adapter implementing `CatalogClient` with HTTP GET. To keep the example self-contained without needing a JSON library, the illustrative API has a simple contract:

- `GET /v1/prices/{sku}`
- The request includes header `Accept: text/plain`.
- `200 OK` with a body containing an integer in cents, e.g., `1250`.
- `404 Not Found` means the SKU does not exist.
- Other statuses (such as `503`) mean the pricing service is unavailable.
- A `200` body that is not a number or has a negative price is a **data contract error**.

This contract is **defined for the example** and does not represent every real-world API. Production typically uses JSON, authentication, or versioned APIs; the same mock server approach still applies.

Define the exception hierarchy for classifying errors:

~~~java
final class CatalogNotFoundException extends RuntimeException {
    CatalogNotFoundException(String sku) {
        super("Không tìm thấy SKU: " + sku);
    }
}

final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message) {
        super(message);
    }

    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class CatalogProtocolException extends RuntimeException {
    CatalogProtocolException(String message) {
        super(message);
    }

    CatalogProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Implementation using `java.net.http.HttpClient` (available since Java 11, runs well on Java 17):

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

final class JdkCatalogClient implements CatalogClient {
    private final HttpClient http;
    private final URI baseUri;

    JdkCatalogClient(HttpClient http, URI baseUri) {
        this.http = Objects.requireNonNull(http);
        this.baseUri = Objects.requireNonNull(baseUri);
    }

    @Override
    public long loadUnitPriceCents(String sku) {
        // Accepts only SKUs with uppercase letters, digits, and hyphens.
        // If other characters are needed, proper URI encoding must be designed.
        if (sku == null || !sku.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }

        URI target = baseUri.resolve("/v1/prices/" + sku);
        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(2))
            .header("Accept", "text/plain")
            .GET()
            .build();

        try {
            HttpResponse<String> response = http.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            if (response.statusCode() == 404) {
                throw new CatalogNotFoundException(sku);
            }
            if (response.statusCode() != 200) {
                throw new CatalogUnavailableException(
                    "Catalog HTTP status " + response.statusCode()
                );
            }

            final long price;
            try {
                price = Long.parseLong(response.body().trim());
            } catch (NumberFormatException parseError) {
                throw new CatalogProtocolException(
                    "Đơn giá không phải số nguyên", parseError
                );
            }
            if (price < 0) {
                throw new CatalogProtocolException(
                    "Đơn giá HTTP không được âm"
                );
            }
            return price;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new CatalogUnavailableException(
                "Lời gọi HTTP bị interrupt", interrupted
            );
        } catch (IOException ioError) {
            throw new CatalogUnavailableException(
                "Không thể gọi Catalog HTTP API", ioError
            );
        }
    }
}
~~~

Notice the **two boundaries**:

- `QuoteService` knows only `CatalogClient`. A Mockito mock of this interface suffices for testing formulas.
- Only the real `JdkCatalogClient` knows `HttpRequest`, status codes, body, and `IOException`. To test those, you must **run the adapter**, not mock the adapter.

### Example Caveats

`baseUri` is provided at the **server root**, such as `http://127.0.0.1:12345/`. `URI.resolve("/v1/prices/...")` uses an absolute path on the host, so it drops any path prefix on the base URI. If a real application configures the API under `/catalog/api/`, design path joining properly instead of copying this example verbatim.

Restricting SKUs to safe characters avoids handling spaces, slashes, or Unicode characters in the path for this example. In a real system, use a URI builder/encoder suited for **path segments**; do not concatenate arbitrary input into a URI and assume every character will be encoded properly.

In addition, `HttpRequest.timeout(...)` sets a limit per request, whereas `HttpClient.Builder.connectTimeout(...)` limits connection establishment. The two settings do not fully substitute for each other and are not an end-to-end guarantee across all network layers.

## 6. Mock HTTP Server with the JDK: Running the Adapter over Real HTTP

The JDK includes `com.sun.net.httpserver.HttpServer` in module `jdk.httpserver`. We can spin up an HTTP server **only on loopback** with an **OS-assigned ephemeral port** (`port = 0`), avoiding external network dependencies and fixed-port collisions.

The following test suite uses JUnit Jupiter and **needs no Mockito for the adapter**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JdkCatalogClientHttpTest {
    private HttpServer server;
    private URI baseUri;

    private final AtomicReference<String> seenMethod =
        new AtomicReference<>();
    private final AtomicReference<String> seenPath =
        new AtomicReference<>();
    private final AtomicReference<String> seenAccept =
        new AtomicReference<>();

    @BeforeEach
    void startFakeServer() throws IOException {
        // Bind loopback only; port 0 lets the OS pick a free port.
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0
        );

        server.createContext("/v1/prices/", exchange -> {
            try {
                String method = exchange.getRequestMethod();
                String path = exchange.getRequestURI().getRawPath();

                seenMethod.set(method);
                seenPath.set(path);
                seenAccept.set(
                    exchange.getRequestHeaders().getFirst("Accept")
                );

                int status;
                String body;
                if (!"GET".equals(method)) {
                    status = 405;
                    body = "method not allowed";
                } else if ("/v1/prices/SKU-7".equals(path)) {
                    status = 200;
                    body = "1250";
                } else if ("/v1/prices/MISSING".equals(path)) {
                    status = 404;
                    body = "not found";
                } else if ("/v1/prices/FAIL".equals(path)) {
                    status = 503;
                    body = "unavailable";
                } else if ("/v1/prices/BAD".equals(path)) {
                    status = 200;
                    body = "not-a-number";
                } else {
                    status = 404;
                    body = "unknown sku";
                }

                byte[] payload =
                    body.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8"
                );
                exchange.sendResponseHeaders(status, payload.length);
                try (OutputStream output =
                         exchange.getResponseBody()) {
                    output.write(payload);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        baseUri = URI.create(
            "http://127.0.0.1:" + server.getAddress().getPort() + "/"
        );
    }

    @AfterEach
    void stopFakeServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    private JdkCatalogClient realAdapter() {
        HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();
        return new JdkCatalogClient(http, baseUri);
    }

    @Test
    void guiGetDungPathVaDocDuocDonGia() {
        long price = realAdapter()
            .loadUnitPriceCents("SKU-7");

        assertEquals(1_250L, price);
        assertEquals("GET", seenMethod.get());
        assertEquals("/v1/prices/SKU-7", seenPath.get());
        assertEquals("text/plain", seenAccept.get());
    }

    @Test
    void http404DuocDoiThanhLoiKhongTimThay() {
        assertThrows(
            CatalogNotFoundException.class,
            () -> realAdapter().loadUnitPriceCents("MISSING")
        );

        assertEquals("/v1/prices/MISSING", seenPath.get());
    }

    @Test
    void http503DuocDoiThanhLoiUnavailable() {
        assertThrows(
            CatalogUnavailableException.class,
            () -> realAdapter().loadUnitPriceCents("FAIL")
        );

        assertEquals("/v1/prices/FAIL", seenPath.get());
    }

    @Test
    void body200KhongDungDinhDangThiBaoLoiProtocol() {
        assertThrows(
            CatalogProtocolException.class,
            () -> realAdapter().loadUnitPriceCents("BAD")
        );
    }
}
~~~

The types introduced in Sections 3 and 5 (interface, adapter, exceptions) are placed in the same package as the test in this example. In a real project, each public top-level type needs its own file; here they can all be package-private for the exercise.

**Evidence this test provides:**

1. Real `HttpClient.send(...)` dispatches an HTTP request to `127.0.0.1`.
2. The server receives the method, path, and headers built by the adapter.
3. The server returns the status/body defined by the test; the real adapter reads and processes them.
4. The test asserts how the adapter classifies `200`, `404`, `503`, and malformed bodies.
5. `@AfterEach` shuts down the server after each test, preventing port leaks or cross-test interference.

**Limitations:** this is a simulated HTTP server, not the production Catalog API. It does not confirm that the real server implements the contract properly, that production DNS/HTTPS/proxies work, or that the system's authentication mechanism is configured properly.

### If the Project Uses the Java Platform Module System

`HttpServer` belongs to JDK module `jdk.httpserver`. When running modular builds with `module-info.java`, declare `requires jdk.httpserver;` for the appropriate test scope. `HttpClient` resides in `java.net.http`. With a standard classpath on a full JDK, using these two packages generally requires no third-party HTTP server library.

## 7. Why Do HTTP Server Tests Catch Bugs That Mocking the Client Misses?

Suppose a developer accidentally changes the URL from:

~~~java
URI target = baseUri.resolve("/v1/prices/" + sku);
~~~

to:

~~~java
// Bug: wrong API path.
URI target = baseUri.resolve("/v1/product/" + sku);
~~~

The `QuoteServiceTest` tests with `@Mock CatalogClient` still pass because `JdkCatalogClient` is not executed. But the HTTP adapter test will fail: the server does not record `/v1/prices/SKU-7` and returns an unexpected response.

Similarly, HTTP server tests can catch:

- Using `POST` instead of `GET` or sending the wrong request body.
- Missing `Accept`, `Authorization`, or idempotency headers (if required by the contract).
- Attaching wrong query/path parameters or failing to encode data.
- Mistaking `404` for a retryable case, missing `503`, or mishandling `204`.
- Failing to parse the body, mixing up currency units, or ignoring content type or encoding.
- Failing to preserve the `InterruptedException` flag properly on synchronous API calls.
- Omitting HTTP timeouts or misconfiguring retry policies on the real adapter.

However, an HTTP mock server **does not automatically know what the right request is**. If a test stubs the server with the exact wrong path that the implementation uses, the test can still pass. Expected methods/paths/statuses must come from an **independent API contract**, not blindly copied from the code under test.

## 8. Should You Mock the Client Interface or Mock `HttpClient` Directly?

There are cases where you need a narrow unit test for an adapter without opening a socket. In those cases, you can inject `HttpClient` and mock it with Mockito. However, this couples the test to the JDK HTTP client API and how the adapter constructs `HttpRequest`.

Conceptual example:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.net.http.HttpClient;
import java.net.http.HttpResponse;

// Conceptual skeleton; generic BodyHandler requires appropriately typed matchers.
HttpClient http = mock(HttpClient.class);
@SuppressWarnings("unchecked")
HttpResponse<String> response = mock(HttpResponse.class);

when(response.statusCode()).thenReturn(200);
when(response.body()).thenReturn("1250");

// Still need to stub http.send(request, BodyHandler) with matching generics.
// No HTTP request is sent over a socket in this style of test.
~~~

This example is **intentionally a conceptual skeleton**, not a complete test; `HttpClient.send(...)` is a generic method with type-matched parameters and checked exceptions in its signature. When you must stub the client directly, specify appropriate `HttpRequest`/`BodyHandler<String>` matchers rather than arbitrarily using raw types.

What matters is picking the right test level:

| What You Want to Verify | Appropriate Approach |
| --- | --- |
| `QuoteService` multiplies prices correctly and rejects invalid quantities | Mock `CatalogClient` with Mockito. |
| Adapter picks the right URI/headers while avoiding sockets | Mock `HttpClient` and capture `HttpRequest`; narrow test. |
| Real client sends HTTP and handles status/body | Loopback HTTP mock server. |
| Large JSON request/response contracts, many endpoints | WireMock or MockWebServer instead of hand-written server handlers. |
| SSL/TLS, proxies, DNS, and production remote services | Appropriate integration/contract/end-to-end tests; a simple mock server is not enough. |

**Do not add all three test types by default for a scenario with only one risk.** Choose based on the failure mode you want to detect. Mocking `HttpClient` is usually an intermediate level: useful for capturing request objects or exceptions, but it does not replace protocol testing through a server.

## 9. WireMock and MockWebServer vs. Hand-Written `HttpServer`

The JDK `HttpServer` helps you understand the fundamentals with zero library dependencies, but as scenarios grow, manual handlers become verbose and harder to maintain.

| Criterion | JDK `HttpServer` | WireMock | OkHttp MockWebServer |
| --- | --- | --- | --- |
| Extra dependency for server | No, if JDK has `jdk.httpserver`. | Yes. | Yes. |
| Returning status/headers/body | Java handler. | Stubbing DSL. | `MockResponse` / version-specific response API. |
| Recording and asserting requests | Store manually in fields, `AtomicReference`, queue. | Built-in request verification/journal API. | Read recorded requests from the server. |
| Stubbing by URL/header/body | Write `if`/`switch` yourself. | Convenient. | Can use a dispatcher or response queue as needed. |
| Fault/latency simulation | Manual control, requires care. | Features depend on version/configuration. | Features depend on version/configuration. |
| Initial complexity | Light for small exercises. | Suited for many HTTP contracts. | Clean for HTTP client tests. |

**Selection rule:** if the goal is to verify many request/response shapes, pick a test server library with an appropriate DSL. If you only need to demonstrate a single GET and a `404` mapping, a small JDK server may suffice. If the project already uses WireMock/MockWebServer, do not add a second framework just because of this documentation example.

Mock server libraries can change packages, JUnit extensions, or response declaration APIs between major versions. Therefore, when implementing in a real project, consult documentation for the **exact declared version** and avoid copying imports from tutorials targeting a different version.

### Do Not Confuse Spring `MockRestServiceServer` with a TCP Server

In Spring, `MockRestServiceServer` can be bound to a suitable `RestTemplate`/`RestClient` to inspect requests and return mock responses **without opening a standalone HTTP listener**. With `WebClient` and other HTTP clients, mock response wiring may differ.

Therefore, when the actual requirement is "ensure code goes through a socket and the HTTP client network stack," verify which kind of tool you are using. Having "mock server" in the name does not guarantee a TCP exchange.

## 10. Constructing Requests and Verifying Contracts Intentionally

A good adapter test does not need to assert every technical byte, but it must protect the meaningful details of the HTTP contract.

Example of an authenticated JSON API (a different protocol from the `text/plain` example):

~~~text
POST /v2/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <test-supplied-token>
Idempotency-Key: order-17

{"orderId":"ORD-17","quantity":2}
~~~

The HTTP server test should verify the relevant parts:

- **Method and path:** `POST /v2/orders`, not a different endpoint.
- **Required headers:** proper Content-Type; token attached to the request per the auth policy.
- **Meaningful body:** order ID, quantity, and currency; for JSON, compare **JSON structure** if key order/whitespace is not part of the contract.
- **Status mapping:** `201` → created result; `400` → validation error; `401` → authentication; `409` → duplicate idempotency key; `429`/`503` → retry policy per API.
- **Retry/idempotency policy:** if the adapter retries on its own, tests must protect valid request counts and prevent replaying a non-idempotent operation when the contract forbids it.

In this lesson, `JdkCatalogClient` uses a plain-text body to avoid JSON libraries; if the real API returns JSON, keep the **real serializer/deserializer** in the adapter test and have the HTTP mock server return contract JSON. Mocking `ObjectMapper` or the serializer when the main goal is to verify HTTP/JSON mapping eliminates crucial evidence.

### Do Not Put Real Secrets into the Mock Server

Tokens, passwords, API keys, or sensitive user content should never appear in long-lived logs or request journals. Use fake credentials in tests; if the framework records requests, verify data redaction before exporting reports or CI artifacts.

## 11. Simulating Errors, Timeouts, and Retries: Different at Each Layer

### Mockito Exceptions Are Not HTTP Status Codes

In a business test, you might write:

~~~java
when(catalog.loadUnitPriceCents("SKU-7"))
    .thenThrow(new CatalogUnavailableException("Remote unavailable"));
~~~

That tests how the service handles a **Java exception**. It does not prove the adapter translates HTTP `503` or a socket timeout into that exact exception.

In the adapter test, to test `503`, the server returns `503 Service Unavailable` and the test calls the real `JdkCatalogClient`:

~~~java
assertThrows(
    CatalogUnavailableException.class,
    () -> realAdapter().loadUnitPriceCents("FAIL")
);
~~~

These two tests protect **two different contracts**: the contract between the service and the Java client, and the contract between the HTTP adapter and the remote protocol.

### Timeout Also Has Multiple Meanings

- **Connect timeout:** failed to establish a connection in time; involves client/socket/network.
- **Request/response timeout:** HTTP call did not complete within the configured time; depends on the HTTP client API.
- **Business deadline:** the entire workflow has a deadline independent of any single request.
- **Retry backoff:** the wait interval between retry attempts; not a single request's timeout.

If you only want to test the business branch "on timeout return `RETRY_REQUIRED`," mocking the client to throw a Java exception suffices. If you want to test that the **adapter actually enforces a timeout** when the server does not respond, you need a mock server capable of holding the request and controlling delay/connection closing.

**Avoid overly tight wall-clock assertions**, such as requiring a request to finish within `100–105 ms`. Scheduling, GC, CI load, and server startup time can make such tests flaky.

For retries, do not check only the final outcome: if retries matter, inspect the request count, which error codes are retryable, and **idempotency**. If the retry algorithm accepts an injectable scheduler/clock, use controllable time for deterministic tests instead of `Thread.sleep(...)`.

### Socket Errors Are Not Always Like HTTP Status Errors

HTTP `503` is **a valid response** from the server; an `IOException` caused by a connection reset or closed socket is a transport-layer failure. Tests must classify error sources accurately and handle them in the adapter. `HttpClient.send` can also throw `InterruptedException`; the sample implementation preserves the interrupt flag via `Thread.currentThread().interrupt()` before wrapping the exception.

Mocking the Java client with Mockito can throw whatever exception you specify, but it cannot faithfully reproduce TCP, TLS, or HTTP parser behavior.

## 12. Negative Tests: Do Not Call the Remote API on Invalid Input

With `QuoteService`, validating quantity before accessing the catalog is an important business contract. Mocking the Java client is the clearest way to prove **no call to the pricing port was made**:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> service.quote("SKU-7", 0)
);
verifyNoInteractions(catalog);
~~~

If you try to use an HTTP mock server to prove no request was sent, you must:

1. Let the SUT run through **all steps** before verifying.
2. Track the server's request count.
3. Ensure no asynchronous task remains that could send a request after the assertion.
4. Avoid relying on sleeping just to "see no requests."

For simple synchronous workflows, interface mock tests suffice to verify early-exit rules; checking `requestCount == 0` on an HTTP server usually adds little value. For asynchronous workflows, **the absence of an observed request at a point in time** does not by itself prove a request will not arrive later.

### `never()` vs. `verifyNoInteractions(...)`

~~~java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(catalog, never()).loadUnitPriceCents("SKU-7");
~~~

This line forbids only the exact call with `SKU-7`. If the SUT accidentally calls `loadUnitPriceCents("OTHER")`, that verification still passes. When the requirement is **do not call the catalog at all**, use `verifyNoInteractions(catalog)`; if the interface has other methods that are allowed to be called, choose an appropriately broad matcher for the forbidden method.

Avoid adding `verifyNoMoreInteractions(...)` to every test. It can lock tests to internal details if the client later adds legitimate metrics, logging, or auxiliary calls.

## 13. Suite Isolation, Reliability, and Speed

Tests using an HTTP mock server are usually faster than calling real remote services, yet slower and more environment-sensitive than pure Mockito tests. Manage fixtures carefully:

- **Bind loopback only:** use `127.0.0.1` or a controlled loopback hostname; do not open `0.0.0.0` for tests that do not need external access.
- **Use ephemeral ports:** `new InetSocketAddress("127.0.0.1", 0)` and retrieve `server.getAddress().getPort()`. Do not hardcode `8080`, as it may collide with other services.
- **Inject the base URL:** the adapter takes `URI` via constructor/test property; do not hardcode remote production endpoints in code.
- **Clean up the server:** call `stop(0)` in `@AfterEach` or the library's `close()`/lifecycle hook. If setup fails, design cleanup to be safe.
- **Keep fixtures independent:** each test should have its own responses/recorded requests, avoiding leftover request data from earlier tests.
- **Be careful with parallel runs:** shared servers and shared response queues can create race conditions. If using `PER_CLASS` or a static server, manage concurrency and state resets explicitly.
- **No internet required:** loopback tests should not depend on remote DNS, real credentials, or corporate networks.
- **Separate test groups:** run business unit tests frequently; run adapter/contract tests in an appropriate CI group, without dropping them if they guard critical risks.

If a CI environment disallows binding loopback sockets, HTTP server tests may fail due to environment restrictions rather than buggy code. In that case, you can use the HTTP client framework's in-memory interception mechanism; explicitly document its limitations compared to a socket-based HTTP exchange.

## 14. Diagnosing Common Failures

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| Business test passes even though production HTTP URL is wrong | `CatalogClient` was mocked; the adapter never ran. | Add an adapter test with an HTTP mock server and assert request path/method. |
| Mockito `verify(...)` reports not invoked | SUT uses a different client instance or did not enter the expected branch. | Inject the right mock via constructor, check inputs and stubbing. |
| HTTP adapter test returns an unexpected `404` | Wrong URL/path or mismatched server stub. | Log raw path/query and compare against the independent contract. |
| `ConnectException` / connection refused | Fake server not started, wrong host/port, or already stopped. | Start before calling the adapter, inject the right base URI, clean up after the test finishes. |
| HTTP status is right, but parsing fails | Body, encoding, or content type violates the contract. | Have the server return valid data per the real protocol; test malformed bodies separately. |
| Test for HTTP `503` mocks the Java client to throw an exception directly | The test is bypassing status mapping. | Use the real adapter + server returning `503` to protect the mapping. |
| `InvalidUseOfMatchersException` | Mockito matchers used out of context or mixed with literals. | Keep matchers inside stubbing/verification; use `eq(...)` when needed. |
| `UnnecessaryStubbingException` | Stub was unused by the SUT in that scenario. | Stub only needed branches; avoid redundant config in `@BeforeEach`. |
| Intermittent timeouts on CI | Tight delays, scheduler issues, or shared server/queue. | Use explicit synchronization, reasonable timeout margins, and isolated fixtures. |
| HTTP mock server passes, but remote production fails | Test server returns responses based on stale remote assumptions. | Contract test with the API provider and verify schema/version compatibility. |
| Mockito test accidentally calls production | SUT instantiates its own client or base URL is hardcoded. | Extract a port, inject dependencies and URL, use a safe test profile. |
| Test verifies every internal request and breaks easily | Over-constrained to ordering/headers outside the contract. | Assert only meaningful protocol elements; avoid over-verification. |

**Quick diagnostic rule:** if the failure is "wrong formula/branch," look at the business tests; if the failure is "wrong URL/status/body," look at the HTTP adapter tests; if the failure only happens against the real service, check contracts, TLS, auth, proxies, environment, and integration tests instead of piling `lenient()` onto Mockito.

## 15. Exercise: Choosing the Right Test Level for a Shipping System

A `ShippingService` takes a `ShippingRateClient` to compute shipping fees. Implementation `HttpShippingRateClient` calls:

~~~text
GET /v1/shipping/rates?destination=HCM&weightGrams=750
Accept: application/json
~~~

The server returns:

~~~json
{"currency":"VND","amount":25000}
~~~

The business rule is "total fee equals shipping fee plus packaging fee"; orders with `weightGrams <= 0` must be rejected before calling any rate service.

**Exercise A — Test the service with Mockito:**

1. Declare the `ShippingRateClient` interface with a method returning a `ShippingRate` record.
2. Stub the client to return `ShippingRate("VND", 25_000L)` for weight `750` and destination `HCM`.
3. Call the real `ShippingService` and assert the total fee including packaging per the requirement.
4. For weight `0`, use `assertThrows(...)` and `verifyNoInteractions(shippingClient)`.
5. Explain why this test cannot detect a bug where the adapter sends query parameter `weight=0.75` instead of `weightGrams=750`.

**Exercise B — Test the adapter with an HTTP mock server:**

1. Use JDK `HttpServer` or WireMock/MockWebServer available in the project.
2. Create a fake HTTP endpoint returning the JSON body above with status `200`.
3. Run the real `HttpShippingRateClient`; verify `GET`, path, query, and `Accept` header, then assert the data is parsed accurately.
4. Return `404`/`429`/`503` and check how the adapter maps errors according to the design contract.
5. If the adapter needs a token, use only a fake token and verify it is placed properly in the request; do not store real secrets in request journals.

**Exercise C — Analyze the choice:**

| Scenario | Which Approach? | Reason |
| --- | --- | --- |
| Wrong addition of packaging fee | Mockito mock `ShippingRateClient` | Error is in business logic; no HTTP needed. |
| Wrong query parameter name | HTTP mock server with real adapter | Need to observe the URI constructed by the real client. |
| JSON schema changed | HTTP adapter test + contract test | Mock server guards the client's expectations; contract test detects drift on the provider side. |
| Staging TLS certificate failure | Integration test against the corresponding environment | A loopback HTTP server does not represent staging TLS. |
| Need to ensure the rate API is not called on invalid input | Mockito negative verification | Proves the SUT stops before the client boundary. |

A good test can use just **one** approach for **one** specific question. There is no need to turn every business test into a network test just because the system has an HTTP dependency.

## 16. Checklist Before Concluding You Have "Mocked an External API"

- **Boundary:** Did you identify whether you need to isolate a Java object or test the HTTP adapter/protocol?
- **Real SUT:** Does the test run real logic instead of merely asserting values returned by a mock?
- **Mockito:** Is the mock properly injected into the service, with matchers and stubs applied to the right method?
- **HTTP adapter:** If the goal is URI/status/body, did you keep the real implementation and `HttpClient` and replace only the remote server?
- **Request:** Did you assert method, path, query/headers/body **belonging to the contract** without verifying superfluous details?
- **Response:** Did you test key statuses and bodies, including protocol and transport errors?
- **Runtime:** Does the test server bind to loopback, use an ephemeral port, and clean up?
- **Timeout:** Did you distinguish slow responses, connect timeouts, business deadlines, and retries?
- **Async:** If proving no request was sent, did you synchronize until the workflow actually finished?
- **Security:** Are you using only fake credentials and keeping sensitive data out of logs/request journals?
- **Scope accuracy:** Do you acknowledge that a mock server does not prove the remote production server honors the contract?
- **Maintainability:** Do you prioritize fast unit tests for algorithms, targeted HTTP tests for adapters, and contract/integration tests for external systems when needed?

**Remember:** **Mocking a Java client** replaces Java calls and is suited for testing **business rules** without HTTP. An **HTTP mock server** replaces the server while keeping the Java HTTP adapter running for real, making it suited for verifying **requests/responses and protocol handling**. Both are test doubles at different boundaries, and both have limitations. Choose the appropriate boundary, use JUnit assertions for outcomes and restrained Mockito verification for behaviors worth protecting, and supplement with contract/integration tests for real connectivity when needed; your unit tests will stay fast, reliable, and resilient to refactoring.
