# Encapsulating Data and Controlling Mutation Rights

In the **MODEL_VIEW_CONTROLLER (MVC)** architecture, the Model holds the data and behavior the application must manage; the View presents data; the Controller receives requests and coordinates operations. This boundary is meaningful only when critical state is protected in the right place. If any piece of code can directly modify the Model's data, business rules end up scattered across controllers, forms, Views, and other services. The application then becomes hard to keep consistent, hard to audit for who can modify data, and hard to test.

**Data encapsulation** is the practice of organizing an object so that internal data is accessed and modified through an intentional interface. **Controlling mutation rights** is determining which operations are allowed, under what conditions, by which components, and with what permission checks. Together, these two ideas protect Model state throughout the request lifecycle.

This lesson focuses on encapsulating business state in the Model of an MVC web application, designing APIs for reading and mutating data, how Controllers and application services use those APIs, and avoiding common mistakes in request binding, persistence, and concurrency handling.

## 1. What Does Data Encapsulation Mean?

A business object typically holds data and the rules associated with that data. For example, an order has a status, order lines, quantities, prices at order time, and operations allowed at each stage. If these fields can be edited arbitrarily, the object can fall into a nonsensical state: a paid order reverted to draft, an order line with zero quantity, or a total that does not match the order lines.

Data encapsulation requires an object to:

- Hide its internal representation, such as whether lines are stored in an `ArrayList` or status is stored as an enum.
- Expose operations meaningful to users of the object, such as `addLine`, `confirm`, or `cancel`.
- Validate the conditions and invariants it is responsible for enforcing before accepting changes.
- Limit direct data modification by controlling visibility, avoiding public fields or unnecessary general-purpose setters.
- Expose read data in a way that prevents callers from accidentally mutating internal structures.

Thus, encapsulation is more than declaring fields `private`. If a class has private fields yet exposes public `setStatus`, `setTotal`, and `setLines` without checks, state can still be altered arbitrarily. What matters is that **the public interface expresses the valid changes the object permits**.

## 2. Invariants and Mutation Rights

An **invariant** is a condition that must always hold true for a valid object. Invariants can apply to a single value, an entity, or a group of related objects.

Examples for an order:

- The quantity of each order line must be greater than 0.
- An order must have at least one line before confirmation.
- A paid order cannot transition back to draft status.
- The total amount must be computed from valid order lines rather than accepting an arbitrary number from a form.
- Only orders in policy-permitted statuses may be cancelled.

Two groups of conditions must be distinguished. Intrinsic object conditions—such as positive quantity or refusing to confirm an empty order—generally belong to the Model. Actor-dependent conditions—such as whether a user has permission to confirm orders from another department—generally belong in the application service or an access policy class. An object can protect its own valid state, yet it should not need to know the entire authentication and authorization machinery of the web application.

| Question | Typical Responsibility Owner | Example |
|---|---|---|
| Is the value domain-valid? | Value object or Model | Quantity must be greater than 0 |
| Is this state transition valid? | Model or domain service | A paid order cannot be cancelled via the standard flow |
| Is the current user allowed to perform the operation? | Application service or authorization policy | Staff may only confirm orders within their assigned scope |
| Is the request properly formatted? | Ingestion/validation layer | Order ID must not be blank |
| Which data is allowed to be displayed? | Query service, mapper, and ViewModel | Do not include internal notes on customer pages |

This division avoids two extremes: letting the controller decide every rule, or stuffing HTTP sessions, current users, and access permissions into business entities.

## 3. Designing a Model with an Intentional Mutation API

A simple example shows how a Model protects state via business methods. The code below uses Java 17+ to illustrate `record` and `switch` expressions.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

enum OrderStatus {
    DRAFT,
    CONFIRMED,
    PAID,
    CANCELLED
}

record OrderLine(String productId, int quantity, BigDecimal unitPrice) {
    OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Product is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        Objects.requireNonNull(unitPrice, "Unit price is required");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
    }

    BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}

