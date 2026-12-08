# Distinguishing Domain Objects, DTOs, Form Data, and ViewModels

In a web application following the **MODEL_VIEW_CONTROLLER (MVC)** architecture, data crosses multiple boundaries: from the browser into the Controller, from the Controller to the business layer, from the Model to the presentation layer, and from the server back to the browser. The data structures at these boundaries may look similar, but they serve different purposes.

An order might be represented by the `Order` domain object, sent over an API as `OrderResponse`, entered by the user via `CreateOrderForm`, and displayed on a detail page using `OrderDetailViewModel`. All four structures may contain the order code or total amount, yet they do not share the same responsibilities, lifecycle, or mutability permissions.

This lesson distinguishes four concepts:

- **Domain Object:** models the concepts, data, and rules of the business domain.
- **DTO (Data Transfer Object):** carries data across a communication boundary.
- **Form Data:** represents data entered or submitted by the user from a form UI.
- **ViewModel:** provides prepared data for a specific View.

Distinguishing them properly prevents the UI from dictating business state, avoids exposing internal fields, reduces coupling between layers, and clarifies where data validation belongs.

## 1. Why Not Use One Class for Everything?

Suppose an order management application has an `Order` class with these fields:

```java
class Order {
    String id;
    String customerId;
    String customerName;
    String status;
    BigDecimal total;
    String shippingAddress;
    String selectedTab;
    String successMessage;
}
```

If this class simultaneously represents persisted data, receives requests, gets serialized to JSON, and is passed directly into templates, it must serve many unrelated requirements:

- The business layer needs to protect state transition rules and total calculation.
- The API needs to format data according to the public contract and API version.
- The form needs to retain user-entered values, even when the data is not yet valid.
- The View needs translated status labels, badge styles, notices, and the selected tab.
- The database may need technical keys, versions, or relationships for persistence.

When everything is combined into one class, a UI change may force edits to the business Model; an internal field may accidentally be sent over the API; invalid data may enter the entity; or a user may submit extra attributes they are not allowed to modify.

A useful principle is that **each data structure should have a clear contract with its consumers**. That contract defines what data exists, who may create or modify it, within what scope the data has meaning, and how long it is used.

## 2. Domain Object

A domain object models a concept in the problem domain that the application solves. It is not merely a bag of data. Depending on the design, a Domain Object can be an entity, a value object, an aggregate root, or another domain object with behavior.

### Entity

An entity has a stable identity within the domain scope. For example, order `ORD-42` remains the same order even if the shipping address or status changes.

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    // Constructors/factories and domain behaviors are defined here.
}
```

Identity distinguishes two orders that have the same customer and the same total. An entity can change over time while retaining its identity.

### Value Object

A value object describes a value by its attributes, typically has no independent identity, and should be immutable when appropriate. Examples: `Money`, `EmailAddress`, `Address`, or `DateRange`.

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }
}
```

Two monetary values with the same amount and currency can be considered equal by value. Binary floating-point numbers such as `double` should not be used to represent money in standard financial calculations.

### Domain Behavior and Invariants

A Domain Object protects the rules that must hold true so the object always remains valid. For example, an order cannot be confirmed when it has no line items; a paid order cannot revert to draft status through an arbitrary setter.

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT);
        lines.add(Objects.requireNonNull(line));
    }

    public void confirm() {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                    "An order without lines cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new IllegalStateException("Invalid order transition");
        }
    }
}
```

This abridged snippet illustrates how domain behavior controls changes. In a real application, you must add appropriate constructors/factories, safe getters, currency rules, transactions, and persistence mechanisms.

A Domain Object is typically created or reconstituted by the business/persistence layer, then orchestrated by an application service. It should not depend on HTTP requests, HTML field names, browser sessions, or how a template displays labels.

## 3. DTO (Data Transfer Object)

A DTO is a data structure used to transfer information across a boundary. The boundary can be between client and server, between two services, between the application layer and an adapter, or between one process and another.

A DTO typically holds data with little or no business behavior. It can be a Java `record`, an immutable class, or another serialization structure. A DTO does not have to be a single class for every request; the goal is to make the data transfer contract explicit.

### Request DTO

A Request DTO describes the data a client is allowed to send for an endpoint or use case.

```java
public record CreateOrderRequest(
        String shippingAddress,
        List<CreateOrderLineRequest> lines
) {}

