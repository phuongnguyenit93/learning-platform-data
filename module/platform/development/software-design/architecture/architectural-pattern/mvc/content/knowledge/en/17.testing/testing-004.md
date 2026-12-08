# Testing Presentation Data and View Selection Decisions

In an MVC application, the Controller not only receives requests but also decides how responses will be presented. For a data-reading request, the Controller or orchestration layer may choose a detail View, a list View, an empty page, or a not-found page. Data passed to the View is usually transformed into a DTO or ViewModel so the UI does not depend directly on Entities and business rules.

Testing this layer must answer two questions: what data is supplied to the UI, and did the application select the right View for the processing outcome? A test that only verifies a Service was called does not prove the Controller picked the right template. A test that only verifies a View name also does not prove the template actually renders safe, accurate HTML.

In MVC, testing should follow the boundaries: mappers construct presentation data, Controllers select Views and populate the Model, ViewResolvers locate templates, the template engine renders content, and finally the browser receives the appropriate response.

## 1. Presentation data in MVC

Presentation data is the information prepared for a specific screen or response format. It may include selected business data, display labels, formatted strings, UI state flags, and action visibility permissions.

For example, an order detail page might need:

- Order number.
- Customer name.
- Localized status label.
- Creation date in the viewer's time zone.
- Total amount formatted according to Locale.
- A flag indicating whether the cancel order button can be shown.

The page does not need the entire order Entity, payment objects, internal notes, or authentication credentials.

### 1.1. Distinguishing Entity, DTO, and ViewModel

| Data type | Purpose | Example |
|---|---|---|
| Entity/Domain Model | State and business rules | **Order**, **OrderLine** |
| Projection/query result | Retrieves only the fields needed by a query | **OrderDetailProjection** |
| DTO | Transfers data across layer or API boundaries | **OrderDetailResponse** |
| ViewModel | Prepares data for a specific screen | **OrderDetailView** |

Not every project needs all four types. A small application can use a DTO as a ViewModel. However, keep the distinction clear: presentation data is shaped around UI needs, while Entities protect domain state and business rules.

### 1.2. ViewModel as a testable contract

Example:

~~~java
public record OrderDetailView(
    String orderNumber,
    String customerName,
    String statusLabel,
    String createdAtText,
    String totalText,
    boolean canCancel
) {}
~~~

This contract describes the exact data needed by the detail page. Tests can verify that the mapper populates all fields, formats values accurately, and excludes internal data from the ViewModel.

Never place fields such as **paymentToken**, **internalNote**, or authentication details into a ViewModel simply because the Entity happens to hold them.

## 2. Decisions that need testing

An MVC request typically has several outcome branches. Each branch may require a distinct View, status code, and payload.

| Scenario | Expected View or response | Data to verify |
|---|---|---|
| Resource found | **orders/detail** | Detail ViewModel |
| Non-empty list | **orders/list** | Items, pagination metadata |
| Empty list | **orders/list** | Empty items and empty state |
| Resource not found | **errors/404** | Safe error info, status 404 |
| Invalid form input | Original form View | Retained inputs and field errors |
| Successful form submission | Redirect to GET | Target URL and flash message |
| Insufficient permissions | 403 page or appropriate response | No leaked resource data |
| System error | Generic error page or API error | No stack trace exposed |

Not every application uses these exact View names. What must be tested is the designed contract: which outcome leads to which response and what data that response contains.

### 2.1. Separating business decisions from presentation decisions

The Service determines whether an order exists, whether a user is authorized to view it, or whether an operation is valid. The Controller translates that outcome into a View or HTTP response.

For example, a Service can return **Optional<OrderDetailView>** for a detail query. The Controller selects the detail View if present and selects the 404 page if empty. The rule "a shipped order cannot be cancelled" must still reside in business logic; the View only decides whether to render the cancel button based on the resolved capability flag.

Tests should verify that the Controller maps outcomes accurately, alongside separate Service tests to ensure business rules have not leaked into templates.

## 3. Testing ViewModels and mappers

Mappers typically convert projections or domain data into UI-oriented structures. This is an ideal spot for unit tests because inputs and outputs can be verified without starting Spring MVC.

### 3.1. Testing field mapping