final class Order {
    private final String id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status;

    Order(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
        this.id = id;
        this.status = OrderStatus.DRAFT;
    }

    public String getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public List<OrderLine> getLines() {
        return List.copyOf(lines);
    }

    public BigDecimal getTotal() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public void addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT);
        lines.add(Objects.requireNonNull(line, "Line is required"));
    }

    public void confirm() {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void markPaid() {
        requireStatus(OrderStatus.CONFIRMED);
        status = OrderStatus.PAID;
    }

    public void cancel() {
        if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("This order cannot be cancelled");
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new IllegalStateException(
                    "Expected " + expected + " but was " + status);
        }
    }
}
```

In this example:

- Fields `id`, `lines`, and `status` are all `private`; external code cannot assign them directly.
- There is no `setStatus` or `setTotal`. Callers request a meaningful action such as `confirm()` or `cancel()`.
- `confirm()` checks the current status and requires the order to have at least one line.
- `getTotal()` computes the total from the order lines, ensuring there is no separate total field drifting out of sync with line details.
- `getLines()` returns an unmodifiable copy of the list. `OrderLine` is an immutable record, so callers cannot mutate a line they receive.

This is a simplified business domain example, excluding ORM integration, multi-currency money, discounts, taxes, inventory, or real payment transactions. In a real application, those rules must be added according to the domain and authoritative data sources. The key point to retain is that every path mutating state must pass through a validated API.

## 4. Getters, Setters, and the Public Interface

Getters and setters are not always wrong. Getters are useful when callers need to read data; setters may fit a simple configuration object or a DTO used for binding. Problems arise when public setters are exposed for every field of an object with business invariants.

| Design | Consequence |
|---|---|
| Public `setStatus(OrderStatus status)` | Callers can skip valid state transition steps |
| Public `setTotal(BigDecimal total)` | Total amount may mismatch the order lines |
| Public `setLines(List<OrderLine> lines)` | Entire structure can be replaced without validating status or content |
| Guarded `confirm()` and `cancel()` | Clear mutation intent; Model enforces rules itself |
| Getter returning internal list | Callers can add, remove, or replace elements outside control |
| Getter returning unmodifiable copy/collection | Callers can only observe data per contract |

Before adding a setter, determine:

1. Who genuinely needs to change this property?
2. Can the property change independently, or must it change together with other properties?
3. Are there conditions that must hold before and after the change?
4. Is the change a business action with its own distinct meaning?
5. Can the value be recomputed from other data instead of storing a duplicate prone to drift?

If a change carries business meaning, prefer a method expressing that action. If a value is merely unaccepted input data, keep it in a request DTO or form object until the business layer validates and applies the change.

## 5. Do Not Let the View or Request Own the Model

In MVC, the View needs data to present, and the Controller receives user-submitted data. Neither should hold direct permission to mutate business entities.

### Separating Request DTOs from Entities

Suppose an order confirmation form only needs a confirmation note. If the Controller binds the request directly into the `Order` entity, users can submit extra fields that the UI does not display, such as `status`, `total`, `ownerId`, or `paidAt`. This is a form of over-posting/mass assignment: the request may attempt to overwrite properties the current operation is not allowed to change.

Create a DTO containing only permitted input fields:

```java
import jakarta.validation.constraints.Size;

