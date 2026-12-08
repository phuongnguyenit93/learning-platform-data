# Distinguishing Invalid Data, Conflicts, Business Rejections, and Infrastructure Failures

A layered system needs to clearly distinguish the reasons why a request does not complete. A request may be malformed, data may conflict with current state, a business policy may reject the action, or a technical component may fail. These situations differ in who handles them, how the caller is notified, whether retries make sense, and how operations monitor them.

In the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED module — learning to organize software using layered architecture — error classification is a cross-cutting concern. The presentation layer identifies communication-contract errors and converts results into protocol-specific responses. The application layer coordinates the use case and context. Domain determines whether the action is allowed under business rules. Infrastructure adapters identify errors from databases, networks, and external services. Consistent classification keeps each layer within its responsibilities and tells operators whether to fix input data, resolve a conflict, explain a business decision, or recover a technical component.

## 1. Four Failure Categories to Distinguish

Consider an order placement API. A request can fail in several ways:

- The submitted JSON is malformed or quantity is not a positive integer per the API contract.
- A user submits a stale order version while another staff member just updated the order.
- The order is structurally valid, yet the customer has exceeded the credit purchase limit under policy.
- The database becomes unavailable while the application is saving the order.

If you collapse all of these into a generic error like "request failed", the caller does not know whether to fix the payload, reload data, accept a business decision, or retry later. The table below summarizes the differences:

| Category | Meaning | Examples | Typical Handling |
|---|---|---|---|
| Invalid data | Data does not meet syntax, type, or input contract requirements. | Malformed JSON, missing required field, unparseable UUID, negative quantity when API requires positive integers. | Return input error with field details; ask the caller to fix the data. |
| Conflict | Request is valid on its own, yet cannot be safely applied to the current state or current version. | Updating with a stale version, identifier already taken, state transition preempted by a concurrent operation. | Return conflict information; reload state or resolve the contention, then retry if appropriate. |
| Business rejection | System understands the request, yet business policy or rules do not allow executing it. | Customer ineligible for credit purchase, limit exceeded, product not sold to this customer segment. | Explain the decision to the extent the user is permitted to see; optionally suggest another valid action. |
| Infrastructure failure | Technical component cannot complete the operation due to an operational incident or external dependency failure. | Database connection lost, payment service timeout, broker unavailable, configuration error. | Record for operational handling; retry in a controlled manner if transient and safe. |

These categories do not necessarily map one-to-one to HTTP status codes or a single exception class. HTTP status codes are how a REST adapter expresses outcomes under an API contract. A CLI, message consumer, or web UI may present the same underlying cause differently.

## 2. Invalid Data: Errors in the Input Contract

Invalid data occurs when input cannot be understood or does not satisfy the structure published by the communication channel. Examples:

- JSON missing a brace or containing wrong data types.
- Missing required field.
- Date string not in an accepted format.
- Identifier cannot be parsed as a UUID.
- Quantity falls outside the range allowed by the request contract.

For a REST API, the presentation layer usually detects these errors while parsing the request or running Bean Validation. A request DTO can use annotations such as @NotNull, @Positive, @Size, and @Email to reject bad data before invoking the use case.

~~~java
public record CreateOrderRequest(
    @NotNull UUID customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}

public record OrderLineRequest(
    @NotNull UUID productId,
    @Positive int quantity
) {}
~~~

If the JSON is syntactically invalid or cannot be converted to the target type, Spring MVC usually raises a binding/conversion error. If data binds successfully yet violates validation annotations, the application may receive MethodArgumentNotValidException. Both belong to the HTTP input contract and can be mapped to HTTP 400 by API convention.

Structural errors must be distinguished from business rules. Quantity being a positive integer can be part of the input contract and checked early in the request DTO. However, if "an order must contain at least one line item" is a domain invariant, the Order model still needs to enforce that condition when a command is invoked from a CLI or message consumer. Controller checks cannot substitute for authoritative rules in the domain.

Error messages should point out the field or location to fix, for example:

