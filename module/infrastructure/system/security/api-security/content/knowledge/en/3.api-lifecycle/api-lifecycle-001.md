# Designing Contracts and Threat Models Before Implementation

In the **API Lifecycle** chapter of the `SECURITY_API_SECURITY` module, contract design and threat modeling are tasks that must be completed before writing endpoints. The goal of API security is to protect each endpoint, each data object, and each business flow; successful login or using HTTPS solves only part of the problem. Therefore, the contract must clearly describe authentication, function-level and object-level authorization, data validation, resource limits, information protection, and activity logging. A threat model helps identify the ways an actor can abuse those flows, then turns risks into concrete requirements and test cases.

## 1. Why Design Before Implementation?

An API contract is a testable agreement between the API caller and the API provider. It describes what an endpoint does, what data it accepts, what data it returns, what identity and permissions it requires, what errors may occur, and what usage limits apply. A good contract helps frontend, mobile apps, other services, testers, and operations teams share the same understanding of behavior.

A threat model answers different questions: what data needs protection, who can interact with the system, where trust boundaries lie, which inputs can be controlled, and what happens if a caller intentionally bypasses permissions or exhausts resources?

These two activities complement each other:

- The contract defines allowed behavior and the conditions required to perform that behavior.
- The threat model checks whether that behavior and those conditions can be exploited through a realistic attack flow.
- Security requirements link analysis results to implementation, testing, and monitoring.

If security is only added after an API is already in use, the development team may have to change schemas, error codes, access permissions, or business rules. Such changes easily cause compatibility issues and leave endpoints with inconsistent policies. Clarifying these decisions from the start helps avoid this gap.

## 2. Finalizing Business Context and API Scope

Before choosing URLs or schemas, describe the business flow that the API serves. An endpoint should not be designed solely from a database table name or a UI screen. You need to know who performs the action, which object the action affects, what state the object is in, and whether the result affects other systems.

For each flow, record at least:

| Item | Question to answer | Example |
|---|---|---|
| Actor | Who calls the API? | Customer, support staff, administrator, internal service |
| Purpose | What action does the caller want to perform? | View order, cancel order, update address |
| Object | What data is read or modified? | Order, customer profile, attachment |
| Ownership scope | Who or which tenant owns the object? | Order creator and the organization owning the order |
| State | When is the action valid? | Cancel only when the order is pending processing |
| Sensitive data | Which fields must be restricted? | Address, phone number, payment information |
| Side effects | Does it call another service or trigger other tasks? | Issue refund, send email, call shipping service |

Clearly distinguish between types of actors. A logged-in user does not implicitly have administrative privileges. An internal service should not be trusted unconditionally either just because it resides on a private network. Each identity needs an appropriate purpose, permission scope, and verification method.

Also identify unexpected but plausible flows: a user changing `orderId` in the URL, sending a forged `tenantId` field, replaying a payment request, submitting a URL pointing to an internal address, or sending thousands of expensive search requests. These are important inputs for the threat model.

## 3. Designing a Testable API Contract

### 3.1. Defining Endpoints by Business Action

Each endpoint should have a clear purpose. Choose the HTTP method according to the semantics of the action: `GET` to read, `POST` to create a resource or execute a business command, `PUT` to replace, `PATCH` to partially update, and `DELETE` to delete according to a published policy.

Do not bundle multiple different actions into one generic endpoint just because they operate on the same table. For example, canceling an order has its own state conditions, permissions, and side effects; it needs to be described as a business action with explicit rules.

For each endpoint, the contract should specify:

- Method, path, API version, and business purpose.
- Accepted path parameters, query parameters, headers, and body.
- Schema, data types, required fields, lengths, value ranges, and size limits.
- Authentication rules and functional permissions.
- Object access conditions and read/write permissions for each property.
- Response format, fields allowed to be returned, and possible error codes.
- Rate limits, processing timeouts, page sizes, and other resource limits.
- Idempotency rules, concurrency handling, and side effects, if any.

### 3.2. Separating Authentication from Authorization Layers

Authentication identifies the person or service making the call. Authorization decides what that identity is allowed to do on which resource. A valid access token only proves identity and certain attributes of the access session; it does not prove the caller is allowed to read every object whose ID can be guessed.

Describe at least the following three permission layers:

1. **Function-level authorization:** Is the caller allowed to perform this action? For example, only staff with the `orders:refund` permission can issue refunds.
2. **Object-level authorization:** Is the caller allowed to operate on this specific object? For example, a customer can only view orders belonging to their own account or tenant.
3. **Property-level authorization:** Which fields can the caller read or modify? For example, a customer can update the shipping address but cannot modify `price`, `role`, or `tenantId` themselves.

