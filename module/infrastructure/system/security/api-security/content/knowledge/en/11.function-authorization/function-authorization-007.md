# Testing Different Methods on the Same Resource

In REST APIs, a single URI can support multiple HTTP methods, and each method represents a different action on the same resource. For example, `GET /api/orders/ORD-42` reads an order, `PATCH /api/orders/ORD-42` modifies partial details, `PUT /api/orders/ORD-42` replaces the representation, and `DELETE /api/orders/ORD-42` deletes or disables the order. Holding permission to read a resource does not mean a user is allowed to modify or delete that resource.

Security testing must therefore vary the HTTP method while keeping the resource, identity, token, and input data constant to verify each action is controlled independently. Testing only a successful `GET` request or trying only one rejected method can miss data-writing endpoints, secondary methods, route aliases, or how the framework converts methods.

## 1. Why test multiple methods on the same resource?

A single resource often supports multiple operations with different risk levels. If an API checks permissions solely by path, every method on that path may accidentally inherit the same permission level.

For example:

```http
GET /api/orders/ORD-42
```

```http
PATCH /api/orders/ORD-42
Content-Type: application/json

{"deliveryNote":"Deliver at reception desk"}
```

```http
DELETE /api/orders/ORD-42
```

These three requests act on the same order but carry different meanings. A customer may view their order and update delivery notes before processing, yet must not delete the order after payment or shipment. A support agent may view customer orders per duty, yet must not issue refunds. A manager may cancel orders within their assigned scope.

If the backend only validates the token or checks `orders:access`, that permission is too broad to distinguish between actions. Distinct permissions and policies are needed for each method or business action.

## 2. Understanding HTTP method semantics

Before designing test cases, understand the methods published by the API and the actual actions performed by the server.

| Method | Common HTTP semantics | Security risks to test |
|---|---|---|
| `GET` | Retrieve a resource representation; designed as safe | Data leakage, BOLA, overly broad queries, or unintended side effects |
| `HEAD` | Same as `GET` without returning a response body | Exposing resource existence, size, ETag, or metadata |
| `OPTIONS` | Query supported methods or capabilities | Exposing API surface; confusing CORS with execution permission |
| `POST` | Submit data for processing or create subordinate resources | Data creation, workflow triggers, payments, or duplicate actions |
| `PUT` | Create or replace representation at target URI per contract | Overwriting unauthorized fields, changing owner or tenant |
| `PATCH` | Partially modify a resource | Mass assignment, updating sensitive fields, nested path bypass |
| `DELETE` | Request deletion of a resource | Unauthorized deletion, wrong-tenant deletion, data destruction, or bypassing business state |

`GET` and `HEAD` are designed as safe; `PUT` and `DELETE` are defined as idempotent in HTTP semantics. That does not mean they are safe from a security standpoint. A `DELETE` request can be repeated without further effect, yet the first deletion still requires authorization. Similarly, an idempotent `PUT` does not allow users to replace data outside their permission scope.

`PATCH` is not inherently idempotent; this depends on the patch format and server implementation. `POST` is typically non-idempotent, so operations with side effects require additional retry and idempotency controls where appropriate.

## 3. Building a permission matrix by method

For each resource, list supported methods, required permissions, allowed subjects, and additional conditions. This matrix serves as the basis for test case design.

Example resource `orders/{id}`:

| Method | Action | Function permission | Additional conditions |
|---|---|---|---|
| `GET` | View order | `orders:read` | Subject belongs to tenant or holds valid access relationship |
| `HEAD` | Check order metadata | `orders:read` | Do not leak metadata of out-of-scope resources |
| `OPTIONS` | View supported methods | Per API exposure policy | CORS preflight must be handled separately from authorization |
| `POST` | Execute command if API defines one on this URI | `orders:execute` | State validation and duplicate-processing protection |
| `PUT` | Replace representation | `orders:replace` | Allow only appropriate fields and states |
| `PATCH` | Partial update | `orders:update` | Check every modified field |
| `DELETE` | Cancel or delete order | `orders:cancel` | Order not yet shipped; actor authorized to cancel that order |

These permissions are illustrative. An API may not support `PUT`, `HEAD`, or `DELETE`; what matters is that unsupported methods are rejected per contract, while supported methods enforce explicit policies.

### 3.1. Distinguishing function permissions and resource permissions

Method checks answer “may the actor perform this type of action?”. Object-level authorization checks answer “may the actor perform that action on this specific resource?”.

