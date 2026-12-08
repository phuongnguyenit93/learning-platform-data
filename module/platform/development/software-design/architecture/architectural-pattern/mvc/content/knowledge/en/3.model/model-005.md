# Distinguishing the Business Model and the Presentation Data Model

In MVC (Model–View–Controller), the word **Model** is often used to refer to the data and state the application works with. However, in a real-world web application, several types of objects carry data while serving different purposes. An object representing an order and protecting business rules does not necessarily have to look like the object holding the fields an order detail page needs to display.

Distinguishing the **Business Model** (Domain Model) from the **Presentation Data Model** (Presentation Model or View Model) helps assign the right responsibility to each object. The business model expresses the concepts and rules of the application domain. The presentation data model organizes data according to the needs of a screen or response format. Separating these two concerns keeps business logic decoupled from the UI, while allowing the UI to change presentation without distorting the domain model.

## 1. Why Distinguish Types of Models?

A feature to view order details may need to know:

- Which customer the order belongs to, what line items it has, and what status it is in.
- Which rules govern total calculation, which statuses the order can transition to, and when cancellation is allowed.
- That the web page needs to display the order number, formatted order date, readable status label, currency-formatted total, and whether an action button should appear.

All of this information relates to the same order, yet it does not share the same nature. Pricing and state transition rules are business rules. Date strings, status labels, and table row layouts are presentation concerns. If everything is placed into one object, UI changes can impact business logic; conversely, a business rule can end up duplicated across multiple screens.

In this lesson, three concepts must be understood:

- **Business Model** describes concepts, state, relationships, and behaviors meaningful in the problem domain.
- **Presentation Data Model** prepares data according to the needs of a View or a client receiving a response.
- **MVC Framework Model** is sometimes merely an attribute container used by the Controller to pass data to the View. It is not automatically the Business Model or a specific View Model class.

In addition, a system may have a storage model or database-mapping model (Persistence Model). This is a structure serving data persistence and retrieval. In simple applications, the database-mapped class may double as the domain object; in complex systems, these two models may be separated.

## 2. What Is a Business Model?

A Business Model (Domain Model) represents the key concepts of the domain the software addresses. It answers questions such as: which objects does the system manage, what state does each object have, how do objects relate, and which rules must always hold true?

For example, in a sales system, domain concepts might include `Order`, `OrderLine`, `Product`, `Customer`, and `Money`. The business model does not merely hold data fields. It can also provide behaviors to protect state validity.

### 2.1. Common Components

| Component | Meaning | Example |
|---|---|---|
| Entity | An object with its own identity and lifecycle | `Order` with a unique order ID |
| Value Object | Defined by value, typically without separate identity and often immutable | `Money`, `Address`, date range |
| Aggregate | A group of objects with a consistency boundary; changes are coordinated through the aggregate root | `Order` managing its `OrderLine` items |
| Domain Service | Contains business rules that do not naturally belong to a specific entity or value object | Credit limit allocation policy across multiple accounts |
| Repository | Provides a way to retrieve and store aggregates in domain terms | `OrderRepository.findById(id)` |

Not every application needs all of the components above. A small CRUD application can use simple classes. As rules and states grow more complex, a domain model with clear behavior helps centralize validity conditions where they can be controlled.

### 2.2. Business Model Enforcing Rules

Suppose an order can only be cancelled when in `PENDING` or `CONFIRMED` status. If each Controller checks the status itself, multiple endpoints might implement different rules. Placing the behavior in the business object ensures every caller uses the same rule:

