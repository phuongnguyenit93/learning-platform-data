# Diagnosable Error Descriptions Without Leaking Credentials or Customer Data

A service broker must respond clearly when a provision, update, bind, unbind, or deprovision request fails. Operators need to know which step failed, whether the error is retryable or requires a configuration fix, and where to look up details. The platform also needs an appropriate response to decide on retries or display messages to users.

However, operationally useful information does not mean dumping full exceptions, request bodies, or provider responses into HTTP responses. Those payloads can contain passwords, tokens, connection strings, personal data, internal resource names, or details about other tenants. In the **SPRING_CLOUD_SERVICE_BROKER** module, you must design two distinct layers of information: **access-controlled internal diagnostics** and **safe caller-facing error descriptions**.

This lesson covers classifying errors, mapping errors according to the Open Service Broker API (OSB API), designing error codes and correlation IDs, writing structured logs with redaction, protecting multi-tenant data, handling provider errors, and testing to ensure credentials and customer data never appear in responses, logs, or traces.

## 1. Diagnosing Errors Without Exposing Sensitive Data

When a request fails, different audiences need different information:

- **The calling platform** needs to know whether the request is invalid, the resource does not exist, an operation conflicts, or a transient failure occurred.
- **Service users** need to know the next action, such as checking the plan, waiting for an operation, or contacting support.
- **Broker operators** need to pinpoint the operation, provider, processing step, and technical root cause.
- **Security teams** need to know whether the failure involves authentication, authorization, cross-tenant access, or data leakage.

A single message cannot serve all purposes. Returning raw exception messages to clients risks leaking internal details. Returning only `"Internal error"` makes troubleshooting difficult for platforms and operators.

Separate information into two layers:

| Information layer | Audience | Appropriate content |
|---|---|---|
| Public error description | Platform or consumer | Short, safe description with actionable guidance |
| Internal diagnostic event | Authorized operations team | Error code, exception class, operation ID, provider request reference, step, retry classification, and controlled stack trace |

For example, suppose a provider returns an authentication error alongside a request body containing a username and endpoint. The public response can say: "The broker could not complete the request with the provider. Please try again later; if the issue persists, provide the support reference ID." Internal logs can record the provider status, exception class, adapter, operation ID, and vetted provider request ID, without recording credentials or the request body.

Core principle: the caller needs to know **what happened at an actionable level**, while sensitive details belong strictly in internal systems with access controls.

## 2. Open Service Broker API Error Contract

The OSB API defines endpoints and response behaviors for the lifecycle of service instances and bindings. When a request cannot be processed, the broker must return an appropriate HTTP status and an error response matching the API contract.

The standard OSB API error body format is a JSON object containing a `description` field:

~~~json
{
  "description": "The requested service instance is not available."
}
~~~

`description` must be clear enough for the platform to understand the outcome, while containing no stack traces, Java class names, SQL, tokens, passwords, connection strings, or raw provider content.

Do not invent a custom error schema and assume every OSB platform understands it. If internal error codes or platform-specific extensions are needed, store them in logs or use an extension agreed upon by both sides. Standard responses must remain compatible with the OSB API version advertised by the broker.

### Choosing HTTP Statuses Semantically

The table below serves as a design guide. Actual statuses must follow the endpoint, OSB API version, request conditions, and integration platform rules.

| Scenario group | Typical HTTP status | Safe description |
|---|---:|---|
| Invalid JSON or query | 400 Bad Request | Request is malformed or missing required fields |
| Missing or invalid authentication | 401 Unauthorized | Broker could not authenticate the caller |
| Caller lacks permission | 403 Forbidden | Caller is not permitted to perform the operation |
| Instance or binding does not exist within permitted scope | 404 Not Found | Requested resource was not found |
| Request conflicts with current state | 409 Conflict | Resource currently has an incompatible operation |
| Syntactically valid parameters fail policy | 422 Unprocessable Entity | Requested value is not supported by the service or plan |
| Broker encounters unexpected error | 500 Internal Server Error | Broker could not complete the request |
| Provider temporarily unavailable | 502/503 per architecture and contract | Provider is temporarily unable to process |
| Provider or dependency timeout | 504 Gateway Timeout when matching gateway role | Outcome not received within allowed time |

Do not return a success status merely to indicate that the broker enqueued the request, unless the endpoint and OSB API permit asynchronous operations. For operations supporting `accepts_incomplete`, the broker must follow the async response and `last_operation` contract. For endpoints that do not support async that way, return an appropriate error rather than inventing a custom protocol.

