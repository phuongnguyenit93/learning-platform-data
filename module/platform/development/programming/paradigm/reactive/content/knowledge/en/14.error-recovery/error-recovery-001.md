# Errors and Recovery

## Classifying Data Errors, Business Errors, and Infrastructure Errors

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When a pipeline fails, the first step in choosing the right recovery approach is understanding what kind of error it is. Data errors, business errors, and infrastructure errors may all appear as `onError`, yet their causes and handling strategies are very different.

A malformed payload typically needs to be rejected or routed to an error-handling queue. A request that violates a business rule needs to return a clear rejection reason to the caller. A temporarily unavailable database service may require bounded retries or switching to a fallback mechanism. Grouping everything into one generic error and retrying can make the system repeat useless work, increase load, or mask underlying data issues.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish data errors, business errors, and infrastructure errors by cause and semantics.
- Identify which errors should be modeled as result values and which should travel via the `onError` signal.
- Design exception types and error metadata that help the calling layer choose how to handle failures.
- Use Reactor operators such as `onErrorMap`, `onErrorResume`, and `doOnError` at the right boundaries.
- Retry only recoverable infrastructure errors and bound the total number of attempts.
- Handle errors per element in a `Flux` without accidentally terminating the entire stream.
- Test error classification and propagation with `StepVerifier`.

## 1. Why Classify Errors?

A technical error only indicates that an operation did not complete as expected. To decide the next step, the application needs to know what went wrong and who can fix it.

For example, the same order-creation API may fail because:

- The JSON is missing a required field or has an invalid date field.
- The customer lacks sufficient credit limit, or the order cannot transition from its current state.
- The database temporarily loses connectivity.
- The payment service times out.
- A message is corrupted due to an incompatible schema version.

These cases should not be handled the same way. An invalid payload will not become valid by resending the same request. A transaction rejected by a business rule should not be retried indefinitely either. Conversely, a transient connection error may succeed if retried after a delay.

~~~mermaid
flowchart TD
    E[Error in pipeline] --> C{Classify by cause and semantics}
    C --> D[Data error]
    C --> B[Business error]
    C --> I[Infrastructure error]
    D --> D1[Reject / fix data / DLQ]
    B --> B1[Return result or business error]
    I --> I1[Bounded retry / fallback / report error]
~~~

Classification should be guided by two questions:

1. **What went wrong?** The input data, a domain rule, or a technical component?
2. **Who or what can make the operation succeed?** The caller fixing the payload, the business changing state, or the infrastructure recovering?

The origin of the error is a clue, but semantics determine the handling strategy. For instance, a database unique constraint violation may represent a business conflict such as a duplicate order ID, whereas a schema mismatch or full tablespace is a different data/infrastructure issue. Do not classify errors solely by exception class name.

## 2. Data Errors: Input or Records Do Not Meet the Contract

A data error occurs when data cannot be read, decoded, structurally validated, or used according to the data contract required by the application.

Common examples:

- Malformed or undecodable JSON/XML.
- Missing required fields, wrong types, or invalid formats.
- Values outside the structurally valid domain, such as a negative quantity when the schema requires a non-negative number.
- Stored records missing required fields or violating data invariants.
- A message incompatible with the schema supported by the consumer.

Data errors can be split into two groups to choose the right handling approach:

| Group | Examples | Common Handling |
|---|---|---|
| Caller input errors | Invalid JSON, malformed email, missing field | Return a validation error and ask the caller to fix it |
| Stored data or message errors | Corrupted record, incompatible schema, undecodable message | Quarantine, record, repair data, or send to DLQ |

### Validate Data Before Executing Business Logic

Invalid data should not travel deep into write steps or external service calls. Validate immediately upon decoding or at the application boundary:

~~~java
Mono<CreateOrderCommand> validate(CreateOrderRequest request) {
    if (request.customerId() == null || request.customerId().isBlank()) {
        return Mono.error(new InvalidDataException("customerId is required"));
    }

    if (request.items() == null || request.items().isEmpty()) {
        return Mono.error(new InvalidDataException("items must not be empty"));
    }

    boolean invalidQuantity = request.items().stream()
        .anyMatch(item -> item.quantity() <= 0);

    if (invalidQuantity) {
        return Mono.error(new InvalidDataException("quantity must be positive"));
    }

    return Mono.just(toCommand(request));
}
~~~

