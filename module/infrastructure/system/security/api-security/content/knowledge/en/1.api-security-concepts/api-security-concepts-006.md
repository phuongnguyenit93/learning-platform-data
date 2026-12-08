# Protecting APIs across design, implementation, and operations

An API is the boundary through which an application receives requests, reads or alters data, and triggers business logic. API security must therefore protect every operation, every data object, and every step in a business flow. Requiring user login, routing traffic over HTTPS, or validating tokens at an API Gateway solves only part of the problem. An API can still expose another customer's data, allow access to administrative functions, accept dangerous input, or consume unintended resources.

In this lesson, **API Security** refers to the set of decisions and safeguards applied across the entire API lifecycle: from contract design, authentication, authorization, input validation, outbound connection handling, and resource protection through testing and production monitoring. The focus is on designing permissions per endpoint, data object, and business flow rather than relying solely on login or HTTPS.

After completing this lesson, readers will be able to:

- Analyze an API's attack surface by endpoint, function, object, and data property.
- Distinguish authentication from authorization while identifying function-level, object-level, and property-level authorization flaws.
- Design input validation rules and restrict untrusted data from entering business logic.
- Identify and mitigate SSRF, resource abuse, and data leakage risks.
- Plan testing, logging, and monitoring to detect anomalous behavior after deployment.

## 1. Starting from assets, trust boundaries, and business flows

Before picking security libraries, determine what the API protects. Assets may include customer profiles, orders, balances, internal documents, identity records, administrative privileges, or the ability to execute a transaction. An endpoint often carries more risk than simply reading or writing a URL: it may expose data, alter state, transfer funds, send invitations, upload files, or cause the system to connect to another network address.

For each business flow, answer these questions:

1. Who or which system is allowed to invoke the API? By what mechanism is that identity verified?
2. What functions is that identity allowed to perform? Do permissions depend on role, OAuth scope, organization, account status, or business conditions?
3. Which objects may that identity act upon? For example, may users read only orders on their own account, or may support agents read orders within an assigned group?
4. Which properties may be read or updated? Permission to edit a profile does not imply permission to modify `role`, `ownerId`, `tenantId`, or `approvalStatus`.
5. What external data enters the system? Does the API access URLs, files, webhooks, or third-party services based on caller-supplied data?
6. Which resources can be consumed? Can a single request create thousands of records, run a heavy query, upload huge files, or trigger CPU-intensive jobs?

Draw data flow diagrams and mark trust boundaries: the internet, API Gateway, application services, databases, queues, file stores, and external services. Data from clients, webhooks, or external systems must all be treated as untrusted until verified. Never assume requests arriving from internal networks are inherently safe; an internal service can be compromised or abused as a pivot point.

A practical analysis technique is building an endpoint matrix. This matrix forces the engineering team to state explicitly who may do what on which data types, while serving as direct input for code reviews and testing.

| Endpoint | Function | Object checks needed | Key permissions/conditions |
|---|---|---|---|
| `GET /orders/{id}` | View order | Does the order belong to the user or assigned scope? | `order:read` and access permission for that specific order |
| `POST /orders` | Create order | Are customer, products, and prices valid? | `order:create`; validate status and purchase limits |
| `PATCH /orders/{id}` | Edit order | Is the order still editable? | `order:update`; allow only permitted fields to be modified |
| `POST /orders/{id}/approve` | Approve order | Does the approver have authority and avoid improper self-approval? | `order:approve`; enforce separation of duties and state checks |
| `GET /admin/users` | Look up users | Does the caller belong to the appropriate admin group? | Dedicated administrative permission, optionally scoped by organization |

Avoid blanket rules such as "any logged-in user may call the API." Permissions must match the impact of each operation.

## 2. Authentication: verifying the caller's identity

**Authentication** answers "Who is calling the API?". **Authorization** answers "What is this identity permitted to do on which data?". Both steps are closely linked yet never interchangeable. Successful authentication only produces a verified identity; it does not automatically grant access to every endpoint or every record.

For APIs using access tokens, the server must verify at minimum:

- Token signature validity against keys and algorithms configured for the system. Never accept arbitrary algorithms declared inside the token itself.
- That `issuer` matches a trusted issuer and `audience` matches the receiving API.
- That the token is not expired (`exp`) and, if present, is already valid (`nbf`).
- That required claims have valid types and values; scopes or authorities are mapped per the API's policy.
- That verification keys are securely managed and rotated. When using JWKS, handle key refreshes and caching per the identity provider's guidance.

Access tokens intended for APIs must be distinguished from ID tokens intended for user login clients. Never place tokens, API keys, or credentials in URLs, because URLs routinely appear in browser history, proxies, and logs. Prefer the `Authorization: Bearer ...` header over TLS.

API keys are useful for identifying calling applications or metering usage, yet an API key alone typically does not prove end-user identity and struggles to express granular permissions. Do not rely on a single shared API key as an authorization mechanism across all customers. For machine-to-machine communication, consider OAuth 2.0 Client Credentials, short-lived credentials, or infrastructure-native workload identities.

If cookies carry login sessions, set `Secure`, `HttpOnly`, and `SameSite` appropriately while evaluating CSRF risk on state-changing operations. TLS protects data in transit, yet cannot fix leaked tokens, misconfigured authentication, or overly broad permissions.

## 3. Authorization by function, object, and property

Authorization must be enforced server-side on every request. Never rely on hidden UI buttons, hard-to-guess IDs, client-sent parameters, or checks performed earlier on a different endpoint.

### 3.1. Function-level permissions

Verify whether the caller is allowed to use the corresponding capability. For example, `order:read`, `order:create`, and `order:approve` are distinct permissions. Someone permitted to view orders is not implicitly permitted to approve orders. Admin endpoints require dedicated permissions and should be scoped by role, organization, or additional conditions.

RBAC (Role-Based Access Control) assigns permissions via roles such as `CUSTOMER`, `SUPPORT`, or `ADMIN`. ABAC (Attribute-Based Access Control) evaluates attributes of the subject, object, and context—for instance, a support agent viewing only records in their assigned region. Both models can be combined: RBAC establishes baseline permissions while ABAC constrains actual scope.

### 3.2. Object-level permissions

Broken Object Level Authorization (BOLA), historically often called IDOR, occurs when an API verifies that a user is logged in yet fails to verify whether that user is authorized on the requested object. For example, a user swaps `/orders/1001` for `/orders/1002` and reads someone else's order.

A reliable safeguard is embedding the permission scope directly into data queries. Illustrative Spring Boot example:

```java
@GetMapping("/orders/{id}")
@PreAuthorize("hasAuthority('order:read')")
public OrderResponse getOrder(
        @PathVariable UUID id,
        @AuthenticationPrincipal ApiPrincipal principal) {

    Order order = orderRepository
            .findByIdAndTenantId(id, principal.tenantId())
            .orElseThrow(OrderNotFoundException::new);

    return orderMapper.toResponse(order);
}
```

In this example, `ApiPrincipal` must be constructed from a verified access token; `tenantId` comes from the trusted identity context rather than a client-asserted query parameter or body field. The query enforces the tenant boundary right where the object is loaded. In single-tenant systems, scope by `ownerId`, assigned group, or the corresponding ownership relation.

Permission checks must occur across every path that accesses an object, including nested IDs, search, file downloads, exports, background jobs, or admin endpoints. If policy requires hiding resource existence, return `404` for both missing and unauthorized objects; if distinguishing them is required, return `403` consistently per agreed policy. Crucially, never leak data through error messages or response timing.

### 3.3. Property-level permissions

Broken Object Property Level Authorization occurs when an API exposes or permits updating properties the caller is not authorized to access. For example, a profile update endpoint deserializes JSON directly into an entity and unintentionally allows clients to submit `role: "ADMIN"`, `tenantId`, or `verified: true`.

Use request DTOs containing only permitted modifiable fields, enforce field-level checks on sensitive properties, and build response DTOs containing only fields permitted to be returned. Avoid binding requests directly to ORM entities. Read and write permissions for a property can differ; an employee may read an approval status without being allowed to modify it.

### 3.4. Permissions by state and business flow

A user holding `order:update` is not necessarily allowed to edit an order at all times. Shipped orders may be locked from edits; a requester may be barred from self-approving; a transaction may be refunded only once. Authorization must therefore incorporate state validation, valid transitions, and separation-of-duties rules.

