# Mapping Framework Exceptions to HTTP Status Codes and Error Bodies

In a Spring Cloud service broker, errors can originate from HTTP requests, validation, service instance state, quotas, internal databases, provider APIs, or Reactor reactive processing. The platform communicates with the broker using the Open Service Broker API (OSB API), so the broker must translate Java and framework-layer errors into contract-compliant HTTP status codes and error responses.

A Java exception does not automatically determine the HTTP status received by the platform. If every exception is turned into HTTP 500, the platform cannot distinguish between an invalid request, a missing resource, a state conflict, or a temporarily unavailable provider. Conversely, if the broker returns HTTP 200 with error text inside the body, the platform may interpret the operation as having succeeded.

This lesson explains how to design rules for mapping exceptions to HTTP status codes and error bodies, separate framework errors from business errors, preserve root causes, handle errors in Spring WebFlux/Reactor, and ensure responses conform to the OSB API. It also clarifies how to report errors of asynchronous operations via `last_operation` after the initial request has already received HTTP 202.

## 1. Why Is an Error Mapping Layer Needed?

A service broker has multiple processing layers:

1. Spring WebFlux receives and decodes the HTTP request.
2. Spring Cloud Open Service Broker validates the request against the OSB contract.
3. The handler translates the request into a business command.
4. The application service checks tenant, service, plan, quota, and instance state.
5. The repository reads or writes data.
6. The provider adapter invokes the provider API.
7. The broker returns a success or error response to the platform.

Each layer can throw different kinds of exceptions. For example:

- A request missing required fields may trigger a decoding or validation error.
- A service ID unsupported by the catalog raises a business error.
- An instance with another update in progress creates a state conflict.
- A tenant out of quota raises a policy error.
- A provider returning HTTP 429 causes a rate limit error.
- A provider timing out after receiving a database creation command yields an indeterminate outcome.

The error mapping layer turns these situations into a stable contract:

~~~text
Framework / Domain / Provider exception
                |
                v
        Error classification
                |
                v
        OSB error mapping
                |
                v
   HTTP status + error + description
                |
                v
             Platform
~~~

This layer helps:

- Keep HTTP status codes consistent across endpoints.
- Distinguish client errors, business errors, and infrastructure errors.
- Prevent internal exceptions or provider SDK details from leaking into responses.
- Preserve root-cause information for logging and investigation.
- Help the platform decide whether to fix the request, retry, or halt the operation.
- Maintain uniform error handling when adding new providers or handlers.

Individual handlers should not choose statuses and craft error bodies ad hoc. Those decisions must be centrally managed, tested, and aligned with the OSB framework version in use.

## 2. OSB API Error Response Structure

An OSB API error response typically has two fields:

~~~json
{
  "error": "Conflict",
  "description": "A conflicting operation is already in progress"
}
~~~

Meaning:

| Field | Role |
|---|---|
| `error` | Error code or name for the client to identify the failure |
| `description` | Concise description of the cause or how to interpret the error |

The HTTP status resides in the response status line, not as a replacement field for `error`. For example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json
~~~

The body must be serialized according to the OSB contract supported by the active endpoint and API version.

The `error` field should be stable so clients or operations systems can classify it. `description` should be concise and must not include stack traces, credentials, raw provider responses, or sensitive information. Do not directly expose raw internal exception messages as the public description.

Some OSB errors have codes or rules specific to certain endpoints and API versions. Therefore, the broker must check the exact OSB specification and Spring Cloud Open Service Broker version in use; do not invent arbitrary error codes for situations already specified by the contract.

## 3. Classify Errors Before Choosing an HTTP Status

The first step is not picking a status code. First, understand which category the error belongs to and its business meaning.