public record CreateOrderLineRequest(
        String productId,
        int quantity
) {}
```

This request only accepts the shipping address and line items. It does not accept `status`, `total`, `customerId`, `createdAt`, or audit fields if the user does not have permission to decide them. The server determines the customer from the authenticated identity, retrieves prices from an authoritative source, and lets the domain calculate the total.

### Response DTO

A Response DTO describes the data the server exposes to the client:

```java
public record OrderResponse(
        String orderNumber,
        String status,
        BigDecimal total,
        String currency
) {}
```

A Response DTO may differ from the entity in field names, nested structure, date-time formatting, or enum representation. It must not accidentally expose internal information such as operational notes, persistence keys, or personal data outside the contract.

### Purpose-Specific DTOs

There is no need for a single `OrderDto` for every flow. Endpoints may require different contracts:

| DTO | Purpose | Example Data |
|---|---|---|
| `CreateOrderRequest` | Submit order creation request | Shipping address, products, and quantities |
| `UpdateShippingRequest` | Change shipping address | New address, version if needed |
| `OrderSummaryResponse` | Display list via API | Order number, status, total |
| `OrderDetailResponse` | Read details via API | Line items, address, status, total |
| `CancelOrderRequest` | Request cancellation | Cancellation reason if required by contract |

Small, action-specific DTOs reduce unnecessary fields and clarify modification permissions. However, do not over-fragment DTOs when contracts are genuinely identical and have no independent reason to evolve.

## 4. Form Data

Form Data is data collected from a UI form. In an HTML application, data is typically submitted via form fields such as `input`, `select`, `textarea`, or converted into JSON by JavaScript.

Form Data has several distinct characteristics:

- It may contain empty strings, missing values, unconvertible values, or formats the user is partway through typing.
- It may need to be retained after validation fails so the user can continue editing.
- It may include fields purely for user experience, such as a confirmation checkbox or CSRF token, which are not properties of the entity.
- Not every field sent by the user is allowed to be written to the Domain Object.
- Data types received over HTTP are typically strings or protocol representations, requiring binding and conversion before applying domain rules.

### Form Object / Form Backing Object

In some MVC frameworks, form data is bound into an intermediate object often called a form object or form backing bean. This object can also serve as a request DTO if the purpose and lifecycle align.

```java
public class CreateOrderForm {
    @NotBlank
    @Size(max = 250)
    private String shippingAddress;

    @NotEmpty
    private List<@Valid OrderLineForm> lines = new ArrayList<>();

    // Getters/setters for framework data binding.
}

public class OrderLineForm {
    @NotBlank
    private String productId;

    @NotNull
    @Min(1)
    private Integer quantity;

    // Getters/setters for data binding.
}
```

Here, `Integer` allows representing an unentered field (`null`) before validation. Using `int` would give a default value of `0`, making it hard to distinguish a blank field from the user actually entering the number 0.

A form object may use setters so the framework can bind data. That does not mean the Domain Object should also have public setters for every field. The form object is a buffer receiving untrusted data; the Domain Object is a model that must protect invariants.

### Form Data Is Not Synonymous with JavaScript's `FormData`

In JavaScript, `FormData` is a browser API used to package data from a form, typically for `fetch` or multipart uploads:

```javascript
const form = document.querySelector("#create-order-form");
const payload = new FormData(form);

await fetch("/orders", {
  method: "POST",
  body: payload
});
```

The `FormData` API is a browser data transport mechanism. The Form Data concept in MVC design is broader: it refers to user-entered data and the intermediate structure receiving that data, regardless of whether the framework uses Java beans, DTOs, multipart, or JSON.

## 5. ViewModel

A ViewModel is a data structure prepared for a specific View to render. It focuses on the display and interaction needs of the screen, and does not necessarily match the Domain Object or API DTO.

For example, an order detail page needs:

- Order number and customer name for display.
- Status label translated into the current language.
- Badge style to color-code the status.
- Total amount formatted according to the locale.
- List of line items with product names.
- A flag hinting whether to display the cancel button.
- Selected tab or a one-time notice after a redirect.

```java
public record OrderLineViewModel(
        String productName,
        int quantity,
        String lineTotalText
) {}

