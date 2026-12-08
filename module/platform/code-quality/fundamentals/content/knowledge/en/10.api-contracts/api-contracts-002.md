# Naming, Parameter Types, and Return Values That Express Intent

## 1. An API Contract Starts With What Callers Can Understand and Trust

A public method is a point of contact between two pieces of software, two development teams, or two points in a product's lifecycle. When reading `calculate(String x, double y)`, callers must guess whether `x` is an order ID or a customer ID, whether `y` is a rate or a monetary amount, and by which rules the result is computed. When reading `calculateShippingFee(OrderSubtotal subtotal, DeliveryMode mode)`, part of the intent is already visible right in the signature.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. Under the **API Contracts** chapter, this lesson focuses on how **naming, parameter types, and return values** express the commitments that the API provider must fulfill and the consumer has the right to rely on.

An **API contract** is not merely a callable function or parseable JSON. It includes: valid inputs, what results mean, how errors are represented, what side effects may occur, which invariants are preserved, and what is maintained across versions. A well-designed signature makes many rules clear before anyone has to read the internal code.

For example, the two declarations below convey vastly different levels of information:

```java
boolean process(String id, int n, boolean f);

CancellationResult cancelOrder(CancelOrderCommand command);
```

With the first signature, callers can hardly tell whether `n` is a quantity or a retry count; what `f` means; or whether `false` means the request was rejected or the service failed. The second signature at least expresses the action and a dedicated data model. However, **a clear name alone is not enough to prove the contract is right**: `CancellationResult` must distinguish important business outcomes; timeout handling and request retries still need to be designed, documented, and tested.

After this lesson, learners will be able to:

- Evaluate whether method names and domain names express behavior, state, and side effects.
- Choose parameter types that prevent value mix-ups, wrong units, invalid states, and confusing parameter lists.
- Design return types to distinguish presence/absence of data, business outcomes, errors, and indeterminate states.
- Read and write Java examples with clear contracts, along with test cases demonstrating public behavior.
- Recognize API changes that risk breaking compatibility even when the syntax or source code looks simpler.

## 2. What Questions Should a Signature Answer?

Before publishing an API, look at it from the perspective of someone who sees only the documentation and method signature:

| Component | Caller's Question | Examples to Express |
| --- | --- | --- |
| **Action name** | Does the method look up, compute, validate, or mutate data? | `findOrderById`, `calculateTax`, `cancelOrder` |
| **Target object** | Which business entity does the action apply to? | `orderId`, `customerId`, `paymentRequest` |
| **Input data types** | What values are valid, and what units and states are accepted? | `Duration`, `Money`, `OrderId`, `DeliveryMode` |
| **Return value** | Is success confirmed, not found, rejected, or outcome unknown? | `Optional<Order>`, `CancellationResult` |
| **Side effects** | Does it write data, send over the network, emit notifications, or create transactions? | `reserveInventory` implies a state change |
| **Error behavior** | How are bad inputs, business rejections, timeouts, and programming bugs distinguished? | Valid exceptions, status-bearing result types |
| **Timing constraints** | Are there timeouts, asynchronicity, idempotency requirements, or transactions? | `CompletableFuture<Quote>`, `requestId`, contract docs |

Not every rule can be crammed into names or signatures. Things like "the same request must not charge money twice," "whether error codes stay stable across versions," or "under what conditions retries are allowed" require **explicit contracts in documentation, tests, and execution sites**.

Quick check: can callers choose the right inputs and handle every valid outcome **without opening the implementation**? If they always have to read the implementation to know what to pass, the contract is likely missing semantics.

## 3. Name According to Real Behavior, Especially Side Effects

### 3.1. Verbs Help Distinguish Queries From Mutations

| Name Pattern | Typical Implied Intent | What to Verify |
| --- | --- | --- |
| `findOrderById` | Look up an order, which might not exist | How is "not found" represented? |
| `getRequiredOrder` | Retrieve an order that must exist | What error is thrown if missing? |
| `calculateShippingFee` | Compute a result from inputs | Does it read configuration or have side effects? |
| `validateOrder` | Check data or rules | Returns errors or throws; does it write data? |
| `reserveInventory` | Mutate inventory / hold stock | Are there transactions, duplicate protection, and unknown states? |
| `publishOrderCreated` | Emit an event | Does the result mean durably recorded, sent, or consumed? |
| `cancelOrder` | Request order cancellation | Can cancellation be rejected; is retrying safe? |