| Category | Example | Question to answer |
|---|---|---|
| Request | Malformed JSON, missing field, invalid parameters | Can the client fix the request? |
| Authentication | Invalid broker credentials | Has the client been authenticated? |
| Authorization | Tenant not permitted to access instance | Does the caller have permission for this operation? |
| Not found | Instance or binding does not exist | Does the requested target exist in this scope? |
| Conflict | Instance has a conflicting operation running | Can the client retry after state changes? |
| Quota | Tenant exhausted allowed resources | Can another plan be chosen or quota freed? |
| Capability | Service does not support bind or update | Is the operation advertised and implemented by the broker? |
| Dependency | Provider temporarily unavailable | Is bounded retry possible? |
| Unknown outcome | Provider timed out after receiving command | Did side effects occur or not? |
| Internal | Programming bug or inconsistent data | What internal investigation and remediation is needed? |

The same exception type may require different mappings depending on the endpoint and state. For example, a provider returning 404 when the broker queries a mapped resource could mean the resource was deleted out-of-band. That is not necessarily a direct 404 for the platform request; the broker may need to mark the state `UNKNOWN` and run reconciliation.

Hence, classify by business meaning rather than blindly copying the HTTP status from the provider.

## 4. Designing a Shared Error Taxonomy

An enum or sealed hierarchy standardizes errors between application services and provider adapters.

Example:

~~~java
public enum BrokerFailureKind {
    INVALID_REQUEST,
    UNAUTHENTICATED,
    FORBIDDEN,
    RESOURCE_NOT_FOUND,
    CONFLICT,
    QUOTA_EXCEEDED,
    UNSUPPORTED_OPERATION,
    ASYNC_REQUIRED,
    PROVIDER_UNAVAILABLE,
    PROVIDER_REJECTED,
    PROVIDER_TIMEOUT_UNKNOWN,
    INTERNAL
}
~~~

Each failure can carry an internal code, safe message, retryability flag, and root cause:

~~~java
public class BrokerFailure extends RuntimeException {

    private final BrokerFailureKind kind;
    private final String code;
    private final boolean retryable;

    public BrokerFailure(
            BrokerFailureKind kind,
            String code,
            boolean retryable,
            String safeMessage,
            Throwable cause) {
        super(safeMessage, cause);
        this.kind = kind;
        this.code = code;
        this.retryable = retryable;
    }

    public BrokerFailureKind kind() {
        return kind;
    }

    public String code() {
        return code;
    }

    public boolean retryable() {
        return retryable;
    }
}
~~~

This model is HTTP-agnostic. Application services can throw `BrokerFailure` without knowing whether the framework will return 409 or 503.

The OSB error mapper layer is responsible for converting `BrokerFailureKind` into an exception or response model supported by the framework. If the HTTP implementation changes later, business rules remain intact.

## 5. Mapping Common Spring Exceptions

Spring and Spring WebFlux throw various exceptions during decoding, binding, validation, and request routing. You must identify them and decide whether they represent OSB errors or general HTTP errors.

Common scenarios:

| Exception source | Scenario | Classification guidance |
|---|---|---|
| JSON decoding exception | Body is not valid JSON | `INVALID_REQUEST` |
| `WebExchangeBindException` | Binding or validation error in WebFlux | `INVALID_REQUEST` |
| `ServerWebInputException` | Input unconvertible or invalid | `INVALID_REQUEST` |
| `ConstraintViolationException` | Constraint violation at validation layer | `INVALID_REQUEST` or internal error depending on location |
| `AccessDeniedException` | Insufficient permissions | `FORBIDDEN` |
| `AuthenticationException` | Authentication failed | `UNAUTHENTICATED` |
| `DataAccessException` | Broker database error | `INTERNAL` or dependency failure depending on cause |
| `OptimisticLockingFailureException` | Concurrent update conflict | `CONFLICT` or internal retry |
| `WebClientResponseException` | Provider returned an HTTP error | Normalize by provider status and semantics |
| `TimeoutException` | Dependency did not respond in time | Dependency failure or `UNKNOWN` outcome |