public record OrderDetailViewModel(
        String orderNumber,
        String customerName,
        String statusLabel,
        String statusBadgeClass,
        String totalText,
        boolean showCancelAction,
        String activeTab,
        String notice,
        List<OrderLineViewModel> lines
) {
    public OrderDetailViewModel {
        lines = List.copyOf(lines);
    }
}
```

The fields `statusLabel`, `statusBadgeClass`, `totalText`, `activeTab`, and `notice` serve presentation. They are not attributes to persist in the `Order` entity. `showCancelAction` is a UI hint based on server-computed permissions and state; the cancel endpoint must still check permissions and the latest state when receiving a request.

A ViewModel is typically created for a page, a component, or a presentation use case. It may aggregate data from multiple Domain Objects or multiple queries. Therefore, a ViewModel does not necessarily have a one-to-one relationship with an entity.

## 6. Comparison Table of the Four Data Types

| Criterion | Domain Object | DTO | Form Data | ViewModel |
|---|---|---|---|---|
| Goal | Model the domain and protect rules | Transfer data across a boundary | Receive user-entered data | Provide data for a View |
| Contents | State, identity, behavior, invariants | Transfer contract fields | Input values, possibly invalid | Formatted/aggregated data for UI |
| Rules | May contain domain rules | Usually contains no business logic | Input validation and binding | Presentation/display condition rules |
| Creation source | Factory, repository, domain service | Mapper, serializer, adapter | Browser and data binding | Controller, mapper, or query service |
| Consumers | Business layer | Receiving client/service/adapter | Controller and validation | View/template/component |
| Lifecycle | Follows business object lifecycle | Follows request/message or contract | Follows form input/submission | Follows render or View context |
| Can contain invalid data? | Should not after valid creation | Possible if raw transport DTO, but should be clearly distinguished | Yes | Usually no; should be prepared for safe View use |
| Is source of truth? | Can be the authoritative model in business processing | No, only a data transfer representation | No | No, only a presentation representation |

These boundaries are guidelines for responsibilities, not a mandatory rule that every concept must be a separate class. A DTO can be used as a form object if it genuinely represents the same input contract. A ViewModel can be serialized into an API response in an appropriate design, but when API contracts and View needs evolve independently, they should be separated.

## 7. Data Flow in an MVC Application

An order creation flow can go through the following steps:

```mermaid
flowchart TD
    A[User enters form] --> B[Form Data in browser]
    B --> C[HTTP Request]
    C --> D[Controller binds into Form Object / Request DTO]
    D --> E[Input validation]
    E -->|Has errors| F[Form ViewModel + errors]
    F --> G[View re-renders form]
    E -->|Valid| H[Application Service]
    H --> I[Domain Object / Factory]
    I --> J[Check invariants and domain rules]
    J --> K[Repository persists data]
    K --> L[Query / Mapper builds ViewModel]
    L --> M[View renders result]
```

At each step, data is transferred through an appropriate contract:

1. The browser collects Form Data; this is user-controlled data.
2. The Controller binds the data into a Form Object or Request DTO.
3. Validation checks types, formats, required fields, and input limits.
4. The Application Service verifies identity, permissions, and orchestrates the use case.
5. The Domain Object is created or loaded from the repository, then domain behavior is applied.
6. The Repository persists changes within an appropriate transaction.
7. A Mapper/query service builds the ViewModel for the View to display the result.

Not every application needs all of these classes for a simple form. However, as data and rules grow more complex, separating boundaries makes the system easier to change and test.

## 8. End-to-End Example: Creating an Order

### Step 1: Receive Form Data

The user enters the shipping address and list of products. The form must not submit the final price as a trusted truth, because the browser can be tampered with.

```html
<form action="/orders" method="post" id="create-order-form">
  <label for="shipping-address">Shipping address</label>
  <textarea id="shipping-address" name="shippingAddress" required></textarea>

  <label for="product-id">Product</label>
  <input id="product-id" name="lines[0].productId" required>

  <label for="quantity">Quantity</label>
  <input id="quantity" name="lines[0].quantity" type="number" min="1" required>

  <button type="submit">Create order</button>
