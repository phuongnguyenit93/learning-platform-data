# Separating Concerns Across Mockito, MockMvc, and Service Virtualization

## 1. Three Tools Answering Three Different Questions

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies in Java unit tests. When an application uses Spring MVC and calls external HTTP services, a frequent question arises: **should we use Mockito, MockMvc, or WireMock for testing?**

These three tools do not replace one another:

- **Mockito** replaces collaborators with mocks/stubs/spies, controls responses, and verifies interactions of the class under test.
- **MockMvc** sends simulated requests through Spring MVC infrastructure in-process to check routing, binding, validation, responses, exception handlers, and related web components.
- **Service virtualization** tools like WireMock or MockWebServer stand up a controllable HTTP endpoint so the application's real HTTP client sends real requests there and receives controlled responses.

Picture an order-creation request flowing through:

~~~text
HTTP request
    -> OrderController
        -> PlaceOrderService
            -> CatalogPort
                -> HTTP client
                    -> External Catalog service
~~~

| Tool | Primary Question | What It Does Not Automatically Prove |
| --- | --- | --- |
| Mockito | Does the service call the right dependencies, arguments, branches, and outputs? | Real HTTP requests, accurate JSON serialization, live external server behavior |
| MockMvc | Does Spring MVC accept requests and build the right HTTP responses? | Real TCP/TLS or service logic if the service was mocked |
| WireMock/MockWebServer | How does the HTTP client send requests and handle statuses/headers/bodies? | Real business logic of the downstream service |
| Testcontainers | How does the application integrate with a real database/broker/service? | Does not replace fast, focused unit tests |

**Choose the tool by the boundary to verify.** Mockito fits application logic; MockMvc fits the Spring application's HTTP contract; WireMock fits HTTP communication with external dependencies. They can coexist in the same suite, provided each test has a clear goal.

### After This Lesson, You Can

- Distinguish Mockito unit tests, MockMvc web tests, and WireMock HTTP adapter tests.
- Instantiate a real service with mocked ports to test business logic without starting a Spring context.
- Use `@WebMvcTest` and `@MockitoBean` to verify controllers, JSON, validation, and HTTP statuses.
- Understand the differences among `standaloneSetup`, `webAppContextSetup`, and `@SpringBootTest + @AutoConfigureMockMvc`.
- Use WireMock to simulate downstream statuses, headers, bodies, and failures.
- Know when Testcontainers or integration tests against real servers are needed.
- Avoid writing oversized tests that attempt to verify controller, service, HTTP client, database, and broker all at once.

> Examples target **Java 17+, Spring Boot 3.x, Spring MVC, JUnit Jupiter, and Mockito**. `RestClient` was introduced in Spring Framework 6.1 (typically paired with Spring Boot 3.2+). `@MockitoBean` belongs to Spring Framework 6.2+; older projects may need Spring Boot's `@MockBean`. Use a WireMock version compatible with your project's dependencies.

## 2. Example Architecture: Controller, Application Service, and HTTP Adapter

We use an order-placement flow with three layers:

1. `OrderController` receives HTTP requests, validates input, and translates into a command.
2. `PlaceOrderService` executes ordering logic, querying prices through a port.
3. `CatalogHttpAdapter` implements the port using an HTTP client to call an external catalog.

~~~mermaid
flowchart LR
    Client["HTTP client"] --> MVC["Spring MVC / OrderController"]
    MVC --> App["PlaceOrderService"]
    App --> Port["CatalogPort"]
    Port --> Adapter["CatalogHttpAdapter"]
    Adapter --> HTTP["RestClient"]
    HTTP --> External["Catalog service"]
~~~

`PlaceOrderService` depends on the **`CatalogPort` interface**, not HTTP details. Therefore:

- Service unit tests replace `CatalogPort` with a Mockito mock.
- MVC tests replace `PlaceOrderService` with a mock to focus on the HTTP contract.
- Adapter tests keep the real `CatalogHttpAdapter` and HTTP client, pointing requests to WireMock.
- Broader integration tests can run Spring contexts, databases, or real services when needed.

There is no need to create an interface for every class. Introduce a port only where a dependency boundary needs replacement or control.

## 3. Domain and Ports: Real Data, Behavioral Dependencies

The records below represent real data:

~~~java
package example.orders;

record CreateOrderRequest(String sku, int quantity) {}
record PlaceOrderCommand(String sku, int quantity) {}
record CatalogPrice(String sku, long unitPriceCents) {}