```java
public enum OrderStatus {
    PENDING,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}

public class Order {
    private final OrderId id;
    private OrderStatus status;

    public Order(OrderId id, OrderStatus status) {
        this.id = id;
        this.status = status;
    }

    public void cancel() {
        if (status != OrderStatus.PENDING
                && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                "Order cannot be cancelled in its current state"
            );
        }

        status = OrderStatus.CANCELLED;
    }

    public OrderId getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

This is a simplified example to clarify Business Model behavior. In a real application, `OrderId` might be a value object, status might be managed through dedicated transition methods, and saving changes would be performed by an application service coordinating with a repository.

The `cancel()` method expresses a domain rule. It does not need to know which button the user clicked, which URL the request arrived at, or how the web page displays messages. Consequently, this rule can be reused from a web UI, an API, or a background job.

### 2.3. The Business Model Is Not the Place for Everything

The business model should not depend on HTML templates, form field names, `HttpServletRequest`, or a specific JSON format. Those details belong to the application and presentation boundaries.

Nor does the Model necessarily do everything itself, such as sending emails, calling external payment services, or building HTTP responses. An Application Service typically coordinates a use case: loading an aggregate from a repository, invoking business behavior, coordinating integration ports, and saving the result. The exact split depends on the architecture, but domain rules must be protected where every access path has to obey them.

## 3. What Is a Presentation Data Model?

A Presentation Data Model (Presentation Model) organizes data so that a View or client can display and interact with it conveniently. In web applications, a common form is a **View Model**: an object holding the exact data a page or UI region needs.

For example, an order detail page might need:

- Order number and customer name.
- Order date in a human-readable format.
- List of line items with product name, quantity, and subtotal.
- Total amount formatted with currency.
- User-friendly status label.
- Display information such as `showCancelButton` so the View knows whether to render the cancel button.

These fields can be aggregated from multiple business objects. A View Model does not have to share the same structure as an entity, database table, or aggregate. It is designed around presentation needs.

Example of a View Model using Java records:

```java
public record OrderDetailViewModel(
    String orderNumber,
    String customerName,
    String orderedAt,
    String statusLabel,
    List<OrderLineViewModel> lines,
    String formattedTotal,
    boolean showCancelButton
) {}

public record OrderLineViewModel(
    String productName,
    String quantity,
    String formattedLineTotal
) {}
```

The `orderedAt`, `statusLabel`, and `formattedTotal` fields serve display purposes. The View does not need to know how to translate `OrderStatus.CONFIRMED` into a localized label or how to format currency. When language, formatting rules, or page layout change, the team can adjust the presentation mapping without altering `Order`'s behavior.

`showCancelButton` is merely a UI hint about whether to display an action. It is not an authorization mechanism. When an actual cancel request arrives at the server, the application service must still authenticate the user and the business model must still check valid status.

### 3.1. Are View Model and DTO the Same Thing?

These two terms are related but not completely synonymous:

- **DTO (Data Transfer Object)** is an object carrying data across a boundary, such as between layers, between processes, or over an API. DTOs generally focus on the structure of data to be exchanged.
- **View Model** is a data model tailored for the presentation needs of a specific View or screen. It can include translated labels, formatted strings, grouped data, and display flags.

In a project, a class might be called a DTO while also serving as a View Model if the scope and purpose fit. However, public APIs and web pages often have different requirements regarding versioning, fields, and security; sharing one class for both should only be done when the contracts are genuinely identical.

### 3.2. Input Model and Output Model

Do not assume a single data class should both receive form input and supply data for rendering a page. An input model (Form Model, Request Model, or Command) describes what the client is allowed to submit. An output model describes what the application intends to return or display.

For instance, an address update form might accept `street`, `city`, and `postalCode`. It should not accept `customerId`, `accountBalance`, or `role` if the user is not allowed to change those fields directly. Meanwhile, the profile page output might need full name, formatted address, and last updated date.

Separating input and output models helps control writable data, readable data, and validation rules for each operation.

## 4. Comparing the Business Model and the Presentation Data Model

| Criterion | Business Model (Domain Model) | Presentation Data Model (View Model) |
|---|---|---|
| Purpose | Describe the domain and protect business rules | Provide convenient data for the UI or client |
| Primary question | What is the object, what can it do, which states are valid? | Which fields does the screen need to display or receive? |
| Structure | Based on domain concepts, relationships, and behaviors | Based on layout, context, and interaction needs |
| Behavior | May contain methods enforcing domain rules | Typically focused on presentation data and UI state |
| Dependencies | Should not depend on HTML, templates, or HTTP | May depend on the requirements of a View or presentation channel |
| Lifecycle | Tied to domain lifecycle and consistency | Typically created per request, screen, or response |
| Examples | `Order`, `Money`, `Address`, `Order.cancel()` | `OrderDetailViewModel`, `OrderLineViewModel` |
| Testing | Verify rules and state transitions | Verify mapping, display data, and formatting |

The core difference lies in purpose. A class with many data fields is not necessarily a Business Model; nor is a class named `Order` necessarily a good domain model if it is just a data bag and all rules are scattered across Controllers.

## 5. Conversion Flow from Business Model to View Model

In a server-side MVC application, the Controller receives the request, the application service executes the use case and returns the necessary data, a mapper or assembler converts business data into a presentation model, and the Controller passes that model to the View for rendering.

```mermaid
sequenceDiagram
    actor User as User
    participant C as Controller
    participant A as Application Service
    participant R as Repository
    participant D as Domain Model
    participant M as View Model Mapper
    participant V as View
    User->>C: GET /orders/42
    C->>A: getOrderDetail(42)
    A->>R: findById(42)
    R-->>A: Order
    A->>D: Read state and business data
    D-->>A: Business result
    A-->>C: Use case data
    C->>M: Map to OrderDetailViewModel
    M-->>C: View Model
    C->>V: Pass presentation data
    V-->>User: HTML