record ConfirmOrderRequest(
        @Size(max = 500) String note
) {}
```

The Controller translates the request into an intentional call:

```java
@PostMapping("/orders/{orderId}/confirm")
public String confirm(
        @PathVariable String orderId,
        @Valid @ModelAttribute ConfirmOrderRequest request,
        BindingResult bindingResult,
        Principal principal,
        RedirectAttributes redirectAttributes) {

    if (bindingResult.hasErrors()) {
        return "orders/confirm";
    }

    orderApplicationService.confirm(
            orderId,
            principal.getName(),
            request.note()
    );

    redirectAttributes.addFlashAttribute(
            "notice", "Order has been confirmed");
    return "redirect:/orders/" + orderId;
}
```

The example uses Spring MVC for illustration; API names and binding types may differ in other frameworks. `ConfirmOrderRequest` represents only the data the user is permitted to submit. The service must still load the order from the repository, identify the current user, check permissions, and call `order.confirm()` inside an appropriate transaction. Never use browser-submitted `status` or `total` values to mutate the entity.

### Separating ViewModels from Entities

The View usually needs only a subset of data plus some formatted values. Create a ViewModel tailored to the screen:

```java
import java.math.BigDecimal;
import java.util.List;

record OrderLineView(String productName, int quantity, BigDecimal subtotal) {}

record OrderDetailView(
        String orderNumber,
        String statusLabel,
        BigDecimal total,
        boolean showCancelAction,
        List<OrderLineView> lines
) {
    OrderDetailView {
        lines = List.copyOf(lines);
    }
}
```

A mapper or query service builds the ViewModel from authoritative data. The View only reads `orderNumber`, `statusLabel`, `total`, `lines`, and display flags. When the user chooses to cancel, the View sends a cancel request to the corresponding endpoint; it never assigns `status = CANCELLED` directly onto the Model.

Note that the `showCancelAction` flag only decides whether to display the button. It is not an authorization mechanism. The endpoint must still check permissions and latest state because requests can be submitted manually or from a stale page.

## 6. Data Mutation Flow in MVC

A typical mutation flow consists of these steps:

1. The user interacts with the View and submits a request expressing intent, such as confirming an order.
2. The Controller receives the request, validates structure, and binds input data into an appropriate request DTO.
3. The application service identifies the user, loads the Model from the repository, and checks permission to perform the action on the resource.
4. The Model checks intrinsic invariants and state transition conditions before mutating data.
5. The repository persists changes within a transaction. If an error occurs, the transaction rolls back according to configuration and storage mechanics.
6. The Controller returns a redirect or appropriate response. A fresh query builds a ViewModel from the persisted state for the View to present the outcome.

```mermaid
sequenceDiagram
    actor User as User
    participant View as View
    participant Controller as Controller
    participant Service as Application Service
    participant Model as Order Model
    participant Repository as Repository

    User->>View: Select Confirm
    View->>Controller: POST /orders/42/confirm
    Controller->>Controller: Bind and validate request DTO
    Controller->>Service: confirm(42, currentUser, note)
    Service->>Repository: Load Order 42
    Repository-->>Service: Current Order
    Service->>Service: Check access permissions
    Service->>Model: confirm()
    Model->>Model: Check invariants and state
    Model-->>Service: Valid change
    Service->>Repository: Save in transaction
    Repository-->>Service: Commit
    Service-->>Controller: Result
    Controller-->>View: Redirect or response
    View->>Controller: GET order details
    Controller->>Repository: Read data for presentation