Enforce these checks in the business or domain service layer so every entry channel shares the same policy. For critical actions, ensure state verification and updates execute atomically or under locking/optimistic versioning so two concurrent requests cannot bypass the same condition.

## 4. Validation and handling untrusted data

Validation must occur at the API boundary before data reaches core business logic. Minimum checks include:

- **Structure and types:** JSON conforms to schema, required fields are present, data types are accurate, and enums accept only defined values.
- **Sizes:** cap string lengths, array element counts, body sizes, nested depth, and file sizes.
- **Value ranges:** positive numbers where appropriate, valid dates, bounded pagination, and well-formed identifiers.
- **Business rules:** order quantity does not exceed inventory, end date follows start date, and current state allows transitioning to the target state.
- **Relationships and permissions:** referenced IDs must exist within the scope the caller is allowed to access.

Example DTO in Java:

```java
public record CreateOrderRequest(
        @NotNull UUID productId,
        @Min(1) @Max(20) int quantity,
        @NotBlank @Size(max = 200) String deliveryNote) {
}
```

Controllers can use `@Valid` to trigger annotation checks before invoking services. However, structural validation does not replace business checks and authorization. A syntactically valid UUID for `productId` may still reference a product belonging to another tenant.

Never trust client-sent identity and authority fields such as `userId`, `ownerId`, `tenantId`, `price`, `isAdmin`, or `approvedBy`. The server must resolve these values from the verified identity and authoritative domain data. Use parameterized queries or safe ORM bindings to prevent injection; never concatenate raw input into SQL, OS commands, or query expressions.

Reject unsupported content types, limit nesting depth and payload sizes, apply consistent Unicode/canonicalization handling, and avoid allowing arbitrary fields to be updated. On output, encode appropriately for the target context and serialize only required fields. Validation does not mean stripping special characters from every string; rules must fit the data type and where the data is used.

## 5. Preventing SSRF when APIs access external resources

Server-Side Request Forgery (SSRF) happens when an attacker causes the server to send requests to an address under their control. Risks commonly arise in URL previews, importing images from URLs, webhooks, proxies, document fetching, or third-party integrations. If the server can reach internal networks, cloud metadata services, or admin interfaces, SSRF turns the API into a pivot for scanning or exfiltrating sensitive data.

The preferred safeguard is designing APIs to accept pre-registered resource identifiers rather than arbitrary URLs. When business requirements strictly mandate accepting URLs, combine multiple layers:

1. Allow only necessary schemes, typically `https`; reject `file:`, `gopher:`, `ftp:`, and unused schemes.
2. Use an explicit allowlist of target hostnames/destinations whenever feasible. Inspect hostnames after parsing URLs with standard libraries; reject user-info segments, unexpected ports, and unintended address formats.
3. Resolve DNS and inspect all returned IPv4/IPv6 addresses. Block loopback, private, link-local, multicast, reserved ranges, and cloud provider metadata addresses.
4. Mitigate DNS rebinding: ensure the validated IP address is the exact address connected to; consider an egress proxy or network layer enforcing allowlist policies.
5. Disable automatic redirect following or re-validate every destination across each redirect hop. Never allow redirects to internal addresses.
6. Set connection/read timeouts, cap response bytes, restrict content types, and limit retries; never return raw internal responses to clients.
7. Restrict the service's network privileges via firewalls, security groups, or egress policies. Applications should not have access to the entire internal network unnecessarily.

Checking URL strings via regex or blocklisting a few hostnames is insufficient. DNS can return multiple addresses, IP addresses have varied representations, and redirects can alter targets. Effective defense combines application-layer checks with network-layer connection restrictions.

## 6. Limiting resource abuse and automated attacks

An API can enforce accurate permissions yet still be abused to exhaust CPU, memory, connections, storage, or third-party service costs. Examples include calling search endpoints with overly broad scopes, triggering continuous exports, uploading massive files, flooding OTP deliveries, or invoking expensive operations via scripts.

Apply limits across multiple dimensions:

- Rate limits by IP, identity, API key, tenant, and operation type. IP-only rate limiting fails when multiple users share NAT or attackers distribute traffic.
- Time-window quotas for costly actions such as sending SMS/emails, exporting data, generating reports, or calling third-party APIs.
- Bounded pagination with a maximum `pageSize`; never let clients request unbounded datasets. Use cursor pagination for large or rapidly changing datasets.
- Caps on request/response sizes, processed record counts, batch item counts, execution timeouts, concurrent connections, and upload sizes.
- Timeouts and circuit breakers for external dependencies; use queues and asynchronous processing for long-running work.
- Protect retryable operations with idempotency keys or unique transaction IDs. Enforce key authorization and scoping, retention periods, and rejection when the same key is reused with a different payload.
- For GraphQL or flexible queries, cap query depth, complexity, node counts, and execution time.

When limits are exceeded, return `429 Too Many Requests` and optionally include `Retry-After` so clients know when to back off. Base limits on real capacity and business impact; monitor thresholds to avoid blocking legitimate traffic. CAPTCHAs or challenges serve only as supplemental layers for specific flows, never as replacements for server-side quotas and resource controls.

## 7. Protecting data and API configuration

Collect and return only data needed for the function. Classify data by sensitivity to choose appropriate storage, encryption, access controls, and retention windows.

- Use TLS for all connections carrying data or credentials; consider mTLS for service-to-service communication requiring mutual identity verification.
- Encrypt sensitive data at rest and separate key management from stored data. Never invent custom cryptography; use vetted key management services or proven libraries.
- Store secrets in a secret manager or equivalent vault; never commit them to source code, container images, public config files, or logs. Rotate secrets whenever exposure is suspected.
- Never log access tokens, refresh tokens, passwords, API keys, payment details, or sensitive personal content. When request correlation is needed, log request IDs and minimized or pseudonymized identifiers.
- Return errors informative enough for clients without exposing stack traces, SQL queries, internal paths, hostnames, or configurations. Use stable error codes and keep technical details in access-controlled internal logs.
- Configure CORS strictly to required origins. CORS is a browser policy, not an authentication or authorization mechanism; non-browser clients can still call the API directly.
- Control caching on responses containing private data; consider `Cache-Control: no-store` for sensitive responses. Configure appropriate security headers and upload/download policies.
- For uploads, validate size, actual content type, filename, access permissions, and storage location; never trust client-declared extensions or `Content-Type`. Store files outside the web root and scan contents when your threat model requires it.

If an API uses cookies for authentication, assess CSRF because browsers attach cookies automatically. With bearer tokens explicitly attached to headers by clients, the CSRF model differs, though tokens remain vulnerable to theft via XSS or insecure client-side storage.

## 8. Security testing per endpoint and business flow

Security testing must validate both permitted and denied behaviors. A test suite showing only that authorized users succeed does not prove the system is secure.

For each endpoint, build a test matrix covering:

- Unauthenticated callers, expired tokens, wrong issuer/audience tokens, or missing scopes.
- Users with a valid role attempting to access another user's or another tenant's objects.
- Users with read access attempting writes; users with update access attempting to alter sensitive fields; standard users attempting admin endpoints.
- Objects in states forbidding the operation; two concurrent requests attempting the same state transition.
- Wrong-type payloads, missing fields, extra fields, oversized strings, out-of-range numbers, large arrays, deeply nested JSON, and invalid content types.
- URLs targeting loopback, private networks, metadata addresses, DNS-rebinding hostnames, internal redirects, or oversized responses when testing URL-fetching features.
- Requests exceeding rate limits, quotas, sizes, timeouts, element counts, or concurrency bounds.
- Responses and logs avoiding leaks of sensitive fields, tokens, stack traces, or cross-tenant data.

Combine appropriate testing layers:

| Testing layer | Objective |
|---|---|
| Unit tests | Verify permission rules, validation, and state transitions in the business layer |
| Integration tests | Verify security filter configuration, tenant-scoped queries, serialization, and error handling |
| API security tests | Send requests with varied identities, permissions, IDs, and payloads per the endpoint matrix |
| SAST and dependency scanning | Detect risky code patterns and libraries with known vulnerabilities |
| DAST/fuzzing | Probe anomalous payloads, malformed inputs, and runtime API behavior |
| Penetration testing | Evaluate attack chains and trust boundaries in realistic system contexts |

Integrate critical authorization tests into CI so BOLA, function-level, or sensitive-property bugs are caught before release. Use isolated test data; never run penetration tests against production without approved scope and scheduling.