Scopes in a token can express part of function-level permissions, but they are usually insufficient to decide permissions on a specific object. Object-level permission checks must be based on the relationship between the authenticated identity and the requested resource. Property-level permission checks need to be applied to both input data and returned data.

Do not take identity or tenant from a client-supplied field if that value must be determined from the token or server context. If a request includes `tenantId`, the server must verify it against policy and the authenticated identity; do not use that value directly as the basis for granting access.

### 3.3. Putting Validation Rules in the Contract

Validation must determine which data is accepted before data enters business processing. Do not merely write "body is valid JSON." Explicitly define:

- Required fields, optional fields, data types, and valid value ranges.
- Maximum length, element count limits, format, units, and time zones.
- Read-only or server-managed fields.
- How undeclared fields are handled: rejected or ignored according to a consistent rule.
- Business constraints that cannot be expressed by schema alone, such as the order state needing to allow cancellation.

Prefer an allowlist: accept only the fields required by the action. Use a dedicated request DTO instead of binding the entire JSON payload directly to a persistence entity. This mitigates mass assignment flaws, where a client adds fields such as `isAdmin`, `ownerId`, `tenantId`, or `discount` to alter properties they are not authorized to modify.

Syntactic validation does not replace business or authorization checks. A well-formed `orderId` can still belong to someone else. A syntactically valid URL can still point to an internal network address. Each layer requires its corresponding check.

### 3.4. Restricting Returned Data

The response contract needs to list the fields permitted to appear. Do not return an entire entity or database record simply because it is convenient for implementation. Returned data should be sufficient for the client's task and must not contain internal fields, secrets, other tenants' information, or properties the caller is not permitted to view.

If two roles have different view permissions, clearly define how fields are filtered for each role. The same object can have multiple representations depending on permissions. Hiding data in the UI is not a protective measure; the server must strip unauthorized fields before serializing the response.

### 3.5. Standardizing Errors and Operational Behavior

The contract should specify HTTP status codes and a stable error structure. For example:

| Code | Common meaning | Security note |
|---|---|---|
| `400` | Malformed request or failed validation | Do not return stack traces or internal details |
| `401` | Missing or invalid authentication credentials | Do not reveal token or key details |
| `403` | Authenticated but lacking permission to execute | Use consistently with resource-hiding policy |
| `404` | Resource not found | Can be used to avoid revealing existence of out-of-scope objects |
| `409` | State or version conflict | Describe how the client should handle conflicts |
| `413` | Request content exceeds limit | Limits should be enforced before reading the full payload when possible |
| `429` | Usage limit exceeded | Can include `Retry-After` if appropriate |
| `5xx` | Server-side error | Public responses must not contain sensitive debug information |

Do not use error codes to inadvertently confirm the ID of a confidential resource. For instance, if policy requires hiding orders belonging to another tenant, returning `404` may be more appropriate than `403`. This decision needs to be documented in the contract so clients and testers understand the same behavior.

For operations that clients may retry, clearly define idempotency. An `Idempotency-Key` can be used for transaction creation or commands with side effects; the server must bind the key to the identity, operation scope, and request content, and store the result long enough to satisfy business requirements. Simply adding a header without a server-side deduplication mechanism does not create idempotency.

### 3.6. Publishing Resource Limits

The contract must state limits that affect resource consumption: maximum `pageSize`, number of filters, query depth, body and file size, timeouts, concurrent tasks, and call frequency. Expensive operations such as report exports, complex searches, or file processing may require separate quotas.

Limits need to be tied to an appropriate context such as identity, client, tenant, or endpoint. Limiting solely by IP is often insufficient when multiple users share NAT or when a user can rotate IPs. An API gateway can help with rate limiting, but the service still needs to enforce business conditions and its own internal limits.

## 4. Contract Example for Order Cancellation

Suppose the system allows customers to create an order cancellation request. A condensed contract might look like this:

```http
POST /v1/orders/{orderId}/cancellations
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: <unique-request-key>

{
  "reason": "CUSTOMER_REQUEST",
  "comment": "I entered the wrong shipping address"
}
```

Successful response:

```http
HTTP/1.1 201 Created
Location: /v1/cancellations/can_123
Content-Type: application/json

{
  "id": "can_123",
  "orderId": "ord_456",
  "status": "ACCEPTED",
  "createdAt": "2026-11-18T10:30:00Z"
}
```

