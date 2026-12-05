# Unit Testing Tool Logic Decoupled from the Model

In Spring AI, a language model (LLM) can **request** a tool call, but the Java application is what executes the tool and is responsible for data, authorization, errors, and business side effects. A method annotated with `@Tool` does not need to call OpenAI, Ollama, or another provider to be tested. The logic inside the method, the underlying service, and most of the `ToolCallback` contract can all be tested **locally, deterministically, and without a model**.

This lesson belongs to the **Testing** chapter of the `SPRING_AI_TOOL_CALLING` module. The goal is to design and write unit tests for tools using `@Tool`, `FunctionToolCallback`, or `ToolCallback`; verify inputs, outputs, `ToolContext`, permission checks, business rules, and error branches **without depending on non-deterministic LLM responses**. Concerns such as whether the model chooses the right tool, how an advisor orchestrates multiple rounds, or whether a provider returns a valid schema are tested separately at the integration/e2e level.

## 1. Why Test Tool Logic Independently from the Model?

Suppose a user asks: "Quote three SKU-17 products using my company's price list." The model might generate the following request:

```json
{
  "name": "calculateQuote",
  "arguments": {
    "sku": "SKU-17",
    "quantity": 3
  }
}
```

**Choosing the tool name and generating arguments** belong to model behavior. By contrast, rules like "quantity from 1 to 50", pricing for the right tenant, currency, and the total calculation are **Java logic owned by the application**. A proper unit test supplies `QuoteRequest("SKU-17", 3)` directly and verifies the calculation without waiting for a model to construct the request.

| Criterion | Unit test for tool logic | Test backed by a real LLM |
| --- | --- | --- |
| Input | Fixed, constructed by the test | Inferred by the model, can vary |
| Network / API key | Not required | Usually required |
| Speed | Fast, runs frequently in CI | Slower, subject to quota/rate limits |
| Result | Can be asserted precisely in Java | Often requires semantic evaluation |
| Root cause of failure | Easy to isolate to service/callback | Could be prompt, model, network, or tool loop |
| Scope | Logic, validation, authorization, output contract | Tool selection, argument generation, multi-round, groundedness |

**Rule:** only unit test the parts you control; use mocks/fakes for external dependencies. Do not call `chatClient.prompt().call()` or `ChatModel.call(...)` just to verify whether a service multiplies quantity by unit price correctly.

## 2. Three Layers to Separate When Writing Tools

```mermaid
flowchart TD
    A[Model proposes tool call] --> B[ToolCallback / @Tool adapter]
    B --> C[Read ToolContext and check permissions]
    C --> D[QuoteService: validation + business logic]
    D --> E[ProductCatalog port]
    E --> F[(DB / REST / ERP)]
    G[QuoteService unit test] -. calls directly .-> D
    H[@Tool adapter unit test] -. calls directly, mocks service .-> B
    I[Callback contract test] -. JSON + ToolContext .-> B
    J[Integration test] -. fake ChatModel + adapters .-> A
```

Separate responsibilities according to the inward-pointing dependency principle:

1. **Business core/service:** accepts explicit Java types, validates inputs, and computes results; has no dependency on `ChatClient` or how the model produces JSON.
2. **Tool adapter:** declares `@Tool` or builds a `FunctionToolCallback`; extracts the actor from a trusted `ToolContext`; invokes the service; normalizes errors/results for the model.
3. **Orchestration:** `ChatClient`, `ToolCallingAdvisor`, `ToolCallingManager`, memory, and the model call loop. Keep these separate from pure unit tests.

The advantage of this structure: the same `QuoteService` can serve REST APIs, batch jobs, and AI tools with a single business unit test suite, while the tool adapter has a thin test suite covering security context and contracts.

## 3. Self-Contained Domain Example: Quote Calculation

Use Java records and an interface to represent the request, result, and pricing lookup port:

```java
import java.math.BigDecimal;
import java.util.Optional;

public record QuoteRequest(String sku, int quantity) { }

public record Price(BigDecimal unitPrice, String currency) { }

public record QuoteResult(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total,
        String currency) { }

public interface ProductCatalog {
    Optional<Price> findSellablePrice(String tenantId, String sku);
}
```

The `public record` and `public interface` types above are shown together for readability; in a Java project, place each top-level `public` type in a `.java` file with the matching name. If you combine them into a single scratch file, keep only one top-level `public` type.

The service uses only Java and the interface, with no model calls:

