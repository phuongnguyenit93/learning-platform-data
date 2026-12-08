# Testing Routing, Data Binding, and Input Validation

In a web application built on the **MODEL_VIEW_CONTROLLER (MVC)** architecture, the Controller is the boundary that accepts HTTP requests and dispatches them to the right use cases. A request must route to the right handler, data from the URL or body must bind to the right parameters, values must convert to the right types, and invalid inputs must be rejected according to the designed contract.

Testing these concerns catches bugs before they surface in the UI or corrupt business data. A wrong route can serve the wrong page; a misbound parameter can drop a query filter; an unhandled conversion failure can turn into an HTTP 500; and a DTO accepting unintended fields can open a mass-assignment vulnerability.

This lesson focuses on testing routing, data binding, and validation in Spring MVC. Topics include route mapping, path/query/form/body binding, data types and formatting, HTTP errors, `MockMvc`, controller slice tests, integration tests, and essential security checks.

## 1. What needs to be tested at the MVC boundary

An HTTP request passes through multiple steps before the Controller invokes the application layer:

```mermaid
flowchart TD
    A[HTTP request] --> B[Handler mapping]
    B --> C{Handler found?}
    C -- No --> X[404 or appropriate mapping error]
    C -- Yes --> D[Check method, params, headers, content type]
    D --> E[Bind path/query/form/body]
    E --> F[Conversion and validation]
    F --> G{Valid input?}
    G -- No --> H[BindingResult or exception]
    H --> I[HTTP error / render form]
    G -- Yes --> J[Controller calls use case]
    J --> K[Response / View]
```

Main test categories:

| Category | Question to verify | Example |
|---|---|---|
| Routing | Do the URL and HTTP method pick the right handler? | `GET /orders/42` invokes the detail handler |
| Mapping conditions | Are `params`, `headers`, `consumes`, `produces` enforced? | JSON endpoint rejects XML if unsupported |
| Binding | Does data from path, query, form, or body land in the right parameters? | `page=2` binds to integer `2` |
| Conversion | Are strings converted accurately to UUID, enum, date, or numbers? | Malformed date returns 400 |
| Validation | Are input constraints enforced? | Blank title is rejected |
| Error handling | Are errors mapped to appropriate statuses and payloads? | Order not found returns 404 |
| Security | Can forged requests bypass CSRF, authentication, or authorization? | Unauthorized user receives 403 |

HTTP boundary testing does not replace Domain Model or Application Service testing. Each layer must test its own responsibilities.

## 2. Baseline Controller example for testing

Suppose an order management application exposes endpoints to list, view details, and create orders. The Controller might look like this:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderQueryService queryService;
    private final CreateOrderUseCase createOrder;

    OrderController(
            OrderQueryService queryService,
            CreateOrderUseCase createOrder) {
        this.queryService = queryService;
        this.createOrder = createOrder;
    }

    @GetMapping
    Page<OrderSummaryResponse> search(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return queryService.search(status, page, size);
    }

    @GetMapping("/{id}")
    OrderDetailResponse detail(@PathVariable UUID id) {
        return queryService.getDetail(id);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDetailResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderDetailResponse created = createOrder.create(request);
        return ResponseEntity
                .created(URI.create("/api/orders/" + created.id()))
                .body(created);
    }
}
```

The `OrderQueryService`, `CreateOrderUseCase`, and response DTO types are illustrative. In real projects, routes and return types must follow the application's API contract. The goal of this example is to highlight what tests need to observe: mapping, binding, validation, use case invocations, and responses.

Request DTO:

```java
public record CreateOrderRequest(
        @NotBlank
        @Size(max = 120)
        String reference,

        @NotEmpty
        List<@Valid CreateOrderLineRequest> lines
) {}

public record CreateOrderLineRequest(
        @NotNull
        UUID productId,

        @Min(1)
        @Max(1000)
        int quantity
) {}
```

Tests must verify valid requests as well as missing, mistyped, or out-of-bounds values.

## 3. Testing routing (route mapping)

Routing determines which Controller method handles an incoming request. In Spring MVC, annotations such as `@RequestMapping`, `@GetMapping`, `@PostMapping`, `@PutMapping`, `@PatchMapping`, and `@DeleteMapping` define mapping conditions.

A route can depend on:

- Path: `/orders/{id}`.
- HTTP method: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`.
- Query parameters: `?view=compact`.
- Headers: `Accept`, `X-API-Version`.
- Content type: `Content-Type: application/json`.
- Supported response media types via `produces`.