### Do Not Disclose the Existence of Other Tenants' Resources

When a caller requests an instance belonging to another tenant, replying "the instance exists but you lack permission" can leak information. Depending on security policy and platform contract, the broker can return the same not-found response for both cases: non-existent and outside the caller's scope.

This rule must be applied consistently to instances, bindings, secrets, and provider resource references.

## 3. Classifying Internal Errors Before Constructing Responses

Do not map every exception to HTTP 500. The broker must classify errors by cause and handleability.

An internal taxonomy might include:

| Error category | Examples | Retryable? | Handling guidance |
|---|---|---|---|
| `REQUEST_INVALID` | Missing field, wrong data type | No | Fix request |
| `AUTHENTICATION_FAILED` | Invalid token | Do not auto-retry | Re-authenticate caller |
| `AUTHORIZATION_DENIED` | Caller lacks permission | No | Check roles and policies |
| `RESOURCE_NOT_FOUND` | Instance or binding does not exist | Usually no | Check ID and scope |
| `STATE_CONFLICT` | Instance updating or deprovisioning | Conditionally | Wait for current operation |
| `PLAN_NOT_SUPPORTED` | Unsupported plan or capability | No | Choose valid plan/operation |
| `QUOTA_EXCEEDED` | Tenant exhausted quota | Possibly after quota changes | Free resources or request more quota |
| `PROVIDER_RATE_LIMITED` | Provider returned 429 | Yes | Retry per `Retry-After`/backoff |
| `PROVIDER_UNAVAILABLE` | Provider 5xx or connection drop | Yes | Bounded retry |
| `PROVIDER_TIMEOUT_UNKNOWN` | Timeout after potential side effects | Undecided | Reconcile before retrying |
| `SECRET_STORE_UNAVAILABLE` | Secret manager unreachable | Conditionally | Recover or compensate |
| `INTERNAL_UNEXPECTED` | Unclassified error | Not by default | Investigate via correlation ID |

This classification is an internal model, not a mandatory list of OSB API error codes.

### Decoupling Categories from Exception Classes

Do not let controllers or handlers infer retryability solely from exception class names. A single `WebClientResponseException` can represent 400, 403, 429, or 503; each case requires different handling.

Map errors in the adapter or service layer into a stable error descriptor:

~~~java
public enum BrokerErrorCode {
    REQUEST_INVALID,
    RESOURCE_NOT_FOUND,
    STATE_CONFLICT,
    QUOTA_EXCEEDED,
    PROVIDER_RATE_LIMITED,
    PROVIDER_UNAVAILABLE,
    PROVIDER_TIMEOUT_UNKNOWN,
    SECRET_STORE_UNAVAILABLE,
    INTERNAL_UNEXPECTED
}

public record BrokerFailure(
    BrokerErrorCode code,
    boolean retryable,
    String safeDescription,
    String operationId,
    Throwable cause
) {}
~~~

This is an illustrative application model. In production, do not use `safeDescription` to store raw exception messages. Public descriptions should be selected from controlled templates keyed by error code; `cause` should only be used in internal redacted logging pipelines.

## 4. Writing Actionable Public Descriptions

A good error description usually answers three questions:

1. At what level did the request fail?
2. What can the caller do next?
3. If support is needed, what reference ID should be provided?

Examples:

| Scenario | Recommended description |
|---|---|
| Invalid parameters | "One or more parameters are not supported by the service plan. Check the configuration and resubmit the request." |
| Instance has active operation | "The service instance is being processed by another operation. Wait for that operation to finish and try again." |
| Insufficient quota | "The request exceeds the account's current limit. Check usage or request a quota adjustment." |
| Temporary provider failure | "The service provider is temporarily unavailable. Please try again later." |
| Indeterminate provider outcome | "The broker could not confirm the operation outcome. Do not send a replacement request; check the status or contact support with the reference ID." |
| Internal error | "The broker could not complete the request. Contact support and provide the reference ID." |
| Unauthorized caller | "You are not permitted to perform this operation." |

Do not include request values in messages if they might contain customer data. For example, instead of returning "Database orders-prod-customer-17 could not be created because user alice@example.com lacks permission," return a general message with a reference ID.

### What Error Descriptions Must Never Contain

