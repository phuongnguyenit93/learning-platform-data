# Never Mask Failures with Success-Looking Results

> **Chapter:** Reliability  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understand the attributes that determine whether source code is reliable, understandable, and easy to change.

An application can display no errors at all and still be **unreliable**. For instance, a product search system returns an empty list when the database stops responding; a checkout screen shows "Success" before receiving confirmation from the payment gateway; or a reporting module substitutes `0` for a failed measurement. Users see a plausible-looking result and make decisions based on false information.

In software development, **never masking failures with success-looking results** means preserving the true distinction between:

- **Genuine success:** the system performed the action and has valid evidence.
- **Valid business outcome with no data:** e.g., a search succeeded and no matching products exist.
- **Failure or undetermined state:** the system could not produce a valid result, or lacks enough evidence to assert the operation completed.

This is a core principle of **reliability**. Reliability is not merely about "not crashing"; it also requires the application to report task status truthfully, handle failures explicitly, and avoid misleading users or other components.

After this lesson, learners will be able to spot forms of error masking, design clear success/failure return boundaries, decide when fallback data is permitted, and test failure branches that are often overlooked.

## 1. Why Can a "Nice-Looking" Result Be More Dangerous Than a Clear Error?

Consider an order-list screen. Under normal queries, the database returns `[]` because the customer has no orders yet: a valid result. Yet if the database connection drops and the app also returns `[]`, users will believe **they have no orders**, even though the system never managed to check.

This confusion causes harm in several ways:

1. **Decisions based on wrong data:** customers place duplicate orders, admins approve with missing records, or finance reconciles inaccurately.
2. **Hard-to-detect failures:** dashboards can show a high "success" rate because every error turns into a successful response.
3. **Errors propagate to other systems:** downstream consumers store `0`, empty lists, or "processed" statuses as real data.
4. **Harder recovery:** once the incident is spotted, you can no longer tell which records were legitimately processed and which were falsely marked successful.
5. **Inaccurate testing:** tests that only check "method did not throw an exception" miss semantic bugs.

Compare two responses:

```json
{
  "orders": [],
  "status": "SUCCESS"
}
```

and:

```json
{
  "error": {
    "code": "ORDER_SERVICE_UNAVAILABLE",
    "message": "Unable to load orders right now. Please try again."
  }
}
```

The first response is valid only if the system **queried successfully** and confirmed there are no orders. The second is more honest when the query fails. In an HTTP API, temporary service unavailability typically suits `503`; the JSON body is only part of the error contract, not a replacement for the HTTP status code.

## 2. Distinguishing "None", "Failed", and "Unknown"

| Status | Meaning | Example | Appropriate handling |
| --- | --- | --- | --- |
| **SUCCESS_WITH_DATA** | Completed with valid data | Found three orders | Return the data to the caller |
| **SUCCESS_EMPTY** | Completed, confirmed no data | Query succeeded with no matching orders | Return empty list or "not found" per contract |
| **FAILED** | Failed to complete task per contract | Database rejected the query | Report meaningful error, allow safe retry/recovery |
| **UNKNOWN** | Undetermined whether task completed | Payment command timed out after sending | Query status, reconcile; do not assert success or failure |

Not every API needs to define these exact four codes. This table is a **way of thinking about state**, helping designers avoid conflating situations with different meanings.

In particular, `UNKNOWN` is vital for operations with side effects. A request may have been processed by an external system before the connection dropped. In that case, "did not receive a success response" **does not mean** "nothing happened."

## 3. Common Signs of Masked Failures

### 3.1. Swallowing exceptions and returning default values

```java
List<Order> loadOrders(String customerId) {
    try {
        return repository.findByCustomerId(customerId);
    } catch (Exception ignored) {
        return Collections.emptyList();
    }
}
```

This method equates "no orders" with "unable to query orders." It also catches all `Exception`s, potentially hiding programming bugs the team needs to find and fix.

A similar case:

```java
long calculateRevenueVnd() {
    try {
        return revenueRepository.sumRevenueVnd();
    } catch (RuntimeException ignored) {
        return 0L;
    }
}
```

`0` is a valid financial figure; substituting it for an error skews revenue reports. Logging before returning `0` **does not solve the semantic problem**: callers still receive a success-looking result.

