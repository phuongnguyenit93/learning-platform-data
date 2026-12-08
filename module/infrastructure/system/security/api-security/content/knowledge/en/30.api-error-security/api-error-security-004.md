# Do Not Use 404 to Create Unintended Enumeration

APIs typically return `404 Not Found` when a resource does not exist. In some systems, the server also returns `404` when a resource exists, yet the caller is not permitted to know about it. This concealment approach can reduce data probing across users or tenants. However, if the API uses `404` inconsistently or exposes differences through the body, headers, response time, caching, or other endpoints, the response still becomes an oracle enabling attackers to determine which resources exist.

Enumeration is the gathering or inferring of lists of valid accounts, resources, order IDs, tenants, or identifiers by trying multiple values and observing responses. The goal is not merely to avoid returning `200` to unauthorized callers. The API must avoid creating signals that distinguish between "does not exist" and "exists but cannot be viewed" when policy requires concealing existence.

`404` is a valid HTTP status code and is sometimes the right choice to conceal resources. Yet it does not create security on its own. Simply returning `404` at one endpoint while another endpoint returns `403`, a different message, a different body size, or a different processing time can expose the very information the server intended to hide.

## 1. Enumeration Through API Responses

Suppose an API provides:

```http
GET /api/orders/ORD-1042
Authorization: Bearer <user-token>
```

An attacker tests multiple order IDs. If the server responds:

| Case | Response |
|---|---|
| `ORD-1042` exists and belongs to the user | `200 OK` |
| `ORD-1043` exists but belongs to another tenant | `403 Forbidden` |
| `ORD-1044` does not exist | `404 Not Found` |

The attacker can determine that `ORD-1043` is a real order even without reading its contents. From there, they can build a resource list, infer another tenant's activity, or combine it with other vulnerabilities.

A concealment policy can return the exact same result for the last two cases:

| Case | Response when concealment is applied |
|---|---|
| Resource exists, yet caller must not know | `404 Not Found` |
| Resource does not exist | `404 Not Found` |

What matters is that every observable signal aligns under the same policy, not just the status code.

### 1.1. Enumeration Does Not Rely Only on Status Codes

Attackers can compare:

- Status codes: `403`, `404`, `200`, `409`, or `204`.
- Error codes, `title`, `detail`, or exception names in the response body.
- Response size, field count, field order, or JSON structure.
- Headers such as `ETag`, `Last-Modified`, `Location`, `Content-Range`, or cache metadata.
- Response time and number of downstream queries.
- Redirects, `HEAD`, `OPTIONS` behavior, or conditional requests.
- Item counts, pagination totals, facets, aggregates, and bulk operation results.
- Differences when calling the resource through another API version, alias, or service.

For example, both cases return `404`, yet the concealed resource body is `{"code":"ACCESS_DENIED"}` while the non-existent resource is `{"code":"NOT_FOUND"}`. An attacker can still distinguish them. Similarly, a `404` response with `ETag` or `Last-Modified` while the other lacks them can expose existence.

### 1.2. Unpredictable IDs Do Not Replace Enumeration Controls

UUIDs or high-entropy public IDs reduce the ability to guess sequential IDs, but they do not eliminate enumeration. IDs can appear in URLs, client-side logs, emails, webhooks, documents, or leak through another endpoint. Once an attacker has a set of IDs, the API must still protect the resource.

Do not treat "non-sequential IDs" or "hard-to-guess URLs" as authorization. Every request still needs access verification on the specific resource.

## 2. Understanding 403 and 404 Properly

According to standard HTTP semantics:

- `403 Forbidden`: the server understood the request but refuses to authorize it. The caller may be authenticated yet lack permission.
- `404 Not Found`: the server did not find a current representation for the target resource, or is unwilling to disclose that one exists.

Thus, using `404` to conceal resources can be appropriate. However, do not mechanically turn every authorization error into `404`. Some APIs need to return `403` so clients know they are authenticated yet lack functional permission, while still concealing specific resource existence during object-level authorization.

### 2.1. Choosing Policies by Decision Type

| Scenario | Typically appropriate response | Security note |
|---|---|---|
| Missing or invalid token | `401 Unauthorized` | Do not disclose information about underlying resources |
| Missing functional permission on endpoint | `403 Forbidden` | `403` can be used as it does not necessarily expose a specific resource |
| Resource does not exist | `404 Not Found` | Respond per the API contract |
| Resource exists, yet caller must not know | `404` or `403` per threat model | If existence must be hidden, align with the non-existent case |
| Malformed syntax or invalid ID format | `400 Bad Request` or `404` per contract | Do not let validation reflect whether the ID exists |
| Unsupported method | `405 Method Not Allowed` | Do not confuse with missing permission on a supported method |
| Conflicting business state | `409 Conflict` | Avoid returning private state information to unauthorized callers |

