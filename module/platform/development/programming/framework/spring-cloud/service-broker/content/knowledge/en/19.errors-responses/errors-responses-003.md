# Request Error 400, Conflict 409, and Version Precondition 412

In the **SPRING_CLOUD_SERVICE_BROKER** module, the broker receives requests from the platform to read the catalog, provision service instances, update configurations, create bindings, or reclaim resources. When a request cannot be processed, the HTTP status and error body must tell the platform whether the issue lies in the input data, resource state, or protocol conditions. Misclassification causes the platform to retry a permanent error, ignore a conflict that needs resolution, or send requests under an API version the broker does not support.

The three codes in this lesson serve distinct roles:

- **400 Bad Request:** the request is syntactically or structurally invalid, lacks required fields, or contains values that do not satisfy the input contract.
- **409 Conflict:** the request may be structurally valid, but cannot be applied to the current resource state, or the identifier is already used for a different intent.
- **412 Precondition Failed:** a request precondition is not met. In the OSB API, the critical case is when the broker API version sent by the platform via header is not supported by the broker.

These codes are not optional labels. The broker must map them from errors at the HTTP, domain, persistence, and provider layers under a consistent policy. Error responses must be clear enough for the platform or operator to remediate while never leaking credentials, other tenants' data, or sensitive internal details.

## 1. Reading Status Codes by Cause

A status code describes the request outcome from an HTTP perspective. The error body adds human-readable details. The broker should identify the cause first before choosing the status.

| Status | Cause category | Example in service broker |
|---|---|---|
| **400 Bad Request** | Request does not satisfy syntax or schema | Malformed JSON, missing `service_id`, wrong parameter type |
| **409 Conflict** | Current state does not allow applying the request | Instance ID already bound to another plan, binding currently being created, conflicting update |
| **412 Precondition Failed** | Request precondition is not satisfied | `X-Broker-API-Version` is outside the broker's supported range |
| 401 Unauthorized | Caller is not authenticated | Missing or invalid platform authentication credentials |
| 403 Forbidden | Caller is authenticated but lacks permission | Tenant is not allowed to operate on the instance |
| 404 Not Found | Resource or route does not exist per contract | Instance/binding not found |
| 422 Unprocessable Entity | Request is valid but cannot be processed per business/protocol rules | Async required but platform did not send `accepts_incomplete` |
| 500 Internal Server Error | Unexpected error inside the broker | Bug, internal data corruption |
| 502/503/504 | Communication or availability failure depending on infrastructure | Provider gateway failure, broker/dependent service unavailable, timeout |

The table above is a classification guide. Specific endpoints and OSB API versions may define more detailed responses. The broker must check each endpoint's contract and avoid using a single status for all exceptions.

A helpful rule of thumb:

- If fixing the request is enough to resend it, usually consider 400.
- If an existing state or ongoing request must be resolved, consider 409.
- If the caller must satisfy a protocol precondition before the request is accepted, consider 412.

Do not use 400 for every error just because the request failed. Do not use 409 to signal every retry. Do not use 412 for internal version conflicts unless the endpoint contract defines that precondition.

## 2. Error Response Structure in OSB API

The OSB API uses a JSON error response with an error description field. A response typically looks like:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
~~~

~~~json
{
  "description": "The parameters.storage_gb value must be an integer."
}
~~~

The `description` field should be concise, actionable, and free of sensitive data. The platform may display the description to operators or write it to logs. Therefore, the content must avoid:

- Passwords, tokens, private keys, or connection strings.
- Raw provider responses that may expose infrastructure details.
- SQL statements, stack traces, or internal class names.
- Personal data or metadata belonging to other tenants.
- Authentication credentials in query strings.

The broker can record internal error codes, correlation IDs, and detailed root causes in controlled logs. The public error body should only contain the description aligned with the OSB API contract.

Do not arbitrarily add custom fields to the response if the platform does not support them. If stable error codes are needed for internal observability, store them in structured logs or an error catalog. When the response contract specifies only `description`, return that exact structure.

## 3. HTTP 400: Invalid Request

400 is appropriate when the broker cannot understand or accept the request because the input content fails to satisfy the contract.

Common cases:

- Body is not valid JSON.
- `Content-Type` does not match the endpoint.
- Missing required field according to the request schema.
- Field has the wrong data type, e.g., `storage_gb` is a string instead of an integer.
- Value falls outside schema limits.
- Query parameter has an invalid format.
- Path parameter is empty or violates identifier rules.
- Request body has a structure unsupported in the requested API version.