Names like `process`, `handle`, `run`, or `execute` are not automatically wrong. They make sense when the context is already very specific, such as a `MessageHandler` interface with a `handle(Message)` method. But when a service holds multiple business operations, `process(String)` does not help callers tell operations and consequences apart.

Do not name a method `isOrderValid` if it both validates and saves the order. Question-form names suggest a check; if there are side effects, design and name it so callers can recognize them.

### 3.2. Booleans Are Only Good When the Question Truly Has Two Outcomes

```java
boolean canCancelOrder(Order order);
boolean isPaymentCaptured(Payment payment);
boolean hasOutstandingBalance(Customer customer);
```

These names express clear predicates. However, if a payment request can be in `CAPTURED`, `DECLINED`, or `PENDING_RECONCILIATION` states, a `boolean wasPaid` cannot fully reflect the contract. An indeterminate state is not simply `false`.

Avoid double negatives like `if (!isNotAllowed)`; avoid names like `isSuccessful` if "success" is not defined. Do not compress a three-state business outcome into a boolean just to keep the name short.

### 3.3. Consistency Matters More Than Personal Preference

If the entire system calls an entity `reservation`, having a new API call the same entity `booking` can make readers think they are two different concepts. Standardize domain terminology, state names, and operation naming across code, documentation, and network contracts.

For public Java libraries, choose stable names because renaming a method can cause caller code to fail compilation or break linking with existing bytecode. Whether a "better new name" is worth it must be weighed against migration costs.

## 4. Parameter Types: Leverage the Type System to Prevent Mix-Ups

A signature using only primitive types allows many values that are **syntactically valid yet semantically wrong**.

### 4.1. Primitive Obsession: Multiple Same-Typed Values With Different Meanings

```java
void transfer(String fromId, String toId, long amount, long timeout);
```

Callers can swap `fromId` and `toId` without the compiler noticing; is `amount` in major or minor currency units? Is `timeout` in seconds or milliseconds? Nothing in the signature guards against those mistakes.

A clearer direction is to use domain types:

```java
record AccountId(String value) {}
record TransferAmount(long minorUnits, String currencyCode) {}

void transfer(
        AccountId sourceAccount,
        AccountId destinationAccount,
        TransferAmount amount,
        java.time.Duration timeout);
```

The `record` types here only illustrate data-type semantics. Production versions must validate blank values, currency codes, limits, and exact rules. Do not assume that merely creating a `record` provides validation or immutability.

If using `BigDecimal` for money, attach the currency unit and rounding rules; if using `long` in minor units, define the minor unit for each currency and bounds to avoid overflow.

### 4.2. Units Are Part of the Contract

```java
void setTimeout(long value);               // Ambiguous
void setTimeoutMillis(long timeoutMillis); // Unit is clearer
void setTimeout(java.time.Duration timeout); // Type expresses intent
```

If a parameter is an integer at an HTTP boundary, a name like `timeoutMillis` may be necessary. In Java domain code, `Duration` is usually clearer because it does not force every caller to remember conversions. For points in time, use `Instant` or an appropriate date/calendar type; do not confuse `Instant` (a point in time) with `Duration` (an amount of time).

A bug turning `30` seconds into `30` milliseconds may go undetected by the compiler; therefore, names, types, documentation, and boundary tests all matter.

### 4.3. Avoid Ambiguous Control Parameters

```java
createOrder(customerId, items, true, false);
```

Do the last two values mean "send email," "reserve stock," "skip checks," or "test order"? Callers cannot tell from the call site alone. If the behaviors are distinct domain choices, consider:

```java
enum NotificationPolicy { SEND_CONFIRMATION, SKIP_CONFIRMATION }
enum ReservationPolicy { RESERVE_NOW, RESERVE_LATER }

createOrder(customerId, items,
        NotificationPolicy.SEND_CONFIRMATION,
        ReservationPolicy.RESERVE_NOW);
```

If multiple parameters always travel together and share invariants, a named request type can be better than many separate parameters. Do not create a new enum for every internal boolean; what matters is **preventing confusion at boundaries others must use**.

### 4.4. Group Parameters Into a Meaningful Request

```java
cancelOrder(String orderId, String requestId, String reason,
            String operatorId, boolean notifyCustomer);
```

