# Input Errors, Business Errors, and Infrastructure Errors

A reliable system is not one that never encounters errors. What matters is that the system **identifies the true cause, responds appropriately for each case, and protects a consistent state** when execution does not proceed as expected.

In the **CODE_QUALITY_FUNDAMENTALS** module, we learn the properties that determine whether source code is reliable, understandable, and easy to change. Under the **Reliability** topic, distinguishing between **input errors**, **business errors**, and **infrastructure errors** helps developers design appropriate validation, handling, testing, monitoring, and recovery. If every issue is lumped into a single "an error occurred" group, the system easily returns misleading answers, retries pointlessly, or hides real incidents.

## 1. How Do the Three Error Groups Differ?

Suppose a customer requests to buy 3 items. Three unsuccessful scenarios have different meanings:

1. The request is missing the product code or sends a quantity of -3.
2. The request is valid, but the warehouse currently has only 2 items in stock.
3. The request is valid, yet the inventory service fails to respond within the deadline.

All three prevent the purchase from completing, but **what needs to happen next** is different.

| Error group | Nature | Examples | Typically appropriate handling |
| --- | --- | --- | --- |
| **Input/validation error** | The request fails to satisfy the data contract: missing required fields, wrong format, invalid values. | Quantity equals 0, blank product code, malformed date. | Reject early, specify the fields to fix; usually do not retry the same request as-is. |
| **Business rule violation/conflict** | The data has valid shape, but the operation is disallowed under the current state or policy. | Out of stock, canceled order, purchase limit exceeded, expired promotion. | Explain the violated condition, preserve business invariants, and guide the next action. |
| **Infrastructure/dependency failure** | Technical components cannot reliably process or confirm the result. | Inventory service timeout, database connection lost, queue unavailable. | Limit blast radius, record the incident, recover or retry under control if safe. |

Classification is based on the **meaning and cause of the failure**, not solely on which Java class threw the exception. The same method can validate input, enforce business rules, and call external dependencies.

### Boundaries May Depend on the Contract

A value of "quantity greater than 10" can be an **input error** if the API contract defines the valid range as 1 to 10. It can also be a **business rejection** if the quantity is valid data, but current policy allows at most 10 items per order. The contract must define this clearly and keep behavior consistent.

A useful guiding question is: **"What needs to change for the request to succeed?"**

- **The sender fixes the request content:** usually an input error.
- **The business state or policy changes:** usually a business error.
- **The system or dependency recovers:** usually an infrastructure error.

This is a practical heuristic, not a substitute for checking requirements and evidence. A real incident can involve multiple causes.

## 2. Misclassification Can Make the System Less Reliable

| Misclassification | Consequence |
| --- | --- |
| Treating **out of stock** as a **server error** | Generates false operational alerts; users may mistakenly think retrying immediately will clear the error. |
| Treating **unresponsive DB** as **out of stock** | Returns unfounded business information and hides technical incidents. |
| Treating **invalid input** as a transient error | Retries requests that can never succeed, increasing load on the system. |
| Treating **timeout** as proof that the operation did not happen | Can create duplicate orders or double-charge when retrying an operation with side effects. |
| Returning **stack traces or connection details** to users | Can expose internal details and sensitive data. |

Reliability is not only about returning the right result on the success path. The system must also **reject properly when a request cannot be executed**, **not turn technical failures into business conclusions**, and **not corrupt state when errors occur**.

## 3. Input Errors: Validating the Contract at Trust Boundaries

Input can arrive via HTTP APIs, message queues, files, background jobs, or internal services. You should not assume input is valid just because it comes from a UI built by your own team.

Common errors:

- **Missing required fields:** null product code, blank user ID.
- **Wrong type or syntax:** string "abc" in a numeric field; malformed JSON; unparseable date.
- **Out of range:** negative quantity; string exceeding length limits; unsupported enum value.
- **Invalid correlation between fields:** end date before start date, even though both individual dates are validly formatted.
- **Resource limits exceeded:** payload too large, list longer than allowed by the contract.

Java example:

~~~java
static void validate(String productCode, int quantity) {
    if (productCode == null || productCode.isBlank()) {
        throw new IllegalArgumentException("Product code is required");
    }
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }
}
~~~

Keep three things in mind:

1. **Validate early enough** to reject invalid requests before calling the database or external services when unnecessary.
2. **Protect invariants at the appropriate layer** when the same logic can be called from multiple entry points. Frontend validation does not replace server-side validation.
3. **Do not silently alter input** in a way that changes its meaning. For example, converting quantity -2 to 2 using absolute value can turn a data entry mistake into an unintended transaction.

At the HTTP boundary, JSON parsing errors may be handled by the framework before reaching the service. Inside Java, validation annotations or explicit logic can be used. Implementations vary, but contracts and responses must be clear.