~~~json
{
  "code": "INVALID_REQUEST",
  "message": "Invalid input data",
  "fieldErrors": [
    {
      "field": "lines[0].quantity",
      "code": "must_be_positive",
      "message": "Quantity must be greater than 0"
    }
  ]
}
~~~

Do not echo back the entire request if it might contain passwords, tokens, payment details, or personal data. Likewise, do not include stack traces or internal parser details in public responses.

## 3. Conflict: Request No Longer Fits Current State

Conflicts typically arise when state has changed between the moment the caller read the data and the moment they submitted an update, or when a unique constraint has already been claimed by another operation.

For example, an admin screen loads an order at version 4. While the staff member is editing, another process updates the order to version 5. If the stale request proceeds to write without detecting the conflict, the newer change can be overwritten.

Optimistic locking in JPA can use a @Version field:

~~~java
@Entity
class OrderJpaEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    private String deliveryNote;
}
~~~

When a transaction updates based on a stale version, the JPA provider may throw OptimisticLockException or a corresponding Spring exception. The adapter/application recognizes this as a state conflict and translates it into a stable application error, such as OrderVersionConflictException. The REST adapter can return HTTP 409 Conflict so the client reloads data and decides how to merge changes.

~~~java
@RestControllerAdvice
class ApiErrorHandler {
    @ExceptionHandler(OrderVersionConflictException.class)
    ResponseEntity<ApiError> handleVersionConflict(
            OrderVersionConflictException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "ORDER_VERSION_CONFLICT",
                "The order has been updated. Please reload before continuing."
            ));
    }
}

record ApiError(String code, String message) {}
~~~

Other conflict examples include:

- Creating an account with an email that already exists where the database has a unique constraint.
- Cancelling an order that was just shipped by another operation.
- Booking the last available slot while someone else just reserved it.
- Updating a resource using a stale ETag or version.

Not every conflict can be retried immediately. With optimistic locking, the client usually needs to reload data and reconsider its intent. With booking operations, you may need to inform the user the slot is gone. With unique constraints, the user may choose a different value. Automatic retry is only appropriate when the application knows how to repeat safely and re-evaluate conditions.

## 4. Business Rejection: Request Understood but Not Allowed

A business rejection is the outcome of a business decision. Data may be completely valid syntactically, the resource may exist, and the technical system may be operating normally, yet policy does not permit the action.

Examples:

- Customer is not yet eligible for credit purchases.
- Order exceeds the credit limit.
- Product is not sold for the selected delivery region.
- Staff member does not have authority to approve a refund at that threshold.
- Order is already in a state that disallows cancellation under current policy.

These conditions need to be checked in the application layer or domain policy/model depending on where the knowledge resides. Domain can raise a clearly named business error:

~~~java
public void approve(CreditLimit limit, Money requestedAmount) {
    if (!limit.allows(requestedAmount)) {
        throw new CreditLimitExceededException();
    }

    this.status = ApplicationStatus.APPROVED;
}
~~~

However, a business rejection does not have to be represented as an exception. If it is an expected frequent outcome of a use case, application can return an explicit result type:

~~~java
public sealed interface CreditDecision {
    record Approved(CreditId creditId) implements CreditDecision {}
    record Rejected(String reasonCode) implements CreditDecision {}
}
~~~

This representation helps callers distinguish normal business outcomes from unexpected technical errors. For instance, a loan application failing eligibility can be a valid system decision rather than an error failing the request.

The REST adapter selects a representation suited to the API contract. Depending on semantics, a business rejection can map to HTTP 403 if the caller is not permitted to perform the action, HTTP 422 if the content is syntactically valid yet unprocessable under policy, or HTTP 409 if the request conflicts with current state. There is no single mandatory status code for every business decision; the API should be consistent and document its error codes and their meanings.

Authentication and business authority must also be distinguished. Not being logged in or presenting an invalid token is typically handled at the security boundary with 401. An authenticated caller lacking access permission to a resource may receive 403. A business policy such as exceeding a credit limit is not necessarily an access control error; it can be a distinct outcome of the use case.

## 5. Infrastructure Failure: Technical Incidents and Recoverability