There is no rigid status table applicable to every API. Determine the threat model, what information clients are allowed to know, and contract semantics. Most importantly, the same decision must behave consistently across all access paths.

### 2.2. Distinguishing Function Authorization and Object Authorization

You can return `403` when the caller lacks permission to invoke the function in general, while returning `404` when a specific resource does not exist or falls outside visible scope.

Example:

1. A user without `orders:read` calls the order list endpoint: return `403`.
2. A user has `orders:read` but requests a cross-tenant ID: return `404` per the concealment policy.
3. A user has `orders:read` and the resource belongs to the tenant: return `200` if other checks pass.

This layered approach keeps functional permission feedback clear for clients while avoiding confirmation of out-of-scope resource existence. Apply it uniformly across GET, PATCH, DELETE, exports, nested resources, and other APIs sharing the same data.

## 3. Designing an Explicit Concealment Policy

Before implementing `404` for forbidden resources, decide:

- Which resource types need their existence concealed?
- Which principals are allowed to know a resource exists?
- Should support or audit roles receive `403`/detailed metadata?
- Which endpoints, methods, and API versions does the policy apply to?
- Are there secondary endpoints returning the same resource or metadata differently?
- Do clients need to distinguish "non-existent" and "forbidden" for a valid use case?
- Which signals are permitted for disclosure, such as generic error codes or correlation IDs?

The policy should be documented in the contract/API design and implemented near where object authorization decisions are made. Avoid letting individual controllers choose `403` or `404` ad hoc.

### 3.1. Do Not Use Concealment to Replace Authorization

Returning `404` does not mean the server can skip permission checks. The server must still verify the principal, functional permissions, tenant, ownership relationships, and business conditions before reading or modifying data.

Do not execute an operation and then return `404`. For example, never update a cross-tenant order and mask the outcome with a `404` response. Access decisions must occur prior to any side effects.

### 3.2. Do Not Mask Every Error as 404

If every error turns into `404`, clients may not know whether a request is malformed, a token expired, a scope is missing, or the server is failing. This complicates operations and can mask critical misconfigurations.

Keep meaningful error categories when they do not expose information that must be concealed. Return `401` for authentication, `403` for missing functional permissions, and `404` for resources callers are not allowed to know about. System errors like unavailable databases still need handling per the error contract, usually `5xx`, without leaking internal details.

## 4. Querying by Tenant and Access Rights

One way to reduce both BOLA and enumeration risks is querying resources within the caller's permitted scope instead of loading records globally and returning different errors.

Safer query example:

```java
public OrderView getOrder(UUID orderId, AuthenticatedActor actor) {
    authorization.requirePermission(actor, "orders:read");

    Order order = orderRepository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(ResourceNotFoundException::new);

    authorization.requireCanReadOrder(actor, order);
    return orderMapper.toView(order, actor);
}
```

Illustrative query:

```sql
SELECT id, tenant_id, status, total_amount, created_at
FROM orders
WHERE id = :order_id
  AND tenant_id = :tenant_id;
```

If the ID does not exist or belongs to another tenant, the scoped query returns the same empty result. This avoids code branches that easily leak existence. However, if the system has cross-tenant sharing permissions, support roles, or complex relationships, apply the corresponding policy and ensure every branch still adheres to the concealment policy.

Do not run an unrestricted query first and then return `403` for other tenants if policy requires concealing existence. Also do not accept `tenantId` from query/body as the sole query scope; the tenant must come from the verified principal or context.

## 5. Standardizing Error Responses

When using `404` for both non-existent and concealed resources, responses should share the same structure and public error code. Example:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/not-found",
  "title": "Resource not found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "correlationId": "req_7f3a"
}
```

Do not return `RESOURCE_EXISTS_BUT_FORBIDDEN`, `TENANT_MISMATCH`, owner ID, or tenant ID in public responses if those details must be concealed.

### 5.1. Use a Shared Error Mapper

Map exceptions/domain results to error responses in a centralized layer so controllers do not return differing details.

```java
@RestControllerAdvice
public class ApiErrorHandler {