Security conditions that must accompany the contract:

| Control layer | Rule |
|---|---|
| Authentication | Token is valid, matches the API audience, and is issued by a trusted issuer |
| Function-level authorization | Identity has the `orders:cancel` permission or equivalent business permission |
| Object-level authorization | Order belongs to the identity's tenant; customers may only cancel their own orders |
| Business state | Accepted only when the order is in a cancellable state |
| Property-level authorization | Accepts only `reason` from the published value set and `comment` within length limits; rejects fields outside the schema |
| Trusted data | `tenantId`, requester, and creation timestamp are taken from the server context |
| Deduplication | The same `Idempotency-Key` within the same scope does not create two cancellation requests |
| Limits | Appropriate quota exists for cancellation operations; payload and comment have maximum sizes |
| Response | Returns only the cancellation ID, order ID, status, and necessary timestamp |

If the order belongs to another tenant, the API applies the published resource-hiding policy, such as returning `404`. If the order belongs to the caller but has already been delivered and cannot be canceled, return `409` to indicate a state conflict. If the token is valid but lacks functional permission, return `403` according to the system's error policy.

This example shows that an endpoint requires more decisions than verifying a token. The same request can pass authentication and still need to be rejected due to lacking functional permission, not owning the object, violating state rules, or submitting disallowed properties.

## 5. Building a Threat Model for an API Flow

Threat modeling is the structured modeling of assets, actors, data flows, trust boundaries, and attack scenarios. It is not merely a generic vulnerability checklist. The scope of analysis must be tied to specific business flows and endpoints.

### 5.1. Identifying Assets, Actors, and Trust Boundaries

**Assets** can include personal data, payment information, orders, administrative privileges, tokens, signing keys, tenant data, transaction integrity, or system availability.

**Actors** include regular users, staff, administrators, integration services, external partners, and unauthenticated attackers. For each actor, document their initial permissions, the data they control, and what capabilities they could gain after an account or token compromise.

**Trust boundaries** appear when data or commands cross from a zone of one trust level to another, such as from the Internet into the API gateway, gateway to service, service to database, or an internal service calling a partner. Do not assume data is safe simply because it arrives from another service on a private network.

A simple flow diagram:

```mermaid
flowchart LR
    C[Client / Partner] -->|HTTPS, token, request| G[API Gateway]
    G -->|Verified identity, request| S[API Service]
    S -->|Permission-scoped query| D[(Database)]
    S -->|Controlled outbound request| E[External Service]
    D -->|Policy-compliant data| S
    E -->|Untrusted response by default| S
    S -->|Filtered response data| G
    G -->|Response| C
```

At each arrow, ask who controls the data, to what extent the data has been authenticated or validated, and what actions the receiving component can take with that data. The gateway may verify the token, but the service still has to check permissions on the object and business state it handles.

### 5.2. Listing Entry Points and Data Flows

For each endpoint, document path parameters, queries, headers, body, uploaded files, webhooks, callback URLs, and data fetched from external services. Mark inputs that can be controlled by clients or partners. Trace that data through parsing, validation, querying, data writes, network calls, and response serialization.

Pay special attention to flows that can cause the service to perform actions on the caller's behalf: accessing client-supplied URLs, querying data by ID, downloading files, sending webhooks, generating reports, running searches, or processing payments. These are often where a syntactically valid request can cause unintended impact.

### 5.3. Using STRIDE and API-Specific Risks

STRIDE helps review threat categories: Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege. For APIs, each category needs to be translated into endpoint-specific scenarios.

| Risk | Example scenario | Controls to include in design |
|---|---|---|
| BOLA / IDOR | A user changes `orderId` to read or modify someone else's order | Check permissions per object; query within tenant and owner scope; test cross-access |
| BFLA | A customer account calls a refund or administrative endpoint | Check function-level permissions on the server for every endpoint and every action |
| BOPLA / mass assignment | Client reads internal fields or sends `role`, `price`, `tenantId` to modify data | Allowlist request fields; role-based response DTOs; property read/write policies |
| SSRF | An endpoint importing data from a user-supplied URL accesses internal addresses | Restrict outbound destinations, block internal IPs and metadata addresses, control DNS and redirects |
| Injection | Filter or sort values are concatenated directly into a query | Validate value ranges, allowlist field/sort key names, use parameterized queries |
| Resource exhaustion | Oversized `pageSize`, deeply nested queries, huge files, or expensive operations called repeatedly | Limit size, depth, timeouts, concurrency, quotas, and rate limits |
| Replay / duplicate processing | Client or attacker replays a transaction creation command | Idempotency, state checks, signatures, and timestamps for webhooks as appropriate |
| Data leakage | Responses or logs contain tokens, personal information, or other tenants' data | Field filtering, data classification, log masking, and log access control |
| Token spoofing or abuse | Token has wrong audience, is expired, or is used out of scope | Verify issuer, audience, expiration, signature, and scope; revoke or rotate by design |

