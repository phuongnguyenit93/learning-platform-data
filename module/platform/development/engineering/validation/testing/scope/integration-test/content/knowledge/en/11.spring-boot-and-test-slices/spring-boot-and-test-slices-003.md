# `@WebMvcTest` and the Scope of Web-Layer Testing

## 1. Why use a web slice when learning integration testing?

In a Spring Boot application, an HTTP request passes through multiple layers: web server/Servlet filters, Spring MVC, controller, application service, repository, database, and sometimes Kafka or external services. A test does not necessarily have to start the **entire system** to check each type of defect.

For instance, `POST /orders` might return the wrong HTTP status, fail to read a JSON field, ignore `@Valid`, or convert an exception into `500` instead of `409`. These defects belong to the **web-layer contract**. Running PostgreSQL, Kafka, and every background worker just to check every comma in JSON would make the test suite slow, hard to diagnose, and overly resource-dependent.

Spring Boot's `@WebMvcTest` is a **test slice** tool focused on Spring MVC. It initializes a partial application context serving controllers, binding, validation, serialization, exception handling, and relevant web components, rather than loading all application services and repositories like a typical `@SpringBootTest`.

This lesson belongs to the **Spring Boot and Test Slices** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, focusing on building integration test suites that verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs. In that picture, a web slice is **a clearly bounded verification layer**, complementing rather than replacing cross-layer integration tests.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain which parts of Spring MVC `@WebMvcTest` loads and which parts are **not loaded by default**.
2. Write JUnit tests using `MockMvc` to verify HTTP status, headers, request mapping, JSON, Bean Validation, and exception handlers.
3. Intentionally replace services with `@MockitoBean`, distinguishing plain Mockito `@Mock` from mocks inside the Spring context.
4. Handle security/CSRF when a web slice includes Spring Security without accidentally disabling filters.
5. Decide when to use `@WebMvcTest`, `@SpringBootTest` + `MockMvc`, `@SpringBootTest(RANDOM_PORT)`, or `@DataJpaTest`.
6. Recognize that a passing web slice test **does not yet prove** that transactions, SQL, Kafka, or outbound HTTP dependencies work for real.

## 2. What does `@WebMvcTest` actually verify?

`@WebMvcTest` is an annotation in `org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest`. When used with a specific controller:

~~~java
@WebMvcTest(controllers = OrderController.class)
class OrderControllerWebTest {
    @Autowired MockMvc mvc;
}
~~~

Spring Boot creates a context serving the selected MVC slice, configures `MockMvc`, and applies relevant auto-configurations. Normally it does not component-scan arbitrary application `@Service`, `@Repository`, or `@Component` beans as a full application context does.

| Part verified | Usually in web slice? | Meaning and limitations |
| --- | --- | --- |
| Specified controller | **Yes** | Runs real controller methods, mappings, and controller logic |
| `RequestMappingHandlerMapping`, argument resolution | **Yes** | Verifies URL, HTTP method, path variables, query/body mapping |
| HTTP message conversion (e.g., Jackson) | **Yes** when matching dependencies/config are present | JSON deserialization/serialization, response body |
| Bean Validation | **Yes** when validator/provider and annotations are configured | Checks `@Valid`, `@NotBlank`, `@Min` at the web boundary |
| `@ControllerAdvice` / `@RestControllerAdvice` | May be included via scan/import rules | Verifies mapping exceptions to HTTP responses |
| MVC filters, converters, interceptors, `WebMvcConfigurer` | Appropriate web types may be loaded | Must verify exact configuration and actual test scope |
| Spring Security filters | Usually auto-configured if Spring Security is present | Can return `401`/`403` before reaching the controller |
| Application service | **Not by default** | Must provide a mock/fake or import intentionally when justified |
| JPA repository, database, real transactions | **Not by default** | Does not prove SQL, JPA mapping, commit, or rollback |
| Kafka producer/consumer | **Not by default** | Does not prove broker, serializer, topic, or offset |
| HTTP server listening on a TCP port | **No** with plain `MockMvc` | Tests MVC in-process; does not prove TLS, proxy, or sockets |