When a signature has many values of the same type, reordering or adding parameters easily introduces bugs. A `CancelOrderCommand` can group the data and enforce validation rules:

```java
record CancelOrderCommand(
        OrderId orderId,
        RequestId requestId,
        String reason,
        NotificationPolicy notificationPolicy) {}
```

Distinguish carefully: a command type expresses the dataset **of a business action**, whereas a generic DTO with dozens of optional fields can obscure even more than a parameter list. Create a command when the fields truly belong to a unified contract.

## 5. Nullability and Absent Data Must Be Defined

Java allows passing `null` for many reference types; signatures often do not explicitly indicate whether it is accepted. Hence, establish consistent rules and validate at boundaries.

| Situation | Often Useful Representation | What the Contract Must Clarify |
| --- | --- | --- |
| Single entity not found | `Optional<Order>` | Non-existence is a normal outcome |
| Empty list found | Empty `List<Order>` | Zero elements, not equivalent to a query error |
| Missing required field | Meaningful validation / exception | Input is rejected; do not proceed to side effects |
| Database error | Categorized exception or error result | Must not be turned into "not found" |
| Optional value in request | Optional field with clear convention | What do omitted field, `null`, and empty value mean? |
| Unknown outcome after timeout | Dedicated status type | Do not conclude business failure |

Example:

```java
java.util.Optional<Order> findOrderById(OrderId orderId);
java.util.List<Order> findOrdersForCustomer(CustomerId customerId);
```

`Optional.empty()` fits when a missing order is an expected situation. If the query fails due to a dropped connection, returning `Optional.empty()` makes callers think "no order exists"; that violates the contract. Likewise, an empty list only makes sense when the query **succeeded and found zero records**.

Do not use `Optional` as an automatic cure-all for every parameter or data field. Focus on choosing a clear expression for absent data at the **API boundary**.

## 6. Return Types: Give Callers Enough Information to Decide

### 6.1. Avoid Returning `boolean` When Business Logic Has Multiple Outcomes

Consider the API:

```java
boolean cancel(String orderId);
```

`true` could mean cancelled, cancellation request accepted, or merely that a command was successfully queued. `false` could mean already cancelled, insufficient permissions, past cancellation deadline, order does not exist, or service failure. If callers need to distinguish these to show messages and retry safely, a boolean lacks information.

Instead, represent meaningful outcomes:

```java
enum CancellationOutcome {
    CANCELLED,
    ALREADY_CANCELLED,
    NOT_ALLOWED,
    PENDING_RECONCILIATION
}
```

`PENDING_RECONCILIATION` describes a situation where **it is not yet determined whether the external operation completed**, such as losing the response after sending a network request. If the API is completely synchronous inside a local transaction and the outcome can always be determined, there is no need to invent this state. Only add states that match the real failure model.

### 6.2. Distinguish Business Success From Technical Failure

- **Business success**: the operation completed per contract, e.g., `CANCELLED`.
- **Valid business outcome but not executed**: the order cannot be cancelled because it was already shipped, e.g., `NOT_ALLOWED`.
- **No data**: the entity does not exist, which may be `Optional.empty()` or a `NOT_FOUND` outcome depending on the contract.
- **Input error**: malformed, missing fields, or invariant violations, requiring informative rejection.
- **Infrastructure error**: database unavailable, network error, timeout; must not be disguised as a business rejection.
- **Indeterminate outcome**: the external request may have run even though the client received no response; requires reconciliation/idempotency.

A good result type lets the caller choose the right action. However, **types only describe**; they do not by themselves enforce transaction, durability, or reconciliation guarantees. That responsibility belongs to the implementation behind the contract.

### 6.3. Use Stable, Semantic Return Types

```java
Object getResult();                 // Caller must cast and guess meaning
java.util.Map<String, Object> getResult(); // Keys and values are not type-protected
OrderSummary getOrderSummary(OrderId id);  // Contract has a concrete shape
```

Using `Object` or `Map<String, Object>` can sometimes fit dynamic data with external schemas, but should not be chosen simply because the result model has not been defined yet. An `OrderSummary` with named fields and invariants makes reviews, testing, and refactoring clearer.

For collections, consider returning `List` or `Set` according to ordering and uniqueness semantics; do not return concrete implementations like `ArrayList` unless the contract truly requires it. For asynchronous results, `CompletableFuture<T>` indicates the call returns a future value rather than immediately available data, yet it still requires documentation on errors, timeouts, and cancellation.