- Passwords, access tokens, API keys, private keys, or certificates.
- `Authorization`, `Cookie`, `Set-Cookie`, or session tokens.
- Connection strings with userinfo.
- Verbatim provider request/response bodies.
- SQL queries containing customer data literals.
- Customer names, emails, phone numbers, or identifying data unless necessary.
- File paths, internal hostnames, private IPs, or cluster names.
- Stack traces, package names, class names, or source line numbers.
- Unsanitized exception messages returned by SDKs/providers.
- Secret references that could be used to access a secret manager.

## 5. Using Stable Error Codes and Correlation IDs

Internal error codes help operations teams categorize failures without reading sensitive payloads. Codes should remain stable across releases and never embed customer data or infrastructure details.

Example internal log:

~~~json
{
  "timestamp": "2026-11-27T10:15:30Z",
  "level": "ERROR",
  "event": "broker_operation_failed",
  "error_code": "PROVIDER_TIMEOUT_UNKNOWN",
  "operation_type": "PROVISION",
  "operation_id": "op-opaque-72f4",
  "instance_ref": "inst-opaque-19a2",
  "provider": "database-provider",
  "provider_request_id": "req-opaque-5510",
  "retryable": false,
  "outcome": "RECONCILIATION_REQUIRED",
  "correlation_id": "corr-opaque-8d21"
}
~~~

The identifiers in this example are synthetic placeholder values. Logs contain no request bodies, passwords, usernames, database names, or tenant payloads.

Correlation IDs connect logs across gateways, brokers, adapters, and workers. They can be accepted from a trusted header or generated at the request boundary. If accepting a caller-supplied value, constrain length and allowed characters and guard against log injection. Never log an arbitrary header string as a correlation ID without validation.

A correlation ID is not a credential and must never replace an access token. It serves purely to correlate related events.

### Distinguishing Identifiers

| Identifier | Purpose | Should be returned to caller? |
|---|---|---|
| `correlationId` | Link logs/traces for a request | Optionally, if opaque and designed for support |
| `operationId` | Track async OSB operation | Yes, per OSB contract |
| `instanceId`/`bindingId` | Identify resources in API | Already present in request or response per contract |
| `providerRequestId` | Reconcile with provider | Only if provider and policy permit |
| `internalResourceId` | Internal database/cluster ID | No need to return |
| `secretRef` | Reference into secret manager | Never return |

If a public description includes a support reference, use a correlation ID or random opaque support reference—never sequential database IDs or provider resource IDs.

## 6. Allowlist-Based Structured Logging

Structured logs allow querying by error code, operation type, provider, and state. However, structured logging does not automatically make data safe. If you log an entire request object as JSON, secrets are still recorded.

Select fields via an allowlist:

**Permitted when needed and controlled**
- timestamp, log level, event name.
- error code and exception class.
- operation type and state.
- opaque operation ID, correlation ID.
- provider name or adapter name.
- HTTP status from provider.
- provider request ID if non-sensitive.
- retry attempt, duration, and outcome.
- internal step name containing no customer data.

**Do not log by default**
- request/response bodies.
- `Authorization` and `Cookie` headers.
- credentials objects.
- query parameters that may contain secrets.
- user-supplied parameters.
- raw provider error bodies.
- SQL bind values.
- `object.toString()` of requests, responses, or entities.
- secret manager paths if paths contain tenant or sensitive resource names.

Example of safe logging in Java:

~~~java
log.error(
    "Broker operation failed: code={}, operationType={}, "
        + "operationId={}, correlationId={}, providerStatus={}",
    failure.code(),
    operation.type(),
    operation.id(),
    correlationId,
    providerStatus
);
~~~

Do not pass full exception messages into placeholders if the SDK might embed sensitive requests or responses in the message. You can log exception classes and stack traces to a protected internal sink, but inspect stack traces and cause chains because some client libraries embed URLs or response bodies in exceptions.

If stack traces risk carrying sensitive data, use normalized exceptions or route detailed logs through an access-controlled, redacted sink. Do not enable body/header wire logging on `WebClient` or HTTP clients in production without tested filters.

## 7. Redaction: Masking Data Before Logging

Redaction replaces or strips sensitive data before writing. However, denylist-based redaction easily misses newly introduced field names. A safer design logs only allowlisted fields, using redaction as an additional defense layer.

Fields typically requiring masking:

~~~text
password
passwd
client_secret
access_token
refresh_token
api_key
authorization
cookie
set-cookie
private_key
client_assertion
credential
connection_string
uri
~~~

