# Designing Presentation Data Around View Needs

In the Model–View–Controller (MVC) architecture, the View needs data to display a screen or produce a response for the user. Data in the Model usually reflects business state and concepts, whereas the View needs a curated structure with clear naming tailored for presentation. Therefore, applications typically transform business data into a presentation contract such as a ViewModel or presentation DTO before passing it to the View.

For example, an Order object might contain internal identifiers, customer, line items, status, history, payment details, and ORM relationships. An order detail page only needs a human-readable order number, customer name, formatted total, status label, order date, and available actions. Passing the raw entity directly into a template couples the View to internal structures and may accidentally expose data that should not be displayed.

Good presentation data design establishes clear boundaries: the Model protects business logic, the query layer or application service supplies necessary data, a presenter/mapper converts data into a presentation structure, and the View simply renders that contract.

## 1. Why Does a View Need Its Own Data Contract?

The Model and the View serve two different purposes:

- **Business Model** describes the state, behavior, and rules of the application. Its structure changes when business rules change.
- **View** organizes information so users can understand and interact with it. View needs change with layout, device, language, and user experience.
- **ViewModel / presentation DTO** is the data structure in between, describing precisely what the View needs to receive.

If a View uses an entity directly, a change in the storage structure can break the template. Conversely, designing a dedicated ViewModel allows renaming internal fields or changing how data is stored without forcing View changes, provided the presentation contract is preserved.

For example, an entity might store a customer's first and last name in two separate fields, while the View only needs a single display name. The ViewModel combines the two fields into one value suited to the screen. When customer name storage changes, the template does not need to know.

### Key Benefits

- **Reduced coupling:** The View does not need to know entity structure, ORM relationships, or database tables.
- **Data minimization:** Only fields genuinely needed for display and authorized for viewing are sent.
- **Easier presentation:** Data can be grouped, named, and formatted to match the screen.
- **Contract stability:** Internal Model changes have minimal impact on the View.
- **Testability:** Mappers or presenters can be tested independently with sample input data.
- **Multi-interface support:** HTML pages, mobile apps, and APIs can have dedicated response structures while sharing common business logic.

## 2. Distinguishing Entities, DTOs, and ViewModels

Data objects may look similar yet serve different purposes. Appropriate naming and placement prevent one data type from being used across too many boundaries.

| Type | Purpose | Example |
|---|---|---|
| Entity / Domain object | Represent business state and behavior | Order, Customer |
| Persistence model | Map storage structure when separated from domain | OrderEntity |
| Request DTO / Form | Receive input data from user or API | CreateOrderRequest |
| Application result / Query DTO | Return data from a use case or query | OrderDetailsData |
| ViewModel / Presentation DTO | Provide prepared data for a specific View | OrderDetailsView |
| API response DTO | Describe the public API response contract | OrderDetailsResponse |

Not every application needs all of the above types. Small applications can use a single DTO as query data and ViewModel if both contracts are genuinely identical. When the View's needs diverge from the API or query data, separating them makes boundaries clearer.

### An Entity Is Not a ViewModel

Example entity:

```java
public class Order {
    private UUID id;
    private String orderNumber;
    private Customer customer;
    private List<OrderLine> lines;
    private OrderStatus status;
    private BigDecimal total;
    private String internalNote;
    private Instant createdAt;

    public void confirm() {
        // Order state transition rules.
    }
}
```

An entity may hold relationships, business-oriented fields, and domain behavior. The View does not need access to all of those parts. Passing an entity directly into a template can also cause the template to access lazy relationships, triggering unexpected queries or errors when the persistence context is closed.

A ViewModel for the detail page can be simpler:

```java
public record OrderDetailsView(
    UUID id,
    String orderNumber,
    String customerName,
    String totalText,
    String statusLabel,
    String createdAtText,
    boolean canConfirm,
    boolean canCancel
) {}
```

The View receives the exact fields needed for display. It does not need to know how many relationships Order has or where internalNote is stored.

## 3. Designing the Contract from Screen Needs

The starting point should be the question: what does the user need to know and what actions do they need to take on this screen? From there, determine the data to query and the ViewModel structure.

For an order detail page, it can be broken down into sections:

| Screen Section | Required Data | Design Note |
|---|---|---|
| Header | Order number | Use human-readable code instead of only UUID |
| Customer info | Display name | No need for entire customer entity |
| Summary | Total amount, line count | Already calculated per business rules |
| Status | Status label | Label matching UI language |
| Timestamps | Created date, confirmed date | Formatted by locale and time zone |
| Product list | Name, quantity, unit price, subtotal | Include only authorized display fields |
| Action area | Whether confirm/cancel is available | Display hint only; server re-verifies on command |

From that analysis, design a clearly structured contract:

```java
public record OrderLineView(
    String productName,
    int quantity,
    String unitPriceText,
    String subtotalText
) {}

public record OrderDetailsView(
    UUID id,
    String orderNumber,
    String customerName,
    String totalText,
    String statusLabel,
    String createdAtText,
    List<OrderLineView> lines,
    boolean canConfirm,
    boolean canCancel
) {}
```

A ViewModel can contain nested sub-ViewModels for repeating areas such as line items, addresses, or payment info. This organization keeps templates simple and avoids having the View traverse deep entity relationships.

The contract also needs to specify how missing data is represented:

- A list with no items should be an empty list if the View can render an empty state.
- Optional fields like confirmation timestamp can be null or represented by an optional type consistent with the project.
- Do not use placeholder strings like `N/A`, dashes, or `0` to stand in for missing data if those values could carry real meaning.
- For required fields, ensure the query/presenter always produces a valid value or raises a clear error if source data violates the contract.

Consistent null and empty conventions let the View know when to display a value, when to display an empty state, and when to handle errors.

### Naming by Presentation Meaning

Field names should express what the View needs to understand, without forcing the View to know internal details:

- **customerName** is clearer than **customer**.
- **statusLabel** is clearer than **status** if the value is already a user-facing label.
- **totalText** is clearer than **total** if the value has already been formatted as a string.
- **canConfirm** describes action visibility; it does not mean the endpoint will skip business checks.

Avoid generic names like data1, value, flag, or reusing database column names if they carry no meaning to the View.

## 4. Separating Data Querying from Presentation Formatting

A common flow is for an application/query service to retrieve the necessary data, after which a presenter or mapper transforms it into a ViewModel. The Controller coordinates both steps and passes the result to the View.

```mermaid
flowchart LR
    C[Controller] --> Q[Query service]
    Q --> R[Repository / query]
    R --> D[OrderDetailsData]
    D --> P[Presenter / mapper]
    P --> V[OrderDetailsView]
    V --> T[Template]
```

Example query data type:

```java
public record OrderDetailsData(
    UUID id,
    String orderNumber,
    String customerName,
    BigDecimal total,
    String currencyCode,
    OrderStatus status,
    Instant createdAt,
    List<OrderLineData> lines,
    boolean canConfirm,
    boolean canCancel
) {}
```

OrderDetailsData carries explicitly typed data, not necessarily formatted into display strings yet. The Presenter converts that data into a structure suited to the locale and screen.

Example presenter:

```java
@Component
@RequiredArgsConstructor
public class OrderDetailsPresenter {
    private final MessageSource messages;

    public OrderDetailsView present(
            OrderDetailsData data,
            Locale locale,
            ZoneId userZone) {

        NumberFormat money = NumberFormat.getCurrencyInstance(locale);
        money.setCurrency(Currency.getInstance(data.currencyCode()));

        DateTimeFormatter dateTime = DateTimeFormatter
            .ofLocalizedDateTime(FormatStyle.MEDIUM)
            .withLocale(locale)
            .withZone(userZone);

        List<OrderLineView> lines = data.lines().stream()
            .map(line -> new OrderLineView(
                line.productName(),
                line.quantity(),
                money.format(line.unitPrice()),
                money.format(line.subtotal())
            ))
            .toList();

        return new OrderDetailsView(
            data.id(),
            data.orderNumber(),
            data.customerName(),
            money.format(data.total()),
            statusLabel(data.status(), locale),
            dateTime.format(data.createdAt()),
            lines,
            data.canConfirm(),
            data.canCancel()
        );
    }

    private String statusLabel(OrderStatus status, Locale locale) {
        return messages.getMessage(
            "order.status." + status.name(), null, locale
        );
    }
}
```

This abridged example illustrates the presenter's role. MessageSource retrieves labels from the message bundle by locale. NumberFormat uses the currency code accompanying the query data, while DateTimeFormatter formats timestamps using the user's time zone. Supporting classes like OrderLineData are omitted to focus on the contract.

The Controller supplies the ViewModel to the template:

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/orders")
public class OrderPageController {
    private final OrderQueryService orderQueryService;
    private final OrderDetailsPresenter presenter;
    private final UserPreferencesService userPreferencesService;