</form>
```

The framework can bind these fields into `CreateOrderForm`. The form object retains the input values for re-display if validation fails.

### Step 2: Validate and Convert

The Controller runs input validation and converts valid values into a command/request for the application service. Format validation does not replace domain rules: for example, quantity must be positive on the DTO, and the domain must still verify that the product is still for sale, in stock, or permitted to order.

### Step 3: Create the Domain Object

The application service determines `customerId` from the authenticated user, fetches product details and current prices from an authoritative source, and then creates the order using a factory or domain method. The Model calculates the total from verified data and sets a valid initial status.

### Step 4: Build the ViewModel

After saving successfully, the application can redirect to the detail page. A query service loads the data and a mapper creates `OrderDetailViewModel`, including status label, formatted total, product names, and displayable actions.

## 9. Mapper: Intentional Conversion Between Contracts

A Mapper is a component that converts data from one structure to another. It prevents the View or Controller from arbitrarily accessing and transforming entity fields directly.

Example mapping from Domain Object to response DTO:

```java
public final class OrderResponseMapper {
    public OrderResponse toResponse(Order order) {
        return new OrderResponse(
                order.getId().value(),
                order.getStatus().name(),
                order.getTotal().amount(),
                order.getTotal().currency().getCurrencyCode()
        );
    }
}
```

Example mapping to a locale-formatted ViewModel:

```java
public final class OrderDetailViewModelMapper {
    public OrderDetailViewModel toViewModel(
            Order order,
            String customerName,
            Locale locale,
            boolean mayCancel,
            String activeTab,
            String notice) {

        NumberFormat moneyFormat = NumberFormat.getCurrencyInstance(locale);
        String totalText = moneyFormat.format(
                order.getTotal().amount());

        String statusLabel = switch (order.getStatus()) {
            case DRAFT -> "Draft";
            case CONFIRMED -> "Confirmed";
            case PAID -> "Paid";
            case CANCELLED -> "Cancelled";
        };

        boolean showCancelAction = mayCancel
                && order.getStatus() != OrderStatus.PAID
                && order.getStatus() != OrderStatus.CANCELLED;

        List<OrderLineViewModel> lines = order.getLines().stream()
                .map(line -> new OrderLineViewModel(
                        line.getProductName(),
                        line.getQuantity(),
                        moneyFormat.format(line.getSubtotal().amount())))
                .toList();

        return new OrderDetailViewModel(
                order.getId().value(),
                customerName,
                statusLabel,
                "status-" + order.getStatus().name().toLowerCase(Locale.ROOT),
                totalText,
                showCancelAction,
                activeTab,
                notice,
                lines
        );
    }
}
```

The example uses Java 17+ (`record`, `switch` expression, and `Stream.toList`). Domain type names are simplified to focus on mapping. In a real application, label translations should be placed in a message bundle, currency units handled explicitly, and `mayCancel` should never be assumed to replace endpoint permission checks.

A Mapper should not silently invent business rules. If it is necessary to determine whether an order can be cancelled, the application service/policy or Model is responsible for deciding; the mapper only transforms the already-determined result into display data.

## 10. Where Does Validation Belong?

Validation is usually divided into layers because each layer checks a different kind of condition.

| Check Type | Example | Typically Performed In |
|---|---|---|
| Binding/conversion | Can string `abc` be converted to an integer? | Web binding/conversion layer |
| Input validation | Title is not blank, length does not exceed limit | Form object or Request DTO |
| Business rules | Cannot confirm an empty order | Domain Object/domain service |
| Access control | Is the user allowed to modify this order? | Application service/authorization policy |
| Storage constraints | Order number must be unique | Database constraint and persistence handling |

Do not place all validation in the View. Client-side checks provide fast feedback but can be bypassed. Do not place all business rules in Form Object annotations because the same rule may be invoked from an API, batch job, or message consumer.

A rule can be checked in multiple layers for different purposes. For example, the Form Object checks that quantity is positive to provide feedback near the input field; the Domain Object still enforces that condition so no other caller can create an invalid order line.

## 11. Data Binding and Mass Assignment Risks

**Mass assignment** or over-posting occurs when an application automatically binds many fields from a request into an object that has more properties than the user is allowed to modify.

Suppose an entity has:

```java
class Account {
    private String displayName;
    private String email;
    private boolean administrator;
    private AccountStatus status;
    private Instant createdAt;
}
```

If the Controller binds the request directly into `Account`, a user can send `administrator=true` or `status=ACTIVE` even if the form does not display those fields. Hiding fields in HTML does not prevent manually crafted requests.

Use a DTO/Form Object that only contains the allowed input fields:

```java
public record UpdateProfileRequest(
        @NotBlank @Size(max = 80) String displayName,
        @Email String email
) {}
```

Then the application service loads the current Account, checks permissions, and calls an intentional update method. `administrator`, `status`, and `createdAt` are managed by separate use cases or the system, not accepted from the profile update form.

## 12. Do Not Serialize Domain Objects Directly to JSON

Returning entities directly from an API controller looks convenient but creates unwanted coupling:

- Domain structure changes can accidentally alter the API contract.
- Bidirectional relationships can cause serialization loops or unintended data loading.
- Internal fields can be exposed.
- Lazy loading can trigger queries when the serializer accesses properties.
- Enum names, date-time types, or collection structures may not suit clients.
- Clients become coupled to the persistence structure rather than a designed contract.

A Response DTO provides explicit control over public fields, formatting, and versioning. When the API needs to evolve, the DTO and mapper can change without forcing the Domain Object to change at the same pace.

## 13. Can DTO, Form Object, and ViewModel Overlap?

These concepts describe **roles**, not necessarily four completely distinct technical classes.

### When They Can Be Shared

- A `CreateProfileRequest` can also act as a Form Object if the HTML form and endpoint accept the exact same fields, binding rules, and lifecycle.
- A simple response DTO can be used as a ViewModel if the View needs that exact contract and presentation needs do not dictate the API contract.
- A ViewModel can be an immutable record or internal DTO if it only passes data to a template.

### When They Should Be Separated

- The form needs to retain unconvertible strings to display errors, whereas a command DTO should only contain converted data types.
- A public API needs to remain stable across versions, while the View changes frequently with UI design.
- The View needs translated labels, currency formatting, active tab, or notices; an API DTO should not hold page-specific UI state.
- Different Views need different fields and presentations from the same Domain Object.
- An update request is only allowed to modify a subset of fields, while the response needs to display more fields.
- Input and output data have different security or access control rules.

Do not split classes just to have one class per name. Split them when the purpose, lifecycle, mutability permissions, or pace of evolution genuinely differ.

## 14. Package Organization and Dependencies

An illustrative organization in a Java MVC application:

```text
com.example.orders
├── domain
│   ├── Order.java
│   ├── OrderLine.java
│   ├── OrderStatus.java
│   └── Money.java
├── application
│   ├── CreateOrderUseCase.java
│   ├── GetOrderDetailQuery.java
│   └── OrderRepository.java
├── web
│   ├── OrderController.java
│   ├── form
│   │   ├── CreateOrderForm.java
│   │   └── OrderLineForm.java
│   ├── dto
│   │   ├── CreateOrderRequest.java
│   │   └── OrderResponse.java
│   ├── viewmodel
│   │   └── OrderDetailViewModel.java
│   └── mapper
│       └── OrderViewModelMapper.java
└── infrastructure
    └── persistence
        └── JpaOrderRepository.java
