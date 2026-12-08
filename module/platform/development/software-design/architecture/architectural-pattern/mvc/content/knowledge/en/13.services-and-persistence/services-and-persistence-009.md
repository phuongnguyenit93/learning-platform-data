# Mapping Business Results to Presentation Data

In the Model–View–Controller (MVC) architecture, the business layer processes use cases and returns results meaningful to the application. The Controller receives those results and prepares data for the View to render or for an API to return to clients. This transformation work is called presentation mapping.

Business results and presentation data serve two distinct purposes. The Model may represent an order using domain objects, status rules, currency value objects, and customer relationships. The View only needs the customer's name, order number, line items, formatted total, or a screen-appropriate status label. An API may need a stable JSON structure, whereas an HTML page needs a ViewModel convenient for templates.

Passing entities or internal domain objects directly to the View couples the UI to storage structures and risks exposing unauthorized fields. Letting the View recalculate business rules can cause different screens to produce inconsistent results. Explicit mapping preserves boundaries: business logic decides what happened; the presentation layer decides how to express that outcome.

## 1. Why Map Results?

Suppose a view-order-details use case returns an `Order` along with its lines and payment info. A detail page might need:

- Order number and creation timestamp.
- Recipient name and shipping address.
- Product name, quantity, and unit price for each line.
- Subtotal, shipping fee, and payable total.
- Order status and actions the current user can take.

Meanwhile, an order list needs only order number, creation date, total, and status. A mobile app API might additionally need currency codes and navigation fields.

A business object should not change its structure just to satisfy individual screens. Instead, each interface receives a projection or DTO tailored to its needs.

~~~mermaid
flowchart TD
    U[HTTP Request] --> C[Controller]
    C --> A[Application Service / Use case]
    A --> D[Domain Model and Repository]
    D --> A
    A --> R[Use case result]
    R --> M[Presentation Mapper]
    M --> V1[ViewModel for HTML page]
    M --> V2[Response DTO for JSON API]
    V1 --> H[View Template]
    V2 --> J[HTTP JSON Response]
~~~

This flow separates three responsibilities:

1. The Application Service orchestrates the use case and returns a business-meaningful result.
2. The Presentation Mapper selects and transforms data to match the display contract.
3. The View or serializer presents the data as HTML, JSON, or another response format.

In small applications, the Controller can perform simple mapping directly in handlers. When mapping spans many fields, many screens, or presentation rules, extract a mapper or assembler so it is easy to test and reuse.

## 2. Distinguishing Domain Model, Use Case Result, and ViewModel

The following data types often look similar in shape yet carry distinct meanings:

| Data Type | Purpose | Example |
|---|---|---|
| Domain Model / Entity | Protect state and business rules | `Order`, `OrderLine`, `Money` |
| Application result | Describe the outcome of a use case | `OrderDetailsResult`, `PlaceOrderResult` |
| ViewModel | Supply data for a screen or template | `OrderDetailViewModel` |
| Response DTO | Publish a data contract for API clients | `OrderDetailResponse` |
| Persistence projection | Fetch only needed columns from storage | `OrderListRow` |

The Domain Model can contain behavioral methods like computing totals, confirming payment, or checking cancellability. A ViewModel is typically selected and structured for easy template rendering. A Response DTO is a public contract; changing it can affect integrated clients.

An Application Result serves as a stable output of a use case, not necessarily an entity. It may carry IDs, business values, result codes, or data needed by the presentation layer. The application layer should not have to know which HTML template consumes that result.

Not every application needs all five object types. For a simple page, the Controller can map directly from an application result to a ViewModel. What matters is avoiding making persistence entities the default presentation contract for every screen and API.

## 3. Design Principles for Presentation Data

### 3.1. Expose Only Fields the Interface Needs

A ViewModel should contain the fields needed for that screen. If a list page only needs the customer's name, do not pass the entire `Customer` entity with address, phone number, internal notes, and account metadata to the template.

### 3.2. Keep Business Rules in the Model or Use Case

A mapper can convert status `ORDER_SHIPPED` into the display label "Shipping". A mapper should not decide whether an order can be cancelled by duplicating status rules. Business decisions must come from the use case or authoritative policy.