Example of syntactically invalid JSON:

~~~http
PUT /v2/service_instances/instance-7f3a
Content-Type: application/json
~~~

~~~text
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
~~~

The broker cannot parse the body and returns 400. It should not try to guess intent or auto-repair invalid JSON.

### 3.1. Missing Required Field

Example of a provision request missing `plan_id`:

~~~json
{
  "service_id": "service-postgresql",
  "parameters": {
    "storage_gb": 100
  }
}
~~~

If the endpoint and OSB API version require `plan_id`, the broker returns 400 clearly describing the missing field. Do not pick a default plan automatically unless the product contract defines that behavior and the request is valid under the spec.

### 3.2. Wrong Type or Schema Violation

Suppose the schema requires `storage_gb` to be an integer from 10 to 500:

~~~json
{
  "storage_gb": "100"
}
~~~

The value is a string, not an integer. The broker should not silently coerce types if doing so alters the contract or prevents clients from catching serialization bugs.

Another example:

~~~json
{
  "storage_gb": 900
}
~~~

The data type is right, but it exceeds the maximum. This is still an input error under the schema and can be represented with 400 per the endpoint contract. If the error relates to a tenant's dynamic quota or current capacity, distinguish it from a fixed schema maximum; that may be a business error or another state conflict.

### 3.3. Syntax Errors vs. Business Errors

Distinguish among:

- Unparseable JSON: syntax error.
- Parseable JSON violating schema: input structure error.
- Valid schema but tenant out of quota: dynamic policy error.
- Valid schema but instance is migrating: state error.
- Valid schema but provider temporarily unavailable: infrastructure dependency error.

Do not lump these cases into a single generic exception. Clear classification helps the platform decide whether to ask the user to fix input, wait for an operation, or retry later.

## 4. HTTP 409: Conflict with Current State

409 is appropriate when the request cannot be applied because the resource state or another active operation creates a conflict.

Examples:

- Instance ID is already used for another service or plan.
- Binding ID is already associated with a different consumer or parameters.
- Instance has an incomplete update/deprovision operation.
- An incompatible operation is running on the same resource.
- Record changed after the client previously read its state.
- Lifecycle rules prohibit transitioning from the current state to the target state.

409 does not mean the request JSON is malformed. The request can be completely valid, but the timing or state to which it is applied is incompatible.

### 4.1. Same Resource ID, Different Intent

Suppose `instance-7f3a` was provisioned with `plan-standard`. A new request uses the same instance ID but requests a different service or plan. This is not a retry of the same request.

The broker must compare the service ID, plan ID, and meaningful data against the stored reservation. If the intent differs from the existing resource, return conflict instead of overwriting or creating a second provider resource.

Example error response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json
~~~

~~~json
{
  "description": "The instance identifier is already associated with a different service plan."
}
~~~

Do not include internal tenant IDs or sensitive configurations of the existing instance in the description.

### 4.2. Operation in Progress

An instance may be in `PROVISIONING`, `UPDATING`, or `DEPROVISIONING`. A new request may conflict with the current operation.

For example, the platform sends a plan update while deprovision is running. If the broker allows both operations to run concurrently, the provider could receive modify and delete commands for the same resource. The broker should check the state machine and return conflict or queue according to policy.

If the request is a retry of the same ongoing operation and the broker can recognize the exact fingerprint, resume/return the existing operation per the contract. Do not return 409 for a valid retry just because the resource has an operation; 409 is appropriate when the new request conflicts with the current intent or state.

### 4.3. Binding ID Already Exists

When `PUT` binding is retried with the same instance ID, binding ID, and content, the broker should handle it idempotently. If the same binding ID is reused for a different consumer or permission profile, the broker must detect the conflict.

For example, `billing-binding` was created with role `read_write`. A new request reuses the binding ID but asks for role `admin`. This is a change of intent and must not silently overwrite credentials. The platform must use the proper workflow to change the binding or create a new binding.

## 5. Distinguishing Idempotent Retry from Conflict

A broker system must distinguish three scenarios:

| Scenario | Resource ID | Request intent | Behavior |
|---|---|---|---|
| Retry of same request | Same | Same | Return/continue existing outcome, create no duplicate side effects |
| Valid new request | New or matching update endpoint | Different but permitted | Execute according to lifecycle and policy |
| Conflict | Same | Different or incompatible state | Return 409 or appropriate error |