Exact class names and behaviors may vary by Spring version and Servlet/WebFlux stack. For instance, binding errors in Spring MVC and WebFlux may use different classes. Verify the actual exceptions of your application's version and test the path through the framework.

Do not map every `DataAccessException` to 400. Broker database connection failures are typically server-side errors. Similarly, do not return 404 for every `NoSuchElementException`; only cases where a business object truly does not exist should be classified as not found.

## 6. Distinguishing Framework Exceptions from Business Exceptions

Framework exceptions usually describe technical issues at the web or persistence layer. Business exceptions describe conditions understood explicitly by the service broker.

Examples:

- `WebExchangeBindException`: framework could not bind the request due to data types or validation.
- `InstanceNotFoundException`: broker could not find the service instance.
- `PlanNotSupportedException`: service or plan is not in the catalog.
- `QuotaExceededException`: tenant has no remaining quota.
- `ProviderTimeoutUnknownException`: unknown whether the provider executed the operation.

Translate framework errors to business errors when semantic enrichment is needed. For instance, a repository returns `Mono.empty`; the application service recognizes this as a missing instance and emits `InstanceNotFoundException`.

Do not let the application service depend on all WebFlux exceptions. Handlers or adapters at the HTTP boundary can convert request decoding errors into invalid-request errors before invoking business logic.

Similarly, provider adapters should translate SDK exceptions into normalized provider failure types. The application service should not inspect individual exception classes of every SDK.

## 7. Reference HTTP Status Mapping Table

The table below serves as a design guide. Cross-check against the OSB contract and specific endpoint rules before implementation.

| HTTP status | General meaning | Broker example |
|---|---|---|
| 400 Bad Request | Invalid request | Malformed JSON, badly formatted parameters |
| 401 Unauthorized | Missing or invalid authentication | Invalid platform credentials |
| 403 Forbidden | Authenticated but unauthorized | Tenant not allowed to operate on instance |
| 404 Not Found | Target or endpoint does not exist | Instance/binding not found per endpoint semantics |
| 409 Conflict | Current state conflicts | A resource-modifying operation is already running |
| 410 Gone | Resource no longer available per endpoint semantics | Resource was reclaimed and contract permits expressing it this way |
| 422 Unprocessable Entity | Syntactically valid request unprocessable per protocol/business condition | Async operation required but client disallows it, when specified by OSB contract |
| 500 Internal Server Error | Unexpected broker-side error | Bug or violated invariant |
| 502 Bad Gateway | Broker received invalid response from upstream | Provider returned unprocessable response, per app gateway policy |
| 503 Service Unavailable | Broker or dependency temporarily unavailable | Provider outage or broker under maintenance |
| 504 Gateway Timeout | Upstream did not respond within timeout | Provider request timed out, when outcome and contract permit this status |

Not every status in the table applies to every OSB endpoint. Prioritize codes and responses specified by the standard. Do not use 404 to mask all authorization errors if the contract or security policy requires distinguishing 403. Nor should you use 500 for an invalid request simply because an exception went unclassified.

## 8. Error Codes and Descriptions Must Be Stable

The `error` field in the body should be a stable code; never use Java class names as a public contract.

Better example:

~~~json
{
  "error": "QuotaExceeded",
  "description": "The tenant has reached the storage quota for this service plan."
}
~~~

Instead of:

~~~json
{
  "error": "com.example.broker.quota.TenantStorageLimitException",
  "description": "TenantStorageLimitException at QuotaService.java:142"
}
~~~

Class names can change during refactoring. Stack traces and line numbers carry no meaning for the platform and expose internal structure.

Maintain a catalog of error codes, meanings, and handling policies:

| Internal error code | Meaning | Retry |
|---|---|---|
| `INVALID_PARAMETERS` | Invalid parameters | No |
| `INSTANCE_NOT_FOUND` | Instance does not exist | No |
| `OPERATION_CONFLICT` | Conflicting operation exists | After state changes |
| `TENANT_QUOTA_EXCEEDED` | Tenant out of quota | After freeing quota or changing plan |
| `PROVIDER_RATE_LIMITED` | Provider throttled requests | With backoff |
| `PROVIDER_UNAVAILABLE` | Provider temporarily unavailable | Bounded |
| `PROVIDER_RESULT_UNKNOWN` | Unclear whether side effects happened | Reconcile before retry |
| `INTERNAL_ERROR` | Unexpected internal error | Do not retry blindly |

If the OSB contract requires a specific error code for a situation, use that exact code in the response. Your internal catalog may be richer, but it must never corrupt the public codes expected by the platform.

## 9. Centralizing Mapping in an Error Mapper

A centralized mapper avoids duplicating switch-case logic in every handler. Example model:

~~~java
public record OsbErrorMapping(
        int httpStatus,
        String error,
        String description) {
}

@Component
public class OsbErrorMapper {

    public OsbErrorMapping map(BrokerFailure failure) {
        return switch (failure.kind()) {
            case INVALID_REQUEST ->
                    new OsbErrorMapping(
                            400,
                            "BadRequest",
                            failure.getMessage());

            case UNAUTHENTICATED ->
                    new OsbErrorMapping(
                            401,
                            "Unauthorized",
                            "Authentication failed");

            case FORBIDDEN ->
                    new OsbErrorMapping(
                            403,
                            "Forbidden",
                            "The caller is not allowed to perform this operation");

            case RESOURCE_NOT_FOUND ->
                    new OsbErrorMapping(
                            404,
                            "NotFound",
                            "The requested resource was not found");

            case CONFLICT ->
                    new OsbErrorMapping(
                            409,
                            "Conflict",
                            failure.getMessage());

            case QUOTA_EXCEEDED ->
                    new OsbErrorMapping(
                            409,
                            "QuotaExceeded",
                            "The tenant quota has been exceeded");

            case PROVIDER_UNAVAILABLE ->
                    new OsbErrorMapping(
                            503,
                            "ServiceUnavailable",
                            "The service provider is temporarily unavailable");

            default ->
                    new OsbErrorMapping(
                            500,
                            "InternalError",
                            "The broker could not complete the request");
        };
    }
}
~~~

This example illustrates the mapping structure, not a built-in API of Spring Cloud Open Service Broker. In real applications, you do not necessarily construct HTTP responses directly from the mapper. The mapper can return a dedicated framework exception so the framework handles serialization according to the OSB contract.

Also note that `failure.getMessage()` should only be used as `description` if the message was intentionally constructed to be safe. If the exception might contain provider data or sensitive request details, use a fixed public message keyed by error code.

Do not let the `default` branch hide a specific OSB error. Cases such as async-required or maintenance/version conflicts must be mapped according to the version-specific contract if the broker supports them.

## 10. Using the Exception Model Supported by Spring Cloud Open Service Broker

Spring Cloud Open Service Broker integrates request/response handling and exception processing for OSB endpoints. Exact exception classes, constructors, status mappings, and serialization mechanisms may change across releases.

When implementing:

1. Identify the exact Spring Cloud Open Service Broker version used by the project.
2. Check the exception types that release provides for common OSB scenarios.
3. Prefer framework exceptions when they accurately express the error under the contract.
4. For custom business errors, create an adapter translating `BrokerFailure` into the appropriate framework exception.
5. Let the framework render responses when its default mechanism already satisfies the contract.
6. Write custom exception handlers only for cases not covered by the framework, verifying they do not override default OSB handlers.

Do not assume classes or methods from a different release exist. Check the API of your actual dependency. The domain layer does not need to import framework exception classes; keep the translation in the OSB integration layer.

Example conversion flow:

~~~text
QuotaExceededException
        |
        v
BrokerFailure(QUOTA_EXCEEDED)
        |
        v
OsbFrameworkExceptionAdapter
        |
        v