This list is only illustrative. Field names vary across providers and services. Classify data according to actual schemas rather than relying solely on key names.

Example data structure before redaction:

~~~json
{
  "username": "orders_app",
  "password": "very-secret",
  "host": "db.internal",
  "port": 5432
}
~~~

Filtered log output:

~~~json
{
  "username": "[REDACTED]",
  "password": "[REDACTED]",
  "host": "[REDACTED]",
  "port": 5432
}
~~~

In many systems, logging even username and host is unnecessary. Better yet, omit credentials objects from logs entirely, keeping only an opaque binding ID and provider request ID.

### Masking Data Across Formats

Secrets can appear inside:

- JSON fields.
- URL userinfo such as `scheme://user:password@host`.
- Query parameters such as `token=...`.
- HTTP headers.
- Exception messages.
- SQL statements and bind parameters.
- Serialized YAML or configuration.
- Nested objects or collections.
- Multi-line text from providers.

A redactor that only checks JSON keys named `password` will miss tokens inside URLs or headers. Minimize exposure by not logging payloads, then test redaction across every format actually used.

### Do Not Mutate Business Data Just for Logging

Never modify live request parameters or credentials during redaction. Create a dedicated logging representation, apply allowlisting/redaction to the copy, and never pass the masked copy to provider adapters.

## 8. Preventing Customer Data from Entering Exceptions

A validation error can arise from customer input. If an exception message concatenates that raw value directly, logs and responses may expose sensitive data.

Unsafe example:

~~~java
throw new InvalidParameterException(
    "Invalid customer email: " + request.getParameters().get("email"));
~~~

Safer approach:

~~~java
throw new BrokerValidationException(
    BrokerErrorCode.REQUEST_INVALID,
    "A supplied parameter does not satisfy the service policy."
);
~~~

If you need to know which field failed, log an allowlisted field name and rule code without logging the value:

~~~json
{
  "event": "parameter_validation_failed",
  "error_code": "REQUEST_INVALID",
  "field": "backup_retention_days",
  "rule": "VALUE_OUT_OF_RANGE",
  "correlation_id": "corr-opaque-8d21"
}
~~~

Field names must also be controlled. If requests permit customer-supplied dynamic keys, do not log raw keys before validation. Cap length and allowed characters in field names to prevent log injection or log flooding.

## 9. Mapping Provider Errors to Broker Errors

Providers typically have their own error codes and messages. Never forward raw provider response bodies into OSB responses.

Build an adapter layer to translate provider errors into internal categories:

| Provider result | Broker category | Public description |
|---|---|---|
| 401/403 from provider service account | `PROVIDER_AUTHORIZATION` | Broker could not complete the operation with the provider |
| 404 resource when broker expects existence | `PROVIDER_RESOURCE_MISSING` | Unable to determine resource state; inspection required |
| 409 resource conflict | `STATE_CONFLICT` or `PROVIDER_CONFLICT` | Resource is in an incompatible state |
| 429 rate limit | `PROVIDER_RATE_LIMITED` | Provider is rate limiting requests; try again later |
| 5xx | `PROVIDER_UNAVAILABLE` | Provider is temporarily unavailable |
| Timeout after potential side effects | `PROVIDER_TIMEOUT_UNKNOWN` | Outcome unconfirmed; check status before resending |
| Validation error from provider | `REQUEST_INVALID` or `PLAN_NOT_SUPPORTED` | Request is not supported by the service plan |

Mappings must reflect endpoint and provider semantics. For example, a provider returning 404 may mean the resource was deleted or the account/region is wrong; do not always turn it into a user-facing "not found" error.

### Keep Provider Request ID, Drop Provider Body

A provider request ID is often valuable for support. You can persist this ID if the provider confirms it is not a secret and contains no customer data. Never save the entire error body just to retain the request ID; parse the known identifier field and discard the rest.

If a provider returns a message like "authentication failed for user ... with token ...", the broker only needs to record provider status, request ID, adapter, and category. Public responses use a safe template.

## 10. Distinguishing Retryable Errors from Indeterminate Outcomes

A retryable failure is not the same as an unknown outcome.

**Retryable failure**: the broker knows the operation created no side effects, or the provider confirmed the request was temporarily rejected. Retrying with backoff is safe.

**Unknown outcome**: the broker does not know whether the provider executed side effects. For example, a timeout after sending a database creation call. Retrying immediately could create duplicate resources; compensating immediately could mistakenly delete or miss resources.