## 7. Complete Java Example: An Order Cancellation API With Clear Intent

Suppose a system allows cancelling an order through an external service. The rules **assumed for this lesson** are:

1. Both order ID and request ID are required and must not be blank.
2. The executor must use the request ID to recognize repeated calls of the **same logical request**.
3. Outcomes can be cancelled, already cancelled, not allowed to cancel, or pending reconciliation when the outcome is unknown.
4. The service-layer API must not treat a timeout as `NOT_ALLOWED`; that would be business-incorrect.
5. Transaction execution, state persistence, and reconciliation live behind the `CancellationGateway` boundary.

The following Java 17 example demonstrates **naming, parameter types, and results**. All declarations are in a single file `CancellationService.java`:

```java
import java.util.Objects;

public final class CancellationService {
    public record OrderId(String value) {
        public OrderId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("orderId must not be blank");
            }
        }
    }

    public record RequestId(String value) {
        public RequestId {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("requestId must not be blank");
            }
        }
    }

    public record CancelOrderCommand(OrderId orderId, RequestId requestId) {
        public CancelOrderCommand {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(requestId, "requestId");
        }
    }

    public enum CancellationOutcome {
        CANCELLED,
        ALREADY_CANCELLED,
        NOT_ALLOWED,
        PENDING_RECONCILIATION
    }

    public record CancellationResult(
            OrderId orderId,
            CancellationOutcome outcome) {
        public CancellationResult {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(outcome, "outcome");
        }
    }

    public interface CancellationGateway {
        CancellationResult cancelOnce(CancelOrderCommand command);
    }

    private final CancellationGateway gateway;

    public CancellationService(CancellationGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public CancellationResult cancelOrder(CancelOrderCommand command) {
        Objects.requireNonNull(command, "command");

        CancellationResult result = Objects.requireNonNull(
                gateway.cancelOnce(command), "gateway result");

        if (!result.orderId().equals(command.orderId())) {
            throw new IllegalStateException("Mismatched orderId from gateway");
        }
        return result;
    }
}
```

Here:

- `OrderId` and `RequestId` prevent mixing up two ID strings with different meanings; constructors reject blank values.
- `CancelOrderCommand` groups the data belonging to the same action; callers do not have to remember the order of two `String` parameters.
- `cancelOrder` expresses that this is a **state-mutating command**, not a pure query.
- `CancellationOutcome` expresses four important outcomes that a boolean cannot easily distinguish.
- `CancellationResult` ties the outcome to the exact order and validates required values.
- `CancellationGateway` is a purposeful boundary: where external communication, idempotency, and indeterminate states are handled.
- `CancellationService` does not swallow every exception and return success; it enforces some invariants of the output contract.

**Limitation to understand clearly:** the `cancelOnce` interface itself does not guarantee idempotency. A real implementation must durably persist the relationship between `RequestId`, request payload, and result; handle concurrent duplicates; and if a timeout occurs after the receiver already cancelled the order, the system must have a lookup/reconciliation mechanism. Transactions, unique constraints, an outbox, or equivalent mechanisms may be needed depending on architecture. You cannot look solely at a signature and claim operational guarantees are fulfilled.

### 7.1. Readable Usage on the Caller Side

```java
var orderId = new CancellationService.OrderId("order-42");
var requestId = new CancellationService.RequestId("request-2026-42");
var command = new CancellationService.CancelOrderCommand(orderId, requestId);

CancellationService.CancellationResult result =
        cancellationService.cancelOrder(command);

switch (result.outcome()) {
    case CANCELLED -> showMessage("Order cancelled");
    case ALREADY_CANCELLED -> showMessage("Order was already cancelled");
    case NOT_ALLOWED -> showMessage("Order cannot be cancelled in its current state");
    case PENDING_RECONCILIATION ->
            showMessage("Request is being verified; do not resend arbitrarily");
}
```

`showMessage` and the variable `cancellationService` represent caller-side components not included in `CancellationService.java` above. The snippet highlights that each outcome is handled according to its exact semantics; another caller might log, update the UI, or emit events based on the same contract.

