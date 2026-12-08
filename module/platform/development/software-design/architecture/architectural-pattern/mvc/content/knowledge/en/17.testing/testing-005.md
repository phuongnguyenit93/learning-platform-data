# Testing Templates, Content, and Error States

In an MVC application, testing an endpoint means more than confirming the Controller returns the expected HTTP status. For server-rendered applications, the View must also select the right template, receive complete data, display accurate content, and properly represent states such as empty lists, validation failures, missing resources, or system errors. An endpoint can return `200 OK` while still rendering the wrong page, omitting messages, or leaking internal data.

Template testing, content testing, and error-state testing verify the full contract from request to the response users actually see. In MVC, the Controller orchestrates requests, the Model and application services supply results, and the View presents data. Tests should verify each boundary along with at least a few integrated flows to catch issues that surface only when parts are wired together.

## 1. Scope of testing

An order listing page can have multiple valid outcomes:

- With data: displays headings, order rows, and pagination controls.
- Without data: displays an empty state along with helpful guidance.
- Invalid request: displays field errors and retains user-entered inputs.
- Unauthorized: displays an appropriate response without disclosing restricted content.
- Order not found: returns a 404 page or response per contract.
- System error: displays a safe message without exposing stack traces or SQL queries.

Therefore, a solid test suite must cover both success states and error branches. The scope can be broken down into four questions:

1. **Template:** does the framework locate the right template and assemble layouts/fragments properly?
2. **View data Model:** does the Controller supply complete data of the right types to the View?
3. **Content:** does the HTML contain the expected text, fields, links, and required structure?
4. **Error states:** are errors mapped to appropriate statuses, pages, messages, and behaviors?

Not every HTML detail needs testing at every layer. Verify contracts meaningful to users and keep tests loosely coupled from template implementation internals.

## 2. Testing layers in MVC

Different test types catch different categories of defects:

| Test type | Scope | Can verify | Should not be used as sole proof for |
|---|---|---|---|
| Model/service unit test | A single class or use case with test doubles | Business rules, results, and error types | Real templates or HTTP routing |
| MVC slice test | Controller, binding, validation, advice, and required web config | Routes, status, model, View name, response body | Full production config and real database |
| Template integration test | Real Controller, View resolver, and template engine | Template exists, fragments/layouts assemble, HTML content renders | All browser-side JavaScript behavior |
| Repository integration test | Repository and test database | Queries, mappings, and data returned for Views | How users perceive the HTML |
| End-to-end test | Browser traversing the running application | Real flows, navigation, forms, and visual state | Every data combination and rare branch if scenarios are few |

Relationship diagram:

```mermaid
flowchart TD
    U[User / Browser] --> E[End-to-end test]
    E --> H[HTTP request and response]
    H --> M[MVC slice test]
    M --> C[Controller + validation + error handler]
    C --> T[Template integration test]
    T --> V[View resolver + template engine + fragments]
    C --> S[Application Service / Model]
    S --> UT[Unit test]
    S --> R[Repository]
    R --> IT[Repository integration test]
    IT --> DB[(Test database)]
```

Unit tests are fast and focused; MVC slice tests check the HTTP boundary; template integration tests verify real HTML; and E2E tests verify the browser experience. A balanced suite uses multiple layers instead of testing everything via E2E or mocking all dependencies everywhere.

## 3. Testing the Controller and View contract

Controllers are typically responsible for:

- Mapping URLs and HTTP methods to the right operations.
- Binding path variables, query parameters, and form/request bodies.
- Triggering validation at the boundary.
- Invoking application services or query services.
- Populating the Model/View Model.
- Selecting the appropriate logical View or response DTO and status.

MVC slice tests verify these behaviors without booting the whole application. In Spring MVC, `@WebMvcTest` combined with `MockMvc` generally suits Controllers and web configuration.