```java
import java.math.BigDecimal;

public final class QuoteService {

    private final ProductCatalog catalog;

    public QuoteService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    public QuoteResult calculate(String tenantId, QuoteRequest request) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new SecurityException("Missing authenticated tenant");
        }
        if (request == null || request.sku() == null
                || request.sku().isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (request.quantity() < 1 || request.quantity() > 50) {
            throw new IllegalArgumentException("Quantity must be between 1 and 50");
        }

        Price price = catalog.findSellablePrice(tenantId, request.sku())
                .orElseThrow(() -> new ProductUnavailableException(
                        "Product cannot be quoted"));

        if (price.unitPrice() == null || price.unitPrice().signum() < 0
                || price.currency() == null || price.currency().isBlank()) {
            throw new IllegalStateException("Invalid internal price data");
        }

        BigDecimal total = price.unitPrice()
                .multiply(BigDecimal.valueOf(request.quantity()));

        return new QuoteResult(
                request.sku(), request.quantity(),
                price.unitPrice(), total, price.currency());
    }
}
```

`ProductUnavailableException` is an application-defined business exception, for example:

```java
public final class ProductUnavailableException extends RuntimeException {
    public ProductUnavailableException(String message) {
        super(message);
    }
}
```

This simple example intentionally does **not** yet include discounts, taxes, rounding, or exchange rates. When adding those rules, write independent unit tests for each rule and currency unit convention. Use `BigDecimal` for monetary values; do not convert to `double` and compare with arbitrary tolerances.

## 4. Unit Testing the Happy Path with JUnit 5 + Mockito + AssertJ

Common test dependencies:

```xml
<!-- In a Spring Boot application -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

This starter typically provides JUnit Jupiter, Mockito, and AssertJ through Spring Boot's dependency management. If the project does not use Spring Boot, add the corresponding test libraries and choose consistent versions.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

class QuoteServiceTest {

    @Mock
    private ProductCatalog catalog;

    private AutoCloseable mocks;
    private QuoteService service;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
        service = new QuoteService(catalog);
    }

    @org.junit.jupiter.api.AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }

    @Test
    void calculatesTotalUsingPriceOfAuthenticatedTenant() {
        when(catalog.findSellablePrice("tenant-a", "SKU-17"))
                .thenReturn(Optional.of(
                        new Price(new BigDecimal("125000"), "VND")));

        QuoteResult result = service.calculate(
                "tenant-a", new QuoteRequest("SKU-17", 3));

        assertThat(result.sku()).isEqualTo("SKU-17");
        assertThat(result.quantity()).isEqualTo(3);
        assertThat(result.total()).isEqualByComparingTo("375000");
        assertThat(result.currency()).isEqualTo("VND");

        verify(catalog).findSellablePrice("tenant-a", "SKU-17");
    }
}
```

In the same class, you can replace `MockitoAnnotations.openMocks` with `@ExtendWith(MockitoExtension.class)`; there is no need to combine both. The test above has no `@SpringBootTest`, loads no Spring context, initializes no `ChatClient`, and calls no LLM provider. It accurately verifies both the **calculated result** and the **tenant passed down to the repository**.

## 5. Testing Boundary Values and Failure Paths

A unit test suite with only the happy path does not prove a tool is safe enough. In particular, model-generated data is **untrusted input**; the tool must validate it even when the JSON Schema already describes valid parameters.

### Parameterized test for quantity

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(ints = {-10, -1, 0, 51, 1000})
void rejectsQuantityOutsideAllowedRange(int quantity) {
    QuoteRequest request = new QuoteRequest("SKU-17", quantity);

    assertThatThrownBy(() -> service.calculate("tenant-a", request))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Quantity");

    verifyNoInteractions(catalog);
}
```

In this example, the method resides in the test class from section 4 and uses the `service`/`catalog` fields set up for each test. Do not allow tests to pass invalid input where the service still queries the DB or calls an API before reporting a validation error.

### Missing tenant must be rejected before I/O

```java
@Test
void rejectsMissingTenantBeforeCatalogLookup() {
    assertThatThrownBy(() ->
            service.calculate("", new QuoteRequest("SKU-17", 1)))
        .isInstanceOf(SecurityException.class);

    verifyNoInteractions(catalog);
}
```

### Unavailable product and corrupt price data

```java
@Test
void failsForUnavailableProduct() {
    when(catalog.findSellablePrice("tenant-a", "SKU-404"))
            .thenReturn(Optional.empty());

    assertThatThrownBy(() ->
            service.calculate("tenant-a", new QuoteRequest("SKU-404", 1)))
        .isInstanceOf(ProductUnavailableException.class);

    verify(catalog).findSellablePrice("tenant-a", "SKU-404");
}