Framework-specific OSB exception
        |
        v
Framework error handler
        |
        v
HTTP 4xx + OSB error body
~~~

This keeps a clean boundary between business logic and the framework. If you upgrade the framework version later, only the adapter needs review rather than all business services.

## 11. Handling Request Validation Errors

Validation can occur at multiple levels:

- JSON decoding: malformed body syntax.
- Type binding: string cannot be converted to a number or enum.
- Bean Validation: missing, blank, or constraint-violating fields.
- OSB semantic validation: invalid service ID, plan ID, or field combinations.
- Domain validation: request incompatible with broker state or policy.

DTO example:

~~~java
public record ProvisionParameters(
        @NotBlank String databaseName,
        @Min(1) @Max(100) Integer maxConnections) {
}
~~~

If validation fails, the broker should return an appropriate request error identifying which field is invalid at a sufficient level of detail. Do not return stack traces or DTO class names.

Avoid making HTTP-layer validation the sole validation mechanism. Clients might call endpoints directly without passing through a platform UI. The application service must still verify plan, quota, tenant, and business rules before executing side effects.

If a parameter field has a valid type but exceeds plan limits, that is a business or quota error rather than simply a JSON decoding error.

## 12. Distinguishing Authentication and Authorization

Authentication verifies who the caller is. Authorization determines what the caller is allowed to do.

| Scenario | Classification |
|---|---|
| Wrong Basic credentials or token | Authentication |
| Missing credentials when endpoint requires them | Authentication |
| Platform authenticated, but tenant does not own instance | Authorization |
| Platform lacks permission to perform deprovision | Authorization |
| Broker's own credentials rejected when calling provider | Broker-side dependency/configuration error |

Do not return the same verbose message for every case. However, also consider the risk of disclosing the existence of resources belonging to other tenants. Policy may dictate returning the same external response for a nonexistent instance and an unauthorized instance if required by system security.

A provider authentication failure is not a platform authentication failure. For example, suppose the broker's cloud service account credentials expire; the platform authenticated validly, yet the broker cannot access the provider. This case must be recorded as a dependency/configuration failure and should not return 401 to the platform.

## 13. Normalizing Errors from Provider Adapters

Each provider has its own HTTP statuses and error codes. Adapters should translate them into the shared taxonomy before the application service decides what to do.

Example:

~~~java
return providerClient.createResource(command)
        .onErrorMap(WebClientResponseException.class, error -> {
            if (error.getStatusCode().value() == 429) {
                return new BrokerFailure(
                        BrokerFailureKind.PROVIDER_UNAVAILABLE,
                        "PROVIDER_RATE_LIMITED",
                        true,
                        "Provider rate limit reached",
                        error);
            }

            if (error.getStatusCode().is5xxServerError()) {
                return new BrokerFailure(
                        BrokerFailureKind.PROVIDER_UNAVAILABLE,
                        "PROVIDER_TEMPORARY_FAILURE",
                        true,
                        "Provider is temporarily unavailable",
                        error);
            }

            return new BrokerFailure(
                    BrokerFailureKind.PROVIDER_REJECTED,
                    "PROVIDER_REQUEST_REJECTED",
                    false,
                    "Provider rejected the request",
                    error);
        });
~~~

The example above is illustrative; classify 401/403, 404, 409, 429, 5xx, and timeouts separately according to the provider API. Not all 5xx responses are safe to retry. Specifically, a timeout after `POST` create may be an `UNKNOWN` outcome because the provider may have received the command while the response was lost.

The adapter must retain the original exception as the cause for internal logs, without exposing raw response bodies or provider endpoints to the platform. The application service decides on retries, reconciliation, or flagging the operation for intervention.

## 14. Error Handling in Reactor Mono

Reactor propagates errors via `onError`. Operators serve distinct purposes:

| Operator | Purpose | Caution |
|---|---|---|
| `onErrorMap` | Transform exception into another error type | Preserve cause and error category |
| `onErrorResume` | Switch to an alternate publisher | Use only when a valid fallback exists |
| `doOnError` | Log or record metrics | Does not consume the error |
| `onErrorReturn` | Return a default value | Can mask failures if misused |
| `retryWhen` | Conditional retry | Only retry safe operations |
| `onErrorComplete` | Complete without emitting an error | Unsuitable for hiding OSB failures |

Example translating a provider error:

~~~java
return providerClient.getResource(resourceId)
        .onErrorMap(
                ProviderAccessException.class,
                error -> new BrokerFailure(
                        BrokerFailureKind.PROVIDER_UNAVAILABLE,
                        "PROVIDER_ACCESS_FAILED",
                        true,
                        "Provider is temporarily unavailable",
                        error));
~~~

Example recording metrics while letting the error propagate:

~~~java
return applicationService.execute(command)
        .doOnError(error ->
                metrics.recordFailure("provision", error));
~~~

`doOnError` does not construct an HTTP response. The error continues downstream to the framework or error adapter.

Never use `onErrorReturn` to return an empty provision response when the provider fails. The platform could assume the operation succeeded. Likewise, never use `onErrorComplete` to ignore a deprovision error; the broker must know whether the resource was actually reclaimed.

## 15. Mono.empty and Resource Not Found Errors

`Mono.empty` represents a publisher completing without emitting a value. It is not synonymous with not found or an error.

Repository example:

~~~java
return instanceRepository.findById(instanceId)
        .switchIfEmpty(Mono.error(
                new InstanceNotFoundException(instanceId)));
~~~

If `switchIfEmpty` is omitted, the pipeline can complete without emitting a business response. Clearly decide which repository empty results mean "does not exist," and which services legitimately accept empty results.

Do not convert every empty stream to 404 globally, because some queries use empty to represent "no optional data present." Conversion must happen where the data's semantics are understood.

## 16. Synchronous Errors vs. Errors After HTTP 202

For synchronous operations, the broker has not yet returned the final response. If the handler emits `onError`, the framework can convert the error into an HTTP error response for the current request.

For asynchronous operations, the broker has already returned HTTP 202 Accepted and an operation ID. The initial request has finished at the protocol level. If the worker encounters an error afterward, the broker cannot retroactively turn the sent 202 response into HTTP 500.

Correct flow:

1. Broker persists the operation and job durably.
2. Broker returns 202 with the operation ID.
3. Worker calls the provider.
4. Provider or worker fails.
5. Worker persists operation state `FAILED` and a safe error code.
6. Platform calls `last_operation`.
7. Broker returns state `failed` per the OSB contract.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant W as Worker
    participant V as Provider
    P->>B: Provision request
    B->>B: Persist operation
    B-->>P: 202 Accepted + operation ID
    W->>V: Create resource
    V--xW: Provider error
    W->>B: Persist FAILED + safe description
    P->>B: GET last_operation
    B-->>P: state = failed
~~~

Never try to return HTTP 500 for the initial request after 202 has been sent. Operation failures must be persisted and served through the polling endpoint. Conversely, if the broker cannot save the operation or enqueue work before returning 202, acceptance has not succeeded and must be handled as a synchronous error.

## 17. Error Content in last_operation

The `last_operation` response has its own schema, distinct from an error response of a failed HTTP request. While the operation is running, the broker returns the active state; when it succeeds or fails, the broker returns the terminal state and an appropriate description.

Example:

~~~json
{
  "state": "failed",
  "description": "The provider could not create the requested database"
}
~~~

The description should give the platform or operator the necessary understanding of the outcome. Never put raw stack traces, SQL, secrets, private endpoints, or provider response bodies here.

Distinguish among:

- `GET last_operation` fails because the operation ID does not exist: this is an error of the polling request itself, mapped to an HTTP error per contract.
- Operation exists and state is `failed`: this is the business outcome of the prior operation, returned inside the `last_operation` response.
- Operation is `UNKNOWN` due to provider timeout: do not rush to mark it `failed` if the provider may have performed side effects.

## 18. Do Not Override the Default OSB Error Handler

Spring WebFlux supports mechanisms such as `@ExceptionHandler`, `@ControllerAdvice`, and `WebExceptionHandler`. However, a service broker also has specialized handling for OSB requests/responses.

A global handler catching every `Throwable` and returning arbitrary JSON can:

- Break the OSB error response structure.
- Overwrite the status code chosen by the framework.
- Turn validation errors into 500.
- Return a body that violates the schema.
- Hide root errors or leak internal details.

Before adding custom handlers, inspect the default mechanisms of your Spring Cloud Open Service Broker version. Handle only error types not covered by the framework, preserving the right content type, schema, and HTTP status.

If the application exposes internal management APIs outside OSB, a separate handler may be needed for those APIs. Route scope and precedence must be verified so broker endpoints are not affected.

## 19. Public Description vs. Internal Diagnostics

Information intended for the platform and information used for investigation must not be stuffed into a single string.

Example model:

~~~java
public record ErrorDetails(
        String publicCode,
        String publicDescription,
        String internalCode,
        String correlationId,
        Throwable cause) {
}
~~~

Public description:

- Short and clear.
- Contains no secrets.
- Contains no stack traces.
- Reveals no internal account names or internal endpoints.
- May include a correlation ID for operator lookups if policy permits.

Internal diagnostics:

- Store the exception cause.
- Store the normalized provider code.
- Store the operation ID and instance ID.
- Write stack traces to access-controlled logs.
- Redact tokens, passwords, private keys, and sensitive parameters.

Do not log entire request bodies just to find root causes. Non-sensitive identifying fields may be logged alongside a correlation ID after evaluating data policies.

## 20. Retry and Status Code Are Not the Same Decision

An HTTP status does not by itself determine whether an operation can be retried. The broker must classify the error and the state of side effects.

| Scenario | Behavior |
|---|---|
| Invalid request validation | Client fixes request; do not retry as-is |
| Authentication failed | Fix credentials; do not retry infinitely |
| Quota exhausted | Retry after quota changes or choose another plan |
| Conflict from running operation | Wait for state change and retry per contract |
| Provider 429 | Retry with backoff and respect rate limits |
| Provider 503 before accepting command | Bounded retry possible |
| Timeout after create command | Look up operation/resource before retrying |
| Unknown internal error | Log and investigate; do not retry blindly |

Do not put automatic retries inside a global error handler. Retry belongs to the policy of the application service or provider adapter, which understands whether the operation is idempotent.

For provision, update, or delete operations with side effects, use idempotency keys, an operation journal, or reconciliation before reissuing commands.

## 21. Testing Error Mapping

Testing should cover two levels:

**Reactor/service level:** verify exceptions and `onError` signals.

~~~java
StepVerifier.create(service.provision(command))
        .expectErrorMatches(error ->
                error instanceof BrokerFailure
                && ((BrokerFailure) error).kind()
                        == BrokerFailureKind.QUOTA_EXCEEDED)
        .verify();
~~~

**HTTP/OSB level:** call actual endpoints and verify:

- HTTP status.
- `Content-Type`.
- Body contains `error` and `description` per contract.
- No stack traces or secrets.
- Statuses differ appropriately across request, authorization, conflict, and dependency failures.
- Async failures after 202 surface via `last_operation`.

Example error body assertion:

~~~json
{
  "error": "QuotaExceeded",
  "description": "The tenant quota has been exceeded"
}
~~~

`StepVerifier` does not prove HTTP mapping is correct. Write integration tests using `WebTestClient` or an equivalent tool on the exact framework version. Include tests for framework errors, domain errors, and provider adapter errors.

## 22. Common Design Mistakes