```

Depending on complexity, the mapper can be a standalone class, a method in the application service, or a presentation component. What matters is that domain rules do not drift into the mapper merely because it reads business data.

### 5.1. Mapping Example in a Java/Spring MVC Application

Suppose the application service provides order details. A mapper constructs the View Model from that result:

```java
@Component
public class OrderDetailViewMapper {
    private final DateTimeFormatter dateFormatter =
        DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm");

    public OrderDetailViewModel toViewModel(
            Order order,
            Customer customer,
            Locale locale) {

        List<OrderLineViewModel> lines = order.getLines().stream()
            .map(line -> new OrderLineViewModel(
                line.getProductName(),
                line.getQuantity().toString(),
                formatMoney(line.getLineTotal(), locale)
            ))
            .toList();

        return new OrderDetailViewModel(
            order.getId().toString(),
            customer.getDisplayName(),
            dateFormatter.format(order.getCreatedAt()),
            statusLabel(order.getStatus(), locale),
            lines,
            formatMoney(order.getTotal(), locale),
            order.getStatus() == OrderStatus.PENDING
                || order.getStatus() == OrderStatus.CONFIRMED
        );
    }

    // formatMoney and statusLabel methods omitted.
}
```

This code is illustrative; a real application should choose formatters based on locale, time zone, and currency of the data. It demonstrates how the mapper extracts data from the business model and builds a structure tailored to the View. Determining whether the current user has permission to cancel may also require an authorization policy at the application layer; the display flag does not replace permission checks when executing the action.

The Controller can place the View Model into Spring's Model container:

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderApplicationService orderService;
    private final OrderDetailViewMapper viewMapper;

    public OrderController(
            OrderApplicationService orderService,
            OrderDetailViewMapper viewMapper) {
        this.orderService = orderService;
        this.viewMapper = viewMapper;
    }

    @GetMapping("/{id}")
    public String detail(
            @PathVariable long id,
            Locale locale,
            org.springframework.ui.Model model) {

        OrderDetailData data = orderService.getDetail(id);
        OrderDetailViewModel viewModel = viewMapper.toViewModel(
            data.order(), data.customer(), locale
        );

        model.addAttribute("order", viewModel);
        return "orders/detail";
    }
}
```

In this example, there are two uses of the word Model:

- `Order` is an object belonging to the Business Model.
- `org.springframework.ui.Model` is the attribute container Spring MVC uses to pass data to the View.

`OrderDetailViewModel` is the concrete data type that the template receives. Do not confuse the `org.springframework.ui.Model` container with the entire Model of MVC architecture or with the Business Model.

## 6. Choosing the Right Model for Each Scenario

### 6.1. When Should You Use a Business Model?

Put data and behavior into the Business Model when they represent a domain concept or rule that must remain consistent across multiple processing flows. For example:

- An order controlling which state transitions are permitted.
- A currency object ensuring amounts and currencies are handled properly.
- An account checking withdrawal conditions before changing the balance.
- A domain address normalizing or validating values according to system rules.

This rule should hold whether the operation comes from a web page, an API, or a background job.

### 6.2. When Should You Use a View Model?

Create a View Model when a screen needs data that is aggregated, renamed, formatted, or grouped differently from the domain structure. For example:

- An overview page combining customer name, order total, and payment status from multiple sources.
- An admin table requiring date-time strings, status badges, and selected columns.
- A detail page needing a list of line items and a formatted total amount.
- A screen requiring presentation flags such as `showEditAction` or `isEmptyState`.

View Models can be created per page or per group of screens. There is no need to force all Views to share one structure when their presentation purposes differ.

### 6.3. When Are DTOs or Input Models More Appropriate?

DTOs are appropriate when data needs to be transferred across a boundary, such as an API response or inter-service communication. Input models are appropriate when receiving data submitted by a client. For instance:

```java
public record ChangeShippingAddressRequest(
    @NotBlank String street,
    @NotBlank String city,
    @NotBlank String postalCode
) {}
```

This request represents the fields a user is allowed to submit when requesting a shipping address change. The Controller validates input structure, the application service checks whether the user has permission to edit the order, and then invokes the appropriate business behavior. You should not receive an `Order` entity directly from the request and bind every field the client sends.

