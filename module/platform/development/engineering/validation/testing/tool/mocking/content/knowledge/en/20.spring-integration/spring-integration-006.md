# Replacing Dependencies in Web Slice Tests

In the **Spring Integration** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using test doubles and Mockito to isolate dependencies in Java unit tests: stubbing, argument matchers, `verify`, `ArgumentCaptor`, and avoiding over-testing internal implementation details. When an application uses **Spring MVC**, a new question arises: how do we test receiving HTTP requests, binding JSON to Java objects, validation, and turning results into HTTP responses, **without starting the entire application or calling real services, databases, or payment gateways**—where do we replace dependencies?

The right tool is a **web slice test** with `@WebMvcTest` and `MockMvc`. A web slice test initializes a **Spring `ApplicationContext` scoped to the web layer**, so Spring instantiates the controller and injects its dependencies as at runtime. For services outside the slice that the controller depends on, we register **mock beans inside the Spring context**, rather than merely creating a Mockito mock with `@Mock`.

This lesson uses Java 17, JUnit Jupiter, Mockito, and Spring MVC. The main examples present the `@MockitoBean` syntax from **Spring Framework 6.2+**, commonly used in **Spring Boot 3.4+**. Older Spring Boot projects may use Spring Boot's `@MockBean`; pick the annotation matching your library set. Version guidance is covered in Section 10.

> **Main idea:** `@WebMvcTest` verifies the **HTTP → controller → HTTP** contract, while `@MockitoBean` replaces the controller's collaborator **inside the Spring context**. Real service logic is tested separately via unit or integration tests, rather than treating a mocked service as proof that all business rules work.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish pure Mockito controller unit tests, `@WebMvcTest`, and `@SpringBootTest`.
2. Understand which components are present in a Spring MVC slice and why ordinary services/repositories are not loaded automatically into the slice.
3. Replace a controller's dependencies using `@MockitoBean` and send simulated HTTP requests with `MockMvc`.
4. Verify status codes, JSON payloads, validation, exception handlers, and service interactions at the right level.
5. Distinguish `@Mock`, `@MockitoBean`, and `@MockBean`; recognize issues involving versions, qualifiers, context caches, and Spring Security.
6. Avoid brittle tests that assert every internal implementation detail or turn web slice tests into full-system tests.

## 2. Where Do Web Slice Tests Fit in a Testing Strategy?

Three common approaches differ in scope:

| Testing Approach | Creates Spring Context? | Layer Tested | How Dependencies Are Mocked |
| --- | --- | --- | --- |
| **Pure unit test** `@ExtendWith(MockitoExtension.class)` | No | Controller or service as a plain Java object | `@Mock`, `mock(...)`, manual injection or `@InjectMocks` when appropriate. |
| **Web slice test** `@WebMvcTest` | Yes, web portion only | HTTP mapping, JSON, validation, relevant MVC advice/filters, and controller | `@MockitoBean` registers or replaces beans in the context; `MockMvc` dispatches simulated requests. |
| **Integration test** `@SpringBootTest` | Yes, usually much broader | Wiring and multi-layer collaboration | Real beans, or deliberate mocks if required by the test. |

**`@WebMvcTest` is not a pure unit test**, because Spring TestContext genuinely builds a set of MVC beans and runs through the web processing chain. It is also **not an end-to-end test**, because it normally does not open a real HTTP port, connect to a database automatically, or run an entire workflow.

```mermaid
flowchart LR
    A["JUnit 5 test"] --> B["MockMvc<br/>simulated HTTP request"]
    B --> C["Spring MVC slice<br/>routing / JSON / validation"]
    C --> D["CheckoutController<br/>real bean"]
    D --> E["CheckoutService<br/>@MockitoBean"]
    E -. "does not run" .-> F["Real service / DB / external gateway"]
    D --> G["Spring MVC<br/>response / exception advice"]
    G --> H["MockHttpServletResponse"]
```

A good slice test catches bugs like: a controller mapping the wrong path, expecting the wrong JSON property name, missing `@Valid`, returning the wrong HTTP status, or passing the wrong quantity to the service. It **does not prove** that pricing algorithms, transactions, or real repositories work properly.