### 3.3. Never Let Views Query Data Themselves

Templates should receive data prepared by the Controller or application layer. If a View calls repositories or lazy-loads entity associations, data access flows become unpredictable and prone to N+1 queries.

### 3.4. Format at the Right Layer

A ViewModel can hold typed values such as `BigDecimal`, `LocalDate`, or `Instant` for the template to format by locale. For APIs, response DTOs should retain stable machine-readable representations, such as decimal numbers and currency codes or ISO date strings. Never use human-formatted strings as inputs for calculations.

### 3.5. Do Not Expose Internal Structure

Entities may contain password hashes, internal notes, moderation flags, ownership metadata, or technical columns. Map only fields permitted for disclosure. Do not rely on a template "not rendering" a field as a security measure; if a field is serialized into JSON, the client still receives it.

## 4. Business Domain Example: Orders

The following snippets illustrate distinct types; each public type resides in its respective Java file and standard imports are omitted in some snippets.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record Money(BigDecimal amount, String currency) {
}

public record OrderLine(
        String productName,
        int quantity,
        Money unitPrice
) {
    public OrderLine {
        if (quantity < 1) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
    }

    public Money lineTotal() {
        return new Money(
                unitPrice.amount().multiply(BigDecimal.valueOf(quantity)),
                unitPrice.currency()
        );
    }
}

public enum OrderStatus {
    PLACED,
    PAID,
    SHIPPED,
    CANCELLED
}

public record Order(
        long id,
        String customerName,
        Instant createdAt,
        List<OrderLine> lines,
        Money shippingFee,
        OrderStatus status
) {
    public Order {
        lines = List.copyOf(lines);
    }

    public Money total() {
        BigDecimal linesTotal = lines.stream()
                .map(line -> line.lineTotal().amount())
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        boolean currencyMatches = lines.stream()
                .allMatch(line -> line.unitPrice().currency()
                        .equals(shippingFee.currency()));
        if (!currencyMatches) {
            throw new IllegalStateException(
                    "Cannot sum monetary amounts with different currencies"
            );
        }

        return new Money(
                linesTotal.add(shippingFee.amount()),
                shippingFee.currency()
        );
    }
}
~~~

This is an illustrative example of data structures. In a real application, `Money` must enforce currency code rules, precision, and cross-currency addition policies. `Order` can be a domain aggregate with state-transition behaviors. When using JPA, persistent entities are typically classes with identity and lifecycle; `record` is used here simply to illustrate data and calculations.

The application service can return a use case result:

~~~java
public record OrderDetailsResult(
        long orderId,
        String customerName,
        Instant createdAt,
        List<OrderLineResult> lines,
        Money shippingFee,
        OrderStatus status,
        Money total,
        boolean cancellationAllowed
) {
}

public record OrderLineResult(
        String productName,
        int quantity,
        Money unitPrice,
        Money lineTotal
) {
}
~~~

The service is responsible for loading data and coordinating business policies. The total is computed by the Model, which enforces same-currency addition rules; do not let each View compute totals using its own formula.

~~~java
@Service
public class OrderQueryService {
    private final OrderRepository orders;
    private final OrderCancellationPolicy cancellationPolicy;

    public OrderQueryService(
            OrderRepository orders,
            OrderCancellationPolicy cancellationPolicy
    ) {
        this.orders = orders;
        this.cancellationPolicy = cancellationPolicy;
    }

    public OrderDetailsResult getDetails(long orderId, long actorId) {
        Order order = orders.findForCustomer(orderId, actorId)
                .orElseThrow(OrderNotFoundException::new);

        return new OrderDetailsResult(
                order.id(),
                order.customerName(),
                order.createdAt(),
                order.lines().stream()
                        .map(line -> new OrderLineResult(
                                line.productName(),
                                line.quantity(),
                                line.unitPrice(),
                                line.lineTotal()
                        ))
                        .toList(),
                order.shippingFee(),
                order.status(),
                order.total(),
                cancellationPolicy.canCancel(order, actorId)
        );
    }
}
~~~

In the example, the repository scopes the order to `actorId` and the policy determines whether the user can cancel. This is a critical point: a mapper cannot substitute for access control or business rules. The use case must return only data the caller is authorized to view.