## 4. Business Errors: Valid Input, Rejected Action

Business rules answer the question: **"In the current state, is this action permitted?"**

Examples:

- Only paid orders can be refunded; unpaid orders must be rejected.
- Purchase quantity is a positive integer, yet exceeds available stock.
- A promo code is validly formatted, yet has expired.
- A customer may purchase at most 10 items per order.
- A canceled order cannot be shipped further.

Many outcomes such as "out of stock" are **a normal part of product operation**. You should not trigger urgent operational alerts every time someone selects a quantity exceeding available stock.

What matters is maintaining **business invariants**. For example, "stock must not be negative" and "an order has only one valid final state." If two concurrent requests check a product with only 1 unit remaining, both may read that it is in stock. Therefore, an `if` check based on previously read data is **not enough to keep stock accurate**. When actually reserving or deducting stock, you must protect it with an atomic update, a transaction, or an appropriate synchronization mechanism.

For expected rejections, you can represent them with an enum, a typed result (`Result`), or a business exception. Whichever option you choose, make it clear so callers do not confuse it with technical errors.

## 5. Infrastructure Errors: Unable to Execute or Confirm the Result

Infrastructure errors stem from the availability or functioning of the database, network, filesystem, external services, memory, queues, DNS, or deployment infrastructure.

Suppose a valid request to buy 3 items hits a timeout on the inventory service. The system **has no evidence** whether the warehouse only has 2 left or has 10. If it defaults to returning "out of stock," the system is drawing a business conclusion not backed by reliable data.

### Timeout Does Not Mean the Operation Did Not Happen

For read-only operations, a timeout usually means a reliable result was not received. For operations **with side effects** such as creating an order, deducting stock, or submitting a payment, a timeout can occur after the receiver succeeded, before the response reached the caller.

After a timeout, the state could be:

- The operation was not executed.
- The operation completed, but the response was lost.
- The operation is still in progress, or its final state is not yet confirmed.

Therefore, do not retry an order creation or money transfer command by default simply because the caller did not receive a response. You may need **idempotency keys**, unique identifier constraints, status-check APIs, or transaction reconciliation before retrying.

### Measures for Handling Technical Errors

| Measure | Purpose | Notes |
| --- | --- | --- |
| **Timeout/deadline** | Limit wait time to avoid hanging resources. | Match the end-to-end time budget and user expectations. |
| **Bounded retry** | Recover from transient faults such as brief connection drops. | Retry only when safe; enforce max attempts, backoff, and jitter. |
| **Circuit breaker** | Reduce requests to a consistently failing dependency. | Requires recovery rules and state monitoring. |
| **Bulkhead/concurrency limit** | Prevent a slow dependency from exhausting shared resources. | Tune to actual load and resource capacity. |
| **Fallback** | Provide an alternative when appropriate. | Do not use stale data if it could invalidate monetary or access-control decisions. |
| **Logging, metrics, tracing** | Identify error source, frequency, and impact scope. | Protect sensitive data; attach correlation/request IDs. |

An overloaded service can be pushed into deeper overload by aggressive retries. Recovery measures must be based on the **nature of the operation** and the **error type**, not a rule of "always retry three times on any error."

## 6. Java Example: Separating Input, Business, and Dependency Errors

Consider a **purchase eligibility check service** with these rules:

- Product code must not be null or blank; quantity must be positive.
- Policy allows purchasing at most 10 items per request.
- The product must be saleable and observed available stock must be at least the requested quantity.
- If the inventory system cannot return reliable information, report a dependency failure; **do not conclude it is out of stock**.

Java 17 example:

~~~java
public final class StockCheckService {
    public record StockInfo(boolean saleable, int availableQuantity) {}

    public interface InventoryGateway {
        // null means product not found.
        // Technical failures must be thrown as InventoryUnavailableException.
        StockInfo loadStock(String productCode);
    }

    public static final class InvalidInputException extends RuntimeException {
        public InvalidInputException(String message) {
            super(message);
        }
    }

    public static final class BusinessRejectedException extends RuntimeException {
        public BusinessRejectedException(String message) {
            super(message);
        }
    }

    public static final class InventoryUnavailableException extends RuntimeException {
        public InventoryUnavailableException(String message) {
            super(message);
        }
    }

    public static final class DependencyFailureException extends RuntimeException {
        public DependencyFailureException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private final InventoryGateway inventory;

    public StockCheckService(InventoryGateway inventory) {
        this.inventory = java.util.Objects.requireNonNull(inventory);
    }

