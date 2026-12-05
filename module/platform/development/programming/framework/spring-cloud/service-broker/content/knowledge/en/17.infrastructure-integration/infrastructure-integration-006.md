# Classifying Provider Errors into Appropriate OSB Errors

Spring Cloud Service Broker typically acts as an intermediary between a platform and one or more resource-providing systems. When Cloud Foundry, Kubernetes, or another platform calls the broker to provision, update, bind, or deprovision, the broker in turn calls downstream provider APIs. A provider may return HTTP errors, business error codes, timeouts, or malformed responses. The broker must classify those errors and translate them into responses conforming to the Open Service Broker API (OSB API).

Error mapping is not simply copying the status code and message from the provider. The broker needs to determine whether the error originated from the platform's request, from platform-to-broker authentication, from the broker's integration configuration, or from the provider. The same HTTP status code can mean different things depending on the operation and resource state. Proper mapping tells the platform when to fix the request, when to retry, when an operation is still running, and when operator intervention is required.

## 1. Error Layers in a Service Broker

An OSB request can traverse multiple layers:

1. The platform sends a request to the broker.
2. The broker authenticates the caller, checks the OSB API version, and validates input.
3. The broker checks the service instance, plan, binding, and operation state in its database.
4. The adapter translates the request into provider-appropriate commands.
5. The provider processes the command and returns a response or error.
6. The broker updates state, returns an OSB response, and writes logs.

Errors should be classified by origin and root cause:

| Layer | Example | Party Able to Resolve |
|---|---|---|
| Request/platform | Malformed JSON, missing service ID, invalid plan | Platform or API caller |
| Platform-to-broker authentication | Wrong broker credentials, caller lacks permission | Platform administrator or broker administrator |
| Broker business state | Instance does not exist, another operation is in progress | Platform waits/retries or handles according to instance state |
| Broker-provider integration | Expired provider credentials, misconfigured endpoint | Broker operator |
| Transient provider error | Rate limit, service unavailable, timeout | Broker retry or platform retry per response |
| Provider business rejection | Quota exhausted, unsupported configuration, resource conflict | Platform/user or provider administrator |
| Provider response error | Invalid JSON, missing external resource ID | Adapter developer/operator |

A crucial distinction is between caller authentication and provider authentication. For example, the broker calls a provider using a service account and receives HTTP 401. That does not mean the platform sent wrong credentials when calling the broker. If the broker returns 401 to the platform in this scenario, the platform might mistakenly rotate broker credentials without resolving the real integration error.

## 2. OSB API Error Response Structure

The OSB API uses JSON error responses with two main fields:

    {
      "error": "ProviderUnavailable",
      "description": "The service provider is temporarily unavailable."
    }

The `error` field is a stable error code that clients or platforms can classify. The `description` field provides a safe explanation for operators or API callers. For broker-defined errors, error code names should be consistent and not depend directly on provider message strings.

Principles:

- Return an HTTP status that accurately reflects error semantics per the OSB API and HTTP contracts.
- Use stable, documented error codes that do not change with locale or provider messages.
- Keep `description` concise and free of stack traces, tokens, passwords, internal addresses, or sensitive payloads.
- Never return raw provider error responses verbatim if they could contain infrastructure details.
- Keep technical details in internal logs, linked with the request ID and provider request ID if available.
- Only return an error response after confirming whether the broker accepted the operation.

Error codes like `AsyncRequired`, `ConcurrencyError`, `InstanceAlreadyExists`, `BindingAlreadyExists`, or `PlanChangeNotSupported` are used in corresponding OSB scenarios. For provider-specific errors, the broker can define stable codes such as `ProviderUnavailable`, `ProviderTimeout`, or `ProviderConfigurationError`. Custom codes must be treated as broker conventions rather than standard codes universally recognized by every OSB platform.

## 3. HTTP Status and OSB Error Mapping Table

The following table provides common classification guidelines. Cross-check against the OSB API version and target platform compatibility; do not blindly forward a provider status code as the same status to the platform.

