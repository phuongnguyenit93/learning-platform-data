# Designing Actionable Error Messages

A reliable system is not one that **never encounters errors**. Networks can drop, user input can be invalid, warehouse inventory can run out, and external services can respond slowly. What matters is that when errors occur, the system must **detect them accurately, express them clearly, support recovery, and avoid making matters worse**.

In the **Reliability** chapter of `CODE_QUALITY_FUNDAMENTALS`, we focus on **designing error messages clear enough to act on**. This topic connects directly to the goal of understanding the attributes that make source code reliable, understandable, and easy to change: errors happen at runtime, but how they are described and recorded must be designed when writing the code.

After this lesson, you will be able to distinguish messages aimed at end users, developers, and operations staff; design consistent error codes; provide appropriate next actions; and write Java code that translates a business or infrastructure error into a safe, traceable response.

## 1. Error Messages Are Part of Recoverability

Consider two messages shown when a customer tries to order more items:

> **Message A:** An error occurred.

> **Message B:** The product you selected does not currently have enough stock. Please reduce the quantity or choose another product. Support ID: `req-7d21`.

Message A indicates a failure occurred but does not help the user resolve it. Message B states the situation, possible next steps, and an identifier so support can locate the exact request in logs.

However, the same error may require **three different representations**:

| Audience | What do they need to know? | Example |
| --- | --- | --- |
| **End user** | What could not complete, what to do next, whether to contact support | "Insufficient product quantity. Please reduce the quantity." |
| **Calling code / API client** | Stable error type for programmatic handling, HTTP status if using HTTP, required fields | `409`, `INSUFFICIENT_STOCK`, `correlationId` |
| **Development / operations team** | Service, timestamp, execution flow, technical cause, severity, and trace ID | Log with `correlationId`, operation name, exception type, and safe-to-log cause |

**Clarity does not mean dumping the entire stack trace to the user.** Users need guidance; operations teams need diagnostic evidence. Both needs should be linked by a trace ID while maintaining different levels of detail.

### What makes an error message clear enough?

A good message usually answers the following questions, depending on the audience:

1. **What failed?** "Could not reserve stock", "Could not load order history", "Could not save profile".
2. **What cause can be shared reliably?** "Quantity must be greater than 0", "Your session has expired", "The service is currently unavailable".
3. **What should the recipient do?** Fix the input field, try later, check status, or contact support.
4. **Is it traceable?** A stable error code and, when needed, a request ID to look up the incident.
5. **Is it safe?** Does not expose sensitive data, system internals, or details beyond the recipient's permissions.

Not every error can be explained precisely the moment it is detected. When the true cause is undetermined, express the appropriate level of certainty: "Unable to confirm result, please check status" rather than asserting "Order failed" when the operation may have succeeded in an external system.

## 2. Distinguishing Business, Input, and Technical Errors

For recipients to know how to react, **errors must be classified by their nature**. Catching every exception and returning "An error occurred" discards decision-making information.

| Situation type | Examples | What the response should target |
| --- | --- | --- |
| **Invalid input** | Quantity equals 0, missing required field | Specify the field or rule to fix; do not suggest retrying unchanged |
| **Resource not found** | Product code does not exist | State the resource was not found if the caller is permitted to know |
| **Business state conflict** | Requested quantity exceeds reservable stock | State the unmet condition and reasonable alternatives |
| **Temporary infrastructure error** | Data store connection disrupted | State temporarily unable to process; suggest retry only if safe |
| **Unexpected internal error** | Programming bug, unanticipated invalid state | Generic message, trace ID; log details for internal investigation |

For an HTTP API, for example, common mappings include:

- `400 Bad Request`: request data violates the API contract;
- `404 Not Found`: a lookup-permitted resource does not exist;
- `409 Conflict`: the operation cannot complete due to current state, e.g., out of stock;
- `503 Service Unavailable`: a dependent system is temporarily unable to serve;
- `500 Internal Server Error`: an unexpected server error.