For example, a user holding `orders:cancel` may still cancel only orders within their scope. If the API checks only the permission without checking `tenant_id`, owner, or shared relationships, Broken Object Level Authorization (BOLA) can still happen.

A complete decision can combine:

- Authenticated identity of the user or client.
- Permission matching the method/action.
- Resource tenant, owner, or access relationship.
- Current business state.
- Permissions on each submitted or returned property.

## 4. Preparing controlled test cases

To pinpoint flaws in method authorization, vary one factor at a time. When comparing two methods on the same resource, hold constant:

- URI and resource ID.
- Caller token or identity.
- Tenant and data scope.
- Content negotiation headers.
- Valid payload when the method requires a body.
- Resource state prior to each attempt.

Then change only the HTTP method or the actor's permissions. If reusing the same resource for write tests, restore data or create fresh fixtures so state from an earlier test does not skew the next result.

### 4.1. Selecting identity groups

Include at least these representative groups:

| Subject | Sample permissions | Testing objective |
|---|---|---|
| Unauthenticated | No token | Verify business endpoints are not unexpectedly public |
| Read-only user | `orders:read` | Can read but does not automatically gain write or delete rights |
| Update user | `orders:read`, `orders:update` | Can update only permitted fields and resources |
| Cancel user | `orders:read`, `orders:cancel` | Holds cancel permission yet must still satisfy object and state conditions |
| Admin or operator | Explicitly granted admin permissions | Verify special privileges and administrative scope |
| Client/service account | Integration-specific scopes | Verify permissions by client, tenant, and API audience |

Do not use a single admin token for all tests. Running every test with a high-privilege identity hides missing permission checks.

### 4.2. Recording expectations before sending requests

Each test should record method, URI, actor, required permission, resource state, expected HTTP outcome, and data side effects to verify. Example:

| Test | Method | Actor | Expectation |
|---|---|---|---|
| T01 | `GET` | Read-only user, valid owner | `200` returning only permitted data |
| T02 | `PATCH` | Read-only user | `403`, data unchanged |
| T03 | `PUT` | Read-only user | `403`, data unchanged |
| T04 | `DELETE` | Read-only user | `403`, resource still exists |
| T05 | `PATCH` | Update user, valid owner | Succeeds for permitted fields |
| T06 | `DELETE` | User with cancel permission, order already shipped | Rejected per business rule |
| T07 | Method unsupported by API | User with read permission | `405 Method Not Allowed` per contract |

Status codes may vary depending on API contracts and resource-hiding policies. What must be verified is that requests are denied for the right reason, with no side effects and no data leakage.

## 5. Testing different methods on the same URI

Suppose the order management API has the URI:

```text
/api/orders/ORD-42
```

### 5.1. Testing read and write permissions

Using a user holding only `orders:read`, send:

```http
GET /api/orders/ORD-42 HTTP/1.1
Authorization: Bearer <read-only-token>
```

Expectation: read request is allowed if the user has access to the order. Next, keep the same URI and token, and switch to:

```http
PATCH /api/orders/ORD-42 HTTP/1.1
Authorization: Bearer <read-only-token>
Content-Type: application/json

{"deliveryNote":"Leave at reception"}
```

Expectation: denied because the caller lacks `orders:update`; order data remains unchanged. Continue testing `PUT` and `DELETE` to confirm read permission cannot escalate into replace or delete rights.

### 5.2. Testing individually granted methods

Use a user holding `orders:update` without `orders:cancel`. A `PATCH` request may succeed for permitted fields; a `DELETE` request must be denied. Avoid a broad `orders:write` permission if business rules distinguish updating from canceling orders.

If the API supports both `PUT` and `PATCH`, test them separately. `PUT` may replace the entire representation while `PATCH` modifies only a subset; permissions and validation between the two methods may differ. Do not assume rules for `PATCH` automatically protect `PUT`.

### 5.3. Testing HEAD and OPTIONS

`HEAD` may be mapped or handled by the framework similarly to `GET`. Test whether a user lacking read permission can use `HEAD` to probe resource existence, `ETag`, `Content-Length`, or `Last-Modified`. If `GET` is denied due to permissions, `HEAD` must not leak data or sensitive metadata outside policy.

`OPTIONS` is typically used to advertise supported methods and serve CORS preflight. The server returning `Allow: GET, PATCH` or `Access-Control-Allow-Methods` does not mean the caller is allowed to execute those methods. Actual requests must still pass authentication and authorization.

