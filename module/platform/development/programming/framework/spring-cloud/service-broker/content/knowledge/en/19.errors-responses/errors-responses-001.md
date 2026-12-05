# OSB Error Structure: error, description, and Supported Extensions

The Open Service Broker API (OSB API) uses HTTP for a platform to send provision, update, bind, unbind, and deprovision requests to a broker. When an operation cannot be performed, the broker must return an HTTP status code and error payload according to the OSB API contract so the platform knows whether the request was rejected, the resource does not exist, the operation requires asynchronous execution, or the system encountered a failure.

With `SPRING_CLOUD_SERVICE_BROKER`, the error structure is part of the public API. `error` identifies a machine-readable error code when the contract defines a corresponding code; `description` provides a concise explanation for operators or users. The broker must map internal exceptions to stable responses, without leaking Java class names, stack traces, SQL, raw provider responses, or secrets. Extension fields should only be used when the platform and broker have agreed on how to interpret them.

## 1. What Makes Up an OSB API Error?

An OSB API error response is an HTTP response. Two parts must be distinguished:

- **HTTP status code:** indicates the outcome at the protocol level, such as an invalid request, resource not found, state conflict, or server error.
- **JSON error body:** provides error details according to the OSB API contract. The `description` field describes the error; the `error` field can provide a machine-readable error code when an appropriate code exists.

Example of an error with an identifier code:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "AsyncRequired",
  "description": "This operation requires asynchronous processing. Please resend the request with accepts_incomplete=true."
}
```

Example of a business error without a custom code:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "description": "Invalid request parameters. Please check the service and plan schema."
}
```

According to the OSB API error contract, `description` is the key content explaining the error; `error` is used as an identifier code when appropriate under the API conventions. Do not treat `error` as a place to copy raw exception messages or internal class names. The broker must comply with the schema and semantics of the OSB API version it advertises as supported.

## 2. Distinguishing error from description

The two fields serve different purposes:

| Field | Role | Characteristics |
|---|---|---|
| `error` | Error code for the client or platform to classify the failure | Should be stable, short, machine-readable, and use only defined/agreed-upon codes. |
| `description` | Human-readable explanation of the error | Clear, safe, and independent of internal implementation details. |

Example:

```json
{
  "error": "AsyncRequired",
  "description": "The provisioning operation requires asynchronous processing."
}
```

Here, the platform can recognize `AsyncRequired` to decide to resend the request with `accepts_incomplete=true`; `description` helps the operator understand the reason. If the wording of the description is updated for clarity, the client can still rely on the stable error code.

Avoid returning:

```json
{
  "error": "com.example.broker.ProviderTimeoutException",
  "description": "org.postgresql.util.PSQLException: password=RealSecret123; host=db-prod-17.internal"
}
```

This example leaks the class name, driver, internal hostname, and credentials. Map technical errors to an approved business code, then write a safe description.

## 3. HTTP Status Codes and Error Codes Do Not Replace Each Other

The HTTP status code indicates the outcome category at the protocol layer. The `error` field adds a detailed identifier code in the body. Both parts must be consistent.

| Common HTTP status | General meaning | Example broker handling |
|---|---|---|
| `400 Bad Request` | Request is invalid syntactically or structurally | Malformed JSON, missing required fields, or parameters not matching the schema. |
| `401 Unauthorized` | Missing or invalid authentication credentials | Invalid broker credentials. |
| `403 Forbidden` | Caller is authenticated but not permitted | Platform/client lacks permission to operate within the requested scope. |
| `404 Not Found` | Requested endpoint or resource does not exist | Instance/binding not found, according to the endpoint and API version semantics. |
| `409 Conflict` | Request conflicts with the current state | Another operation is in progress or the resource state does not permit the transition, if this mapping fits the contract. |
| `422 Unprocessable Entity` | Request is understood but cannot be processed due to business conditions | `AsyncRequired` when the broker requires async execution but the platform does not accept it. |
| `429 Too Many Requests` | Rate limited | Use only when the broker/platform agree on semantics and can guide appropriate retries. |
| `500 Internal Server Error` | Unexpected internal error | Unclassified broker failure. |
| `502/503/504` | Gateway, upstream dependency, or timeout error depending on the component's HTTP role | Use only when appropriate for a proxy/provider architecture and the platform contract. |