**“May be loaded” does not mean every MVC bean in the application is always present.** Component scanning, bean types, test annotations, imports, and Spring Boot version affect what enters the context. If the behavior under test depends on a specific `@ControllerAdvice`, `SecurityFilterChain`, Jackson customizer, or filter, verify it is genuinely present; do not guess based solely on the annotation name.

### MockMvc does not mean mocking the controller

`MockMvc` supplies simulated Servlet request/response objects and invokes the **real Spring controller** through Spring MVC infrastructure. It is not a Mockito mock of the controller. When you replace `OrderApplicationService` with a Mockito mock, the controller invocation is real, while the service's business logic **does not run**.

Therefore, the test can verify the web contract even before the repository can connect to PostgreSQL. This is a speed advantage and a **boundary that must be stated honestly**.

## 3. Boundary diagram: real parts and replaced parts

Suppose an order-management application follows this flow:

~~~mermaid
flowchart LR
    A["HTTP client"] --> F["Servlet filters / Security"]
    F --> C["OrderController"]
    C --> S["OrderApplicationService"]
    S --> R["OrderRepository"]
    R --> DB[("PostgreSQL")]
    S --> O[("Outbox")]
    O --> K[("Kafka")]
~~~

With `@WebMvcTest(OrderController.class)`, we typically have:

~~~mermaid
flowchart LR
    T["JUnit + MockMvc"] --> M["Spring MVC mapping / converters / validation"]
    M --> C["Real OrderController"]
    C --> X["Mockito mock of OrderApplicationService"]
    Y["PostgreSQL / Kafka / external HTTP"] -. "Does not participate in this test" .-> X
~~~

From this, two statements must be kept separate:

- **Can be concluded:** upon receiving valid JSON, Spring MVC calls the controller, binds data into a DTO, and the controller returns HTTP `201` with a body matching the defined contract; for invalid payloads, validation rejects the request and does not call the service.
- **Cannot be concluded:** that the service checked inventory, inserted into `orders`, committed the transaction, emitted `OrderCreated` to Kafka, or called the Email API correctly. Those behaviors lie **behind the mocked dependency**.

Do not judge how “integrated” a test is merely by the name `@WebMvcTest` or `@SpringBootTest`. List the **real boundaries that the request actually traversed**.

## 4. Comparing Spring Boot testing options

| Test type | What starts | How requests are sent | Primary scope | What must not be assumed |
| --- | --- | --- | --- | --- |
| Plain JUnit + Mockito | Manually constructed objects/controllers, no Spring | Direct method calls | Simple algorithms/delegation | Spring MVC binding/filters/wiring |
| `@WebMvcTest` + `MockMvc` | Spring MVC slice | Mock Servlet request | Web-layer HTTP contract | Real service/DB/broker |
| `@SpringBootTest(webEnvironment=MOCK)` + `@AutoConfigureMockMvc` | Broad application context | Mock Servlet request | MVC + service/repository if real beans and DB are present | Real sockets/TLS since MockMvc opens no HTTP server |
| `@SpringBootTest(webEnvironment=RANDOM_PORT)` | Broad application context + embedded HTTP server | `TestRestTemplate`, `WebTestClient`, or appropriate real client | HTTP socket → Spring → service/DB, depending on config | Kafka/external HTTP if those dependencies remain mocked |
| `@DataJpaTest` | JPA/repository slice | Repository/JPA | Mapping, queries, persistence transactions | Controller and HTTP contract |
| Full stack + PostgreSQL/Kafka Testcontainers | Application context and selected real dependencies | Appropriate client | Transactions, messaging, integration behavior | Production external services if only stubbed |

**No single annotation solves every goal.** A sound strategy typically pairs fast web slices to guard HTTP contracts with deeper integration tests to verify database consistency, transactions, and messaging.

### When should you choose `@WebMvcTest`?

Choose a web slice when changes or risks directly involve:

- HTTP endpoints routing to the right method/path and returning the right status.
- JSON request parsing, rejecting missing required fields, and validation rules working.
- Headers, query parameters, path variables, and response content types.
- Exception handlers producing consistent error responses, codes, and structures.
- Security filters and HTTP access rules when the slice is sufficiently configured.
- How the controller transforms data and invokes the service (at the boundary contract level).

Move to a full integration test if the goal is to prove service/repository outcomes, real commits and rollbacks, PostgreSQL constraints, Kafka, or outbound HTTP adapters.

## 5. Preparing the example: contract of an order API

Suppose the controller provides:

~~~text
POST /orders
Content-Type: application/json

{
  "customerId": "C-101",
  "items": [
    {"sku": "BOOK-1", "quantity": 2}
  ]
}

HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ORD-123",
  "status": "CREATED"
}
~~~

The input data has these web rules:

- `customerId` must not be empty or whitespace-only.
- `items` must not be an empty list.
- Each `sku` must be non-blank and `quantity >= 1`.
- If the body fails validation, HTTP `400`; the service **must not be called**.
- For valid input, the controller calls `OrderApplicationService.create(request)` and turns the result into HTTP `201`.
- A `DuplicateOrderException` can be mapped to HTTP `409` via `@RestControllerAdvice`.

This is a **hypothetical contract for illustration**, not a built-in Spring Boot API. When applying it to a real project, choose endpoints, DTOs, responses, and errors per actual specifications.

### Hypothetical controller and DTOs

The illustrative code uses Java records, Spring MVC, and Jakarta Bean Validation. The project requires a Java version supporting records, Spring Boot 3+/Jakarta Validation, and an appropriate validation provider (e.g., the validation starter).

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderApplicationService service;

    OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderCreatedResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderCreatedResponse result = service.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }
}

record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items
) {}

record OrderItemRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record OrderCreatedResponse(String orderId, String status) {}

interface OrderApplicationService {
    OrderCreatedResponse create(CreateOrderRequest request);
}
~~~

Notes:

- `@Valid` on `@RequestBody` triggers validation when the request is bound. `@NotEmpty` ensures the list has elements; `List<@Valid OrderItemRequest>` instructs validation to cascade into items.
- The code assumes all classes/records are in a package visible to the test and Spring, or declared `public` in their own Java files as required.
- In production, the service may take a dedicated command/domain object rather than a web DTO directly. If a mapper is used, web tests should also verify converting the DTO into the command.
- There is no database or message broker in the controller snippet. The web slice replaces `OrderApplicationService` with a mock to avoid starting the entire business graph.

## 6. Writing `@WebMvcTest` with `MockMvc` and `@MockitoBean`

This is the core example. It uses the real controller, real Spring MVC, and a Mockito mock for the service. Examples with Spring Security use `@WithMockUser` and `csrf()` so the `POST` request passes through filters per the application's security configuration.

**Minimum dependencies:** Spring Boot Test, JUnit Jupiter, Mockito, Spring MVC/Jackson, Bean Validation provider; for the security lines: Spring Security and Spring Security Test. With Spring Framework 6.2+/Spring Boot 3.4+ you can use `@MockitoBean`. Projects on older Spring Boot versions may need `@MockBean`; do not mix both APIs arbitrarily.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

@WebMvcTest(controllers = OrderController.class)
class OrderControllerWebTest {

    @Autowired
    MockMvc mvc;

