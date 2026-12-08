# Reliability Under Errors or Abnormal Conditions

## 1. Why Is This an Important Dimension of Source Code Quality?

A program that runs properly with ideal data is not necessarily reliable in real life. Users can enter invalid formats, an external service can respond slowly, two requests can arrive simultaneously, or a process can crash after completing part of an operation. **Reliability** expresses a system's ability to continue meeting its defined commitments under expected operating conditions, including how the system behaves when errors occur.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is **to understand the attributes that determine whether source code is reliable, understandable, and easy to change**. Reliability connects directly to that goal: reliable source code has clear error-handling rules, protects data correctness, provides signals to detect incidents, and helps others make changes without accidentally breaking edge cases.

For example, when a user makes a payment and the connection drops after sending the request, a reliable system cannot automatically conclude "no money was charged." The payment gateway may already have processed the transaction. The system must record an **indeterminate** state, verify the outcome, and prevent duplicate charges.

After this lesson, learners can:

- Distinguish internal faults, observable failures, reliability, fault tolerance, and resilience.
- Identify common abnormal conditions across inputs, state, network dependencies, and concurrency.
- Design consistent error handling: detection, blast-radius containment, data preservation, reporting, and recovery.
- Read Java examples to evaluate data constraints, exceptions, and indeterminate outcomes.
- Choose test cases intentionally rather than only testing the happy path.

## 2. Understanding "Reliable" Correctly

A reliable system **does not mean errors never occur**. What matters is that the system performs its committed behavior, and when it cannot, it fails in a defined, detectable, and controlled manner.

A useful perspective:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Fault — root cause of an error** | A defect or condition capable of causing deviation | Unstable network; developer overlooks the quantity-equals-0 case |
| **Error — incorrect internal state** | Internal state diverges from the valid condition | Two requests both read a seat as available and both prepare to confirm |
| **Failure — observable failure** | System fails to meet its commitment at the usage boundary | Two guests both receive confirmation for the same seat |
| **Robustness — resilience against abnormal inputs** | Prevents invalid data from causing uncontrolled behavior | Rejects negative quantities and returns a valid error message |
| **Fault tolerance** | Continues providing defined functionality when a component fails | One service node fails while another keeps serving |
| **Resilience** | Absorbs impact, recovers, and adapts after an incident | A queue stores requests for reprocessing when a partner system recovers |

These concepts are related but not identical. **Availability** describes how ready a service is for use; **reliability** is broader in whether the service delivers **the right result according to its commitment**. An API that always returns HTTP `200` while recording the wrong monetary amount is available in terms of response, yet unreliable in terms of business correctness.

A controlled rejection can be the **correct result**. For example, rejecting an order with a negative quantity or displaying "service temporarily unavailable, please try again" is not necessarily a quality defect; silently accepting the order and writing corrupted data is the serious problem.

### Behavioral Commitments Must Be Expressed Concretely

You cannot evaluate reliability by simply saying "the system must be stable." State verifiable conditions:

> For a valid booking request, the system only confirms when the seat is successfully reserved; one seat cannot be confirmed simultaneously for two guests; if the outcome cannot be determined, the system must not definitively report that the booking succeeded.

The commitment covers **inputs**, **valid outcomes**, **data invariants**, and **failure behavior**. This is the foundation for writing code and tests.

## 3. Abnormal Situations to Anticipate

| Category | Situation | Risk if unhandled | Behavior to design |
| --- | --- | --- | --- |
| Input | `null`, empty string, bad format, negative number | Uncontrolled exceptions or corrupted data | Validate at boundaries, return understandable errors |
| Boundary values | Oversized numbers, integer overflow, empty list | Wrong calculations, data loss | Define value domains; use appropriate data types and arithmetic |
| Business state | Canceling a delivered order, paying a refunded order | Invalid state transitions | Check rules and invariants before mutating state |
| External dependencies | Timeout, network drop, HTTP `503` | Hanging requests or unknown outcome | Set timeouts; classify errors; reconcile when outcome is unknown |
| Concurrency | Two requests booking the same seat | Overwrites, double-selling | Use data constraints and proper transactions/synchronization |
| Resources | Disk full, connection pool exhausted, limited memory | Cascading service outages | Bound resources, monitor, reject gracefully under load |
| Operations | Process crashes mid-operation | Partial updates, lost events | Transactions, durable storage, recovery, and reconciliation |