The table above is a general HTTP classification guide. Each OSB API operation has its own rules for response codes; the broker must cross-check with the OSB API version and the Spring Cloud Open Service Broker mapping in use. Do not collapse all errors into `400` or `500` just to simplify code.

For example, `AsyncRequired` is a case with a clear meaning: the broker requires asynchronous processing, but the request does not allow it. This is not a JSON syntax error. The platform needs to receive the exact status and error code so it can resend the request with `accepts_incomplete=true`.

## 4. OSB Error Codes and Custom Error Codes

Some OSB API scenarios have machine-readable error codes specified in the corresponding specification/version, such as `AsyncRequired`. For codes like concurrency conflicts or maintenance metadata conflicts, use them only when the OSB API version supported by the broker defines them and the actual conditions match.

Do not invent a code like `DatabasePasswordInvalid` and assume every platform understands it. If specific codes are needed for operations, distinguish between:

- **Standard OSB codes:** follow the specification and can be handled by platforms using well-known semantics.
- **Internal codes:** used for logs, metrics, dashboards, and support; do not necessarily appear in public responses.
- **Agreed extension codes:** custom codes for which the broker and a specific platform jointly define the handling.

Examples of internal codes:

```text
PROVIDER_AUTH_REJECTED
PROVIDER_RATE_LIMITED
INSTANCE_STATE_CONFLICT
INVALID_PLAN_PARAMETERS
RESOURCE_RECONCILIATION_REQUIRED
```

These codes can be stored in operation records and logs. Include them in `error` or response extensions only if the integration contract permits it and the consumer knows how to handle them. Do not use internal codes to replace mandatory standard OSB API codes.

## 5. How Should description Be Written?

`description` should answer three questions at the appropriate level of detail:

1. Which operation could not be completed, or which condition was not met?
2. What can the caller do next, if there is a clear corrective action?
3. If support is needed, which reference ID helps the operations team locate the right log/operation?

Examples:

| Scenario | Suitable description |
|---|---|
| Invalid parameters | `The storage_gb parameter must be within the limits of the selected plan.` |
| Plan not supported | `The requested plan does not support this update operation.` |
| Async required | `This operation requires asynchronous processing. Please resend the request with accepts_incomplete=true.` |
| Temporary provider failure | `Unable to complete the operation with the provider. Reference ID: op-7f2a91.` |
| Instance already being processed | `The service instance has another operation in progress. Please check the current operation status.` |

The description does not need to recount the entire technical process. Avoid returning internal hostnames, database names, file paths, SQL, stack traces, request bodies, raw provider responses, or network topology details.

### Do Not Echo Input Data

If a user submits an invalidly formatted password, do not return that raw value in the error. You can state the field name and the violated rule:

```json
{
  "description": "The admin_password field must be between 16 and 128 characters long."
}
```

Do not return:

```json
{
  "description": "The value admin_password=MyPassword123 is invalid."
}
```

Even when a request fails, the error body may still be stored in platform logs, tickets, or telemetry. Therefore, `description` must be sanitized before being returned.

## 6. What Are Supported Extensions?

Some integrations require additional information beyond `error` and `description`, such as a support reference ID or retry guidance. However, a custom JSON field does not automatically become part of the standard OSB API.

There are three principles:

- Add fields only when the API schema/version and target platform allow them, or when both parties have agreed on an extension.
- Preserve standard fields and HTTP status semantics; extensions must not replace `description` or standard error codes.
- Clients that do not understand the extension must still be able to process the response using the standard parts. Do not require every platform to read custom fields to function properly.

Example of a namespaced extension, used only when supported by the platform:

```json
{
  "error": "ProviderUnavailable",
  "description": "Unable to complete the operation with the provider. Reference ID: op-7f2a91.",
  "extensions": {
    "com.example.broker": {
      "supportReference": "op-7f2a91",
      "retryable": true,
      "retryAfterSeconds": 30
    }
  }
}
```

`ProviderUnavailable`, `extensions`, `supportReference`, `retryable`, and `retryAfterSeconds` in this example are illustrative conventions of a specific integration, not portable codes/fields understood by every OSB platform. If a platform does not support this extension, the broker must not rely on it to tell the platform to retry or alter behavior.