For unknown outcomes:

1. Persist operation state as `UNKNOWN` or `RECONCILIATION_REQUIRED`.
2. Retain the idempotency key and provider request reference.
3. Query the provider using a stable external reference.
4. If the resource exists and belongs to the operation, update state to reflect reality.
5. If the provider confirms no execution occurred, retry with the same key if supported by the provider.
6. If still indeterminate, move to bounded retry/reconciliation or manual repair.

Never return a message saying "the operation definitely failed" when the broker has no proof. The public message should state that the outcome is unconfirmed and instruct the caller not to submit a duplicate replacement request that could cause duplicate side effects.

## 11. Protecting Multi-Tenant Data

A service broker may manage multiple organizations, spaces, projects, or tenants. Errors must never expose the existence or data of other tenants.

Rules:

- Verify tenant ownership before reading instances, bindings, or secrets.
- Query the database scoped by both resource ID and tenant scope wherever the model permits.
- Never include tenant names, emails, organization metadata, or parameters in public errors.
- Never use provider resource IDs as public support references.
- Never return exploitable differences between "does not exist" and "exists under another tenant" if policy requires hiding existence.
- Never use raw tenant IDs as high-cardinality metric labels.
- Separate log-reading and secret-reading permissions by role.
- Derive tenant context from authenticated identity; never trust context body fields submitted by callers directly.

For instance, a bind request references another tenant's instance. The broker must stop before reading secrets or calling the provider. The public response must not reveal the service name, plan, owner, or state of that other instance.

### Avoiding Timing and Log Leakage

Even when response bodies are identical, large processing-time discrepancies can reveal whether a resource exists. Not every endpoint requires strict timing equalization, but avoid performing extra lookups or verbose logging before verifying ownership.

Internal audits can record the true reason such as `TENANT_SCOPE_MISMATCH`, restricted strictly to authorized personnel.

## 12. Correlation IDs in Spring WebFlux

In reactive applications, requests can hop across multiple operators and threads. Do not rely casually on `ThreadLocal` to hold correlation IDs. Use Reactor `Context` or Spring tracing integrations to propagate metadata through the pipeline.

An illustrative filter:

~~~java
@Component
public class CorrelationIdWebFilter implements WebFilter {

    private static final String HEADER = "X-Correlation-ID";

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        String correlationId = resolveTrustedOrGenerate(
            exchange.getRequest().getHeaders().getFirst(HEADER));

        exchange.getResponse().getHeaders()
            .set(HEADER, correlationId);

        return chain.filter(exchange)
            .contextWrite(context ->
                context.put("correlationId", correlationId));
    }

    private String resolveTrustedOrGenerate(String supplied) {
        if (supplied != null
                && supplied.matches("[A-Za-z0-9_-]{8,64}")) {
            return supplied;
        }
        return UUID.randomUUID().toString();
    }
}
~~~

This is a structural example; adapt it to how your application integrates Spring Security, tracing, and gateways. If an upstream gateway already generates a trusted correlation ID, prefer that value. Never use a correlation ID as an authentication mechanism.

When logging inside a reactive pipeline, read correlation metadata from Reactor `Context` or use Micrometer Tracing compatible with your Spring Boot version. Do not generate a brand-new ID in each service layer if you want end-to-end request correlation.

If a worker executes asynchronously after the HTTP request finishes, persist the correlation ID in the operation record or outbox event so the worker attaches the same trace/reference. Never place credentials into Reactor `Context` or baggage.

## 13. Logs, Traces, and Metrics Are All Potential Leak Channels

HTTP responses are not the only place requiring redaction. Sensitive data can leak into multiple observability systems.

### Logs

- Select fields via allowlist.
- Do not log request and response bodies by default.
- Restrict read permissions and retention.
- Encrypt in transit and at rest per platform policy.
- Prevent log injection by normalizing newlines and control characters.
- Never allow users to inject arbitrary free-text messages into logs unrestrictedly.

### Distributed Traces

- Never attach credentials, request bodies, or SQL bind values to span attributes.
- Use controlled error codes, operation types, and provider names.
- Review exception events because messages may contain URLs or response bodies.
- Keep baggage limited to non-sensitive metadata and bounded in size.

### Metrics

- Use low-cardinality labels such as operation type, error category, and provider class.
- Never use instance IDs, binding IDs, emails, tenant names, or tokens as labels.
- Count errors by category rather than free-form messages.
- Never attach descriptions containing customer data to metric exemplars.