## 7. Why Not Expose the Business Model Directly to the View or API?

In some small applications, a Controller might pass an entity directly to a template. This can work when the structure is simple and there are no separate presentation requirements. However, as a system grows, making Views or APIs depend directly on entities introduces several risks.

**Leaking internal details.** An entity may contain information not meant for display, such as internal notes, identifier metadata, technical state, or relationships to other objects. Serializing it directly can inadvertently expose sensitive data.

**Coupling the UI to domain structure.** Renaming an attribute, changing an association, or reorganizing an aggregate can break templates and API clients. A View Model helps maintain a more stable presentation contract while the domain model evolves.

**Harder input control.** Receiving an entity directly from a form lets users submit extra fields that the UI does not show, such as `status`, `ownerId`, or `approved`. This is commonly known as mass assignment or over-posting. Using a request model with an explicit allowlist of fields reduces this risk.

**Unintended dependencies.** ORM entities may contain lazy-loading associations, circular references, or persistence-bound structures. Rendering or serializing them directly can trigger unexpected queries, cause circular reference errors, or bloat responses.

Therefore, for features with security requirements, public APIs, multiple UIs, or complex business domains, define separate input and output contracts. Mapping should select fields intentionally, enforce access control, and avoid exposing internal structure.

## 8. Common Mistakes

**Treating every class with data as a Business Model.** A class with only fields and getters/setters might be a DTO, a persistence entity, or a View Model. Identify its purpose and the rules it is responsible for before naming it.

**Putting UI formatting into the Business Model.** `Order` should not store `formattedTotal = "1,250,000 ₫"` just to serve one template. It should hold a meaningful domain value such as `Money`; the presentation layer decides how to format it according to locale and context.

**Putting business rules into the View Model or template.** A `showCancelButton` flag can help the UI decide whether to display a button, yet the validity condition for cancelling must be enforced in the application service and Business Model. Never rely on the UI to protect data.

**Using a single DTO for every screen and API.** Channels may require different fields, levels of detail, and versioning rules. Share only when contracts are truly compatible; otherwise, create separate models while sharing the underlying business logic.

**Creating too many unnecessary mapping layers.** A simple screen with an exact data match may not need a dedicated mapper yet. When mapping becomes complex or contract control is needed, extracting a mapper helps. The goal is to clarify boundaries, not increase class count.

**Confusing Spring `Model` with the Domain Model.** Spring MVC's `Model` parameter is a data container for the View. It is not the default place to write business rules or hold long-lived domain state.

## 9. Testing Both Types of Models

Because the Business Model and View Model have different goals, their testing criteria also differ.

| Test Target | What to Verify | Example |
|---|---|---|
| Business Model | Rules, invariants, and state transitions | Shipped order cannot be cancelled; total is calculated accurately |
| View Model mapper | Correct mapping of data, labels, and formatting | `CONFIRMED` maps to the proper label; total includes the right currency |
| Request/Form Model | Input constraints and permitted fields | Missing address or malformed postal code is rejected |
| Controller | Proper orchestration and matching contract returned | Valid request invokes use case and selects the right View |
| Integration | Flow from domain data to response | Detail page displays accurate data fetched from test repository |

For example, testing `Order.cancel()` does not need to know how the template displays the cancel button. Conversely, testing `OrderDetailViewMapper` can verify status labels and currency strings without re-testing all state transition rules. This separation helps catch bugs within the right scope.

## 10. Design Checklist

When adding or editing a data class in an MVC application, ask yourself:

1. Does this class represent a business concept, storage data, input data, or presentation data?
2. If a domain rule changes, which class must protect state validity?
3. If the UI changes language or layout, does the Business Model have to be modified?
4. Is the View or API receiving unnecessary internal fields?
5. Does input data explicitly restrict which fields the client is permitted to modify?
6. Are sensitive operations authorized and validated against rules on the server side?
7. Can domain rules and presentation mapping be tested independently?

There is no requirement to create a View Model for every entity or a complex Domain Model for every application. Choose the level of separation according to business complexity, number of interfaces, security risk, and the system's rate of change.

## Conclusion

The Business Model represents the language, state, and rules of the application domain; the Presentation Data Model arranges data according to the needs of a View or client. DTOs and input models serve data transfer and ingestion across boundaries. When these purposes are properly distinguished, MVC keeps business logic independent of the UI, gives each screen an appropriate data contract, and makes each responsibility clearer to test. Most importantly, every rule protecting domain validity must be enforced on the application side, regardless of how the data is presented.