Not every situation requires the same mechanism. Input-format errors should be caught early; network failures need timeout and retry policies; concurrency conflicts require constraints at the storage layer. A generic `try/catch` block does not solve all three.

## 4. Principles for Designing Reliable Source Code

### 4.1. Validate Data at Boundaries, Protect Invariants at the Core

A **boundary** is where the system receives data from an external source: HTTP requests, files, message queues, databases, other services. Data here must be treated as untrusted until validated. An **invariant** is a condition that must always hold in the business model, regardless of which interface the data arrives through.

For example, `quantity > 0` is a validity condition; `order.total >= 0` is an invariant that must be maintained throughout. Validating at the API helps return friendly errors, but API-only validation is insufficient if a batch job or message consumer can also invoke the same business logic.

In Java, use data types that express the intended meaning: `BigDecimal` for decimal money amounts, `enum` for finite state sets, and `java.time` types for dates and times. Do not rely on `double` for monetary calculations requiring decimal precision. Currency units, rounding modes, and business limits still need to be specified explicitly.

### 4.2. Distinguish Expected Failures from Programming Bugs

- **Expected business conditions:** out of stock, card declined, invalid input parameters. Represent these with meaningful result types or exceptions so the caller can decide the right response.
- **Transient infrastructure failures:** timeouts, overload, connection refused. Enforce wait limits and choose a recovery strategy.
- **Programming bugs or invariant violations:** reaching an impossible state, wrong assumptions, unexpected `NullPointerException`. Fix the root cause and make the error observable; do not silently turn it into a success result.

Avoid `catch (Exception e) { return defaultValue; }` when `defaultValue` misleads the user into thinking the operation succeeded. Also avoid catching an exception just to log and rethrow it without adding context; that creates duplicate logs. Catch at the exact scope capable of **handling** or **translating the semantics** of the error.

### 4.3. Do Not Lose Meaning When the Outcome Is Unclear

For network operations, **a timeout does not prove the operation failed on the receiving side**. The response may have been lost after the request was already executed. Therefore, distinguish three states:

1. **Confirmed success:** there is evidence the transaction completed.
2. **Confirmed failure:** a meaningful rejection result was received.
3. **Indeterminate:** insufficient information to conclude; requires checking, reconciliation, or safe reprocessing.

This principle is especially critical for money transfers, ticket bookings, order creation, and notifications with real-world impact.

### 4.4. Retries Must Be Conditional and Bounded

Retries are only helpful when the failure is likely transient and repeating the operation is safe. A sensible policy typically includes **per-call timeout**, **maximum retry attempts**, **increasing backoff intervals**, and **jitter** (random offset to prevent many clients from retrying in lockstep).

Never retry indefinitely; never retry authentication errors or invalid data. For operations with side effects, use an **idempotency key** or receiver-side deduplication so the same logical request does not create two transactions. Attaching an identifier on the client alone is not enough: the processing side must store and enforce the deduplication rules properly. Under overload, uncontrolled retries make incidents worse.

### 4.5. Data Must Be Consistent Before and After Failures

If an operation consists of multiple related steps, identify which steps must occur **atomically**: either all complete, or the system retains a clear state to resume or roll back. In a relational database, transactions and unique constraints protect local invariants; checking in Java code before writing does not stop two threads from passing the check together.

When an operation spans multiple services, a local transaction does not cover the entire system. You may need a **transactional outbox**, saga/compensation, durable queues, or periodic reconciliation, depending on criticality. Do not assume "event emitted" equals "consumer processed successfully."

### 4.6. Contain Blast Radius and Support Recovery

Limit concurrent requests, use circuit breakers when a dependency fails continuously, enforce bounded queues, and provide degraded modes where appropriate. For instance, a catalog page can temporarily show cached data with a staleness notice; however, account balances or payment outcomes should never be guessed from stale data.

A good fallback plan must state clearly **which data may be stale**, **which features can be paused**, **when to recover**, and **what must never be wrong**.

## 5. Java Example: Protecting the Order-Total Calculation Contract

