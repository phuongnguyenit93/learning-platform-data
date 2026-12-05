# Propagating Reactor Errors and Mapping Them to OSB Responses

In a Spring Cloud service broker, handlers typically return a Reactor `Mono` to represent reactive processing results. When a provision, update, bind, or deprovision operation fails, errors can originate from validation, instance state, the broker database, the provider API, or the Reactor pipeline itself. The broker must propagate the error across layers while preserving the business cause, and then translate it into an HTTP response that conforms to the Open Service Broker API (OSB API) contract.

Two distinct responsibilities must be separated. Reactor represents errors with an `onError` signal inside a publisher. The OSB API represents errors at the protocol level using HTTP statuses and structured error responses. A `Mono` emitting an error signal does not automatically decide whether the platform receives HTTP 400, 404, 409, 422, or 5xx. The application needs clear error classification and mapping rules; Spring Cloud Open Service Broker provides error-handling mechanisms depending on the library version, but the broker still has to throw the right exception types and preserve the necessary business context.

This lesson explains how Reactor propagates errors, how to use error-handling operators, how to classify business and provider errors, how to map them to OSB responses, and key differences between synchronous errors and asynchronous operation errors.

## 1. Two Error Layers in a Service Broker

An OSB request flows through multiple layers. For example, suppose the platform requests provisioning a PostgreSQL instance:

1. The HTTP request arrives at the OSB endpoint.
2. The framework deserializes the request into a request model.
3. The handler or application service validates the service ID, plan ID, tenant, and parameters.
4. The broker persists instance and operation state.
5. The provider adapter calls the provider API.
6. The broker builds a response or accepts an asynchronous operation.

Errors can occur at any step. Reactor is responsible for propagating the error signal inside the pipeline; the protocol layer converts that error into an HTTP response the platform understands.

~~~mermaid
flowchart TD
    A[OSB HTTP request] --> B[Framework and handler]
    B --> C[Application service]
    C --> D[Repository / quota / state]
    C --> E[Provider adapter]
    D --> F{Any error?}
    E --> F
    F -->|No| G[Success response]
    F -->|Yes| H[Reactor onError]
    H --> I[Business error classification]
    I --> J[OSB error mapping]
    J --> K[HTTP status and error response]
~~~

The two layers have different goals:

- Reactor needs to preserve errors through the processing chain so the subscriber or framework receives them.
- OSB needs appropriate error codes and HTTP statuses so the platform can decide whether to fix the request, retry, or stop the operation.

Never return HTTP 200 with an error-describing object simply because the Reactor pipeline completed with a value. That causes the platform to treat the request as successful.

## 2. Reactor Represents Errors with the `onError` Signal

A `Mono` can emit at most one value and complete, complete without a value, or emit an error. Errors are propagated as an `onError` signal.

Example:

~~~java
Mono<String> success =
        Mono.just("ready");

Mono<String> empty =
        Mono.empty();

Mono<String> failure =
        Mono.error(new IllegalStateException("provider unavailable"));
~~~

The three cases have different meanings:

| Publisher | Signal | Meaning |
|---|---|---|
| `Mono.just(value)` | `onNext` then `onComplete` | Result present |
| `Mono.empty()` | `onComplete` | No result |
| `Mono.error(error)` | `onError` | Processing failed |

`Mono.empty` does not automatically mean an error. If a repository returns `Mono.empty` when a service instance is not found, the broker must translate that situation into an appropriate business error instead of letting the endpoint complete with no response.

Example:

~~~java
return instanceRepository.findById(instanceId)
        .switchIfEmpty(Mono.error(
                new InstanceNotFoundException(instanceId)));
~~~

`switchIfEmpty` replaces the empty publisher with an error publisher. The error then propagates through the same reactive pipeline.

## 3. Errors Thrown Inside the Pipeline vs. While Building the Pipeline

Errors can arise while the pipeline is executing, such as inside `map`, `flatMap`, or provider calls. Reactor converts exceptions thrown inside operators into `onError` signals.

~~~java
return repository.findById(instanceId)
        .map(instance -> {
            if (!instance.isActive()) {
                throw new InstanceStateException(
                        "Instance is not active");
            }
            return instance;
        });
~~~

If the instance is not in the `ACTIVE` state, the exception is emitted as `onError` and travels to the subscriber or error handler.

However, a method can throw a synchronous exception before returning a `Mono`:

~~~java
public Mono<Result> execute(Command command) {
    validateCommandSynchronously(command);
    return providerClient.execute(command);
}
~~~

If `validateCommandSynchronously` throws, the method never returns a publisher. The error escapes at method invocation time. The web framework may still handle the synchronous exception through its own mechanism, but if you want consistent error handling inside the reactive pipeline, wrap it with `Mono.defer`:

~~~java
public Mono<Result> execute(Command command) {
    return Mono.defer(() -> {
        validateCommandSynchronously(command);
        return providerClient.execute(command);
    });
}
~~~

`Mono.defer` delays invoking the supplier until subscription time. Exceptions thrown inside the supplier are converted into `onError`. This is useful when pipeline construction may perform validation or call methods that throw exceptions.

## 4. Common Error-Handling Operators

Reactor provides several operators for different purposes. Choose the right operator so you do not inadvertently turn an error into a success.

### 4.1. `onErrorMap` — Transforming the Error Type

`onErrorMap` translates one error into another. It is the right tool for turning technical exceptions into business or standardized exceptions.

~~~java
return providerClient.createDatabase(command)
        .onErrorMap(
                ProviderAuthenticationException.class,
                error -> new ProviderAccessException(
                        "Broker cannot access the provider",
                        error));
~~~

Keep the original error as the cause to aid internal troubleshooting. Public messages should not leak raw provider response bodies or credentials.

Do not use `onErrorMap` to collapse every failure into the same generic `RuntimeException` when the broker needs to distinguish validation, quota, conflict, and transient errors.

### 4.2. `onErrorResume` — Switching to a Fallback Publisher

`onErrorResume` handles an error by switching to another publisher. Use it when there is a valid fallback or when a compensation step is required.

~~~java
return cacheClient.getResource(resourceId)
        .onErrorResume(CacheUnavailableException.class,
                error -> databaseClient.getResource(resourceId));
~~~

Fallbacks should be used only when business semantics allow. For instance, do not switch to a different provider to create a new database just because the current provider timed out, since the resource at the first provider may already have been created.

If the error cannot be recovered via fallback, propagate the error onward:

~~~java
return providerClient.create(command)
        .onErrorResume(error -> {
            if (isRecoverable(error)) {
                return recoveryService.recover(command, error);
            }
            return Mono.error(error);
        });
~~~

### 4.3. `doOnError` — Observing Errors Without Replacing Them

`doOnError` performs side effects such as logging or incrementing metrics. It does not consume the error or alter the error signal.

~~~java
return providerClient.create(command)
        .doOnError(error ->
                metrics.recordProviderFailure("create", error));
~~~

After `doOnError`, the error continues downstream. Do not treat `doOnError` as if it has converted the error into an OSB response.

Logs should include the correlation ID, operation ID, and provider key. Never log full request/response payloads if they could contain secrets.

### 4.4. `onErrorReturn` — Returning a Default Value

`onErrorReturn` replaces an error with a static value. This is suitable for certain read queries with safe defaults, but dangerous in lifecycle operations.

~~~java
return healthClient.checkProvider()
        .onErrorReturn(ProviderHealth.unavailable());
~~~

The example above can be appropriate because an unavailable health status is a well-defined business result. However, never use `onErrorReturn` to return an empty `ProvisionResponse` when provider creation fails. The platform could interpret the operation as successful.

### 4.5. `retryWhen` — Conditional Retries

`retryWhen` resubscribes to the publisher when an error satisfies a retry predicate. For commands with side effects such as create or delete, retry only when the operation is idempotent or when the previous attempt's outcome can be determined with certainty.

~~~java
return providerClient.getOperation(operationId)
        .retryWhen(
                Retry.backoff(3, Duration.ofSeconds(1))
                        .filter(this::isTransientProviderError));
~~~

This example is better suited to status queries that can be safely repeated. For resource creation, use an idempotency key or perform a lookup/reconciliation before retrying.

Operator ordering matters. Retries should apply to technical errors the broker classifies as retryable; after retries are exhausted, the error is normalized and forwarded to the OSB layer.

### 4.6. `onErrorComplete` — Completing Without Reporting an Error

`onErrorComplete` replaces `onError` with `onComplete`. This can be useful for best-effort tasks, but it is unsuitable for OSB operations whose outcomes must be known.

Never use `onErrorComplete` to hide provision, update, bind, or deprovision failures. If the broker completes the publisher without a response, the framework may return an empty result or another technical error while the original cause is lost.