### Verifying exact path and method

```java
@WebMvcTest(OrderController.class)
class OrderControllerRoutingTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderQueryService queryService;

    @MockitoBean
    CreateOrderUseCase createOrder;

    @Test
    @WithMockUser
    void getOrderByIdRoutesToDetailHandler() throws Exception {
        UUID id = UUID.fromString("d6d3c3d7-7b5d-4b87-8c2b-6f1d3f0f4b10");
        given(queryService.getDetail(id)).willReturn(
                new OrderDetailResponse(id, "ORD-42", "PAID"));

        mockMvc.perform(get("/api/orders/{id}", id)
                        .accept(MediaType.APPLICATION_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(id.toString()))
                .andExpect(jsonPath("$.reference").value("ORD-42"));

        then(queryService).should().getDetail(id);
    }
}
```

This example uses `@MockitoBean` from recent Spring Framework releases. In older Spring Boot/Spring Framework versions, use `@MockBean` as supported by your version. The test verifies the request reaches the right handler via the response and service invocation.

### Testing unsupported HTTP methods

If an endpoint only declares `GET`, sending `POST` or another unsupported method to the same path typically returns `405 Method Not Allowed` when the path matches but the method does not. Test this to ensure endpoints do not accidentally accept out-of-contract methods.

```java
@Test
@WithMockUser
void unsupportedMethodReturns405() throws Exception {
    mockMvc.perform(delete("/api/orders/{id}", UUID.randomUUID())
                    .with(csrf()))
            .andExpect(status().isMethodNotAllowed());
}
```

Exact outcomes can be affected by security filters or custom exception handlers. If security blocks the request before handler mapping runs, the status may differ; tests should reflect the real application setup.

### Static routes vs. parameterized routes

Routes such as `/orders/search` and `/orders/{id}` can conflict if mappings are not cleanly designed. Test paths prone to collision:

```java
@GetMapping("/search")
OrderSearchResponse search(@RequestParam String q) { ... }

@GetMapping("/{id}")
OrderDetailResponse detail(@PathVariable UUID id) { ... }
```

Tests should verify `/search` hits the search handler and that invalid IDs are not mishandled as an order lookup. In Spring MVC, path-matching rules and type conversion determine the outcome; never rely on assumptions about method declaration order.

## 4. Testing mapping conditions

Spring MVC lets you narrow handlers by query parameters, headers, `consumes`, and `produces`. These conditions are part of the route contract and deserve dedicated tests.

### Mapping by query parameter

```java
@GetMapping(value = "/report", params = "format=summary")
ReportSummary summary() { ... }
```

Test:

```java
mockMvc.perform(get("/api/orders/report")
        .param("format", "summary"))
    .andExpect(status().isOk());
```

If the parameter is missing or carries another value, a request failing the mapping condition may return 400 or 404 depending on configuration and remaining mappings. Assert the actual expected response rather than hardcoding an arbitrary status that mismatches the application.

### Mapping by headers and content negotiation

```java
@GetMapping(value = "/export", produces = MediaType.APPLICATION_JSON_VALUE)
OrderExportResponse exportJson() { ... }

@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
void importJson(@RequestBody ImportOrdersRequest request) { ... }
```

Scenarios to verify:

| Request | Expected outcome |
|---|---|
| `Accept: application/json` | JSON response matching schema |
| `Accept` incompatible with `produces` | `406 Not Acceptable` if no matching representation exists |
| `Content-Type: application/json` | Body parsed by JSON message converter |
| `Content-Type: text/plain` sent to JSON-only endpoint | `415 Unsupported Media Type` if no matching converter/mapping exists |
| Valid API version header | Handler/representation matches requested version |

Example:

```java
@Test
@WithMockUser
void rejectsUnsupportedContentType() throws Exception {
    mockMvc.perform(post("/api/orders")
            .with(csrf())
            .contentType(MediaType.TEXT_PLAIN)
            .content("not-json"))
        .andExpect(status().isUnsupportedMediaType());

    then(createOrder).shouldHaveNoInteractions();
}
```

If the application defines a custom exception handler, assert the error response structure as well.

## 5. Testing PathVariable binding

`@PathVariable` extracts data from a URI path segment. Tests must verify:

- Valid values convert to the expected type.
- Unparseable values yield the appropriate error.
- Missing segments or malformed URLs do not invoke use cases.
- IDs are passed accurately without truncation or parameter mix-ups.

Example with UUID:

```java
@Test
@WithMockUser
void invalidUuidDoesNotCallQueryService() throws Exception {
    mockMvc.perform(get("/api/orders/not-a-uuid"))
            .andExpect(status().isBadRequest());

    then(queryService).shouldHaveNoInteractions();
}
```

By default, Spring MVC maps path variable conversion failures to 400. If the application defines custom converters or exception handlers, test the agreed convention.

For numeric IDs, watch for overflow and negative numbers. For UUIDs, watch for malformed strings. For slugs, clearly define allowed characters and normalization rules.

## 6. Testing RequestParam binding

`@RequestParam` reads values from the query string or form parameters. Attributes to test include `required`, `defaultValue`, data types, and multi-valued parameters.

Example:

```java
@GetMapping
Page<OrderSummaryResponse> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size) {
    return queryService.search(status, page, size);
}
```

Testing defaults and explicit query values:

```java
@Test
@WithMockUser
void usesDefaultPageAndSize() throws Exception {
    given(queryService.search(null, 0, 20))
            .willReturn(Page.empty());

    mockMvc.perform(get("/api/orders"))
            .andExpect(status().isOk());

    then(queryService).should().search(null, 0, 20);
}

@Test
@WithMockUser
void bindsQueryParameters() throws Exception {
    given(queryService.search(OrderStatus.PAID, 2, 10))
            .willReturn(Page.empty());

    mockMvc.perform(get("/api/orders")
                    .param("status", "PAID")
                    .param("page", "2")
                    .param("size", "10"))
            .andExpect(status().isOk());

    then(queryService).should().search(OrderStatus.PAID, 2, 10);
}
```

### Wrong types and missing parameters

If `page=abc`, conversion to `int` fails. If a `required=true` parameter is absent, Spring MVC returns 400. Tests must verify failures do not invoke the service with unintended default values.

```java
@Test
@WithMockUser
void rejectsNonNumericPage() throws Exception {
    mockMvc.perform(get("/api/orders").param("page", "abc"))
            .andExpect(status().isBadRequest());

    then(queryService).shouldHaveNoInteractions();
}
```

Beyond conversion, test business boundaries on pagination. `page=-1` converts cleanly to an integer yet is still invalid. `size=1000000` is a valid integer that can overload the system. Enforce and test these bounds at the Controller boundary or application layer per contract.

## 7. Testing Form Data and ModelAttribute

In server-rendered applications, `@ModelAttribute` typically binds request parameters into a Form Object. Tests must confirm form fields bind properly, validation errors are preserved, and the View receives those errors.

Form object:

```java
public class UpdateProfileForm {
    @NotBlank
    @Size(max = 80)
    private String displayName;

    @Email
    @NotBlank
    private String email;

    // Getters and setters for data binding.
}
```

Controller:

```java
@Controller
class ProfileController {

    private final ProfileService profileService;

    ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @PostMapping("/profile")
    String update(
            @Valid @ModelAttribute("form") UpdateProfileForm form,
            BindingResult errors,
            Model model) {

        if (errors.hasErrors()) {
            return "profile/edit";
        }

        profileService.update(form);
        return "redirect:/profile";
    }
}
```

Validation error test:

```java
@WebMvcTest(ProfileController.class)
class ProfileControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    ProfileService profileService;

    @Test
    @WithMockUser
    void invalidFormReturnsEditViewAndKeepsFieldErrors() throws Exception {
        mockMvc.perform(post("/profile").with(csrf())
                .param("displayName", "")
                .param("email", "not-an-email"))
            .andExpect(status().isOk())
            .andExpect(view().name("profile/edit"))
            .andExpect(model().attributeHasFieldErrors(
                    "form", "displayName", "email"));

        then(profileService).shouldHaveNoInteractions();
    }
}
```