Examples:

- `PUT` provision with same instance ID, service ID, plan ID, and parameters: may be a retry.
- `PUT` provision with same instance ID but different plan: conflict.
- `PUT` binding with same instance ID + binding ID and same permission profile: retry.
- `PUT` binding with same ID but different parameters: conflict.
- `DELETE` already-revoked binding: handle idempotently per contract; do not raise an internal error just because the resource is already absent if semantics require treating the target state as achieved.

A request fingerprint can help distinguish intent. The fingerprint should be generated from a canonicalized payload, omitting fields that do not affect business semantics such as trace IDs or timestamps. Do not put raw secrets in logs.

## 6. HTTP 412: OSB API Version Precondition

The OSB API uses the **X-Broker-API-Version** header so the platform can indicate the protocol version of its request. The broker must verify that version before processing the body or executing side effects.

Example:

~~~http
PUT /v2/service_instances/instance-7f3a
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

If the broker does not support the requested version, the response can be:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json
~~~

~~~json
{
  "description": "The requested Open Service Broker API version is not supported."
}
~~~

This is a protocol precondition: the platform asks the broker to handle a specific API version, and the broker cannot comply. The broker should not proceed by silently downgrading the version or ignoring the header, because request/response semantics may differ.

### 6.1. Checking Major and Minor Versions

The broker must parse the header according to the version format defined by the OSB API and check the supported range. Do not perform simple lexicographical string comparisons.

For example, comparing `"2.9"` and `"2.10"` lexicographically can yield wrong results. Parse major/minor as integers and apply an explicit support policy.

A policy might be:

- Support only a set of tested minor versions.
- Support from a minimum minor to a maximum minor within the same major version.
- Reject unsupported major versions.
- Never assume a newer minor version is always backward compatible without evaluating the contract.

### 6.2. Missing or Malformed Header

Missing headers and malformed headers must be handled according to the OSB API version contract the broker supports. Do not automatically treat a missing header as the latest version if the specification requires the platform to send the header.

Distinguish among:

- Header absent: request is missing version information.
- Header malformed: version cannot be parsed.
- Header valid but version unsupported: precondition not met.
- Header valid and supported: proceed to request validation.

The exact status for a missing or malformed header must follow the specification version and the broker's compatibility policy; do not assume every header error is 412.

## 7. 412 Is Not Synonymous with Every Optimistic Locking Conflict

In applications, developers may use a version column or ETag to prevent overwriting stale data. That is a resource concurrency control mechanism. It differs from the OSB API version header.

For example, an internal API might use:

~~~http
PATCH /internal/instances/instance-7f3a
If-Match: "version-12"
Content-Type: application/json
~~~

If the current resource has moved to version 13, the `If-Match` precondition no longer holds. HTTP 412 may be appropriate for endpoints supporting conditional requests under HTTP semantics.

However, do not unilaterally add `If-Match` to OSB endpoints or return 412 for every optimistic lock failure if the OSB API contract does not specify it. For standard OSB requests, state conflicts may need to be represented with 409 according to endpoint semantics.

Separate the three kinds of versions:

| Version type | Purpose | Example |
|---|---|---|
| OSB API version | Protocol version between platform and broker | `X-Broker-API-Version: 2.17` |
| Resource version | Record version of instance/binding for concurrency control | `version = 13` |
| Provider API version | API version called by the adapter against infrastructure | Provider SDK/API release |

Do not compare or substitute one kind of version for another.

## 8. Error Handling Flow at the HTTP Layer

A request should pass through an ordered pipeline:

1. Receive request and resolve route.
2. Check protocol headers and API version.
3. Authenticate caller.
4. Parse body/query/path.
5. Validate schema and required fields.
6. Load resource and verify ownership.
7. Check state machine, idempotency, and concurrency.
8. Execute business logic or create async operation.
9. Map result to HTTP response and error body.

A diagram:

~~~mermaid
flowchart TD
    A["OSB HTTP request"] --> B["Check API version"]
    B --> C{"Version supported?"}
    C -->|No| P["412 Precondition Failed"]
    C -->|Yes| D["Authenticate caller"]
    D --> E["Parse and validate request"]
    E --> F{"Input valid?"}
    F -->|No| Q["400 Bad Request"]
    F -->|Yes| G["Load resource and check ownership"]
    G --> H["Check lifecycle state and intent"]
    H --> I{"State conflict?"}
    I -->|Yes| R["409 Conflict"]
    I -->|No| J["Execute use case"]
    J --> K["Map result or downstream failure"]