Example Controller:

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderQueryService orders;

    public OrderController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping
    public String list(Model model) {
        model.addAttribute("orders", orders.findAll());
        return "orders/list";
    }
}
```

Tests can verify that the Controller invokes the service, sets the `orders` attribute on the Model, and selects the logical View `orders/list`:

```java
@WebMvcTest(OrderController.class)
class OrderControllerMvcTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderQueryService orders;

    @Test
    void returnsOrderListViewAndModel() throws Exception {
        given(orders.findAll()).willReturn(List.of(
            new OrderRowViewModel("ORD-1001", "Processing"),
            new OrderRowViewModel("ORD-1002", "Delivered")
        ));

        mockMvc.perform(get("/orders"))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/list"))
            .andExpect(model().attributeExists("orders"));
    }
}
```

This is an illustrative example; `OrderRowViewModel` and the signature of `findAll()` must match your project. `@MockBean` can be replaced with the mock bean annotation corresponding to your Spring version. When the goal is only checking the Controller contract, no real database is needed.

### 3.1. Verifying data passed to the View

Do not just check that an attribute exists; for critical contracts, verify its contents and types. For example:

```java
mockMvc.perform(get("/orders"))
    .andExpect(status().isOk())
    .andExpect(model().attribute("orders", hasSize(2)))
    .andExpect(model().attribute("orders", hasItem(
        hasProperty("orderNumber", is("ORD-1001"))
    )));
```

Matchers depend on the actual collection type and View Model structure. Check fields that affect page content while avoiding asserting every internal property outside the display contract.

### 3.2. Distinguishing View name from rendered HTML

`view().name("orders/list")` only verifies that the Controller selected the expected logical View name. It does not prove the template file exists, that its syntax is valid, or that fragments render accurately.

To verify those, you need a test with a real View resolver and template engine. You can use `@SpringBootTest` with `@AutoConfigureMockMvc` to dispatch requests through the Spring application configured with the template engine. The test receives rendered HTML rather than merely asserting a View name.

## 4. Testing real templates

Template integration tests must verify that:

- The View resolver locates the right template file.
- Layouts and fragments assemble in the expected structure.
- Template expressions read the right View Model properties.
- Conditional rendering works for both populated and empty data.
- Dynamic content is escaped in context.
- No missing required variables cause rendering to fail.

Abbreviated Thymeleaf template example:

```html
<main>
  <h1>Orders</h1>

  <section th:if="${#lists.isEmpty(orders)}" id="empty-state">
    <p>No orders yet.</p>
    <a href="/products">Explore products</a>
  </section>

  <table th:unless="${#lists.isEmpty(orders)}" id="order-table">
    <thead>
      <tr><th>Order ID</th><th>Status</th></tr>
    </thead>
    <tbody>
      <tr th:each="order : ${orders}">
        <td th:text="${order.orderNumber}">ORD-1001</td>
        <td th:text="${order.statusLabel}">Processing</td>
      </tr>
    </tbody>
  </table>
</main>
```

With non-empty data, tests should verify the table renders rows and the empty state does not appear. With an empty list, tests should verify the empty-state guidance appears and the data table is omitted.

### 4.1. Testing with a real template engine

Example using `MockMvc` through application configuration:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderTemplateIntegrationTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderQueryService orders;

    @Test
    void rendersRowsWhenOrdersExist() throws Exception {
        given(orders.findAll()).willReturn(List.of(
            new OrderRowViewModel("ORD-1001", "Processing")
        ));

        mockMvc.perform(get("/orders"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.TEXT_HTML
            ))
            .andExpect(content().string(containsString("Orders")))
            .andExpect(content().string(containsString("ORD-1001")))
            .andExpect(content().string(containsString("Processing")))
            .andExpect(content().string(not(containsString("empty-state"))));
    }

    @Test
    void rendersEmptyStateWhenNoOrdersExist() throws Exception {
        given(orders.findAll()).willReturn(List.of());

        mockMvc.perform(get("/orders"))
            .andExpect(status().isOk())
            .andExpect(content().string(containsString("empty-state")))
            .andExpect(content().string(containsString("No orders yet.")))
            .andExpect(content().string(not(containsString("order-table"))));
    }
}
```

The example assumes the test context has the real template engine and controller registered. If `@SpringBootTest` uses a real database or other services, the query service can be mocked solely to isolate rendering; if you want to verify queries as well, use a real repository and test database instead of mocks. Matcher syntax may need adjustment for your project's Hamcrest/JUnit version.