For valid submissions, verify the service receives the bound data accurately and the Controller redirects per contract. Do not assert only the view name; inspect the use case invocation to catch swapped or dropped fields.

### BindingResult must be positioned right after the validated parameter

With `@Valid` or `@Validated`, `BindingResult` must immediately follow the validated parameter for the Controller to handle errors itself. Misplacing it causes Spring to throw an exception instead of entering the error-handling branch. This is a handler-signature defect that MVC tests catch immediately.

## 8. Testing JSON RequestBody binding

For JSON APIs, `@RequestBody` uses a message converter to deserialize the body into a DTO. Tests must verify:

- Valid JSON payloads deserialize cleanly.
- Missing or `null` fields are handled by validation.
- Type mismatches in JSON produce a body-reading error.
- Unsupported `Content-Type` headers are rejected.
- Fields outside the DTO cannot mutate internal state.
- Success responses have the right status, headers, and JSON schema.

Example:

```java
    @Test
    @WithMockUser
    void createsOrderFromValidJson() throws Exception {
    UUID id = UUID.fromString("d6d3c3d7-7b5d-4b87-8c2b-6f1d3f0f4b10");
    given(createOrder.create(any(CreateOrderRequest.class)))
            .willReturn(new OrderDetailResponse(id, "ORD-42", "DRAFT"));

    mockMvc.perform(post("/api/orders").with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "reference": "ORD-42",
                  "lines": [
                    {
                      "productId": "d6d3c3d7-7b5d-4b87-8c2b-6f1d3f0f4b10",
                      "quantity": 2
                    }
                  ]
                }
                """))
        .andExpect(status().isCreated())
        .andExpect(header().string(
                HttpHeaders.LOCATION, "/api/orders/" + id))
        .andExpect(jsonPath("$.reference").value("ORD-42"));

    then(createOrder).should().create(any(CreateOrderRequest.class));
    }
```

Text blocks require Java 15 or newer. On older Java versions, use regular strings or fixture files. There is no need to test Jackson's internal mechanics; verify the deserialization contract and application outcome.

### Malformed request bodies

Examples include passing a non-UUID string into a UUID field or sending unclosed JSON braces. These normally trigger `HttpMessageNotReadableException` and a 400 response. Tests should confirm the service is not invoked and the error response omits stack traces.

```java
@Test
@WithMockUser
void malformedJsonReturns400() throws Exception {
    mockMvc.perform(post("/api/orders").with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"reference\":"))
        .andExpect(status().isBadRequest());

    then(createOrder).shouldHaveNoInteractions();
}
```

## 9. Testing input validation

Validation typically spans several kinds of rules:

- Required fields: `@NotNull`, `@NotBlank`, `@NotEmpty`.
- Length: `@Size`, `@Length` depending on library.
- Numeric bounds: `@Min`, `@Max`, `@Positive`, `@DecimalMin`.
- Format: `@Email`, `@Pattern`.
- Nested objects: `@Valid` on nested objects or collection elements.
- Cross-field rules: custom class-level constraints or dedicated validators.

### Boundary testing

If a field allows 2 to 80 characters, test:

| Value | Expected result |
|---|---|
| `null` | Depends on annotations; `@Size` skips null, while `@NotNull`/`@NotBlank` rejects it |
| Empty string | Rejected when `@NotBlank` is applied |
| 1 character | Rejected for being below minimum |
| 2 characters | Accepted if other constraints pass |
| 80 characters | Accepted |
| 81 characters | Rejected |
| Whitespace only | Rejected under `@NotBlank` |

Do not test only one failing and one passing example. Boundary values frequently catch discrepancies between client-side and server-side validation.

### Testing nested validation

With `List<@Valid CreateOrderLineRequest>`, send at least one line item with quantity `0` or an invalid product ID to confirm nested validation runs. Missing `@Valid` can leave element-level constraints unexecuted.