@Test
void rejectsNegativePriceFromDependency() {
    when(catalog.findSellablePrice("tenant-a", "SKU-17"))
            .thenReturn(Optional.of(
                    new Price(new BigDecimal("-1"), "VND")));

    assertThatThrownBy(() ->
            service.calculate("tenant-a", new QuoteRequest("SKU-17", 1)))
        .isInstanceOf(IllegalStateException.class);
}
```

Additional scenarios to include: `null` request, empty/whitespace SKU, quantities 1 and 50, `null` unit price, invalid currency, and multiple tenants having the same SKU with different prices. Tests should establish a clear contract: `IllegalArgumentException` is a request error, `ProductUnavailableException` is a business condition, and `IllegalStateException` is abnormal system data.

## 6. Decoupling the @Tool Adapter from Business Logic and Testing It Directly

A method annotated with `@Tool` is still a regular Java method. It can be invoked directly in a unit test without going through `ChatClient`. Keep validation and core calculation rules in the service, letting the adapter do only three things: receive the data passed by the model, verify the trusted context, and delegate to the service.

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public record AuthenticatedActor(String userId, String tenantId) { }

public final class QuoteTools {

    private final QuoteService quoteService;

    public QuoteTools(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @Tool(
            name = "calculateQuote",
            description = "Calculate a read-only quote using the authenticated user's price list")
    public QuoteResult calculateQuote(
            @ToolParam(description = "SKU and quantity to quote")
            QuoteRequest request,
            ToolContext toolContext) {

        if (toolContext == null) {
            throw new SecurityException("Missing tool context");
        }

        Object value = toolContext.getContext().get("actor");
        if (!(value instanceof AuthenticatedActor actor)
                || actor.tenantId() == null
                || actor.tenantId().isBlank()) {
            throw new SecurityException("No authenticated identity present");
        }

        return quoteService.calculate(actor.tenantId(), request);
    }
}
```

`ToolContext` is passed to the tool by the application at execution time. Identity should never be read from model-generated JSON arguments. Spring AI provides the `new ToolContext(Map<String,Object>)` constructor, which is convenient for creating a trusted context in tests.

### Testing the adapter with a mocked service

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ToolContext;

class QuoteToolsTest {

    private final QuoteService service = mock(QuoteService.class);
    private final QuoteTools tools = new QuoteTools(service);

    @Test
    void obtainsTenantFromToolContextNotFromModelArguments() {
        QuoteRequest request = new QuoteRequest("SKU-17", 2);
        QuoteResult expected = new QuoteResult(
                "SKU-17", 2, new BigDecimal("1000"),
                new BigDecimal("2000"), "VND");
        ToolContext context = new ToolContext(Map.of(
                "actor", new AuthenticatedActor("user-1", "tenant-a")));

        when(service.calculate("tenant-a", request))
                .thenReturn(expected);

        QuoteResult actual = tools.calculateQuote(request, context);

        assertThat(actual).isEqualTo(expected);
        verify(service).calculate("tenant-a", request);
        verifyNoMoreInteractions(service);
    }

    @Test
    void rejectsMissingActorWithoutCallingBusinessService() {
        ToolContext context = new ToolContext(Map.of());

        assertThatThrownBy(() ->
                tools.calculateQuote(new QuoteRequest("SKU-17", 2), context))
            .isInstanceOf(SecurityException.class);

        verifyNoInteractions(service);
    }

    @Test
    void rejectsNullContextWithoutCallingBusinessService() {
        assertThatThrownBy(() ->
                tools.calculateQuote(new QuoteRequest("SKU-17", 1), null))
            .isInstanceOf(SecurityException.class);

        verifyNoInteractions(service);
    }
}
```

This is an **adapter unit test**, distinct from the `QuoteService` test: the service is mocked so the calculations do not run. Therefore, assertions focus on the actor/tenant, collaborator invocation count, forwarded data, and rejection when permissions are missing. Conversely, the service test must use a fake/mock port and test the real logic.

### Why also test authorization boundaries?

An actor belonging to tenant A might put tenant B's SKU or order ID in the arguments. The adapter only forwards tenant A down to the service; the service/repository must still filter data by record ownership. The adapter test proves the model **cannot switch tenants by adding an extra field**; subsequent service/repository and integration tests prove the resource boundary is actually enforced.

## 7. Testing FunctionToolCallback Without Calling ChatModel

Sometimes a tool is declared using a lambda or method reference, such as `FunctionToolCallback<I,O>`. Spring AI provides a builder accepting a `Function` or `BiFunction<I,ToolContext,O>`; the callback performs three steps: deserializes JSON input into type `I`, invokes the function, and converts type `O` into a string returned to the model.

You can test **this entire adapter contract** by calling `ToolCallback.call(json, context)` directly. There is no need for a model to emit a tool call.

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;

ToolCallback callback = FunctionToolCallback.builder(
        "calculateQuote",
        (QuoteRequest request, ToolContext context) ->
                quoteTools.calculateQuote(request, context))
    .description("Calculate quote for SKU under authenticated tenant")
    .inputType(QuoteRequest.class)
    .build();
```

An actual contract test that passes JSON:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.Map;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;

class QuoteCallbackTest {