    @GetMapping("/{id}")
    public String details(
            @PathVariable UUID id,
            Locale locale,
            @AuthenticationPrincipal AppPrincipal principal,
            Model model) {

        OrderDetailsData data = orderQueryService.getDetails(id);
        ZoneId userZone = userPreferencesService.zoneFor(principal.userId());
        model.addAttribute("order", presenter.present(data, locale, userZone));
        return "orders/details";
    }
}
```

In Spring MVC, Model here is the attribute container for the template. It is not a business entity. The Controller does not need to pass the entire Order into the template; it supplies a prepared OrderDetailsView object.
The example assumes the application has a UserPreferencesService to fetch the time zone from the user profile; ZoneId is not a default Spring MVC parameter automatically resolved in every configuration.

## 5. The View Only Renders Prepared Data

Templates can display the ViewModel using simple expressions. For example, the template reads orderNumber, customerName, totalText, statusLabel, and createdAtText to render the heading, summary, and line item list. A condition like canConfirm can decide whether to show the confirm button.

Abridged Thymeleaf example:

```html
<h1 th:text="${order.orderNumber}">ORD-1001</h1>
<p th:text="${order.customerName}">Nguyen An</p>
<p th:text="${order.totalText}">1.250.000 ₫</p>
<p th:text="${order.statusLabel}">Confirmed</p>
<ul>
  <li th:each="line : ${order.lines}"
      th:text="${line.productName}">Keyboard</li>
</ul>
<button th:if="${order.canConfirm}">Confirm</button>
```

The template reads and presents data. It does not calculate totals itself, query products, decide whether the user has permission to confirm, or update state. The canConfirm condition merely tells the UI whether to render the button; the endpoint must still authenticate, authorize, and verify current state upon receiving the POST.

## 6. Presentation Data and Business Data Must Keep Proper Types

A ViewModel can contain both typed values and formatted values. Which type to choose depends on where presentation responsibility lives:

| Data | Recommended Type in Query Data | Possible Type in ViewModel |
|---|---|---|
| Money | BigDecimal with currency code | Formatted String or separate amount and currency |
| Timestamp | Instant, OffsetDateTime | String by locale/time zone or typed timestamp |
| Status | Enum / domain type | String label and status code if needed |
| Action capability | Policy result as boolean or capability | boolean canConfirm to control display |
| Identifier | UUID or identifier type | UUID/String depending on route contract |
| Quantity | int / long / BigDecimal per business logic | Numeric type or string per UI format |

Do not convert money to double just for formatting, because binary floating-point types can introduce rounding errors. Keep BigDecimal or an appropriate monetary type for calculations, formatting into a string only at the presentation layer.

For dates and times, do not store formatted strings as business state. Keep a meaningful time type such as Instant and convert it to a time zone and locale when presenting. If multiple Views need different formats, each presenter can generate strings for its own context.

## 7. Designing Data by Permission and Least Privilege

A ViewModel is a data boundary sent to the UI, so it should include only the fields the current user is permitted to view. Do not return the entire entity and rely on the template to hide sensitive fields.

For example, an order may contain:

- Internal notes for staff.
- Payment details or transaction IDs.
- Shipping address.
- Customer contact information.
- Internal audit history.

A customer page may only need the name and order number; a staff page may additionally need internal notes if that person is authorized. You can create two separate ViewModels or build one structure shaped by an access policy.

Do not rely solely on a boolean isAdmin field in the template to decide whether to display sensitive data if that data has already been sent down to the browser. Data filtering must happen on the server side before generating the response.

### Avoiding Mass Assignment on Input

The presentation contract covers outbound data, whereas the Request DTO/Form covers inbound data. Do not use the same entity for both directions. For instance, a user may send a note, but must not send status, ownerId, or total.

```java
public record ConfirmOrderRequest(
    @Size(max = 300) String note
) {}
```

The Controller converts permitted fields into a command. The Model determines the new state based on business rules. This prevents clients from setting sensitive fields by adding attributes to the request.

## 8. Data for Lists, Filters, and Pagination

List Views usually need more than an array of entities. They may need row contents, active filters, total result counts, page numbers, and bulk actions.

Example:

```java
public record OrderListItemView(
    UUID id,
    String orderNumber,
    String customerName,
    String totalText,
    String statusLabel
) {}

public record PageInfoView(
    int page,
    int size,
    long totalElements,
    int totalPages,
    boolean hasPrevious,
    boolean hasNext
) {}

