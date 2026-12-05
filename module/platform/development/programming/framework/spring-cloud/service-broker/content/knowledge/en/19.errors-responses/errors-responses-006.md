# Distinguishing Authentication, Authorization, and Business Errors

## Objectives and Context

A service broker receives requests from a platform to read the catalog, provision, update, deprovision, bind, or unbind service instances. A request may fail because the caller has not proven its identity, because the caller is authenticated but lacks permission on the resource, or because the request is access-valid yet violates business rules.

These three error groups must be clearly distinguished:

- **Authentication error:** the broker cannot verify who the caller is, such as missing credentials or invalid credentials.
- **Authorization error:** the broker has authenticated the caller, but the caller is not allowed to perform the action on the broker, tenant, specific service instance, or binding.
- **Business error:** the caller is authenticated and authorized, yet the request cannot be fulfilled due to data, state, capability, quota, or lifecycle rules.

If all of them are collapsed into one generic error, the platform struggles to decide whether to resend the request, operators struggle to pinpoint root causes, and the broker may inadvertently leak sensitive information. For example, wrong credentials must be handled as a 401 error; a tenant not owning an instance must be rejected per policy; and an instance with an ongoing update may be a business conflict.

This lesson belongs to the Errors and Responses chapter of the Spring Cloud Service Broker module. It covers classifying errors, mapping them to Open Service Broker API (OSB API) HTTP responses and error bodies, organizing handling in Spring Security/WebFlux, audit logging, and testing.

After this lesson, you will be able to:

- Distinguish authentication, authorization, and business validation.
- Choose HTTP statuses aligned with the root cause and the OSB API contract.
- Return structured error responses without leaking internal information.
- Enforce permissions at the platform, tenant, instance, and binding levels.
- Separate security filter errors from business service errors.
- Map exceptions in a Spring WebFlux application.
- Design retries, audits, and tests for each error group.

## 1. Three Questions to Answer in the Right Order

Before processing a request, the broker must answer three questions:

1. **Who is the caller?** This is authentication.
2. **Is the caller allowed to do this on this target?** This is authorization.
3. **Is the request valid under the service broker's rules?** This is business validation.

~~~mermaid
flowchart TD
    A[Receive OSB API request] --> B{Authenticate caller}
    B -->|Failed| E401[401 Unauthorized]
    B -->|Succeeded| C{Check permissions}
    C -->|Not permitted| E403[403 or 404 per policy]
    C -->|Permitted| D{Validate business rules}
    D -->|Invalid| EBUS[400 / 409 / 422 per contract]
    D -->|Valid| OK[Execute operation]
~~~

These steps can span multiple layers. Authentication usually happens in the security filter chain before any controller or OSB handler is invoked. Authorization can occur in filters, method security, or an application policy service. Business validation typically lives in the application/domain service because it needs to inspect instance state, plan, quota, and capabilities.

Do not use a single exception or a single HTTP status for all three groups.

## 2. Authentication Errors

Authentication verifies the caller's identity. In OSB API integrations, the platform typically sends broker credentials via the HTTP `Authorization` header using the configured mechanism, most commonly HTTP Basic Authentication.

Example:

~~~http
GET /v2/catalog
Authorization: Basic <encoded-credentials>
X-Broker-API-Version: <supported-version>
~~~

The broker decodes and validates the credentials against its security configuration. If credentials are missing, incorrect, expired, or unverifiable, the request must not proceed to business logic.

### 2.1. Indicators of an Authentication Error

| Scenario | Outcome |
|---|---|
| Missing `Authorization` header on an endpoint requiring auth | Authentication failure |
| Incorrect username or password | Authentication failure |
| Expired token or invalid signature | Authentication failure |
| Revoked credentials | Authentication failure |
| Authentication mechanism cannot verify identity | Authentication failure |

Never attempt to look up a service instance or call a backend after authentication fails. Doing so wastes resources and can open data-probing vectors.

### 2.2. HTTP 401 Unauthorized