The names BOLA, BFLA, and BOPLA highlight three distinct forms of authorization bugs. They are not solved by a single login check. Corresponding checks must be identified at the exact place where actions and data are processed.

### 5.4. Concrete SSRF Analysis

SSRF (Server-Side Request Forgery) occurs when a service sends network requests to a destination controlled or influenced by the caller. Features such as importing data from a URL, generating link previews, verifying webhooks, fetching documents, or URL proxying all require review.

Prefer accepting a system-managed resource identifier rather than an arbitrary URL. If the business flow strictly requires accepting a URL:

- Allow only necessary schemes, typically HTTPS; reject unwanted schemes.
- Use an allowlist of destination hostnames or domains aligned with business needs. Do not rely solely on URL string checks.
- Resolve DNS and inspect actual IP addresses; block loopback, private, link-local, multicast, and reserved ranges, covering both IPv4 and IPv6.
- Re-validate destinations after redirects and prevent DNS rebinding from changing the target after verification.
- Limit the number of redirects, timeouts, response size, and processed content types.
- Apply egress firewalls or policy-enforcing proxies so the service cannot arbitrarily access internal networks or metadata endpoints.
- Do not include external response contents in logs or public responses without sanitizing sensitive data.

Validating URLs with regex alone is not enough to prevent SSRF because domain resolution, IPv6 addresses, redirects, and DNS behavior can make the actual destination differ from the initial input string.

### 5.5. Estimating and Handling Risks

For each scenario, document the affected asset, exploitation conditions, likelihood, impact, existing controls, and additional actions needed. A low-to-high likelihood and impact scale can be used for prioritization; what matters is that the rationale for ratings is clear and consistent.

Not every risk requires the same treatment. The team can mitigate it with technical controls, avoid the dangerous flow, transfer part of the risk via a specialized service, or accept residual risk when an accountable owner and rationale are documented. Critical risks involving cross-tenant access, sensitive data, administrative privileges, or internal network access must be addressed before the endpoint is released.

## 6. Turning the Threat Model into Per-Endpoint Requirements

Analysis results are only useful when they can be traced to the contract, implementation, and tests. Create a security matrix for each endpoint or group of endpoints sharing the same policy:

| Category | Details to record | Verification question |
|---|---|---|
| Identity | Token type, issuer, audience, lifetime, client | Which identities are accepted? |
| Function-level authorization | Required role, permission, or scope | Does the caller have permission to perform the action? |
| Object-level authorization | Tenant, owner, relationship to resource | Does the caller have permission on this specific object? |
| Property-level authorization | Readable and writable fields per role | Can out-of-scope fields be read or modified? |
| Validation | Schema, allowlist, limits, business state | Where are invalid or anomalous inputs rejected? |
| Network interaction | Target host, redirects, DNS, timeout, egress | Can input data cause the service to access an unsafe destination? |
| Resources | Rate, quota, size, concurrency, timeout | Can a single client exhaust resources? |
| Data | Classification, encryption, response, logs, retention | What data is returned and stored? |
| Audit | Event, actor, object, outcome, correlation ID | Can an action be investigated without exposing secrets? |

Each requirement should have an owner and a verification method. For example, a requirement like "prevent BOLA" is too vague. A more testable requirement is: "For all order read, update, or cancel operations, the service verifies that the order belongs to the authenticated identity's tenant; requests using another tenant's ID are rejected with the published error code; automated tests exist for cross-tenant access."

OpenAPI is useful for describing methods, paths, schemas, security schemes, parameters, and responses. However, a `security` declaration alone cannot fully describe per-object or per-property permissions. Supplement it with business descriptions or a policy matrix clearly linked to `operationId` so reviewers and testers know which rules to verify.

## 7. Preparing Security Tests Before Finishing Implementation

For each identified risk, create at least one test case with input conditions and expected outcomes. The test suite should include both allowed cases and cases that must be rejected.

For the order cancellation example above, you can start with the following cases:

| Test case | Data or condition | Expected result |
|---|---|---|
| Missing authentication | No token sent | `401`; no side effects executed |
| Invalid token | Expired token, wrong issuer, or wrong audience | `401`; no token verification details disclosed |
| Missing functional permission | Valid token without `orders:cancel` | Rejected per `403` policy |
| Cross-tenant access | Using `orderId` from another tenant | Rejected; no data read or modified |
| Property-level violation | Sending extra `tenantId`, `ownerId`, or `status` | Validation rejects out-of-schema fields; data unchanged |
| Invalid state | Order already delivered or already canceled | `409`; no new cancellation request created |
| Duplicate request | Resending the same idempotency key | Does not create duplicate business side effects |
| Limit exceeded | Oversized payload or excessive request rate | `413` or `429` depending on cause |
| Sensitive data | Inspect response and logs | No tokens, secrets, or disallowed fields |

For endpoints with outbound URLs, add test cases for loopback, private IPs, link-local, metadata addresses, IPv6, hostnames resolving to blocked IPs, redirects to blocked targets, and DNS changes between steps. Also test actual network configuration because unit tests on a URL validator do not prove that egress policies are working.

Combine the following test types:

- **Unit tests:** verify validation, policies, and state rules at the function or service level.
- **Integration tests:** verify authentication middleware, tenant-scoped queries, transactions, idempotency, and error handling across components.
- **API security tests:** send requests with different identities, IDs, properties, and payloads to catch BOLA, BFLA, BOPLA, and resource abuse.
- **Negative tests:** verify invalid requests are rejected before creating side effects.
- **Configuration tests:** verify TLS, CORS, gateway, size limits, timeouts, and egress policies in the deployment environment.

Do not check only the response code. For rejected cases, verify that the database, queues, external services, and side effects are not altered unintentionally.

## 8. Linking Monitoring to Identified Risks

Security design should define operational signals before release. Logs and metrics should help detect anomalous behavior, investigate incidents, and verify whether policies are working.

Track the following per endpoint and appropriate context:

- Rates of `401`, `403`, `404`, `429`, and `5xx`; watch for abnormal spikes or repetitive access patterns.
- Denied object access counts, especially sequential ID probing or cross-tenant access attempts.
- Token verification failures, wrong-audience tokens, and unusual permission usage.
- Slow requests, large payloads, expensive queries, growing queues, and reached quota limits.
- Rejected outbound connections, unusual redirects, and external service call errors.
- Duplicate request rates, idempotency conflicts, and abnormal business state transitions.

Audit events can include timestamp, correlation ID, actor ID, tenant ID, operation, object type, allow/deny outcome, and a safe policy reason. Do not write access tokens, refresh tokens, secret keys, passwords, or full payloads containing personal data into logs. If partial data must be logged for investigation, there must be masking rules, access controls, and retention limits.

## 9. Review Process Before Starting Implementation

Before moving the contract to implementation, the development team and reviewers should jointly confirm the following outputs:

1. **Business flow description:** actors, purpose, objects, states, and side effects are clear.
2. **Endpoint catalog:** methods, paths, schemas, responses, and error codes are agreed upon.
3. **Permission matrix:** authentication, function-level, object-level, and property-level permissions are defined for each endpoint.
4. **Boundaries and data flows:** untrusted inputs, sensitive data, external services, and data paths are marked.
5. **Threat model:** BOLA, BFLA, BOPLA, SSRF, injection, replay, data leakage, and resource exhaustion scenarios are reviewed within realistic scope.
6. **Control requirements:** each significant risk has a treatment, an accountable owner, and a verification method.
7. **Test plan:** includes positive, negative, cross-tenant access, resource limit, and side-effect checks.
8. **Monitoring plan:** audit events, metrics, alerts, and data requiring log masking are defined.

The review should check consistency across endpoints. The same resource type should not have different ownership policies unless required by business rules. The same token type should not be interpreted differently between the gateway and the service. Exceptions—such as support staff accessing customer orders—must have dedicated permissions, limited scope, and full auditing.

If unresolved questions remain, document the assumptions, decision makers, and impact of those assumptions. Do not leave a critical rule such as "who is allowed to view an order" only in verbal discussions or developer guesswork.

## Conclusion

Contracts and threat models provide the foundation for designing secure APIs from the start. The contract describes endpoints, data, permissions, and limits; the threat model identifies how those flows can be abused; the security matrix and test suite turn findings into verifiable requirements. When these decisions are clearly documented per endpoint, object, and business flow, implementation, review, testing, and monitoring can all rely on the same security policy.