```

This flow clarifies where mutation rights reside. The View can originate intent, the Controller can validate requests, the application service checks permissions and orchestrates, and the Model protects internal state. Persistence confirms the change was recorded successfully.

## 7. Validation, Authorization, and Business Rules

These three concepts are related yet serve different purposes:

- **Input validation** checks whether request data satisfies basic shape and bounds: required fields, string length, email format, whether quantity is positive. It enables early feedback to the user.
- **Business rules** determine whether an action is valid given the domain and current state: an empty order cannot be confirmed, a paid order cannot be cancelled via the standard flow. The Model or domain service enforces these rules.
- **Authorization** determines whether the current principal has permission to perform the action on a specific resource: whether this user is allowed to confirm this order. Typically enforced on the server side by the application service or policy.

Do not treat browser-side validation as a security barrier. Users can bypass JavaScript or send requests directly. Nor should being signed in be equated with having permission to edit every Model. Each mutating operation must check permissions against the exact resource and action.

## 8. Collections, Value Objects, and Nested Data

Encapsulation is frequently broken via references to child objects. If a Model returns an internal `List`, callers can add or remove items without going through validation methods. Even when a getter returns an unmodifiable list, elements inside may still be mutable; callers could then alter state through element references.

Common protective practices:

- Use immutable value objects for values such as money, normalized addresses, or order lines carrying snapshot prices.
- Return `List.copyOf(...)` or an appropriate copy rather than a reference to an internal collection.
- If child elements need updating, expose methods on the Model or aggregate root to coordinate changes and enforce aggregate-wide invariants.
- Do not return mutable maps or collections exposing internal structure directly.
- Avoid storing the same fact in multiple places if it can be recomputed safely. For example, order total can be calculated from order lines, or stored as a locked-in snapshot if the domain requires it; when storing a snapshot, ensure synchronized updates.

When multiple objects must change together to preserve an invariant, define an appropriate consistency boundary. In domain-driven design, an aggregate root acts as the mutation gatekeeper for objects belonging to the same aggregate. Not every MVC application needs full DDD, yet the principle of a single control point for a consistent cluster of state remains valuable.

## 9. ORM and Persistence Are Not Reasons to Expose All Data

Some ORMs require constructors, proxies, or field-access mechanisms to rehydrate objects from the database. That can create pressure to add public setters to entities. Choose an ORM mapping approach that preserves a clean business API. Many ORMs support field access or restricted constructor visibility; exact details depend on the framework and configuration.

Do not assume that:

- Every column needs a public setter.
- Entities must be bound directly from requests.
- Entity structure must mirror JSON or form structure.
- Because the ORM can set fields, every other service should also be allowed to set those fields.

The repository can handle loading and saving entities. The application service coordinates transactions and business operations. The persistence framework setting fields during entity hydration is a technical detail confined to the storage layer; it is not a reason to grant arbitrary mutation rights to the View or Controller.

## 10. Controlling Concurrent Mutations

Encapsulation protects an object within a single execution flow, yet a web application can receive multiple simultaneous requests. Two users may open the same order; one confirms while the other cancels. Each request may have read a stale copy of the state.

To avoid overwrites or invalid transitions:

- Read the latest state inside a transaction when executing a command.
- Use optimistic locking with a version field if supported by the ORM/database; when the version has changed, require the operation to re-read or return an appropriate conflict error.
- Use pessimistic locking when operations must be serialized and lock overhead is acceptable.
- Place necessary database constraints for conditions expressible as constraints, such as unique keys or check constraints. Constraints complement domain rules rather than replacing all business logic.
- For commands that may be retried, consider idempotency keys or designing operations to be safely repeatable.

For example, if an order confirmation request read version 4 while a payment request already wrote version 5, the confirmation request must not silently overwrite the newer data. The system must detect the conflict and decide how to handle it. Non-database actions such as sending emails or emitting notifications must also be aligned with transactions; do not send a "confirmed" notification before the change has committed successfully.

## 11. Common Design Mistakes

### Exposing Setters for Every Field

A class can be driven into any state without passing through rules. Replace setters for business properties with validated action methods, or restrict mutability to the scope truly needed.

### Returning Internal Collections

Callers can mutate lists or child objects without the Model knowing. Return unmodifiable copies/collections and use immutable value objects where appropriate.

### Binding Requests Directly to Entities

Requests can write to fields outside the form's intent, causing over-posting and exposing mutation surface. Use per-operation DTOs and map only permitted fields.

### Putting All Rules in the Controller

One endpoint may check properly while another endpoint or background job forgets. Move invariants and state transition rules into shared Models/domain services; keep Controllers focused on coordination.

### Treating Hidden Buttons as Authorization

Users can still call endpoints directly. Always authenticate and authorize on the server side for every operation.

### Using a ViewModel as a Writable Entity

A ViewModel serves a presentation contract and may contain labels, display flags, or formatted values. It should not be used as the source of truth to directly write business state. Translate permitted data into a command/request and process it through the application service.

### Storing Redundant Derived Data

Storing both order lines and a total without a synchronization mechanism creates drift risk. Decide which data is the source of truth, which is recomputed, and which requires a snapshot for business reasons.

## 12. Testing Encapsulation and Mutation Rights

Tests should verify that all public paths uphold rules, rather than merely checking that getters/setters exist.

| Test Level | What to Verify | Example |
|---|---|---|
| Model unit test | Invariants and state transitions | Cannot confirm empty order; cannot cancel paid order |
| Value object unit test | Valid input and immutability | Cannot create order line with quantity 0 |
| Mapper unit test | ViewModel contains only intended display data | Internal notes excluded from customer View |
| Application service test | Permissions and operation coordination | Unauthorized person cannot confirm order |
| Controller/MVC test | Binding, validation, responses, and errors | Request with extra fields outside DTO causes no unintended state change |
| Integration test | Transactions, persistence, and concurrency | Stale version rejected under concurrent updates |

Examples of Model test cases:

```java
@Test
void cannotConfirmAnEmptyOrder() {
    Order order = new Order("ORD-1");

    assertThrows(IllegalStateException.class, order::confirm);
    assertEquals(OrderStatus.DRAFT, order.getStatus());
}