### Testing custom validators

If a form requires the end date to follow the start date, test:

- End date before start date.
- Equal dates according to the chosen rule.
- End date after start date.
- Either value missing.

Custom validators should have unit tests for condition logic plus an MVC test confirming errors propagate to the expected response or field.

## 10. Testing conversion: dates, times, enums, and locales

HTTP payloads arrive as strings. Spring converts strings into Java types via converters or formatters. This is a common source of formatting mismatches and time-zone drift.

Example query parameter:

```java
@GetMapping("/by-date")
List<OrderSummaryResponse> byDate(
        @RequestParam
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate date) {
    return queryService.findByDate(date);
}
```

Test ISO format:

```java
mockMvc.perform(get("/api/orders/by-date").with(user("reader"))
        .param("date", "2026-11-19"))
    .andExpect(status().isOk());
```

And test an invalid value:

```java
mockMvc.perform(get("/api/orders/by-date").with(user("reader"))
        .param("date", "19/11/2026"))
    .andExpect(status().isBadRequest());
```

If an API supports multiple formats or a specific locale, declare it explicitly and test each format. Never depend on the default locale of the test runner machine.

### Time zones

Distinguish `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `Instant`. A calendar date such as a birth date is usually a `LocalDate`, whereas a transaction timestamp requires an instant in time or UTC such as `Instant`. Tests should confirm converted values do not shift dates when executed under a different machine time zone.

### Enums

When a query accepts `OrderStatus`, test both valid and invalid values. Consider returning 400 with a clear error code instead of letting conversion failures surface as generic error pages.

## 11. Testing errors and HTTP status codes

A Controller contract should map common outcomes to appropriate statuses:

| Case | Typical status |
|---|---|
| Valid read request | `200 OK` |
| Resource created | `201 Created` |
| Successful delete with empty body | `204 No Content` |
| Invalid binding or request syntax | `400 Bad Request` |
| Unauthenticated | `401 Unauthorized` |
| Forbidden | `403 Forbidden` or `404` per resource-hiding policy |
| Resource not found | `404 Not Found` |
| Unsupported HTTP method | `405 Method Not Allowed` |
| No matching representation | `406 Not Acceptable` |
| Unsupported Content-Type | `415 Unsupported Media Type` |
| State conflict | `409 Conflict` |
| Syntactically valid but violates domain constraints | `422 Unprocessable Content` per API contract |

Do not reuse one status code for every failure. Tests must assert both status codes and response bodies/headers per contract.

### Testing ControllerAdvice

If the application uses `@ControllerAdvice` or `@RestControllerAdvice`, test that business exceptions translate into the right responses. For instance, `OrderNotFoundException` returns 404 with code `ORDER_NOT_FOUND`; version conflicts return 409; unexpected errors return 500 without exposing stack traces.

Controller slice tests must import the advice if it is not picked up automatically in the slice context. Integration tests can verify the application's complete exception-handling configuration.

## 12. Testing mass assignment and out-of-contract fields

A request may include extra fields not shown in the UI form. If a Controller binds directly to an entity or an overly permissive DTO, users can overwrite internal fields unintentionally.

Example forged request:

```json
{
  "displayName": "An",
  "email": "an@example.com",
  "role": "ADMIN",
  "enabled": true
}
```

If the contract permits updating only `displayName` and `email`, tests must verify `role` and `enabled` cannot be altered. Primary defenses are narrow request DTOs, explicit mapping, and server-side authorization checks.

```java
public record UpdateProfileRequest(
        @NotBlank @Size(max = 80) String displayName,
        @NotBlank @Email String email
) {}
```

Tests should send extra fields and verify the object/command passed to the service contains only permitted attributes. Depending on Jackson settings, unknown properties may be ignored or rejected; what matters is that they are never applied to business state.

## 13. Testing security at the Controller boundary

Passing validation does not make a request safe. Essential web-layer checks include:

- CSRF tokens on state-changing requests when using cookie/session authentication.
- Authentication on protected endpoints.
- Authorization by action, resource, and tenant.
- Request size and upload size limits.
- Never trusting client-supplied `ownerId`, `tenantId`, `role`, `price`, or `status` when the server must determine them.
- Never returning stack traces or sensitive data in error payloads.
- Never using GET to perform business state mutations.

### Testing CSRF

With Spring Security Test, send a valid token using `csrf()`:

```java
@Test
@WithMockUser(username = "editor")
void updateRequiresValidCsrfToken() throws Exception {
    mockMvc.perform(post("/profile")
            .param("displayName", "An"))
        .andExpect(status().isForbidden());

    mockMvc.perform(post("/profile")
            .with(csrf())
            .param("displayName", "An"))
        .andExpect(status().is3xxRedirection());
}
```

This test assumes CSRF protection is enabled and the request satisfies all other conditions. If the application is a stateless bearer-token API with a different CSRF policy, tests must match the real policy. Never disable security filters globally just to bypass CSRF checks.

### Testing authorization

Tests must confirm that an authenticated user lacking permissions cannot view or mutate a resource. Use `@WithMockUser` with appropriate roles/authorities and assert 403 or 404 per application policy. Also verify the application service performs no writes when permission is denied.

## 14. Using MockMvc to test MVC

`MockMvc` executes Spring MVC request handling without opening a real HTTP port. It constructs requests, routes them through `DispatcherServlet` and configured web components in the test context, and inspects status, headers, body, model, and view.

Common request builders:

| Builder | Purpose |
|---|---|
| `get()` | HTTP GET |
| `post()` | HTTP POST |
| `put()` | HTTP PUT |
| `patch()` | HTTP PATCH |
| `delete()` | HTTP DELETE |
| `multipart()` | Multipart form/file upload |
| `.param()` | Query/form parameter |
| `.content()` | Request body |
| `.contentType()` | Content-Type |
| `.accept()` | Accept header |
| `.header()` | Custom header |
| `.with(csrf())` | CSRF token in Spring Security Test |

Common matchers:

- `status()` asserts HTTP status.
- `header()` asserts response headers.
- `content()` asserts content type or body.
- `jsonPath()` asserts JSON responses.
- `model()` asserts model attributes.
- `view()` asserts view name.
- `redirectedUrl()` asserts redirect URL.
- `flash()` asserts flash attributes.
- `handler()` asserts handler method when verifying ambiguous routing.

Example asserting the handler:

```java
mockMvc.perform(get("/api/orders/{id}", id))
    .andExpect(handler().methodName("detail"));