## 5. Do Not Confuse `onError` with `Mono.empty`

A common mistake is using `Mono.empty` when an instance is not found:

~~~java
return repository.findById(instanceId)
        .flatMap(this::deprovision);
~~~

If the instance is not found, the pipeline completes empty. There is no exception for the OSB error mapper to process. Depending on the endpoint and framework, the outcome may not be the desired response.

Turn a missing record into an explicit error:

~~~java
return repository.findById(instanceId)
        .switchIfEmpty(Mono.error(
                new InstanceNotFoundException(instanceId)))
        .flatMap(this::deprovision);
~~~

Similarly, a provider API may return a `204` response with no body. The adapter must decide whether that represents a valid empty success or missing required data. Never blindly treat every bodyless response as either an error or a success; rely on the provider API contract.

## 6. Classifying Errors by Source and Business Meaning

A service broker should have a shared error taxonomy applied consistently across all handlers and provider adapters.

Example:

~~~java
public enum BrokerFailureKind {
    INVALID_REQUEST,
    UNAUTHENTICATED,
    FORBIDDEN,
    INSTANCE_NOT_FOUND,
    BINDING_NOT_FOUND,
    CONFLICT,
    QUOTA_EXCEEDED,
    UNSUPPORTED,
    ASYNC_REQUIRED,
    PROVIDER_UNAVAILABLE,
    PROVIDER_TIMEOUT_UNKNOWN,
    PROVIDER_REJECTED,
    INTERNAL
}
~~~

Errors can be categorized by source:

| Source | Example | Failure kind to represent |
|---|---|---|
| Request validation | Missing service ID, plan ID, or invalid parameters | `INVALID_REQUEST` |
| Authentication | Invalid platform credentials | `UNAUTHENTICATED` |
| Authorization | Tenant not allowed to operate on the instance | `FORBIDDEN` |
| Broker state | Instance missing or conflicting operation in progress | `INSTANCE_NOT_FOUND` / `CONFLICT` |
| Quota | Tenant quota exhausted | `QUOTA_EXCEEDED` |
| Capability | Service does not support binding or updates | `UNSUPPORTED` |
| Provider | Provider returns transient error or rejects request | `PROVIDER_UNAVAILABLE` / `PROVIDER_REJECTED` |
| Network | Timeout after provider may have received the command | `PROVIDER_TIMEOUT_UNKNOWN` |
| Application | Unexpected failure | `INTERNAL` |

Semantic classification helps the broker decide whether to retry, return a client error, or alert operations. Do not classify solely by Java exception class or raw provider HTTP status.

## 7. Designing Business Exceptions

You can create a shared exception carrying the failure kind, internal error code, and root cause:

~~~java
public class BrokerOperationException extends RuntimeException {

    private final BrokerFailureKind kind;
    private final String errorCode;
    private final boolean retryable;

    public BrokerOperationException(
            BrokerFailureKind kind,
            String errorCode,
            boolean retryable,
            String safeMessage,
            Throwable cause) {
        super(safeMessage, cause);
        this.kind = kind;
        this.errorCode = errorCode;
        this.retryable = retryable;
    }

    public BrokerFailureKind kind() {
        return kind;
    }

    public String errorCode() {
        return errorCode;
    }

    public boolean retryable() {
        return retryable;
    }
}
~~~

Application services can emit specific errors:

~~~java
return quotaService.reserve(command)
        .switchIfEmpty(Mono.error(
                new BrokerOperationException(
                        BrokerFailureKind.QUOTA_EXCEEDED,
                        "TENANT_QUOTA_EXCEEDED",
                        false,
                        "Tenant quota is exhausted",
                        null)));
~~~

This example assumes `quotaService` signals inability to reserve with `Mono.empty`. A project might choose to return a `Result` type or throw an exception directly; what matters is that errors are standardized and never lost as they traverse the pipeline.

Avoid embedding HTTP status codes directly into every business exception if you want to keep the domain independent of the transport protocol. An OSB error mapper layer can translate `BrokerFailureKind` into the exception or response types supported by the framework.

## 8. Mapping Errors to the OSB Contract

OSB error responses have a machine-readable structure, typically containing `error` and `description` fields. Illustrative example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json
~~~

~~~json
{
  "error": "Conflict",
  "description": "A conflicting operation is already in progress"
}
~~~