A system might redact logs cleanly yet still leak data through traces or metrics. Test the entire observability pipeline.

## 14. Error Handling at the Spring Layer

Maintain a centralized mapping layer to convert internal exceptions into safe responses. Services and provider adapters throw typed exceptions or clear error codes; the HTTP boundary layer determines the status and description per the OSB contract.

An illustrative mapper:

~~~java
public record PublicBrokerError(
    HttpStatus status,
    String description
) {}

@Component
public class BrokerErrorMapper {

    public PublicBrokerError toPublicError(Throwable error) {
        if (error instanceof BrokerValidationException) {
            return new PublicBrokerError(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "The request does not satisfy the service policy."
            );
        }

        if (error instanceof BrokerStateConflictException) {
            return new PublicBrokerError(
                HttpStatus.CONFLICT,
                "The service instance is busy with another operation."
            );
        }

        if (error instanceof ProviderUnavailableException) {
            return new PublicBrokerError(
                HttpStatus.SERVICE_UNAVAILABLE,
                "The service provider is temporarily unavailable."
            );
        }

        return new PublicBrokerError(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "The broker could not complete the request. "
                + "Contact support with the correlation reference."
        );
    }
}
~~~

This is an internal example illustrating mapping, not a built-in API of Spring Cloud Open Service Broker. Map statuses and bodies according to the endpoint/OSB version and the exception-handling mechanism of your active framework.

### Never Return error.getMessage() Directly

Do not write:

~~~java
return response.status(500)
    .bodyValue(Map.of("description", error.getMessage()));
~~~

Exception messages may contain provider URLs, SQL, credentials, or user input. Instead, the mapper selects a description from controlled templates based on the error type.

### Preserve Root Causes for Internal Logs

After constructing a public error, still log the internal error with correlation ID and operation ID. Record the exception class, controlled stack trace, and error code. Never discard the root cause when wrapping exceptions; preserve the cause chain safely for operations troubleshooting.

If the framework already provides an OSB error handler, extend or configure it via supported extension points. Avoid adding a global `WebExceptionHandler` that overrides all framework responses without integration tests across all endpoints.

## 15. Preventing Log Injection and Malicious Inputs

Callers can send strings containing newlines, tabs, or control characters in parameters, headers, or identifiers. If logged raw, a single input can forge multiple log lines or break parsers.

Countermeasures:

- Cap lengths of correlation IDs, operation IDs, and field names.
- Allow only safe character sets for each identifier.
- Use a structured logger rather than free-form string concatenation.
- Strip or encode CR, LF, and control characters before logging permitted input fields.
- Never log raw parameter values.
- Bound the size of error descriptions.
- Never dump unvalidated JSON provider bodies into logs.
- Use parsers with depth and size limits when processing error responses.

Do not try to "sanitize" arbitrary strings and log everything. A safer strategy is logging only validated fields with clear operational purposes.

## 16. Auditing and Retention for Diagnostic Data

Diagnostic logs can still contain sensitive operational metadata even after credentials are stripped. Define:

- Who can read logs and traces?
- Who is authorized to view provider request IDs or tenant references?
- How long are logs retained?
- How is data deleted when retention expires?
- Is log access itself audited?
- Should security logs be separated from application logs?
- Do log backups enforce the same protection policies?

Do not retain stack traces or provider payloads indefinitely. If incident evidence must be preserved, store it in restricted storage with an approved retention limit. Never paste secrets into tickets, chat, or support docs.

A support reference should allow staff to locate an operation internally without asking users to send credentials or raw payloads.

## 17. End-to-End Error Handling Flow Example

Suppose the platform sends a provision request. The broker reserves an instance, calls the provider to create a database, and hits a timeout. The provider may have created the resource while the response was lost.

A safe flow:

1. Broker generates a correlation ID and operation ID.
2. Persists the request fingerprint and operation state in the database.
3. Calls the provider with a stable idempotency key.
4. Timeout occurs; broker classifies `PROVIDER_TIMEOUT_UNKNOWN`.
5. Persists state `RECONCILIATION_REQUIRED` rather than marking definitive failure.
6. Emits structured log with operation ID, provider adapter, error code, and correlation ID; logs no bodies or credentials.
7. If the OSB request accepts async, returns an async response per contract and lets the platform poll `last_operation`.
8. Worker queries the provider by external reference.
9. If the resource exists, worker saves the provider resource ID and proceeds with remaining provision steps.
10. If the provider confirms creation did not occur, worker retries with the same idempotency key.
11. Once the operation reaches a terminal outcome, `last_operation` returns the corresponding state.
12. If it ends in failure, the public description uses a safe template and support reference for operator lookup.