If validation is synchronous and pure, you can use `map` to transform and throw an exception when the data is invalid; Reactor converts exceptions thrown inside the operator into error signals. Returning `Mono.error` as shown above makes the Publisher-returning contract explicit.

When there are multiple validation errors, it is often more useful to collect the list of violations and return them together instead of stopping at the first error. This allows the caller to fix the data in a single resubmission.

### Not Every Unusual Value Is a Data Error

A structurally well-formed value can still be unacceptable to the business. For example, a balance is a valid decimal number, yet smaller than the payment amount. This is usually a business error, not a data structure error.

Similarly, a record not found can have different meanings: if the caller sent an invalid ID, it is a request error; if the record is expected to exist by an internal invariant, it may be a data consistency error. Define the contract for each use case clearly.

## 3. Business Errors: The Request Cannot Be Accepted Under Domain Rules

A business error occurs when the data may be structurally valid, yet the requested action violates application domain rules or the current state.

Examples:

- An account has insufficient balance for a transfer.
- An order has already been cancelled, so it cannot be shipped.
- A customer exceeds their credit limit.
- A promo code has expired.
- A state transition is disallowed in the state machine.
- A request to create a resource conflicts with an existing resource according to business rules.

These errors are generally not resolved by retrying with the same data. The caller or user must change the request, or domain state must change before the operation can succeed.

### Modeling Expected Business Outcomes

Not every unaccepted business case must be represented as an exception. If rejection is a normal outcome that the caller needs to handle as a workflow branch, it can be modeled as a result type:

~~~java
sealed interface PaymentDecision {
    record Approved(Receipt receipt) implements PaymentDecision {}
    record Rejected(String code, String reason) implements PaymentDecision {}
}

Mono<PaymentDecision> authorize(PaymentCommand command) {
    return accountRepository.findById(command.accountId())
        .map(account -> {
            if (account.availableBalance().compareTo(command.amount()) < 0) {
                return new PaymentDecision.Rejected(
                    "INSUFFICIENT_FUNDS",
                    "Available balance is too low"
                );
            }

            return new PaymentDecision.Approved(
                createReceipt(command, account)
            );
        });
}
~~~

In this example, the rejection decision is a valid value of `PaymentDecision`. The pipeline still completes normally via `onNext` and `onComplete`; the caller can display a message or take the corresponding business branch.

If rejection represents an exceptional condition at the use case boundary, a typed business exception can be used:

~~~java
final class BusinessRuleViolationException extends RuntimeException {
    private final String code;

    BusinessRuleViolationException(String code, String message) {
        super(message);
        this.code = code;
    }

    String code() {
        return code;
    }
}
~~~

Example using an exception:

~~~java
Mono<Receipt> authorize(PaymentCommand command) {
    return accountRepository.findById(command.accountId())
        .switchIfEmpty(Mono.error(
            new BusinessRuleViolationException(
                "ACCOUNT_NOT_FOUND",
                "The requested account does not exist"
            )
        ))
        .flatMap(account -> {
            if (account.availableBalance().compareTo(command.amount()) < 0) {
                return Mono.error(
                    new BusinessRuleViolationException(
                        "INSUFFICIENT_FUNDS",
                        "Available balance is too low"
                    )
                );
            }

            return paymentRepository.save(createPayment(command));
        });
}
~~~

Choosing between a result value and an exception depends on the contract. If the caller frequently branches on business decisions, an explicit result type is usually clearer and relies less on exceptions. If the operation cannot continue and the use case treats that as a failure, a typed exception can be appropriate.

## 4. Infrastructure Errors: A Technical Component Cannot Complete Its Work

Infrastructure errors occur when the application cannot interact normally with a technical resource or service.

Examples:

- The database or connection pool is temporarily unavailable.
- An HTTP client encounters a connection, DNS, or timeout error.
- A message broker refuses a connection or a consumer loses its session.
- A dependent service returns HTTP 503 or 429.
- A thread pool, memory, or resource limit is exhausted.
- TLS errors, endpoint misconfiguration, or service authentication failures.