## 5. Mapping to a ViewModel for HTML

HTML pages often need field names aligned with presentation language. For instance, a template needs localized status strings, total info, and a flag indicating whether to show a cancel button.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderDetailViewModel(
        String orderNumber,
        String customerName,
        Instant createdAt,
        List<OrderLineViewModel> lines,
        BigDecimal totalAmount,
        String currency,
        String statusLabel,
        boolean cancellationAvailable
) {
}

public record OrderLineViewModel(
        String productName,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal lineTotal
) {
}
~~~

The mapper converts the application result into a ViewModel:

~~~java
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class OrderViewModelMapper {
    public OrderDetailViewModel toDetail(OrderDetailsResult result) {
        List<OrderLineViewModel> lines = result.lines().stream()
                .map(line -> new OrderLineViewModel(
                        line.productName(),
                        line.quantity(),
                        line.unitPrice().amount(),
                        line.lineTotal().amount()
                ))
                .toList();

        return new OrderDetailViewModel(
                "ORD-" + result.orderId(),
                result.customerName(),
                result.createdAt(),
                lines,
                result.total().amount(),
                result.total().currency(),
                statusLabel(result.status()),
                result.cancellationAllowed()
        );
    }

    private String statusLabel(OrderStatus status) {
        return switch (status) {
            case PLACED -> "Placed";
            case PAID -> "Paid";
            case SHIPPED -> "Shipping";
            case CANCELLED -> "Cancelled";
        };
    }
}
~~~

The example above illustrates mapping for presentation purposes. The `cancellationAvailable` flag should only be derived from an authoritative policy/use case outcome if cancellation eligibility depends on more than order status. Hiding the button in the View does not replace permission and state checks when the user submits a cancel command.

`statusLabel` in the example returns fixed labels for illustration. In multilingual applications, use `MessageSource` or the View's localization mechanism to resolve labels by request `Locale`. Do not store translated labels in the domain model; business status remains a stable code such as `PLACED` or `SHIPPED`.

~~~java
import java.util.Locale;
import org.springframework.context.MessageSource;

public class LocalizedOrderLabelMapper {
    private final MessageSource messages;

    public LocalizedOrderLabelMapper(MessageSource messages) {
        this.messages = messages;
    }

    public String statusLabel(OrderStatus status, Locale locale) {
        String key = "order.status."
                + status.name().toLowerCase(Locale.ROOT);
        return messages.getMessage(key, null, locale);
    }
}
~~~

Corresponding message keys are declared in per-language resource bundles, such as `order.status.placed`. `Locale` comes from the request context resolved by Spring MVC.

The Controller only coordinates fetching the result and selecting the View:

~~~java
@Controller
public class OrderPageController {
    private final OrderQueryService orders;
    private final OrderViewModelMapper mapper;

    public OrderPageController(
            OrderQueryService orders,
            OrderViewModelMapper mapper
    ) {
        this.orders = orders;
        this.mapper = mapper;
    }

    @GetMapping("/orders/{id}")
    public String detail(
            @PathVariable long id,
            @AuthenticationPrincipal CurrentUser user,
            Model model
    ) {
        OrderDetailsResult result = orders.getDetails(id, user.id());
        model.addAttribute("order", mapper.toDetail(result));
        return "orders/detail";
    }
}
~~~

The template only reads the ViewModel. The fragment receives the `order` attribute from the model and uses it as the object context:

~~~html
<section th:object="${order}">
  <h1>Order <span th:text="*{orderNumber}"></span></h1>
  <p>Customer: <span th:text="*{customerName}"></span></p>
  <p>Status: <span th:text="*{statusLabel}"></span></p>
  <p>
    Total:
    <span th:text="*{totalAmount}"></span>
    <span th:text="*{currency}"></span>
  </p>
<button th:if="*{cancellationAvailable}">Request cancellation</button>
</section>
~~~

The template does not need to know about repositories, entity relationships, or how totals are calculated. It receives data already organized for display.

## 6. Mapping to a Response DTO for a JSON API

