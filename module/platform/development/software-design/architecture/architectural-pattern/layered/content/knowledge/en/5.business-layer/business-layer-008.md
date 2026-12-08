# Expressing Business Errors and Outcomes Clearly

A use case typically has more than a single successful outcome. When placing an order, the system may create the order, reject it because a product is out of stock, or disallow placement because the customer has exceeded their credit limit. These cases carry different business meanings and must be expressed clearly enough for the application layer to decide the next step, the UI to show appropriate messages, and developers to test each scenario.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, focusing on organizing software using layered architecture. In the **Business Layer** chapter, we look at how to model business outcomes and errors so domain rules are not mixed with HTTP, database, or UI-specific messages.

## Business outcomes are more than success or failure

Consider an order-placement use case. Several outcomes can occur:

| Scenario | Business Meaning | Possible Handling |
|---|---|---|
| Order is valid and accepted | Use case completed | Save order and return order ID |
| A product lacks sufficient stock | Request cannot yet be fulfilled | Show product and shortfall quantity; user can adjust cart |
| Customer exceeds credit limit | Credit policy rejects order | Notify reason or guide user to contact support department |
| Order is already in a state disallowing re-placement | Action invalid for current state | Prompt to reload state or choose another action |
| Database temporarily unavailable | System cannot complete technical operation | Log, retry per policy, and return appropriate system error |

The first three cases are business outcomes the system can anticipate in normal operation. Database unavailability is a technical error: it does not mean the order request violated store policy. Collapsing all of them into `false`, `null`, or a generic message like "An error occurred" leaves the calling layer unsure how to respond.

A meaningful outcome usually answers three questions: was the action accepted, if not for what business reason, and is there safe, useful data for the caller to continue processing?

## Distinguishing business rejections from technical errors

A **business rejection** is an outcome predictable under the problem's rules or state. Examples: insufficient stock, customer ineligible for a promotion, or order already shipped so its address cannot be changed. Callers can usually take a follow-up action based on that result.

A **technical error** indicates a required operation could not complete due to environment or infrastructure. Examples: lost database connection, timeout calling a payment service, data decoding error, or misconfiguration. These errors generally require logging, monitoring, bounded retries, or translation into a system error response.

A **programming bug or internal invariant violation** occurs when code is called improperly or an internal state impossible by design is reached. For example, a function expecting an order with a customer receives `null`. Do not silently turn such a bug into "order placement failed," because doing so hides a defect that needs fixing.

The boundary between exceptions and explicit results depends on context. A rejection rule encountered routinely in normal operation should be considered for representation as a business result. An unexpected failure or condition preventing continuation usually fits an exception. Do not choose a representation solely based on whether a situation is named "error" or "exception."

## Using data types to express outcomes clearly

In Java, a simple approach is using an `enum` for rejection codes and a result type carrying state and related data:

```java
public enum PlaceOrderErrorCode {
    PRODUCT_UNAVAILABLE,
    CREDIT_LIMIT_EXCEEDED,
    ORDER_STATE_NOT_ALLOWED
}
```

```java
public record PlaceOrderError(
        PlaceOrderErrorCode code,
        Map<String, String> details) {

    public PlaceOrderError {
        Objects.requireNonNull(code, "code");
        details = Map.copyOf(details);
    }
}
```

```java
public sealed interface PlaceOrderResult
        permits PlaceOrderResult.Accepted, PlaceOrderResult.Rejected {

    record Accepted(UUID orderId, Money total)
            implements PlaceOrderResult {}

    record Rejected(PlaceOrderError error)
            implements PlaceOrderResult {}
}
```

`Accepted` represents a successful outcome with data needed by the next step. `Rejected` represents a structured business reason. A `sealed interface` restricts permitted outcome forms, helping readers see the main branches of a use case. `record` fits immutable result data and provides constructors, accessors, `equals`, and `hashCode`.

`details` can hold values such as product ID, requested quantity, or fulfillable quantity. Include only data needed for handling; never expose sensitive data or internal infrastructure details in public results. In larger domains, dedicated error types like `ProductUnavailable` or `CreditLimitExceeded` may be more type-safe than a map. Choose a level of detail matching the number of outcome types and caller needs.

## Producing outcomes from business rules

Suppose the ordering policy checks inventory and credit limit before confirming an order. The decision can be modeled as follows:

```java
public sealed interface PlaceOrderDecision
        permits PlaceOrderDecision.Ready, PlaceOrderDecision.Rejected {

    record Ready(Order order) implements PlaceOrderDecision {}
    record Rejected(PlaceOrderError error) implements PlaceOrderDecision {}
}
```