### 7.2. Testing the Service-Layer Contract With JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CancellationServiceTest {
    @Test
    void rejectsBlankOrderId() {
        assertThrows(IllegalArgumentException.class,
                () -> new CancellationService.OrderId("  "));
    }

    @Test
    void returnsExplicitBusinessOutcome() {
        CancellationService.CancellationGateway gateway = command ->
                new CancellationService.CancellationResult(
                        command.orderId(),
                        CancellationService.CancellationOutcome.NOT_ALLOWED);

        var service = new CancellationService(gateway);
        var command = new CancellationService.CancelOrderCommand(
                new CancellationService.OrderId("order-42"),
                new CancellationService.RequestId("req-42"));

        var result = service.cancelOrder(command);

        assertEquals(CancellationService.CancellationOutcome.NOT_ALLOWED,
                result.outcome());
    }

    @Test
    void refusesMismatchedGatewayResult() {
        CancellationService.CancellationGateway gateway = command ->
                new CancellationService.CancellationResult(
                        new CancellationService.OrderId("other-order"),
                        CancellationService.CancellationOutcome.CANCELLED);

        var service = new CancellationService(gateway);
        var command = new CancellationService.CancelOrderCommand(
                new CancellationService.OrderId("order-42"),
                new CancellationService.RequestId("req-42"));

        assertThrows(IllegalStateException.class,
                () -> service.cancelOrder(command));
    }
}
```

The tests verify validation, a business outcome, and an invariant on the order ID. They **do not prove** idempotency, transactions, or reconciliation in the real implementation; those guarantees require integration tests with a database/external gateway or simulations of lost responses and concurrent execution.

## 8. API Contracts Also Include Behavior That Types Cannot Fully Express

Strong types reduce many mistakes, yet do not answer every question on their own. The API provider should clearly document:

| Contract Item | Example to State |
| --- | --- |
| Precondition | `quantity > 0`; order ID must match required format |
| Postcondition | Returns `CANCELLED` once the cancelled state has been saved per commitment |
| Invariant | One `RequestId` must not be bound to two different logical requests |
| Input error | Throws `IllegalArgumentException` or returns structured validation errors |
| Infrastructure error | Timeout is not converted into `NOT_ALLOWED` |
| Side effects | Persists state, emits events, calls external gateway |
| Sequence / timing | Does the result mean completed or merely accepted for processing? |
| Safe repeatability | Does retrying with the same key cause additional side effects? |
| Access control | Is the caller permitted to cancel this order? |
| Versioning | Which behaviors are preserved for older callers? |

An API named `createPayment` returning HTTP 202 "Accepted" does not mean payment has completed. Similarly, receiving HTTP 200 from an external service is not enough to prove a business change was durably recorded if the external contract only confirms receipt. Tie names and statuses to **the real commit point** in the system.

### 8.1. Errors Must Be Purposefully Mapped at the HTTP Boundary

An illustrative mapping **depending on the specific contract**:

| Situation | Potentially Suitable Response | What Must Be Preserved |
| --- | --- | --- |
| Malformed request or missing field | HTTP 400 with validation errors | Perform no side effects |
| Insufficient permissions | HTTP 403 (if authenticated and resource is known) | Do not leak unauthorized data |
| Entity not found | HTTP 404 under an appropriate contract | Do not confuse with database error |
| Conflict with current state | HTTP 409 if the resource model fits | Express the conflicting condition |
| Accepted for asynchronous processing | HTTP 202 with status/lookup location | Do not report completion when merely accepted |
| Dependency temporarily unavailable | HTTP 503 when appropriate | Bounded retry, avoid creating duplicate side effects |

This table is an API design example, **not a strict one-to-one rule** for all domains and frameworks. "Already cancelled" can be treated as an idempotent success or as a distinct outcome depending on the contract. Choosing HTTP statuses must stay consistent with system documentation and existing client behavior.

### 8.2. Do Not Use Exceptions as a Dumping Ground for Every State

An API that throws only `RuntimeException` for every situation forces callers into broad catches, parsing message strings, and struggling to distinguish states. Conversely, creating dozens of exception classes for normal outcomes also makes an API hard to use.

Choose **enums/result types** for business possibilities that callers must regularly decide on; choose **meaningful exceptions** for invalid inputs or unrecoverable failures, depending on API conventions. A `Result<T, E>` model can be used if the project already has one, but there is no need to invent a massive generic framework just to handle a single method.

## 9. Compatibility: Improving Names or Return Types Can Still Break APIs

### 9.1. Seemingly Small Changes With Large Impact

| Change | Risk |
| --- | --- |
| `find(String)` changed to `find(OrderId)` | Old Java callers must recompile or convert arguments |
| `Order` changed to `Optional<Order>` | Old callers can no longer handle the return type as before; old bytecode may fail to link |
| `getTimeoutMillis()` to `getTimeoutSeconds()` | If only the name changes without changing the actual unit, the contract becomes wrong |
| `false` used to mean "not found," now means "network error" | Semantics changed even though signature is unchanged |
| Returning an empty list instead of throwing when query fails | Disguises infrastructure failure as a business result |
| Renaming JSON field from `customerId` to `id` | Old clients may fail to parse |
| Adding a new enum value | Callers may not handle unknown states, especially in switches without a compatible fallback |

Parameter names in Java **are usually not part of the compile-time method signature**, yet they can appear in documentation, reflection metadata, or framework binding mechanisms if configured. Thus, renaming an internal parameter may be safe for ordinary Java callers, but should not be assumed universally safe across all integration mechanisms.

### 9.2. Evolving Contracts Step by Step

Suppose a long-lived library provides:

```java
// Legacy contract: returns null if not found.
Order findOrder(String orderId);
```

The team wants new consumers to handle absence via `Optional<Order>` while using a validated `OrderId`. One transition approach:

```java
@Deprecated(since = "2.0")
Order findOrder(String orderId);