public record OrderListView(
    List<OrderListItemView> items,
    String searchText,
    String selectedStatus,
    PageInfoView pageInfo
) {}
```

This contract tells the View:

- Which data rows to display.
- Which filters are currently selected to preserve form state.
- What the current page is and whether previous/next pages exist.
- Total results to display pagination info.

Do not load all data and paginate inside the template if the dataset can be large. The query service should apply filtering and pagination at the data source. The ViewModel holds only the current page of results and metadata needed for display.

When list data can change while the user navigates pages, total counts or total pages can shift over time. The contract should explicitly state whether pages are 0-based or 1-based, how out-of-range pages are handled, and the default sort order.

## 9. How Can Data Contracts Change?

A ViewModel is also a contract between the data-preparation layer and the View. When changing fields, consider the impact on templates, components, tests, and active consumers.

| Change | Possible Impact | Handling |
|---|---|---|
| Add optional field | Old Views can ignore it | Can be added compatibly if old field meaning does not change |
| Remove or rename field | Referencing templates may fail | Update synchronously or maintain a transition period |
| Change data type | Clients may fail to convert | Treat as breaking contract change, update consumers and tests |
| Change field meaning | UI may display wrong info despite unchanged name | Use a new name or explicit contract version |
| Change nested structure | Templates and mappers need updates | Change only when genuine presentation needs require it |
| Add sensitive field | May expose data | Evaluate permissions and purpose before adding |

For an internal ViewModel used only by one template within the same application, producer and consumer can be updated simultaneously. For public APIs or multiple independent clients, consider versioning, backward compatibility, and transition windows.

Do not add versions to every ViewModel from the start. Versioning is useful when independent consumers cannot be updated simultaneously; for internal contracts deployed in the same release, refactoring and testing are usually sufficient.

## 10. Avoiding Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Passing entities directly to templates | View couples to ORM, deep relations, and internal fields | Create ViewModels tailored to screen needs |
| Using one DTO for every screen | DTO has excessive unused or missing fields, hard to understand | Create contracts per presentation need when differences matter |
| Putting business rules in presenter | Rules tied to one UI and bypassed on other channels | Keep rules in Model/policy/application service |
| Formatting money with double | Precision errors may occur | Keep BigDecimal, format in presentation layer |
| Returning sensitive data and hiding via CSS/template | Data remains present in the response | Filter data server-side by permissions |
| View accessing lazy relationships | Unexpected queries or persistence context errors | Query required data and map before rendering |
| Computing full lists in View | Complex templates and excessive data loading | Query service handles filtering, pagination, and needed aggregation |
| Using ViewModel as request model | Client can resubmit display-only fields | Separate Request DTO/Form and ViewModel/Response DTO |
| Skipping mapper/presenter tests | Formatting bugs or missing fields hard to catch | Unit test transformations and test template/response |

## 11. Testing Presentation Contracts

Testing can occur at multiple levels:

| Test Type | What to Verify | Example |
|---|---|---|
| Query service unit test | Fetches necessary data, applies filters accurately | List contains only current customer's orders |
| Presenter/mapper unit test | Converts data into ViewModel accurately | Money, time, and status labels match locale |
| Data permission test | Sensitive fields absent for unauthorized users | internalNote missing from customer ViewModel |
| Controller test | Correct ViewModel passed to View or response | Attribute order has type OrderDetailsView |
| Template/API test | Consumer uses contract properly | Status label and line items rendered properly |
| Compatibility test | Contract changes do not break existing clients | API response keeps required fields and stable types |

Example presenter unit test:

```java
@Test
void mapsOrderDataToPresentationFields() {
    OrderDetailsData data = new OrderDetailsData(
        UUID.fromString("00000000-0000-0000-0000-000000000001"),
        "ORD-1001",
        "Nguyễn An",
        new BigDecimal("1250000"),
        "VND",
        OrderStatus.CONFIRMED,
        Instant.parse("2026-11-19T02:30:00Z"),
        List.of(),
        false,
        true
    );

    OrderDetailsView view = presenter.present(
        data, Locale.forLanguageTag("vi-VN"), ZoneId.of("Asia/Ho_Chi_Minh")
    );

    assertEquals("ORD-1001", view.orderNumber());
    assertEquals("Nguyễn An", view.customerName());
    assertEquals("Đã xác nhận", view.statusLabel());
    assertFalse(view.canConfirm());
    assertTrue(view.canCancel());
}
```

The example assumes the presenter has been configured with Vietnamese labels and appropriate currency formatting. In real tests, fix the locale, time zone, and clock if data depends on time so results stay deterministic across environments.

## 12. Checklist for Designing View Data

- Have we clearly identified what the user needs to know and do on the screen?
- Does the ViewModel contain only the necessary fields, avoiding passing the entire entity?
- Do field names express presentation meaning clearly?
- Does business data retain appropriate types prior to formatting?
- Are money, timestamps, and labels formatted for the appropriate locale/time zone?
- Have sensitive fields been stripped on the server side according to access permissions?
- Is list data filtered and paginated in the query service?
- Are Request DTO/Form separated from ViewModel/Response DTO?
- Does the presenter/mapper have clear conversion responsibility without containing domain rules?
- Is the contract tested at the mapper, Controller, and View/consumer levels?
- If the contract changes, can consumers be updated or versioned safely?

## Conclusion

Designing presentation data around View needs starts from the content and actions users require on screen. The application queries business data, converts it into a ViewModel or presentation DTO with clear fields, restricts it by permissions, and formats it appropriately. The View simply reads this contract to render. Separating presentation contracts from entities and request models reduces UI coupling to business internals, provides better data control, and makes screen changes easier to test.