Infrastructure failures occur when the application cannot use a technical dependency. Examples:

- Database is unreachable or the transaction loses its connection.
- HTTP client calls a payment service and times out.
- Message broker refuses connections or a consumer cannot commit offsets.
- File storage or email delivery service is unavailable.
- Configuration lacks credentials or TLS certificates are invalid.

The infrastructure adapter is typically where technical libraries and exceptions are encountered directly. It can translate specific exceptions into stable error types understood by the application layer, such as PaymentGatewayUnavailableException. The application layer decides whether the use case can continue, retry, or mark a pending state. The REST adapter turns the outcome into an appropriate HTTP response.

Transient failures must be distinguished from unrecoverable failures:

| Type | Examples | Handling |
|---|---|---|
| Transient | Brief timeout, momentary database disconnect, broker temporarily unavailable. | Bounded retry with backoff and jitter if the operation is safe. |
| Permanent | Invalid credentials, missing required configuration, incompatible schema, undecryptable data. | Do not retry repeatedly; log, alert, and fix configuration or data. |
| Ambiguous outcome | Client timeout after sending a payment command; service may have processed it yet response was lost. | Query status using an idempotency key or transaction ID; do not resend blindly. |

An HTTP API can use 500 for unexpected internal errors, 502 when a gateway receives an invalid response from upstream, 503 when a service is temporarily unavailable, or 504 when upstream times out. Specific mappings depend on the application's role and API contract. Do not return 500 for a validation error the user can fix, and do not return 400 when the database disconnects.

When retrying, evaluate whether the operation is idempotent. Resending an order creation command can create two orders if there is no idempotency key or deduplication mechanism. A timeout does not prove the operation failed; it only indicates the caller did not receive a result in time. For payments, use a stable request key and state lookup capability before resending.

## 6. Error Classification Flow Across Layers

A processing flow can be organized as follows:

~~~mermaid
flowchart TD
    A[Request from REST, CLI, or message] --> B[Presentation adapter]
    B --> C{Syntax and contract valid?}
    C -- No --> D[Input data error]
    C -- Yes --> E[Application use case]
    E --> F[Domain model or policy]
    F --> G{Action permitted?}
    G -- No --> H[Business rejection]
    G -- State conflict --> I[Conflict error]
    G -- Yes --> J[Infrastructure adapter]
    J --> K{Technical dependency succeeded?}
    K -- No --> L[Infrastructure failure]
    K -- Yes --> M[Success result]
    D --> N[Adapter maps response]
    H --> N
    I --> N
    L --> N
    M --> N
~~~

Layers do not need to know the error presentation details of every channel:

- **Presentation adapter** catches parse/validation errors and turns them into protocol errors; REST may return JSON, while CLI may print a message and exit code.
- **Application** coordinates the use case, supplies context, and distinguishes expected business outcomes from failures requiring rollback or state transition.
- **Domain** guards invariants and expresses why an action is invalid in business language.
- **Infrastructure adapter** converts exceptions from JDBC, ORM, HTTP clients, or brokers into stable technical errors, preventing specific libraries from leaking throughout the application.

A centralized error handler in the presentation layer such as @RestControllerAdvice can map exceptions to HTTP responses. Yet centralizing mapping does not mean all layers should throw a single generic exception type. Internal error names and types should preserve clear causes so application code, logs, and tests can handle them accurately.

## 7. Designing Stable Error Codes and Messages

An API can use a common error structure:

~~~json
{
  "code": "ORDER_VERSION_CONFLICT",
  "message": "The order has been updated. Please reload before continuing.",
  "traceId": "9b8f7d1a",
  "details": {
    "resource": "order"
  }
}
~~~

Commonly useful fields:

- **code:** machine-readable code, stable across versions as long as the meaning remains unchanged.
- **message:** short, safe message suited for the caller.
- **fieldErrors:** list of per-field errors when input data is invalid.
- **traceId/correlationId:** identifier to correlate the response with operational logs and traces.
- **details:** curated supplementary information containing no secrets or sensitive data.