If you only need to suggest a retry delay, consider an appropriate HTTP header such as `Retry-After` when semantics and the platform support it. It is not always necessary to invent extra JSON fields. Headers must also not be used to claim an operation can be safely retried if side effects are not protected by idempotency.

## 7. Do Not Confuse Error Responses with last_operation

In the OSB API, an HTTP request error and the outcome of an asynchronous operation are two distinct cases.

### Immediate Request Failure

If the broker rejects a request before accepting the operation, the broker returns an HTTP error with an error body. For example, `AsyncRequired` when the request does not allow asynchronous processing.

### Operation Accepted but Fails Later

If the broker has already returned `202 Accepted`, the platform polls `GET /last_operation`. When the worker finishes with an error, this endpoint still returns an HTTP-level success response to indicate that querying the operation succeeded; the body describes the operation state as `failed`.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "state": "failed",
  "description": "Unable to complete the provisioning operation. Reference ID: op-7f2a91."
}
```

Do not return an HTTP `500` simply because the operation failed when the platform is querying the status of an already accepted operation. `last_operation` returns state under its own contract; HTTP errors are for failures of the polling request itself or appropriate protocol errors.

## 8. Mapping Errors from the Business Layer

In Spring Cloud Service Broker, errors can originate in the controller/framework adapter, business service, repository, provider client, or worker. Each layer should not independently construct a different JSON error body.

There should be a centralized mapping step:

```text
Provider / Database / Validation exception
              |
              v
       Domain error category
              |
              v
     OSB error/status mapping
              |
              v
   Safe error response (error + description)
```

Example internal error model:

```java
public enum BrokerErrorCode {
    INVALID_PARAMETERS,
    INSTANCE_NOT_FOUND,
    PLAN_NOT_SUPPORTED,
    INSTANCE_STATE_CONFLICT,
    PROVIDER_UNAVAILABLE,
    PROVIDER_AUTH_REJECTED,
    ASYNC_REQUIRED,
    UNKNOWN_FAILURE
}

public record BrokerFailure(
        BrokerErrorCode code,
        String safeDescription,
        Throwable cause
) {}
```

`BrokerFailure` is an internal domain model. Do not return `cause` in the response and do not serialize the entire record directly because `Throwable` may contain sensitive information.

## 9. Example Error Mapper in Java

A mapper can select the HTTP status and public payload from a normalized error type:

```java
public record OsbErrorPayload(String error, String description) {}

public record MappedOsbError(int httpStatus, OsbErrorPayload body) {}

public final class OsbErrorMapper {