| Situation at Broker | Suggested HTTP Response | Suggested Error Code | Meaning for Platform |
|---|---:|---|---|
| Request missing fields or malformed | 400 | BadRequest | Fix request before resending |
| Caller authentication failed | 401 | Unauthorized | Verify credentials for calling the broker |
| Caller lacks permission | 403 | Forbidden | Check permissions and platform scope |
| Service, plan, instance, or binding does not exist | 404 | Service/Plan/Instance/BindingNotFound per broker contract | Verify IDs and resource scope |
| Instance or binding already exists with incompatible data | 409 | InstanceAlreadyExists or BindingAlreadyExists | Handle resource conflict |
| Another mutation is running on the instance | 409 | ConcurrencyError | Wait for current operation then retry |
| Broker requires async but platform disallows incomplete operations | 422 | AsyncRequired | Resend with `accepts_incomplete=true` if platform supports it |
| Plan update is not supported | 422 | PlanChangeNotSupported | Choose a supported plan or workflow |
| Request is syntactically valid but violates business policy | 422 | Stable business code, e.g., QuotaExceeded | Adjust selection or quota |
| Provider temporarily unavailable, async operation not yet accepted | 503 | ProviderUnavailable | May retry later |
| Provider timed out and broker acts as gateway | 504 | ProviderTimeout | Outcome may be unknown; safe retry required |
| Provider returned error or invalid response | 502 | ProviderError | Broker did not receive a valid upstream response |
| Unexpected internal broker error | 500 | InternalError | Broker encountered an internal failure |

502, 503, and 504 are HTTP statuses with gateway/service availability semantics; they are useful when the broker acts as an intermediary calling providers. If the target platform or OSB implementation version restricts 5xx statuses, verify compatibility and consider returning 500 with a stable broker error code. Regardless of status chosen, never blur caller errors with provider integration errors.

429 can be appropriate when the broker itself is rate-limiting callers. When a provider returns 429 due to the broker's quota or call rate, it is usually better to retry internally and, if async acceptance is not possible, respond to the platform with 503 and an appropriate `Retry-After`. Returning 429 directly can mislead the platform into thinking the platform itself exceeded the broker's rate limit.

## 4. Classifying 4xx Errors from Providers

Not every provider 4xx is an error caused by the platform. The broker constructs upstream requests from OSB data and integration credentials; the fault may lie in the adapter or broker configuration.

### 4.1. Provider Returns 400 Bad Request

When a provider returns 400, determine:

- Was the original OSB request missing or invalid data according to the broker contract?
- Did the broker convert parameters to the wrong type, field name, or format?
- Did the provider API change version or schema?
- Did the provider return a specific business error code for a concrete limit?

If the broker already verified the OSB request is syntactically invalid or missing required fields, returning 400 `BadRequest` is appropriate. If the OSB request is valid but the adapter built an invalid provider payload, that is a broker integration bug; return 502 or 500 depending on cause, and trigger an internal alert. Never turn every provider 400 into an OSB 400, as that tells the platform to fix an already valid request.

If a provider 400 indicates a user parameter cannot apply to the selected plan, the broker can map it to a 422 business error with a stable code like `InvalidServiceConfiguration`, after confirming the error genuinely stems from user input and the provider's error description is reliable.

### 4.2. Provider Returns 401 or 403

When the broker calls a provider and receives 401/403, treat this first as a credential or permission failure between the broker and the provider:

- The provider token may be expired or revoked.
- The service account lacks permission to create/delete the resource.
- The broker is targeting the wrong account, project, namespace, or tenant.
- A secret reference points to stale credentials.
- The provider's policy recently changed.

Never return 401/403 to the platform if the caller successfully authenticated with the broker. You can return 502 or 500 with `ProviderAuthenticationFailed`/`ProviderAuthorizationFailed` per policy, while alerting the operations team. The description sent to the platform should only state that the broker could not complete the operation with the provider; do not expose internal credentials or policies.

If the provider denies permission on a tenant's resource due to invalid consumer-supplied data, analyze whether it is a business request error or a broker permission configuration error. Do not automatically blame the user.

### 4.3. Provider Returns 404 Not Found

404 semantics depend on the operation:

| Operation | What Provider 404 May Mean | Handling Approach |
|---|---|---|
| Provision | Wrong endpoint, API version, or account | Treat as integration error; do not treat provision as successful |
| Update | Stored resource ID no longer exists | Verify account/region and instance state; reconciliation may be needed |
| Bind | Service instance or dependent resource does not exist | Verify instance before creating principal/binding |
| Unbind | Principal/binding resource was already deleted earlier | Can treat revocation goal as achieved if right resource and right tenant |
| Deprovision | Primary resource no longer exists | Can complete idempotently after verifying ownership |
| Retrieve/status check | Resource missing or wrong mapping | Distinguish missing resource from wrong account/endpoint |