record OrderResult(
    String orderId,
    String sku,
    int quantity,
    long totalCents
) {}
~~~

Catalog port and ID generator:

~~~java
package example.orders;

interface CatalogPort {
    CatalogPrice findPrice(String sku);
}

interface OrderIdGenerator {
    String nextId();
}
~~~

Records provide value-based equality, making fixtures and assertions straightforward. `CatalogPort` and `OrderIdGenerator` are behavioral dependencies: they fetch data from an external source or generate IDs. These are appropriate candidates for Mockito mocks in service unit tests.

## 4. Real Service: Business Logic Without Spring MVC

~~~java
package example.orders;

final class ProductUnavailableException extends RuntimeException {
    ProductUnavailableException(String sku) {
        super("Product unavailable: " + sku);
    }
}

final class PlaceOrderService {
    private final CatalogPort catalog;
    private final OrderIdGenerator ids;

    PlaceOrderService(CatalogPort catalog, OrderIdGenerator ids) {
        this.catalog = catalog;
        this.ids = ids;
    }

    OrderResult place(PlaceOrderCommand command) {
        if (command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        CatalogPrice price = catalog.findPrice(command.sku());
        if (price == null) {
            throw new ProductUnavailableException(command.sku());
        }

        long total = Math.multiplyExact(
            price.unitPriceCents(), command.quantity()
        );

        return new OrderResult(
            ids.nextId(),
            command.sku(),
            command.quantity(),
            total
        );
    }
}
~~~

The service knows nothing about HTTP statuses, JSON, headers, URLs, or MockMvc. It processes commands and calls ports. Separating concerns this way lets unit tests focus on logic without booting Spring.

Example assumption: `CatalogPort` returns `null` when a product is absent to illustrate the error branch. In production code, pick a consistent contract such as `Optional<CatalogPrice>` or a dedicated exception and apply it uniformly.

## 5. Service Unit Test: Mock Ports, Never Mock the Service

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock CatalogPort catalog;
    @Mock OrderIdGenerator ids;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(catalog, ids);
    }

    @Test
    void calculatesOrderTotalUsingCatalogPrice() {
        when(catalog.findPrice("SKU-BOOK"))
            .thenReturn(new CatalogPrice("SKU-BOOK", 1_250L));
        when(ids.nextId()).thenReturn("ORD-101");

        OrderResult actual = service.place(
            new PlaceOrderCommand("SKU-BOOK", 3)
        );

        assertEquals(
            new OrderResult("ORD-101", "SKU-BOOK", 3, 3_750L),
            actual
        );
        verify(catalog).findPrice("SKU-BOOK");
        verify(ids).nextId();
    }

    @Test
    void rejectsInvalidCommandBeforeCallingDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(new PlaceOrderCommand("SKU-BOOK", 0))
        );

        verifyNoInteractions(catalog, ids);
    }

    @Test
    void rejectsMissingProduct() {
        when(catalog.findPrice("SKU-MISSING")).thenReturn(null);

        assertThrows(
            ProductUnavailableException.class,
            () -> service.place(
                new PlaceOrderCommand("SKU-MISSING", 1)
            )
        );

        verify(catalog).findPrice("SKU-MISSING");
        verifyNoInteractions(ids);
    }
}
~~~

This is a pure unit test:

- `PlaceOrderService` is the **real object**.
- `CatalogPort` and `OrderIdGenerator` are mocks.
- `CatalogPrice`, `PlaceOrderCommand`, and `OrderResult` are real records.
- No Spring context, MVC dispatcher, HTTP server, or database is involved.
- Tests verify multiplication and business decisions while confirming ports are called properly.

Do not verify every helper or internal detail merely because Mockito can observe them.

## 6. Controller and HTTP Contract

The controller receives JSON, enforces validation, and translates requests into commands. Using Bean Validation:

~~~java
package example.orders;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

record CreateOrderHttpRequest(
    @NotBlank String sku,
    @Positive int quantity
) {}

record OrderHttpResponse(
    String orderId,
    String sku,
    int quantity,
    long totalCents
) {}
~~~

Controller:

~~~java
package example.orders;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderService service;

    OrderController(PlaceOrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderHttpResponse> create(
        @Valid @RequestBody CreateOrderHttpRequest request
    ) {
        OrderResult result = service.place(
            new PlaceOrderCommand(request.sku(), request.quantity())
        );

        OrderHttpResponse response = new OrderHttpResponse(
            result.orderId(),
            result.sku(),
            result.quantity(),
            result.totalCents()
        );

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(response);
    }
}
~~~