### 3.2. Logging and continuing as if nothing failed

```java
try {
    inventoryReservation.reserve(orderId);
} catch (Exception exception) {
    logger.warn("Reserve failed", exception);
}
orderRepository.markReadyToShip(orderId);
```

If reserving stock is a required precondition for shipping, marking the order "ready to ship" violates the workflow. Logs are diagnostic signals; **logging does not turn a failed operation into a successful one**.

### 3.3. Returning HTTP 200 for technical failures

```json
{
  "success": true,
  "orders": [],
  "warning": "Database timeout"
}
```

The response contradicts itself if the contract promises the complete current list of orders. API consumers may check only `success` or the HTTP code and ignore `warning`. When a dependency is temporarily unavailable, pick an appropriate error status so clients can distinguish it from a valid empty result.

An HTTP API can still return `200` for **partial success** if its contract explicitly declares the result type, which data is missing, and consumers intentionally accept that. Yet it **must never silently label it full success**.

### 3.4. Erasing error traces with an overly broad `catch`

```java
try {
    processPayment(order);
} catch (Exception exception) {
    return true; // Trying to keep the flow "uninterrupted".
}
```

Returning `true` lets subsequent components issue invoices or ship goods while payment remains unverified. Catching an exception is a design decision for error control flow; it is not license to alter the meaning of the outcome.

### 3.5. Substituting cached data without stating its origin

A report might show yesterday's revenue from cache when the live data system fails. Without indicating the data is **stale**, viewers may assume those are today's numbers. Fallbacks are reliable only when permitted by contract, when data origin and freshness are clearly surfaced, and when unacceptable impacts are controlled.

## 4. Java Design Pattern: An Empty List Only Has Meaning When the Query Succeeded

Suppose a service fetches available product codes from a catalog system:

- Query succeeded and no products remain: return an empty list.
- Query succeeded and products exist: return the corresponding list.
- Unable to query due to I/O error: throw `CatalogUnavailableException` and preserve the root cause.

Define the boundary client and error type:

```java
import java.io.IOException;
import java.util.List;

@FunctionalInterface
interface CatalogClient {
    List<String> fetchAvailableSkus() throws IOException;
}

final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The service never swaps errors for data:

```java
import java.io.IOException;
import java.util.List;
import java.util.Objects;

public final class CatalogService {
    private final CatalogClient client;