For `DELETE`, if the provider confirms the exact external resource ID in the right account and tenant no longer exists, the revocation goal is achieved; the broker can mark the operation succeeded. However, a 404 caused by a wrong endpoint or wrong account is not proof that the resource was deleted.

### 4.4. Provider Returns 409 Conflict

A provider may return 409 because a resource with the same name already exists, another operation is running, or the current state prohibits changes.

- If the resource exists from a prior retry and its metadata/owner matches the binding or instance being processed, the broker can look it up and proceed idempotently.
- If a resource with the same name belongs to another tenant, never claim ownership or delete it; classify it as a business conflict or configuration error.
- If the provider reports another operation in progress, record the provider operation ID if available and track it rather than launching a competing operation.
- If the conflict is caused by two OSB mutation requests on the same instance, the broker returns 409 `ConcurrencyError` according to broker state.

Never mechanically map provider 409 to `ConcurrencyError`. OSB `ConcurrencyError` describes conflicting operations on a service instance within the broker; a provider conflict could be a resource name collision or another upstream state.

## 5. Classifying 429 and 5xx Errors

### 5.1. Provider Rate Limit: 429

Providers may rate-limit requests by account, project, cluster, or API token. Upon receiving 429:

1. Read `Retry-After` or rate-limit metadata if provided.
2. Apply backoff and jitter.
3. Bound worker concurrency per provider account.
4. Do not retry repeatedly within the same HTTP request.
5. If the platform accepted async, keep the operation `in progress` and schedule a retry.
6. If async cannot be used, return 503 with an appropriate `Retry-After` if the retry window can be estimated.

If the broker itself rate-limits the platform, return 429 per broker policy and optionally include `Retry-After`. Distinguish both rate-limit layers in logs and metrics.

### 5.2. Provider Returns 500 or 502

Provider 500 typically indicates a provider-side failure. Provider 502 can indicate the provider's gateway did not receive a valid upstream response. The broker needs to determine whether the error is likely transient or persistent due to payload or configuration.

If the operation was accepted asynchronously, the worker can retry with exponential backoff and a bounded attempt count. If handling synchronously and the provider still fails, the broker can return 502/503 or 500 depending on whether the failure is upstream or internal to the broker. Never pass raw provider messages outside verbatim.

### 5.3. Provider Returns 503 Service Unavailable

503 typically indicates the provider is temporarily unable to accept requests, possibly due to maintenance or overload. The broker should:

- Honor `Retry-After` if present.
- Open a circuit breaker when the error rate exceeds threshold.
- Reduce concurrency and avoid causing a retry storm.
- Use async operations if the platform permits and the broker has a durable operation store.
- If the operation cannot be accepted, return 503 to the platform to signal a transient failure.

### 5.4. Timeouts and 504 Gateway Timeout

Timeouts are a special case because whether side effects occurred may be unknown. The broker may have sent a provision command and the provider created the database, yet the response was lost. Never assume with certainty that the operation did not happen.

The broker must mark it internally as `OUTCOME_UNKNOWN`, look up the resource by external ID or idempotency key, and only then decide whether to retry. If the provider supports idempotency keys, keep the same key across all retries of an operation. If not, check state before reissuing any command with side effects.

When handling synchronously and unable to verify within the request timeout, the broker can return 504 if acting as a gateway, or 503/500 per compatibility policy. When handling asynchronously, the operation stays in `in progress` or pending reconciliation; the platform does not need a new HTTP error for each worker retry.

## 6. Provider Business Errors vs. Transient Errors

A provider error may be permanent for the current request or merely transient:

| Category | Example | Classification |
|---|---|---|
| Invalid data | Database name contains unsupported characters | Business error, do not retry automatically |
| Plan not satisfied | Provider does not support requested storage size | Validation/422 error if caused by user choice |
| Tenant quota exhausted | Maximum database count reached in account | 422 if quota is tied to request/tenant and will not self-free; 503 if temporary provider capacity |
| Provider-wide capacity | Region temporarily out of resources | 503 or async retry |
| Expired credentials | Provider token revoked | Integration error, fix credentials; do not fast-retry |
| Rate limit | Too many API calls | Retry per `Retry-After` |
| Resource collision | Name already taken | Conflict or look up resource via idempotency/ownership |
| Maintenance | Provider undergoing maintenance | 503 or hold async operation |