Not all infrastructure errors are transient. Timeouts or connection resets may recover; invalid certificates, wrong credentials, or misconfigured endpoints generally will not resolve themselves on retry. Therefore, distinguish **transient** (potentially temporary) from **permanent/configuration** (requiring configuration or operational fixes).

| Situation | Retryable? | Conditions |
|---|---|---|
| Connection reset, transient network error | Possibly | Bounded attempts, backoff, jitter |
| HTTP 503 from a dependent service | Possibly | Respect `Retry-After` if present and overall deadline |
| HTTP 429 | Possibly | Rate-limit requests and honor server wait time |
| Timeout while reading data | Possibly | Request is safe to repeat and time budget remains |
| Invalid credentials or TLS config | Usually no | Requires fixing configuration or certificates |
| Incompatible database schema | Do not retry continuously | Requires schema deployment/fix |
| Out of memory or prolonged overload | Do not retry blindly | Requires load shedding or resource recovery |

An HTTP 404 is also not automatically an infrastructure error; it often carries business or request semantics. A database constraint error likewise must be interpreted according to the specific constraint and use case.

## 5. Designing an Error Taxonomy in Java

Dedicated exception classes can be built to preserve semantics across layers:

~~~java
abstract class ApplicationException extends RuntimeException {
    private final String code;

    protected ApplicationException(String code, String message, Throwable cause) {
        super(message, cause);
        this.code = code;
    }

    String code() {
        return code;
    }
}

final class InvalidDataException extends ApplicationException {
    InvalidDataException(String message) {
        super("INVALID_DATA", message, null);
    }
}

final class BusinessRuleException extends ApplicationException {
    BusinessRuleException(String code, String message) {
        super(code, message, null);
    }
}

final class DependencyUnavailableException extends ApplicationException {
    DependencyUnavailableException(String dependency, Throwable cause) {
        super("DEPENDENCY_UNAVAILABLE",
              dependency + " is unavailable",
              cause);
    }
}
~~~

Exception classes retain a stable error code for the system, a human-readable message, and the original cause when translated from library exceptions. Avoid putting sensitive information such as tokens, passwords, payment details, or queries containing personal data into messages/logs.

### Classifying Near the Error-Originating Boundary

For example, a client calling an inventory service can translate a technical library exception into an application error:

~~~java
Mono<Stock> loadStock(String sku) {
    return inventoryClient.fetchStock(sku)
        .onErrorMap(
            WebClientRequestException.class,
            error -> new DependencyUnavailableException("inventory", error)
        );
}
~~~

`onErrorMap` translates the error flowing through the pipeline into a meaningful application error type while keeping the original exception as the cause. Do not translate every exception into `DependencyUnavailableException`: a payload decoding error may be a data error, while a 4xx error may be a business rejection or request error.

If the library emits multiple error types, classify conditionally:

~~~java
Mono<Stock> loadStock(String sku) {
    return inventoryClient.fetchStock(sku)
        .onErrorMap(error -> {
            if (error instanceof WebClientRequestException) {
                return new DependencyUnavailableException("inventory", error);
            }

            if (error instanceof DecodingException) {
                return new InvalidDataException("Inventory response is malformed");
            }

            return error;
        });
}
~~~

This is only an illustrative example. In a real application, a decoding error might need a dedicated exception preserving the cause; the `InvalidDataException` class above simplifies the constructor to highlight classification. Keep sufficient technical details for internal logs, but return only safe details to the caller.

## 6. The `onError` Signal and Handling It in Reactor

Reactive Streams defines three main signals from Publisher to Subscriber: `onNext`, `onError`, and `onComplete`. `onError` is a terminal signal; once a Publisher emits an error, it does not emit further elements on that subscription.

Reactor provides operators to observe, transform, or recover from errors:

| Operator | Role | When to Use |
|---|---|---|
| `doOnError` | Observe an error without replacing it | Recording metrics, logs, tracing |
| `onErrorMap` | Transform an exception into another exception | Normalizing errors at layer boundaries |
| `onErrorResume` | Switch to an alternative Publisher | Fallbacks or mapping an error into a result |
| `onErrorReturn` | Return a fallback value | Truly valid default values |
| `retryWhen` | Resubscribe when an error matches a condition | Transient errors and safe-to-repeat operations |