    private final ObjectMapper json = new ObjectMapper();
    private final QuoteService service = mock(QuoteService.class);
    private final QuoteTools tools = new QuoteTools(service);

    private ToolCallback callback() {
        return FunctionToolCallback.builder(
                    "calculateQuote",
                    (QuoteRequest input, ToolContext context) ->
                            tools.calculateQuote(input, context))
                .description("Calculate quote for SKU")
                .inputType(QuoteRequest.class)
                .build();
    }

    @Test
    void deserializesJsonAndSerializesResult() throws Exception {
        QuoteRequest input = new QuoteRequest("SKU-17", 2);
        when(service.calculate("tenant-a", input)).thenReturn(
                new QuoteResult("SKU-17", 2, new BigDecimal("125000"),
                        new BigDecimal("250000"), "VND"));

        ToolContext context = new ToolContext(Map.of(
                "actor", new AuthenticatedActor("user-1", "tenant-a")));

        String result = callback().call(
                "{\"sku\":\"SKU-17\",\"quantity\":2}", context);
        JsonNode node = json.readTree(result);

        assertThat(node.path("sku").asText()).isEqualTo("SKU-17");
        assertThat(node.path("total").decimalValue())
                .isEqualByComparingTo("250000");
        assertThat(node.path("currency").asText()).isEqualTo("VND");
        verify(service).calculate("tenant-a", input);
    }
}
```

This test exercises Spring AI's real parser and result converter while using only a **mock business service**. It uses no `ChatClient`, `ChatModel`, provider keys, or network. For complex JSON DTOs, assert with `JsonNode`/object mapping rather than comparing full raw JSON strings because whitespace, field order, or number formatting can differ across serializer versions.

## 8. Checking Input Schema, Tool Name, and Output Contract

`ToolDefinition` is the contract the model sees: `name()`, `description()`, and `inputSchema()`. Contract tests help catch record renames or annotation changes that cause the model to no longer know the right fields.

```java
import static org.assertj.core.api.Assertions.assertThat;
import com.fasterxml.jackson.databind.JsonNode;

@Test
void publishesExpectedToolDefinition() throws Exception {
    ToolCallback tool = callback();

    assertThat(tool.getToolDefinition().name())
            .isEqualTo("calculateQuote");
    assertThat(tool.getToolDefinition().description())
            .contains("quote");

    JsonNode schema = json.readTree(
            tool.getToolDefinition().inputSchema());

    assertThat(schema.path("type").asText()).isEqualTo("object");
    assertThat(schema.path("properties").has("sku")).isTrue();
    assertThat(schema.path("properties").has("quantity")).isTrue();
}
```

This example sits inside the `QuoteCallbackTest` class from section 7. For a method with two Java parameters, the schema can differ from a single `QuoteRequest` DTO even if the tool name is the same; always test the **actual adapter API being published**. Avoid byte-for-byte assertions on the entire schema string if you only care about field names, required/optional flags, and types.

If a field is optional, you can use `@ToolParam(required = false)` in the tool method. Unit/contract tests should verify it is not mistakenly added to the `required` list; additionally, you must test runtime behavior with the field omitted and with `null` values. JSON Schema only guides the model when generating arguments—it **does not replace backend validation/authorization**.

### Schema changes must be intentional

For example, changing `quantity` from `int` to `String` alters the JSON Schema and can break older prompts or tool examples. Maintain a versioned set of JSON fixtures for critical contracts (required, optional, enum, date/time, currency) and test them before release. These schema compatibility checks belong to **contract tests**, not LLM tool-selection tests.

## 9. MethodToolCallback Can Also Be Tested Directly

When using method tools programmatically, Spring AI creates a `MethodToolCallback` from a Java method. Testing this callback also requires no `ChatClient`:

```java
import java.lang.reflect.Method;
import java.util.Map;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinitions;
import org.springframework.ai.tool.method.MethodToolCallback;

QuoteTools tools = new QuoteTools(quoteService);
Method method = QuoteTools.class.getMethod(
        "calculateQuote", QuoteRequest.class, ToolContext.class);

ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(ToolDefinitions.builder(method).build())
        .toolMethod(method)
        .toolObject(tools)
        .build();

String result = callback.call(
        "{\"request\":{\"sku\":\"SKU-17\",\"quantity\":2}}",
        new ToolContext(Map.of(
                "actor", new AuthenticatedActor("user-1", "tenant-a"))));