When the caller is unauthenticated, the response typically uses HTTP 401 Unauthorized. With HTTP Basic, the server may send a `WWW-Authenticate` challenge according to the configured scheme.

Example error body following the OSB API format:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
WWW-Authenticate: Basic realm="service-broker"
~~~

~~~json
{
  "description": "Authentication credentials are missing or invalid."
}
~~~

The description should be concise. Never reveal which part of the password was wrong, whether an account exists, credential hashes, internal tokens, or identity provider connection details.

### 2.3. Do Not Confuse Originating Identity with Authentication

The OSB API can carry information about the user who initiated the request via the `X-Broker-API-Originating-Identity` header. This header is useful for auditing or supplementary policies, but it does not by itself prove the request came from a trusted platform.

The broker must:

- Authenticate the platform using registered credentials or mechanisms.
- Trust originating identity only when the request source is already authenticated and the header is protected under the integration model.
- Parse and validate the identity format before using it.
- Never derive tenant or permissions from an untrusted header.
- Record the verified actor in audit logs in compliance with data protection policies.

A request with a valid originating identity but wrong broker credentials must still be rejected at the authentication step.

## 3. Authorization Errors

Authorization decides whether an authenticated caller has permission to perform a specific action.

In a service broker, permissions can be evaluated at multiple levels:

- Is this platform allowed to call this broker?
- Is the platform allowed to manage the corresponding tenant?
- Does the tenant own this service instance?
- Does the caller have permission to deprovision an instance, or only read its state?
- Does the consumer have permission to create or revoke a binding?
- Does the operator have permission to run administrative tasks on backend resources?

Successful authentication does not mean the caller can access every service instance.

### 3.1. Authorization Error Example

Suppose `platform-A` authenticated successfully and sends:

~~~http
DELETE /v2/service_instances/instance-900?service_id=service-postgresql&plan_id=plan-standard
Authorization: Basic <platform-a-credentials>
~~~

Instance `instance-900` belongs to `platform-B` or another tenant. `platform-A` is a valid caller of the broker, but does not own this instance and has no cross-tenant administrative rights.

This is an authorization error, not an authentication error. The broker must not delete the resource simply because `platform-A`'s credentials are valid.

### 3.2. HTTP 403 and the 404 Policy

When a caller is authenticated but lacks permission, HTTP 403 Forbidden is the direct choice.

Example:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
~~~

~~~json
{
  "description": "The authenticated platform is not permitted to perform this operation."
}
~~~

However, with multi-tenant resources, returning 403 can reveal that an instance ID exists and belongs to another tenant. Depending on the threat model, the broker may return 404 Not Found when the caller is not permitted to see the resource. This is an anti-enumeration policy; it must be applied consistently so no side channels are created via status codes, response bodies, or timing.

| Scenario | Possible response |
|---|---|
| Authenticated caller lacks permission on an endpoint whose existence may be public | 403 |
| Instance exists but belongs to another tenant/platform and must not be disclosed | 404 per policy |
| Instance does not exist | 404 or corresponding code per OSB API contract |
| Platform is not permitted to access the broker | 403 or rejected at registration/credential layer depending on model |

Do not use 404 to hide every error. The broker still needs internal audit records to distinguish nonexistent resources from existing resources the caller cannot access.

### 3.3. Resource-Level Ownership Checks

A safe query should scope access from the start:

~~~sql
SELECT instance_id,
       service_id,
       current_plan_id,
       tenant_id,
       state
FROM service_instance
WHERE instance_id = :instanceId
  AND platform_id = :authenticatedPlatformId
  AND tenant_id = :authorizedTenantId;
~~~

If no row is returned, the broker can return not found per policy. Never query globally and return instance data before verifying ownership.

For bindings, check `instance_id`, `binding_id`, platform, and tenant together. Do not rely solely on the binding ID sent by the client.

### 3.4. Action-Based Authorization

Permission to read the catalog does not necessarily imply permission to provision or deprovision. If the broker serves multiple platform/client types or administrative APIs, define permissions per action:

| Action | Required permission |
|---|---|
| GET catalog | Permitted to read catalog |
| PUT provision | Permitted to create instances within tenant |
| PATCH update | Permitted to modify instance and plan |
| DELETE deprovision | Permitted to reclaim instance |
| PUT binding | Permitted to grant access for consumer |
| DELETE binding | Permitted to revoke the specific binding |
| Reconciliation/admin | Dedicated operational permission, audited |

Do not infer deprovision permission from instance creation permission if product policy separates the two actions.

## 4. Business Errors

Business errors occur after the caller is authenticated and authorized, when the request fails to satisfy broker rules or resource state constraints.

Examples:

- `service_id` does not match the service recorded for the instance.
- `plan_id` does not match the current plan.
- Parameters are missing required fields or have out-of-range values.
- The plan does not support updates.
- The instance is in a state that disallows the operation.
- The binding has already been revoked.
- The tenant has exhausted its quota.
- The request reuses an instance ID with a different payload.
- An incompatible operation is already in progress.

These are not credential errors. Do not ask the caller to log in again to fix a bad parameter or wait for an ongoing operation to complete.

### 4.1. Classifying Business Errors by Cause

| Category | Example | Remediation |
|---|---|---|
| Request syntax/data | Malformed JSON, missing required query param | Fix the request |
| Parameter validation | Negative storage or wrong type | Fix parameters |
| Identity mismatch | `service_id`/`plan_id` does not match record | Check IDs and state |
| State conflict | Instance is `UPDATING` | Wait for operation or handle per policy |
| Capability | Plan does not support updates | Choose a supported operation/plan |
| Quota/policy | Tenant exceeded limit | Reduce request or adjust quota |
| Backend transient | Provider timeout or 503 | Controlled retry or async operation |
| Backend permanent | Resource name rejected by policy | Fix configuration or escalate to operator |

### 4.2. HTTP Statuses for Business Errors

There is no single status for all business errors. The broker must choose the code matching request semantics and the supported OSB API contract.

| HTTP status | When to use |
|---|---|
| 400 Bad Request | Request missing fields, malformed, or parameters invalid against schema |
| 404 Not Found | Resource does not exist or is masked under ownership policy |
| 409 Conflict | Request conflicts with current state, instance ID already used for another identity, or incompatible operation running |
| 422 Unprocessable Entity | Request is syntactically valid but unprocessable under business conditions; OSB API also uses 422 for `AsyncRequired` when broker needs async but platform disallows incomplete operations |
| 429 Too Many Requests | Rate limit or temporary quota expressed as a request limit; may include `Retry-After` per policy |
| 503 Service Unavailable | Backend or dependency temporarily unavailable |
| 500 Internal Server Error | Unexpected internal error that cannot be mapped to a specific request error |

Exact codes also depend on the endpoint and OSB API version. Do not replace the OSB response contract with an arbitrary mapping. For example, for an async operation, if the platform accepted incomplete operations and the broker returned 202, a subsequent backend failure must be saved in the operation and reported via `last_operation`; you cannot retroactively change the already-sent HTTP response to 500.

### 4.3. Validation Error Example

Request sends `storage_gb` as a string:

~~~json
{
  "parameters": {
    "storage_gb": "one hundred"
  }
}
~~~

The response can be:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
~~~

~~~json
{
  "description": "Parameter 'storage_gb' must be an integer."
}
~~~

The description should identify the field to correct, without stack traces or sensitive data.

### 4.4. State Conflict Example

If an instance is `UPDATING` and the platform sends deprovision while the broker does not support cancelling an active update immediately:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json
~~~

~~~json
{
  "description": "The service instance has an operation in progress."
}
~~~

The platform or operator can wait for the current operation to finish and retry per the contract. The broker must not invoke two conflicting backend workflows simultaneously.

## 5. OSB API Error Responses

The OSB API uses a structured JSON error response with a `description` field explaining the error. General example:

~~~json
{
  "description": "A concise explanation of the error."
}
~~~

Some clients may display `description` to users or record it in logs. Therefore, the content should be:

- Clear and specific enough to act upon.
- Free of stack traces, SQL, or internal class names.
- Free of credentials, tokens, connection strings, or secrets.
- Careful not to confirm existence of another tenant's resource if policy requires masking.
- Free of sensitive backend details.
- Stable enough for the platform to categorize errors.

The broker can store an internal `error_code` for metrics and audits, but should not assume the platform understands that custom code if it is not part of the published response contract.

### 5.1. Internal Error Codes and HTTP Statuses

Keep internal business error codes stable inside the application:

| Internal code | Category | Suggested HTTP mapping |
|---|---|---|
| `AUTHENTICATION_FAILED` | Authentication | 401 |
| `PLATFORM_NOT_ALLOWED` | Authorization | 403 or 404 per policy |
| `TENANT_ACCESS_DENIED` | Authorization | 403 or 404 per policy |
| `INSTANCE_NOT_FOUND` | Resource lookup | 404 or appropriate OSB code |
| `SERVICE_ID_MISMATCH` | Business validation | 400/409 per semantics and endpoint |
| `PLAN_ID_MISMATCH` | Business validation | 400/409 per semantics and endpoint |
| `INVALID_PARAMETERS` | Business validation | 400 |
| `INSTANCE_STATE_CONFLICT` | Business state | 409 |
| `QUOTA_EXCEEDED` | Business policy | 400/422/429 depending on quota type and contract |
| `BACKEND_TEMPORARY_FAILURE` | Dependency | 503 or async operation failed |
| `INTERNAL_ERROR` | Internal | 500 |

This is an internal design table, not a mandatory list of OSB API error codes. Each mapping must be verified against the operation and API version.

### 5.2. Never Return Raw Exception Details Directly

Do not do this:

~~~json
{
  "description": "org.postgresql.util.PSQLException: password authentication failed for user broker_admin at db-prod.internal"
}
~~~

This response leaks the driver, username, and internal hostname.

Instead:

~~~json
{
  "description": "The broker could not complete the requested operation because the backend service is temporarily unavailable."
}
~~~

Fuller details can be stored in protected logs linked via correlation ID or operation ID. Mask secrets before logging.

## 6. Structuring Handling in Spring Security and WebFlux

In Spring WebFlux, the security filter chain normally handles authentication before the request reaches a Spring Cloud Open Service Broker handler. Thus, authentication errors and part of authorization errors can arise outside controllers.

A conceptual configuration:

~~~java
@Bean
SecurityWebFilterChain brokerSecurity(
        ServerHttpSecurity http,
        ServerAuthenticationEntryPoint osbAuthenticationEntryPoint,
        ServerAccessDeniedHandler osbAccessDeniedHandler) {

    return http
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .authorizeExchange(exchanges -> exchanges
                    .pathMatchers("/v2/**").authenticated()
                    .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .exceptionHandling(exceptions -> exceptions
                    .authenticationEntryPoint(
                            osbAuthenticationEntryPoint
                    )
                    .accessDeniedHandler(
                            osbAccessDeniedHandler
                    )
            )
            .build();
}
~~~

This is an illustrative configuration. Adjust it according to your credential scheme, health/management endpoints, TLS termination, and Spring Security version. Do not copy a configuration without verifying all routes that truly need protection.

### 6.1. AuthenticationEntryPoint and AccessDeniedHandler

These two components have distinct responsibilities:

- `ServerAuthenticationEntryPoint`: creates the response when the caller is unauthenticated.
- `ServerAccessDeniedHandler`: creates the response when the caller is authenticated but denied access.

A shared helper can write the OSB error body:

~~~java
private Mono<Void> writeOsbError(
        ServerWebExchange exchange,
        HttpStatus status,
        String description) {

    byte[] body = objectMapper.writeValueAsBytes(
            Map.of("description", description)
    );

    exchange.getResponse().setStatusCode(status);
    exchange.getResponse().getHeaders()
            .setContentType(MediaType.APPLICATION_JSON);

    DataBuffer buffer =
            exchange.getResponse().bufferFactory().wrap(body);

    return exchange.getResponse().writeWith(
            Mono.just(buffer)
    );
}
~~~

This illustrative helper must handle serialization exceptions and ensure the response is not already committed. The authentication entry point may add `WWW-Authenticate` per the HTTP Basic scheme. Never allow an exception inside the helper to turn a 401/403 error into a 500 error.

### 6.2. Business Exceptions in Application Services

Business validation should be represented with typed exceptions or result types carrying clear codes:

~~~java
public class InstanceStateConflictException
        extends RuntimeException {

    public InstanceStateConflictException(String message) {
        super(message);
    }
}
~~~

The application service can throw an exception when a state transition is invalid:

~~~java
public Mono<Void> deprovision(String instanceId) {
    return instanceRepository.findById(instanceId)
            .switchIfEmpty(Mono.error(
                    new InstanceNotFoundException()
            ))
            .flatMap(instance -> {
                if (instance.state() != InstanceState.READY) {
                    return Mono.error(
                            new InstanceStateConflictException(
                                    "Instance is not ready for deprovision"
                            )
                    );
                }

                return deprovisionWorkflow.start(instance);
            });
}
~~~

This is pseudocode for domain flow. In a multi-tenant system, repository lookups must enforce platform/tenant scope or the application service must verify ownership before returning distinguishing errors. Never perform an unscoped lookup and leak instance details to an unauthorized caller.

### 6.3. Exception Mapping in WebFlux

You can use `@RestControllerAdvice` or the exception translation mechanism supported by Spring Cloud Open Service Broker to map business exceptions to appropriate responses. However:

- Errors in the security filter chain require `AuthenticationEntryPoint`/`AccessDeniedHandler`.
- Errors in the handler/application layer can be handled by exception advice or framework hooks.
- Do not create controller advice that overwrites every exception response into 400.
- Do not let backend timeout errors get mapped to validation errors.
- Do not return raw exception messages if they contain internal data.

Example mapping table:

~~~java
public ErrorResponse mapBusinessException(Throwable error) {
    if (error instanceof InvalidParametersException) {
        return new ErrorResponse(
                HttpStatus.BAD_REQUEST,
                "Request parameters are invalid."
        );
    }

    if (error instanceof InstanceStateConflictException) {
        return new ErrorResponse(
                HttpStatus.CONFLICT,
                "The service instance has an incompatible operation in progress."
        );
    }

    if (error instanceof BackendUnavailableException) {
        return new ErrorResponse(
                HttpStatus.SERVICE_UNAVAILABLE,
                "The backend service is temporarily unavailable."
        );
    }

    return new ErrorResponse(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "The broker could not complete the request."
    );
}
~~~

This snippet illustrates an internal mapper. For actual responses, use the error response types and exception translation provided by your Spring Cloud Open Service Broker version so the OSB body contract stays intact.

## 7. Checking Authorization in the Application Layer

Some permissions cannot be decided purely by URL or coarse roles. For example, a platform may be authenticated yet only allowed to manage instances belonging to its own tenants.

You can structure a policy service:

~~~java
public Mono<Void> authorizeDeprovision(
        AuthenticatedPlatform platform,
        ServiceInstance instance) {

    if (!platform.platformId().equals(instance.platformId())) {
        return Mono.error(new ResourceAccessDeniedException());
    }

    if (!platform.canManageTenant(instance.tenantId())) {
        return Mono.error(new ResourceAccessDeniedException());
    }

    return Mono.empty();
}
~~~

This is pseudocode. Real permissions may rely on platform registrations, tenant mappings, OAuth scopes, or a policy engine.

The application service should proceed in order:

1. Receive the identity authenticated by the security layer.
2. Fetch the resource within the caller's scope or verify ownership.
3. Check permission for the specific action.
4. Validate `service_id`, `plan_id`, and business state.
5. Perform state transition.
6. Call backend or persist operation.

Never use client-submitted parameters as proof of ownership. Never read tenant ID from an unauthenticated header.

## 8. Distinguishing Business Errors from Dependency Errors

A request can be completely valid while the backend is unavailable. That is neither an authentication, authorization, nor validation error.

Examples:

- Cloud provider returns 503.
- SDK times out.
- Backend database temporarily refuses connections.
- Message queue is not ready.
- Secret manager experiences an outage.

How to respond depends on whether the request was handled synchronously or accepted asynchronously:

| When error occurs | Handling |
|---|---|
| Before the operation is accepted | Can return 503 or appropriate transient error |
| After returning 202 for an async operation | Persist `FAILED` or `RETRY_WAIT` on operation and report via `last_operation` |
| During background cleanup unrelated to an already-finished protocol outcome | Keep cleanup task internal, retry, and alert |
| Permanent backend failure due to misconfiguration | Mark final failure and provide a safe description |

Never return 401 when the broker's own backend credentials expire. The calling platform may still be validly authenticated; the failure is in the credentials the broker uses to call the provider. Never return 403 to the platform merely because a backend service account lacks permissions.

## 9. Retries and Client Remediation

HTTP statuses help the platform decide its next action. Therefore, error mapping must separate errors fixable by a new request from transient errors eligible for retry.

| Error group | Recommended client behavior |
|---|---|
| 400 | Fix request or parameters; do not retry as-is |
| 401 | Check credentials and re-authenticate |
| 403 | Check permissions or tenant scope; do not retry continuously |
| 404 | Verify resource ID or visibility permissions |
| 409 | Wait for conflicting operation or resolve current state |
| 422 AsyncRequired | Resend with `accepts_incomplete=true` if platform supports async |
| 429 | Honor `Retry-After` and throttle requests |
| 5xx | Retry with backoff if operation is idempotent and contract permits |

Do not encourage platforms to keep retrying 401, 403, or validation errors. Nor should the broker retry authorization errors as though they were network glitches.

For async operations, platform polling of `last_operation` is how an accepted outcome is tracked. Do not re-send provision just because the operation is still `in progress`.

## 10. Auditing, Logging, and Protecting Information

To investigate a rejected request, the broker must record the error category and actor without exposing sensitive data.

Useful audit fields:

- `correlation_id` or `trace_id`.
- Authenticated `platform_id`.
- Verified `tenant_id`.
- Actor/originating identity if present and trusted.
- Operation type and resource ID per policy.
- Error category: `AUTHENTICATION`, `AUTHORIZATION`, `BUSINESS`, or `DEPENDENCY`.
- Internal error code.
- HTTP status.
- Timestamp and decision.

Never log:

- `Authorization` header.
- Passwords, bearer tokens, or private keys.
- Connection strings with credentials.
- Raw parameters containing secrets.
- Stack traces inside platform-facing responses.
- Resource metadata belonging to other tenants.

You can return a correlation ID so operators can look up logs, without embedding sensitive info in that ID. Ensure logs have proper access controls and retention policies.

### 10.1. Metrics by Error Category

Useful metrics:

| Metric | Meaning |
|---|---|
| `broker_authentication_failure_total` | Count of failed authentication requests |
| `broker_authorization_denied_total` | Count of requests denied authorization |
| `broker_business_validation_failure_total` | Count of business validation failures |
| `broker_state_conflict_total` | Count of state conflicts |
| `broker_backend_failure_total` | Count of dependency errors |
| `broker_http_response_total` | Count of responses by status and endpoint |
| `broker_async_operation_failed_total` | Count of failed async operations |

Do not use username, tenant ID, or instance ID as high-cardinality metric labels. Use bounded labels such as `endpoint`, `error_category`, `status`, and `provider`.

## 11. Testing the Three Error Groups

A test suite must verify status code, error body, and whether the broker triggered side effects.

| Scenario | Error group | Expected outcome |
|---|---|---|
| Missing `Authorization` header | Authentication | 401, does not enter application service |
| Wrong broker password | Authentication | 401, does not call repository/backend |
| Valid platform, but tenant does not own instance | Authorization | 403 or 404 per policy, does not call backend |
| Platform has read permission but not admin permission | Authorization | Action denied |
| Wrong parameter types | Business | 400, no operation/backend resource created |
| `service_id` or `plan_id` mismatch | Business | Rejected per published mapping |
| Instance updating receives incompatible deprovision | Business | 409 or coordinated per policy |
| Tenant exceeds quota | Business policy | Appropriate business error, does not call backend |
| Provider timeout | Dependency | 503 or async operation moves to retry/failed |
| Async disallowed when broker requires async | Protocol/business condition | 422 `AsyncRequired` per OSB API |
| Unexpected broker bug | Internal | 500 with safe description |

### 11.1. Testing Authentication and Authorization

Security filter chain tests must verify:

- Requests without credentials receive 401.
- Requests with wrong credentials receive 401.
- Requests with valid credentials lacking permission receive 403 or 404 per policy.
- Security filter failures do not invoke business services.
- Responses have JSON content type and valid OSB error bodies.

### 11.2. Testing Business Mapping

Use application service tests or `WebTestClient` to verify:

- `InvalidParametersException` maps accurately.
- State conflicts are not turned into 500.
- `BackendUnavailableException` is not turned into 400.
- Responses contain no class names, stack traces, SQL, or secrets.
- Rejected requests produce no outbox events or backend calls.

### 11.3. Testing Anti-Enumeration

Create an instance belonging to another tenant and a nonexistent instance. Send identical requests from a caller lacking visibility to both. If policy uses 404 to hide existence, responses should be equivalent in status and content; avoid noticeable discrepancies in body or response timing.

## 12. Common Design Mistakes

- **Returning 401 for every error:** misleads clients about authorization and business errors.
- **Returning 403 for wrong credentials:** blurs the authentication boundary.
- **Treating valid broker credentials as access to all tenants:** leads to IDOR and accidental resource deletion.
- **Using originating identity headers instead of authentication:** callers can spoof actor details if the source is unverified.
- **Returning 404 inconsistently:** creates side channels leaking resource existence.
- **Mapping every business exception to 400:** ignores state conflicts, async-required conditions, and dependency failures.
- **Returning stack traces in descriptions:** exposes internal structure and backend details.
- **Retrying 401/403 infinitely:** increases load and masks configuration errors.
- **Calling backends before authorization:** can trigger side effects for unauthorized callers.
- **Checking permissions only in controllers:** workers or internal call paths might bypass policy.
- **Letting controller advice overwrite security responses:** filter chain errors get mapped incorrectly.
- **Failing to distinguish sync vs. async errors:** initial responses fail to reflect true operation state.

## 13. Designing Broker Error Handling

When adding an endpoint or lifecycle operation, follow these steps:

1. Define the platform's authentication mechanism.
2. Define permissions at broker, platform, tenant, and resource levels.
3. Define business invariants and valid state transitions.
4. Build stable internal error codes for each root cause.
5. Map errors to HTTP statuses per endpoint and OSB API version.
6. Return bodies with concise, safe descriptions.
7. Separate security filter error handlers from business exception mappers.
8. Verify ownership before calling backends.
9. Classify dependency failures and decide sync/async retries.
10. Write audits, correlation IDs, and secret-free metrics.
11. Write tests for 401, 403/404, business 4xx, 5xx, and anti-enumeration.
12. Document behaviors so platform operators know when to fix requests, permissions, or wait for operations.

## Conclusion

Authentication, authorization, and business errors answer three different questions: who the caller is, whether the caller has permission for this action, and whether the request complies with service state and rules. Authentication failures typically map to 401; authorization failures typically use 403 or 404 under anti-enumeration policies; business errors must be categorized across syntax, validation, state conflicts, capabilities, quotas, and dependency failures.

In Spring Cloud Service Broker, handle authentication in Spring Security, verify ownership and permissions in the application/policy layer, and validate business rules before calling backends. Use OSB API error responses with safe descriptions, stable internal error codes, audits, and dedicated tests for each category. This separation helps the platform respond accurately, prevents unauthorized access, and keeps provision, update, deprovision, and binding lifecycles cleanly operable and diagnosable.