### What Is Typically Loaded in an MVC Slice

Depending on Spring Boot configuration, `@WebMvcTest` usually focuses on `@Controller`/`@RestController`, MVC support components such as `@ControllerAdvice`, JSON conversion, validation, filters, and relevant web configurations. It **does not automatically scan every `@Service`, `@Repository`, or the full application configuration**.

If a controller has a constructor accepting a `CheckoutService`, Spring needs an injectable bean. Since the real service is absent from the slice, you must **supply a replacement bean**. That is the primary reason to use `@MockitoBean` in the example.

## 3. Choosing the Right Boundary to Replace Dependencies

Suppose the business flow is "a customer submits a quote request; the controller receives and validates input, calls the service, and returns a quote ID along with the total price."

**Boundaries to isolate:**

- **Keep real:** `CheckoutController`, Spring MVC handler mapping, JSON serialization/deserialization, and Bean Validation.
- **Replace with a mock:** `CheckoutService`, which the controller calls. Inside a web slice, that is a **Spring-managed bean**.
- **Do not load:** real service implementations, repositories, payment HTTP clients, or brokers. Those belong in lower-layer or integration tests.

Never mock the controller itself inside `@WebMvcTest`: if the controller does not run for real, the test can hardly prove request mapping or how requests are forwarded to the service.

In the example below, the mock service serves both as a **stub** via `when(...).thenReturn(...)` and as a **mock/test spy** when `verify(...)` confirms the controller passed meaningful arguments. This role does not require `Mockito.spy`.

## 4. Production Code: Controller and Service Contract

The example uses Java 17 (records) and Spring Boot with Jakarta Bean Validation. Types may live in separate files in the same package.

### Data and Service Contracts

```java
// CheckoutService.java
interface CheckoutService {
    CheckoutQuote quote(String customerId, int quantity, long unitPriceVnd);
}

// CheckoutQuote.java
record CheckoutQuote(String quoteId, long totalVnd) {}

// QuoteUnavailableException.java
final class QuoteUnavailableException extends RuntimeException {
    QuoteUnavailableException(String message) {
        super(message);
    }
}
```

The controller depends only on the `CheckoutService` **interface**, never creating an implementation via `new`. This allows Spring to inject the real bean in production and a mock bean in web slice tests.

### Request/Response DTOs and Validation

```java
// QuoteRequest.java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

record QuoteRequest(
        @NotBlank String customerId,
        @NotNull @Min(1) Integer quantity,
        @NotNull @Positive Long unitPriceVnd) {}

// QuoteResponse.java
record QuoteResponse(String quoteId, long totalVnd) {}

// ApiError.java
record ApiError(String code) {}
```

Using `Integer` and `Long` for the request lets `@NotNull` catch missing values in JSON. If primitive `int`/`long` were declared directly, `@NotNull` could not cleanly distinguish missing values from numeric defaults.

`@NotBlank` catches `null`, empty, or whitespace-only strings; `@Min(1)` requires at least one item; `@Positive` requires a unit price greater than 0. Bean Validation only runs when an appropriate validation setup is present, such as `spring-boot-starter-validation`, and the controller marks the body with `@Valid`.

### Real Controller

```java
// CheckoutController.java
import jakarta.validation.Valid;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/quotes")
final class CheckoutController {
    private final CheckoutService checkoutService;

    CheckoutController(CheckoutService checkoutService) {
        this.checkoutService = checkoutService;
    }

    @PostMapping
    ResponseEntity<QuoteResponse> create(
            @Valid @RequestBody QuoteRequest request) {
        CheckoutQuote quote = checkoutService.quote(
                request.customerId(),
                request.quantity(),
                request.unitPriceVnd());

        return ResponseEntity.ok(
                new QuoteResponse(quote.quoteId(), quote.totalVnd()));
    }
}
```

The web-layer behaviors to verify are: the `POST /api/quotes` route, valid JSON input, Bean Validation blocking invalid input before calling the service, and converting `CheckoutQuote` into output JSON.