```

This pattern **illustrates the contract**: the JSON for the method tool in this example has a wrapper parameter named `request`, whereas `FunctionToolCallback` with `inputType(QuoteRequest.class)` receives `sku`/`quantity` at the root level. To avoid confusion, tests should inspect the actual schema from `callback.getToolDefinition().inputSchema()` and craft JSON fixtures matching that schema; how the generator names parameters depends on compilation metadata and annotations.

If a method already has `@Tool`, you can also convert tool objects into callbacks via the `ToolCallbacks.from(...)` utility (used by Spring AI when registering POJOs with `ChatClient`). Regardless of how it is built, test the **exact entry point the application publishes**; calling a Java method directly and calling a JSON callback are two different test levels.

**Testing limitation:** calling the callback directly proves JSON → Java arguments → service → JSON result in a single invocation. It does not prove the model will select the right tool or that `ToolCallingAdvisor` will maintain history properly across multiple rounds; that is the job of integration tests.

## 10. Malformed JSON, Unknown Fields, and Null Must Be Tested as Untrusted Input

Models can produce malformed JSON, missing fields, wrong types, or out-of-bounds values. A safe tool must return a controlled error without querying data or producing side effects before validation.

| Input scenario | What the test must clarify |
| --- | --- |
| `{"sku":"SKU-17","quantity":2}` | DTO is parsed and service receives the exact data |
| `{"sku":"","quantity":2}` | Service validation rejects it, catalog is not called |
| `{"sku":"SKU-17","quantity":0}` | Quantity rule rejects it |
| Missing `quantity` | For primitive `int`, some parsers may default to 0; service must still reject it |
| `"quantity":"abc"` | Deserialization fails, business service does not run |
| Truncated or invalid JSON | Callback reports error; model-facing response does not leak parser stack traces |
| `null`/missing `sku` | Catalog is not queried with an empty SKU |
| Field like `"tenantId":"tenant-b"` | Model-supplied tenant is never used to access data |
| Unknown extra field | Clarify reject vs. ignore policy and test against the configured parser |

Example malformed JSON test for the callback from section 7:

```java
@Test
void invalidJsonDoesNotCallBusinessService() {
    ToolContext context = new ToolContext(Map.of(
            "actor", new AuthenticatedActor("user-1", "tenant-a")));

    assertThatThrownBy(() ->
            callback().call("{\"sku\":\"SKU-17\",\"quantity\":", context))
        .isInstanceOf(RuntimeException.class);

    verifyNoInteractions(service);
}
```

This test only asserts the general callback-level contract: invalid JSON is rejected before calling the service. The exact exception type may be a `ToolExecutionException` wrapper depending on the callback/version; if the application relies on specific error codes, also test the configured `ToolExecutionExceptionProcessor` rather than coupling tests to every Jackson message string.

**Do not confuse JSON Schema validity with server-side validation.** Schema guides the model in generating arguments and can be checked before dispatch, but rules depending on tenant, resource ownership, quotas, or current values must still be enforced in the service.

## 11. Testing the Error Path Separately with ToolExecutionExceptionProcessor

In Spring AI, when callback execution fails, `ToolExecutionException` is passed to `ToolExecutionExceptionProcessor`. The processor can return a string as the tool response or rethrow the exception to the caller. When testing service logic, assert business exceptions directly; when testing the policy for generating messages back to the model, test the processor **separately**.

An illustrative application processor:

```java
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;

public final class SafeToolErrorProcessor
        implements ToolExecutionExceptionProcessor {

    @Override
    public String process(ToolExecutionException exception) {
        if (exception.getCause() instanceof ProductUnavailableException) {
            return "{\"code\":\"PRODUCT_UNAVAILABLE\","
                    + "\"message\":\"Cannot quote this product.\"}";
        }
        return "{\"code\":\"INTERNAL_ERROR\","
                + "\"message\":\"Unable to complete the request.\"}";
    }
}
```

Test without a manager or model:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;

class SafeToolErrorProcessorTest {

    private final SafeToolErrorProcessor processor =
            new SafeToolErrorProcessor();

    private final ToolDefinition definition = ToolDefinition.builder()
            .name("calculateQuote")
            .description("Calculate quote")
            .inputSchema("{\"type\":\"object\"}")
            .build();

    @Test
    void convertsBusinessErrorToStableCode() {
        var failure = new ToolExecutionException(
                definition, new ProductUnavailableException("hidden details"));

        String result = processor.process(failure);

        assertThat(result).contains("PRODUCT_UNAVAILABLE");
        assertThat(result).doesNotContain("hidden details");
    }

    @Test
    void hidesUnexpectedCauseMessage() {
        var failure = new ToolExecutionException(
                definition, new IllegalStateException(
                        "db.internal:5432 password=secret"));

        String result = processor.process(failure);

        assertThat(result).contains("INTERNAL_ERROR");
        assertThat(result).doesNotContain("db.internal", "password=secret");
    }
}
```

The processor above is only an example of returning safe messages. In a real system, certain exceptions such as authorization failures, critical system errors, or errors unsuitable to send back to the model must be **rethrown** instead of returning a string. Spring AI's default configuration may forward `RuntimeException.getMessage()` to the model; to protect internal data, configure a safe processor and test both **return vs. throw** choices.