A Response DTO is the contract consumed by API clients. It needs to be stable, strongly typed, and independent of template names or persistence structures.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderDetailResponse(
        String orderNumber,
        String customerName,
        Instant createdAt,
        List<OrderLineResponse> lines,
        BigDecimal totalAmount,
        String currency,
        String status
) {
}

public record OrderLineResponse(
        String productName,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal lineTotal
) {
}
~~~

The API mapper can differ from the HTML mapper:

~~~java
import org.springframework.stereotype.Component;

@Component
public class OrderResponseMapper {
    public OrderDetailResponse toResponse(OrderDetailsResult result) {
        var lines = result.lines().stream()
                .map(line -> new OrderLineResponse(
                        line.productName(),
                        line.quantity(),
                        line.unitPrice().amount(),
                        line.lineTotal().amount()
                ))
                .toList();

        return new OrderDetailResponse(
                "ORD-" + result.orderId(),
                result.customerName(),
                result.createdAt(),
                lines,
                result.total().amount(),
                result.total().currency(),
                statusCode(result.status())
        );
    }

    private String statusCode(OrderStatus status) {
        return switch (status) {
            case PLACED -> "PLACED";
            case PAID -> "PAID";
            case SHIPPED -> "SHIPPED";
            case CANCELLED -> "CANCELLED";
        };
    }
}
~~~

The API Controller returns the response DTO:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderApiController {
    private final OrderQueryService orders;
    private final OrderResponseMapper mapper;

    public OrderApiController(
            OrderQueryService orders,
            OrderResponseMapper mapper
    ) {
        this.orders = orders;
        this.mapper = mapper;
    }

    @GetMapping("/{id}")
    public OrderDetailResponse detail(
            @PathVariable long id,
            @AuthenticationPrincipal CurrentUser user
    ) {
        return mapper.toResponse(orders.getDetails(id, user.id()));
    }
}
~~~

The API keeps timestamps as `Instant` so the serializer emits JSON representations according to the published configuration. Clients can format times in their device's locale and timezone. If the API contract requires a different format, define serializers and versioning explicitly; do not arbitrarily reformat date strings by user locale.

## 7. Should ViewModels and Response DTOs Be Shared?

They can be shared when both interfaces genuinely share the same data contract and lifecycle of change. However, HTML ViewModels and API responses usually evolve along different needs.

| Aspect | HTML ViewModel | API Response DTO |
|---|---|---|
| Consumer | Server-side templates | External clients or other applications |
| Field names | Convenient for the screen | Stable per API contract |
| Display data | May include labels, UI flags, grouped sections | Should be meaningful, machine-friendly data |
| Locale | May follow request locale | Usually neutral, stable representation |
| Backward compatibility | Often changes alongside templates | Requires version and client compatibility management |
| Security | Only data needed to render | Only data authorized for API disclosure |

Do not put UI flags such as `isExpanded`, `selectedTab`, or `showHelp` into API responses if they are merely local state of one screen. Conversely, an API may need IDs, status codes, and resource links that a template does not display.

When both shapes are identical, a neutral DTO can be shared. Once their purposes or lifecycles diverge, split them so an HTML UI change does not inadvertently break an API contract.

## 8. Manual Mapping, Dedicated Mappers, and Mapping Libraries

### 8.1. Manual Mapping

Manual mapping uses constructors or factories to assign each field. This is explicit, readable, and works well when DTOs have few fields or custom conversion rules.

Advantages:

- Clearly shows exactly which fields are exposed externally.
- Easy to place small presentation logic such as labels or code formatting.
- Easy to spot sensitive fields accidentally copied into a response.

The drawback is boilerplate when many DTOs share similar shapes. Avoid writing an opaque generic mapper or auto-mapping every field just to eliminate repetition.

### 8.2. Dedicated Mapper/Assembler

A purposefully named mapper such as `OrderDetailMapper` or `CustomerSummaryAssembler` consolidates transformation logic and creates a dedicated testing seam. Mappers generally do not access repositories and do not enforce business rules. They accept loaded data and return presentation structures.

If a mapper needs to call multiple repositories to fetch missing fields, revisit the use case or query service boundary. Data loading should stay in the application/query layer to prevent hidden queries during mapping.

### 8.3. MapStruct