The HTTP status indicates the protocol-level outcome category. The `error` field gives an error code for clients or operators to recognize; `description` provides a brief explanation.

Common status groups:

| HTTP status | Typical usage |
|---|---|
| `400 Bad Request` | Invalid request or missing required data |
| `401 Unauthorized` | Broker client authentication failed |
| `403 Forbidden` | Client authenticated but lacks permission |
| `404 Not Found` | Resource or endpoint does not exist under the applicable semantics |
| `409 Conflict` | Current state conflicts with the operation |
| `410 Gone` | Resource was deleted or no longer exists under the endpoint's semantics |
| `422 Unprocessable Entity` | Request is syntactically valid but cannot be processed under OSB conditions, e.g. asynchronous operation not accepted by client |
| `500 Internal Server Error` | Unexpected internal failure |
| `502 Bad Gateway` | Broker received an invalid response from a dependency or provider per the application's gateway policy |
| `503 Service Unavailable` | Broker or dependency temporarily unavailable |
| `504 Gateway Timeout` | Dependency did not respond within the time limit |

This table is a classification guide and does not replace specific rules of the OSB API specification version. Some conditions have dedicated error codes and statuses defined in the spec; follow the exact contract supported by the framework and platform.

In particular, never copy HTTP statuses mechanically from a provider. For example, a provider returning 404 because a provider-side resource is missing may indicate drifted mapping while the platform is operating on a valid service instance. The broker must interpret errors in business terms before returning an OSB error.

## 9. Using Spring Cloud Open Service Broker's Exception Mechanisms

Spring Cloud Open Service Broker provides abstractions and handling for OSB requests and responses. Library versions may provide specialized exceptions for cases such as instance not found, binding not found, invalid request, or broker unavailable.

When implementing:

1. Check the framework version in use and its supported exception and response models.
2. Prefer throwing a framework exception when it accurately expresses the OSB error.
3. For domain-specific or provider errors, use an adapter layer to translate into the corresponding framework exception.
4. Let the framework perform response serialization and HTTP status mapping according to its contract.
5. Add custom exception handlers only for cases not covered by the framework, and verify they do not conflict with the default handlers.

Do not assume every framework version shares the same class names, constructors, or mapping rules. Check the API docs of the exact release you use. Avoid writing a global `WebExceptionHandler` that turns every exception into 500; that can override default OSB handling and strip error semantics.

An adapter conceptually looks like this:

~~~java
public RuntimeException toFrameworkException(
        BrokerOperationException failure) {

    return switch (failure.kind()) {
        case INVALID_REQUEST ->
                frameworkErrors.badRequest(failure);
        case INSTANCE_NOT_FOUND ->
                frameworkErrors.instanceNotFound(failure);
        case BINDING_NOT_FOUND ->
                frameworkErrors.bindingNotFound(failure);
        case CONFLICT, QUOTA_EXCEEDED ->
                frameworkErrors.conflict(failure);
        case PROVIDER_UNAVAILABLE ->
                frameworkErrors.serviceUnavailable(failure);
        default ->
                frameworkErrors.internalError(failure);
    };
}
~~~

`frameworkErrors` here is an illustrative application facade, not a built-in library API. Its purpose is to centralize classification logic rather than letting each handler pick HTTP statuses independently.

## 10. Mapping Errors per OSB Operation

The same technical error can carry different meanings depending on the operation. Consider both the endpoint and current state.

| Operation | Scenario | Broker handling |
|---|---|---|
| Catalog | Invalid catalog configuration | Do not publish a broken catalog; report internal error and log safely |
| Provision | Unsupported Plan ID | Return appropriate OSB request error |
| Provision | Instance ID already exists with different parameters | Handle conflict/idempotency |
| Provision | Provider temporarily unavailable | Conditional retry or return transient error |
| Update | Instance does not exist | Return error per endpoint semantics |
| Update | Another update is in progress for the instance | Return conflict or join same operation if it is a retry |
| Bind | Service is not bindable | Reject according to capabilities and contract |
| Bind | Instance is not yet ACTIVE | Return appropriate state or conflict error |
| Unbind | Binding does not exist | Handle per unbind semantics and framework contract |
| Deprovision | Provider times out after delete was sent | Outcome unknown; reconcile before retrying |

Do not return the same response for every error just to simplify code. The platform must be able to distinguish invalid requests, insufficient permissions, state conflicts, and dependency failures to take proper action.