    public MappedOsbError map(BrokerFailure failure) {
        return switch (failure.code()) {
            case INVALID_PARAMETERS -> new MappedOsbError(
                    400,
                    new OsbErrorPayload(
                            "InvalidParameters",
                            failure.safeDescription()
                    )
            );
            case INSTANCE_NOT_FOUND -> new MappedOsbError(
                    410,
                    new OsbErrorPayload(
                            "",
                            failure.safeDescription()
                    )
            );
            case ASYNC_REQUIRED -> new MappedOsbError(
                    422,
                    new OsbErrorPayload(
                            "AsyncRequired",
                            failure.safeDescription()
                    )
            );
            case PROVIDER_UNAVAILABLE, UNKNOWN_FAILURE -> new MappedOsbError(
                    500,
                    new OsbErrorPayload(
                            "",
                            "Unable to complete the operation. Please contact support with the provided reference ID."
                    )
            );
            default -> new MappedOsbError(
                    409,
                    new OsbErrorPayload(
                            "",
                            failure.safeDescription()
                    )
            );
        };
    }
}
```

This is an example illustrating the mapper structure, not a universal mapping table for every OSB API operation. Codes such as `InvalidParameters` or custom error codes must be verified against the specification version and platform contract; if no corresponding standard code exists, do not invent a portable code. Status codes for missing instances, conflicts, or provider errors must also follow the semantics of the specific endpoint. In a real implementation, you can use the response models and exception mappings provided by Spring Cloud Open Service Broker rather than building `MappedOsbError` from scratch.

## 10. Integrating Exception Mapping in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for OSB business errors and converts them into HTTP responses. The exact exception classes, constructors, and registration mechanisms depend on the library version. Common scenarios requiring mapping include:

- Instance or binding does not exist.
- Instance/binding already exists or request conflicts.
- Invalid parameters.
- Service/plan does not support the operation.
- Operation requires asynchronous processing, but the request does not accept async.
- Provider is temporarily unavailable.

Use the exception types and extension points of the dependency version in use. Avoid adding a global `@RestControllerAdvice` that catches every exception and returns custom JSON for all of `/v2/**`; doing so can override status codes, error bodies, or semantics implemented by the OSB framework.

If the application has internal management APIs outside OSB, you can use a dedicated `@RestControllerAdvice` scoped to that package/path. For OSB endpoints, let the OSB adapter handle exceptions according to the contract or configure mappings at supported extension points.

### Example: Separating Public Description from Cause

```java
public final class SafeBrokerException extends RuntimeException {
    private final BrokerErrorCode code;
    private final String publicDescription;

    public SafeBrokerException(
            BrokerErrorCode code,
            String publicDescription,
            Throwable cause
    ) {
        super(code.name(), cause);
        this.code = code;
        this.publicDescription = publicDescription;
    }

    public BrokerErrorCode code() {
        return code;
    }

    public String publicDescription() {
        return publicDescription;
    }
}
```

When the adapter maps the exception, use only the approved `code` and `publicDescription`. Do not use `cause.getMessage()` as the description. When logging, also avoid printing raw stack traces if provider exceptions might contain requests/responses or credentials; appropriate diagnostic filtering is required.

## 11. Handling Errors from Providers

Providers may return very detailed errors, but the broker must translate them into stable and safe errors.

| Provider error | Suggested internal code | Public content |
|---|---|---|
| Rate limit | `PROVIDER_RATE_LIMITED` | `The provider is rate limiting requests. Please try again later.` |
| Authentication rejected | `PROVIDER_AUTH_REJECTED` | `The broker could not authenticate with the provider. Reference ID: ...` |
| Resource quota exceeded | `PROVIDER_QUOTA_EXCEEDED` | `Unable to create the resource due to service quota limits.` |
| Temporary unavailable | `PROVIDER_UNAVAILABLE` | `The dependent service is temporarily unavailable.` |
| Resource conflict | `PROVIDER_RESOURCE_CONFLICT` | `The resource is in a conflicting state and requires inspection.` |
| Unknown response | `PROVIDER_UNKNOWN_FAILURE` | `Unable to complete the operation. Please contact support with the reference ID.` |

Mappings must be based on the error category and provider semantics, not merely on whether all errors are HTTP 4xx/5xx. For example, a provider 429 may allow retrying after `Retry-After`; a provider 401 typically requires fixing configured credentials and should not be retried continuously.

Do not include the raw provider error body in `description`. You can store the normalized provider error code, provider request ID, and operation ID in secure logs for investigation.

## 12. Retryability and Supporting Headers

An error response can guide the platform or operator on retrying, but the broker must distinguish safe retries from retries that could create duplicate side effects.

- Validation errors are typically not retried until the request is corrected.
- Broker/provider authentication errors require fixing configuration or permissions before retrying.
- Rate limits can be retried after the specified interval if the operation is idempotent.
- Timeouts after the provider may have already performed side effects require lookup/reconciliation before resending create.
- Conflicts caused by an in-progress operation require checking `last_operation` or waiting for the current state.

`Retry-After` is a standard HTTP header that can be used in appropriate scenarios. Send it only when the broker has a reliable estimate and the platform can use that header. Do not add a custom `retryable: true` field and assume clients will understand it. Retryability also depends on idempotency keys, provider state, and operation type.

## 13. Extensions and Backward Compatibility

If custom extensions are needed, design them according to these principles:

1. Namespace them to avoid key collisions with third-party extensions.
2. Document the schema, data types, semantics, version, and specific consumers.
3. Extension fields are optional for clients that do not support them; the standard part remains sufficient for basic error handling.
4. Do not alter the meaning of `error`, `description`, or HTTP status through extensions.
5. Do not include secrets, stack traces, or internal topology in extensions.
6. Maintain contract tests with each platform/adapter that actually reads the extension.
7. Have a versioning and deprecation plan when integrations stop using the fields.

For example, an extension can provide `supportReference` or a link to the broker's support page. If using a URL, ensure the URL contains no tokens and is accessible to the intended audience. Do not expose internal admin URLs or paths that only work inside a private network to external platforms.

Do not add fields like `providerResponse`, `stackTrace`, `requestBody`, `debugInfo`, or `credentials` to the error body. They are unnecessary for clients and create data leakage risks.

## 14. Security and Redaction in Errors

Error responses are often persisted in platform logs, CLI output, tickets, or telemetry. The broker must protect error contents just like it protects logs:

- Do not echo passwords, tokens, private keys, Authorization headers, or cookies.
- Do not return connection strings with credentials or URL queries containing API keys.
- Do not return SQL, stack traces, table names, file paths, or internal hostnames.
- Do not return raw provider responses, request bodies, or serialized DTOs.
- Do not expose tenant IDs or sensitive instance metadata unless necessary.
- Use random/opaque reference IDs to correlate with sanitized logs.
- Log only safe fields such as operation ID, error category, controlled provider request ID, and processing duration.

Example of a safe response:

```json
{
  "error": "ProviderUnavailable",
  "description": "Unable to complete the operation. Reference ID: op-7f2a91."
}
```

This example still uses `ProviderUnavailable` as an illustrative integration code; if the platform does not understand custom codes, the broker should rely on standard contract-compliant status codes and descriptions. Reference IDs should not grant access to logs or resources without authentication.

## 15. Testing the Error Contract

Testing must verify status codes, bodies, and compatibility:

1. Validation errors return status and JSON body according to the OSB API mapping.
2. `description` always has safe, understandable, non-empty content in contract-compliant error responses.
3. `error` contains only standard codes or agreed extension codes; no class names.
4. `AsyncRequired` uses the proper status and description so the platform knows to enable `accepts_incomplete`.
5. Async operation failures after acceptance are represented via `last_operation.state=failed`, not mistaken for HTTP errors on polling requests.
6. Extensions have valid schemas and clients not supporting extensions can still handle the standard parts.
7. No password/token sentinels appear in responses, logs, traces, or metrics.
8. Provider 429/5xx/timeouts are classified properly and do not trigger unsafe retries.
9. Exception handlers do not override Spring Cloud Open Service Broker's error mappings.
10. Error codes/statuses are tested per endpoint: catalog, provision, update, bind, unbind, deprovision, and last_operation.

Example MockMvc response test for an illustrative internal endpoint:

```java
mockMvc.perform(post("/internal/provision")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"storage_gb\":-1}"))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.description").isNotEmpty())
    .andExpect(jsonPath("$.description").value(
            not(containsString("TEST_SECRET"))));
```

For framework-provided OSB endpoints, write contract tests against the actual OSB routes and verify the serialized JSON. Do not only unit-test the mapper, because controller advice or framework handlers may alter the final outcome.

## 16. Pre-Release Checklist

- HTTP status accurately reflects the semantics of the OSB API endpoint.
- Error body contains a clear and safe `description`.
- `error` uses standard codes when defined by the specification; custom codes are explicitly agreed upon.
- Raw exceptions or provider responses are never serialized.
- `AsyncRequired` and other standard codes are handled according to the API version.
- Async operation failures are represented via `last_operation` after the request has been accepted.
- Extensions have a specific namespace, schema, version, and consumer.
- Clients that do not support extensions can still use the standard response parts.
- Retry guidance does not encourage repeating non-idempotent side effects.
- `Retry-After` is used only when appropriate and with a reliable value.
- Secrets, stack traces, SQL, and internal topology do not appear in bodies or logs.
- Contract tests run through actual OSB endpoints and verify status/body.

A well-designed error structure helps the platform handle failed requests properly and helps humans know the next step. Keep HTTP statuses semantically accurate, use `error` as a stable identifier when supported by the contract, write concise and safe `description` messages, and add extensions only when a specific platform has agreed on how to use them. In Spring Cloud Service Broker, a clean mapping layer between internal exceptions and the OSB error contract keeps the API consistent across providers, lifecycle operations, and releases.