## 9. Monitoring and response in production

Not all anomalous behavior can be prevented upfront. Systems need sufficient telemetry to detect, investigate, and contain impact.

Structured logs should record request ID, endpoint or route template, method, outcome, latency, minimized identity, relevant tenant, and authorization decision type. Do not log tokens or full bodies by default. For critical operations—such as permission changes, transaction approvals, refunds, or sensitive data access—maintain tamper-evident audit logs recording who acted, on which object, when, and with what outcome.

Monitor metrics such as `401`/`403`/`404`/`429` rates, failed requests, latency, per-endpoint traffic, quota usage, downstream errors, and validation failure counts. A sudden spike in `403` errors may indicate permission probing; many requests against sequential IDs may signal object enumeration; low request volume paired with heavy queries may point to resource abuse.

Configure alerts based on thresholds and behavioral patterns rather than single HTTP status codes alone. During incidents, response playbooks should cover scoping impact, revoking or rotating exposed credentials, reducing privileges or blocking abusive sources, preserving logs for forensics, safely recovering, and adding regression tests. API Gateways, WAFs, and intrusion detection systems help observe or block certain attack patterns, yet object-level and business-rule authorization must still be enforced inside the application.

## 10. Pre-release checklist for an endpoint

Before shipping an endpoint to production, developers and reviewers can use this checklist:

- [ ] Assets, legitimate callers, trust boundaries, and business impact are identified.
- [ ] HTTP methods, request/response schemas, error codes, and size limits are clearly defined.
- [ ] Tokens or service identities are authenticated with all required conditions.
- [ ] Function-level authorization is enforced for the endpoint.
- [ ] Object-level and sensitive property-level permissions are enforced.
- [ ] State transition rules and separation of duties are enforced in the business layer.
- [ ] Input data is validated for structure, value ranges, size, and business rules.
- [ ] Client-asserted IDs, tenants, owners, roles, prices, or statuses are never trusted.
- [ ] Outbound connections enforce destination allowlists/policies, timeouts, response size caps, and egress controls; SSRF is assessed.
- [ ] Rate limits, quotas, pagination, and resource limits fit the endpoint's impact.
- [ ] Responses contain only needed fields; secrets and sensitive data never appear in logs or errors.
- [ ] CORS, caching, cookies/CSRF, uploads, and downloads are configured for the usage model.
- [ ] Tests cover both valid access and denied scenarios across the permission matrix.
- [ ] Logs, audit trails, and alerts suffice to detect abuse or anomalous access.

## 11. End-to-end scenario: order view and approval API

Suppose an e-commerce system defines three roles: customer, support agent, and manager. The API provides `GET /orders/{id}`, `PATCH /orders/{id}`, and `POST /orders/{id}/approve`.

Customers may only view orders belonging to their own account. Support agents may view orders within their assigned group but must not approve them. Managers may approve orders within their managed region, provided the approver is not the requester if policy mandates separation of duties. Customers may update delivery notes while the order remains in an editable state; they cannot alter prices, owner, tenant, or approval status.

A secure design implements these steps:

1. Verify the access token, issuer, audience, expiration, and signature; construct a trusted principal for the request.
2. Check functional permissions matching each endpoint.
3. Query the order scoped to the customer, support group, or managed region the principal is permitted to access.
4. Use a dedicated DTO for delivery notes; never bind the request to the order entity.
5. Verify order status prior to updating or approving; execute updates with concurrency control to prevent double approval.
6. Enforce rate limits, audit-log approval actions, and monitor denied access attempts.
7. Test a customer accessing another user's ID, a support agent calling the approval endpoint, a manager approving across regions, and clients attempting to inject `approved` or `price` fields.

This scenario illustrates how API security combines authentication, function-level permissions, object-level permissions, property-level permissions, and business rules. Missing any single layer can undermine the remaining controls.

## Conclusion

A secure API must accurately answer three questions on every operation: **who is calling, what are they allowed to do, and which data may they affect under what business conditions**. From there, teams layer appropriate validation, resource limits, outbound connection protections, data minimization, testing, and monitoring. HTTPS and authentication are mandatory foundations; true security depends on applying these rules consistently across every endpoint and the entire operational lifecycle.