## 11. Handling Provider Errors in Adapters

Provider adapters should translate SDK-specific or HTTP client errors into shared failure types. For example, when a provider returns HTTP 429, 503, or times out:

~~~java
return providerClient.createResource(command)
        .onErrorMap(ProviderHttpException.class, error -> {
            if (error.statusCode() == 429) {
                return new BrokerOperationException(
                        BrokerFailureKind.PROVIDER_UNAVAILABLE,
                        "PROVIDER_RATE_LIMITED",
                        true,
                        "Provider rate limit was reached",
                        error);
            }

            if (error.statusCode() >= 500) {
                return new BrokerOperationException(
                        BrokerFailureKind.PROVIDER_UNAVAILABLE,
                        "PROVIDER_TEMPORARY_FAILURE",
                        true,
                        "Provider is temporarily unavailable",
                        error);
            }

            return new BrokerOperationException(
                    BrokerFailureKind.PROVIDER_REJECTED,
                    "PROVIDER_REQUEST_REJECTED",
                    false,
                    "Provider rejected the operation",
                    error);
        });
~~~

This example illustrates only basic classification. Handle 401/403, 404, 409, and timeouts explicitly. Not every 5xx error is safe to retry for a resource creation request; require an idempotency key or state lookup before retrying.

If a provider times out after accepting a create command, the broker cannot be certain whether the resource was created. Represent an `UNKNOWN` state, keep the operation pending reconciliation, and avoid returning an error in a way that prompts the platform to create an unintended duplicate instance.

## 12. Retry Before or After Error Normalization?

Operator order determines which error type `retryWhen` observes.

One approach is to classify provider errors first, and then retry only errors flagged as retryable:

~~~java
return providerClient.getResource(resourceId)
        .onErrorMap(providerErrorMapper::toBrokerException)
        .retryWhen(
                Retry.backoff(3, Duration.ofSeconds(1))
                        .filter(error ->
                                error instanceof BrokerOperationException
                                && ((BrokerOperationException) error)
                                        .retryable()));
~~~

On Java versions supporting pattern matching, the filter can be written more concisely. The example uses standard syntax for broad compatibility.

Do not retry validation, authentication, or authorization errors. Bound retries to transient errors and use exponential backoff with jitter. For operations with side effects, retry only when idempotency is guaranteed.

Once retries are exhausted, the final error continues downstream. The application layer or OSB mapper can turn it into a protocol response or mark the operation failed.

Do not add an `onErrorResume` returning success after retries merely to avoid surfacing errors. If the provider still fails, the broker must report the true state.

## 13. Preserving Root Causes Without Exposing Internal Details

The exception chain should preserve the `cause` for internal logs and traces. However, the `description` returned to the platform must be safe.

Internal errors may contain sensitive details such as:

- Provider hostnames and endpoints.
- Account or project names.
- Request/response bodies.
- SDK stack traces.
- Credentials or tokens.
- Database queries.
- Information about other tenants.

Never include such data in OSB error responses. Use a short error code and a correlation ID instead:

~~~json
{
  "error": "ServiceUnavailable",
  "description": "Provider is temporarily unavailable. Reference: op-9c21"
}
~~~

The correlation ID should allow operators with access to locate internal logs. Never use `description` as a vehicle for stack traces.

Logs should record the original exception at an appropriate level with redaction applied. Never log passwords, access tokens, private keys, or connection strings containing credentials. Also avoid revealing the existence of another tenant's instance through overly detailed error message differences.

## 14. Synchronous Errors vs. Asynchronous Operation Errors

This is a critical distinction in the OSB API.

For synchronous operations, the broker has not yet returned the final response to the initial request. If the pipeline fails, the error can be converted into an HTTP error response for that request.

For asynchronous operations, the broker has already returned HTTP `202 Accepted` and an operation ID. The initial request succeeded at the acceptance stage. If the worker fails later, the broker cannot retroactively replace the `202` response with HTTP `500` on the finished request.

When a worker fails:

1. Record the operation state as `FAILED`.
2. Persist a safe error code and description.
3. Update instance state according to recovery rules.
4. Return `state: failed` from the `last_operation` endpoint.
5. The platform reads the outcome and decides whether to retry or request intervention.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant W as Worker
    participant V as Provider
    P->>B: Provision request
    B->>B: Persist ACCEPTED operation
    B-->>P: 202 Accepted + operation ID
    W->>V: Create resource
    V--xW: Provider failure
    W->>B: Persist FAILED operation
    P->>B: GET last_operation
    B-->>P: state = failed