Example combining observation and normalization:

~~~java
Mono<Customer> customer =
    customerRepository.findById(customerId)
        .doOnError(error -> metrics.recordRepositoryFailure())
        .onErrorMap(
            DataAccessResourceFailureException.class,
            error -> new DependencyUnavailableException("customer-db", error)
        );
~~~

`doOnError` is placed before `onErrorMap`, so it observes the repository exception. If metrics per normalized error type are needed, another observation callback can be placed after `onErrorMap`.

Do not use `doOnError` for recovery. This callback only runs as the error passes through; it does not turn the error into a value or allow the pipeline to continue.

## 7. Choosing Recovery by Error Type

A sound recovery policy must be based on error type, safety when repeated, and caller requirements.

### Data Errors: Reject or Quarantine

For malformed payloads, retrying with the same data is usually pointless. You can return a validation error at the API or route corrupted messages to a dead-letter queue (DLQ) for later inspection:

~~~java
Mono<Order> createOrder(CreateOrderRequest request) {
    return validate(request)
        .flatMap(orderService::create);
}
~~~

If validation fails, the pipeline terminates before calling the order-creation service. For message consumers, record the message ID, error code, and safe diagnostic information before acking or routing to a DLQ according to broker semantics. Never silently drop important messages.

### Business Errors: Return a Meaningful Outcome

If rejection is an expected outcome, return a result type such as `PaymentDecision.Rejected`. If using exceptions, map them into an appropriate response at the API layer:

~~~java
Mono<ServerResponse> handlePayment(PaymentCommand command) {
    return paymentService.authorize(command)
        .flatMap(result ->
            ServerResponse.ok().bodyValue(result)
        )
        .onErrorResume(BusinessRuleException.class, error ->
            ServerResponse.unprocessableEntity()
                .bodyValue(Map.of(
                    "code", error.code(),
                    "message", error.getMessage()
                ))
        );
}
~~~

The specific HTTP status code depends on the API contract. For example, invalid data may be 400 or 422; a missing resource may be 404; a state conflict may be 409. Stay consistent and never leak raw internal exceptions to clients.

### Transient Infrastructure Errors: Bounded Retry or Fallback

For transient network errors, you can retry with backoff:

~~~java
Mono<Stock> stock =
    Mono.defer(() -> inventoryClient.fetchStock(sku))
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(100))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(DependencyUnavailableException.class::isInstance)
        );
~~~

In this example, there are at most three retries after the initial attempt. The wait interval grows exponentially, with a maximum cap and jitter to reduce the risk of multiple clients retrying at the same instant. Only errors classified as dependency unavailable are retried.

If a backup source has suitable data, conditional `onErrorResume` can be used:

~~~java
Mono<Stock> stock =
    inventoryClient.fetchStock(sku)
        .onErrorResume(
            DependencyUnavailableException.class,
            error -> stockCache.findRecent(sku)
        );
~~~

Fallbacks must be evaluated for data freshness and accuracy. Stale cached data may be suitable for display, but unsuitable for deciding whether to sell the last item in stock.

## 8. Retry Is Not a Universal Fix for Every Error

Retry resubscribes to the source Publisher. If the source performs side effects, each attempt may repeat the operation. Therefore, before retrying, answer:

- Is the error likely transient?
- Is the operation idempotent?
- Could the server have committed before the client received a timeout?
- Do the retry count and backoff fit within the request deadline?
- Will retries amplify load on an already overloaded service?

Do not retry data errors like invalid JSON, business errors like insufficient balance or invalid state, or configuration errors like invalid credentials. Retry may fit connection resets or transient 503 errors, but it must be bounded.

For write operations, use a stable idempotency key for the same command across retries. If idempotency cannot be guaranteed, query state before resending or let a reconciliation workflow resolve ambiguous outcomes.

## 9. Errors in `Flux`: Stop the Whole Stream or Handle Per Element?

With `Flux`, an unhandled error normally terminates the entire subscription. Suppose a source contains multiple records:

~~~java
Flux<EnrichedOrder> enriched =
    orders.flatMap(order ->
        enrichmentService.enrich(order)
    );