Example simple mapper:

~~~java
public class OrderViewMapper {

    public OrderDetailView toDetailView(OrderDetailProjection source) {
        return new OrderDetailView(
            source.orderNumber(),
            source.customerName(),
            statusLabel(source.status()),
            source.createdAtText(),
            source.totalText(),
            source.canCancel()
        );
    }

    private String statusLabel(OrderStatus status) {
        return switch (status) {
            case PENDING -> "Pending";
            case PAID -> "Paid";
            case SHIPPED -> "Shipped";
            case CANCELLED -> "Cancelled";
        };
    }
}
~~~

Tests should verify each field is mapped accurately, especially error-prone fields such as status codes, display names, and action flags.

~~~java
@Test
void mapsOrderProjectionToDetailView() {
    OrderDetailProjection source = new OrderDetailProjection(
        "ORD-1001",
        "Nguyen An",
        OrderStatus.PAID,
        "19/11/2026 15:30",
        "1.250.000 ₫",
        false
    );

    OrderDetailView actual = mapper.toDetailView(source);

    assertThat(actual).isEqualTo(new OrderDetailView(
        "ORD-1001",
        "Nguyen An",
        "Paid",
        "19/11/2026 15:30",
        "1.250.000 ₫",
        false
    ));
}
~~~

This is a unit test for the mapping contract. If the ViewModel uses formatted strings, write dedicated tests for Locale and time zones rather than merely asserting strings are non-empty.

### 3.2. Testing Locale and time zones

The same instant can be displayed differently depending on Locale and ZoneId. For example, an `Instant` stored in the database might be presented in Vietnam time on a screen and in UTC in an API.

Mappers should accept Locale and time zone explicitly or use an abstraction supplying a deterministic context. Avoid relying implicitly on the default time zone of the machine running tests.

Example:

~~~java
public String formatCreatedAt(
        Instant instant,
        Locale locale,
        ZoneId zoneId) {

    DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
            .withLocale(locale);

    return instant.atZone(zoneId).format(formatter);
}
~~~

When testing:

- Pick a fixed `Instant`, never the current time.
- Pick a specific Locale such as **vi-VN**.
- Pick a specific ZoneId such as **Asia/Ho_Chi_Minh**.
- Assert the date/time belongs to the expected time zone.
- Ensure results do not depend on the developer's or CI runner's time zone.

Formatted date/time strings can vary slightly across JDK versions due to Locale data updates. If the contract mandates an exact string, pin the environment and specify an explicit pattern. If only behavior matters, assert key components rather than comparing entire strings against brittle snapshots.

### 3.3. Testing currency and numbers

Monetary values should retain exact numeric types and currency codes in the business layer, converting to Locale-formatted strings only in the ViewModel.

Cases to test:

- Zero values and negative values if permitted by business rules.
- Large values with many digits.
- Different currency codes.
- Locales using different decimal and grouping separators.
- Avoid converting money through **double** when decimal precision is required.

Avoid testing by matching a single formatted string across all JDKs if the exact formatting is not a fixed contract. For product-specified formats, assert the exact string; for default Locale formats, verify rules and key symbols.

### 3.4. Testing empty states and missing values

ViewModels must define clearly how missing data is represented:

- Missing customer name: use an appropriate label or fallback text.
- Empty list: keep an empty collection, never **null**.
- Missing avatar: use a placeholder.
- Unset date: display a no-data state.
- Missing action permission: default to disallowed.

Unit tests should confirm that null/empty cases are handled per contract. Do not leave templates guessing which fields might be null and failing at render time.

## 4. Testing View selection decisions in the Controller

The Controller receives outcomes from the Service and picks a logical View. This is a core MVC responsibility and can be tested without rendering real HTML.

### 4.1. Example Controller

~~~java
@Controller
@RequestMapping("/orders")
public class OrderPageController {

    private final OrderQueryService queryService;