In this example, the controller owns HTTP mapping:

- `POST /orders` is the route.
- JSON body is deserialized into the request record.
- `@Valid` triggers validation.
- Valid requests are mapped to commands.
- Service results are mapped to response DTOs.
- Success returns HTTP `201 Created`.

The controller does not calculate totals; that is service logic. MVC tests can replace the service with a mock to focus on verifying the HTTP contract.

## 7. What Does `MockMvc` Verify?

`MockMvc` is a Spring Test framework allowing you to dispatch requests through Spring MVC infrastructure without opening a real HTTP server on a TCP port. It executes requests through `DispatcherServlet` and MVC components configured in the matching test context.

Appropriate targets:

- Routes, HTTP methods, and path variables.
- Deserializing JSON bodies, binding query/path parameters.
- Bean Validation and `400 Bad Request` responses.
- Status codes, response headers, and JSON payloads.
- Controller advice and exception mapping.
- Filters/interceptors if loaded in test configuration.
- Controller invoking the right application service with converted commands.

**`MockMvc` does not automatically test** outbound HTTP clients, TLS, sockets, reverse proxies, network latency, or real downstream service behavior. If the service is mocked in an MVC slice, internal service logic does not run either.

### Ways to Create `MockMvc`

- `MockMvcBuilders.standaloneSetup(controller)`: builds minimal MVC infrastructure around a manually created controller; converters, advice, validators, or interceptors must be registered explicitly if needed.
- `MockMvcBuilders.webAppContextSetup(context)`: uses a `WebApplicationContext` to pull in configured MVC infrastructure.
- `@WebMvcTest`: Spring Boot test slice, typically convenient for loading controllers and related MVC components.
- `@SpringBootTest` combined with `@AutoConfigureMockMvc`: loads a broader application context and provides `MockMvc`.

## 8. MVC Slice Test: `@WebMvcTest` + `@MockitoBean`

With Spring Framework 6.2+ (commonly paired with Spring Boot 3.4+), `@MockitoBean` can replace the service bean with a Mockito mock in the test context.

~~~java
package example.orders;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired MockMvc mockMvc;

    @MockitoBean PlaceOrderService service;

    @Test
    void createsOrderAndReturns201() throws Exception {
        when(service.place(any(PlaceOrderCommand.class)))
            .thenReturn(new OrderResult(
                "ORD-101", "SKU-BOOK", 3, 3_750L
            ));

        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "sku": "SKU-BOOK",
                      "quantity": 3
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ))
            .andExpect(jsonPath("$.orderId").value("ORD-101"))
            .andExpect(jsonPath("$.sku").value("SKU-BOOK"))
            .andExpect(jsonPath("$.quantity").value(3))
            .andExpect(jsonPath("$.totalCents").value(3750));

        verify(service).place(argThat(command ->
            command != null
                && command.sku().equals("SKU-BOOK")
                && command.quantity() == 3
        ));
    }

    @Test
    void invalidQuantityReturns400WithoutCallingService()
            throws Exception {
        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "sku": "SKU-BOOK",
                      "quantity": 0
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }
}
~~~

The first test checks the HTTP response and the command the controller sends to the service. Because the service is a mock, it does no real pricing math; the expected `3_750` is the test-configured response. Pricing logic is verified separately in `PlaceOrderServiceTest`.

The second test confirms validation halts the request before calling the service. For `@Valid` to run, the project needs a Bean Validation dependency, typically `spring-boot-starter-validation`.

### `@MockitoBean` vs. `@MockBean` by Version

- `@MockitoBean` belongs to Spring Framework 6.2+, package `org.springframework.test.context.bean.override.mockito.MockitoBean`.
- Older Spring Boot projects typically use `@MockBean` from `org.springframework.boot.test.mock.mockito.MockBean`.
- `@MockBean` was marked deprecated starting in Spring Boot 3.4 in favor of Spring Framework's bean override mechanism. Use the annotation compatible with your project's version.

`@MockitoBean` replaces beans inside a Spring test context; it is not the same as an `@Mock` field initialized by `MockitoExtension` in pure unit tests. Both create Mockito mocks, yet they are managed by different lifecycles.

## 9. `MockMvc` `standaloneSetup` and `webAppContextSetup`

If you do not want a Spring Boot test slice, a controller can be wired directly:

~~~java
@Test
void standaloneControllerReturnsCreated() throws Exception {
    PlaceOrderService service = mock(PlaceOrderService.class);
    when(service.place(new PlaceOrderCommand("SKU-BOOK", 2)))
        .thenReturn(new OrderResult(
            "ORD-1", "SKU-BOOK", 2, 2_500L
        ));

    OrderController controller = new OrderController(service);

    MockMvc mvc = MockMvcBuilders
        .standaloneSetup(controller)
        .build();

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"SKU-BOOK","quantity":2}
                """))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.orderId").value("ORD-1"));
}
~~~

This snippet requires imports for `MockMvcBuilders`, `MediaType`, `MockMvcRequestBuilders`, `MockMvcResultMatchers`, and Mockito. It illustrates testing a controller without loading an entire application context.

| Setup Method | When to Use | Considerations |
| --- | --- | --- |
| `standaloneSetup` | Testing one controller with minimal setup | Must manually register any MVC components to check |
| `webAppContextSetup` | Want MVC config from a Spring context | Requires building the context |
| `@WebMvcTest` | Want a controller slice test with MVC auto-configuration | Dependencies outside the slice normally need mocks/overrides |
| `@SpringBootTest + @AutoConfigureMockMvc` | Want broader application testing inside a context | Slower, loads more beans, still opens no TCP server |

Never pick `standaloneSetup` and conclude you tested full production MVC if the test omitted registering those components.

## 10. `@SpringBootTest` + `MockMvc` Differs from `@WebMvcTest`

`@WebMvcTest` loads a slice focused on MVC. `@SpringBootTest` typically loads a broader application context, and `@AutoConfigureMockMvc` supplies `MockMvc` inside that context.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApplicationMvcIntegrationTest {
    @Autowired MockMvc mockMvc;

    // Can use real service, repository, and loaded configuration beans.
}
~~~

With a full context, the test can verify controller → service → repository wiring if dependencies are configured. However, if `CatalogPort` is replaced with `@MockitoBean`, the catalog boundary remains mocked. **A full context does not mean every dependency is real.**

`MockMvc` still handles requests inside the test process; it does not open an HTTP port like `@SpringBootTest(webEnvironment = RANDOM_PORT)`. When you want to test the embedded server and real HTTP clients calling the app, choose a random port and an appropriate HTTP client.

## 11. Service Virtualization: When You Need to Test Real HTTP Clients

Suppose `CatalogHttpAdapter` uses Spring `RestClient` to call the catalog. Service unit tests with Mockito only check `CatalogPort`; they do not verify that the adapter constructs the right URL, HTTP method, headers, or JSON requests/responses.

WireMock spins up a simulated HTTP server. The application still uses its real HTTP client to send requests to the WireMock endpoint. The test can control responses:

- HTTP `200` with price JSON.
- HTTP `404` when SKU does not exist.
- HTTP `503` when the service is temporarily unavailable.
- Slow responses, special headers, or malformed bodies.
- Verifying the HTTP method, path, query, headers, and body the client actually sent.

MockWebServer can also be used to test HTTP clients; choice depends on stack and preference. Service virtualization simulates the **protocol at the boundary**, without executing real downstream business logic.

| Mockito Mock | WireMock Server |
| --- | --- |
| Invoked as a Java object inside the JVM | Invoked over HTTP |
| Verifies Java methods and arguments | Verifies HTTP method/path/headers/body |
| Stubs return objects or thrown exceptions | Stubs status/headers/body/delay |
| Does not check HTTP serialization | Checks JSON and HTTP exchanges |
| Fast, suited for unit tests | Suited for adapter/contract tests |
| Proves no network request occurred | Real client sends HTTP requests to fake server |

## 12. HTTP Adapter: Keeping HTTP Details Out of the Service

Port:

~~~java
interface CatalogPort {
    CatalogPrice findPrice(String sku);
}
~~~

Adapter implementing the port via `RestClient`:

~~~java
package example.orders;

import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

final class CatalogHttpAdapter implements CatalogPort {
    private final RestClient client;

    CatalogHttpAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public CatalogPrice findPrice(String sku) {
        try {
            CatalogPrice price = client.get()
                .uri("/catalog/{sku}", sku)
                .retrieve()
                .body(CatalogPrice.class);

            if (price == null) {
                throw new CatalogUnavailableException(
                    "Catalog returned an empty body"
                );
            }
            return price;
        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 404) {
                throw new ProductUnavailableException(sku);
            }
            throw new CatalogUnavailableException(
                "Catalog request failed", ex
            );
        }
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
~~~

The adapter maps 404 to the domain exception `ProductUnavailableException`, and other `RestClientResponseException` statuses to `CatalogUnavailableException`. Connection errors lacking an HTTP response can raise different exception types; if uniform mapping is needed, add handling matching the application contract.

To avoid hitting a real network, tests build a real `RestClient` pointed at WireMock's base URL.

## 13. WireMock Test: Real Requests, Controlled Responses

Example using WireMock 3 and JUnit Jupiter. The project needs a WireMock test dependency compatible with its build/versions; common Java packages still use `com.github.tomakehurst.wiremock`.

~~~java
package example.orders;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.junit.jupiter.api.Assertions.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class CatalogHttpAdapterTest {
    private WireMockServer server;
    private CatalogHttpAdapter adapter;

    @BeforeEach
    void setUp() {
        server = new WireMockServer(wireMockConfig().dynamicPort());
        server.start();

        RestClient client = RestClient.builder()
            .baseUrl(server.baseUrl())
            .build();

        adapter = new CatalogHttpAdapter(client);
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.stop();
        }
    }

    @Test
    void sendsGetRequestAndMapsJsonResponse() {
        server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "sku": "SKU-BOOK",
                      "unitPriceCents": 1250
                    }
                    """)));

        CatalogPrice actual = adapter.findPrice("SKU-BOOK");

        assertEquals(
            new CatalogPrice("SKU-BOOK", 1_250L),
            actual
        );

        server.verify(1,
            getRequestedFor(urlPathEqualTo("/catalog/SKU-BOOK"))
        );
    }

    @Test
    void mapsHttp404ToProductUnavailable() {
        server.stubFor(get(urlPathEqualTo("/catalog/MISSING"))
            .willReturn(aResponse().withStatus(404)));

        assertThrows(
            ProductUnavailableException.class,
            () -> adapter.findPrice("MISSING")
        );
    }

    @Test
    void mapsHttp503ToCatalogUnavailable() {
        server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
            .willReturn(aResponse().withStatus(503)));

        assertThrows(
            CatalogUnavailableException.class,
            () -> adapter.findPrice("SKU-BOOK")
        );
    }
}
~~~