```java
public class OrderPolicy {
    public PlaceOrderDecision evaluate(
            Customer customer,
            Cart cart,
            Inventory inventory) {

        if (!customer.canPlaceOrder()) {
            return new PlaceOrderDecision.Rejected(
                new PlaceOrderError(
                    PlaceOrderErrorCode.CREDIT_LIMIT_EXCEEDED,
                    Map.of("customerId", customer.id().toString())
                )
            );
        }

        for (CartLine line : cart.lines()) {
            int available = inventory.availableQuantity(line.productId());
            if (available < line.quantity()) {
                return new PlaceOrderDecision.Rejected(
                    new PlaceOrderError(
                        PlaceOrderErrorCode.PRODUCT_UNAVAILABLE,
                        Map.of(
                            "productId", line.productId().toString(),
                            "requested", Integer.toString(line.quantity()),
                            "available", Integer.toString(available)
                        )
                    )
                );
            }
        }

        Order order = Order.create(customer, cart.lines());
        return new PlaceOrderDecision.Ready(order);
    }
}
```

This example illustrates returning a business decision; in a real system, checking and reserving stock must be designed with appropriate transaction or locking mechanisms to prevent two concurrent requests from claiming the same inventory. A plain stock-quantity read does not guarantee stock remains available when the order is saved.

The key point in this example is that the method does not return `null` on rejection and does not force the business layer to know HTTP status codes. The caller receives a structured value that clearly distinguishes `Ready` from `Rejected`. If more result data variants are needed, the sealed hierarchy can be extended with meaningfully named subtypes.

## Application layer orchestrating the outcome

The business layer decides based on problem rules; the application layer orchestrates loading data, invoking the decision, persisting results, and triggering follow-up effects. Example:

```java
@Service
class PlaceOrderService {
    private final CustomerRepository customers;
    private final CartRepository carts;
    private final InventoryRepository inventory;
    private final OrderPolicy orderPolicy;
    private final OrderRepository orders;

    PlaceOrderService(
            CustomerRepository customers,
            CartRepository carts,
            InventoryRepository inventory,
            OrderPolicy orderPolicy,
            OrderRepository orders) {
        this.customers = customers;
        this.carts = carts;
        this.inventory = inventory;
        this.orderPolicy = orderPolicy;
        this.orders = orders;
    }

    @Transactional
    public PlaceOrderResult place(PlaceOrderCommand command) {
        Customer customer = customers.getById(command.customerId());
        Cart cart = carts.getById(command.cartId());
        Inventory snapshot = inventory.loadFor(cart.productIds());

        PlaceOrderDecision decision = orderPolicy.evaluate(customer, cart, snapshot);
        if (decision instanceof PlaceOrderDecision.Ready ready) {
            Order order = ready.order();
            orders.save(order);
            return new PlaceOrderResult.Accepted(order.id(), order.total());
        }
        PlaceOrderError error = ((PlaceOrderDecision.Rejected) decision).error();
        return new PlaceOrderResult.Rejected(error);
    }
}
```

Two result types exist here because they serve two different boundaries. `PlaceOrderDecision` is the internal business decision: its success branch carries the newly created and validated `Order` aggregate. `PlaceOrderResult` is the use-case outcome: it carries only the data the calling layer needs, such as order ID, total amount, or structured error. The application service saves the aggregate in the `Ready` branch, then converts it into the application result. The rejection branch performs no save operation.

Transactions must be considered across the entire use case. If checking stock and deducting or reserving items must be atomic, related operations must be coordinated via suitable mechanisms in application/infrastructure. Simply adding `@Transactional` does not solve all concurrency issues, especially when inventory lives in another service or system.

## Mapping outcomes to interfaces at the system boundary

The domain should not return `ResponseEntity`, `HttpStatus`, `ProblemDetail`, or messages written specifically for one screen. Those are interface details. A controller or HTTP adapter can translate the application outcome into the API contract:

```java
@PostMapping("/orders")
ResponseEntity<?> place(@Valid @RequestBody PlaceOrderRequest request) {
    PlaceOrderResult result = placeOrder.place(
        new PlaceOrderCommand(request.customerId(), request.cartId())
    );

    if (result instanceof PlaceOrderResult.Accepted accepted) {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new PlaceOrderResponse(accepted.orderId(), accepted.total()));
    }

    PlaceOrderError error = ((PlaceOrderResult.Rejected) result).error();
    return switch (error.code()) {
        case PRODUCT_UNAVAILABLE -> ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ApiError.from("PRODUCT_UNAVAILABLE", error.details()));
        case CREDIT_LIMIT_EXCEEDED -> ResponseEntity.unprocessableEntity()
            .body(ApiError.from("CREDIT_LIMIT_EXCEEDED", error.details()));
        case ORDER_STATE_NOT_ALLOWED -> ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ApiError.from("ORDER_STATE_NOT_ALLOWED", error.details()));
    };
}
```