java.util.Optional<Order> findOrderById(OrderId orderId);
```

The declarations above are an **API sketch**, with `Order` and `OrderId` defined in the library. You must provide adapters or real implementations for both methods, test the old behavior, update documentation, and determine when callers can migrate. The `@Deprecated` annotation alone does not guarantee that removing the old API in the next release is safe.

If the contract is an HTTP API, you can support the old field during a transition period, provide versioned endpoints, or execute an expand–migrate–contract strategy. Compatibility must be verified against real data and callers, including mobile app versions that have not yet updated.

### 9.3. Do Not Add Ambiguous Overloads

```java
void send(String message);
void send(java.util.Map<String, String> options);
```

A call like `send(null)` is ambiguous because both overloads accept reference types and neither is more specific than the other. When adding overloads, evaluate existing call paths, type inference, and `null` cases. Sometimes **different method names that state intent clearly** are better than multiple overloads with distant semantics.

## 10. Trade-Offs: Express Intent While Keeping the API Reasonably Simple

Do not turn every string into a separate class or every outcome into a deep hierarchy. The goal is to reduce **impactful mix-up risks**, not to multiply types for their own sake.

| Decision | Benefit | Cost / Limitation | When to Consider |
| --- | --- | --- | --- |
| `OrderId` type instead of `String` | Cannot mix up with `CustomerId`; can validate | Extra types and conversions at boundaries | Multiple distinct IDs where mix-ups cause bugs |
| `Duration` instead of `long` | Prevents unit errors | Needs conversion when interfacing with numeric APIs | Time values with business meaning |
| Command record instead of parameter list | Groups data, clear when adding rules | Extra data type needed | Many related parameters or shared invariants |
| Enum outcome instead of boolean | Represents multiple states | Callers must handle distinct outcomes | Domain genuinely has more than two possibilities |
| `Optional<T>` when not found | Absence made explicit | Requires consistent convention across APIs | Non-existence is an expected case |
| Multi-tier generic Result | Can unify error handling | Easy to over-engineer a framework | Multiple APIs genuinely share a stable error contract |
| Gateway boundary interface | Isolates external integration | Extra layer to maintain | External dependencies or multiple significant implementations |

For an internal function that simply adds two integers, `sum(int a, int b)` can be completely sufficient. For a financial system with multiple currencies, `transfer(long a, long b)` is not safe enough. Choose contract strength based on **the impact of misuse, scope of usage, and likelihood of change**, not absolute preference.

## 11. A Practical API Design and Review Workflow

1. **Write a one-sentence purpose:** "This API allows [whom] to perform [action] on [object] and receive [meaningful result]."
2. **List valid inputs:** field names, units, types, nullability constraints, permissions, and relationships between values.
3. **Choose names and types that reveal intent:** do not use `String`, `long`, or `boolean` for multiple hard-to-distinguish concepts if confusion is risky.
4. **Map business outcomes:** success, not found, rejected, pending; include only real cases.
5. **Separate technical failures:** timeouts, data-access failures, and programming bugs; do not disguise them as business rejections.
6. **Define side effects and commit points:** "accepted" differs from "completed"; whether repeated calls are safe.
7. **Test at the boundary:** valid cases, boundary values, missing data, business outcomes, and unexpected results from dependencies.
8. **Evaluate compatibility:** old callers, precompiled libraries, JSON payloads, API versions, and new enum cases.
9. **Keep the contract next to usage:** Javadoc/OpenAPI, usage examples, and test cases should be updated alongside the code.
10. **Observe post-release:** error metrics, business status distributions, and old API usage frequency; verify actual behavior matches the contract.

```mermaid
flowchart TD
    A[Business purpose confirmed] --> B[Clear action and object names]
    B --> C[Parameter types and invariants]
    C --> D[Result and error types]
    D --> E[Define side effects and idempotency]
    E --> F[Contract and boundary tests]
    F --> G{Old callers or data exist?}
    G -->|Yes| H[Compatibility and migration plan]
    G -->|No| I[Deploy and monitor]
    H --> I
    I --> J[Measure outcomes and refine contract if needed]