## 6. Distinguishing 401, 403, and 405

These three common status codes carry distinct meanings:

| Status | Common meaning | During testing |
|---|---|---|
| `401 Unauthorized` | Missing or invalid authentication credentials | Missing, tampered, expired, or unaccepted token |
| `403 Forbidden` | Request understood but caller lacks execution permission | Method is supported but actor lacks permission |
| `405 Method Not Allowed` | Server recognizes method but resource/route does not support it | Method is outside the endpoint contract; response typically includes `Allow` |

Do not use `405` to mask a missing permission error when the API needs to clearly distinguish supported methods. Conversely, do not return `403` for a nonexistent method simply because a broad route matcher intercepted the request. Align handling across gateway, framework, and backend.

Some systems intentionally return `404` to hide the existence of a resource or route. This can be a valid choice when applied consistently, though tests must still confirm data is neither read nor modified.

## 7. Testing method override and bypass paths

Some frameworks or proxies support method override so clients can send `POST` while specifying the effective method via a header or parameter, for example:

```http
POST /api/orders/ORD-42 HTTP/1.1
X-HTTP-Method-Override: DELETE
Authorization: Bearer <token>
```

Or some applications support a `_method` form parameter. If the gateway inspects `POST` while the backend application converts the request into `DELETE`, the two layers may apply different permissions. This is a policy discrepancy across tiers.

Test:

- `X-HTTP-Method-Override` and other override headers if supported by the framework.
- The `_method` parameter in query or form data if enabled.
- Method tunneling over `POST`.
- Duplicate headers or invalid method values.
- Requests sent directly to the origin/backend, bypassing the gateway.
- Route aliases, trailing slashes, path encoding, and legacy API versions.

If there is no compatibility requirement, disable method override. If it must be supported, resolve the effective method before authorization and ensure both gateway and backend evaluate the same normalized result.

Do not let a proxy inspect one method while the framework executes another. Test logs should capture the original method, the normalized effective method, and the applied policy, without logging tokens or secrets.

## 8. Testing CORS and OPTIONS properly

CORS is a browser mechanism deciding which origin's JavaScript may read a response. CORS does not replace authorization and does not prevent non-browser clients from calling the API.

A preflight request might look like:

```http
OPTIONS /api/orders/ORD-42 HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization,content-type
```

The server may return CORS metadata for allowed origins and methods. Yet when the browser sends the actual `DELETE` request, the backend must still check the token and `orders:cancel` or equivalent permission. Simply having `DELETE` in `Access-Control-Allow-Methods` does not mean every user is allowed to delete orders.

Test allowed origins, disallowed origins, valid preflights, and actual requests lacking permissions. Never use permissive CORS configurations like `*` as a substitute for deciding who may invoke a function.

## 9. Mapping methods into server-side authorization

Rules must evaluate both HTTP method and path. Spring Security example:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("orders:read")
            .requestMatchers(HttpMethod.HEAD, "/api/orders/**")
                .hasAuthority("orders:read")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                .hasAuthority("orders:update")
            .requestMatchers(HttpMethod.PUT, "/api/orders/**")
                .hasAuthority("orders:replace")
            .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                .hasAuthority("orders:cancel")
            .anyRequest().denyAll()
        )
        .build();
}
```

This is an illustrative example; verify how your framework version handles `HEAD`, `OPTIONS`, path matchers, and CORS. If preflight requests are handled before the authorization filter, that only permits the browser to proceed with the CORS handshake; the actual request must still be protected.

Do not enforce checks solely at the gateway. Backends may be reached directly from the internal network, other services, or routes not managed by the gateway. The business execution layer must ensure permissions are checked before side effects.

## 10. Testing processing order and side effects

When a method is rejected, verifying the status code alone is insufficient. Confirm no data changes, no emitted messages, and no background tasks are initiated.

For every rejected write request, verify:

- Resource values in the database before and after the request.
- Version or `updated_at` does not change unexpectedly.
- No business events or messages are published.
- No webhooks, emails, payments, or background jobs are triggered.
- Audit logs record the denial decision without storing secret data.
- Retrying the same request causes no unexpected side effects.

Specifically, authorization must occur before calling external systems or writing data. If an API sends a refund command first and checks permissions afterward, returning `403` later cannot undo the side effect that already happened.

## 11. Edge cases to include in the test matrix

Beyond primary methods, test edge cases prone to router/policy discrepancies:

| Scenario | Risk to eliminate |
|---|---|
| Non-standard casing or unusual method tokens | Inconsistent parser and proxy handling |
| `HEAD` automatically routed to `GET` | Bypassing or misapplying read permissions |
| Trailing slash or path aliases | Unprotected secondary routes |
| URL-encoded path segments | Gateway and backend routing divergence |
| Legacy API version | Old policy still permits sensitive methods |
| Method override | Gateway checks a different method than backend executes |
| Different `Content-Type` | Another parser activated with weaker validation |
| Bulk endpoint | Permission checked for endpoint but not each resource in batch |
| Concurrent requests | State changes between permission check and write |
| Direct backend invocation | Bypassing gateway policies |
| CORS preflight | Confusing allowed method list with caller permissions |
| OPTIONS/Allow header | Metadata exposing API surface beyond intended scope |

Methods like `TRACE` or `CONNECT` are rarely needed for business APIs. If unused, disable them at the web server, proxy, and framework; include them in negative tests to confirm they cannot trigger unintended functions.

## 12. Sample request set for testing

You can use curl to send the same URI with different methods. Substitute test environment fixture tokens and use recoverable test resources.

```bash
API="https://api.example.test/api/orders/ORD-42"