~~~

Exact ordering may vary based on security requirements and framework design, but the API version must be checked before interpreting body semantics. Never execute side effects before verifying version, authorization, and request validity.

If it is necessary to avoid disclosing resource existence to unauthorized callers, 404 may be returned instead of distinguishing 403/409 depending on security policy. This must be applied consistently to avoid creating a side channel.

## 9. Mapping Internal Exceptions to HTTP Statuses

Provider adapters should not decide HTTP statuses themselves. Adapters should return typed errors or cause codes; the API boundary maps them to OSB responses.

An internal error catalog might include:

| Exception/domain error | Cause | Suggested mapping |
|---|---|---|
| `MalformedRequestException` | Body/query/path unparseable | 400 |
| `RequestValidationException` | Missing field or schema violation | 400 |
| `UnsupportedApiVersionException` | Unsupported OSB API version | 412 |
| `InstanceRequestConflictException` | Instance ID tied to different intent | 409 |
| `BindingRequestConflictException` | Binding ID tied to different configuration | 409 |
| `LifecycleConflictException` | New operation conflicts with current state | 409 |
| `ResourceNotFoundException` | Instance/binding does not exist per contract | 404 |
| `AuthorizationException` | Caller lacks permission | 403 |
| `AsyncRequiredException` | Operation needs async but platform does not accept | 422 per OSB contract |
| `ProviderUnavailableException` | Provider temporarily unavailable | 502/503 depending on adapter and contract |
| `UnexpectedBrokerException` | Unexpected error | 500 |

These mappings are an API boundary policy; verify each case against the OSB endpoint contract and supported version. Do not return raw exception messages from providers to the platform.

## 10. Designing Actionable Error Objects

A good error description should answer:

- Which field or condition was not satisfied?
- Should the caller fix the request, wait for the operation, or use a different API version?
- Can the same request be retried, or must a new request be created?

400 example:

~~~json
{
  "description": "The parameters.storage_gb field must be an integer between 10 and 500."
}
~~~

409 example:

~~~json
{
  "description": "The service instance has an update operation in progress. Retry after the current operation completes."
}
~~~

412 example:

~~~json
{
  "description": "The requested API version is outside the broker's supported range."
}
~~~

Avoid putting internal operation IDs, database keys, or provider hosts in `description` if the platform does not need them. If tracing is needed, the broker can log a correlation ID and expose it through protected support/observability channels.

Avoid vague descriptions like `"Invalid request"`, `"Something went wrong"`, or `"Conflict occurred"` when safer, actionable guidance can be provided.

## 11. Retry Policy by Status

Both platform and broker need to know which errors are retryable and under what conditions.

| Status | Should auto-retry? | Conditions |
|---|---|---|
| 400 | Usually no | Must fix body or query first |
| 409 | Do not retry immediately the same way | Wait for current operation or resolve conflict; then re-read state |
| 412 | Do not retry with same version | Upgrade/downgrade client or broker to use a supported version |
| 429 | Possibly | Follow `Retry-After`/backoff if endpoint supports it |
| 500 | Conditionally | Requires idempotency and verifying side effects before retrying |
| 502/503/504 | Usually yes | Exponential backoff, jitter, and idempotency |

Do not rely on status codes alone to decide retries when side effects may have started. For example, a client timeout has no status response. The broker might have created the provider resource even though the platform never received the response. Therefore, retried requests must go through an idempotency check.

For 409 caused by an in-progress operation, the platform can poll `last_operation` instead of sending a new request. For 412 caused by API version, retrying with the same header will not resolve the root cause.

## 12. 400, 409, and 412 Across OSB Endpoints

The same status can appear on multiple endpoints, but the cause must match the endpoint's semantics.

| Endpoint/use case | 400 | 409 | 412 |
|---|---|---|---|
| GET catalog | Invalid query/header format per contract | Rare; only when state-specific contract exists | Unsupported API version |
| PUT provision | Missing/invalid body field or schema violation | Instance ID tied to different intent or state conflict | Unsupported API version |
| PATCH update | Parameter schema violation or invalid request | Update conflicts with current operation/state | Unsupported API version |
| DELETE deprovision | Invalid query/path | Resource has incompatible lifecycle operation running | Unsupported API version |
| PUT binding | Binding parameter schema violation | Binding ID already exists with different intent | Unsupported API version |
| DELETE unbinding | Invalid request per contract | Binding has another revoke operation or state conflict | Unsupported API version |
| GET last operation | Malformed operation query | Rare; token/state conflict per policy | Unsupported API version |