    public CatalogService(CatalogClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    public List<String> listAvailableSkus() {
        try {
            List<String> skus = client.fetchAvailableSkus();
            if (skus == null) {
                throw new IllegalStateException(
                        "Catalog client violated contract: returned null");
            }
            return skus;
        } catch (IOException cause) {
            throw new CatalogUnavailableException(
                    "Cannot load available products", cause);
        }
    }
}
```

Observable behavior is now meaningful:

| Client returns / throws | What `CatalogService` does | What callers understand |
| --- | --- | --- |
| `List.of("SKU-1")` | Returns a one-element list | Loaded successfully |
| `List.of()` | Returns an empty list | Loaded successfully, no products |
| `IOException` | Throws `CatalogUnavailableException` with original `cause` | Failed to load list |
| `null` despite contract forbidding it | Throws `IllegalStateException` | Client violated contract, needs investigation |

The example uses `List.of(...)`, compatible with Java 9 and later. In real applications, also specify whether the returned list is modifiable and whether other components can mutate it; that is part of the result contract.

**Why not just write `catch (Exception e)`?** In this example, I/O failure is an expected failure at the query boundary. Other errors like `NullPointerException` from programming bugs must not be silently turned into "no products." If a boundary must wrap additional specific error types, follow that component's real contract and preserve cause details.

### 4.1. Handling at the API boundary

Suppose an HTTP endpoint requires "returning the full current list." It can map outcomes as follows:

| Service outcome | Illustrative HTTP response | Meaning to client |
| --- | --- | --- |
| Non-empty list | `200 OK` with data array | Processed successfully |
| Valid empty list | `200 OK` with `[]` | Processed successfully, zero items |
| Catalog service temporarily unavailable | `503 Service Unavailable` with clear error code | Unable to confirm list right now |
| Unexpected error | `500 Internal Server Error` per system policy | Issue requiring attention |

These are design suggestions; exact codes depend on the API contract, deployment environment, and failure type. If returning `503`, include `Retry-After` only when the system has a valid basis for when to retry; do not promise recovery when unknown.

At the HTTP boundary, give users an understandable message while logging technical details for incident response. Never put sensitive details such as tokens, connection strings, payment data, or personal information into public error bodies.

## 5. Testing to Prove Failures Are Not Masked

With JUnit 5, test both successful data and dependency failures:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.util.List;
import org.junit.jupiter.api.Test;

class CatalogServiceTest {
    @Test
    void emptyListMeansSuccessfulEmptyCatalog() {
        CatalogService service = new CatalogService(() -> List.of());

        assertEquals(List.of(), service.listAvailableSkus());
    }

    @Test
    void successfulQueryReturnsProducts() {
        CatalogService service =
                new CatalogService(() -> List.of("SKU-1", "SKU-2"));

        assertEquals(
                List.of("SKU-1", "SKU-2"),
                service.listAvailableSkus());
    }

    @Test
    void ioFailureIsReportedInsteadOfReturningEmptyList() {
        IOException failure = new IOException("connection timed out");
        CatalogService service = new CatalogService(() -> {
            throw failure;
        });

        CatalogUnavailableException actual = assertThrows(
                CatalogUnavailableException.class,
                service::listAvailableSkus);

        assertSame(failure, actual.getCause());
    }

    @Test
    void invalidNullResultIsNotTreatedAsEmptyList() {
        CatalogService service = new CatalogService(() -> null);

        assertThrows(
                IllegalStateException.class,
                service::listAvailableSkus);
    }
}
```

Failure-branch tests confirm **no fake data appears** when the system fails to fetch data. HTTP-layer tests should further verify status codes and response bodies; UI-layer tests should confirm there is an "Unable to load" state distinct from "No products."

You do not need to mock every exception type in one test. Pick the failures expected under the dependency's contract, plus the scenarios with the highest risk of misinterpretation.

## 6. When Is a Fallback Permitted?

A fallback is **how an application continues providing a defined level of service** when the primary path fails. Fallbacks can improve user experience or availability, but only when the substitute result still fits user needs.

| Scenario | Potentially reasonable fallback | Must be communicated clearly |
| --- | --- | --- |
| Product image from CDN fails to load | Show a default placeholder image | Primary image unavailable |
| Content recommendation feed fails | Omit recommendations, still render main page | Recommendations temporarily unavailable |
| Real-time weather data fails | Show latest update if within acceptable age | Measurement timestamp and stale status |
| Balance check to authorize withdrawal | **Never guess balance as `0` or use unguaranteed cache** | Unable to verify; pause risky operation |
| Payment gateway times out after charge request | **Never assume payment failed or succeeded** | Status verifying; needs lookup or reconciliation |

The system should define beforehand:

1. **Minimum service level** the fallback still satisfies reliably.
2. **Usage limits**: how old cached data can be, affected users, or eligible operations.
3. **Distinguishing signals**: `DEGRADED`, `STALE`, or equivalent status instead of `FRESH` / `SUCCESS` when inaccurate.
4. **Observability of the underlying error**: count fallback invocations, reasons, duration, and recovery.
5. **Fallback cutoff conditions**: stop serving data that is too stale or missing mandatory safety attributes.

For example, a cache read result might express:

```json
{
  "state": "STALE",
  "lastUpdatedAt": "2026-10-20T08:30:00Z",
  "products": ["SKU-1", "SKU-2"]
}
```

The timestamp above is sample data. Callers must be designed to understand `STALE` and act accordingly. Returning the same cached data labeled `state: "SUCCESS"` without reporting freshness can mask degradation.

**Not every fallback needs a loud banner for the user.** For a placeholder image, silent fallback may fit the UX contract. Yet for data governing monetary, operational, or safety decisions, uncertainty must be surfaced wherever needed.

## 7. "No Response Received" Differs from "Operation Not Executed"

This is a vital distinction in distributed systems. Consider the flow:

```text
Application sends charge request ---> Payment gateway receives and charges
Application awaits response <--- Connection drops before response returns
```

The application receives a timeout, yet **cannot deduce** the payment gateway did not charge. Dangerous approaches include:

- Returning `true` to treat payment as succeeded without confirmation.
- Returning `false` meaning "not charged," then allowing a brand-new charge request.
- Immediately retrying multiple times without duplicate-side-effect protection.
- Marking the order paid just to keep the workflow moving.

A result model can distinguish:

```java
enum PaymentOutcome {
    CONFIRMED_PAID,
    CONFIRMED_NOT_PAID,
    PENDING_VERIFICATION
}
```

`CONFIRMED_NOT_PAID` should only be used when an authoritative source confirms the transaction was not executed or was declined per contract. If all you have is a timeout, `PENDING_VERIFICATION` is far more accurate.

For safe handling, a real payment flow typically needs a consistent idempotency key, status lookup from the payment gateway or verified webhooks, durable state persistence, and a reconciliation process. Exact details depend on the provider's protocol. **Retries alone cannot resolve an undetermined outcome** when an operation has side effects and lacks safe replay guarantees.

## 8. When Retries and Circuit Breakers Become Part of Reliability

Retries help with certain transient errors, but the retry policy must reflect failure state accurately:

- **Choose the right errors:** do not retry invalid input or permanent rejections as if they were transient network glitches.
- **Bound attempts and duration:** avoid infinite loops; consider backoff and jitter when many clients fail together.
- **Respect caller deadlines:** retrying too long can exhaust the overall request budget.
- **Control side effects:** retry writes only with safety mechanisms like idempotency keys and target service guarantees.
- **Preserve state when recovery fails:** if all attempts fail, return an error or undetermined state per contract; never convert it into a "success" result.

A *circuit breaker* can temporarily stop calls to a consistently failing dependency, curbing overload and reducing wait times. However, while the circuit is open, the service still **has no fresh data** from that dependency. Choosing between returning an error or fallback data must follow each feature's contract; a circuit breaker does not manufacture valid data.

Conceptually:

```mermaid
flowchart TD
    A["Receive request"] --> B{"Read data succeeded?"}
    B -->|Yes| C["Return data per contract"]
    B -->|No| D{"Fallback permitted and still valid?"}
    D -->|Yes| E["Return fallback data with appropriate status"]
    D -->|No| F["Report failure or undetermined"]
    E --> G["Record service degradation"]
    F --> G
```

This diagram shows decision logic at a conceptual level. Real systems may combine bounded retries, circuit breakers, and multiple recovery boundaries before reaching a final outcome.

## 9. Never Mask Errors in Data Layers and Batch Processing

An import job of 1,000 records succeeds on 997 and fails on 3. If it merely returns "Import succeeded," the caller may believe all 1,000 records were processed. Conversely, if it returns a generic error without reporting the 997 saved records, the caller might rerun everything and create duplicate data.

Define a clear contract:

| Processing model | Appropriate response |
| --- | --- |
| **All-or-nothing** using atomic transactions | Full success or full failure, no partial writes inside the transaction scope |
| **Allow partial success** | Return processed count, failed record list, retryability, and identifiers for reconciliation |
| **Asynchronous processing** | Return job ID / accepted status; final outcome comes from job tracking, not yet treated as complete |

Example partial result:

```json
{
  "jobId": "import-42",
  "state": "PARTIAL",
  "processed": 1000,
  "succeeded": 997,
  "failed": 3
}
```

Response structure, including HTTP status codes, must align with the API contract. Crucially, callers must **not equate request acceptance, partial processing, and full completion**.

In batch jobs or message consumers, handle completion marking carefully: acknowledging too early loses work; unconditional retries process duplicates. Idempotency, record trails, and error flows must match the system's delivery semantics.

## 10. Observing Errors Without Breaking the Contract

A system can catch errors properly yet remain hard to operate without adequate signals. To detect reliability degradation, consider:

| Signal | Purpose |
| --- | --- |
| True request success rate | Distinguish contract fulfillment from merely returning HTTP 200 |
| Error rate by dependency and error type | Identify failure sources and blast radius |
| Fallback usage count | Know whether the system is leaning on backup paths |
| Freshness of served data | Detect cached data exceeding acceptable staleness limits |
| Payment requests pending verification | Surface uncertain states needing reconciliation |
| Latency, timeouts, and retry counts | Spot degradation trends before failure rates spike |

When logging, include enough context to trace—operation type, error code, correlation ID, and dependency name. Never log passwords, access tokens, card details, or sensitive data just to "debug easily."

Avoid logging the exact same error at every layer until logs drown in noise; designate responsible boundaries for logging and alerting. Likewise, **never swap failure outcomes for success just to make dashboards look greener**. Success rate is meaningful only when it reflects what users actually received.

## 11. Trade-offs Between Availability and Truthfulness

You do not always need to reject an entire feature just because a secondary component fails. Choose behavior based on data criticality and user commitments:

| Choice | When potentially appropriate | Risk if misused |
| --- | --- | --- |
| **Fail fast**: report errors early | Invalid input, missing safety conditions, essential dependency down | Can lower availability if the fault could recover safely |
| **Fail closed**: block sensitive actions when unverified | Permission checks, balance checks, transaction limits | May temporarily reject valid users |
| **Graceful degradation**: keep partial functionality | Placeholder images, non-essential recommendations, valid cached data | Users mistake degraded output for complete or live data |
| **Controlled retry/recovery** | Transient faults and safely repeatable operations | Adds load, exceeds timeouts, causes duplicate side effects |
| **Report undetermined state** | Sent command with side effects without confirmation | Callers do not know to query/reconcile if API lacks guidance |

What good choices share is **a contract describing actual reality**. A system returning `503` when unable to verify a balance can be far more trustworthy than one returning `200` with an unguaranteed cached balance.

"Failing visibly" also does not mean letting the application crash or leaking technical details. You can show a helpful user message, preserve data integrity, permit safe retries, and supply diagnostics to operations.

## 12. Reviewer Checklist

When code handles exceptions, default values, or fallback paths, check:

1. Could `0`, `false`, `null`, `Optional.empty()`, or an empty list be a **valid business result**? If so, is a technical error being turned into that exact value?
2. Can callers distinguish **not found**, **unreachable**, and **undetermined outcome**?
3. If an exception is caught, does the code genuinely handle it, or merely swallow it and keep going?
4. If a fallback is used, does the contract allow it, and do users know when data is missing or stale if that matters?
5. If a request with side effects times out, is there a risk of duplicate execution on retry?
6. For partial processing, does the system return enough details to resume, retry, or reconcile?
7. Are dependency failure branches and post-failure state tested alongside the happy path?
8. Are logs/metrics/alerts sufficient to spot service degradation without containing sensitive data?

**Warning sign:** a test asserting only "no exception thrown" or "HTTP 200" even when a core dependency failed. Good tests verify the **meaning of the outcome**, not merely the shape of the response.

## 13. Practice Exercise

An admin dashboard displays the count of pending orders. Current code:

```java
int countPendingOrders() {
    try {
        return orderRepository.countPending();
    } catch (Exception exception) {
        return 0;
    }
}
```

Assume `countPending()` returns a non-negative integer when the query succeeds, and can throw an exception if the database is unreachable.

Complete these tasks:

1. Explain why returning `0` in the `catch` branch can cause operators to make wrong decisions.
2. Propose a contract distinguishing "zero pending orders" from "unable to fetch count." You may pick a clear exception or a status-carrying result type; justify your choice.
3. Rewrite the method so a valid business result is never used in place of a query error.
4. Describe UI messages for both cases: **true count of 0** and **service unavailable**.
5. Write or outline test cases: success with `0`, success with `12`, and dependency throwing an exception. Verify the exact value **or** error type, not just that "the method finished."
6. Suppose the dashboard has a 10-minute-old cache: specify when displaying the cache is permitted, what label must be shown, and which metric signals fallback usage.

**Extension:** If the code above were not an order count but a balance check before debiting money, how would you change the fallback policy? Reason from the consequences of authorizing transactions on unverified data.

## Key Takeaways

Reliability requires the system to **report only what it actually knows**. An empty result, `0`, HTTP 200, or "Completed" only counts as success when the corresponding work truly satisfied the contract. When failing, report clear errors, bound side effects, provide appropriate recovery and observability. When the outcome is unknown, represent the undetermined state so it can be verified and reconciled; never fabricate success by hiding the truth.