~~~

Never convert a post-202 worker failure into an HTTP error response for an already-completed request. Failure status must be communicated through `last_operation` per the OSB contract.

Also distinguish errors when the platform calls `last_operation` itself — such as an unknown operation ID — from an existing operation whose state is `failed`. The first is a query request error; the second is the business outcome of the prior operation.

## 15. Never Lose Errors in Background Workers

When a broker uses a queue or executor to process operations after returning `202`, errors in the worker are no longer attached to the original request's subscription. The worker must catch and persist the outcome itself.

~~~java
public Mono<Void> executeOperation(String operationId) {
    return operationService.load(operationId)
            .flatMap(operation ->
                    providerAdapter.execute(operation.command()))
            .flatMap(result ->
                    operationService.markSucceeded(
                            operationId, result))
            .onErrorResume(error ->
                    operationService.markFailed(
                            operationId,
                            errorMapper.toSafeFailure(error)));
}
~~~

This illustrative example shows the worker converting failures into a `FAILED` state in the operation store. If persisting the `FAILED` state itself fails, never silently ignore it. Allow the message to be retried or routed to a dead-letter/recovery flow per policy.

Do not use `doOnError` merely to log and consider the worker done. If a queue message is acknowledged while the operation record remains un-updated, the platform may poll indefinitely without ever learning the outcome.

## 16. Cancellation Does Not Mean Rollback

In WebFlux, a client closing the connection or hitting a timeout can cause the subscription to be canceled. Cancellation is a reactive stream control signal, not a rollback transaction for external systems.

For example, suppose the provider created a database, but the platform closed the connection before the broker sent the response. The broker cannot assume the database was deleted. It must inspect provider state and mappings before retrying.

For durably accepted operations that returned `202`, the worker must have a lifecycle independent of the HTTP subscription. If the platform disconnects during polling, work already accepted by the broker must not be lost.

You can use `doFinally` to observe `complete`, `error`, or `cancel` signals, but do not automatically release quota or delete resources merely because a request was canceled. Compensation actions must be driven by the state machine and actual provider state.

## 17. Error Handling at the Handler Layer and Global Exception Handlers

There should be a centralized place to convert business errors into exceptions or responses supported by Spring Cloud Open Service Broker.

You can organize this in layers:

- Provider adapters normalize SDK errors.
- Application services emit business errors.
- Error mappers translate `BrokerFailureKind` into matching framework exceptions.
- The OSB framework handles response serialization and HTTP status codes.
- Global exception handlers cover only errors outside the default mechanism, after verifying they do not override the OSB contract.

Do not place a catch-all in every handler that returns a fake success response. Likewise, do not catch `Throwable` and turn everything into 400, since internal errors or provider outages are not client request errors.

If using `@ControllerAdvice` or `WebExceptionHandler`, check ordering precedence and scope. A global handler can intercept exceptions ahead of the framework's OSB mechanism, producing responses missing the `error` field or returning the wrong status.

In systems hosting multiple endpoint groups, restrict custom handlers to specific routes or exception types. Test actual HTTP responses, not merely thrown exceptions in unit tests.

## 18. Testing Error Mapping

Tests should cover both Reactor signals and final HTTP responses.

| Test case | Expected verification |
|---|---|
| `Mono.error` from validation | Translated to the appropriate request error |
| Repository `Mono.empty` | Translated to a not-found error where business rules require |
| Provider `429` | Classified as rate limit with bounded retry |
| Provider timeout with unknown outcome | No duplicate side effects; operation flagged for reconciliation |
| Authentication failure | Not retried indefinitely and credentials not leaked |
| Instance has another operation in progress | Appropriate conflict response |
| Worker fails after `202` | `last_operation` returns `failed` |
| `last_operation` cannot find ID | Query request receives appropriate error |
| Client cancels | Resources or quota are not released erroneously |
| Unexpected exception | Returns safe 5xx error with correlation ID |

Pipeline test example:

~~~java
StepVerifier.create(service.execute(command))
        .expectErrorMatches(error ->
                error instanceof BrokerOperationException
                && ((BrokerOperationException) error).kind()
                        == BrokerFailureKind.QUOTA_EXCEEDED)
        .verify();
~~~