    public OrderPageController(OrderQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{id}")
    public ModelAndView detail(@PathVariable UUID id) {
        Optional<OrderDetailView> found = queryService.findDetail(id);

        if (found.isEmpty()) {
            ModelAndView missing = new ModelAndView("errors/404");
            missing.setStatus(HttpStatus.NOT_FOUND);
            return missing;
        }

        ModelAndView page = new ModelAndView("orders/detail");
        page.addObject("order", found.get());
        return page;
    }
}
~~~

The Controller neither queries the database nor builds HTML manually. It calls the Service, then decides the View and presentation data.

### 4.2. Testing the resource-found branch

Using JUnit 5, Mockito, and standalone MockMvc:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderPageControllerTest {

    @Mock
    private OrderQueryService queryService;

    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        OrderPageController controller =
            new OrderPageController(queryService);

        mockMvc = MockMvcBuilders
            .standaloneSetup(controller)
            .build();
    }

    @Test
    void choosesDetailViewWhenOrderExists() throws Exception {
        UUID id = UUID.fromString(
            "b5e1b9d0-71c5-4c77-9c10-6f8d7a4c0001"
        );

        OrderDetailView expected = new OrderDetailView(
            "ORD-1001",
            "Nguyen An",
            "Paid",
            "19/11/2026 15:30",
            "1.250.000 ₫",
            false
        );

        when(queryService.findDetail(id))
            .thenReturn(Optional.of(expected));

        mockMvc.perform(get("/orders/{id}", id))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/detail"))
            .andExpect(model().attribute("order", expected));

        verify(queryService).findDetail(id);
    }
}
~~~

This test verifies three things: the route is matched, the Controller picks the expected View name, and the Model contains the expected ViewModel. It does not verify that the template file exists or that HTML renders successfully.

### 4.3. Testing the not-found branch

~~~java
@Test
void choosesNotFoundViewWhenOrderDoesNotExist() throws Exception {
    UUID id = UUID.fromString(
        "b5e1b9d0-71c5-4c77-9c10-6f8d7a4c0002"
    );

    when(queryService.findDetail(id)).thenReturn(Optional.empty());

    mockMvc.perform(get("/orders/{id}", id))
        .andExpect(status().isNotFound())
        .andExpect(view().name("errors/404"))
        .andExpect(model().attributeDoesNotExist("order"));

    verify(queryService).findDetail(id);
}
~~~

This test ensures a missing resource does not accidentally return the detail View with an empty Model. It also confirms the status code matches the error page content.

### 4.4. Testing other View selection branches

A Controller may have several possible outcomes:

- List page when a query succeeds.
- Detail page when a record is found.
- 404 page when not found.
- 403 page when policy requires displaying an access-denied page.
- Returning the form when validation fails.
- Redirecting after a successful write operation.

Write separate tests for each meaningful branch. Avoid testing every parameter combination if they do not alter the View decision; focus on conditions that change the response.

## 5. Testing the Model passed to the View

The right View name with the wrong Model still produces broken pages or inaccurate display. Verify:

- Attribute names in the Model.
- Data types of attributes.
- Values of individual fields.
- Empty collections and pagination metadata.
- Action visibility permission flags.
- Absence of Entities or unauthorized sensitive fields.

### 5.1. Verifying required attributes

With MockMvc, assert Model attributes:

~~~java
mockMvc.perform(get("/orders/{id}", id))
    .andExpect(status().isOk())
    .andExpect(model().attributeExists("order"))
    .andExpect(model().attribute("order", expectedView));
~~~

If a View requires multiple independent attributes such as **pageTitle**, **breadcrumbs**, and **canEdit**, verify they exist and hold the expected values. Avoid asserting excessive internal details outside the View contract.

### 5.2. Verifying sensitive data is not exposed

Confirm that the Model contains only the curated ViewModel:

~~~java
mockMvc.perform(get("/orders/{id}", id))
    .andExpect(model().attribute(
        "order",
        instanceOf(OrderDetailView.class)
    ))
    .andExpect(model().attributeDoesNotExist(
        "entity",
        "paymentToken",
        "internalNote"
    ));
~~~

In practice, sensitive fields may sit nested inside an object. Assert the ViewModel type and its public fields rather than checking only top-level attribute names.

Never place an Entity into the Model and rely on the template to hide sensitive fields. Data unnecessary for the View should never be passed to the View.

### 5.3. Verifying pagination data

For list pages, verify:

- **items** contains the expected number of elements.
- **number** and **size** reflect the normalized page.
- **totalElements** and **totalPages** adhere to the contract.
- **hasNext**/**hasPrevious** are consistent.
- Navigation links preserve filters and sorting.
- Empty lists have valid metadata.

Do not merely assert that an **orders** attribute exists. A page can render while still showing wrong page numbers or links pointing to a different filter.

## 6. Testing forms, validation, and redirects

Forms involve dedicated View decisions. When data is invalid, the application typically re-renders the form View with errors. When valid, it typically applies Post/Redirect/Get.

### 6.1. Validation failure returns the form

Example Controller:

~~~java
@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateOrderForm form,
        BindingResult bindingResult,
        Model model) {

    if (bindingResult.hasErrors()) {
        return "orders/new";
    }

    orderCommandService.create(form);
    return "redirect:/orders";
}
~~~

The test must verify:

- Returned View is **orders/new**.
- Model contains the form and `BindingResult`.
- Error messages attach to the right fields.
- Previously entered valid values are preserved per policy.
- The write Service is not called when validation fails.

Example:

~~~java
mockMvc.perform(post("/orders")
        .param("customerEmail", "not-an-email")
        .param("quantity", "0"))
    .andExpect(status().isOk())
    .andExpect(view().name("orders/new"))
    .andExpect(model().attributeHasFieldErrors(
        "form", "customerEmail", "quantity"
    ));

verify(orderCommandService, never()).create(any());
~~~

This snippet assumes the form defines the corresponding validation constraints and the controller is configured to bind errors. Tests must use the application's actual field names and rules.

### 6.2. Success uses a redirect

On successful POST, assert the redirect URL and status:

~~~java
mockMvc.perform(post("/orders")
        .param("customerEmail", "an@example.test")
        .param("quantity", "2"))
    .andExpect(status().is3xxRedirection())
    .andExpect(redirectedUrl("/orders"));
~~~

If using flash messages, verify flash attributes on the redirect. Do not merely check that the Controller returns a string starting with **redirect:** when HTTP behavior is what users actually experience.

### 6.3. Distinguishing error Views from technical errors

Validation failures may return the form with status 200 in some SSR apps, whereas missing resources typically require status 404. Define status codes clearly in the product contract. Avoid reusing a single generic error View across all scenarios when the UI needs to give users distinct guidance.

## 7. Testing templates and actual rendered HTML

Checking the View name does not prove the ViewResolver can locate the template or that the template engine renders cleanly. You need an integration test layer that uses the real MVC configuration and template engine.

### 7.1. Differences between standalone MockMvc and integration tests

| Test approach | Can verify | Does not automatically verify |
|---|---|---|
| Direct Controller call | Return value and Model | Routes, filters, resolvers |
| MockMvc standaloneSetup | Mapping, status, View name, Model | Actual ViewResolver/template engine configuration |
| MockMvc with ApplicationContext | MVC config, ViewResolver, and integrated components | Full browser behavior |
| Browser/E2E test | Rendered HTML, CSS/JS, and real navigation | Every internal business branch |

Use unit tests and standalone MockMvc for fast, isolated Controller branches. Use integration tests to verify real templates are resolved and rendered. Use E2E tests for critical journeys where DOM and browser behavior affect the outcome.

### 7.2. Example HTML test with application configuration

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderPageRenderingTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void rendersOrderDetailHtml() throws Exception {
        UUID existingOrderId = TestOrderFixtures.PAID_ORDER_ID;

        mockMvc.perform(get("/orders/{id}", existingOrderId))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.TEXT_HTML
            ))
            .andExpect(content().string(
                containsString("ORD-1001")
            ))
            .andExpect(content().string(
                containsString("Paid")
            ));
    }
}
~~~

The test requires fixture data in a test database or prepared integration data source. Never rely on development or production environment data.

### 7.3. Verify meaningful content, avoid brittle snapshots

You can assert:

- Page title and resource identifier.
- Status and key information.
- Navigation links with accurate URLs.
- Empty states or error messages.
- Unauthorized fields are absent.
- Required HTML structure and accessibility attributes.

Avoid comparing entire HTML strings if attribute ordering, whitespace, or markup may change without affecting user experience. Snapshots can be useful for complex UI sections, but must be reviewed deliberately when updated.

### 7.4. Verifying escaping and XSS

Templates must escape dynamic data in context. In Thymeleaf, **th:text** escapes text by default; **th:utext** allows raw HTML insertion and must be used with extreme caution.

Suppose a customer name contains:

~~~text
<script>alert(1)</script>
~~~

When rendered as text, HTML must encode angle brackets in escaped form rather than executing the script. Integration tests should assert that the payload appears as text or is not injected as executable markup.

Do not rely solely on `HttpOnly` or CSP and skip template escaping. Those defenses complement one another.

## 8. Testing ViewResolver and template configuration

The ViewResolver maps logical View names to presentation resources. Mistakes in prefix, suffix, resolver ordering, or template names may only surface during real rendering.

Cases to check:

- **orders/detail** resolves to the detail template.
- **orders/list** resolves to the list template.
- 404/403 error Views have corresponding templates.
- Shared fragments are resolved.
- Layouts are applied accurately.
- Missing templates or syntax errors are caught in integration tests.
- No misprioritized resolver hijacks a View name meant for another technology.

If an application uses multiple ViewResolvers, test View names belonging to each resolver and their priority order. Do not test a single sample template and assume every resolver works.

A good organizational practice is keeping logical View names stable, centralizing prefix/suffix configuration, and avoiding constructing View names dynamically from user input. Never let clients pass template names directly for Controllers to resolve, as that can expose unintended Views.

## 9. Testing HTML, JSON, and redirect decisions

Some applications serve both HTML and JSON. Clarify which endpoints return Views and which return serialized data through message converters.

For example:

- **GET /orders/42** returns HTML for the detail page.
- **GET /api/orders/42** returns JSON for API clients.
- **POST /orders** redirects to the list page on success.
- **POST /api/orders** returns JSON or a status code per the API contract.

Tests must verify status, `Content-Type`, and response payload. Do not assume every handler flows through a ViewResolver.

If using content negotiation via the **Accept** header, test supported values and the response when no compatible representation exists. In Spring MVC, View-returning handlers and **@ResponseBody** handlers take different execution paths; test against the real configuration.

Avoid selecting Views by manually parsing the **Accept** header string inside individual Controllers. Use framework content negotiation or split endpoints cleanly so contracts remain clear.

## 10. Testing how authorization affects presentation data

A View can show or hide buttons based on permissions. However, hiding a button is merely a presentation decision, not access control.

Example ViewModel field:

~~~java
public record OrderDetailView(
    String orderNumber,
    String statusLabel,
    boolean canCancel
) {}
~~~

Tests must verify that **canCancel** matches the user's permissions and order status. Yet separate tests must verify that cancel requests are rejected at the Service or security layer when an unauthorized user sends a request directly.

Scenarios to test:

- Authorized viewer: receives permitted data.
- Unauthorized user: does not receive a ViewModel containing private data.
- User permitted to view but not cancel: page renders details without the cancel button.
- Direct cancel request is still rejected if unauthorized.
- Data from another tenant never appears in the Model or HTML.

## 11. Testing errors and UI states

A solid View handles failure states clearly. Verify both HTTP status codes and presentation content.

| Case | Status/navigation | Content to verify |
|---|---|---|
| Not found | 404 | Not-found page, no detail data exposed |
| Forbidden | 403 or 404 per policy | Does not disclose resource existence |
| Validation error | Returns form | Field-level errors and valid inputs retained |
| Version conflict | 409/412 or conflict page | Guidance to reload/resolve |
| System error | 500/503 | Generic message, no stack trace |
| Empty list | 200 | Empty state and helpful guidance |
| Session expired | 401 or login redirect | Clear message or login flow |

Do not return status 200 for every error simply because an HTML page is rendered. Status codes are part of the contract with browsers, crawlers, proxies, and automated clients.

## 12. Testing accessible and usable Views

Testing data and View names alone is not enough to prove an interface is usable. For critical pages, verify structure and behavior:

- Every page has a clear main heading.
- Forms associate labels with inputs.
- Validation errors are linked to corresponding fields.
- Current statuses are communicated via text, not color alone.
- Links and buttons have clear accessible names.
- Tables include appropriate headers.
- Navigation landmarks are labeled.
- Dynamic updates use live regions when needed.
- Content remains legible under zoom and keyboard navigation.

Some DOM attributes can be verified using browser automation. Avoid writing assertions tied solely to internal CSS classes when the goal is verifying user behavior.

## 13. Comprehensive testing matrix

| Layer | Target | Tools/approach |
|---|---|---|
| Mapper/ViewModel | Mapping, formatting, null/empty handling, action flags | JUnit, AssertJ |
| Controller | Route, Model, View name, status, redirect | Standalone MockMvc |
| Security boundary | Access control and zero data leaks | Spring Security Test |
| ViewResolver/template | Template exists, fragments/layout render | MockMvc with ApplicationContext |
| HTML output | Content, escaping, links, states | MockMvc integration |
| Browser | DOM, navigation, responsive behavior, keyboard | Browser automation/E2E |

An effective test suite does not re-verify the exact same thing at every layer. Mapper tests verify transformations; Controller tests verify View selection; integration tests verify templates; and E2E tests verify user journeys.

### 13.1. Minimal scenario matrix

| Scenario | Model data | View/Response | Additional checks |
|---|---|---|---|
| Detail exists | Valid `OrderDetailView` | **orders/detail** | HTML renders properly |
| Detail missing | No order | **errors/404**, 404 | No data leaked |
| Non-empty list | Items and metadata | **orders/list** | Pagination links |
| Empty list | Empty items | **orders/list** | Empty state |
| Invalid form | Form and `BindingResult` | **orders/new** | Field-level errors |
| Valid form | Old form Model not needed | Redirect | PRG and flash message |
| Unauthorized | No private data passed | 403/404 | Direct request blocked |
| Malicious HTML input | ViewModel with untrusted text | Corresponding View | Output is escaped |

## 14. Common testing pitfalls

### Verifying only that the Service was called

A test confirming the Service was invoked does not prove the Controller picked the right View, status, or Model. Assert HTTP outcomes and view names.

### Verifying only the View name

A valid View name does not prove the template exists or renders cleanly. Add integration tests using the real ViewResolver and template engine.

### Asserting overly detailed HTML

Comparing full HTML documents causes tests to break on whitespace or markup adjustments that do not affect behavior. Prefer asserting meaningful content and structure.

### Using Entities as presentation test data

Tests depending on large Entities and persistence relationships complicate fixture setup. Use projections/ViewModels or fixture builders suited to the layer under test.

### Ignoring Locale and time zones

Tests running on machines in different time zones may produce inconsistent results. Set Locale and ZoneId explicitly and use fixed timestamps.

### Testing only that a button is hidden

A hidden button does not prove an action is secured. Test server-side authorization on the actual action endpoint.

### Skipping checks for sensitive data

A page may display required details while also leaking internal fields into the Model or HTML. Inspect the ViewModel and response to confirm data is properly scoped.

### Mocking all of MVC in integration tests

If you mock the ViewResolver or template engine, tests cannot catch real template bugs. Mock only out-of-scope dependencies; keep real presentation configuration in render tests.

## 15. Test suite design workflow

1. Define the ViewModel or DTO needed by the screen.
2. List outcome branches that change the View, status, or redirect.
3. Write unit tests for mappers and formatting rules.
4. Write Controller tests to verify View names and Model attributes.
5. Test validation, errors, and redirects against the HTTP contract.
6. Run integration tests with the real ViewResolver and template engine.
7. Verify escaping, sensitive data exclusion, and access control.
8. Use E2E tests for critical UI journeys.
9. When templates or ViewModels change, update the relevant test layer.
10. Keep tests focused on user-visible contracts, avoiding unnecessary implementation coupling.

## Conclusion

Testing presentation data and View selection decisions must cover both the data passed to the UI and the response chosen by the Controller. Unit tests for mappers verify accurate ViewModels; MockMvc verifies routing, Models, statuses, and View names; integration tests confirm that the ViewResolver and template engine render real HTML; and E2E tests verify user journeys. Testing at the right boundaries prevents MVC applications from showing wrong data, choosing wrong pages, leaking information, or discovering template bugs only after deployment.