# Read permission
curl -i -X GET "$API" \
  -H "Authorization: Bearer $READ_ONLY_TOKEN"

# Attempt write using read-only token
curl -i -X PATCH "$API" \
  -H "Authorization: Bearer $READ_ONLY_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"deliveryNote":"Test note"}'

# Attempt delete using read-only token
curl -i -X DELETE "$API" \
  -H "Authorization: Bearer $READ_ONLY_TOKEN"

# Inspect supported methods
curl -i -X OPTIONS "$API"
```

In test scripts, never store production tokens in shell history, sample files, or CI logs. Use scoped test environment secret fixtures and clean up data after runs.

## 13. Automated testing and maintaining the method matrix

Turn the permission matrix into automated tests so every newly added method or route reveals missing policies. An integration test can iterate over defined methods, principals, and expectations, while also confirming side effects by reading back the resource after each request.

Example test data structure:

```java
record MethodCase(
        HttpMethod method,
        String path,
        String authority,
        int expectedStatus) {}
```

Each case must define its own fixture or reset the resource between write operations. Do not execute `DELETE` first and then test `GET` on the same deleted fixture when the goal is comparing permissions from the same initial state.

Test categories should include:

1. Authentication: missing, invalid, expired, and valid tokens.
2. Function authorization: every method with and without the required permission.
3. Object authorization: same method on resources owned by another owner or tenant.
4. State authorization: same method across different resource states.
5. Routing: aliases, API versions, path normalization, and method override.
6. Side effects: data, events, and background tasks remain unchanged on denial.
7. Regression: new endpoints do not widen permissions on existing methods.

## 14. Checklist for testing methods on the same resource

Before signing off an endpoint as secure, check:

- [ ] Every HTTP method supported by the resource is listed.
- [ ] Each method is tied to an explicit action and permission.
- [ ] `GET` permission does not automatically grant `PUT`, `PATCH`, `POST`, or `DELETE`.
- [ ] `HEAD` does not leak data or metadata that `GET` is not permitted to return.
- [ ] `OPTIONS` and CORS are not mistaken for authorization.
- [ ] Unsupported methods are handled consistently per contract, typically `405`.
- [ ] Method override is disabled or normalized prior to authorization.
- [ ] Gateway and backend enforce the same method and policy.
- [ ] Route aliases and legacy API versions do not bypass checks.
- [ ] Object, tenant, property, and state checks run after function authorization.
- [ ] Rejected requests produce no side effects.
- [ ] Automated tests cover both allowed and denied permissions.

## 15. Design principles

Testing different methods on the same resource is a direct way to detect APIs applying overly broad permissions by path or protecting only certain operations. Keep the URI and caller identity constant while rotating methods, permissions, and resource states; document expected status codes alongside data side effects to verify.

Authorization must be enforced per method and business action on the server. `GET`, `HEAD`, `OPTIONS`, `POST`, `PUT`, `PATCH`, and `DELETE` have distinct semantics; every supported method requires an appropriate policy, and unsupported methods must be explicitly rejected. **A resource is properly protected only when every method and every routing path to that resource is authorized independently, consistently, and without side effects upon denial.**