These are **examples of design conventions**, not a rigid mapping table for every API. Some systems use `422 Unprocessable Content` for part of data validation errors. What must remain consistent is the **meaning of the HTTP status, application error code, and client action**.

In Java, exceptions signal errors to calling code, while HTTP responses express errors at the **communication boundary**. Do not let a technical exception automatically dictate all text displayed to users.

## 3. Designing a Stable Error Contract

A structured error response is much easier to maintain than requiring clients to parse natural-language prose:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "message": "Insufficient product quantity available. Please reduce the quantity.",
  "correlationId": "req-7d21"
}
```

Where:

- `code` is a **stable error identifier** for programmatic handling, monitoring, or API documentation;
- `message` is **human-facing text** that can be translated or rephrased;
- `correlationId` links the response to logs and traces for the same request when tracing is in place.

**Never force client applications to match the `message` string** to tell whether an item is out of stock. If wording changes, client functionality can break. Instead, clients inspect `code`; the UI can choose an appropriate translation for the user.

When designing `code`, avoid vague names like `ERROR_1` or `UNKNOWN_FAIL` for known cases. Names such as `INVALID_QUANTITY`, `INSUFFICIENT_STOCK`, and `INVENTORY_TEMPORARILY_UNAVAILABLE` make the issue far clearer. Yet do not invent a new code just because punctuation changed in a sentence; application codes should reflect **actual error categories that clients can distinguish and handle**.

For data validation errors, APIs can return per-field details, for example:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Please check the entered information.",
  "fieldErrors": {
    "quantity": "Quantity must be greater than 0."
  },
  "correlationId": "req-7d22"
}
```

Adding `fieldErrors` enriches the contract but also requires stable conventions for field names, formatting, and versioning. Include only details that actually help callers fix the request.

## 4. Java Example: Translating Errors into Clear Responses at the API Boundary

Suppose an application has a stock reservation feature. The business layer can raise three errors: product code not found, insufficient stock, or the inventory system is temporarily unresponsive.

### 4.1. Unhelpful handling

```java
final class StockEndpoint {
    private final StockService service;

    StockEndpoint(StockService service) {
        this.service = service;
    }

    String reserve(String sku, int quantity) {
        try {
            service.reserve(sku, quantity);
            return "OK";
        } catch (RuntimeException exception) {
            return "ERROR";
        }
    }
}
```

In this illustrative snippet, `StockService` is a hypothetical service with a `reserve` method. With this catch block, callers cannot distinguish invalid quantity from out-of-stock or infrastructure failure. Operations also have no diagnostic clues because the exception was discarded.

### 4.2. Building intentional responses and error codes

The Java 17 code below uses a simplified model independent of any HTTP framework. In a real project, a Spring controller or equivalent would convert `HttpResult` into an HTTP response.