### Exception Handler for Service Errors

```java
// QuoteErrorAdvice.java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
final class QuoteErrorAdvice {
    @ExceptionHandler(QuoteUnavailableException.class)
    ResponseEntity<ApiError> handle(QuoteUnavailableException error) {
        return ResponseEntity
                .status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiError("QUOTE_UNAVAILABLE"));
    }
}
```

The example specifies that when the service reports it cannot produce a quote, the API returns HTTP **503** and a stable error code. The exception message does not necessarily need to appear verbatim in the response, avoiding accidental leakage of internal details to clients.

## 5. Complete Test with `@WebMvcTest`, `@MockitoBean`, and `MockMvc`

The example below uses **Spring Framework 6.2+ / Spring Boot 3.4+**, JUnit Jupiter, Mockito, and Spring Test. Place `CheckoutControllerWebMvcTest.java` in a package where it can discover the Spring Boot application configuration when running.

```java
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(CheckoutController.class)
@Import(QuoteErrorAdvice.class)
class CheckoutControllerWebMvcTest {
    @Autowired MockMvc mvc;

    // Bean inside the Spring context, not merely a regular Mockito field.
    @MockitoBean CheckoutService checkoutService;

    @Test
    void createsQuoteFromValidJson() throws Exception {
        // Arrange: service simply returns test-controlled data.
        when(checkoutService.quote("C-01", 2, 150_000L))
                .thenReturn(new CheckoutQuote("QT-101", 300_000L));

        // Act + Assert: send HTTP request through Spring MVC.
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "customerId": "C-01",
                          "quantity": 2,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isOk())
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_JSON))
           .andExpect(jsonPath("$.quoteId").value("QT-101"))
           .andExpect(jsonPath("$.totalVnd").value(300_000));

        // Key interaction: controller forwards the exact values to the service.
        verify(checkoutService).quote("C-01", 2, 150_000L);
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingService() throws Exception {
        // No stub: validation must block calling the service.
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "customerId": "C-01",
                          "quantity": 0,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isBadRequest());

        verifyNoInteractions(checkoutService);
    }

    @Test
    void rejectsMissingCustomerIdBeforeCallingService() throws Exception {
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "quantity": 2,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isBadRequest());

        verifyNoInteractions(checkoutService);
    }

    @Test
    void mapsBusinessErrorToServiceUnavailable() throws Exception {
        when(checkoutService.quote("C-01", 2, 150_000L))
                .thenThrow(new QuoteUnavailableException(
                        "Rate provider unavailable"));

        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {
                          "customerId": "C-01",
                          "quantity": 2,
                          "unitPriceVnd": 150000
                        }
                        """))
           .andExpect(status().isServiceUnavailable())
           .andExpect(jsonPath("$.code").value("QUOTE_UNAVAILABLE"));

        verify(checkoutService).quote("C-01", 2, 150_000L);
    }

    @Test
    void rejectsMalformedJsonBeforeCallingService() throws Exception {
        mvc.perform(post("/api/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"customerId\":"))
           .andExpect(status().isBadRequest());

        verifyNoInteractions(checkoutService);
    }
}
```

**Assumptions for running this example as written:** the application includes Spring MVC, Jackson JSON, Jakarta Bean Validation, and the `/api/quotes` route **is not blocked by the project's authentication/CSRF configuration**. If the project uses Spring Security, configure the test request with proper authorities/CSRF or deliberately exclude filters from test scope as in Section 9; do not misread HTTP 401/403 as a Mockito failure. `@Import(QuoteErrorAdvice.class)` explicitly brings the advice into the slice rather than relying on component scanning to pick it up incidentally.

### Analyzing Each Behavior Group