When many DTOs have direct property mappings, MapStruct can generate mapping code at compile time. Fields requiring special rules should still be declared explicitly:

~~~java
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;

@Mapper(componentModel = "spring")
public interface CustomerMapper {
    @Mapping(target = "displayName", source = "fullName")
    @Mapping(target = "customerCode", source = "id")
    CustomerSummaryResponse toSummary(Customer customer);
}
~~~

MapStruct reduces boilerplate and catches certain mapping errors at compile time. However, the library does not decide which data is permitted to be exposed, does not replace authorization checks, and should not blindly map an entire entity out to an API. Explicitly declare ignores or mappings for sensitive fields and inspect generated code.

Status codes returned in APIs are part of the public contract. When renaming or changing codes, account for backward compatibility and versioning; do not let internal enum renames automatically alter API responses.

## 9. Mapping Collections, Nested Associations, and Avoiding N+1

A use case result may contain lists or nested associations. The mapper must transform each element into an appropriate DTO while paying attention to whether data has already been loaded.

For example, `Order` has many `OrderLine` items and each line references a `Product`. If a mapper calls `product.getName()` on a lazy association for each line, the ORM can fire an extra query per product—the N+1 query problem.

Solutions usually belong in the query layer:

- Use fetch joins or entity graphs when loading a specific set of associations.
- Use DTO projections in queries to select only needed columns.
- Load related data in a single query or a controlled number of queries.
- Avoid letting mappers call repositories inside loops.
- Limit collection sizes and paginate large lists.

Mappers should operate on pre-prepared data. They should never trigger unexpected queries or require keeping a persistence session open merely for templates to read lazy fields.

## 10. Projections for Lists and Pagination

List pages typically need far less data than detail pages. Do not load entire aggregates for hundreds of items just to show a few columns.

You can define a projection for a list row:

~~~java
public record OrderListRow(
        long id,
        Instant createdAt,
        String customerName,
        BigDecimal totalAmount,
        String currency,
        OrderStatus status
) {
}
~~~

The query service returns a page of results:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

@Service
public class OrderListQueryService {
    private final OrderReadRepository repository;

    public OrderListQueryService(OrderReadRepository repository) {
        this.repository = repository;
    }

    public Page<OrderListRow> search(long actorId, Pageable pageable) {
        return repository.findRowsForActor(actorId, pageable);
    }
}
~~~

The Controller can map `Page` into a ViewModel containing items and pagination metadata:

~~~java
public record PageViewModel<T>(
        List<T> items,
        int page,
        int pageSize,
        long totalElements,
        int totalPages,
        boolean hasNext,
        boolean hasPrevious
) {
}
~~~

Do not expose Spring's internal `Page` object directly as a long-term API contract if clients expect a stable structure. Map it into a response DTO with explicitly published pagination fields. Also enforce server-side page size caps so clients cannot request huge payloads.

## 11. Null Values, `Optional`, and Missing Data

Mapping must clearly define how missing values are handled:

- Does `null` mean unknown, absent, or unset?
- Should a field be omitted from JSON or appear with a `null` value?
- For partial updates, does a missing field mean keep unchanged or clear the value?
- Should the View display an empty string, a dash, or a "Not available" notice?

Do not turn every `null` into an empty string inside a shared mapper. Meaning depends on the field and UI. For example, a missing phone number might render as "Not updated," while an undetermined delivery date might render as "Pending confirmation."

`Optional` is useful at query boundaries to signal presence or absence of a result. DTOs usually use nullable fields or an explicit contract structure. Avoid using `Optional` as a field type across all DTOs if serializers and clients lack conventions supporting it.

For JSON APIs, agree on three representations: omitted field, `null` field, and valued field. In `PATCH` requests, these three states can carry different semantics and must be documented in the contract.

## 12. Mapping Business Errors to Presentation Responses

Use case outcomes are not always successful. The presentation layer must translate errors into helpful feedback for users or clients.

Examples:

| Business/Technical Error | Appropriate Representation |
|---|---|
| Order not found or outside access scope | 404 page or API 404 per policy |
| Insufficient stock | Message explaining requested quantity cannot be fulfilled |
| Shipped order cannot be cancelled | Status conflict message, typically HTTP 409 for APIs |
| Malformed input | Field errors or API 400 |
| Unexpected system error | Generic error page or safe API 500 |