@Test
void cannotCancelPaidOrder() {
    Order order = new Order("ORD-2");
    order.addLine(new OrderLine(
            "BOOK-1", 1, new BigDecimal("120.00")));
    order.confirm();
    order.markPaid();

    assertThrows(IllegalStateException.class, order::cancel);
    assertEquals(OrderStatus.PAID, order.getStatus());
}

@Test
void returnedLinesCannotChangeInternalCollection() {
    Order order = new Order("ORD-3");
    order.addLine(new OrderLine(
            "BOOK-2", 1, new BigDecimal("80.00")));

    assertThrows(UnsupportedOperationException.class,
            () -> order.getLines().clear());
    assertEquals(1, order.getLines().size());
}
```

These illustrative snippets use JUnit 5 and assume the `Order` class from the earlier example. In a real project, add tests for access control, persistence errors, transactions, and concurrent behavior at the appropriate levels.

## 13. Workflow for Designing a Model Mutation Operation

When adding a data-mutating feature in an MVC application, you can follow this sequence:

1. **Identify user intent:** is the operation create, confirm, cancel, update address, or adjust quantity? Name the command after a meaningful action.
2. **List permitted input fields:** create a request DTO containing only the fields the operation needs to accept. Never receive the entire entity from the browser.
3. **Identify invariants:** which conditions must hold before and after the operation? Which Model is responsible for enforcing them?
4. **Define access permissions:** who is allowed to perform the action on which resource? Check on the server side in the application service or policy.
5. **Design the Model API:** provide action methods instead of general setters; control getters and collections so internal mutation capability is not exposed.
6. **Determine transactions and concurrency:** what must be saved together, could requests collide, and are retries safe?
7. **Create separate presentation data:** after processing, build a ViewModel containing only the data the View needs to read.
8. **Test each responsibility:** the Model protects invariants, the service checks permissions, the controller handles requests, and the repository handles persistence.

## Conclusion

Data encapsulation enables the Model to protect its internal representation and state through an intentional public interface. Controlling mutation rights determines who may request an action, which conditions must be met, and which component is responsible for enforcement. In MVC, the View submits intent and reads presentation data; the Controller receives requests and dispatches; the application service enforces authorization and transactions; the Model protects invariants and valid state transitions.

Good design does not depend on how many getters or setters exist, but on whether every mutation crosses the right boundaries and preserves system rules. When request DTOs, Models, application services, and ViewModels each have clear responsibilities, the application is easier to test, easier to extend, and safer against untrusted input.