| Test | Mocked Data | What Is Verified | Avoid Over-Concluding |
| --- | --- | --- | --- |
| `createsQuoteFromValidJson` | Service returns a `CheckoutQuote` | `POST` mapping, JSON binding, 200/JSON output, passing exact args | Does not prove the real service calculates totals right. |
| `rejectsInvalidQuantityBeforeCallingService` | No stub | Validation returns 400 without calling service | Does not verify all business rules on quantity. |
| `rejectsMissingCustomerIdBeforeCallingService` | No stub | `@NotBlank`/`@Valid` catches missing customer | Does not check security or account permissions. |
| `mapsBusinessErrorToServiceUnavailable` | Service throws exception | `@RestControllerAdvice` maps error to 503/JSON | Does not prove the real service handles gateway errors properly. |
| `rejectsMalformedJsonBeforeCallingService` | No stub | JSON converter blocks malformed request | Does not replace security/penetration tests. |

In the success test, `verify(checkoutService).quote("C-01", 2, 150_000L)` is worthwhile because the controller must forward the right request data to the service boundary. There is no need for `verifyNoMoreInteractions(...)` just to check internal Spring bean instantiation or getter calls.

## 6. How Does `@MockitoBean` Differ from `@Mock`?

This is a very common web slice test setup mistake:

```java
// WRONG intent when Spring creates the controller in @WebMvcTest:
@Mock CheckoutService checkoutService;
```

`@Mock` only creates a **Mockito object inside the test**, requiring `MockitoExtension` or equivalent initialization. It **does not register a bean into the `ApplicationContext`**. As a result, when the controller requires `CheckoutService` and the slice lacks that bean, Spring can fail to instantiate the controller with errors like `NoSuchBeanDefinitionException` or `UnsatisfiedDependencyException`.

When using `@WebMvcTest`:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@WebMvcTest(CheckoutController.class)
class CheckoutControllerWebMvcTest {
    @Autowired MockMvc mvc;
    @MockitoBean CheckoutService checkoutService;
}
```

`@MockitoBean` instructs Spring TestContext to **replace a matching bean with a Mockito mock or provide a mock bean for the context** per the annotation's strategy. The real controller receives that bean via its constructor. That is why the test runs through real HTTP mapping without running the real service.

If the application defines multiple beans of the same type, disambiguate using `@Qualifier`, bean name, or appropriate attributes of `@MockitoBean`. Do not assume Spring picks the right one among multiple implementations; the test should clearly identify which collaborator to replace.

### Distinguish from `@InjectMocks`

`@InjectMocks` is a Mockito utility to create/inject mocks into a Java object inside a **unit test without a Spring context**. It is not responsible for replacing beans in `@WebMvcTest`.

```java
@ExtendWith(MockitoExtension.class)
class PureControllerUnitTest {
    @Mock CheckoutService service;
    @InjectMocks CheckoutController controller;

    // Can call controller.create(request) directly,
    // but does not test HTTP routing or JSON binding.
}
```

This pattern still has value when the goal is to test plain Java logic inside a controller. It does not execute Jackson, Bean Validation, or HTTP exception resolvers, so it is **not an equivalent replacement** for `@WebMvcTest`.

### `@MockitoBean` Does Not Mean Real Service Logic Runs

Using a mock bean in the context merely allows the controller to start and receive simulated responses. If the web test configures:

```java
when(checkoutService.quote("C-01", 2, 150_000L))
        .thenReturn(new CheckoutQuote("QT-101", 300_000L));
```

then **300,000 VND is data supplied by the test**, not the result of the real service algorithm. A bug causing the real service to compute 200,000 VND may still go undetected by the web slice test. You must test service logic separately at the proper layer.

## 7. Writing a Separate Unit Test for Service Logic

To make the division of labor clear, suppose production has a plain service implementation:

```java
// QuoteIdSource.java
interface QuoteIdSource {
    String nextId();
}

// DefaultCheckoutService.java
final class DefaultCheckoutService implements CheckoutService {
    private final QuoteIdSource ids;

    DefaultCheckoutService(QuoteIdSource ids) {
        this.ids = ids;
    }