Never include stack traces, SQL queries, internal class names, or sensitive details in ViewModels or responses. Use stable error codes for client handling and localized messages for human users.

In Spring MVC, Controllers can handle errors at the handler level for tailored experiences; shared errors should be mapped via `@ControllerAdvice` and `@ExceptionHandler`. Success-data mappers must not turn exceptions into fake success responses.

## 13. Access Control and Sensitive Data

Mapping is an important gate controlling what data leaves the server, though not the sole place for security enforcement.

- Queries/use cases must scope resources by user or tenant before returning results.
- Response DTOs contain only fields the client is allowed to see.
- Never serialize entities with internal fields or uncontrolled associations directly.
- Never assume hiding a field in a template protects the data.
- Never log secrets in mapping or serialization errors.
- For multi-tenant lists, data scope filters must be enforced in queries or authoritative business layers.

For example, a mapper might omit `internalNote`, yet if the query service loads all sensitive notes for every user and relies solely on the mapper to strip them, sensitive data still traverses unneeded layers. Better to restrict data right in the query/use case and keep a DTO allowlist at the presentation boundary.

## 14. Testing Mappings

Mappers are typically pure data transformers and can be unit tested without starting Spring or a database.

Scenarios to test:

1. **Basic field mapping:** IDs, names, dates, statuses, and amounts map accurately.
2. **Collections:** line item lists preserve expected counts and ordering per contract.
3. **Missing values:** `null` is handled properly per field and View.
4. **Enums:** each business status has its corresponding code or presentation label.
5. **Money and dates:** mappers retain typed values; locale formatting is tested in presentation layers.
6. **Security:** internal fields such as password hashes, internal notes, or owner metadata never appear in DTOs.
7. **Access control:** queries/use cases never return resources outside the caller's scope.
8. **Pagination:** total items, total pages, and navigation flags remain consistent.
9. **Query performance:** mapping triggers no N+1 or hidden repository access.
10. **API compatibility:** responses preserve published schemas when internal entity structures change.

`MockMvc` can verify endpoints return the right JSON or View name, while unit tests on mappers isolate transformation logic. With MapStruct, test both generated mappings and explicitly ignored fields.

## 15. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Returning entities directly to APIs | Leaks internal fields and couples clients to persistence | Use response DTO allowlists |
| Putting business rules in mappers | Use cases may apply inconsistent rules | Let Models/services decide; mappers only represent |
| Templates calling repositories or lazy relations | N+1 queries and persistence coupling | Prepare projections before rendering |
| Sharing one DTO across all Views and APIs | UI fields and public contracts get mixed | Split by purpose when needs diverge |
| Mappers querying data inside loops | Hidden queries, unpredictable performance | Load data in the query layer |
| Serializing full Spring `Page` or framework entities | API contract depends on library internals | Create explicit response DTOs |
| Turning every `null` into an empty string | Loses missing-data semantics | Define display behavior per field |
| Relying on mappers as the only authorization check | Sensitive data is still loaded or processed | Enforce permissions in queries/use cases and filter DTOs |
| Recomputing totals separately in every View | Screens display inconsistent results | Compute once using business rules |

## 16. Presentation Mapping Design Checklist

Before completing a Controller or endpoint, confirm:

- Does the use case result clearly express business meaning?
- Is the ViewModel or response DTO tailored to its exact consumer?
- Are any unneeded or sensitive fields being exposed?
- Do business rules live in the Model/application service instead of mappers?
- Do mappers transform already-loaded data only, without hidden repository queries?
- Do collections and nested associations avoid N+1 queries?
- Do `null` values, enums, dates, currencies, and locales have explicit contracts?
- Do large lists use projections and pagination?
- Are business errors mapped to safe, understandable responses?
- Do unit tests cover mappings, boundary values, and sensitive fields?

Mapping business results to presentation data keeps MVC boundaries clear between how the application works and how users or clients see outcomes. Application services and Models determine valid results according to business rules; ViewModels and response DTOs express those results per contract. With deliberate mapping, interfaces can evolve without forcing structural changes on the business domain or exposing internal data.