```java
import java.util.Objects;
import java.util.logging.Level;
import java.util.logging.Logger;

record ReserveRequest(String sku, int quantity) {}

record ApiError(String code, String message, String correlationId) {}

record HttpResult(int status, ApiError error) {}

interface StockService {
    void reserve(String sku, int quantity);
}

final class UnknownProductException extends RuntimeException {}
final class InsufficientStockException extends RuntimeException {}
final class InventoryUnavailableException extends RuntimeException {
    InventoryUnavailableException() {}

    InventoryUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class StockReservationEndpoint {
    private static final Logger LOG =
            Logger.getLogger(StockReservationEndpoint.class.getName());

    private final StockService stockService;

    StockReservationEndpoint(StockService stockService) {
        this.stockService = Objects.requireNonNull(stockService);
    }

    HttpResult reserve(ReserveRequest request, String correlationId) {
        // correlationId must be generated or validated at a trusted infrastructure layer.
        if (request == null
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            return error(400, "INVALID_REQUEST",
                    "Product code is required and quantity must be greater than 0.",
                    correlationId);
        }

        try {
            stockService.reserve(request.sku(), request.quantity());
            return new HttpResult(204, null);
        } catch (UnknownProductException exception) {
            return error(404, "PRODUCT_NOT_FOUND",
                    "The requested product was not found.",
                    correlationId);
        } catch (InsufficientStockException exception) {
            return error(409, "INSUFFICIENT_STOCK",
                    "Insufficient product quantity. Please reduce the quantity.",
                    correlationId);
        } catch (InventoryUnavailableException exception) {
            LOG.log(Level.WARNING,
                    "Inventory unavailable; correlationId=" + correlationId,
                    exception);
            return error(503, "INVENTORY_TEMPORARILY_UNAVAILABLE",
                    "Unable to confirm the request yet. Please check status before retrying.",
                    correlationId);
        } catch (RuntimeException exception) {
            LOG.log(Level.SEVERE,
                    "Unexpected reservation failure; correlationId=" + correlationId,
                    exception);
            return error(500, "INTERNAL_ERROR",
                    "Unable to complete the request. Please contact support if the error persists.",
                    correlationId);
        }
    }

    private static HttpResult error(
            int status, String code, String message, String correlationId) {
        return new HttpResult(status,
                new ApiError(code, message, correlationId));
    }
}
```

This example illustrates several design decisions:

1. **Input errors are answered where context is sufficient.** There is no need to call inventory when SKU is blank or quantity is invalid.
2. **Business errors are distinguished.** Unknown product and insufficient stock yield distinct error codes and handling guidance.
3. **Infrastructure errors carry cautious messaging.** If the inventory service does not respond, we are not sure whether the reservation succeeded or failed; do not assert the outcome.
4. **Unexpected errors are logged.** The API boundary logs the exception for operations to investigate while returning only a safe public message.
5. **Trace IDs link both sides.** Support staff can use `correlationId` to look up the corresponding log.

For `204 No Content`, HTTP does not actually send a response body. Passing `null` to `HttpResult.error()` here merely represents "no error"; the HTTP adapter must emit a `204` response with no body.

**Scope of the example:** Specialized exceptions are thrown by `StockService` per its contract. The code does not show how JDBC, HTTP, or timeout failures are translated into `InventoryUnavailableException`, nor does it implement idempotency or transactions. Those concerns must be designed in their respective layers. Catching `RuntimeException` at the end acts as a **guardrail at the API boundary** to return a safe response, not advice to catch and swallow every exception at every layer.

### 4.3. Testing the error contract with JUnit 5