The following code takes a list of line items, rejects invalid data, and returns the total only when it can be computed correctly. Using `BigDecimal` avoids decimal representation errors common with `double`.

```java
import java.math.BigDecimal;
import java.util.List;

public final class OrderTotals {
    private OrderTotals() {}

    public record Line(BigDecimal unitPrice, int quantity) {}

    public static BigDecimal calculate(List<Line> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Đơn hàng phải có ít nhất một dòng");
        }

        BigDecimal total = BigDecimal.ZERO;
        for (Line line : lines) {
            if (line == null || line.unitPrice() == null
                    || line.unitPrice().signum() < 0 || line.quantity() <= 0) {
                throw new IllegalArgumentException("Dòng hàng không hợp lệ");
            }

            BigDecimal subtotal = line.unitPrice()
                    .multiply(BigDecimal.valueOf(line.quantity()));
            total = total.add(subtotal);
        }
        return total;
    }
}
```

The design decisions in this example are meaningful:

- Do not silently skip invalid line items because doing so can return an understated total that still looks valid.
- Reject non-positive quantities directly in domain logic; do not rely on whether the UI already validated them.
- Use understandable exception messages and allow the API layer to translate them into appropriate input-error responses.
- Do not catch the exception and return `BigDecimal.ZERO` because 0 could be interpreted as a free order.

This example intentionally focuses on input validation. In a production system, rules for currency, maximum prices, taxes, discounts, rounding, and authorization to use submitted prices must be added; never assume client-supplied prices are trustworthy.

### Some Tests with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTotalsTest {
    @Test
    void calculatesValidOrder() {
        BigDecimal total = OrderTotals.calculate(List.of(
                new OrderTotals.Line(new BigDecimal("125.00"), 2)));
        assertEquals(new BigDecimal("250.00"), total);
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(IllegalArgumentException.class, () ->
                OrderTotals.calculate(List.of(
                        new OrderTotals.Line(BigDecimal.TEN, 0))));
    }

    @Test
    void rejectsMissingLines() {
        assertThrows(IllegalArgumentException.class, () ->
                OrderTotals.calculate(null));
    }
}
```

These tests verify both the valid path and intentional failure behavior. However, unit tests do not replace tests for data races, databases, or network dependency failures.

## 6. Business Example: Timeout During Payment

Consider a payment flow. This is a **dangerous** way to handle it:

```java
try {
    gateway.charge(paymentRequest);
    return "PAID";
} catch (Exception e) {
    return "FAILED"; // Timeout does not prove the receiver did not charge
}
```

If the payment gateway already charged the account but the response was lost, the system returns `FAILED` and the user may retry, resulting in a double charge.

A more appropriate outcome model is:

```java
enum PaymentOutcome {
    PAID,
    DECLINED,
    PENDING_RECONCILIATION
}

// Illustrative code: gateway, request, and exception are types belonging to the payment system.
PaymentOutcome charge(PaymentRequest request) {
    try {
        // Gateway must support idempotency keys and genuinely deduplicate requests.
        gateway.charge(request, request.orderId().toString());
        return PaymentOutcome.PAID;
    } catch (PaymentDeclinedException e) {
        return PaymentOutcome.DECLINED;
    } catch (GatewayTimeoutException e) {
        return PaymentOutcome.PENDING_RECONCILIATION;
    }
}
```

`PENDING_RECONCILIATION` does **not** automatically guarantee safety. This state must be persisted durably; another process must query or reconcile by transaction ID; and every resubmission must preserve the exact same idempotency key. Persisting the state and emitting reconciliation events must also be designed so nothing is lost if the process crashes midway.

The decision flow can be illustrated as follows:

```mermaid
flowchart TD
    A[Receive valid payment request] --> B[Send with idempotency key]
    B --> C{Definitive response?}
    C -->|Success| D[Save paid status]
    C -->|Declined| E[Save declined status]
    C -->|Timeout or connection lost| F[Save pending reconciliation status]
    F --> G[Query outcome by transaction ID]
    G --> H{Reconciliation result}
    H -->|Success| D
    H -->|Declined| E
    H -->|Unclear| I[Continue bounded reconciliation and alert]