### 4.2. Checking HTML structure instead of substring matching alone

`containsString()` is handy for simple checks, yet it does not confirm text appears inside the intended element. For structural assertions, parse the HTML with Jsoup:

```java
MvcResult result = mockMvc.perform(get("/orders"))
    .andExpect(status().isOk())
    .andReturn();

Document document = Jsoup.parse(
    result.getResponse().getContentAsString()
);

assertEquals("Orders", document.selectFirst("h1").text());
assertEquals(1, document.select("#order-table tbody tr").size());
assertEquals("ORD-1001",
    document.selectFirst("#order-table tbody tr td").text());
```

Jsoup is an additional library if not already in the project. Target semantic structure or stable IDs explicitly provided by the application; avoid coupling to decorative CSS classes that may change without affecting functionality.

### 4.3. Testing shared layouts and fragments

Fragments usually do not need standalone tests if they are only used through pages. Render an actual page that includes the fragment and verify:

- The header or navigation appears exactly once.
- Page content is placed inside the shared layout.
- Success/error messages receive the right parameters.
- The fragment handles missing or empty optional values cleanly.
- Content from another page is not accidentally rendered.

If a fragment is a widely reused component with many variants, you can write a dedicated template test using representative data. Still, keep tests at the component-contract level rather than checking every non-meaningful HTML tag.

## 5. Testing displayed content

Content testing verifies that the information users see is accurate and complete. Content can include headings, labels, notifications, statuses, dates, monetary amounts, links, button labels, and instructions.

Useful assertions include:

| Content | What to verify |
|---|---|
| Page heading | Matches the page and context |
| Field labels | Labels are bound to corresponding inputs |
| Dynamic data | Order numbers, names, or statuses match the View Model |
| Empty state | Provides next-step guidance, not just a blank area |
| Links/buttons | Text and destinations match the action |
| Error messages | State the exact problem without generic or technical jargon |
| Localized content | Selected Locale produces the expected language |
| Sensitive data | Absent from HTML when the user is unauthorized |

### 5.1. Verifying dynamic data and escaping

User-supplied content must be rendered safely. In Thymeleaf, `th:text` escapes text by default; `th:utext` outputs unescaped HTML and must be used with extreme care.

Tests can inject an HTML-like string into the data:

```java
String untrusted = "<script>alert('x')</script>";
given(orders.findAll()).willReturn(List.of(
    new OrderRowViewModel("ORD-X", untrusted)
));

MvcResult result = mockMvc.perform(get("/orders"))
    .andExpect(status().isOk())
    .andReturn();

String html = result.getResponse().getContentAsString();
assertThat(html, containsString("&lt;script&gt;"));
assertThat(html, not(containsString("<script>alert('x')</script>")));
```

This illustrates the principle; the exact escaped HTML string can vary depending on the serializer and placement. Tests must verify the payload does not become an executable HTML element rather than relying solely on one specific encoding representation. If data is placed inside attributes, JavaScript, or URLs, verify context-appropriate escaping.

### 5.2. Verifying permission-driven content

A page may render a "Cancel Order" button only when the user has permission and the order is in an eligible state. Tests should verify both sides:

- Authorized users with an eligible status see the action.
- Unauthorized users or ineligible orders do not see the action.
- Sending the request directly despite a hidden button is still rejected by the server.

Hiding a button is presentation behavior, not a substitute for server-side authorization. Tests that inspect HTML without sending the request do not prove the resource is protected.

### 5.3. Verifying dates, numbers, and formatting

Formatted content varies by locale, time zone, and currency. Test using deterministic inputs:

- Use a `Clock` or fixed instant so tests do not depend on current wall-clock time.
- Specify the time zone used for display.
- Set currency explicitly for monetary values.
- Test representative locales, such as `vi-VN` and `en-US`.
- Avoid testing against an environment-dependent formatted string if the application has not pinned a locale.

## 6. Testing form error states

Forms typically have several states: unsubmitted, processing, validation failure, business error, and success. In server-rendered MVC, error states are commonly represented via `BindingResult`, the View Model, or flash messages.

Example Controller:

```java
@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateOrderForm form,
        BindingResult errors,
        Model model) {

    if (errors.hasErrors()) {
        return "orders/new";
    }

    createOrder.execute(toCommand(form));
    return "redirect:/orders";
}
```

`BindingResult` must sit immediately after the validated parameter so Spring attaches errors to the right target object. On validation errors, the Controller returns the form and the template displays messages. On success, Post/Redirect/Get prevents duplicate submissions when users refresh.

### 6.1. Verifying field-level errors

Example `MockMvc` test:

```java
@WebMvcTest(OrderController.class)
class OrderFormValidationTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    CreateOrderService createOrder;

    @Test
    void returnsFormWithEmailFieldError() throws Exception {
        mockMvc.perform(post("/orders")
                .param("email", "not-an-email")
                .param("shippingAddress", "12 Nguyen Hue"))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/new"))
            .andExpect(model().attributeHasFieldErrors("form", "email"));

        then(createOrder).shouldHaveNoInteractions();
    }
}
```

The example assumes `CreateOrderForm` has an `email` field with validation annotations and the Controller uses `form` as the model attribute name. When Spring Security enables CSRF protection, POST tests must include a token such as `.with(csrf())` and configure an appropriate user if authentication is required.

Beyond verifying `BindingResult`, template integration tests should verify that the actual error message appears beside the field, the input reflects an error state, and valid inputs already entered are preserved.

### 6.2. Verifying global errors

Some errors do not belong to a single field, such as an unavailable delivery window or an expired session. Tests should verify the error is placed in the general alert area rather than attached to an arbitrary field.

When a form has multiple errors, check the important error count and codes rather than looking for a single sentence. You can also verify that an error summary links to the corresponding fields.

### 6.3. Verifying input retention after errors

When validation fails, users should not have to re-enter the entire form. Tests should verify non-sensitive fields retain submitted values. Passwords, tokens, or secret inputs must never be echoed back into HTML after an error.

For business errors, verify form inputs are retained when doing so helps users correct their request. Never retain values that are unsafe or no longer valid.

## 7. Testing business and HTTP error states

Beyond validation, verify errors returned by use cases:

| Scenario | Typical HTTP/View outcome | Content to verify |
|---|---|---|
| Order not found | 404 or not-found View | No dummy data or other order details exposed |
| Forbidden | 403 or 404 per policy | Safe message, does not disclose resource existence |
| State disallows action | `409 Conflict` or form error | Explains current state and next actions |
| Invalid input | 400/422 or re-rendered form | Field-bound errors and appropriate retained inputs |
| System error | 500/503 or error page | Generic message, no exception leaked |

Example API test when a service throws a business error:

```java
@WebMvcTest(OrderApiController.class)
class OrderApiErrorTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    CancelOrderService cancelOrder;

    @Test
    void mapsAlreadyShippedToConflict() throws Exception {
        willThrow(new OrderAlreadyShippedException("ORD-1001"))
            .given(cancelOrder)
            .cancel("ORD-1001");

        mockMvc.perform(post("/api/orders/ORD-1001/cancel"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("ORDER_ALREADY_SHIPPED"));
    }
}
```

The example assumes `@RestControllerAdvice` maps the exception to JSON with a stable error code. If Spring Security protects the endpoint, supply a CSRF token or appropriate test security setup. Do not check only the status code; assert error codes and response payloads so distinct failures do not silently collapse into one generic response.

### 7.1. Verifying error pages do not leak internal details

For 500 errors, tests should assert the response contains none of:

- Exception class names or stack traces.
- SQL queries, table names, or internal column names.
- Filesystem paths or deployment directory layouts.
- Tokens, passwords, or connection strings.
- Data belonging to other users.

Instead, the View can show a generic message and a reference ID. Technical details are logged server-side under a correlation ID with sensitive-data masking policies.

### 7.2. Testing fallback when templates fail

If a template has syntax errors or is missing, the application may return a server error. These are usually deployment errors that should be caught early by template integration tests or startup smoke tests. Avoid coupling tests to a template engine's specific stack trace; verify the application does not serve corrupt content and that monitoring detects the error.

## 8. Testing localized content