The HTTP status codes here are merely illustrative choices for the API contract. A system might use `409 Conflict`, `422 Unprocessable Content`, or another mapping depending on endpoint semantics and API conventions. What must be preserved is that the domain only expresses business meaning; the adapter decides how to convey that meaning.

User-facing messages can be generated in the UI from a stable code like `PRODUCT_UNAVAILABLE` and translated into the appropriate language. Avoid using `exception.getMessage()` or arbitrary message strings directly as machine-readable codes. Messages may change by language or presentation; error codes need to stay stable so clients and monitoring systems can handle them.

## When to use explicit results vs. exceptions?

| Scenario | Usually Appropriate Representation | Reason |
|---|---|---|
| Out of stock when placing order | Business rejection result | Normal possibility that the caller can handle |
| Ineligible for promotion | Business result or non-applicable value | Not necessarily a system error; may continue at regular price if policy permits |
| Order cannot be cancelled because shipped | Rejection result or strongly typed domain error | Needs to express state and reason per use-case contract |
| Database connection lost | Technical exception | Use case cannot complete required operation |
| Programming error such as passing `null` for required argument | Exception or fail-fast | Calling-code bug, not a user-facing business outcome |
| Resource does not exist | Absence result or domain error depending on semantics | Depends on whether "missing" is a normal outcome or a precondition violation |

Explicit results fit when callers need to inspect valid workflow branches. Exceptions fit when the current flow cannot continue normally or when an unexpected error must be handled at an appropriate boundary. Both checked and unchecked exceptions can be used in Java; the choice should be guided by contracts and handling, not a rigid rule that all business errors must be checked exceptions.

Do not catch every exception and return a generic `Rejected`. Doing so hides database outages, programming bugs, and conditions requiring operational alerts. Similarly, do not use exceptions for every normal conditional branch if doing so makes business flow hard to read and test.

## Designing error codes and detail payloads

A good error code has a stable name, expresses accurate business meaning, and does not depend on presentation. For example, `PRODUCT_UNAVAILABLE` describes an understandable condition; `ERROR_17` or `SomethingWentWrong` gives callers no clue what to do.

When designing accompanying details, consider:

- Supply only data needed for the caller to understand or resolve the issue.
- Use identifiers and structured values instead of concatenating everything into one free-form string.
- Never expose personal data, internal limits, security info, or infrastructure details.
- Do not force the domain to know display language. Translation and formatting belong to the presentation layer.
- Log technical diagnostics where appropriate, while avoiding logging tokens, passwords, or sensitive data.

You do not need to build a massive error-code system upfront. For a small domain, an enum and an error record may suffice. When multiple applications or integration partners rely on a stable contract, manage error codes and their meanings as part of a versioned API/domain contract.

## Testing outcome branches

Tests should verify both outcome semantics and side effects:

| Case | What to Verify |
|---|---|
| Eligible and in stock | Returns accepted result with correct order ID and total |
| Insufficient stock | Returns `PRODUCT_UNAVAILABLE` with required details; order is not saved |
| Credit limit exceeded | Returns `CREDIT_LIMIT_EXCEEDED`; no order created |
| State not allowed | Returns right reason and leaves current state unchanged |
| Repository encounters connection error | Technical exception propagates to handling boundary; not turned into business rejection |
| Error code mapped to HTTP | Adapter returns right status and API structure per contract |

Unit tests for a policy or domain can run without Spring or a database. Application service tests verify saving occurs only in the accepted branch and technical errors are not swallowed. Controller tests verify domain outcomes map properly to HTTP and DTOs. For contended inventory operations, integration tests or appropriate concurrency tests are needed to confirm reservation and transaction mechanisms.

## Keeping the result model right-sized

Clear representation helps the calling layer handle each scenario properly, gives users helpful guidance, and keeps the system from mixing business errors with technical failures. Yet every subtype, enum, and error code is also part of a contract to maintain. Do not build a complex hierarchy for every tiny function; start with branches that genuinely affect the caller's decision.

In a layered architecture, the domain or business layer expresses rules and outcomes in the language of the problem. The application layer orchestrates and decides how to proceed; interface adapters translate outcomes into HTTP, UI views, or integration messages; infrastructure handles technical errors from databases and external services. When each layer stays true to its meaning, the codebase stays easy to test, easy to change, and prevents transport details from dictating how the business is understood.