Note that a processor unit test does not prove `DefaultToolCallingManager` actually invoked the processor. Testing the interaction among callback, manager, and conversation history belongs to component/integration tests.

## 12. Testing Tools with Side Effects: Do Not Confuse "Called" with "Committed"

A read-only tool like `calculateQuote` can usually be unit tested safely with a mocked catalog. Write tools such as `cancelOrder`, `refundOrder`, or `sendEmail` must be designed so tests never transfer money, delete records, or send real emails.

Example flow:

```mermaid
flowchart LR
    A[Model proposes refund] --> B[Tool adapter]
    B --> C[Check actor/tenant]
    C --> D[RefundPolicy + approval state]
    D --> E{Allowed?}
    E -- No --> F[Return error / await confirmation]
    E -- Yes --> G[Command service]
    G --> H[Idempotency + transaction/outbox]
    H --> I[External payment gateway]
```

In unit tests, mock `RefundPolicy`, `ApprovalStore`, and `RefundCommandPort` to verify:

- `RefundCommandPort` is never called when permissions are missing, approval is expired, data is invalid, or the amount exceeds limits.
- After valid approval, the command is called with the exact server-stored actor, order ID, and amount—not from fields supplied by the model.
- Exceptions from the command are classified properly; never report success when an external service times out.
- Retries with the same action ID go through the idempotency policy; unit tests verify the service uses the right key.

Example assertion:

```java
@Test
void doesNotIssueRefundWhenApprovalIsMissing() {
    when(approvalStore.find("draft-1")).thenReturn(Optional.empty());

    assertThatThrownBy(() ->
            refundActionService.execute("draft-1", authenticatedActor))
        .isInstanceOf(ApprovalRequiredException.class);

    verifyNoInteractions(refundCommandPort);
}
```

`RefundActionService`, `ApprovalStore`, `RefundCommandPort`, `ApprovalRequiredException`, and `authenticatedActor` are illustrative fixture/domain APIs, not classes provided by Spring AI. This test verifies the **rejection path**; it does not by itself prove the atomicity of idempotency mechanisms, locking, or exactly-once behavior under concurrent requests.

Properties such as idempotency key unique constraints, optimistic locking, transactional outbox, and recovery when the gateway has committed but the response is lost must be verified by integration/concurrency tests against a database and controllable fake server. **Never use mocks to prove a database transaction actually rolled back.**

## 13. Controlling Time, IDs, and Random Data

Unit tests must produce the same output on every run. The following make tests flaky if accessed directly from uncontrolled sources:

| Non-deterministic source | How to decouple from logic |
| --- | --- |
| `Instant.now()`, `LocalDate.now()` | Inject `Clock` |
| `UUID.randomUUID()` | Inject an `IdGenerator` interface |
| Random values | Inject `RandomGenerator` or a fixed seed |
| Network latency | Mock/fake gateway, no real network calls |
| CI machine timezone/locale | Explicitly specify `ZoneId` and `Locale` |
| Live exchange rates or product prices | Fake `ExchangeRatePort` / `ProductCatalog` |
| Shared real cache/global DB | Use an in-memory fake whose state resets per test |

Example policy stating an order is eligible for return within 30 days of delivery:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public final class ReturnWindowPolicy {

    private final Clock clock;

    public ReturnWindowPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean canRequestReturn(Instant deliveredAt) {
        if (deliveredAt == null) {
            return false;
        }
        Instant deadline = deliveredAt.plus(30, ChronoUnit.DAYS);
        return !Instant.now(clock).isAfter(deadline);
    }
}
```

Completely deterministic test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void acceptsReturnExactlyAtDeadlineAndRejectsAfterIt() {
    Instant now = Instant.parse("2026-11-27T00:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    ReturnWindowPolicy policy = new ReturnWindowPolicy(clock);

    Instant exactlyThirtyDaysAgo = Instant.parse("2026-10-28T00:00:00Z");
    Instant thirtyDaysAndOneSecondAgo =
            Instant.parse("2026-10-27T23:59:59Z");

    assertThat(policy.canRequestReturn(exactlyThirtyDaysAgo)).isTrue();
    assertThat(policy.canRequestReturn(thirtyDaysAndOneSecondAgo)).isFalse();
}
```

This example defines **30 × 24 hours** using `ChronoUnit.DAYS` on `Instant`; if business rules specify 30 calendar days in the Vietnam time zone, the calculation needs `LocalDate`/`ZoneId.of("Asia/Ho_Chi_Minh")` and boundary-date tests. Never silently change time semantics just to make tests easier to write.

## 14. Choosing a Fake, Stub, Mock, or Spy?

Not every dependency needs Mockito. In many cases, an in-memory fake makes tests easier to read and less coupled to implementation details.

