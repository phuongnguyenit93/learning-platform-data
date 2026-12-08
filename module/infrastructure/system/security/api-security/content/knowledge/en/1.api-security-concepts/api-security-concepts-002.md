# API security encompasses identity, authorization, input, and output

API security is the set of controls that protect individual endpoints, data objects, and business flows. An API that merely uses HTTPS or requires user login can still be exploited if a caller is allowed to read someone else's data, submit dangerous input, consume excessive resources, or receive internal fields in responses.

When designing an endpoint, four consecutive questions must be answered:

1. **Identity:** Who is calling the API?
2. **Authorization:** What actions is that identity permitted to perform on which data objects?
3. **Input:** Is the incoming data structurally valid, valid under business rules, and safe to process?
4. **Output:** Does the response disclose only the data the caller is permitted to know?

These four parts complement one another. Identity establishes the basis for permission decisions; authorization restricts actions and data scope; input controls protect the system while receiving and processing requests; output controls prevent sensitive data from leaking out.

## 1. Identity: accurately identifying the API caller

Identity is the information representing the principal making a request. A principal can be a user, a third-party application, an internal service, a device, or a background job. Each type of principal has an appropriate authentication method, but in all cases the system must determine which user or workload a credential belongs to.

**Authentication** is the process of verifying credentials to confirm identity. Common mechanisms include:

- **Session cookie:** suitable for web applications with login sessions; cookies must be protected with appropriate `HttpOnly`, `Secure`, and `SameSite` attributes. Because browsers attach cookies automatically, state-changing requests also need proper CSRF protections.
- **OAuth 2.0 access token:** commonly used to grant API access to applications or users. With JWTs, the resource server must verify the signature, issuer, audience, expiration, and relevant conditions before trusting claims.
- **API key:** typically identifies an application or integration client. An API key does not by itself prove who the end user is and should not be treated as a fine-grained authorization mechanism.
- **Mutual TLS (mTLS):** uses digital certificates to authenticate workloads or client machines in service-to-service connections.

Self-asserted data from the client must never be treated as proof of identity. For example, `userId`, `tenantId`, `role`, or `isAdmin` inside a JSON request does not prove the sender owns that identity or role. The server must derive identity from verified and validated credentials.

With JWTs, successfully decoding a token is not enough. The server must verify the signature with trusted keys and validate `iss` (issuer), `aud` (audience), `exp` (expiration time), and required claims according to the security contract. A token issued for one API should not be accepted arbitrarily by another API. Credentials also need expiration, revocation or rotation processes, and must never be logged verbatim.

Identity answers **who is calling**, not what they are permitted to do. A valid token only proves that an identity has been authenticated; it does not grant access to every resource.

## 2. Authorization: enforcing permissions at the right scope

Authorization determines whether an identity may perform a specific action on a specific resource within the current context. This check must be performed on the server side for every protected request.

An endpoint typically requires at least three authorization perspectives:

| Scope | Question to check | Example |
| --- | --- | --- |
| Function-level | Is the caller allowed to use this function? | A support agent may view orders but must not issue refunds. |
| Object-level | Is the caller allowed to act on this specific record? | A user may only view orders belonging to their own account or tenant. |
| Property-level | Is the caller allowed to read or modify this data field? | A user may update the shipping address but must not set `totalPrice`, `ownerId`, or `status`. |

Checking permissions only at the endpoint level is not sufficient. For example, `GET /api/orders/{orderId}` may require login, but if the server queries solely by `orderId`, a user can swap the ID to read another person's order. This is an object-level authorization flaw, commonly known as IDOR or BOLA.

There are two common approaches to expressing permissions:

- **RBAC (Role-Based Access Control):** grants permissions through roles such as `ADMIN`, `SUPPORT`, or `CUSTOMER`. This is easy to manage when permissions map relatively stably to roles.
- **ABAC (Attribute-Based Access Control):** makes decisions based on attributes of the subject, resource, and context, such as tenant, owner, order status, time, or sensitivity level.

A system can combine both: roles or scopes determine whether a user can invoke a function; ownership, tenant membership, and business state determine whether they can act on a specific record.

Key principles:

- Deny by default if no explicit permission rule exists.
- Enforce permissions on the server for every request; hiding buttons in the UI is not a security control.
- Never trust `tenantId`, `ownerId`, role, or status sent by the client. Obtain identity attributes from the authenticated identity and permission data from trusted server-side sources.
- Also check business state. A user authorized to edit an order might still be prohibited from editing it after the order has shipped or been locked.
- Return `403 Forbidden` when indicating the resource exists but the caller lacks permission; `404 Not Found` may be used to conceal resource existence if that is a consistent system policy.