This is a design guidance matrix. Not every endpoint must emit all three statuses. If a status has no meaning in an endpoint's contract, do not fabricate errors just to make the table uniform.

## 13. Spring Cloud Open Service Broker: Layering Error Handling

In a Spring application, responsibilities should be separated:

| Component | Responsibility |
|---|---|
| HTTP/API layer | Read headers, path, query, and request body |
| Version policy | Check `X-Broker-API-Version` |
| Authentication/authorization | Authenticate platform and verify tenant/resource permissions |
| Request validator | Validate structure and schema |
| Application service | Check lifecycle, idempotency, and domain policies |
| Repository | Detect unique constraints and optimistic locking |
| Provider adapter | Call infrastructure, classify downstream failures |
| Error mapper | Map internal exceptions to status and OSB error body |

Status-mapping logic should not be scattered across individual controllers or provider adapters. A centralized exception mapper at the API boundary keeps responses consistent.

Pseudocode for API version validation:

~~~java
public void requireSupportedVersion(String header) {
    OsbApiVersion requested = OsbApiVersion.parse(header);

    if (!versionPolicy.supports(requested)) {
        throw new UnsupportedApiVersionException(requested);
    }
}
~~~

Pseudocode for conflict classification:

~~~java
public ProvisionResult provision(ProvisionCommand command) {
    InstanceReservation reservation =
        instanceRepository.findById(command.instanceId());

    if (reservation != null) {
        if (!reservation.matchesIntent(command.fingerprint())) {
            throw new InstanceRequestConflictException(command.instanceId());
        }

        return provisionResultForExisting(reservation);
    }

    return provisionCoordinator.start(command);
}
~~~

Pseudocode for error mapping:

~~~java
public ResponseEntity<OsbErrorResponse> map(Exception exception) {
    if (exception instanceof UnsupportedApiVersionException) {
        return response(412, "The requested API version is not supported.");
    }

    if (exception instanceof InstanceRequestConflictException) {
        return response(409, "The instance identifier conflicts with existing state.");
    }

    if (exception instanceof RequestValidationException) {
        return response(400, safeValidationMessage(exception));
    }

    return response(500, "An unexpected broker error occurred.");
}
~~~

This is illustrative pseudocode; Spring Cloud Open Service Broker has specific extension points and response models depending on the library version. Use the exception handling/response mechanisms of your active dependency rather than assuming the methods or classes in the examples are fixed APIs.

### 13.1. Do Not Turn Every Persistence Exception into 409

A unique constraint violation might be a conflict, or it might be a retry race of the same request. After catching a duplicate-key exception, the broker should re-read the record within an appropriate transaction:

- If the record has the same fingerprint and compatible state, handle it as an idempotent retry.
- If the record has a different fingerprint, return conflict.
- If the transaction hit a deadlock or serialization failure, retry the transaction according to policy.
- If the database is unavailable, that is an internal infrastructure error, not a 409.

Similarly, an optimistic locking exception does not automatically mean the client sent an invalid request. Re-read the state and determine whether it is a business conflict or an internally retryable concurrency error.

## 14. Version Compatibility and Phased Rollout

When a broker upgrades libraries or adds support for another OSB API version, all broker instances in the same deployment must enforce a consistent version policy.

A rollout process:

1. Define the range of API versions the broker intends to support.
2. Verify whether the Spring dependency's models and endpoints satisfy those semantics.
3. Write contract tests for each supported version.
4. Deploy the version policy uniformly across all replicas.
5. Monitor requests rejected with 412 by version and platform.
6. Drop support for older versions only after establishing a compatibility plan with connected platforms.

If a load balancer distributes requests across replicas with different version ranges, the same request might succeed on one replica and receive 412 on another. That causes hard-to-diagnose failures. Version policy should be configured centrally or rolled out atomically.

Do not automatically accept untested versions just because the current request structure looks compatible. A new minor version can introduce fields or change semantics the broker does not yet understand.

## 15. Security in Error Handling

Error responses are an outbound information channel. Content must be controlled to prevent data leaks.