~~~

If one order's inner Publisher emits an error, that error can terminate the resulting stream and the remaining inner Publishers managed by the operator may be cancelled. This is appropriate if one failure invalidates the entire batch, but not if each record is independent and other records should continue processing.

To isolate errors per element, place recovery inside the mapper:

~~~java
Flux<ProcessingOutcome> outcomes =
    orders.flatMap(order ->
        enrichmentService.enrich(order)
            .map(ProcessingOutcome::success)
            .onErrorResume(error ->
                Mono.just(ProcessingOutcome.failure(order.id(), classify(error)))
            ),
        16
    );
~~~

Each order's error is turned into a failure outcome; other orders continue. `classify(error)` should return a safe, stable error code without putting stack traces or sensitive data into business outcomes.

If sequential processing is needed, use `concatMap` with recovery inside the mapper. Once an errored inner Publisher is converted into a result value and completes normally, the operator proceeds to the next element.

Do not use `onErrorContinue` as a generic way to skip errors. Its behavior depends on upstream operator support and can make it hard to tell which elements were skipped. Per-element recovery with `onErrorResume` is usually clearer.

## 10. Preserving Error Context Across Layers

When an error is translated across layers, do not lose the root cause. For example, the repository layer may throw a driver exception, the application layer translates it into `DependencyUnavailableException`, and the API layer maps it to a 503 response. The cause chain helps operators trace the original technical failure.

~~~java
Mono<Profile> loadProfile(String id) {
    return profileRepository.findById(id)
        .onErrorMap(error ->
            new DependencyUnavailableException("profile-db", error)
        );
}
~~~

At the HTTP boundary, return only an appropriate code and message to the client:

~~~java
Mono<ServerResponse> handleProfile(String id) {
    return profileService.loadProfile(id)
        .flatMap(profile ->
            ServerResponse.ok().bodyValue(profile)
        )
        .onErrorResume(DependencyUnavailableException.class, error ->
            ServerResponse.status(HttpStatus.SERVICE_UNAVAILABLE)
                .bodyValue(Map.of(
                    "code", error.code(),
                    "message", "Profile service is temporarily unavailable"
                ))
        );
}
~~~

Internal logs can capture the exception along with its cause, trace ID, and involved dependency. Do not return raw `error.getMessage()` from driver or HTTP client exceptions externally, as it may expose hosts, queries, credentials, or sensitive data.

An error should carry useful diagnostic information:

- A stable error code for callers and dashboards to categorize failures.
- The error category and involved dependency.
- A correlation/trace ID to link logs across services.
- The original cause for technical investigation.
- A business ID or message ID if safely loggable.

## 11. Testing Classification and Recovery

`StepVerifier` allows verifying error signals, exception types, fallbacks, and continuation behavior in streams.

### Testing Data Errors

~~~java
Mono<Order> invalidOrder =
    Mono.defer(() -> validate(new CreateOrderRequest(null, List.of())));

StepVerifier.create(invalidOrder)
    .expectError(InvalidDataException.class)
    .verify();
~~~

The test verifies that invalid data terminates with the designed error type. You can also assert the error code or list of violations.

### Testing Business Errors

~~~java
Mono<Receipt> rejected =
    Mono.error(new BusinessRuleException(
        "INSUFFICIENT_FUNDS",
        "Available balance is too low"
    ));

StepVerifier.create(rejected)
    .expectErrorSatisfies(error -> {
        assertThat(error).isInstanceOf(BusinessRuleException.class);
        assertThat(((BusinessRuleException) error).code())
            .isEqualTo("INSUFFICIENT_FUNDS");
    })
    .verify();
~~~

The test confirms that the business error retains a stable code so the API layer can map the response accurately.

### Testing Retries for Transient Infrastructure Errors

~~~java
AtomicInteger attempts = new AtomicInteger();

Mono<String> source =
    Mono.defer(() -> {
        if (attempts.incrementAndGet() < 3) {
            return Mono.error(
                new DependencyUnavailableException("inventory", null)
            );
        }

        return Mono.just("available");
    });