`StepVerifier` verifies publisher signals. It does not prove HTTP status codes and JSON error responses are correct. Add integration tests with `WebTestClient` or equivalent HTTP tools to call OSB endpoints and verify status, content type, and body against the contract.

Error tests should also assert what must never appear: stack traces, passwords, provider tokens, and raw response bodies.

## 19. Common Design Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Platform receives HTTP 200 even though provider failed | `onError` replaced with default value or fake response | Preserve error signal and map through OSB |
| Instance missing yet endpoint returns empty | `Mono.empty` not converted into business error | Use `switchIfEmpty` |
| Every error becomes HTTP 500 | Missing taxonomy and error mapper | Classify errors before forwarding to the framework |
| Provider `429` returned as internal error | Provider errors not normalized | Map rate limits and apply conditional retry |
| Create timeout retried and creates duplicate resource | No distinction between certain failure and `UNKNOWN` outcome | Use idempotency keys and reconciliation |
| Error appears only in logs, invisible to platform | `doOnError` mistaken for error handling | Propagate error or persist operation state |
| Worker fails yet `last_operation` stays in progress | `FAILED` state not persisted | Persist failure state and test worker error paths |
| Cancellation releases quota prematurely | Cancellation treated as rollback | Rely on state machine and actual provider state |
| Global handler breaks OSB responses | Intercepts exceptions before framework handler | Check handler ordering and restrict scope |
| Error response contains stack trace | Raw exception message exposed | Separate public description from internal cause |

## 20. Design and Implementation Process

When adding error handling to a service broker, follow this sequence:

1. Enumerate errors that can occur in handlers, application services, repositories, and provider adapters.
2. Classify errors by business meaning, retryability, and outcome certainty.
3. Define a shared exception or error model, keeping the cause for internal logs.
4. Normalize provider errors inside adapters.
5. Use Reactor operators intentionally: map, resume, retry, or side effect.
6. Translate business errors into corresponding OSB framework exceptions.
7. Verify HTTP status codes and error bodies for synchronous operations.
8. For operations that returned `202`, persist the `FAILED` state and serve it via `last_operation`.
9. Redact sensitive information and attach correlation IDs.
10. Test with `StepVerifier` for pipelines and HTTP tests for the OSB contract.
11. Test retries, timeouts, cancellation, and worker restarts.
12. Monitor error metrics by operation, provider, and failure kind.

Always verify the exact Spring Cloud Open Service Broker version used by your project. Exception types, response models, and error-handling mechanisms can differ across releases. Use the abstractions supported by that version rather than assuming a particular class name or builder always exists.

## 21. Review Checklist

- [ ] Understand that `Mono` propagates errors via `onError` and distinguish it from `Mono.empty`.
- [ ] Exceptions inside the pipeline reach the subscriber/framework.
- [ ] Synchronous errors thrown while constructing the pipeline are handled intentionally.
- [ ] `onErrorMap` only translates error types without losing the cause.
- [ ] `onErrorResume` is used only when a valid business fallback exists.
- [ ] `doOnError` is used solely for observation, not treated as handling the error.
- [ ] `onErrorReturn` or `onErrorComplete` is never used to mask lifecycle failures.
- [ ] A shared error taxonomy exists for validation, authorization, conflict, quota, and provider errors.
- [ ] Provider errors are normalized before reaching the OSB mapper.
- [ ] Retries are bounded and applied only to safe errors.
- [ ] Timeouts with unknown outcomes are handled via idempotency and reconciliation.
- [ ] Synchronous errors map to OSB-compliant HTTP status codes and error bodies.
- [ ] Post-202 worker errors are persisted and surfaced via `last_operation`.
- [ ] Cancellation is not treated as a rollback.
- [ ] Global exception handlers do not override default framework handling.
- [ ] Error responses contain no secrets, stack traces, or raw provider bodies.
- [ ] A correlation ID links error responses to internal logs.
- [ ] Both Reactor signals and real HTTP contracts are tested.

Reactor provides the mechanism for propagating errors within a pipeline; the OSB API defines how a broker reports errors to the platform. A sound design preserves root causes, classifies errors by business meaning, retries conditionally, and translates the right error types to the framework. For synchronous operations, errors are reflected in the HTTP response of the current request. For operations accepted with `202`, subsequent failures must be recorded in the operation journal and returned via `last_operation`. When both layers are handled consistently, the platform can distinguish invalid requests, state conflicts, provider failures, and internal incidents and respond appropriately.