Do not rely solely on HTTP status codes. Use provider error codes, operation types, request parameters, resource states, and provider documentation to diagnose root causes. A 400 could be a quota policy, a 409 could be a pending operation, and a 404 could be an already-deleted resource.

## 7. Errors After an Operation Was Accepted Asynchronously

Once the broker returns 202 Accepted, the platform has been notified that the operation was accepted. Any provider errors occurring afterward belong to the operation lifecycle rather than the initial HTTP response.

Example:

    PUT /v2/service_instances/db-prod-17?accepts_incomplete=true

    HTTP/1.1 202 Accepted
    Content-Type: application/json

    {
      "operation": "provision-2026-000891"
    }

The worker later calls the provider and receives 503. The broker does not retroactively change the response already sent. Instead:

- If the error is transient, keep the operation in internal state `RETRY_WAIT` and continue returning state `in progress` when the platform polls.
- If the provider accepted the command and returned a provider operation ID, persist that ID and track the provider-side operation.
- If the error is permanent or the retry budget is exhausted, transition the operation to terminal failure.
- If the outcome is uncertain, run reconciliation before deciding `succeeded` or `failed`.

The `last_operation` endpoint returns HTTP 200 when querying operation status, even when the operation state is `failed`:

    {
      "state": "failed",
      "description": "The provider rejected the requested configuration."
    }

OSB states understood by platforms are `in progress`, `succeeded`, and `failed`. Internal states such as `QUEUED`, `RETRY_WAIT`, `PROVIDER_PENDING`, or `RECONCILIATION_REQUIRED` must be mapped to these OSB values. Descriptions should not contain stack traces or raw provider payloads.

## 8. Mapping Matrix by OSB Operation

The same provider error may require different handling depending on the operation:

| Operation | Provider Error | Broker Action | Possible OSB Outcome |
|---|---|---|---|
| Catalog | Provider metadata service timeout | Use valid cache if policy allows; otherwise report upstream unavailable | 503/502 |
| Provision | Temporary capacity exhaustion | Retry async if accepted | 202 and `last_operation` `in progress`; 503 if sync |
| Provision | Unsupported parameters | Do not retry | 422 with business error code |
| Provision | Timeout after sending create | Look up by idempotency key/resource identity | Stay async or return gateway error after reconciliation |
| Update | Provider reports plan unsupported | Do not retry | 422 `PlanChangeNotSupported` if semantically accurate |
| Update | Provider running another operation | Track or conflict depending on operation ownership | 409 if conflict at broker; continue async if provider operation belongs to current request |
| Bind | Provider principal already exists from prior retry | Verify ownership and return persisted binding | 200/201 per binding state and OSB flow |
| Bind | Invalid provider credentials | Integration alert | 502/500, do not return 401 to platform |
| Unbind | Provider principal no longer exists | Verify matching binding and complete idempotently | 200/202 per endpoint contract |
| Deprovision | Resource no longer exists | Verify ownership and finish cleanup | 200/202 per operation state |
| Deprovision | Provider temporarily unavailable | Retain deletion intent, retry | 202 + `last_operation` if async accepted; otherwise 503 |
| Last operation | Provider status endpoint timeout | Keep operation indeterminate and retry internally | HTTP 200 with `in progress` if broker still trusts operation; never fake `succeeded` |

Exact response codes must follow the endpoint and OSB API version. This table describes classification decisions, not a replacement for the full protocol specification.

## 9. Designing a Provider Error Classifier

Do not scatter error-mapping logic across individual controllers. Separating provider adapters, error classifiers, and OSB error mappers ensures consistent handling for the same error types.

An internal exception can contain:

| Attribute | Purpose |
|---|---|
| provider | Provider or adapter name |
| providerStatus | HTTP status from provider if available |
| providerCode | Business error code returned by provider |
| operationType | PROVISION, UPDATE, BIND, DEPROVISION... |
| retryable | Whether the error is retryable per policy |
| outcomeUnknown | Provider may have performed side effects but broker missed the response |
| retryAfter | Wait duration suggested by provider |
| safeMessage | Filtered description safe to send to platform |
| correlationId | Provider request ID or trace reference |

Example Java models:

    public record ProviderFailure(
            String provider,
            int status,
            String providerCode,
            boolean retryable,
            boolean outcomeUnknown,
            Duration retryAfter,
            String safeMessage
    ) {}

    public record OsbFailure(
            int httpStatus,
            String errorCode,
            String description,
            boolean retryable
    ) {}