- Use standardized messages; never return raw provider exception messages.
- Mask tokens, passwords, connection strings, and private keys.
- Do not expose resource IDs or tenant metadata outside the caller's scope.
- Do not return stack traces or SQL.
- Do not use differing error messages to confirm resource existence to unauthorized callers.
- Attach correlation IDs in internal logs for operator lookups.
- Rate-limit repeated malformed requests if needed to protect the broker.
- Record metrics by error category and endpoint without putting sensitive payloads in metric labels.

For 400, identify the invalid field without echoing full sensitive values. For 409, describe the conflicting state clearly enough to act on without exposing another tenant's operations. For 412, state that the requested version is unsupported and guide the platform toward a compatible version if policy allows advertising the supported range.

## 16. Contract Testing for 400, 409, and 412

Tests must verify status, body, side effects, and retry behavior.

| Group | Test | Expected outcome |
|---|---|---|
| 400 syntax | Malformed JSON body | 400, no resource/operation created |
| 400 schema | Missing required field | 400, safe description |
| 400 type | String sent for integer | 400, no silent coercion |
| 400 range | Parameters exceed schema | 400 per endpoint contract |
| 409 provision | Same instance ID, different fingerprint | 409, no second provider resource created |
| 409 binding | Same binding ID, different permission profile | 409, no new credentials created |
| 409 lifecycle | Incompatible update during deprovision | 409 or defined serialization behavior |
| 409 retry | Same ID and same intent | Idempotent result, no false conflict |
| 412 version | Unsupported version header | 412, no business side effects executed |
| Version parse | Malformed header | Error per version validation contract |
| Provider failure | Provider timeout after side effect | Not blindly mapped to 400 |
| Security | Errors contain no secrets/stack traces | Sanitized response |
| Concurrency | Two concurrent requests for same resource | One reservation; the other classified by fingerprint |
| Regression | Supported versions | Responses compatible with each version |

A useful integration test sends a provision request with an unsupported version and verifies that no reservation, operation, or provider call is created in the database. For 400, verify the request is blocked before side effects. For 409, verify existing resources are not overwritten.

## 17. Observability and Error Operations

The broker should track errors by endpoint, status, version, and internal cause.

Useful metrics:

- Count of 400s by endpoint and validation category.
- Count of 409s by resource state or conflict category.
- Count of 412s by OSB API version and platform client.
- Error request ratio over total requests.
- Retry rate after 409/5xx.
- Count of stuck operations or conflicts with running operations.
- Count of provider errors mapped to 502/503/504.
- Count of requests rejected due to missing or invalid version headers.

Do not use instance ID, tenant ID, binding ID, or free-form error descriptions as high-cardinality metric labels. Put those identifiers in structured logs with proper access controls and link requests using correlation IDs.

Operational dashboards should distinguish client/platform errors, state conflict errors, and broker/provider errors. If the 400 rate rises, the platform may be sending payloads not matching the schema. If 409 spikes, workers may be stuck or the platform may be retrying improperly. If 412 rises, the platform may have upgraded versions before the broker was upgraded consistently.

## 18. Implementation Checklist

Before releasing error handling, verify:

- [ ] 400 is used for invalid request syntax/schema/fields per contract.
- [ ] 409 is used for resource state or intent conflicts, not for valid idempotent retries.
- [ ] 412 is used properly for unmet preconditions, especially unsupported OSB API versions.
- [ ] `X-Broker-API-Version` is parsed and checked by major/minor, not lexical comparison.
- [ ] Missing, malformed, and unsupported version headers are distinguished per contract.
- [ ] Resource version, OSB API version, and provider API version are never conflated.
- [ ] Error bodies follow OSB API structure and contain actionable descriptions.
- [ ] Error responses contain no secrets, stack traces, or raw provider responses.
- [ ] Persistence duplicates distinguish retries with matching fingerprints from conflicting requests.
- [ ] State conflicts are checked before provider side effects.
- [ ] Retry policies match each status and are protected by idempotency.
- [ ] Contract tests cover 400, 409, 412, and related errors.
- [ ] Metrics/logs distinguish client errors, conflicts, version mismatches, and provider failures.
- [ ] All replicas share the same version policy.
- [ ] Error mapping is centralized at the API boundary and documented.

400, 409, and 412 represent three distinct questions: is the request valid, does the current state allow applying it, and are the protocol preconditions met? When a broker classifies errors by cause, verifies the API version before side effects, distinguishes retries from conflicts, and returns safe error bodies, the platform can remediate or retry properly. This is the foundation for Spring Cloud Service Broker to maintain a clear contract across provision, update, binding, and deprovision workflows.