StepVerifier.withVirtualTime(() ->
        source.retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .filter(DependencyUnavailableException.class::isInstance)
        )
    )
    .thenAwait(Duration.ofSeconds(1))
    .expectNext("available")
    .verifyComplete();

assertThat(attempts.get()).isEqualTo(3);
~~~

The source fails twice and succeeds on the third attempt. Virtual time allows testing backoff without waiting in real time. In real tests, create the Publisher inside the `withVirtualTime` supplier when the virtual scheduler needs to be installed before assembling time-based operators.

### Testing Per-Element Error Isolation

~~~java
Flux<ProcessingOutcome> outcomes =
    Flux.just("valid-1", "invalid", "valid-2")
        .flatMap(value ->
            process(value)
                .map(ProcessingOutcome::success)
                .onErrorResume(error ->
                    Mono.just(ProcessingOutcome.failure(value, classify(error)))
                )
        );

StepVerifier.create(outcomes)
    .expectNextMatches(ProcessingOutcome::isSuccess)
    .expectNextMatches(ProcessingOutcome::isFailure)
    .expectNextMatches(ProcessingOutcome::isSuccess)
    .verifyComplete();
~~~

The test confirms that an element's error is represented as a failure outcome and subsequent elements are still processed. With `flatMap`, emission order may differ from the source; if a test needs to assert input order, use an appropriate synchronous source or `concatMap`.

## 12. Common Misconceptions

- **Every exception is an infrastructure error:** an exception is only a technical representation; examine its actual semantics and cause.
- **Data errors can be retried:** resending the same malformed payload usually yields the same result; the caller must fix the data or the message must be quarantined.
- **Business errors are system errors:** rejection due to insufficient balance or invalid state may be an expected business outcome.
- **Database errors are always infrastructure errors:** a unique constraint violation may indicate a business conflict; a schema mismatch may be a deployment or data error.
- **HTTP 5xx is always safe to retry:** some 5xx errors occur after the server has performed side effects; idempotency and contract-based classification are required.
- **`doOnError` recovers the pipeline:** it only observes the error; use `onErrorResume` or another recovery operator to replace the stream.
- **An error in `Flux` affects only one element:** by default, `onError` terminates the subscription; to isolate it, place recovery inside the mapper.
- **Fallback is always better than reporting an error:** falling back to stale data or a wrong default value can cause dangerous business decisions.
- **Translating exceptions into a generic error is enough:** preserving the error code, cause, and context helps layers handle failures properly and aids operational debugging.

## 13. Practice Exercise

A consumer receives order-creation messages. During processing, the system may encounter three situations:

1. A message has malformed JSON or is missing `customerId`.
2. The data is well-formed, but the customer is blocked and cannot create orders.
3. The customer service is temporarily unreachable.

Design a policy:

1. Classify each case as a data error, business error, or infrastructure error.
2. Which case should return a validation error, and which should return a business rejection outcome?
3. Which case can be retried? What limits and backoff should apply?
4. If a data-error message cannot be processed, when should it be recorded and sent to the DLQ?
5. If the consumer processes a batch with `Flux.flatMap`, how do you prevent one message's error from accidentally terminating the whole batch?
6. What information should be recorded in logs/metrics for investigation without exposing sensitive data?
7. If the customer service times out, how do you determine whether the order-creation request can be retried safely?

**Hint:** malformed messages need to be quarantined or sent to a DLQ; a blocked customer is a business rejection outcome and should not be retried with the same data; transient connection errors can be retried with bounds if the operation is safe to repeat. For batches, place recovery inside the mapper per message and model success/failure outcomes explicitly. For write operations, use an idempotency key or reconcile state before retrying.

## Conclusion

Data errors indicate that input or records do not meet the contract; business errors indicate that a request cannot be accepted under domain rules; infrastructure errors indicate that a technical component cannot complete its work. Although all three can surface as `onError`, the right policies differ: fix or quarantine data, return a meaningful business decision, or retry/fall back on recoverable infrastructure errors. In Reactor, normalize errors with `onErrorMap`, conditionally recover with `onErrorResume`, observe with `doOnError`, and isolate per-element errors at the right place in `Flux`. Preserve the cause, error code, and necessary context, then test every branch with `StepVerifier` so pipelines stay predictable and safe to operate.