    // Service is not loaded into the default @WebMvcTest slice:
    // Spring registers a Mockito mock in the context for controller injection.
    @MockitoBean
    OrderApplicationService service;

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void validRequest_returns201AndResponseJson() throws Exception {
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderCreatedResponse("ORD-123", "CREATED"));

        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .accept(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [
                        {"sku": "BOOK-1", "quantity": 2}
                      ]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").value("ORD-123"))
            .andExpect(jsonPath("$.status").value("CREATED"));

        ArgumentCaptor<CreateOrderRequest> captured =
            ArgumentCaptor.forClass(CreateOrderRequest.class);
        verify(service).create(captured.capture());

        assertThat(captured.getValue().customerId()).isEqualTo("C-101");
        assertThat(captured.getValue().items()).hasSize(1);
        assertThat(captured.getValue().items().get(0).sku())
            .isEqualTo("BOOK-1");
        assertThat(captured.getValue().items().get(0).quantity())
            .isEqualTo(2);
    }

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void quantityZero_returns400_withoutCallingService() throws Exception {
        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [
                        {"sku": "BOOK-1", "quantity": 0}
                      ]
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void blankCustomerId_returns400_withoutCallingService() throws Exception {
        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": " ",
                      "items": [
                        {"sku": "BOOK-1", "quantity": 1}
                      ]
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }
}
~~~

### Why doesn't `@MockitoBean` use `enforceOverride=true` in this example?

`@WebMvcTest` **intentionally does not load application services**. `@MockitoBean` in Spring TestContext can create a new mock bean for a type absent from the slice so the controller receives its required dependency. If `enforceOverride = true` were used here, Spring could throw an error because **no real service bean already exists in the slice to override**.

In a **full context** where the goal is to replace a specific existing bean, `enforceOverride=true` is useful to avoid accidentally creating an extra mock instead of replacing the real bean. The two situations serve different purposes; one rule cannot apply blindly to every test.

### Three assertions with different meanings

1. `status().isCreated()` and `jsonPath(...)` guard the **HTTP response contract**.
2. `ArgumentCaptor` confirms **request JSON bound cleanly into the DTO** and passed the right data to the service.
3. `verifyNoInteractions(service)` on invalid requests guards the boundary: **web-layer validation rejects input before calling business logic**.

It does not prove the real service saved an order. With `ORD-123` in the response, that value comes from the mock, not an ID generated by PostgreSQL.

## 7. When testing exception mapping and error JSON

A good web API must have a stable error contract. Suppose the service throws `DuplicateOrderException`; controller advice converts it into HTTP `409 Conflict` with a `ProblemDetail` body per API rules.

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderApiExceptionHandler {

    @ExceptionHandler(DuplicateOrderException.class)
    ProblemDetail duplicate(DuplicateOrderException error) {
        ProblemDetail detail = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, error.getMessage()
        );
        detail.setTitle("ORDER_ALREADY_EXISTS");
        return detail;
    }
}

class DuplicateOrderException extends RuntimeException {
    DuplicateOrderException(String message) {
        super(message);
    }
}
~~~

You can write a test with the advice imported explicitly:

~~~java
@WebMvcTest(controllers = OrderController.class)
@Import(OrderApiExceptionHandler.class)
class OrderControllerErrorsTest {

    @Autowired MockMvc mvc;
    @MockitoBean OrderApplicationService service;

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void duplicateRequest_returns409ProblemDetail() throws Exception {
        when(service.create(any(CreateOrderRequest.class)))
            .thenThrow(new DuplicateOrderException("Order key exists"));

        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [{"sku": "BOOK-1", "quantity": 2}]
                    }
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.title").value("ORDER_ALREADY_EXISTS"))
            .andExpect(jsonPath("$.detail").value("Order key exists"));
    }
}
~~~

Imports for `@Import`, `MockMvc`, Mockito, security, and request builders are omitted in the second snippet to focus on test logic; use the corresponding imports from the earlier example when putting this into code. Although `@RestControllerAdvice` belongs to components the MVC slice can scan, `@Import` **explicitly states** the exact advice required in this test.

**Be careful with real APIs:** if the application uses a different error schema, assert that schema rather than forcing `ProblemDetail`. If the application defines a global exception handler or custom message source, configure the slice accordingly so results match production.

## 8. Bean Validation: checking more than one JSON field

Bean Validation combined with Spring MVC can reject invalid requests before calling the controller method or application service. This is why a web slice is useful: request JSON must go through message conversion, data binding, and validation just as in the real web layer.

### Cases worth including in the test matrix

