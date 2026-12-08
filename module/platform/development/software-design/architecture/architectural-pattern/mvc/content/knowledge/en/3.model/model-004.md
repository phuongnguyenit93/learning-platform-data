# Placing Behavior Next to the Data It Manages

## Objectives

In MVC, the Model represents the data and business rules that the application must protect. An important way to organize the Model is to place behavior close to the data governed by that behavior. Instead of letting multiple components read and mutate state through public properties, the object owning the state exposes meaningful operations to check conditions itself and maintain validity.

This lesson explains how to encapsulate state alongside behavior, how to identify the right home for a business rule, and how to coordinate the Model with Controllers, Views, application services, and the persistence layer in a web application.

After completing this lesson, learners will be able to:

- Explain why data and its related behavior should stay close together.
- Distinguish a data-only object from a domain model with behavior.
- Design methods that enforce invariants and valid state transitions.
- Decide when behavior belongs to an entity, value object, domain service, or application service.
- Test business rules without depending on the web interface.

## 1. Principle: Data Has an Owner, and the Owner Protects the Data

An object usually takes responsibility for managing a piece of state. If that state has conditions that must always hold true, the object should provide behaviors to modify it according to those conditions.

For example, an order has a list of items and a processing status. Its rules might include:

- Items can only be added to a draft order.
- The quantity of each item must be greater than zero.
- An order with no items cannot be confirmed.
- A paid order cannot be cancelled through a normal cancel operation.

If `Order` simply exposes properties that can be mutated at will, any controller, service, or piece of code can put the order into an invalid state. If `Order` provides operations such as `addItem()`, `confirm()`, and `cancel()`, the object itself can check conditions before changing state.

That is what placing behavior next to the data it manages means: the code enforcing a rule resides near the owner of the state affected by that rule.

### Encapsulation Is More Than Hiding Fields

Encapsulation is often introduced by declaring private fields and providing getters/setters. That approach may hide storage details, yet it does not necessarily protect business rules.

For example:

    public class Order {
        private OrderStatus status;

        public OrderStatus getStatus() {
            return status;
        }

        public void setStatus(OrderStatus status) {
            this.status = status;
        }
    }

The field is already private, yet anywhere in the codebase can still call `setStatus()` to switch an order from `DRAFT` to `PAID`, even without confirmation or payment.

A business-meaningful API restricts how changes happen:

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        if (items.isEmpty()) {
            throw new IllegalStateException("Order must have at least one item");
        }
        status = OrderStatus.CONFIRMED;
    }

The caller requests a meaningful action (`confirm`) instead of assigning a status value directly. The object takes responsibility for deciding whether that action is valid.

## 2. Why Place Behavior Near the Data?

### Protecting Business Invariants

An invariant is a condition that must always hold true for an object or a group of objects throughout their valid lifecycle. For instance, line-item quantity must be positive, account balance must not be negative if overdrafts are forbidden, or a room reservation must not have an end time earlier than its start time.

If rules live only in a controller, another call path such as a background job, internal API, or test can bypass them. When rules are enforced where the state is owned, every flow invoking that behavior must obey the same conditions.

### Increasing Cohesion

A class has high cohesion when its data and operations serve one clear responsibility together. `Order` manages order lines and order status; operations for adding items, calculating totals, and confirming relate directly to that responsibility.

Conversely, if data sits in `Order` while the add-item rule sits in `OrderController`, the total calculation rule sits in `CheckoutService`, and the state transition rule sits in another helper, readers must trace through many places to understand one business concept.

### Reducing Coupling to Internal Structure

When callers only invoke `order.confirm()`, the class can change how it stores the item list or checks conditions without forcing all call sites to change. The API expresses business intent rather than attribute details.

### Easier Testing

Rules in the Model can be tested directly with unit tests. There is no need to set up HTTP requests, templates, or a database just to confirm that an empty order cannot be confirmed.

## 3. From a Data-Only Model to a Behavioral Domain Model

A data-only model (often called an anemic domain model) holds attributes in entity classes while nearly all rules live in services operating on those attributes.

For instance, the following style lets a service read and mutate state directly:

    public class Order {
        private OrderStatus status;
        private List<OrderItem> items;

        public OrderStatus getStatus() { return status; }
        public void setStatus(OrderStatus status) { this.status = status; }
        public List<OrderItem> getItems() { return items; }
    }

    public class OrderService {
        public void confirm(Order order) {
            if (order.getStatus() != OrderStatus.DRAFT) {
                throw new IllegalStateException();
            }
            if (order.getItems().isEmpty()) {
                throw new IllegalStateException();
            }
            order.setStatus(OrderStatus.CONFIRMED);
        }
    }