```

This is just one way to organize code, not a mandatory directory structure for MVC. Smaller projects may use fewer packages; larger projects may organize by feature/module instead of splitting everything purely by technical layer.

What must be preserved is a clean dependency direction:

- Domain does not depend on the Servlet API, template engine, or HTML forms.
- Application service orchestrates use cases and works with required abstractions.
- Web adapter knows about request DTOs, Form Objects, and ViewModels.
- Infrastructure implements repositories or technical integrations.
- Mappers convert at boundaries without requiring the Domain Object to know how to serialize or present itself.

## 15. Testing Each Type of Structure

Separating data contracts enables testing by responsibility.

| Test Target | What to Verify | Example |
|---|---|---|
| Domain Object | Invariants and domain behavior | Empty order cannot be confirmed |
| Request DTO/Form Object | Binding and input validation | Blank title is rejected, error attached to right field |
| Mapper | Data mapping and formatting | `PAID` becomes label "Paid" |
| ViewModel | Complete and accurate data for View | Line items list is non-null, notice is accurate |
| Controller | Request translates into right use case and response | Valid POST calls service, errors re-render form |
| API contract | JSON has right structure and hides internal fields | Response does not contain `createdByInternal` |
| Security | Request cannot modify unauthorized fields | Sending extra `administrator=true` does not elevate privileges |

For example, mass assignment tests should send an extra field outside the DTO and verify that the field remains unchanged. Do not only test that the HTML form omits the field, because requests can be crafted manually.

## 16. Common Design Mistakes

### Using an Entity as a Form Object

Forms can bind directly to many internal properties, creating over-posting risks and letting invalid data enter the Domain Object. Receive data through a Form Object/Request DTO and convert it in a controlled manner.

### Using a DTO to Hold Business Rules

A DTO should describe a data transfer contract. If a DTO decides on its own whether an order can be cancelled or calculates authoritative totals, logic gets tied to one communication boundary and can be bypassed by other callers. Put rules in the appropriate Domain Object/domain service.

### Putting UI State in a Domain Object

Fields like `activeTab`, `expanded`, `successMessage`, or `sortDirection` typically belong only to the View context. Putting them into an entity couples the domain to the screen and can create meaningless persisted data.

### Returning a Domain Object Directly from an API

This couples the external contract to the domain/persistence structure and can expose internal fields. Use a response DTO when explicit control over the public contract is needed.

### Creating Too Many Duplicate Classes

If `OrderRequest`, `OrderForm`, and `OrderInputDto` all have the exact same fields and lifecycle and only map back and forth without adding value, the architecture becomes bloated. Share them when roles truly overlap and split them when clear differences exist.

### Putting All Mapping Inside the Controller

Long Controllers with lots of transformations, formatting, and permission logic become hard to read and test. Move complex mapping to mappers/query services; keep the Controller focused on orchestrating requests and responses.

### Using a ViewModel as a Write Data Source

A ViewModel can contain labels, formatted values, or display flags. Do not accept an entire ViewModel back from the browser and write it directly to an entity. Create a dedicated request/command for write actions.

## 17. Process for Choosing the Right Object Type

When creating a new data structure, ask:

1. **Does it represent a business concept with identity or invariants?** If yes, consider a Domain Object.
2. **Does it only carry data across a communication boundary?** If yes, consider a DTO.
3. **Does it hold user-entered data that may be missing or malformed?** If yes, consider a Form Object/Form Data.
4. **Is it created for a page or component to display?** If yes, consider a ViewModel.
5. **Who is allowed to modify the fields?** Clearly identify user-submitted fields, system-assigned fields, and domain-computed fields.
6. **Do lifecycles and paces of evolution differ?** If the API contract must remain stable while the UI changes, separate them.
7. **Can data be regenerated from an authoritative source?** Avoid storing duplicate labels, totals, or derived data unless there is a business reason.
8. **Which check belongs to which layer?** Distinguish binding, input validation, domain rules, authorization, and storage constraints.

A quick decision example:

| Need | Common Suitable Structure |
|---|---|
| Protect order state and valid transitions | `Order` Domain Object |
| Receive order creation data from API | `CreateOrderRequest` |
| Hold input values and errors for an HTML form | `CreateOrderForm` |
| Display order details with labels and formatted total | `OrderDetailViewModel` |
| Return order detail JSON for a mobile app | `OrderDetailResponse` |

## Conclusion

A Domain Object models the truth and rules of the business domain. A DTO carries data across a communication boundary. Form Data and Form Objects represent user-entered data, which may be invalid and requires validation. A ViewModel prepares data for a specific presentation context.

These structures may share some fields or even the same class type when purposes overlap. What decides is responsibility, mutability permissions, lifecycle, and the contract's pace of evolution. In MVC, keeping those boundaries clear keeps the Controller's orchestration simple, lets the Model protect rules, gives the View exactly the data it needs to display, and prevents the API from being tied to the application's internal structure.