| Scenario | What is checked | Expectation per example contract |
| --- | --- | --- |
| Valid body | Binds fields and nested list | HTTP `201`, service called once |
| Missing `customerId` | `@NotBlank` | HTTP `400`; service not called |
| Whitespace-only `customerId` | `@NotBlank` | HTTP `400`; service not called |
| `items=[]` | `@NotEmpty` | HTTP `400`; service not called |
| `quantity=0` | Nested `@Min(1)` | HTTP `400`; service not called |
| `sku=""` | Nested `@NotBlank` | HTTP `400`; service not called |
| Malformed JSON | Jackson parsing | HTTP `400`; controller/service do not run |
| Unsupported `Content-Type` | HTTP message converter | HTTP `415` if mapping only accepts JSON per config |
| Unsupported HTTP method | Spring MVC mapping | HTTP `405` when path exists but method is unsupported |
| Extra JSON fields | Jackson unknown-property policy | Per application serializer rules; do not guess default |

Note: `@Valid` does not work automatically everywhere if the Bean Validation dependency is missing; and nested validation needs appropriate annotations. If testing `quantity` equal to 0 still returns `201`, inspect DTOs, annotations, the validation provider, and MVC configuration before concluding a rule is not enforced.

### Avoid asserting unstable error message text

Error codes and JSON structure are part of the contract; however, default Bean Validation message strings can vary with locale, provider, or message source. Unless the contract mandates exact phrasing, prefer asserting HTTP status, application error codes, and required JSON field paths rather than asserting a localized prose sentence.

For APIs using `ProblemDetail` or custom errors, write a clear controller advice/translator and test a stable schema.

## 9. Spring Security and CSRF in `@WebMvcTest`

When an application has Spring Security on the classpath, `@WebMvcTest` typically auto-configures relevant security, including filters if configuration permits. Thus, a `POST` test may return `401`, `403`, or a redirect before validation/controller execution.

This is **not always a controller bug**; sometimes the test author has not supplied authentication or a CSRF token.

### 9.1. `@WithMockUser` checks the security context at a simulated boundary

~~~java
@Test
@WithMockUser(username = "customer-1", roles = "CUSTOMER")
void authenticatedCustomer_canPostOrder() throws Exception {
    mvc.perform(post("/orders")
            .with(csrf())
            .contentType(APPLICATION_JSON)
            .content("""
                {
                  "customerId":"C-101",
                  "items":[{"sku":"BOOK-1","quantity":2}]
                }
                """))
        .andExpect(status().isCreated());
}
~~~

`@WithMockUser` creates a test security context; it **does not verify** a signed JWT token, an OAuth/OIDC handshake, or a real identity provider. `csrf()` attaches a token compatible with Spring Security Test when CSRF protection applies to the request. If the real API uses stateless JWT and intentionally disables CSRF, test per the project's `SecurityFilterChain`, rather than adding/omitting CSRF out of habit.

### 9.2. Do not disable filters just to make tests “green”

A common shortcut:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

This can be useful in a test that **intentionally excludes security filters** to check only mapping, but if the suite is described as verifying authentication/authorization, disabling filters creates false confidence. Separate MVC contract tests from security tests when needed, documenting each suite's boundary.

### 9.3. Verify 401, 403, and redirects per application policy

Do not claim every unauthenticated request returns `401`. A security configuration using form login may redirect `302`, whereas HTTP Basic/Bearer APIs typically return `401`. A forbidden role or missing CSRF token can return `403`. Determine expected status from the **`SecurityFilterChain` and client contract** under test.

If using `@PreAuthorize` or method security, ensure the test context actually enables method security and creates appropriate proxies. A web slice only sees part of the bean graph, so you cannot assume it automatically checks every rule placed on services.

## 10. `@WebMvcTest` + `@MockitoBean` and context startup errors

A common error when using a web slice:

~~~text
UnsatisfiedDependencyException:
No qualifying bean of type 'OrderApplicationService'
~~~

This usually means the controller requires an application service that the web slice does not load. This is **correct behavior per slice scope**, not a sign that `@WebMvcTest` is broken.

How to resolve:

1. If the service **is outside the scope to verify**, use `@MockitoBean OrderApplicationService service` or provide an appropriate fake/test bean.
2. If you want the **real service**, re-examine the goal: you may need `@SpringBootTest` + `@AutoConfigureMockMvc`, or intentional `@Import` if the graph is small and dependencies are clear.
3. If the failure is due to `SecurityFilterChain`, `@ControllerAdvice`, a message converter, or a custom MVC bean, add/import only the needed web component rather than enabling arbitrary full-app component scanning.
4. With multiple beans implementing the same interface, use bean names/qualifiers to pick the right one.
5. When mocking an interface absent from the slice, this **creates a new mock bean** rather than overriding a production bean. In that case, do not use `enforceOverride=true` when no target bean actually exists.

### Quick Diagnostic Table

| Error/symptom | Likelihood | Resolution |
| --- | --- | --- |
| `No qualifying bean` for a service | Service is not in the web slice | `@MockitoBean` or change test scope |
| HTTP `403` before validation | CSRF/security filter | Test authentication/CSRF per policy |
| Unexpected HTTP `302` | Security login redirect | Check filter chain and request Accept/headers |
| HTTP `400` despite valid JSON | DTO binding/validation/provider | Check annotations, record mapping, converters |
| `jsonPath` cannot find field | Response DTO/serializer/visibility | Check JSON output contract |
| Exception becomes `500` instead of `409` | Missing ControllerAdvice or wrong mapping | `@Import` required advice, assert schema |
| Test passes yet real DB fails | Repository/service is mocked | Write a full integration test with real DB |
| Unusually slow tests | Slice imports too broadly or context cache fragmented | Reduce arbitrary imports/mocks, keep setup consistent |
| Two classes use different mock field names | May produce different context cache keys | Standardize qualifiers/names in test config |
| Security test passes yet production JWT fails | Only `@WithMockUser` was used | Add token/filter/security integration tests |

Do not fix context errors by automatically switching every test to `@SpringBootTest`. Decide first **which cases need the real service**; widen the context only when an additional contract requires protection.

## 11. Context cache, mock lifecycle, and running as a suite

Spring TestContext caches `ApplicationContext` instances across compatible test classes to save startup time. However, this requires consistent mock/fake configuration:

- `@MockitoBean` is a bean override in the test context; mocks differing in type, name, or qualifier can produce different context cache keys.
- The test integration framework supports resetting Mockito mocks according to supported lifecycle rules; even so, authors must still explicitly stub what each test needs and understand reset behavior for the version in use.
- Do not use mutable static maps/counters to store “expected responses” across tests. Under parallel execution, data can be overwritten.
- `@DirtiesContext` can be needed when context state genuinely cannot be reset, but it slows the suite down. It **does not clean** databases, Kafka topics, or HTTP request journals outside the context.
- If choosing full integration tests with class-scoped containers, ensure cached contexts do not outlive stopped containers.
- MVC slice tests usually do not need PostgreSQL/Kafka containers; do not start them unnecessarily just because a shared harness exists.

**Fixture isolation:** for mock responses, each method should stub based on the input under test without relying on prior tests. If a test response contains `orderId="ORD-123"`, that is mock data to check JSON mapping, not a real ID from the DB.

**Negative-case verification:** for invalid payloads, `verifyNoInteractions(service)` only proves the web layer did not call the mock service; it does not prove no database side effects occurred from other background jobs, because the database is outside the web slice's scope.

## 12. Adding real integration tests to close the gaps

A sound strategy does not stop at the web slice. Once controller contracts are protected, add deeper integration tests for critical business paths.

Suppose the service creates an order, decrements inventory, and writes `outbox_events` in the same PostgreSQL transaction. Use `@SpringBootTest` with PostgreSQL Testcontainers, real repositories/services, and HTTP requests through an embedded server or full-context MockMvc. Skeleton example:

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderFlowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void validOrder_commitsOrderStockAndOutbox() {
        // Arrange: seed customer/SKU with unique requestKey, committed.
        // Act: POST /orders over real HTTP.
        // Assert: 201; one order, stock decremented properly, and one outbox row after commit.
        // Cleanup: delete by requestKey/fixture or drop dedicated DB.
    }
}
~~~