If the application supports multiple locales, the same error or state can appear in multiple languages. Tests should verify:

- Locale is selected according to application policy.
- Message keys have translations across all supported locales.
- Placeholders are supplied completely and in the right order/meaning.
- Fallback text when a translation is missing is safe.
- Dates, numbers, and currencies are formatted accurately for the locale and data.
- Labels, accessibility descriptions, and error messages use a consistent language.

Example:

```java
@Test
void rendersValidationMessageInEnglish() throws Exception {
    mockMvc.perform(post("/orders")
            .header("Accept-Language", "en")
            .param("email", "invalid"))
        .andExpect(status().isOk())
        .andExpect(content().string(
            containsString("Enter a valid email address")
        ));
}
```

Tests must confirm the application's `LocaleResolver` actually reads `Accept-Language`. If users select locale via cookie or session, set that exact source instead of assuming the header always takes precedence.

Add checks verifying that all required message keys exist in every bundle and no placeholders are missing. These checks fit well into content tests or CI resource verification steps.

## 9. Testing accessibility of content and errors

A page may be data-accurate yet difficult to use with a keyboard or screen reader. Template tests can check core semantic attributes:

- Inputs have labels matched by `for` and `id`.
- Invalid fields have `aria-invalid="true"` when appropriate.
- `aria-describedby` points to the element holding the error message.
- Critical alert regions carry `role="alert"` or matching semantics.
- Links and buttons have clear accessible names rather than unlabeled icons alone.
- Headings reflect content hierarchy.

Example HTML:

```html
<label for="email">Email address</label>
<input id="email"
       name="email"
       aria-invalid="true"
       aria-describedby="email-error">
<p id="email-error" class="field-error">
  Please enter a valid email address.
</p>
```

Tests can parse the HTML and verify relationships between labels, inputs, and error elements. E2E tests should verify focus behavior after submitting an invalid form as well as keyboard interactions. Full accessibility cannot be proven by HTML string assertions alone; combine automated tools and manual testing on critical flows.

## 10. Testing content security

Templates are responsible for rendering data safely. Key tests include:

- User input is escaped according to context.
- Unescaped HTML is rendered only after trusted sanitization and for a clear reason.
- Pages never display internal fields or data from other tenants/users.
- CSRF protection is tested for state-changing requests.
- Authorization errors never disclose the existence or details of out-of-policy resources.
- Responses do not publicly cache private user content unless permitted.

Authorization tests should send requests directly rather than just checking that buttons are hidden. XSS tests should confirm malicious payloads do not become executable scripts or attributes. Tenant isolation tests should verify another tenant's data never appears in HTML.

## 11. Avoiding brittle tests

Templates may change CSS classes, whitespace, or element nesting without altering content or behavior. If tests compare full HTML documents, minor presentation tweaks break dozens of tests.

Guiding principles:

- Prefer assertions on status, View contract, meaningful content, and semantic structure.
- Use stable IDs or data attributes when locating components.
- Do not depend on HTML attribute order or insignificant whitespace.
- Do not assert decorative CSS classes.
- Reserve snapshots/golden files for sections with a clear need for full verification, and review snapshot diffs intentionally like product changes.
- Use small, meaningful, reproducible fixtures.
- Mock services in MVC slice tests; use real dependencies in appropriate integration tests.

### 11.1. Avoiding over-mocking

If you mock the template engine, View resolver, controller, and service, tests no longer exercise real templates. Conversely, if every test boots the full app and database, the suite becomes slow and hard to diagnose.

Pick the layer matching the question: MVC slice to test orchestration; template integration to test real rendering; repository integration to test persistence; E2E to verify the end-to-end experience.

### 11.2. Using stable test data

Avoid current timestamps, unseeded random values, or environment-dependent data unless necessary. Use fixed fixtures, a fake `Clock`, or explicitly created records. Tests must not rely on database record ordering if the query lacks a deterministic `ORDER BY`.

## 12. Organizing the test suite by state

For each page or use case, build a state matrix:

| State | Setup | Minimum assertions |
|---|---|---|
| With data | Service returns one or more records | Right View, right heading, data rows, and eligible actions |
| Empty | Service returns empty collection | Empty state appears, table/list shows no dummy data |
| Validation error | Missing or invalid fields submitted | Form/400 per contract, field-level errors, use case not called |
| Business error | Service throws domain error | Expected status or View, accurate code and message |
| Not found | Query service returns not found | 404 or not-found page, no other data leaked |
| Unauthorized | Principal lacks permission | 403/404 per policy, no restricted content |
| System error | Dependency throws unexpected failure | Safe error page, no internal details leaked |
| Alternate locale | Request sent with another locale | Labels and messages translated accurately |

Not every page needs every state. Select branches reachable under the endpoint's contract, always testing at least success, empty data where applicable, and critical error paths.

## 13. Example test plan for an orders page

Suppose `/orders` has a list, an empty state, a cancellation form, and error alerts. Tests can be organized as:

1. **Model/service unit tests:** shipped orders cannot be cancelled; users who do not own an order cannot view it.
2. **MVC slice tests:** GET `/orders` selects `orders/list` and puts `orders` in the Model; POST with invalid form returns `orders/new` with field errors.
3. **Template integration tests:** HTML contains the heading, table or empty state; alert fragments render properly; dynamic data is escaped.
4. **Error handler tests:** `OrderAlreadyShipped` maps to 409 or error View per contract; system errors expose no exceptions.
5. **Locale tests:** validation messages appear in Vietnamese or English based on request locale.
6. **E2E tests:** a user opens the page, submits an invalid form, fixes inputs, and completes the action; the browser displays expected errors and outcomes.

These tests complement one another. Unit tests need no database; template integration needs the real template engine; E2E focuses only on critical flows to stay fast and stable.

## 14. Common mistakes

**Checking only HTTP 200.** The response could select the wrong template or render empty content. Verify View names, Models, and real HTML at the appropriate layers.

**Checking only the View name.** An accurate `orders/list` name does not prove the template exists or fragments render cleanly. Add template integration tests.

**Comparing full HTML for every test.** Tests break easily on whitespace or CSS changes. Prioritize meaningful content and structure.

**Testing only the success state.** Validation, permissions, not-found, and system failures are where UIs break most often. Build a state matrix so nothing is missed.

**Mocking the template engine in render tests.** Tests no longer verify real templates. Use the real template engine in integration tests.

**Checking a hidden button and assuming authorization is secure.** Users can submit requests directly. Always test server-side authorization.

**Skipping escaping checks for dynamic data.** Content may look right yet remain vulnerable to XSS. Test with payloads and verify context-safe output.

**Skipping translation and fallback checks.** A locale may be missing keys or placeholders. Add catalog checks and representative locale request tests.

**Using E2E for every small assertion.** Suites become slow and hard to diagnose. Push most logic and contract checks down to unit/MVC slice/template integration tests.

## 15. Review checklist for template and error testing

When reviewing an MVC test suite, ask:

1. Does it verify the Controller selects the right View and supplies all required Model attributes?
2. Is there at least one test running the real template engine to verify rendered HTML?
3. Are both populated data and empty states tested?
4. Are dynamic content, links, labels, and statuses asserted per contract?
5. Are both form field errors and global errors verified?
6. Are critical business, not-found, authorization, and system errors tested?
7. Are HTTP statuses, error codes, and messages consistent?
8. Does HTML escape untrusted input and avoid exposing internal details?
9. Are locales, placeholders, and fallbacks verified?
10. Do labels, `aria-invalid`, `aria-describedby`, and alert regions have proper semantics?
11. Do tests avoid brittle dependencies on CSS classes, whitespace, and full snapshots?
12. Does each test run at the right layer with deterministic fixtures?

## Conclusion

Testing templates, content, and error states verifies what users actually receive from an MVC flow: the right template, accurate data, meaningful content, and proper error responses. MVC slice tests verify Controllers and View contracts; template integration tests verify HTML from the real template engine; unit, repository, and E2E tests provide evidence at the remaining boundaries. Cover populated, empty, validation, business-error, not-found, unauthorized, and system-error states, alongside escaping, localization, and accessibility. Asserting meaningful content and semantic structure keeps tests resilient to presentation refactors while protecting the application's user experience and contracts.