    @ExceptionHandler(ResourceNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(ResourceNotFoundException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Resource not found");
        problem.setDetail("The requested resource was not found.");
        problem.setProperty("code", "RESOURCE_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
```

If both non-existent and concealed cases throw the same exception type, the handler produces the same response. Internal cause details can be written to protected audit logs, but avoid logging secrets or unnecessary sensitive data.

Do not let messages from ORMs, databases, or upstream exceptions pass directly into `detail`. Do not create distinct error codes for the two cases if the goal is not confirming existence.

## 6. Controlling Side Channels Outside the Body

Even when statuses and bodies match, other differences can leak information.

### 6.1. Response Timing

If a resource exists, the server loads the record, checks the owner, and then returns `404`; if it does not exist, the server returns immediately after an index lookup. Attackers can send many requests and compare latencies to infer whether the resource exists.

It is not always necessary to make execution times strictly identical; that is often difficult in distributed systems. However, avoid large, consistent discrepancies caused by separate processing branches. Scoped queries, shared response mappers, and avoiding unnecessary downstream calls help minimize signals.

Do not add arbitrary random delays to every response as a sole fix. Delays increase DoS risk and do not eliminate statistical timing analysis across many samples.

### 6.2. Headers and Metadata

Inspect `ETag`, `Last-Modified`, `Content-Length`, `Location`, `Content-Range`, cache status, and custom headers. Do not emit an ETag or timestamp only when the resource actually exists if the response is supposed to conceal existence.

`HEAD` must follow the exact same permissions and concealment policy as `GET`; returning no body does not make a request harmless. Conditional requests using `If-None-Match` or `If-Modified-Since` must also not become an oracle confirming the resource.

### 6.3. Caching and Shared Proxies

Principal- or tenant-dependent responses must not be cached by URL alone in shared caches. For `404` responses that may differ by caller permissions, cache configuration must prevent one user from receiving a result generated in another user's context.

For sensitive or authorization-dependent responses, consider `Cache-Control: private` or `no-store` as needed. Some caches may store `404` heuristically; explicitly configure TTLs or disable caching for responses requiring concealment. Do not rely on default cache behavior to protect information.

## 7. Enumeration via Collections, Search, and Pagination

Not only single-resource ID endpoints carry enumeration risks. List endpoints can expose counts or the existence of cross-tenant data via:

- `totalElements`, `totalCount`, or total page counts.
- Facet/filter counts and aggregations.
- Search suggestions or autocomplete.
- Export files, reports, and analytics.
- Predictable or modifiable cursor tokens.
- Bulk lookups returning per-ID items with differing existence statuses.
- "Email already registered" or "username does not exist" messages in account flows.

Every query must apply tenant/authorization filters before computing counts, aggregations, or pagination. Do not fetch a system-wide total and only filter items in the response; total metadata can still leak data.

For bulk endpoints, decide whether callers may know per-ID results. If not, use a generic result for non-existent or out-of-scope items. If business needs require per-item errors for authorized operators, the policy must explicitly define the roles and scopes allowed to receive that information.

### 7.1. Avoiding Account Enumeration

Endpoints for login, registration, password reset, member invitations, and email verification often inadvertently reveal existing accounts.

Unsafe response example:

```json
{"message":"This email is already registered"}
```

While an unregistered email returns:

```json
{"message":"This email is available"}
```

Attackers can harvest account lists. For suitable flows, use neutral messaging such as "If this address is valid, we will send further instructions." Subsequent verification steps are carried out through a separate channel.

Not every API must conceal account status. An operator or user with administrative privileges may need specific details. When so, provide them through a protected endpoint with explicit authorization rather than exposing them to all callers.

## 8. Aligning Concealment Across All Methods and API Versions

If `GET /orders/{id}` conceals cross-tenant resources yet `PATCH /orders/{id}` returns `403`, attackers can still use write methods to probe existence. Apply the policy consistently across:

- `GET`, `HEAD`, `PATCH`, `PUT`, `DELETE`, and command endpoints.
- Nested routes such as `/orders/{id}/payments` or `/users/{id}/roles`.
- Old and new API versions.
- GraphQL resolvers, gRPC methods, and message consumers.
- Exports, searches, reports, webhook callbacks, and internal APIs.

Every endpoint does not necessarily have to return the same status code. Functional permissions can return `403`; object-level concealment can return `404`. Yet the same type of decision must be handled consistently across methods and access paths.

For GraphQL, do not check only the HTTP status because authorization errors can appear in `errors` or fields returning `null`. Resolvers must avoid discrepancies that reveal resources. For gRPC, `NOT_FOUND` and `PERMISSION_DENIED` must also be selected under the same threat model.

## 9. Rate Limiting and Enumeration Detection

Rate limiting does not replace concealment or authorization, but it slows down probing and improves detection.

You can combine:

- Limits by principal, API key, client, tenant, and IP.
- Dedicated limits for lookup, login, password reset, and bulk query endpoints.
- Limits on the number of IDs per batch and search breadth.
- Concurrency and query cost limits.
- Backoff or challenges upon abnormal behavior.
- Alerts when a principal probes many unrelated IDs or shows a spike in not-found rates.

Do not rate limit by IP alone, as many users share NAT/proxies and attackers can distribute requests across multiple IPs. Also do not lock accounts immediately upon many `404`s, as attackers can abuse that to cause denial of service against other users.

Metrics should use route templates and generic outcome codes; do not put raw resource IDs or emails into high-cardinality labels. Detailed logs require restricted access controls and retention.

## 10. Auditing Without Leaking Additional Information

The server may need to internally distinguish between:

- Resource does not exist.
- Resource exists but lies outside the tenant.
- Caller lacks permission on the object.
- ID is malformed or denied by policy.

This information is useful for investigation and operations, yet should not go verbatim into public responses. Record audit events with principal, route, action, verified tenant context, permitted resource reference format, decision code, and correlation ID.

Do not log full resource data, tokens, or secrets just to investigate enumeration. For personal data, internal identifiers or controlled hashes can be used per log policy.

Monitor:

- `404` rates by principal/route and sudden spikes.
- Multiple consecutive IDs or IDs following sequential patterns.
- A client probing resources across multiple tenants.
- Unusual differences among `GET`, `HEAD`, `PATCH`, and `DELETE`.
- High volumes of password reset or account lookup requests.
- High proportions of not-found or out-of-scope batch items.

## 11. Anti-Enumeration Testing Matrix

Tests must compare responses for non-existent resources against existing resources that the caller is not permitted to know about. Do not assert only the status code; inspect body, headers, caching, statistical timing, and side effects.

| Scenario | Outcome to verify |
|---|---|
| Resource belongs to caller | Accessible per permissions and business rules |
| Resource does not exist | `404` per contract |
| Resource belongs to another tenant, concealment enabled | Observable response equivalent to non-existent case |
| Resource belongs to another tenant, policy permits disclosure | Consistent `403` per contract and only for appropriate callers |
| Missing functional permission | `403` or published policy; avoids unnecessarily querying out-of-scope resources |
| Malformed ID | Response does not indicate whether a corresponding ID exists |
| GET vs. HEAD | No metadata differences exposing existence |
| GET vs. PATCH/DELETE | Cannot use another method to probe existence |
| Conditional request | ETag/304 does not expose concealed resource |
| Error body | Same code/title/detail for both cases requiring concealment |
| Response headers | No ETag, Last-Modified, or custom headers appearing only when existent |
| Timing | No large, consistent gap creating an easily exploitable oracle |
| Collection count/facet | Computed only over data the caller is authorized to see |
| Bulk lookup | Does not return per-ID existence outside scope if prohibited by policy |
| Account reset/register | Neutral response not confirming whether an email has an account |
| Cache/shared proxy | Does not leak responses across principals or tenants |
| API version/alias | Same concealment policy across all versions and routes |
| GraphQL/gRPC | Fields/errors/statuses do not expose existence outside policy |
| Rate limit | Probing of many IDs is throttled and logged |

A useful integration test creates two resources: one non-existent resource and one resource existing in another tenant. Send requests using the same principal, same method, and same configuration; compare status, body schema, headers, and cache directives. Multiple measurements can be taken to detect significant timing discrepancies, without requiring strictly identical execution times.

## 12. Anti-Enumeration Response Design Checklist

- [ ] Identified which resources/identities require concealing existence.
- [ ] Clear policy defines when to use `403` and when to use `404`.
- [ ] Out-of-scope resources and non-existent resources yield equivalent responses when concealment is required.
- [ ] Function authorization and object authorization are separated.
- [ ] Queries are scoped by tenant/owner before reading data.
- [ ] Error codes, messages, or fields do not expose owner/tenant/resource existence.
- [ ] Headers, ETag, Last-Modified, redirects, and `HEAD` follow the same policy.
- [ ] Timing and downstream call counts do not create an obvious side channel.
- [ ] Collections, counts, facets, searches, exports, and bulk APIs process only authorized data.
- [ ] Account lookup/reset/registration use neutral responses when anti-account-enumeration is needed.
- [ ] Caches do not share permission-dependent responses across principals/tenants.
- [ ] Policy is consistent across all methods, nested routes, versions, and protocols.
- [ ] Rate limiting and monitoring support detecting probing behavior.
- [ ] Audits distinguish internal causes without exposing details via responses.
- [ ] Tests compare non-existent resources against concealed resources.

## 13. Design Principles

`404` can be used to conceal resources the caller should not know about, but it is only effective when applied consistently. If a non-existent resource returns `404` while an existing yet forbidden resource returns `403`, that discrepancy creates an oracle. If statuses match while bodies, headers, timing, caches, or secondary endpoints differ, enumeration can still occur.

Explicitly define when `403` is needed and when `404` concealment is required; query resources within tenant scope; use a unified error mapper; control metadata, caching, collection, and bulk responses; and apply rate limiting and auditing. Do not turn every error into `404` to hide operational issues, and do not substitute unpredictable IDs for authorization. **The goal is for callers to know a resource exists only when policy permits them to know, across every API access path.**