Never expose technical exception text as a public error code. For example, a JDBC message may contain hostnames, table names, SQL statements, or configuration details. Record those details in access-controlled internal logs and return a stable code such as DATABASE_UNAVAILABLE.

Messages should also distinguish what the user can do next. For invalid data, indicate the field to correct. For conflicts, guide the caller to reload or refresh state. For business rejections, explain the policy to the extent permitted for disclosure. For infrastructure failures, indicate the operation could not complete and may be retried later if the system determines retrying is safe.

## 8. Logging, Metrics, and Tracing for Cross-Cutting Errors

Error classification is only useful if the system can observe them. Several principles:

- Log infrastructure failures with the root exception, dependency name, operation, timestamp, and trace/correlation ID. Do not log tokens, passwords, payment details, or full sensitive payloads.
- Do not log every user-submitted input error as ERROR. Invalid validation is often an expected outcome; log at INFO or simply increment a metric to avoid noisy logs.
- Record business rejections with controlled reason codes for trend analysis, without turning every ineligible customer into a system incident.
- Track conflicts and optimistic lock failures to gauge contention levels. A rising rate may indicate a need to adjust update workflows or user experience.
- Use metrics for error counts by category, dependency, operation, and time. Avoid putting customerId, email, or arbitrary values into high-cardinality labels.
- Tracing connects steps across controller, application, repository, and external services. Propagate correlation IDs over messages or HTTP calls when possible.

An error may pass through multiple layers, yet only one place should log it with a full stack trace to avoid duplicate logging. Other layers can add context by rethrowing with the root cause preserved or attaching a suitable business code. When catching an exception to handle it, preserve the cause and do not swallow errors such that a transaction commits unintentionally.

## 9. Testing Error Classification and Mapping

Separately test detecting the cause and presenting it per channel:

| Scope | Scenario | What to Verify |
|---|---|---|
| Presentation test | Malformed JSON, missing field, invalid UUID. | Adapter returns an input error matching the contract and does not invoke the use case. |
| Domain test | Empty order, limit exceeded, or invalid state transition. | Domain rejects according to rules with no dependency on HTTP/Spring Web. |
| Application test | Stale version, missing resource, insufficient permission. | Use case distinguishes conflict, rejection, and expected outcomes. |
| Infrastructure integration test | Database timeout, unique constraint, optimistic lock. | Adapter translates technical errors to the right type and transaction behaves as expected. |
| API contract test | Error categories returned via REST. | HTTP status, error code, fieldErrors, and message are consistent. |
| Message adapter test | Broker error or consumer receives duplicate message. | Retry, dead-letter, and idempotency follow policy. |

For example, an API test can verify a validation error:

~~~java
mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "customerId": "not-a-uuid",
              "lines": []
            }
            """))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
~~~

A separate domain test should directly invoke domain behavior with invalid state and verify the appropriate exception or rejection outcome. The test does not need an HTTP request to prove the domain protects invariants.

## 10. Classification Workflow When a Use Case Fails

When a request fails to complete, determine in sequence:

1. **Can the input be parsed and converted?** If not, classify as invalid data and indicate which part of the contract was violated.
2. **Is the request based on stale state or conflicting with a concurrent modification?** If so, return a conflict and determine whether the caller must reload, merge, or pick another action.
3. **Is the current state valid yet business policy rejects the action?** If so, return a rejection result with a clear reason code.
4. **Did a technical dependency fail?** If so, determine whether it is a transient error, configuration error, or ambiguous outcome; choose retry, alerting, or reconciliation accordingly.
5. **How should the communication channel represent the result?** Map the internal code to an HTTP status, CLI exit code, or message ack/retry policy.
6. **Is there sufficient trace for operations?** Attach a trace ID, log technical causes in the appropriate place, and track metrics by error category.

A well-designed layered architecture does not treat every failed request as the same kind of incident. Invalid data needs correction; conflicts need resolution against current state; business rejections reflect policy decisions; infrastructure failures require recovery or operational handling. When each layer identifies and hands off the right error category, the system can respond clearly, retry safely, and remain observable without leaking internal details.