This snippet is an **architectural skeleton, not a standalone runnable example**: it requires imports, DTOs, schema/migrations, HTTP request code, fixture/cleanup, and assertion logic. `@DirtiesContext(AFTER_CLASS)` should only be used when synchronizing cached context lifecycle with a class-scoped container, not blindly on every class.

### Key differences when moving to full integration tests

- `MockMvc` in `@WebMvcTest` opens no network port. `TestRestTemplate` with `RANDOM_PORT` exercises the HTTP path through a real embedded web server.
- `@SpringBootTest` is broader than a slice yet can still mock some external adapters; explicitly note which dependencies are real.
- With `RANDOM_PORT`, HTTP requests run in a different transaction/thread from the JUnit method. Adding `@Transactional` to the test method **does not roll back** changes committed by the request. Use committed fixtures and dedicated cleanup/resources.
- `PostgreSQLContainer` exposes a dynamic JDBC URL/port; use `@DynamicPropertySource` rather than hardcoding `localhost:5432`.
- Kafka/email require separate tests or extending the full test with Kafka Testcontainers and an HTTP stub when those boundaries are in scope.

### Coverage Strategy Matrix

| Contract | Web slice | Full API + PostgreSQL | Kafka/HTTP adapter test |
| --- | --- | --- | --- |
| Request mapping and validation | **Primary** | May be re-verified on critical flows | Not needed |
| JSON request/response | **Primary** | Selective | Adapter protocol when relevant |
| Security filter/controller access | Primary if context includes filters/rules | Should have additional tests for real config | System-dependent |
| Calling service with right data | Verify mock arguments | Service receives real input | Not needed |
| Inventory check, totals calculation | **No** if service is mocked | **Primary** | Not needed |
| Transaction commit/rollback | No | **Primary** | Flow-dependent |
| Correct outbox row | No | **Primary** | Publisher test uses outbox as fixture |
| Kafka topic, serializer, consumer | No | Only when real Kafka is enabled | **Primary** |
| Real outbound HTTP from adapter | No if gateway is mocked | Only when real adapter is used | **Primary** with external stub |
| Cross-system retry and idempotency | No | Partial | Coordinated integration by boundary |

## 13. Common pitfalls and how to avoid them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `@WebMvcTest` an end-to-end test | Misjudges verified scope | State MVC slice and mocked dependencies clearly |
| Mocking the controller too | Does not verify Spring MVC mapping/binding | Use the real controller bean with MockMvc |
| Failing to mock a service not loaded by the slice | Context fails with `NoSuchBeanDefinition` | Use `@MockitoBean` by type/name |
| `@MockitoBean(enforceOverride=true)` when service is absent from slice | No bean exists to override | Use default create/replace in slice |
| Mocking the repository and checking real row counts | Test cannot prove persistence | Write full tests + PostgreSQL Testcontainers |
| Missing Bean Validation starter | `@Valid` may not apply as expected | Add provider and negative test cases |
| Using `@WithMockUser` and claiming JWT works | Does not verify token parser/identity provider | Write dedicated filter/JWT tests |
| Disabling all security filters to get `201` | Hides access/CSRF bugs | Configure real authentication/CSRF per scope |
| Asserting exact locale-dependent error strings | Tests become flaky across environments | Assert error code/structure per contract |
| Using `@SpringBootTest` for every minor web check | Slow suite, hard to diagnose | Web slices for contracts, selective full tests |
| Running only web slices with no transaction tests | DB/outbox/Kafka defects go undetected | Build a coverage matrix across multiple boundaries |
| Inconsistent Spring context cache configs | Multiple contexts or leaking test state | Standardize setup/mocks and lifecycle |
| Using real production data as fixtures | Security risk / hard to reproduce | Use synthetic data with clear IDs |
| Using sleep to wait for async while only testing controller | Wastes time without adding evidence | Test async at real service/broker boundaries |