If the request did not accept async and the broker could not finish synchronously, return an error per the OSB contract. The broker must still retain the unknown state and run internal reconciliation; never delete the operation record just because the HTTP request ended.

## 18. Testing to Prove Zero Data Leakage

Security testing must inspect both response contents and all observability sinks.

| Case | Verification target |
|---|---|
| Provider exception contains password | Public response and logs contain no password |
| URL contains userinfo | Username/password never appear in logs |
| `Authorization` header | Never appears in logs or traces |
| Provider error body contains PII | Only safe error category and provider request ID stored |
| Validation error involves email input | Response does not echo email |
| Tenant scope mismatch | Does not expose another instance or tenant |
| Timeout with unknown outcome | Message does not falsely assert operation failed |
| Correlation ID contains newline | Rejected or replaced with fresh ID |
| Overly long error description | Truncated/bounded per policy |
| Nested credentials object | Never appears in structured logs |
| Trace exception event | Contains no request body or secrets |
| Metric labels | Contain no instance IDs, emails, or tenant identifiers |
| Retryable provider 429 | Category and retry policy recorded accurately |
| Unexpected failure | Caller receives generic message and support reference |

A test can inject a unique secret sentinel, such as `TEST_SECRET_DO_NOT_LOG_9f31`, into requests, provider exceptions, and mocked responses. After execution, search for the sentinel across HTTP responses, application logs, trace exports, and test captures. The sentinel must be absent from every unauthorized channel.

Beyond automated tests, inspect production logging settings: `WebClient` wiretap, HTTP access logs, SQL logging, actuator endpoints, and APM agents. An application-level redactor cannot protect data if another library independently logs raw request bodies.

## 19. Common Mistakes

**Returning `exception.getMessage()` directly to callers.** Messages can expose provider URLs, SQL, usernames, or tokens. Use controlled error codes and description templates.

**Masking only JSON keys named `password`.** Secrets can hide in URLs, headers, nested objects, or stack traces. Prefer allowlist logging and test across formats.

**Logging full requests/responses for debugging.** This easily exposes parameters, context, and credentials. Log operation references and minimal metadata.

**Using a single message for every failure.** Callers cannot tell whether to fix the request, wait for an operation, or retry. Classify errors and give safe guidance.

**Exposing tenant ownership details.** Responses can disclose other customers' instances or data. Check tenant scope before reading resources and return consistent responses.

**Treating every timeout as retryable.** Timeouts can happen after side effects. Use `UNKNOWN` and reconcile before retrying.

**Logging arbitrary correlation IDs.** Strings with newlines or excessive length enable log injection. Validate or regenerate IDs.

**Protecting only application logs.** Traces, metrics, access logs, provider SDKs, and SQL loggers can also leak secrets. Test every sink.

**Putting credentials in support tickets.** Support staff do not need passwords to locate an operation. Use support references and controlled internal access.

**Using customer data in metric labels.** Causes high cardinality and information leakage. Use only low-cardinality categories and operation types.

## 20. Implementation Principles in Spring Cloud Service Broker

In a Spring Cloud Open Service Broker application, build a stable error taxonomy across business services and provider adapters. The HTTP boundary maps categories to OSB API–compatible statuses and descriptions. Public descriptions must come from vetted templates, never directly from `Throwable` or raw provider response bodies.

Generate or validate correlation IDs at the request boundary, propagate them via Reactor `Context`, and store them alongside operations/outbox records so workers continue the same diagnostic trail. Emit allowlist-based structured logs capturing only error codes, operation types, states, safe provider references, and durations. Never log request bodies, credential objects, authorization headers, or unvetted exception messages.

For provider errors, distinguish permanent failures, transient failures, and unknown outcomes. Timeouts after potential side effects require reconciliation before retrying or compensating. Enforce tenant ownership before accessing resources and prevent public responses from revealing out-of-scope resources.

Finally, verify with secret sentinels across responses, logs, traces, and metrics; audit HTTP client, SQL logger, and APM configurations as well. A broker with strong diagnostics enables operations teams to locate operations and root causes without exposing credentials or customer data to callers or unauthorized observability systems.