The issue is not having an `OrderService`. The issue is that the service must know internal structure and perform mutations that `Order` itself should protect. If another service also wants to confirm an order, the rule may be duplicated or applied inconsistently.

A behavioral domain model moves state-protection responsibility into the object:

    public class Order {
        private OrderStatus status = OrderStatus.DRAFT;
        private final List<OrderItem> items = new ArrayList<>();

        public void confirm() {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException("Order is not in draft status");
            }
            if (items.isEmpty()) {
                throw new IllegalStateException("Cannot confirm an empty order");
            }
            status = OrderStatus.CONFIRMED;
        }

        public OrderStatus status() {
            return status;
        }

        public List<OrderItem> items() {
            return List.copyOf(items);
        }
    }

In this example, `Order` retains control over state transitions. The returned list is an unmodifiable copy, so external code cannot bypass the object's API to add or remove items. Methods for adding and removing items should likewise be defined on `Order` with appropriate checks.

Not every application needs a sophisticated domain model. For simple CRUD screens, a data class and a procedural service can be clear enough. As business rules grow, with multiple states and multiple update flows, placing behavior inside the owner of the data protects consistency better.

## 4. Example: An Order Self-Managing Valid Transitions

Suppose an online store has orders consisting of multiple line items. When adding a product, the order must check its status, quantity, and whether the product is available for sale. The price at the time of addition is recorded on the order line so that the total amount does not change automatically if the product's catalog price changes later.

The example below simplifies currency, inventory, and persistence to focus on Model responsibilities.

    public enum OrderStatus {
        DRAFT,
        CONFIRMED,
        PAID,
        CANCELLED
    }

    public interface Product {
        String id();
        boolean isAvailableForSale();
        BigDecimal currentPrice();
    }

    public record OrderLine(
            String productId,
            BigDecimal unitPrice,
            int quantity) {

        public OrderLine {
            Objects.requireNonNull(productId);
            Objects.requireNonNull(unitPrice);

            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be greater than 0");
            }
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Price cannot be negative");
            }
        }

        public OrderLine increaseBy(int amount) {
            if (amount <= 0) {
                throw new IllegalArgumentException("Increment quantity must be greater than 0");
            }
            return new OrderLine(
                    productId,
                    unitPrice,
                    Math.addExact(quantity, amount));
        }

        public BigDecimal subtotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public final class Order {
        private final Map<String, OrderLine> lines = new LinkedHashMap<>();
        private OrderStatus status = OrderStatus.DRAFT;

        public void addItem(Product product, int quantity) {
            ensureDraft();
            Objects.requireNonNull(product);

            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be greater than 0");
            }
            if (!product.isAvailableForSale()) {
                throw new IllegalArgumentException("Product is not currently available for sale");
            }

            OrderLine current = lines.get(product.id());
            OrderLine updated = current == null
                    ? new OrderLine(product.id(), product.currentPrice(), quantity)
                    : current.increaseBy(quantity);

            lines.put(product.id(), updated);
        }

        public BigDecimal total() {
            return lines.values().stream()
                    .map(OrderLine::subtotal)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
        }

        public void confirm() {
            ensureDraft();
            if (lines.isEmpty()) {
                throw new IllegalStateException("Cannot confirm an empty order");
            }
            status = OrderStatus.CONFIRMED;
        }

        public void markPaid() {
            if (status != OrderStatus.CONFIRMED) {
                throw new IllegalStateException(
                        "Only confirmed orders can be marked as paid");
            }
            status = OrderStatus.PAID;
        }

        public void cancel() {
            if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
                throw new IllegalStateException(
                        "Cannot cancel order in current status");
            }
            status = OrderStatus.CANCELLED;
        }

        public OrderStatus status() {
            return status;
        }

        public List<OrderLine> lines() {
            return List.copyOf(lines.values());
        }

        private void ensureDraft() {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException(
                        "Only draft orders can be modified");
            }
        }
    }

Key points to note:

- `Order` owns the list of order lines and the order's status.
- `addItem()` ensures only draft orders can be edited, quantity is valid, and the product is sellable.
- `OrderLine` protects rules on quantity and price while computing the line subtotal itself.
- `confirm()`, `markPaid()`, and `cancel()` express business-meaningful state transitions.
- `lines()` does not grant callers permission to mutate the internal collection.
- The price is captured at the time the product is added. If the business requires re-checking prices upon confirmation, that rule must be added to the corresponding use case.