The classifier takes a provider failure and operation context, then selects a handling path. Building the HTTP response happens in the coordinator/adapter once operation state is secured:

    public sealed interface ProviderHandling {
        record RetryAsync(String reason) implements ProviderHandling {}
        record ReturnError(OsbFailure failure) implements ProviderHandling {}
    }

    public ProviderHandling classify(
            ProviderFailure failure,
            OperationType operation,
            boolean acceptsIncomplete) {

        if (failure.outcomeUnknown() && acceptsIncomplete) {
            return new ProviderHandling.RetryAsync(
                    "Provider outcome must be reconciled.");
        }

        if (failure.outcomeUnknown()) {
            return new ProviderHandling.ReturnError(
                    new OsbFailure(
                            504, "ProviderTimeout",
                            "The provider response could not be confirmed.", true));
        }

        if (failure.retryable()) {
            return new ProviderHandling.ReturnError(
                    new OsbFailure(
                            503, "ProviderUnavailable",
                            "The service provider is temporarily unavailable.", true));
        }

        return new ProviderHandling.ReturnError(
                new OsbFailure(
                        422, "ProviderRejectedRequest",
                        failure.safeMessage(), false));
    }

This is illustrative pseudocode, not a complete mapping rule set for every provider. When receiving `RetryAsync`, the coordinator must durably persist the operation and outbox first before the adapter returns 202 Accepted with an operation ID per the OSB contract. If no durable operation was created, the broker must not return 202 simply because of a provider timeout. Authentication, configuration, conflict, and not-found errors must be classified individually by operation and resource state.

## 10. Implementing in Spring Cloud Service Broker

In a Spring application, organize the processing flow into layers:

- Provider client: calls the provider API and turns HTTP/transport errors into `ProviderFailure`.
- Provider adapter: understands provider-specific error codes and semantics.
- Provider error classifier: determines retryability, `outcomeUnknown`, and business error category.
- OSB error mapper: converts internal errors into OSB statuses and bodies.
- Operation service: persists operations, retry schedules, and results for async processing.
- Observability: writes safe logs, metrics, and traces.

### 10.1. Normalizing Errors in the Provider Client

Do not let raw HTTP client exceptions bubble straight up to controllers. For example:

    public ProviderFailure toProviderFailure(
            HttpStatusCode status,
            String providerCode,
            Duration retryAfter) {

        int code = status.value();
        boolean retryable =
                code == 429 || code == 500 || code == 502
                || code == 503 || code == 504;

        boolean outcomeUnknown = code == 504;

        return new ProviderFailure(
                "database-provider",
                code,
                providerCode,
                retryable,
                outcomeUnknown,
                retryAfter,
                "The database provider could not complete the request.");
    }

The example above only illustrates initial normalization. Augment it with provider body inspection, operation type, and side-effect likelihood. Not every 500 is safe to retry; nor does every 504 have an unknown outcome if the timeout occurred before the request was transmitted. The provider client should capture the failure stage: connect, write, read, or response parsing.

### 10.2. Mapping to OSB Responses

You can use Spring Cloud Open Service Broker's exception mapper or the application's equivalent exception handling mechanism. Avoid registering a generic handler that overrides the framework's standard mapping without checking handler ordering.

An illustrative mapper method:

    ResponseEntity<OsbErrorBody> toResponse(OsbFailure failure) {
        OsbErrorBody body = new OsbErrorBody(
                failure.errorCode(),
                failure.description());

        return ResponseEntity
                .status(failure.httpStatus())
                .contentType(MediaType.APPLICATION_JSON)
                .body(body);
    }

    public record OsbErrorBody(String error, String description) {}

For async endpoints, the controller/service must handle the operation first: commit the operation and outbox before returning 202 with the operation ID. For errors occurring in a worker after 202, update the operation state rather than trying to send a new HTTP error response to an already-completed request.

### 10.3. Separating Public and Internal Errors

Maintain two descriptions:

- Safe description: sent to the platform, concise, exposing no provider internals.
- Diagnostic detail: logged internally with provider code, status, request ID, controlled stack trace, and operation ID.

Never log `Authorization` headers, passwords, tokens, binding credentials, raw request bodies containing secrets, or full provider responses. If raw responses must be stored for investigation, mask sensitive fields and apply retention/access policies.

## 11. Retries, Circuit Breakers, and Idempotency