## 14. Practical Exercise

A payment API has `PaymentController` accepting `POST /payments`. The request contains `invoiceId`, `amount`, and `Idempotency-Key`. Web rules: `invoiceId` is non-blank, `amount > 0`, idempotency header is required. When the service reports the invoice is already paid, the API must return `409` with body code `INVOICE_ALREADY_PAID`. The real service checks the invoice in PostgreSQL, writes `payments` + `outbox`, and the publisher emits `PaymentCaptured` to Kafka.

**Design requirements:**

1. Write a list of `@WebMvcTest(PaymentController.class)` cases: one valid request, missing `invoiceId`, `amount` equal to 0, missing header, service reporting duplicate/already-paid.
2. Specify which beans are real, which use `@MockitoBean`, and why PostgreSQL/Kafka are absent from the web slice.
3. For the valid case, assert status, JSON, headers, and argument captor; for invalid input, assert the mock service is not called.
4. For error handling, ensure the appropriate `@RestControllerAdvice` is loaded and returns a verified error schema.
5. Add `@SpringBootTest` + PostgreSQL Testcontainers tests to verify invoice state transition, payment/outbox commit, and real rollback.
6. Add Kafka/consumer tests when needing to verify `PaymentCaptured` traverses the broker and the Ledger API stub matches its contract.

### Suggested Answers

| Scenario | What `@WebMvcTest` should assert | Complementary integration test |
| --- | --- | --- |
| Valid request | `201`, payment ID JSON, service receives proper DTO/header | Correct `payments`/`outbox`, invoice updated post-commit |
| Empty invoice ID | `400`, service not called | No DB needed if web validation suffices |
| Non-positive amount | `400`, service not called | Verify calculation/constraints at another layer when risky |
| Missing `Idempotency-Key` | `400` per contract, service not called | Real constraint/idempotency in full test |
| Invoice already paid | `409`, error code, advice handles properly | Transaction creates no payment/outbox |
| Kafka consumer replays event | Out of slice scope | Kafka Testcontainers + Ledger HTTP stub |

**Reasoning check:** Your `@WebMvcTest` returns `201` with `orderId="ORD-123"`. Can you claim PostgreSQL created order `ORD-123`? **No.** This can simply be a mock return value. To prove persistence, keep the real service/repository and observe the database after the transaction.

## 15. Checklist for reviewing a reliable web slice

- [ ] Identified the exact controller and HTTP contract to verify.
- [ ] Uses `@WebMvcTest(controllers=...)` with `MockMvc`; the controller is a real bean.
- [ ] Out-of-slice services are mocked/faked **intentionally**.
- [ ] Understands `@MockitoBean` in a slice can **create** a mock when the service bean is absent, without arbitrarily using `enforceOverride=true`.
- [ ] Has at least one valid request test checking status, content type, and JSON.
- [ ] Has negative Bean Validation tests (missing/blank field, nested invalid quantity).
- [ ] Invalid input tests verify the service **is not called**.
- [ ] Required advice, converters, filters, or custom configuration are genuinely loaded into the slice.
- [ ] Security tests use proper authentication/CSRF; filters are not disabled just to turn green.
- [ ] Expected HTTP status 401/403/302 is based on `SecurityFilterChain`/contract, not guessed.
- [ ] Does not claim the web slice verified SQL, transactions, Kafka, or external HTTP adapters.
- [ ] Has full integration tests for business flows requiring proof of persistence and messaging.
- [ ] Mock lifecycle, context cache, and input data are isolated to run standalone and in a suite.
- [ ] Build/CI can run the test class without relying on production services or real secrets.

**Conclusion:** `@WebMvcTest` is a tool for protecting the **web-layer contract** using real Spring MVC and controlled replacement dependencies. It is fast and helps pinpoint binding, validation, JSON, security, and error-handling faults; however, it does not replace integration tests proving interactions across APIs, services, PostgreSQL, Kafka, and external dependencies. Splitting tests by clear boundaries yields higher confidence and more reasonable CI times.