    public void check(String productCode, int quantity) {
        if (productCode == null || productCode.isBlank() || quantity <= 0) {
            throw new InvalidInputException(
                    "Product code required; quantity must be positive");
        }

        if (quantity > 10) {
            throw new BusinessRejectedException(
                    "Maximum quantity per order is 10");
        }

        StockInfo stock;
        try {
            stock = inventory.loadStock(productCode);
        } catch (InventoryUnavailableException cause) {
            throw new DependencyFailureException(
                    "Inventory service unavailable", cause);
        }

        if (stock == null || !stock.saleable()) {
            throw new BusinessRejectedException(
                    "Product is not available for sale");
        }

        if (stock.availableQuantity() < quantity) {
            throw new BusinessRejectedException("Insufficient stock");
        }
    }
}
~~~

Execution paths table:

| Scenario | Result | Meaning |
| --- | --- | --- |
| Blank code or quantity = 0 | InvalidInputException | Sender needs to fix the request. |
| Quantity = 11 | BusinessRejectedException | Policy violation. |
| 2 in stock, 3 requested | BusinessRejectedException | Stock cannot satisfy request, based on current data. |
| Gateway timeout, throws InventoryUnavailableException | DependencyFailureException (preserves cause) | Unable to confirm stock; technical incident. |
| 5 in stock, 3 requested | Returns normally | Eligibility check succeeded. |

**Limitations of the example:** This is only a point-in-time information check, **not a stock reservation operation**. When updating inventory, you must ensure atomicity, concurrency handling, and recovery for failed steps. In addition, the gateway must clearly distinguish "product not found" from "unable to read data"; returning `null` here is solely to keep the example concise.

### A Very Easy Design Mistake to Make

~~~java
// WRONG: hiding technical failures behind a business outcome.
boolean canBuy(String productCode, int quantity) {
    try {
        var stock = inventory.loadStock(productCode);
        return stock != null
                && stock.saleable()
                && stock.availableQuantity() >= quantity;
    } catch (RuntimeException ignored) {
        return false;
    }
}
~~~

A `false` return value could mean **out of stock**, **product not for sale**, or **inventory service down**. Callers do not know whether to fix the request, notify out of stock, or report a temporary outage. Catching `RuntimeException` can also mask unexpected programming bugs.

If a fallback is used, the meaning of fallback data must be made explicit. For example, displaying "stock status currently unavailable" can be much more appropriate than silently displaying "out of stock."

## 7. Designing Consistent API Responses

The HTTP/API layer translates internal results into an external contract. Common status code choices:

| Scenario | Reference HTTP status | Required response content |
| --- | --- | --- |
| Missing field, wrong type, out-of-range value | **400 Bad Request** | Fields and constraints to fix. |
| Syntactically valid data that cannot be processed per rules | **422 Unprocessable Content** | Error code and business reason. |
| Conflict with current state, e.g., reserving when out of stock | **409 Conflict** | Explanation of conflict and next step. |
| Resource not found by identifier | **404 Not Found** | Description per API contract. |
| Service temporarily unavailable | **503 Service Unavailable** | Temporary notice, request ID; `Retry-After` if warranted. |
| Gateway/proxy timed out waiting for upstream | **504 Gateway Timeout** | Timeout details suited to the HTTP role. |
| Programming bug or unhandled error | **500 Internal Server Error** | Generic message; details only in internal logs. |

This table is a **design recommendation**, not a mandatory one-to-one mapping. A stock-check API might return HTTP 200 with an out-of-stock result; an order-creation API might use 409. What matters is behavior that is consistent, documented, and clear enough for callers.

Example external error JSON:

~~~json
{
  "code": "INVENTORY_UNAVAILABLE",
  "message": "Unable to check stock right now. Please try again later.",
  "requestId": "req-8f1a"
}
~~~

The `code` field is a stable machine-readable code, `message` is a human-friendly message, and `requestId` aids log correlation. Never return stack traces, SQL statements, connection details, or personal data in public error responses.

Authentication/authorization errors carry distinct security requirements: commonly 401 when not validly authenticated and 403 when authenticated without sufficient permissions. Do not merge them into a generic input error and accidentally leak sensitive details.

## 8. Testing Failure Behavior Properly

A good test suite must verify the **exact error type**, **no unintended side effects**, and **preservation of technical cause** for investigation.

JUnit 5 example for `StockCheckService`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class StockCheckServiceTest {
    @Test
    void invalidInputStopsBeforeCallingInventory() {
        AtomicInteger calls = new AtomicInteger();
        StockCheckService.InventoryGateway gateway = code -> {
            calls.incrementAndGet();
            return new StockCheckService.StockInfo(true, 5);
        };

        StockCheckService service = new StockCheckService(gateway);

        assertThrows(StockCheckService.InvalidInputException.class,
                () -> service.check("", 2));
        assertEquals(0, calls.get());
    }

    @Test
    void insufficientStockIsBusinessRejection() {
        StockCheckService service = new StockCheckService(
                code -> new StockCheckService.StockInfo(true, 2));

        assertThrows(StockCheckService.BusinessRejectedException.class,
                () -> service.check("SKU-1", 3));
    }

    @Test
    void infrastructureFailureKeepsItsCause() {
        StockCheckService service = new StockCheckService(code -> {
            throw new StockCheckService.InventoryUnavailableException("timeout");
        });

        var failure = assertThrows(
                StockCheckService.DependencyFailureException.class,
                () -> service.check("SKU-1", 3));

        assertInstanceOf(
                StockCheckService.InventoryUnavailableException.class,
                failure.getCause());
    }

    @Test
    void availableStockAllowsCheckToComplete() {
        StockCheckService service = new StockCheckService(
                code -> new StockCheckService.StockInfo(true, 5));

        assertDoesNotThrow(() -> service.check("SKU-1", 3));
    }
}
~~~

These four cases **illustrate** the outcome groups. You should add boundary values, null codes, quantities over 10, unsaleable products, non-existent products, and other dependency failures per the contract.

If the system performs **write** operations, integration tests are needed for scenarios such as: two concurrent requests, timeout after the receiver already wrote, retries with the same idempotency key, mid-transaction failure, and recovery mechanisms. Mocks that merely throw exceptions are not enough to prove these properties.

## 9. Logging and Monitoring by True Cause

When observing a system, you must distinguish client, business, and infrastructure errors so the operations team reacts accurately.

| Signal | Purpose |
| --- | --- |
| Input error rate by endpoint/field | Detect clients violating the contract or hard-to-use APIs. |
| Business rejection count by reason | Understand out-of-stock rates, transaction limits, and promotions. |
| Dependency timeouts, connection errors, latency, and error rates | Identify infrastructure incidents and blast radius. |
| Unexpected exceptions, 5xx errors, and invariant violations | Investigate software bugs or abnormal component interactions. |

Structured log example:

~~~text
level=ERROR
event=inventory_lookup_failed
requestId=req-8f1a
dependency=inventory
errorType=TIMEOUT
attempt=1
elapsedMs=1200
~~~

Do not arbitrarily log payment data or personal data. A routine input error may be worth counting in metrics without triggering urgent alerts; an infrastructure error must remain visible even when a fallback prevents users from feeling the impact yet.

When retries are used, record **total attempts** and the **final outcome**, avoiding counting each failed attempt as a separate failed user request.

## 10. Workflow for Handling Unsuccessful Operations

1. **Check the contract:** What input is valid? Which rules must hold? Which dependencies must work?
2. **Gather evidence:** Inspect input data, relevant state, exception cause, request ID, logs, and metrics.
3. **Classify:** Does the sender need to fix the request, did a business rule reject it, or was the system unable to produce a reliable result?
4. **Preserve invariants:** Do not write partial data; do not create duplicate side effects; do not automatically allow critical actions when verification data is missing.
5. **Respond appropriately:** Clear validation errors, specific business reasons, or traceable dependency failure messages.
6. **Recover conditionally:** Bound timeouts; retry only when safe; keep transaction trails; provide reconciliation when outcomes are uncertain.
7. **Verify again:** Deliberately exercise error cases and confirm the system preserves valid state after failure.

Especially for transactions with side effects, always ask: **"If the response is lost after the receiver succeeded, how do we know whether to execute again?"**. If you do not yet have an answer, retrying may not be safe.

## 11. Self-Practice Scenarios

**Scenario A.** The client sends quantity 0, and the service returns "Service temporarily unavailable".

**Analysis:** This is invalid input. The response should specify that quantity must be positive, rather than blaming infrastructure.

**Scenario B.** The client requests 3 items. The inventory service reliably reports only 1 left.

**Analysis:** This is a rejection based on business state. You can guide the user to lower the quantity or choose another product.

**Scenario C.** The client requests 3 items. The inventory service times out, and the service returns "Out of stock".

**Analysis:** An unfounded conclusion. You should report an undetermined status due to a dependency failure and keep the technical signal separate.

**Scenario D.** The order-creation API times out. The caller resends with a new identifier, and the system creates two orders.

**Analysis:** A timeout does not prove the first operation did not happen. You need idempotency design, a transaction identifier, and a state check before processing repeats.

**Scenario E.** When the DB fails, a method deciding whether a transaction is allowed catches the exception and returns `true` for a "smoother experience".

**Analysis:** Defaulting to allow without sufficient evidence can violate business limits. You must define a safe policy when data is unavailable—usually temporarily rejecting or reporting inability to verify.

---

**Key takeaways:** For **input errors**, help the sender fix the request. For **business errors**, reject according to rules and protect valid state. For **infrastructure errors**, do not infer unknown data into certain conclusions; observe, limit impact, and recover under control. Distinguishing these three error groups makes code more reliable, testable, and adaptable.