```

Avoid asserting excessive internal Controller details when the external contract already proves behavior. Checking the handler method is helpful when similar routes risk mis-mapping.

## 15. Choosing between WebMvcTest, standaloneSetup, and integration tests

Not every Controller test needs to boot the full application.

| Test type | Scope | When appropriate | Limitations |
|---|---|---|---|
| `@WebMvcTest` | MVC slice: Controller, converters, validation, advice, and selected web configs | Testing mapping, binding, validation, and responses | Application-layer dependencies usually mocked or imported |
| `MockMvcBuilders.standaloneSetup` | One or a few manually registered Controllers | Small, fast tests with minimal Spring context overhead | Does not automatically load app MVC config, converters, security, or advice |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Broader application context without a real server | Verifying integrated wiring, filters, security, and exception handling | Slower, requires managing dependencies and fixtures |
| HTTP end-to-end test | Client sends real HTTP to a running server | Verifying proxies, server/container behavior, and near-production setup | Slower, more environmental variables |

### `@WebMvcTest` example

```java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderQueryService queryService;

    @MockitoBean
    CreateOrderUseCase createOrder;
}
```

This fits well for testing routing and binding without a real database. Mock the Controller's dependencies, then verify requests, responses, and essential interactions.

### When integration tests are needed

If the goal is verifying that custom converters, `ControllerAdvice`, Spring Security, `WebDataBinder` configuration, and message converters collaborate together, use a broader context. Relying solely on standalone setup can omit critical configuration and diverge from production behavior.

## 16. Testing multipart requests and file uploads

For upload forms, verify:

- Multipart requests route to the expected handler.
- Part names and data types bind accurately.
- Empty or oversized files are rejected.
- Content types and actual file contents are validated server-side.
- Client-supplied filenames are never used directly as storage paths.
- Upload errors never expose internal filesystem paths.

MockMvc example:

```java
@Test
@WithMockUser
void uploadsDocument() throws Exception {
    MockMultipartFile file = new MockMultipartFile(
            "document",
            "invoice.pdf",
            MediaType.APPLICATION_PDF_VALUE,
            "%PDF-1.7".getBytes(StandardCharsets.UTF_8));

    mockMvc.perform(multipart("/api/documents").with(csrf())
            .file(file)
            .param("category", "INVOICE"))
        .andExpect(status().isCreated());
}
```

The `%PDF-1.7` content is merely a few placeholder bytes for the multipart request, not a full PDF for parser testing. Routing and binding tests need appropriate fixtures, while file-validation tests must use real files and inspect magic bytes/contents.

## 17. Testing validation errors in responses

For APIs, validation errors should follow a stable schema so clients know which fields need fixing. Example:

```json
{
  "type": "validation_error",
  "title": "Invalid input data",
  "status": 400,
  "errors": {
    "reference": ["Please enter a reference code"],
    "lines[0].quantity": ["Quantity must be greater than 0"]
  }
}
```

Tests can use `jsonPath()` to verify status, error codes, and field paths. Avoid locking tests to translated prose if wording or language may change; assert stable error codes and key structural fields.

For server-rendered MVC, tests should verify `BindingResult` holds errors on the right fields and the View re-renders. Also verify auxiliary dropdown/select options are reloaded and sensitive inputs are not echoed back.

## 18. Testing binding allowlists and DataBinder

Spring `WebDataBinder` provides controls over which fields can bind. Whether using an allowlist or a narrow DTO, test that requests cannot mutate out-of-contract properties.

For instance, if a form accepts only `displayName`:

```java
@InitBinder("form")
void configureBinder(WebDataBinder binder) {
    binder.setAllowedFields("displayName");
}
```

Tests submit extra fields like `role` or `enabled` and verify they are not applied. Note that `BindingResult` can record suppressed fields; the application should decide whether to reject requests carrying suppressed fields. For JSON APIs, use constrained DTOs and test unknown-property handling per serialization policy.

Do not rely solely on `setDisallowedFields` as a blocklist when entities may gain new fields later; a narrow allowlist or dedicated DTO is much safer.

## 19. Testing sorting and pagination parameters

Query parameters `sort`, `page`, and `size` commonly drive list queries. Tests must cover:

- Default values.
- Negative or out-of-range page numbers.
- Zero or excessively large page sizes.
- Disallowed sort field names.
- Invalid sort directions.
- Duplicate or multi-valued parameters.
- Deterministic ordering when multiple records share the same timestamp.

Never concatenate sort strings from requests directly into SQL. Map allowlisted values to known properties or `Sort` objects. Tests must verify invalid values are rejected or normalized according to contract.

## 20. Testing routing and binding with Spring Security

Spring Security filters execute before or wrap MVC processing, so a request can be blocked before reaching the Controller. Tests should verify security outcomes rather than disabling all filters by default.

Scenarios:

| Caller | Endpoint | Expected result |
|---|---|---|
| Anonymous | Public route | Accessible |
| Anonymous | Protected route | 401 or login redirect depending on app type |
| Authenticated user | Permitted resource | 200 |
| Authenticated user | Resource outside permissions | 403 or 404 per policy |
| User with matching role | Permitted action | Succeeds |
| Request missing CSRF token | CSRF-protected POST form | Rejected |

Under `@WebMvcTest`, security configurations may still be active. Use `@WithMockUser`, `.with(user(...))`, and `.with(csrf())` appropriately. Disable filters only in tests strictly targeting Controller logic and document the narrow scope; keep separate tests covering real security behavior.

## 21. Organizing tests around contracts instead of implementation

Good tests focus on what callers can observe:

- Which routes are supported?
- Which parameters are required and what are the defaults?
- What schema must the body follow?
- Which status and error body result from invalid data?
- Is the service called when the request is valid?
- Is the service skipped when binding/validation fails?
- Are unauthorized callers rejected?

Avoid verifying unstable details such as getter invocation order, local variable names, or exact SQL statements in Controller tests. Verify repository queries and transactions in their own layer tests.

## 22. Test matrix for an endpoint

For `POST /api/orders`, a baseline matrix could include:

| Case | Input | Assertions |
|---|---|---|
| Success | Valid JSON, authorized user, valid CSRF | 201, `Location` header, and accurate response DTO |
| Missing reference | Blank `reference` | 400/validation error; use case not called |
| Reference too long | Exceeds `@Size(max=120)` | 400; error bound to right field |
| Missing lines | Empty list | Rejected by validation |
| Zero quantity | Invalid line item | 400; no order created |
| Invalid product ID type | Non-UUID string | 400 binding error |
| Malformed JSON | Unparseable body | 400; use case not called |
| Wrong Content-Type | `text/plain` | 415 |
| Unsupported Accept | Header with no matching representation | 406 if endpoint supports JSON only |
| Unauthenticated | Anonymous request | 401 or login redirect per configuration |
| Forbidden | User lacking permission to create orders | 403/404 per policy |
| Missing CSRF | Form/session POST without token | Rejected by security |
| Extra fields | Includes `status=PAID` or `ownerId` | Out-of-contract fields not modified |

Adjust the matrix to the application style. For example, a stateless API using bearer tokens will have a different CSRF policy than server-rendered cookie/session forms.

## 23. Common testing mistakes

### Checking only status 200

Tests fail to verify routing, binding, or response payloads. Assert bodies, headers, service calls, and error paths.

### Testing only valid data

Bugs hide in missing, mistyped, and boundary values. Test valid, invalid, and boundary inputs.

### Over-mocking components

Mocking converters, validators, or handler mappings defeats testing the MVC machinery. Use `@WebMvcTest` or integration tests to keep real web components active.

### Using standalone setup while assuming full app config

Standalone setup does not load all filters, converters, advice, or binders. Use an appropriate test context when behavior depends on application configuration.

### Disabling security across all tests

Tests miss CSRF, authentication, and authorization defects. Keep security active where relevant and separate pure logic tests only when justified.

### Failing to verify the service is not called on bad requests

Invalid requests can still slip through if Controllers mishandle errors. Use `verifyNoInteractions` or equivalent assertions to prove write use cases do not run.

### Checking only that HTML forms omit sensitive fields

Clients can inject arbitrary fields. Send forged requests and confirm the server never applies out-of-contract attributes.

### Asserting prose messages instead of stable error codes

Copy changes and translations break fragile text checks. Assert stable error codes and schema structure; assert exact prose only when mandated by product requirements.

## 24. Workflow for testing routes and binding

When adding an MVC endpoint, follow this sequence:

1. **Document the route contract:** path, HTTP method, query params, headers, `consumes`, and `produces`.
2. **Identify data sources:** path variables, query params, form fields, multipart parts, or JSON body.
3. **Define types and conversions:** UUID, enum, date, number, locale, and time zone.
4. **List validation rules:** required fields, lengths, bounds, nesting, and cross-field conditions.
5. **Define permissions:** anonymous, authenticated, roles, and per-resource/tenant access.
6. **Write success tests:** right route, accurate binding, right use case call, right response.
7. **Write failure tests:** wrong route, wrong method, missing/mistyped data, validation, content type, and accept headers.
8. **Verify zero side effects:** invalid or unauthorized requests never invoke write use cases.
9. **Verify error responses:** status, error code, field paths, and no leaked internal details.
10. **Pick test scope:** controller slice for the MVC contract; integration tests for full web/security configuration.

## Conclusion

Testing routing, data binding, and validation confirms that the HTTP boundary of an MVC application honors its contract. Routes must dispatch to the intended handler by path, method, and mapping conditions; data from paths, queries, forms, or bodies must bind and convert accurately; and invalid inputs must be rejected before use cases mutate state.

`MockMvc` with `@WebMvcTest` covers most Controller behaviors without starting a real server. Integration tests are necessary to confirm converters, exception handlers, filters, and security configurations work together. Combining success, boundary, failure, authorization, and out-of-contract field tests catches binding and validation bugs before they compromise business data or user experience.