| Symptom | Cause | Remediation |
|---|---|---|
| Every error becomes 500 | No error taxonomy | Classify errors before mapping |
| Invalid request returns 200 | Exception replaced with default response | Propagate `onError` and use OSB error response |
| `Mono.empty` causes empty endpoint response | Empty not converted to business error when needed | Use `switchIfEmpty` |
| Provider 429 returned as 500 | Provider errors not normalized | Map rate limits and apply bounded retry |
| Provider 401 returned as 401 to platform | Provider credentials confused with platform credentials | Classify as broker-side dependency error |
| Response contains stack trace | Raw exception message exposed | Separate public description from internal diagnostics |
| Worker error invisible to platform | `FAILED` operation state not saved | Update operation journal and `last_operation` |
| Global handler returns wrong schema body | Overwrote OSB exception handler | Keep default mechanism or scope custom handler |
| Retried create duplicates resource | Retry based on status without idempotency | Use idempotency and reconciliation |
| Not found used for every authorization error | Mapping ignores tenant/security semantics | Apply authorization policy and intentional resource hiding |

## 23. Error Mapping Implementation Process

When adding or modifying error mappings, follow this sequence:

1. Inventory exceptions thrown across WebFlux, the OSB framework, domain, repository, and provider adapters.
2. Define a shared business error taxonomy.
3. Determine HTTP status codes and error codes per the OSB contract for each case.
4. Build an exception adapter converting domain errors to framework exceptions where appropriate.
5. Normalize provider errors while preserving causes.
6. Use Reactor operators intentionally without swallowing errors inadvertently.
7. Inspect the default framework error handler before adding global handlers.
8. Separate public descriptions from internal diagnostics.
9. For asynchronous operations, persist failure states and expose them via `last_operation`.
10. Test exception signals with `StepVerifier`.
11. Test HTTP responses and JSON bodies on real endpoints.
12. Test timeouts, retries, cancellations, and `UNKNOWN` provider outcome scenarios.

When upgrading Spring Cloud Open Service Broker, rerun contract tests for exceptions and response mappings. Never assume statuses or serialization remain unchanged across releases.

## 24. Review Checklist

- [ ] Distinguished framework, domain, persistence, and provider exceptions.
- [ ] Established a shared error taxonomy.
- [ ] Selected HTTP statuses according to semantics and the OSB contract.
- [ ] Error codes are stable; Java class names are never used as a public contract.
- [ ] Descriptions are concise, safe, and free of secrets.
- [ ] Framework exceptions are translated via an adapter compatible with the active release.
- [ ] Provider statuses are never mechanically copied as OSB statuses.
- [ ] `Mono.empty` is handled semantically at the proper layer.
- [ ] `onErrorMap`, `onErrorResume`, `doOnError`, and `retryWhen` are used purposefully.
- [ ] `onErrorReturn`/`onErrorComplete` are never used to hide lifecycle failures.
- [ ] Default OSB error handler is not overridden outside necessary scopes.
- [ ] Synchronous errors are reflected in the HTTP response.
- [ ] Failures after 202 are persisted and returned via `last_operation`.
- [ ] Timeouts with indeterminate outcomes are handled via idempotency/reconciliation.
- [ ] Public responses are separated from internal diagnostics.
- [ ] Tests cover both Reactor signals and HTTP contracts.
- [ ] Content type, status, body, and sensitive data leaks have been verified.

Mapping framework exceptions to HTTP status codes and error bodies forms the boundary between the Java implementation and the OSB contract consumed by the platform. A reliable broker classifies errors by business meaning, preserves root causes for investigation, returns contract-compliant statuses and error bodies, and protects internal information. For synchronous operations, errors appear in the immediate HTTP response; for operations accepted with 202, subsequent failures must be stored in the operation journal and served via `last_operation`. When these rules are centralized and thoroughly tested, the broker handles errors consistently even as new providers, handlers, or framework versions are introduced.