```

In practice, the "save status" arrows can also fail; therefore, transactions, safe retry rules, and crash-recovery reprocessing are required. The diagram shows the business decision logic, not a replacement for detailed transaction design.

## 7. Evaluating Reliability Through Observation and Testing

### 7.1. Testing Failure Behavior

A valuable test suite must cover both **what the system must do** and **what the system must never do**:

| Test case | Expectation |
| --- | --- |
| Order with zero or negative quantity | Reject input; do not persist an invalid order |
| Missing required field | Return a valid error; do not leak an unhandled exception to the user |
| Two concurrent seat booking requests | At most one request is confirmed for the same seat |
| Payment gateway times out after processing | Do not conclude failure; reconcile, do not double-charge |
| Partner service returns sustained `503` | Bounded timeout and retries; system does not cause a retry storm |
| Process crashes after DB write but before emitting event | Mechanism exists to replay event without duplicate side effects |
| Service recovers after crash | Pending requests are processed or report clear status |
| Logs contain payment errors | Include correlation ID for tracing, without logging card info or sensitive data |

Beyond unit tests, you may need **integration tests** with databases and mocked dependencies, **concurrency tests** for contention, **fault injection** to simulate timeouts/disconnects, and recovery tests after process termination. Tests must assert final invariants, not merely assert that an exception was thrown.

### 7.2. Operational Incident Observability

Designing error handling is not enough if you do not know how often errors occur. Produce appropriate logs, metrics, and traces:

- **Contextual logs:** operation type, correlation ID (`correlationId`), failing step, status; avoid logging passwords, tokens, card numbers, or unnecessary private data.
- **Metrics:** business-valid success rate, errors by cause, response latency, timeout rate, requests awaiting reconciliation, retry count.
- **Tracing:** follow a request across multiple services to pinpoint the slow or failing component.
- **Alerts:** tie alert thresholds to user impact and operations risking correctness loss, avoiding noisy non-actionable alert floods.

You can define **SLIs** (reliability indicators) and **SLOs** (objectives) based on actual behavior: for example, "percentage of payment requests processed accurately, or returning accurate pending-reconciliation status, within the published time limit." When calculating percentages, define the denominator, time window, and what counts as success; valid payment-declined responses should not automatically be counted as system errors.

## 8. Trade-offs to Weigh

| Decision | Benefit | Risk / limitation |
| --- | --- | --- |
| Validate early and reject invalid data | Keeps data clean, gives clear feedback | Overly strict rules may reject valid data if the contract is unclear |
| Short timeouts | Frees resources, responds fast | Can increase indeterminate results when the receiver is still processing |
| Controlled retries | Overcomes transient network errors | Can cause overload or duplicate side effects without idempotency |
| Caching or degraded mode | Keeps partial service running | Stale data may be unsuitable for high-accuracy business flows |
| Fail fast on invariant violation | Detects severe bugs early | Needs isolation boundaries so one error does not crash the whole system |
| Add reconciliation, outbox, transaction constraints | Protects correctness under partial failures | Increases operational complexity and build cost |

No single mechanism fits every feature. For example, displaying product recommendations can tolerate stale cached data briefly; payment and inventory deduction typically demand stricter guarantees. Start from the **consequences of being wrong**, then select the corresponding technical complexity.

## 9. Self-Check Questions When Reading or Modifying Source Code

1. What counts as success, valid rejection, transient error, and indeterminate outcome?
2. Are there boundary inputs or states that cause the code to return seemingly valid but actually wrong data?
3. Which invariants must always hold, even when two requests run concurrently or the process stops abruptly?
4. Does any `catch` block swallow errors, turn an error into success, or lose context needed for handling?
5. Are retries bounded, restricted to suitable cases, and guaranteed not to produce duplicate side effects?
6. When a dependency is slow or down, which resources are held and what state does the user see?
7. After an incident, what durable data does the system rely on to recover and reconcile?
8. Do tests actively inject failures, concurrent conflicts, and mid-operation crashes to verify final outcomes?
9. Do operators have enough information to notice incidents, assess impact, and act without exposing sensitive data?

**Key Takeaway:** Code reliability shows up in keeping commitments both when everything goes smoothly **and** when abnormal conditions appear. High-quality code states invariants explicitly, classifies errors accurately, never reports success without basis, never corrupts data on retries, and supports testing and recovery when incidents happen.