| Test double | Example | When appropriate |
| --- | --- | --- |
| Stub | `catalog.findSellablePrice(...)` returns a fixed price | Need to supply input data for a branch |
| Mock | `verify(refundCommandPort, never()).refund(...)` | Need to prove a collaborator was or was not called |
| Fake | `InMemoryProductCatalog` using a `Map` keyed by tenant/SKU | Many data lookup cases without needing a real DB |
| Spy | Observing a real object | Only when necessary; easily couples tests to implementation |
| Contract fixture | JSON tool arguments + expected schema | Verifying adapter compatibility |

Pure Java fake example:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryProductCatalog implements ProductCatalog {

    private final Map<String, Price> rows = new HashMap<>();

    void put(String tenantId, String sku, Price price) {
        rows.put(tenantId + ":" + sku, price);
    }

    @Override
    public Optional<Price> findSellablePrice(String tenantId, String sku) {
        return Optional.ofNullable(rows.get(tenantId + ":" + sku));
    }
}
```

Testing tenant isolation with the fake:

```java
@Test
void usesSeparatePricesForSameSkuInDifferentTenants() {
    var catalog = new InMemoryProductCatalog();
    catalog.put("tenant-a", "SKU-17", new Price(
            new BigDecimal("100"), "VND"));
    catalog.put("tenant-b", "SKU-17", new Price(
            new BigDecimal("300"), "VND"));
    var service = new QuoteService(catalog);

    QuoteResult forA = service.calculate(
            "tenant-a", new QuoteRequest("SKU-17", 2));
    QuoteResult forB = service.calculate(
            "tenant-b", new QuoteRequest("SKU-17", 2));

    assertThat(forA.total()).isEqualByComparingTo("200");
    assertThat(forB.total()).isEqualByComparingTo("600");
}
```

This fake does not replace testing SQL row-level security or how real queries filter tenants. It only proves that the service accepts the tenant and computes over the data provided by the port. If you need to prove the DB blocks cross-tenant access at the query level, run a repository integration test.

## 15. Do Not Boot the Entire Spring Context for Unit Tests

A tool-logic unit test generally does not need:

- `@SpringBootTest` or `@WebFluxTest`.
- `ChatClient`/`ChatModel` beans.
- API keys, model names, or token quotas.
- Vector databases, MCP servers, JPA databases, or Docker.
- Real prompt templates and natural-language explanations.

Simply instantiate Java objects via constructors and supply test doubles at the ports. When a method uses `@Tool` or `@ToolParam`, those annotations do not prevent it from being called directly as a Java method.

### Cases that require a Spring test context

Not everything should be unit tested. For example, when you need to ensure Spring Boot wires `ToolCallbackProvider` properly, the Spring Security filter chain takes effect, `@Transactional` actually works, or configuration properties bind accurately, use a properly scoped integration/slice test.

Pure Java business service tests answer: **"Are these pricing rules correct?"**. Callback contract tests answer: **"Is tool input JSON mapped to the right Java method and does the output match the schema?"**. An integration test with a fake model answers: **"Do `ToolCallingManager` and the advisor dispatch results across multiple rounds properly?"**. Only an e2e test with a real provider verifies: **"Does the model select the expected tool and arguments for a specific prompt?"**.

## 16. When Is a Fake ChatModel Needed and When Not?

Testing with a fake or mock `ChatModel` is the next step, **not a prerequisite for unit testing tool logic**. A fake model can emit an `AssistantMessage` containing a fixed tool call, then answer on the next round; the test verifies `ToolCallingAdvisor` creates a `ToolResponseMessage` with the matching ID, invokes the callback once, and sends the history back to the model.

```text
Unit: QuoteService.calculate(...)             -> no Spring AI model
Unit: QuoteTools.calculateQuote(...)           -> no ChatClient
Contract: ToolCallback.call(json, context)     -> Spring AI adapter, no model
Component: Fake ChatModel + ToolCallingAdvisor -> verifies dispatch/history
Integration: JDBC/HTTP/MCP test service        -> verifies real dependencies or fake server
E2E: Real LLM provider + ChatClient            -> verifies model tool selection/prompt
```

In Spring AI 2.x, `ChatClient` uses `ToolCallingAdvisor` to orchestrate the tool loop; calling `ChatModel.call(...)` directly only returns a raw response with tool calls and does not execute callbacks automatically. Do not write a test using `ChatModel` and conclude callbacks ran via the model; verify the exact API entry point and which component owns execution.

With a fake model, you can verify each step **deterministically** using simulated responses without needing a live model. However, that tests **orchestration**, and should not replace unit tests for business logic.

## 17. Minimum Testing Matrix for a Safe Tool

| Group | Scenario | Key assertion | Test level |
| --- | --- | --- | --- |
| Happy path | Valid SKU, tenant price, quantity 2 | Correct total, correct currency | Service unit |
| Boundary values | Quantity 1, 50; 0, 51 | Boundaries accepted/rejected properly | Service unit |
| Null/missing | Empty SKU, null request | Stops before I/O port | Service unit |
| Permissions | ToolContext missing actor | Rejected, service not called | Adapter unit |
| Tenant | Actor A queries shared SKU | Accessed only under tenant A | Adapter/service unit |
| Corrupt data | Negative price, missing product | Expected error type/code | Service unit |
| JSON | Malformed JSON | Callback does not call service | Callback contract |
| Schema | Renamed field or required flag | Schema test detects drift | Callback contract |
| Serialization | Output record | JSON result contains exact values | Callback contract |
| Error processor | Exception with internal details | Safe response, no leaked secrets | Processor unit |
| Side effect | Not yet approved | Command port not called | Service unit |
| Idempotency | Retry same action | Not executed twice | Unit + integration |
| Concurrency | Two concurrent approvals | Only one transaction/command succeeds | Integration |
| History | Batch of multiple tool calls | Matching IDs and result ordering | Fake-model component |
| Prompt/tool choice | Model generates right tool | Quality across evaluation dataset | E2E/evaluation |

You do not need to put every branch into a single 1,000-line class. Split by unit of responsibility such as `QuoteServiceTest`, `QuoteToolsTest`, `QuoteCallbackTest`, `SafeToolErrorProcessorTest`, and separate component/integration tests. That way, when a test fails, you can pinpoint the exact layer to fix.

## 18. Common Mistakes That Make Tool Unit Tests Low-Value

| Mistake | Problem | Fix |
| --- | --- | --- |
| Running a real LLM to verify math | Slow, flaky, hard to isolate failures | Test the service directly with fixed inputs |
| Mocking the very service under test | No real logic runs | Mock dependency ports, never mock the SUT |
| Only asserting `assertNotNull(result)` | Misses wrong totals or wrong tenants | Assert fields, values, and collaborator behavior |
| Asserting raw JSON string by field order | Fails pointlessly due to serialization differences | Parse JSON into `JsonNode`/DTO |
| Trusting JSON Schema to protect business logic | Schema only describes inputs, has no awareness of permissions | Validate inside service/transaction |
| Taking tenant from model's request | Could query the wrong account | Read from authenticated `ToolContext` |
| Calling live APIs directly in unit tests | Depends on network, quotas, and secrets | Mock/fake gateway; use separate integration tests |
| Using unfixed `LocalDate.now()`/random | Fails depending on time or timezone | Inject `Clock`/ID generator |
| Asserting Jackson/driver messages | Easily breaks on version upgrades | Test error codes and message safety |
| Using mocks to "prove" transactions | Mocks do not create real transactions | Database integration tests |
| Skipping side-effect negative paths | Tool could execute without authorization | `verifyNoInteractions(commandPort)` |
| Booting Spring context for every case | Heavy CI runs, harder debugging | Plain Java unit tests with constructor injection |

## 19. Workflow for Adding a New Tool to CI

1. Define DTOs and business rules without depending on an LLM.
2. Extract repositories, HTTP/MCP clients, clocks, and side-effect gateways into interfaces/ports.
3. Write unit tests for happy paths, edge cases, business errors, and permission boundaries.
4. Create `@Tool` or `FunctionToolCallback` as a thin adapter; test directly with a test-constructed trusted context.
5. Add contract tests for `ToolDefinition` (name, description, input schema) and `call(json, ToolContext)`.
6. Test exception mapping so the model only receives safe messages.
7. For write tools, test deny/approval/idempotency at the service level and leave transactions/concurrency to integration tests.
8. Next, use a fake model to verify dispatch and history; only then run evaluations against a real LLM if needed.
9. Maintain versioned fixtures whenever schemas or error codes change.
10. Run the unit suite in CI on every code change; isolate network/LLM-dependent tests in an appropriate pipeline.

**Conclusion:** the model only proposes an action; calculations, access control, and side effects must belong to the Java system. Therefore, the highest-value unit test for a tool is one **without a model**: feed explicit inputs into the service/adapter, verify outputs and interactions, and ensure invalid inputs are rejected with no unintended operations. Once this layer is solid, the team can use fake models, integration tests, and LLM evaluations to verify Spring AI's multi-round orchestration quality.

## References

- [Spring AI 2.1 — Tool Calling: definitions, JSON schema, context, and errors](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ChatModel Tool Calling and manual tool loop](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI — ToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring AI — MethodToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallback.html)
- [Spring AI — FunctionToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/function/FunctionToolCallback.html)
- [Spring AI — ToolContext API](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/chat/model/ToolContext.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Mockito — Reference](https://site.mockito.org/)
- [AssertJ — Fluent assertions](https://assertj.github.io/doc/)