## 3. Input: controlling incoming data

All external data sent to an API must be treated as untrusted, including data arriving from internal applications. Input can appear in paths, query strings, headers, cookies, JSON bodies, multipart files, or URLs that the server is asked to fetch.

Input controls should be layered:

### 3.1. Structure and type validation

Verify that the request conforms to the schema: required fields, data types, length, format, value range, element count, and overall payload size. Accept only the fields the endpoint actually supports. For enum values, validate against an allowlist rather than accepting arbitrary strings.

For example, a shipping address update endpoint only needs to accept the `address` field. Do not bind JSON directly to an `Order` entity containing `tenantId`, `ownerId`, `totalPrice`, and `status`, because clients could supply extra fields the endpoint never intended to allow changing. Use dedicated request DTOs for each operation.

### 3.2. Business semantics validation

A type-valid value can still be invalid under business rules. Item quantity may be an integer, yet must be greater than 0 and within allowed limits; an end date cannot precede a start date; a canceled order cannot transition directly to delivered.

Validation should occur at the API boundary and continue to be enforced in the business layer or database where needed. Never rely on UI validation, since clients can be replaced or bypassed.

### 3.3. Preventing injection and handling data in context

Never concatenate input strings directly into SQL queries, OS commands, expressions, or queries. Use prepared statements/parameterized queries and safe framework APIs. When embedding data into HTML, JavaScript, URLs, or other contexts, apply context-appropriate output encoding. Validation rejects malformed data but does not replace parameterization or output encoding.

### 3.4. Preventing SSRF when APIs fetch user-supplied addresses

SSRF (Server-Side Request Forgery) occurs when an attacker tricks the server into sending requests to an address of their choosing, such as internal services, loopback addresses, or infrastructure metadata endpoints. Risks arise in URL inputs, image fetching from URLs, webhooks, proxies, or website status checkers.

If business logic strictly requires fetching user-provided URLs, restrict schemes, hostnames, and ports with an appropriate allowlist; block loopback, private, link-local, and reserved ranges; verify the actual resolved IP address after DNS lookup and ensure the connection uses the verified address; re-verify destinations after redirects; and apply timeouts, response size limits, and network-layer egress controls. Inspecting only the initial URL string is insufficient because DNS or redirects can direct the final connection elsewhere.

### 3.5. Limiting resource consumption

A syntactically valid request can still overload the system. Place limits on body and uploaded file sizes, batch item counts, page size, query depth, processing time, retry attempts, and API call rates. For expensive operations, apply quotas per identity, tenant, or client, combined with rate limiting and concurrency caps. Return appropriate errors such as `413 Payload Too Large` or `429 Too Many Requests` when limits are exceeded.

## 4. Output: returning only permitted data

Output includes response bodies, HTTP headers, status codes, error messages, downloadable files, and data written to logs. Every form of output can leak information if uncontrolled.

Core principles:

- **Data minimization:** return only fields the client needs for the current function. Use dedicated response DTOs or projections; avoid directly serializing entities or internal objects.
- **Field-level authorization:** a user may be allowed to view a profile while remaining unauthorized to see ID numbers, payment details, or private data. The same record may require different responses depending on identity and access purpose.
- **Do not expose internal secrets:** never return access tokens, passwords, API keys, secrets, configuration data, SQL queries, stack traces, or internal file paths.
- **Safe errors:** error messages should be useful enough for the client without revealing implementation details. Log technical details to protected logs alongside a correlation ID for lookup.
- **Cache and transport protection:** for responses containing sensitive data, consider cache policies such as `Cache-Control: no-store`; use HTTPS to protect data in transit.
- **Log protection:** do not log credentials or full sensitive payloads. Mask or omit personal data and secrets; restrict log read access and retention periods per policy.

Never assume that because read authorization passed on an object, every field in the response is safe to return. Permission to read an object does not automatically mean permission to read all of its properties.

## 5. Example: securing a shipping address update endpoint

Suppose an API exposes the endpoint:

```http
PATCH /api/orders/{orderId}/shipping-address
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "address": "12 Nguyen Hue, District 1"
}
```

A Spring Boot implementation can clearly separate the control layers:

```java
public record ChangeShippingAddressRequest(
    @NotBlank
    @Size(max = 200)
    String address
) {}

public record OrderResponse(
    UUID id,
    String status,
    String shippingAddress
) {}

@PatchMapping("/orders/{orderId}/shipping-address")
@PreAuthorize("hasAuthority('SCOPE_orders:write')")
public OrderResponse changeShippingAddress(
        @AuthenticationPrincipal Jwt jwt,
        @PathVariable UUID orderId,
        @Valid @RequestBody ChangeShippingAddressRequest request) {

    UUID tenantId = UUID.fromString(jwt.getClaimAsString("tenant_id"));

    Order order = orderRepository.findByIdAndTenantId(orderId, tenantId)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

    authorizationService.requireCanChangeShippingAddress(jwt, order);
    order.changeShippingAddress(request.address());

    return orderMapper.toResponse(order);
}
```

This example assumes the resource server has verified the token and Spring Security configuration has enabled method security. Controls are divided as follows:

| Component | Control |
| --- | --- |
| Identity | `@AuthenticationPrincipal Jwt` receives the authenticated principal; `tenant_id` is extracted from a trusted token claim. |
| Function-level authorization | `@PreAuthorize` requires the `orders:write` scope. |
| Object-level authorization | Querying by both `orderId` and `tenantId` scopes the record to the caller's tenant; the service further checks permissions and business state. |
| Input | The request DTO accepts only `address`; `@Valid`, `@NotBlank`, and `@Size` validate input data. |
| Output | `OrderResponse` exposes only selected fields instead of returning the entire `Order` entity directly. |

The client cannot use this request to alter `tenantId`, `ownerId`, `totalPrice`, or `status`, because those fields are absent from the DTO. Production systems must also add address format validation, business rules, error handling, and testing tailored to product requirements.

## 6. Layered security testing

Testing should focus on cases that cross permission and data boundaries, rather than only testing happy-path requests.

| Layer | Test cases | Expected outcome |
| --- | --- | --- |
| Identity | Missing token, expired token, wrong issuer or audience, invalid signature | Authentication rejected; request not processed as a valid identity. |
| Function-level authorization | User holds a valid token but lacks required scope/role | Action denied. |
| Object-level authorization | User A swaps ID to read or modify User B's resource; Tenant A accesses Tenant B's data | Cannot access resources outside the granted scope. |
| Property-level authorization | Sending extra `role`, `ownerId`, `tenantId`, `price`, or `status` in the request | Disallowed fields cannot alter data. |
| Input | Missing fields, wrong types, oversized strings, out-of-range numbers, oversized payloads, injection characters | Rejected or safely handled per API contract; does not corrupt queries or system behavior. |
| SSRF | URLs pointing to loopback, private IP, link-local, redirect target, or DNS-rebinding destination | Request blocked by destination policy. |
| Resource abuse | Huge page sizes, oversized batches, rapid bursts, or repeated expensive operations | Limits enforced and appropriate responses returned. |
| Output | Inspecting responses and logs under accounts with different privileges; inspecting errors and headers | No leakage of sensitive fields, credentials, stack traces, or out-of-scope data. |

When a resource does not belong to the caller, the system may return `403` or `404` depending on its existence-hiding policy. What matters is consistent behavior and zero data leakage.

## 7. Monitoring and operations

Security controls must remain observable once the API is in production. Logs and metrics can record identity or client ID, route template, action, allow/deny decision, tenant, appropriate resource ID, timestamp, source address per policy, and correlation ID. Never log verbatim tokens, passwords, or sensitive payloads.

Signals to monitor include unusual spikes in `401` and `403` rates, repeated attempts to access sequential IDs, surges in validation failures, `429` traffic, slow-running requests, and outbound calls to unexpected destinations. Pair alerting with incident investigation procedures, log access restrictions, and data retention policies.

## 8. Endpoint design checklist

Before deploying an endpoint, verify:

- [ ] Which identity types are allowed to invoke the endpoint and how credentials are verified?
- [ ] What functional permissions are required? Where are object-level and field-level permissions enforced?
- [ ] What input data is accepted? Are schema, value ranges, and business rules validated?
- [ ] Does the endpoint access external URLs, files, queries, or resources based on user-supplied data? Are SSRF and resource limits addressed?
- [ ] Does the response contain only the fields necessary for the specific identity and purpose?
- [ ] Have missing permissions, cross-user/cross-tenant access, invalid inputs, resource abuse, and output leakage been tested?
- [ ] Do logs, metrics, and alerts provide enough investigative context without exposing secrets?

HTTPS protects data in transit, while identity, authorization, input, and output govern how an API identifies callers, decides permissions, processes requests, and discloses data. A secure API combines these layers cleanly around the specific endpoints, data objects, and business flows it exposes.