```

Reviewers should ask in concrete terms: "Is `requestId` actually used for deduplication on the execution side?", "How is `PENDING_RECONCILIATION` persisted and queried?", "Can `Optional.empty()` happen when the database query fails?", "What unit does `amount` use?". Those questions are more valuable than vague comments like "the signature isn't clean."

## 12. Self-Assessment Scenarios

### Exercise 1 — Two Codes Are Both Strings

The current API is `void move(String from, String to, String id)`. In a warehouse system, `from` and `to` are location codes, and `id` is a package ID. Rename the method and parameters, consider `LocationId` and `PackageId`, then identify invariants to check and tests for accidentally swapping the two locations.

### Exercise 2 — Time and Units

A method `setRetryDelay(long delay)` receives a value in seconds from JSON, yet passes it straight to `Thread.sleep(delay)`. Propose an HTTP contract and a Java signature with `Duration`, the proper unit conversion, and a test with `delay = 2`.

### Exercise 3 — Boolean Missing States

A payment API `boolean charge(PaymentRequest request)` returns `false` when the card is declined **or** when the payment gateway response is lost. List the valid states, choose a result model, describe the idempotency key, and distinguish cases where retrying is permitted.

### Exercise 4 — Good Name, Wrong Implementation

A method `Optional<Order> findOrderById(OrderId id)` catches all `Exception`s and returns `Optional.empty()`. Explain why the contract is still broken despite the seemingly clear name/type; propose a test distinguishing not found from an unavailable database.

### Exercise 5 — Public API Compatibility

A library has `User getUser(String id)` returning `null` when not found. The team wants to change it to `Optional<User> getUser(UserId id)`. Identify compatibility risks, design a transitional API, tests for both contracts, and criteria for removing the old function.

### Exercise 6 — Choosing Type Strength

An internal note-taking app has `renameNote(String noteId, String newTitle)`; a financial app has `transfer(String accountId, long amount)`. Compare the consequences if callers pass wrong arguments, scope of usage, and cost of adding value objects; explain why the two APIs may need different protection levels.

For each scenario, your answer should identify **intent**, **input/output contract**, **side effects**, **compatibility**, and **verification method**.

## 13. Key Takeaways

- **Names** convey the action and target object; do not use query-like names for operations with side effects or overly generic names when callers need to distinguish behaviors.
- **Parameter types** can prevent mixing up identifiers, units, states, and invalid value combinations. Use strong types selectively, where they guard against real risks.
- **Return types** must express the situations callers need to distinguish; `false` and `null` are rarely sufficient to represent business rejections, infrastructure errors, and indeterminate outcomes at the same time.
- **A contract is more than a signature:** validation, invariants, errors, idempotency, side effects, permissions, and commit points must have concrete enforcement and verification.
- **An API is a long-term commitment:** changing names, parameter types, return values, or error meanings can break old callers even when the new implementation looks cleaner.
- **Quality lies in usability for correctness:** a good API helps newcomers know what to pass, what they can receive, what to do next, and which guarantees they can trust without guessing from the implementation.

When designing an API, put yourself in the shoes of someone who cannot read the internal code. If, solely from names, types, documentation, and public tests, that person can use the API properly, handle critical outcomes, and know the limits of the commitments, then the contract contributes significantly to the **reliability, readability, and changeability** of the entire software system.