Stubbing `StockService` lets us test how the endpoint returns errors without connecting to a real warehouse:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class StockReservationEndpointTest {
    @Test
    void invalidQuantityHasActionableMessage() {
        StockService fake = (sku, quantity) -> {
            throw new AssertionError("Stock service must not be called");
        };

        StockReservationEndpoint endpoint = new StockReservationEndpoint(fake);
        HttpResult response =
                endpoint.reserve(new ReserveRequest("SKU-42", 0), "req-101");

        assertEquals(400, response.status());
        assertEquals("INVALID_REQUEST", response.error().code());
        assertTrue(response.error().message().contains("greater than 0"));
        assertEquals("req-101", response.error().correlationId());
    }

    @Test
    void outOfStockHasStableCode() {
        StockService fake = (sku, quantity) -> {
            throw new InsufficientStockException();
        };

        StockReservationEndpoint endpoint = new StockReservationEndpoint(fake);
        HttpResult response =
                endpoint.reserve(new ReserveRequest("SKU-42", 5), "req-102");

        assertEquals(409, response.status());
        assertEquals("INSUFFICIENT_STOCK", response.error().code());
        assertEquals("req-102", response.error().correlationId());
    }

    @Test
    void successfulReservationHasNoError() {
        StockService fake = (sku, quantity) -> { };

        StockReservationEndpoint endpoint = new StockReservationEndpoint(fake);
        HttpResult response =
                endpoint.reserve(new ReserveRequest("SKU-42", 1), "req-103");

        assertEquals(204, response.status());
        assertNull(response.error());
    }
}
```

These tests apply to the version in section 4.2, using JUnit 5 to check error classification at the API boundary. They **do not prove** that real stock reservation works accurately or that network errors are handled safely. Integration tests are needed for the inventory adapter, transactions, and full HTTP flow.

## 5. Clear Error Messages Must Come with Correct Guidance

Suggesting a wrong action can be more dangerous than suggesting no action at all. For instance, a client automatically retrying a payment after a timeout can create duplicate charges if the system does not guarantee idempotency.

| Situation | Reasonable action | What to avoid |
| --- | --- | --- |
| Missing required field | Fix or supply the specified field | "Try again in a few minutes" |
| Requested quantity exceeds stock | Reduce quantity, pick another product, or check stock | "Resend the request right now" when stock has not changed |
| Session expired | Sign in again via supported flow | Exposing session details or tokens |
| Service temporarily overloaded | Notify temporary unavailability; retry later if safe | Unbounded simultaneous retries worsening overload |
| Payment or reservation outcome unclear | Check transaction status; use idempotency if supported | Asserting failure or blindly resending the transaction |
| Unexpected internal error | Provide request ID and proper support channel | Showing stack traces to users or telling them to fix the server |

For APIs that permit retries, teams need **attempt limits, backoff, and jitter** as appropriate, along with protection against duplicate execution. The `Retry-After` header should only be returned when the system has reliable information to guide when to retry.

A message like "Please try again" is only reasonable when **retrying actually has a chance of helping and introduces no new risk**.

## 6. Separating User Information from Diagnostic Information

### 6.1. Public messages must be concise, specific, and safe

A good public message typically follows this structure:

> **Unable to complete [operation].** [Shareable, verified reason]. [Appropriate next step]. [Support ID if needed].

Examples:

- "Unable to save profile. The phone number format is invalid. Please check and try again."
- "Unable to place order. The product just ran out of stock. Please choose another quantity."
- "Unable to confirm payment yet. Please check your transaction history before retrying. Support ID: `req-2048`."

Avoid low-value phrasing:

- "Error", "Failed", "Unknown exception": does not tell the recipient what to do.
- "Error at line 217 of `PaymentJdbcRepository`": leaks implementation details unhelpful to customers.
- "Error due to your invalid input" when the fault is actually on the server: inaccurate and erodes trust.
- "Order failed" when only knowing the partner did not respond: easily leads to duplicate actions.

Not every message needs to be long. A simple validation case can just say "Quantity must be greater than 0" right next to the input field.

### 6.2. Internal logs need enough context to investigate

On-screen messages do not replace logs. For significant errors, operational data typically needs:

- **Timestamp, service, and operation:** where and at which step the error occurred.
- **Error type code and severity:** supports aggregation, alerting, and categorization.
- **`correlationId` or `traceId`:** connects records of the same request across services.
- **Non-sensitive context:** dependency name, return status, duration, or processing step name.
- **Technical cause:** exception and cause chain when appropriate and vetted for data safety.

Example structured log entry:

```json
{
  "level": "WARN",
  "service": "inventory-api",
  "operation": "reserveStock",
  "code": "INVENTORY_TEMPORARILY_UNAVAILABLE",
  "correlationId": "req-7d21",
  "dependency": "inventory-db",
  "elapsedMs": 1200
}
```

This is an **illustrative log entry**, not output produced by the code above. In systems with centralized logging, use structured fields rather than concatenating everything into a hard-to-search string.

**Do not log every error at `ERROR` level.** Invalid user input is routine and may only need metrics; internal errors failing many requests require appropriate alerting. Set log levels based on operational impact and purpose, while limiting floods of identical log entries under traffic spikes.

### 6.3. Never expose sensitive data

Content sent externally or written to logs must avoid:

- Passwords, access tokens, API keys, OTP codes, session cookies;
- Payment details and personal data unnecessary for diagnosis;
- Queries containing sensitive data, internal file paths, secret configurations;
- Unvetted stack traces, SQL messages, or third-party library error strings.

An exception message can contain connection strings or input values, so **logging raw exceptions is not safe by default**. In environments requiring data protection, apply filtering rules, masking, and log access controls. When possible, log approved technical identifiers to correlate events instead of logging full request payloads.

`correlationId` must also be **generated or validated at a trusted infrastructure layer**, with strict format and length limits. Never write an unchecked client-supplied header string straight into logs, as untrusted input can cause confusion or log injection.

## 7. Preserving Cause, Avoiding Swallowed Errors

A helpful message must be constructed at the right level. For example, the repository layer knows a connection timed out, yet does not know whether the user should reduce item quantity or sign in again. The API layer knows the operation context and how to communicate with the client, though it may not know JDBC specifics.

The error-handling flow should preserve the cause across the necessary layers:

```mermaid
flowchart TD
    A[Infrastructure hits timeout] --> B[Adapter translates to temporary inventory error]
    B --> C[Business service propagates appropriate error]
    C --> D[API maps to error code and safe message]
    D --> E[Client guides the user]
    D --> F[Logs and traces support investigation]