In a real system, money should typically be represented by a value object like `Money` carrying both an amount and a currency rather than a bare `BigDecimal`. The example would also need tax, discount, rounding, inventory, and concurrency policies depending on product requirements.

## 5. Deciding Whether Behavior Belongs to an Entity, Value Object, or Service

Placing behavior next to data does not mean every rule must sit inside a single entity. Look for the object that has enough information and the responsibility to own that rule.

### Entity: Behavior Changing Identifiable State

An Entity is an object with an identity throughout its lifecycle. An `Order` remains the same order even as its status transitions from `DRAFT` to `CONFIRMED` and then `PAID`.

Behaviors that change order state should belong to `Order`, such as:

- Adding or removing order lines while the order is a draft.
- Confirming the order.
- Recording payment status.
- Cancelling the order when conditions permit.

If a rule involves multiple entities within a single consistency boundary, the aggregate root is typically where public operations are exposed to protect that rule. In the example above, callers modify order lines through `Order` rather than directly editing the internal list.

### Value Object: Value-Based Behavior

A Value Object has no separate identity; two objects with the same values are considered equivalent by domain definition. Examples: `Money`, `DateRange`, `EmailAddress`, or `Quantity`.

Value Objects are typically immutable. They can hold behaviors such as:

- `Money.add(other)` checking that two monetary amounts share the same currency.
- `DateRange.overlaps(other)` determining whether two date ranges intersect.
- `EmailAddress` normalizing and checking address structure.

Placing behavior on value objects avoids duplicating calculations and checks across multiple places.

### Domain Service: Business Rules Without a Natural Single Owner

Some rules involve multiple entities or concepts where no single object is a natural owner. In that case, a domain service can express that behavior.

For example, calculating shipping fees may depend on the shipping address, total order weight, service region, and shipping policy. It is unnecessary to force all rules into `Order` or `Address`; a `ShippingFeePolicy` can accept the necessary inputs and compute the result.

A domain service should represent a clear business rule. If it merely loads data, calls repositories, sends emails, and orchestrates technical steps, it may actually be doing the work of an application service.

### Application Service: Use Case Coordination

An application service orchestrates a complete operation: loading aggregates, invoking domain behavior, saving changes, and coordinating integration ports when needed. It usually defines the transaction boundary.

Example:

    @Service
    public class ConfirmOrderService {
        private final OrderRepository orders;

        public ConfirmOrderService(OrderRepository orders) {
            this.orders = orders;
        }

        @Transactional
        public void confirm(UUID orderId) {
            Order order = orders.findById(orderId)
                    .orElseThrow(OrderNotFoundException::new);

            order.confirm();

            orders.save(order);
        }
    }

The application service orchestrates loading and saving `Order`. The rule for "which order can be confirmed" remains in `Order.confirm()`. Thanks to that, the same behavior can be invoked from a web controller, a background job, or another processing flow.

## 6. Connecting the Model with Controller and View in MVC

In a web application, the Controller receives the request, validates input data at the protocol boundary, invokes the appropriate application service or behavior, and prepares the response. The Controller should not directly mutate individual fields of the Model to execute all business rules itself.

For example, a controller may accept an order confirmation request:

    @PostMapping("/{id}/confirm")
    public String confirm(@PathVariable UUID id) {
        confirmOrderService.confirm(id);
        return "redirect:/orders/" + id;
    }

The Controller does not need to know whether `Order` stores line items in a `Map` or a `List`, nor does it need to check every state transition condition itself. It simply dispatches the request to the use case.

The View receives prepared data to present. It can display the order status, list of line items, and appropriate messages, yet it should not decide whether the order can be confirmed. Hiding a "Confirm" button in the UI only assists user experience; the Model must still check conditions because requests can be sent directly.

Distinguish the types of checks:

| Check Type | Example | Appropriate Location |
|---|---|---|
| Input structure | Is `quantity` an integer? Is `orderId` validly formatted? | Binding, DTO, validation at the Controller boundary |
| Invariant rules | Quantity must be positive; empty order cannot be confirmed | Model or value object owning the data |
| Use case rules | Does the current user have permission to confirm this order? | Application service or access control policy |
| Cross-system rules | Send notification after confirmation; sync status with payment gateway | Application service and integration adapters |

A rule may be checked across multiple layers for different purposes. For instance, form validation reports errors early so users can fix input, whereas the Model still protects invariants whenever behavior is invoked from any path.

## 7. Testing Model Behavior

Because business behavior is placed near the data, it can be tested directly with unit tests. Some cases for `Order`:

| Case | Expected Result |
|---|---|
| Add product to draft order with positive quantity | Line item added and total updated |
| Add quantity equal to 0 or negative | Rejects operation |
| Add product not permitted for sale | Rejects operation |
| Confirm an empty order | Rejects operation |
| Confirm a draft order with items | Status changes to `CONFIRMED` |
| Add item after confirmation | Rejects operation |
| Mark as paid before confirmation | Rejects operation |
| Cancel a paid order | Rejects operation per example policy |

JUnit test example:

    @Test
    void cannotConfirmAnEmptyOrder() {
        Order order = new Order();

        assertThrows(
                IllegalStateException.class,
                order::confirm);

        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void confirmingAnOrderWithItemsChangesItsStatus() {
        Order order = new Order();
        Product product = availableProduct("course-101", new BigDecimal("120.00"));

        order.addItem(product, 2);
        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertEquals(new BigDecimal("240.00"), order.total());
    }

Unit tests should focus on observable behavior and business conditions. There is no need to inspect private fields via reflection or couple tests to internal storage structures.

Other kinds of tests remain necessary:

- Unit tests check rules in entities and value objects.
- Integration tests verify mapping, saving, and loading aggregates through repositories.
- Application tests verify transaction boundaries and component coordination.
- Controller tests verify binding, HTTP codes, navigation, and error responses.

## 8. Boundaries and Common Design Mistakes

### Putting Every Behavior into One Entity

An entity with too many responsibilities becomes hard to understand. `Order` should not send emails itself, call a payment gateway over HTTP, write infrastructure logs, or drive deployment workflows. It should hold rules related to order state. Application services and adapters handle orchestration and integration.

### Exposing Setters for Every Attribute

General-purpose setters allow state to change in any order. Prefer methods expressing business intent such as `confirm()`, `cancel()`, or `changeShippingAddress()`, exposing only valid operations.

Not every attribute needs a setter. Some attributes are assigned only at object creation; others change only through a conditional behavior.

### Putting Database Access and HTTP into Entities

Entities should focus on domain business rules. Calling repositories directly, sending HTTP requests, or depending on a web framework makes the Model hard to test and hard to reuse. The application service coordinates with repositories and adapters, then invokes entity behavior.

### Duplicating the Same Rule Across Layers

Input validation in the Controller is useful, yet it does not replace invariant checks in the Model. Conversely, the Model does not need to know how to render errors for the user. Each layer checks what belongs to its responsibility and passes errors across clear contracts.

### Assuming Every Application Needs a Complex Domain Model

A simple content catalog or admin page doing only CRUD may not need richly behavioral entities. Choose the modeling depth based on business complexity. When there are many rules, states, and update flows, the benefits of encapsulating behavior become clearer.

### Confusing In-Memory Invariants with Concurrent Consistency

A `confirm()` method can check the object's current state, yet that alone does not resolve two concurrent requests loading and confirming the same order simultaneously. The application may need transactions, appropriate locks, optimistic locking with a version field, unique constraints, or idempotency mechanisms depending on the business domain.

Business rules in the Model and consistency mechanisms in the persistence layer must work together. Do not assume that encapsulating logic in a class automatically handles every race condition between processes.

## 9. Practical Design Workflow

When designing a behavioral Model, you can follow this sequence:

1. Identify the business concept and the state it owns. For example, an order has line items and a processing status.
2. List the invariants that must remain true. For example, items cannot be added to a confirmed order.
3. Identify the valid actions that change state. For example, `addItem()`, `confirm()`, `markPaid()`, `cancel()`.
4. Place each action on the object that has enough data and responsibility to enforce the rule.
5. Use value objects for concepts defined by values and carrying their own rules.
6. Use a domain service when a rule has no natural owner among entities or value objects.
7. Let the application service orchestrate loading data, transactions, persistence, and integrations.
8. Test valid and invalid transitions before wiring into Controllers and Views.

When reviewing an existing design, look for code that frequently reads an entity's attributes, makes a decision itself, and assigns state. That is a sign a rule may be sitting far from the data it manages. Consider moving the rule into an intent-revealing method, then updating callers to use that API.

## Conclusion

Placing behavior next to the data it manages is a way to build Models with clear responsibilities. Entities protect their state and business transitions; value objects encapsulate value-based rules; domain services handle rules without a natural single owner; application services coordinate use cases and external components.

In MVC, this organization lets the Controller focus on receiving and dispatching requests, the View focus on presentation, and the Model hold the rules that must always hold true. The result is business behavior that is more consistent, easier to test, and less coupled to any single entry path of the application.