This is an **adapter test**, not a pure Mockito unit test:

- `CatalogHttpAdapter` is the real object.
- `RestClient` is the real HTTP client.
- WireMock is the simulated HTTP server.
- The test verifies the request reached the endpoint and the JSON response deserialized into the record.
- The 404/503 tests verify the adapter's error mapping.

Because each test class uses an instance server field under default `PER_METHOD` lifecycle, the server is created and stopped separately for every test. If switching to `PER_CLASS` or enabling parallel execution, evaluate server lifecycle and ports; avoid sharing server state/stubs across tests without explicit cleanup.

### Headers and Query Parameters

If the client must send tokens or query parameters, WireMock can check them:

~~~java
server.verify(getRequestedFor(urlPathEqualTo("/catalog/SKU-BOOK"))
    .withHeader("X-Client-Version", equalTo("test"))
    .withQueryParam("region", equalTo("VN")));
~~~

To check JSON bodies, use WireMock's matching JSON matchers. Verify fields belonging to the HTTP contract rather than insignificant whitespace or formatting.

## 14. Simulating Errors, Timeouts, and Abnormal Responses

WireMock can return deterministic errors:

~~~java
server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Retry-After", "2")
        .withBody("temporarily unavailable")));
~~~

It can simulate latency:

~~~java
server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
    .willReturn(aResponse()
        .withStatus(200)
        .withFixedDelay(500)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"sku":"SKU-BOOK","unitPriceCents":1250}
            """)));
~~~

Use delays just long enough to trigger the HTTP client's configured timeout/retry. Avoid excessive durations or random delays; tests should have bounded overall timeouts and clean up servers.

Useful scenarios:

- 404: mapped to not found.
- 429: rate limit, if the client has retry/backoff rules.
- 500/503: downstream failure.
- Connection reset or malformed response: checking transport/deserialization errors.
- Slow response: checking timeouts.
- Missing headers or wrong content type: checking protocol contracts.

**A single 503 stub does not prove retries work.** If the client has a retry policy, tests must verify request counts and retry rules under controlled timing. If retry logic is complex, consider dedicated tests for the policy itself.

## 15. Combining `MockMvc` with WireMock in Broader Integration Tests

You can write a Spring MVC integration test using:

- `MockMvc` sending requests into the controller.
- Real service and HTTP adapter inside the application context.
- WireMock simulating the external catalog.

~~~mermaid
flowchart LR
    T["JUnit"] --> MVC["MockMvc"]
    MVC --> C["Real OrderController"]
    C --> S["Real PlaceOrderService"]
    S --> A["Real CatalogHttpAdapter"]
    A --> R["Real RestClient"]
    R --> W["WireMock server"]
    W --> R
    R --> A
    A --> S
    S --> C
    C --> T
~~~

This style of test checks multiple layers at once and runs slower. Use it only when you need to prove MVC → service → HTTP adapter integration. There is no need to repeat every error branch across every layer; dedicated unit tests and adapter tests still hold value.

In Spring Boot, you can use `@SpringBootTest` + `@AutoConfigureMockMvc` and override the base URL property to point to WireMock. Ensure WireMock starts **before** the Spring context instantiates the `RestClient`/adapter beans. You can manage the server on the test class lifecycle and register its URL via `@DynamicPropertySource`; when a server is shared across a class, reset stubs and request history between test methods.

When a full context is unnecessary, the MVC slice test in Section 8 and adapter test in Section 13 are usually easier to diagnose.

## 16. `@WebMvcTest` Is Not a Full Application Test

A common mistake is seeing `@WebMvcTest` green and concluding the service, database, and downstream HTTP all work.

`@WebMvcTest(OrderController.class)` intentionally loads an MVC slice; service dependencies are typically replaced with mocks. Therefore, the test proves:

- JSON requests bind properly.
- Validation runs.
- Controller invokes the service with the right command.
- Response status/body match expectations.

Yet it **does not prove**:

- `PlaceOrderService` computes totals accurately.
- `CatalogHttpAdapter` calls the right URL.
- The downstream catalog returns expected responses.
- The database commits cleanly.
- Emails/brokers receive events.

Each item belongs to a different boundary and needs an appropriate test. That is why suites use multiple layers rather than one giant MVC test.

## 17. How Does Testcontainers Differ from WireMock?

WireMock **simulates HTTP services**. Testcontainers typically runs **real dependencies** inside containers, such as PostgreSQL, Redis, or Kafka.

| Tool | What It Tests | Behavior |
| --- | --- | --- |
| Mockito | Java collaborators | Replaced with in-JVM mocks |
| MockMvc | Spring MVC stack | Dispatches requests in-process |
| WireMock | HTTP downstream contracts | Fake server returning controllable responses |
| MockWebServer | HTTP client requests/responses | Fake server, handy for certain HTTP clients |
| Testcontainers | Real databases, brokers, or services | Runs real dependencies in containers |
| `@SpringBootTest(RANDOM_PORT)` | Application over real HTTP | Starts embedded server and calls port with a client |

If you want to verify SQL, transactions, constraints, migrations, or locking, WireMock does not replace a database; use a real database or Testcontainers. If you want to verify client JSON requests and how the adapter handles 503s, there is no need to start production catalog services; WireMock fits better.

## 18. Boundary-Based Test Selection Workflow

Before writing a test, identify the question:

1. **Is service logic right?** Use the real service, mocking ports with Mockito.
2. **Is the Spring HTTP endpoint right?** Use `MockMvc`, typically with `@WebMvcTest`.
3. **Does the HTTP client call downstream properly?** Use the real adapter and WireMock/MockWebServer.
4. **Is multi-layer Spring wiring right?** Use `@SpringBootTest`; pick `MockMvc` or `RANDOM_PORT` based on boundary.
5. **Do real databases/brokers work?** Integration tests with Testcontainers or a matching environment.

| Goal | Real Classes | Test Double / Tool |
| --- | --- | --- |
| Compute order total | `PlaceOrderService` | Mockito mocks for `CatalogPort`, `OrderIdGenerator` |
| Verify `POST /orders` returns 201 | `OrderController`, MVC infrastructure | `MockMvc` + mock service |
| Validation returns 400 | Controller + validation | `MockMvc`; verify service is never called |
| Downstream JSON serialization/deserialization | `CatalogHttpAdapter`, `RestClient` | WireMock responses/requests |
| Adapter 404/503 mapping | Real adapter | WireMock stubbed statuses |
| Controller → service → adapter wiring | Spring context and selected beans | `@SpringBootTest`, WireMock if HTTP occurs |
| Real SQL/transactions | Repository/DB adapter | Real DB / Testcontainers |
| Application TCP server | Embedded server | `RANDOM_PORT` + HTTP client |

## 19. Anti-Patterns When Mixing Mockito, `MockMvc`, and WireMock

| Anti-Pattern | Problem | Fix |
| --- | --- | --- |
| Mocking `OrderController` while using `MockMvc` to test the controller | Real controller logic never runs | Keep controller real; mock service dependencies |
| Using `@WebMvcTest` and expecting the real service to be tested | MVC slice may have mocked the service | Unit test the service separately |
| Mocking `CatalogHttpAdapter` in an adapter test | Sends no real HTTP requests | Use real adapter and `RestClient`, pointed at WireMock |
| Using WireMock to test order total multiplication | Sends tests over HTTP unnecessarily | Unit test the service with Mockito |
| Using Mockito to verify `RestClient`'s fluent method chain | Couples to client API details without proving real HTTP | Write adapter tests with WireMock |
| Using WireMock and concluding real downstream logic works | WireMock only returns pre-stubbed responses | Run contract/integration tests with downstream when needed |
| Using `@SpringBootTest` for every small test | Slow and harder to diagnose | Use unit tests and targeted MVC slices |
| Using `@WebMvcTest` and concluding DB commits work | DB may not be loaded or is mocked | Write persistence integration tests |
| Disabling filters just to make tests green | Can mask broken security behavior | Disable filters only when intentionally out of scope; keep dedicated security tests |
| Sharing WireMock server/stubs without cleanup | Tests see requests/stubs from prior scenarios | Per-test servers or explicit reset |
| Overly broad matchers in Mockito | Lets wrong business arguments slip through | Verify meaningful values/DTOs |
| Verifying every internal method on the adapter | Locks tests to implementation | Inspect real HTTP requests and mapping outputs |

## 20. Troubleshooting Common Failures

### `MockMvc` Returns 404

- Check request path and HTTP method.
- Confirm the controller is included in the `@WebMvcTest` slice.
- If using `standaloneSetup`, check that the controller was registered.
- Check context path or servlet mapping if configured by the application.

### `MockMvc` Returns 400 Before the Service Is Called

- Check JSON fields, types, and Bean Validation annotations.
- Verify the validation dependency is present.
- Inspect the response body to distinguish deserialization errors from constraint violations.
- `verifyNoInteractions(service)` can confirm the controller stopped before reaching the application service.

### `@MockitoBean` Is Not Recognized

- Check whether Spring Framework is version 6.2+.
- On older Spring Boot, use compatible `@MockBean`.
- Verify the exact import package; same-named annotations from other libraries will not replace beans in the test context.

### WireMock Receives No Requests

- Check that the adapter's base URL points to `server.baseUrl()`.
- Verify `server.start()` ran before calling the adapter.
- Check path, method, encoding, and query parameters.
- Ensure production URLs from application properties are not used accidentally.

### WireMock Returns Unexpected 404

- Does the stubbed path match?
- Does the URL have a different prefix/base path or encoding?
- Did the request use GET vs. POST?
- Did another test reset stubs on a shared server?

### Test Passes Yet Proves Nothing Needed

- Mockito unit tests only prove interactions with mocks.
- MVC slices only prove the loaded MVC layer.
- WireMock only proves HTTP exchanges against a fake server.
- Testcontainers proves integration with the launched container dependency.
- Pick the right test layer and do not extrapolate conclusions past the boundaries actually executed.

## 21. Practice Exercises

**Exercise A — Choose the Tool:** For the goals "compute order total," "`POST /orders` returns 201," "HTTP client sends the right query parameter," and "repository runs SQL migrations," choose Mockito, MockMvc, WireMock, or Testcontainers and explain why.

**Exercise B — Service Unit Test:** Use Mockito to mock `CatalogPort` and `OrderIdGenerator`; keep `CatalogPrice`, `PlaceOrderCommand`, and `OrderResult` as real records. Assert the total and verify the SKU.

**Exercise C — MVC Slice:** Write `@WebMvcTest(OrderController.class)`, inject `MockMvc`, and replace `PlaceOrderService` with `@MockitoBean`. Send valid JSON, assert 201 and response JSON. Why doesn't this test prove service arithmetic?

**Exercise D — Validation:** Send `quantity` = 0. Assert 400 and `verifyNoInteractions(service)`. Which dependency is needed for Bean Validation to work?

**Exercise E — Spring Versions:** An older Spring Boot project lacks `@MockitoBean`. Which annotation should be chosen, and what versions/packages should be checked before copying examples?

**Exercise F — Adapter Test:** Use a WireMock server on a dynamic port with a real `RestClient`. Stub product price JSON, call `CatalogHttpAdapter.findPrice`, and assert the record. What makes this test different from mocking `CatalogPort` with Mockito?

**Exercise G — Downstream Errors:** Stub 404 and 503. Identify the exception the adapter must throw per mapping. Why doesn't WireMock prove the real catalog service handles SKUs properly?

**Exercise H — Timeouts:** Use WireMock delay to trigger a client timeout. Propose how to bound test duration and avoid slow or flaky tests.

**Exercise I — Full Context:** Use `@SpringBootTest` + `@AutoConfigureMockMvc`. If `CatalogPort` remains mocked, what can the test conclude about the catalog HTTP adapter? Why not?

**Exercise J — Security Checks:** A test disables filters to avoid 401. When is that reasonable, and what test is needed to protect the real security chain?

**Exercise K — Oversized Test:** One test starts full Spring, mocks the controller, mocks the repository, stubs an HTTP server, and asserts 30 interactions. Split it into a service unit test, MVC slice, adapter test, and integration test.

**Exercise L — Contracts:** Downstream renames JSON field `unitPriceCents` to `price`. What can a WireMock adapter test detect? When is a contract test coordinated with the provider needed?

### Answer Hints

| Exercise | Key Point |
| --- | --- |
| A | Service logic: Mockito; HTTP controller: MockMvc; HTTP client: WireMock; DB migrations: Testcontainers |
| B | Real service, mocked ports, real records and arithmetic |
| C | MVC runs for real while service is mocked; verifies HTTP mapping only |
| D | `spring-boot-starter-validation`; validation runs before calling service |
| E | `@MockBean` in older Spring Boot; verify version/imports, `@MockitoBean` needs Spring Framework 6.2+ |
| F | Real HTTP requests to WireMock; JSON responses deserialized via `RestClient` |
| G | 404 → `ProductUnavailable`; 503 → `CatalogUnavailable` per adapter; WireMock does not run the provider |
| H | Finite client timeouts, bounded awaits, and server cleanup |
| I | Does not test the real adapter if the port was replaced with a mock |
| J | Disable filters only when security is out of test scope; add dedicated filter/authorization tests |
| K | Split by boundary and goal, reducing redundant fixture setup |
| L | Adapter test detects broken response mapping; contract tests/provider verification check bilateral agreement |

## 22. Pre-Tool-Selection Checklist

- [ ] I wrote down the **specific test question** before picking a tool.
- [ ] Service logic is tested with the real service and mocks only at isolated ports.
- [ ] I do not mock the very class under test.
- [ ] MVC tests keep the controller real and mock only service dependencies when appropriate.
- [ ] I understand `@WebMvcTest` is a test slice, not the full application.
- [ ] I know `MockMvc` dispatches in-process and opens no real TCP server.
- [ ] I verify validation, status codes, response bodies, and exception mappings per the HTTP contract.
- [ ] I use `@MockitoBean` or `@MockBean` appropriate for the Spring version.
- [ ] HTTP adapter tests keep the real client/adapter and point base URLs to WireMock/MockWebServer.
- [ ] WireMock tests verify required methods, paths, headers/bodies, and response mappings.
- [ ] I do not conclude real downstream production logic works solely from mocked responses.
- [ ] I use Testcontainers or real dependencies when SQL, transactions, or brokers must be verified.
- [ ] Simulated servers, ports, and resources start and stop cleanly per lifecycle.
- [ ] Tests do not accidentally share stubs or request history.
- [ ] Avoid using `@SpringBootTest` for every small piece of logic when unit/slice tests suffice.
- [ ] Never disable security/filters just to turn tests green without tests protecting real configuration.
- [ ] Each test checks the right boundary without repeating the entire pipeline at every layer.
- [ ] Matchers and assertions are strict enough to catch business regressions without locking implementation details.

### References

- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Framework — `@MockitoBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [WireMock — Documentation](https://wiremock.org/docs/)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)
- [Mockito — API and verification](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)

---

**Key takeaway:** **Mockito verifies service behavior through collaborators; MockMvc verifies Spring MVC's HTTP contract; WireMock verifies HTTP exchanges with external dependencies.** Let each test focus on its exact boundary. An MVC slice does not replace service unit tests, a mocked port does not test HTTP serialization, and a WireMock server does not prove real downstream logic. When broader wiring, real databases, or live servers need checking, add appropriate integration tests.