Error mapping must stay consistent with how the broker retries. If the broker returns 503 for a transient error while simultaneously running a background worker for the same request without an operation ID or idempotency, the platform may retry and cause duplicate side effects.

### 11.1. Retry Decisions

| Error Type | Internal Retry? | Platform Retry? |
|---|---|---|
| Malformed OSB request | No | Only after fixing request |
| Caller 401/403 | No | After fixing credentials/permissions |
| Provider 429 | Yes, per `Retry-After`/backoff | Only when broker did not accept async and response allows |
| Provider 503 | Yes, bounded attempts | May retry later if broker returned transient error |
| Provider 504/outcome unknown | Reconcile before retrying side effects | Do not blind-retry; use idempotency or same service instance intent |
| Invalid provider credentials | No fast retry | No; broker configuration must be fixed |
| Permanently exhausted quota | No | Only after quota changes |
| Provider operation pending | Poll provider operation | Platform polls `last_operation` |

### 11.2. Exponential Backoff and Circuit Breakers

Retries should configure initial delay, multiplier, max delay, jitter, and a retry budget. When a provider experiences widespread failures, a circuit breaker prevents the broker from flooding it with requests. When the circuit is open, the broker can:

- Keep async operations waiting and schedule retries.
- Reject new requests with 503 if operations cannot be accepted.
- Serve reads from cache if data remains valid and policy allows.
- Emit metrics on circuit state and delayed operations.

Never infinitely retry permanent errors such as invalid credentials or invalid requests.

### 11.3. Idempotency When Outcomes Are Unclear

A timeout after sending create/delete can leave the broker unsure whether the provider executed it. Keep idempotency keys stable across retries, persist provider resource IDs once known, look up resources by ownership markers, and reconcile before resending commands with side effects.

Do not use request identity as the idempotency key if the platform may generate a new request identity on retries. Idempotency should be anchored to service instance, binding ID, operation ID, or a broker-managed business key.

## 12. Security and Preventing Information Leaks Through Error Responses

Provider errors often contain far more detail than the platform needs to know. For instance, responses might expose account IDs, project names, internal endpoints, cluster names, SQL statements, or tokens.

Principles:

- Never return raw provider messages unfiltered.
- Never return stack traces, class names, file paths, or SQL statements.
- Never return tokens, passwords, connection strings, or secret references.
- Never translate provider 401/403 into caller 401/403 when platform credentials are valid.
- Use stable error codes and understandable descriptions.
- Attach request identity, operation ID, and provider request ID in internal logs.
- Restrict read access to logs and stored diagnostic payloads.
- Mask resource IDs or tenant details if that information is unnecessary for the platform.

Example safe response:

    {
      "error": "ProviderUnavailable",
      "description": "The service provider is temporarily unavailable. Retry later."
    }

Example content that must NOT be returned:

    {
      "error": "ProviderError",
      "description": "POST https://internal-db-control.prod.local returned 403 for token eyJ..."
    }

## 13. Observability and Operations

To analyze failures, the broker needs structured logs with fields such as:

| Field | Purpose |
|---|---|
| request_identity | Correlates OSB requests if sent by the platform |
| operation_id | Correlates async work |
| platform_instance_id | Platform scope |
| service_instance_id / binding_id | Business entity |
| operation_type | PROVISION, UPDATE, BIND, UNBIND, DEPROVISION |
| provider_name | Called provider |
| provider_status | Upstream HTTP status |
| provider_error_code | Normalized provider error code |
| osb_status / osb_error_code | Outcome returned by broker to platform |
| retryable / outcome_unknown | Handling decision |
| attempt | Provider call attempt number |
| duration_ms | Provider call duration |

Useful metrics:

- Provider error count by provider, operation type, and status.
- Rates of provider timeouts, 429s, and 5xxs.
- Average retry count and operations exhausting retry budgets.
- Count of operations in `RETRY_WAIT` or `RECONCILIATION_REQUIRED`.
- OSB 4xx/5xx rate by endpoint.
- Circuit breaker state and provider latency.

Do not place high-cardinality service instance IDs, binding IDs, or operation IDs into metric labels. Use logs/traces to query individual requests; metrics should aggregate by provider, operation type, status class, and error category.

## 14. Testing Error Mapping

Tests must verify statuses, error bodies, operation states, and side effects:

1. Malformed OSB JSON requests return 400 with a schema-compliant error body.
2. Unauthenticated callers receive 401; unauthorized callers receive 403.
3. Missing service/plan/instance/binding returns the appropriate not-found error.
4. Invalid provider credentials are not mistakenly mapped to caller 401.
5. Provider returns 429; worker honors `Retry-After` and does not retry continuously.
6. Provider returns 503; async requests persist the operation before 202, or sync requests return a transient error.
7. Provider times out after receiving create; broker marks outcome unknown and reconciles before recreating.
8. Provider 404 when deprovisioning the right resource is handled idempotently after verifying ownership.
9. Provider 404 due to wrong account is not treated as a successful deprovision.
10. Provider 409 from a pending operation is distinguished from a resource name collision.
11. Provider 400 caused by an adapter building a bad payload is not blamed on the platform as `BadRequest`.
12. Provider errors after the broker returned 202 update `last_operation` to `in progress` or `failed` based on outcome.
13. `last_operation` returns HTTP 200 with state `failed` when an operation ends in failure.
14. Descriptions contain no tokens, passwords, stack traces, or internal endpoints.
15. Retrying the same operation does not create duplicate resources or bindings.
16. Circuit breaker opens during sustained provider failures and closes after provider recovery.
17. Invalid-schema provider responses are classified as upstream errors and logged internally with diagnostic details.

Use contract tests for OSB error bodies and integration tests with simulated providers to exercise timeouts, rate limits, conflicts, not-found responses, and malformed payloads.

## 15. Common Mistakes and Remedies

| Mistake | Consequence | Remedy |
|---|---|---|
| Forwarding provider status verbatim to platform | Platform misunderstands cause or responsible party | Classify by error layer and OSB semantics |
| Returning provider 401 as OSB 401 | Platform rotates the wrong credentials | Recognize broker-provider integration credential errors |
| Turning every provider 400 into BadRequest | Platform is told to fix a valid request | Check broker-built payloads and business error codes |
| Treating every provider 404 as success | Masks wrong account or broken resource mapping | Verify external ID, tenant, and operation |
| Turning every provider 409 into ConcurrencyError | Confuses name collisions with in-flight operations | Classify conflicts by resource and operation |
| Retrying all 5xx infinitely | Causes retry storms and overloads providers | Backoff, jitter, retry budgets, and circuit breakers |
| Retrying timeouts without checking side effects | Creates duplicate resources | Outcome unknown, idempotency, and reconciliation |
| Returning 202 before persisting operation | Platform polls with no underlying job | Commit operation and outbox before responding |
| Returning raw provider bodies | Leaks secrets and topology | Safe descriptions and separate diagnostic logs |
| Using error codes tied to provider messages | Clients cannot handle errors reliably | Use stable broker error codes |
| Returning 500 for every error | Platform cannot tell which errors are retryable | Use meaningful status codes and error codes |

## 16. Error-Mapping Decision Workflow

When a provider returns an error or the broker catches an exception, apply this sequence:

1. Identify the OSB request and operation type being processed.
2. Determine whether the error occurred before or after the broker called the provider.
3. Verify whether the caller is authenticated and authorized with the broker.
4. If the error came from the provider, inspect the status, provider error code, filtered response body, and request phase.
5. Determine whether side effects occurred, did not occur, or are unknown.
6. Classify the error as validation, authorization, not found, conflict, transient availability, timeout, quota/capacity, or integration defect.
7. Decide whether to retry internally, accept async, ask the platform to fix the request, or escalate to operators.
8. Map to the appropriate OSB HTTP status and error code.
9. Construct a safe description and log internal diagnostic details.
10. If accepted asynchronously, update the operation state and let the platform poll `last_operation`.

Encapsulate this workflow inside independently testable classifiers and mappers. Each provider adapter only needs to translate provider-specific errors into the standard internal error model; OSB controllers do not need to understand dozens of upstream error codes.

## 17. Conclusion

Classifying provider errors into appropriate OSB errors requires the broker to understand HTTP semantics, the OSB API contract, operation types, and provider side-effect states. Distinguish caller errors from integration credential errors, classify 4xx/429/5xx by root cause rather than copying status codes, treat timeouts as potentially unknown outcomes, and enforce idempotency/reconciliation before retrying. Once an operation has been accepted asynchronously, provider errors must be reflected through operation states and `last_operation` rather than altering the initial HTTP response. With Spring Cloud Service Broker, separating provider adapters, error classifiers, OSB error mappers, and operation services keeps responses consistent, secure, and maintainable across diverse providers.