```

In Java, when translating an error at a layer, you can **preserve the cause** for traceability:

```java
interface RemoteInventoryClient {
    void reserve(String sku, int quantity)
            throws java.net.SocketTimeoutException;
}

final class RemoteStockAdapter implements StockService {
    private final RemoteInventoryClient client;

    RemoteStockAdapter(RemoteInventoryClient client) {
        this.client = client;
    }

    @Override
    public void reserve(String sku, int quantity) {
        try {
            client.reserve(sku, quantity);
        } catch (java.net.SocketTimeoutException exception) {
            throw new InventoryUnavailableException(
                    "Inventory dependency timed out", exception);
        }
    }
}
```

This snippet uses `StockService` and `InventoryUnavailableException` defined in section 4.2. The `RemoteInventoryClient` interface is simplified to illustrate an I/O call that can throw `SocketTimeoutException`. The adapter preserves `cause`, converting the error into a type recognized by the API layer. When crossing the API boundary, **do not return an infrastructure exception's `getMessage()` directly to clients**. Internal messages are not designed as public contracts and may contain details that must not be exposed.

Avoid two common mistakes:

1. **Swallowing errors:** `catch (Exception e) { return null; }` leaves callers unable to tell whether `null` is a valid result or a failure.
2. **Meaningless wrapping:** throwing a new exception while discarding all cause info and only saying "System failed," making it hard to pinpoint where the error originated.

Not every exception should be caught everywhere. If the current layer **cannot handle it or add useful context**, let the error propagate to the responsible layer. When catching, have a clear reason: recovery, translation to an appropriate error type, resource cleanup, or mapping responses at the system boundary.

## 8. Designing Messages Fitted to Operational Context

A product may have multiple error-receiving channels: web forms, mobile apps, partner APIs, and internal tools. The same `code` can be presented with different wording:

| Channel | Appropriate presentation |
| --- | --- |
| **Web form** | Inline message next to the invalid field; preserve valid input |
| **Mobile app** | Concise phrasing and concrete action button when available |
| **Integration API** | HTTP status, stable error code, consistent payload structure, and handling docs |
| **Customer support tool** | Request ID, processing status, verification details, proper access controls |
| **Monitoring system** | Aggregatable events, error-rate charts, and impact-based alerts |

Do not overuse technical error jargon in user interfaces. End users do not need to know exception names or architectural layers. At the same time, do not make messages so generic that support staff can only say "Try again."

**Readability and maintainability:** Placing error-mapping rules in a few consistent places—such as a controller advice or error mapper—prevents every endpoint from inventing its own error strings. Error contracts need versioning or compatibility rules when a system serves multiple clients.

**Reliability:** Monitoring rates per error code helps spot problems. For example, a sudden spike in `INVENTORY_TEMPORARILY_UNAVAILABLE` can indicate a dependency outage; a jump in `INVALID_REQUEST` after a UI release can indicate the client is sending malformed data. Still, observed metrics require context before jumping to conclusions.

**Recoverability:** Some errors should be handled automatically via retries, circuit breakers, or fallbacks; others require user correction. Messages must reflect **the actual handling strategy supported**, not merely list optimistic-sounding actions.

## 9. Review Checklist for an Error Message

During code review, check in order:

1. **Can the error type be distinguished?** Can clients and operators tell input, business, infrastructure, and unexpected errors apart?
2. **Is the wording truthful?** Does it overclaim when the actual outcome is undetermined?
3. **Is the next action feasible and safe?** What can the user fix? Could retrying cause duplicate transactions?
4. **Does the response have a stable contract?** Do `code`, HTTP status, and payload fields carry consistent meaning?
5. **Is it traceable?** Are there request IDs and internal records with enough detail to find the root cause?
6. **Is data protected?** Could it accidentally leak stack traces, configs, secrets, or personal data?
7. **Are critical error paths tested?** Do tests cover boundary values, invalid data, timeouts, conflicting states, and unexpected errors per risk level?
8. **Is it easy to change?** When rewording text or adding translations, will clients keep working properly based on error codes?

### A scenario to discuss

A payment API receives a request, forwards it to a provider, and times out before receiving a response. The current code returns:

```json
{
  "code": "PAYMENT_FAILED",
  "message": "Payment failed. Click to pay again."
}
```

**What is the problem?** A timeout does not prove the provider has not processed the transaction. If the client follows the message, the customer risks submitting another payment request. You must determine status via a transaction ID or supported verification mechanism, and design idempotency if retries are allowed.

A more cautious response could be:

```json
{
  "code": "PAYMENT_STATUS_UNKNOWN",
  "message": "Unable to confirm payment outcome yet. Please check your transaction history before retrying.",
  "correlationId": "req-8b91"
}
```

This response is only informationally safe; **it does not replace a transaction verification mechanism**. Complete handling also depends on the payment provider's contract and system architecture.

## 10. Self-Check Questions

**Question 1.** Why should `SQLException.getMessage()` not be returned directly to users?

*Hint:* Library messages can contain internal structure or data, are not guaranteed to be stable, and rarely indicate an appropriate user action. Necessary diagnostics should be logged safely on the operational channel and mapped to a public error code.

**Question 2.** An API returns `400` with the message "An error occurred". The user still does not know which field is wrong. What needs improvement?

*Hint:* State the violated rule, the relevant field when shareable, and how to fix it; provide a stable error code for clients to handle. `400` is only an HTTP classification and insufficient for user experience.

**Question 3.** Why is `correlationId` useful, yet why should clients not be allowed to pass arbitrary strings that get logged verbatim?

*Hint:* It links responses to logs/traces. Uncontrolled values can cause confusion or log-format injection attacks, so it should be generated or normalized at a trust boundary.

**Question 4.** When the inventory system times out, should the response immediately say "Out of stock" or "Unable to confirm request yet"?

*Hint:* Return a message reflecting what is actually known: a timeout indicates missing confirmation, not proof of out-of-stock. Guide status checking and retry only if the design ensures safety.

**Question 5.** Why might tests that only assert a message contains a fixed phrase be insufficient?

*Hint:* You should verify stable error codes, statuses, required guidance fields, and boundary behavior. Text phrasing can change across languages; clients should rely on `code` rather than parsing `message`.

## Key Takeaways

**Good error messages are part of reliability design.** They accurately describe known state, help the right audience choose the proper next step, provide trails for investigation, and never leak sensitive data. In Java, classify errors at layers with sufficient context, preserve technical causes when needed, and map errors at the API boundary to a stable, testable contract.

Actionable error messages do not prevent every outage on their own, but they keep users from taking harmful actions, help operations find causes faster, and keep source code **reliable, understandable, and easy to change** as the system grows.