    @Override
    public CheckoutQuote quote(
            String customerId, int quantity, long unitPriceVnd) {
        if (customerId == null || customerId.isBlank()
                || quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        long total = Math.multiplyExact(
                (long) quantity, unitPriceVnd);
        return new CheckoutQuote(ids.nextId(), total);
    }
}
```

Testing this logic **without Spring**:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DefaultCheckoutServiceTest {
    @Mock QuoteIdSource ids;

    @Test
    void calculatesTotalWithRealServiceLogic() {
        when(ids.nextId()).thenReturn("QT-101");
        DefaultCheckoutService sut = new DefaultCheckoutService(ids);

        CheckoutQuote actual = sut.quote("C-01", 2, 150_000L);

        assertEquals(new CheckoutQuote("QT-101", 300_000L), actual);
        verify(ids).nextId();
    }

    @Test
    void rejectsZeroQuantityBeforeGeneratingId() {
        DefaultCheckoutService sut = new DefaultCheckoutService(ids);

        assertThrows(IllegalArgumentException.class,
                () -> sut.quote("C-01", 0, 150_000L));
        verifyNoInteractions(ids);
    }
}
```

Division of responsibilities:

- **Web slice test:** JSON, status codes, validation, advice, forwarding exact parameters to the service.
- **Service unit test:** real price calculation, error branches, and interactions with the service's collaborators.
- **Integration test:** real wiring, DB/gateway access through adapters, and system communication rules needing verification.

Do not use web slice tests to test every service helper; doing so is slower and couples tests unnecessarily to wiring.

## 8. When Should `ArgumentCaptor` Be Used in a Web Slice Test?

The current example calls `checkoutService.quote(String, int, long)`, so `verify` with concrete values is clearest. However, if the controller builds a command record and passes it to the service:

```java
record CreateQuoteCommand(
        String customerId, int quantity, long unitPriceVnd) {}

interface QuoteCommandService {
    CheckoutQuote create(CreateQuoteCommand command);
}
```

then the test can use `ArgumentCaptor<CreateQuoteCommand>` to inspect the data:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<CreateQuoteCommand> captor =
        ArgumentCaptor.forClass(CreateQuoteCommand.class);

// After MockMvc sends the HTTP request and the controller calls the mock service:
verify(commandService).create(captor.capture());

CreateQuoteCommand command = captor.getValue();
assertEquals("C-01", command.customerId());
assertEquals(2, command.quantity());
assertEquals(150_000L, command.unitPriceVnd());
```

This is an **excerpt for a controller variant using `QuoteCommandService`**, not an addition that runs immediately alongside the article's main `CheckoutController`. It requires a corresponding `commandService` mock bean and the controller actually calling `create(...)` from the HTTP request.

Because `CreateQuoteCommand` is a record with value-based `equals`, when all command values are known upfront, a more concise option is:

```java
verify(commandService).create(
        new CreateQuoteCommand("C-01", 2, 150_000L));
```

**Do not use a captor just because you can:** when a direct value already protects the contract, adding a captor makes the test longer without adding information. Also avoid verifying Spring MVC internals such as how many times Jackson invokes accessors or how many times binders convert types.

## 9. Spring Security and Filters: Why Do Web Tests Return 401/403?

`@WebMvcTest` can integrate security/filter components configured for the application. If the project uses Spring Security, a `POST` request may be rejected because:

- Unauthenticated → typically **401** (depending on entry point policy).
- Authenticated without required authority → typically **403**.
- Missing CSRF token on a state-changing request such as POST → typically **403** when CSRF is enabled.

This is not a sign that `@MockitoBean` failed to work. Filters can block the request **before** the controller runs, so `verifyNoInteractions(checkoutService)` may pass for a completely different reason than validation.

### Approach 1 — Keep Real Security in the Slice Test

If the requirement is to verify the security contract as well, use appropriate Spring Security Test utilities. Illustrative example when the project has `spring-security-test` and matching security configuration:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

// After setting up the mock service as in the success case:
mvc.perform(post("/api/quotes")
        .with(user("customer").roles("CUSTOMER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {
                  "customerId": "C-01",
                  "quantity": 2,
                  "unitPriceVnd": 150000
                }
                """))
   .andExpect(status().isOk());
```

This is an **excerpt** placed inside a web test with full fixtures. Real role policies may differ from `CUSTOMER`; do not assume that role is always sufficient. If the application authenticates via JWT/OAuth2, use the appropriate test support and configuration rather than assuming every request can use `user(...)`.

### Approach 2 — Test MVC Contract Only, Intentionally Disabling Filters

When the requirement is **solely** request mapping/serialization/validation, you can use:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;

@WebMvcTest(CheckoutController.class)
@AutoConfigureMockMvc(addFilters = false)
class CheckoutControllerMvcOnlyTest {
    // ...
}
```

**Warning:** `addFilters = false` disables **Servlet filters in `MockMvc`**, not just security filters. Such tests **do not verify security, logging filters, correlation IDs, or any filter-dependent behavior**. Choose this approach only when intentionally narrowing scope and maintaining separate tests for security constraints. Do not use it merely to turn a 403 test green without understanding the cause.

## 10. Version Compatibility: `@MockitoBean` and `@MockBean`

This is a common source of import errors across projects:

| Environment | Common Annotation | Notes |
| --- | --- | --- |
| Spring Framework 6.2+ and compatible Spring Boot, e.g., Boot 3.4+ | `org.springframework.test.context.bean.override.mockito.MockitoBean` | Bean override mechanism provided by Spring TestContext; used in the main examples here. |
| Earlier Spring Boot versions prior to migrating to `@MockitoBean` | `org.springframework.boot.test.mock.mockito.MockBean` | Legacy annotation from Spring Boot Test, marked deprecated in Boot 3.4 toward replacement. |
| Mockito unit tests without building a Spring context | `org.mockito.Mock` | Creates a mock for Java tests only; **does not register a Spring bean**. |

For projects on older versions, the following is an **alternative variant**—do not use it concurrently with `@MockitoBean` for the same dependency:

```java
// For legacy Spring Boot projects still using @MockBean.
import org.springframework.boot.test.mock.mockito.MockBean;

@WebMvcTest(CheckoutController.class)
class CheckoutControllerLegacyWebMvcTest {
    @Autowired MockMvc mvc;
    @MockBean CheckoutService checkoutService;
}
```

Verify your actual Spring Boot/Spring Framework versions before copying imports. Never add both override mechanisms for the same bean just because online examples use different annotations.

**An important nuance:** depending on declaration and existing beans, `@MockitoBean` can **replace an existing bean or register a new mock bean** in the test context. In a web slice, the real service is typically not loaded; the mock bean mainly gives the controller constructor its required dependency. In an integration test that wants to **require** the real bean to exist to be replaced, newer Spring Framework offers options like `enforceOverride = true`, though that option is **not mechanically appropriate** for services excluded from `@WebMvcTest`.

## 11. When a Controller Has Multiple Dependencies or Multiple Beans of the Same Type

Suppose a controller takes two services:

```java
@RestController
final class ShippingController {
    ShippingController(
            RateService rates,
            AuditService audit) {
        // ...
    }
}
```

If using `@WebMvcTest(ShippingController.class)` and the services are outside the slice, you must **supply matching beans** for both dependencies, or import configurations/adapters intentionally under test. A controller with 5–6 dependencies may require many mock beans in a web slice; that can also signal the controller has too many responsibilities.

When two beans implement the same interface, overriding by **type** can be ambiguous. Use a qualifier or bean name matching the production context. Conceptual example:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
@Qualifier("domesticRateService")
RateService domesticRates;
```

This snippet assumes the context has a matching `domesticRateService` bean; it is not a standalone configuration. Bean names, field names, and qualifiers can affect which bean is overridden and whether the context cache can be reused. Keep names consistent and override only what is needed.

### Beware Configurations That Break the "Slice"

An `@Import` pulling in overly broad configuration, a special `@ComponentScan`, or an application configuration that eagerly initializes many beans can cause `@WebMvcTest` to unintentionally demand a database, remote client, or job scheduler. When the context fails to start, read the **root cause**: missing service bean in the slice, security config, required property, or unintended broad configuration. Do not immediately switch to `@SpringBootTest` just to "make it run," as that changes both the test objective and execution cost.

## 12. Web Slice Tests Do Not Replace Contract/Integration Tests

A green HTTP test only proves what happens **within the loaded scope**, against a mocked service. It does not prove:

- The real service calculates totals properly when shipping fees or discounts change.
- Real transactions and repositories persist data accurately.
- The JSON contract of an external API called by the service remains compatible.
- A real message broker receives events or consumers handle them correctly.
- The production security chain was tested if the test disabled filters.
- Production Spring configuration has no wiring errors among beans outside the slice.

When those guarantees are needed, add **service unit tests**, **repository/data slice tests**, **contract tests**, or appropriate **integration tests**. Do not exaggerate `@WebMvcTest` into "full application testing."

### Web Slice Tests Can Still Be Worth More Than Pure Controller Unit Tests

Conversely, do not discard `@WebMvcTest` merely because you have unit tests calling the controller directly. Bugs such as wrong `@PostMapping`, missing `@Valid`, mismatched JSON fields, wrong `Content-Type`, or missing `@ExceptionHandler` usually **do not show up** when calling a Java method via Mockito.

Coordinating multiple test layers by responsibility gives faster feedback and clearer root causes than forcing one test type to catch every problem.

## 13. Common Errors and Resolutions

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Context fails to build, missing `CheckoutService` | Using `@Mock` instead of a Spring context mock bean; real service excluded from slice. | Use `@MockitoBean` or `@MockBean` per version. |
| Compilation error: cannot resolve `@MockitoBean` | Older Spring Framework or wrong import. | Check version and matching annotation; do not mix imports. |
| Test returns 401/403 even with service stubbed | Security/CSRF/filters block request before controller. | Check security policy; use Spring Security Test or intentional MVC-only scope. |
| Invalid JSON test does not return 400 | Missing `@Valid` or missing Bean Validation implementation. | Check request annotations and validation starter. |
| 503 test returns 500 or fails to map error | Exception handler absent from slice or catching wrong exception type. | Check `@RestControllerAdvice`/`@Import` and exception type. |
| `verify(service)` reports no invocations | Request never reached controller: wrong mapping, validation failed, or security blocked. | Check HTTP status/response first, then verify. |
| Mockito strictness reports unused stubbing | Stub configured, yet request was blocked before reaching service. | Fix request conditions or drop redundant stub; do not add `lenient` indiscriminately. |
| Test is slow, demands DB or secrets | Overly broad configuration imported or unintended full context. | Narrow `@WebMvcTest`, import only necessary MVC components. |
| Multiple beans share an interface | Mock bean override does not uniquely identify target. | Use appropriate qualifier or bean name. |
| Tests share context and interfere with each other | Mutable real singletons, external resources, or unisolated cache configurations. | Avoid stateful test fixtures; check lifecycle and context customization. |

### What Not to Do Just to Make Tests Green

**Never** use `@MockBean` or `@MockitoBean` to mock the controller itself and merely verify the controller was called: real HTTP mapping may go completely untested. **Never** disable all filters if security requirements belong to the contract. **Never** mock every helper/service/repository inside a full application context when your goal is a single controller. **Never** slap `verifyNoMoreInteractions` onto every mock just to assert internal application details.

## 14. Practice Workflow for a New Endpoint

1. **Define the HTTP contract:** e.g., `POST /api/quotes` accepts JSON with `customerId`, `quantity`, `unitPriceVnd`; returns 200 with `quoteId` and `totalVnd` on success.
2. **Identify the SUT of the web test:** the real controller and MVC pipeline; the service is just a collaborator to replace.
3. **Choose `@WebMvcTest(CheckoutController.class)`:** test only the desired slice. `@Import` advice or small configurations only when truly needed.
4. **Register the mock in context:** `@MockitoBean CheckoutService checkoutService`, without confusing it with `@Mock`.
5. **Stub only the scenario:** `when(checkoutService.quote(...)).thenReturn(...)` or `thenThrow(...)`. Do not stub in validation cases that must stop before the service.
6. **Send the request with `MockMvc`:** specify method/path, `Content-Type`, JSON body; verify HTTP status and JSON paths first.
7. **Verify meaningful boundaries:** the service receives the right arguments and is not called on invalid requests; avoid counting every internal call.
8. **Handle security/filters explicitly:** if a request is blocked, determine whether that is intended or outside test scope. Do not disable filters by default.
9. **Write separate tests for the service:** keep business algorithms running for real with mocks/fakes at appropriate dependency boundaries.
10. **Assess refactoring resilience:** if the service implementation changes while the HTTP contract stays the same, the web slice test should stay green.

## 15. Self-Check Exercises

**Exercise 1.** A `@WebMvcTest` fails to start because the controller needs `CheckoutService`. The test declared `@Mock CheckoutService service`. Why is that insufficient?

**Answer:** `@Mock` only creates a Mockito object outside Spring context bean registration. Use `@MockitoBean` (or `@MockBean` in older Spring Boot projects) to supply a bean that Spring can inject into the controller.

**Exercise 2.** A test stubs the service to return `300_000L` and the response returns `300_000L`. Does this prove the real service calculates totals accurately?

**Answer:** No. The web slice test only verifies the controller converts the mocked service response into the right HTTP response. Use a service unit test with real logic to check the calculation.

**Exercise 3.** A request has `quantity = 0`, the controller uses `@Valid @RequestBody`, and the DTO has `@Min(1)`. What is the expected outcome?

**Answer:** With Bean Validation properly configured and the request reaching the controller, Spring MVC should return 400; the mock service is not called. Assert `status().isBadRequest()` and `verifyNoInteractions(service)`.

**Exercise 4.** A POST in `@WebMvcTest` returns 403 before the mock service receives a call. What are the possible causes?

**Answer:** Spring Security/CSRF/filters may block the request. Inspect the security configuration, add appropriate user/token/CSRF test support; only use `@AutoConfigureMockMvc(addFilters = false)` when intentionally testing MVC without filters.

**Exercise 5.** When the service throws `QuoteUnavailableException`, what should the web slice verify?

**Answer:** That the web slice's exception handler translates the exception into the status/JSON published in the API contract—for example 503 and code `QUOTE_UNAVAILABLE`—without necessarily returning the raw technical message.

**Exercise 6.** When should `ArgumentCaptor` be used to check a command built by the controller?

**Answer:** When you need to inspect specific fields or relationships inside the command. For records where all values are known, `verify(service).create(new CreateQuoteCommand(...))` can be shorter.

**Exercise 7.** There are two `RateService` beans of the same type. Does `@MockitoBean RateService rates` automatically know which bean to replace?

**Answer:** Do not rely on guesswork. Use an appropriate qualifier or bean name and explicit configuration to pick the override target.

**Exercise 8.** What is the main difference between `@WebMvcTest` and `@SpringBootTest`?

**Answer:** `@WebMvcTest` creates a context focused on the web layer, making it faster and isolating lower layers; `@SpringBootTest` builds a broader context to test wiring/integration behavior, requiring more beans and configuration.

**Exercise 9.** Why shouldn't you put `verifyNoMoreInteractions(service)` in every web test?

**Answer:** Because that often over-specifies internal implementation details; verify only calls, counts, or arguments that truly belong to the business contract.

**Exercise 10.** When writing a test expecting 400 for a missing `customerId` field, do you need to configure `when(service.quote(...))`?

**Answer:** No, because validation must block before the service. An unused stub can trigger issues with strict stubbing; simply send JSON missing the field, assert 400, and call `verifyNoInteractions(service)`.

## Key Takeaways

**Web slice tests replace dependencies right inside the Spring `ApplicationContext`, not just on the Mockito test class.** Use `@WebMvcTest` to test the real controller and MVC pipeline, `@MockitoBean` (or `@MockBean` per version) to supply mock service beans, and `MockMvc` to send requests and assert statuses/JSON. Keep real service logic in separate unit tests, verify security/filters according to your goal, and `verify` only key business interactions. This separation makes Spring tests fast, properly scoped, and resilient to refactoring.
